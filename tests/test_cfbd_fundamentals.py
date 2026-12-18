"""Tests for the CFBD fundamentals backfill, focused on the weekly-Elo path.

This module had zero test coverage before this file: the entire weekly-Elo
write path silently inserted nothing for its whole existence (a CHECK
constraint on ``team_ratings`` rejected every row via ``INSERT OR IGNORE``,
with no error surfaced anywhere) and nothing caught it. See
``parse_elo_rating``'s docstring in ``sources/cfbd.py`` and
``insert_team_ratings``'s in ``ingest/store.py`` for the two-part fix.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from cfb_analytics.errors import SchemaError
from cfb_analytics.ingest import store
from cfb_analytics.ingest.cfbd_fundamentals import backfill_advanced, backfill_elo
from cfb_analytics.sources.cfbd import parse_elo_rating, parse_sp_rating
from cfb_analytics.utils import FOOTBALL_TZ


def _team_row(cfbd_id, school):
    return {
        "id": cfbd_id,
        "school": school,
        "mascot": "Mascots",
        "abbreviation": school[:3].upper(),
        "alternateNames": [school],
        "conference": "Test Conference",
        "division": None,
        "classification": "fbs",
        "location": None,
    }


class FakeCfbdClient:
    def __init__(self, *, teams, elo_by_week):
        self.teams = teams
        self.elo_by_week = elo_by_week

    def fetch_fbs_teams(self, year: int):
        return self.teams

    def fetch_elo(self, year: int, week: int, *, season_type: str = "regular"):
        return self.elo_by_week.get(week, [])


class TestParseEloRating:
    def test_period_embeds_season_type_and_week(self):
        row = parse_elo_rating(
            {"year": 2023, "team": "Georgia", "elo": 2100},
            week=3, as_of_utc="2023-09-15T00:00:00+00:00", season_type="regular",
        )
        assert row["period"] == "regular:week:03"
        assert row["season_type"] == "regular"
        assert row["snapshot_scope"] == "weekly"

    def test_defaults_season_type_to_regular(self):
        row = parse_elo_rating(
            {"year": 2023, "team": "Georgia", "elo": 2100},
            week=3, as_of_utc="2023-09-15T00:00:00+00:00",
        )
        assert row["season_type"] == "regular"


class TestInsertTeamRatingsWeeklyRow:
    """Regression guard for the exact bug found: a weekly row must actually
    land in the table, not vanish under INSERT OR IGNORE."""

    def test_a_weekly_elo_row_is_actually_persisted(self, conn):
        store.upsert_team(conn, {"team_id": "cfbd:1", "school": "Georgia",
                                  "alias": None, "market": None})
        row = parse_elo_rating(
            {"year": 2023, "team": "Georgia", "elo": 2100},
            week=3, as_of_utc="2023-09-15T00:00:00+00:00",
        )
        row = {**row, "team_id": "cfbd:1", "provenance_mode": "reconstructed"}
        del row["team_name"]

        written = store.insert_team_ratings(conn, [row])
        assert written == 1

        stored = conn.execute(
            "SELECT * FROM team_ratings WHERE source = 'elo_cfbd'"
        ).fetchone()
        assert stored is not None
        assert stored["period"] == "regular:week:03"
        assert stored["season_type"] == "regular"
        assert stored["rating"] == 2100

    def test_a_season_final_row_is_unaffected_by_the_season_type_column(self, conn):
        """SP+/SRS rows never set season_type; adding the column to the
        insert must not change their (already-correct) behavior."""
        store.upsert_team(conn, {"team_id": "cfbd:1", "school": "Georgia",
                                  "alias": None, "market": None})
        row = parse_sp_rating(
            {"year": 2023, "team": "Georgia", "rating": 31.2, "offense": {"rating": 41.5},
             "defense": {"rating": 12.2}, "specialTeams": {"rating": 1.9}},
            as_of_utc="2024-01-10T00:00:00+00:00",
        )
        row = {**row, "team_id": "cfbd:1", "provenance_mode": "reconstructed"}
        del row["team_name"]

        written = store.insert_team_ratings(conn, [row])
        assert written == 1
        stored = conn.execute(
            "SELECT season_type FROM team_ratings WHERE source = 'sp'"
        ).fetchone()
        assert stored["season_type"] is None


def _seed_regular_season_game(conn, *, season, week, kickoff_utc, game_id=None):
    """Team ids match the numeric CFBD ids ``_team_row`` produces (cfbd:1 /
    cfbd:2): in real usage every team_id comes from the same parse_team()
    function against a real CFBD numeric id, so the games table and the
    fbs-teams-endpoint resolver always agree. Using arbitrary ids here would
    make the resolver produce a team_id the games table never heard of --
    a foreign-key failure that would be a fixture bug, not a real one."""
    store.upsert_team(conn, {"team_id": "cfbd:1", "school": "Home U",
                              "alias": None, "market": None})
    store.upsert_team(conn, {"team_id": "cfbd:2", "school": "Away U",
                              "alias": None, "market": None})
    store.upsert_cfbd_game(conn, {
        "game_id": game_id or f"g-{season}-{week}", "season": season, "week": week,
        "season_type": "regular", "kickoff_utc": kickoff_utc,
        "football_date": kickoff_utc[:10], "neutral_site": 0, "conference_game": 0,
        "home_team_id": "cfbd:1", "away_team_id": "cfbd:2",
        "venue_name": None, "venue_id": None, "status": "final",
        "home_points": 30, "away_points": 10, "completed": 1, "source": "cfbd",
    })


class TestBackfillElo:
    def test_writes_a_weekly_row_per_team_per_week(self, conn):
        _seed_regular_season_game(
            conn, season=2023, week=1, kickoff_utc="2023-09-02T00:00:00+00:00")
        client = FakeCfbdClient(
            teams=[_team_row(1, "Home U"), _team_row(2, "Away U")],
            elo_by_week={1: [
                {"year": 2023, "team": "Home U", "elo": 1600},
                {"year": 2023, "team": "Away U", "elo": 1500},
            ]},
        )

        summary = backfill_elo(conn, client, start_year=2023, end_year=2023)

        assert summary.ratings == 2
        stored = conn.execute(
            "SELECT team_id, rating FROM team_ratings WHERE source = 'elo_cfbd' ORDER BY team_id"
        ).fetchall()
        assert [dict(r) for r in stored] == [
            {"team_id": "cfbd:1", "rating": 1600.0},
            {"team_id": "cfbd:2", "rating": 1500.0},
        ]

    def test_an_unresolvable_team_is_filtered_not_fatal(self, conn):
        _seed_regular_season_game(
            conn, season=2023, week=1, kickoff_utc="2023-09-02T00:00:00+00:00")
        client = FakeCfbdClient(
            teams=[_team_row(1, "Home U"), _team_row(2, "Away U")],
            elo_by_week={1: [
                {"year": 2023, "team": "Home U", "elo": 1600},
                {"year": 2023, "team": "Some FCS School", "elo": 1200},
            ]},
        )

        summary = backfill_elo(conn, client, start_year=2023, end_year=2023)

        assert summary.ratings == 1
        assert summary.filtered == 1

    def test_start_year_after_end_year_raises(self, conn):
        with pytest.raises(SchemaError):
            backfill_elo(conn, FakeCfbdClient(teams=[], elo_by_week={}),
                         start_year=2024, end_year=2023)

    def test_no_stored_games_for_the_season_raises(self, conn):
        with pytest.raises(SchemaError):
            backfill_elo(conn, FakeCfbdClient(teams=[], elo_by_week={}),
                         start_year=2023, end_year=2023)


# Dates copied from the published 2026 regular-season schedule (one game per
# week). Weeks 10, 11, 12, 13, and 15 are entirely after 2026-10-31.
_SEASON_2026_WEEKS = {
    1: "2026-08-29",
    2: "2026-09-12",
    3: "2026-09-19",
    4: "2026-09-26",
    5: "2026-10-03",
    6: "2026-10-10",
    7: "2026-10-17",
    8: "2026-10-24",
    9: "2026-10-31",
    10: "2026-11-07",
    11: "2026-11-14",
    12: "2026-11-21",
    13: "2026-11-28",
    15: "2026-12-12",
}
_AS_OF_2026_10_31 = datetime(2026, 10, 31, 12, tzinfo=FOOTBALL_TZ)


class _CountingEloClient(FakeCfbdClient):
    def __init__(self):
        super().__init__(
            teams=[_team_row(1, "Home U"), _team_row(2, "Away U")],
            elo_by_week={},
        )
        self.elo_weeks: list[int] = []
        self.fbs_calls = 0

    def fetch_fbs_teams(self, year: int):
        self.fbs_calls += 1
        return self.teams

    def fetch_elo(self, year: int, week: int, *, season_type: str = "regular"):
        self.elo_weeks.append(week)
        if week == 1:
            return [{"year": year, "team": "Home U", "elo": 1500}]
        return []


class TestEloWeeksSkipTheFuture:
    """backfill_elo used to request every stored week, including weeks that
    have not started. The 2026-10-25 health log recorded weeks 1-13 and 15
    (14 Elo GETs). Weeks 10+ are after 2026-10-31."""

    def test_future_weeks_are_not_requested_and_the_call_count_drops(self, conn):
        for week, day in _SEASON_2026_WEEKS.items():
            _seed_regular_season_game(
                conn, season=2026, week=week, kickoff_utc=f"{day}T23:00:00+00:00"
            )
        client = _CountingEloClient()

        summary = backfill_elo(
            conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31
        )

        scheduled = len(_SEASON_2026_WEEKS)
        # Week 9's only kickoff is still that evening, so the week is not
        # finished and is not stamped or requested.
        assert client.elo_weeks == list(range(1, 9))
        dropped = scheduled - len(client.elo_weeks)
        assert dropped == 6
        assert client.fbs_calls == 1
        # teams/fbs plus one Elo GET per stored week would have been 15 calls.
        # The filter leaves 9. The drop is week 9 (not finished) and the five
        # later weeks.
        assert client.fbs_calls + scheduled == 15
        assert client.fbs_calls + len(client.elo_weeks) == 9
        assert summary.endpoints == 9
        assert {9, 10, 11, 12, 13, 15}.isdisjoint(client.elo_weeks)

        # A finished week's as-of is still latest kickoff + 1 day.
        kickoff = datetime.fromisoformat("2026-08-29T23:00:00+00:00")
        stored = conn.execute(
            "SELECT as_of_utc FROM team_ratings WHERE source = 'elo_cfbd' AND week = 1"
        ).fetchone()
        assert stored["as_of_utc"] == (kickoff + timedelta(days=1)).isoformat()

    def test_a_completed_past_season_still_requests_every_stored_week(self, conn):
        for week, kickoff in (
            (1, "2019-08-31T23:00:00+00:00"),
            (2, "2019-09-07T23:00:00+00:00"),
        ):
            _seed_regular_season_game(conn, season=2019, week=week, kickoff_utc=kickoff)
        client = _CountingEloClient()

        backfill_elo(conn, client, start_year=2019, end_year=2019, now=_AS_OF_2026_10_31)

        assert client.elo_weeks == [1, 2]
        assert len({1, 2}) - len(client.elo_weeks) == 0

    def test_only_future_weeks_make_no_elo_request(self, conn):
        _seed_regular_season_game(
            conn, season=2026, week=15, kickoff_utc="2026-12-12T23:00:00+00:00"
        )
        client = _CountingEloClient()

        summary = backfill_elo(
            conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31
        )

        assert client.elo_weeks == []
        assert client.fbs_calls == 1
        assert summary.ratings == 0
        assert summary.endpoints == 1

    def test_the_week_that_has_started_is_kept_and_the_next_week_is_not(self, conn):
        """On 2026-10-27 Elo fetched a later week and then 429'd.

        Week 9's kickoff is 2026-10-27 19:00 ET. Once that kickoff is in the
        past the week is finished and kept. Week 10 starts 2026-11-07 and
        must not be asked. Noon on the 27th, before the kickoff, is covered
        by the unfinished-week test and is not stamped.
        """
        _seed_regular_season_game(
            conn, season=2026, week=9, kickoff_utc="2026-10-27T23:00:00+00:00"
        )
        _seed_regular_season_game(
            conn, season=2026, week=10, kickoff_utc="2026-11-07T23:00:00+00:00"
        )
        _seed_regular_season_game(
            conn, season=2026, week=11, kickoff_utc="2026-11-14T23:00:00+00:00"
        )
        client = _CountingEloClient()
        now = datetime(2026, 10, 28, 12, tzinfo=FOOTBALL_TZ)

        backfill_elo(conn, client, start_year=2026, end_year=2026, now=now)

        assert client.elo_weeks == [9]
        assert 10 not in client.elo_weeks
        assert 11 not in client.elo_weeks

    def test_an_unfinished_week_is_not_stamped_complete(self, conn):
        """A week with a kickoff still ahead must not look finished.

        On master the as-of is the later kickoff plus one day. That stamp is
        before week 12, so ``AsOfReader.latest`` serves the in-progress Elo
        to the week-12 pregame read.
        """
        from cfb_analytics.features.elo_ratings import elo_rating_as_of

        now = datetime(2026, 11, 13, 12, tzinfo=FOOTBALL_TZ)
        _seed_regular_season_game(
            conn, season=2026, week=10, kickoff_utc="2026-11-07T23:00:00+00:00"
        )
        _seed_regular_season_game(
            conn,
            season=2026,
            week=11,
            kickoff_utc="2026-11-12T00:00:00+00:00",
            game_id="g-2026-11-early",
        )
        _seed_regular_season_game(
            conn,
            season=2026,
            week=11,
            kickoff_utc="2026-11-14T23:00:00+00:00",
            game_id="g-2026-11-late",
        )
        _seed_regular_season_game(
            conn, season=2026, week=12, kickoff_utc="2026-11-21T23:00:00+00:00"
        )
        client = FakeCfbdClient(
            teams=[_team_row(1, "Home U"), _team_row(2, "Away U")],
            elo_by_week={
                10: [{"year": 2026, "team": "Home U", "elo": 1500}],
                11: [{"year": 2026, "team": "Home U", "elo": 1800}],
                12: [{"year": 2026, "team": "Home U", "elo": 1900}],
            },
        )

        backfill_elo(conn, client, start_year=2026, end_year=2026, now=now)

        late = datetime.fromisoformat("2026-11-14T23:00:00+00:00")
        completion = (late + timedelta(days=1)).isoformat()
        stored = conn.execute(
            """SELECT week, as_of_utc, rating FROM team_ratings
               WHERE source = 'elo_cfbd' ORDER BY week"""
        ).fetchall()
        assert [row["week"] for row in stored] == [10]
        assert completion not in {row["as_of_utc"] for row in stored}
        week10 = datetime.fromisoformat("2026-11-07T23:00:00+00:00")
        assert stored[0]["as_of_utc"] == (week10 + timedelta(days=1)).isoformat()
        assert stored[0]["rating"] == 1500

        rating = elo_rating_as_of(conn, "cfbd:1", 2026, "2026-11-21T23:00:00+00:00")
        assert rating == 1500.0



def _advanced_side(ppa: float) -> dict:
    return {
        "plays": 80,
        "drives": 15,
        "ppa": ppa,
        "totalPPA": ppa * 80,
        "successRate": 0.45,
        "explosiveness": 1.1,
        "pointsPerOpportunity": 3.2,
        "havoc": {"total": 0.12},
        "lineYards": 2.7,
        "stuffRate": 0.19,
        "passingPlays": {"ppa": ppa, "successRate": 0.47},
        "rushingPlays": {"ppa": ppa / 2, "successRate": 0.41},
    }


def _advanced_team(year: int, school: str) -> dict:
    return {
        "season": year,
        "team": school,
        "offense": _advanced_side(0.2),
        "defense": _advanced_side(0.1),
    }


class _CountingWeekClient(_CountingEloClient):
    """Counts Elo and advanced week calls and returns a row that can be stored."""

    def __init__(self):
        super().__init__()
        self.advanced_weeks: list[int] = []

    def fetch_elo(self, year: int, week: int, *, season_type: str = "regular"):
        self.elo_weeks.append(week)
        return [{"year": year, "team": "Home U", "elo": 1500 + week}]

    def fetch_advanced(self, year: int, week: int, **_kwargs):
        self.advanced_weeks.append(week)
        return [_advanced_team(year, "Home U")]


def _seed_two_due_weeks(conn):
    for week, kickoff in (
        (1, "2026-09-05T23:00:00+00:00"),
        (2, "2026-09-12T23:00:00+00:00"),
    ):
        _seed_regular_season_game(conn, season=2026, week=week, kickoff_utc=kickoff)


def _store_elo_week(conn, *, season: int, week: int, as_of_utc: str) -> None:
    row = parse_elo_rating(
        {"year": season, "team": "Home U", "elo": 1500},
        week=week,
        as_of_utc=as_of_utc,
    )
    row = {**row, "team_id": "cfbd:1", "provenance_mode": "reconstructed"}
    del row["team_name"]
    store.insert_team_ratings(conn, [row])


class TestStoredWeeksAreNotRefetched:
    """A second daily run restores the database without data/cache, so a week
    already stored must not be requested again. Mirrors the stored-box skip."""

    def test_second_elo_run_makes_no_week_calls(self, conn):
        _seed_two_due_weeks(conn)
        client = _CountingWeekClient()

        first = backfill_elo(
            conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31
        )
        assert client.elo_weeks == [1, 2]
        assert first.ratings == 2
        client.elo_weeks.clear()

        second = backfill_elo(
            conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31
        )

        assert client.elo_weeks == []
        assert second.ratings == 0
        assert second.endpoints == 1

    def test_an_unstored_elo_week_is_still_requested(self, conn):
        _seed_two_due_weeks(conn)
        _store_elo_week(conn, season=2026, week=1, as_of_utc="2026-09-06T23:00:00+00:00")
        client = _CountingWeekClient()

        summary = backfill_elo(
            conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31
        )

        assert client.elo_weeks == [2]
        assert summary.ratings == 1
        stored = conn.execute(
            "SELECT rating FROM team_ratings WHERE source = 'elo_cfbd' AND week = 1"
        ).fetchone()
        assert stored["rating"] == 1500.0

    def test_second_advanced_run_makes_no_week_calls(self, conn):
        _seed_two_due_weeks(conn)
        client = _CountingWeekClient()

        first = backfill_advanced(
            conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31
        )
        assert client.advanced_weeks == [1, 2]
        assert first.advanced == 4
        client.advanced_weeks.clear()

        second = backfill_advanced(
            conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31
        )

        assert client.advanced_weeks == []
        assert second.advanced == 0
        assert second.endpoints == 1

    def test_an_unstored_advanced_week_is_still_requested(self, conn):
        _seed_two_due_weeks(conn)
        store.insert_team_advanced(
            conn,
            [
                {
                    "season": 2026,
                    "week": 1,
                    "team_id": "cfbd:1",
                    "side": "off",
                    "as_of_utc": "2026-09-06T23:00:00+00:00",
                    "provenance_mode": "reconstructed",
                    "garbage_excluded": 1,
                    "ppa": 0.2,
                    "success_rate": 0.4,
                }
            ],
        )
        client = _CountingWeekClient()

        summary = backfill_advanced(
            conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31
        )

        assert client.advanced_weeks == [2]
        assert summary.advanced == 2
        stored = conn.execute(
            "SELECT ppa FROM team_season_advanced WHERE season = 2026 AND week = 1 AND side = 'off'"
        ).fetchone()
        assert stored["ppa"] == 0.2

    def test_an_incomplete_stored_week_is_still_requested(self, conn):
        _seed_two_due_weeks(conn)
        conn.execute("UPDATE games SET completed = 0 WHERE week = 2")
        _store_elo_week(conn, season=2026, week=1, as_of_utc="2026-09-06T23:00:00+00:00")
        _store_elo_week(conn, season=2026, week=2, as_of_utc="2026-09-13T23:00:00+00:00")
        store.insert_team_advanced(
            conn,
            [
                {
                    "season": 2026,
                    "week": week,
                    "team_id": "cfbd:1",
                    "side": "off",
                    "as_of_utc": "2026-09-13T23:00:00+00:00",
                    "provenance_mode": "reconstructed",
                    "garbage_excluded": 1,
                    "ppa": 0.2,
                    "success_rate": 0.4,
                }
                for week in (1, 2)
            ],
        )
        client = _CountingWeekClient()

        backfill_elo(conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31)
        backfill_advanced(
            conn, client, start_year=2026, end_year=2026, now=_AS_OF_2026_10_31
        )

        assert client.elo_weeks == [2]
        assert client.advanced_weeks == [2]
