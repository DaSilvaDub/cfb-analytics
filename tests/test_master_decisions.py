from datetime import UTC, datetime

from test_master_reports_audit import _sample_game

from cfb_analytics.reporting.master_decisions import VERSION, decide
from cfb_analytics.reporting.master_reports import render_ncaa_master_daily_report


def test_live_moneyline_and_holds():
    now = datetime(2026, 12, 5, 15, tzinfo=UTC)
    game = _sample_game(att_share=0.92)
    game.update(
        game_id="g1",
        football_date="2026-12-05",
        kickoff_utc="2026-12-05T17:00:00Z",
        weather_note="Indoor",
    )
    game["model"].update(margin_iqr=18, total_iqr=19)
    for side in ("home_profile", "away_profile"):
        game[side]["qbs"] = [
            dict(player_id=side, att_share=0.92, avg_qbr=75, last_game_stat="QBR=78.0")
        ]
    ev = dict(
        market="ML",
        side="HOME",
        line=0,
        best_book="NOVIG",
        best_price=150,
        n_books=3,
        model_prob=0.45,
        consensus_fair_prob=0.4,
        be_prob=0.4,
        edge_prob=0.05,
        ev_roi=0.125,
        push_prob=0,
        quote_captured_utc="2026-12-05T14:57:00Z",
        quote_source="outlier",
        grok_rules=[dict(rule="RULE_D", action="APPROVE")],
    )
    game["market_evals"] = [ev]
    payload = dict(
        games=[game],
        base_date="2026-12-05",
        live_run=True,
        publication_held=False,
        model_version=VERSION,
        master_validation=dict(
            model_version=VERSION,
            market="ML",
            qualified=True,
            checks={},
            settled_games=2000,
            seasons=[2023, 2024, 2025],
        ),
    )
    decide(payload, now)
    assert ev["actionable"] and ev["stake_units"] == 1, ev["execution_rejections"]
    report = render_ncaa_master_daily_report(
        slate_date=payload["base_date"], sim_payload=payload, matchup_rows=[], matchup_filenames=[]
    )
    assert "1.00u recommended" in report and "NO BET" not in report
    for key, bad in [
        ("live_run", False),
        ("publication_held", True),
        ("base_date", "2026-12-06"),
        ("model_version", "wrong"),
    ]:
        decide(dict(payload, **{key: bad}), now)
        assert not ev["actionable"] and ev["stake_units"] == 0
    ev["live_verified"] = True
    ev["quote_captured_utc"] = "2026-12-05T11:00:00Z"
    decide(payload, now)
    assert not ev["actionable"]
