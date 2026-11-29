"""The IPL's extras (D, 2026-11-04): the Orange Cap and Purple Cap leaders in the IPL's block on every morning it has matches, a closing note when the final is
played, and at the very end the Most Valuable Player and Emerging Player awards (in an Awards table, once).

ESPN gives no stats page we can read from GitHub (Cricinfo and ESPN's stats pages refuse it), so the leaders and the end-of-season awards come from the season page on
Wikipedia, which is updated match by match and cites Cricinfo: a 'Most runs' and a 'Most wickets' table (the top five), and an 'End of season awards' table. A page that
does not look as tested gives nothing: no caps are better than wrong ones. The closing note comes from ESPN's own final."""
import re

from kickoff import honours
from kickoff import render as r

CODES = {"Chennai Super Kings": "CSK", "Delhi Capitals": "DC", "Gujarat Titans": "GT", "Kolkata Knight Riders": "KKR", "Lucknow Super Giants": "LSG", "Mumbai Indians": "MI",
         "Punjab Kings": "PBKS", "Rajasthan Royals": "RR", "Royal Challengers Bengaluru": "RCB", "Royal Challengers Bangalore": "RCB", "Sunrisers Hyderabad": "SRH"}
WPL_CODES = {"Mumbai Indians": "MI", "Delhi Capitals": "DC", "Royal Challengers Bengaluru": "RCB", "Gujarat Giants": "GG", "UP Warriorz": "UPW"}
GOLD_TEAMS = {"SRH"}           # D: Sunrisers Hyderabad's row in gold in the official league (points) table, nowhere else


def season_page(year):
    return f"{year} Indian Premier League"


def stats(text):
    """{"runs": [(runs, player, team code)], "wickets": [...]} from the page's 'Most runs' and 'Most wickets' tables (the top five; players level on a number share it),
    or {} when either is missing."""
    out = {}
    for t in honours.tables(text):
        key = {"most runs": "runs", "most wickets": "wickets"}.get(re.sub(r"<ref.*", "", t["caption"], flags=re.S).strip().lower())
        if not key:
            continue
        rows, number = [], None
        for row in t["rows"]:
            c = row["cells"]
            if len(c) >= 3 and re.fullmatch(r"\d+", c[0].strip()):
                number, c = int(c[0]), c[1:]
            elif len(c) < 2:
                continue
            who, club = honours.link_text(c[0]), honours.link_text(c[1]) or ""
            if who and number is not None:
                rows.append((number, who, CODES.get(club, club)))
        if rows:
            out[key] = rows
    return out if {"runs", "wickets"} <= set(out) else {}


ORDER = ["MVP", "Orange Cap", "Purple Cap", "Emerging", "Super Striker", "Most Sixes", "Most Fours", "Dot Balls", "Best Catch", "Fair Play", "Final POTM"]
WIKI_NAMES = {"most valuable player": "MVP", "orange cap": "Orange Cap", "purple cap": "Purple Cap", "emerging player": "Emerging", "highest batting strike rate": "Super Striker",
              "most sixes": "Most Sixes", "most fours": "Most Fours", "most dot balls": "Dot Balls", "catch of the season": "Best Catch", "team fairplay": "Fair Play"}
YAHOO_NAMES = {"mvp award": "MVP", "orange cap": "Orange Cap", "purple cap": "Purple Cap", "emerging player award": "Emerging", "super striker of the season": "Super Striker",
               "super sixes": "Most Sixes", "most fours": "Most Fours", "green dot ball": "Dot Balls", "catch of the season": "Best Catch", "fairplay award": "Fair Play",
               "player of the match (final)": "Final POTM"}


def _key(name, names):
    n = re.sub(r"\s+", " ", name.strip().lower())
    return next((v for k, v in names.items() if n.startswith(k)), None)


def end_awards(text):
    """{label: {"name", "team", "detail"}} from the Wikipedia page's 'End of season awards' table once it is on the page (MVP, Orange Cap, Purple Cap, Emerging, Super Striker,
    Most Sixes, Most Fours, Dot Balls, Best Catch, Fair Play), else {}."""
    out = {}
    for t in honours.tables(text):
        if t["caption"].lower().startswith("end of season awards"):
            for row in t["rows"]:
                c = row["cells"]
                if len(c) >= 4:
                    key = _key(c[0], WIKI_NAMES)
                    who, club = honours.link_text(c[2]), honours.link_text(c[3]) or ""
                    if key and (who or club):
                        out[key] = {"name": who or club, "team": CODES.get(club, "") if who else "", "detail": ""}
    return out


