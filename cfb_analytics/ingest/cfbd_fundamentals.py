"""Leakage-labelled CFBD fundamentals backfill."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from typing import Any

from cfb_analytics.errors import SchemaError, SourceError
from cfb_analytics.ingest import store
from cfb_analytics.models.futures import build_team_portal_composites
from cfb_analytics.sources.cfbd import (
    CFBDClient,
    parse_advanced_rows,
    parse_elo_rating,
    parse_recruiting_team,
    parse_returning_production,
    parse_sp_rating,
    parse_srs_rating,
    parse_talent,
    parse_team,
    parse_transfer_player,
)
from cfb_analytics.utils import FOOTBALL_TZ, football_date


@dataclass(frozen=True)
class FundamentalsSummary:
    seasons: int
    endpoints: int
    ratings: int
    advanced: int
    returning: int
    talent: int
    filtered_sp: int
    filtered_srs: int
    filtered_elo: int
    filtered_advanced: int
    filtered_returning: int
    filtered_talent: int

    def as_text(self) -> str:
        total_filtered = (
            self.filtered_sp
            + self.filtered_srs
            + self.filtered_elo
            + self.filtered_advanced
            + self.filtered_returning
            + self.filtered_talent
        )
        return (
            f"CFBD fundamentals wrote {self.ratings} rating snapshots, "
            f"{self.advanced} advanced-stat snapshots, {self.returning} returning-"
            f"production rows, and {self.talent} talent rows across {self.seasons} "
            f"season(s) and {self.endpoints} healthy endpoints. "
            f"Filtered {total_filtered} non-FBS rows."
        )


def _fetch(
    run: store.RunRecorder,
    endpoint: str,
    call: Callable[[], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    try:
        rows = call()
    except (SchemaError, SourceError) as exc:
        run.record_health("cfbd", endpoint, ok=False, detail=str(exc))
        raise
    run.record_health("cfbd", endpoint, ok=True, rows=len(rows))
    return rows


def _name_key(value: Any) -> str:
    return " ".join(str(value or "").strip().casefold().split())


def _team_resolver(rows: Iterable[dict[str, Any]]) -> dict[str, str]:
    resolved: dict[str, str] = {}
    ambiguous: set[str] = set()
    for raw in rows:
        team = parse_team(raw)
        names = [raw.get("school"), raw.get("abbreviation"), *(raw.get("alternateNames") or [])]
        for name in names:
            key = _name_key(name)
            if not key:
                continue
            prior = resolved.get(key)
            if prior is not None and prior != team["team_id"]:
                ambiguous.add(key)
            else:
                resolved[key] = team["team_id"]
    for key in ambiguous:
        resolved.pop(key, None)
    return resolved


def _resolve_rows(
    rows: Iterable[dict[str, Any]],
    resolver: dict[str, str],
    *,
    endpoint: str,
    allow_unresolved: bool = False,
) -> tuple[list[dict[str, Any]], int]:
    resolved: list[dict[str, Any]] = []
    skipped = 0
    for row in rows:
        name = row.pop("team_name")
        team_id = resolver.get(_name_key(name))
        if team_id is None:
            if allow_unresolved:
                skipped += 1
                continue
            raise SchemaError(f"CFBD {endpoint} team {name!r} did not resolve to an FBS ID")
        resolved.append({**row, "team_id": team_id})
    return resolved, skipped


def _aware(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=FOOTBALL_TZ)
    return moment


def _cutoffs(
    conn: sqlite3.Connection, season: int, *, now: datetime | None = None
) -> tuple[dict[int, str], str]:
    rows = conn.execute(
        """SELECT week, kickoff_utc FROM games
           WHERE source = 'cfbd' AND season = ? AND season_type = 'regular'
             AND week IS NOT NULL
             AND COALESCE(kickoff_tbd, 0) = 0""",
        (season,),
    ).fetchall()
    if not rows:
        raise SchemaError(f"No CFBD regular-season games stored for {season}; backfill games first")

    by_week: dict[int, list[datetime]] = {}
    for row in rows:
        stamp = datetime.fromisoformat(str(row["kickoff_utc"]))
        by_week.setdefault(int(row["week"]), []).append(stamp)
    moment = None if now is None else _aware(now)
    # A finished week's Elo is the rating after its last kickoff. The stamp is
    # that kickoff plus one day, which is what keeps the row out of every game
    # in the week and admissible for the next one. An unfinished week has no
    # such stamp: max(kickoff)+1 day would mark it complete, and
    # AsOfReader.latest would then serve it to every later pregame read.
    weekly: dict[int, str] = {}
    for week, stamps in by_week.items():
        latest = max(stamps)
        if moment is not None and latest > moment:
            continue
        weekly[week] = (latest + timedelta(days=1)).isoformat()
    all_games = conn.execute(
        """SELECT kickoff_utc FROM games
           WHERE source = 'cfbd' AND season = ? AND COALESCE(kickoff_tbd, 0) = 0""",
        (season,),
    ).fetchall()
    season_final = (
        max(datetime.fromisoformat(str(row["kickoff_utc"])) for row in all_games)
        + timedelta(days=1)
    ).isoformat()
    return weekly, season_final


def elo_weeks_due(
    conn: sqlite3.Connection,
    season: int,
    weekly_cutoffs: dict[int, str],
    *,
    now: datetime | None = None,
) -> dict[int, str]:
    """Weeks to request: finished weeks at or before the current Eastern slate week.

    ``weekly_cutoffs`` supplies each finished week's as-of (latest kickoff plus
    one day). A week that still has a kickoff after ``now`` is absent from that
    map, so it is not requested and is not stamped as complete. A week whose
    games are all still after ``now`` on the US Eastern calendar is omitted
    here as well.
    """
    moment = now or datetime.now(FOOTBALL_TZ)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=FOOTBALL_TZ)
    today = football_date(moment.astimezone(FOOTBALL_TZ).isoformat())
    row = conn.execute(
        """SELECT MAX(week) AS week FROM games
           WHERE source = 'cfbd' AND season = ? AND season_type = 'regular'
             AND week IS NOT NULL
             AND football_date IS NOT NULL
             AND football_date <= ?""",
        (season, today),
    ).fetchone()
    if row is None or row["week"] is None:
        return {}
    current = int(row["week"])
    return {week: as_of for week, as_of in weekly_cutoffs.items() if week <= current}


def _elo_week_stored(
    conn: sqlite3.Connection, season: int, week: int, season_type: str
) -> bool:
    """True when this week already has weekly Elo stored for ``season_type``.

    Week numbers repeat across season types, so a regular week must not count
    as the postseason week of the same number.
    """
    row = conn.execute(
        """SELECT 1 FROM team_ratings
           WHERE source = 'elo_cfbd' AND season = ? AND week = ?
             AND season_type = ? AND snapshot_scope = 'weekly'
           LIMIT 1""",
        (season, week, season_type),
    ).fetchone()
    return row is not None


def _advanced_week_stored(conn: sqlite3.Connection, season: int, week: int) -> bool:
    """True when this week already has an advanced-stat snapshot stored."""
    row = conn.execute(
        """SELECT 1 FROM team_season_advanced
           WHERE season = ? AND week = ?
           LIMIT 1""",
        (season, week),
    ).fetchone()
    return row is not None


def _week_games_complete(
    conn: sqlite3.Connection, season: int, week: int, season_type: str
) -> bool:
    """True when the week has no game still marked incomplete.

    Same cut as the box ingest: a completed game's stored snapshot is final,
    and a week that still has an unplayed game can still move.
    """
    pending = conn.execute(
        """SELECT 1 FROM games
           WHERE source = 'cfbd' AND season = ? AND season_type = ?
             AND week = ? AND COALESCE(completed, 0) = 0
           LIMIT 1""",
        (season, season_type, week),
    ).fetchone()
    return pending is None


def _check_season(rows: Iterable[dict[str, Any]], year: int, endpoint: str) -> None:
    wrong = sorted({int(row["season"]) for row in rows if int(row["season"]) != year})
    if wrong:
        raise SchemaError(f"CFBD {endpoint} requested {year} but returned seasons {wrong}")


def _backfill_elo_week(
    conn: sqlite3.Connection,
    client: CFBDClient,
    run: store.RunRecorder,
    resolver: dict[str, str],
    *,
    year: int,
    week: int,
    as_of_utc: str,
    season_type: str = "regular",
) -> tuple[int, int]:
    """Fetch, parse, and persist one week's Elo ratings. Returns (written, filtered)."""
    endpoint = f"ratings/elo:{year}:week:{week}"
    raw_elo = _fetch(
        run, endpoint, partial(client.fetch_elo, year, week, season_type=season_type)
    )
    elo = [
        parse_elo_rating(row, week=week, as_of_utc=as_of_utc, season_type=season_type)
        for row in raw_elo
    ]
    _check_season(elo, year, endpoint)
    elo, skipped = _resolve_rows(elo, resolver, endpoint=endpoint, allow_unresolved=True)
    for row in elo:
        row["provenance_mode"] = "reconstructed"
    return store.insert_team_ratings(conn, elo), skipped


