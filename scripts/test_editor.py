"""Offline tests for the editor pass and D's 30 Nov review: the editor's edits (tag, drop, add with its check, Stars from every sport, headlines), Stars
candidates from the NFL, chess and every football league, the two-a-sport cap on milestones, red-card suspensions, the NBA 35-point standout, the one-line
close of a Test innings, the concussion substitute, the F1 pole leaving Key Overnight Scores, and NFL play text in English.
Run: python3 scripts/test_editor.py"""
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import bigstuff, chess_live, cricket, editor, events, injuries, nba, nfl  # noqa: E402
from kickoff.sources import espn_cricket  # noqa: E402

results = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {detail}"))
    results.append(ok)


# ---- The editor ----
BIG = ('<h3>Key Overnight Scores</h3><p class="subhead">F1</p><ul class="standouts bigstuff"><li>On pole · George Russell · Qatar Grand Prix</li></ul>'
       '<p class="subhead">NBA</p><ul class="standouts bigstuff"><li>Spurs 126–105 Celtics</li></ul>'
       '<h3>Major Injuries</h3><ul class="standouts bigstuff"><li>Olivier Boscagli (BHA): suspended until 5 Dec</li></ul>'
       '<h3>Stars Of The Night</h3><ul class="standouts bigstuff"><li>Mitchell Marsh (AUS): 119 (57)</li></ul>')
ARS = '<p>Arsenal and Manchester City drew 2–2.</p><ul class="team-news"><li>Raya is being tested to see if he is fit to face City.</li></ul>'
ED = {"date": "2026-11-30", "headlines": ["F1: Kimi Antonelli wins the Qatar Grand Prix", "Premier League: Arsenal 2–2 Manchester City", "Star Of The Night: Mitchell Marsh (AUS): 119 (57)"],
      "sections": [{"id": "big-stuff", "title": "The Big Stuff", "html": BIG}, {"id": "arsenal", "title": "Arsenal", "html": ARS}]}
tagged, where = editor.tag(ED["sections"])
check("subheads are not tagged, list items and paragraphs are", 'class="subhead" data-e' not in tagged[0]["html"] and len(where) == 6, where)
page = editor.page_text(tagged)
check("the page text carries the ids", "[e1] On pole" in page and "[e5] Arsenal and Manchester City drew" in page, page)

wire_items = [{"id": "w1", "text": "ESPN match report on Arsenal 2–2 Manchester City: City were denied a penalty in the last minute when the ball struck Viktor Gyökeres on the arm."},
              {"id": "w2", "text": "Red card in Como 3–0 Juventus: Randal Kolo Muani (Juventus), 5'."}]
cands = [{"id": "s1", "sport": "cricket", "text": "Mitchell Marsh (AUS): 119 (57)", "score": 100, "milestone": True},
         {"id": "s2", "sport": "cricket", "text": "Lucy Hamilton (BH-W): 5/19", "score": 100, "milestone": True},
         {"id": "s3", "sport": "cricket", "text": "Lizelle Lee (HH-W): 98 (44)", "score": 95, "milestone": True},
         {"id": "s4", "sport": "football", "text": "Raphinha (BAR): 3 goals", "score": 100, "milestone": False},
         {"id": "s5", "sport": "nfl", "text": "Jahmyr Gibbs (DET): 205 rushing yards, 3 TD v CHI", "score": 97, "milestone": False},
         {"id": "s6", "sport": "chess", "text": "Javokhir Sindarov: beat Gukesh in game 5 of the World Championship, leads 3–2", "score": 92, "milestone": True}]
obj = {"stars": ["s4", "s5", "s6", "s1", "s2", "s3"],
       "drop": [{"id": "e1", "why": "stale pole"}, {"id": "e6", "why": "stale"}, {"id": "e3", "why": "not a listed club"}, {"id": "e99", "why": "no such"}],
       "add": [{"where": "e5", "text": "City were denied a penalty in the last minute when the ball struck Viktor Gyökeres on the arm.", "sources": ["w1"], "why": "talking point"},
               {"where": "injuries", "text": "Randal Kolo Muani (JUV): suspended for the next game, sent off v Como.", "sources": ["w2"], "why": "red card"},
               {"where": "major", "text": "Rugby: France beat South Africa 40–34 to win the Nations Championship.", "sources": ["w1"], "why": "invented, not in w1"}],
       "flags": ["Bournemouth goals out of order"]}
secs, rec = editor.apply(ED, obj, [dict(s) for s in tagged], where, wire_items, cands)
big, ars = secs[0]["html"], secs[1]["html"]
stars = re.search(r"<h3>Stars Of The Night</h3>(.*?)</ul>", big, re.S).group(1)
check("Stars from every sport, at most two cricket, at most five", "Raphinha" in stars and "Gibbs" in stars and "Sindarov" in stars and stars.count("<li>") == 5
      and "Lizelle Lee" not in stars, stars)
check("the editor never drops a pole (6 Dec: it dropped one before the race; bigstuff.build removes a pole once its race is run)", "On pole" in big and any("pole stays" in r.get("why", "") for r in rec["rejected"]), rec["rejected"])
check("the stale pre-match news is dropped", "being tested" not in ars, ars)
check("the unlisted club's suspension is dropped; the red card is added as a Major Injury", "Boscagli" not in big and "Kolo Muani (JUV)" in big, big)
check("the talking point continues the match note (D, 2026-12-01)", re.search(r"drew 2–2\. City were denied a penalty[^<]*</p>", ars) is not None, ars)

print("\nD, 2026-12-01: the Milan line squeezed into the score grid and told as 'ESPN's headline says'")
sc = [{"id": "football", "title": "Football", "html": '<h3>Serie A</h3><ul class="scores"><li><span class="h">Lecce</span><span class="s">1–2</span><span>Atalanta</span></li>'
       '<li><span class="h">Cagliari</span><span class="s">0–1</span><span><span class="mine">Milan</span></span><span class="ga"><span class="p">Rabiot 8\'</span></span></li></ul>'
       '<p><strong>Adrien Rabiot</strong> scored to give <strong>AC Milan</strong> a 1–0 win at <strong>Cagliari</strong>.</p><h3>Bundesliga</h3>'}]
t2, w2 = editor.tag(sc)
editor._add(t2, w2, {"where": "e2", "text": "Cagliari's goalkeeper's mistake gifted Milan the win."})
h2 = t2[0]["html"]
check("a sentence for a score row never goes inside the score grid", "ednote" not in h2.split("</ul>")[0] and "gifted Milan" not in h2.split("</ul>")[0], h2)
check("it joins that match's note under the list", re.search(r"win at <strong>Cagliari</strong>\. Cagliari&#x27;s goalkeeper&#x27;s mistake gifted Milan the win\.</p>", h2) is not None, h2)
sc3 = [{"id": "football", "title": "Football", "html": '<ul class="scores"><li><span class="h">Lecce</span><span class="s">1–2</span><span>Atalanta</span></li></ul><h3>Bundesliga</h3>'}]
t3, w3 = editor.tag(sc3)
editor._add(t3, w3, {"where": "e1", "text": "Atalanta came from behind."})
check("with no note on that match it goes under the list, full width", '</ul><p class="ednote">Atalanta came from behind.</p>' in t3[0]["html"], t3[0]["html"])
check("a sentence about its source is rejected", editor.check_add("ESPN's headline on the match says a goalkeeper error gifted Milan the win.", "goalkeeper error gifted Milan the win Cagliari") != [])
check("the plain sentence passes", editor.check_add("A goalkeeper error gifted Milan the win.", "goalkeeper error gifted Milan the win Cagliari") == [])
r4 = editor.apply({}, {"stars": [], "drop": [{"id": "e1", "why": "not supported by anything in the newswire"}], "add": [], "flags": []}, [dict(s) for s in t3], w3, [], [])[1]
check("a drop only for not being in the wire is refused", r4["rejected"] and not r4["applied"], r4)

