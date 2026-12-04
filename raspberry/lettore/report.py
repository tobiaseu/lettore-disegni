"""Dal file misure.json al report (report.txt per il Terminale, report.html da aprire nel browser).
Gira DOPO la prova, in un processo a parte, così non pesa sulla misura.
Uso: python3 -m lettore.report risultati/  [altre cartelle per il confronto]"""
import html
import json
import os
import sys

MB = 2 ** 20
# Raspberry Pi 4 da 1 GB con Raspberry Pi OS Lite (stime, da controllare sul Pi vero con `free -m`):
RAM_PI_MB = 900       # visibile a Linux: 1024 meno la parte per la grafica (gpu_mem) e il kernel
SISTEMA_MB = 120      # Pi OS Lite acceso, senza schermo, con Wi-Fi e ssh


def carica(cartella):
    with open(os.path.join(cartella, 'misure.json')) as f:
        d = json.load(f)
    e = os.path.join(cartella, 'esito.txt')
    d['esito'] = open(e).read().strip() if os.path.exists(e) else None
    return d


def riassunto(d):
    s = d['serie'] or [{'rss': 0, 'uss': 0, 'cgroup': 0, 'cpu': 0, 'thread': {}, 't': 0}]
    rss = max(x['rss'] for x in s) / MB
    uss = max((x['uss'] or 0) for x in s) / MB
    cg = max((x['cgroup'] or 0) for x in s) / MB
    lim = next((x['cgroup_limite'] for x in s if x.get('cgroup_limite')), None)
    cpu = sum(x['cpu'] for x in s) / len(s)
    thr = {}
    for x in s:
        for k, v in x['thread'].items():
            thr[k] = thr.get(k, 0) + v / len(s)
    dur = d['durata_reale'] or 1
    c = d['contatori']
    totale = rss + SISTEMA_MB
    return {
        'nome': d['config']['nome'], 'rss': rss, 'uss': uss, 'cgroup': cg, 'limite': lim / MB if lim else None,
        'cpu': cpu, 'thread': thr, 'totale_pi': totale, 'quota': totale / RAM_PI_MB,
        'letture_s': c.get('letture foglio', 0) / dur, 'foto_s': c.get('foto', 0) / dur,
        'buchi': d['extra'].get('buchi_audio', 0), 'cpu_limite': d.get('cpu_limite'),
        'chiuso': bool(d.get('esito')), 'dopo_s': s[-1]['t'] if s else 0,
    }


def giudizio(r):
    if r['chiuso']:
        return (('rosso', 'RAM finita: il programma è stato chiuso dopo circa %.0f s' % r['dopo_s']),
                ('rosso', 'Il programma non è arrivato alla fine'))
    if r['quota'] < .6:
        ram = ('verde', 'Ci sta largo in 1 GB')
    elif r['quota'] < .85:
        ram = ('giallo', 'Ci sta, ma con poco margine')
    else:
        ram = ('rosso', 'Non ci sta in 1 GB')
    if r['buchi'] > 3:
        cpu = ('rosso', 'Il suono scatta (%d buchi): la CPU non ce la fa' % r['buchi'])
    elif r['letture_s'] < 2:
        cpu = ('giallo', 'Il suono va, ma il foglio si aggiorna lento (%.1f letture al secondo)' % r['letture_s'])
    else:
        cpu = ('verde', 'Il suono è fluido e il foglio si legge %.1f volte al secondo' % r['letture_s'])
    return ram, cpu


