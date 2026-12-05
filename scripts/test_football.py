"""End-to-end tests for the assembled Football and Arsenal sections. Run: .venv/bin/python scripts/test_football.py"""
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import football, notes, rankings, settings  # noqa: E402
from kickoff.http import SourceError  # noqa: E402
from kickoff.sources import espn, feeds, fpl  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
load = lambda n: json.loads((FIX / n).read_text())  # noqa: E731
results = []


def check(name, ok, detail=""):
    ok = bool(ok)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {str(detail)[:300]}"))
    results.append(ok)


# ---- Fake ESPN: real saved data for the Premier League and Arsenal; everything else empty or broken ----
SUMMARY = {"rosters": load("espn_summary_rosters.json")["rosters"], "header": load("arsenal_summary_header.json")["header"], "pickcenter": []}


def espn_get(url, params=None, **kw):
    params = params or {}
    if "/standings" in url:
        if "/eng.1/" in url:
            return load("espn_pl_table.json")
        if "uefa.champions" in url:
            return load("espn_cl_table.json")
        raise SourceError("HTTP 404")
    if "/summary" in url:
        return SUMMARY
    if "sports.core.api" in url:
        return load("espn_core_leaders.json") if url.endswith("/leaders") else {"displayName": "Test Player"}
    if "/teams/" in url and "/schedule" in url:
        women = "/teams/19973/" in url
        if params.get("fixture"):
            return load("women_fixtures.json" if women else "arsenal_fixtures.json")
        return load("women_schedule.json") if women else (load("arsenal_schedule_pl.json") if "/eng.1/" in url else load("arsenal_schedule_all.json"))
    if "/scoreboard" in url:
        if "/eng.1/" in url:
            return {"20261031": load("espn_pl_20261031.json"), "20261101": load("espn_pl_20261101.json")}.get(params.get("dates"), {"events": []})
        return {"events": []}
    raise SourceError("unexpected url")


espn.get_json = espn_get
rankings.load = lambda today, saved=None: ({"source": "test list", "teams": ["Spain", "England"], "updated": today.isoformat()}, None)
BOOT = {"events": [{"id": 9, "is_current": True, "is_next": False, "finished": False, "deadline_time": "2026-10-31T11:00:00Z", "average_entry_score": 31},
                   {"id": 10, "is_current": False, "is_next": True, "finished": False, "deadline_time": "2026-11-06T18:30:00Z", "average_entry_score": 0}],
        "teams": [{"id": 1, "name": "Arsenal", "short_name": "ARS", "position": 1, "played": 0}],
        "elements": [{"id": 1, "first_name": "Bukayo", "second_name": "Saka", "web_name": "Saka", "team": 1, "status": "i", "news": "Thigh injury - Unknown return date",
                      "news_added": "2026-10-30T10:00:00.123456Z", "chance_of_playing_next_round": 0, "minutes": 600, "starts": 8, "selected_by_percent": "30.0"}]}
FPL_URLS = {"bootstrap-static": BOOT, "/fixtures/": [{"finished": True, "team_h": 1, "team_a": 2}] * 8,
            "/history/": {"current": []}, "/live/": {"elements": [{"id": 1, "stats": {"total_points": 5}}]},
            "/entry/1476452/event/": {"entry_history": {"event": 9, "points": 25, "overall_rank": 1000, "points_on_bench": 0, "event_transfers_cost": 0},
                                      "picks": [{"element": 1, "is_captain": True, "multiplier": 2}], "active_chip": None},
            "/entry/1476452/": {"name": "merino parade fc"},
            "/league/": {"league": {"name": "Hong Hu"}, "league_entries": [{"id": 5, "entry_id": 186059, "entry_name": "Gabi III", "player_first_name": "Dadi"}],
                         "standings": [{"league_entry": 5, "rank": 1, "event_total": 25, "total": 100}]}}


def fpl_get(url, params=None, **kw):
    for key, val in FPL_URLS.items():
        if key in url:
            return val
    raise SourceError("unexpected url")


fpl.get_json = fpl_get
BBC = (FIX / "news_bbc.xml").read_bytes()
feeds.get_bytes = lambda url, *a, **k: BBC if "bbci" in url else (_ for _ in ()).throw(SourceError("HTTP 404"))


