"""Impostazioni del lettore. Ogni funzione si accende o si spegne da qui (o da simula.sh)."""
import argparse
from dataclasses import dataclass

# Stessi numeri della web app v7 (v7.html, layout.js)
COLS = 64            # colonne di tempo sul foglio
ROWS = 120           # righe di altezza sul foglio
INSTRUMENTS = ['flauto', 'violino', 'piano', 'chitarra', 'basso']   # verde, giallo, blu, rosso, nero
INST_BASE = [60, 60, 48, 48, 24]   # nota più bassa (MIDI) di ogni strumento, 3 ottave ciascuno
DRUMS = ['cassa', 'battimani', 'charleston', 'rullante']             # righe della matrice dall'alto
SCALA_SOLE = [0, 2, 4, 7, 9]       # pentatonica, la scala di partenza della v7


@dataclass
class Config:
    durata: float = 60.0          # secondi di prova
    bpm: int = 90
    larghezza: int = 1280         # risoluzione della camera
    altezza: int = 720
    fps: float = 15.0             # quante foto al secondo dà la camera
    matrice: bool = True          # lettura della matrice percussioni 4x16
    rec: bool = True              # REC: registra il suono in RAM e lo salva alla fine
    anteprima: bool = True        # immagine di controllo (il "gemello") salvata ogni 2 s
    led: bool = True              # barra LED della linea del tempo
    voci: int = 32                # massimo di note insieme
    chitarra_cache: bool = True   # suoni di chitarra calcolati una volta e tenuti in RAM
    audio: str = 'file'           # file = salva audio.wav (Mac), casse = scheda audio del Pi
    sorgente: str = 'prove'       # cartella di foto/video, oppure 'camera' sul Pi vero
    secondi_per_foto: float = 10.0
    sample_rate: int = 48000
    blocco: int = 512             # campioni audio per blocco (10,7 ms a 48 kHz)
    riserva: int = 8              # blocchi audio di riserva (8 = 85 ms): più alto = meno scatti, suono un po' più in ritardo
    strumenti: str = 'campioni'   # campioni = file wav/mp3 in campioni/ trasposti sulle note; sintesi = suoni calcolati
    campioni: str = 'campioni'    # cartella dei campioni
    cache_campioni: bool = False  # tiene in RAM ogni nota già trasposta (più RAM, meno CPU)
    video_ram: bool = False       # caso limite: tiene in RAM ogni foto della camera, come un video non compresso
    mano: bool = True             # una colonna piena per più del 45% è 'una mano sopra il foglio' e non suona (come la v7)
    audio_processo: bool = True   # audio in un processo a parte (non viene fermato dalla lettura del foglio)
    risultati: str = 'risultati'
    nome: str = 'prova'


def leggi_argomenti(argv=None):
    p = argparse.ArgumentParser(prog='lettore', description='Lettore di disegni per Raspberry Pi')
    c = Config()
    p.add_argument('--durata', type=float, default=c.durata)
    p.add_argument('--bpm', type=int, default=c.bpm)
    p.add_argument('--risoluzione', default='%dx%d' % (c.larghezza, c.altezza), help='es. 1280x720 o 640x480')
    p.add_argument('--fps', type=float, default=c.fps)
    for nome in ('matrice', 'rec', 'anteprima', 'led', 'chitarra_cache', 'audio_processo', 'cache_campioni', 'mano', 'video_ram'):
        p.add_argument('--' + nome.replace('_', '-'), dest=nome, action='store_true', default=getattr(c, nome))
        p.add_argument('--no-' + nome.replace('_', '-'), dest=nome, action='store_false')
    p.add_argument('--voci', type=int, default=c.voci)
    p.add_argument('--riserva', type=int, default=c.riserva)
    p.add_argument('--strumenti', choices=['campioni', 'sintesi'], default=c.strumenti)
    p.add_argument('--campioni', default=c.campioni)
    p.add_argument('--audio', choices=['file', 'casse'], default=c.audio)
    p.add_argument('--sorgente', default=c.sorgente)
    p.add_argument('--secondi-per-foto', dest='secondi_per_foto', type=float, default=c.secondi_per_foto)
    p.add_argument('--risultati', default=c.risultati)
    p.add_argument('--nome', default=c.nome)
    a = p.parse_args(argv)
    w, h = a.risoluzione.lower().split('x')
    cfg = Config(durata=a.durata, bpm=a.bpm, larghezza=int(w), altezza=int(h), fps=a.fps,
                 matrice=a.matrice, rec=a.rec, anteprima=a.anteprima, led=a.led, voci=a.voci,
                 chitarra_cache=a.chitarra_cache, audio_processo=a.audio_processo, strumenti=a.strumenti, campioni=a.campioni, cache_campioni=a.cache_campioni, mano=a.mano, video_ram=a.video_ram, riserva=a.riserva, audio=a.audio, sorgente=a.sorgente,
                 secondi_per_foto=a.secondi_per_foto, risultati=a.risultati, nome=a.nome)
    return cfg
