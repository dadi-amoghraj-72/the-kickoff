"""Turns each sport's finished games into story candidates for The Big Stuff (kickoff/bigstuff.py): plain dicts, scored by kickoff/importance.py.

A story: {"sport", "comp", "text", "score", "mine", "stage", "first"?, "promote"?, "why"}.
A performance: {"kind": "perf", "sport", "text", "score" (0-100 on one scale for every sport), "mine"}.

Each sport's run() calls its converter on the games it has already read, so The Big Stuff and the sport's own section always agree and nothing is fetched twice."""
import re

from kickoff import champions, clubs, importance, overview
from kickoff import cricket as cricket_mod
from kickoff import tennis as tennis_mod

DASH = "–"
ARSENAL_IDS = {"359", "19973"}                      # Arsenal and Arsenal Women (ESPN team ids)
MY_FOOTBALL = ARSENAL_IDS
MY_NFL = {"JAX", "BUF"}                             # the NFL teams D follows (Steelers out, Bills in: D, 6 Dec 2026)
LAD = "19"                                           # the Dodgers' ESPN team id: D's team in the MLB postseason only
KOHLI = re.compile(r"\bkohli\b", re.I)
MINE_CRICKET = re.compile(r"^(india|sunrisers hyderabad|royal challengers (bangalore|bengaluru))$", re.I)    # India men, Sunrisers, Royal Challengers (Kohli's team)
KNOCKOUT_WORDS = re.compile(r"\b(qualifier|eliminator|semi-?final|quarter-?final|play-?off|super (over|four|eight))\b", re.I)


def story(sport, comp, text, score, mine=False, stage="regular", **extra):
    return {"kind": "result", "sport": sport, "comp": comp, "text": text, "score": score, "mine": mine, "stage": stage, **extra}


def perf(sport, text, score, mine=False):
    return {"kind": "perf", "sport": sport, "text": text, "score": round(min(score, 100), 1), "mine": mine}


# ---- Football ---------------------------------------------------------------------------------

def football_stage(comp, m):
    slug = m.get("stage", "")
    if m.get("intl"):                                    # an international: two top-20 sides meeting is a big night (D, 2026-11-22)
        return "top" if m.get("big_intl") else "regular"
    if comp in ("Champions League", "UEFA Champions League"):
        return ("final" if slug == "final" else "knockout") if slug in champions.KNOCKOUT_STAGES else "top"        # a league-phase night is a big competition moment
    if comp == "FA Cup":
        return "final" if slug == "final" else "regular"
    if comp == "League Cup":
        return "final" if slug == "final" else "knockout" if slug in ("quarterfinals", "semifinals") else "regular"
    return "regular"


def winner_first(m):
    """'Galatasaray 4–2 Lille' for an away win (the winner first, with his score first, as every summary line reads; D, 2026-11-05), 'Arsenal 2–1 Brentford' for a home win and 'Bayern Munich 2–2 Arsenal'
    (home first) for a draw."""
    h, a, hs, as_ = m["home"]["name"], m["away"]["name"], m["home_score"], m["away_score"]
    return f"{a} {as_}{DASH}{hs} {h}" if as_ > hs else f"{h} {hs}{DASH}{as_} {a}"


def _minute(g):
    try:
        return int(str(g.get("minute")).split("+")[0].replace("'", ""))
    except ValueError:
        return 0


def late_equaliser(m):
    """True when a draw was made level by a goal in the 90th minute or later (Man Utd 4-4 Aston Villa, 9 Nov 2026: Dorgu in the 96th minute)."""
    if m.get("home_score") is None or m.get("home_score") != m.get("away_score") or not m.get("goals"):
        return False
    last = max(m["goals"], key=_minute)
    return _minute(last) >= 90


def level_from_behind(m):
    """True when a draw came back from two goals down."""
    if m.get("home_score") != m.get("away_score"):
        return False
    score = {"home": 0, "away": 0}
    for g in sorted(m.get("goals") or [], key=_minute):
        if g.get("side") in score:
            score[g["side"]] += 1
            if abs(score["home"] - score["away"]) >= 2:
                return True
    return False


