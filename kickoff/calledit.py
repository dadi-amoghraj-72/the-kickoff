"""Our Picks (D, 6 Dec 2026; was Called It?): an Underdog Pick every day and a Rivalry Pick on a derby day, scored the next morning from ESPN's result
for that game id, with a season record for each.

Underdog Pick  the underdog is set by code, never by Claude: the side with the worse record (NBA, NFL: win share; football: points a game). Only games
               with a clear favourite count. Claude chooses which underdog has the best chance and says why in one sentence, checked against the facts.
Rivalry Pick   a game between a pair in kickoff/rivals.py: Claude calls the winner (or a draw in football).
State: {"picks": [{"id", "path", "kind", "game", "pick", "date"}], "underdog": [right, wrong], "rivalry": [right, wrong], "season": "2026-27"}."""
import re
from datetime import date, datetime, timedelta, timezone

from kickoff import notes, record, rivals, settings
from kickoff import render as r
from kickoff.http import get_json

SITE = "https://site.api.espn.com/apis/site/v2/sports"
PATHS = [("soccer/eng.1", "Premier League"), ("soccer/esp.1", "La Liga"), ("soccer/ita.1", "Serie A"), ("soccer/ger.1", "Bundesliga"),
         ("soccer/fra.1", "Ligue 1"), ("basketball/nba", "NBA"), ("football/nfl", "NFL")]
CLEAR = {"soccer": 0.4, "other": 0.10}        # a clear favourite: 0.4 points a game better (football), 10 points of win share better (NBA, NFL)
UNDERDOG_SYS = ("Each line is a game today with a clear favourite and an underdog (set by their records). Choose the ONE underdog with the best real chance "
                "of winning and say why in one sentence of at most 25 words, using only what the line says (records, home or away). The favourite is clearly better: never call the gap small or close; say what gives the underdog a chance. Return the line's number.")
UNDERDOG_SCHEMA = {"type": "object", "properties": {"n": {"type": "integer"}, "why": {"type": "string"}}, "required": ["n", "why"], "additionalProperties": False}
RIVALRY_SYS = ("This is a great rivalry played today. From the records given, call the result: the winner's name exactly as listed, or 'Draw' for a football game.")
RIVALRY_SCHEMA = {"type": "object", "properties": {"winner": {"type": "string"}}, "required": ["winner"], "additionalProperties": False}


