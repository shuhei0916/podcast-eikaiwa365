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


class Seg:
    def __init__(self, start, end, text):
        self.start, self.end, self.text = start, end, text


def test_format_transcript_adds_timestamps_and_strips():
    segs = [Seg(0.0, 3.2, " Hello. "), Seg(65.5, 70.0, "こんにちは")]
    assert format_transcript(segs) == "[00:00] Hello.\n[01:05] こんにちは\n"
