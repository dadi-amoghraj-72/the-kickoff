"""Match notes: code gathers the facts, Claude phrases them, code checks the result.

Claude only ever sees a facts sheet and is told to use nothing else. Every note is then checked: a number
or a name that isn't in the facts means one retry, and then a plain scoreline written by code instead.
"""
import json
import re
import sys

from kickoff import record, settings
from kickoff.clubs import ARSENAL_ID, CLUBS, is_big6, is_listed

BIG_SIX_ORDER = ["382", "360", "364", "363", "367"]  # Arsenal has its own section
TIERS = {"short": ("one sentence, at most 25 words", 30), "standard": ("two to three sentences, at most 55 words", 65),
         "derby": ("three to four sentences, at most 80 words", 95),
         "arsenal": ("four to six sentences, at most 110 words; cover the result, the scorers and assists, the table or recent form", 125),
         "women": ("two sentences, at most 45 words", 55),
         "overview": ("four to six sentences, at most 110 words", 125),
         "news": ("one sentence, at most 30 words", 36)}

SYSTEM = """You write the match notes for The Kickoff, a personal daily sports digest read by one football fan in Singapore.

Voice: plain, warm and specific, in your own words. British spelling. No emojis, no exclamation marks, no clichés
such as "clinical", "masterclass" or "thriller".

Hard rules:
- Use ONLY the facts supplied for each match. Add nothing from memory: no form, history, records, injuries, opinions,
  predictions or comparisons. Do not guess at how a goal was scored.
- Use club and player names exactly as they appear in the facts. Every number you write must come from the facts.
- Where a goal has an "assist", you may credit it. If the facts include "form", you may describe recent form and
  the unbeaten run exactly as given there.
- If the facts are thin, write less. A short accurate note beats a long invented one.
- Each match has a "length" instruction. Follow it strictly: a short note is ONE sentence.
- Write minutes in plain words ("the 38th minute", "stoppage time"). Never copy symbols such as ' or +.
- Mention a red card whenever there is one. State a team's table position and points as they are now. Say a team
  moved, climbed or dropped only if the facts include "position_before" for that team, and stayed only if they include "position_unchanged".
- The scorers and their minutes are already printed above the note. When the facts include a "report" (the match report),
  tell what turned the match and why it matters, in your own words from the report; never copy six words in a row from it.
  When there are only "key_events", use those. Do not list the scorers again unless a goal itself is the story.
- When the facts include a "comeback", that is the story: tell it first, with how far behind they were and the minute of the goal that completed
  it (from "goals"). A goal from the 85th minute on that changed the result is told with its minute, and the report's sense of what it meant.
- When there is no report and nothing notable in the key events, write one short sentence on what the result means
  (the table facts), nothing more.

Return one note for every match id supplied."""

SCHEMA = {"type": "object", "properties": {"notes": {"type": "array", "items": {
    "type": "object", "properties": {"id": {"type": "string"}, "note": {"type": "string"}},
    "required": ["id", "note"], "additionalProperties": False}}},
    "required": ["notes"], "additionalProperties": False}

# Words that claim a table movement or continuity. They need a "position_before" in the facts to be true.
MOVEMENT = re.compile(r"\b(stay(?:s|ed)?|remain(?:s|ed)?|climb(?:s|ed|ing)?|ris(?:e|es|en|ing)|rose|jump(?:s|ed)?|"
                      r"drop(?:s|ped)?|fall(?:s|en)?|fell|slip(?:s|ped)?|leapfrog\w*|overtak\w*|overtook|"
                      r"(?<!points )(?:up|down) to(?! (?:ten|nine|eight|10|9|8) men)|(?:up|down) from|unchanged|again)\b", re.I)   # not "still": "trailed by 15 and still beat the Eagles" is no table move (11 Dec replay)   # "down to ten men" is a red card, not a table move (7 Dec: Atlético v Betis lost its note)

STAYED = re.compile(r"stay(?:s|ed)?|remain(?:s|ed)?|unchanged", re.I)       # true when the facts say "position_unchanged"

# A movement word only matters when the sentence is about the table or a position ("fell behind" is a match event).
TABLE_TALK = re.compile(r"\b(table|position|positions|placed|ranked|ranking|top|bottom|points|first|second|third|fourth|fifth|"
                        r"sixth|seventh|eighth|ninth|tenth|\d+(?:st|nd|rd|th))\b", re.I)