def testo(d):
    r = riassunto(d)
    cfg = d['config']
    ram, cpu = giudizio(r)
    on = lambda b: 'sì' if b else 'no'
    L = []
    L.append('=' * 66)
    L.append(' LETTORE DI DISEGNI · prova "%s" su finto Raspberry Pi 4' % r['nome'])
    L.append('=' * 66)
    L.append(' Durata %.0f s · camera %dx%d a %.0f fps · %d bpm' % (d['durata_reale'], cfg['larghezza'], cfg['altezza'], cfg['fps'], cfg['bpm']))
    L.append(' Funzioni: matrice %s · REC %s · anteprima %s · LED %s · voci max %d · cache chitarra %s' % (
        on(cfg['matrice']), on(cfg['rec']), on(cfg['anteprima']), on(cfg['led']), cfg['voci'], on(cfg['chitarra_cache'])))
    L.append(' Suoni: %s · foto da "%s" · controllo mano %s' % ('campioni (file in %s/)' % cfg.get('campioni', 'campioni') if cfg.get('strumenti') == 'campioni' else 'sintesi',
                                                         cfg.get('sorgente'), 'acceso' if cfg.get('mano', True) else 'spento'))
    L.append(' Audio: %s · riserva %d blocchi (%.0f ms)' % ('processo a parte' if cfg.get('audio_processo') else 'thread nello stesso programma',
                                                      cfg.get('riserva', 4), cfg.get('riserva', 4) * cfg['blocco'] / cfg['sample_rate'] * 1000))
    if r['limite']:
        L.append(' Limiti del finto Pi: RAM %.0f MB · CPU %s core del Mac' % (r['limite'], ('%.2f' % r['cpu_limite']) if r['cpu_limite'] else 'senza limite'))
    L.append('')
    L.append(' RAM')
    L.append('   Picco del programma (RSS) ......... %6.0f MB' % r['rss'])
    L.append('   di cui solo suoi (USS) ............ %6.0f MB' % r['uss'])
    L.append('   + Raspberry Pi OS Lite (stima) .... %6.0f MB' % SISTEMA_MB)
    L.append('   = totale sul Pi ................... %6.0f MB su ~%d MB  (%.0f%%)' % (r['totale_pi'], RAM_PI_MB, r['quota'] * 100))
    L.append('   >> %s' % ram[1].upper())
    L.append('')
    L.append(' RAM all\'avvio, pezzo per pezzo')
    prima = 0
    for nome, b in d['avvio']:
        L.append('   %-32s +%5.1f MB  (totale %5.0f MB)' % (nome, (b - prima) / MB if prima else b / MB, b / MB))
        prima = b
    ex = d['extra']
    if cfg.get('strumenti') == 'campioni':
        L.append('   %-32s  %5.1f MB' % ('campioni caricati (5 strumenti)', ex.get('campioni_mb', 0)))
        L.append('   %-32s  %5.1f MB' % ('note già trasposte in cache', ex.get('cache_campioni_mb', 0)))
    else:
        L.append('   %-32s  %5.1f MB' % ('suoni di chitarra in cache', ex.get('cache_chitarra_mb', 0)))
    if ex.get('video_mb'):
        L.append('   %-32s  %5.1f MB  (caso limite: ogni foto resta in RAM)' % ('video in RAM', ex['video_mb']))
    if ex.get('rec_mb') is not None:
        L.append('   %-32s  %5.1f MB  (cresce di ~5,5 MB al minuto)' % ('registrazione REC in RAM', ex['rec_mb']))
    L.append('')
    L.append(' CPU')
    L.append('   Uso medio ......................... %5.0f%% di un core del Mac' % r['cpu'])
    for k, v in sorted(r['thread'].items(), key=lambda x: -x[1]):
        if v >= .5:
            L.append('     thread %-24s %5.0f%%' % (k, v))
    L.append('   Foto al secondo ................... %5.1f' % r['foto_s'])
    L.append('   Letture del foglio al secondo ..... %5.1f' % r['letture_s'])
    L.append('   Note insieme (massimo visto) ...... %5d  (limite %d)' % (ex.get('voci_max', 0), cfg['voci']))
    L.append('   Buchi nel suono ................... %5d  (ritardo max %.0f ms)' % (r['buchi'], ex.get('ritardo_max_ms', 0)))
    L.append('   >> %s' % cpu[1].upper())
    L.append('')
    L.append(' TEMPO PER FUNZIONE              volte   media    95%     max   % del tempo')
    dur = d['durata_reale'] or 1
    for k, v in sorted(d['funzioni'].items(), key=lambda x: -x[1]['totale_s']):
        L.append('   %-30s %6d %6.1f ms %6.1f %7.1f   %5.1f%%' % (k[:30], v['volte'], v['media_ms'], v['p95_ms'], v['max_ms'], v['totale_s'] / dur * 100))
    L.append('   (l\'audio ha %.1f ms per ogni blocco e %.0f ms di riserva: se resta fermo più della riserva, il suono scatta)' % (ex.get('blocco_ms', 0), ex.get('riserva_ms', 43)))
    L.append('')
    if ex.get('parziale'):
        L.append(' Prova interrotta: i dati dell\'audio (note insieme, buchi) arrivano solo a fine prova e qui mancano.')
    else:
        L.append(' Letto alla fine: %d note sul foglio, %s caselle della matrice' % (ex.get('note_lette', 0), ex.get('caselle_matrice')))
    L.append('=' * 66)
    return '\n'.join(L), r, ram, cpu


