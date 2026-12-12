# NCAAF MATCHUP MASTER REPORT: Bowling Green (BGSU) @ Toledo (TOL)
> **UNPROMOTED - shadow output, not decision-grade**

**Slate Date (US Eastern):** `2026-11-20` | **Game ID:** `cfbd:401866468` | **Kickoff (UTC):** `2026-11-21T00:30:00+00:00`
**Engine:** Master Pipeline V2.0 (50,000-Trial Drive-Based Monte Carlo Simulation) | **Generated (UTC):** `2026-11-20 22:04:36 UTC`

---

## 1. 50,000-Trial Monte Carlo Simulation Summary

- **Projected Score:** **Bowling Green 17.7 – Toledo 31.1**
- **Model Fair Spread (Home):** `TOL -13.4` vs **Market Consensus Spread:** `TOL -16.5`
- **Model Fair Total:** `48.8` vs **Market Consensus Total:** `46.5`
- **Outright Win Probability:** Toledo **81.9%** | Bowling Green **18.1%** | **Overtime Frequency:** `2.58%`
- **Primary Spread Lean:** **BGSU +16.5** | **Primary Total Lean:** **OVER 46.5**
- **Distribution Medians (Home / Away / Margin / Total):** `31.0 / 17.0 / 14.0 / 48.0`
- **Standard Deviations (Home / Away / Margin / Total):** `11.51 / 9.48 / 14.61 / 15.2`
- **Key Number Landing Mass (3 / 7 / 10 / 14):** `5.10% / 5.86% / 4.66% / 4.90%`
- **Weather & Track Conditions (Open-Meteo):** Clean / Neutral
- **Spread-Scale Parity Guard (R-33):** `PASS — Within FBS spread-scale parity bounds`

## 2. Multi-Factor Team & Trench Profiles (Invariants 7, 17, 18, 20, 23)

| Metric | Away: Bowling Green (BGSU) | Home: Toledo (TOL) |
| :--- | :---: | :---: |
| **Season Record (Games)** | 3-7 (10 GP) | 8-2 (10 GP) |
| **Raw PPG / Honest FBS PPG** | 19.3 / **19.3** | 34.3 / **31.1** |
| **Last-3 PPG (Allowed)** | 22.3 (27.3) | 29.7 (18.3) |
| **Rushing YPG / Honest FBS Avg** | 110.9 / **110.9** | 197.2 / **190.7** |
| **Passing YPG / Honest FBS Avg** | 181.6 / **181.6** | 256.2 / **249.9** |
| **Defensive Rush YPG Allowed** | 198.5 | 109.7 |
| **Defensive Pass YPG Allowed** | 182.5 | 192.0 |

### Quarterback Room & 'Ewing Theory' Continuity Audit (Invariant 7 & R-35)
- **Bowling Green QBs:**
  - **Austin Novosad**: 18/32 (12.4% snap/att share), 249 yds, 3 TD / 0 INT, YPA `7.78`, Avg QBR `21.2` | Last: `W11: 15/25, 229 yds, 3 TD, 0 INT, QBR=34.3`
  - **Jay Kastantin**: 150/225 (87.2% snap/att share), 1567 yds, 11 TD / 8 INT, YPA `6.96`, Avg QBR `34.4` | Last: `W9: 20/31, 149 yds, 1 TD, 2 INT, QBR=None`
  - **Brennan Ridley**: 0/1 (0.4% snap/att share), 0 yds, 0 TD / 1 INT, YPA `0.0`, Avg QBR `None` | Last: `W9: 0/1, 0 yds, 0 TD, 1 INT, QBR=None`
