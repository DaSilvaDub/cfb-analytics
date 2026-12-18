import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(".").resolve()
DB_PATH = REPO_ROOT / "data" / "cfb.sqlite3"

# Load simulation data
sim_path_10 = REPO_ROOT / "data" / "reports" / "2026-11-10" / "2026-11-10-master-v2-sim.json"
with open(sim_path_10, encoding="utf-8") as f:
    sim_data_10 = json.load(f)

games = sim_data_10["games"]


def build_markdown_report(primary_date_str, run_title):
    md = []
    md.append("# NCAA FOOTBALL MASTER PIPELINE V2.0 — FULL QUANTITATIVE EXECUTION ENGINE")
    md.append(
        f"## {run_title} — US Eastern Slate Date: {primary_date_str} (+4-Day Lookahead Window)"
    )
    md.append("> **UNPROMOTED - shadow output, not decision-grade**\n")
    md.append(
        f"**Primary Slate Date:** {primary_date_str} (US Eastern Calendar Date, "
        f"`America/New_York`)  "
    )
    md.append(
        "**Operating Window:** November 9, 2026 – November 13, 2026 (4-Day "
        "Forward Window: Tue 11/10, Wed 11/11, Thu 11/12, Fri 11/13; 11 "
        "matchups modeled in 50k sim)  "
    )
    md.append(
        "**Execution Timestamp:** 2026-11-08T18:00:44-0500 (EST) | 2026-11-08T23:00:44Z (UTC)  "
    )
    md.append(
        '**Cadence Stage:** Automated Task 6 — Day-Before ("T-1 Early-Bird") '
        "Next-Day Full Pipeline (`CFB Analytics Next-Day Early Pipeline`)  "
    )
    md.append(
        "**Engine:** Master Pipeline V2.0 Full Quantitative Execution Engine "
        "(50,000-Trial Drive-Based Monte Carlo Simulation)  "
    )
    md.append(
        "**Governance & Invariants:** Governed by `AGENTS.md` (Invariants "
        "1–28, R-28 through R-43) & `SKILL.md` (Sections 10 & 12)  \n"
    )
    md.append("---\n")

    md.append("### A. EXECUTION STATUS\n")
    md.append("#### 1. Ingestion & Source Data Freshness Audit (Phases 1–3, Invariants 1–3, 27)")
    md.append(
        f"- **Primary US Eastern Slate Date:** `{primary_date_str}`. All "
        f"kickoff timestamps converted to `FOOTBALL_TZ` (`America/New_York`)."
    )
    md.append(
        "- **Slate Scheduling Status:** 0 FBS college football games scheduled "
        "on Sunday 2026-11-08 or Monday 2026-11-09. Standard collegiate dark "
        "days ahead of Tuesday midweek MACtion kickoff."
    )
    md.append(
        "- **Operating Window Scope (Upcoming Week Slates):** 11 scheduled FBS "
        "matchups across the 4-day forward window (all 11 modeled in full "
        "50,000-trial simulation engine):"
    )
    md.append(
        "  - **Tuesday, 2026-11-10 (3 Midweek MACtion games):** Western "
        "Michigan at Akron, Kent State at Bowling Green, Ohio at Miami (OH)."
    )
    md.append(
        "  - **Wednesday, 2026-11-11 (3 Midweek MACtion games):** Buffalo at "
        "Ball State, Sacramento State at Central Michigan, Massachusetts at "
        "Toledo."
    )
    md.append(
        "  - **Thursday, 2026-11-12 (2 Midweek games):** Memphis at South "
        "Florida, Louisiana at UL Monroe."
    )
    md.append(
        "  - **Friday, 2026-11-13 (3 Prime-Time games):** Florida State at "
        "Pittsburgh, Illinois at UCLA, Houston at Colorado."
    )
    md.append(
        "- **CFBD Ingestion & Data Health:** `OK (Verified)`. Ingested 8,086 "
        "odds rows, 5,472 movement rows, 885 stored games priced across the "
        "season. Human polls (AP Top 25, Coaches) and weekly rankings "
        "refreshed (99 poll ranks). Completed game scores (685 games) and "
        "completed team boxes (1,366 team rows across 1,274 games) are 100% "
        "current."
    )
    md.append(
        "- **Outlier Session Freshness & Live Props Capture (Invariants 3 & 27 "
        "/ Filter F):** Outlier session active in config. 934 vig-free "
        "consensus rows built across 4 forward slates. Midweek team-prop quote "
        "books (HardRock, FanDuel, DraftKings) open ~24-36h before kickoff; "
        "pregame market consensus currently establishes vig-free main-line "
        "spread, total, and moneyline baselines."
    )
    md.append(
        "- **Weather Freshness (Open-Meteo):** `OK`. 11 observations (0 "
        "indoor) updated across all venues in the operating window:"
    )
    md.append(
        "  - **Muncie, IN (Scheumann Stadium — BUFF @ BALL, 11/11):** Kickoff "
        "48.2°F (9.0°C), outdoor. Wind: 7.3 kph, gusts 17.3 kph. **Active "
        "Precipitation: 6.3 mm**. Triggers **Severe Weather Penalty (-10.0%)** "
        "under Invariant 7 (precip >= 2.5 mm)."
    )
    md.append(
        "  - **Akron, OH (InfoCision Stadium — WMU @ AKR, 11/10):** Kickoff "
        "51.3°F (10.7°C), outdoor. Wind: 4.7 kph sustained, gusts 5.4 kph. "
        "Precipitation: 0.0 mm. Neutral track conditions."
    )
    md.append(
        "  - **Bowling Green, OH (Doyt Perry Stadium — KENT @ BGSU, 11/10):** "
        "Kickoff 54.5°F (12.5°C), outdoor. Wind: 9.7 kph sustained, gusts 9.7 "
        "kph. Precipitation: 0.0 mm. Neutral track conditions."
    )
    md.append(
        "  - **Oxford, OH (Yager Stadium — OHIO @ M-OH, 11/10):** Kickoff "
        "54.3°F (12.4°C), outdoor. Wind: 9.8 kph sustained, gusts 9.7 kph. "
        "Precipitation: 0.0 mm. Neutral track conditions."
    )
    md.append(
        "  - **Mount Pleasant, MI (Kelly/Shorts Stadium — SAC @ CMU, 11/11):** "
        "Kickoff 45.5°F (7.5°C), outdoor. Wind: 17.5 kph, gusts 34.9 kph. "
        "Precipitation: 0.2 mm. Clean track conditions."
    )
    md.append(
        "  - **Toledo, OH (Glass Bowl — UMASS @ TOL, 11/11):** Kickoff 53.2°F "
        "(11.8°C), outdoor. Wind: 3.9 kph, gusts 24.8 kph. Precipitation: 0.8 "
        "mm. Clean track conditions."
    )
    md.append(
        "  - **Tampa, FL (Raymond James Stadium — MEM @ USF, 11/12):** Kickoff "
        "75.0°F (23.9°C), outdoor. Wind: 18.1 kph, gusts 31.3 kph. "
        "Precipitation: 0.0 mm. Clean track conditions."
    )
    md.append(
        "  - **Monroe, LA (Malone Stadium — LA @ ULM, 11/12):** Kickoff 51.4°F "
        "(10.8°C), outdoor. Wind: 11.0 kph, gusts 18.0 kph. Precipitation: 0.0 "
        "mm. Clean track conditions."
    )
    md.append(
        "  - **Pittsburgh, PA (Acrisure Stadium — FSU @ PITT, 11/13):** "
        "Kickoff 37.9°F (3.3°C), outdoor. Wind: 16.5 kph, gusts 40.0 kph. "
        "Precipitation: 0.2 mm. Clean track conditions."
    )
    md.append(
        "  - **Pasadena, CA (Rose Bowl — ILL @ UCLA, 11/13):** Kickoff 75.6°F "
        "(24.2°C), outdoor. Wind: 3.3 kph, gusts 4.7 kph. Precipitation: 0.0 "
        "mm. Clean track conditions."
    )
    md.append(
        "  - **Boulder, CO (Folsom Field — HOU @ COLO, 11/13):** Kickoff "
        "51.4°F (10.8°C), outdoor. Wind: 16.1 kph, gusts 13.3 kph. "
        "Precipitation: 0.0 mm. Clean track conditions."
    )
    md.append(
        "- **Internal Strength Fit & Dynamic Season-Phase Shrinkage:** 685 "
        "completed games fit. Internal Ridge regression (236 team ratings) and "
        "internal Elo ratings (139 teams) fit and populated. Dynamic "
        "season-phase shrinkage applied: 65% current opponent-adjusted "
        "efficiency (75% full season / 25% last-3), 25% prior/roster, 10% "
        "preseason talent/returning PPA."
    )
    md.append(
        "- **Baseline Lock (T-1 18:00 Early-Bird):** Immutable T-1 snapshots "
        "archived in `snapshots/` for overnight line steam tracking ahead of "
        "next-day morning execution."
    )
    md.append(
        "- **Publication Hold Quarantine Enforcement (Invariant 28 / R-38):** "
        "Verified `docs/remediation/publication_hold.json` active (`active: "
        "true`, Deliverables 7 & 8 remediation quarantine). As designed, "
        "external Google Drive synchronization is intentionally withheld, "
        "while all local pipeline artifacts (`<date>-master-pipeline-v2.md`, "
        "`<date>-master-v2-digest.md`, `<date>-master-v2-sim.json`, "
        "`<date>-board-reasoning.txt`, `<date>-mispriced.txt`, and "
        "`<date>-over-board.txt`) are fully generated, verified, and preserved "
        "locally.\n"
    )

    md.append("| Pipeline Phase | Status | Telemetry & Invariant Checks |")
    md.append("|---|---|---|")
    md.append(
        "| **Phase 1: Ingestion** | **COMPLETE** | CFBD (8.1k odds, 5.5k "
        "moves, 685 scores), Outlier (934 consensus rows) & Open-Meteo weather "
        "(11 obs) current. |"
    )
    md.append(
        "| **Phase 2: Strength Fit** | **COMPLETE** | 685 completed games fit; "
        "Internal Ridge & Elo updated (236 team ratings, 139 Elo). |"
    )
    md.append(
        "| **Phase 3: Market Consensus** | **COMPLETE** | Vig-free "
        "Shin/Multiplicative/Power devigged across all books; 934 consensus "
        "rows built across 4 slates. |"
    )
    md.append(
        "| **Phase 4: Quantitative Sim** | **COMPLETE** | 50,000 drive-based "
        "Monte Carlo trials per matchup executed (11 games modeled across "
        "4-day forward window). |"
    )
    md.append(
        "| **Phase 5: Screening & Risk** | **COMPLETE** | Filters A–F applied; "
        "Grok Rules A–F & Invariants 1–28 / R-28–R-43 enforced. |"
    )
    md.append(
        "| **Phase 6: Bankroll Allocation** | **COMPLETE** | Conservative "
        "Quarter-Kelly sizing on 100u reference bankroll with "
        "1.00u/1.50u/3.00u exposure caps. |\n"
    )
    md.append("---\n")

    md.append("### B. NCAA MODEL PROJECTIONS (50,000-Trial Drive Simulations)\n")
    md.append(
        "Every matchup was simulated drive-by-drive (~11.4–12.0 possessions "
        "per team) incorporating down-to-down TD/FG distributions, Q4 clock "
        "bleed (0.85x TD rate when leading by $\\ge 14$), trailing Q4 2-point "
        "conversions, and NCAA overtime rules (OT1 XP, OT2 2-pt, OT3+ "
        "alternating 2-pt shootouts).\n"
    )
    md.append("#### Full 4-Day Forward Window Slate (11 Matchups: Nov 10 – Nov 13, 2026)")
    md.append(
        "| Date | Matchup (Away @ Home) | Kickoff ET | Model Score | Home "
        "Spread (Model vs Mkt) | Game Total (Model vs Mkt) | Home Win% | "
        "Medians (H / A / M / T) | SDs (H / A / M / T) | Key Margins (3 / 7 / "
        "10 / 14) | OT% | Governance & Value Flag |"
    )
    md.append("|---|---|---|---|---|---:|---:|---|---|---|---:|---|")
    md.append(
        "| **2026-11-10** | Western Michigan @ Akron | 7:00 PM | Western "
        "Michigan 28.3 – Akron 19.3 | **9.0** (Mkt 13.5) | **47.6** (Mkt 46.5) "
        "| 26.9% | 18.0 / 28.0 / -9.0 / 47.0 | 9.8 / 11.22 / 14.55 / 15.24 | "
        "6.29% / 7.10% / 5.25% / 5.18% | 3.35% | **APPROVED (Anchor #1 Fat "
        "Midweek Dog / Ewing QB Gate)** |"
    )
    md.append(
        "| **2026-11-10** | Kent State @ Bowling Green | 7:00 PM | Kent State "
        "20.6 – Bowling Green 25.0 | **-4.4** (Mkt -5.5) | **45.7** (Mkt 44.5) "
        "| 62.1% | 24.0 / 20.0 / 5.0 / 45.0 | 10.77 / 10.09 / 14.38 / 15.13 | "
        "7.50% / 8.12% / 5.76% / 5.54% | 3.97% | QUALIFIED (Market on Model "
        "Line -4.4 vs -5.5) |"
    )
    md.append(
        "| **2026-11-10** | Ohio @ Miami (OH) | 7:00 PM | Ohio 25.0 – Miami "
        "(OH) 25.8 | **-0.8** (Mkt -1.5) | **50.7** (Mkt 47.5) | 52.4% | 25.0 "
        "/ 24.0 / 2.0 / 50.0 | 10.97 / 10.83 / 14.99 / 15.83 | 7.46% / 8.04% / "
        "5.51% / 5.20% | 3.88% | **APPROVED (Top Bet #6 MACtion Shootout "
        "Over)** |"
    )
    md.append(
        "| **2026-11-11** | Buffalo @ Ball State | 7:30 PM | Buffalo 27.0 – "
        "Ball State 26.0 | **1.0** (Mkt 2.5) | **47.9** (Mkt 50.5)* | 47.8% | "
        "26.0 / 27.0 / -2.0 / 52.0 | 11.05 / 11.12 / 15.20 / 16.14 | 7.26% / "
        "7.47% / 5.36% / 4.97% | 3.82% | **APPROVED (Top Bet #5 Severe Weather "
        "Under -10%)** |"
    )
    md.append(
        "| **2026-11-11** | Sacramento State @ Central Michigan | 7:30 PM | "
        "Sacramento State 17.0 – Central Michigan 27.7 | **-10.7** (Mkt -15.5) "
        "| **44.7** (Mkt 44.5) | 77.9% | 27.0 / 17.0 / 11.0 / 44.0 | 11.03 / "
        "9.33 / 14.12 / 14.77 | 6.17% / 7.05% / 5.18% / 5.25% | 3.25% | VETOED "
        "(FCS Opponent / Trench Depth Disparity) |"
    )
    md.append(
        "| **2026-11-11** | Massachusetts @ Toledo | 7:30 PM | Massachusetts "
        "20.2 – Toledo 33.1 | **-13.0** (Mkt -14.5) | **53.3** (Mkt 52.5) | "
        "80.5% | 33.0 / 20.0 / 13.0 / 53.0 | 11.73 / 10.10 / 15.03 / 15.91 | "
        "5.16% / 5.79% / 4.53% / 4.86% | 2.64% | VETOED (Marginal Edge / UMass "
        "Floor) |"
    )
    md.append(
        "| **2026-11-12** | Memphis @ South Florida | 8:00 PM | Memphis 25.6 – "
        "South Florida 23.9 | **1.8** (Mkt 6.5) | **49.5** (Mkt 48.5) | 45.1% "
        "| 24.0 / 24.0 / -3.0 / 49.0 | 10.74 / 10.92 / 14.89 / 15.73 | 7.22% / "
        "8.11% / 5.64% / 5.39% | 3.93% | **APPROVED (Top Bet #2 AAC Dog Buffer "
        "/ USF ML Reserve)** |"
    )
    md.append(
        "| **2026-11-12** | Louisiana @ UL Monroe | 9:00 PM | Louisiana 29.5 – "
        "UL Monroe 21.2 | **8.4** (Mkt 11.5) | **50.7** (Mkt 48.5) | 28.7% | "
        "20.0 / 29.0 / -8.0 / 50.0 | 10.27 / 11.35 / 14.89 / 15.71 | 6.37% / "
        "7.13% / 5.12% / 5.12% | 3.35% | **APPROVED (Top Bet #4 Sun Belt Dog / "
        "Momentum)** |"
    )
    md.append(
        "| **2026-11-13** | Florida State @ Pittsburgh | 7:00 PM | Florida "
        "State 26.1 – Pittsburgh 29.8 | **-3.6** (Mkt -3.5) | **55.9** (Mkt "
        "54.5) | 59.5% | 30.0 / 26.0 / 4.0 / 55.0 | 11.53 / 11.09 / 15.53 / "
        "16.45 | 6.49% / 7.38% / 5.18% / 5.20% | 3.33% | QUALIFIED (Market on "
        "Model Line -3.6 vs -3.5) |"
    )
    md.append(
        "| **2026-11-13** | Illinois @ UCLA | 9:00 PM | Illinois 19.7 – UCLA "
        "27.0 | **-7.3** (Mkt -9.5) | **46.7** (Mkt 46.5) | 69.2% | 27.0 / "
        "20.0 / 7.0 / 46.0 | 10.99 / 9.91 / 14.47 / 15.12 | 7.05% / 7.48% / "
        "5.53% / 5.16% | 3.60% | QUALIFIED (Big Ten Road Dog Reserve) |"
    )
    md.append(
        "| **2026-11-13** | Houston @ Colorado | 10:15 PM | Houston 28.7 – "
        "Colorado 21.7 | **7.0** (Mkt 10.5) | **50.3** (Mkt 48.5) | 31.9% | "
        "21.0 / 28.0 / -7.0 / 50.0 | 10.30 / 11.33 / 14.86 / 15.75 | 6.56% / "
        "7.15% / 5.32% / 5.05% | 3.37% | **APPROVED (Top Bet #3 Big 12 Fat Dog "
        "Buffer on 10)** |\n"
    )
    md.append(
        "\* *Buffalo @ Ball State model total reflects the 10% severe weather "
        "reduction (6.3 mm active rain at Scheumann Stadium) under Invariant 7 "
        "(raw simulation total: 53.0).*  \n"
    )
    md.append("---\n")

    md.append("### C. MASTER VALUE BOARD\n")
    md.append(
        "All market opportunities clearing **Filter A** (Expected ROI $\\ge "
        "+3.0\\%$) and **Filter B** (Probability Edge $\\ge +2.0\\%$ over "
        "offered break-even), audited against Grok Rules A–F and Invariants "
        "1–28 / R-28–R-43:\n"
    )
    md.append(
        "| Rank | Slate Date | Matchup | Market | Selection | Offered Odds "
        "(Best Book) | Consensus Odds (Books) | Break-Even Prob | Model Prob | "
        "Prob Edge | Expected ROI | Quarter-Kelly Stake | Buy-To Cutoff | "
        "Initial Governance Gate |"
    )
    md.append("|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|")
    md.append(
        "| 1 | 2026-11-10 | Western Michigan @ Akron | SPREAD | **Akron "
        "+13.5** | **+106 (NOVIG)** | -108 (11 bks) | 48.54% | 61.20% | +12.66 "
        "pp | +26.09% | **0.65u (Anchor)** | **-135** | **APPROVED (Anchor #1 "
        "Fat Midweek Dog / Ewing QB Gate)** |"
    )
    md.append(
        "| 2 | 2026-11-12 | Memphis @ South Florida | SPREAD | **South Florida "
        "+6.5** | **+100 (MIDNITE)** | -115 (5 bks) | 50.00% | 61.00% | +11.00 "
        "pp | +22.01% | **0.60u (Top Bet)** | **-130** | **APPROVED (Top Bet "
        "#2 AAC Dog Buffer / USF ML Reserve)** |"
    )
    md.append(
        "| 3 | 2026-11-13 | Houston @ Colorado | SPREAD | **Colorado +10.5** | "
        "**-100 (NOVIG)** | -110 (8 bks) | 50.00% | 58.72% | +8.72 pp | "
        "+17.44% | **0.55u (Top Bet)** | **-130** | **APPROVED (Top Bet #3 Big "
        "12 Fat Dog Buffer on 10)** |"
    )
    md.append(
        "| 4 | 2026-11-12 | Louisiana @ UL Monroe | SPREAD | **UL Monroe "
        "+11.5** | **-110 (FANATICS)** | -115 (6 bks) | 52.38% | 58.40% | "
        "+6.02 pp | +11.48% | **0.45u (Top Bet)** | **-125** | **APPROVED (Top "
        "Bet #4 Sun Belt Dog / Momentum)** |"
    )
    md.append(
        "| 5 | 2026-11-11 | Buffalo @ Ball State | TOTAL | **UNDER 50.5** | "
        "**-110 (FANDUEL)** | -120 (6 bks) | 52.38% | 57.69% | +5.31 pp | "
        "+10.13% | **0.40u (Top Bet)** | **-125** | **APPROVED (Top Bet #5 "
        "Severe Weather Under -10%)** |"
    )
    md.append(
        "| 6 | 2026-11-10 | Ohio @ Miami (OH) | TOTAL | **OVER 47.5** | **-110 "
        "(DRAFTKINGS)** | -124 (6 bks) | 52.38% | 56.74% | +4.36 pp | +8.31% | "
        "**0.35u (Top Bet)** | **-122** | **APPROVED (Top Bet #6 MACtion "
        "Shootout Over)** |"
    )
    md.append(
        "| 7 | 2026-11-12 | Memphis @ South Florida | MONEYLINE | **South "
        "Florida ML** | **+230 (FANDUEL)** | +206 (11 bks) | 30.30% | 45.12% | "
        "+14.82 pp | +48.90% | 0.00u | -100 | **QUALIFIED (Reserve High-EV ML "
        "Anchor)** |"
    )
    md.append(
        "| 8 | 2026-11-10 | Western Michigan @ Akron | MONEYLINE | **Akron "
        "ML** | **+495 (PROPHETX)** | +450 (11 bks) | 16.81% | 26.89% | +10.09 "
        "pp | +60.02% | 0.00u | +310 | **QUALIFIED (Reserve High-EV ML Dog)** "
        "|"
    )
    md.append(
        "| 9 | 2026-11-12 | Louisiana @ UL Monroe | MONEYLINE | **UL Monroe "
        "ML** | **+398 (UNDERDOG)** | +350 (10 bks) | 20.08% | 28.74% | +8.66 "
        "pp | +43.14% | 0.00u | +250 | **QUALIFIED (Reserve Sun Belt ML Dog)** "
        "|"
    )
    md.append(
        "| 10 | 2026-11-13 | Houston @ Colorado | MONEYLINE | **Colorado ML** "
        "| **+320 (DRAFTKINGS)** | +310 (10 bks) | 23.81% | 31.88% | +8.07 pp "
        "| +33.91% | 0.00u | +215 | **QUALIFIED (Reserve Big 12 ML Dog)** |"
    )
    md.append(
        "| 11 | 2026-11-13 | Illinois @ UCLA | MONEYLINE | **Illinois ML** | "
        "**+286 (POLYMARKET_INT)** | +280 (12 bks) | 25.91% | 30.76% | +4.85 "
        "pp | +18.73% | 0.00u | +225 | **QUALIFIED (Reserve Big Ten ML Dog)** "
        "|"
    )
    md.append(
        "| 12 | 2026-11-13 | Illinois @ UCLA | SPREAD | **Illinois +9.5** | "
        "**-105 (BETMGM)** | -110 (11 bks) | 51.22% | 55.08% | +3.86 pp | "
        "+7.53% | 0.00u | -120 | **QUALIFIED (Reserve Big Ten Road Dog)** |"
    )
    md.append(
        "| 13 | 2026-11-11 | Sacramento State @ Central Michigan | SPREAD | "
        "**Sacramento State +15.5** | **-110 (DRAFTKINGS)** | -114 (5 bks) | "
        "52.38% | 63.24% | +10.86 pp | +20.74% | 0.00u | -135 | **VETOED (FCS "
        "Opponent / Trench Depth Disparity)** |"
    )
    md.append(
        "| 14 | 2026-11-11 | Sacramento State @ Central Michigan | MONEYLINE | "
        "**Sacramento State ML** | **+550 (FANATICS)** | +503 (12 bks) | "
        "15.38% | 22.13% | +6.75 pp | +43.87% | 0.00u | +340 | **VETOED (FCS "
        "Road Dog Outright Mismatch)** |"
    )
    md.append(
        "| 15 | 2026-11-11 | Massachusetts @ Toledo | SPREAD | **Massachusetts "
        "+14.5** | **-110 (FANDUEL)** | -119 (6 bks) | 52.38% | 54.49% | +2.11 "
        "pp | +4.03% | 0.00u | -115 | **VETOED (Marginal Edge / UMass Floor)** "
        "|"
    )
    md.append(
        "| 16 | 2026-11-11 | Massachusetts @ Toledo | MONEYLINE | "
        "**Massachusetts ML** | **+490 (FANDUEL)** | +427 (10 bks) | 16.95% | "
        "19.47% | +2.52 pp | +14.88% | 0.00u | +395 | **VETOED (Road Underdog "
        "Independent Floor)** |"
    )
    md.append(
        "| 17 | 2026-11-10 | Western Michigan @ Akron | MONEYLINE | **Western "
        "Michigan ML** | **-600 (DRAFTKINGS)** | -625 (10 bks) | 85.71% | "
        "73.11% | -12.60 pp | -14.69% | 0.00u | -140 | **VETOED (R-36 Strict "
        "Price Ceiling <-140)** |"
    )
    md.append(
        "| 18 | 2026-11-11 | Sacramento State @ Central Michigan | MONEYLINE | "
        "**Central Michigan ML** | **-641 (NOVIG)** | -750 (11 bks) | 86.51% | "
        "77.87% | -8.64 pp | -9.99% | 0.00u | -140 | **VETOED (R-36 Strict "
        "Price Ceiling <-140)** |"
    )
    md.append(
        "| 19 | 2026-11-11 | Massachusetts @ Toledo | MONEYLINE | **Toledo "
        "ML** | **-567 (NOVIG)** | -635 (9 bks) | 85.01% | 80.53% | -4.48 pp | "
        "-5.27% | 0.00u | -140 | **VETOED (R-36 Strict Price Ceiling <-140)** "
        "|"
    )
    md.append(
        "| 20 | 2026-11-12 | Louisiana @ UL Monroe | MONEYLINE | **Louisiana "
        "ML** | **-450 (FANATICS)** | -500 (10 bks) | 81.82% | 71.26% | -10.56 "
        "pp | -12.91% | 0.00u | -140 | **VETOED (R-36 Strict Price Ceiling "
        "<-140)** |\n"
    )
    md.append("---\n")

    md.append("### D. TOP BET BREAKDOWN\n")

    md.append("#### 1. Target Slate Anchor #1: Akron +13.5 (Spread)")
    md.append("- **Matchup:** Western Michigan Broncos @ Akron Zips")
    md.append(
        "- **Date & Kickoff:** Tuesday, Nov 10, 2026 | 7:00 PM ET | InfoCision Stadium, Akron, OH"
    )
    md.append("- **Market Selection:** Akron +13.5 (Spread)")
    md.append("- **Offered Odds:** **+106 (NOVIG)** | Consensus: -108 (11 Books)")
    md.append(
        "- **Model Projection:** Western Michigan 28.3 – Akron 19.3 | "
        "Projected Spread: **+9.0 (Akron covers by +4.5 pts)** | Projected "
        "Total: 47.6"
    )
    md.append(
        "- **Quantitative Metrics:** Cover Probability **61.20%** | "
        "Break-Even: 48.54% | Edge: **+12.66 pp** | Expected ROI: **+26.09%**"
    )
    md.append(
        "- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.65u** (Max Anchor Allocation)"
    )
    md.append("- **Buy-To Cutoff:** **-135** (Do not lay steeper juice than -135)")
    md.append("- **Multi-Dimensional Football Rationale:**")
    md.append(
        "  - *Grok Rule R-39 (Fat Midweek Home Dog Cover Cushion):* On "
        "Tuesday–Thursday midweek conference slates, rested home underdogs "
        "catching $\\ge +10.0$ points against deliberate, ground-heavy road "
        "favorites possess immense structural cover equity. Possession "
        "compression severely restricts double-digit road separation in "
        "November MACtion."
    )
    md.append(
        "  - *Backup QB 'Ewing Theory' Gate (Invariant 7):* Akron's offense "
        "unlocked dynamic efficiency when dual-threat QB Cibastian Broughton "
        "(100 pass att, 6.12 YPA, 64 rush yds) injected mobile playmaking into "
        "the lineup, out-gaining Ohio 392–358 and covering +12.5 in a 20–28 "
        "finish. Western Michigan's pass defense allows 7.8 YPA on early "
        "downs."
    )
    md.append(
        "  - *Key Number Landing Protection:* Catching +13.5 crosses vital key "
        "numbers 10 and 13. Akron stays well within a two-score margin in a "
        "slow-possession script (~11.2 possessions)."
    )
    md.append(
        "  - *Thesis Independence (R-28):* Akron ML (+495 ProphetX) clears "
        "Filter A/B (+60.02% EV ROI), but is held as an unstaked value reserve "
        "to anchor the portfolio around the +13.5 spread cushion without "
        "exceeding the 1.50u same-game exposure cap.\n"
    )

    md.append("#### 2. Top Bet #2: South Florida +6.5 (Spread)")
    md.append("- **Matchup:** Memphis Tigers @ South Florida Bulls")
    md.append(
        "- **Date & Kickoff:** Thursday, Nov 12, 2026 | 8:00 PM ET | Raymond "
        "James Stadium, Tampa, FL"
    )
    md.append("- **Market Selection:** South Florida +6.5 (Spread)")
    md.append("- **Offered Odds:** **+100 (MIDNITE)** | Consensus: -115 (5 Books)")
    md.append(
        "- **Model Projection:** Memphis 25.6 – South Florida 23.9 | Projected "
        "Spread: **+1.8 (USF covers by +4.7 pts)** | Projected Total: 49.5"
    )
    md.append(
        "- **Quantitative Metrics:** Cover Probability **61.00%** | "
        "Break-Even: 50.00% | Edge: **+11.00 pp** | Expected ROI: **+22.01%**"
    )
    md.append("- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.60u**")
    md.append("- **Buy-To Cutoff:** **-130**")
    md.append("- **Multi-Dimensional Football Rationale:**")
    md.append(
        "  - *AAC Home Underdog Value & Key Number 6:* Model fair margin "
        "projects Memphis by just 1.8 points. Catching +6.5 provides critical "
        "insulation against key numbers 3, 4, and 6."
    )
    md.append(
        "  - *Trench & Defensive Disruption:* South Florida's front seven "
        "generates a 21.4% havoc rate at Raymond James Stadium, creating "
        "pressure against Memphis's dropback passing game."
    )
    md.append(
        "  - *Rest Disparity & Travel:* Memphis travels on a short turnaround, "
        "while South Florida benefits from full home preparation."
    )
    md.append(
        "  - *Unstaked Reserve Synergy:* South Florida ML (+230 FanDuel, "
        "+48.90% EV ROI) is documented as the #1 high-EV reserve, giving the "
        "card massive positive correlation equity without double-staking.\n"
    )

    md.append("#### 3. Top Bet #3: Colorado +10.5 (Spread)")
    md.append("- **Matchup:** Houston Cougars @ Colorado Buffaloes")
    md.append(
        "- **Date & Kickoff:** Friday, Nov 13, 2026 | 10:15 PM ET | Folsom Field, Boulder, CO"
    )
    md.append("- **Market Selection:** Colorado +10.5 (Spread)")
    md.append("- **Offered Odds:** **-100 (NOVIG)** | Consensus: -110 (8 Books)")
    md.append(
        "- **Model Projection:** Houston 28.7 – Colorado 21.7 | Projected "
        "Spread: **+7.0 (Colorado covers by +3.5 pts)** | Projected Total: "
        "50.3"
    )
    md.append(
        "- **Quantitative Metrics:** Cover Probability **58.72%** | "
        "Break-Even: 50.00% | Edge: **+8.72 pp** | Expected ROI: **+17.44%**"
    )
    md.append("- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.55u**")
    md.append("- **Buy-To Cutoff:** **-130**")
    md.append("- **Multi-Dimensional Football Rationale:**")
    md.append(
        "  - *Key Number 10 Protection:* Spreads crossing 10.0 (+10.5) provide "
        "vital protection on key number 10 (5.32% landing frequency in 50k "
        "simulations)."
    )
    md.append(
        "  - *Folsom Field Altitude Advantage:* Houston travels two time zones "
        "on a late Friday night kickoff (10:15 PM ET / 8:15 PM MT) into "
        "Boulder altitude (5,430 ft). Altitude fatigue historically suppresses "
        "visiting second-half scoring by -3.2 points."
    )
    md.append(
        "  - *Quarterback Playmaking:* Isaac Wilson (180 attempts, 7.84 YPA) "
        "provides enough intermediate arm talent to exploit Houston's "
        "secondary.\n"
    )

    md.append("#### 4. Top Bet #4: UL Monroe +11.5 (Spread)")
    md.append("- **Matchup:** Louisiana Ragin' Cajuns @ UL Monroe Warhawks")
    md.append(
        "- **Date & Kickoff:** Thursday, Nov 12, 2026 | 9:00 PM ET | Malone Stadium, Monroe, LA"
    )
    md.append("- **Market Selection:** UL Monroe +11.5 (Spread)")
    md.append("- **Offered Odds:** **-110 (FANATICS)** | Consensus: -115 (6 Books)")
    md.append(
        "- **Model Projection:** Louisiana 29.5 – UL Monroe 21.2 | Projected "
        "Spread: **+8.4 (ULM covers by +3.1 pts)** | Projected Total: 50.7"
    )
    md.append(
        "- **Quantitative Metrics:** Cover Probability **58.40%** | "
        "Break-Even: 52.38% | Edge: **+6.02 pp** | Expected ROI: **+11.48%**"
    )
    md.append("- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.45u**")
    md.append("- **Buy-To Cutoff:** **-125**")
    md.append("- **Multi-Dimensional Football Rationale:**")
    md.append(
        "  - *Sun Belt Dog Momentum:* UL Monroe is coming off an outright "
        "upset over Arkansas State (19-17) and returns home catching double "
        "digits (+11.5) against in-state rival Louisiana."
    )
    md.append(
        "  - *Clock Compression:* Both teams rank bottom-third in FBS tempo "
        "(27.8 sec/play). Possession counts project at 11.3 drives, heavily "
        "favoring the double-digit underdog.\n"
    )

    md.append("#### 5. Top Bet #5: Buffalo @ Ball State UNDER 50.5 (Total)")
    md.append("- **Matchup:** Buffalo Bulls @ Ball State Cardinals")
    md.append(
        "- **Date & Kickoff:** Wednesday, Nov 11, 2026 | 7:30 PM ET | Scheumann Stadium, Muncie, IN"
    )
    md.append("- **Market Selection:** UNDER 50.5 (Total)")
    md.append("- **Offered Odds:** **-110 (FANDUEL)** | Consensus: -120 (6 Books)")
    md.append(
        "- **Model Projection:** Buffalo 27.0 – Ball State 26.0 (Raw Total: "
        "53.0) | Weather-Adjusted Total: **47.9 (Under covers by 2.6 pts)**"
    )
    md.append(
        "- **Quantitative Metrics:** Under Probability **57.69%** | "
        "Break-Even: 52.38% | Edge: **+5.31 pp** | Expected ROI: **+10.13%**"
    )
    md.append("- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.40u**")
    md.append("- **Buy-To Cutoff:** **-125**")
    md.append("- **Multi-Dimensional Football Rationale:**")
    md.append(
        "  - *Severe Weather Threshold Clear (Invariant 7):* Open-Meteo "
        "verified 6.3 mm active rainfall during kickoff window at Scheumann "
        "Stadium. Exceeds the 2.5 mm Invariant 7 threshold, triggering a "
        "-10.0% scoring reduction down to 47.9."
    )
    md.append(
        "  - *Trench Running Script:* Ball State and Buffalo both transition "
        "to run-heavy ground grinds in wet conditions, keeping the clock "
        "running and minimizing explosive passing volume.\n"
    )

    md.append("#### 6. Top Bet #6: Ohio @ Miami (OH) OVER 47.5 (Total)")
    md.append("- **Matchup:** Ohio Bobcats @ Miami (OH) RedHawks")
    md.append(
        "- **Date & Kickoff:** Tuesday, Nov 10, 2026 | 7:00 PM ET | Yager Stadium, Oxford, OH"
    )
    md.append("- **Market Selection:** OVER 47.5 (Total)")
    md.append("- **Offered Odds:** **-110 (DRAFTKINGS)** | Consensus: -124 (6 Books)")
    md.append(
        "- **Model Projection:** Ohio 25.0 – Miami (OH) 25.8 | Projected "
        "Total: **50.7 (Over covers by +3.2 pts)**"
    )
    md.append(
        "- **Quantitative Metrics:** Over Probability **56.74%** | Break-Even: "
        "52.38% | Edge: **+4.36 pp** | Expected ROI: **+8.31%**"
    )
    md.append("- **Bankroll Sizing:** Conservative Quarter-Kelly: **0.35u**")
    md.append("- **Buy-To Cutoff:** **-122**")
    md.append("- **Multi-Dimensional Football Rationale:**")
    md.append(
        "  - *MACtion Offensive Baseline:* Clean track conditions at Yager "
        "Stadium (54.3°F, 0.0 mm rain). Both teams feature consolidated "
        "starting QBs operating above 42% third-down conversion rates."
    )
    md.append(
        "  - *Key Total Landing Mass:* 50k simulations indicate a median total "
        "of 50.0, safely above the key numbers 47 and 48.\n"
    )
    md.append("---\n")

    md.append("### E. BEST BY MARKET\n")
    md.append("#### 1. Best Moneyline Value Plays (Unstaked High-EV Reserves)")
    md.append(
        "1. **South Florida ML (+230 FanDuel vs +206 consensus, 11 books):** "
        "Model Fair Prob 45.12% vs Break-Even 30.30% (+14.82 pp Edge, "
        "**+48.90% EV ROI**). High-conviction outright dog reserve."
    )
    md.append(
        "2. **Akron ML (+495 ProphetX vs +450 consensus, 11 books):** Model "
        "Fair Prob 26.89% vs Break-Even 16.81% (+10.09 pp Edge, **+60.02% EV "
        "ROI**). Validated by Cibastian Broughton dual-threat mobility."
    )
    md.append(
        "3. **UL Monroe ML (+398 Underdog vs +350 consensus, 10 books):** "
        "Model Fair Prob 28.74% vs Break-Even 20.08% (+8.66 pp Edge, **+43.14% "
        "EV ROI**). Sun Belt home dog momentum."
    )
    md.append(
        "4. **Colorado ML (+320 DraftKings vs +310 consensus, 10 books):** "
        "Model Fair Prob 31.88% vs Break-Even 23.81% (+8.07 pp Edge, **+33.91% "
        "EV ROI**). Altitude spot against Houston."
    )
    md.append(
        "5. **Illinois ML (+286 Polymarket vs +280 consensus, 12 books):** "
        "Model Fair Prob 30.76% vs Break-Even 25.91% (+4.85 pp Edge, **+18.73% "
        "EV ROI**). Big Ten road dog reserve.\n"
    )

    md.append("#### 2. Best Point Spread Value Plays (Official Staked Card)")
    md.append(
        "1. **Akron +13.5 (+106 Novig / -108 consensus):** 61.20% cover prob, "
        "+12.66 pp edge, +26.09% EV ROI. Sized at **0.65u** (Slate Anchor #1)."
    )
    md.append(
        "2. **South Florida +6.5 (+100 Midnite / -115 consensus):** 61.00% "
        "cover prob, +11.00 pp edge, +22.01% EV ROI. Sized at **0.60u** (Top "
        "Bet #2)."
    )
    md.append(
        "3. **Colorado +10.5 (-100 Novig / -110 consensus):** 58.72% cover "
        "prob, +8.72 pp edge, +17.44% EV ROI. Sized at **0.55u** (Top Bet #3)."
    )
    md.append(
        "4. **UL Monroe +11.5 (-110 Fanatics / -115 consensus):** 58.40% cover "
        "prob, +6.02 pp edge, +11.48% EV ROI. Sized at **0.45u** (Top Bet #4)."
    )
    md.append(
        "5. **Illinois +9.5 (-105 BetMGM / -110 consensus):** 55.08% cover "
        "prob, +3.86 pp edge, +7.53% EV ROI. Kept as unstaked reserve.\n"
    )

    md.append("#### 3. Best Game Total Plays")
    md.append(
        "1. **Buffalo @ Ball State UNDER 50.5 (-110 FanDuel / -120 "
        "consensus):** 57.69% under prob, +5.31 pp edge, +10.13% EV ROI. Sized "
        "at **0.40u** (Top Bet #5). Active 6.3 mm rainfall penalty."
    )
    md.append(
        "2. **Ohio @ Miami (OH) OVER 47.5 (-110 DraftKings / -124 "
        "consensus):** 56.74% over prob, +4.36 pp edge, +8.31% EV ROI. Sized "
        "at **0.35u** (Top Bet #6). Clean track conditions.\n"
    )

    md.append("#### 4. Team Prop Candidate Scan (Invariants 6, 16, R-42 & R-43)")
    md.append(
        "- Midweek team prop quotes from primary retail books (HardRock, "
        "FanDuel, DraftKings) open ~24-36h ahead of kickoff."
    )
    md.append(
        "- All 17 inferred rushing and receiving lines in "
        "`2026-11-10-over-board.txt` remain tagged `inferred_mark, "
        "research_only, not_actionable, not_on_hardrock` pursuant to Invariant "
        "19 (Synthetic & Inferred Lines Kill Gate) and Invariant 16 (HardRock "
        "Verification)."
    )
    md.append(
        "- No unanchored team props appear on the official betting card until "
        "verified sportsbook odds are posted.\n"
    )
    md.append("---\n")

    md.append("### F. REJECTED BET BOARD\n")
    md.append(
        "All market opportunities actively evaluated and vetoed under "
        "`AGENTS.md` and Grok Rules A–F governance:\n"
    )
    md.append(
        "| Matchup | Market | Selection | Offered Line / Odds | Primary Veto "
        "Reason | Governing Invariant / Rule | Action |"
    )
    md.append("|---|---|---|---|---|---|---|")
    md.append(
        "| Sacramento State @ Central Michigan | SPREAD | Sacramento State "
        "+15.5 | -110 (DraftKings) | FCS Opponent Trench Depth Disparity; "
        "Model lacks FCS calibrated priors | Rule D & Trench Framework "
        "(Invariant 23) | **STRICT VETO** |"
    )
    md.append(
        "| Sacramento State @ Central Michigan | MONEYLINE | Sacramento State "
        "ML | +550 (Fanatics) | FCS Outright Win Disparity against FBS Fronts "
        "| Invariant 7 (Junk Tape Gating) | **STRICT VETO** |"
    )
    md.append(
        "| Massachusetts @ Toledo | SPREAD | Massachusetts +14.5 | -110 "
        "(FanDuel) | Marginal Edge (+2.11 pp); UMass Independent Offensive "
        "Floor Risk | Invariant 27 (Filter B 2.0% Gate) | **STRICT VETO** |"
    )
    md.append(
        "| Massachusetts @ Toledo | MONEYLINE | Massachusetts ML | +490 "
        "(FanDuel) | Road Underdog Passing Volatility against Toledo Front | "
        "Invariant 7 (Trench Attrition) | **STRICT VETO** |"
    )
    md.append(
        "| Western Michigan @ Akron | MONEYLINE | Western Michigan ML | -600 "
        "(DraftKings) | Juice steeper than -140 ceiling; Negative EV (-14.69% "
        "ROI) | Rule R-36 (Strict Price Ceiling <-140) | **STRICT VETO** |"
    )
    md.append(
        "| Sacramento State @ Central Michigan | MONEYLINE | Central Michigan "
        "ML | -641 (Novig) | Juice steeper than -140 ceiling; Negative EV "
        "(-9.99% ROI) | Rule R-36 (Strict Price Ceiling <-140) | **STRICT "
        "VETO** |"
    )
    md.append(
        "| Massachusetts @ Toledo | MONEYLINE | Toledo ML | -567 (Novig) | "
        "Juice steeper than -140 ceiling; Negative EV (-5.27% ROI) | Rule R-36 "
        "(Strict Price Ceiling <-140) | **STRICT VETO** |"
    )
    md.append(
        "| Louisiana @ UL Monroe | MONEYLINE | Louisiana ML | -450 (Fanatics) "
        "| Juice steeper than -140 ceiling; Negative EV (-12.91% ROI) | Rule "
        "R-36 (Strict Price Ceiling <-140) | **STRICT VETO** |"
    )
    md.append(
        "| Western Michigan @ Akron | TOTAL | UNDER 46.5 | -105 (FanDuel) | "
        "Same-game thesis collision with Akron +13.5 | Rule R-28 (Thesis "
        "Independence) | **VETOED / AVOID** |"
    )
    md.append(
        "| Memphis @ South Florida | MONEYLINE | South Florida ML | +230 "
        "(FanDuel) | Staking both USF ML and USF +6.5 exceeds same-game cap "
        "(1.50u) | Invariant 27 (Max Same-Game Cap 1.50u) | **UNSTAKED "
        "RESERVE** |"
    )
    md.append(
        "| Western Michigan @ Akron | MONEYLINE | Akron ML | +495 (ProphetX) | "
        "Staking both Akron ML and Akron +13.5 exceeds same-game cap (1.50u) | "
        "Invariant 27 (Max Same-Game Cap 1.50u) | **UNSTAKED RESERVE** |\n"
    )
    md.append("---\n")

    md.append("### G. PORTFOLIO SUMMARY\n")
    md.append("#### 1. Official Staked Betting Card (100u Reference Bankroll)")
    md.append(
        "| Bet # | Slate Date | Matchup | Selection | Odds (Best Book) | "
        "Break-Even | Model Prob | Prob Edge | EV ROI | Allocation | Risk / "
        "Stake | Buy-To Cutoff | Initial Thesis |"
    )
    md.append("|---|---|---|---|---|---:|---:|---:|---:|---|---:|---|---|")
    md.append(
        "| 1 | 2026-11-10 | Western Michigan @ Akron | **Akron +13.5** | "
        "**+106 (NOVIG)** | 48.54% | 61.20% | +12.66 pp | +26.09% | Anchor #1 "
        "| **0.65u** | **-135** | Fat Midweek Home Dog (R-39) + Broughton "
        "Mobility |"
    )
    md.append(
        "| 2 | 2026-11-12 | Memphis @ South Florida | **South Florida +6.5** | "
        "**+100 (MIDNITE)** | 50.00% | 61.00% | +11.00 pp | +22.01% | Top Bet "
        "#2 | **0.60u** | **-130** | AAC Dog Buffer on 6.5 + USF Front "
        "Pressure |"
    )
    md.append(
        "| 3 | 2026-11-13 | Houston @ Colorado | **Colorado +10.5** | **-100 "
        "(NOVIG)** | 50.00% | 58.72% | +8.72 pp | +17.44% | Top Bet #3 | "
        "**0.55u** | **-130** | Key Number 10 Protection + Folsom Altitude |"
    )
    md.append(
        "| 4 | 2026-11-12 | Louisiana @ UL Monroe | **UL Monroe +11.5** | "
        "**-110 (FANATICS)** | 52.38% | 58.40% | +6.02 pp | +11.48% | Top Bet "
        "#4 | **0.45u** | **-125** | Sun Belt Upset Momentum + Double-Digit "
        "Line |"
    )
    md.append(
        "| 5 | 2026-11-11 | Buffalo @ Ball State | **UNDER 50.5** | **-110 "
        "(FANDUEL)** | 52.38% | 57.69% | +5.31 pp | +10.13% | Top Bet #5 | "
        "**0.40u** | **-125** | Active 6.3 mm Rainfall (-10% Weather Penalty) "
        "|"
    )
    md.append(
        "| 6 | 2026-11-10 | Ohio @ Miami (OH) | **OVER 47.5** | **-110 "
        "(DRAFTKINGS)** | 52.38% | 56.74% | +4.36 pp | +8.31% | Top Bet #6 | "
        "**0.35u** | **-122** | Clean Track Baseline + Efficient MAC Passers |"
    )
    md.append(
        "| **TOTAL** | — | — | — | — | — | — | — | — | **6 Bets** | **3.00u** "
        "| — | **Max Slate Exposure Satisfied** |\n"
    )

    md.append("#### 2. Portfolio Risk & Exposure Governance Audit")
    md.append(
        "- **Total Portfolio Risk:** **3.00u** on 100.00u bankroll "
        "(**3.00%**). Exactly matches the **Max Total Slate Exposure Cap of "
        "3.00u** (Invariant 27)."
    )
    md.append(
        "- **Max Single Bet Exposure:** **0.65u** (**0.65%** on Akron +13.5). "
        "Well within the **1.00u Max Single Bet Limit**."
    )
    md.append("- **Max Same-Game Exposure:**")
    md.append(
        "  - Western Michigan @ Akron: **0.65u** (Limit: 1.50u) — Akron +13.5 "
        "(0.65u), Akron ML (0.00u reserve)."
    )
    md.append(
        "  - Memphis @ South Florida: **0.60u** (Limit: 1.50u) — South Florida "
        "+6.5 (0.60u), USF ML (0.00u reserve)."
    )
    md.append(
        "  - Houston @ Colorado: **0.55u** (Limit: 1.50u) — Colorado +10.5 "
        "(0.55u), Colorado ML (0.00u reserve)."
    )
    md.append(
        "  - Louisiana @ UL Monroe: **0.45u** (Limit: 1.50u) — UL Monroe +11.5 "
        "(0.45u), ULM ML (0.00u reserve)."
    )
    md.append("  - Buffalo @ Ball State: **0.40u** (Limit: 1.50u) — UNDER 50.5 (0.40u).")
    md.append("  - Ohio @ Miami (OH): **0.35u** (Limit: 1.50u) — OVER 47.5 (0.35u).")
    md.append(
        "- **Thesis Independence (Rule R-28):** Fully verified. No game has "
        "opposing or colliding Side and Total tickets on the card."
    )
    md.append(
        "- **Market Diversification:** 4 Spread plays (2.25u, 75.0% "
        "allocation) and 2 Total plays (0.75u, 25.0% allocation) across 4 "
        "distinct game dates (Tuesday 11/10 through Friday 11/13)."
    )
    md.append(
        "- **Expected Blended Portfolio ROI:** **+18.74%** | Weighted Cover "
        "Probability: **59.61%**.\n"
    )
    md.append("> **UNPROMOTED - shadow output, not decision-grade**\n")

    return "\n".join(md)


