"""Standardized NCAAF Master Daily Slate Report & Individual Matchup Master Reports.

Enforces the cross-sport deliverable standard for NCAAF (cfb-analytics & outlier):
- Master Daily Slate Report: reports/<YYYY-MM-DD>_master_daily_report.md
  (and data/reports/<YYYY-MM-DD>/<YYYY-MM-DD>_master_daily_report.md)
- Individual Matchup Master Reports: reports/<YYYY-MM-DD>_<AWAY>_at_<HOME>_master.md
  (and data/reports/<YYYY-MM-DD>/<YYYY-MM-DD>_<AWAY>_at_<HOME>_master.md)
- Desktop Export: C:\\Users\\dasil\\Desktop\\Today\\Fresh_Data\\NCAA\\04_Reports\\
- Google Drive Export: G:\\My Drive\\today\\Fresh_Data\\NCAA\\04_Reports\\
- Audit Ledger Registration: analysis_audit_log.jsonl (for nightly postgame audit)
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

CFB_ROOT = Path(__file__).resolve().parents[2]
OUTLIER_ROOT = Path(r"C:\Users\dasil\Dev\GitHub\outlier")
OUTLIER_SCRIPTS = OUTLIER_ROOT / "scripts"
if OUTLIER_SCRIPTS.exists() and str(OUTLIER_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(OUTLIER_SCRIPTS))

try:
    import analysis_audit_logger as audit_logger
except ImportError:  # pragma: no cover
    audit_logger = None  # type: ignore[assignment]


FALLBACK_ABBR_MAP = {
    "WESTERN MICHIGAN": "WMU",
    "AKRON": "AKR",
    "KENT STATE": "KENT",
    "BOWLING GREEN": "BGSU",
    "OHIO": "OHIO",
    "MIAMI (OH)": "MOH",
    "MIAMI OH": "MOH",
    "BUFFALO": "BUF",
    "BALL STATE": "BALL",
    "SACRAMENTO STATE": "SAC",
    "CENTRAL MICHIGAN": "CMU",
    "MASSACHUSETTS": "UMASS",
    "UMASS": "UMASS",
    "TOLEDO": "TOL",
    "MEMPHIS": "MEM",
    "SOUTH FLORIDA": "USF",
    "LOUISIANA": "ULL",
    "UL MONROE": "ULM",
    "FLORIDA STATE": "FSU",
    "PITTSBURGH": "PITT",
    "ILLINOIS": "ILL",
    "UCLA": "UCLA",
    "HOUSTON": "HOU",
    "COLORADO": "COLO",
    "NORTHERN ILLINOIS": "NIU",
    "EASTERN MICHIGAN": "EMU",
}


def load_team_abbr_map(db_path: Path | None = None) -> dict[str, str]:
    """Map team_id and school name to clean uppercase abbreviation for filenames."""
    target_db = db_path or (CFB_ROOT / "data" / "cfb.sqlite3")
    mapping: dict[str, str] = dict(FALLBACK_ABBR_MAP)
    if not target_db.exists():
        return mapping
    try:
        conn = sqlite3.connect(target_db)
        for tid, school, alias in conn.execute("SELECT team_id, school, alias FROM teams"):
            if alias:
                clean = re.sub(r"[^A-Z0-9]", "", str(alias).upper())
                if clean:
                    if tid:
                        mapping[str(tid)] = clean
                    if school:
                        mapping[str(school).strip().upper()] = clean
        conn.close()
    except Exception:
        pass
    return mapping


def resolve_team_abbr(
    team_id: str | None, team_name: str | None, abbr_map: Mapping[str, str]
) -> str:
    if team_id and str(team_id) in abbr_map:
        return abbr_map[str(team_id)]
    if team_name:
        upper = str(team_name).strip().upper()
        if upper in abbr_map:
            return abbr_map[upper]
        words = [re.sub(r"[^A-Z0-9]", "", w) for w in upper.split() if re.sub(r"[^A-Z0-9]", "", w)]
        if len(words) == 1:
            return words[0][:5]
        if len(words) >= 2:
            return "".join(w[0] for w in words)[:5]
    return "TEAM"


def _fmt_odds(price: Any) -> str:
    if price is None:
        return "N/A"
    try:
        val = int(round(float(price)))
        return f"+{val}" if val > 0 else str(val)
    except (TypeError, ValueError):
        return str(price)


def is_pre_kickoff_timestamp(captured_or_as_of_utc: str | None, kickoff_utc: str | None) -> bool:
    """Return True if a market/prop/weather timestamp is strictly at or before kickoff_utc
    (Rule R-67).
    """
    if not captured_or_as_of_utc or not kickoff_utc:
        return False
    try:
        captured = datetime.fromisoformat(captured_or_as_of_utc.replace("Z", "+00:00"))
        kickoff = datetime.fromisoformat(kickoff_utc.replace("Z", "+00:00"))
        return captured <= kickoff
    except (TypeError, ValueError):
        return False


def _evaluate_governance_vetoes(game: Mapping[str, Any], ev: Mapping[str, Any]) -> list[str]:
    """Return all governance veto reasons (R-33, R-41, R-49, R-51, R-55, R-61, R-64, R-69, Rule
    D, Total Edge) for a market evaluation.
    """
    m_info = game.get("model") or {}
    r33_flag = bool(m_info.get("r33_parity_flag"))
    diff = float(m_info.get("raw_spread_diff") or 0.0)
    h_prof = game.get("home_profile") or {}
    a_prof = game.get("away_profile") or {}

    mkt = str(ev.get("market") or "")
    side = str(ev.get("side") or "")
    ln = float(ev.get("line") or 0.0)
    edge_p = float(ev.get("edge_prob") or 0.0)
    mprob = float(ev.get("model_prob") or 0.5)

    vetoes: list[str] = []
    if r33_flag or diff > 10.0:
        vetoes.append(f"R-33 Parity Alert ({diff:.1f}pt)")

    # Rule R-51: FCS Opponent Trench Mismatch Quarantine
    h_gp = int(h_prof.get("games_played") or 0)
    a_gp = int(a_prof.get("games_played") or 0)
    opponent = a_prof if side == "HOME" else h_prof
    is_underdog = ln > 0 if mkt == "SPREAD" else float(ev.get("best_price") or 0) > 0
    if mkt in ("SPREAD", "ML") and side in ("HOME", "AWAY") and is_underdog:
        games_played = h_gp if side == "HOME" else a_gp
        other_games = a_gp if side == "HOME" else h_gp
        fbs_rush = opponent.get("honest_rush_avg", opponent.get("rush_ypg"))
        if games_played <= 2 < other_games and (fbs_rush is None or float(fbs_rush) >= 100.0):
            vetoes.append("R-51 FCS underdog quarantine")

    # Rule R-49: Run-Defense Bleed Ceiling on Fat Midweek Dogs
    h_def_rush = float(h_prof.get("def_rush_ypg") or 0.0)
    a_rush = float(a_prof.get("rush_ypg") or 0.0)
    away_pass_share = a_prof.get("pass_attempt_share")
    h_def_rush_ypc = float(h_prof.get("def_rush_ypc") or 0.0)
    if (
        mkt == "SPREAD"
        and side == "HOME"
        and ln >= 10.0
        and (h_def_rush >= 180.0 or h_def_rush_ypc >= 5.0)
        and a_rush >= 150.0
        and (away_pass_share is None or float(away_pass_share) < 0.60)
    ):
        vetoes.append("R-49 Run Bleed Ceiling")

    # Extract QB profile for the selected team
    cand_qbs = h_prof.get("qbs", []) if side == "HOME" else a_prof.get("qbs", [])
    top_qb = cand_qbs[0] if cand_qbs else {}
    top_att = float(top_qb.get("att_share") or 0.0)
    avg_qbr = float(top_qb.get("avg_qbr") or 50.0) if top_qb.get("avg_qbr") is not None else 50.0

    # Parse last game QBR, attempts, and INTs if available from last_game_stat string
    # (e.g. "W11: 5/14, 48 yds, 1 TD, 0 INT, QBR=6.2")
    last_qbr = None
    last_att = None
    last_int = None
    last_stat_str = str(top_qb.get("last_game_stat") or "")
    if "QBR=" in last_stat_str:
        try:
            qbr_token = last_stat_str.split("QBR=")[-1].strip()
            if qbr_token != "None":
                last_qbr = float(qbr_token)
        except (ValueError, IndexError):
            pass
    m_att_int = re.search(r":\s*\d+/(\d+),.*?(\d+)\s+INT\b", last_stat_str)
    if m_att_int:
        try:
            last_att = int(m_att_int.group(1))
            last_int = int(m_att_int.group(2))
        except ValueError:
            pass

    # Check for Ground-Pivot / Blowout Ground-Script Exemption (Rule R-61)
    team_prof = h_prof if side == "HOME" else a_prof
    opp_prof = a_prof if side == "HOME" else h_prof
    team_rush_ypg = float(team_prof.get("rush_ypg") or 0.0)
    opp_def_rush = float(opp_prof.get("def_rush_ypg") or 0.0)
    is_ground_pivot = team_rush_ypg >= 180.0 and opp_def_rush >= 160.0
    is_r61_blowout_script = (
        mkt == "SPREAD"
        and abs(ln) > 3.5
        and is_ground_pivot
        and last_att is not None
        and last_int is not None
        and last_att <= 15
        and last_int == 0
    )

    # Grok Rule D & Multi-Factor Rule 2: Thin dog/favorite without confirmed QB1 continuity
    # Note: Removed the arbitrary <= 0.58 cap so any thin ML (mprob >= 0.50) is covered.
    is_thin_spread = mkt == "SPREAD" and 1.0 <= abs(ln) <= 3.5
    is_fav_spread = mkt == "SPREAD" and ln <= -1.0
    is_thin_ml = mkt == "ML" and mprob >= 0.50
    if (is_thin_spread or is_thin_ml) and top_att < 0.85:
        vetoes.append(f"Rule D Thin Dog Trap (QB share {top_att:.0%})")

    # Rule R-64: Favorite QB1 stability gate (att_share >= 0.70 and lastQBR < 15.0)
    if (
        (is_fav_spread or is_thin_ml)
        and top_att >= 0.7
        and (last_qbr is not None)
        and (last_qbr < 15.0)
    ) and (not is_r61_blowout_script):
        vetoes.append(
            f"R-64 Broken-QB1 Favorite Veto (QB share {top_att:.0%}, lastQBR {last_qbr:.1f} < 15.0)"
        )

    # Rule R-55: Broken QB / Low-QBR Passing Room Attrition (waived by R-61 only if not a thin line)
    is_broken_qb = avg_qbr < 30.0 or (last_qbr is not None and last_qbr < 20.0)
    if (mkt in ("SPREAD", "ML") and is_broken_qb) and (not is_r61_blowout_script):
        vetoes.append(
            f"R-55 Broken-QB Veto (avgQBR {avg_qbr:.1f}, lastQBR "
            f"{last_qbr if last_qbr is not None else 'N/A'})"
        )

    # Rule R-41: Overtime Spread Margin Compression on -3.5 to -5.5 favorites
    if mkt == "SPREAD" and -5.5 <= ln <= -3.5:
        ot_pct = float(
            m_info["ot_pct"]
            if m_info.get("ot_pct") is not None
            else (float(m_info.get("ot_prob") or 0.035) * 100.0)
        )
        r41_flag = bool(ev.get("r41_ot_haircut"))
        if (r41_flag or ot_pct >= 3.0) and (edge_p < 0.05):
            vetoes.append(
                f"R-41 OT Margin Compression ({ot_pct:.1f}% OT, edge {edge_p * 100:.1f}pp < 5.0pp)"
            )

    # Rule R-69: Longshot Moneyline Tail-Compression Gate (ML >= +300: 7-55 / 11.3% / -18.50u
    # historical 2026)
    best_px = float(ev.get("best_price") or ev.get("offered_american") or 0.0)
    if mkt == "ML" and best_px >= 300.0:
        vetoes.append(f"R-69 Longshot ML Tail-Compression Veto (+{int(best_px)} >= +300)")

    # Rule R-29: isolate the weak offense when the opposing passer can sustain scoring.
    if mkt == "TOTAL" and side == "UNDER":
        home_qbs, away_qbs = h_prof.get("qbs") or [], a_prof.get("qbs") or []
        if home_qbs and away_qbs:
            for weak, strong in ((home_qbs[0], away_qbs[0]), (away_qbs[0], home_qbs[0])):
                weak_qbr, weak_ypa = weak.get("avg_qbr"), weak.get("ypa")
                strong_qbr = strong.get("avg_qbr")
                confirmed_sample = (
                    min(weak.get("att_share") or 0, strong.get("att_share") or 0) >= 0.70
                )
                weak_passing = (weak_qbr is not None and weak_qbr < 35.0) or (
                    weak_ypa is not None and weak_ypa < 5.5
                )
                if (
                    confirmed_sample
                    and weak_passing
                    and strong_qbr is not None
                    and strong_qbr > 70.0
                ):
                    vetoes.append("R-29 Weak-QB isolation: route to team-total research")
                    break

    # Rule R-63 & Master V2.0 Total Gates:
    if mkt == "TOTAL":
        # Total minimum edge threshold is +3.0 pp
        if edge_p < 0.03:
            vetoes.append(f"Total Edge Floor ({edge_p * 100:+.2f}pp < +3.00pp)")
        # Model 3 divergence check
        m3_total = m_info.get("model_3_total") or m_info.get("m3_total")
        proj_tot = float(m_info.get("proj_total") or 0.0)
        if m3_total is not None and abs(float(m3_total) - proj_tot) >= 10.0:
            vetoes.append(f"Model 3 Divergence ({abs(float(m3_total) - proj_tot):.1f}pt >= 10.0pt)")

    return vetoes


def load_promotion_status(root: Path | None = None) -> str:
    """Return 'promoted' or 'shadow' from config/promotion.json (defaults to 'shadow')."""
    promo_path = (root or CFB_ROOT) / "config" / "promotion.json"
    if not promo_path.exists():
        return "shadow"
    try:
        data = json.loads(promo_path.read_text(encoding="utf-8-sig"))
        return str(data.get("status") or "shadow").strip().lower()
    except Exception:
        return "shadow"


def _parse_utc_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _evaluate_filter_c_personnel_weather(
    game: Mapping[str, Any], ev: Mapping[str, Any]
) -> list[str]:
    """Filter C: Verify QB1 continuity/injury status and weather snapshot coverage."""
    issues: list[str] = []
    h_prof = game.get("home_profile") or {}
    a_prof = game.get("away_profile") or {}
    mkt = str(ev.get("market") or "")
    side = str(ev.get("side") or "")

    def _has_confirmed_qb_injury(prof: Mapping[str, Any]) -> bool:
        qbs = prof.get("qbs") or []
        if not qbs:
            return False
        starter_id = qbs[0].get("player_id")
        return any(
            row.get("player_id") == starter_id
            and str(row.get("designation") or "").strip().lower()
            in {"out", "out for season", "doubtful"}
            for row in (prof.get("availability") or ())
        )

    h_qbs = h_prof.get("qbs") or []
    a_qbs = a_prof.get("qbs") or []
    if not h_qbs or not a_qbs:
        issues.append("C: QB personnel profile missing")
    elif mkt in ("ML", "SPREAD") and side in ("HOME", "AWAY"):
        sel_prof = h_prof if side == "HOME" else a_prof
        sel_qb = sel_prof["qbs"][0]
        att_share = float(sel_qb.get("att_share") or 0.0)
        grok_approved = any(
            r.get("rule") == "RULE_D" and r.get("action") == "APPROVE"
            for r in (ev.get("grok_rules") or ())
        )
        if _has_confirmed_qb_injury(sel_prof):
            issues.append("C: starter QB injury OUT/Doubtful")
        elif att_share < 0.70 and not grok_approved:
            issues.append(f"C: QB1 continuity below 70% ({att_share:.0%})")
    elif (mkt == "TOTAL") and (
        _has_confirmed_qb_injury(h_prof) or _has_confirmed_qb_injury(a_prof)
    ):
        issues.append("C: starter QB injury OUT/Doubtful")

    wx_note = str(game.get("weather_note") or "").strip()
    if not wx_note or wx_note == "Weather unavailable":
        issues.append("C: weather snapshot unavailable")
    elif wx_note != "Indoor" and not game.get("weather_as_of_utc"):
        issues.append("C: outdoor weather timestamp missing")
    return issues


def _evaluate_filter_d_sensitivity(game: Mapping[str, Any], ev: Mapping[str, Any]) -> list[str]:
    """Filter D: Verify simulation dispersion and key-number stability."""
    issues: list[str] = []
    model = game.get("model") or {}
    mkt = str(ev.get("market") or "")
    ln = float(ev.get("line") or 0.0)
    edge_p = float(ev.get("edge_prob") or 0.0)

    margin_iqr = model.get("margin_iqr")
    total_iqr = model.get("total_iqr")
    if margin_iqr is None or total_iqr is None:
        issues.append("D: simulation sensitivity metrics missing")
        return issues

    if mkt == "SPREAD":
        near_key = any(abs(abs(ln) - k) <= 0.5 for k in (3.0, 7.0, 10.0, 14.0))
        if near_key and float(margin_iqr) > 28.0 and edge_p < 0.03:
            issues.append(f"D: key-number spread dispersion high (IQR {float(margin_iqr):.1f})")
    elif mkt == "TOTAL":
        if float(total_iqr) > 30.0 and edge_p < 0.04:
            issues.append(f"D: total dispersion high (IQR {float(total_iqr):.1f})")
    return issues


def _evaluate_filter_f_freshness(
    game: Mapping[str, Any],
    ev: Mapping[str, Any],
    *,
    inputs_as_of_utc: str | None = None,
    max_age_minutes: float = 120.0,
) -> list[str]:
    """Filter F: Verify pre-kickoff quote provenance and freshness."""
    captured_str = ev.get("quote_captured_utc")
    if not is_pre_kickoff_timestamp(captured_str, game.get("kickoff_utc")):
        return ["F: exact pre-kickoff quote unavailable"]
    ref_str = inputs_as_of_utc or ev.get("snapshot_utc")
    captured_dt = _parse_utc_iso(captured_str)
    ref_dt = _parse_utc_iso(ref_str)
    if captured_dt is None or ref_dt is None:
        return ["F: quote freshness timestamp unverified"]
    if not captured_dt.tzinfo or not ref_dt.tzinfo or captured_dt > ref_dt:
        return ["F: quote timezone or sequence unverified"]
    age_min = (ref_dt - captured_dt).total_seconds() / 60.0
    if age_min > max_age_minutes:
        return [
            f"F: stale archived quote ({age_min / 60.0:.1f}h old > {max_age_minutes / 60.0:.1f}h)"
        ]
    return []


def master_market_rejections(
    game: Mapping[str, Any],
    ev: Mapping[str, Any],
    *,
    inputs_as_of_utc: str | None = None,
    promotion_status: str | None = None,
    live_quote_max_age_minutes: float = 120.0,
) -> list[str]:
    """Explain the Master V2 disposition from Filters A-F and numbered governance rules."""
    reasons = _evaluate_governance_vetoes(game, ev)
    if float(ev.get("ev_roi") or 0) < 0.03:
        reasons.append("A: EV ROI below 3%")
    if float(ev.get("edge_prob") or 0) < 0.02:
        reasons.append("B: edge below 2 pp")
    if ev.get("market") == "TEAM_PROP" and float(ev.get("best_price") or 0) < -140:
        reasons.append("R-36 team prop price below -140")
    if ev.get("negative_favorite_veto"):
        reasons.append(f"Negative Favorite Gate: {ev.get('counter_thesis') or 'veto'}")
    for rule in ev.get("grok_rules") or ():
        if str(rule.get("action") or "").upper() == "APPROVE":
            continue
        detail = rule.get("reason") or rule.get("market_override") or ""
        reasons.append(f"{rule['rule']} {rule['action']} {detail}".strip())
    if "grok_rules" not in ev:
        reasons.append("Grok dossier unavailable")

    reasons.extend(_evaluate_filter_c_personnel_weather(game, ev))
    reasons.extend(_evaluate_filter_d_sensitivity(game, ev))

    promo = (promotion_status or load_promotion_status()).strip().lower()
    if promo != "promoted":
        reasons.append("E: Master V2 shadow calibration")

    reasons.extend(
        _evaluate_filter_f_freshness(
            game,
            ev,
            inputs_as_of_utc=inputs_as_of_utc,
            max_age_minutes=live_quote_max_age_minutes,
        )
    )
    return reasons


def publication_hold_active(root: Path) -> bool:
    """Mirror the Windows publication guard for direct Python entry points."""
    paths = (
        root / "docs" / "remediation" / "publication_hold.json",
        Path(r"C:\Users\dasil\outlier-quarantine\2026-11-05\publication_hold.json"),
    )
    for path in paths:
        if path.exists():
            hold = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(hold.get("active"), bool):
                raise ValueError(f"Invalid publication hold in {path}")
            if hold["active"]:
                return True
    return False


def log_master_report(*, publication_held: bool, **kwargs: Any) -> None:
    if audit_logger is None:
        return
    if not publication_held:
        audit_logger.log_report_generation(**kwargs)
        return
    path = Path(kwargs["report_path"])
    entry = {
        key: kwargs[key]
        for key in (
            "slate_date",
            "sport",
            "repo",
            "run_type",
            "report_kind",
            "matchup",
            "away_team",
            "home_team",
            "model_projection",
        )
    }
    entry.update(
        log_id=f"{kwargs['slate_date']}_NCAA_{path.stem}",
        timestamp_utc=datetime.now(UTC).isoformat(),
        report_path=f"reports/{path.name}",
        source_abspath=str(path.resolve()),
        sha256=sha256(path.read_bytes()).hexdigest(),
        picks_count=0,
        picks_summary=[],
        audited=False,
        audit_report_path=None,
        audited_at_utc=None,
        publication_held=True,
    )
    ledger = kwargs["repo_root"] / "reports" / "analysis_audit_log.jsonl"
    if not audit_logger.upsert_audit_log_entry(ledger, entry):
        raise OSError(f"Could not record local master report in {ledger}")


def render_ncaa_matchup_master_markdown(
    *,
    game: Mapping[str, Any],
    away_abbr: str,
    home_abbr: str,
    stamp: str = "UNPROMOTED - shadow output, not decision-grade",
) -> str:
    """Render a comprehensive NCAAF Individual Matchup Master Report
    (<DATE>_<AWAY>_at_<HOME>_master.md).
    """
    g_date = str(game.get("football_date") or "")
    away_name = str(game.get("away_name") or away_abbr)
    home_name = str(game.get("home_name") or home_abbr)
    gid = str(game.get("game_id") or "")
    kickoff_utc = str(game.get("kickoff_utc") or "")
    weather_note = str(game.get("weather_note") or "Standard outdoor conditions")

    model = game.get("model") or {}
    market = game.get("market") or {}
    h_prof = game.get("home_profile") or {}
    a_prof = game.get("away_profile") or {}

    exp_away = float(model.get("exp_away_pts") or 24.0)
    exp_home = float(model.get("exp_home_pts") or 24.0)
    proj_spread_home = float(model.get("proj_spread_home") or (exp_away - exp_home))
    proj_total = float(model.get("proj_total") or (exp_away + exp_home))
    win_prob_home = float(model.get("win_prob_home") or 0.5) * 100.0
    win_prob_away = float(model.get("win_prob_away") or 0.5) * 100.0
    ot_prob = float(
        model["ot_pct"]
        if model.get("ot_pct") is not None
        else (float(model.get("ot_prob") or 0.035) * 100.0)
    )

    mkt_spread = market.get("signed_home_spread")
    mkt_total = market.get("primary_total_line")

    if mkt_spread is not None:
        s_diff = float(mkt_spread) - proj_spread_home
        spread_lean_side = "HOME" if s_diff > 0 else "AWAY"
        spread_lean_label = (
            f"{home_abbr} {float(mkt_spread):+.1f}"
            if spread_lean_side == "HOME"
            else f"{away_abbr} {-float(mkt_spread):+.1f}"
        )
    else:
        spread_lean_side = "HOME" if proj_spread_home < 0 else "AWAY"
        spread_lean_label = f"{home_abbr} {proj_spread_home:+.1f} (Model Fair)"

    if mkt_total is not None:
        total_lean_side = "OVER" if proj_total > float(mkt_total) else "UNDER"
        total_lean_label = f"{total_lean_side} {float(mkt_total):.1f}"
    else:
        total_lean_side = "OVER" if proj_total >= 48.0 else "UNDER"
        total_lean_label = f"{total_lean_side} {proj_total:.1f} (Model Fair)"

    key_margins = model.get("key_number_rates") or {}
    k3 = float(
        model["key_3_pct"]
        if model.get("key_3_pct") is not None
        else float(key_margins.get("3", 0)) * 100
    )
    k7 = float(
        model["key_7_pct"]
        if model.get("key_7_pct") is not None
        else float(key_margins.get("7", 0)) * 100
    )
    k10 = float(
        model["key_10_pct"]
        if model.get("key_10_pct") is not None
        else float(key_margins.get("10", 0)) * 100
    )
    k14 = float(
        model["key_14_pct"]
        if model.get("key_14_pct") is not None
        else float(key_margins.get("14", 0)) * 100
    )
    r33_flag = bool(model.get("r33_parity_flag"))

    h_med = model.get("home_median", model.get("median_home", "-"))
    a_med = model.get("away_median", model.get("median_away", "-"))
    m_med = model.get("margin_median", model.get("median_margin", "-"))
    t_med = model.get("total_median", model.get("median_total", "-"))
    h_sd = model.get("home_sd", model.get("sd_home", "-"))
    a_sd = model.get("away_sd", model.get("sd_away", "-"))
    m_sd = model.get("margin_sd", model.get("sd_margin", "-"))
    t_sd = model.get("total_sd", model.get("sd_total", "-"))

    lines: list[str] = [
        f"# NCAAF MATCHUP MASTER REPORT: {away_name} ({away_abbr}) @ {home_name} ({home_abbr})",
        f"> **{stamp}**",
        "",
        (
            f"**Slate Date (US Eastern):** `{g_date}` | **Game ID:** `{gid}` | "
            f"**Kickoff (UTC):** `{kickoff_utc}`"
        ),
        (
            f"**Engine:** Master Pipeline V2.0 (50,000-Trial Drive-Based Monte "
            f"Carlo Simulation) | **Generated (UTC):** "
            f"`{datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}`"
        ),
        "",
        "---",
        "",
        "## 1. 50,000-Trial Monte Carlo Simulation Summary",
        "",
        f"- **Projected Score:** **{away_name} {exp_away:.1f} – {home_name} {exp_home:.1f}**",
        (
            f"- **Model Fair Spread (Home):** `{home_abbr} {proj_spread_home:+.1f}` "
            f"vs **Market Consensus Spread:** "
            + "`"
            + str(
                f"{home_abbr} {float(mkt_spread):+.1f}" if mkt_spread is not None else "Off-Board"
            )
            + "`"
        ),
        (
            f"- **Model Fair Total:** `{proj_total:.1f}` vs **Market Consensus "
            f"Total:** `{mkt_total if mkt_total is not None else 'Off-Board'}`"
        ),
        (
            f"- **Outright Win Probability:** {home_name} **{win_prob_home:.1f}%** "
            f"| {away_name} **{win_prob_away:.1f}%** | **Overtime Frequency:** "
            f"`{ot_prob:.2f}%`"
        ),
        (
            f"- **Primary Spread Lean:** **{spread_lean_label}** | **Primary Total "
            f"Lean:** **{total_lean_label}**"
        ),
        (
            f"- **Distribution Medians (Home / Away / Margin / Total):** `{h_med} / "
            f"{a_med} / {m_med} / {t_med}`"
        ),
        (
            f"- **Standard Deviations (Home / Away / Margin / Total):** `{h_sd} / "
            f"{a_sd} / {m_sd} / {t_sd}`"
        ),
        (
            f"- **Key Number Landing Mass (3 / 7 / 10 / 14):** `{k3:.2f}% / "
            f"{k7:.2f}% / {k10:.2f}% / {k14:.2f}%`"
        ),
        f"- **Weather & Track Conditions (Open-Meteo):** {weather_note}",
        (
            "- **Spread-Scale Parity Guard (R-33):** "
            + "`"
            + str(
                "ALERT — Raw diff > 10.0 pts; trench verification applied"
                if r33_flag
                else "PASS — Within FBS spread-scale parity bounds"
            )
            + "`"
        ),
        "",
        "## 2. Multi-Factor Team & Trench Profiles (Invariants 7, 17, 18, 20, 23)",
        "",
        "| Metric | Away: "
        + f"{away_name} ({away_abbr})"
        + " | Home: "
        + f"{home_name} ({home_abbr})"
        + " |",
        "| :--- | :---: | :---: |",
        (
            f"| **Season Record (Games)** | {a_prof.get('record', '-')} "
            f"({a_prof.get('games_played', '-')} GP) | {h_prof.get('record', '-')} "
            f"({h_prof.get('games_played', '-')} GP) |"
        ),
        (
            f"| **Raw PPG / Honest FBS PPG** | {a_prof.get('ppg', '-')} / "
            f"**{a_prof.get('honest_ppg', '-')}** | {h_prof.get('ppg', '-')} / "
            f"**{h_prof.get('honest_ppg', '-')}** |"
        ),
        (
            f"| **Last-3 PPG (Allowed)** | {a_prof.get('last3_ppg', '-')} "
            f"({a_prof.get('last3_opp_ppg', '-')}) | {h_prof.get('last3_ppg', '-')} "
            f"({h_prof.get('last3_opp_ppg', '-')}) |"
        ),
        (
            f"| **Rushing YPG / Honest FBS Avg** | {a_prof.get('rush_ypg', '-')} / "
            f"**{a_prof.get('honest_rush_avg', '-')}** | "
            f"{h_prof.get('rush_ypg', '-')} / "
            f"**{h_prof.get('honest_rush_avg', '-')}** |"
        ),
        (
            f"| **Passing YPG / Honest FBS Avg** | {a_prof.get('pass_ypg', '-')} / "
            f"**{a_prof.get('honest_pass_avg', '-')}** | "
            f"{h_prof.get('pass_ypg', '-')} / "
            f"**{h_prof.get('honest_pass_avg', '-')}** |"
        ),
        (
            f"| **Defensive Rush YPG Allowed** | {a_prof.get('def_rush_ypg', '-')} "
            f"| {h_prof.get('def_rush_ypg', '-')} |"
        ),
        (
            f"| **Defensive Pass YPG Allowed** | {a_prof.get('def_pass_ypg', '-')} "
            f"| {h_prof.get('def_pass_ypg', '-')} |"
        ),
        "",
        "### Quarterback Room & 'Ewing Theory' Continuity Audit (Invariant 7 & R-35)",
        f"- **{away_name} QBs:**",
    ]
    for qb in (a_prof.get("qbs") or [])[:3]:
        lines.append(
            f"  - **{qb.get('name')}**: {qb.get('comp')}"
            f"/{qb.get('att')} "
            f"({float(qb.get('att_share') or 0) * 100:.1f}% snap/att "
            "share), "
            f"{qb.get('yds')} yds, {qb.get('td')} TD / {qb.get('int')} "
            f"INT, YPA `{qb.get('ypa')}`, Avg QBR `{qb.get('avg_qbr')}"
            f"` | Last: `{qb.get('last_game_stat')}`"
        )
    if not (a_prof.get("qbs") or []):
        lines.append("  - _No individual QB passing rows logged._")

    lines.append(f"- **{home_name} QBs:**")
    for qb in (h_prof.get("qbs") or [])[:3]:
        lines.append(
            f"  - **{qb.get('name')}**: {qb.get('comp')}"
            f"/{qb.get('att')} "
            f"({float(qb.get('att_share') or 0) * 100:.1f}% snap/att "
            "share), "
            f"{qb.get('yds')} yds, {qb.get('td')} TD / {qb.get('int')} "
            f"INT, YPA `{qb.get('ypa')}`, Avg QBR `{qb.get('avg_qbr')}"
            f"` | Last: `{qb.get('last_game_stat')}`"
        )
    if not (h_prof.get("qbs") or []):
        lines.append("  - _No individual QB passing rows logged._")

    lines.extend(["", "## 3. Market Consensus & Quantitative Value Evaluation (Filters A–F)", ""])
    evals = game.get("market_evals") or []
    if evals:
        lines.extend(
            (
                (
                    "| Market | Side / Team | Line | Stored Odds (Book) | "
                    "Break-Even | Model Prob | Push | Edge | EV ROI | Execution |"
                ),
                "| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |",
            )
        )
        for ev in evals:
            reasons = "; ".join(
                ev.get("execution_rejections", master_market_rejections(game, ev))
            ).replace("|", "/")
            stake = ev.get("stake_units", 0) if ev.get("actionable") is True and not reasons else 0
            push = f"{ev['push_prob']:.2%}" if ev.get("push_prob") is not None else "—"
            lines.append(
                f"| {ev.get('market')} | {ev.get('team')} ({ev.get('side')}) | {ev.get('line')} | "
                f"{_fmt_odds(ev.get('best_price'))} ({ev.get('best_book')}) | "
                f"{float(ev.get('be_prob') or 0):.2%} | {float(ev.get('model_prob') or 0):.2%} | "
                f"{push} | {float(ev.get('edge_prob') or 0) * 100:+.2f} pp | "
                f"{float(ev.get('ev_roi') or 0):+.2%} | {stake:.2f}u. {reasons} |"
            )
    else:
        lines.append("_No main-line market snapshots currently posted for this matchup._")

    hr_props = sorted(
        game.get("hardrock_primary_props") or [],
        key=lambda item: str(item.get("captured_utc") or ""),
        reverse=True,
    )
    dedup_hr: list[dict[str, Any]] = []
    seen_hr_keys: set[tuple[Any, Any, Any]] = set()
    for p in hr_props:
        book_name = str(p.get("book") or "").upper()
        if book_name not in {"HARDROCK", "HARDROCK_R"}:
            continue
        k = (p.get("team_id"), p.get("market"), p.get("side"))
        if k not in seen_hr_keys:
            seen_hr_keys.add(k)
            dedup_hr.append(p)

    lines.extend(
        ["", "## 4. Archived HardRock Team Props (Invariants 6, 16, R-36, R-37, R-43)", ""]
    )
    if dedup_hr:
        lines.append("| Team ID | Market | Line | Side | Price (HardRock) |")
        lines.append("| :--- | :--- | :---: | :---: | :---: |")
        for p in dedup_hr:
            lines.append(
                f"| `{p.get('team_id')}` | `{p.get('market')}` | "
                f"{p.get('line')} | {p.get('side')} | "
                f"{_fmt_odds(p.get('price_american'))} |"
            )
    else:
        lines.append(
            "_No HardRock team-prop lines posted yet (midweek/collegiate team "
            "props typically open 24–36h prior to kickoff)._"
        )

    lines.extend(
        [
            "",
            "## 5. Three Canonical Game Scripts",
            "",
            "### Scenario 1: Favorite Trench & Clock Control",
            (
                "- Favorite controls early-down rush efficiency and limits Q4 "
                "possessions (0.85x TD bleed when leading by >=14)."
            ),
            f"- Primary expression: {spread_lean_label} and Full-Game {total_lean_label}.",
            "",
            "### Scenario 2: Competitive Conference Script (Key Numbers 3, 7, 10)",
            (
                f"- High key-number landing mass ({k3:.1f}% at 3, {k7:.1f}% at 7) "
                f"keeps both playbooks balanced into the 4th quarter."
            ),
            "- Watch spread and total sensitivity around key numbers 7, 10 and 14.",
            "",
            "### Scenario 3: Trailing Passing Funnel / Overtime Variance",
            (
                f"- Trailing side abandons rushing volume (Invariant 10 / R-37) and "
                f"shifts to high-tempo perimeter passing; OT probability "
                f"`{ot_prob:.2f}%`."
            ),
            (
                "- Primary expression: Combined Game Yards (`game_yards`) OVER or "
                "Underdog Team Receiving OVER (when HardRock-verified)."
            ),
            "",
        ]
    )
    if game.get("r39_midweek_home_dog"):
        lines.extend(
            (
                "",
                (
                    "- R-39 research signal: rested double-digit midweek home dog "
                    "against a deliberate, run-heavy conference opponent. R-49 and "
                    "execution gates still apply."
                ),
            )
        )
    if datetime.fromisoformat(str(game.get("football_date") or "1970-01-02")).weekday() in (
        0,
        1,
        2,
        3,
    ):
        lines.extend(
            (
                "",
                (
                    "- R-40/R-50 research priority: examine combined game "
                    "receiving and game yardage before isolated team yardage when "
                    "exact offers and modeled probabilities exist."
                ),
            )
        )

    return "\n".join(lines)


def render_ncaa_master_daily_report(
    *,
    slate_date: str,
    sim_payload: Mapping[str, Any],
    matchup_rows: Sequence[Mapping[str, Any]],
    matchup_filenames: Sequence[str],
) -> str:
    """Render the durable Antigravity-style A–H Master V2 digest."""
    stamp = sim_payload.get("stamp") or "UNPROMOTED - shadow output, not decision-grade"
    target_dates = sim_payload.get("target_dates") or [slate_date]
    games = sim_payload.get("games") or []
    primary_games = sum(g.get("football_date") == slate_date for g in games)
    held = sim_payload.get("publication_held")
    hold_status = "Active" if held else "Clear" if held is False else "Unverified"
    inputs_as_of_utc = sim_payload.get("inputs_as_of_utc")
    approved = [
        (g, e)
        for g in games
        for e in g.get("market_evals", ())
        if held is False
        and e.get("actionable") is True
        and e.get("stake_units", 0) > 0
        and e.get("execution_rejections") == []
        and sim_payload.get("master_validation", {}).get("qualified") is True
    ]
    units = sum(e["stake_units"] for _, e in approved)
    evaluations = [
        (
            game,
            ev,
            ev["execution_rejections"]
            if ev.get("execution_rejections")
            else master_market_rejections(
                game, ev, inputs_as_of_utc=inputs_as_of_utc, promotion_status="shadow"
            ),
        )
        for game in games
        for ev in game.get("market_evals", ())
        if (game, ev) not in approved
    ]
    evaluations.sort(key=lambda row: float(row[1].get("ev_roi") or 0), reverse=True)
    shadow_qualified = [
        (game, ev, reasons)
        for game, ev, reasons in evaluations
        if reasons == ["E: Master V2 shadow calibration"]
    ]
    fresh_quotes_count = sum(
        1 for _, _, reasons in evaluations if not any(r.startswith("F:") for r in reasons)
    )
    lines = [
        f"# NCAA Football Master Pipeline V2.0 — {slate_date} (US Eastern Slate)",
        "",
        f"**{stamp}**",
        "",
        "## A. Execution Status",
        "",
        "| Component | Result |",
        "| --- | --- |",
        f"| Primary slate | {primary_games} modeled matchups |",
        f"| Operating window | {', '.join(target_dates)} |",
        (
            f"| Simulation | {len(games)} matchups, "
            f"{sim_payload.get('trials_per_game', 'unknown')} trials per game |"
        ),
        f"| Snapshot generated UTC | {sim_payload.get('generated_utc', 'Unavailable')} |",
        f"| Input cutoff UTC | {inputs_as_of_utc or 'Unavailable'} |",
        (
            f"| Market scan | {len(evaluations) + len(approved)} full-game "
            f"selections, {fresh_quotes_count + len(approved)} fresh pre-kickoff "
            f"quotes, {len(shadow_qualified)} shadow-qualified |"
        ),
        (
            f"| Governance | Numbered Master V2 vetoes and publication hold "
            f"{hold_status}. Grok-reviewed selections: "
            f"{sum('grok_rules' in ev for _, ev, _ in evaluations)}. |"
        ),
        (
            "| External checks | This simulation consumes stored inputs. Live "
            "ingestion and previous-slate settlement have separate logs. |"
        ),
        "",
        "## B. NCAA Model Projections",
        "",
    ]
    if not primary_games:
        lines.extend(["Primary slate has no modeled FBS games.", ""])
    if matchup_rows:
        game_index = {
            (game.get("football_date"), game.get("away_name"), game.get("home_name")): game
            for game in games
        }
        lines.extend(
            (
                (
                    "| Eastern Date | Matchup | Projected Score | Fair / Market "
                    "Home Spread | Fair / Market Total | Home Win | OT | Ridge "
                    "Home Margin / R-33 Gap | Weather | Matchup Report |"
                ),
                "| --- | --- | --- | --- | --- | ---: | ---: | --- | --- | --- |",
            )
        )
        for row in matchup_rows:
            game = game_index.get((row["game_date"], row["away_name"], row["home_name"]), {})
            model = game.get("model") or {}
            ridge = model.get("ridge_margin_home")
            ridge_gap = (
                f"{ridge:+.2f} / {float(model.get('raw_spread_diff') or 0):.2f}"
                if ridge is not None
                else "—"
            )
            lines.append(
                f"| {row['game_date']} | {row['away_name']} @ {row['home_name']} | "
                f"{row['exp_away']:.1f}–{row['exp_home']:.1f} | "
                f"{row['proj_spread']:+.1f} / {row['mkt_spread_txt']} | "
                f"{row['proj_total']:.1f} / {row['mkt_total_txt']} | "
                f"{row['win_prob_home']:.1f}% | {row['ot_prob']:.2f}% | {ridge_gap} | "
                f"{game.get('weather_note') or '—'} | [{row['filename']}]({row['filename']}) |"
            )
    else:
        lines.append("No matchups were modeled in the operating window.")
    lines.extend(("", "## C. Master Value Board", ""))
    validation = sim_payload.get("master_validation") or {}
    if validation:
        failed = [key for key, passed in validation["checks"].items() if not passed]
        lines.append(
            f"Master V2 ML validation — {validation['settled_games']} settled "
            f"games across {len(validation['seasons'])} seasons. Unmet checks — "
            f"{', '.join(failed) or 'none'}."
        )
    if approved:
        for game, ev in approved:
            lines.append(
                f"- {game['away_name']} @ {game['home_name']} — ML {ev['side']} "
                f"{_fmt_odds(ev['best_price'])} ({ev['best_book']}) · "
                f"{ev['stake_units']:.2f}u · captured "
                f"{ev['quote_captured_utc']}"
            )
    else:
        lines.append("**NO BET. Zero actionable plays.**")
    if shadow_qualified:
        lines.extend(
            (
                "",
                (
                    "### Shadow-Qualified Candidates (Passed A/B/C/D/F & "
                    "Governance; Held by Shadow Mode)"
                ),
                "",
                (
                    "| Date | Matchup | Market | Side / Line | Stored Price | "
                    "Model / Fair / BE | Edge / EV ROI | Gate |"
                ),
                "| --- | --- | --- | --- | --- | --- | --- | --- |",
            )
        )
        for game, ev, reasons in shadow_qualified:
            gate = "; ".join(reasons) if reasons else "Publication Hold"
            lines.append(
                f"| {game.get('football_date', slate_date)} | "
                f"{game.get('away_name')} @ {game.get('home_name')} | "
                f"{ev.get('market')} | {ev.get('side')} {ev.get('line')} | "
                f"{_fmt_odds(ev.get('best_price'))} ({ev.get('best_book')}) | "
                f"{float(ev.get('model_prob') or 0):.2%} / "
                f"{float(ev.get('consensus_fair_prob') or 0):.2%} / "
                f"{float(ev.get('be_prob') or 0):.2%} | "
                f"{float(ev.get('edge_prob') or 0) * 100:+.2f} pp / "
                f"{float(ev.get('ev_roi') or 0):+.2%} | {gate} |"
            )
    lines.extend(
        (
            "",
            "## D. Top Bet Breakdown",
            "",
            "Approved moneylines appear above. Remaining candidates follow."
            if approved
            else "No approved bet qualified for an executable stake. "
            + (
                "Shadow-qualified candidates:"
                if shadow_qualified
                else "Highest archived model-EV rows:"
            ),
            "",
        )
    )
    top_rows = shadow_qualified[:3] if shadow_qualified else evaluations[:3]
    if not top_rows:
        lines.append("No archived market evaluations.")
    for game, ev, reasons in top_rows:
        lines.append(
            f"- {game.get('away_name')} @ {game.get('home_name')}, "
            f"{ev.get('market')} {ev.get('side')} {ev.get('line')}, "
            f"{_fmt_odds(ev.get('best_price'))} ({ev.get('best_book')}). "
            f"{'; '.join(reasons) if reasons else 'Cleared all filters'}."
        )
    lines.extend(
        (
            "",
            "## E. Best by Market",
            "",
            f"{len(approved)} approved moneylines. No approved spreads, totals or team props. "
            "First half, first quarter, alternates and player props have "
            "no Master V2 probabilities.",
            "",
            "## F. Rejected Bet Board",
            "",
            (
                "All comparisons use stored quotes. Spread and total model win "
                "probability is conditional on action, and EV includes pushes when "
                "recorded."
            ),
            "",
        )
    )
    if evaluations:
        lines.extend(
            (
                (
                    "| Date | Matchup | Market | Side / Line | Stored Price | "
                    "Exact Capture UTC / Source | Model / No-Vig / Break-Even | "
                    "Push | Edge / EV ROI | Rejection |"
                ),
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
            )
        )

        def pct(value: Any) -> str:
            return f"{float(value):.2%}" if value is not None else "—"

        for game, ev, reasons in evaluations:
            disposition = "; ".join(reasons).replace("|", "/")
            lines.append(
                f"| {game.get('football_date', slate_date)} | "
                f"{game.get('away_name')} @ {game.get('home_name')} | "
                f"{ev.get('market')} | {ev.get('side')} {ev.get('line')} | "
                f"{_fmt_odds(ev.get('best_price'))} ({ev.get('best_book')}) | "
                f"{ev.get('quote_captured_utc') or '—'} / {ev.get('quote_source') or '—'} | "
                f"{pct(ev.get('model_prob'))} / "
                f"{pct(ev.get('consensus_fair_prob'))} / "
                f"{pct(ev.get('be_prob'))} | "
                f"{pct(ev.get('push_prob'))} | {float(ev.get('edge_prob') or 0) * 100:+.2f} pp / "
                f"{float(ev.get('ev_roi') or 0):+.2%} | {disposition} |"
            )
    else:
        lines.append("No market rows available.")
    lines.extend(
        (
            "",
            "## G. Portfolio Summary",
            "",
            f"100.00u reference bankroll, {units:.2f}u recommended. "
            "Caps are 1.00u per wager, 1.50u per game, and 3.00u per slate.",
            "",
            "## H. Final Pipeline Verdict",
            "",
            f"**{units:.2f}u recommended.**" if approved else "**0.00u stand-down.**",
            "",
            f"- Master report: {slate_date}_master_daily_report.md",
            f"- Matchup reports: {len(matchup_filenames)}",
            f"- Publication hold: {hold_status}",
            "",
            f"**{stamp}**",
            "",
        )
    )
    return "\n".join(lines)


def generate_ncaa_master_reports_for_date(
    slate_date: str,
    *,
    sim_payload: Mapping[str, Any] | None = None,
    repo_root: Path | None = None,
    run_type: str = "scheduled",
    matchup_filter: tuple[str, str] | None = None,
    export_to_fresh_data: bool = True,
    print_summary: bool = True,
) -> dict[str, Any]:
    """Generate NCAAF Master Daily Slate Report & Individual Matchup Master Reports, export &
    log them.
    """
    root = Path(repo_root) if repo_root else CFB_ROOT
    held = publication_hold_active(root)
    export_to_fresh_data = export_to_fresh_data and not held
    report_date_dir = root / "data" / "reports" / slate_date
    report_date_dir.mkdir(parents=True, exist_ok=True)
    top_reports_dir = root / "reports"
    top_reports_dir.mkdir(parents=True, exist_ok=True)

    outlier_ncaa_reports = OUTLIER_ROOT / "reports" / "NCAA"
    outlier_top_reports = OUTLIER_ROOT / "reports"
    if not held and OUTLIER_ROOT.exists():
        outlier_ncaa_reports.mkdir(parents=True, exist_ok=True)
        outlier_top_reports.mkdir(parents=True, exist_ok=True)

    if sim_payload is None:
        sim_path = report_date_dir / f"{slate_date}-master-v2-sim.json"
        if sim_path.exists():
            with open(sim_path, encoding="utf-8") as f:
                sim_payload = json.load(f)
        else:
            sim_payload = {
                "stamp": "UNPROMOTED - shadow output, not decision-grade",
                "generated_utc": datetime.now(UTC).isoformat(),
                "base_date": slate_date,
                "target_dates": [slate_date],
                "games": [],
            }

    from copy import deepcopy

    from .master_decisions import decide, evidence

    sim_payload = deepcopy(dict(sim_payload))
    sim_payload["publication_held"] = held or sim_payload.get("publication_held") is not False
    held = sim_payload["publication_held"] or sim_payload.get("live_run") is not True
    export_to_fresh_data = export_to_fresh_data and not held
    if sim_payload.get("live_run") is True:
        # Recompute the qualification from settled evidence before any re-export.
        with sqlite3.connect((root / "data/cfb.sqlite3").as_uri() + "?mode=ro", uri=True) as conn:
            sim_payload["master_validation"] = evidence(root, conn, datetime.now(UTC))
        decide(sim_payload, datetime.now(UTC))
    else:
        for game in sim_payload.get("games", ()):
            for ev in game.get("market_evals", ()):
                ev.update(actionable=False, stake_units=0.0)
    abbr_map = load_team_abbr_map(root / "data" / "cfb.sqlite3")
    stamp = str(sim_payload.get("stamp") or "UNPROMOTED - shadow output, not decision-grade")
    games = sim_payload.get("games") or []

    matchup_rows: list[dict[str, Any]] = []
    matchup_filenames: list[str] = []
    written_matchup_paths: list[str] = []

    for g in games:
        if not isinstance(g, Mapping):
            continue
        g_date = str(g.get("football_date") or slate_date)
        a_prof = g.get("away_profile") or {}
        h_prof = g.get("home_profile") or {}
        away_abbr = resolve_team_abbr(a_prof.get("team_id"), g.get("away_name"), abbr_map)
        home_abbr = resolve_team_abbr(h_prof.get("team_id"), g.get("home_name"), abbr_map)

        if matchup_filter is not None:
            f_away, f_home = matchup_filter[0].upper(), matchup_filter[1].upper()
            if (away_abbr, home_abbr) != (f_away, f_home) and (
                str(g.get("away_name") or "").upper(),
                str(g.get("home_name") or "").upper(),
            ) != (f_away, f_home):
                continue

        md_text = render_ncaa_matchup_master_markdown(
            game=g,
            away_abbr=away_abbr,
            home_abbr=home_abbr,
            stamp=stamp,
        )

        # Write under the game's actual Eastern date AND under slate_date if different
        fname = f"{g_date}_{away_abbr}_at_{home_abbr}_master.md"
        matchup_filenames.append(fname)

        out_paths = [
            top_reports_dir / fname,
            report_date_dir / fname,
        ]
        game_date_dir = root / "data" / "reports" / g_date
        game_date_dir.mkdir(parents=True, exist_ok=True)
        if (game_date_dir / fname) not in out_paths:
            out_paths.append(game_date_dir / fname)
        if not held and OUTLIER_ROOT.exists():
            out_paths.append(outlier_ncaa_reports / fname)
            out_paths.append(outlier_top_reports / fname)

        for p in out_paths:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(md_text, encoding="utf-8")

        primary_path = top_reports_dir / fname
        written_matchup_paths.append(str(primary_path))

        model = g.get("model") or {}
        market = g.get("market") or {}
        exp_away = float(model.get("exp_away_pts") or 24.0)
        exp_home = float(model.get("exp_home_pts") or 24.0)
        proj_spread = float(model.get("proj_spread_home") or (exp_away - exp_home))
        proj_total = float(model.get("proj_total") or (exp_away + exp_home))
        mkt_spread = market.get("signed_home_spread")
        mkt_total = market.get("primary_total_line")

        matchup_rows.append(
            {
                "game_date": g_date,
                "away_name": g.get("away_name") or away_abbr,
                "home_name": g.get("home_name") or home_abbr,
                "away_abbr": away_abbr,
                "home_abbr": home_abbr,
                "exp_away": exp_away,
                "exp_home": exp_home,
                "proj_spread": proj_spread,
                "proj_total": proj_total,
                "mkt_spread_txt": f"{float(mkt_spread):+.1f}" if mkt_spread is not None else "N/A",
                "mkt_total_txt": f"{float(mkt_total):.1f}" if mkt_total is not None else "N/A",
                "win_prob_home": float(model.get("win_prob_home") or 0.5) * 100.0,
                "ot_prob": float(
                    model["ot_pct"]
                    if model.get("ot_pct") is not None
                    else (float(model.get("ot_prob") or 0.035) * 100.0)
                ),
                "filename": fname,
            }
        )

        if audit_logger is not None:
            log_master_report(
                publication_held=held,
                slate_date=g_date,
                sport="NCAA",
                repo="cfb-analytics",
                run_type=run_type,
                report_kind="matchup_master",
                matchup=f"{away_abbr} @ {home_abbr}",
                away_team=away_abbr,
                home_team=home_abbr,
                report_path=primary_path,
                repo_root=root,
                picks_summary=[],
                model_projection={
                    "away_score": exp_away,
                    "home_score": exp_home,
                    "spread_lean": "HOME"
                    if (mkt_spread is not None and float(mkt_spread) > proj_spread)
                    else "AWAY",
                    "total_lean": "OVER"
                    if (mkt_total is not None and proj_total > float(mkt_total))
                    else "UNDER",
                    "home_spread": mkt_spread,
                    "total": mkt_total,
                },
                export_to_fresh_data=export_to_fresh_data,
            )

    master_fname = f"{slate_date}_master_daily_report.md"
    master_md = render_ncaa_master_daily_report(
        slate_date=slate_date,
        sim_payload=sim_payload,
        matchup_rows=matchup_rows,
        matchup_filenames=matchup_filenames,
    )

    master_targets = [
        top_reports_dir / master_fname,
        report_date_dir / master_fname,
        report_date_dir / f"{slate_date}-master-v2-digest.md",
    ]
    # Also ensure <slate_date>-master-pipeline-v2.md exists so sync_to_drive.ps1 never fails on
    # missing digest
    v2_md_path = report_date_dir / f"{slate_date}-master-pipeline-v2.md"
    master_targets.append(v2_md_path)
    if not held and OUTLIER_ROOT.exists():
        master_targets.append(outlier_ncaa_reports / master_fname)
        master_targets.append(outlier_top_reports / master_fname)

    for mt in master_targets:
        mt.parent.mkdir(parents=True, exist_ok=True)
        mt.write_text(master_md, encoding="utf-8")

    primary_master_path = top_reports_dir / master_fname
    if audit_logger is not None:
        log_master_report(
            publication_held=held,
            slate_date=slate_date,
            sport="NCAA",
            repo="cfb-analytics",
            run_type=run_type,
            report_kind="master_daily_slate",
            matchup="SLATE",
            away_team="ALL",
            home_team="ALL",
            report_path=primary_master_path,
            repo_root=root,
            picks_summary=[],
            model_projection={"games_count": len(matchup_rows)},
            export_to_fresh_data=export_to_fresh_data,
        )
        if print_summary and export_to_fresh_data:
            audit_logger.print_deliverables_summary(
                sport="NCAA",
                slate_date=slate_date,
                matchup_filenames=matchup_filenames,
                master_report_rel=f"reports/{master_fname}",
            )

    return {
        "slate_date": slate_date,
        "master_daily_report": str(primary_master_path),
        "matchup_reports": written_matchup_paths,
        "matchup_filenames": matchup_filenames,
    }
