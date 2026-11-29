"""Cricket World Cup tournament mode (D, 2026-11-30): a World Cup's results sit under their own header ("World Cup", "T20 World Cup"), then the tables of the
groups that played this morning, then the knockouts.

- **Group tables** from ESPN's own standings (the match summary's "standings", which works from GitHub): every stage is a group there ("Group A", "Super Eights,
  Group 1", "Super 7"); a side that played this morning brings the table of the latest stage it is in that has begun. Columns as the league tables
  (# Team P W L NR Pts NRR); a side ESPN marks as qualified is blue.
- **The best fourth-placed side** (2027: the top three of each group of six and the better of the two fourths reach the Super 7): a two-row table, points then net
  run rate, the better one blue, shown with the group tables.
- **The knockouts** from the morning a side first plays its last group-stage game to the final: one table per round, date · side · result · side, the structure
  fixed in this file from the official schedule ("1st Super 7" v "4th Super 7"), filled from ESPN's games on those days; unplayed games faded, the next one bright
  with its SGT time; the winner gold.
The 2027 format (ICC, July 2026): a Super Series of the three lowest seeds (round 1), two groups of six (round 2), the Super 7 (round 3), semi-finals 1 v 4 and
2 v 3, the final. The T20 World Cup 2026 is kept for the demo and the tests."""
from datetime import date, datetime, timedelta, timezone

from kickoff import render as r

SGT = timezone(timedelta(hours=8))


