"""/{lang}/news.json and /news.json : the feed the Moonplan app reads in its Articles screen.
Contract (moonplan-ios docs/app-store/news-feed.md): {"items": [{"id", "title", "summary", "url", "date"}]}, date yyyy-MM-dd,
https links on moonplan.day only. News stories (by their date) and articles (by `updated`) together, newest first;
the root file is the English feed."""
import json
import articles
import news

LIMIT = 30

def items(cfg, lang):
    rows = [(str(r['meta']['date']), 'news-' + r['slug'], r['meta'], news.story_url(cfg, lang, r))
            for r in news.load() if r['lang'] == lang]
    rows += [(str(a['meta']['updated']), a['slug'], a['meta'], articles.url_of(cfg, lang, a['slug'], a['meta']['section']))
             for a in articles.load(news.ROOT) if a['lang'] == lang]
    rows.sort(key=lambda r: r[1])
    rows.sort(key=lambda r: r[0], reverse=True)
    return [{'id': ident, 'title': meta['title'], 'summary': meta['description'], 'url': url, 'date': day}
            for day, ident, meta, url in rows[:LIMIT]]

def build(root, out, cfg):
    for lang in cfg['languages']:
        feed = items(cfg, lang)
        if not feed: continue
        text = json.dumps({'items': feed}, ensure_ascii=False, indent=1) + '\n'
        (out / lang).mkdir(parents=True, exist_ok=True)
        (out / lang / 'news.json').write_text(text, encoding='utf-8')
        if lang == 'en': (out / 'news.json').write_text(text, encoding='utf-8')
