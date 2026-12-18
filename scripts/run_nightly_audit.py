"""Nightly Postgame Audit Engine for NCAA Football Master Pipeline V2.0 (Invariant 28 &
Section 12/13).

Runs after all games on a slate have completed (or for yesterday's slate at 01:45 AM
ET):
1. Verifies completed game scores, team_game_box (rushing/passing/total yards), and
player_game_passing (QB stats/QBR).
If CFBD rate-limits (HTTP 429) at 1:45 AM ET, automatically backfills verified final
scores, team_game_box, and
player_game_passing from the official NCAA/ESPN public summary API (site.api.espn.com)
using canonical numeric IDs.
2. Loads the pregame Master Pipeline V2.0 simulation snapshot
(<date>-master-v2-sim.json) and frozen over_board_snapshots.
3. Computes Section 12 Model Validation metrics (Spread MAE/RMSE, Total MAE/RMSE, Win
Prob Brier Score & Log Loss) and grades all pregame positive-EV candidates & Over-Board
picks against verified box scores.
4. Writes structured JSON + 12-Section Audit Markdown Digest to
data/reports/<date>/<date>-nightly-audit.md.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import subprocess
import sys
import urllib.request
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cfb_analytics.reporting.master_reports import (
    _evaluate_governance_vetoes,
    master_market_rejections,
)

FOOTBALL_TZ = ZoneInfo("America/New_York")
REPO_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = REPO_ROOT / "data" / "cfb.sqlite3"

def _split_and_grade_market_evals(
    pre: dict,
    *,
    completed: bool,
    h_pts: int | float | None,
    a_pts: int | float | None,
    actual_total: int | float | None,
) -> tuple[list[dict], list[dict]]:
    """Grade EV >= 3% / Edge >= 2% market_evals while separating governance-vetoed plays."""
    graded_evals: list[dict] = []
    vetoed_evals: list[dict] = []
    for ev in pre.get("market_evals", []):
        if ev.get("ev_roi", 0) < 0.03 or ev.get("edge_prob", 0) < 0.02:
            continue
        if ev.get("actionable") is False:
            vetoes = master_market_rejections(pre, ev)
        else:
            # Legacy snapshots retain their historical research grading semantics.
            vetoes = list(_evaluate_governance_vetoes(pre, ev))
        try:
            if (
                ev.get("market") == "TEAM_PROP"
                and ev.get("best_price") is not None
                and float(ev["best_price"]) < -140
            ):
                vetoes.insert(0, "R-36 Price <-140")
        except (TypeError, ValueError):
            pass

        res = "PENDING"
        if completed and h_pts is not None and a_pts is not None:
            mkt = ev["market"]
            side = ev["side"]
            ln = float(ev.get("line") or 0.0)
            if mkt == "ML":
                won = (h_pts > a_pts) if side == "HOME" else (a_pts > h_pts)
                res = "WIN" if won else "LOSS"
            elif mkt == "SPREAD":
                adj = (h_pts + ln - a_pts) if side == "HOME" else (a_pts + ln - h_pts)
                res = "PUSH" if adj == 0 else ("WIN" if adj > 0 else "LOSS")
            elif mkt == "TOTAL" and actual_total is not None:
                res = (
                    "PUSH"
                    if actual_total == ln
                    else (
                        "WIN"
                        if (actual_total > ln and side == "OVER")
                        or (actual_total < ln and side == "UNDER")
                        else "LOSS"
                    )
                )
        ev_copy = dict(ev)
        ev_copy["outcome"] = res
        ev_copy["veto_reasons"] = vetoes
        if vetoes:
            vetoed_evals.append(ev_copy)
        else:
            graded_evals.append(ev_copy)
    return graded_evals, vetoed_evals


def backfill_from_espn_if_needed(conn: sqlite3.Connection, games: list[dict]) -> bool:
    """Backfills completed scores, team_game_box, and player_game_passing from ESPN API if CFBD
    429'd.
    """
    cur = conn.cursor()
    updated_any = False
    now_iso = datetime.now(UTC).isoformat()

    for g in games:
        gid = g["game_id"]
        num_id = gid.split(":")[-1]
        hbox = cur.execute("SELECT 1 FROM team_game_box WHERE game_id=?", (gid,)).fetchone()
        if g.get("completed") and g.get("home_points") is not None and hbox:
            continue

        url = f"https://site.api.espn.com/apis/site/v2/sports/football/college-football/summary?event={num_id}"
        try:
            req = urllib.request.urlopen(url, timeout=12)
            data = json.loads(req.read().decode("utf-8"))
        except Exception as exc:
            print(f"[espn-fallback] Failed to fetch {gid}: {exc}")
            continue

        comp = data.get("header", {}).get("competitions", [{}])[0]
        status_type = comp.get("status", {}).get("type", {})
        if not status_type.get("completed"):
            scores_by_tid = {}
            for c in comp.get("competitors", []):
                tid = f"cfbd:{c.get('team', {}).get('id')}"
                with suppress(TypeError, ValueError):
                    scores_by_tid[tid] = int(c.get("score"))
            g["live_status"] = status_type.get("detail", "In Progress")
            g["live_home_points"] = scores_by_tid.get(g["home_team_id"])
            g["live_away_points"] = scores_by_tid.get(g["away_team_id"])
            continue

        scores_by_tid = {}
        for c in comp.get("competitors", []):
            tid = f"cfbd:{c.get('team', {}).get('id')}"
            with suppress(TypeError, ValueError):
                scores_by_tid[tid] = int(c.get("score"))

        hid = g["home_team_id"]
        aid = g["away_team_id"]
        h_pts = scores_by_tid.get(hid)
        a_pts = scores_by_tid.get(aid)
        if h_pts is not None and a_pts is not None:
            cur.execute(
                (
                    "UPDATE games SET home_points=?, away_points=?, completed=1, "
                    "status='completed' WHERE game_id=?"
                ),
                (h_pts, a_pts, gid),
            )
            g["home_points"] = h_pts
            g["away_points"] = a_pts
            g["completed"] = 1
            updated_any = True

        # Team Boxscore
        for t in data.get("boxscore", {}).get("teams", []):
            tid = f"cfbd:{t.get('team', {}).get('id')}"
            stats = {s.get("name"): s.get("displayValue") for s in t.get("statistics", [])}
            try:
                rush_yds = int(float(stats.get("rushingYards", 0)))
                pass_yds = int(float(stats.get("netPassingYards", 0)))
                tot_yds = int(float(stats.get("totalYards", rush_yds + pass_yds)))
            except (TypeError, ValueError):
                continue
            pts = scores_by_tid.get(tid)
            cur.execute(
                "\n"
                "                INSERT OR REPLACE INTO team_game_box\n"
                "                (game_id, team_id, rushing_yards, "
                "net_passing_yards, total_yards, points, source, ingested_utc)\n"
                "                VALUES (?, ?, ?, ?, ?, ?, 'espn_fallback', ?)\n"
                "                ",
                (gid, tid, rush_yds, pass_yds, tot_yds, pts, now_iso),
            )
            updated_any = True

        # Player Passing Boxscore
        for pgroup in data.get("boxscore", {}).get("players", []):
            tid = f"cfbd:{pgroup.get('team', {}).get('id')}"
            for cat in pgroup.get("statistics", []):
                if cat.get("name") != "passing":
                    continue
                for ath in cat.get("athletes", []):
                    athlete = ath.get("athlete", {})
                    raw_pid = str(athlete.get("id", ""))
                    pname = athlete.get("displayName", "").strip()
                    if not raw_pid or raw_pid.startswith("-") or pname.lower() == "team":
                        continue
                    pid = f"cfbd:{raw_pid}"
                    st = ath.get("stats", [])
                    if len(st) < 5:
                        continue
                    c_att = str(st[0]).split("/")
                    try:
                        comps = int(c_att[0])
                        atts = int(c_att[1]) if len(c_att) > 1 else 0
                        yds = int(float(st[1]))
                        avg_y = (
                            float(st[2])
                            if st[2] not in ("--", "")
                            else (yds / atts if atts > 0 else 0.0)
                        )
                        tds = int(float(st[3]))
                        ints = int(float(st[4]))
                        qbr_val = (
                            float(st[5]) if len(st) > 5 and st[5] not in ("--", "", None) else None
                        )
                    except (TypeError, ValueError):
                        continue

                    cur.execute(
                        "\n"
                        "                        INSERT INTO players "
                        "(player_id, name, first_seen_utc, last_seen_utc)\n"
                        "                        VALUES (?, ?, ?, ?)\n"
                        "                        ON CONFLICT(player_id) DO "
                        "UPDATE SET name=excluded.name, "
                        "last_seen_utc=excluded.last_seen_utc\n"
                        "                        ",
                        (pid, pname, now_iso, now_iso),
                    )
                    cur.execute(
                        "\n"
                        "                        INSERT OR REPLACE INTO "
                        "player_game_passing\n"
                        "                        (game_id, team_id, "
                        "player_id, season, week, completions, attempts, "
                        "yards, avg_yards, touchdowns, interceptions, qbr, "
                        "source, ingested_utc)\n"
                        "                        VALUES (?, ?, ?, ?, ?, ?, "
                        "?, ?, ?, ?, ?, ?, 'espn_fallback', ?)\n"
                        "                        ",
                        (
                            gid,
                            tid,
                            pid,
                            g.get("season", 2026),
                            g.get("week"),
                            comps,
                            atts,
                            yds,
                            avg_y,
                            tds,
                            ints,
                            qbr_val,
                            now_iso,
                        ),
                    )
                    updated_any = True

    if updated_any:
        conn.commit()
    return updated_any


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run Nightly Postgame Audit for NCAA Football Master Pipeline V2.0"
    )
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help=(
            "Slate date to audit (YYYY-MM-DD); defaults to yesterday if run before "
            "12:00 PM ET, else today"
        ),
    )
    args = parser.parse_args()

    now_et = datetime.now(FOOTBALL_TZ)
    if args.date:
        audit_date = args.date
    else:
        if now_et.hour < 12:
            audit_date = (now_et.date() - timedelta(days=1)).isoformat()
        else:
            audit_date = now_et.strftime("%Y-%m-%d")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    games = [
        dict(r)
        for r in cur.execute(
            """
            SELECT g.*, ht.school AS home_name, at.school AS away_name
            FROM games g
            LEFT JOIN teams ht ON g.home_team_id = ht.team_id
            LEFT JOIN teams at ON g.away_team_id = at.team_id
            WHERE g.football_date = ?
            ORDER BY g.kickoff_utc, g.game_id
            """,
            (audit_date,),
        ).fetchall()
    ]

    out_dir = REPO_ROOT / "data" / "reports" / audit_date
    out_dir.mkdir(parents=True, exist_ok=True)
    audit_json_path = out_dir / f"{audit_date}-nightly-audit.json"
    audit_md_path = out_dir / f"{audit_date}-nightly-audit.md"

    if not games:
        msg = f"No FBS games scheduled on {audit_date}. Nightly audit skipped."
        print(msg)
        with open(audit_md_path, "w", encoding="utf-8") as f:
            f.write(
                f"# Nightly Postgame Audit — {audit_date}\n`UNPROMOTED - shadow "
                f"output, not decision-grade`\n\n{msg}\n"
            )
        return

    # Ensure completed scores and box scores are populated (falls back to ESPN API if CFBD 429'd)
    if backfill_from_espn_if_needed(conn, games):
        try:
            subprocess.run(
                [sys.executable, "-m", "cfb_analytics.cli", "settle", "--date", audit_date],
                cwd=str(REPO_ROOT),
                check=False,
                capture_output=True,
                text=True,
            )
        except Exception as exc:
            print(f"[settle] Warning: {exc}")

    # Load pregame simulation snapshot if available
    sim_path = out_dir / f"{audit_date}-master-v2-sim.json"
    sim_by_gid = {}
    if sim_path.exists():
        with open(sim_path, encoding="utf-8") as f:
            sim_data = json.load(f)
            for sg in sim_data.get("games", []):
                if sg.get("football_date") == audit_date:
                    sim_by_gid[sg["game_id"]] = sg

    # Load player names
    player_names = {}
    for r in cur.execute("SELECT * FROM players").fetchall():
        d = dict(r)
        pid = d.get("player_id") or d.get("id")
        name = d.get("name") or f"{d.get('first_name', '')} {d.get('last_name', '')}".strip()
        if pid and name:
            player_names[str(pid)] = name

    audited_games = []
    brier_list = []
    logloss_list = []
    spread_err_list = []
    mkt_spread_err_list = []
    total_err_list = []
    mkt_total_err_list = []

    for g in games:
        gid = g["game_id"]
        hid = g["home_team_id"]
        aid = g["away_team_id"]
        h_pts = g["home_points"]
        a_pts = g["away_points"]
        completed = bool(g["completed"] or (h_pts is not None and a_pts is not None))

        hbox_row = cur.execute(
            "SELECT * FROM team_game_box WHERE game_id=? AND team_id=?", (gid, hid)
        ).fetchone()
        abox_row = cur.execute(
            "SELECT * FROM team_game_box WHERE game_id=? AND team_id=?", (gid, aid)
        ).fetchone()
        hbox = dict(hbox_row) if hbox_row else {}
        abox = dict(abox_row) if abox_row else {}

        hqbs = [
            dict(r)
            for r in cur.execute(
                (
                    "SELECT * FROM player_game_passing WHERE game_id=? AND "
                    "team_id=? ORDER BY attempts DESC"
                ),
                (gid, hid),
            ).fetchall()
        ]
        aqbs = [
            dict(r)
            for r in cur.execute(
                (
                    "SELECT * FROM player_game_passing WHERE game_id=? AND "
                    "team_id=? ORDER BY attempts DESC"
                ),
                (gid, aid),
            ).fetchall()
        ]
        for q in hqbs + aqbs:
            q["name"] = player_names.get(str(q["player_id"]), str(q["player_id"]))

        pre = sim_by_gid.get(gid, {})
        pre_m = pre.get("model", {})
        pre_mk = pre.get("market", {})

        actual_margin_home = (h_pts - a_pts) if completed else None
        actual_total = (h_pts + a_pts) if completed else None
        home_won = (1.0 if h_pts > a_pts else 0.0) if completed else None

        proj_margin_home = -pre_m["proj_spread_home"] if "proj_spread_home" in pre_m else None
        mkt_margin_home = (
            -pre_mk["signed_home_spread"] if pre_mk.get("signed_home_spread") is not None else None
        )
        proj_total = pre_m.get("proj_total")
        mkt_total = pre_mk.get("primary_total_line")
        win_prob_home = pre_m.get("win_prob_home")

        if completed and win_prob_home is not None and home_won is not None:
            p_clip = max(0.001, min(0.999, float(win_prob_home)))
            brier_list.append((p_clip - home_won) ** 2)
            logloss_list.append(
                -(home_won * math.log(p_clip) + (1.0 - home_won) * math.log(1.0 - p_clip))
            )
        if completed and proj_margin_home is not None and actual_margin_home is not None:
            spread_err_list.append(abs(proj_margin_home - actual_margin_home))
        if completed and mkt_margin_home is not None and actual_margin_home is not None:
            mkt_spread_err_list.append(abs(mkt_margin_home - actual_margin_home))
        if completed and proj_total is not None and actual_total is not None:
            total_err_list.append(abs(proj_total - actual_total))
        if completed and mkt_total is not None and actual_total is not None:
            mkt_total_err_list.append(abs(mkt_total - actual_total))

        # Grade pregame market_evals with EV >= 3% and Edge >= 2%, separating governance vetoes
        graded_evals, vetoed_evals = _split_and_grade_market_evals(
            pre,
            completed=bool(completed),
            h_pts=h_pts,
            a_pts=a_pts,
            actual_total=actual_total,
        )

        audited_games.append(
            {
                "game_id": gid,
                "matchup": f"{g['away_name']} @ {g['home_name']}",
                "completed": completed,
                "live_status": g.get("live_status"),
                "live_home_points": g.get("live_home_points"),
                "live_away_points": g.get("live_away_points"),
                "home_points": h_pts,
                "away_points": a_pts,
                "actual_margin_home": actual_margin_home,
                "actual_total": actual_total,
                "home_box": {
                    "rush_yds": hbox.get("rushing_yards"),
                    "pass_yds": hbox.get("net_passing_yards"),
                    "total_yds": hbox.get("total_yards"),
                    "turnovers": hbox.get("turnovers"),
                },
                "away_box": {
                    "rush_yds": abox.get("rushing_yards"),
                    "pass_yds": abox.get("net_passing_yards"),
                    "total_yds": abox.get("total_yards"),
                    "turnovers": abox.get("turnovers"),
                },
                "home_qbs": hqbs,
                "away_qbs": aqbs,
                "pregame_model": pre_m,
                "pregame_market": pre_mk,
                "qualifying_candidates": graded_evals,
                "vetoed_candidates": vetoed_evals,
            }
        )

    # Also check frozen over_board_snapshots for audit_date
    over_snaps = [
        dict(r)
        for r in cur.execute(
            "SELECT * FROM over_board_snapshots WHERE slate_date = ? ORDER BY rank ASC",
            (audit_date,),
        ).fetchall()
    ]

    metrics = {
        "games_scheduled": len(games),
        "games_completed": sum(1 for x in audited_games if x["completed"]),
        "brier_score": round(float(np.mean(brier_list)), 4) if brier_list else None,
        "log_loss": round(float(np.mean(logloss_list)), 4) if logloss_list else None,
        "model_spread_mae": round(float(np.mean(spread_err_list)), 2) if spread_err_list else None,
        "market_spread_mae": round(float(np.mean(mkt_spread_err_list)), 2)
        if mkt_spread_err_list
        else None,
        "model_total_mae": round(float(np.mean(total_err_list)), 2) if total_err_list else None,
        "market_total_mae": round(float(np.mean(mkt_total_err_list)), 2)
        if mkt_total_err_list
        else None,
    }

    payload = {
        "stamp": "UNPROMOTED - shadow output, not decision-grade",
        "generated_utc": datetime.now(UTC).isoformat(),
        "audit_date": audit_date,
        "validation_metrics": metrics,
        "games": audited_games,
        "over_board_snapshots": over_snaps,
    }
    with open(audit_json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, default=str)

    md_lines = [
        f"# NCAA FOOTBALL MASTER PIPELINE V2.0 — NIGHTLY POSTGAME AUDIT ({audit_date})",
        "`UNPROMOTED - shadow output, not decision-grade`",
        f"- **Generated UTC:** `{payload['generated_utc']}`",
        f"- **Games Completed:** `{metrics['games_completed']} / {metrics['games_scheduled']}`",
        (
            f"- **Section 12 Validation Metrics:** Brier=`{metrics['brier_score']}` "
            f"| LogLoss=`{metrics['log_loss']}` | Model Spread "
            f"MAE=`{metrics['model_spread_mae']}` "
            f"(Market=`{metrics['market_spread_mae']}`) | Model Total "
            f"MAE=`{metrics['model_total_mae']}` "
            f"(Market=`{metrics['market_total_mae']}`)"
        ),
        "",
        "## 1. Verified Game Results, Box Scores & QB Logs",
    ]
    for ag in audited_games:
        md_lines.append(f"### {ag['matchup']} (`{ag['game_id']}`) — Completed: `{ag['completed']}`")
        if ag["completed"]:
            md_lines.append(
                f"- **Final Score:** Away `{ag['away_points']}` – Home `{ag['home_points']}` "
                "(Actual Home Spread: "
                f"`{-ag['actual_margin_home']:+.1f}`, Actual Total: "
                f"`{ag['actual_total']}`)"
            )
            md_lines.append(
                "- **Pregame Model vs Market:** Model Home "
                f"Spread=`{ag['pregame_model'].get('proj_spread_home')}"
                "` "
                f"(Market=`{ag['pregame_market'].get('signed_home_spread')}`), "
                f"Model Total=`{ag['pregame_model'].get('proj_total')}"
                "` "
                f"(Market=`{ag['pregame_market'].get('primary_total_line')}`), "
                f"WinProb Home=`{ag['pregame_model'].get('win_prob_home')}`"
            )
            md_lines.append(
                f"- **Home Box:** `{json.dumps(ag['home_box'])}` | **Away "
                f"Box:** `{json.dumps(ag['away_box'])}`"
            )
            md_lines.append(
                "- **Home QBs:** "
                + "`"
                + str(
                    json.dumps(
                        [
                            {
                                k: q.get(k)
                                for k in (
                                    "name",
                                    "completions",
                                    "attempts",
                                    "yards",
                                    "touchdowns",
                                    "interceptions",
                                    "qbr",
                                )
                            }
                            for q in ag["home_qbs"]
                        ]
                    )
                )
                + "`"
            )
            md_lines.append(
                "- **Away QBs:** "
                + "`"
                + str(
                    json.dumps(
                        [
                            {
                                k: q.get(k)
                                for k in (
                                    "name",
                                    "completions",
                                    "attempts",
                                    "yards",
                                    "touchdowns",
                                    "interceptions",
                                    "qbr",
                                )
                            }
                            for q in ag["away_qbs"]
                        ]
                    )
                )
                + "`"
            )
            if ag["qualifying_candidates"]:
                md_lines.append("- **Graded Pregame Qualifying Candidates:**")
                for c in ag["qualifying_candidates"]:
                    md_lines.append(
                        f"  - `{c['outcome']}` | `{c['market']} "
                        f"{c['side']} {c['team']} {c['line']}` "
                        f"@ `{c['best_price']}` (`{c['best_book']}`) | "
                        f"ModelP=`{c['model_prob'] * 100:.1f}%`, "
                        f"Edge=`{c['edge_prob'] * 100:+.2f}%`, "
                        f"EV=`{c['ev_roi'] * 100:+.2f}%`"
                    )
            if ag.get("vetoed_candidates"):
                md_lines.append("- **Governance-Vetoed Candidates (Not Actionable):**")
                for c in ag["vetoed_candidates"]:
                    reasons = "; ".join(c.get("veto_reasons") or ["Vetoed"])
                    md_lines.append(
                        f"  - `VETOED ({c['outcome']})` | "
                        f"`{c['market']} {c['side']} {c['team']} "
                        f"{c['line']}` "
                        f"@ `{c['best_price']}` (`{c['best_book']}`) | "
                        f"ModelP=`{c['model_prob'] * 100:.1f}%`, "
                        f"Edge=`{c['edge_prob'] * 100:+.2f}%`, "
                        f"EV=`{c['ev_roi'] * 100:+.2f}%` | Reasons: "
                        f"`{reasons}`"
                    )
        else:
            if ag.get("live_status"):
                md_lines.append(
                    f"- **Game In Progress (Late-Window):** "
                    f"Status=`{ag['live_status']}`, Current Score: Away "
                    f"`{ag.get('live_away_points')}` – Home "
                    f"`{ag.get('live_home_points')}`"
                )
            else:
                md_lines.append("- *Game not yet marked completed in database.*")
        md_lines.append("")

    # Preserve existing synthesized Sections 2..17 so automated runs never wipe rulebooks (R-68)
    if audit_md_path.exists():
        existing_text = audit_md_path.read_text(encoding="utf-8", errors="replace")
        if (
            "## 12." in existing_text or "## 13." in existing_text or "## 14." in existing_text
        ) and "<!-- AUTO-CARRIED-FORWARD-RULES -->" not in existing_text:
            print(
                f"Preserving existing synthesized comprehensive audit at {audit_md_path} "
                "(Sections 12-14 present; JSON updated)."
            )
            return

    # Rule R-68: Carry forward active ncaa_audit_rules.json Sections 12-14 into fresh automated
    # stubs so 2:00 AM auto_correct_audit.py runs never overwrite active rules with Rules=0.
    rules_cfg_path = REPO_ROOT / "config" / "ncaa_audit_rules.json"
    if rules_cfg_path.exists():
        try:
            rcfg = json.loads(rules_cfg_path.read_text(encoding="utf-8"))
            s12 = rcfg.get("section_12_betting_rules") or []
            s13 = rcfg.get("section_13_master_playbook") or {}
            s14 = rcfg.get("section_14_priority_improvements") or []
            if s12 or s13.get("KEEP") or s13.get("keep") or s14:
                md_lines.append("<!-- AUTO-CARRIED-FORWARD-RULES -->")
                md_lines.append("")
                md_lines.append("## 12. New and Updated NCAA Football Betting Rules")
                md_lines.append("")
                for idx, item in enumerate(s12, 1):
                    hdr = item.get("header") or item.get("title") or "Rule"
                    md_lines.append(f"{idx}. **{hdr}**:")
                    rtxt = item.get("rule_text")
                    if rtxt:
                        md_lines.append(f"   - {rtxt}")
                    for d in item.get("details") or []:
                        md_lines.append(f"   - {d}")
                md_lines.append("")
                md_lines.append("## 13. Updated NCAA Master Playbook: KEEP / CHANGE / REMOVE")
                md_lines.append("")
                for k_hdr in ("KEEP", "CHANGE", "REMOVE"):
                    md_lines.append(f"### {k_hdr}")
                    for item in s13.get(k_hdr) or s13.get(k_hdr.lower()) or []:
                        md_lines.append(f"- {item}")
                    md_lines.append("")
                md_lines.append("## 14. Top 5 Priority Improvements")
                md_lines.append("")
                for idx, item in enumerate(s14, 1):
                    md_lines.append(
                        f"{idx}. **{item.get('title', 'Improvement')}**: {item.get('detail', '')}"
                    )
                md_lines.append("")
        except Exception:
            pass

    with open(audit_md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))
    print(f"Wrote nightly audit report for {audit_date} to {audit_md_path}")


if __name__ == "__main__":
    main()