def late_winner(m):
    """True when the match was won (not drawn) by a goal in the 90th minute or later that made it a one-goal game or gave the lead: a stoppage-time winner."""
    hs, as_ = m.get("home_score"), m.get("away_score")
    if hs is None or as_ is None or hs == as_ or abs(hs - as_) > 1:
        return False
    win_side = "home" if hs > as_ else "away"
    goals = [g for g in (m.get("goals") or []) if g.get("side") == win_side]
    last = max((g for g in goals), key=lambda g: g.get("minute") or 0, default=None)
    try:
        minute = int(str(last.get("minute")).split("+")[0].replace("'", "")) if last else 0
    except ValueError:
        minute = 0
    return minute >= 90


# D, 2026-11-22: 'Troyes 3-1 Le Havre' in the headlines on a quiet night is fine, with the context: the league's country, outside England.
COUNTRY = {"La Liga": "Spain", "Ligue 1": "France", "Serie A": "Italy", "Bundesliga": "Germany"}
EUROPE_LEAGUES = ("La Liga", "Serie A", "Bundesliga", "Ligue 1")
TOP = 6                  # D, 2026-11-30: in these leagues a big club's win only counts against a top-6 side; a draw or a defeat always counts


def with_country(comp):
    return f"{comp} ({COUNTRY[comp]})" if comp in COUNTRY else comp


def europe_counts(m, rank_of):
    """A La Liga, Serie A, Bundesliga or Ligue 1 game is a Key Overnight Score only when one of the listed clubs played and either the other side is in the
    top 6 of the table or the listed club did not win (D, 2026-11-30: "even if it's Barcelona playing, unless it's one of the top 5 or 6, or they draw or lose").
    rank_of: {team id: table position}; an unknown position never counts as top 6."""
    ids = [str(m["home"].get("id")), str(m["away"].get("id"))]
    hs, as_ = m["home_score"], m["away_score"]
    for i, (me, other) in enumerate(((ids[0], ids[1]), (ids[1], ids[0]))):
        if not clubs.is_listed(me):
            continue
        mine_, theirs = (hs, as_) if i == 0 else (as_, hs)
        if mine_ <= theirs or 0 < (rank_of.get(other) or 99) <= TOP:
            return True
    return False


def football(comps, weekday, ranks=None):
    """comps: [(competition name, [match dicts from espn.parse_match])]. Finished matches only. Arsenal's (men and women) is flagged "first".
    ranks: {competition name: {team id: table position}}, for the four European leagues' rule (europe_counts)."""
    out = []
    for comp, matches in comps:
        for m in matches:
            if not m.get("completed", True):
                continue
            if comp in EUROPE_LEAGUES and ranks is not None and not europe_counts(m, ranks.get(comp) or {}):
                continue
            ids = [str(m["home"].get("id")), str(m["away"].get("id"))]
            d = overview.drama(m)
            mine = any(i in MY_FOOTBALL for i in ids)
            big = [clubs.is_listed(i) or i in MY_FOOTBALL for i in ids]
            listed = any(clubs.is_listed(i) for i in ids)
            cares = any(big)                                    # excitement only counts for the clubs D cares about (D, 2026-11-09)
            draw_back = level_from_behind(m)
            bonus = min(0.5 * d["margin"] + 0.3 * d["total_goals"] + (1 if d["comeback"] or draw_back else 0), 4)
            expected = (m.get("verdict") == "favourite_won" and (m.get("fav_pct") or 0) >= importance.EXPECTED)
            wow = cares and not expected and (d["margin"] >= 5 or ((d["comeback"] or draw_back) and d["total_goals"] >= 5))
            drama = cares and (late_winner(m) or late_equaliser(m))
            stage = football_stage(comp, m)
            label = with_country(comp.replace('UEFA ', ''))
            text = f"{label}: {winner_first(m)}"
            sc = importance.story_score("football", stage, mine, listed, margin_bonus=bonus, wow=wow, weekday=weekday, drama=drama)
            loser = None if m["home_score"] == m["away_score"] else (1 if m["home_score"] > m["away_score"] else 0)
            if loser is not None and big[loser] and not big[1 - loser]:                     # a big club beaten by a club outside the 17
                sc += importance.UPSET_FAVOURITE if m.get("upset") else importance.UPSET
            if all(clubs.is_listed(i) for i in ids):
                sc += importance.BIG_MEETING
            e = story("football", label, text, round(sc, 2), mine, stage)
            if stage == "top" and not cares and comp in ("Champions League", "UEFA Champions League"):
                e["plain"] = True                               # a Champions League league-phase game with no listed club: below a followed team or a listed club on a light day (queue 2, 18 Dec 2026)
            if "359" in ids:
                e["first"] = 1                                  # Arsenal first, Arsenal Women right after (D, 2026-11-09)
            elif mine:
                e["first"] = 2
            out.append(e)
    return out


