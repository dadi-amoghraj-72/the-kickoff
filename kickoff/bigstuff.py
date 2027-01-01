"""The Big Stuff: the top block of the edition, picked by code from the stories every sport reports (kickoff/events.py, scored by kickoff/importance.py).

  Key overnight scores     the best stories of the morning, Arsenal's result always first; more lines on a heavy weekend morning, fewer on a quiet one
  Biggest news             transfers, sackings, appointments the football section already collected (with their source links)
  Major injuries           listed clubs' and tracked players' injuries the football section already collected
  Stars Of The Night       up to three individual performances on one 0-100 scale across sports (below the bar: none)
  Major Events             an F1 race or a Grand Slam from the quarter-finals (added by kickoff/order.py)

Everything chosen is explained in `why` for the dev log (never shown on the page): D will judge the ranking for a month and change numbers in importance.py."""
import re

from kickoff import importance
from kickoff import render as r

MAX_NEWS = 3                 # D, 2026-11-13: football's best, the other sports' best, one more
MAX_INJURIES = 2
STARS_MAX, STARS_PER_SPORT, STARS_MILESTONE_MAX = 3, 2, 5
SPORT_HEADER = {"cricket": "Cricket", "nfl": "NFL", "mlb": "MLB", "nba": "NBA", "f1": "F1"}


def names_of(text):
    return {w for w in re.findall(r"\b[A-Z][a-z]{2,}\b", text)}


def dedupe_news(items):
    """The same story from two sources (BBC and ESPN both on one contract) is shown once: an item that shares two or more names with an earlier one is dropped."""
    out = []
    for i in items:
        if not any(len(names_of(i["text"]) & names_of(o["text"])) >= 2 for o in out):
            out.append(i)
    return out


MOVES = re.compile(r"\b(?:signs?|signed|signing|re-signs?|extension|extends?|contract|trade[sd]?|traded|loan(?:ed|s)?|waive[sd]?|waivers|appointed|hired)\b"
                   r"|\bto (?:start|join|become) as\b|\bnamed (?:as )?(?:the )?new\b", re.I)   # 16 Dec: "Verstappen's engineer to start as McLaren chief" sat in Biggest News
CLUB_SALE = re.compile(r"\bpurchase agreement\b|\btakeover\b|\b(?:majority|minority|controlling) stake\b|\bsale of the (?:team|club|franchise)\b", re.I)
MAX_MOVES = 3


def is_move(text):
    """A signing, trade, contract or new job. A club being sold is Biggest News (1 Jan 2027: 'Kushner, Iger sign definitive $12.5B purchase agreement for Lakers' sat in Moves)."""
    return bool(MOVES.search(text) and not CLUB_SALE.search(text))



def top_news(news, limit=MAX_NEWS):
    """Biggest News: football's best record first, then the other sports' best (NFL, NBA, F1, cricket: kickoff/sportsnews.py; D, 2026-11-13), then football's next,
    or the other sports' second when football has no more. Football's team news, transfers and managers are in their own sections only (D, 2026-11-21)."""
    items = dedupe_news(list(news))
    ours, other = [i for i in items if not i.get("us")], [i for i in items if i.get("us")]
    lead = [i for i in other if i.get("lead")][:1]                       # the day's huge story first (D, 2026-11-30)
    other = [i for i in other if i not in lead]
    return (lead + ours[:1] + other[:1] + ours[1:2] + other[1:2] + ours[2:])[:limit]


def select(stories, weekday):
    """The stories that make the list, best first. Arsenal's result ("first") leads; the cap depends on the weekday; a sport is limited to PER_SPORT lines unless the
    story is D's team's or a final (those are never squeezed out); a story under MIN_SCORE is dropped (a quiet morning has fewer lines)."""
    cap = importance.CAP.get(weekday, 5)
    light = not importance.heavy(weekday)
    # Queue 2 (18 Dec 2026): on a light day a followed team's game clears the bar, and a plain Champions League game (no listed club) comes after the rest
    # (9 Dec: Villarreal 4-2 Sabah over Man Utd 1-1 Leipzig; 10 Dec: Lens v Bodø/Glimt over Celtics at Hawks)
    ranked = sorted((s for s in stories if s.get("kind", "result") == "result" and (s["score"] >= importance.MIN_SCORE or s.get("primetime") or (light and s.get("followed")))
                     and not s.get("promote")),   # F1 and tennis have Major Events
                    key=lambda s: (s.get("first") or 9, bool(light and s.get("plain")), -s["score"], s["text"]))       # Arsenal (1), then Arsenal Women (2), then by score
    per, out = {}, []
    for s in ranked:
        n = per.get(s["sport"], 0)
        protected = s.get("mine") or s.get("stage") == "final" or s.get("primetime")      # a prime-time NFL game (Thursday, Sunday, Monday night) always makes it (D, 2026-11-11: MNF was squeezed out)
        if len(out) >= cap and not (protected and len(out) < cap + 3):
            continue
        if n >= importance.PER_SPORT and not protected:
            continue
        per[s["sport"]] = n + 1
        out.append({**s, "why": f"score {s['score']}, {s['stage']}{', mine' if s.get('mine') else ''}, {s['sport']} #{n + 1}"})
    return out


