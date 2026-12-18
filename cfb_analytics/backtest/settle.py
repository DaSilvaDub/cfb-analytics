"""Post-game settlement and calibration metrics for market consensus and models.

Evaluates pre-kickoff vig-free market consensus and research model predictions
against actual final game scores. Computes favorite win rates, upset logs,
Over/Under splits, and formal calibration metrics: Brier score, Expected
Calibration Error (ECE), and Log-loss.
"""

from __future__ import annotations

import math
import sqlite3
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Any

from cfb_analytics import config
from cfb_analytics.features.current_market import primary_lines
from cfb_analytics.utils import FOOTBALL_TZ, american_to_decimal, football_date, utc_now_iso


@dataclass(frozen=True)
class MLUpset:
    favorite: str
    underdog: str
    fav_prob: float
    fav_price: int
    fav_score: int
    dog_score: int


@dataclass(frozen=True)
class CalibrationBucket:
    tier: str
    total: int
    correct: int
    win_pct: float
    mean_confidence: float


@dataclass(frozen=True)
class LineMoveSummary:
    spread_moves_tracked: int
    spread_avg_move_pts: float
    totals_moves_tracked: int
    totals_avg_move_pts: float
    rlm_signals_count: int


@dataclass
class SlateSettlement:
    slate_date: str
    evaluated_at_utc: str
    games_completed: int
    ml_games: int
    ml_fav_correct: int
    ml_fav_total: int
    ml_fav_win_pct: float
    ml_pushes: int
    brier_score: float | None
    ece: float | None
    log_loss: float | None
    buckets: list[CalibrationBucket] = field(default_factory=list)
    upsets: list[MLUpset] = field(default_factory=list)
    totals_overs: int = 0
    totals_unders: int = 0
    totals_pushes: int = 0
    team_props_fav_hits: int = 0
    team_props_evaluated: int = 0
    team_props_pushes: int = 0
    team_props_units: float = 0.0
    clv_summary: LineMoveSummary | None = None

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["is_actionable"] = False
        data["mode"] = "shadow" if config.is_shadow_mode() else "promoted"
        return data

    def as_text(self) -> str:
        lines = [
            f"SLATE SETTLEMENT REPORT - {self.slate_date}",
            f"  evaluated at UTC : {self.evaluated_at_utc}",
            f"  completed games  : {self.games_completed}",
        ]
        if config.is_shadow_mode():
            lines.append(f"  [{config.SHADOW_STAMP}]")

        lines.append("")
        if self.ml_pushes:
            lines.append(
                f"Moneyline pushes (ties, excluded from record and Brier): {self.ml_pushes}"
            )
        if self.ml_fav_total > 0:
            lines += [
                "--- Moneyline Consensus Favorite Accuracy ---",
                f"Overall Favorite Record: {self.ml_fav_correct}/{self.ml_fav_total} "
                f"({self.ml_fav_win_pct:.1f}%)",
                "",
                f"{'Tier':<10} {'Record':<10} {'Win %':>7} {'Confidence':>12}",
                "-" * 43,
            ]
            for b in self.buckets:
                if b.total > 0:
                    rec_str = f"{b.correct}/{b.total}"
                    lines.append(
                        f"{b.tier:<10} {rec_str:<10} {b.win_pct:>6.1f}% "
                        f"{b.mean_confidence * 100:>11.1f}%"
                    )

            if self.brier_score is not None:
                lines += [
                    "",
                    "--- Calibration Metrics (Shin Consensus vs Winner) ---",
                    f"  Brier Score : {self.brier_score:.4f}  (0.0 = perfect, 0.25 = random)",
                ]
                if self.ece is not None:
                    lines.append(
                        f"  ECE         : {self.ece * 100:.2f}pp  (Expected Calibration Error)"
                    )
                if self.log_loss is not None:
                    lines.append(f"  Log-Loss    : {self.log_loss:.4f}")

            if self.upsets:
                lines += [
                    "",
                    f"--- Slate Upsets ({len(self.upsets)}) ---",
                ]
                for u in self.upsets:
                    lines.append(
                        f"  {u.underdog:<7} def. {u.favorite:<7} "
                        f"({u.dog_score}-{u.fav_score}) | "
                        f"{u.favorite} was {u.fav_prob * 100:.1f}% ({u.fav_price:+d})"
                    )

        total_games = self.totals_overs + self.totals_unders + self.totals_pushes
        if total_games > 0:
            over_pct = (
                self.totals_overs / max(self.totals_overs + self.totals_unders, 1) * 100
            )
            under_pct = (
                self.totals_unders / max(self.totals_overs + self.totals_unders, 1) * 100
            )
            lines += [
                "",
                f"--- Game Totals Consensus Split ({total_games} games) ---",
                f"  Overs : {self.totals_overs:>3} ({over_pct:.1f}%)",
                f"  Unders: {self.totals_unders:>3} ({under_pct:.1f}%)",
                f"  Pushes: {self.totals_pushes:>3}",
            ]

        if self.team_props_evaluated > 0 or self.team_props_pushes > 0:
            lines += ["", "--- Team Total Props Favored Side ---"]
            if self.team_props_evaluated > 0:
                tp_pct = self.team_props_fav_hits / self.team_props_evaluated * 100
                lines.append(
                    f"  Hit Rate: {self.team_props_fav_hits}/{self.team_props_evaluated} "
                    f"({tp_pct:.1f}%)"
                )
            if self.team_props_pushes:
                lines.append(f"  Pushes: {self.team_props_pushes} (refund, 0 units)")
            lines.append(f"  Units: {self.team_props_units:+.2f}")

        if self.clv_summary is not None and (
            self.clv_summary.spread_moves_tracked > 0 or self.clv_summary.totals_moves_tracked > 0
        ):
            lines += [
                "",
                "--- Closing Line Value & Movement Audit ---",
                f"  Spread Moves Tracked : {self.clv_summary.spread_moves_tracked}",
                f"  Avg Spread Movement  : {self.clv_summary.spread_avg_move_pts:.2f} pts",
                f"  Total Moves Tracked  : {self.clv_summary.totals_moves_tracked}",
                f"  Avg Total Movement   : {self.clv_summary.totals_avg_move_pts:.2f} pts",
                f"  Reverse Line Moves   : {self.clv_summary.rlm_signals_count}",
            ]

        return "\n".join(lines)


