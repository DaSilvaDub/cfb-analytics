"""SQLite store: connection handling and forward-only numbered migrations.

Design rules that the rest of the package depends on:

* **Append-only where values change.** Anything that can move during a week
  (odds, injury designations, weather) is keyed by ``as_of_utc`` and inserted,
  never updated. The backtest reconstructs any point in time by filtering on
  that column, which is what makes the leakage guard in ``features.asof``
  possible at all.
* **Migrations are additive and numbered.** A migration is never edited once
  committed; correcting one means adding the next.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from cfb_analytics import paths

SCHEMA_MIGRATIONS_DDL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    applied_utc TEXT NOT NULL
);
"""

MIGRATION_001 = """
-- Provenance for every command that writes to this database.
CREATE TABLE IF NOT EXISTS runs (
    run_id       TEXT PRIMARY KEY,
    command      TEXT NOT NULL,
    started_utc  TEXT NOT NULL,
    finished_utc TEXT,
    status       TEXT NOT NULL DEFAULT 'running',
    rows_written INTEGER NOT NULL DEFAULT 0,
    source_versions_json TEXT,
    error        TEXT
);

CREATE TABLE IF NOT EXISTS venues (
    venue_id   TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    city       TEXT,
    state      TEXT,
    latitude   REAL,
    longitude  REAL,
    elevation_m REAL,
    surface    TEXT,
    dome       INTEGER,
    capacity   INTEGER,
    timezone   TEXT
);

CREATE TABLE IF NOT EXISTS teams (
    team_id     TEXT PRIMARY KEY,      -- Outlier teamId; CFBD id joined in a later migration
    cfbd_id     INTEGER,
    -- Nullable on purpose. SQLite checks NOT NULL against the proposed row
    -- BEFORE ON CONFLICT resolution, so a NOT NULL here would make the
    -- COALESCE upsert in ingest.store raise on a feed row with a missing
    -- name -- crashing a whole slate over a cosmetic field.
    school      TEXT,
    alias       TEXT,
    market      TEXT,
    conference  TEXT,
    classification TEXT,
    venue_id    TEXT REFERENCES venues(venue_id),
    first_seen_utc TEXT NOT NULL,
    last_seen_utc  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_teams_alias ON teams(alias);

CREATE TABLE IF NOT EXISTS games (
    game_id       TEXT PRIMARY KEY,    -- Outlier eventId
    season        INTEGER,
    week          INTEGER,
    season_type   TEXT,
    kickoff_utc   TEXT NOT NULL,
    day_of_week   TEXT,
    neutral_site  INTEGER,
    conference_game INTEGER,
    home_team_id  TEXT NOT NULL REFERENCES teams(team_id),
    away_team_id  TEXT NOT NULL REFERENCES teams(team_id),
    venue_name    TEXT,
    network       TEXT,
    status        TEXT,
    home_points   INTEGER,
    away_points   INTEGER,
    completed     INTEGER NOT NULL DEFAULT 0,
    source        TEXT NOT NULL,
    ingested_utc  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_games_kickoff ON games(kickoff_utc);
CREATE INDEX IF NOT EXISTS idx_games_slate ON games(substr(kickoff_utc, 1, 10));

-- Append-only. One row per (game, book, market, side, line) observation.
CREATE TABLE IF NOT EXISTS odds_snapshots (
    snapshot_id     TEXT PRIMARY KEY,  -- deterministic hash: re-ingesting is idempotent
    game_id         TEXT NOT NULL REFERENCES games(game_id),
    market_id       TEXT,
    book            TEXT NOT NULL,
    captured_utc    TEXT NOT NULL,
    market          TEXT NOT NULL CHECK (market IN ('ML','SPREAD','TOTAL')),
    side            TEXT,
    line            REAL,
    price_american  INTEGER,
    price_decimal   REAL,
    is_primary      INTEGER,
    source          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_odds_game_market ON odds_snapshots(game_id, market, captured_utc);
CREATE INDEX IF NOT EXISTS idx_odds_book ON odds_snapshots(book);

-- Append-only injury/availability designations.
CREATE TABLE IF NOT EXISTS availability (
    game_id        TEXT NOT NULL REFERENCES games(game_id),
    team_id        TEXT NOT NULL REFERENCES teams(team_id),
    player_id      TEXT NOT NULL,
    as_of_utc      TEXT NOT NULL,
    position       TEXT,
    position_group TEXT,
    designation    TEXT CHECK (designation IN
                     ('Out','Out for Season','Doubtful','Questionable','Probable')),
    injury_type    TEXT,
    return_date    TEXT,
    last_updated_utc TEXT,
    has_news       INTEGER,
    source         TEXT NOT NULL,
    PRIMARY KEY (game_id, team_id, player_id, as_of_utc)
);
CREATE INDEX IF NOT EXISTS idx_availability_team ON availability(team_id, as_of_utc);

-- Per-source fetch outcomes, so a degraded run is visible rather than silent.
CREATE TABLE IF NOT EXISTS source_health (
    run_id      TEXT NOT NULL,
    source      TEXT NOT NULL,
    endpoint    TEXT NOT NULL,
    observed_utc TEXT NOT NULL,
    ok          INTEGER NOT NULL,
    rows        INTEGER,
    detail      TEXT,
    PRIMARY KEY (run_id, source, endpoint)
);
"""

MIGRATION_002 = """
-- The slate a game belongs to: its US Eastern calendar date, NOT kickoff_utc[:10].
-- Stored rather than derived because SQLite has no time-zone database, so every
-- slate query would otherwise have to round-trip through Python.
ALTER TABLE games ADD COLUMN football_date TEXT;
CREATE INDEX IF NOT EXISTS idx_games_football_date ON games(football_date);
"""


