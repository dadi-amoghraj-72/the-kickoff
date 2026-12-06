"""Match notes from the report or key events (v2 part 4, D 2026-12-06). Offline. Run: python3 scripts/test_match_reports.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kickoff import notes  # noqa: E402
from kickoff.sources import espn  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {detail}"))


SUM = {"article": {"headline": "Chelsea ease to 3-0 victory", "story": "<p>Chelsea produced their best performance to beat 10-man Liverpool.</p><p>" + "More words here. " * 200 + "</p>"},
       "keyEvents": [{"type": {"text": "Yellow Card"}, "clock": {"displayValue": "13'"}, "text": "Araujo is shown the yellow card."},
                     {"type": {"text": "Red Card"}, "clock": {"displayValue": "60'"}, "text": "Second yellow card to Bradley Barcola (Liverpool)."},
                     {"type": {"text": "Start Delay"}, "clock": {"displayValue": "3'"}, "text": "Delay in match because of an injury Leny Yoro (Manchester United)."},
                     {"type": {"text": "Penalty - Missed"}, "clock": {"displayValue": "70'"}, "text": "Penalty missed by X."}]}
real = espn.get_json
espn.get_json = lambda url, params=None: SUM
got = espn.match_report("eng.1", "1")
espn.get_json = real
check("the report: headline and plain text, cut at a sentence under 1,800 characters", got["report"]["headline"] == "Chelsea ease to 3-0 victory"
      and got["report"]["text"].startswith("Chelsea produced") and len(got["report"]["text"]) <= 1800 and got["report"]["text"].endswith("."), len(got["report"]["text"]))
check("key events: the red card, the injury and the missed penalty; not a yellow card",
      got["key_events"] == ["60' Red Card: Second yellow card to Bradley Barcola (Liverpool).", "3' Start Delay: Delay in match because of an injury Leny Yoro (Manchester United).",
                            "70' Penalty - Missed: Penalty missed by X."], got.get("key_events"))
espn.get_json = lambda url, params=None: {}
check("no article and no key events: nothing", espn.match_report("eng.1", "2") == {})
espn.get_json = real

m = {"id": "1", "home": {"name": "Chelsea", "id": "a"}, "away": {"name": "Liverpool", "id": "b"}, "home_score": 3, "away_score": 0, "goals": [], "reds": []}
f = notes.match_facts(m, "standard", report=got)
check("the facts carry the report and the key events", f["report"]["headline"] and f["key_events"])
check("the brief says: the story from the report, never the scorers again, one sentence when there is nothing", "tell what turned the match" in notes.SYSTEM and "Do not list the scorers again" in notes.SYSTEM)
check("copying six words in a row from the report is caught", notes.copied_run("Chelsea produced their best performance to beat Liverpool", [got["report"]["text"]]))

from kickoff import football  # noqa: E402
check("each match's story goes up to The Morning Brief: the comeback, the report's headline, a red card (D, 6 Dec)",
      football.story_line({"competition": "Premier League", "home": "Crystal Palace", "away": "Aston Villa", "final_score": "3-3",
                           "comeback": "Aston Villa were 0-3 down and drew 3-3", "report": {"headline": "Villa stun Palace"}})
      == "Premier League: Crystal Palace 3-3 Aston Villa: Aston Villa were 0-3 down and drew 3-3; Villa stun Palace"
      and football.story_line({"competition": "x", "home": "a", "away": "b", "final_score": "1-0"}) == "")
print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
