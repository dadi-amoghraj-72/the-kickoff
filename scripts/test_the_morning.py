"""The Morning (v2 part 3, D 2026-12-06): Your Teams rows, Running Stories lines, the event context lines. Offline. Run: python3 scripts/test_the_morning.py"""
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kickoff import context, morning  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {detail}"))


def ev(i, when, state, home, us, them, opp="Atlanta Hawks", winner=None):
    me = {"homeAway": "home" if home else "away", "team": {"id": "20"}, "score": {"displayValue": str(us)} if us is not None else None, "winner": winner}
    op = {"homeAway": "away" if home else "home", "team": {"id": "1", "displayName": opp}, "score": {"displayValue": str(them)} if them is not None else None}
    return {"id": str(i), "date": when, "competitions": [{"competitors": [me, op], "status": {"type": {"state": state}}}]}


NOW = datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc)       # 8am Singapore, 6 Dec
DAY = date(2026, 12, 6)
data = {"team": {"recordSummary": "18-6", "standingSummary": "1st in Atlantic Division"},
        "events": [ev(1, "2026-11-28T00:00Z", "post", True, 110, 100), ev(2, "2026-11-30T00:00Z", "post", False, 99, 101),
                   ev(3, "2026-12-02T00:00Z", "post", True, 120, 90), ev(4, "2026-12-05T23:00Z", "post", False, 98, 107),
                   ev(5, "2026-12-07T00:30Z", "pre", True, None, None, "Boston Celtics"), ev(6, "2026-12-09T00:00Z", "pre", True, None, None)]}
evs = morning.parse_events(data, "20")
row = morning.team_line("76ers", evs, "18-6", "1st in Atlantic Division", DAY, NOW, NOW - morning.timedelta(hours=24))
check("Your Teams: form dots oldest to newest (W L W L), the last result with our score first, the place, new since the last edition",
      row["dots"] == "WLWL" and row["stand"] == "18–6 · 1st in Atlantic Division" and row["last"] == "L 98–107 at Atlanta Hawks (6 Dec)" and row["new"], row)
check("the next game in Singapore time, 'tomorrow 8:30am'", row["next"] == "Next: v Boston Celtics, tomorrow 8:30am", row["next"])
live = morning.parse_events({"events": [ev(7, "2026-12-05T23:30Z", "in", True, 50, 48)]}, "20")
check("a game being played: 'Playing now v Atlanta Hawks, 50–48'", morning.team_line("76ers", live, "", "", DAY, NOW, NOW)["next"] == "Playing now v Atlanta Hawks, 50–48")
pens = morning.parse_events({"events": [ev(8, "2026-12-01T20:00Z", "post", True, 1, 1, winner=True)]}, "20")
check("a draw won on penalties counts as a W in the form", pens[0]["result"] == "W")
html = morning.teams_html([dict(row, new=False, name="B"), dict(row, name="A")])
check("teams that played since the last edition come first; the dots are coloured circles", html.index(">A<") < html.index(">B<") and html.count('class="fd ') == 8)
check("no rows, no block", morning.teams_html([]) == "")

AROUND = ('<tr class="grp"><td colspan="7">Gukesh 4½ – 5½ Sindarov</td></tr><tr><td class="cm-no">10</td><td>x</td></tr>'
          '<tr><td class="cm-no">11</td><td class="cm-dt">06D</td><td class="cm-sc cm-next">8pm</td></tr>')
