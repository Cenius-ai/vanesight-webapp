#!/usr/bin/env python3
"""VaneSight - log bird sightings, read the log back, and count a life list.

A single-file, standard-library-only command line tool. Every sighting is one
record in a plain, human-readable JSON file:

    ~/.vanesight/sightings.json           (default store, override with --data)

Quick start:

    python3 vanesight.py log --species "American Robin" --location "Backyard"
    python3 vanesight.py list
    python3 vanesight.py lifelist

No network access, no third-party packages, no configuration files.

Design tokens (committed direction: calm-precise, monospace, terminal dark).
The single brand accent is oklch(0.58 0.12 40) == #b55f40; it is recorded here
as the reserved accent of the product. Output is deliberately monochrome, as
coloured output is out of scope: the layout carries the hierarchy instead -
aligned label columns, box-drawing rules, and text labels next to every number
so no meaning is ever colour-only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import textwrap
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

__version__ = "1.0.0"

SCHEMA_VERSION = 1
DATE_FORMAT = "%Y-%m-%d"
DEFAULT_DATA_PATH = Path.home() / ".vanesight" / "sightings.json"

PROG = "vanesight"

#: Exit codes, one class per failure kind (documented in README.md).
EXIT_OK = 0
EXIT_INPUT = 1
EXIT_USAGE = 2
EXIT_STORE = 3

EXAMPLE_LOG = (
    'vanesight log --species "American Robin" --location "Backyard" '
    '--plumage "bright orange breast" --behavior "foraging on the lawn"'
)
EXAMPLE_LOG_SHORT = 'vanesight.py log --species "American Robin" --location "Backyard"'

#: Committed design tokens. Used by the renderer; nothing else hard-codes them.
THEME = {
    "accent_oklch": "oklch(0.58 0.12 40)",
    "accent_hex": "#b55f40",
    "label_column": 9,
    "max_width": 88,
    "min_width": 40,
    "default_width": 78,
}

_STORE_HINT = (
    "Check that {path} is readable, or fix its JSON by hand "
    "(VaneSight never overwrites a log it cannot read)."
)


class VaneSightError(Exception):
    """A failure with a plain-English message for the user - never a traceback."""

    def __init__(
        self,
        message: str,
        hint: Optional[str] = None,
        exit_code: int = EXIT_INPUT,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint
        self.exit_code = exit_code


# --------------------------------------------------------------------------
# Data model
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Sighting:
    """One logged bird sighting."""

    species: str
    location: str
    date: str
    plumage: str = ""
    behavior: str = ""
    logged_at: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {
            "date": self.date,
            "species": self.species,
            "location": self.location,
            "plumage": self.plumage,
            "behavior": self.behavior,
            "logged_at": self.logged_at,
        }


@dataclass(frozen=True)
class SpeciesSummary:
    """One row of the derived life list."""

    species: str
    sighting_count: int
    first_seen: str
    last_seen: str


# --------------------------------------------------------------------------
# Small shared helpers
# --------------------------------------------------------------------------


def _plural(count: int, noun: str, plural: Optional[str] = None) -> str:
    word = noun if count == 1 else (plural or noun + "s")
    return "{0} {1}".format(count, word)


def _normalise_species(name: str) -> str:
    """Grouping key: case-insensitive, whitespace-collapsed."""
    return " ".join(name.split()).casefold()


def _encodable(text: str) -> bool:
    encoding = getattr(sys.stdout, "encoding", None) or "ascii"
    try:
        text.encode(encoding)
    except (LookupError, UnicodeEncodeError):
        return False
    return True


def _glyphs() -> Dict[str, str]:
    """Box-drawing rules, the separator dot and the em dash.

    Each one falls back to plain ASCII on consoles whose encoding cannot carry
    it, so no command can die with a UnicodeEncodeError.
    """
    box = _encodable("\u2500\u00b7")
    return {
        "rule": "\u2500" if box else "-",
        "dot": "\u00b7" if box else "-",
        "dash": "\u2014" if _encodable("\u2014") else "-",
    }


def _terminal_width() -> int:
    try:
        columns = shutil.get_terminal_size((THEME["default_width"], 24)).columns
    except OSError:
        columns = THEME["default_width"]
    return max(THEME["min_width"], min(columns, THEME["max_width"]))


def _emit(lines: Sequence[str]) -> None:
    sys.stdout.write("\n".join(lines) + "\n")


def _fit(text: str, width: int) -> str:
    if len(text) <= width:
        return text
    return text[: max(1, width - 3)] + "..."


def resolve_data_path(raw: Optional[str]) -> Path:
    """Turn the --data value (or its absence) into the store path to use."""
    if raw is None or not str(raw).strip():
        return DEFAULT_DATA_PATH
    return Path(str(raw).strip()).expanduser()


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------


def required_text(value: Optional[str], field: str) -> str:
    """Trimmed, non-blank text or an input error naming the offending field."""
    text = (value or "").strip()
    if not text:
        raise VaneSightError(
            "--{0} is required and cannot be blank.".format(field),
            hint="Try: {0}".format(EXAMPLE_LOG_SHORT),
        )
    return text


def parse_date(raw: Optional[str]) -> str:
    """Validate --date (YYYY-MM-DD) or default to today."""
    text = (raw or "").strip()
    if not text:
        return date.today().isoformat()
    try:
        parsed = datetime.strptime(text, DATE_FORMAT).date()
    except ValueError:
        raise VaneSightError(
            "--date must be a real calendar date written as YYYY-MM-DD "
            "(got {0!r}).".format(text),
            hint="Try: --date 2024-05-04 (or leave --date off to use today)",
        ) from None
    return parsed.isoformat()


# --------------------------------------------------------------------------
# Store: read and write the JSON file
# --------------------------------------------------------------------------


def _store_error(message: str, path: Path) -> VaneSightError:
    return VaneSightError(
        message, hint=_STORE_HINT.format(path=path), exit_code=EXIT_STORE
    )


def _sighting_from_dict(entry: Any, position: int, path: Path) -> Sighting:
    if not isinstance(entry, dict):
        raise _store_error(
            "The sighting log at {0} is corrupt: sighting {1} is not a JSON "
            "object.".format(path, position),
            path,
        )
    values: Dict[str, str] = {}
    for field in ("species", "location", "date"):
        raw = entry.get(field)
        if not isinstance(raw, str) or not raw.strip():
            raise _store_error(
                "The sighting log at {0} is corrupt: sighting {1} has no usable "
                "'{2}' value.".format(path, position, field),
                path,
            )
        values[field] = raw.strip()
    for field in ("plumage", "behavior", "logged_at"):
        raw = entry.get(field, "")
        values[field] = raw.strip() if isinstance(raw, str) else ""
    return Sighting(
        species=values["species"],
        location=values["location"],
        date=values["date"],
        plumage=values["plumage"],
        behavior=values["behavior"],
        logged_at=values["logged_at"],
    )


def load_sightings(path: Path) -> List[Sighting]:
    """Read the store. A missing file is an empty log; a broken file is an error."""
    if path.exists() and path.is_dir():
        raise _store_error(
            "The path {0} is a directory, not a JSON sighting log.".format(path), path
        )
    if not path.exists():
        # Documented behaviour: the store is auto-created, empty, on first use.
        save_sightings(path, [])
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except UnicodeDecodeError:
        raise _store_error(
            "The sighting log at {0} is not valid UTF-8 text.".format(path), path
        ) from None
    except OSError as exc:
        raise _store_error(
            "Could not read the sighting log at {0}: {1}.".format(
                path, exc.strerror or exc
            ),
            path,
        ) from None

    if not text.strip():
        raise _store_error(
            "The sighting log at {0} is empty, so it cannot be read as "
            "JSON.".format(path),
            path,
        )

    try:
        document = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _store_error(
            "The sighting log at {0} is not valid JSON (line {1}, column {2}: "
            "{3}).".format(path, exc.lineno, exc.colno, exc.msg),
            path,
        ) from None

    if not isinstance(document, dict):
        raise _store_error(
            "The sighting log at {0} is corrupt: the top level must be a JSON "
            "object with a 'sightings' list.".format(path),
            path,
        )

    raw_sightings = document.get("sightings", [])
    if not isinstance(raw_sightings, list):
        raise _store_error(
            "The sighting log at {0} is corrupt: 'sightings' must be a "
            "list.".format(path),
            path,
        )

    return [
        _sighting_from_dict(entry, position, path)
        for position, entry in enumerate(raw_sightings, start=1)
    ]


def save_sightings(path: Path, sightings: Sequence[Sighting]) -> None:
    """Write the store atomically, creating its directory on first use."""
    document = {
        "version": SCHEMA_VERSION,
        "sightings": [sighting.to_dict() for sighting in sightings],
    }
    payload = json.dumps(document, indent=2, ensure_ascii=False) + "\n"

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise _store_error(
            "Could not create the folder {0}: {1}.".format(
                path.parent, exc.strerror or exc
            ),
            path,
        ) from None

    pending_path: Optional[str] = None
    try:
        descriptor, pending_path = tempfile.mkstemp(
            dir=str(path.parent), prefix=".vanesight-", suffix=".tmp"
        )
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
        if path.exists():
            # Keep the permissions the user already gave their log file.
            try:
                os.chmod(pending_path, path.stat().st_mode & 0o777)
            except OSError:
                pass
        os.replace(pending_path, str(path))
        pending_path = None
    except OSError as exc:
        raise _store_error(
            "Could not write the sighting log at {0}: {1}.".format(
                path, exc.strerror or exc
            ),
            path,
        ) from None
    finally:
        if pending_path is not None:
            try:
                os.unlink(pending_path)
            except OSError:
                pass


# --------------------------------------------------------------------------
# Derived data
# --------------------------------------------------------------------------


def new_sighting(
    species: str, location: str, when: str, plumage: str, behavior: str
) -> Sighting:
    """Build a sighting stamped with the moment it was written."""
    return Sighting(
        species=species,
        location=location,
        date=when,
        plumage=plumage,
        behavior=behavior,
        logged_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    )


def summarise_species(sightings: Sequence[Sighting]) -> List[SpeciesSummary]:
    """Derive the life list at read time - never a stored counter that can drift.

    Species are grouped case-insensitively; the spelling shown is the one from
    the most recent sighting of that species, so a later correction wins.
    """
    groups: Dict[str, List[Sighting]] = defaultdict(list)
    for sighting in sightings:
        groups[_normalise_species(sighting.species)].append(sighting)

    summaries: List[SpeciesSummary] = []
    for group in groups.values():
        ordered = sorted(group, key=lambda item: (item.date, item.logged_at))
        summaries.append(
            SpeciesSummary(
                species=ordered[-1].species,
                sighting_count=len(ordered),
                first_seen=ordered[0].date,
                last_seen=ordered[-1].date,
            )
        )
    return sorted(summaries, key=lambda summary: summary.species.casefold())


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------


def _detail(indent: str, label: str, value: str, width: int) -> List[str]:
    prefix = "{0}{1}".format(indent, label.ljust(THEME["label_column"]))
    available = max(20, width - len(prefix))
    chunks = textwrap.wrap(value, width=available) or [""]
    continuation = " " * len(prefix)
    return [prefix + chunks[0]] + [continuation + chunk for chunk in chunks[1:]]


def render_confirmation(
    sighting: Sighting, path: Path, total: int, species_count: int
) -> List[str]:
    glyphs = _glyphs()
    dot = glyphs["dot"]
    label = THEME["label_column"]
    return [
        "{0}{1} {2} {3} {2} {4}".format(
            "Logged".ljust(label),
            sighting.species,
            dot,
            sighting.location,
            sighting.date,
        ),
        "{0}{1}".format("Store".ljust(label), path),
        "{0}{1} across {2}".format(
            "Totals".ljust(label),
            _plural(total, "sighting"),
            _plural(species_count, "species", "species"),
        ),
        "{0}run `vanesight list` to review your log.".format("Next".ljust(label)),
    ]


def render_list(sightings: Sequence[Sighting], path: Path) -> List[str]:
    glyphs = _glyphs()
    if not sightings:
        return [
            "No sightings yet {0} log your first with:".format(glyphs["dash"]),
            "  {0}".format(EXAMPLE_LOG_SHORT),
            "{0}{1} is ready and empty.".format(
                "Store".ljust(THEME["label_column"]), path
            ),
        ]

    width = _terminal_width()
    rule = glyphs["rule"] * width
    ordered = sorted(
        sightings, key=lambda item: (item.date, item.logged_at), reverse=True
    )
    lines = [
        "VaneSight {0} {1} {0} newest first".format(
            glyphs["dot"], _plural(len(ordered), "sighting")
        ),
        rule,
    ]
    indent = " " * 12
    for position, sighting in enumerate(ordered):
        if position:
            lines.append(rule)
        lines.append("{0}  {1}".format(sighting.date, sighting.species))
        lines.extend(_detail(indent, "Location", sighting.location, width))
        if sighting.plumage:
            lines.extend(_detail(indent, "Plumage", sighting.plumage, width))
        if sighting.behavior:
            lines.extend(_detail(indent, "Behavior", sighting.behavior, width))
    lines.append(rule)
    return lines


def render_lifelist(
    summaries: Sequence[SpeciesSummary], sightings: Sequence[Sighting]
) -> List[str]:
    glyphs = _glyphs()
    if not summaries:
        return [
            "Life list is empty {0} no species logged yet.".format(glyphs["dash"]),
            "Log your first sighting with:",
            "  {0}".format(EXAMPLE_LOG_SHORT),
        ]

    rule = glyphs["rule"] * _terminal_width()
    name_width = min(
        34, max([len("Species")] + [len(item.species) for item in summaries])
    )
    lines = [
        "Life list {0} {1} {0} {2}".format(
            glyphs["dot"],
            _plural(len(summaries), "species", "species"),
            _plural(len(sightings), "sighting"),
        ),
        rule,
        "{0}  {1}  {2}  {3}".format(
            "Species".ljust(name_width), "Seen".rjust(4), "First seen", "Last seen"
        ),
        rule,
    ]
    for summary in summaries:
        lines.append(
            "{0}  {1}  {2}  {3}".format(
                _fit(summary.species, name_width).ljust(name_width),
                str(summary.sighting_count).rjust(4),
                summary.first_seen,
                summary.last_seen,
            )
        )
    lines.append(rule)
    most_seen = sorted(
        summaries, key=lambda item: (-item.sighting_count, item.species.casefold())
    )[0]
    lines.append(
        "Most seen: {0} ({1}).".format(
            most_seen.species, _plural(most_seen.sighting_count, "sighting")
        )
    )
    return lines


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------


def command_log(args: argparse.Namespace) -> int:
    species = required_text(args.species, "species")
    location = required_text(args.location, "location")
    when = parse_date(args.date)
    plumage = (args.plumage or "").strip()
    behavior = (args.behavior or "").strip()

    path = resolve_data_path(args.data)
    existing = load_sightings(path)

    sighting = new_sighting(species, location, when, plumage, behavior)
    updated = existing + [sighting]
    save_sightings(path, updated)

    _emit(
        render_confirmation(
            sighting, path, len(updated), len(summarise_species(updated))
        )
    )
    return EXIT_OK


def command_list(args: argparse.Namespace) -> int:
    path = resolve_data_path(args.data)
    _emit(render_list(load_sightings(path), path))
    return EXIT_OK


def command_lifelist(args: argparse.Namespace) -> int:
    sightings = load_sightings(resolve_data_path(args.data))
    _emit(render_lifelist(summarise_species(sightings), sightings))
    return EXIT_OK


# --------------------------------------------------------------------------
# Argument parsing
# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    data_help = "JSON store to read or write (default: {0})".format(DEFAULT_DATA_PATH)
    parser = argparse.ArgumentParser(
        prog=PROG,
        description=(
            "VaneSight - log bird sightings and keep a species life list. "
            "Sightings are stored in a plain JSON file you can read and edit."
        ),
        epilog=(
            "examples:\n"
            '  {0} log --species "American Robin" --location "Backyard"\n'
            '  {0} log --species "Great Blue Heron" --location "Mill Pond" '
            '--date 2024-05-04 --plumage "breeding plumes" '
            '--behavior "standing still at the shallows"\n'
            "  {0} list\n"
            "  {0} lifelist\n"
            "  {0} list --data /tmp/field-trip.json\n"
            "\ndefault store: {1}"
        ).format(PROG, DEFAULT_DATA_PATH),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version", action="version", version="{0} {1}".format(PROG, __version__)
    )
    parser.add_argument("--data", metavar="PATH", default=None, help=data_help)

    subparsers = parser.add_subparsers(
        dest="command", title="commands", metavar="<command>"
    )

    log_parser = subparsers.add_parser(
        "log",
        help="record one sighting",
        description=(
            "Record one bird sighting: species, location, an optional date "
            "(defaults to today) and optional plumage/behavior notes."
        ),
        epilog=(
            "example:\n  {0}\n\nA rejected command never touches the store; the "
            "file and its folder are created by the first successful "
            "sighting.".format(EXAMPLE_LOG)
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    log_parser.add_argument(
        "--species", required=True, metavar="NAME",
        help='species seen, e.g. "American Robin"',
    )
    log_parser.add_argument(
        "--location", required=True, metavar="PLACE",
        help='where you saw it, e.g. "Backyard"',
    )
    log_parser.add_argument(
        "--date", metavar="YYYY-MM-DD", help="date of the sighting (default: today)"
    )
    log_parser.add_argument(
        "--plumage", metavar="NOTES", help="plumage notes, stored verbatim"
    )
    log_parser.add_argument(
        "--behavior", metavar="NOTES", help="behavior notes, stored verbatim"
    )
    log_parser.add_argument(
        "--data", metavar="PATH", default=argparse.SUPPRESS,
        help="JSON store to write (default: {0})".format(DEFAULT_DATA_PATH),
    )
    log_parser.set_defaults(handler=command_log)

    list_parser = subparsers.add_parser(
        "list",
        help="show the log, newest first",
        description="Show every logged sighting, newest first, with its notes.",
        epilog=(
            "example:\n  {0} list\n  {0} list --data /tmp/field-trip.json".format(PROG)
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    list_parser.add_argument(
        "--data", metavar="PATH", default=argparse.SUPPRESS,
        help="JSON store to read (default: {0})".format(DEFAULT_DATA_PATH),
    )
    list_parser.set_defaults(handler=command_list)

    lifelist_parser = subparsers.add_parser(
        "lifelist",
        help="count distinct species and their first-seen dates",
        description=(
            "Count the distinct species ever logged, with each species' "
            "sighting count and first/last seen dates."
        ),
        epilog=(
            "example:\n  {0} lifelist\n  {0} lifelist --data /tmp/field-trip.json".format(
                PROG
            )
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    lifelist_parser.add_argument(
        "--data", metavar="PATH", default=argparse.SUPPRESS,
        help="JSON store to read (default: {0})".format(DEFAULT_DATA_PATH),
    )
    lifelist_parser.set_defaults(handler=command_lifelist)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()

    if not arguments:
        parser.print_help()
        sys.stdout.flush()
        sys.stderr.write(
            "\n{0}: error: no command given. Run `{0} <command> --help` for one "
            "command's flags.\n".format(PROG)
        )
        return EXIT_USAGE

    try:
        args = parser.parse_args(arguments)
    except SystemExit as exc:  # argparse already printed usage; keep its code
        return int(exc.code or EXIT_OK)

    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        sys.stderr.write("\n{0}: error: no command given.\n".format(PROG))
        return EXIT_USAGE

    try:
        return handler(args)
    except VaneSightError as exc:
        sys.stdout.flush()
        sys.stderr.write("{0}: error: {1}\n".format(PROG, exc.message))
        if exc.hint:
            sys.stderr.write("{0}: hint: {1}\n".format(PROG, exc.hint))
        return exc.exit_code
    except KeyboardInterrupt:
        sys.stderr.write("{0}: interrupted, nothing was saved.\n".format(PROG))
        return 130
    except BrokenPipeError:
        return EXIT_OK
    except OSError as exc:
        sys.stderr.write(
            "{0}: error: {1}. Nothing was saved.\n".format(PROG, exc.strerror or exc)
        )
        return EXIT_STORE


if __name__ == "__main__":
    sys.exit(main())