def _backfill_football_date(conn: sqlite3.Connection) -> None:
    """Populate games.football_date for rows written before migration 002."""
    from cfb_analytics.utils import football_date

    rows = conn.execute(
        "SELECT game_id, kickoff_utc FROM games WHERE football_date IS NULL"
    ).fetchall()
    conn.executemany(
        "UPDATE games SET football_date = ? WHERE game_id = ?",
        [(football_date(row["kickoff_utc"]), row["game_id"]) for row in rows],
    )


MIGRATION_003 = """
-- Vig-free market view, one row per (game, market, line, side, capture).
-- Append-only like odds_snapshots: a later capture is a new row, so the
-- backtest can reconstruct what the market said at any point before kickoff.
CREATE TABLE IF NOT EXISTS market_consensus (
    game_id        TEXT NOT NULL REFERENCES games(game_id),
    market         TEXT NOT NULL,
    line           REAL,
    side           TEXT NOT NULL,
    as_of_utc      TEXT NOT NULL,
    n_books        INTEGER NOT NULL,
    consensus_price INTEGER,
    best_price     INTEGER,
    best_book      TEXT,
    hold           REAL,
    anchor         TEXT NOT NULL,          -- sharp | all_books | none
    prob_multiplicative REAL,
    prob_shin      REAL,
    prob_power     REAL,
    prob_spread    REAL,                   -- max-min across methods
    flags          TEXT,
    PRIMARY KEY (game_id, market, line, side, as_of_utc)
);
CREATE INDEX IF NOT EXISTS idx_consensus_game ON market_consensus(game_id, market);

CREATE TABLE IF NOT EXISTS line_movement (
    game_id     TEXT NOT NULL REFERENCES games(game_id),
    market      TEXT NOT NULL,
    side        TEXT NOT NULL,
    as_of_utc   TEXT NOT NULL,
    open_line   REAL,
    open_price  INTEGER,
    current_line REAL,
    current_price INTEGER,
    move_magnitude REAL,
    move_direction TEXT,
    rlm_flag    INTEGER NOT NULL DEFAULT 0,
    -- Always 'line_only'. True RLM needs ticket/money percentages, which no
    -- free source provides; the weaker inference is labelled, never dressed up.
    rlm_basis   TEXT NOT NULL DEFAULT 'line_only',
    PRIMARY KEY (game_id, market, side, as_of_utc)
);
"""

MIGRATION_004 = """
-- Historical affiliation must be append-only by season; overwriting `teams`
-- would erase conference changes across the backfill window.
CREATE TABLE IF NOT EXISTS team_seasons (
    team_id        TEXT NOT NULL REFERENCES teams(team_id),
    season         INTEGER NOT NULL,
    source         TEXT NOT NULL,
    conference     TEXT,
    division       TEXT,
    classification TEXT,
    venue_id       TEXT REFERENCES venues(venue_id),
    PRIMARY KEY (team_id, season, source)
);
CREATE INDEX IF NOT EXISTS idx_team_seasons_season ON team_seasons(season);

CREATE TABLE IF NOT EXISTS team_aliases (
    team_id    TEXT NOT NULL REFERENCES teams(team_id),
    source     TEXT NOT NULL,
    alias      TEXT NOT NULL,
    alias_type TEXT NOT NULL,
    PRIMARY KEY (team_id, source, alias)
);
"""

MIGRATION_005 = """
-- CFBD fundamentals. `snapshot_scope` is a blocking leakage contract:
-- SP+ and SRS have no week parameter and are season-final only, while Elo is
-- captured at an explicit post-week cutoff. Consumers must never treat a
-- season-final row as knowable before a game in that same season.
CREATE TABLE IF NOT EXISTS team_ratings (
    snapshot_id      TEXT PRIMARY KEY,
    season          INTEGER NOT NULL,
    period          TEXT NOT NULL,
    week            INTEGER,
    season_type     TEXT,
    team_id         TEXT NOT NULL REFERENCES teams(team_id),
    source          TEXT NOT NULL CHECK (source IN ('sp', 'srs', 'elo_cfbd')),
    snapshot_scope  TEXT NOT NULL CHECK (snapshot_scope IN ('weekly', 'season_final')),
    provenance_mode TEXT NOT NULL DEFAULT 'reconstructed'
        CHECK (provenance_mode IN ('reconstructed', 'observed')),
    as_of_utc       TEXT NOT NULL,
    ingested_utc    TEXT NOT NULL,
    rating          REAL,
    ranking         INTEGER,
    off_rating      REAL,
    def_rating      REAL,
    st_rating       REAL,
    sos             REAL,
    second_order_wins REAL,
    CHECK ((snapshot_scope = 'weekly' AND week IS NOT NULL AND season_type IS NOT NULL
            AND period = printf('%s:week:%02d', season_type, week))
        OR (snapshot_scope = 'season_final' AND week IS NULL AND season_type IS NULL
            AND period = 'season_final'))
);
CREATE INDEX IF NOT EXISTS idx_team_ratings_asof
    ON team_ratings(team_id, source, as_of_utc);

-- One cumulative through-week snapshot per side. CFBD calls PPA "predicted
-- points added"; it is stored as PPA rather than relabelled as EPA.
CREATE TABLE IF NOT EXISTS team_season_advanced (
    snapshot_id      TEXT PRIMARY KEY,
    season          INTEGER NOT NULL,
    week            INTEGER NOT NULL,
    team_id         TEXT NOT NULL REFERENCES teams(team_id),
    side            TEXT NOT NULL CHECK (side IN ('off', 'def')),
    as_of_utc       TEXT NOT NULL,
    ingested_utc    TEXT NOT NULL,
    provenance_mode TEXT NOT NULL DEFAULT 'reconstructed'
        CHECK (provenance_mode IN ('reconstructed', 'observed')),
    garbage_excluded INTEGER NOT NULL CHECK (garbage_excluded IN (0, 1)),
    plays           INTEGER,
    drives          INTEGER,
    ppa             REAL,
    total_ppa       REAL,
    success_rate    REAL,
    explosiveness   REAL,
    points_per_opportunity REAL,
    havoc           REAL,
    line_yards      REAL,
    stuff_rate      REAL,
    passing_ppa     REAL,
    rushing_ppa     REAL,
    passing_success_rate REAL,
    rushing_success_rate REAL
);
CREATE INDEX IF NOT EXISTS idx_team_advanced_asof
    ON team_season_advanced(team_id, as_of_utc);

CREATE TABLE IF NOT EXISTS returning_production (
    snapshot_id      TEXT PRIMARY KEY,
    season          INTEGER NOT NULL,
    team_id         TEXT NOT NULL REFERENCES teams(team_id),
    availability_class TEXT NOT NULL DEFAULT 'preseason'
        CHECK (availability_class = 'preseason'),
    ingested_utc    TEXT NOT NULL,
    total_ppa       REAL,
    passing_ppa     REAL,
    receiving_ppa   REAL,
    rushing_ppa     REAL,
    percent_ppa     REAL,
    percent_passing_ppa REAL,
    percent_receiving_ppa REAL,
    percent_rushing_ppa REAL,
    usage           REAL,
    passing_usage   REAL,
    receiving_usage REAL,
    rushing_usage   REAL
);
CREATE INDEX IF NOT EXISTS idx_returning_production_season
    ON returning_production(season, team_id, ingested_utc);

CREATE TABLE IF NOT EXISTS team_talent (
    snapshot_id      TEXT PRIMARY KEY,
    season          INTEGER NOT NULL,
    team_id         TEXT NOT NULL REFERENCES teams(team_id),
    availability_class TEXT NOT NULL DEFAULT 'preseason'
        CHECK (availability_class = 'preseason'),
    ingested_utc    TEXT NOT NULL,
    talent_composite REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_team_talent_season
    ON team_talent(season, team_id, ingested_utc);
"""

