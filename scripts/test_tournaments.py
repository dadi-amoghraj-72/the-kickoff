"""Offline tests for the 30 Nov 2026 batch: the weekly NHL standings, the CONMEBOL qualifying table, Rugby World Cup and Cricket World Cup tournament mode, the IPL and
WPL caps from our own tally, league table places beside team names, and the Grand Slam and F1 season closing notes. Run: python3 scripts/test_tournaments.py"""
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import cricket, cricket_wc, f1, international, ipl, nhl, rwc, tennis  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
results = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {detail}"))
    results.append(ok)


def load(name):
    return json.loads((FIX / name).read_text())


def text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


# ---- NHL standings ----
nh = load("nhl_standings.json")
pic = nhl.picture(nh)
check("NHL: two conferences, each two divisions of three and a wild-card list", len(pic) == 2 and all(len(t) == 2 and all(len(g) == 3 for _, g in t) for _, t, _ in pic)
      and all(len(w) == 10 for _, _, w in pic), [(c, [len(g) for _, g in t], len(w)) for c, t, w in pic])
codes = {x["team"] for _, t, w in pic for _, g in t for x in g} | {x["team"] for _, _, w in pic for x in w}
check("NHL: ESPN's two-letter codes made three (NJD, TBL, SJS, LAK)", {"NJD", "TBL", "SJS", "LAK"} <= codes and not codes & {"NJ", "TB", "SJ", "LA"}, sorted(codes))
east = next(p for p in pic if p[0] == "Eastern Conference")
check("NHL: the wild card is the rest of the conference in seed order", [x["seed"] for x in east[2]] == sorted(x["seed"] for x in east[2]))
sh = nhl.standings_html(nh)
check("NHL: one table per conference, three gold sub-rows each, the cut line under the second wild card", sh.count('class="tt"') == 2 and sh.count('class="grp"') == 6
      and sh.count('class="nhcut"') == 2 and "Wild Card" in sh, sh[:200])
check("NHL: full team names, a long one city above nickname ('Columbus<br>Blue Jackets'), a short one never broken", "Columbus<br>Blue Jackets" in sh and "Boston\u00a0Bruins" in sh)
check("NHL: a feed of the wrong shape gives no table", nhl.standings_html({"children": [{}]}) == "")


class Src:
    calls = 0

    def leaders(self, *a):
        raise RuntimeError

    def standings(self):
        return nh


got = nhl.run(None, date(2026, 12, 5), {}, Src())
check("NHL: on a Saturday with every leader stat down, the standings still come", "Eastern Conference" in got["html"] and got["stats"]["standings"])

# ---- CONMEBOL ----
cm = international.qualifying_table("CONMEBOL qualifying table", load("conmebol_standings.json"))
check("CONMEBOL: ten sides, six blue (qualify) and one lilac (play-off), a legend from ESPN's notes", cm.count("<tr") == 2 + 10 and cm.count('tr class="z-blue"') == 6
      and cm.count('tr class="z-lilac"') == 1 and "Qualifies for World Cup" in cm and "Inter-confederation playoffs" in cm, text(cm)[:300])
check("CONMEBOL: Argentina top with 38 points, W D L shown", "1 Argentina 18 12 2 4 +21 38" in text(cm), text(cm)[:200])
check("CONMEBOL: two groups (not a league) give nothing", international.qualifying_table("x", {"children": [{"standings": {"entries": [{}]}}] * 2}) == "")

# ---- Rugby World Cup ----
s23, k23 = load("rwc2023_standings.json"), load("rwc2023_knockouts.json")
pools = rwc.pools(s23)
check("RWC: 2023's four pools of five, France top of Pool A on 18 points", sorted(pools) == list("ABCD") and pools["A"][0]["team"] == "France" and pools["A"][0]["pts"] == 18)
ko = rwc.bracket(2023, rwc._games(k23), pools)
qf = dict(ko)["Quarter-finals"]
check("RWC: the quarter-finals filled from the pools and ESPN's scores (Wales 17–29 Argentina, France 28–29 South Africa)",
      [(s["one"], s["score"], s["two"]) for s in qf] == [("Wales", "17–29", "Argentina"), ("Ireland", "24–28", "New Zealand"), ("England", "30–24", "Fiji"), ("France", "28–29", "South Africa")], qf)