def football_perf(comp, performers_list):
    """performers_list: kickoff.performers.best output ({"id", "text", "score"}): one scale for all sports (x6: a hat-trick is about 100)."""
    return [perf("football", x.get("star") or x["text"], x["score"] * 6) for x in performers_list]


# ---- NBA ---------------------------------------------------------------------------------------

def nba(games, mine_teams, weekday, key_teams=None, followed=()):
    """games: nba.parse_game dicts (final ones are used). mine_teams: codes of the teams with a tracked player on them. Every playoff and play-in game counts.
    key_teams: when given, a plain regular-season game (not an NBA Cup game) is a story only when one of these teams played (D, 2026-11-30: the Lakers, Spurs,
    76ers and each conference's leader; every playoff, play-in and NBA Cup game still counts). followed: the teams D follows; their games are always
    candidates and are marked "followed" (on a light day they clear the bar: bigstuff.select; 12 Dec 2026: the Cavaliers' 139-89 loss was left out)."""
    out = []
    for g in games:
        if g["status"] != "final":
            continue
        a, h = g["away"], g["home"]
        win, lose = (a, h) if a["score"] > h["score"] else (h, a)
        margin = abs(a["score"] - h["score"])
        if g["phase"] == "playoffs":
            stage = "final" if "finals" in (g.get("headline") or "").lower() and "conf" not in (g.get("headline") or "").lower() and "east" not in (g.get("headline") or "").lower() \
                and "west" not in (g.get("headline") or "").lower() else "playoff"
        elif g["phase"] == "playin" or g.get("cup") in ("Quarterfinals", "Semifinals"):
            stage = "knockout"
        elif g.get("cup") == "Championship":
            stage = "final"
        else:
            stage = "regular"
        if key_teams is not None and stage == "regular" and not g.get("cup") and not ({a["abbr"], h["abbr"]} & (set(key_teams) | set(followed))):
            continue
        mine = a["abbr"] in mine_teams or h["abbr"] in mine_teams
        text = f"NBA: {win['name']} {win['score']}{DASH}{lose['score']} {lose['name']}" + (" (OT)" if g.get("ot") else "")
        if g.get("series"):
            text += f" · {g['series']}"
        wow = margin >= 35
        bonus = (0.5 if g.get("ot") else 0) + (0.05 * max(margin - 20, 0))
        drama = bool(g.get("clutch")) or (bool(g.get("ot")) and margin <= 3) or margin <= 1             # a game-winner in the last seconds, a close overtime, a one-point game
        out.append(story("nba", "NBA", text, importance.story_score("nba", stage, mine, margin_bonus=bonus, wow=wow, weekday=weekday, drama=drama), mine, stage,
                         **({"followed": True} if {a["abbr"], h["abbr"]} & set(followed) else {})))
    return out


