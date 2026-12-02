"""Trovare il foglio A4 e la matrice nella foto, e leggerli. Porting in Python (OpenCV + numpy) della lettura
della web app v7 (detectSheet, readSheet, classifyQ, readMatrix), con gli stessi numeri."""
import cv2
import numpy as np

from .config import COLS, ROWS

DET_W = 640                     # risoluzione della ricerca dei fogli (come la v7)
SUB_W, SUB_H = COLS * 3, ROWS * 3   # 3 punti per casella in orizzontale e in verticale, come la v7
READ = (6.0, 6.0, 285.0, 198.0)     # parte del foglio A4 (297 x 210 mm) che suona: 6 mm di margine
TWN, THN = 8, 6                 # griglia del "bianco vicino" (toglie ombre e luce che cala)
CELLA = 24                      # pixel per casella della matrice raddrizzata
FLAUTO, VIOLINO, PIANO, CHITARRA, BASSO = range(5)


# ---------------------------------------------------------------- ricerca dei fogli
def _angoli(cnt):
    """4 angoli come nella v7: estremi di x+y e x-y (alto-sx, alto-dx, basso-dx, basso-sx)."""
    p = cnt.reshape(-1, 2).astype(np.float32)
    s, d = p[:, 0] + p[:, 1], p[:, 0] - p[:, 1]
    return np.array([p[s.argmin()], p[d.argmax()], p[s.argmax()], p[d.argmin()]], np.float32)


def _forma(q):
    top, bot = np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3])
    lef, rig = np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1])
    a, b = (top + bot) / 2, (lef + rig) / 2
    return max(a, b) / max(1.0, min(a, b)), cv2.contourArea(q)