fin = dict(ko)["Final"][0]
check("RWC: the final, South Africa the winner", fin["winner"] == "South Africa" and fin["score"] == "11–12" and fin["one"] == "New Zealand")
bh = rwc.bracket_html(ko, utc(2023, 10, 30))
check("RWC: the dates written out ('14 Oct')", "14 Oct" in bh and "29 Oct" in bh)
plays = {"items": [{"type": {"text": "try"}, "clock": {"displayValue": "58'"}, "participants": [{"athlete": {"$ref": "x/athletes/1?l"}}]},
                   {"type": {"text": "penalty goal"}, "clock": {"displayValue": "3'"}, "participants": [{"athlete": {"$ref": "x/athletes/2?l"}}]},
                   {"type": {"text": "penalty goal"}, "clock": {"displayValue": "13'"}, "participants": [{"athlete": {"$ref": "x/athletes/2?l"}}]},
                   {"type": {"text": "red card"}, "clock": {"displayValue": "27'"}, "participants": [{"athlete": {"$ref": "x/athletes/3?l"}}]},
                   {"type": {"text": "player substituted"}, "clock": {"displayValue": "4'"}, "participants": [{"athlete": {"$ref": "x/athletes/1?l"}}]}]}
summ = {"rosters": [{"team": {"displayName": "New Zealand"}, "roster": [{"athlete": {"id": 1, "displayName": "Beauden Barrett"}}, {"athlete": {"id": 3, "displayName": "Sam Cane"}}]},
                    {"team": {"displayName": "South Africa"}, "roster": [{"athlete": {"id": 2, "displayName": "Handre Pollard"}}]}]}
det = rwc.match_detail(summ, plays)
check("RWC box: tries, kicks grouped per player with their minutes, cards; substitutions left out",
      det == {"New Zealand": [["Try", "Beauden Barrett", ["58'"], ""], ["Red", "Sam Cane", ["27'"], "rc"]], "South Africa": [["Pen", "Handre Pollard", ["3'", "13'"], ""]]}, det)
dh = rwc.detail_html(det, "New Zealand", "South Africa")
check("RWC box: each side under its name, the red card in red", dh.index("New Zealand") < dh.index("South Africa") and 'class="rc">Sam Cane' in dh and "3&#x27; 13&#x27;" in dh, dh)
check("RWC: knockouts as one table per round, the winners gold, nothing faded when all is played", bh.count('class="tt"') == 4 and bh.count('class="rwwin"') == 8 and "rwfade" not in bh)
mid = rwc.bracket(2023, rwc._games(k23[:2]), pools)
mh = rwc.bracket_html(mid, utc(2023, 10, 15))
check("RWC: mid-knockouts, the next game bright with its SGT time, later ones faded, the semi-finals still 'Winner QF 1'", "rwfade" in mh and "Winner QF 3" in mh and "11pm" in mh, text(mh)[:300])
s27 = load("rwc2027_standings.json")
check("RWC 2027: ESPN lists Pools A to D only so far (E and F are named as missing)", rwc.missing_pools(2027, s27) == ["E", "F"], rwc.missing_pools(2027, s27))
b27 = rwc.block(2027, s27, [], utc(2026, 11, 30), force_all=True)
check("RWC 2027: before a ball, the knockouts show the whole structure with placeholders (1st Pool A v 3rd Pool C/E/F), all faded but the first",
      "3rd Pool C/E/F" in b27 and "Winner SF 1" in b27 and b27.count("rwfade") == 15, b27.count("rwfade"))
check("RWC: the tournament is on from two days before the start to the end", rwc.season_of(date(2027, 9, 29)) == 2027 and rwc.season_of(date(2027, 9, 28)) is None and rwc.season_of(date(2026, 11, 30)) is None)
full = {"A": [{"team": t, "p": 3, "w": 0, "l": 0, "d": 0, "pd": pd, "pts": pts, "pf": 50} for t, pts, pd in (("NZ", 15, 90), ("AUS", 10, 30), ("CHI", 5, -40), ("HKG", 0, -80))]}
for letter, (pts, pd) in zip("BCDEF", ((6, -10), (5, 5), (5, -20), (4, 0), (1, -60))):
    full[letter] = [dict(full["A"][0], team=f"{letter}1"), dict(full["A"][1], team=f"{letter}2"), {"team": f"{letter}3", "p": 3, "pts": pts, "pd": pd, "pf": 40, "w": 1, "l": 2, "d": 0}, dict(full["A"][3], team=f"{letter}4")]
