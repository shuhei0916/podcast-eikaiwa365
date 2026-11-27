from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from eikaiwa365.hls import decrypt_segment, fetch_stream, parse_playlist

BASE = "https://x/s/"

MASTER = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-STREAM-INF:BANDWIDTH=48679,CODECS="mp4a.40.5"
index_48k.m3u8?sid=abc
"""

MEDIA = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:7
#EXT-X-MEDIA-SEQUENCE:1
#EXT-X-PLAYLIST-TYPE:VOD
#EXT-X-KEY:METHOD=AES-128,URI="https://x/s/serve.key?sid=abc"
#EXTINF:6.016,
seg_00001.aac?sid=abc
#EXTINF:6.016,
seg_00002.aac?sid=abc
#EXT-X-ENDLIST
"""

KEY = bytes(range(16))


def _encrypt(data: bytes, iv: bytes) -> bytes:
    padder = padding.PKCS7(128).padder()
    padded = padder.update(data) + padder.finalize()
    enc = Cipher(algorithms.AES(KEY), modes.CBC(iv)).encryptor()
    return enc.update(padded) + enc.finalize()


def test_parse_master_playlist_returns_variant_url():
    p = parse_playlist(MASTER, BASE + "index.m3u8")
    assert p.variants == ["https://x/s/index_48k.m3u8?sid=abc"]
    assert p.segments == []


def test_parse_media_playlist_returns_key_and_segments_with_sequence_ivs():
    p = parse_playlist(MEDIA, BASE + "index_48k.m3u8?sid=abc")
    assert p.key_uri == "https://x/s/serve.key?sid=abc"
    assert p.segments == [
        ("https://x/s/seg_00001.aac?sid=abc", (1).to_bytes(16, "big")),
        ("https://x/s/seg_00002.aac?sid=abc", (2).to_bytes(16, "big")),
    ]


def test_decrypt_segment_round_trips():
    iv = (7).to_bytes(16, "big")
    assert decrypt_segment(_encrypt(b"ID3 audio bytes", iv), KEY, iv) == b"ID3 audio bytes"


def test_http_getter_retries_transient_connection_errors():
    import httpx

    from eikaiwa365.hls import http_getter

    attempts = []

    def handler(request):
        attempts.append(request.url)
        if len(attempts) < 3:
            raise httpx.ConnectError("tlsv1 alert internal error")
        return httpx.Response(200, content=b"ok")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        get = http_getter(client, retries=3, backoff=0)
        assert get("https://x/seg.aac") == b"ok"
    assert len(attempts) == 3


def test_fetch_stream_follows_master_and_concatenates_decrypted_segments():
    files = {
        BASE + "index.m3u8": MASTER.encode(),
        BASE + "index_48k.m3u8?sid=abc": MEDIA.encode(),
        BASE + "serve.key?sid=abc": KEY,
        BASE + "seg_00001.aac?sid=abc": _encrypt(b"one-", (1).to_bytes(16, "big")),
        BASE + "seg_00002.aac?sid=abc": _encrypt(b"two", (2).to_bytes(16, "big")),
    }
    assert fetch_stream(BASE + "index.m3u8", files.__getitem__) == b"one-two"