STARS_PER_MATCH = 2      # D, 2026-11-08: one Test's three centuries cannot fill the list


def two_per_match(best):
    """At most two performances from one match: its best, then the best of the other discipline when there is one (a six-for beside a double hundred), else its
    next best. best: sorted best first; performances with no match (NBA, football) pass through."""
    by_match = {}
    for p in best:
        if p.get("match"):
            by_match.setdefault(p["match"], []).append(p)
    keep = set()
    for ps in by_match.values():
        first = ps[0]
        other = next((p for p in ps[1:] if p.get("disc") and p.get("disc") != first.get("disc")), None)
        keep.update(id(p) for p in [first, other or (ps[1] if len(ps) > 1 else None)] if p)
    return [p for p in best if not p.get("match") or id(p) in keep]


def stars(perfs, limit=STARS_MAX):
    """Stars Of The Night (D, 2026-11-05: was one Performance of the Day): up to three individual performances on the common 0-100 scale, each at least PERFORMANCE_MIN, best first (D's own
    players win ties); at most two from one sport, so one sport cannot fill the list."""
    best = sorted((p for p in perfs if p.get("kind") == "perf" and p["score"] >= importance.PERFORMANCE_MIN), key=lambda p: (-p["score"], not p.get("mine", False), p["text"]))
    best = two_per_match(best)
    out, per, per_match = [], {}, {}
    room = lambda p: not p.get("match") or per_match.get(p["match"], 0) < STARS_PER_MATCH  # noqa: E731
    for p in best:
        if len(out) < limit and per.get(p["sport"], 0) < STARS_PER_SPORT and room(p):
            per[p["sport"]] = per.get(p["sport"], 0) + 1
            per_match[p.get("match")] = per_match.get(p.get("match"), 0) + 1
            out.append(p)
    for p in best:                                          # a century or a five-wicket haul always makes it (D, 2026-11-05), up to five stars in all
        if p.get("milestone") and p not in out and len(out) < STARS_MILESTONE_MAX and room(p) and per.get(p["sport"], 0) < STARS_PER_SPORT:   # still two a sport at most (D, 2026-11-30: four cricket Stars)
            per[p["sport"]] = per.get(p["sport"], 0) + 1
            per_match[p.get("match")] = per_match.get(p.get("match"), 0) + 1
            out.append(p)
    return out


def html(stories, stars_=(), news=(), injuries=()):
    """The block's inner html. Empty string when there is nothing at all (a section appears only when it has something in it)."""
    out = ""
    if stories:
        out += "<h3>Key Overnight Scores</h3>" + _grouped(stories)
    moves = [i for i in news if is_move(i.get("text", ""))]          # signings and contracts are not Biggest News (D, 6 Dec: Jessie Bates)
    rest = [i for i in news if i not in moves]
    if rest:
        out += "<h3>Biggest News</h3>" + _list_html(top_news(rest))
    if moves:
        out += "<h3>Moves</h3>" + _list_html(dedupe_news(moves)[:MAX_MOVES])
    if injuries:
        out += "<h3>Major Injuries</h3>" + _list_html(injuries[:MAX_INJURIES])
    if stars_:
        out += "<h3>Stars Of The Night</h3>" + _list_gold(p["text"] for p in stars_)
    return out


