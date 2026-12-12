"""Reasoning must use the market readers' paired current primary line."""

from __future__ import annotations

import json

import pytest

from cfb_analytics.ingest import store
from cfb_analytics.reasoning.context import _load_market_lines


@pytest.fixture
def market_conn(conn):
    for team_id in ("home", "away"):
        store.upsert_team(conn, {
            "team_id": team_id, "school": team_id, "alias": team_id, "market": team_id,
        })
    store.upsert_game(conn, {
        "game_id": "context-game", "season": 2026,
        "kickoff_utc": "2026-10-13T00:00:00+00:00", "football_date": "2026-10-12",
        "day_of_week": 0, "home_team_id": "home", "away_team_id": "away",
        "venue_name": None, "network": None, "status": "pregame",
    })
    return conn


def _quote(conn, market, line, side, stamp, *, price=-110, coverage=4, primary=False):
    conn.execute(
        """INSERT INTO market_consensus
           (game_id, market, line, side, as_of_utc, n_books, consensus_price,
            best_price, best_book, hold, anchor, prob_multiplicative, prob_shin,
            prob_power, prob_spread, flags)
           VALUES ('context-game', ?, ?, ?, ?, ?, ?, ?, 'DK', 0.04,
                   'all_books', 0.5, 0.5, 0.5, 0.0, ?)""",
        (market, line, side, stamp, coverage, price, price,
         json.dumps(["source_primary"] if primary else [])),
    )


def test_context_discards_old_coverage_and_extreme_alternate(market_conn):
    early = "2026-10-12T12:00:00+00:00"
    latest = "2026-10-12T17:00:00+00:00"
    for side, line in (("HOME", -4.5), ("AWAY", 4.5)):
        _quote(market_conn, "SPREAD", line, side, early, coverage=30, primary=True)
    # Same capture: both the extreme alternate and old preferred line have
    # broader coverage than the source's current complementary primary pair.
    for side, line in (("HOME", 30.5), ("AWAY", -30.5)):
        _quote(market_conn, "SPREAD", line, side, latest, coverage=20)
    for side, line in (("HOME", -4.5), ("AWAY", 4.5)):
        _quote(market_conn, "SPREAD", line, side, latest, coverage=10)
    for side, line in (("HOME", -2.5), ("AWAY", 2.5)):
        _quote(market_conn, "SPREAD", line, side, latest, coverage=2, primary=True)
    for side in ("OVER", "UNDER"):
        _quote(market_conn, "TOTAL", 44.5, side, latest, primary=True)
    _quote(market_conn, "ML", 0.0, "HOME", latest, price=-145, primary=True)
    _quote(market_conn, "ML", 0.0, "AWAY", latest, price=124, primary=True)

    assert _load_market_lines(market_conn, "context-game") == (-2.5, 44.5, -145, 124)


def test_context_preserves_missing_market_values(market_conn):
    assert _load_market_lines(market_conn, "context-game") == (None, None, None, None)


def test_context_keeps_home_positive_when_away_is_favorite(market_conn):
    stamp = "2026-10-12T17:00:00+00:00"
    _quote(market_conn, "SPREAD", 2.5, "HOME", stamp, primary=True)
    _quote(market_conn, "SPREAD", -2.5, "AWAY", stamp, primary=True)
    assert _load_market_lines(market_conn, "context-game") == (2.5, None, None, None)
