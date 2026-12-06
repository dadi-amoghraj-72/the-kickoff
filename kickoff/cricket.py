"""Cricket: which matches belong in the digest, how they are ranked, and how a result reads.

Scope (from the spec): the 12 Test-playing nations, men's and women's, all formats; the IPL, BBL and The Hundred; and
the women's competitions WPL, WBBL and the women's Hundred. Everything else is left out."""
import re
from datetime import datetime, timedelta, timezone

from kickoff import render as r

TEST_NATIONS = {"australia", "england", "india", "new zealand", "pakistan", "south africa", "sri lanka", "west indies",
                "bangladesh", "zimbabwe", "afghanistan", "ireland"}
# Checked in this order, so "women's" is tested before the men's version of the same name.
# The WPL is India's only, not the Hong Kong Women's Premier League ESPN also lists (hence the start or a comma before the name).
LEAGUES = [("WPL", r"(?:^|,\s*)women'?s premier league", 50), ("WBBL", r"women'?s big bash", 50), ("Women's Hundred", r"the hundred women|women'?s hundred", 50),
           ("IPL", r"indian premier league", 60), ("BBL", r"big bash league", 60), ("The Hundred", r"the hundred", 60)]
RESULT = re.compile(r"\b(won by|match tied|tied|no result|match drawn|drawn|abandoned)\b", re.I)    # a status line that says the match is over
FORMAT = re.compile(r"\b(T20I|ODI|Test|Tri-Series|World Cup|Asia Cup|Ashes|Champions Trophy)\b", re.I)
EXCLUDE = re.compile(r"\b(sixes|unofficial|under[- ]?19|u19|emerging|legends|masters|academy|warm-?up)\b", re.I)     # warm-ups are exhibitions (section 1: none)
WORLD_CUP = re.compile(r"\bworld cup\b", re.I)
QUALIFIER = re.compile(r"\b(qualifier|qualifying|pathway|challenge|league\s*(2|two|1|one))\b", re.I)
HIGHLIGHT = {"india", "sunrisers hyderabad"}
DURATION = {"t20": timedelta(hours=4), "odi": timedelta(hours=9), "test": timedelta(days=5)}   # estimates of the end: a Test can last five days (before this a finished Test was never reported: its estimated end, ten hours after the start, was long past)


def strip_women(team):
    return re.sub(r"\s+women$", "", team.strip(), flags=re.I)


def wname(text):
    """Women's sides read with a W, never the word (D, 2026-11-04): 'India Women' -> 'India W', 'Sydney Sixers Women' -> 'Sydney Sixers W', also inside a result
    line ('India Women won by 5 wickets'). 'Women's' (a league name) is left alone."""
    return re.sub(r"\s+Women\b(?!['\u2019]s)", " W", text or "")


NATION_CODES = {"afghanistan": "AFG", "australia": "AUS", "bangladesh": "BAN", "england": "ENG", "india": "IND", "ireland": "IRE", "new zealand": "NZ", "pakistan": "PAK", "south africa": "SA",
                "sri lanka": "SL", "west indies": "WI", "zimbabwe": "ZIM", "netherlands": "NED", "scotland": "SCO", "namibia": "NAM", "nepal": "NEP", "united arab emirates": "UAE", "oman": "OMA",
                "united states": "USA", "usa": "USA", "canada": "CAN", "papua new guinea": "PNG", "hong kong": "HK"}
CLUB_CODES = {"sunrisers hyderabad": "SRH", "chennai super kings": "CSK", "kolkata knight riders": "KKR", "delhi capitals": "DC", "gujarat titans": "GT", "lucknow super giants": "LSG",
              "punjab kings": "PBKS", "rajasthan royals": "RR", "royal challengers bengaluru": "RCB", "royal challengers bangalore": "RCB", "mumbai indians": "MI"}


def short_team(name):
    """The short form for Stars Of The Night and Key Overnight Scores (D, 2026-11-06): 'West Indies' -> 'WI', 'Bangladesh' -> 'BAN', 'Brisbane Heat W' -> 'BH-W', 'India Women' -> 'IND-W';
    a league side by the initials of its name (the same codes as the league tables: SS, PS, BH), the IPL's well-known codes; a one-word club keeps its name."""
    text = (name or "").strip()
    women = bool(re.search(r"\s(?:W|Women)$", text))
    base = re.sub(r"\s+(?:W|Women)$", "", text)
    low = base.lower()
    words = [w for w in base.split() if w[:1].isalpha()]
    code = NATION_CODES.get(low) or CLUB_CODES.get(low) or ("".join(w[0] for w in words).upper() if len(words) > 1 else base)
    return code + ("-W" if women else "")


def match_type(m):
    """'t20', 'odi' or 'test': the list's own matchType, else read from the match name. The free list sometimes leaves matchType out of a newly added match
    (the 4 November New Zealand v India ODI came with none and was dropped as out of scope)."""
    if m.get("matchType"):
        return m["matchType"]
    found = re.search(r"\b(T20I|T20|ODI|Test)\b", m.get("name", ""), re.I)
    return {"t20i": "t20", "t20": "t20", "odi": "odi", "test": "test"}.get(found.group(1).lower(), "") if found else ""


def normalise(matches):
    """The list with every match's matchType filled in (see match_type); the matches are copied, the originals untouched."""
    return [m if m.get("matchType") else {**m, "matchType": match_type(m)} for m in matches]


def classify(m):
    """{"kind": "international" | "league" | None, "women", "label", "priority"} for a match from the list."""
    name = m.get("name", "")
    teams = m.get("teams") or []
    women = any(re.search(r"\bwomen", t, re.I) for t in teams) or bool(re.search(r"\bwomen'?s\b", name, re.I))
    if EXCLUDE.search(name) or any(re.search(r"\sA$", t) for t in teams):
        return {"kind": None}
    for label, pattern, priority in LEAGUES:
        if re.search(pattern, name, re.I):
            return {"kind": "league", "women": women or label in ("WPL", "WBBL", "Women's Hundred"), "label": label, "priority": priority}
    world_cup = bool(WORLD_CUP.search(name)) and not QUALIFIER.search(name)  # the tournament proper, whoever plays
    if m.get("matchType") in ("t20", "odi", "test") and FORMAT.search(name) and (world_cup or any(strip_women(t).lower() in TEST_NATIONS for t in teams)):
        is_test = m.get("matchType") == "test"
        if world_cup:                                  # the tournament proper has its own header, its tables and knockouts under it (kickoff/cricket_wc.py)
            label = ("Women's " if women else "") + ("T20 World Cup" if re.search(r"\bt20\b", name, re.I) else "World Cup")
            return {"kind": "international", "women": women, "label": label, "priority": 75 if women else 85, "tournament": True}
        return {"kind": "international", "women": women, "label": "Women's international" if women else "International",
                "priority": (95 if women else 100) if is_test else (70 if women else 80)}
    return {"kind": None}


def team_of(inning, teams=()):
    """The batting team from an innings label. The data is messy ('ireland Inning 1', 'Namibia,Ireland Inning 1'), so the label
    is matched against the match's real team names: the first name before a comma, ignoring case."""
    label = re.sub(r"\s+Inning\s+\d+$", "", inning or "").strip()
    first = label.split(",")[0].strip()
    for t in teams:
        if t.lower() == first.lower():
            return t
    for t in teams:
        if first and (first.lower() in t.lower() or t.lower() in first.lower()):
            return t
    return first


def innings_line(score, teams=()):
    """'India 191/8 (20)' from a score entry like {'r': 191, 'w': 8, 'o': 20, 'inning': 'India Inning 1'}."""
    team = team_of(score.get("inning", ""), teams)
    wickets = "" if score.get("w") == 10 else f"/{score.get('w')}"
    overs = score.get("o")
    return f"{team} {score.get('r')}{wickets}" + (f" ({overs:g})" if isinstance(overs, (int, float)) else "")


def started(m):
    return datetime.strptime(m["dateTimeGMT"], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)


def pick(matches, now, window_start, seen=None, last_status=None):
    """The matches for this edition, most important first, each with its classification.
    - finished matches that ended since the last edition (estimated from the start time and format) and are not seen before;
    - every Test still in progress, every day (the day of the Test is shown on the block)."""
    seen, last_status, out = set(seen or ()), last_status or {}, []
    for m in matches:
        c = classify(m)
        if c["kind"] is None:
            continue
        begin = started(m)
        if m.get("matchEnded"):
            ends = begin + DURATION.get(m.get("matchType"), timedelta(hours=10))     # an estimate: a rain-shortened or DLS match ends earlier than this
            if m["id"] in seen or ends < window_start:
                continue
        elif m.get("matchStarted") and m.get("matchType") == "test" and c["kind"] == "international":
            pass
        else:
            continue
        out.append({**m, "class": c})
    return sorted(out, key=lambda x: (-x["class"]["priority"], x["dateTimeGMT"]), reverse=False)


