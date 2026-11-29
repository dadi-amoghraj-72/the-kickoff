"""The demo page for the darts section (D, 2026-11-30): ONLY the new piece, from the REAL 2025/26 World Championship page (saved in tests/fixtures/darts),
seen on four real mornings: the opening night, a busy first-round day, the last 16, and the final. Writes docs/demo/darts.html. Free, no Claude.
Run: .venv/bin/python scripts/demo_darts.py   then   swift scripts/tools/shot.swift docs/demo/darts.html /tmp/demo.png 360"""
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import darts, render  # noqa: E402

text = (ROOT / "tests/fixtures/darts/2026.wiki").read_text()
mornings = [("Friday 12 Dec 2025: the opening night", datetime(2025, 12, 11, 23, 30, tzinfo=timezone.utc)),
            ("Wednesday 17 Dec 2025: a full first-round day", datetime(2025, 12, 16, 23, 30, tzinfo=timezone.utc)),
            ("Wednesday 31 Dec 2025: the last 16, quarter-finals to come", datetime(2025, 12, 30, 23, 30, tzinfo=timezone.utc)),
            ("Sunday 4 Jan 2026: the final", datetime(2026, 1, 3, 23, 30, tzinfo=timezone.utc))]
sections = []
for i, (label, now) in enumerate(mornings):
    html, uids, champ = darts.block(text, now, ())
    sections.append({"id": f"darts-{i}", "title": "Darts", "html": f'<p class="subhead">{label}. Real results.</p>' + html + (f'<p class="muted">Headline: {champ}</p>' if champ else "")})
ed = {"date": date.today().isoformat(), "dummy": False, "headlines": [], "sections": sections, "built": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "claude": "off"}
(ROOT / "docs/demo/darts.html").write_text(render.render_edition(ed))
print("wrote docs/demo/darts.html")
