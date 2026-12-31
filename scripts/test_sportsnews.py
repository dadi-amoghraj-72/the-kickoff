"""Tests for the other sports' news (kickoff/sportsnews.py): D, 2026-11-30: a story told once in seven days (Claude sees what was already told), star quotes and
coordinators allowed. Run: .venv/bin/python scripts/test_sportsnews.py"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import notes, sportsnews  # noqa: E402

results = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {str(detail)[:300]}"))
    results.append(bool(ok))


NOW = datetime(2026, 11, 29, 22, 0, tzinfo=timezone.utc)
item = lambda t, link, h=3: {"title": t, "text": t, "link": link, "source": "ESPN", "published": NOW - timedelta(hours=h)}  # noqa: E731
fetched = {"NBA": [item("Wizards fire coach Brian Keefe after latest blowout loss", "w")], "F1": [item("F1 confirms V8 engines from 2030", "v8")], "NFL": [], "Cricket": []}
st = {"seen": {}, "told": [{"sport": "F1", "names": [], "text": "F1 bosses have agreed V8 turbo hybrid engines from 2030.", "at": (NOW - timedelta(days=2)).isoformat()},
                           {"sport": "F1", "names": [], "text": "Old story", "at": (NOW - timedelta(days=9)).isoformat()}]}
asked = {}


def fake(client, system, schema, listing, model=None):
    asked["system"], asked["listing"] = system, listing
    return {"picks": [{"n": 1, "summary": "The Wizards have sacked their coach, Brian Keefe, after another heavy defeat."}]}, {"input": 10, "output": 5}


notes.call_json = fake
items, new_st, _ = sportsnews.find(object(), NOW, st, fetched)
check("Claude sees the stories already told this week", "ALREADY TOLD:" in asked["listing"] and "V8 turbo hybrid" in asked["listing"], asked.get("listing"))
check("a story older than seven days is not listed (and is forgotten)", "Old story" not in asked["listing"] and len(new_st["told"]) == 2, new_st["told"])
check("the rule is in Claude's brief: never the same story or a follow-up", "same story or a follow-up" in asked["system"])
check("coordinators, great ex-internationals as coaches and star quotes are in the brief", "offensive or defensive coordinator" in asked["system"] and "batting or bowling coach" in asked["system"] and "genuine star" in asked["system"])
check("today's pick is remembered with its line (the source's headline, D 2026-12-06), for tomorrow's check", new_st["told"][-1]["text"] == items[0]["text"][len("NBA: "):] and items[0]["text"].startswith("NBA: Wizards fire coach"), new_st["told"][-1])
items2, _, _ = sportsnews.find(object(), NOW, {"seen": {}, "told": []}, fetched)
check("nothing told yet: no ALREADY TOLD block", "ALREADY TOLD" not in asked["listing"])


# the lead story (D, 2026-11-30: Rodgers released after attacking McCarthy was one line among others)
R = {"NFL": [item("Steelers release Aaron Rodgers after QB rips Mike McCarthy on The Pat McAfee Show", "r"),
             item("Rodgers benched by McCarthy for Mason Rudolph last Sunday", "b", 30)], "NBA": [item("Wizards fire coach Brian Keefe after latest blowout loss", "w")], "F1": [], "Cricket": []}
reply = {}


def fake2(client, system, schema, listing, model=None):
    asked["listing"] = listing
    return reply["obj"], {"input": 10, "output": 5}


notes.call_json = fake2
ctx = "Mike McCarthy benched Rodgers for Mason Rudolph last Sunday, and Rodgers hit back on The Pat McAfee Show."
reply["obj"] = {"picks": [{"n": 2, "summary": "The Wizards have sacked their coach, Brian Keefe, after another heavy defeat.", "lead": True, "context": ""},
                          {"n": 1, "summary": "The Steelers have released quarterback Aaron Rodgers after he criticised head coach Mike McCarthy.", "lead": True, "context": ctx}]}
items, _, _ = sportsnews.find(object(), NOW, {"seen": {}, "told": []}, R)
check("at most one lead a day: Claude's first lead only", [bool(i.get("lead")) for i in items].count(True) == 1, items)
reply["obj"] = {"picks": [{"n": 1, "summary": "The Steelers have released quarterback Aaron Rodgers after he criticised head coach Mike McCarthy.", "lead": True, "context": ctx}]}
items, _, _ = sportsnews.find(object(), NOW, {"seen": {}, "told": []}, R)
check("the lead carries its background, taken from another item on the same story (the benching)", items[0].get("lead") and items[0].get("context") == ctx, items)
reply["obj"] = {"picks": [{"n": 1, "summary": "The Steelers have released quarterback Aaron Rodgers after he criticised head coach Mike McCarthy.", "lead": True,
                           "context": "Rodgers, who won the 2011 Super Bowl with Green Bay under McCarthy, was benched for Mason Rudolph."}]}
items, _, _ = sportsnews.find(object(), NOW, {"seen": {}, "told": []}, R)
check("background with a fact in no item (the 2011 Super Bowl) is dropped; the story still leads", items[0].get("lead") and not items[0].get("context"), items)
reply["obj"] = {"picks": [{"n": 3, "summary": "The Wizards have sacked their coach, Brian Keefe, after another heavy defeat.", "lead": False, "context": ""}]}
items, _, _ = sportsnews.find(object(), NOW, {"seen": {}, "told": []}, R)
check("a normal day: no lead", not any(i.get("lead") for i in items))
check("the brief says most days have no lead", "Most days" in sportsnews.SYSTEM and "no lead" in sportsnews.SYSTEM)
from kickoff import bigstuff  # noqa: E402
news = [{"text": "Arsenal: Saka out for a month.", "link": "a", "source": "BBC"}, {"text": "NBA: Wizards sack Keefe.", "link": "w", "source": "ESPN", "us": True},
        {"text": "NFL: Steelers release Aaron Rodgers.", "link": "r", "source": "ESPN", "us": True, "lead": True, "context": ctx}]
h = bigstuff.html([], news=news)
check("Biggest News: the lead first, in bold, its background under it in grey, then the usual order",
      h.index("Steelers release") < h.index("Saka") < h.index("Wizards") and '<li class="lead"><strong>NFL: Steelers release Aaron Rodgers.</strong><span class="ctx">' in h, h)


# D, 2026-11-30: an extraordinary feat in any competition (Sooryavanshi's 53-ball 204 for India A was passed over on 25 Nov)
check("the brief: an extraordinary feat in any competition, always first, football only for such a feat",
      "EXTRAORDINARY" in sportsnews.SYSTEM and "even one this digest does not otherwise follow" in sportsnews.SYSTEM and "[Football] items: pick ONLY" in sportsnews.SYSTEM)
check("the feeds include football (for feats only)", "Football" in sportsnews.SOURCES)
F = {"NFL": [], "NBA": [], "F1": [], "Cricket": [], "Football": [item("Arsenal complete signing of new striker", "fa"), item("Striker scores six goals in German cup tie", "fb")]}
reply["obj"] = {"picks": [{"n": 1, "summary": "Arsenal have signed a new striker from abroad.", "lead": False, "context": ""},
                          {"n": 2, "summary": "A striker has scored six goals in a German cup tie.", "lead": False, "context": ""}]}
notes.call_json = fake2
items, _, _ = sportsnews.find(object(), NOW, {"seen": {}, "told": []}, F)
check("a football pick that is not a feat (a signing) is dropped by code; six goals in a game is kept", [i["link"] for i in items] == ["fb"], items)

# 27 Dec 2026: Fraser-McGurk's record century, a Star on 23 Dec, led Biggest News four days later (Claude had been off, and the feed had re-dated the story)
import json  # noqa: E402
import tempfile  # noqa: E402
from datetime import date  # noqa: E402
from kickoff import onehome  # noqa: E402
with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)
    _old = '<h3>Stars Of The Night</h3><ul class="standouts bigstuff"><li>Jake Fraser-McGurk (MR): <span class="n">136</span> (50) v SS</li></ul>'
    (_d / "2026-12-23.json").write_text(json.dumps({"sections": [{"id": "big-stuff", "html": _old}]}))
    (_d / "2026-12-10.json").write_text(json.dumps({"told": {"stars": ["Old Star (MR): 100 (50)"]}}))
    (_d / "2026-12-27.json").write_text(json.dumps({"told": {"stars": ["Sameer Rizvi (UP): 159 (82)"]}}))
    _names = onehome.star_names(date(2026, 12, 27), _d)
check("the week's Star names: earlier editions only, never the day's own (a rebuild) nor one two weeks old", _names == {"Jake Fraser-McGurk"}, _names)
_n = datetime(2026, 12, 26, 22, 15, tzinfo=timezone.utc)
_i = lambda title, text, h: {"title": title, "text": text, "link": title, "source": "x", "published": _n - timedelta(hours=h)}  # noqa: E731
_c = [_i("Fraser-McGurk smashes 32-ball century, the fastest in BBL history", "Jake Fraser-McGurk shaved seven balls off the BBL record", 66),
      _i("Rizvi breaks Gaikwad's record by smashing 17 sixes", "Most sixes in an innings in the Vijay Hazare Trophy", 58),
      _i("Mumbai Indians sign Fraser-McGurk", "Jake Fraser-McGurk joins in a trade", 30),
      _i("Another record for Fraser-McGurk", "Jake Fraser-McGurk hit a 29-ball hundred", 8)]
check("only the old feat of a Star already told is dropped; another's feat, his trade and last night's new record stay", [sportsnews.feat_told(x, _n, _names) for x in _c] == [True, False, False, False])
_seen = []
notes.call_json = lambda client, system, schema, text, **k: (_seen.append(text), ({"picks": []}, {"input": 0, "output": 0}))[1]
sportsnews.find(object(), _n, {}, {"Cricket": _c}, _names)
check("Claude is never shown the told feat", len(_seen) == 1 and "32-ball" not in _seen[0] and "17 sixes" in _seen[0], _seen)

_art = lambda t, d: {"type": "HeadlineNews", "headline": t, "description": d, "published": (NOW - timedelta(hours=2)).isoformat().replace("+00:00", "Z"), "links": {"web": {"href": t}}}  # noqa: E731
_c = lambda t, d: [i["title"] for _, i in sportsnews.candidates({"NBA": sportsnews.from_espn({"articles": [_art(t, d)]}, "ESPN")}, NOW)]  # noqa: E731
check("30 Dec: a finished trade is news even when its headline starts 'Sources:', and is shown without it",
      _c("Sources: Warriors land Anthony Davis, ship Draymond Green to Wizards", "The Warriors have acquired Anthony Davis in a blockbuster deal, sources told ESPN's Shams Charania.")
      == ["Warriors land Anthony Davis, ship Draymond Green to Wizards"])
check("30 Dec: a 'Sources:' story that has not happened is still left out",
      _c("Sources: Wolves expect Kuminga to miss 3 to 4 weeks", "Jonathan Kuminga is expected to miss three to four weeks, league sources told ESPN.") == []
      and _c("Sources: Lakers could trade a guard", "The Lakers have traded calls with teams.") == [])

_n = sportsnews.named
check("1 Jan: a surname in a headline gets the full name its blurb gives", _n("Kushner, Iger sign definitive $12.5B purchase agreement for Lakers",
      "Businessmen Josh Kushner and Bob Iger have signed a definitive purchase agreement of the Lakers with outgoing owner Mark Walter, sources told ESPN.")
      == "Josh Kushner, Bob Iger sign definitive $12.5B purchase agreement for Lakers")
check("1 Jan: a place, a sentence's first word or a club is never made a first name",
      _n("Australia coach pleads for Smith to play on", "The coach spoke after New Zealand Smith was asked.") == "Australia coach pleads for Smith to play on"
      and _n("Nortje finds rhythm", "Can Nortje keep it up?") == "Nortje finds rhythm" and _n("Warriors win", "The Golden State Warriors won.") == "Warriors win"
      and _n("James Pearce released", "The Falcons cut James Pearce.") == "James Pearce released")

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
