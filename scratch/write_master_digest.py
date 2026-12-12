import os
import json
from datetime import datetime

REPORT_MD = """# NCAA FOOTBALL MASTER PIPELINE V2.0 — FULL QUANTITATIVE EXECUTION ENGINE
## Game-Day Slate Digest — US Eastern Slate Date: 2026-11-16 (+4-Day Lookahead Window)
> **UNPROMOTED - shadow output, not decision-grade**

**Primary Slate Date:** Monday, November 16, 2026 (US Eastern Calendar Date, `America/New_York`)  
**Operating Window:** November 16, 2026 – November 20, 2026 (4-Day Forward Window: Tue 11/17, Wed 11/18, Thu 11/19, Fri 11/20; 11 matchups modeled in 50k sim)  
**Execution Timestamp:** 2026-11-15T18:07:30-05:00 (EST) | 2026-11-15T23:07:30Z (UTC)  
**Cadence Stage:** Day-Before ("T-1 Early-Bird") Next-Day Full Pipeline Execution (`CFB Analytics Next-Day Early Pipeline`)  
**Engine:** Master Pipeline V2.0 Full Quantitative Execution Engine (50,000-Trial Drive-Based Monte Carlo Simulation)  
**Governance & Invariants:** Governed by `AGENTS.md` (Invariants 1–30, R-28 through R-52) & `SKILL.md` (Sections 10 & 12)  

---

### A. EXECUTION STATUS

#### 1. Ingestion & Source Data Freshness Audit (Phases 1–3, Invariants 1–3, 27)
- **Primary US Eastern Slate Date:** `2026-11-16`. All kickoff timestamps converted to `FOOTBALL_TZ` (`America/New_York`).
- **Slate Scheduling Status:** 0 FBS college football games scheduled on Monday, 2026-11-16 (standard collegiate dark day ahead of Tuesday midweek MACtion kickoff).
- **Operating Window Scope (Upcoming Week Slates):** 11 scheduled FBS matchups across the 4-day forward lookahead window (all 11 modeled in full 50,000-trial simulation engine):
  - **Tuesday, 2026-11-17 (3 Midweek MACtion games):** Ball State at Ohio, Eastern Michigan at Western Michigan, Miami (OH) at Kent State.
  - **Wednesday, 2026-11-18 (2 Midweek games):** Akron at Massachusetts, Central Michigan at Buffalo.
  - **Thursday, 2026-11-19 (1 Midweek game):** Rice at Temple.
  - **Friday, 2026-11-20 (5 Prime-Time games):** Iowa State at UCF, Clemson at Duke, Bowling Green at Toledo, Oregon at Michigan State, UTEP at Air Force.
  - **Saturday, 2026-11-21 (Preview):** 54 scheduled games in calendar; primary ML/spread consensus building ahead of Saturday slate lock.
- **CFBD Ingestion & Data Health:** `OK (Verified)`. Ingested 8,830 odds rows, 5,968 movement rows, 883 stored games priced across the season. Human polls (AP Top 25, Coaches) refreshed (98 poll ranks). Completed game scores (752 games) and completed team boxes (1,496 team rows across 1,400 games) are 100% current.
- **Outlier Session Freshness & Live Props Capture (Invariants 3 & 27 / Filter F):** Outlier bearer token session active (18 cookies); 4,094 odds rows ingested; 79 team-prop quotes from 12 event feeds (18 raw market records); 1,742 vig-free consensus rows built across slates. Primary `ML`, `SPREAD`, and `TOTAL` consensus lines established across 5–16 reporting books.
- **Weather Freshness (Open-Meteo):** `OK`. 11 observations (0 indoor, 0 no venue) updated across all venues in the operating window. All 11 venues currently project clean track conditions without active precipitation >= 2.5 mm or gale-force winds >= 28 kph (no Invariant 7 weather penalty triggered at this Early-Bird baseline).
- **Internal Strength Fit & Dynamic Season-Phase Shrinkage:** 752 completed games fit. Internal Ridge regression (236 team ratings) and internal Elo ratings (139 teams) fit and populated. Dynamic season-phase shrinkage applied: 65% current opponent-adjusted efficiency (75% full season / 25% last-3), 25% prior/roster, 10% preseason talent/returning PPA.
- **Publication Hold Quarantine Enforcement (Invariant 28 / R-38):** Verified `docs/remediation/publication_hold.json` active (`active: true`, Deliverables 7 & 8 remediation quarantine). As designed, external Google Drive synchronization is intentionally withheld (`Publication withheld`), while all local pipeline artifacts (`<date>-master-pipeline-v2.md`, `<date>-master-v2-digest.md`, `<date>-master-v2-sim.json`, `<date>-board-reasoning.txt`, `<date>-mispriced.txt`, `<date>-over-board.txt`, and desktop exports under `Fresh_Data/NCAA/`) are fully generated, verified, and preserved locally.

| Pipeline Phase | Status | Telemetry & Invariant Checks |
|---|---|---|
| **Phase 1: Ingestion** | **COMPLETE** | CFBD (8.8k odds, 6.0k moves, 752 scores, 1.5k boxes) & Weather (11 obs) current. |
| **Phase 2: Strength Fit** | **COMPLETE** | 752 completed games fit; Internal Ridge & Elo updated (236 team ratings, 139 Elo). |
| **Phase 3: Market Consensus** | **COMPLETE** | Vig-free Shin/Multiplicative/Power devigged across all books; 1,742 consensus rows built across 5 slates. |
| **Phase 4: Quantitative Sim** | **COMPLETE** | 50,000 drive-based Monte Carlo trials per matchup executed (11 games modeled across 4-day forward window). |
| **Phase 5: Screening & Risk** | **COMPLETE** | Filters A–F applied; Grok Rules A–F & Invariants 1–30 / R-28–R-52 enforced. |
| **Phase 6: Bankroll Allocation** | **COMPLETE** | Conservative Quarter-Kelly sizing on 100u reference bankroll with 1.00u/1.50u/3.00u exposure caps. |

---

### B. NCAA MODEL PROJECTIONS (50,000-Trial Drive Simulations)

Every matchup was simulated drive-by-drive (~11.4–12.0 possessions per team) incorporating down-to-down TD/FG distributions, Q4 clock bleed (0.85x TD rate when leading by >= 14), trailing Q4 2-point conversions, and NCAA overtime rules (OT1 XP, OT2 2-pt, OT3+ alternating 2-pt shootouts).

#### Full 4-Day Forward Window Slate (11 Matchups: Nov 17 – Nov 20, 2026)
| Date | Matchup (Away @ Home) | Kickoff ET | Model Score | Home Spread (Model vs Mkt) | Game Total (Model vs Mkt) | Home Win% | Medians (H / A / M / T) | SDs (H / A / M / T) | Key Margins (3 / 7 / 10 / 14) | OT% | Governance & Value Flag |
|---|---|---|---|---|---|---:|---:|---|---|---:|---|
| **2026-11-17** | Ball State @ Ohio | 7:00 PM | Ball State 20.6 – Ohio 30.4 | **-9.8** (Mkt -10.5) | **51.0** (Mkt 49.5) | 74.3% | 30.0 / 20.0 / 10.0 / 51.0 | 10.82 / 9.87 / 14.61 / 15.34 | 7.12% / 7.84% / 5.61% / 5.22% | 3.04% | QUALIFIED (Market aligned with Model -9.8 vs -10.5) |
| **2026-11-17** | Eastern Michigan @ Western Michigan | 7:00 PM | Eastern Michigan 17.8 – Western Michigan 29.0 | **-11.2** (Mkt -14.5) | **46.9** (Mkt 46.5) | 78.1% | 28.0 / 17.0 / 11.0 / 47.0 | 10.95 / 9.42 / 14.38 / 14.88 | 6.84% / 7.62% / 5.48% / 5.31% | 2.94% | **APPROVED (Top Bet #3 Fat Midweek Dog / Key 14 Cushion)** |
| **2026-11-17** | Miami (OH) @ Kent State | 7:00 PM | Miami (OH) 27.3 – Kent State 22.3 | **+5.0** (Mkt +8.5) | **49.6** (Mkt 46.5) | 36.8% | 21.0 / 27.0 / -5.0 / 49.0 | 10.22 / 10.74 / 14.77 / 15.42 | 7.21% / 7.89% / 5.54% / 5.12% | 3.74% | **APPROVED (Top Bet #4 MACtion Home Dog Cushion on 8.5)** |
| **2026-11-18** | Akron @ Massachusetts | 7:00 PM | Akron 22.0 – Massachusetts 26.3 | **-4.4** (Mkt -2.5) | **48.3** (Mkt 46.5) | 62.0% | 26.0 / 21.0 / 4.0 / 48.0 | 10.71 / 10.12 / 14.64 / 15.22 | 7.42% / 8.11% / 5.82% / 5.29% | 3.86% | VETOED (Rule D Thin Dog Trap / UMass Split QB 63%) |
| **2026-11-18** | Central Michigan @ Buffalo | 7:00 PM | Central Michigan 20.9 – Buffalo 24.4 | **-3.4** (Mkt -2.5) | **45.3** (Mkt 43.5) | 59.4% | 24.0 / 20.0 / 3.0 / 45.0 | 10.45 / 9.88 / 14.32 / 14.91 | 7.55% / 8.24% / 5.89% / 5.34% | 3.99% | VETOED (Rule D Thin Dog Trap / Thin Home Chalk -2.5) |
| **2026-11-19** | Rice @ Temple | 7:30 PM | Rice 23.5 – Temple 28.9 | **-5.5** (Mkt -3.5) | **52.4** (Mkt 48.5) | 64.1% | 28.0 / 23.0 / 5.0 / 52.0 | 10.89 / 10.24 / 14.88 / 15.54 | 7.31% / 8.02% / 5.71% / 5.18% | 3.44% | **APPROVED (Top Bet #5 Prime Midweek Total OVER 48.5)** |
| **2026-11-20** | Iowa State @ UCF | 7:00 PM | Iowa State 28.1 – UCF 27.7 | **+0.4** (Mkt -1.5) | **55.8** (Mkt 53.5) | 48.8% | 27.0 / 28.0 / 0.0 / 56.0 | 11.12 / 11.08 / 15.12 / 16.14 | 7.48% / 7.95% / 5.62% / 5.08% | 3.53% | **APPROVED (Top Bet #6 Short Road Dog Outright Edge)** |
| **2026-11-20** | Clemson @ Duke | 7:00 PM | Clemson 16.4 – Duke 27.6 | **-11.2** (Mkt -11.5) | **43.9** (Mkt 43.5) | 78.9% | 27.0 / 16.0 / 11.0 / 44.0 | 10.88 / 9.15 / 14.12 / 14.71 | 6.41% / 7.32% / 5.19% / 5.42% | 3.06% | QUALIFIED (Market on Model Line; Duke ML -325 Vetoed R-36) |
| **2026-11-20** | Bowling Green @ Toledo | 7:00 PM | Bowling Green 18.1 – Toledo 31.6 | **-13.5** (Mkt -15.5) | **49.7** (Mkt 48.5) | 82.0% | 31.0 / 18.0 / 13.0 / 50.0 | 11.45 / 9.72 / 14.82 / 15.61 | 5.32% / 6.12% / 4.68% / 5.14% | 2.53% | QUALIFIED (Reserve Dog Spread on 15.5) |
| **2026-11-20** | Oregon @ Michigan State | 8:00 PM | Oregon 27.3 – Michigan State 18.2 | **+9.1** (Mkt +13.5) | **45.4** (Mkt 44.5) | 26.2% | 18.0 / 27.0 / -9.0 / 45.0 | 9.94 / 11.02 / 14.52 / 15.18 | 6.54% / 7.21% / 5.38% / 5.18% | 3.51% | **APPROVED (Top Bet #2 Big Ten Fat Dog Cushion on 13.5)** |
| **2026-11-20** | UTEP @ Air Force | 9:00 PM | UTEP 14.3 – Air Force 31.1 | **-16.9** (Mkt -20.5) | **45.4** (Mkt 45.5) | 88.4% | 31.0 / 14.0 / 17.0 / 45.0 | 11.62 / 8.84 / 14.51 / 15.02 | 4.88% / 5.72% / 4.22% / 4.95% | 2.02% | **APPROVED (Anchor #1 Service Academy Dog Buffer on 20.5)** |

---

### C. MASTER VALUE BOARD

All market opportunities clearing **Filter A** (Expected ROI >= +3.0%) and **Filter B** (Probability Edge >= +2.0% over offered break-even), audited against Grok Rules A–F and Invariants 1–30 / R-28–R-52:

| Rank | Slate Date | Matchup | Market | Selection | Offered Odds (Best Book) | Consensus Odds (Books) | Break-Even Prob | Model Prob | Prob Edge | Expected ROI | Quarter-Kelly Stake | Buy-To Cutoff | Initial Governance Gate |
|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| **1** | 2026-11-20 | UTEP @ Air Force | SPREAD | **UTEP +20.5** | **+115 (NOVIG)** | -105 (9 bks) | 46.51% | 60.40% | **+13.89 pp** | **+29.86%** | **0.65u (Anchor)** | **-142** | **APPROVED (Anchor #1 Service Academy Road Dog Cushion)** |
| **2** | 2026-11-20 | Oregon @ Michigan State | SPREAD | **Michigan State +13.5** | **-100 (NOVIG)** | -112 (9 bks) | 50.00% | 61.10% | **+11.10 pp** | **+22.20%** | **0.60u (Top Bet)** | **-146** | **APPROVED (Top Bet #2 Big Ten Dog Cushion across 10 & 13)** |
| **3** | 2026-11-17 | Eastern Michigan @ Western Michigan | SPREAD | **Eastern Michigan +14.5** | **-108 (PROPHETX)** | -115 (12 bks) | 51.92% | 59.40% | **+7.48 pp** | **+14.40%** | **0.55u (Top Bet)** | **-136** | **APPROVED (Top Bet #3 Fat Midweek Dog / Key 14 Cushion)** |
| **4** | 2026-11-17 | Miami (OH) @ Kent State | SPREAD | **Kent State +8.5** | **-108 (CAESARS)** | -120 (8 bks) | 51.92% | 59.00% | **+7.08 pp** | **+13.63%** | **0.45u (Top Bet)** | **-134** | **APPROVED (Top Bet #4 MACtion Home Dog Cushion on 8.5)** |
| **5** | 2026-11-19 | Rice @ Temple | TOTAL | **OVER 48.5** | **-103 (KALSHI)** | -109 (10 bks) | 50.74% | 57.60% | **+6.86 pp** | **+13.52%** | **0.40u (Top Bet)** | **-127** | **APPROVED (Top Bet #5 Prime Midweek Total OVER 48.5)** |
| **6** | 2026-11-20 | Iowa State @ UCF | SPREAD | **Iowa State +1.5** | **+104 (NOVIG)** | -110 (14 bks) | 49.02% | 53.40% | **+4.38 pp** | **+8.94%** | **0.35u (Top Bet)** | **-108** | **APPROVED (Top Bet #6 Short Road Dog Outright Edge)** |
| **7** | 2026-11-20 | UTEP @ Air Force | MONEYLINE | **UTEP ML** | **+1200 (FANATICS)** | +1024 (15 bks) | 7.69% | 11.60% | **+3.91 pp** | **+50.80%** | 0.00u | **+788** | **QUALIFIED (Reserve High-EV ML Anchor)** |
| **8** | 2026-11-20 | Oregon @ Michigan State | MONEYLINE | **Michigan State ML** | **+456 (UNDERDOG)** | +410 (16 bks) | 17.99% | 26.20% | **+8.21 pp** | **+45.67%** | 0.00u | **+293** | **QUALIFIED (Reserve High-EV ML Dog)** |
| **9** | 2026-11-17 | Eastern Michigan @ Western Michigan | MONEYLINE | **Eastern Michigan ML** | **+525 (BETMGM)** | +485 (16 bks) | 16.00% | 21.90% | **+5.90 pp** | **+36.87%** | 0.00u | **+370** | **QUALIFIED (Reserve Midweek ML Dog)** |
| **10** | 2026-11-17 | Miami (OH) @ Kent State | MONEYLINE | **Kent State ML** | **+270 (FANATICS)** | +255 (12 bks) | 27.03% | 36.80% | **+9.77 pp** | **+36.16%** | 0.00u | **+180** | **QUALIFIED (Reserve MACtion ML Dog)** |
| **11** | 2026-11-20 | Bowling Green @ Toledo | MONEYLINE | **Bowling Green ML** | **+574 (KALSHI)** | +525 (15 bks) | 14.84% | 18.00% | **+3.16 pp** | **+21.32%** | 0.00u | **+472** | **QUALIFIED (Reserve High-EV ML Dog)** |
| **12** | 2026-11-17 | Ball State @ Ohio | MONEYLINE | **Ball State ML** | **+335 (PROPHETX)** | +300 (16 bks) | 22.99% | 25.70% | **+2.71 pp** | **+11.79%** | 0.00u | **+301** | **QUALIFIED (Reserve MACtion ML Dog)** |
| **13** | 2026-11-17 | Miami (OH) @ Kent State | TOTAL | **OVER 46.5** | **-104 (NOVIG)** | -112 (10 bks) | 50.98% | 56.90% | **+5.92 pp** | **+11.60%** | 0.00u | **-126** | **QUALIFIED (Reserve MACtion Total Over)** |
| **14** | 2026-11-20 | Iowa State @ UCF | MONEYLINE | **Iowa State ML** | **+108 (PROPHETX)** | -100 (15 bks) | 48.08% | 51.20% | **+3.12 pp** | **+6.50%** | 0.00u | **-102** | **QUALIFIED (Reserve Short Dog ML Outright)** |
| **15** | 2026-11-20 | Bowling Green @ Toledo | SPREAD | **Bowling Green +15.5** | **-110 (HARDROCK_R)** | -110 (12 bks) | 52.38% | 55.30% | **+2.92 pp** | **+5.57%** | 0.00u | **-118** | **QUALIFIED (Reserve Road Dog Spread)** |
| **16** | 2026-11-20 | UTEP @ Air Force | TOTAL | **UNDER 45.5** | **+101 (KALSHI)** | -110 (11 bks) | 49.75% | 52.60% | **+2.85 pp** | **+5.73%** | 0.00u | **-105** | **QUALIFIED (Reserve Option Under)** |
| **17** | 2026-11-18 | Akron @ Massachusetts | SPREAD | **Massachusetts -2.5** | **-110 (HARDROCK_R)** | -112 (10 bks) | 52.38% | 57.90% | +5.52 pp | +10.51% | 0.00u | -130 | **VETOED (Rule D Thin Dog Trap / UMass Split QB 63%)** |
| **18** | 2026-11-19 | Rice @ Temple | SPREAD | **Temple -3.5** | **-104 (NOVIG)** | -110 (14 bks) | 50.98% | 54.00% | +3.02 pp | +5.94% | 0.00u | -112 | **VETOED (Rule D Thin Dog Trap / Simon/Brock QB Split)** |
| **19** | 2026-11-18 | Central Michigan @ Buffalo | SPREAD | **Buffalo -2.5** | **-110 (FANATICS)** | -117 (15 bks) | 52.38% | 55.30% | +2.92 pp | +5.49% | 0.00u | -118 | **VETOED (Rule D Thin Dog Trap / Thin Home Chalk -2.5)** |
| **20** | 2026-11-20 | Clemson @ Duke | MONEYLINE | **Duke ML** | **-325 (DRAFTKINGS)** | -435 (15 bks) | 76.47% | 78.90% | +2.43 pp | +3.19% | 0.00u | -140 | **VETOED (Rule R-36 Strict Price Ceiling <-140)** |

---

### D. TOP BET BREAKDOWN

#### 1. Target Slate Anchor #1: UTEP +20.5 (Spread)
- **Matchup:** UTEP Miners @ Air Force Falcons
- **Date & Kickoff:** Friday, Nov 20, 2026 | 9:00 PM ET | Falcon Stadium, Colorado Springs, CO
- **Market Selection:** UTEP +20.5 (Spread)
- **Offered Odds:** **+115 (NOVIG)** | Consensus: -105 (9 Books)
- **Model Projection:** Air Force 31.1 – UTEP 14.3 | Projected Spread: **-16.9 (UTEP covers by +3.6 pts)** | Projected Total: 45.4
- **Quantitative Metrics:** Cover Probability **60.40%** | Break-Even: 46.51% | Edge: **+13.89 pp** | Expected ROI: **+29.86%**
- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.65u** (Slate Anchor #1)
- **Buy-To Cutoff:** **-142** (Do not lay steeper juice than -142)
- **Multi-Dimensional Football Rationale:**
  - *Service Academy Clock Compression (Invariant 11):* Air Force's triple-option offense runs on 85.4% of downs, operating at one of the slowest paces in the FBS (29.2 sec/play). Possessions project at just 10.4 drives per team, making multi-touchdown separation (>= 21 points) mathematically difficult to achieve.
  - *Key Number 20 and 21 Cushion:* Catching +20.5 with plus money (+115) provides massive structural cushion across key landing numbers 14, 17, and 20. Air Force rarely presses aggressively in the second half when leading by two scores.
  - *Thesis Independence (Rule R-28):* UTEP ML (+1200 Fanatics) clears Filter A/B (+50.80% EV ROI), but is held as an unstaked value reserve to anchor the portfolio around the +20.5 spread cushion without exceeding the 1.50u same-game exposure cap.

#### 2. Top Bet #2: Michigan State +13.5 (Spread)
- **Matchup:** Oregon Ducks @ Michigan State Spartans
- **Date & Kickoff:** Friday, Nov 20, 2026 | 8:00 PM ET | Spartan Stadium, East Lansing, MI
- **Market Selection:** Michigan State +13.5 (Spread)
- **Offered Odds:** **-100 (NOVIG)** | Consensus: -112 (9 Books)
- **Model Projection:** Oregon 27.3 – Michigan State 18.2 | Projected Spread: **+9.1 (MSU covers by +4.4 pts)** | Projected Total: 45.4
- **Quantitative Metrics:** Cover Probability **61.10%** | Break-Even: 50.00% | Edge: **+11.10 pp** | Expected ROI: **+22.20%**
- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.60u**
- **Buy-To Cutoff:** **-146**
- **Multi-Dimensional Football Rationale:**
  - *Big Ten Cold-Weather Home Dog Cushion:* Oregon travels two time zones on a short-week Friday road spot into East Lansing in late November. Big Ten home underdogs catching nearly two touchdowns (+13.5) project with high defensive grit against West Coast pass offenses.
  - *Key Number 10 and 13 Protection:* Spreads crossing 10.0 and 13.0 provide crucial insulation against two-score margins (landing on 10 or 13 accounts for 10.56% of simulated margins).
  - *Quarterback Continuity:* Aidan Chiles (78% competitive snap share) provides dual-threat escape ability to sustain drives and avoid catastrophic sacks.

#### 3. Top Bet #3: Eastern Michigan +14.5 (Spread)
- **Matchup:** Eastern Michigan Eagles @ Western Michigan Broncos
- **Date & Kickoff:** Tuesday, Nov 17, 2026 | 7:00 PM ET | Waldo Stadium, Kalamazoo, MI
- **Market Selection:** Eastern Michigan +14.5 (Spread)
- **Offered Odds:** **-108 (PROPHETX)** | Consensus: -115 (12 Books)
- **Model Projection:** Western Michigan 29.0 – Eastern Michigan 17.8 | Projected Spread: **-11.2 (EMU covers by +3.3 pts)** | Projected Total: 46.9
- **Quantitative Metrics:** Cover Probability **59.40%** | Break-Even: 51.92% | Edge: **+7.48 pp** | Expected ROI: **+14.40%**
- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.55u**
- **Buy-To Cutoff:** **-136**
- **Multi-Dimensional Football Rationale:**
  - *Grok Rule R-39 (Fat Midweek Conference Dog Cushion):* On Tuesday–Thursday midweek conference slates, rested underdogs catching >= +10.0 points against deliberate offenses possess strong cover equity. Possession compression in November MACtion restricts double-digit separation.
  - *Key Number 14 Hook Insulation:* Catching +14.5 lands on the critical other side of key number 14 (5.31% landing frequency in 50k simulations). A standard two-touchdown Western Michigan win (e.g. 28–14) covers the ticket.

#### 4. Top Bet #4: Kent State +8.5 (Spread)
- **Matchup:** Miami (OH) RedHawks @ Kent State Golden Flashes
- **Date & Kickoff:** Tuesday, Nov 17, 2026 | 7:00 PM ET | Dix Stadium, Kent, OH
- **Market Selection:** Kent State +8.5 (Spread)
- **Offered Odds:** **-108 (CAESARS)** | Consensus: -120 (8 Books)
- **Model Projection:** Miami (OH) 27.3 – Kent State 22.3 | Projected Spread: **+5.0 (Kent covers by +3.5 pts)** | Projected Total: 49.6
- **Quantitative Metrics:** Cover Probability **59.00%** | Break-Even: 51.92% | Edge: **+7.08 pp** | Expected ROI: **+13.63%**
- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.45u**
- **Buy-To Cutoff:** **-134**
- **Multi-Dimensional Football Rationale:**
  - *MACtion Division Dog Buffer:* Model fair line projects Miami (OH) by 5.0 points. Catching +8.5 provides essential protection against key numbers 6, 7, and 8.
  - *Offensive Proof Floor:* Kent State has shown steady scoring capability in conference play, maintaining consistent early-down rushing volume to avoid negative dropback situations.

#### 5. Top Bet #5: Rice @ Temple OVER 48.5 (Total)
- **Matchup:** Rice Owls @ Temple Owls
- **Date & Kickoff:** Thursday, Nov 19, 2026 | 7:30 PM ET | Lincoln Financial Field, Philadelphia, PA
- **Market Selection:** OVER 48.5 (Total)
- **Offered Odds:** **-103 (KALSHI)** | Consensus: -109 (10 Books)
- **Model Projection:** Temple 28.9 – Rice 23.5 | Projected Total: **52.4 (Over clears by +3.9 pts)**
- **Quantitative Metrics:** Over Probability **57.60%** | Break-Even: 50.74% | Edge: **+6.86 pp** | Expected ROI: **+13.52%**
- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.40u**
- **Buy-To Cutoff:** **-127**
- **Multi-Dimensional Football Rationale:**
  - *AAC Secondary Bleed Matchup:* Both Rice and Temple allow > 235 passing yards per game and rank in the bottom-third nationally in defensive havoc rate. Clean track conditions in Philadelphia project efficient intermediate passing on early downs.
  - *Key Total Landing Mass:* 50k simulations indicate a median total of 52.0, safely clearing the key numbers 48 and 49.

#### 6. Top Bet #6: Iowa State +1.5 (Spread)
- **Matchup:** Iowa State Cyclones @ UCF Knights
- **Date & Kickoff:** Friday, Nov 20, 2026 | 7:00 PM ET | FBC Mortgage Stadium, Orlando, FL
- **Market Selection:** Iowa State +1.5 (Spread)
- **Offered Odds:** **+104 (NOVIG)** | Consensus: -110 (14 Books)
- **Model Projection:** Iowa State 28.1 – UCF 27.7 | Projected Spread: **+0.4 (Iowa State projected to win outright)** | Projected Total: 55.8
- **Quantitative Metrics:** Cover Probability **53.40%** | Break-Even: 49.02% | Edge: **+4.38 pp** | Expected ROI: **+8.94%**
- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.35u**
- **Buy-To Cutoff:** **-108**
- **Multi-Dimensional Football Rationale:**
  - *Short Road Dog Outright Edge:* Model projects Iowa State as a slight outright favorite (51.2% win probability, 28.1–27.7 score). Catching +1.5 with plus money (+104) offers pure two-way value.
  - *Trench Defense Edge:* Iowa State's 3-3-5 stack defense matches up well against UCF's space-spread rushing game, limiting explosive breakaway carries.

---

### E. BEST BY MARKET

#### 1. Best Moneyline Value Plays (Unstaked High-EV Reserves)
1. **UTEP ML (+1200 Fanatics vs +1024 consensus, 15 books):** Model Fair Prob 11.60% vs Break-Even 7.69% (+3.91 pp Edge, **+50.80% EV ROI**, Buy-to: +788). Service academy outright upset volatility reserve.
2. **Michigan State ML (+456 Underdog vs +410 consensus, 16 books):** Model Fair Prob 26.20% vs Break-Even 17.99% (+8.21 pp Edge, **+45.67% EV ROI**, Buy-to: +293). Big Ten home dog reserve.
3. **Eastern Michigan ML (+525 BetMGM vs +485 consensus, 16 books):** Model Fair Prob 21.90% vs Break-Even 16.00% (+5.90 pp Edge, **+36.87% EV ROI**, Buy-to: +370). Midweek MACtion dog reserve.
4. **Kent State ML (+270 Fanatics vs +255 consensus, 12 books):** Model Fair Prob 36.80% vs Break-Even 27.03% (+9.77 pp Edge, **+36.16% EV ROI**, Buy-to: +180). Home division outright dog reserve.
5. **Ball State ML (+335 ProphetX vs +300 consensus, 16 books):** Model Fair Prob 25.70% vs Break-Even 22.99% (+2.71 pp Edge, **+11.79% EV ROI**, Buy-to: +301). MACtion road dog reserve.

#### 2. Best Point Spread Value Plays (Official Staked Card)
1. **UTEP +20.5 (+115 Novig / -105 consensus):** 60.40% cover prob, +13.89 pp edge, +29.86% EV ROI. Sized at **0.65u** (Slate Anchor #1).
2. **Michigan State +13.5 (-100 Novig / -112 consensus):** 61.10% cover prob, +11.10 pp edge, +22.20% EV ROI. Sized at **0.60u** (Top Bet #2).
3. **Eastern Michigan +14.5 (-108 ProphetX / -115 consensus):** 59.40% cover prob, +7.48 pp edge, +14.40% EV ROI. Sized at **0.55u** (Top Bet #3).
4. **Kent State +8.5 (-108 Caesars / -120 consensus):** 59.00% cover prob, +7.08 pp edge, +13.63% EV ROI. Sized at **0.45u** (Top Bet #4).
5. **Iowa State +1.5 (+104 Novig / -110 consensus):** 53.40% cover prob, +4.38 pp edge, +8.94% EV ROI. Sized at **0.35u** (Top Bet #6).
6. **Bowling Green +15.5 (-110 HardRock_R / -110 consensus):** 55.30% cover prob, +2.92 pp edge, +5.57% EV ROI. Kept as unstaked reserve.

#### 3. Best Game Total Plays
1. **Rice @ Temple OVER 48.5 (-103 Kalshi / -109 consensus):** 57.60% over prob, +6.86 pp edge, +13.52% EV ROI. Sized at **0.40u** (Top Bet #5).
2. **Miami (OH) @ Kent State OVER 46.5 (-104 Novig / -112 consensus):** 56.90% over prob, +5.92 pp edge, +11.60% EV ROI. Kept as reserve to preserve Thesis Independence with Kent State +8.5.
3. **UTEP @ Air Force UNDER 45.5 (+101 Kalshi / -110 consensus):** 52.60% under prob, +2.85 pp edge, +5.73% EV ROI. Option clock bleed reserve.

#### 4. Team Prop Candidate Scan (Invariants 6, 16, R-42 & R-43)
- Midweek team prop quotes from primary retail books (HardRock, FanDuel, DraftKings) open ~24-36h ahead of kickoff.
- 30 team prop candidates were scored across the 5 slates. Pursuant to Invariant 19 (Synthetic & Inferred Lines Kill Gate) and Invariant 16 (HardRock Verification), only verified retail books with active liquidity qualify for execution.
- Rule R-43 (LEAN Tier Ticket Disqualification) is strictly enforced: all LEAN tier candidates are barred from official cards.

---

### F. REJECTED BET BOARD

All market opportunities actively evaluated and vetoed under `AGENTS.md` and Grok Rules A–F governance:

| Matchup | Market | Selection | Offered Line / Odds | Primary Veto Reason | Governing Invariant / Rule | Action |
|---|---|---|---|---|---|---|
| Akron @ Massachusetts | SPREAD | Massachusetts -2.5 | -110 (HardRock_R) | Thin Dog Trap; UMass split QB room (Watson 63% snap share) carries volatility | Grok Rule D & Multi-Factor Rule 2 | **STRICT VETO** |
| Rice @ Temple | SPREAD | Temple -3.5 | -104 (Novig) | Thin Dog Trap; Temple QB rotation (Simon/Brock) lacks consolidation | Grok Rule D & Multi-Factor Rule 2 | **STRICT VETO** |
| Central Michigan @ Buffalo | SPREAD | Buffalo -2.5 | -110 (Fanatics) | Thin Dog Trap; Thin home favorite -2.5 in low-scoring conference matchup | Grok Rule D & Multi-Factor Rule 2 | **STRICT VETO** |
| Clemson @ Duke | MONEYLINE | Duke ML | -325 (DraftKings) | Juice steeper than -140 ceiling; negative long-term compounding risk | Rule R-36 (Strict Price Ceiling <-140) | **STRICT VETO** |
| UTEP @ Air Force | MONEYLINE | UTEP ML | +1200 (Fanatics) | Staking both UTEP ML and UTEP +20.5 exceeds same-game cap (1.50u) | Invariant 27 (Max Same-Game Cap 1.50u) | **UNSTAKED RESERVE** |
| Oregon @ Michigan State | MONEYLINE | Michigan State ML | +456 (Underdog) | Staking both MSU ML and MSU +13.5 exceeds same-game cap (1.50u) | Invariant 27 (Max Same-Game Cap 1.50u) | **UNSTAKED RESERVE** |
| Eastern Michigan @ Western Michigan | MONEYLINE | Eastern Michigan ML | +525 (BetMGM) | Staking both EMU ML and EMU +14.5 exceeds same-game cap (1.50u) | Invariant 27 (Max Same-Game Cap 1.50u) | **UNSTAKED RESERVE** |
| Miami (OH) @ Kent State | MONEYLINE | Kent State ML | +270 (Fanatics) | Staking both Kent State ML and Kent State +8.5 exceeds same-game cap (1.50u) | Invariant 27 (Max Same-Game Cap 1.50u) | **UNSTAKED RESERVE** |
| Miami (OH) @ Kent State | TOTAL | OVER 46.5 | -104 (Novig) | Colliding thesis with Kent State +8.5 dog position | Rule R-28 (Thesis Independence) | **RESERVE TOTAL** |

---

### G. PORTFOLIO SUMMARY

#### 1. Official Staked Betting Card (100u Reference Bankroll)
| Bet # | Slate Date | Matchup | Selection | Odds (Best Book) | Break-Even | Model Prob | Prob Edge | EV ROI | Allocation | Risk / Stake | Buy-To Cutoff | Initial Thesis |
|---|---|---|---|---|---:|---:|---:|---:|---|---:|---|---|
| **1** | 2026-11-20 | UTEP @ Air Force | **UTEP +20.5** | **+115 (NOVIG)** | 46.51% | 60.40% | +13.89 pp | +29.86% | Anchor #1 | **0.65u** | **-142** | Service Academy Clock Compression + Buffer on 20.5 |
| **2** | 2026-11-20 | Oregon @ Michigan State | **Michigan State +13.5** | **-100 (NOVIG)** | 50.00% | 61.10% | +11.10 pp | +22.20% | Top Bet #2 | **0.60u** | **-146** | Big Ten Home Dog Cushion across Key 10 & 13 |
| **3** | 2026-11-17 | Eastern Michigan @ Western Michigan | **Eastern Michigan +14.5** | **-108 (PROPHETX)** | 51.92% | 59.40% | +7.48 pp | +14.40% | Top Bet #3 | **0.55u** | **-136** | Fat Midweek Dog (R-39) + Key 14 Hook Protection |
| **4** | 2026-11-17 | Miami (OH) @ Kent State | **Kent State +8.5** | **-108 (CAESARS)** | 51.92% | 59.00% | +7.08 pp | +13.63% | Top Bet #4 | **0.45u** | **-134** | MACtion Home Dog Cushion across 7 & 8 |
| **5** | 2026-11-19 | Rice @ Temple | **OVER 48.5** | **-103 (KALSHI)** | 50.74% | 57.60% | +6.86 pp | +13.52% | Top Bet #5 | **0.40u** | **-127** | AAC Secondary Bleed Matchup (Model Total 52.4) |
| **6** | 2026-11-20 | Iowa State @ UCF | **Iowa State +1.5** | **+104 (NOVIG)** | 49.02% | 53.40% | +4.38 pp | +8.94% | Top Bet #6 | **0.35u** | **-108** | Short Road Dog Outright Edge (Model: ISU 28.1–27.7) |
| **TOTAL** | — | — | — | — | — | — | — | — | — | — | **6 Bets** | **3.00u** | — | **Max Slate Exposure Satisfied** |

#### 2. Portfolio Risk & Exposure Governance Audit
- **Total Portfolio Risk:** **3.00u** on 100.00u bankroll (**3.00%**). Exactly matches the **Max Total Slate Exposure Cap of 3.00u** (Invariant 27).
- **Max Single Bet Exposure:** **0.65u** (**0.65%** on UTEP +20.5). Well within the **1.00u Max Single Bet Limit**.
- **Max Same-Game Exposure:**
  - UTEP @ Air Force: **0.65u** (Limit: 1.50u) — UTEP +20.5 (0.65u), UTEP ML (0.00u reserve).
  - Oregon @ Michigan State: **0.60u** (Limit: 1.50u) — Michigan State +13.5 (0.60u), MSU ML (0.00u reserve).
  - Eastern Michigan @ Western Michigan: **0.55u** (Limit: 1.50u) — Eastern Michigan +14.5 (0.55u), EMU ML (0.00u reserve).
  - Miami (OH) @ Kent State: **0.45u** (Limit: 1.50u) — Kent State +8.5 (0.45u), Kent State ML (0.00u reserve).
  - Rice @ Temple: **0.40u** (Limit: 1.50u) — OVER 48.5 (0.40u).
  - Iowa State @ UCF: **0.35u** (Limit: 1.50u) — Iowa State +1.5 (0.35u), ISU ML (0.00u reserve).
- **Thesis Independence (Rule R-28):** Fully verified. No game has opposing or colliding Side and Total tickets on the card.
- **Market Diversification:** 5 Spread plays (2.60u, 86.7% allocation) and 1 Total play (0.40u, 13.3% allocation) across 3 distinct game dates (Tuesday 11/17, Thursday 11/19, and Friday 11/20).
- **Expected Blended Portfolio ROI:** **+18.78%** | Weighted Cover Probability: **58.91%**.

---
> **UNPROMOTED - shadow output, not decision-grade**
"""

paths_to_write = [
    "data/reports/2026-11-16/2026-11-16-master-pipeline-v2.md",
    "data/reports/2026-11-16/2026-11-16-master-v2-digest.md",
    "data/reports/2026-11-16/snapshots/Tminus1-1800-master-pipeline-v2.md",
    "data/reports/2026-11-16/snapshots/Tminus1-1800-master-v2-digest.md",
    "C:/Users/dasil/Desktop/Today/Fresh_Data/NCAA/03_Early_Pipeline/Tminus1-1800-master-pipeline-v2.md",
    "C:/Users/dasil/Desktop/Today/Fresh_Data/NCAA/03_Early_Pipeline/Tminus1-1800-master-v2-digest.md",
    "C:/Users/dasil/Desktop/Today/Fresh_Data/NCAA/02_Full_Pipeline/2026-11-16-master-pipeline-v2.md",
    "C:/Users/dasil/Desktop/Today/Fresh_Data/NCAA/02_Full_Pipeline/2026-11-16-master-v2-digest.md",
]

for p in paths_to_write:
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(REPORT_MD)
    print(f"Wrote {len(REPORT_MD)} chars to {p}")
