#!/usr/bin/env bash
# VaneSight setup: puts the `vanesight` command on your PATH.
#
# Installs ONLY project-level dependencies with pip (VaneSight itself has zero
# third-party dependencies - this is just the console-script install).
# Never uses sudo, never installs system packages, never starts anything, and is
# safe to re-run. Run it as:  bash install.sh
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "error: $PYTHON not found. VaneSight needs Python 3.9+ (see INSTALL.md)." >&2
  exit 1
fi

echo "Using $("$PYTHON" -c 'import sys; print(sys.executable)')"

# Tooling refresh is best effort: it needs network, and the tool must install
# without it using the setuptools/pip already on the machine.
"$PYTHON" -m pip install --upgrade --quiet pip setuptools wheel \
  || echo "warning: could not refresh pip/setuptools/wheel; continuing with the installed versions"

# Editable, no build isolation: works offline against the installed setuptools.
if ! "$PYTHON" -m pip install --quiet --no-build-isolation -e . ; then
  echo "error: could not install the 'vanesight' command." >&2
  echo "       The tool still runs directly: python3 vanesight.py --help" >&2
  exit 1
fi

# Cheap self-check: fails loudly here rather than silently at first use.
"$PYTHON" -c 'import vanesight; print("vanesight", vanesight.__version__, "imports cleanly")'

cat <<'DONE'

Setup complete. Nothing is running in the background.
  vanesight --help
  vanesight log --species "American Robin" --location "Backyard"
  vanesight list
  vanesight lifelist
  bash demo.sh      # one-command demo against a throwaway store
  python3 -m unittest discover -s tests -v

If `vanesight` is not on your PATH, run `python3 vanesight.py ...` instead
(it is the same program).
DONE
