"""The GitHub workflow files must parse. On 14 Dec 2026 an unquoted value with ': ' inside
(KICKOFF_NOTE: ${{ ... 'Not checked before sending: ...' }}) made daily.yml invalid, and GitHub
would have refused every run until it was fixed. No YAML library here, so a plain rule:
an unquoted 'key: value' line whose value holds another ': ' is a YAML error."""
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
bad = []
for wf in sorted((root / ".github" / "workflows").glob("*.yml")):
    in_block = None
    for n, line in enumerate(wf.read_text().splitlines(), 1):
        indent = len(line) - len(line.lstrip())
        if in_block is not None:
            if line.strip() == "" or indent > in_block:
                continue  # inside a run: | block, anything goes
            in_block = None
        m = re.match(r"^(\s*)(- )?([\w.-]+):\s+(.*)$", line)
        if not m:
            continue
        value = m.group(4)
        if value.startswith(("|", ">")):
            in_block = indent
            continue
        if value.startswith(("'", '"', "#")):
            continue
        if ": " in value.split(" #")[0]:
            bad.append(f"{wf.name}:{n}: unquoted value holds ': ' -> {line.strip()}")


def check_rule_catches_the_14_dec_line():
    line = "          KICKOFF_NOTE: ${{ x && 'Not checked: y' || z }}"
    value = re.match(r"^(\s*)(- )?([\w.-]+):\s+(.*)$", line).group(4)
    assert ": " in value and not value.startswith(("'", '"'))


check_rule_catches_the_14_dec_line()
if bad:
    print("\n".join(bad))
    sys.exit(1)
print("workflows: all lines parse-safe")
