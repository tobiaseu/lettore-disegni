# Lettore di disegni

Web app per il prototipo in cartone del lettore di disegni musicale (Design by Components, PoliTo 2026-27, gruppo 6).

La fotocamera del telefono (o di un computer che usa il telefono come webcam) guarda la base dall'alto, raddrizza l'immagine grazie a 4 marker ArUco e suona in tempo reale il foglio A3 e la matrice percussioni 4×16.

- **App v1**: https://tobiaseu.github.io/lettore-disegni/
- **App v2 · interfaccia del workshop**: https://tobiaseu.github.io/lettore-disegni/v2.html (misure in [layout-v2.js](layout-v2.js))
- **App v3 · nuova versione**: https://tobiaseu.github.io/lettore-disegni/v3.html (parte dalla v2, stesse misure in [layout-v2.js](layout-v2.js))
- **App v4 · fogli A5 sul tappetino verde**: https://tobiaseu.github.io/lettore-disegni/v4.html (misure in [layout-v4.js](layout-v4.js))
  - **Mixer** (pulsante arancio *Mixer* o tasto `M`): kit Studio, Hip hop, Reggaeton, House, Rap (suoni, EQ, tempo, swing e ritmo d'esempio), canali con volume, tono, riverbero, delay, pan, muto e solo, *slot main* con sorgente, inviluppo, filtro, movimento, EQ e dinamica, preset personali salvabili ed esportabili. Motore in [sound-v4.js](sound-v4.js).
  - **Accordatura e lettura**: 12 tonalità, 13 scale, fasce uguali o tasti, giri di accordi (le note possono seguirli), casella della matrice da 1/4, 1/8 o 1/16, swing. Letture: *Note* (come prima), *Tratto* (il suono segue il segno: continuo, spessore = volume, un rombo in piedi si divide e si richiude), *Sonograf* (ogni altezza è un oscillatore, il nero decide il volume).
- **App v6 · Inkody (comandata dal telefono)**: https://tobiaseu.github.io/lettore-disegni/v6.html + app per il telefono https://tobiaseu.github.io/lettore-disegni/inkody/
  - Il computer è la stazione camera (tutte le impostazioni della v2). *Collega Inkody* mostra un QR e un codice di 6 lettere.
  - Il telefono apre Inkody (installabile sulla Home, iPhone e Android), *Connetti al computer*: parte la lettura e l'audio arriva sul telefono.
  - Dal telefono: play/stop, da capo, REC, una volta/giro, tempo, volume, audio su telefono/computer/tutti e due, muto strumenti, lettura, scala, carica un disegno, camera del computer, MP3 delle registrazioni.
  - Collegamento WebRTC con [PeerJS](https://peerjs.com) (MIT, `vendor/peerjs.min.js`): il server pubblico PeerJS serve solo a presentarsi, poi audio e comandi vanno diretti in Wi-Fi. QR con qrcode-generator (MIT), lettura QR nell'app con jsQR (Apache 2.0).
- **App v8 · strumenti da campioni**: https://tobiaseu.github.io/lettore-disegni/v8.html (copia della v7)
  - Flauto, violino, piano, chitarra e basso suonano da una libreria di campioni (cartella `campioni/`: 37 note per strumento, One Shot per le note brevi, Sustain con loop per le lunghe; ricostruibile con `campioni/build_campioni.py`). Anche le 4 percussioni della drum matrix (cassa, rullante, battimani, hi-hat) sono campioni (`percussioni.flac`); il Sonograf resta sintetizzato.
  - Estensioni: piano e chitarra Do3–Do6, violino Do4–Do7, flauto Do4–Do6, basso Do2–Do5 (altezza reale, Do4 = Do centrale). Nel pannello Maestra: interruttore Campioni / Sintesi; finché i campioni non sono caricati suona il vecchio sintetizzatore.
  - «Demo senza camera»: si sceglie il foglio tra 6 (Base, Note lunghe, Scale, Curve, Pieno, Solo ritmo) e subito dopo il beat tra 6 matrici già pronte con il loro tempo: House 140, Hip Hop 120, Rap 100, Reggaeton 105 (i 4 preset fatti a mano su carta) e Trap 140, Funk 100 (inventati). Oppure «Senza percussioni».
  - Barra spaziatrice = solo START / STOP (anche con un pulsante in primo piano). Nella «Visione computer» la demo mostra solo matrice e foglio, ingranditi, e i pulsanti della visione stanno dietro «Opzioni ▾».
  - Video workshop: la prima volta si sceglie una cartella (di solito sul Desktop); a fine registrazione video, sottotitoli e registro vanno da soli in «Registrazione workshop AAAA-MM-GG», la stessa cartella per tutte le sessioni dello stesso giorno. Solo Chrome/Edge; altrimenti scaricamento normale.
- **App v7 · sequencer di disegni + video del workshop**: https://tobiaseu.github.io/lettore-disegni/v7.html (parte dalla v6)
  - Ottimizzata per il workshop: in Tratto il gemello mostra il disegno com'è (anche i tratti fini e le forme piene), la lettura della camera è divisa in lavori corti così l'audio non scatta, al massimo 32 voci insieme.
  - *Sequenza di disegni*: 4 slot con la macchina fotografica a destra dell'A4 (nel gemello e nella scheda Comandi). Clic su uno slot vuoto = foto di disegno + matrice con tutte le impostazioni tranne il bpm. *SEQUENZA* li suona in loop uno dopo l'altro (solo quelli pieni), il tempo resta quello del comando principale. Tieni premuto 2 s = cancella. Clic su uno slot pieno: con la sequenza accesa è il prossimo, da spenta la sequenza parte da lì. Tastiera Z X C V (slot) e Q (sequenza); anche dal MIDI (Slot 1–4, Sequenza).
  - *Video workshop*: camera in 1280×720 con il suono (microfono opzionale), salvata nel browser ogni 2 s in pezzi da 10 minuti (si recupera anche se la pagina si chiude). Registro sincronizzato: MIDI, clic, tasti, slot, matrice, segni sul foglio, mani sopra foglio o matrice, note a mano. Scarica .webm (con durata) + sottotitoli .vtt (VLC) + .csv; *Rivedi* = video con registro cliccabile e filtri.
- **Raspberry Pi 4 · simulatore**: [raspberry/](raspberry/README.md) · il lettore in Python per il Pi e un finto Raspberry (Docker, 1 GB, CPU limitata) per provare sul Mac se ci sta in RAM, con report per funzione
- **Modello da stampare (A3, al 100%)**: [modello-A3.pdf](modello-A3.pdf) · sorgente [modello.html](modello.html)
- **Cosa legge la camera**: [schema.html](https://tobiaseu.github.io/lettore-disegni/schema.html)
- **Misure della base**: tutte in [layout.js](layout.js). Se cambi una misura, ristampa il modello.

## Versione 11 (camera a schermo intero)

`v11.html` = v10 + pulsante **⛶ Schermo intero** in alto a destra sull'immagine della camera (o tasto **F**; Esc per uscire).
La camera dal vivo riempie lo schermo e tutte le impostazioni spariscono. In schermo intero:
- **Solo camera** (acceso di default): solo il video, a piena risoluzione, senza zone e note disegnate sopra.
  Spento: si vedono anche zone, note e matrice riconosciute. Scelta salvata (`lettore-v11-pulito`).
- I pulsanti spariscono da soli dopo 2,5 s senza muovere il mouse. La lettura e la musica continuano.

### v11.1 (workshop)
- **Impostazioni a schermo intero**: ☰ Impostazioni apre il pannello (Comandi, Impostazioni, Mixer…) come cassetto a destra.
- **Tempo pronto**: Hip Hop 90 · Rap 100 · Reggaeton 95 · House 124 bpm (gli stessi dei kit del mixer), in Comandi › Tempo e nella barra a schermo intero.
- **● SALVA**: un clic = "foto virtuale" di quello che il programma ha letto (note, matrice, impostazioni, mixer). In sottofondo crea
  un **MP3** e un **MP4** (1080 px: matrice sopra, foglio A4 sotto, linea del tempo, stesso audio), 4 giri + 2 s di coda.
  L'audio si calcola con una seconda copia di `sound-v8.js` in un OfflineAudioContext (più veloce del tempo reale, nessun rumore);
  il video con WebCodecs + `vendor/mp4-muxer.js` (MIT), con riserva MediaRecorder. Si può premere SALVA di nuovo subito: c'è una coda.
- **Archivio** (IndexedDB `lettore-v11`): Comandi › Salva il disegno → **Scarica tutto (.zip)**. Con **Cartella sul computer…** (Chrome/Edge)
  ogni salvataggio viene scritto anche lì: se la cartella è dentro Google Drive / iCloud / OneDrive finisce nel cloud da sola.
- Camera: letta a piena risoluzione 1920 px (prima 1600) per le linee sottili.

## Versione 10 (camera grandangolare vicina)

`v10.html` = v9 + lettura con la camera Innomaker grandangolare (110-130°) a ~20 cm, centrale, puntata in basso:
matrice subito sotto la camera, foglio A4 poco più avanti. Il grandangolo piega le rette "a barile".

- **Lente**: modello a divisione con un solo numero k (centro = centro immagine). k si stima da solo dai bordi
  della carta (foglio + matrice), che nella realtà sono dritti. Si salva nel browser (`lettore-v10-lente`).
  Impostazioni › Camera: "Grandangolo" automatico oppure cursore a mano (0 = come la v9).
- **Formato 16:9** (v10.1): Impostazioni › Camera › Formato. Di default chiede 1920×1080 per usare tutta la larghezza del
  sensore; se la webcam USB parte comunque in 4:3 lo richiede in modo esatto (1920×1080, poi 1280×720). Scelta salvata in `lettore-v10-formato`.
- **Capovolgi camera** (v10.2): pulsante in Opzioni (diverso da "Ruota 180°", che gira solo il foglio), casella in Impostazioni › Camera o tasto G. Gira l'immagine della camera prima della lettura (`lettore-v10-ruota`).
- **Leggero per il Raspberry**: l'immagine non viene mai raddrizzata. Per ogni punto da leggere (6 per cella del foglio,
  720×200 della matrice) la posizione nell'immagine si calcola una volta all'aggancio (mappa precalcolata) e poi ogni
  lettura prende solo i pixel.
- **Matrice dritta**: dopo prospettiva + lente, le colonne si riallineano "a gomma" sulle 3 righe grigie stampate tra
  i gruppi e sui bordi della carta, così le forme cadono nella loro casella anche negli angoli dell'immagine.
  Scheda Dati › "matrice raddrizzata": come la legge il programma.

## Versione 4 (fogli A5 sul tappetino verde)

Niente base in cartone e niente marker: sul tappetino da taglio verde (A4 in verticale) la matrice sta sopra e il foglio A5 orizzontale sotto. La camera trova i due fogli dai bordi bianchi sul verde, anche se sono un po' storti o tagliati a mano.

- Foglio A5 210 × 148 mm, letto 202 × 140 (4 mm di margine).
- Matrice 210 × 52,5 mm (4:1, 16 × 4 caselle quadrate da 13,1 mm): la matrice stampata della v2 stampata al 71%. Una matrice fatta a mano un po' più alta va bene lo stesso.
- Verso della matrice e allineamento fine delle caselle dalle forme piene (cerchio, triangolo in su, rombo, rettangolo), quindi anche con bordi letti con 1–2 mm di errore.
- Sfondi chiari (quaderno a quadretti, tavolo bianco): il bordo della carta è dove finisce la parte più chiara tra carta e sfondo.
- I comandi (START · STOP, RESTART, SPEED, muti) sono sullo schermo, in una colonna accanto al tappetino nel gemello.

## Versione 2 (workshop)
Pagina separata [v2.html](v2.html). A sinistra la visione del computer (camera, zone lette, dati tecnici, registro eventi), a destra il prototipo in cartone interattivo, sotto le funzioni del prototipo e le funzioni secondarie.
- Base 533 × 445: colonna comandi 70 × 325 (SPEED in alto, RESTART, START · STOP in basso), foglio A4, base della matrice alta 95 con dentro la matrice stampata 297 × 74,25, e un binario dei muti largo 36 mm a sinistra del foglio.
- Muti: sportellini che coprono un bollino colorato (5 colori, in ordine di altezza) o nero (4 percussioni, accanto alla loro riga). Aperto = suona, chiuso = muto. La camera li legge.
- Destrimano: comandi a destra. Mancino: comandi a sinistra. I marker restano negli stessi posti.
- Matrice stampata (modello in PDF): striscia di A4 alta 74,25 mm, 16 × 4 caselle quadrate da 18,56 mm, righe dall'alto cerchio (cassa), triangolo (battimani), rombo (charleston), rettangolo (rullante), forme tratteggiate e una barra ogni 4 passi. Una forma colorata di nero suona. Il programma aggancia il modello sulla foto (anche se la striscia è capovolta o spostata di qualche mm) e guarda solo l'interno di ogni forma: un tratto o uno scarabocchio dentro non basta, serve colorarla almeno per metà circa. Con una striscia disegnata a mano (con la legenda) usa la lettura a macchie qui sotto.
- Lettura della matrice (base e striscia, stesso motore): la matrice viene raddrizzata, le ombre morbide si tolgono dividendo per il bianco della carta vicino, le righe della griglia vengono "ricucite" e ogni macchia vale un solo colpo nella casella dove cade il suo centro (un simbolo che sborda non diventa 2 o 3 colpi). Le macchie enormi (mano, ombra netta) lasciano ferme solo le caselle che coprono, che si vedono grigie. Ogni casella cambia solo se lo vede per 2 letture di fila. Camera e cartone mostrano lo stesso stato confermato; un cerchio tratteggiato sulla camera vuol dire "visto, in conferma".

## Base v1
Colonna comandi 70 × 325 a sinistra, foglio A4 orizzontale 297 × 210 in alto a destra, matrice 297 × 95 sotto (20 mm di spazio), 4 marker ArUco agli angoli. Base 497 × 445.

## Regole
Altezza = nota (di base 3 ottave per strumento, contate sul pianoforte a 88 tasti: basso Do1–Do4, chitarra e piano Do3–Do6, flauto e violino Do4–Do7; scala pentatonica; si cambia dal computer). Colore = strumento: nero basso, blu piano, rosso chitarra, giallo violino, verde flauto. Matrice, righe dall'alto: cassa (cerchio), battimani (triangolo), charleston (rombo), rullante (rettangolo).

## Prova veloce: foglio A4 + matrice (senza base né marker)
Il programma trova da solo il foglio A4 e la matrice dai loro bordi (retta su 28 punti per lato, a piena risoluzione). Il foglio A4 viene letto come 297 × 210. La matrice stampata si riconosce dalle proporzioni 4:1 (297 × 74,25) ed è divisa esattamente in 16 × 4 dai suoi bordi; dal modello si prende solo il verso (dritta o capovolta). Nella v2 ci sono tre pulsanti: Cerca tutti e due, Solo A4, Solo matrice. Se uno dei due è già agganciato si può ricercare solo l'altro, e ciascuno suona anche da solo.
Vale ancora anche la striscia disegnata a mano con la griglia 4 × 16 e la legenda:
- La prima casella di ogni riga è la legenda e non suona: il simbolo lì dice il suono della riga (cerchio = cassa, triangolo = battimani, rombo = charleston, rettangolo = rullante).
- Ogni simbolo nero nella griglia suona il suono della sua riga. Il tempo parte dal lato della legenda, insieme al foglio.
- Sul foglio, una linea continua storta suona come un glissando (l'altezza scivola senza fermarsi sui tasti). Punti, trattini e linee piatte suonano come prima.
- Funziona meglio su un fondo più scuro della carta e opaco (cartone, legno). Su un tavolo chiaro e lucido trova lo stesso la striscia dai bordi, ma serve più luce uniforme.

## Comandi
Sulla base: START · STOP e RESTART (dito sul cerchio), SPEED (disco girevole con pallino nero). Sul computer: volume, giro/una volta, REC, trasporta, scala, muto. Tastiera o Makey Makey: Spazio start/stop, R restart, frecce su/giù velocità.

Rilevamento marker: [js-aruco2](https://github.com/damianofalcioni/js-aruco2) (MIT), in `vendor/`.
