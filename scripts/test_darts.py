"""Tests for the PDC World Championship section (kickoff/darts.py, D 2026-11-30), on the REAL 2025/26 Wikipedia page and the 2026/27 page before its draw.
Run: .venv/bin/python scripts/test_darts.py"""
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import darts, fixtures  # noqa: E402

results = []


def check(name, ok, detail=""):
    ok = bool(ok)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {str(detail)[:300]}"))
    results.append(ok)


T = (ROOT / "tests/fixtures/darts/2026.wiki").read_text()
DRAFT = (ROOT / "tests/fixtures/darts/2027-draft.wiki").read_text()
U = timezone.utc

g = darts.schedule(T, 2026)
check("all 127 matches read, every round", len(g) == 127 and [sum(1 for m in g if m["round"] == r) for r in darts.ORDER] == [64, 32, 16, 8, 4, 2, 1], len(g))
m1 = g[0]
check("match 1: Merk beat Huybrechts 3-1, averages, sets, 19:00 GMT on 11 Dec 2025",
      m1["winner"] == 2 and m1["score"] == (1, 3) and m1["avg2"] == 89.73 and m1["sets"][0] == (2, 3) and m1["start"] == datetime(2025, 12, 11, 19, 0, tzinfo=U), m1)
check("the final: Littler 7-1 van Veen on 3 Jan 2026", g[-1]["round"] == "F" and g[-1]["p1"] == "Luke Littler" and g[-1]["score"] == (7, 1) and g[-1]["start"].date() == date(2026, 1, 3))
wo = next(m for m in g if m["no"] == 72)
check("a walkover: Clayton through, 'w/o' for sets, no averages", wo["walkover"] and wo["winner"] == 1 and darts._sides(wo)[0][2] == "w/o", wo)
check("'(darts player)' is taken off names", not any("(" in (m["p1"] + m["p2"]) for m in g))
sd = darts.seeds(T)
check("32 seeds, Littler 1, Humphries 2", len(sd) == 32 and sd["Luke Littler"] == 1 and sd["Luke Humphries"] == 2, len(sd))
check("short names: 'L. Littler', 'M. van Gerwen', one name stays", darts.short("Luke Littler") == "L. Littler" and darts.short("Michael van Gerwen") == "M. van Gerwen" and darts.short("Paolo") == "Paolo")
check("the page year: Dec 2026 is the 2027 championship, Jan 2027 too", darts.season_of(date(2026, 12, 11)) == 2027 and darts.season_of(date(2027, 1, 3)) == 2027)
check("the window: 10 Dec to 5 Jan only (1 Jan 2027: the final can end after the 4 Jan build)", darts.in_window(date(2026, 12, 10)) and darts.in_window(date(2027, 1, 5)) and not darts.in_window(date(2026, 12, 9)) and not darts.in_window(date(2027, 1, 6)))

# the opening night, seen at 7:30am SGT on Friday 12 Dec 2025
h, uids, champ = darts.block(T, datetime(2025, 12, 11, 23, 30, tzinfo=U), ())
check("opening night: one table, first round, 4 of 64 played, the four matches", "First Round" in h and "4 of 64 played" in h and len(uids) == 4 and h.count('class="dt-w"') == 4, uids)
check("winner first and in bold row, seed in brackets: 'L. Littler [1]' then 'D. Labanauskas'", re.search(r'dt-w"><td class="dt-pl">L\. Littler \[1\]</td><td class="dt-s">3</td><td class="dt-av">101\.54', h), h[:400])
check("the loser row carries his sets and average", 'D. Labanauskas</td><td class="dt-s">0</td><td class="dt-av">95.25' in h)
check("no champion line before the final", champ is None)
h2, uids2, _ = darts.block(T, datetime(2025, 12, 11, 23, 30, tzinfo=U), uids)
check("shown once: the next edition with the same matches seen shows nothing", h2 == "" and uids2 == [], uids2)
# a busy day: a seed out and the best average
h, uids, _ = darts.block(T, datetime(2025, 12, 16, 23, 30, tzinfo=U), ())
check("Seed Out written by code: 'Seed Out: C. Menzies [26] lost 2–3 to Charlie Manby.'", "Seed Out: C. Menzies [26] lost 2–3 to Charlie Manby." in h, re.findall(r"<li>([^<]*)", h))
check("Best Average of the day", "Best Average: Justin Hood 99.59 against Nick Kenny." in h, re.findall(r"<li>([^<]*)", h))
# the morning after the last 16: the quarter-finals to come, faded, with their SGT times
h, _, _ = darts.block(T, datetime(2025, 12, 30, 23, 30, tzinfo=U), ())
check("from the last 16: the quarter-finals still to come are shown, faded", "Quarter-finals" in h and h.count("dt-fut dt-w") == 4, h.count("dt-fut"))
check("their times in Singapore time: Thu 8:30pm (12:30 GMT), Fri 3am (19:00 GMT)", re.findall(r'dt-when" rowspan="2">([^<]*)', h) == ["Thu 8:30pm", "Thu 8:30pm", "Fri 3am", "Fri 3am"], re.findall(r'dt-when" rowspan="2">([^<]*)', h))
check("a result after this morning is never shown early (no quarter-final score)", "4 of 4 played" not in h)
# the final
h, _, champ = darts.block(T, datetime(2026, 1, 3, 23, 30, tzinfo=U), ())
check("the final: its own table, 'Best of 13 sets', and the champion line for the headlines",
      "World Championship · Final" in h and "Best of 13 sets" in h and champ == "Darts: Luke Littler won the PDC World Championship, 7–1 against Gian van Veen", champ)