# ---- A fake Claude that answers each kind of request ----
class Fake:
    def __init__(self):
        self.calls = []
        self.beta = NS(messages=NS(create=self._create))
        self.messages = NS(create=self._create)

    def _create(self, **kw):
        self.calls.append(kw)
        system, content = kw["system"], kw["messages"][0]["content"]
        if "matchday overview" in system:
            facts = json.loads(content[content.index("{"):])
            g = facts["game_of_the_night"]
            body = {"overview": f"The standout game was {g}."}
        elif "sort and summarise" in system:
            items = json.loads(content[content.index("["):])
            body = {"items": [{"link": i["link"], "kind": "none", "club": "", "summary": ""} for i in items]}
        else:
            facts = json.loads(content[content.index("["):])
            body = {"notes": [{"id": f["id"], "note": f"{f['home']} {f['final_score']} {f['away']}."} for f in facts]}
        return NS(stop_reason="end_turn", usage=NS(input_tokens=1000, output_tokens=100), content=[NS(type="text", text=json.dumps(body))])


DAY = date(2026, 11, 1)  # Sunday: the 8 Saturday Premier League matches
NOW = datetime(2026, 11, 2, 0, 30, tzinfo=timezone.utc)

# ---- Without Claude (free) ----
out = football.run(DAY, client=None, st={}, now=NOW)
html = " ".join(s["html"] for s in out["sections"])
check("an Arsenal section (Saka's injury only) and a Football section with the Premier League block",
      [s["id"] for s in out["sections"]] == ["arsenal", "football"] and "<h3>Premier League</h3>" in html, [s["id"] for s in out["sections"]])
check("every league that has no data is just skipped, and the failures are listed", "La Liga" not in html and any("La Liga table" in p for p in out["problems"]), out["problems"])
check("with no Claude the league blocks do not repeat the scoreboard as plain notes", "Goals:" not in html.split("<h3>Premier League</h3>")[1].split("<h3>")[0], "")
pl = html.split("<h3>Premier League</h3>")[1].split("<h3>")[0]
check("the Premier League block shows all 8 games as a scoreboard, each with its scorers, between the box and the table",
      pl.count('<li><span class="h">') == 8 and pl.index("roundup") < pl.index('class="scores"') < pl.index("<table"), pl.count('<li><span class="h">'))