def _compute_calibration_metrics(
    observations: list[tuple[float, int]],
) -> tuple[float | None, float | None, float | None]:
    """Compute Brier score, ECE, and Log-loss.

    observations: list of (home_probability, home_won) where home_won is 1 or 0.
    """
    if not observations:
        return None, None, None

    n = len(observations)
    brier = sum((p - y) ** 2 for p, y in observations) / n

    eps = 1e-7
    log_loss = -sum(
        y * math.log(max(p, eps)) + (1 - y) * math.log(max(1.0 - p, eps))
        for p, y in observations
    ) / n

    # Expected Calibration Error (ECE) across probability bins [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    bins: dict[int, list[tuple[float, int]]] = defaultdict(list)
    for p, y in observations:
        bin_idx = min(int(p * 5), 4)  # 5 bins of width 0.2
        bins[bin_idx].append((p, y))

    ece = 0.0
    for bin_items in bins.values():
        if bin_items:
            bin_size = len(bin_items)
            acc = sum(y for _, y in bin_items) / bin_size
            conf = sum(p for p, _ in bin_items) / bin_size
            ece += (bin_size / n) * abs(acc - conf)

    return brier, ece, log_loss


def _side_prob(row: dict[str, Any]) -> float:
    return float(row["prob_shin"] or row["prob_multiplicative"] or 0.5)


