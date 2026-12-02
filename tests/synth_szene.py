"""Synthetischer 3D-Simulator fuer die Kantenmessung (02.12.2026, Nutzer /goal: synthetische Objekte mit bekannten Kanten, synthetische Kameras mit
bekannter Brennweite und Linseneffekten, Methode pruefen, Schwachstellen finden).

Szene = Liste ebener Polygone (Welt-Eckpunkte, Grauwert, Teilname). Welt: X rechts, Y oben, Z vom Betrachter weg.
Kamera = Lochkamera f [px], Bildmitte, Pose (Zentrum C, Blickziel), Brown-Verzeichnung k1/k2 NUR im Foto.
Foto  = 3-fach ueberabgetastet, Lambert-Schattierung (Flaechen verschiedener Richtung = verschiedene Helligkeit), Unschaerfe, Verzeichnung, Rauschen.
Modell = Render ohne Verzeichnung (wie das entzerrte Foto der Kette) -> Teilkarten fuer kante_signiert.messen (teil_fin, teil_vis, teil_d, modell_d).
Entzerren: cv2.undistort mit den GESCHAETZTEN Koeffizienten (Kalibrierfehler pruefbar)."""
import numpy as np, cv2

LICHT = np.array([-0.45, 0.6, -0.66]); LICHT = LICHT / np.linalg.norm(LICHT)


class Kamera:
    def __init__(self, C=(0.0, 0.0, 0.0), ziel=(0.0, 0.0, 10.0), f=1500.0, W=1600, H=1200, k1=0.0, k2=0.0):
        self.f, self.W, self.H, self.k1, self.k2 = float(f), int(W), int(H), float(k1), float(k2)
        self.cx, self.cy = W / 2.0, H / 2.0
        self.C = np.asarray(C, float); z = np.asarray(ziel, float) - self.C; z /= np.linalg.norm(z)
        x = np.cross([0.0, 1.0, 0.0], z); x /= np.linalg.norm(x); y = np.cross(x, z); y /= np.linalg.norm(y)
        self.R = np.stack([x, y, z])                                  # Zeilen: Kamera-x rechts, -y unten, z vorwaerts

    def K(self, s=1.0):
        return np.array([[self.f * s, 0, self.cx * s], [0, self.f * s, self.cy * s], [0, 0, 1.0]])

    def cam(self, P):
        return (np.asarray(P, float) - self.C) @ self.R.T


def newell(P):
    """Flaechennormale eines ebenen Polygons (robust auch bei fast kollinearen ersten Punkten)."""
    P = np.asarray(P, float); Q = np.roll(P, -1, 0)
    n = np.array([np.sum((P[:, 1] - Q[:, 1]) * (P[:, 2] + Q[:, 2])), np.sum((P[:, 2] - Q[:, 2]) * (P[:, 0] + Q[:, 0])), np.sum((P[:, 0] - Q[:, 0]) * (P[:, 1] + Q[:, 1]))])
    return n / np.linalg.norm(n)


def _render(polys, kam, s, mit_grau):
    """-> depth (inf leer), idx (-1 leer), grau. Tiefe exakt je Pixelmitte (Strahl-Ebene), z-Puffer."""
    H, W = kam.H * s, kam.W * s; K = kam.K(s)
    D = np.full((H, W), np.inf, np.float64); I = np.full((H, W), -1, np.int32); G = np.zeros((H, W), np.float32) if mit_grau else None
    for i, p in enumerate(polys):
        V = kam.cam(p["P"])
        if (V[:, 2] < 0.05).any(): continue
        uv = np.stack([K[0, 0] * V[:, 0] / V[:, 2] + K[0, 2], K[1, 1] * V[:, 1] / V[:, 2] + K[1, 2]], 1)
        x0, y0 = np.floor(uv.min(0)).astype(int) - 1; x1, y1 = np.ceil(uv.max(0)).astype(int) + 2
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
        if x0 >= x1 or y0 >= y1: continue
        m = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.fillPoly(m, [np.round((uv - [x0, y0] - 0.5) * 256).astype(np.int32)], 1, lineType=cv2.LINE_8, shift=8)   # Pixelmitte in der Flaeche
        yy, xx = np.nonzero(m)
        if not len(yy): continue
        n = newell(V); c = float(n @ V.mean(0))
        xn = (xx + x0 + 0.5 - K[0, 2]) / K[0, 0]; yn = (yy + y0 + 0.5 - K[1, 2]) / K[1, 1]
        den = n[0] * xn + n[1] * yn + n[2]; z = np.where(np.abs(den) > 1e-9, c / np.where(np.abs(den) > 1e-9, den, 1.0), np.inf)
        Y, X = yy + y0, xx + x0; vor = (z > 0) & (z < D[Y, X])
        D[Y[vor], X[vor]] = z[vor]; I[Y[vor], X[vor]] = i
        if mit_grau:
            nw = newell(p["P"])
            G[Y[vor], X[vor]] = p["grau"] * (0.45 + 0.55 * abs(float(nw @ LICHT)))
    return D, I, G


