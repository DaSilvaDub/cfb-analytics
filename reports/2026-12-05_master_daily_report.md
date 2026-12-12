# NCAA Football Master Pipeline V2.0 — 2026-12-05 (US Eastern Slate)

**UNPROMOTED - shadow output, not decision-grade**

## A. Execution Status

| Component | Result |
| --- | --- |
| Primary slate | 5 modeled matchups |
| Operating window | 2026-12-05, 2026-12-06, 2026-12-07, 2026-12-08, 2026-12-09 |
| Simulation | 5 matchups, 50000 trials per game |
| Snapshot generated UTC | 2026-12-05T22:03:41.746486+00:00 |
| Input cutoff UTC | 2026-12-05T22:02:12.287482+00:00 |
| Market scan | 30 full-game selections, 12 fresh pre-kickoff quotes, 1 shadow-qualified |
| Governance | Numbered Master V2 vetoes and publication hold Active. Grok-reviewed selections: 30. |
| External checks | This simulation consumes stored inputs. Live ingestion and previous-slate settlement have separate logs. |

## B. NCAA Model Projections

| Eastern Date | Matchup | Projected Score | Fair / Market Home Spread | Fair / Market Total | Home Win | OT | Ridge Home Margin / R-33 Gap | Weather | Matchup Report |
| --- | --- | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 2026-12-05 | Wake Forest @ Miami | 28.0–30.6 | -2.6 / -3.5 | 58.5 / 58.5 | 56.4% | 3.46% | +4.87 / 1.51 | 19.7 C, wind 5.9, gust 12.6 kph, rain 0 mm, scoring x1 | [2026-12-05_WAKE_at_MIA_master.md](2026-12-05_WAKE_at_MIA_master.md) |
| 2026-12-05 | Toledo @ Buffalo | 27.4–21.1 | +6.3 / +7.5 | 48.5 / 49.5 | 33.7% | 3.82% | -14.34 / 1.94 | Indoor | [2026-12-05_TOL_at_BUF_master.md](2026-12-05_TOL_at_BUF_master.md) |
| 2026-12-05 | Texas @ Georgia | 19.0–27.7 | -8.7 / -8.5 | 46.7 / 42.5 | 72.7% | 3.38% | +11.79 / 0.68 | Indoor | [2026-12-05_TEX_at_UGA_master.md](2026-12-05_TEX_at_UGA_master.md) |
| 2026-12-05 | North Texas @ UTSA | 27.2–31.1 | -3.9 / -4.5 | 58.3 / 57.5 | 59.9% | 3.41% | +1.93 / 0.86 | Indoor | [2026-12-05_UNT_at_UTSA_master.md](2026-12-05_UNT_at_UTSA_master.md) |
| 2026-12-05 | Indiana @ UCLA | 28.0–15.4 | +12.5 / +14.5 | 43.4 / 40.5 | 18.4% | 3.04% | -24.75 / 2.92 | Indoor | [2026-12-05_IU_at_UCLA_master.md](2026-12-05_IU_at_UCLA_master.md) |

## C. Master Value Board

**NO BET. Zero actionable plays.**

### Shadow-Qualified Candidates (Passed A/B/C/D/F & Governance; Held by Shadow Mode)

| Date | Matchup | Market | Side / Line | Stored Price | Model / Fair / BE | Edge / EV ROI | Gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-05 | Indiana @ UCLA | TOTAL | OVER 40.5 | -108 (NOVIG) | 56.45% / 50.23% / 51.92% | +4.53 pp / +8.72% | E: Master V2 shadow calibration |

## D. Top Bet Breakdown

No approved bet qualified for an executable stake under Shadow Mode / Publication Hold. Shadow-qualified candidates:

- Indiana @ UCLA, TOTAL OVER 40.5, -108 (NOVIG). E: Master V2 shadow calibration.

## E. Best by Market

Moneyline, spread, full-game total and team props have zero approved plays. First half, first quarter, alternates and player props have no Master V2 probabilities.

## F. Rejected Bet Board

All comparisons use stored quotes. Spread and total model win probability is conditional on action, and EV includes pushes when recorded.

