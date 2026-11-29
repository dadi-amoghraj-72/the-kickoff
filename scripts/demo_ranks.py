"""The demo for the rank tags beside team names (D, 2026-11-30): NBA "(E3)", NFL "(AN3)", long names with the city shortened. Live from ESPN, with the
real saved standings (data/state), only the scoreboards. Writes docs/demo/ranks.html. Free, no Claude. Run: .venv/bin/python scripts/demo_ranks.py"""
import copy
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import nba, nfl, render  # noqa: E402
from kickoff.sources import espn_nba, espn_nfl  # noqa: E402

now = datetime.now(timezone.utc)
day = now.astimezone(ZoneInfo("Asia/Singapore")).date()
load = lambda n: json.loads((ROOT / "data/state" / n).read_text())  # noqa: E731
sections = []
st = load("nba.json")
st["reported"] = []
out = nba.run(now, day, st, espn_nba.Source())
board = re.search(r'<div class="table-wrap nbaone.*?</table></div>|<table class="nbaone.*?</table>', out["html"], re.S)
sections.append({"id": "nba", "title": "NBA", "html": '<p class="subhead">Last night, live from ESPN. (E3) = 3rd in the East going into the game.</p>' + (board.group(0) if board else out["html"])})
st = load("nfl.json")
st["reported"] = []
o = nfl.run(now, day, st, espn_nfl.Source())
b = re.search(r'<div class="nflsb">.*?</table></div>', o["html"], re.S)
sections.append({"id": "nfl", "title": "NFL", "html": '<p class="subhead">This week, live from ESPN. (AN3) = AFC North, 3rd going into the week.</p>' + (b.group(0) if b else o["html"])})
ed = {"date": day.isoformat(), "dummy": False, "headlines": [], "sections": sections, "built": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "claude": "off"}
(ROOT / "docs/demo/ranks.html").write_text(render.render_edition(ed))
print("wrote docs/demo/ranks.html")
