"""Mispriced line scanner across Spreads, Totals, and Team Props.

Compares model-projected values against vig-free consensus odds to identify
market inefficiencies. For each game on a slate:

- SPREAD: model-projected margin vs consensus spread (Elo + Ridge blend)
- TOTAL: model-projected game total vs consensus game total (Model 3)
- TEAM_PROP: model-projected team production vs posted team prop lines

Edge is quantified as probability difference (model prob - consensus fair prob)
and expressed as edge percentage, method spread, and confidence score.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, replace
from typing import Any

from cfb_analytics import config, paths
from cfb_analytics.errors import SchemaError
from cfb_analytics.features.current_market import current_primary_market
from cfb_analytics.features.over_confidence import (
    _pass_yards_allowed,
    _rush_yards_allowed_proxy,
    format_kickoff_et,
    matchup_project,
)
from cfb_analytics.models import devig
from cfb_analytics.models.team_props import (
    project_team_points,
    project_team_production,
)
from cfb_analytics.scanner.props import is_sit_qb_candidate
from cfb_analytics.scoring import (
    extract_projected_value,
    load_team_props_inputs_for_slate,
    norm_cdf,
)
from cfb_analytics.utils import implied_probability

# Standard deviations for model probability calculation
SPREAD_SIGMA = 13.5  # CFB game margin std deviation (~13-14 points)
TOTAL_SIGMA = 8.0  # CFB game total std deviation (~7-9 points)
TEAM_POINTS_SIGMA = 7.0  # Team points std
TEAM_YARDS_SIGMA = 35.0  # Team yardage std

SHADOW_STAMP = (
    config.SHADOW_STAMP
    if hasattr(config, "SHADOW_STAMP")
    else ("UNPROMOTED - shadow output, not decision-grade")
)


@dataclass(frozen=True)
class MispricedCandidate:
    """One mispriced market opportunity, ranked by edge magnitude."""

    rank: int
    game_id: str
    game_label: str
    kickoff_et: str
    market: str  # 'SPREAD', 'TOTAL', 'TEAM_PROP'
    side: str  # 'HOME', 'AWAY', 'OVER', 'UNDER'
    line: float
    model_projected: float  # Model-projected value (margin, total, or points)
    model_prob: float  # Model-estimated probability
    consensus_fair_prob: float  # Vig-free consensus probability
    edge_pct: float  # model_prob - consensus_fair_prob
    method_spread: float  # Max-min across devig methods
    best_price: int | None  # Best American odds available
    best_book: str | None
    n_books: int
    hold: float | None
    anchor: str  # 'sharp', 'all_books', 'none'
    tier: str  # 'STRONG', 'MODERATE', 'MARGINAL'
    flags: tuple[str, ...]
    # Team props only: which team and which prop market the row prices, plus
    # that team's current spread (negative = favorite) for the sit-QB filter.
    prop_market: str | None = None
    team_id: str | None = None
    team_spread: float | None = None


def _model_prob_from_edge(projected: float, line: float, sigma: float) -> float:
    """Calculate model probability that OVER/HOME covers the line."""
    z = (projected - line) / sigma
    return round(max(0.01, min(0.99, norm_cdf(z))), 4)


def _assign_edge_tier(edge: float) -> str:
    if edge >= 0.06:
        return "STRONG"
    if edge >= 0.03:
        return "MODERATE"
    return "MARGINAL"


def _is_on_hardrock(
    conn: sqlite3.Connection,
    game_id: str,
    market: str,
    line: float,
    side: str,
    *,
    team_id: str | None = None,
    prop_market: str | None = None,
) -> bool:
    """Return True if the exact market, line, and side are offered on HardRock."""
    if market == "TEAM_PROP":
        actual_market = prop_market or "team_total_points"
        snap = conn.execute(
            """SELECT 1 FROM team_prop_odds_snapshots
               WHERE game_id = ? AND team_id = ? AND market = ? AND side = ? AND line = ?
                 AND book IN ('HARDROCK', 'HARDROCK_R')
               LIMIT 1""",
            (game_id, team_id, actual_market, side, line),
        ).fetchone()
        return snap is not None
    else:
        snap = conn.execute(
            """SELECT 1 FROM odds_snapshots
               WHERE game_id = ? AND market = ? AND side = ? AND line = ?
                 AND book IN ('HARDROCK', 'HARDROCK_R')
               LIMIT 1""",
            (game_id, market, side, line),
        ).fetchone()
        return snap is not None


def build_mispriced_board(
    conn: sqlite3.Connection,
    date: str,
    *,
    min_edge: float = 0.02,
    require_hardrock: bool = False,
) -> list[MispricedCandidate]:
    """Build a ranked board of mispriced opportunities for a slate.

    Queries the latest consensus odds and model projections, then
    calculates edge for each market. Returns candidates sorted by
    descending absolute edge.
    """
    candidates: list[MispricedCandidate] = []

    # ── 1. Spread mispricing (Elo/Ridge projected margin vs consensus) ──
    candidates.extend(_scan_spread_mispricing(conn, date, min_edge=min_edge))

    # ── 2. Game total mispricing (Model 3 total vs consensus) ──
    candidates.extend(_scan_total_mispricing(conn, date, min_edge=min_edge))

    # ── 3. Team prop mispricing (Model 3 team production vs consensus) ──
    candidates.extend(_scan_team_prop_mispricing(conn, date, min_edge=min_edge))

    if require_hardrock:
        candidates = [c for c in candidates if "not_on_hardrock" not in c.flags]

    # Sort by descending edge magnitude
    candidates.sort(key=lambda c: -abs(c.edge_pct))

    # Assign ranks
    ranked: list[MispricedCandidate] = []
    for i, c in enumerate(candidates, 1):
        ranked.append(replace(c, rank=i))

    return ranked


def _scan_spread_mispricing(
    conn: sqlite3.Connection,
    date: str,
    *,
    min_edge: float = 0.02,
) -> list[MispricedCandidate]:
    """Compare model-projected spread vs consensus spread."""
    # Query latest consensus primary spread data
    rows = current_primary_market(conn, date, ("SPREAD",))

    if not rows:
        return []

    # Load model-projected margins (Elo ratings)
    model_margins = _load_model_margins(conn, date)

    candidates: list[MispricedCandidate] = []
    for row in rows:
        game_id = row["game_id"]
        if game_id not in model_margins:
            continue

        model_margin = model_margins[game_id]  # positive = home favorite
        consensus_line = row["line"]  # negative = favorite
        side = row["side"]

        # Calculate model probability that this side covers
        if side == "HOME":
            # Model margin is from home perspective
            model_proj = -model_margin  # Convert to spread convention
            model_p = _model_prob_from_edge(model_margin, -consensus_line, SPREAD_SIGMA)
        else:
            model_proj = model_margin
            model_p = _model_prob_from_edge(-model_margin, -consensus_line, SPREAD_SIGMA)

        # Consensus fair probability (prefer shin, fall back to multiplicative)
        fair_p = row["prob_shin"] or row["prob_multiplicative"]
        if fair_p is None:
            continue

        edge = round(model_p - fair_p, 4)
        if abs(edge) < min_edge:
            continue

        kickoff_et = format_kickoff_et(row["kickoff_utc"])
        label = f"{row['away']} at {row['home']}"
        flags_list: list[str] = json.loads(row["flags"] or "[]")
        on_hr = _is_on_hardrock(conn, game_id, "SPREAD", consensus_line, side)
        cand_flags = list(flags_list)
        cand_flags.append("on_hardrock" if on_hr else "not_on_hardrock")

        candidates.append(
            MispricedCandidate(
                rank=0,
                game_id=game_id,
                game_label=label,
                kickoff_et=kickoff_et,
                market="SPREAD",
                side=side,
                line=consensus_line,
                model_projected=round(model_proj, 1),
                model_prob=model_p,
                consensus_fair_prob=fair_p,
                edge_pct=edge,
                method_spread=row.get("method_spread") or row.get("prob_spread") or 0.0,
                best_price=row["best_price"],
                best_book=row["best_book"],
                n_books=row["n_books"],
                hold=row["hold"],
                anchor=row["anchor"] or "none",
                tier=_assign_edge_tier(abs(edge)),
                flags=tuple(cand_flags),
            )
        )

    return candidates


def _scan_total_mispricing(
    conn: sqlite3.Connection,
    date: str,
    *,
    min_edge: float = 0.02,
) -> list[MispricedCandidate]:
    """Compare model-projected game total vs consensus total."""
    rows = current_primary_market(conn, date, ("TOTAL",))

    if not rows:
        return []

    # Load Model 3 total projections (with opponent defensive bleed + Rule R-63 reconciliation)
    quarantined_games: set[str] = set()
    model_totals = _load_model_totals(conn, date, quarantined_games=quarantined_games)

    candidates: list[MispricedCandidate] = []
    for row in rows:
        game_id = row["game_id"]
        if game_id not in model_totals:
            continue

        proj_total = model_totals[game_id]
        consensus_line = row["line"]
        side = row["side"]

        # Model probability
        if side == "OVER":
            model_p = _model_prob_from_edge(proj_total, consensus_line, TOTAL_SIGMA)
        else:
            model_p = 1.0 - _model_prob_from_edge(proj_total, consensus_line, TOTAL_SIGMA)

        fair_p = row["prob_shin"] or row["prob_multiplicative"]
        if fair_p is None:
            continue

        edge = round(model_p - fair_p, 4)
        if abs(edge) < min_edge:
            continue

        kickoff_et = format_kickoff_et(row["kickoff_utc"])
        label = f"{row['away']} at {row['home']}"
        on_hr = _is_on_hardrock(conn, game_id, "TOTAL", consensus_line, side)
        flags_acc = ["on_hardrock" if on_hr else "not_on_hardrock"]
        if game_id in quarantined_games:
            flags_acc.append("r63_model3_divergence_quarantine")
        cand_flags = tuple(flags_acc)

        candidates.append(
            MispricedCandidate(
                rank=0,
                game_id=game_id,
                game_label=label,
                kickoff_et=kickoff_et,
                market="TOTAL",
                side=side,
                line=consensus_line,
                model_projected=round(proj_total, 1),
                model_prob=model_p,
                consensus_fair_prob=fair_p,
                edge_pct=edge,
                method_spread=row.get("method_spread") or row.get("prob_spread") or 0.0,
                best_price=row["best_price"],
                best_book=row["best_book"],
                n_books=row["n_books"],
                hold=row["hold"],
                anchor=row["anchor"] or "none",
                tier=_assign_edge_tier(abs(edge)),
                flags=cand_flags,
            )
        )

    return candidates


def _scan_team_prop_mispricing(
    conn: sqlite3.Connection,
    date: str,
    *,
    min_edge: float = 0.02,
) -> list[MispricedCandidate]:
    """Compare each team's projected production against its posted team-prop line.

    Team props live in ``team_prop_consensus`` (keyed by ``team_id``), never in
    ``market_consensus``. Only the newest pre-kickoff capture of each
    (game, team, market) is read, so a pulled line is never treated as current.
    The projection is the prop's own team, not the home team.
    """
    rows = conn.execute(
        """SELECT g.game_id, g.kickoff_utc, g.home_team_id, g.away_team_id,
                  ht.alias AS home, at.alias AS away, tt.alias AS team,
                  t.team_id, t.market, t.side, t.line, t.as_of_utc,
                  t.consensus_price, t.best_price, t.best_book,
                  t.prob_shin, t.prob_multiplicative, t.prob_power,
                  t.hold, t.n_books, t.flags
           FROM team_prop_consensus t
           JOIN games g ON g.game_id = t.game_id
           JOIN teams ht ON ht.team_id = g.home_team_id
           JOIN teams at ON at.team_id = g.away_team_id
           LEFT JOIN teams tt ON tt.team_id = t.team_id
           WHERE g.football_date = ?
             AND t.as_of_utc < g.kickoff_utc
             AND t.as_of_utc = (
               SELECT MAX(m.as_of_utc) FROM team_prop_consensus m
               WHERE m.game_id = t.game_id AND m.team_id = t.team_id
                 AND m.market = t.market AND m.as_of_utc < g.kickoff_utc
             )
           ORDER BY g.kickoff_utc, t.team_id, t.market, t.line, t.side""",
        (date,),
    ).fetchall()
    if not rows:
        return []

    try:
        inputs_by_team = load_team_props_inputs_for_slate(conn, date)
    except Exception:
        return []
    home_spreads = _current_home_spreads(conn, date)

    projections: dict[str, Any] = {}
    candidates: list[MispricedCandidate] = []
    for row in rows:
        game_id = str(row["game_id"])
        team_id = str(row["team_id"])
        prop_market = str(row["market"])
        side = str(row["side"]).upper()
        if side not in ("OVER", "UNDER"):
            continue

        inputs = inputs_by_team.get(team_id)
        if inputs is None:
            continue
        if team_id not in projections:
            try:
                projections[team_id] = project_team_production("TEAM_PROP", inputs)
            except Exception:
                projections[team_id] = None
        projection = projections[team_id]
        if projection is None:
            continue
        try:
            projected_val = extract_projected_value(prop_market, projection)
        except SchemaError:
            continue

        team_spread: float | None = None
        home_spread = home_spreads.get(game_id)
        if home_spread is not None:
            is_home = team_id == str(row["home_team_id"])
            team_spread = home_spread if is_home else -home_spread
        if team_spread is not None and is_sit_qb_candidate(
            prop_market, team_spread, is_favorite=team_spread < 0
        ):
            continue  # blowout: the favorite's starters sit, receiving props are void

        # Opponent defense matchup adjustment for yardage props
        if prop_market in ("team_rushing_yards", "team_receiving_yards"):
            opp_id = (
                str(row["away_team_id"])
                if team_id == str(row["home_team_id"])
                else str(row["home_team_id"])
            )
            if prop_market == "team_rushing_yards":
                opp_rush_all = _rush_yards_allowed_proxy(
                    conn, opp_id, cutoff_utc=str(row["kickoff_utc"]), season=None
                )
                if opp_rush_all is not None:
                    projected_val = matchup_project(projected_val, opp_rush_all)
            elif prop_market == "team_receiving_yards":
                opp_pass_all = _pass_yards_allowed(
                    conn, opp_id, cutoff_utc=str(row["kickoff_utc"]), season=None
                )
                if opp_pass_all is not None:
                    projected_val = matchup_project(projected_val, opp_pass_all)

        line = float(row["line"])
        sigma = TEAM_POINTS_SIGMA if prop_market == "team_total_points" else TEAM_YARDS_SIGMA
        p_over = _model_prob_from_edge(projected_val, line, sigma)
        model_p = p_over if side == "OVER" else round(1.0 - p_over, 4)

        fair_p = row["prob_shin"] if row["prob_shin"] is not None else row["prob_multiplicative"]
        if fair_p is None:
            continue
        edge = round(model_p - fair_p, 4)
        if abs(edge) < min_edge:
            continue

        probs = [row[k] for k in ("prob_shin", "prob_multiplicative", "prob_power")]
        present = [p for p in probs if p is not None]
        method_spread = round(max(present) - min(present), 4) if len(present) > 1 else 0.0
        team_label = row["team"] or team_id
        market_label = prop_market.removeprefix("team_").replace("_", " ")

        on_hr = _is_on_hardrock(
            conn, game_id, "TEAM_PROP", line, side, team_id=team_id, prop_market=prop_market
        )
        flags_acc: list[str] = ["on_hardrock" if on_hr else "not_on_hardrock"]
        if row["best_price"] is not None and row["best_price"] < -140:
            flags_acc.extend(["steep_juice_veto_r36", "not_actionable"])
        cand_flags = tuple(flags_acc)

        candidates.append(
            MispricedCandidate(
                rank=0,
                game_id=game_id,
                game_label=f"{row['away']} at {row['home']} - {team_label} {market_label}",
                kickoff_et=format_kickoff_et(row["kickoff_utc"]),
                market="TEAM_PROP",
                side=side,
                line=line,
                model_projected=round(projected_val, 1),
                model_prob=model_p,
                consensus_fair_prob=fair_p,
                edge_pct=edge,
                method_spread=method_spread,
                best_price=row["best_price"],
                best_book=row["best_book"],
                n_books=row["n_books"],
                hold=row["hold"],
                anchor="none",
                tier=_assign_edge_tier(abs(edge)),
                flags=cand_flags,
                prop_market=prop_market,
                team_id=team_id,
                team_spread=team_spread,
            )
        )

    # Also scan HardRock two-way props from snapshots if not in consensus
    existing_keys = {
        (str(r["game_id"]), str(r["team_id"]), str(r["market"]), float(r["line"])) for r in rows
    }
    hr_snaps = conn.execute(
        """WITH latest AS (
               SELECT p.game_id, p.team_id, p.market, p.line, MAX(p.captured_utc) AS max_cap
               FROM team_prop_odds_snapshots p
               JOIN games g ON g.game_id = p.game_id
               WHERE g.football_date = ?
                 AND p.book IN ('HARDROCK', 'HARDROCK_R')
                 AND p.captured_utc < g.kickoff_utc
               GROUP BY p.game_id, p.team_id, p.market, p.line
           )
           SELECT g.game_id, g.kickoff_utc, g.home_team_id, g.away_team_id,
                  ht.alias AS home, at.alias AS away, tt.alias AS team,
                  p.team_id, p.market, p.line,
                  MAX(CASE WHEN p.side = 'OVER' THEN p.price_american END) AS over_price,
                  MAX(CASE WHEN p.side = 'UNDER' THEN p.price_american END) AS under_price
           FROM team_prop_odds_snapshots p
           JOIN latest l ON p.game_id = l.game_id AND p.team_id = l.team_id
                         AND p.market = l.market AND p.line = l.line AND p.captured_utc = l.max_cap
           JOIN games g ON g.game_id = p.game_id
           JOIN teams ht ON ht.team_id = g.home_team_id
           JOIN teams at ON at.team_id = g.away_team_id
           LEFT JOIN teams tt ON tt.team_id = p.team_id
           WHERE g.football_date = ?
             AND p.book IN ('HARDROCK', 'HARDROCK_R')
           GROUP BY p.game_id, p.team_id, p.market, p.line
           HAVING over_price IS NOT NULL AND under_price IS NOT NULL""",
        (date, date),
    ).fetchall()

    for hr_row in hr_snaps:
        game_id = str(hr_row["game_id"])
        team_id = str(hr_row["team_id"])
        prop_market = str(hr_row["market"])
        line = float(hr_row["line"])
        key = (game_id, team_id, prop_market, line)
        if key in existing_keys:
            continue

        inputs = inputs_by_team.get(team_id)
        if inputs is None:
            continue
        if team_id not in projections:
            try:
                projections[team_id] = project_team_production("TEAM_PROP", inputs)
            except Exception:
                projections[team_id] = None
        projection = projections[team_id]
        if projection is None:
            continue
        try:
            projected_val = extract_projected_value(prop_market, projection)
        except SchemaError:
            continue

        team_spread = None
        home_spread = home_spreads.get(game_id)
        if home_spread is not None:
            is_home = team_id == str(hr_row["home_team_id"])
            team_spread = home_spread if is_home else -home_spread
        if team_spread is not None and is_sit_qb_candidate(
            prop_market, team_spread, is_favorite=team_spread < 0
        ):
            continue

        # Opponent defense matchup adjustment for yardage props
        if prop_market in ("team_rushing_yards", "team_receiving_yards"):
            opp_id = (
                str(hr_row["away_team_id"])
                if team_id == str(hr_row["home_team_id"])
                else str(hr_row["home_team_id"])
            )
            if prop_market == "team_rushing_yards":
                opp_rush_all = _rush_yards_allowed_proxy(
                    conn, opp_id, cutoff_utc=str(hr_row["kickoff_utc"]), season=None
                )
                if opp_rush_all is not None:
                    projected_val = matchup_project(projected_val, opp_rush_all)
            elif prop_market == "team_receiving_yards":
                opp_pass_all = _pass_yards_allowed(
                    conn, opp_id, cutoff_utc=str(hr_row["kickoff_utc"]), season=None
                )
                if opp_pass_all is not None:
                    projected_val = matchup_project(projected_val, opp_pass_all)

        try:
            po = implied_probability(int(hr_row["over_price"]))
            pu = implied_probability(int(hr_row["under_price"]))
            if po is None or pu is None:
                continue
            fair_probs = devig.shin([po, pu])
        except Exception:
            continue

        sigma = TEAM_POINTS_SIGMA if prop_market == "team_total_points" else TEAM_YARDS_SIGMA
        p_over = _model_prob_from_edge(projected_val, line, sigma)
        team_label = hr_row["team"] or team_id
        market_label = prop_market.removeprefix("team_").replace("_", " ")

        for side, fair_p, best_pr in (
            ("OVER", fair_probs[0], hr_row["over_price"]),
            ("UNDER", fair_probs[1], hr_row["under_price"]),
        ):
            model_p = p_over if side == "OVER" else round(1.0 - p_over, 4)
            edge = round(model_p - fair_p, 4)
            if abs(edge) < min_edge:
                continue

            candidates.append(
                MispricedCandidate(
                    rank=0,
                    game_id=game_id,
                    game_label=(
                        f"{hr_row['away']} at {hr_row['home']} - {team_label} {market_label}"
                    ),
                    kickoff_et=format_kickoff_et(hr_row["kickoff_utc"]),
                    market="TEAM_PROP",
                    side=side,
                    line=line,
                    model_projected=round(projected_val, 1),
                    model_prob=model_p,
                    consensus_fair_prob=round(fair_p, 4),
                    edge_pct=edge,
                    method_spread=0.0,
                    best_price=best_pr,
                    best_book="HARDROCK",
                    n_books=2,
                    hold=round(po + pu - 1.0, 4),
                    anchor="none",
                    tier=_assign_edge_tier(abs(edge)),
                    flags=("on_hardrock",),
                    prop_market=prop_market,
                    team_id=team_id,
                    team_spread=team_spread,
                )
            )

    return candidates


def _current_home_spreads(conn: sqlite3.Connection, date: str) -> dict[str, float]:
    """Home line of each game's current primary spread (negative = home favored)."""
    spreads: dict[str, float] = {}
    for row in current_primary_market(conn, date, ("SPREAD",)):
        if str(row["side"]).upper() == "HOME" and row["line"] is not None:
            spreads[str(row["game_id"])] = float(row["line"])
    return spreads