th = rwc.thirds(full)
check("RWC: the third-placed teams by points, then points difference (C3, D3 and Chile on 5: +5, -20, -40)", [x["team"] for x in th][:4] == ["B3", "C3", "D3", "CHI"], [x["team"] for x in th])
check("RWC: the best four of six marked to go through", rwc.thirds_html(full, 4).count('tr class="z-blue"') == 4)

# ---- Cricket World Cup ----
st = load("t20wc_standings.json")
gs = cricket_wc.groups(st)
check("CWC: every stage is a group, the latest first (Super Eights, then Groups A to D)", [g[0] for g in gs][:2] == ["Super Eights, Group 1", "Super Eights, Group 2"] and len(gs) == 6, [g[0] for g in gs])
check("CWC: a side brings the latest stage it has played in", [g[0] for g in cricket_wc.groups_for(gs, ["India"])] == ["Super Eights, Group 1"])
check("CWC: ESPN's qualified sides are blue", cricket_wc.group_html(*gs[0]).count('tr class="z-blue"') == 2)
kb = cricket_wc.bracket("t20-2026", cricket_wc.games(load("t20wc_knockouts.json")), gs)
fn = dict(kb)["Final"][0]
check("CWC: the final, winner first: India · 96 runs · New Zealand", (fn["one"], fn["margin"], fn["two"]) == ("India", "96 runs", "New Zealand"), fn)
sf = dict(kb)["Semi-finals"]
check("CWC: the semi-finals' margins (9 wkts, 7 runs)", [s["margin"] for s in sf] == ["9 wkts", "7 runs"], [s["margin"] for s in sf])
check("CWC: the World Cup proper has its own label; a qualifier does not",
      cricket.classify({"name": "India vs New Zealand, Final, ICC Men's T20 World Cup", "teams": ["India", "New Zealand"], "matchType": "t20"})["label"] == "T20 World Cup"
      and cricket.classify({"name": "India vs Australia, 1st Match, ICC Men's Cricket World Cup", "teams": ["India", "Australia"], "matchType": "odi"})["label"] == "World Cup"
      and cricket.classify({"name": "Scotland vs Oman, ICC Men's Cricket World Cup League 2", "teams": ["Scotland", "Oman"], "matchType": "odi"}).get("kind") is None)
check("CWC: the 2027 tournament found by its label and dates", cricket_wc.tournament_of("World Cup", date(2027, 10, 7)) == "2027" and cricket_wc.tournament_of("World Cup", date(2027, 12, 1)) is None)
four = [("Group A", [dict(x, p=5) for x in gs[2][1]] + [dict(gs[2][1][0], team="X4", pos=6, p=5)]), ("Group B", [dict(x, p=5) for x in gs[3][1]] + [dict(gs[3][1][0], team="Y4", pos=6, p=5)])]
bf = cricket_wc.best_fourth_html(four, ("Group A", "Group B"))
check("CWC 2027: the best fourth-placed side, the better of the two blue", bf.count("<tr") == 2 + 2 and bf.count('tr class="z-blue"') == 1, text(bf))
k27 = cricket_wc.bracket_html(cricket_wc.bracket("2027", [], []))
check("CWC 2027: before the semis, 1st v 4th and 2nd v 3rd of the Super 7, the final 'Winner SF 1'", "1st Super 7" in k27 and "4th Super 7" in k27 and "Winner SF 2" in k27)

# ---- IPL / WPL caps ----
t = {"runs": {}, "wkts": {}}
check("caps: a tied match counts its two innings, not the Super Over", ipl.add_match(t, load("ipl_summary_tied.json")) and all(v[1] in ("LSG", "KKR") for v in list(t["runs"].values()) + list(t["wkts"].values())))
runs_tied = sum(v[0] for v in t["runs"].values())
check("caps: the tied match's runs are about two T20 innings' worth (no Super Over runs)", 250 <= runs_tied <= 480, runs_tied)
t2 = {"runs": {}, "wkts": {}}
check("caps: a rain-shortened no result still counts the runs it had", ipl.add_match(t2, load("ipl_summary_noresult.json")) and sum(v[0] for v in t2["runs"].values()) > 0)


class Feed:
    def __init__(self, fail=()):
        self.fail = set(fail)

    def season_events(self, series, season):
        return [{"id": "1", "status": {"type": {"completed": True}}, "competitions": [{"status": {"summary": "Match tied (KKR won the Super Over)"}, "competitors": []}]},
                {"id": "2", "status": {"type": {}}, "competitions": [{"status": {"summary": "No result"}, "competitors": []}]},
                {"id": "3", "status": {"type": {}}, "competitions": [{"status": {"summary": ""}, "competitors": []}]}]

    def summary(self, series, event):
        if event in self.fail:
            raise RuntimeError("502")
        return load("ipl_summary_tied.json") if event == "1" else load("ipl_summary_noresult.json")