def _t(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


TOURNAMENTS = {
    "2027": {"label": "World Cup", "series": None, "start": date(2027, 10, 2), "end": date(2027, 11, 22), "best_fourth": ("Group A", "Group B"),
             "knockouts": [("Semi-finals", "SF 1", "2027-11-17T08:00", "1st Super 7", "4th Super 7"), ("Semi-finals", "SF 2", "2027-11-18T08:00", "2nd Super 7", "3rd Super 7"),
                           ("Final", "Final", "2027-11-21T08:00", "Winner SF 1", "Winner SF 2")]},
    "t20-2026": {"label": "T20 World Cup", "series": "8604", "start": date(2026, 2, 7), "end": date(2026, 3, 9), "best_fourth": None,
                 "knockouts": [("Semi-finals", "SF 1", "2026-03-04T13:30", "1st Super 8 Group 1", "2nd Super 8 Group 2"),
                               ("Semi-finals", "SF 2", "2026-03-05T13:30", "1st Super 8 Group 2", "2nd Super 8 Group 1"),
                               ("Final", "Final", "2026-03-08T13:30", "Winner SF 1", "Winner SF 2")]},
}


def tournament_of(label, day):
    """The tournament key whose label matches and whose dates hold `day`, or None."""
    for key, t in TOURNAMENTS.items():
        if t["label"] == label and t["start"] - timedelta(days=1) <= day <= t["end"]:
            return key
    return None


# ---- Groups -----------------------------------------------------------------------------------

def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def groups(standings):
    """[(group name, [row])] in ESPN's order (the latest stage first); each row {"pos", "team", "name", "p", "w", "l", "t", "nr", "pts", "nrr", "q"}. A group
    with a row that does not add up is left out."""
    out = []
    for g in (standings or {}).get("children") or []:
        rows = []
        for e in (g.get("standings") or {}).get("entries") or []:
            v = {x.get("name") or x.get("abbreviation"): x.get("displayValue") for x in e.get("stats") or []}
            t = e.get("team") or {}
            row = {"pos": _int(v.get("rank")), "team": t.get("abbreviation") or t.get("displayName") or "", "name": t.get("displayName") or "",
                   "p": _int(v.get("matchesPlayed")), "w": _int(v.get("matchesWon")), "l": _int(v.get("matchesLost")), "t": _int(v.get("matchesTied")) or 0,
                   "nr": _int(v.get("noresult")) or 0, "pts": _int(v.get("matchPoints")), "nrr": _float(v.get("netrr")), "q": (v.get("qualified") or "").upper() == "Y"}
            if None in (row["pos"], row["p"], row["w"], row["l"], row["pts"]) or row["p"] != row["w"] + row["l"] + row["t"] + row["nr"]:
                rows = []
                break
            rows.append(row)
        if rows:
            out.append(((g.get("name") or "").strip() or "Table", sorted(rows, key=lambda x: x["pos"])))
    return out


def groups_for(all_groups, teams):
    """The groups to show for the sides that played: for each side, the first group in ESPN's order (the latest stage) that has it and in which it has played,
    else the first that has it. Each group once, in ESPN's order."""
    want = []
    for team in teams:
        mine = [g for g in all_groups if any(team in (x["name"], x["team"]) for x in g[1])]
        played = [g for g in mine if any(team in (x["name"], x["team"]) and x["p"] for x in g[1])]
        pick = (played or mine or [None])[0]
        if pick and pick[0] not in want:
            want.append(pick[0])
    return [g for g in all_groups if g[0] in want]


def group_html(name, rows):
    ties = any(x["t"] for x in rows)
    columns = [("#", True), ("Team", False), ("P", True), ("W", True), ("L", True)] + ([("T", True)] if ties else []) + [("NR", True), ("Pts", True), ("NRR", True)]
    body = [[x["pos"], x["team"], x["p"], x["w"], x["l"]] + ([x["t"]] if ties else []) + [x["nr"], x["pts"], f"{x['nrr']:+.3f}" if x["nrr"] is not None else ""] for x in rows]
    zones = ["blue" if x["q"] else None for x in rows]
    return f'<div class="pts">{r.title_row(r.table(name, columns, body, zones=zones))}</div>'


def best_fourth_html(all_groups, names):
    """The two fourth-placed sides of the named groups, points then net run rate; the better one blue. '' until both groups have a fourth with a game played."""
    fourths = []
    for gname, rows in all_groups:
        if gname in names and len(rows) >= 4:
            fourths.append({**rows[3], "group": gname.replace("Group ", "")})
    if len(fourths) != 2 or not all(x["p"] for x in fourths):
        return ""
    fourths.sort(key=lambda x: (-x["pts"], -(x["nrr"] or -99)))
    body = [[x["group"], x["team"], x["p"], x["pts"], f"{x['nrr']:+.3f}" if x["nrr"] is not None else ""] for x in fourths]
    return '<div class="pts">' + r.title_row(r.table("Best fourth-placed side", [("Group", True), ("Team", False), ("P", True), ("Pts", True), ("NRR", True)], body,
                                                     zones=["blue", None], legend=[("blue", "The better fourth joins the Super 7")])) + "</div>"


# ---- Knockouts --------------------------------------------------------------------------------

def games(events):
    """ESPN series scoreboard events -> [{"at", "one", "two", "winner", "result", "done"}]."""
    out = []
    for e in events or []:
        try:
            c = e["competitions"][0]
            sides = [x["team"]["displayName"] for x in c["competitors"]]
            winner = next((x["team"]["displayName"] for x in c["competitors"] if str(x.get("winner")).lower() == "true"), None)
            summary = (c.get("status") or {}).get("summary") or e.get("status", {}).get("type", {}).get("detail") or ""
            out.append({"at": datetime.fromisoformat(e["date"].replace("Z", "+00:00")), "one": sides[0], "two": sides[1], "winner": winner,
                        "result": summary, "done": bool(winner) or "no result" in summary.lower() or "tied" in summary.lower()})
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return out


def _margin(result):
    """'New Zealand won by 9 wkts (43b rem)' -> '9 wkts'; 'India won by 96 runs' -> '96 runs'; otherwise the result as it is ('No result')."""
    if " won by " in result:
        return result.split(" won by ", 1)[1].split(" (")[0].replace("wickets", "wkts").replace("wicket", "wkt")
    return result


def knockout_days(key, now):
    return sorted({_t(at).strftime("%Y%m%d") for _, _, at, _, _ in TOURNAMENTS[key]["knockouts"] if _t(at) <= now})


def bracket(key, found, by_group):
    """[(round, [slot])], each slot {"id", "at", "one", "two", "winner", "margin", "done", "known"}: the fixed schedule, filled from ESPN's games (kickoff within
    three hours) and from earlier knockout results."""
    t = TOURNAMENTS[key]
    results, rounds = {}, {}
    for rnd, sid, at, a, b in t["knockouts"]:
        when = _t(at)
        g = next((x for x in found if abs((x["at"] - when).total_seconds()) <= 3 * 3600), None)

        def side(label):
            if label.startswith("Winner "):
                prev = results.get(label[7:])
                return prev["winner"] if prev else None
            return None
        one, two = side(a), side(b)
        slot = {"id": sid, "at": when, "one": one or a, "two": two or b, "winner": None, "margin": "", "done": False, "known": bool(one and two)}
        if g:
            flip = one is not None and one == g["two"]
            slot.update({"one": g["two"] if flip else g["one"], "two": g["one"] if flip else g["two"], "known": True})
            if g["done"]:
                slot.update({"done": True, "winner": g["winner"], "margin": _margin(g["result"])})
                if g["winner"] == slot["two"]:            # a result reads winner first: 'India · 96 runs · New Zealand' (House Style 14)
                    slot["one"], slot["two"] = slot["two"], slot["one"]
        results[sid] = slot
        rounds.setdefault(rnd, []).append(slot)
    return [(rnd, rounds[rnd]) for rnd in dict.fromkeys(x[0] for x in t["knockouts"])]


KO_COLS = "<table><colgroup>" + "".join(f'<col style="width:{w}%">' for w in (11, 33, 23, 33)) + "</colgroup>"


def bracket_html(rounds):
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
                mid = f'<td class="rwsc cwm">{r.esc(s["margin"])}</td>'
            else:
                w1 = w2 = "" if s["known"] else ' class="rwtbc"'
                mid = f'<td class="rwtime">{r.esc(local.strftime("%-I:%M%p").lower().replace(":00", ""))}</td>'
            rows += (f'<tr{cls}><td class="rwd">{local.day:02d}{local.strftime("%b")[0]}</td><td class="rwl"><span{w1}>{r.esc(r_name(s["one"]))}</span></td>{mid}'
                     f'<td class="rwr"><span{w2}>{r.esc(r_name(s["two"]))}</span></td></tr>')
        out += f'<div class="rwko"><div class="table-wrap">{KO_COLS}<thead><tr><th class="tt" colspan="4">{r.esc(rnd)}</th></tr></thead><tbody>{rows}</tbody></table></div></div>'
    return out


def r_name(name):
    from kickoff.cricket import wname
    return wname(name)


# ---- The block --------------------------------------------------------------------------------

def block(key, standings, teams_today, events, now, force_all=False):
    """The tables under a World Cup's results this morning: the groups of the sides that played, the best-fourth table (2027), the knockouts once the last
    group-stage round is under way. '' when there is nothing to show."""
    t = TOURNAMENTS[key]
    all_groups = groups(standings)
    shown = all_groups if force_all else groups_for(all_groups, teams_today)
    html = "".join(group_html(n, rows) for n, rows in shown)
    if t["best_fourth"] and (force_all or any(n in t["best_fourth"] for n, _ in shown)):
        html += best_fourth_html(all_groups, t["best_fourth"])
    first_ko = _t(t["knockouts"][0][2])
    late = now >= first_ko - timedelta(days=5)
    if force_all or late:
        html += f'<p class="subhead">Knockouts</p>{bracket_html(bracket(key, games(events), all_groups))}'
    return html


def tournament_fn(feed_standings, series_on):
    """tournament_fn for cricket.run. feed_standings(match) -> ESPN's raw standings (the match summary's); series_on(series id, 'YYYYMMDD') -> that day's
    scoreboard events of the series. The knockout games are read only on knockout days already begun."""
    def go(label, matches, now):
        day = (now + timedelta(hours=8)).date()
        key = tournament_of(label.replace("Women's ", ""), day) if not label.startswith("Women's ") else None
        if not key or not matches:
            return ""
        standings = feed_standings(matches[0])
        series = TOURNAMENTS[key]["series"] or matches[0].get("series")
        events = []
        for d in knockout_days(key, now):
            try:
                events += series_on(series, d) or []
            except Exception:
                pass
        teams = [t for m in matches for t in m.get("teams") or []]
        return block(key, standings, teams, events, now)
    return go