# Hype the voice rules ban, and the word limit for each length instruction.
# 16 Dec 2026: Watch Tonight said "both are teams this reader follows", the Story Of The Day "a major non-routine result": the brief's own words, not the sport's
PROMPT_TALK = re.compile(r"\b(?:this|the) reader\b|\breader follows\b|\bDon['’]t Miss\b|\bthe report (?:says|said|notes|adds)\b|\bnon-routine\b", re.I)
HYPE = re.compile(r"thrash|hammer|demolish|humiliat|masterclass|clinical|thriller|stunning|sensational|annihilat", re.I)
LIMITS = {desc: limit for desc, limit in TIERS.values()}

# Words a sentence may start with. A first word outside this list, outside the facts and without an ordinary
# word ending is treated as a possible invented name.
STARTERS = set("""the a an this that these those it its they their there here in on at by for from with without after before
during while when where as but and or so yet if though although despite both each every all most some many few several one
two three four five six seven eight nine ten eleven twelve first second third last next another other others nobody
everyone someone nothing everything something only just even still also then now today tonight yesterday overall meanwhile
elsewhere otherwise instead however nevertheless together between among across against behind beyond within under over
through throughout into onto out up down off about around along early late earlier later finally ultimately perhaps maybe
indeed clearly simply more less much no not neither either whatever whoever what which who whose how why he she we you i
his her our your half full goal goals win wins defeat result results victory draw draws given backed led beaten held hosts visitors
away home big""".split())
ORDINARY_ENDINGS = ("ing", "ed", "ly", "ness", "tion", "sion", "ment", "ous", "ful", "ity", "ive", "able")

# Well-known club nicknames: not invented names, so they are allowed even when the facts say "Tottenham Hotspur".
NICKNAMES = {"spurs", "gunners", "citizens", "blues", "reds", "toffees", "magpies", "hammers", "villans", "seagulls",
             "cherries", "eagles", "foxes", "bees", "wolves", "saints", "blades", "canaries", "lions", "red", "devils"}

# Claims about history, form or reputation. Each is rejected unless the word itself appears in the facts, so
# "unbeaten" is fine when the facts carry an unbeaten_run and "former" is never fine.
HISTORY = re.compile(r"\b(former(?:ly)?|ex-\w+|previous(?:ly)?|last (?:season|year|term)|old club|reunit\w*|reunion|returning|"
                     r"history|historic\w*|record|first time|streak|winning run|consecutive|in a row|perfect|unbeaten|"
                     r"invincible|hat-trick|debut|legend\w*)\b", re.I)

STARTERS_TITLE = {"The", "This", "That", "After", "Before", "With", "From", "When", "While", "Their", "There", "Here"}
ALLOWED_WORDS = NICKNAMES | {"premier", "league", "champions", "europa", "conference", "cup", "monday", "tuesday", "wednesday",
                 "thursday", "friday", "saturday", "sunday", "big", "bash", "british", "english", "spanish", "german", "french",
                 "italian", "turkish", "uefa", "fa", "var", "east", "west", "north", "south"}   # "lead the East" (11 Dec)


# ---- Choosing the matches ------------------------------------------------------------------

def select(league, matches, premier_league="eng.1"):
    """[(match, tier)] in display order. Arsenal's match is left out: it belongs to the Arsenal section.
    Premier League: every game, big six first. Other leagues: only games involving a listed club."""
    out = []
    for m in matches:
        ids = {m["home"]["id"], m["away"]["id"]}
        if ARSENAL_ID in ids:
            continue
        both_listed = all(is_listed(i) for i in ids)
        if league == premier_league:
            out.append((m, "derby" if all(is_big6(i) for i in ids) else "standard"))
        elif any(is_listed(i) for i in ids):
            out.append((m, "derby" if both_listed else "short"))

    def order(item):
        m, _ = item
        ranks = [BIG_SIX_ORDER.index(i) for i in (m["home"]["id"], m["away"]["id"]) if i in BIG_SIX_ORDER]
        return (min(ranks) if ranks else 99, m["kickoff"])
    return sorted(out, key=order)


# ---- The facts sheet -----------------------------------------------------------------------

