"""The Arsenal big-game preview (kickoff/bigpreview.py) and the wrap of a big final (kickoff/wrap.py). No network.

  .venv/bin/python scripts/test_bigpreview.py
"""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kickoff import bigpreview as bp, calledit, chess_live, darts, notes, wrap  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + (f"  -> {detail}" if detail and not ok else ""))


ARS, BRE, IPS, MUN, RMA = ({"id": i, "name": n, "abbr": n[:3].upper()} for i, n in (("359", "Arsenal"), ("337", "Brentford"), ("373", "Ipswich Town"), ("360", "Manchester United"), ("86", "Real Madrid")))
TABLE = [{"rank": k, "id": t["id"], "team": t["name"], "points": p} for k, t, p in ((1, ARS, 41), (6, BRE, 29), (15, MUN, 17), (20, IPS, 13))]


def game(home, away, when, score=None, league="eng.1", comp="English Premier League"):
    return {"id": when, "kickoff": when, "league": league, "competition": comp, "home": home, "away": away, "home_score": score[0] if score else 0, "away_score": score[1] if score else 0, "completed": bool(score)}


now = datetime(2027, 1, 4, 22, 15, tzinfo=timezone.utc)          # 6:15am on 5 January in Singapore
bre = game(ARS, BRE, "2027-01-05T19:30Z")
check("the top six, a rival and a Champions League knockout are big; Ipswich and a league-phase game are not",
      bp.is_big(bre, TABLE) and bp.is_big(game(MUN, ARS, "2027-02-01T15:00Z"), TABLE) and bp.is_big(game(RMA, ARS, "2027-03-09T20:00Z", league="uefa.champions"), TABLE)
      and not bp.is_big(game(ARS, IPS, "2027-01-02T15:00Z"), TABLE) and not bp.is_big(game(RMA, ARS, "2027-01-20T20:00Z", league="uefa.champions"), TABLE))
check("a 3:30am game is previewed the morning before, not two mornings before or after it", bp.pick([bre], TABLE, date(2027, 1, 5), now) is bre
      and bp.pick([bre], TABLE, date(2027, 1, 4), now - timedelta(days=1)) is None and bp.pick([bre], TABLE, date(2027, 1, 6), now + timedelta(days=1)) is None)
PAST = [game(ARS, IPS, f"2026-12-{d:02d}T15:00Z", s) for d, s in ((1, (0, 1)), (5, (2, 0)), (9, (1, 1)), (13, (3, 0)), (17, (4, 1)), (30, (2, 1)))]
five = bp.last_five(PAST, "359", bre["kickoff"])
check("the last five, newest first", five[0] == "W 2\u20131 v Ipswich Town" and len(five) == 5 and five[3][0] == "D" and five[4][0] == "W", five)
get = lambda tid, lg, upcoming=False, today=None: [bre] if upcoming else PAST if tid == "359" else []  # noqa: E731
h, u = bp.build(date(2027, 1, 5), now, TABLE, None, get)
check("without Claude the block stands, with places and no sentence", "1st, 41 points" in h and "6th, 29 points" in h and "Wed 6 Jan, 3:30am" in h and "latest first: W W W D W<br>Latest: W 2\u20131 v Ipswich Town" in h and h.endswith("</ul>") and u == {"input": 0, "output": 0}, h)
check("no big game, no block", bp.build(date(2027, 1, 1), now - timedelta(days=4), TABLE, None, get)[0] == "")
f = bp.facts(bre, TABLE, {})
check("the gap is worked out by code", f["gap"] == "Arsenal are 12 points ahead of Brentford", f)
check("an invented number, a move and a result to come are refused", bp.check_piece("Arsenal are 9 points ahead of Brentford.", f) and bp.check_piece("Arsenal stay top of the table.", f)
      and bp.check_piece("A win would take Arsenal further ahead of Brentford.", f) and not bp.check_piece("Arsenal are 12 points ahead of Brentford.", f))

# ---- The wrap: Sindarov's title (D's own example, 12 Dec 2026) ----
res = dict(zip(range(1, 14), "D D D D W W D D D D L W D".split()))
games = []
for n, x in res.items():
    white = n % 2 == 1
    games.append({"label": str(n), "tb": False, "white": "Sindarov, Javokhir" if white else "Gukesh, D", "black": "Gukesh, D" if white else "Sindarov, Javokhir",
                  "result": {"D": "1/2-1/2", "W": "1-0" if white else "0-1", "L": "0-1" if white else "1-0"}[x]})
c = chess_live.match_facts("World Championship", games)
check("the match's turns, worked out by code", c["result"] == "Javokhir Sindarov beat Gukesh 7.5-5.5" and c["turns"] == [
    "Javokhir Sindarov won game 5 to lead 3-2", "Javokhir Sindarov won game 6: Javokhir Sindarov led 4-2", "Gukesh won game 11: Javokhir Sindarov led 6-5",
    "Javokhir Sindarov won game 12: Javokhir Sindarov led 7-5", "Javokhir Sindarov drew game 13 to take the title"], c)
