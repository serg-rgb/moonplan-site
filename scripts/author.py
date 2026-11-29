"""/{lang}/author/ — the byline used on the articles. The portrait is the owner's photograph.
The biography is still a TODO: do not invent one."""
from html import escape as e
from schema import author_image, json_ld, publisher
from render import footer, head, header, static
from banner import stylesheet as banner_css, banner

def _sources(cfg, stem, widths, mime):
    base = f'{cfg["base"]}/assets/author/{stem}'
    ext = {'image/avif': 'avif', 'image/webp': 'webp', 'image/jpeg': 'jpg'}[mime]
    return ', '.join(f'{base}-{w}.{ext} {w}w' for w in widths)

def portrait(cfg, name):
    """Above-the-fold 4:5 portrait. Not lazy: it is the first thing on the author page."""
    sizes = '(max-width: 700px) 96px, 220px'
    alt = e(name, quote=True)
    jpeg = _sources(cfg, 'sergei-martynov', (400, 800), 'image/jpeg')
    return (
        f'<picture>'
        f'<source type="image/avif" srcset="{_sources(cfg, "sergei-martynov", (400, 800), "image/avif")}" sizes="{sizes}">'
        f'<source type="image/webp" srcset="{_sources(cfg, "sergei-martynov", (400, 800), "image/webp")}" sizes="{sizes}">'
        f'<img src="{cfg["base"]}/assets/author/sergei-martynov-800.jpg" srcset="{jpeg}" sizes="{sizes}" '
        f'width="800" height="1000" alt="{alt}" decoding="async" fetchpriority="high">'
        f'</picture>'
    )

def avatar(cfg):
    """40px byline mark. The name sits next to it, so the image is not given a second alt."""
    base = f'{cfg["base"]}/assets/author/sergei-martynov-sq'
    return (
        f'<picture>'
        f'<source type="image/avif" srcset="{base}-96.avif 1x, {base}-192.avif 2x">'
        f'<source type="image/webp" srcset="{base}-96.webp 1x, {base}-192.webp 2x">'
        f'<img src="{base}-96.jpg" srcset="{base}-96.jpg 1x, {base}-192.jpg 2x" width="40" height="40" alt="" decoding="async">'
        f'</picture>'
    )

def build(root, out, cfg, contents):
    urls = []
    for lang in cfg['languages']:
        c = contents[lang]
        a = c['authorPage']
        base = cfg['base']
        page = 'author/'
        url = f'{cfg["url"]}/{lang}/{page}'
        crumbs = (f'<nav class="crumbs" aria-label="{e(c["breadcrumbLabel"], quote=True)}"><ol>'
                  f'<li><a href="{base}/{lang}/">{e(c["breadcrumbHome"])}</a></li>'
                  f'<li aria-current="page">{e(a["crumb"])}</li></ol></nav>')
        paras = ''.join(f'<p>{e(p)}</p>' for p in a['body'])
        # Biography stays a TODO until the owner sends the text. The portrait is real and is not described as a placeholder.
        todo = f'<section class="author-todo" id="biography"><h2>{e(a["bioHeading"])}</h2><p>{e(a["bioTodo"])}</p></section>'
        person_ld = {'@type': 'Person', 'name': a['h1'], 'url': url, 'description': a['role'], 'image': author_image(cfg)}
        ld = json_ld({'@context': 'https://schema.org', '@graph': [
            {'@type': 'ProfilePage', 'url': url, 'inLanguage': 'pt-BR' if lang == 'pt-br' else lang,
             'mainEntity': person_ld},
            publisher(cfg),
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': c['breadcrumbHome'], 'item': f'{cfg["url"]}/{lang}/'},
                {'@type': 'ListItem', 'position': 2, 'name': a['crumb']}]},
        ]})
        top = head(lang, c, cfg, page, title=a['seoTitle'], description=a['description'], noindex=cfg['noindex'])
        top = top.replace('</head>', f'<link rel="stylesheet" href="{static(cfg, "/assets/article.css")}">{banner_css(cfg)}{ld}</head>', 1)
        body = (f'<main id="main" class="article-page wrap">{crumbs}<header class="article-head author-hero">'
                f'<figure class="author-portrait">{portrait(cfg, a["h1"])}</figure><div>'
                f'<p class="eyebrow">{e(a["crumb"])}</p><h1>{e(a["h1"])}</h1><p class="intro">{e(a["role"])}</p></div></header>'
                f'<div class="article-body">{paras}{todo}</div>'
                f'{banner(c, cfg, lang, "general")}</main>')
        (out / lang / 'author').mkdir(parents=True, exist_ok=True)
        (out / lang / 'author' / 'index.html').write_text(top + header(lang, c, cfg, page) + body + footer(lang, c, cfg, page), encoding='utf-8')
        urls.append((url, '2026-11-29'))
    return urls
