"""Offline tests for the F1 block, on saved real Jolpica responses (2026 season). Run: python3 scripts/test_f1.py"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import f1  # noqa: E402

FX = ROOT / "tests" / "fixtures"
L = lambda n: json.loads((FX / n).read_text())["MRData"]  # noqa: E731
SCHED = L("jolpica_schedule_2026.json")["RaceTable"]["Races"]
RACE18 = L("jolpica_results_18.json")["RaceTable"]["Races"][0]
Q18 = L("jolpica_quali_18.json")["RaceTable"]["Races"][0]
Q19 = L("jolpica_quali_19.json")["RaceTable"]["Races"][0]
SPR17 = L("jolpica_sprint_17.json")["RaceTable"]["Races"][0]
DS18 = L("jolpica_dstand_18.json")["StandingsTable"]["StandingsLists"][0]
CS18 = L("jolpica_cstand_18.json")["StandingsTable"]["StandingsLists"][0]
COUNTS = json.loads((FX / "jolpica_counts.json").read_text())
ROWS = RACE18["Results"]
results = []


def shift(ds, rows, label, sign):
    """Standings with this race's points taken off (sign -1) or added (+1): the round before or after."""
    got = {x["Driver"]["driverId"]: float(x["points"]) for x in rows}
    return {**ds, "round": label, "DriverStandings": [{**x, "points": str(int(float(x["points"]) + sign * got.get(x["Driver"]["driverId"], 0)))} for x in ds["DriverStandings"]]}


DS17 = shift(DS18, ROWS, "17", -1)


def check(name, ok, detail=""):
    ok = bool(ok)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {str(detail)[:300]}"))
    results.append(ok)


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


class FakeApi:
    """Answers from the fixtures. results_for / qualifying_for / sprint_for: {round: race dict}; raises for rounds in `broken`."""

    def __init__(self, results_for=None, qualifying_for=None, sprint_for=None, dstand=None, broken=()):
        self.results_for, self.qualifying_for, self.sprint_for = results_for or {}, qualifying_for or {}, sprint_for or {}
        self.dstand = {18: DS18, 17: DS17} if dstand is None else dstand
        self.broken, self.calls, self.log = set(broken), 0, []

    def _hit(self, what, rnd):
        self.calls += 1
        self.log.append((what, rnd))
        if (what, rnd) in self.broken:
            raise RuntimeError("source down")

    def schedule(self, season):
        self._hit("schedule", season)
        return SCHED

    def results(self, season, rnd):
        self._hit("results", rnd)
        return self.results_for.get(int(rnd))

    def qualifying(self, season, rnd):
        self._hit("qualifying", rnd)
        return self.qualifying_for.get(int(rnd))

    def sprint(self, season, rnd):
        self._hit("sprint", rnd)
        return self.sprint_for.get(int(rnd))

    def driver_standings(self, season, rnd):
        self._hit("dstand", rnd)
        return self.dstand.get(int(rnd))

    def constructor_standings(self, season, rnd):
        self._hit("cstand", rnd)
        return {**CS18, "round": str(rnd)} if int(rnd) in self.dstand else None

    def finishes(self, did, pos):
        self._hit("finishes", (did, pos))
        return COUNTS[did]["results"][str(pos)] if did in COUNTS else 99

    def poles(self, did):
        self._hit("poles", did)
        return COUNTS[did]["poles"] if did in COUNTS else 99


# ---- Which sessions are due ----
W = utc(2026, 10, 25, 15, 15)
names = lambda ds: [d["id"] for d in ds]  # noqa: E731
check("the US GP race (ends about 22:30 UTC on 25 Oct) is due in the edition that follows it", names(f1.due_sessions(SCHED, utc(2026, 10, 26, 2, 0), W)) == ["2026-18-race"], names(f1.due_sessions(SCHED, utc(2026, 10, 26, 2, 0), W)))
check("a Saturday qualifying and the Sunday race can both be due after a missed day, in weekend order qualifying then race",
      names(f1.due_sessions(SCHED, utc(2026, 11, 2, 3, 0), utc(2026, 10, 31, 20, 0))) == ["2026-19-qualifying", "2026-19-race"])
check("a race that has not finished yet is not due", names(f1.due_sessions(SCHED, utc(2026, 11, 1, 20, 30), utc(2026, 10, 31, 23, 15))) == [])
check("a session already reported is not shown again", names(f1.due_sessions(SCHED, utc(2026, 10, 26, 2, 0), W, reported=["2026-18-race"])) == [])
check("a session before the window comes back only while it is pending, and only for 6 days", names(f1.due_sessions(SCHED, utc(2026, 10, 28, 2, 0), utc(2026, 10, 27, 15, 0))) == []
      and names(f1.due_sessions(SCHED, utc(2026, 10, 28, 2, 0), utc(2026, 10, 27, 15, 0), pending=["2026-18-race"])) == ["2026-18-race"]
      and names(f1.due_sessions(SCHED, utc(2026, 11, 5, 2, 0), utc(2026, 11, 4, 15, 0), pending=["2026-18-race"])) == [])
