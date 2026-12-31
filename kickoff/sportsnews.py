"""The other sports' big news for Biggest News: NFL, NBA, F1 and cricket (D, 2026-11-11: the Kirk Cousins trade; 2026-11-13: Harry Kane's caps record,
F1 seats like Liam Lawson's and Arvid Lindblad's, and the IPL's Hardik Pandya-Arshdeep Singh swap were all missed; Biggest News read football only).

  1. The sources: ESPN's NFL, NBA and F1 news (its own hard news only, type HeadlineNews), BBC Sport and The Guardian on F1 and cricket, and ESPNcricinfo.
     Items of the last LOOKBACK not judged before (state "seen"), without the plain noise: nothing that cites 'sources' (unless the blurb says the deal is done), asks a question, says 'could',
     or is a live blog, a podcast, a video or a column.
  2. Claude picks at most two, most important first (an extraordinary feat in any competition always first; football only for such a feat), that a fan of that sport would call big, and writes one plain sentence for each (checked by code like the
     football news). No Claude: nothing.
  3. Biggest News shows them after football's best item (bigstuff.top_news). A pick Claude marks as the lead (at most one a day, most days none: a story
     that dominates its sport, like Rodgers released after attacking McCarthy) goes first, in bold, with one checked sentence of background (D, 2026-11-30).
One small Claude call a day, only when step 1 finds something."""
import re
from datetime import datetime, timedelta

from kickoff import http, notes, settings
from kickoff.sources import feeds

ESPN = "https://site.api.espn.com/apis/site/v2/sports/{path}/news?limit=50"
SOURCES = {
    "NFL": [("ESPN", "json", "football/nfl")],
    "NBA": [("ESPN", "json", "basketball/nba")],
    "F1": [("ESPN", "json", "racing/f1"), ("BBC Sport", "rss", "https://feeds.bbci.co.uk/sport/formula1/rss.xml"),
           ("The Guardian", "rss", "https://www.theguardian.com/sport/formulaone/rss")],
    "Cricket": [("ESPNcricinfo", "rss", "https://www.espncricinfo.com/rss/content/story/feeds/0.xml"), ("BBC Sport", "rss", "https://feeds.bbci.co.uk/sport/cricket/rss.xml"),
                ("The Guardian", "rss", "https://www.theguardian.com/sport/cricket/rss")],
    # football only for an extraordinary feat at a club or level we do not cover (six goals in a game); football's other news is kickoff/news.py's
    "Football": [("BBC Sport", "rss", "https://feeds.bbci.co.uk/sport/football/rss.xml"), ("The Guardian", "rss", "https://www.theguardian.com/football/rss")],
}
# D, 2026-11-30: an extraordinary feat is told whatever the competition (Sooryavanshi's 53-ball 204 for India A was passed over). Code checks a football pick names one.
FEAT = re.compile(r"\b(world record|record|fastest|first ever|first player|first man|first woman|all-time|history|historic|double hat-trick|"
                  r"(?:five|six|seven|eight|nine|ten|[5-9]|10) goals|\d{2,3}-ball|\d{2,3} points)\b", re.I)
LOOKBACK = timedelta(hours=72)    # once a day can miss a story published just after a run; "seen" stops a story being judged twice
PER_SPORT = 80                    # newest first; Claude reads only headlines and short blurbs, so this stays a small call
MAX_PICKS = 2
# D (2026-11-15: Zimbabwe's coach resigning was not needed): in cricket, a coach or captain story counts only for these sides (or an IPL franchise's). Code checks Claude's pick.
CRICKET_STAFF = re.compile(r"\b(coach\w*|captain\w*|captaincy|skipper)\b", re.I)
CRICKET_SIDES = re.compile(r"\b(india|indian|australia|australian|england|english|south africa|south african|new zealand|ipl)\b", re.I)
OTHER_SIDES = re.compile(r"\b(zimbabwe|afghanistan|bangladesh|sri lanka|west indies|pakistan|ireland|scotland|netherlands|nepal|uae|usa|oman|namibia|canada|kenya|"
                         r"hong kong|papua new guinea|uganda|italy|jersey)\b", re.I)