MIGRATION_006 = """
CREATE TABLE IF NOT EXISTS feature_rows (
    game_id            TEXT NOT NULL REFERENCES games(game_id),
    team_id            TEXT NOT NULL REFERENCES teams(team_id),
    feature_key        TEXT NOT NULL,
    feature_value      REAL NOT NULL,
    source             TEXT NOT NULL,
    availability_class TEXT NOT NULL
        CHECK (availability_class IN ('preseason', 'weekly', 'pregame')),
    source_season      INTEGER,
    source_week        INTEGER,
    source_detail      TEXT,
    generated_utc      TEXT NOT NULL,
    PRIMARY KEY (game_id, team_id, feature_key, source)
);
CREATE INDEX IF NOT EXISTS idx_feature_rows_game ON feature_rows(game_id, team_id);
"""


MIGRATION_007 = """
-- Games link to venues by ID, not by name. Seven venue names are shared by
-- more than one venue ("Memorial Stadium" x3, "Husky Stadium" x3), so a
-- name join returned 10,973 rows for 10,465 games and would have attached
-- the wrong city's weather to those games.
ALTER TABLE games ADD COLUMN venue_id TEXT REFERENCES venues(venue_id);
CREATE INDEX IF NOT EXISTS idx_games_venue ON games(venue_id);

-- Append-only weather observations, one row per (game, capture).
-- Forecasts move, so a later capture is a new row and the backtest can ask
-- what the forecast said at any point before kickoff.
CREATE TABLE IF NOT EXISTS weather (
    game_id        TEXT NOT NULL REFERENCES games(game_id),
    as_of_utc      TEXT NOT NULL,
    hours_to_kick  REAL,
    temp_c         REAL,
    wind_kph       REAL,
    wind_gust_kph  REAL,
    wind_dir_deg   REAL,
    precip_mm      REAL,
    precip_prob    REAL,
    humidity       REAL,
    -- 1 = forecast (may still change), 0 = reanalysis of what actually happened.
    is_forecast    INTEGER NOT NULL,
    -- Indoor games have no weather. Recorded explicitly rather than left NULL,
    -- so "roof" is distinguishable from "we failed to fetch".
    is_indoor      INTEGER NOT NULL DEFAULT 0,
    source         TEXT NOT NULL,
    PRIMARY KEY (game_id, as_of_utc)
);
CREATE INDEX IF NOT EXISTS idx_weather_game ON weather(game_id);
"""


def _backfill_game_venue_id(conn: sqlite3.Connection) -> None:
    """Resolve venue_id from venue_name -- but only where the name is unique.

    Ambiguous names are left NULL rather than resolved to an arbitrary match.
    A wrong venue means a wrong latitude, which means a confident forecast for
    the wrong city; a NULL is honest and the weather ingest skips it. Rows
    ingested after this migration carry CFBD's venueId directly and need no
    guessing at all.
    """
    unambiguous = conn.execute(
        """SELECT name, MIN(venue_id) AS venue_id FROM venues
           WHERE name IS NOT NULL
           GROUP BY name HAVING COUNT(*) = 1"""
    ).fetchall()
    lookup = {str(row["name"]): str(row["venue_id"]) for row in unambiguous}
    if not lookup:
        return
    rows = conn.execute(
        "SELECT game_id, venue_name FROM games WHERE venue_id IS NULL AND venue_name IS NOT NULL"
    ).fetchall()
    updates = [
        (lookup[str(row["venue_name"])], row["game_id"])
        for row in rows
        if str(row["venue_name"]) in lookup
    ]
    conn.executemany("UPDATE games SET venue_id = ? WHERE game_id = ?", updates)


