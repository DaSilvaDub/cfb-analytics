"""The scheduled daily job.

Designed for an unattended cloud runner, which drives three rules:

1. **Degrade, don't abort.** A source without a credential, or one that has
   expired, is reported and skipped. One dead *optional* source must not cost
   the run the data the other sources would have produced. A failed lines,
   scores, team-box, Elo, advanced-stats, rankings, OVER-board, or slate-report
   stage, including HTTP 429, fails the run even when another leg succeeded.
2. **Say what did not happen.** A silent partial run is worse than a failed
   one, so every skip is named in the summary with the reason and the fix.
3. **Only ingest slates inside the operating window.** Measured 2026-09-01:
   within ~5 days of kickoff every game carries 11-12 moneyline books; at 11
   days out the median game carries one and 36 of 42 fall below the consensus
   floor. Fetching further out spends API calls on markets that cannot be
   devigged anyway.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal

from cfb_analytics import config, paths
from cfb_analytics.errors import CfbAnalyticsError
from cfb_analytics.utils import FOOTBALL_TZ, football_date, utc_now_iso

if TYPE_CHECKING:
    from cfb_analytics.models.team_props import GameTotalsProjection
    from cfb_analytics.scoring import CandidateScore


@dataclass
class SourceOutcome:
    name: str
    status: str  # "ok" | "skipped" | "failed"
    detail: str = ""
    rows: int = 0

    @property
    def symbol(self) -> str:
        return {"ok": "OK", "skipped": "SKIP", "failed": "FAIL"}.get(self.status, "?")


@dataclass
class ResearchGameTotal:
    """Uncalibrated model output, without an executable recommendation."""

    projection: GameTotalsProjection
    as_of_utc: str
    status: Literal["uncalibrated_shadow"] = field(default="uncalibrated_shadow", init=False)
    actionable: Literal[False] = field(default=False, init=False)


# Recorded outcome names. "cfbd" is the lines/odds leg. A failure here fails
# the run even when another leg succeeded.
MANDATORY_CFBD_SOURCES = frozenset(
    {"cfbd", "game_scores", "team_boxes", "elo", "advanced", "team_advanced"}
)
# These publishes fail the run even when an ingest leg succeeded.
REQUIRED_PUBLISH_STAGES = frozenset({"rankings", "over_board", "slate_report"})
# Daniel: unresolved poll names above this count fail the rankings stage.
# 0 fails the job on any unresolved name, which is what the 51-52 name
# mornings need. Raise it only if one stray alias should stay green.
RANKINGS_UNRESOLVED_NAMES_FAIL_ABOVE = 0


@dataclass
class DailyReport:
    started_utc: str
    slates: list[str] = field(default_factory=list)
    outcomes: list[SourceOutcome] = field(default_factory=list)
    market_rows: int = 0
    movement_rows: int = 0
    games: int = 0
    weather_rows: int = 0
    candidates_scored: int = 0
    candidate_scores: list[CandidateScore] = field(default_factory=list)
    research_game_totals: dict[str, ResearchGameTotal] = field(default_factory=dict)
    bootstrapped: bool = False

    def mandatory_failures(self) -> list[SourceOutcome]:
        """Required stages that failed. Skips are not failures."""
        required = MANDATORY_CFBD_SOURCES | REQUIRED_PUBLISH_STAGES
        return [
            outcome
            for outcome in self.outcomes
            if outcome.status == "failed" and outcome.name in required
        ]

    def skipped_required(self) -> list[SourceOutcome]:
        """Required stages that did not run."""
        required = MANDATORY_CFBD_SOURCES | REQUIRED_PUBLISH_STAGES
        return [
            outcome
            for outcome in self.outcomes
            if outcome.status == "skipped" and outcome.name in required
        ]

    @property
    def ok(self) -> bool:
        """False when a required stage failed, or when nothing succeeded.

        A *skipped* source is an expected state -- a credential that was never
        configured -- so an all-skipped run is green. Turning a known-missing
        key into a red build every morning trains people to ignore the light,
        which costs more than it catches.

        Lines, game scores, team boxes, Elo, advanced stats, rankings, the OVER
        board, and the slate report are red even when another leg succeeded.
        """
        if self.mandatory_failures():
            return False
        if self.skipped_required() and any(o.status == "ok" for o in self.outcomes):
            return False
        statuses = {outcome.status for outcome in self.outcomes}
        return "ok" in statuses or "failed" not in statuses

    def as_text(self) -> str:
        lines = [
            f"cfb-analytics daily run  {self.started_utc}",
            f"  slates in window : {', '.join(self.slates) if self.slates else '(none)'}",
            f"  games            : {self.games}",
            "",
            "  sources:",
        ]
        for outcome in self.outcomes:
            lines.append(f"    {outcome.symbol:<5} {outcome.name:<10} {outcome.detail}")
        lines += [
            "",
            f"  consensus rows   : {self.market_rows}",
            f"  movement rows    : {self.movement_rows}",
            f"  weather rows     : {self.weather_rows}",
            f"  candidates scored: {self.candidates_scored}",
            f"  research totals  : {len(self.research_game_totals)} "
            "(uncalibrated_shadow; actionable=false)",
        ]
        for game_id, research in sorted(self.research_game_totals.items()):
            projection = research.projection
            lines.append(
                f"    {game_id}: total={projection.projected_game_total:.2f}, "
                f"home={projection.home_projected_points:.2f}, "
                f"away={projection.away_projected_points:.2f} "
                f"(uncalibrated_shadow; actionable=false; as_of={research.as_of_utc})"
            )
        if config.is_shadow_mode():
            lines.append(f"\n  {config.SHADOW_STAMP}")
            lines.append(f"  {config.NON_ACTIONABLE_LABEL}")
        return "\n".join(lines)


def daily_exit_code(report: DailyReport) -> int:
    """Exit status for ``cfb-analytics daily``.

    Each failed required stage is also printed as a GitHub Actions
    ``::error::`` annotation. The annotation is what makes the failure visible
    in the job log; the non-zero status is what fails the step, so the publish
    step (gated on that step succeeding) does not force-push a partial store.
    """
    for outcome in report.mandatory_failures():
        detail = " ".join(outcome.detail.split())
        print(f"::error::mandatory CFBD source {outcome.name} failed: {detail}")
    if not report.ok:
        for outcome in report.skipped_required():
            detail = " ".join(outcome.detail.split())
            print(f"::error::required stage {outcome.name} skipped: {detail}")
    return 0 if report.ok else 1


def slates_in_window(conn: sqlite3.Connection, *, now: datetime | None = None) -> list[str]:
    """Stored slate dates from today up to the operating-window horizon."""
    horizon_days = int(config.settings()["market"].get("max_days_to_kickoff_for_report", 5))
    moment = now or datetime.now(FOOTBALL_TZ)
    today = football_date(moment.astimezone(FOOTBALL_TZ).isoformat())
    latest = (moment + timedelta(days=horizon_days)).astimezone(FOOTBALL_TZ).date().isoformat()
    rows = conn.execute(
        """SELECT DISTINCT football_date FROM games
           WHERE football_date >= ? AND football_date <= ?
           ORDER BY football_date""",
        (today, latest),
    ).fetchall()
    return [str(row["football_date"]) for row in rows]


def slates_missing_consensus(
    conn: sqlite3.Connection, *, now: datetime | None = None
) -> list[str]:
    """Completed slates with stored pre-kickoff odds and no consensus row.

    The morning build only covers today through the operating window, so a
    slate whose run died after lines landed never gets a moneyline grade.
    ``cfbd_historical`` belongs to ``backfill-lines``, which may use a lower
    book floor than this live build.
    """
    from cfb_analytics.ingest.cfbd_lines_historical import SOURCE as historical_source

    moment = now or datetime.now(FOOTBALL_TZ)
    today = football_date(moment.astimezone(FOOTBALL_TZ).isoformat())
    rows = conn.execute(
        """SELECT DISTINCT g.football_date
           FROM games g
           WHERE g.completed = 1
             AND g.football_date IS NOT NULL
             AND g.football_date < ?
             AND EXISTS (
                 SELECT 1 FROM odds_snapshots o
                 WHERE o.game_id = g.game_id
                   AND o.captured_utc < g.kickoff_utc
                   AND o.source != ?
             )
             AND NOT EXISTS (
                 SELECT 1 FROM market_consensus c
                 JOIN games s ON s.game_id = c.game_id
                 WHERE s.football_date = g.football_date
             )
           ORDER BY g.football_date""",
        (today, historical_source),
    ).fetchall()
    return [str(row["football_date"]) for row in rows]


def games_for_season(conn: sqlite3.Connection, season: int) -> int:
    return int(
        conn.execute("SELECT COUNT(*) AS n FROM games WHERE season = ?", (season,)).fetchone()["n"]
    )


def _bootstrap_if_empty(conn: sqlite3.Connection, report: DailyReport, season: int) -> None:
    """Populate this season's schedule when the store comes up empty.

    A fresh cloud runner restores from the ``data`` branch; on the very first
    run that branch does not exist, so the store has no games and CFBD lines
    have nothing to attach to. Rather than depending on someone remembering to
    seed it by hand, the job notices and fixes itself.

    Deliberately **this season only**. The 2014-2025 historical load is for the
    model and the backtest, not for pricing tonight's slate; running twelve
    seasons of fetches inside a daily cron would spend minutes and a lot of API
    calls every morning for data that never changes. Trigger that separately
    with `backfill-cfbd`.
    """
    if games_for_season(conn, season) > 0:
        return

    if not config.has_cfbd_key():
        report.outcomes.append(
            SourceOutcome(
                "bootstrap",
                "skipped",
                f"store has no {season} games and no {config.CFBD_ENV_VAR} to fetch them",
            )
        )
        return
    try:
        from cfb_analytics.ingest.cfbd_ingest import backfill_years
        from cfb_analytics.sources.cfbd import CFBDClient

        summary = backfill_years(conn, CFBDClient(), start_year=season, end_year=season)
        report.bootstrapped = True
        report.outcomes.append(
            SourceOutcome(
                "bootstrap",
                "ok",
                f"store was empty for {season}; loaded {summary.games} games, "
                f"{summary.teams} teams, {summary.venues} venues",
                rows=summary.games,
            )
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("bootstrap", "failed", str(exc)[:200]))


def _run_cfbd_lines(conn: sqlite3.Connection, report: DailyReport, season: int) -> None:
    if not config.has_cfbd_key():
        report.outcomes.append(
            SourceOutcome(
                "cfbd", "skipped", f"no {config.CFBD_ENV_VAR} configured. {config.CFBD_HOW}"
            )
        )
        return
    try:
        from cfb_analytics.ingest.cfbd_lines import ingest_lines
        from cfb_analytics.sources.cfbd import CFBDClient

        summary = ingest_lines(conn, CFBDClient(), season)
        report.movement_rows += summary.movement_rows
        report.outcomes.append(
            SourceOutcome(
                "cfbd",
                "ok",
                f"{summary.odds_rows} odds rows, {summary.movement_rows} movement rows, "
                f"{summary.games_matched} stored games priced "
                f"(feed carries {summary.games_seen} season-wide)",
                rows=summary.odds_rows,
            )
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("cfbd", "failed", str(exc)[:200]))


def _run_cfbd_rankings(
    conn: sqlite3.Connection,
    report: DailyReport,
    season: int,
    *,
    now: datetime | None = None,
) -> None:
    """Pull the current week's AP poll. Skip cleanly without a CFBD key."""
    if not config.has_cfbd_key():
        report.outcomes.append(
            SourceOutcome("rankings", "skipped", f"no {config.CFBD_ENV_VAR} configured")
        )
        return
    moment = now or datetime.now(FOOTBALL_TZ)
    today = football_date(moment.astimezone(FOOTBALL_TZ).isoformat())
    week_row = conn.execute(
        """SELECT MAX(week) AS week FROM games
           WHERE season = ? AND season_type = 'regular' AND football_date <= ?""",
        (season, today),
    ).fetchone()
    week = int(week_row["week"]) if week_row is not None and week_row["week"] is not None else None
    try:
        from cfb_analytics.ingest.cfbd_rankings import ingest_rankings
        from cfb_analytics.sources.cfbd import CFBDClient

        summary = ingest_rankings(conn, CFBDClient(), season, week=week)
        names = tuple(summary.unresolved_names)
        detail = (
            f"{summary.rows} poll ranks, {summary.weeks} week(s), "
            f"{summary.unresolved} unresolved names"
        )
        if names:
            detail += ": " + ", ".join(names)
        status = (
            "failed" if summary.unresolved > RANKINGS_UNRESOLVED_NAMES_FAIL_ABOVE else "ok"
        )
        report.outcomes.append(
            SourceOutcome("rankings", status, detail, rows=summary.rows)
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("rankings", "failed", str(exc)[:200]))