# ---------------------------------------------------------------------------
# Internal projection loaders
# ---------------------------------------------------------------------------


def _load_model_margins(
    conn: sqlite3.Connection,
    date: str,
) -> dict[str, float]:
    """Load Elo-projected home margin for each game on the slate.

    Falls back to internal Ridge ratings if Elo not available.
    Returns {game_id: home_margin} where positive = home favored.
    """
    from cfb_analytics.models.futures import (
        POINTS_TO_ELO_SCALE,
        project_game_win_probability,
    )

    # Try Elo ratings first
    elo_ratings = _load_latest_elo(conn)
    if elo_ratings:
        # The futures projection consumes scoring-point ratings, whereas
        # internal Elo is stored in Elo units. Use its existing scale.
        point_ratings = {
            team_id: rating / POINTS_TO_ELO_SCALE for team_id, rating in elo_ratings.items()
        }
    else:
        point_ratings = _load_latest_ridge(conn)

    if not point_ratings:
        return {}

    games = conn.execute(
        """SELECT game_id, home_team_id, away_team_id, neutral_site
           FROM games
           WHERE football_date = ?""",
        (date,),
    ).fetchall()

    margins: dict[str, float] = {}
    for g in games:
        home_r = point_ratings.get(g["home_team_id"])
        away_r = point_ratings.get(g["away_team_id"])
        if home_r is None or away_r is None:
            continue

        is_neutral = bool(g["neutral_site"]) if g["neutral_site"] is not None else False
        # project_game_win_probability returns (spread, prob)
        # spread is from team perspective, negative = favorite
        spread, _ = project_game_win_probability(
            home_r,
            away_r,
            is_home=True,
            is_neutral=is_neutral,
        )
        # Convert spread (negative=home fav) back to margin (positive=home fav)
        margins[g["game_id"]] = round(-spread, 1)

    return margins


