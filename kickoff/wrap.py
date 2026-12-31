"""How a big final was won (queue item 7; D, 12 Dec 2026: Sindarov's world title was a scoreline in four places and no prose): two or three checked sentences under
that event's own table, the morning after. Covered: the PDC World Championship final and a chess World Championship match, the two whose every set or game we hold.
Code works out the turns of the match and Claude tells them; refused twice, or no Claude, a plain sentence from the same turns stands there."""
import json
import re

from kickoff import notes, record, settings

LENGTH = "two to three sentences, at most 60 words"
notes.LIMITS.setdefault(LENGTH, 70)
SCHEMA = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"], "additionalProperties": False}
SYSTEM = """You write how a final was won for The Kickoff, a daily sports digest read by one keen fan: two or three sentences, at most 60 words.
Use ONLY the facts supplied. "turns" is the match in order, worked out by code: every score you write must be one of those there, given to the same player.
"reports" are news items on the match: you may take a detail from them, in your own words, never six words in a row.
Name each player in full the first time. Plain British English, no hype, never mention a source or a report."""


def turns(winner, loser, points, unit):
    """The match as sentences, from points: [(label, winner's points, loser's points)] in order (a drawn chess game has both). Who led after each lead change,
    the biggest lead, and how it ended."""
    a = b = 0
    lead, out, run = None, [], 0
    for label, x, y in points:
        a, b = a + x, b + y
        run = run + 1 if x > y else 0
        now = winner if a > b else loser if b > a else None
        s = f"{max(a, b):g}-{min(a, b):g}"
        who = winner if x > y else loser if y > x else None
        if who and now != lead:
            out.append(f"{who} won {unit} {label} to " + (f"lead {s}" if now == who else f"level at {s}"))
        elif who and now:
            out.append(f"{who} won {unit} {label}: {now} led {s}")
        lead = now if who else lead
    if run >= 2:
        out.append(f"{winner} won the last {run} {unit}s in a row")
    return out


def darts_facts(m, seed_of=None, route=()):
    """From a finished darts match (kickoff/darts.py): m has p1, p2, winner, score, sets, avg1, avg2."""
    one = m["winner"] == 1
    win, lose = (m["p1"], m["p2"]) if one else (m["p2"], m["p1"])
    sets = [(s if one else s[::-1]) for s in m["sets"]]
    score = m["score"] if one else m["score"][::-1]
    pts = [(str(i), int(s[0] > s[1]), int(s[1] > s[0])) for i, s in enumerate(sets, 1)]
    whole = (sum(p[1] for p in pts), sum(p[2] for p in pts)) == tuple(score)        # the page may not have every set yet
    return {"length": LENGTH, "event": "PDC World Championship final", "winner": win, "loser": lose, "result": f"{win} beat {lose} {score[0]}-{score[1]} in sets",
            "turns": turns(win, lose, pts, "set") if whole else [], "averages": {n: a for n, a in ((m["p1"], m["avg1"]), (m["p2"], m["avg2"])) if a},
            "seeds": {n: s for n, s in (seed_of or {}).items() if n in (win, lose)}, "route_to_the_final": list(route)}


def _related(items, f):
    """The news items that name both players (their surnames), newest first, at most four."""
    names = [f["winner"].split()[-1], f["loser"].split()[-1]]
    hit = [i for i in items or [] if all(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", f"{i.get('title')} {i.get('text')}") for n in names)]
    return [f"{i['title']}. {(i.get('text') or '')[:400]}" for i in hit[:4]]


SCORE = re.compile(r"(?<![\d.])(\d+(?:\.5)?)[-\u2013](\d+(?:\.5)?)(?![\d-]|\.\d)")      # chess scores have halves


def check_piece(text, f, ctx=None):
    """Problems: the note checks, a score that never happened, a copied run. Pure (replay)."""
    problems = notes.check_note(text, f)
    ok = set(SCORE.findall(json.dumps({k: v for k, v in f.items() if k != "reports"}, ensure_ascii=False)))      # not a score only a report has
    problems += [f"the score {x}-{y} is not in the facts" for x, y in SCORE.findall(text) if (x, y) not in ok]
    if notes.copied_run(text, f.get("reports") or []):
        problems.append("it copies six or more words in a row from a report: use your own words")
    return problems


def plain(f):
    last = next((t for t in reversed(f["turns"]) if " won the last " in t), "")
    return f"{f['result']}." + (f" {last}." if last else "")


def write(client, f, items=()):
    """(text, usage)."""
    from kickoff.morning import tidy
    f = {**f, "reports": _related(items, f)}
    usage, prompt = {"input": 0, "output": 0}, json.dumps(f, ensure_ascii=False)
    for _ in range(2 if client and f["turns"] else 0):
        obj, u = notes.call_json(client, SYSTEM, SCHEMA, prompt, model=settings.NEWS_MODEL)
        usage = {k: usage[k] + (u or {}).get(k, 0) for k in usage}
        text = tidy((obj or {}).get("text") or "")
        bad = check_piece(text, f) if text else ["no reply"]
        if text:
            record.add("wrap", text, f, {}, bad)
        if not bad:
            return nice(text), usage
        prompt = json.dumps(f, ensure_ascii=False) + "\n\nYour last answer was rejected by the fact checker: " + "; ".join(bad) + ". Write it again using only the facts."
    return nice(plain(f)), usage


def nice(text):
    """'7.5-5.5' as the tables print it, 7½–5½."""
    text = re.sub(r"(?<!\d)0\.5", "\u00bd", text)
    return re.sub(r"(?<=[\d\u00bd])-(?=[\d\u00bd])", "\u2013", re.sub(r"(\d)\.5(?!\d)", "\\1\u00bd", text))
