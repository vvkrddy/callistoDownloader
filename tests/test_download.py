import os
import errno
import gzip
from io import BytesIO
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from urllib3.response import HTTPResponse
from urllib3.exceptions import ReadTimeoutError

from callistoDownloader import callistoDownloader as cd


def response(body=b'', status=200, headers=None):
    result = Mock()
    result.headers = headers or {}
    result.is_redirect = status in (301, 302, 303, 307, 308)
    result.is_permanent_redirect = status in (301, 308)
    result.iter_content.return_value = iter([body])
    result.raw.stream.return_value = iter([body])
    result.__enter__ = Mock(return_value=result)
    result.__exit__ = Mock(return_value=False)
    if status >= 400:
        result.raise_for_status.side_effect = requests.HTTPError(str(status))
    return result


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.previous_directory = Path.cwd()
        self.temporary = tempfile.TemporaryDirectory()
        os.chdir(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)
        self.addCleanup(os.chdir, self.previous_directory)
        self.get = patch.object(cd.requests, 'get').start()
        self.addCleanup(patch.stopall)
        self.progress = patch.object(cd, 'tqdm').start()
        patch.object(cd, 'sleep').start()

    def listing(self, *names):
        return response(''.join('<a href="{}">file</a>'.format(name)
                                for name in names).encode())

    def test_safe_download_for_exact_and_wildcard_selection(self):
        for instrument in ('TEST', 'TE*', '*'):
            with self.subTest(instrument=instrument):
                destination = Path('e-Callisto/2021/04/07/TEST_20210407_120000_01.fit.gz')
                self.get.side_effect = [
                    self.listing('../', destination.name, 'OTHER_01.fit.gz'),
                    response(b'data'),
                ] if instrument != '*' else [
                    self.listing('../', destination.name), response(b'data')]
                cd.download(2021, 4, 7, instrument)
                self.assertEqual(destination.read_bytes(), b'data')
                destination.unlink()
                self.assertEqual(self.get.call_args.kwargs['timeout'], (10, 30))
                self.assertFalse(self.get.call_args.kwargs['allow_redirects'])

    def test_file_count_uses_singular_and_plural(self):
        for names, expected in ((['TEST_01.fit.gz'], '1 file will be downloaded.'),
                                (['TEST_01.fit.gz', 'TEST_02.fit.gz'],
                                 '2 files will be downloaded.')):
            with self.subTest(names=names):
                self.get.side_effect = [self.listing(*names)]
                with patch.object(cd, '_download_file', return_value=0), patch('builtins.print') as output:
                    cd.download(2021, 4, 7, '*')
                self.assertEqual(output.call_args_list[0].args, (expected,))

    def test_rejects_remote_paths_before_writing(self):
        for name in ('../../../../outside.fit.gz', '/outside.fit.gz',
                     r'..\outside.fit.gz', '%2e%2e%2foutside.fit.gz',
                     'TEST.fit.gz?query=1', 'https://evil.test/TEST.fit.gz'):
            for instrument in ('TEST', '*'):
                with self.subTest(name=name, instrument=instrument):
                    self.get.side_effect = [self.listing(name)]
                    with self.assertRaises(ValueError):
                        cd.download(2021, 4, 7, instrument)
                    self.assertEqual(list(Path('.').iterdir()), [])

    def test_downgrade_redirect_is_never_requested(self):
        redirect = response(status=302, headers={'Location': 'http://example.test/'})
        self.get.return_value = redirect
        with self.assertRaises(ValueError):
            cd.years()
        self.get.assert_called_once()
        redirect.close.assert_called_once()

    def test_https_redirect_is_followed(self):
        redirect = response(status=302, headers={'Location': '/archive/'})
        self.get.side_effect = [redirect, response(b'<html></html>')]
        cd.years()
        self.assertEqual(self.get.call_args.args[0], 'https://soleil.i4ds.ch/archive/')
        redirect.close.assert_called_once()

    def test_http_error_does_not_write_files(self):
        failed = response(status=404)
        self.get.return_value = failed
        with self.assertRaises(requests.HTTPError):
            cd.download(2021, 4, 7, '*')
        failed.close.assert_called_once()
        self.assertEqual(list(Path('.').iterdir()), [])

    def test_incomplete_or_oversized_download_is_removed(self):
        for declared in (False, True):
            with self.subTest(declared=declared):
                body = response(b'oversized', headers={'Content-Length': '9'} if declared else {})
                self.get.side_effect = [self.listing('TEST_01.fit.gz'), body]
                with patch.object(cd, 'MAX_FILE_BYTES', 4):
                    with self.assertRaises(ValueError):
                        cd.download(2021, 4, 7, '*')
                self.assertEqual(list(Path('e-Callisto/2021/04/07').iterdir()), [])

    def test_interrupted_download_is_removed(self):
        body = response()
        def interrupted(**kwargs):
            yield b'partial'
            raise requests.ConnectionError('interrupted')
        body.raw.stream.side_effect = lambda *args, **kwargs: interrupted()
        self.get.side_effect = [self.listing('TEST_01.fit.gz'), body]
        with self.assertRaises(requests.ConnectionError):
            cd.download(2021, 4, 7, '*', retries=0)
        self.assertEqual(list(Path('e-Callisto/2021/04/07').iterdir()), [])

    def test_existing_file_is_preserved(self):
        destination = Path('e-Callisto/2021/04/07/TEST_01.fit.gz')
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b'original')
        self.get.return_value = self.listing(destination.name)
        cd.download(2021, 4, 7, '*')
        self.assertEqual(destination.read_bytes(), b'original')
        self.get.assert_called_once()

    def test_truncated_download_is_removed(self):
        for encoding in ('identity', 'gzip'):
            with self.subTest(encoding=encoding):
                self.get.side_effect = [self.listing('TEST_01.fit.gz'), response(
                    b'123', headers={'Content-Length': '10', 'Content-Encoding': encoding})]
                with self.assertRaises(ValueError):
                    cd.download(2021, 4, 7, '*')
                self.assertEqual(list(Path('e-Callisto/2021/04/07').iterdir()), [])

    def test_gzip_file_bytes_are_preserved(self):
        original = gzip.compress(b'SIMPLE  =                    T')
        body = response(original, headers={
            'Content-Length': str(len(original)), 'Content-Encoding': 'gzip'})
        body.raw = HTTPResponse(body=BytesIO(original), headers=body.headers,
                                preload_content=False)
        self.get.side_effect = [self.listing('TEST_01.fit.gz'), body]
        cd.download(2021, 4, 7, '*')
        saved = Path('e-Callisto/2021/04/07/TEST_01.fit.gz').read_bytes()
        self.assertEqual(saved, original)
        self.assertEqual(gzip.decompress(saved), b'SIMPLE  =                    T')

    def test_redirect_body_is_not_read_by_requests(self):
        redirect = requests.Response()
        redirect.status_code = 302
        redirect.headers['Location'] = 'http://example.invalid/'
        redirect.url = 'https://archive.example/'
        redirect.request = requests.Request('GET', redirect.url).prepare()
        redirect.raw = HTTPResponse(body=BytesIO(b'x' * 1024), preload_content=False)
        redirect.raw.read = Mock(wraps=redirect.raw.read)
        # Use the Requests Session code for this redirect test.
        with patch.object(cd.requests, 'get', requests.api.get), patch.object(
                requests.adapters.HTTPAdapter, 'send', return_value=redirect):
            with self.assertRaises(ValueError):
                cd._listing('https://archive.example/')
        redirect.raw.read.assert_not_called()

    def test_real_requests_follows_https_without_reading_redirect_body(self):
        redirect = requests.Response()
        redirect.status_code = 302
        redirect.url = 'https://archive.example/'
        redirect.request = requests.Request('GET', redirect.url).prepare()
        redirect.headers['Location'] = '/next/'
        redirect.raw = HTTPResponse(body=BytesIO(b'x' * 1024), preload_content=False)
        redirect.raw.read = Mock(wraps=redirect.raw.read)
        final = requests.Response()
        final.status_code = 200
        final.raw = HTTPResponse(body=BytesIO(b'<html></html>'), preload_content=False)
        with patch.object(cd.requests, 'get', requests.api.get), patch.object(
                requests.adapters.HTTPAdapter, 'send', side_effect=[redirect, final]) as send:
            cd._listing('https://archive.example/')
        redirect.raw.read.assert_not_called()
        self.assertEqual(send.call_args.args[0].url, 'https://archive.example/next/')

    def test_no_hardlink_filesystem_downloads_successfully(self):
        self.get.side_effect = [self.listing('TEST_01.fit.gz'), response(b'data')]
        with patch.object(cd.os, 'link', side_effect=OSError(errno.EOPNOTSUPP, 'unsupported')):
            cd.download(2021, 4, 7, '*')
        directory = Path('e-Callisto/2021/04/07')
        self.assertEqual((directory / 'TEST_01.fit.gz').read_bytes(), b'data')
        self.assertEqual(len(list(directory.iterdir())), 1)

    def test_fallback_preserves_existing_destination(self):
        source, destination = Path('source'), Path('destination')
        source.write_bytes(b'new')
        destination.write_bytes(b'original')
        with patch.object(cd.os, 'link', side_effect=OSError(errno.EOPNOTSUPP, 'unsupported')):
            self.assertFalse(cd._publish_file(source, destination))
        self.assertEqual(destination.read_bytes(), b'original')

    def test_failed_fallback_copy_removes_partial_file(self):
        source, destination = Path('source'), Path('destination')
        source.write_bytes(b'data')
        def failed_copy(input_file, output):
            output.write(b'partial')
            raise OSError('disk full')
        with patch.object(cd.os, 'link', side_effect=OSError(errno.EOPNOTSUPP, 'unsupported')), \
                patch.object(cd.shutil, 'copyfileobj', side_effect=failed_copy):
            with self.assertRaises(OSError):
                cd._publish_file(source, destination)
        self.assertFalse(destination.exists())
        self.assertEqual(source.read_bytes(), b'data')

    def test_listing_size_limit(self):
        self.get.return_value = response(b'12345')
        with patch.object(cd, 'MAX_LISTING_BYTES', 4):
            with self.assertRaises(ValueError):
                cd.download(2021, 4, 7, '*')
        self.assertFalse(Path('e-Callisto').exists())

    def test_response_deadline(self):
        self.get.side_effect = [self.listing('TEST_01.fit.gz'), response(b'data')]
        with patch.object(cd, 'monotonic', side_effect=[0, 0, 0, 301]):
            with self.assertRaises(TimeoutError):
                cd.download(2021, 4, 7, '*')
        self.assertEqual(list(Path('e-Callisto/2021/04/07').iterdir()), [])

    def test_symlinked_directory_cannot_escape(self):
        Path('outside').mkdir()
        Path('e-Callisto').symlink_to(Path('outside').resolve(), target_is_directory=True)
        self.get.return_value = self.listing('TEST_01.fit.gz')
        with self.assertRaises(ValueError):
            cd.download(2021, 4, 7, '*')
        self.assertEqual(list(Path('outside').iterdir()), [])

    def test_download_file_limit(self):
        self.get.return_value = self.listing('TEST_01.fit.gz', 'TEST_02.fit.gz')
        with patch.object(cd, 'MAX_DOWNLOAD_FILES', 1):
            with self.assertRaises(ValueError):
                cd.download(2021, 4, 7, '*')
        self.assertFalse(Path('e-Callisto').exists())

    def test_total_byte_limit(self):
        self.get.side_effect = [self.listing('TEST_01.fit.gz', 'TEST_02.fit.gz'),
                                response(b'123'), response(b'456')]
        with patch.object(cd, 'MAX_DOWNLOAD_BYTES', 5):
            with self.assertRaises(ValueError):
                cd.download(2021, 4, 7, '*')
        files = list(Path('e-Callisto/2021/04/07').iterdir())
        self.assertEqual([file.name for file in files], ['TEST_01.fit.gz'])

    def test_timeout_recovery_and_custom_timeout(self):
        self.get.side_effect = [requests.ConnectTimeout('slow'),
                                self.listing('TEST_01.fit.gz'), response(b'data')]
        cd.download(2021, 4, 7, '*', timeout=(30, 120))
        self.assertTrue(Path('e-Callisto/2021/04/07/TEST_01.fit.gz').exists())
        self.assertTrue(all(call.kwargs['timeout'] == (30, 120)
                            for call in self.get.call_args_list))
        cd.sleep.assert_called_once_with(1)

    def test_retry_exhaustion_is_bounded(self):
        self.get.side_effect = requests.ReadTimeout('slow')
        with self.assertRaises(requests.ReadTimeout):
            cd.download(2021, 4, 7, '*')
        self.assertEqual(self.get.call_count, 3)
        self.assertEqual([call.args[0] for call in cd.sleep.call_args_list], [1, 2])

    def test_partial_transfer_restarts_cleanly(self):
        body = response()
        def interrupted(*args, **kwargs):
            yield b'partial'
            raise ReadTimeoutError(None, None, 'slow')
        body.raw.stream.side_effect = interrupted
        self.get.side_effect = [self.listing('TEST_01.fit.gz'), body, response(b'complete')]
        cd.download(2021, 4, 7, '*')
        files = list(Path('e-Callisto/2021/04/07').iterdir())
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].read_bytes(), b'complete')

    def test_certificate_error_is_not_retried(self):
        self.get.side_effect = requests.exceptions.SSLError('certificate error')
        with self.assertRaises(requests.exceptions.SSLError):
            cd.download(2021, 4, 7, '*')
        self.get.assert_called_once()
        cd.sleep.assert_not_called()

    def test_scalar_timeout_and_unknown_file_size(self):
        self.get.side_effect = [self.listing('TEST_01.fit.gz'), response(b'data')]
        cd.download(2021, 4, 7, '*', timeout=120)
        self.assertEqual(self.get.call_args.kwargs['timeout'], (120, 120))
        self.assertIsNone(self.progress.call_args.kwargs['total'])

    def test_progress_counts_bytes(self):
        self.get.side_effect = [self.listing('TEST_01.fit.gz'),
                                response(b'data', headers={'Content-Length': '4'})]
        cd.download(2021, 4, 7, '*')
        self.assertEqual(self.progress.call_args.kwargs['unit'], 'B')
        self.assertEqual(self.progress.call_args.kwargs['total'], 4)
        self.progress.return_value.__enter__.return_value.update.assert_called_once_with(4)

    def test_invalid_network_options_do_not_make_requests(self):
        for options in ({'timeout': None}, {'timeout': True}, {'timeout': 0},
                        {'timeout': (1, float('inf'))}, {'timeout': (1,)},
                        {'retries': -1}, {'retries': 6}, {'retries': True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                cd.download(2021, 4, 7, '*', **options)
        self.get.assert_not_called()

    def test_input_validation(self):
        for args in ((2021, 2, 30, '*'), (2021, 4, 7, '../*'),
                     ('2021', 4, 7, '*'), (2021, 4.0, 7, '*'),
                     (2021, 4, 7, 1), (9999, 1, 1, '*')):
            with self.subTest(args=args), self.assertRaises(ValueError):
                cd.download(*args)
        self.get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
