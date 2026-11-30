"""Runs the editor (kickoff/editor.py) on an edition that was already sent, to see what it would have changed. Uses Claude once (about 10 cents).

  .venv/bin/python scripts/editor_trial.py 2026-11-30 [out_dir] [model]

The stored edition is the page as D got it. The star candidates come from rebuilding that morning without Claude, from the state as it was before that
edition (taken from git). Writes out_dir/editor-<date>.html (the edited page) and out_dir/editor-<date>.json (every edit, rejection and flag)."""
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import daily, editor, render  # noqa: E402
from kickoff.envfile import load_env  # noqa: E402

day = date.fromisoformat(sys.argv[1])
out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "preview"
model = sys.argv[3] if len(sys.argv) > 3 else None
out_dir.mkdir(parents=True, exist_ok=True)
load_env()

ed = json.loads((ROOT / "data" / "editions" / f"{day}.json").read_text())
commit = subprocess.run(["git", "log", "-1", "--format=%H", f"--grep=^Edition {day}$"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
tmp = Path(tempfile.mkdtemp())
tar = subprocess.run(["git", "archive", f"{commit}^", "data/state"], capture_output=True, cwd=ROOT).stdout
tarfile.open(fileobj=io.BytesIO(tar)).extractall(tmp, filter="data")
st = daily.load_state(tmp / "data" / "state")
now = datetime.fromisoformat(ed["built"].replace("Z", "+00:00"))

print("Rebuilding the morning without Claude for the star candidates ...", flush=True)
plain = daily.build_edition(now, day, st, daily.real_adapters(None), "off", None, None, editor_on=False)
events = plain["events"]

import anthropic  # noqa: E402
new, rec = editor.review(ed, events, anthropic.Anthropic(), day, model=model)
(out_dir / f"editor-{day}.json").write_text(editor.dump(rec))
page = render.render_edition({**new, "home": "../index.html"})
(out_dir / f"editor-{day}.html").write_text(page)
print(editor.dump({k: rec.get(k) for k in ("applied", "rejected", "flags", "error", "usage", "wire")}))
print("Headlines before:", ed.get("headlines"))
print("Headlines after: ", new.get("headlines"))
print(f"Wrote {out_dir / f'editor-{day}.html'}")
