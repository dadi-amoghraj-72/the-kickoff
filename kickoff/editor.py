"""The editor (D, 2026-11-30): "when the final piece is generated, take a look and read it and make edits first, then send it out".

After the edition is built and before it is saved, published or pinged, Claude reads the whole page the way D reads it, with the night's newswire
(kickoff/wire.py) and the checklist in kickoff/editor_rules.md, and returns a small set of edits. Code applies only these, each one checked:
  stars   the Stars Of The Night, chosen from every sport's candidates (ids from the code's own pool; at most two a sport, three to five in all);
  drop    remove one list item or paragraph of the page (stale news, a suspension that is not major, a stale key score), with the reason;
  add     one sentence, written from the page and the wire only, after an item of the page, as a Major Event, or as a Major Injury; checked like
          every Claude note (each name and number must be in the sources it cites), else not added;
  flags   anything else it noticed, kept in the edition's record for the next fix (never shown on the page).
Any failure leaves the edition exactly as it was built. Every edit and flag is saved in the edition's "editor" record."""
import html as _html
import json
import re
from pathlib import Path

from . import bigstuff, notes, settings, wire
from .clubs import CLUBS
from . import render as r

RULES = Path(__file__).with_name("editor_rules.md")
MAX_DROPS, MAX_ADDS, MAX_STARS, STARS_PER_SPORT = 6, 6, 5, 2
CANDIDATES = 30
EFFORT = "medium"
TIMEOUT_S = 180

TAGGABLE = re.compile(r"<(li|p)(\s[^>]*)?>")


# ---- The page as text, with an id on every list item and paragraph --------------------------------------------

def tag(sections):
    """A copy of the sections with data-e="eN" on every <li> and <p> that is content (not a sub-heading). Returns (sections, {id: section index})."""
    n, where, out = 0, {}, []
    for i, s in enumerate(sections):
        def add(m):
            nonlocal n
            attrs = m.group(2) or ""
            if re.search(r'class="[^"]*\bsubhead\b', attrs):
                return m.group(0)
            n += 1
            where[f"e{n}"] = i
            return f'<{m.group(1)} data-e="e{n}"{attrs}>'
        out.append({**s, "html": TAGGABLE.sub(add, s["html"])})
    return out, where


def untag(sections):
    return [{**s, "html": re.sub(r' data-e="e\d+"', "", s["html"])} for s in sections]


def _plain(h):
    h = re.sub(r"(?s)<style.*?</style>|<script.*?</script>|<svg.*?</svg>", "", h)
    h = re.sub(r'<(?:li|p)[^>]*data-e="(e\d+)"[^>]*>', r"\n[\1] ", h)
    h = re.sub(r"</(tr|table|ul|h\d|div)>", "\n", h)
    h = re.sub(r"<h\d[^>]*>", "\n## ", h)
    h = re.sub(r"<(td|th)[^>]*>", " | ", h)
    h = re.sub(r"<br\s*/?>", " ", h)
    h = re.sub(r"<[^>]+>", "", h)
    h = _html.unescape(h)
    h = re.sub(r"[ \t]+", " ", h)
    return re.sub(r"\n\s*\n+", "\n", h).strip()


def page_text(sections):
    return "\n\n".join(f"# {s['title']}\n{_plain(s['html'])}" for s in sections)


def element_text(sections, where, eid):
    i = where.get(eid)
    if i is None:
        return None
    m = re.search(rf'<(li|p)[^>]*data-e="{eid}"[^>]*>(.*?)</\1>', sections[i]["html"], re.S)
    return _plain(m.group(2)) if m else None


# ---- The call -------------------------------------------------------------------------------------------------

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["stars", "drop", "add", "flags"],
    "properties": {
        "stars": {"type": "array", "items": {"type": "string"}},
        "drop": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["id", "why"],
                                            "properties": {"id": {"type": "string"}, "why": {"type": "string"}}}},
        "add": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["where", "text", "sources", "why"],
                                           "properties": {"where": {"type": "string"}, "text": {"type": "string"},
                                                          "sources": {"type": "array", "items": {"type": "string"}}, "why": {"type": "string"}}}},
        "flags": {"type": "array", "items": {"type": "string"}},
    },
}

