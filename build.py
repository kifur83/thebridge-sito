#!/usr/bin/env python3
"""
Generatore del sito di The Bridge (thebridgemedia.it).

Cosa fa: prende i testi in "contenuti", li mette dentro i modelli grafici
in "modelli" e scrive il sito finito nella cartella "_site".

Uso:
    python3 build.py              genera il sito in _site
    python3 build.py anteprima    genera il sito e lo apre su http://localhost:8000

Usa solo Python standard: non serve installare nulla.
La cartella _site si rigenera da zero ogni volta: non modificarla a mano.
"""
import csv
import datetime
import html
import json
import os
import re
import shutil
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RADICE = Path(__file__).resolve().parent
CONTENUTI = RADICE / "contenuti"
MODELLI = RADICE / "modelli"
RISORSE = RADICE / "risorse"
DOWNLOADS = RADICE / "downloads"  # file da scaricare, pubblicati in /downloads/
# cartella di uscita (si può cambiare solo per prove, con la variabile TB_USCITA)
USCITA = Path(os.environ.get("TB_USCITA", RADICE / "_site"))

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
# I temi dell'archivio si decidono in impostazioni.json → "temi" (questa è solo la riserva).
TEMI = ["Normativa", "Medicina del lavoro", "Sentenze",
        "Valutazione dei rischi", "Ricerca", "Dal mondo"]

DA_COMPLETARE = []


def segnala(cosa):
    if cosa not in DA_COMPLETARE:
        DA_COMPLETARE.append(cosa)


# ---------------------------------------------------------------- modelli

def modello(nome_modello, /, **valori):
    """Riempie un modello: {{x}} inserisce testo (sicuro), {{{x}}} inserisce HTML."""
    testo = (MODELLI / nome_modello).read_text(encoding="utf-8")

    def sostituisci(m):
        grezzo = m.group(1) is not None
        chiave = (m.group(1) or m.group(2)).strip()
        if chiave not in valori:
            raise KeyError(f"Nel modello {nome_modello} manca il valore '{chiave}'")
        v = valori[chiave]
        v = "" if v is None else str(v)
        return v if grezzo else html.escape(v)

    return re.sub(r"\{\{\{(.+?)\}\}\}|\{\{(.+?)\}\}", sostituisci, testo)


_impronte = {}


def con_versione(contenuto):
    """Aggiunge ?v=<impronta> agli indirizzi di immagini, stile e script.
    Se un file cambia, cambia l'impronta e il browser lo riscarica invece di usare la copia vecchia."""
    import hashlib

    def sostituisci(m):
        percorso = m.group(0)
        if percorso not in _impronte:
            file = RADICE / percorso.lstrip("/")
            if not file.is_file():
                return percorso
            _impronte[percorso] = hashlib.sha1(file.read_bytes()).hexdigest()[:8]
        return f"{percorso}?v={_impronte[percorso]}"

    return re.sub(r"/risorse/[\w./-]+\.(?:css|js|jpg|jpeg|png|webp|svg)(?![\w?])", sostituisci, contenuto)


def scrivi(percorso, contenuto):
    if percorso.endswith(".html"):
        contenuto = con_versione(contenuto)
    file = USCITA / percorso
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(contenuto, encoding="utf-8")


# ---------------------------------------------------------------- date

def data_lunga(d):
    return f"{GIORNI[d.weekday()]} {d.day} {MESI[d.month - 1]} {d.year}"


def data_breve(d):
    return d.strftime("%d.%m.%Y")


# ---------------------------------------------------------------- contenuti

def leggi_json(nome):
    return json.loads((CONTENUTI / nome).read_text(encoding="utf-8"))


def estratto_da_html(testo_html, limite=240):
    for p in re.findall(r"<p[^>]*>(.*?)</p>", testo_html, flags=re.S | re.I):
        pulito = html.unescape(re.sub(r"<[^>]+>", "", p)).strip()
        pulito = re.sub(r"\s+", " ", pulito)
        if len(pulito) > 40:
            if len(pulito) <= limite:
                return pulito
            return pulito[:limite].rsplit(" ", 1)[0] + "…"
    return ""


