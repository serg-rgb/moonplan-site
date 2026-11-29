#!/usr/bin/env python3
"""Build plain HTML. No dependencies, accounts, API keys or paid services."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
from urllib.parse import urlsplit
from xml.sax.saxutils import escape

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from render import landing, legal_page, support, root_page
import articles
import author
import news
import today

parser=argparse.ArgumentParser()
parser.add_argument('--url', help='Public origin and optional project path, without trailing slash')
parser.add_argument('--preview',action='store_true',help='Add noindex and exclude preview from sitemap')
parser.add_argument('--output',default='dist')
args=parser.parse_args()
cfg=json.loads((ROOT/'site.json').read_text())
cfg['url']=(args.url or cfg['url']).rstrip('/')
parsed=urlsplit(cfg['url'])
if parsed.scheme not in ('https','http') or parsed.query or parsed.fragment:
    parser.error('--url must be an HTTP(S) URL without query or fragment')
cfg['base']=parsed.path.rstrip('/')
cfg['noindex']=args.preview
out=ROOT/args.output
if out.resolve()==ROOT or ROOT not in out.resolve().parents:
    parser.error('output must be a subdirectory of the landing project')
# Remove only an earlier build directory created by this tool.
if out.exists():
    if not (out/'.moonplan-build').exists(): parser.error('Refusing to replace an unmarked directory')
    shutil.rmtree(out)
out.mkdir(parents=True)
(out/'.moonplan-build').write_text('Generated output\n')
shutil.copytree(ROOT/'assets',out/'assets',ignore=shutil.ignore_patterns('*.png.orig','*.ttf'))
hashed=hashlib.sha256()
for rel in ('assets/site.css','assets/responsive.css','assets/site.js','assets/space/space.js','assets/space.css','assets/article.css','assets/today.css'):
    hashed.update((ROOT/rel).read_bytes())
cfg['assetVersion']=hashed.hexdigest()[:10]
(out/'.nojekyll').touch()
# (absolute url, lastmod). Legal pages keep the date in site.json; pages rebuilt for this release use that release date.
legal_date=cfg.get('updated','2026-11-12')
release='2026-11-29'
pages=[(cfg['url']+'/',release)]
cfg['hubs']=articles.hubs(ROOT,cfg['languages'])
contents={l:json.loads((ROOT/'content'/f'{l}.json').read_text()) for l in cfg['languages']}
for lang in cfg['languages']:
    c=contents[lang]
    legal=json.loads((ROOT/'legal'/f'{lang}.json').read_text())
    target=out/lang; target.mkdir()
    (target/'index.html').write_text(landing(lang,c,cfg))
    (target/'support.html').write_text(support(lang,c,cfg))
    for kind in ('privacy','terms','publisher'):
        (target/f'{kind}.html').write_text(legal_page(lang,c,legal,cfg,kind))
    pages.append((cfg['url']+f'/{lang}/',release))
    pages.append((cfg['url']+f'/{lang}/support.html',legal_date))
    pages.extend((cfg['url']+f'/{lang}/{kind}.html',legal_date) for kind in ('privacy','terms','publisher'))
pages.extend(author.build(ROOT,out,cfg,contents))
article_urls=articles.build(ROOT,out,cfg,contents)
news_urls=news.build(ROOT,out,cfg,contents)
today_urls=today.build(ROOT,out,cfg,contents)
c=contents['en']
(out/'index.html').write_text(root_page(c,cfg))
(out/'404.html').write_text(root_page(c,cfg,error=True))
(out/'robots.txt').write_text('User-agent: *\nAllow: /\n'+('' if args.preview else f'Sitemap: {cfg["url"]}/sitemap.xml\n'))

def urlset(entries):
    body=''.join(f'<url><loc>{escape(u)}</loc><lastmod>{lm}</lastmod></url>' for u,lm in entries)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+body+'</urlset>\n'

groups=[('sitemap-pages.xml',pages),('sitemap-articles.xml',article_urls),('sitemap-news.xml',news_urls),('sitemap-today.xml',today_urls)]
if args.preview:
    groups=[(name,[]) for name,_ in groups]
index=[]
for name, entries in groups:
    (out/name).write_text(urlset(entries))
    last=max((lm for _,lm in entries), default=release)
    index.append((cfg['url']+'/'+name, last))
index_xml=('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           +('' if args.preview else ''.join(f'<sitemap><loc>{escape(u)}</loc><lastmod>{lm}</lastmod></sitemap>' for u,lm in index))
           +'</sitemapindex>\n')
(out/'sitemap.xml').write_text(index_xml)
if not cfg['base'] and not args.preview:
    (out/'CNAME').write_text(parsed.hostname+'\n')
print(f'Built {len(list(out.rglob("*.html")))} pages → {out}')
print(f'URL: {cfg["url"]}; indexing: {not args.preview}')