def nba_perf(rows):
    """rows: [(text, weight)] or [(text, weight, milestone)]: the day's tracked-or-standout lines with nba.weight (about 70 for a monster night). A milestone (40 points,
    a triple-double) always makes Stars Of The Night, like a century."""
    return [{**perf("nba", row[0], row[1], len(row) > 3 and bool(row[3])), **({"milestone": True} if len(row) > 2 and row[2] else {})} for row in rows]


# ---- NFL ---------------------------------------------------------------------------------------

def nfl(games, season_type, week, weekday):
    out = []
    for g in games:
        if g["status"] != "final":
            continue
        a, h = g["away"], g["home"]
        win, lose = (a, h) if a["score"] > h["score"] else (h, a)
        margin = abs(a["score"] - h["score"])
        stage = ("final" if week == 5 else "playoff") if season_type == 3 else "regular"
        mine = a["abbr"] in MY_NFL or h["abbr"] in MY_NFL
        text = f"NFL: {win['name']} {win['score']}{DASH}{lose['score']} {lose['name']}" + (" (OT)" if g.get("ot") else "")
        bonus = (0.5 if g.get("ot") else 0) + min(0.1 * margin, 2)
        out.append({**story("nfl", "NFL", text, importance.story_score("nfl", stage, mine, margin_bonus=bonus, wow=margin >= 35, weekday=weekday), mine, stage),
                    **({"primetime": True} if g.get("date") and nfl_slot(g)[1] == "night" else {})})
    return out


def nfl_slot(g):
    from kickoff import nfl as nfl_mod
    return nfl_mod.slot(g)


# ---- MLB ---------------------------------------------------------------------------------------

def mlb(games, weekday):
    """Postseason games all count (the World Series is a final); the Dodgers are D's team in the postseason only."""
    out = []
    for g in games:
        if g["status"] != "final":
            continue
        a, h = g["away"], g["home"]
        win, lose = (a, h) if a["score"] > h["score"] else (h, a)
        post = g["phase"] == "post"
        stage = ("final" if "world series" in (g.get("headline") or "").lower() else "playoff") if post else "regular"
        mine = post and LAD in (a["id"], h["id"])
        extra = f" ({g['innings']})" if g.get("innings", 0) > 9 else ""
        text = f"MLB: {win['name']} {win['score']}{DASH}{lose['score']} {lose['name']}{extra}" + (f" · {g['headline']}" if post and g.get("headline") else "")
        out.append(story("mlb", "MLB", text, importance.story_score("mlb", stage, mine, margin_bonus=0.5 if extra else 0, wow=g.get("innings", 0) >= 13, weekday=weekday), mine, stage))
    return out


# ---- Cricket -----------------------------------------------------------------------------------

def is_mine_cricket(m):
    """India men, Sunrisers Hyderabad or Royal Challengers: women's sides ('India Women') do not count as D's teams."""
    teams = m.get("teams") or []
    if m.get("class", {}).get("women"):
        return False
    return any(MINE_CRICKET.match(t.strip()) for t in teams)


def kohli_innings(entry):
    """[(runs, balls, not out)] for every innings of Virat Kohli in a saved scorecard entry (cricket.slim_card), else []."""
    out = []
    for inn in (entry or {}).get("innings") or []:
        for b in inn.get("batting") or []:
            if KOHLI.search(b.get("name", "")):
                out.append((b.get("r") or 0, b.get("b") or 0, "not out" in (b.get("out") or "").lower() or b.get("mark") == "*"))
    return out


# A bowling haul as the runs it is worth for the Stars (D, 2026-11-08): five wickets are a hundred in any format; each wicket after that is worth more the
# shorter the game, because the bowler had fewer overs (4 in a T20, 10 in an ODI). The figure then scores like a century; fewer runs conceded breaks a tie.
HAUL_RUNS = {"t20": {5: 100, 6: 150, 7: 200, 8: 250}, "odi": {5: 100, 6: 125, 7: 150, 8: 200}, "test": {5: 100, 6: 115, 7: 130, 8: 150}}