MAX_EXTRA_SERIES = 6


def ordinal_of(name):
    return (re.search(r"\b(\d+(?:st|nd|rd|th))\b", name or "", re.I) or [None, ""])[1].lower()


def pair_of(m):
    return frozenset(strip_women(t).lower() for t in m.get("teams") or [])


def same_match(a, b):
    """The two entries are the same match: the same two teams and the same number ('1st ODI'), or no number on either (a final)."""
    return pair_of(a) == pair_of(b) and ordinal_of(a.get("name")) == ordinal_of(b.get("name"))


def espn_matches(feed, now=None):
    """The current in-scope matches from ESPN's cricket JSON feed (espn_cricket.Feed): CricketData-shaped, each with ESPN's result line, scores and player of
    the match, ids 'espn-<event>'. ESPN is the main source (D, 2026-11-04): fresher than the free CricketData list, which runs behind (on 4 November it lacked
    the finished New Zealand v India ODI, then listed it without a matchType), has no daily call limit, and works from GitHub's servers like the other sports'
    ESPN feeds. At most MAX_EXTRA_SERIES series are read."""
    now = now or datetime.now(timezone.utc)
    days = sorted({(now - timedelta(days=n)).strftime("%Y%m%d") for n in (0, 1)})       # the edition's window: a match that ended yesterday afternoon is still found
    return feed.matches(lambda draft: classify(draft)["kind"] is not None, MAX_EXTRA_SERIES, dates=days,
                        rank=lambda draft: (scorecard_tier(draft), -(classify(draft).get("priority") or 0)))     # India's and the Tests' series first, if the cap bites


def title(m):
    """'New Zealand v India' and the rest of the name ('5th T20I, India tour of New Zealand 2026')."""
    parts = [p.strip() for p in m["name"].split(",")]
    teams = wname(parts[0].replace(" vs ", " v "))
    return teams, ", ".join(parts[1:])


def heading(m):
    """'New Zealand v India · 1st ODI': the teams and the match number and format; the tour or league name is left out (a league has its own heading, a series its
    own table), which keeps the line short."""
    teams, rest = title(m)
    first = rest.split(",")[0].strip() if rest else ""
    return teams, first


def short_result(status):
    """A result line that reads at a glance: 'India won by 5 wkts - 2nd inns reduced to 32 overs - DLS Target 143' becomes 'India won by 5 wickets (DLS)'; the bracket
    of balls remaining goes. A live Test's 'Day 3: Stumps - Australia lead by 42 runs' becomes 'Day 3: Stumps, Australia lead by 42 runs'."""
    import html as htmllib
    text = wname(htmllib.unescape((status or "").strip()))          # ESPN's feed can carry 'won toss &amp; fielded': unescaped once here, escaped once when shown
    if not text:
        return ""
    dls = bool(re.search(r"\bDLS\b", text))
    main = re.split(r"\s+-\s+", text)
    out = main[0].strip() if not re.match(r"^Day\s*\d", text) else ", ".join(x.strip() for x in main[:2])
    out = re.sub(r"\s*\(\d+b rem\)", "", out)
    out = re.sub(r"\bwkts\b", "wickets", out)
    out = re.sub(r"\bwkt\b", "wicket", out)
    out = re.sub(r"\s*\(DLS\)", "", out)
    return out + (" (DLS)" if dls else "")


def team_scores(m):
    """{team: 'score text'} from the match's innings, in batting order (the team that batted first first): '143/5 (22.4)', an all-out side '185 (40.2)', a Test
    '329 & 387' (an innings still going shows its wickets, '187/4'), each with the overs of its last innings when the source has them."""
    teams, per = m.get("teams") or [], {}
    for sc in m.get("score") or []:
        team = team_of(sc.get("inning", ""), teams)
        w = "" if sc.get("w") in (None, 10) else f"/{sc.get('w')}"
        per.setdefault(team, []).append((f"{sc.get('r')}{w}", sc.get("o")))
    test = m.get("matchType") == "test"
    overs = lambda v: f" ({v[-1][1]:g})" if isinstance(v[-1][1], (int, float)) else ""  # noqa: E731  (the last innings' overs only)
    return {t: " & ".join(x[0] for x in v) + overs(v) for t, v in per.items()}


def scores_html(m):
    """The scores, one line per team in batting order (D, 2026-11-04): 'New Zealand <b>185 (40.2)</b>' above 'India <b class="w">143/5 (22.4)</b>', the team names
    plain, each score in bold: the winner's in gold, the other in white. A match with no winner (live, drawn, tied) has every score in bold white."""
    per = team_scores(m)
    winner = next((t for t in per if (m.get("status") or "").startswith(t + " won")), None)
    return "".join(f'<span class="sl">{r.esc(wname(t))} <b class="{"w" if t == winner else "n"}">{r.esc(per[t])}</b></span>' for t in per)


def scores_line(m):
    """'New Zealand 185 (40.2) · India 143/5 (22.4)' in batting order, as plain text."""
    per = team_scores(m)
    return " · ".join(f"{wname(t)} {per[t]}" for t in per)


def day_of(m, entry=None, now=None):
    """The day of a Test in progress: from the match's status line ('Day 2: Stumps - ...'), else from ESPN's, else (when `now` is given) counted from the start date, at most 5."""
    for text in (m.get("status"), (entry or {}).get("status")):
        found = re.search(r"\bDay\s*(\d)\b", text or "", re.I)
        if found:
            return int(found.group(1))
    if now is not None and m.get("matchType") == "test" and m.get("dateTimeGMT"):
        try:
            return max(1, min(5, int((now - started(m)) / timedelta(days=1)) + 1))                # the latest day whose start has passed (a Test starts at the same time every day)
        except (ValueError, TypeError):
            return None
    return None


def test_state(m, day=None):
    """Where a Test in progress stands (D, 2026-11-08: 'Day 3' alone did not say whether day 3 was over): ESPN's own state and day, 'Stumps, Day 3', 'Lunch, Day 4',
    'Live, Day 2'; without them the day worked out from the start, 'Day 3'."""
    phase = m.get("phase") or ""
    found = re.search(r"Day \d+", m.get("session") or "")              # ESPN can say 'Day 4  Session 1': the day is what matters
    session = found.group(0) if found else (f"Day {day}" if day else "")
    return f"{phase}, {session}" if phase and session else session or phase


def kohli_note(entry):
    """Virat Kohli's score under his match, small and muted, whatever he scored (D, 2026-11-08): D wants to know it, but it is not a standout unless it is one."""
    inns = [b for inn in (entry or {}).get("innings") or [] for b in inn.get("batting") or [] if KOHLI.search(b.get("name", ""))]
    if not inns:
        return ""
    return '<span class="potm muted">' + "; ".join(f"Virat Kohli: {b.get('r') or 0}{'*' if (b.get('out') or '').strip().lower() in NOT_OUT else ''} ({b.get('b') or 0})" for b in inns) + "</span>"


RUNS_PER_WICKET = 20       # how the player of the match's main performance is judged: a wicket is worth about 20 runs


def potm_figures(entry, name):
    """The player of the match's own figures from the scorecard, in gold (D, 2026-11-11: Emma de Broughe won it with 41, under the Standouts bar, and the
    edition never said why). Each innings joined with '&', the performance that won it first (D, 2026-11-22: Muzarabani won it with the ball, so
    '3/38 (17 ov) & 3/55 (20 ov) · 59 (93) & 9 (13)'): bowling first when his wickets x 20 beat his runs. '' when the name is not on the card."""
    gold = lambda t: f'<span class="n">{t}</span>'  # noqa: E731
    bat, bowl, runs, wickets = [], [], 0, 0
    for inn in (entry or {}).get("innings") or []:
        for b in inn.get("batting") or []:
            if b.get("name") == name and b.get("b"):
                bat.append(gold(f"{b.get('r') or 0}{'*' if (b.get('out') or '').strip().lower() in NOT_OUT else ''} ({b['b']})"))
                runs += b.get("r") or 0
        for b in inn.get("bowling") or []:
            if b.get("name") == name and b.get("w"):
                overs = f"{b['o']:g}" if isinstance(b.get("o"), (int, float)) else str(b.get("o") or "")
                bowl.append(gold(f"{b['w']}/{b.get('r') or 0}") + f" ({overs} ov)")
                wickets += b.get("w") or 0
    parts = [" & ".join(x) for x in ((bowl, bat) if wickets * RUNS_PER_WICKET > runs else (bat, bowl)) if x]
    return " \u00b7 ".join(parts)


FINAL = re.compile(r"\bfinal\b", re.I)


