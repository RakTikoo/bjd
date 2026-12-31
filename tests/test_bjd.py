"""Tests for bjd.

Run with the project venv:  ../.venv/bin/python run_tests.py
(or any Python with astropy installed, from the repo root.)
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from astropy.table import Table  # noqa: E402

from bjd import core  # noqa: E402

PARANAL = "-24.6272,-70.4042,2635"
MAUNA_KEA = "19.8261,-155.4731,4213"
RA, DEC = core.KNOWN_RA, core.KNOWN_DEC


def run_cli(*argv):
    """Run the CLI in a subprocess exactly as a user would."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "bjd", *argv],
        capture_output=True, text=True, cwd=ROOT, env=env)


class KnownValueTests(unittest.TestCase):
    def test_known_value(self):
        # Reference case (see bjd/core.py for the full citation):
        #   JD 2460000.5 UTC, RA 84.291188, Dec -20.273999,
        #   Paranal (lat -24.6272, lon -70.4042, 2635 m).
        # Expected BJD_TDB = 2460000.5019914582, computed with Astropy
        # 8.0.2 (builtin ephemeris) and independently reproduced to
        # <1 ms by the direct geometric formula LTT = (r_obs . n_hat)/c
        # of Eastman, Siverd & Gaudi (2010, PASP, 122, 935).
        computed, expected = core.run_known_case()
        diff_s = abs(computed - expected) * 86400.0
        self.assertLess(diff_s, 0.05,
                        f"BJD_TDB off by {diff_s:.4f} s")

    def test_correction_magnitude_plausible(self):
        # Round-trip sanity: the total shift from a JD_UTC reading to
        # BJD_TDB combines TDB-UTC (~69 s) with the light-travel time
        # (at most ~500 s, one AU at light speed). For the reference
        # case it must land in the plausible tens-to-hundreds range.
        location = core.parse_site(PARANAL)
        bjd, times = core.to_bjd_tdb([core.KNOWN_INPUT_JD], "jd", "utc",
                                     RA, DEC, location)
        shift_s = float((bjd.jd[0] - times.jd[0]) * 86400.0)
        self.assertGreater(shift_s, 30.0)
        self.assertLess(shift_s, 600.0)
        ltt_s = shift_s - float((times.tdb.jd[0] - times.jd[0]) * 86400.0)
        self.assertGreater(abs(ltt_s), 1.0)
        self.assertLess(abs(ltt_s), 500.0)


class FormatTests(unittest.TestCase):
    def setUp(self):
        self.location = core.parse_site(PARANAL)

    def test_mjd_input(self):
        # MJD 60000.0 is the same instant as JD 2460000.5.
        bjd, _ = core.to_bjd_tdb([60000.0], "mjd", "utc",
                                 RA, DEC, self.location)
        diff_s = abs(float(bjd.jd[0]) - core.KNOWN_BJD_TDB) * 86400.0
        self.assertLess(diff_s, 0.05)

    def test_mjd_example_matches_jd_example(self):
        jd_tbl = Table.read(ROOT / "examples" / "times.csv", format="csv")
        mjd_tbl = Table.read(ROOT / "examples" / "times_mjd.csv", format="csv")
        bjd_jd, _ = core.to_bjd_tdb(jd_tbl["jd_utc"], "jd", "utc", RA, DEC, self.location)
        bjd_mjd, _ = core.to_bjd_tdb(mjd_tbl["mjd_utc"], "mjd", "utc", RA, DEC, self.location)
        for a, b in zip(bjd_jd.jd, bjd_mjd.jd):
            self.assertLess(abs(float(a) - float(b)) * 86400.0, 1e-4)

    def test_iso_input(self):
        # 2023-02-25 00:00:00 UTC is the same instant as JD 2460000.5.
        bjd, _ = core.to_bjd_tdb(["2023-02-25 00:00:00"], "iso", "utc",
                                 RA, DEC, self.location)
        diff_s = abs(float(bjd.jd[0]) - core.KNOWN_BJD_TDB) * 86400.0
        self.assertLess(diff_s, 0.05)

    def test_tt_scale_input(self):
        # The same instant stated in TT: JD_TT = JD_UTC + 69.184 s.
        jd_tt = core.KNOWN_INPUT_JD + 69.184 / 86400.0
        bjd, _ = core.to_bjd_tdb([jd_tt], "jd", "tt",
                                 RA, DEC, self.location)
        diff_s = abs(float(bjd.jd[0]) - core.KNOWN_BJD_TDB) * 86400.0
        self.assertLess(diff_s, 0.05)


