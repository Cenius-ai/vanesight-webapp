"""Offline standard-library tests for VaneSight.

Run with either of:

    python3 -m unittest discover -s tests -v
    python3 -m pytest tests -q

Every test drives the real command line as a subprocess, so exit codes, stdout
and stderr are exercised exactly as a user would see them. Nothing touches the
network, and the default store is redirected with HOME so a developer's own
~/.vanesight/sightings.json is never read or written.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "vanesight.py"


def run_cli(*args, home=None):
    """Run `python3 vanesight.py <args>` with a scrubbed environment."""
    env = dict(os.environ)
    env.pop("NO_COLOR", None)
    if home is not None:
        env["HOME"] = str(home)
        env["USERPROFILE"] = str(home)
    return subprocess.run(
        [sys.executable, str(SCRIPT)] + [str(arg) for arg in args],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def read_store(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class StoreTestCase(unittest.TestCase):
    """Shared fixture: a temporary directory standing in for the home folder."""

    def setUp(self):
        self._tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tempdir.cleanup)
        self.workdir = Path(self._tempdir.name)
        self.home = self.workdir / "home"
        self.home.mkdir()
        self.store = self.workdir / "sightings.json"
        self.default_store = self.home / ".vanesight" / "sightings.json"

    def log(self, *extra, home=None, expect=0):
        result = run_cli("log", "--data", self.store, *extra, home=home or self.home)
        self.assertEqual(result.returncode, expect, result.stderr or result.stdout)
        return result


class LogCommandTests(StoreTestCase):
    def test_log_writes_the_sighting_and_echoes_it(self):
        result = self.log(
            "--species", "American Robin",
            "--location", "Backyard",
            "--date", "2024-05-04",
            "--plumage", "bright orange breast",
            "--behavior", "foraging on the lawn",
        )
        self.assertIn("American Robin", result.stdout)
        self.assertIn("Backyard", result.stdout)
        self.assertIn("2024-05-04", result.stdout)

        document = read_store(self.store)
        self.assertEqual(document["version"], 1)
        self.assertEqual(len(document["sightings"]), 1)
        entry = document["sightings"][0]
        self.assertEqual(entry["species"], "American Robin")
        self.assertEqual(entry["location"], "Backyard")
        self.assertEqual(entry["date"], "2024-05-04")
        self.assertEqual(entry["plumage"], "bright orange breast")
        self.assertEqual(entry["behavior"], "foraging on the lawn")
        self.assertTrue(entry["logged_at"], "logged_at timestamp must be stamped")

    def test_store_is_indented_human_readable_json(self):
        self.log("--species", "American Robin", "--location", "Backyard")
        text = self.store.read_text(encoding="utf-8")
        self.assertIn("\n  \"sightings\": [\n", text)
        self.assertTrue(text.endswith("\n"))

    def test_date_defaults_to_today(self):
        today = time.strftime("%Y-%m-%d")
        result = self.log("--species", "House Sparrow", "--location", "Bus stop")
        self.assertIn(today, result.stdout)
        self.assertEqual(read_store(self.store)["sightings"][0]["date"], today)

    def test_date_flag_overrides_today(self):
        self.log("--species", "House Finch", "--location", "Feeder", "--date", "2019-11-02")
        self.assertEqual(read_store(self.store)["sightings"][0]["date"], "2019-11-02")

    def test_blank_species_is_rejected_and_nothing_is_saved(self):
        result = self.log("--species", "   ", "--location", "Backyard", expect=1)
        self.assertIn("--species", result.stderr)
        self.assertIn("required", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(self.store.exists(), "a rejected log must not create the store")

    def test_blank_location_is_rejected_and_existing_log_is_untouched(self):
        self.log("--species", "American Robin", "--location", "Backyard")
        before = self.store.read_bytes()
        result = self.log("--species", "American Robin", "--location", " \t ", expect=1)
        self.assertIn("--location", result.stderr)
        self.assertIn("required", result.stderr)
        self.assertEqual(self.store.read_bytes(), before)

    def test_unparseable_date_is_rejected_and_nothing_is_saved(self):
        result = self.log(
            "--species", "American Robin", "--location", "Backyard",
            "--date", "2024-13-45", expect=1,
        )
        self.assertIn("YYYY-MM-DD", result.stderr)
        self.assertFalse(self.store.exists())

    def test_parent_directories_are_created_on_first_use(self):
        nested = self.workdir / "nested" / "deeper" / "sightings.json"
        result = run_cli(
            "log", "--species", "Tree Swallow", "--location", "Marsh",
            "--data", nested, home=self.home,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(nested.exists())
        self.assertEqual(len(read_store(nested)["sightings"]), 1)

    def test_default_store_is_created_when_data_is_not_supplied(self):
        result = run_cli(
            "log", "--species", "Barn Swallow", "--location", "Hay barn",
            home=self.home,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.default_store.exists())
        self.assertEqual(
            read_store(self.default_store)["sightings"][0]["species"], "Barn Swallow"
        )

    def test_data_flag_leaves_the_default_store_untouched(self):
        run_cli("log", "--species", "Barn Swallow", "--location", "Hay barn", home=self.home)
        before = self.default_store.read_bytes()

        self.log("--species", "American Robin", "--location", "Backyard")

        self.assertEqual(self.default_store.read_bytes(), before)
        self.assertEqual(
            [entry["species"] for entry in read_store(self.store)["sightings"]],
            ["American Robin"],
        )

    def test_data_flag_before_the_command_is_honoured(self):
        result = run_cli(
            "--data", self.store,
            "log", "--species", "Osprey", "--location", "Reservoir",
            home=self.home,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(read_store(self.store)["sightings"][0]["species"], "Osprey")


class ListCommandTests(StoreTestCase):
    def seed_three(self):
        for species, place, when, plumage, behavior in [
            ("American Robin", "Backyard", "2024-05-04", "bright orange breast", "foraging on the lawn"),
            ("Northern Cardinal", "Riverside Park", "2024-05-20", "", ""),
            ("Great Blue Heron", "Mill Pond", "2024-06-01", "breeding plumes", "standing still at the shallows"),
        ]:
            extra = ["--species", species, "--location", place, "--date", when]
            if plumage:
                extra += ["--plumage", plumage]
            if behavior:
                extra += ["--behavior", behavior]
            self.log(*extra)

    def test_list_shows_entries_newest_first_with_notes(self):
        self.seed_three()
        result = run_cli("list", "--data", self.store, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)

        output = result.stdout
        positions = [
            output.index("Great Blue Heron"),
            output.index("Northern Cardinal"),
            output.index("American Robin"),
        ]
        self.assertEqual(positions, sorted(positions), "newest entry must print first")

        for expected in (
            "2024-05-04", "Backyard", "bright orange breast", "foraging on the lawn",
            "Riverside Park", "Mill Pond", "breeding plumes",
        ):
            self.assertIn(expected, output)

    def test_list_empty_store_invites_the_first_sighting(self):
        self.store.write_text('{"version": 1, "sightings": []}', encoding="utf-8")
        result = run_cli("list", "--data", self.store, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No sightings yet \u2014 log your first with:", result.stdout)
        self.assertIn('vanesight.py log --species "American Robin"', result.stdout)
        self.assertIn(str(self.store), result.stdout)

    def test_missing_store_is_auto_created_empty_and_invites_the_first_sighting(self):
        absent = self.workdir / "absent.json"
        result = run_cli("list", "--data", absent, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No sightings yet \u2014 log your first with:", result.stdout)
        self.assertTrue(absent.exists(), "a missing store must be auto-created")
        self.assertEqual(read_store(absent), {"version": 1, "sightings": []})

    def test_invalid_json_is_reported_with_a_hint_and_non_zero_exit(self):
        self.store.write_text("{ this is not json", encoding="utf-8")
        result = run_cli("list", "--data", self.store, home=self.home)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not valid JSON", result.stderr)
        self.assertIn(str(self.store), result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_corrupt_structure_is_reported(self):
        self.store.write_text('{"version": 1, "sightings": {"nope": true}}', encoding="utf-8")
        result = run_cli("list", "--data", self.store, home=self.home)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("'sightings' must be a list", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_list_reads_only_the_data_flag_file(self):
        run_cli("log", "--species", "Barn Swallow", "--location", "Hay barn", home=self.home)
        default_before = self.default_store.read_bytes()
        self.log("--species", "American Robin", "--location", "Backyard")

        result = run_cli("list", "--data", self.store, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("American Robin", result.stdout)
        self.assertNotIn("Barn Swallow", result.stdout)
        self.assertEqual(self.default_store.read_bytes(), default_before)


class LifelistCommandTests(StoreTestCase):
    def test_counts_distinct_species_with_first_seen_dates(self):
        self.log("--species", "American Robin", "--location", "Backyard", "--date", "2024-05-04")
        self.log("--species", "American Robin", "--location", "Mill Pond", "--date", "2024-06-01")
        self.log("--species", "Northern Cardinal", "--location", "Riverside Park", "--date", "2024-06-01")

        result = run_cli("lifelist", "--data", self.store, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = result.stdout
        self.assertIn("2 species", output)
        self.assertIn("2024-05-04", output)

        rows = [
            line for line in output.splitlines() if line.startswith("American Robin")
        ]
        self.assertEqual(len(rows), 1, output)
        row = rows[0]
        self.assertIn(" 2 ", row, row)
        self.assertIn("2024-05-04", row)

        cardinal_rows = [line for line in output.splitlines() if line.startswith("Northern Cardinal")]
        self.assertEqual(len(cardinal_rows), 1, output)
        self.assertIn(" 1 ", cardinal_rows[0])

    def test_species_are_grouped_case_insensitively(self):
        self.log("--species", "american robin", "--location", "Backyard", "--date", "2024-05-04")
        self.log("--species", "American Robin", "--location", "Mill Pond", "--date", "2024-06-01")
        result = run_cli("lifelist", "--data", self.store, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1 species", result.stdout)

    def test_lifelist_is_alphabetical(self):
        self.log("--species", "Tufted Titmouse", "--location", "Feeder")
        self.log("--species", "American Robin", "--location", "Backyard")
        output = run_cli("lifelist", "--data", self.store, home=self.home).stdout
        self.assertLess(output.index("American Robin"), output.index("Tufted Titmouse"))

    def test_zero_state(self):
        self.store.write_text('{"version": 1, "sightings": []}', encoding="utf-8")
        result = run_cli("lifelist", "--data", self.store, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Life list is empty \u2014 no species logged yet.", result.stdout)

    def test_missing_store_is_auto_created_empty(self):
        absent = self.workdir / "lifelist-absent.json"
        result = run_cli("lifelist", "--data", absent, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Life list is empty", result.stdout)
        self.assertEqual(read_store(absent), {"version": 1, "sightings": []})

    def test_invalid_json_is_reported_with_a_hint_and_non_zero_exit(self):
        self.store.write_text("[]", encoding="utf-8")
        result = run_cli("lifelist", "--data", self.store, home=self.home)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(self.store), result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("top level must be a JSON object", result.stderr)

    def test_lifelist_reads_only_the_data_flag_file(self):
        run_cli("log", "--species", "Barn Swallow", "--location", "Hay barn", home=self.home)
        default_before = self.default_store.read_bytes()
        self.log("--species", "American Robin", "--location", "Backyard")

        result = run_cli("lifelist", "--data", self.store, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("American Robin", result.stdout)
        self.assertNotIn("Barn Swallow", result.stdout)
        self.assertEqual(self.default_store.read_bytes(), default_before)


class HelpAndUsageTests(StoreTestCase):
    def test_top_level_help_lists_commands_and_data_flag(self):
        result = run_cli("--help", home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        for token in ("log", "list", "lifelist", "--data", "--version"):
            self.assertIn(token, result.stdout)

    def test_log_help_lists_every_flag_with_an_example(self):
        result = run_cli("log", "--help", home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        for flag in ("--species", "--location", "--date", "--plumage", "--behavior", "--data"):
            self.assertIn(flag, result.stdout)
        self.assertIn('vanesight log --species "American Robin"', result.stdout)

    def test_list_and_lifelist_help(self):
        for command in ("list", "lifelist"):
            result = run_cli(command, "--help", home=self.home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("--data", result.stdout)
            self.assertIn("example", result.stdout)

    def test_version(self):
        result = run_cli("--version", home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("vanesight", result.stdout)

    def test_bare_invocation_prints_usage_and_fails(self):
        result = run_cli(home=self.home)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("usage: vanesight", result.stdout)
        self.assertIn("no command given", result.stderr)

    def test_unknown_command_fails_with_usage(self):
        result = run_cli("sighting", home=self.home)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("usage: vanesight", result.stderr)

    def test_module_entry_point(self):
        env = dict(os.environ)
        env["HOME"] = str(self.home)
        result = subprocess.run(
            [sys.executable, "-m", "vanesight", "--version"],
            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("vanesight 1.0.0", result.stdout)


class PerformanceTests(StoreTestCase):
    def test_ten_thousand_sightings_stay_fast(self):
        entries = [
            {
                "date": "2024-{:02d}-{:02d}".format((index % 12) + 1, (index % 28) + 1),
                "species": "Species {:03d}".format(index % 250),
                "location": "Site {}".format(index % 40),
                "plumage": "",
                "behavior": "",
                "logged_at": "2024-01-01T00:00:00+00:00",
            }
            for index in range(10000)
        ]
        self.store.write_text(
            json.dumps({"version": 1, "sightings": entries}), encoding="utf-8"
        )
        started = time.monotonic()
        result = run_cli("lifelist", "--data", self.store, home=self.home)
        elapsed = time.monotonic() - started
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("250 species", result.stdout)
        self.assertLess(elapsed, 5.0, "10,000 sightings took {0:.2f}s".format(elapsed))


class DemoScriptTests(StoreTestCase):
    def test_demo_script_runs_end_to_end_and_leaves_the_default_store_alone(self):
        bash = shutil.which("bash")
        if bash is None:
            self.skipTest("bash is not available")
        env = dict(os.environ)
        env["HOME"] = str(self.home)
        env["TMPDIR"] = str(self.workdir)
        result = subprocess.run(
            [bash, "demo.sh"], cwd=str(ROOT), env=env,
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Logged", result.stdout)
        self.assertIn("newest first", result.stdout)
        self.assertIn("Life list", result.stdout)
        self.assertFalse(
            self.default_store.exists(),
            "demo.sh must not touch the default ~/.vanesight store",
        )


if __name__ == "__main__":
    unittest.main()
