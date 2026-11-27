"""Minimal HLS (AES-128) downloader.

ffmpeg's HLS demuxer garbles NHK's encrypted, ID3-tagged AAC segments,
so we fetch and decrypt the segments ourselves and hand ffmpeg a plain file.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import urljoin

import httpx
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

_KEY_RE = re.compile(r'METHOD=AES-128,URI="([^"]+)"(?:,IV=0x([0-9a-fA-F]+))?')


@dataclass
class Playlist:
    variants: list[str] = field(default_factory=list)
    key_uri: str | None = None
    segments: list[tuple[str, bytes]] = field(default_factory=list)  # (url, iv)


def parse_playlist(text: str, url: str) -> Playlist:
    p = Playlist()
    seq = 0
    iv: bytes | None = None
    expect_variant = False
    for line in (raw.strip() for raw in text.splitlines()):
        if not line:
            continue
        if line.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            seq = int(line.split(":", 1)[1])
        elif line.startswith("#EXT-X-KEY:"):
            m = _KEY_RE.search(line)
            if m:
                p.key_uri = urljoin(url, m.group(1))
                iv = bytes.fromhex(m.group(2).rjust(32, "0")) if m.group(2) else None
        elif line.startswith("#EXT-X-STREAM-INF"):
            expect_variant = True
        elif line.startswith("#"):
            continue
        elif expect_variant:
            p.variants.append(urljoin(url, line))
            expect_variant = False
        else:
            p.segments.append((urljoin(url, line), iv or seq.to_bytes(16, "big")))
            seq += 1
    return p


def decrypt_segment(data: bytes, key: bytes, iv: bytes) -> bytes:
    dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    padded = dec.update(data) + dec.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    return unpadder.update(padded) + unpadder.finalize()


def http_getter(client: httpx.Client, retries: int = 5, backoff: float = 1.0) -> Callable[[str], bytes]:
    """GET via one keep-alive client, retrying transient network errors."""

    def get(url: str) -> bytes:
        for attempt in range(retries):
            try:
                response = client.get(url)
                response.raise_for_status()
                return response.content
            except (httpx.TransportError, httpx.HTTPStatusError):
                if attempt == retries - 1:
                    raise
                time.sleep(backoff * 2**attempt)
        raise AssertionError("unreachable")

    return get


def fetch_stream(url: str, get: Callable[[str], bytes]) -> bytes:
    """Return the decrypted, concatenated segments of an HLS stream."""
    playlist = parse_playlist(get(url).decode("utf-8"), url)
    while playlist.variants:
        url = playlist.variants[0]
        playlist = parse_playlist(get(url).decode("utf-8"), url)
    key = get(playlist.key_uri) if playlist.key_uri else None
    out = bytearray()
    for seg_url, iv in playlist.segments:
        data = get(seg_url)
        out += decrypt_segment(data, key, iv) if key else data
    return bytes(out)
