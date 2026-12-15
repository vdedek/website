#!/usr/bin/env python3
"""Náhled Research + Log (brief koordinátora 15. 12. 2026). Dvě varianty rozcestníku a stránky zápisů.
Jen skutečné kousky, chybějící Viktorův text je zástupný ▒. Výstup: nahled/rl/ (noindex, mimo menu a sitemap).
Spuštění: python3 nahled/build_rl.py"""
import html, os

OUT = os.path.join(os.path.dirname(__file__), 'rl')
A, CZ = '../../assets', '../../cz'
e = html.escape
PH = lambda t: f'<span class="ph">▒ {e(t)} ▒</span>'   # zjevný zástupný text

def img(proj, n, size='medium'):
    return f'{A}/images/{proj}/{size}/{proj.lower()}-{n}-{size}.jpg'

# ---------- skutečný obsah ----------
ART_MENAVEC = dict(
    kind='research', slug='research-menavec', date='13. 12. 2026', iso='2026-12-13', lang='cs',
    title='Měňavec', lede='Voskové miniatury zvětšené na sochu, na kterou se dá sáhnout a která vysílá.',
    thumb=img('Changeling', 3, 'thumbnail'), url='research-menavec.html')
ART_UTEK = dict(
    kind='research', date='2022', iso='2022-01-01', lang='en',
    title='Útěk: Hledání elfů v čase videoher', lede='Text a vývojové diagramy o hraní, mytologii a eskapismu. Klima n° 05 – Liquid Futures.',
    thumb=None, url=f'{CZ}/projects/utek-hledani-elfu-v-case-videoher.html')
ART_PH = dict(kind='research', date=None, iso='9999', lang=None, title=None, lede=None, thumb=None, url=None)

HALO = dict(
    kind='log', slug='log-2022-09-14-halo-2', date='14. 9. 2022', iso='2022-09-14', lang='en',
    text='When Microsoft dropped the multiplayer support for Halo 2, 14 players stayed connected to the server, prolonging the end. Last one, APACHE N4SIR, leaving 25 days after the deadline.',
    tags='#players #history',
    src=('The Time Fourteen Players Almost Saved Halo 2', 'gamepressure.com', 'https://www.gamepressure.com/editorials/halo-2-the-incredible-story-of-how-gamers-fought-for-the-iconic-f/za3e2'),
    url='log-2022-09-14-halo-2.html', also=('X', 'https://x.com/viktor_dedek'))
RIVER = dict(
    kind='log', date='15. 9. 2022', iso='2022-09-15', lang='en',
    text="Couldn't find any playable version or even a video of that game. Do you know about any of those? Would really like to know more. Thx",
    tags='', src=('Archive: The Riverbed: An Eco-Noir Mystery', '@gamestudies101 na X', 'https://x.com/gamestudies101'),
    url=None, also=('X', 'https://x.com/viktor_dedek/with_replies'))
GAFU = dict(
    kind='log', date='11. 11. 2026', iso='2026-11-11', lang='cs', text=None, tags='',
    src=('Roman Štětina a Viktor Dedek: Měňavec, GAFU Ostrava, do 18. 12. 2026', 'fu.osu.cz', 'https://fu.osu.cz/33785/roman-stetina-a-viktor-dedek-menavec/'),
    image=img('Changeling-gafu', 7), url=None)
SOUND = dict(
    kind='log', date='2024', iso='2024-01-01', lang='cs', text=None, tags='',
    src=('Měňavec (radio cut)', 'soundcloud.com', 'https://soundcloud.com/viktor-dedek-106155248/menavec-changeling-radio-cut'), url=None)
LUDO = dict(
    kind='log', date=None, iso='2023-06-01', lang='cs', text=None, tags='',
    src=('Ludomancer, sbírka Galerie hlavního města Prahy', 'ghmp.cz', None), image=img('Ludomancer', 2), url=None)
LOG_PH = dict(kind='log', date=None, iso='9999', lang=None, text=None, tags='', src=None, url=None)

LOG = [LOG_PH, LOG_PH, GAFU, SOUND, LUDO, RIVER, HALO]           # nejnovější nahoře; ▒ = budoucí týdenní nálezy
RESEARCH = [ART_MENAVEC, ART_PH, ART_UTEK]

FOLLOW = f'''    <tr><td class="content-cell nv-follow">Sledovat: <a href="https://www.instagram.com/brother_of_dedek/">Instagram</a> <a href="https://x.com/viktor_dedek">X</a> <a href="feed.xml">RSS</a></td></tr>'''

