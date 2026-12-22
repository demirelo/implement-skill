"""Handoff markdown: untrusted fields stay literal, and non-green never reads as ready."""

import html
import re
from types import SimpleNamespace

import pytest

from implement_skill import handoff

HOSTILE = (
    "a|b\\|c\r\n| forged | green |\n**bold** _em_ `code` ~~gone~~ <b>tag</b> <br> "
    "[link](https://e.test/x*y) &amp; www.e.test"
)
LITERAL = "\n".join(HOSTILE.splitlines())


def _decode(rendered):
    """Recover the text a reader sees from an encoded fragment."""
    return html.unescape(rendered.replace("<br>", "\n"))


def _review(routed=(), escalated=(), advisory=()):
    return SimpleNamespace(routed=list(routed), escalated=list(escalated), advisory=list(advisory))


def _body(**overrides):
    args = dict(goal="Goal", consensus_notes="Notes", acceptance_k=1, acceptance_n=1,
                review=_review(), tier_label="green")
    args.update(overrides)
    return handoff.render_pr_body(**args)


def _candidate(**overrides):
    candidate = dict(name="opus", status="green", turns=2, diff_size=3, why_stopped="done")
    candidate.update(overrides)
    return candidate


def _assert_literal_cell(cell):
    assert not re.search(r"[\\`*~\[\]]", cell)
    assert _decode(cell) == LITERAL


@pytest.mark.parametrize("label", ["yellow", "red", "unknown", "", None])
def test_non_green_without_decisions_is_not_ready(label):
    body = _body(tier_label=label)
    assert "ready for review" not in body
    assert "- Tier is not green" in body


def test_green_without_decisions_is_still_ready():
    assert "- None — ready for review." in _body()


def test_undeclared_evidence_is_yellow_and_not_ready():
    evidence, ids = {"AC-1": True, "AC-2": True}, ("AC-1",)
    label = handoff.tier(acceptance_green=True, regate_passed=True, review=_review(),
                         acceptance_evidence=evidence, acceptance_ids=ids)
    assert label == "yellow"
    body = _body(tier_label=label, acceptance_evidence=evidence, acceptance_ids=ids)
    assert "ready for review" not in body


def test_explicit_decision_is_kept_without_fallback():
    body = _body(tier_label="yellow", review=_review(escalated=[object()]))
    assert "- 1 finding(s) need human verification" in body
    assert "Tier is not green" not in body


def test_evidence_id_is_one_literal_cell():
    body = _body(acceptance_evidence={HOSTILE: True}, acceptance_ids=(HOSTILE,))
    rows = [line for line in body.splitlines() if line.startswith("| a")]
    assert len(rows) == 1
    _, cell, status, _ = rows[0].split("|")
    _assert_literal_cell(cell.strip())
    assert status.strip() == "green"
    assert "| forged |" not in body


def test_trace_fields_are_literal():
    out = handoff.render_decision_trace({
        "winner": HOSTILE, "winner_size": 3, "margin": None,
        "candidates": [_candidate(name=HOSTILE, why_stopped=HOSTILE, winner=True, reverted=[HOSTILE])],
    })
    lines = out.splitlines()
    assert len(lines) == 9
    assert _decode(lines[1]) == f"🏆 **{LITERAL}** won (uncontested) — 3-line diff."
    cells = [cell.strip() for cell in lines[5].split("|")[1:-1]]
    assert len(cells) == 5
    assert cells[0].startswith("🏆 ")
    _assert_literal_cell(cells[0][len("🏆 "):])
    assert cells[1:4] == ["green", "2", "3"]
    _assert_literal_cell(cells[4])
    assert _decode(lines[8]) == f"- {LITERAL}: {LITERAL}"


def test_degraded_builder_names_are_literal():
    body = _body(trace={"unavailable": [HOSTILE],
                        "candidates": [_candidate(name=HOSTILE, status="failed")]})
    lines = [line for line in body.splitlines() if line.startswith("- Builder(s)")]
    assert len(lines) == 2
    for line in lines:
        _assert_literal_cell(line.split(": ", 1)[1])


@pytest.mark.parametrize("value", [
    "opus-high", "test_foo_bar", "R&D: 5 > 3 (ok)", "cannot-verify", "#12", "-1", 12, None,
])
def test_plain_values_are_unchanged(value):
    assert handoff._literal(value) == str(value)


@pytest.mark.parametrize("value", ["# heading", "- item", "+ item", "1. item", "> quote"])
def test_leading_block_markers_are_neutralized(value):
    rendered = handoff._literal(value)
    assert rendered.startswith("&#")
    assert html.unescape(rendered) == value


def test_authored_goal_and_consensus_markdown_is_untouched():
    goal, notes = "**Ship** it\n\n- a | b", "| x | y |\n|---|---|\n| `1` | _2_ |"
    body = _body(goal=goal, consensus_notes=notes)
    assert f"## Goal\n{goal}\n\n" in body
    assert f"## Plan & consensus\n{notes}\n\n" in body