def grafico(d, w=720, h=240):
    s = d['serie']
    if not s:
        return ''
    T = max(x['t'] for x in s) or 1
    top = max(RAM_PI_MB, max(x['rss'] for x in s) / MB + SISTEMA_MB) * 1.08
    X = lambda t: 50 + (w - 70) * t / T
    Y = lambda mb: h - 30 - (h - 70) * mb / top
    pts = ' '.join('%.1f,%.1f' % (X(x['t']), Y(x['rss'] / MB + SISTEMA_MB)) for x in s)
    sist = ' '.join('%.1f,%.1f' % (X(x['t']), Y(SISTEMA_MB)) for x in s)
    o = ['<svg viewBox="0 0 %d %d" role="img" aria-label="RAM nel tempo">' % (w, h)]
    for mb in range(0, int(top), 200):
        o.append('<line x1="50" x2="%d" y1="%.1f" y2="%.1f" class="g"/><text x="44" y="%.1f" class="ax" text-anchor="end">%d</text>' % (w - 20, Y(mb), Y(mb), Y(mb) + 4, mb))
    o.append('<line x1="50" x2="%d" y1="%.1f" y2="%.1f" class="lim"/><text x="%d" y="%.1f" class="limt" text-anchor="end">Pi 4 · 1 GB (~%d MB)</text>' % (w - 20, Y(RAM_PI_MB), Y(RAM_PI_MB), w - 22, Y(RAM_PI_MB) - 6, RAM_PI_MB))
    k = 0
    for t, f in d['fasi']:
        if f in ('PLAY', 'REC') or f.startswith('foto'):
            o.append('<line x1="%.1f" x2="%.1f" y1="20" y2="%d" class="f"/><text x="%.1f" y="%d" class="ax">%s</text>' % (X(t), X(t), h - 30, X(t) + 3, 12 + (k % 3) * 11, html.escape(f.replace('foto: ', '')[:22])))
            k += 1
    o.append('<polyline points="%s" class="sys"/>' % sist)
    o.append('<polyline points="%s" class="ram"/>' % pts)
    o.append('<text x="50" y="%d" class="ax">0 s</text><text x="%d" y="%d" class="ax" text-anchor="end">%.0f s</text>' % (h - 10, w - 20, h - 10, T))
    o.append('</svg>')
    return ''.join(o)


