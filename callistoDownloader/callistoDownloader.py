import requests
import os
import errno
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic, sleep
from math import isfinite
from urllib3.exceptions import ProtocolError, ReadTimeoutError
from urllib.parse import urljoin, urlsplit
from bs4 import BeautifulSoup
import re
import datetime
from tqdm import tqdm

url = 'https://soleil.i4ds.ch/solarradio/data/2002-20yy_Callisto/'

REQUEST_TIMEOUT = (10, 30)
MAX_LISTING_BYTES = 8 * 1024 * 1024
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_DOWNLOAD_BYTES = 1024 * 1024 * 1024
MAX_DOWNLOAD_FILES = 10000
MAX_RESPONSE_SECONDS = 300


def _close_redirect(response, **kwargs):
	# Close the response before Requests reads the redirect body.
	if response.is_redirect or response.is_permanent_redirect:
		response.close()


def _get_response(address, timeout=REQUEST_TIMEOUT):
	# Examine each redirect before the next HTTP request.
	for _ in range(6):
		if urlsplit(address).scheme != 'https':
			raise ValueError('Only HTTPS archive URLs are allowed')
		response = requests.get(address, timeout=timeout, stream=True,
								allow_redirects=False, hooks={'response': _close_redirect})
		if response.is_redirect or response.is_permanent_redirect:
			location = response.headers.get('Location')
			response.close()
			if not location:
				raise ValueError('Archive redirect has no destination')
			address = urljoin(address, location)
			continue
		try:
			response.raise_for_status()
		except Exception:
			response.close()
			raise
		return response
	raise ValueError('Too many archive redirects')


def _chunks(response, limit, decode_content=True):
	length = response.headers.get('Content-Length')
	if length is not None and int(length) > limit:
		raise ValueError('Archive response exceeds the byte limit')
	size = 0
	started = monotonic()
	if decode_content:
		chunks = response.iter_content(chunk_size=64 * 1024)
	else:
		chunks = response.raw.stream(64 * 1024, decode_content=False)
	for chunk in chunks:
		size += len(chunk)
		if size > limit:
			raise ValueError('Archive response exceeds the byte limit')
		if monotonic() - started > MAX_RESPONSE_SECONDS:
			raise TimeoutError('Archive response exceeded the time limit')
		yield chunk
	if (length is not None and
			(not decode_content or
			 response.headers.get('Content-Encoding', 'identity').lower() == 'identity') and
			size != int(length)):
		raise ValueError('Archive response ended before the declared content length')


def _retry(operation, retries):
	for attempt in range(retries + 1):
		try:
			return operation()
		except requests.exceptions.SSLError:
			raise
		except (requests.Timeout, requests.ConnectionError,
				requests.exceptions.ChunkedEncodingError, ReadTimeoutError, ProtocolError):
			if attempt == retries:
				raise
			sleep(2 ** attempt)


def _listing(address, timeout=REQUEST_TIMEOUT):
	with _get_response(address, timeout) as response:
		content = b''.join(_chunks(response, MAX_LISTING_BYTES))
	return BeautifulSoup(content, 'html.parser')


def _safe_filename(name):
	return re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*\.fit\.gz', name) is not None


def _publish_file(source, destination):
	try:
		os.link(source, destination)
		return True
	except FileExistsError:
		return False
	except OSError as error:
		if error.errno not in (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS, errno.EXDEV):
			raise

	# If hard links are not available, make a new destination file.
	try:
		output = destination.open('xb')
	except FileExistsError:
		return False
	try:
		with output, source.open('rb') as input_file:
			shutil.copyfileobj(input_file, output)
	except BaseException:
		destination.unlink()
		raise
	return True


def _download_file(address, destination, limit, timeout=REQUEST_TIMEOUT):
	# Complete the file transfer before the destination file creation.
	with NamedTemporaryFile(dir=destination.parent, delete=False) as temporary:
		temporary_path = Path(temporary.name)
		try:
			with _get_response(address, timeout) as response:
				size = 0
				length = response.headers.get('Content-Length')
				with tqdm(total=int(length) if length is not None else None,
						desc=destination.name, unit='B', unit_scale=True,
						unit_divisor=1024, ncols=100) as progress:
					for chunk in _chunks(response, limit, decode_content=False):
						temporary.write(chunk)
						size += len(chunk)
						progress.update(len(chunk))
			temporary.close()
			if _publish_file(temporary_path, destination):
				return size
			return 0
		finally:
			temporary.close()
			temporary_path.unlink()


def years():
	"""Return available archive years as a list of strings.
	"""

	soup = _listing(url)
	years = []
	for i in range(len(soup.find_all('a'))-6):
		years.append(soup.find_all('a')[5+i].get_text()[0:-1])

	return years


def months(select_year):
	"""Return available archive months for the selected year.

	select_year must be an integer with 4 digits.
	The result is a list of strings.
	"""

	if not (len(str(select_year)) == 4 and type(select_year) == int):
		raise ValueError("The only argument year must be a 4-digit integer.")

	select_year_str = str(select_year)

	if not (select_year_str in years()):
		raise ValueError("The specified year {} doesn't have any data".format(select_year))

	url_year = url + select_year_str + '/'
	soup = _listing(url_year)
	months = []

	for i in range(len(soup.find_all('a'))-5):
		months.append(soup.find_all('a')[5+i].get_text()[0:-1])

	return months


