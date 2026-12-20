# callistoDownloader

[![PyPI version](https://badge.fury.io/py/callistoDownloader.svg)](https://pypi.org/project/callistoDownloader/)
[![CI](https://github.com/vvkrddy/callistoDownloader/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/vvkrddy/callistoDownloader/actions/workflows/tests.yml)

This package downloads solar radio spectrograms from the
[e-Callisto archive](https://soleil.i4ds.ch/solarradio/data/2002-20yy_Callisto/).
A spectrogram shows radio intensity at different times and frequencies.
The package must use Python 3.10 or a subsequent version.

See the [changelog](CHANGELOG.md) for the changes in each release.

## Install the package

1. Install the published package:

   ```sh
   python -m pip install --upgrade callistoDownloader
   ```

To install this repository as an alternative, use this procedure:

1. Open the root directory of the repository.
2. Install the package:

   ```sh
   python -m pip install .
   ```

## Use the package

1. Import the module:

   ```python
   from callistoDownloader import callistoDownloader as cd
   ```

2. Get the available years:

   ```python
   cd.which_years()
   ```

3. Get the available months for a year:

   ```python
   cd.which_months(2021)
   ```

4. Get the available days for a month:

   ```python
   cd.which_days(2021, 4)
   ```

5. Download the files for an instrument ID:

   ```python
   cd.download(2021, 4, 7, 'ALASKA-ANCHORAGE')
   ```

Each call to `download()` uses 1 date and 1 instrument ID or prefix.
The archive supplies the available data.
The package writes files below the current directory:

```text
e-Callisto/
└── 2021/
    └── 04/
        └── 07/
            └── ALASKA-ANCHORAGE_20210407_....fit.gz
```

## Terms

These terms have specific meanings in this project:

- Archive: The e-Callisto server that holds the data files.
- Spectrogram: Data that shows radio intensity at different times and frequencies.
- Instrument ID: The text before the first underscore in an archive filename.
- Prefix: The first part of an instrument ID.
- Lockfile: The file `uv.lock`, which records specified dependency versions.
- FITS: Flexible Image Transport System, the format of the data files.
- gzip: The format of the `.gz` data files.

MiB means 1,048,576 bytes.
GiB means 1,073,741,824 bytes.

## Functions

The module has these functions:

| Function | Result |
| --- | --- |
| `years()` | A list of available years as strings. |
| `months(year)` | A list of available months as strings. |
| `days(year, month)` | A list of available days as strings. |
| `which_years()` | Text that shows the available years. |
| `which_months(year)` | Text that shows the available months. |
| `which_days(year, month)` | Text that shows the available days. |
| `instrument_codes()` | Text that gives instructions for instrument IDs and gives a reference address. |
| `download(year, month, day, instruments)` | Files for 1 date and an instrument ID or prefix. |

## Arguments

The date arguments must have these values:

- The year must be an integer with 4 digits.
- The month must be an integer from 1 to 12.
- The day must be a correct integer for that month.

A date after today is not correct.
The function does not accept a list of dates.
To download data for different dates, make a different call for each date.

The `instruments` argument accepts these strings:

- An instrument ID selects that instrument.
- A prefix with a last `*` selects IDs with that prefix.
- The string `*` selects all instruments.

An instrument ID is the text before the first underscore in a filename.
For example, `BLEN5M_20090411_100001_58.fit.gz` has the instrument ID `BLEN5M`.
IDs and prefixes contain letters, digits, underscores, and hyphens.

Use these examples for instrument selection:

```python
cd.download(2021, 4, 7, 'MRT1')
cd.download(2021, 4, 7, 'MRT*')
```

The [instrument reference](https://soleil.i4ds.ch/solarradio/data/readme.txt)
and daily archive listings show the available IDs.

## Controls for file transfers

The package uses HTTPS with certificate verification.
The package rejects redirects to HTTP.
A filename must have the `.fit.gz` extension.
Before the extension, a filename can contain letters, digits, underscores, and hyphens.
An incorrect filename causes `ValueError`.
A symbolic link in the destination directory path also causes `ValueError`.

The package does not replace destination files.
If a file transfer has an error, the package removes the file that is not fully written.
If a subsequent file transfer has an error, the package keeps the files from completed transfers.

Some filesystems cannot make hard links.
On these filesystems, the package writes data from a temporary file to the destination file.
If there is a file at the destination path, the copy does not start.
The destination file can be seen during this copy.
If the copy has an error, the package removes the destination file.

The package has these limits:

| Limit | Value |
| --- | --- |
| Connection timeout | 10 seconds |
| Read timeout | 30 seconds |
| Time check for a response | 5 minutes |
| Size of a listing | 8 MiB |
| Size of a file | 64 MiB |
| Number of files for 1 call | 10,000 |
| Total bytes for 1 call | 1 GiB |

The program measures the response time between chunks.
The check does not give a fixed limit on total time.
The module constants in `callistoDownloader.callistoDownloader` contain these limits.

An HTTP error causes an exception.
A transfer error also causes an exception.
An incorrect argument causes `ValueError`.
The package also examines arguments with `python -O`.

## Prepare the development environment

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Open the root directory of the repository.
3. Make the virtual environment:

   ```sh
   uv sync --locked --managed-python
   ```

uv uses Python 3.12, as specified in `.python-version`.
uv installs the package and development tools in `.venv`.
uv selects `.venv` for these commands.
A system installation of Python is not necessary.
The Python requirement for users is 3.10 or a subsequent version.
GitHub Actions does the tests on Python 3.10, 3.12, and 3.15.
Each version also uses `python -O` for the tests.
The lockfile `uv.lock` records specified dependency versions.
The metadata in `pyproject.toml` keeps compatible version ranges for the published package.

## Change inspections

1. Do the tests:

   ```sh
   uv run --locked python -m unittest discover -s tests -v
   ```

2. Do the tests with `python -O`:

   ```sh
   uv run --locked python -O -m unittest discover -s tests
   ```

3. Export the dependencies for the package:

   ```sh
   uv export --locked --no-dev --no-emit-project --output-file /tmp/callisto-runtime.txt
   ```

4. Do an inspection of the dependencies for known vulnerabilities:

   ```sh
   uv run --locked pip-audit -r /tmp/callisto-runtime.txt --disable-pip
   ```

The dependency inspection does not find all possible vulnerabilities.
Dependabot examines the uv project each week.

## Update the dependencies

1. Update the lockfile:

   ```sh
   uv lock --upgrade
   ```

2. Update the virtual environment:

   ```sh
   uv sync --locked --managed-python
   ```

3. Do the procedure in "Change inspections".
4. Record the changed files in a Git commit.

A lockfile change does not update packages in other users' environments.

## Publish a release

The workflow publishes new versions after all tests pass on a push to `main`.
Pull requests and other branches do not publish packages.
If PyPI has the version, the workflow does not publish the version again.
The changelog must give a release date for each new version.

PyPI Trusted Publishing must identify this repository and the workflow `tests.yml`.
The GitHub environment name is `pypi`.
The workflow uses a temporary token from PyPI.
The workflow does not use a stored API token.

## License

The package uses the [MIT license](LICENSE).
The copyright notice names Vivek Reddy Pininti for 2021-2026.