CSS = """
:root{--bg:#f6f5f2;--card:#fff;--ink:#1b1b1b;--mute:#6b6b6b;--line:#e4e2dc;--ram:#d0481f;--sys:#9a968c;
--verde:#1f8a4c;--giallo:#b98900;--rosso:#c62f2f}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#151515;--card:#1f1f1f;--ink:#eee;--mute:#a0a0a0;--line:#333;--sys:#777}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,system-ui,sans-serif}
main{max-width:860px;margin:0 auto;padding:28px 16px 60px}h1{font-size:24px;margin:0 0 4px}h2{font-size:16px;margin:28px 0 10px}
.sub{color:var(--mute);margin:0 0 20px}.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:12px 0}
.v{display:flex;gap:12px;flex-wrap:wrap}.v .card{flex:1 1 260px;margin:0}.big{font-size:30px;font-weight:700}
.pill{display:inline-block;padding:2px 10px;border-radius:99px;color:#fff;font-weight:600;font-size:13px}
.verde{background:var(--verde)}.giallo{background:var(--giallo)}.rosso{background:var(--rosso)}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right}
td:first-child,th:first-child{text-align:left}th{color:var(--mute);font-weight:500;font-size:13px}
svg{width:100%;height:auto}.g{stroke:var(--line)}.ax{fill:var(--mute);font-size:11px}.lim{stroke:var(--rosso);stroke-dasharray:5 4}
.limt{fill:var(--rosso);font-size:11px}.f{stroke:var(--line);stroke-dasharray:2 3}.ram{fill:none;stroke:var(--ram);stroke-width:2.5}
.sys{fill:none;stroke:var(--sys);stroke-width:1.5;stroke-dasharray:4 3}.leg{color:var(--mute);font-size:13px}
.bar{height:8px;border-radius:4px;background:var(--ram)}.wrap{overflow-x:auto}
"""


def pagina(cartelle, ultimo=False):
    dati = [carica(c) for c in cartelle]
    d = dati[-1] if ultimo else dati[0]
    txt, r, ram, cpu = testo(d)
    o = ['<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
         '<title>Prova Raspberry Pi</title><style>%s</style></head><body><main>' % CSS]
    o.append('<h1>Il lettore su un Raspberry Pi 4 da 1 GB</h1>')
    if d.get('esito'):
        o.append('<p><span class="pill rosso">%s</span></p>' % html.escape(d['esito']))
    o.append('<p class="sub">Prova "%s" · %.0f secondi · simulata sul Mac con RAM e CPU limitate come il Pi</p>' % (html.escape(r['nome']), d['durata_reale']))
    o.append('<div class="v"><div class="card"><div class="leg">RAM sul Pi (programma + sistema)</div><div class="big">%.0f MB</div>'
             '<div class="leg">su circa %d MB · %.0f%%</div><p><span class="pill %s">%s</span></p></div>' % (r['totale_pi'], RAM_PI_MB, r['quota'] * 100, ram[0], ram[1]))
    o.append('<div class="card"><div class="leg">Fluidità</div><div class="big">%.1f letture/s</div><div class="leg">%d buchi nel suono</div>'
             '<p><span class="pill %s">%s</span></p></div></div>' % (r['letture_s'], r['buchi'], cpu[0], html.escape(cpu[1])))
    o.append('<h2>RAM nel tempo</h2><div class="card">%s<div class="leg">Linea piena: programma + sistema (stima %d MB, tratteggio grigio). Linea rossa: la RAM del Pi.</div></div>' % (grafico(d), SISTEMA_MB))
    funz = sorted(d['funzioni'].items(), key=lambda x: -x[1]['totale_s'])
    mx = max([v['totale_s'] for _, v in funz] + [1e-9])
    o.append('<h2>Quanto lavora ogni funzione</h2><div class="card wrap"><table><tr><th>Funzione</th><th>Volte</th><th>Media</th><th>Peggiore</th><th>% del tempo</th><th></th></tr>')
    for k, v in funz:
        p = v['totale_s'] / (d['durata_reale'] or 1) * 100
        o.append('<tr><td>%s</td><td>%d</td><td>%.1f ms</td><td>%.0f ms</td><td>%.1f%%</td><td style="width:120px"><div class="bar" style="width:%.0f%%"></div></td></tr>'
                 % (html.escape(k), v['volte'], v['media_ms'], v['max_ms'], p, v['totale_s'] / mx * 100))
    o.append('</table></div>')
    o.append('<h2>RAM all\'avvio, pezzo per pezzo</h2><div class="card wrap"><table><tr><th>Pezzo</th><th>Aggiunge</th><th>Totale</th></tr>')
    prima = 0
    for nome, b in d['avvio']:
        o.append('<tr><td>%s</td><td>%.1f MB</td><td>%.0f MB</td></tr>' % (html.escape(nome), (b - prima) / MB, b / MB))
        prima = b
    o.append('</table></div>')
    if len(dati) > 1:
        o.append('<h2>Confronto: cosa succede togliendo le funzioni</h2><div class="card wrap"><table><tr><th>Prova</th><th>RAM programma</th><th>Totale sul Pi</th><th>CPU</th><th>Letture/s</th><th>Buchi audio</th></tr>')
        for x in dati:
            q = riassunto(x)
            g = giudizio(q)
            o.append('<tr><td>%s</td><td>%.0f MB</td><td><span class="pill %s">%.0f MB</span></td><td>%.0f%%</td><td>%.1f</td><td>%s</td></tr>'
                     % (html.escape(q['nome']), q['rss'], g[0][0], q['totale_pi'], q['cpu'], q['letture_s'],
                        'chiuso dopo %.0f s' % q['dopo_s'] if q['chiuso'] else q['buchi']))
        o.append('</table></div>')
    o.append('<h2>Report completo</h2><div class="card wrap"><pre>%s</pre></div>' % html.escape(txt))
    o.append('<p class="leg">La RAM misurata qui è affidabile (stesso tipo di processore ARM e stessi programmi del Pi). La CPU è una stima: '
             'il Mac va limitato per assomigliare al Pi, quindi i tempi vanno confermati sul Pi vero.</p></main></body></html>')
    return '\n'.join(o), txt


