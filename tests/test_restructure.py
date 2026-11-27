from types import SimpleNamespace

import pytest

from eikaiwa365.restructure import (
    MODEL,
    DayPlan,
    WeekPlan,
    build_source_block,
    plan_week,
    restructure,
    write_day_script,
)

TRANSCRIPTS = [(f"Lesson {i}", f"transcript {i}") for i in range(1, 6)]


def _plan():
    return WeekPlan(
        days=[
            DayPlan(day=d, title=f"Day {d}", focus="f", key_expressions=["x"], source_lessons=[1])
            for d in range(1, 8)
        ]
    )


class FakeStream:
    def __init__(self, text):
        self._text = text

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return SimpleNamespace(
            stop_reason="end_turn",
            content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=self._text)],
        )


class FakeClient:
    def __init__(self, plan=None, stop_reason="end_turn"):
        self.calls = []
        self._plan = plan or _plan()
        self._stop = stop_reason
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse, stream=self._stream))

    def _parse(self, **kw):
        self.calls.append(("parse", kw))
        return SimpleNamespace(parsed_output=self._plan, stop_reason=self._stop)

    def _stream(self, **kw):
        self.calls.append(("stream", kw))
        return FakeStream(f"script for {kw['messages'][0]['content'][-30:]}")


def test_build_source_block_numbers_lessons_mon_to_fri():
    block = build_source_block(TRANSCRIPTS)
    assert '<lesson number="1" weekday="月" title="Lesson 1">' in block
    assert '<lesson number="5" weekday="金" title="Lesson 5">' in block
    assert "transcript 3" in block


def test_build_source_block_requires_five_lessons():
    with pytest.raises(ValueError):
        build_source_block(TRANSCRIPTS[:4])


def test_plan_week_uses_latest_model_and_structured_output():
    client = FakeClient()
    plan = plan_week(client, TRANSCRIPTS)
    assert len(plan.days) == 7
    _, kw = client.calls[0]
    assert kw["model"] == MODEL == "claude-opus-5-5"
    assert kw["output_format"] is WeekPlan
    assert "transcript 5" in kw["system"][0]["text"]


def test_plan_week_rejects_wrong_day_count():
    bad = WeekPlan(days=_plan().days[:6])
    with pytest.raises(ValueError):
        plan_week(FakeClient(plan=bad), TRANSCRIPTS)


def test_plan_week_raises_on_refusal():
    with pytest.raises(RuntimeError):
        plan_week(FakeClient(stop_reason="refusal"), TRANSCRIPTS)


def test_write_day_script_returns_text_and_shares_cached_system_prompt():
    client = FakeClient()
    plan = _plan()
    text = write_day_script(client, TRANSCRIPTS, plan, 3)
    assert text.startswith("script for")
    _, kw = client.calls[0]
    assert kw["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "Day 3" in kw["messages"][0]["content"]


def test_restructure_produces_seven_scripts():
    client = FakeClient()
    plan, scripts = restructure(client, TRANSCRIPTS)
    assert len(scripts) == 7
    assert [c[0] for c in client.calls] == ["parse"] + ["stream"] * 7
    # identical system prompt across calls so the transcripts are cached once
    systems = {c[1]["system"][0]["text"] for c in client.calls}
    assert len(systems) == 1


def test_system_instructions_come_from_shared_prompt_file():
    from pathlib import Path

    from eikaiwa365.restructure import SYSTEM_INSTRUCTIONS

    prompt = (Path(__file__).parents[1] / "prompts" / "restructure-week.md").read_text(encoding="utf-8")
    assert SYSTEM_INSTRUCTIONS in prompt
    assert "[NARRATOR]" in SYSTEM_INSTRUCTIONS
