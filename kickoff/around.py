"""Around The Sporting World and the Story Of The Day (checkpoint 12): the major events of the sports we do not cover in full (SPEC.md, "Around the sporting world").

Structured results from ESPN (rugby internationals, numbered UFC events) are written by code; golf (kickoff/golf.py) and badminton (kickoff/badminton.py) have their own tables. Everything else is picked from the news feeds
(kickoff/sources/other_sports.py): code narrows the last 36 hours' headlines to those about a covered event, or about an Indian or Southeast Asian athlete in the later rounds
(the spotlight rule); Claude then sorts each as a result, news or neither and writes one sentence in its own words, checked like every other note. Without Claude the source's
own headline is shown under a link, but only when it reads like a result. Each line carries its source link. A quiet day shows nothing, and a sport with nothing is not listed.

Story Of The Day (D, 2026-11-22; it was Interesting Stories, three to five picks): the one most interesting story across everything read, two or three sentences in our own
words with the link; Claude only (no Claude, no story), never one
already featured in the last week."""
import json
import re
from datetime import datetime, timedelta, timezone

from kickoff import athletics, badminton, chess_live, context, darts, golf, importance, majors, notes, record, rugbytables, rwc, settings, wrap
from kickoff import ufc as ufc_mod
from kickoff import ufcrank
from kickoff import render as r
from kickoff.sources import other_sports
from kickoff.sources.other_sports import RUGBY_LEAGUES

# Multi-sport Games (D, 2026-11-08: the Youth Olympics were on and the page only had one line that did not even name its sport). While one is on, Other Sports opens with it:
# its name, host and day, then its lines, each starting with its sport. Only Games whose dates are fixed are listed; add the next ones when they are.
GAMES = [("Youth Olympic Games", "Dakar", "2026-10-31", "2026-11-13"),
         ("Olympic Games", "Los Angeles", "2028-07-14", "2028-07-30"),
         ("Paralympic Games", "Los Angeles", "2028-08-15", "2028-08-27"),
         ("Winter Olympic Games", "French Alps", "2030-02-01", "2030-02-17")]


def games_on(day):
    """(name, host, day number, days in all, last day) for a Games on `day` (a date in Singapore), or None."""
    from datetime import date as date_
    for name, host, a, b in GAMES:
        start, end = date_.fromisoformat(a), date_.fromisoformat(b)
        if start <= day <= end:
            return name, host, (day - start).days + 1, (end - start).days + 1, end
    return None


def games_html(on):
    name, host, n, total, end = on
    return f'<p class="games-sub">{r.esc(host)} \u00b7 Day {n} of {total} \u00b7 until {end:%a} {end.day} {end:%b}</p>'


RECENT = timedelta(hours=36)                                 # feed items
RESULTS_RECENT = timedelta(days=3)                              # rugby results: a skipped day is caught up (each is shown once)
PER_SPORT = 3                 # lines per sport (athletics and swimming: RECORD_LINES)
MAX_CANDIDATES = 20           # headlines sent to Claude in one call
STORY_POOL = 40
STORY_DAYS = 7
TOLD_DAYS = 7                 # feed lines remembered so the same result is not told twice

# (key, heading, sport words, the events that count). Sport words keep "world championships" from matching the wrong sport.
RULES = [
    ("golf", "Golf", r"\bgolf|\bpga\b|\blpga\b|ryder cup|solheim cup", r"ryder cup|solheim cup"),
    ("badminton", "Badminton", r"badminton|shuttler|\bbwf\b", r"world championships?|world tour finals|super ?(1000|750)|all england|indonesia open|china open|malaysia open|japan open"),
    ("athletics", "Athletics", r"athletics|diamond league|sprinter|world athletics", r"diamond league|world (athletics )?(indoor )?championships?"),
    ("handball", "Handball", r"handball", r"world championships?|european championships?|euros?\b|champions league|final four"),
    ("hockey", "Field hockey", r"field hockey|(?<!ice )\bhockey\b|\bfih\b", r"pro league|world cup|asia cup|champions trophy|nations cup|asian games|olympic"),
    ("chess", "Chess", r"\bchess\b|\bfide\b|grandmaster", r"world (chess )?championship|candidates|olympiad|tata steel|norway chess|grand chess tour|sinquefield|women'?s world"),
    ("darts", "Darts", r"\bdarts?\b|\bpdc\b", r"world (darts )?championship|world matchplay|grand slam of darts|premier league|ally pally|alexandra palace"),
    ("games", "Multi-sport games", r"games|olympic|olympics", r"\b(asian|sea|southeast asian|commonwealth|olympic|paralympic|youth olympic) games\b|\bolympics\b"),
    ("womens-football", "Women's football", r"\b(football|soccer|wwc)\b", r"women'?s (world cup|euro)|\bwwc\b"),      # a football word: a 'women's World Cup slalom' is skiing (D, 2026-11-15)
    # D (2026-11-15): other sports' World Cups and world championships are interesting (alpine skiing, cycling, archery...), shown under one heading, each line starting with its
    # sport and saying what the event is. Last, so a sport with its own heading above keeps it.
    ("worldcups", "World Cups", r"world cup|world championships?", r"world cup|world championships?"),
]
DARTS_STAR_AVG = 100          # a three-dart average this high is a Star Of The Night
ORDER = ["rugby", "golf", "ufc", "badminton", "athletics", "swimming", "handball", "hockey", "chess", "darts", "games", "womens-football", "worldcups", "spotlight"]
LEAD = {"games", "worldcups"}      # lines that start with their sport ("Alpine skiing: ...")
HEADING = {"rugby": "Rugby", "ufc": "UFC", "spotlight": "Spotlight", "swimming": "Swimming", **{k: h for k, h, _, _ in RULES}}
RECORD_LINES = {"athletics": 5, "swimming": 5}      # world records, close finishes, world leads and meeting records (kickoff/athletics.py): more room than a feed sport