| Date | Matchup | Market | Side / Line | Stored Price | Exact Capture UTC / Source | Model / No-Vig / Break-Even | Push | Edge / EV ROI | Rejection |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-05 | North Texas @ UTSA | ML | AWAY 0.0 | +250 (BOVADA) | 2026-12-05T22:00:06+00:00 / cfbd | 40.12% / 35.81% / 28.57% | 0.00% | +11.55 pp / +40.42% | RULE_E DOWNGRADE Rule E: Target OVER first, side second due to high fourth-quarter variance in shootouts.; C: QB1 continuity below 70% (4%); E: Master V2 shadow calibration |
| 2026-12-05 | Toledo @ Buffalo | ML | HOME 0.0 | +275 (PROPHETX) | 2026-12-05T16:37:17+00:00 / outlier | 33.74% / 26.49% / 26.67% | 0.00% | +7.07 pp / +26.52% | E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | Indiana @ UCLA | ML | HOME 0.0 | +570 (PROPHETX) | 2026-12-05T22:01:49+00:00 / outlier | 18.45% / 14.58% / 14.93% | 0.00% | +3.53 pp / +23.64% | R-55 Broken-QB Veto (avgQBR 47.0, lastQBR 16.9); R-69 Longshot ML Tail-Compression Veto (+570 >= +300); C: QB1 continuity below 70% (61%); E: Master V2 shadow calibration |
| 2026-12-05 | Texas @ Georgia | TOTAL | OVER 42.5 | -113 (NOVIG) | 2026-12-05T17:00:56+00:00 / outlier | 59.32% / 52.73% / 53.05% | 0.00% | +6.27 pp / +11.82% | E: Master V2 shadow calibration; F: stale archived quote (5.0h old > 2.0h) |
| 2026-12-05 | Texas @ Georgia | ML | AWAY 0.0 | +300 (NOVIG) | 2026-12-05T17:00:56+00:00 / outlier | 27.34% / 24.85% / 25.00% | 0.00% | +2.34 pp / +9.38% | R-69 Longshot ML Tail-Compression Veto (+300 >= +300); E: Master V2 shadow calibration; F: stale archived quote (5.0h old > 2.0h) |
| 2026-12-05 | Toledo @ Buffalo | SPREAD | HOME 7.5 | +104 (NOVIG) | 2026-12-05T16:37:17+00:00 / outlier | 53.53% / 49.47% / 49.02% | 0.00% | +4.51 pp / +9.20% | E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | Indiana @ UCLA | TOTAL | OVER 40.5 | -108 (NOVIG) | 2026-12-05T22:01:49+00:00 / outlier | 56.45% / 50.23% / 51.92% | 0.00% | +4.53 pp / +8.72% | E: Master V2 shadow calibration |
| 2026-12-05 | Indiana @ UCLA | SPREAD | HOME 14.5 | -109 (PROPHETX) | 2026-12-05T22:01:49+00:00 / outlier | 56.31% / 51.69% / 52.15% | 0.00% | +4.16 pp / +7.97% | R-55 Broken-QB Veto (avgQBR 47.0, lastQBR 16.9); C: QB1 continuity below 70% (61%); E: Master V2 shadow calibration |
| 2026-12-05 | Wake Forest @ Miami | ML | AWAY 0.0 | +144 (NOVIG) | 2026-12-05T16:37:17+00:00 / outlier | 43.60% / 41.35% / 40.98% | 0.00% | +2.61 pp / +6.38% | RULE_E DOWNGRADE Rule E: Target OVER first, side second due to high fourth-quarter variance in shootouts.; E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | Toledo @ Buffalo | TOTAL | UNDER 49.5 | -108 (NOVIG) | 2026-12-05T16:37:17+00:00 / outlier | 54.11% / 51.13% / 51.92% | 0.00% | +2.19 pp / +4.22% | Total Edge Floor (+2.19pp < +3.00pp); E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | Wake Forest @ Miami | TOTAL | UNDER 58.5 | +102 (PROPHETX) | 2026-12-05T16:37:17+00:00 / outlier | 51.56% / 49.35% / 49.50% | 0.00% | +2.06 pp / +4.15% | Total Edge Floor (+2.06pp < +3.00pp); RULE_E VETO Rule E: Both offenses average 30+ PPG in conference play; do not bet UNDER.; E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | Texas @ Georgia | SPREAD | HOME -8.5 | +101 (PROPHETX) | 2026-12-05T17:00:56+00:00 / outlier | 50.60% / 49.08% / 49.75% | 0.00% | +0.85 pp / +1.71% | A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration; F: stale archived quote (5.0h old > 2.0h) |
| 2026-12-05 | North Texas @ UTSA | TOTAL | OVER 57.5 | -104 (NOVIG) | 2026-12-05T22:01:49+00:00 / outlier | 51.28% / 51.13% / 50.98% | 0.00% | +0.30 pp / +0.58% | Total Edge Floor (+0.30pp < +3.00pp); Model 3 Divergence (12.9pt >= 10.0pt); A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration |
| 2026-12-05 | North Texas @ UTSA | SPREAD | AWAY 4.5 | -104 (NOVIG) | 2026-12-05T22:01:49+00:00 / outlier | 51.03% / 50.56% / 50.98% | 0.00% | +0.05 pp / +0.09% | A: EV ROI below 3%; B: edge below 2 pp; Negative Favorite Gate: Thin underdog (+4.5) vetoed under Rule D: Thin dogs fail at extreme rates without an opposing QB injury, decisive tape margin, or dominant trench mismatch.; RULE_D VETO Rule D: Thin underdogs (+4.5) are traps without confirmed QB injury, >20 pt tape margin, or decisive trench mismatch.; RULE_E DOWNGRADE Rule E: Target OVER first, side second due to high fourth-quarter variance in shootouts.; C: QB1 continuity below 70% (4%); E: Master V2 shadow calibration |
| 2026-12-05 | Wake Forest @ Miami | SPREAD | HOME -3.5 | +115 (NOVIG) | 2026-12-05T16:37:17+00:00 / outlier | 46.42% / 46.51% / 46.51% | 0.00% | -0.09 pp / -0.20% | R-41 OT Margin Compression (3.5% OT, edge -0.1pp < 5.0pp); A: EV ROI below 3%; B: edge below 2 pp; RULE_E DOWNGRADE Rule E: Target OVER first, side second due to high fourth-quarter variance in shootouts.; E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | North Texas @ UTSA | TOTAL | UNDER 57.5 | +104 (PROPHETX) | 2026-12-05T22:01:49+00:00 / outlier | 48.72% / 48.87% / 49.02% | 0.00% | -0.30 pp / -0.60% | Total Edge Floor (-0.30pp < +3.00pp); Model 3 Divergence (12.9pt >= 10.0pt); A: EV ROI below 3%; B: edge below 2 pp; RULE_E VETO Rule E: Both offenses average 30+ PPG in conference play; do not bet UNDER.; E: Master V2 shadow calibration |
| 2026-12-05 | Texas @ Georgia | SPREAD | AWAY 8.5 | -104 (NOVIG) | 2026-12-05T17:00:56+00:00 / outlier | 49.40% / 50.92% / 50.98% | 0.00% | -1.58 pp / -3.10% | A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration; F: stale archived quote (5.0h old > 2.0h) |
| 2026-12-05 | Texas @ Georgia | ML | HOME 0.0 | -308 (NOVIG) | 2026-12-05T17:00:56+00:00 / outlier | 72.66% / 75.15% / 75.49% | 0.00% | -2.83 pp / -3.75% | Rule D Thin Dog Trap (QB share 84%); A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration; F: stale archived quote (5.0h old > 2.0h) |
| 2026-12-05 | Wake Forest @ Miami | TOTAL | OVER 58.5 | -102 (NOVIG) | 2026-12-05T16:37:17+00:00 / outlier | 48.44% / 50.65% / 50.50% | 0.00% | -2.06 pp / -4.07% | Total Edge Floor (-2.06pp < +3.00pp); A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | Indiana @ UCLA | ML | AWAY 0.0 | -580 (PROPHETX) | 2026-12-05T22:01:49+00:00 / outlier | 81.55% / 85.42% / 85.29% | 0.00% | -3.75 pp / -4.39% | Rule D Thin Dog Trap (QB share 78%); A: EV ROI below 3%; B: edge below 2 pp; Negative Favorite Gate: Unconfirmed quarterback status for IU: Endorsing a favorite without confirmed QB1 availability introduces unacceptable structural variance.; E: Master V2 shadow calibration |
| 2026-12-05 | Toledo @ Buffalo | TOTAL | OVER 49.5 | +108 (PROPHETX) | 2026-12-05T16:37:17+00:00 / outlier | 45.89% / 48.87% / 48.08% | 0.00% | -2.19 pp / -4.56% | Total Edge Floor (-2.19pp < +3.00pp); A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | Wake Forest @ Miami | ML | HOME 0.0 | -146 (PROPHETX) | 2026-12-05T16:37:17+00:00 / outlier | 56.40% / 58.65% / 59.35% | 0.00% | -2.95 pp / -4.97% | A: EV ROI below 3%; B: edge below 2 pp; RULE_E DOWNGRADE Rule E: Target OVER first, side second due to high fourth-quarter variance in shootouts.; E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | North Texas @ UTSA | SPREAD | HOME -4.5 | +102 (PROPHETX) | 2026-12-05T22:01:49+00:00 / outlier | 46.47% / 49.44% / 49.50% | 0.00% | -3.03 pp / -6.13% | R-41 OT Margin Compression (3.4% OT, edge -3.0pp < 5.0pp); A: EV ROI below 3%; B: edge below 2 pp; RULE_E DOWNGRADE Rule E: Target OVER first, side second due to high fourth-quarter variance in shootouts.; E: Master V2 shadow calibration |
| 2026-12-05 | Wake Forest @ Miami | SPREAD | AWAY 3.5 | -120 (PROPHETX) | 2026-12-05T16:37:17+00:00 / outlier | 51.08% / 53.49% / 54.55% | 0.00% | -3.46 pp / -6.35% | A: EV ROI below 3%; B: edge below 2 pp; RULE_E DOWNGRADE Rule E: Target OVER first, side second due to high fourth-quarter variance in shootouts.; E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | North Texas @ UTSA | ML | HOME 0.0 | -178 (NOVIG) | 2026-12-05T22:01:49+00:00 / outlier | 59.88% / 64.19% / 64.03% | 0.00% | -4.15 pp / -6.48% | A: EV ROI below 3%; B: edge below 2 pp; RULE_E DOWNGRADE Rule E: Target OVER first, side second due to high fourth-quarter variance in shootouts.; E: Master V2 shadow calibration |
| 2026-12-05 | Indiana @ UCLA | SPREAD | AWAY -14.5 | +108 (NOVIG) | 2026-12-05T22:01:49+00:00 / outlier | 43.69% / 48.31% / 48.08% | 0.00% | -4.39 pp / -9.12% | A: EV ROI below 3%; B: edge below 2 pp; Negative Favorite Gate: Unconfirmed quarterback status for IU: Endorsing a favorite (-14.5) without confirmed QB1 availability introduces unacceptable structural variance. Brand-name premium trap: IU carries public prestige pricing (-14.5), but roster talent composite differential (-39.2) shows near-parity in baseline physical caliber.; E: Master V2 shadow calibration |
| 2026-12-05 | Toledo @ Buffalo | SPREAD | AWAY -7.5 | -106 (NOVIG) | 2026-12-05T16:37:17+00:00 / outlier | 46.47% / 50.53% / 51.46% | 0.00% | -4.99 pp / -9.69% | A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | Toledo @ Buffalo | ML | AWAY 0.0 | -277 (NOVIG) | 2026-12-05T16:37:17+00:00 / outlier | 66.26% / 73.51% / 73.47% | 0.00% | -7.21 pp / -9.82% | A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration; F: stale archived quote (5.4h old > 2.0h) |
| 2026-12-05 | Indiana @ UCLA | TOTAL | UNDER 40.5 | +106 (PROPHETX) | 2026-12-05T22:01:49+00:00 / outlier | 43.55% / 49.77% / 48.54% | 0.00% | -4.99 pp / -10.29% | Total Edge Floor (-4.99pp < +3.00pp); A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration |
| 2026-12-05 | Texas @ Georgia | TOTAL | UNDER 42.5 | +111 (NOVIG) | 2026-12-05T17:00:56+00:00 / outlier | 40.68% / 47.27% / 47.39% | 0.00% | -6.72 pp / -14.17% | Total Edge Floor (-6.72pp < +3.00pp); A: EV ROI below 3%; B: edge below 2 pp; E: Master V2 shadow calibration; F: stale archived quote (5.0h old > 2.0h) |

## G. Portfolio Summary

100.00u reference bankroll, 0.00u deployed. Quarter-Kelly is inactive. Caps are 1.00u per wager, 1.50u per game, and 3.00u per slate.

## H. Final Pipeline Verdict

**0.00u stand-down.**

- Master report: 2026-12-05_master_daily_report.md
- Matchup reports: 5
- Publication hold: Active

**UNPROMOTED - shadow output, not decision-grade**
