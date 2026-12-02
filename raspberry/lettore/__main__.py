"""Lettore di disegni per Raspberry Pi: python3 -m lettore [opzioni]. Vedi raspberry/README.md."""
import os
import sys
import threading
import time

from .config import leggi_argomenti
from .misura import Misure


def main(argv=None):
    cfg = leggi_argomenti(argv)
    threading.current_thread().name = 'camera e lettura'
    os.makedirs(cfg.risultati, exist_ok=True)
    mis = Misure(cfg.risultati)
    # RAM all'avvio, un pezzo alla volta
    import numpy  # noqa: F401
    mis.passo_avvio('numpy (calcoli)')
    import cv2
    cv2.setNumThreads(2)
    mis.passo_avvio('OpenCV (visione)')
    from . import camera, foglio, suono
    mis.passo_avvio('codice del lettore')
    cam = camera.apri(cfg)
    lf = foglio.LettoreFoglio()
    lm = foglio.LettoreMatrice() if cfg.matrice else None
    mis.passo_avvio('camera')
    motore = suono.Motore(cfg, lf, lm, mis)
    mis.passo_avvio('suono (batteria pronta)')
    mis.avvia()
    motore.avvia()
    mis.fase('avvio')

    angoli_f = angoli_m = H = None
    ultima_ricerca = 0
    ultima_anteprima = 0
    giro = 0
    t0 = time.monotonic()
    prev_nome = None
    if cfg.anteprima:
        os.makedirs(os.path.join(cfg.risultati, 'anteprima'), exist_ok=True)
    try:
        while time.monotonic() - t0 < cfg.durata:
            ora = time.monotonic() - t0
            # comandi (sul Pi sono i pulsanti; qui una sequenza fissa): PLAY dopo 1 s, REC dopo 5 s
            if not motore.suona and ora > 1:
                motore.suona = True
                mis.fase('PLAY')
            if cfg.rec and not motore.rec and ora > 5:
                motore.rec = True
                mis.fase('REC')
            cam.attendi()
            with mis.tempo('camera · prendi la foto'):
                frame = cam.leggi()
            if frame is None:
                continue
            mis.conta('foto')
            if cam.cambiata:   # foglio cambiato: si ricerca da capo
                cam.cambiata = False
                angoli_f = angoli_m = H = None
                lf.reset()
                if lm is not None:
                    lm.reset()
                if cam.nome != prev_nome:
                    mis.fase('foto: ' + cam.nome)
                    prev_nome = cam.nome
            manca = H is None or (lm is not None and angoli_m is None)
            if manca and time.monotonic() - ultima_ricerca > (0.6 if H is not None else 0.3):
                ultima_ricerca = time.monotonic()
                with mis.tempo('trova foglio e matrice'):
                    F, M = foglio.trova_fogli(frame)
                mis.conta('ricerche')
                if H is None and F is not None:
                    angoli_f, H = F, foglio.omografia_foglio(F)
                    mis.conta('foglio trovato')
                if M is not None and angoli_m is None:
                    angoli_m = M
                    mis.conta('matrice trovata')
            if H is not None:
                with mis.tempo('leggi foglio (note e colori)'):
                    lf.leggi(frame, H)
                mis.conta('letture foglio')
            if lm is not None and angoli_m is not None and giro % 2 == 0:   # come la v7: matrice a giri alterni
                with mis.tempo('leggi matrice percussioni'):
                    lm.leggi(frame, angoli_m)
                mis.conta('letture matrice')
            if cfg.anteprima and time.monotonic() - ultima_anteprima > 2:
                ultima_anteprima = time.monotonic()
                with mis.tempo('anteprima (immagine di controllo)'):
                    foglio.anteprima(lf, lm, angoli_f, angoli_m, frame,
                                     os.path.join(cfg.risultati, 'anteprima', 'ultima.jpg'))
            giro += 1
    except KeyboardInterrupt:
        pass
    motore.suona = False
    time.sleep(0.2)
    mis.fase('fine')
    extra = {'buchi_audio': motore.buchi, 'ritardo_max_ms': motore.ritardo_max * 1000,
             'blocco_ms': cfg.blocco / cfg.sample_rate * 1000,
             'note_lette': sum(len(x) for x in lf.committed),
             'caselle_matrice': int(lm.grid.sum()) if lm is not None else None,
             'cache_chitarra_mb': sum(b.nbytes for b in motore.synth.cache.values()) / 2 ** 20}
    if cfg.rec:
        with mis.tempo('REC · salva il file'):
            extra['rec_mb'] = motore.salva_rec(os.path.join(cfg.risultati, 'registrazione-REC.wav')) / 2 ** 20
    time.sleep(0.6)   # un'ultima misura con tutto ancora in memoria
    motore.ferma()
    mis.ferma()
    cam.chiudi()
    mis.salva(cfg, extra)
    return 0


if __name__ == '__main__':
    sys.exit(main())