# The spotlight rule: an Indian or Southeast Asian athlete reaching a semi-final, final or podium at a notable event gets a line even below the usual bar.
SPOT_PLACE = re.compile(r"\b(india|indian|singapore|singaporean|malaysia|malaysian|indonesia|indonesian|thailand|thai|philippines|filipino|vietnam|vietnamese)\b", re.I)
SPOT_NAMES = re.compile(r"\b(sindhu|satwik|chirag shetty|lakshya sen|prannoy|treesa jolly|gayatri gopichand|neeraj chopra|gukesh|praggnanandhaa|arjun erigaisi|koneru humpy|divya deshmukh|vaishali|"
                        r"manu bhaker|sreeshankar|avinash sable|loh kean yew|carlos yulo|joseph schooling|ng on yee|jonatan christie|anthony ginting|kunlavut vitidsarn)\b", re.I)
SPOT_STAGE = re.compile(r"semi-?final|\bfinal\b|\bmedal|podium|bronze|silver|\bgold\b|\btitle\b|champion|crowned|wins?\b|won\b", re.I)
# D (2026-11-08): India and Singapore reaching a semi-final or final, or a medal, in any of these sports' tournaments gets a line even when the event is not on the list above
# (at most two lines a sport, like every feed line): India's hockey team won the Asian Champions Trophy at home and nothing said so.
OURS = re.compile(r"\b(india|indian(?! wells)|indians|singapore|singaporean)\b", re.I)
OURS_STAGE = re.compile(r"semi-?finals?|\bfinals?\b|\bgold\b|\bsilver\b|\bbronze\b|\bmedal|\btitle\b|\bchampions?\b|\bcrowned\b|\blift(s|ed)?\b", re.I)
NOT_SPOT = re.compile(r"\b(cricket|ipl|test match|odi|t20|football|premier league|nba|nfl|formula|f1|tennis|rugby|golf)\b", re.I)    # sports we cover in full elsewhere
RESULT = re.compile(r"\b(wins?|won|beats?|beat|defeats?|champion|title|crowned|claims?|retains?|seals?|clinch|secures?|medal|gold|silver|bronze|reaches?|into the final|semi-?final|"
                    r"knockout|thrash|stun|triumph|victory|lifts?)\b", re.I)
MAJORS = re.compile(r"masters tournament|pga championship|u\.?s\.? open|the open championship|chevron championship|women'?s pga|evian|women'?s open|ryder cup|solheim cup", re.I)
# Without Claude (plain mode) a headline needs an outcome verb, not just a medal word: "Olympic gold stolen" and "Asian Games gold boosts a basketball season" are not results.
STRICT = re.compile(r"\b(wins?|won|beats?|defeats?|champions?|crowned|claims? (?:the )?(?:title|gold|silver|bronze|crown)|retains?|clinch\w*|secures?|lifts?|reaches? (?:the )?(?:\w+ )?final|into the final|storms into|triumph|victory|thrash\w*|stuns?)\b", re.I)
NEGATIVE = re.compile(r"\b(stolen|theft|robbery|burgled|arrested|funeral|obituary|tribute)\b", re.I)         # in the news, but not sport
NEWS = re.compile(r"\b(withdraws?|withdrawn|ruled out|banned|ban\b|retires?|retirement|confirmed|confirms|doping|injur\w+|suspended)\b", re.I)
EXCLUDE = {"games": re.compile(r"medall?ists?\b|\bstolen\b|\bformer\b|\blegend|\bdoping\b|\bwhereabouts\b", re.I),      # a past medallist in the news is not the Games being played
           "worldcups": re.compile(r"\b(football|soccer|fifa|rugby|golf|badminton|chess|darts|field hockey|handball|athletics|swimming)\b", re.I),
           "hockey": re.compile(r"\bice hockey\b|\bnhl\b|\biihf\b", re.I)}     # D, 2026-11-22: a women's ice hockey world final showed under Field hockey; it goes to World Cups   # those have their own rules or sections
# D (2026-11-15: Andreeva's WTA Finals semi-final showed up under Multi-sport games): a sport we cover in full in its own section never comes from these feeds.
COVERED = re.compile(r"\b(tennis|wta|atp|cricket|ipl|formula (?:1|one)|f1|nba|nfl|mlb|premier league)\b", re.I)
# D (2026-11-05): the feed headlines were tabloid noise (a Facebook post with emojis). Now: only these outlets, only for sports that have no structured source of their own, only when Claude has
# written a checked sentence (no Claude, no feed lines), at most two a sport, and no 'Spotlight' section.
WHITELIST = re.compile(r"\b(bbc|guardian|espn|straits times|the hindu|chessbase)\b", re.I)
NO_FEED = {"badminton", "golf", "ufc", "spotlight"}
FEED_PER_SPORT = 2
KINDS = ["result", "news", "none"]

