"""Postseason week 1 is inside the refresh window when the regular week is 15."""

from __future__ import annotations

from datetime import datetime

from cfb_analytics import daily
from cfb_analytics.utils import FOOTBALL_TZ
from tests.conftest import seed_canonical_team

NOW = datetime(2026, 12, 11, 12, tzinfo=FOOTBALL_TZ)
BOWL_ID = "cfbd:401000001"


def _raw(
    game_id: int,
    week: int,
    season_type: str,
    start: str,
    *,
    home_id: int,
    away_id: int,
) -> dict:
    return {
        "id": game_id,
        "season": 2026,
        "week": week,
        "seasonType": season_type,
        "startDate": start,
        "startTimeTBD": False,
        "completed": False,
        "neutralSite": True,
        "conferenceGame": False,
        "homeId": home_id,
        "homeTeam": f"Home {home_id}",
        "awayId": away_id,
        "awayTeam": f"Away {away_id}",
    }


def test_postseason_week1_inside_the_horizon_is_upserted(conn, monkeypatch) -> None:
    """Regular week 15 is current. Postseason week 1 is not a higher week number."""
    for cfbd_id, school in (
        (15, "Home 15"),
        (14, "Away 14"),
        (101, "Home 101"),
        (102, "Away 102"),
        (201, "Home 201"),
        (202, "Away 202"),
    ):
        seed_canonical_team(conn, cfbd_id, school, school[:4])

    class Client:
        def fetch_games(self, season, *, season_type="both", classification="fbs", refresh=False):
            return [
                _raw(
                    401000014, 14, "regular", "2026-11-28T21:00:00.000Z", home_id=14, away_id=15
                ),
                _raw(
                    401000015, 15, "regular", "2026-12-05T21:00:00.000Z", home_id=15, away_id=14
                ),
                _raw(
                    401000001,
                    1,
                    "postseason",
                    "2026-12-13T18:00:00.000Z",
                    home_id=101,
                    away_id=102,
                ),
                _raw(
                    401000099,
                    1,
                    "postseason",
                    "2027-01-01T18:00:00.000Z",
                    home_id=201,
                    away_id=202,
                ),
            ]

    monkeypatch.setattr(daily.config, "has_cfbd_key", lambda: True)
    monkeypatch.setattr("cfb_analytics.sources.cfbd.CFBDClient", lambda *a, **k: Client())
    report = daily.DailyReport(started_utc="2026-12-11T17:00:00+00:00")
    daily._run_refresh_scores(conn, report, 2026, now=NOW)

    stored = conn.execute(
        "SELECT week, season_type, football_date FROM games WHERE game_id = ?",
        (BOWL_ID,),
    ).fetchone()
    assert stored is not None
    assert stored["week"] == 1
    assert stored["season_type"] == "postseason"
    assert stored["football_date"] == "2026-12-13"
    later = conn.execute(
        "SELECT game_id FROM games WHERE game_id = 'cfbd:401000099'"
    ).fetchone()
    assert later is None


def test_daily_lines_fetch_includes_postseason(conn, monkeypatch) -> None:
    calls: list[str] = []

    class Client:
        def fetch_lines(self, year, *, week=None, season_type="regular"):
            calls.append(season_type)
            return []

    monkeypatch.setattr(daily.config, "has_cfbd_key", lambda: True)
    monkeypatch.setattr("cfb_analytics.sources.cfbd.CFBDClient", lambda *a, **k: Client())
    report = daily.DailyReport(started_utc="2026-12-11T17:00:00+00:00")
    daily._run_cfbd_lines(conn, report, 2026)
    assert "postseason" in calls or "both" in calls
