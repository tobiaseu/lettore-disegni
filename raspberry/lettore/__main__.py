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
    mis.cfg = cfg
    mis.extra_parziale = {'blocco_ms': cfg.blocco / cfg.sample_rate * 1000, 'riserva_ms': cfg.riserva * cfg.blocco / cfg.sample_rate * 1000}
    # RAM all'avvio, un pezzo alla volta
    import numpy  # noqa: F401
    mis.passo_avvio('numpy (calcoli)')
    import cv2
    cv2.setNumThreads(2)
    mis.passo_avvio('OpenCV (visione)')
    from . import camera, foglio, suono
    mis.passo_avvio('codice del lettore')
    cam = camera.apri(cfg)
    if cfg.sorgente.startswith('pieno'):
        cfg.mano = False   # un foglio tutto pieno sembrerebbe 'una mano sopra il foglio' e resterebbe muto
    lf = foglio.LettoreFoglio(cfg.mano)
    lm = foglio.LettoreMatrice() if cfg.matrice else None
    mis.passo_avvio('camera')
    if cfg.audio_processo:
        motore = suono.AudioProcesso(cfg)
        motore.avvia()      # prima delle misure: il processo audio parte pulito
    else:
        motore = suono.AudioThread(cfg, lf, lm, mis)
        motore.avvia()
    mis.passo_avvio('suono (batteria pronta)')
    mis.avvia()
    mis.fase('avvio')

    angoli_f = angoli_m = H = None
    ultima_ricerca = 0
    ultima_anteprima = 0
    giro = 0
    t0 = time.monotonic()
    prev_nome = None
    suona = rec = False
    video = []
    if cfg.anteprima:
        os.makedirs(os.path.join(cfg.risultati, 'anteprima'), exist_ok=True)
    try:
        while time.monotonic() - t0 < cfg.durata:
            ora = time.monotonic() - t0
            # comandi (sul Pi sono i pulsanti; qui una sequenza fissa): PLAY dopo 1 s, REC dopo 5 s
            if not suona and ora > 1:
                suona = True
                motore.imposta(suona=True)
                mis.fase('PLAY')
            if cfg.rec and not rec and ora > 5:
                rec = True
                motore.imposta(rec=True)
                mis.fase('REC')
            cam.attendi()
            with mis.tempo('camera · prendi la foto'):
                frame = cam.leggi()
            if frame is None:
                continue
            mis.conta('foto')
            if cfg.video_ram:   # caso limite: ogni foto resta in RAM (2,7 MB a 1280x720), come un video non compresso
                with mis.tempo('video in RAM (caso limite)'):
                    video.append(frame.copy())
                mis.extra_parziale['video_mb'] = sum(f.nbytes for f in video) / 2 ** 20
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
            motore.aggiorna(lf, lm)
            giro += 1
    except KeyboardInterrupt:
        pass
    motore.imposta(suona=False)
    time.sleep(0.2)
    mis.fase('fine')
    time.sleep(0.6)   # un'ultima misura con tutto ancora in memoria
    st = motore.ferma()
    for nome, v in st.pop('tempi', {}).items():
        mis.tempi[nome].extend(v)
    extra = {'buchi_audio': st.get('buchi', -1), 'ritardo_max_ms': st.get('ritardo_max_ms', 0),
             'blocco_ms': cfg.blocco / cfg.sample_rate * 1000, 'riserva_ms': cfg.riserva * cfg.blocco / cfg.sample_rate * 1000,
             'note_lette': sum(len(x) for x in lf.committed),
             'caselle_matrice': int(lm.grid.sum()) if lm is not None else None,
             'cache_chitarra_mb': st.get('cache_chitarra_mb', 0), 'rec_mb': st.get('rec_mb'),
             'cache_campioni_mb': st.get('cache_campioni_mb', 0), 'campioni_mb': st.get('campioni_mb', 0),
             'voci_max': st.get('voci_max', 0), 'video_mb': sum(f.nbytes for f in video) / 2 ** 20}
    mis.ferma()
    cam.chiudi()
    mis.salva(cfg, extra)
    return 0


if __name__ == '__main__':
    sys.exit(main())