MIGRATION_008 = """
-- Player dimension. Unlike availability (injuries), names ARE stored here:
-- this is public roster/bio data feeding human-readable output ("QB1 is
-- Jalen Milroe"), not injury-adjacent data, and the plan's report sections
-- name specific players by design.
CREATE TABLE IF NOT EXISTS players (
    player_id      TEXT PRIMARY KEY,   -- cfbd:<id>
    name           TEXT NOT NULL,
    first_seen_utc TEXT NOT NULL,
    last_seen_utc  TEXT NOT NULL
);

-- Roster attributes are season-scoped, not a single mutable dimension row:
-- a player who is a Junior in 2025 is a Senior in 2026, and CFBD's own
-- roster feed is season-parameterised for exactly this reason.
CREATE TABLE IF NOT EXISTS player_seasons (
    player_id    TEXT NOT NULL REFERENCES players(player_id),
    season       INTEGER NOT NULL,
    team_id      TEXT NOT NULL REFERENCES teams(team_id),
    position     TEXT,
    -- CFBD's 'year' field: an integer years-in-program count (1=freshman,
    -- 4/5=senior/grad), not an FR/SO/JR/SR enum. Treated as a numeric proxy
    -- for experience, not eligibility class.
    class_year   INTEGER,
    height_in    INTEGER,
    weight_lb    INTEGER,
    home_state   TEXT,
    source       TEXT NOT NULL,
    ingested_utc TEXT NOT NULL,
    PRIMARY KEY (player_id, season)
);
CREATE INDEX IF NOT EXISTS idx_player_seasons_team
    ON player_seasons(team_id, season, position);

-- Per-game passing box score. One row per (game, player); CFBD reports a
-- completed final line, not an evolving one, so INSERT OR REPLACE is safe --
-- unlike odds or weather, there is no "a later capture changed the number".
CREATE TABLE IF NOT EXISTS player_game_passing (
    game_id       TEXT NOT NULL REFERENCES games(game_id),
    team_id       TEXT NOT NULL REFERENCES teams(team_id),
    player_id     TEXT NOT NULL REFERENCES players(player_id),
    season        INTEGER NOT NULL,
    week          INTEGER,
    completions   INTEGER,
    attempts      INTEGER,
    yards         INTEGER,
    avg_yards     REAL,
    touchdowns    INTEGER,
    interceptions INTEGER,
    qbr           REAL,
    source        TEXT NOT NULL,
    ingested_utc  TEXT NOT NULL,
    PRIMARY KEY (game_id, player_id)
);
CREATE INDEX IF NOT EXISTS idx_player_game_passing_team
    ON player_game_passing(team_id, season, week);
"""

# (version, name, SQL, optional Python step run after the SQL in the same transaction).
# The Python hook exists because some backfills need the IANA time-zone database,
# which SQLite does not have.
MIGRATION_009 = """
-- Internally-fit team ratings (ridge, and eventually Elo), kept separate from
-- the CFBD-sourced team_ratings table rather than widened into it: that
-- table's schema is a specific CFBD snapshot contract (period must be
-- 'week:NN' or 'season_final', source CHECK restricted to CFBD's own three
-- providers), which does not naturally fit a rating produced as of an
-- arbitrary kickoff cutoff for a walk-forward backtest.
CREATE TABLE IF NOT EXISTS internal_team_ratings (
    season          INTEGER NOT NULL,
    -- The exact leakage cutoff used for this fit: only games with
    -- kickoff_utc strictly before this were used. NOT a CFBD week label,
    -- since a walk-forward backtest fits at arbitrary points in time.
    as_of_utc       TEXT NOT NULL,
    team_id         TEXT NOT NULL REFERENCES teams(team_id),
    model           TEXT NOT NULL CHECK (model IN ('internal_ridge')),
    offense         REAL NOT NULL,
    defense         REAL NOT NULL,
    team_games      INTEGER NOT NULL,
    ridge_lambda    REAL,
    home_field_advantage REAL,
    league_avg_points REAL,
    -- Total games used across the WHOLE league fit (not just this team's own
    -- games), so a low-data early-season fit is visible on every row.
    n_games_in_fit  INTEGER NOT NULL,
    generated_utc   TEXT NOT NULL,
    PRIMARY KEY (season, as_of_utc, team_id, model)
);
CREATE INDEX IF NOT EXISTS idx_internal_ratings_team
    ON internal_team_ratings(team_id, season, as_of_utc);
"""

# A new table rather than widening internal_team_ratings (migration 009's
# own comment anticipated Elo joining it, but its shape does not fit: Elo
# has one rating per team, not an offense/defense split, and its own
# ridge_lambda/league_avg_points columns are meaningless for Elo). Loosening
# those NOT NULL constraints to fit both models would need a full table
# rebuild in SQLite anyway (no ALTER ... DROP CONSTRAINT), for a table that
# would then need nullable columns depending on which model wrote the row --
# a dedicated table is the same pattern already used for every other
# new capability in this store (weather, players, internal_team_ratings
# itself), not an exception to it.
MIGRATION_010 = """
CREATE TABLE IF NOT EXISTS internal_elo_ratings (
    season          INTEGER NOT NULL,
    -- The exact leakage cutoff used for this fit: only games with
    -- kickoff_utc strictly before this were used.
    as_of_utc       TEXT NOT NULL,
    team_id         TEXT NOT NULL,
    -- No FK to teams(team_id): the FCS-pooling synthetic identifier
    -- (models.elo.POOL_TEAM_ID) is a legitimate row here and is never a
    -- real team.
    model           TEXT NOT NULL CHECK (model IN ('internal_elo')),
    rating          REAL NOT NULL,
    team_games      INTEGER NOT NULL,
    k_factor        REAL,
    home_field_advantage REAL,
    -- Total games used across the WHOLE league fit (not just this team's own
    -- games), so a low-data early-season fit is visible on every row.
    n_games_in_fit  INTEGER NOT NULL,
    generated_utc   TEXT NOT NULL,
    PRIMARY KEY (season, as_of_utc, team_id, model)
);
CREATE INDEX IF NOT EXISTS idx_internal_elo_ratings_team
    ON internal_elo_ratings(team_id, season, as_of_utc);
"""

