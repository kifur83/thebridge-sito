#!/usr/bin/env python3
"""
Aggiunge al sito i numeri nuovi pubblicati su Beehiiv, leggendo il feed RSS.

- non tocca mai i numeri già presenti (titoli e testi corretti a mano restano);
- un numero nuovo entra con il tema vuoto: lo si assegna in contenuti/temi.csv;
- gira da solo ogni ora su GitHub (.github/workflows/sito.yml).

Uso:
    python3 aggiorna_da_beehiiv.py           aggiunge i numeri nuovi
    python3 aggiorna_da_beehiiv.py prova     mostra cosa farebbe, senza scrivere nulla
"""
import email.utils
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timezone, timedelta
from pathlib import Path

from beehiiv import corpo_beehiiv, pulisci, titolo_pulito, tutto_maiuscolo

RADICE = Path(__file__).resolve().parent
NUMERI = RADICE / "contenuti" / "numeri"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
CREATOR = "{http://purl.org/dc/elements/1.1/}creator"
ROMA = timezone(timedelta(hours=1))  # basta per ricavare il giorno di uscita (di mattina)


def leggi_feed(url):
    prova_locale = os.environ.get("TB_FEED_FILE")  # solo per prove
    if prova_locale:
        return Path(prova_locale).read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": "TheBridge-sito/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main():
    prova = len(sys.argv) > 1 and sys.argv[1] == "prova"
    imp = json.loads((RADICE / "impostazioni.json").read_text(encoding="utf-8"))
    rinomina = imp.get("rinomina_slug", {})
    presenti = {json.loads(f.read_text(encoding="utf-8"))["slug"] for f in NUMERI.glob("*.json")}

    radice = ET.fromstring(leggi_feed(imp["feed_beehiiv"]))
    nuovi = 0
    for item in radice.iter("item"):
        link = (item.findtext("link") or "").strip().rstrip("/")
        slug_beehiiv = link.rsplit("/", 1)[-1]
        slug = rinomina.get(slug_beehiiv, slug_beehiiv)
        if not slug or slug in presenti:
            continue
        titolo_orig = (item.findtext("title") or "").strip()
        data_pub = email.utils.parsedate_to_datetime(item.findtext("pubDate")).astimezone(ROMA).date()
        contenuto = item.findtext(CONTENT) or ""
        d = {
            "slug": slug,
            "titolo": titolo_pulito(titolo_orig),
            "titolo_originale": titolo_orig,
            "sottotitolo": (item.findtext("description") or "").strip(),
            "data": data_pub.isoformat(),
            "autore": (item.findtext(CREATOR) or "").strip() or "Salvatore Strano",
            "beehiiv_url": link,
            "html": pulisci(corpo_beehiiv(contenuto)),
        }
        avviso = "  ATTENZIONE: titolo tutto in maiuscolo, da correggere a mano" if tutto_maiuscolo(titolo_orig) else ""
        print(f"{'(prova) ' if prova else ''}NUOVO  {d['data']}  {slug}  ->  {d['titolo']}{avviso}")
        if not d["html"]:
            print("  ATTENZIONE: testo vuoto nel feed, numero saltato")
            continue
        if not prova:
            (NUMERI / f"{d['data']}-{slug}.json").write_text(
                json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        nuovi += 1
    print(f"Numeri nuovi: {nuovi}" + (" (nessun file scritto: modalità prova)" if prova else ""))


if __name__ == "__main__":
    main()
