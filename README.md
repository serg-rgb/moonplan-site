# Moonplan website

Static website for Moonplan by Aurelia Labs LLC, in eight languages: English, German, Spanish, French, Italian, Portuguese (Brazil), Russian and Japanese. Each language includes the landing page, privacy policy, terms, support and publisher information. A language selector and branded 404 are included.

Production: https://moonplan.day/
Repository: https://github.com/serg-rgb/moonplan-site

## Build locally

Python 3.9+ is the only build requirement; no packages or API keys are needed.

```sh
python3 build.py --preview
python3 -m http.server 4817 --directory dist
```

Open http://localhost:4817/en/ (or `/de/`, `/es/`, `/fr/`, `/it/`, `/pt-br/`, `/ru/`, `/ja/`). `python3 build.py` builds production with indexing enabled. `--preview` adds noindex and omits the production sitemap entries.

## Edit

- `content/`: marketing and support text per language (`pt-br` is served with `lang="pt-BR"`).
- `legal/`: privacy, terms and publisher text for each language. es, fr, it, pt-br and ru are convenience translations of the English text (each intro says the English version applies); they are not lawyer-reviewed.
- `site.json`: company, contact, origin and eventual App Store URL.
- `scripts/render.py`: shared HTML templates.
- `news/{slug}/{lang}.md`: each news story (see below). Rendered by `scripts/news.py`.
- `assets/`: styles, progressive enhancement, local fonts and real app screenshots.
- `vercel.json`: static build, output directory and URL handling.

When the app launches, set `appStoreUrl` and update release text and the first FAQ answer in all languages. Review the preview wording in the terms. Update legal text before introducing purchases, analytics or another data flow.

## Hosting and deployment

Production is hosted in the already active Vercel Pro account, project `moonplan-site`. Pushing main automatically builds the static output. The framework is Other, build command `python3 build.py`, output `dist`. No server functions or new paid subscription were added. Domain registration and renewal are managed separately in Vercel; see `docs/domain-setup.md`.

The GitHub Pages workflow is manual and serves an optional noindex preview using its project base path. It does not deploy production or configure the production domain.

For manual production deployment from an explicitly linked directory, inspect the project and scope first, then use `vercel deploy --prod --scope sergcreator69-1812s-projects`. Keep `.vercel/` local and out of Git.

## Assets and privacy

Unbounded / Manrope match the current AstroGuide website. Font licences are bundled in `assets/fonts`. Japanese glyphs use system fonts. App screenshots were converted to WebP; no new external image assets were downloaded. The social preview is a browser rendering of the branding and a real app screenshot.

No cookies, signup forms, third-party scripts or payment forms. Production pages load Vercel Web Analytics (cookieless, same-origin script, `analyticsScript` in site.json; omitted in `--preview` builds); the privacy policy describes it in all languages. Infrastructure logs are described in the privacy policy, covering Vercel production and the GitHub Pages preview.

## App Store metadata

| Language | Marketing | Privacy | Support | Terms |
|---|---|---|---|---|
| English | `/en/` | `/en/privacy.html` | `/en/support.html` | `/en/terms.html` |
| German | `/de/` | `/de/privacy.html` | `/de/support.html` | `/de/terms.html` |
| Japanese | `/ja/` | `/ja/privacy.html` | `/ja/support.html` | `/ja/terms.html` |

The same four pages exist under `/es/`, `/fr/`, `/it/`, `/pt-br/` and `/ru/`.

App screenshots on the site are the raw App Store 1.1 captures (`../store/raw/<lang>/`: 01-today, 02-planner, 03-calendar, 06-moon-names) converted to WebP q80. Localized App Store badges for all 8 languages come from Apple Marketing Tools (toolbox.marketingtools.apple.com, black, downloaded 2026-11-11); the English badge is the fallback if one is missing.

Use https://moonplan.day as the origin. Apple also requires an accessible privacy policy link inside the app. This website does not modify the iOS code or App Store Connect fields. Apple's Standard EULA applies unless a different licence is expressly supplied; these website terms supplement it. Legal text describes the implementation reviewed November 5, 2026 and does not certify App Review approval or replace legal review.