def _run_cfbd_elo(
    conn: sqlite3.Connection,
    report: DailyReport,
    season: int,
    *,
    now: datetime | None = None,
) -> None:
    """Weekly CFBD Elo for the current season so conference top-two is not AP-only."""
    if not config.has_cfbd_key():
        report.outcomes.append(
            SourceOutcome("elo", "skipped", f"no {config.CFBD_ENV_VAR} configured")
        )
        return
    try:
        from cfb_analytics.ingest.cfbd_fundamentals import backfill_elo
        from cfb_analytics.sources.cfbd import CFBDClient

        summary = backfill_elo(
            conn, CFBDClient(), start_year=season, end_year=season, now=now
        )
        report.outcomes.append(SourceOutcome("elo", "ok", summary.as_text(), rows=summary.ratings))
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("elo", "failed", str(exc)[:200]))


def _schedule_weeks_to_refresh(games: list[dict[str, Any]], today: str) -> set[int]:
    """Current Eastern week and the next stored week.

    Games whose football_date is still ahead of ``today`` are not current.
    When nothing has started, the earliest stored week is current.
    """
    dated = [
        game
        for game in games
        if game.get("week") is not None and game.get("football_date")
    ]
    weeks = sorted({int(game["week"]) for game in dated})
    started = [int(game["week"]) for game in dated if str(game["football_date"]) <= today]
    if started:
        current = max(started)
    elif weeks:
        current = weeks[0]
    else:
        return set()
    later = [week for week in weeks if week > current]
    selected = {current}
    if later:
        selected.add(later[0])
    return selected


