import pytest

from eikaiwa365.nhk import (
    Episode,
    parse_detail_url,
    parse_episodes,
    select_week,
    series_api_url,
)

DETAIL_URL = "https://www.nhk.or.jp/radio/ondemand/detail.html?p=PMMJ59J6N2_01"


def test_parse_detail_url_extracts_site_and_corner():
    assert parse_detail_url(DETAIL_URL) == ("PMMJ59J6N2", "01")


def test_parse_detail_url_rejects_url_without_p():
    with pytest.raises(ValueError):
        parse_detail_url("https://www.nhk.or.jp/radio/ondemand/detail.html")


def test_series_api_url():
    assert series_api_url("PMMJ59J6N2", "01") == (
        "https://www.nhk.or.jp/radio-api/app/v1/web/ondemand/series"
        "?site_id=PMMJ59J6N2&corner_site_id=01"
    )


def _ep(title, onair, url):
    return {"program_title": title, "onair_date": onair, "stream_url": url}


SAMPLE = {
    "title": "ラジオ英会話",
    "episodes": [
        _ep("Lesson 160", "11月21日(金)午後3:15放送", "https://x/160.m3u8"),
        _ep("Lesson 159", "11月20日(木)午後3:15放送", "https://x/159.m3u8"),
        _ep("Lesson 158", "11月19日(水)午後3:15放送", "https://x/158.m3u8"),
        _ep("Lesson 157", "11月18日(火)午後3:15放送", "https://x/157.m3u8"),
        _ep("Lesson 156", "11月17日(月)午後3:15放送", "https://x/156.m3u8"),
        _ep("Lesson 155", "11月14日(金)午後3:15放送", "https://x/155.m3u8"),
    ],
}


def test_parse_episodes_reads_title_date_and_stream():
    eps = parse_episodes(SAMPLE)
    assert eps[0] == Episode(
        title="Lesson 160",
        month=11,
        day=21,
        weekday="金",
        stream_url="https://x/160.m3u8",
    )
    assert len(eps) == 6


def test_parse_episodes_skips_entries_without_stream_url():
    data = {"episodes": [{"program_title": "x", "onair_date": "11月21日(金)"}]}
    assert parse_episodes(data) == []


def test_select_week_returns_latest_mon_to_fri_in_order():
    week = select_week(parse_episodes(SAMPLE))
    assert [e.title for e in week] == [
        "Lesson 156",
        "Lesson 157",
        "Lesson 158",
        "Lesson 159",
        "Lesson 160",
    ]


def test_select_week_accepts_oldest_first_listing():
    # The live API lists the on-demand episodes oldest first.
    oldest_first = list(reversed(parse_episodes(SAMPLE)))
    assert [e.title for e in select_week(oldest_first)] == [
        "Lesson 156",
        "Lesson 157",
        "Lesson 158",
        "Lesson 159",
        "Lesson 160",
    ]


def test_select_week_fails_when_week_incomplete():
    eps = parse_episodes({"episodes": SAMPLE["episodes"][1:]})
    with pytest.raises(ValueError):
        select_week(eps)
