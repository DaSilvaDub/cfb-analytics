"""Slate YARDAGE count is playable rows. Held rows stay on the report."""

from __future__ import annotations

from dataclasses import replace

from cfb_analytics.features.over_confidence import (
    PUBLISH_HELD,
    PUBLISH_PLAYABLE,
    OverConfidencePick,
)
from cfb_analytics.reporting.slate import SlateReport, render_slate_report, slate_report_json


def _row(*, rank: int, pick: str, publish_status: str) -> OverConfidencePick:
    return OverConfidencePick(
        rank=rank,
        game_id="cfbd:1",
        game_label="Away at Home",
        kickoff_et="7:00 p.m.",
        market="team_rushing_yards",
        pick=pick,
        team_id="cfbd:1",
        side="OVER",
        line=99.5,
        projected=140.0,
        over_prob=0.62,
        confidence=6.0,
        tier="LEAN",
        inclusion_reasons=("ap_top_25",),
        flags=("inferred_mark",),
        family="favorite_team_rush",
        kickoff_utc="2026-12-06T00:00:00+00:00",
        publish_status=publish_status,
        hold_reason="no_spread_consensus" if publish_status == PUBLISH_HELD else None,
    )


def _report(rows: list[OverConfidencePick]) -> SlateReport:
    return SlateReport(
        slate_date="2026-12-05",
        games=1,
        rows={},
        yardage=rows,
        yardage_source="published snapshot",
    )


def test_held_only_yardage_counts_as_zero() -> None:
    """A slate whose OVER rows are all held has no playable yardage."""
    rows = [
        _row(rank=1, pick="Home rush", publish_status=PUBLISH_HELD),
        _row(rank=2, pick="Home rec", publish_status=PUBLISH_HELD),
    ]
    report = _report(rows)

    assert report.counts()["YARDAGE"] == 0

    text = render_slate_report(report)
    assert "rushing / receiving overs: 0" in text
    assert "Home rush" in text
    assert "Home rec" in text
    assert "(no ranked-slate OVER candidates)" not in text

    payload = slate_report_json(report)
    assert payload["counts"]["YARDAGE"] == 0
    assert [pick["publish_status"] for pick in payload["yardage_overs"]["picks"]] == [
        PUBLISH_HELD,
        PUBLISH_HELD,
    ]


def test_yardage_count_keeps_playable_rows() -> None:
    held = _row(rank=1, pick="Home rush", publish_status=PUBLISH_HELD)
    playable = replace(
        held, rank=2, pick="Home rec", publish_status=PUBLISH_PLAYABLE, hold_reason=None
    )
    assert _report([held, playable]).counts()["YARDAGE"] == 1
