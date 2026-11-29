"""NHL, once a week (D, 2026-11-23: stats only): the season's leaders in one table built like the NBA League Leaders table.
Skaters: goals, assists, points. Goalies: wins, save percentage, shutouts. Top five each, from ESPN's qualified players; each stat's leader in gold.
Saturday's edition (the quietest day: Sunday and Monday are heavy, Friday has the NBA leaders, Thursday the MLB round-up, Wednesday the NFL tables).

The weekly standings (D, 2026-11-30) come with the leaders: one table per conference in the NHL's own playoff format, which is the playoff picture as well.
The top three of each division, then the wild-card race (everyone else in the conference, by the conference order): the first two wild cards are in, a line
marks the cut. The order is ESPN's conference seed, which already applies the NHL's tiebreaks."""
from kickoff import render as r

WEEKDAY = 5
LEADER_STATS = [("Goals", "skaters", "offensive.goals", "int"), ("Assists", "skaters", "offensive.assists", "int"), ("Points", "skaters", "offensive.points", "int"),
                ("Goalie wins", "goalies", "general.wins", "int"), ("Save percentage", "goalies", "defensive.savePct", "pct"), ("Shutouts", "goalies", "defensive.shutouts", "int")]


def fmt(value, kind):
    """A save percentage the way the NHL prints it, '.934'; a count as a whole number."""
    if kind == "pct":
        v = value / 100 if value > 1 else value
        return f"{v:.3f}".lstrip("0")
    return str(int(round(value)))


def leaders_html(by_stat):
    """by_stat: {label: [{"name", "team", "value"}]}. One table: a gold sub-row per stat, then # · player · team · value; '' when ESPN gave nothing."""
    rows = ""
    for label, _, _, kind in LEADER_STATS:
        top = by_stat.get(label) or []
        if not top:
            continue
        rows += f'<tr class="grp"><td colspan="4">{r.esc(label)}</td></tr>'
        gold = ' class="p1"'
        rows += "".join(f'<tr{gold if i == 1 else ""}><td class="n">{i}</td><td>{r.esc(x["name"])}</td><td>{r.esc(x["team"])}</td><td class="n">{fmt(x["value"], kind)}</td></tr>'
                        for i, x in enumerate(top, 1))
    if not rows:
        return ""
    return (f'<div class="pts f1 nba lead nhl"><div class="table-wrap"><table><colgroup><col style="width:10%"><col style="width:56%"><col style="width:16%"><col style="width:18%"></colgroup>'
            f'<thead><tr><th class="tt" colspan="4">NHL Leaders</th></tr></thead><tbody>{rows}</tbody></table></div></div>')


CODE_FIX = {"NJ": "NJD", "TB": "TBL", "SJ": "SJS", "LA": "LAK"}   # ESPN's two-letter codes made three, the way the NHL writes them
DIVISIONS = {"Atlantic Division": "Atlantic", "Metropolitan Division": "Metropolitan", "Central Division": "Central", "Pacific Division": "Pacific"}
WILD_CARDS = 2


def _num(e, name):
    v = next((x for x in e.get("stats") or [] if x.get("name") == name), None)
    return int(float(v["value"])) if v and v.get("value") is not None else None


def picture(data):
    """[(conference name, [(division short name, [row])], [wild-card row])] in the NHL's playoff format; each row {"team", "gp", "w", "l", "otl", "pts"}.
    [] when the feed is not the two conferences of two divisions each, or a side cannot be read: no table rather than a wrong one."""
    out = []
    confs = (data or {}).get("children") or []
    if len(confs) != 2:
        return []
    for conf in confs:
        divs = conf.get("children") or []
        if len(divs) != 2:
            return []
        rows = []
        for d in divs:
            for e in (d.get("standings") or {}).get("entries") or []:
                vals = {k: _num(e, k) for k in ("playoffSeed", "gamesPlayed", "wins", "losses", "otLosses", "points")}
                if None in vals.values():
                    return []
                abbr = (e.get("team") or {}).get("abbreviation") or ""
                rows.append({"div": DIVISIONS.get(d.get("name"), d.get("name", "")), "team": CODE_FIX.get(abbr, abbr), "name": (e.get("team") or {}).get("displayName") or abbr, "seed": vals["playoffSeed"], "gp": vals["gamesPlayed"],
                             "w": vals["wins"], "l": vals["losses"], "otl": vals["otLosses"], "pts": vals["points"]})
        rows.sort(key=lambda x: x["seed"])
        tops = [(DIVISIONS.get(d.get("name"), d.get("name", "")), [x for x in rows if x["div"] == DIVISIONS.get(d.get("name"), d.get("name", ""))][:3]) for d in divs]
        top_teams = {x["team"] for _, t in tops for x in t}
        out.append((conf.get("name", ""), tops, [x for x in rows if x["team"] not in top_teams]))
    return out


