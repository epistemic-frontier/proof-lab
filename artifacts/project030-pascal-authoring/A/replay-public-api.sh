#!/usr/bin/env bash
# Recreate Route A's final proof from its archived Python source.
set -euo pipefail
if [[ $# != 3 ]]; then
    echo "Usage: $0 SEED_MM METAMATH INSTALLED_PYTHON" >&2
    exit 2
fi
seed=$(realpath "$1")
metamath=$(realpath "$2")
# Preserve the venv's interpreter path even if bin/python is a symlink.
python=$(cd "$(dirname "$3")" && pwd)/$(basename "$3")
here=$(cd "$(dirname "$0")" && pwd)
run=$(mktemp -d)
trap 'rm -rf "$run"' EXIT
mkdir -p "$run/input" "$run/author/temp"
ln -s "$seed" "$run/input/seed.mm"
cd "$run/input"
"$metamath" 'set scroll continuous' 'set width 9999' 'read seed.mm' \
    'show proof cramertripp /normal' exit > display.txt
cd "$run/author"
"$python" -I - "$here" <<'PY'
import hashlib
import json
import re
import sys
from pathlib import Path

here = Path(sys.argv[1])
info = json.loads((here.parent / "run.json").read_bytes())["common_input_sha256"]
inputs = Path("../input")
display = (inputs / "display.txt").read_bytes()
body = display.split(b"Clip out the proof below this line to put it in the source file:", 1)[1]
rpn = b" ".join(body.split(b"$.", 1)[0].split()) + b"\n"
(inputs / "normal.rpn").write_bytes(rpn)
for name in ("seed.mm", "normal.rpn"):
    if hashlib.sha256((inputs / name).read_bytes()).hexdigest() != info[name]:
        raise ValueError(f"trial input differs: {name}")
source = (here / "authoring-source.txt").read_text()
parts = re.split(r"^===== temp/(\w+\.py) =====\n", source, flags=re.M)
for name, script in zip(parts[1::2], parts[2::2], strict=True):
    (Path("temp") / name).write_text(script)
PY
patch --batch --fuzz=0 -p1 < "$here/public-api.patch"
unset PYTHONPATH
"$python" temp/extract.py
"$python" temp/author.py
cmp candidate.proof "$here/candidate.proof"
cmp helpers.mm "$here/helpers.mm.txt"
echo "Reproduced the archived target proof and both helpers byte for byte."
