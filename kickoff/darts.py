"""The PDC World Darts Championship (Alexandra Palace, mid-December to 3 January; D, 2026-11-30): laid out like a tennis Slam.

Source: the championship's Wikipedia page ("2027 PDC World Darts Championship" for the 2026/27 event), which editors fill in within minutes of each match:
- the Schedule: one block per day ("Friday, 11 December 2026"), one table per session ("Evening session (19:00 GMT)"), one row per match:
  match no. || round (with a rowspan) || '''winner''' average || {{dart score|3|1}} || loser average || the sets, each {{dart score|3|2}} from player 1's side;
- the Draw: the seeds ("RD1-seed01 = 1", "Q" for an international qualifier) beside each first-round name.

What the edition shows (all written by code, no Claude):
- every match finished since the last edition, one table per round, two rows per match (winner above, in bold), the seed in square brackets after the name
  (as in tennis), the sets with the winner's in gold, and the three-dart average small and grey;
- standouts: Seed Out (a seed beaten by an unseeded player), Best Average of the day, a comeback from 0–2 down in sets;
- from the last 16, the matches still to come in grey (faded) under the results, so the whole end of the draw is there;
- On Today: each session that starts in the window, at its time in Singapore (kickoff/fixtures.py).
Times: the UK is on GMT in December and January, so a session's time is UTC. Never raises: a page that fails gives no block.
"""
import re
from datetime import date, datetime, timedelta, timezone
from html import escape as esc

TITLE = "{y} PDC World Darts Championship"
NAME = "PDC World Championship"
ROUNDS = {"1": "First Round", "2": "Second Round", "3": "Third Round", "4": "Fourth Round", "QF": "Quarter-finals", "SF": "Semi-finals", "F": "Final"}
ORDER = list(ROUNDS)
MATCHES = {"1": 64, "2": 32, "3": 16, "4": 8, "QF": 4, "SF": 2, "F": 1}
SETS_TO_WIN = {"1": 3, "2": 3, "3": 4, "4": 4, "QF": 5, "SF": 6, "F": 7}      # a match still being played (5–3 in the final) has no winner yet
LATE = ("4", "QF", "SF", "F")          # from the last 16: the matches still to come are shown, faded
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"], 1)}
RECENT = timedelta(hours=36)           # a match is new if its session began in the last day and a half (and it was not shown before)
SESSION_HOURS = 5                      # a session's matches are done within about five hours of its start


def season_of(today):
    """Wikipedia's page year: the championship that starts in December is named for the January its final is in (it starts on 11 Dec 2026 and
    is the "2027 PDC World Darts Championship", the PDC's "2026/27" championship)."""
    return today.year + 1 if today.month >= 7 else today.year


def in_window(today):
    """The championship's weeks: from 10 December to 5 January. The final starts at 3am on the 4th in Singapore, so a late
    result is on the page only in time for the 5th's edition."""
    return (today.month == 12 and today.day >= 10) or (today.month == 1 and today.day <= 5)


def _strip(cell):
    """A wikitext cell without its attributes ('style=... | x'), links ([[A (darts player)|A]] -> A) or templates other than dart score."""
    if "|" in cell and not cell.strip().startswith(("[[", "{{", "'''")) and re.match(r"^\s*(?:style|rowspan|colspan|align|scope|class|width)\s*=", cell):
        cell = cell.split("|", 1)[1] if "{{" not in cell.split("|", 1)[0] else cell
    return cell.strip()