check("chess: the leader named first with the score, first to 7½, the next game", morning.chess_line(AROUND) == "Chess: Sindarov leads Gukesh 5½–4½ (first to 7½); game 11 is at 8pm.", morning.chess_line(AROUND))
from datetime import date as _date
_a13 = AROUND.replace('cm-no">11</td><td class="cm-dt">06D', 'cm-no">13</td><td class="cm-dt">10D')
check("chess: the next game's day is said (9 Dec: game 13 on the 10th read as tonight)", morning.chess_line(_a13, _date(2026, 12, 9)).endswith("game 13 is tomorrow at 8pm."), morning.chess_line(_a13, _date(2026, 12, 9)))
check("chess: a game today says today", morning.chess_line(_a13, _date(2026, 12, 10)).endswith("game 13 is today at 8pm."), morning.chess_line(_a13, _date(2026, 12, 10)))
check("chess: '10 Dec' dates and a game two days away give the weekday", morning.chess_line(_a13.replace("10D", "10 Dec"), _date(2026, 12, 8)).endswith("game 13 is Thu at 8pm."), morning.chess_line(_a13.replace("10D", "10 Dec"), _date(2026, 12, 8)))
check("chess: across a month end", morning.chess_line(_a13.replace("10D", "01J"), _date(2026, 12, 31)).endswith("is tomorrow at 8pm."))
_won = '<tr class="grp"><td colspan="7">Gukesh 5½ – 7½ Sindarov</td></tr><tr><td class="cm-no">13</td><td>x</td></tr>'
check("11 Dec: a match won is told as won, not 'leads'", morning.chess_line(_won) == "Chess: Sindarov beat Gukesh 7½–5½ to win the match.", morning.chess_line(_won))
check("11 Dec: 'None of the teams you follow played' is English, not stray code", not morning.JUNK.search("None of the teams you follow played.") and morning.JUNK.search("Next: None"))
from kickoff import notes as _n11, editor as _e11  # noqa: E402
check("11 Dec: 'unbeaten on 122' is fine when the facts give 122*", not any("unbeaten" in x for x in _n11.check_note("Harmanpreet Kaur is unbeaten on 122.", {"facts": "Harmanpreet Kaur 122* (190)"})))
check("11 Dec: 'unbeaten' with no not-out score is still a history claim", any("unbeaten" in x for x in _n11.check_note("Lazio are unbeaten in 36 games.", {"facts": "Lazio 36"})))
check("11 Dec: 'the first Test' is not a surname when the facts have 'Only Test'", _e11.surname_only("In the first Test, Australia lead.", "South Africa W v India W · Only Test · 1st Test") == [])
check("chess level", "are level at 5–5" in morning.chess_line(AROUND.replace("4½ – 5½", "5 – 5")))
T = [{"team": "Arsenal", "points": 30, "played": 13}, {"team": "Manchester City", "points": 26, "played": 13}]
check("league: 'Arsenal top on 30, four clear of Manchester City.'", morning.league_line("Premier League", T) == "Premier League: Arsenal top on 30, four clear of Manchester City.")
check("league with a game in hand, either way round", "(Manchester City have a game in hand)" in morning.league_line("X", [dict(T[0], played=14), T[1]])
      and "(Arsenal have two games in hand)" in morning.league_line("X", [T[0], dict(T[1], played=15)]))
check("arithmetic is refused: 'one more than', 'double', '%'; 'scoring twice' is two goals (11 Dec)", all(morning.ARITHMETIC.search(t) for t in ("40, one more than Flagg's 38", "double the points", "73% of the runs", "twice as many points as Flagg")) and not morning.ARITHMETIC.search("Victor Wembanyama scored 40.") and not morning.ARITHMETIC.search("David Jurásek scoring twice"))
check("a count of places left is refused (16 Dec: 'one more place is up for grabs' with two quarter-finals to play)", morning.ARITHMETIC.search("so one more place is up for grabs") and not morning.ARITHMETIC.search("Arsenal play Inter Milan for a place in the last 16."))
check("level on points", "level on 30 points" in morning.league_line("X", [T[0], dict(T[1], points=30)]))
check("when: today / tomorrow / weekday / far date", [morning.when_sgt(datetime(2026, 12, d, 12, 30, tzinfo=timezone.utc), DAY) for d in (6, 7, 9, 20)] == ["today 8:30pm", "tomorrow 8:30pm", "Wed 8:30pm", "Sun 20 Dec 8:30pm"])
check("callout: the label in the box", morning.callout("Stat Of The Night", "<p>x</p>").startswith('<div class="callout"><span class="co-label">Stat Of The Night</span>'))
check("On Today lines, not the Week Ahead", morning.today_items("<ul><li>A <b>1</b></li><li>B</li></ul><h3>In The Week Ahead</h3><ul><li>C</li></ul>") == ["A 1", "B"])


class Fake:
    def __init__(self):
        self.calls = 0

    def __call__(self, url, params=None):
        self.calls += 1
        if "search" in url:
            return {"pages": [{"key": "2026_World_Aquatics_Swimming_Championships_(25_m)"}]}
        return {"title": "2026 World Aquatics Swimming Championships (25 m)",
                "extract": "The 2026 World Aquatics Swimming Championships will be the 18th edition of the championships. The championships are scheduled to take place in Beijing, China from 1 to 6 December 2026."}