NOT_YET = re.compile(r"\?|\b(sources?|reportedly|rumou?r\w*|could|would|might|expected|eyes?|eyeing|interest(?:ed)? in|considering|in talks|close to|nears?|"
                     r"set to|poised|likely|on the verge|edges? closer|live|as it happened|verdict|talking points|podcast|quiz|predictions?|ratings|preview|what we learned|explained|q&a|chequered flag|"
                     r"video|in pictures|gallery|highlights)\b|\s\|\s", re.I)        # ' | ' ends a Guardian column's title with its writer's name

# 30 Dec 2026: 'Sources: Warriors land Anthony Davis, ship Draymond Green to Wizards' was thrown out for its first word, and the trade of the season was not in the paper.
SOURCED = re.compile(r"^sources?:\s*", re.I)
DONE = re.compile(r"\b(?:has|have) (?:acquired|traded|signed|re-signed|fired|sacked|hired|released|waived)\b", re.I)


def named(title, blurb):
    """The headline with a person's full name where it has the surname alone and the blurb gives exactly one ('Kushner, Iger sign ...' and 'Businessmen Josh Kushner and
    Bob Iger have', 1 Jan 2027). Careful, for a wrong name is worse than a surname: the first name must not open a sentence ('Can Nortje') nor follow another
    capitalised word inside one ('New Zealand Smith')."""
    from kickoff import editor, news
    word = r"[A-Z][a-z\u00df-\u00ff]+(?:-[A-Z][a-z\u00df-\u00ff]+)?"
    skip = editor.CLUB_WORDS | editor.NOT_FIRST_NAMES | editor.SMALL | set(news.NOT_NAMES)
    firsts = {}
    for sentence in re.split(r"(?<=[.!?])\s+", blurb):
        words = sentence.split()
        for i in range(1, len(words) - 1):
            f_, l_ = words[i], re.sub(r"(?:['\u2019]s)?[,.;:!?]*$", "", words[i + 1])
            if re.fullmatch(word, f_) and re.fullmatch(word, l_) and (i == 1 or not words[i - 1][0].isupper()) and not (words[i + 2:] and words[i + 1] == l_ and words[i + 2][0].isupper()):
                firsts.setdefault(l_, set()).add(f_)
    for last, first in firsts.items():
        f_ = next(iter(first))
        if len(first) == 1 and last not in skip and f_ not in skip and f_ not in title:
            title = re.sub(rf"(?<![\w-])(?<![a-z] ){re.escape(last)}(?![\w-]| [A-Z])", f"{f_} {last}", title, count=1)
    return title


def headline(title, blurb):
    """'Sources: X' is 'X' once the blurb says it has happened ('The Warriors have acquired Anthony Davis'); otherwise it stays, and NOT_YET drops it."""
    return SOURCED.sub("", title) if SOURCED.match(title) and DONE.search(blurb) else title


SYSTEM = """You pick the biggest news of the last few days in the NFL, the NBA, Formula 1 and cricket for a sports fan in Singapore who follows India's
cricket closely and the other sports as a keen fan. Each item is only a headline and a short blurb. You see nothing else, so know nothing else.
Pick at most two items, most important first, and only items that report something that HAS happened and that a fan of that sport would call big:
- a trade or signing of a star (a starting quarterback, an All-Star, an IPL trade of an IPL captain or a star India international), a driver's seat or
  contract for next season, a head coach or team principal appointed or sacked, an NFL offensive or defensive coordinator hired or fired, a national
  captain or head coach appointed, sacked or resigning (in cricket only India, Australia, England, South Africa and New Zealand: never another country's
  coach or captain), a great former international becoming an assistant, batting or bowling coach;
- a historic record or milestone actually reached (most caps, an all-time record, a first ever), or a great player retiring;
- a star speaking about his own big moment or future (an interview or quote piece), only when he is a genuine star or a sensation of the sport (a record
  breaker, an India regular, an All-Star): never an ordinary squad player's feelings;
- an EXTRAORDINARY individual feat, in ANY competition or level, even one this digest does not otherwise follow (an A team, a youth side, a lower league,
  a domestic cup): a world record, a first ever, or a number fans would call insane (a 53-ball double hundred, six goals in one game, a 70-point game).
  Not merely a very good game (a hat-trick, a 40-point night, a fifty). Such a feat ALWAYS goes first and may be the lead. Say the feat itself with its
  figures and where it happened ("Vaibhav Sooryavanshi hit 204 off 53 balls for India A against UAE A, the fastest double hundred in List A cricket").
[Football] items: pick ONLY such an extraordinary feat; all other football news is handled elsewhere.
Depth players, match reports, previews, opinion and anything that might happen are not big. Picking nothing is fine.
ALREADY TOLD lists the stories the fan was told in the last seven days. Never pick an item that is the same story or a follow-up of one of them
(a second article, a reaction, a confirmation, more detail); only a genuinely new event counts (the sacked coach's successor named).
For each pick give "n" (the item's number) and "summary": ONE sentence of at most 30 words in your own words, from the headline and blurb only.
Start with the team or the person and their role, and say plainly what happened: "Mumbai Indians and Punjab Kings have swapped Hardik Pandya and
Arshdeep Singh for IPL 2027." Never copy a run of more than five words. No hype.
LEAD: set "lead" true on at most one pick, and only for a story that dominates its sport this week, the one every fan is talking about (a star
quarterback benched and then released after attacking his coach in public, a champion coach sacked, a record trade, an all-time great retiring). Most days
have no lead: false is the normal answer. For the lead, "context" is ONE sentence of at most 30 words of background that makes the story land (what led
to it), only from the listed items about this same story. Otherwise "context" is ""."""
SCHEMA = {"type": "object", "properties": {"picks": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "summary": {"type": "string"},
                                                                                                                          "lead": {"type": "boolean"}, "context": {"type": "string"}},
                                                                                "required": ["n", "summary", "lead", "context"], "additionalProperties": False}}},
          "required": ["picks"], "additionalProperties": False}


