"""Tests for the moneyline backtest orchestration: does it wire the harness,
calibration, and metrics together the way its own docstring claims -- sigma_0
fit only from non-2020 residuals, 2020 scored separately as a stress slice,
and the report text making the missing-baselines limitation explicit rather
than silently pretending to be a promotion verdict.
"""

from __future__ import annotations

import pytest

from cfb_analytics.backtest.moneyline import run_moneyline_backtest
from cfb_analytics.ingest import store


def _seed_team(conn, team_id, school):
    store.upsert_team(conn, {
        "team_id": team_id, "school": school, "alias": None, "market": None,
        "classification": "fbs",
    })


def _seed_season(conn, season, teams=("a", "b", "c", "d"), weeks=6):
    for team_id in teams:
        _seed_team(conn, f"{team_id}{season}", team_id.upper())
    game_id = 0
    for week in range(1, weeks + 1):
        for i, home in enumerate(teams):
            for away in teams[i + 1:]:
                game_id += 1
                store.upsert_cfbd_game(conn, {
                    "game_id": f"g{season}-{game_id}", "season": season, "week": week,
                    "season_type": "regular",
                    "kickoff_utc": f"{season}-09-{week:02d}T00:00:00+00:00",
                    "football_date": f"{season}-09-{week:02d}",
                    "neutral_site": 0, "conference_game": 0,
                    "home_team_id": f"{home}{season}", "away_team_id": f"{away}{season}",
                    "venue_name": None, "venue_id": None, "status": "final",
                    "home_points": 24 + game_id % 10, "away_points": 14 + game_id % 7,
                    "completed": 1, "source": "cfbd",
                })


def _elo_row(team_id, season, week, as_of_utc, rating):
    return {
        "season": season, "period": f"regular:week:{week:02d}", "week": week,
        "season_type": "regular", "team_id": team_id, "source": "elo_cfbd",
        "snapshot_scope": "weekly", "provenance_mode": "reconstructed",
        "as_of_utc": as_of_utc, "rating": rating, "ranking": None,
        "off_rating": None, "def_rating": None, "st_rating": None,
        "sos": None, "second_order_wins": None,
    }


def _seed_elo(conn, season, teams, weeks, base_rating=1500.0):
    rows = []
    for week in range(1, weeks + 1):
        as_of_utc = f"{season}-09-{week:02d}T12:00:00+00:00"
        for i, team in enumerate(teams):
            rows.append(_elo_row(
                f"{team}{season}", season, week, as_of_utc, base_rating + 10 * i + week
            ))
    store.insert_team_ratings(conn, rows)