def split_story(s):
    """(header, line): 'Champions League', 'Arsenal 2\u20131 Slavia Prague' from the story 'Champions League: Arsenal 2\u20131 Slavia Prague'; a story whose text does not begin with its competition keeps
    the whole text under the competition's name."""
    label = SPORT_HEADER.get(s["sport"])
    if label and s["text"].startswith(label + ": "):          # cricket's competition is "International" or "IPL"; the header is the sport (D, 2026-11-05)
        return label, s["text"][len(label) + 2:]
    comp = s.get("comp") or s["sport"].upper()
    return (comp, s["text"][len(comp) + 2:]) if s["text"].startswith(comp + ": ") else (comp, s["text"])


def _grouped(stories):
    """The sport named once as a header, its games as gold-diamond bullets under it (D, 2026-11-05); the groups in the order of their best story (Arsenal's result leads).
    Football is one sport (D, 2026-11-07): one "Football" header, each competition a smaller label under it. The scores are in gold."""
    groups = {}
    for s in stories:
        head, line = split_story(s)
        if s["sport"] == "football":
            groups.setdefault("Football", {}).setdefault("" if head.lower() == "football" else head, []).append(line)
        else:
            groups.setdefault(head, {}).setdefault("", []).append(line)
    out = ""
    for h, comps in groups.items():
        out += f'<p class="subhead">{r.esc(h)}</p>'
        for comp, lines in comps.items():
            out += (f'<p class="subhead comp">{r.esc(comp)}</p>' if comp else "") + _list_scores(lines)
    return out


SCORE = re.compile(r"^On pole\b"                                         # F1: 'On pole · Lando Norris · ...' (D, 2026-11-08)
                   r"|\d+\u2013\d+(?: \d+\u2013\d+)*"                       # a score: 3\u20131, 33\u201310, tennis sets 6\u20134 7\u20135
                   r"|\d+(?:/\d+)?[d*]? \(\d+(?:\.\d)?\)"                   # a cricket innings: 504 (134.3), 113/1 (35), Kohli's 74* (51)
                   r"|(?<=won by )\d+ (?:runs?|wickets?)")                  # a cricket margin: India won by 5 wickets


def gold_scores(text):
    """The scores of a Key Overnight Scores line in gold (D, 2026-11-07); team names, 'Day 2' and the rest stay plain."""
    return SCORE.sub(lambda m: f'<span class="n">{m.group(0)}</span>', r.esc(text))


def _list_scores(texts):
    return '<ul class="standouts bigstuff">' + "".join(f"<li>{gold_scores(t)}</li>" for t in texts) + "</ul>"


def gold_figures(text):
    """The main figure of a star line in gold (D, 2026-11-06): a cricketer's '111* (171)' or '4/35', and '52 pts', '3 goals' style figures for the other sports; the rest is plain."""
    out = r.esc(text)
    out = re.sub(r"(?<=: )(\*?\d+\*? \(\d+\)|\d+/\d+)", lambda m: f'<span class="n">{m.group(1)}</span>', out, count=1)
    return re.sub(r"(\d+(?:\.\d)?) (pts|reb|ast|stl|blk|goals?|assists?|saves?|passing yards|rushing yards|receiving yards|TD|sacks?|interceptions?)\b", r'<span class="n">\1 \2</span>', out)


def _list_gold(texts):
    return '<ul class="standouts bigstuff">' + "".join(f"<li>{wr_mark(gold_figures(t))}</li>" for t in texts) + "</ul>"


def wr_mark(html):
    """'World record: ' at the start of a line becomes a gold 'WR' (D, 6 Dec: the Olympic short form, clearly marked)."""
    return re.sub(r"^World record: ", '<strong class="wr">WR</strong> ', html)


def _list(texts):
    return '<ul class="standouts bigstuff">' + "".join(f"<li>{r.esc(t)}</li>" for t in texts) + "</ul>"


def _list_html(items):
    """items: [{"text", "link"?, "source"?}]"""
    rows = ""
    for i in items:
        link = f' <a href="{r.esc(i["link"])}">{r.esc(i.get("source") or "source")}</a>' if i.get("link") else ""
        if i.get("lead"):
            ctx = f'<span class="ctx">{r.esc(i["context"])}</span>' if i.get("context") else ""
            rows += f'<li class="lead"><strong>{r.esc(i["text"])}</strong>{ctx}{link}</li>'
        else:
            rows += f"<li>{r.esc(i['text'])}{link}</li>"
    return f'<ul class="standouts bigstuff">{rows}</ul>'


def headlines(stories, limit=3):
    """The Telegram ping's top lines: the first stories, with the sport prefix kept ('Football: ...')."""
    return [s["text"] for s in stories[:limit]]


