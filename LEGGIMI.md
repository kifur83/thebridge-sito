# Sito di The Bridge (thebridgemedia.it): progetto nuovo

Fase 1 di 8: il sito esiste solo su questo PC. Non è pubblicato da nessuna parte.

## Come vederlo (anteprima in locale)

Da WSL (Ubuntu su LaBestia):

    cd "/mnt/c/Users/salvo/Claude/Projects/The Bridge Newsletter/sito-nuovo/sito"
    python3 build.py anteprima

Poi apri il browser su http://localhost:8000. Per chiudere: Ctrl+C nel terminale.

In alternativa, da PowerShell di Windows, nella stessa cartella: `py build.py anteprima`.
Non serve installare niente: il programma usa solo Python standard.

## Cosa c'è nella cartella

| Cartella o file | Cosa contiene | Si tocca? |
|---|---|---|
| `build.py` | Il programma che monta il sito | No |
| `aggiorna_da_beehiiv.py` | Aggiunge i numeri nuovi leggendo il feed di Beehiiv (online gira da solo ogni ora) | No |
| `beehiiv.py` | La pulizia del testo che arriva da Beehiiv | No |
| `.github/workflows/sito.yml` | Le istruzioni per GitHub: aggiorna e pubblica il sito | No |
| `impostazioni.json` | Anteprima sì/no, email della redazione, link a Beehiiv e LinkedIn | Sì |
| `contenuti/numeri/` | Un file per numero della newsletter | Lo riempie l'importazione (fase 2) |
| `contenuti/podcast.json` | Gli episodi del podcast (titolo, data, durata, indirizzo dell'mp3 su Beehiiv), letti dal feed del podcast | No: lo riscrive `aggiorna_da_beehiiv.py` |
| `contenuti/temi.csv` | Il tema di ogni numero (si apre con Excel) | Sì, i temi li assegni tu |
| `contenuti/studi.json` | La pagina Studi e dati | Sì |
| `contenuti/firme.json` | Le schede delle firme | Sì |
| `contenuti/regole-scrivi.json` | Regole per chi propone un tema | Sì |
| `contenuti/materiali.json` | Le schede dei materiali da scaricare | Sì |
| `downloads/` | I file da scaricare (pubblicati in thebridgemedia.it/downloads/) | Sì, ci metti i file |
| `contenuti/privacy.html` | Testo dell'informativa privacy | Sì (da scrivere) |
| `contenuti/reindirizzamenti.csv` | Vecchi indirizzi da girare su quelli nuovi | Fase 2 |
| `modelli/` | La struttura delle pagine | Solo con Claude |
| `risorse/` | Stile grafico, caratteri, immagini, animazioni | Solo con Claude |
| `_site/` | Il sito finito, rigenerato a ogni avvio | Mai a mano |

## I temi dell'archivio

In `contenuti/temi.csv` la seconda colonna è il tema. Valori ammessi:
Normativa, Medicina del lavoro, Sentenze, Valutazione dei rischi, Ricerca, Dal mondo.
Ogni volta che arriva un numero nuovo, il programma lo aggiunge in fondo al file con il tema vuoto.

## Elenco "Da completare"

A ogni avvio `build.py` stampa cosa manca (foto, titoli da confermare, modulo Beehiiv...).
Quando l'elenco è vuoto, il sito è pronto per la fase 5.

## Quando si passa online

In `impostazioni.json` resta `"anteprima": true` finché il sito non sostituisce quello vecchio:
così i motori di ricerca non lo indicizzano (noindex e robots.txt). Si mette `false` solo allo scambio (fase 7).

## Numeri nuovi

Quando il sito sarà online, GitHub controlla Beehiiv ogni ora e aggiunge da solo i numeri nuovi.
Il numero nuovo compare subito in home e in archivio; il tema lo assegni tu in `contenuti/temi.csv`
(finché è vuoto, il numero non compare sotto nessun filtro). Se il titolo su Beehiiv è tutto in maiuscolo,
conviene correggerlo nel file del numero in `contenuti/numeri/`.

Per provare a mano, senza scrivere nulla:

    python3 aggiorna_da_beehiiv.py prova

## Podcast (dal 19/12/2026)

`aggiorna_da_beehiiv.py` legge anche il feed del podcast (`impostazioni.json` → `feed_podcast`) e riscrive
`contenuti/podcast.json`. Ogni episodio di The Bridge si aggancia al suo numero grazie al link
`thebridgemedia.it/numeri/<slug>/` messo nel campo "Website" dell'episodio su Beehiiv: senza quel link
l'episodio compare solo nella pagina /podcast/. Gli mp3 restano su Beehiiv, mai nel repository.

Nella pagina di ogni numero compare il riquadro "Ascolta questo numero"; la pagina /podcast/ elenca tutti
gli episodi (anche Il Referto) con il credito della sigla. I pulsanti "Segui su ..." usano
`podcast_spotify` e `podcast_apple` in `impostazioni.json` (Apple da inserire appena approvato).
In Umami gli eventi sono "ascolta" (play premuto, con il nome dell'episodio) e "segui-podcast".
