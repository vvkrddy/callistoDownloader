# callistoDownloader

[![PyPI version](https://badge.fury.io/py/callistoDownloader.svg)](https://pypi.org/project/callistoDownloader/)
[![CI](https://github.com/vvkrddy/callistoDownloader/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/vvkrddy/callistoDownloader/actions/workflows/tests.yml)

Download solar radio spectrograms from the
[e-Callisto archive](https://soleil.i4ds.ch/solarradio/data/2002-20yy_Callisto/).
The package needs Python 3.10 or a subsequent version.

## Install

```sh
python -m pip install --upgrade callistoDownloader
```

## Download files

```python
from callistoDownloader import callistoDownloader as cd

cd.download(2021, 4, 7, 'ALASKA-ANCHORAGE')  # One instrument
cd.download(2021, 4, 7, 'MRT*')             # IDs with this prefix
cd.download(2021, 4, 7, '*')                # All instruments
```

Each call uses 1 date and 1 instrument string.
Only a last `*` is permitted as a wildcard.
Dates must be correct and must not be after today.
An instrument ID is the text before the first underscore in an archive filename.
See the [instrument reference](https://soleil.i4ds.ch/solarradio/data/readme.txt) for available IDs.

Files go into `e-Callisto/YYYY/MM/DD/` below the current directory.
Existing files remain unchanged.
The progress display shows bytes and bytes per second (`B/s`) for each file.

## Find available dates

| Function | Result |
| --- | --- |
| `years()` | Available years as strings. |
| `months(year)` | Available months as strings. |
| `days(year, month)` | Available days as strings. |
| `which_years()` | Prints available years. |
| `which_months(year)` | Prints available months. |
| `which_days(year, month)` | Prints available days. |
| `instrument_codes()` | Prints instructions for instrument IDs and a reference address. |

## Timeouts and retries

For a slow connection, increase the timeouts:

```python
cd.download(2021, 10, 20, 'MRT*', timeout=(30, 120), retries=2)
```

`timeout` gives the connection timeout and read timeout in seconds.
The read timeout limits the pause between incoming bytes, not the total transfer time.
A single number sets both values.
The default is `(10, 30)`; values must be positive and finite.

The default is 2 retries, with waits of 1 and 2 seconds.
Each retry starts the listing or current file again and removes incomplete files.
Completed files remain unchanged.
Use `retries=0` to stop after the first error; the permitted range is 0 to 5.
HTTP errors, certificate errors, and limit errors stop the call without a retry.

## Transfer limits

| Limit | Value |
| --- | --- |
| Response time check | 5 minutes per attempt |
| Listing size | 8 MiB |
| File size | 64 MiB |
| Files per call | 10,000 |
| Completed transfer bytes per call | 1 GiB |

The response time check occurs between chunks; it is not a fixed total timeout.
Failed attempts cause additional network traffic.
MiB and GiB use powers of 1024.

Transfers use HTTPS with certificate verification.
The package rejects redirects to HTTP, unsafe filenames, and symbolic links in the destination path.
It removes incomplete files after an error.
On filesystems without hard links, the destination file can be seen during the final copy.

## Development

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Open the repository directory.
3. Install the package and development tools in `.venv`:

   ```sh
   uv sync --locked --managed-python
   ```

The development default is Python 3.12, as specified in `.python-version`.
GitHub Actions does the tests and package inspections on Python 3.10, 3.12, and 3.15.

Do these tests before a commit:

```sh
uv run --locked python -m unittest discover -s tests
uv run --locked python -O -m unittest discover -s tests
```

To examine dependencies for known vulnerabilities:

```sh
uv export --locked --no-dev --no-emit-project --output-file /tmp/callisto-runtime.txt
uv run --locked pip-audit -r /tmp/callisto-runtime.txt --disable-pip
```

To update dependencies, use `uv lock --upgrade`, then `uv sync --locked --managed-python` and do the tests again.
Dependabot examines dependencies each week.

## Releases

Set the new version in `callistoDownloader/__init__.py` and add a dated entry to [CHANGELOG.md](CHANGELOG.md).
After all tests pass, a push to `main` publishes a new version to PyPI.
An existing PyPI version is not published again.
The workflow needs PyPI Trusted Publishing for `tests.yml` and the GitHub environment `pypi`.

## License

[MIT](LICENSE)
