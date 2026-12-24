"""The last look before an edition is published or sent (7 Dec 2026: the check used to run twenty minutes after the message went out).

Code only, a few milliseconds: it reads the finished edition and returns plain lines for anything a reader would see as broken. The lines go into the
message's ⚠ lines and the run log. Holes themselves are filled earlier by the plain fallbacks (kickoff/morning.py); this is the net under them."""
import html as html_lib
import re

from kickoff import render

JUNK = re.compile(r"&lt;/?[a-z]+\s*/?&gt;|\bplaceholder\b|\bundefined\b|\bNaN\b|(?<![\w.])None(?![\w.])|[{}]")


def text_of(html):
    html = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", html or "")
    return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", html))).strip()


def silent(stats):
    """An event of our own calendars that was being played but showed no lines, for the run log and the morning check, never D's message (queue item 8;
    12 Dec 2026: the BWF World Tour Finals were on, Lakshya Sen 3-0, and the page had nothing). Badminton and the darts World Championship."""
    return [f"On but nothing shown: {n}" for n in ((stats or {}).get("around") or {}).get("silent") or []]


MAX_MINUTES = 13       # queue item 5: the median "min read" of the 30 editions to 25 Dec 2026


def too_long(edition):
    """An edition over the reading-time cap, with its longest sections, for the run log and the morning check, which proposes what to cut (queue item 5). Never D's
    message, and nothing is cut by code."""
    minutes = render.minutes_of(edition)
    if minutes <= MAX_MINUTES:
        return []
    size = sorted(((render.word_count(s["html"]), s["title"]) for s in edition["sections"]), reverse=True)[:3]
    return [f"Long read: {minutes} min (cap {MAX_MINUTES}). Longest: " + ", ".join(f"{t} {n} words" for n, t in size)]


def check(edition):
    """Plain lines, empty on a good morning."""
    out = []
    secs = {s["id"]: s.get("html", "") for s in edition.get("sections") or []}
    if list(secs) == ["quiet"]:
        return out
    brief, big, today = secs.get("the-morning", ""), secs.get("big-stuff", ""), secs.get("on-today", "")
    if not brief:
        out.append("Missing today: The Morning Brief")
    else:
        if 'class="lede"' not in brief:
            out.append("Missing today: the opening")
        if "Stars Of The Night" in big and 'class="sotn"' not in brief:
            out.append("Missing today: Stat Of The Night")
        if re.search(r"\b[Yy]our\s+(?:the\s+)?[A-Z]", text_of(brief).replace("Teams You Follow", "")):
            out.append("Check today: The Morning Brief says 'your' before a team")
    if "<li" in today.split("In The Week Ahead")[0] and "Watch Tonight" not in today:
        out.append("Missing today: Watch Tonight")
    if (edition.get("story") or {}).get("picked") == 0 and "stories" not in secs:      # 9-10 Dec 2026: none two mornings running, and nobody was told
        asked = any("no reply" not in w for w in edition["story"].get("why") or ["?"])      # 22 Dec: Claude was unreachable, so nothing was refused
        out.append("Missing today: Story Of The Day (every pick was refused)" if asked else "Missing today: Story Of The Day (no answer from Claude)")
    for sid, html in secs.items():
        raw = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", html)
        m = JUNK.search(re.sub(r"<[^>]+>", " ", raw))
        if m:
            out.append(f"Check today: stray text ('{html_lib.unescape(m.group(0))}') in {sid}")
        if len(text_of(html)) < 30:
            out.append(f"Check today: the {sid} section is empty")
    return out
