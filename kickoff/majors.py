"""The major events of the sports without a proper data feed, read from Wikipedia's free API (checkpoint 12, second pass, 2026-11-05).

A calendar of the events in SPEC.md ("Around the sporting world") says which Wikipedia pages to look at and in which months (so a quiet month costs no requests). The infobox with a champion
(darts, handball, field hockey, chess, women's football: "winner", "champion" or "champions") is understood, tested on real 2025 pages. Badminton has its own module (kickoff/badminton.py).
An event is reported once, when its end date has passed (within the last three days) and a champion is there. Volunteers edit these pages and sometimes rename them: a page that is missing or laid out differently gives nothing, never a wrong line."""
import re
from datetime import date, timedelta

WINDOW = timedelta(days=3)
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"], 1)}
SPOT_FLAGS = {"IND": "India", "SGP": "Singapore", "MAS": "Malaysia", "INA": "Indonesia", "IDN": "Indonesia", "THA": "Thailand", "PHI": "Philippines", "VIE": "Vietnam"}
COUNTRY = {"NED": "Netherlands", "DEN": "Denmark", "ARG": "Argentina", "AUS": "Australia", "BEL": "Belgium", "ENG": "England", "ESP": "Spain", "GER": "Germany", "IND": "India", "FRA": "France",
           "NOR": "Norway", "SWE": "Sweden", "CRO": "Croatia", "EGY": "Egypt", "POR": "Portugal", "SLO": "Slovenia", "ISL": "Iceland", "KOR": "South Korea", "JPN": "Japan", "CHN": "China",
           "MAS": "Malaysia", "INA": "Indonesia", "THA": "Thailand", "SGP": "Singapore", "PHI": "Philippines", "VIE": "Vietnam", "USA": "United States", "CAN": "Canada", "NZL": "New Zealand",
           "RSA": "South Africa", "ITA": "Italy", "BRA": "Brazil", "HUN": "Hungary", "SRB": "Serbia", "POL": "Poland", "AUT": "Austria", "SUI": "Switzerland", "CZE": "Czech Republic",
           "PAK": "Pakistan", "IRL": "Ireland", "SCO": "Scotland", "WAL": "Wales", "JOR": "Jordan", "QAT": "Qatar", "BHR": "Bahrain", "TPE": "Chinese Taipei", "HKG": "Hong Kong"}
# (sport key, event name, [page titles to try, {y} the year], months it can be on (with a margin), layout)
CALENDAR = [
    ("darts", "PDC World Championship", ["{y} PDC World Darts Championship"], {12, 1, 2}, "infobox"),
    ("darts", "World Matchplay", ["{y} World Matchplay"], {7, 8}, "infobox"),
    ("darts", "Grand Slam of Darts", ["{y} Grand Slam of Darts"], {11, 12}, "infobox"),
    ("darts", "Premier League Darts", ["{y} Premier League Darts"], {5, 6}, "infobox"),
    ("chess", "World Chess Championship", ["World Chess Championship {y}"], {11, 12, 4, 5}, "infobox"),
    ("chess", "Candidates Tournament", ["{y} Candidates Tournament"], {3, 4, 5}, "infobox"),
    ("chess", "Chess Olympiad", ["{y} Chess Olympiad"], {9, 10}, "infobox"),
    ("chess", "Women's World Chess Championship", ["Women's World Chess Championship {y}"], {6, 7, 8, 9}, "infobox"),
    ("chess", "Tata Steel Chess Tournament", ["Tata Steel Chess Tournament {y}"], {1, 2}, "infobox"),
    ("chess", "Norway Chess", ["{y} Norway Chess", "Norway Chess {y}"], {5, 6, 7}, "infobox"),
    ("hockey", "Men's FIH Hockey World Cup", ["{y} Men's FIH Hockey World Cup", "{y} FIH Men's Hockey World Cup"], {1, 8, 9}, "infobox"),
    ("hockey", "Women's FIH Hockey World Cup", ["{y} Women's FIH Hockey World Cup", "{y} FIH Women's Hockey World Cup"], {8, 9}, "infobox"),
    ("hockey", "Men's Hockey Asia Cup", ["{y} Men's Hockey Asia Cup"], {8, 9, 10}, "infobox"),
    ("hockey", "Women's Hockey Asia Cup", ["{y} Women's Hockey Asia Cup"], {9, 10, 11}, "infobox"),
    ("hockey", "Men's Asian Champions Trophy", ["{y} Men's Asian Champions Trophy"], {8, 9, 10, 11}, "infobox"),          # D, 2026-11-08: India beat Japan in the 2026 final at home and it was missed
    ("hockey", "Women's Asian Champions Trophy", ["{y} Women's Asian Champions Trophy"], {10, 11, 12}, "infobox"),
    ("handball", "World Men's Handball Championship", ["{y} World Men's Handball Championship"], {1, 2}, "infobox"),
    ("handball", "World Women's Handball Championship", ["{y} World Women's Handball Championship"], {11, 12}, "infobox"),
    ("handball", "European Men's Handball Championship", ["{y} European Men's Handball Championship"], {1, 2}, "infobox"),
    ("handball", "European Women's Handball Championship", ["{y} European Women's Handball Championship"], {11, 12}, "infobox"),
    ("womens-football", "UEFA Women's Euro", ["UEFA Women's Euro {y}"], {7, 8}, "infobox"),
    ("womens-football", "FIFA Women's World Cup", ["{y} FIFA Women's World Cup"], {7, 8, 9}, "infobox"),
]


