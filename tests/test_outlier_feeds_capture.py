"""Shadow capture of the Outlier feeds the NCAAF pipeline did not read.

The invariant is that nothing here reaches a model, the OVER board or the gate: the capture
is recorded beside the slate report and read by a person, until a calibration earns it a
gate. These tests cover failure isolation, the join key, and the "best offer" rule.
"""

import json
from typing import Any

from cfb_analytics.ingest.outlier_feeds import (
    SHADOW_VERSION,
    build_slate_shadow,
    fetch_outlier_feeds,
    line_of,
)

EV_ROW = {
    "outcomeId": "o-ml", "eventId": "E1", "leagueId": "NCAAFB", "marketType": "GAMELINE",
    "proposition": "MONEYLINE", "position": "AWAY", "outcomeLabel": "TOL",
    "calculatedEV": {"SHIN": {"ev": 0.013, "kelly": 0.036, "noVigOdds": {"american": "-289"}},
                     "ADDITIVE": {"ev": 0.011}},
    "odds": {"american": "-275"}, "vig": 0.03,
    "books": {"FANDUEL": {"american": "-275"}},
}
SPREAD_ROW = {
    "outcomeId": "o-sp", "eventId": "E1", "leagueId": "NCAAFB", "marketType": "GAMELINE",
    "proposition": "SPREAD", "position": "HOME", "lineLabel": "+14.5", "outcomeLabel": "UCLA",
    "calculatedEV": {"SHIN": {"ev": 0.02}}, "odds": {"american": "-105"},
}
INSIGHT_TEAM = {
    "insightId": "i1", "eventId": "E1", "marketType": "GAMELINE", "proposition": "SPREAD",
    "position": "HOME", "line": 14.5, "marketOutcomeId": "o-sp", "subjectType": "TEAM",
    "text": "Indiana is 2-4 ATS as a favorite", "hitRate": 0.33,
    "splits": [{"splitType": "FAVORITE"}],
}
INSIGHT_PLAYER = {
    "insightId": "i2", "eventId": "E1", "marketType": "PLAYER_PROP", "proposition": "RUSHING_YARDS",
    "marketOutcomeId": "o-pl", "subjectType": "PLAYER", "text": "a player trend",
}
MATCHUP = {"eventId": "E1", "teamComparison": {"overall": {"home": [], "away": []}}}
ARB = {"id": "a1", "percent": 0.0186, "eventId": "E1", "leagueId": "NCAAFB",
       "marketType": "GAMELINE", "proposition": "SPREAD",
       "bets": [{"outcomeId": "o-sp", "book": "A"}, {"outcomeId": "o-x", "book": "B"}]}


class _Client:
    def __init__(self, **over: Any) -> None:
        self.over = over

    def _get(self, name: str, default: Any) -> Any:
        value = self.over.get(name, default)
        if isinstance(value, Exception):
            raise value
        return value

    def fetch_popular_bets(self) -> Any:
        return self._get("popular", {"content": {"bets": []}})

    def fetch_positive_ev(self, **_: Any) -> Any:
        return self._get("ev", {"opportunities": [EV_ROW, SPREAD_ROW]})

    def fetch_arbitrage(self) -> Any:
        return self._get("arb", {"opportunities": [ARB]})

    def fetch_event_insights(self, event_id: str) -> Any:
        return self._get("insights", [INSIGHT_TEAM, INSIGHT_PLAYER])

    def fetch_event_matchup(self, event_id: str) -> Any:
        return self._get("matchup", MATCHUP)


def test_line_of_reads_signed_labels_and_numbers():
    assert line_of({"lineLabel": "+14.5"}) == 14.5
    assert line_of({"lineLabel": "40.5"}) == 40.5
    assert line_of({"line": -3}) == -3.0
    assert line_of({"proposition": "MONEYLINE"}) is None


