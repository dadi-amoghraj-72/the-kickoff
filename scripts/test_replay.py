"""The replay gate (scripts/replay.py) and the pre-send gate (kickoff/gate.py), plus the plain fallbacks: never a hole."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from kickoff import gate, morning, record  # noqa: E402
import replay  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  -> {detail}"))


# the real saved days: nothing published may now be refused
lines = []
check("replay of the saved days: no published sentence is refused by today's checks", replay.run(out=lines.append) == 0, "\n".join(lines[-12:]))

# the mechanism, on a made-up day
facts = {"football": "Ibrahim Mbaye scored for Aston Villa. Aston Villa 3–3 Crystal Palace"}
record.add("opening", {"opening": "Ibrahim Mbaye scored as Aston Villa drew 3–3 with Crystal Palace.", "wry": ""}, facts, {"clubs": ["Aston", "Villa", "Crystal", "Palace"]}, [])
record.add("opening", {"opening": "Erling Haaland scored 9.", "wry": ""}, facts, {"clubs": []}, [])          # recorded as accepted, but today's check refuses it
body = record.take()
with tempfile.TemporaryDirectory() as d:
    (Path(d) / "2026-12-01.json").write_text(json.dumps(body))
    got = []
    n = replay.run(d, out=got.append)
    check("a sentence that passed then and is refused now is a regression; a good one is not", n == 1 and "Haaland" in got[0], got)
    check("--accept marks it as meant, and the replay then passes", replay.run(d, accept=True, out=got.append) == 0 and replay.run(d, out=got.append) == 0)
check("the facts of a run are stored once", len(body["facts"]) == 1 and len(body["records"]) == 2)

# never a hole: the plain versions
content = {"big-stuff": {"html": "<h3>Key Overnight Scores</h3><ul><li>Tottenham Hotspur <span>1–1</span> Arsenal</li><li>Real Betis 6–5 Atlético Madrid</li></ul>"
                                 "<h3>Stars Of The Night</h3><ul><li>WR Hubert Kós (Hungary), Men's 200m backstroke (short course), 1:44.40</li>"
                                 "<li>Brock Purdy (SF): 308 passing yards, 4 TD v NYG</li></ul>"},
           "on-today": {"html": "<h3>Don't Miss</h3><ul><li>8am NBA: Los Angeles Lakers at Oklahoma City Thunder</li></ul>"}}
rows = [{"name": "Boston Celtics", "last": "W 117–103 at Detroit Pistons (6 Dec)", "new": True}, {"name": "Arsenal", "last": "D 1–1 at Tottenham Hotspur (7 Dec)", "new": True}]
op = morning.opening_plain(content, rows, [])
check("the plain opening: the night's first scores, the followed teams, what is on today",
      op == "Real Betis 6–5 Atlético Madrid. Boston Celtics won 117–103 at Detroit Pistons; Arsenal drew 1–1 at Tottenham Hotspur. "
            "Today: 8am NBA: Los Angeles Lakers at Oklahoma City Thunder.", op)
_live = {**content, "on-today": {"html": "<h3>Don't Miss</h3><ul><li>Under way NFL: Buffalo Bills at Denver Broncos</li></ul><ul><li>7:30am Cricket: Australia v New Zealand · 3rd Test</li></ul>"}}
_opl = morning.opening_plain(_live, rows, [])
check("26 Dec: the plain opening names the next event, never a game already under way", _opl.endswith("Today: 7:30am Cricket: Australia v New Zealand · 3rd Test.") and "Under way" not in _opl, _opl)
_only = {**content, "on-today": {"html": "<ul><li>Under way NFL: Buffalo Bills at Denver Broncos</li></ul>"}}
check("26 Dec: with only games under way the opening has no Today sentence", "Today:" not in morning.opening_plain(_only, rows, []) and morning.opening_plain(_only, rows, []) != "")
_wsl = {"big-stuff": {"html": '<h3>Key Overnight Scores</h3><p class="subhead">Football</p><p class="subhead comp">Premier League</p><ul><li>Arsenal <span>3–2</span> Manchester United</li></ul>'
                             '<p class="subhead comp">Women&#x27;s Super League</p><ul><li>Manchester City <span class="n">5–1</span> Everton</li></ul><p class="subhead">NBA</p><ul><li>Los Angeles Lakers 114–106 Denver Nuggets</li></ul>'}}
_op = morning.opening_plain(_wsl, [{"name": "Arsenal", "last": "W 3–2 v Manchester United (21 Dec)", "new": True}], [])
check("21 Dec: the plain opening names a football score's competition (the women's 5–1 is not read as the men's); other sports stay bare",
      _op.startswith("Women's Super League: Manchester City 5–1 Everton; Los Angeles Lakers 114–106 Denver Nuggets."), _op)
check("the plain stat: the first Star with a figure, never short-course swimming", morning.stat_plain(content) == {"big": "308", "unit": "passing yards", "line": "Brock Purdy (SF): 308 passing yards, 4 TD v NYG"},
      morning.stat_plain(content))
_gold = {"big-stuff": {"html": '<h3>Stars Of The Night</h3><ul><li>Giannis Antetokounmpo (MIA): <span class="n">33 pts</span>, <span class="n">10 reb</span></li></ul>'}}
check("22 Dec: no space before a comma where a gold figure ends", (morning.stat_plain(_gold) or {}).get("line") == "Giannis Antetokounmpo (MIA): 33 pts, 10 reb", morning.stat_plain(_gold))
check("the plain Watch Tonight: the day's first line", "Los Angeles Lakers at Oklahoma City Thunder" in morning.watch_plain(morning.today_items(content["on-today"]["html"])))
check("a trailing bracket or tag is cleaned off, not refused", morning.tidy("Arsenal drew 1–1.</br>") == "Arsenal drew 1–1." and morning.tidy("He scored 35 points.}") == "He scored 35 points.")
check("markup inside a reply is refused (trailing junk is cleaned off first)", morning.check_piece({"opening": "Arsenal drew {score} 1–1.", "wry": ""}, {"x": "Arsenal drew 1–1"}, {"piece": "opening"}) != [])
_cf = {"x": "Georgia Plimmer (NZ-W): 112* (127), 12x4 v BAN-W; New Zealand W v Bangladesh W"}
check("19 Dec: a feed code such as NZ-W in a Morning piece is refused; the team's name is fine",
      any("feed code" in p for p in morning.check_piece({"big": "112", "unit": "runs", "line": "Georgia Plimmer made 112 not out for NZ-W against BAN-W."}, _cf, {"piece": "stat"}))
      and not any("feed code" in p for p in morning.check_piece({"big": "112", "unit": "runs", "line": "Georgia Plimmer made 112 not out for New Zealand against Bangladesh."}, _cf, {"piece": "stat"})))

# the gate
good ={"sections": [{"id": "the-morning", "html": '<p class="lede">Arsenal drew 1–1 at Tottenham Hotspur last night.</p><p class="sotn">308 yards</p>'},
                     {"id": "big-stuff", "html": "<h3>Stars Of The Night</h3><ul><li>Brock Purdy (SF): 308 passing yards</li></ul>"},
                     {"id": "on-today", "html": '<div class="callout">Watch Tonight</div><ul><li>8am NBA: Los Angeles Lakers at Oklahoma City Thunder</li></ul>'}]}
check("the gate: a good edition says nothing", gate.check(good) == [], gate.check(good))
bad = json.loads(json.dumps(good))
bad["sections"][0]["html"] = '<p class="sotn">88th minute}&lt;/br&gt;</p>'
bad["sections"][2]["html"] = "<ul><li>8am NBA: Los Angeles Lakers at Oklahoma City Thunder</li></ul>"
g = gate.check(bad)
check("the gate: a missing opening, a missing Watch Tonight and stray text are each named in plain words",
      "Missing today: the opening" in g and "Missing today: Watch Tonight" in g and any(x.startswith("Check today: stray text") for x in g), g)


nostory = json.loads(json.dumps(good)); nostory["story"] = {"pool": 40, "picked": 0, "why": ["attempt 1: ..."]}
check("the gate: no Story Of The Day is named (9-10 Dec 2026: none two mornings running, silently)",
      "Missing today: Story Of The Day (every pick was refused)" in gate.check(nostory) and gate.check({**good, "story": {"pool": 40, "picked": 1}}) == [], gate.check(nostory))

_noreply = {**nostory, "story": {"pool": 40, "picked": 0, "why": ["attempt 1: no reply"]}}
check("22 Dec: when Claude never answered, the gate does not say the picks were refused", "Missing today: Story Of The Day (no answer from Claude)" in gate.check(_noreply) and not any("refused" in x for x in gate.check(_noreply)), gate.check(_noreply))

# the true catches: real refused replies from data/claude_log, kept for good (the log keeps 30 days). However a rule is narrowed, these stay refused.
_fns = record.checks()
for _c in json.loads((ROOT / "scripts" / "fixtures" / "true_catches.json").read_text()):
    _now = _fns[_c["piece"]](_c["reply"], _c["facts"], {**_c["ctx"], "piece": _c["piece"]})
    check(f"a true catch stays refused ({_c['day']} {_c['piece']}: {str(_c['reply'])[:60]}...)", _now, _c["why"])
# the reading-time cap (queue item 5, built 25 Dec 2026)
_long = {**good, "sections": [{**x, "title": x["id"]} for x in good["sections"]] + [{"id": "nba", "title": "NBA", "html": "<p>" + "word " * (230 * gate.MAX_MINUTES) + "</p>"}]}
check("an edition over the cap is named with its longest sections; one at the cap is not",
      gate.too_long(_long)[0].startswith(f"Long read: {gate.MAX_MINUTES + 1} min (cap {gate.MAX_MINUTES}). Longest: NBA {230 * gate.MAX_MINUTES} words")
      and gate.too_long({"sections": [_long["sections"][-1]]}) == [], gate.too_long(_long))
check("the cap never reaches D's message", gate.check(_long) == [], gate.check(_long))
from kickoff import notes as _notes
check("1 Jan: an empty citation mark is taken out of any reply", _notes.CITATION.sub("", '{"line": "a win at the Charlotte Hornets.\u3010\u3011"}') == '{"line": "a win at the Charlotte Hornets."}')
check("1 Jan: a quoted name in a headline is in the facts, and so is the Big Bash League; an invented one is not",
      _notes.check_note("Billy Loughnane has been likened to Ronnie O'Sullivan.", {"t": "'Ronnie O'Sullivan of racing' Billy Loughnane caps record year"}) == []
      and _notes.check_note("Ben Stokes made 59 in the Big Bash League.", {"t": "BBL: Ben Stokes 59"}) == [] and _notes.check_note("He was likened to Steve Davis.", {"t": "'Ronnie O'Sullivan of racing'"}))
check("1 Jan: a score that ends a sentence is checked too", _notes.SCORE.findall("They won 9-0. Then 3-1") == [("9", "0"), ("3", "1")] and _notes.SCORE.findall("at 7.5-5.5") == [])

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