LIS = ["<li><strong>World record:</strong> Léon Marchand (France), Men&#x27;s 200m freestyle, 1:38.42 (World Championships, Beijing)</li>",
       "<li><strong>World record:</strong> Pieter Coetze (South Africa), Men&#x27;s 50m backstroke, 22.02 (World Championships, Beijing)</li>", "<li>A close finish</li>"]
f = Fake()
h1, st = context.group(LIS, "swimming", date(2026, 12, 3), {}, f)
check("first sight: the event introduced from its Wikipedia summary, tense put right; its results under it without the event's name",
      h1.startswith('<p class="evhead intro">The 2026 World Aquatics Swimming Championships are the 18th edition') and "take place in Beijing" in h1
      and "(World Championships, Beijing)" not in h1 and h1.count("<li>") == 3, h1[:300])
h2, st2 = context.group(LIS, "swimming", date(2026, 12, 5), st, Fake())
check("later days: one line, 'World Championships, Beijing · day 5 of 6', no second look-up", '<p class="evhead">World Championships, Beijing · day 5 of 6</p>' in h2, h2[:200])
miss = type("M", (), {"__call__": lambda self, u, p=None: {"pages": [], "extract": ""}})()
h3, _ = context.group(LIS, "swimming", date(2026, 12, 3), {}, miss)
check("no Wikipedia page that names the city and year: just the event and the city", h3.startswith('<p class="evhead">World Championships, Beijing</p>'), h3[:120])
check("dates: 'from 28 November to 6 December 2026'", context.dates_in("from 28 November to 6 December 2026", 2026) == (date(2026, 11, 28), date(2026, 12, 6)))
check("old events are forgotten after 60 days", context.group(["<li>x</li>"], "swimming", date(2027, 3, 1), st)[1] == {})

check("present(): a plural event keeps 'are' ('Championships are', not 'is')", context.present("The 2026 World Aquatics Swimming Championships (25 m) will be the 17th edition.").startswith("The 2026 World Aquatics Swimming Championships (25 m) are"))
_rows = [{"name": n, "dots": "", "last": "x", "next": nx, "new": nw} for n, nx, nw in
         [("76ers", "Next: v Orlando Magic, Sun 13 Dec 8:30am", True), ("Celtics", "Next: at Detroit Pistons, today 8:30am", False), ("Lakers", "Next: at OKC, tomorrow 8am", False)]]
_h = morning.teams_html(_rows)
check("Your Teams: those that played or play today stay open, the rest behind one tap (D, live page 6 Dec)",
      _h.index("76ers") < _h.index("Celtics") < _h.index("More teams you follow (1)") < _h.index("Lakers"), _h)
check("a quiet day shows every team, no tap", "details" not in morning.teams_html([dict(x, new=False, next="Next: Sat") for x in _rows]))
_t = '<tr class="grp"><td colspan="7" data-full="Gukesh|Javokhir Sindarov">Gukesh 3½ – 5½ Sindarov</td></tr>'
check("Running Stories: chess in full names from the table", morning.chess_line(_t).startswith("Chess: Javokhir Sindarov leads Gukesh 5½–3½"), morning.chess_line(_t))
_std = {"children": [{"name": "Western Conference", "standings": {"entries": [{"team": {"id": 13}, "stats": [{"name": "playoffSeed", "value": 1.0}]}]}},
                     {"name": "Eastern Conference", "standings": {"entries": [{"team": {"id": 20}, "stats": [{"name": "playoffSeed", "value": 3.0}]}]}}]}
check("NBA rows: the conference place in words, not the division (D, 6 Dec)", morning.nba_conference(lambda u, p=None: _std) == {"13": "West 1st", "20": "East 3rd"})
check("Your Teams: full names, the Bills in and the Steelers out", [t[0] for t in morning.TEAMS][2:] == ["Philadelphia 76ers", "San Antonio Spurs", "Los Angeles Lakers",
      "Cleveland Cavaliers", "Boston Celtics", "Jacksonville Jaguars", "Buffalo Bills"])
check("the opening: scores in gold, the page's bold names in bold (D, 6 Dec)",
      morning.lede_html("Chelsea beat Liverpool 3–0; Spurs won 129–122.", {"f": {"html": "<strong>Chelsea</strong> <strong>Top Scorer:</strong>"}})
      == '<strong>Chelsea</strong> beat Liverpool <span class="hl">3–0</span>; Spurs won <span class="hl">129–122</span>.')