print("\nStory Of The Day (D, 2026-12-01: none for ten days)")
from datetime import datetime, timezone, timedelta
from kickoff import around, notes
now_ = datetime(2026, 12, 1, tzinfo=timezone.utc)
items = [{"link": f"y{n}", "source": "Yahoo Sports", "title": f"Story {n}", "text": "", "published": now_ - timedelta(minutes=n)} for n in range(60)]
items += [{"link": "g1", "source": "The Guardian", "title": "Nathan Lyon left out", "text": "", "published": now_ - timedelta(hours=5)},
          {"link": "b1", "source": "Yahoo Sports", "title": "Fanatics Sportsbook Promo Code: Bet $20", "text": "", "published": now_}]
pool = around.story_pool(items, now_, set())
check("one outlet gives at most four items to the pool", sum(p["source"] == "Yahoo Sports" for p in pool) == 4 and any(p["link"] == "g1" for p in pool), [p["link"] for p in pool])
check("betting items never enter it", all("Promo" not in p["title"] for p in pool))
check("a possessive name in the facts backs the plain name", notes.check_note("Mark Daigneault was his roommate.", {"headline": "Thunder coach Mark Daigneault's college roommate"}) == [])
check("an added line with names not in its sources is rejected", "France" not in big and any("France" in (x.get("add") or "") for x in rec["rejected"]), rec["rejected"])
check("a missing id is rejected, not applied", any(x.get("drop") == "e99" for x in rec["rejected"]), rec["rejected"])
check("flags are kept", rec["flags"] == ["Bournemouth goals out of order"], rec)
heads = editor.headlines_after(ED["headlines"], rec)
check("the ping's Star headline follows the new first Star", "Star Of The Night: Raphinha (BAR): 3 goals" in heads, heads)
check("untag leaves no ids", "data-e" not in "".join(s["html"] for s in editor.untag(secs)))
bad, rec2 = editor.review(ED, [], client=None, day=None, wire_items=[])
check("any failure leaves the edition exactly as built", bad is ED and bool(rec2.get("error")), rec2)

# ---- Stars from every sport ----
def nfl_player(**st):
    stats = {"rushing": {"YDS": str(st.get("rush", 0)), "TD": str(st.get("rtd", 0)), "CAR": "20"}, "receiving": {"YDS": str(st.get("rec", 0)), "TD": str(st.get("ctd", 0)), "REC": "5"},
             "passing": {"YDS": str(st.get("pass", 0)), "TD": str(st.get("ptd", 0)), "INT": "0", "C/ATT": "0/0"}}
    return {"id": "1", "name": "Jahmyr Gibbs", "short": "J. Gibbs", "team": "DET", "pos": "RB", "game": "g", "stats": stats}


games = {"g": {"home": {"abbr": "DET"}, "away": {"abbr": "CHI"}}}
gibbs, hundred, quiet = nfl_player(rush=205, rtd=3), nfl_player(rush=100), nfl_player(rush=60)
check("NFL: a 100-yard game reaches the Stars bar (D: '100 is enough')", nfl.star_score(hundred) >= 70, nfl.star_score(hundred))
check("NFL: a 60-yard game does not", nfl.star_score(quiet) < 70, nfl.star_score(quiet))
check("NFL: Gibbs's 205 yards and 3 TD ranks well above a plain 100-yard game", nfl.star_score(gibbs) > nfl.star_score(hundred) + 15, (nfl.star_score(gibbs), nfl.star_score(hundred)))
check("NFL: the Stars line has the full name and the figures", nfl.star_text(gibbs, games) == "Jahmyr Gibbs (DET): 205 rushing yards, 3 TD v CHI", nfl.star_text(gibbs, games))

ms = [{"kind": "perf", "sport": "cricket", "text": f"c{i}", "score": 100, "mine": False, "milestone": True} for i in range(4)]
ms += [{"kind": "perf", "sport": "nba", "text": "Victor Wembanyama (SAS): 40 pts", "score": 90, "mine": False, "milestone": True}]
got = bigstuff.stars(ms)
check("milestones keep the two-a-sport cap (four cricket Stars was wrong)", sum(p["sport"] == "cricket" for p in got) == 2 and len(got) == 3, [p["text"] for p in got])

g5 = {"label": "5", "tb": False, "white": "Gukesh, D", "black": "Sindarov, Javokhir", "result": "0-1", "finished_at": 1795964400000}
draws = [{"label": str(i), "tb": False, "white": "Gukesh, D", "black": "Sindarov, Javokhir", "result": "1/2-1/2", "finished_at": 1795618800000} for i in range(1, 5)]
star = chess_live._star(g5, draws + [g5], "World Championship", datetime(2026, 11, 29, 23, 15, tzinfo=timezone.utc))
check("chess: a decisive World Championship game is a Star", star and star["text"] == "Javokhir Sindarov: beat Gukesh in game 5 of the World Championship, leads 3–2", star)
g6 = {**g5, "label": "6", "result": "1-0", "finished_at": g5["finished_at"] + 86400000}
check("chess: an older decisive game is not a Star once a later game has finished (9 Dec: game 11 came back beside game 12)",
      chess_live._star(g5, draws + [g5, g6], "World Championship", datetime(2026, 11, 30, 23, 15, tzinfo=timezone.utc)) is None
      and chess_live._star(g6, draws + [g5, g6], "World Championship", datetime(2026, 11, 30, 23, 15, tzinfo=timezone.utc)) is not None)
check("chess: a draw is not", chess_live._star(draws[0], draws, "World Championship", datetime(2026, 11, 25, tzinfo=timezone.utc)) is None)
_g = lambda n, r: {"label": str(n), "tb": False, "white": "Gukesh, D", "black": "Sindarov, Javokhir", "result": r, "finished_at": 1795618800000 + n * 86400000}  # noqa: E731
_m = [_g(i, "0-1") for i in range(1, 7)] + [_g(i, "1/2-1/2") for i in range(7, 10)]
_at = lambda g: datetime.fromtimestamp(g["finished_at"] / 1000 + 3600, tz=timezone.utc)  # noqa: E731
_t = chess_live._star(_m[-1], _m, "World Championship", _at(_m[-1]))
check("11 Dec: the draw that wins the match is a Star", _t and _t["text"] == "Javokhir Sindarov: drew game 9 to beat Gukesh 7½–1½ and win the World Championship", _t)
check("11 Dec: the draw before it, short of 7½, is not", chess_live._star(_m[-2], _m[:-1], "World Championship", _at(_m[-2])) is None)
_d = [_g(i, "1/2-1/2") for i in range(1, 5)]
check("11 Dec: a draw that wins nothing is still not a Star", chess_live._star(_d[-1], _d, "World Championship", _at(_d[-1])) is None)
_w = [_g(i, "0-1") for i in range(1, 7)] + [_g(7, "1/2-1/2"), _g(8, "0-1")]
_t = chess_live._star(_w[-1], _w, "World Championship", _at(_w[-1]))
check("11 Dec: a win that takes the match says so", _t and _t["text"].endswith("wins the match 7½–½"), _t)