def carica_temi(slugs_titoli):
    """Legge contenuti/temi.csv (slug;tema;titolo). Aggiunge in fondo i numeri nuovi senza tema."""
    file = CONTENUTI / "temi.csv"
    temi = {}
    righe = []
    if file.exists():
        with file.open(encoding="utf-8-sig", newline="") as f:
            for riga in csv.reader(f, delimiter=";"):
                if not riga or riga[0].strip().lower() == "slug":
                    continue
                righe.append(riga)
                slug = riga[0].strip()
                tema = riga[1].strip() if len(riga) > 1 else ""
                if tema and tema not in TEMI:
                    segnala(f"temi.csv: il tema '{tema}' di '{slug}' non è tra quelli previsti ({', '.join(TEMI)})")
                temi[slug] = tema
    nuovi = [(s, t) for s, t in slugs_titoli if s not in temi]
    if nuovi or not file.exists():
        with file.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["slug", "tema", "titolo (solo promemoria)"])
            for riga in righe:
                w.writerow(riga)
            for s, t in nuovi:
                w.writerow([s, "", t])
                temi[s] = ""
    return temi


def carica_numeri():
    grezzi = []
    for file in sorted((CONTENUTI / "numeri").glob("*.json")):
        d = json.loads(file.read_text(encoding="utf-8"))
        d["_file"] = file.name
        grezzi.append(d)
    temi = carica_temi([(d["slug"], d["titolo"]) for d in grezzi])
    for d in grezzi:
        d["data_obj"] = datetime.date.fromisoformat(d["data"])
        d.setdefault("autore", "Salvatore Strano")
        d.setdefault("sottotitolo", "")
        d["tema"] = temi.get(d["slug"], "") or d.get("tema", "")
        if not d.get("estratto"):
            d["estratto"] = estratto_da_html(d.get("html", ""))
    senza_tema = [d for d in grezzi if not d["tema"]]
    if senza_tema:
        segnala(f"{len(senza_tema)} numeri senza tema: si assegna in contenuti/temi.csv")
    esempi = [d for d in grezzi if d.get("esempio")]
    if esempi:
        segnala(f"{len(esempi)} numeri di ESEMPIO, da sostituire con l'importazione (fase 2)")
    grezzi.sort(key=lambda d: d["data_obj"])
    for i, d in enumerate(grezzi, 1):
        d.setdefault("numero", i)
    grezzi.reverse()  # dal più recente
    return grezzi


def carica_podcast():
    """Episodi del podcast (contenuti/podcast.json, scritto da aggiorna_da_beehiiv.py).
    Gli mp3 restano sui server di Beehiiv: qui ci sono solo i loro indirizzi."""
    file = CONTENUTI / "podcast.json"
    if not file.exists():
        segnala("Podcast: manca contenuti/podcast.json (lo crea python3 aggiorna_da_beehiiv.py)")
        return []
    episodi = json.loads(file.read_text(encoding="utf-8"))
    for e in episodi:
        e["data_obj"] = datetime.date.fromisoformat(e["data"])
    return episodi


def durata_leggibile(secondi):
    return f"{max(1, round(secondi / 60))} min" if secondi else ""


def lettore_audio(ep):
    """Lettore audio semplice. preload="none": il browser non contatta Beehiiv
    finché chi legge non preme play."""
    nome = ep["slug"] or ep["titolo"][:60]
    return (f'<audio controls preload="none" src="{html.escape(ep["mp3"])}" '
            f'data-episodio="{html.escape(nome)}">'
            f'<a href="{html.escape(ep["mp3"])}">Scarica l\'audio (mp3)</a></audio>')


