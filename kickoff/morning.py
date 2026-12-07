"""The Morning (D, 2026-12-06, v2): the first section of the edition, read in about a minute.

  The opening      three or four sentences on the night, what a friend would text (Claude, checked by notes.check_note: every number and name from the facts)
  Your Teams       D's teams at a glance: form dots (last five), the latest result, where they stand, the next game in Singapore time (ESPN team schedules)
  Running Stories  the ongoing sagas in one line each: the chess World Championship score, each big league's leader and gap (our own data)
  Stat Of The Night  one number from the night, in a gold callout box (Claude picks it from the facts; the number must be in them)

Everything here is built after the sports, from what they found, so nothing is fetched twice except the team schedules and the league tables."""
import json
import html as html_lib
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from kickoff import notes, settings
from kickoff import render as r
from kickoff.http import get_json

SGT = ZoneInfo("Asia/Singapore")
SITE = "https://site.api.espn.com/apis/site/v2/sports"
# (name shown, sport path, ESPN team id, schedule league) in D's order: Arsenal first, then the women, the NBA teams, the NFL teams
TEAMS = [("Arsenal", "soccer", "359", "all"), ("Arsenal Women", "soccer", "19973", "eng.w.1"),     # full names (D's rule; 6 Dec review)
         ("Philadelphia 76ers", "basketball/nba", "20", None), ("San Antonio Spurs", "basketball/nba", "24", None),
         ("Los Angeles Lakers", "basketball/nba", "13", None), ("Cleveland Cavaliers", "basketball/nba", "5", None), ("Boston Celtics", "basketball/nba", "2", None),
         ("Jacksonville Jaguars", "football/nfl", "30", None), ("Buffalo Bills", "football/nfl", "2", None)]      # Steelers out, Bills in (D, 6 Dec)
