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
check("today's pick is remembered with its sentence, for tomorrow's check", new_st["told"][-1]["text"].startswith("The Wizards have sacked") and items[0]["text"].startswith("NBA: The Wizards have sacked"), new_st["told"][-1])
items2, _, _ = sportsnews.find(object(), NOW, {"seen": {}, "told": []}, fetched)
check("nothing told yet: no ALREADY TOLD block", "ALREADY TOLD" not in asked["listing"])

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