def yahoo_awards(page):
    """The same awards from Yahoo Sports' article (a table of Award and Winner; Yahoo carries Cricket News' list, 'IPL 2026 awards list'): {label: {"name", "team", "detail"}}, with
    the Player of the Match of the final as well. A winner reads 'Name (Team)', 'Name (Team) - 172 dot balls (3268 planted)' or 'Name (RCB vs KKR - Tim David's dismissal)'; what is not a
    team goes in 'detail'. {} when the page has no such table."""
    import html as _html
    m = re.search(r'<table class="content-table".*?</table>', page, re.S)
    if not m:
        return {}
    out = {}
    for tr in re.findall(r"<tr.*?</tr>", m.group(0), re.S):
        cells = [_html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) < 2:
            continue
        key = _key(cells[0], YAHOO_NAMES)
        if not key:
            continue
        text = cells[1]
        mm = re.match(r"^(.+?) \((.+?)\)(?: - (.+))?$", text)
        name, inner, tail = (mm.group(1), mm.group(2), mm.group(3)) if mm else (text, "", "")
        team = CODES.get(inner, inner if inner in CODES.values() else "")
        detail = re.sub(r"\s*\(\d[^)]*\)$", "", tail or "").strip() if team or not inner else inner
        out[key] = {"name": name.strip(), "team": team, "detail": detail}
    return out


def merged_awards(wiki_page, yahoo_page=""):
    """Wikipedia's awards, with Yahoo's filling what Wikipedia lacks (the Final's Player of the Match and any award not yet in its table); on a clash Wikipedia's name stands."""
    y, w = yahoo_awards(yahoo_page or ""), end_awards(wiki_page)
    got = {**y, **w}
    for k, v in w.items():                       # Wikipedia's name stands, Yahoo's detail ('172 dot balls') is kept
        if k in y and y[k].get("detail") and not v.get("detail"):
            got[k] = {**v, "detail": y[k]["detail"]}
    return {k: got[k] for k in ORDER if k in got}


def caps_html(st, limit=5):
    """Two tables, 'Orange Cap · most runs' and 'Purple Cap · most wickets', the top five of each (what the page lists); only the leader's row (the cap holder) is in the cap's
    colour, orange or purple, the other four plain (D, 2026-11-04). No gold row here: Sunrisers Hyderabad's gold is for the official league table only."""
    out = ""
    for key, title, unit, tone in (("runs", "Orange Cap · most runs", "Runs", "orange"), ("wickets", "Purple Cap · most wickets", "Wkts", "purple")):
        rows = st.get(key, [])[:limit]
        if not rows:
            continue
        out += r.compact(r.table(title, [(unit, True), ("Player", False), ("Team", False)], [[n, who, team] for n, who, team in rows],
                                 row_classes=[tone] + [""] * (len(rows) - 1)), (22, 52, 26), " caps")
    return out


def closing_html(m, league="IPL"):
    """The IPL's closing note from ESPN's own final (a finished match whose heading is 'Final'): 'That's IPL 2026. Royal Challengers Bengaluru are champions, winning
    the final by 5 wickets.' '' when the match is not a finished final or has no winner."""
    from kickoff import cricket
    teams, number = cricket.heading(m)
    status = (m.get("status") or "").strip()
    won = re.match(r"(.+?) won by (.+)$", status)
    if number.lower() != "final" or not m.get("matchEnded") or not won:
        return ""
    year = re.search(r"\b(20\d\d)\b", m.get("name", "")) or re.match(r"(20\d\d)", m.get("dateTimeGMT") or "")
    who = won.group(1)                                   # ESPN's feed says 'RCB won by 5 wkts': the champions by their full name
    who = next((t for t in m.get("teams") or [] if who in (t, team_code(t), team_code(t).replace("-W", "")) or t.startswith(who)), who)
    text = f"That's {league} {year.group(1) if year else ''}".rstrip() + f". {cricket.wname(who)} are champions, winning the final by {cricket.short_result(status).split(' won by ')[-1]}."
    return f"<p>{r.esc(text)}</p>"


# ---- The caps from our own tally (D, 2026-11-30: live caps outside Wikipedia) ---------------------------------------------------------------------
# Every finished match of the season is read once from ESPN's JSON feed (the same scorecards the section shows; it works from GitHub) and its runs and wickets
# are added to a running total kept in the cricket state, so a normal morning reads only the new matches. The total counts only when every finished match of
# the season is in it; one that could not be read leaves the total incomplete and Wikipedia's tables are used instead (no caps are better than wrong ones).

def team_code(name):
    """'Sunrisers Hyderabad' -> 'SRH'; a WPL side ('Mumbai Indians Women') -> 'MI'."""
    base = re.sub(r"\s+women$", "", (name or "").strip(), flags=re.I)
    if base != (name or "").strip():                    # a WPL side: ESPN's own code in the WPL table is 'RCB-W', so the caps say the same
        return (WPL_CODES.get(base) or CODES.get(base) or base) + "-W"
    return CODES.get(base) or WPL_CODES.get(base) or base


