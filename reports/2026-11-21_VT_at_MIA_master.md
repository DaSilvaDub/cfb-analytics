# NCAAF MATCHUP MASTER REPORT: Virginia Tech (VT) @ Miami (MIA)
> **UNPROMOTED - shadow output, not decision-grade**

**Slate Date (US Eastern):** `2026-11-21` | **Game ID:** `cfbd:401858302` | **Kickoff (UTC):** `2026-11-22T00:00:00+00:00`
**Engine:** Master Pipeline V2.0 (50,000-Trial Drive-Based Monte Carlo Simulation) | **Generated (UTC):** `2026-11-21 22:10:13 UTC`

---

## 1. 50,000-Trial Monte Carlo Simulation Summary

- **Projected Score:** **Virginia Tech 21.8 – Miami 38.5**
- **Model Fair Spread (Home):** `MIA -16.7` vs **Market Consensus Spread:** `MIA -20.5`
- **Model Fair Total:** `60.3` vs **Market Consensus Total:** `61.5`
- **Outright Win Probability:** Miami **85.7%** | Virginia Tech **14.3%** | **Overtime Frequency:** `1.94%`
- **Primary Spread Lean:** **VT +20.5** | **Primary Total Lean:** **UNDER 61.5**
- **Distribution Medians (Home / Away / Margin / Total):** `38.0 / 21.0 / 17.0 / 60.0`
- **Standard Deviations (Home / Away / Margin / Total):** `12.3 / 10.41 / 15.61 / 16.6`
- **Key Number Landing Mass (3 / 7 / 10 / 14):** `3.83% / 4.42% / 3.63% / 4.13%`
- **Weather & Track Conditions (Open-Meteo):** Clean / Neutral
- **Spread-Scale Parity Guard (R-33):** `PASS — Within FBS spread-scale parity bounds`

## 2. Multi-Factor Team & Trench Profiles (Invariants 7, 17, 18, 20, 23)

| Metric | Away: Virginia Tech (VT) | Home: Miami (MIA) |
| :--- | :---: | :---: |
| **Season Record (Games)** | 6-4 (10 GP) | 9-1 (10 GP) |
| **Raw PPG / Honest FBS PPG** | 33.0 / **28.6** | 44.1 / **40.4** |
| **Last-3 PPG (Allowed)** | 23.3 (35.7) | 32.7 (30.3) |
| **Rushing YPG / Honest FBS Avg** | 137.2 / **122.7** | 187.1 / **160.1** |
| **Passing YPG / Honest FBS Avg** | 283.6 / **276.1** | 331.7 / **321.2** |
| **Defensive Rush YPG Allowed** | 119.9 | 70.9 |
| **Defensive Pass YPG Allowed** | 229.7 | 254.5 |

### Quarterback Room & 'Ewing Theory' Continuity Audit (Invariant 7 & R-35)
- **Virginia Tech QBs:**
  - **Ethan Grunkemeyer**: 232/334 (95.7% snap/att share), 2701 yds, 20 TD / 5 INT, YPA `8.09`, Avg QBR `63.0` | Last: `W11: 17/34, 270 yds, 2 TD, 2 INT, QBR=6.0`
  - **Luke Reynolds**: 1/1 (0.3% snap/att share), 8 yds, 0 TD / 0 INT, YPA `8.0`, Avg QBR `None` | Last: `W8: 1/1, 8 yds, 0 TD, 0 INT, QBR=None`
  - **Bryce Baker**: 11/14 (4.0% snap/att share), 127 yds, 1 TD / 0 INT, YPA `9.07`, Avg QBR `None` | Last: `W2: 1/2, 0 yds, 0 TD, 0 INT, QBR=None`
- **Miami QBs:**
  - **Darian Mensah**: 242/317 (92.4% snap/att share), 3109 yds, 29 TD / 2 INT, YPA `9.81`, Avg QBR `86.9` | Last: `W11: 30/41, 382 yds, 1 TD, 0 INT, QBR=79.9`
  - **Luke Nickel**: 15/20 (5.8% snap/att share), 204 yds, 3 TD / 1 INT, YPA `10.2`, Avg QBR `61.5` | Last: `W4: 4/7, 33 yds, 0 TD, 0 INT, QBR=28.0`
  - **Dereon Coleman**: 5/6 (1.7% snap/att share), 30 yds, 0 TD / 0 INT, YPA `5.0`, Avg QBR `13.2` | Last: `W2: 5/6, 30 yds, 0 TD, 0 INT, QBR=13.2`

## 3. Market Consensus & Quantitative Value Evaluation (Filters A–F)

