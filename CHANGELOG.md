# Changelog

## 0.4.5 - 2026-10-24

- Added timeouts that callers can set and retries for connection errors and transfer interruptions.
- Changed the progress display to show bytes and bytes per second for each file.
- Changed transfers to HTTPS and added filename, path, size, and time checks.
- Kept existing destination files and removed incomplete files after transfer errors.
- Kept FITS data in gzip format and added file creation on filesystems without hard links.
- Added argument checks that also operate with `python -O`.
- Set the minimum Python version to 3.10 and updated dependencies.
- Added uv, a lockfile, and package metadata in `pyproject.toml`.
- Added transfer tests, weekly dependency checks, and updated instructions.
- Added GitHub Actions tests and package inspections for Python 3.10, 3.12, and 3.15.
- Added PyPI publishing from `main` after successful tests.

## 0.4.4.4 - 2022-03-07

- Corrected the transfer loop to include all selected files.

## 0.4.4.3 - 2022-03-07

- Corrected instrument string examples in the project description.

## 0.4.4.2 - 2022-03-07

- Added support for dates in the current year, including today.
- Added the README text to the PyPI project description.

## 0.4.4 - 2022-03-07

- Removed the dependency on the standard Python module `re` to correct installation errors.

## 0.4.3 - 2022-03-06

- Added a tqdm progress bar.
- Corrected instrument ID comparisons.

## 0.4.2 - 2022-03-04

- Changed package files; the code remained the same as version 0.4.1.

## 0.4.1 - 2022-03-03

- Replaced `regex` with the standard Python module `re`.
- Added NumPy to the dependencies.

## 0.4.0 - 2022-03-03

- Added instrument prefix selection with a last `*`.
- Changed downloads to use 1 date and 1 instrument ID or prefix per call.
- Removed date lists, instrument lists, and the `'ALL'` selector.

## 0.3.1 - 2021-10-21

- Corrected the reference address in `instrument_codes()`.

## 0.2.0 - 2021-09-03

- Added instrument ID instructions and filename examples to `instrument_codes()`.

## 0.1.6 - 2021-08-11

- Added archive date listings and spectrogram downloads for selected dates and instruments.
- Kept existing destination files.
