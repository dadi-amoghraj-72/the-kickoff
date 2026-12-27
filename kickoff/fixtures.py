"""What is coming up: the games and sessions that are still to be played, for "On Today" (the next 24 hours) and "Games to Watch" (the week, on Mondays).

Each sport is read behind its own guard from a `Sources` object (the real one below, or a fake in tests), so one sport down never costs the others.
A fixture: {"sport", "comp", "text", "when" (UTC datetime), "score", "mine", "stage", "flags" (a set: clash, derby, stars)}.
Which games matter (D, 2026-11-05): D's teams and players; every playoff, play-off and knockout game (NBA, NFL, MLB, IPL, Champions League, cups), not only his teams'; Grand Slam
quarter-finals and later; every F1 session; a ordinary league game only when one of the 17 listed clubs plays."""
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from kickoff import champions, chess_live, clubs, darts, events, importance
from kickoff import cricket as cricket_mod
from kickoff import f1 as f1_mod
from kickoff import nba as nba_mod
from kickoff import nfl as nfl_mod
from kickoff import tennis as tennis_mod
from kickoff.sources import espn

ET = ZoneInfo("America/New_York")
SGT = ZoneInfo("Asia/Singapore")

# Derbies and classics among the listed clubs, by ESPN team id.
DERBIES = {frozenset(p) for p in (("359", "367"), ("359", "363"), ("367", "363"), ("364", "368"), ("382", "360"), ("364", "360"), ("83", "86"), ("86", "1068"), ("103", "110"),
                                  ("132", "124"), ("111", "110"), ("111", "114"))}
TOP = 4                    # two teams from the top four of their league meeting is a top-of-the-table clash


def fixture(sport, comp, text, when, score, mine=False, stage="regular", flags=()):       # flag "dateonly": only the day is known or wanted (golf's start, a badminton final), no time shown
    return {"sport": sport, "comp": comp, "text": text, "when": when, "score": score, "mine": mine, "stage": stage, "flags": set(flags)}


# ---- The real sources -----------------------------------------------------------------------------

class Sources:
    """Everything fixtures needs from the outside world, one method per sport. Tests pass their own object with the same methods."""

    def __init__(self, nba_source, nfl_source, mlb_source, cricket_feed, f1_api, tennis_source, other=None):
        self.nba_s, self.nfl_s, self.mlb_s, self.cricket_f, self.f1_a, self.tennis_s = nba_source, nfl_source, mlb_source, cricket_feed, f1_api, tennis_source
        self.other_s = other

    def _other(self):
        if self.other_s is None:
            from kickoff.sources import other_sports
            self.other_s = other_sports.Source()
        return self.other_s

    def golf(self, tour):
        return self._other().golf(tour)

    def ufc(self):
        return self._other().ufc()

    def wikitext(self, title):
        return self._other().wikitext(title)

    def football(self, league, utc_date):
        return espn.get_matches_on(league, utc_date)

    def table(self, league):
        return espn.get_table(league)

    def nba(self, day):
        return self.nba_s.scoreboard(day)

    def nfl(self, week=None, season_type=None):
        return self.nfl_s.scoreboard(week, season_type) if week else self.nfl_s.scoreboard()

    def mlb(self, day):
        return self.mlb_s.scoreboard(day)

    def cricket(self, days=()):
        return self.cricket_f.upcoming(lambda d: cricket_mod.classify(d)["kind"] is not None, under_way=True, dates=days)

    def f1(self, season):
        return self.f1_a.schedule(season)

    def tennis(self, now):
        return self.tennis_s.slam_events(now)

    def chess(self):
        """The running two-player chess matches (the World Championship) with their rounds: [{"name", "players", "url", "rounds": [{"name", "startsAt" (ms), "finished"}]}], from Lichess."""
        other, out = self._other(), []
        for it in other.top().get("active") or []:
            tour = it.get("tour") or {}
            if (tour.get("tier") or 0) < 5 or not chess_live.may_be_match(tour):
                continue
            full = other.tour(tour["id"])
            if chess_live.is_match(full.get("tour") or tour):
                info = (full.get("tour") or tour).get("info") or {}
                out.append({"name": tour.get("name", ""), "players": info.get("players", ""), "url": tour.get("url", ""), "rounds": full.get("rounds", [])})
        return out