def _backfill_advanced_week(
    conn: sqlite3.Connection,
    client: CFBDClient,
    run: store.RunRecorder,
    resolver: dict[str, str],
    *,
    year: int,
    week: int,
    as_of_utc: str,
) -> tuple[int, int]:
    """Fetch, parse, and persist one week's advanced stats. Returns (written, filtered)."""
    endpoint = f"stats/season/advanced:{year}:week:{week}"
    raw_advanced = _fetch(run, endpoint, partial(client.fetch_advanced, year, week))
    advanced = [
        parsed
        for raw in raw_advanced
        for parsed in parse_advanced_rows(raw, week=week, as_of_utc=as_of_utc)
    ]
    _check_season(advanced, year, endpoint)
    advanced, skipped = _resolve_rows(
        advanced, resolver, endpoint=endpoint, allow_unresolved=True
    )
    for row in advanced:
        row["provenance_mode"] = "reconstructed"
    return store.insert_team_advanced(conn, advanced), skipped


def backfill_fundamentals(
    conn: sqlite3.Connection,
    client: CFBDClient,
    *,
    start_year: int,
    end_year: int,
) -> FundamentalsSummary:
    if start_year > end_year:
        raise SchemaError("start_year must be less than or equal to end_year")

    rating_count = advanced_count = returning_count = talent_count = 0
    filtered_sp = filtered_srs = filtered_elo = filtered_advanced = 0
    filtered_returning = filtered_talent = endpoints = 0
    command = f"backfill-fundamentals --start-year {start_year} --end-year {end_year}"

    with store.RunRecorder(conn, command) as run:
        for year in range(start_year, end_year + 1):
            weekly_cutoffs, season_final = _cutoffs(conn, year, now=datetime.now(FOOTBALL_TZ))
            team_rows = _fetch(run, f"teams/fbs:{year}", partial(client.fetch_fbs_teams, year))
            endpoints += 1
            resolver = _team_resolver(team_rows)

            sp_endpoint = f"ratings/sp:{year}"
            raw_sp = _fetch(run, sp_endpoint, partial(client.fetch_sp, year))
            endpoints += 1
            sp = [
                parse_sp_rating(row, as_of_utc=season_final)
                for row in raw_sp
                if _name_key(row.get("team")) != "nationalaverages"
            ]
            _check_season(sp, year, sp_endpoint)
            sp, skipped_sp = _resolve_rows(
                sp, resolver, endpoint=sp_endpoint, allow_unresolved=True
            )
            filtered_sp += skipped_sp
            for row in sp:
                row["provenance_mode"] = "reconstructed"
            rating_count += store.insert_team_ratings(conn, sp)

            srs_endpoint = f"ratings/srs:{year}"
            raw_srs = _fetch(run, srs_endpoint, partial(client.fetch_srs, year))
            endpoints += 1
            srs = [parse_srs_rating(row, as_of_utc=season_final) for row in raw_srs]
            _check_season(srs, year, srs_endpoint)
            srs, skipped = _resolve_rows(
                srs, resolver, endpoint=srs_endpoint, allow_unresolved=True
            )
            filtered_srs += skipped
            for row in srs:
                row["provenance_mode"] = "reconstructed"
            rating_count += store.insert_team_ratings(conn, srs)

            returning_endpoint = f"player/returning:{year}"
            raw_returning = _fetch(
                run, returning_endpoint, partial(client.fetch_returning_production, year)
            )
            endpoints += 1
            returning = [parse_returning_production(row) for row in raw_returning]
            _check_season(returning, year, returning_endpoint)
            returning, skipped_returning = _resolve_rows(
                returning, resolver, endpoint=returning_endpoint, allow_unresolved=True
            )
            filtered_returning += skipped_returning
            returning_count += store.insert_returning_production(conn, returning)

            talent_endpoint = f"talent:{year}"
            raw_talent = _fetch(run, talent_endpoint, partial(client.fetch_talent, year))
            endpoints += 1
            talent = [parse_talent(row) for row in raw_talent]
            _check_season(talent, year, talent_endpoint)
            talent, skipped_talent = _resolve_rows(
                talent, resolver, endpoint=talent_endpoint, allow_unresolved=True
            )
            filtered_talent += skipped_talent
            talent_count += store.insert_team_talent(conn, talent)

            for week, as_of_utc in sorted(weekly_cutoffs.items()):
                written, skipped_elo = _backfill_elo_week(
                    conn, client, run, resolver, year=year, week=week, as_of_utc=as_of_utc
                )
                endpoints += 1
                rating_count += written
                filtered_elo += skipped_elo

                written_advanced, skipped_advanced = _backfill_advanced_week(
                    conn, client, run, resolver, year=year, week=week, as_of_utc=as_of_utc
                )
                endpoints += 1
                advanced_count += written_advanced
                filtered_advanced += skipped_advanced
            conn.commit()

        total = rating_count + advanced_count + returning_count + talent_count
        run.add_rows(total)
        conn.commit()

    return FundamentalsSummary(
        seasons=end_year - start_year + 1,
        endpoints=endpoints,
        ratings=rating_count,
        advanced=advanced_count,
        returning=returning_count,
        talent=talent_count,
        filtered_sp=filtered_sp,
        filtered_srs=filtered_srs,
        filtered_elo=filtered_elo,
        filtered_advanced=filtered_advanced,
        filtered_returning=filtered_returning,
        filtered_talent=filtered_talent,
    )


