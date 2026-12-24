"""Run every offline test suite, several at a time (each is its own process). Exits with an error if any suite fails.

  .venv/bin/python scripts/run_all_tests.py
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WORKERS = 5            # half the Mac's cores
here = Path(__file__).resolve().parent


def suite(path):
    return path, subprocess.run([sys.executable, str(path)], capture_output=True, text=True)


failed = []
with ThreadPoolExecutor(WORKERS) as pool:
    for path, run in pool.map(suite, sorted(here.glob("test_*.py"))):       # in name order, whatever finishes first
        last = (run.stdout.strip().splitlines() or ["(no output)"])[-1]
        print(f"{'ok  ' if run.returncode == 0 else 'FAIL'}  {path.stem:14} {last}")
        if run.returncode != 0:
            failed.append(path.stem)
print("\nALL SUITES PASS" if not failed else f"\nFAILING: {', '.join(failed)}")
sys.exit(1 if failed else 0)
