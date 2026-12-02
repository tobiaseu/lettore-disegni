# Lettore di disegni su Raspberry Pi 4 (1 GB)

Questa cartella contiene il lettore riscritto in Python per il Raspberry Pi e un **finto Raspberry** che gira sul Mac.
Serve a capire, prima di comprare il Pi, se il programma sta in **1 GB di RAM** e quali funzioni conviene togliere.

Cosa fa il lettore, come la web app v7:

- la camera guarda il tavolo, trova da sola il **foglio A4** e la **matrice percussioni** (striscia 4:1) dai bordi della carta;
- legge il foglio in 64 colonne di tempo × 120 righe di altezza: **altezza = nota, colore = strumento**
  (nero basso, blu piano, rosso chitarra, giallo violino, verde flauto), scala pentatonica, 3 ottave per strumento;
- legge la matrice 4 × 16 (cassa, battimani, charleston, rullante);
- la **linea del tempo** scorre da sinistra a 90 bpm e suona, con un sintetizzatore leggero (al massimo 32 voci);
- **REC** registra il suono; la **barra LED** segue la linea del tempo; l'**anteprima** salva un'immagine di controllo.

Sul Mac la camera è finta: legge le foto della cartella `prove/` (ogni foto resta 10 secondi, poi passa alla successiva,
come se un bambino cambiasse foglio). Il suono non esce dalle casse ma viene salvato in `risultati/prova/audio.wav`.

## Installazione (una volta sola)

1. **Installa OrbStack** da <https://orbstack.dev> (gratis per uso personale, più leggero) oppure **Docker Desktop**
   da <https://www.docker.com/products/docker-desktop/> (scegli "Mac with Apple chip"). Aprilo una volta e lascialo acceso.
2. **Scarica questa cartella**: su <https://github.com/tobiaseu/lettore-disegni> premi il pulsante verde **Code → Download ZIP**,
   poi apri lo ZIP (finisce in Download).
3. **Apri il Terminale** (Cmd + Spazio, scrivi "Terminale", Invio) e scrivi:

   ```
   cd ~/Downloads/lettore-disegni-main/raspberry
   ./simula.sh
   ```

La prima volta prepara il finto Raspberry: scarica Debian e OpenCV, ci mette qualche minuto. Le volte dopo parte subito.
Dopo 60 secondi stampa il report e apre `risultati/prova/report.html` nel browser.

## Come si legge il report

- **RAM sul Pi**: la RAM del programma + circa 120 MB per Raspberry Pi OS Lite, contro i circa 900 MB che il Pi 4 da 1 GB
  lascia a Linux. Verde sotto il 60%, giallo fino all'85%, rosso sopra.
