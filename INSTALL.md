# Installing VaneSight

VaneSight is a single Python file with **zero third-party dependencies**. There is
no database, no server, no daemon and no network access, so installation is only
about putting the `vanesight` command on your `PATH`.

## 1. Prerequisite (the only one)

- **Python 3.9 or newer.** Check with `python3 --version`. On Debian/Ubuntu,
  `sudo apt-get install python3`; on macOS, `brew install python`; on Windows,
  python.org. (VaneSight never installs system packages itself.)

Package manager used by this project: **pip** (`pyproject.toml` is the manifest,
there is no requirements file because there are no dependencies).

## 2. Install the command

From the project root:

```bash
bash install.sh
```

It upgrades pip/setuptools/wheel (best effort - it needs network, and the install
works without it), runs `pip install --no-build-isolation -e .`, verifies the
module imports, prints the next steps, and **exits**. It never starts anything in
the background and is safe to re-run.

Prefer not to install anything at all? Skip this step: the tool runs straight
from the checkout as `python3 vanesight.py ...`. Every command in the docs works
either way.

## 3. Seed demo data (optional)

VaneSight keeps your real log in `~/.vanesight/sightings.json`. To see the tool
full of sightings without touching that file, run the demo, which writes only to
a throwaway store:

```bash
bash demo.sh
```

It logs six sightings into `${TMPDIR:-/tmp}/vanesight-demo.json`, prints the
newest-first log, then the life list. Re-running it starts from an empty
throwaway store again. Nothing is left running.

## 4. Run it

```bash
vanesight --help
vanesight log --species "American Robin" --location "Backyard" --plumage "bright orange breast"
vanesight list
vanesight lifelist
```

Without the PATH install, use `python3 vanesight.py` in place of `vanesight`.
There is no dev server, no port and no `.env` file - VaneSight is a plain CLI.

## 5. Test it

```bash
python3 -m unittest discover -s tests -v
```

Offline, self-contained, and safe: the suite points `HOME` at a temporary folder,
so it never reads or writes your real log. `python3 -m pytest tests -q` runs the
same tests if pytest is installed.

## Where the data lives

| Path | Meaning |
| --- | --- |
| `~/.vanesight/sightings.json` | your log (created by the first sighting) |
| `--data PATH` | any other store, honoured by `log`, `list` and `lifelist` |

To back up, copy that one file. To start over, delete it or pass `--data` with a
new path.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `vanesight: command not found` | The PATH install did not run (or the scripts directory is not on `PATH`). Run `python3 vanesight.py ...`, or `bash install.sh` again and follow its output. |
| `not valid JSON` | The store was hand-edited into invalid JSON. The message names the file and the line/column; fix it there. VaneSight never overwrites a file it cannot read. |
| `--date must be a real calendar date written as YYYY-MM-DD` | Use a real date, e.g. `--date 2024-05-04`, or leave `--date` off to use today. |
| `--species is required and cannot be blank` | Pass a non-blank value: `--species "American Robin"`. Nothing was saved. |