def final_cards(picked, cards):
    """A finished final as a gold card at the top of the cricket section (D, 6 Dec: 'the final here for WBBL is so small'): the competition, the two
    teams, the result and the player of the match, all from the match and its scorecard."""
    out = ""
    for m in picked:
        name = m.get("name", "")
        if not (m.get("matchEnded") and FINAL.search(name) and not re.search(r"semi|quarter|eliminator|qualifier", name, re.I)):
            continue
        label = (m.get("class") or classify(m) or {}).get("label") or "Cricket"
        teams = " v ".join(m.get("teams") or []) or name
        result = short_result(m.get("status")) or m.get("status") or ""
        out += (f'<div class="callout"><span class="co-label">{r.esc(label)} final</span><p class="watch"><strong>{r.esc(teams)}</strong>'
                + (f"<br>{r.esc(result)}" if result else "") + f"</p>{potm_html(cards.get(m['id']), True)}</div>")
    return out


def potm_html(entry, ended=False):
    people = (entry or {}).get("potm") or []
    if not people:
        return '<span class="potm muted">Player of the match: not available at time of print</span>' if entry and ended else ""
    def one(p):
        figs = potm_figures(entry, p["name"])
        return f"<strong>{r.esc(p['name'])}</strong>" + (f" ({r.esc(wname(p['team']))})" if p.get("team") else "") + (f" · {figs}" if figs else "")
    return '<span class="potm">Player of the match: ' + ", ".join(one(p) for p in people) + "</span>"


SERIES_FORMATS = ("test", "odi")   # D: series tables for Test and ODI series (add "t20" to widen it to T20I series)
FORMAT_LABEL = {"test": "Test", "odi": "ODI", "t20": "T20I"}


def series_day(date):
    """'Nov 4 2026' -> '4 Nov'; 'Oct 27-31 2026' (a Test) -> '27–31 Oct'."""
    m = re.match(r"([A-Z][a-z]{2}) (\d{1,2})(?:-(\d{1,2}))? \d{4}$", date or "")
    if not m:
        return date or ""
    return f"{m.group(2)}–{m.group(3)} {m.group(1)}" if m.group(3) else f"{m.group(2)} {m.group(1)}"


def patch_series(rows, current):
    """The series rows with the match being reported put right from our own checked data: ESPN's series page can be a stale copy (on 4 November it showed the 1st ODI
    as '185 v 103/1*, India require 40 runs' after the match had finished). The row for this match (same number and format) gets our result line and scores."""
    if not current:
        return rows
    label = FORMAT_LABEL.get(current.get("matchType"), "")
    ordinal = (re.search(r"\b(\d+(?:st|nd|rd|th))\b", current.get("name", ""), re.I) or [None, ""])[1].lower()
    per = team_scores(current)
    out = []
    for g in rows or []:
        if g["format"] == label and g["n"].lower() == ordinal and current.get("matchEnded"):
            teams = [dict(t, score=per.get(t["name"], t["score"]).split(" (")[0]) for t in g["teams"]]
            g = dict(g, teams=teams, result=short_result(current.get("status")) or g["result"], starts=None)
        out.append(g)
    return out


def folded_scorecard(m, html):
    """A finished match's full scorecard behind one tap, both teams' batting and bowling inside (D, 2026-12-06); a Test in progress stays open (it is the
    live story). The scores and the player of the match stay above it."""
    if not html or not m.get("matchEnded"):
        return html
    return f'<details class="ref"><summary>Full scorecard</summary>{html}</details>'


# Where a series match is played, for its start time in Singapore time (D, 2026-12-06: "Starts at 13:30 local time" -> "7:30pm SGT"). Time zones by city, so
# summer time is right on the match's own date; a city not listed keeps ESPN's local time and says where.
_TZ = {"Africa/Johannesburg": "Cape_Town Johannesburg Centurion Durban Gqeberha Paarl East_London KuGompo_City Bloemfontein Potchefstroom Kimberley",
       "Asia/Kolkata": "Mumbai Delhi Kolkata Chennai Bengaluru Hyderabad Ahmedabad Pune Lucknow Dharamsala Rajkot Indore Nagpur Ranchi Visakhapatnam "
                       "Guwahati Mohali Mullanpur Jaipur Thiruvananthapuram Raipur Cuttack",
       "Asia/Colombo": "Colombo Kandy Galle Dambulla Pallekele Hambantota", "Asia/Dhaka": "Mirpur Dhaka Chattogram Sylhet",
       "Asia/Karachi": "Karachi Lahore Rawalpindi Multan Faisalabad", "Asia/Dubai": "Dubai Abu_Dhabi Sharjah",
       "Australia/Sydney": "Sydney Canberra", "Australia/Melbourne": "Melbourne Geelong", "Australia/Brisbane": "Brisbane Gold_Coast Cairns",
       "Australia/Adelaide": "Adelaide", "Australia/Perth": "Perth", "Australia/Hobart": "Hobart", "Australia/Darwin": "Darwin",
       "Pacific/Auckland": "Auckland Wellington Christchurch Hamilton Napier Mount_Maunganui Tauranga Dunedin Nelson Queenstown",
       "Europe/London": "London Birmingham Manchester Leeds Nottingham Southampton Bristol Cardiff Chester-le-Street Taunton Hove Chelmsford",
       "America/Port_of_Spain": "Port_of_Spain Tarouba", "America/Barbados": "Bridgetown", "America/Jamaica": "Kingston",
       "America/Antigua": "North_Sound St_John's", "America/Guyana": "Providence Georgetown", "America/St_Lucia": "Gros_Islet",
       "Africa/Harare": "Harare Bulawayo", "Asia/Kabul": "Kabul"}
CITY_TZ = {city.replace("_", " "): tz for tz, cities in _TZ.items() for city in cities.split()}


def series_start(starts, venue, day=""):
    """'Starts at 13:30 local time' at Cape Town on 'Dec 7 2026' -> '7:30pm SGT'; '' when there is no time; a city we do not know keeps the local time and the place."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    m = re.search(r"(\d{1,2}):(\d{2})", starts or "")
    if not m:
        return starts or ""
    d = re.match(r"([A-Z][a-z]{2}) (\d{1,2})(?:-\d{1,2})? (\d{4})$", day or "")
    if venue not in CITY_TZ or not d:
        return f"{m.group(1)}:{m.group(2)} local time{f' ({venue})' if venue else ''}"
    local = datetime.strptime(f"{d.group(1)} {d.group(2)} {d.group(3)} {m.group(1)}:{m.group(2)}", "%b %d %Y %H:%M").replace(tzinfo=ZoneInfo(CITY_TZ[venue]))
    t = local.astimezone(ZoneInfo("Asia/Singapore"))
    return f"{t.hour % 12 or 12}{f':{t.minute:02d}' if t.minute else ''}{'am' if t.hour < 12 else 'pm'} SGT"


def series_result(text):
    """ESPN's series-page result in words: 'South Africa won by 6 wkts (79b rem)' -> 'South Africa won by 6 wickets, with 79 balls to spare'."""
    text = re.sub(r"\s*\((\d+)b rem\)", r", with \1 balls to spare", text or "")
    return re.sub(r"\bwkts?\b", lambda m: "wickets" if m.group(0) == "wkts" else "wicket", text)


def series_html(rows, fmt, current=None):
    """A bilateral series as a series-style table (render.series_table) for one format: the two teams (the first listed match's order) with their wins either side
    of the word 'series', and a row for every match of the series made in advance: its number and date, both scores and the result under it once played (the
    winner in bold), 'Starts at ...' for a match still to come. rows: espn_cricket.parse_series; current: the match just reported, whose row is put right from
    our own data (patch_series)."""
    label = FORMAT_LABEL.get(fmt, fmt)
    games = [g for g in patch_series(rows, current) or [] if g["format"] == label]
    if not games:
        return ""
    firsts = [g["teams"][0]["name"] for g in games]
    left = max(dict.fromkeys(firsts), key=firsts.count)                 # the side most matches list first (the home side), so the box reads like the scorecard
    right = next(t["name"] for t in games[0]["teams"] if t["name"] != left)
    wins = {left: 0, right: 0}
    body = []
    for g in games:
        day = series_day(g["date"])
        if g["result"]:
            sc = {t["name"]: t["score"] for t in g["teams"]}
            won = next((n for n in (left, right) if g["result"].startswith(n + " won")), None)
            if won:
                wins[won] += 1
            body.append({"mid": f"{g['n']} {label} · {day}", "a": sc.get(left, ""), "b": sc.get(right, ""), "win": "a" if won == left else "b" if won == right else None, "notes": [r.esc(wname(series_result(g["result"])))]})
        else:
            when = series_start(g["starts"], g.get("venue"), g["date"])
            body.append({"mid": f"{g['n']} {label} · {day}" + (f" · {when}" if when else "") + (f" · {g['venue']}" if g.get("venue") in CITY_TZ else ""), "pre": True})
    return r.series_table(f"{wname(left)} v {wname(right)} · {label} series", wname(left), wname(right), wins[left], wins[right], "series", body, "sm tst" if fmt == "test" else "sm")