SYSTEM = """You sort and summarise sports news items for The Kickoff, a personal daily digest. Each item is only a headline and a short blurb from BBC Sport, The Guardian,
ChessBase or Chess.com. You see nothing else, so know nothing else.

For every item choose one "kind":
- result: the text says a named person or team has won, lost, reached a stage or claimed a title or medal in a major event, and the outcome is DONE.
- news: a major, concrete development (a star withdraws, a champion retires, a host or date is confirmed, a ban). Not opinion, not speculation, not a preview.
- none: anything else. Previews, opinion, interviews, "could" and "may", lists, and anything you are unsure about are "none". When in doubt, "none".

For result and news give a "summary": ONE sentence of at most 30 words in your own words, using only the headline and blurb; add nothing from memory; never copy a run of more than
five words; no hype, no emojis. Give the context a reader new to the sport needs: name the event in plain words (the season's first women's slalom
at Levi, the road cycling world championships) and, when the text says it, why the result matters (a first career win, the overall lead). Also give "sport": the sport the item is about, in one or two words with a capital letter (Badminton, Athletics, Swimming, Field hockey, Alpine skiing), only when
the headline or blurb says it or names its event; otherwise "". Return one entry per item, using the item's link as its id.

You may also get "already_reported": what the digest said on the last few mornings. An item that reports the SAME result or news again (another outlet, a later
write-up, the same match told differently) is "none". A new result involving the same people (the next round, another match) is new."""
SCHEMA = {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {
    "link": {"type": "string"}, "kind": {"type": "string", "enum": KINDS}, "summary": {"type": "string"}, "sport": {"type": "string"}}, "required": ["link", "kind", "summary", "sport"], "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False}

STORY_SYSTEM = """You pick the Story Of The Day for The Kickoff, a personal daily sports digest read by one fan in Singapore, from a numbered list of headlines and blurbs.
Pick the ONE story a keen sports fan would most want to tell a friend about: a human-interest story, a surprise, a record, a feature or big non-routine news from any sport.
Skip match reports and results (the digest already has them), previews, routine transfer talk, gossip and anything you are unsure about. Write TWO or THREE sentences
(at most 60 words) in your own words from the headline and blurb only (every name, place and capitalised word must be in that headline or blurb; the fact checker refuses any other), adding nothing from memory and never copying a run of more than five words. No hype, no emojis.
Never name or mention the outlet, the report or the headline ("The Athletic reports", "according to"): tell the story itself (D, 2026-12-06).
Return the item's number and the text. If nothing is genuinely interesting, return no pick."""
OUTLET_TALK = re.compile(r"\b(The Athletic|ESPN|BBC|Guardian|Sky Sports|Reuters|AP|headlines?|according to|reportedly|reports? (?:say|says|said|that)|is reported)\b", re.I)
STORY_SCHEMA = {"type": "object", "properties": {"picks": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "text": {"type": "string"}},
                "required": ["n", "text"], "additionalProperties": False}}}, "required": ["picks"], "additionalProperties": False}


# ---- Structured sports (code only) ---------------------------------------------------------------

