"""Suono: sequencer (la linea del tempo che scorre da sinistra), sintetizzatore leggero in numpy, REC e barra LED.
Sul Mac il suono va in un file (audio.wav) al ritmo reale; sul Pi va alla scheda audio (sounddevice)."""
import os
import threading
import time
import wave

import numpy as np

from .config import COLS, INST_BASE, SCALA_SOLE


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def nota_midi(inst, y):
    """Altezza sul foglio -> nota: 3 ottave per strumento, divise in fasce uguali sulla scala (come la v7 'bands')."""
    lo = INST_BASE[inst]
    pn = [m for m in range(lo, lo + 37) if m % 12 in SCALA_SOLE]
    return pn[max(0, min(len(pn) - 1, int(y * len(pn))))]


class Voce:
    __slots__ = ('inst', 'f', 'fase', 'pos', 'dur', 'buf', 'amp', 'rate')

    def __init__(self, inst, m, dur_campioni, buf=None, rate=None):
        self.inst, self.f, self.fase, self.pos, self.dur, self.buf = inst, mtof(m), 0.0, 0, dur_campioni, buf
        self.amp = 0.18
        self.rate = rate   # campione suonato più veloce o più lento (None = così com'è)


class Sintetizzatore:
    # armoniche (ampiezze) per strumento: flauto, violino, piano, chitarra (Karplus-Strong), basso
    ARM = {0: [1, .25, .08], 1: [1, .5, .33, .25, .2, .16, .14, .12], 2: [1, .45, .25, .12], 4: [1, .5, .33, .25, .2, .16]}

    def __init__(self, sr, max_voci, cache_chitarra=True, campioni=None, cache_campioni=False):
        self.sr, self.max_voci, self.cache_on = sr, max_voci, cache_chitarra
        self.voci = []
        self.cache = {}
        self.campioni = campioni          # {strumento: (campione, nota radice)} oppure None = sintesi
        self.cache_campioni = cache_campioni
        self.cache_note = {}              # (strumento, nota) -> campione già trasposto
        self.rng = np.random.default_rng(1)
        self.batterie = self._batterie()

    def _batterie(self):
        sr, t = self.sr, np.arange(int(self.sr * .5)) / self.sr
        rng = self.rng
        kick = np.sin(2 * np.pi * np.cumsum(50 + 110 * np.exp(-t * 30)) / sr) * np.exp(-t * 7)
        clap = rng.uniform(-1, 1, t.size) * np.exp(-t * 22) * .6
        hat = np.diff(rng.uniform(-1, 1, t.size + 1)) * np.exp(-t * 60) * .35
        snare = (rng.uniform(-1, 1, t.size) * .5 + np.sin(2 * np.pi * 190 * t) * .5) * np.exp(-t * 16) * .6
        return [x.astype(np.float32) for x in (kick, clap, hat, snare)]

    def _ks(self, m):
        """Chitarra con Karplus-Strong (come ks() della v7): 1,8 s calcolati una volta per nota."""
        if m in self.cache:
            return self.cache[m]
        sr = self.sr
        N = max(2, round(sr / mtof(m)))
        n = int(sr * 1.8)
        decay = 0.996 - max(0, m - 60) * 0.0004
        d = np.zeros(n, np.float32)
        d[:N] = self.rng.uniform(-.8, .8, N)
        d[1:N] = d[1:N] * .5 + d[:N - 1] * .5
        # il filtro va avanti a pezzi lunghi N-1 (ogni pezzo dipende solo da campioni già calcolati)
        for i in range(N, n, N - 1):
            j = min(n, i + N - 1)
            d[i:j] = decay * .5 * (d[i - N:j - N] + d[i - N + 1:j - N + 1])
        if self.cache_on:
            self.cache[m] = d
        return d

    def _trasposto(self, inst, m):
        """Campione già trasposto sulla nota (tenuto in RAM): più RAM, meno CPU."""
        k = (inst, m)
        if k not in self.cache_note:
            buf, rad = self.campioni[inst]
            rate = 2 ** ((m - rad) / 12)
            idx = np.arange(0, len(buf) - 1, rate)
            self.cache_note[k] = np.interp(idx, np.arange(len(buf)), buf).astype(np.float32)
        return self.cache_note[k]

    def nota(self, inst, m, dur_s):
        if len(self.voci) >= self.max_voci:     # al massimo N voci: tolgo la più vecchia
            self.voci.pop(0)
        if self.campioni is not None:
            if self.cache_campioni:
                v = Voce(inst, m, int(dur_s * self.sr), self._trasposto(inst, m), rate=1.0)
            else:
                buf, rad = self.campioni[inst]
                v = Voce(inst, m, int(dur_s * self.sr), buf, rate=2 ** ((m - rad) / 12))
            self.voci.append(v)
            return
        buf = self._ks(m) if inst == 3 else None
        self.voci.append(Voce(inst, m, int(dur_s * self.sr), buf))

    def batteria(self, i):
        if len(self.voci) >= self.max_voci:     # anche le percussioni contano nel limite di voci
            self.voci.pop(0)
        v = Voce(-1, 60, len(self.batterie[i]), self.batterie[i])
        v.amp = .5
        self.voci.append(v)

    def render(self, n):
        out = np.zeros(n, np.float32)
        t = np.arange(n, dtype=np.float32)
        vive = []
        rel = int(.12 * self.sr)
        for v in self.voci:
            if v.rate is not None:                     # campione dello strumento, trasposto sulla nota
                L = v.buf.size - 1
                pos_out = v.pos + t                    # campioni d'uscita dall'inizio della nota
                idx = pos_out * v.rate
                if v.dur * v.rate > L:                 # nota più lunga del campione: lo ripeto
                    idx = np.mod(idx, L)
                else:
                    idx = np.minimum(idx, L - 1)
                i0 = idx.astype(np.int32)
                fr = idx - i0
                seg = v.buf[i0] * (1 - fr) + v.buf[i0 + 1] * fr
                env = np.minimum(1, pos_out / (.005 * self.sr)) * np.clip(1 - (pos_out - v.dur) / rel, 0, 1)
                out += seg * env * v.amp
                v.pos += n
                if v.pos < v.dur + rel and (v.dur * v.rate > L or v.pos * v.rate < L):
                    vive.append(v)
                continue
            if v.buf is not None:                      # campione (chitarra, batteria)
                seg = v.buf[v.pos:v.pos + n]
                out[:seg.size] += seg * v.amp
                v.pos += n
                if v.pos < min(v.dur + int(.15 * self.sr), v.buf.size):
                    vive.append(v)
                continue
            inc = 2 * np.pi * v.f / self.sr
            ph = v.fase + inc * t
            if v.inst == 1:                            # violino: vibrato
                ph = ph + .004 * np.sin(2 * np.pi * 5.5 * (v.pos + t) / self.sr) * v.f / 5.5
            s = np.zeros(n, np.float32)
            for k, a in enumerate(self.ARM[v.inst], 1):
                s += a * np.sin(ph * k)
            # inviluppo: attacco 10 ms, poi tiene, rilascio 120 ms dopo la fine (piano: decade sempre)
            p = v.pos + t
            env = np.minimum(1, p / (.01 * self.sr))
            if v.inst == 2:
                env = env * np.exp(-p / (.6 * self.sr))
            env = env * np.clip(1 - (p - v.dur) / (.12 * self.sr), 0, 1)
            out += s * env * v.amp * .5
            v.fase = (v.fase + inc * n) % (2 * np.pi)
            v.pos += n
            if v.pos < v.dur + int(.12 * self.sr):
                vive.append(v)
        self.voci = vive
        return np.tanh(out * .9)


