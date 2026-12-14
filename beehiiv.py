"""
Pulizia del testo che arriva da Beehiiv (feed RSS o pagine del vecchio sito).
Usato da aggiorna_da_beehiiv.py e da importazione/converti_numeri.py.
"""
import html
import re


def togli_utm(url):
    url = re.sub(r"([?&])utm_[a-z]+=[^&\"']*", r"\1", url)
    url = re.sub(r"[?&]+$", "", url)
    return url.replace("?&", "?").replace("&&", "&")


def corpo_beehiiv(testo):
    """Se c'è il contenitore di Beehiiv, prende solo il testo dell'articolo."""
    i = testo.find("<div class='beehiiv__body'>")
    if i >= 0:
        testo = testo[i + len("<div class='beehiiv__body'>"):]
    return testo


def pulisci(corpo):
    corpo = re.sub(r"<style>.*?</style>", "", corpo, flags=re.S)
    # bollino "Powered by beehiiv" (con la riga e gli a capo che lo precedono) in fondo al feed
    corpo = re.sub(r"(?:\s*<br\s*/?>|\s*<hr\s*/?>)*\s*<a[^>]*beehiiv\.com/powered-by[^>]*>.*?</a>", "", corpo, flags=re.S)
    corpo = re.sub(r"</?div[^>]*>", "", corpo)
    corpo = re.sub(r'\s(?:class|style)=("[^"]*"|\'[^\']*\')', "", corpo)
    corpo = re.sub(r'href="([^"]*)"',
                   lambda m: f'href="{togli_utm(html.unescape(m.group(1))).replace("&", "&amp;")}"', corpo)
    corpo = re.sub(r"<li>\s*<p>(.*?)</p>\s*</li>", r"<li>\1</li>", corpo, flags=re.S)

    def titoletto(m):
        interno = m.group(1).strip()
        testo = html.unescape(re.sub(r"<[^>]+>", "", interno)).strip()
        if testo.rstrip(".:").strip().lower() == "fonti":
            return '<h2 class="titolo-fonti">Fonti</h2>'
        if len(testo) <= 60:
            lettere = [c for c in testo if c.isalpha()]
            classe = ' class="maiuscolo"' if lettere and all(c.isupper() for c in lettere) else ""
            return f"<h2{classe}>{interno.rstrip('.').rstrip()}</h2>"
        return m.group(0)

    corpo = re.sub(r"<p><b>(.*?)</b></p>", titoletto, corpo, flags=re.S)
    # paragrafi fatti solo di punteggiatura (refusi come una "/" isolata)
    corpo = re.sub(r"<p>\s*[/\\|.\-–—*·]+\s*</p>", "", corpo)
    corpo = corpo.replace('<h2 class="titolo-fonti">Fonti</h2><ul>',
                          '<h2 class="titolo-fonti">Fonti</h2>\n<ul class="fonti">')
    corpo = re.sub(r"(</p>|</h2>|</ul>|</ol>)", r"\1\n", corpo)
    return corpo.strip()


def titolo_pulito(titolo):
    """Toglie il punto finale ai titoli di una sola frase (come per l'archivio)."""
    t = titolo.strip()
    if t.endswith(".") and not re.search(r"[.!?]\s", t[:-1]):
        t = t[:-1]
    return t


def tutto_maiuscolo(titolo):
    lettere = [c for c in titolo if c.isalpha()]
    return bool(lettere) and all(c.isupper() for c in lettere)
