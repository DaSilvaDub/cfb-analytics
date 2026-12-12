"""The *current* market for a slate: one capture, one primary line per game.

``odds_snapshots`` and ``market_consensus`` are append-only, so every capture
and every alternate line a book has ever posted stays in the store. That is
right for the backtest and wrong for a report. Two failure modes this module
exists to prevent:

1. **Stale line groups.** Selecting "the latest row per (game, market, line,
   side)" resurrects a line that was posted at 9am and pulled at noon: its
   newest row is still the 9am one. Current means "present in the newest
   capture of that game's market", never "newest row of that line".
2. **Alternate-line clutter.** A capture carries a primary line plus a ladder
   of alternates. They are real prices, but a slate report wants the primary
   line: prefer the paired source-primary quote, then coverage and balance.

Readers (``board``, ``mispriced``, ``slate-report``) go through here so they
cannot each drift into their own definition of "current".
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from cfb_analytics.features.market import FLAG_SOURCE_PRIMARY, spread_home_line

GAME_MARKETS: tuple[str, ...] = ("ML", "SPREAD", "TOTAL")

# Kept for the row-oriented readers in CLI diagnostics and mispriced scans.
LATEST_CAPTURE_SQL = """c.as_of_utc = (
               SELECT MAX(m.as_of_utc) FROM market_consensus m
               WHERE m.game_id = c.game_id AND m.market = c.market
                 AND m.as_of_utc < g.kickoff_utc
                 AND m.as_of_utc >= COALESCE((
                     SELECT MAX(o.captured_utc) FROM odds_snapshots o
                     WHERE o.game_id = c.game_id AND o.market = c.market
                       AND o.price_american IS NOT NULL
                       AND o.captured_utc < g.kickoff_utc
                 ), m.as_of_utc)
             )"""

def current_consensus(
    conn: sqlite3.Connection,
    slate_date: str,
    markets: Sequence[str] = GAME_MARKETS,
    *,
    game_id: str | None = None,
    as_of_utc: str | None = None,
) -> list[dict[str, Any]]:
    """Every consensus row from the newest capture of each (game, market)."""
    if not markets:
        return []
    placeholders = ",".join("?" for _ in markets)
    as_of_filter = ""
    if as_of_utc is not None:
        as_of_filter = " AND captured_utc <= ?"
    rows = conn.execute(
        f"""WITH target_games AS (
                SELECT game_id, kickoff_utc FROM games
                WHERE football_date = ?
                  {"AND game_id = ?" if game_id is not None else ""}
            ),
            latest_odds AS (
                SELECT o.game_id, o.market, MAX(o.captured_utc) AS captured_utc
                FROM odds_snapshots o
                JOIN target_games g ON g.game_id = o.game_id
                WHERE o.market IN ({placeholders})
                  AND o.price_american IS NOT NULL
                  AND o.captured_utc < g.kickoff_utc
                  {as_of_filter}
                GROUP BY o.game_id, o.market
            ),
            latest_consensus AS (
                SELECT c.game_id, c.market, MAX(c.as_of_utc) AS as_of_utc
                FROM market_consensus c
                JOIN target_games g ON g.game_id = c.game_id
                LEFT JOIN latest_odds o ON o.game_id = c.game_id AND o.market = c.market
                WHERE c.market IN ({placeholders})
                  AND c.as_of_utc < g.kickoff_utc
                  {"AND c.as_of_utc <= ?" if as_of_utc is not None else ""}
                  AND (o.captured_utc IS NULL OR c.as_of_utc >= o.captured_utc)
                GROUP BY c.game_id, c.market
            )
            SELECT g.game_id, g.kickoff_utc,
                   ht.alias AS home, at.alias AS away,
                   g.home_team_id, g.away_team_id,
                   c.market, c.line, c.side, c.as_of_utc,
                   c.consensus_price, c.best_price, c.best_book,
                   c.prob_shin, c.prob_multiplicative, c.prob_power,
                   c.prob_spread, c.hold, c.n_books, c.anchor, c.flags
            FROM market_consensus c
            JOIN games g ON g.game_id = c.game_id
            JOIN latest_consensus lc ON lc.game_id = c.game_id
                AND lc.market = c.market AND lc.as_of_utc = c.as_of_utc
            JOIN teams ht ON ht.team_id = g.home_team_id
            JOIN teams at ON at.team_id = g.away_team_id
            WHERE g.football_date = ? AND c.market IN ({placeholders})
              {"AND g.game_id = ?" if game_id is not None else ""}
            ORDER BY g.kickoff_utc, g.game_id, c.market, c.line, c.side""",
        [slate_date, *([game_id] if game_id is not None else []), *markets,
         *([as_of_utc] if as_of_utc is not None else []), *markets,
         *([as_of_utc] if as_of_utc is not None else []), slate_date,
         *markets, *([game_id] if game_id is not None else [])],
    ).fetchall()
    return [dict(row) for row in rows]


def fair_prob(row: Mapping[str, Any]) -> float | None:
    """Shin first, multiplicative as the fallback - the house devig order."""
    value = row.get("prob_shin")
    if value is None:
        value = row.get("prob_multiplicative")
    return float(value) if value is not None else None


def _line_key(row: Mapping[str, Any]) -> float | None:
    # A spread pair shares a home-equivalent sign as well as an absolute magnitude.
    if row["market"] == "SPREAD":
        return spread_home_line(row)
    line = row.get("line")
    return float(line) if line is not None else 0.0


def primary_lines(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Keep only the primary line of each (game, market).

    Only complete complementary pairs qualify. Prefer explicit paired source-primary
    evidence, then the thinner side's book coverage, balanced pricing and lower hold.
    Missing source metadata retains the coverage/balance fallback.
    """
    groups: dict[tuple[str, str], dict[float | None, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    order: list[tuple[str, str]] = []
    for row in rows:
        key = (str(row["game_id"]), str(row["market"]))
        if key not in groups:
            order.append(key)
        groups[key][_line_key(row)].append(dict(row))

    selected: list[dict[str, Any]] = []
    for key in order:
        by_line = groups[key]
        expected = {"OVER", "UNDER"} if key[1] == "TOTAL" else {"HOME", "AWAY"}
        paired = [group for line, group in by_line.items()
                  if line is not None and len(group) == 2
                  and {str(r.get("side") or "").upper() for r in group} == expected]
        if not paired:
            continue
        best = max(paired, key=_primary_score)
        selected.extend(sorted(best, key=lambda r: str(r.get("side") or "")))
    return selected


def _primary_score(group: list[dict[str, Any]]) -> tuple[int, int, float, float]:
    coverage = min(int(r.get("n_books") or 0) for r in group)
    probs = [p for p in (fair_prob(r) for r in group) if p is not None]
    balance = -min((abs(p - 0.5) for p in probs), default=0.5)
    hold = -float(group[0].get("hold") or 0.0)
    primary = all(FLAG_SOURCE_PRIMARY in _flags(r) for r in group)
    return (int(primary), coverage, balance, hold)


def _flags(row: Mapping[str, Any]) -> list[str]:
    value = row.get("flags") or []
    return json.loads(value) if isinstance(value, str) else list(value)


def current_primary_market(
    conn: sqlite3.Connection,
    slate_date: str,
    markets: Sequence[str] = GAME_MARKETS,
) -> list[dict[str, Any]]:
    """The slate's current market, reduced to one line per (game, market)."""
    return primary_lines(current_consensus(conn, slate_date, markets))


def current_primary_market_for_game(
    conn: sqlite3.Connection,
    game_id: str,
    *,
    as_of_utc: str | None = None,
    markets: Sequence[str] = GAME_MARKETS,
) -> list[dict[str, Any]]:
    """Use the same paired primary capture for reports, governance and script gates."""
    game = conn.execute(
        "SELECT football_date FROM games WHERE game_id = ?", (game_id,)
    ).fetchone()
    if game is None:
        return []
    return primary_lines(current_consensus(
        conn, game["football_date"], markets, game_id=game_id, as_of_utc=as_of_utc,
    ))


__all__ = [
    "GAME_MARKETS",
    "LATEST_CAPTURE_SQL",
    "current_consensus",
    "current_primary_market",
    "current_primary_market_for_game",
    "fair_prob",
    "primary_lines",
]
