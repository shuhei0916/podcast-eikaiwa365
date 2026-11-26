"""Audio download (ffmpeg, HLS) and transcription (faster-whisper)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Iterable, Protocol


class Segment(Protocol):
    start: float
    end: float
    text: str


def ffmpeg_download_cmd(stream_url: str, out: Path) -> list[str]:
    return [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", stream_url,
        "-vn", "-ac", "1", "-ar", "16000", "-b:a", "64k",
        str(out),
    ]


def download(stream_url: str, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(ffmpeg_download_cmd(stream_url, out), check=True)
    return out


def format_transcript(segments: Iterable[Segment]) -> str:
    lines = []
    for seg in segments:
        m, s = divmod(int(seg.start), 60)
        lines.append(f"[{m:02d}:{s:02d}] {seg.text.strip()}")
    return "\n".join(lines) + "\n"


def transcribe(audio: Path, model_size: str = "large-v3", device: str = "auto") -> str:
    """Speech-to-text with faster-whisper (install with `uv sync --extra transcribe`)."""
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device=device, compute_type="auto")
    # The show mixes Japanese narration and English dialogue; leave language
    # detection to Whisper per file and keep the multilingual model.
    segments, _info = model.transcribe(str(audio), vad_filter=True, multilingual=True)
    return format_transcript(segments)
