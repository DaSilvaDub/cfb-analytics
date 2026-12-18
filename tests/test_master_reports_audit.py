"Tests for Master Reports governance vetoes (R-61/R-63/R-64), dedup, and nightly audit filtering."

from __future__ import annotations

from cfb_analytics.reporting.master_reports import (
    _evaluate_governance_vetoes,
    render_ncaa_matchup_master_markdown,
)
from scripts.run_master_v2_pipeline import load_asof_cfbd_ratings
from scripts.run_nightly_audit import _split_and_grade_market_evals
from tests.conftest import seed_canonical_team


def _sample_game(
    *, last_stat: str = "W11: 11/24, 90 yds, 0 TD, 2 INT, QBR=4.2", att_share: float = 0.75
) -> dict:
    return {
        "game_id": "cfbd:401862830",
        "football_date": "2026-11-19",
        "kickoff_utc": "2026-11-20T00:30:00+00:00",
        "home_name": "Temple",
        "away_name": "Rice",
        "home_profile": {
            "record": "2-8",
            "games_played": 10,
            "rush_ypg": 150.0,
            "def_rush_ypg": 206.6,
            "qbs": [
                {
                    "name": "Ajani Sheppard",
                    "att_share": att_share,
                    "avg_qbr": 42.3,
                    "last_game_stat": last_stat,
                }
            ],
        },
        "away_profile": {
            "record": "4-6",
            "games_played": 10,
            "rush_ypg": 266.3,
            "def_rush_ypg": 175.9,
            "qbs": [],
        },
        "market": {"signed_home_spread": -2.5, "primary_total_line": 51.5},
        "model": {
            "exp_home_pts": 29.3,
            "exp_away_pts": 24.3,
            "proj_spread_home": -5.0,
            "proj_total": 53.6,
            "model_3_total": 40.29,
            "win_prob_home": 0.6292,
            "win_prob_away": 0.3708,
            "key_3_pct": 6.60,
            "key_7_pct": 7.52,
            "key_10_pct": 5.20,
            "key_14_pct": 4.88,
            "ot_pct": 3.51,
            "r33_parity_flag": False,
            "raw_spread_diff": 4.74,
        },
        "hardrock_primary_props": [
            {
                "book": "HARDROCK",
                "team_id": "cfbd:242",
                "market": "team_receiving_yards",
                "line": 113.5,
                "side": "OVER",
                "price_american": -115,
                "captured_utc": "2026-11-19T12:00:00+00:00",
            },
            {
                "book": "HARDROCK_R",
                "team_id": "cfbd:242",
                "market": "team_receiving_yards",
                "line": 113.5,
                "side": "OVER",
                "price_american": -115,
                "captured_utc": "2026-11-19T12:00:00+00:00",
            },
            {
                "book": "HARDROCK",
                "team_id": "cfbd:242",
                "market": "team_receiving_yards",
                "line": 114.5,
                "side": "OVER",
                "price_american": -115,
                "captured_utc": "2026-11-19T22:00:00+00:00",
            },
        ],
    }


def test_r64_vetoes_moderate_favorite_with_low_last_qbr_qb1() -> None:
    game = _sample_game(last_stat="W11: 11/24, 90 yds, 0 TD, 2 INT, QBR=4.2", att_share=0.75)
    ev = {
        "market": "SPREAD",
        "side": "HOME",
        "team": "Temple",
        "line": -4.5,
        "best_price": -110,
        "model_prob": 0.59,
        "edge_prob": 0.06,
        "ev_roi": 0.12,
    }
    vetoes = _evaluate_governance_vetoes(game, ev)
    assert any("R-64 Broken-QB1 Favorite Veto" in v for v in vetoes)


def test_r61_blowout_ground_script_exempts_clean_low_volume_win() -> None:
    game = _sample_game(last_stat="W11: 5/14, 48 yds, 1 TD, 0 INT, QBR=6.2", att_share=0.80)
    game["home_profile"]["rush_ypg"] = 195.0
    game["away_profile"]["def_rush_ypg"] = 180.0
    ev = {
        "market": "SPREAD",
        "side": "HOME",
        "team": "Temple",
        "line": -4.5,
        "best_price": -110,
        "model_prob": 0.59,
        "edge_prob": 0.06,
        "ev_roi": 0.12,
    }
    vetoes = _evaluate_governance_vetoes(game, ev)
    assert not any("R-64" in v for v in vetoes)


def test_r63_model3_divergence_triggers_total_veto() -> None:
    game = _sample_game()
    ev = {
        "market": "TOTAL",
        "side": "OVER",
        "line": 50.5,
        "best_price": -105,
        "edge_prob": 0.04,
        "ev_roi": 0.08,
    }
    vetoes = _evaluate_governance_vetoes(game, ev)
    assert any("Model 3 Divergence" in v for v in vetoes)