MIGRATION_011 = """
-- No schema change: this migration exists for its hook, which merges the two
-- identity namespaces that had grown up side by side. The index is what makes
-- the canonical game lookup (source + slate date) cheap enough to rebuild on
-- every ingest.
CREATE INDEX IF NOT EXISTS idx_games_source_slate ON games(source, football_date);
"""


MIGRATION_012 = """
-- Team-prop market state is deliberately separate from the gameline consensus
-- tables.  A team id is part of the market identity: HOME OVER 27.5 and AWAY
-- OVER 27.5 are different markets even when every other field is identical.
CREATE TABLE IF NOT EXISTS team_prop_odds_snapshots (
    snapshot_id     TEXT PRIMARY KEY,
    game_id         TEXT NOT NULL REFERENCES games(game_id),
    team_id         TEXT NOT NULL REFERENCES teams(team_id),
    market_id       TEXT,
    book            TEXT NOT NULL,
    captured_utc    TEXT NOT NULL,
    market          TEXT NOT NULL CHECK (market IN (
        'team_total_points',
        'team_offensive_yards',
        'team_receiving_yards',
        'team_rushing_yards'
    )),
    side            TEXT NOT NULL CHECK (side IN ('OVER', 'UNDER')),
    line            REAL NOT NULL,
    price_american  INTEGER NOT NULL,
    price_decimal   REAL,
    is_primary      INTEGER NOT NULL DEFAULT 0,
    source          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_team_prop_odds_identity
    ON team_prop_odds_snapshots(
        game_id, team_id, market, line, side, captured_utc
    );

CREATE TABLE IF NOT EXISTS team_prop_consensus (
    game_id          TEXT NOT NULL REFERENCES games(game_id),
    team_id          TEXT NOT NULL REFERENCES teams(team_id),
    market           TEXT NOT NULL CHECK (market IN (
        'team_total_points',
        'team_offensive_yards',
        'team_receiving_yards',
        'team_rushing_yards'
    )),
    line             REAL NOT NULL,
    side             TEXT NOT NULL CHECK (side IN ('OVER', 'UNDER')),
    as_of_utc        TEXT NOT NULL,
    n_books          INTEGER NOT NULL CHECK (n_books >= 0),
    consensus_price  INTEGER,
    best_price       INTEGER,
    best_book        TEXT,
    hold             REAL,
    prob_multiplicative REAL,
    prob_shin        REAL,
    prob_power       REAL,
    flags            TEXT,
    PRIMARY KEY (game_id, team_id, market, line, side, as_of_utc)
);
CREATE INDEX IF NOT EXISTS idx_team_prop_consensus_asof
    ON team_prop_consensus(game_id, team_id, market, as_of_utc);

CREATE TABLE IF NOT EXISTS team_prop_movement (
    game_id       TEXT NOT NULL REFERENCES games(game_id),
    team_id       TEXT NOT NULL REFERENCES teams(team_id),
    market        TEXT NOT NULL,
    side          TEXT NOT NULL CHECK (side IN ('OVER', 'UNDER')),
    as_of_utc     TEXT NOT NULL,
    open_line     REAL,
    current_line  REAL,
    rlm_flag      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (game_id, team_id, market, side, as_of_utc)
);
CREATE INDEX IF NOT EXISTS idx_team_prop_movement_asof
    ON team_prop_movement(game_id, team_id, market, as_of_utc);
"""


