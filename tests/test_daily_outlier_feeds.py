"""The daily ``outlier_feeds`` stage is best-effort: it records a shadow file and never gates."""

from __future__ import annotations

import json
from typing import Any

import pytest

from cfb_analytics import daily
from cfb_analytics.errors import AuthRequiredError, SourceError
from tests.test_outlier_feeds_capture import ARB, EV_ROW, INSIGHT_TEAM, MATCHUP, SPREAD_ROW

SLATE = "2026-12-05"


class _Client:
    def __init__(self, *, ev: Any = None, schedule: Any = None) -> None:
        self.ev = {"opportunities": [EV_ROW, SPREAD_ROW]} if ev is None else ev
        self.schedule = [{"eventId": "E1"}] if schedule is None else schedule

    def fetch_schedule(self) -> list[dict[str, Any]]:
        if isinstance(self.schedule, Exception):
            raise self.schedule
        return self.schedule  # type: ignore[no-any-return]

    def fetch_popular_bets(self) -> dict[str, Any]:
        return {"content": {"bets": []}}

    def fetch_positive_ev(self, **_: Any) -> dict[str, Any]:
        if isinstance(self.ev, Exception):
            raise self.ev
        return self.ev  # type: ignore[no-any-return]

    def fetch_arbitrage(self) -> dict[str, Any]:
        return {"opportunities": [ARB]}

    def fetch_event_insights(self, event_id: str) -> list[dict[str, Any]]:
        return [INSIGHT_TEAM]

    def fetch_event_matchup(self, event_id: str) -> dict[str, Any]:
        return MATCHUP


@pytest.fixture
def stage(monkeypatch, tmp_path, conn):
    monkeypatch.setattr(daily.paths, "report_dir", lambda slate: tmp_path / slate)
    monkeypatch.setattr(
        "cfb_analytics.ingest.outlier_feeds.resolve_slate_game_ids",
        lambda _conn, _events, _slate: ({"E1": "cfbd:9"}, ["E2"]),
    )

    def run(client: Any) -> daily.DailyReport:
        report = daily.DailyReport(started_utc="2026-12-05T00:00:00+00:00")
        daily._run_outlier_feeds(conn, report, [SLATE], client=client)
        return report

    run.tmp_path = tmp_path  # type: ignore[attr-defined]
    return run


def _outcome(report: daily.DailyReport) -> daily.SourceOutcome:
    return next(o for o in report.outcomes if o.name == "outlier_feeds")


def test_writes_one_shadow_file_per_slate_and_reports_ok(stage):
    report = stage(_Client())

    out = _outcome(report)
    assert out.status == "ok"
    path = stage.tmp_path / SLATE / f"{SLATE}-outlier-feeds.json"
    shadow = json.loads(path.read_text(encoding="utf-8"))
    assert shadow["applied"] is False and shadow["slate_date"] == SLATE
    assert shadow["games"][0]["game_id"] == "cfbd:9"
    assert shadow["audit"]["unresolved_events"] == ["E2"]
    assert {r["feed"]: r["status"] for r in shadow["receipts"]}["ev"] == "OK"


def test_a_failing_feed_still_writes_the_file_and_stays_non_fatal(stage):
    report = stage(_Client(ev=SourceError("502")))

    out = _outcome(report)
    assert out.status == "ok" and "ev=FAILED" in out.detail
    shadow = json.loads((stage.tmp_path / SLATE / f"{SLATE}-outlier-feeds.json").read_text("utf-8"))
    assert {r["feed"]: r["status"] for r in shadow["receipts"]}["ev"] == "FAILED"


def test_an_expired_session_is_skipped_not_failed(stage, monkeypatch):
    def expired(*_a, **_k):
        raise AuthRequiredError("expired")

    monkeypatch.setattr("cfb_analytics.sources.outlier.OutlierClient", expired)

    report = stage(None)

    assert _outcome(report).status == "skipped"


def test_a_schedule_failure_is_a_non_required_failure(stage):
    report = stage(_Client(schedule=SourceError("503")))

    assert _outcome(report).status == "failed"
    assert "outlier_feeds" not in daily.REQUIRED_PUBLISH_STAGES
    assert report.mandatory_failures() == []


# --- the real resolver (no stubbing) -------------------------------------------------------

REAL_SLATE = "2026-09-05"


def _ev(event_id: str, outcome_id: str) -> dict[str, Any]:
    return {**SPREAD_ROW, "eventId": event_id, "outcomeId": outcome_id}


def test_real_resolver_maps_events_onto_canonical_games(conn, canonical_slate, schedule_event):
    from cfb_analytics.ingest.outlier_feeds import resolve_slate_game_ids

    stranger = {
        **schedule_event,
        "eventId": "evt-x",
        "home": {"teamId": "t1", "name": "Nowhere", "alias": "NOW", "market": "Nowhere State"},
    }
    other_day = {**schedule_event, "eventId": "evt-y", "scheduledTime": "2026-09-12T23:30:00+00:00"}

    resolved, unresolved = resolve_slate_game_ids(
        conn, [schedule_event, stranger, other_day, {"junk": True}], REAL_SLATE
    )

    assert resolved == {"evt-1": canonical_slate["games"]["evt-1"]}
    assert unresolved == ["evt-x"]  # the other-day event is not on this slate, so not unresolved


def test_stage_end_to_end_with_the_real_resolver(
    conn, canonical_slate, schedule_event, monkeypatch, tmp_path
):
    monkeypatch.setattr(daily.paths, "report_dir", lambda slate: tmp_path / slate)
    client = _Client(
        schedule=[schedule_event],
        ev={"opportunities": [_ev("evt-1", "o-1"), _ev("evt-other", "o-2")]},
    )
    report = daily.DailyReport(started_utc="2026-09-05T00:00:00+00:00")

    daily._run_outlier_feeds(conn, report, [REAL_SLATE], client=client)

    out = _outcome(report)
    assert out.status == "ok" and out.rows == 1
    path = tmp_path / REAL_SLATE / f"{REAL_SLATE}-outlier-feeds.json"
    shadow = json.loads(path.read_text("utf-8"))
    game = shadow["games"][0]
    assert game["game_id"] == canonical_slate["games"]["evt-1"]
    assert game["outlier_event_id"] == "evt-1"
    assert [(ln["proposition"], ln["position"], ln["line"]) for ln in game["lines"]] == [
        ("SPREAD", "HOME", 14.5)
    ]
    assert shadow["audit"]["ev_rows_not_on_slate"] == 1


def test_each_capture_also_leaves_an_immutable_history_snapshot(stage):
    stage(_Client())
    stage(_Client(ev={"opportunities": [SPREAD_ROW]}))

    slate_dir = stage.tmp_path / SLATE
    latest = json.loads((slate_dir / f"{SLATE}-outlier-feeds.json").read_text("utf-8"))
    history = sorted((slate_dir / "outlier-feeds-history").glob("*.json"))

    assert len(history) == 2  # a re-run never overwrites an earlier snapshot
    assert all(":" not in p.name for p in history)  # Windows-safe file names
    assert json.loads(history[-1].read_text("utf-8")) == latest
    assert json.loads(history[0].read_text("utf-8")) != latest