def _run_refresh_scores(
    conn: sqlite3.Connection,
    report: DailyReport,
    season: int,
    *,
    now: datetime | None = None,
) -> None:
    """Refresh final scores, and kickoffs for the current and next week.

    The schedule used to be written once. Later CFBD kickoff changes, including
    a startTimeTBD placeholder replaced by a real clock time, never landed.
    """
    if not config.has_cfbd_key():
        return
    try:
        from cfb_analytics.ingest import store
        from cfb_analytics.sources.cfbd import CFBDClient, parse_game

        client = CFBDClient()
        raw_games = client.fetch_games(season, refresh=True)
        moment = now or datetime.now(FOOTBALL_TZ)
        today = football_date(moment.astimezone(FOOTBALL_TZ).isoformat())
        parsed_games = [parse_game(raw) for raw in raw_games]
        completed_count = 0
        for raw, parsed in zip(raw_games, parsed_games, strict=True):
            if raw.get("completed"):
                store.upsert_cfbd_game(conn, parsed)
                completed_count += 1
        weeks = _schedule_weeks_to_refresh(parsed_games, today)
        refreshed = 0
        for parsed in parsed_games:
            if parsed.get("week") in weeks:
                store.upsert_cfbd_game(conn, parsed)
                refreshed += 1
        if completed_count > 0:
            report.outcomes.append(
                SourceOutcome(
                    "game_scores",
                    "ok",
                    f"updated {completed_count} completed games for {season}",
                    rows=completed_count,
                )
            )
        report.outcomes.append(
            SourceOutcome(
                "schedule",
                "ok",
                f"refreshed {refreshed} games in weeks {sorted(weeks)}",
                rows=refreshed,
            )
        )
    except CfbAnalyticsError as exc:
        detail = str(exc)[:200]
        report.outcomes.append(SourceOutcome("game_scores", "failed", detail))
        report.outcomes.append(SourceOutcome("schedule", "failed", detail))