# a session over but no result on the page yet
late = T.replace("| 04 || '''[[Madars Razma]]''' 89.07 || {{dart score|3|1}} || [[Jamai van den Herik]] 81.33", "| 04 || [[Madars Razma]] || || [[Jamai van den Herik]]")
h, uids, _ = darts.block(late, datetime(2025, 12, 12, 1, 30, tzinfo=U), ())
check("a match with no result 6 hours after its session began: named in a grey 'not on the source yet' line", "Not on the source yet" in h and "M. Razma v J. van den Herik" in h and len(uids) == 3, (uids, h[-300:]))
# the 2026/27 page before the draw: nothing to show, no error
check("the 2027 page before its draw: 127 slots read, nothing shown", len(darts.schedule(DRAFT, 2027)) == 127 and darts.block(DRAFT, datetime(2026, 12, 11, 23, 30, tzinfo=U), ())[0] == "")


class Src:
    def __init__(self, text):
        self.text, self.asked = text, []

    def wikitext(self, title):
        self.asked.append(title)
        return self.text


s = Src(T.replace("2025", "2026").replace("2026 PDC", "2027 PDC"))
html, uids, champ, title = darts.run(Src(T), datetime(2026, 11, 29, 23, 0, tzinfo=U))
check("out of season (30 Nov): nothing, and the page is not even asked for", html == "" and title == "2027 PDC World Darts Championship")
src = Src(DRAFT)
darts.run(src, datetime(2026, 12, 11, 23, 30, tzinfo=U))
check("on 12 Dec 2026 the 2027 page is read", src.asked == ["2027 PDC World Darts Championship"], src.asked)
boom = Src(None)
boom.wikitext = lambda t: (_ for _ in ()).throw(RuntimeError("down"))
check("a page that fails: nothing, no error", darts.run(boom, datetime(2026, 12, 11, 23, 30, tzinfo=U))[0] == "")

# queue item 8: was the darts played in the last day (then its matches should show)?
_ps = Src(T.replace("2026", "2027").replace("2025", "2026"))
check("a session that ended this morning counts as played; before the first session, and out of season, nothing does",
      darts.played_lately(_ps, datetime(2026, 12, 12, 1, 30, tzinfo=U)) and not darts.played_lately(_ps, datetime(2026, 12, 11, 10, 0, tzinfo=U)) and not darts.played_lately(_ps, datetime(2026, 11, 29, 23, 0, tzinfo=U)))
check("a page that fails is not a miss", darts.played_lately(boom, datetime(2026, 12, 12, 1, 30, tzinfo=U)) is False)

