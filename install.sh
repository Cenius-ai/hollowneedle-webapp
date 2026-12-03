#!/usr/bin/env bash
# HollowNeedle setup: install the tool, check it imports, seed demo swatches.
# Idempotent. Installs project-level dependencies only, needs no privileges,
# and EXITS -- it never starts anything long-running.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

echo "== HollowNeedle setup =="
"$PYTHON" -c 'import sys; assert sys.version_info >= (3, 9), "HollowNeedle needs Python 3.9+"; print("python:", sys.version.split()[0])'

# 1. Tooling. Best effort: an offline machine with current pip still installs fine.
if ! "$PYTHON" -m pip install --upgrade pip setuptools wheel >/dev/null 2>&1; then
  echo "note: could not refresh pip/setuptools/wheel (offline?); using what is installed"
fi

# 2. Project dependencies (there are none -- standard library only) and the
#    console script. --no-build-isolation keeps the install offline-friendly.
"$PYTHON" -m pip install -r requirements.txt --no-build-isolation >/dev/null
if ! "$PYTHON" -m pip install --no-build-isolation . >/dev/null 2>&1; then
  echo "note: system install failed; retrying with --user"
  if ! "$PYTHON" -m pip install --no-build-isolation --user . >/dev/null 2>&1; then
    echo "warning: could not put the hollowneedle console script on PATH."
    echo "         The tool still runs as: $PYTHON hollowneedle.py --help"
  fi
fi

# 3. Self-check: an import error here must fail the install, not the first run.
"$PYTHON" -c "import hollowneedle; print('hollowneedle %s importable' % hollowneedle.VERSION)"

# 4. Demo swatches, once, through the tool's own public command. Skipped when a
#    log already exists, so re-running setup never duplicates anything.
LOG_FILE="${HOME}/.hollowneedle/swatches.json"
if [ -f "$LOG_FILE" ]; then
  echo "swatch log already present: $LOG_FILE (left untouched)"
else
  "$PYTHON" hollowneedle.py swatch add --weight dk --needle 4.0 --sts 22 --rows 30 --over 4 \
    --label "sea green merino, swatch 1" >/dev/null
  "$PYTHON" hollowneedle.py swatch add --weight worsted --needle 5.0 --sts 28 --over 4 \
    --label "rust alpaca, held double" >/dev/null
  "$PYTHON" hollowneedle.py swatch add --weight fingering --needle 3.25 --sts 30 --rows 42 \
    --over 4 --label "navy sock yarn" >/dev/null
  echo "seeded 3 demo swatches: $LOG_FILE"
fi

cat <<'DONE'

Setup complete.
  run:  hollowneedle --help
        python3 hollowneedle.py --help    (if the console script is not on PATH)
  demo: bash demo.sh
  test: python3 -m pytest
DONE