def link_app_podcast(imp, classe="bottone-contorno"):
    """Pulsanti "Segui su ..." per le app di podcast indicate in impostazioni.json."""
    app = [("Spotify", imp.get("podcast_spotify", "").strip()),
           ("Apple Podcasts", imp.get("podcast_apple", "").strip())]
    out = []
    for nome, url in app:
        if url:
            out.append(f'<a class="{classe}" href="{html.escape(url)}" rel="noopener" '
                       f'data-umami-event="segui-podcast" data-umami-event-app="{html.escape(nome)}">'
                       f'Segui su {nome}</a>')
    if not imp.get("podcast_apple", "").strip():
        segnala("Podcast: link di Apple Podcasts da inserire in impostazioni.json → podcast_apple")
    return out


def iniziali_firma(nome):
    parti = nome.split()
    return f"{parti[0][0]}. {' '.join(parti[1:])}" if len(parti) > 1 else nome


# ---------------------------------------------------------------- pezzi comuni

VOCI_MENU = [
    ("Numeri", "/archivio/", "archivio"),
    ("Podcast", "/podcast/", "podcast"),
    ("Studi e dati", "/studi/", "studi"),
    ("Materiali", "/materiali/", "materiali"),
    ("Le firme", "/firme/", "firme"),
    ("Scrivi per noi", "/firme/#scrivi", "scrivi"),
]


def menu(sezione, ancora="#iscriviti"):
    voci = []
    for etichetta, link, chiave in VOCI_MENU:
        attuale = ' aria-current="page"' if chiave == sezione else ""
        voci.append(f'<a href="{link}"{attuale}>{etichetta}</a>')
    voci.append(f'<a class="menu-iscriviti" href="{ancora}">Iscriviti</a>')
    return "\n".join(voci)


def blocco_iscrizione(imp, variante="fascia"):
    """Blocco "Ricevila ogni lunedì": titolo e testo nostri, campi di Beehiiv.

    Il modulo vero (email, ruolo, consenso, pulsante) lo disegna Beehiiv dentro
    un riquadro: lo stile si cambia dal costruttore di moduli di Beehiiv, non qui.
    """
    modulo_id = imp.get("beehiiv_modulo_id", "").strip()
    if modulo_id and re.fullmatch(r"[0-9a-f-]{36}", modulo_id):
        modulo = ('<div class="iscrizione-beehiiv">'
                  '<script async src="https://subscribe-forms.beehiiv.com/v3/loader.js" '
                  f'data-beehiiv-form="{modulo_id}"></script></div>')
    else:
        modulo = ('<input type="email" placeholder="La tua email" disabled aria-label="La tua email">'
                  '<button type="button" disabled>Iscriviti</button>'
                  '<p class="nota-anteprima">Anteprima: il modulo non è ancora collegato a Beehiiv.</p>')
        segnala("Collegare il modulo di iscrizione a Beehiiv (fase 4): impostazioni.json → beehiiv_modulo_id")
    return modello("parti/iscrizione.html", variante=variante, modulo=modulo)


def pagina(imp, *, titolo, descrizione, percorso, sezione, corpo,
           classe="", iscrizione=True, titolo_completo=None):
    url = imp["url_sito"].rstrip("/") + percorso
    titolo_pagina = titolo_completo or f"{titolo} · The Bridge"
    robots = '<meta name="robots" content="noindex, nofollow">' if imp.get("anteprima") else ""
    return modello(
        "base.html",
        titolo_pagina=titolo_pagina,
        descrizione=descrizione,
        url=url,
        immagine=imp["url_sito"].rstrip("/") + "/risorse/img/condivisione.jpg",
        robots=robots,
        statistiche=statistiche(imp),
        classe=classe,
        menu=menu(sezione, "#iscriviti" if (iscrizione or sezione == "home") else "/#iscriviti"),
        corpo=corpo,
        iscrizione=blocco_iscrizione(imp) if iscrizione else "",
        anno=datetime.date.today().year,
        email=imp["email_redazione"],
        linkedin=link_linkedin(imp),
    )


