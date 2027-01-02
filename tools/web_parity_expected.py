"""Generate expected converter results (CPython) for the web parity run.

Usage: ../venv/bin/python tools/web_parity_expected.py > /tmp/bjd-expected.json
(or any CPython with the tool's dependencies installed: pip install .)

The Node script tools/web_parity.mjs runs the same cases through the
browser package (docs/py/, via Pyodide, Astropy 7.0) and requires the
exit code, the stdout text and the output CSV to match exactly.
stderr is not compared byte-for-byte: Astropy's own warnings (e.g. the
IERS stale-table notice) differ between Astropy versions, in both
directions. The one stderr that is bjd's own — the missing-scale
refusal — is compared by its first line.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bjd import cli  # noqa: E402

SITE = "-24.6272,-70.4042,2635"
CASES = [
    {"case": "jd", "input": "examples/times.csv", "name": "in.csv",
     "argv": ["convert", "in.csv", "--time-col", "jd_utc", "--format", "jd",
              "--scale", "utc", "--ra", "84.291188", "--dec", "-20.273999",
              "--site", SITE, "--out", "out.csv"]},
    {"case": "mjd", "input": "examples/times_mjd.csv", "name": "in.csv",
     "argv": ["convert", "in.csv", "--time-col", "mjd_utc", "--format", "mjd",
              "--scale", "utc", "--ra", "84.291188", "--dec", "-20.273999",
              "--site", SITE, "--out", "out.csv"]},
    {"case": "mid-exposure", "input": "examples/times.csv", "name": "in.csv",
     "argv": ["convert", "in.csv", "--time-col", "jd_utc", "--format", "jd",
              "--scale", "utc", "--ra", "84.291188", "--dec", "-20.273999",
              "--site", SITE, "--mid-exposure", "exposure_s",
              "--out", "out.csv"]},
    {"case": "per-row-target", "input": "examples/times_multi.csv",
     "name": "in.csv",
     "argv": ["convert", "in.csv", "--time-col", "jd_utc", "--format", "jd",
              "--scale", "utc", "--ra-col", "ra", "--dec-col", "dec",
              "--site", SITE, "--out", "out.csv"]},
    {"case": "fits", "input": "examples/times.fits", "name": "in.fits",
     "argv": ["convert", "in.fits", "--time-col", "jd_utc", "--format", "jd",
              "--scale", "utc", "--ra", "84.291188", "--dec", "-20.273999",
              "--site", SITE, "--out", "out.csv"]},
    {"case": "check", "input": None, "name": None, "argv": ["check"]},
    {"case": "refusal-no-scale", "input": "examples/times.csv", "name": "in.csv",
     "argv": ["convert", "in.csv", "--time-col", "jd_utc", "--format", "jd",
              "--ra", "84.291188", "--dec", "-20.273999",
              "--site", SITE, "--out", "out.csv"]},
]

root = Path(__file__).resolve().parent.parent
out = []
for case in CASES:
    with tempfile.TemporaryDirectory() as td:
        if case["input"] is not None:
            Path(td, case["name"]).write_bytes(
                (root / case["input"]).read_bytes())
        old = os.getcwd()
        os.chdir(td)
        try:
            stdout, stderr = io.StringIO(), io.StringIO()
            try:
                with contextlib.redirect_stdout(stdout), \
                        contextlib.redirect_stderr(stderr):
                    code = cli.main(case["argv"])
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 2
            out_csv = None
            if Path("out.csv").exists():
                out_csv = Path("out.csv").read_text()
        finally:
            os.chdir(old)
    out.append({
        "case": case["case"], "code": code,
        "stdout": stdout.getvalue(), "out_csv": out_csv,
        "stderr_first": stderr.getvalue().splitlines()[0]
        if stderr.getvalue().splitlines() else "",
    })
print(json.dumps(out))