def _utc(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def rugby(source, now, fails=None):
    """Finished internationals and World Cup matches of the last 39 hours: [('Ireland 43–21 Scotland (Six Nations)', unique id)]."""
    out = []
    for league, name in RUGBY_LEAGUES.items():
        try:
            events = source.rugby(league).get("events", [])
        except Exception:
            (fails if fails is not None else []).append("rugby")
            continue
        for e in events:
            try:
                c = e["competitions"][0]
                if e["status"]["type"].get("name") != "STATUS_FINAL" or not (timedelta(0) <= now - _utc(e["date"]) <= RESULTS_RECENT):
                    continue
                side = {x["homeAway"]: x for x in c["competitors"]}
                out.append((f"{side['home']['team']['displayName']} {int(side['home']['score'])}–{int(side['away']['score'])} {side['away']['team']['displayName']} ({name})", f"rugby:{e['id']}"))
            except (KeyError, ValueError, TypeError, IndexError):          # one odd event costs only itself
                continue
    return out


def rwc_block(source, year, rugby_shown, now):
    """The Rugby World Cup's tables for this morning: the pools of the sides that played (their names are in the result lines), the third-placed race and the
    knockouts (kickoff/rwc.py decides which). Its scoreboard for the knockout window gives the knockout scores."""
    t = rwc.TOURNAMENTS[year]
    standings = source.rugby_table_of(rwc.LEAGUE, year)
    names = " ".join(x for x in rugby_shown if x.endswith(f"({RUGBY_LEAGUES[rwc.LEAGUE]})"))
    played = [letter for letter, rows in rwc.pools(standings).items() if any(row["team"] in names for row in rows)]
    events = []
    for day in rwc.knockout_days(year, now):              # one call per knockout day already begun (ESPN gives no range for rugby); a day that fails is only that day
        try:
            events += source.rugby_on(rwc.LEAGUE, day).get("events", [])
        except Exception:
            pass
    return rwc.block(year, standings, events, now, played,
                     details=lambda eid: rwc.match_detail(source.rugby_summary(rwc.LEAGUE, eid), source.rugby_plays(rwc.LEAGUE, eid)))


# ---- Feed items -----------------------------------------------------------------------------------

def sport_of(item):
    """(sport key, spotlight?) for a headline, or (None, False) when it is about no covered event."""
    text = f"{item['title']} {item['text']}"
    if NEGATIVE.search(text):
        return None, False
    for ours in (False, True):                          # a covered event first (a Youth Olympics silver is the Games, not badminton); then India and Singapore finals anywhere
        for key, _, words, events in RULES:
            hit = (OURS.search(text) and OURS_STAGE.search(text)) if ours else re.search(events, text, re.I)
            if re.search(words, text, re.I) and hit and not (key in EXCLUDE and EXCLUDE[key].search(text)):
                return key, bool(SPOT_PLACE.search(text) or SPOT_NAMES.search(text))
    if (SPOT_PLACE.search(text) or SPOT_NAMES.search(text)) and SPOT_STAGE.search(text) and not NOT_SPOT.search(text):
        for key, _, words, _e in RULES:
            if re.search(words, text, re.I):
                return key, True
        if SPOT_NAMES.search(text):
            return "spotlight", True
    return None, False


def english(title):
    """True when the headline is (almost) all Latin letters: Google News also finds Korean, Vietnamese and other-language outlets, which the digest does not use."""
    letters = [c for c in title if c.isalpha()]
    return not letters or sum(1 for c in letters if c.isascii()) / len(letters) >= 0.9


def candidates(items, now, seen=()):
    """Fresh headlines (36 hours, not shown before) about a covered event: [{**item, "sport", "spotlight"}], newest first."""
    seen = set(seen)
    out, titles = [], set()
    for i in items:
        if i["link"] in seen or not (timedelta(0) <= now - i["published"] <= RECENT) or not english(i["title"]):
            continue
        key = re.sub(r"[^a-z0-9]", "", i["title"].lower())[:60]          # the same story from two outlets (or twice from one search) is one candidate
        if key in titles:
            continue
        titles.add(key)
        key, spot = sport_of(i)
        if COVERED.search(f"{i['title']} {i['text']}"):
            continue
        if key in NO_FEED or not WHITELIST.search(i["source"]):
            continue
        if key and (RESULT.search(i["title"]) or NEWS.search(i["title"])):            # a preview or a feature is not a result; Claude then sorts the rest
            out.append({**i, "sport": key, "spotlight": spot})
    return out[:MAX_CANDIDATES]


def check_summary(summary, item):
    facts = {"headline": item["title"], "blurb": item["text"], "clubs": [], "source": item["source"], "length": notes.TIERS["news"][0]}
    problems = notes.check_note(summary, facts)
    if notes.copied_run(summary, [item["title"], item["text"]]):
        problems.append("copies a run of six or more words from the source")
    return problems


def classify(client, cands, told=()):
    """({link: {"kind", "summary"}}, usage) for the candidates Claude kept (result or news); a summary that fails its checks twice is None (the headline is shown instead)."""
    if not cands:
        return {}, {"input": 0, "output": 0}
    by_link = {c["link"]: c for c in cands}
    pending = [{"link": c["link"], "source": c["source"], "headline": c["title"], "blurb": c["text"]} for c in cands]
    out, total = {}, {"input": 0, "output": 0}
    for attempt in (1, 2):
        extra = "" if attempt == 1 else "Your earlier summaries for these items broke a rule (see problems). Rewrite them, or choose kind none if the text cannot support them.\n"
        already = ("already_reported:\n" + "\n".join(f"- {t}" for t in told) + "\n\n") if told else ""
        obj, usage = notes.call_json(client, SYSTEM, SCHEMA, already + extra + "Items:\n" + json.dumps(pending, ensure_ascii=False, indent=1), model=settings.NEWS_MODEL)
        total = {k: total[k] + usage[k] for k in total}
        redo = []
        for x in (obj or {}).get("items", []) if isinstance(obj, dict) else []:
            item = by_link.get(x.get("link"))
            if not item:
                continue
            if x.get("kind") not in ("result", "news"):
                out[item["link"]] = {"kind": "none", "summary": None}
                continue
            problems = check_summary(x.get("summary", ""), item)
            if problems:
                out[item["link"]] = {"kind": x["kind"], "summary": None}
                redo.append({**next(p for p in pending if p["link"] == item["link"]), "problems": problems})
            else:
                out[item["link"]] = {"kind": x["kind"], "summary": x["summary"].strip(), "sport": sport_named(x.get("sport", ""), item), "named": (x.get("sport") or "").strip()}
        pending = redo
        if not pending:
            break
    return out, total


def sport_named(sport, item):
    """Claude's sport for an item, kept only when the headline or blurb backs it (the word itself, or a word of it); '' otherwise. Never from memory."""
    sport = (sport or "").strip()
    text = f"{item['title']} {item['text']}".lower()
    words = [w for w in re.findall(r"[a-z]+", sport.lower()) if len(w) > 3]
    return sport[:1].upper() + sport[1:] if sport and words and any(w[:5] in text for w in words) else ""


def line_html(text, link=None, source=None, split=False, lead=""):
    """One list item. split=True (a line of several results, 'Title: a; b; c') puts the title in bold and each result on its own line, so it reads on a phone."""
    tail = f' <a href="{r.esc(link)}" rel="noopener">{r.esc(source)}</a>' if link else ""
    if split and "; " in text and ": " in text:
        head, rest = text.split(": ", 1)
        body = f"<strong>{r.esc(head)}</strong>" + "".join(f"<br>{r.esc(part)}" for part in rest.split("; "))
        return f"<li>{body}{tail}</li>"
    if lead == "World record":                         # a gold 'WR' (D, 6 Dec)
        return f'<li><strong class="wr">WR</strong> {r.esc(text)}{tail}</li>'
    return f"<li>{f'<strong>{r.esc(lead)}:</strong> ' if lead else ''}{r.esc(text)}{tail}</li>"


# ---- Stories ----------------------------------------------------------------------------------------

STORY_TRIES = 4                                        # as many as the opening (9-10 Dec 2026: two tries refused, no Story Of The Day two mornings running)
STORY_PER_SOURCE = 4                                   # D, 2026-12-01: no Story Of The Day for ten days; the 40 newest items were nearly all one US outlet
NOT_A_STORY = re.compile(r"promo code|\bbet \$|betting|odds|sportsbook|fantasy|\bpicks?\b|predictions?|how to watch|live stream", re.I)


OUTLETS = {"조선일보": "Chosun Ilbo", "중앙일보": "JoongAng Ilbo", "한겨레": "Hankyoreh", "연합뉴스": "Yonhap"}


def outlet(source):
    """The outlet's name as an English reader knows it (12 Dec 2026: the Story Of The Day's link read '조선일보'). An unknown name not in Latin letters reads 'Source'."""
    return OUTLETS.get(source) or (source if english(source) else "Source")


def story_pool(items, now, shown):
    """Up to STORY_POOL items of the last 48 hours, at most STORY_PER_SOURCE from one outlet, outlets taken in turn (newest first within each), betting and
    tipping items left out."""
    fresh = [i for i in items if i["link"] not in shown and timedelta(0) <= now - i["published"] <= timedelta(hours=48) and not NOT_A_STORY.search(i["title"])]
    by_source = {}
    for i in fresh:
        by_source.setdefault(i["source"], []).append(i)
    pool = []
    for k in range(STORY_PER_SOURCE):
        pool += [lst[k] for lst in by_source.values() if len(lst) > k]
    return pool[:STORY_POOL]


RESULT_WORDS = re.compile(r"\b(?:beat|beats|defeat\w*|def\.|won|wins|drew|draw|knock\w* out|stops?|stopped|submit\w*|outpoint\w*)\b", re.I)


def already_a_result(text, page):
    """A story that is only a result already on the page (6 Dec 2026: 'Kopylov beat Adesanya' as Story Of The Day, under the UFC block's own line):
    a result word and two of its names both in our results."""
    names = {w for w in re.findall(r"\b[A-Z][a-zà-ÿ'’-]{3,}\b", text) if w not in notes.STARTERS_TITLE}
    return bool(RESULT_WORDS.search(text)) and len([w for w in names if re.search(rf"\b{re.escape(w)}\b", page)]) >= 2


NOT_A_PERSON = {"World", "Cup", "Championship", "Championships", "Open", "Grand", "Slam", "Prix", "Series", "Federation", "International", "Chess", "Tour",
                "Final", "Finals", "Masters", "Olympic", "Olympics", "Games", "National", "Super", "Bowl", "League", "Premier", "Women", "Men", "The", "New"}


def full_names(text):
    """Two capitalised words in a row that look like a person ('Javokhir Sindarov'), not a competition ('World Cup')."""
    return {f"{a} {b}" for a, b in re.findall(r"(?=\b([A-Z][\w'’-]+) ([A-Z][\w'’-]+)\b)", text) if a not in NOT_A_PERSON and b not in NOT_A_PERSON}


def told_before(text, told):
    """The full name a story shares with one told in the last TOLD_DAYS (16 Dec 2026: Sindarov's world title, won 10 Dec and told 11-13 Dec, came back as
    the Story Of The Day), or None."""
    mine = full_names(text)
    return next((n for t in told for n in sorted(mine & full_names(t))), None)


def stories(client, items, now, shown, log=None, page="", told=()):
    """(picks [{"text", "link", "source"}], usage): one interesting story, or none. Each text is checked against its own headline and blurb.
    `log` (a list) gets why there is none, so a silent morning shows in the edition's record (D's page had none 22 Nov - 1 Dec and nobody saw why)."""
    log = log if log is not None else []
    pool = story_pool(items, now, shown)
    if not client or not pool:
        log.append("no Claude" if not client else f"empty pool ({len(items)} items, none fresh)")
        return [], {"input": 0, "output": 0}
    listing = "\n".join(f"{n}. [{p['source']}] {p['title']} — {p['text']}" for n, p in enumerate(pool, 1))
    prompt = "Items:\n" + listing
    usage = {"input": 0, "output": 0}
    out, first = [], None
    for attempt in range(STORY_TRIES):                 # retries with the reasons (D, 2026-12-01: a good pick was lost to one word)
        obj, u = notes.call_json(client, STORY_SYSTEM, STORY_SCHEMA, prompt, model=settings.NEWS_MODEL)
        usage = {k: usage[k] + (u or {}).get(k, 0) for k in usage}
        problems = []
        for x in (obj or {}).get("picks", []) if isinstance(obj, dict) else []:
            if not (1 <= x.get("n", 0) <= len(pool)):
                continue
            p = pool[x["n"] - 1]
            again = told_before(f'{x["text"]} {p["title"]} {p["text"]}', told)
            first = first or (None if again else p)
            facts = {"headline": p["title"], "blurb": p["text"], "clubs": [], "source": p["source"], "length": notes.TIERS["standard"][0],
                     "page": page}          # 14 Dec: "James Wade" was refused, though Greaves beat him on our own darts table; a name on the page is checked data
            run = notes.copied_words(x["text"], [p["title"], p["text"]])
            # 16 Dec: four tries all said "out in the first round of", refused each time without being told which words, so the story was lost
            bad = notes.check_note(x["text"], facts) + ([f'it copies the words "{run}" from the item: say that part differently'] if run else [])
            if again:
                bad.append(f"{again} was in the paper on an earlier morning this week: pick a story about someone else")
            if page and already_a_result(x["text"], page):
                bad.append("it is a result already on the page: pick a story, not a score")
            if OUTLET_TALK.search(x["text"]) or (p.get("source") and p["source"].lower() in x["text"].lower()):
                bad.append("it names the outlet or the report: tell the story itself")      # D, 2026-12-06
            record.add("story", x["text"], facts, {"n": x["n"]}, bad)      # kept in data/claude_log, so a refused story can be judged the next morning
            if not bad:
                out.append({"text": x["text"].strip(), "link": p["link"], "source": outlet(p["source"])})
            else:
                problems.append(f"Item {x['n']}: " + "; ".join(bad))
        if not out:
            log.append(f"attempt {attempt + 1}: " + (" | ".join(problems) if problems else "Claude picked nothing" if obj else "no reply"))
        if out or not problems:
            break
        prompt = ("Items:\n" + listing + "\n\nYour last pick was rejected by the fact checker: " + " | ".join(problems)
                  + "\nPick again (the same item or another), using only words the headline and blurb back up, in your own words.")
    if not out and first:                              # 14 Dec (D: "how can it say there is no story of the day?"): every try refused, so the first pick's own headline, linked
        log.append("plain: the first pick's headline")
        out = [{"text": first["title"].strip(), "link": first["link"], "source": outlet(first["source"])}]
    return out[:1], usage                              # D, 2026-11-22: one Story Of The Day (it was three to five, and it appeared once in two weeks)


def stories_html(picks):
    return '<ul class="standouts stories">' + "".join(line_html(p["text"], p["link"], p["source"]) for p in picks) + "</ul>" if picks else ""


# ---- The block --------------------------------------------------------------------------------------

def run(now, st, source, client=None):
    """{"sections", "state", "stats"}. st: {"seen": [links shown], "stories": {link: ISO date}}. Never raises: a failing page is skipped."""
    seen = list(st.get("seen") or [])
    # D, 2026-11-22: 'Littler beat Greaves' ran two mornings from two outlets. The last TOLD_DAYS' feed lines go to Claude, which drops a result already reported.
    told = [t for t in (st.get("told") or []) if now - _utc(t["at"]) <= timedelta(days=TOLD_DAYS)]
    story_log = {k: v for k, v in (st.get("stories") or {}).items() if now - _utc(v) <= timedelta(days=STORY_DAYS)}
    lines = {k: [] for k in ORDER}
    wr_holders = st.get("wr_holders") or {}
    stats = {"candidates": 0, "shown": 0, "failed": 0, "claude_usage": {"input": 0, "output": 0}}
    rugby_shown, rugby_comp = [], {}
    for key, fn in (("rugby", rugby),):
        fails = []
        try:
            for text, uid in fn(source, now, fails):
                if uid not in seen:                       # a match, a result or a day's leader line is shown once
                    comp = re.search(r"\(([^()]+)\)$", text)
                    li = line_html(text[:comp.start()].rstrip() if comp else text)           # D, 2026-11-22: the competition is a header over its scores, not a bracket on each
                    lines[key].append(li)
                    rugby_comp[li] = comp.group(1) if comp else ""
                    rugby_shown.append(text)
                    seen.append(uid)
        except Exception:
            stats["failed"] += 1
        stats["failed"] += len(fails)
    sgt_today = (now + timedelta(hours=8)).date()
    rugby_finals = []                                      # a final decided overnight is a Major Event (kickoff/rugbytables.final_line)
    blocks = {"golf": [], "badminton": [], "ufc": [], "rugby": [], "chess": [], "darts": []}    # tables and notes that are not one-line items: the golf standings, the badminton draws and scorecards, rugby tables
    for league, name in rugbytables.TABLES.items():        # a competition that played this morning gets its table under the results (D, 2026-11-08)
        if any(t.endswith(f"({name})") for t in rugby_shown):
            try:
                table = source.rugby_table(league)
                blocks["rugby"].append(rugbytables.table_html(league, table))
                fl = rugbytables.final_line(league, table, rugby_shown)
                if fl:
                    rugby_finals.append(fl)
            except Exception:
                stats["failed"] += 1
    year = rwc.season_of(sgt_today)                        # the Rugby World Cup's tournament mode: pool tables, the third-placed race and the knockouts (kickoff/rwc.py)
    if year:
        try:
            blocks["rugby"].append(rwc_block(source, year, rugby_shown, now))
        except Exception:
            stats["failed"] += 1
    story_events = []
    boards = {}
    for tour in ("pga", "lpga"):
        try:
            boards[tour] = source.golf(tour)
        except Exception:
            stats["failed"] += 1
    golf_state = st.get("golf") or {}
    g = golf.run(boards, now, golf_state) if boards else {"lines": [], "blocks": [], "winners": [], "state": golf_state}
    for text, uid in g["lines"]:
        if uid not in seen:
            lines["golf"].append(line_html(text))
            seen.append(uid)
    blocks["golf"] += g["blocks"]
    ufc_state = st.get("ufc") or {}
    ufc_fails, ufc_stories, badminton_stories = [], [], []
    try:
        u = ufc_mod.run(source, now, ufc_state, ufc_fails)
        blocks["ufc"] = u["blocks"]
        ufc_state = u["state"]
        ufc_stories = u.get("stories", [])
    except Exception:
        stats["failed"] += 1
    stats["failed"] += min(len(ufc_fails), 1)
    rank_state = st.get("ufcrank") or {}
    try:
        rk = ufcrank.run(source, (now + timedelta(hours=8)).date(), rank_state)
        blocks["ufc"] += rk["blocks"]
        rank_state = rk["state"]
    except Exception:
        stats["failed"] += 1
    badminton_state = st.get("badminton") or {}
    wiki_fails = []
    try:
        b = badminton.run(source, (now + timedelta(hours=8)).date(), badminton_state, wiki_fails)
        blocks["badminton"] += [h for _, h in b["blocks"]]
        badminton_state = b["state"]
        badminton_stories = b.get("stories", [])
        stats["silent"] = list(b.get("silent") or [])
    except Exception:
        stats["failed"] += 1
    try:
        from kickoff import events as ev
        story_events = [ev.story("golf", "Golf", t, importance.story_score("golf", "final"), False, "final") for t in g["winners"]]
        story_events += [ev.story(sp_, name_, t, importance.story_score(sp_, "final"), False, "final") for sp_, name_, texts in (("ufc", "UFC", ufc_stories), ("badminton", "Badminton", badminton_stories), ("rugby", "Rugby", rugby_finals)) for t in texts]
    except Exception:
        story_events = []
    darts_state = st.get("darts") or {}
    darts_stars = []
    wraps = []                                          # finals won overnight, told in two or three sentences under their table (kickoff/wrap.py)
    darts_old = (set(), set())
    try:                                               # players whose results an earlier edition's darts table showed: a feed line about only them is not news (18 Dec 2026)
        if darts.in_window((now + timedelta(hours=8)).date()):
            darts_old = darts.old_players(source.wikitext(darts.TITLE.format(y=darts.season_of((now + timedelta(hours=8)).date()))) or "", now, darts_state.get("seen", []))
    except Exception:
        darts_old = (set(), set())
    try:                                              # the PDC World Championship: its own tables (kickoff/darts.py); before the majors, so its champion is not also a bare line
        d_html, d_uids, d_champ, d_title = darts.run(source, now, darts_state.get("seen", []))
        if not d_html and darts.played_lately(source, now):
            stats["silent"] = stats.get("silent", []) + [darts.NAME]
        if d_html:
            blocks["darts"].append(d_html)
            if d_champ:
                try:
                    f_ = darts.final_facts(source.wikitext(d_title) or "", now, darts_state.get("seen", []))
                    wraps += [("darts", f"wrap:{d_title}", f_)] if f_ else []
                except Exception:
                    stats["failed"] += 1                   # no wrap; the table and the champion still stand
            darts_state = {"seen": (darts_state.get("seen", []) + d_uids)[-200:]}
            m_avg = re.search(r"Best Average: (.+?) (\d+\.\d+) against (.+?)\.", d_html)
            if m_avg and float(m_avg.group(2)) >= DARTS_STAR_AVG:    # a 100+ average is a Star Of The Night (D, 2026-11-30: every sport can have a Star)
                from kickoff import events as ev_s
                darts_stars.append(ev_s.perf("darts", f"{m_avg.group(1)}: averaged {m_avg.group(2)} against {m_avg.group(3)}", 70 + (float(m_avg.group(2)) - 100) * 3))
        if d_champ:
            seen.append(f"maj:{d_title}")
            from kickoff import events as ev_d
            story_events.append(ev_d.story("darts", "Darts", d_champ, importance.story_score("darts", "final"), False, "final"))
    except Exception:
        stats["failed"] += 1
    try:                                               # the majors from Wikipedia: each as a final card (D, 2026-11-30), never a bare "X won"
        for sp, card, uid, link in majors.run(source, sgt_today, wiki_fails):
            if uid not in seen:
                blocks.setdefault(sp, []).append(card)
                seen.append(uid)
    except Exception:
        stats["failed"] += 1
    try:                                               # an event starting in the next two days, said once, first in its sport (D, 2026-12-06)
        for sp, text, uid, link in majors.upcoming(source, sgt_today, wiki_fails):
            if uid not in seen and sp in lines:
                lines[sp].insert(0, line_html(text))
                seen.append(uid)
    except Exception:
        stats["failed"] += 1
    for fn in (lambda: [("chess", t, uid, link, "Lichess") for t, uid, link in chess_live.run(source, now)],):
        try:                                           # the majors from Wikipedia and the chess from Lichess: exact lines, written by code
            for sp, text, uid, link, label in fn():
                if uid not in seen:
                    lines[sp].append(line_html(text, link, label, split=True))
                    seen.append(uid)
        except Exception:
            stats["failed"] += 1
    chess_stars = []
    try:                                               # a running world championship match: its table, once per new game (kickoff/chess_live.py)
        ended = []
        for html_, uid_, _ in chess_live.match_blocks(source, now, stars=chess_stars, ended=ended):
            if uid_ not in seen:
                blocks["chess"].append(html_)
                seen.append(uid_)
        wraps += [("chess", u_, f_) for u_, f_ in ended]
    except Exception:
        stats["failed"] += 1
    record_perfs = list(chess_stars) + darts_stars                   # a decisive World Championship game is a Star Of The Night (kickoff/chess_live.py)
    try:                                               # athletics and swimming (D, 2026-11-08): world records, close finishes, world leads and meeting records only
        from kickoff import events as ev_
        before, holders = st.get("wr_holders") or {}, {}          # yesterday's holder of every world record (D, 2026-12-06: say whose record fell)
        for sp, found in athletics.run(source, sgt_today, wiki_fails, holders).items():
            room = RECORD_LINES[sp]
            for kind, text, uid in found:
                if uid in seen or room <= 0:
                    continue                           # a line not shown today is not marked seen: tomorrow it can still come
                lead, _, rest = text.partition(": ") if kind in ("wr", "youth") else (("Close finish", "", text) if kind == "close" else ("", "", text))
                old = before.get(athletics.record_key(uid)) if kind == "wr" else None
                if old and old != holders.get(athletics.record_key(uid)):
                    m_ = context.SUFFIX.search(rest)          # before the '(Meet, City)' ending, which groups the line under its event
                    cut = m_.start() if m_ else len(rest)
                    rest = f"{rest[:cut]}; the previous record: {old}{rest[cut:]}"
                lines[sp].append(line_html(rest if lead else text, lead=lead))
                seen.append(uid)
                room -= 1
                if kind == "wr":                       # a world record is a Star Of The Night and can make the headlines
                    record_perfs.append({**ev_.perf(sp, "World record: " + rest, 96), "milestone": True})
        if holders:
            wr_holders = {**before, **holders}
    except Exception:
        stats["failed"] += 1
    stats["failed"] += min(len(wiki_fails), 1)         # a page that did not answer, however many events looked at it
    items = []
    try:
        items = source.news()
    except Exception:
        stats["failed"] += 1
    wrap_usage = {"input": 0, "output": 0}
    for sp, uid, f_ in wraps:
        if uid in seen:
            continue
        try:
            text, u_ = wrap.write(client, f_, items)
            wrap_usage = {k: wrap_usage[k] + u_[k] for k in wrap_usage}
            blocks[sp].append(f"<p>{r.esc(text)}</p>")
            seen.append(uid)
        except Exception:
            stats["failed"] += 1
    cands = candidates(items, now, seen)
    stats["candidates"] = len(cands)
    feed_count = {}
    if cands:
        verdicts, usage = classify(client, cands, [t["text"] for t in told]) if client else ({}, {"input": 0, "output": 0})
        stats["claude_usage"] = usage
        for c in cands:
            v = verdicts.get(c["link"])
            if not v or v["kind"] == "none":
                continue
            if feed_count.get(c["sport"], 0) >= FEED_PER_SPORT:
                continue
            lead = v.get("sport") or ""
            if c["sport"] == "worldcups" and not lead and re.fullmatch(r"[A-Z][a-z]+(?: [a-z]+){0,2}", v.get("named") or ""):
                lead = v["named"]                                    # 'Alpine skiing' for a 'World Cup slalom': the sport's name only, never a person or a number
            if c["sport"] == "games" and not (lead and OURS.search(f"{c['title']} {c['text']}")):   # a Games line says its sport and is about India or Singapore (D, 2026-11-08)
                continue
            if c["sport"] == "darts" and darts.retells(f"{v['summary'] or ''} {c['title']}", *darts_old):   # yesterday's darts table told again (18 Dec 2026)
                continue
            if c["sport"] == "worldcups" and (not lead or EXCLUDE["worldcups"].search(lead)):   # a World Cups line must be able to say its sport, and it is not a sport with its own section (D, 2026-11-22: rugby's Nations Championship)
                continue
            feed_count[c["sport"]] = feed_count.get(c["sport"], 0) + 1
            lines[c["sport"]].append(line_html(v["summary"] or c["title"], c["link"], c["source"], lead=lead if c["sport"] in LEAD else ""))
            told.append({"text": v["summary"] or c["title"], "at": now.strftime("%Y-%m-%dT%H:%M:%SZ")})
            seen.append(c["link"])
    html = ""
    events_state = dict(st.get("events") or {})
    on = games_on(sgt_today)
    if on and lines["games"]:                          # a Games on with something to say (D, 2026-11-08: an empty header was no use): it leads Other Sports, named, with its day
        blocks["games"] = [games_html(on)] + blocks.get("games", [])
    for key in (["games"] + [k for k in ORDER if k != "games"]) if on and lines["games"] else ORDER:
        extra = "".join(blocks.get(key, []))
        if lines[key] or extra:
            shown = lines[key][:RECORD_LINES.get(key, PER_SPORT)]
            head = on[0] if key == "games" and on and lines["games"] else HEADING[key]
            body = f'<ul class="standouts">{"".join(shown)}</ul>' if shown else ""
            if key in ("swimming", "athletics") and shown:      # one event's results under one line that says what the event is (D, 2026-12-06)
                try:
                    body, events_state = context.group(shown, key, sgt_today, events_state)
                except Exception:
                    stats["failed"] += 1
            if key == "rugby" and shown:
                body = ""
                for comp in dict.fromkeys(rugby_comp.get(li, "") for li in shown):
                    body += (f'<p class="subhead">{r.esc(comp)}</p>' if comp else "") + f'<ul class="standouts">{"".join(li for li in shown if rugby_comp.get(li, "") == comp)}</ul>'
            html += f'<h4 class="sport{" first" if not html else ""}">{r.esc(head)}</h4>' + ((extra + body) if key == "games" else (body + extra))
            stats["shown"] += len(shown) + (1 if extra else 0)
    story_why = []
    picks, usage2 = stories(client, items, now, set(seen) | set(story_log), story_why, re.sub(r"<[^>]+>", " ", html), [t["text"] for t in told])
    stats["story"] = {"pool": len(story_pool(items, now, set(seen) | set(story_log))), "picked": len(picks), **({"why": story_why[:3]} if not picks else {})}
    stats["claude_usage"] = {k: stats["claude_usage"][k] + usage2[k] + wrap_usage[k] for k in usage2}
    for p in picks:
        story_log[p["link"]] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        told.append({"text": p["text"], "at": now.strftime("%Y-%m-%dT%H:%M:%SZ")})     # so tomorrow's story and Around lines know it was told
    sections = []
    if html:
        sections.append({"id": "other-sports", "title": "Other Sports", "html": html})
    if picks:
        sections.append({"id": "stories", "title": "Story Of The Day", "html": stories_html(picks)})
    story_events = story_events + record_perfs
    return {"sections": sections, "state": {"around": {"seen": seen[-300:], "stories": story_log, "told": told, "golf": g["state"], "badminton": badminton_state, "ufc": ufc_state, "ufcrank": rank_state, "darts": darts_state, "events": events_state, "wr_holders": wr_holders}}, "stats": stats, "events": story_events}
