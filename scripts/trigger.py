"""The Mac's 6:55am start (D, 2026-12-06): GitHub's own timer starts the daily run 30 to 90 minutes late, so on 2, 3 and 5 Dec the edition came after 8.
At 6:55am Singapore time (scripts/com.thekickoff.trigger.plist) this asks GitHub to start the daily run now, with Claude and the ping. GitHub's own
timer stays as the backup (the workflow skips a day that is already built, so there is never a second edition or ping), and so does the 8:30 watchdog.

  .venv/bin/python scripts/trigger.py --dry-run     say what it would do; start nothing
  .venv/bin/python scripts/trigger.py               the real start
Log: preview/trigger.log (one "result:" line a day, read by scripts/mac_check.py)."""
import json
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
REPO = "dadi-amoghraj-72/the-kickoff"
GH = Path.home() / ".local" / "bin" / "gh"
LOG = ROOT / "preview" / "trigger.log"


def decide(built, running):
    """'skip: already built' / 'skip: already running' / 'start'."""
    if built:
        return "skip: already built"
    if running:
        return "skip: already running"
    return "start"


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "TheKickoff/1.0"}), timeout=20) as r:
        return json.loads(r.read())


def built_today(day):
    """True when today's edition is already on GitHub (the repo is public; no key)."""
    try:
        _get(f"https://api.github.com/repos/{REPO}/contents/data/editions/{day}.json")
        return True
    except Exception:
        return False


def running():
    for status in ("in_progress", "queued"):
        try:
            if _get(f"https://api.github.com/repos/{REPO}/actions/workflows/daily.yml/runs?status={status}&per_page=1").get("total_count"):
                return True
        except Exception:
            pass
    return False


def log(text):
    LOG.parent.mkdir(exist_ok=True)
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}"
    print(line)
    with LOG.open("a") as f:
        f.write(line + "\n")


def main():
    day = datetime.now(ZoneInfo("Asia/Singapore")).date().isoformat()
    what = decide(built_today(day), running())
    if what != "start" or "--dry-run" in sys.argv:
        log(f"result: {what}" + (" (dry run)" if "--dry-run" in sys.argv else ""))
        return 0
    r = subprocess.run([str(GH), "workflow", "run", "daily.yml", "-R", REPO, "-f", "claude=true", "-f", "ping=true"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        log(f"result: failed ({(r.stderr or r.stdout).strip()[:150]})")
        return 1
    log("result: started GitHub's daily run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
