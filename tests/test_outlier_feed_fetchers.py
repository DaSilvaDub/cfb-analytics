"""NCAAF client fetchers for the Outlier feeds the pipeline did not read yet.

Popular, EV+, Arbitrage, event insights and event matchup. Each one is read-only; none of
them is consumed by a model (see ``cfb_analytics/ingest/outlier_feeds.py``).
"""

from typing import Any

import pytest

from cfb_analytics.sources.outlier import DEVIG_METHODS, OutlierClient


class _Http:
    def __init__(self, responses: dict[str, Any]) -> None:
        self.responses = responses
        self.calls: list[str] = []

    def get_json(self, url: str) -> dict[str, Any]:
        self.calls.append(url)
        for fragment, payload in self.responses.items():
            if fragment in url:
                return payload  # type: ignore[no-any-return]
        raise AssertionError(f"unexpected url {url}")


def _client(responses: dict[str, Any]) -> tuple[OutlierClient, _Http]:
    http = _Http(responses)
    return OutlierClient(http=http), http


def test_popular_bets_uses_the_league_path_and_returns_the_payload_unchanged():
    payload = {"etag": "e", "content": {"bets": [{"outcomeId": "o1"}]}}
    client, http = _client({"/popularBets": payload})

    assert client.fetch_popular_bets() == payload
    assert http.calls == ["/sportsdata/leagues/NCAAFB/popularBets"]


def test_positive_ev_filters_to_ncaafb_after_the_fetch():
    rows = [{"leagueId": "NFL", "outcomeId": "n"}, {"leagueId": "NCAAFB", "outcomeId": "c"}]
    client, http = _client({"/positiveEV": {"opportunities": rows, "etag": "x"}})

    result = client.fetch_positive_ev(req_books=["ps3838"], weights=[50], min_books=1)

    assert [r["outcomeId"] for r in result["opportunities"]] == ["c"]
    assert result["etag"] == "x"
    assert http.calls == [
        "/sportsdata/marketOpportunities/positiveEV?reqBooks=PS3838&weights=50&minBooks=1"
    ]


def test_positive_ev_league_none_keeps_every_league():
    rows = [{"leagueId": "NFL"}, {"leagueId": "NCAAFB"}]
    client, _ = _client({"/positiveEV": {"opportunities": rows}})

    assert len(client.fetch_positive_ev(league=None)["opportunities"]) == 2


@pytest.mark.parametrize(
    "kwargs",
    [
        {"weights": [50]},
        {"req_books": ["A", "B"], "weights": [50]},
        {"req_books": ["A"], "weights": [0]},
        {"req_books": []},
        {"min_books": 0},
        {"devig_method": "bogus"},
    ],
)
def test_positive_ev_rejects_bad_params_before_any_request(kwargs):
    client, http = _client({})

    with pytest.raises(ValueError):
        client.fetch_positive_ev(**kwargs)
    assert http.calls == []


def test_devig_methods_are_the_seven_the_server_accepts():
    assert {
        "MULTIPLICATIVE", "ADDITIVE", "POWER", "SHIN", "PROBIT", "WORSTCASE", "AVERAGE",
    } == DEVIG_METHODS


def test_arbitrage_filters_to_ncaafb_and_none_keeps_all():
    rows = [{"leagueId": "NHL"}, {"leagueId": "NCAAFB", "percent": 1.2}]
    client, http = _client({"/arbitrage": {"opportunities": rows}})

    assert client.fetch_arbitrage()["opportunities"] == [rows[1]]
    assert len(client.fetch_arbitrage(league=None)["opportunities"]) == 2
    assert http.calls[0] == "/sportsdata/marketOpportunities/arbitrage"


def test_event_insights_returns_the_rows_and_matchup_the_dict():
    client, http = _client(
        {"/insights": {"insights": [{"marketOutcomeId": "o"}, "junk"]},
         "/matchup": {"home": {"x": 1}}}
    )

    assert client.fetch_event_insights("e 1") == [{"marketOutcomeId": "o"}]
    assert client.fetch_event_matchup("e 1") == {"home": {"x": 1}}
    assert http.calls == [
        "/sportsdata/events/e%201/insights",
        "/sportsdata/events/e%201/matchup",
    ]


def test_missing_collections_read_as_empty():
    client, _ = _client({"/insights": {}, "/positiveEV": {}, "/arbitrage": {}})

    assert client.fetch_event_insights("e") == []
    assert client.fetch_positive_ev()["opportunities"] == []
    assert client.fetch_arbitrage()["opportunities"] == []
