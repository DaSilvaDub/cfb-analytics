# NCAAF MATCHUP MASTER REPORT: Akron (AKR) @ Massachusetts (MASS)
> **UNPROMOTED - shadow output, not decision-grade**

**Slate Date (US Eastern):** `2026-11-18` | **Game ID:** `cfbd:401866467` | **Kickoff (UTC):** `2026-11-19T00:00:00+00:00`
**Engine:** Master Pipeline V2.0 (50,000-Trial Drive-Based Monte Carlo Simulation) | **Generated (UTC):** `2026-11-19 12:27:18 UTC`

---

## 1. 50,000-Trial Monte Carlo Simulation Summary

- **Projected Score:** **Akron 21.8 – Massachusetts 26.6**
- **Model Fair Spread (Home):** `MASS -4.8` vs **Market Consensus Spread:** `MASS -3.5`
- **Model Fair Total:** `48.4` vs **Market Consensus Total:** `46.5`
- **Outright Win Probability:** Massachusetts **63.0%** | Akron **37.0%** | **Overtime Frequency:** `3.67%`
- **Primary Spread Lean:** **MASS -3.5** | **Primary Total Lean:** **OVER 46.5**
- **Distribution Medians (Home / Away / Margin / Total):** `27.0 / 21.0 / 5.0 / 48.0`
- **Standard Deviations (Home / Away / Margin / Total):** `10.99 / 10.37 / 14.73 / 15.48`
- **Key Number Landing Mass (3 / 7 / 10 / 14):** `7.22% / 7.54% / 5.36% / 5.50%`
- **Weather & Track Conditions (Open-Meteo):** Clean / Neutral
- **Spread-Scale Parity Guard (R-33):** `PASS — Within FBS spread-scale parity bounds`

## 2. Multi-Factor Team & Trench Profiles (Invariants 7, 17, 18, 20, 23)

| Metric | Away: Akron (AKR) | Home: Massachusetts (MASS) |
| :--- | :---: | :---: |
| **Season Record (Games)** | 1-9 (10 GP) | 5-5 (10 GP) |
| **Raw PPG / Honest FBS PPG** | 18.6 / **15.7** | 24.3 / **24.3** |
| **Last-3 PPG (Allowed)** | 18.0 (35.0) | 15.7 (29.7) |
| **Rushing YPG / Honest FBS Avg** | 129.6 / **117.2** | 139.4 / **139.4** |
| **Passing YPG / Honest FBS Avg** | 212.8 / **205.1** | 192.6 / **192.6** |
| **Defensive Rush YPG Allowed** | 200.6 | 154.8 |
| **Defensive Pass YPG Allowed** | 221.8 | 183.4 |

### Quarterback Room & 'Ewing Theory' Continuity Audit (Invariant 7 & R-35)
- **Akron QBs:**
  - **Cibastian Broughton**: 87/118 (37.8% snap/att share), 785 yds, 6 TD / 1 INT, YPA `6.65`, Avg QBR `45.6` | Last: `W11: 12/18, 173 yds, 2 TD, 0 INT, QBR=4.9`
  - **Brayden Roggow**: 112/192 (61.5% snap/att share), 1343 yds, 7 TD / 10 INT, YPA `6.99`, Avg QBR `41.1` | Last: `W10: 0/1, 0 yds, 0 TD, 0 INT, QBR=None`
  - **Jordan Gant**: 0/1 (0.3% snap/att share), 0 yds, 0 TD / 1 INT, YPA `0.0`, Avg QBR `None` | Last: `W4: 0/1, 0 yds, 0 TD, 1 INT, QBR=None`
- **Massachusetts QBs:**
  - **William Watson III**: 115/167 (63.3% snap/att share), 1349 yds, 9 TD / 2 INT, YPA `8.08`, Avg QBR `49.1` | Last: `W11: 2/4, 22 yds, 0 TD, 0 INT, QBR=19.3`
  - **Logan Inagawa**: 34/64 (24.2% snap/att share), 395 yds, 1 TD / 2 INT, YPA `6.17`, Avg QBR `48.7` | Last: `W11: 10/27, 99 yds, 0 TD, 1 INT, QBR=5.3`
  - **Aedan McCarthy**: 17/33 (12.5% snap/att share), 182 yds, 0 TD / 0 INT, YPA `5.52`, Avg QBR `6.2` | Last: `W6: 15/29, 171 yds, 0 TD, 0 INT, QBR=10.6`

