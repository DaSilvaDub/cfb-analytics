import sqlite3

from cfb_analytics.features.over_confidence import build_over_confidence_board

con = sqlite3.connect("data/cfb.sqlite3")
board = build_over_confidence_board(con, "2026-10-10")

print("Top 25 picks on 2026-10-10:")
for p in board[:25]:
    flags_str = ", ".join(p.flags)
    print(
        f"{p.rank:>2} | {p.tier:<6} | P: {p.over_prob:.1%} | Conf: "
        f"{p.confidence:.1f} | {p.market:<20} | {p.pick:<24} | Line: "
        f"{p.line:<5} | Proj: {p.projected:<5} | Kickoff: {p.kickoff_et} | "
        f"{flags_str}"
    )