def _run_outlier(
    conn: sqlite3.Connection,
    report: DailyReport,
    slates: list[str],
    *,
    with_props: bool = False,
) -> None:
    """Outlier is best-effort in a scheduled context.

    Its access token lives 24 hours and is refreshed by an interactive
    Playwright + email-OTP login, so an unattended runner will find it expired
    on the second day. The leg stays because a locally-run daily job (or a
    freshly uploaded session) still benefits, but a 403 here is expected
    rather than alarming and must not fail the run.
    """
    from cfb_analytics.errors import AuthRequiredError

    try:
        from cfb_analytics.ingest.outlier_ingest import ingest_slate
        from cfb_analytics.sources.outlier import OutlierClient

        client = OutlierClient()
        total = 0
        prop_total = 0
        for slate in slates:
            summary = ingest_slate(conn, client, slate, with_props=with_props)
            total += summary.odds_rows
            prop_total += summary.team_prop_rows
        report.outcomes.append(
            SourceOutcome(
                "outlier",
                "ok",
                f"{total} odds rows and {prop_total} team-prop rows across {len(slates)} slate(s)",
                rows=total + prop_total,
            )
        )
    except AuthRequiredError:
        report.outcomes.append(
            SourceOutcome(
                "outlier",
                "skipped",
                "session expired (access token lives 24h). Refresh it locally in the "
                "outlier project; unattended refresh needs email OTP.",
            )
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("outlier", "failed", str(exc)[:200]))