luka = {"PTS": 38, "REB": 7, "AST": 4, "STL": 1, "BLK": 2, "dnp": False, "id": "1", "pos": "G"}
check("NBA: 35 points is a standout", nba.kinds_of(luka) == ["35-point game"] and "pts" in nba.marks_of(luka, nba.kinds_of(luka)), nba.kinds_of(luka))
check("NBA: 38 points is not a big night (40 still is)", not nba.big_night(luka))
check("NBA: a coloured figure never splits from its label", re.search(r"\.standouts \.hl \{[^}]*white-space: nowrap", (ROOT / "kickoff/static/style.css").read_text()) is not None)

# ---- Suspensions ----
m = {"home": {"id": "366", "name": "Sunderland", "abbr": "SUN"}, "away": {"id": "367", "name": "Tottenham Hotspur", "abbr": "TOT"},
     "reds": [{"player": "Thomas Meunier", "side": "home", "minute": "12'"}]}
juve = {"home": {"id": "2572", "name": "Como", "abbr": "COM"}, "away": {"id": "111", "name": "Juventus", "abbr": "JUV"},
        "reds": [{"player": "Randal Kolo Muani", "side": "away", "minute": "5'"}]}
aux = {"home": {"id": "999999", "name": "AJ Auxerre", "abbr": "AUX"}, "away": {"id": "176", "name": "Marseille", "abbr": "MAR"},
       "reds": [{"player": "Axel Tuanzebe", "side": "home", "minute": "45'"}]}
reds = injuries.sent_off({"eng.1": [m], "ita.1": [juve], "fra.1": [aux]})
names = [i["name"] for i in reds]
check("red cards: every Premier League club's, other leagues' listed clubs only", "Thomas Meunier" in names and "Axel Tuanzebe" not in names, names)
check("red cards: said plainly", reds[0]["detail"] == "Sent off v Tottenham Hotspur, misses the next game", reds[0])
mi = events.football_injuries([{"kind": "suspended", "name": "Olivier Boscagli", "team": "BHA", "detail": "Suspended until 5 Dec"}] + [i for i in reds if i["name"] == "Randal Kolo Muani"])
check("Major Injuries: the 17 listed clubs only", [x["text"] for x in mi] == ["Randal Kolo Muani (JUV): sent off v Como, misses the next game"] if "Randal Kolo Muani" in names else
      not any("Boscagli" in x["text"] for x in mi), mi)
check("the Injuries footer names the red cards", "the night's red cards" in injuries.html([i for i in reds if i["league"] == "eng.1"]))

# ---- Cricket ----
inn = {"team": "India", "label": "1st innings", "runs": 246, "wickets": 10, "overs": 86.1,
       "batting": [{"name": "Dhruv Jurel", "r": 88, "out": "c Blundell b Jamieson"}, {"name": "Akash Deep", "r": 29, "out": "c Blundell b Smith"}],
       "bowling": [{"name": "Kyle Jamieson", "w": 4, "r": 69}, {"name": "Matt Henry", "w": 2, "r": 58}]}
line = cricket.innings_close_html(inn)
check("an innings that ended since the last edition is one line", re.sub(r"<[^>]+>", "", line) == "India 1st innings 246 (86.1 ov) · top score Dhruv Jurel 88 · Kyle Jamieson 4/69", line)
note = {"notes": [{"type": "matchnote", "text": "India Concussion Player Sub: Prasidh Krishna in for Akash Deep (New Zealand 2nd innings, 0.1 ov)"}]}
check("the concussion substitute is read from ESPN's match notes", espn_cricket.substitutes(note) == ["Concussion substitute: Prasidh Krishna for Akash Deep (India)"], espn_cricket.substitutes(note))
check("and shown under the match", "Concussion substitute: Prasidh Krishna for Akash Deep (India)" in cricket.subs_html({"subs": espn_cricket.substitutes(note)}))

# ---- Key Overnight Scores and the NFL ----
evs = [events.story("f1", "F1", "F1: Kimi Antonelli wins the Qatar Grand Prix for Mercedes", 10, False, "final", promote="f1")] + events.f1_pole([("Qatar Grand Prix", "George Russell", "Mercedes", "1:21.695")])
b = bigstuff.build(evs, weekday=0)
check("a pole leaves Key Overnight Scores once its race is shown", "On pole" not in b["html"], b["html"])
b2 = bigstuff.build(events.f1_pole([("Abu Dhabi Grand Prix", "Lando Norris", "McLaren", "1:22.0")]), weekday=5)
check("a pole before its race stays", "On pole" in b2["html"], b2["html"])
check("NFL play text in English", nfl.plain_play("Myles Price 99 Yd Kickoff Return") == "Myles Price 99-yard kickoff return")

print("\nA Test in progress as a key score, in words (D, 2026-12-01)")
from kickoff import events as ev_
tm = {"teams": ["New Zealand", "India"], "status": "India require 268 runs", "score": [{"inning": "New Zealand Inning 1", "r": 356, "w": 10, "o": 116.3},
      {"inning": "India Inning 1", "r": 246, "w": 10, "o": 86.1}, {"inning": "New Zealand Inning 2", "r": 307, "w": 5, "o": 75.0}, {"inning": "India Inning 2", "r": 150, "w": 1, "o": 65.4}]}
check("a chase says the target and what is needed", ev_.test_now(tm) == "India 150/1 chasing 418, need 268 more", ev_.test_now(tm))
check("a lead is said as a lead", ev_.test_now({**tm, "status": "New Zealand lead by 417 runs", "score": tm["score"][:3]}) == "New Zealand 307/5, lead by 417")
check("a state it cannot read falls back to every innings", "India 246 (86.1)" in ev_.test_now({**tm, "status": "Stumps"}))

check("a drawn Test ends with where the chase stood (D, 2026-12-02: 'Match drawn' alone)", ev_.test_draw({**tm, "status": "Match drawn"}) == "India 150/1 chasing 418", ev_.test_draw(tm))
check("a Test without a fourth innings adds nothing", ev_.test_draw({**tm, "score": tm["score"][:3]}) == "")

print("\nThe 2 Dec morning check (D, 2026-12-06: the daily check)")
P = {"Victor Wembanyama": ["San Antonio Spurs", "Spurs", "San Antonio"], "Dylan Harper": ["San Antonio Spurs", "Spurs", "San Antonio"],
     "Chuba Hubbard": ["Carolina Panthers", "Panthers", "Carolina"], "Josh Allen": ["Buffalo Bills", "Bills", "Buffalo"],
     "Kenneth Walker III": ["Kansas City Chiefs", "Chiefs", "Kansas City"], "Nikola Jokic": ["Denver Nuggets", "Nuggets", "Denver"]}