tally, complete = ipl.update_tally(None, Feed(), "8048", 2026)
check("caps: every finished match counted (a tie and a no result), an unplayed one not", complete and tally["done"] == ["1", "2"], tally["done"])
again, c2 = ipl.update_tally(tally, Feed(fail={"1", "2"}), "8048", 2026)
check("caps: the next morning reads only new matches (nothing again)", c2 and again["runs"] == tally["runs"])
broken, c3 = ipl.update_tally(None, Feed(fail={"1"}), "8048", 2026)
check("caps: a match that cannot be read leaves the tally incomplete (Wikipedia is used instead)", not c3 and broken["done"] == ["2"])
ts = ipl.tally_stats(tally)
check("caps: the top five runs and wickets in stats()'s shape", len(ts["runs"]) == 5 and ts["runs"][0][0] >= ts["runs"][4][0] and len(ts["wickets"][0]) == 3)
check("caps: WPL sides read as their codes, as in ESPN's WPL table (MI-W)", ipl.team_code("Mumbai Indians Women") == "MI-W" and ipl.team_code("UP Warriorz Women") == "UPW-W" and ipl.team_code("Sunrisers Hyderabad") == "SRH")

# ---- Table places beside names ----
m = {"name": "Sunrisers Hyderabad vs Mumbai Indians, 65th Match, Indian Premier League", "teams": ["Sunrisers Hyderabad", "Mumbai Indians"], "matchType": "t20",
     "matchEnded": True, "status": "Sunrisers Hyderabad won by 5 wickets", "score": [], "id": "x"}
h = cricket.result_html(m, pos={"Sunrisers Hyderabad": 3, "Mumbai Indians": 7})
check("places: '(3)' and '(7)' small and grey after each side", '<strong>Sunrisers Hyderabad</strong><span class="cpos">(3)</span> v Mumbai Indians<span class="cpos">(7)</span>' in h, h[:300])
check("places: none without a saved table", "cpos" not in cricket.result_html(m))

# ---- Closing notes ----
def tm(draw, winner, loser, when):
    return {"id": draw, "stage": "F", "draw": draw, "status": "final", "date": when, "winner": {"name": winner, "seed": 1}, "loser": {"name": loser, "seed": 2}, "sets": [{"w": 6, "l": 3, "tb": None}, {"w": 6, "l": 4, "tb": None}]}


ms = [tm("mens-singles", "Jannik Sinner", "Carlos Alcaraz", utc(2026, 9, 7, 20)), tm("womens-singles", "Aryna Sabalenka", "Amanda Anisimova", utc(2026, 9, 6, 20))]
sc = tennis.slam_closing({"name": "US Open", "date": "2026-08-24"}, ms, utc(2026, 9, 8))
check("tennis: a Slam's closing note once both finals are in", text(sc).replace("&#x27;", "'").startswith("That's the 2026 US Open. The champions: Jannik Sinner, who beat Carlos Alcaraz 6–3 6–4, and Aryna Sabalenka"), sc)
check("tennis: not before the men's final", tennis.slam_closing({"name": "US Open", "date": "2026-08-24"}, ms, utc(2026, 9, 7)) == "")
ds = {"DriverStandings": [{"points": "423", "Driver": {"givenName": "Lando", "familyName": "Norris"}, "Constructors": [{"name": "McLaren"}]},
                          {"points": "410", "Driver": {"givenName": "Max", "familyName": "Verstappen"}, "Constructors": [{"name": "Red Bull"}]}]}
cs = {"ConstructorStandings": [{"Constructor": {"name": "McLaren"}, "points": "800"}]}
sched = [{"round": str(i), "season": "2026"} for i in range(1, 25)]
note, key = f1.season_closing(ds, cs, sched, 24, "2026")
check("F1: the season's closing note after the last round", "That's the 2026 F1 season. Lando Norris (McLaren) is champion with 423 points, 13 ahead of Max Verstappen. McLaren are the Constructors' champions." in text(note).replace("&#x27;", "'") and key == "2026-season", note)
check("F1: not before the last round, and once", f1.season_closing(ds, cs, sched, 23, "2026")[0] == "" and f1.season_closing(ds, cs, sched, 24, "2026", ["2026-season"])[0] == "")

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
