#!/usr/bin/env python3
"""
Aggiunge al sito i numeri nuovi pubblicati su Beehiiv, leggendo il feed RSS,
e aggiorna l'elenco degli episodi del podcast (contenuti/podcast.json).

- non tocca mai i numeri già presenti (titoli e testi corretti a mano restano);
- un numero nuovo entra con il tema vuoto: lo si assegna in contenuti/temi.csv;
- il podcast si legge dal suo feed (impostazioni.json → feed_podcast): ogni episodio
  di The Bridge si aggancia al suo numero grazie al link /numeri/<slug>/ dell'episodio;
- gira da solo ogni ora su GitHub (.github/workflows/sito.yml).

Uso:
    python3 aggiorna_da_beehiiv.py           aggiunge i numeri nuovi
    python3 aggiorna_da_beehiiv.py prova     mostra cosa farebbe, senza scrivere nulla
"""
import email.utils
import json
import os
import re
import sys
import urllib.parse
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


def leggi_feed(url, variabile_prova="TB_FEED_FILE"):
    prova_locale = os.environ.get(variabile_prova)  # solo per prove
    if prova_locale:
        return Path(prova_locale).read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": "TheBridge-sito/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
PODCAST_JSON = RADICE / "contenuti" / "podcast.json"


def titolo_breve(titolo):
    """'The Bridge · Chi paga il vaccino (31 agosto 2026)' -> 'Chi paga il vaccino'."""
    t = re.sub(r"^(The Bridge|Il Referto)\s*·\s*", "", titolo)
    return re.sub(r"\s*\(\d{1,2} \w+ \d{4}\)\s*$", "", t).strip()


def aggiorna_podcast(imp, prova):
    """Riscrive contenuti/podcast.json con gli episodi del feed del podcast.
    Il file cambia solo se cambia qualcosa (così GitHub non salva modifiche inutili)."""
    url = imp.get("feed_podcast", "").strip()
    if not url:
        print("Podcast: feed_podcast non indicato in impostazioni.json, salto.")
        return
    try:
        radice = ET.fromstring(leggi_feed(url, "TB_FEED_PODCAST_FILE"))
    except Exception as e:  # il podcast non deve mai bloccare l'aggiornamento del sito
        print(f"Podcast: feed non raggiungibile ({e}), lascio l'elenco com'è.")
        return
    episodi = []
    for item in radice.iter("item"):
        titolo = (item.findtext("title") or "").strip()
        link = urllib.parse.urlsplit((item.findtext("link") or "").strip())
        link_pulito = urllib.parse.urlunsplit((link.scheme, link.netloc, link.path, "", ""))
        m = re.fullmatch(r"/numeri/([a-z0-9-]+)/?", link.path) if link.netloc.endswith("thebridgemedia.it") else None
        allegato = item.find("enclosure")
        if allegato is None or not allegato.get("url"):
            continue
        data = email.utils.parsedate_to_datetime(item.findtext("pubDate")).astimezone(ROMA).date()
        try:
            durata = int(float(item.findtext(ITUNES + "duration") or 0))
        except ValueError:
            durata = 0
        episodi.append({
            "serie": "Il Referto" if titolo.startswith("Il Referto") else "The Bridge",
            "titolo": titolo_breve(titolo),
            "titolo_completo": titolo,
            "data": data.isoformat(),
            "durata": durata,
            "mp3": allegato.get("url"),
            "byte": int(allegato.get("length") or 0),
            "slug": m.group(1) if m else "",
            "link": link_pulito,
        })
    episodi.sort(key=lambda e: (e["data"], e["titolo"]), reverse=True)
    nuovo = json.dumps(episodi, ensure_ascii=False, indent=2) + "\n"
    vecchio = PODCAST_JSON.read_text(encoding="utf-8") if PODCAST_JSON.exists() else ""
    agganciati = sum(1 for e in episodi if e["slug"])
    if nuovo == vecchio:
        print(f"Podcast: nessuna novità ({len(episodi)} episodi, {agganciati} agganciati a un numero).")
        return
    print(f"{'(prova) ' if prova else ''}Podcast: {len(episodi)} episodi, {agganciati} agganciati a un numero del sito.")
    if not prova:
        PODCAST_JSON.write_text(nuovo, encoding="utf-8")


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
    aggiorna_podcast(imp, prova)


if __name__ == "__main__":
    main()
