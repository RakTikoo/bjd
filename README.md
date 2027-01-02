# bjd — convert observation times in a table to BJD_TDB

[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/RakTikoo/bjd)

**Batch-convert a column of observation times in a CSV or FITS table to BJD_TDB — explicitly, or not at all.**

Exoplanet and transit work lives and dies by time standards. A column of
Julian Dates is meaningless until you know its format (JD? MJD? ISO?) and
its scale (UTC? TT? TAI? TDB?) — and the wrong assumption does not crash,
it silently shifts every time by seconds to over a minute. That is enough
to fake a transit timing variation (Eastman, Siverd & Gaudi 2010, PASP,
122, 935). Existing tools make you write the Astropy incantation yourself,
every time. `bjd` is the file-level tool: point it at a table, state the
format and scale out loud, and get the same table back with a `bjd_tdb`
column appended — plus a summary showing how large the correction was, so
you can see the shift instead of trusting it.

If you do not state `--format` and `--scale`, `bjd` refuses and tells you
why. That refusal is the product.

**Quick install:** `pip install bjd`
**Web page:** https://raktikoo.github.io/tools/bjd/

(Python 3.10+, Astropy 6+; runs fully offline). Details under
[Install](#install).


![bjd terminal demo](docs/demo.gif)

## Demo

```console
$ bjd convert examples/times.csv --time-col jd_utc --format jd --scale utc \
      --ra 84.291188 --dec -20.273999 --site "-24.6272,-70.4042,2635" \
      --out examples/times_bjd.csv
converted 5 rows from examples/times.csv
  time column : jd_utc (jd, UTC) -> bjd_tdb (BJD_TDB)
  target      : RA 84.291188 deg, Dec -20.273999 deg (ICRS)
  site        : lat -24.627200, lon -70.404200, height 2635 m
  median shift applied: +171.94 s (min +165.99 s, max +172.06 s)
  output      : examples/times_bjd.csv
```

The output file is the input with one column appended:

```csv
jd_utc,exposure_s,note,bjd_tdb
2460000.5,60,transit ingress,2460000.5019914582
2460000.51,60,transit mid,2460000.5119907637
...
```

If your table holds MJD times instead of JD, the same conversion works
with `--format mjd` on the MJD column — `examples/times_mjd.csv` holds the
same rows with `mjd_utc` equal to `jd_utc` minus 2400000.5:

```console
$ bjd convert examples/times_mjd.csv --time-col mjd_utc --format mjd --scale utc --ra 84.291188 --dec -20.273999 --site "-24.6272,-70.4042,2635" --out times_bjd_mjd.csv
```

This produces the same `bjd_tdb` values as the JD run above.

The site is half of the correction. The same command for Mauna Kea instead
of Paranal:

```console
$ bjd convert examples/times.csv --time-col jd_utc --format jd --scale utc --ra 84.291188 --dec -20.273999 --site "19.8261,-155.4731,4213" --out times_bjd_maunakea.csv
```

gives the same five rows and input columns, but each `bjd_tdb` value is
about 0.02 s smaller, because the light-travel correction depends on where on
Earth the times were taken.

If the `jd_utc` column holds exposure *start* times and the table has an
exposure column in seconds, add `--mid-exposure exposure_s` to convert the
mid-exposure instants instead:

```console
$ bjd convert examples/times.csv --time-col jd_utc --format jd --scale utc \
      --ra 84.291188 --dec -20.273999 --site "-24.6272,-70.4042,2635" \
      --mid-exposure exposure_s --out examples/times_bjd.csv
```

Each time is shifted by half its row's `exposure_s` value (30 s for these
rows) before the BJD conversion. Without the flag the output is exactly as
before.

The same works on FITS input. `examples/times.fits` is a FITS copy of
`examples/times.csv` written by `examples/make_fits_example.py`; converting it
with the same arguments gives the same `bjd_tdb` values:

```console
$ bjd convert examples/times.fits --time-col jd_utc --format jd --scale utc \
      --ra 84.291188 --dec -20.273999 --site "-24.6272,-70.4042,2635" \
      --out examples/times_bjd_fits.csv
```

If a night alternates between two targets, keep the observations in time
order. In `examples/times_multi.csv`, each row carries its own `ra` and
`dec` in degrees. The result for each row matches a separate conversion
using that target's fixed coordinates.

