#!/usr/bin/env bash
# Recreate both timed submissions with the archived author programs.
set -euo pipefail
if [[ $# != 4 ]]; then
    echo "Usage: $0 SEED_MM METAMATH NATIVE_ENV_PYTHON DIRECT_ENV_PYTHON" >&2
    exit 2
fi
seed=$(realpath "$1")
metamath=$(realpath "$2")
# Resolve directory names, preserving each virtual environment's interpreter symlink.
native=$(cd "$(dirname "$3")" && pwd)/$(basename "$3")
direct=$(cd "$(dirname "$4")" && pwd)/$(basename "$4")
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
unset PYTHONPATH PYTHONHOME
mkdir -p "$work"/{input,A,B}
ln -s "$seed" "$work/input/seed.mm"
cd "$work/input"
"$metamath" 'set scroll continuous' 'set width 9999' 'read seed.mm' \
    'show proof cramertripp /lemmon /renumber /no_repeated_steps' 'show proof cramertripp /normal' exit > displays.txt
"$direct" -I - "$here/run.json" <<'PY'
import hashlib
import json
import re
import sys
from pathlib import Path

log = Path("displays.txt").read_bytes()
if b"?Error" in log:
    raise ValueError("Metamath could not display the proof")
section = log.split(b"MM> show proof cramertripp /lemmon /renumber /no_repeated_steps\n", 1)[1]
rows = [r for r in section.split(b"MM>", 1)[0].splitlines() if re.match(rb"^\s*\d+ .+ \$[aep] ", r)]
Path("cramertripp-steps.txt").write_bytes(b"\n".join(rows) + b"\n")
body = log.split(b"Clip out the proof below this line to put it in the source file:", 1)[1]
Path("normal.rpn").write_bytes(b" ".join(body.split(b"$.", 1)[0].split()) + b"\n")
pins = json.loads(Path(sys.argv[1]).read_bytes())["common_input_sha256"]
for name in ("seed.mm", "cramertripp-steps.txt", "normal.rpn"):
    if hashlib.sha256(Path(name).read_bytes()).hexdigest() != pins[name]:
        raise ValueError(f"unexpected {name}")
PY

for route in A B; do
    cd "$work/$route"
    for source in "$here/$route"/source/*.py.txt; do
        file=$(basename "$source" .txt)
        cp "$source" "$file"
    done
    if [[ "$route" == A ]]; then
        "$native" setup.py
        "$native" author.py
        cmp target-check.json "$here/A/target-check.json"
        cmp helper-check.json "$here/A/helper-check.json"
    else
        "$direct" author.py
    fi
    cmp candidate.proof "$here/$route/candidate.proof"
    cmp helpers.mm "$here/$route/helpers.mm.txt"
    echo "Reproduced $route proof and helpers."
done
