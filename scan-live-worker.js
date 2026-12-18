/* DIMO v12 · lettura del foglio IN DIRETTA (gira in un Worker: la musica e la pagina non si fermano mai)
   ------------------------------------------------------------------------------------------------------
   Ogni giro riceve un fotogramma della camera (o la foto) e una griglia di punti già calcolata dalla pagina
   (prospettiva + lente grandangolare: dove cade ogni punto del foglio nella foto). Poi:
     1. raddrizza l'A4 a 4 px/mm (1188 x 840), interpolando la griglia: stessa precisione della mappa punto per punto,
        ma la pagina calcola solo 149 x 106 punti invece di un milione;
     2. legge il disegno con lo stesso motore della pagina Play (scan-v12.js): carta, inchiostro, colore, pulizia;
     3. STABILITÀ: un cambiamento entra nella musica solo se
          - due letture di fila lo vedono uguale (una mano che passa, un riflesso, un fotogramma mosso non contano),
          - non è solo il bordo di un segno che "respira" di un pixel (rumore della camera, messa a fuoco),
          - se è una macchia grande comparsa di colpo (una mano, un braccio, l'ombra della testa) deve restare
            ferma per 3 letture di fila;
     4. solo se il disegno è davvero cambiato rifà i tratti della musica, le celle per il device e l'immagine virtuale.
   Equivalente Python per il Raspberry: cv2.remap con la griglia ingrandita (cv2.resize INTER_LINEAR) + gli stessi passi. */
importScripts('scan-v12.js?v=2026-12-18');
var DS = self.DimoScan, W = DS.W, H = DS.H, N = W * H;
var com = null, prev = null, age = new Uint8Array(N), reads = 0;
var EDGE = 8 * 4; /* 8 mm dal bordo del foglio */
var PAL = ['#16975A', '#E8B90C', '#1D4ED8', '#E0322A', '#111111'];

function rectifyGrid(img, grid, gw, gh) {
  /* griglia: punto (gx, gy) = foglio (gx * step, gy * step) mm -> immagine (u, v). Pixel del foglio (x + .5) / 4 mm */
  var IW = img.width, IH = img.height, D = img.data, out = new Uint8ClampedArray(N * 3), step = (W / 4) / (gw - 1);
  /* quanti pixel della foto per ogni pixel del foglio: se sono più di 1,15 prendo 4 campioni (niente scalini né rumore) */
  var du = grid[2] - grid[0], dv = grid[3] - grid[1], sc = Math.hypot(du, dv) / (step * 4), subs = sc > 1.15 ? [.25, .75] : [.5], ns = subs.length;
  for (var y = 0; y < H; y++) for (var x = 0; x < W; x++) {
    var r = 0, g = 0, b = 0;
    for (var sy = 0; sy < ns; sy++) for (var sx = 0; sx < ns; sx++) {
      var fx = (x + subs[sx]) / 4 / step, fy = (y + subs[sy]) / 4 / step, ix = Math.min(gw - 2, fx | 0), iy = Math.min(gh - 2, fy | 0), ax = fx - ix, ay = fy - iy;
      var k = (iy * gw + ix) * 2, k2 = k + gw * 2;
      var u = (grid[k] * (1 - ax) + grid[k + 2] * ax) * (1 - ay) + (grid[k2] * (1 - ax) + grid[k2 + 2] * ax) * ay - .5,
          v = (grid[k + 1] * (1 - ax) + grid[k + 3] * ax) * (1 - ay) + (grid[k2 + 1] * (1 - ax) + grid[k2 + 3] * ax) * ay - .5;
      if (u < 0) u = 0; if (v < 0) v = 0; if (u > IW - 1.001) u = IW - 1.001; if (v > IH - 1.001) v = IH - 1.001;
      var x0 = u | 0, y0 = v | 0, wx = u - x0, wy = v - y0, o = (y0 * IW + x0) * 4, o2 = o + IW * 4;
      var w00 = (1 - wx) * (1 - wy), w10 = wx * (1 - wy), w01 = (1 - wx) * wy, w11 = wx * wy;
      r += D[o] * w00 + D[o + 4] * w10 + D[o2] * w01 + D[o2 + 4] * w11;
      g += D[o + 1] * w00 + D[o + 5] * w10 + D[o2 + 1] * w01 + D[o2 + 5] * w11;
      b += D[o + 2] * w00 + D[o + 6] * w10 + D[o2 + 2] * w01 + D[o2 + 6] * w11;
    }
    var n = ns * ns, q = (y * W + x) * 3; out[q] = r / n; out[q + 1] = g / n; out[q + 2] = b / n;
  }
  return { rgb: out, w: W, h: H, scale: sc };
}