def comeback(m):
    """'Internazionale were 1-4 down and drew 4-4' when a side two or more goals behind at some point did not lose (6 Dec 2026 check: Inter's
    comeback at Frosinone went untold). Goals are in match order; None when there was no such comeback."""
    score, worst = {"home": 0, "away": 0}, {"home": (0, None), "away": (0, None)}
    half = None                                        # the score at half-time, from the goal minutes ('45'+2'' is still the first half)
    for g in m.get("goals") or []:
        side = g.get("side")
        if side not in score:
            return None
        mins = re.match(r"\s*(\d+)", str(g.get("minute") or ""))
        if half is None and mins and int(mins.group(1)) > 45:
            half = dict(score)
        score[side] += 1
        for me, them in (("home", "away"), ("away", "home")):
            gap = score[them] - score[me]
            if gap >= worst[me][0] and gap > 0:      # the latest of equal deficits (1-3 after 0-2) is the story
                worst[me] = (gap, f"{score[me]}-{score[them]}")
    final = {"home": m["home_score"], "away": m["away_score"]}
    if (score["home"], score["away"]) != (final["home"], final["away"]):
        return None                                    # the goal list is not complete: say nothing
    for me, them in (("home", "away"), ("away", "home")):
        gap, at = worst[me]
        if gap >= 2 and final[me] >= final[them]:
            res = "won" if final[me] > final[them] else "drew"
            ht = half if half is not None else dict(score)
            at_ht = f" at half-time" if f"{ht[me]}-{ht[them]}" == at else ""          # D, 6 Dec: 'Palace led 3-0 at half-time' matters
            return f"{m[me]['name']} were {at} down{at_ht} and {res} {final[me]}-{final[them]}"
    return None


def match_facts(m, tier, rows=None, previous=None, competition="Premier League", report=None):
    """Everything Claude may use for one match. rows: the league table now. previous: the last published
    snapshot, {team_id: rank}, used only to say whether a team moved."""
    names = {"home": m["home"]["name"], "away": m["away"]["name"]}
    kind = lambda g: "own goal" if g["own_goal"] else ("penalty" if g["penalty"] else "goal")  # noqa: E731
    facts = {
        "id": m["id"], "competition": competition, "length": TIERS[tier][0],
        "home": names["home"], "away": names["away"], "final_score": f"{m['home_score']}-{m['away_score']}",
        "goals": [dict({"minute": g["minute"], "scorer": g["player"], "for": names.get(g["side"], "?"), "type": kind(g)},
                       **({"assist": g["assist"]} if g.get("assist") else {})) for g in m["goals"]],
        "red_cards": [{"minute": r["minute"], "player": r["player"], "team": names.get(r["side"], "?")} for r in m["reds"]],
    }
    if rows:
        by_id = {x["id"]: x for x in rows}
        table = {}
        for side in ("home", "away"):
            row = by_id.get(m[side]["id"])
            if row:
                entry = {"position_now": row["rank"], "points": row["points"], "played": row["played"]}
                if previous and m[side]["id"] in previous and previous[m[side]["id"]] != row["rank"]:
                    entry["position_before"] = previous[m[side]["id"]]
                elif previous and m[side]["id"] in previous:
                    entry["position_unchanged"] = True       # 28 Dec 2026: 'Arsenal stay first' was true and refused, and the Arsenal note fell back to a bare score
                table[names[side]] = entry
        if table:
            facts["table"] = table
    cb = comeback(m)
    if cb:
        facts["comeback"] = cb
    if report:                                         # ESPN's match report and key events (D, 2026-12-06: the story, not the scorers again)
        facts.update(report)
    return facts


def plain_note(f):
    """The safe fallback: a scoreline and scorers, built by code with no AI."""
    line = f"{f['home']} {f['final_score']} {f['away']}."
    by_team = {}                                       # 17 Dec 2026: one mixed list put Inter's Haley Bugeja among Arsenal's scorers
    for g in f["goals"]:
        tag = {"penalty": " (pen)", "own goal": " (OG)"}.get(g["type"], "")
        scorers = by_team.setdefault(g.get("for", "?"), {})
        scorers.setdefault(g["scorer"], []).append(f"{g['minute']}{tag}")   # 'Alessia Russo 20', 51', 69' (pen)': a hat-trick reads as one
    parts = [f"{team}: " + ", ".join(f"{p} {', '.join(ms)}" for p, ms in scorers.items())
             for team in [t for t in (f["home"], f["away"]) if t in by_team] + [t for t in by_team if t not in (f["home"], f["away"])]
             for scorers in [by_team[team]]]
    if parts:
        line += " Goals: " + "; ".join(parts) + "."
    if f["red_cards"]:
        line += " Red card: " + ", ".join(f"{r['player']} {r['minute']}" for r in f["red_cards"]) + "."
    return line


