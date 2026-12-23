"""Tests for one home per item (kickoff/onehome.py, queue item 1) and the gate's silent events (queue item 8). Offline. Run: .venv/bin/python scripts/test_onehome.py"""
import json
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import bigstuff, daily, events, gate, morning, onehome  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok and detail != "":
        print("   ", detail)


def page(stars, stat="", standouts=(), extra=""):
    big = "<h3>Key Overnight Scores</h3><ul><li>A 1–0 B</li></ul>" + ("<h3>Stars Of The Night</h3>" + bigstuff._list_gold(stars) if stars else "")
    return {"sections": [{"id": "the-morning", "html": f'<p class="lede">x</p>{extra}' + stat}, {"id": "big-stuff", "html": big},
                         {"id": "nba", "html": "<p>games</p>" + ('<h4>Standouts</h4><ul class="standouts">' + "".join(standouts) + "</ul>" if standouts else "") + "<h3>Standings</h3>"}]}


html = lambda e, i: next(s["html"] for s in e["sections"] if s["id"] == i)  # noqa: E731
STAT = '<div class="callout"><p class="sotn"><span class="big">40<span class="unit"> pts</span></span> Devin Booker (PHX): 40 pts, 7 ast</p></div>'
BOOKER, GIDDEY = "Devin Booker (PHX): 40 pts, 7 ast", "Josh Giddey (CHI): 14 pts, 10 reb, 14 ast"
ed = page([BOOKER, GIDDEY], STAT, ['<li>LaMelo Ball (MIN): 39 pts</li>', '<li>Devin Booker (PHX): <span class="hl">40 pts</span>, 7 ast</li>', "<li>Josh Giddey (CHI): 14 pts, 10 reb, 14 ast (triple-double)</li>"])
out = onehome.same_day(ed)
check("23 Dec: the Stat's performance leaves the Stars, the others stay", "Booker" not in html(out, "big-stuff") and "Giddey" in html(out, "big-stuff"))
check("the NBA's Standouts drop the Stars and the Stat, and keep the rest", "Booker" not in html(out, "nba") and "Giddey" not in html(out, "nba") and "LaMelo Ball" in html(out, "nba"), html(out, "nba"))
check("every Star is remembered for tomorrow, the one that moved included", out["told"]["stars"] == [BOOKER, GIDDEY], out["told"])
gone = onehome.same_day(page([BOOKER], STAT, ["<li>Devin Booker (PHX): 40 pts, 7 ast</li>"]))
check("a list that empties takes its heading with it; the rest of the section stays",
      "Stars Of The Night" not in html(gone, "big-stuff") and "Key Overnight Scores" in html(gone, "big-stuff") and "Standouts" not in html(gone, "nba") and "Standings" in html(gone, "nba"))
kept = onehome.same_day(page([GIDDEY], "", ["<li>Josh Giddey (CHI): 14 pts, 10 reb, 14 ast</li>", '<li class="ednote">Giddey did it by half-time.</li>']))
check("a Standout with the editor's sentence under it stays: the sentence needs it", "10 reb, 14 ast" in html(kept, "nba"))
gw = onehome.same_day(page([GIDDEY], "", ["<li>Josh Giddey (CHI): 14 pts, 10 reb, 14 ast, the game-winner with 1.2s left</li>"]))
check("a game-winner stays: the Star line does not say it", "game-winner" in html(gw, "nba"))
check("the same person with another number is not the Stat", not onehome.is_stat("Devin Booker (PHX): 140 pts", STAT) and not onehome.is_stat("LaMelo Ball (MIN): 40 pts", STAT))
gill = '<p class="sotn"><span class="big">172<span class="unit"> runs</span></span> Shubman Gill made 172 not out from 157 balls.</p>'
check("Claude's sentence counts too (Gill's 172*)", onehome.is_stat("Shubman Gill (IND): 172* (157), 22×4 v SL", gill))
check("an edition with nothing to move comes back as it was", onehome.same_day(page([], ""))["sections"] == page([], "")["sections"])

# across days
SIN = "Javokhir Sindarov: beat Gukesh in game 12 of the World Championship, leads 7–5"
perfs = [events.perf("chess", SIN, 90), events.perf("nba", BOOKER, 80), {"kind": "result", "text": SIN}]
check("10 Dec: a Star of yesterday's edition is not a Star again; a result and a new Star pass", [e["text"] for e in onehome.fresh(perfs, page([SIN]))] == [BOOKER, SIN])
check("yesterday's Star that had moved to the Stat counts too", [e["text"] for e in onehome.fresh(perfs, out)] == [SIN, SIN])
check("no previous edition: nothing is dropped", onehome.fresh(perfs, None) == perfs)
CUP = "NBA Cup: Boston Celtics won the final against San Antonio Spurs."
d1 = page([], extra=morning.running_html([CUP, "Boston Celtics have won 5 in a row."]))
check("a finished result in Running Stories is remembered, a streak is not", morning.finished_told(d1) == [CUP], morning.finished_told(d1))
check("and it is still remembered on day three, when day two did not show it", morning.finished_told({**page([]), "told": {"finished": [CUP]}}) == [CUP])