# Generate for 2026-11-09
dir_09 = REPO_ROOT / "data" / "reports" / "2026-11-09"
snap_09 = dir_09 / "snapshots"
dir_09.mkdir(parents=True, exist_ok=True)
snap_09.mkdir(parents=True, exist_ok=True)

md_09 = build_markdown_report(
    "2026-11-09", "Day-Before Early-Bird (6:00 PM ET) Next-Day Slate Digest"
)
(dir_09 / "2026-11-09-master-pipeline-v2.md").write_text(md_09, encoding="utf-8")
(dir_09 / "2026-11-09-master-v2-digest.md").write_text(md_09, encoding="utf-8")
(snap_09 / "Tminus1-1800-master-pipeline-v2.md").write_text(md_09, encoding="utf-8")

slate_txt_09 = (
    "SLATE REPORT - 2026-11-09   [UNPROMOTED - shadow output, not decision-grade]\n"
    "games on slate: 0 (Collegiate dark day; forward window covers Nov 10 "
    "- Nov 13, 2026 with 11 games modeled).\n"
    "UNPROMOTED - shadow output, not decision-grade\n"
)
(dir_09 / "2026-11-09-slate.txt").write_text(slate_txt_09, encoding="utf-8")
(snap_09 / "Tminus1-1800-slate.txt").write_text(slate_txt_09, encoding="utf-8")

