"""Generate examples/times.fits from examples/times.csv.

Same rows, same columns -- the FITS twin of the CSV worked example.
Run from the repo root:  python examples/make_fits_example.py
"""

from pathlib import Path

from astropy.table import Table

HERE = Path(__file__).resolve().parent


def main() -> None:
    table = Table.read(HERE / "times.csv", format="ascii.csv")
    table.write(HERE / "times.fits", format="fits", overwrite=True)
    print(f"wrote {HERE / 'times.fits'} ({len(table)} rows)")


if __name__ == "__main__":
    main()
