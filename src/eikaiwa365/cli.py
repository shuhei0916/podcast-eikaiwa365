"""Command line entry point.

    eikaiwa365 fetch <ondemand-detail-url>   # download + transcribe Mon–Fri
    eikaiwa365 restructure data/weeks/<mmdd>  # 5 lessons -> 7 daily scripts
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

import httpx

from .audio import download, transcribe
from .nhk import parse_detail_url, parse_episodes, select_week, series_api_url
from .restructure import restructure

DATA_DIR = Path("data/weeks")


def fetch_series(detail_url: str) -> dict:
    url = series_api_url(*parse_detail_url(detail_url))
    response = httpx.get(url, timeout=30, headers={"User-Agent": "eikaiwa365"})
    response.raise_for_status()
    return response.json()


def fetch_week(detail_url: str, data_dir: Path = DATA_DIR, **whisper) -> Path:
    week = select_week(parse_episodes(fetch_series(detail_url)))
    week_dir = data_dir / week[0].slug
    (week_dir / "audio").mkdir(parents=True, exist_ok=True)
    (week_dir / "transcripts").mkdir(exist_ok=True)
    meta = [{**asdict(e), "slug": e.slug} for e in week]
    (week_dir / "episodes.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")

    for ep in week:
        audio = week_dir / "audio" / f"{ep.slug}.mp3"
        text = week_dir / "transcripts" / f"{ep.slug}.txt"
        if not audio.exists():
            print(f"download {ep.slug} {ep.title}")
            download(ep.stream_url, audio)
        if not text.exists():
            print(f"transcribe {ep.slug}")
            text.write_text(transcribe(audio, **whisper), encoding="utf-8")
    return week_dir


def restructure_week(week_dir: Path, client) -> Path:
    meta = json.loads((week_dir / "episodes.json").read_text(encoding="utf-8"))
    transcripts = [
        (m["title"], (week_dir / "transcripts" / f"{m['slug']}.txt").read_text(encoding="utf-8")) for m in meta
    ]
    plan, scripts = restructure(client, transcripts)
    out = week_dir / "scripts"
    out.mkdir(exist_ok=True)
    (out / "plan.json").write_text(plan.model_dump_json(indent=1), encoding="utf-8")
    for day, script in enumerate(scripts, start=1):
        (out / f"day{day}.txt").write_text(script + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="eikaiwa365")
    sub = parser.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fetch", help="1 週間分（月〜金）を取得して文字起こし")
    f.add_argument("url")
    f.add_argument("--model-size", default="large-v3")
    f.add_argument("--device", default="auto", help="auto / cpu / cuda（CUDA 未導入なら cpu）")
    r = sub.add_parser("restructure", help="5 回分を 7 日分の台本に再構成")
    r.add_argument("week_dir", type=Path)
    args = parser.parse_args(argv)

    if args.command == "fetch":
        print(fetch_week(args.url, model_size=args.model_size, device=args.device))
    else:
        import anthropic

        print(restructure_week(args.week_dir, anthropic.Anthropic()))


if __name__ == "__main__":
    main()