# ---- Reading wikitext ---------------------------------------------------------------------------

def infobox(w):
    """The first infobox as {field: raw text}; {} without one. Nested templates inside values are kept as they are."""
    i = w.find("{{Infobox")
    if i < 0:
        i = w.find("{{infobox")
    if i < 0:
        return {}
    depth, j = 0, i
    while j < len(w):
        if w.startswith("{{", j):
            depth += 1
            j += 2
        elif w.startswith("}}", j):
            depth -= 1
            j += 2
            if depth == 0:
                break
        else:
            j += 1
    out, field, buf, depth = {}, None, [], 0
    for line in w[i + 2:j - 2].split("\n")[1:]:
        m = re.match(r"^\s*\|\s*([\w\- ]+?)\s*=\s*(.*)$", line) if depth == 0 else None
        if m:
            if field:
                out[field] = " ".join(buf).strip()
            field, buf = m.group(1).strip().lower(), [m.group(2)]
        elif field:
            buf.append(line)
        depth += line.count("{{") - line.count("}}")
    if field:
        out[field] = " ".join(buf).strip()
    return out


def name_of(text):
    """A person's or a team's name from a cell of wikitext: the first wiki link's display text, else a country code in a flag template ('{{fhw|NED}}'), else the plain text."""
    m = re.search(r"\[\[([^\]|]*)(?:\|([^\]]*))?\]\]", text)
    if m:
        return re.sub(r"\s*\((?:badminton|darts player|chess|handball|field hockey)[^)]*\)$", "", (m.group(2) or m.group(1)).strip())
    codes = re.findall(r"\b([A-Z]{3})\b", re.sub(r"<[^>]+>", "", text))
    if codes:
        return COUNTRY.get(codes[-1], codes[-1])
    t = re.sub(r"[{}'\[\]]|<[^>]+>|&nbsp;", " ", text)
    return re.sub(r"\s+", " ", t).strip()


def end_date(dates, title_year):
    """The last day of an event from its infobox date text ('8–16 November 2025', '15 December 2024 – {{nowrap|3 January 2025}}', '9–17 August'); None when unreadable."""
    text = re.sub(r"\{\{[^|}]*\||[{}]|<[^>]+>|&nbsp;", " ", dates or "")
    found = re.findall(r"(\d{1,2})\s+([A-Za-z]+)(?:\s+(\d{4}))?", text)
    found = [(int(d), MONTHS[m.lower()], int(y) if y else None) for d, m, y in found if m.lower() in MONTHS]
    if not found:
        found = [(int(d), MONTHS[m.lower()], int(y) if y else None) for m, d, y in re.findall(r"([A-Za-z]+)\s+(\d{1,2})(?:,?\s+(\d{4}))?", text) if m.lower() in MONTHS]
    if not found:
        return None
    d, m, y = found[-1]
    try:
        return date(y or title_year, m, d)
    except ValueError:
        return None


def champion_of(box):
    for key in ("winner", "champion", "champions", "gold", "winners"):
        v = box.get(key, "")
        if v and not re.search(r"\b(tbd|tba|vacant|none)\b", v, re.I) and not v.startswith("<!--"):
            return _team(v)              # '{{PDCFlag|Gerwyn Price|b=1}}' is Gerwyn Price, not the template's text
    return None


# ---- The final card (D, 2026-11-30: "India won" alone tells me nothing; give me the final) -------------------------------------

def _team(text):
    """A team or player from a box or bracket cell: '{{fhw|IND}}' -> India, '{{PDCFlag|Gerwyn Price|txt=(4)}}' -> Gerwyn Price, a link -> its text."""
    m = re.search(r"\{\{\s*(?:PDCFlag|flagathlete|flagicon[^|]*)\|((?:\[\[[^\]]*\]\]|[^|}])+)", text)
    if m and not re.fullmatch(r"[A-Z]{3}", m.group(1).strip()):
        v = m.group(1).strip()
        return name_of(v) if "[[" in v else v
    return name_of(text)


