"""Shadow capture of the Outlier feeds the NCAAF pipeline did not read.

Popular, EV+, Arbitrage, event insights and event matchup are fetched once per daily
run and joined onto each slate game. The result is written beside the slate report and is
**recorded, not applied**: nothing here reaches a model, the ranked OVER board, the
governance gate or any stake. A calibration decision, not this module, would promote a field.

Shapes verified live against NCAAFB on 2026-11-29:

* EV+ and Arbitrage carry every league in one list, so the client filters to NCAAFB. For
  NCAAFB the EV+ rows are game lines only (spread, moneyline, total).
* EV+ rows and insight rows share a join key of (eventId, marketType, proposition, position,
  line). EV+ gives the line as ``lineLabel`` ("40.5"), insights as a number ``line`` and a
  signed ``lineLabel`` ("+14.5"); ``line_of`` reads both.
* Popular answered with no bets for NCAAFB (it lists player props, which this repo never
  publishes), so it is captured and reported EMPTY rather than assumed.
* Player-prop insights are counted and dropped: ``AGENTS.md`` invariant 6 prohibits player
  props, and a shadow signal must not become a side door for them.

Every feed is fetched under its own guard. One feed failing, or a client lacking a fetcher,
reads as ``FAILED`` for that feed and never blocks the daily run.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cfb_analytics.utils import utc_now_iso

SHADOW_VERSION = 1
# Reference book and weight the Outlier app uses on its EV+ page (a single sharp book).
REFERENCE_BOOKS = ("PS3838",)
REFERENCE_WEIGHTS = (50,)
SHADOW_MARKET_TYPES = frozenset({"GAMELINE", "TEAM_PROP"})
FEEDS = ("popular", "ev", "arbitrage", "insights", "matchup")


@dataclass(frozen=True)
class FeedReceipt:
    feed: str
    status: str  # OK | EMPTY | FAILED
    rows: int = 0
    detail: str = ""


@dataclass
class FeedCapture:
    captured_utc: str
    receipts: list[FeedReceipt] = field(default_factory=list)
    popular: dict[str, dict[str, Any]] = field(default_factory=dict)
    ev: dict[str, dict[str, Any]] = field(default_factory=dict)
    arbitrage: list[dict[str, Any]] = field(default_factory=list)
    insights: list[dict[str, Any]] = field(default_factory=list)
    matchup: dict[str, dict[str, Any]] = field(default_factory=dict)


def line_of(row: Mapping[str, Any]) -> float | None:
    """The line on an EV+ or insight row, or ``None`` for a moneyline or a missing line."""
    for key in ("line", "lineLabel"):
        raw = row.get(key)
        if raw is None or raw == "":
            continue
        try:
            return float(str(raw).strip().lstrip("+"))
        except ValueError:
            continue
    return None


def _shin(row: Mapping[str, Any]) -> Mapping[str, Any]:
    calculated = row.get("calculatedEV")
    shin = calculated.get("SHIN") if isinstance(calculated, Mapping) else None
    return shin if isinstance(shin, Mapping) else {}


def _shin_ev(row: Mapping[str, Any]) -> float:
    ev = _shin(row).get("ev")
    return float(ev) if isinstance(ev, int | float) else float("-inf")


def _index_ev(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """One record per outcome: the best SHIN-EV offer, plus how many offers there were.

    EV+ lists one row per bettable book, so keeping the last row would report a worse offer
    than the best one on the page.
    """
    best_rows: dict[str, dict[str, Any]] = {}
    counts: dict[str, int] = {}
    for row in rows:
        outcome = str(row.get("outcomeId") or "")
        if not outcome:
            continue
        counts[outcome] = counts.get(outcome, 0) + 1
        # Compare raw rows: the summary record built below has no ``calculatedEV``.
        if outcome not in best_rows or _shin_ev(row) > _shin_ev(best_rows[outcome]):
            best_rows[outcome] = row
    best: dict[str, dict[str, Any]] = {}
    for outcome, row in best_rows.items():
        shin = _shin(row)
        odds = row.get("odds")
        best[outcome] = {
            "outcome_id": outcome,
            "event_id": row.get("eventId"),
            "market_type": row.get("marketType"),
            "proposition": row.get("proposition"),
            "position": row.get("position"),
            "line": line_of(row),
            "shin_ev": shin.get("ev"),
            "shin_kelly": shin.get("kelly"),
            "fair_american": (shin.get("noVigOdds") or {}).get("american"),
            "bet_american": odds.get("american") if isinstance(odds, Mapping) else None,
            "vig": row.get("vig"),
            "n_offers": 0,
        }
    for outcome, record in best.items():
        record["n_offers"] = counts[outcome]
    return best


def _guard(
    feed: str, capture: FeedCapture, call: Callable[[], tuple[int, str]]
) -> None:
    """Run one feed; a failure becomes a FAILED receipt, never an exception."""
    try:
        rows, detail = call()
    except Exception as exc:  # noqa: BLE001 - a feed outage must not block the run
        capture.receipts.append(FeedReceipt(feed, "FAILED", detail=f"{type(exc).__name__}"))
        return
    capture.receipts.append(FeedReceipt(feed, "OK" if rows else "EMPTY", rows, detail))


def fetch_outlier_feeds(client: Any, event_ids: list[str]) -> FeedCapture:
    """Fetch every feed under its own guard and index the rows for the join."""
    capture = FeedCapture(captured_utc=utc_now_iso())

    def popular() -> tuple[int, str]:
        payload = client.fetch_popular_bets()
        bets = (payload.get("content") or {}).get("bets") or []
        capture.popular = {
            str(b["outcomeId"]): b for b in bets if isinstance(b, dict) and b.get("outcomeId")
        }
        return len(capture.popular), ""

    def ev() -> tuple[int, str]:
        payload = client.fetch_positive_ev(
            req_books=list(REFERENCE_BOOKS), weights=list(REFERENCE_WEIGHTS), min_books=1
        )
        rows = [r for r in payload.get("opportunities") or [] if isinstance(r, dict)]
        capture.ev = _index_ev(rows)
        return len(rows), ""

    def arbitrage() -> tuple[int, str]:
        payload = client.fetch_arbitrage()
        capture.arbitrage = [r for r in payload.get("opportunities") or [] if isinstance(r, dict)]
        return len(capture.arbitrage), ""

    def insights() -> tuple[int, str]:
        for event_id in event_ids:
            capture.insights.extend(client.fetch_event_insights(event_id))
        return len(capture.insights), ""

    def matchup() -> tuple[int, str]:
        for event_id in event_ids:
            payload = client.fetch_event_matchup(event_id)
            if payload:
                capture.matchup[event_id] = payload
        return len(capture.matchup), ""

    for name, call in (
        ("popular", popular),
        ("ev", ev),
        ("arbitrage", arbitrage),
        ("insights", insights),
        ("matchup", matchup),
    ):
        _guard(name, capture, call)
    return capture


def _line_key(row: Mapping[str, Any]) -> tuple[str, str, float | None]:
    return (
        str(row.get("proposition") or "").upper(),
        str(row.get("position") or "").upper(),
        line_of(row),
    )


def build_slate_shadow(
    capture: FeedCapture,
    game_ids: Mapping[str, str],
    *,
    slate_date: str,
    unresolved_events: Sequence[str] = (),
) -> dict[str, Any]:
    """Join the capture onto the slate's resolved games; the report-side artifact.

    ``game_ids`` maps an Outlier event id on this slate to the canonical ``cfbd:<id>``.
    ``unresolved_events`` are slate events that did not resolve; they are listed in the audit
    and never guessed at. League-wide rows for other slates are counted, not joined.
    """
    audit: dict[str, Any] = {
        "unresolved_events": sorted(unresolved_events),
        "player_insights_dropped": 0,
        "ev_rows_not_on_slate": 0,
        "arbitrage_legs_unjoined": 0,
    }
    games: dict[str, dict[str, Any]] = {
        event_id: {
            "game_id": canonical,
            "outlier_event_id": event_id,
            "matchup": capture.matchup.get(event_id),
            "lines": {},
        }
        for event_id, canonical in sorted(game_ids.items())
    }

    def slot(event_id: str, row: Mapping[str, Any]) -> dict[str, Any] | None:
        game = games.get(event_id)
        if game is None:
            return None
        key = _line_key(row)
        entry: dict[str, Any] = game["lines"].setdefault(
            key,
            {"proposition": key[0], "position": key[1], "line": key[2],
             "ev": None, "insight": None, "arbitrage": None, "popular": None},
        )
        return entry

    for record in capture.ev.values():
        ev_slot = slot(str(record.get("event_id") or ""), record)
        if ev_slot is None:
            audit["ev_rows_not_on_slate"] += 1
        else:
            ev_slot["ev"] = record
    for insight in capture.insights:
        if str(insight.get("marketType") or "").upper() not in SHADOW_MARKET_TYPES:
            audit["player_insights_dropped"] += 1
            continue
        insight_slot = slot(str(insight.get("eventId") or ""), insight)
        if insight_slot is not None:
            insight_slot["insight"] = {
                "text": insight.get("text"),
                "hit_rate": insight.get("hitRate"),
                "last_n": len(insight.get("lastN") or []),
                "split_types": [s.get("splitType") for s in insight.get("splits") or []],
            }
    for arb in capture.arbitrage:
        for leg in arb.get("bets") or []:
            leg_ev = capture.ev.get(str(leg.get("outcomeId") or ""))
            arb_slot = slot(str(arb.get("eventId") or ""), leg_ev) if leg_ev else None
            if arb_slot is None:
                # A leg whose outcome is not in the EV+ list has no line key to join on.
                audit["arbitrage_legs_unjoined"] += 1
            else:
                arb_slot["arbitrage"] = {"percent": arb.get("percent"), "id": arb.get("id")}
    for outcome_id, bet in capture.popular.items():
        pop_ev = capture.ev.get(outcome_id)
        if pop_ev is not None:
            pop_slot = slot(str(pop_ev.get("event_id") or ""), pop_ev)
            if pop_slot is not None:
                pop_slot["popular"] = {"unique_users": bet.get("uniqueUsers")}

    out_games = []
    for game in games.values():
        out_games.append({**game, "lines": sorted(
            game["lines"].values(),
            key=lambda e: (e["proposition"], e["position"], e["line"] is None, e["line"] or 0.0),
        )})
    return {
        "shadow_version": SHADOW_VERSION,
        "applied": False,
        "slate_date": slate_date,
        "captured_utc": capture.captured_utc,
        "receipts": [r.__dict__ for r in capture.receipts],
        "audit": audit,
        "games": out_games,
    }



def resolve_slate_game_ids(
    conn: Any, events: list[dict[str, Any]], slate_date: str
) -> tuple[dict[str, str], list[str]]:
    """Outlier event id -> canonical game id for one US Eastern slate, plus unresolved ids.

    Uses the same parse and resolver as ``outlier_ingest.ingest_slate`` so a game gets one
    identity however it is reached; Outlier writes no games or teams of its own.
    """
    from cfb_analytics.errors import SchemaError
    from cfb_analytics.ingest.identity import CanonicalResolver
    from cfb_analytics.sources.outlier import parse_event

    resolver = CanonicalResolver(conn)
    resolved: dict[str, str] = {}
    unresolved: list[str] = []
    for event in events:
        try:
            record = parse_event(event)
        except SchemaError:
            continue
        if record["football_date"] != slate_date:
            continue
        resolution = resolver.event(record)
        if resolution.game_id is None:
            unresolved.append(str(record["game_id"]))
        else:
            resolved[str(record["game_id"])] = resolution.game_id
    return resolved, unresolved


def write_history_snapshot(report_dir: Path, shadow: Mapping[str, Any], text: str) -> Path:
    """Keep one immutable file per capture under ``outlier-feeds-history/``.

    The ``<slate>-outlier-feeds.json`` file is overwritten by every run, so on its own it
    leaves a calibration nothing to read. A snapshot is never rewritten; a same-second capture
    gets the next sequence number rather than replacing an earlier one.
    """
    directory = report_dir / "outlier-feeds-history"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = re.sub(r"[^0-9A-Za-z]+", "", str(shadow.get("captured_utc") or "unknown"))
    base = f"{shadow.get('slate_date')}-{stamp}"
    # Always numbered, so names sort chronologically even for same-second captures.
    counter = 0
    path = directory / f"{base}-{counter:02d}.json"
    while path.exists():
        counter += 1
        path = directory / f"{base}-{counter:02d}.json"
    path.write_text(text, encoding="utf-8")
    return path
