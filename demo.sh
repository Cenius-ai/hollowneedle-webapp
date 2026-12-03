#!/usr/bin/env bash
# HollowNeedle demo: every command, end to end, non-interactive.
# Runs against a throwaway data directory so it is repeatable and never touches
# ~/.hollowneedle. Exits 0; failing commands are deliberate error-path demos.
set -u
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
SCRIPT="hollowneedle.py"

WORKDIR="$(mktemp -d)"
export HOLLOWNEEDLE_HOME="$WORKDIR/.hollowneedle"
trap 'rm -rf "$WORKDIR"' EXIT

run() {
  printf '\n$ hollowneedle %s\n' "$*"
  "$PYTHON" "$SCRIPT" "$@"
  printf '[exit %d]\n' "$?"
}

printf 'HollowNeedle demo -- data directory: %s\n' "$HOLLOWNEEDLE_HOME"

run --version
run matrix --needle 4.0
run matrix --needle 6
run matrix --weight worsted
run estimate --weight worsted --gauge 20 --cast-on 120 --length 24
run swatch list
run swatch add --weight dk --needle 4.0 --sts 22 --rows 30 --over 4 --label "sea green merino"
run swatch add --weight worsted --needle 5.0 --sts 28 --over 4 --label "rust alpaca, held double"
run swatch add --weight lace --needle 3.25 --sts 46 --rows 60 --over 4 --label "cobweb silk"
run swatch list
run matrix

printf '\n-- error paths (each exits 1, no traceback) --\n'
run matrix --needle 99
run matrix --weight chunky-xxl
run estimate --weight worsted --gauge 20 --cast-on 120
run swatch add --weight dk --needle 4.0 --sts -22
run bogus

printf '\ndemo complete.\n'
exit 0