def trova_fogli(frame):
    """Cerca il foglio A4 e la matrice (striscia 4:1) dai bordi chiari della carta.
    Restituisce (angoli_foglio, angoli_matrice) in pixel della foto, None se non trovati."""
    h0, w0 = frame.shape[:2]
    sc = min(1.0, DET_W / w0)
    small = cv2.resize(frame, (int(w0 * sc), int(h0 * sc)), interpolation=cv2.INTER_AREA)
    lum = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    lum = cv2.dilate(lum, np.ones((3, 3), np.uint8))       # tolgo le righe sottili a matita
    h, w = lum.shape
    n = w * h
    t1, _ = cv2.threshold(lum, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    soglie = [int(t1)] + list(range(int(t1) + 10, 248, 10))   # la carta è la zona più chiara: provo più soglie
    candidati = []
    for th in soglie:
        mask = (lum > th).astype(np.uint8)
        nl, lab, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
        for i in range(1, nl):
            x, y, bw, bh, area = st[i]
            if area < n * 0.003 or x == 0 or y == 0 or x + bw >= w or y + bh >= h:
                continue
            roi = (lab[y:y + bh, x:x + bw] == i).astype(np.uint8)
            cnts, _ = cv2.findContours(roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not cnts:
                continue
            c = max(cnts, key=cv2.contourArea)
            q = _angoli(c) + np.float32([x, y])
            asp, qa = _forma(q)
            if qa <= 0 or cv2.contourArea(c) / qa < 0.85:     # deve essere un quadrilatero pieno
                continue
            candidati.append((q / sc, asp, qa / n))
    foglio = [c for c in candidati if 1.2 <= c[1] < 3.1 and c[2] > 0.02]
    matrice = [c for c in candidati if 3.1 <= c[1] < 8.0]
    F = max(foglio, key=lambda c: c[2])[0] if foglio else None
    M = None
    if matrice:
        if F is not None:   # la matrice non può essere dentro il foglio
            matrice = [c for c in matrice if cv2.pointPolygonTest(F.reshape(-1, 1, 2), tuple(map(float, c[0].mean(0))), False) < 0]
        if matrice:
            M = max(matrice, key=lambda c: c[2])[0]
    # la matrice sta "sopra" il foglio: se nella foto è sotto, la camera guarda dall'altro lato e giro tutto di 180°
    if F is not None and M is not None and M[:, 1].mean() > F[:, 1].mean():
        F, M = np.roll(F, 2, axis=0), np.roll(M, 2, axis=0)
    return F, M


# ---------------------------------------------------------------- lettura del foglio
def _hsv(r, g, b):
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    dl = mx - mn
    safe = np.where(dl > 1e-6, dl, 1)
    h = np.where(mx == r, 60 * np.mod((g - b) / safe, 6),
                 np.where(mx == g, 60 * ((b - r) / safe + 2), 60 * ((r - g) / safe + 4)))
    h = np.where(dl > 1e-6, h, 0)
    h = np.where(h < 0, h + 360, h)
    s = np.where(mx > 0, dl / np.where(mx > 0, mx, 1), 0)
    return h, s, mx


def classifica(h, s, v, sat_th, bass_th):
    """Colore -> strumento (classifyQ della v7). -1 = carta."""
    out = np.full(h.shape, -1, np.int8)
    col = (s > sat_th) & (v > 0.16)
    out[col & ((h < 31) | (h >= 300))] = CHITARRA
    out[col & (h >= 31) & (h < 78)] = VIOLINO
    out[col & (h >= 78) & (h < 192)] = FLAUTO
    out[col & (h >= 192) & (h < 300)] = PIANO
    scuro = ~col & (v < bass_th)
    tinta = scuro & (s > 0.15) & (v > 0.12)
    out[tinta & (h >= 200) & (h < 268)] = PIANO
    out[tinta & ((h < 18) | (h >= 330))] = CHITARRA
    out[scuro & (out < 0)] = BASSO
    return out


def omografia_foglio(angoli):
    """Dalla foto alla griglia di lettura (SUB_W x SUB_H): gli angoli del foglio 297 x 210 in coordinate della griglia."""
    rx, ry, rw, rh = READ
    gx = lambda mm: (mm - rx) / rw * SUB_W
    gy = lambda mm: (mm - ry) / rh * SUB_H
    dst = np.float32([[gx(0), gy(0)], [gx(297), gy(0)], [gx(297), gy(210)], [gx(0), gy(210)]])
    return cv2.getPerspectiveTransform(np.float32(angoli), dst)


class LettoreFoglio:
    def __init__(self, mano=True):
        self.controllo_mano = mano
        self.pending = [{'sig': None, 'n': 0, 'notes': []} for _ in range(COLS)]
        self.committed = [[] for _ in range(COLS)]
        self.mano = False
        self.ultima = None

    def reset(self):
        self.__init__(self.controllo_mano)

    def leggi(self, frame, H):
        g = cv2.warpPerspective(frame, H, (SUB_W, SUB_H), flags=cv2.INTER_LINEAR)
        self.ultima = g
        rgb = g[:, :, ::-1].astype(np.float32)
        # bianco della carta: generale (80° percentile su un campione) e vicino (griglia 8 x 6, 90° percentile)
        camp = rgb[9::18, 6::12].reshape(-1, 3)
        glob = np.maximum(40, np.percentile(camp, 80, axis=0))
        gl = glob @ [.3, .59, .11]
        lum = rgb @ np.float32([.3, .59, .11])
        tiles = np.zeros((THN, TWN, 3), np.float32)
        th, tw = SUB_H // THN, SUB_W // TWN
        for ty in range(THN):
            for tx in range(TWN):
                L = lum[ty * th:(ty + 1) * th:3, tx * tw:(tx + 1) * tw:3].ravel()
                k = np.argpartition(L, int(len(L) * .9))[int(len(L) * .9)]
                px = rgb[ty * th:(ty + 1) * th:3, tx * tw:(tx + 1) * tw:3].reshape(-1, 3)[k]
                tiles[ty, tx] = glob if px @ [.3, .59, .11] < gl * .72 else np.maximum(40, px)
        wb = cv2.resize(tiles, (SUB_W, SUB_H), interpolation=cv2.INTER_LINEAR)
        n = np.minimum(1.15, rgb / wb)
        r, gg, b = n[..., 0], n[..., 1], n[..., 2]
        mx = np.maximum(np.maximum(r, gg), b)
        mn = np.minimum(np.minimum(r, gg), b)
        ink = (1 - np.minimum(mx, 1)) + np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0) * .8
        # per ogni casella e ogni posizione orizzontale tengo il punto PIÙ inchiostrato dei 3 in verticale
        ink3 = ink.reshape(ROWS, 3, SUB_W)
        best = ink3.argmax(axis=1)                                  # (ROWS, SUB_W)
        sel = lambda ch: np.take_along_axis(ch.reshape(ROWS, 3, SUB_W), best[:, None, :], 1)[:, 0, :]
        h, s, v = _hsv(sel(r), sel(gg), sel(b))
        # soglie adattive (nero e colori chiari) dalla foto
        bassi = v[s < .2]
        dark = np.quantile(np.minimum(1, bassi), .004) if bassi.size else 1
        sat_noise = np.quantile(s, .9)
        sat_th = max(.13, min(.24, sat_noise * 1.5 + .05))
        bass_th = max(.40, min(.62, (dark + .92) / 2 - .04)) if dark < .62 else .40
        cls = classifica(h, s, v, sat_th, bass_th).reshape(ROWS, COLS, 3)
        # voto per casella: lo strumento visto più volte sui 3 punti
        cnt = np.stack([(cls == i).sum(axis=2) for i in range(5)], axis=2)     # (ROWS, COLS, 5)
        votes = cnt.max(axis=2)
        cell = np.where(votes > 0, cnt.argmax(axis=2), -1)
        mani = 0
        rh_mm = READ[3] / ROWS
        for c in range(COLS):
            col = cell[:, c]
            inked = (col >= 0).sum()
            if self.controllo_mano and inked > ROWS * .45:   # probabilmente una mano sopra il foglio
                self.pending[c]['n'] = 0
                mani += 1
                continue
            notes = []
            for ins in np.unique(col[col >= 0]):
                runs, start, gap, vv = [], -1, 0, 0
                for rr in range(ROWS + 1):
                    hit = rr < ROWS and col[rr] == ins
                    if hit:
                        if start < 0:
                            start, vv = rr, 0
                        gap = 0
                        vv += votes[rr, c]
                    elif start >= 0:
                        gap += 1
                        if gap > 1 or rr == ROWS:
                            end = rr - gap
                            if vv >= 2:
                                runs.append((start, end, vv))
                            start, gap = -1, 0
                runs.sort(key=lambda x: -x[2])
                for a, z, _ in runs[:3]:
                    yt, yb = 1 - (a + .5) / ROWS, 1 - (z + .5) / ROWS
                    if (z - a + 1) * rh_mm > 26:
                        notes += [(int(ins), yt), (int(ins), (yt + yb) / 2), (int(ins), yb)]
                    else:
                        notes.append((int(ins), (yt + yb) / 2))
            sig = '|'.join(sorted('%d:%d' % (i, round(y * 60)) for i, y in notes))
            P = self.pending[c]
            if P['sig'] == sig:
                P['n'] += 1
            else:
                P['sig'], P['n'], P['notes'] = sig, 1, notes
            if P['n'] >= 2:
                self.committed[c] = P['notes']   # cambia solo se lo vede 2 volte di fila
        self.mano = mani >= 3
        return sum(len(x) for x in self.committed)


# ---------------------------------------------------------------- lettura della matrice
class LettoreMatrice:
    def __init__(self):
        self.grid = np.zeros((4, 16), bool)
        self.pend = np.zeros((4, 16), bool)
        self.ultima = None

    def reset(self):
        self.__init__()

    def leggi(self, frame, angoli):
        W, H = 16 * CELLA, 4 * CELLA
        M = cv2.getPerspectiveTransform(np.float32(angoli), np.float32([[0, 0], [W, 0], [W, H], [0, H]]))
        g = cv2.warpPerspective(frame, M, (W, H), flags=cv2.INTER_LINEAR)
        self.ultima = g
        gray = cv2.cvtColor(g, cv2.COLOR_BGR2GRAY).astype(np.float32)
        bianco = cv2.dilate(gray, np.ones((CELLA + 1, CELLA + 1), np.uint8))   # ombre morbide: divido per il bianco vicino
        nero = (gray / np.maximum(bianco, 30)) < .55
        q = CELLA // 4
        dentro = nero.reshape(4, CELLA, 16, CELLA)[:, q:CELLA - q, :, q:CELLA - q].mean(axis=(1, 3))
        visto = dentro > .45                        # la forma deve essere colorata almeno per metà circa
        conferma = visto == self.pend               # una casella cambia solo se la vede 2 volte di fila
        self.grid[conferma] = visto[conferma]
        self.pend = visto
        return int(self.grid.sum())


def anteprima(lf, lm, angoli_f, angoli_m, frame, path):
    """Il 'gemello': foto con i fogli trovati + foglio raddrizzato con le note lette + matrice."""
    colori = [(90, 151, 22), (12, 185, 232), (216, 78, 29), (42, 50, 224), (17, 17, 17)]
    vis = cv2.resize(frame, (640, int(640 * frame.shape[0] / frame.shape[1])))
    k = 640 / frame.shape[1]
    for a, c in ((angoli_f, (0, 200, 0)), (angoli_m, (0, 140, 255))):
        if a is not None:
            cv2.polylines(vis, [np.int32(a * k)], True, c, 2)
    sheet = np.full((420, 640, 3), 255, np.uint8)
    if lf.ultima is not None:
        sheet = cv2.resize(lf.ultima, (640, 420))
    for c, notes in enumerate(lf.committed):
        for i, y in notes:
            cv2.circle(sheet, (int((c + .5) / COLS * 640), int((1 - y) * 420)), 5, colori[i], -1)
            cv2.circle(sheet, (int((c + .5) / COLS * 640), int((1 - y) * 420)), 5, (255, 255, 255), 1)
    mat = np.full((120, 640, 3), 255, np.uint8)
    if lm is not None:
        for r in range(4):
            for c in range(16):
                p0 = (c * 40 + 2, r * 30 + 2)
                cv2.rectangle(mat, p0, (p0[0] + 36, p0[1] + 26), (30, 30, 30) if lm.grid[r, c] else (220, 220, 220), -1)
    cv2.imwrite(path, np.vstack([vis, sheet, mat]), [cv2.IMWRITE_JPEG_QUALITY, 80])