# ---- Producers ----------------------------------------------------------------------------------

def _days(now, end, tz):
    d, last = now.astimezone(tz).date(), end.astimezone(tz).date()
    while d <= last:
        yield d
        d += timedelta(days=1)


EPL_THIN = 2           # D, 2026-11-06: on a day with only one (or two) Premier League matches in the window, show them whoever plays; on a busy day only the listed clubs'


def epl_thin_day(src, now, end):
    """True when the window has one or two Premier League matches (still to come or under way): then every one of them is listed, not only the listed clubs' (Everton v Coventry at 4am)."""
    ids = set()
    for d in _days(now, end, timezone.utc):
        try:
            matches = src.football("eng.1", d)
        except Exception:
            continue
        for m in matches:
            when = espn.parse_time(m["kickoff"])
            if not m.get("completed") and (now <= when < end or when < now <= when + espn.MATCH_LENGTH):
                ids.add(m["id"])
    return 0 < len(ids) <= EPL_THIN


def football(src, now, end, weekday, watch=False):
    out, tables = [], {}
    thin = epl_thin_day(src, now, end)
    comps = [(lg, n) for lg, n in espn.LEAGUES.items()] + [(espn.CHAMPIONS_LEAGUE, "Champions League"), (espn.FA_CUP, "FA Cup"), (espn.WSL, "Women's Super League"),
                                                            (espn.WOMENS_CL, "Women's Champions League"), (espn.LEAGUE_CUP, "League Cup")]
    for lg, name in comps:
        for d in _days(now, end, timezone.utc):
            try:
                matches = src.football(lg, d)
            except Exception:
                continue
            for m in matches:
                when = espn.parse_time(m["kickoff"])
                live = not m.get("completed") and when < now <= when + espn.MATCH_LENGTH        # kicked off already, not over: under way now
                if m.get("completed") or not (live or now <= when < end):
                    continue
                ids = [str(m["home"]["id"]), str(m["away"]["id"])]
                mine = any(i in events.MY_FOOTBALL for i in ids)
                listed = any(clubs.is_listed(i) for i in ids)
                stage = events.football_stage(name, m)
                flags = set()
                if lg in (espn.WSL, espn.WOMENS_CL) and not mine:                     # D, 2026-11-22: Arsenal Women's Champions League nights were missing
                    continue
                if lg == espn.LEAGUE_CUP and not (mine or m.get("stage") in espn.LEAGUE_CUP_LATE):   # every League Cup game from the quarter-finals
                    continue
                if lg == espn.CHAMPIONS_LEAGUE:
                    if stage == "top" and not (listed or mine):                    # a league-phase game without a listed club
                        continue
                elif lg == espn.FA_CUP:                                            # D, 2026-11-08: only ties with a Premier League club (an upset is only known after)
                    if "eng.1" not in tables:
                        try:
                            tables["eng.1"] = {r["id"]: r["rank"] for r in src.table("eng.1")}
                        except Exception:
                            tables["eng.1"] = {}
                    if not (mine or listed or any(i in tables["eng.1"] for i in ids)):
                        continue
                elif lg not in (espn.WSL, espn.WOMENS_CL, espn.LEAGUE_CUP) and not (mine or listed) and not (lg == "eng.1" and thin):
                    continue
                if frozenset(ids) in DERBIES:
                    flags.add("derby")
                if lg in espn.LEAGUES:                                              # top-of-the-table clashes: Games to Watch and On Today's Don't Miss (D, 2026-11-07)
                    if lg not in tables:
                        try:
                            tables[lg] = {r["id"]: r["rank"] for r in src.table(lg)}
                        except Exception:
                            tables[lg] = {}
                    if all(tables[lg].get(i, 99) <= TOP for i in ids):
                        flags.add("clash")
                if all(clubs.is_listed(i) for i in ids):                    # two of the big clubs meeting (Atlético v Barcelona, Inter v Milan) is a big match, wherever they stand (D, 2026-11-08)
                    flags.add("clash")
                score = importance.story_score("football", stage, mine, listed, margin_bonus=2 if flags else 0, weekday=weekday)
                if live:
                    flags.add("live")
                f_ = fixture("football", name, f"{name.replace('UEFA ', '')}: {m['home']['name']} v {m['away']['name']}", now if live else when, score, mine, stage, flags)
                f_["ranks"] = sum(tables.get(lg, {}).get(i, 30) for i in ids)       # the two clubs' table places: lower is the bigger meeting (Don't Miss tie-break)
                out.append(f_)
    return out + internationals(src, now, end, weekday)