ONE_LINE = 17      # a team name up to this many letters fits the Team column at 360px on one line; a longer one goes city above, nickname below (D, 2026-11-30)


def team_cell(name):
    """The team's full name (D, 2026-11-30: full names in the standings, to learn the teams): one line when short, else city above and nickname below, never
    broken inside a city ('Tampa Bay') or a nickname ('Blue Jackets')."""
    if len(name) <= ONE_LINE:
        return r.esc(name).replace(" ", "\u00a0")          # never broken by the browser ('Toronto Maple / Leafs')
    city, nick = r.split_name(name)
    return f"{r.esc(city)}<br>{r.esc(nick)}"


def standings_html(data):
    """Two tables, Eastern and Western Conference: # · Team · GP · W · L · OTL · PTS, a gold sub-row per division (its top three) and 'Wild Card' (the rest, the cut
    line after the second). '' when the feed cannot be read."""
    pic = picture(data)
    if not pic:
        return ""
    cols = "".join(f'<col style="width:{w}%">' for w in (7, 50, 8, 8, 8, 10, 9))
    out = ""
    for conf, tops, wild in pic:
        rows = ""
        for label, group in tops + [("Wild Card", wild)]:
            rows += f'<tr class="grp"><td colspan="7">{r.esc(label)}</td></tr>'
            for i, x in enumerate(group, 1):
                cut = ' class="nhcut"' if label == "Wild Card" and i == WILD_CARDS and len(group) > WILD_CARDS else ""
                rows += (f'<tr{cut}><td class="n">{i}</td><td class="nhteam">{team_cell(x["name"])}</td><td class="n">{x["gp"]}</td><td class="n">{x["w"]}</td><td class="n">{x["l"]}</td>'
                         f'<td class="n">{x["otl"]}</td><td class="n nhpts">{x["pts"]}</td></tr>')
        out += (f'<div class="pts f1 nba lead nhl nhst"><div class="table-wrap"><table><colgroup>{cols}</colgroup><thead><tr><th class="tt" colspan="7">{r.esc(conf)}</th></tr>'
                f'<tr><th colspan="7" class="nhsub">Top three in each division and two wild cards reach the playoffs</th></tr>'
                f'<tr><th class="n">#</th><th class="nhteam">Team</th><th class="n">GP</th><th class="n">W</th><th class="n">L</th><th class="n">OTL</th><th class="n">PTS</th></tr></thead>'
                f'<tbody>{rows}</tbody></table></div></div>')
    return out


def run(now, day, st, source, force=False):
    """{"html", "state", "stats"}: the table on Saturdays, nothing on other days. A stat that fails is left out; no stat at all counts as a failure."""
    if (day.weekday() != WEEKDAY or not (day.month >= 10 or day.month <= 6)) and not force:        # the season runs October to June
        return {"html": "", "state": st or {}, "stats": {}}
    by_stat, failed = {}, 0
    for label, category, sort, _ in LEADER_STATS:
        try:
            by_stat[label] = source.leaders(category, sort)
        except Exception:
            failed += 1
    table = ""
    try:                                                     # the standings are on their own: a feed that fails leaves the leaders
        table = standings_html(source.standings())
    except Exception:
        pass
    if failed == len(LEADER_STATS) and not table:
        raise RuntimeError("no NHL leaders")
    return {"html": leaders_html(by_stat) + (f'<h3>Standings</h3>{table}' if table else ""), "state": st or {}, "stats": {"failed": failed, "calls": getattr(source, "calls", 0), "standings": bool(table)}}