def statistiche(imp):
    """Script di Umami (statistiche senza cookie). Conta solo sui domini indicati:
    l'anteprima sul PC e quella online nascosta non sporcano i numeri."""
    script = imp.get("umami_script", "").strip()
    sito = imp.get("umami_website_id", "").strip()
    if not (script and sito):
        segnala("Statistiche: inserire umami_script e umami_website_id in impostazioni.json")
        return ""
    domini = imp.get("umami_domini", "").strip()
    attr_domini = f' data-domains="{html.escape(domini)}"' if domini else ""
    return (f'<script defer src="{html.escape(script)}" data-website-id="{html.escape(sito)}"'
            f'{attr_domini}></script>')


def link_linkedin(imp):
    url = imp.get("linkedin_url", "").strip()
    if not url:
        segnala("Indirizzo LinkedIn da inserire in impostazioni.json → linkedin_url")
        return ""
    return f'<a href="{html.escape(url)}" rel="noopener">LinkedIn</a>'


def righe_numeri(numeri):
    out = []
    for d in numeri:
        out.append(modello(
            "parti/riga-numero.html",
            numero=d["numero"], data=data_breve(d["data_obj"]), data_iso=d["data"],
            titolo=d["titolo"], link=f"/numeri/{d['slug']}/",
            firma=iniziali_firma(d["autore"]),
        ))
    return "\n".join(out)


# ---------------------------------------------------------------- pagine

def costruisci_home(imp, numeri):
    direttore = leggi_json("firme.json")[0]
    if direttore.get("foto"):
        foto_direttore = (f'<img src="{html.escape(direttore["foto"])}" alt="{html.escape(direttore["nome"])}" '
                          f'width="120" height="150" loading="lazy">')
    else:
        foto_direttore = '<div class="foto-vuota" aria-hidden="true">Ritratto</div>'
    corpo = modello(
        "home.html",
        foto_direttore=foto_direttore,
        righe=righe_numeri(numeri[:4]),
        totale=len(numeri),
        iscrizione_box=blocco_iscrizione(imp, "riquadro"),
        email=imp["email_redazione"],
    )
    scrivi("index.html", pagina(
        imp, titolo="The Bridge", percorso="/", sezione="home", corpo=corpo,
        classe="pagina-home", iscrizione=False,
        titolo_completo="The Bridge · Il ponte tra le figure della sicurezza",
        descrizione="Newsletter settimanale su salute e sicurezza sul lavoro per medici "
                    "competenti, RSPP e HSE manager. Un tema a settimana, con le fonti accanto.",
    ))


def costruisci_archivio(imp, numeri):
    conteggio = {t: 0 for t in TEMI}
    for d in numeri:
        if d["tema"] in conteggio:
            conteggio[d["tema"]] += 1
    # Un filtro compare solo se ha almeno un numero; se nessun numero ha un tema,
    # la fila dei filtri non compare affatto e resta solo la ricerca.
    temi_usati = [t for t in TEMI if conteggio[t] > 0]
    filtri = []
    if temi_usati:
        filtri.append('<button type="button" class="filtro" data-tema="" aria-pressed="true">Tutti</button>')
        for t in temi_usati:
            filtri.append(f'<button type="button" class="filtro" data-tema="{html.escape(t)}" '
                          f'aria-pressed="false">{html.escape(t)} '
                          f'<span class="conta">{conteggio[t]}</span></button>')

    gruppi = []
    mese_corrente = None
    for d in numeri:
        chiave = (d["data_obj"].year, d["data_obj"].month)
        if chiave != mese_corrente:
            if mese_corrente is not None:
                gruppi.append("</section>")
            etichetta = f"{MESI[chiave[1] - 1].capitalize()} {chiave[0]}"
            gruppi.append(f'<section class="mese"><h2 class="etichetta-mese">{etichetta}</h2>')
            mese_corrente = chiave
        cerca = f"{d['titolo']} {d['sottotitolo']} {d['estratto']} {d['tema']}".lower()
        gruppi.append(modello(
            "parti/voce-archivio.html",
            tema=d["tema"], cerca=cerca, data=data_lunga(d["data_obj"]).capitalize(),
            data_iso=d["data"], numero=d["numero"], titolo=d["titolo"],
            link=f"/numeri/{d['slug']}/", estratto=d["estratto"], autore=d["autore"],
            etichetta_tema=(f'<span class="tema">{html.escape(d["tema"])}</span>' if d["tema"] else ""),
        ))
    if mese_corrente is not None:
        gruppi.append("</section>")

    primo = numeri[-1]["data_obj"] if numeri else None
    dal = f"{MESI[primo.month - 1]} {primo.year}" if primo else ""
    blocco_filtri = ""
    if filtri:
        blocco_filtri = ('<div class="filtri" role="group" aria-label="Filtra per tema">\n'
                         + "\n".join(filtri) + "\n</div>")
    corpo = modello("archivio.html", filtri=blocco_filtri, elenco="\n".join(gruppi),
                    totale=len(numeri), dal=dal)
    scrivi("archivio/index.html", pagina(
        imp, titolo="Tutti i numeri", percorso="/archivio/", sezione="archivio", corpo=corpo,
        classe="pagina-archivio",
        descrizione=f"L'archivio di The Bridge: {len(numeri)} numeri su salute e sicurezza "
                    "sul lavoro, con le fonti in fondo a ciascuno.",
    ))