def place_tags(names, teams, pos):
    """A league side's table place going into the match, small and grey after its name: 'Sunrisers Hyderabad (3) v Mumbai Indians (7)' (D, 2026-11-30, like
    the NBA's). pos: {team display name: place} from the last edition's table; a side not in it gets nothing."""
    for t in teams or []:
        if pos and t in pos:
            names = names.replace(r.esc(wname(t)), f'{r.esc(wname(t))}<span class="cpos">({pos[t]})</span>', 1)
    return names


def subs_html(entry):
    """A concussion or other substitute, under the scores (D, 2026-11-30: Prasidh Krishna for Akash Deep was missing)."""
    return "".join(f'<span class="potm">{r.esc(t)}</span>' for t in (entry or {}).get("subs") or [])


def result_html(m, entry=None, series="", from_innings=0, now=None, pos=None):
    """One match: the teams and its number ('New Zealand v India · 1st ODI'), the result as the big line, the scores under it, the player of the match, then the
    scorecard and the series table. A Test in progress carries its day and 'Day 3: Stumps, Australia lead by 42 runs' as the result line; from_innings: the
    innings of a Test already shown in full before (they come as one line each)."""
    teams, first = heading(m)
    names = place_tags(r.esc(teams), m.get("teams"), pos)
    for t in m.get("teams") or []:
        if strip_women(t).lower() in HIGHLIGHT:
            names = names.replace(r.esc(wname(t)), f"<strong>{r.esc(wname(t))}</strong>", 1)
    live = "" if m.get("matchEnded") or m.get("matchType") == "test" else '<span class="tag">In progress</span> '   # a Test in progress has its day flag instead'
    flag, day = "", None
    if m.get("matchType") == "test" and not m.get("matchEnded"):
        day = day_of(m, entry, now)
        flag = '<span class="dayflag">Test · in progress</span>'                                  # the day sits in the heading line: '2nd Test · Day 3' (D, 2026-11-05)
    full = bool(entry) and scorecard_tier(m) < 3
    ended_ = bool(m.get("matchEnded"))
    where, result = (test_state(m, day), short_result(m.get("status"))) if flag else ("", short_result(m.get("status")))
    said = re.match(r"^(Day \d+):\s*(?:(Stumps|Lunch|Tea|Drinks|Innings break)\s*,?\s*)?(.*)$", result) if flag else None
    if said:                                               # the older source writes 'Day 3: Stumps, England lead by 40 runs': one state, said once
        phase = said.group(2) or m.get("phase") or ""
        where, result = (f"{phase}, {said.group(1)}" if phase else said.group(1)), said.group(3)
    if flag and result in ("Stumps", "Lunch", "Tea", "Drinks", "Innings break") and "," not in where:     # a bare 'Stumps' with the day worked out: 'Stumps, Day 3'
        where, result = (f"{result}, {where}" if where else result), ""
    line = (f'<strong class="state">{r.esc(where)}</strong>' + (f" \u00b7 {r.esc(result)}" if result else "")) if where else r.esc(result)
    return (f'<li>{flag}<span class="cm">{names}{" · " + r.esc(first) if first else ""}</span>'
            f'<span class="cr">{live}{line}</span><span class="cs">{scores_html(m)}</span>{potm_html(entry, ended_)}{subs_html(entry)}{kohli_note(entry)}'
            f'{folded_scorecard(m, full_scorecard_html(entry["innings"], from_innings)) if full else ""}{match_summary_html(entry["innings"], result_row(m.get("status"), m.get("teams"))) if full and m.get("matchType") == "test" and m.get("matchEnded") else ""}'
            f'{standouts_html(entry["standouts"], inline=True) if full else ""}{series}</li>')


def table_html(label, rows):
    """A league's points table, shown after its results. '' when the rows do not add up (played = won + lost + tied + no result,
    positions 1..n in order): better no table than a wrong one. A Ties column appears only when some team has a tie."""
    if not rows or [x["pos"] for x in rows] != list(range(1, len(rows) + 1)) or any(x["p"] != x["w"] + x["l"] + x["t"] + x["nr"] for x in rows):
        return ""
    ties = any(x["t"] for x in rows)
    columns = [("#", True), ("Team", False), ("P", True), ("W", True), ("L", True)] + ([("T", True)] if ties else []) + [("NR", True), ("Pts", True), ("NRR", True)]
    body = [[x["pos"], x["team"], x["p"], x["w"], x["l"]] + ([x["t"]] if ties else []) + [x["nr"], x["pts"], f"{x['nrr']:+.3f}" if x["nrr"] is not None else ""] for x in rows]
    gold = ["hl" if label == "IPL" and x["team"] in ("SRH", "Sunrisers Hyderabad") else "" for x in rows]       # D: Sunrisers Hyderabad's row in gold
    return f'<div class="pts">{r.title_row(r.table(f"{label} table", columns, body, row_classes=gold))}</div>'


def results_html(picked, cards=None, tables=None, series=None, from_innings=None, now=None, positions=None):
    """Matches grouped under International, Women's international, and each league, in priority order. '' if none.
    tables: {league label: points table html}, shown straight after that league's results."""
    from kickoff.events import is_mine_cricket            # here, not at the top: events reads this module too
    mine = lambda m: is_mine_cricket(m)  # noqa: E731
    groups, order = {}, []
    for m in sorted(picked, key=lambda m: not mine(m)):     # D, 2026-11-08: an India match (or Sunrisers, Royal Challengers) always opens the section; the rest keep their order
        label = m["class"]["label"]
        if label not in groups:
            groups[label] = []
            order.append(label)
        groups[label].append(m)
    out = ""
    for label in order:
        out += f"<h3>{r.esc(label)}</h3><ul class=\"cricket\">{''.join(result_html(m, (cards or {}).get(m['id']), (series or {}).get(m['id'], ''), (from_innings or {}).get(m['id'], 0), now, (positions or {}).get(label)) for m in groups[label])}</ul>{(tables or {}).get(label, '')}"
    return out


# ---- Which matches get a full scorecard ---------------------------------------------------------

FULL_SCORECARD_TEAMS = {"india", "australia", "england", "pakistan", "new zealand", "south africa"}


def scorecard_tier(m):
    """1: a men's international involving India, Australia, England, Pakistan, New Zealand or South Africa, any men's Test, or any
    men's World Cup match (full scorecard). 2: any men's IPL match (full scorecard). 3: everything else (the result line only)."""
    c = m.get("class") or classify(m)
    teams = m.get("teams") or []
    if c.get("kind") == "international" and not c.get("women") and (
            any(strip_women(t).lower() in FULL_SCORECARD_TEAMS for t in teams) or m.get("matchType") == "test" or WORLD_CUP.search(m.get("name", ""))):
        return 1
    if c.get("label") == "IPL" and not c.get("women"):
        return 2
    return 3


def overs_decimal(overs):
    """17.4 overs (17 and 4 balls) is 17.667 for run-rate sums."""
    whole = int(overs)
    return whole + round((overs - whole) * 10) / 6


def short_dismissal(text, names):
    """'c Michael Bracewell b Adam Milne' -> 'c Bracewell b Milne': the bowler's and catcher's full names become surnames."""
    from kickoff.leaders import surname
    for name in sorted({n for n in names if n}, key=len, reverse=True):
        text = text.replace(name, surname(name))
    return text


NOT_OUT = {"", "not out", "batting", "did not bat", "yet to bat", "retired hurt", "retired not out", "absent hurt"}


def card_consistent(card, match):
    """False when a scorecard contradicts its own match's totals, so a wrong card is never shown. Cards can be stale: the free CricketData scorecard can be a
    snapshot from mid-innings (on 4 November it showed India's 143/5 with Gill and Kohli still 'batting' and 48 extras), and ESPN's page can be served from an old
    cache (the Mac once read India at 54/1 after the match had finished 143/5). Every innings is compared with the match's own score line: the card's total (a page
    total when ESPN gives one) must equal it in runs and wickets, the batters' runs must not exceed it, and the batters out must match the wickets (give or take one
    for a retired batter). With no score line to compare, only the batters are checked."""
    scores = match.get("score") or []
    for i, inn in enumerate(card.get("scorecard") or []):
        sc = scores[i] if i < len(scores) else None
        page_total = (inn.get("espn") or {}).get("total")
        if page_total and sc and sc.get("r") is not None and (page_total["r"] != sc["r"] or (sc.get("w") is not None and page_total["w"] != sc["w"])):
            return False
        if page_total and not sc:
            continue
        if not sc or sc.get("r") is None:
            continue
        batters = inn.get("batting") or []
        outs = sum(1 for b in batters if (b.get("dismissal-text") or "").strip().lower() not in NOT_OUT)
        if sum(b.get("r") or 0 for b in batters) > sc["r"] or (sc.get("w") is not None and abs(outs - sc["w"]) > 1):
            return False
    return True