check("a player tied to the wrong team is rejected", editor.team_problems("The Bucks held on without Victor Wembanyama.", P) != [])
check("a player with his own team passes", editor.team_problems("The Spurs' Victor Wembanyama and Dylan Harper led the rally.", P) == [])
check("a surname alone is rejected", any("alone" in x for x in editor.team_problems("Hubbard's 198 yards moved the Panthers on.", P)))
check("another person of the same surname is left alone", editor.team_problems("He passed Ray Allen on the list.", P) == [])
check("a suffix (III) does not hide the player", editor.team_problems("Kenneth Walker's run won it for the Chiefs.", P) == [])
tagged, where = editor.tag([{"id": "news", "title": "Biggest News", "html": "<ul><li>F1: Verstappen to race at Daytona</li><li>Yamal out for a month</li></ul>"}])
_, rec = editor.apply({}, {"stars": [], "drop": [{"id": "e1", "why": "Not about last night, but it is news, so kept."}, {"id": "e2", "why": "Stale: the match was played."}],
                           "add": [{"where": "e1", "text": "The Bucks held on without Victor Wembanyama.", "sources": ["w1"], "why": "story"}], "flags": []},
                      [dict(s_) for s_ in tagged], where, [{"id": "w1", "text": "The Bucks held on without Victor Wembanyama.", "players": P}], [])
check("a drop whose own reason says keep is refused", any(r.get("why") == "its own reason says keep it" for r in rec["rejected"]), rec)
check("a real drop still happens", any("Yamal" in (a.get("drop") or "") for a in rec["applied"]), rec)
check("the wrong-team sentence is rejected in apply", any("Wembanyama" in (r.get("add") or "") for r in rec["rejected"]), rec)
from kickoff import athletics
from datetime import date
wt = """==Short course (25 m pool)==
===Men===
{{swimmingrecordrelay
|event = [[World record progression 4 × 200 metres freestyle relay|4 × 200 m freestyle relay]]
|time = 6:38.39
|1name = [[Luke Hobson]]
|2name = [[Jack Alexy]]
|3name = [[Maximus Williamson]]
|4name = [[Chris Guiliano]]
|club = {{flagu|United States}}
|date = 4 December 2026
|meet = [[2026 World Aquatics Swimming Championships (25 m)|World Championships]]
|city = Beijing
}}
"""
got = athletics.recent_records("swimming", wt, date(2026, 12, 5))
check("a relay world record names the country and its swimmers", got and got[0][0].startswith("World record: United States (Luke Hobson, Jack Alexy, Maximus Williamson, Chris Guiliano), Men's 4"), got)
why = []
around.stories(None, items, now_, set(), why)
check("no Story Of The Day says why", why == ["no Claude"], why)

# Morning check, 6 Dec 2026: two drops got through and a true sentence was refused
from kickoff import notes as notes6
tg6, wh6 = editor.tag([{"id": "big-stuff", "title": "The Big Stuff", "html": "<ul><li>On pole · Isack Hadjar · Abu Dhabi Grand Prix · 1:23.956</li><li>Harry Maguire (MUN) Doubt: 50% chance of playing</li></ul>"}])
_, rec6 = editor.apply({}, {"stars": [], "drop": [
    {"id": "e1", "why": "The race has not been run, but the pole is a qualifying result and not a key overnight score once decided."},
    {"id": "e2", "why": "Pre-match doubt for a match already played is not confirmed as stale by the wire, so this should not be dropped."}], "add": [], "flags": []},
    [dict(s_) for s_ in tg6], wh6, [], [])
check("6 Dec: a pole line is never dropped by the editor (code removes it once the race is run)", any("pole stays" in r.get("why", "") for r in rec6["rejected"]) and not any("Hadjar" in (a.get("drop") or "") for a in rec6["applied"]), rec6)
check("6 Dec: a drop whose reason says 'should not be dropped' is refused", not any("Maguire" in (a.get("drop") or "") for a in rec6["applied"]), rec6)
check("6 Dec: a plural possessive (Hawks') is checked as the team name",
      notes6.check_note("The Hawks' Aaron Wiggins scored all 18 of his points in the fourth quarter.", {"text": "Atlanta Hawks: Aaron Wiggins scored 18 points, all in the fourth quarter"}) == [])
check("6 Dec: an invented name with a plural possessive is still caught", any("Smiths" in x for x in notes6.check_note("The Hawks beat the Smiths' side.", {"text": "Atlanta Hawks won"})))
check("6 Dec: Major Injuries uses the full name when FPL's short name is the surname of two words", events.short_name("Alexis Mac Allister", "Mac Allister") == "Alexis Mac Allister"
      and events.short_name("Virgil van Dijk", "Van Dijk") == "Virgil van Dijk" and events.short_name("Ezri Konsa Ngoyo", "Konsa") == "Ezri Konsa" and events.short_name("Gabriel dos Santos Magalhães", "Gabriel") == "Gabriel")

check("surname_only: 'Brentford's Ajer' refused when the source says Kristoffer Ajer; club words are not people (D, live page 6 Dec)",
      editor.surname_only("VAR declined a shout against Brentford's Ajer.", "Kristoffer Ajer handled it. Manchester United won.") == ['"Ajer" alone: write the full name, Kristoffer Ajer']
      and editor.surname_only("United are 18th.", "Manchester United won.") == []
      and editor.surname_only("Jean-Eudes Gourna-Douath scored.", "Hull scored through Jean-Eudes Gourna-Douath.") == [])
from kickoff import around as around6, notes as notes7  # noqa: E402
check("Story Of The Day: a result already on the page is refused (Kopylov beat Adesanya, 6 Dec); a story about the same people is not",
      around6.already_a_result("Nikita Kopylov stopped Israel Adesanya in the second round.", "UFC: Nikita Kopylov def. Israel Adesanya, KO round 2")
      and not around6.already_a_result("Israel Adesanya says he will fight on after the loss to Nikita Kopylov.", "UFC: Nikita Kopylov def. Israel Adesanya"))
_g = lambda s_: {"side": s_, "minute": "1", "player": "x", "own_goal": False, "penalty": False}  # noqa: E731
check("a comeback is a fact for the note: two or more down and not beaten (Inter at Frosinone, 6 Dec check)",
      notes7.comeback({"home": {"name": "Frosinone"}, "away": {"name": "Internazionale"}, "home_score": 4, "away_score": 4,
                       "goals": [_g("home"), _g("home"), _g("away"), _g("home"), _g("away"), _g("away"), _g("home"), _g("away")]}) == "Internazionale were 1-3 down and drew 4-4"
      and notes7.comeback({"home": {"name": "A"}, "away": {"name": "B"}, "home_score": 2, "away_score": 0, "goals": [_g("home"), _g("home")]}) is None)
