"""The demo page for the final cards (D, 2026-11-30): ONLY the new piece, from four REAL Wikipedia pages saved in tests/fixtures/majors.
Writes docs/demo/finals.html. Free, no Claude. Run: .venv/bin/python scripts/demo_finals.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import majors, render  # noqa: E402

PAGES = [("Field hockey", "Women's Asian Champions Trophy", 2026, "2026_Womens_Asian_Champions_Trophy"), ("Field hockey", "Men's Asian Champions Trophy", 2026, "2026_Mens_Asian_Champions_Trophy"),
         ("Handball", "World Women's Handball Championship", 2025, "2025_World_Womens_Handball_Championship"), ("Darts", "Grand Slam of Darts", 2026, "2026_Grand_Slam_of_Darts")]
html, last = "", None
for sport, name, year, f in PAGES:
    t = (ROOT / f"tests/fixtures/majors/{f}.wiki").read_text()
    box = majors.infobox(t)
    if sport != last:
        html += f'<h4 class="sport{" first" if not html else ""}">{sport}</h4>'
        last = sport
    html += majors.card_html(name, year, box, majors.final_of(t), majors.champion_of(box))
ed = {"date": "2026-11-30", "dummy": False, "headlines": [], "sections": [{"id": "other-sports", "title": "Final Cards (Real Pages)", "html": html}], "built": "2026-11-30T00:00:00Z", "claude": "off"}
(ROOT / "docs/demo/finals.html").write_text(render.render_edition(ed))
print("wrote docs/demo/finals.html")