```console
$ bjd convert examples/times_multi.csv --time-col jd_utc --format jd --scale utc \
      --ra-col ra --dec-col dec --site "-24.6272,-70.4042,2635" \
      --out times_multi_bjd.csv
```

Forget the scale, and this happens instead:

```console
$ bjd convert examples/times.csv --time-col jd_utc --format jd \
      --ra 84.291188 --dec -20.273999 --site "-24.6272,-70.4042,2635"
error: --scale is required, and bjd refuses to guess it.
UTC, TT, TAI and TDB readings of the same instant differ by more than a
minute. Assuming the wrong scale silently shifts every time -- enough to
fake an exoplanet transit timing variation (Eastman et al. 2010). State
it explicitly: --scale utc, --scale tt, --scale tai or --scale tdb.
```

## Install

```console
$ pip install bjd
```

From source: `pip install git+https://github.com/RakTikoo/bjd`

Requires Python ≥ 3.10 and Astropy ≥ 6. Everything runs **offline**: the
conversion uses Astropy's built-in ephemeris and bundled leap-second
tables, and the tool disables network downloads for its data files.

Or install the wheel straight from this repo's release assets (no package
registry involved):

```sh
pip install https://github.com/RakTikoo/bjd/releases/download/v0.1.0/bjd-0.1.0-py3-none-any.whl
```

Or install from the git repo with pipx or uv:

```sh
pipx install git+https://github.com/RakTikoo/bjd.git@v0.1.0
uv tool install --from git+https://github.com/RakTikoo/bjd.git@v0.1.0 bjd
```

With Homebrew (macOS/Linux):

```sh
brew tap RakTikoo/tools
brew install RakTikoo/tools/bjd
```

With Scoop (Windows):

```powershell
scoop bucket add RakTikoo https://github.com/RakTikoo/scoop-bucket
scoop install bjd
```

**For agent users:** this repository ships a `SKILL.md` for AI agents. Install it with `npx skills add RakTikoo/bjd`.

## Usage

```
bjd convert FILE --time-col COL --format jd|mjd|iso --scale utc|tt|tai|tdb
            (--ra DEG --dec DEG | --ra-col COL --dec-col COL)
            --site "lat,lon,height_m" [--out FILE]
bjd check
```

- `FILE` — a CSV or FITS table (Astropy reads both). All columns are
  carried through; `bjd_tdb` is appended. Output format follows the
  `--out` suffix: `.csv` for CSV, `.fits` for FITS. Without `--out`, the
  output is `<input-name>_bjd.csv` next to the input.
- `--time-col` — the column holding the observation times.
- `--format` — `jd`, `mjd`, or `iso` (ISO date-time strings such as
  `2023-02-25 00:00:00` or `2023-02-25T00:00:00`; a trailing `Z` is
  refused — state the scale with `--scale` instead).
  **Required; never guessed.**
- `--scale` — `utc`, `tt`, `tai`, or `tdb`. **Required; never guessed.**
- `--ra`, `--dec` — target coordinates in degrees, ICRS. The barycentric
  correction is a projection onto the target direction, so there is no
  sensible default.
- `--ra-col`, `--dec-col` — names of table columns holding the target
  coordinates in degrees, ICRS, one pair per row. Give both flags
  together; when they are given, `--ra` and `--dec` are not used, and
  each row is converted for its own target. Giving only one of the two
  flags is an error. A row whose coordinate is missing, non-numeric or
  out of range is refused with a clear error naming the row.
- `--site` — the observatory as `"lat,lon,height_m"` (degrees, degrees,
  metres; height optional). Named observatories are deliberately **not**
  accepted: Astropy's site registry is a network download, and this tool
  works offline — give coordinates instead. (Paranal, used above, is
  `"-24.6272,-70.4042,2635"`. Note the order: latitude first.)

### Verify your install

```
$ bjd check
bjd check -- built-in reference case
  input   : JD 2460000.5 UTC, RA 84.291188, Dec -20.273999, site lat -24.6272, lon -70.4042, height 2635 m (Paranal)
  computed: BJD_TDB 2460000.5019914582
  expected: BJD_TDB 2460000.5019914582 (Astropy builtin ephemeris, independently reproduced by the geometric formula of Eastman et al. 2010 -- see bjd/core.py)
  result  : PASS (difference 0.0000 s, tolerance 0.1 s)
```

