# CFB Postgame Audit — 2026-10-23 Slate

**Audit snapshot:** 2026-10-24 05:08 UTC (01:08 ET)  
**Scope:** latest frozen OVER-board snapshot, published 2026-10-23 21:59:22 UTC. This is a shadow research board, not an approved betting card. At audit time UMass–UConn and Army–Tulsa were final; NC State–Stanford was live in Q4, so its four picks remain pending.  
**Source of pregame predictions:** `over_board_snapshots`, slate date `2026-10-23`.  
**Source of actuals:** refreshed CFBD team boxes, ESPN game summaries, and the pipeline's frozen-snapshot settlement.

## A. Executive Performance Summary

The frozen board emitted 15 yardage OVER candidates. Eleven were gradeable across two completed games; 10 cleared their stored lines and one missed. This 10/11 (90.9%) rate is a descriptive result for this small, highly correlated sample. **All 11 graded candidates used inferred, unposted marks**, so this is not a record of wins on sportsbook lines and cannot establish profitability or a real betting edge. Four NC State–Stanford picks are pending.

The strongest projection miss was rushing: all five gradeable rushing projections came in below actual yardage, by an average of 89.9 yards. The two combined receiving-yardage projections were close (418.0 vs 423 and 373.3 vs 371). Two games are far too little evidence to change model weights. No original game-score predictions, written matchup rationales, ticket odds, stake sizes, or placed-ticket ledger were saved with this snapshot.

The October 24 daily refresh also reported 72,046 Outlier odds rows but **zero team-prop rows** over four slates. This is a confirmed missing-input condition for the refresh; the evidence does not distinguish “no offers returned” from an upstream feed or market-mapping problem.

**Status:** `UNPROMOTED - shadow output, not decision-grade`.

## B. Game-by-Game Audit

### UMass at UConn

Final: **UConn 35, UMass 16** (51 points). UConn scored 7/14/7/7; UMass scored 3/0/0/13. UConn gained 438 yards (265 rush, 173 net pass), ran 46 times for 5.8 yards/carry, and held the ball 34:15. UMass gained 303 yards (53 rush, 250 pass), ran 22 times for 2.4 yards/carry, and had 10 penalties for 100 yards. Both teams had zero turnovers. ESPN box score: https://www.espn.com/college-football/boxscore/_/gameId/401861965

Market context at the stored consensus capture (21:44:30 UTC): UConn -12.5, total 53.5, UConn moneyline consensus -525. UConn covered by 6.5; the game finished 2.5 points under the total. These are market outcomes, not saved AI game-line predictions.

| Frozen OVER pick | Line | Projection | Actual | Result | Projection minus actual |
|---|---:|---:|---:|---|---:|
| Game receiving yards OVER | 380.5 | 418.0 | 423 | Win | -5.0 |
| Massachusetts receiving yards OVER | 210.5 | 231.4 | 250 | Win | -18.6 |
| UConn receiving yards OVER | 170.5 | 186.6 | 173 | Win | +13.6 |
| UConn rushing yards OVER | 105.5 | 116.2 | 265 | Win | -148.8 |
| Game rushing yards OVER | 225.5 | 239.1 | 318 | Win | -78.9 |

The UConn rushing result was driven by actual volume and efficiency (46 carries, 5.8 yards per carry). The snapshot has no pregame rationale or carry/tempo forecast to show whether those were anticipated.

### Army at Tulsa

Final: **Army 38, Tulsa 35** (73 points). Army scored 10/10/8/10; Tulsa scored 7/7/14/7. Army gained 384 yards (275 rush, 109 net pass), ran 51 times for 5.4 yards/carry, and had 33:34 possession. Tulsa gained 410 yards (148 rush, 262 pass), ran 26 times for 5.7 yards/carry, and had one interception. ESPN box score: https://www.espn.com/college-football/boxscore/_/gameId/401862808

The stored 21:44:30 UTC consensus had Tulsa narrowly favored on the moneyline and Tulsa -1.5; the closing market later showed Army -1.5. The game finished 19.5 points over the stored 53.5 total. Market movement is context only; the snapshot contains no AI side or total pick.

| Frozen OVER pick | Line | Projection | Actual | Result | Projection minus actual |
|---|---:|---:|---:|---|---:|
| Game rushing yards OVER | 275.5 | 312.2 | 423 | Win | -110.8 |
| Game receiving yards OVER | 340.5 | 373.3 | 371 | Win | +2.3 |
| Army rushing yards OVER | 160.5 | 184.7 | 275 | Win | -90.3 |
| Tulsa receiving yards OVER | 200.5 | 220.1 | 262 | Win | -41.9 |
| Tulsa rushing yards OVER | 115.5 | 127.5 | 148 | Win | -20.5 |
| Army receiving yards OVER | 145.5 | 153.2 | 109 | Loss | +44.2 |

### Pending game