def blocco_ascolto(imp, ep, autore):
    spotify = imp.get("podcast_spotify", "").strip()
    segui = (f'<a href="{html.escape(spotify)}" rel="noopener" data-umami-event="segui-podcast" '
             f'data-umami-event-app="Spotify">Segui il podcast su Spotify</a> · ') if spotify else ""
    durata = durata_leggibile(ep["durata"])
    return (f'<section class="ascolta" aria-label="Ascolta questo numero">\n'
            f'  <div class="etichetta">Ascolta questo numero{" · " + durata if durata else ""}</div>\n'
            f'  {lettore_audio(ep)}\n'
            f'  <p class="ascolta-nota">Voce sintetica, testo di {html.escape(autore)}. '
            f'{segui}<a href="/podcast/">Tutti gli episodi</a></p>\n'
            f'</section>')


def costruisci_numeri(imp, numeri, episodi):
    per_slug = {e["slug"]: e for e in episodi if e.get("slug")}
    for i, d in enumerate(numeri):
        piu_recente = numeri[i - 1] if i > 0 else None
        precedente = numeri[i + 1] if i + 1 < len(numeri) else None
        nav = []
        if precedente:
            nav.append(f'<a class="nav-prec" href="/numeri/{precedente["slug"]}/"><span>Numero precedente</span>'
                       f'{html.escape(precedente["titolo"])}</a>')
        if piu_recente:
            nav.append(f'<a class="nav-succ" href="/numeri/{piu_recente["slug"]}/"><span>Numero successivo</span>'
                       f'{html.escape(piu_recente["titolo"])}</a>')
        avviso = ""
        if d.get("esempio"):
            avviso = ('<p class="avviso-esempio">Numero di esempio per l\'anteprima grafica: '
                      'verrà sostituito dall\'importazione dei numeri pubblicati.</p>')
        corpo = modello(
            "numero.html",
            avviso=avviso,
            numero=d["numero"],
            tema=(f' · {html.escape(d["tema"])}' if d["tema"] else ""),
            titolo=d["titolo"],
            sottotitolo=(f'<p class="sottotitolo">{html.escape(d["sottotitolo"])}</p>' if d["sottotitolo"] else ""),
            autore=d["autore"],
            data=data_lunga(d["data_obj"]),
            data_iso=d["data"],
            testo=d.get("html", ""),
            navigazione="\n".join(nav),
            ascolto=blocco_ascolto(imp, per_slug[d["slug"]], d["autore"]) if d["slug"] in per_slug else "",
        )
        scrivi(f"numeri/{d['slug']}/index.html", pagina(
            imp, titolo=d["titolo"], percorso=f"/numeri/{d['slug']}/", sezione="archivio",
            corpo=corpo, classe="pagina-numero",
            descrizione=d["sottotitolo"] or d["estratto"],
        ))