@dataclass(frozen=True)
class EloBackfillSummary:
    seasons: int
    endpoints: int
    ratings: int
    filtered: int

    def as_text(self) -> str:
        return (
            f"CFBD weekly Elo backfill wrote {self.ratings} rating snapshots across "
            f"{self.seasons} season(s) and {self.endpoints} healthy endpoints. "
            f"Filtered {self.filtered} non-FBS rows."
        )


def backfill_elo(
    conn: sqlite3.Connection,
    client: CFBDClient,
    *,
    start_year: int,
    end_year: int,
    season_type: str = "regular",
    now: datetime | None = None,
) -> EloBackfillSummary:
    """Backfill ONLY weekly Elo ratings.

    A standalone entry point rather than a re-run of ``backfill_fundamentals``:
    Elo's rows were the only ones silently dropped by the CHECK-constraint bug
    documented on ``parse_elo_rating`` (SP+/SRS/advanced/returning/talent all
    inserted correctly the first time), so re-fetching those four other
    endpoints again per season, just to pick up the Elo fix, would waste API
    calls and time for data that is already correct in the store.

    A week is requested only once every stored kickoff is at or before
    ``now``. Its as-of is that latest kickoff plus one day. An unfinished
    week is not given that stamp: it would look complete, and a later game's
    pregame read would treat it as the post-week rating.
    Skip an already stored week once all its games are complete.
    """
    if start_year > end_year:
        raise SchemaError("start_year must be less than or equal to end_year")

    rating_count = filtered = endpoints = 0
    command = f"backfill-elo --start-year {start_year} --end-year {end_year}"
    moment = now or datetime.now(FOOTBALL_TZ)

    with store.RunRecorder(conn, command) as run:
        for year in range(start_year, end_year + 1):
            weekly_cutoffs, _season_final = _cutoffs(conn, year, now=moment)
            team_rows = _fetch(run, f"teams/fbs:{year}", partial(client.fetch_fbs_teams, year))
            endpoints += 1
            resolver = _team_resolver(team_rows)
            due = elo_weeks_due(conn, year, weekly_cutoffs, now=moment)

            for week, as_of_utc in sorted(due.items()):
                if _elo_week_stored(conn, year, week, season_type) and _week_games_complete(
                    conn, year, week, season_type
                ):
                    continue
                written, skipped = _backfill_elo_week(
                    conn, client, run, resolver,
                    year=year, week=week, as_of_utc=as_of_utc, season_type=season_type,
                )
                endpoints += 1
                rating_count += written
                filtered += skipped
            conn.commit()

        run.add_rows(rating_count)
        conn.commit()

    return EloBackfillSummary(
        seasons=end_year - start_year + 1,
        endpoints=endpoints,
        ratings=rating_count,
        filtered=filtered,
    )


