"""Daily 4:00 AM ET Master Pipeline V2.0 Quantitative Simulation & Digest Generator.

Reads verified data from data/cfb.sqlite3 for the target US Eastern slate date
(and any upcoming midweek dates in the 4-day window), runs a 50,000-trial
Drive/Possession-Based Monte Carlo simulation per game, verifies main-line
odds_snapshots (is_primary=1) and HardRock team prop availability, and writes
a structured JSON + Markdown digest to data/reports/<date>/.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cfb_analytics.governance.rules import CandidateWager, GrokRuleEngine
from cfb_analytics.models.ridge import TeamRating, matchup_margin
from cfb_analytics.reasoning.context import load_situational_context_for_game
from cfb_analytics.reasoning.engine import MultiFactorReasoningEngine
from cfb_analytics.reporting.master_reports import (
    generate_ncaa_master_reports_for_date,
    publication_hold_active,
)

FOOTBALL_TZ = ZoneInfo("America/New_York")
REPO_ROOT = Path(__file__).resolve().parents[1]

DB_PATH = REPO_ROOT / "data" / "cfb.sqlite3"


def scoring_weather_adjustment(weather: dict) -> tuple[float, str]:
    """Apply freezing and wind/precipitation adjustments to outdoor games."""
    if not weather:
        return 1.0, "Weather unavailable"
    if weather.get("is_indoor"):
        return 1.0, "Indoor"
    wind = weather.get("wind_kph") or 0.0
    gust = weather.get("wind_gust_kph") or 0.0
    rain = weather.get("precip_mm") or 0.0
    temp = weather.get("temp_c")
    severe = (wind >= 28.0 and gust >= 45.0) or rain >= 2.5
    mild = wind >= 22.0 or rain >= 1.0
    freezing = temp is not None and temp <= 0.0
    # Use the strongest reduction when weather triggers overlap.
    multiplier = 0.90 if severe else 0.95 if freezing else 0.985 if mild else 1.0
    return (
        multiplier,
        f"{temp} C, wind {wind:g}, gust {gust:g} kph, rain {rain:g} mm, scoring x{multiplier:g}",
    )


def load_run_script_evidence(
    conn: sqlite3.Connection,
    away_id: str,
    game_ids: list[str],
    cutoff: str,
) -> dict[str, float]:
    """Measure the road offense from archived scrimmage plays and regulation drives."""
    if not game_ids:
        return {}
    slots = ",".join("?" for _ in game_ids)
    rows = conn.execute(
        f"""SELECT game_id, lower(play_type) AS kind, COUNT(*) AS plays
            FROM plays WHERE offense_team_id=? AND game_id IN ({slots})
              AND down BETWEEN 1 AND 4 AND period BETWEEN 1 AND 4
              AND julianday(ingested_utc) <= julianday(?)
            GROUP BY game_id, lower(play_type)""",
        (away_id, *game_ids, cutoff),
    ).fetchall()
    pass_plays = rush_plays = 0
    counts_by_game: dict[str, int] = {}
    for row in rows:
        kind = row["kind"] or ""
        if kind in {"rush", "rushing touchdown"}:
            rush_plays += row["plays"]
        elif kind.startswith(("pass", "interception")) or kind == "sack":
            pass_plays += row["plays"]
        else:
            continue
        counts_by_game[row["game_id"]] = counts_by_game.get(row["game_id"], 0) + row["plays"]
    if len(counts_by_game) < 3 or min(counts_by_game.values()) < 35:
        return {}
    evidence = {"pass_attempt_share": pass_plays / (pass_plays + rush_plays)}
    drive_rows = conn.execute(
        f"""SELECT game_id, COUNT(*) AS possessions FROM drives
            WHERE offense_team_id=? AND game_id IN ({slots})
              AND start_period BETWEEN 1 AND 4 AND plays > 0
              AND julianday(ingested_utc) <= julianday(?)
            GROUP BY game_id""",
        (away_id, *game_ids, cutoff),
    ).fetchall()
    sampled = [row["possessions"] for row in drive_rows if row["game_id"] in counts_by_game]
    if len(sampled) == len(counts_by_game) and min(sampled) >= 6:
        evidence["possessions_per_game"] = sum(sampled) / len(sampled)
    return evidence


def american_to_implied(odds: float | None) -> float:
    if odds is None or odds == 0:
        return 0.5
    if odds < 0:
        return (-odds) / ((-odds) + 100.0)
    return 100.0 / (odds + 100.0)


def american_to_decimal(odds: float) -> float:
    if odds < 0:
        return 1.0 + (100.0 / (-odds))
    return 1.0 + (odds / 100.0)


def load_asof_cfbd_ratings(
    cur: sqlite3.Cursor, rating_cutoff_utc: str, max_week: int | None = None, season: int = 2026
) -> dict[str, dict]:
    """Load the latest point-in-time CFBD team rating per team without future-week leakage."""
    cfbd_rat_map: dict[str, dict] = {}
    for r in cur.execute(
        """
        SELECT * FROM team_ratings
        WHERE season=? AND (as_of_utc IS NULL OR julianday(as_of_utc) <= julianday(?))
          AND (? IS NULL OR week <= ?)
        ORDER BY week DESC, as_of_utc DESC, ingested_utc DESC
        """,
        (season, rating_cutoff_utc, max_week, max_week),
    ).fetchall():
        d = dict(r)
        tid = d.get("team_id")
        if tid and tid not in cfbd_rat_map:
            cfbd_rat_map[tid] = d
    return cfbd_rat_map


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run NCAA Football Master Pipeline V2.0 50k Simulation"
    )
    parser.add_argument(
        "--date", type=str, default=None, help="Primary US Eastern slate date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--window-days", type=int, default=4, help="Number of days in slate window to model"
    )
    parser.add_argument("--sims", type=int, default=50000, help="Monte Carlo trials per game")
    parser.add_argument("--as-of", help="Optional UTC ISO timestamp for an archived-input replay")
    args = parser.parse_args()

    if args.sims < 1 or args.window_days < 1:
        parser.error("--sims and --window-days must be positive")
    generated_utc = datetime.now(UTC)
    run_utc = generated_utc
    if args.as_of:
        try:
            run_utc = datetime.fromisoformat(args.as_of.replace("Z", "+00:00"))
            if run_utc.tzinfo is None or run_utc > generated_utc:
                raise ValueError
            run_utc = run_utc.astimezone(UTC)
        except ValueError:
            parser.error("--as-of must be a timezone-aware timestamp in the past")
    now_et = run_utc.astimezone(FOOTBALL_TZ)
    grok_engine = GrokRuleEngine()
    reasoning_engine = MultiFactorReasoningEngine()
    base_date_str = args.date or now_et.strftime("%Y-%m-%d")
    base_dt = datetime.strptime(base_date_str, "%Y-%m-%d").date()
    target_dates = [
        (base_dt + timedelta(days=i)).isoformat() for i in range(max(1, args.window_days))
    ]

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    placeholders = ",".join("?" for _ in target_dates)
    games_rows = cur.execute(
        f"""
        SELECT g.*,
               ht.school AS home_name, ht.conference AS home_conf,
               at.school AS away_name, at.conference AS away_conf
        FROM games g
        LEFT JOIN teams ht ON g.home_team_id = ht.team_id
        LEFT JOIN teams at ON g.away_team_id = at.team_id
        WHERE g.football_date IN ({placeholders})
        ORDER BY g.football_date, g.kickoff_utc, g.game_id
        """,
        target_dates,
    ).fetchall()

    season = next((g["season"] for g in games_rows if g["season"]), base_dt.year)
    base_end_et = datetime.combine(base_dt + timedelta(days=1), datetime.min.time(), FOOTBALL_TZ)
    rating_cutoff_utc = min(
        run_utc, base_end_et.astimezone(UTC) - timedelta(microseconds=1)
    ).isoformat()
    max_completed_week = cur.execute(
        (
            "SELECT COALESCE(MAX(week), 0) FROM games WHERE season=? AND "
            "completed=1 AND football_date<?"
        ),
        (season, base_date_str),
    ).fetchone()[0]

    internal_ridge_map = {}
    for r in cur.execute(
        (
            "SELECT * FROM internal_team_ratings WHERE season=? AND "
            "julianday(as_of_utc) <= julianday(?) ORDER BY as_of_utc DESC"
        ),
        (season, rating_cutoff_utc),
    ).fetchall():
        d = dict(r)
        tid = d.get("team_id")
        if tid and tid not in internal_ridge_map:
            internal_ridge_map[tid] = d

    elo_map = {}
    for r in cur.execute(
        (
            "SELECT * FROM internal_elo_ratings WHERE season=? AND "
            "julianday(as_of_utc) <= julianday(?) ORDER BY as_of_utc DESC"
        ),
        (season, rating_cutoff_utc),
    ).fetchall():
        d = dict(r)
        tid = d.get("team_id")
        if tid and tid not in elo_map:
            elo_map[tid] = d

    cfbd_rat_map = load_asof_cfbd_ratings(cur, rating_cutoff_utc, max_completed_week, season)

    polls_map = {}
    for r in cur.execute(
        (
            "SELECT * FROM team_polls WHERE season=? AND poll='AP Top 25' AND week "
            "<= ? ORDER BY week DESC"
        ),
        (season, max_completed_week + 1),
    ).fetchall():
        d = dict(r)
        tid = d.get("team_id")
        if tid and tid not in polls_map:
            polls_map[tid] = d.get("rank")

    completed_games = cur.execute(
        "\n"
        "        SELECT g.game_id, g.football_date, g.week, "
        "g.home_team_id, g.away_team_id,\n"
        "               g.home_points, g.away_points, g.neutral_site,\n"
        "               ht.school AS home_school, at.school AS away_school\n"
        "        FROM games g\n"
        "        LEFT JOIN teams ht ON g.home_team_id = ht.team_id\n"
        "        LEFT JOIN teams at ON g.away_team_id = at.team_id\n"
        "        WHERE g.season=? AND (g.completed=1 OR (g.home_points IS "
        "NOT NULL AND g.away_points IS NOT NULL))\n"
        "          AND g.football_date < ?\n"
        "        ORDER BY g.football_date ASC\n"
        "        ",
        (season, base_date_str),
    ).fetchall()

    boxes_by_game_team = {}
    for r in cur.execute("SELECT * FROM team_game_box").fetchall():
        d = dict(r)
        boxes_by_game_team[(d["game_id"], d["team_id"])] = d

    team_logs: dict[str, list[dict]] = {}
    for cg in completed_games:
        gid = cg["game_id"]
        hid = cg["home_team_id"]
        aid = cg["away_team_id"]
        hpts = cg["home_points"]
        apts = cg["away_points"]
        if hpts is None or apts is None:
            continue
        hbox = boxes_by_game_team.get((gid, hid), {})
        abox = boxes_by_game_team.get((gid, aid), {})
        team_logs.setdefault(hid, []).append(
            {
                "game_id": gid,
                "date": cg["football_date"],
                "opp_id": aid,
                "opp_name": cg["away_school"],
                "is_home": not bool(cg["neutral_site"]),
                "pf": hpts,
                "pa": apts,
                "win": 1 if hpts > apts else 0,
                "rush_yds": hbox.get("rushing_yards"),
                "pass_yds": hbox.get("net_passing_yards"),
                "total_yds": hbox.get("total_yards"),
                "opp_rush_yds": abox.get("rushing_yards"),
                "opp_pass_yds": abox.get("net_passing_yards"),
                "opp_total_yds": abox.get("total_yards"),
            }
        )
        team_logs.setdefault(aid, []).append(
            {
                "game_id": gid,
                "date": cg["football_date"],
                "opp_id": hid,
                "opp_name": cg["home_school"],
                "is_home": False,
                "pf": apts,
                "pa": hpts,
                "win": 1 if apts > hpts else 0,
                "rush_yds": abox.get("rushing_yards"),
                "pass_yds": abox.get("net_passing_yards"),
                "total_yds": abox.get("total_yards"),
                "opp_rush_yds": hbox.get("rushing_yards"),
                "opp_pass_yds": hbox.get("net_passing_yards"),
                "opp_total_yds": hbox.get("total_yards"),
            }
        )

    completed_ids = {game["game_id"] for game in completed_games}
    qb_logs: dict[str, list[dict]] = {}
    for r in cur.execute(
        "SELECT * FROM player_game_passing WHERE season=? ORDER BY week ASC", (season,)
    ).fetchall():
        d = dict(r)
        if d["game_id"] in completed_ids:
            qb_logs.setdefault(d["team_id"], []).append(d)

    player_names = {}
    for r in cur.execute("SELECT * FROM players").fetchall():
        d = dict(r)
        pid = d.get("player_id") or d.get("id")
        name = d.get("name") or f"{d.get('first_name', '')} {d.get('last_name', '')}".strip()
        if pid and name:
            player_names[str(pid)] = name

    def _pre_kickoff_cutoff(kickoff_utc: str | None) -> str:
        if not kickoff_utc:
            return run_utc.isoformat()
        kickoff = datetime.fromisoformat(kickoff_utc.replace("Z", "+00:00"))
        return min(run_utc, kickoff).isoformat()

    def summarize_team(tid: str, current_gid: str, cutoff_utc: str | None = None) -> dict:
        logs = team_logs.get(tid, [])
        wins = sum(x["win"] for x in logs)
        losses = len(logs) - wins
        pf_list = [x["pf"] for x in logs]
        pa_list = [x["pa"] for x in logs]
        rush_list = [x["rush_yds"] for x in logs if x["rush_yds"] is not None]
        pass_list = [x["pass_yds"] for x in logs if x["pass_yds"] is not None]
        orush_list = [x["opp_rush_yds"] for x in logs if x["opp_rush_yds"] is not None]
        opass_list = [x["opp_pass_yds"] for x in logs if x["opp_pass_yds"] is not None]

        honest_logs = [
            x for x in logs if not (x["pf"] - x["pa"] >= 35 and x["opp_id"] not in elo_map)
        ]
        if not honest_logs:
            honest_logs = logs
        h_pf = [x["pf"] for x in honest_logs]
        h_pa = [x["pa"] for x in honest_logs]
        honest_rush = [x["rush_yds"] for x in honest_logs if x["rush_yds"] is not None]
        honest_pass = [x["pass_yds"] for x in honest_logs if x["pass_yds"] is not None]

        last_game = logs[-1] if logs else None

        qbs = {}
        total_team_att = sum((q["attempts"] or 0) for q in qb_logs.get(tid, []))
        for q in qb_logs.get(tid, []):
            pid = str(q["player_id"])
            s = qbs.setdefault(
                pid,
                {
                    "player_id": pid,
                    "name": player_names.get(pid, pid),
                    "games": 0,
                    "comp": 0,
                    "att": 0,
                    "yds": 0,
                    "td": 0,
                    "int": 0,
                    "qbr_list": [],
                    "last_week": 0,
                },
            )
            s["games"] += 1
            s["comp"] += q["completions"] or 0
            s["att"] += q["attempts"] or 0
            s["yds"] += q["yards"] or 0
            s["td"] += q["touchdowns"] or 0
            s["int"] += q["interceptions"] or 0
            if q["qbr"] is not None:
                s["qbr_list"].append(q["qbr"])
            if q["week"] and q["week"] >= s["last_week"]:
                s["last_week"] = q["week"]
                s["last_game_stat"] = (
                    f"W{q['week']}: {q['completions']}/{q['attempts']}, "
                    f"{q['yards']} yds, {q['touchdowns']} TD, "
                    f"{q['interceptions']} INT, QBR={q['qbr']}"
                )
        for s in qbs.values():
            s["avg_qbr"] = (
                round(sum(s["qbr_list"]) / len(s["qbr_list"]), 1) if s["qbr_list"] else None
            )
            s["ypa"] = round(s["yds"] / s["att"], 2) if s["att"] > 0 else 0.0
            s["att_share"] = round(s["att"] / max(1, total_team_att), 3)
            del s["qbr_list"]
        qb_sorted = sorted(qbs.values(), key=lambda x: (x["last_week"], x["att"]), reverse=True)

        avail_map = {}
        for r in cur.execute(
            (
                "SELECT * FROM availability WHERE team_id=? AND game_id=? AND (? "
                "IS NULL OR julianday(as_of_utc) <= julianday(?)) ORDER BY "
                "as_of_utc DESC"
            ),
            (tid, current_gid, cutoff_utc, cutoff_utc),
        ).fetchall():
            d = dict(r)
            pid = d["player_id"]
            if pid not in avail_map:
                d["player_name"] = player_names.get(str(pid), str(pid)[:10])
                avail_map[pid] = d

        return {
            "team_id": tid,
            "record": f"{wins}-{losses}",
            "games_played": len(logs),
            "ppg": round(float(np.mean(pf_list)), 1) if pf_list else 24.0,
            "opp_ppg": round(float(np.mean(pa_list)), 1) if pa_list else 24.0,
            "honest_ppg": round(float(np.mean(h_pf)), 1) if h_pf else 24.0,
            "honest_opp_ppg": round(float(np.mean(h_pa)), 1) if h_pa else 24.0,
            "last3_ppg": round(float(np.mean(pf_list[-3:])), 1) if len(pf_list) >= 3 else None,
            "last3_opp_ppg": round(float(np.mean(pa_list[-3:])), 1) if len(pa_list) >= 3 else None,
            "rush_ypg": round(float(np.mean(rush_list)), 1) if rush_list else None,
            "honest_rush_max": max(honest_rush) if honest_rush else None,
            "honest_rush_avg": round(float(np.mean(honest_rush)), 1) if honest_rush else None,
            "pass_ypg": round(float(np.mean(pass_list)), 1) if pass_list else None,
            "honest_pass_avg": round(float(np.mean(honest_pass)), 1) if honest_pass else None,
            "def_rush_ypg": round(float(np.mean(orush_list)), 1) if orush_list else None,
            "def_pass_ypg": round(float(np.mean(opass_list)), 1) if opass_list else None,
            "last_game": last_game,
            "game_log_summary": [
                (
                    f"{x['date']}: {'vs' if x['is_home'] else '@'} {x['opp_name']} "
                    f"({x['pf']}-{x['pa']}, Rush "
                    f"{x['rush_yds']}/{x['opp_rush_yds']}, Pass "
                    f"{x['pass_yds']}/{x['opp_pass_yds']})"
                )
                for x in logs
            ],
            "qbs": qb_sorted[:3],
            "availability": list(avail_map.values()),
            "rating": cfbd_rat_map.get(tid, {}),
            "ridge": internal_ridge_map.get(tid, {}),
            "elo": elo_map.get(tid, {}),
            "ap_rank": polls_map.get(tid),
        }

    results = []
    rng = np.random.default_rng(int(base_dt.strftime("%Y%m%d")))

    # Preload Model 3 team-prop inputs per target date so R-63 divergence can be serialized
    m3_inputs_by_date: dict[str, dict] = {}
    try:
        from cfb_analytics.models.team_props import project_team_production
        from cfb_analytics.scoring import load_team_props_inputs_for_slate

        for t_date in target_dates:
            try:
                m3_inputs_by_date[t_date] = load_team_props_inputs_for_slate(
                    conn, t_date, season=season, as_of_utc=run_utc.isoformat()
                )
            except Exception:
                m3_inputs_by_date[t_date] = {}
    except Exception:
        project_team_production = None  # type: ignore[assignment]

    for g in games_rows:
        gid = g["game_id"]
        hid = g["home_team_id"]
        aid = g["away_team_id"]
        kick_cutoff = _pre_kickoff_cutoff(g["kickoff_utc"])
        h_prof = summarize_team(hid, gid, kick_cutoff)
        a_prof = summarize_team(aid, gid, kick_cutoff)

        wx = {}
        wrow = cur.execute(
            (
                "SELECT * FROM weather WHERE game_id=? AND (? IS NULL OR "
                "julianday(as_of_utc) <= julianday(?)) ORDER BY as_of_utc DESC "
                "LIMIT 1"
            ),
            (gid, kick_cutoff, kick_cutoff),
        ).fetchone()
        if wrow:
            wx = dict(wrow)

        # Pull primary main-line quotes directly from odds_snapshots (is_primary=1) +
        # market_consensus (R-67 pre-kickoff gate)
        mc_all = [
            dict(r)
            for r in cur.execute(
                (
                    "SELECT * FROM market_consensus WHERE game_id=? AND (? IS NULL "
                    "OR julianday(as_of_utc) <= julianday(?)) ORDER BY as_of_utc "
                    "DESC, n_books DESC"
                ),
                (gid, kick_cutoff, kick_cutoff),
            ).fetchall()
        ]
        latest_mc_map = {}
        for r in mc_all:
            key = (r["market"], r["line"], r["side"])
            if key not in latest_mc_map:
                latest_mc_map[key] = r
        mc_rows = list(latest_mc_map.values())

        ml_home_cands = [r for r in mc_rows if r["market"] == "ML" and r["side"] == "HOME"]
        ml_away_cands = [r for r in mc_rows if r["market"] == "ML" and r["side"] == "AWAY"]
        ml_home = (
            sorted(ml_home_cands, key=lambda x: (x["as_of_utc"], x["n_books"]), reverse=True)[0]
            if ml_home_cands
            else None
        )
        ml_away = (
            sorted(ml_away_cands, key=lambda x: (x["as_of_utc"], x["n_books"]), reverse=True)[0]
            if ml_away_cands
            else None
        )

        home_favored = None
        if ml_home and ml_away:
            home_favored = (ml_home["prob_shin"] or 0.5) >= (ml_away["prob_shin"] or 0.5)

        # Primary spread from odds_snapshots where is_primary=1 to prevent opposite-sign
        # conflation (R-67 pre-kickoff gate)
        prim_spread_rows = cur.execute(
            "\n"
            "            SELECT book, line, side, price_american, captured_utc\n"
            "            FROM odds_snapshots\n"
            "            WHERE game_id=? AND market='SPREAD' AND "
            "is_primary=1 AND price_american BETWEEN -145 AND 125\n"
            "              AND ABS(price_american) >= 100\n"
            "              AND (? IS NULL OR julianday(captured_utc) <= "
            "julianday(?))\n"
            "            ORDER BY captured_utc DESC\n"
            "            ",
            (gid, kick_cutoff, kick_cutoff),
        ).fetchall()
        seen_sp_bk = set()
        sp_by_side_line: dict[tuple[str, float], list[tuple[str, int, str]]] = {}
        for r in prim_spread_rows:
            k = (r["side"], r["book"])
            if k not in seen_sp_bk:
                seen_sp_bk.add(k)
                sp_by_side_line.setdefault((r["side"], float(r["line"])), []).append(
                    (r["book"], int(r["price_american"]), r["captured_utc"])
                )

        signed_home_spread = None
        spread_home = None
        spread_away = None
        home_sp_lines = [
            (ln, bks)
            for (side, ln), bks in sp_by_side_line.items()
            if side == "HOME"
            and ("AWAY", -ln) in sp_by_side_line
            and (home_favored is None or ln == 0 or (ln < 0) == home_favored)
        ]
        if home_sp_lines:
            home_sp_lines.sort(
                key=lambda x: min(len(x[1]), len(sp_by_side_line[("AWAY", -x[0])])),
                reverse=True,
            )
            signed_home_spread = home_sp_lines[0][0]
            h_bks = home_sp_lines[0][1]
            a_bks = sp_by_side_line.get(("AWAY", -signed_home_spread), [])
            if h_bks and a_bks:
                h_best_bk, h_best_px, h_ts = sorted(h_bks, key=lambda x: x[1], reverse=True)[0]
                a_best_bk, a_best_px, a_ts = sorted(a_bks, key=lambda x: x[1], reverse=True)[0]
                h_med = sorted(x[1] for x in h_bks)[len(h_bks) // 2]
                a_med = sorted(x[1] for x in a_bks)[len(a_bks) // 2]
                spread_home = {
                    "best_book": h_best_bk,
                    "best_price": h_best_px,
                    "consensus_price": h_med,
                    "n_books": len(h_bks),
                    "prob_shin": 0.50,
                    "as_of_utc": h_ts,
                }
                spread_away = {
                    "best_book": a_best_bk,
                    "best_price": a_best_px,
                    "consensus_price": a_med,
                    "n_books": len(a_bks),
                    "prob_shin": 0.50,
                    "as_of_utc": a_ts,
                }

        # Primary total
        total_rows = [r for r in mc_rows if r["market"] == "TOTAL"]
        primary_total_line = None
        total_over = None
        total_under = None
        if total_rows:
            by_tline: dict[float, dict[str, dict]] = {}
            for r in total_rows:
                by_tline.setdefault(r["line"], {})[r["side"]] = r
            best_tline = None
            best_tkey = (-1, -1, -999.0)
            for ln, sides in by_tline.items():
                if "OVER" in sides and "UNDER" in sides:
                    is_prim = (
                        1
                        if (
                            "source_primary" in (sides["OVER"]["flags"] or "")
                            and "source_primary" in (sides["UNDER"]["flags"] or "")
                        )
                        else 0
                    )
                    if not is_prim:
                        continue
                    nb = min(sides["OVER"]["n_books"] or 0, sides["UNDER"]["n_books"] or 0)
                    dist = -abs((sides["OVER"]["prob_shin"] or 0.5) - 0.5)
                    if (is_prim, nb, dist) > best_tkey:
                        best_tkey = (is_prim, nb, dist)
                        best_tline = ln
            if best_tline is not None:
                primary_total_line = best_tline
                total_over = by_tline[best_tline]["OVER"]
                total_under = by_tline[best_tline]["UNDER"]

        tp_all = [
            dict(r)
            for r in cur.execute(
                (
                    "SELECT * FROM team_prop_consensus WHERE game_id=? AND (? IS "
                    "NULL OR julianday(as_of_utc) <= julianday(?)) ORDER BY "
                    "as_of_utc DESC, n_books DESC"
                ),
                (gid, kick_cutoff, kick_cutoff),
            ).fetchall()
        ]
        tp_map = {}
        for r in tp_all:
            k = (r["team_id"], r["market"], r["line"], r["side"])
            if k not in tp_map:
                tp_map[k] = r
        _tp_cons = list(tp_map.values())

        raw_hr = cur.execute(
            """
            SELECT book, team_id, market, line, side, price_american, captured_utc
            FROM team_prop_odds_snapshots
            WHERE game_id=? AND UPPER(book) LIKE '%HARDROCK%' AND is_primary=1
              AND (? IS NULL OR julianday(captured_utc) <= julianday(?))
            ORDER BY captured_utc DESC
            """,
            (gid, kick_cutoff, kick_cutoff),
        ).fetchall()
        hr_seen = set()
        hr_markets = []
        for r in raw_hr:
            d = dict(r)
            k = (d.get("team_id"), d.get("market"), d.get("side"))
            if k not in hr_seen:
                hr_seen.add(k)
                hr_markets.append(d)

        h_ridge = h_prof["ridge"]
        a_ridge = a_prof["ridge"]
        h_elo = h_prof["elo"].get("rating") or 1500.0
        a_elo = a_prof["elo"].get("rating") or 1500.0
        h_cfbd_elo = h_prof["rating"].get("rating") or h_elo
        a_cfbd_elo = a_prof["rating"].get("rating") or a_elo
        hfa = 0.0 if g["neutral_site"] else (h_ridge.get("home_field_advantage") or 2.65)

        elo_margin_home = ((0.5 * (h_elo - a_elo) + 0.5 * (h_cfbd_elo - a_cfbd_elo)) / 25.0) + hfa
        h_off_blend = 0.75 * h_prof["honest_ppg"] + 0.25 * (
            h_prof["last3_ppg"] or h_prof["honest_ppg"]
        )
        h_def_blend = 0.75 * h_prof["honest_opp_ppg"] + 0.25 * (
            h_prof["last3_opp_ppg"] or h_prof["honest_opp_ppg"]
        )
        a_off_blend = 0.75 * a_prof["honest_ppg"] + 0.25 * (
            a_prof["last3_ppg"] or a_prof["honest_ppg"]
        )
        a_def_blend = 0.75 * a_prof["honest_opp_ppg"] + 0.25 * (
            a_prof["last3_opp_ppg"] or a_prof["honest_opp_ppg"]
        )

        raw_h_pts = 0.5 * (h_off_blend + a_def_blend) + 1.25
        raw_a_pts = 0.5 * (a_off_blend + h_def_blend) - 1.25
        box_margin_home = raw_h_pts - raw_a_pts
        box_total = raw_h_pts + raw_a_pts

        ridge_margin_home = matchup_margin(
            TeamRating(h_ridge.get("offense") or 0.0, h_ridge.get("defense") or 0.0, 0),
            TeamRating(a_ridge.get("offense") or 0.0, a_ridge.get("defense") or 0.0, 0),
            hfa,
        )

        structural_margin_home = (
            0.40 * elo_margin_home + 0.35 * box_margin_home + 0.25 * ridge_margin_home
        )
        mkt_margin_home = (
            -signed_home_spread if signed_home_spread is not None else structural_margin_home
        )

        raw_spread_diff = abs(structural_margin_home - mkt_margin_home)
        r33_flag = bool(raw_spread_diff > 10.0)
        model_margin_home = 0.55 * structural_margin_home + 0.45 * mkt_margin_home

        wx_mult, wx_note = scoring_weather_adjustment(wx)

        mkt_total = primary_total_line if primary_total_line is not None else box_total
        structural_total = box_total * wx_mult
        model_total = 0.55 * structural_total + 0.45 * (mkt_total * wx_mult)

        exp_home_pts = max(7.0, 0.5 * (model_total + model_margin_home))
        exp_away_pts = max(7.0, 0.5 * (model_total - model_margin_home))

        N_SIMS = args.sims
        n_poss = 12
        h_ppd = exp_home_pts / n_poss
        a_ppd = exp_away_pts / n_poss

        def get_drive_probs(ppd: float) -> tuple[float, float, float]:
            p_fg = min(0.22, max(0.08, 0.11 + 0.015 * (ppd - 2.0)))
            p_td = max(0.04, min(0.58, (ppd - 3.0 * p_fg) / 6.96))
            p_zero = max(0.10, 1.0 - p_td - p_fg)
            return p_td, p_fg, p_zero

        h_ptd, h_pfg, _ = get_drive_probs(h_ppd)
        a_ptd, a_pfg, _ = get_drive_probs(a_ppd)

        h_game_shock = rng.normal(1.0, 0.16, size=N_SIMS)
        a_game_shock = rng.normal(1.0, 0.16, size=N_SIMS)
        pace_shock = rng.normal(1.0, 0.07, size=N_SIMS)

        h_scores = np.zeros(N_SIMS, dtype=np.int32)
        a_scores = np.zeros(N_SIMS, dtype=np.int32)

        for d_idx in range(n_poss):
            h_lead = h_scores - a_scores
            h_bleed = np.where((d_idx >= 9) & (h_lead >= 14), 0.85, 1.0)
            a_bleed = np.where((d_idx >= 9) & (h_lead <= -14), 0.85, 1.0)

            h_eff_td = np.clip(h_ptd * h_game_shock * pace_shock * h_bleed, 0.02, 0.65)
            h_eff_fg = np.clip(h_pfg * pace_shock, 0.04, 0.25)
            u_h = rng.random(N_SIMS)
            is_h_td = u_h < h_eff_td
            is_h_fg = (~is_h_td) & (u_h < (h_eff_td + h_eff_fg))
            u_h_xp = rng.random(N_SIMS)
            h_td_pts = np.where(u_h_xp < 0.92, 7, np.where(u_h_xp < 0.96, 6, 8))
            h_scores += np.where(is_h_td, h_td_pts, np.where(is_h_fg, 3, 0))

            a_eff_td = np.clip(a_ptd * a_game_shock * pace_shock * a_bleed, 0.02, 0.65)
            a_eff_fg = np.clip(a_pfg * pace_shock, 0.04, 0.25)
            u_a = rng.random(N_SIMS)
            is_a_td = u_a < a_eff_td
            is_a_fg = (~is_a_td) & (u_a < (a_eff_td + a_eff_fg))
            u_a_xp = rng.random(N_SIMS)
            a_td_pts = np.where(u_a_xp < 0.92, 7, np.where(u_a_xp < 0.96, 6, 8))
            a_scores += np.where(is_a_td, a_td_pts, np.where(is_a_fg, 3, 0))

        tied = h_scores == a_scores
        ot_count = int(np.sum(tied))
        ot_round = 1
        while np.any(tied) and ot_round <= 8:
            idx = np.where(tied)[0]
            m = len(idx)
            if ot_round == 1:
                # NCAA OT1: Touchdown attempts with PAT (kick 92%, missed kick 6%, 2pt 2%) or FG
                # or 0
                uh = rng.random(m)
                ua = rng.random(m)
                uh_xp = rng.random(m)
                ua_xp = rng.random(m)
                h_td_pts = np.where(uh_xp < 0.92, 7, np.where(uh_xp < 0.98, 6, 8))
                a_td_pts = np.where(ua_xp < 0.92, 7, np.where(ua_xp < 0.98, 6, 8))
                h_add = np.where(uh < 0.52, h_td_pts, np.where(uh < 0.74, 3, 0))
                a_add = np.where(ua < 0.50, a_td_pts, np.where(ua < 0.72, 3, 0))
            elif ot_round == 2:
                # NCAA OT2: Mandatory 2-point attempt on TDs (46% success -> 8 pts, 54% fail ->
                # 6 pts) or FG or 0
                uh = rng.random(m)
                ua = rng.random(m)
                uh_2pt = rng.random(m)
                ua_2pt = rng.random(m)
                h_td_pts = np.where(uh_2pt < 0.46, 8, 6)
                a_td_pts = np.where(ua_2pt < 0.45, 8, 6)
                h_add = np.where(uh < 0.52, h_td_pts, np.where(uh < 0.74, 3, 0))
                a_add = np.where(ua < 0.50, a_td_pts, np.where(ua < 0.72, 3, 0))
            else:
                # NCAA OT3+: Alternating 2-point conversions
                h_add = np.where(rng.random(m) < 0.46, 2, 0)
                a_add = np.where(rng.random(m) < 0.45, 2, 0)
            h_scores[idx] += h_add
            a_scores[idx] += a_add
            tied = h_scores == a_scores
            ot_round += 1
        if np.any(tied):
            idx = np.where(tied)[0]
            h_scores[idx] += 2

        margins = h_scores - a_scores
        totals = h_scores + a_scores
        win_prob_home = float(np.mean(margins > 0))
        win_prob_away = 1.0 - win_prob_home

        abs_margins = np.abs(margins)
        key_3_freq = float(np.mean(abs_margins == 3))
        key_7_freq = float(np.mean(abs_margins == 7))
        key_10_freq = float(np.mean(abs_margins == 10))
        key_14_freq = float(np.mean(abs_margins == 14))
        ot_freq = float(ot_count) / float(N_SIMS)

        h_p25, h_med, h_p75 = np.percentile(h_scores, [25, 50, 75])
        a_p25, a_med, a_p75 = np.percentile(a_scores, [25, 50, 75])
        m_p25, m_med, m_p75 = np.percentile(margins, [25, 50, 75])
        t_p25, t_med, t_p75 = np.percentile(totals, [25, 50, 75])

        market_evals = []
        if (
            ml_home
            and ml_away
            and all(row["best_price"] not in (None, 0, -100000) for row in (ml_home, ml_away))
        ):
            for side, mrow, mprob in [
                ("HOME", ml_home, win_prob_home),
                ("AWAY", ml_away, win_prob_away),
            ]:
                best_price = mrow["best_price"]
                be_prob = american_to_implied(best_price)
                dec = american_to_decimal(best_price)
                ev_roi = (mprob * dec) - 1.0
                market_evals.append(
                    {
                        "market": "ML",
                        "side": side,
                        "team": g["home_name"] if side == "HOME" else g["away_name"],
                        "line": 0.0,
                        "best_book": mrow["best_book"],
                        "snapshot_utc": mrow["as_of_utc"],
                        "consensus_fair_prob": mrow["prob_shin"],
                        "push_prob": round(0.0, 6),
                        "best_price": best_price,
                        "consensus_price": mrow["consensus_price"],
                        "n_books": mrow["n_books"],
                        "be_prob": round(be_prob, 4),
                        "model_prob": round(mprob, 4),
                        "edge_prob": round(mprob - be_prob, 4),
                        "ev_roi": round(ev_roi, 4),
                        "quarter_kelly": 0.0,
                        "actionable": False,
                        "stake_units": 0.0,
                    }
                )

        if signed_home_spread is not None and spread_home and spread_away:
            non_push = np.sum(margins + signed_home_spread != 0)
            h_cov = float(np.sum(margins + signed_home_spread > 0)) / max(1, int(non_push))
            a_cov = 1.0 - h_cov
            for side, srow, sline, raw_mprob in [
                ("HOME", spread_home, signed_home_spread, h_cov),
                ("AWAY", spread_away, -signed_home_spread, a_cov),
            ]:
                mprob = raw_mprob
                r41_applied = False
                # R-41: Overtime Spread Margin Compression (-2.5 pp / -0.025 haircut on -3.5 to
                # -5.5 favorites)
                # when OT frequency is elevated (ot_freq >= 0.03) or team carries turnover
                # vulnerability
                if -5.5 <= sline <= -3.5:
                    top_qb = (
                        (h_prof["qbs"][0] if side == "HOME" else a_prof["qbs"][0])
                        if (h_prof["qbs"] if side == "HOME" else a_prof["qbs"])
                        else {}
                    )
                    turnover_risk = (top_qb.get("int", 0) >= 3) or (ot_freq >= 0.03)
                    if turnover_risk:
                        mprob = max(0.01, round(raw_mprob - 0.025, 4))
                        r41_applied = True

                best_price = srow["best_price"]
                be_prob = american_to_implied(best_price)
                dec = american_to_decimal(best_price)
                ev_roi = (mprob * dec) - 1.0
                market_evals.append(
                    {
                        "market": "SPREAD",
                        "side": side,
                        "team": g["home_name"] if side == "HOME" else g["away_name"],
                        "line": sline,
                        "best_book": srow["best_book"],
                        "snapshot_utc": srow["as_of_utc"],
                        "consensus_fair_prob": None,
                        "push_prob": round(float(1 - non_push / N_SIMS), 6),
                        "best_price": best_price,
                        "consensus_price": srow["consensus_price"],
                        "n_books": srow["n_books"],
                        "be_prob": round(be_prob, 4),
                        "model_prob": round(mprob, 4),
                        "edge_prob": round(mprob - be_prob, 4),
                        "ev_roi": round(ev_roi, 4),
                        "quarter_kelly": 0.0,
                        "actionable": False,
                        "stake_units": 0.0,
                        "r41_ot_haircut": r41_applied,
                    }
                )

        if (
            primary_total_line is not None
            and total_over
            and total_under
            and all(
                row["best_price"] not in (None, 0, -100000) for row in (total_over, total_under)
            )
        ):
            non_push = np.sum(totals != primary_total_line)
            p_over = float(np.sum(totals > primary_total_line)) / max(1, int(non_push))
            p_under = 1.0 - p_over
            for side, trow, mprob in [
                ("OVER", total_over, p_over),
                ("UNDER", total_under, p_under),
            ]:
                best_price = trow["best_price"]
                be_prob = american_to_implied(best_price)
                dec = american_to_decimal(best_price)
                ev_roi = (mprob * dec) - 1.0
                market_evals.append(
                    {
                        "market": "TOTAL",
                        "side": side,
                        "team": f"{g['away_name']} @ {g['home_name']}",
                        "line": primary_total_line,
                        "best_book": trow["best_book"],
                        "snapshot_utc": trow["as_of_utc"],
                        "consensus_fair_prob": trow["prob_shin"],
                        "push_prob": round(float(1 - non_push / N_SIMS), 6),
                        "best_price": best_price,
                        "consensus_price": trow["consensus_price"],
                        "n_books": trow["n_books"],
                        "be_prob": round(be_prob, 4),
                        "model_prob": round(mprob, 4),
                        "edge_prob": round(mprob - be_prob, 4),
                        "ev_roi": round(ev_roi, 4),
                        "quarter_kelly": 0.0,
                        "actionable": False,
                        "stake_units": 0.0,
                    }
                )

        context = load_situational_context_for_game(
            conn,
            gid,
            g["football_date"],
            cutoff=kick_cutoff,
            market_lines=(
                signed_home_spread,
                primary_total_line,
                ml_home["consensus_price"] if ml_home else None,
                ml_away["consensus_price"] if ml_away else None,
            ),
        )
        if signed_home_spread is not None and signed_home_spread >= 10.0:
            a_prof.update(
                load_run_script_evidence(
                    conn,
                    aid,
                    [game["game_id"] for game in team_logs.get(aid, ())],
                    kick_cutoff,
                )
            )
        kickoff_weekday = datetime.fromisoformat(g["football_date"]).weekday()
        midweek_home_dog = (
            kickoff_weekday in (1, 2, 3)
            and not g["neutral_site"]
            and g["home_conf"]
            and g["home_conf"] == g["away_conf"]
            and signed_home_spread is not None
            and signed_home_spread >= 10.0
        )
        r39_signal = (
            midweek_home_dog
            and context.rest_days_home >= 7.0
            and context.rest_days_home >= context.rest_days_away
            and a_prof.get("pass_attempt_share", 1.0) < 0.45
            and a_prof.get("possessions_per_game", float("inf")) <= 11.5
        )

        def confirmed_qb_injury(profile: dict) -> bool:
            if not profile["qbs"]:
                return False
            starter_id = profile["qbs"][0]["player_id"]
            return any(
                row["player_id"] == starter_id
                and (row["designation"] or "").strip().lower()
                in {"out", "out for season", "doubtful"}
                for row in profile["availability"]
            )

        context = replace(
            context,
            qb_home_injury_verified=confirmed_qb_injury(h_prof),
            qb_away_injury_verified=confirmed_qb_injury(a_prof),
        )
        for ev in market_evals:
            ev["ev_roi"] = round(ev["ev_roi"] * (1.0 - ev["push_prob"]), 4)
            kind, side, line = ev["market"], ev["side"], ev["line"]
            if kind == "SPREAD":
                fair = next(
                    (
                        row["prob_shin"]
                        for row in mc_rows
                        if row["market"] == kind and row["side"] == side and row["line"] == line
                    ),
                    None,
                )
                ev["consensus_fair_prob"] = fair
            raw = cur.execute(
                """SELECT captured_utc, source FROM odds_snapshots
                   WHERE game_id=? AND market=? AND side=? AND book=? AND price_american=?
                     AND (?='ML' OR (is_primary=1 AND line=?))
                     AND julianday(captured_utc) <= julianday(?)
                   ORDER BY julianday(captured_utc) DESC LIMIT 1""",
                (
                    gid,
                    kind,
                    side,
                    ev["best_book"],
                    ev["best_price"],
                    kind,
                    line,
                    min(kick_cutoff, _pre_kickoff_cutoff(ev["snapshot_utc"])),
                ),
            ).fetchone()
            ev["quote_captured_utc"] = raw["captured_utc"] if raw else None
            ev["quote_source"] = raw["source"] if raw else None
            card = reasoning_engine.evaluate_candidate(
                context,
                market=kind,
                side=side,
                line=line,
                model_prob=ev["model_prob"],
                consensus_fair_prob=ev["consensus_fair_prob"],
                edge_pct=ev["edge_prob"],
                ev=ev["ev_roi"],
                price_american=ev["best_price"],
            )
            candidate = CandidateWager(
                candidate_id=f"{gid}:{kind}:{side}",
                game_id=gid,
                market_type=kind,
                market=kind,
                side=side,
                line=line,
                odds_american=ev["best_price"],
                confidence=card.confidence,
                edge_pct=ev["edge_prob"],
                fair_prob=ev["consensus_fair_prob"]
                if ev["consensus_fair_prob"] is not None
                else 0.5,
                target_team=ev["team"],
            )
            ev["grok_rules"] = [
                {
                    "rule": verdict.rule_id,
                    "action": verdict.action.value,
                    "reason": verdict.counter_thesis or verdict.notes,
                    "market_override": verdict.target_market_override,
                }
                for verdict in grok_engine.evaluate_rules(candidate, context, card)
            ]
            ev["negative_favorite_veto"] = card.is_favorite_vetoed
            ev["counter_thesis"] = card.counter_thesis

        raw_model3_total = None
        if project_team_production is not None:
            t_inputs = m3_inputs_by_date.get(str(g["football_date"]), {})
            h_in = t_inputs.get(hid)
            a_in = t_inputs.get(aid)
            if h_in is not None and a_in is not None:
                try:
                    raw_model3_total = round(
                        float(
                            project_team_production("TEAM_PROP", h_in).projected_team_total_points
                        )
                        + float(
                            project_team_production("TEAM_PROP", a_in).projected_team_total_points
                        ),
                        2,
                    )
                except Exception:
                    raw_model3_total = None

        results.append(
            {
                "game_id": gid,
                "football_date": g["football_date"],
                "kickoff_utc": g["kickoff_utc"],
                "home_name": g["home_name"],
                "away_name": g["away_name"],
                "home_profile": h_prof,
                "away_profile": a_prof,
                "weather_note": wx_note,
                "weather_as_of_utc": wx.get("as_of_utc"),
                "r39_midweek_home_dog": bool(r39_signal),
                "market": {
                    "signed_home_spread": signed_home_spread,
                    "primary_total_line": primary_total_line,
                },
                "model": {
                    "exp_home_pts": round(float(np.mean(h_scores)), 1),
                    "exp_away_pts": round(float(np.mean(a_scores)), 1),
                    "home_median": round(float(h_med), 1),
                    "away_median": round(float(a_med), 1),
                    "home_sd": round(float(np.std(h_scores)), 2),
                    "away_sd": round(float(np.std(a_scores)), 2),
                    "home_iqr": round(float(h_p75 - h_p25), 1),
                    "away_iqr": round(float(a_p75 - a_p25), 1),
                    "proj_spread_home": round(-float(np.mean(margins)), 1),
                    "margin_median": round(float(m_med), 1),
                    "margin_sd": round(float(np.std(margins)), 2),
                    "margin_iqr": round(float(m_p75 - m_p25), 1),
                    "proj_total": round(float(np.mean(totals)), 1),
                    "total_median": round(float(t_med), 1),
                    "total_sd": round(float(np.std(totals)), 2),
                    "total_iqr": round(float(t_p75 - t_p25), 1),
                    "model_3_total": raw_model3_total,
                    "win_prob_home": round(win_prob_home, 4),
                    "win_prob_away": round(win_prob_away, 4),
                    "key_3_pct": round(key_3_freq * 100, 2),
                    "key_7_pct": round(key_7_freq * 100, 2),
                    "key_10_pct": round(key_10_freq * 100, 2),
                    "key_14_pct": round(key_14_freq * 100, 2),
                    "ot_pct": round(ot_freq * 100, 2),
                    "ridge_margin_home": round(ridge_margin_home, 2),
                    "structural_margin_home": round(structural_margin_home, 2),
                    "r33_parity_flag": r33_flag,
                    "raw_spread_diff": round(raw_spread_diff, 2),
                },
                "market_evals": market_evals,
                "hardrock_primary_props": hr_markets,
            }
        )

    from cfb_analytics.reporting.master_decisions import VERSION, decide, evidence

    validation = evidence(REPO_ROOT, conn, datetime.now(UTC))
    out_dir = REPO_ROOT / "data" / "reports" / base_date_str
    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / f"{base_date_str}-master-v2-sim.json"
    sim_payload = {
        "stamp": "UNPROMOTED - shadow output, not decision-grade",
        "generated_utc": datetime.now(UTC).isoformat(),
        "inputs_as_of_utc": run_utc.isoformat(),
        "publication_held": publication_hold_active(REPO_ROOT),
        "base_date": base_date_str,
        "trials_per_game": args.sims,
        "model_version": VERSION,
        "live_run": not args.as_of
        and base_date_str == now_et.date().isoformat()
        and args.sims >= 50000,
        "master_validation": validation,
        "target_dates": target_dates,
        "games": results,
    }
    decide(sim_payload, datetime.now(UTC))
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(
            sim_payload,
            f,
            indent=2,
            default=str,
        )
    print(f"Wrote {len(results)} simulated games to {out_json}")

    generate_ncaa_master_reports_for_date(
        base_date_str,
        sim_payload=sim_payload,
        repo_root=REPO_ROOT,
        run_type="scheduled",
    )


if __name__ == "__main__":
    main()
