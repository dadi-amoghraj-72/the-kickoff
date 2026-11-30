"""The night's newswire for the editor (kickoff/editor.py, D 2026-11-30): what fans are talking about that the page's own data does not carry.

Free ESPN feeds only, read after the edition is built:
  football  for every finished Premier League game and every listed club's game: ESPN's match report (headline and the paragraphs that carry a talking point:
            VAR, a penalty, a handball, a red card, an injury, an apology...) and the headlines ESPN files on the match; every red card, with the kind of card;
  cricket   every match on the page: ESPN's match notes about player changes (a concussion substitute, a player retired hurt).
Each item: {"id": "w3", "text": "..."}. Anything that fails is skipped; the editor works without a wire."""
import html as _html
import re
import time

from . import clubs
from .http import get_json
from .sources import espn

TALK = re.compile(r"\b(VAR|penalt\w*|handball|hand ball|red card|sent off|second yellow|apolog\w*|injur\w*|stretcher\w*|disallowed|ruled out|offside|controvers\w*|"
                  r"incensed|furious|fum\w+|appeal\w*|concussion|record|first time|first ever|hat-trick)\b", re.I)
MAX_PARAS = 4          # talking-point paragraphs kept from one match report
MAX_HEADLINES = 4      # ESPN headlines kept for one match
BUDGET_S = 75          # the whole wire never holds the edition up for longer


def _text(s):
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def football(day, deadline):
    out = []
    for league in espn.LEAGUES:
        if time.monotonic() > deadline:
            break
        try:
            games = espn.recent_results(league, day)
        except Exception:
            continue
        for m in games:
            if time.monotonic() > deadline:
                break
            name = f"{m['home']['name']} {m['home_score']}–{m['away_score']} {m['away']['name']}"
            for r_ in m.get("reds") or []:
                side = m[r_["side"]]["name"] if r_.get("side") in ("home", "away") else ""
                out.append(f"Red card in {name}: {r_['player']} ({side}), {r_['minute']}.")
            listed = clubs.is_listed(m["home"]["id"]) or clubs.is_listed(m["away"]["id"])
            if league != "eng.1" and not listed:
                continue
            try:
                s = get_json(espn.SUMMARY.format(league=league), {"event": m["id"]}, timeout=12)
            except Exception:
                continue
            for c in s.get("commentary") or []:
                t = c.get("text") or ""
                if re.search(r"second yellow|card upgraded|shown the red card", t, re.I):
                    out.append(f"{name}, {(c.get('time') or {}).get('displayValue', '')}: {t}")
            heads = [a.get("headline") for a in ((s.get("news") or {}).get("articles") or [])[:12] if a.get("headline")]
            heads = [h for h in heads if not re.search(r"highlights|tv channel|kick-off time|how to watch|live stream|predictions?\b", h, re.I)]
            mine = [h for h in heads if any(w in h for w in (m["home"]["short"], m["away"]["short"], m["home"]["name"], m["away"]["name"]))]
            for h in mine[:MAX_HEADLINES]:
                out.append(f"ESPN headline on {name}: {h}")
            art = s.get("article") or {}
            if art.get("story"):
                paras = [_text(p) for p in re.split(r"</p>|\n\n", art["story"])]
                keep = [p for p in paras if p and TALK.search(p)][:MAX_PARAS]
                if keep:
                    out.append(f"ESPN match report on {name} (\"{_text(art.get('headline'))}\"): " + " ".join(keep))
    return out


def cricket(page_text, deadline):
    from .sources import espn_cricket
    out = []
    try:
        feed = espn_cricket.Feed()
        matches = feed.matches(lambda d: True)
    except Exception:
        return out
    for m in matches:
        if time.monotonic() > deadline:
            break
        teams = [t.strip() for t in re.split(r" vs? ", (m.get("name") or "").split(",")[0])]
        if len(teams) != 2 or not all(t in page_text for t in teams) or not m.get("series") or not m.get("event"):
            continue
        try:
            s = feed.summary(m["series"], m["event"])
        except Exception:
            continue
        notes = [n.get("text") or "" for n in (s.get("notes") or []) if isinstance(n, dict)]
        for blk in (s.get("matchNotes") or s.get("notes") or []):
            if isinstance(blk, dict) and blk.get("type") == "playerreplacement":
                notes += [_text(" ".join(i.get("text") or [])) for i in blk.get("items") or []]
        for n in _walk_notes(s):
            notes.append(n)
        for n in dict.fromkeys(notes):
            if re.search(r"concussion|replacement|substitute|retired hurt|retired out", n, re.I):
                out.append(f"{teams[0]} v {teams[1]}: {n}")
    return out


def _walk_notes(obj):
    """Every match note ESPN files anywhere in a cricket summary ({"type": "matchnote", "text": ...})."""
    if isinstance(obj, dict):
        if obj.get("type") in ("matchnote", "closeofplay") and isinstance(obj.get("text"), str):
            yield obj["text"]
        for v in obj.values():
            yield from _walk_notes(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_notes(v)


def gather(day, page_text=""):
    """The wire for the edition of `day` (Singapore date): [{"id": "w1", "text": ...}]."""
    deadline = time.monotonic() + BUDGET_S
    items = []
    for fn, args in ((football, (day,)), (cricket, (page_text,))):
        try:
            items += fn(*args, deadline)
        except Exception:
            continue
    items = list(dict.fromkeys(i for i in items if i))
    return [{"id": f"w{n + 1}", "text": t[:1500]} for n, t in enumerate(items)]

