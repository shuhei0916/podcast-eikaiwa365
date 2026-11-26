"""Rebuild one week (Mon–Fri, 5 lessons) of ラジオ英会話 into 7 daily scripts with Claude."""

from __future__ import annotations

import json

from pydantic import BaseModel, Field

from .nhk import WEEKDAYS

MODEL = "claude-opus-5-5"
BETAS = ["server-side-fallback-2026-07-01"]
EPISODE_MINUTES = 10

SYSTEM_INSTRUCTIONS = f"""\
あなたは NHK「ラジオ英会話」を教材にした、個人学習用ポッドキャストの台本作家です。
下の <lessons> に、ある 1 週間（月〜金）の 5 回分の放送の文字起こしがあります
（自動文字起こしなので誤認識を含みます。文脈から正しく補ってください）。

目的: この 5 回分の学習内容を、1 日 1 本・7 日分のエピソードに再構成すること。
- 各エピソードは約 {EPISODE_MINUTES} 分（読み上げで日本語・英語あわせて約 2,500〜3,000 字相当）。
- 構成は原番組と同じ流れにする: オープニング → 今日のダイアログ → ダイアログの解説 →
  キーフレーズ／文法のポイント → 練習（言い換え・口に出す練習）→ 今日のまとめ・クロージング。
- 5 回分の表現・文法・例文を 7 日に配分する。各日は単体で完結し、後半の日では前の日の
  表現を復習として織り込む。原番組にない新しい知識を大量に足さない。
- ダイアログは原番組の場面・表現を土台にしつつ、7 日に合わせて書き直してよい。
- 台本は TTS で読み上げる。各行を話者ラベルで始める:
  [NARRATOR] 日本語の解説役 / [A] [B] ダイアログの話者（英語）。
  ト書き・記号・URL・絵文字は入れない。
"""


class DayPlan(BaseModel):
    day: int = Field(description="1〜7")
    title: str
    focus: str = Field(description="その日の学習の焦点（文法・場面）")
    key_expressions: list[str]
    source_lessons: list[int] = Field(description="素材にする放送回 1〜5（月=1）")


class WeekPlan(BaseModel):
    days: list[DayPlan]


def build_source_block(transcripts: list[tuple[str, str]]) -> str:
    if len(transcripts) != 5:
        raise ValueError(f"月〜金の 5 回分が必要です（{len(transcripts)} 回分）")
    parts = ["<lessons>"]
    for i, ((title, text), wd) in enumerate(zip(transcripts, WEEKDAYS), start=1):
        parts.append(f'<lesson number="{i}" weekday="{wd}" title="{title}">\n{text}\n</lesson>')
    parts.append("</lessons>")
    return "\n".join(parts)


def _system(transcripts):
    # Identical across all 8 requests so the transcripts are cached once.
    text = SYSTEM_INSTRUCTIONS + "\n" + build_source_block(transcripts)
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def _check(response):
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude がリクエストを拒否しました")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("出力が max_tokens で途切れました")


def plan_week(client, transcripts: list[tuple[str, str]]) -> WeekPlan:
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        betas=BETAS,
        fallbacks="default",
        output_config={"effort": "high"},
        system=_system(transcripts),
        messages=[{"role": "user", "content": "7 日分の構成案を作ってください。"}],
        output_format=WeekPlan,
    )
    _check(response)
    plan = response.parsed_output
    if [d.day for d in plan.days] != list(range(1, 8)):
        raise ValueError(f"7 日分の構成になっていません: {[d.day for d in plan.days]}")
    return plan


def write_day_script(client, transcripts, plan: WeekPlan, day: int) -> str:
    day_plan = plan.days[day - 1]
    prompt = (
        "7 日分の構成案:\n"
        + json.dumps(plan.model_dump(), ensure_ascii=False, indent=1)
        + f"\n\nこの構成案のうち Day {day}「{day_plan.title}」の台本を全文書いてください。"
        "台本本文だけを出力してください。"
    )
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=64000,
        betas=BETAS,
        fallbacks="default",
        output_config={"effort": "high"},
        system=_system(transcripts),
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        response = stream.get_final_message()
    _check(response)
    return "".join(b.text for b in response.content if b.type == "text").strip()


def restructure(client, transcripts) -> tuple[WeekPlan, list[str]]:
    plan = plan_week(client, transcripts)
    scripts = [write_day_script(client, transcripts, plan, d) for d in range(1, 8)]
    return plan, scripts