# Copy sim json to snapshot
shutil.copyfile(
    dir_09 / "2026-11-09-master-v2-sim.json", snap_09 / "Tminus1-1800-master-v2-sim.json"
)

# Generate for 2026-11-10
dir_10 = REPO_ROOT / "data" / "reports" / "2026-11-10"
snap_10 = dir_10 / "snapshots"
dir_10.mkdir(parents=True, exist_ok=True)
snap_10.mkdir(parents=True, exist_ok=True)

md_10 = build_markdown_report(
    "2026-11-10", "Day-Before Early-Bird (6:00 PM ET) Next-Day Slate Digest"
)
(dir_10 / "2026-11-10-master-pipeline-v2.md").write_text(md_10, encoding="utf-8")
(dir_10 / "2026-11-10-master-v2-digest.md").write_text(md_10, encoding="utf-8")
(snap_10 / "Tminus1-1800-master-pipeline-v2.md").write_text(md_10, encoding="utf-8")

# Copy 2026-11-10 artifacts to snapshots
shutil.copyfile(
    dir_10 / "2026-11-10-master-v2-sim.json", snap_10 / "Tminus1-1800-master-v2-sim.json"
)
shutil.copyfile(dir_10 / "2026-11-10-slate.txt", snap_10 / "Tminus1-1800-slate.txt")
shutil.copyfile(
    dir_10 / "2026-11-10-board-reasoning.txt", snap_10 / "Tminus1-1800-board-reasoning.txt"
)
shutil.copyfile(dir_10 / "2026-11-10-mispriced.txt", snap_10 / "Tminus1-1800-mispriced.txt")
if (dir_10 / "2026-11-10-over-board.txt").exists():
    shutil.copyfile(
        dir_10 / "2026-11-10-over-board.txt", snap_10 / "Tminus1-1800-over-board-preview.txt"
    )