def slim_card(card, match):
    """The parts of a scorecard we show and keep, per innings. Totals come from the match's own score list. Extras are
    worked out: total minus the batters' runs, with wides and no-balls counted from the bowlers and the rest as byes
    and leg-byes together (the data does not split those two)."""
    teams = match.get("teams") or []
    score = match.get("score") or []
    out = []
    for i, inn in enumerate(card.get("scorecard") or []):
        team = team_of(inn.get("inning", ""), teams)
        sc = score[i] if i < len(score) else {}
        bowler_names = [b["bowler"]["name"] for b in inn.get("bowling") or []]
        bat = [{"name": b["batsman"]["name"], "mark": b.get("mark") or "",
                "out": short_dismissal(b.get("dismissal-text") or "", bowler_names + [(b.get("bowler") or {}).get("name"), (b.get("catcher") or {}).get("name")]),
                "r": b.get("r") or 0, "b": b.get("b") or 0,
                "fours": b.get("4s") or 0, "sixes": b.get("6s") or 0, "sr": b.get("sr")} for b in inn.get("batting") or []]
        bowl = [{"name": b["bowler"]["name"], "o": b.get("o"), "m": b.get("m") or 0, "r": b.get("r") or 0, "w": b.get("w") or 0,
                 "eco": b.get("eco"), "wd": b.get("wd") or 0, "nb": b.get("nb") or 0} for b in inn.get("bowling") or []]
        espn = inn.get("espn") or {}
        total = espn.get("total")
        if total:  # the page's own total beats the match's score list
            sc = {"r": total["r"], "w": total["w"], "o": total["o"]}
        runs = sc.get("r")
        extras = espn.get("extras")  # the real split, when the source has it; otherwise worked out below
        if extras is None and runs is not None:
            total_extras = runs - sum(b["r"] for b in bat)
            wides, noballs = sum(b["wd"] for b in bowl), sum(b["nb"] for b in bowl)
            if total_extras >= wides + noballs >= 0:
                extras = {"total": total_extras, "w": wides, "nb": noballs, "b_lb": total_extras - wides - noballs}
        number = re.search(r"\b(\d)(?:st|nd|rd|th)\s+innings\b", inn.get("inning", ""), re.I) or re.search(r"\binning\s*(\d)\b", inn.get("inning", ""), re.I)
        label = {"1": "1st", "2": "2nd", "3": "3rd", "4": "4th"}.get(number.group(1), "") + " innings" if number and match.get("matchType") == "test" else ""
        out.append({"team": team, "label": label.strip(), "bowling_team": next((t for t in teams if t != team), ""), "runs": runs, "wickets": 10 if (total or {}).get("all_out") else sc.get("w"), "declared": bool((total or {}).get("declared")),
                    "overs": sc.get("o"), "extras": extras, "batting": bat, "bowling": bowl,
                    "dnb": espn.get("dnb") or [], "fow": espn.get("fow") or ""})
    return out


def _num(value, places=2):
    return f"{float(value):.{places}f}" if isinstance(value, (int, float)) else ""


def result_row(status, teams):
    """The summary's last row (D, 2026-11-10): 'Drawn', 'IND won by 45 runs', 'IND won by an innings and 12 runs' (ESPN's own wording, the winner as its code)."""
    text = short_result(status)
    if re.match(r"^match drawn$|^drawn$", text, re.I):
        return "Drawn"
    for t in sorted(teams or [], key=len, reverse=True):
        text = re.sub(rf"^{re.escape(wname(t))}\b", short_team(wname(t)), text)
    return text


def match_summary_html(innings, result=""):
    """The Test's match summary, as a broadcaster prints it when the match ends: one pair of rows per innings, the batting team and 'Nst innings' on the left and its
    total in gold on the right ('386/9d' for a declaration), then that innings' top batter (his runs, a * when not out) and the best bowler of the side in the field
    (wickets-runs); last, a row with the match result (D, 2026-11-10). Built from the slimmed scorecard (slim_card)."""
    rows = ""
    for inn in innings or []:
        if inn.get("runs") is None:
            continue
        wickets = "" if inn["wickets"] in (None, 10) else f"/{inn['wickets']}" + ("d" if inn.get("declared") else "")
        rows += (f'<tr class="sum"><td class="name" colspan="3"><strong>{r.esc(wname(inn["team"]))}</strong> \u00b7 {r.esc(inn.get("label") or "")}</td>'
                 f'<td class="n tot"><strong>{inn["runs"]}{wickets}</strong></td></tr>')
        bats = [b for b in inn["batting"] if b.get("b") or b.get("r")]
        bowls = [b for b in inn["bowling"] if b.get("w")]
        bat = max(bats, key=lambda b: (b["r"], -b["b"]), default=None)
        bowl = min(bowls, key=lambda b: (-b["w"], b["r"]), default=None)
        left = f'<td class="name">{r.esc(bat["name"])}</td><td class="n"><strong>{bat["r"]}{"*" if (bat["out"] or "").strip().lower() in NOT_OUT else ""}</strong></td>' if bat else '<td colspan="2"></td>'
        right = f'<td class="name">{r.esc(bowl["name"])}</td><td class="n">{bowl["w"]}-{bowl["r"]}</td>' if bowl else '<td colspan="2"></td>'
        rows += f"<tr>{left}{right}</tr>"
    if rows and result:
        rows += f'<tr class="res"><td class="name" colspan="4"><strong>Match result:</strong> {r.esc(result)}</td></tr>'
    return f'<div class="table-wrap"><table class="sc ms"><thead><tr><th colspan="4">Match summary</th></tr></thead><tbody>{rows}</tbody></table></div>' if rows else ""


def full_scorecard_html(innings, from_index=0):
    """A conventional scorecard for each innings: batting (with how each batter was out), then extras and a bold total with the run rate as the last two rows of the
    same table, then did-not-bat and fall of wickets (when the source has them), then the other side's bowling. Left out to fit a phone: minutes and dot balls.
    The innings before `from_index` (a Test's earlier innings, already shown in full on an earlier day) are not shown again: the scores line carries their totals.
    from_index may be (closed, from): the innings `closed` was in progress at the last edition and has ended since, with a new one begun: it gets one line
    (its total, top score and best bowling), not its whole card again (D, 2026-11-30: India's 246 came back in full for its last two wickets)."""
    out = ""
    if isinstance(from_index, tuple):
        closed, from_index = from_index
        if innings and 0 <= closed < len(innings):
            out += innings_close_html(innings[closed])
    for inn in (innings or [])[from_index:]:
        wickets = "" if inn["wickets"] in (None, 10) else f"/{inn['wickets']}"
        total = f"{inn['runs']}{wickets}" if inn["runs"] is not None else ""
        overs = f" ({inn['overs']:g} ov)" if isinstance(inn["overs"], (int, float)) else ""
        out += f'<p class="inn"><strong>{r.esc(wname(inn["team"]))}</strong>{" " + r.esc(inn["label"]) if inn.get("label") else ""} {total}{overs}</p>'
        rows = ""
        for b in inn["batting"]:
            rows += (f'<tr><td class="name">{r.esc(b["name"])}{r.esc(" " + b["mark"] if b.get("mark") else "")}<span class="dis">{r.esc(b["out"])}</span></td><td class="n"><strong>{b["r"]}</strong></td>'
                     f'<td class="n">{b["b"]}</td><td class="n">{b["fours"]}</td><td class="n">{b["sixes"]}</td><td class="n">{_num(b["sr"])}</td></tr>')
        ex = inn["extras"]
        if ex is not None:
            kinds = (("w", "w"), ("nb", "nb"), ("b", "b"), ("lb", "lb"), ("pen", "pen")) if "b_lb" not in ex else (("w", "w"), ("nb", "nb"), ("b_lb", "b/lb"))
            parts = [f"{label} {ex[key]}" for key, label in kinds if ex.get(key)]
            rows += f'<tr class="sum"><td class="name">Extras<span class="dis">{r.esc(", ".join(parts))}</span></td><td class="n">{ex["total"]}</td><td colspan="4"></td></tr>'
        if inn["runs"] is not None and isinstance(inn["overs"], (int, float)) and inn["overs"] > 0:
            rr = inn["runs"] / overs_decimal(inn["overs"])
            rows += (f'<tr class="sum total"><td class="name">Total<span class="dis">{inn["overs"]:g} ov, run rate {rr:.2f}</span></td>'
                     f'<td class="n">{total}</td><td colspan="4"></td></tr>')
        out += ('<div class="table-wrap"><table class="sc"><thead><tr><th>Batting</th><th class="n">R</th><th class="n">B</th><th class="n lc">4s</th>'
                f'<th class="n lc">6s</th><th class="n">SR</th></tr></thead><tbody>{rows}</tbody></table></div>')
        if inn.get("dnb"):
            out += f'<p class="muted fow"><strong>Did not bat:</strong> {r.esc(", ".join(inn["dnb"]))}</p>'
        if inn.get("fow"):
            out += f'<p class="muted fow"><strong>Fall of wickets:</strong> {r.esc(inn["fow"])}</p>'
        econ = lambda b: _num(b["r"] / overs_decimal(b["o"]) if b["o"] else b["eco"])  # exact, not the API's one-decimal figure  # noqa: E731
        brows = "".join(f'<tr><td class="name">{r.esc(b["name"])}</td><td class="n">{b["o"]:g}</td><td class="n">{b["m"]}</td><td class="n">{b["r"]}</td>'
                        f'<td class="n"><strong>{b["w"]}</strong></td><td class="n">{econ(b)}</td><td class="n">{b["wd"]}</td><td class="n">{b["nb"]}</td></tr>'
                        for b in inn["bowling"] if isinstance(b["o"], (int, float)))
        if brows:
            out += (f'<div class="table-wrap"><table class="sc"><thead><tr><th>Bowling</th><th class="n">O</th><th class="n">M</th>'
                    f'<th class="n">R</th><th class="n">W</th><th class="n">Econ</th><th class="n">WD</th><th class="n">NB</th></tr></thead><tbody>{brows}</tbody></table></div>')
    return out.replace("\u2020", "")          # no wicketkeeper dagger: in our font it read as a "t" ("tde Kock", D 2026-12-06)


