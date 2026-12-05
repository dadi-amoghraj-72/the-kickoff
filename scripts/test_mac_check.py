"""Tests for the Mac checker (scripts/mac_check.py). Run: .venv/bin/python scripts/test_mac_check.py"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mac_check import problems  # noqa: E402

results = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {detail}"))
    results.append(bool(ok))


D = date(2026, 11, 30)
GOOD_LOG = "2026-11-30 08:30:02  watchdog for 2026-11-30\n2026-11-30 08:30:03  result: ok\n"
GOOD = {"ran": "2026-11-29T22:40:05Z"}           # 6:40am SGT on the 30th
ok = {"cricket": "0", "watchdog": "0"}
check("a good morning: nothing to say", problems(D, GOOD, GOOD_LOG, ok) == [], problems(D, GOOD, GOOD_LOG, ok))
p = problems(D, {"ran": "2026-11-25T22:40:00Z"}, GOOD_LOG, ok)
check("cricket stale since 26 Nov: said, with the day it last ran", len(p) == 1 and "did not run" in p[0] and "26 Nov" in p[0], p)
p = problems(D, None, GOOD_LOG, ok)
check("no cricket cache at all: said", len(p) == 1 and "Cricket" in p[0], p)
p = problems(D, GOOD, "2026-11-29 08:30:02  watchdog for 2026-11-29\n2026-11-29 08:30:03  result: ok\n", ok)
check("watchdog did not run today: said", len(p) == 1 and "Watchdog" in p[0], p)
p = problems(D, GOOD, "2026-11-30 08:30:02  watchdog for 2026-11-30\n", ok)
check("watchdog started but no result: said", len(p) == 1 and "no result" in p[0], p)
p = problems(D, GOOD, "2026-11-30 08:30:02  watchdog for 2026-11-30\n2026-11-30 09:10:00  result: failed\n", ok)
check("watchdog failed: said", len(p) == 1 and "failed" in p[0], p)
p = problems(D, GOOD, GOOD_LOG, {"cricket": "1", "watchdog": "OS_REASON_CODESIGNING"})
check("macOS recorded failed exits: both said", len(p) == 2, p)
check("never exited yet is not an error", problems(D, GOOD, GOOD_LOG, {"cricket": "(never exited)", "watchdog": "0"}) == [])
T_OK = "2026-11-30 06:55:01  result: started GitHub's daily run\n"
check("6:55 start ran: nothing to say", problems(D, GOOD, GOOD_LOG, ok, T_OK) == [])
check("6:55 start skipped (already built) is fine", problems(D, GOOD, GOOD_LOG, ok, "2026-11-30 06:55:01  result: skip: already built\n") == [])
p = problems(D, GOOD, GOOD_LOG, ok, "2026-11-29 06:55:01  result: started GitHub's daily run\n")
check("6:55 start did not run today: said", len(p) == 1 and "6:55" in p[0], p)
p = problems(D, GOOD, GOOD_LOG, ok, "2026-11-30 06:55:01  result: failed (HTTP 401)\n")
check("6:55 start failed: said with the reason", len(p) == 1 and "401" in p[0], p)

import trigger  # noqa: E402
check("trigger: built -> skip", trigger.decide(True, False) == "skip: already built")
check("trigger: running -> skip", trigger.decide(False, True) == "skip: already running")
check("trigger: neither -> start", trigger.decide(False, False) == "start")

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