check("a sprint weekend has qualifying, sprint and race sessions (Singapore, round 17)", names(f1.due_sessions(SCHED, utc(2026, 10, 12, 2, 0), utc(2026, 10, 10, 8, 0))) == ["2026-17-qualifying", "2026-17-sprint", "2026-17-race"],
      names(f1.due_sessions(SCHED, utc(2026, 10, 12, 2, 0), utc(2026, 10, 10, 8, 0))))
check("practice sessions and sprint qualifying are never due", all(d["session"] in ("qualifying", "sprint", "race") for d in f1.due_sessions(SCHED, utc(2026, 12, 20), utc(2026, 1, 1))))

# ---- Tables, against the saved US GP ----
tbl = f1.results_table("Race", ROWS)
cells = lambda html: [re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td[^>]*>.*?</td>", html)]  # noqa: E731
c = cells(tbl)
check("the race table has all 22 drivers, 5 columns each (P, Driver, +/-, Gap, Pts)", len(c) == 22 * 5 and len(re.findall(r"<tr[ >]", tbl)) == 22 + 2, len(c))
check("points in the table add up to the 101 the top ten scored", sum(int(c[i * 5 + 4]) for i in range(22)) == 101, sum(int(c[i * 5 + 4]) for i in range(22)))
check("winner row: K. Antonelli, level, race time to the second, 25 points; second row is a gap", c[:5] == ["1", "K. Antonelli", "–", "1:35:16", "25"] and c[5:7] == ["2", "C. Leclerc"] and c[8:10] == ["+13.078", "18"], c[:10])
check("lapped cars show laps down, retirements show DNF", c[11 * 5 + 3] == "+1 lap" and c[19 * 5 + 3] == "DNF" and c[21 * 5 + 3] == "DNF", [c[i * 5 + 3] for i in (11, 19, 21)])
check("driver tables use three-letter team codes (RB is Racing Bulls; unknown teams get their first three letters)", f1.abbr("RB F1 Team") == "RB" and f1.abbr("Red Bull") == "RBR" and f1.abbr("Aston Martin") == "AMR" and f1.abbr("Haas F1 Team") == "HAA" and f1.abbr("Zeta Racing") == "ZET")
check("short_name: initial and surname; a double given name uses the last part (Andrea Kimi is K.); no names falls back to the code; accents kept", f1.short_name({"givenName": "Max", "familyName": "Verstappen"}) == "M. Verstappen" and f1.short_name({"givenName": "Andrea Kimi", "familyName": "Antonelli"}) == "K. Antonelli" and f1.short_name({"code": "XYZ"}) == "XYZ" and f1.short_name({"givenName": "Nico", "familyName": "Hülkenberg"}) == "N. Hülkenberg")
check("team names are short ('RB F1 Team' is Racing Bulls, '... F1 Team' loses the suffix)", f1.team("RB F1 Team") == "Racing Bulls" and f1.team("Haas F1 Team") == "Haas" and f1.team("Aston Martin") == "Aston Martin")
check("the number columns are right-aligned like every other table", tbl.count('<th class="n">') == 4 and tbl.count('<td class="n">') == 22 * 4)
qt = cells(f1.qualifying_table(Q18["QualifyingResults"]))
check("qualifying table: pole is ANT, Q3, 1:34.035; a Q1 exit shows its Q1 time (Bottas 22nd); 4 columns each", qt[:4] == ["1", "K. Antonelli", "Q3", "1:34.035"] and qt[-4:] == ["22", "V. Bottas", "Q1", "1:37.523"] and len(qt) == 22 * 4, (qt[:4], qt[-4:]))
check("Lawson, 10th with no Q3 time, shows his Q2 time marked Q2 (so 9th Lindblad's slower Q3 lap does not look out of order)", qt[9 * 4:9 * 4 + 4] == ["10", "L. Lawson", "Q2", "1:35.058"], qt[36:40])
check("the tables use the compact style", f1.qualifying_table(Q18["QualifyingResults"]).startswith('<div class="pts f1">') and tbl.startswith('<div class="pts f1') and f1.driver_standings_table(DS18, 18).startswith('<div class="pts f1">'))
ds = f1.driver_standings_table(DS18, 18)
check("driver standings: top 10, leader Antonelli on 365", len(re.findall(r"<tr[ >]", ds)) == 12 and cells(ds)[:4][1] == "K. Antonelli" and cells(ds)[3] == "365" and "top 10" in ds, cells(ds)[:4])
lawson = lambda html: cells(html)[cells(html).index("L. Lawson") + 1]  # noqa: E731
check("a driver listed under two teams in the standings (Lawson) shows the team from the race: Racing Bulls, not Red Bull", lawson(f1.driver_standings_table(DS18, 18, teams={x["Driver"]["driverId"]: x["Constructor"]["name"] for x in ROWS})) == "RB"
      and lawson(ds) in ("RB", "RBR"))
cs = f1.constructor_standings_table(CS18, 18)
check("constructor standings: all 11 teams, Mercedes first on 607", len(re.findall(r"<tr[ >]", cs)) == 13 and cells(cs)[:3] == ["1", "Mercedes", "607"], cells(cs)[:3])

# ---- Round-up lines ----
check("race line: winner, start, margin, fastest lap, retirements", f1.race_summary(ROWS) == "Kimi Antonelli (Mercedes) won from pole, 13.078s ahead of Charles Leclerc. 3 did not finish.\nFastest lap: Charles Leclerc, 1:37.976.", f1.race_summary(ROWS))
_bare = [{k: v for k, v in x.items() if k not in ("Q1", "Q2", "Q3")} for x in Q18["QualifyingResults"]]
check("qualifying published before its lap times (Brazil, 8 Nov 2026): the pole line has no dangling comma and the table shows the order without empty columns",
      f1.quali_summary(_bare) == "Pole: Kimi Antonelli (Mercedes)." and ">Time</th>" not in f1.qualifying_table(_bare) and "not published by the data source yet" in f1.qualifying_table(_bare)
      and "<td class=\"n\"></td>" not in f1.qualifying_table(_bare), (f1.quali_summary(_bare), f1.qualifying_table(_bare)[:300]))
check("qualifying line: pole, time, margin to P2 (94.214 - 94.035 = 0.179)", f1.quali_summary(Q18["QualifyingResults"]) == "Pole: Kimi Antonelli (Mercedes), 1:34.035, 0.179s ahead of Max Verstappen.", f1.quali_summary(Q18["QualifyingResults"]))
check("the fastest lap is always on its own line, in the page too", f1.race_summary(ROWS).split("\n")[1].startswith("Fastest lap:") and "<br>Fastest lap:" in f1.session_html({"season": "2026", "round": 18, "session": "race", "race": RACE18}, FakeApi(results_for={18: RACE18}))[0])
check("seconds() reads lap times and gaps", f1.seconds("1:34.035") == 94.035 and f1.seconds("+13.078") == 13.078 and abs(f1.seconds("+1:19.183") - 79.183) < 1e-9 and f1.seconds("DNF") is None and f1.seconds(None) is None)

# ---- Standouts ----
mk = lambda pos, grid, status="Finished", code="X": {"position": str(pos), "grid": str(grid), "status": status, "laps": "50", "Driver": {"givenName": "Gi", "familyName": code, "driverId": code.lower(), "code": code},  # noqa: E731
                                                       "Constructor": {"name": "Haas F1 Team"}}
pm = lambda i: c[i * 5 + 2]  # noqa: E731
check("arrows in the table: gained places ▲, lost places ▼, retirements –", all(pm(i) == "–" for i in (19, 20, 21)) and pm(0) == "–" and
      {x["Driver"]["code"]: pm(i) for i, x in enumerate(ROWS)}["BOR"] == "▲8", [pm(i) for i in range(22)])
check("every arrow equals grid minus finish, checked against the saved results", all(
      (pm(i) == "–") == (f1.places_gained(x) in (None, 0)) and (f1.places_gained(x) is None or f1.places_gained(x) == int(x["grid"]) - int(x["position"])) for i, x in enumerate(ROWS)))
check("moved(): up, down, level, pit lane, out", f1.moved(mk(3, 9)) == "▲6" and f1.moved(mk(9, 3)) == "▼6" and f1.moved(mk(4, 4)) == "–" and f1.moved(mk(5, 0)) == "–" and f1.moved(mk(6, 2, "Retired")) == "–")
bm = f1.biggest_mover(ROWS)
check("the real US GP's Biggest Mover is Bortoleto, 21st to 13th (▲8)", len(bm) == 1 and bm[0].startswith("Biggest Mover: Gabriel Bortoleto") and "P21 on the grid to P13 (▲8)" in bm[0], bm)
check("Biggest Mover needs 4 places; picks the largest; ignores retirements", f1.biggest_mover([mk(5, 8)]) == [] and f1.biggest_mover([mk(5, 9)]) != [] and "P20" in f1.biggest_mover([mk(5, 9), mk(8, 20)])[0] and f1.biggest_mover([mk(6, 20, "Retired")]) == [])
rs = lambda *xs: [dict(mk(1, 1, code="W"), laps="50")] + list(xs)  # noqa: E731
early = f1.big_moments(rs(dict(mk(20, 17, "Retired", "STR"), laps="5"), dict(mk(21, 19, "Retired", "ALO"), laps="5")))
check("two drivers of one team out after 5 laps: one Big Moment line, no cause claimed", early == ["Big Moment: STR and ALO (both Haas) out after 5 laps."], early)
check("a lap-1 retirement says lap 1", f1.big_moments(rs(dict(mk(22, 9, "Retired", "ABC"), laps="0"))) == ["Big Moment: ABC (Haas) out on lap 1."] or f1.big_moments(rs(dict(mk(22, 9, "Retired", "ABC"), laps="0"))) == ["Big Moment: ABC out on lap 1."])
check("a top-5 starter retiring mid-race is a Big Moment; a back-marker retiring mid-race is not; neither is a classified lapped finisher",
      len(f1.big_moments(rs(dict(mk(20, 3, "Retired", "TOP"), laps="31")))) == 1 and f1.big_moments(rs(dict(mk(20, 15, "Retired", "BAK"), laps="31"))) == []
      and f1.big_moments(rs(dict(mk(20, 3, "Lapped", "LAP"), laps="49"))) == [] and f1.big_moments(rs(dict(mk(20, 3, "Disqualified", "DSQ"), laps="0"))) == [])
check("never more than two Big Moment lines", len(f1.big_moments(rs(*[dict(mk(10 + i, 2, "Retired", f"R{i}"), laps=str(i * 6)) for i in range(1, 6)]))) <= 2)
check("labels are bold in the page", "<strong>Biggest Mover:</strong>" in f1._list(bm) and "<strong>Big Moment:</strong>" in f1._list(early))
fin = lambda did, pos: {("a", 1): 1, ("b", 2): 1, ("b", 1): 0, ("b", 3): 0, ("c", 3): 4, ("c", 1): 2, ("c", 2): 0}[(did, pos)]  # noqa: E731
top3 = [{**mk(1, 1, code="A"), "Driver": {"familyName": "A", "driverId": "a", "code": "A"}}, {**mk(2, 2), "Driver": {"familyName": "B", "driverId": "b", "code": "B"}},
        {**mk(3, 3), "Driver": {"familyName": "C", "driverId": "c", "code": "C"}}]
got = f1.firsts(top3, fin)
check("first win for a driver whose only win is this one; first podium for a P2 with no other podium; nothing for a P3 who has stood there four times",
      len(got) == 2 and "A (Haas): first Grand Prix win" in got[0] and "B (Haas): first podium finish" in got[1], got)
asked = []
f1.firsts(ROWS, lambda d, p: asked.append((d, p)) or COUNTS[d]["results"][str(p)])
check("for experienced drivers one call each is enough (3 calls for the whole podium)", len(asked) == 3, asked)
check("the real US podium (Antonelli, Leclerc, Verstappen) has no firsts", f1.firsts(ROWS, lambda d, p: COUNTS[d]["results"][str(p)]) == [])
q = Q18["QualifyingResults"]
clear = [dict(q[0], Q3="1:33.800"), dict(q[1], Q3="1:34.214")] + q[2:]
check("a pole 0.300s clear or more is called out (0.414 here); the real 0.179 is not", len(f1.quali_standouts(clear, lambda d: 5)) == 1 and "0.414s over Verstappen" in f1.quali_standouts(clear, lambda d: 5)[0]
      and f1.quali_standouts(q, lambda d: 5) == [])
check("a first pole is called out", f1.quali_standouts(q, lambda d: 1) == ["Antonelli (Mercedes): first pole position."], f1.quali_standouts(q, lambda d: 1))

# ---- The whole block ----
SGT_MORNING = utc(2026, 10, 26, 2, 0)
api = FakeApi(results_for={18: RACE18}, qualifying_for={18: Q18})
out = f1.run(SGT_MORNING, W, {}, api)
check("the US GP race edition: heading, race line, race table, both standings, no waiting note", "<h3>Race 18/23<br>United States Grand Prix, Austin</h3>" in out["html"] and "won from pole" in out["html"]
      and ">Race Results</th>" in out["html"] and "Drivers&#x27; standings: top 10" in out["html"].replace("'", "&#x27;") and "Constructors" in out["html"] and "Not published" not in out["html"], out["html"][:400])
check("it is remembered as reported, nothing is pending", out["state"]["reported"] == ["2026-18-race"] and out["state"]["pending"] == {}, out["state"])
check("calls: schedule, results, 3 podium checks, 3 standings (this round, the one before, constructors) = 8", api.calls == 8, api.log)
check("and tomorrow it is not shown again", f1.run(utc(2026, 10, 27, 2, 0), utc(2026, 10, 26, 15, 15), out["state"], api)["html"] == "")

# The real situation on 2 November 2026: Mexico City's race is over but its results are not published yet
RAW_NOW, RAW_W = utc(2026, 11, 2, 3, 0), utc(2026, 10, 31, 23, 15)
pend = f1.run(RAW_NOW, RAW_W, {}, FakeApi())
check("race over but no results yet: no table, a clear note, and it stays pending", "Mexico City Grand Prix race" in pend["html"] and "<table" not in pend["html"]
      and list(pend["state"]["pending"]) == ["2026-19-race"] and pend["state"]["reported"] == [], pend)
DS19 = shift(DS18, ROWS, "19", 1)  # round 19 really adds this race's points on top of round 18
later = f1.run(utc(2026, 11, 3, 3, 0), utc(2026, 11, 2, 15, 15), pend["state"], FakeApi(results_for={19: {**RACE18, "round": "19", "raceName": "Mexico City Grand Prix"}}, dstand={18: DS18, 19: DS19}))
check("the next edition picks the pending race up as soon as it is published, and clears the pending entry", ">Race Results</th>" in later["html"] and "Mexico City Grand Prix" in later["html"]
      and later["state"]["pending"] == {} and later["state"]["reported"] == ["2026-19-race"], later["state"])
stale = f1.run(utc(2026, 11, 10, 3, 0), utc(2026, 11, 9, 15, 15), {"pending": {"2026-19-race": "2026-11-01T22:30:00+00:00"}}, FakeApi())
check("a session still unpublished after 6 days is given up on, quietly", stale["state"]["pending"] == {} and stale["html"] == "", stale)
mixed = f1.run(utc(2026, 11, 2, 3, 0), utc(2026, 10, 31, 20, 0), {}, FakeApi(qualifying_for={19: Q19}, results_for={}))
check("qualifying published but race not: the qualifying table shows, the race waits (Mexico City today)", ">Qualifying Results</th>" in mixed["html"] and "Pole:" in mixed["html"]
      and "Mexico City Grand Prix race" in mixed["html"] and mixed["state"]["reported"] == ["2026-19-qualifying"], mixed["state"])
check("a race shown this morning really reaches The Big Stuff from the F1 run (it never did: the round was compared as text with a number; found 8 Nov)",
      [e["text"] for e in out["events"] if "wins the" in e["text"]] == ["F1: Kimi Antonelli wins the United States Grand Prix for Mercedes"], [e["text"] for e in out["events"]])
_pole = [e for e in mixed["events"] if "On pole" in e["text"]]
check("qualifying shown this morning: pole is a Big Stuff story that can make the headlines, below a race win, without promoting the F1 section (D, 2026-11-08)",
      len(_pole) == 1 and _pole[0]["text"].startswith("F1: On pole \u00b7 ") and "\u00b7 Mexico City Grand Prix \u00b7 " in _pole[0]["text"] and not _pole[0].get("promote")
      and _pole[0]["score"] < [e for e in out["events"] if "wins the" in e["text"]][0]["score"], [e["text"] for e in mixed["events"]])
down = f1.run(SGT_MORNING, W, {}, FakeApi(results_for={18: RACE18}, broken=[("results", 18)]))
check("a source failure on one session is kept pending, counted, and does not raise", down["stats"]["failed"] == 1 and "2026-18-race" in down["state"]["pending"] and "Not published" in down["html"], down["stats"])
wrong = f1.run(SGT_MORNING, W, {}, FakeApi(results_for={18: RACE18}, dstand={17: DS17}))
check("standings labelled for another round are not shown as if current", "Drivers" not in wrong["html"] and "not up to date at the source" in wrong["html"], wrong["html"][-300:])
# What the source did on 2 Nov 2026: standings already labelled round 19, but still holding round 18's totals
MEX = {**RACE18, "round": "19", "raceName": "Mexico City Grand Prix"}
lag = f1.run(utc(2026, 11, 2, 3, 0), utc(2026, 10, 31, 23, 15), {}, FakeApi(results_for={19: MEX}, dstand={18: DS18, 19: {**DS18, "round": "19"}}))
check("round-19 label with round-18 points: the race table shows, the standings are withheld with a note, and they are queued",
      ">Race Results</th>" in lag["html"] and "Drivers" not in lag["html"] and "not up to date at the source" in lag["html"] and "2026-19-standings" in lag["state"]["pending"]
      and "2026-19-race" in lag["state"]["reported"], lag["state"])
check("the stale standings are not retried in the same run (calls stay low)", lag["stats"]["calls"] <= 9, lag["stats"])
caught = f1.run(utc(2026, 11, 3, 3, 0), utc(2026, 11, 2, 15, 15), lag["state"], FakeApi(results_for={19: MEX}, dstand={18: DS18, 19: DS19}))
check("when the source catches up, the next edition shows just the standings, under the race's name, and clears the queue",
      "Mexico City Grand Prix" in caught["html"] and "Drivers" in caught["html"] and ">Race Results</th>" not in caught["html"] and caught["state"]["pending"] == {}
      and "2026-19-standings" in caught["state"]["reported"], caught["state"])
still = f1.run(utc(2026, 11, 3, 3, 0), utc(2026, 11, 2, 15, 15), lag["state"], FakeApi(results_for={19: MEX}, dstand={18: DS18, 19: {**DS18, "round": "19"}}))
check("if it is still stale, nothing is shown but a muted line, and it stays queued", "Drivers" not in still["html"] and "Mexico City Grand Prix standings" in still["html"] and "2026-19-standings" in still["state"]["pending"], still["html"])
check("standings_match: exact points added passes, one driver off by a point fails, no previous round fails", f1.standings_match(DS18, DS17, ROWS) and not f1.standings_match(DS18, DS18, ROWS)
      and not f1.standings_match(DS18, None, ROWS) and not f1.standings_match(DS18, shift(DS17, [dict(ROWS[0], points="1")], "17", 1), ROWS))
sprint_w = [dict(x, points="1") for x in ROWS[:2]]
with_sprint = shift(shift(DS17, ROWS, "18", 1), sprint_w, "18", 1)  # round 18 = round 17 + the race + a sprint
check("on a sprint weekend the sprint's points count too: standings that include them match, and fail when the sprint is left out",
      f1.standings_match(with_sprint, DS17, ROWS, sprint_w) and not f1.standings_match(with_sprint, DS17, ROWS), "sprint")
sprint = f1.run(utc(2026, 10, 11, 2, 0), utc(2026, 10, 10, 8, 0), {}, FakeApi(sprint_for={17: SPR17}))
sc = cells(sprint["html"][sprint["html"].index(">Sprint Results"):sprint["html"].index("</table>", sprint["html"].index(">Sprint Results"))])
check("a sprint is shown as its own table with points 8 to 1 adding to 36; the qualifying that is not published waits (the race is not over yet)",
      sum(int(sc[i * 5 + 4]) for i in range(len(sc) // 5)) == 36 and sprint["stats"]["shown"] == 1 and sprint["stats"]["waiting"] == 1 and "Singapore Grand Prix qualifying" in sprint["html"],
      (sprint["stats"], sprint["html"][-200:]))
check("in the whole block the standings use the race's teams for each driver", lawson(out["html"][out["html"].index("Drivers"):]) == "RB")
check("no sessions in the window means no F1 block", f1.run(utc(2026, 10, 30, 2, 0), utc(2026, 10, 29, 15, 15), {}, FakeApi())["html"] == "")

# A whole sprint weekend through run(): Singapore, round 17 (real race and sprint results)
RACE17 = L("jolpica_results_17.json")["RaceTable"]["Races"][0]
spr_rows = SPR17["SprintResults"]
DS16 = DS18
DS17b = shift(shift(DS16, RACE17["Results"], "17", 1), spr_rows, "17", 1)
sw = f1.run(utc(2026, 10, 12, 2, 0), utc(2026, 10, 11, 12, 0), {}, FakeApi(results_for={17: RACE17}, sprint_for={17: SPR17}, dstand={16: DS16, 17: DS17b}))
check("sprint weekend: the race's standings include the sprint's points and are accepted", "Drivers" in sw["html"] and "2026-17-standings" not in sw["state"]["pending"] and "2026-17-race" in sw["state"]["reported"], sw["state"])
nosprint = f1.run(utc(2026, 10, 12, 2, 0), utc(2026, 10, 11, 12, 0), {}, FakeApi(results_for={17: RACE17}, sprint_for={}, dstand={16: DS16, 17: DS17b}))
check("if the sprint's points cannot be found, those standings do not add up and are held back", "Drivers" not in nosprint["html"] and "2026-17-standings" in nosprint["state"]["pending"], nosprint["state"])

# ---- The championships (D, 2026-11-04): a closing note when a title is mathematically decided; real round 19 standings (Mexico City) ----
R19 = json.loads((FX / "f1_standings_r19_2026.json").read_text())
SCH_REAL = json.loads((FX / "f1_schedule_2026.json").read_text())
dn, cn = f1.title_notes(R19["ds"], R19["cs"], SCH_REAL, 19, "2026")
raw_ds = R19["ds"]["DriverStandings"]
lead = float(raw_ds[0]["points"]) - float(raw_ds[1]["points"])
left = [x for x in SCH_REAL if int(x["round"]) > 19]
check("independent: Antonelli leads Verstappen by 119 points after round 19, with four races left and no sprint among them, so at most 100 points are on offer", lead == 119 and len(left) == 4 and not any("Sprint" in x for x in left) and raw_ds[0]["Driver"]["familyName"] == "Antonelli", (lead, len(left)))
check("so the Drivers' title is decided: 'Kimi Antonelli (Mercedes) is the 2026 Drivers' World Champion with 4 races to spare.'", len(dn) == 1 and "Kimi Antonelli (Mercedes) is the 2026 Drivers&#x27; World Champion with 4 races to spare." in dn[0], dn)
check("the Constructors' title is not: Mercedes lead Ferrari by 126 and 4 one-twos are worth 172", "constructors" not in " ".join(cn) and cn == ["2026-drivers"], cn)
cn2 = f1.title_notes(R19["ds"], R19["cs"], SCH_REAL, 22, "2026", closed=["2026-drivers"])
check("after round 22 (one race left, worth at most 43) the same 126-point lead decides the Constructors' title, 'with 1 race to spare' (singular), and the Drivers' title, already said, is not said again", len(cn2[0]) == 1 and "Mercedes are the 2026 Constructors&#x27; World Champions with 1 race to spare." in cn2[0][0] and cn2[1] == ["2026-constructors"], cn2)
cn3 = f1.title_notes(R19["ds"], R19["cs"], SCH_REAL, 23, "2026")
check("after the last round there is nothing left to spare: 'is the 2026 Drivers' World Champion.' and both titles are said", len(cn3[0]) == 2 and "to spare" not in " ".join(cn3[0]) and "2026 Drivers&#x27; World Champion." in cn3[0][0], cn3)
close = json.loads(json.dumps(R19["ds"]))
close["DriverStandings"][1]["points"] = str(int(float(close["DriverStandings"][0]["points"])) - 99)
check("a lead of 99 with 100 on offer decides nothing; a lead of exactly 100 is not enough either (a tie on points is never called)", f1.title_notes(close, R19["cs"], SCH_REAL, 19, "2026")[0] == [] and f1.title_notes({**close, "DriverStandings": [close["DriverStandings"][0], {**close["DriverStandings"][1], "points": str(int(float(close["DriverStandings"][0]["points"])) - 100)}]}, R19["cs"], SCH_REAL, 19, "2026")[0] == [])
sprint_sched = [dict(x, Sprint={"date": "x"}) if x["round"] == "20" else x for x in SCH_REAL]
check("a sprint weekend adds its 8 points: with Brazil a sprint round, 108 are on offer, still under the lead of 119", f1.title_notes(R19["ds"], R19["cs"], sprint_sched, 19, "2026")[0] != [] and f1.remaining_max(sprint_sched, 19, 25, 8) == 108)
check("no standings, one driver, or an unreadable list: no note and no error", f1.title_notes(None, None, SCH_REAL, 19, "2026") == ([], []) and f1.title_notes({"DriverStandings": [raw_ds[0]]}, None, SCH_REAL, 19, "2026") == ([], []))
orig_fresh = f1.fresh_standings
f1.fresh_standings = lambda api, season, rnd, race, rows, sprint=None: (R19["ds"], R19["cs"])
try:
    t1 = f1.run(utc(2026, 11, 2, 3, 0), utc(2026, 10, 31, 23, 15), {}, FakeApi(results_for={19: {**RACE18, "round": "19", "raceName": "Mexico City Grand Prix"}}, dstand={18: DS18, 19: DS19}))
    t2 = f1.run(utc(2026, 11, 2, 3, 0), utc(2026, 10, 31, 23, 15), {"closed": t1["state"]["closed"]}, FakeApi(results_for={19: {**RACE18, "round": "19", "raceName": "Mexico City Grand Prix"}}, dstand={18: DS18, 19: DS19}))
finally:
    f1.fresh_standings = orig_fresh
check("through the F1 block: the race edition has the note after the standings, the state remembers it, and a later edition showing the same round again does not repeat it", "Drivers&#x27; World Champion with 4 races to spare" in t1["html"] and t1["html"].index("Constructors&#x27; standings") < t1["html"].index("World Champion") and "2026-drivers" in t1["state"]["closed"] and "World Champion" not in t2["html"], (t1["state"], t2["html"][-200:]))

# ---- D's F1 comments (2026-11-04): two-line heading, purple fastest lap, full names, podium accents, gold leader and platinum once decided ----
rc = SCH_REAL[18]
check("the heading is two lines: 'Race 19/23' then 'Mexico City Grand Prix, Mexico City'", f1.heading(rc, 23) == "Race 19/23\nMexico City Grand Prix, Mexico City" and f1.heading_html(f1.heading(rc, 23)) == "Race 19/23<br>Mexico City Grand Prix, Mexico City", f1.heading(rc, 23))
sm = f1.summary_html(f1.race_summary(ROWS), ROWS)
check("the race blurb has the full names (Kimi Antonelli, Charles Leclerc: the given name he is known by) and the fastest lap's time alone in purple", "Kimi Antonelli (Mercedes) won from pole" in sm and "ahead of Charles Leclerc" in sm and 'Fastest lap: Charles Leclerc, <span class="fl">1:37.976</span>.' in sm and sm.count('class="fl"') == 1 and "<br>" in sm, sm)
check("no fastest lap in the data, no purple", "class=\"fl\"" not in f1.summary_html("X won.", [{"Driver": {}, "FastestLap": {"rank": "2"}}]))
rt = f1.results_table("Race", ROWS)
check("race table: the first three rows are gold, silver and bronze (p1, p2, p3), nobody else", re.findall(r'<tr class="(p\d)">', rt) == ["p1", "p2", "p3"] and len(re.findall(r"<tr[ >]", rt)) == 22 + 2, re.findall(r'<tr class="(p\d)">', rt))
check("a sprint table gets the same podium accents; a short field (two cars) does not crash", re.findall(r'<tr class="(p\d)">', f1.results_table("Sprint", ROWS)) == ["p1", "p2", "p3"] and re.findall(r'<tr class="(p\d)">', f1.results_table("Sprint", ROWS[:2])) == ["p1", "p2"])
dsx = f1.driver_standings_table(R19["ds"], 19, decided=False)
csx = f1.constructor_standings_table(R19["cs"], 19, decided=False)
check("while the title is open the leader's row is gold (class hl) in both championship tables, and only his", dsx.count('class="hl"') == 1 and csx.count('class="hl"') == 1 and "plat" not in dsx + csx and dsx.index('class="hl"') < dsx.index("K. Antonelli"), dsx[:300])
dec = f1.titles_decided(R19["ds"], R19["cs"], SCH_REAL, 19)
check("the real round-19 standings: the Drivers' title is decided, the Constructors' is not", dec == (True, False), dec)
dsp = f1.driver_standings_table(R19["ds"], 19, decided=True)
check("once decided the leader's whole row is platinum (the pearl colour, four cells) instead of gold, the other rows plain", dsp.count('class="plat"') == 4 and 'class="hl"' not in dsp and "K. Antonelli" in dsp.split('class="plat"')[2] and len(re.findall(r"<tr[ >]", dsp)) == 12, dsp.count('class="plat"'))
shtml = f1.standings_html(R19["ds"], R19["cs"], 19, ROWS, SCH_REAL)
check("standings_html puts it together: Antonelli platinum in the drivers' table, Mercedes still gold in the constructors'", shtml.count('class="plat"') == 4 and shtml.count('class="hl"') == 1 and shtml.index('class="plat"') < shtml.index('class="hl"'), (shtml.count('class="plat"'), shtml.count('class="hl"')))
check("without a schedule (old callers) the leader is simply gold", f1.standings_html(R19["ds"], R19["cs"], 19, ROWS).count('class="hl"') == 2)
css = (ROOT / "kickoff" / "static" / "style.css").read_text()
check("the css has purple, the podium metals and the platinum text", ".f1sum .fl { color: #b57bf0" in css and "tr.p1 td" in css and "tr.p2 td" in css and "tr.p3 td" in css and ".plat {" in css)

qt = f1.qualifying_table(Q18["QualifyingResults"])
check("D, 2026-11-04: in the qualifying table only pole is gold (the first row's class p1), nobody else", re.findall(r'<tr class="(p\d)">', qt) == ["p1"] and len(re.findall(r"<tr[ >]", qt)) == len(Q18["QualifyingResults"]) + 2, re.findall(r'<tr class="(p\d)">', qt))

# ---- newest session first (D, 2026-11-05): the race table above the qualifying table when both are new in one edition
_both = f1.run(utc(2026, 11, 2, 3, 0), utc(2026, 10, 31, 20, 0), {}, FakeApi(qualifying_for={19: Q19}, results_for={19: {**RACE18, "round": "19", "raceName": "Mexico City Grand Prix"}}, dstand={18: DS18, 19: DS19}))
_h = _both["html"]
check("race first, qualifying below: when both sessions of a weekend are in one edition the Race Results table comes before the Qualifying one",
      ">Race Results</th>" in _h and ">Qualifying Results</th>" in _h and _h.index(">Race Results</th>") < _h.index(">Qualifying Results</th>"), [_h.find(">Race Results</th>"), _h.find(">Qualifying Results</th>")])

_q = [{"position": str(n), "Driver": {"givenName": "A", "familyName": f"D{n}", "code": f"D{n:02d}", "driverId": f"d{n}"}, "Q1": "1:30.0",
       **({"Q2": "1:29.5"} if n <= 15 else {}), **({"Q3": "1:29.0"} if n <= 10 else {})} for n in range(1, 21)]
_t = f1.qualifying_table(_q)
check("qualifying: a line under the last Q3 driver and the last Q2 driver, none at the bottom (D, 6 Dec)", _t.count('qcut') == 2, _t.count("qcut"))
print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
