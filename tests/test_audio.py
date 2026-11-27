from pathlib import Path

from eikaiwa365.audio import ffmpeg_download_cmd, format_transcript


def test_ffmpeg_download_cmd_converts_hls_to_mono_16k_mp3():
    cmd = ffmpeg_download_cmd("https://x/index.m3u8", Path("data/audio/1117.mp3"))
    assert cmd[0] == "ffmpeg"
    assert cmd[cmd.index("-i") + 1] == "https://x/index.m3u8"
    assert cmd[cmd.index("-ac") + 1] == "1"
    assert cmd[cmd.index("-ar") + 1] == "16000"
    assert cmd[-1] == str(Path("data/audio/1117.mp3"))
    assert "-y" in cmd


def test_download_decrypts_stream_then_converts_local_file(tmp_path, monkeypatch):
    from eikaiwa365 import audio

    monkeypatch.setattr(audio, "fetch_stream", lambda url, get: b"aac-bytes")
    runs = []

    def fake_run(cmd, check):
        runs.append((cmd, Path(cmd[cmd.index("-i") + 1]).read_bytes()))

    monkeypatch.setattr(audio.subprocess, "run", fake_run)

    out = tmp_path / "audio" / "1123.mp3"
    assert audio.download("https://x/index.m3u8", out) == out

    ((cmd, raw_bytes),) = runs
    assert raw_bytes == b"aac-bytes"
    assert cmd[-1] == str(out)


class Seg:
    def __init__(self, start, end, text):
        self.start, self.end, self.text = start, end, text


def test_format_transcript_adds_timestamps_and_strips():
    segs = [Seg(0.0, 3.2, " Hello. "), Seg(65.5, 70.0, "こんにちは")]
    assert format_transcript(segs) == "[00:00] Hello.\n[01:05] こんにちは\n"