def season_of(day):
    """'2026-27': the season runs August to July."""
    y = day.year if day.month >= 8 else day.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def _utc(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def strength(summary, path):
    """Win share (NBA, NFL: '17-5' -> 0.77) or points a game (football: '9-3-1' W-D-L -> 2.31); None when unreadable."""
    try:
        n = [int(x) for x in (summary or "").split("-")]
    except ValueError:
        return None
    if path.startswith("soccer") and len(n) == 3 and sum(n):
        return (3 * n[0] + n[1]) / sum(n)
    if not path.startswith("soccer") and len(n) >= 2 and sum(n[:2]):
        return n[0] / sum(n[:2])
    return None


def candidates(now, fetch=get_json, hours=24):
    """Games starting in the next `hours`: [{"id", "path", "sport", "home", "away", "when", "records"}]."""
    out = []
    for path, sport in PATHS:
        for d in {(now + timedelta(hours=h)).strftime("%Y%m%d") for h in (0, 12, 24, hours)}:
            try:
                data = fetch(f"{SITE}/{path}/scoreboard", {"dates": d})
            except Exception:
                continue
            for e in data.get("events", []):
                c = e["competitions"][0]
                if (c.get("status") or e.get("status") or {}).get("type", {}).get("state") != "pre":
                    continue
                when = _utc(e["date"])
                if not (now <= when <= now + timedelta(hours=hours)):
                    continue
                side = {x["homeAway"]: x for x in c["competitors"]}
                rec = lambda x: next((y.get("summary") for y in x.get("records") or [] if y.get("type") in ("total", "ytd") or y.get("name") in ("overall", "All Splits")), "")  # noqa: E731
                out.append({"id": e["id"], "path": path, "sport": sport, "home": side["home"]["team"]["displayName"], "away": side["away"]["team"]["displayName"],
                            "when": when, "records": {side[s]["team"]["displayName"]: rec(side[s]) for s in ("home", "away")}, "neutral": bool(c.get("neutralSite"))})
    return sorted({x["id"]: x for x in out}.values(), key=lambda x: x["when"])


def underdog_of(c):
    """(underdog, favourite) when the game has a clear favourite, else None."""
    s = {t: strength(c["records"].get(t), c["path"]) for t in (c["home"], c["away"])}
    if None in s.values():
        return None
    dog, fav = sorted(s, key=lambda t: s[t])
    return (dog, fav) if s[fav] - s[dog] >= CLEAR["soccer" if c["path"].startswith("soccer") else "other"] else None


def outcome(pick, fetch=get_json):
    """True (right), False (wrong) or None (not finished or unknown), from ESPN's summary of that game."""
    try:
        data = fetch(f"{SITE}/{pick['path']}/summary", {"event": pick["id"]})
        c = data["header"]["competitions"][0]
    except Exception:
        return None
    if not (c.get("status") or {}).get("type", {}).get("completed"):
        return None
    sides = c.get("competitors") or []
    winner = next((x["team"]["displayName"] for x in sides if x.get("winner")), None)
    if winner is None:
        scores = [x.get("score") for x in sides]
        winner = "Draw" if len(scores) == 2 and scores[0] == scores[1] else None
    return None if winner is None else winner == pick["pick"]


def line_of(c):
    """'NBA: Spurs (20-5) at Celtics (16-8)'; on a neutral ground 'v' and 'at a neutral ground', so no home edge is claimed (10 Dec 2026: the NBA Cup final)."""
    a, h = (f"{t} ({c['records'].get(t) or 'no record'})" for t in (c["away"], c["home"]))
    return f"{c['sport']}: {a} v {h}, at a neutral ground" if c.get("neutral") else f"{c['sport']}: {a} at {h}"


SPLIT_RECORD = re.compile(r"\b\d+-\d+(?:-\d+)?\)?\s+(?:at home|away|on the road)\b|\b(?:home|away|road)\s+record\b", re.I)


def check_piece(why, facts, ctx=None):
    """Problems in the Underdog Pick's reason: only the names and numbers of the listed games. Pure (replay).
    The records are season records, never home or away ones (12 Dec 2026: 'Dortmund being clearly better at 8-3-1 at home'; 8-3-1 is their season)."""
    problems = [x for x in notes.check_note(why, facts) if not x.startswith('"record"')]   # the records are this piece's facts (refused 3 times, 7-11 Dec)
    if SPLIT_RECORD.search(why):
        problems.append("the records are whole-season records, not home or away records: say 'at home' apart from the record")
    return problems


def choose(client, cands):
    """[{"id", "path", "kind", "game", "pick", "why"}]: the Underdog Pick and, on a derby day, the Rivalry Pick. [] without a client."""
    if client is None or not cands:
        return []
    from kickoff.morning import tidy                        # here, not at the top: morning imports this module
    out = []
    dogs = [(c, underdog_of(c)) for c in cands if underdog_of(c)][:15]
    if dogs:
        listing = "\n".join(f"{i}. {line_of(c)}; underdog: {d[0]}" for i, (c, d) in enumerate(dogs, 1))
        for _ in range(2):
            obj, _u = notes.call_json(client, UNDERDOG_SYS, UNDERDOG_SCHEMA, listing, model=settings.CLAUDE_MODEL)
            n = (obj or {}).get("n", 0)
            if 1 <= n <= len(dogs):
                c, (dog, fav) = dogs[n - 1]
                why = tidy(obj.get("why") or "")            # 1 Jan 2027: "... faces it away.}" was printed
                bad = check_piece(why, {"text": listing}) if why else ["no reason given"]
                if why:
                    record.add("underdog", why, {"text": listing}, {}, bad)
                if bad and _ < 1:
                    listing += f"\n(Your last reason broke a rule: {'; '.join(bad)}. Use only the records and home or away.)"
                    continue
                out.append({"id": c["id"], "path": c["path"], "kind": "underdog", "game": f"{c['away']} at {c['home']}", "pick": dog, "fav": fav,
                            "why": "" if bad else why, **({"why_refused": f"{why} -> {'; '.join(bad)}"} if bad else {})})   # never silent (the morning check reads it)
                break
    for c in cands:
        name = rivals.rivalry(c["home"], c["away"])
        if not name:
            continue
        obj, _u = notes.call_json(client, RIVALRY_SYS, RIVALRY_SCHEMA, f"{name}: {line_of(c)}", model=settings.CLAUDE_MODEL)
        ok = {c["home"], c["away"]} | ({"Draw"} if c["path"].startswith("soccer") else set())
        if (obj or {}).get("winner") in ok:
            out.append({"id": c["id"], "path": c["path"], "kind": "rivalry", "game": f"{name}, {c['away']} at {c['home']}", "pick": obj["winner"]})
        break                                                     # one rivalry a day
    return out


def _said(p):
    if p["kind"] == "underdog":
        return f"{p['pick']} to beat {p.get('fav') or 'the favourite'}"
    return f"{p['game'].split(',')[0]}: " + ("a draw" if p["pick"] == "Draw" else f"{p['pick']} to win")


def run(client, now, day, st, fetch=get_json):
    """{"html", "state"}. Scores the earlier picks (those finished), keeps unfinished ones up to two days, makes today's."""
    st = dict(st or {})
    season = season_of(day)
    same = st.get("season") == season
    rec = {k: list(st.get(k) or [0, 0]) if same else [0, 0] for k in ("underdog", "rivalry")}
    done, waiting = [], []
    for p in st.get("picks") or []:
        if p.get("kind") not in rec:
            continue                                              # a Called It? pick from before 6 Dec: not scored
        res = outcome(p, fetch)
        if res is None and (day - date.fromisoformat(p["date"])).days <= 2:
            waiting.append(p)
        elif res is not None:
            done.append((p, res))
            rec[p["kind"]][0 if res else 1] += 1
    today = [dict(p, date=day.isoformat()) for p in choose(client, candidates(now, fetch))]
    state = {"picks": waiting + today, **rec, "season": season}
    if not done and not today:
        return {"html": "", "state": state}
    label = {"underdog": "Underdog", "rivalry": "Rivalry"}
    body = ""
    if done:
        body += '<p class="ci-h">Yesterday</p><ul class="called">' + "".join(
            f'<li><span class="{"ci-ok" if res else "ci-no"}">{"Right" if res else "Wrong"}</span> {label[p["kind"]]}: {r.esc(_said(p))}</li>' for p, res in done) + "</ul>"
    if today:
        body += '<p class="ci-h">Today</p><ul class="called">' + "".join(
            f'<li><strong>{label[p["kind"]]}:</strong> {r.esc(_said(p))}' + (f'<br><span class="muted">{r.esc(p["why"])}</span>' if p.get("why") else "") + "</li>"
            for p in today) + "</ul>"
    tally = " · ".join(f"{label[k]} calls {v[0]} of {sum(v)}" for k, v in rec.items() if sum(v))
    body += f'<p class="muted ci-rec">{tally or "The season record starts today"}</p>'
    return {"html": f'<div class="callout"><span class="co-label">Our Picks</span>{body}</div>', "state": state}
