"""Context before results (D, 2026-12-06): an event is introduced the first time it appears, then named with its day after that.

D's page of 2 to 5 Dec had swimming world records "(World Championships, Beijing)" with nothing to say what the event is, how often it is held or how
long it runs. Now the results of one event sit together under one line:
  first day     the event's Wikipedia summary (the page must name the city and the year, checked by code; tense put right)
  later days    "World Championships, Beijing · day 3 of 6" (the day counted from the dates in that summary; without them, from the first day we saw it)
State: {"events": {key: {"first": ISO date, "start": ISO date or None, "end": ISO date or None, "title": page title}}}, kept for 60 days."""
import re
from datetime import date, timedelta

from kickoff import render as r
from kickoff.http import get_json

WIKI_SEARCH = "https://en.wikipedia.org/w/rest.php/v1/search/page"
WIKI_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/{key}"
MONTHS = {m: i for i, m in enumerate(("January February March April May June July August September October November December").split(), 1)}
SUFFIX = re.compile(r"\s*\(([^()]+), ([^()]+)\)(?=\s*(?:<a |$))")          # a line ending '(World Championships, Beijing)'
KEEP_DAYS = 60
SEARCH_HINT = {"swimming": "World Aquatics Swimming Championships 25 m", "athletics": "World Athletics"}


def event_of(text):
    """('World Championships', 'Beijing') from a line ending '(World Championships, Beijing)', else None."""
    m = SUFFIX.search(text)
    return (m.group(1).strip(), m.group(2).strip()) if m else None


def strip_event(text):
    return SUFFIX.sub("", text, count=1)


def dates_in(extract, year):
    """(start, end) from 'from 1 to 6 December 2026' or 'from 28 November to 6 December 2026'; (None, None) if not found."""
    m = re.search(r"\b(\d{1,2})(?: ([A-Z][a-z]+))?(?: (\d{4}))? (?:to|and|–|-) (\d{1,2}) ([A-Z][a-z]+) (\d{4})", extract or "")
    if not m or m.group(5) not in MONTHS:
        return None, None
    end = date(int(m.group(6)), MONTHS[m.group(5)], int(m.group(4)))
    start_month = MONTHS.get(m.group(2) or m.group(5))
    if not start_month:
        return None, None
    start = date(int(m.group(3) or m.group(6)), start_month, int(m.group(1)))
    if start > end:
        start = date(start.year - 1, start.month, start.day)
    return start, end


def present(extract):
    """Wikipedia's 'will be ... are scheduled to take place' read on the day of the event: 'is ... take place'
    ('The 2026 World Championships will be' becomes '... Championships are', not 'is')."""
    text = re.sub(r"\b(Championships|Games|Finals|Series|Trials)( \([^)]*\))? will be\b", r"\1\2 are", extract)
    text = re.sub(r"\bwill be\b", "is", text)
    text = re.sub(r"\b(?:are|is) scheduled to take place\b", "take place", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def first_sentences(text, n=2, max_words=60):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)
    out = ""
    for p in parts[:n]:
        if len((out + " " + p).split()) > max_words and out:
            break
        out = (out + " " + p).strip()
    return out


def find_page(meet, city, sport, year, fetch=None):
    """(title, extract) of the Wikipedia page for this edition of the event: the summary must name the city and the year. None when not found."""
    fetch = fetch or get_json                  # looked up at call time, so tests can stub context.get_json
    queries = [f"{year} {meet} {city}", f"{year} {SEARCH_HINT.get(sport, meet)}", f"{year} {meet} {sport}"]
    tried = set()
    for q in queries:
        try:
            pages = fetch(WIKI_SEARCH, {"q": q, "limit": 4}).get("pages") or []
        except Exception:
            continue
        for p in pages:
            key = p.get("key")
            if not key or key in tried or str(year) not in key:
                continue
            tried.add(key)
            try:
                s = fetch(WIKI_SUMMARY.format(key=key))
            except Exception:
                continue
            ext = s.get("extract") or ""
            if city.lower() in ext.lower() and str(year) in ext:
                return s.get("title") or key.replace("_", " "), ext
    return None


def head_line(meet, city, sport, today, st, fetch=None, brief=False):
    """The line above an event's results, and the state entry. First sight: the Wikipedia intro; after: 'World Championships, Beijing · day 3 of 6'."""
    key = f"{sport}:{meet}:{city}:{today.year}"
    seen = st.get(key)
    if not seen:
        found = find_page(meet, city, sport, today.year, fetch)
        start, end = dates_in(found[1], today.year) if found else (None, None)
        seen = {"first": today.isoformat(), "start": start.isoformat() if start else None, "end": end.isoformat() if end else None,
                "title": found[0] if found else ""}
        if found and not brief:
            return f'<p class="evhead intro">{r.esc(first_sentences(present(found[1])))}</p>', key, seen
        if not brief or not start:
            return f'<p class="evhead">{r.esc(meet)}, {r.esc(city)}</p>', key, seen
        st = {**st, key: seen}                       # brief: no introduction, straight to 'Short-course World Championships, Beijing · day 3 of 6'
        seen = st[key]
    start = date.fromisoformat(seen["start"]) if seen.get("start") else date.fromisoformat(seen["first"])
    n = (today - start).days + 1
    of = ""
    if seen.get("start") and seen.get("end"):
        total = (date.fromisoformat(seen["end"]) - start).days + 1
        of = f" of {total}" if n <= total else ""
    day_txt = f" · day {n}{of}" if n >= 1 else ""
    return f'<p class="evhead">{r.esc(meet)}, {r.esc(city)}{day_txt}</p>', key, seen


def group(lis, sport, today, st, fetch=None):
    """lis: the sport's list items (html). Items of one event go under its line, the event's name taken off each item; the rest stay as they are.
    Returns (html body, new state)."""
    new = {k: v for k, v in (st or {}).items() if (today - date.fromisoformat(v["first"])).days <= KEEP_DAYS}
    order, groups, loose = [], {}, []
    for li in lis:
        ev = event_of(re.sub(r"<[^>]+>", "", li).replace("&#x27;", "'").replace("&amp;", "&"))
        if not ev:
            loose.append(li)
            continue
        if ev not in groups:
            order.append(ev)
            groups[ev] = []
        groups[ev].append(SUFFIX.sub("", li.replace("</li>", ""), count=1) + "</li>")
    html = ""
    for ev in order:
        short = all(re.search(r"short.course", g, re.I) for g in groups[ev])    # D, 6 Dec: short-course swimming matters little; its records only, no introduction
        line, key, entry = head_line(ev[0], ev[1], sport, today, new, fetch, brief=short)
        if short:
            line = line.replace(f">{r.esc(ev[0])},", f">Short-course {r.esc(ev[0])},", 1)
        new[key] = entry
        html += line + '<ul class="standouts">' + "".join(groups[ev]) + "</ul>"
    if loose:
        html += '<ul class="standouts">' + "".join(loose) + "</ul>"
    return html, new
