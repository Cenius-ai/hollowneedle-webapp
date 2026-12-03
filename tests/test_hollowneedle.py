"""Tests for HollowNeedle. Standard library `unittest`, runnable with pytest too.

Every CLI test runs the real script in a subprocess with HOLLOWNEEDLE_HOME pointed
at a throwaway directory, so the developer's own swatch log is never touched.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "hollowneedle.py"

sys.path.insert(0, str(ROOT))
import hollowneedle  # noqa: E402  (import path is set up just above)

YARDS_RE = re.compile(r"([\d,]+\.\d) yd")
METERS_RE = re.compile(r"([\d,]+\.\d) m")


def run(*args: str, home: Path) -> subprocess.CompletedProcess:
    """Invoke the CLI the way a user would, with an isolated data directory."""
    env = dict(os.environ)
    env["HOLLOWNEEDLE_HOME"] = str(home)
    env.pop("PYTHONPATH", None)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
        timeout=60,
    )


class CliTestCase(unittest.TestCase):
    """Base case: every test gets its own empty data directory."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name) / "data"

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return run(*args, home=self.home)

    def assertNoTraceback(self, result: subprocess.CompletedProcess) -> None:
        self.assertNotIn("Traceback", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def assertLinesWithinWidth(self, text: str) -> None:
        for line in text.splitlines():
            self.assertLessEqual(len(line), hollowneedle.MAX_LINE_WIDTH, line)

    def assertAscii(self, text: str) -> None:
        text.encode("ascii")  # raises UnicodeEncodeError if any glyph is not ASCII


# --------------------------------------------------------------------------
# F1: needle gauge <-> yarn weight compatibility matrix
# --------------------------------------------------------------------------


class MatrixTests(CliTestCase):
    def test_metric_lookup_shows_both_notations_and_yarn_weights(self) -> None:
        result = self.run_cli("matrix", "--needle", "4.0")
        self.assertEqual(result.returncode, 0)
        self.assertIn("4.0 mm", result.stdout)
        self.assertIn("US 6", result.stdout)
        self.assertIn("dk", result.stdout)
        self.assertIn("21.0-24.0", result.stdout)  # dk's nominal sts/4in range
        self.assertAscii(result.stdout)
        self.assertLinesWithinWidth(result.stdout)

    def test_us_lookup_resolves_to_the_same_needle_and_weights(self) -> None:
        metric = self.run_cli("matrix", "--needle", "4.0")
        us = self.run_cli("matrix", "--needle", "6")
        self.assertEqual(us.returncode, 0)
        self.assertIn("4.0 mm", us.stdout)
        self.assertIn("US 6", us.stdout)
        for weight_row in ("sport", "dk", "21.0-24.0", "23.0-26.0"):
            self.assertIn(weight_row, us.stdout)
            self.assertIn(weight_row, metric.stdout)
        # '6' could also mean a 6.0 mm needle, so the tool says which one it used.
        self.assertIn("read as US 6", us.stdout)

    def test_yarn_weight_lookup_lists_needles_in_both_notations(self) -> None:
        result = self.run_cli("matrix", "--weight", "worsted")
        self.assertEqual(result.returncode, 0)
        self.assertIn("16.0-20.0", result.stdout)  # worsted nominal gauge
        self.assertIn("4.5 mm", result.stdout)
        self.assertIn("US 7", result.stdout)
        self.assertAscii(result.stdout)
        self.assertLinesWithinWidth(result.stdout)

    def test_full_matrix_prints_metric_and_us_columns(self) -> None:
        result = self.run_cli("matrix")
        self.assertEqual(result.returncode, 0)
        self.assertIn("needle (mm)", result.stdout)
        self.assertIn("needle (US)", result.stdout)
        self.assertIn("US 000", result.stdout)
        self.assertIn("US 17", result.stdout)
        self.assertIn("super-bulky", result.stdout)
        self.assertLinesWithinWidth(result.stdout)

    def test_unknown_needle_names_the_size_and_supported_range(self) -> None:
        result = self.run_cli("matrix", "--needle", "99")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown needle size: 99", result.stderr)
        self.assertIn("1.5-12.0 mm", result.stderr)
        self.assertIn("000-17", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNoTraceback(result)

    def test_unknown_yarn_weight_names_it_and_lists_the_supported_names(self) -> None:
        result = self.run_cli("matrix", "--weight", "chunky-xxl")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown yarn weight: chunky-xxl", result.stderr)
        for name in ("lace", "fingering", "sport", "dk", "worsted", "bulky", "super-bulky"):
            self.assertIn(name, result.stderr)
        self.assertNoTraceback(result)

    def test_non_numeric_needle_is_an_input_error(self) -> None:
        result = self.run_cli("matrix", "--needle", "wide-ish")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown needle size: wide-ish", result.stderr)
        self.assertNoTraceback(result)


# --------------------------------------------------------------------------
# F2: cast-on yardage estimator
# --------------------------------------------------------------------------


class EstimateTests(CliTestCase):
    def test_estimate_prints_yards_meters_and_echoes_every_input(self) -> None:
        result = self.run_cli(
            "estimate", "--weight", "worsted", "--gauge", "20", "--cast-on", "120", "--length", "24"
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("worsted", result.stdout)
        self.assertIn("20.0 sts / 4 in", result.stdout)
        self.assertIn("120 stitches", result.stdout)
        self.assertIn("24.0 in", result.stdout)
        self.assertIn("10%", result.stdout)  # the wastage allowance is stated
        self.assertIn("wastage", result.stdout)
        self.assertAscii(result.stdout)
        self.assertLinesWithinWidth(result.stdout)

    def test_meters_equals_yards_times_the_conversion_factor(self) -> None:
        result = self.run_cli(
            "estimate", "--weight", "worsted", "--gauge", "20", "--cast-on", "120", "--length", "24"
        )
        yards_match = YARDS_RE.search(result.stdout)
        meters_match = METERS_RE.search(result.stdout)
        self.assertIsNotNone(yards_match)
        self.assertIsNotNone(meters_match)
        yards = float(yards_match.group(1).replace(",", ""))
        meters = float(meters_match.group(1).replace(",", ""))
        self.assertEqual(meters, round(yards * 0.9144, 1))

    def test_estimate_yardage_matches_the_documented_arithmetic(self) -> None:
        weight = hollowneedle.parse_yarn_weight("worsted")
        rows, stitches, yards, meters = hollowneedle.estimate_yards(weight, 20.0, 120, 24.0)
        self.assertAlmostEqual(rows, 162.0)        # 24 in x (20 x 1.35) / 4
        self.assertAlmostEqual(stitches, 19440.0)  # 162 rows x 120 stitches
        self.assertAlmostEqual(yards, 748.4)       # 19440 x 0.035 x 1.10, 1 dp
        self.assertAlmostEqual(meters, 684.3)      # 748.4 x 0.9144, 1 dp

    def test_zero_cast_on_is_rejected_at_its_own_flag(self) -> None:
        result = self.run_cli(
            "estimate", "--weight", "worsted", "--gauge", "20", "--cast-on", "0", "--length", "24"
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("--cast-on must be greater than zero", result.stderr)
        self.assertNoTraceback(result)

    def test_missing_length_says_the_flag_is_required(self) -> None:
        result = self.run_cli(
            "estimate", "--weight", "worsted", "--gauge", "20", "--cast-on", "120"
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("--length is required", result.stderr)
        self.assertNoTraceback(result)

    def test_negative_numbers_are_rejected_naming_the_option(self) -> None:
        result = self.run_cli(
            "estimate",
            "--weight",
            "worsted",
            "--gauge",
            "20",
            "--cast-on",
            "-120",
            "--length",
            "-24",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("--cast-on", result.stderr)
        self.assertIn("greater than zero", result.stderr)
        self.assertNoTraceback(result)

    def test_non_numeric_gauge_is_rejected(self) -> None:
        result = self.run_cli(
            "estimate",
            "--weight",
            "worsted",
            "--gauge",
            "twenty",
            "--cast-on",
            "120",
            "--length",
            "24",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("--gauge must be a number", result.stderr)
        self.assertNoTraceback(result)

    def test_unknown_weight_is_rejected(self) -> None:
        result = self.run_cli(
            "estimate",
            "--weight",
            "chunky-xxl",
            "--gauge",
            "20",
            "--cast-on",
            "120",
            "--length",
            "24",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown yarn weight: chunky-xxl", result.stderr)


# --------------------------------------------------------------------------
# F3: swatch tension log
# --------------------------------------------------------------------------


class SwatchAddTests(CliTestCase):
    def test_add_creates_the_data_file_and_confirms_id_and_verdict(self) -> None:
        result = self.run_cli(
            "swatch", "add", "--weight", "dk", "--needle", "4.0",
            "--sts", "22", "--rows", "30", "--over", "4",
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("#1", result.stdout)
        self.assertIn("on-gauge", result.stdout)
        log_file = self.home / "swatches.json"
        self.assertTrue(log_file.exists())
        payload = json.loads(log_file.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], 1)
        self.assertEqual(len(payload["swatches"]), 1)
        stored = payload["swatches"][0]
        self.assertEqual(stored["id"], 1)
        self.assertEqual(stored["yarn_weight"], "dk")
        self.assertEqual(stored["needle_mm"], 4.0)
        self.assertEqual(stored["stitches"], 22)
        self.assertEqual(stored["rows"], 30)
        self.assertEqual(stored["measured_over_in"], 4.0)
        self.assertIn("T", stored["created_at"])  # ISO-8601 timestamp

    def test_add_appends_and_assigns_sequential_ids(self) -> None:
        self.run_cli("swatch", "add", "--weight", "dk", "--needle", "4.0", "--sts", "22")
        second = self.run_cli("swatch", "add", "--weight", "bulky", "--needle", "6.5", "--sts", "14")
        self.assertEqual(second.returncode, 0)
        self.assertIn("#2", second.stdout)
        payload = json.loads((self.home / "swatches.json").read_text(encoding="utf-8"))
        self.assertEqual([entry["id"] for entry in payload["swatches"]], [1, 2])

    def test_add_measures_over_a_span_other_than_four_inches(self) -> None:
        # 44 stitches over 8 inches is 22 sts per 4 inches: on gauge for dk.
        result = self.run_cli(
            "swatch", "add", "--weight", "dk", "--needle", "4.5", "--sts", "44", "--over", "8"
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("22.0 sts / 4 in", result.stdout)
        self.assertIn("on-gauge", result.stdout)

    def test_add_rejects_a_negative_count_naming_the_flag(self) -> None:
        result = self.run_cli("swatch", "add", "--weight", "dk", "--needle", "4.0", "--sts", "-22")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--sts must be greater than zero", result.stderr)
        self.assertNoTraceback(result)
        self.assertFalse((self.home / "swatches.json").exists())

    def test_add_rejects_a_non_numeric_count(self) -> None:
        result = self.run_cli("swatch", "add", "--weight", "dk", "--needle", "4.0", "--sts", "many")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--sts must be a number", result.stderr)

    def test_add_rejects_an_unknown_needle_without_writing(self) -> None:
        result = self.run_cli("swatch", "add", "--weight", "dk", "--needle", "99", "--sts", "22")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown needle size: 99", result.stderr)
        self.assertFalse((self.home / "swatches.json").exists())

    def test_atomic_write_leaves_no_temporary_files_behind(self) -> None:
        self.run_cli("swatch", "add", "--weight", "dk", "--needle", "4.0", "--sts", "22")
        leftovers = [path.name for path in self.home.iterdir() if path.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])


class SwatchListTests(CliTestCase):
    def test_missing_data_file_is_an_empty_log_not_an_error(self) -> None:
        result = self.run_cli("swatch", "list")
        self.assertEqual(result.returncode, 0)
        self.assertIn("No swatches recorded yet", result.stdout)
        self.assertIn("hollowneedle swatch add", result.stdout)
        self.assertNoTraceback(result)

    def test_on_gauge_row_shows_weight_needle_gauge_and_flag(self) -> None:
        self.run_cli("swatch", "add", "--weight", "dk", "--needle", "4.0", "--sts", "22",
                     "--over", "4")
        result = self.run_cli("swatch", "list")
        self.assertEqual(result.returncode, 0)
        self.assertIn("dk", result.stdout)
        self.assertIn("4.0 mm", result.stdout)
        self.assertIn("22.0 sts/4in", result.stdout)
        self.assertIn("on-gauge", result.stdout)
        self.assertLinesWithinWidth(result.stdout)

    def test_rows_are_newest_first(self) -> None:
        self.run_cli("swatch", "add", "--weight", "dk", "--needle", "4.0", "--sts", "22",
                     "--label", "older")
        self.run_cli("swatch", "add", "--weight", "bulky", "--needle", "6.5", "--sts", "14",
                     "--label", "newer")
        result = self.run_cli("swatch", "list")
        self.assertEqual(result.returncode, 0)
        self.assertLess(result.stdout.index("bulky"), result.stdout.index("dk"))

    def test_off_gauge_row_shows_the_flag_and_the_nominal_range(self) -> None:
        # worsted's nominal range tops out at 20 sts/4in; 28 is well outside it.
        self.run_cli("swatch", "add", "--weight", "worsted", "--needle", "5.0", "--sts", "28",
                     "--over", "4")
        result = self.run_cli("swatch", "list")
        self.assertEqual(result.returncode, 0)
        self.assertIn("off-gauge", result.stdout)
        self.assertIn("16.0-20.0", result.stdout)
        self.assertNotIn("on-gauge", result.stdout)

    def test_corrupt_data_file_reports_path_and_fix_hint_without_a_traceback(self) -> None:
        self.home.mkdir(parents=True)
        log_file = self.home / "swatches.json"
        log_file.write_text("this is not json\n", encoding="utf-8")
        result = self.run_cli("swatch", "list")
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(log_file), result.stderr)
        self.assertIn("delete", result.stderr)
        self.assertNoTraceback(result)
        self.assertEqual(result.stdout, "")
        # the broken file is left alone so nothing is silently destroyed
        self.assertEqual(log_file.read_text(encoding="utf-8"), "this is not json\n")

    def test_wrong_shape_data_file_is_reported_as_corrupt(self) -> None:
        self.home.mkdir(parents=True)
        log_file = self.home / "swatches.json"
        log_file.write_text('{"version": 1}\n', encoding="utf-8")
        result = self.run_cli("swatch", "list")
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(log_file), result.stderr)
        self.assertIn("swatches", result.stderr)
        self.assertNoTraceback(result)

    def test_missing_data_directory_is_created_on_add(self) -> None:
        self.assertFalse(self.home.exists())
        result = self.run_cli("swatch", "add", "--weight", "fingering", "--needle", "3.25",
                              "--sts", "28")
        self.assertEqual(result.returncode, 0)
        self.assertTrue((self.home / "swatches.json").exists())


# --------------------------------------------------------------------------
# T1: CLI skeleton, help, exit-code contract
# --------------------------------------------------------------------------


class CliContractTests(CliTestCase):
    def test_help_lists_commands_and_the_exit_code_contract(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        for command in ("matrix", "estimate", "swatch"):
            self.assertIn(command, result.stdout)
        self.assertIn("exit codes", result.stdout)
        self.assertIn("0  success", result.stdout)
        self.assertIn("1  user or input error", result.stdout)
        self.assertIn("2  usage error", result.stdout)
        self.assertLinesWithinWidth(result.stdout)

    def test_every_subcommand_has_its_own_help(self) -> None:
        for argv in (["matrix"], ["estimate"], ["swatch"], ["swatch", "add"], ["swatch", "list"]):
            result = self.run_cli(*argv, "--help")
            self.assertEqual(result.returncode, 0, argv)
            self.assertIn("usage:", result.stdout, argv)

    def test_help_command_prints_the_same_page(self) -> None:
        via_flag = self.run_cli("--help")
        via_command = self.run_cli("help")
        self.assertEqual(via_command.returncode, 0)
        self.assertEqual(via_command.stdout, via_flag.stdout)

    def test_bare_invocation_prints_the_welcome_and_exits_zero(self) -> None:
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertIn("HOLLOWNEEDLE", result.stdout)
        self.assertIn("matrix", result.stdout)
        self.assertLinesWithinWidth(result.stdout)

    def test_unknown_command_names_it_and_exits_one(self) -> None:
        result = self.run_cli("bogus")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown command: bogus", result.stderr)
        self.assertIn("usage:", result.stderr)
        self.assertNoTraceback(result)

    def test_unknown_flag_is_a_usage_error_exit_two(self) -> None:
        result = self.run_cli("matrix", "--nope")
        self.assertEqual(result.returncode, 2)
        self.assertNoTraceback(result)

    def test_swatch_without_a_subcommand_is_a_usage_error(self) -> None:
        result = self.run_cli("swatch")
        self.assertEqual(result.returncode, 2)
        self.assertIn("add or list", result.stderr)

    def test_version_prints_the_version_and_exits_zero(self) -> None:
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn(hollowneedle.VERSION, result.stdout)

    def test_results_go_to_stdout_and_errors_to_stderr(self) -> None:
        ok = self.run_cli("matrix", "--needle", "4.0")
        self.assertTrue(ok.stdout)
        self.assertEqual(ok.stderr, "")
        bad = self.run_cli("matrix", "--needle", "99")
        self.assertEqual(bad.stdout, "")
        self.assertTrue(bad.stderr)


# --------------------------------------------------------------------------
# Reference-table invariants and parsing (unit level)
# --------------------------------------------------------------------------


class ReferenceDataTests(unittest.TestCase):
    def test_metric_needle_coverage(self) -> None:
        millimetres = [needle.mm for needle in hollowneedle.NEEDLES]
        self.assertEqual(min(millimetres), 1.5)
        self.assertEqual(max(millimetres), 12.0)
        self.assertEqual(millimetres, sorted(millimetres))

    def test_us_needle_coverage_spans_000_to_17(self) -> None:
        labels = [needle.us_label for needle in hollowneedle.NEEDLES if needle.us_label]
        self.assertEqual(labels[0], "000")
        self.assertEqual(labels[-1], "17")
        self.assertIn("10.5", labels)

    def test_seven_yarn_weight_categories_cover_zero_to_six(self) -> None:
        categories = [weight.category for weight in hollowneedle.YARN_WEIGHTS]
        self.assertEqual(categories, [0, 1, 2, 3, 4, 5, 6])

    def test_every_needle_recommends_at_least_one_yarn_weight(self) -> None:
        for needle in hollowneedle.NEEDLES:
            with self.subTest(needle=needle.metric_text):
                self.assertTrue(hollowneedle.compatible_weights(needle))

    def test_every_yarn_weight_recommends_at_least_one_needle(self) -> None:
        for weight in hollowneedle.YARN_WEIGHTS:
            with self.subTest(weight=weight.name):
                self.assertTrue(hollowneedle.needles_for_weight(weight))

    def test_compatibility_agrees_with_the_recommended_needle_ranges(self) -> None:
        for weight in hollowneedle.YARN_WEIGHTS:
            for needle in hollowneedle.needles_for_weight(weight):
                self.assertIn(weight, hollowneedle.compatible_weights(needle))

    def test_nominal_gauge_ranges_are_ordered(self) -> None:
        for weight in hollowneedle.YARN_WEIGHTS:
            self.assertLess(weight.sts_min, weight.sts_max, weight.name)

    def test_gauge_verdict_is_inclusive_on_both_bounds(self) -> None:
        dk = hollowneedle.parse_yarn_weight("dk")
        self.assertEqual(hollowneedle.gauge_verdict(dk, 21.0), "on-gauge")
        self.assertEqual(hollowneedle.gauge_verdict(dk, 24.0), "on-gauge")
        self.assertEqual(hollowneedle.gauge_verdict(dk, 20.9), "off-gauge")
        self.assertEqual(hollowneedle.gauge_verdict(dk, 24.1), "off-gauge")


class ParsingTests(unittest.TestCase):
    def test_every_metric_and_us_spelling_resolves_to_the_same_needle(self) -> None:
        for spelling in ("4.0", "4mm", "4.0mm", "us6", "US 6", "Us_6", "6"):
            with self.subTest(spelling=spelling):
                needle = hollowneedle.parse_needle(spelling)
                self.assertEqual(needle.mm, 4.0)
                self.assertEqual(needle.us_label, "6")

    def test_bare_integer_is_a_us_size_when_one_exists(self) -> None:
        self.assertEqual(hollowneedle.parse_needle("4").mm, 3.5)   # US 4
        self.assertEqual(hollowneedle.parse_needle("000").mm, 1.5)  # US 000
        self.assertEqual(hollowneedle.parse_needle("12").mm, 12.0)  # no US 12, so metric

    def test_bare_decimal_falls_back_to_a_us_label(self) -> None:
        self.assertEqual(hollowneedle.parse_needle("10.5").mm, 6.5)

    def test_fine_sizes_parse(self) -> None:
        self.assertEqual(hollowneedle.parse_needle("3.25").mm, 3.25)
        self.assertEqual(hollowneedle.parse_needle("2.75mm").mm, 2.75)
        self.assertEqual(hollowneedle.parse_needle("us17").mm, 12.0)

    def test_ambiguity_note_points_at_the_other_reading(self) -> None:
        note = hollowneedle.needle_ambiguity("6")
        self.assertIsNotNone(note)
        self.assertIn("US 6", note)
        self.assertIn("6.0mm", note)
        self.assertIsNone(hollowneedle.needle_ambiguity("4.0"))
        self.assertIsNone(hollowneedle.needle_ambiguity("us6"))

    def test_unknown_needle_raises_a_user_error(self) -> None:
        with self.assertRaises(hollowneedle.CliError) as caught:
            hollowneedle.parse_needle("99")
        self.assertIn("unknown needle size: 99", str(caught.exception))

    def test_yarn_weight_synonyms_and_category_numbers(self) -> None:
        for raw in ("worsted", "Worsted", "4", "medium", "aran"):
            with self.subTest(raw=raw):
                self.assertEqual(hollowneedle.parse_yarn_weight(raw).name, "worsted")
        self.assertEqual(hollowneedle.parse_yarn_weight("chunky").name, "bulky")
        self.assertEqual(hollowneedle.parse_yarn_weight("super bulky").name, "super-bulky")

    def test_unknown_yarn_weight_raises_a_user_error(self) -> None:
        with self.assertRaises(hollowneedle.CliError):
            hollowneedle.parse_yarn_weight("chunky-xxl")

    def test_number_formatting_is_stable(self) -> None:
        self.assertEqual(hollowneedle.format_mm(4.0), "4.0")
        self.assertEqual(hollowneedle.format_mm(2.75), "2.75")
        self.assertEqual(hollowneedle.format_mm(12.0), "12.0")
        self.assertEqual(hollowneedle.format_number(120.0), "120")
        self.assertEqual(hollowneedle.format_number(20.5), "20.5")


class StorageTests(CliTestCase):
    def use_home(self) -> None:
        env_home = os.environ.get("HOLLOWNEEDLE_HOME")
        self.addCleanup(self._restore_home, env_home)
        os.environ["HOLLOWNEEDLE_HOME"] = str(self.home)

    @staticmethod
    def _restore_home(previous: str | None) -> None:
        if previous is None:
            os.environ.pop("HOLLOWNEEDLE_HOME", None)
        else:
            os.environ["HOLLOWNEEDLE_HOME"] = previous

    def test_missing_log_loads_as_an_empty_list(self) -> None:
        self.use_home()
        self.assertEqual(hollowneedle.load_swatches(), [])

    def test_data_dir_honours_the_override(self) -> None:
        self.use_home()
        self.assertEqual(hollowneedle.log_path(), self.home / "swatches.json")


if __name__ == "__main__":
    unittest.main()
