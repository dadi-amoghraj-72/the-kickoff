"""The 17 listed clubs, by ESPN team ID (names can change, IDs don't). Codes are our own three letters."""

# id: (name, code, group). "big6" clubs get full Premier League notes; Arsenal also has its own section.
CLUBS = {
    "359": ("Arsenal", "ARS", "big6"), "382": ("Manchester City", "MCI", "big6"),
    "360": ("Manchester United", "MUN", "big6"), "364": ("Liverpool", "LIV", "big6"),
    "363": ("Chelsea", "CHE", "big6"), "367": ("Tottenham", "TOT", "big6"),
    "132": ("Bayern Munich", "BAY", "listed"), "124": ("Borussia Dortmund", "BVB", "listed"),
    "160": ("Paris Saint-Germain", "PSG", "listed"), "111": ("Juventus", "JUV", "listed"),
    "114": ("Napoli", "NAP", "listed"), "110": ("Inter", "INT", "listed"),
    "103": ("AC Milan", "MIL", "listed"), "2572": ("Como", "COM", "listed"),
    "83": ("Barcelona", "BAR", "listed"), "86": ("Real Madrid", "RMA", "listed"),
    "1068": ("Atlético Madrid", "ATM", "listed"),
}
ARSENAL_ID = "359"


def is_listed(team_id):
    return str(team_id) in CLUBS


def is_big6(team_id):
    return CLUBS.get(str(team_id), (None, None, None))[2] == "big6"


def code(team_id, fallback=""):
    """Our three-letter code for a listed club, or ESPN's own code for anyone else."""
    return CLUBS[str(team_id)][1] if str(team_id) in CLUBS else fallback


# D, 2026-12-06 (House Style rule 12): a club's full name in a score grid when it fits one line of its column at 360px (107px, measured; D's clubs are in
# bold, so wider); otherwise a fixed short form, the same every day: ours below, else ESPN's own short name. Widths from the page font's measured letters
# (kickoff/static/glyph_widths.json, Josefin Sans 16px).
import json as _json
from pathlib import Path as _Path

GRID_PX = 106
_GLYPHS = _json.loads((_Path(__file__).parent / "static" / "glyph_widths.json").read_text())
GRID_SHORT = {"Tottenham Hotspur": "Tottenham", "Crystal Palace": "Palace", "Slovan Bratislava": "Slovan", "Internazionale": "Inter",
              "Paris Saint-Germain": "PSG", "Manchester United": "Man Utd", "Manchester City": "Man City", "Atlético Madrid": "Atlético",
              "Brighton & Hove Albion": "Brighton", "Wolverhampton Wanderers": "Wolves", "Borussia Mönchengladbach": "Gladbach"}


def text_px(text, bold=False):
    table = _GLYPHS["700" if bold else "400"]
    return sum(table.get(ch, 10.0) for ch in text)


def grid_name(team, bold=False):
    """team: {"name", "short"}. The name shown in a score grid: full if it fits, else our short form, else ESPN's; the shortest as a last resort."""
    full = team.get("name") or team.get("short") or ""
    options = [x for x in (full, GRID_SHORT.get(full), team.get("short")) if x]
    return next((x for x in options if text_px(x, bold) <= GRID_PX), min(options, key=lambda x: text_px(x, bold)))


# The names people use, put on the finished edition once (D, 6 Dec 2026: "no one calls it Internazionale"). The data and Claude keep ESPN's names,
# so the fact checks still match; only what D reads changes. One plain table.
READER_NAMES = {"Internazionale": "Inter Milan"}


def reader_names(obj):
    """The edition with READER_NAMES applied to every string in it."""
    if isinstance(obj, str):
        for a, b in READER_NAMES.items():
            obj = obj.replace(a, b)
        return obj
    if isinstance(obj, list):
        return [reader_names(x) for x in obj]
    if isinstance(obj, dict):
        return {k: reader_names(v) for k, v in obj.items()}
    return obj