def _run_outlier_feeds(
    conn: sqlite3.Connection,
    report: DailyReport,
    slates: list[str],
    *,
    client: Any = None,
) -> None:
    """Record Popular, EV+, Arbitrage, insights and matchup beside each slate report.

    Shadow only: the file is written under ``data/reports/<slate>/`` and nothing reads it
    back into a model, the OVER board or the gate. The stage is not a required publish stage,
    so a feed outage, an expired session or a resolution gap can never fail the run.
    """
    from cfb_analytics.errors import AuthRequiredError

    try:
        from cfb_analytics.ingest import outlier_feeds
        from cfb_analytics.sources.outlier import OutlierClient

        feed_client = client if client is not None else OutlierClient()
        events = feed_client.fetch_schedule()
        per_slate = {
            slate: outlier_feeds.resolve_slate_game_ids(conn, events, slate) for slate in slates
        }
        event_ids = sorted(
            {event_id for resolved, _ in per_slate.values() for event_id in resolved}
        )
        capture = outlier_feeds.fetch_outlier_feeds(feed_client, event_ids)
        for slate, (resolved, unresolved) in per_slate.items():
            shadow = outlier_feeds.build_slate_shadow(
                capture, resolved, slate_date=slate, unresolved_events=unresolved
            )
            out_dir = paths.report_dir(slate)
            out_dir.mkdir(parents=True, exist_ok=True)
            text = json.dumps(shadow, indent=2) + "\n"
            (out_dir / f"{slate}-outlier-feeds.json").write_text(text, encoding="utf-8")
            outlier_feeds.write_history_snapshot(out_dir, shadow, text)
        feeds = " ".join(f"{r.feed}={r.status}" for r in capture.receipts)
        report.outcomes.append(
            SourceOutcome(
                "outlier_feeds",
                "ok",
                f"{len(event_ids)} game(s) across {len(slates)} slate(s), shadow only: {feeds}",
                rows=len(event_ids),
            )
        )
    except AuthRequiredError:
        report.outcomes.append(
            SourceOutcome("outlier_feeds", "skipped", "Outlier session expired or missing")
        )
    except (CfbAnalyticsError, sqlite3.Error, OSError) as exc:
        report.outcomes.append(SourceOutcome("outlier_feeds", "failed", str(exc)[:200]))


def run_outlier_feeds_only(
    conn: sqlite3.Connection,
    *,
    now: datetime | None = None,
    client: Any = None,
) -> DailyReport:
    """Run just the ``outlier_feeds`` stage for the stored slates in the operating window.

    This is what a local scheduled task runs. CI never has a fresh Outlier session (the
    token lives 24h and refreshing it needs an email code), so shadow history only accrues
    from a local run. It reads the games already stored by ``daily`` and never ingests.
    """
    moment = now or datetime.now(FOOTBALL_TZ)
    report = DailyReport(started_utc=utc_now_iso())
    slates = slates_in_window(conn, now=moment)
    report.slates = slates
    if not slates:
        report.outcomes.append(
            SourceOutcome(
                "outlier_feeds", "skipped", "no stored slates inside the operating window"
            )
        )
        return report
    _run_outlier_feeds(conn, report, slates, client=client)
    return report


def _run_weather(conn: sqlite3.Connection, report: DailyReport, slates: list[str]) -> None:
    """Open-Meteo needs no credential, so this leg always runs."""
    try:
        from cfb_analytics.ingest.weather_ingest import ingest_weather

        summary = ingest_weather(conn, slates)
        detail = f"{summary.written} observations, {summary.indoor} indoor"
        gaps = summary.no_venue + summary.no_coordinates + summary.outside_window
        if gaps:
            detail += (
                f" ({summary.no_venue} no venue, {summary.no_coordinates} no lat/lon, "
                f"{summary.outside_window} outside the forecast window)"
            )
        report.weather_rows = summary.written
        report.outcomes.append(SourceOutcome("weather", "ok", detail, rows=summary.written))
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("weather", "failed", str(exc)[:200]))


def _run_player_passing(conn: sqlite3.Connection, report: DailyReport, season: int) -> None:
    """Ingest completed-but-uncaptured weeks of per-game passing stats.

    Cheap and incremental: most days this finds zero or one new completed
    week (one CFBD call each), never the whole season. This is what gives the
    presumptive-starter/QB-usage signal something fresh to measure without a
    30k-row roster re-upsert running daily for no benefit -- roster refreshes
    stay a deliberate, separate `backfill-roster` action.
    """
    if not config.has_cfbd_key():
        report.outcomes.append(
            SourceOutcome(
                "player_passing",
                "skipped",
                f"no {config.CFBD_ENV_VAR} configured. {config.CFBD_HOW}",
            )
        )
        return
    try:
        from cfb_analytics.ingest.cfbd_players import ingest_game_passing, weeks_missing_passing
        from cfb_analytics.sources.cfbd import CFBDClient

        missing = weeks_missing_passing(conn, season)
        if not missing:
            report.outcomes.append(
                SourceOutcome("player_passing", "ok", "already current for every completed week")
            )
            return

        client = CFBDClient()
        total_rows = 0
        for week in missing:
            summary = ingest_game_passing(conn, client, season, week)
            total_rows += summary.rows_written
        report.outcomes.append(
            SourceOutcome(
                "player_passing",
                "ok",
                f"{total_rows} passing rows across {len(missing)} newly-completed week(s)",
                rows=total_rows,
            )
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("player_passing", "failed", str(exc)[:200]))


