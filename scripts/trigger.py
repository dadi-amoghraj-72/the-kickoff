"""Read before sending (D, 12 Dec 2026): at 6:15am this starts the build with hold=true (published, not sent); the 6:25 morning check reads it and runs
`trigger.py --send [--note "..."]`; at 7:30 (scripts/com.thekickoff.sendcheck.plist) `trigger.py --send` sends it as built if nothing has gone out.
`--send` does nothing when data/sent/<today> is on GitHub, so there is never a second message.

Before 12 Dec: the Mac's 6:55am start (D, 2026-12-06): GitHub's own timer starts the daily run 30 to 90 minutes late, so on 2, 3 and 5 Dec the edition came after 8.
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


def sent_today(day):
    """True when today's message has gone out (data/sent/<day> on GitHub)."""
    try:
        _get(f"https://api.github.com/repos/{REPO}/contents/data/sent/{day}")
        return True
    except Exception:
        return False


def send(day):
    """Ask GitHub to send today's message (a run with ping=true: it builds nothing when the day is built). Nothing when it was sent, or not built yet."""
    if sent_today(day):
        log("result: send skipped, already sent")
        return 0
    if not built_today(day):
        log("result: send skipped, today is not built yet (GitHub's own run will build and send)")
        return 0
    note = sys.argv[sys.argv.index("--note") + 1] if "--note" in sys.argv else ""
    if "--fallback" in sys.argv and not note:
        # The 7:30 Mac send: the morning check did not send, so it did not read the page. Say so in the message (D, 14 Dec: failures must be loud).
        note = "Not checked before sending: the morning check did not run today."
    if "--dry-run" in sys.argv:
        log("result: would send (dry run)")
        return 0
    r = subprocess.run([str(GH), "workflow", "run", "daily.yml", "-R", REPO, "-f", "ping=true"] + (["-f", f"note={note}"] if note else []),
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        log(f"result: send failed ({(r.stderr or r.stdout).strip()[:150]})")
        return 1
    log("result: asked GitHub to send today's message")
    return 0


def main():
    day = datetime.now(ZoneInfo("Asia/Singapore")).date().isoformat()
    if "--send" in sys.argv:
        return send(day)
    what = decide(built_today(day), running())
    if what != "start" or "--dry-run" in sys.argv:
        log(f"result: {what}" + (" (dry run)" if "--dry-run" in sys.argv else ""))
        return 0
    r = subprocess.run([str(GH), "workflow", "run", "daily.yml", "-R", REPO, "-f", "claude=true", "-f", "hold=true"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        log(f"result: failed ({(r.stderr or r.stdout).strip()[:150]})")
        return 1
    log("result: started GitHub's daily run (held for the morning check)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