def _team_scoring_history_as_of(
    conn: sqlite3.Connection,
    team_id: str,
    cutoff_utc: str,
) -> tuple[float, float] | None:
    """Return (off_ppg_blend, def_ppg_blend) from completed games prior to cutoff_utc.

    Blends 75% season PPG and 25% last-3 PPG (scoring and points allowed).
    Returns None if the team has fewer than 3 completed games before cutoff_utc.
    """
    rows = conn.execute(
        """SELECT home_team_id, away_team_id, home_points, away_points
           FROM games
           WHERE (home_team_id = ? OR away_team_id = ?)
             AND kickoff_utc < ?
             AND (completed = 1 OR (home_points IS NOT NULL AND away_points IS NOT NULL))
           ORDER BY kickoff_utc ASC""",
        (team_id, team_id, cutoff_utc),
    ).fetchall()
    pf_list: list[float] = []
    pa_list: list[float] = []
    for r in rows:
        hp = r["home_points"]
        ap = r["away_points"]
        if hp is None or ap is None:
            continue
        if str(r["home_team_id"]) == team_id:
            pf_list.append(float(hp))
            pa_list.append(float(ap))
        else:
            pf_list.append(float(ap))
            pa_list.append(float(hp))
    if len(pf_list) < 3:
        return None
    season_pf = sum(pf_list) / len(pf_list)
    season_pa = sum(pa_list) / len(pa_list)
    last3_pf = sum(pf_list[-3:]) / 3.0
    last3_pa = sum(pa_list[-3:]) / 3.0
    off_blend = 0.75 * season_pf + 0.25 * last3_pf
    def_blend = 0.75 * season_pa + 0.25 * last3_pa
    return off_blend, def_blend