class RefusalTests(unittest.TestCase):
    """The heart of the tool: no --format or --scale, no conversion."""

    def _convert(self, tmp, *extra):
        csv_path = Path(tmp) / "t.csv"
        csv_path.write_text("jd_utc\n2460000.5\n")
        return run_cli("convert", str(csv_path), "--time-col", "jd_utc",
                       "--ra", str(RA), "--dec", str(DEC),
                       "--site", PARANAL, *extra)

    def test_missing_scale_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self._convert(tmp, "--format", "jd")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("refuses to guess", proc.stderr)
        self.assertIn("--scale", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_missing_format_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self._convert(tmp, "--scale", "utc")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("refuses to guess", proc.stderr)
        self.assertIn("--format", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)


class EndToEndTests(unittest.TestCase):
    def test_csv_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "times.csv"
            src.write_text("jd_utc,note\n2460000.5,a\n2460000.51,b\n")
            out = Path(tmp) / "out.csv"
            proc = run_cli("convert", str(src), "--time-col", "jd_utc",
                           "--format", "jd", "--scale", "utc",
                           "--ra", str(RA), "--dec", str(DEC),
                           "--site", PARANAL, "--out", str(out))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("median shift applied", proc.stdout)
            table = Table.read(out)
            self.assertIn("bjd_tdb", table.colnames)
            self.assertEqual(len(table), 2)
            self.assertEqual(list(table["note"]), ["a", "b"])
            diff_s = abs(float(table["bjd_tdb"][0])
                         - core.KNOWN_BJD_TDB) * 86400.0
            self.assertLess(diff_s, 0.05)

    def test_fits_input_to_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "times.fits"
            Table({"jd_utc": [2460000.5, 2460000.51]}).write(src)
            out = Path(tmp) / "out.csv"
            proc = run_cli("convert", str(src), "--time-col", "jd_utc",
                           "--format", "jd", "--scale", "utc",
                           "--ra", str(RA), "--dec", str(DEC),
                           "--site", PARANAL, "--out", str(out))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            table = Table.read(out)
            self.assertIn("bjd_tdb", table.colnames)
            self.assertEqual(len(table), 2)

    def test_check_subcommand(self):
        proc = run_cli("check")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS", proc.stdout)


class AdversarialTests(unittest.TestCase):
    """Bad inputs must produce clean one-line errors, never tracebacks."""

    def _expect_clean_error(self, proc):
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("error", proc.stderr.lower())
        self.assertNotIn("Traceback", proc.stderr)

    def test_empty_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "empty.csv"
            src.write_text("")
            proc = run_cli("convert", str(src), "--time-col", "jd_utc",
                           "--format", "jd", "--scale", "utc",
                           "--ra", str(RA), "--dec", str(DEC),
                           "--site", PARANAL)
        self._expect_clean_error(proc)

    def test_missing_time_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "t.csv"
            src.write_text("mjd_utc\n60000.0\n")
            proc = run_cli("convert", str(src), "--time-col", "jd_utc",
                           "--format", "jd", "--scale", "utc",
                           "--ra", str(RA), "--dec", str(DEC),
                           "--site", PARANAL)
        self._expect_clean_error(proc)
        self.assertIn("not found", proc.stderr)

    def test_malformed_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "t.csv"
            src.write_text("jd_utc\n2460000.5\n")
            proc = run_cli("convert", str(src), "--time-col", "jd_utc",
                           "--format", "jd", "--scale", "utc",
                           "--ra", str(RA), "--dec", str(DEC),
                           "--site", "abc,def")
        self._expect_clean_error(proc)
        self.assertIn("malformed", proc.stderr)

    def test_named_site_explained(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "t.csv"
            src.write_text("jd_utc\n2460000.5\n")
            proc = run_cli("convert", str(src), "--time-col", "jd_utc",
                           "--format", "jd", "--scale", "utc",
                           "--ra", str(RA), "--dec", str(DEC),
                           "--site", "paranal")
        self._expect_clean_error(proc)
        self.assertIn("offline", proc.stderr)

    def test_site_lat_lon_swapped_is_caught_when_impossible(self):
        # lat=-120 cannot be a latitude: clean error, not a silent swap.
        with self.assertRaises(core.BjdError):
            core.parse_site("-120.0,-70.4,2635")


class ReviewRegressionTests(unittest.TestCase):
    """Regressions from the 2026-11-17 adversarial review (see REVIEW.md)."""

    def test_site_height_nan_refused(self):
        # Previously: rc=0 and an all-nan bjd_tdb column -- silent corruption.
        with self.assertRaises(core.BjdError):
            core.parse_site("-24.6272,-70.4042,nan")

    def test_site_height_inf_refused(self):
        with self.assertRaises(core.BjdError):
            core.parse_site("-24.6272,-70.4042,inf")

    def test_site_height_implausible_refused(self):
        with self.assertRaises(core.BjdError):
            core.parse_site("-24.6272,-70.4042,1e9")
        with self.assertRaises(core.BjdError):
            core.parse_site("-24.6272,-70.4042,-100000")

    def test_site_height_plausible_edges_accepted(self):
        # Dead Sea shore, highest observatories, stratospheric balloon.
        for h in ("-430", "5640", "40000"):
            loc = core.parse_site(f"-24.6272,-70.4042,{h}")
            self.assertAlmostEqual(float(loc.height.to_value("m")),
                                   float(h))

    def test_iso_t_separator_accepted(self):
        location = core.parse_site(PARANAL)
        bjd, _ = core.to_bjd_tdb(["2023-02-25T00:00:00"], "iso", "utc",
                                 RA, DEC, location)
        diff_s = abs(float(bjd.jd[0]) - core.KNOWN_BJD_TDB) * 86400.0
        self.assertLess(diff_s, 0.05)

    def test_iso_trailing_z_refused_cleanly(self):
        location = core.parse_site(PARANAL)
        with self.assertRaises(core.BjdError):
            core.to_bjd_tdb(["2023-02-25T00:00:00Z"], "iso", "utc",
                            RA, DEC, location)

    def test_api_bad_format_and_scale_are_bjd_errors(self):
        location = core.parse_site(PARANAL)
        with self.assertRaises(core.BjdError):
            core.to_bjd_tdb([2460000.5], "bogus", "utc",
                            RA, DEC, location)
        with self.assertRaises(core.BjdError):
            core.to_bjd_tdb([2460000.5], "jd", "bogus",
                            RA, DEC, location)

    def test_api_bad_target_is_bjd_error_not_nan(self):
        location = core.parse_site(PARANAL)
        with self.assertRaises(core.BjdError):
            core.to_bjd_tdb([2460000.5], "jd", "utc",
                            RA, 120.0, location)
        with self.assertRaises(core.BjdError):
            core.to_bjd_tdb([2460000.5], "jd", "utc",
                            float("nan"), DEC, location)

    def test_bom_csv_converts(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "bom.csv"
            src.write_bytes(b"\xef\xbb\xbfjd_utc,note\n2460000.5,a\n")
            out = Path(tmp) / "out.csv"
            proc = run_cli("convert", str(src), "--time-col", "jd_utc",
                           "--format", "jd", "--scale", "utc",
                           "--ra", str(RA), "--dec", str(DEC),
                           "--site", PARANAL, "--out", str(out))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("bjd_tdb", Table.read(out).colnames)

    def test_out_same_as_input_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "t.csv"
            src.write_text("jd_utc\n2460000.5\n")
            proc = run_cli("convert", str(src), "--time-col", "jd_utc",
                           "--format", "jd", "--scale", "utc",
                           "--ra", str(RA), "--dec", str(DEC),
                           "--site", PARANAL, "--out", str(src))
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("input file itself", proc.stderr)
            self.assertEqual(src.read_text(), "jd_utc\n2460000.5\n")

    def test_corrupt_file_error_is_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "bad.fits"
            src.write_bytes(b"NOT A FITS FILE AT ALL " * 10)
            proc = run_cli("convert", str(src), "--time-col", "jd_utc",
                           "--format", "jd", "--scale", "utc",
                           "--ra", str(RA), "--dec", str(DEC),
                           "--site", PARANAL)
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(len(proc.stderr.strip().splitlines()), 1)
            self.assertNotIn("Traceback", proc.stderr)


class MidExposureTests(unittest.TestCase):
    """--mid-exposure shifts each time by half its exposure first."""

    def _src(self, tmp, text):
        p = Path(tmp) / "t.csv"
        p.write_text(text)
        return p

    def _convert(self, src, out, *extra):
        return run_cli("convert", str(src), "--time-col", "jd_utc",
                       "--format", "jd", "--scale", "utc",
                       "--ra", str(RA), "--dec", str(DEC),
                       "--site", PARANAL, "--out", str(out), *extra)

    def test_mid_exposure_matches_manual_shift(self):
        # Converting with --mid-exposure equals converting the same time
        # plus half its exposure by hand (the issue's Done-when).
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp, "jd_utc,exposure_s\n2460000.5,60\n")
            out = Path(tmp) / "out.csv"
            proc = self._convert(src, out, "--mid-exposure", "exposure_s")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            got = float(Table.read(out)["bjd_tdb"][0])
        location = core.parse_site(PARANAL)
        manual, _ = core.to_bjd_tdb([2460000.5 + 30.0 / 86400.0], "jd",
                                    "utc", RA, DEC, location)
        self.assertAlmostEqual(got, float(manual.jd[0]), places=8)

    def test_mid_exposure_shifts_by_half_exposure(self):
        # With a 60 s exposure the mid-exposure result is exactly 30 s
        # later than the unshifted conversion of the same row.
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp, "jd_utc,exposure_s\n2460000.5,60\n")
            plain = Path(tmp) / "plain.csv"
            shifted = Path(tmp) / "shifted.csv"
            proc_plain = self._convert(src, plain)
            proc_shift = self._convert(src, shifted, "--mid-exposure",
                                       "exposure_s")
            self.assertEqual(proc_plain.returncode, 0, proc_plain.stderr)
            self.assertEqual(proc_shift.returncode, 0, proc_shift.stderr)
            diff_s = (float(Table.read(shifted)["bjd_tdb"][0])
                      - float(Table.read(plain)["bjd_tdb"][0])) * 86400.0
        # The light-travel term moves by a few milliseconds over 30 s, so
        # this is a direction/magnitude check, not an exact-30 s one.
        self.assertAlmostEqual(diff_s, 30.0, delta=0.05)

    def test_mid_exposure_missing_column_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp, "jd_utc\n2460000.5\n")
            out = Path(tmp) / "out.csv"
            proc = self._convert(src, out, "--mid-exposure", "exposure_s")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("mid-exposure", proc.stderr.lower())
        self.assertIn("not found", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_mid_exposure_non_numeric_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp, "jd_utc,exposure_s\n2460000.5,abc\n")
            out = Path(tmp) / "out.csv"
            proc = self._convert(src, out, "--mid-exposure", "exposure_s")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("not numbers", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_mid_exposure_negative_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp, "jd_utc,exposure_s\n2460000.5,-10\n")
            out = Path(tmp) / "out.csv"
            proc = self._convert(src, out, "--mid-exposure", "exposure_s")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("negative", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_without_flag_output_unchanged(self):
        # No flag: the conversion matches the raw-time conversion, so the
        # feature never changes existing behaviour.
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp, "jd_utc,exposure_s\n2460000.5,60\n")
            out = Path(tmp) / "out.csv"
            proc = self._convert(src, out)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            got = float(Table.read(out)["bjd_tdb"][0])
        location = core.parse_site(PARANAL)
        raw, _ = core.to_bjd_tdb([2460000.5], "jd", "utc", RA, DEC, location)
        self.assertAlmostEqual(got, float(raw.jd[0]), places=8)