def _run_team_boxes(conn: sqlite3.Connection, report: DailyReport, season: int) -> None:
    """Store rushing / net-passing boxes for completed games (same-night settle)."""
    if not config.has_cfbd_key():
        report.outcomes.append(
            SourceOutcome(
                "team_boxes",
                "skipped",
                f"no {config.CFBD_ENV_VAR} configured. {config.CFBD_HOW}",
            )
        )
        return
    try:
        from cfb_analytics.ingest.cfbd_boxes import ingest_completed_boxes
        from cfb_analytics.sources.cfbd import CFBDClient

        summary = ingest_completed_boxes(conn, CFBDClient(), season)
        report.outcomes.append(
            SourceOutcome("team_boxes", "ok", summary.as_text(), rows=summary.rows)
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("team_boxes", "failed", str(exc)[:200]))


def _run_internal_ratings(conn: sqlite3.Connection, report: DailyReport, season: int) -> None:
    """Fit and persist the internal ridge team-strength ratings as of right now.

    Unlike the other legs, this one has no external credential to check -- it
    reads only games already in the store -- so its only non-"ok" outcomes are
    genuinely insufficient history (normal in the first few weeks of a season,
    reported as "ok" since there is nothing broken about it) or an outright
    fit failure.
    """
    try:
        from cfb_analytics.features.team_ratings import fit_ratings_as_of
        from cfb_analytics.ingest.store import upsert_internal_team_ratings

        as_of_utc = utc_now_iso()
        ratings = fit_ratings_as_of(conn, season, as_of_utc)
        if ratings.status != "active":
            report.outcomes.append(
                SourceOutcome(
                    "internal_ratings",
                    "ok",
                    f"{ratings.status} ({ratings.n_games} games so far this season)",
                )
            )
            return
        written = upsert_internal_team_ratings(conn, ratings, season=season, as_of_utc=as_of_utc)
        report.outcomes.append(
            SourceOutcome(
                "internal_ratings",
                "ok",
                f"fit {ratings.n_games} games, wrote {written} team ratings",
                rows=written,
            )
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("internal_ratings", "failed", str(exc)[:200]))


def _run_internal_elo(conn: sqlite3.Connection, report: DailyReport, season: int) -> None:
    """Fit and persist the internal Elo ratings as of right now.

    Same degradation shape as ``_run_internal_ratings``: no external
    credential to check, so its only non-"ok" outcomes are genuinely
    insufficient history or an outright fit failure.
    """
    try:
        from cfb_analytics.features.elo_internal import fit_internal_elo_as_of
        from cfb_analytics.ingest.store import upsert_internal_elo_ratings

        as_of_utc = utc_now_iso()
        ratings = fit_internal_elo_as_of(conn, season, as_of_utc)
        if ratings.status != "active":
            report.outcomes.append(
                SourceOutcome(
                    "internal_elo",
                    "ok",
                    f"{ratings.status} ({ratings.n_games} games so far this season)",
                )
            )
            return
        written = upsert_internal_elo_ratings(conn, ratings, season=season, as_of_utc=as_of_utc)
        report.outcomes.append(
            SourceOutcome(
                "internal_elo",
                "ok",
                f"fit {ratings.n_games} games, wrote {written} team ratings",
                rows=written,
            )
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("internal_elo", "failed", str(exc)[:200]))


def _run_candidate_scoring(
    conn: sqlite3.Connection,
    report: DailyReport,
    slates: list[str],
    season: int,
    now: datetime,
    *,
    with_weather: bool,
) -> None:
    """Score Model 3 team props and devigged consensus fair odds across daily slates."""
    try:
        from cfb_analytics.scoring import score_daily_slates
        from cfb_analytics.utils import to_utc_iso

        as_of_utc = to_utc_iso(now) or utc_now_iso()
        scored = score_daily_slates(
            conn, slates, season=season, as_of_utc=as_of_utc, with_weather=with_weather
        )
        report.candidate_scores = scored
        report.candidates_scored = len(scored)
        report.outcomes.append(
            SourceOutcome(
                "scoring",
                "ok",
                f"{len(scored)} team prop candidates evaluated across {len(slates)} slate(s)",
                rows=len(scored),
            )
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("scoring", "failed", str(exc)[:200]))


