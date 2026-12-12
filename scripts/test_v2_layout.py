"""The v2 layout rules of 6 Dec 2026 (D's review of the v2 demo): club names in score grids, the cricket scorecard tap, the NBA live clock,
the NFL star rule, the one-game round-up box and Story Of The Day's outlet rule. Run: python3 scripts/test_v2_layout.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kickoff import around, clubs, cricket, nba, nfl, roundup  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {detail}"))


g = clubs.grid_name
check("grid names: full when it fits the 107px column (Real Madrid, Liverpool, Barcelona), a short form when not (Man Utd, PSG, Tottenham, Inter, Leverkusen from ESPN)",
      [g({"name": n, "short": sh}, bold=True) for n, sh in (("Real Madrid", "Real Madrid"), ("Liverpool", "Liverpool"), ("Barcelona", "Barcelona"), ("Manchester United", "Man United"),
                                                             ("Paris Saint-Germain", "PSG"), ("Tottenham Hotspur", "Spurs"), ("Internazionale", "Inter Milan"), ("Bayer Leverkusen", "Leverkusen"))]
      == ["Real Madrid", "Liverpool", "Barcelona", "Man Utd", "PSG", "Tottenham", "Inter", "Leverkusen"])
check("measured widths: 'Rayo Vallecano' does not fit (it wrapped on 6 Dec), 'Real Madrid' in bold does", clubs.text_px("Rayo Vallecano") > clubs.GRID_PX >= clubs.text_px("Real Madrid", True))
check("our short forms all fit in bold", all(clubs.text_px(v, True) <= clubs.GRID_PX for v in clubs.GRID_SHORT.values()))

done = cricket.folded_scorecard({"matchEnded": True}, "<table>card</table>")
live = cricket.folded_scorecard({"matchEnded": False}, "<table>card</table>")
check("a finished match's scorecard sits behind one 'Full scorecard' tap; a live Test's stays open",
      done.startswith('<details class="ref"><summary>Full scorecard</summary>') and "<table>card</table>" in done and live == "<table>card</table>")
check("series results in words: 'won by 6 wickets, with 79 balls to spare'", cricket.series_result("South Africa won by 6 wkts (79b rem)") == "South Africa won by 6 wickets, with 79 balls to spare")
check("series start in Singapore time, summer time on the day: Cape Town 13:30 is 7:30pm SGT; Wellington 10:00 in January is 5am SGT; London 11:00 in July is 6pm SGT",
      cricket.series_start("Starts at 13:30 local time", "Cape Town", "Dec 7 2026") == "7:30pm SGT"
      and cricket.series_start("Starts at 10:00 local time", "Wellington", "Jan 3 2027") == "5am SGT"
      and cricket.series_start("Starts at 11:00 local time", "London", "Jul 3 2027") == "6pm SGT")
check("an unknown ground keeps its local time and says where", cricket.series_start("Starts at 9:30 local time", "Nowhere", "Dec 3 2026") == "9:30 local time (Nowhere)")

check("NBA live clock in words: '2:59 - 1st' is '1st quarter, 2:59 left'; Halftime as it is", nba.live_clock("2:59 - 1st") == "1st quarter, 2:59 left" and nba.live_clock("Halftime") == "Halftime")

qb = {"name": "Q B", "team": "KC", "game": "1", "stats": {"passing": {"YDS": "315", "TD": "0", "INT": "2"}}}
try:
    sc = nfl.star_score({**qb, "stats": {"passing": {"C/ATT": "25/40", "YDS": "315", "TD": "0", "INT": "2"}}})
except Exception as e:
    sc = repr(e)
check("NFL: a 315-yard game with more interceptions than touchdowns is never a star night", sc == 0.0, sc)

one = {"matches": [{"match": "A v B"}]}
check("a round-up box needs two games: one game played gives no box", roundup.html(one, 10) == "" and roundup.html({"matches": [{"match": "A v B"}, {"match": "C v D"}]}, 10) != "")
check("Story Of The Day: naming the outlet is caught", around.OUTLET_TALK.search("The Athletic reports that X") and not around.OUTLET_TALK.search("Arsenal signed a new striker"))

from kickoff import bigstuff as _bs  # noqa: E402
_h = _bs.html([], news=[{"text": "NFL: Jaguars sign safety Jessie Bates to 3-year, $66M extension", "us": True}, {"text": "Football: Amorim sacked by Manchester United", "us": False}])
check("signings and contracts go to Moves, not Biggest News (D, 6 Dec)", _h.index("Biggest News") < _h.index("Amorim") < _h.index("<h3>Moves</h3>") < _h.index("Jessie Bates"), _h)
from kickoff import cricket as _cr, morning as _mo  # noqa: E402
_fm = {"id": "1", "name": "Sydney Sixers Women vs Perth Scorchers Women, Final", "matchEnded": True, "teams": ["Sydney Sixers Women", "Perth Scorchers Women"],
       "status": "Sydney Sixers Women won by 1 wkt", "class": {"kind": "league", "label": "WBBL"}}
_fc = _cr.final_cards([_fm, {**_fm, "id": "2", "name": "X vs Y, 2nd Semi-Final"}], {})
check("a finished final is a gold card headed with its competition; a semi-final is not (D, 6 Dec)", _fc.count("callout") == 1 and "WBBL final" in _fc and "won by 1 wicket" in _fc, _fc)
_ot = '<ul><li>Cricket: Sydney Sixers W v Perth Scorchers W · Final (WBBL), 4:10pm</li><li>Cricket: A v B · 1st Semi-Final (BBL)</li></ul>'
check("a final in On Today is a running story; a semi-final is not", _mo.finals_today(_ot) == ["Final today: Cricket: Sydney Sixers W v Perth Scorchers W · Final (WBBL), 4:10pm"], _mo.finals_today(_ot))
from datetime import date  # noqa: E402
from kickoff import context as _cx  # noqa: E402
_lis = ["<li>Leon Marchand (France), Men's 400m individual medley (short course), 3:52.23 (World Championships, Beijing)</li>"]
_wf = lambda u, p=None: ({"pages": [{"key": "2026_World_Aquatics_Swimming_Championships_(25_m)", "title": "2026 World Aquatics Swimming Championships (25 m)"}]} if "search" in u  # noqa: E731
                         else {"extract": "The 2026 World Aquatics Swimming Championships (25 m) is held in Beijing, China, from 1 to 6 December 2026.", "title": "x"})
_g = _cx.group(_lis, "swimming", date(2026, 12, 3), {}, _wf)[0]
check("short-course swimming: no introduction, just 'Short-course ..., day 3 of 6' over its records (D, 6 Dec)",
      "intro" not in _g and "Short-course World Championships, Beijing · day 3 of 6" in _g, _g)
# 12 Dec 2026: the NBA Cup final was a plain "NBA: Spurs v Celtics" in On Today, and Running Stories never saw it (ESPN: "NBA Cup Championship", no dash)
from kickoff import fixtures as _fx  # noqa: E402
check("an NBA Cup game is named in On Today: '· NBA Cup final'", _fx.cup_tag("Championship") == " · NBA Cup final" and _fx.cup_tag(None) == "")
from datetime import date as _dd  # noqa: E402
_cupfeed = {"events": [{"date": "2026-12-12T01:00Z", "competitions": [{"notes": [{"headline": "NBA Cup Championship"}], "status": {"type": {"state": "pre"}},
            "competitors": [{"homeAway": "home", "team": {"displayName": "Boston Celtics"}}, {"homeAway": "away", "team": {"displayName": "San Antonio Spurs"}}]}]}]}
_line = _mo.nba_cup_line(_dd(2026, 12, 12), fetch=lambda url, params: _cupfeed if params["dates"] == "20261211" else {"events": []})
check("the NBA Cup final is seen as the final: 'NBA Cup final: San Antonio Spurs v Boston Celtics, 9am.'", _line.startswith("NBA Cup final: San Antonio Spurs v Boston Celtics"), _line)
print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