# ---- Checking a note against its facts -------------------------------------------------------

def _vocab(value, words=None):
    words = words if words is not None else set()
    if isinstance(value, dict):
        for k, v in value.items():
            _vocab(v, words)
            _vocab(k, words)
    elif isinstance(value, list):
        for v in value:
            _vocab(v, words)
    else:
        text = str(value)
        for token in re.findall(r"[\w'’-]+", text):
            words.add(token.lower())
            words.add(token.strip("'\u2019").lower())                    # "'Ronnie O'Sullivan of racing'": the quote mark is not part of the name (1 Jan 2027: the story was refused for it)
            words.add(re.sub(r"['’]s$", "", token.lower()))      # "Daigneault's" in the facts backs "Daigneault" (D, 2026-12-01: the Story Of The Day was lost to this)
            words.update(part.lower() for part in re.split(r"[-_]", token))
        words.update(re.findall(r"\d+", text))  # "2-0" gives 2 and 0, "90'+11'" gives 90 and 11
    return words


REPORT_RUN = 9                  # a match report: nine words in a row is a copied sentence; six caught plain phrases ("in the fifth minute of stoppage time")


def copied_words(note, sources, n=6):
    """The first run of n words the note repeats from any of the source texts, or "" (no copied article text)."""
    note_words = re.findall(r"[a-z0-9']+", note.lower())
    for source in sources:
        theirs = re.findall(r"[a-z0-9']+", (source or "").lower())
        grams = {tuple(theirs[i:i + n]) for i in range(len(theirs) - n + 1)}
        for i in range(len(note_words) - n + 1):
            if tuple(note_words[i:i + n]) in grams:
                return " ".join(note_words[i:i + n])
    return ""


def copied_run(note, sources, n=6):
    """True if the note repeats a run of n or more words from any of the source texts."""
    return bool(copied_words(note, sources, n))


RUN_COUNT = re.compile(r"\b(\d+(?:st|nd|rd|th)?|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth)\b", re.I)


def _run_backed(before, vocab):
    """'the ninth match in a row' when the facts have both 'straight' (or consecutive, successive) and that very count. The count is needed because a report has
    'straight' for a straight red card too."""
    counts = RUN_COUNT.findall(" ".join(before.split()[-5:]))
    return bool(counts) and counts[-1].lower() in vocab and bool(vocab & {"straight", "consecutive", "successive"})


def check_piece(note, f, ctx=None):
    """Problems in a match note: the fact check, and no sentence copied from the match report. Pure, so scripts/replay.py can run it over saved days."""
    problems = check_note(note, f)
    if f.get("report") and copied_run(note, [f["report"]["text"], f["report"]["headline"]], n=REPORT_RUN):
        problems.append(f"it copies {REPORT_RUN} or more words in a row from the match report: use your own words")
    return problems


SCORE = re.compile(r"(?<![\d.:/-])(\d{1,2})\s?[-\u2013]\s?(\d{1,2})(?![\d:/-]|\.\d)")      # a score may end a sentence (1 Jan 2027: 'won 9-0.' was never checked)


def scores_along_the_way(f):
    """Every score the match passed through, as {(home, away)}, from the goals in order (each goal's "for" team), with the final score and any score
    written anywhere in the facts (a report's '3-0 quarter-final', a shoot-out). Empty when the facts have no goals list (not a match)."""
    if "goals" not in f or "final_score" not in f:
        return set()
    h = a = 0
    seen = {(0, 0)}
    for g in f.get("goals") or []:
        if g.get("for") == f.get("home"):
            h += 1
        elif g.get("for") == f.get("away"):
            a += 1
        seen.add((h, a))
    seen |= {(int(x), int(y)) for x, y in SCORE.findall(json.dumps(f, ensure_ascii=False))}
    return seen


def wrong_scores(note, f):
    """Scores in a note the match never had, either way round (10 Dec 2026: 'Arsenal pulled back to 2-2 in the 38th minute'; it was 2-3, and every
    number in the sentence was in the facts, so nothing caught it)."""
    seen = scores_along_the_way(f)
    if not seen:
        return []
    return [f"{x}-{y}" for x, y in SCORE.findall(note) if (int(x), int(y)) not in seen and (int(y), int(x)) not in seen]


