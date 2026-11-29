"""/{lang}/author/ — the byline used on the articles. No biography, credentials or photo are invented."""
from html import escape as e
from schema import json_ld, publisher
from render import footer, head, header, static
from banner import stylesheet as banner_css, banner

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
        # The TODO paragraphs are visible on purpose: the owner replaces them. They are not schema.org claims.
        todo = (f'<section class="author-todo" id="biography"><h2>{e(a["bioHeading"])}</h2><p>{e(a["bioTodo"])}</p></section>'
                f'<section class="author-todo" id="photo"><h2>{e(a["photoHeading"])}</h2><p>{e(a["photoTodo"])}</p></section>')
        ld = json_ld({'@context': 'https://schema.org', '@graph': [
            {'@type': 'ProfilePage', 'url': url, 'inLanguage': 'pt-BR' if lang == 'pt-br' else lang,
             'mainEntity': {'@type': 'Person', 'name': a['h1'], 'url': url, 'description': a['role']}},
            publisher(cfg),
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': c['breadcrumbHome'], 'item': f'{cfg["url"]}/{lang}/'},
                {'@type': 'ListItem', 'position': 2, 'name': a['crumb']}]},
        ]})
        top = head(lang, c, cfg, page, title=a['seoTitle'], description=a['description'], noindex=cfg['noindex'])
        top = top.replace('</head>', f'<link rel="stylesheet" href="{static(cfg, "/assets/article.css")}">{banner_css(cfg)}{ld}</head>', 1)
        body = (f'<main id="main" class="article-page wrap">{crumbs}<header class="article-head"><p class="eyebrow">{e(a["crumb"])}</p>'
                f'<h1>{e(a["h1"])}</h1><p class="intro">{e(a["role"])}</p></header><div class="article-body">{paras}{todo}</div>'
                f'{banner(c, cfg, lang, "general")}</main>')
        (out / lang / 'author').mkdir(parents=True, exist_ok=True)
        (out / lang / 'author' / 'index.html').write_text(top + header(lang, c, cfg, page) + body + footer(lang, c, cfg, page), encoding='utf-8')
        urls.append((url, '2026-11-29'))
    return urls
