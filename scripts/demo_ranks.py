"""The demo for the rank tags beside team names (D, 2026-11-30): NBA "(E3)", NFL "(AN3)", full names (NBA on two centred lines). Live from ESPN, with the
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
from kickoff import bigstuff, nba, nfl, render  # noqa: E402
from kickoff.sources import espn_nba, espn_nfl  # noqa: E402

now = datetime.now(timezone.utc)
day = now.astimezone(ZoneInfo("Asia/Singapore")).date()
load = lambda n: json.loads((ROOT / "data/state" / n).read_text())  # noqa: E731
sections = []
lead = [{"text": "NFL: Steelers cut Rodgers after QB rips McCarthy in scorched-earth interview", "link": "https://www.espn.com/nfl/story/_/id/50595660/rodgers-heard-mccarthy-benching",
         "source": "ESPN", "us": True, "lead": True, "context": "Rodgers had been benched by head coach Mike McCarthy, and hit back at him in an interview on The Pat McAfee Show."},
        {"text": "Cricket: Sooryavanshi on 53-ball 204: 'I spoke to Yuvraj openly and backed my strengths'", "link": "https://www.espncricinfo.com", "source": "ESPNcricinfo", "us": True}]
sections.append({"id": "big", "title": "Biggest News", "html": '<p class="subhead">The lead story, as 26 Nov would have looked (the background line is an illustration).</p>' + bigstuff.html([], news=lead)})
st = load("nba.json")
st["reported"] = []
out = nba.run(now, day, st, espn_nba.Source())
board = re.search(r'<div class="nflsb nbaone">.*?</table></div>', out["html"], re.S)
sections.append({"id": "nba", "title": "NBA", "html": '<p class="subhead">Last night, live from ESPN. </p>' + (board.group(0) if board else out["html"])})
st = load("nfl.json")
st["reported"] = []
o = nfl.run(now, day, st, espn_nfl.Source())
b = re.search(r'<div class="nflsb">.*?</table></div>', o["html"], re.S)
sections.append({"id": "nfl", "title": "NFL", "html": '<p class="subhead">This week, live from ESPN. </p>' + (b.group(0) if b else o["html"])})
ed = {"date": day.isoformat(), "dummy": False, "headlines": [], "sections": sections, "built": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "claude": "off"}
(ROOT / "docs/demo/ranks.html").write_text(render.render_edition(ed))
print("wrote docs/demo/ranks.html")