def _load_mc_sim_totals(date: str) -> dict[str, float]:
    """Load 50,000-trial Monte Carlo game totals from <date>-master-v2-sim.json if present."""
    sim_path = paths.report_dir(date) / f"{date}-master-v2-sim.json"
    if not sim_path.exists():
        return {}
    try:
        with open(sim_path, encoding="utf-8") as f:
            payload = json.load(f)
        out: dict[str, float] = {}
        for g in payload.get("games", []):
            gid = g.get("game_id")
            model_block = g.get("model") or g.get("pregame_model") or {}
            pt = model_block.get("proj_total")
            if gid and pt is not None:
                out[str(gid)] = float(pt)
        return out
    except Exception:
        return {}


def _load_model_totals(
    conn: sqlite3.Connection,
    date: str,
    *,
    quarantined_games: set[str] | None = None,
) -> dict[str, float]:
    """Load Model 3 game total projections for each game on the slate.

    Adjusts each team's projected rushing/receiving yardage for opponent defensive
    allowance (`_rush_yards_allowed_proxy` / `_pass_yards_allowed`), blends with
    completed-game offensive/defensive PPG history (plus Rule R-65 +1.5 pt dual-porous
    rush defense boost), and enforces Rule R-63 (quarantining raw Model 3 totals that
    diverge by >= 10.0 points from the 50,000-trial Monte Carlo total).
    """
    try:
        inputs_by_team = load_team_props_inputs_for_slate(conn, date)
    except Exception:
        return {}

    games = conn.execute(
        """SELECT game_id, home_team_id, away_team_id, kickoff_utc
           FROM games
           WHERE football_date = ?""",
        (date,),
    ).fetchall()

    mc_totals = _load_mc_sim_totals(date)
    totals: dict[str, float] = {}
    for g in games:
        game_id = str(g["game_id"])
        home_id = str(g["home_team_id"]) if g["home_team_id"] else None
        away_id = str(g["away_team_id"]) if g["away_team_id"] else None
        kickoff_utc = str(g["kickoff_utc"] or f"{date}T23:59:59+00:00")
        if not home_id or not away_id:
            continue
        home_inputs = inputs_by_team.get(home_id)
        away_inputs = inputs_by_team.get(away_id)
        if home_inputs is None or away_inputs is None:
            continue

        try:
            home_proj = project_team_production("TEAM_PROP", home_inputs)
            away_proj = project_team_production("TEAM_PROP", away_inputs)
            raw_model3_total = (
                home_proj.projected_team_total_points + away_proj.projected_team_total_points
            )

            # 1. Opponent defensive yardage adjustment (matching _scan_team_prop_mispricing)
            away_rush_all = _rush_yards_allowed_proxy(
                conn, away_id, cutoff_utc=kickoff_utc, season=None
            )
            away_pass_all = _pass_yards_allowed(conn, away_id, cutoff_utc=kickoff_utc, season=None)
            home_rush_all = _rush_yards_allowed_proxy(
                conn, home_id, cutoff_utc=kickoff_utc, season=None
            )
            home_pass_all = _pass_yards_allowed(conn, home_id, cutoff_utc=kickoff_utc, season=None)

            home_rush_yds = (
                matchup_project(home_proj.projected_team_rushing_yards, away_rush_all)
                if away_rush_all is not None
                else home_proj.projected_team_rushing_yards
            )
            home_rec_yds = (
                matchup_project(home_proj.projected_team_receiving_yards, away_pass_all)
                if away_pass_all is not None
                else home_proj.projected_team_receiving_yards
            )
            away_rush_yds = (
                matchup_project(away_proj.projected_team_rushing_yards, home_rush_all)
                if home_rush_all is not None
                else away_proj.projected_team_rushing_yards
            )
            away_rec_yds = (
                matchup_project(away_proj.projected_team_receiving_yards, home_pass_all)
                if home_pass_all is not None
                else away_proj.projected_team_receiving_yards
            )

            adj_home_pts = project_team_points(home_inputs, home_rush_yds + home_rec_yds)
            adj_away_pts = project_team_points(away_inputs, away_rush_yds + away_rec_yds)
            proj_total = adj_home_pts + adj_away_pts

            # 2. Blend with opponent defensive points allowed history when >= 3 games exist
            home_hist = _team_scoring_history_as_of(conn, home_id, kickoff_utc)
            away_hist = _team_scoring_history_as_of(conn, away_id, kickoff_utc)
            if home_hist is not None and away_hist is not None:
                h_off_ppg, h_def_ppg = home_hist
                a_off_ppg, a_def_ppg = away_hist
                box_total = 0.5 * (h_off_ppg + a_def_ppg) + 0.5 * (a_off_ppg + h_def_ppg)
                proj_total = 0.35 * proj_total + 0.65 * box_total

            # 3. Rule R-65: Dual-Porous Rushing Defense Total Boost (+1.5 pts)
            home_rush_share = home_inputs.expected_rushing_attempts / max(1.0, home_inputs.pace)
            away_rush_share = away_inputs.expected_rushing_attempts / max(1.0, away_inputs.pace)
            if (
                home_rush_all is not None
                and away_rush_all is not None
                and home_rush_all >= 175.0
                and away_rush_all >= 175.0
                and home_rush_share >= 0.54
                and away_rush_share >= 0.54
            ):
                proj_total += 1.5

            # 4. Rule R-63: Quarantine raw Model 3 when diverging >= 10.0 pts from 50k MC
            mc_proj = mc_totals.get(game_id)
            if mc_proj is not None and abs(raw_model3_total - mc_proj) >= 10.0:
                proj_total = mc_proj
                if quarantined_games is not None:
                    quarantined_games.add(game_id)
            elif abs(raw_model3_total - proj_total) >= 10.0 and quarantined_games is not None:
                quarantined_games.add(game_id)

            totals[game_id] = round(proj_total, 1)
        except Exception:
            continue

    return totals


