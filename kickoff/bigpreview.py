"""Arsenal's big games (queue item 4; D said yes, 11 Dec 2026): a short block in the Arsenal section on the morning of the game (the edition whose day, 7am to 7am
in Singapore, has the kick-off). Big: a league game against a side in the top six or a rival (kickoff/clubs.py, kickoff/rivals.py), or a Champions League knockout.
Both sides' place and points and last five results come from code; Claude writes one sentence on what is at stake, checked like every note. No sentence without it."""
import json
from datetime import datetime, time, timedelta, timezone

from kickoff import focus, notes, record, rivals, settings
from kickoff import render as r
from kickoff.clubs import is_big6

LEAGUE, CUP = "eng.1", "uefa.champions"
LENGTH = "one sentence, at most 30 words"
SCHEMA = {"type": "object", "properties": {"sentence": {"type": "string"}}, "required": ["sentence"], "additionalProperties": False}
SYSTEM = """You write one sentence for The Kickoff, a daily sports digest: what is at stake in Arsenal's game today.
Use ONLY the facts supplied: the two places, points, the gap and the last five results. Plain British English, one sentence, at most 30 words.
The places, points and form are printed just above your sentence: do not list them again; say what they mean (the gap, who is in form, who is not).
No predictions, no arithmetic of your own (never say what the gap would become), no history, no hype, and do not say a team will climb, drop or stay."""


def _utc(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)


def is_big(g, table):
    """g: an upcoming game (espn.parse_schedule_event). table: the Premier League rows."""
    opp = g["away"] if g["home"]["id"] == focus.ARSENAL["id"] else g["home"]
    if g["league"] == CUP:
        return 2 <= _utc(g["kickoff"]).month <= 6          # the league phase ends in January; everything after it is a knockout
    if g["league"] != LEAGUE:
        return False
    rank = next((x["rank"] for x in table or [] if x["id"] == opp["id"]), 99)
    return rank <= 6 or is_big6(opp["id"]) or bool(rivals.rivalry(g["home"]["name"], g["away"]["name"]))


def pick(upcoming, table, day, now):
    """The big game that kicks off before the next edition (7am tomorrow in Singapore), or None."""
    end = datetime.combine(day + timedelta(days=1), time(7), tzinfo=focus.SGT)
    return next((g for g in upcoming if not g["completed"] and now < _utc(g["kickoff"]) < end and is_big(g, table)), None)


def last_five(games, team_id, before):
    """['W 2–1 at Fulham', ...], the newest first: competitive games in every competition."""
    out = []
    for g in games:
        if not g["completed"] or g["kickoff"] >= before or focus.NOT_COMPETITIVE.search(g["competition"]):
            continue
        home = g["home"]["id"] == team_id
        a, b = (g["home_score"], g["away_score"]) if home else (g["away_score"], g["home_score"])
        out.append(f"{focus.result_for(g, team_id)} {a}\u2013{b} {'v' if home else 'at'} {(g['away'] if home else g['home'])['name']}")
    return out[-5:][::-1]


def _place(row):
    n = row["rank"]
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}, {row['points']} points"


def facts(g, table, games_of):
    """What the block prints and what Claude may use."""
    rows = {x["id"]: x for x in table or []} if g["league"] == LEAGUE else {}
    sides = [{"team": t["name"], "place": _place(rows[t["id"]]) if t["id"] in rows else "", "last_five": last_five(games_of.get(t["id"]) or [], t["id"], g["kickoff"])}
             for t in (g["home"], g["away"])]
    out = {"length": LENGTH, "competition": focus.short_name(g["competition"]), "game": f"{g['home']['name']} v {g['away']['name']}", "kick_off": focus.when_short(g["kickoff"]),
           "sides": sides}
    if len([1 for t in (g["home"], g["away"]) if t["id"] in rows]) == 2:
        a, b = sorted((rows[g["home"]["id"]], rows[g["away"]["id"]]), key=lambda x: x["rank"])
        gap = a["points"] - b["points"]
        out["gap"] = f"{a['team']} are {gap} point{'' if gap == 1 else 's'} ahead of {b['team']}" if gap else f"{a['team']} and {b['team']} are level on points"
    return out


def check_piece(text, f, ctx=None):
    """Problems in the sentence. Pure (replay)."""
    return notes.check_note(text, f) + (["a result to come is not in the facts: say how things stand"] if "would" in text.lower().split() else [])


def sentence(client, f):
    """(text or '', usage): two tries, then none."""
    from kickoff.morning import tidy
    usage, prompt = {"input": 0, "output": 0}, json.dumps(f, ensure_ascii=False)
    for _ in range(2 if client else 0):
        obj, u = notes.call_json(client, SYSTEM, SCHEMA, prompt, model=settings.CLAUDE_MODEL)
        usage = {k: usage[k] + (u or {}).get(k, 0) for k in usage}
        text = tidy((obj or {}).get("sentence") or "")
        bad = check_piece(text, f) if text else ["no reply"]
        if text:
            record.add("bigpreview", text, f, {}, bad)
        if not bad:
            return text, usage
        prompt = json.dumps(f, ensure_ascii=False) + "\n\nYour last answer was rejected by the fact checker: " + "; ".join(bad) + ". Write it again."
    return "", usage


def html(f, text=""):
    rows = "".join(f'<li><strong>{r.esc(s["team"])}</strong>{" · " + r.esc(s["place"]) if s["place"] else ""}'
                   + (f'<br><span class="muted">Last five, latest first: {" ".join(x[0] for x in s["last_five"])}<br>Latest: {r.esc(s["last_five"][0])}</span>'       # five full results were a ragged wall at 360px
                    if s["last_five"] else "") + "</li>" for s in f["sides"])
    return (f'<h3>Big Game</h3><p><strong>{r.esc(f["game"])}</strong><br>{r.esc(f["kick_off"])} · {r.esc(f["competition"])}</p>'
            f'<ul class="standouts bd">{rows}</ul>' + (f"<p>{r.esc(text)}</p>" if text else ""))


def build(day, now, table, client=None, get_games=None):
    """(html, usage): ('', no usage) on a day without a big game. Raises SourceError when the fixtures cannot be read."""
    from kickoff.sources import espn
    get_games = get_games or espn.get_team_games
    none = {"input": 0, "output": 0}
    g = pick(get_games(focus.ARSENAL["id"], LEAGUE, upcoming=True, today=day), table, day, now)
    if not g:
        return "", none
    games_of = {}
    for t in (g["home"], g["away"]):
        try:
            games_of[t["id"]] = get_games(t["id"], LEAGUE if g["league"] == LEAGUE or t["id"] == focus.ARSENAL["id"] else CUP, today=day)
        except espn.SourceError:
            pass                                              # that side is shown without its last five
    f = facts(g, table, games_of)
    text, usage = sentence(client, f)
    return html(f, text), usage
