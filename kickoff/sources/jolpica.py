"""F1 data from the Jolpica API (the community-run successor to Ergast). Free, no key. Be polite: a short pause between calls
(its limits are a few calls a second and a few hundred an hour; one edition needs about a dozen)."""
import time

from kickoff import http

BASE = "https://api.jolpi.ca/ergast/f1/"
PAUSE = 0.4


class Api:
    """One object per run. Every method returns plain data, or raises SourceError (messages never contain URLs)."""

    def __init__(self, get_json=http.get_json, pause=PAUSE, backup="openf1"):
        self._get, self.pause, self.calls = get_json, pause, 0
        if backup == "openf1":
            from kickoff.sources import openf1
            backup = openf1.Source()
        self.backup, self.filled = backup, []            # OpenF1 fills the lap and race times Jolpica has left blank (D, 2026-11-08)

    def _call(self, path):
        if self.calls:
            time.sleep(self.pause)
        self.calls += 1
        return self._get(BASE + path)["MRData"]

    def schedule(self, season):
        return self._call(f"{season}.json?limit=40")["RaceTable"]["Races"]

    def _race(self, season, rnd, what):
        races = self._call(f"{season}/{rnd}/{what}.json")["RaceTable"]["Races"]
        return races[0] if races else None

    def _filled(self, race, season, what):
        """The race as Jolpica gave it, with blank times filled from the backup (OpenF1) when it has them. A backup that fails changes nothing."""
        key = {"qualifying": "QualifyingResults", "sprint": "SprintResults", "results": "Results"}[what]
        rows = (race or {}).get(key) or []
        if not (rows and self.backup):
            return race
        blank = (not any(x.get(k) for x in rows for k in ("Q1", "Q2", "Q3"))) if what == "qualifying" else \
            any(x.get("status") == "Finished" and not (x.get("Time") or {}).get("time") for x in rows)
        if not blank:
            return race
        try:
            from kickoff.sources import openf1
            sk = self.backup.session_key(season, race["date"], what)
            got = self.backup.results(sk) if sk else {}
            n = (openf1.fill_qualifying if what == "qualifying" else openf1.fill_race)(rows, got)
            if n:
                self.filled.append(f"{race.get('raceName', '')} {what}: {n} times from OpenF1")
        except Exception:
            pass
        return race

    def _whole(self, season, rnd, what):
        """The whole session from the backup (OpenF1) when Jolpica has no rows for it yet, shaped as Jolpica's; None when the backup has
        nothing either. Drivers are matched to Jolpica's own records by car number, then three-letter code, so career counts still work."""
        from kickoff.sources import openf1
        key = {"qualifying": "QualifyingResults", "sprint": "SprintResults", "results": "Results"}[what]
        meta = next((x for x in self.schedule(season) if str(x.get("round")) == str(rnd)), None)
        sk = self.backup.session_key(meta["season"], meta["date"], what) if meta else None
        got = self.backup.results(sk) if sk else {}
        if not got:
            return None
        people = self.backup.drivers(sk)
        grid = {}
        if what != "qualifying":
            try:
                grid = self.backup.grid(sk)
            except Exception:
                grid = {}
        known = self._call(f"{meta['season']}/drivers.json?limit=100")["DriverTable"]["Drivers"]
        teams = self._call(f"{meta['season']}/constructors.json?limit=40")["ConstructorTable"]["Constructors"]
        squash = lambda t: "".join(c for c in (t or "").lower() if c.isalnum())  # noqa: E731

        def match(num, p):
            d = next((x for x in known if x.get("permanentNumber") == num), None) or \
                next((x for x in known if p.get("name_acronym") and x.get("code") == p.get("name_acronym")), None)
            if not d:
                d = {"driverId": "", "code": p.get("name_acronym", ""), "givenName": (p.get("first_name") or "").title(),
                     "familyName": (p.get("last_name") or "").title()}
            t = squash(p.get("team_name"))
            c = next((x for x in teams if t and (squash(x["name"]) in t or t in squash(x["name"]))), None) or {"constructorId": "", "name": p.get("team_name") or ""}
            return d, c
        rows = openf1.build_rows(what, got, people, match, grid)
        if not rows:
            return None
        self.filled.append(f"{meta.get('raceName', '')} {what}: whole session from OpenF1")
        return {**meta, key: rows}

    def _session(self, season, rnd, what):
        race = self._race(season, rnd, what)
        key = {"qualifying": "QualifyingResults", "sprint": "SprintResults", "results": "Results"}[what]
        if (race or {}).get(key) or not self.backup:
            return self._filled(race, season, what)
        try:
            return self._whole(season, rnd, what) or race
        except Exception:
            return race

    def results(self, season, rnd):
        return self._session(season, rnd, "results")

    def qualifying(self, season, rnd):
        return self._session(season, rnd, "qualifying")

    def sprint(self, season, rnd):
        return self._session(season, rnd, "sprint")

    def driver_standings(self, season, rnd):
        lists = self._call(f"{season}/{rnd}/driverStandings.json")["StandingsTable"]["StandingsLists"]
        return lists[0] if lists else None

    def constructor_standings(self, season, rnd):
        lists = self._call(f"{season}/{rnd}/constructorStandings.json")["StandingsTable"]["StandingsLists"]
        return lists[0] if lists else None

    def finishes(self, driver_id, position):
        """How many times this driver has finished in this position, across his career (including any race just added)."""
        return int(self._call(f"drivers/{driver_id}/results/{position}.json?limit=1")["total"])

    def poles(self, driver_id):
        """Career poles. Jolpica's 'qualifying/1' filter also returns sessions the driver did not start first (Hadjar, 6 Dec 2026: 4 races, one of them a
        pole), so each returned session is checked for position 1."""
        d = self._call(f"drivers/{driver_id}/qualifying/1.json?limit=100")
        races = d["RaceTable"]["Races"]
        if int(d.get("total") or 0) > len(races):        # more than a hundred: no first pole to tell, the count is enough
            return int(d["total"])
        return sum(1 for x in races for q in x.get("QualifyingResults") or [] if q.get("position") == "1")
