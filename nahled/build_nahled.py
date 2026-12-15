#!/usr/bin/env python3
"""Náhledy variant prostřední položky menu (research / log). Jen pro Viktora, noindex, mimo menu a sitemap.
Data jsou vymyšlená. Spuštění: python3 nahled/build_nahled.py  → nahled/stred/{a,b,c,d}.html"""
import html, os

OUT = os.path.join(os.path.dirname(__file__), 'stred')
A = '../../assets'
CZ = '../../cz'

def img(proj, n, size='medium'):
    return f'{A}/images/{proj}/{size}/{proj.lower()}-{n}-{size}.jpg'

GAFU, CH, LUDO, DOTA = 'Changeling-gafu', 'Changeling', 'Ludomancer', 'Make-your-dreams-come-backyard-dota'
SKEL, BOAR, ESC, SHAD = 'Skeleton-episode-two-of-the-euromedieval-saga', 'The-boar-attack-the-first-episode-of-the-euro-medieval-saga', 'Escape-a-search-for-elves-in-the-age-of-computer-games', 'In-the-shadows-of-the-main-character'

# ---------- společná data (vymyšlená) ----------
TYPES = [('dilna', 'Dílna'), ('hra', 'Hra'), ('trn', 'TRN'), ('text', 'Text'), ('vystava', 'Výstava'), ('vyzkum', 'Výzkum')]
TL = dict(TYPES)

LOG = [  # datum, měsíc, typ, titulek, text, obrázek, odkaz
    ('14. 12.', 'prosinec 2026', 'dilna', 'Točení sádry, druhý pokus',
     'Šablona z překližky, osa z lešenářské trubky. Kruh praskl při sušení u kamen. Příště pomaleji a dál od ohně.', img(GAFU, 13), None),
    ('11. 12.', 'prosinec 2026', 'vystava', 'Měňavec v GAFU, poslední týden',
     'Do 18. 12. Rádio hraje dál i bez nás.', img(GAFU, 7), ('Měňavec (GAFU)', f'{CZ}/projects/menavec-gafu.html')),
    ('8. 12.', 'prosinec 2026', 'hra', 'Mlha jako paměť',
     'Prototyp: hráč vidí jen místa, která si jeho postava pamatuje. Na co dlouho nemyslí, to se znovu zamlží.', img(DOTA, 2), None),
    ('5. 12.', 'prosinec 2026', 'trn', 'Lehčí týden sám od sebe',
     'Když spím pod šest hodin, aplikace navrhne lehčí trénink. Zkouším na sobě třetí týden.', None, None),
    ('2. 12.', 'prosinec 2026', 'vyzkum', 'Huizinga znovu',
     '„Aréna, hrací stůl, magický kruh… zasvěcená místa, kde platí zvláštní pravidla.“ Sádrový kruh v GAFU byl doslova vytočené hřiště.', None, None),
    ('28. 11.', 'listopad 2026', 'text', 'Útěk, deset let poté',
     'Rozepsaný text k Escape. Co z tehdejší otázky platí, když skoro nehraju.', img(ESC, 1), ('Escape', f'{CZ}/work.html')),
    ('21. 11.', 'listopad 2026', 'dilna', 'Kovárna: první oheň',
     'Výheň po letech táhne. Kovadlina jako z Kingdom Come. Plech na brnění zatím jen ohýbám za studena.', None, None),
    ('14. 11.', 'listopad 2026', 'vyzkum', 'Podvržené dítě',
     'Měňavec v lidových pověstech: dítě, které pláče jinak. Výpisky z Českého lidu, ročníky 1890–1910.', None, None),
    ('6. 11.', 'listopad 2026', 'hra', 'Ludomancer: zvuk kostek',
     'Nahráno čtyřicet hodů na sádru, dřevo a plech. Sádra zní nejvíc jako osud.', img(LUDO, 4), None),
    ('30. 10.', 'říjen 2026', 'vystava', 'Instalace v Ostravě',
     'Tři dny tažení a točení na místě s Romanem Štětinou a Martinem Netočným.', img(GAFU, 12), None),
    ('19. 10.', 'říjen 2026', 'trn', 'Verze 0.9',
     'Plán se přizpůsobí tomu, co člověk opravdu odcvičil, ne tomu, co měl.', None, None),
    ('3. 10.', 'říjen 2026', 'text', 'Hra jako únik, přednáška',
     'Dvacet minut pro první ročník. Nejvíc otázek bylo na to, proč jsem přestal hrát.', img(SHAD, 2), None),
]