def tabella_confronto(cartelle):
    L = ['', ' CONFRONTO', '   %-22s %8s %10s %6s %9s %6s' % ('prova', 'RAM prog', 'tot. Pi', 'CPU', 'letture/s', 'buchi')]
    for c in cartelle:
        q = riassunto(carica(c))
        g = giudizio(q)
        L.append('   %-22s %6.0f MB %7.0f MB %5.0f%% %9.1f %6s  %s' % (q['nome'][:22], q['rss'], q['totale_pi'], q['cpu'], q['letture_s'],
                                                             '-' if q['chiuso'] else q['buchi'], 'CHIUSO dopo %.0f s: RAM finita' % q['dopo_s'] if q['chiuso'] else g[0][0]))
    return '\n'.join(L)


def main(argv):
    uscita = None
    ultimo = False
    if argv[:1] == ['--ultimo']:      # pagina principale sull'ultima prova (la più pesante)
        ultimo, argv = True, argv[1:]
    if argv[:1] == ['--uscita']:
        uscita, argv = argv[1], argv[2:]
    cartelle = [c for c in argv if os.path.exists(os.path.join(c, 'misure.json'))]
    if not cartelle:
        print('Nessuna misura trovata (misure.json). La prova si è fermata prima della fine?')
        return 1
    uscita = uscita or cartelle[0]
    os.makedirs(uscita, exist_ok=True)
    pag, txt = pagina(cartelle, ultimo)
    with open(os.path.join(uscita, 'report.html'), 'w') as f:
        f.write(pag)
    with open(os.path.join(uscita, 'report.txt'), 'w') as f:
        f.write(txt + '\n')
    if len(cartelle) > 1:
        t = tabella_confronto(cartelle)
        print(t)
        with open(os.path.join(uscita, 'report.txt'), 'a') as f:
            f.write(t + '\n')
    else:
        print(txt)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