check("the brief never says 'your' before a team (D, 6 Dec)", "Never write 'your' before a team" in morning.OPEN_SYS and "Teams You Follow" in morning.teams_html(_rows))
from datetime import datetime as _dt2, timezone as _tz2  # noqa: E402
check("Running Stories: a run of five or more wins or defeats; four is not a story", morning.streak_line({"name": "Los Angeles Lakers", "results": "LWWWWWW"}) == "Los Angeles Lakers have won 6 in a row."
      and morning.streak_line({"name": "X", "results": "WLLLL"}) == "")
_ev = lambda i, slug, w: {"id": str(i), "date": f"2026-12-{i:02d}T01:00Z", "competitions": [{"type": {"slug": slug}, "status": {"type": {"state": "post"}}, "competitors": [
    {"team": {"id": "2", "displayName": "Boston Celtics"}, "homeAway": "home", "score": "110" if w else "90"}, {"team": {"id": "9", "displayName": "X"}, "homeAway": "away", "score": "100"}]}]}  # noqa: E731
_evs = morning.parse_events({"events": [_ev(1, "standard", False)] + [_ev(i, "commissioners-cup" if i == 5 else "standard", True) for i in range(2, 9)]}, "2")
_row = morning.team_line("Boston Celtics", _evs, "24-8", "", date(2026, 12, 9), _dt2(2026, 12, 9, tzinfo=_tz2.utc), _dt2(2026, 12, 7, tzinfo=_tz2.utc))
check("30 Dec: the NBA Cup final does not count in the streak, as in the league table", morning.streak_line(_row) == "Boston Celtics have won 6 in a row." and _row["dots"] == "WWWWW", _row)
_der = {"home": "Tottenham Hotspur", "away": "Arsenal", "records": {}, "when": _dt2(2026, 12, 6, 16, 30, tzinfo=_tz2.utc)}
_tb = {"Premier League": [{"team": "Arsenal", "rank": 1, "points": 30}, {"team": "Tottenham Hotspur", "rank": 10, "points": 19}]}
check("a derby: both sides' places and points and the kick-off in Singapore time", morning.derby_line(_der, _tb, date(2026, 12, 6)) ==
      "North London derby: Tottenham Hotspur (10th, 19 points) v Arsenal (1st, 30 points), tomorrow 12:30am.", morning.derby_line(_der, _tb, date(2026, 12, 6)))
_far = {"Premier League": [{"team": "A", "rank": 1, "points": 30, "played": 10}, {"team": "B", "rank": 2, "points": 26, "played": 10}],
        "La Liga": [{"team": "C", "rank": 1, "points": 30, "played": 10}, {"team": "D", "rank": 2, "points": 28, "played": 10}]}
_h2, _it2 = morning.running("", _far)
check("a title race only within three points (D: not 'who is top' every day)", len(_it2) == 1 and _it2[0].startswith("La Liga"), _it2)
check("no running stories on a quiet day: nothing shown", morning.running("", {}) == ("", []))
# NBA Cup line: two semis at different times each get their own time (9 Dec: 'today 8am' was shown for the 10:30am game too)
def _cup_fetch(url, params):
    if params.get("dates") != "20261208":
        return {"events": []}
    ev = lambda h, a, when: {"date": when, "competitions": [{"notes": [{"headline": "NBA Cup - Semifinals"}], "status": {"type": {"state": "pre"}},  # noqa: E731
                             "competitors": [{"homeAway": "home", "team": {"displayName": h}}, {"homeAway": "away", "team": {"displayName": a}}]}]}
    return {"events": [ev("Atlanta Hawks", "Boston Celtics", "2026-12-09T00:00Z"), ev("Memphis Grizzlies", "San Antonio Spurs", "2026-12-09T02:30Z")]}
_cup = morning.nba_cup_line(_date(2026, 12, 9), _cup_fetch)
check("NBA Cup: two semis at different times, each with its own time", _cup == "NBA Cup semi-finals: Boston Celtics v Atlanta Hawks (today 8am) and San Antonio Spurs v Memphis Grizzlies (today 10:30am).", _cup)