def test_matchup_master_renders_key_numbers_and_dedups_hardrock_props() -> None:
    game = _sample_game()
    md = render_ncaa_matchup_master_markdown(game=game, away_abbr="RICE", home_abbr="TEM")
    assert "(6.6% at 3, 7.5% at 7)" in md
    assert "| `cfbd:242` | `team_receiving_yards` | 114.5 | OVER | -115 |" in md
    assert "113.5" not in md


def test_nightly_audit_separates_vetoed_candidates_from_qualifying() -> None:
    game = _sample_game()
    game["market_evals"] = [
        {
            "market": "ML",
            "side": "HOME",
            "team": "Temple",
            "line": 0.0,
            "best_price": -130,
            "best_book": "PROPHETX",
            "model_prob": 0.6292,
            "edge_prob": 0.0639,
            "ev_roi": 0.1131,
        },
        {
            "market": "TOTAL",
            "side": "OVER",
            "team": "Rice @ Temple",
            "line": 49.5,
            "best_price": -105,
            "best_book": "NOVIG",
            "model_prob": 0.56,
            "edge_prob": 0.04,
            "ev_roi": 0.08,
        },
    ]
    game["model"]["model_3_total"] = 51.0
    qualifying, vetoed = _split_and_grade_market_evals(
        game, completed=True, h_pts=27, a_pts=31, actual_total=58
    )
    assert len(qualifying) == 1
    assert qualifying[0]["market"] == "TOTAL"
    assert qualifying[0]["outcome"] == "WIN"
    assert len(vetoed) == 1
    assert vetoed[0]["market"] == "ML"
    assert vetoed[0]["outcome"] == "LOSS"
    assert vetoed[0]["veto_reasons"]


def test_load_asof_cfbd_ratings_excludes_future_week_15_leakage(conn) -> None:
    tem_id = seed_canonical_team(conn, 218, "Temple", "TEM")
    conn.executemany(
        """INSERT INTO team_ratings
           (snapshot_id, season, period, week, season_type, team_id, source, snapshot_scope,
            provenance_mode, as_of_utc, ingested_utc, rating)
           VALUES (?, 2026, ?, ?, 'regular', ?, 'elo_cfbd', 'weekly', 'reconstructed', ?, ?, ?)""",
        [
            (
                "s_w11_old",
                "regular:week:11",
                11,
                tem_id,
                "2026-11-16T04:59:00+00:00",
                "2026-09-26T14:50:23+00:00",
                1329.0,
            ),
            (
                "s_w11_new",
                "regular:week:11",
                11,
                tem_id,
                "2026-11-16T18:00:00+00:00",
                "2026-11-16T06:49:01+00:00",
                1234.0,
            ),
            (
                "s_w15_fut",
                "regular:week:15",
                15,
                tem_id,
                "2026-12-13T20:00:00+00:00",
                "2026-09-26T14:50:24+00:00",
                1329.0,
            ),
        ],
    )
    conn.commit()
    loaded = load_asof_cfbd_ratings(conn.cursor(), "2026-11-19T23:59:59+00:00")
    assert loaded[tem_id]["week"] == 11
    assert loaded[tem_id]["rating"] == 1234.0


def test_r67_is_pre_kickoff_timestamp_blocks_post_kickoff_quotes() -> None:
    from cfb_analytics.reporting.master_reports import is_pre_kickoff_timestamp

    kickoff = "2026-11-21T19:00:00+00:00"
    assert is_pre_kickoff_timestamp("2026-11-21T16:45:36+00:00", kickoff) is True
    assert is_pre_kickoff_timestamp("2026-11-21T19:00:00+00:00", kickoff) is True
    assert is_pre_kickoff_timestamp("2026-11-21T22:07:16+00:00", kickoff) is False
    assert is_pre_kickoff_timestamp("2026-11-21T22:07:16+00:00", "2026-11-21T00:00:00Z") is False
    assert is_pre_kickoff_timestamp("2026-11-21T00:00:00+00:00", "2026-11-21T00:00:00Z") is True