COUNT = {"twice": 2, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
BURST = re.compile(r"(?<![-\u2013\d])\b(twice|two|three|four|five|six|\d+)(?:\s+(?:times|goals))?\s+(?:in|within)\s+(?:the\s+space\s+of\s+)?(\w+)\s+minutes\b", re.I)
SPAN = re.compile(r"\bfrom the (\d+)(?:st|nd|rd|th) to the (\d+)(?:st|nd|rd|th) minute", re.I)


def _goal_minutes(f):
    """{team: [minutes]} from the facts' goals ('45'+3'' counts as 45)."""
    out = {}
    for g in f.get("goals") or []:
        m = re.match(r"\s*(\d+)", str(g.get("minute") or ""))
        if m:
            out.setdefault(g.get("for"), []).append(int(m.group(1)))
    return {k: sorted(v) for k, v in out.items()}


def wrong_bursts(note, f):
    """'three times in five minutes' needs one team with that many goals that close together; 'from the 65th to the 69th minute' needs both minutes
    to be goals by one team (12 Dec 2026: Arsenal Women scored at 60, 67 and 69; the 65th was Everton's, and the note said 'three times in five minutes,
    from the 65th to the 69th minute')."""
    if "goals" not in f:
        return []
    mins = _goal_minutes(f)
    out = []
    for n, k in BURST.findall(note):
        n = COUNT.get(n.lower()) or (int(n) if n.isdigit() else 0)
        k = COUNT.get(k.lower()) or (int(k) if k.isdigit() else None)
        if n >= 2 and k is not None and not any(v[i + n - 1] - v[i] <= k for v in mins.values() for i in range(len(v) - n + 1)):
            out.append(f"no team scored {n} goals within {k} minutes: check the goal minutes and who scored them")
    for x, y in SPAN.findall(note):
        if not any(int(x) in v and int(y) in v for v in mins.values()):
            out.append(f"the {x}th and {y}th minutes are not goals by the same team")
    return out


def _not_out(note, f):
    """A number in the note that the facts give as a not-out score ('122*' or '122 not out')."""
    text = f if isinstance(f, str) else json.dumps(f, ensure_ascii=False)
    return any(re.search(rf"(?<![\d.]){n}(?:\*| \(\d+\)\*| not out)|not out\s*·\s*{n}(?![\d.])", text) for n in re.findall(r"\d+", note))  # also a scorecard row: Tanzid Hasan not out · 100 (11 Dec)


GAMES_PLAYED = re.compile(r"\b(?:a|one|two|three|four|\d+) games? (?:fewer|more|less)\b|\bplayed (?:fewer|more|less)\b|\b(?:fewer|more) games\b", re.I)
IN_HAND = re.compile(r"([A-Z][\w.'’-]*(?: [A-Z][\w.'’-]*)*),? (?:who )?(?:have|has|with) (?:a|one|two|three|four|\d+) games? in hand")


def wrong_games_in_hand(note, f):
    """13 Dec: 'Manchester City, who have played a game fewer' when Arsenal had the game in hand. Games played are said only as the facts say them:
    '<team> have a game in hand', naming the team the facts name; 'a game fewer' or 'played more' is refused."""
    out, src = [], json.dumps(f, ensure_ascii=False)
    if GAMES_PLAYED.search(note):
        out.append(f'"{GAMES_PLAYED.search(note).group(0)}": say games played only as the facts do ("<team> have a game in hand")')
    for m in IN_HAND.finditer(note):
        team = m.group(1).split()[-1]
        if not re.search(rf"{re.escape(team)}\w* have (?:a game|\w+ games) in hand", src):
            out.append(f"the facts do not say {m.group(1)} have a game in hand")
    return out


def surname_alone(note, f):
    """A scorer or player sent off named by surname alone when the facts give the full name (17 Dec 2026: "Russo's hat trick",
    from a report headline, when the goals list says Alessia Russo). A second mention after the full name is fine."""
    people = {g.get("scorer") for g in f.get("goals") or []} | {r.get("player") for r in f.get("red_cards") or []}
    out = []
    for full in sorted(p for p in people if p and " " in p):
        last = full.split()[-1]
        if full in note:
            continue
        if re.search(rf"(?<![\w-]){re.escape(last)}(?![\w-])", note):
            out.append(f'"{last}" alone: write the full name, {full}')
    # 20 Dec 2026: "Moreira hit a post", a player who neither scored nor was sent off; the match report names him in full (Diego Moreira).
    from kickoff import editor                                  # here, not at the top: editor imports notes
    report = (f.get("report") or {}) if isinstance(f.get("report"), dict) else {}
    src = " ".join([report.get("headline") or "", report.get("text") or ""] + list(f.get("key_events") or []))
    clubs = {w for t in (f.get("home"), f.get("away")) if t for w in t.split()}
    done = {p.split('"')[1] for p in out}
    for p in editor.surname_only(note, src, clubs):
        w = p.split('"')[1]
        if w not in done and not re.search(rf"[A-ZÀ-Þ][\w'’.-]+ {re.escape(w)}(?![\w-])", note):   # 'Cody Gakpo' is named in full, whatever the report calls him
            out.append(p)
    return out


def check_note(note, f):
    """Problems found in a note: any number or capitalised name that isn't in the facts. Empty list = OK."""
    vocab = _vocab(f)
    problems = []
    for n in re.findall(r"\d+", note):
        if n not in vocab and n.lstrip("0") not in vocab:
            problems.append(f"number {n} is not in the facts")
    for sentence in re.split(r"(?<=[.!?])\s+", note):
        words = re.findall(r"[\w'’-]+", sentence)
        first = re.sub(r"['’]s$", "", words[0]) if words else ""
        # A sentence's first word is capitalised anyway, so it is only checked when it looks like the start of a
        # name: followed by another capitalised word ("Jose Mourinho ..."). A lone invented name here can slip through.
        if (len(words) > 1 and words[1][0].isupper() and first.isalpha() and len(first) > 2 and first.lower() not in vocab
                and first.lower() not in STARTERS and first.lower() not in ALLOWED_WORDS
                and not first.lower().endswith(ORDINARY_ENDINGS)):
            problems.append(f"name {first} is not in the facts")
        for w in words[1:]:  # later capitalised words are names; the first word was handled above
            base = re.sub(r"['’]s?$", "", w)  # "Villa's" is checked as "Villa", "Hawks'" as "Hawks" (6 Dec: a true Hawks sentence was refused)
            if base[0].isupper() and base.lower() not in vocab and base.lower() not in ALLOWED_WORDS \
                    and not all(p.lower() in vocab for p in base.split("-")):
                problems.append(f"name {base} is not in the facts")
    for bad in wrong_scores(note, f):
        problems.append(f"the score {bad} never happened in this match: use only the scores along the way")
    problems += wrong_bursts(note, f)
    problems += wrong_games_in_hand(note, f)
    problems += surname_alone(note, f)
    limit = LIMITS.get(f.get("length"))
    if limit and len(note.split()) > limit:
        problems.append(f"{len(note.split())} words, over the limit of {limit}")
    if re.search(r"\d['’]|\d\+\d", note):
        problems.append("minute symbols such as 36' or 90+4: write 'the 36th minute' or 'stoppage time'")
    if PROMPT_TALK.search(note):
        problems.append(f'"{PROMPT_TALK.search(note).group(0)}" is the brief talking: tell the sport, never mention the reader')
    if HYPE.search(note):
        problems.append(f'hype word "{HYPE.search(note).group(0)}"')
    for m in HISTORY.finditer(note):
        word = m.group(0).lower()
        if word.startswith("former") and re.search(r"\bex-\w|\bformer\b", json.dumps(f, ensure_ascii=False), re.I):
            continue                                      # 10 Dec: the facts say "ex-Manchester United", the note says "formerly of"
        if word == "unbeaten" and _not_out(note, f):      # 11 Dec: 'unbeaten on 122' is cricket's not out (122*), a fact on the page
            continue
        if word == "in a row" and _run_backed(note[:m.start()], vocab):      # 28 Dec: the report's "ninth straight contest"
            continue
        if not all(part in vocab for part in re.split(r"[\s-]+", word) if part != "ex"):
            problems.append(f'"{m.group(0)}" is a claim about history or form that is not in the facts')
    moved = any("position_before" in t for t in (f.get("table") or {}).values())
    unmoved = any(t.get("position_unchanged") for t in (f.get("table") or {}).values())
    for sentence in re.split(r"(?<=[.!?])\s+", note):
        if TABLE_TALK.search(sentence):
            for m in MOVEMENT.finditer(sentence):
                if not moved and not (unmoved and STAYED.fullmatch(m.group(0))):
                    problems.append(f'"{m.group(0)}" implies a table move, but no previous position was given')
    return sorted(set(problems))


# ---- Asking Claude ---------------------------------------------------------------------------

def cost(usage, model=None):
    price = settings.PRICES.get(model or settings.CLAUDE_MODEL)
    if not price or not usage:
        return 0.0
    return (usage["input"] * price[0] + usage["output"] * price[1]) / 1_000_000


LIMIT_HIT = []      # 21 Dec: the account's spending limit ("You have reached your specified API usage limits...") said in D's message, not "Claude's was refused"


def _limit(e):
    msg = str(getattr(e, "message", "") or e)
    if "usage limit" in msg.lower() and not LIMIT_HIT:
        m = re.search(r"regain access on (\d{4}-\d{2}-\d{2})", msg)
        LIMIT_HIT.append(m.group(1) if m else "")


CITATION = re.compile(r"\u3010[^\u3010\u3011\"]*\u3011")       # 1 Jan 2027: an empty citation mark (two thick brackets) stood at the end of Stat Of The Night


def call_json(client, system, schema, content, model=None, effort=None):
    """One Claude call that must return JSON matching the schema. Returns (parsed object or None, usage).
    Any failure (API error, refusal, cut-off, unreadable reply) returns None and a warning, never an exception."""
    import anthropic
    body = {"model": model or settings.CLAUDE_MODEL, "max_tokens": 16000, "system": system,
            "messages": [{"role": "user", "content": content}],
            "output_config": {"effort": effort or settings.CLAUDE_EFFORT, "format": {"type": "json_schema", "schema": schema}}}
    try:
        try:
            resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **body)
        except anthropic.BadRequestError as e:
            _limit(e)
            print(f"WARN  fallbacks option rejected, retrying without it: {e.message[:120]}", file=sys.stderr)
            resp = client.messages.create(**body)
    except Exception as e:
        _limit(e)
        print(f"WARN  Claude call failed: {type(e).__name__}", file=sys.stderr)
        return None, {"input": 0, "output": 0}
    usage = {"input": resp.usage.input_tokens, "output": resp.usage.output_tokens}
    if resp.stop_reason != "end_turn":
        print(f"WARN  Claude stopped early ({resp.stop_reason}); using the fallback", file=sys.stderr)
        return None, usage
    try:
        return json.loads(CITATION.sub("", next(b.text for b in resp.content if b.type == "text"))), usage
    except Exception:
        print("WARN  Claude's reply could not be read; using the fallback", file=sys.stderr)
        return None, usage