## Checks and local materials

`scripts/check-site.cjs` verifies all page variants at four widths, menu and FAQ behavior, language changes, accessibility basics and internal links. `scripts/check-production.cjs` checks the production domain, all translated documents, HTTPS, www redirect and custom 404. Both use an existing Playwright installation and Chrome.

```sh
PLAYWRIGHT_MODULE=/path/to/playwright node scripts/check-site.cjs
PLAYWRIGHT_MODULE=/path/to/playwright node scripts/check-production.cjs
```

Reports and screenshots default to `verification/`. `deliverables/` contains the source archive and Russian handoff/domain documents. `work/` contains reference and diagnostic files. These three directories are local, ignored by Git and excluded from the website build. All landing materials remain in this Desktop project directory.

## Space background and news

The landing pages (not legal/support/root) draw the Moon on `canvas#space` with plain WebGL: `assets/space/space.js` (phase maths in `moonphase.js`, textures `*.webp`), styled by `assets/space.css`. No library, no network except same-origin files; reduced motion draws one still frame, and without WebGL the page keeps its dark background. HUD words come from `content/{lang}.json` (`moonNow`, `lit`, `waxing`, `waning`, `moonCredit`). Credits: Moon colour map and surface data from NASA SVS CGI Moon Kit 4720 (LRO LROC colour, LOLA elevation); news illustrations are Moonplan renders from the same LRO data.

News lives in `news/{slug}/{lang}.md`. Front matter: `slug` (folder name), `date` (YYYY-MM-DD, used in the URL `/{lang}/news/{year}/{month}/{slug}.html`), `updated`, `source`, `sourceUrl` (https), `image` (file in `assets/news/` without extension), `credit`, `imageAlt`, `title`, `description`, `author` (the name already used on the articles of that language), optional `related` (article slugs). The body is an original summary that cites the source; do not paste the source text.

The home page shows the 4 newest stories that are also among the latest 10 and not older than 90 days on the UTC build date (`FEED_KEEP`, `FEED_DAYS`, `HOME_COUNT` in `scripts/news.py`). Older stories leave the home page and the news feed, and stay at their own URL, in `/{lang}/news/{year}/` and `/{lang}/news/{year}/{month}/`, in the sitemap and in `/{lang}/news/feed.xml`. Those archive pages are indexable. Add a language by adding `{lang}.md`; a missing language simply has no page.

The author page is `/{lang}/author/`. The portrait is the owner's photograph (`assets/author/`, 4:5 at 400 and 800 px, JPEG, WebP and AVIF). The short biography uses only facts from his GetCookMatch about pages, plus his role as the creator of the Moonplan app and the editor of these articles. Do not add astronomy or gardening credentials. The byline links to the author page and shows a small square crop. Article and NewsArticle `author.url`, `image` and `sameAs` use the same person.

`sitemap.xml` is an index. Child sitemaps (`sitemap-pages.xml`, `sitemap-articles.xml`, `sitemap-news.xml`, `sitemap-today.xml`) carry `lastmod` and `xhtml:link` hreflang alternates copied from each page's `<head>` (including `pt-BR` and `x-default`). `robots.txt` points at the index. A daily Vercel cron calls `/api/rebuild`, which POSTs `DEPLOY_HOOK_URL` if that variable is set, so the UTC table on Moon today stays current. Yandex Webmaster is a separate account step: submit `https://moonplan.day/sitemap.xml` there.

IndexNow: `849762a9cd00eb6d4c42531839b8cccd.txt` at the project root is the key, and that line is the whole file. `build.py` copies it to the site root, so it is published at `https://moonplan.day/849762a9cd00eb6d4c42531839b8cccd.txt`. After Vercel marks a production deploy of the current `main` commit successful, `.github/workflows/indexnow.yml` diffs the live sitemap `lastmod` values against the previous deploy and POSTs the changed URLs, for every locale, to `https://api.indexnow.org/indexnow` in batches of at most 10,000. The first run (no saved snapshot) submits every URL. `python3 tools/indexnow_ping.py --all --sitemap dist/sitemap.xml --dry-run` prints that submission without sending it. The manual GitHub Pages preview is unchanged and is not submitted. `python3 tools/check_sitemap.py dist` checks that the key file is in the build and that every sitemap hreflang set matches the page.