def test_r69_longshot_moneyline_veto_blocks_300_plus_dogs() -> None:
    game = _sample_game()
    game["away_profile"]["qbs"] = [
        {
            "name": "Healthy Starter",
            "att_share": 0.95,
            "avg_qbr": 72.0,
            "last_game_stat": "W11: 20/28, 250 yds, 2 TD, 0 INT, QBR=75.0",
        }
    ]
    ev_longshot = {
        "market": "ML",
        "side": "AWAY",
        "team": "Rice",
        "line": 0.0,
        "best_price": 325,
        "best_book": "PROPHETX",
        "model_prob": 0.335,
        "edge_prob": 0.0997,
        "ev_roi": 0.4238,
    }
    vetoes_long = _evaluate_governance_vetoes(game, ev_longshot)
    assert any("R-69 Longshot ML Tail-Compression Veto" in v for v in vetoes_long)

    ev_mid = dict(ev_longshot, best_price=240)
    vetoes_mid = _evaluate_governance_vetoes(game, ev_mid)
    assert not any("R-69" in v for v in vetoes_mid)


def test_r70_persist_over_board_resequences_unique_ranks_across_frozen_waves(conn) -> None:
    from cfb_analytics.features.over_confidence import persist_over_board

    neb_id = seed_canonical_team(conn, 158, "Nebraska", "NEB")
    osu_id = seed_canonical_team(conn, 194, "Ohio State", "OSU")
    wash_id = seed_canonical_team(conn, 264, "Washington", "WASH")
    iu_id = seed_canonical_team(conn, 84, "Indiana", "IU")
    conn.executemany(
        "INSERT INTO games\n"
        "           (game_id, season, week, season_type, kickoff_utc, "
        "home_team_id, away_team_id,\n"
        "            status, completed, source, ingested_utc, football_date)\n"
        "           VALUES (?, 2026, 13, 'regular', ?, ?, ?, 'scheduled', "
        "0, 'cfbd', '2026-11-21T10:00:00+00:00', '2026-11-21')",
        [
            ("cfbd:early1", "2026-11-21T17:00:00+00:00", neb_id, osu_id),
            ("cfbd:late1", "2026-11-21T20:30:00+00:00", wash_id, iu_id),
        ],
    )
    early_row = {
        "rank": 1,
        "game_id": "cfbd:early1",
        "market": "team_receiving_yards",
        "pick": "NEB rec",
        "team_id": neb_id,
        "side": "OVER",
        "line": 185.5,
        "projected": 211.0,
        "over_prob": 0.767,
        "confidence": 8.4,
        "tier": "HIGH",
        "family": "team_rec",
        "kickoff_utc": "2026-11-21T17:00:00+00:00",
        "kickoff_et": "12:00 p.m.",
        "game_label": "Ohio State at Nebraska",
        "flags": ["ap_top_25", "on_hardrock"],
        "inclusion_reasons": ["ap_top_25"],
        "line_source": "outlier_book_snapshot",
        "source_book": "HARDROCK",
        "source_price_american": -115,
        "quote_captured_utc": "2026-11-21T16:38:04+00:00",
        "evidence_json": "{}",
    }
    late_row = dict(
        early_row,
        rank=1,
        game_id="cfbd:late1",
        pick="WASH rec",
        team_id=wash_id,
        over_prob=0.840,
        confidence=9.2,
        kickoff_utc="2026-11-21T20:30:00+00:00",
        kickoff_et="3:30 p.m.",
        game_label="Indiana at Washington",
    )
    persist_over_board(conn, "2026-11-21", [early_row], as_of_utc="2026-11-21T16:45:48+00:00")
    persist_over_board(
        conn, "2026-11-21", [early_row, late_row], as_of_utc="2026-11-21T17:09:58+00:00"
    )
    rows = conn.execute(
        "SELECT rank, game_id, pick, published_utc FROM over_board_snapshots "
        "WHERE slate_date='2026-11-21' ORDER BY rank ASC"
    ).fetchall()
    assert [r["rank"] for r in rows] == [1, 2]
    assert rows[0]["pick"] == "WASH rec"
    assert rows[1]["pick"] == "NEB rec"
    assert rows[1]["published_utc"] == "2026-11-21T16:45:48+00:00"


def test_master_ridge_margin_and_freezing_weather() -> None:
    from cfb_analytics.models.ridge import TeamRating, matchup_margin
    from scripts.run_master_v2_pipeline import scoring_weather_adjustment

    home = TeamRating(5.0, 4.0, 10)
    away = TeamRating(3.0, -2.0, 10)
    assert matchup_margin(home, away, 2.5) == 10.5
    assert scoring_weather_adjustment({"temp_c": 0.0})[0] == 0.95
    assert scoring_weather_adjustment({"temp_c": 0.0, "is_indoor": 1})[0] == 1.0
    assert scoring_weather_adjustment({"temp_c": -4.0, "precip_mm": 3.0})[0] == 0.90