# a neutral ground (10 Dec 2026: the NBA Cup final in Indianapolis read "Next: at Boston Celtics" for the Spurs)
fin = ev(9, "2026-12-12T01:00Z", "pre", False, None, None, "Boston Celtics")
fin["competitions"][0]["neutralSite"] = True
nrow = morning.team_line("San Antonio Spurs", morning.parse_events({"events": [fin]}, "20"), "", "", DAY, NOW, NOW)
check("a game on a neutral ground is 'v', never 'at', for both sides", nrow["next"].startswith("Next: v Boston Celtics"), nrow["next"])
check("an ordinary away game is still 'at'", morning.team_line("x", morning.parse_events({"events": [ev(10, "2026-12-12T01:00Z", "pre", False, None, None, "Boston Celtics")]}, "20"), "", "", DAY, NOW, NOW)["next"].startswith("Next: at Boston Celtics"))
from kickoff import calledit  # noqa: E402
cup = {"sport": "NBA", "home": "Boston Celtics", "away": "San Antonio Spurs", "records": {"Boston Celtics": "16-8", "San Antonio Spurs": "20-5"}, "neutral": True}
check("Our Picks: a neutral-ground game is described without a home side", calledit.line_of(cup) == "NBA: San Antonio Spurs (20-5) v Boston Celtics (16-8), at a neutral ground"
      and calledit.line_of({**cup, "neutral": False}) == "NBA: San Antonio Spurs (20-5) at Boston Celtics (16-8)", calledit.line_of(cup))

dog = {"text": "3. Bundesliga: FC Augsburg (5-3-4) at Borussia Dortmund (8-3-1); underdog: FC Augsburg"}
check("Our Picks: a season record is never called a home or away record (12 Dec: 'clearly better at 8-3-1 at home')",
      any("whole-season" in p for p in calledit.check_piece("Despite Dortmund being clearly better at 8-3-1 at home, Augsburg has real winning strength.", dog))
      and not any("whole-season" in p for p in calledit.check_piece("FC Augsburg (5-3-4) has a winning record, even away at Borussia Dortmund (8-3-1).", dog)))
check("Teams You Follow: Arsenal Women read every competition, so a Champions League game can be Next (12 Dec: 'Next: at Charlton' with Inter first)",
      dict((t[0], t[3]) for t in morning.TEAMS)["Arsenal Women"] == "all")


uw = '<li>Under way NBA: Boston Celtics at Brooklyn Nets</li><li>8am NBA: Los Angeles Clippers at San Antonio Spurs</li>'
got = morning.watch_tonight(None, uw, {})[0]
check("14 Dec: Watch Tonight never picks a game already under way at build time (it is over before D reads)", "Clippers" in got and "Celtics" not in got, got)

from kickoff import notes as _n14  # noqa: E402
_f14 = {"race": "Premier League: Arsenal top on 31, three clear of Manchester City (Arsenal have a game in hand)."}
check("13 Dec: games in hand only as the facts say them: 'City, who have played a game fewer' and 'City, who have a game in hand' are refused; 'Arsenal have a game in hand' passes",
      _n14.wrong_games_in_hand("Arsenal top on 31, three clear of Manchester City, who have played a game fewer.", _f14)
      and _n14.wrong_games_in_hand("Arsenal top on 31, three clear of Manchester City, who have a game in hand.", _f14)
      and not _n14.wrong_games_in_hand("Arsenal top on 31, three clear of Manchester City, and Arsenal have a game in hand.", _f14))


# 28 Dec 2026: Watch Tonight picked Jaguars at Cowboys "because" the NBA's Cooper Flagg scored 41 for Dallas
_ppl = morning.people_by_sport({"nba": {"html": "<li>Cooper Flagg (DAL): 41 pts</li>"}, "nfl": {"html": "<li>Trevor Lawrence (JAX): 300 yds</li>"},
                                "cricket": {"html": "<li>Rachin Ravindra (New Zealand): 4/14</li>"}, "football": {"html": "<li>João Pedro (CHE): 3 goals</li>"}})