def internationals(src, now, end, weekday):
    """D, 2026-11-22: every game of a world top-20 side (friendlies, qualifiers, the Nations League), labelled with its competition ('Friendly: Brazil v Japan').
    Two top-20 sides meeting is a big night. Nothing when the saved ranking is missing."""
    from kickoff import international
    try:
        top = international.saved_top20()
    except Exception:
        return []
    out = []
    if not top:
        return out
    for lg, name in international.ALL_COMPS.items():
        for d in _days(now, end, timezone.utc):
            try:
                matches = src.football(lg, d)
            except Exception:
                continue
            for m in matches:
                when = espn.parse_time(m["kickoff"])
                live = not m.get("completed") and when < now <= when + espn.MATCH_LENGTH
                n = international.top20_count(m, top)
                if m.get("completed") or not (live or now <= when < end) or not n:
                    continue
                stage = "top" if n == 2 else "regular"
                f_ = fixture("football", name, f"{name}: {m['home']['name']} v {m['away']['name']}", now if live else when,
                             importance.story_score("football", stage, weekday=weekday), False, stage, {"live"} if live else set())
                f_["ranks"] = 60
                out.append(f_)
    return out


def cup_tag(cup):
    """' · NBA Cup final' / ' · NBA Cup semi-final' / ' · NBA Cup quarter-final' (12 Dec 2026: the final was listed as a plain 'NBA: Spurs v Celtics' three times)."""
    return {"Championship": " · NBA Cup final", "Semifinals": " · NBA Cup semi-final", "Quarterfinals": " · NBA Cup quarter-final"}.get(cup or "", "")


def nba(src, now, end, weekday, mine_teams=(), tracked_teams=(), watch_stars=False):
    out = []
    for d in _days(now, end, ET):
        try:
            sb = src.nba(d)
        except Exception:
            continue
        for e in sb.get("events", []):
            g = nba_mod.parse_game(e)
            live = g["status"] == "live" and g["date"] < now
            if g["status"] not in ("scheduled", "live") or g["phase"] == "preseason" or not (live or now <= g["date"] < end):
                continue
            a, h = g["away"], g["home"]
            mine = a["abbr"] in mine_teams or h["abbr"] in mine_teams
            stage = "playoff" if g["phase"] == "playoffs" else "knockout" if g["phase"] == "playin" or g.get("cup") in ("Quarterfinals", "Semifinals") else "final" if g.get("cup") == "Championship" else "regular"
            flags = {"stars"} if a["abbr"] in tracked_teams and h["abbr"] in tracked_teams else set()
            if live:
                flags.add("live")
            if stage == "regular" and not (mine or watch_stars and flags - {"live"}):         # a plain regular-season game: D's five teams only (the stars' clashes only for Games to Watch)
                continue
            out.append(fixture("nba", "NBA", f"NBA: {a['name']} {'v' if g.get('neutral') else 'at'} {h['name']}" + (f" · {g['series']}" if g.get("series") else "") + cup_tag(g.get("cup")), now if live else g["date"],
                               importance.story_score("nba", stage, mine, margin_bonus=6 if flags - {"live"} else 0, weekday=weekday), mine, stage, flags))
    return out