THREADS = [  # otázka, [(datum, druh, text, obrázek, odkaz)]
    ('Co si přinášíme zpátky z jiných světů?', [
        ('28. 11. 2026', 'text', 'Útěk, deset let poté. Rozepsáno.', None, None),
        ('3. 10. 2026', 'poznámka', 'Studenti se neptali na hry, ale na to, proč jsem přestal hrát.', None, None),
        ('2019', 'zdroj', 'Adam Budak: „suspended between the unlimited fantasy of a computer game and the unruled laws of imagination“.', None, None),
        ('2015', 'práce', 'Escape: The Search for Elves in the Age of Computer Games', img(ESC, 1), ('Escape', f'{CZ}/work.html')),
    ]),
    ('Měňavec', [
        ('11. 12. 2026', 'práce', 'Měňavec (GAFU), do 18. 12.', img(GAFU, 7), ('Měňavec (GAFU)', f'{CZ}/projects/menavec-gafu.html')),
        ('14. 11. 2026', 'zdroj', 'Český lid 1890–1910: podvržené dítě, které pláče jinak. Matka ho pozná podle hlasu, ne podle tváře.', None, None),
        ('2024', 'práce', 'Měňavec', img(CH, 2), ('Měňavec', f'{CZ}/projects/menavec.html')),
    ]),
    ('Kruh', [
        ('14. 12. 2026', 'obraz', 'Točení sádry, druhý pokus. Praskl u kamen.', img(GAFU, 13), None),
        ('2. 12. 2026', 'zdroj', 'Johan Huizinga, Homo ludens: aréna, hrací stůl, magický kruh.', None, None),
        ('6. 11. 2026', 'poznámka', 'Kostka hozená na sádrový kruh zní jinak než na stole.', None, None),
    ]),
    ('Tělo jako postava', [
        ('5. 12. 2026', 'TRN', 'Lehčí týden sám od sebe, když málo spím.', None, None),
        ('19. 10. 2026', 'TRN', 'Verze 0.9: plán podle toho, co člověk opravdu odcvičil.', None, None),
        ('2026', 'poznámka', 'Statistiky postavy ve hře a čísla v tréninkovém deníku se čtou stejně. Jen ty druhé bolí.', None, None),
    ]),
    ('Eurostředověk', [
        ('21. 11. 2026', 'poznámka', 'Kovárna: první oheň.', None, None),
        ('2024', 'práce', 'Kostlivec, druhá epizoda eurostředověké ságy', img(SKEL, 1), ('Eurostředověká sága', f'{CZ}/work.html')),
        ('2023', 'práce', 'Útok kance, první epizoda', img(BOAR, 2), None),
    ]),
]

NOW = ['Kovárna v Uhlířských Janovicích, první zima.', 'Sádrové kruhy a jejich praskání.',
       'Hra o mlze, která je pamětí.', 'Trénink podle aplikace, kterou si stavím.']

WIP = [  # název, druh, fáze 0–3, poznámka, datum, obrázek
    ('Mlha', 'hra', 1, 'Prototyp: vidíš jen to, co si postava pamatuje.', '8. 12. 2026', img(DOTA, 2, 'thumbnail')),
    ('Kruhy', 'socha', 2, 'Druhý pokus praskl u kamen.', '14. 12. 2026', img(GAFU, 13, 'thumbnail')),
    ('TRN', 'aplikace', 2, 'Verze 0.9, zkouším na sobě.', '5. 12. 2026', None),
    ('Útěk, deset let poté', 'text', 1, 'Rozepsáno, asi polovina.', '28. 11. 2026', img(ESC, 1, 'thumbnail')),
    ('Brnění', 'eurostředověká sága', 0, 'Plech jen za studena.', '21. 11. 2026', None),
    ('Pražírna', 'sen', 0, '', '2026', None),
]
STAGES = ['nápad', 'skica', 'stavba', 'hotovo']