def _merge_outlier_identities(conn: sqlite3.Connection) -> None:
    """Fold Outlier-keyed rows onto the canonical CFBD game and team ids.

    Until now the two ingests minted primary keys in disjoint namespaces --
    ``cfbd:401`` beside Outlier's ``eventId`` -- so one real game was two rows,
    each holding half the books. The board listed every side twice and no
    consensus saw the whole market.

    Three rules govern what happens to the existing data:

    1. **Raw observations are re-keyed, never dropped.** ``odds_snapshots`` is
       the actual captured market and cannot be re-fetched for a past capture
       time. ``snapshot_id`` is recomputed rather than carried over, because it
       is a hash *of* ``game_id``: leaving a stale id would break the
       re-ingest-is-idempotent guarantee that hash exists to provide, and the
       next capture of an unchanged price would insert a duplicate.
    2. **Derived rows are deleted, not moved.** ``market_consensus`` and
       ``line_movement`` computed over a split book set are wrong on *both*
       sides of the split, so they are cleared for the canonical game too and
       rebuilt by ``build_market_for_slate``. Absent beats confidently wrong.
    3. **Anything that does not resolve is left exactly where it is.** An
       unresolved Outlier game keeps ``source = 'outlier'`` and stays visible
       rather than being quietly deleted or force-matched.
    """
    from cfb_analytics.ingest.identity import CanonicalResolver
    from cfb_analytics.utils import stable_id

    resolver = CanonicalResolver(conn)

    team_map: dict[str, str] = {}
    for row in conn.execute(
        "SELECT team_id, school, alias, market FROM teams WHERE cfbd_id IS NULL"
    ):
        canonical = resolver.team_id(
            {"school": row["school"], "alias": row["alias"], "market": row["market"]}
        )
        if canonical:
            team_map[str(row["team_id"])] = canonical

    game_map: dict[str, str] = {}
    for row in conn.execute(
        """SELECT game_id, home_team_id, away_team_id, football_date
           FROM games WHERE source <> 'cfbd'"""
    ):
        home = team_map.get(str(row["home_team_id"]))
        away = team_map.get(str(row["away_team_id"]))
        if not home or not away:
            continue
        match = resolver.game(
            home_team_id=home,
            away_team_id=away,
            football_date=str(row["football_date"]),
        )
        # An orientation disagreement would relabel HOME/AWAY prices onto the
        # wrong team, so such a game is left unmerged for a human to look at.
        if match is None or not match.orientation_agrees:
            continue
        game_map[str(row["game_id"])] = match.game_id

    if not game_map:
        return

    # Preserve the feed's vocabulary before its team rows go away, so the
    # mapping survives as data rather than having to be re-derived every run.
    for old_team, canonical_team in team_map.items():
        names = conn.execute(
            "SELECT alias, market FROM teams WHERE team_id = ?", (old_team,)
        ).fetchone()
        if names is None:
            continue
        conn.executemany(
            """INSERT OR IGNORE INTO team_aliases (team_id, source, alias, alias_type)
               VALUES (?, 'outlier', ?, ?)""",
            [
                (canonical_team, str(names[field]), alias_type)
                for field, alias_type in (("market", "market"), ("alias", "abbreviation"))
                if names[field]
            ],
        )

    # Rule 2: clear derived rows on both sides of every merge.
    affected = sorted(set(game_map) | set(game_map.values()))
    placeholders = ", ".join("?" for _ in affected)
    for table in ("market_consensus", "line_movement"):
        conn.execute(f"DELETE FROM {table} WHERE game_id IN ({placeholders})", affected)

    # Rule 1: re-key raw observations, recomputing the content hash.
    for old_game, new_game in game_map.items():
        rows = conn.execute(
            """SELECT snapshot_id, source, book, market, side, line,
                      price_american, captured_utc
               FROM odds_snapshots WHERE game_id = ?""",
            (old_game,),
        ).fetchall()
        conn.executemany(
            "UPDATE OR IGNORE odds_snapshots SET snapshot_id = ?, game_id = ? "
            "WHERE snapshot_id = ?",
            [
                (
                    stable_id(
                        row["source"],
                        new_game,
                        row["book"],
                        row["market"],
                        row["side"],
                        row["line"],
                        row["price_american"],
                        row["captured_utc"],
                    ),
                    new_game,
                    row["snapshot_id"],
                )
                for row in rows
            ],
        )

    conn.executemany(
        "UPDATE OR IGNORE availability SET team_id = ? WHERE team_id = ?",
        [(canonical, old) for old, canonical in team_map.items()],
    )
    for table in ("availability", "weather"):
        conn.executemany(
            f"UPDATE OR IGNORE {table} SET game_id = ? WHERE game_id = ?",
            [(new, old) for old, new in game_map.items()],
        )

    # Whatever did not move collided with an identical canonical row, so the
    # observation is already present under the right key and the leftover is a
    # duplicate. Clearing it is also what lets the games row go (FK).
    old_games = [(game_id,) for game_id in game_map]
    for table in ("odds_snapshots", "availability", "weather"):
        conn.executemany(f"DELETE FROM {table} WHERE game_id = ?", old_games)
    conn.executemany("DELETE FROM games WHERE game_id = ?", old_games)

    # Finally the team rows, but only those nothing points at any more: an
    # unresolved Outlier game still needs its teams.
    conn.executemany(
        """DELETE FROM teams WHERE team_id = ? AND cfbd_id IS NULL
             AND NOT EXISTS (SELECT 1 FROM games
                             WHERE home_team_id = teams.team_id
                                OR away_team_id = teams.team_id)
             AND NOT EXISTS (SELECT 1 FROM availability
                             WHERE team_id = teams.team_id)""",
        [(team_id,) for team_id in team_map],
    )


MIGRATION_013 = """
-- Play-by-play data for historical game replay and live model backtesting.
-- Drives and plays are immutable historical records from CFBD; INSERT OR
-- IGNORE is the correct semantics (re-ingesting the same season is idempotent).
CREATE TABLE IF NOT EXISTS drives (
    drive_id          TEXT PRIMARY KEY,   -- cfbd:<id>
    game_id           TEXT NOT NULL REFERENCES games(game_id),
    drive_number      INTEGER NOT NULL,
    offense_team_id   TEXT NOT NULL REFERENCES teams(team_id),
    defense_team_id   TEXT NOT NULL REFERENCES teams(team_id),
    scoring           INTEGER NOT NULL DEFAULT 0,
    start_period      INTEGER,
    start_yardline    INTEGER,
    start_time_minutes INTEGER,
    start_time_seconds INTEGER,
    end_period        INTEGER,
    end_yardline      INTEGER,
    end_time_minutes  INTEGER,
    end_time_seconds  INTEGER,
    plays             INTEGER,
    yards             INTEGER,
    result            TEXT,               -- CFBD vocabulary: PUNT, TOUCHDOWN, etc.
    ingested_utc      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_drives_game ON drives(game_id, drive_number);

CREATE TABLE IF NOT EXISTS plays (
    play_id           TEXT PRIMARY KEY,   -- cfbd:<id>
    drive_id          TEXT NOT NULL REFERENCES drives(drive_id),
    game_id           TEXT NOT NULL REFERENCES games(game_id),
    offense_team_id   TEXT NOT NULL REFERENCES teams(team_id),
    defense_team_id   TEXT NOT NULL REFERENCES teams(team_id),
    play_number       INTEGER NOT NULL,
    period            INTEGER,
    clock_minutes     INTEGER,
    clock_seconds     INTEGER,
    yard_line         INTEGER,
    down              INTEGER,
    distance          INTEGER,
    yards_gained      INTEGER,
    play_type         TEXT,
    scoring           INTEGER NOT NULL DEFAULT 0,
    ppa               REAL,
    ingested_utc      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_plays_drive ON plays(drive_id);
CREATE INDEX IF NOT EXISTS idx_plays_game ON plays(game_id, period, play_number);
"""