def nfl(src, now, end, weekday):
    out = []
    try:
        sb = src.nfl()
    except Exception:
        return out
    season_type, week = (sb.get("season") or {}).get("type"), (sb.get("week") or {}).get("number")
    if season_type == 1:
        return out
    boards = [sb]
    if end - now > timedelta(days=2) and week:                  # a week ahead: next week's board too
        try:
            boards.append(src.nfl(week + 1, season_type))
        except Exception:
            pass
    for b in boards:
        for e in b.get("events", []):
            g = nfl_mod.parse_game(e)
            live = g["status"] == "live" and g["date"] < now
            if g["status"] not in ("scheduled", "live") or not (live or now <= g["date"] < end):
                continue
            a, h = g["away"], g["home"]
            mine = a["abbr"] in events.MY_NFL or h["abbr"] in events.MY_NFL
            stage = ("final" if (b.get("week") or {}).get("number") == 5 else "playoff") if season_type == 3 else "regular"
            night = nfl_mod.slot(g)[1] == "night"
            if stage == "regular" and not (mine or night):
                continue
            out.append(fixture("nfl", "NFL", f"NFL: {a['name']} at {h['name']}", now if live else g["date"], importance.story_score("nfl", stage, mine, weekday=weekday), mine, stage,
                               ({"live"} if live else set()) | ({"night"} if night else set())))          # a prime-time game (TNF, SNF, MNF) is In The Week Ahead too (D, 2026-11-09)
    return out


def mlb(src, now, end, weekday):
    from kickoff import mlb as mlb_mod
    out = []
    for d in _days(now, end, ET):
        try:
            sb = src.mlb(d)
        except Exception:
            continue
        for e in sb.get("events", []):
            g = mlb_mod.parse_game(e)
            live = g["status"] == "live" and g["date"] < now
            if g["status"] not in ("scheduled", "live") or g["phase"] != "post" or not (live or now <= g["date"] < end):      # postseason only: every game counts; the regular season is not daily news
                continue
            a, h = g["away"], g["home"]
            mine = events.LAD in (a["id"], h["id"])
            stage = "final" if "world series" in (g.get("headline") or "").lower() else "playoff"
            out.append(fixture("mlb", "MLB", f"MLB: {a['name']} at {h['name']}" + (f" · {g['headline']}" if g.get("headline") else ""), now if live else g["date"],
                               importance.story_score("mlb", stage, mine, weekday=weekday), mine, stage, {"live"} if live else ()))
    return out


PLAY_HOURS = 8        # a day's play of a Test, from the scheduled start (three sessions and the intervals), for telling "under way" from "play has not started today"


def multiday_day(start, now, days=5, play=timedelta(hours=PLAY_HOURS)):
    """(day number, under way now, start of that day) for an event played in daily sessions that begin at the same time each day (a Test: days of play from `start`). Before the day's
    start, or once its play is over, it is the NEXT day that matters (not under way); None once the last scheduled day is over (D, 2026-11-05: 'under way' must not read as live
    when play has not started; the same logic serves any multi-day event with a daily start)."""
    if now < start:
        return 1, False, start
    n = int((now - start) / timedelta(days=1)) + 1
    s_n = start + timedelta(days=n - 1)
    if now < s_n + play:
        return (n, True, s_n) if n <= days else None
    return (n + 1, False, start + timedelta(days=n)) if n + 1 <= days else None