| Market | Side / Team | Line | Best Odds (Book) | Consensus (Books) | Break-Even | Model Prob | Edge | EV ROI | Quarter-Kelly | Filter A/B Gate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `ML` | **Miami (HOME)** | 0.0 | -1100 (PROPHETX) | -1475 (17 bks) | 91.7% | **85.7%** | -5.97 pp | -6.52% | `0.00u` | VETOED (R-36 Price <-140) |
| `ML` | **Virginia Tech (AWAY)** | 0.0 | +1095 (POLYMARKET_INTERNATIONAL) | +930 (17 bks) | 8.4% | **14.3%** | +5.94 pp | +70.98% | `0.02u` | VETOED (R-55 Broken-QB Veto (avgQBR 63.0, lastQBR 6.0)) |
| `SPREAD` | **Miami (HOME)** | -20.5 | -108 (NOVIG) | -115 (17 bks) | 51.9% | **40.7%** | -11.21 pp | -21.60% | `0.00u` | PASS (Below Edge Floor) |
| `SPREAD` | **Virginia Tech (AWAY)** | 20.5 | +106 (PROPHETX) | -105 (17 bks) | 48.5% | **59.3%** | +10.75 pp | +22.14% | `0.05u` | VETOED (R-55 Broken-QB Veto (avgQBR 63.0, lastQBR 6.0)) |
| `TOTAL` | **Virginia Tech @ Miami (OVER)** | 61.5 | +102 (NOVIG) | -105 (16 bks) | 49.5% | **46.1%** | -3.44 pp | -6.95% | `0.00u` | PASS (Below Edge Floor) |
| `TOTAL` | **Virginia Tech @ Miami (UNDER)** | 61.5 | -104 (PROPHETX) | -114 (16 bks) | 51.0% | **53.9%** | +2.95 pp | +5.79% | `0.02u` | VETOED (Total Edge Floor (+2.95pp < +3.00pp)) |

## 4. HardRock-Verified Team Props (Invariants 6, 16, R-36, R-37, R-43)

| Team ID | Market | Line | Side | Price (HardRock) |
| :--- | :--- | :---: | :---: | :---: |
| `cfbd:2390` | `team_offensive_yards` | 514.5 | OVER | +120 |
| `cfbd:2390` | `team_offensive_yards` | 514.5 | UNDER | -155 |
| `cfbd:2390` | `team_receiving_yards` | 311.5 | OVER | -115 |
| `cfbd:2390` | `team_receiving_yards` | 311.5 | UNDER | -115 |
| `cfbd:2390` | `team_rushing_yards` | 199.5 | OVER | +120 |
| `cfbd:2390` | `team_rushing_yards` | 199.5 | UNDER | -160 |
| `cfbd:2390` | `team_total_points` | 41.5 | OVER | -115 |
| `cfbd:2390` | `team_total_points` | 41.5 | UNDER | -125 |
| `cfbd:259` | `team_offensive_yards` | 319.5 | OVER | -160 |
| `cfbd:259` | `team_offensive_yards` | 319.5 | UNDER | +120 |
| `cfbd:259` | `team_receiving_yards` | 241.5 | OVER | -115 |
| `cfbd:259` | `team_receiving_yards` | 241.5 | UNDER | -115 |
| `cfbd:259` | `team_rushing_yards` | 71.5 | OVER | -160 |
| `cfbd:259` | `team_rushing_yards` | 71.5 | UNDER | +120 |
| `cfbd:259` | `team_total_points` | 20.5 | OVER | -110 |
| `cfbd:259` | `team_total_points` | 20.5 | UNDER | -130 |

## 5. Three Canonical Game Scripts

### Scenario 1: Favorite Trench & Clock Control
- Favorite controls early-down rush efficiency and limits Q4 possessions (0.85x TD bleed when leading by >=14).
- Primary expression: VT +20.5 and Full-Game UNDER 61.5.

### Scenario 2: Competitive Conference Script (Key Numbers 3, 7, 10)
- High key-number landing mass (3.8% at 3, 4.4% at 7) keeps both playbooks balanced into the 4th quarter.
- Primary expression: Underdog spread cushion crossing key numbers 7, 10, or 14 (Grok Rule R-39).

### Scenario 3: Trailing Passing Funnel / Overtime Variance
- Trailing side abandons rushing volume (Invariant 10 / R-37) and shifts to high-tempo perimeter passing; OT probability `1.94%`.
- Primary expression: Combined Game Yards (`game_yards`) OVER or Underdog Team Receiving OVER (when HardRock-verified).