def _name(cell):
    """('Michael Smith', 91.19, True) from "'''[[Michael Smith (darts player)|Michael Smith]]''' 91.19" (bold: the winner)."""
    won = "'''" in cell
    pf = re.search(r"\{\{\s*PDCFlag\s*\|([^{}]*)\}\}", cell, re.I)
    if pf:                                             # 19 Dec 2026: the page moved to {{PDCFlag|Henry Coates|avg=99.17|b=1}} (b=1: the winner); the table had no names
        parts = [p.strip() for p in re.sub(r"\[\[(?:[^\]|]+\|)?([^\]]+)\]\]", r"\1", pf.group(1)).split("|")]
        kv = dict(p.split("=", 1) for p in parts if "=" in p)
        nm = re.sub(r"\s*\((?:darts player)[^)]*\)$", "", next((p for p in parts if p and "=" not in p), ""))
        avg = (kv.get("avg") or "").strip()
        return nm, (float(avg) if re.fullmatch(r"\d{2,3}(?:\.\d{1,2})?", avg) else None), won or (kv.get("b") or "").strip() == "1"
    text = re.sub(r"\{\{[^{}]*\}\}", "", cell)
    m = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", text)
    nm = (m.group(2) or m.group(1)).strip() if m else re.sub(r"'''|\d+\.\d+", "", text).strip()
    nm = re.sub(r"\s*\((?:darts player)[^)]*\)$", "", nm)
    avg = re.findall(r"(\d{2,3}\.\d{1,2})", re.sub(r"\[\[[^\]]*\]\]", "", text))
    return nm, (float(avg[-1]) if avg else None), won


def _score(cell):
    m = re.search(r"\{\{\s*dart score\s*\|\s*(\d+)\s*\|\s*(\d+)", cell, re.I) or re.fullmatch(r"\s*(\d+)\s*[–-]\s*(\d+)\s*", re.sub(r"'''", "", cell))
    return (int(m.group(1)), int(m.group(2))) if m else None


def _day(title, year):
    """date from 'Friday, 11 December 2026' or 'Thursday, 11 December' (the year from the championship: December is the year before)."""
    m = re.search(r"(\d{1,2})\s+([A-Z][a-z]+)(?:\s+(\d{4}))?", title)
    if not m or m.group(2) not in MONTHS:
        return None
    month = MONTHS[m.group(2)]
    y = int(m.group(3)) if m.group(3) else (year - 1 if month == 12 else year)
    return date(y, month, int(m.group(1)))


def schedule(text, year):
    """Every match on the page: [{"no", "round", "start" (UTC), "p1", "p2", "avg1", "avg2", "score" (a, b) or None, "sets" [(a, b)], "winner" 1/2/None}]."""
    out = []
    part = text.split("==Draw==")[0].split("== Draw ==")[0]
    for blk in re.finditer(r"\{\{hidden begin[^\n]*?title=([^}\n]*)\}\}(.*?)\{\{hidden end\}\}", part, re.S):
        day = _day(blk.group(1), year)
        if not day:
            continue
        for tbl in re.split(r"\n\{\|", blk.group(2)):
            ses = re.search(r"session\s*\((\d{1,2}):(\d{2})", tbl)
            if not ses:
                continue
            start = datetime(day.year, day.month, day.day, int(ses.group(1)), int(ses.group(2)), tzinfo=timezone.utc)
            rnd, left = None, 0
            for line in tbl.split("\n"):
                if not line.startswith("|") or line.startswith(("|-", "|+", "|}")) or "||" not in line:
                    continue
                cells = [c for c in line[1:].split("||")]
                no = re.sub(r"\D", "", cells[0])
                if not no:
                    continue
                i = 1
                rc = cells[1] if len(cells) > 1 else ""
                if left <= 0 or re.search(r"rowspan", rc):
                    span = re.search(r"rowspan\s*=\s*\"?(\d+)", rc)
                    rnd = re.sub(r"'''|\s", "", rc.split("|")[-1]) or rnd
                    left = int(span.group(1)) if span else 1
                    i = 2
                left -= 1
                if len(cells) < i + 3:
                    continue
                p1, a1, w1 = _name(_strip(cells[i]))
                sc = _score(cells[i + 1])
                p2, a2, w2 = _name(_strip(cells[i + 2]))
                sets = [s for s in (_score(c) for c in cells[i + 3:]) if s]
                wo = bool(re.search(r"w/o|walkover", cells[i + 1], re.I))
                winner = (1 if sc[0] > sc[1] else 2) if sc and max(sc) >= SETS_TO_WIN.get(rnd, 1) and sc[0] != sc[1] else (1 if w1 else 2 if w2 else None)
                if rnd not in ROUNDS:
                    continue
                out.append({"no": int(no), "round": rnd, "start": start, "p1": p1, "p2": p2, "avg1": a1, "avg2": a2, "score": sc, "sets": sets, "walkover": wo,
                            "winner": winner if (sc or wo) else None})
    return out