def cricket(src, now, end, weekday):
    out = []
    days = [d.strftime("%Y%m%d") for d in _days(now, end, timezone.utc)]          # ESPN's live feed lists a match only from about a day before: the window's days are asked by date too
    try:                                                                            # (D, 2026-11-09: India's Tuesday ODI was missing from In The Week Ahead)
        drafts = src.cricket(days)
    except TypeError:
        drafts = src.cricket()
    except Exception:
        return out
    for m in drafts:
        c = cricket_mod.classify(m)
        try:
            when = cricket_mod.started(m)
        except Exception:
            continue
        live = bool(m.get("matchStarted")) and not m.get("matchEnded") and when < now          # on now: a Test on day two, three or four, an ODI half way (D, 2026-11-05)
        day, at = None, when
        if live and m.get("matchType") == "test":                                              # a Test is under way only while a day's play is on; between days the next day and its start time are shown
            md = multiday_day(when, now)
            if md is None:
                continue
            day, live, at = md
            if not live and not (now <= at < end):
                continue
        if c["kind"] is None or m.get("matchEnded") or not (live or now <= at < end):
            continue
        name = m.get("name", "")
        stage = "final" if re.search(r"\bfinal\b", name, re.I) and not re.search(r"semi|quarter", name, re.I) else "knockout" if events.KNOCKOUT_WORDS.search(name) else "regular"
        if c["kind"] == "league" and c.get("label") != "IPL" and stage != "final":   # leagues: the IPL only (D), and every league's final (D, 6 Dec: the WBBL final)
            continue
        m = {**m, "class": c}
        mine = events.is_mine_cricket(m)
        teams, first = cricket_mod.heading(m)
        first = f"{first} \u00b7 Day {day}" if day and first else first                  # a Test says which day (D, 2026-11-05)
        label = c.get("label", "")
        score = importance.story_score("cricket", stage, mine, weekday=weekday)
        if day and c["kind"] == "international":                             # a Test already under way: a running story (D, 2026-11-08)
            score = max(score, importance.RUNNING_STORY)
        out.append(fixture("cricket", label or "Cricket", f"Cricket: {teams}" + (f" · {first}" if first else "") + (f" ({label})" if label and label != "International" else ""),
                           now if live else at, score, mine, stage, {"live"} if live else ()))
    return out


def f1(src, now, end, weekday):
    out = []
    try:
        schedule = src.f1(now.year)
    except Exception:
        return out
    names = {"Qualifying": "Qualifying", "Sprint": "Sprint", "race": "Race"}
    for race in schedule:
        for key, label in names.items():
            when = f1_mod.start_of(race, key)
            if when and now <= when < end:
                out.append(fixture("f1", "F1", f"F1: {race['raceName']} · {label}", when, importance.story_score("f1", "final" if key == "race" else "knockout", weekday=weekday),
                                   False, "final" if key == "race" else "knockout"))
    return out


def tennis(src, now, end, weekday):
    out, seen = [], {}
    try:
        slams = src.tennis(now)
    except Exception:
        return out
    late = {"QF": "quarter-finals", "SF": "semi-finals", "F": "final"}
    for e in slams:
        for g in e.get("groupings", []):
            if g["grouping"]["slug"] not in tennis_mod.DRAW:
                continue
            for c in g.get("competitions", []):
                stage = tennis_mod.STAGES.get((c.get("round") or {}).get("displayName"))
                if stage in late and c["status"]["type"].get("state") == "pre":
                    when = tennis_mod.utc(c["date"])
                    if now <= when < end:
                        key = (e["name"], stage)
                        seen[key] = min(seen.get(key, when), when)
    for (name, stage), when in seen.items():
        out.append(fixture("tennis", name, f"Tennis: {name} {late[stage]}", when, importance.story_score("tennis", "final" if stage == "F" else "knockout"), False, "final" if stage == "F" else "knockout"))
    return out


def golf(src, now, end, weekday):
    """A men's major or THE PLAYERS Championship that starts in the window (from the PGA Tour's season calendar): 'Golf: Masters Tournament starts (US Thursday)'."""
    from kickoff import golf as golf_mod
    out = []
    try:
        board = src.golf("pga")
    except Exception:
        return out
    for c in ((board.get("leagues") or [{}])[0].get("calendar") or []):
        if not golf_mod.MEN.search(c.get("label", "")):
            continue
        start = golf_mod._utc(c["startDate"]) if hasattr(golf_mod, "_utc") else datetime.fromisoformat(c["startDate"].replace("Z", "+00:00"))
        if now <= start < end:
            out.append(fixture("golf", "Golf", f"Golf: {c['label']} starts", start, importance.story_score("golf", "final"), False, "final", {"dateonly"}))
    return out