SYSTEM = """You are the editor of The Kickoff, a personal daily sports digest read by one person, D, on an iPhone over breakfast in Singapore.
The edition has been built by code from the night's data. Read all of it, with the night's newswire, and fix what D would otherwise complain about.
You can only make these edits (anything else goes in "flags"):

- "stars": the Stars Of The Night, as ids from the STAR CANDIDATES list, most remarkable first: three to five, at most two from one sport, judged across all
  sports (a hat-trick, a 200-yard NFL game, a 40-point NBA night, a century, a five-for, a World Championship chess win are all star nights). Return []
  to keep the page's own choice.
- "drop": an [eN] item of the page to remove, with the reason: stale (pre-match news about a match already played; a pole once the race is run),
  misplaced (a squad player of an unlisted club in Major Injuries) or wrong. Never drop a result, a score line, a table row or a line of a
  round-up box (Game week, Underdogs won, Biggest upset, Best game: those follow D's own rules).
- "add": one short sentence of plain English. "where" is "major" (a Major Event line: "Sport: what happened", for a final, a title won, a champion
  decided), "injuries" (a Major Injuries line: "Full Name (CLB): suspended for the next game, sent off v Opponent"), or an [eN] id to put the sentence
  right after that item (the talking point of a match goes after that match's note). Use ONLY names and numbers found in the sources you cite
  ("sources": wire ids like "w3" and/or page ids like "e12"); never a minute symbol (write "the 90th minute"); never hype.
- "flags": short notes on anything else that is wrong or missing, for the developer.

Be selective: most mornings need only a few edits. Do not repeat what the page already says. Do not touch anything that is fine.

D's checklist:
"""


def candidates(events):
    """The code's star pool from every sport: [{"id": "s1", "sport", "text", "score", "milestone"}], best first."""
    perfs = sorted((e for e in events if e.get("kind") == "perf"), key=lambda p: -p["score"])
    seen, out = set(), []
    for p in perfs:
        if p["text"] in seen:
            continue
        seen.add(p["text"])
        out.append({"id": f"s{len(out) + 1}", "sport": p["sport"], "text": p["text"], "score": round(p["score"]), "milestone": bool(p.get("milestone")),
                    "_p": p})
        if len(out) >= CANDIDATES:
            break
    return out


def ask(client, page, wire_items, cands, model=None):
    content = ("THE 17 LISTED FOOTBALL CLUBS (code, name): " + ", ".join(f"{c} {n}" for n, c, _ in CLUBS.values()) + "\n\n"
               + "THE EDITION\n" + page + "\n\nTHE NEWSWIRE\n" + ("\n".join(f"[{w['id']}] {w['text']}" for w in wire_items) or "(nothing)")
               + "\n\nSTAR CANDIDATES (id, sport, score out of about 100, line)\n"
               + ("\n".join(f"[{c['id']}] {c['sport']} {c['score']}{' milestone' if c['milestone'] else ''}: {c['text']}" for c in cands) or "(none)"))
    system = SYSTEM + (RULES.read_text() if RULES.exists() else "")
    c = client.with_options(timeout=TIMEOUT_S) if hasattr(client, "with_options") else client
    return notes.call_json(c, system, SCHEMA, content, model=model or settings.EDITOR_MODEL, effort=EFFORT)


# ---- Applying the edits ---------------------------------------------------------------------------------------

def _tidy(h):
    """After drops: no empty lists, no sub-heading or heading left with nothing under it."""
    for _ in range(4):
        h = re.sub(r"<ul[^>]*>\s*</ul>", "", h)
        h = re.sub(r'<p class="subhead comp">[^<]*</p>(?=\s*(?:<p class="subhead|<h3>|$))', "", h)
        h = re.sub(r'<p class="subhead">[^<]*</p>(?=\s*(?:<p class="subhead">|<h3>|$))', "", h)
        h = re.sub(r"<h3>[^<]*</h3>(?=\s*(?:<h3>|$))", "", h)
    return h