FRAGS = [  # obrázek nebo text, popisek, datum
    (img(GAFU, 13), 'sádra praskla', '14. 12.'),
    ('„Aréna, hrací stůl, magický kruh.“', 'Huizinga', '2. 12.'),
    (img(GAFU, 7), 'rádio', '11. 12.'),
    (img(DOTA, 2), 'mlha', '8. 12.'),
    (img(SKEL, 3), 'Kostlivec', '2024'),
    ('Dítě, které pláče jinak.', 'Český lid', '14. 11.'),
    (img(LUDO, 4), 'kostky', '6. 11.'),
    (img(GAFU, 12), 'tažení', '30. 10.'),
    ('Na co postava dlouho nemyslí, to se zamlží.', 'Mlha', '8. 12.'),
    (img(GAFU, 16), 'Hodiny kresby', '28. 10.'),
    (img(LUDO, 7), 'Ludomancer', '2. 10.'),
    (img(BOAR, 2), 'kanec', '2023'),
    ('6 h spánku → lehčí týden', 'TRN', '5. 12.'),
    (img(GAFU, 15), 'kvádr', '29. 10.'),
    (img(SHAD, 2), 'stíny', '3. 10.'),
]

# ---------- šablona ----------
def page(slug, title, alt, body, extra_css='', script=''):
    return f'''<!DOCTYPE html>
<html lang="cs">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="robots" content="noindex, nofollow">
  <title>{title} – náhled</title>
  <link rel="icon" href="/favicon.ico" sizes="48x48">
  <link rel="stylesheet" href="{A}/css/style.css">
  <style>
    .nv-meta {{ font-size: 13px; color: #666; margin-bottom: 4px; }}
    .nv-title {{ font-family: times_b16, serif; font-weight: bold; margin-bottom: 4px; font-size: 16px; }}
    @media (max-width: 768px) {{ .nv-title {{ font-size: 19px; }} }}
    .nv-img {{ display: block; max-width: 100%; max-height: 380px; margin-top: 8px; border: 1px solid var(--retro-border); }}
    .nv-row .body-text a {{ margin-top: 8px; }}
{extra_css}
  </style>
</head>
<body class="work-page">
  <div class="rain-container" id="rainContainer"></div>
  <nav class="nav-area">
    <table class="nav-table" cellspacing="1" cellpadding="0">
      <tr>
        <td class="nav-cell"><a href="{CZ}/work.html" class="nav-link"><img src="{A}/gif_intro/Lightningfast1.gif" alt="Práce" class="nav-gif"></a></td>
        <td class="nav-cell"><a href="{slug}.html" class="nav-link"><img src="{A}/gif_intro/rollingpin_rolling_lg_clr.gif" alt="{alt}" class="nav-gif"></a></td>
        <td class="nav-cell"><a href="{CZ}/about.html" class="nav-link"><img src="{A}/gif_intro/anm_torch.gif" alt="O mně" class="nav-gif"></a></td>
      </tr>
    </table>
{body[0]}
  </nav>
{body[1]}
  <script src="{A}/js/about.js"></script>
{script}
</body>
</html>
'''

e = html.escape

def link(l):
    return f'<a href="{l[1]}">{e(l[0])}</a>' if l else ''

# ---------- A: Log, jeden proud s filtrem ----------
def variant_a():
    filt = '\n'.join(f'          <td class="filter-cell" data-filter="{k}">{v}</td>' for k, v in TYPES)
    nav = f'''    <div class="filter-table-wrapper">
      <table class="filter-table" cellspacing="1" cellpadding="0">
        <tr>
          <td class="filter-cell active" data-filter="all">Vše</td>
{filt}
        </tr>
      </table>
    </div>'''
    rows, month = [], None
    for d, m, t, ti, tx, im, ln in LOG:
        if m != month:
            month = m
            rows.append(f'    <tr class="nv-month"><td class="year-cell">&gt; {m}</td></tr>')
        pic = f'<img class="nv-img" src="{im}" alt="{e(ti)}" loading="lazy">' if im else ''
        rows.append(f'''    <tr class="nv-row" data-type="{t}">
      <td class="content-cell">
        <div class="nv-meta">{d} · {TL[t]}</div>
        <div class="nv-title">{e(ti)}</div>
        <div class="body-text">{e(tx)}{pic}{link(ln)}</div>
      </td>
    </tr>''')
    main = '  <table class="projects-table" cellspacing="1" cellpadding="0">\n' + '\n'.join(rows) + '\n  </table>'
    script = '''  <script>
  document.querySelectorAll('.filter-cell').forEach(c => c.addEventListener('click', () => {
    document.querySelectorAll('.filter-cell').forEach(x => x.classList.remove('active')); c.classList.add('active');
    const f = c.dataset.filter; let last = null, any = false;
    document.querySelectorAll('.projects-table tr').forEach(r => {
      if (r.classList.contains('nv-month')) { if (last) last.style.display = any ? '' : 'none'; last = r; any = false; return; }
      const show = f === 'all' || r.dataset.type === f; r.style.display = show ? '' : 'none'; if (show) any = true;
    });
    if (last) last.style.display = any ? '' : 'none';
  }));
  </script>'''
    return page('a', 'Log', 'Log', (nav, main), '', script)

