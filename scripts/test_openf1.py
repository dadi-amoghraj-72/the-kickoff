"""Tests for OpenF1 as the backup for Jolpica's blank lap and race times (kickoff/sources/openf1.py, D 2026-11-08: the Brazilian GP qualifying had its order and no times
at 8:41am Singapore time). Run: .venv/bin/python scripts/test_openf1.py"""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import f1  # noqa: E402
from kickoff.sources import jolpica, openf1  # noqa: E402

results = []


def check(name, ok, detail=""):
    ok = bool(ok)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {str(detail)[:300]}"))
    results.append(ok)


# Brazil 2026 as both sources really had it at 9am SGT on 8 November (three drivers kept)
drv = lambda n, code, fam, team: {"number": n, "Driver": {"driverId": fam.lower(), "code": code, "givenName": "X", "familyName": fam}, "Constructor": {"name": team}}  # noqa: E731
QUALI = {"raceName": "Brazilian Grand Prix", "date": "2026-11-08", "QualifyingResults": [
    {**drv("1", "NOR", "Norris", "McLaren"), "position": "1", "Q1": "", "Q2": "", "Q3": ""},
    {**drv("63", "RUS", "Russell", "Mercedes"), "position": "2", "Q1": "", "Q2": "", "Q3": ""},
    {**drv("5", "BOR", "Bortoleto", "Audi"), "position": "22", "Q1": "", "Q2": "", "Q3": ""}]}
OPEN = [{"position": 1, "driver_number": 1, "duration": [90.939, 89.207, 87.47], "gap_to_leader": [0.0, 2.462, 0.0]},
        {"position": 2, "driver_number": 63, "duration": [91.206, 86.745, 87.674], "gap_to_leader": [0.267, 0.0, 0.204]},
        {"position": 22, "driver_number": 5, "duration": [101.564, None, None], "gap_to_leader": [10.6, None, None]}]
SESSIONS = [{"session_key": 11200, "session_name": "Qualifying", "date_start": "2026-10-31T21:00:00+00:00"},
            {"session_key": 11408, "session_name": "Qualifying", "date_start": "2026-11-07T18:00:00+00:00"}]


def fake_get(jolpica_race, what="qualifying", open_rows=OPEN, sessions=SESSIONS, boom=False):
    asked = []

    def get(url):
        asked.append(url)
        if "openf1" in url:
            if boom:
                raise RuntimeError("OpenF1 down")
            return sessions if "sessions?" in url else open_rows if "session_key=11408" in url else []
        return {"MRData": {"RaceTable": {"Races": [copy.deepcopy(jolpica_race)]}}}
    return get, asked


check("clock: 87.47s is 1:27.470, a race of 8428.77s is 2:20:28", openf1.clock(87.47) == "1:27.470" and openf1.clock(59.5) == "59.500" and openf1.clock(8428.772, hours=True) == "2:20:28")
get, asked = fake_get(QUALI)
api = jolpica.Api(get_json=get, pause=0, backup=openf1.Source(get_json=get, pause=0))
q = api.qualifying(2026, 20)["QualifyingResults"]
check("Jolpica's blank qualifying is filled from OpenF1 by car number: Norris 1:30.939 / 1:29.207 / 1:27.470", (q[0]["Q1"], q[0]["Q2"], q[0]["Q3"]) == ("1:30.939", "1:29.207", "1:27.470"), q[0])
check("a driver out in Q1 has only their Q1 time (no 'None')", (q[2]["Q1"], q[2]["Q2"], q[2]["Q3"]) == ("1:41.564", "", ""), q[2])
check("the right weekend's session is used (the qualifying of the race's own weekend, not last week's)", any("session_key=11408" in u for u in asked) and not any("session_key=11200" in u for u in asked), asked)
check("the pole line is whole again: time and gap to P2", f1.quali_summary(q) == "Pole: X Norris (McLaren), 1:27.470, 0.204s ahead of X Russell.", f1.quali_summary(q))
check("and the table has its times", "1:27.470" in f1.qualifying_table(q) and "not published" not in f1.qualifying_table(q))
check("what was filled is noted for the run log", api.filled == ["Brazilian Grand Prix qualifying: 3 times from OpenF1"], api.filled)
full = copy.deepcopy(QUALI)
full["QualifyingResults"][0].update(Q1="1:30.9", Q2="1:29.2", Q3="1:27.4")
get2, asked2 = fake_get(full)
api2 = jolpica.Api(get_json=get2, pause=0, backup=openf1.Source(get_json=get2, pause=0))
api2.qualifying(2026, 20)
check("Jolpica with its times: OpenF1 is never asked", not any("openf1" in u for u in asked2), asked2)
get3, _ = fake_get(QUALI, boom=True)
api3 = jolpica.Api(get_json=get3, pause=0, backup=openf1.Source(get_json=get3, pause=0))
q3 = api3.qualifying(2026, 20)["QualifyingResults"]
check("OpenF1 down: Jolpica's rows as they were, no error (the table shows the order and the note)", q3[0]["Q3"] == "" and "not published" in f1.qualifying_table(q3))