def haul_runs(wickets, fmt):
    table = HAUL_RUNS.get(fmt or "test", HAUL_RUNS["test"])
    return table[min(max(wickets, 5), 8)]


def kohli_perf(runs):
    """His innings on the 0-100 Performance of the Day scale: 30 plus 0.9 a run plus 15 because he is D's favourite player. A duck stays under the bar; 28 runs clears it."""
    return 30 + 0.9 * runs + 15


KOHLI_HEADLINE = 50          # a fifty or more: below that his score is only in the cricket section, under his match


def kohli_text(innings):
    return ", ".join(f"Virat Kohli {r}{'*' if n else ''} ({b})" for r, b, n in innings)


def test_now(m):
    """Where a Test in progress stands, in words (D, 2026-12-01: the key score was four innings of numbers): the innings being played and the state,
    'India 150/1 chasing 418, need 268 more' or 'New Zealand 307/5, lead by 417'. Falls back to every innings when the state cannot be read."""
    inns = m.get("score") or []
    last = re.sub(r" \([\d.]+\)$", "", cricket_mod.wname(cricket_mod.innings_line(inns[-1], m.get("teams") or []))) if inns else ""
    status = (m.get("status") or "").strip()
    need = re.match(r"(.+?) (?:require|need) (\d+) runs?", status)
    try:
        runs = int(inns[-1].get("r", 0)) if inns else 0
    except (TypeError, ValueError):
        runs = 0
    if need and last.startswith(need.group(1)):
        return f"{last} chasing {runs + int(need.group(2))}, need {need.group(2)} more"
    state = re.match(r"(.+?) (lead|trail) by (\d+) runs?", status)
    if state and last.startswith(state.group(1)):
        return f"{last}, {state.group(2)} by {state.group(3)}"
    return ", ".join(cricket_mod.wname(cricket_mod.innings_line(x, m.get("teams") or [])) for x in inns)


def test_draw(m):
    """How a drawn Test ended, in words, when the side batting last was chasing (D, 2026-12-02: 'Match drawn' alone was the key score):
    'India 150/1 chasing 418'. '' when it cannot be read."""
    inns = m.get("score") or []
    teams = m.get("teams") or []
    if len(inns) != 4:
        return ""
    try:
        last = cricket_mod.team_of(inns[-1].get("inning", ""), teams)
        own = sum(int(x.get("r", 0)) for x in inns[:3] if cricket_mod.team_of(x.get("inning", ""), teams) == last)
        other = sum(int(x.get("r", 0)) for x in inns[:3] if cricket_mod.team_of(x.get("inning", ""), teams) != last)
    except (TypeError, ValueError):
        return ""
    line = re.sub(r" \([\d.]+\)$", "", cricket_mod.wname(cricket_mod.innings_line(inns[-1], teams)))
    return f"{line} chasing {other - own + 1}" if last and other > own else ""