def costruisci_podcast(imp, episodi, numeri):
    if not episodi:
        return
    titoli_sito = {d["slug"]: d["titolo"] for d in numeri}
    schede = []
    for e in episodi:
        if e.get("slug") and e["slug"] in titoli_sito:
            leggi = f'<a href="/numeri/{html.escape(e["slug"])}/">Leggi il numero, con le fonti</a>'
        elif e.get("link"):
            leggi = f'<a href="{html.escape(e["link"])}" rel="noopener">Leggi su LinkedIn</a>' \
                if "linkedin.com" in e["link"] else f'<a href="{html.escape(e["link"])}" rel="noopener">Leggi il testo</a>'
        else:
            leggi = ""
        meta = " · ".join(x for x in [e["serie"], data_lunga(e["data_obj"]).capitalize(),
                                       durata_leggibile(e["durata"])] if x)
        schede.append(
            f'<article class="episodio">\n'
            f'  <div class="etichetta">{html.escape(meta)}</div>\n'
            f'  <h2 class="episodio-titolo">{html.escape(e["titolo"])}</h2>\n'
            f'  {lettore_audio(e)}\n'
            f'  <p class="episodio-link">{leggi}</p>\n'
            f'</article>')
    app = link_app_podcast(imp)
    app.append(f'<a class="bottone-contorno" href="{html.escape(imp.get("feed_podcast", ""))}" '
               f'rel="noopener">Feed RSS per le altre app</a>')
    corpo = modello("podcast.html", app="\n    ".join(app), episodi="\n".join(schede),
                    totale=len(episodi))
    scrivi("podcast/index.html", pagina(
        imp, titolo="Il podcast", percorso="/podcast/", sezione="podcast", corpo=corpo,
        classe="pagina-podcast",
        descrizione="The Bridge da ascoltare: ogni numero letto da una voce sintetica, "
                    "più Il Referto. Su Spotify, Apple Podcasts e qui sul sito.",
    ))


def costruisci_studi(imp):
    studi = leggi_json("studi.json")
    schede = []
    for s in studi:
        if s.get("da_completare"):
            segnala(f"Studi e dati: {s['da_completare']}")
        link = ""
        if s.get("link"):
            link = (f'<a class="link-studio" href="{html.escape(s["link"])}" rel="noopener" '
                    f'data-umami-event="apri-studio" data-umami-event-titolo="{html.escape(s["titolo"][:60])}">'
                    f'{html.escape(s.get("etichetta_link", "Apri"))}</a>')
        schede.append(modello(
            "parti/scheda-studio.html",
            tipo=s.get("tipo", ""), titolo=s["titolo"], dove=s.get("dove", ""),
            descrizione=s.get("descrizione", ""), link=link,
            classe=" da-completare" if s.get("da_completare") else "",
        ))
    corpo = modello("studi.html", schede="\n".join(schede))
    scrivi("studi/index.html", pagina(
        imp, titolo="Studi e dati", percorso="/studi/", sezione="studi", corpo=corpo,
        classe="pagina-studi",
        descrizione="Indagini originali e lavori scientifici di The Bridge, con dati in accesso aperto.",
    ))


def peso_leggibile(byte):
    if byte < 1024 * 1024:
        return f"{max(1, round(byte / 1024))} KB"
    return f"{byte / (1024 * 1024):.1f} MB".replace(".", ",")