def seeds(text):
    """{name: seed} for the 32 seeds, from the Draw's first round ("RD1-seed01 = 1" beside "RD1-team01 = {{...|Luke Littler|avg=...}}"). 'Q' is not kept."""
    out = {}
    for m in re.finditer(r"RD1-seed(\d+)\s*=\s*(\d+)\s*\n\s*\|\s*RD1-team\1\s*=\s*([^\n]*)", text):
        t = m.group(3)
        inv = re.search(r"PDCFlag\|([^|}]+)", t)
        nm = inv.group(1).strip() if inv else _name(t)[0]
        if nm:
            out[nm] = int(m.group(2))
    return out


def short(name):
    """'L. Littler'; 'M. van Gerwen' (a particle stays with the surname); one name stays as it is."""
    parts = name.split()
    if len(parts) < 2:
        return name
    i = next((k for k, p in enumerate(parts[1:], 1) if p[0].islower()), len(parts) - 1)
    return f"{parts[0][0]}. {' '.join(parts[i:])}"


def label(name, seed_of):
    s = seed_of.get(name)
    return short(name) + (f" [{s}]" if s else "")


def _avg(x):
    return f"{x:.2f}" if isinstance(x, float) else ""


def _sides(m):
    """(winner, loser) as (name, average, sets won); a walkover's winner has 'w/o' for sets."""
    sc = m["score"] or (("w/o", "") if m["winner"] == 1 else ("", "w/o"))
    a = (m["p1"], m["avg1"], sc[0])
    b = (m["p2"], m["avg2"], sc[1])
    return (a, b) if m["winner"] == 1 else (b, a)


def round_table(rnd, matches, seed_of, played, coming=()):
    """One round: title 'World Championship · First Round', the grey line 'n of 64 played'; two rows per match (winner above, bold, sets in gold), the average in its own
    small grey column; matches still to come (from the last 16) faded, 'v' rows with their time."""
    rows = ""
    for m in matches:
        (wn, wa, ws), (ln, la, ls) = _sides(m)
        rows += (f'<tr class="dt-w"><td class="dt-pl">{esc(label(wn, seed_of))}</td><td class="dt-s">{ws}</td><td class="dt-av">{_avg(wa)}</td></tr>'
                 f'<tr class="dt-l"><td class="dt-pl">{esc(label(ln, seed_of))}</td><td class="dt-s">{ls}</td><td class="dt-av">{_avg(la)}</td></tr>')
    for m, when in coming:
        a, b = (label(m["p1"], seed_of) if m["p1"] else "TBD"), (label(m["p2"], seed_of) if m["p2"] else "TBD")
        rows += (f'<tr class="dt-fut dt-w"><td class="dt-pl">{esc(a)}</td><td class="dt-s" rowspan="2">v</td><td class="dt-av dt-when" rowspan="2">{esc(when)}</td></tr>'
                 f'<tr class="dt-fut dt-l"><td class="dt-pl">{esc(b)}</td></tr>')
    prog = f"{played} of {MATCHES[rnd]} played" if MATCHES[rnd] > 1 else "Best of 13 sets"
    return (f'<div class="darts"><table><colgroup><col style="width:62%"><col style="width:14%"><col style="width:24%"></colgroup>'
            f'<thead><tr><th class="tt" colspan="3">World Championship · {ROUNDS[rnd]}{f"<span class=prog>{esc(prog)}</span>" if prog else ""}</th></tr>'
            f'<tr class="dt-hd"><th></th><th>Sets</th><th>Avg</th></tr></thead><tbody>{rows}</tbody></table></div>')


