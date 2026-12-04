"""Suoni a campioni: un file audio per strumento (wav o mp3) nella cartella campioni/, suonato più veloce o più lento
per fare le varie note (come un campionatore). Se un file manca, ne creo uno di prova e lo salvo, così si vede il formato.

Nomi dei file: flauto, violino, piano, chitarra, basso (.wav o .mp3). La nota registrata nel file è il Do centrale (C4, MIDI 60);
se è un'altra, scrivila nel nome dopo un trattino basso: piano_48.wav = il file suona un C3."""
import glob
import os
import re
import wave

import numpy as np

from .config import INSTRUMENTS

RADICE = 60
ESTENSIONI = ('.wav', '.mp3', '.flac', '.ogg', '.aiff', '.aif')


def _leggi_wav(path):
    with wave.open(path, 'rb') as w:
        ch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if sw == 2:
        a = np.frombuffer(raw, '<i2').astype(np.float32) / 32768
    elif sw == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3)
        a = ((b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16)) << 8 >> 8).astype(np.float32) / 8388608
    elif sw == 4:
        a = np.frombuffer(raw, '<i4').astype(np.float32) / 2147483648
    else:
        a = (np.frombuffer(raw, np.uint8).astype(np.float32) - 128) / 128
    return a.reshape(-1, ch).mean(axis=1), sr


def _leggi(path):
    if path.lower().endswith('.wav'):
        try:
            return _leggi_wav(path)
        except wave.Error:
            pass   # wav in formato float: lo legge soundfile
    try:
        import soundfile as sf
    except ImportError:
        raise SystemExit('Per leggere %s serve soundfile (python3-soundfile). Usa un .wav oppure ricostruisci il finto Pi.' % path)
    a, sr = sf.read(path, dtype='float32', always_2d=True)
    return a.mean(axis=1), sr


def _ricampiona(a, sr, sr_out):
    if sr == sr_out:
        return a.astype(np.float32)
    n = int(len(a) * sr_out / sr)
    return np.interp(np.arange(n) * (sr / sr_out), np.arange(len(a)), a).astype(np.float32)


def _di_prova(i, sr):
    """Suono di prova per lo strumento i (2 s, nota C4): armoniche con un po' di decadimento."""
    t = np.arange(int(sr * 2.0)) / sr
    f = 261.63
    arm = [[1, .25, .08], [1, .5, .33, .25, .2, .16, .14, .12], [1, .45, .25, .12], [1, .6, .4, .3, .2, .1], [1, .5, .33, .25, .2, .16]][i]
    dec = [.3, .2, 1.2, 1.8, .6][i]
    s = sum(a * np.sin(2 * np.pi * f * k * t) for k, a in enumerate(arm, 1))
    if i == 1:
        s = sum(a * np.sin(2 * np.pi * f * k * t + .02 * k * np.sin(2 * np.pi * 5.5 * t)) for k, a in enumerate(arm, 1))
    s = s * np.minimum(1, t / .01) * np.exp(-t * dec)
    return (s / np.abs(s).max() * .8).astype(np.float32)


def _salva_wav(path, a, sr):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype('<i2').tobytes())


def carica(cartella, sr):
    """{strumento: (campione float32 a sr, nota radice MIDI)} per i 5 strumenti."""
    os.makedirs(cartella, exist_ok=True)
    out = {}
    for i, nome in enumerate(INSTRUMENTS):
        file = sorted(f for f in glob.glob(os.path.join(cartella, nome + '*')) if f.lower().endswith(ESTENSIONI))
        if file:
            a, s = _leggi(file[0])
            m = re.search(r'_(\d{2,3})\.\w+$', file[0])
            out[i] = (_ricampiona(a, s, sr), int(m.group(1)) if m else RADICE)
        else:
            a = _di_prova(i, sr)
            try:
                _salva_wav(os.path.join(cartella, nome + '.wav'), a, sr)
            except OSError:
                pass
            out[i] = (a, RADICE)
    return out