def _freeze_over_boards(
    conn: sqlite3.Connection,
    report: DailyReport,
    slates: list[str],
    now: datetime,
) -> None:
    """Publish the OVER board for each slate in the window.

    Selection is ``build_over_confidence_board`` unchanged. This only stores
    the rows. A later run before kickoff replaces that snapshot. A publish
    stamped at or after kickoff is rejected and named on the outcome, and
    does not delete the last pre-kickoff rows.
    """
    try:
        from cfb_analytics.features.over_confidence import (
            build_over_confidence_board,
            format_hold_breakdown,
            hold_breakdown,
            persist_over_board,
        )
        from cfb_analytics.utils import to_utc_iso

        published = to_utc_iso(now) or utc_now_iso()
        written = 0
        details: list[str] = []
        for slate in slates:
            rows = build_over_confidence_board(conn, slate)
            rejected: list[str] = []
            inserted = persist_over_board(
                conn, slate, rows, as_of_utc=published, rejected=rejected
            )
            written += inserted
            detail = f"{slate} new_rows={inserted} {format_hold_breakdown(hold_breakdown(rows))}"
            if rejected:
                detail += " post-kickoff rejected=" + ",".join(rejected)
            details.append(detail)
        report.outcomes.append(
            SourceOutcome("over_board", "ok", "; ".join(details), rows=written)
        )
    except (CfbAnalyticsError, sqlite3.Error) as exc:
        report.outcomes.append(SourceOutcome("over_board", "failed", str(exc)[:200]))


def _run_slate_reports(conn: sqlite3.Connection, report: DailyReport, slates: list[str]) -> None:
    """Write the combined slate report for every slate in the window.

    One file per slate under ``data/reports/<date>/`` so moneylines, spreads,
    game totals and yardage OVERs are always published together; reading only
    the OVER board made the game lines look like they had left the pipeline.
    """
    try:
        from cfb_analytics.reporting.slate import (
            build_slate_report,
            render_slate_report,
            slate_report_json,
        )

        written: list[str] = []
        for slate in slates:
            slate_report = build_slate_report(conn, slate)
            out_dir = paths.report_dir(slate)
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{slate}-slate.txt").write_text(
                render_slate_report(slate_report) + "\n", encoding="utf-8"
            )
            (out_dir / f"{slate}-slate.json").write_text(
                json.dumps(slate_report_json(slate_report), indent=2) + "\n", encoding="utf-8"
            )
            counts = slate_report.counts()
            written.append(
                f"{slate} ml={counts['ML']} spread={counts['SPREAD']} "
                f"total={counts['TOTAL']} yards={counts['YARDAGE']}"
            )
        report.outcomes.append(
            SourceOutcome("slate_report", "ok", "; ".join(written), rows=len(written))
        )
    except (CfbAnalyticsError, sqlite3.Error, OSError) as exc:
        report.outcomes.append(SourceOutcome("slate_report", "failed", str(exc)[:200]))


def _run_research_game_totals(
    conn: sqlite3.Connection,
    report: DailyReport,
    slates: list[str],
    season: int,
    now: datetime,
    *,
    with_weather: bool,
) -> None:
    """Expose game-total projections as explicitly non-actionable research."""
    try:
        from cfb_analytics.features.weather import project_slate_game_totals
        from cfb_analytics.utils import to_utc_iso

        as_of_utc = to_utc_iso(now) or utc_now_iso()
        totals: dict[str, ResearchGameTotal] = {}
        for slate in slates:
            projections = project_slate_game_totals(
                conn, slate, season=season, as_of_utc=as_of_utc, with_weather=with_weather
            )
            totals.update(
                (game_id, ResearchGameTotal(projection, as_of_utc))
                for game_id, projection in projections.items()
            )
        report.research_game_totals = totals
        report.outcomes.append(
            SourceOutcome(
                "game_totals",
                "ok",
                f"{len(totals)} research projections (uncalibrated_shadow; actionable=false)",
                rows=len(totals),
            )
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("game_totals", "failed", str(exc)[:200]))


