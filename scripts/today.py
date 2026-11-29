"""/{lang}/today/ : "Moon today". Static, indexable explanations (content/{lang}.json -> today) plus a live block filled in the browser by
assets/today/today-ui.js from Astronomy Engine (assets/vendor/astronomy-engine). The Moon picture is one of 72 pre-rendered frames
(assets/today/phases/, made by tools/today/render_phases.cjs). No location, no network requests besides the page's own files."""
import json
import subprocess
from html import escape as e
from pathlib import Path
from schema import json_ld
from banner import banner, stylesheet as banner_css
from render import footer, head, header, static

ROOT = Path(__file__).resolve().parent.parent
PHASE_KEY = {'new': 'pNew', 'first': 'pFirst', 'full': 'pFull', 'last': 'pLast',
             'waxingCrescent': 'pWaxingCrescent', 'waxing': 'pWaxing', 'waning': 'pWaning', 'waningCrescent': 'pWaningCrescent'}
_snapshot = {}

PAGE = 'today/'
LIVE_KEYS = ('tz', 'todayAt', 'utc', 'pNew', 'pFirst', 'pFull', 'pLast', 'pWaxingCrescent', 'pWaxing', 'pWaning', 'pWaningCrescent',
             'lLit', 'lAge', 'lDist', 'lDiam', 'lLibLon', 'lLibLat', 'lPhaseAngle', 'uDays', 'uKm', 'qTitle', 'apTitle', 'ecTitle',
             'perigee', 'apogee', 'eTotal', 'ePartial', 'ePenumbral', 'imgAlt', 'stub', 'error')

def url_of(cfg, lang): return f'{cfg["url"]}/{lang}/{PAGE}'

def snapshot():
    """UTC numbers and a 30-day table, computed once per build with Astronomy Engine."""
    if 'data' not in _snapshot:
        proc = subprocess.run(['node', 'tools/today/snapshot.mjs'], cwd=ROOT, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or 'today snapshot failed')
        _snapshot['data'] = json.loads(proc.stdout)
    return _snapshot['data']

def _grouped(n, lang):
    s = f'{int(n):,}'
    if lang in ('ru', 'fr', 'ja'): return s.replace(',', '\u202f')
    if lang in ('de', 'es', 'it', 'pt-br'): return s.replace(',', '.')
    return s

def snapshot_html(lang, c):
    """Visible without JavaScript. The live block above still follows the device clock."""
    from news import format_date
    t = c['today']; data = snapshot()
    phase = t[PHASE_KEY[data['phaseKey']]]
    when = data['at'][:16].replace('T', ' ') + ' UTC'
    facts = ''.join(f'<div><dt>{e(k)}</dt><dd>{v}</dd></div>' for k, v in (
        (t['snapshotWhen'], when), (t['lLit'], f'{data["illumination"]}%'),
        (t['lAge'], t['uDays'].replace('{n}', str(data['ageDays']))),
        (t['lDist'], t['uKm'].replace('{n}', _grouped(data['distanceKm'], lang))),
    ))
    rows = []
    for day in data['days']:
        rows.append('<tr><th scope="row">' + e(format_date(day['date'], lang)) + '</th><td>' + e(t[PHASE_KEY[day['phaseKey']]]) +
                    '</td><td>' + str(day['illumination']) + '%</td></tr>')
    return (f'<section class="today-snapshot"><h2>{e(t["snapshotTitle"])}</h2><p>{e(t["snapshotNote"])}</p>'
            f'<p class="today-phase">{e(phase)}</p><dl class="today-facts">{facts}</dl>'
            f'<div class="table-wrap" tabindex="0"><table><caption>{e(t["snapshotCaption"])}</caption><thead><tr>'
            f'<th scope="col">{e(t["colDate"])}</th><th scope="col">{e(t["colPhase"])}</th><th scope="col">{e(t["colLit"])}</th>'
            f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>')

def today_page(lang, c, cfg):
    t = c['today']; base = cfg['base']; url = url_of(cfg, lang)
    live = dict({k: t[k] for k in LIVE_KEYS}, locale=c['locale'].replace('_', '-'), phases=f'{base}/assets/today/phases/')
    ld = json_ld({'@context': 'https://schema.org', '@graph': [
        {'@type': 'WebPage', 'name': t['h1'], 'description': t['description'], 'url': url, 'inLanguage': c['locale'].replace('_', '-'),
         'isPartOf': {'@type': 'WebSite', 'name': 'Moonplan', 'url': cfg['url'] + '/'}},
        {'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': c['breadcrumbHome'], 'item': f'{cfg["url"]}/{lang}/'},
            {'@type': 'ListItem', 'position': 2, 'name': t['crumb']}]}]})
    top = head(lang, c, cfg, PAGE, title=t['seoTitle'], description=t['description'], noindex=cfg['noindex'])
    top = top.replace('</head>', f'<link rel="stylesheet" href="{static(cfg, "/assets/article.css")}"><link rel="stylesheet" href="{static(cfg, "/assets/today.css")}">{banner_css(cfg)}'
                      f'<script defer src="{base}/assets/vendor/astronomy-engine/astronomy.browser.min.js"></script>'
                      f'<script type="module" src="{base}/assets/today/today-ui.js"></script>{ld}</head>', 1)
    crumbs = (f'<nav class="crumbs" aria-label="{e(c["breadcrumbLabel"], quote=True)}"><ol><li><a href="{base}/{lang}/">{e(c["breadcrumbHome"])}</a></li>'
              f'<li aria-current="page">{e(t["crumb"])}</li></ol></nav>')
    sections = ''.join(f'<h2>{e(s["title"])}</h2><p>{e(s["text"])}</p>' for s in t['sections'])
    how = ''.join(f'<p>{e(p)}</p>' for p in t['how'])
    i18n = json.dumps(live, ensure_ascii=False).replace('<', '\\u003c')
    body = (f'<main id="main" class="article-page today-page wrap">{crumbs}'
        f'<header class="article-head"><p class="eyebrow">{e(c["eyebrow"])}</p><h1>{e(t["h1"])}</h1><p class="intro">{e(t["lead"])}</p></header>'
        f'<section class="today-live"><figure class="today-moon" data-moon><div class="today-frame" data-frame></div><figcaption>{e(t["imgCredit"])}</figcaption></figure>'
        f'<div class="today-data" data-today></div><noscript><p class="today-note">{e(t["noscript"])}</p></noscript>'
        f'<script type="application/json" id="today-i18n">{i18n}</script></section>'
        f'{snapshot_html(lang, c)}'
        f'<div class="article-body">{sections}<h2>{e(t["howTitle"])}</h2>{how}<h2>{e(t["srcTitle"])}</h2><p>{e(t["srcText"])}</p></div>'
        f'{banner(c, cfg, lang, "today")}</main>')
    return top + header(lang, c, cfg, PAGE) + body + footer(lang, c, cfg, PAGE)

def build(root, out, cfg, contents):
    """Writes /{lang}/today/index.html for every language; returns the URLs for the sitemap."""
    urls = []
    for lang in cfg['languages']:
        d = out / lang / 'today'; d.mkdir(parents=True, exist_ok=True)
        (d / 'index.html').write_text(today_page(lang, contents[lang], cfg), encoding='utf-8')
        urls.append((url_of(cfg, lang), snapshot()['at'][:10]))
    return urls
