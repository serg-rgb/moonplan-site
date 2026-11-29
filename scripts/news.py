"""Moon news.

Source: news/{slug}/{lang}.md (front matter + a short original summary). One folder per story.
Output:
  /{lang}/news/                         feed of the current stories (paginated)
  /{lang}/news/page/{n}/                later feed pages, each with its own canonical
  /{lang}/news/{year}/{month}/{slug}.html
  /{lang}/news/{year}/                  year archive
  /{lang}/news/{year}/{month}/          month archive (paginated)
  /{lang}/news/feed.xml                 RSS

The home page and the feed show a story only while it is among the newest FEED_KEEP
and not older than FEED_DAYS on the UTC build date. After that it stays at its own
URL, in the year and month archives, in the sitemap and in the RSS feed. Nothing is noindex.
"""
import json
from datetime import date, datetime, timezone
from email.utils import format_datetime
from html import escape as e
from pathlib import Path
from xml.sax.saxutils import escape as x

from markdown import ArticleError, convert, front_matter

ROOT = Path(__file__).resolve().parent.parent
FEED_KEEP = 10
FEED_DAYS = 90
HOME_COUNT = 4
PAGE_SIZE = 10
REQUIRED = ('slug', 'date', 'title', 'description', 'source', 'sourceUrl', 'image', 'author')

MONTHS = {
    'en': 'January February March April May June July August September October November December',
    'de': 'Januar Februar März April Mai Juni Juli August September Oktober November Dezember',
    'es': 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre',
    'fr': 'janvier février mars avril mai juin juillet août septembre octobre novembre décembre',
    'it': 'gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre',
    'pt-br': 'janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro',
    'ru': 'января февраля марта апреля мая июня июля августа сентября октября ноября декабря',
}
MONTHS_TITLE = {  # nominative, for archive headings
    'en': MONTHS['en'], 'de': MONTHS['de'],
    'es': 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre',
    'fr': 'janvier février mars avril mai juin juillet août septembre octobre novembre décembre',
    'it': 'gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre',
    'pt-br': 'janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro',
    'ru': 'январь февраль март апрель май июнь июль август сентябрь октябрь ноябрь декабрь',
}
FORMATS = {
    'en': '{d} {m} {y}', 'de': '{d}. {m} {y}', 'es': '{d} de {m} de {y}', 'fr': '{d} {m} {y}',
    'it': '{d} {m} {y}', 'pt-br': '{d} de {m} de {y}', 'ru': '{d} {m} {y}',
}
_cache = {}

def format_date(iso, lang):
    y, m, d = (int(x) for x in iso[:10].split('-'))
    if lang == 'ja':
        return f'{y}年{m}月{d}日'
    return FORMATS[lang].format(d=d, m=MONTHS[lang].split()[m - 1], y=y)

def month_name(month, lang, title=False):
    if lang == 'ja':
        return f'{month}月'
    src = MONTHS_TITLE if title else MONTHS
    return src[lang].split()[month - 1]

def load():
    """All news records: {slug, lang, meta, body}. Any problem is a build error."""
    if 'items' in _cache:
        return _cache['items']
    from render import LANGS
    found = []
    root = ROOT / 'news'
    files = sorted(root.glob('*/*.md')) if root.is_dir() else []
    for md in files:
        lang = md.stem
        if lang not in LANGS:
            raise ArticleError(f'{md}: unknown language file name')
        try:
            meta, body = front_matter(md.read_text(encoding='utf-8'))
            for k in REQUIRED:
                if not meta.get(k):
                    raise ArticleError(f'missing "{k}"')
            if meta['slug'] != md.parent.name:
                raise ArticleError('slug differs from folder name')
            date.fromisoformat(meta['date'])
            if meta.get('updated'):
                date.fromisoformat(meta['updated'])
            if not meta['sourceUrl'].startswith('https://'):
                raise ArticleError('sourceUrl must be https')
            if not (ROOT / 'assets' / 'news' / f'{meta["image"]}.webp').exists():
                raise ArticleError(f'image {meta["image"]}.webp not found')
            meta.setdefault('updated', meta['date'])
            meta.setdefault('related', [])
            meta.setdefault('credit', 'NASA')
            meta.setdefault('imageAlt', meta['title'])
        except (ArticleError, ValueError) as err:
            raise ArticleError(f'{md}: {err}') from None
        found.append(dict(slug=meta['slug'], lang=lang, meta=meta, body=body))
    _cache['items'] = found
    return found