def cricket(picked, cards, weekday, reported=(), changed=None, now=None):
    """picked: cricket.pick output (ended matches are results; every match with a scorecard can give milestones). cards: {match id: saved scorecard entry}. A match with Virat Kohli in it gets
    his figures on its line and his own score bonus; a Kohli innings is also a Star Of The Night candidate.
    Milestones (D, 2026-11-05) come from live matches too, so a day-one Test century is news the same morning, once: a hundred and then 150, 200, 250, 300 each get one announcement;
    five wickets and ten in a match once; a T20 quick innings once. `reported`: the keys already announced. Key Overnight Scores are team scores (D, 2026-11-06): a finished match's result,
    and for a Test in progress its team scores and day, on the mornings its score moved (`changed`: the ids; None means every one); the individual performances are the Stars (short team codes).
    Returns (stories, performances, the new keys)."""
    reported, new_keys = set(reported), set()
    out, perfs = [], []
    for m in picked:
        ended = bool(m.get("matchEnded"))
        teams, rest = cricket_mod.title(m)
        label = (m.get("class") or {}).get("label", "")
        mine = is_mine_cricket(m)
        k = [x for x in kohli_innings(cards.get(m["id"])) if x[0] >= KOHLI_HEADLINE]       # his score reaches the headlines and Stars only when it is a real innings (D, 2026-11-08)
        name = m.get("name", "")
        stage = "final" if re.search(r"\bfinal\b", name, re.I) and not re.search(r"semi|quarter", name, re.I) else "knockout" if KNOCKOUT_WORDS.search(name) else "regular"
        if ended:
            result = cricket_mod.short_result(m.get("status"))
            is_test = m.get("matchType") == "test"
            number = cricket_mod.heading(m)[1] if is_test else ""
            draw = test_draw(m) if is_test and re.search(r"\bdrawn?\b", result or "", re.I) else ""
            text = f"Cricket: {teams}" + (f" \u00b7 {number}" if number else "") + (f" ({label}{' final' if stage == 'final' else ''})" if label and label != "International" else (" (final)" if stage == "final" else "")) + (f", {result}" if result else "") + (f", {draw}" if draw else "") + (f" \u00b7 {kohli_text(k)}" if k else "")
            sc = importance.story_score("cricket", stage, mine, kohli=bool(k), weekday=weekday)
            if is_test and (m.get("class") or {}).get("kind") == "international":
                sc = max(sc, importance.TEST_RESULT)             # a Test the edition followed for five days ends with a key score, draw or win (D, 2026-11-10)
            out.append(story("cricket", label or "Cricket", text, sc, mine or bool(k), stage, kohli=bool(k)))
        card_standouts = (cards.get(m["id"]) or {}).get("standouts", [])
        if not ended and m.get("matchType") == "test" and m.get("score") and (changed is None or m["id"] in changed):
            day = cricket_mod.day_of(m, cards.get(m["id"]), now)
            where = cricket_mod.test_state(m, day)
            out.append(story("cricket", label or "Cricket", f"Cricket: {teams}" + (f" \u00b7 {where}" if where else "") + f": {test_now(m)}", 6, mine, "regular"))
        if ended:
            for r_, b_, n_ in k:
                mine_k = next((o for o in card_standouts if o["kind"] in ("kohli", "century") and cricket_mod.KOHLI.search(o["name"]) and o["runs"] == r_), None)
                perfs.append(perf("cricket", cricket_mod.standout_text(mine_k, short=True) if mine_k else f"Virat Kohli {r_}{'*' if n_ else ''} ({b_} balls) in {teams}", kohli_perf(r_), True))
        is_test = m.get("matchType") == "test"
        bonus = 10 if mine else 0
        for o in card_standouts:
            if ended and cricket_mod.KOHLI.search(o.get("name", "")):          # his own innings is the Kohli performance above
                continue
            kind, who = o["kind"], o["name"]
            if kind == "century":
                steps = [s_ for s_ in cricket_mod.LADDER if o["runs"] >= s_]
                top = steps[-1]
                key = f"{m['id']}|{who}|bat{top}"
                if key in reported:
                    continue
                new_keys.update(f"{m['id']}|{who}|bat{s_}" for s_ in steps)
                score = min(100, 85 + 0.3 * (o["runs"] - 100) + bonus + (8 if top >= 150 else 0))
                part = o.get("today") is not None and o["today"] < o["runs"]
                if part:                                         # D, 2026-11-22: 43 runs of a 136 are not a star night; judged on the day's runs like Kohli's, never forced in
                    p = perf("cricket", cricket_mod.standout_text(o, short=True), 30 + 0.9 * o["today"], False)
                else:
                    p = {**perf("cricket", cricket_mod.standout_text(o, short=True), score, mine), "milestone": True}
            elif kind == "five-for":
                key = f"{m['id']}|{who}|5w"
                if key in reported or f"{m['id']}|{who}|10w" in reported:
                    continue
                new_keys.add(key)
                eq = haul_runs(o["wickets"], m.get("matchType"))
                p = {**perf("cricket", cricket_mod.standout_text(o, short=True), min(100, 85 + 0.3 * (eq - 100) + (8 if eq >= 150 else 0) + bonus) - 0.01 * o.get("runs_conceded", 0), mine), "milestone": True}
            elif kind == "ten-for":
                key = f"{m['id']}|{who}|10w"
                if key in reported:
                    continue
                new_keys.update({key, f"{m['id']}|{who}|5w"})
                p = {**perf("cricket", cricket_mod.standout_text(o, short=True), 92 + bonus, mine), "milestone": True}
            elif kind == "quick innings":                       # D, 2026-11-30: a T20 30+ at 180+; 85 off 32 is near the top of the Stars
                key = f"{m['id']}|{who}|qi{o['runs']}"
                if key in reported:
                    continue
                new_keys.add(key)
                sc = cricket_mod.quick_score(o["runs"], o["balls"])
                p = perf("cricket", cricket_mod.standout_text(o, short=True), min(100, sc + bonus), mine)
                if sc >= 85:                                    # an innings like that always makes the Stars, like a century
                    p = {**p, "milestone": True}
            else:
                continue
            perfs.append({**p, "match": m["id"], "disc": "bowl" if kind in ("five-for", "ten-for") else "bat"})
    return out, perfs, new_keys


