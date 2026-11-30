"""Rugby tables (D, 2026-11-08): the Six Nations, The Rugby Championship and the Nations Championship, shown under their results on a morning one of their games was played.

From ESPN's free standings feed (the same family as the other sports). The Nations Championship (the July and November windows from 2026) is two pools of six: ESPN lists all
twelve sides in one list, so they are split here, the Six Nations sides as the Northern pool and the others as the Southern. Columns fit a 360px phone: # Team P W L PD Pts,
the same table style as the football tables. A table that cannot be read is left out, never guessed."""
from kickoff import render as r

TABLES = {"180659": "Six Nations", "244293": "The Rugby Championship", "17567": "Nations Championship"}
NORTH = {"England", "France", "Ireland", "Italy", "Scotland", "Wales"}
COLUMNS = [("#", True), ("Team", False), ("P", True), ("W", True), ("L", True), ("PD", True), ("Pts", True)]


def rows_of(data):
    """[{"team", "p", "w", "l", "pd", "pts", "rank"}] for every side in the feed's groups, in the feed's order. [] when it has none."""
    out = []
    for group in (data or {}).get("children") or []:
        for e in (group.get("standings") or {}).get("entries") or []:
            v = {x.get("name"): x.get("displayValue") for x in e.get("stats") or []}
            try:
                out.append({"team": e["team"]["displayName"], "p": int(v["gamesPlayed"]), "w": int(v["gamesWon"]), "l": int(v["gamesLost"]),
                            "pd": int(float(v["pointsDifference"])), "pts": int(v["points"]), "bp": int(v.get("bonusPoints") or 0)})
            except (KeyError, TypeError, ValueError):
                return []                                  # one side we cannot read: no table rather than a wrong one
    return out


def ranked(rows):
    """By points, then points difference, then name: the order a table is read in (ESPN's own rank is per pool)."""
    return sorted(rows, key=lambda x: (-x["pts"], -x["pd"], x["team"]))


# Column widths (D, 2026-11-15: # narrow on the left, Team wide enough for 'South Africa'). Set on the table itself: with a fixed layout the browser reads
# widths from the first row, and that row is the title spanning every column, so widths in the stylesheet split the columns evenly.
COLS = "<table><colgroup>" + "".join(f'<col style="width:{w}%">' for w in (8, 40, 8, 8, 8, 16, 12)) + "</colgroup>"


POOL_GAMES = 6        # the Nations Championship: each side plays the six of the other pool, then the finals weekend (1st v 1st is the final)


def final_line(league, data, results):
    """The Nations Championship final (D, 2026-11-30: France won it and the page showed a plain result). ESPN does not mark the final, so: once every side has
    played its six pool games (the finals weekend is not in the table), a game between the two pool leaders is the final.
    results: the morning's lines, 'France 40–34 South Africa (Nations Championship)'. Returns 'Rugby: France beat South Africa 40–34 to win the Nations Championship' or None."""
    if league != "17567":
        return None
    rows = rows_of(data)
    if len(rows) < 4 or any(x["p"] != POOL_GAMES for x in rows):
        return None
    north = ranked([x for x in rows if x["team"] in NORTH])
    south = ranked([x for x in rows if x["team"] not in NORTH])
    if not north or not south:
        return None
    leaders = {north[0]["team"], south[0]["team"]}
    import re
    for t in results:
        m = re.match(r"(.+?) (\d+)–(\d+) (.+?) \(Nations Championship\)$", t)
        if not m or {m.group(1), m.group(4)} != leaders:
            continue
        a, x, y, b = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        if x == y:
            return None                                    # a draw decided some other way: leave it to the plain result
        w, l, hi, lo = (a, b, x, y) if x > y else (b, a, y, x)
        return f"Rugby: {w} beat {l} {hi}–{lo} to win the Nations Championship"
    return None


def table_html(league, data):
    """The table(s) of one competition, or '' when there is none yet (a season not started) or it cannot be read."""
    rows = [x for x in rows_of(data) if x["p"] > 0]
    if not rows:
        return ""
    name = TABLES.get(league, "Table")
    pools = [(f"{name}: Northern pool", [x for x in rows if x["team"] in NORTH]), (f"{name}: Southern pool", [x for x in rows if x["team"] not in NORTH])] \
        if league == "17567" else [(name, rows)]
    out = ""
    for caption, pool in pools:
        if not pool:
            continue
        body = [[i, x["team"], x["p"], x["w"], x["l"], f"{x['pd']:+d}", x["pts"]] for i, x in enumerate(ranked(pool), 1)]
        out += r.title_row(r.table(caption, COLUMNS, body)).replace("<table>", COLS, 1)
    return f'<div class="rugbyt">{out}</div>'
