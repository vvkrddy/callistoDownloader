# Changelog

## 0.4.5 - 2026-10-24

- The package uses HTTPS and rejects incorrect filenames.
- The package has limits for file sizes and transfer times.
- The package does not replace destination files.
- The package keeps FITS data in gzip format.
- The package removes files that are not fully written after a transfer with an error.
- The package can use filesystems without hard links.
- The package also examines arguments with `python -O`.
- The package must use Python 3.10 or a subsequent version and updated dependencies.
- Dependabot examines the dependencies each week.
- The project uses uv, a lockfile, and metadata in `pyproject.toml`.
- The project includes tests for file transfers and updated instructions.
- GitHub Actions does the tests and package inspections on Python 3.10, 3.12, and 3.15.
- GitHub Actions publishes new versions from `main` after the tests pass.

## 0.4.4.4 - 2022-03-07

- The function selected files before the transfer loop.
  The loop included all selected files.

## 0.4.4.3 - 2022-03-07

- The project description used corrected examples for instrument strings.

## 0.4.4.2 - 2022-03-07

- The date checks accepted the year of the system date.
- The date checks accepted the system date for file transfers.
- The PyPI project description included the README text.

## 0.4.4 - 2022-03-07

- The dependency list did not include the Python module `re`.
  This change corrected an installation error.

## 0.4.3 - 2022-03-06

- The package included a tqdm progress bar.
- The function compared the instrument ID correctly.

## 0.4.2 - 2022-03-04

- The release included different package files.
  The code was the same as version 0.4.1.

## 0.4.1 - 2022-03-03

- The package used the Python module `re` as an alternative to `regex`.
- The dependency list included NumPy.

## 0.4.0 - 2022-03-03

- The function used an instrument prefix with `*`.
- The function used 1 date and 1 instrument ID or prefix.
- The function did not use lists of dates, lists of instruments, or `'ALL'`.

## 0.3.1 - 2021-10-21

- The function `instrument_codes()` showed a corrected reference address.

## 0.2.0 - 2021-09-03

- The function `instrument_codes()` gave instructions for instrument IDs and gave filename examples.

## 0.1.6 - 2021-08-11

- The package gave archive date listings.
- The package downloaded spectrograms for selected dates and instruments.
- The package did not replace destination files.

The entries for published releases use the code in the published wheels and Git history.
The dates are the dates when PyPI received the package files in UTC.