# ---------- B: Výzkum, vlákna-otázky ----------
def variant_b():
    rows = []
    for i, (q, frags) in enumerate(THREADS):
        sec = f't{i}'
        rows.append(f'''    <tr>
      <td class="content-cell">
        <div class="section-header-with-toggle">
          <div class="section-header">{e(q)} <span class="nv-count">{len(frags)}</span></div>
          <button class="toggle-button" data-section="{sec}">▼</button>
        </div>
      </td>
    </tr>''')
        for d, kind, tx, im, ln in frags:
            pic = f'<img class="nv-img" src="{im}" alt="{e(tx)}" loading="lazy">' if im else ''
            body = f'<div class="quote">{e(tx)}</div>' if kind == 'zdroj' else f'<div class="body-text">{e(tx)}{pic}{link(ln)}</div>'
            rows.append(f'''    <tr data-section="{sec}" class="nv-row">
      <td class="content-cell nv-frag">
        <div class="nv-meta">{d} · {kind}</div>
        {body}
      </td>
    </tr>''')
    main = '  <table class="projects-table" cellspacing="1" cellpadding="0">\n' + '\n'.join(rows) + '\n  </table>'
    css = '''    .nv-count { font-weight: normal; color: #888; font-size: 13px; margin-left: 6px; }
    .nv-frag { padding-left: 28px; }
    @media (max-width: 768px) { .nv-frag { padding-left: 16px; } }'''
    script = '''  <script>document.addEventListener('DOMContentLoaded', () => setTimeout(() => document.querySelector('.toggle-button')?.click(), 0));</script>'''
    return page('b', 'Výzkum', 'Výzkum', ('', main), css, script)

# ---------- C: Dílna, teď + rozpracované ve fázích ----------
def variant_c():
    now = '<br>\n          '.join(e(x) for x in NOW)
    rows = [f'''    <tr><td class="content-cell"><div class="section-header">Teď</div></td></tr>
    <tr>
      <td class="content-cell">
        <div class="body-text">
          {now}
        </div>
        <div class="nv-meta" style="margin-top:8px">14. 12. 2026</div>
      </td>
    </tr>
    <tr><td class="content-cell"><div class="section-header">Na stole</div></td></tr>''']
    for name, kind, st, note, d, th in WIP:
        stages = ''.join(f'<td class="nv-st{" on" if i <= st else ""}">{s}</td>' for i, s in enumerate(STAGES))
        pic = f'<img class="nv-th" src="{th}" alt="{e(name)}" loading="lazy">' if th else '<div class="nv-th nv-empty">▓</div>'
        rows.append(f'''    <tr class="nv-row">
      <td class="content-cell">
        <div class="nv-wip">
          <div class="nv-wip-text">
            <div class="nv-title">{e(name)} <span class="nv-kind">{e(kind)}</span></div>
            <table class="nv-stages" cellspacing="1" cellpadding="0"><tr>{stages}</tr></table>
            <div class="body-text">{e(note)}</div>
            <div class="nv-meta">{d}</div>
          </div>
          {pic}
        </div>
      </td>
    </tr>''')
    main = '  <table class="projects-table" cellspacing="1" cellpadding="0">\n' + '\n'.join(rows) + '\n  </table>'
    css = '''    .nv-wip { display: flex; gap: 14px; align-items: flex-start; justify-content: space-between; }
    .nv-wip-text { flex: 1; min-width: 0; }
    .nv-kind { font-weight: normal; color: #666; font-size: 13px; margin-left: 6px; }
    .nv-stages { border-spacing: 2px; margin: 6px 0; }
    .nv-st { font-size: 12px; padding: 2px 8px; color: #999; border: 1px inset var(--retro-button-bg); background: var(--retro-bg); }
    .nv-st.on { color: #000; background: var(--retro-button-bg, #c0c0c0); border-style: outset; font-weight: bold; }
    .nv-th { width: 120px; height: 90px; object-fit: cover; border: 1px solid var(--retro-border); flex: none; }
    .nv-empty { display: flex; align-items: center; justify-content: center; color: #999; font-size: 28px; background: var(--retro-bg); }
    @media (max-width: 768px) { .nv-th { width: 84px; height: 64px; } .nv-st { padding: 2px 5px; font-size: 11px; } }'''
    return page('c', 'Dílna', 'Dílna', ('', main), css, '')

