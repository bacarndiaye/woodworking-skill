#!/usr/bin/env bash
# Package skill/ into dist/woodworking.skill, sync docs/woodworking.skill,
# regenerate docs/demo.html from examples/bookcase.json, and run all unit tests.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "1/4  Running unit tests..."
python3 -m unittest discover -s tests -v

echo "2/4  Regenerating docs/demo.html from examples/bookcase.json..."
TMP_OUT="$(mktemp -d)"
trap 'rm -rf "$TMP_OUT"' EXIT
python3 skill/scripts/woodwork_engine.py build examples/bookcase.json --out "$TMP_OUT" --strict > /dev/null
cp "$TMP_OUT/model-3d.html" docs/demo.html

echo "3/4  Packaging dist/woodworking.skill..."
mkdir -p dist docs
python3 - <<'PY'
import os
import zipfile
from pathlib import Path

root = Path(".")
skill_dir = root / "skill"
out_zip = root / "dist" / "woodworking.skill"

files = sorted(
    p for p in skill_dir.rglob("*")
    if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
)

with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for f in files:
        arcname = Path("woodworking") / f.relative_to(skill_dir)
        info = zipfile.ZipInfo(str(arcname))
        info.date_time = (2026, 1, 1, 0, 0, 0)  # deterministic timestamp
        info.compress_type = zipfile.ZIP_DEFLATED
        if os.access(f, os.X_OK):
            info.external_attr = 0o755 << 16
        else:
            info.external_attr = 0o644 << 16
        zf.writestr(info, f.read_bytes())

print(f"Wrote {out_zip} ({out_zip.stat().st_size} bytes, {len(files)} files):")
for f in files:
    print(f"  - woodworking/{f.relative_to(skill_dir)}")
PY

echo "4/4  Syncing docs/woodworking.skill..."
cp dist/woodworking.skill docs/woodworking.skill
echo "Done."
