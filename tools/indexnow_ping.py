#!/usr/bin/env python3
"""Tell IndexNow which moonplan.day URLs changed after a production deploy.

Reads sitemap.xml (a sitemap index or a urlset, from a file or a URL) and POSTs
JSON to https://api.indexnow.org/indexnow:

    {"host", "key", "keyLocation", "urlList"}

`urlList` is every URL in the sitemap with --all, or only URLs whose lastmod
differs from the previous deploy (new URLs count as changed). Requests contain
at most 10,000 URLs. The key file is /<key>.txt at the host root.

Examples:
    python3 tools/indexnow_ping.py --all --sitemap dist/sitemap.xml --dry-run
    python3 tools/indexnow_ping.py --sitemap https://moonplan.day/sitemap.xml \\
        --previous previous/sitemap.xml --confirm-live
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = 'https://api.indexnow.org/indexnow'
BATCH = 10000
SM = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
KEY_RE = re.compile(r'[0-9a-fA-F]{8,128}\Z')
UA = 'moonplan-indexnow'


class FetchError(Exception):
    pass


def fetch(url, timeout=60, attempts=4, pause=time.sleep):
    """GET a URL. Connection errors and 5xx are retried; 404 is returned to the caller."""
    last = None
    for i in range(attempts):
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode('utf-8')
        except urllib.error.HTTPError as exc:
            last = FetchError(f'{url} returned HTTP {exc.code}')
            if exc.code in (500, 502, 503, 504) and i + 1 < attempts:
                pause(min(2 ** i, 8))
                continue
            raise last from exc
        except urllib.error.URLError as exc:
            last = FetchError(f'{url} failed: {exc.reason}')
            if i + 1 < attempts:
                pause(min(2 ** i, 8))
                continue
            raise last from exc
    raise last


def is_url(source):
    return source.startswith('https://') or source.startswith('http://')


def parse_sitemap(text):
    """Return ('index', [loc]) or ('urlset', {loc: lastmod})."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise SystemExit(f'sitemap XML is not well formed: {exc}') from exc
    if root.tag == SM + 'sitemapindex':
        locs = []
        for loc in root.findall(f'{SM}sitemap/{SM}loc'):
            if not loc.text or not loc.text.strip():
                raise SystemExit('sitemap index has an empty <loc>')
            value = loc.text.strip()
            if value in locs:
                raise SystemExit(f'duplicate sitemap: {value}')
            locs.append(value)
        return 'index', locs
    if root.tag == SM + 'urlset':
        found = {}
        for node in root.findall(f'{SM}url'):
            loc = node.find(f'{SM}loc')
            if loc is None or not loc.text or not loc.text.strip():
                raise SystemExit('sitemap url has an empty <loc>')
            value = loc.text.strip()
            if value in found:
                raise SystemExit(f'duplicate sitemap URL: {value}')
            lm = node.find(f'{SM}lastmod')
            found[value] = lm.text.strip() if lm is not None and lm.text else ''
        return 'urlset', found
    raise SystemExit(f'not a sitemap index or urlset: {root.tag}')


def load_sitemap(source, save_dir=None, seen=None):
    """Follow a sitemap index. Local indexes resolve children beside the file, not over the network."""
    seen = set() if seen is None else seen
    source = str(source)
    path = None
    if is_url(source):
        key = source
        text = fetch(source)
        filename = Path(urlsplit(source).path).name or 'sitemap.xml'
    else:
        path = Path(source)
        if path.is_dir():
            path = path / 'sitemap.xml'
        key = str(path.resolve())
        text = path.read_text(encoding='utf-8')
        filename = path.name
    if key in seen:
        raise SystemExit(f'sitemap cycle: {source}')
    seen.add(key)
    if save_dir is not None:
        dest = Path(save_dir)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / filename).write_text(text, encoding='utf-8')
    kind, data = parse_sitemap(text)
    if kind == 'urlset':
        return data
    urls = {}
    for loc in data:
        name = Path(urlsplit(loc).path).name
        if not name:
            raise SystemExit(f'sitemap loc has no file name: {loc}')
        child = loc if path is None else str(path.parent / name)
        part = load_sitemap(child, save_dir, seen)
        for url, lm in part.items():
            if url in urls and urls[url] != lm:
                raise SystemExit(f'conflicting lastmod for {url}')
            urls[url] = lm
    return urls


def changed_urls(current, previous):
    """URLs whose lastmod differs from the previous deploy, including URLs that are new."""
    return sorted(url for url, lm in current.items() if previous.get(url) != lm)


def batches(urls, size=BATCH):
    if not 1 <= size <= BATCH:
        raise ValueError(f'batch size must be from 1 to {BATCH}')
    return [urls[i:i + size] for i in range(0, len(urls), size)]


def origin_of(urls):
    origins = set()
    for url in urls:
        parts = urlsplit(url)
        if parts.username or parts.password or parts.port:
            raise SystemExit(f'sitemap URL must not include userinfo or a port: {url}')
        if parts.scheme not in ('https', 'http') or not parts.hostname:
            raise SystemExit(f'sitemap URL must be absolute HTTP(S): {url}')
        origins.add((parts.scheme, parts.hostname))
    if len(origins) != 1:
        raise SystemExit('sitemap URLs must share one origin, found ' + ', '.join(f'{s}://{h}' for s, h in sorted(origins)))
    return origins.pop()