def innings_close_html(inn):
    """'India 1st innings 246 (86.1 ov) · top score Dhruv Jurel 88 · Kyle Jamieson 4/69': an innings that ended since the last edition, in one line."""
    wickets = "" if inn["wickets"] in (None, 10) else f"/{inn['wickets']}"
    overs = f" ({inn['overs']:g} ov)" if isinstance(inn["overs"], (int, float)) else ""
    bits = []
    bat = max((b for b in inn.get("batting") or [] if isinstance(b.get("r"), int)), key=lambda b: b["r"], default=None)
    if bat:
        bits.append(f"top score {bat['name']} {bat['r']}{'*' if 'not out' in (bat.get('out') or '') else ''}")
    bowl = max((b for b in inn.get("bowling") or [] if isinstance(b.get("w"), int)), key=lambda b: (b["w"], -b["r"]), default=None)
    if bowl and bowl["w"]:
        bits.append(f"{bowl['name']} {bowl['w']}/{bowl['r']}")
    head = f'<strong>{r.esc(wname(inn["team"]))}</strong>{" " + r.esc(inn["label"]) if inn.get("label") else ""} {inn["runs"]}{wickets}{overs}'
    return f'<p class="inn">{head}{"".join(" · " + r.esc(b) for b in bits)}</p>'


# ---- Standouts, from the scorecard ------------------------------------------------------------

CENTURY, FIVE_FOR, T20_FOUR_FOR = 100, 5, 4
QUICK_RUNS, QUICK_SR = 30, 180        # a T20 quick innings (D, 2026-11-30: 30+ at a strike rate of 180+ is a good T20 innings; Aneurin Donald's 85 off 32 was missed)


def quick_score(runs, balls):
    """A T20 quick innings on the 0-100 Stars scale: 40 + half a point a run + 0.15 a strike-rate point over 150, at most 95. 30 (16) is 61 (a standout, not a
    Star), 50 (25) is 72, 60 (30) is 78, 85 (32) is 95. The Star bar is 70; 85 and over always makes the Stars."""
    return min(95.0, 40 + 0.5 * runs + 0.15 * (100 * runs / balls - 150)) if balls else 0.0


FIFTY, ECON_WICKETS, ECON_MAX, TEN_FOR = 50, 3, 5.0, 10          # D, 2026-11-05: any T20 fifty; 3 or 4 wickets under 5 an over (T20, ODI); ten wickets in a match (both innings added)
LADDER = (100, 150, 200, 250, 300)                               # a big innings is announced again at each step (a 111* on day 1 and 160* on day 2: the second is news)
KOHLI = re.compile(r"\bkohli\b", re.I)    # D's favourite player in all of sport: his score is always shown under his match (kohli_note), but he is a standout only on the normal rules (D, 2026-11-08)
TIER = {"ten-for": 0, "century": 0, "five-for": 1, "quick innings": 2, "four-for": 3, "fifty": 4, "economy": 5, "three-for": 5, "kohli": 6}  # ranking order: rarer and bigger first
MAX_STANDOUTS = 5


def balls_of(overs):
    """Balls from an overs figure written 4.0, 3.4 (3 overs and 4 balls) or '4'."""
    try:
        o = float(overs)
    except (TypeError, ValueError):
        return 0
    whole = int(o)
    return whole * 6 + int(round((o - whole) * 10))


def economy_of(runs, overs):
    balls = balls_of(overs)
    return round(runs / (balls / 6), 2) if balls else None