def costruisci_materiali(imp):
    materiali = leggi_json("materiali.json")
    schede = []
    for m in materiali:
        if m.get("da_completare"):
            segnala(f"Materiali: {m['da_completare']}")
        file = DOWNLOADS / m["file"] if m.get("file") else None
        if file and file.is_file():
            info = f"{m.get('formato', file.suffix.lstrip('.').upper())} · {peso_leggibile(file.stat().st_size)}"
            link = (f'<a class="bottone-scarica" href="/downloads/{html.escape(m["file"])}" download '
                    f'data-umami-event="download" data-umami-event-file="{html.escape(m["file"])}">'
                    f'Scarica</a>')
        else:
            info = m.get("formato", "")
            link = '<span class="in-arrivo">File in arrivo</span>'
            segnala(f"Materiali: manca il file di '{m['titolo']}' (va messo nella cartella downloads/ "
                    f"e indicato in contenuti/materiali.json → file)")
        aggiornato = f"<br>Ultima revisione: {html.escape(m['aggiornato'])}" if m.get("aggiornato") else ""
        schede.append(modello(
            "parti/scheda-materiale.html",
            tipo=m.get("tipo", ""), titolo=m["titolo"], descrizione=m.get("descrizione", ""),
            info=info, aggiornato=aggiornato, link=link,
            classe=" da-completare" if m.get("da_completare") else "",
        ))
    corpo = modello("materiali.html", schede="\n".join(schede))
    scrivi("materiali/index.html", pagina(
        imp, titolo="Materiali da scaricare", percorso="/materiali/", sezione="materiali",
        corpo=corpo, classe="pagina-materiali",
        descrizione="Moduli e fogli di lavoro di The Bridge, da scaricare e usare.",
    ))


def costruisci_firme(imp):
    firme = leggi_json("firme.json")
    schede = []
    for f in firme:
        if f.get("foto"):
            foto = f'<img src="{html.escape(f["foto"])}" alt="{html.escape(f["nome"])}" width="240" height="300">'
        else:
            foto = '<div class="foto-vuota" aria-hidden="true">Ritratto</div>'
            segnala(f"Le firme: manca la foto di {f['nome']} (risorse/img/ e firme.json → foto)")
        schede.append(modello("parti/scheda-firma.html", foto=foto, ruolo=f["ruolo"],
                              nome=f["nome"], bio=f["bio"]))
    regole = leggi_json("regole-scrivi.json")
    if regole.get("da_completare"):
        segnala(f"Scrivi per The Bridge: {regole['da_completare']}")
    voci = "\n".join(f"<li>{html.escape(r)}</li>" for r in regole["regole"])
    corpo = modello("firme.html", schede="\n".join(schede), regole=voci,
                    email=imp["email_redazione"])
    scrivi("firme/index.html", pagina(
        imp, titolo="Le firme", percorso="/firme/", sezione="firme", corpo=corpo,
        classe="pagina-firme",
        descrizione="Chi scrive su The Bridge e come proporre un tema.",
    ))


def costruisci_privacy(imp):
    testo = (CONTENUTI / "privacy.html").read_text(encoding="utf-8")
    if "DA REDIGERE" in testo:
        segnala("Privacy: testo da redigere (contenuti/privacy.html)")
    corpo = modello("privacy.html", testo=testo)
    scrivi("privacy/index.html", pagina(
        imp, titolo="Privacy", percorso="/privacy/", sezione="privacy", corpo=corpo,
        classe="pagina-testo", iscrizione=False,
        descrizione="Informativa sulla privacy di thebridgemedia.it.",
    ))


def costruisci_404(imp):
    scrivi("404.html", pagina(
        imp, titolo="Pagina non trovata", percorso="/404.html", sezione="", classe="pagina-testo",
        corpo=modello("404.html"), iscrizione=False,
        descrizione="Pagina non trovata.",
    ))


def costruisci_reindirizzamenti(imp):
    file = CONTENUTI / "reindirizzamenti.csv"
    if not file.exists():
        return
    with file.open(encoding="utf-8-sig", newline="") as f:
        for riga in csv.reader(f, delimiter=";"):
            if not riga or riga[0].strip().lower() == "vecchio" or len(riga) < 2:
                continue
            vecchio, nuovo = riga[0].strip().strip("/"), riga[1].strip()
            scrivi(f"{vecchio}/index.html", modello(
                "reindirizza.html", nuovo=nuovo,
                url=imp["url_sito"].rstrip("/") + nuovo))


