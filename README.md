# Lettore di disegni · foglio A4

Una pagina web che fa suonare un disegno su foglio A4. Va bene anche un disegno generato da un algoritmo: basta salvarlo come immagine.

Tutto gira nel browser: non c'è nessun server e niente viene caricato online. Registrazioni e archivio restano nel browser che li ha fatti.

## Come si usa

1. Apri `index.html`:
   - con doppio clic (va bene per caricare file);
   - oppure da un server locale (`python3 -m http.server` nella cartella, poi http://localhost:8000). Serve per usare la camera, che chiede `https` o `localhost`.
2. Premi **Carica un disegno** e scegli un'immagine (PNG, JPG, SVG…). **Tutta l'immagine è il foglio A4**: niente bordi da riconoscere e niente matrice.
3. Nel pannello **Suona ed esporta** premi **▶ SUONA**, oppure **REGISTRA UNA PASSATA → MP3**.

## Come viene letto il foglio

- **Tempo:** il lato lungo del foglio, da sinistra a destra, diviso in 64 colonne. Un'immagine verticale viene girata, così il suo lato alto diventa l'inizio; **Ruota 180°** la capovolge.
- **Altezza:** in alto le note acute, in basso le gravi.
- **Strumento:** lo sceglie il colore.

| Colore | Strumento |
| --- | --- |
| nero | basso |
| blu | piano |
| rosso | chitarra |
| giallo | violino |
| verde | flauto |

- **Sfondo:** bianco. La carta di riferimento viene misurata sull'immagine stessa.
- **Letture** (in alto, sopra l'immagine):
  - **Note:** a colonne.
  - **Tratto:** il suono segue il segno; lo spessore decide il volume. Con l'autotune il tratto sta nella scala.
  - **Sonograf:** ogni altezza è un oscillatore e il colore scuro decide il volume.
- **Altre impostazioni:**
  - Scala, tonalità, giri di accordi, estensione e trasporto sono in *Impostazioni* e nel **Mixer** (tasto `M`).
  - Nel Mixer si scelgono anche suoni, effetti e volumi per colore.

## Registrare ed esportare

- **Una volta / Giro (ripete):**
  - *Una volta* suona il foglio una sola volta e si ferma.
  - *Giro* ripete il foglio finché non lo fermi.
- **REGISTRA UNA PASSATA → MP3:**
  - Riparte dall'inizio e suona il foglio una volta con le impostazioni attuali.
  - Si ferma da sola alla fine del foglio, più 1,6 s per la coda delle ultime note.
  - Salva un **unico file MP3** (160 kbps, stereo) nell'**Archivio** della pagina, con un'immagine del foglio.
  - La durata di una passata è scritta sotto il cursore del tempo: 64 colonne da 1/16, cioè 16 battiti. A 120 bpm dura 8 s.
- **Archivio:** riascolto, rinomina, *Scarica MP3*, immagine del foglio, elimina. Usa IndexedDB, quindi i file restano in quel browser.
- Con *Giro* la registrazione si ferma a mano, con lo stesso pulsante.

## Camera (opzione)

**Usa la camera** (o il menu in alto: *Camera: trova il foglio A4 nell'inquadratura*) cerca un foglio bianco su un fondo più scuro e lo raddrizza. Se non lo trova, usa **Angoli a mano**.

## File

| File | Contenuto |
| --- | --- |
| `index.html` | l'app (interfaccia, lettura, suono, registrazione, archivio) |
| `sound-v4.js` | motore audio: strumenti, mixer, effetti |
| `layout.js`, `layout-v2.js`, `layout-v4.js` | misure del foglio e scale |
| `board.js` | disegno vettoriale di supporto |
| `vendor/lame.min.js` | encoder MP3 (lamejs 1.2.1, LGPL) |
| `vendor/cv.js`, `vendor/aruco.js` | geometria per la camera (js-aruco2, vedi licenza) |

Nato come parte del progetto *Lettore di disegni musicale* (Design by Components, Politecnico di Torino 2026-27).
