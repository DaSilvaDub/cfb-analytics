# NCAAF MATCHUP MASTER REPORT: Pittsburgh (PITT) @ Louisville (LOU)
> **UNPROMOTED - shadow output, not decision-grade**

**Slate Date (US Eastern):** `2026-11-21` | **Game ID:** `cfbd:401858306` | **Kickoff (UTC):** `2026-11-22T00:30:00+00:00`
**Engine:** Master Pipeline V2.0 (50,000-Trial Drive-Based Monte Carlo Simulation) | **Generated (UTC):** `2026-11-21 22:10:15 UTC`

---

## 1. 50,000-Trial Monte Carlo Simulation Summary

- **Projected Score:** **Pittsburgh 21.5 – Louisville 31.3**
- **Model Fair Spread (Home):** `LOU -9.9` vs **Market Consensus Spread:** `LOU -11.5`
- **Model Fair Total:** `52.8` vs **Market Consensus Total:** `50.5`
- **Outright Win Probability:** Louisville **74.3%** | Pittsburgh **25.7%** | **Overtime Frequency:** `2.97%`
- **Primary Spread Lean:** **PITT +11.5** | **Primary Total Lean:** **OVER 50.5**
- **Distribution Medians (Home / Away / Margin / Total):** `31.0 / 21.0 / 10.0 / 52.0`
- **Standard Deviations (Home / Away / Margin / Total):** `11.62 / 10.31 / 15.1 / 15.97`
- **Key Number Landing Mass (3 / 7 / 10 / 14):** `5.83% / 6.39% / 4.93% / 5.05%`
- **Weather & Track Conditions (Open-Meteo):** Clean / Neutral
- **Spread-Scale Parity Guard (R-33):** `PASS — Within FBS spread-scale parity bounds`

## 2. Multi-Factor Team & Trench Profiles (Invariants 7, 17, 18, 20, 23)

| Metric | Away: Pittsburgh (PITT) | Home: Louisville (LOU) |
| :--- | :---: | :---: |
| **Season Record (Games)** | 6-4 (10 GP) | 7-3 (10 GP) |
| **Raw PPG / Honest FBS PPG** | 29.7 / **26.4** | 38.3 / **36.0** |
| **Last-3 PPG (Allowed)** | 22.3 (26.3) | 37.3 (18.3) |
| **Rushing YPG / Honest FBS Avg** | 165.8 / **162.9** | 220.0 / **215.6** |
| **Passing YPG / Honest FBS Avg** | 266.3 / **232.1** | 249.5 / **235.6** |
| **Defensive Rush YPG Allowed** | 72.0 | 136.1 |
| **Defensive Pass YPG Allowed** | 242.8 | 257.2 |

### Quarterback Room & 'Ewing Theory' Continuity Audit (Invariant 7 & R-35)
- **Pittsburgh QBs:**
  - **Corey Dailey**: 33/69 (19.8% snap/att share), 473 yds, 4 TD / 4 INT, YPA `6.86`, Avg QBR `47.5` | Last: `W11: 16/34, 157 yds, 1 TD, 1 INT, QBR=19.0`
  - **Holden Geriner**: 77/132 (37.8% snap/att share), 886 yds, 4 TD / 2 INT, YPA `6.71`, Avg QBR `34.5` | Last: `W9: 13/30, 180 yds, 1 TD, 0 INT, QBR=23.8`
  - **Mason Heintschel**: 98/148 (42.4% snap/att share), 1304 yds, 14 TD / 1 INT, YPA `8.81`, Avg QBR `50.7` | Last: `W5: 10/18, 113 yds, 1 TD, 0 INT, QBR=32.2`
- **Louisville QBs:**
  - **Lincoln Kienholz**: 181/264 (97.1% snap/att share), 2430 yds, 15 TD / 3 INT, YPA `9.2`, Avg QBR `71.0` | Last: `W11: 23/31, 154 yds, 1 TD, 0 INT, QBR=40.7`
  - **Davin Wydner**: 4/5 (1.8% snap/att share), 42 yds, 1 TD / 0 INT, YPA `8.4`, Avg QBR `75.1` | Last: `W10: 1/1, 23 yds, 0 TD, 0 INT, QBR=None`
  - **Ryan Zimmerman**: 1/1 (0.4% snap/att share), -1 yds, 0 TD / 0 INT, YPA `-1.0`, Avg QBR `None` | Last: `W9: 1/1, -1 yds, 0 TD, 0 INT, QBR=None`

## 3. Market Consensus & Quantitative Value Evaluation (Filters A–F)