/* confronta la lettura nuova con quella già in musica; ritorna quanti pixel ha cambiato.
   Ogni zona dove la lettura nuova è diversa (pixel vicini diversi = una zona) si decide tutta insieme:
     - solo il bordo di un segno che si allarga o si stringe di 1 px: resta com'era;
     - deve essere vista uguale in N letture di fila: 2 normalmente, 5 se il pezzo è piccolo (< 2,5 mm²) o debole (riga chiara
       al limite della soglia), 8 se è solo un cambio di colore su un pezzetto di riga sottile (agli incroci la camera mescola
       i colori): senza queste regole tremolerebbero dentro e fuori dalla musica;
     - inchiostro nuovo grande (> 1,5 % del foglio, ~30 x 30 mm) che tocca il bordo del foglio = mano o braccio: mai;
       grande ma lontano dal bordo: 6 letture ferme. Un bambino non colora così tanto in un secondo. */
var DBG = null, seen = new Int32Array(N), stack = new Int32Array(N), list = new Int32Array(N), seenId = 0;
function stabilize(L, res) {
  if (!com) { com = new Int8Array(L); return N; }
  var K = res.K, hi = res.hi, lo = res.lo, applied = 0, big = N * .015;
  seenId++; if (seenId > 2e9) { seen.fill(0); seenId = 1; }
  for (var s = 0; s < N; s++) {
    if (L[s] == com[s] || seen[s] == seenId) continue;
    var sp = 0, m = 0, solid = 0, block = 0, newInk = 0, colChg = 0, sure = 0, edge = false; stack[sp++] = s; seen[s] = seenId;
    while (sp) {
      var k = stack[--sp], x = k % W, y = (k / W) | 0; list[m++] = k;
      var cOld = com[k], cNew = L[k], uni = true;
      for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue; var xx = x + dx, yy = y + dy; if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue; var j = yy * W + xx;
        if ((com[j] < 0) != (cOld < 0)) uni = false;
        if (L[j] != com[j] && seen[j] != seenId) { seen[j] = seenId; stack[sp++] = j; }
      }
      if (uni || (cOld >= 0 && cNew >= 0)) solid++;
      if (x + 1 < W && y + 1 < H && L[k + 1] != com[k + 1] && L[k + W] != com[k + W] && L[k + W + 1] != com[k + W + 1]) block++;
      if (cOld < 0) { newInk++; if (K[k] >= hi) sure++; }
      else if (cNew < 0) { if (K[k] < lo) sure++; }
      else colChg++;
      if (x < EDGE || y < EDGE || x >= W - EDGE || y >= H - EDGE) edge = true;
    }
    if (solid < 4 && block < 3) continue;                      /* bordo che respira */
    var need = 2;
    if (newInk > big) { if (edge) continue; need = 6; }         /* mano / braccio */
    else if (newInk + colChg > big) need = 6;
    else if (colChg > m * .5 && m < 150) need = 8;              /* colore incerto su un pezzetto di riga sottile (incroci) */
    else if (m < 40 || sure < (m - colChg) * .5) need = 5;      /* pezzetto piccolo o segno debole */
    var ok = 0; for (var z = 0; z < m; z++) if (age[list[z]] >= need) ok++;
    if (ok < m * .6) continue;
    for (var z2 = 0; z2 < m; z2++) { var q = list[z2]; if (age[q] >= need) { com[q] = L[q]; applied++; } }
    if (DBG) DBG.push([m, s % W, (s / W) | 0, need, newInk, colChg, sure, solid, block, L[s], com[s]]);
  }
  return applied;
}

