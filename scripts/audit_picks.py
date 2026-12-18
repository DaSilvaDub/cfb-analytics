import sqlite3

con = sqlite3.connect("data/cfb.sqlite3")
cur = con.cursor()


def get_team_stats(school_name):
    cur.execute(
        """
        SELECT t.school,
               AVG(b.rushing_yards) as rush_off,
               AVG(b.net_passing_yards) as pass_off,
               COUNT(b.game_id) as gms
        FROM team_game_box b
        JOIN teams t ON t.team_id = b.team_id
        WHERE t.school = ?
    """,
        (school_name,),
    )
    off_row = cur.fetchone()

    cur.execute(
        """
        SELECT AVG(opp_box.rushing_yards) as rush_def,
               AVG(opp_box.net_passing_yards) as pass_def
        FROM team_game_box opp_box
        JOIN games g ON g.game_id = opp_box.game_id
        JOIN teams t ON (t.team_id = g.home_team_id OR t.team_id = g.away_team_id)
        WHERE t.school = ? AND opp_box.team_id != (SELECT team_id FROM teams WHERE school = ?)
    """,
        (school_name, school_name),
    )
    def_row = cur.fetchone()
    return {
        "school": school_name,
        "rush_off": off_row[1] or 0.0,
        "pass_off": off_row[2] or 0.0,
        "rush_def": def_row[0] or 0.0,
        "pass_def": def_row[1] or 0.0,
        "gms": off_row[3],
    }


candidates = [
    ("Vanderbilt", "Ole Miss", "VAN rush", "OVER 105.5"),
    ("Georgia", "Alabama", "UGA rec", "OVER 221.5"),
    ("USC", "Penn State", "USC rush", "OVER 127.5"),
    ("Maryland", "Ohio State", "MD rec", "OVER 187.5"),
    ("UCLA", "Oregon", "UCLA rec", "OVER 187.5"),
    ("West Virginia", "Arizona", "WVU rec", "OVER 167.5"),
    ("Stanford", "Notre Dame", "STAN rec", "OVER 153.5"),
    ("Penn State", "USC", "PSU rec", "OVER 241.5"),
    ("UCF", "Oklahoma State", "UCF rush", "OVER 136.5"),
    ("Arizona", "West Virginia", "ARIZ rush", "OVER 155.5"),
    ("Ole Miss", "Vanderbilt", "MISS rush", "OVER 142.5"),
]

print("==========================================================================================")
print("AUDITING HARDRock CANDIDATES: OFFENSE OUTPUT vs OPPONENT DEFENSE BLEED")
print("==========================================================================================")
for off, opp, pick, line in candidates:
    s_off = get_team_stats(off)
    s_opp = get_team_stats(opp)
    print(f"\n[{pick} {line}] Matchup: {off} vs {opp}")
    print(
        f"  {off} Offense: {s_off['rush_off']:.1f} Rush YPG | "
        f"{s_off['pass_off']:.1f} Pass YPG ({s_off['gms']} games)"
    )
    print(
        f"  {opp} Defense Allows: {s_opp['rush_def']:.1f} Rush YPG | "
        f"{s_opp['pass_def']:.1f} Pass YPG"
    )