## 3. Market Consensus & Quantitative Value Evaluation (Filters A–F)

| Market | Side / Team | Line | Best Odds (Book) | Consensus (Books) | Break-Even | Model Prob | Edge | EV ROI | Quarter-Kelly | Filter A/B Gate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `ML` | **Massachusetts (HOME)** | 0.0 | -152 (PROPHETX) | -164 (18 bks) | 60.3% | **63.0%** | +2.73 pp | +4.52% | `0.02u` | VETOED (R-36 Price <-140) |
| `ML` | **Akron (AWAY)** | 0.0 | +150 (NOVIG) | +135 (18 bks) | 40.0% | **37.0%** | -3.04 pp | -7.61% | `0.00u` | PASS (Below Edge Floor) |
| `SPREAD` | **Massachusetts (HOME)** | -3.5 | +108 (NOVIG) | -101 (16 bks) | 48.1% | **52.4%** | +4.30 pp | +8.95% | `0.02u` | VETOED (Rule D Thin Dog Trap (QB share 63%), R-55 Broken-QB Veto (avgQBR 49.1, lastQBR 19.3), R-41 OT Margin Compression (3.7% OT, edge 4.3pp < 5.0pp)) |
| `SPREAD` | **Akron (AWAY)** | 3.5 | -110 (HARDROCK_R) | -119 (16 bks) | 52.4% | **45.1%** | -7.26 pp | -13.86% | `0.00u` | PASS (Below Edge Floor) |
| `TOTAL` | **Akron @ Massachusetts (OVER)** | 46.5 | -102 (NOVIG) | -110 (15 bks) | 50.5% | **53.3%** | +2.85 pp | +5.64% | `0.01u` | VETOED (Total Edge Floor (+2.85pp < +3.00pp)) |
| `TOTAL` | **Akron @ Massachusetts (UNDER)** | 46.5 | -100 (NOVIG) | -110 (15 bks) | 50.0% | **46.7%** | -3.34 pp | -6.69% | `0.00u` | PASS (Below Edge Floor) |

## 4. HardRock-Verified Team Props (Invariants 6, 16, R-36, R-37, R-43)

| Team ID | Market | Line | Side | Price (HardRock) |
| :--- | :--- | :---: | :---: | :---: |
| `cfbd:113` | `team_total_points` | 24.5 | OVER | -125 |
| `cfbd:113` | `team_total_points` | 24.5 | UNDER | -115 |
| `cfbd:2006` | `team_total_points` | 20.5 | OVER | -125 |
| `cfbd:2006` | `team_total_points` | 20.5 | UNDER | -115 |
| `cfbd:2006` | `team_total_points` | 21.5 | OVER | -110 |
| `cfbd:2006` | `team_total_points` | 21.5 | UNDER | -125 |

## 5. Three Canonical Game Scripts

### Scenario 1: Favorite Trench & Clock Control
- Favorite controls early-down rush efficiency and limits Q4 possessions (0.85x TD bleed when leading by >=14).
- Primary expression: MASS -3.5 and Full-Game OVER 46.5.

### Scenario 2: Competitive Conference Script (Key Numbers 3, 7, 10)
- High key-number landing mass (0.0% at 3, 0.0% at 7) keeps both playbooks balanced into the 4th quarter.
- Primary expression: Underdog spread cushion crossing key numbers 7, 10, or 14 (Grok Rule R-39).

### Scenario 3: Trailing Passing Funnel / Overtime Variance
- Trailing side abandons rushing volume (Invariant 10 / R-37) and shifts to high-tempo perimeter passing; OT probability `3.67%`.
- Primary expression: Combined Game Yards (`game_yards`) OVER or Underdog Team Receiving OVER (when HardRock-verified).