def _field(block, key):
    m = re.search(r"^\s*\|\s*" + key + r"\s*=\s*(.*)$", block, re.M)
    return m.group(1).strip() if m else ""


def final_of(text):
    """(team1, score1, score2, team2) of the event's final, or None. First the match box under a 'Final' / 'Gold medal match' / 'Grand final' heading
    ({{Fieldhockeybox}}, {{handballbox}}, {{Football box}}...: team1, score '3–1', team2), else the last round of a bracket (RDn-team01/02, RDn-score01/02)."""
    sec = re.search(r"^=+\s*(?:Final|Gold medal match|Grand final|Gold medal game)\s*=+\s*$(.*?)(?=^=+[^=]|\Z)", text, re.M | re.S | re.I)
    if sec:
        box = re.search(r"\{\{\s*[A-Za-z #:]*box\b(.*?)\n\}\}", sec.group(1), re.S | re.I)
        if box:
            b = box.group(1)
            sc = re.search(r"(\d+)\s*[–\-−]\s*(\d+)", re.sub(r"<[^>]+>|\{\{[^}]*\}\}", " ", _field(b, "score")))
            t1, t2 = _team(_field(b, "team1")), _team(_field(b, "team2"))
            if sc and t1 and t2:
                return t1, int(sc.group(1)), int(sc.group(2)), t2
    rounds = [int(n) for n in re.findall(r"\|\s*RD(\d+)-team02\s*=", text)]
    if rounds:
        n = max(rounds)
        t1, t2 = re.search(rf"RD{n}-team01\s*=\s*([^\n]*)", text), re.search(rf"RD{n}-team02\s*=\s*([^\n]*)", text)
        s1, s2 = re.search(rf"RD{n}-score01\s*=\s*(\d+)", text), re.search(rf"RD{n}-score02\s*=\s*(\d+)", text)
        if t1 and t2 and s1 and s2:
            return _team(t1.group(1)), int(s1.group(1)), int(s2.group(1)), _team(t2.group(1))
    return None


def card_html(name, year, box, final, champ=None):
    """The final as a small table: the title row (the event), a grey line (where and when), then 'Final · winner · score · runner-up' with the winner first and
    in gold; grey lines under it for third place and the top scorer when the page has them."""
    from html import escape as esc
    t1, s1, s2, t2 = final
    if (champ == t2) or (champ != t1 and s2 > s1):           # the champion first; when the page's champion matches neither name, the higher score
        t1, s1, s2, t2 = t2, s2, s1, t1
    where = ", ".join(x for x in (name_of(box.get("city") or box.get("location") or ""), name_of(box.get("country") or "")) if x)
    when = re.sub(r"\{\{[^|}]*\||[{}]|<[^>]+>|&nbsp;", " ", box.get("dates") or box.get("date") or "").strip()
    when = re.sub(r"\s+", " ", re.sub(r"\s*\d{4}\s*$", "", when))
    sub = " \u00b7 ".join(x for x in (where, when) if x)
    notes = []
    if box.get("third"):
        notes.append(f"Third: {name_of(box['third'])}")
    if box.get("top_scorer"):
        g = re.sub(r"\D", "", box.get("top_scorer_goals") or "")
        notes.append(f"Top scorer: {name_of(box['top_scorer'])}" + (f", {g} goals" if g else ""))
    foot = "".join(f'<tr><td class="mj-note" colspan="4">{esc(x)}</td></tr>' for x in notes)
    return (f'<div class="pts f1 mj"><div class="table-wrap"><table><colgroup><col style="width:14%"><col style="width:33%"><col style="width:20%"><col style="width:33%"></colgroup>'
            f'<thead><tr><th class="tt" colspan="4">{esc(name)} {year}' + (f'<span class="prog">{esc(sub)}</span>' if sub else "") + '</th></tr></thead>'
            f'<tbody><tr><td class="mj-lab">Final</td><td class="mj-win">{esc(t1)}</td><td class="mj-sc">{s1}\u2013{s2}</td><td class="mj-lose">{esc(t2)}</td></tr>{foot}</tbody></table></div></div>')


# ---- The run ------------------------------------------------------------------------------------

def candidates(today):
    """The calendar entries to look at today: (sport, name, titles, layout, year) for the current month (and next year's titles in November and December for events that run into January)."""
    out = []
    for sport, name, titles, months, layout in CALENDAR:
        if today.month in months:
            years = {today.year}
            if today.month >= 11 and 1 in months:
                years.add(today.year + 1)             # the PDC World Championship of December is titled with the next year
            for y in sorted(years):
                out.append((sport, name, [t.format(y=y) for t in titles], layout, y))
    return out