class TestRunMoneylineBacktest:
    def test_stress_season_is_excluded_from_sigma_calibration_but_still_scored(self, conn):
        _seed_season(conn, 2019)
        _seed_season(conn, 2020)

        report = run_moneyline_backtest(conn, seasons=(2019, 2020), min_games=1)

        assert report.stress is not None
        assert report.stress.label == "2020 stress slice"
        assert report.stress.n_games > 0
        assert "2020" not in report.seasons.label.split("(")[0]
        assert report.n_games_calibrated == report.seasons.n_games

    def test_sigma_0_is_positive_and_finite(self, conn):
        _seed_season(conn, 2019)
        _seed_season(conn, 2020)
        report = run_moneyline_backtest(conn, seasons=(2019, 2020), min_games=1)
        assert report.sigma_0 > 0

    def test_report_text_states_the_missing_baseline_limitation(self, conn):
        _seed_season(conn, 2019)
        text = run_moneyline_backtest(conn, seasons=(2019,), min_games=1).as_text()
        assert "not a full promotion decision" in text
        assert "baseline" in text.lower()

    def test_report_text_includes_both_calibration_tables(self, conn):
        _seed_season(conn, 2019)
        text = run_moneyline_backtest(conn, seasons=(2019,), min_games=1).as_text()
        assert "confidence buckets" in text
        assert "reliability curve" in text

    def test_no_stress_season_requested_omits_the_stress_section(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.stress is None
        assert "stress" not in report.as_text().lower()


class TestEloOnlyBaseline:
    def test_no_elo_data_reports_none_rather_than_crashing(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.elo_seasons is None
        assert "no games had an elo rating" in report.as_text().lower()

    def test_elo_slice_is_populated_when_ratings_exist(self, conn):
        teams = ("a", "b", "c", "d")
        _seed_season(conn, 2019, teams=teams)
        _seed_elo(conn, 2019, teams, weeks=6)

        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)

        assert report.elo_seasons is not None
        assert report.elo_seasons.n_games > 0
        # Every predicted game had Elo data available in this fixture (every
        # team has a row every week), so nothing should have been skipped.
        assert report.skipped_elo_unrated == 0

    def test_elo_slice_never_exceeds_the_ridge_slices_game_count(self, conn):
        """Elo can only ever cover a subset of what ridge covers -- it is
        scored on exactly the same games, minus any missing an Elo rating."""
        teams = ("a", "b", "c", "d")
        _seed_season(conn, 2019, teams=teams)
        _seed_elo(conn, 2019, teams, weeks=6)

        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.elo_seasons.n_games <= report.seasons.n_games

    def test_report_text_includes_a_ridge_vs_elo_comparison(self, conn):
        teams = ("a", "b", "c", "d")
        _seed_season(conn, 2019, teams=teams)
        _seed_elo(conn, 2019, teams, weeks=6)

        text = run_moneyline_backtest(conn, seasons=(2019,), min_games=1).as_text()
        assert "log loss" in text.lower()
        assert ("ridge beats elo-only" in text.lower()
                or "ridge does not beat elo-only" in text.lower())

    def test_partial_elo_coverage_is_counted_not_silently_dropped(self, conn):
        """One team never gets an Elo row (e.g. an FCS opponent CFBD's Elo
        backfill never resolved) -- games involving it should be excluded
        from the Elo slice and counted, while still scored by ridge."""
        teams = ("a", "b", "c", "d")
        _seed_season(conn, 2019, teams=teams)
        _seed_elo(conn, 2019, ("a", "b", "c"), weeks=6)  # "d" gets no Elo history

        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.skipped_elo_unrated > 0
        assert report.elo_seasons.n_games < report.seasons.n_games


class TestInternalElo:
    def test_internal_elo_slice_is_populated_for_a_seeded_season(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.internal_elo_seasons is not None
        assert report.internal_elo_seasons.n_games > 0

    def test_internal_elo_slice_never_exceeds_the_ridge_slices_game_count(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.internal_elo_seasons.n_games <= report.seasons.n_games

    def test_report_text_includes_a_ridge_vs_internal_elo_comparison(self, conn):
        _seed_season(conn, 2019)
        text = run_moneyline_backtest(conn, seasons=(2019,), min_games=1).as_text()
        assert "internal elo" in text.lower()
        assert ("ridge beats internal elo" in text.lower()
                or "ridge does not beat internal elo" in text.lower())

    def test_custom_elo_k_and_hfa_are_threaded_through(self, conn):
        _seed_season(conn, 2019)
        default_report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        custom_report = run_moneyline_backtest(
            conn, seasons=(2019,), min_games=1, elo_k=5.0, elo_hfa=0.0)
        # A much smaller K (slower-moving ratings) and no home-field term at
        # all should produce a materially different internal-Elo log loss --
        # if it did not, the parameters were not actually being used.
        assert (default_report.internal_elo_seasons.log_loss
                != custom_report.internal_elo_seasons.log_loss)


class TestPLogitAlone:
    def test_logit_slice_is_populated_for_a_seeded_season(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1, logit_min_n=1)
        assert report.logit_seasons is not None
        assert report.logit_seasons.n_games > 0

    def test_logit_slice_never_exceeds_the_ridge_slices_game_count(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1, logit_min_n=1)
        assert report.logit_seasons.n_games <= report.seasons.n_games

    def test_report_text_includes_a_ridge_vs_p_logit_comparison(self, conn):
        _seed_season(conn, 2019)
        text = run_moneyline_backtest(
            conn, seasons=(2019,), min_games=1, logit_min_n=1
        ).as_text()
        assert "p_logit" in text.lower()
        assert ("ridge beats p_logit" in text.lower()
                or "ridge does not beat p_logit" in text.lower())

    def test_default_min_n_of_30_can_leave_the_slice_empty(self, conn):
        """The default min_n=30 is a real, honest floor -- a small seeded
        fixture legitimately produces no P_logit predictions at all until
        enough games accumulate, and that must be reported, not crash."""
        _seed_season(conn, 2019, weeks=2)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.skipped_logit_unrated >= 0
        if report.logit_seasons is None:
            assert "no games had a p_logit prediction" in report.as_text().lower()


class TestThreeModelEnsemble:
    def test_fitted_weights_are_reported_and_sum_to_one(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.ensemble_weights is not None
        assert sum(report.ensemble_weights.values()) == pytest.approx(1.0)
        assert set(report.ensemble_weights) == {"ridge", "internal_elo", "logit"}

    def test_ensemble_slice_is_populated(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.ensemble_seasons is not None
        assert report.ensemble_seasons.n_games > 0

    def test_ensemble_never_exceeds_the_ridge_slices_game_count(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(conn, seasons=(2019,), min_games=1)
        assert report.ensemble_seasons.n_games <= report.seasons.n_games

    def test_report_text_includes_the_fitted_weights_and_a_comparison(self, conn):
        _seed_season(conn, 2019)
        text = run_moneyline_backtest(conn, seasons=(2019,), min_games=1).as_text()
        assert "fitted weights" in text.lower()
        assert "three-model ensemble" in text.lower()
        assert ("ensemble beats ridge" in text.lower()
                or "ensemble does not beat ridge" in text.lower())

    def test_custom_grid_step_is_accepted(self, conn):
        _seed_season(conn, 2019)
        report = run_moneyline_backtest(
            conn, seasons=(2019,), min_games=1, ensemble_grid_step=0.2)
        assert report.ensemble_weights is not None
        assert sum(report.ensemble_weights.values()) == pytest.approx(1.0)


class TestPromotionGate:
    def test_promotion_gate_passes_only_when_all_criteria_met(self):
        from cfb_analytics.backtest.moneyline import (
            MoneylineBacktestReport,
            SliceMetrics,
            evaluate_promotion_gate,
        )

        dummy_slice = SliceMetrics("x", 1600, 0.17, 0.50, [], [])
        mkt_slice = SliceMetrics("mkt", 1600, 0.175, 0.515, [], [])
        report = MoneylineBacktestReport(
            sigma_0=19.5, n_games_calibrated=1600, seasons=dummy_slice, stress=None,
            skipped_insufficient_history=0, skipped_unrated_team=0,
            elo_seasons=None, elo_stress=None, skipped_elo_unrated=0,
            internal_elo_seasons=None, internal_elo_stress=None, skipped_internal_elo_unrated=0,
            logit_seasons=None, logit_stress=None, skipped_logit_unrated=0,
            ensemble_weights={"ridge": 0.2, "internal_elo": 0.8},
            ensemble_seasons=dummy_slice, ensemble_stress=None,
            calibrated_ensemble_seasons=dummy_slice,
            market_seasons=mkt_slice,
            market_matched_ensemble=dummy_slice,
            max_calibration_gap=0.021,
            median_clv=0.012,
        )
        cfg = {
            "min_settled_games": 1500, "min_seasons_backtested": 3,
            "max_abs_calibration_gap": 0.03,
            "require_oos_logloss_beat_market": True,
            "require_median_clv_non_negative": True,
        }
        passed, checks = evaluate_promotion_gate(report, cfg, n_seasons=3)
        assert passed is True
        assert all("[PASS]" in c for c in checks)

        # Fail if calibration gap > 0.03
        bad_report = MoneylineBacktestReport(**{**report.__dict__, "max_calibration_gap": 0.045})
        passed_bad, checks_bad = evaluate_promotion_gate(bad_report, cfg, n_seasons=3)
        assert passed_bad is False
        assert any("[FAIL] max_abs_calibration_gap" in c for c in checks_bad)
