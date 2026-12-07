"""Replay the saved days through today's checks, before a change goes live. Free: no Claude call, no network.

  .venv/bin/python scripts/replay.py            the last 14 saved days (data/claude_log/)
  .venv/bin/python scripts/replay.py --accept   mark the sentences now refused as meant to be refused (a new rule D asked for), then pass

A sentence that was published and would now be refused is a REGRESSION: the script lists each one with the reason and exits with an error, so
scripts/run_all_tests.py (which runs this through test_replay.py) stops the commit. A sentence refused then and accepted now is listed as RECOVERED."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import record  # noqa: E402


def text(reply):
    return reply if isinstance(reply, str) else " | ".join(str(v) for v in reply.values() if v)


def run(log_dir=None, days=14, accept=False, out=print):
    files = sorted(Path(log_dir or ROOT / "data" / "claude_log").glob("*.json"))[-days:]
    regress = recovered = total = 0
    for path in files:
        body = json.loads(path.read_text())
        changed = False
        for x, now in record.replay(body):
            total += 1
            was_ok = not x["problems"]
            if was_ok and now and not x.get("expect_refused"):
                if accept:
                    x["expect_refused"], changed = True, True
                    continue
                regress += 1
                out(f"REGRESSION {path.stem} {x['piece']}: {text(x['reply'])[:160]}\n    now refused: {'; '.join(now)[:300]}")
            elif not was_ok and not now:
                recovered += 1
                out(f"RECOVERED  {path.stem} {x['piece']}: {text(x['reply'])[:120]}")
        if changed:
            path.write_text(json.dumps(body, ensure_ascii=False) + "\n")
    out(f"\n{total} sentences from {len(files)} days replayed: {regress} regressions, {recovered} recovered")
    return regress


if __name__ == "__main__":
    sys.exit(1 if run(accept="--accept" in sys.argv) else 0)
