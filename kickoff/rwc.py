"""Rugby World Cup tournament mode (D, 2026-11-30): results, then the pool tables, then the knockouts, under the Rugby heading in Other Sports.

- **Results** are the usual rugby lines (kickoff/around.py reads ESPN's Rugby World Cup scoreboard, league 164205).
- **Pool tables** from ESPN's standings (the same feed as the other rugby tables): only the pools that played this morning, # Team P W D L PD Pts.
- **Best third-placed teams** (2027: six pools of four, the top two and the four best thirds go through): a small table of the six thirds, by points, then
  points difference, then points scored (World Rugby's order), the four going through marked blue. Shown with the pool tables once every pool has played.
- **The knockouts** in full from the last round of pool games to the final, every round as one table, laid out like a scoreboard: date · side · score · side.
  The structure (each slot's date, SGT time and who it is for: "1st Pool A", "Winner R16 2") is fixed in this file from the official schedule; a slot is
  filled from ESPN's game at that kickoff time (teams and score), else from a finished pool ("1st Pool A" once Pool A is done) or an earlier knockout result.
  Unplayed games are faded, the next one bright with its SGT time; the winner's side and the score are gold.
A part that cannot be read is left out, never guessed."""
from datetime import date, datetime, timedelta, timezone

from kickoff import render as r
from kickoff import rugbytables

LEAGUE = "164205"
SGT = timezone(timedelta(hours=8))