/* celle 256 x 120 per il resto del programma (device, sequenze salvate, sonograf): colore più presente nella cella */
function cells(res, FC, ROWS) {
  var cls = new Int8Array(FC * ROWS), dk = new Uint8Array(FC * ROWS), K = res.K;
  for (var c = 0; c < FC; c++) {
    var xa = Math.floor(c * W / FC), xb = Math.floor((c + 1) * W / FC);
    for (var r = 0; r < ROWS; r++) {
      var ya = Math.floor(r * H / ROWS), yb = Math.floor((r + 1) * H / ROWS), cnt = [0, 0, 0, 0, 0], n = 0, kmax = 0;
      for (var y = ya; y < yb; y++) for (var x = xa; x < xb; x++) { var i = y * W + x, l = com[i]; n++; if (l >= 0) { cnt[l]++; if (K && K[i] > kmax) kmax = K[i]; } }
      var best = -1, bv = n * .3; for (var q = 0; q < 5; q++) if (cnt[q] > bv) { bv = cnt[q]; best = q; }
      cls[c * ROWS + r] = best; dk[c * ROWS + r] = best < 0 ? 0 : Math.max(60, Math.min(255, Math.round(kmax * 300)));
    }
  }
  return { cls: cls, dk: dk };
}

/* scansione virtuale per il device: un'immagine trasparente per colore, ritagliata sul suo riquadro; mezzo pixel di bordo
   morbido così il segno non è a scalini */
function layers(pal) {
  var out = [], P = pal.map(DS.hexRgb);
  for (var c = 0; c < 5; c++) {
    var x0 = W, y0 = H, x1 = -1, y1 = -1, i, x, y;
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) if (com[y * W + x] == c) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    if (x1 < 0) continue;
    x0 = Math.max(0, x0 - 1); y0 = Math.max(0, y0 - 1); x1 = Math.min(W - 1, x1 + 1); y1 = Math.min(H - 1, y1 + 1);
    var w = x1 - x0 + 1, h = y1 - y0 + 1, d = new Uint8ClampedArray(w * h * 4), col = P[c];
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      var X = x + x0, Y = y + y0; i = Y * W + X; var a = 0;
      if (com[i] == c) a = 255;
      else if ((X > 0 && com[i - 1] == c) || (X < W - 1 && com[i + 1] == c) || (Y > 0 && com[i - W] == c) || (Y < H - 1 && com[i + W] == c)) a = 110;
      if (!a) continue; var q = (y * w + x) * 4; d[q] = col[0]; d[q + 1] = col[1]; d[q + 2] = col[2]; d[q + 3] = a;
    }
    out.push({ c: c, x: x0, y: y0, w: w, h: h, data: d });
  }
  return out;
}
onmessage = function (e) {
  var m = e.data, t0 = performance.now();
  if (m.reset) { com = prev = null; age.fill(0); reads = 0; }
  if (!m.data) return;
  var img = { width: m.w, height: m.h, data: new Uint8ClampedArray(m.data) };
  var rect = rectifyGrid(img, m.grid, m.gw, m.gh), t1 = performance.now(), res = DS.analyze(rect), t2 = performance.now();
  var L = res.labels, changed = m.still && com ? 0 : -1;
  if (m.still) { /* foto ferma: niente da aspettare, la lettura è quella */ var diff = 0; if (com) for (var i = 0; i < N; i++) if (com[i] != L[i]) diff++; if (!com || diff) { com = new Int8Array(L); changed = N; } }
  else { DBG = m.wantLabels ? [] : null; for (var a = 0; a < N; a++) age[a] = prev && prev[a] == L[a] ? (age[a] < 255 ? age[a] + 1 : 255) : 1; changed = stabilize(L, res); }
  prev = L; reads++;
  var out = { dbg: DBG, id: m.id, reads: reads, changed: changed, stats: res.stats, ms: { rect: Math.round(t1 - t0), analyze: Math.round(t2 - t1) }, scale: +rect.scale.toFixed(2) };
  if (changed) {
    var cr = { w: W, h: H, labels: com, K: res.K }, tracks = DS.tracksFromLabels(cr, { fc: m.fc }), ce = cells(cr, m.fc, m.rows), area = [0, 0, 0, 0, 0];
    for (var j = 0; j < N; j++) if (com[j] >= 0) area[com[j]]++;
    var lay = layers(m.pal || PAL), tr = [ce.cls.buffer, ce.dk.buffer];
    lay.forEach(function (ly) { tr.push(ly.data.buffer); });
    out.tracks = tracks; out.cls = ce.cls; out.dk = ce.dk; out.area = area.map(function (a) { return a / N; }); out.layers = lay;
    if (m.wantLabels) { out.labels = new Int8Array(com); tr.push(out.labels.buffer); } /* solo per le prove */
    out.ms.total = Math.round(performance.now() - t0);
    postMessage(out, tr);
  } else { out.ms.total = Math.round(performance.now() - t0); postMessage(out); }
};
