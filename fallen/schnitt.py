"""Schneidet den 16-Sekunden-Film auf 20 Sekunden: Fall und Landung im alten Tempo, der Lauf rund ein Viertel langsamer.
Die Lichtstoesse stecken in den Bildern. Darum rueckt jeder von ihnen (alle 2 Schlaege der Geschichte) auf den naechsten passenden Kick oder Snare des Songs.
 python schnitt.py BILDER_ALT BILDER_NEU [Teil/Teile]   Zwischenbilder aus dem optischen Fluss"""
import sys, numpy as np
FPS, ALT, SCHLAEGE = 24, 384, 40; NEU = SCHLAEGE * FPS // 2
# Schlag der Geschichte -> Schlag im Song. Kicks liegen auf 0,5+4k und 3+4k, Snares auf 1,5+2k, ab 32 spielen keine Drums mehr
KNOTEN = [(0, 0), (4.5, 4.5), (5.5, 5.5), (7.5, 8.5), (9.5, 11), (11.5, 13.5), (13.5, 16.5), (15.5, 19), (17.5, 21.5), (19.5, 24.5), (21.5, 27), (23.5, 29.5), (24.5, 31), (27, 34), (32, 40)]
x, y = np.array(KNOTEN, float).T; h = np.diff(x); d = np.diff(y) / h; w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]; m = np.concatenate([[1.], (w1 + w2) / (w1 / d[:-1] + w2 / d[1:]), [1.]]); m[1] = 1.
def song(b):
    """Schlag der Geschichte -> Schlag im Song, glatt und ohne Ruecksprung"""
    i = np.clip(np.searchsorted(x, b, 'right') - 1, 0, len(h) - 1); t = (b - x[i]) / h[i]; return (2*t**3 - 3*t**2 + 1) * y[i] + (t**3 - 2*t**2 + t) * h[i] * m[i] + (3*t**2 - 2*t**3) * y[i + 1] + (t**3 - t**2) * h[i] * m[i + 1]
_b = np.linspace(0, 32, 64001); _B = song(_b)
def geschichte(B): return np.interp(B, _B, _b)
def quelle(f):
    """Bild des neuen Films (ab 1) -> Bildstelle im alten Film (ab 1, mit Nachkomma)"""
    return 1 + geschichte((f - 1) / FPS * 2) * ALT / 32

if __name__ == '__main__':
    import cv2, os
    alt, neu = sys.argv[1:3]; k, n = map(int, (sys.argv[3] if len(sys.argv) > 3 else '0/1').split('/')); os.makedirs(neu, exist_ok=True); cv2.setNumThreads(1)
    lade = lambda i: cv2.imread(f'{alt}/{(i - 1) % ALT + 1:05d}.png'); dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); dis.setFinestScale(1)
    def zieh(im, fl, t): H, W = fl.shape[:2]; gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)); return cv2.remap(im, gx + fl[..., 0] * t, gy + fl[..., 1] * t, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    for f in range(NEU * k // n + 1, NEU * (k + 1) // n + 1):
        q = float(quelle(f)); i = int(np.floor(q + .03)); t = q - i; a = lade(i)
        if t > .03:
            b = lade(i + 1); ga, gb = (cv2.cvtColor(v, cv2.COLOR_BGR2GRAY) for v in (a, b)); ab, ba = dis.calc(ga, gb, None).astype(np.float32), dis.calc(gb, ga, None).astype(np.float32)
            # Fluss am Zwischenzeitpunkt, dann beide Nachbarbilder dorthin ziehen und dem glauben, dessen Hin- und Rueckweg zusammenpassen
            f0 = zieh(ab, ab, -t) * -t; f1 = zieh(ba, ba, -(1 - t)) * -(1 - t); A, B_ = zieh(a, f0, 1).astype(np.float32), zieh(b, f1, 1).astype(np.float32)
            ea = np.linalg.norm(zieh(ab, f0, 1) * t + f0, axis=2); eb = np.linalg.norm(zieh(ba, f1, 1) * (1 - t) + f1, axis=2); wa = (1 - t) * np.exp(-ea * .5) + 1e-4; wb = t * np.exp(-eb * .5) + 1e-4; w = cv2.GaussianBlur(wa / (wa + wb), (0, 0), 1.5)[..., None]; a = np.clip(A * w + B_ * (1 - w) + .5, 0, 255).astype(np.uint8)
        cv2.imwrite(f'{neu}/{f:05d}.png', a, [cv2.IMWRITE_PNG_COMPRESSION, 3])