@dataclass(frozen=True)
class AdvancedBackfillSummary:
    seasons: int
    endpoints: int
    advanced: int
    filtered: int

    def as_text(self) -> str:
        return (
            f"CFBD advanced-stat backfill wrote {self.advanced} snapshots across "
            f"{self.seasons} season(s) and {self.endpoints} healthy endpoints. "
            f"Filtered {self.filtered} non-FBS rows."
        )


def backfill_advanced(
    conn: sqlite3.Connection,
    client: CFBDClient,
    *,
    start_year: int,
    end_year: int,
    now: datetime | None = None,
) -> AdvancedBackfillSummary:
    """Backfill weekly advanced stats for seasons that have already started.

    The daily job calls this for the current season. ``backfill_fundamentals``
    remains the historical loader and still walks every stored week; this
    entry point uses the same US Eastern week filter as ``backfill_elo``, so
    a morning run does not request weeks whose games are all still ahead of
    ``now``. A week that already has a stored advanced snapshot is not
    requested again once every game in that week is completed, for the same
    reason as Elo: the HTTP cache does not survive the workflow restore. An
    in-progress week is still requested. The as-of stamp for a week that is
    requested is unchanged (latest kickoff that week, plus one day).
    """
    if start_year > end_year:
        raise SchemaError("start_year must be less than or equal to end_year")

    advanced_count = filtered = endpoints = 0
    command = f"backfill-advanced --start-year {start_year} --end-year {end_year}"

    with store.RunRecorder(conn, command) as run:
        for year in range(start_year, end_year + 1):
            weekly_cutoffs, _season_final = _cutoffs(conn, year)
            team_rows = _fetch(run, f"teams/fbs:{year}", partial(client.fetch_fbs_teams, year))
            endpoints += 1
            resolver = _team_resolver(team_rows)
            due = elo_weeks_due(conn, year, weekly_cutoffs, now=now)

            for week, as_of_utc in sorted(due.items()):
                if _advanced_week_stored(conn, year, week) and _week_games_complete(
                    conn, year, week, "regular"
                ):
                    continue
                written, skipped = _backfill_advanced_week(
                    conn,
                    client,
                    run,
                    resolver,
                    year=year,
                    week=week,
                    as_of_utc=as_of_utc,
                )
                endpoints += 1
                advanced_count += written
                filtered += skipped
            conn.commit()

        run.add_rows(advanced_count)
        conn.commit()

    return AdvancedBackfillSummary(
        seasons=end_year - start_year + 1,
        endpoints=endpoints,
        advanced=advanced_count,
        filtered=filtered,
    )