def from_espn(body, source):
    """ESPN's own hard news only (no videos, columns or fantasy pieces), as feed items."""
    out = []
    for a in (body or {}).get("articles") or []:
        if a.get("type") != "HeadlineNews":
            continue
        try:
            published = datetime.fromisoformat(a["published"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        link = ((a.get("links") or {}).get("web") or {}).get("href") or ""
        if a.get("headline") and link:
            out.append({"source": source, "title": headline(a["headline"].strip(), a.get("description") or ""), "text": (a.get("description") or "").strip(), "link": link, "published": published})
    return out


def fetch(get_json=http.get_json, fetch_feeds=feeds.fetch_all):
    """{sport: [feed items]} from every source that answers; a source that fails gives nothing."""
    out = {}
    for sport, srcs in SOURCES.items():
        items = []
        for source, kind, where in srcs:
            try:
                items += from_espn(get_json(ESPN.format(path=where)), source) if kind == "json" else fetch_feeds([(source, "rss", where)])
            except Exception:
                pass
        out[sport] = items
    return out


def candidates(by_sport, now, seen=()):
    """[(sport, item)]: the last LOOKBACK's items not judged before, without the plain noise (live blogs, podcasts, videos, columns, 'could', 'sources'),
    newest first, at most PER_SPORT a sport. Claude decides what actually happened and is big (a word list missed 'Lawson and Lindblad to continue at Racing Bulls')."""
    out = []
    for sport, items in by_sport.items():
        keep = [i for i in items if i["link"] not in seen and timedelta(0) <= now - i["published"] <= LOOKBACK
                and not NOT_YET.search(i["title"])]
        keep.sort(key=lambda i: i["published"], reverse=True)
        out += [(sport, i) for i in list({i["link"]: i for i in keep}.values())[:PER_SPORT]]
    return out


def wanted(sport, item):
    """False for a cricket coach or captain story about another country: it names one, and its headline names none of India, Australia, England, South Africa,
    New Zealand or the IPL ('Sammons resigns as Zimbabwe coach ... returns to South Africa' is Zimbabwe's story)."""
    text = f"{item['title']} {item['text']}"
    return not (sport == "Cricket" and CRICKET_STAFF.search(text) and OTHER_SIDES.search(text) and not CRICKET_SIDES.search(item["title"]))


def check(summary, item):
    """The football news checks (invented names or numbers, copying, length)."""
    from kickoff import news
    return news.check_summary(summary, {**item, "clubs": []})


def names_of(sport, item):
    """The names a story is about, each a run of capitalised words ('Valtteri Bottas', 'Mumbai Indians', 'Cadillac'), without common words."""
    from kickoff import news
    runs = re.findall(r"[A-Z][\w\u00c0-\u024f'\u2019.-]+(?:\s+[A-Z][\w\u00c0-\u024f'\u2019.-]+)*", f"{item['title']} {item['text']}")
    out = set()
    for run in runs:
        words = [w.strip("'\u2019.-").removesuffix("'s").removesuffix("\u2019s") for w in run.split()]
        words = [w for w in words if len(w) > 2 and w not in news.NOT_NAMES and w != sport and not w.isupper()]
        if words:
            out.add(" ".join(words))
    return out


def told_before(sport, item, told):
    """True when the last TOLD_DAYS had this story already: the same sport and two different names in common (D, 2026-11-21: 'Bottas' stay at Cadillac confirmed'
    one morning, 'Valtteri Bottas to race for Cadillac in 2027' the next). A two-word name counts once, so two different trades by the Mumbai Indians are two stories."""
    for t in told:
        if t["sport"] != sport:
            continue
        theirs = {w for n in t["names"] for w in n.split()}
        if sum(1 for n in names_of(sport, item) if set(n.split()) & theirs) >= 2:
            return True
    return False


def feat_told(item, now, stars):
    """True for a feat more than a day old by a player an earlier edition already had as a Star (27 Dec 2026: Fraser-McGurk's record century, a Star on 23 Dec, led
    Biggest News four days later: Claude had been off, so nothing was marked seen, and the feed had re-dated the story). His trade or injury is still news."""
    text = f"{item['title']} {item['text']}"
    return bool(now - item["published"] > timedelta(days=1) and FEAT.search(text) and any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", text) for n in stars))


def find(client, now, st, fetched=None, stars=()):
    """(items for Biggest News, new state, usage). items: [{"text", "link", "source", "us": True}], most important first.
    stars: the names of the last week's Stars (onehome.star_names)."""
    from kickoff import news
    seen = dict((st or {}).get("seen") or {})
    told = [t for t in (st or {}).get("told") or [] if now - datetime.fromisoformat(t["at"]) <= timedelta(days=news.TOLD_DAYS)]
    cands = [(sp, i) for sp, i in candidates(fetched if fetched is not None else fetch(), now, seen)
             if not told_before(sp, i, told) and not feat_told(i, now, stars)]
    none = {"input": 0, "output": 0}
    if not client or not cands:
        return [], {"seen": prune(seen, now), "told": told}, none
    listing = "\n".join(f"{n}. [{sport}] {i['title']} | {i['text'][:300]}" for n, (sport, i) in enumerate(cands, 1))
    said = [f"- [{t['sport']}] {t['text']}" for t in told if t.get("text")]          # D, 2026-11-30: the same story twice (the V8 engines, Haas's seats) is caught by Claude
    if said:
        listing += "\n\nALREADY TOLD:\n" + "\n".join(said)
    obj, usage = notes.call_json(client, SYSTEM, SCHEMA, listing, model=settings.NEWS_MODEL)
    if obj is None:                                        # a failed call judges nothing: tomorrow may try again
        return [], {"seen": prune(seen, now), "told": told}, usage or none
    out = []
    for p in (obj.get("picks") or [])[:MAX_PICKS]:
        n = int(p.get("n") or 0)
        if not 1 <= n <= len(cands):
            continue
        sport, item = cands[n - 1]
        if not wanted(sport, item) or (sport == "Football" and not FEAT.search(f"{item['title']} {item['text']}")):
            continue
        summary = (p.get("summary") or "").strip()
        text = named(item["title"], item["text"])          # D, 2026-12-06: the headline, never a summary (ESPN's description said 'on Thursday night', stale by the morning)
        got = {"text": f"{sport}: {text}", "link": item["link"], "source": item["source"], "us": True}
        if p.get("lead") and not any(o.get("lead") for o in out):         # D, 2026-11-30: the Rodgers release was one line among others; the day's huge story leads
            got["lead"] = True
            ctx = (p.get("context") or "").strip()
            same = " ".join(f"{i['title']}. {i['text']}" for sp, i in cands if sp == sport)      # the background may come from another outlet's item on the same story
            if ctx and not check(ctx, {**item, "text": same}):
                got["context"] = ctx
        out.append(got)
        told.append({"sport": sport, "names": sorted(names_of(sport, item)), "text": text, "at": now.isoformat()})
    for _, i in cands:
        seen[i["link"]] = now.isoformat()
    return out, {"seen": prune(seen, now), "told": told}, usage or none


def prune(seen, now):
    return {k: v for k, v in seen.items() if now - datetime.fromisoformat(v) <= timedelta(days=7)}