good = "Javokhir Sindarov beat Gukesh 7.5-5.5 to win the World Championship. He took game 5 to lead 3-2 and drew game 13 to take the title."
check("a true wrap passes; a score that never was, or the wrong way round, does not", wrap.check_piece(good, c) == [] and wrap.check_piece(good.replace("3-2", "2-3"), c) and wrap.check_piece(good.replace("3-2", "5-2"), c), wrap.check_piece(good, c))
check("half points print as the tables have them", wrap.nice("won 7.5-5.5") == "won 7\u00bd\u20135\u00bd" and wrap.nice("averaged 106.02") == "averaged 106.02")
m = {"p1": "Luke Humphries", "p2": "Luke Littler", "winner": 2, "score": (2, 7), "avg1": 99.1, "avg2": 104.2,
     "sets": [(3, 1), (3, 2), (0, 3), (1, 3), (2, 3), (0, 3), (1, 3), (2, 3), (0, 3)]}
d = wrap.darts_facts(m)
check("a darts comeback is in the turns, from the winner's side", d["result"] == "Luke Littler beat Luke Humphries 7-2 in sets" and "Luke Littler won set 4 to level at 2-2" in d["turns"]
      and d["turns"][-1] == "Luke Littler won the last 7 sets in a row", d["turns"])
check("a page without every set gives no turns, and the plain line only", wrap.darts_facts({**m, "sets": m["sets"][:4]})["turns"] == [] and wrap.write(None, wrap.darts_facts({**m, "sets": []}))[0] == "Luke Littler beat Luke Humphries 7\u20132 in sets.")
real = notes.call_json
notes.call_json = lambda *a, **k: ({"text": "Luke Littler won 9-0."}, {"input": 1, "output": 1})
text, use = wrap.write(object(), d)
notes.call_json = real
check("refused twice, code writes it from the turns", text == "Luke Littler beat Luke Humphries 7\u20132 in sets. Luke Littler won the last 7 sets in a row." and use == {"input": 2, "output": 2}, text)
check("news on the final reaches Claude only when it names both players", wrap._related([{"title": "Littler beats Humphries", "text": ""}, {"title": "Littler wins again", "text": ""}], d) == ["Littler beats Humphries. "])
check("no final played, no wrap", darts.final_facts("", now) is None)

notes.call_json = lambda *a, **k: ({"n": 1, "why": "Baltimore Ravens are away.}"}, {"input": 1, "output": 1})
dog = calledit.underdog_of
calledit.underdog_of = lambda c_: ("Baltimore Ravens", "Cincinnati Bengals")
got = calledit.choose(object(), [{"id": "1", "path": "football/nfl", "sport": "NFL", "home": "Cincinnati Bengals", "away": "Baltimore Ravens", "records": {}}])
notes.call_json, calledit.underdog_of = real, dog
check("1 Jan: a stray bracket at the end of the pick's reason is cleaned off", got and got[0]["why"] == "Baltimore Ravens are away.", got)

notes.call_json = lambda *a, **k: ({"text": "Luke Littler beat Luke Humphries 7-2.}", "sentence": "Arsenal are 12 points ahead of Brentford.}"}, {"input": 1, "output": 1})
tw, tb = wrap.write(object(), d)[0], bp.sentence(object(), f)[0]
notes.call_json = real
check("a stray bracket is cleaned off both new pieces", tw == "Luke Littler beat Luke Humphries 7\u20132." and tb == "Arsenal are 12 points ahead of Brentford.", (tw, tb))
check("a score only a news report has is refused", wrap.check_piece("Luke Littler led 6-1.", {**d, "turns": [], "reports": ["Littler led 6-1 at one stage"]}) != [])


def page(score, sets):
    """The championship's page with only the final on it."""
    b = "'" * 3 if max(score) == 7 else ""
    row = f"| 127 || F || {b}[[Luke Littler]]{b} 104.20 || {{{{dart score|{score[0]}|{score[1]}}}}} || [[Luke Humphries]] 99.10"
    row += "".join(f" || {{{{dart score|{x}|{y}}}}}" for x, y in sets)
    return "==Schedule==\n{{hidden begin|title=Sunday, 3 January 2027}}\nx\n{| class=wikitable\n|+ Evening session (19:00 GMT)\n|-\n" + row + "\n|}\n{{hidden end}}\n==Draw==\n"


class Wiki:
    def __init__(self, text):
        self.text = text

    def wikitext(self, title):
        return self.text


mon, tue = datetime(2027, 1, 3, 22, 15, tzinfo=timezone.utc), datetime(2027, 1, 4, 22, 15, tzinfo=timezone.utc)      # 6:15am on 4 and 5 January in Singapore
half, whole = page((5, 3), [(3, 1)] * 5 + [(1, 3)] * 3), page((7, 1), [(1, 3)] + [(3, 0)] * 7)
check("a final still being played at 6:15 has no champion and no wrap", darts.schedule(half, 2027)[0]["winner"] is None and darts.run(Wiki(half), mon)[2] is None and darts.final_facts(half, mon) is None, darts.schedule(half, 2027))
h5, uids, champ, _ = darts.run(Wiki(whole), tue)
check("its result is told in the 5 January edition: table, champion and wrap", "L. Littler" in h5 and "7\u20131" in (champ or "") and (darts.final_facts(whole, tue) or {}).get("result") == "Luke Littler beat Luke Humphries 7-1 in sets", (champ, h5[:80]))
check("and only once", darts.run(Wiki(whole), tue, uids)[2] is None and darts.final_facts(whole, tue, uids) is None)

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