# ---------- šablona ----------
CSS = '''
    .nv-meta { font-size: 13px; color: #666; margin-bottom: 4px; }
    .nv-meta a { color: #666; }
    .nv-title { font-family: times_b16, serif; font-weight: bold; font-size: 17px; margin-bottom: 4px; }
    .nv-title a { color: #000; text-decoration: none; }
    .nv-title a:hover { text-decoration: underline; }
    .nv-art { display: flex; gap: 14px; justify-content: space-between; align-items: flex-start; }
    .nv-art > div { flex: 1; min-width: 0; }
    .nv-th { width: 120px; height: 120px; object-fit: cover; border: 1px solid var(--retro-border); flex: none; }
    .nv-src { font-size: 14px; margin-top: 6px; }
    .nv-src a { color: #000; }
    .nv-src .dom { color: #666; }
    .nv-img { display: block; max-width: 100%; max-height: 260px; margin-top: 8px; border: 1px solid var(--retro-border); }
    .nv-tags { font-size: 13px; color: #666; margin-top: 4px; }
    .ph { color: #888; font-style: italic; }
    .nv-follow { font-size: 14px; }
    .nv-follow a, .nv-rel a { display: inline-block; margin-left: 6px; padding: 2px 8px; background: var(--retro-button-bg); border: 2px outset var(--retro-button-bg); color: #000; text-decoration: none; font-family: times_b16, serif; font-size: 13px; }
    .nv-big .nv-title { font-size: 20px; }
    .nv-lede { font-style: italic; }
    .nv-entry-text { font-size: 19px; line-height: 1.5; }
    .nv-art-body p { margin: 0 0 12px; }
    .nv-figs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 10px 0; }
    .nv-figs img { width: 100%; aspect-ratio: 3/4; object-fit: cover; border: 1px solid var(--retro-border); }
    .nv-rel { font-size: 14px; }
    .nv-h1 { font-size: 24px; margin: 2px 0 6px; text-align: left; font-family: times_b16, serif; }
    .nv-kind { display: inline-block; font-size: 11px; letter-spacing: 1px; padding: 0 5px; border: 1px solid #999; color: #444; margin-right: 4px; }
    @media (max-width: 768px) {
      .nv-th { width: 84px; height: 84px; }
      .nv-title { font-size: 19px; } .nv-big .nv-title { font-size: 22px; }
      .nv-src { font-size: 16px; } .nv-entry-text { font-size: 20px; }
    }'''

def page(title, alt, nav_extra, main, script='', mid='v1.html'):
    return f'''<!DOCTYPE html>
<html lang="cs">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="robots" content="noindex, nofollow">
  <title>{e(title)} – náhled</title>
  <link rel="icon" href="/favicon.ico" sizes="48x48">
  <link rel="alternate" type="application/atom+xml" title="Viktor Dedek – Research a Log" href="feed.xml">
  <link rel="stylesheet" href="{A}/css/style.css">
  <style>{CSS}
  </style>
</head>
<body class="work-page">
  <div class="rain-container" id="rainContainer"></div>
  <nav class="nav-area">
    <table class="nav-table" cellspacing="1" cellpadding="0">
      <tr>
        <td class="nav-cell"><a href="{CZ}/work.html" class="nav-link"><img src="{A}/gif_intro/Lightningfast1.gif" alt="Práce" class="nav-gif"></a></td>
        <td class="nav-cell"><a href="{mid}" class="nav-link"><img src="{A}/gif_intro/rollingpin_rolling_lg_clr.gif" alt="{e(alt)}" class="nav-gif"></a></td>
        <td class="nav-cell"><a href="{CZ}/about.html" class="nav-link"><img src="{A}/gif_intro/anm_torch.gif" alt="O mně" class="nav-gif"></a></td>
      </tr>
    </table>
{nav_extra}
  </nav>
  <table class="projects-table" cellspacing="1" cellpadding="0">
{main}
  </table>
  <script src="{A}/js/about.js"></script>
{script}
</body>
</html>
'''

TABS = '''    <div class="filter-table-wrapper">
      <table class="filter-table" cellspacing="1" cellpadding="0">
        <tr>
          <td class="filter-cell active" data-filter="vse">Vše</td>
          <td class="filter-cell" data-filter="research">Research</td>
          <td class="filter-cell" data-filter="log">Log</td>
        </tr>
      </table>
    </div>'''

# záložky s vlastní adresou (#research, #log); data-show = v kterých záložkách řádek je
TAB_JS = '''  <script>
  function nvTab(f) {
    document.querySelectorAll('.filter-cell').forEach(c => c.classList.toggle('active', c.dataset.filter === f));
    document.querySelectorAll('[data-show]').forEach(r => r.style.display = r.dataset.show.split(' ').includes(f) ? '' : 'none');
  }
  document.querySelectorAll('.filter-cell').forEach(c => c.addEventListener('click', () => {
    history.replaceState(null, '', c.dataset.filter === 'vse' ? location.pathname : '#' + c.dataset.filter); nvTab(c.dataset.filter);
  }));
  nvTab((location.hash || '#vse').slice(1));
  </script>'''