| Market | Side / Team | Line | Best Odds (Book) | Consensus (Books) | Break-Even | Model Prob | Edge | EV ROI | Quarter-Kelly | Filter A/B Gate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `ML` | **Louisville (HOME)** | 0.0 | -413 (NOVIG) | -490 (18 bks) | 80.5% | **74.3%** | -6.25 pp | -7.76% | `0.00u` | VETOED (R-36 Price <-140) |
| `ML` | **Pittsburgh (AWAY)** | 0.0 | +425 (DRAFTKINGS) | +375 (18 bks) | 19.1% | **25.7%** | +6.70 pp | +35.16% | `0.02u` | VETOED (R-55 Broken-QB Veto (avgQBR 47.5, lastQBR 19.0)) |
| `SPREAD` | **Louisville (HOME)** | -11.5 | -100 (NOVIG) | -112 (16 bks) | 50.0% | **45.7%** | -4.34 pp | -8.68% | `0.00u` | PASS (Below Edge Floor) |
| `SPREAD` | **Pittsburgh (AWAY)** | 11.5 | -103 (PROPHETX) | -106 (16 bks) | 50.7% | **54.3%** | +3.60 pp | +7.10% | `0.02u` | VETOED (R-55 Broken-QB Veto (avgQBR 47.5, lastQBR 19.0)) |
| `TOTAL` | **Pittsburgh @ Louisville (OVER)** | 50.5 | -104 (NOVIG) | -112 (16 bks) | 51.0% | **54.7%** | +3.69 pp | +7.23% | `0.02u` | **QUALIFIED (Clears A & B)** |
| `TOTAL` | **Pittsburgh @ Louisville (UNDER)** | 50.5 | +101 (PROPHETX) | -108 (16 bks) | 49.8% | **45.3%** | -4.42 pp | -8.88% | `0.00u` | PASS (Below Edge Floor) |

## 4. HardRock-Verified Team Props (Invariants 6, 16, R-36, R-37, R-43)

| Team ID | Market | Line | Side | Price (HardRock) |
| :--- | :--- | :---: | :---: | :---: |
| `cfbd:221` | `team_offensive_yards` | 313.5 | OVER | -115 |
| `cfbd:221` | `team_offensive_yards` | 313.5 | UNDER | -115 |
| `cfbd:221` | `team_receiving_yards` | 192.5 | OVER | -115 |
| `cfbd:221` | `team_receiving_yards` | 192.5 | UNDER | -115 |
| `cfbd:221` | `team_rushing_yards` | 114.5 | OVER | -115 |
| `cfbd:221` | `team_rushing_yards` | 114.5 | UNDER | -115 |
| `cfbd:221` | `team_total_points` | 18.5 | OVER | -125 |
| `cfbd:221` | `team_total_points` | 18.5 | UNDER | -115 |
| `cfbd:97` | `team_offensive_yards` | 450.5 | OVER | +120 |
| `cfbd:97` | `team_offensive_yards` | 450.5 | UNDER | -160 |
| `cfbd:97` | `team_receiving_yards` | 250.5 | OVER | -115 |
| `cfbd:97` | `team_receiving_yards` | 250.5 | UNDER | -115 |
| `cfbd:97` | `team_rushing_yards` | 195.5 | OVER | +120 |
| `cfbd:97` | `team_rushing_yards` | 195.5 | UNDER | -170 |
| `cfbd:97` | `team_total_points` | 31.5 | OVER | -110 |
| `cfbd:97` | `team_total_points` | 31.5 | UNDER | -135 |

## 5. Three Canonical Game Scripts

### Scenario 1: Favorite Trench & Clock Control
- Favorite controls early-down rush efficiency and limits Q4 possessions (0.85x TD bleed when leading by >=14).
- Primary expression: PITT +11.5 and Full-Game OVER 50.5.

### Scenario 2: Competitive Conference Script (Key Numbers 3, 7, 10)
- High key-number landing mass (5.8% at 3, 6.4% at 7) keeps both playbooks balanced into the 4th quarter.
- Primary expression: Underdog spread cushion crossing key numbers 7, 10, or 14 (Grok Rule R-39).

### Scenario 3: Trailing Passing Funnel / Overtime Variance
- Trailing side abandons rushing volume (Invariant 10 / R-37) and shifts to high-tempo perimeter passing; OT probability `2.97%`.
- Primary expression: Combined Game Yards (`game_yards`) OVER or Underdog Team Receiving OVER (when HardRock-verified).