NOW, DAY = datetime(2026, 12, 13, 22, 15, tzinfo=timezone.utc), date(2026, 12, 14)
cup_feed = {"events": [{"date": "2026-12-13T01:00Z", "competitions": [{"notes": [{"headline": "NBA Cup Championship"}], "status": {"type": {"state": "post"}}, "competitors": [
    {"homeAway": "home", "team": {"displayName": "San Antonio Spurs"}, "winner": False}, {"homeAway": "away", "team": {"displayName": "Boston Celtics"}, "winner": True}]}]}]}
fetch = lambda url, params=None: cup_feed if "scoreboard" in url and "nba" in url and (params or {}).get("dates") == "20261213" else {}  # noqa: E731
first = morning.build({}, NOW, DAY, NOW, fetch=fetch, tables={}, prev=None)
again = morning.build({}, NOW, DAY, NOW, fetch=fetch, tables={}, prev=d1)
check("14 Dec: the NBA Cup final is a Running Story the first morning and not the next", CUP in first["html"] and CUP not in again["html"] and first["finished"] == [CUP] and again["finished"] == [CUP],
      (first["html"][-200:], again["html"][-200:]))

# Running Stories against Teams You Follow
rows = [{"name": "Boston Celtics", "next": "Next: v Atlanta Hawks, today 8am"}, {"name": "San Antonio Spurs", "next": "Next: at Memphis Grizzlies, today 10:30am"}]
semis = "NBA Cup semi-finals: Boston Celtics v Atlanta Hawks (today 8am) and San Antonio Spurs v Memphis Grizzlies (today 10:30am)."
check("9 Dec: a line whose every game is a followed team's Next at the same time goes", morning.in_teams(semis, rows))
check("one game not in Teams You Follow, or another time: the line stays", not morning.in_teams(semis, rows[:1]) and not morning.in_teams(semis.replace("10:30am", "9am"), rows))
check("a final always keeps its line (D, 12 Dec)", not morning.in_teams("NBA Cup final: San Antonio Spurs v Boston Celtics, today 9am.", [{"name": "Boston Celtics", "next": "Next: v San Antonio Spurs, today 9am"}]))
check("a streak or a title race is not a game", not morning.in_teams("Boston Celtics have won 10 in a row.", rows))

# the previous edition is one BEFORE the day
with tempfile.TemporaryDirectory() as td:
    for d_ in ("2026-12-21", "2026-12-22", "2026-12-23"):
        (Path(td) / f"{d_}.json").write_text(json.dumps({"date": d_}))
    check("a rebuild compares with yesterday, never with today's own file", onehome.last_edition(date(2026, 12, 23), Path(td))["date"] == "2026-12-22")
    check("the first edition ever has none", onehome.last_edition(date(2026, 12, 21), Path(td)) is None)

# through the whole build
adapter = ("nba", "NBA", lambda n, d, s: {"sections": [{"id": "nba", "title": "NBA", "html": f"<h4>Standouts</h4><ul><li>{BOOKER}</li><li>LaMelo Ball (MIN): 39 pts</li></ul>"}], "state": {},
                                         "events": [events.perf("nba", BOOKER, 90), events.perf("nba", GIDDEY, 85)]})
built = daily.build_edition(NOW, DAY, {}, [adapter], prev=page([GIDDEY]))
b_ = built["edition"]
check("build_edition: yesterday's Star is left out, today's is not repeated in the NBA section, and nothing is reported as a problem",
      "Giddey" not in html(b_, "big-stuff") and "Booker" in html(b_, "big-stuff") and "Booker" not in html(b_, "nba") and "LaMelo" in html(b_, "nba") and built["problems"] == [], built["problems"])
real = onehome.same_day
onehome.same_day = lambda e: 1 / 0
broken = daily.build_edition(NOW, DAY, {}, [adapter])
onehome.same_day = real
check("a fault here never costs the edition: it goes out as it was, and is reported", "Booker" in html(broken["edition"], "nba") and any(p.startswith("one home") for p in broken["problems"]))

# Stat Of The Night by code reads a cricketer's figures
star = lambda *t: {"big-stuff": {"html": "<h3>Stars Of The Night</h3>" + bigstuff._list_gold(t)}}  # noqa: E731
s1 = morning.stat_plain(star("Smriti Mandhana (IND-W): 137 (117), 15×4, 2×6 v SA-W", BOOKER))
check("23 Dec: the first Star's 137 (117) is the Stat, not the NBA line under it", (s1["big"], s1["unit"]) == ("137", "runs") and "Mandhana" in s1["line"], s1)
check("a not-out hundred and a five-for too", morning.stat_plain(star("A B (IND): 112* (127) v SL"))["big"] == "112" and morning.stat_plain(star("A B (IND): 5/60 (20 ov, 3.0 econ) v SL"))["big"] == "5/60")
whole = morning.build(star("Smriti Mandhana (IND-W): 137 (117), 15×4 v SA-W"), NOW, DAY, NOW, fetch=lambda *a: {}, tables={})
check("the box shows '137 runs'", '<span class="big">137<span class="unit"> runs</span></span>' in whole["html"], whole["html"][-300:])

# the gate's silent events
check("queue 8: an event on with nothing shown is named for the run log, and never becomes a line in the message",
      gate.silent({"around": {"silent": ["BWF World Tour Finals"]}}) == ["On but nothing shown: BWF World Tour Finals"] and gate.silent({}) == [] and gate.silent({"around": {}}) == [])
print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