_nfl = "9:20am NFL: Jacksonville Jaguars at Dallas Cowboys"
check("the players of each section are read", _ppl == {"nba": ["Cooper Flagg"], "nfl": ["Trevor Lawrence"], "cricket": ["Rachin Ravindra"], "football": ["João Pedro"]}, _ppl)
check("a reason that names another sport's player is refused", bool(morning.other_sport_people(_nfl, "Cooper Flagg scored 41 points for Dallas.", _ppl)))
check("a player of the same sport passes, in every sport", not morning.other_sport_people(_nfl, "Trevor Lawrence leads Jacksonville.", _ppl)
      and not morning.other_sport_people("Tue 9am NBA: Mavericks at Suns", "Cooper Flagg scored 41.", _ppl)
      and not morning.other_sport_people("7am Cricket: Australia v New Zealand", "Rachin Ravindra took four.", _ppl)
      and not morning.other_sport_people("Mon 3am Premier League: Chelsea v Arsenal", "João Pedro scored three.", _ppl))
check("the page's own headings are not a reason", bool(morning.notes.PROMPT_TALK.search("It is the day's one 'Don't Miss' listing")))

# 28 Dec 2026: the opening said "Havertz" and "Disasi" because Arsenal's match was not in its match stories
from kickoff import football as _fb  # noqa: E402
_sl = _fb.story_line({"competition": "English Premier League", "home": "Crystal Palace", "away": "Arsenal", "final_score": "1-1", "goals": [{"scorer": "Kai Havertz"}, {"scorer": "Axel Disasi"}],
                      "report": {"headline": "Arsenal drop points as late Palace goal leaves gap to Man City at 4", "text": ""}})
_op = lambda t: morning.check_piece({"opening": t}, {"football": "Crystal Palace 1-1 Arsenal Disasi 80' Havertz 71'", "match_stories": [_sl]}, {"piece": "opening", "clubs": ["Crystal", "Palace", "Arsenal"]})  # noqa: E731
check("with Arsenal's match story the opening must give the scorers' full names", any("Havertz" in x for x in _op("Arsenal drew 1-1 at Crystal Palace after Havertz scored."))
      and not _op("Arsenal drew 1-1 at Crystal Palace after Kai Havertz scored."), (_op("Arsenal drew 1-1 at Crystal Palace after Kai Havertz scored."),))

_nba = ('<tr class="tag"><td colspan="3">Sun 13 Dec · In progress · 4th quarter, 5:35 left</td></tr><tr class="one end"><td class="aw"><span class="cy">Boston</span> <span class="nk"><span class="rk">(E2)</span> Celtics</span></td>'
        '<td class="mid">101\u201392</td><td class="hm"><span class="cy">Brooklyn</span> <span class="nk">Nets <span class="rk">(E13)</span></span></td></tr>')
_uw = morning.under_way({"nba": {"html": _nba}}, [{"name": "Boston Celtics", "next": "Playing now v Brooklyn Nets, 101\u201392"}, {"name": "Buffalo Bills", "next": "Playing now at Denver Broncos, 7\u20133"}])
check("queue 11: the games still being played, each once", _uw == [[["Boston Celtics", "Brooklyn Nets"], "101\u201392"], [["Buffalo Bills", "Denver Broncos"], "7\u20133"]], _uw)
check("queue 11: a live score or leader is refused in the opening (14 Dec)", morning.live_score("The Boston Celtics lead the Brooklyn Nets 101-92 in the fourth quarter.", _uw) != []
      and morning.live_score("The Boston Celtics were 101-92 up on the Brooklyn Nets.", _uw) != [])
check("queue 11: saying they were playing, and a finished score, are fine", morning.live_score("Arsenal lead the league. The Boston Celtics were still playing the Brooklyn Nets at 6am. Spurs won 129-122.", _uw) == [])
check("queue 11: Claude's facts carry no live score for a followed team", "101" not in str(morning.facts_for({}, [{"name": "Boston Celtics", "next": "Playing now v Brooklyn Nets, 101\u201392", "new": False}], [])["followed_teams_next"]))
_pl = morning.opening_plain({"on-today": {"html": "<ul><li>Thu 3:30am Premier League: Fulham v Arsenal</li></ul>"}}, [{"name": "Cleveland Cavaliers", "last": "L 120\u2013134 at Boston Celtics (29 Dec)", "new": True},
                            {"name": "Boston Celtics", "last": "W 134\u2013120 v Cleveland Cavaliers (29 Dec)", "new": True}], [])
check("30 Dec: two followed teams' game is told once, and tomorrow's game is 'Coming up'", _pl == "Cleveland Cavaliers lost 120\u2013134 at Boston Celtics. Coming up: Thu 3:30am Premier League: Fulham v Arsenal.", _pl)

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