@dataclass(frozen=True)
class RecruitingBackfillSummary:
    seasons: int
    endpoints: int
    recruiting: int
    filtered: int

    def as_text(self) -> str:
        return (
            f"CFBD recruiting backfill wrote {self.recruiting} recruiting rows across "
            f"{self.seasons} season(s) and {self.endpoints} healthy endpoints. "
            f"Filtered {self.filtered} non-FBS rows."
        )


@dataclass(frozen=True)
class PortalBackfillSummary:
    seasons: int
    endpoints: int
    players: int
    composites: int

    def as_text(self) -> str:
        return (
            f"CFBD transfer portal backfill wrote {self.players} player movements and "
            f"{self.composites} team composites across {self.seasons} season(s) and "
            f"{self.endpoints} healthy endpoints."
        )


def _preseason_cutoff(
    conn: sqlite3.Connection, season: int, explicit_as_of: str | None = None
) -> str:
    if explicit_as_of is not None:
        return explicit_as_of
    game_row = conn.execute(
        """SELECT MIN(kickoff_utc) AS min_kickoff FROM games
           WHERE source = 'cfbd' AND season = ? AND season_type = 'regular'""",
        (season,),
    ).fetchone()
    if game_row and game_row["min_kickoff"]:
        return str(game_row["min_kickoff"])
    return f"{season}-08-01T00:00:00+00:00"