def _drop(sections, where, eid):
    i = where.get(eid)
    if i is None:
        return False
    h = sections[i]["html"]
    new = re.sub(rf'<(li|p)[^>]*data-e="{eid}"[^>]*>.*?</\1>', "", h, count=1, flags=re.S)
    if new == h:
        return False
    sections[i] = {**sections[i], "html": _tidy(new)}
    return True


def _section(sections, sid):
    return next((n for n, s in enumerate(sections) if s["id"] == sid), None)


def _sport_line(text):
    sport, _, rest = text.partition(": ")
    return f"<p><strong>{r.esc(sport)}:</strong> {r.esc(rest)}</p>" if rest and len(sport) <= 24 else f"<p>{r.esc(text)}</p>"


def _add(sections, where, item):
    w, text = item["where"], item["text"].strip()
    if w == "major":
        b = _section(sections, "big-stuff")
        if b is None:
            return False
        h = sections[b]["html"]
        if "<h3>Major Events</h3>" in h:
            k = h.find("<h3>", h.find("<h3>Major Events</h3>") + 5)
            h = (h[:k] + _sport_line(text) + h[k:]) if k > 0 else h + _sport_line(text)
        else:
            h = "<h3>Major Events</h3>" + _sport_line(text) + h
        sections[b] = {**sections[b], "html": h}
        return True
    if w == "injuries":
        b = _section(sections, "big-stuff")
        if b is None:
            return False
        h = sections[b]["html"]
        li = f"<li>{r.esc(text)}</li>"
        m = re.search(r'<h3>Major Injuries</h3><ul class="standouts bigstuff">(.*?)</ul>', h, re.S)
        if m:
            h = h[:m.end(1)] + li + h[m.end(1):]
        else:
            k = h.find("<h3>Stars Of The Night</h3>")
            blk = '<h3>Major Injuries</h3><ul class="standouts bigstuff">' + li + "</ul>"
            h = h[:k] + blk + h[k:] if k >= 0 else h + blk
        sections[b] = {**sections[b], "html": h}
        return True
    i = where.get(w)
    if i is None:
        return False
    h = sections[i]["html"]
    m = re.search(rf'<(li|p)[^>]*data-e="{w}"[^>]*>.*?</\1>', h, re.S)
    if not m:
        return False
    tagname = m.group(1)
    new = f'<{tagname} class="ednote">{r.esc(text)}</{tagname}>'
    sections[i] = {**sections[i], "html": h[:m.end()] + new + h[m.end():]}
    return True


def _set_stars(sections, chosen):
    b = _section(sections, "big-stuff")
    if b is None:
        return False
    h = sections[b]["html"]
    blk = "<h3>Stars Of The Night</h3>" + bigstuff._list_gold([c["text"] for c in chosen])
    m = re.search(r"<h3>Stars Of The Night</h3><ul[^>]*>.*?</ul>", h, re.S)
    h = h[:m.start()] + blk + h[m.end():] if m else h + blk
    sections[b] = {**sections[b], "html": h}
    return True


def source_text(sections, where, wire_items, ids):
    by_w = {w["id"]: w["text"] for w in wire_items}
    parts = []
    for s in ids:
        if s in by_w:
            parts.append(by_w[s])
        else:
            t = element_text(sections, where, s)
            if t:
                parts.append(t)
    return " ".join(parts)


def headings(sections):
    """The page's own titles (sports, competitions, sections): words an added line may always use ("Rugby", "Nations Championship")."""
    return " ".join(s["title"] + " " + " ".join(_plain(x) for x in re.findall(r'<h\d[^>]*>.*?</h\d>|<p class="subhead[^"]*">.*?</p>', s["html"], re.S))
                    for s in sections)


def check_add(text, src, titles=""):
    """The same check as every Claude note: no name or number that is not in the sources it cites (or in the page's own titles)."""
    if not src:
        return ["no sources"]
    plain = re.sub(r"\s*\([A-Z]{2,4}(?:-W)?\)", "", text)          # a club code in brackets, '(JUV)', is the house style, not a name to check
    return notes.check_note(plain, {"facts": src, "titles": titles})