def _t(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


# Each knockout slot: (round, id, kickoff UTC, side 1, side 2). From the official schedule (Wikipedia's 2027 page, 30 Nov 2026; 2023's for the demo and tests).
TOURNAMENTS = {
    2027: {"name": "Men's Rugby World Cup", "where": "Australia", "start": date(2027, 10, 1), "end": date(2027, 11, 14), "pools": "ABCDEF", "size": 4, "thirds": 4,
           "knockouts": [
               ("Round of 16", "R16 1", "2027-10-23T03:15", "2nd Pool C", "2nd Pool F"), ("Round of 16", "R16 2", "2027-10-23T05:45", "1st Pool A", "3rd Pool C/E/F"),
               ("Round of 16", "R16 3", "2027-10-23T08:15", "1st Pool E", "2nd Pool D"), ("Round of 16", "R16 4", "2027-10-23T10:45", "1st Pool B", "3rd Pool D/E/F"),
               ("Round of 16", "R16 5", "2027-10-24T03:15", "1st Pool C", "3rd Pool A/E/F"), ("Round of 16", "R16 6", "2027-10-24T05:45", "1st Pool D", "3rd Pool B/E/F"),
               ("Round of 16", "R16 7", "2027-10-24T08:15", "2nd Pool A", "2nd Pool E"), ("Round of 16", "R16 8", "2027-10-24T10:45", "1st Pool F", "2nd Pool B"),
               ("Quarter-finals", "QF 1", "2027-10-30T05:45", "Winner R16 2", "Winner R16 4"), ("Quarter-finals", "QF 2", "2027-10-30T08:45", "Winner R16 1", "Winner R16 3"),
               ("Quarter-finals", "QF 3", "2027-10-31T06:00", "Winner R16 5", "Winner R16 6"), ("Quarter-finals", "QF 4", "2027-10-31T09:00", "Winner R16 7", "Winner R16 8"),
               ("Semi-finals", "SF 1", "2027-11-05T09:00", "Winner QF 1", "Winner QF 2"), ("Semi-finals", "SF 2", "2027-11-06T09:00", "Winner QF 3", "Winner QF 4"),
               ("Bronze Final", "Bronze", "2027-11-12T08:45", "Loser SF 1", "Loser SF 2"), ("Final", "Final", "2027-11-13T09:00", "Winner SF 1", "Winner SF 2")]},
    2023: {"name": "Rugby World Cup", "where": "France", "start": date(2023, 9, 8), "end": date(2023, 10, 29), "pools": "ABCD", "size": 5, "thirds": 0,
           "knockouts": [
               ("Quarter-finals", "QF 1", "2023-10-14T15:00", "1st Pool C", "2nd Pool D"), ("Quarter-finals", "QF 2", "2023-10-14T19:00", "1st Pool B", "2nd Pool A"),
               ("Quarter-finals", "QF 3", "2023-10-15T15:00", "1st Pool D", "2nd Pool C"), ("Quarter-finals", "QF 4", "2023-10-15T19:00", "1st Pool A", "2nd Pool B"),
               ("Semi-finals", "SF 1", "2023-10-20T19:00", "Winner QF 1", "Winner QF 2"), ("Semi-finals", "SF 2", "2023-10-21T19:00", "Winner QF 3", "Winner QF 4"),
               ("Bronze Final", "Bronze", "2023-10-27T19:00", "Loser SF 1", "Loser SF 2"), ("Final", "Final", "2023-10-28T19:00", "Winner SF 1", "Winner SF 2")]},
}


def season_of(day):
    """The tournament on in this edition (from two days before the start to the day after the end), or None."""
    for year, t in TOURNAMENTS.items():
        if t["start"] - timedelta(days=2) <= day <= t["end"]:
            return year
    return None


# ---- Pools ------------------------------------------------------------------------------------

def pools(data):
    """{pool letter: [row]} from ESPN's standings (each group is 'Pool A'...), each pool ranked by ESPN's own order (rank), which applies the head-to-head rule.
    A pool whose rows cannot be read is left out."""
    out = {}
    for g in (data or {}).get("children") or []:
        name = (g.get("name") or "").strip()
        if not name.startswith("Pool "):
            continue
        rows = rugbytables.rows_of({"children": [g]})
        if not rows:
            continue
        ranks = {e["team"]["displayName"]: int(float(next((s.get("value") or 0) for s in e.get("stats") or [] if s.get("name") == "rank") or 0))
                 for e in (g.get("standings") or {}).get("entries") or []}
        draws = {e["team"]["displayName"]: int(float(next((s.get("value") or 0) for s in e.get("stats") or [] if s.get("name") == "gamesDrawn") or 0))
                 for e in (g.get("standings") or {}).get("entries") or []}
        pf = {e["team"]["displayName"]: int(float(next((s.get("value") or 0) for s in e.get("stats") or [] if s.get("name") == "pointsFor") or 0))
              for e in (g.get("standings") or {}).get("entries") or []}
        for x in rows:
            x["d"], x["pf"] = draws.get(x["team"], 0), pf.get(x["team"], 0)
        if any(x["p"] for x in rows):           # before a game is played ESPN's order is alphabetical: our own order (points, difference) is the same then
            rows.sort(key=lambda x: (ranks.get(x["team"]) or 99, x["team"]))
        out[name[5:].strip()] = rows
    return out


def pool_done(rows, size):
    return len(rows) == size and all(x["p"] == size - 1 for x in rows)


COLS = "<table><colgroup>" + "".join(f'<col style="width:{w}%">' for w in (8, 37, 7, 7, 7, 7, 15, 12)) + "</colgroup>"
POOL_COLUMNS = [("#", True), ("Team", False), ("P", True), ("W", True), ("D", True), ("L", True), ("PD", True), ("Pts", True)]


def pool_html(letter, rows, through=2):
    """One pool's table; the places that go through straight away marked blue."""
    body = [[i, x["team"], x["p"], x["w"], x["d"], x["l"], f"{x['pd']:+d}" if x["pd"] else "0", x["pts"]] for i, x in enumerate(rows, 1)]
    played = any(x["p"] for x in rows)                   # before a ball is played nobody is 'through': no blue
    zones = ["blue" if played and i < through else None for i in range(len(rows))]
    return '<div class="rugbyt rwpool">' + r.title_row(r.table(f"Pool {letter}", POOL_COLUMNS, body, zones=zones)).replace("<table>", COLS, 1) + "</div>"


def thirds(by_pool):
    """The third-placed side of every pool, best first: points, then points difference, then points scored."""
    out = [{**rows[2], "pool": letter} for letter, rows in by_pool.items() if len(rows) >= 3]
    return sorted(out, key=lambda x: (-x["pts"], -x["pd"], -x["pf"], x["pool"]))


THIRD_COLS = "<table><colgroup>" + "".join(f'<col style="width:{w}%">' for w in (10, 14, 40, 10, 13, 13)) + "</colgroup>"


def thirds_html(by_pool, places):
    rows = thirds(by_pool)
    if not places or len(rows) < 2:
        return ""
    body = [[i, x["pool"], x["team"], x["p"], f"{x['pd']:+d}" if x["pd"] else "0", x["pts"]] for i, x in enumerate(rows, 1)]
    zones = ["blue" if i < places else None for i in range(len(rows))]
    html = r.title_row(r.table("Best third-placed teams", [("#", True), ("Pool", True), ("Team", False), ("P", True), ("PD", True), ("Pts", True)], body, zones=zones,
                               legend=[("blue", f"The best {places} go through to the round of 16")]))
    return '<div class="rugbyt rwthird">' + html.replace("<table>", THIRD_COLS, 1) + "</div>"


# ---- Knockouts --------------------------------------------------------------------------------

def _games(events):
    """ESPN scoreboard events -> [{"at", "home", "away", "hs", "as", "done"}]."""
    out = []
    for e in events or []:
        try:
            c = e["competitions"][0]
            side = {x["homeAway"]: x for x in c["competitors"]}
            done = e["status"]["type"]["name"] == "STATUS_FINAL"
            out.append({"id": e.get("id"), "at": datetime.fromisoformat(e["date"].replace("Z", "+00:00")), "home": side["home"]["team"]["displayName"], "away": side["away"]["team"]["displayName"],
                        "hs": int(float(side["home"].get("score") or 0)), "as": int(float(side["away"].get("score") or 0)), "done": done,
                        "winner": side["home"]["team"]["displayName"] if side["home"].get("winner") else (side["away"]["team"]["displayName"] if side["away"].get("winner") else None)})
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return out


def knockout_days(year, now):
    """The days ('20271023', by UTC) of the knockout games that have kicked off by now: the scoreboards to read."""
    return sorted({_t(at).strftime("%Y%m%d") for _, _, at, _, _ in TOURNAMENTS[year]["knockouts"] if _t(at) <= now})


def bracket(year, games, by_pool):
    """[(round, [slot])] with each slot {"id", "at", "one", "two", "score", "winner", "done", "known"}: the fixed schedule filled from ESPN's games (matched by kickoff
    within 40 minutes), from finished pools, and from earlier results. "known" is False while a side is still a placeholder ("1st Pool A")."""
    t = TOURNAMENTS[year]
    pool_place = {}
    for letter, rows in by_pool.items():
        if pool_done(rows, t["size"]):
            pool_place[f"1st Pool {letter}"], pool_place[f"2nd Pool {letter}"] = rows[0]["team"], rows[1]["team"]
    results, out, rounds = {}, [], {}
    for rnd, sid, at, a, b in t["knockouts"]:
        when = _t(at)
        g = next((x for x in games if abs((x["at"] - when).total_seconds()) <= 2400), None)

        def side(label):
            if label.startswith(("Winner ", "Loser ")):
                prev = results.get(label.split(" ", 1)[1])
                if prev and prev["winner"]:
                    return prev["winner"] if label.startswith("Winner ") else (prev["two"] if prev["winner"] == prev["one"] else prev["one"])
                return None
            return pool_place.get(label)
        one, two = side(a), side(b)
        slot = {"id": sid, "at": when, "one": one or a, "two": two or b, "score": "", "winner": None, "done": False, "known": bool(one and two)}
        if g and g["home"] and g["away"]:
            # ESPN's home side is not always the bracket's first side: keep our order when it is one of the two, else ESPN's
            flip = one is not None and one == g["away"]
            slot.update({"one": g["away"] if flip else g["home"], "two": g["home"] if flip else g["away"], "known": True})
            if g["done"]:
                s1, s2 = (g["as"], g["hs"]) if flip else (g["hs"], g["as"])
                slot.update({"score": f"{s1}–{s2}", "done": True, "winner": g["winner"], "event": g.get("id")})
        results[sid] = slot
        rounds.setdefault(rnd, []).append(slot)
    for rnd in dict.fromkeys(x[0] for x in t["knockouts"]):
        out.append((rnd, rounds[rnd]))
    return out


def _short_date(d):
    """'23 Oct' (D, 2026-11-30: the knockout rows have room for the month; the chess table's '24N' was too cramped a code here)."""
    return f"{d.day} {d.strftime('%b')}"


def _sgt_time(d):
    return d.astimezone(SGT).strftime("%-I:%M%p").lower().replace(":00", "")


KO_COLS = "<table><colgroup>" + "".join(f'<col style="width:{w}%">' for w in (15, 32, 16, 37)) + "</colgroup>"


# ---- The match box under a finished knockout (D, 2026-11-30): who scored and when ----------------------------------
# From ESPN's play list for the match (its core API: every try, conversion, penalty goal, drop goal and card with the minute and the player's id) and the match
# summary's rosters (id -> name, team). Grouped per side, then per player and kind in time order: "Try  Beauden Barrett 58'", "Pen  Handre Pollard 3' 13' 19' 34'".
KINDS = [("try", "Try"), ("penalty try", "Pen try"), ("conversion", "Con"), ("penalty goal", "Pen"), ("drop goal", "Drop")]
CARDS = {"yellow card": "yc", "red card": "rc"}


def match_detail(summary, plays):
    """{team name: [(label, player, [minutes], card class or '')]} from ESPN's match summary and play list; {} when they cannot be read."""
    import re
    names = {}
    for ro in (summary or {}).get("rosters") or []:
        team = ((ro.get("team") or {}).get("displayName")) or ""
        for p in ro.get("roster") or []:
            a = p.get("athlete") or {}
            names[str(a.get("id"))] = (a.get("displayName") or "", team)
    out = {}
    order = {k: i for i, (k, _) in enumerate(KINDS)}
    for it in (plays or {}).get("items") or []:
        kind = ((it.get("type") or {}).get("text") or "").lower().strip()
        if kind not in order and kind not in CARDS:
            continue
        ids = [re.search(r"athletes/(\d+)", (x.get("athlete") or {}).get("$ref", "")) for x in it.get("participants") or []]
        who = next((names.get(m.group(1)) for m in ids if m and m.group(1) in names), None)
        if not who:
            continue
        minute = ((it.get("clock") or {}).get("displayValue") or "").strip()
        label = dict(KINDS).get(kind) or ("Yellow" if kind == "yellow card" else "Red")
        rows = out.setdefault(who[1], [])
        row = next((x for x in rows if x[0] == label and x[1] == who[0]), None)
        if row:
            row[2].append(minute)
        else:
            rows.append([label, who[0], [minute], CARDS.get(kind, "")])
    rank = {lab: i for i, (_, lab) in enumerate(KINDS)}
    return {t: sorted(rows, key=lambda x: (rank.get(x[0], 9), x[0])) for t, rows in out.items()}


def detail_html(detail, one, two):
    """The box under a match row (D, 2026-11-30): each side's name, then its lines in two columns that run straight down: kind (grey) · player with his minutes (grey) after the name;
    a carded player in the card's colour. '' when ESPN gave nothing."""
    if not detail:
        return ""
    rows = ""
    for team in (one, two):
        lines = detail.get(team, [])
        if not lines:
            continue
        rows += f'<tr class="rwteam"><td colspan="2">{r.esc(team)}</td></tr>'
        rows += "".join(f'<tr><td class="rwk">{r.esc(lab)}</td><td><span class="{card}">{r.esc(who)}</span> <span class="rwm">{r.esc(" ".join(mins))}</span></td></tr>'
                        for lab, who, mins, card in lines)
    if not rows:
        return ""
    return (f'<tr class="rwbox"><td colspan="4"><div class="rwdet"><table><colgroup><col style="width:17%"><col style="width:83%"></colgroup>'
            f'<tbody>{rows}</tbody></table></div></td></tr>')


def bracket_html(rounds, now, details=None):
    """One table per round: date · side · score · side, names aligned towards the score. Played games bright with the winner and score gold; the next game to be
    played bright with its SGT time in the score column; the rest faded."""
    upcoming = sorted((s for _, ss in rounds for s in ss if not s["done"]), key=lambda s: s["at"])
    nxt = upcoming[0]["id"] if upcoming else None
    out = ""
    for rnd, slots in rounds:
        rows = ""
        for s in slots:
            local = s["at"].astimezone(SGT)
            cls = "" if s["done"] or s["id"] == nxt else ' class="rwfade"'
            if s["done"]:
                w1, w2 = ' class="rwwin"' if s["winner"] == s["one"] else "", ' class="rwwin"' if s["winner"] == s["two"] else ""
                mid = f'<td class="rwsc">{r.esc(s["score"])}</td>'
            else:
                w1 = w2 = "" if s["known"] else ' class="rwtbc"'
                mid = f'<td class="rwtime">{r.esc(_sgt_time(s["at"]))}</td>'
            rows += (f'<tr{cls}><td class="rwd">{_short_date(local)}</td><td class="rwl"><span{w1}>{r.esc(s["one"])}</span></td>{mid}'
                     f'<td class="rwr"><span{w2}>{r.esc(s["two"])}</span></td></tr>')
            if s["done"] and details and s.get("event"):
                try:
                    rows += detail_html(details(s["event"]), s["one"], s["two"])
                except Exception:                      # the box is extra: a match without one keeps its row
                    pass
        out += f'<div class="rwko"><div class="table-wrap">{KO_COLS}<thead><tr><th class="tt" colspan="4">{r.esc(rnd)}</th></tr></thead><tbody>{rows}</tbody></table></div></div>'
    return out


# ---- The block --------------------------------------------------------------------------------

def block(year, standings, events, now, played_pools=(), force_all=False, details=None):
    """The tournament's tables for this morning (html): the pools that played (`played_pools`, letters; all of them with force_all), the third-placed table with
    them once every pool has played, and the knockouts from the last round of pool games on. '' when there is nothing to show."""
    t = TOURNAMENTS[year]
    by_pool = pools(standings)
    games = _games(events)
    html = ""
    shown = [p for p in t["pools"] if p in by_pool and (force_all or p in played_pools)]
    for p in shown:
        html += pool_html(p, by_pool[p])
    if shown and t["thirds"] and len(by_pool) == len(t["pools"]) and all(any(x["p"] for x in rows) for rows in by_pool.values()):
        html += thirds_html(by_pool, t["thirds"])
    last_round = any(any(x["p"] >= t["size"] - 1 for x in rows) for rows in by_pool.values())
    first_ko = _t(t["knockouts"][0][2])
    if force_all or last_round or now >= first_ko - timedelta(days=7):
        ko = bracket(year, games, by_pool)
        html += f'<p class="subhead">Knockouts</p>{bracket_html(ko, now, details)}'
    return f'<div class="rwc">{html}</div>' if html else ""


def missing_pools(year, standings):
    """The pools ESPN does not list yet (on 30 Nov 2026 its 2027 standings had Pools A to D only): named in the health check during the tournament."""
    have = pools(standings)
    return [p for p in TOURNAMENTS[year]["pools"] if p not in have]
