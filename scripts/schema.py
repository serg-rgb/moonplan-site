"""schema.org JSON-LD shared by the home page, articles, news and the author page.

aggregateRating is intentionally absent. Add it only when a real rating is shown on the
page (review count and value the reader can see). Do not invent one from the App Store.
"""
import json

LD = 'application/ld+json'

def json_ld(data):
    return f'<script type="{LD}">' + json.dumps(data, ensure_ascii=False).replace('<', '\\u003c') + '</script>'

def publisher(cfg):
    """Organization as printed in the footer (Aurelia Labs LLC) plus the App Store link shown on the page."""
    org = {
        '@type': 'Organization',
        '@id': cfg['url'] + '/#organization',
        'name': cfg.get('company') or 'Aurelia Labs LLC',
        'url': cfg['url'] + '/',
        'logo': {
            '@type': 'ImageObject',
            'url': cfg['url'] + '/assets/apple-touch-icon.png',
            'width': 180,
            'height': 180,
        },
    }
    if cfg.get('appStoreUrl'):
        org['sameAs'] = [cfg['appStoreUrl']]
    return org

# /assets/ is cached for a year and marked immutable. A new crop of this portrait
# must use a new stem, or browsers and the CDN keep the previous file.
PORTRAIT_STEM = 'sergei-martynov-v2'

def author_image(cfg):
    """The published portrait. JPEG URL: crawlers that only fetch one image get a file they can read."""
    return {
        '@type': 'ImageObject',
        'url': cfg['url'] + f'/assets/author/{PORTRAIT_STEM}-800.jpg',
        'width': 800,
        'height': 1000,
    }

# About pages the author publishes. Same list on every language version of this site.
AUTHOR_SAME_AS = (
    'https://getcookmatch.com/about',
    'https://getcookmatch.com/ru/about',
)

def person(cfg, lang, name):
    return {
        '@type': 'Person',
        'name': name,
        'url': f'{cfg["url"]}/{lang}/author/',
        'image': author_image(cfg),
        'sameAs': list(AUTHOR_SAME_AS),
    }

def home_graph(lang, c, cfg):
    """SoftwareApplication + MobileApplication, Organization and WebSite for a language home page."""
    page = f'{cfg["url"]}/{lang}/'
    app = {
        '@type': ['SoftwareApplication', 'MobileApplication'],
        'name': cfg.get('name') or 'Moonplan',
        'operatingSystem': 'iOS',
        'applicationCategory': 'LifestyleApplication',
        'url': page,
        'installUrl': cfg.get('appStoreUrl'),
        'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'},
        'publisher': {'@id': cfg['url'] + '/#organization'},
        'inLanguage': lang if lang != 'pt-br' else 'pt-BR',
        'description': c['description'],
    }
    if not cfg.get('appStoreUrl'):
        app.pop('installUrl', None)
    return {'@context': 'https://schema.org', '@graph': [
        app,
        publisher(cfg),
        {'@type': 'WebSite', '@id': cfg['url'] + '/#website', 'name': 'Moonplan', 'url': cfg['url'] + '/',
         'publisher': {'@id': cfg['url'] + '/#organization'}, 'inLanguage': lang if lang != 'pt-br' else 'pt-BR'},
    ]}
