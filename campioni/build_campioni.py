#!/usr/bin/env python3
"""Costruisce i file dei suoni per v8 a partire dalla libreria di note (cartella "Suoni lettore disegni").

Uso:  python3 build_campioni.py "<cartella Suoni lettore disegni>" [cartella di uscita]

Per ogni strumento e tipo (One Shot / Sustain) mette tutte le 37 note una dopo l'altra in un solo file FLAC
(meno richieste di rete) e scrive manifest.json con inizio e lunghezza di ogni nota, in campioni a 44100 Hz.
Per i Sustain che si possono tenere (flauto, violino, basso, quando il suono resta stabile) calcola anche
i punti di loop, con una dissolvenza incrociata già dentro il file, così la nota si allunga senza stacchi.
Servono Python 3, numpy e ffmpeg."""
import os, sys, wave, json, subprocess
import numpy as np

SR = 44100
INST = {  # strumento: (nota più bassa MIDI, nota più alta MIDI, sustain in loop?)
    "flute": ("Flute", 60, 84, True), "violin": ("Violin", 60, 96, True),
    "piano": ("Piano", 48, 84, False), "guitar": ("Guitar", 48, 84, True), "bass": ("Bass", 36, 72, True)}
IT = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
def nname(m): return f"{IT[m % 12]}{m // 12 - 1}"
DRUMS = {"kick": "Cassa", "clap": "Battimani", "hat": "Hi-hat", "snare": "Rullante"}  # chiave nell'app -> nome file in Percussioni/
GAP = int(0.06 * SR)        # silenzio tra una nota e la successiva nel file
LEAD = int(0.05 * SR)
FADE_IN, FADE_OUT, XF = int(0.002 * SR), int(0.025 * SR), int(0.03 * SR)

def load(p):
    w = wave.open(p); assert w.getsampwidth() == 2 and w.getframerate() == SR and w.getnchannels() == 2
    return (np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768).reshape(-1, 2)

def rms_env(x, win):
    m = x.mean(axis=1); n = len(m) // win
    return np.array([np.sqrt(np.mean(m[i * win:(i + 1) * win] ** 2)) + 1e-9 for i in range(n)])

def flatten(x):
    """chitarra: un pizzico decade da solo. Per poterlo tenere a lungo (note disegnate lunghe) tolgo il decadimento dal Sustain
    (dopo l'attacco il livello resta costante, fino a +15 dB di recupero) e lascio al motore un decadimento dolce."""
    m = np.abs(x).mean(axis=1); w = int(0.02 * SR); n = len(m) // w
    e = np.array([np.sqrt(np.mean(m[i * w:(i + 1) * w] ** 2)) + 1e-9 for i in range(n)])
    pk = int(np.argmax(e)); ref = e[min(len(e) - 1, pk + 8)]
    g = np.ones(len(x)); t0 = (pk + 3) * w
    for i in range(pk + 3, n): g[i * w:(i + 1) * w] = np.clip(ref / e[i], 1, 5.6)
    g[t0:] = np.convolve(g[t0:], np.ones(w) / w, mode="same")
    ramp = int(0.06 * SR); g[t0:t0 + ramp] = 1 + (g[t0:t0 + ramp] - 1) * np.linspace(0, 1, min(ramp, len(g) - t0))
    y = x * g[:, None]; return y * min(1, np.abs(x).max() / (np.abs(y).max() + 1e-9))

def find_loop(x, midi):
    """punti di loop (ls, le, xf) in campioni dentro la nota, oppure None.
    Si cerca la coppia (inizio, fine) per cui i 100 ms che precedono i due punti sono più simili possibile
    (stessa forma d'onda e stessa fase del vibrato), con lo stesso livello, così il salto non si sente."""
    from scipy.signal import fftconvolve
    n = len(x); m = x.mean(axis=1); w = int(0.10 * SR); win = int(0.02 * SR)
    env = rms_env(x, win)
    if len(env) < 8: return None
    steady = np.median(env[len(env) // 2:])
    a = next((i for i, v in enumerate(env) if v >= 0.7 * steady), 0) * win       # fine dell'attacco
    le_max = n - int(0.04 * SR); ls_min = a + w
    if le_max - ls_min < int(0.2 * SR): return None
    en2 = np.concatenate([[0], np.cumsum(m ** 2)])
    best = None
    for ls in range(ls_min, min(le_max - int(0.15 * SR), ls_min + int(0.35 * SR)), int(0.01 * SR)):
        ref = m[ls - w:ls]; rn = np.sqrt(np.sum(ref ** 2)) + 1e-12
        cc = fftconvolve(m, ref[::-1], mode="valid")                  # cc[k] = correlazione con la finestra m[k:k+w]
        ends = np.arange(w, len(m) + 1)                                # fine di ogni finestra
        k0 = ends - w
        wn = np.sqrt(en2[ends] - en2[k0]) + 1e-12
        ncc = cc[:len(ends)] / (rn * wn)
        lo = ls + int(0.15 * SR); hi = le_max
        if hi <= lo: continue
        e = np.arange(lo, hi + 1); sc = ncc[e - w]
        l1 = rn / np.sqrt(w); l2 = wn[e - w] / np.sqrt(w)
        ok = np.abs(20 * np.log10(l2 / l1)) <= 3.0                    # stesso livello (±3 dB)
        if not ok.any(): continue
        tot = np.where(ok, sc + 0.35 * (e - ls) / SR, -9)
        i = int(np.argmax(tot))
        if best is None or tot[i] > best[0]: best = (tot[i], ls, int(e[i]), float(sc[i]))
    if best is None: return None
    _, ls, le, corr = best
    return ls, le, (XF if corr >= 0.7 else int(0.08 * SR))

def bake(x, loop):
    y = x.copy()
    if loop:
        ls, le, xf = loop
        g = (np.arange(xf) / xf)[:, None]
        y[le - xf:le] = (1 - g) * x[le - xf:le] + g * x[ls - xf:ls]   # dopo "le" si riparte da "ls" senza salto
    y[:FADE_IN] *= np.linspace(0, 1, FADE_IN)[:, None]
    y[-FADE_OUT:] *= np.linspace(1, 0, FADE_OUT)[:, None]
    return y

def flac(path, pcm16):
    p = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-",
                        "-compression_level", "8", path], input=pcm16.tobytes(), capture_output=True)
    if p.returncode: raise SystemExit(p.stderr.decode())

