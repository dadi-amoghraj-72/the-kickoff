"""The Mac checker (D, 2026-11-30): at 9:30am Singapore time, after both Mac jobs should be done, check that they really ran this morning, and tell D on
Telegram only when one did not. Silent on a good morning. No Claude, no cost.

  - the cricket backup (6:40am): data/cricket_cache.json carries a "ran" stamp written on every run; it must be from today (Singapore date);
  - the watchdog (8:30am, may wait up to 45 minutes for a late GitHub run): preview/watchdog.log must have a "result:" line for today;
  - the 6:15am start and the 7:30 send check (D, 2026-12-06; 12 Dec): preview/trigger.log must have a "result:" line for today that is not "failed";
  - each job's last exit, as macOS (launchd) recorded it, must be 0.
Why: from 26 to 29 Nov 2026 both jobs failed every morning (iCloud had moved the project's files off the Mac) and nobody knew for days.

  .venv/bin/python scripts/mac_check.py --dry-run     print what it finds; send nothing
Log: preview/mac-check.log"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SGT = ZoneInfo("Asia/Singapore")
JOBS = {"cricket": "com.thekickoff.cricket", "watchdog": "com.thekickoff.watchdog", "6:15 start": "com.thekickoff.trigger", "7:30 send check": "com.thekickoff.sendcheck"}


def problems(today, cache, watchdog_log, exits, trigger_log=None):
    """[plain-English problem lines] for a Singapore date. cache: the cricket cache dict (or None); watchdog_log: the log's text; exits: {job: last exit text or None}."""
    out = []
    ran = (cache or {}).get("ran")
    try:
        ran_day = datetime.strptime(ran, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(SGT).date() if ran else None
    except ValueError:
        ran_day = None
    if ran_day != today:
        out.append("Cricket backup (6:40am) did not run this morning" + (f"; last ran {ran_day:%-d %b}" if ran_day else ""))
    mine = [ln for ln in watchdog_log.splitlines() if ln.startswith(today.isoformat())]
    if not any("result:" in ln for ln in mine):
        out.append("Watchdog (8:30am) did not finish this morning" + (" (it started but logged no result)" if mine else ""))
    elif any(re.search(r"result:\s*(failed|sent-not-pushed)", ln, re.I) for ln in mine):
        out.append("Watchdog (8:30am) reported a problem: " + next(ln for ln in mine if "result:" in ln).split("result:", 1)[1].strip()[:120])
    if trigger_log is not None:
        mine = [ln for ln in trigger_log.splitlines() if ln.startswith(today.isoformat()) and "result:" in ln]
        if not mine:
            out.append("The 6:55am start did not run this morning")
        elif "failed" in mine[-1]:
            out.append("The 6:15am start or 7:30 send failed: " + mine[-1].split("result:", 1)[1].strip()[:120])
    for job, ex in exits.items():
        if ex and ex.strip() not in ("0", "(never exited)"):
            out.append(f"macOS says the {job} job last ended with an error ({ex.strip()[:60]})")
    return out


def last_exit(label):
    try:
        txt = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{label}"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return "not loaded"
    if not txt:
        return "not loaded"
    m = re.search(r"last exit (?:code|reason) = (.+)", txt)
    return m.group(1) if m else None


def main():
    dry = "--dry-run" in sys.argv
    today = datetime.now(SGT).date()
    try:
        cache = json.loads((ROOT / "data" / "cricket_cache.json").read_text())
    except Exception:
        cache = None
    try:
        wlog = (ROOT / "preview" / "watchdog.log").read_text()
    except Exception:
        wlog = ""
    try:
        tlog = (ROOT / "preview" / "trigger.log").read_text()
    except Exception:
        tlog = ""
    found = problems(today, cache, wlog, {job: last_exit(label) for job, label in JOBS.items()}, tlog)
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  " + ("ok" if not found else " | ".join(found))
    print(line)
    (ROOT / "preview").mkdir(exist_ok=True)
    with (ROOT / "preview" / "mac-check.log").open("a") as f:
        f.write(line + "\n")
    if found and not dry:
        from kickoff.envfile import load_env
        from kickoff.telegram import send_message
        load_env()
        send_message("⚠ The Kickoff, Mac jobs this morning:\n" + "\n".join(f"• {p}" for p in found) + "\n(The edition itself comes from GitHub; this is about the Mac's backups.)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