def costruisci_extra(imp, numeri):
    if imp.get("anteprima"):
        scrivi("robots.txt", "User-agent: *\nDisallow: /\n")
    else:
        scrivi("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {imp['url_sito'].rstrip('/')}/sitemap.xml\n")
    base = imp["url_sito"].rstrip("/")
    indirizzi = ["/", "/archivio/", "/podcast/", "/studi/", "/materiali/", "/firme/", "/privacy/"]
    indirizzi += [f"/numeri/{d['slug']}/" for d in numeri]
    voci = "\n".join(f"  <url><loc>{base}{u}</loc></url>" for u in indirizzi)
    scrivi("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + voci + "\n</urlset>\n")
    scrivi(".nojekyll", "")  # dice a GitHub Pages di non rielaborare i file


# ---------------------------------------------------------------- avvio

def adatta_sottocartella(base):
    """Anteprima GitHub Pages in una sottocartella (nomeutente.github.io/repository/):
    aggiunge la sottocartella davanti agli indirizzi che partono da "/".
    Con il dominio thebridgemedia.it GitHub passa una sottocartella vuota e non cambia nulla."""
    base = "/" + base.strip("/")
    if base == "/":
        return
    for file in list(USCITA.rglob("*.html")) + list(USCITA.rglob("*.css")):
        testo = file.read_text(encoding="utf-8")
        testo = re.sub(r'((?:href|src|action|srcset)=")/(?!/)', rf"\1{base}/", testo)
        testo = re.sub(r'(,\s*)/(?=risorse/)', rf"\1{base}/", testo)          # altre voci di srcset
        testo = re.sub(r"(url\()/(?!/)", rf"\1{base}/", testo)                 # font nel CSS
        testo = re.sub(r'(content="\d+;\s*url=)/(?!/)', rf"\1{base}/", testo)  # rimandi automatici
        file.write_text(testo, encoding="utf-8")
    print(f"Indirizzi adattati alla sottocartella {base}/")


def costruisci():
    imp = json.loads((RADICE / "impostazioni.json").read_text(encoding="utf-8"))
    if imp.get("temi"):
        TEMI[:] = imp["temi"]
    if USCITA.exists():
        shutil.rmtree(USCITA)
    USCITA.mkdir()
    shutil.copytree(RISORSE, USCITA / "risorse", ignore=shutil.ignore_patterns("scaricabili"))
    if DOWNLOADS.exists():
        shutil.copytree(DOWNLOADS, USCITA / "downloads", ignore=shutil.ignore_patterns("LEGGIMI.txt"))
    numeri = carica_numeri()
    episodi = carica_podcast()
    costruisci_home(imp, numeri)
    costruisci_archivio(imp, numeri)
    costruisci_numeri(imp, numeri, episodi)
    costruisci_podcast(imp, episodi, numeri)
    costruisci_studi(imp)
    costruisci_materiali(imp)
    costruisci_firme(imp)
    costruisci_privacy(imp)
    costruisci_404(imp)
    costruisci_reindirizzamenti(imp)
    costruisci_extra(imp, numeri)
    adatta_sottocartella(os.environ.get("TB_BASE", ""))

    pagine = len(list(USCITA.rglob("*.html")))
    print(f"\nSito generato in {USCITA} ({pagine} pagine, {len(numeri)} numeri).")
    if imp.get("anteprima"):
        print("Modalità ANTEPRIMA: i motori di ricerca sono tenuti fuori (noindex e robots.txt).")
    if DA_COMPLETARE:
        print(f"\nDa completare ({len(DA_COMPLETARE)}):")
        for cosa in DA_COMPLETARE:
            print(f"  - {cosa}")
    print()


def anteprima(porta=8000):
    gestore = partial(SimpleHTTPRequestHandler, directory=str(USCITA))
    server = ThreadingHTTPServer(("127.0.0.1", porta), gestore)
    print(f"Anteprima aperta: apri il browser su http://localhost:{porta}")
    print("Per fermarla premi Ctrl+C.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAnteprima chiusa.")


if __name__ == "__main__":
    costruisci()
    if len(sys.argv) > 1 and sys.argv[1] == "anteprima":
        anteprima()