# ---------- D: Fragmenty, mřížka bez textu ----------
def variant_d():
    tiles = []
    for i, (src, cap, d) in enumerate(FRAGS):
        inner = f'<img src="{src}" alt="{e(cap)}" loading="lazy">' if src.startswith('../') else f'<div class="nv-txt">{e(src)}</div>'
        tiles.append(f'      <figure class="nv-tile" data-i="{i}">{inner}<figcaption>{d} · {e(cap)}</figcaption></figure>')
    main = '''  <table class="projects-table" cellspacing="1" cellpadding="0"><tr><td class="content-cell">
    <div class="nv-grid">
''' + '\n'.join(tiles) + '''
    </div>
  </td></tr></table>
  <div class="nv-modal" id="nvModal"><div class="nv-modal-in"></div></div>'''
    css = '''    .nv-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
    .nv-tile { margin: 0; cursor: pointer; }
    .nv-tile img, .nv-txt { width: 100%; aspect-ratio: 1; object-fit: cover; display: block; border: 2px outset var(--retro-button-bg); box-sizing: border-box; }
    .nv-txt { display: flex; align-items: center; justify-content: center; text-align: center; padding: 12px; font-family: times_b16, serif; font-size: 15px; background: #e8e5de; }
    .nv-tile figcaption { font-size: 12px; color: #666; margin-top: 3px; }
    .nv-modal { display: none; position: fixed; inset: 0; background: rgba(0,0,0,.8); z-index: 9999; align-items: center; justify-content: center; padding: 20px; }
    .nv-modal.open { display: flex; }
    .nv-modal-in { max-width: 900px; width: 100%; text-align: center; color: #fff; font-family: times_b16, serif; }
    .nv-modal-in img { max-width: 100%; max-height: 80vh; }
    .nv-modal-in .nv-txt { aspect-ratio: auto; min-height: 200px; color: #000; font-size: 22px; }
    @media (max-width: 768px) { .nv-grid { grid-template-columns: repeat(2, 1fr); gap: 8px; } }'''
    script = '''  <script>
  const m = document.getElementById('nvModal'), mi = m.querySelector('.nv-modal-in');
  document.querySelectorAll('.nv-tile').forEach(t => t.addEventListener('click', () => {
    const im = t.querySelector('img'), tx = t.querySelector('.nv-txt');
    mi.innerHTML = (im ? '<img src="' + im.src.replace('/thumbnail/', '/medium/') + '">' : '<div class="nv-txt">' + tx.innerHTML + '</div>')
      + '<div style="margin-top:8px">' + t.querySelector('figcaption').innerHTML + '</div>';
    m.classList.add('open');
  }));
  m.addEventListener('click', () => m.classList.remove('open'));
  </script>'''
    return page('d', 'Fragmenty', 'Fragmenty', ('', main), css, script)

os.makedirs(OUT, exist_ok=True)
for slug, fn in [('a', variant_a), ('b', variant_b), ('c', variant_c), ('d', variant_d)]:
    open(os.path.join(OUT, f'{slug}.html'), 'w').write(fn())
print('ok')
