"""``capture-outlier-feeds``: the feeds stage on its own, for a local scheduled run.

CI never runs the Outlier leg (the token lives 24h and refreshing it needs an email code), so
shadow history only accrues from a local run with a fresh session. That run must be quiet on
an expired session and loud on a real failure.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from cfb_analytics import cli, daily
from cfb_analytics.errors import AuthRequiredError, SourceError
from cfb_analytics.utils import FOOTBALL_TZ

NOW = datetime(2026, 12, 5, 8, tzinfo=FOOTBALL_TZ)


def _report(status: str, detail: str = "") -> daily.DailyReport:
    report = daily.DailyReport(started_utc="2026-12-05T00:00:00+00:00")
    report.outcomes.append(daily.SourceOutcome("outlier_feeds", status, detail))  # type: ignore[arg-type]
    return report


def test_command_is_registered():
    parser = cli.build_parser()
    args = parser.parse_args(["capture-outlier-feeds"])

    assert args.command == "capture-outlier-feeds"


def test_with_no_stored_slate_it_skips_without_calling_outlier(conn, monkeypatch):
    def boom(*_a: Any, **_k: Any) -> None:
        raise AssertionError("must not call Outlier with nothing to capture")

    monkeypatch.setattr(daily, "_run_outlier_feeds", boom)

    report = daily.run_outlier_feeds_only(conn, now=NOW)

    outcome = report.outcomes[0]
    assert outcome.name == "outlier_feeds" and outcome.status == "skipped"
    assert "no stored slates" in outcome.detail


def test_it_runs_the_stage_for_the_slates_in_the_window(conn, monkeypatch):
    seen: dict[str, Any] = {}

    def fake_stage(_conn: Any, report: daily.DailyReport, slates: list[str], **_k: Any) -> None:
        seen["slates"] = slates
        report.outcomes.append(daily.SourceOutcome("outlier_feeds", "ok", "captured"))

    monkeypatch.setattr(daily, "slates_in_window", lambda _conn, now=None: ["2026-12-05"])
    monkeypatch.setattr(daily, "_run_outlier_feeds", fake_stage)

    report = daily.run_outlier_feeds_only(conn, now=NOW)

    assert seen["slates"] == ["2026-12-05"]
    assert report.slates == ["2026-12-05"]
    assert report.outcomes[0].status == "ok"


@pytest.mark.parametrize(
    ("status", "code"),
    [("ok", 0), ("skipped", 0), ("failed", 1)],
)
def test_exit_code_is_quiet_for_skipped_and_loud_for_failed(monkeypatch, status, code, capsys):
    monkeypatch.setattr(daily, "run_outlier_feeds_only", lambda *_a, **_k: _report(status, "d"))

    assert cli.main(["capture-outlier-feeds"]) == code
    assert f"outlier_feeds: {status}" in capsys.readouterr().out


def test_a_skipped_session_tells_the_operator_how_to_fix_it(monkeypatch, capsys):
    monkeypatch.setattr(
        daily, "run_outlier_feeds_only", lambda *_a, **_k: _report("skipped", "session expired")
    )

    cli.main(["capture-outlier-feeds"])

    assert "refresh" in capsys.readouterr().out.lower()


def test_auth_and_source_errors_inside_the_stage_never_escape(conn, monkeypatch):
    monkeypatch.setattr(daily, "slates_in_window", lambda _conn, now=None: ["2026-12-05"])
    for exc, status in ((AuthRequiredError("expired"), "skipped"), (SourceError("503"), "failed")):

        def client_factory(*_a: Any, _exc: Exception = exc, **_k: Any) -> Any:
            raise _exc

        monkeypatch.setattr("cfb_analytics.sources.outlier.OutlierClient", client_factory)
        report = daily.run_outlier_feeds_only(conn, now=NOW)
        assert report.outcomes[-1].status == status
