"""Full spread ladders must preserve complement signs and source primary quotes."""
from dataclasses import replace

import pytest

from cfb_analytics.features.build_market import build_market_for_slate
from cfb_analytics.features.current_market import current_primary_market
from cfb_analytics.features.market import build_consensus
from cfb_analytics.features.over_confidence import _home_spread
from cfb_analytics.ingest import store
from cfb_analytics.reporting.slate import build_slate_report
from cfb_analytics.sources.outlier import OddsRow

DATE = "2026-10-14"
CAPTURE = "2026-10-14T15:00:00+00:00"


@pytest.fixture
def seeded(conn):
    for tid in ("home", "away"):
        store.upsert_team(conn, {"team_id": tid, "school": tid, "alias": tid})
    store.upsert_game(conn, {
        "game_id": "g", "season": 2026, "football_date": DATE,
        "kickoff_utc": "2026-10-15T00:00:00+00:00", "day_of_week": 2,
        "home_team_id": "home", "away_team_id": "away", "status": "pregame",
    })
    return conn


def pair(book, home_line, home_price, away_price, *, primary=False, captured=CAPTURE):
    return [OddsRow(
        game_id="g", market_id="spread", market="SPREAD", book=book, side=side,
        line=line, price_american=price, price_decimal=None,
        is_primary=primary, captured_utc=captured,
    ) for side, line, price in (
        ("HOME", home_line, home_price), ("AWAY", -home_line, away_price)
    )]


@pytest.mark.parametrize("reverse", [False, True])
def test_opposite_orientations_are_devigged_and_displayed_separately(seeded, reverse):
    rows = pair("DK", -2.5, -126, 106, primary=True) + pair("DK", 2.5, -185, 155)
    store.insert_odds(seeded, list(reversed(rows)) if reverse else rows)
    build_market_for_slate(seeded, DATE)
    quotes = seeded.execute("SELECT * FROM market_consensus WHERE market='SPREAD'").fetchall()
    assert len(quotes) == 4
    by_side_line = {(r["side"], r["line"]): r for r in quotes}
    assert by_side_line[("HOME", -2.5)]["prob_shin"] < 0.6
    assert by_side_line[("HOME", 2.5)]["prob_shin"] > 0.6
    picked = current_primary_market(seeded, DATE, ("SPREAD",))
    assert {(r["side"], r["line"]) for r in picked} == {("HOME", -2.5), ("AWAY", 2.5)}
    assert sum(r["prob_shin"] for r in picked) == pytest.approx(1.0)


def test_explicit_primary_beats_wider_alternate_and_all_consumers_agree(seeded):
    rows = pair("DK", -2.5, -126, 106, primary=True)
    for book in ("A", "B", "C", "D"):
        rows += pair(book, -4.5, -110, -110)
        rows += pair(book, 30.5, -110, -110)
    store.insert_odds(seeded, rows)
    build_market_for_slate(seeded, DATE)
    assert _home_spread(seeded, "g") == -2.5
    report = build_slate_report(seeded, DATE)
    assert report.rows["SPREAD"][0].lines == {"AWAY": 2.5, "HOME": -2.5}


def test_same_sign_sides_cannot_form_a_spread_consensus(seeded):
    rows = pair("DK", -2.5, -110, -110)
    rows[1] = replace(rows[1], line=-2.5)
    store.insert_odds(seeded, rows)
    build_market_for_slate(seeded, DATE)
    assert current_primary_market(seeded, DATE, ("SPREAD",)) == []
    malformed = [dict(side=r.side, line=r.line, book=r.book, price_american=r.price_american)
                 for r in rows]
    assert build_consensus("g", "SPREAD", malformed, as_of_utc=CAPTURE) is None


def test_pick_em_is_a_complementary_pair(seeded):
    store.insert_odds(seeded, pair("DK", 0.0, -110, -110, primary=True))
    build_market_for_slate(seeded, DATE)
    rows = current_primary_market(seeded, DATE, ("SPREAD",))
    assert len(rows) == 2 and {r["line"] for r in rows} == {0.0}


def test_script_gate_never_falls_back_to_arbitrary_old_raw_rows(seeded):
    store.insert_odds(seeded, pair("DK", 30.5, -110, -110))
    # No built paired market means unknown; an arbitrary raw ladder average is not a spread.
    assert _home_spread(seeded, "g") is None


def seed_legacy_consensus(conn, line, captured=CAPTURE):
    for side, value in (("HOME", line), ("AWAY", -line)):
        conn.execute(
            """INSERT INTO market_consensus
               (game_id, market, line, side, as_of_utc, n_books, anchor,
                prob_shin, prob_multiplicative, hold, flags)
               VALUES ('g', 'SPREAD', ?, ?, ?, 20, 'all_books', .5, .5, .04, '[]')""",
            (value, side, captured),
        )


def test_rebuild_removes_same_capture_obsolete_consensus(seeded):
    seed_legacy_consensus(seeded, -4.5)
    seed_legacy_consensus(seeded, -7.5, captured="2026-10-14T12:00:00+00:00")
    store.insert_odds(seeded, pair("DK", -2.5, -126, 106, primary=True))
    build_market_for_slate(seeded, DATE)
    assert _home_spread(seeded, "g") == -2.5
    lines = {r[0] for r in seeded.execute(
        "SELECT line FROM market_consensus WHERE as_of_utc=?", (CAPTURE,))}
    assert lines == {-2.5, 2.5}
    count = seeded.execute("SELECT COUNT(*) FROM market_consensus WHERE line=-7.5").fetchone()[0]
    assert count == 1


def test_invalid_new_capture_does_not_resurrect_old_primary(seeded):
    seed_legacy_consensus(seeded, -4.5, captured="2026-10-14T12:00:00+00:00")
    seed_legacy_consensus(seeded, -2.5)
    malformed = pair("DK", -2.5, -110, -110)
    malformed[1] = replace(malformed[1], line=-2.5)
    store.insert_odds(seeded, malformed)
    build_market_for_slate(seeded, DATE)
    assert current_primary_market(seeded, DATE, ("SPREAD",)) == []


def test_rebuild_rolls_back_deleted_consensus_if_write_fails(seeded, monkeypatch):
    from cfb_analytics.features import build_market

    seed_legacy_consensus(seeded, -4.5)
    store.insert_odds(seeded, pair("DK", -2.5, -126, 106, primary=True))

    def fail(*args):
        raise RuntimeError("write failed")

    monkeypatch.setattr(build_market, "_write_consensus", fail)
    with pytest.raises(RuntimeError, match="write failed"):
        build_market_for_slate(seeded, DATE)
    assert {r[0] for r in seeded.execute("SELECT line FROM market_consensus")} == {-4.5, 4.5}