def standouts(card, match, test_day=False):
    """Performances that meet D's thresholds (2026-11-05), from a scorecard: a hundred (any format); in a T20 a quick innings (30+ at a strike rate of 180+: the only T20 innings
    below a hundred that can be a Star Of The Night) or any other fifty; five wickets (any format); in a T20 four wickets; in a T20 or an ODI three or four wickets at under five an over; and ten wickets in the match, a bowler's
    wickets in every innings added (it can come before the match ends). T20 hat-tricks and career milestones are not in a scorecard and are not claimed."""
    out = []
    mtype = match.get("matchType")
    t20 = mtype == "t20"
    short = mtype in ("t20", "odi")
    teams = match.get("teams") or []
    spells = {}
    for inn in card.get("scorecard") or []:
        batting_team = team_of(inn.get("inning", ""), teams)
        bowling_team = next((t for t in teams if t != batting_team), "")
        for b in inn.get("batting") or []:
            runs, balls = b.get("r") or 0, b.get("b") or 0
            who = {"name": b["batsman"]["name"], "team": batting_team, "against": bowling_team, "runs": runs, "balls": balls,
                   "fours": b.get("4s") or 0, "sixes": b.get("6s") or 0, "not_out": (b.get("dismissal-text") or "").lower() == "not out"}
            if runs >= CENTURY:
                out.append({**who, "kind": "century"})
            elif t20 and runs >= QUICK_RUNS and balls and 100 * runs / balls >= QUICK_SR:
                out.append({**who, "kind": "quick innings"})
            elif (t20 or test_day) and runs >= FIFTY:              # test_day: a Test's candidates for the day's standouts (day_standouts decides)
                out.append({**who, "kind": "fifty"})
        for b in inn.get("bowling") or []:
            wickets, conceded = b.get("w") or 0, b.get("r") or 0
            who = {"name": b["bowler"]["name"], "team": bowling_team, "against": batting_team, "wickets": wickets, "runs_conceded": conceded,
                   "overs": b.get("o"), "maidens": b.get("m") or 0, "economy": economy_of(conceded, b.get("o"))}
            spell = spells.setdefault((who["name"], bowling_team), {**who, "wickets": 0, "runs_conceded": 0, "parts": [], "balls": 0})
            spell["wickets"] += wickets
            spell["runs_conceded"] += conceded
            spell["balls"] += balls_of(b.get("o"))
            spell["parts"].append((wickets, conceded))
            if wickets >= FIVE_FOR:
                out.append({**who, "kind": "five-for"})
            elif t20 and wickets >= T20_FOUR_FOR:
                out.append({**who, "kind": "four-for"})
            elif short and wickets >= ECON_WICKETS and who["economy"] is not None and who["economy"] < ECON_MAX:
                out.append({**who, "kind": "economy"})
            elif test_day and wickets >= DAY_WICKETS:
                out.append({**who, "kind": "three-for"})
    for spell in spells.values():                       # ten wickets in the match: one line, instead of the two five-fors that made it
        if len(spell["parts"]) >= 2 and spell["wickets"] >= TEN_FOR:
            out = [o for o in out if not (o.get("name") == spell["name"] and o["kind"] in ("five-for", "four-for", "economy"))]
            out.append({**{k: spell[k] for k in ("name", "team", "against", "wickets", "runs_conceded", "maidens", "parts")}, "overs": f"{spell['balls'] // 6}.{spell['balls'] % 6}" if spell["balls"] % 6 else spell["balls"] // 6,
                        "economy": economy_of(spell["runs_conceded"], spell["balls"] // 6 + (spell["balls"] % 6) / 10), "kind": "ten-for"})
    return [{**o, "match": match["name"], "result": match.get("status") or ""} for o in out]


# ---- A Test's standouts are the day's (D, 2026-11-22: Brendan Taylor's 119 was listed four mornings running) -------------------------------
DAY_RUNS, DAY_RUN_SHARE = 50, 0.25        # a batter: 50 runs that day and a quarter of all the runs scored that day
DAY_WICKETS, DAY_WICKET_SHARE = 3, 0.40   # a bowler: 3 wickets that day and 40% of the wickets that fell that day
BAT_MILESTONES = (100, 150, 200, 250, 300)


def snapshot(innings):
    """What a Test's scorecard said at this edition: per innings its runs, wickets, each batter's runs and each bowler's wickets."""
    return [{"runs": i.get("runs") or 0, "wkts": i.get("wickets") or 0, "bat": {b["name"]: b["r"] for b in i.get("batting") or []},
             "bowl": {b["name"]: b["w"] for b in i.get("bowling") or []}} for i in innings]


def day_standouts(items, innings, prev):
    """The standouts of a Test that are the day's (items: standouts(card, match, test_day=True), which adds fifties and three-wicket spells as candidates;
    D, 2026-11-22: Shubman Gill's 98 in a day of 247 is the day's standout though not a hundred): a batter's runs since the last edition at least DAY_RUNS and a quarter of the day's runs, a bowler's wickets
    at least DAY_WICKETS and 40% of the day's wickets, or a milestone reached that day (100, 150, 200..., a five-for, ten in the match). Each kept item says
    what was done that day ('today') when it is less than the whole. prev: snapshot() from the last edition ([] the first time: everything is new)."""
    old = lambda i: prev[i] if i < len(prev) else {"runs": 0, "wkts": 0, "bat": {}, "bowl": {}}  # noqa: E731
    day_runs = sum(max((inn.get("runs") or 0) - old(i)["runs"], 0) for i, inn in enumerate(innings))
    day_wkts = sum(max((inn.get("wickets") or 0) - old(i)["wkts"], 0) for i, inn in enumerate(innings))
    out = []
    for o in items:
        if o["kind"] in ("century", "fifty", "quick innings"):
            spots = [(i, b) for i, inn in enumerate(innings) for b in inn.get("batting") or [] if b["name"] == o["name"] and b["r"] == o["runs"]]
            if not spots:
                continue
            i, b = spots[-1]
            before = old(i)["bat"].get(b["name"], 0)
            today = b["r"] - before
            if (today >= DAY_RUNS and today >= DAY_RUN_SHARE * max(day_runs, 1)) or any(before < m <= b["r"] for m in BAT_MILESTONES):
                out.append({**o, "today": today if before else None, "today_unit": "runs"})
        elif o["kind"] == "ten-for":
            before = sum(old(i)["bowl"].get(o["name"], 0) for i in range(len(innings)))
            if before < 10 or o["wickets"] - before >= DAY_WICKETS:
                out.append({**o, "today": (o["wickets"] - before) if before else None, "today_unit": "wickets"})
        else:
            spots = [(i, b) for i, inn in enumerate(innings) for b in inn.get("bowling") or [] if b["name"] == o["name"] and b["w"] == o["wickets"]]
            if not spots:
                continue
            i, b = spots[-1]
            before = old(i)["bowl"].get(b["name"], 0)
            today = b["w"] - before
            if (today >= DAY_WICKETS and today >= DAY_WICKET_SHARE * max(day_wkts, 1)) or before < FIVE_FOR <= b["w"]:
                out.append({**o, "today": today if before else None, "today_unit": "wickets"})
    return out


def rank(items, limit=MAX_STANDOUTS):
    """Best first: centuries (most runs), five-fors (most wickets, fewest runs), quick innings (best quick_score), four-fors (fewest runs)."""
    def key(o):
        k = TIER[o["kind"]]
        if o["kind"] == "century":
            return (k, -o["runs"], o["balls"])
        if o["kind"] in ("ten-for", "five-for", "four-for", "economy", "three-for"):
            return (k, -o["wickets"], o["runs_conceded"])
        if o["kind"] == "fifty":
            return (k, -o["runs"], o["balls"])
        return (k, -quick_score(o["runs"], o["balls"]), -o["runs"])
    return sorted(items, key=key)[:limit]


def standout_text(o, short=False):
    """The plain text of a standout: 'Charli Knott (Brisbane Heat W): 104 (61), 12\u00d74, 4\u00d76 v Adelaide Strikers W'; short=True uses the team codes ('Charli Knott (BH-W): 104 (61), 12\u00d74, 4\u00d76 v AS-W')."""
    import re as _re
    return _re.sub(r"<[^>]+>", "", standout_html(o, short=short)).replace("&#x27;", "'").replace("&amp;", "&")


def standout_html(o, context=True, short=False):
    """One standout as a clean bullet (D, 2026-11-05/06), the main figure in gold: 'Charli Knott (Brisbane Heat W): 104 (61), 12\u00d74, 4\u00d76 v Adelaide Strikers W',
    'Sophie Molineux (Melbourne Renegades W): 3/18 (4 ov, 4.5 econ) v Hobart Hurricanes W' and, for ten in a match, 'Taskin Ahmed (Bangladesh): 10/121 in the match (5/60, 5/61) v West Indies'.
    short: the team codes. `context` is kept for the callers; the match context is no longer written."""
    team = short_team(o["team"]) if short else wname(o["team"])
    who = f"<strong>{r.esc(o['name'])}</strong> ({r.esc(team)})"
    against = f" v {r.esc(short_team(o['against']) if short else wname(o['against']))}" if o.get("against") else ""
    gold = lambda t: f'<span class="n">{t}</span>'  # noqa: E731
    if o["kind"] in ("century", "quick innings", "fifty", "kohli"):
        bits = [gold(f"{o['runs']}{'*' if o['not_out'] else ''} ({o['balls']})")]
        for key, mark in (("fours", "4"), ("sixes", "6")):
            if o[key]:
                bits.append(f"{o[key]}\u00d7{mark}")
        return f"<li>{who}: {', '.join(bits)}{against}{_today(o)}</li>"
    if o["kind"] == "ten-for":
        return f"<li>{who}: {gold(str(o['wickets']) + '/' + str(o['runs_conceded']))} in the match ({', '.join(f'{w}/{rc}' for w, rc in o['parts'])}){against}{_today(o)}</li>"
    overs = f"{o['overs']:g}" if isinstance(o["overs"], (int, float)) else str(o["overs"])
    econ = f", {o['economy']:.1f} econ" if o.get("economy") is not None else ""
    return f"<li>{who}: {gold(str(o['wickets']) + '/' + str(o['runs_conceded']))} ({overs} ov{econ}){against}{_today(o)}</li>"


def _today(o):
    """' · 87 runs today' when a Test standout's day was only part of it."""
    t = o.get("today")
    return f" \u00b7 {t} {o.get('today_unit', 'runs') if t != 1 else 'wicket'} today" if t is not None and t != (o.get("runs") if o.get("today_unit") == "runs" else o.get("wickets")) else ""


def standouts_html(items, inline=False):
    """Under a match's own scorecard (inline: no series or result repeated), or as the closing list for matches without a scorecard."""
    if not items:
        return ""
    if inline:
        return '<p class="muted fow"><strong>Standouts</strong></p><ul class="standouts in">' + "".join(standout_html(o, context=False) for o in rank(items)) + "</ul>"
    groups = {}
    for o in items:
        groups.setdefault(o.get("label") or "Other", []).append(o)
    return '<h3>Standouts</h3>' + "".join(f'<p class="subhead">{r.esc(label)}</p><ul class="standouts">' + "".join(standout_html(o) for o in rank(group, 9)) + "</ul>" for label, group in groups.items())


# ---- The whole cricket block, within the daily call budget -------------------------------------

def run(now, window_start, st, get_matches, get_scorecard, affordable, espn_card=None, espn_table=None, espn_series=None, espn_extra=None, extras_fn=None, tournament_fn=None):
    """Build the cricket section. get_matches() -> (matches, calls used); get_scorecard(id) -> (card, calls used);
    affordable(used) -> how many scorecards fit. espn_card(match) -> a free scorecard or None: tried first, costs no calls.
    espn_table(match) -> the league's points table rows or None.
    espn_series(match) -> every match of the match's bilateral series (espn_cricket.parse_series) or None: a Test or ODI series gets a series table under its first match.
    extras_fn(label, matches, state) -> (html, state): extra html straight after a league's points table (the IPL's caps and closing note, kickoff.ipl); its state is kept under "ipl".
    tournament_fn(label, matches, now) -> html: a World Cup's group tables and knockouts under its results (kickoff.cricket_wc).
    st: {"seen": [match ids], "status": {id: last status}}.
    Returns {"html", "state", "used", "stats"}; html is '' when there is no cricket to report."""
    try:
        matches, used = get_matches()
    except Exception:                                   # the free list is only the backup now: without it (no key, no calls left) ESPN's own list carries the day
        matches, used = [], 0
    matches = normalise(matches)
    if espn_extra:                                      # ESPN is the main source: its version of a match replaces CricketData's; CricketData adds what ESPN no longer lists
        try:
            theirs = espn_extra(matches) or []
            matches = [m for m in matches if not any(same_match(m, t) for t in theirs)] + theirs
        except Exception:
            pass
    seen = set(st.get("seen", []))
    picked = pick(matches, now, window_start, seen, st.get("status", {}))
    found, checked, skipped, shown_cards = [], 0, 0, {}
    cards = {k: v for k, v in st.get("cards", {}).items() if "innings" in v}  # scorecards already bought: paid for once, never twice
    # Buy in this order: full-scorecard matches first (tier 1, then the IPL), then the rest for their standouts.
    total_standouts = 0
    prev_figs, figs = dict(st.get("test_figs") or {}), {}

    def take(m, entry):
        """Standouts of a match with a full scorecard sit under it; the others join the closing list."""
        nonlocal checked, total_standouts
        checked += 1
        total_standouts += len(entry["standouts"])
        if scorecard_tier(m) == 3:
            found.extend({**x, "label": m["class"]["label"]} for x in entry["standouts"])
        shown_cards[m["id"]] = entry

    for m in sorted(picked, key=lambda x: (scorecard_tier(x), -x["class"]["priority"], x["dateTimeGMT"])):
        cached = cards.get(m["id"]) if m.get("matchEnded") else None  # a card saved mid-match would be out of date
        # A card saved before did-not-bat, fall of wickets and Player of the Match existed is only a fallback: ESPN's richer one is tried first.
        if cached and (not espn_card or ("potm" in cached and all("dnb" in i for i in cached["innings"]))):
            take(m, cached)
            continue
        card = (espn_card(m) if espn_card else None) or m.get("_card")  # free: no calls used; ESPN's page (or the Mac's cache of it) before the feed's bare result
        if card is None and cached:
            take(m, cached)
            continue
        if card is None:
            if affordable(used) < 1:  # not even one more scorecard fits in what is left of today's calls
                skipped += 1
                continue
            try:
                card, used = get_scorecard(m["id"])
            except Exception:  # a failed scorecard costs us the standouts for that match, never the result
                skipped += 1
                continue
        if not card_consistent(card, m):                 # a scorecard that contradicts the match's own totals is worse than none
            skipped += 1
            continue
        entry = {"innings": slim_card(card, m), "standouts": standouts(card, m), "potm": card.get("potm") or [], "status": card.get("status") or "",
                 **({"subs": card["subs"]} if card.get("subs") else {})}
        if m.get("matchEnded"):
            cards[m["id"]] = entry
        else:
            cards.pop(m["id"], None)
        if m.get("matchType") == "test":                 # a Test's standouts are the day's, measured against the last edition's card
            figs[m["id"]] = snapshot(entry["innings"])
            entry = {**entry, "standouts": day_standouts(standouts(card, m, test_day=True), entry["innings"], prev_figs.get(m["id"]) or [])}
        take(m, entry)
    top = rank(found)
    tables, ipl_state = {}, dict(st.get("ipl") or {})
    prev_pos, positions = dict(st.get("positions") or {}), dict(st.get("positions") or {})
    for m in picked:  # a points table for each league that played, once per league
        label = m["class"]["label"]
        if m["class"]["kind"] == "league" and label not in tables:
            rows = espn_table(m) if espn_table else None
            tables[label] = table_html(label, rows)
            if tables[label]:                           # tomorrow's place tags: each side's place in the table shown today
                positions[label] = {x.get("name") or x["team"]: x["pos"] for x in rows}
            if extras_fn:
                try:
                    extra, ipl_state = extras_fn(label, [x for x in picked if x["class"]["label"] == label], ipl_state)
                    tables[label] += extra
                except Exception:                      # extras never cost the cricket block its results
                    pass
        if m["class"].get("tournament") and label not in tables and tournament_fn:
            try:
                tables[label] = tournament_fn(label, [x for x in picked if x["class"]["label"] == label], now) or ""
            except Exception:                          # the tables never cost the World Cup its results
                tables[label] = ""
    tables = {k: v for k, v in tables.items() if v}
    series, done = {}, set()
    for m in picked:  # one series table per Test or ODI series, under the first of its matches shown
        key = (frozenset(strip_women(t).lower() for t in m.get("teams") or []), m.get("matchType"))
        in_progress_test = m.get("matchType") == "test" and not m.get("matchEnded")        # no other matches of the series while a Test is on: only when it ends
        if espn_series and m.get("matchType") in SERIES_FORMATS and len(key[0]) == 2 and key not in done and not in_progress_test:
            done.add(key)
            table = series_html(espn_series(m), m.get("matchType"), current=m)
            if table:
                series[m["id"]] = table
    prev_done, prev_sig, test_done, test_sig, from_innings = dict(st.get("test_done", {})), dict(st.get("test_sig", {})), {}, {}, {}
    for m in picked:                                    # a Test shows in full only the innings that moved since the last edition; earlier ones are not repeated
        entry = shown_cards.get(m["id"])
        if m.get("matchType") == "test" and entry:
            n = len(entry["innings"])
            sig = repr(m.get("score"))
            from_innings[m["id"]] = min(prev_done.get(m["id"], 0), max(n - 1, 0))
            if m["id"] in prev_done and from_innings[m["id"]] < n - 1:     # the innings in progress last time has ended and a new one is under way: one line for it
                from_innings[m["id"]] = (from_innings[m["id"]], from_innings[m["id"]] + 1)
            if not m.get("matchEnded") and prev_sig.get(m["id"]) == sig:     # nothing was played (rain, bad light): the status and the scores, no scorecard again
                from_innings[m["id"]] = n
            test_done[m["id"]] = n if m.get("matchEnded") else max(n - 1, 0)
            test_sig[m["id"]] = sig
    html = final_cards(picked, shown_cards) + results_html(picked, shown_cards, tables, series, from_innings, now, prev_pos) + standouts_html(top)
    # (until 2026-11-05 a note under the section said how many matches had their standouts checked; it was developer chatter, so it lives in the stats only: picked / checked / skipped)
    new = {"seen": sorted(seen | {m["id"] for m in picked if m.get("matchEnded")})[-400:],
           "status": {**st.get("status", {}), **{m["id"]: m.get("status") for m in picked if not m.get("matchEnded")}},
           "ipl": ipl_state, "positions": positions, "cards": dict(list(cards.items())[-60:]), "test_done": dict(list({**prev_done, **test_done}.items())[-20:]), "test_sig": dict(list({**prev_sig, **test_sig}.items())[-20:]),
           "test_figs": dict(list({**prev_figs, **figs}.items())[-20:])}
    try:                                                   # for The Big Stuff (kickoff/events.py): finished matches, with Virat Kohli's figures when he batted
        from kickoff import events                         # here, not at the top: events reads this module too
        changed = {m["id"] for m in picked if m.get("matchType") == "test" and not m.get("matchEnded") and prev_sig.get(m["id"]) != repr(m.get("score"))}
        story_events, perfs, new_keys = events.cricket(picked, shown_cards, (now + timedelta(hours=8)).weekday(), st.get("milestones", []), changed, now)
        new["milestones"] = sorted(set(st.get("milestones", [])) | new_keys)[-400:]
    except Exception:
        story_events, perfs = [], []
        new["milestones"] = list(st.get("milestones", []))
    # Never silent again (D, 2026-11-08: two Tests' centuries were missed because no scorecard arrived and nothing said so): a match that has a score but no batting card is named.
    missing = [" v ".join(m.get("teams") or []) or m.get("name", "") for m in picked
               if m.get("score") and not (shown_cards.get(m["id"]) or {}).get("innings")]
    return {"html": html, "state": new, "used": used, "stats": {"picked": len(picked), "checked": checked, "skipped": skipped, "standouts": total_standouts, "missing_cards": missing},
            "events": story_events + perfs}


def persist_cards(new_cards, directory=None):
    """Save bought scorecards into the real state file, so a match is never paid for twice across runs. Only the 'cards'
    entry is touched: what has been reported and each live Test's last status stay as they were."""
    from kickoff import state
    saved = state.load("cricket", directory=directory)
    merged = {**saved.get("cards", {}), **new_cards}
    state.save("cricket", {**saved, "cards": dict(list(merged.items())[-60:])}, directory)