NBA_STANDINGS = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings"
STANDING_LEAGUE = {"359": "eng.1"}                 # Arsenal's all-competitions list has no table place: the league's own list gives it
LEAGUES = [("Premier League", "eng.1"), ("La Liga", "esp.1"), ("Serie A", "ita.1"), ("Bundesliga", "ger.1"), ("Ligue 1", "fra.1")]
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def _utc(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def when_sgt(dt, day):
    """'today 8:30am', 'tomorrow 2am', 'Mon 12:30am', 'Sat 13 Dec 3am' (more than six days away) in Singapore time."""
    t = dt.astimezone(SGT)
    clock = f"{t.hour % 12 or 12}{f':{t.minute:02d}' if t.minute else ''}{'am' if t.hour < 12 else 'pm'}"
    gap = (t.date() - day).days
    if gap == 0:
        return f"today {clock}"
    if gap == 1:
        return f"tomorrow {clock}"
    return f"{t:%a} {clock}" if gap < 7 else f"{t:%a} {t.day} {t:%b} {clock}"


def _score(c):
    s = c.get("score")
    if isinstance(s, dict):
        s = s.get("displayValue")
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return None


def parse_events(data, team_id):
    """[{"when", "state" (pre/in/post), "home" (bool), "opp", "us", "them", "result" W/D/L/None, "comp"}] oldest first, from an ESPN team schedule."""
    out = []
    for e in data.get("events", []):
        c = e["competitions"][0]
        sides = c.get("competitors") or []
        me = next((x for x in sides if str(x["team"]["id"]) == str(team_id)), None)
        them = next((x for x in sides if x is not me), None)
        if not me or not them:
            continue
        state = (c.get("status") or e.get("status") or {}).get("type", {}).get("state", "pre")
        us, op = _score(me), _score(them)
        res = None
        if state == "post" and us is not None and op is not None:
            res = "D" if us == op else ("W" if us > op else "L")
            if me.get("winner") is True and us == op:
                res = "W"                                   # won on penalties: a win for the form
        out.append({"when": _utc(e["date"]), "state": state, "home": me.get("homeAway") == "home", "opp": them["team"].get("displayName", ""),
                    "us": us, "them": op, "result": res, "comp": (e.get("league") or {}).get("name") or "", "id": e["id"]})
    return sorted({x["id"]: x for x in out}.values(), key=lambda x: x["when"])


def team_line(name, events, record, standing, day, now, since):
    """One team's row: {"name", "dots", "last", "next", "new"}. new: the last result came after `since` (the last edition)."""
    past = [e for e in events if e["state"] == "post" and e["result"]]
    live = [e for e in events if e["state"] == "in"]
    future = [e for e in events if e["state"] == "pre" and e["when"] > now - timedelta(hours=1)]
    dots = "".join(e["result"] for e in past[-5:])
    results = "".join(e["result"] for e in past)
    where = lambda e: ("v " if e["home"] else "at ") + e["opp"]  # noqa: E731
    last = ""
    if past:
        e = past[-1]
        last = f"{e['result']} {e['us']}–{e['them']} {where(e)} ({e['when'].astimezone(SGT):%-d %b})"
    stand = " · ".join(x for x in (record.replace("-", "\u2013"), standing) if x)
    nxt = ""
    if live:
        e = live[-1]
        nxt = f"Playing now {where(e)}" + (f", {e['us']}–{e['them']}" if e["us"] is not None else "")
    elif future:
        nxt = f"Next: {where(future[0])}, {when_sgt(future[0]['when'], day)}"
    sgt = lambda e: e["when"].astimezone(SGT)  # noqa: E731
    weekend = [f"{e['result']} {e['us']}\u2013{e['them']} {where(e)}" for e in past if 0 <= (day - sgt(e).date()).days <= 3 and sgt(e).weekday() in (5, 6, 0)]   # Monday morning's games are Sunday's (7 Dec: the derby and the Jaguars were missing)
    ahead = [f"{where(e)}, {when_sgt(e['when'], day)}" for e in future if 0 <= (sgt(e).date() - day).days <= 3]
    return {"name": name, "dots": dots, "stand": stand, "last": last, "next": nxt,
            "new": bool(past) and past[-1]["when"] >= since, "weekend": weekend, "ahead": ahead, "results": results}


def nba_conference(fetch=get_json):
    """{team id: 'East 3rd'} from ESPN's standings (playoff seed); {} when it fails."""
    out = {}
    try:
        for c in fetch(NBA_STANDINGS).get("children") or []:
            side = "East" if c.get("name", "").startswith("East") else "West"
            for e in c["standings"]["entries"]:
                seed = next((s.get("value") for s in e["stats"] if s.get("name") == "playoffSeed"), None)
                if seed:
                    n = int(seed)
                    out[str(e["team"]["id"])] = f"{side} {n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
    except Exception:
        return {}
    return out


def your_teams(now, day, since, fetch=get_json):
    """The rows for D's teams; a team whose schedule fails is left out (never an error)."""
    rows, conf = [], None
    for name, sport, tid, league in TEAMS:
        try:
            if sport == "soccer":
                base = f"{SITE}/soccer/{league}/teams/{tid}/schedule"
                done, fix = fetch(base), fetch(base, {"fixture": "true"})
                events = parse_events(done, tid) + parse_events(fix, tid)
                head = fetch(f"{SITE}/soccer/{STANDING_LEAGUE[tid]}/teams/{tid}/schedule") if tid in STANDING_LEAGUE else done
                team = head.get("team") or {}
                record, standing = "", team.get("standingSummary", "")
                standing = re.sub(r" in (English )?", " in the ", standing) if standing else ""
            else:
                data = fetch(f"{SITE}/{sport}/teams/{tid}/schedule")
                events = parse_events(data, tid)
                team = data.get("team") or {}
                record, standing = team.get("recordSummary", ""), team.get("standingSummary", "")
                if sport == "basketball/nba":            # the conference place, not the division (D, 6 Dec): 'West 1st'
                    if conf is None:
                        conf = nba_conference(fetch)
                    standing = conf.get(tid, "")
            rows.append(team_line(name, sorted({e["id"]: e for e in events}.values(), key=lambda e: e["when"]), record, standing, day, now, since))
        except Exception:
            continue
    return rows


def dots_html(dots):
    return "".join(f'<i class="fd {d.lower()}" title="{d}"></i>' for d in dots)


def teams_html(rows):
    """Teams that played since the last edition first, then the rest in D's order."""
    if not rows:
        return ""
    rows = sorted(rows, key=lambda x: not x["new"])
    li = lambda x: (f'<li><span class="yt-n">{r.esc(x["name"])}</span><span class="yt-d">{dots_html(x["dots"])}</span>'  # noqa: E731
                    + (f'<span class="yt-s">{r.esc(x["stand"])}</span>' if x.get("stand") else "") + f'<span class="yt-l">{r.esc(x["last"])}</span>' + (f'<span class="yt-x">{r.esc(x["next"])}</span>' if x["next"] else "") + "</li>")
    busy = lambda x: x["new"] or "today" in x["next"] or "Playing now" in x["next"]  # noqa: E731
    now_rows, rest = [x for x in rows if busy(x)], [x for x in rows if not busy(x)]
    if not now_rows:                       # a quiet day: show them all, nothing to tap
        now_rows, rest = rows, []
    more = (f'<details class="ref"><summary>More teams you follow ({len(rest)})</summary><ul class="yourteams">{"".join(li(x) for x in rest)}</ul></details>'
            if rest else "")               # D, 2026-12-06 live page: nine teams filled two phone screens; those that played or play today stay open
    return f'<h3>Teams You Follow</h3><ul class="yourteams">{"".join(li(x) for x in now_rows)}</ul>{more}'


# ---- Running Stories ---------------------------------------------------------------------------

def chess_line(around_html):
    """'Chess: Javokhir Sindarov leads Gukesh 5½–4½ (first to 7½); game 11 tomorrow 8pm.' from the match table in Around The Sporting World (our own page)."""
    m = re.search(r'<tr class="grp"><td colspan="\d+"(?: data-full="([^"|]*)\|([^"]*)")?>([^<]+?) ([\d½]+) – ([\d½]+) ([^<]+?)</td>', around_html or "")
    if not m:
        return ""
    fa, fb, a, sa, sb, b = m.groups()
    a, b = html_lib.unescape(fa or a), html_lib.unescape(fb or b)          # full names when the table carries them (D's rule)
    val = lambda s: float(s.replace("½", ".5")) if s.replace("½", "") else 0.5  # noqa: E731
    if val(sa) == val(sb):
        lead = f"{a} and {b} are level at {sa}–{sb}"
    else:
        (w, ws), (l_, ls) = sorted(((a, sa), (b, sb)), key=lambda x: -val(x[1]))
        lead = f"{w} leads {l_} {ws}–{ls}"
    nxt = re.search(r'<td class="cm-no">(\d+)</td>(?:(?!</tr>).)*?<td class="cm-sc cm-next">([^<]+)</td>', around_html, re.S)
    return f"Chess: {lead} (first to 7½)" + (f"; game {nxt.group(1)} is at {nxt.group(2)}." if nxt else ".")


def league_line(name, rows):
    """'Premier League: Arsenal top on 30, four clear of Manchester City.' A tie on points says level; a gap of more than ten in figures."""
    if not rows or len(rows) < 2:
        return ""
    a, b = rows[0], rows[1]
    gap = a["points"] - b["points"]
    if gap == 0:
        return f"{name}: {a['team']} and {b['team']} level on {a['points']} points at the top."
    hand = abs(a["played"] - b["played"])
    who = b["team"] if a["played"] > b["played"] else a["team"]
    played = "" if not hand else f" ({who} have {'a game' if hand == 1 else WORDS.get(hand, str(hand)) + ' games'} in hand)"
    return f"{name}: {a['team']} top on {a['points']}, {WORDS.get(gap, str(gap))} clear of {b['team']}{played}."


RACE_GAP = 3                    # a title race is a running story only when the top two are this close (D, 6 Dec: not 'who is top' every day)
STREAK = 5                      # a run of wins or defeats worth saying, for the teams D follows


def streak_line(row):
    """'Los Angeles Lakers have won 6 in a row.' from a team row's full results (row['results'], oldest first); '' when under STREAK."""
    res = row.get("results") or ""
    if not res:
        return ""
    last = res[-1]
    n = len(res) - len(res.rstrip(last))
    if n < STREAK or last not in "WL":
        return ""
    return f"{row['name']} have {'won' if last == 'W' else 'lost'} {n} in a row."


def derby_line(c, tables, day):
    """'North London derby: Tottenham Hotspur (10th, 19 points) v Arsenal (1st, 30 points), tomorrow 12:30am.' for a rivalry in the next 36 hours."""
    from kickoff import rivals
    name = rivals.rivalry(c["home"], c["away"])
    if not name:
        return ""
    place = {}
    for rows in (tables or {}).values():
        for x in rows or []:
            place[x["team"]] = f"{x['rank']}{'th' if 10 <= x['rank'] <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(x['rank'] % 10, 'th')}, {x['points']} points"
    side = lambda t: f"{t} ({place[t]})" if t in place else (f"{t} ({c['records'][t]})" if c["records"].get(t) else t)  # noqa: E731
    return f"{name}: {side(c['home'])} v {side(c['away'])}, {when_sgt(c['when'], day)}."


CUP_ROUNDS = ["Quarterfinals", "Semifinals", "Championship"]


def nba_cup_line(day, fetch=get_json):
    """The NBA Cup's knockout in one line while it runs (early to mid December): who is through, and the next round once it is set. '' otherwise."""
    if not (day.month == 12 and day.day <= 20):
        return ""
    games = []
    for k in range(-5, 6):
        d = day + timedelta(days=k)
        try:
            data = fetch(f"{SITE}/basketball/nba/scoreboard", {"dates": d.strftime("%Y%m%d")})
        except Exception:
            continue
        for e in data.get("events", []):
            c = e["competitions"][0]
            note = " ".join(x.get("headline") or "" for x in c.get("notes") or [])
            rnd = next((x for x in CUP_ROUNDS if f"NBA Cup - {x}" in note), None)
            if rnd:
                side = {x["homeAway"]: x for x in c["competitors"]}
                games.append({"round": rnd, "state": c["status"]["type"]["state"], "when": _utc(e["date"]),
                              "home": side["home"]["team"]["displayName"], "away": side["away"]["team"]["displayName"],
                              "winner": next((x["team"]["displayName"] for x in c["competitors"] if x.get("winner")), None)})
    if not games:
        return ""
    latest = max(games, key=lambda g: CUP_ROUNDS.index(g["round"]))["round"]
    now_round = [g for g in games if g["round"] == latest]
    if latest == "Championship" and now_round[0]["winner"]:
        g = now_round[0]
        return f"NBA Cup: {g['winner']} won the final against {g['away'] if g['winner'] == g['home'] else g['home']}."
    todo = [g for g in now_round if g["state"] != "post"]
    if latest != "Quarterfinals" and todo:
        word = "final" if latest == "Championship" else "semi-finals"
        return f"NBA Cup {word}: " + " and ".join(f"{g['away']} v {g['home']}" for g in todo) + f", {when_sgt(todo[0]['when'], day)}."
    through = [g["winner"] for g in now_round if g["winner"]]
    left = [f"{g['away']} v {g['home']} ({when_sgt(g['when'], day)})" for g in todo]
    nxt = "the final" if latest == "Semifinals" else "the semi-finals"
    out = f"NBA Cup: {', '.join(through[:-1]) + ' and ' + through[-1] if len(through) > 1 else through[0]} {'are' if len(through) > 1 else 'is'} through to {nxt}" if through else "NBA Cup"
    return out + (f"; still to play: {'; '.join(left)}." if left else ".")


def finals_today(on_today_html):
    """'Final today: Cricket: Sydney Sixers W v Perth Scorchers W (WBBL final), 4:10pm.' for each final in On Today (D, 6 Dec: the WBBL final came and went unannounced)."""
    return [f"Final today: {x}" for x in today_items(on_today_html) if re.search(r"\bfinal\b", x, re.I) and not re.search(r"semi|quarter", x, re.I)][:2]


def running(around_html, tables, rows=(), derbies=(), cup="", day=None, finals=()):
    """The stories still unfolding (D, 6 Dec: not 'who is top' every day): the chess match, the NBA Cup, a derby in the next 36 hours, a title race
    within RACE_GAP points, a run of STREAK wins or defeats for a team D follows. A quiet day has fewer lines, or none."""
    races = [league_line(n, tables.get(n)) for n, _ in LEAGUES if tables.get(n) and len(tables[n]) > 1 and tables[n][0]["points"] - tables[n][1]["points"] <= RACE_GAP]
    items = [x for x in [chess_line(around_html), cup, *finals, *[derby_line(c, tables, day) for c in derbies], *races, *[streak_line(x) for x in rows]] if x]
    if not items:
        return "", []
    return '<h3>Running Stories</h3><ul class="standouts running">' + "".join(f"<li>{r.esc(i)}</li>" for i in items) + "</ul>", items


# ---- The opening and Stat Of The Night (Claude) --------------------------------------------------

STYLE = ("British English, plain words, a keen fan's breakfast read. Full names the first time. No hype, no clichés, no exclamation marks. "
         "Never say one event caused another unless the facts say so, and never add a count, a date or a 'that night' the facts do not state. "
         "Never name a news outlet or say 'reports'. Use only the facts given; if a fact is not given, leave it out.")
OPEN_SYS = ("You write the opening of a daily sports digest read over breakfast in Singapore: what a friend would text about last night, in three or four "
            "sentences, at most 80 words. Lead with what mattered most, then the teams the reader follows if they played, then one thing still running or coming "
            "today. What mattered most is the story, not the biggest club: a comeback, a late equaliser or winner, a red card, or something off the pitch "
            "(a protest, a delayed kick-off, a sacking) in 'match_stories' outranks a plain win by a big club. Something off the pitch is rare and always "
            "gets a mention, even in a short clause. Say what happened in your own words. Only "
            "results that are final; a game still being played has no result yet. On a Monday, sum up the weekend for the teams the reader follows. "
            "Then, separately in 'wry', one dry line (at most 20 words) about the night, never mocking a player or a team's misfortune; leave it empty "
            "unless something is honestly funny. Never write 'your' before a team: the reader follows these teams but supports none of them "
            "(D, 6 Dec: not 'your Boston Celtics'). When a comeback started from a half-time deficit, say so ('three down at half-time'). " + STYLE)
OPEN_SYS += (" Name every person exactly as the facts name them: their full name when the facts give it, and only the surname when the facts give "
             "only that; never add a first name from memory (7 Dec: 'Gabriel' and 'Mohammed' were refused and the edition went out without an opening). "
             "Never say a team stays, climbs or drops in a table unless the facts give both places.")
OPEN_SCHEMA = {"type": "object", "properties": {"opening": {"type": "string"}, "wry": {"type": "string"}}, "required": ["opening", "wry"], "additionalProperties": False}
STAT_SYS = ("From the facts, pick ONE striking number from last night and write one sentence (at most 30 words) that makes it land, e.g. "
            "'Tristan Stubbs and Lhuan-dre Pretorius made 260 of South Africa's 357.' The number must appear in the facts exactly as given (no sums, "
            "no percentages, no rounding, no comparison such as 'more than'). Never a number or game already in 'already_in_the_opening'. Return the number on its own in 'big' and the sentence in 'line', and its unit in 'unit' in one or two words ('points', 'runs', 'goals', 'seconds'; empty for a score). Never short-course swimming. Pick an achievement to admire (a player's big total, a record, a milestone), never a losing side's low total. Write team and player names exactly as the facts give them, every person by first name and surname (Lamine Yamal, never Yamal). " + STYLE)
STAT_SCHEMA = {"type": "object", "properties": {"big": {"type": "string"}, "unit": {"type": "string"}, "line": {"type": "string"}}, "required": ["big", "unit", "line"], "additionalProperties": False}


# 'the second half', 'first-half stoppage time' and 'half-time' are match words, not sums (7 Dec: the opening was refused for "half")
ARITHMETIC = re.compile(r"\b(?:more|fewer|less|higher|lower) than\b|\btwice\b|\bdouble\b|\bhalf (?:of|as)\b|\bhalved\b|\bcombined\b|\bbetween them\b|\btotal of\b|%|\bper ?cent\b", re.I)


def plain(html):
    import html as _h
    text = re.sub(r"</(?:p|li|h\d|td|tr|div|ul|table)>", " · ", html or "")      # blocks stay apart: '12 Dec' then 'Gukesh' is not a person 'Dec Gukesh' (7 Dec)
    text = re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", " ", text))).strip()
    return re.sub(r"\s*·(?:\s*·)+", " ·", text).strip(" ·")


def _ask(client, system, schema, facts, model, check_text, tries=3, extra=None, clubs=()):
    """A Claude call whose text must pass the fact checker against the facts; up to three tries with the reasons. (object or None, usage, log)."""
    usage, log, prompt = {"input": 0, "output": 0}, [], json.dumps(facts, ensure_ascii=False)
    for _ in range(tries):
        obj, u = notes.call_json(client, system, schema, prompt, model=model)
        usage = {k: usage[k] + (u or {}).get(k, 0) for k in usage}
        if not obj:
            log.append("no reply")
            continue
        bad = notes.check_note(check_text(obj), facts)
        if re.search(r"\b(ESPN|BBC|Guardian|reports?|according to)\b", check_text(obj)):
            bad.append("it names a source")
        if ARITHMETIC.search(check_text(obj)):            # 6 Dec 2026 dry run: "40, one more than Cooper Flagg's 38" (two more); no sums or comparisons
            bad.append(f'"{ARITHMETIC.search(check_text(obj)).group(0)}": no comparisons or sums, only the numbers as given')
        bad += (extra(obj) if extra else [])
        if re.search(r"\b[Yy]our\s+(?:the\s+)?[A-Z]", check_text(obj)):        # D follows teams, supports none (6 Dec: 'your Boston Celtics')
            bad.append("no 'your' before a team: the reader follows these teams, they are not 'theirs'")
        from kickoff import editor as editor_
        bad += editor_.surname_only(check_text(obj), json.dumps(facts, ensure_ascii=False), clubs)   # the facts, never a retry's own refusal text  # clubs from the tables are not people ('Brentford', 6 Dec); a person named in full in the facts is named in full (D's rule; 'Mbaye', 6 Dec)
        if not bad:
            return obj, usage, log
        log.append("; ".join(bad))
        prompt = json.dumps(facts, ensure_ascii=False) + "\n\nYour last answer was rejected by the fact checker: " + "; ".join(bad) + ". Write it again using only the facts."
    return None, usage, log


def facts_for(content, team_rows, running_items):
    """What the opening and the stat may use: the page itself (its first parts), the teams' lines, the running stories."""
    pick = lambda k, n: plain((content.get(k) or {}).get("html", ""))[:n]  # noqa: E731
    return {"big_stuff": pick("big-stuff", 2500), "football": pick("football", 1500), "cricket": pick("cricket", 1500), "nba": pick("nba", 1200),
            "nfl": pick("nfl", 800), "around": pick("other-sports", 1200), "on_today": pick("on-today", 800),
            "followed_teams_last_night": [f"{x['name']}: {x['last']}" for x in team_rows if x["new"]],
            "followed_teams_next": [f"{x['name']}: {x['next']}" for x in team_rows if x["next"] and ("today" in x["next"] or "Playing now" in x["next"])],
            "running": running_items}


WATCH_SYS = ("From today's list (Singapore times), pick ONE event a keen fan should watch and say why in one sentence of at most 25 words, using only the "
             "facts given (the tables and running stories say what is at stake). Copy the event exactly as listed into 'pick'. " + STYLE)
WATCH_SCHEMA = {"type": "object", "properties": {"pick": {"type": "string"}, "why": {"type": "string"}}, "required": ["pick", "why"], "additionalProperties": False}


def today_items(on_today_html):
    """The lines of On Today (not the Week Ahead), as plain text."""
    part = (on_today_html or "").split("In The Week Ahead")[0]
    return list(dict.fromkeys(plain(x) for x in re.findall(r"<li[^>]*>(.*?)</li>", part, re.S)))


def watch_tonight(client, on_today_html, facts):
    """(callout html or '', usage, log). The pick must be one of today's lines; the reason passes the fact checker."""
    items = today_items(on_today_html)
    if client is None or not items:
        return "", {"input": 0, "output": 0}, []
    f = {"today": items, **facts, "length": None}
    got, usage, log = _ask(client, WATCH_SYS, WATCH_SCHEMA, f, settings.CLAUDE_MODEL, lambda o: o["why"])
    if not got or got["pick"].strip() not in items:
        return "", usage, log + (["the pick is not one of today's lines"] if got else [])
    body = f'<p class="watch"><strong>{r.esc(got["pick"].strip())}</strong><br>{r.esc(got["why"].strip())}</p>'
    return callout("Watch Tonight", body), usage, log


def callout(label, body):
    """The gold callout box (D, 2026-12-06: solid gold border, a faint gold tint; at most three a day)."""
    return f'<div class="callout"><span class="co-label">{r.esc(label)}</span>{body}</div>'


def lede_html(text, content):
    """The opening with colour (D, 6 Dec: 'a massively white chunk'): scores in gold, and in bold every name the page already sets in bold (teams and
    players in the match notes and lists)."""
    names = set()
    for sec in (content or {}).values():
        for n in re.findall(r"<strong>([^<:]{3,40})</strong>", (sec or {}).get("html", "")):
            n = html_lib.unescape(n).strip()
            if n[:1].isupper() and not re.search(r"\d", n):
                names.add(n)
    out = r.esc(text)
    for n in sorted(names, key=len, reverse=True):
        out = re.sub(rf"(?<![\w>]){re.escape(r.esc(n))}(?![\w<])", lambda m: f"<strong>{m.group(0)}</strong>", out)
    return LEDE_SCORE.sub(r'<span class="hl">\1</span>', out)


LEDE_SCORE = re.compile(r"(?<![\w:\u2013-])(\d{1,3}\u2013\d{1,3})(?![\w:\u2013-])")      # 3–0 and 129–122


def memo(fetch):
    cache = {}

    def get(url, params=None):
        key = (url, tuple(sorted((params or {}).items())))
        if key not in cache:
            cache[key] = fetch(url, params) if params is not None else fetch(url)
        return cache[key]
    return get


def build(content, now, day, since, client=None, fetch=get_json, tables=None, st=None, stories=None):
    """{"html", "opening", "stats"}. content: the sections built so far ({id: {"title", "html"}}). since: when the last edition was built (UTC).
    tables: {league name: rows}; fetched here when not given. Never raises."""
    stats = {"teams": 0, "running": 0, "opening": False, "stat": False, "usage": {"input": 0, "output": 0}, "log": []}
    fetch = memo(fetch)                          # Running Stories and Our Picks read the same scoreboards: one fetch each per run
    try:
        rows = your_teams(now, day, since, fetch)
    except Exception:
        rows = []
    if tables is None:
        from kickoff.sources import espn
        tables = {}
        for name, lg in LEAGUES:
            try:
                tables[name] = espn.get_table(lg)
            except Exception:
                pass
    try:
        from kickoff import calledit, rivals
        derbies = [c for c in calledit.candidates(now, fetch, hours=36) if rivals.rivalry(c["home"], c["away"])][:2]
    except Exception:
        derbies = []
    try:
        cup = nba_cup_line(day, fetch)
    except Exception:
        cup = ""
    run_html, items = running((content.get("other-sports") or {}).get("html", ""), tables, rows, derbies, cup, day,
                              finals_today((content.get("on-today") or {}).get("html", "")))
    stats.update(teams=len(rows), running=len(items))
    opening, stat, wry = "", "", ""
    if client is not None:
        club_words = {w for rows_ in (tables or {}).values() for x in rows_ or [] for w in re.findall(r"[A-Z][\w'’-]+", x.get("team", ""))}
        club_words |= {w for x in rows for w in re.findall(r"[A-Z][\w'’-]+", x["name"])}
        facts = facts_for(content, rows, items)
        if stories:
            facts["match_stories"] = stories[:15]              # what made each match: a comeback, the report's headline, a red card
        got, u, log = _ask(client, OPEN_SYS, OPEN_SCHEMA, {**facts, "length": None}, settings.OVERVIEW_MODEL, lambda o: o["opening"], tries=4, clubs=club_words)
        stats["usage"] = {k: stats["usage"][k] + u[k] for k in u}
        stats["log"] += [f"opening: {x}" for x in log]
        if got and got["opening"].strip():
            opening = got["opening"].strip()
            wry = (got.get("wry") or "").strip()
            if wry and (notes.check_note(wry, facts) or ARITHMETIC.search(wry) or len(wry.split()) > 20):   # a wry line that fails is dropped alone
                stats["log"].append(f"wry dropped: {wry}")
                wry = ""
            stats["opening"] = True
        said = lambda o: ([f"{o['big']} is already in the opening: pick a different number from a different game"]  # noqa: E731
                          if opening and re.search(rf"(?<![\d.]){re.escape(o['big'].strip())}(?![\d.])", opening) else [])      # D's rule 22: said once
        said0 = said
        said = lambda o: said0(o) + (["never short-course swimming (D does not follow it): pick another number"]  # noqa: E731
                                     if re.search(r"short.course|\(25 ?m\)", o["line"], re.I) else []) + (
            [f"'{o['big']}' is not a statistic: the big number is a performance figure (points, runs, goals, yards, a time), digits only, never a minute or a place"]
            if not re.fullmatch(r"\d[\d.,:]*", o["big"].strip()) or re.search(r"\bminutes?\b", o.get("unit") or "", re.I) else [])
        got, u, log = _ask(client, STAT_SYS, STAT_SCHEMA, {**facts, "already_in_the_opening": opening, "length": None}, settings.CLAUDE_MODEL,
                           lambda o: f"{o['big']} {o['line']}", tries=4, extra=said, clubs=club_words)
        stats["usage"] = {k: stats["usage"][k] + u[k] for k in u}
        stats["log"] += [f"stat: {x}" for x in log]
        if got and got["big"].strip() and got["big"].strip() in got["line"]:
            got["line"] = re.sub(r"\s*</?\w+\s*/?>\s*", " ", got["line"]).strip().strip("{}[]\"'").strip()     # a stray '}' or '</br>' from the reply (6 Dec dry runs)
            got["line"] = re.sub(r"(?<![\d.:-])(\d{1,3})-(\d{1,3})(?![\d.:-])", "\\1\u2013\\2", got["line"])   # '4-1' as the page writes it, '4–1'
            unit = (got.get("unit") or "").strip()
            unit = unit if unit and len(unit.split()) <= 2 and unit.lower() in got["line"].lower() else ""       # a unit the sentence itself uses, else none
            stat = callout("Stat Of The Night", f'<p class="sotn"><span class="big">{r.esc(got["big"].strip())}'
                           + (f'<span class="unit"> {r.esc(unit)}</span>' if unit else "") + f'</span> {r.esc(got["line"].strip())}</p>')
            stats["stat"] = True
        watch, u, log = watch_tonight(client, (content.get("on-today") or {}).get("html", ""), facts)
        stats["usage"] = {k: stats["usage"][k] + u[k] for k in u}
        stats["log"] += [f"watch: {x}" for x in log]
        stats["watch"] = bool(watch)
    else:
        watch = ""
    called, called_state = "", None
    try:
        from kickoff import calledit
        ci = calledit.run(client, now, day, st, fetch)
        called, called_state = ci["html"], ci["state"]
    except Exception:
        stats["log"].append("called it failed")
    wd = day.weekday()
    special = ""
    if wd == 0:                                      # Monday: the weekend's results of D's teams (D, 2026-12-06)
        rows_w = [x for x in rows if x.get("weekend")]
        if rows_w:
            special = '<h3>The Weekend, Teams You Follow</h3><ul class="standouts">' + "".join(f"<li><strong>{r.esc(x['name'])}:</strong> {r.esc('; '.join(x['weekend']))}</li>" for x in rows_w) + "</ul>"
    elif wd == 4:                                    # Friday: the weekend ahead for D's teams
        rows_a = [x for x in rows if x.get("ahead")]
        if rows_a:
            special = '<h3>The Weekend Ahead</h3><ul class="standouts">' + "".join(f"<li><strong>{r.esc(x['name'])}:</strong> {r.esc('; '.join(x['ahead']))}</li>" for x in rows_a) + "</ul>"
    html = ((f'<p class="lede">{lede_html(opening, content)}</p>' if opening else "") + (f'<p class="wry">{r.esc(wry)}</p>' if wry else "")
            + special + teams_html(rows) + run_html + stat)
    played = [f"{x['name']}: {x['last'].split(' · ')[-1]}" for x in rows if x["new"]]
    return {"html": html, "opening": opening, "watch": watch, "called": called, "called_state": called_state, "stats": stats,
            "your_teams": played}
