import json

from eikaiwa365 import cli
from eikaiwa365.nhk import Episode
from tests.test_restructure import FakeClient

WEEK = [
    Episode(title=f"Lesson {i}", month=11, day=16 + i, weekday=w, stream_url=f"https://x/{i}.m3u8")
    for i, w in enumerate("月火水木金", start=1)
]


def test_fetch_week_downloads_and_transcribes_each_episode(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "fetch_series", lambda url: {"episodes": []})
    monkeypatch.setattr(cli, "parse_episodes", lambda data: WEEK)
    monkeypatch.setattr(cli, "select_week", lambda eps: eps)
    downloaded = []
    monkeypatch.setattr(cli, "download", lambda url, out: downloaded.append((url, out)) or out)
    monkeypatch.setattr(cli, "transcribe", lambda path, **kw: f"text of {path.stem}")

    week_dir = cli.fetch_week("https://www.nhk.or.jp/radio/ondemand/detail.html?p=PMMJ59J6N2_01", tmp_path)

    assert week_dir == tmp_path / "1117"
    assert len(downloaded) == 5
    meta = json.loads((week_dir / "episodes.json").read_text(encoding="utf-8"))
    assert [m["title"] for m in meta] == [f"Lesson {i}" for i in range(1, 6)]
    assert (week_dir / "transcripts" / "1121.txt").read_text(encoding="utf-8") == "text of 1121"


def test_fetch_week_writes_japanese_as_utf8(tmp_path, monkeypatch):
    week = [Episode("英会話 第1回", e.month, e.day, e.weekday, e.stream_url) for e in WEEK]
    monkeypatch.setattr(cli, "fetch_series", lambda url: {})
    monkeypatch.setattr(cli, "parse_episodes", lambda data: week)
    monkeypatch.setattr(cli, "select_week", lambda eps: eps)
    monkeypatch.setattr(cli, "download", lambda url, out: out)
    monkeypatch.setattr(cli, "transcribe", lambda path, **kw: "こんにちは")

    week_dir = cli.fetch_week("https://www.nhk.or.jp/radio/ondemand/detail.html?p=PMMJ59J6N2_01", tmp_path)

    assert "英会話 第1回" in (week_dir / "episodes.json").read_bytes().decode("utf-8")
    assert (week_dir / "transcripts" / "1121.txt").read_bytes().decode("utf-8") == "こんにちは"


def test_fetch_week_skips_existing_audio_and_transcripts(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "fetch_series", lambda url: {})
    monkeypatch.setattr(cli, "parse_episodes", lambda data: WEEK)
    monkeypatch.setattr(cli, "select_week", lambda eps: eps)
    week_dir = tmp_path / "1117"
    (week_dir / "audio").mkdir(parents=True)
    (week_dir / "transcripts").mkdir()
    for e in WEEK:
        (week_dir / "audio" / f"{e.slug}.mp3").write_bytes(b"")
        (week_dir / "transcripts" / f"{e.slug}.txt").write_text("cached")
    monkeypatch.setattr(cli, "download", lambda *a: (_ for _ in ()).throw(AssertionError))
    monkeypatch.setattr(cli, "transcribe", lambda *a, **k: (_ for _ in ()).throw(AssertionError))
    cli.fetch_week("https://www.nhk.or.jp/radio/ondemand/detail.html?p=PMMJ59J6N2_01", tmp_path)


def test_main_fetch_passes_model_size_and_device_to_whisper(monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "fetch_week", lambda url, **kw: calls.append((url, kw)) or "out")
    cli.main(["fetch", "https://x?p=A_01", "--model-size", "medium", "--device", "cpu"])
    assert calls == [("https://x?p=A_01", {"model_size": "medium", "device": "cpu"})]


def test_restructure_week_writes_plan_and_seven_scripts(tmp_path):
    week_dir = tmp_path / "1117"
    (week_dir / "transcripts").mkdir(parents=True)
    meta = [{"title": e.title, "slug": e.slug} for e in WEEK]
    (week_dir / "episodes.json").write_text(json.dumps(meta))
    for e in WEEK:
        (week_dir / "transcripts" / f"{e.slug}.txt").write_text(f"t {e.slug}")

    client = FakeClient()
    cli.restructure_week(week_dir, client)

    assert "t 1121" in client.calls[0][1]["system"][0]["text"]
    plan = json.loads((week_dir / "scripts" / "plan.json").read_text(encoding="utf-8"))
    assert len(plan["days"]) == 7
    assert sorted(p.name for p in (week_dir / "scripts").glob("day*.txt")) == [
        f"day{d}.txt" for d in range(1, 8)
    ]
