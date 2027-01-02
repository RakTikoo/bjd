// Web parity: run the shipped browser package (docs/py/) under Pyodide
// (Node) over the same cases as tools/web_parity_expected.py and compare
// exit code, stdout and output CSV exactly against CPython.
// Usage: PYODIDE_DIR=/path/to/node_modules/pyodide node tools/web_parity.mjs /tmp/bjd-expected.json
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const dir = process.env.PYODIDE_DIR;
if (!dir) { console.error("set PYODIDE_DIR to the pyodide npm package dir"); process.exit(2); }
const { loadPyodide } = await import(pathToFileURL(dir + "/pyodide.mjs").href);
const pyodide = await loadPyodide({ indexURL: dir + "/" });
await pyodide.loadPackage("astropy");

pyodide.FS.mkdir("/pkg"); pyodide.FS.mkdir("/pkg/bjd");
for (const f of ["__init__.py", "__main__.py", "cli.py", "core.py"]) {
  pyodide.FS.writeFile("/pkg/bjd/" + f, readFileSync("docs/py/bjd/" + f, "utf8"));
}
pyodide.runPython("import sys; sys.path.insert(0, '/pkg')");

const CASES = [
  { case: "jd", input: "examples/times.csv", name: "in.csv" },
  { case: "mjd", input: "examples/times_mjd.csv", name: "in.csv" },
  { case: "mid-exposure", input: "examples/times.csv", name: "in.csv" },
  { case: "per-row-target", input: "examples/times_multi.csv", name: "in.csv" },
  { case: "fits", input: "examples/times.fits", name: "in.fits" },
  { case: "check", input: null, name: null },
  { case: "refusal-no-scale", input: "examples/times.csv", name: "in.csv" },
];
const ARGV = {
  "jd": ["convert", "in.csv", "--time-col", "jd_utc", "--format", "jd", "--scale", "utc", "--ra", "84.291188", "--dec", "-20.273999", "--site", "-24.6272,-70.4042,2635", "--out", "out.csv"],
  "mjd": ["convert", "in.csv", "--time-col", "mjd_utc", "--format", "mjd", "--scale", "utc", "--ra", "84.291188", "--dec", "-20.273999", "--site", "-24.6272,-70.4042,2635", "--out", "out.csv"],
  "mid-exposure": ["convert", "in.csv", "--time-col", "jd_utc", "--format", "jd", "--scale", "utc", "--ra", "84.291188", "--dec", "-20.273999", "--site", "-24.6272,-70.4042,2635", "--mid-exposure", "exposure_s", "--out", "out.csv"],
  "per-row-target": ["convert", "in.csv", "--time-col", "jd_utc", "--format", "jd", "--scale", "utc", "--ra-col", "ra", "--dec-col", "dec", "--site", "-24.6272,-70.4042,2635", "--out", "out.csv"],
  "fits": ["convert", "in.fits", "--time-col", "jd_utc", "--format", "jd", "--scale", "utc", "--ra", "84.291188", "--dec", "-20.273999", "--site", "-24.6272,-70.4042,2635", "--out", "out.csv"],
  "check": ["check"],
  "refusal-no-scale": ["convert", "in.csv", "--time-col", "jd_utc", "--format", "jd", "--ra", "84.291188", "--dec", "-20.273999", "--site", "-24.6272,-70.4042,2635", "--out", "out.csv"],
};

const expected = JSON.parse(readFileSync(process.argv[2], "utf8"));
let fail = 0;
let ci = 0;
for (const c of CASES) {
  const want = expected.find((e) => e.case === c.case);
  const cdir = "/case" + (ci++);
  pyodide.FS.mkdir(cdir);
  if (c.input) {
    pyodide.FS.writeFile(cdir + "/" + c.name, readFileSync(c.input));
  }
  pyodide.globals.set("argv", ARGV[c.case]);
  const got = JSON.parse(pyodide.runPython([
    "import io, json, os, contextlib",
    "os.chdir(" + JSON.stringify(cdir) + ")",
    "for _f in ('out.csv',):",
    "    try:",
    "        os.remove(_f)",
    "    except OSError:",
    "        pass",
    "from bjd import cli",
    "_o, _e = io.StringIO(), io.StringIO()",
    "try:",
    "    with contextlib.redirect_stdout(_o), contextlib.redirect_stderr(_e):",
    "        _code = cli.main([str(x) for x in argv.to_py()])",
    "except SystemExit as _x:",
    "    _code = _x.code if isinstance(_x.code, int) else 2",
    "_out = {'code': _code, 'stdout': _o.getvalue(), 'out_csv': open('out.csv').read() if os.path.exists('out.csv') else None, 'stderr_first': (_e.getvalue().splitlines() or [''])[0]}",
    "json.dumps(_out)",
  ].join("\n")));
  const sameMain = got.code === want.code && got.stdout === want.stdout && got.out_csv === want.out_csv;
  const sameErr = c.case !== "refusal-no-scale" || got.stderr_first === want.stderr_first;
  if (!sameMain || !sameErr) {
    fail++;
    console.log("MISMATCH " + c.case);
    if (got.code !== want.code) console.log("  code: cpython", want.code, "pyodide", got.code);
    if (got.stdout !== want.stdout) { console.log("  stdout cpython:", JSON.stringify(want.stdout)); console.log("  stdout pyodide:", JSON.stringify(got.stdout)); }
    if (got.out_csv !== want.out_csv) { console.log("  csv cpython:", JSON.stringify(want.out_csv)); console.log("  csv pyodide:", JSON.stringify(got.out_csv)); }
    if (!sameErr) console.log("  stderr first line differs:", JSON.stringify(want.stderr_first), "vs", JSON.stringify(got.stderr_first));
  }
}
console.log(`web parity: ${CASES.length - fail}/${CASES.length} cases match`);
process.exit(fail ? 1 : 0);
