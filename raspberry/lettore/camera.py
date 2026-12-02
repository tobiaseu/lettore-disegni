"""La camera. Sul Mac è finta: legge le foto e i video della cartella prove/ come se fossero la camera.
Sul Pi vero usa la camera ufficiale (picamera2) o una webcam USB."""
import glob
import os
import time

import cv2
import numpy as np

ESTENSIONI_FOTO = ('.png', '.jpg', '.jpeg')
ESTENSIONI_VIDEO = ('.mp4', '.mov', '.m4v', '.avi', '.webm')


class FintaCamera:
    """Dà una foto alla volta, come una camera vera: ogni foto resta 'davanti' per alcuni secondi,
    poi passa alla successiva (come se un bambino cambiasse foglio). I video si leggono fotogramma per fotogramma."""

    def __init__(self, cartella, w, h, fps, secondi_per_foto):
        self.w, self.h, self.fps = w, h, fps
        self.secondi = secondi_per_foto
        self.file = sorted(f for f in glob.glob(os.path.join(cartella, '*'))
                           if f.lower().endswith(ESTENSIONI_FOTO + ESTENSIONI_VIDEO))
        if not self.file:
            raise SystemExit('Nessuna foto o video in %s' % cartella)
        self.i = -1
        self.cambio = 0
        self.foto = None
        self.video = None
        self.ultimo = 0
        self.cambiata = False
        self.nome = ''

    def _prossima(self):
        self.i = (self.i + 1) % len(self.file)
        f = self.file[self.i]
        self.nome = os.path.basename(f)
        if self.video:
            self.video.release()
            self.video = None
        if f.lower().endswith(ESTENSIONI_VIDEO):
            self.video = cv2.VideoCapture(f)
            self.foto = None
        else:
            img = cv2.imread(f, cv2.IMREAD_COLOR)
            self.foto = cv2.resize(img, (self.w, self.h), interpolation=cv2.INTER_AREA)
        self.cambio = time.monotonic()
        self.cambiata = True

    def attendi(self):
        """Aspetta il prossimo fotogramma, al ritmo della camera (tempo libero, non lavoro)."""
        attesa = self.ultimo + 1 / self.fps - time.monotonic()
        if attesa > 0:
            time.sleep(attesa)
        self.ultimo = time.monotonic()

    def leggi(self):
        """Il fotogramma in BGR."""
        if self.foto is None and self.video is None or time.monotonic() - self.cambio > self.secondi:
            self._prossima()
        if self.video is not None:
            ok, fr = self.video.read()
            if not ok:
                self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, fr = self.video.read()
            return cv2.resize(fr, (self.w, self.h), interpolation=cv2.INTER_AREA)
        # una camera vera dà ogni volta un'immagine nuova in memoria: la copio per pesare come lei
        return np.copy(self.foto)

    def chiudi(self):
        if self.video:
            self.video.release()


class CameraPi:
    """Camera vera sul Raspberry: prima la camera ufficiale (picamera2), poi una webcam USB."""

    def __init__(self, w, h, fps):
        self.cambiata = True
        self.nome = 'camera'
        self.picam = None
        try:
            from picamera2 import Picamera2
            self.picam = Picamera2()
            conf = self.picam.create_video_configuration(main={'size': (w, h), 'format': 'RGB888'},
                                                         controls={'FrameRate': fps}, buffer_count=2)
            self.picam.configure(conf)
            self.picam.start()
        except Exception:
            self.picam = None
            self.cap = cv2.VideoCapture(0)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            self.cap.set(cv2.CAP_PROP_FPS, fps)

    def attendi(self):
        pass   # la camera vera aspetta da sola dentro leggi()

    def leggi(self):
        if self.picam:
            return self.picam.capture_array()   # RGB888 di picamera2 = ordine BGR in memoria
        ok, fr = self.cap.read()
        return fr if ok else None

    def chiudi(self):
        if self.picam:
            self.picam.stop()
        else:
            self.cap.release()


class FotoFissa:
    """Sempre la stessa foto (un foglio finto per le prove di carico)."""

    def __init__(self, img, fps, nome):
        self.img, self.fps, self.nome = img, fps, nome
        self.cambiata = True
        self.ultimo = 0

    attendi = FintaCamera.attendi

    def leggi(self):
        return np.copy(self.img)

    def chiudi(self):
        pass


def apri(cfg):
    if cfg.sorgente in ('pieno', 'pieno-a-pezzi'):
        from .finto import foto
        return FotoFissa(foto(cfg.sorgente, cfg.larghezza, cfg.altezza), cfg.fps, 'foglio ' + cfg.sorgente)
    if cfg.sorgente == 'camera':
        return CameraPi(cfg.larghezza, cfg.altezza, cfg.fps)
    return FintaCamera(cfg.sorgente, cfg.larghezza, cfg.altezza, cfg.fps, cfg.secondi_per_foto)