def select_feed(records, today, keep=FEED_KEEP, days=FEED_DAYS):
    """Newest `keep` stories that are not older than `days`. Future dates stay eligible."""
    ordered = sorted(records, key=lambda r: (r['meta']['date'], r['slug']), reverse=True)
    feed = []
    for i, rec in enumerate(ordered):
        age = (today - date.fromisoformat(rec['meta']['date'])).days
        if i < keep and age <= days:
            feed.append(rec)
    return feed

def _parts(iso):
    y, m, _ = iso.split('-')
    return y, m

def story_path(rec):
    y, m = _parts(rec['meta']['date'])
    return f'news/{y}/{m}/{rec["slug"]}.html'

def story_url(cfg, lang, rec):
    return f'{cfg["url"]}/{lang}/{story_path(rec)}'

def news_section(lang, c, cfg):
    """Four current stories on the home page, linking to their own pages."""
    from articles import image_size
    today = datetime.now(timezone.utc).date()
    mine = [r for r in load() if r['lang'] == lang]
    cards = ''
    base = cfg['base']
    for rec in select_feed(mine, today)[:HOME_COUNT]:
        m = rec['meta']
        w, h = image_size(ROOT / 'assets' / 'news' / f'{m["image"]}.webp')
        href = f'{base}/{lang}/{story_path(rec)}'
        cards += (f'<li><a href="{e(href, quote=True)}">'
                  f'<figure><img src="{base}/assets/news/{m["image"]}.webp" alt="{e(m["imageAlt"], quote=True)}" width="{w}" height="{h}" loading="lazy" decoding="async">'
                  f'<figcaption>{e(m["credit"])}</figcaption></figure>'
                  f'<span class="meta">{e(m["source"])} <time datetime="{m["date"]}">{e(format_date(m["date"], lang))}</time></span>'
                  f'<h3>{e(m["title"])}</h3><p>{e(m["description"])}</p><span class="go">{e(c["newsRead"])}</span></a></li>')
    more = f'<p class="news-more"><a class="go" href="{base}/{lang}/news/">{e(c["newsHub"])} →</a></p>'
    return (f'<section class="news wrap" id="news" aria-labelledby="news-title"><p class="eyebrow">{e(c["newsEyebrow"])}</p>'
            f'<h2 id="news-title">{e(c["newsTitle"])}</h2><p class="note">{e(c["newsNote"])}</p><ul class="feed">{cards}</ul>{more}</section>')

def _alts(cfg, pairs):
    from render import tag
    xdef = next((u for l, u in pairs if l == 'en'), pairs[0][1])
    return ''.join(f'<link rel="alternate" hreflang="{tag(l)}" href="{u}">' for l, u in pairs) + f'<link rel="alternate" hreflang="x-default" href="{xdef}">'

def _crumbs(c, cfg, lang, tail):
    """tail: list of (label, href or None)."""
    base = cfg['base']
    items = [(c['breadcrumbHome'], f'{base}/{lang}/'), (c['newsHub'], f'{base}/{lang}/news/' if tail else None)]
    items.extend(tail)
    li = ''.join(f'<li><a href="{u}">{e(t)}</a></li>' if u else f'<li aria-current="page">{e(t)}</li>' for t, u in items)
    nav = f'<nav class="crumbs" aria-label="{e(c["breadcrumbLabel"], quote=True)}"><ol>{li}</ol></nav>'
    ld_items = []
    for i, (t, u) in enumerate(items):
        node = {'@type': 'ListItem', 'position': i + 1, 'name': t}
        if u:
            node['item'] = u if u.startswith('http') else cfg['url'] + u[len(base):]
        ld_items.append(node)
    return nav, ld_items