MIGRATION_014 = """
-- Team recruiting class rankings and transfer portal tracking.
CREATE TABLE IF NOT EXISTS team_recruiting (
    snapshot_id          TEXT PRIMARY KEY,
    season               INTEGER NOT NULL,
    team_id              TEXT NOT NULL REFERENCES teams(team_id),
    rank                 INTEGER,
    points               REAL,
    recruiting_composite REAL,
    availability_class   TEXT NOT NULL DEFAULT 'preseason'
        CHECK (availability_class = 'preseason'),
    as_of_utc            TEXT NOT NULL,
    ingested_utc         TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_team_recruiting_asof
    ON team_recruiting(team_id, season, as_of_utc);
CREATE INDEX IF NOT EXISTS idx_team_recruiting_season
    ON team_recruiting(season, team_id, ingested_utc);

CREATE TABLE IF NOT EXISTS transfer_portal_players (
    transfer_id         TEXT PRIMARY KEY,
    season              INTEGER NOT NULL,
    first_name          TEXT,
    last_name           TEXT,
    position            TEXT,
    origin_team_id      TEXT REFERENCES teams(team_id),
    destination_team_id TEXT REFERENCES teams(team_id),
    origin_name         TEXT,
    destination_name    TEXT,
    transfer_date       TEXT,
    rating              REAL,
    stars               INTEGER,
    eligibility         TEXT,
    as_of_utc           TEXT NOT NULL,
    ingested_utc        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_portal_players_dest
    ON transfer_portal_players(destination_team_id, season, as_of_utc);
CREATE INDEX IF NOT EXISTS idx_portal_players_origin
    ON transfer_portal_players(origin_team_id, season, as_of_utc);

CREATE TABLE IF NOT EXISTS team_portal_composites (
    snapshot_id         TEXT PRIMARY KEY,
    season              INTEGER NOT NULL,
    team_id             TEXT NOT NULL REFERENCES teams(team_id),
    additions_score     REAL NOT NULL DEFAULT 0.0,
    departures_score    REAL NOT NULL DEFAULT 0.0,
    net_composite       REAL NOT NULL DEFAULT 0.0,
    additions_count     INTEGER NOT NULL DEFAULT 0,
    departures_count    INTEGER NOT NULL DEFAULT 0,
    availability_class  TEXT NOT NULL DEFAULT 'preseason'
        CHECK (availability_class = 'preseason'),
    as_of_utc           TEXT NOT NULL,
    ingested_utc        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_team_portal_asof
    ON team_portal_composites(team_id, season, as_of_utc);
CREATE INDEX IF NOT EXISTS idx_team_portal_season
    ON team_portal_composites(season, team_id, ingested_utc);
"""

MIGRATION_015 = """
-- Weekly human polls (AP, Coaches, CFP). Distinct from CFBD SP+/SRS rankings:
-- those are season-final computer ratings and must not stand in for the
-- in-season Top 25 used to build a Saturday slate.
CREATE TABLE IF NOT EXISTS team_polls (
    season             INTEGER NOT NULL,
    week               INTEGER NOT NULL,
    season_type        TEXT NOT NULL,
    poll               TEXT NOT NULL,
    rank               INTEGER NOT NULL,
    team_id            TEXT NOT NULL REFERENCES teams(team_id),
    points             INTEGER,
    first_place_votes  INTEGER,
    as_of_utc          TEXT NOT NULL,
    ingested_utc       TEXT NOT NULL,
    PRIMARY KEY (season, week, season_type, poll, team_id)
);
CREATE INDEX IF NOT EXISTS idx_team_polls_week
    ON team_polls(season, week, poll, rank);
CREATE INDEX IF NOT EXISTS idx_team_polls_team
    ON team_polls(team_id, season, week);
"""

MIGRATION_016 = """
-- Frozen OVER-board publishes. Settlement grades this snapshot, never a
-- live rebuild that can pick up post-kick stats.
CREATE TABLE IF NOT EXISTS over_board_snapshots (
    slate_date         TEXT NOT NULL,
    rank               INTEGER NOT NULL,
    game_id            TEXT NOT NULL REFERENCES games(game_id),
    market             TEXT NOT NULL,
    pick               TEXT NOT NULL,
    team_id            TEXT,
    side               TEXT NOT NULL,
    line               REAL NOT NULL,
    projected          REAL NOT NULL,
    over_prob          REAL NOT NULL,
    confidence         REAL NOT NULL,
    tier               TEXT NOT NULL,
    family             TEXT NOT NULL,
    kickoff_utc        TEXT NOT NULL,
    kickoff_et         TEXT NOT NULL,
    game_label         TEXT NOT NULL,
    flags              TEXT NOT NULL,
    inclusion_reasons  TEXT NOT NULL,
    published_utc      TEXT NOT NULL,
    PRIMARY KEY (slate_date, game_id, market, pick)
);
CREATE INDEX IF NOT EXISTS idx_over_board_slate
    ON over_board_snapshots(slate_date, rank);

-- Team box rushing / net passing. CFBD /games/teams lags player passing;
-- store per (game, team) so rush and rec can settle the same night.
CREATE TABLE IF NOT EXISTS team_game_box (
    game_id            TEXT NOT NULL REFERENCES games(game_id),
    team_id            TEXT NOT NULL REFERENCES teams(team_id),
    rushing_yards      REAL,
    net_passing_yards  REAL,
    total_yards        REAL,
    points             INTEGER,
    source             TEXT NOT NULL,
    ingested_utc       TEXT NOT NULL,
    PRIMARY KEY (game_id, team_id)
);
CREATE INDEX IF NOT EXISTS idx_team_game_box_game ON team_game_box(game_id);
"""

