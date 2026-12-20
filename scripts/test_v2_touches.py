"""v2 part 5 (D, 2026-12-06): Called It?, the richer ping, the trust footer, the Monday and Friday specials. Offline. Run: python3 scripts/test_v2_touches.py"""
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kickoff import calledit, daily, morning, render, telegram  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {detail}"))


NOW = datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc)
DAY = date(2026, 12, 6)


def comp(home, away, state="pre", hs=None, as_=None, hw=None):
    side = lambda n, ha, sc, w: {"homeAway": ha, "team": {"displayName": n}, "score": sc, "winner": w, "records": [{"type": "total", "summary": "10-5"}]}  # noqa: E731
    return {"status": {"type": {"state": state, "completed": state == "post"}}, "competitors": [side(home, "home", hs, hw), side(away, "away", as_, None if hw is None else not hw)]}


class Fetch:
    def __call__(self, url, params=None):
        if url.endswith("/scoreboard"):
            if "nba" in url:
                return {"events": [{"id": "9", "date": "2026-12-06T08:00Z", "competitions": [comp("Boston Celtics", "Detroit Pistons")]},
                                   {"id": "8", "date": "2026-12-05T08:00Z", "competitions": [comp("A", "B", "post")]}]}
            return {"events": []}
        if url.endswith("/summary"):
            if params["event"] == "1":
                return {"header": {"competitions": [comp("Boston Celtics", "Detroit Pistons", "post", "110", "100", True)]}}
            if params["event"] == "2":
                return {"header": {"competitions": [comp("Arsenal", "Spurs", "post", "1", "1")]}}
            return {"header": {"competitions": [comp("X", "Y")]}}
        return {}


c = calledit.candidates(NOW, Fetch())
check("candidates: games starting in the next 24 hours only, with records", [x["id"] for x in c] == ["9"] and c[0]["records"]["Boston Celtics"] == "10-5", c)
check("outcome: right, a draw read from equal scores, not finished", calledit.outcome({"id": "1", "path": "basketball/nba", "pick": "Boston Celtics"}, Fetch()) is True
      and calledit.outcome({"id": "2", "path": "soccer/eng.1", "pick": "Draw"}, Fetch()) is True and calledit.outcome({"id": "3", "path": "x", "pick": "X"}, Fetch()) is None)
st = {"season": "2026-27", "underdog": [3, 2], "rivalry": [1, 0],
      "picks": [{"id": "1", "path": "basketball/nba", "kind": "underdog", "game": "Detroit Pistons at Boston Celtics", "pick": "Detroit Pistons", "fav": "Boston Celtics", "date": "2026-12-05"},
                {"id": "3", "path": "x", "kind": "rivalry", "game": "Celtics v Lakers, Y at X", "pick": "X", "date": "2026-12-05"},
                {"id": "4", "path": "x", "game": "old Called It? pick", "pick": "X", "date": "2026-12-05"}]}
out = calledit.run(None, NOW, DAY, st, Fetch())
check("Our Picks: yesterday's underdog pick scored Wrong, its record 3 of 6; the unfinished rivalry pick waits; an old Called It? pick is dropped",
      "ci-no" in out["html"] and "Underdog calls 3 of 6" in out["html"] and "Rivalry calls 1 of 1" in out["html"] and out["state"]["underdog"] == [3, 3]
      and [p["id"] for p in out["state"]["picks"]] == ["3"] and "Our Picks" in out["html"], out)
check("a new season starts the records again", calledit.run(None, NOW, date(2027, 8, 10), {"season": "2026-27", "underdog": [50, 40], "picks": []}, Fetch())["state"]["underdog"] == [0, 0])
check("nothing to score and no client: no box", calledit.run(None, NOW, DAY, {}, Fetch())["html"] == "")
check("the underdog is set by records: win share (NBA), points a game (football); no clear favourite, no underdog",
      calledit.underdog_of({"path": "basketball/nba", "home": "H", "away": "A", "records": {"H": "17-5", "A": "10-11"}}) == ("A", "H")
      and calledit.underdog_of({"path": "soccer/eng.1", "home": "H", "away": "A", "records": {"H": "5-4-4", "A": "9-3-1"}}) == ("H", "A")
      and calledit.underdog_of({"path": "soccer/eng.1", "home": "H", "away": "A", "records": {"H": "5-1-7", "A": "4-2-7"}}) is None)
from kickoff import rivals  # noqa: E402
check("rivalries: the North London derby either way round; an ordinary game is none",
      rivals.rivalry("Tottenham Hotspur", "Arsenal") == "North London derby" and rivals.rivalry("Arsenal", "Tottenham Hotspur") == "North London derby" and rivals.rivalry("Arsenal", "Fulham") is None)

ed = {"date": "2026-12-06", "headlines": ["a", "b"], "opening": "Chelsea beat Liverpool 3–0. More here.", "your_teams": ["Spurs: W 129–122 at Dallas Mavericks (5 Dec)"]}
msg = telegram.build_message(ed)
check("the ping: the date, the opening's first sentence, the headlines, D's teams that played, the link",
      msg.splitlines()[2] == "Chelsea beat Liverpool 3–0." and "1. a" in msg and "Teams you follow:" in msg and "• Spurs: W 129–122" in msg and msg.endswith("/editions/2026-12-06/"), msg)
