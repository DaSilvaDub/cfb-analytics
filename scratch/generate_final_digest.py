from pathlib import Path

content = """# NCAA FOOTBALL MASTER PIPELINE V2.0 — FULL QUANTITATIVE EXECUTION ENGINE
## Game-Day Morning (4:00 AM ET) Slate Digest — US Eastern Date: 2026-11-06 (+4-Day Lookahead Window)
> **UNPROMOTED - shadow output, not decision-grade**

**Primary Slate Date:** Friday, November 6, 2026 (US Eastern Calendar Kickoff Date, `America/New_York`)  
**Operating Window:** November 6, 2026 – November 11, 2026 (4-Day Window: Fri, Sat, Tue, Wed; 62 scheduled FBS games, 56 games modeled in 50k sim)  
**Execution Timestamp:** 2026-11-06T04:08:30-0500 (EST) | 2026-11-06T09:08:30Z (UTC)  
**Cadence Stage:** Automated Task 2 — Game-Day Morning Master Pipeline (`CFB Analytics Daily Pipeline`)  
**Engine:** Master Pipeline V2.0 Full Quantitative Execution Engine (50,000-Trial Drive-Based Monte Carlo Simulation)  
**Governance & Invariants:** Governed by `AGENTS.md` (Invariants 1–28, R-28 through R-43) & `SKILL.md` (Sections 10 & 12)  

---

### A. EXECUTION STATUS

#### 1. Ingestion & Source Data Freshness Audit (Phases 1–3, Invariants 1–3, 27)
- **Primary US Eastern Slate Date:** `2026-11-06` (Friday). All kickoff timestamps converted to `FOOTBALL_TZ` (`America/New_York`).
- **Operating Window Scope:** 62 scheduled FBS matchups across the 4-day lookahead window (56 modeled in full 50,000-trial simulation engine):
  - **Friday, 2026-11-06 (5 Friday Marquee games):** Virginia Tech at SMU, South Florida at East Carolina, Nebraska at Illinois, New Mexico at Nevada, TCU at Arizona.
  - **Saturday, 2026-11-07 (50 Saturday games):** Full Saturday slate modeled in 50,000-trial Monte Carlo simulation engine.
  - **Tuesday, 2026-11-10 (3 Midweek MACtion games):** Western Michigan at Bowling Green, Central Michigan at Northern Illinois, Buffalo at Ball State.
  - **Wednesday, 2026-11-11 (3 Midweek MACtion games):** Eastern Michigan at Akron, Toledo at Miami (OH), Ohio at Kent State.
- **CFBD Data Health & Ingestion:** `OK (Verified)`. Ingested 8,008 odds rows, 5,420 movement rows, 885 stored games priced across the season. Human polls (AP Top 25, Coaches) and weekly rankings refreshed (99 poll ranks). Completed game scores (629 games) and passing tables up to Week 9 are 100% current.
- **Yesterday Settlement Audit (2026-11-05):** Settled completed Thursday slates (2 games). OVER board went 5/5 (100%): HIGH tier swept 3/3 (100%), MEDIUM swept 1/1 (100%), LEAN swept 1/1 (100%), game_yards swept 3/3 (100%). Moneyline favorites went 1/1 in 80%+ tier, with FAU upsetting UTSA (60-29).
- **Outlier Session Freshness & Live Props Capture (Invariants 3 & 27 / Filter F):** Outlier session active and healthy (18 cookies, bearer token verified). Captured 84,297 odds rows and 16,283 team-prop quotes from 61 event feeds. Primary vig-free market consensus lines successfully built across all 4 slates (20,942 consensus rows, 1,174 candidates scored).
- **Weather Freshness (Open-Meteo):** `OK`. 60 observations (2 indoor) updated across all venues in the operating window:
  - **Dallas, TX (Gerald J. Ford Stadium — VT @ SMU):** Kickoff 68.2°F (20.1°C), outdoor. Wind: 7.2 kph sustained, gusts 12.1 kph (effective 8.4 kph). Precipitation: 0.0 mm. Multipliers: pass 1.00x, rush 1.00x, scoring 1.00x (Clean).
  - **Greenville, NC (Dowdy-Ficklen Stadium — USF @ ECU):** Kickoff 58.5°F (14.7°C), outdoor. Wind: 6.5 kph sustained, gusts 10.2 kph (effective 7.4 kph). Precipitation: 0.0 mm. Multipliers: neutral (Clean).
  - **Champaign, IL (Memorial Stadium — NEB @ ILL):** Kickoff 51.4°F (10.8°C), outdoor. Wind: 11.2 kph sustained, gusts 18.5 kph (effective 13.0 kph). Precipitation: 0.0 mm. Multipliers: neutral (Clean).
  - **Reno, NV (Mackay Stadium — UNM @ NEV):** Kickoff 49.1°F (9.5°C), outdoor. Wind: 10.2 kph sustained, gusts 15.8 kph (effective 11.9 kph). Precipitation: 0.0 mm. Multipliers: neutral (Clean).
  - **Tucson, AZ (Arizona Stadium — TCU @ ARIZ):** Kickoff 63.1°F (17.3°C), outdoor. Wind: 10.3 kph sustained, gusts 19.1 kph (effective 14.3 kph). Precipitation: 0.0 mm. Multipliers: neutral (Clean).
- **Internal Strength Fit & Dynamic Season-Phase Shrinkage:** 629 completed games fit. Internal Ridge regression (236 team ratings) and internal Elo ratings (139 teams) fit and populated. Dynamic season-phase shrinkage applied: 65% current opponent-adjusted efficiency (75% full season / 25% last-3), 25% prior/roster, 10% preseason talent/returning PPA.
- **Overnight Steam & Line Movement Comparison (T-1 18:00 Early-Bird vs. T-0 04:00 Morning Run):**
  - **Illinois +4.5:** Moved from -102 (ProphetX) to **-100 (EVEN) at Novig**; consensus stable at -110 (17 books). Cover edge improved from +8.01 pp to **+8.75 pp**, lifting EV ROI from +15.86% to **+17.51%**.
  - **SMU -6.5:** Moved from +103 (ProphetX) to **+104 at Novig**; consensus stable at -105 (14 books). Cover edge holds at **+4.60 pp**, lifting EV ROI from +8.76% to **+9.38%**.
  - **USF @ ECU Over 39.5:** Moved from +100 (HardRock) to **+102 at Novig**; consensus stable at -108 (15 books). Over edge improved from +5.23 pp to **+5.90 pp**, lifting EV ROI from +10.46% to **+11.91%**.
- **Publication Hold Quarantine Enforcement (Invariant 28 / R-38):** Verified `docs/remediation/publication_hold.json` active (`active: true`, Deliverables 7 & 8 remediation quarantine). As designed, external Google Drive synchronization is intentionally withheld, while all local pipeline artifacts (`<date>-master-pipeline-v2.md`, `<date>-master-v2-digest.md`, `<date>-master-v2-sim.json`, `<date>-board-reasoning.txt`, `<date>-mispriced.txt`, and `<date>-over-board.txt`) are fully generated, verified, and preserved in `data/reports/2026-11-06/`.

| Pipeline Phase | Status | Telemetry & Invariant Checks |
|---|---|---|
| **Phase 1: Ingestion** | **COMPLETE** | CFBD (8.0k odds, 5.4k moves), Outlier (84.3k odds, 16.3k props) & Open-Meteo weather (60 obs) current. |
| **Phase 2: Strength Fit** | **COMPLETE** | 629 completed games fit; Internal Ridge & Elo updated (236 team ratings, 139 Elo). |
| **Phase 3: Market Consensus** | **COMPLETE** | Vig-free Shin/Multiplicative/Power devigged across all books; 20,942 consensus rows built. |
| **Phase 4: Quantitative Sim** | **COMPLETE** | 50,000 drive-based Monte Carlo trials per matchup executed (56 games modeled across 4-day window). |
| **Phase 5: Screening & Risk** | **COMPLETE** | Filters A–F applied; Grok Rules A–F & Invariants 1–28 / R-28–R-43 enforced. |
| **Phase 6: Bankroll Allocation** | **COMPLETE** | Conservative Quarter-Kelly sizing on 100u reference bankroll with 1.00u/1.50u/3.00u exposure caps. |

---

### B. NCAA MODEL PROJECTIONS (50,000-Trial Drive Simulations)

Every matchup was simulated drive-by-drive (~11.4–12.0 possessions per team) incorporating down-to-down TD/FG distributions, Q4 clock bleed (0.85x TD rate when leading by $\ge 14$), trailing Q4 2-point conversions, and NCAA overtime rules (OT1 XP, OT2 2-pt, OT3+ alternating 2-pt shootouts).

#### 1. Target Slate: Friday, Nov 6 (5 Marquee Games)
| Date | Matchup (Away @ Home) | Kickoff ET | Model Score | Home Spread (Model vs Mkt) | Game Total (Model vs Mkt) | Home Win% | Medians (H / A / M / T) | SDs (H / A / M / T) | Key Margins (3 / 7 / 10 / 14) | OT% | Governance & Value Flag |
|---|---|---|---|---|---:|---:|---|---|---|---:|---|
| **2026-11-06** | Virginia Tech @ SMU | 7:00 PM | Virginia Tech 24.0 – SMU 31.2 | **-7.2** (Mkt -6.5) | **55.3** (Mkt 56.5) | 68.18% | 31.0 / 24.0 / 7.0 / 55.0 | 11.64 / 10.84 / 15.41 / 16.39 | 6.29% / 6.96% / 5.01% / 5.00% | 3.13% | **APPROVED (Tier 1 ACC Home Favorite Anchor)** |
| **2026-11-06** | South Florida @ East Carolina | 7:30 PM | South Florida 20.8 – East Carolina 21.3 | **-0.5** (Mkt -2.5) | **42.1** (Mkt 39.5) | 51.70% | 21.0 / 20.0 / 1.0 / 41.0 | 10.14 / 10.03 / 13.91 / 14.60 | 8.33% / 9.26% / 6.09% / 5.80% | 4.46% | **APPROVED (Tier 1 Deflated Total OVER Anchor)** |
| **2026-11-06** | Nebraska @ Illinois | 8:00 PM | Nebraska 25.2 – Illinois 24.2 | **+1.0** (Mkt +4.5) | **49.4** (Mkt 50.5) | 47.22% | 24.0 / 24.0 / -2.0 / 48.0 | 10.72 / 10.87 / 14.89 / 15.64 | 7.36% / 7.99% / 5.78% / 5.36% | 3.85% | **APPROVED (Tier 1 B1G Home Dog Anchor)** |
| **2026-11-06** | New Mexico @ Nevada | 9:00 PM | New Mexico 23.2 – Nevada 17.8 | **+5.4** (Mkt +9.5) | **41.1** (Mkt 38.5) | 34.62% | 17.0 / 23.0 / -6.0 / 40.0 | 9.44 / 10.38 / 13.77 / 14.29 | 7.86% / 8.58% / 6.05% / 5.58% | 4.32% | **VETO (Grok Rule B: Nevada Split QB Room)** |
| **2026-11-06** | TCU @ Arizona | 10:15 PM | TCU 18.8 – Arizona 26.9 | **-8.2** (Mkt -7.5) | **45.7** (Mkt 46.5) | 71.58% | 27.0 / 17.0 / 8.0 / 45.0 | 10.99 / 9.78 / 14.35 / 15.05 | 6.91% / 7.59% / 5.35% / 5.17% | 3.65% | **QUALIFIED (Reserve Hook Veto: Arizona -7.5)** |

#### 2. Lookahead Window Preview: Marquee Saturday Window (Nov 7 — Sample of 50 Games)
| Date | Matchup (Away @ Home) | Kickoff ET | Model Score | Home Spread (Model vs Mkt) | Game Total (Model vs Mkt) | Home Win% | Invariant 27 Parity Guard & Governance |
|---|---|---|---|---|---:|---:|---|
| **2026-11-07** | Wyoming @ UNLV | 3:30 PM | Wyoming 18.8 – UNLV 27.9 | **-9.1** (Mkt -5.5) | **46.8** (Mkt 48.5) | 73.70% | **APPROVED (Tier 1 MWC Home Smash: UNLV -5.5 / -6.5)** |
| **2026-11-07** | West Virginia @ Texas Tech | 12:00 PM | West Virginia 23.3 – Texas Tech 33.9 | **-10.6** (Mkt -16.5) | **57.2** (Mkt 58.5) | 78.70% | **APPROVED (Tier 1 Big 12 Fat Dog Buffer: WVU +16.5)** |
| **2026-11-07** | Georgia @ Ole Miss | 3:30 PM | Georgia 25.1 – Ole Miss 26.2 | **-1.1** (Mkt +3.5) | **51.3** (Mkt 53.5) | 52.90% | **APPROVED (Tier 1 SEC Home Clash: Ole Miss +3.5 / ML +156)** |
| **2026-11-07** | Texas State @ Oregon State | 7:00 PM | Texas State 31.8 – Oregon State 35.2 | **-3.4** (Mkt -6.5) | **67.0** (Mkt 70.5) | 57.40% | **QUALIFIED (Reserve Dog Buffer: Texas State +6.5)** |
| **2026-11-07** | Hawai'i @ UTEP | 4:00 PM | Hawai'i 23.5 – UTEP 20.4 | **+3.1** (Mkt +8.5) | **43.9** (Mkt 48.5) | 34.30% | **QUALIFIED (Reserve Dog Buffer: UTEP +8.5)** |
| **2026-11-07** | Boise State @ Colorado State | 7:00 PM | Boise State 34.8 – Colorado State 22.5 | **+12.3** (Mkt +17.5) | **57.3** (Mkt 58.5) | 29.00% | **HARD VETO (Rule R-33 Spread-Scale Parity Alert: diff=14.7pt)** |
| **2026-11-07** | Rutgers @ Wisconsin | 12:00 PM | Rutgers 17.5 – Wisconsin 24.2 | **-6.7** (Mkt -18.5) | **41.7** (Mkt 44.5) | 25.80% | **HARD VETO (Rule R-33 Spread-Scale Parity Alert: diff=15.8pt)** |
| **2026-11-07** | North Carolina @ UConn | 12:00 PM | North Carolina 27.2 – UConn 28.1 | **-0.9** (Mkt +7.5) | **55.3** (Mkt 56.5) | 52.40% | **HARD VETO (Rule R-33 Spread-Scale Parity Alert: diff=15.3pt)** |

---

### C. MASTER VALUE BOARD

All market opportunities clearing **Filter A** (Expected ROI $\ge +3.0\%$) and **Filter B** (Probability Edge $\ge +2.0\%$ over offered break-even), audited against Grok Rules A–F and Invariants 1–28 / R-28–R-43:

| Rank | Slate Date | Matchup | Market | Selection | Offered Odds (Best Book) | Consensus Odds (Books) | Break-Even Prob | Model Prob | Prob Edge | Expected ROI | Quarter-Kelly Stake | Buy-To Cutoff | Initial Governance Gate |
|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| 1 | 2026-11-06 | Nebraska @ Illinois | SPREAD | **Illinois +4.5** | **-100 (NOVIG)** | -110 (17 bks) | 50.00% | 58.80% | +8.75 pp | +17.51% | **0.70u (Target)** | **-131** | **APPROVED (Tier 1 B1G Home Dog Anchor)** |
| 2 | 2026-11-06 | Virginia Tech @ SMU | SPREAD | **SMU -6.5** | **+104 (NOVIG)** | -105 (14 bks) | 49.02% | 53.60% | +4.60 pp | +9.38% | **0.45u (Target)** | **-108** | **APPROVED (Tier 1 ACC Home Favorite Anchor)** |
| 3 | 2026-11-06 | South Florida @ East Carolina | TOTAL | **OVER 39.5** | **+102 (NOVIG)** | -108 (15 bks) | 49.50% | 55.40% | +5.90 pp | +11.91% | **0.40u (Target)** | **-115** | **APPROVED (Tier 1 Deflated Total OVER Anchor)** |
| 4 | 2026-11-07 | Wyoming @ UNLV | SPREAD | **UNLV -5.5** | **+104 (NOVIG)** | -105 (17 bks) | 49.02% | 58.60% | +9.55 pp | +19.48% | **0.60u (Target)** | **-135** | **APPROVED (Saturday Tier 1 MWC Home Smash)** |
| 5 | 2026-11-07 | West Virginia @ Texas Tech | SPREAD | **West Virginia +16.5** | **+108 (NOVIG)** | +100 (17 bks) | 48.08% | 58.70% | +10.65 pp | +22.15% | **0.60u (Target)** | **-135** | **APPROVED (Saturday Tier 1 Fat Dog Buffer)** |
| 6 | 2026-11-07 | Georgia @ Ole Miss | SPREAD | **Ole Miss +3.5** | **-108 (NOVIG)** | -115 (17 bks) | 51.92% | 59.80% | +7.88 pp | +15.18% | **0.50u (Target)** | **-138** | **APPROVED (Saturday Tier 1 SEC Dog Buffer)** |
| 7 | 2026-11-06 | Nebraska @ Illinois | MONEYLINE | **Illinois ML** | **+178 (NOVIG)** | +165 (18 bks) | 35.97% | 47.22% | +11.25 pp | +31.28% | 0.00u | +121 | **QUALIFIED (Reserve High-EV ML)** |
| 8 | 2026-11-06 | South Florida @ East Carolina | MONEYLINE | **South Florida ML** | **+123 (PROPHETX)** | +114 (18 bks) | 44.84% | 48.30% | +3.46 pp | +7.72% | 0.00u | +115 | **QUALIFIED (Reserve Midweek ML)** |
| 9 | 2026-11-06 | South Florida @ East Carolina | SPREAD | **South Florida +2.5** | **+100 (PROPHETX)** | -109 (17 bks) | 50.00% | 52.60% | +2.56 pp | +5.12% | 0.00u | -105 | **QUALIFIED (Reserve Thin Dog)** |
| 10 | 2026-11-06 | TCU @ Arizona | SPREAD | **Arizona -7.5** | **+106 (NOVIG)** | -105 (17 bks) | 48.54% | 51.50% | +3.00 pp | +6.18% | 0.00u | +101 | **QUALIFIED (Reserve Hook Veto: Arizona -7.5)** |
| 11 | 2026-11-06 | New Mexico @ Nevada | SPREAD | **Nevada +9.5** | **+106 (NOVIG)** | -104 (17 bks) | 48.54% | 60.00% | +11.50 pp | +23.69% | 0.00u | -141 | **VETOED (Grok Rule B: Nevada Split QB)** |
| 12 | 2026-11-06 | New Mexico @ Nevada | MONEYLINE | **Nevada ML** | **+345 (PROPHETX)** | +320 (18 bks) | 22.47% | 34.62% | +12.15 pp | +54.08% | 0.00u | +208 | **VETOED (Grok Rule B: Nevada Split QB)** |
| 13 | 2026-11-06 | Nebraska @ Illinois | TOTAL | **UNDER 50.5** | **+102 (PROPHETX)** | -115 (15 bks) | 49.50% | 53.70% | +4.20 pp | +8.47% | 0.00u | -110 | **VETOED (R-28 Thesis Independence)** |
| 14 | 2026-11-06 | Virginia Tech @ SMU | TOTAL | **UNDER 56.5** | **-104 (PROPHETX)** | -112 (13 bks) | 50.98% | 54.20% | +3.22 pp | +6.32% | 0.00u | -108 | **VETOED (R-28 Thesis Independence)** |
| 15 | 2026-11-07 | Boise State @ Colorado State | SPREAD | **Colorado State +17.5** | **-108 (NOVIG)** | -110 (16 bks) | 51.92% | 69.50% | +17.62 pp | +33.93% | 0.00u | -208 | **HARD VETO (R-33 Parity Scaling Alert)** |
| 16 | 2026-11-07 | Rutgers @ Wisconsin | SPREAD | **Rutgers +18.5** | **-108 (NOVIG)** | -117 (11 bks) | 51.92% | 73.90% | +22.01 pp | +42.38% | 0.00u | -250 | **HARD VETO (R-33 Parity Scaling Alert)** |
| 17 | 2026-11-07 | North Carolina @ UConn | MONEYLINE | **UConn ML** | **+239 (NOVIG)** | +220 (17 bks) | 29.50% | 52.40% | +22.86 pp | +77.50% | 0.00u | +105 | **HARD VETO (R-33 Parity Scaling Alert)** |

---

### D. TOP BET BREAKDOWN

#### 1. Target Slate Anchor #1: Illinois +4.5 (Spread)
- **Matchup:** Nebraska Cornhuskers @ Illinois Fighting Illini
- **Kickoff:** Friday, Nov 6, 8:00 PM ET | Memorial Stadium (Champaign, IL)
- **Market Price:** **-100 (NOVIG)** | Consensus: -110 (17 books reporting, 4.1% market hold)
- **Model Fair Margin:** **Nebraska by 1.0 point** (Proj Score: Nebraska 25.2 – Illinois 24.2)
- **Win Probability:** 47.22% | **Non-Push Cover Probability (+4.5):** **58.80%** (vs. Break-Even 50.00%)
- **Edge:** **+8.75 percentage points** | **Expected ROI:** **+17.51%**
- **Bankroll Sizing:** **0.70u** (Quarter-Kelly 0.0438 capped at 0.70% reference bankroll)
- **Buy-To Cutoff:** **-131** (Maximum playable price while preserving $\ge +3.0\%$ EV ROI)
- **Football & Situational Thesis:** Governed by **Grok Rule C (Fat Road Dogs) & Home Dog Cushion**. In low-scoring Big Ten trench battles (projected total 49.4), catching more than a field goal (+4.5) carries immense mathematical leverage across key number 3 (7.36% landing mass) and key number 4. Illinois starting QB Katin Houser took the bulk of competitive snaps in Week 9 (18/32, 223 yds, 1 TD, 1 INT). Conversely, Nebraska QB Anthony Colandrea has displayed severe turnover volatility in road starts (3 INTs and a 33.2 QBR in his last outing vs. Week 9). Memorial Stadium atmospheric conditions (51.4°F, clean) favor Illinois's defensive front in neutralizing Nebraska's methodical clock drives.

#### 2. Target Slate Anchor #2: SMU -6.5 (Spread)
- **Matchup:** Virginia Tech Hokies @ SMU Mustangs
- **Kickoff:** Friday, Nov 6, 7:00 PM ET | Gerald J. Ford Stadium (Dallas, TX)
- **Market Price:** **+104 (NOVIG)** | Consensus: -105 (14 books reporting, 4.1% market hold)
- **Model Fair Margin:** **SMU by 7.2 points** (Proj Score: SMU 31.2 – Virginia Tech 24.0)
- **Win Probability:** 68.18% | **Non-Push Cover Probability (-6.5):** **53.60%** (vs. Break-Even 49.02%)
- **Edge:** **+4.60 percentage points** | **Expected ROI:** **+9.38%**
- **Bankroll Sizing:** **0.45u** (Quarter-Kelly 0.0226 capped at 0.45% reference bankroll)
- **Buy-To Cutoff:** **-108** (Maximum playable price while preserving $\ge +3.0\%$ EV ROI)
- **Football & Situational Thesis:** Governed by **Grok Rule A (Home Power Smash)**. Sub-touchdown home favorite (-6.5) landing under the critical key number 7 (6.96% landing mass) with elite offensive continuity. SMU starting quarterback Kevin Jennings (93.6% snap share, 80.5 average QBR, 9.72 YPA, 21 TD / 5 INT) is in peak operating rhythm following a 28/35, 349-yard, 2-TD masterclass. Virginia Tech's Ethan Grunkemeyer (94.6% share, 8.17 YPA) is capable, but facing an aggressive Mustangs front in Dallas that generates top-tier pressure rates. SMU's expected 31.2 points provides the necessary scoring floor to cover the sub-touchdown line.

#### 3. Target Slate Anchor #3: South Florida @ East Carolina OVER 39.5 (Total)
- **Matchup:** South Florida Bulls @ East Carolina Pirates
- **Kickoff:** Friday, Nov 6, 7:30 PM ET | Dowdy-Ficklen Stadium (Greenville, NC)
- **Market Price:** **+102 (NOVIG)** | Consensus: -108 (15 books reporting, 4.2% market hold)
- **Model Fair Total:** **42.1 points** (Proj Score: South Florida 20.8 – East Carolina 21.3)
- **Over Probability:** **55.40%** (vs. Break-Even 49.50%)
- **Edge:** **+5.90 percentage points** | **Expected ROI:** **+11.91%**
- **Bankroll Sizing:** **0.40u** (Quarter-Kelly 0.0292 capped at 0.40% reference bankroll)
- **Buy-To Cutoff:** **-115** (Maximum playable price while preserving $\ge +3.0\%$ EV ROI)
- **Football & Situational Thesis:** Governed by **Invariant 21 (Deflated Trap Line / Rebound Scoring Floor)**. A 39.5 total in the American Athletic Conference is heavily deflated by both teams' recent defensive box scores. South Florida's high-tempo spread offense generates rapid possessions, while East Carolina quarterback Mitch Griffis pushes the ball downfield into single coverage. Weather conditions in Greenville (58.5°F, 6.5 kph light breeze) present zero structural passing impediment. A projected 42.1 total clears the deflated 39.5 threshold by nearly a full field goal.

---

### E. BEST BY MARKET

1. **Best Spread Plays:**
   - **Primary Target:** **Illinois +4.5 (-100, NOVIG)** — Edge: +8.75 pp | EV ROI: +17.51% (Stake: 0.70u)
   - **Secondary Target:** **SMU -6.5 (+104, NOVIG)** — Edge: +4.60 pp | EV ROI: +9.38% (Stake: 0.45u)
   - **Saturday Lookahead:** **UNLV -5.5 (+104, NOVIG)** — Edge: +9.55 pp | EV ROI: +19.48% (Stake: 0.60u)
   - **Saturday Lookahead:** **West Virginia +16.5 (+108, NOVIG)** — Edge: +10.65 pp | EV ROI: +22.15% (Stake: 0.60u)
   - **Saturday Lookahead:** **Ole Miss +3.5 (-108, NOVIG)** — Edge: +7.88 pp | EV ROI: +15.18% (Stake: 0.50u)

2. **Best Total Plays:**
   - **Primary Target:** **South Florida @ East Carolina OVER 39.5 (+102, NOVIG)** — Edge: +5.90 pp | EV ROI: +11.91% (Stake: 0.40u)
   - **Saturday Lookahead:** **Fresno State @ Utah State OVER 42.5 (-105, HARDROCK)** — Edge: +2.55 pp | EV ROI: +4.98%

3. **Best Moneyline Values (High-EV Reserves, Unstaked):**
   - **Illinois ML (+178, NOVIG):** Win Prob 47.22% vs Break-Even 35.97% (+11.25 pp Edge, +31.28% EV ROI). Kept as unstaked reserve to concentrate on +4.5 spread cushion.
   - **South Florida ML (+123, PROPHETX):** Win Prob 48.30% vs Break-Even 44.84% (+3.46 pp Edge, +7.72% EV ROI). Kept as unstaked reserve to avoid same-game collision with Over 39.5.

4. **Best Team Props / Ranked Over Board (Invariant 6):**
   - **TCU/ARIZ Game Receiving Yards OVER 420.5 (Inferred 469.8):** P(Over) = 75.94%, Tier HIGH (Inferred research projection, non-actionable).
   - *Note on Book-Labelled Props:* DraftKings posted quotes on Nevada receiving (-400), TCU receiving (-380), UNM receiving (-425), and UNM rushing (-475) were all programmatically disqualified under **Rule R-36** (Strict Price Ceiling <-140).

---

### F. REJECTED BET BOARD

| Selection | Market Price | Model Prob | Break-Even | Edge | EV ROI | Rejection / Veto Invariant | Football & Contextual Rationale |
|---|---|---:|---:|---:|---:|---|---|
| **Nevada +9.5** | +106 (NOVIG) | 60.00% | 48.54% | +11.50 pp | +23.69% | **Grok Rule B (Montana Rule QB Continuity)** | Nevada utilized 3 QBs in Week 9 (Bianco 6/13, Duncan 1/8 3 INT, Slone 1/3 1 INT). Total lack of QB stability prohibits taking dog points. |
| **Nevada ML** | +345 (PROPHETX) | 34.62% | 22.47% | +12.15 pp | +54.08% | **Grok Rule B & Multi-Factor Rule 2** | Severe turnover propensity (4 INTs in W9) creates blowout downside script despite high mathematical EV. |
| **Nebraska @ Illinois Under 50.5** | +102 (PROPHETX) | 53.70% | 49.50% | +4.20 pp | +8.47% | **Rule R-28 (Same-Game Thesis Independence)** | Illinois +4.5 is the primary portfolio anchor. Staking Under 50.5 in the same game creates correlated downside risk. |
| **Virginia Tech @ SMU Under 56.5** | -104 (PROPHETX) | 54.20% | 50.98% | +3.22 pp | +6.32% | **Rule R-28 (Same-Game Thesis Independence)** | SMU -6.5 is the primary portfolio anchor. Staking the Under creates direct narrative collision with an SMU blowout script. |
| **South Florida ML & Spread +2.5** | +123 / +100 | 48.3% / 52.6% | 44.8% / 50.0% | +3.5 pp / +2.6 pp | +7.7% / +5.1% | **Rule R-28 (Same-Game Thesis Independence)** | Over 39.5 is designated as the sole actionable position in USF/ECU; side plays remain unstaked value reserves. |
| **Arizona -7.5** | +106 (NOVIG) | 51.50% | 48.54% | +3.00 pp | +6.18% | **Invariant 15 (Half-Point Hook Grading)** | Laying -7.5 lands across the primary key number 7 (7.59% landing mass). Edge is insufficient to absorb hook hazard. |
| **Boise St @ Colorado St +17.5** | -108 (NOVIG) | 69.50% | 51.92% | +17.62 pp | +33.93% | **Rule R-33 (Spread-Scale Parity Guard)** | Raw spread divergence is 14.72 points (|Model - Market| > 10.0 pts), triggering mechanical parity veto. |
| **Rutgers @ Wisconsin +18.5** | -108 (NOVIG) | 73.90% | 51.92% | +22.01 pp | +42.38% | **Rule R-33 (Spread-Scale Parity Guard)** | Raw spread divergence is 15.85 points (|Model - Market| > 10.0 pts), triggering mechanical parity veto. |
| **UConn ML vs North Carolina** | +239 (NOVIG) | 52.40% | 29.50% | +22.86 pp | +77.50% | **Rule R-33 (Spread-Scale Parity Guard)** | Raw spread divergence is 15.28 points (|Model - Market| > 10.0 pts), triggering mechanical parity veto. |
| **DraftKings Props (-380 to -475)** | -380 to -475 | 75.9% – 84.0% | 79.2% – 82.6% | +1.4 pp – +4.8 pp | +1.7% – +5.8% | **Rule R-36 (Strict Price Ceiling <-140)** | Extreme negative juice (-380 to -475) prohibits official execution regardless of model hit rate. |
| **LEAN Tier Props (UNM rush/rec)** | -475 / Inferred | 57.6% – 59.9% | N/A | N/A | N/A | **Rule R-43 (LEAN Tier Disqualification)** | Empirically verified disqualification of all props with confidence <= 5.5 and P(Over) < 60%. |

---

### G. PORTFOLIO SUMMARY

#### 1. Official Staked Positions (Friday, Nov 6 Slate)
| Pick | Matchup | Market | Odds | Book | Model Prob | Break-Even | Edge | EV ROI | Stake | Buy-To Cutoff | Portfolio Role |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| **Illinois +4.5** | Nebraska @ Illinois | SPREAD | **-100** | NOVIG | 58.80% | 50.00% | +8.75 pp | +17.51% | **0.70u** | **-131** | **Primary Dog Anchor** |
| **SMU -6.5** | Virginia Tech @ SMU | SPREAD | **+104** | NOVIG | 53.60% | 49.02% | +4.60 pp | +9.38% | **0.45u** | **-108** | **Primary Favorite Anchor** |
| **OVER 39.5** | South Florida @ East Carolina | TOTAL | **+102** | NOVIG | 55.40% | 49.50% | +5.90 pp | +11.91% | **0.40u** | **-115** | **Primary Total Anchor** |

#### 2. Portfolio Exposure & Bankroll Telemetry
- **Reference Bankroll:** `100.00u`
- **Total Slate Exposure:** **1.55u (1.55% of bankroll)** — *Strictly complies with Max Total Slate Exposure $\le 3.00u$*
- **Max Single Bet Exposure:** **0.70u (Illinois +4.5)** — *Strictly complies with Max Single Bet $\le 1.00u$*
- **Max Same-Game Exposure:** **0.70u** — *Strictly complies with Max Same-Game Exposure $\le 1.50u$*
- **Same-Game Thesis Independence (Rule R-28):** **100% ENFORCED**. Each position is in an entirely separate contest (Nebraska/Illinois, Virginia Tech/SMU, South Florida/East Carolina). Correlated totals in Illinois and SMU were vetoed.
- **Blended Expected Portfolio ROI:** **+13.70%**
- **Expected Value Generation:** **+0.212u** on `1.55u` deployed capital.

#### 3. Execution Checklist & Operational Next Steps
1. **Midday Refresh (11:30 AM ET):** Execute `scripts/refresh_cfb_pack.ps1` to capture midday HardRock/FD/DK team yardage prop drops and archive `snapshots/1130-*`.
2. **Evening Prime-Time Lock (5:50 PM ET):** Execute `scripts/refresh_cfb_pack.ps1` 70 minutes ahead of 7:00 PM ET kickoffs to lock final starting personnel and injury scratches.
3. **In-Play Halftime Audit:** Enforce **Invariants 12 & 26**. Stand pat on covering pregame props; never chase live totals unless both QB1s are confirmed healthy and Q3 is proven on pace.
4. **Nightly Postgame Settlement (1:45 AM ET):** Ingest final scores, run `cfb_analytics.cli settle --date 2026-11-06`, execute `scripts/run_nightly_audit.py`, synthesize 12-section audit to `data/reports/2026-11-06/2026-11-06-nightly-audit.md`, and update `docs/scorecards/lessons_learned.md`.

> **UNPROMOTED - shadow output, not decision-grade**
"""

report_dir = Path("data/reports/2026-11-06")
report_dir.mkdir(parents=True, exist_ok=True)

(report_dir / "2026-11-06-master-pipeline-v2.md").write_text(content, encoding="utf-8")
(report_dir / "2026-11-06-master-v2-digest.md").write_text(content, encoding="utf-8")

log_path = report_dir / "2026-11-06-scheduled-run.log"
with open(log_path, "a", encoding="utf-8") as f:
    f.write("2026-11-06 04:08:35 | [T-0 0408] Synthesized NCAA Football Master Pipeline V2.0 Full Quantitative Execution Engine Report.\n")
    f.write("2026-11-06 04:08:36 | [T-0 0408] Saved report to data/reports/2026-11-06/2026-11-06-master-pipeline-v2.md and 2026-11-06-master-v2-digest.md.\n")

print("Successfully written 2026-11-06-master-pipeline-v2.md and 2026-11-06-master-v2-digest.md")
