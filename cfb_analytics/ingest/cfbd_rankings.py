"""Ingest the weekly AP poll into ``team_polls``."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

from cfb_analytics.errors import SchemaError
from cfb_analytics.features.ranked_slate import _is_ap_poll
from cfb_analytics.ingest import store
from cfb_analytics.ingest.cfbd_fundamentals import _name_key
from cfb_analytics.sources.cfbd import CFBDClient, parse_rankings
from cfb_analytics.utils import utc_now_iso


@dataclass(frozen=True)
class RankingsSummary:
    weeks: int
    rows: int
    unresolved: int
    unresolved_names: tuple[str, ...] = ()

    def as_text(self) -> str:
        unresolved = f"{self.unresolved} names did not resolve"
        if self.unresolved_names:
            unresolved += " (" + ", ".join(self.unresolved_names) + ")"
        return (
            f"CFBD rankings wrote {self.rows} poll ranks across {self.weeks} week(s); "
            f"{unresolved}."
        )


def _team_name_index(conn: sqlite3.Connection) -> dict[str, str]:
    # Legacy Outlier rows share names with CFBD teams but are not canonical
    # identities. They must not make the CFBD source's own names ambiguous.
    rows = conn.execute(
        """SELECT team_id, school, alias, market FROM teams
           WHERE cfbd_id IS NOT NULL AND team_id = 'cfbd:' || cfbd_id"""
    ).fetchall()
    resolved: dict[str, str] = {}
    ambiguous: set[str] = set()
    for row in rows:
        team_id = str(row["team_id"])
        for name in (row["school"], row["alias"], row["market"]):
            key = _name_key(name)
            if not key:
                continue
            prior = resolved.get(key)
            if prior is not None and prior != team_id:
                ambiguous.add(key)
            else:
                resolved[key] = team_id
    for key in ambiguous:
        resolved.pop(key, None)
    aliases = conn.execute(
        """SELECT a.team_id, a.alias FROM team_aliases a
           JOIN teams t ON t.team_id = a.team_id
           WHERE t.cfbd_id IS NOT NULL AND t.team_id = 'cfbd:' || t.cfbd_id"""
    ).fetchall()
    for row in aliases:
        key = _name_key(row["alias"])
        if not key or key in ambiguous:
            continue
        prior = resolved.get(key)
        team_id = str(row["team_id"])
        if prior is not None and prior != team_id:
            resolved.pop(key, None)
            ambiguous.add(key)
        else:
            resolved[key] = team_id
    return resolved


def ingest_rankings(
    conn: sqlite3.Connection,
    client: CFBDClient,
    year: int,
    *,
    week: int | None = None,
    season_type: str = "regular",
) -> RankingsSummary:
    payload = client.fetch_rankings(year, week=week, season_type=season_type)
    as_of = utc_now_iso()
    resolver = _team_name_index(conn)
    written = 0
    unresolved_names: list[str] = []
    weeks: set[int] = set()
    with store.RunRecorder(conn, "backfill-rankings") as run:
        run.record_health("cfbd", "/rankings", ok=True, rows=len(payload))
        batch: list[dict[str, Any]] = []
        for raw in payload:
            for parsed in parse_rankings(raw, as_of_utc=as_of):
                # The OVER board reads AP only. Other polls are not stored, and
                # an unresolved name on them must not fail the rankings stage.
                if not _is_ap_poll(str(parsed["poll"])):
                    continue
                name = str(parsed.get("team_name") or "")
                team_id = resolver.get(_name_key(parsed.pop("team_name")))
                if team_id is None:
                    unresolved_names.append(name)
                    continue
                weeks.add(int(parsed["week"]))
                batch.append({**parsed, "team_id": team_id})
        written = store.insert_team_polls(conn, batch)
        run.add_rows(written)
    if week is not None and payload and not weeks:
        raise SchemaError(f"CFBD rankings for {year} week {week} resolved zero teams")
    conn.commit()
    return RankingsSummary(
        weeks=len(weeks),
        rows=written,
        unresolved=len(unresolved_names),
        unresolved_names=tuple(unresolved_names),
    )