- **Fluidità**: quante volte al secondo il foglio viene riletto (sotto 2 il disegno "risponde" lento) e i **buchi nel suono**
  (se l'audio non è pronto in tempo, il suono scatta: è la cosa più importante).
- **Tempo per funzione**: quanto lavora ognuna (camera, trova foglio, leggi foglio, matrice, audio, anteprima, REC).
  È qui che si vede cosa togliere.
- **RAM all'avvio, pezzo per pezzo**: quanto pesano Python, numpy, OpenCV, il suono.

Se il programma supera la RAM, il finto Pi lo chiude e lo script scrive **NON CI STA** (sul Pi succederebbe lo stesso).

## Suoni a campioni

Ogni strumento è un file audio nella cartella `campioni/`, suonato più veloce o più lento per fare le note (come un campionatore):
`flauto`, `violino`, `piano`, `chitarra`, `basso`, in `.wav` o `.mp3`. Il file deve suonare il Do centrale (C4); se suona
un'altra nota, scrivila nel nome: `piano_48.wav` = C3. Se un file manca, alla prima prova ne viene creato uno di prova
(si può ascoltare e poi sostituire). Con `--strumenti sintesi` si torna ai suoni calcolati.

## Prova di carico: foglio tutto pieno

Un foglio finto, come fotografato dalla camera, con **5 strisce lunghe tutto il foglio** (verde, giallo, blu, rosso, nero:
5 strumenti diversi), senza bianco tra le strisce, e la matrice con tutte le 64 caselle piene:

```
bash simula.sh --sorgente pieno            # le 5 strisce intere: 15 note tenute per tutto il foglio
bash simula.sh --sorgente pieno-a-pezzi    # le strisce spezzate: 15 note che ripartono a ogni battito (il caso più pesante)
```

Ogni striscia è alta e diventa 3 note (sopra, in mezzo, sotto), come nella v7. Con questo foglio il controllo "mano sopra il
foglio" è spento: nella v7 una colonna colorata per più del 45% viene presa per una mano e non suona, quindi un foglio tutto
pieno resterebbe muto. Se i bambini devono poter campire tutto il foglio, quella regola va cambiata.

## Caso limite: fino a dove regge

```
bash simula.sh --limite
```

Prove a gradini, sempre con il foglio tutto pieno a pezzi, sempre più pesanti. Si ferma al primo gradino che fa finire la RAM:

1. foglio pieno, camera 1280x720, 32 voci
2. + tutte le note già trasposte tenute in RAM, 128 voci
3. + camera 1920x1080
4. + camera 8 MP (3280x2464, la camera ufficiale del Pi) e 256 voci
5. + **video in RAM**: ogni foto della camera resta in memoria, come registrare il workshop senza comprimere
   (2,7 MB a foto, 40 MB al secondo). Questo gradino serve apposta a riempire la RAM e vedere dopo quanto il Pi chiude il programma.

Alla fine `risultati/limite/report.html` mostra la tabella dei gradini e il grafico della RAM dell'ultimo, che sale fino al limite.
Le misure vengono salvate ogni 2 secondi, quindi il report c'è anche se il programma viene chiuso.

## Opzioni

Si aggiungono dopo `./simula.sh`, anche più di una:

| Opzione | Cosa fa |
|---|---|
| `--no-matrice` | non legge la matrice percussioni |
| `--no-rec` | niente REC |
| `--no-anteprima` | niente immagine di controllo |
| `--no-led` | niente barra LED |
| `--no-chitarra-cache` | i suoni di chitarra si ricalcolano ogni volta invece di tenerli in RAM |
| `--risoluzione 640x480` | camera a risoluzione più bassa (normale 1280x720) |
| `--fps 10` | meno foto al secondo dalla camera (normale 15) |
| `--voci 12` | meno note insieme (normale 32, percussioni comprese) |
| `--sorgente pieno` / `pieno-a-pezzi` | foglio finto tutto pieno di colore (vedi sopra) |
| `--strumenti sintesi` | suoni calcolati invece dei campioni |
| `--cache-campioni` | tiene in RAM ogni nota già trasposta: più RAM, meno CPU |
| `--no-mano` | spegne il controllo "mano sopra il foglio" |
| `--riserva 4` | riserva audio in blocchi da 10,7 ms (normale 8 = 85 ms): più alta = meno scatti, suono un po' più in ritardo |
| `--no-audio-processo` | l'audio torna un thread dello stesso programma (come la prima versione): la lettura del foglio lo può bloccare |
| `--bpm 120` | velocità (normale 90) |
| `--durata 120` | secondi di prova (normale 60) |
| `--ram 512m` | finto Pi con meno RAM (normale 780m: 1 GB meno sistema e grafica) |
| `--cpu 0.3` | finto Pi più lento (normale 0.6: i 4 core del Pi 4 valgono circa 0,6 core di un M1) |
| `--senza-limiti` | toglie i limiti, per confrontare con il Mac pieno |
| `--video-ram` | caso limite: tiene in RAM ogni foto della camera |
| `--limite` | prove a gradini fino a riempire la RAM (vedi sopra) |
| `--confronta` | 8 prove da 30 s di fila: tutto, senza matrice, senza REC, senza anteprima, camera 640x480, 5 letture al secondo, audio come prima, minimo. Alla fine una tabella in `risultati/confronto/report.html` |

Esempi:

```
./simula.sh --no-matrice --no-rec
./simula.sh --confronta
./simula.sh --durata 300          # 5 minuti: si vede se la RAM continua a salire (REC)
```

**Prove con le tue foto o video**: metti file `.jpg`, `.png`, `.mp4` o `.mov` nella cartella `prove/`
(foto dall'alto come quelle della camera, con il foglio A4 e la matrice). Togli quelle che non vuoi usare.

## Quanto è fedele

- **RAM: affidabile.** Il Mac M1 ha lo stesso tipo di processore del Pi (ARM 64 bit) e il finto Pi usa Debian 13,
  la stessa base di Raspberry Pi OS Lite, con gli stessi pacchetti (`python3-opencv`, `python3-numpy`).
  Il giudizio usa la RAM totale del processo (librerie comprese), quindi è prudente.
- **CPU: stima.** Il finto Pi ha il 60% di un core del Mac, perché un core del Pi 4 è circa 6 volte più lento di un core M1.
  Una funzione lunga da sola sul Pi può andare un po' peggio di qui: va confermato sul Pi vero.
- **Non simulati**: la camera vera (picamera2), le casse, i pulsanti e i LED veri. Il codice per usarli c'è già
  e si attiva da solo sul Pi.

## Sul Raspberry Pi vero

Quando arriva il Pi (Raspberry Pi OS Lite **64 bit**, camera collegata), copia questa cartella sul Pi e lancia:

```
./installa-sul-pi.sh
```

Installa i pacchetti, fa la stessa prova con la camera e le casse vere e produce lo stesso report in `risultati/pi/`.
Accetta le stesse opzioni (`--no-rec`, `--risoluzione 640x480`, ...). Alla fine `free -m` mostra la memoria del Pi.

## File

- `simula.sh`: tutto con un comando (prepara il finto Pi, lancia la prova, fa il report)
- `Dockerfile`: il finto Raspberry (Debian 13 ARM 64 bit + Python, numpy, OpenCV da apt)
- `lettore/`: il programma in Python
  - `camera.py` finta camera (foto e video di `prove/`) e camera vera (picamera2 o webcam USB)
  - `foglio.py` ricerca di foglio e matrice, lettura di note e colori, lettura della matrice, anteprima
  - `campioni.py` carica i campioni wav/mp3, `finto.py` disegna i fogli finti pieni
  - `suono.py` linea del tempo, sintetizzatore, REC, barra LED; l'audio gira in un processo a parte (in Python due thread non lavorano mai davvero insieme, quindi la lettura del foglio faceva scattare il suono)
  - `misura.py` misure di RAM e CPU, `report.py` report testo e HTML
- `prove/`: foto di prova del prototipo in cartone (30 Nov e 25 Nov 2026)
- `installa-sul-pi.sh`: per il Pi vero
