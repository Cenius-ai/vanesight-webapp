# Using VaneSight

Everything below works identically as `vanesight <command>` (after `bash install.sh`)
or `python3 vanesight.py <command>` from the checkout.

## Log a sighting

```bash
vanesight log --species "American Robin" --location "Backyard"
```
```
Logged   American Robin · Backyard · 2026-12-13
Store    /home/you/.vanesight/sightings.json
Totals   1 sighting across 1 species
Next     run `vanesight list` to review your log.
```

- `--species` and `--location` are required and must not be blank.
- `--date YYYY-MM-DD` defaults to today; `--plumage` and `--behavior` are optional
  free text stored verbatim.
- The store file and its folder are created by the first successful sighting. A
  rejected command never touches the file.

With notes and an explicit date:

```bash
vanesight log --species "Cedar Waxwing" --location "Crabapple Row" \
  --date 2026-11-28 --plumage "sleek brown crest, yellow tail tip" \
  --behavior "flocking over fallen fruit"
```

## Read the log

```bash
vanesight list
```

Sightings print newest-first; each block shows the date, species, location, and
the plumage/behavior notes where you gave them. Nothing logged yet?

```
No sightings yet — log your first with:
  vanesight.py log --species "American Robin" --location "Backyard"
Store    /home/you/.vanesight/sightings.json is ready and empty.
```

A store that does not exist yet is created with an empty `sightings` list on the
first read, so `list` always leaves a valid file behind.

## Count the life list

```bash
vanesight lifelist
```
```
Life list · 2 species · 3 sightings
──────────────────────────────────────────────────────────────────────────────
Species           Seen  First seen  Last seen
──────────────────────────────────────────────────────────────────────────────
American Robin       2  2026-12-01  2026-12-13
Cedar Waxwing        1  2026-11-28  2026-11-28
──────────────────────────────────────────────────────────────────────────────
Most seen: American Robin (2 sightings).
```

Species are grouped case-insensitively (`american robin` == `American Robin`) and
the most recent spelling is shown. The list is alphabetical; the count is derived
from the log on every read, so it can never drift.

## Keep several logs

`--data PATH` works on every command; the default store is not read or written:

```bash
vanesight log --species "Osprey" --location "Reservoir" --data /tmp/field-trip.json
vanesight list --data /tmp/field-trip.json
vanesight lifelist --data /tmp/field-trip.json
```

## Help

```bash
vanesight --help
vanesight log --help
vanesight list --help
vanesight lifelist --help
vanesight --version
```

## When something goes wrong

Errors go to **stderr** with a recovery hint; results go to **stdout**. No
traceback is ever printed.

| Situation | What you see | Exit code |
| --- | --- | --- |
| Blank `--species` / `--location` | `vanesight: error: --species is required and cannot be blank.` + a copy-pasteable example | 1 |
| Unparseable `--date` | `vanesight: error: --date must be a real calendar date written as YYYY-MM-DD (got '2024-13-45').` | 1 |
| Store is not valid JSON | `vanesight: error: The sighting log at ... is not valid JSON (line 1, column 2: ...).` + `hint: fix its JSON by hand` | 3 |
| Store is unreadable / not UTF-8 / a directory | a plain message naming the path and what is wrong | 3 |
| Bare `vanesight`, unknown command, bad flag | usage summary + `no command given` | 2 |
| Anything successful | the log, the confirmation or the life list | 0 |

Nothing is written unless validation passes, so a rejected command leaves the
store byte-for-byte unchanged.
