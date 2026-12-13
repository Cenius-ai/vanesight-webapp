#!/usr/bin/env bash
# VaneSight demo - one command, no arguments, no network, nothing to configure.
#
# Seeds a THROWAWAY store (${TMPDIR:-/tmp}/vanesight-demo.json), logs six
# sightings with --data, then prints the newest-first log and the life list.
# Your real log at ~/.vanesight/sightings.json is never read or written.
#
# Usage: bash demo.sh
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
STORE="${TMPDIR:-/tmp}/vanesight-demo.json"

if [ ! -f vanesight.py ]; then
  echo "error: run this script from the VaneSight checkout (vanesight.py not found)" >&2
  exit 1
fi

rm -f "$STORE"

vs() {
  "$PYTHON" vanesight.py "$@" --data "$STORE"
}

days_ago() {
  "$PYTHON" -c 'import datetime, sys; print((datetime.date.today() - datetime.timedelta(days=int(sys.argv[1]))).isoformat())' "$1"
}

section() {
  echo
  echo "== $1 =============================================="
}

echo "VaneSight demo"
echo "Throwaway store: $STORE"
echo "Default store (~/.vanesight/sightings.json) is left untouched."

section "Logging six sightings"

vs log --species "American Robin" --location "Backyard" --date "$(days_ago 3)" \
  --plumage "bright orange breast, grey-brown back" \
  --behavior "foraging on the lawn after rain"
vs log --species "American Robin" --location "Mill Pond" --date "$(days_ago 12)" \
  --behavior "singing from a utility wire at first light"
vs log --species "Northern Cardinal" --location "Riverside Park, north meadow" --date "$(days_ago 5)" \
  --plumage "fresh red plumage, crest raised" \
  --behavior "singing from a hawthorn"
vs log --species "Great Blue Heron" --location "Mill Pond" --date "$(days_ago 12)" \
  --plumage "breeding plumes" \
  --behavior "standing motionless at the shallows"
vs log --species "Red-tailed Hawk" --location "Ridge Trail" --date "$(days_ago 20)" \
  --plumage "pale underparts, dark belly band" \
  --behavior "circling a thermal above the ridge"
vs log --species "Black-capped Chickadee" --location "Kitchen window feeder" --date "$(days_ago 1)" \
  --plumage "clean black cap and bib" \
  --behavior "taking sunflower seeds one at a time"

section "The log, newest first"
vs list

section "The life list"
vs lifelist

section "Done"
echo "Nothing above touched your default store."
echo "Your own first sighting:"
echo "  python3 vanesight.py log --species \"American Robin\" --location \"Backyard\""
echo "Then: python3 vanesight.py list  and  python3 vanesight.py lifelist"