def run(wiki, today, fails=None):
    """[(sport key, card html, unique id, link)] for the events that ended in the last three days with a champion and a readable final on their page.
    wiki.wikitext(title) -> text ('' when missing)."""
    cards = []
    for sport, name, titles, layout, year in candidates(today):
        text = ""
        for t in titles:
            try:
                text = wiki.wikitext(t)
            except Exception:
                (fails if fails is not None else []).append(sport)
                continue
            if text:
                title = t
                break
        if not text:
            continue
        link = "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")
        try:
            box = infobox(text)
            end = end_date(box.get("dates") or box.get("date"), year)
            champ = champion_of(box)
            if end and champ and timedelta(0) <= today - end <= WINDOW:
                final = final_of(text)
                if final:                                  # the final as a card, never a bare "X won" (D, 2026-11-30); no final score on the page: left out
                    cards.append((sport, card_html(name, year, box, final, champ), f"maj:{title}", link))
        except Exception:
            (fails if fails is not None else []).append(sport)
    return cards


# ---- Before an event starts (D, 2026-12-06: "show events before they start") --------------------------------------------------------------
STARTING = [("swimming", "World Aquatics Championships", ["{y} World Aquatics Championships"], {6, 7, 8}, "infobox"),
            ("swimming", "World Short Course Championships", ["{y} World Aquatics Swimming Championships (25 m)"], {10, 11, 12}, "infobox"),
            ("athletics", "World Athletics Championships", ["{y} World Athletics Championships"], {8, 9}, "infobox"),
            ("athletics", "World Athletics Indoor Championships", ["{y} World Athletics Indoor Championships"], {2, 3}, "infobox")]
AHEAD_DAYS = 2
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def start_date(dates, title_year):
    """The first day of an event from its infobox date text ('8–16 November 2025' -> 8 Nov, '15 December 2024 – 3 January 2025' -> 15 Dec); None when unreadable."""
    text = re.sub(r"\{\{[^|}]*\||[{}]|<[^>]+>|&nbsp;", " ", dates or "")
    m = re.search(r"\b(\d{1,2})\s*(?:[–-]|to)\s*\d{1,2}\s+([A-Za-z]+)(?:\s+(\d{4}))?", text)        # '8–16 November 2025'
    if not (m and m.group(2).lower() in MONTHS):
        m = re.search(r"\b(\d{1,2})\s+([A-Za-z]+)(?:\s+(\d{4}))?", text)
        if not m or m.group(2).lower() not in MONTHS:
            return None
    try:
        return date(int(m.group(3)) if m.group(3) else title_year, MONTHS[m.group(2).lower()], int(m.group(1)))
    except ValueError:
        return None


def plain_place(text):
    """'[[Alexandra Palace]], [[London]]' -> 'Alexandra Palace, London'."""
    t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text or "")
    t = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|&nbsp;|'{2,}", " ", t)
    return re.sub(r"\s+", " ", t).strip(" ,")


def when_words(start, today):
    n = (start - today).days
    return "today" if n == 0 else "tomorrow" if n == 1 else f"on {WEEKDAYS[start.weekday()]}"


def upcoming(wiki, today, fails=None):
    """[(sport, text, uid, link)]: the calendar's events starting today or in the next two days, e.g. 'Starts tomorrow: PDC World Championship,
    Alexandra Palace, London (11 Dec to 3 Jan)'. A page without readable dates gives nothing."""
    out = []
    for sport, name, titles, months, _ in CALENDAR + STARTING:
        if today.month not in months and (today + timedelta(days=AHEAD_DAYS)).month not in months:
            continue
        for y in sorted({today.year} | ({today.year + 1} if today.month == 12 else set())):
            for t in titles:
                title = t.format(y=y)
                try:
                    text = wiki.wikitext(title)
                except Exception:
                    (fails if fails is not None else []).append(sport)
                    continue
                if not text:
                    continue
                box = infobox(text)
                dates = box.get("dates") or box.get("date")
                start, end = start_date(dates, y), end_date(dates, y)
                if start and 0 <= (start - today).days <= AHEAD_DAYS:
                    place = plain_place(box.get("venue") or box.get("location") or box.get("host city") or box.get("city") or "")
                    span = f" ({start.day} {start:%b} to {end.day} {end:%b})" if end and end > start else ""
                    out.append((sport, f"Starts {when_words(start, today)}: {name}" + (f", {place}" if place else "") + span, f"start:{title}",
                                "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")))
                break
    return out