def _pager(c, pages, index, href_of):
    if len(pages) < 2:
        return ''
    bits = []
    for n in range(len(pages)):
        if n == index:
            bits.append(f'<li><span aria-current="page">{n + 1}</span></li>')
        else:
            bits.append(f'<li><a href="{e(href_of(n), quote=True)}">{n + 1}</a></li>')
    label = e(c['newsPage'])
    return f'<nav class="pager" aria-label="{label}"><ol>{"".join(bits)}</ol></nav>'

def _head_links(pages, index, href_abs):
    links = ''
    if index > 0:
        links += f'<link rel="prev" href="{href_abs(index - 1)}">'
    if index + 1 < len(pages):
        links += f'<link rel="next" href="{href_abs(index + 1)}">'
    return links

def _list(recs, lang, cfg, c):
    base = cfg['base']
    items = []
    for rec in recs:
        m = rec['meta']
        href = f'{base}/{lang}/{story_path(rec)}'
        items.append(f'<li><a href="{e(href, quote=True)}"><span class="meta">{e(m["source"])} · '
                     f'<time datetime="{m["date"]}">{e(format_date(m["date"], lang))}</time></span>'
                     f'<h2>{e(m["title"])}</h2><p>{e(m["description"])}</p></a></li>')
    if not items:
        return f'<p class="intro">{e(c["newsEmpty"])}</p>'
    return f'<ul class="article-list">{"".join(items)}</ul>'

def _collection(name, intro, url, lang, recs, cfg):
    from render import tag
    return {
        '@type': 'CollectionPage', 'name': name, 'description': intro, 'url': url, 'inLanguage': tag(lang),
        'isPartOf': {'@id': cfg['url'] + '/#website'},
        'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(recs), 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': r['meta']['title'], 'url': story_url(cfg, lang, r)}
            for i, r in enumerate(recs)]},
    }

def _shell(lang, c, cfg, page, title, description, alts, body, ld, extra_head=''):
    from banner import banner, stylesheet as banner_css
    from render import footer, head, header
    from schema import json_ld
    base = cfg['base']
    top = head(lang, c, cfg, page, title=title, description=description, noindex=cfg['noindex'], alts=alts, og='website')
    top = top.replace('</head>', f'<link rel="stylesheet" href="{base}/assets/article.css">{banner_css(cfg)}{extra_head}{json_ld(ld)}</head>', 1)
    return top + header(lang, c, cfg, page) + body + footer(lang, c, cfg, page)

def _years(recs):
    return sorted({_parts(r['meta']['date'])[0] for r in recs}, reverse=True)

def _year_links(c, cfg, lang, recs):
    base = cfg['base']
    links = ''.join(f'<li><a href="{base}/{lang}/news/{y}/">{y}</a></li>' for y in _years(recs))
    return f'<nav class="archive-years" aria-label="{e(c["newsArchive"], quote=True)}"><p class="eyebrow">{e(c["newsArchive"])}</p><ul>{links}</ul></nav>'