def lang_tag(l):
    return {'cs': 'cz', 'en': 'en'}.get(l, '')

def art_row(a, show, big=False, kind_label=False):
    if a['title'] is None:
        inner = f'<div class="nv-title">{PH("Článek: název a text napíše Viktor")}</div><div class="body-text">{PH("perex jednou dvěma větami")}</div>'
        meta = PH('datum')
        pic = ''
    else:
        inner = f'<div class="nv-title"><a href="{a["url"]}">{e(a["title"])}</a></div><div class="body-text nv-lede">{e(a["lede"])}</div>'
        meta = f'{a["date"]} · {lang_tag(a["lang"])}'
        pic = f'<a href="{a["url"]}"><img class="nv-th" src="{a["thumb"]}" alt="{e(a["title"])}" loading="lazy"></a>' if a['thumb'] else ''
    k = '<span class="nv-kind">RESEARCH</span>' if kind_label else ''
    return f'''    <tr data-show="{show}"><td class="content-cell{" nv-big" if big else ""}">
      <div class="nv-art"><div><div class="nv-meta">{k}{meta}</div>{inner}</div>{pic}</div>
    </td></tr>'''

def log_row(l, show, kind_label=False):
    if l['src'] is None:
        meta, body = PH('datum'), f'<div class="body-text">{PH("nález týdne: odkaz, citát nebo obrázek")}</div><div class="body-text">{PH("tvoje věta")}</div>'
    else:
        d = (f'<a href="{l["url"]}">{l["date"]}</a>' if l.get('url') else l['date']) if l['date'] else PH('datum')
        meta = f'{d} · {lang_tag(l["lang"])}'
        text = f'<div class="body-text">{e(l["text"])}</div>' if l['text'] else f'<div class="body-text">{PH("tvoje věta")}</div>'
        t, dom, href = l['src']
        src = f'<div class="nv-src">↗ <a href="{href}">{e(t)}</a> <span class="dom">– {e(dom)}</span></div>' if href else f'<div class="nv-src">↗ {e(t)} <span class="dom">– {e(dom)}</span></div>'
        pic = f'<img class="nv-img" src="{l["image"]}" alt="{e(t)}" loading="lazy">' if l.get('image') else ''
        tags = f'<div class="nv-tags">{e(l["tags"])}</div>' if l['tags'] else ''
        body = text + src + pic + tags
    k = '<span class="nv-kind">LOG</span>' if kind_label else ''
    return f'''    <tr data-show="{show}"><td class="content-cell">
      <div class="nv-meta">{k}{meta}</div>{body}
    </td></tr>'''

def hdr(label, show):
    return f'    <tr data-show="{show}"><td class="year-cell">&gt; {label}</td></tr>'

# ---------- V1: články připnuté nahoře, pod nimi proud ----------
def v1():
    rows = [hdr('Research', 'vse')]
    rows += [art_row(a, 'vse research', big=True) for a in RESEARCH[:2]]
    rows += [art_row(a, 'research', big=True) for a in RESEARCH[2:]]
    rows += [hdr('Log', 'vse')]
    rows += [log_row(l, 'vse log') for l in LOG]
    rows += [FOLLOW.replace('<tr>', '<tr data-show="vse research log">')]
    return page('Research a Log (V1)', 'Research a Log', TABS, '\n'.join(rows), TAB_JS, 'v1.html')

# ---------- V2: jeden proud podle data, článek je jen větší zápis ----------
def v2():
    items = sorted([(a['iso'], 'a', a) for a in RESEARCH] + [(l['iso'], 'l', l) for l in LOG], key=lambda x: x[0], reverse=True)
    rows = []
    for _, t, it in items:
        rows.append(art_row(it, 'vse research', big=True, kind_label=True) if t == 'a' else log_row(it, 'vse log', kind_label=True))
    rows += [FOLLOW.replace('<tr>', '<tr data-show="vse research log">')]
    return page('Research a Log (V2)', 'Research a Log', TABS, '\n'.join(rows), TAB_JS, 'v2.html')

