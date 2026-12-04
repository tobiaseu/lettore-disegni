"""Fogli finti per le prove di carico: una foto 'come dalla camera' (tavolo, foglio A4 in prospettiva, matrice sopra)
con il foglio tutto pieno di colore. Si usano con --sorgente pieno oppure --sorgente pieno-a-pezzi."""
import cv2
import numpy as np

PX = 4   # pixel per mm nel disegno del foglio
# colori dei pennarelli (BGR): flauto verde, violino giallo, piano blu, chitarra rossa, basso nero
COLORI = [(90, 151, 22), (12, 185, 232), (216, 78, 29), (42, 50, 224), (25, 25, 25)]


def foglio_pieno(a_pezzi=False):
    """A4 297 x 210 mm: 5 strisce orizzontali lunghe tutto il foglio, una per colore, senza bianco tra loro.
    a_pezzi: ogni striscia è spezzata (2 colonne piene, 2 vuote), così le note ripartono di continuo."""
    W, H = 297 * PX, 210 * PX
    img = np.full((H, W, 3), 250, np.uint8)
    x0, x1, y0, y1 = 8 * PX, 289 * PX, 8 * PX, 202 * PX
    hb = (y1 - y0) / 5
    for i, col in enumerate(COLORI):
        ya, yb = int(y0 + i * hb), int(y0 + (i + 1) * hb)
        if not a_pezzi:
            cv2.rectangle(img, (x0, ya), (x1, yb), col, -1)
        else:
            cw = 285 * PX / 64
            for c in range(0, 64, 4):
                xa = int(6 * PX + c * cw)
                cv2.rectangle(img, (max(x0, xa), ya), (min(x1, int(xa + 2 * cw)), yb), col, -1)
    return img


def matrice_piena():
    """Matrice 297 x 74,25 mm con tutte le 64 caselle colorate."""
    W, H = 297 * PX, int(74.25 * PX)
    img = np.full((H, W, 3), 250, np.uint8)
    cw, ch = W / 16, H / 4
    for r in range(4):
        for c in range(16):
            cv2.rectangle(img, (int(c * cw + cw * .18), int(r * ch + ch * .18)), (int((c + 1) * cw - cw * .18), int((r + 1) * ch - ch * .18)), (20, 20, 20), -1)
    return img


def _incolla(dst, src, quad):
    h, w = src.shape[:2]
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(quad))
    warped = cv2.warpPerspective(src, M, (dst.shape[1], dst.shape[0]))
    mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, (dst.shape[1], dst.shape[0]))
    dst[mask > 128] = warped[mask > 128]


def foto(tipo, w, h):
    """La foto finta in BGR, grande w x h."""
    rng = np.random.default_rng(3)
    img = (np.full((h, w, 3), (118, 120, 122), np.float32) + rng.normal(0, 3, (h, w, 3))).clip(0, 255).astype(np.uint8)
    S = np.float32([w / 1280, h / 720])
    _incolla(img, matrice_piena(), np.float32([[330, 60], [950, 60], [985, 190], [295, 190]]) * S)
    _incolla(img, foglio_pieno(tipo == 'pieno-a-pezzi'), np.float32([[280, 230], [1000, 230], [1080, 660], [200, 660]]) * S)
    return img