def _primary_team_points_bet(pairs: list[dict[str, Any]]) -> dict[str, Any]:
    """One line per team: widest book coverage, then the price nearest even."""

    def rank(pair: dict[str, Any]) -> tuple[int, float, float]:
        over, under = pair["OVER"], pair["UNDER"]
        coverage = min(int(over["n_books"] or 0), int(under["n_books"] or 0))
        balance = -min(abs(_side_prob(over) - 0.5), abs(_side_prob(under) - 0.5))
        hold_raw = over["hold"] if over["hold"] is not None else under["hold"]
        return (coverage, balance, -float(hold_raw or 0.0))

    return max(pairs, key=rank)


def _grade_team_points_bet(
    actual: float, line: float, side: str, price: Any
) -> tuple[str, float]:
    """Grade one team-points bet against its own line. An exact landing refunds the stake."""
    if actual == line:
        return "push", 0.0
    won = actual > line if side == "OVER" else actual < line
    if not won:
        return "loss", -1.0
    decimal = american_to_decimal(price)
    return "win", 0.0 if decimal is None else decimal - 1.0


def _is_newer_capture(candidate: str | None, kept: str | None) -> bool:
    """True when ``candidate`` is strictly later than the capture already kept.

    Nothing kept yet is older. An empty stamp sorts first. Moneyline and team
    totals keep, per side, the newest stamp strictly before kickoff. Game
    totals use that stamp, then the primary line of the capture.
    """
    return kept is None or (candidate or "") > (kept or "")


