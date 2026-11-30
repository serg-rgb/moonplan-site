#!/usr/bin/env python3
"""Check a build directory: IndexNow key file, sitemap XML, and hreflang copied from each page.

    python3 tools/check_sitemap.py verification/indexnow-dist

Exits 0 when every sitemap URL's xhtml:link set matches the <head> alternates
on that page, clusters agree with each other, and the key file is the key.
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

SM = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
XHTML = '{http://www.w3.org/1999/xhtml}'
ALT = re.compile(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">')
DATE = re.compile(r'\d{4}-\d{2}-\d{2}\Z')


def page_file(out, url):
    path = urlsplit(url).path
    rel = path.strip('/')
    dest = out / 'index.html' if rel == '' else out / rel
    if path.endswith('/') or dest.is_dir():
        dest = (out / rel / 'index.html') if rel else out / 'index.html'
    return dest


def load(path):
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise SystemExit(f'{path}: {exc}') from exc
    return root


def main(argv):
    if len(argv) != 2:
        raise SystemExit('usage: tools/check_sitemap.py BUILD_DIR')
    out = Path(argv[1])
    keys = [p for p in sorted(out.glob('*.txt')) if re.fullmatch(r'[0-9a-f]{32}', p.stem)]
    if len(keys) != 1:
        raise SystemExit(f'expected one /<32-hex>.txt key file in {out}, found {len(keys)}')
    raw = keys[0].read_bytes()
    if raw not in (keys[0].stem.encode(), keys[0].stem.encode() + b'\n'):
        raise SystemExit(f'{keys[0].name} must contain only the key')
    index = load(out / 'sitemap.xml')
    if index.tag != SM + 'sitemapindex':
        raise SystemExit('sitemap.xml is not a sitemap index')
    children = []
    for loc in index.findall(f'{SM}sitemap/{SM}loc'):
        name = Path(urlsplit(loc.text.strip()).path).name
        children.append(name)
        text = (out / name).read_text(encoding='utf-8')
        if 'xmlns:xhtml="http://www.w3.org/1999/xhtml"' not in text:
            raise SystemExit(f'{name} is missing the xhtml namespace')
        child = ET.fromstring(text)
        if child.tag != SM + 'urlset':
            raise SystemExit(f'{name} is not a urlset')
    pages = {}
    for name in children:
        root = load(out / name)
        for node in root.findall(f'{SM}url'):
            loc = node.find(f'{SM}loc').text.strip()
            lm = node.find(f'{SM}lastmod')
            if lm is None or DATE.fullmatch(lm.text.strip()) is None:
                raise SystemExit(f'{loc} lastmod must be YYYY-MM-DD')
            links = []
            for link in list(node):
                if link.tag == XHTML + 'link':
                    if link.get('rel') != 'alternate' or not link.get('hreflang') or not link.get('href'):
                        raise SystemExit(f'{loc} has a malformed xhtml:link')
                    links.append((link.get('hreflang'), link.get('href')))
            if not links:
                raise SystemExit(f'{loc} has no hreflang alternates')
            page = page_file(out, loc)
            if not page.is_file():
                raise SystemExit(f'{loc} has no page file {page}')
            html = page.read_text(encoding='utf-8').split('</head>', 1)[0]
            html_links = ALT.findall(html)
            if links != html_links:
                raise SystemExit(f'{loc} sitemap hreflang does not match the page head')
            pages[loc] = links
    if not pages:
        raise SystemExit('sitemap has no URLs')
    pt = [loc for loc in pages if '/pt-br/' in loc]
    if not pt:
        raise SystemExit('sitemap has no pt-br URLs')
    for loc in pt:
        own = [tag for tag, href in pages[loc] if href == loc]
        if own != ['pt-BR']:
            raise SystemExit(f'{loc} must list itself as hreflang pt-BR, found {own}')
    # Every alternate points at a sitemap URL, and that URL publishes the same set.
    for loc, links in pages.items():
        cluster = links
        for tag, href in links:
            if href not in pages:
                raise SystemExit(f'{loc} hreflang {tag} points outside the sitemap: {href}')
            if pages[href] != cluster:
                raise SystemExit(f'{loc} and {href} disagree on hreflang alternates')
    print(f'{keys[0].name}: key file ok')
    print(f'sitemap URLs: {len(pages)} across {len(children)} files ({", ".join(children)})')
    print(f'pt-br URLs: {len(pt)}; hreflang matches every page head')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