def add_match(tally, summary):
    """Add one match's runs and wickets (ESPN's match summary) to the tally {"runs": {name: [n, code]}, "wkts": {...}}. False when the summary has no scorecard."""
    from kickoff.sources import espn_cricket
    card = espn_cricket.parse_summary(summary)
    comp = ((summary.get("header") or {}).get("competitions") or [{}])[0]
    sides = [c["team"].get("displayName") or "" for c in comp.get("competitors") or [] if c.get("team")]
    if not card or len(sides) != 2:
        return False
    for inn in card["scorecard"][:2]:                   # a T20 has two innings; a Super Over after a tie does not count in the season's figures
        bat = next((t for t in sides if inn["inning"].startswith(t + " ")), None)
        if not bat:
            return False
        bowl = sides[1] if bat == sides[0] else sides[0]
        for b in inn["batting"]:
            row = tally["runs"].setdefault(b["batsman"]["name"], [0, team_code(bat)])
            row[0] += b["r"] or 0
        for b in inn["bowling"]:
            row = tally["wkts"].setdefault(b["bowler"]["name"], [0, team_code(bowl)])
            row[0] += b["w"] or 0
    return True


def update_tally(state, feed, series, season):
    """(new tally state, complete?) for one league's season: {"season", "done": [event ids], "runs", "wkts"}. Reads the season's list (one call) and the summary of
    each finished match not counted yet. A match that fails stays out (it is tried again tomorrow) and the tally is incomplete."""
    t = state if state and state.get("season") == season else {"season": season, "done": [], "runs": {}, "wkts": {}}
    t = {"season": season, "done": list(t["done"]), "runs": {k: list(v) for k, v in t["runs"].items()}, "wkts": {k: list(v) for k, v in t["wkts"].items()}}
    complete = True
    for e in feed.season_events(series, season):
        comp = (e.get("competitions") or [{}])[0]
        status = (comp.get("status") or {}).get("summary") or ""
        finished = ((e.get("status") or {}).get("type", {}).get("completed") or any(str(c.get("winner")).lower() == "true" for c in comp.get("competitors") or [])
                    or re.search(r"\b(won by|tied|no result|abandoned)\b", status, re.I))    # a tie or a rain-shortened no result has no winner, but its runs count
        if not finished or e["id"] in t["done"]:
            continue
        added = None
        for _ in range(2):                              # ESPN answers 502 now and then: one more try, then tomorrow
            try:
                added = add_match(t, feed.summary(series, e["id"]))
                break
            except Exception:
                continue
        if added:
            t["done"].append(e["id"])
            continue
        if added is False and re.search(r"\b(no result|abandoned)\b", status, re.I):     # washed out before a ball: no scorecard and nothing to add
            t["done"].append(e["id"])
            continue
        complete = False
    return t, complete


def tally_stats(t, limit=5):
    """{"runs": [(n, name, code)], "wickets": [...]} in the shape stats() gives, the top `limit` of each (level numbers sorted by name)."""
    out = {}
    for key, src in (("runs", "runs"), ("wickets", "wkts")):
        rows = sorted(((v[0], k, v[1]) for k, v in t.get(src, {}).items() if v[0] > 0), key=lambda x: (-x[0], x[1]))
        out[key] = rows[:limit]
    return out if out["runs"] and out["wickets"] else {}


def extras_for(year, wiki, feed=None):
    """extras_fn for cricket.run: for the 'IPL' league, the cap leaders and, on the morning the final is reported, the closing note (said once: state['closed'] holds the
    year). Every part is on its own: a page that is down or changed gives no caps and nothing else is lost."""
    def go(label, matches, state):
        if label not in ("IPL", "WPL"):
            return "", state
        html, state = "", dict(state)
        caps = {}
        series = next((m.get("series") for m in matches if m.get("series")), None)
        if feed and series:                              # our own tally first (every finished match of the season, from ESPN's feed)
            key = "tally" if label == "IPL" else "wpl_tally"
            try:
                t, complete = update_tally(state.get(key), feed, series, year)
                state[key] = t
                if complete:
                    caps = tally_stats(t)
            except Exception:
                pass
        if not caps and label == "IPL":                  # the backup: the season page on Wikipedia
            try:
                caps = stats(wiki.wikitext(season_page(year)))
            except Exception:
                caps = {}
        html += caps_html(caps)
        key = "closed" if label == "IPL" else "wpl_closed"
        for m in matches:
            note = closing_html(m, label)
            if note and state.get(key) != year:
                html += note
                state[key] = year
        return html, state
    return go


def awards_block(year, state, wiki, title="IPL Awards", yahoo_page=""):
    """(html, state): the end-of-season awards as an Awards table, newest first, the first morning the Wikipedia page (or the Yahoo article, when settings.IPL_AWARDS_URLS has one
    for the year and the caller passes its page) has them: MVP, Orange Cap, Purple Cap, Emerging Player, Super Striker, Most Sixes, Most Fours, Dot Balls, Best Catch, Fair Play and the
    final's Player of the Match. Said once per award; a later one joins the table. state is kickoff.awards' state."""
    from kickoff import awards
    items = []
    for key, v in merged_awards(wiki.wikitext(season_page(year)), yahoo_page).items():
        items.append({"key": f"ipl:{key}", "label": key, "sig": v["name"], "kind": "single", "data": v,
                      "text": f"{v['name']} ({v['team']})" if v["team"] else v["name"]})
    new_state, new = awards.update(state or {}, year, items)
    return (awards.table_html(title, new_state["rows"]) if new else ""), new_state