# ---- F1 and tennis ------------------------------------------------------------------------------

def f1_pole(poles):
    """poles: [(race name, driver's full name, constructor, pole lap)] for each qualifying shown this morning: 'On pole · Lando Norris · Brazilian Grand Prix · 1:27.470',
    'On pole' in gold (D, 2026-11-08). A Key Overnight Scores line that can make the headlines, ranked below a race win, without promoting the F1 section."""
    out = []
    for p in poles:                                        # (race, driver, team) or (race, driver, team, pole lap)
        name, d, c, t = (list(p) + [""])[:4]
        out.append(story("f1", "F1", "F1: On pole \u00b7 " + " \u00b7 ".join(x for x in (d, name, t) if x), importance.story_score("f1", "top"), False, "top"))   # D, 2026-11-08
    return out


def f1(races):
    """races: [(race name, winner's full name, constructor)] for each Grand Prix whose race result was shown this morning. Always a headline (D): promoted to its own section."""
    return [story("f1", "F1", f"F1: {w} wins the {name}" + (f" for {c}" if c else ""), importance.story_score("f1", "final"), False, "final", promote="f1") for name, w, c in races]


def tennis(slams, matches):
    """slams: tennis.run's list ({"name", "stage", "major"}); matches: [(slam name, tennis.parse_match dict)] shown this morning. Quarter-finals and later only (D)."""
    out = []
    late = {"QF": "quarter-final", "SF": "semi-final", "F": "final"}
    for name, m in matches:
        if m["stage"] not in late:
            continue
        sets = tennis_mod.score(m, tb=False)
        text = f"Tennis: {m['winner']['short']} beat {m['loser']['short']}" + (f" {sets}" if sets else "") + f" in the {name} {late[m['stage']]}"
        stage = "final" if m["stage"] == "F" else "knockout"
        out.append(story("tennis", name, text, importance.story_score("tennis", stage), False, stage, promote="tennis"))
    if not out and any(s.get("major") for s in slams):
        s = next(s for s in slams if s.get("major"))
        out.append(story("tennis", s["name"], f"Tennis: {s['name']} is in the {late.get(s['stage'], 'last eight')} stage", importance.story_score("tennis", "knockout"), False, "knockout", promote="tennis"))
    return out


# ---- News and injuries for The Big Stuff (collected by the football section) ----------------------

NEWS_RANK = {"manager_sacked": 0, "manager_appointed": 0, "manager_news": 0, "milestone": 0.5, "transfer_confirmed": 1, "injury": 2, "transfer_rumour": 3}