def build(root, out, cfg, contents):
    """Writes news pages. Returns [(absolute url, lastmod YYYY-MM-DD)]."""
    from render import LANGS
    from schema import json_ld, person, publisher
    today = datetime.now(timezone.utc).date()
    recs = load()
    urls = []
    by_lang = {l: sorted([r for r in recs if r['lang'] == l], key=lambda r: (r['meta']['date'], r['slug']), reverse=True) for l in LANGS}
    slug_langs = {}
    for r in recs:
        slug_langs.setdefault(r['slug'], []).append(r['lang'])

    def pages_of(seq):
        size = PAGE_SIZE
        return [seq[i:i + size] for i in range(0, len(seq), size)] or [[]]

    for lang in LANGS:
        mine = by_lang[lang]
        if not mine:
            continue
        c = contents[lang]
        base = cfg['base']
        feed = select_feed(mine, today)
        feed_pages = pages_of(feed)
        # hreflang for feed page n: languages that have that page
        def feed_pairs(n):
            pairs = []
            for l in LANGS:
                fp = pages_of(select_feed(by_lang[l], today))
                if n < len(fp) and by_lang[l]:
                    path = 'news/' if n == 0 else f'news/page/{n + 1}/'
                    pairs.append((l, f'{cfg["url"]}/{l}/{path}'))
            return pairs

        for n, chunk in enumerate(feed_pages):
            path = 'news/' if n == 0 else f'news/page/{n + 1}/'
            url = f'{cfg["url"]}/{lang}/{path}'
            title = c['newsTitle'] if n == 0 else f'{c["newsTitle"]} · {c["newsPage"]} {n + 1}'
            nav, crumbs = _crumbs(c, cfg, lang, [] if n == 0 else [(f'{c["newsPage"]} {n + 1}', None)])
            intro = c['newsNote']
            ld = {'@context': 'https://schema.org', '@graph': [
                _collection(title, intro, url, lang, chunk, cfg),
                {'@type': 'BreadcrumbList', 'itemListElement': crumbs},
            ]}
            rss = f'<link rel="alternate" type="application/rss+xml" title="{e(c["newsRss"], quote=True)}" href="{cfg["url"]}/{lang}/news/feed.xml">'
            href = lambda i, lang=lang: f'{base}/{lang}/news/' if i == 0 else f'{base}/{lang}/news/page/{i + 1}/'
            href_abs = lambda i, lang=lang: f'{cfg["url"]}/{lang}/news/' if i == 0 else f'{cfg["url"]}/{lang}/news/page/{i + 1}/'
            body = (f'<main id="main" class="article-page wrap">{nav}<header class="article-head"><p class="eyebrow">{e(c["newsEyebrow"])}</p>'
                    f'<h1>{e(c["newsHubH1"])}</h1><p class="intro">{e(intro)}</p></header>'
                    f'{_year_links(c, cfg, lang, mine)}{_list(chunk, lang, cfg, c)}{_pager(c, feed_pages, n, href)}'
                    f'<p class="news-rss"><a href="{base}/{lang}/news/feed.xml">{e(c["newsRss"])}</a></p>'
                    f'{__import__("banner").banner(c, cfg, lang, "news")}</main>')
            html = _shell(lang, c, cfg, path, title=title, description=c['newsDescription'], alts=_alts(cfg, feed_pairs(n)),
                          body=body, ld=ld, extra_head=rss + _head_links(feed_pages, n, href_abs))
            dest = out / lang / 'news' if n == 0 else out / lang / 'news' / 'page' / str(n + 1)
            dest.mkdir(parents=True, exist_ok=True)
            (dest / 'index.html').write_text(html, encoding='utf-8')
            last = max(r['meta']['updated'] for r in mine)
            urls.append((url, last))

        # year and month archives (every story, including ones still on the feed)
        years = {}
        for rec in mine:
            y, m = _parts(rec['meta']['date'])
            years.setdefault(y, {}).setdefault(m, []).append(rec)
        for y, months in years.items():
            yrecs = [r for m in months.values() for r in m]
            yrecs.sort(key=lambda r: (r['meta']['date'], r['slug']), reverse=True)
            path = f'news/{y}/'
            url = f'{cfg["url"]}/{lang}/{path}'
            label = y
            nav, crumbs = _crumbs(c, cfg, lang, [(label, None)])
            blocks = []
            for m in sorted(months, reverse=True):
                mlabel = f'{month_name(int(m), lang, title=True)} {y}' if lang != 'ja' else f'{y}年{int(m)}月'
                mhref = f'{base}/{lang}/news/{y}/{m}/'
                blocks.append(f'<section class="archive-month"><h2><a href="{mhref}">{e(mlabel)}</a></h2>{_list(months[m], lang, cfg, c)}</section>')
            title = f'{c["newsArchive"]} {y}'
            desc = c['newsArchiveIntro'].replace('{year}', y)
            pairs = []
            for l in LANGS:
                if any(_parts(r['meta']['date'])[0] == y for r in by_lang[l]):
                    pairs.append((l, f'{cfg["url"]}/{l}/news/{y}/'))
            ld = {'@context': 'https://schema.org', '@graph': [
                _collection(title, desc, url, lang, yrecs, cfg),
                {'@type': 'BreadcrumbList', 'itemListElement': crumbs},
            ]}
            body = (f'<main id="main" class="article-page wrap">{nav}<header class="article-head"><p class="eyebrow">{e(c["newsArchive"])}</p>'
                    f'<h1>{e(title)}</h1><p class="intro">{e(desc)}</p></header>{"".join(blocks)}'
                    f'{__import__("banner").banner(c, cfg, lang, "news")}</main>')
            html = _shell(lang, c, cfg, path, title=title, description=desc, alts=_alts(cfg, pairs), body=body, ld=ld)
            dest = out / lang / 'news' / y
            dest.mkdir(parents=True, exist_ok=True)
            (dest / 'index.html').write_text(html, encoding='utf-8')
            urls.append((url, max(r['meta']['updated'] for r in yrecs)))

            for m, mrecs in months.items():
                mrecs = sorted(mrecs, key=lambda r: (r['meta']['date'], r['slug']), reverse=True)
                mpages = pages_of(mrecs)
                mlabel = f'{month_name(int(m), lang, title=True)} {y}' if lang != 'ja' else f'{y}年{int(m)}月'
                def month_pairs(n, y=y, m=m):
                    pairs = []
                    for l in LANGS:
                        group = [r for r in by_lang[l] if _parts(r['meta']['date']) == (y, m)]
                        gp = pages_of(group)
                        if n < len(gp) and group:
                            path_l = f'news/{y}/{m}/' if n == 0 else f'news/{y}/{m}/page/{n + 1}/'
                            pairs.append((l, f'{cfg["url"]}/{l}/{path_l}'))
                    return pairs
                for n, chunk in enumerate(mpages):
                    path = f'news/{y}/{m}/' if n == 0 else f'news/{y}/{m}/page/{n + 1}/'
                    url = f'{cfg["url"]}/{lang}/{path}'
                    page_label = mlabel if n == 0 else f'{mlabel} · {c["newsPage"]} {n + 1}'
                    nav, crumbs = _crumbs(c, cfg, lang, [(y, f'{base}/{lang}/news/{y}/'), (page_label, None)])
                    desc = c['newsMonthIntro'].replace('{month}', mlabel)
                    ld = {'@context': 'https://schema.org', '@graph': [
                        _collection(page_label, desc, url, lang, chunk, cfg),
                        {'@type': 'BreadcrumbList', 'itemListElement': crumbs},
                    ]}
                    href = (lambda i, y=y, m=m, lang=lang: f'{base}/{lang}/news/{y}/{m}/' if i == 0
                            else f'{base}/{lang}/news/{y}/{m}/page/{i + 1}/')
                    href_abs = (lambda i, y=y, m=m, lang=lang: f'{cfg["url"]}/{lang}/news/{y}/{m}/' if i == 0
                                else f'{cfg["url"]}/{lang}/news/{y}/{m}/page/{i + 1}/')
                    body = (f'<main id="main" class="article-page wrap">{nav}<header class="article-head"><p class="eyebrow">{e(c["newsArchive"])}</p>'
                            f'<h1>{e(page_label)}</h1><p class="intro">{e(desc)}</p></header>'
                            f'{_list(chunk, lang, cfg, c)}{_pager(c, mpages, n, href)}'
                            f'{__import__("banner").banner(c, cfg, lang, "news")}</main>')
                    html = _shell(lang, c, cfg, path, title=f'{page_label} · Moonplan', description=desc,
                                  alts=_alts(cfg, month_pairs(n)), body=body, ld=ld, extra_head=_head_links(mpages, n, href_abs))
                    dest = out / lang / 'news' / y / m if n == 0 else out / lang / 'news' / y / m / 'page' / str(n + 1)
                    dest.mkdir(parents=True, exist_ok=True)
                    (dest / 'index.html').write_text(html, encoding='utf-8')
                    urls.append((url, max(r['meta']['updated'] for r in mrecs)))

        # stories
        ordered = sorted(mine, key=lambda r: (r['meta']['date'], r['slug']))  # oldest first, for prev/next
        for i, rec in enumerate(ordered):
            m = rec['meta']
            y, mo = _parts(m['date'])
            path = story_path(rec)
            url = story_url(cfg, lang, rec)
            mlabel = f'{month_name(int(mo), lang, title=True)} {y}' if lang != 'ja' else f'{y}年{int(mo)}月'
            nav, crumbs = _crumbs(c, cfg, lang, [
                (y, f'{base}/{lang}/news/{y}/'),
                (mlabel, f'{base}/{lang}/news/{y}/{mo}/'),
                (m['title'], None),
            ])
            html_body, heads = convert(rec['body'], lambda k, i: '')
            if '[[' in rec['body']:
                raise ArticleError(f'{rec["slug"]}/{lang}: news pages do not use figure tokens')
            from articles import image_size
            w, h = image_size(ROOT / 'assets' / 'news' / f'{m["image"]}.webp')
            figure = (f'<figure class="article-cover fig-photo"><img src="{base}/assets/news/{m["image"]}.webp" width="{w}" height="{h}" '
                      f'alt="{e(m["imageAlt"], quote=True)}" fetchpriority="high" decoding="async"><figcaption>{e(m["credit"])}</figcaption></figure>')
            toc = ''.join(f'<li><a href="#{i}">{e(t.replace("**", ""))}</a></li>' for i, t in heads)
            toc_html = (f'<nav class="toc" aria-label="{e(c["articleContents"], quote=True)}"><p class="eyebrow">{e(c["articleContents"])}</p><ol>{toc}</ol></nav>'
                        if len(heads) >= 2 else '')
            older = ordered[i - 1] if i > 0 else None
            newer = ordered[i + 1] if i + 1 < len(ordered) else None
            pn = '<nav class="news-pager" aria-label="{}">'.format(e(c['newsPage'], quote=True))
            if older:
                pn += f'<a rel="prev" href="{base}/{lang}/{story_path(older)}"><span>{e(c["newsOlder"])}</span>{e(older["meta"]["title"])}</a>'
            if newer:
                pn += f'<a rel="next" href="{base}/{lang}/{story_path(newer)}"><span>{e(c["newsNewer"])}</span>{e(newer["meta"]["title"])}</a>'
            pn += '</nav>'
            related = _related(rec, lang, cfg, c)
            source = (f'<section class="article-sources"><h2 id="sources">{e(c["newsSource"])}</h2><ol><li>'
                      f'<a href="{e(m["sourceUrl"], quote=True)}" rel="noopener">{e(m["source"])}</a></li></ol>'
                      f'<p>{e(c["newsSourceNote"])}</p></section>')
            img = f'{cfg["url"]}/assets/news/{m["image"]}.webp'
            pairs = [(l, story_url(cfg, l, next(r for r in recs if r['slug'] == rec['slug'] and r['lang'] == l))) for l in slug_langs[rec['slug']]]
            from render import tag
            ld = {'@context': 'https://schema.org', '@graph': [
                {'@type': 'NewsArticle', 'headline': m['title'], 'description': m['description'],
                 'datePublished': m['date'], 'dateModified': m['updated'],
                 'author': person(cfg, lang, m['author']), 'publisher': publisher(cfg),
                 'image': img, 'inLanguage': tag(lang), 'mainEntityOfPage': url,
                 'citation': m['sourceUrl'], 'isBasedOn': m['sourceUrl']},
                {'@type': 'BreadcrumbList', 'itemListElement': crumbs},
            ]}
            byline = (f'<p class="article-byline"><span>{e(c["articleAuthor"])}</span> '
                      f'<a href="{base}/{lang}/author/">{__import__("author").avatar(cfg)}{e(m["author"])}</a></p>'
                      f'<p class="article-meta"><time datetime="{m["date"]}">{e(format_date(m["date"], lang))}</time></p>')
            body = (f'<main id="main" class="article-page wrap">{nav}<article class="article"><header class="article-head">'
                    f'<p class="eyebrow">{e(c["newsEyebrow"])}</p><h1>{e(m["title"])}</h1>{byline}</header>{figure}{toc_html}'
                    f'<div class="article-body">{html_body}</div>{source}{related}{pn}</article>'
                    f'{__import__("banner").banner(c, cfg, lang, "news")}</main>')
            from banner import stylesheet as banner_css
            from render import footer, head, header
            top = head(lang, c, cfg, path, title=m['title'], description=m['description'], noindex=cfg['noindex'],
                       alts=_alts(cfg, pairs), og='article', image=img, image_size=(w, h))
            top = top.replace('</head>', f'<link rel="stylesheet" href="{base}/assets/article.css">{banner_css(cfg)}{json_ld(ld)}</head>', 1)
            # language switcher: same story where it exists, home otherwise
            switch = {l: story_path(next(r for r in recs if r['slug'] == rec['slug'] and r['lang'] == l)) for l in slug_langs[rec['slug']]}
            html = top + header(lang, c, cfg, switch) + body + footer(lang, c, cfg, switch)
            dest = out / lang / 'news' / y / mo
            dest.mkdir(parents=True, exist_ok=True)
            (dest / f'{rec["slug"]}.html').write_text(html, encoding='utf-8')
            urls.append((url, m['updated']))

        # RSS: every story in the language, newest first (archive included)
        items_xml = []
        for rec in mine:
            m = rec['meta']
            link = story_url(cfg, lang, rec)
            pub = format_datetime(datetime.fromisoformat(m['date'] + 'T00:00:00+00:00'))
            items_xml.append('<item><title>' + x(m['title']) + '</title><link>' + x(link) + '</link><guid>' + x(link) +
                             '</guid><pubDate>' + pub + '</pubDate><description>' + x(m['description']) + '</description></item>')
        rss = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>' + x('Moonplan — ' + c['newsTitle']) +
               '</title><link>' + x(f'{cfg["url"]}/{lang}/news/') + '</link><description>' + x(c['newsNote']) +
               '</description><language>' + ('pt-BR' if lang == 'pt-br' else lang) + '</language>' + ''.join(items_xml) +
               '</channel></rss>\n')
        (out / lang / 'news' / 'feed.xml').write_text(rss, encoding='utf-8')
    return urls

def _related(rec, lang, cfg, c):
    import articles
    base = cfg['base']
    links = []
    for slug in rec['meta'].get('related') or []:
        found = next((a for a in articles.load(ROOT) if a['slug'] == slug and a['lang'] == lang), None)
        if not found:
            continue
        sec = found['meta']['section']
        links.append(f'<li><a href="{base}/{lang}/{sec}/{slug}.html">{e(found["meta"]["title"])}</a></li>')
    if not links:
        return ''
    return f'<section class="article-sources"><h2>{e(c["newsRelated"])}</h2><ul class="related">{"".join(links)}</ul></section>'