check("scorers are shown under each team (Rogers for Chelsea, with the minute)", "Rogers" in pl and 'class="gh"' in pl and 'class="ga"' in pl)
check("the listed clubs are in bold in the scoreboard (Chelsea, Manchester United)", '<span class="mine">Chelsea</span>' in pl and '<span class="mine">Man Utd</span>' in pl, pl[:400])
check("the full table appears, with the top scorer, assists and clean-sheet lines under it", "<table" in html and "Top Scorer" in html and "Top CS" in html)
check("with no Claude, nothing is spent and nothing is written as AI", out["ledger"].total() == 0 and out["ledger"].rows == [])
check("on this Monday (the deadline is four days away) the FPL corner is left out altogether", "FPL Corner" not in html and "merino parade fc" not in html, html[-200:])
out_fri = football.run(date(2026, 11, 6), client=None, st={}, now=datetime(2026, 11, 5, 23, 15, tzinfo=timezone.utc))
html_fri = " ".join(x["html"] for x in out_fri["sections"])
check("on the Friday morning within 24 hours of the deadline the FPL corner is built from the (fake) public data: your team box and the Draft table", "FPL Corner" in html_fri and "merino parade fc" in html_fri and "Gabi III" in html_fri and "Deadline:" in html_fri, html_fri[-300:])
out_demo = football.run(DAY, client=None, st={}, now=NOW, demo=True)
check("in demo mode the corner shows whatever the date, so the demo page can show everything it can do", "FPL Corner" in " ".join(x["html"] for x in out_demo["sections"]))
check("injuries: Saka's thigh injury (30 Oct, 3 days old) is shown", "Injuries And Returns" in html and "Bukayo Saka" in html)
st = out["new_state"]
check("state to save: tables, clean sheets, injuries, FPL, seen news, costs", {"tables", "clean_sheets", "injuries", "fpl", "news_seen", "costs"} <= set(st), set(st))
check("the Premier League table is remembered; clean sheets were counted", "eng.1" in st["tables"] and st["clean_sheets"]["eng.1"]["keepers"], list(st))
check("the headlines are built by code, at most three", len(out["headlines"]) <= 3)
pl_block = html.split("<h3>Premier League</h3>")[1].split("<h3>")[0] if "<h3>Premier League</h3>" in html else ""
espn_real_stats = espn.get_player_stats
espn.get_player_stats = lambda lg, mid: [{"id": "7", "name": "Test Scorer", "short": "T. Scorer", "team_id": "359", "team_abbr": "ARS", "team": "Arsenal", "pos": "F", "starter": True, "goals": 2, "assists": 0, "shots_on": 3, "saves": 0, "conceded": 0, "yellow": 0, "red": 0, "own_goals": 0}]
out_pf = football.run(DAY, client=None, st={}, now=NOW)
pf_html = " ".join(s["html"] for s in out_pf["sections"])
pf_pl = pf_html.split("<h3>Premier League</h3>")[1].split("<h3>")[0]
check("the Premier League block has the best performers (the top three of the day) after the scores and before the table; a league other than the Premier League and the Champions League has none", "Best performers" in pf_pl and pf_pl.index('class="scores"') < pf_pl.index("Best performers") < pf_pl.index("<table") and "T. Scorer (ARS)" in pf_pl and pf_html.count("Best performers") == 1, pf_pl[:300])
_asked, _rr = [], espn.recent_results
_pl = [m for m in (_rr("eng.1", DAY) or []) if m.get("completed") and m.get("goals")]
espn.recent_results = lambda lg, d: [dict(m, id="it" + str(m["id"]), league="ita.1") for m in _pl] if lg == "ita.1" else _rr(lg, d)        # a Serie A day with goals
espn.get_player_stats = lambda lg, mid: (_asked.append(lg), [])[1]
_yg = football.run(DAY, client=None, st={}, now=NOW)
espn.recent_results = _rr
check("Young Guns reads the goalscorers of every league, not only the Premier League (D, 2026-11-08: a Serie A teenager must be seen)", _pl and "ita.1" in _asked, (len(_pl), sorted(set(_asked))))
espn.get_player_stats = lambda lg, mid: (_ for _ in ()).throw(SourceError("HTTP 500"))
out_pd = football.run(DAY, client=None, st={}, now=NOW)
check("if ESPN's player stats fail the rest of the block is unaffected and there is simply no Best performers heading", "Best performers" not in " ".join(s["html"] for s in out_pd["sections"]) and "<h3>Premier League</h3>" in " ".join(s["html"] for s in out_pd["sections"]) and "class=\"scores\"" in " ".join(s["html"] for s in out_pd["sections"]))
espn.get_player_stats = espn_real_stats
_fa_events = json.loads((FIX / "espn_facup.json").read_text())["20260110"]["events"]
_real_recent = espn.recent_results
espn.recent_results = lambda lg, d: [espn.parse_match(e, "eng.fa") for e in _fa_events] if lg == "eng.fa" else _real_recent(lg, d)
out_fa = football.run(DAY, client=None, st={}, now=NOW)
fa_html = " ".join(s["html"] for s in out_fa["sections"])
_fa = fa_html[fa_html.index("<h3>FA Cup"):]
check("the FA Cup has its own block in Football after the leagues: 'FA Cup · Third Round' with only the ties that matter (D, 2026-11-08): of 18 ties, the 10 with a Premier League club or an upset, Macclesfield's win over Crystal Palace among them",
      fa_html.index("<h3>Premier League</h3>") < fa_html.index("<h3>FA Cup · Third Round</h3>") and _fa.split("</ul>")[0].count("<li>") == 10 and "Macclesfield" in _fa, _fa.split("</ul>")[0].count("<li>"))
check("a big FA Cup result can be one of the three headlines, named 'FA Cup: ...', never more than three in all", len(out_fa["headlines"]) <= 3 and all(h.split(": ")[0] in ("Arsenal", "Premier League", "FA Cup", "Champions League") for h in out_fa["headlines"]), out_fa["headlines"])
espn.recent_results = lambda lg, d: [] if lg == "eng.fa" else _real_recent(lg, d)
check("with no FA Cup ties there is no FA Cup block at all", "FA Cup" not in " ".join(s["html"] for s in football.run(DAY, client=None, st={}, now=NOW)["sections"]))
espn.recent_results = _real_recent
out2 = football.run(DAY, client=None, st=st, now=NOW)
html2 = " ".join(s["html"] for s in out2["sections"])
check("run again with the saved state: the table is 'No change', and Saka's injury is not repeated",
      "No change since Sunday" in html2 and "<table" not in html2.split("Premier League")[1][:6000].split("FPL Corner")[0] and "Bukayo Saka" not in html2.split("FPL Corner")[0], html2[:300])
