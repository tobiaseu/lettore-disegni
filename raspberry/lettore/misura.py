"""Misure di RAM e CPU mentre il lettore gira.

- RAM del programma: RSS (tutta la memoria fisica che il processo occupa, librerie comprese) e USS (solo la sua).
- RAM del "finto Raspberry": la memoria contata dal contenitore (cgroup), cioè quella che il limite di 1 GB vede.
- CPU: per ogni thread (camera e lettura, audio, misure) e per ogni funzione (tempo medio per volta).
"""
import json
import os
import threading
import time
from collections import defaultdict
from contextlib import contextmanager

import psutil

MB = 1024 * 1024


def _leggi_int(path):
    try:
        with open(path) as f:
            v = f.read().strip()
        return None if v == 'max' else int(v)
    except (OSError, ValueError):
        return None


def cgroup_memoria():
    """(usata, picco, limite) in byte, come la vede il contenitore. cgroup v2 (Mac) o v1."""
    if os.path.exists('/sys/fs/cgroup/memory.current'):
        return (_leggi_int('/sys/fs/cgroup/memory.current'), _leggi_int('/sys/fs/cgroup/memory.peak'),
                _leggi_int('/sys/fs/cgroup/memory.max'))
    base = '/sys/fs/cgroup/memory/'
    lim = _leggi_int(base + 'memory.limit_in_bytes')
    if lim and lim > 1 << 60:
        lim = None
    return (_leggi_int(base + 'memory.usage_in_bytes'), _leggi_int(base + 'memory.max_usage_in_bytes'), lim)


def cgroup_cpu_limite():
    """Quanti core del Mac può usare il contenitore (es. 0,4)."""
    v = None
    try:
        with open('/sys/fs/cgroup/cpu.max') as f:
            q, per = f.read().split()
        if q != 'max':
            v = int(q) / int(per)
    except (OSError, ValueError):
        q = _leggi_int('/sys/fs/cgroup/cpu/cpu.cfs_quota_us')
        per = _leggi_int('/sys/fs/cgroup/cpu/cpu.cfs_period_us')
        if q and q > 0 and per:
            v = q / per
    return v


class Misure:
    def __init__(self, cartella, intervallo=0.5):
        self.cartella = cartella
        self.intervallo = intervallo
        self.p = psutil.Process()
        self.t0 = time.monotonic()
        self.tempi = defaultdict(list)       # funzione -> durate in ms
        self.contatori = defaultdict(int)
        self.avvio = []                      # (passo, RSS dopo il passo)
        self.serie = []                      # una riga ogni intervallo
        self.fasi = []                       # (t, descrizione) per il grafico
        self.lock = threading.Lock()
        self._stop = threading.Event()
        self._cpu_thr_prima = {}
        self._figli = {}
        self.cfg = None
        self.extra_parziale = {}
        self._th = None
        self.passo_avvio('python avviato')

    # ---- tempi delle funzioni ----
    @contextmanager
    def tempo(self, nome):
        t = time.perf_counter()
        try:
            yield
        finally:
            ms = (time.perf_counter() - t) * 1000
            with self.lock:
                self.tempi[nome].append(ms)

    def conta(self, nome, n=1):
        with self.lock:
            self.contatori[nome] += n

    def passo_avvio(self, nome):
        self.avvio.append((nome, self.p.memory_info().rss))

    def fase(self, testo):
        self.fasi.append((round(time.monotonic() - self.t0, 2), testo))

    # ---- campionamento in sottofondo ----
    def avvia(self):
        self._th = threading.Thread(target=self._giro, name='misure', daemon=True)
        self._th.start()

    def ferma(self):
        self._stop.set()
        if self._th:
            self._th.join(2)

    def _giro(self):
        self.p.cpu_percent(None)
        nomi = {}
        while not self._stop.wait(self.intervallo):
            try:
                mi = self.p.memory_full_info()
                uss = mi.uss
            except (psutil.AccessDenied, AttributeError):
                mi = self.p.memory_info()
                uss = None
            usata, picco, lim = cgroup_memoria()
            rss_figli = uss_figli = 0
            cpu = self.p.cpu_percent(None)
            # CPU di ogni thread: nomi presi da threading (gli id nativi coincidono con quelli di psutil)
            for t in threading.enumerate():
                if t.native_id:
                    nomi[t.native_id] = t.name
            thr = {}
            for t in self.p.threads():
                tot = t.user_time + t.system_time
                prima = self._cpu_thr_prima.get(t.id, tot)
                self._cpu_thr_prima[t.id] = tot
                n = nomi.get(t.id, 'librerie')
                thr[n] = thr.get(n, 0) + (tot - prima) / self.intervallo * 100
            # processi figli (l'audio in un processo a parte): la loro RAM e CPU si sommano
            for ch in self.p.children(recursive=True):
                try:
                    if ch.pid not in self._figli:
                        self._figli[ch.pid] = ch
                        ch.cpu_percent(None)
                        continue
                    ch = self._figli[ch.pid]
                    try:
                        cu = ch.memory_full_info().uss
                    except (psutil.AccessDenied, AttributeError):
                        cu = 0
                    mi_rss = ch.memory_info().rss
                    c = ch.cpu_percent(None)
                    rss_figli = rss_figli + mi_rss
                    uss_figli = uss_figli + cu
                    cpu += c
                    thr['audio (processo a parte)'] = thr.get('audio (processo a parte)', 0) + c
                except psutil.Error:
                    pass
            self.serie.append({
                't': round(time.monotonic() - self.t0, 2), 'rss': mi.rss + rss_figli, 'uss': (uss or 0) + uss_figli,
                'rss_audio': rss_figli,
                'cgroup': usata, 'cgroup_picco': picco, 'cgroup_limite': lim, 'cpu': cpu, 'thread': thr,
            })
            # ogni 2 s salvo le misure fatte finora: se la RAM finisce e il programma viene chiuso, il report c'è lo stesso
            if self.cfg is not None and len(self.serie) % 4 == 0:
                try:
                    self.salva(self.cfg, dict(self.extra_parziale, parziale=True))
                except (OSError, RuntimeError):
                    pass

    # ---- salvataggio ----
    def salva(self, cfg, extra):
        os.makedirs(self.cartella, exist_ok=True)
        funz = {}
        with self.lock:
            tempi = {k: list(v) for k, v in self.tempi.items()}
        for k, v in tempi.items():
            if not v:
                continue
            s = sorted(v)
            funz[k] = {'volte': len(v), 'media_ms': sum(v) / len(v), 'p95_ms': s[min(len(s) - 1, int(len(s) * .95))],
                       'max_ms': s[-1], 'totale_s': sum(v) / 1000}
        dati = {
            'config': cfg.__dict__, 'avvio': self.avvio, 'serie': self.serie, 'funzioni': funz,
            'contatori': dict(self.contatori), 'fasi': list(self.fasi), 'cpu_limite': cgroup_cpu_limite(),
            'durata_reale': time.monotonic() - self.t0, 'extra': extra,
        }
        tmp = os.path.join(self.cartella, 'misure.json.tmp')
        with open(tmp, 'w') as f:
            json.dump(dati, f, indent=1)
        os.replace(tmp, os.path.join(self.cartella, 'misure.json'))   # se il programma viene chiuso, resta l'ultima copia intera
        return dati