def apply(edition, obj, sections, where, wire_items, cands):
    """Applies Claude's edits to a tagged copy. Returns (sections, record)."""
    rec = {"applied": [], "rejected": [], "flags": list(obj.get("flags") or [])[:12]}
    by_id = {c["id"]: c for c in cands}
    chosen = [by_id[s] for s in dict.fromkeys(obj.get("stars") or []) if s in by_id][:MAX_STARS]
    per = {}
    ok_stars = []
    for c in chosen:
        if per.get(c["sport"], 0) < STARS_PER_SPORT:
            per[c["sport"]] = per.get(c["sport"], 0) + 1
            ok_stars.append(c)
    if ok_stars and len(ok_stars) >= min(3, len(cands)):
        if _set_stars(sections, ok_stars):
            rec["applied"].append({"stars": [c["text"] for c in ok_stars]})
            rec["stars"] = ok_stars
    elif obj.get("stars"):
        rec["rejected"].append({"stars": obj["stars"], "why": "not 3-5 valid candidates"})
    for d in (obj.get("drop") or [])[:MAX_DROPS]:
        before = element_text(sections, where, d["id"])
        if before is not None and _drop(sections, where, d["id"]):
            rec["applied"].append({"drop": before, "why": d.get("why", "")})
        else:
            rec["rejected"].append({"drop": d["id"], "why": "no such item"})
    for a in (obj.get("add") or [])[:MAX_ADDS]:
        src = source_text(sections, where, wire_items, a.get("sources") or [])
        if a.get("where", "").startswith("e"):
            src += " " + (element_text(sections, where, a["where"]) or "")
        problems = check_add(a.get("text", ""), src, headings(sections))
        if problems:
            rec["rejected"].append({"add": a.get("text"), "why": "; ".join(problems)})
        elif _add(sections, where, a):
            rec["applied"].append({"add": a["text"], "where": a["where"], "why": a.get("why", "")})
        else:
            rec["rejected"].append({"add": a.get("text"), "why": f"no place {a.get('where')}"})
    return sections, rec


def headlines_after(headlines, rec):
    """The ping's headlines follow the edits: a new Major Event leads after an F1 or Slam line; a Star headline names the new first Star."""
    out = list(headlines)
    stars = rec.get("stars")
    if stars:
        out = [f"Star Of The Night: {stars[0]['text']}" if h.startswith("Star Of The Night:") else h for h in out]
    majors = [a["add"].rstrip(".") for a in rec["applied"] if a.get("where") == "major"]
    for m in majors[:1]:
        lead = 1 if out and out[0].startswith(("F1:", "Tennis:")) else 0
        out.insert(lead, m)
    return list(dict.fromkeys(out))[:3]


def review(edition, events, client, day, wire_items=None, model=None):
    """The whole pass. Returns (edition, record). The edition comes back unchanged if anything fails."""
    record = {"applied": [], "rejected": [], "flags": [], "usage": {"input": 0, "output": 0}}
    try:
        tagged, where = tag(edition["sections"])
        page = page_text(tagged)
        if wire_items is None:
            wire_items = wire.gather(day, page)
        cands = candidates(events)
        obj, usage = ask(client, page, wire_items, cands, model)
        record["usage"] = usage
        record["wire"] = len(wire_items)
        if not obj:
            record["error"] = "no reply"
            return edition, record
        sections, rec = apply(edition, obj, [dict(s) for s in tagged], where, wire_items, cands)
        record.update({k: v for k, v in rec.items() if k != "stars"})
        new = {**edition, "sections": untag(sections), "headlines": headlines_after(edition.get("headlines") or [], rec)}
        return new, record
    except Exception as e:
        record["error"] = f"{type(e).__name__}: {e}"[:300]
        return edition, record


def dump(record):
    return json.dumps(record, ensure_ascii=False, indent=1)
