def american_to_decimal(odds):
    if odds < 0:
        return 1.0 + (100.0 / (-odds))
    return 1.0 + (odds / 100.0)


def calc_buy_to(model_prob, min_ev=0.03):
    req_dec = (1.0 + min_ev) / model_prob
    if req_dec <= 1.0:
        return "-10000"
    if req_dec < 2.0:
        # Negative American odds
        american = -(100.0 / (req_dec - 1.0))
        return f"{int(round(american)):+d}"
    else:
        # Positive American odds
        american = 100.0 * (req_dec - 1.0)
        return f"{int(round(american)):+d}"


bets = [
    {
        "name": "UTEP +20.5",
        "market": "SPREAD",
        "odds": 115,
        "book": "NOVIG",
        "prob": 0.604,
        "matchup": "UTEP @ Air Force",
        "date": "2026-11-20",
    },
    {
        "name": "Michigan State +13.5",
        "market": "SPREAD",
        "odds": -100,
        "book": "NOVIG",
        "prob": 0.611,
        "matchup": "Oregon @ Michigan State",
        "date": "2026-11-20",
    },
    {
        "name": "Eastern Michigan +14.5",
        "market": "SPREAD",
        "odds": -108,
        "book": "PROPHETX",
        "prob": 0.594,
        "matchup": "Eastern Michigan @ Western Michigan",
        "date": "2026-11-17",
    },
    {
        "name": "Kent State +8.5",
        "market": "SPREAD",
        "odds": -108,
        "book": "CAESARS",
        "prob": 0.590,
        "matchup": "Miami (OH) @ Kent State",
        "date": "2026-11-17",
    },
    {
        "name": "Rice @ Temple OVER 48.5",
        "market": "TOTAL",
        "odds": -103,
        "book": "KALSHI",
        "prob": 0.576,
        "matchup": "Rice @ Temple",
        "date": "2026-11-19",
    },
    {
        "name": "Iowa State +1.5",
        "market": "SPREAD",
        "odds": 104,
        "book": "NOVIG",
        "prob": 0.534,
        "matchup": "Iowa State @ UCF",
        "date": "2026-11-20",
    },
    # Reserves
    {
        "name": "UTEP ML",
        "market": "ML",
        "odds": 1200,
        "book": "FANATICS",
        "prob": 0.116,
        "matchup": "UTEP @ Air Force",
        "date": "2026-11-20",
    },
    {
        "name": "Michigan State ML",
        "market": "ML",
        "odds": 456,
        "book": "UNDERDOG",
        "prob": 0.262,
        "matchup": "Oregon @ Michigan State",
        "date": "2026-11-20",
    },
    {
        "name": "Eastern Michigan ML",
        "market": "ML",
        "odds": 525,
        "book": "BETMGM",
        "prob": 0.219,
        "matchup": "Eastern Michigan @ Western Michigan",
        "date": "2026-11-17",
    },
    {
        "name": "Kent State ML",
        "market": "ML",
        "odds": 270,
        "book": "FANATICS",
        "prob": 0.368,
        "matchup": "Miami (OH) @ Kent State",
        "date": "2026-11-17",
    },
    {
        "name": "Ball State ML",
        "market": "ML",
        "odds": 335,
        "book": "PROPHETX",
        "prob": 0.257,
        "matchup": "Ball State @ Ohio",
        "date": "2026-11-17",
    },
]

for b in bets:
    buy_to = calc_buy_to(b["prob"])
    dec = american_to_decimal(b["odds"])
    ev = (b["prob"] * dec) - 1.0
    be = 1.0 / dec
    print(
        f"{b['name']} ({b['odds']:+d} {b['book']}) | Prob: "
        f"{b['prob'] * 100:.1f}% | BE: {be * 100:.1f}% | Edge: "
        f"{(b['prob'] - be) * 100:+.2f}pp | EV: {ev * 100:+.2f}% | Buy-To: "
        f"{buy_to}"
    )
