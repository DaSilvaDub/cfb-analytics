"""Mandatory CFBD legs fail the daily job, including HTTP 429.

On 2026-10-31 the daily job logged FAIL for lines, rankings, Elo, game
scores, and team boxes (all HTTP 429) and OK for player passing, internal
ratings, internal Elo, weather, and the slate report. ``DailyReport.ok`` was
true because any success counted, so the step exited 0 and the partial store
was published.
"""

from __future__ import annotations

import sqlite3
import subprocess
import sys
import textwrap
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pytest

from cfb_analytics import cli, daily
from cfb_analytics.errors import SourceError
from cfb_analytics.ingest import store
from cfb_analytics.ingest.cfbd_boxes import BoxSummary
from cfb_analytics.ingest.cfbd_fundamentals import AdvancedBackfillSummary, EloBackfillSummary
from cfb_analytics.ingest.cfbd_lines import LinesIngestSummary
from cfb_analytics.ingest.cfbd_rankings import RankingsSummary
from cfb_analytics.utils import FOOTBALL_TZ

RATE_LIMIT = "[cfbd] HTTP 429 for https://api.collegefootballdata.com/example"
NOW = datetime(2026, 10, 31, 12, tzinfo=FOOTBALL_TZ)


def _seed_slate_game(conn) -> None:
    store.upsert_team(
        conn, {"team_id": "cfbd:1", "school": "Home U", "alias": "H", "market": "Home U"}
    )
    store.upsert_team(
        conn, {"team_id": "cfbd:2", "school": "Away U", "alias": "A", "market": "Away U"}
    )
    store.upsert_cfbd_game(
        conn,
        {
            "game_id": "cfbd:1",
            "season": 2026,
            "week": 9,
            "season_type": "regular",
            "kickoff_utc": "2026-10-31T23:00:00+00:00",
            "football_date": "2026-10-31",
            "neutral_site": 0,
            "conference_game": 0,
            "home_team_id": "cfbd:1",
            "away_team_id": "cfbd:2",
            "venue_name": None,
            "venue_id": None,
            "status": "scheduled",
            "home_points": None,
            "away_points": None,
            "completed": 0,
            "source": "cfbd",
        },
    )
    store.insert_team_advanced(
        conn,
        [
            {
                "season": 2026,
                "week": 1,
                "team_id": "cfbd:1",
                "side": "off",
                "as_of_utc": "2026-09-01T00:00:00+00:00",
                "provenance_mode": "reconstructed",
                "garbage_excluded": 1,
            }
        ],
    )


def _ok_lines(*_a, **_k):
    return LinesIngestSummary(year=2026, games_seen=1, games_matched=1, odds_rows=1)


def _ok_rankings(*_a, **_k):
    return RankingsSummary(weeks=1, rows=1, unresolved=0)


def _ok_elo(*_a, **_k):
    return EloBackfillSummary(seasons=1, endpoints=1, ratings=1, filtered=0)


def _ok_advanced(*_a, **_k):
    return AdvancedBackfillSummary(seasons=1, endpoints=1, advanced=1, filtered=0)


def _ok_boxes(*_a, **_k):
    return BoxSummary(games=1, rows=2, unresolved=0)


def _rate_limit(*_a, **_k):
    raise SourceError(RATE_LIMIT)


class _GamesClient:
    def __init__(self, *args, **kwargs):
        self.fail = bool(kwargs.get("fail"))

    def fetch_games(self, *args, **kwargs):
        if self.fail:
            raise SourceError(RATE_LIMIT)
        return []


def _patch_legs(monkeypatch, *, failing: str | None) -> None:
    monkeypatch.setattr(daily.config, "has_cfbd_key", lambda: True)
    monkeypatch.setattr(
        "cfb_analytics.ingest.cfbd_lines.ingest_lines",
        _rate_limit if failing == "cfbd" else _ok_lines,
    )
    monkeypatch.setattr(
        "cfb_analytics.ingest.cfbd_rankings.ingest_rankings",
        _rate_limit if failing == "rankings" else _ok_rankings,
    )
    monkeypatch.setattr(
        "cfb_analytics.ingest.cfbd_fundamentals.backfill_elo",
        _rate_limit if failing == "elo" else _ok_elo,
    )
    monkeypatch.setattr(
        "cfb_analytics.ingest.cfbd_fundamentals.backfill_advanced",
        _rate_limit if failing == "advanced" else _ok_advanced,
    )
    monkeypatch.setattr(
        "cfb_analytics.ingest.cfbd_boxes.ingest_completed_boxes",
        _rate_limit if failing == "team_boxes" else _ok_boxes,
    )

    class Client(_GamesClient):
        def __init__(self, *args, **kwargs):
            super().__init__(fail=failing == "game_scores")

    monkeypatch.setattr("cfb_analytics.sources.cfbd.CFBDClient", Client)