RACE = {"raceName": "Brazilian Grand Prix", "date": "2026-11-08", "Results": [
    {**drv("1", "NOR", "Norris", "McLaren"), "position": "1", "status": "Finished", "Time": None, "laps": "71", "points": "25", "grid": "1"},
    {**drv("63", "RUS", "Russell", "Mercedes"), "position": "2", "status": "Finished", "Time": None, "laps": "71", "points": "18", "grid": "2"},
    {**drv("5", "BOR", "Bortoleto", "Audi"), "position": "20", "status": "Retired", "Time": None, "laps": "5", "points": "0", "grid": "22"}]}
ORACE = [{"driver_number": 1, "duration": 5600.123, "gap_to_leader": 0}, {"driver_number": 63, "duration": 5601.5, "gap_to_leader": 1.377}, {"driver_number": 5, "duration": None, "gap_to_leader": None, "dnf": True}]
get4, _ = fake_get(RACE, open_rows=ORACE, sessions=[{"session_key": 11408, "session_name": "Race", "date_start": "2026-11-08T17:00:00+00:00"}])
r = jolpica.Api(get_json=get4, pause=0, backup=openf1.Source(get_json=get4, pause=0)).results(2026, 20)["Results"]
check("a race without times: the winner's time and the gaps from OpenF1; a retirement keeps no time", r[0]["Time"] == {"time": "1:33:20"} and r[1]["Time"] == {"time": "+1.377"} and r[2]["Time"] is None, [x["Time"] for x in r])

# Qatar 2026 qualifying (29 Nov): Jolpica had no rows at all at 7:27am SGT; the whole table now comes from OpenF1
SCHED = [{"season": "2026", "round": "22", "raceName": "Qatar Grand Prix", "date": "2026-11-29", "Circuit": {"Location": {"locality": "Lusail"}}}]
KNOWN = [{"driverId": "russell", "permanentNumber": "63", "code": "RUS", "givenName": "George", "familyName": "Russell"},
         {"driverId": "max_verstappen", "permanentNumber": "33", "code": "VER", "givenName": "Max", "familyName": "Verstappen"}]
TEAMS = [{"constructorId": "mercedes", "name": "Mercedes"}, {"constructorId": "red_bull", "name": "Red Bull"}]
OQ = [{"position": 1, "driver_number": 63, "duration": [83.1, 82.5, 81.9]}, {"position": 2, "driver_number": 3, "duration": [83.4, 82.7, 82.05]},
      {"position": 3, "driver_number": 99, "duration": [84.0, None, None]}, {"position": None, "driver_number": 7, "dns": True}]
PEOPLE = [{"driver_number": 63, "name_acronym": "RUS", "team_name": "Mercedes"}, {"driver_number": 3, "name_acronym": "VER", "team_name": "Red Bull Racing"},
          {"driver_number": 99, "name_acronym": "NEW", "first_name": "Sam", "last_name": "NEWMAN", "team_name": "Mystery F1 Team"}]


def fake_qatar(what="Qualifying", open_rows=OQ, grid=()):
    def get(url):
        if "openf1" in url:
            if "sessions?" in url:
                return [{"session_key": 11500, "session_name": what, "date_start": "2026-11-28T18:00:00+00:00"}]
            if "session_result" in url:
                return open_rows
            if "drivers?" in url:
                return PEOPLE
            if "starting_grid" in url:
                return list(grid)
            return []
        if url.endswith("2026.json?limit=40"):
            return {"MRData": {"RaceTable": {"Races": SCHED}}}
        if "drivers.json" in url:
            return {"MRData": {"DriverTable": {"Drivers": KNOWN}}}
        if "constructors.json" in url:
            return {"MRData": {"ConstructorTable": {"Constructors": TEAMS}}}
        return {"MRData": {"RaceTable": {"Races": []}}}
    return get