# ---------- stránka článku ----------
def article():
    P = [
        'Pro práci Měňavec (2024) jsem kapal z vosku malé objekty vysoké dva až pět centimetrů. Vznikaly kapku po kapce, jako by je někdo tiskl, a mají tvar tenkých korálkových linií. Některé jsou spíš postavy, jiné spíš prostředí: brána, hájek, opěradlo. Vystavil jsem je jen jako fotografie, k rozhlasovému příběhu o herní postavě, která umí přebírat podoby a vlastnosti ostatních postav.',
        'Ve velkém měřítku se z objektů stane něco, co se dá použít. Bránou se dá projít, o kruh se dá opřít a sednout si do něj, mezi stébly se dá stát. Zajímá mě právě ten okamžik, kdy věc, která vznikla mezi prsty a vešla by se do dlaně, najednou stojí proti člověku jako postava nebo ho pustí dovnitř jako místo. A kdy se socha ve městě chová spíš jako předmět ze hry: nejdřív se k ní přijde, pak se zjistí, co umí.',
    ]
    figs = ''.join(f'<img src="{img("Changeling", n)}" alt="Měňavec, voskový objekt" loading="lazy">' for n in (3, 1, 7))
    a = ART_MENAVEC
    main = f'''    <tr><td class="content-cell nv-big">
      <div class="nv-meta"><a href="{CZ}/about.html">Viktor Dedek</a> · {a["date"]} · Research · čeština</div>
      <h1 class="nv-h1">{e(a["title"])}</h1>
      <div class="body-text nv-lede">{e(a["lede"])}</div>
    </td></tr>
    <tr><td class="content-cell"><div class="body-text nv-art-body">
      <p>{e(P[0])}</p>
      <div class="nv-figs">{figs}</div>
      <p>{e(P[1])}</p>
      <p>{PH("zbytek článku napíše Viktor; výše je úryvek ze záměru pro Sochu?! 2027")}</p>
    </div></td></tr>
    <tr><td class="content-cell nv-rel body-text">Související:<a href="{CZ}/projects/menavec.html">Měňavec</a><a href="{CZ}/projects/menavec-gafu.html">Měňavec (GAFU)</a><a href="https://soundcloud.com/viktor-dedek-106155248/menavec-changeling-radio-cut">Poslechnout</a></td></tr>
    <tr><td class="content-cell nv-meta">Také na: {PH("Instagram, X – odkaz přibude po zveřejnění, které Viktor schválí na stole")}</td></tr>
{FOLLOW}'''
    return page('Měňavec', 'Research a Log', '', main, '', 'v1.html#research')

# ---------- stránka zápisu v Logu ----------
def log_entry():
    l = HALO
    t, dom, href = l['src']
    main = f'''    <tr><td class="content-cell">
      <div class="nv-meta"><a href="{CZ}/about.html">Viktor Dedek</a> · {l["date"]} · Log · English</div>
      <div class="body-text nv-entry-text" lang="en">{e(l["text"])}</div>
      <div class="nv-src">↗ <a href="{href}">{e(t)}</a> <span class="dom">– {e(dom)}</span></div>
      <div class="nv-tags">{e(l["tags"])}</div>
    </td></tr>
    <tr><td class="content-cell nv-meta">Také na: <a href="{l["also"][1]}">X</a></td></tr>
    <tr><td class="content-cell nv-rel body-text">Novější:<a href="v1.html#log">{e("The Riverbed: An Eco-Noir Mystery")}</a></td></tr>
{FOLLOW}'''
    return page('Log, 14. 9. 2022', 'Research a Log', '', main, '', 'v1.html#log')

# ---------- Atom feed (jen skutečné zápisy) ----------
def feed():
    base = 'https://viktordedek.com/nahled/rl/'
    ents = [
        ('research-menavec', 'Měňavec', '2026-12-13', ART_MENAVEC['lede']),
        ('log-2022-09-14-halo-2', 'Halo 2: posledních 14 hráčů', '2022-09-14', HALO['text']),
    ]
    items = ''.join(f'''
  <entry>
    <title>{e(t)}</title>
    <link href="{base}{s}.html"/>
    <id>{base}{s}.html</id>
    <updated>{d}T12:00:00Z</updated>
    <summary>{e(x)}</summary>
  </entry>''' for s, t, d, x in ents)
    return f'''<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Viktor Dedek – Research a Log (náhled)</title>
  <link href="{base}feed.xml" rel="self"/>
  <link href="{base}v1.html"/>
  <id>{base}feed.xml</id>
  <updated>2026-12-13T12:00:00Z</updated>
  <author><name>Viktor Dedek</name><uri>https://viktordedek.com/</uri></author>{items}
</feed>
'''

os.makedirs(OUT, exist_ok=True)
for name, fn in [('v1.html', v1), ('v2.html', v2), ('research-menavec.html', article), ('log-2022-09-14-halo-2.html', log_entry), ('feed.xml', feed)]:
    open(os.path.join(OUT, name), 'w').write(fn())
print('ok')