- **Toledo QBs:**
  - **John Alan Richter**: 195/298 (97.7% snap/att share), 2501 yds, 19 TD / 3 INT, YPA `8.39`, Avg QBR `54.1` | Last: `W11: 13/22, 197 yds, 1 TD, 0 INT, QBR=17.6`
  - **Khamoni Robinson**: 2/6 (2.0% snap/att share), 21 yds, 0 TD / 1 INT, YPA `3.5`, Avg QBR `55.8` | Last: `W2: 2/6, 21 yds, 0 TD, 1 INT, QBR=55.8`
  - **Walter Moses**: 1/1 (0.3% snap/att share), 40 yds, 1 TD / 0 INT, YPA `40.0`, Avg QBR `None` | Last: `W2: 1/1, 40 yds, 1 TD, 0 INT, QBR=None`

## 3. Market Consensus & Quantitative Value Evaluation (Filters A–F)

| Market | Side / Team | Line | Best Odds (Book) | Consensus (Books) | Break-Even | Model Prob | Edge | EV ROI | Quarter-Kelly | Filter A/B Gate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `ML` | **Toledo (HOME)** | 0.0 | -669 (NOVIG) | -750 (18 bks) | 87.0% | **81.9%** | -5.13 pp | -5.89% | `0.00u` | VETOED (R-36 Price <-140) |
| `ML` | **Bowling Green (AWAY)** | 0.0 | +650 (PROPHETX) | +574 (18 bks) | 13.3% | **18.1%** | +4.80 pp | +35.99% | `0.01u` | VETOED (R-55 Broken-QB Veto (avgQBR 21.2, lastQBR 34.3)) |
| `SPREAD` | **Toledo (HOME)** | -16.5 | -109 (PROPHETX) | -112 (17 bks) | 52.1% | **42.4%** | -9.81 pp | -18.80% | `0.00u` | PASS (Below Edge Floor) |
| `SPREAD` | **Bowling Green (AWAY)** | 16.5 | +108 (NOVIG) | -108 (17 bks) | 48.1% | **57.6%** | +9.58 pp | +19.92% | `0.05u` | VETOED (R-55 Broken-QB Veto (avgQBR 21.2, lastQBR 34.3)) |
| `TOTAL` | **Bowling Green @ Toledo (OVER)** | 46.5 | +106 (NOVIG) | -106 (15 bks) | 48.5% | **54.8%** | +6.28 pp | +12.93% | `0.03u` | **QUALIFIED (Clears A & B)** |
| `TOTAL` | **Bowling Green @ Toledo (UNDER)** | 46.5 | -108 (NOVIG) | -115 (14 bks) | 51.9% | **45.2%** | -6.74 pp | -12.99% | `0.00u` | PASS (Below Edge Floor) |

## 4. HardRock-Verified Team Props (Invariants 6, 16, R-36, R-37, R-43)

| Team ID | Market | Line | Side | Price (HardRock) |
| :--- | :--- | :---: | :---: | :---: |
| `cfbd:189` | `team_total_points` | 14.5 | OVER | -110 |
| `cfbd:189` | `team_total_points` | 14.5 | UNDER | -130 |
| `cfbd:2649` | `team_total_points` | 30.5 | OVER | -130 |
| `cfbd:2649` | `team_total_points` | 30.5 | UNDER | -110 |

## 5. Three Canonical Game Scripts

### Scenario 1: Favorite Trench & Clock Control
- Favorite controls early-down rush efficiency and limits Q4 possessions (0.85x TD bleed when leading by >=14).
- Primary expression: BGSU +16.5 and Full-Game OVER 46.5.

### Scenario 2: Competitive Conference Script (Key Numbers 3, 7, 10)
- High key-number landing mass (5.1% at 3, 5.9% at 7) keeps both playbooks balanced into the 4th quarter.
- Primary expression: Underdog spread cushion crossing key numbers 7, 10, or 14 (Grok Rule R-39).

### Scenario 3: Trailing Passing Funnel / Overtime Variance
- Trailing side abandons rushing volume (Invariant 10 / R-37) and shifts to high-tempo perimeter passing; OT probability `2.58%`.
- Primary expression: Combined Game Yards (`game_yards`) OVER or Underdog Team Receiving OVER (when HardRock-verified).