def _run_cfbd_advanced(
    conn: sqlite3.Connection,
    report: DailyReport,
    season: int,
    *,
    now: datetime | None = None,
) -> None:
    """Weekly CFBD advanced stats for the current season.

    Same shape as the Elo leg: one current-season backfill, skipped without a
    CFBD key. The zero-row guard below still fails the job when this season
    has no ``team_season_advanced`` rows after the fetch.
    """
    if not config.has_cfbd_key():
        report.outcomes.append(
            SourceOutcome("advanced", "skipped", f"no {config.CFBD_ENV_VAR} configured")
        )
        return
    try:
        from cfb_analytics.ingest.cfbd_fundamentals import backfill_advanced
        from cfb_analytics.sources.cfbd import CFBDClient

        summary = backfill_advanced(
            conn, CFBDClient(), start_year=season, end_year=season, now=now
        )
        report.outcomes.append(
            SourceOutcome("advanced", "ok", summary.as_text(), rows=summary.advanced)
        )
    except CfbAnalyticsError as exc:
        report.outcomes.append(SourceOutcome("advanced", "failed", str(exc)[:200]))


def _run_team_advanced_guard(
    conn: sqlite3.Connection, report: DailyReport, season: int
) -> None:
    """Fail the job when this season has no EPA / success-rate snapshot.

    2026 had zero ``team_season_advanced`` rows while the nightly job stayed
    green, so team-prop inputs stayed on the league-average baseline.
    """
    count = int(
        conn.execute(
            "SELECT COUNT(*) AS n FROM team_season_advanced WHERE season = ?",
            (season,),
        ).fetchone()["n"]
    )
    if count == 0:
        report.outcomes.append(
            SourceOutcome(
                "team_advanced",
                "failed",
                f"season {season} has 0 team_season_advanced rows",
            )
        )
        return
    report.outcomes.append(
        SourceOutcome(
            "team_advanced",
            "ok",
            f"{count} team_season_advanced rows for {season}",
            rows=count,
        )
    )


def run_daily(
    conn: sqlite3.Connection,
    *,
    season: int | None = None,
    with_outlier: bool = True,
    with_weather: bool = True,
    with_player_passing: bool = True,
    with_internal_ratings: bool = True,
    with_internal_elo: bool = True,
    with_props: bool = False,
    with_scoring: bool = False,
    bootstrap: bool = True,
    now: datetime | None = None,
) -> DailyReport:
    report = DailyReport(started_utc=utc_now_iso())
    moment = now or datetime.now(FOOTBALL_TZ)
    year = season or moment.year

    if bootstrap:
        # Must precede the lines ingest: lines attach to stored games, so
        # an empty store would silently price nothing.
        _bootstrap_if_empty(conn, report, year)

    _run_cfbd_lines(conn, report, year)
    _run_cfbd_rankings(conn, report, year, now=moment)
    _run_cfbd_elo(conn, report, year, now=moment)
    _run_refresh_scores(conn, report, year, now=moment)

    slates = slates_in_window(conn, now=moment)
    if with_outlier and slates:
        _run_outlier(conn, report, slates, with_props=with_props)
        _run_outlier_feeds(conn, report, slates)
    elif with_outlier:
        report.outcomes.append(
            SourceOutcome("outlier", "skipped", "no stored slates inside the operating window")
        )

    if with_player_passing:
        _run_player_passing(conn, report, year)

    _run_team_boxes(conn, report, year)
    _run_cfbd_advanced(conn, report, year, now=moment)
    _run_team_advanced_guard(conn, report, year)

    if with_internal_ratings:
        _run_internal_ratings(conn, report, year)

    if with_internal_elo:
        _run_internal_elo(conn, report, year)

    report.slates = slates_in_window(conn, now=moment)
    if report.slates and with_weather:
        _run_weather(conn, report, report.slates)

    # Consensus only. Weather, the OVER board, and the slate report stay on the window.
    market_slates = [*report.slates, *slates_missing_consensus(conn, now=moment)]
    if market_slates:
        from cfb_analytics.features.build_market import build_market_for_slate

        for slate in market_slates:
            summary = build_market_for_slate(conn, slate)
            report.market_rows += summary.consensus_rows
            report.movement_rows += summary.movement_rows
            report.games += summary.games

    if report.slates:
        _freeze_over_boards(conn, report, report.slates, moment)
        _run_slate_reports(conn, report, report.slates)

        if with_scoring:
            # Live ingestion timestamps arrive after the run starts. Include
            # those captures while retaining explicit historical cutoffs.
            scoring_moment = now if now is not None else datetime.now(FOOTBALL_TZ)
            _run_candidate_scoring(
                conn, report, report.slates, year, scoring_moment, with_weather=with_weather
            )
            _run_research_game_totals(
                conn, report, report.slates, year, scoring_moment, with_weather=with_weather
            )

    return report