The expected value was computed with Astropy's `light_travel_time`
(built-in ephemeris) and independently reproduced to better than 1 ms by
the direct geometric formula of Eastman et al. (2010),
LTT = (r_obs · n̂)/c — two unrelated code paths agreeing. The derivation
is documented in `bjd/core.py`.

## Method

BJD_TDB = TDB + light-travel time, evaluated with Astropy's
`Time.light_travel_time` (built-in ephemeris): the input times are first
re-expressed in TDB, then shifted by the light-travel time from the
observatory to the solar-system barycentre along the target direction —
the definition of Eastman, Siverd & Gaudi (2010). The summary's "median
shift applied" is the difference between the output BJD_TDB values and
your input readings, so it includes the scale offset (e.g. TDB−UTC ≈
69.2 s in 2023) as well as the light-travel term (at most ≈ 500 s).

## Honest limits

- **Built-in ephemeris precision.** Astropy's built-in ephemeris is an
  analytic approximation to JPL's; Earth's barycentric position is good
  to a level that keeps the light-travel time accurate to well under
  0.1 s — far below the ~1-minute errors this tool exists to prevent.
  If you are doing sub-second transit timing for publication, cross-check
  critical epochs against a JPL-ephemeris tool such as
  [barycorrpy](https://github.com/shbhuk/barycorrpy).
- **One target per run unless you pass `--ra-col` and `--dec-col`.** By
  default a table is assumed to be observations of a single target from
  a single observatory — true for essentially all transit follow-up
  tables. Mixed-target tables need either one run per target or the
  `--ra-col COLUMN --dec-col COLUMN` pair, which reads each row's target
  from the table (the two flags go together; `--ra` and `--dec` are then
  unused, and a row with a missing, non-numeric or out-of-range
  coordinate is refused with its row number). One site per run still
  applies.
- **Mid-exposure times use `--mid-exposure`.** If your column holds
  exposure *start* times and the table has a per-row exposure column in
  seconds, pass `--mid-exposure COLUMN` and `bjd` shifts each time by
  half that row's exposure before converting. Without the flag the
  conversion is unchanged; a named column that is missing, empty,
  non-numeric or negative is refused with a clear error rather than
  guessed.
- **No relativistic (Shapiro) delay or proper-motion correction.** At
  the precision of the built-in ephemeris these are below a millisecond
  for typical targets; Eastman et al. (2010) discuss when they matter.
- **Coordinates are ICRS degrees.** Precession/nutation of the target
  direction is handled inside Astropy's frame machinery; proper motion
  of the target itself is not applied.
- **Modern dates only, for the precision above.** The built-in
  ephemeris and the bundled leap-second tables are fitted/tabulated
  around the present era. Outside roughly 1900–2100 the tool still
  converts but prints a warning, and the sub-0.1 s precision claim does
  not apply (UTC itself is only defined from 1972; earlier readings are
  treated proleptically).
- **A swapped `--site` that stays in range cannot be caught.** If both
  numbers are plausible as either latitude or longitude (e.g.
  `-70.4042,-24.6272` for Paranal), the conversion succeeds with the
  wrong site and a wrong — but plausible-looking — correction. Only
  out-of-range swaps are refused. Check the printed site line.

## Tests

```console
$ python3 run_tests.py
```

42 tests (stdlib `unittest`): the pinned known-value case, both refusal
rules, JD/MJD/ISO/TT input paths, CSV and FITS round trips, the `check`
subcommand, adversarial inputs (empty file, missing column,
malformed site, site name, impossible latitude) — all of which must fail
with clean one-line errors, never tracebacks — plus the regression
tests from the 2026-11-17 adversarial review in `REVIEW.md` (non-finite
or implausible site height, ISO `T` separator, BOM-prefixed CSV,
`--out` equal to the input, one-line corrupt-file errors), the
`--mid-exposure` and `--ra-col`/`--dec-col` per-row options (including
rows that match separate single-target runs and clean errors naming a
bad row), and the FITS worked example matching the CSV walkthrough.

## Use with an AI agent

This repo ships a [SKILL.md](SKILL.md) written to the Agent Skills open
standard. If your coding agent supports skills, point it at this repo and
it can install bjd, run it on your tables, and read the results for you.
The skill works as documented when the repo is cloned under its real
name (`bjd`) — the standard matches a skill to its folder name.

## License

MIT. Free and open source, for science.
