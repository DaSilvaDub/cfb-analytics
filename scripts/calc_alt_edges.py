import math


def norm_cdf(x, loc=0.0, scale=1.0):
    return 0.5 * (1.0 + math.erf((x - loc) / (scale * math.sqrt(2.0))))


# Arizona Total Offense vs 382.5
ariz_tot = [520, 327, 441, 447, 522, 482, 477]
proj_mean_tot = 445.0
proj_sd_tot = 68.0
prob_ariz_tot_over_382 = 1.0 - norm_cdf(382.5, loc=proj_mean_tot, scale=proj_sd_tot)

# Game Receiving / Passing Yards vs 487.5
proj_mean_rec = 529.2
proj_sd_rec = 65.0
prob_game_rec_over_487 = 1.0 - norm_cdf(487.5, loc=proj_mean_rec, scale=proj_sd_rec)

be = 115.0 / (115.0 + 100.0)
print(
    f"Arizona Total Offense > 382.5: Mean={proj_mean_tot}, SD={proj_sd_tot}, "
    f"Prob={prob_ariz_tot_over_382:.4f} ({prob_ariz_tot_over_382 * 100:.2f}%)"
)
print(
    f"Game Receiving Yards > 487.5: Mean={proj_mean_rec}, SD={proj_sd_rec}, "
    f"Prob={prob_game_rec_over_487:.4f} ({prob_game_rec_over_487 * 100:.2f}%)"
)
print(f"Break-even at -115: {be:.4f}")
print(f"Edge on Arizona Offense: {(prob_ariz_tot_over_382 - be) * 100:.2f}%")
print(f"Edge on Game Receiving: {(prob_game_rec_over_487 - be) * 100:.2f}%")

# Also EV
ev_tot = prob_ariz_tot_over_382 * (100.0 / 115.0) - (1.0 - prob_ariz_tot_over_382)
ev_rec = prob_game_rec_over_487 * (100.0 / 115.0) - (1.0 - prob_game_rec_over_487)
print(f"EV ROI Arizona Offense: {ev_tot * 100:.2f}%")
print(f"EV ROI Game Receiving: {ev_rec * 100:.2f}%")