_gm = lambda s_, mi: {"side": s_, "minute": mi, "player": "x", "own_goal": False, "penalty": False}  # noqa: E731
check("a comeback from a half-time deficit says so (D, 6 Dec: Palace led 3-0 at half-time)",
      notes7.comeback({"home": {"name": "Aston Villa"}, "away": {"name": "Crystal Palace"}, "home_score": 3, "away_score": 3,
                       "goals": [_gm("away", "10'"), _gm("away", "20'"), _gm("away", "45'+2'"), _gm("home", "60'"), _gm("home", "80'"), _gm("home", "90'+5'")]})
      == "Aston Villa were 0-3 down at half-time and drew 3-3")
check("the editor never drops a table place, a drop with no real reason, or one its flags call a mistake (6 Dec dry run)",
      editor.TABLE_PLACE.search("United are 18th on 11 points.") and editor.MISTAKE.search("I listed e7 in drop by mistake; it should be kept") and "the-morning" in editor.KEEP_SECTIONS)
import json  # noqa: E402
from kickoff import morning as morning7  # noqa: E402
_src7 = json.dumps({"nba": morning7.plain("<p>Sun 6 Dec</p><p>Phoenix (W11) Suns 110–121 Houston Rockets</p><h3>Standouts</h3><li>Alperen Sengun (HOU): 35 pts</li>"),
                    "around": morning7.plain("<h3>Chess World Championship</h3><p>Geneva · 24 Nov – 12 Dec</p><p>Gukesh 4 – 6 Sindarov</p>")}, ensure_ascii=False)
check("7 Dec: labels and dates next to a name are not first names (the opening, Stat and Watch Tonight were all refused)",
      editor.surname_only("Alperen Sengun had 35 points as the Houston Rockets beat the Phoenix Suns.", _src7) == []
      and editor.surname_only("Gukesh must win game 11 of the World Championship.", _src7) == []
      and editor.surname_only("Sunderland's Trai Hume scored the penalty.", "But Trai Hume scored.") == [], _src7)
check("7 Dec: a real surname alone is still caught, also before a full stop",
      editor.surname_only("Sengun scored 35.", _src7) != [] and editor.surname_only("The penalty was scored by Mbaye. Lazio won.", "Ibrahim Mbaye scored. Lazio won.") != [])
_P7 = {"Carnell Tate": ["Titans", "Tennessee"]}
check("7 Dec: a second mention after the full name is fine; a surname alone is not",
      editor.team_problems("The Titans' Carnell Tate scored on the opening play, and Tate had 174 yards by halftime.", _P7) == []
      and editor.team_problems("Tate had 174 yards for the Titans.", _P7) != [])
check("7 Dec: 'down to ten men' is a red card, not a table move", not any("table move" in x for x in notes7.check_note(
      "Atlético Madrid, down to ten men, are fourth on 34 points.", {"home": "Atlético Madrid", "table": {"Atlético Madrid": {"position": 4, "points": 34}}})))
check("7 Dec: 'second half' and 'first-half stoppage time' pass the sums guard; 'half of' and 'double' do not",
      bool(not morning7.ARITHMETIC.search("Newcastle went down to ten men in first-half stoppage time and lost it in the second half at half-time.")
      and morning7.ARITHMETIC.search("he scored half of their points") and morning7.ARITHMETIC.search("double the points")))
from kickoff import football as football7  # noqa: E402
_f7 = {"competition": "Premier League", "home": "Newcastle United", "away": "Sunderland", "final_score": "0-1", "key_events": ["45'+6' Red Card: Amar Dedic (Newcastle United)"],
       "goals": [{"minute": "45'+5'", "scorer": "Trai Hume", "for": "Sunderland", "type": "penalty"}]}
check("7 Dec: a match story names the scorers in full, so the opening can too", "goals by Trai Hume" in football7.story_line(_f7), football7.story_line(_f7))
check("a match with nothing to tell still has no story line", football7.story_line({**_f7, "key_events": []}) == "")
# 8 Dec 2026
check("8 Dec: a team nickname after a headline adjective is not a person ('Woeful Chargers')",
      editor.surname_only("The Los Angeles Chargers fired Mike McDaniel.", "NFL: Woeful Chargers fire OC Mike McDaniel") == [])
_P8 = {"Darnell Washington": ["Steelers", "Pittsburgh"], "Anthony Davis": ["Wizards", "Washington"]}
check("8 Dec: a city that is also a surname ('led Washington') is the team, not Darnell Washington",
      editor.team_problems("The Wizards' Anthony Davis led Washington to its first win.", _P8) == []
      and editor.team_problems("Washington caught two passes for the Texans.", {"Darnell Washington": ["Steelers", "Pittsburgh"]}) != [])
_secs8 = [{"id": "football", "html": '<h3>Serie A</h3><p data-e="e1">Venezia 2–1 Sassuolo</p>'},
          {"id": "other-sports", "html": '<h3>Swimming</h3><p data-e="e2">Short-course World Championships, Beijing · day 8</p>'}]
_w8 = {"e1": 0, "e2": 1}
check("8 Dec: a football sentence is never put under the swimming line (no name of it in that section)",
      editor._add([dict(x) for x in _secs8], _w8, {"where": "e2", "text": "Football: Sassuolo's Kieron Bowie was sent off in the 18th minute."}) is False)
_s8 = [dict(x) for x in _secs8]
check("8 Dec: under its own game it goes in, without the 'Football:' label",
      editor._add(_s8, _w8, {"where": "e1", "text": "Football: Sassuolo's Kieron Bowie was sent off in the 18th minute."})
      and "Sassuolo 2" not in _s8[0]["html"] and "Football:" not in _s8[0]["html"] and "Kieron Bowie" in _s8[0]["html"], _s8[0]["html"])
print("\nQueue item 3 (16 Dec 2026): a sentence aimed at a Key Overnight Score goes under that game in its own section")
_ks = [{"id": "big-stuff", "title": "The Big Stuff", "html": '<h3>Key Overnight Scores</h3><ul class="standouts bigs"><li>Orlando Magic 133–101 Philadelphia 76ers</li>'
        '<li>Manchester City 5–0 Bradford City</li><li>Chess: a line with no score</li></ul>'},
       {"id": "nba", "title": "NBA", "html": '<table class="nflsb"><tr class="one"><td class="aw"><span class="cy">Philadelphia</span> <span class="nk"><span class="rk">(E1)</span> 76ers</span></td>'
        '<td class="mid">101–133</td><td class="hm w"><span class="cy">Orlando</span> <span class="nk">Magic</span></td></tr><tr class="note end"><td colspan="3"><div class="pl"><span class="t">Anthony Black (ORL): 26 pts</span></div></td></tr>'
        '<tr class="one"><td class="aw">Washington Wizards</td><td class="mid">103–134</td><td class="hm w">Boston Celtics</td></tr></table>'},
       {"id": "football", "title": "Football", "html": '<ul class="scores"><li><span class="h">Man City</span><span class="s">5–0</span><span>Bradford City</span></li></ul>'}]
_t, _w = editor.tag(_ks)
check("an NBA key score's sentence goes in that game's note row, after the players",
      editor._add(_t, _w, {"where": "e1", "text": "The Magic's Jalen Suggs scored 26 points."}) and
      '26 pts</span></div><div class="pl ednote"><span class="t">The Magic&#x27;s Jalen Suggs scored 26 points.</span></div></td></tr>' in _t[1]["html"]
      and "Suggs" not in _t[0]["html"], _t[1]["html"])