out3 = football.run(date(2026, 11, 4), client=None, st=st, now=datetime(2026, 11, 4, 0, 30, tzinfo=timezone.utc))
html3 = " ".join(s["html"] for s in out3["sections"])
check("a day with no games and an unchanged table says nothing about that league (D, 2026-12-06: 'No new games' is cut)", "No new games" not in html3 and "Other football leagues" not in html3 and "No change since" not in html3 and "<h3>Premier League</h3>" not in html3, html3[:300])
check("a day with games still shows the league's own heading and its table notice (the first run above)", "<h3>Premier League</h3>" in html2)
from kickoff import render as _r  # noqa: E402
check("the list of quiet leagues reads 'A', 'A and B', 'A, B and C'", [_r.join_names(x) for x in (["A"], ["A", "B"], ["A", "B", "C"], [])] == ["A", "A and B", "A, B and C", ""])
check("the saved state is not changed by a run (the caller decides)", st["tables"]["eng.1"]["published"] == "2026-11-01")

# ---- With a (fake) Claude ----
c = Fake()
out3 = football.run(DAY, client=c, st={}, now=NOW)
html3 = " ".join(s["html"] for s in out3["sections"])
labels = [x["label"] for x in out3["ledger"].rows]
check("Claude writes only the notes (Sonnet): no Opus overview is bought any more", "Premier League notes" in labels
      and settings.OVERVIEW_MODEL not in {x["model"] for x in out3["ledger"].rows} and not any("overview" in x for x in labels), labels)
pl3 = html3.split("<h3>Premier League</h3>")[1].split("<h3>")[0]
check("with Claude the order is: round-up box (8/10), scoreboard, Claude's notes with names in bold, then the table",
      "8/10" in pl3 and pl3.index("roundup") < pl3.index('class="scores"') < pl3.index("<strong>Chelsea</strong>") < pl3.index("<table"), pl3[:300])
check("the box is identical with and without Claude (it is built by code)", "8/10" in html and "Underdogs won" in html and "Best game" in html and "Favourites won" not in html and "Game of the day" not in html)
check("the cost is totalled and recorded in the monthly state", out3["new_state"]["costs"]["2026-11"]["spent"] == out3["ledger"].total() > 0 and out3["new_state"]["costs"]["2026-11"]["calls"] == len(labels))
check("news candidates are sent to Claude and remembered, so they are never sent twice",
      out3["stats"]["news_candidates"] == 0 or ("news classification" in labels and len(out3["new_state"]["news_seen"]) == out3["stats"]["news_candidates"]), out3["stats"])

_real_write = notes.write_notes
notes.write_notes = lambda client, facts: ({f["id"]: {"note": "x", "source": "plain", "problems": ["name Ajer is not in the facts"]} for f in facts}, {"input": 0, "output": 0})
_ref = football.run(DAY, client=c, st={}, now=NOW)["stats"].get("notes_refused") or []
notes.write_notes = _real_write
check("a match note refused by the checks is recorded with its reasons, never silent (6 Dec: Brentford v Man City and Monza v Como had none)",
      _ref and all(" v " in x["match"] and x["problems"] == ["name Ajer is not in the facts"] for x in _ref), _ref)

# ---- The WSL: its own block, with box, scoreboard and table, on a day that is not a Tuesday ----
plain_get = espn.get_json


def wsl_get(url, params=None, **kw):
    if "/eng.w.1/" in url:
        return load("espn_pl_table.json") if "/standings" in url else plain_get(url.replace("/eng.w.1/", "/eng.1/"), params, **kw)
    return plain_get(url, params, **kw)


espn.get_json = wsl_get
w = football.run(DAY, client=None, st={}, now=NOW)
wh = " ".join(x["html"] for x in w["sections"])
wsl = wh.split("<h3>Women's Super League</h3>")[1] if "<h3>Women's Super League</h3>" in wh else ""
check("the Women's Super League has its own block, after the Premier League, on a Sunday", wsl != "" and wh.index("<h3>Premier League</h3>") < wh.index("<h3>Women's Super League</h3>"), wh[:80])
check("the WSL block has a box, a scoreboard and a table, in that order", "roundup" in wsl and wsl.index("roundup") < wsl.index('class="scores"') < wsl.index("<table"), wsl[:200])
check("the WSL box uses its own season length (a 20-team table here: 38 rounds)", "Game week" in wsl)
check("the WSL table is remembered so the next unchanged day says so", "eng.w.1" in w["new_state"]["tables"])
espn.get_json = plain_get