def ufc(src, now, end, weekday):
    """A UFC card (numbered or Fight Night) still to come: one line at the main event's time (the last fight of the card on ESPN's scoreboard): 'UFC 330: A vs. B (main event)'."""
    out = []
    for e in src.ufc().get("events", []):
        try:
            if not re.match(r"^UFC\b", e["name"]) or e["status"]["type"].get("state") != "pre":
                continue
            cs = e.get("competitions") or []
            when = datetime.fromisoformat((cs[-1]["date"] if cs else e["date"]).replace("Z", "+00:00"))
            if now <= when < end:
                out.append(fixture("ufc", "UFC", f"{e['name']} (main event)", when, importance.story_score("ufc", "final"), False, "final"))
        except (KeyError, ValueError, TypeError, IndexError):
            continue
    return out


def badminton(src, now, end, weekday):
    """The finals day of a Super 750+ event, the India Open or the Singapore Open (kickoff/badminton.py's calendar), from Wikipedia's infobox; the day only, no time (D, 2026-11-05)."""
    from kickoff import badminton as bd
    from kickoff import majors
    out, today = [], (now + timedelta(hours=8)).date()
    for name, titles, months in bd.CALENDAR:
        if today.month not in months:
            continue
        for t in [x.format(y=today.year) for x in titles]:
            try:
                text = src.wikitext(t)
            except Exception:
                continue
            if not text:
                continue
            start, last = bd.span(majors.infobox(text).get("dates") or majors.infobox(text).get("date"), today.year)
            if last:
                when = datetime(last.year, last.month, last.day, 12, 0, tzinfo=SGT).astimezone(timezone.utc)
                if now <= when < end and start and last - start <= timedelta(days=9):
                    out.append(fixture("badminton", name, f"Badminton: {name} finals day", when, importance.story_score("badminton", "final"), False, "final", {"dateonly"}))
            break
    return out


def chess(src, now, end, weekday, watch=False):
    """A running world championship match (D, 2026-11-23: Gukesh is his player): the day's game in On Today, in Don't Miss; for the week ahead only the NEXT game, so the line
    changes each time the next game changes. The time is the round's own start, shown in SGT."""
    if not hasattr(src, "chess"):
        return []
    out = []
    for m in src.chess():
        names = [chess_live.short(x) for x in re.split(r"\s+vs\.?\s+", m.get("players") or "")]
        lead = " v ".join(names) + " \u00b7 " if len(names) == 2 else ""
        title = re.sub(r"^FIDE\s+|\s+20\d\d$", "", re.sub(r"\s*\|.*$", "", m.get("name", ""))).replace("Chess Championship", "Championship") or "Chess"
        rounds = sorted((x for x in m.get("rounds", []) if x.get("startsAt") and not x.get("finished")), key=lambda x: x["startsAt"])
        due = [x for x in rounds if now <= datetime.fromtimestamp(x["startsAt"] / 1000, tz=timezone.utc) < end]
        for x in due[:1] if watch else due:
            when = datetime.fromtimestamp(x["startsAt"] / 1000, tz=timezone.utc)
            out.append(fixture("chess", "Chess", f"Chess: {lead}{title}, {x.get('name', 'game')}", when, importance.story_score("chess", "final", True, weekday=weekday), True, "final"))
    return out