check("a football key score's sentence goes under that match's grid ('Man City' is Manchester City)",
      editor._add(_t, _w, {"where": "e2", "text": "Manchester City scored three in six minutes after half-time."}) and "</ul><p class=\"ednote\">Manchester City scored" in _t[2]["html"], _t[2]["html"])
check("a key line with no score, or no game elsewhere, is still refused",
      editor._add(_t, _w, {"where": "e3", "text": "Chess: something."}) is False)
_k2 = [_ks[0], {"id": "nba", "title": "NBA", "html": _ks[1]["html"].replace('<tr class="note end"><td colspan="3"><div class="pl"><span class="t">Anthony Black (ORL): 26 pts</span></div></td></tr>', "")}]
_t2, _w2 = editor.tag(_k2)
check("a game row with no players gets its own note row", editor._add(_t2, _w2, {"where": "e1", "text": "Orlando won again."})
      and '</tr><tr class="note end"><td colspan="3"><div class="pl ednote"><span class="t">Orlando won again.</span></div></td></tr>' in _t2[1]["html"], _t2[1]["html"])

# 17 Dec 2026: the editor dropped the only story and "Story Of The Day" stood empty
_sd = [{"id": "stories", "title": "Story Of The Day", "html": '<ul class="stories"><li>A seven-year-old took a chess title. <a href="x">GreekReporter</a></li></ul>'},
       {"id": "nba", "title": "NBA", "html": "<ul><li>Spurs 117-113 Cavaliers</li></ul>"}, {"id": "empty", "title": "Was empty", "html": ""}]
_ts, _ws = editor.tag(_sd)
editor._drop(_ts, _ws, "e1")
_left = editor.emptied_out(editor.untag(_ts), _sd)
check("a section the editor's drops leave with no words goes, heading and all; others stay", [s["id"] for s in _left] == ["nba", "empty"], _left)

# 27 Dec 2026: the editor's Brighton sentence said what the match note below it already said
_rp = [{"id": "football", "html": "<p>Brighton &amp; Hove Albion scored inside the first six minutes, and Fulham finished the first half without a shot. Jack Hinshelwood scored twice in the win.</p>"
        "<p>Hull City's unbeaten home record survives. Liverpool led from a corner, but John Egan equalised in the 60th minute.</p>"}]
check("an added sentence the page already says is a repeat; a new talking point is not",
      editor.repeats("Brighton & Hove Albion scored inside the first six minutes and Fulham did not have a shot in the first half.", _rp)
      and not editor.repeats("Hull City's equaliser came after Joe Gomez went down inside his own box and briefly left the pitch.", _rp))

# 27 Dec 2026: yesterday's Celtics win was added as a Major Event, its own reason "Not a final, so should not be added"
_u = lambda text, why="", where="major": editor.unwanted({"text": text, "why": why, "where": where})  # noqa: E731
_cel = "NBA: The Boston Celtics beat the Miami Heat 131-85 for their 11th straight regular-season win"
check("an add whose own reason says not to add it is refused, anywhere", bool(_u(_cel, "Not a final, so should not be added.") and _u("Rain fell.", "placeholder", "e5")))
check("a Major Event must be a final, a title or a champion; an ordinary win is refused", bool(_u(_cel, "A big win.")))
check("the Major Events of the past weeks still go in", not any(_u(x, "A final played overnight is a Major Event.") for x in (
      "Chess: Javokhir Sindarov became the 19th world champion, beating Gukesh Dommaraju 7½–5½ with a game to spare after a draw in game 13.",
      "Badminton: Anders Antonsen won the BWF World Tour Finals men's singles final, beating Alwi Farhan 21–9, 21–9.",
      "Rugby: France beat South Africa 40–34 to win the Nations Championship.")))
check("a match sentence needs no title", _u("Hull City's John Egan equalised in the 60th minute.", "The talking point.", "e5") is None)
_sec = [{"id": "big-stuff", "title": "The Big Stuff", "html": "<h3>Key Overnight Scores</h3><ul><li>Bills 24</li></ul>"}]
_ta, _wa = editor.tag(_sec)
_out, _rec = editor.apply({}, {"add": [{"where": "major", "text": _cel, "why": "Not a final, so should not be added.", "sources": ["w1"]}]}, _ta, _wa,
                          [{"id": "w1", "text": _cel}], [])
check("apply leaves the page alone and records the refusal", "Major Events" not in _out[0]["html"] and not _rec["applied"] and len(_rec["rejected"]) == 1, _rec)

# 28 Dec 2026: the only injury line was dropped ("nothing in the sources supports the line") and its heading stood over the source line alone
_ih = ('<h3>Premier League</h3><p>Chelsea won.</p><h3>Injuries And Returns</h3><ul class="team-news"><li><strong>Levi Samuels Colwill</strong> (CHE) Back in contention</li></ul>'
       "<p class=\"muted\">From the Premier League's official player status updates.</p>")
_is = [{"id": "football", "title": "Football", "html": _ih}]
_ti, _wi = editor.tag(_is)
_out, _rec = editor.apply({}, {"drop": [{"id": "e2", "why": "Garbled, and nothing in the sources supports the line."}]}, [dict(x) for x in _ti], _wi, [], [])
check("a status line is not dropped only because the sources do not mention it", "Colwill" in _out[0]["html"] and len(_rec["rejected"]) == 1, _rec)
_out, _rec = editor.apply({}, {"drop": [{"id": "e2", "why": "He retired in 2025."}]}, [dict(x) for x in _ti], _wi, [], [])
check("when the last injury line is dropped, its heading and source line go too", "Injuries And Returns" not in _out[0]["html"] and "official player status" not in _out[0]["html"]
      and "Chelsea won." in _out[0]["html"], _out[0]["html"])

# 28 Dec 2026: "put New Zealand ahead on day two" under "New Zealand trail by 119 runs"
_nz = "Ravindra took 4 for 14 at the MCG to bowl Australia out and put New Zealand ahead on day two"
_cs = [{"id": "cricket", "title": "Cricket", "html": "<h3>International</h3><ul><li>Australia v New Zealand · New Zealand trail by 119 runs · Rachin Ravindra 4/14</li></ul>"}]
_add = lambda text: editor.apply({}, {"add": [{"where": "e1", "text": text, "why": "The day.", "sources": ["w1"]}]}, *[(lambda t: [dict(x) for x in t])(editor.tag(_cs)[0]), editor.tag(_cs)[1]],  # noqa: E731
                                 [{"id": "w1", "text": _nz}], [])[1]
check("a sentence that puts the trailing side ahead is refused", "trail" in str(_add("Rachin Ravindra took 4 for 14 to put New Zealand ahead.")["rejected"]), _add("Rachin Ravindra took 4 for 14 to put New Zealand ahead."))
check("the same news in other words goes in", len(_add("Rachin Ravindra's 4 for 14 bowled Australia out.")["applied"]) == 1, _add("Rachin Ravindra's 4 for 14 bowled Australia out."))

