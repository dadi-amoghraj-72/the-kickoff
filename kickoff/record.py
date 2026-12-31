"""What Claude was given and what it wrote, kept for replay (7 Dec 2026: a new name rule refused every opening on the next morning's data, and
nothing could have shown that the night before).

Every checked piece of Claude's writing is recorded here during a run: the piece ("opening", "stat", "watch", "note", "editor_add", "underdog"),
the reply, the facts it was checked against, any extra context the check needs, and the problems found. scripts/daily.py saves the run's records to
data/claude_log/<date>.json. scripts/replay.py runs today's checks over the saved days: a sentence that was published and would now be refused is
a regression, shown before a change goes live. The checks themselves are the functions in CHECKS, the same ones the run uses."""
import hashlib
import json

_LOG = []


def word_bag(text):
    """Article text reduced to its words, sorted and once each: the name and number checks still work on replay, and no readable article text is
    kept (the repo is public; D, 11 Dec, left the choice to me). Only the copy check is lost for that text."""
    import re
    return "\n".join(sorted(set(re.findall(r"[\w'’.-]+", text or ""))))   # one word a line: no two words read as a first name and a surname


def redact(piece, facts):
    """The facts as saved: a match report's text, and an editor sentence's sources (ESPN's reports and headlines), as word bags."""
    if piece == "editor_add" and isinstance(facts, str):
        return word_bag(facts)
    if piece == "note" and isinstance(facts, dict) and isinstance(facts.get("report"), dict):
        return {**facts, "report": {**facts["report"], "text": word_bag(facts["report"].get("text"))}}
    if piece == "wrap" and isinstance(facts, dict):
        return {**facts, "reports": [word_bag(x) for x in facts.get("reports") or []]}
    return facts


def add(piece, reply, facts, ctx, problems):
    """reply: the object or text checked. facts: what it was checked against. ctx: anything else the check reads (JSON-able)."""
    try:
        _LOG.append(json.loads(json.dumps({"piece": piece, "reply": reply, "facts": redact(piece, facts), "ctx": ctx or {}, "problems": list(problems)},
                                          ensure_ascii=False, default=list)))
    except Exception:
        pass                                             # recording never breaks a run


def take():
    """The run's records as a file body: facts stored once each (the opening, the stat and Watch Tonight share theirs)."""
    out, _LOG[:] = list(_LOG), []
    facts, records = {}, []
    for x in out:
        body = json.dumps(x["facts"], ensure_ascii=False, sort_keys=True)
        key = hashlib.sha1(body.encode()).hexdigest()[:12]
        facts[key] = x["facts"]
        records.append({"piece": x["piece"], "reply": x["reply"], "facts": key, "ctx": x["ctx"], "problems": x["problems"]})
    return {"facts": facts, "records": records}


def checks():
    """{piece: function(reply, facts, ctx) -> problems}. Imported late: the modules below import this one."""
    from kickoff import bigpreview, calledit, editor, morning, notes, wrap
    return {"opening": morning.check_piece, "stat": morning.check_piece, "watch": morning.check_piece,
            "note": notes.check_piece, "editor_add": editor.check_piece, "underdog": calledit.check_piece,
            "bigpreview": bigpreview.check_piece, "wrap": wrap.check_piece}


def replay(body):
    """[(record, problems now)] for every record of a saved day."""
    fns, out = checks(), []
    for x in body.get("records", []):
        fn = fns.get(x["piece"])
        if fn is None:
            continue
        try:
            now = fn(x["reply"], body["facts"][x["facts"]], {**x.get("ctx", {}), "piece": x["piece"]})
        except Exception as e:
            now = [f"the check itself failed ({type(e).__name__}: {e})"]
        out.append((x, now))
    return out