Fonts in `assets/fonts/*.woff2` are subset WOFF2 of the OFL Unbounded and Manrope sources (the `.ttf` files stay in the repo and are not copied into `dist`). `Cache-Control` for `/assets/` is `public, max-age=31536000, immutable` in `vercel.json`. Because that cache never rechecks a URL, replacing an image means a new filename (a version such as `sergei-martynov-v2`, or a content hash) and updating every reference. Reusing the old name leaves browsers and the CDN on the previous file for a year. The author portrait stem is `PORTRAIT_STEM` in `scripts/schema.py`. Moonplan does not publish sowing calendars; those stay on https://lunarplantingcalendar.com/ .

## Articles

Source: `articles/{slug}/{lang}.md` (one folder per article, one file per language) plus shared files in the same folder: data (`lunation-lengths.csv`, `phases-2027-utc.txt`) and images (`cover.webp`, optional `cover-800.webp` for srcset, `og.png`). Only `.webp/.png/.jpg/.svg` are copied to `dist/assets/articles/{slug}/`; data, `.md` and `*.SOURCE.txt` are not published. Build modules: `scripts/articles.py` (pages, hub, JSON-LD), `markdown.py` (front matter + Markdown subset), `figures.py` (inline SVG figures/tables), style `assets/article.css`.

Output: `/{lang}/{section}/{slug}.html` for each language that has the file, and a hub `/{lang}/{section}/` for each language with at least one article in that section (Moon: `/{lang}/moon/`, Apollo: `/{lang}/apollo/`). Both go to `sitemap.xml`. hreflang lists only existing translations; the language switcher sends other languages to their home page. The footer links to every hub that exists for the language.

Front matter: `slug` (= folder name), `section` (`moon` or `apollo`; the list is `SECTIONS` in `scripts/render.py`, strings `articleSection_{section}`, `articleHubIntro_{section}`, `articleBack_{section}` in `content/{lang}.json`, fallback to the generic `articleHubIntro`/`articleBack`), `title`, `seoTitle`, `description`, `author`, `updated` (YYYY-MM-DD, also used as published/modified date), optional `cover` and `coverAlt`, `figures` (list of `id`, `kind`, `caption`; photos: `kind: photo`, `file`, optional `alt`, see below), `sources` (list of `text: https://url`; a line without a URL is shown as plain text). Body: `## headings` (table of contents), paragraphs, `- lists`, pipe tables, `**bold**`, `[text](url)`, and tokens alone on a line: `[[figure:phases-orbit]]`, `[[figure:lunation-length]]`, `[[table:phases-2027]]`. Unknown tokens or undeclared figures fail the build.

Photo figures: put the source (`name.jpg|png|webp`, public domain or licensed, with its source recorded) in the article folder, declare `kind: photo`, `file: name.jpg`, `caption` (and optionally `alt`; otherwise the caption is the alt text) and place `[[figure:id]]` in the text. Pillow is not available on Vercel, so derivatives are made offline and committed: `python3 tools/articles/prepare_images.py [file ...]` writes `name-1600.webp` and `name-800.webp` (quality 80) next to the source. The build copies only the derivatives (an original jpg/png that has a `-1600.webp` next to it is not published) and emits `<figure><img srcset sizes width height loading=lazy decoding=async><figcaption>`; a missing derivative fails the build.

Add a language: copy `ru.md` to `articles/{slug}/{lang}.md`, translate it (keep slug and figure ids), add the language to `scripts/figure_labels.json` (phase names, labels, date format) if it is not there (fallback is English), rebuild. UI strings are `article*` and `breadcrumb*` keys in `content/{lang}.json`. `check-site.cjs` discovers the article routes from the `articles/` folder.