def test_every_feed_gets_a_receipt_and_rows_are_indexed():
    capture = fetch_outlier_feeds(_Client(), ["E1"])

    assert {r.feed: r.status for r in capture.receipts} == {
        "popular": "EMPTY", "ev": "OK", "arbitrage": "OK", "insights": "OK", "matchup": "OK",
    }
    assert set(capture.ev) == {"o-ml", "o-sp"}


def test_one_failing_feed_never_blocks_the_others():
    capture = fetch_outlier_feeds(
        _Client(ev=RuntimeError("502"), matchup=ValueError("x")), ["E1"]
    )
    status = {r.feed: r.status for r in capture.receipts}

    assert status["ev"] == "FAILED" and status["matchup"] == "FAILED"
    assert status["arbitrage"] == "OK" and status["insights"] == "OK"
    assert capture.ev == {}


def test_a_client_missing_a_fetcher_degrades_to_failed_not_a_crash():
    class Bare:
        pass

    capture = fetch_outlier_feeds(Bare(), ["E1"])

    assert {r.status for r in capture.receipts} == {"FAILED"}


def test_ev_keeps_the_best_shin_offer_per_outcome():
    worse = {**EV_ROW, "calculatedEV": {"SHIN": {"ev": 0.001}}, "odds": {"american": "-300"}}
    better = {**EV_ROW, "calculatedEV": {"SHIN": {"ev": 0.05}}, "odds": {"american": "-250"}}
    capture = fetch_outlier_feeds(_Client(ev={"opportunities": [worse, better, worse]}), ["E1"])

    row = capture.ev["o-ml"]
    assert row["shin_ev"] == 0.05 and row["bet_american"] == "-250" and row["n_offers"] == 3


def test_slate_shadow_joins_by_event_proposition_position_line_and_drops_player_rows():
    capture = fetch_outlier_feeds(_Client(), ["E1"])

    shadow = build_slate_shadow(capture, {"E1": "cfbd:9"}, slate_date="2026-12-05")
    game = shadow["games"][0]

    assert shadow["shadow_version"] == SHADOW_VERSION and shadow["applied"] is False
    assert game["game_id"] == "cfbd:9" and game["outlier_event_id"] == "E1"
    by_key = {(p["proposition"], p["position"], p["line"]): p for p in game["lines"]}
    spread = by_key[("SPREAD", "HOME", 14.5)]
    assert spread["ev"]["shin_ev"] == 0.02
    assert spread["insight"]["text"] == "Indiana is 2-4 ATS as a favorite"
    assert spread["arbitrage"]["percent"] == 0.0186
    assert by_key[("MONEYLINE", "AWAY", None)]["ev"]["shin_ev"] == 0.013
    assert game["matchup"] == MATCHUP
    assert shadow["audit"]["player_insights_dropped"] == 1


def test_rows_for_events_off_the_slate_are_counted_not_joined():
    capture = fetch_outlier_feeds(_Client(), ["E1"])

    shadow = build_slate_shadow(capture, {"E9": "cfbd:1"}, slate_date="2026-12-05")

    assert shadow["games"][0]["lines"] == []
    assert shadow["audit"]["ev_rows_not_on_slate"] == 2


def test_events_that_did_not_resolve_to_a_canonical_game_are_counted_not_guessed():
    capture = fetch_outlier_feeds(_Client(), ["E1", "E2"])

    shadow = build_slate_shadow(
        capture, {"E1": "cfbd:9"}, slate_date="2026-12-05", unresolved_events=["E2"]
    )

    assert [g["outlier_event_id"] for g in shadow["games"]] == ["E1"]
    assert shadow["audit"]["unresolved_events"] == ["E2"]


def test_shadow_is_json_serialisable_and_empty_capture_still_reports():
    capture = fetch_outlier_feeds(_Client(ev={}, arb={}, insights=[], matchup={}), ["E1"])

    shadow = build_slate_shadow(capture, {"E1": "cfbd:9"}, slate_date="2026-12-05")

    json.dumps(shadow)
    assert shadow["games"][0]["lines"] == []