def _ask(client, facts_list, extra=""):
    """Match notes: ({id: note}, usage). Any failure gives an empty dict."""
    obj, usage = call_json(client, SYSTEM, SCHEMA,
                           extra + "Matches:\n" + json.dumps(facts_list, ensure_ascii=False, indent=1))
    try:
        return {n["id"]: n["note"] for n in obj["notes"]}, usage
    except Exception:
        return {}, usage


def write_notes(client, facts_list):
    """{match id: {"note", "source": "claude" | "plain", "problems"}} plus total usage.
    Nothing unchecked is ever returned as a Claude note."""
    result, total = {}, {"input": 0, "output": 0}
    pending, problems_by_id = list(facts_list), {}
    for attempt in (1, 2):
        if not pending:
            break
        if attempt == 1:
            sent, extra = pending, ""
        else:  # the retry names the exact problems; the check below still uses the original facts
            sent = [{**f, "problems_with_your_last_note": problems_by_id[f["id"]]} for f in pending]
            extra = ("Your earlier note for each match below broke a rule. Rewrite it so that it fixes the listed problems, "
                     "using only the facts.\n")
        notes, usage = _ask(client, sent, extra)
        total = {k: total[k] + usage[k] for k in total}
        failed = []
        for f in pending:
            note = notes.get(f["id"])
            problems = check_piece(note, f) if note else ["no note returned"]
            if note:
                record.add("note", note, f, {}, problems)
            if note and not problems:
                result[f["id"]] = {"note": note.strip(), "source": "claude", "problems": []}
            else:
                result[f["id"]] = {"note": plain_note(f), "source": "plain", "problems": problems}
                problems_by_id[f["id"]] = problems
                failed.append(f)
        pending = failed if attempt == 1 else []
    return result, total