def foto(polys, kam, hinter=120.0, unschaerfe=0.8, rauschen=3.0, seed=0, s=3, jpg=None):
    """Synthetisches Foto (uint8) MIT Verzeichnung der Kamera."""
    D, I, G = _render(polys, kam, s, True)
    G[I < 0] = hinter
    g = cv2.resize(G, (kam.W, kam.H), interpolation=cv2.INTER_AREA)
    if unschaerfe: g = cv2.GaussianBlur(g, (0, 0), unschaerfe)
    if kam.k1 or kam.k2:                                              # verzeichnetes Bild: Pixel (u_d) zeigt den idealen Ort undistort(u_d)
        yy, xx = np.mgrid[0:kam.H, 0:kam.W].astype(np.float32)
        pts = np.stack([xx.ravel(), yy.ravel()], 1)[:, None, :]
        ideal = cv2.undistortPoints(pts, kam.K(), np.array([kam.k1, kam.k2, 0, 0], float), P=kam.K()).reshape(kam.H, kam.W, 2)
        g = cv2.remap(g, ideal[..., 0].astype(np.float32), ideal[..., 1].astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    g = g + np.random.default_rng(seed).normal(0, rauschen, g.shape)
    g = np.clip(g, 0, 255).astype(np.uint8)
    if jpg: g = cv2.imdecode(cv2.imencode(".jpg", g, [cv2.IMWRITE_JPEG_QUALITY, int(jpg)])[1], cv2.IMREAD_GRAYSCALE)
    return g


def entzerren(g, kam, k1_est, k2_est=0.0):
    if not (k1_est or k2_est): return g
    return cv2.undistort(g, kam.K(), np.array([k1_est, k2_est, 0, 0], float))


def teilkarten(polys, kam, teil):
    """Modellrender ohne Verzeichnung -> (teil_fin, teil_vis, teil_d, modell_d) fuer kante_signiert.messen."""
    D, I, _ = _render(polys, kam, 1, False)
    ids = [i for i, p in enumerate(polys) if p["teil"] == teil]
    Dt, It, _ = _render([polys[i] for i in ids], kam, 1, False)
    fin = np.isfinite(Dt); vis = np.isin(I, ids)
    return fin, vis, np.where(fin, Dt, np.inf).astype(np.float32), np.where(np.isfinite(D), D, np.inf).astype(np.float32)


def messen(foto_polys, modell_polys, kam, teil, k1_est=None, k2_est=0.0, seed=0, knick=False, **kw):
    import kante_signiert as KS
    g = foto(foto_polys, kam, seed=seed, **kw)
    g = entzerren(g, kam, kam.k1 if k1_est is None else k1_est, kam.k2 if k1_est is None else k2_est)
    fin, vis, td, md = teilkarten(modell_polys, kam, teil)
    return KS.messen(g, fin, vis, td, md, kam.f, punkte=False, knick=knick)


# ---- Bausteine ----
def poly(P, grau, teil):
    return {"P": np.asarray(P, float), "grau": float(grau), "teil": teil}


def quader_offen(x0, x1, y0, y1, z0, z1, grau, teil, ohne=()):
    """Seitenflaechen eines Quaders (fuer Laibungen/Gewaende); ohne = Namen weglassen ('vorn','hinten','links','rechts','oben','unten')."""
    F = {"vorn": [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], "hinten": [(x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (x1, y0, z1)],
         "links": [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], "rechts": [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)],
         "unten": [(x0, y0, z0), (x0, y0, z1), (x1, y0, z1), (x1, y0, z0)], "oben": [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]}
    return [poly(v, grau, teil) for k, v in F.items() if k not in ohne]


def wand_mit_loch(X0, X1, Y0, Y1, z, loch, grau, teil, n_bogen=0):
    """Wand als 4 Rechtecke um ein Loch (lx0, lx1, ly0, ly1); n_bogen > 0: Rundbogen oben (Halbkreis ueber der Lochbreite) als Faecher-Polygone."""
    lx0, lx1, ly0, ly1 = loch; P = []
    P.append(poly([(X0, Y0, z), (lx0, Y0, z), (lx0, Y1, z), (X0, Y1, z)], grau, teil))
    P.append(poly([(lx1, Y0, z), (X1, Y0, z), (X1, Y1, z), (lx1, Y1, z)], grau, teil))
    P.append(poly([(lx0, Y0, z), (lx1, Y0, z), (lx1, ly0, z), (lx0, ly0, z)], grau, teil))
    if n_bogen:                              # Rundbogen: Kaempfer bei ly1, Scheitel ly1 + r; Zwickel rechts/links als einfache Polygone
        r = (lx1 - lx0) / 2; cx = (lx0 + lx1) / 2; top = ly1 + r
        bog = lambda a0, a1: [(cx + r * np.cos(a), ly1 + r * np.sin(a), z) for a in np.linspace(a0, a1, n_bogen)]
        P.append(poly([(lx0, top, z), (lx1, top, z), (lx1, Y1, z), (lx0, Y1, z)], grau, teil))
        P.append(poly(bog(0.0, np.pi / 2) + [(lx1, top, z)], grau, teil))
        P.append(poly(bog(np.pi / 2, np.pi) + [(lx0, top, z)], grau, teil))
    else:
        P.append(poly([(lx0, ly1, z), (lx1, ly1, z), (lx1, Y1, z), (lx0, Y1, z)], grau, teil))
    return P
