"""NHK らじる★らじる 聴き逃し (on-demand) API helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

API_BASE = "https://www.nhk.or.jp/radio-api/app/v1/web/ondemand/series"
WEEKDAYS = ["月", "火", "水", "木", "金"]
_ONAIR_RE = re.compile(r"(\d{1,2})月(\d{1,2})日\((.)\)")


@dataclass(frozen=True)
class Episode:
    title: str
    month: int
    day: int
    weekday: str
    stream_url: str

    @property
    def slug(self) -> str:
        return f"{self.month:02d}{self.day:02d}"


def parse_detail_url(url: str) -> tuple[str, str]:
    """`detail.html?p=PMMJ59J6N2_01` -> ("PMMJ59J6N2", "01")."""
    values = parse_qs(urlparse(url).query).get("p")
    if not values or "_" not in values[0]:
        raise ValueError(f"URL に p=<site_id>_<corner_id> がありません: {url}")
    site_id, corner = values[0].rsplit("_", 1)
    return site_id, corner


def series_api_url(site_id: str, corner_site_id: str) -> str:
    return f"{API_BASE}?site_id={site_id}&corner_site_id={corner_site_id}"


def parse_episodes(data: dict) -> list[Episode]:
    episodes = []
    for raw in data.get("episodes", []):
        stream_url = raw.get("stream_url")
        match = _ONAIR_RE.search(raw.get("onair_date", ""))
        if not stream_url or not match:
            continue
        month, day, weekday = match.groups()
        episodes.append(
            Episode(
                title=raw.get("program_title") or raw.get("program_sub_title", ""),
                month=int(month),
                day=int(day),
                weekday=weekday,
                stream_url=stream_url,
            )
        )
    return episodes


def select_week(episodes: list[Episode]) -> list[Episode]:
    """Return the most recent Mon–Fri run, in broadcast order.

    The listing may be newest first or oldest first (the live API is oldest first).
    """
    target = list(reversed(WEEKDAYS))  # 金木水火月
    for newest_first in (episodes, list(reversed(episodes))):
        for i in range(len(newest_first) - 4):
            window = newest_first[i : i + 5]
            if [e.weekday for e in window] == target:
                return list(reversed(window))
    raise ValueError("月〜金がそろった週が見つかりません")
