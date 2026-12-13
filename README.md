# VaneSight — complete Full-stack app command-line tool example app

A Full-stack app command-line tool, open-source and ready to self-host: that's **VaneSight**. VaneSight is a single-file, standard-library-only Python command-line tool that lets a birder log a sighting with the species, location and date, attach optional plumage and behavior notes, review the logged sightings…. VaneSight ships complete — source, design assets, seed data — under the Apache-2.0 license; no cloud account needed. [Remix VaneSight on cenius.ai](https://cenius.ai/marketplace/p/vanesight?ref=gh&utm_campaign=vanesight-webapp) for a custom build.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/vanesight?ref=gh&utm_campaign=vanesight-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/vanesight?ref=gh&utm_campaign=vanesight-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![VaneSight demo — command-line tool built with Full-stack app](.github/media/hero.gif)

📽 **[Watch the walkthrough](https://cenius.ai/marketplace/p/vanesight?ref=gh&utm_campaign=vanesight-webapp)** — plays on cenius.ai · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="VaneSight command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="VaneSight command-line tool screenshot 2"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Architecture

Open the repo and you'll find a complete Full-stack app application (21 files). Top-level layout: `tests/`. The setup script (`install.sh`) installs runtime dependencies and loads a starter dataset so the app is immediately usable. Step-by-step setup guide: [`INSTALL.md`](INSTALL.md).

## Features

- Log a sighting with location
- Plumage and behavior notes
- Species life list counter

## Usage guide

Everything below works identically as `vanesight <command>` (after `bash install.sh`)
or `python3 vanesight.py <command>` from the checkout.

### Log a sighting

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

### Read the log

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

### Count the life list

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### How do I run VaneSight on my own server?

Everything you need ships in this repo: clone it, run `./install.sh` to install dependencies and seed demo data, then follow [`INSTALL.md`](INSTALL.md) to start it. No external services required.

### Is it possible to white-label VaneSight for a client?

Rebranding is straightforward under the MIT license — change what you want in the source. Or [open it on cenius.ai](https://cenius.ai/marketplace/p/vanesight?ref=gh&utm_campaign=vanesight-webapp): the platform handles the changes and grants full rebrand rights on the result.

### What powers VaneSight under the hood?

The app is built with Full-stack app. What you see in this repo is the full production source, demo data included. Highlights include species life list counter.

### Can non-developers customise VaneSight?

Open it on [cenius.ai](https://cenius.ai/marketplace/p/vanesight?ref=gh&utm_campaign=vanesight-webapp) and describe the changes you want in plain English — the platform modifies the app and gives you a new, downloadable build.

### Is VaneSight free for commercial use?

Yes. The code is Apache-2.0-licensed — use it, modify it, and ship it commercially. See [LICENSE](LICENSE).

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/vanesight?ref=gh&utm_campaign=vanesight-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix VaneSight on the marketplace](https://cenius.ai/marketplace/p/vanesight?ref=gh&utm_campaign=vanesight-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