def settle_slate(
    conn: sqlite3.Connection,
    slate_date: str,
    *,
    min_books: int = 1,
) -> SlateSettlement:
    """Evaluate market consensus against actual game outcomes for a given slate date."""
    completed_games = conn.execute(
        "SELECT COUNT(*) AS n FROM games WHERE football_date = ? AND completed = 1",
        (slate_date,),
    ).fetchone()["n"]

    # 1. Moneyline Evaluation
    ml_query = """
        SELECT g.game_id, ht.alias as home, at.alias as away,
               g.home_points, g.away_points,
               c.side, c.consensus_price, c.prob_shin, c.prob_multiplicative,
               c.n_books, c.as_of_utc
        FROM market_consensus c
        JOIN games g ON g.game_id = c.game_id
        JOIN teams ht ON ht.team_id = g.home_team_id
        JOIN teams at ON at.team_id = g.away_team_id
        WHERE g.football_date = ? AND c.market = 'ML'
          AND c.as_of_utc < g.kickoff_utc
        ORDER BY g.game_id, c.as_of_utc DESC
    """
    games_ml: dict[str, dict[str, Any]] = {}
    for row in conn.execute(ml_query, (slate_date,)).fetchall():
        gid = row["game_id"]
        if gid not in games_ml:
            games_ml[gid] = {
                "home": row["home"],
                "away": row["away"],
                "home_score": row["home_points"],
                "away_score": row["away_points"],
                "home_ml": None,
                "away_ml": None,
            }
        side = row["side"]
        existing = games_ml[gid]["home_ml"] if side == "HOME" else games_ml[gid]["away_ml"]
        kept = None if existing is None else existing["as_of_utc"]
        if _is_newer_capture(row["as_of_utc"], kept):
            if side == "HOME":
                games_ml[gid]["home_ml"] = row
            else:
                games_ml[gid]["away_ml"] = row

    fav_correct = 0
    fav_total = 0
    ml_pushes = 0
    upsets: list[MLUpset] = []
    bucket_counts: dict[str, dict[str, Any]] = {
        "80%+": {"correct": 0, "total": 0, "conf_sum": 0.0},
        "70-80%": {"correct": 0, "total": 0, "conf_sum": 0.0},
        "60-70%": {"correct": 0, "total": 0, "conf_sum": 0.0},
        "50-60%": {"correct": 0, "total": 0, "conf_sum": 0.0},
    }
    home_prob_obs: list[tuple[float, int]] = []

    for _gid, g in sorted(games_ml.items(), key=lambda x: x[1]["home"] or ""):
        h_ml = g["home_ml"]
        a_ml = g["away_ml"]
        if not h_ml or not a_ml:
            continue
        if (h_ml["n_books"] or 0) < min_books or (a_ml["n_books"] or 0) < min_books:
            continue

        h_score = g["home_score"]
        a_score = g["away_score"]
        if h_score is None or a_score is None:
            continue

        h_prob = h_ml["prob_shin"] or h_ml["prob_multiplicative"]
        a_prob = a_ml["prob_shin"] or a_ml["prob_multiplicative"]
        if h_prob is None or a_prob is None:
            continue

        h_win = h_score > a_score
        a_win = a_score > h_score
        if h_score == a_score:
            # A tie is a push. It is not a favorite loss and not a home loss
            # for Brier: both of those treated 24-24 as y=0.
            ml_pushes += 1
            continue
        home_prob_obs.append((h_prob, 1 if h_win else 0))

        if h_prob >= a_prob:
            fav_team = g["home"]
            dog_team = g["away"]
            fav_prob = h_prob
            fav_price = h_ml["consensus_price"]
            fav_won = h_win
            fav_score = h_score
            dog_score = a_score
        else:
            fav_team = g["away"]
            dog_team = g["home"]
            fav_prob = a_prob
            fav_price = a_ml["consensus_price"]
            fav_won = a_win
            fav_score = a_score
            dog_score = h_score

        fav_total += 1
        if fav_won:
            fav_correct += 1
        else:
            upsets.append(
                MLUpset(
                    favorite=fav_team,
                    underdog=dog_team,
                    fav_prob=fav_prob,
                    fav_price=fav_price,
                    fav_score=fav_score,
                    dog_score=dog_score,
                )
            )

        p_pct = fav_prob * 100
        if p_pct >= 80:
            b_key = "80%+"
        elif p_pct >= 70:
            b_key = "70-80%"
        elif p_pct >= 60:
            b_key = "60-70%"
        else:
            b_key = "50-60%"

        bucket_counts[b_key]["total"] += 1
        bucket_counts[b_key]["conf_sum"] += fav_prob
        if fav_won:
            bucket_counts[b_key]["correct"] += 1

    upsets.sort(key=lambda x: x.fav_prob, reverse=True)

    calibration_buckets = []
    for tier, b_data in bucket_counts.items():
        tot = b_data["total"]
        cor = b_data["correct"]
        win_pct = (cor / tot * 100) if tot > 0 else 0.0
        mean_conf = (b_data["conf_sum"] / tot) if tot > 0 else 0.0
        calibration_buckets.append(
            CalibrationBucket(
                tier=tier,
                total=tot,
                correct=cor,
                win_pct=win_pct,
                mean_confidence=mean_conf,
            )
        )

    brier, ece, log_loss = _compute_calibration_metrics(home_prob_obs)
    fav_win_pct = (fav_correct / fav_total * 100) if fav_total > 0 else 0.0

    # 2. Game Totals Evaluation
    total_query = """
        SELECT g.game_id, g.home_points, g.away_points,
               c.market, c.side, c.line, c.as_of_utc, c.n_books,
               c.prob_shin, c.prob_multiplicative, c.hold
        FROM market_consensus c
        JOIN games g ON g.game_id = c.game_id
        WHERE g.football_date = ? AND c.market = 'TOTAL'
          AND c.as_of_utc < g.kickoff_utc
        ORDER BY g.game_id, c.as_of_utc DESC
    """
    totals_by_game: dict[str, dict[str, Any]] = {}
    for row in conn.execute(total_query, (slate_date,)):
        gid = row["game_id"]
        entry = totals_by_game.get(gid)
        if entry is None:
            entry = {
                "rows": [],
                "as_of_utc": None,
                "home_score": row["home_points"],
                "away_score": row["away_points"],
            }
            totals_by_game[gid] = entry
        stamp = row["as_of_utc"]
        if _is_newer_capture(stamp, entry["as_of_utc"]):
            entry["as_of_utc"] = stamp
            entry["rows"] = [dict(row)]
        elif stamp == entry["as_of_utc"]:
            entry["rows"].append(dict(row))

    overs = unders = pushes = 0
    for data in totals_by_game.values():
        if data["home_score"] is None or data["away_score"] is None:
            continue
        sides = {str(row["side"]): row for row in primary_lines(data["rows"])}
        over = sides.get("OVER")
        under = sides.get("UNDER")
        if over is None or under is None or over["line"] != under["line"]:
            continue
        actual = data["home_score"] + data["away_score"]
        line = over["line"]
        if actual > line:
            overs += 1
        elif actual < line:
            unders += 1
        else:
            pushes += 1

    # 3. Team Props Evaluation
    tp_query = """
        SELECT tp.game_id, tp.team_id, tp.line, tp.side, tp.as_of_utc,
               tp.prob_shin, tp.prob_multiplicative, tp.n_books,
               tp.consensus_price, tp.hold,
               g.home_team_id, g.home_points, g.away_points
        FROM team_prop_consensus tp
        JOIN games g ON g.game_id = tp.game_id
        WHERE g.football_date = ? AND tp.market = 'team_total_points'
          AND tp.as_of_utc < g.kickoff_utc
        ORDER BY tp.game_id, tp.team_id, tp.as_of_utc DESC
    """
    # Rank lines within the newest pre-kickoff capture only.
    paired_tp: dict[tuple[str, str, float], dict[str, Any]] = {}
    latest_tp: dict[tuple[str, str], str] = {}
    for r in conn.execute(tp_query, (slate_date,)):
        team_key = (r["game_id"], r["team_id"])
        if latest_tp.setdefault(team_key, r["as_of_utc"]) != r["as_of_utc"]:
            continue
        slot = paired_tp.setdefault(
            (*team_key, r["line"]), {**dict(r), "OVER": None, "UNDER": None}
        )
        slot[r["side"]] = r

    bets_by_team: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for (game_id, team_id, _line), pair in paired_tp.items():
        if not pair["OVER"] or not pair["UNDER"]:
            continue
        bets_by_team[(game_id, team_id)].append(pair)

    tp_fav_hits = 0
    tp_total = 0
    tp_pushes = 0
    tp_units = 0.0
    for pairs in bets_by_team.values():
        bet = _primary_team_points_bet(pairs)
        actual = (
            bet["home_points"] if bet["team_id"] == bet["home_team_id"] else bet["away_points"]
        )
        if actual is None:
            continue
        fav_side = "OVER" if _side_prob(bet["OVER"]) >= _side_prob(bet["UNDER"]) else "UNDER"
        outcome, units = _grade_team_points_bet(
            float(actual), float(bet["line"]), fav_side, bet[fav_side]["consensus_price"]
        )
        tp_units += units
        if outcome == "push":
            tp_pushes += 1
            continue
        if outcome == "win":
            tp_fav_hits += 1
        tp_total += 1

    # 4. Closing Line Value & Movement Audit
    clv_query = """
        SELECT lm.market, lm.move_magnitude, lm.move_direction, lm.rlm_flag
        FROM line_movement lm
        JOIN games g ON g.game_id = lm.game_id
        WHERE g.football_date = ?
    """
    spread_mags: list[float] = []
    total_mags: list[float] = []
    rlm_count = 0
    for row in conn.execute(clv_query, (slate_date,)).fetchall():
        m = row["market"]
        mag = row["move_magnitude"]
        if m == "SPREAD" and mag is not None:
            spread_mags.append(abs(float(mag)))
        elif m == "TOTAL" and mag is not None:
            total_mags.append(abs(float(mag)))
        if row["rlm_flag"]:
            rlm_count += 1

    clv_summary = LineMoveSummary(
        spread_moves_tracked=len(spread_mags),
        spread_avg_move_pts=sum(spread_mags) / len(spread_mags) if spread_mags else 0.0,
        totals_moves_tracked=len(total_mags),
        totals_avg_move_pts=sum(total_mags) / len(total_mags) if total_mags else 0.0,
        rlm_signals_count=rlm_count,
    )

    return SlateSettlement(
        slate_date=slate_date,
        evaluated_at_utc=utc_now_iso(),
        games_completed=completed_games,
        ml_games=len(games_ml),
        ml_fav_correct=fav_correct,
        ml_fav_total=fav_total,
        ml_fav_win_pct=fav_win_pct,
        ml_pushes=ml_pushes,
        brier_score=brier,
        ece=ece,
        log_loss=log_loss,
        buckets=calibration_buckets,
        upsets=upsets,
        totals_overs=overs,
        totals_unders=unders,
        totals_pushes=pushes,
        team_props_fav_hits=tp_fav_hits,
        team_props_evaluated=tp_total,
        team_props_pushes=tp_pushes,
        team_props_units=tp_units,
        clv_summary=clv_summary,
    )