def main(src, out):
    os.makedirs(out, exist_ok=True); man = {"v": 2, "sr": SR, "inst": {}}; report = []
    for key, (folder, lo, hi, loopable) in INST.items():
        man["inst"][key] = {"lo": lo, "hi": hi}
        for kind, tag in (("One Shot", "oneshot"), ("Sustain", "sustain")):
            parts = [np.zeros((LEAD, 2))]; pos = LEAD; notes = {}; nloop = 0
            for m in range(lo, hi + 1):
                x = load(f"{src}/{kind}/{folder}/{folder} {m:03d} {nname(m)}.wav")
                if key == "guitar" and kind == "Sustain": x = flatten(x)
                loop = find_loop(x, m) if (kind == "Sustain" and loopable) else None
                y = bake(x, loop)
                notes[str(m)] = [pos, len(y)] + ([pos + loop[0], pos + loop[1]] if loop else [])
                nloop += bool(loop)
                parts += [y, np.zeros((GAP, 2))]; pos += len(y) + GAP
            pcm = np.clip(np.round(np.concatenate(parts) * 32767), -32768, 32767).astype(np.int16)
            fn = f"{key}-{tag}.flac"; flac(os.path.join(out, fn), pcm)
            man["inst"][key][tag] = {"f": fn, "n": notes}
            report.append(f"{fn}: {len(notes)} note, {nloop} con loop, {os.path.getsize(os.path.join(out, fn)) / 1e6:.1f} MB")
    VAR = {"q34": "3-4 di quarto di foglio", "q12": "1-2 di quarto di foglio", "q14": "1-4 di quarto di foglio"}   # varianti corte (v8): cartelle accanto a One Shot e Sustain
    VKIND = {"piano": "One Shot", "guitar": "One Shot", "flute": "Sustain", "violin": "Sustain", "bass": "Sustain"}   # da quale tipo derivano quelle che l'app usa
    for key, (folder, lo, hi, loopable) in INST.items():
        for vk, vdir in VAR.items():
            if not os.path.isdir(os.path.join(src, vdir)): continue
            parts = [np.zeros((LEAD, 2))]; pos = LEAD; notes = {}
            for m in range(lo, hi + 1):
                x = load(f"{src}/{vdir}/{VKIND[key]}/{folder}/{folder} {m:03d} {nname(m)}.wav")
                parts += [x, np.zeros((GAP, 2))]; notes[str(m)] = [pos, len(x)]; pos += len(x) + GAP
            pcm = np.clip(np.round(np.concatenate(parts) * 32767), -32768, 32767).astype(np.int16)
            fn = f"{key}-{vk}.flac"; flac(os.path.join(out, fn), pcm)
            man["inst"][key][vk] = {"f": fn, "n": notes}
            report.append(f"{fn}: {len(notes)} note, {os.path.getsize(os.path.join(out, fn)) / 1e6:.2f} MB")
    pdir = os.path.join(src, "Percussioni")      # v8: le 4 percussioni, un solo file (cassa, battimani, hi-hat, rullante)
    if os.path.isdir(pdir):
        parts = [np.zeros((LEAD, 2))]; pos = LEAD; notes = {}
        for key, name in DRUMS.items():
            x = load(os.path.join(pdir, name + ".wav")); parts += [x, np.zeros((GAP, 2))]; notes[key] = [pos, len(x)]; pos += len(x) + GAP
        pcm = np.clip(np.round(np.concatenate(parts) * 32767), -32768, 32767).astype(np.int16)
        flac(os.path.join(out, "percussioni.flac"), pcm); man["drums"] = {"f": "percussioni.flac", "n": notes}
        report.append(f"percussioni.flac: {len(notes)} suoni, {os.path.getsize(os.path.join(out, 'percussioni.flac')) / 1e6:.2f} MB")
    with open(os.path.join(out, "manifest.json"), "w") as f: json.dump(man, f, separators=(",", ":"))
    print("\n".join(report))

if __name__ == "__main__":
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__)))