def standouts(new, seed_of):
    """Seed Out, Best Average, Comeback: what the results alone can prove."""
    out = []
    for m in new:
        (wn, _, ws), (ln, _, ls) = _sides(m)
        if seed_of.get(ln) and not seed_of.get(wn) and not m.get("walkover"):
            out.append((seed_of[ln], f"Seed Out: {label(ln, seed_of)} lost {ls}–{ws} to {wn}."))
    out = [t for _, t in sorted(out)]
    best = max(((a, n, m) for m in new for n, a in ((m["p1"], m["avg1"]), (m["p2"], m["avg2"])) if isinstance(a, float)), default=None, key=lambda t: t[0])
    if best and best[0] >= 95:
        a, n, m = best
        other = m["p2"] if n == m["p1"] else m["p1"]
        out.append(f"Best Average: {n} {a:.2f} against {other}.")
    for m in new:
        if len(m["sets"]) < 3 or not m["score"]:
            continue
        side = 0 if m["winner"] == 1 else 1
        first2 = m["sets"][:2]
        if all(s[1 - side] > s[side] for s in first2):
            (wn, _, ws), (ln, _, ls) = _sides(m)
            out.append(f"Comeback: {wn} beat {ln} {ws}–{ls} from 0–2 down in sets.")
    return out


def _sgt(t):
    s = t + timedelta(hours=8)
    h = s.strftime("%I").lstrip("0")
    return f"{s.strftime('%a')} {h}{'' if s.minute == 0 else s.strftime(':%M')}{s.strftime('%p').lower()}"


def block(text, now, seen=()):
    """(html, [uids shown], final line or None) for one edition. seen: the uids already shown ('darts:2027:12')."""
    year_ = season_of((now + timedelta(hours=8)).date())
    games = schedule(text, year_)
    if not games:
        return "", [], None
    seed_of = seeds(text)
    for m in games:                                    # a match counts as played once it has a result and its session has begun (a saved page replays its own mornings)
        if m["start"] > now:
            m["winner"], m["score"], m["sets"], m["avg1"], m["avg2"] = None, None, [], None, None
    done = [m for m in games if m["winner"]]
    new = [m for m in done if f"darts:{year_}:{m['no']}" not in set(seen) and now - m["start"] <= RECENT and m["start"] <= now]
    late = [m for m in games if not m["winner"] and m["p1"] and m["p2"] and timedelta(hours=SESSION_HOURS) <= now - m["start"] <= RECENT]
    if not new and not late:
        return "", [], None
    html = ""
    for rnd in sorted({m["round"] for m in new}, key=ORDER.index):
        these = sorted((m for m in new if m["round"] == rnd), key=lambda m: m["no"])
        played = sum(1 for m in done if m["round"] == rnd)
        coming = []
        if rnd in LATE:
            coming = [(m, _sgt(m["start"])) for m in sorted(games, key=lambda m: m["no"]) if m["round"] == rnd and not m["winner"]]
        html += round_table(rnd, these, seed_of, played, coming)
    # the next round, once it has names and is from the last 16: shown faded under today's results (the whole end of the draw)
    last = max((ORDER.index(m["round"]) for m in new), default=0)
    if last + 1 < len(ORDER) and ORDER[last + 1] in LATE and all(not (m["round"] == ORDER[last] and not m["winner"]) for m in games):
        nxt = [(m, _sgt(m["start"])) for m in sorted(games, key=lambda m: m["no"]) if m["round"] == ORDER[last + 1] and not m["winner"]]
        if nxt:
            html += round_table(ORDER[last + 1], [], seed_of, 0, nxt)
    if late:                                          # the session should be over but the page has no result yet: said, and it comes in the next edition
        html += ('<p class="muted">Not on the source yet, so in a later edition: '
                 + esc("; ".join(f"{short(m['p1'])} v {short(m['p2'])}" for m in late)) + ".</p>")
    lines = standouts(new, seed_of)
    if lines:
        html += '<ul class="standouts">' + "".join(f"<li>{esc(t)}</li>" for t in lines) + "</ul>"
    final = next((m for m in new if m["round"] == "F"), None)
    champ = None
    if final:
        (wn, _, ws), (ln, _, ls) = _sides(final)
        champ = f"Darts: {wn} won the {NAME}, {ws}–{ls} against {ln}"
    return html, [f"darts:{year_}:{m['no']}" for m in new], champ


