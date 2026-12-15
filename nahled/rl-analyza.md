# Research + Log: co stránka potřebuje (Omniweb, 15. 12. 2026)

## Kdo přijde a co hledá
1. **Člověk ze sítí (IG, X), nejčastěji v telefonu.** Přijde přes odkaz na jeden zápis, ne na rozcestník. Proto je nejdůležitější stránka jednoho zápisu: musí se dobře číst v telefonu, jedním řádkem říct, čí je, a nabídnout další krok: další zápis a sledování.
2. **Kurátor, galerista, novinář (z Googlu nebo ze stránky O mně).** Chce rychle pochopit okruh zájmů. Potřebuje vidět články (Research) hned nahoře a u každého odkaz na související díla v Pracích.
3. **Člověk, který se vrací.** Chce vidět, co je nového: proud seřazený podle data a RSS.
4. **Viktor jako autor.** Log má vycházet aspoň jednou týdně, takže jeden zápis musí stát skoro nic: datum, zdroj, jedna až tři věty, případně obrázek. Článek vzniká déle a je ho málo.

## Co z toho plyne
- **Dva druhy obsahu se liší rytmem i velikostí** (Caulfield: zahrada a proud). Research je málo, roste pomalu a má zůstat vidět. Log je hodně, je krátký a rychle stárne. Výchozí pohled proto ukáže 1–2 nejnovější články a pod nimi proud.
- **Záložky musí mít vlastní adresu:** `#research` a `#log` na náhledu, ve stavbě samostatné stránky. Odkaz pak vede přímo do Logu.
- **Zápis v Logu nepotřebuje titulek.** Je jako příspěvek na X: komentář a zdroj (název – doména). Adresa vznikne z data a krátkého slova.
- **Výzva ke sledování** stojí na konci každého zápisu a dole na rozcestníku jako jeden řádek: Instagram · X · RSS. Bez vysvětlování.
- **POSSE:** zápis vyjde nejdřív na webu. Agent pak připraví verzi pro IG nebo X a Viktor ji schválí na stole. Po zveřejnění dostane zápis na webu řádek „Také na X / Instagramu“. Nic se neodesílá samo.
- **Jazyk:** zápis vychází v jazyce, ve kterém ho Viktor napíše, a nepřekládá se. Rozcestník je v cz i en a ukazuje všechny zápisy, u každého je zkratka jazyka. Návrh, rozhodne Viktor.
- **Styl webu zůstává:** šedé tabulky, písmo Times, menu dole v telefonu, žádný úvodní text.

## Technika (pro stavbu)
- **Adresy:** `/research/<slug>.html` a `/log/<rrrr-mm-dd>-<slug>.html`, mimo `/cz` a `/en`, protože zápis má jeden jazyk. Rozcestník bude na `/cz/progress.html` a `/en/progress.html` (prostřední položka menu), případně se přejmenuje.
- **Odběr:** Atom feedy `/research.xml`, `/log.xml` a `/feed.xml` (obojí), plus `<link rel="alternate">` v hlavičce.
- **Strukturovaná data:** `BlogPosting` (autor je Person `#person`), u nálezu `isBasedOn` = zdroj. Zápisy půjdou do sitemap.
- **Generátor:** nový krok v `build_smart.py`, podle stejného vzoru jako stránky děl.

## Jak Viktor zápis vloží (návrh, od nejlehčího)
1. **Log z telefonu:** odkaz a jednu až tři věty pošle do chatu (nebo později přes formulář „Nový zápis“ v Kompasu). Agent z toho udělá soubor a na stůl dá náhled. Viktor klikne Schválit a agent zápis nasadí. Text je doslova Viktorův, agent ho jen zařadí.
2. **Článek:** stránka v Logsequ (`logseq-data/pages`) s vlastnostmi `type:: research`, `date::` a `lang::`. Je to stejná cesta, jakou už vznikají stránky děl. Agent ho sestaví a nasadí po schválení na stole.
3. Kdo chce, může rovnou psát markdown soubor do `zapisy/log/` a `zapisy/research/`. Formát je stejný a agent ho jen sestaví.

## Data v náhledech
Jen skutečné kousky:
- záměr Měňavec pro Sochu?! 2027 (úryvek jako článek);
- Útěk (Klima n° 05, 2022);
- Měňavec v GAFU;
- nahrávka Měňavce na SoundCloudu;
- Viktorův příspěvek na X o Halo 2 (14. 9. 2022);
- Ludomancer ve sbírce GHMP.

Kde Viktorův text chybí, je zjevný zástupný text ▒.