MIGRATION_017 = """
-- CFBD startTimeTBD. The feed still sends a clock time (often midnight ET)
-- but that stamp is a placeholder. Freeze and as-of logic must not treat it
-- as the moment the game starts.
ALTER TABLE games ADD COLUMN kickoff_tbd INTEGER NOT NULL DEFAULT 0;
"""

MIGRATION_018 = """
-- Rows the sit-QB and blowout gates cannot check, or whose mark was inferred,
-- stay in the snapshot but are not playable.
ALTER TABLE over_board_snapshots ADD COLUMN publish_status TEXT NOT NULL DEFAULT 'playable';
ALTER TABLE over_board_snapshots ADD COLUMN hold_reason TEXT;
"""

MIGRATION_019 = """
-- Shadow mode (promotion.json status) is stored on each frozen OVER row.
-- 0 means the row was published while the output was non-actionable.
ALTER TABLE over_board_snapshots ADD COLUMN actionable INTEGER NOT NULL DEFAULT 0;
"""

MIGRATION_020 = """
-- Migration 018 added publish_status NOT NULL DEFAULT 'playable', so a row
-- whose hold_reason is inferred_mark stayed playable. This UPDATE rewrites
-- those stored rows to held. Count them before applying:
--   SELECT COUNT(*) FROM over_board_snapshots
--   WHERE hold_reason = 'inferred_mark' AND publish_status != 'held';
UPDATE over_board_snapshots
SET publish_status = 'held'
WHERE hold_reason = 'inferred_mark'
  AND publish_status != 'held';
"""


MIGRATIONS: tuple[tuple[int, str, str, Callable[[sqlite3.Connection], None] | None], ...] = (
    (1, "outlier_ingestion_core", MIGRATION_001, None),
    (2, "games_football_date", MIGRATION_002, _backfill_football_date),
    (3, "market_consensus_and_movement", MIGRATION_003, None),
    (4, "cfbd_team_history", MIGRATION_004, None),
    (5, "cfbd_fundamentals", MIGRATION_005, None),
    (6, "feature_rows", MIGRATION_006, None),
    (7, "game_venue_id_and_weather", MIGRATION_007, _backfill_game_venue_id),
    (8, "players_and_passing", MIGRATION_008, None),
    (9, "internal_team_ratings", MIGRATION_009, None),
    (10, "internal_elo_ratings", MIGRATION_010, None),
    (11, "canonical_game_identity", MIGRATION_011, _merge_outlier_identities),
    (12, "team_prop_market_identity", MIGRATION_012, None),
    (13, "play_by_play_data", MIGRATION_013, None),
    (14, "recruiting_and_transfer_portal", MIGRATION_014, None),
    (15, "team_polls", MIGRATION_015, None),
    (16, "over_board_snapshots_and_team_boxes", MIGRATION_016, None),
    (17, "games_kickoff_tbd", MIGRATION_017, None),
    (18, "over_board_hold_status", MIGRATION_018, None),
    (19, "over_board_shadow_actionable", MIGRATION_019, None),
    (20, "hold_inferred_mark_snapshots", MIGRATION_020, None),
)


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def applied_versions(conn: sqlite3.Connection) -> set[int]:
    conn.executescript(SCHEMA_MIGRATIONS_DDL)
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {int(row["version"]) for row in rows}


# Columns a migration promised but a version-number clash may have skipped.
# Version 17 was claimed by two branches; a store that recorded the other
# branch's 17 never ran ``games_kickoff_tbd`` and every schedule upsert then
# failed on the missing column. Versions alone cannot tell, so check columns.
REQUIRED_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("games", "kickoff_tbd", "INTEGER NOT NULL DEFAULT 0"),
)


def _heal_missing_columns(conn: sqlite3.Connection) -> list[str]:
    """Add any REQUIRED_COLUMNS the store lacks. Idempotent; returns what it added."""
    healed: list[str] = []
    for table, column, ddl in REQUIRED_COLUMNS:
        present = {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}
        if present and column not in present:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
            healed.append(f"{table}.{column}")
    if healed:
        conn.commit()
    return healed


def migrate(conn: sqlite3.Connection) -> list[int]:
    """Apply every pending migration in order. Returns the versions applied."""
    from cfb_analytics.utils import utc_now_iso

    done = applied_versions(conn)
    applied: list[int] = []
    for version, name, sql, hook in MIGRATIONS:
        if version in done:
            continue
        conn.executescript(sql)
        if hook is not None:
            hook(conn)
        conn.execute(
            "INSERT INTO schema_migrations (version, name, applied_utc) VALUES (?, ?, ?)",
            (version, name, utc_now_iso()),
        )
        conn.commit()
        applied.append(version)
    _heal_missing_columns(conn)
    return applied


@contextmanager
def open_db(
    path: Path | None = None, *, migrate_on_open: bool = True
) -> Iterator[sqlite3.Connection]:
    """Open the store, applying pending migrations by default."""
    target = path or paths.database_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = _connect(target)
    try:
        if migrate_on_open:
            migrate(conn)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        try:
            # WAL mode (see _connect) keeps recent commits in a `-wal`
            # sidecar file until something checkpoints them back into the
            # main file. SQLite is documented to auto-checkpoint on the last
            # connection close, but a caller that copies this file directly
            # (a backup, or the daily-ingest workflow publishing the store to
            # its `data` branch) must not depend on that happening at exactly
            # the right moment on every OS/filesystem -- an explicit,
            # unconditional TRUNCATE checkpoint here is the only guarantee
            # that "the main file on disk" and "the database as of the last
            # commit" are the same thing the instant this function returns.
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            conn.close()