def darts_sessions(src, now, end, weekday, watch=False):
    """The PDC World Championship's sessions (D, 2026-11-30), at their start in SGT: 'Darts: World Championship · First Round (4 matches)'; from the quarter-finals
    each match is named and ranks as a knockout (the final as a final). The week ahead keeps only the quarter-finals on."""
    if not hasattr(src, "wikitext"):
        return []
    today = (now + timedelta(hours=8)).date()
    if not darts.in_window(today) and not darts.in_window(today + timedelta(days=6)):
        return []
    year = darts.season_of(today)
    try:
        text = src.wikitext(darts.TITLE.format(y=year))
    except Exception:
        return []
    out = []
    for start, label, ms in darts.sessions(text or "", year, now, end):
        rounds = {m["round"] for m in ms}
        stage = "final" if "F" in rounds else ("knockout" if rounds & {"QF", "SF"} else "regular")
        if watch and stage == "regular":
            continue
        named = [f"{darts.short(m['p1'])} v {darts.short(m['p2'])}" for m in ms if m["p1"] and m["p2"]]
        what = f"{label} \u00b7 " + ", ".join(named) if stage != "regular" and named else f"{label} ({len(ms)} match{'es' if len(ms) != 1 else ''})"
        out.append(fixture("darts", "Darts", f"Darts: World Championship \u00b7 {what}", start, importance.story_score("darts", stage, weekday=weekday), False, stage))
    return out


def is_decider(f):
    """A match that decides a title: the NBA Cup final, the Super Bowl, a football cup final, a Slam or ATP Finals final, the darts final, an international or IPL final
    (queue item 6). stage "final" alone is not enough: every F1 race, UFC main event, golf start, World Series game and world championship chess game has it too. Another
    cricket league's final and a badminton finals day (no time, five matches) stay ordinary Don't Miss lines."""
    if f["stage"] != "final" or "dateonly" in f["flags"]:
        return False
    return f["sport"] in ("nba", "nfl", "football", "tennis", "darts") or f["sport"] == "cricket" and f["comp"] in ("International", "Women's international", "IPL", "Cricket")


def title_decider(f):
    """The fixture with its flag "decider" and its name up front ('NBA Cup final: San Antonio Spurs v Boston Celtics'); any other fixture unchanged."""
    if not is_decider(f):
        return f
    text = f["text"]
    if f["sport"] == "nba" and text.endswith(" \u00b7 NBA Cup final"):
        text = "NBA Cup final" + text.removeprefix("NBA").removesuffix(" \u00b7 NBA Cup final")
    elif f["sport"] == "nfl":
        text = "Super Bowl" + text.removeprefix("NFL").replace(" at ", " v ", 1)          # a neutral ground
    elif f["sport"] == "football":
        text = text.replace(": ", " final: ", 1)
    return {**f, "text": text, "flags": f["flags"] | {"decider"}}


def collect(src, now, end, weekday, mine_nba=(), watch=False, tracked_nba=()):
    """Every fixture that matters between now and end (UTC datetimes). Returns (fixtures sorted by time, [sports that failed])."""
    out, failed = [], []
    for sport, fn in (("football", lambda: football(src, now, end, weekday, watch)), ("nba", lambda: nba(src, now, end, weekday, set(mine_nba), set(tracked_nba), watch)), ("nfl", lambda: nfl(src, now, end, weekday)),
                      ("mlb", lambda: mlb(src, now, end, weekday)), ("cricket", lambda: cricket(src, now, end, weekday)), ("f1", lambda: f1(src, now, end, weekday)),
                      ("tennis", lambda: tennis(src, now, end, weekday)), ("golf", lambda: golf(src, now, end, weekday)),
                      ("ufc", lambda: ufc(src, now, end, weekday)), ("badminton", lambda: badminton(src, now, end, weekday)), ("chess", lambda: chess(src, now, end, weekday, watch)),
                      ("darts", lambda: darts_sessions(src, now, end, weekday, watch))):
        try:
            out += fn()
        except Exception as e:
            failed.append(sport)
            print(f"WARN  on today, {sport}: {type(e).__name__}: {e}", file=sys.stderr)      # 25 Dec 2026: "on today: chess" with no reason anywhere
    out = [title_decider(f) for f in out]
    return sorted(out, key=lambda f: (f["when"], -f["score"])), failed