At the audit cutoff, NC State–Stanford was still live in Q4 (Stanford 28, NC State 21 at 14:50). Its four frozen picks (Stanford receiving, game receiving, NC State receiving, and game rushing) are **pending**, not losses or wins. The [live scoreboard](https://www.cbssports.com/college-football/schedule/FBS/2026/regular/8/) showed the game in progress at the cutoff.

## C. Biggest Analytical Misses

1. **Rushing volume was materially underprojected in both completed games.** All five rushing-yard projections undershot actuals; average residual was -89.9 yards. The largest were UConn rush (-148.8) and Army–Tulsa combined rush (-110.8). This is a confirmed projection discrepancy; its pregame cause is not established because no possession, carry, trench, or matchup rationale was saved.
2. **Army receiving yards were overprojected.** Army produced 109 net passing yards against a 153.2 projection and 145.5 inferred line. This was the only miss among the 11 gradeable candidates.
3. **The apparent hit rate is not a market-bet result.** Every gradeable line is flagged `inferred_mark`; no exact sportsbook price or stake is stored. Treating 10/11 as betting performance would be an execution and reporting error.

No five-item ranking is justified from two games; the remaining causes are unknown or untestable from the saved pregame record.

## D. Root-Cause Analysis

| Finding | Classification | Evidence | Confidence in cause |
|---|---|---|---|
| Rushing estimates too low | Modeling failure observed; mechanism unconfirmed | Five of five actual rush totals exceeded the projections, by 20.5–148.8 yards. Army and UConn each had 46+ rushing attempts; box-score efficiency was 5.4–5.8 yards/carry for the two lead rushing teams. | Strong that forecasts missed; low that we know why |
| Army receiving estimate too high | Modeling miss observed; mechanism unconfirmed | Actual 109 vs 153.2 projection; inferred OVER mark 145.5 missed. | Moderate for this pick only |
| Can't calculate ticket return | Missing execution evidence | No ticket, price, stake, or posted prop quote; all graded marks are inferred. | Confirmed |
| Posted prop-market coverage unavailable on the refresh | Missing market input | Daily reported zero Outlier team-prop rows across four slates; whether no offers existed or retrieval/mapping failed is not resolved by the run summary. | Confirmed zero rows; cause unresolved |
| Original rationale/injuries/weather unavailable | Missing information in retained audit record | Frozen snapshot stores projection, line, probability, tier, flags, and inclusion reasons, but not narrative rationale, personnel status, or the exact feature values used. | Confirmed |

Avoid hindsight claims that a disciplined pregame analyst should have forecast the high rush totals; the saved record does not contain enough point-in-time evidence to make that counterfactual.

## E. Recurring Patterns

Within this slate, rushing projections were low in both games, while combined receiving projections were close (absolute errors 5.0 and 2.3 yards). Team receiving forecasts were mixed. These are within-slate observations, not a recurring seasonal pattern: only two games and eleven inferred-line observations are available.

## F. Updated Betting Performance Metrics

| Metric | Result |
|---|---:|
| Frozen OVER candidates | 15 |
| Gradeable / pending | 11 / 4 |
| Proxy line clears / misses | 10 / 1 |
| Proxy hit rate | 90.9% (10 of 11) |
| Gradeable marks inferred | 11 of 11 |
| Mean predicted OVER probability | 63.2% |
| Brier score / log loss | 0.148 / 0.482 (descriptive only) |
| Mean projection residual (projection - actual) | -41.3 yards |
| Mean absolute projection error | 52.3 yards |
| Units / ROI / odds / prop CLV | Unavailable; no wager ledger, stake, or exact prop price |
| Current refresh team-prop feed | 0 Outlier team-prop rows across 4 slates; upstream cause unresolved |

The 27.7-point gap between the mean stated probability and realized proxy hit rate is not a stable calibration estimate. The observations are clustered in two games, every graded line is synthetic/inferred, and four more outcomes are pending. No ROI, win/loss ticket record, or closing-line value should be derived from this table.

## G. AI Improvement Action Plan

| Priority | Proposed work | Test and adoption rule |
|---|---|---|
| 1 | Break rushing projections into expected carries, yards/carry, and game-script/possession components. Review option/run-heavy identities and opponent-adjusted front strength. | Freeze each component pre-kickoff; compare against final carry count and rushing efficiency over at least 3–4 Saturdays. Keep this experimental until a larger held-out sample shows lower rush-yard MAE without degrading other families. |
| 2 | Keep inferred lines out of wager-grade performance reporting; require a contemporaneous posted quote, book, side, and price for bet grading. | Report proxy projection results separately from posted-line results. No inferred candidate can enter ticket ROI or actionable-card counts. |
| 3 | Persist a compact point-in-time audit row with feature values and rationale references. | Verify every future pick can be reconstructed from data timestamped before kickoff; label missing injury/weather/market inputs explicitly. |

No model weights or permanent rules were changed from this two-game sample.

## H. Updated Lessons-Learned Log

No cumulative CFB lessons file was present in `docs/scorecards`; this audit creates one at [lessons_learned.md](lessons_learned.md). New entries are `UNDER INVESTIGATION` and `IDENTIFIED`, not validated changes.

## I. Next-Week Analytical Checklist

- Record the timestamp, sportsbook, posted line, both-sided price, and market availability for every candidate.
- Label inferred projections as research-only wherever they appear; exclude them from ticket ROI and bet hit rate.
- Record expected carries and yards/carry separately; compare both with actuals after games.
- Preserve the spread, total, moneyline, injury/QB, weather, and matchup inputs used at prediction time.
- Freeze the board before kickoff and settle only against final official box scores. Keep pending games separate.
- Do not raise rushing weights or stake sizes until forward testing across multiple Saturdays supports it.

## J. Final Accountability Assessment

The evidence supports one firm accountability conclusion: inferred-yardage candidates must not be presented or counted as executed bets. It also shows that this slate's five rush-yard projections were substantially below actuals, while combined receiving projections were close. The saved pregame artifacts do not show enough about carries, trench matchup, injuries, weather, or written reasoning to say which rushing misses were preventable. The appropriate next action is to preserve those inputs and test a carries/efficiency decomposition prospectively, not rewrite these forecasts or recalibrate from two games.

## Technical pipeline note

During point-in-time market review, an incorrect optional `game_id` SQL-parameter order was found in the optimized current-market selector. It could make per-game historical lookups return no rows; the full-slate report path was unaffected. The parameter order was corrected. For UMass–UConn and Army–Tulsa, the optimized per-game query returned the same 426 and 422 historical market rows as the prior correlated selector at the frozen cutoff. No full test suite was run.