check("an edition without an opening keeps the old ping", telegram.build_message({"date": "2026-12-06", "headlines": ["a"]}).splitlines()[2] == "1. a")

t = daily.trust_line({"editor": {"applied": [{"add": "x"}, {"add": "y"}, {"drop": "z"}], "rejected": [1]}, "claude": "normal"}, NOW, [], [])
check("trust line: one short line, built time in Singapore, sources, the check (D, 6 Dec)", t == "Built 8:00am \u00b7 all sources answered \u00b7 every Claude sentence checked", t)
from kickoff import notes as _notes  # noqa: E402
_notes.LIMIT_HIT[:] = ["2027-01-01"]
_t = daily.trust_line({"claude": "normal"}, NOW, [], [])
_notes.LIMIT_HIT.clear()
check("21 Dec: with the spending limit hit, the footer says Claude was unavailable, not 'every Claude sentence checked'", "spending limit" in _t and "every Claude" not in _t, _t)
check("a missing part is said", "2 parts missing" in daily.trust_line({"warnings": ["a"], "claude": "off"}, NOW, [], ["nba"]))
page = render.render_edition({"date": "2026-12-06", "sections": [{"id": "x", "title": "X", "html": "<p>x</p>"}], "trust": "Built 7:01am"})
check("the trust line is printed above the footer", '<p class="trust">Built 7:01am</p><footer>' in page)

def ev(i, when, state, us=None, them=None):
    me = {"homeAway": "home", "team": {"id": "20"}, "score": {"displayValue": str(us)} if us is not None else None}
    op = {"homeAway": "away", "team": {"id": "1", "displayName": "Atlanta Hawks"}, "score": {"displayValue": str(them)} if them is not None else None}
    return {"id": str(i), "date": when, "competitions": [{"competitors": [me, op], "status": {"type": {"state": state}}}]}


MON = date(2026, 12, 7)
evs = morning.parse_events({"events": [ev(1, "2026-12-05T12:00Z", "post", 100, 90), ev(2, "2026-12-06T12:00Z", "post", 90, 100), ev(3, "2026-12-03T12:00Z", "post", 1, 0),
                                       ev(4, "2026-12-08T12:00Z", "pre")]}, "20")
row = morning.team_line("76ers", evs, "", "", MON, datetime(2026, 12, 7, 0, 0, tzinfo=timezone.utc), NOW)
check("Monday special: the weekend's results (Saturday and Sunday in Singapore), not Thursday's", row["weekend"] == ["W 100–90 v Atlanta Hawks", "L 90–100 v Atlanta Hawks"], row["weekend"])
mon = morning.parse_events({"events": [ev(5, "2026-12-06T21:30Z", "post", 1, 1)]}, "20")
check("Monday special: a game played on Monday morning in Singapore (Sunday in Europe or the US) is in the weekend box (7 Dec: the derby was missing)",
      morning.team_line("Arsenal", mon, "", "", MON, datetime(2026, 12, 7, 0, 0, tzinfo=timezone.utc), NOW)["weekend"] == ["D 1–1 v Atlanta Hawks"])
check("Friday special: the games in the next three days", row["ahead"] == ["v Atlanta Hawks, tomorrow 8pm"], row["ahead"])

from kickoff import health as _he, bigstuff as _bs7  # noqa: E402
check("the message says what is missing in plain words, never the checker's reasons (D, 7 Dec)",
      _he.plain_problem('the morning: no opening (watch: "World" alone: write the full name, Chess World)') == "Missing today: the opening")
check("a short-course record is never the message's Star; a record's headline drops the previous record (D, 7 Dec)",
      _bs7.ping_star({"text": "World record: Hubert Kós (Hungary), Men's 200m backstroke (short course), 1:44.40; the previous record: X"}) is None
      and _bs7.ping_star({"text": "World record: A (B), Women's mile, 4:07.90; the previous record: C (Diamond League, Paris)"}) == "Star Of The Night: World record: A (B), Women's mile, 4:07.90")
from kickoff import news as _nw, injuries as _inj  # noqa: E402
check("a new contract is tagged Contract, a move is still Transfer (9 Dec: Declan Rice)",
      ">Contract<" in _nw.item_html({"kind": "transfer_confirmed", "summary": "Declan Rice has put pen to paper on a fresh deal", "headline": "x", "link": "l", "source": "BBC"})
      and ">Transfer<" in _nw.item_html({"kind": "transfer_confirmed", "summary": "Arsenal sign Joe Bloggs from Lyon", "headline": "x", "link": "l", "source": "BBC"}))
check("a return reads 'Back in contention' once, not 'Back: Back in contention' (9 Dec)",
      _inj.line({"kind": "returning", "detail": "", "name": "Harry Maguire", "team": "MUN", "chance": None}).count("Back") == 1)
from kickoff import around as _ar  # noqa: E402
check("a story's outlet is named in English letters (12 Dec: '조선일보')", _ar.outlet("조선일보") == "Chosun Ilbo" and _ar.outlet("BBC Sport") == "BBC Sport" and _ar.outlet("毎日新聞") == "Source")
print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