def backfill_recruiting(
    conn: sqlite3.Connection,
    client: CFBDClient,
    *,
    start_year: int,
    end_year: int,
    as_of_utc: str | None = None,
) -> RecruitingBackfillSummary:
    if start_year > end_year:
        raise SchemaError("start_year must be less than or equal to end_year")

    recruiting_count = filtered = endpoints = 0
    command = f"backfill-recruiting --start-year {start_year} --end-year {end_year}"

    with store.RunRecorder(conn, command) as run:
        for year in range(start_year, end_year + 1):
            season_as_of = _preseason_cutoff(conn, year, as_of_utc)
            team_rows = _fetch(run, f"teams/fbs:{year}", partial(client.fetch_fbs_teams, year))
            endpoints += 1
            for raw in team_rows:
                store.upsert_team(conn, parse_team(raw))
            resolver = _team_resolver(team_rows)

            rec_endpoint = f"recruiting/teams:{year}"
            raw_rec = _fetch(run, rec_endpoint, partial(client.fetch_recruiting_teams, year))
            endpoints += 1
            rec = [parse_recruiting_team(row, as_of_utc=season_as_of) for row in raw_rec]
            _check_season(rec, year, rec_endpoint)
            rec, skipped = _resolve_rows(
                rec, resolver, endpoint=rec_endpoint, allow_unresolved=True
            )
            filtered += skipped
            recruiting_count += store.insert_team_recruiting(conn, rec)
            conn.commit()

        run.add_rows(recruiting_count)
        conn.commit()

    return RecruitingBackfillSummary(
        seasons=end_year - start_year + 1,
        endpoints=endpoints,
        recruiting=recruiting_count,
        filtered=filtered,
    )


def backfill_portal(
    conn: sqlite3.Connection,
    client: CFBDClient,
    *,
    start_year: int,
    end_year: int,
    as_of_utc: str | None = None,
) -> PortalBackfillSummary:
    if start_year > end_year:
        raise SchemaError("start_year must be less than or equal to end_year")

    players_count = composites_count = endpoints = 0
    command = f"backfill-portal --start-year {start_year} --end-year {end_year}"

    with store.RunRecorder(conn, command) as run:
        for year in range(start_year, end_year + 1):
            season_as_of = _preseason_cutoff(conn, year, as_of_utc)
            team_rows = _fetch(run, f"teams/fbs:{year}", partial(client.fetch_fbs_teams, year))
            endpoints += 1
            for raw in team_rows:
                store.upsert_team(conn, parse_team(raw))
            resolver = _team_resolver(team_rows)

            portal_endpoint = f"player/portal:{year}"
            raw_portal = _fetch(run, portal_endpoint, partial(client.fetch_transfer_portal, year))
            endpoints += 1
            players = [parse_transfer_player(row) for row in raw_portal]
            _check_season(players, year, portal_endpoint)

            for p in players:
                p["origin_team_id"] = resolver.get(_name_key(p.get("origin_name")))
                p["destination_team_id"] = resolver.get(_name_key(p.get("destination_name")))

            players_count += store.insert_transfer_portal_players(conn, players)
            preseason_players = [
                p for p in players if str(p.get("as_of_utc") or "") <= season_as_of
            ]
            composites = build_team_portal_composites(
                preseason_players,
                season=year,
                as_of_utc=season_as_of,
                fbs_team_ids=resolver.values(),
            )
            composites_count += store.insert_team_portal_composites(conn, composites)
            conn.commit()

        run.add_rows(players_count + composites_count)
        conn.commit()

    return PortalBackfillSummary(
        seasons=end_year - start_year + 1,
        endpoints=endpoints,
        players=players_count,
        composites=composites_count,
    )


def backfill_recruiting_and_portal(
    conn: sqlite3.Connection,
    client: CFBDClient,
    *,
    start_year: int,
    end_year: int,
    as_of_utc: str | None = None,
) -> tuple[RecruitingBackfillSummary, PortalBackfillSummary]:
    recruiting = backfill_recruiting(
        conn, client, start_year=start_year, end_year=end_year, as_of_utc=as_of_utc
    )
    portal = backfill_portal(
        conn, client, start_year=start_year, end_year=end_year, as_of_utc=as_of_utc
    )
    return recruiting, portal
