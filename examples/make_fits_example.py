#!/usr/bin/env python3
"""Write examples/times.fits from examples/times.csv.

Usage:  python3 examples/make_fits_example.py

The FITS table holds the same rows and columns as the CSV one, so the CSV and
FITS walkthroughs in the README can be compared row by row.
"""

from pathlib import Path

from astropy.table import Table

HERE = Path(__file__).resolve().parent


def main():
    table = Table.read(HERE / "times.csv")
    out = HERE / "times.fits"
    table.write(out, overwrite=True, format="fits")
    print(f"wrote {out} ({len(table)} rows)")


if __name__ == "__main__":
    main()
