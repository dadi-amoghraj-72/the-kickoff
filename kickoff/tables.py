"""League tables: what to show today (full, changed, or unchanged) and what to remember for tomorrow."""
from datetime import date

from kickoff import render as r

COLUMNS = [("#", True), ("Team", False), ("P", True), ("GD", True), ("Pts", True), ("+/-", True)]


def zone_for(note):
    n = (note or "").lower()
    if "relegat" in n:
        return "lilac" if "play" in n else "rose"
    if "champions" in n:
        return "blue"
    if "europa" in n or "conference" in n:
        return "lilac"
    return None


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def signature(rows):
    return [[x["id"], x["rank"], x["points"], x["played"]] for x in rows]


def decide(rows, saved, edition_date, tuesday_only=False):
    """Returns {"mode": "full" | "changed" | "unchanged" | "skip", "since": day name (unchanged only)}."""
    is_tuesday = edition_date.weekday() == 1
    if tuesday_only:
        return {"mode": "full" if is_tuesday else "skip"}
    if is_tuesday or not saved:
        return {"mode": "full"}
    if signature(rows) == saved["rows"]:
        return {"mode": "unchanged", "since": date.fromisoformat(saved["published"]).strftime("%A")}
    return {"mode": "changed"}


def movement(x, before):
    """▲n / ▼n / – against the last table shown (before: {team id: rank}); blank when there is no earlier table or the team was not in it."""
    return r.move(before[x["id"]] - x["rank"]) if before and x["id"] in before else ""


ARSENAL = {"359", "19973"}      # Arsenal and Arsenal Women (ESPN team ids)


def is_arsenal(x):
    return str(x.get("id")) in ARSENAL or x.get("abbr") == "ARS" or (x.get("short") or x.get("team")) in ("Arsenal", "Arsenal Women")


def _table_html(name, rows, before=None, top_n=None):
    """Club names are the short ones (Man City, Brighton), so the six columns fit a 360px screen on one line each.
    top_n (D, 2026-12-06): the table shows its top rows (6 in the Premier League, 3 elsewhere) and Arsenal; a "Show full table" tap opens every row in place
    and closes back. Rows past top_n carry the class "xtra", hidden until the tap (CSS :has on the wrapper)."""
    zones = [zone_for(x["zone"]) for x in rows]
    body = [[x.get("short") or x["team"], x["played"], f"{x['gd']:+d}", x["points"], movement(x, before)] for x in rows]
    body = [[x["rank"]] + b for x, b in zip(rows, body)]
    folding = bool(top_n) and len(rows) > top_n
    classes = []
    for i, x in enumerate(rows):
        c = ["hl"] if is_arsenal(x) else []                                          # D: Arsenal's row in gold in a league table
        if folding and i >= top_n:
            c.append("gapabove" if is_arsenal(x) else "xtra")                      # Arsenal outside the top rows stay visible, set apart (D, 2026-11-08)
        classes.append(" ".join(c))
    html = r.title_row(r.table(name, COLUMNS, body, zones=zones, row_classes=classes))
    if not folding:
        return html
    return (f'<div class="tblx">{html}<details class="more"><summary><span class="op">Show full table</span>'
            f'<span class="cl">Show top {top_n} only</span></summary></details></div>')


def block(name, rows, decision, leaders="", before=None, top_n=6):
    """The HTML for one league's table, following the decision. Leaders go under a table that is shown."""
    mode = decision["mode"]
    if mode == "skip":
        return ""
    if mode == "unchanged":
        return f'<p class="muted"><strong>{r.esc(name)}:</strong> No change since {decision["since"]}.</p>'
    return _table_html(name, rows, before, top_n) + leaders


def before_of(saved_entry):
    """{team id: rank} from the last table that was shown (the saved signature), or None."""
    return {x[0]: x[1] for x in saved_entry["rows"]} if saved_entry else None


def one(name, rows, saved_entry, edition_date, tuesday_only=False, leaders_fn=None, top_n=6):
    """One league's table block and its new state entry (None if nothing was published).
    leaders_fn is called only when the table is actually shown, so no requests are wasted."""
    decision = decide(rows, saved_entry, edition_date, tuesday_only=tuesday_only)
    shown = decision["mode"] in ("full", "changed")
    html = block(name, rows, decision, (leaders_fn() or "") if (shown and leaders_fn) else "", before_of(saved_entry), top_n)
    entry = {"published": edition_date.isoformat(), "rows": signature(rows)} if shown else None
    return html, entry


def tables_html(tables, state, edition_date, leagues, tuesday_only=(), leaders=None):
    """tables: {league_id: rows or None if the source failed}. leagues: {league_id: display name}.
    Returns (html, new_state). State changes only for tables that were actually shown."""
    new_state, parts = dict(state), []
    for league, name in leagues.items():
        rows = tables.get(league)
        if rows is None:
            parts.append(r.no_data(f"{name} table"))
            continue
        decision = decide(rows, state.get(league), edition_date, tuesday_only=league in tuesday_only)
        parts.append(block(name, rows, decision, (leaders or {}).get(league, ""), before_of(state.get(league))))
        if decision["mode"] in ("full", "changed"):
            new_state[league] = {"published": edition_date.isoformat(), "rows": signature(rows)}
    return "".join(parts), new_state