def test_shadow_candidate_cannot_be_graded_as_actionable() -> None:
    game = _sample_game()
    game["market_evals"] = [
        {
            "market": "SPREAD",
            "side": "AWAY",
            "line": 4.5,
            "ev_roi": 0.10,
            "edge_prob": 0.07,
            "best_price": -110,
            "actionable": False,
            "grok_rules": [{"rule": "RULE_D", "action": "VETO", "reason": "Test veto"}],
        }
    ]
    qualified, vetoed = _split_and_grade_market_evals(
        game,
        completed=True,
        h_pts=21,
        a_pts=20,
        actual_total=41,
    )
    assert not qualified
    assert vetoed[0]["outcome"] == "WIN"
    assert any("RULE_D VETO" in reason for reason in vetoed[0]["veto_reasons"])


def test_master_digest_keeps_dark_day_and_forward_games_distinct() -> None:
    from cfb_analytics.reporting.master_reports import render_ncaa_master_daily_report

    game = _sample_game()
    report = render_ncaa_master_daily_report(
        slate_date="2026-11-18",
        sim_payload={"games": [game], "trials_per_game": 50000, "publication_held": True},
        matchup_rows=[],
        matchup_filenames=[],
    )
    assert [line[3] for line in report.splitlines() if line.startswith("## ")] == list("ABCDEFGH")
    assert "Primary slate has no modeled FBS games." in report
    assert "1 matchups, 50000 trials per game" in report
    assert "Zero actionable plays" in report
    assert "Publication hold: Active" in report


def test_r29_blocks_full_game_under_with_asymmetric_qb_efficiency() -> None:
    game = _sample_game(att_share=0.9)
    game["home_profile"]["qbs"][0]["avg_qbr"] = 34.0
    game["away_profile"]["qbs"] = [{"att_share": 0.9, "avg_qbr": 71.0}]
    ev = {"market": "TOTAL", "side": "UNDER", "edge_prob": 0.05}
    assert any(reason.startswith("R-29") for reason in _evaluate_governance_vetoes(game, ev))
    assert not any(
        reason.startswith("R-29")
        for reason in _evaluate_governance_vetoes(game, {**ev, "side": "OVER"})
    )


def test_filter_cdf_and_shadow_qualified_candidates() -> None:
    from cfb_analytics.reporting.master_reports import (
        master_market_rejections,
        render_ncaa_master_daily_report,
    )

    game = _sample_game(att_share=0.92)
    game["football_date"] = "2026-12-05"
    game["kickoff_utc"] = "2026-12-05T17:00:00+00:00"
    game["weather_note"] = "Indoor"
    game["home_profile"]["qbs"][0] = {
        "player_id": "qb1",
        "att_share": 0.92,
        "avg_qbr": 75.0,
        "last_game_stat": "W12: 22/30, 260 yds, 2 TD, 0 INT, QBR=78.0",
    }
    game["away_profile"]["qbs"] = [{"player_id": "qb2", "att_share": 0.90, "avg_qbr": 72.0}]
    game["model"]["margin_iqr"] = 18.0
    game["model"]["total_iqr"] = 19.0

    fresh_ev = {
        "market": "ML",
        "side": "HOME",
        "line": 0.0,
        "best_price": 150,
        "best_book": "NOVIG",
        "model_prob": 0.45,
        "consensus_fair_prob": 0.40,
        "be_prob": 0.40,
        "edge_prob": 0.05,
        "ev_roi": 0.125,
        "push_prob": 0.0,
        "quote_captured_utc": "2026-12-05T00:04:00+00:00",
        "quote_source": "outlier",
        "grok_rules": [{"rule": "RULE_D", "action": "APPROVE", "reason": "Cleared"}],
    }
    reasons = master_market_rejections(
        game, fresh_ev, inputs_as_of_utc="2026-12-05T00:06:00+00:00", promotion_status="shadow"
    )
    assert reasons == ["E: Master V2 shadow calibration"]

    stale_ev = dict(fresh_ev, quote_captured_utc="2026-12-04T07:00:00+00:00", quote_source="cfbd")
    stale_reasons = master_market_rejections(
        game, stale_ev, inputs_as_of_utc="2026-12-05T00:06:00+00:00", promotion_status="shadow"
    )
    assert any(r.startswith("F: stale archived quote") for r in stale_reasons)

    game["market_evals"] = [fresh_ev, stale_ev]
    report = render_ncaa_master_daily_report(
        slate_date="2026-12-05",
        sim_payload={
            "games": [game],
            "trials_per_game": 50000,
            "publication_held": True,
            "inputs_as_of_utc": "2026-12-05T00:06:00+00:00",
        },
        matchup_rows=[],
        matchup_filenames=[],
    )
    assert "1 fresh pre-kickoff quotes, 1 shadow-qualified" in report
    assert "### Shadow-Qualified Candidates" in report
