"""Master V2 settlement evidence and guarded ML decisions, separate from the ridge backtest."""

import json
from datetime import UTC, datetime
from math import floor, isfinite, log
from statistics import median
from zoneinfo import ZoneInfo

VERSION = "v2-ridge-weather-governance"
ET = ZoneInfo("America/New_York")


def instant(value):
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone missing")
    return dt.astimezone(UTC)


def evidence(root, conn, now):
    cfg = json.loads((root / "config/promotion.json").read_text())
    seen = {}
    for path in sorted((root / "data/reports").glob("*/*-master-v2-sim.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if (
                data.get("model_version") != VERSION
                or data.get("live_run") is not True
                or data.get("publication_held") is not False
            ):
                continue
            generated = instant(data["generated_utc"])
            for game in data["games"]:
                gid = game["game_id"]
                if gid in seen or game["football_date"] != data["base_date"]:
                    continue
                row = conn.execute(
                    (
                        "SELECT season, kickoff_utc, home_points, away_points, "
                        "football_date FROM games WHERE game_id=? AND completed=1"
                    ),
                    (gid,),
                ).fetchone()
                if not row or None in row or row[2] == row[3] or row[4] != game["football_date"]:
                    continue
                kickoff = instant(row[1])
                if not generated < kickoff < now or kickoff != instant(game["kickoff_utc"]):
                    continue
                offers = [
                    ev
                    for ev in game["market_evals"]
                    if ev["market"] == "ML"
                    and ev.get("execution_rejections") in ([], ["E: Master V2 shadow calibration"])
                ]
                if not offers:
                    continue
                ev = max(offers, key=lambda x: x["ev_roi"])
                captured = instant(ev["quote_captured_utc"])
                if (
                    not ev.get("quote_source")
                    or not 0 <= (generated - captured).total_seconds() <= 7200
                ):
                    continue
                close = conn.execute(
                    """SELECT prob_shin, as_of_utc FROM market_consensus
                    WHERE game_id=? AND market='ML' AND side=? AND n_books>=2
                    AND julianday(as_of_utc)<julianday(?) AND julianday(as_of_utc)>julianday(?)
                    ORDER BY julianday(as_of_utc) DESC LIMIT 1""",
                    (gid, ev["side"], row[1], generated.isoformat()),
                ).fetchone()
                if not close or (kickoff - instant(close[1])).total_seconds() > 1800:
                    continue
                p, m, b, c = map(
                    float, (ev["model_prob"], ev["consensus_fair_prob"], ev["be_prob"], close[0])
                )
                if not all(0 < num < 1 for num in (p, m, b, c)):
                    continue
                won = (row[2] > row[3]) == (ev["side"] == "HOME")
                seen[gid] = row[0], p, m, won, c - b
        except (KeyError, TypeError, ValueError, OSError):
            continue
    rows = list(seen.values())
    buckets = [[r for r in rows if int(r[1] * 10) == i] for i in range(10)]
    gaps = [
        abs(sum(r[1] - r[3] for r in group) / len(group))
        for group in buckets
        if len(group) >= cfg["min_bucket_n_for_gap_test"]
    ]

    def loss(i):
        return -sum(log(r[i] if r[3] else 1 - r[i]) for r in rows) / len(rows) if rows else None

    clv = median(r[4] for r in rows) if rows else None
    seasons = sorted({r[0] for r in rows})
    checks = {
        "settled_games": len(rows) >= cfg["min_settled_games"],
        "seasons": len(seasons) >= cfg["min_seasons_backtested"],
        "calibration": bool(gaps) and max(gaps) <= cfg["max_abs_calibration_gap"],
        "log_loss": bool(rows) and loss(1) < loss(2),
        "closing_value": clv is not None and clv >= 0,
    }
    return {
        "model_version": VERSION,
        "market": "ML",
        "settled_games": len(rows),
        "seasons": seasons,
        "max_gap": max(gaps, default=None),
        "log_loss": loss(1),
        "market_loss": loss(2),
        "median_clv": clv,
        "checks": checks,
        "qualified": all(checks.values()) and cfg.get("status") == "promoted",
    }


def decide(payload, now):
    from .master_reports import master_market_rejections

    gate = payload.get("master_validation") or {}
    enabled = (
        payload.get("live_run") is True
        and payload.get("publication_held") is False
        and payload.get("model_version") == VERSION
        and gate.get("model_version") == VERSION
        and gate.get("market") == "ML"
        and gate.get("qualified") is True
        and payload.get("base_date") == now.astimezone(ET).date().isoformat()
    )
    remaining = 300
    used = set()
    pairs = [(g, e) for g in payload["games"] for e in g.get("market_evals", ())]
    for game, ev in sorted(pairs, key=lambda pair: float(pair[1].get("ev_roi") or 0), reverse=True):
        eligible = (
            enabled and ev["market"] == "ML" and game.get("football_date") == payload["base_date"]
        )
        reasons = master_market_rejections(
            game,
            ev,
            inputs_as_of_utc=now.isoformat(),
            promotion_status="promoted" if eligible else "shadow",
        )
        ev.update(
            execution_rejections=reasons, actionable=False, stake_units=0.0, quarter_kelly=0.0
        )
        if reasons:
            continue
        try:
            price = float(ev["best_price"])
            p = float(ev["model_prob"])
            profit = price / 100 if price > 0 else -100 / price
            roi = p * (1 + profit) - 1
            if not (
                isfinite(price)
                and abs(price) >= 100
                and 0 < p < 1
                and roi >= 0.03
                and p - 1 / (1 + profit) >= 0.02
                and 0 < float(ev["consensus_fair_prob"]) < 1
                and ev["n_books"] >= 2
                and ev["best_book"]
                and ev["quote_source"]
                and ev["side"] in ("HOME", "AWAY")
                and game["game_id"]
                and ev["grok_rules"]
                and 0 <= (now - instant(ev["quote_captured_utc"])).total_seconds() <= 7200
                and now < instant(game["kickoff_utc"])
            ):
                raise ValueError
        except (ValueError, TypeError, KeyError, ZeroDivisionError):
            reasons.append("Invalid price, source, kickoff or supporting evidence")
            continue
        cents = min(100, remaining, floor(2500 * roi / profit))
        if game["game_id"] in used or cents <= 0:
            reasons.append("Portfolio limit")
            continue
        used.add(game["game_id"])
        remaining -= cents
        ev.update(actionable=True, stake_units=cents / 100, quarter_kelly=roi / profit / 4)
    payload["stamp"] = (
        "PROMOTED — verified Master V2 moneylines only"
        if enabled
        else "UNPROMOTED - shadow output, not decision-grade"
    )
