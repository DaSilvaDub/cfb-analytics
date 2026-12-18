import sqlite3

import cfb_analytics.features.over_confidence as oc

con = sqlite3.connect("data/cfb.sqlite3")
con.row_factory = sqlite3.Row

inputs = oc.load_team_props_inputs_for_slate(con, "2026-10-09")
w_in = inputs.get("cfbd:264")
print("\nWashington offensive inputs:")
if w_in:
    print("expected_rushing_attempts:", w_in.expected_rushing_attempts)
    print("yards_before_contact:", w_in.yards_before_contact)
    print("yards_after_contact:", w_in.yards_after_contact)
    rush_id, rec_id = oc._project(w_in)
    print("Washington raw projected rushing (rush_id):", rush_id)
    opp_allowed = 102.2
    blended = oc.matchup_project(rush_id, opp_allowed)
    print(f"Blended with Iowa allowed ({opp_allowed}): {blended}")
    line = 97.5
    prob = oc.calibrated_over_prob("team_rushing_yards", blended, line, posted=True)
    print(f"Posted line: {line}, P(Over): {prob}")
