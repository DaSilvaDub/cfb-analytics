# NCAA Football Master Pipeline V2.0 — 2026-12-10 (US Eastern Slate)

**UNPROMOTED - shadow output, not decision-grade**

## A. Execution Status

| Component | Result |
| --- | --- |
| Primary slate | 0 modeled matchups |
| Operating window | 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-14 |
| Simulation | 1 matchups, 50000 trials per game |
| Snapshot generated UTC | 2026-12-10T00:06:55.417369+00:00 |
| Input cutoff UTC | 2026-12-10T00:01:28.401410+00:00 |
| Market scan | 6 full-game selections, 6 fresh pre-kickoff quotes, 2 shadow-qualified |
| Governance | Numbered Master V2 vetoes and publication hold Clear. Grok-reviewed selections: 6. |
| External checks | This simulation consumes stored inputs. Live ingestion and previous-slate settlement have separate logs. |

## B. NCAA Model Projections

Primary slate has no modeled FBS games.

| Eastern Date | Matchup | Projected Score | Fair / Market Home Spread | Fair / Market Total | Home Win | OT | Ridge Home Margin / R-33 Gap | Weather | Matchup Report |
| --- | --- | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 2026-12-12 | Navy @ Army | 23.6–23.8 | -0.2 / +2.5 | 47.3 / 36.5 | 50.5% | 4.02% | +4.30 / 4.94 | 8.4 C, wind 15.1, gust 20.9 kph, rain 0 mm, scoring x1 | [2026-12-12_NAVY_at_ARMY_master.md](2026-12-12_NAVY_at_ARMY_master.md) |

## C. Master Value Board

Master V2 ML validation — 0 settled games across 0 seasons. Unmet checks — settled_games, seasons, calibration, log_loss, closing_value.
**NO BET. Zero actionable plays.**

### Shadow-Qualified Candidates (Passed A/B/C/D/F & Governance; Held by Shadow Mode)

| Date | Matchup | Market | Side / Line | Stored Price | Model / Fair / BE | Edge / EV ROI | Gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-12 | Navy @ Army | TOTAL | OVER 36.5 | -117 (NOVIG) | 75.66% / 53.39% / 53.92% | +21.75 pp / +40.33% | E: Master V2 shadow calibration |
| 2026-12-12 | Navy @ Army | ML | HOME 0.0 | +125 (THESCOREBET) | 50.51% / 44.10% / 44.44% | +6.06 pp / +13.64% | E: Master V2 shadow calibration |

## D. Top Bet Breakdown

No approved bet qualified for an executable stake. Shadow-qualified candidates:

- Navy @ Army, TOTAL OVER 36.5, -117 (NOVIG). E: Master V2 shadow calibration.
- Navy @ Army, ML HOME 0.0, +125 (THESCOREBET). E: Master V2 shadow calibration.

## E. Best by Market

0 approved moneylines. No approved spreads, totals or team props. First half, first quarter, alternates and player props have no Master V2 probabilities.

## F. Rejected Bet Board

All comparisons use stored quotes. Spread and total model win probability is conditional on action, and EV includes pushes when recorded.

| Date | Matchup | Market | Side / Line | Stored Price | Exact Capture UTC / Source | Model / No-Vig / Break-Even | Push | Edge / EV ROI | Rejection |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-12 | Navy @ Army | TOTAL | OVER 36.5 | -117 (NOVIG) | 2026-12-10T00:00:58+00:00 / outlier | 75.66% / 53.39% / 53.92% | 0.00% | +21.75 pp / +40.33% | E: Master V2 shadow calibration |
| 2026-12-12 | Navy @ Army | ML | HOME 0.0 | +125 (THESCOREBET) | 2026-12-10T00:00:58+00:00 / outlier | 50.51% / 44.10% / 44.44% | 0.00% | +6.06 pp / +13.64% | E: Master V2 shadow calibration |
| 2026-12-12 | Navy @ Army | SPREAD | HOME 2.5 | +105 (THESCOREBET) | 2026-12-10T00:00:58+00:00 / outlier | 54.75% / 48.87% / 48.78% | 0.00% | +5.97 pp / +12.23% | Negative Favorite Gate: Thin underdog (+2.5) vetoed under Rule D: Thin dogs fail at extreme rates without an opposing QB injury, decisive tape margin, or dominant trench mismatch.; RULE_D VETO Rule D: Thin underdogs (+2.5) are traps without confirmed QB injury, >20 pt tape margin, or decisive trench mismatch.; E: Master V2 shadow calibration |
| 2026-12-12 | Navy @ Army | ML | AWAY 0.0 | -105 (BOVADA) | 2026-12-10T00:00:11+00:00 / cfbd | 49.49% / 55.90% / 51.22% | 0.00% | -1.73 pp / -3.37% | A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration |
| 2026-12-12 | Navy @ Army | SPREAD | AWAY -2.5 | -106 (NOVIG) | 2026-12-10T00:00:58+00:00 / outlier | 45.25% / 51.13% / 51.46% | 0.00% | -6.20 pp / -12.06% | Rule D Thin Dog Trap (QB share 81%); A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration |
| 2026-12-12 | Navy @ Army | TOTAL | UNDER 36.5 | +115 (NOVIG) | 2026-12-10T00:00:58+00:00 / outlier | 24.34% / 46.61% / 46.51% | 0.00% | -22.18 pp / -47.68% | Total Edge Floor (-22.18pp < +3.00pp); A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration |

## G. Portfolio Summary

100.00u reference bankroll, 0.00u recommended. Caps are 1.00u per wager, 1.50u per game, and 3.00u per slate.

## H. Final Pipeline Verdict

**0.00u stand-down.**

- Master report: 2026-12-10_master_daily_report.md
- Matchup reports: 1
- Publication hold: Clear

**UNPROMOTED - shadow output, not decision-grade**