def is_off_day(conn: sqlite3.Connection, slate_date: str, *, window_days: int = 7) -> bool:
    """True when ``slate_date`` has no games but the schedule is known around it.

    A date with zero games inside a window that does hold games is a real off day
    (a December Wednesday, a bye week), so there is nothing to settle. A date whose
    whole window is empty looks like a missing ingest and stays a failure, so the
    caller can still point at ``backfill-cfbd``.
    """
    on_day = conn.execute(
        "SELECT COUNT(*) AS n FROM games WHERE football_date = ?", (slate_date,)
    ).fetchone()["n"]
    if on_day:
        return False
    day = datetime.strptime(slate_date, "%Y-%m-%d")
    lo = (day - timedelta(days=window_days)).strftime("%Y-%m-%d")
    hi = (day + timedelta(days=window_days)).strftime("%Y-%m-%d")
    nearby = conn.execute(
        "SELECT COUNT(*) AS n FROM games WHERE football_date BETWEEN ? AND ?", (lo, hi)
    ).fetchone()["n"]
    return bool(nearby)


def completed_slate_dates(
    conn: sqlite3.Connection,
    *,
    now: datetime | None = None,
    lookback_days: int = 8,
    since: str | None = None,
) -> list[str]:
    """Eastern slate dates with a final score, from ``since`` or the lookback through today.

    Omit ``since`` and the start stays ``lookback_days`` before today (default 8).
    A later ``settle-recent`` cannot see an outage that has already aged out of
    that window unless the caller passes the first missed slate.
    """
    moment = now or datetime.now(FOOTBALL_TZ)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=FOOTBALL_TZ)
    today = football_date(moment.astimezone(FOOTBALL_TZ).isoformat())
    if since is None:
        start = (moment.astimezone(FOOTBALL_TZ).date() - timedelta(days=lookback_days)).isoformat()
    else:
        start = since
    rows = conn.execute(
        """SELECT DISTINCT football_date FROM games
           WHERE completed = 1 AND football_date IS NOT NULL
             AND football_date >= ? AND football_date <= ?
           ORDER BY football_date""",
        (start, today),
    ).fetchall()
    return [str(row["football_date"]) for row in rows]


def settle_completed_slates(
    conn: sqlite3.Connection,
    *,
    now: datetime | None = None,
    lookback_days: int = 8,
    since: str | None = None,
) -> list[SlateSettlement]:
    """Settle each recent slate that has a final score. Empty means nothing to settle."""
    return [
        settle_slate(conn, slate)
        for slate in completed_slate_dates(
            conn, now=now, lookback_days=lookback_days, since=since
        )
    ]