# 29 Dec 2026: the Hornets' comeback against the Heat, aimed at the Spurs' key score, was printed under Hawks 96-132 Spurs
_row = lambda a, an, s, h, hn, who: (f'<tr class="one"><td class="aw"><span class="cy">{a}</span> <span class="nk"><span class="rk">(E4)</span> {an}</span></td><td class="mid">{s}</td>'  # noqa: E731
                                     f'<td class="hm w"><span class="cy">{h}</span> <span class="nk">{hn} <span class="rk">(W1)</span></span></td></tr>'
                                     f'<tr class="note end"><td colspan="3"><div class="pl"><span class="t">{who}: 26 pts</span></div></td></tr>')
_hh = [{"id": "big-stuff", "title": "The Big Stuff", "html": '<h3>Key Overnight Scores</h3><ul class="standouts bigs"><li>San Antonio Spurs 132–96 Atlanta Hawks</li><li>Philadelphia 76ers 119–117 Los Angeles Clippers</li></ul>'},
       {"id": "nba", "title": "NBA", "html": "<table>" + _row("Atlanta", "Hawks", "96–132", "San Antonio", "Spurs", "Dylan Harper (SAS)")
        + _row("Charlotte", 'Hornets<span class="dog" title="Underdog win">*</span>', "129–123", "Miami", "Heat", "Brandon Miller (CHA)")
        + _row("Philadelphia", "76ers", "119–117", "Los Angeles", "Clippers", "Tyrese Maxey (PHI)") + "</table>"}]


def _placed(where_, text):
    """The players' line above the sentence, or False when it was refused."""
    t_, w_ = editor.tag(_hh)
    if not editor._add(t_, w_, {"where": where_, "text": text}):
        return False
    return re.findall(r'<span class="t">([^<]*)</span></div><div class="pl ednote">', t_[1]["html"])


check("29 Dec: a sentence naming both teams of another NBA game goes under that game",
      _placed("e1", "The Hornets came back from a 22-point deficit to beat the Heat, with Brandon Miller scoring 33 points.") == ["Brandon Miller (CHA): 26 pts"])
check("29 Dec: a sentence about neither side of the game it is aimed at is refused", _placed("e1", "The Bucks lost for the 28th time.") is False)
check("29 Dec: 'Los Angeles' alone does not make it the Clippers' game", _placed("e2", "Los Angeles won on the road.") is False)
check("29 Dec: a listed player's full name is enough", _placed("e1", "Dylan Harper led the way with 26 points.") == ["Dylan Harper (SAS): 26 pts"])
check("29 Dec: '76ers' alone is enough", _placed("e2", "The 76ers' Tyrese Maxey hit back-to-back threes.") == ["Tyrese Maxey (PHI): 26 pts"])
_tf, _wf = editor.tag(_ks)
check("29 Dec: a football sentence about another match is not put under this one", editor._add(_tf, _wf, {"where": "e2", "text": "Hull City scored late."}) is False)
from kickoff import wire as wire_  # noqa: E402
_pl = wire_.players_of({"boxscore": {"players": [{"team": {"displayName": "Los Angeles Lakers", "name": "Lakers", "location": "Los Angeles"}, "statistics": [{"athletes": [{"athlete": {"displayName": "Austin Reaves"}}]}]}]},
                        "injuries": [{"team": {"displayName": "Los Angeles Lakers"}, "injuries": [{"athlete": {"displayName": "Luka Doncic"}}]}]})
check("29 Dec: an injured player's team is known by its nickname too", editor.team_problems("Austin Reaves played through illness for the Lakers, who were again without Luka Doncic.", _pl) == [], _pl)
_gr = {"Quentin Grimes": ["Los Angeles Lakers", "Lakers", "Los Angeles"]}
_gt = "Brentford's penalty came after a VAR check showed Coventry City's Grimes had pulled Kevin Schade down inside the box."
check("31 Dec: Coventry's Matt Grimes is not taken for the Lakers' Quentin Grimes; his own full name is asked for",
      editor.team_problems(_gt, _gr, "Matt Grimes tried to recover. Grimes pulled Kevin Schade down.") == []
      and editor.surname_only(_gt, "Matt Grimes tried to recover. Grimes pulled Kevin Schade down.") == ['"Grimes" alone: write the full name, Matt Grimes'])
check("31 Dec: the real Quentin Grimes by surname is still refused", editor.team_problems("Grimes scored 20 for the Lakers.", _gr, "Quentin Grimes scored 20. With Grimes hot") != []
      and editor.team_problems("Grimes scored 20 for the Lakers.", _gr, "With Grimes hot, the Lakers won.") != [])
check("29 Dec: and he is still refused with another team", editor.team_problems("The Grizzlies missed Luka Doncic.", _pl) != [])
_cu = {"Stephen Curry": ["Golden State Warriors", "Warriors"], "Jalen Williams": ["Thunder"], "Jaylin Williams": ["Thunder"]}
_cs_ = "Yaxel Lendeborg lifts Warriors; Curry to have MRI on injured knee"
check("29 Dec: a player the report gives by surname may be written in full", editor.check_piece("The Warriors' Stephen Curry is to have an MRI on his injured knee.",
      _cs_ + editor.full_names(_cs_, _cu), {"players": _cu}) == [])
check("29 Dec: not a surname two players share, nor one the sources never give", editor.full_names("Williams scored 20.", _cu) == "" and editor.full_names("The Heat won.", _cu) == "")

_gh = "<ul class=\"scores\"><li>Hull City0\u20135Leeds UnitedCalvert-Lewin 5' (pen), Justin 37', Stach 80', 87'</li><li>Tottenham1\u20131BrightonMarmoush 4'Kostoulas 33'</li></ul>"
check("30 Dec: a goal is not given the minute of the handball before it",
      editor.wrong_goal_time("Leeds United were ahead after three minutes, when Matt Crooks handled the ball and Dominic Calvert-Lewin scored the penalty.", _gh) == 3)
check("30 Dec: the right minute, a second goal's minute and a sentence with no scorer are fine",
      [editor.wrong_goal_time(x, _gh) for x in ("Leeds United were ahead after five minutes through Dominic Calvert-Lewin.", "Omar Marmoush scored after just four minutes.",
       "Anton Stach scored after 87 minutes.", "Brighton levelled from the resulting free-kick after 33 minutes.")] == [None] * 4)
_yb = [{"html": '<ul><li class="ednote">New Zealand&#x27;s Tom Blundell made his second hundred of the series, giving his side a chance of a series victory.</li></ul>'}]
check("30 Dec: yesterday's sentence is not told again", editor.repeats("New Zealand's Tom Blundell made his second hundred of the series, giving New Zealand a chance of a famous series victory.", _yb))
check("30 Dec: a new fact about the same man is", not editor.repeats("Tom Blundell was out for 112 as New Zealand took a first-innings lead of 146.", _yb))
check("30 Dec: no edition yesterday is no problem", editor.yesterdays(__import__("datetime").date(2020, 1, 1)) == [])