def payload(host, key, key_location, urls):
    return {'host': host, 'key': key, 'keyLocation': key_location, 'urlList': list(urls)}


def load_key(path):
    path = Path(path)
    text = path.read_text(encoding='utf-8').strip()
    if KEY_RE.fullmatch(text) is None:
        raise SystemExit(f'{path} must contain only an IndexNow key (8-128 hex characters)')
    if path.stem.lower() != text.lower():
        raise SystemExit(f'{path.name} must be named <key>.txt')
    return text


def default_key_file():
    found = []
    for path in sorted(ROOT.glob('*.txt')):
        if re.fullmatch(r'[0-9a-f]{32}', path.stem) and path.read_text(encoding='utf-8').strip() == path.stem:
            found.append(path)
    if len(found) != 1:
        raise SystemExit('expected exactly one <32 hex>.txt IndexNow key at the project root; pass --key-file')
    return found[0]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def post_json(url, body, timeout=60):
    data = json.dumps(body).encode('utf-8')
    req = urllib.request.Request(url, data=data, method='POST', headers={
        'Content-Type': 'application/json; charset=utf-8',
        'User-Agent': UA,
    })
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode('utf-8', 'replace')


def confirm_live(key_location, key, attempts=6, pause=time.sleep):
    last = 'no response'
    for i in range(attempts):
        try:
            if fetch(key_location).strip() == key:
                return
            last = 'key file contents do not match the key'
        except FetchError as exc:
            last = str(exc)
        if i + 1 < attempts:
            pause(min(5 * (i + 1), 20))
    raise SystemExit(f'IndexNow key is not published at {key_location}: {last}')


def submit(endpoint, bodies, attempts=4, pause=time.sleep, timeout=60):
    """POST each body. 200 and 202 are success. 429 and 5xx are retried."""
    statuses = []
    for body in bodies:
        last = ''
        for attempt in range(attempts):
            status, text = post_json(endpoint, body, timeout=timeout)
            if status in (200, 202):
                statuses.append(status)
                break
            last = text.strip().replace('\n', ' ')[:300]
            if status in (429, 500, 502, 503, 504) and attempt + 1 < attempts:
                pause(2 ** attempt)
                continue
            raise SystemExit(f'IndexNow rejected {len(body["urlList"])} URLs with HTTP {status}: {last}')
    return statuses


def parse_args(argv):
    parser = argparse.ArgumentParser(description='Submit moonplan.day URLs to IndexNow.')
    parser.add_argument('--sitemap', required=True, help='sitemap.xml path, directory, or URL. An index is followed.')
    parser.add_argument('--previous', help='previous deploy sitemap.xml path or directory')
    parser.add_argument('--all', action='store_true', help='submit every URL in the sitemap')
    parser.add_argument('--key-file', help='<key>.txt (default: the key file at the project root)')
    parser.add_argument('--save-dir', help='write the sitemap files that were read')
    parser.add_argument('--dry-run', action='store_true', help='print the JSON bodies and do not POST')
    parser.add_argument('--confirm-live', action='store_true', help='require keyLocation to publish the key before posting')
    parser.add_argument('--batch-size', type=int, default=BATCH)
    parser.add_argument('--endpoint', default=ENDPOINT)
    parser.add_argument('--attempts', type=int, default=4)
    args = parser.parse_args(argv)
    if args.batch_size < 1 or args.batch_size > BATCH:
        parser.error(f'--batch-size must be from 1 to {BATCH}')
    if args.attempts < 1:
        parser.error('--attempts must be at least 1')
    if not args.all and not args.previous:
        parser.error('pass --previous (lastmod diff) or --all')
    return args


def select_urls(args, current):
    if not current:
        raise SystemExit('sitemap has no URLs')
    scheme, host = origin_of(current)
    urls = sorted(current) if args.all else changed_urls(current, load_sitemap(args.previous))
    return scheme, host, urls


def main(argv=None):
    args = parse_args(argv)
    key = load_key(args.key_file or default_key_file())
    save = Path(args.save_dir) if args.save_dir else None
    current = load_sitemap(args.sitemap, save)
    scheme, host, urls = select_urls(args, current)
    key_location = f'{scheme}://{host}/{key}.txt'
    # The key file ships in the same deploy as the sitemap. Wait until it is
    # visible, then read the sitemap again so the list is from that deploy.
    if args.confirm_live and not args.dry_run:
        confirm_live(key_location, key)
        current = load_sitemap(args.sitemap, save)
        scheme, host, urls = select_urls(args, current)
        key_location = f'{scheme}://{host}/{key}.txt'
    print(f'IndexNow: {len(current)} sitemap URLs, {len(urls)} to submit, host {host}')
    if not urls:
        return 0
    bodies = [payload(host, key, key_location, chunk) for chunk in batches(urls, args.batch_size)]
    if args.dry_run:
        for body in bodies:
            print(json.dumps(body))
        return 0
    statuses = submit(args.endpoint, bodies, attempts=args.attempts)
    for i, (body, status) in enumerate(zip(bodies, statuses), 1):
        print(f'batch {i}/{len(bodies)}: {len(body["urlList"])} URLs -> HTTP {status}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