def days(select_year, select_month):
	"""Return available archive days for the selected year and month.

	select_year must be an integer with 4 digits.
	select_month must be an integer from 1 to 12.
	The result is a list of strings.
	"""

	if not (len(str(select_year)) == 4 and type(select_year) == int):
		raise ValueError("First argument year must be a 4-digit integer")
	if not (type(select_month) == int):
		raise ValueError("Second argument month must be a valid integer")
	if not (select_month >= 1 and select_month <=12):
		raise ValueError("Second argument month must be a valid integer")
	if(datetime.date.today().year == select_year):
		if not (datetime.date.today().month >= select_month):
			raise ValueError("The month {} in {} has not yet occurred".format(select_month, select_year))
	if not (datetime.date.today().year >= select_year):
		raise ValueError("The year {} has not yet occurred".format(select_year))

	if select_month < 10:
		select_month_str = '0'+str(select_month)
	else:
		select_month_str = str(select_month)
	select_year_str = str(select_year)

	if not (select_year_str in years()):
		raise ValueError("The specified year {} doesn't have any data".format(select_year))
	if not (select_month_str in months(select_year)):
		raise ValueError("The specified month {} in {} doesn't have any data".format(select_month, select_year))

	url_month = url + select_year_str + '/' + select_month_str + '/'
	soup = _listing(url_month)
	days = []

	for i in range(len(soup.find_all('a'))-5):
		days.append(soup.find_all('a')[5+i].get_text()[0:-1])

	return days


def which_years():
	"""Print the available archive years.
	"""

	for i in years():
		print(i,end="\t")
	print("\n")

def which_months(select_year):
	"""Print the available archive months for select_year.
	"""

	for i in months(select_year):
		print(i,end="\t")
	print("\n")

def which_days(select_year, select_month):
	"""Print the available archive days for select_year and select_month.
	"""

	for i in days(select_year, select_month):
		print(i,end='\t')
	print("\n")

def instrument_codes():
	"""Print instructions for instrument IDs and a reference address.

	An instrument ID is the text before the first underscore in a filename.
	For example, BLEN5M_20090411_100001_58.fit.gz has the instrument ID BLEN5M.
	"""

	s = "https://soleil.i4ds.ch/solarradio/data/readme.txt"
	print("Visit "+s)

	print("If the file name is BLEN5M_20090411_100001_58.fit.gz; \
		\nthen the instrument code is the characters before the first underscore.\
		\nwhich in this case is BLEN5M\
		\n\nThis will download all spectrograms from all antenna types at Bleien, Switzerland")



def download(select_year, select_month, select_day, instruments, *,
			 timeout=REQUEST_TIMEOUT, retries=2):
	"""Download archive files for 1 date and 1 instrument ID or prefix.

	select_year, select_month, and select_day must be integers.
	The date must be correct and not after today.
	instruments must be an instrument ID, a prefix with a last *, or *.
	timeout is a positive number or a (connection, read) pair in seconds.
	retries is an integer from 0 to 5, with a default of 2.
	The function writes files below e-Callisto in the current directory.
	The function keeps existing files and removes files that are not fully written after an error.
	"""

	if isinstance(timeout, (int, float)) and not isinstance(timeout, bool):
		timeout = (timeout, timeout)
	if (not isinstance(timeout, tuple) or len(timeout) != 2 or
			any(isinstance(value, bool) or not isinstance(value, (int, float)) or
				not isfinite(value) or value <= 0 for value in timeout)):
		raise ValueError('Timeout must be a positive number or a pair of positive numbers')
	if type(retries) is not int or not 0 <= retries <= 5:
		raise ValueError('Retries must be an integer from 0 to 5')
	if type(select_year) is not int or not 1000 <= select_year <= 9999:
		raise ValueError('Year must be a 4-digit integer')
	if type(select_month) is not int or type(select_day) is not int:
		raise ValueError('Month and day must be integers')
	if not isinstance(instruments, str):
		raise ValueError('Instrument must be a string')
	if re.fullmatch(r'[A-Za-z0-9_-]+\*?|\*', instruments) is None:
		raise ValueError('Instrument must be an ID or a prefix ending in *')
	select_date = datetime.date(select_year, select_month, select_day)
	if select_date > datetime.date.today():
		raise ValueError('The date has not yet occurred')

	date_path = select_date.strftime('%Y/%m/%d')
	url_day = url + date_path + '/'
	soup = _retry(lambda: _listing(url_day, timeout), retries)
	all_files = []
	for anchor in soup.find_all('a', href=True):
		name = anchor['href']
		if '.fit.gz' not in name:
			continue
		if not _safe_filename(name):
			raise ValueError('Archive listing contains an unsafe filename')
		all_files.append(name)
	if instruments.endswith('*'):
		req_files = [name for name in all_files if name.startswith(instruments[:-1])]
	else:
		req_files = [name for name in all_files if name.split('_')[0] == instruments]
	req_files = list(dict.fromkeys(req_files))
	if len(req_files) > MAX_DOWNLOAD_FILES:
		raise ValueError('Archive selection exceeds the file count limit')
	if not req_files:
		print('No data found for instrument {} on {}'.format(instruments, select_date))
		return

	directory = Path.cwd().resolve() / 'e-Callisto' / date_path
	if directory.resolve() != directory:
		raise ValueError('Download directory must not contain symlinks')
	directory.mkdir(parents=True, exist_ok=True)
	total_bytes = 0
	file_label = 'file' if len(req_files) == 1 else 'files'
	print('{} {} will be downloaded.'.format(len(req_files), file_label))
	for name in req_files:
		destination = directory / name
		if destination.resolve().parent != directory:
			raise ValueError('Download destination escapes its directory')
		if destination.exists() or destination.is_symlink():
			continue
		total_bytes += _retry(lambda: _download_file(url_day + name, destination,
			min(MAX_FILE_BYTES, MAX_DOWNLOAD_BYTES - total_bytes), timeout), retries)
	print('Download complete for {} on {}'.format(instruments, select_date))