class BarraLED:
    """Barra LED della linea del tempo (es. 64 LED WS2812). Sul Mac è un array in memoria."""

    def __init__(self, n=64):
        self.px = np.zeros((n, 3), np.uint8)
        self.striscia = None
        try:   # sul Pi vero, se c'è la libreria
            from rpi_ws281x import PixelStrip
            self.striscia = PixelStrip(n, 18)
            self.striscia.begin()
        except Exception:
            pass

    def mostra(self, col):
        self.px[:] = 0
        self.px[col * len(self.px) // COLS] = (255, 255, 255)
        if self.striscia:
            for i, (r, g, b) in enumerate(self.px):
                self.striscia.setPixelColorRGB(i, int(r), int(g), int(b))
            self.striscia.show()


class Motore:
    """Thread audio: a ogni blocco fa avanzare la linea del tempo, suona le note, scrive il blocco."""

    def __init__(self, cfg, lettore_foglio, lettore_matrice, misure):
        self.cfg, self.lf, self.lm, self.mis = cfg, lettore_foglio, lettore_matrice, misure
        self.sr, self.blocco = cfg.sample_rate, cfg.blocco
        camp = None
        if cfg.strumenti == 'campioni':
            from .campioni import carica
            camp = carica(cfg.campioni, self.sr)
        self.synth = Sintetizzatore(self.sr, cfg.voci, cfg.chitarra_cache, camp, cfg.cache_campioni)
        self.voci_max_viste = 0
        self.led = BarraLED() if cfg.led else None
        self.suona = False
        self.rec = False
        self.rec_blocchi = []
        self.campione = 0
        self.prossima_col = 0
        self.t_col = 0
        self.buchi = 0
        self.ritardo_max = 0.0
        self._stop = threading.Event()
        self.wav = None
        self.stream = None

    def col_dur(self):
        return 60 / self.cfg.bpm / 16

    def _colonna(self, c):
        com = self.lf.committed
        if self.lm is not None and c % 4 == 0:
            for d in range(4):
                if self.lm.grid[d, c // 4]:
                    self.synth.batteria(d)
        prev = com[c - 1] if c > 0 else []
        avviate = 0
        for inst, y in com[c]:
            if avviate >= 14:
                break
            m = nota_midi(inst, y)
            if any(i == inst and nota_midi(i, yy) == m for i, yy in prev):
                continue                              # nota già partita nella colonna prima
            ln = 1
            while c + ln < COLS and any(i == inst and nota_midi(i, yy) == m for i, yy in com[c + ln]):
                ln += 1
            self.synth.nota(inst, m, ln * self.col_dur() * .96)
            avviate += 1
        if self.led:
            self.led.mostra(c)

    def blocco_audio(self):
        n = self.blocco
        with self.mis.tempo('audio · sequencer e sintesi'):
            if self.suona:
                fine = self.campione + n
                while self.t_col < fine:
                    self._colonna(self.prossima_col)
                    self.prossima_col = (self.prossima_col + 1) % COLS
                    self.t_col += self.col_dur() * self.sr
                y = self.synth.render(n)
                self.voci_max_viste = max(self.voci_max_viste, len(self.synth.voci))
            else:
                y = np.zeros(n, np.float32)
            self.campione += n
        pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16)
        if self.rec:
            with self.mis.tempo('REC · copia in RAM'):
                self.rec_blocchi.append(pcm.copy())
        return pcm

    # ---- uscita su file (Mac): al ritmo reale, conto i blocchi arrivati tardi ("buchi" nel suono)
    def _giro_file(self, path):
        self.wav = wave.open(path, 'wb')
        self.wav.setnchannels(1)
        self.wav.setsampwidth(2)
        self.wav.setframerate(self.sr)
        durata_blocco = self.blocco / self.sr
        # una scheda audio vera ha qualche blocco di riserva (normale 8 blocchi, ~85 ms)
        riserva = self.cfg.riserva * durata_blocco
        t0 = time.monotonic()
        k = 0
        while not self._stop.is_set():
            scadenza = t0 + k * durata_blocco + riserva
            pcm = self.blocco_audio()
            ora = time.monotonic()
            if ora > scadenza:
                self.buchi += 1
                self.ritardo_max = max(self.ritardo_max, ora - scadenza)
                t0 += ora - scadenza   # come una scheda audio: il buco c'è stato, si riparte da qui
            self.wav.writeframes(pcm.tobytes())
            k += 1
            attesa = t0 + k * durata_blocco - time.monotonic()
            if attesa > 0:
                time.sleep(attesa)
        self.wav.close()

    def avvia(self):
        if self.cfg.audio == 'casse':
            import sounddevice as sd

            def cb(outdata, frames, tinfo, status):
                if status.output_underflow:
                    self.buchi += 1
                outdata[:, 0] = self.blocco_audio()
            self.stream = sd.OutputStream(samplerate=self.sr, blocksize=self.blocco, channels=1, dtype='int16', callback=cb,
                                          latency=self.cfg.riserva * self.blocco / self.sr)
            self.stream.start()
        else:
            os.makedirs(self.cfg.risultati, exist_ok=True)
            self.th = threading.Thread(target=self._giro_file, args=(os.path.join(self.cfg.risultati, 'audio.wav'),),
                                       name='audio', daemon=True)
            self.th.start()

    def ferma(self):
        self._stop.set()
        if self.stream:
            self.stream.stop()
        elif hasattr(self, 'th'):
            self.th.join(3)

    def salva_rec(self, path):
        if not self.rec_blocchi:
            return 0
        with wave.open(path, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.sr)
            w.writeframes(np.concatenate(self.rec_blocchi).tobytes())
        return sum(b.nbytes for b in self.rec_blocchi)


# ====================================================================== audio in un processo a parte
# In Python due thread dello stesso programma non lavorano mai davvero insieme (il "GIL"): mentre la lettura del foglio
# calcola, l'audio aspetta e il suono può scattare. In un processo a parte l'audio ha il suo Python e il suo core del Pi.
# Il foglio letto e la matrice passano in una piccola memoria condivisa (64 colonne x 24 note + 4 x 16 caselle).
MAXN = 24
C_SUONA, C_REC, C_STOP = 0, 1, 2


class _Durate:
    """Come Misure.tempo, ma nel processo audio: tiene le durate e le scrive in un file alla fine."""

    def __init__(self):
        from collections import defaultdict
        self.tempi = defaultdict(list)

    def tempo(self, nome):
        from contextlib import contextmanager

        @contextmanager
        def cm():
            t = time.perf_counter()
            try:
                yield
            finally:
                self.tempi[nome].append((time.perf_counter() - t) * 1000)
        return cm()


class _VistaNote:
    def __init__(self, arr):
        self.a = arr

    @property
    def committed(self):
        return self

    def __getitem__(self, c):
        riga = self.a[c]
        return [(int(i), float(y)) for i, y in riga[riga[:, 0] >= 0]]


class _VistaGriglia:
    def __init__(self, arr):
        self.grid = arr


def _processo_audio(cfg, note_raw, griglia_raw, ctrl):
    import json
    note = np.frombuffer(note_raw, np.float32).reshape(COLS, MAXN, 2)
    griglia = np.frombuffer(griglia_raw, np.int8).reshape(4, 16)
    dur = _Durate()
    m = Motore(cfg, _VistaNote(note), _VistaGriglia(griglia) if cfg.matrice else None, dur)
    m.avvia()
    while not ctrl[C_STOP]:
        m.suona, m.rec = bool(ctrl[C_SUONA]), bool(ctrl[C_REC])
        time.sleep(0.02)
    stats = {'buchi': m.buchi, 'ritardo_max_ms': m.ritardo_max * 1000,
             'cache_chitarra_mb': sum(b.nbytes for b in m.synth.cache.values()) / 2 ** 20,
             'cache_campioni_mb': sum(b.nbytes for b in m.synth.cache_note.values()) / 2 ** 20,
             'campioni_mb': sum(b.nbytes for b, _ in (m.synth.campioni or {}).values()) / 2 ** 20,
             'voci_max': m.voci_max_viste}
    if cfg.rec:
        t = time.perf_counter()
        stats['rec_mb'] = m.salva_rec(os.path.join(cfg.risultati, 'registrazione-REC.wav')) / 2 ** 20
        dur.tempi['REC · salva il file'].append((time.perf_counter() - t) * 1000)
    m.ferma()
    stats['tempi'] = dur.tempi
    with open(os.path.join(cfg.risultati, 'audio-processo.json'), 'w') as f:
        json.dump(stats, f)


class AudioProcesso:
    """Stessa interfaccia del Motore, ma l'audio gira in un processo a parte."""

    def __init__(self, cfg):
        import multiprocessing as mp
        self.cfg = cfg
        ctx = mp.get_context('spawn')   # processo nuovo e pulito: carica solo numpy, non OpenCV
        self.note_raw = ctx.RawArray('f', COLS * MAXN * 2)
        self.griglia_raw = ctx.RawArray('b', 64)
        self.ctrl = ctx.RawArray('b', 4)
        self.note = np.frombuffer(self.note_raw, np.float32).reshape(COLS, MAXN, 2)
        self.note[..., 0] = -1
        self.griglia = np.frombuffer(self.griglia_raw, np.int8).reshape(4, 16)
        self.p = ctx.Process(target=_processo_audio, args=(cfg, self.note_raw, self.griglia_raw, self.ctrl),
                             name='audio', daemon=True)
        self.stats = {}

    def avvia(self):
        self.p.start()

    def imposta(self, suona=None, rec=None):
        if suona is not None:
            self.ctrl[C_SUONA] = int(suona)
        if rec is not None:
            self.ctrl[C_REC] = int(rec)

    def aggiorna(self, lf, lm):
        buf = np.full((COLS, MAXN, 2), -1, np.float32)
        for c, notes in enumerate(lf.committed):
            for k, (i, y) in enumerate(notes[:MAXN]):
                buf[c, k] = (i, y)
        self.note[:] = buf
        if lm is not None:
            self.griglia[:] = lm.grid

    def ferma(self):
        import json
        self.ctrl[C_STOP] = 1
        self.p.join(15)
        try:
            with open(os.path.join(self.cfg.risultati, 'audio-processo.json')) as f:
                self.stats = json.load(f)
        except OSError:
            self.stats = {'buchi': -1}
        return self.stats


class AudioThread(Motore):
    """L'audio come thread dello stesso programma (il modo di prima, per confrontare)."""

    def imposta(self, suona=None, rec=None):
        if suona is not None:
            self.suona = suona
        if rec is not None:
            self.rec = rec

    def aggiorna(self, lf, lm):
        pass   # legge direttamente lf e lm

    def ferma(self):
        stats = {'buchi': self.buchi, 'ritardo_max_ms': self.ritardo_max * 1000,
                 'cache_chitarra_mb': sum(b.nbytes for b in self.synth.cache.values()) / 2 ** 20,
             'cache_campioni_mb': sum(b.nbytes for b in self.synth.cache_note.values()) / 2 ** 20,
             'campioni_mb': sum(b.nbytes for b, _ in (self.synth.campioni or {}).values()) / 2 ** 20,
             'voci_max': self.voci_max_viste}
        if self.cfg.rec:
            with self.mis.tempo('REC · salva il file'):
                stats['rec_mb'] = self.salva_rec(os.path.join(self.cfg.risultati, 'registrazione-REC.wav')) / 2 ** 20
        super().ferma()
        return stats
