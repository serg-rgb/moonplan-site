#!/usr/bin/env python3
"""Tests for tools/indexnow_ping.py. No network beyond a local server."""
import io
import json
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import indexnow_ping as ping

KEY = '849762a9cd00eb6d4c42531839b8cccd'
SM = 'http://www.sitemaps.org/schemas/sitemap/0.9'


def urlset(rows):
    body = ''.join(f'<url><loc>{u}</loc><lastmod>{lm}</lastmod></url>' for u, lm in rows)
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="{SM}">{body}</urlset>'


def index(names):
    body = ''.join(f'<sitemap><loc>https://moonplan.day/{name}</loc></sitemap>' for name in names)
    return f'<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="{SM}">{body}</sitemapindex>'


class DiffTests(unittest.TestCase):
    def test_lastmod_diff_keeps_new_and_changed_urls_in_every_locale(self):
        current = {
            'https://moonplan.day/en/': '2026-11-29',
            'https://moonplan.day/pt-br/': '2026-11-30',
            'https://moonplan.day/pt-br/today/': '2026-11-30',
            'https://moonplan.day/ja/news/': '2026-11-01',
        }
        previous = {
            'https://moonplan.day/en/': '2026-11-29',
            'https://moonplan.day/pt-br/': '2026-11-12',
            'https://moonplan.day/ja/news/': '2026-11-01',
            'https://moonplan.day/de/gone/': '2026-10-01',
        }
        self.assertEqual(ping.changed_urls(current, previous), [
            'https://moonplan.day/pt-br/',
            'https://moonplan.day/pt-br/today/',
        ])

    def test_batches_never_exceed_10000(self):
        urls = [f'https://moonplan.day/p/{i}' for i in range(10001)]
        chunks = ping.batches(urls, 10000)
        self.assertEqual([len(c) for c in chunks], [10000, 1])
        self.assertEqual(sum(len(c) for c in chunks), 10001)
        with self.assertRaises(ValueError):
            ping.batches(urls, 10001)

    def test_payload_shape(self):
        body = ping.payload('moonplan.day', KEY, f'https://moonplan.day/{KEY}.txt', ['https://moonplan.day/pt-br/'])
        self.assertEqual(set(body), {'host', 'key', 'keyLocation', 'urlList'})
        self.assertEqual(body['host'], 'moonplan.day')
        self.assertEqual(body['keyLocation'], f'https://moonplan.day/{KEY}.txt')
        self.assertIn('/pt-br/', body['urlList'][0])

    def test_local_index_does_not_fetch_child_locs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'sitemap-pages.xml').write_text(urlset([
                ('https://moonplan.day/en/', '2026-11-29'),
                ('https://moonplan.day/pt-br/', '2026-11-29'),
            ]), encoding='utf-8')
            (root / 'sitemap.xml').write_text(index(['sitemap-pages.xml']), encoding='utf-8')
            # Child <loc> values are absolute production URLs. A local previous
            # deploy must be read from disk; fetching them would see the new site.
            original = ping.fetch
            def fail(url, timeout=60):
                raise AssertionError(f'unexpected fetch of {url}')
            ping.fetch = fail
            try:
                got = ping.load_sitemap(root)
            finally:
                ping.fetch = original
            self.assertEqual(got['https://moonplan.day/pt-br/'], '2026-11-29')
            self.assertEqual(len(got), 2)

    def test_rejects_mixed_hosts(self):
        with self.assertRaises(SystemExit):
            ping.origin_of(['https://moonplan.day/en/', 'https://example.com/en/'])


class SubmitTests(unittest.TestCase):
    def setUp(self):
        self.posts = []
        self.codes = [200]

        class Handler(BaseHTTPRequestHandler):
            def do_POST(handler):
                length = int(handler.headers.get('Content-Length', '0'))
                raw = handler.rfile.read(length)
                self.posts.append((handler.path, handler.headers.get('Content-Type'), json.loads(raw.decode())))
                code = self.codes.pop(0) if self.codes else 200
                handler.send_response(code)
                handler.end_headers()

            def do_GET(handler):
                handler.send_response(200)
                handler.end_headers()
                handler.wfile.write(KEY.encode())

            def log_message(self, fmt, *args):
                return

        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f'http://127.0.0.1:{self.httpd.server_address[1]}'

    def tearDown(self):
        self.httpd.shutdown()
        self.thread.join(timeout=5)
        self.httpd.server_close()

    def test_posts_json_in_batches_and_accepts_200_and_202(self):
        self.codes[:] = [202, 200]
        urls = [f'https://moonplan.day/{i}' for i in range(3)]
        bodies = [ping.payload('moonplan.day', KEY, f'https://moonplan.day/{KEY}.txt', chunk)
                  for chunk in ping.batches(urls, 2)]
        statuses = ping.submit(self.base + '/indexnow', bodies, pause=lambda _s: None)
        self.assertEqual(statuses, [202, 200])
        self.assertEqual(len(self.posts), 2)
        path, content_type, body = self.posts[0]
        self.assertEqual(path, '/indexnow')
        self.assertIn('application/json', content_type)
        self.assertEqual(len(body['urlList']), 2)
        self.assertEqual(len(self.posts[1][2]['urlList']), 1)

    def test_403_fails_without_retry(self):
        self.codes[:] = [403, 200]
        body = ping.payload('moonplan.day', KEY, f'https://moonplan.day/{KEY}.txt', ['https://moonplan.day/en/'])
        with self.assertRaises(SystemExit):
            ping.submit(self.base + '/indexnow', [body], pause=lambda _s: None)
        self.assertEqual(len(self.posts), 1)

    def test_cli_diff_is_dry_run_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key = root / f'{KEY}.txt'
            key.write_text(KEY + '\n', encoding='utf-8')
            current = root / 'current'
            previous = root / 'previous'
            current.mkdir()
            previous.mkdir()
            rows = [
                ('https://moonplan.day/en/', '2026-11-29'),
                ('https://moonplan.day/pt-br/today/', '2026-11-30'),
            ]
            (current / 'sitemap.xml').write_text(urlset(rows), encoding='utf-8')
            (previous / 'sitemap.xml').write_text(urlset([
                ('https://moonplan.day/en/', '2026-11-29'),
                ('https://moonplan.day/pt-br/today/', '2026-11-29'),
            ]), encoding='utf-8')
            saved = root / 'saved'
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = ping.main([
                    '--sitemap', str(current / 'sitemap.xml'),
                    '--previous', str(previous),
                    '--key-file', str(key),
                    '--save-dir', str(saved),
                    '--dry-run',
                ])
            self.assertEqual(rc, 0)
            text = saved.joinpath('sitemap.xml').read_text(encoding='utf-8')
            self.assertIn('https://moonplan.day/pt-br/today/', text)
            body = json.loads([line for line in buf.getvalue().splitlines() if line.startswith('{')][-1])
            self.assertEqual(body['urlList'], ['https://moonplan.day/pt-br/today/'])
            self.assertEqual(body['host'], 'moonplan.day')
            self.assertNotIn('https://moonplan.day/en/', body['urlList'])


class KeyTests(unittest.TestCase):
    def test_key_file_must_match_its_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f'{KEY}.txt'
            path.write_text(KEY + '\n', encoding='utf-8')
            self.assertEqual(ping.load_key(path), KEY)
            path.write_text('not-the-key\n', encoding='utf-8')
            with self.assertRaises(SystemExit):
                ping.load_key(path)


if __name__ == '__main__':
    unittest.main()