g = fake_qatar()
apiq = jolpica.Api(get_json=g, pause=0, backup=openf1.Source(get_json=g, pause=0))
dq = apiq.qualifying("2026", 22)
rows = (dq or {}).get("QualifyingResults") or []
check("Jolpica empty: the whole qualifying comes from OpenF1, in order, with times", [x["position"] for x in rows] == ["1", "2", "3"] and rows[0]["Q3"] == "1:21.900", rows)
check("drivers matched to Jolpica's own records (by number, then code: Verstappen races as 3)", rows[0]["Driver"]["driverId"] == "russell" and rows[1]["Driver"]["driverId"] == "max_verstappen", [x["Driver"] for x in rows])
check("teams matched to Jolpica's names ('Red Bull Racing' is Red Bull)", rows[1]["Constructor"]["constructorId"] == "red_bull", rows[1]["Constructor"])
check("an unknown driver still gets a name from OpenF1", f1.short_name(rows[2]["Driver"]) == "S. Newman" and rows[2]["Q2"] == "", rows[2])
check("the race's details come from the schedule (heading works)", dq["raceName"] == "Qatar Grand Prix" and f1.heading(dq, 24).startswith("Race 22/24"), dq.get("raceName"))
check("pole line and table", f1.quali_summary(rows).startswith("Pole: George Russell") or "Russell" in f1.quali_summary(rows), f1.quali_summary(rows))
check("noted for the run log", apiq.filled == ["Qatar Grand Prix qualifying: whole session from OpenF1"], apiq.filled)
g0 = fake_qatar(open_rows=[])
d0 = jolpica.Api(get_json=g0, pause=0, backup=openf1.Source(get_json=g0, pause=0)).qualifying("2026", 22)
check("neither source has it: still 'not published' (no rows), no error", not (d0 or {}).get("QualifyingResults"), d0)
gb = fake_qatar(open_rows=None)
def boom(url):
    if "openf1" in url:
        raise RuntimeError("HTTP 401")
    return gb(url)
db = jolpica.Api(get_json=boom, pause=0, backup=openf1.Source(get_json=boom, pause=0)).qualifying("2026", 22)
check("OpenF1 refusing (401 during a live session): no error, nothing shown", not (db or {}).get("QualifyingResults"), db)
OR = [{"position": 1, "driver_number": 63, "duration": 5400.5, "gap_to_leader": 0, "number_of_laps": 57, "points": 25},
      {"position": 2, "driver_number": 3, "duration": 5402.0, "gap_to_leader": 1.5, "number_of_laps": 57, "points": 18},
      {"position": 3, "driver_number": 99, "gap_to_leader": "+1 LAP", "number_of_laps": 56, "points": 15}]
gr = fake_qatar("Race", OR)
rr = jolpica.Api(get_json=gr, pause=0, backup=openf1.Source(get_json=gr, pause=0)).results("2026", 22)["Results"]
check("a race from OpenF1: winner's time, gap, a lapped car", rr[0]["Time"] == {"time": "1:30:00"} and rr[1]["Time"] == {"time": "+1.500"} and rr[2]["status"] == "+1 Lap", rr)
check("no grid known: the summary says who won, never 'from the pit lane'", "pit lane" not in f1.race_summary(rr) and f1.race_summary(rr).startswith("George Russell (Mercedes) won,"), f1.race_summary(rr))
check("and no made-up places gained", all(f1.places_gained(x) is None for x in rr))
grg = fake_qatar("Race", OR, grid=[{"driver_number": 63, "position": 2}, {"driver_number": 3, "position": 1}])
rg = jolpica.Api(get_json=grg, pause=0, backup=openf1.Source(get_json=grg, pause=0)).results("2026", 22)["Results"]
check("with OpenF1's starting grid: 'from P2', places gained", "from P2 on the grid" in f1.race_summary(rg) and f1.places_gained(rg[0]) == 1, f1.race_summary(rg))

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