def ping_star(p):
    """A Star as a headline: never short-course swimming (D, 6-7 Dec), and without the previous record or the meet ('; the previous record: ...')."""
    if re.search(r"short.course", p["text"], re.I):
        return None
    return "Star Of The Night: " + re.split(r"; the previous record|\s\((?:World|European|Commonwealth)[^)]*\)\s*$", p["text"])[0]


def fill_headlines(selected, stories, stars_, limit=3):
    """The Telegram ping's headlines can never be empty (D, 2026-11-05: a quiet Friday sent the date and a link): the key scores first, then the Stars Of The Night, then the best of
    the rest of the finished games even if they are below the bar (that is how the Heat's overtime game would have got there)."""
    out = [s["text"] for s in selected[:limit - 1]]                     # two team scores ...
    top = next((p for p in stars_ if p.get("milestone") and ping_star(p)), None)   # ... then the best milestone Star (a hundred, 150+, ten in a match) in the third slot (D, 2026-11-06)
    if top is not None:
        out.append(ping_star(top))
    for s in selected[limit - 1:limit]:
        if len(out) < limit:
            out.append(s["text"])
    for p in stars_:
        if len(out) < limit and ping_star(p) and ping_star(p) not in out:
            out.append(ping_star(p))
    for s in sorted((x for x in stories if x["text"] not in out), key=lambda x: (-x["score"], x["text"])):
        if len(out) < limit:
            out.append(s["text"])
    return out[:limit]


def lead_sport(stories):
    """Which sport group leads (kickoff/order.py ids). Plain rules from SPEC: D's teams first; among several, the most important stage then the score; else a big
    competition moment (a knockout or playoff story); else None (normal order)."""
    stage_rank = {"final": 4, "knockout": 3, "playoff": 3, "top": 2, "regular": 1}
    mine = [s for s in stories if s.get("mine") and s.get("kind", "result") == "result"
            and not (s["sport"] == "mlb" and s.get("stage") == "regular")]        # baseball never leads in the regular season
    pool = mine or [s for s in stories if s.get("stage") in ("final", "knockout", "playoff") and s["sport"] != "mlb" and s.get("kind", "result") == "result"]
    if not pool:
        return None
    normal = {"football": 0, "cricket": 1, "nba": 2, "nfl": 3, "mlb": 4}          # the normal order of the sports breaks a tie between equally important matches
    best = max(pool, key=lambda s: (stage_rank.get(s["stage"], 0), -normal.get(s["sport"], 9), s["score"]))
    return {"football": "arsenal" if best.get("first") or (best["sport"] == "football" and best.get("mine")) else "football"}.get(best["sport"], best["sport"])


def promoted(stories):
    """Which of 'f1' / 'tennis' had a major moment this morning."""
    return [p for p in ("f1", "tennis") if any(s.get("promote") == p for s in stories)]


def build(events, news=(), injuries=(), weekday=1):
    """Everything the edition needs from the day's events: {"html", "headlines", "lead", "promoted", "majors" ({"f1": text}), "selected", "stars"}."""
    stories = [e for e in events if e.get("kind", "result") == "result"]
    raced = [e["text"] for e in stories if e.get("promote") == "f1"]           # a pole is no longer news once its race is run (D, 2026-11-30)
    stories = [e for e in stories if not (e["text"].startswith("F1: On pole") and any(e["text"].split(" \u00b7 ")[2:3] and e["text"].split(" \u00b7 ")[2] in t for t in raced))]
    selected = select(stories, weekday)
    star_list = stars([e for e in events if e.get("kind") == "perf"])
    major = {p: next(s["text"].split(": ", 1)[-1] for s in stories if s.get("promote") == p) for p in promoted(stories)}
    tops = [x["text"] for x in sorted((x for x in stories if x.get("promote") == "f1" or (x.get("promote") == "tennis" and x.get("stage") == "final")), key=lambda x: -x["score"])][:2]
    rest = fill_headlines(selected, [x for x in stories if x["text"] not in tops], star_list, limit=3 - len(tops))
    headlines = tops + [h for h in rest if h not in tops]          # an F1 race win or a Slam final always leads the ping (D, 2026-11-09: Norris's Brazil win was missing)
    return {"html": html(selected, star_list, news, injuries), "headlines": headlines[:3], "quiet": len(selected) < 3, "lead": lead_sport(stories), "promoted": list(major),
            "majors": major, "selected": selected, "stars": star_list}
