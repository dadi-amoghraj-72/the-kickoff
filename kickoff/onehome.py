"""One home per item (D's rule "an item appears once"; queue item 1, built 23 Dec 2026). Code only, exact matches only, no judgement on prose.

  same_day(edition)      after the editor: a Star that is already Stat Of The Night leaves Stars Of The Night; an NBA Standout that is already a Star
                         (or the Stat) leaves the NBA's Standouts. A heading whose list empties goes too
  fresh(events, prev)    before anything is picked: a performance the previous edition already had as a Star is not a Star again
  last_edition(...)      the newest edition BEFORE the day (never the same day's, so a rebuild does not compare with itself)

Running Stories' two rules (a game already in Teams You Follow; a finished result told once) are in kickoff/morning.py, where the lines are made."""
import json
import re
from datetime import timedelta

from kickoff import bigstuff
from kickoff.morning import _block, plain

LI = re.compile(r"<li[^>]*>.*?</li>", re.S)
STAR_NAME = re.compile(r"^([^:(,]+?)(?: \([^)]*\))?: ")


def last_edition(day, data_dir):
    """The newest saved edition before `day`, or None."""
    for path in sorted(data_dir.glob("????-??-??.json"), reverse=True):
        if path.stem < day.isoformat():
            try:
                return json.loads(path.read_text())
            except Exception:
                return None
    return None


def _html(edition, sid):
    return next((s.get("html", "") for s in (edition or {}).get("sections") or [] if s["id"] == sid), "")


def stars_told(edition):
    """Every Star of an edition as plain text, the one that moved to Stat Of The Night included (kept under "told")."""
    kept = ((edition or {}).get("told") or {}).get("stars")
    return list(kept) if kept is not None else _block(_html(edition, "big-stuff"), "Stars Of The Night")


def star_names(day, data_dir, days=7):
    """The full names of every Star of the editions in the `days` before `day` (never the day's own, so a rebuild does not count its own Stars as told)."""
    out = set()
    for path in data_dir.glob("????-??-??.json"):
        if (day - timedelta(days=days)).isoformat() <= path.stem < day.isoformat():
            try:
                stars = stars_told(json.loads(path.read_text()))
            except Exception:
                continue
            out |= {m.group(1).strip() for m in map(STAR_NAME.match, stars) if m and " " in m.group(1).strip()}
    return out


def fresh(events, prev):
    """The events without the performances the previous edition had as Stars, word for word (10 Dec 2026: Sindarov's game 12 was a Star twice)."""
    old = set(stars_told(prev))
    return [e for e in events if e.get("kind") != "perf" or plain(bigstuff._list_gold([e["text"]])) not in old] if old else events


def _filter_list(html, title, tag, drop):
    """The list under one heading without the lines drop(plain text) says to drop. A line with the editor's sentence under it stays (the sentence needs it)."""
    m = re.search(rf"<{tag}>{re.escape(title)}</{tag}>(<ul[^>]*>)(.*?)</ul>", html, re.S)
    if not m:
        return html
    lines = LI.findall(m.group(2))
    keep = [x for i, x in enumerate(lines) if "ednote" in x[:40] or (i + 1 < len(lines) and "ednote" in lines[i + 1][:40]) or not drop(plain(x))]
    if len(keep) == len(lines):
        return html
    out = html[:m.start()] + (html[m.start():m.start(2)] + "".join(keep) + "</ul>" if keep else "") + html[m.end():]
    return out if out.strip() else html


def is_stat(star, stat_html):
    """Is this Star the performance in Stat Of The Night: the same person and the same big number?"""
    name, big = STAR_NAME.match(star), re.search(r'<span class="big">([^<]+)', stat_html)
    if not name or not big:
        return False
    return name.group(1) in plain(stat_html) and bool(re.search(rf"(?<![\d.]){re.escape(plain(big.group(1)))}(?![\d.])", star))


def same_day(edition):
    """The edition with each performance in one place: Stat, else Stars, else the NBA's Standouts. The Stars are remembered in edition["told"]."""
    stars = _block(_html(edition, "big-stuff"), "Stars Of The Night")
    m = re.search(r'<p class="sotn">.*?</p>', _html(edition, "the-morning"), re.S)
    stat = m.group(0) if m else ""
    sections = []
    for s in edition.get("sections") or []:
        if s["id"] == "big-stuff" and stat:
            s = {**s, "html": _filter_list(s["html"], "Stars Of The Night", "h3", lambda t: is_stat(t, stat))}
        elif s["id"] == "nba" and stars:
            s = {**s, "html": _filter_list(s["html"], "Standouts", "h4", lambda t: "game-winner" not in t and any(t.startswith(x) for x in stars))}
        sections.append(s)
    return {**edition, "sections": sections, "told": {**(edition.get("told") or {}), "stars": stars}}