_n1 = "Leeds United scored early from a penalty after a handball by Matt Crooks, led 3\u20130 by the 40th minute, then added two late goals."
check("queue 9: the same handball and penalty in other words is a repeat", editor.same_fact("Leeds United were ahead after five minutes, when Matt Crooks handled the ball and Dominic Calvert-Lewin scored the penalty.", _n1) == _n1)
check("queue 9: the same equaliser at the same minute is a repeat", editor.same_fact("Brighton levelled in the 33rd minute from the free-kick, and words were exchanged between the two benches.",
      "Brighton levelled in the 33rd minute after Omar Marmoush had given Tottenham an early lead.") is not None)
check("queue 9: 'lengthy VAR checks' twice (13 Dec) is a repeat", editor.same_fact("Both Chelsea's Cole Palmer goal and Manchester City's equaliser needed lengthy VAR checks.", "The goal stood only after lengthy VAR checks.") is not None)
check("queue 9: another penalty, another red card or a new injury is not a repeat", [editor.same_fact(*x) for x in (
      ("Hoffenheim's Adam Hlozek scored two goals, and Bayern Munich's Aleksandar Pavlovic gave away the second penalty.", "Hoffenheim won 3\u20131 after Sven Ulreich saved Fisnik Asllani's penalty; Bayern Munich dropped to 4th."),
      ("Manchester City's Gianluigi Donnarumma was left out after a series of errors.", "Everton held Manchester City to a goalless draw."),
      ("There were concerns when João Pedro was substituted after going down with another injury.", "João Pedro returned from injury with all three of Chelsea's goals."))] == [None] * 3)
_t9, _w9 = editor.tag([{"id": "football", "title": "Football", "html": f"<p>{_n1}</p>"}])
_o9, _r9 = editor.apply({}, {"add": [{"where": "e1", "text": "Matt Crooks gave away the penalty with a handball.", "why": "x", "sources": ["w1"]}]}, [dict(x) for x in _t9], _w9,
                        [{"id": "w1", "text": "Matt Crooks gave away the penalty with a handball."}], [])
check("queue 9: the editor's repeat is refused, with the reason", not _r9["applied"] and "already" in _r9["rejected"][0]["why"], _r9)
check("30 Dec: a scorecard's name and 'not out' stay apart", "Steven Smith not out" in editor._plain('<td class="name">Steven Smith<span class="dis">not out</span></td>'))
check("30 Dec: 'Of' is nobody's surname", editor.surname_only("Of the teams followed, Boston won.", "Stars Of The Night") == [])
_ps = [{"id": "big-stuff", "title": "The Big Stuff", "html": "<h3>Stars Of The Night</h3><ul><li>Jaylen Brown (PHI): 36 pts</li></ul>"}]
_cn = [{"id": f"s{i}", "sport": "nba", "text": f"Player {i}", "score": 90 - i, "milestone": False} for i in range(1, 5)]
_ts, _ws = editor.tag(_ps)
_os, _rs = editor.apply({}, {"stars": ["s1", "s3"]}, _ts, _ws, [], _cn)
check("1 Jan: on a night with one sport's candidates only, two Stars are enough", len(_rs.get("stars") or []) == 2 and not _rs["rejected"], _rs)
_cm = _cn + [{"id": "s9", "sport": "cricket", "text": "Bowler", "score": 80, "milestone": False}]
check("with a second sport on offer, three are still asked for", editor.apply({}, {"stars": ["s1", "s3"]}, [dict(x) for x in _ts], _ws, [], _cm)[1]["rejected"] != [])
# 1 Jan 2027: a true sentence on the Spurs aimed at Stat Of The Night goes under the Spurs' own game; one that fits two games, or none, is still refused
_nba = ('<table><tr class="one"><td class="aw w"><span class="cy">San Antonio</span> <span class="nk">Spurs</span></td><td>115\u201393</td><td class="hm"><span class="cy">Charlotte</span> <span class="nk">Hornets</span></td></tr>'
        '<tr class="note end"><td colspan="3"><div class="pl"><span class="t">Victor Wembanyama (SAS): 31 pts</span></div></td></tr></table>')
_ks = [{"id": "the-morning", "title": "The Morning Brief", "html": '<p class="sotn">31 points Victor Wembanyama</p>'},
       {"id": "big-stuff", "title": "The Big Stuff", "html": "<ul><li>San Antonio Spurs 115\u201393 Charlotte Hornets</li><li>Boston Celtics 115\u2013100 Chicago Bulls</li></ul>"}, {"id": "nba", "title": "NBA", "html": _nba}]
_kt, _kw = editor.tag(_ks)
_ka = [dict(x) for x in _kt]
check("1 Jan: a sentence aimed at the Stat goes under its own game", editor._add(_ka, _kw, {"where": "e1", "text": "The Spurs' Victor Wembanyama had his 19th straight game with at least 25 points."}) and "19th straight" in _ka[2]["html"] and "19th" not in _ka[0]["html"])
check("aimed at the Stat but about no game, or two, it is refused", not editor._add([dict(x) for x in _kt], _kw, {"where": "e1", "text": "Luka Doncic rested."})
      and not editor._add([dict(x) for x in _kt], _kw, {"where": "e1", "text": "The Spurs and the Celtics both won."}))

# 2 Jan 2027: the Bengals' division title was refused twice over: 'the page already says this' (it gave only the score), and no 'title' in the words
_bt = "NFL: the Cincinnati Bengals beat the Baltimore Ravens 37\u201330 in overtime to win the AFC North"
_bp = "Joe Burrow threw for 410 passing yards and four touchdowns as the Cincinnati Bengals beat the Baltimore Ravens 37\u201330 in overtime."
_bs = lambda p: [{"id": "the-morning", "title": "The Morning Brief", "html": f"<p>{p}</p>"}, {"id": "big-stuff", "title": "The Big Stuff", "html": "<h3>Key Overnight Scores</h3><ul><li>Cincinnati Bengals 37\u201330 Baltimore Ravens (OT)</li></ul>"}]  # noqa: E731
def _major(text, para):
    t, w = editor.tag(_bs(para))
    return editor.apply({}, {"add": [{"where": "major", "text": text, "why": "A division title.", "sources": ["w3"]}]}, [dict(x) for x in t], w, [{"id": "w3", "text": text}], [])
_so, _sr = _major(_bt, _bp)
check("2 Jan: a division title is a Major Event, though the page has the score", len(_sr["applied"]) == 1 and "AFC North" in _so[1]["html"], _sr)
check("the same title told already is still a repeat", _major(_bt, _bp[:-1] + " to win the AFC North.")[1]["rejected"][0]["why"] == "the page already says this")
check("a win with no title told is still a repeat", _major("NFL: the Cincinnati Bengals beat the Baltimore Ravens 37\u201330 in overtime", _bp)[1]["applied"] == [])
check("naming a division is not winning it", bool(_u("NFL: the Ravens lost to the Bengals of the AFC North", "x")) and bool(_u(_cel, "A big win.")))

_ju = "Calvert-Lewin just failed to get his toe on to James Justin's superb first-time cross."
check("2 Jan: a full name the source gives with 's still has to be given in full", editor.surname_only("Mykolenko pulled back Leeds United's Justin when he was clear.", _ju) == ['"Justin" alone: write the full name, James Justin'])
check("and the full name passes, with or without 's", not editor.surname_only("Mykolenko pulled back James Justin.", _ju) and not editor.surname_only("James Justin's cross was superb.", _ju))

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