# On Today: the sessions in the window (the 2025/26 page read as if a year later is not needed: the code reads the page for today's season)
s25 = Src(re.sub(r"\{\{dart score\|\d+\|\d+\}\}", "", T))          # the page before play: no scores
now = datetime(2025, 12, 12, 0, 0, tzinfo=U)                   # 8am SGT, Friday 12 Dec 2025
fx = [f for f in fixtures.darts_sessions(s25, now, now + timedelta(hours=24), 4)]
check("On Today: the afternoon (8:30pm SGT) and evening (3am SGT) sessions, as 'World Championship · First Round (4 matches)'",
      [f["when"].hour for f in fx] == [12, 19] and fx[0]["text"] == "Darts: World Championship · First Round (4 matches)", [(f["when"], f["text"]) for f in fx])
check("asked for the 2026 page in December 2025", s25.asked[-1] == "2026 PDC World Darts Championship", s25.asked)
now = datetime(2026, 1, 2, 23, 30, tzinfo=U)
fx = fixtures.darts_sessions(Src(T.replace("{{dart score|7|1}}", "")), now, now + timedelta(hours=24), 5)
check("the final named, ranked as a final", fx and fx[0]["stage"] == "final" and "Final · L. Littler v G. van Veen" in fx[0]["text"], [(f["text"], f["stage"]) for f in fx])
now = datetime(2025, 12, 14, 0, 0, tzinfo=U)
check("the week ahead (watch): first-round sessions are left out", fixtures.darts_sessions(Src(T), now, now + timedelta(days=6), 0, watch=True) == [])

# 18 Dec 2026: a BBC feed line retold the 17 Dec table (matches 1-39 shown before; 40-46 new on the 18 Dec page)
W27 = (ROOT / "tests/fixtures/darts/2027-18dec.wiki").read_text()
now = datetime(2026, 12, 17, 22, 15, tzinfo=U)
old, new = darts.old_players(W27, now, [f"darts:2027:{i}" for i in range(1, 40)])
check("old players: Humphries, Rock, van Barneveld, Hayter (shown 17 Dec); Bunting is new", {"humphries", "rock", "barneveld", "hayter"} <= old and "bunting" in new and "bunting" not in old, (sorted(old), sorted(new)))
check("the 18 Dec line about yesterday's results is a retelling",
      darts.retells("At the World Darts Championship, Luke Humphries and Van Barneveld won their matches, with Barneveld beating Hayter, while Josh Rock was beaten in a surprise.", old, new))
check("a line about a new result is kept, even if it names an old player too",
      not darts.retells("Bunting wins scrappy affair to reach round two", old, new) and not darts.retells("Bunting joins Humphries in round two", old, new))

# 19 Dec 2026: the page moved to {{PDCFlag|Name|avg=..|b=1}} cells and the table printed scores with no names or averages
_PF = "\n".join([
    "{{hidden begin|title=Friday, 18 December 2026}}",
    '{| class="wikitable"',
    "|+ '''Afternoon session (12:30 [[Greenwich Mean Time|GMT]])'''",
    "|-",
    "| '''51''' || rowspan=\"2\" | 1 || {{PDCFlag|Peter Wright|avg=89.00}} || {{dart score|1|3}} || {{PDCFlag|Henry Coates|avg=99.17|b=1}} || {{dart score|1|3}} || {{dart score|1|3}} || {{dart score|3|1}} || {{dart score|0|3}} || {{n/a}}",
    "|-",
    "| '''41''' || {{PDCFlag|Mensur Suljović|avg= 88.20|b=1}} || {{dart score|3|0}} || {{PDCFlag|Stef Kosters |avg=81.74|flag=NED}} || {{dart score|3|1}} || {{dart score|3|0}} || {{dart score|3|0}} || colspan=2{{n/a}}",
    "|}",
    "{{hidden end}}"])
_pf = darts.schedule(_PF, 2027)
check("PDCFlag cells: names, averages and the winner are read (Coates beat Wright 3-1, 99.17)",
      [(m["p1"], m["p2"], m["avg1"], m["avg2"], m["winner"]) for m in _pf] == [("Peter Wright", "Henry Coates", 89.0, 99.17, 2), ("Mensur Suljović", "Stef Kosters", 88.2, 81.74, 1)], _pf)
_ph = darts.round_table("1", _pf, {}, 2)
check("PDCFlag cells: the table shows the names", "H. Coates" in _ph and "P. Wright" in _ph and '<td class="dt-pl"></td>' not in _ph, _ph[:400])

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