def _run(conn, monkeypatch, *, failing: str | None):
    _seed_slate_game(conn)
    _patch_legs(monkeypatch, failing=failing)
    return daily.run_daily(
        conn,
        season=2026,
        with_outlier=False,
        with_weather=False,
        with_player_passing=False,
        now=NOW,
    )


def test_games_fetch_failure_fails_the_schedule_stage(conn, monkeypatch, capsys):
    """A games-fetch exception must fail the schedule stage, not only game_scores.

    ``_run_refresh_scores`` catches the error and used to record ``game_scores``
    alone. The schedule outcome was never written, so the stage looked like it
    had not run. The job still exits 1 because ``game_scores`` is mandatory.
    """
    report = _run(conn, monkeypatch, failing="game_scores")
    code = daily.daily_exit_code(report)
    captured = capsys.readouterr()

    schedule = next(outcome for outcome in report.outcomes if outcome.name == "schedule")
    scores = next(outcome for outcome in report.outcomes if outcome.name == "game_scores")
    assert schedule.status == "failed"
    assert "429" in schedule.detail
    assert scores.status == "failed"
    assert "429" in scores.detail
    assert report.ok is False
    assert code == 1
    assert "::error::mandatory CFBD source game_scores failed" in captured.out


@pytest.mark.parametrize("leg", ["cfbd", "game_scores", "team_boxes", "elo", "advanced"])
def test_http_429_on_each_mandatory_leg_exits_nonzero(conn, monkeypatch, capsys, leg):
    report = _run(conn, monkeypatch, failing=leg)
    code = daily.daily_exit_code(report)
    captured = capsys.readouterr()

    assert any(outcome.status == "ok" for outcome in report.outcomes)
    failed = next(outcome for outcome in report.outcomes if outcome.name == leg)
    assert failed.status == "failed"
    assert "429" in failed.detail
    assert report.ok is False
    assert code == 1
    assert f"::error::mandatory CFBD source {leg} failed" in captured.out
    assert "429" in captured.out


def test_oct31_mix_of_429s_and_successes_exits_nonzero(capsys):
    """The outcome mix from daily-ingest run 41195272529."""
    report = daily.DailyReport(started_utc="2026-10-31T11:03:53+00:00")
    report.outcomes = [
        daily.SourceOutcome("cfbd", "failed", "[cfbd] HTTP 429 for lines"),
        daily.SourceOutcome("rankings", "failed", "[cfbd] HTTP 429 for rankings"),
        daily.SourceOutcome("elo", "failed", "[cfbd] HTTP 429 for teams/fbs"),
        daily.SourceOutcome("game_scores", "failed", "[cfbd] HTTP 429 for games"),
        daily.SourceOutcome("player_passing", "ok", "already current"),
        daily.SourceOutcome("team_boxes", "failed", "[cfbd] HTTP 429 for games/teams"),
        daily.SourceOutcome("internal_ratings", "ok", "fit"),
        daily.SourceOutcome("internal_elo", "ok", "fit"),
        daily.SourceOutcome("weather", "ok", "13 observations"),
        daily.SourceOutcome("slate_report", "ok", "slate"),
    ]

    code = daily.daily_exit_code(report)
    captured = capsys.readouterr()

    assert report.ok is False
    assert code == 1
    for name in ("cfbd", "elo", "game_scores", "team_boxes", "rankings"):
        assert f"::error::mandatory CFBD source {name} failed" in captured.out


def test_missing_cfbd_key_skips_required_stages_and_exits_nonzero(conn, monkeypatch, capsys):
    _seed_slate_game(conn)
    monkeypatch.setattr(daily.config, "has_cfbd_key", lambda: False)
    report = daily.run_daily(
        conn,
        season=2026,
        with_outlier=False,
        with_weather=False,
        with_player_passing=False,
        now=NOW,
    )
    code = daily.daily_exit_code(report)
    captured = capsys.readouterr()

    assert report.ok is False
    assert code == 1
    for name in ("cfbd", "rankings", "elo", "team_boxes"):
        assert f"::error::required stage {name} skipped" in captured.out