# ---- Arsenal played (the Liverpool game) ----
out5 = football.run(date(2026, 11, 2), client=None, st={}, now=NOW)
ids = [s["id"] for s in out5["sections"]]
ars = next((s["html"] for s in out5["sections"] if s["id"] == "arsenal"), "")
check("when Arsenal played, an Arsenal section comes first, then Football", ids[0] == "arsenal", ids)
check("the Arsenal section has the result, the next fixtures in Singapore time and Arsenal Women", "Liverpool 0–1 Arsenal" in re.sub(r"<[^>]+>", "", ars) and "Next up</strong>" in ars and "(away) · CL" in ars and "Arsenal Women" in ars, ars[:300])
check("Arsenal's own injury news goes in the Arsenal section, not Football", "Bukayo Saka" in ars and "Bukayo Saka" not in next(s["html"] for s in out5["sections"] if s["id"] == "football").split("FPL Corner")[0])
check("the first headline is Arsenal's result", out5["headlines"][0] == "Arsenal: Liverpool 0–1 Arsenal", out5["headlines"])

# ---- International football stays out of the way when there is no break ----
check("outside an international break the section has no International Football block", "International Football" not in html3 and "International Football" not in html)

# ---- Everything broken ----
espn.get_json = lambda *a, **k: (_ for _ in ()).throw(SourceError("HTTP 500"))
fpl.get_json = lambda *a, **k: (_ for _ in ()).throw(SourceError("HTTP 500"))
feeds.get_bytes = lambda *a, **k: (_ for _ in ()).throw(SourceError("HTTP 500"))
dead = football.run(DAY, client=None, st={}, now=NOW)
check("with every source down it still returns, with no sections and a long problem list (no crash)", dead["sections"] == [] and len(dead["problems"]) >= 8, (dead["sections"], dead["problems"]))

# ---- the underdog asterisk on the results (D, 2026-11-05)
from kickoff import scoreboard as _sb
_m = {"id": "1", "home": {"id": "h", "short": "Fenerbahce", "name": "Fenerbahce"}, "away": {"id": "a", "short": "Liverpool", "name": "Liverpool"}, "home_score": 3, "away_score": 2, "details": [], "goals": []}
_plain = _sb.scores_html([dict(_m)])
_dog = _sb.scores_html([{**_m, "dog": "home"}])
check("football results: the underdog winner carries the asterisk, the other team does not, and a one-line key explains it", "Fenerbahce<span class=\"dog\"" in _dog and "Liverpool<span" not in _dog and "Underdog won" in _dog and "dog" not in _plain, _dog[:300])

# ---- the note as short paragraphs, players in bold, W/D/L (D, 2026-11-05, his red lines on the Arsenal note)
_note = ("Arsenal won 2-1 away at Slavia Prague in the Champions League. Noni Madueke scored in the 9th minute, assisted by Viktor Gy\u00f6keres, and Gy\u00f6keres added a second in the 38th minute, set up by Mikel Merino. "
         "Wiktor Nowak pulled one back for Slavia Prague in the 90th minute, with David Jur\u00e1sek providing the assist. Arsenal climbed from 9th to 3rd, on 10 points from four games. Their last five read 3 won, 2 drawn, 0 lost, and they have now gone eight unbeaten. Slavia Prague dropped from 32nd to 34th, on 1 point.")
_goals = [{"player": "Noni Madueke", "assist": "Viktor Gy\u00f6keres", "side": "away"}, {"player": "Viktor Gy\u00f6keres", "assist": "Mikel Merino", "side": "away"}, {"player": "Wiktor Nowak", "assist": "David Jur\u00e1sek", "side": "home"}]
_ps = football.split_note(football.short_form(_note), _goals, "Slavia Prague", "Arsenal")
check("the note splits into D's three paragraphs: Arsenal's goals, Slavia's goal, then the table and form", len(_ps) == 3 and _ps[0].endswith("Mikel Merino.") and _ps[1].startswith("Wiktor Nowak") and _ps[2].startswith("Arsenal climbed"), _ps)
check("the record is short: '3 won, 2 drawn, 0 lost' reads 3W 2D 0L, and '3 wins, 2 draws and 0 defeats' too", "3W 2D 0L" in _ps[2] and football.short_form("3 wins, 2 draws and 0 defeats") == "3W 2D 0L")
_m = {"home": {"name": "Slavia Prague", "short": "Slavia Prague"}, "away": {"name": "Arsenal", "short": "Arsenal"}, "goals": _goals}
_hh = football._paragraphs({"1": {"note": _note}}, {"1": _m})
check("three <p>, players and teams in bold (Noni Madueke, Gy\u00f6keres alone, Wiktor Nowak, Arsenal)", _hh.count("<p>") == 3 and all(f"<strong>{n}</strong>" in _hh for n in ("Noni Madueke", "Gy\u00f6keres", "Wiktor Nowak", "Arsenal", "Slavia Prague")), _hh[:400])
check("a one-sentence note stays one paragraph", football.split_note("Arsenal won 1-0.", _goals, "A", "B") == ["Arsenal won 1-0."])

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
