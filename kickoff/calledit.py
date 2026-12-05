"""Called It? (D, 2026-12-06): three picks a day from today's football (Premier League), NBA and NFL games; the next edition says how they went, with
a running season record. The games come from ESPN's scoreboards with their ids, so the result is read from ESPN by id, never guessed from text.
State: {"picks": [{"id", "path", "game", "pick", "date"}], "record": [right, wrong], "season": "2026-27"}."""
from datetime import date, datetime, timedelta, timezone

from kickoff import notes, settings
from kickoff import render as r
from kickoff.http import get_json

SITE = "https://site.api.espn.com/apis/site/v2/sports"
PATHS = [("soccer/eng.1", "Premier League"), ("basketball/nba", "NBA"), ("football/nfl", "NFL")]
SYSTEM = ("You pick the winners of three of today's games for a daily sports digest's 'Called It?' box. From the numbered list, choose three games a fan "
          "would care about (no more than two from one sport) and pick the winner, or 'Draw' for a Premier League game. Use only the records and "
          "places given. Return the game's number and the winner's name exactly as listed.")
SCHEMA = {"type": "object", "properties": {"picks": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "winner": {"type": "string"}},
          "required": ["n", "winner"], "additionalProperties": False}}}, "required": ["picks"], "additionalProperties": False}


def season_of(day):
    """'2026-27': the season runs August to July."""
    y = day.year if day.month >= 8 else day.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def _utc(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def candidates(now, fetch=get_json):
    """Games starting in the next 24 hours: [{"id", "path", "sport", "home", "away", "when", "records"}]."""
    out = []
    for path, sport in PATHS:
        for d in {(now + timedelta(hours=h)).strftime("%Y%m%d") for h in (0, 12, 24)}:
            try:
                data = fetch(f"{SITE}/{path}/scoreboard", {"dates": d})
            except Exception:
                continue
            for e in data.get("events", []):
                c = e["competitions"][0]
                if (c.get("status") or e.get("status") or {}).get("type", {}).get("state") != "pre":
                    continue
                when = _utc(e["date"])
                if not (now <= when <= now + timedelta(hours=24)):
                    continue
                side = {x["homeAway"]: x for x in c["competitors"]}
                rec = lambda x: next((y.get("summary") for y in x.get("records") or [] if y.get("type") in ("total", "ytd") or y.get("name") == "overall"), "")  # noqa: E731
                out.append({"id": e["id"], "path": path, "sport": sport, "home": side["home"]["team"]["displayName"], "away": side["away"]["team"]["displayName"],
                            "when": when, "records": {side[s]["team"]["displayName"]: rec(side[s]) for s in ("home", "away")}})
    return sorted({x["id"]: x for x in out}.values(), key=lambda x: x["when"])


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


def choose(client, cands):
    """[{"id", "path", "game", "pick"}] (up to three), or [] when Claude gives nothing valid."""
    if client is None or not cands:
        return []
    listing = "\n".join(f"{i}. {c['sport']}: {c['away']} ({c['records'].get(c['away']) or 'no record'}) at {c['home']} ({c['records'].get(c['home']) or 'no record'})"
                        for i, c in enumerate(cands[:30], 1))
    obj, _ = notes.call_json(client, SYSTEM, SCHEMA, listing, model=settings.CLAUDE_MODEL)
    out = []
    for p in (obj or {}).get("picks", [])[:3]:
        n = p.get("n", 0)
        if not 1 <= n <= min(len(cands), 30):
            continue
        c = cands[n - 1]
        ok = {c["home"], c["away"]} | ({"Draw"} if c["path"].startswith("soccer") else set())
        if p.get("winner") in ok and c["id"] not in [x["id"] for x in out]:
            out.append({"id": c["id"], "path": c["path"], "game": f"{c['away']} at {c['home']}", "pick": p["winner"], "sport": c["sport"]})
    return out


def run(client, now, day, st, fetch=get_json):
    """{"html", "state"}. Scores yesterday's picks (those finished), keeps the unfinished ones for tomorrow, makes today's."""
    st = dict(st or {})
    season = season_of(day)
    record = list(st.get("record") or [0, 0]) if st.get("season") == season else [0, 0]
    done, waiting = [], []
    for p in st.get("picks") or []:
        res = outcome(p, fetch)
        if res is None and (day - date.fromisoformat(p["date"])).days <= 2:
            waiting.append(p)
        elif res is not None:
            done.append((p, res))
            record[0 if res else 1] += 1
    today = [dict(p, date=day.isoformat()) for p in choose(client, candidates(now, fetch))]
    if not done and not today:
        return {"html": "", "state": {"picks": waiting, "record": record, "season": season}}
    body = ""
    if done:
        body += '<p class="ci-h">Yesterday</p><ul class="called">' + "".join(
            f'<li><span class="{"ci-ok" if res else "ci-no"}">{"Right" if res else "Wrong"}</span> {r.esc(p["game"])}: {r.esc(p["pick"])}</li>' for p, res in done) + "</ul>"
    if today:
        body += '<p class="ci-h">Today\'s picks</p><ul class="called">' + "".join(f'<li>{r.esc(p["game"])}: <strong>{r.esc(p["pick"])}</strong></li>' for p in today) + "</ul>"
    body += f'<p class="muted ci-rec">Season record: {record[0]}–{record[1]}</p>'
    html = f'<div class="callout"><span class="co-label">Called It?</span>{body}</div>'
    return {"html": html, "state": {"picks": waiting + today, "record": record, "season": season}}