def final_facts(text, now, seen=()):
    """The new final's facts for its wrap (kickoff/wrap.py), or None: the match itself and the champion's earlier rounds."""
    from kickoff import wrap
    year_ = season_of((now + timedelta(hours=8)).date())
    games = [m for m in schedule(text, year_) if m["winner"] and m["score"] and m["start"] <= now]
    final = next((m for m in games if m["round"] == "F" and f"darts:{year_}:{m['no']}" not in set(seen) and now - m["start"] <= RECENT), None)
    if not final:
        return None
    champ = _sides(final)[0][0]
    route = []
    for m in sorted(games, key=lambda m: m["no"]):
        (wn, _, ws), (ln, _, ls) = _sides(m)
        if wn == champ and m is not final:
            route.append(f"beat {ln} {ws}-{ls} in the {ROUNDS[m['round']].lower()}")
    return wrap.darts_facts(final, seeds(text), route)


def played_lately(source, now):
    """Did a session end in the last day? (Its matches should then be on the page; a rest day is not a miss.) False when the page cannot be read."""
    if not in_window((now + timedelta(hours=8)).date()):
        return False
    try:
        text = source.wikitext(TITLE.format(y=season_of((now + timedelta(hours=8)).date()))) or ""
        return any(timedelta(hours=SESSION_HOURS) <= now - m["start"] <= timedelta(hours=24) for m in schedule(text, season_of((now + timedelta(hours=8)).date())))
    except Exception:
        return False


def run(source, now, seen=()):
    """(html, uids, champion line or None, page title) for the edition, or ("", [], None, title) out of season or when the page fails."""
    today = (now + timedelta(hours=8)).date()
    title = TITLE.format(y=season_of(today))
    if not in_window(today):
        return "", [], None, title
    try:
        text = source.wikitext(title)
    except Exception:
        return "", [], None, title
    if not text:
        return "", [], None, title
    try:
        html, uids, champ = block(text, now, seen)
    except Exception:
        return "", [], None, title
    return html, uids, champ, title


def _surname(name):
    return (name or "").split()[-1].lower() if (name or "").split() else ""


def old_players(text, now, seen=()):
    """(old, new): surnames (lower case) of players whose result an earlier edition's table already showed and who have no new result today,
    and of players with a result not shown yet.
    18 Dec 2026: a BBC feed line, 'Luke Humphries and Van Barneveld won their matches... Josh Rock was beaten', retold the 17 Dec table as news."""
    year_ = season_of((now + timedelta(hours=8)).date())
    seen = set(seen)
    old, new = set(), set()
    for m in schedule(text, year_):
        if not m["winner"] or m["start"] > now:
            continue
        side = old if f"darts:{year_}:{m['no']}" in seen else new
        side.update(s for s in (_surname(m["p1"]), _surname(m["p2"])) if s)
    return old - new, new


def retells(line, old, new=()):
    """True when a darts feed line names a player in old and no player with a new result (old_players): a result already told."""
    named = lambda names: any(re.search(rf"\b{re.escape(s)}\b", line, re.I) for s in names)  # noqa: E731
    return named(old) and not named(new)


def sessions(text, year, now, end):
    """[(start UTC, round label, matches)] for each session starting between now and end, from the schedule (On Today)."""
    games = schedule(text, year)
    by = {}
    for m in games:
        if now <= m["start"] < end and not m["winner"]:
            by.setdefault(m["start"], []).append(m)
    out = []
    for t, ms in sorted(by.items()):
        rounds = list(dict.fromkeys(ROUNDS[m["round"]] for m in ms))
        out.append((t, " & ".join(rounds), ms))
    return out
