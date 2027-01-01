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

from . import bigstuff, notes, record, settings, wire
from .clubs import CLUBS
from . import render as r

RULES = Path(__file__).with_name("editor_rules.md")
MAX_DROPS, MAX_ADDS, MAX_STARS, STARS_PER_SPORT = 6, 12, 5, 2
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


def emptied_out(sections, before):
    """A section the editor's drops left with no words is taken off the page, heading and all
    (17 Dec 2026: the only story was dropped and 'Story Of The Day' stood with nothing under it)."""
    words = lambda h: re.sub(r"<[^>]+>|\s", "", h or "")   # noqa: E731
    was = {s["id"]: words(s.get("html")) for s in before}
    return [s for s in sections if words(s.get("html")) or not was.get(s["id"])]


def untag(sections):
    return [{**s, "html": re.sub(r' data-e="e\d+"', "", s["html"])} for s in sections]


def _plain(h):
    h = re.sub(r"(?s)<style.*?</style>|<script.*?</script>|<svg.*?</svg>", "", h)
    h = re.sub(r'<(?:li|p)[^>]*data-e="(e\d+)"[^>]*>', r"\n[\1] ", h)
    h = re.sub(r"</(tr|table|ul|h\d|div)>", "\n", h)
    h = re.sub(r"<h\d[^>]*>", "\n## ", h)
    h = re.sub(r"<(td|th)[^>]*>", " | ", h)
    h = h.replace('<span class="dis">', " ")          # 30 Dec: 'Steven Smith' + 'not out' read as 'Smithnot', and his full name was refused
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
  misplaced (a squad player of an unlisted club in Major Injuries) or wrong by the page's own evidence. The newswire is not all the news: never drop a
  news item because the wire does not mention it. Never drop a result, a score line, a table row or a line of a
  round-up box (Game week, Underdogs won, Biggest upset, Best game: those follow D's own rules).
- "add": one short sentence of plain English. "where" is "major" (a Major Event line: "Sport: what happened", for a final, a title won, a champion
  decided), "injuries" (a Major Injuries line: "Full Name (CLB): suspended for the next game, sent off v Opponent"), or an [eN] id to put the sentence
  right after that item (the talking point of a match goes after that match's note). Use ONLY names and numbers found in the sources you cite
  ("sources": wire ids like "w3" and/or page ids like "e12"); never a minute symbol (write "the 90th minute"); never hype.
- "flags": short notes on anything else that is wrong or missing, for the developer.

THE STORY (D, 2026-12-01: "it feels like a purely code-based article with almost zero story"). The code writes scores and numbers; you add the story.
Under each Key Overnight Score and each of the night's 3 to 6 biggest moments elsewhere on the page (a buzzer-beater, a comeback, a career high, a first win,
a Test's final day, a decisive chess game), add ONE sentence after that item that tells what a fan would say about it: what decided it, who made the
difference, why it matters (a first win, a lead in the match, what is left to play for). Take it from the newswire's game reports and stories.
Write it as a fact in your own words: never mention where you read it ("ESPN says", "the headline", "a report"): if you cannot say it plainly, say nothing.
Never repeat what the line itself already shows (the score, a stat line); add what the numbers do not say. A score with no story in the wire gets nothing.
A fact checker reads every sentence: each name and number must be in the sources you cite, and words of history or form ("first", "in a row",
"consecutive", "streak", "record", "debut", "career high") only in the source's own words (the source says "first victory": write "first victory", not
"first time"; it says "second consecutive victory": write "second consecutive victory", not "second in a row"). Never write "down to" or "up to" about
points or places; say "from 14 points behind".
Name every player with their own team and by their full name, in the same sentence ("the Spurs' Victor Wembanyama", "the Nuggets' Nikola Jokic", "Chuba Hubbard"):
a code check rejects a sentence that names a player without their team, or by his surname alone. Take who plays for whom only from the source's own words;
"X were without Y" means Y plays for X. In cricket say "not out", never "unbeaten".
Only list a drop when you are removing the item; if you decide to keep it, leave it out of "drop".

Otherwise be selective: do not repeat what the page already says, and do not touch anything that is fine.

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

# 28 Dec 2026: the only injury line was dropped and "Injuries And Returns" stood over its source line alone
EMPTY_INJURIES = re.compile(r"<h3>Injuries And Returns</h3>\s*<p[^>]*>From the Premier League's official player status updates[^<]*</p>")


def _tidy(h):
    """After drops: no empty lists, no sub-heading or heading left with nothing under it."""
    for _ in range(4):
        h = re.sub(r"<ul[^>]*>\s*</ul>", "", h)
        h = re.sub(r'<p class="subhead comp">[^<]*</p>(?=\s*(?:<p class="subhead|<h3>|$))', "", h)
        h = re.sub(r'<p class="subhead">[^<]*</p>(?=\s*(?:<p class="subhead">|<h3>|$))', "", h)
        h = EMPTY_INJURIES.sub("", h)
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


def _add(sections, where, item, why=None):
    """Puts the sentence on the page; False when it cannot go there (why: a list that gets the reason, when it is a repeat)."""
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
    if i is not None and sections[i].get("id") == "the-morning":
        w = key_game(sections, where, text) or w      # 1 Jan 2027: Wembanyama's franchise record was aimed at Stat Of The Night and lost
        i = where.get(w)
    if i is not None and sections[i].get("id") == "big-stuff":
        own = own_game(sections, where, w, text)       # queue item 3 (16 Dec): a sentence aimed at a Key Overnight Score goes under that game in its own section
        if own is True:
            return True
        w, i = own, where.get(own) if own else None
    if i is None or sections[i].get("id") in ("big-stuff", "the-morning"):   # Key Overnight Scores are bare scorelines; The Morning tells the story (D, 2026-12-06)
        return False
    text = SPORT_LABEL.sub("", text)                    # 'Football: ...' is a Major Events line; under a game it reads without the label
    if not in_section(text, sections[i]["html"]):
        return False
    h = sections[i]["html"]
    m = re.search(rf'<(li|p)[^>]*data-e="{w}"[^>]*>(.*?)</\1>', h, re.S)
    if not m:
        return False
    clubs = {w_ for t in re.findall(r'<span class="[ha]">([^<]+)</span>', h) for w_ in t.split()}

    def told(note):
        s = same_fact(text, _plain(note), clubs)
        if s and why is not None:
            why.append(f"the note already tells it: {s}")
        return bool(s)
    if m.group(1) == "p" and told(m.group(2)):
        return False
    if m.group(1) == "p":                              # a match note: the sentence continues it (D, 2026-12-01)
        k = m.end() - len("</p>")
        sections[i] = {**sections[i], "html": h[:k] + " " + r.esc(text) + h[k:]}
        return True
    ul = h.rfind("<ul", 0, m.start())
    if ul >= 0 and re.match(r'<ul class="scores', h[ul:]):
        # a score row sits in a three-column grid: never put a sentence inside it (D, 2026-12-01: the Milan line was squeezed into one column).
        # It joins the note on that match under the list when there is one, else goes under the list as its own line.
        end = h.find("</ul>", m.end()) + len("</ul>")
        row = set(re.findall(r"[A-Z][\w'’-]{3,}", _plain(re.sub(r"<[^>]+>", " ", m.group(2)))))     # cells run together without a space
        stop = re.search(r"<h3>|<ul|<table|<div", h[end:])
        zone = h[end:end + (stop.start() if stop else len(h) - end)]
        for pm in re.finditer(r'<p data-e="e\d+"[^>]*>(.*?)</p>', zone, re.S):
            if row & set(re.findall(r"[A-Z][\w'’-]{3,}", _plain(pm.group(1)))):
                if told(pm.group(1)):
                    return False
                k = end + pm.end() - len("</p>")
                sections[i] = {**sections[i], "html": h[:k] + " " + r.esc(text) + h[k:]}
                return True
        sections[i] = {**sections[i], "html": h[:end] + f'<p class="ednote">{r.esc(text)}</p>' + h[end:]}
        return True
    sections[i] = {**sections[i], "html": h[:m.end()] + f'<li class="ednote">{r.esc(text)}</li>' + h[m.end():]}
    return True


def _side_in(side, plain):
    """Every word of a team's name is in the text, or its first three letters are ('Manchester City' in the grid's 'Man City')."""
    words = [x for x in re.findall(r"[\w'’-]+", side) if x[0].isupper() or x[0].isdigit()]
    return bool(words) and all(re.search(rf"(?<![\w-]){re.escape(x)}(?![\w-])", plain) or re.search(rf"(?<![\w-]){re.escape(x[:3])}(?![\w-])", plain)
                               for x in words)


SHARED = {"Angeles", "City", "United", "Town"}      # words two teams share: no proof of which game a sentence is about


def about(text, game):
    """True when the sentence names a side of the game (a word of four or more letters of its row), or a player listed with it by full name."""
    names = {re.sub(r"['’]s?$", "", w) for w in re.findall(r"[A-Z0-9][\w'’-]{3,}", text)} - NOT_NAMES - SHARED
    return any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", game) for n in names)


def named_rows(text, rows):
    """The NBA rows whose two teams (nicknames) are both in the sentence."""
    out = []
    for i, row in enumerate(rows):
        cells = [re.sub(r'<span class="(?:rk|dog)".*?</span>|<[^>]+>', " ", x) for x in re.findall(r'<span class="nk">(.*?)</span></td>', row, re.S)]
        nicks = [("Timberwolves" if x.split()[-1] == "T-Wolves" else x.split()[-1]) for x in cells if x.split()]
        said = text.replace("T-Wolves", "Timberwolves")
        if len(nicks) == 2 and all(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", said) for n in nicks):
            out.append(i)
    return out


def key_game(sections, where, text):
    """The one Key Overnight Score the sentence is about (it names a side), or None when none or several are: then the sentence is refused as before."""
    hits = []
    for eid, n in where.items():
        if sections[n].get("id") == "big-stuff":
            line = _html.unescape(element_text(sections, where, eid) or "").strip()
            if re.fullmatch(r".+ \d+\s*[\u2013-]\s*\d+ .+", line) and about(text, line):
                hits.append(eid)
    return hits[0] if len(hits) == 1 else None


def own_game(sections, where, w, text):
    """The same game as Key Overnight Score `w`, in its own sport's section (queue item 3, 16 Dec 2026: true sentences on the Jaguars, the Celtics and
    the Magic were refused because they were aimed at the bare scoreline). A tagged line of that game: its id. An NBA game row: the sentence is put
    in the row's note under the players, and True. Nothing found: None (the sentence is refused as before).
    29 Dec 2026: 'The Hornets came back ... to beat the Heat' was aimed at the Spurs' score and printed under Hawks 96-132 Spurs. So a sentence that names both
    teams of one NBA game goes to that game, and any other must name a side (or a listed player) of the game it goes under."""
    key = element_text(sections, where, w) or ""
    sides = re.split(r"\s+\d+\s*[–-]\s*\d+\s*", _html.unescape(key).strip(), maxsplit=1)
    if len(sides) != 2 or not all(x.strip() for x in sides):
        return None
    both = lambda plain: all(_side_in(x.strip(), plain) for x in sides)   # noqa: E731
    skip = {"big-stuff", "the-morning", *KEEP_SECTIONS}
    for eid, n in where.items():
        if sections[n].get("id") in skip:
            continue
        m = re.search(rf'<(li|p)[^>]*data-e="{eid}"[^>]*>(.*?)</\1>', sections[n]["html"], re.S)
        plain = _html.unescape(re.sub(r"<[^>]+>", " ", m.group(2))) if m else ""        # cells run together without a space ('5–0Bradford')
        if m and both(plain):
            return eid if about(text, plain + " " + key) else None
    for n, s_ in enumerate(sections):
        if s_.get("id") in skip:
            continue
        h = s_["html"]
        rows = list(re.finditer(r'<tr class="one">(.*?)</tr>', h, re.S))
        named = named_rows(text, [m.group(1) for m in rows])
        for i, m in enumerate(rows):
            row = _html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
            if (i not in named) if named else not both(row):
                continue
            if not named:
                note = re.match(r'<tr class="note[^"]*">(.*?)</tr>', h[m.end():], re.S)
                listed = re.findall(r'<span class="t">([^<(]+?) \(', note.group(1)) if note else []
                if not about(text, row) and not any(_html.unescape(x) in text for x in listed):
                    return None
            line = f'<div class="pl ednote"><span class="t">{r.esc(text)}</span></div>'
            note = re.match(r'<tr class="note[^"]*"><td colspan="3">(.*?)</td></tr>', h[m.end():], re.S)
            if note:
                k = m.end() + note.end() - len("</td></tr>")
                sections[n] = {**s_, "html": h[:k] + line + h[k:]}
            else:
                sections[n] = {**s_, "html": h[:m.end()] + f'<tr class="note end"><td colspan="3">{line}</td></tr>' + h[m.end():]}
            return True
    return None


SPORT_LABEL = re.compile(r"^[A-Z][A-Za-z ]{1,20}:\s+")
NOT_NAMES = {"After", "When", "With", "From", "This", "That", "Their", "There", "Then", "Before", "While"}


def in_section(text, section_html):
    """A sentence goes in the section of its own game: at least one of its names (a capitalised word of four or more letters) is in that section.
    8 Dec 2026: 'Sassuolo's Kieron Bowie was sent off' was put under the swimming line in Around The Sporting World."""
    names = {re.sub(r"['’]s?$", "", w) for w in re.findall(r"[A-Z][\w'’-]{3,}", text)} - NOT_NAMES
    page = _html.unescape(re.sub(r"<[^>]+>", " ", section_html))      # cells run together without a space ('Lecce1–2Atalanta')
    return any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", page) for n in names)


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


SOURCE_TALK = re.compile(r"\b(ESPN|BBC|Guardian|newswire|the wire|headlines?|according to|reportedly|reports? (?:say|says|said|that|suggest)|is reported|were reported)\b", re.I)


def check_add(text, src, titles=""):
    """The same check as every Claude note: no name or number that is not in the sources it cites (or in the page's own titles). And it says what happened, never
    where it was read (D, 2026-12-01: "ESPN's headline on the match says a goalkeeper error gifted Milan the win")."""
    if not src:
        return ["no sources"]
    if SOURCE_TALK.search(text):
        return [f'it talks about the source ("{SOURCE_TALK.search(text).group(0)}"): say what happened, or add nothing']
    plain = re.sub(r"\s*\([A-Z]{2,4}(?:-W)?\)", "", text)          # a club code in brackets, '(JUV)', is the house style, not a name to check
    return notes.check_note(plain, {"facts": src, "titles": titles})


NOT_FIRST_NAMES = set("Jan Feb Mar Apr Jun Jul Aug Sep Sept Oct Nov Dec Mon Tue Wed Thu Fri Sat Sun But And The Then So Yet Or".split())   # '12 Dec Gukesh', 'But Trai Hume' (7 Dec)


SMALL = set("Of The And At In On To For From By With".split())         # 30 Dec: 'Stars Of The Night' made "Of the teams followed" a man called Stars Of
SUFFIX = re.compile(r"\s+(?:Jr\.?|Sr\.?|II|III|IV)$")


CLUB_WORDS = set("""United City Town Albion Hotspur Forest Villa Palace Rovers Wanderers Athletic Rangers County Madrid Munich Milan Rome Roma Leverkusen
Dortmund Sociedad Vallecano Betis Bilbao Vigo Celta Saint-Germain Wednesday Argyle Orient Alexandra Park Lane Road Trafford Stadium Bridge Arena Cup League
Premier Grand Prix Open Masters Championship Test Bay Kings Knights Sixers Thunder Clippers Lakers Spurs Mavericks Hawks Pistons Celtics Bears Steelers Jaguars""".split())
US_TEAMS = set("""Cardinals Falcons Ravens Bills Panthers Bears Bengals Browns Cowboys Broncos Lions Packers Texans Colts Jaguars Chiefs Raiders Chargers Rams
Dolphins Vikings Patriots Saints Giants Jets Eagles Steelers 49ers Seahawks Buccaneers Titans Commanders Hawks Celtics Nets Hornets Bulls Cavaliers Mavericks
Nuggets Pistons Warriors Rockets Pacers Clippers Lakers Grizzlies Heat Bucks Timberwolves T-Wolves Pelicans Knicks Thunder Magic 76ers Sixers Suns Blazers
Kings Spurs Raptors Jazz Wizards""".split())   # 8 Dec: 'Woeful Chargers' in a headline read as first name + surname; the opening then printed 'the Woeful Chargers'
CLUB_WORDS |= US_TEAMS


def surname_only(text, src, clubs=()):
    """'Brentford's Ajer' when the source says 'Kristoffer Ajer' (D's live page, 6 Dec 2026): a person the source names in full must be named in full.
    Club and place words ('Manchester United' then 'United') are not people."""
    firsts, name = {}, r"[A-Z][a-zà-ÿ'’]+(?:-[A-Z][a-zà-ÿ'’]+)?"           # a name has small letters ('LEC Napoli' is a code and a club)
    skip = CLUB_WORDS | set(clubs)
    for f_, l_ in re.findall(rf"(?<![\w-])({name}) ({name})(?![\w-])", src or ""):
        l_ = re.sub(r"['’]s?$", "", l_)                     # 2 Jan 2027: the report's "James Justin's superb cross" was read as a man called "Justin's", so "Leeds United's Justin" got through
        if l_ not in skip | SMALL and f_ not in skip and f_ not in NOT_FIRST_NAMES:
            firsts.setdefault(l_, set()).add(f_)
    out = []
    for m in re.finditer(r"(?<![\w-])([A-Z][\wà-ÿ'’-]+)(?![\w-])", text):
        w = m.group(1).rstrip("'’s") if m.group(1).endswith(("'s", "’s")) else m.group(1)
        if w not in firsts or re.match(r" [A-ZÀ-ÞŠŞŽČĆ]", text[m.end():]):       # 'Trai Hume', 'Phoenix Suns', 'World Championship': the start of a longer name (7 Dec)
            continue
        before = text[:m.start()].rstrip().rsplit(" ", 1)[-1] if text[:m.start()].strip() else ""
        if before not in firsts[w] and not any(f"{f_} {w}" in text for f_ in firsts[w]):      # a second mention after the full name is fine
            out.append(f'"{w}" alone: write the full name, {sorted(firsts[w])[0]} {w}')
    return list(dict.fromkeys(out))


def team_problems(text, players, src=""):
    """A player named in a sentence must be named with their own team, and by their full name (D, 2026-12-02: 'The Bucks held on without Victor Wembanyama',
    a Spurs player; 'Hubbard's 198 yards'). players: {full name: [team words]} from the night's box scores. A surname that follows another first name
    ('Ray Allen' when the box score has Josh Allen) is someone else, and so is one the source itself gives another first name: Coventry's Matt Grimes is not the
    Lakers' Quentin Grimes (31 Dec 2026: a true sentence refused)."""
    out = []
    by_last = {}
    team_words = {w for ws in players.values() for w in ws}     # 'led Washington' is the Wizards' city, not Darnell Washington (8 Dec: a true sentence refused)
    for full in players:
        base = SUFFIX.sub("", full)
        if " " in base:
            by_last.setdefault(base.rsplit(" ", 1)[1], []).append((full, base))
    for last, people in by_last.items():
        for m in re.finditer(rf"(?<![\w-])((?:[A-Z][\w.'’-]*\s+)?){re.escape(last)}(?![\w-])", text):
            first = m.group(1).strip()
            match = [(f, b) for f, b in people if b.split(" ")[0] == first or b == f"{first} {last}".strip()]
            if not match:
                if first or len(people) > 1 or last in team_words:
                    continue                                     # another person of that surname, or one we cannot tell apart
                if people[0][1] not in src and any(f_ not in NOT_FIRST_NAMES | SMALL | CLUB_WORDS for f_ in re.findall(rf"(?<![\w-])([A-Z][a-zà-ÿ'’-]+) {re.escape(last)}(?![\w-])", src)):
                    continue                                     # the source means a namesake; surname_only asks for his full name
                if people[0][1] in text[:m.start()]:
                    continue                                     # a second mention after the full name ('Carnell Tate ... and Tate had', 7 Dec)
                out.append(f'"{last}" alone: write the full name, {people[0][1]}')
                match = people
            full = match[0][0]
            if not any(re.search(rf"\b{re.escape(w)}\b", text) for w in players[full]):
                out.append(f"{match[0][1]} plays for the {players[full][1] if len(players[full]) > 1 else players[full][0]}: name that team in the sentence, or leave the player out")
    return list(dict.fromkeys(out))


KEEP_SECTIONS = {"on-today", "the-morning"}   # the-morning (6 Dec): its team rows are code data and its sentences pass their own fact checks;                          # D's viewing plan follows his own rules (Don't Miss repeats a While You're Up game on purpose)
KEEP_WORDS = re.compile(r"\b(?:keep|kept|no issue|leave it|is fine)\b|\bnot (?:be )?drop(?:ped)?\b", re.I)   # 6 Dec: Maguire dropped with "so this should not be dropped"   # D, 3-4 Dec 2026: Verstappen at Daytona and Lamine Yamal's injury removed with 'so kept'
NO_SUPPORT = re.compile(r"not (?:supported|in the (?:news)?wire|mentioned)|no support|unconfirmed|cannot be confirmed|nothing in the (?:(?:news)?wire|sources?)|not confirmed (?:as \w+ )?by the (?:news)?wire", re.I)   # D, 2026-12-01: a true IPL story was dropped for this


def check_piece(text, src, ctx):
    """Problems in a sentence the editor wants to add: every name and number in its sources, players with their own team, full names. Pure (replay)."""
    return check_add(text, src, ctx.get("titles") or "") + team_problems(text, ctx.get("players") or {}, src) + surname_only(text, src, set(ctx.get("clubs") or ()))


def full_names(src, players):
    """The box scores' full names of the players the sources give by surname, when only one player has it (29 Dec 2026: 'Stephen Curry is to have an MRI on his
    injured knee' was refused because the report, cut short, said 'Curry')."""
    by_last = {}
    for full in players:
        by_last.setdefault(SUFFIX.sub("", full).split()[-1], []).append(full)
    return "".join(f" {v[0]}." for k, v in by_last.items() if len(v) == 1 and v[0] not in src and re.search(rf"(?<![\w-]){re.escape(k)}(?![\w-])", src))


DIVISION = re.compile(r"\b(?:win(?:s|ning)?|won|clinch(?:ed|es|ing)?|seal(?:ed|s|ing)?|secur(?:ed|es|ing)|tak(?:es?|ing)|took)\s+(?:the |their |a )?(?:\w+ ){0,2}?(?:AFC|NFC) (?:North|South|East|West)\b")
TITLE_WON = re.compile(r"\b(?:titles?|champions?|trophy|crowned)\b", re.I)


def repeats(text, sections):
    """True when one paragraph already on the page has nearly every word of the sentence (27 Dec 2026: 'Brighton scored inside the first six minutes and Fulham did not
    have a shot in the first half' was added above a match note that said just that)."""
    words = lambda s: set(re.findall(r"[^\W\d_]{4,}|\d+", s.lower()))  # noqa: E731
    mine = words(text)
    title = lambda s: bool(DIVISION.search(s) or TITLE_WON.search(s))  # noqa: E731  (2 Jan 2027: 'to win the AFC North' was refused over a line with the score but no title)
    return len(mine) >= 5 and any(len(mine & words(_plain(p))) >= 0.8 * len(mine) and (title(_plain(p)) or not title(text)) for s in sections for p in re.findall(r'<(?:p\b[^>]*|(?:li|div)[^>]*\bednote"[^>]*)>(.*?)</(?:p|li|div)>', s.get("html", ""), re.S))


WORDS_N = {w: n for n, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
GOAL_AFTER = re.compile(r"\b(?:ahead|in front|led|lead|scored|level|levelled|equalised|goal)\b[^.;]*?\bafter (?:just |only )?(\w+) minutes?\b", re.I)


def wrong_goal_time(text, section_html):
    """The minute a sentence gives a named scorer when the section's goals have him at another, else None (30 Dec 2026: 'Leeds United were ahead after three
    minutes', the handball's minute, over a grid that says Calvert-Lewin 5'). 'After four minutes' may be the 4th or the 5th minute."""
    page = _plain(section_html)
    for w in GOAL_AFTER.findall(text):
        n = int(w) if w.isdigit() else WORDS_N.get(w.lower())
        mins = {int(x) for name in re.findall(r"[A-Z][\w'\u2019-]{3,}", text)
                for run in re.findall(rf"{re.escape(name)} ((?:\d+(?:\+\d+)?'[^,A-Z]*,? ?)+)", page) for x in re.findall(r"(\d+)(?:\+\d+)?'", run)}
        if n and mins and not {n, n + 1} & mins:
            return n
    return None


CLUB_STARTS = set("Bayern Borussia Inter Internazionale Paris Real Atlético Napoli Lecce Juventus Hoffenheim Chelsea Arsenal Liverpool Everton Barcelona Brighton Hull".split())
MATCH_EVENTS = [r"penalt|spot-kick", r"handball|handled", r"\bVAR\b", r"red card|sent off|second yellow", r"free[- ]kick", r"own goal|own net", r"equalis|levell",
                r"concuss", r"woodwork|crossbar|\bpost\b", r"\bwinner\b|winning goal", r"disallow|ruled out|offside"]


def same_fact(text, note, clubs=()):
    """The sentence of a match note that already tells the added sentence's event, else None: the same kind of event with the same minute, the same person or the same
    phrase (queue item 9: 'lengthy VAR checks' twice on 13 Dec; Matt Crooks's handball and penalty twice on 30 Dec)."""
    def of(s):
        low = re.findall(r"[\w'\u2019-]+", s.lower())
        runs = {" ".join(low[i:i + 3]) for i in range(len(low) - 2) if sum(len(w) >= 4 for w in low[i:i + 3]) >= 2}
        people = {re.sub(r"['\u2019]s?$", "", w) for w in re.findall(r"(?<=[\w,'\u2019] )[A-Z][\w'\u2019-]{3,}", s)} - CLUB_WORDS - CLUB_STARTS - NOT_NAMES - set(clubs)
        return people | set(re.findall(r"(\d+)(?:st|nd|rd|th)[- ]minute", s)), runs
    marks, runs = of(text)
    events = [e for e in MATCH_EVENTS if re.search(e, text, re.I)]
    for s in re.split(r"(?<=[.!?])\s+", note):
        m2, r2 = of(s)
        for e in events:
            if re.search(e, s, re.I) and (marks & m2 or any(re.search(e, x, re.I) for x in runs & r2)):
                return s
    return None


def yesterdays(day):
    """Yesterday's sections, so an added sentence is not told two mornings running; [] when there is no such edition."""
    from datetime import timedelta
    from kickoff import render
    try:
        return json.loads((render.DATA_DIR / f"{day - timedelta(days=1)}.json").read_text())["sections"]
    except (OSError, ValueError, KeyError, TypeError):
        return []


# 27 Dec 2026: "The Boston Celtics beat the Miami Heat" (yesterday's result) went in as a Major Event with the reason "Not a final, so should not be added"
NOT_WANTED = re.compile(r"\b(?:should|must|do) not be (?:added|applied|included|used)\b|\bnot a final\b|\bplaceholder\b|\bignore (?:this|it)\b|\bdo not (?:add|apply)\b", re.I)
TITLE = re.compile(r"\b(?:finals?|titles?|champions?|championships?|cup|trophy|medals?|crown(?:ed)?|grand slam|gold)\b", re.I)


def ahead_but_trailing(text, page):
    """The side a sentence puts ahead while the page has it trailing, or None (28 Dec 2026: 'took 4 for 14 to bowl Australia out and put New Zealand ahead on day two'
    under 'New Zealand trail by 119 runs')."""
    for team in set(re.findall(r"([A-Z][a-z]+(?: [A-Z][a-z]+)*) trail by \d", page)):
        if re.search(rf"\b{re.escape(team)}\s+(?:(?:is|are|was|were|went|moved)\s+)?(?:ahead|in front|in the lead|lead|led)\b", text):
            return team
    return None


def unwanted(add):
    """Why an added sentence is refused whatever it says: its own reason says not to add it, or a Major Event that is no final, title or champion. None when fine."""
    if NOT_WANTED.search(add.get("why") or ""):
        return "its own reason says not to add it"
    if add.get("where") == "major" and not (TITLE.search(add.get("text") or "") or DIVISION.search(add.get("text") or "")):
        return "a Major Event is a final, a title or a champion"
    return None


TABLE_PLACE = re.compile(r"\b\d{1,2}(?:st|nd|rd|th) on \d+ points?\b")
MISTAKE = re.compile(r"\bby mistake\b|\bshould be kept\b|\bin error\b", re.I)


def apply(edition, obj, sections, where, wire_items, cands, before_=()):
    """Applies Claude's edits to a tagged copy. Returns (sections, record)."""
    rec = {"applied": [], "rejected": [], "flags": list(obj.get("flags") or [])[:12]}
    clubs = {w for s_ in (sections.values() if isinstance(sections, dict) else sections)       # the words of the clubs on the page ('Eintracht Frankfurt', then 'Frankfurt')
             for t in re.findall(r'<span class="[ha]">([^<]+)</span>', s_.get("html", "")) for w in t.split()}
    players = {}
    for w in wire_items:
        for k, v in (w.get("players") or {}).items():
            players.setdefault(k, v)
    by_id = {c["id"]: c for c in cands}
    chosen = [by_id[s] for s in dict.fromkeys(obj.get("stars") or []) if s in by_id][:MAX_STARS]
    per = {}
    ok_stars = []
    for c in chosen:
        if per.get(c["sport"], 0) < STARS_PER_SPORT:
            per[c["sport"]] = per.get(c["sport"], 0) + 1
            ok_stars.append(c)
    count = [c["sport"] for c in cands]
    most = sum(min(count.count(x), STARS_PER_SPORT) for x in set(count))      # 1 Jan 2027: only NBA candidates, two a sport at most, so three could never be met and the choice was refused
    if ok_stars and len(ok_stars) >= min(3, most):
        if _set_stars(sections, ok_stars):
            rec["applied"].append({"stars": [c["text"] for c in ok_stars]})
            rec["stars"] = ok_stars
    elif obj.get("stars"):
        rec["rejected"].append({"stars": obj["stars"], "why": "not 3-5 valid candidates"})
    for d in (obj.get("drop") or [])[:MAX_DROPS]:
        before = element_text(sections, where, d["id"])
        sec = sections[where[d["id"]]]["id"] if d["id"] in where else ""
        if sec in KEEP_SECTIONS:
            rec["rejected"].append({"drop": before, "why": f"the {sec} section is D's own plan: never edited"})
            continue
        if (before or "").lstrip().startswith("On pole"):     # code removes a pole once its race result is shown (6 Dec: dropped before the race)
            rec["rejected"].append({"drop": before, "why": "a pole stays until its race is run: code removes it then"})
            continue
        if TABLE_PLACE.search(before or ""):                 # 6 Dec dry run: 'United are 18th on 11 points' dropped as 'wrong'; it was right (code checks places against ESPN)
            rec["rejected"].append({"drop": before, "why": "a table place is checked by code against the league table"})
            continue
        if before is not None and re.fullmatch(r"\s*(?:placeholder|todo|tbd|n/?a|none|-+|\.+)?\s*", d.get("why", ""), re.I) or before is not None and any(d["id"] in f_ and MISTAKE.search(f_) for f_ in rec["flags"] if isinstance(f_, str)):
            rec["rejected"].append({"drop": before, "why": "no real reason given, or its own flags call the drop a mistake"})   # 6 Dec: 'placeholder'; 'listed e7 in drop by mistake'
            continue
        if KEEP_WORDS.search(d.get("why", "")):
            rec["rejected"].append({"drop": before, "why": "its own reason says keep it"})
            continue
        if NO_SUPPORT.search(d.get("why", "")):
            rec["rejected"].append({"drop": before, "why": "dropped only for not being in the wire: the wire is not all the news"})
            continue
        if before is not None and _drop(sections, where, d["id"]):
            rec["applied"].append({"drop": before, "why": d.get("why", "")})
        else:
            rec["rejected"].append({"drop": d["id"], "why": "no such item"})
    for a in (obj.get("add") or [])[:MAX_ADDS]:
        src = source_text(sections, where, wire_items, a.get("sources") or [])
        for k in dict.fromkeys(where[x] for x in [a.get("where", "")] + list(a.get("sources") or []) if x in where):
            src += " " + _plain(sections[k]["html"])  # the names and numbers of the sections it goes in and cites (a scorecard's batters)
        src += full_names(src, players)
        ctx = {"titles": headings(sections), "players": players, "clubs": sorted(clubs)}
        problems = check_piece(a.get("text", ""), src, ctx)
        record.add("editor_add", a.get("text", ""), src, ctx, problems)
        if not problems and repeats(a.get("text", ""), sections):
            problems = ["the page already says this"]
        if not problems and repeats(a.get("text", ""), before_):       # 30 Dec: Tom Blundell's second hundred of the series, told again
            problems = ["yesterday's paper said this"]
        if not problems and a.get("where") in where and wrong_goal_time(a.get("text", ""), sections[where[a["where"]]]["html"]):
            problems = ["the goals above it have no goal at that minute"]
        if not problems and a.get("where") in where:
            trailing = ahead_but_trailing(a.get("text", ""), _plain(sections[where[a["where"]]]["html"]))
            if trailing:
                problems = [f"it puts {trailing} ahead, but the page says they trail"]
        if not problems and unwanted(a):
            problems = [unwanted(a)]
        if problems:
            rec["rejected"].append({"add": a.get("text"), "where": a.get("where"), "sources": a.get("sources"), "why": "; ".join(problems)})
        elif _add(sections, where, a, why := []):
            rec["applied"].append({"add": a["text"], "where": a["where"], "why": a.get("why", "")})
        else:
            rec["rejected"].append({"add": a.get("text"), "why": why[0] if why else f"no place {a.get('where')}, or none of its names is in that section"})
    return sections, rec


def headlines_after(headlines, rec):
    """The ping's headlines follow the edits: a new Major Event leads after an F1 or Slam line; a Star headline names the new first Star."""
    out = list(headlines)
    stars = rec.get("stars")
    if stars:
        from kickoff.bigstuff import ping_star
        first = next((ping_star(x) for x in stars if ping_star(x)), None)
        out = [h for h in ([first or "" if h.startswith("Star Of The Night:") else h for h in out]) if h]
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
        sections, rec = apply(edition, obj, [dict(s) for s in tagged], where, wire_items, cands, yesterdays(day))
        record.update({k: v for k, v in rec.items() if k != "stars"})
        new = {**edition, "sections": emptied_out(untag(sections), edition["sections"]), "headlines": headlines_after(edition.get("headlines") or [], rec)}
        return new, record
    except Exception as e:
        record["error"] = f"{type(e).__name__}: {e}"[:300]
        return edition, record


def dump(record):
    return json.dumps(record, ensure_ascii=False, indent=1)