def test_cli_daily_returns_nonzero_and_annotates_a_mandatory_429(conn, monkeypatch, capsys):
    report = daily.DailyReport(started_utc="2026-10-31T11:03:53+00:00")
    report.outcomes = [
        daily.SourceOutcome("elo", "failed", RATE_LIMIT),
        daily.SourceOutcome("internal_ratings", "ok", "fit"),
    ]

    @contextmanager
    def _open(*_a, **_k):
        yield conn

    monkeypatch.setattr("cfb_analytics.db.open_db", _open)
    monkeypatch.setattr("cfb_analytics.daily.run_daily", lambda *_a, **_k: report)
    args = cli.build_parser().parse_args(["daily", "--no-outlier", "--season", "2026"])

    code = cli._cmd_daily(args)
    captured = capsys.readouterr()

    assert code == 1
    assert "::error::mandatory CFBD source elo failed" in captured.out
    assert "429" in captured.out


def _workflow_text() -> str:
    return Path(__file__).resolve().parents[1].joinpath(
        ".github", "workflows", "daily-ingest.yml"
    ).read_text(encoding="utf-8")


def _publish_python(text: str) -> str:
    start = text.index("<<'PYEOF'\n") + len("<<'PYEOF'\n")
    body = text[start:text.index("PYEOF", start)]
    return textwrap.dedent(body)


def test_publish_step_runs_only_after_a_successful_daily_ingest():
    text = _workflow_text()
    assert "id: daily" in text
    assert "steps.daily.outcome == 'success'" in text
    assert "REFUSING TO PUBLISH" in text


def test_publish_vacuums_and_xz_snapshot_roundtrips(tmp_path: Path):
    """GitHub rejects cfb.sqlite3.gz at 100 MiB (GH001, daily-ingest run 110).

    On the 2026-12-12 data branch, gzip -6 was 98.71 MiB and gzip -9 after
    VACUUM was still 86.8 MiB. One day of odds crossed the cap. Publish must
    VACUUM, then write xz -6, and restore must still gunzip the previous snapshot.
    """
    text = _workflow_text()
    script = _publish_python(text)
    publish = text.split("- name: Publish database", 1)[1]
    restore = text.split("- name: Restore database from the data branch", 1)[1]
    restore = restore.split("\n      - name:", 1)[0]

    assert 'conn.execute("VACUUM")' in script
    assert "xz -c -6" in publish
    assert "cfb.sqlite3.xz" in publish
    assert "gzip -c" not in publish
    assert "xz -dc" in restore
    assert restore.index("xz -dc") < restore.index("gunzip")

    db = tmp_path / "cfb.sqlite3"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE games (game_id TEXT PRIMARY KEY, note TEXT)")
    conn.execute("INSERT INTO games VALUES ('g1', 'keep')")
    conn.execute("CREATE TABLE pad (blob BLOB)")
    blob = b"x" * 8000
    conn.executemany("INSERT INTO pad (blob) VALUES (?)", [(blob,)] * 400)
    conn.execute("DELETE FROM pad")
    conn.commit()
    before_pages = conn.execute("PRAGMA page_count").fetchone()[0]
    freelist = conn.execute("PRAGMA freelist_count").fetchone()[0]
    conn.close()
    assert freelist > 0

    runnable = script.replace(
        'sqlite3.connect("data/cfb.sqlite3")',
        f"sqlite3.connect({str(db)!r})",
    )
    subprocess.run([sys.executable, "-c", runnable], check=True)

    conn = sqlite3.connect(db)
    assert conn.execute("PRAGMA freelist_count").fetchone()[0] == 0
    assert conn.execute("PRAGMA page_count").fetchone()[0] < before_pages
    assert conn.execute("SELECT note FROM games WHERE game_id = 'g1'").fetchone()[0] == "keep"
    conn.close()

    xz_path = tmp_path / "cfb.sqlite3.xz"
    with xz_path.open("wb") as fh:
        subprocess.run(["xz", "-c", "-6", str(db)], check=True, stdout=fh)
    restored = tmp_path / "from-xz.sqlite3"
    with xz_path.open("rb") as src, restored.open("wb") as fh:
        subprocess.run(["xz", "-dc"], check=True, stdin=src, stdout=fh)
    conn = sqlite3.connect(restored)
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert conn.execute("SELECT note FROM games WHERE game_id = 'g1'").fetchone()[0] == "keep"
    conn.close()

    gz_path = tmp_path / "cfb.sqlite3.gz"
    with gz_path.open("wb") as fh:
        subprocess.run(["gzip", "-c", "-6", str(db)], check=True, stdout=fh)
    from_gz = tmp_path / "from-gz.sqlite3"
    with gz_path.open("rb") as src, from_gz.open("wb") as fh:
        subprocess.run(["gunzip"], check=True, stdin=src, stdout=fh)
    conn = sqlite3.connect(from_gz)
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert conn.execute("SELECT note FROM games WHERE game_id = 'g1'").fetchone()[0] == "keep"
    conn.close()