STRONG_NEWS = re.compile(r"\b(sack|appoint|confirm|named|unveil|head coach|new manager|signs?|agree|complete)", re.I)    # an item nobody has judged (Claude off) needs words like these ...
LIVE_BLOG = re.compile(r"\b(live|as it happened|minute-by-minute)\b|\bv\b", re.I)                                         # ... and must not be a live blog or a match preview


GOSSIP = re.compile(r"\bgossip\b|\breportedly\b|\brumou?r|\btarget for\b|\binterest(?:ed)? in\b|\bmonitoring\b|\bconsidering a move\b", re.I)


def football_news(shown):
    """Football's Biggest News: records and milestones only (Kane's caps record), the one football news with no section of its own. Team news, transfers and managers
    stay in Arsenal's Team News and Transfers And Managers, not repeated above (D, 2026-11-21). Never a rumour or the gossip column. [{"text", "link", "source"}]."""
    from kickoff import news as news_mod
    ranked = sorted((i for i in shown if i["kind"] == "milestone" and not news_mod.is_renewal(i)), key=lambda i: (i.get("club") != "Arsenal", NEWS_RANK.get(i["kind"], 9), i["published"]))
    return [{"text": "Football: " + (i["summary"] or i["headline"]), "link": i["link"], "source": i["source"]} for i in ranked
            if i["kind"] != "transfer_rumour" and not GOSSIP.search(f"{i.get('summary') or ''} {i['headline']}")          # confirmed news only: no rumour, no gossip column (D, 2026-11-10);
            and (i["summary"] or STRONG_NEWS.search(i["headline"]) and not LIVE_BLOG.search(i["headline"]))]               # Arsenal's rumours stay in the Arsenal section, labelled


def short_name(name, web_name=None):
    """The name a fan knows (D, 2026-11-22: 'Igor Thiago Nascimento Rodrigues' was FPL's legal name): the first name and FPL's short name ('Ezri Konsa' from
    'Ezri Konsa Ngoyo' and 'Konsa'); the short name alone when it already has the first name or is a single name ('Gabriel')."""
    first = (name or "").split()[0] if name else ""
    if not web_name:
        return name
    if not first or web_name == first or web_name.startswith(first):
        return web_name
    if name.lower().endswith(" " + web_name.lower()):      # 'Mac Allister' from 'Alexis Mac Allister' (6 Dec: surname only in Major Injuries)
        return f"{first} {name[-len(web_name):]}"
    return web_name if " " in web_name else f"{first} {web_name}"


def hurt_in_game(pairs):
    """[(player, opponent)] Arsenal took off injured: 'David Raya (ARS): came off injured v Newcastle United' (D, 2026-11-22). The first lines of Major Injuries."""
    return [{"text": f"{who} (ARS): came off injured" + (f" v {opp}" if opp else "")} for who, opp in pairs]


def football_injuries(items):
    """Major injuries: key players out or suspended (Arsenal's first). [{"text"}]. 'Igor Thiago (BRE): suspended until 5 Dec', the status said once."""
    from kickoff import injuries as inj_
    keep = [i for i in items if i["kind"] in ("out", "suspended") and (i["team"] in inj_.LISTED_PL or i.get("listed"))]   # the 17 listed clubs only (D, 2026-11-30: Boscagli of Brighton)
    keep.sort(key=lambda i: (i["team"] != "ARS", i["name"]))
    out = []
    for i in keep:
        word, detail = ("suspended" if i["kind"] == "suspended" else "out"), (i.get("detail") or "").strip()
        tail = (detail[:1].lower() + detail[1:]) if detail.lower().startswith(word) else (f"{word}, {detail}" if detail else word)
        if i.get("league"):                                  # a red card: "sent off v Como, misses the next game"
            tail = detail[:1].lower() + detail[1:]
        out.append({"text": f"{short_name(i['name'], i.get('web_name'))} ({i['team']}): {tail}"})
    return out