class TargetColumnTests(unittest.TestCase):
    """--ra-col and --dec-col read the target coordinates per row."""

    def _convert(self, src, out, *extra):
        return run_cli("convert", str(src), "--time-col", "jd_utc",
                       "--format", "jd", "--scale", "utc",
                       "--site", PARANAL, "--out", str(out), *extra)

    def test_mixed_target_example_matches_fixed_coordinates(self):
        source = ROOT / "examples" / "times_multi.csv"
        rows = Table.read(source)
        targets = set(zip(rows["ra"], rows["dec"]))
        self.assertEqual(len(targets), 2)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "mixed.csv"
            proc = self._convert(source, out, "--ra-col", "ra", "--dec-col", "dec")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            mixed = Table.read(out)
            self.assertEqual(list(mixed["jd_utc"]), list(rows["jd_utc"]))

            # Use the same times in both fixed-target runs. Only compare the
            # rows that belong to the target of the current run.
            for index, (ra, dec) in enumerate(sorted(targets)):
                fixed = Path(tmp) / f"fixed_{index}.csv"
                proc = self._convert(source, fixed, "--ra", str(ra),
                                     "--dec", str(dec))
                self.assertEqual(proc.returncode, 0, proc.stderr)
                expected = Table.read(fixed)["bjd_tdb"]
                for i, row in enumerate(rows):
                    if (row["ra"], row["dec"]) == (ra, dec):
                        with self.subTest(row=i):
                            diff_s = abs(mixed["bjd_tdb"][i] - expected[i]) * 86400
                            self.assertLess(diff_s, 0.001)

    def test_two_targets_match_separate_runs(self):
        # The issue's Done-when: a two-row table with different targets in
        # each row gives the same results as two single-target runs.
        cases = ((2460000.5, RA, DEC), (2460000.51, 150.0, 20.0))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            both = tmp / "both.csv"
            both.write_text(
                "jd_utc,ra_deg,dec_deg\n"
                + "".join(f"{jd},{ra},{dec}\n" for jd, ra, dec in cases))
            out = tmp / "both_out.csv"
            proc = self._convert(both, out, "--ra-col", "ra_deg",
                                 "--dec-col", "dec_deg")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("per-row from columns 'ra_deg' / 'dec_deg'",
                          proc.stdout)
            got = [float(v) for v in Table.read(out)["bjd_tdb"]]
            expected = []
            for index, (jd, ra, dec) in enumerate(cases):
                single = tmp / f"row_{index}.csv"
                single.write_text(f"jd_utc\n{jd}\n")
                single_out = tmp / f"row_{index}_out.csv"
                proc_single = self._convert(
                    single, single_out, "--ra", str(ra), "--dec", str(dec))
                self.assertEqual(proc_single.returncode, 0,
                                 proc_single.stderr)
                expected.append(float(Table.read(single_out)["bjd_tdb"][0]))
        for from_columns, from_single in zip(got, expected):
            diff_s = abs(from_columns - from_single) * 86400.0
            self.assertLess(diff_s, 0.001)

    def test_constant_columns_match_global_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "t.csv"
            src.write_text("jd_utc,ra_deg,dec_deg\n"
                           f"2460000.5,{RA},{DEC}\n"
                           f"2460000.51,{RA},{DEC}\n")
            flagged = tmp / "flagged.csv"
            columns = tmp / "columns.csv"
            proc_flags = self._convert(src, flagged, "--ra", str(RA),
                                       "--dec", str(DEC))
            proc_cols = self._convert(src, columns, "--ra-col", "ra_deg",
                                      "--dec-col", "dec_deg")
            self.assertEqual(proc_flags.returncode, 0, proc_flags.stderr)
            self.assertEqual(proc_cols.returncode, 0, proc_cols.stderr)
            flag_values = list(Table.read(flagged)["bjd_tdb"])
            col_values = list(Table.read(columns)["bjd_tdb"])
        self.assertEqual(len(flag_values), len(col_values))
        for from_columns, from_flags in zip(col_values, flag_values):
            self.assertAlmostEqual(float(from_columns), float(from_flags),
                                   places=8)

    def test_one_flag_alone_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "t.csv"
            src.write_text("jd_utc,ra_deg,dec_deg\n"
                           f"2460000.5,{RA},{DEC}\n")
            for extra in (("--ra-col", "ra_deg"), ("--dec-col", "dec_deg")):
                proc = self._convert(src, tmp / "out.csv", *extra)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("--ra-col and --dec-col", proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)
                self.assertFalse((tmp / "out.csv").exists())

    def test_missing_coordinate_names_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "t.csv"
            src.write_text("jd_utc,ra_deg,dec_deg\n"
                           f"2460000.5,{RA},{DEC}\n"
                           "2460000.51,,20.0\n")
            proc = self._convert(src, tmp / "out.csv", "--ra-col", "ra_deg",
                                 "--dec-col", "dec_deg")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("row 2", proc.stderr)
        self.assertIn("RA", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_non_numeric_coordinate_names_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "t.csv"
            src.write_text("jd_utc,ra_deg,dec_deg\n"
                           f"2460000.5,{RA},{DEC}\n"
                           "2460000.51,150.0,abc\n")
            proc = self._convert(src, tmp / "out.csv", "--ra-col", "ra_deg",
                                 "--dec-col", "dec_deg")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("row 2", proc.stderr)
        self.assertIn("non-numeric Dec", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_out_of_range_coordinate_names_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "t.csv"
            src.write_text("jd_utc,ra_deg,dec_deg\n"
                           f"2460000.5,{RA},{DEC}\n"
                           "2460000.51,400.0,20.0\n")
            proc = self._convert(src, tmp / "out.csv", "--ra-col", "ra_deg",
                                 "--dec-col", "dec_deg")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("row 2", proc.stderr)
        self.assertIn("outside", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_unknown_coordinate_column_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "t.csv"
            src.write_text(f"jd_utc\n2460000.5\n")
            proc = self._convert(src, tmp / "out.csv", "--ra-col", "ra_deg",
                                 "--dec-col", "dec_deg")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--ra-col column 'ra_deg' not found", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_without_flags_output_unchanged(self):
        # A table that carries coordinate columns but no flags still uses
        # --ra/--dec, exactly as before.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "t.csv"
            src.write_text("jd_utc,ra_deg,dec_deg\n"
                           "2460000.5,150.0,20.0\n")
            out = tmp / "out.csv"
            proc = self._convert(src, out, "--ra", str(RA), "--dec", str(DEC))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            got = float(Table.read(out)["bjd_tdb"][0])
        location = core.parse_site(PARANAL)
        raw, _ = core.to_bjd_tdb([2460000.5], "jd", "utc", RA, DEC, location)
        self.assertAlmostEqual(got, float(raw.jd[0]), places=8)

    def test_library_api_per_row_targets(self):
        location = core.parse_site(PARANAL)
        jd = [2460000.5, 2460000.51]
        bjd, _ = core.to_bjd_tdb(jd, "jd", "utc", None, None, location,
                                 ra_col_values=[RA, 150.0],
                                 dec_col_values=[DEC, 20.0])
        first, _ = core.to_bjd_tdb([jd[0]], "jd", "utc", RA, DEC, location)
        second, _ = core.to_bjd_tdb([jd[1]], "jd", "utc", 150.0, 20.0,
                                    location)
        self.assertAlmostEqual(float(bjd.jd[0]), float(first.jd[0]),
                               places=8)
        self.assertAlmostEqual(float(bjd.jd[1]), float(second.jd[0]),
                               places=8)
        with self.assertRaises(core.BjdError):
            core.to_bjd_tdb(jd, "jd", "utc", None, None, location,
                            ra_col_values=[RA, 150.0])


class ExampleTests(unittest.TestCase):
    """The committed FITS example answers the same as the CSV walkthrough."""

    def test_fits_example_matches_csv_route(self):
        args = ("--time-col", "jd_utc", "--format", "jd", "--scale", "utc",
                "--ra", str(RA), "--dec", str(DEC), "--site", PARANAL)
        csv_example = ROOT / "examples" / "times.csv"
        fits_example = ROOT / "examples" / "times.fits"
        csv_table = Table.read(csv_example)
        fits_table = Table.read(fits_example)
        # The FITS file holds the same rows and columns as the CSV one.
        self.assertEqual(fits_table.colnames, csv_table.colnames)
        self.assertEqual(len(fits_table), len(csv_table))
        self.assertEqual(list(fits_table["exposure_s"]),
                         list(csv_table["exposure_s"]))
        self.assertEqual(list(fits_table["note"]), list(csv_table["note"]))
        for a, b in zip(fits_table["jd_utc"], csv_table["jd_utc"]):
            self.assertAlmostEqual(float(a), float(b), places=8)
        with tempfile.TemporaryDirectory() as tmp:
            csv_out = Path(tmp) / "times_bjd_csv.csv"
            fits_out = Path(tmp) / "times_bjd_fits.csv"
            proc_csv = run_cli("convert", str(csv_example), *args,
                               "--out", str(csv_out))
            proc_fits = run_cli("convert", str(fits_example), *args,
                                "--out", str(fits_out))
            self.assertEqual(proc_csv.returncode, 0, proc_csv.stderr)
            self.assertEqual(proc_fits.returncode, 0, proc_fits.stderr)
            csv_result = Table.read(csv_out)
            fits_result = Table.read(fits_out)
        self.assertEqual(list(fits_result["note"]),
                         list(csv_result["note"]))
        self.assertEqual(len(fits_result), len(csv_result))
        for from_csv, from_fits in zip(csv_result["bjd_tdb"],
                                       fits_result["bjd_tdb"]):
            diff_s = abs(float(from_csv) - float(from_fits)) * 86400.0
            self.assertLess(diff_s, 0.05)

    def test_other_site_changes_only_bjd_tdb(self):
        # The README's Mauna Kea example: same table, only the site differs.
        args = ("--time-col", "jd_utc", "--format", "jd", "--scale", "utc",
                "--ra", "84.291188", "--dec", "-20.273999")
        example = ROOT / "examples" / "times.csv"
        source = Table.read(example)
        with tempfile.TemporaryDirectory() as tmp:
            results = []
            for site in (PARANAL, MAUNA_KEA):
                out = Path(tmp) / "out.csv"
                proc = run_cli("convert", str(example), *args,
                               "--site", site, "--out", str(out))
                self.assertEqual(proc.returncode, 0, proc.stderr)
                results.append(Table.read(out))
        paranal, mauna_kea = results
        self.assertEqual(len(paranal), len(source))
        self.assertEqual(len(mauna_kea), len(source))
        for name in source.colnames:
            self.assertEqual(list(paranal[name]), list(source[name]))
            self.assertEqual(list(mauna_kea[name]), list(source[name]))
        self.assertTrue(any(float(a) != float(b) for a, b in
                            zip(paranal["bjd_tdb"], mauna_kea["bjd_tdb"])))


if __name__ == "__main__":
    unittest.main()