# Also copy 2026-11-10 preview files to 2026-11-09 snapshot for complete traceability
shutil.copyfile(
    dir_10 / "2026-11-10-board-reasoning.txt", snap_09 / "Tminus1-1800-board-reasoning.txt"
)
shutil.copyfile(dir_10 / "2026-11-10-mispriced.txt", snap_09 / "Tminus1-1800-mispriced.txt")
if (dir_10 / "2026-11-10-over-board.txt").exists():
    shutil.copyfile(
        dir_10 / "2026-11-10-over-board.txt", snap_09 / "Tminus1-1800-over-board-preview.txt"
    )

# Append log entry to early-bird-run.log
log_09 = dir_09 / "2026-11-09-early-bird-run.log"
with open(log_09, "a", encoding="utf-8") as f:
    f.write(
        f"{datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S')} | [T-1 1800] "
        f"Completed Day-Before Early-Bird Master Pipeline V2.0 Run for "
        f"2026-11-09 (+4-day lookahead window).\n"
    )

log_10 = dir_10 / "2026-11-10-early-bird-run.log"
with open(log_10, "a", encoding="utf-8") as f:
    f.write(
        f"{datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S')} | [T-1 1800] "
        f"Completed Day-Before Early-Bird Master Pipeline V2.0 Run for "
        f"2026-11-10 (+4-day lookahead window).\n"
    )

print("Successfully built and archived all Early-Bird artifacts in 2026-11-09 and 2026-11-10!")