def _load_latest_elo(conn: sqlite3.Connection) -> dict[str, float]:
    """Load the most recent Elo rating for each team."""
    rows = conn.execute(
        """SELECT team_id, rating
           FROM internal_elo_ratings
           WHERE as_of_utc = (
               SELECT MAX(as_of_utc) FROM internal_elo_ratings
           )"""
    ).fetchall()
    return {
        r[0] if isinstance(r, tuple) else r["team_id"]: r[1]
        if isinstance(r, tuple)
        else r["rating"]
        for r in rows
    }


def _load_latest_ridge(conn: sqlite3.Connection) -> dict[str, float]:
    """Fall back to Ridge power ratings if Elo not available."""
    rows = conn.execute(
        """SELECT team_id, offense + defense AS power_rating
           FROM internal_team_ratings
           WHERE as_of_utc = (
               SELECT MAX(as_of_utc) FROM internal_team_ratings
           )"""
    ).fetchall()
    return {
        r[0] if isinstance(r, tuple) else r["team_id"]: r[1]
        if isinstance(r, tuple)
        else r["power_rating"]
        for r in rows
    }


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def render_mispriced_board(
    date: str,
    candidates: list[MispricedCandidate],
) -> str:
    """Format the mispriced board as a readable terminal table."""
    if not candidates:
        return f"No mispriced opportunities found for {date}."

    lines: list[str] = []
    stamp = SHADOW_STAMP if config.is_shadow_mode() else ""
    header = f"MISPRICED BOARD - {date}"
    if stamp:
        header += f"   [{stamp}]"
    lines.append(header)
    lines.append("")
    lines.append(
        f"{'#':>3} {'market':<10} {'game':<28} {'side':<6} {'line':>7} "
        f"{'proj':>7} {'model%':>7} {'fair%':>7} {'edge':>7} {'tier':<9} "
        f"{'best':>7} {'book':<11} {'bk':>3} {'HR':<4}"
    )
    lines.append("-" * 125)

    for c in candidates:
        game_short = c.game_label[:27]
        hr_str = "YES" if "on_hardrock" in c.flags else "NO"
        lines.append(
            f"{c.rank:>3} {c.market:<10} {game_short:<28} {c.side:<6} "
            f"{c.line:>7.1f} {c.model_projected:>7.1f} "
            f"{c.model_prob * 100:>6.1f}% {c.consensus_fair_prob * 100:>6.1f}% "
            f"{c.edge_pct * 100:>+6.1f}% {c.tier:<9} "
            f"{c.best_price or 0:>7} {(c.best_book or ''):<11} {c.n_books:>3} {hr_str:<4}"
        )

    lines.append("")
    lines.append(f"Total: {len(candidates)} mispriced opportunities detected.")
    if stamp:
        lines.append(stamp)
    return "\n".join(lines)
