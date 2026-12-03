"""Synthetischer 3D-Simulator fuer die Kantenmessung (02.12.2026, Nutzer /goal: synthetische Objekte mit bekannten Kanten, synthetische Kameras mit
bekannter Brennweite und Linseneffekten, Methode pruefen, Schwachstellen finden).

Szene = Liste ebener Polygone (Welt-Eckpunkte, Grauwert, Teilname). Welt: X rechts, Y oben, Z vom Betrachter weg.
Kamera = Lochkamera f [px], Bildmitte, Pose (Zentrum C, Blickziel), Brown-Verzeichnung k1/k2 NUR im Foto.
Foto  = 3-fach ueberabgetastet, Lambert-Schattierung (Flaechen verschiedener Richtung = verschiedene Helligkeit), Unschaerfe, Verzeichnung, Rauschen.
Modell = Render ohne Verzeichnung (wie das entzerrte Foto der Kette) -> Teilkarten fuer kante_signiert.messen (teil_fin, teil_vis, teil_d, modell_d).
Entzerren: cv2.undistort mit den GESCHAETZTEN Koeffizienten (Kalibrierfehler pruefbar)."""
import os
import numpy as np, cv2

LICHT = np.array([-0.45, 0.6, -0.66]); LICHT = LICHT / np.linalg.norm(LICHT)
# 03.12.2026 Runde 11 SCHLAGSCHATTEN (Schalter SCHLEIFE_SCHATTEN=1, Standard AUS = bitgleich zum bisherigen Render): Punkt im Schatten, wenn der Strahl
# Richtung LICHT ein anderes Polygon trifft; dort nur Restlicht SCHATTEN_RESTLICHT (= Grundlicht 0,45 der Lambert-Schattierung). Echte Falschmeldungen
# 'zu gross' an V3 (Traufkasten unten, Uhr links, Ortsteine rechts): beschattete Unter-/Seitenflaeche verschmilzt mit dem Schlagschatten auf der
# Wand -> die wahre Aussenkante hat keinen Kontrast, die Kante beleuchtet/beschattet INNEN gewinnt (Doku kanten-messen/schleife-synthetik-realitaet.md R11).
SCHATTEN = os.environ.get("SCHLEIFE_SCHATTEN") == "1"
SCHATTEN_RESTLICHT = 0.45

# 02.12.2026 REALISMUS (Schleife Synthetik <-> Realitaet, Nutzer: "in der Realitaet merken, was in der Synthetik noch fehlt, zurueckspielen"):
# Gegenprobe Pruefsatz R3 zeigte an echtem Stein 5 Fehlalarme des Stueckurteils, die glatte Synthetik nicht -> Mauerwerk als Flaechentextur.
STEIN = dict(reihe_m=0.35, laenge_m=(0.4, 0.9), fuge_m=0.02, fuge_dunkel=35.0, stein_streu=12.0, korn_m=0.02, korn_amp=6.0)


def _hash(a, b, seed):
    return np.modf(np.abs(np.sin(a * 12.9898 + b * 78.233 + seed * 37.719) * 43758.5453))[0]


def mauerwerk(u, v, t, seed):
    """Quadermauerwerk in Flaechenkoordinaten u (waagerecht), v (senkrecht) [m] -> Helligkeitsversatz [Grauwerte].
    Reihen t['reihe_m'] hoch, Steine je Reihe zufaellig t['laenge_m'] lang (Versatz je Reihe), Fugen dunkler, Stein-Grundton streut, Korn."""
    r = np.floor(v / t["reihe_m"]); lo, hi = t["laenge_m"]; L = lo + (hi - lo) * _hash(r, 1.0, seed)
    uu = u + L * _hash(r, 2.0, seed); k = np.floor(uu / L)
    fv = np.minimum(v - r * t["reihe_m"], (r + 1) * t["reihe_m"] - v); fu = np.minimum(uu - k * L, (k + 1) * L - uu)
    fuge = (np.minimum(fv, fu) < t["fuge_m"] / 2)
    ton = (_hash(r, k, seed + 3) - 0.5) * 2 * t["stein_streu"]
    korn = (_hash(np.floor(u / t["korn_m"]), np.floor(v / t["korn_m"]), seed + 7) - 0.5) * 2 * t["korn_amp"]
    return ton + korn - fuge * t["fuge_dunkel"]


class Kamera:
    def __init__(self, C=(0.0, 0.0, 0.0), ziel=(0.0, 0.0, 10.0), f=1500.0, W=1600, H=1200, k1=0.0, k2=0.0):
        self.f, self.W, self.H, self.k1, self.k2 = float(f), int(W), int(H), float(k1), float(k2)
        self.cx, self.cy = W / 2.0, H / 2.0
        self.C = np.asarray(C, float); z = np.asarray(ziel, float) - self.C; z /= np.linalg.norm(z)
        x = np.cross([0.0, 1.0, 0.0], z); x /= np.linalg.norm(x); y = np.cross(x, z); y /= np.linalg.norm(y)
        self.R = np.stack([x, y, z])                                  # Zeilen: Kamera-x rechts, -y unten, z vorwaerts

    def gestoert(self, grad, seed):
        """02.12.2026 Realismus: Foto-Kamera mit kleinem Lagefehler (zufaellige Drehung, Std `grad` Grad je Achse) gegen die Modell-Kamera
        (echte SfM-Kameras: Reprojektion ~1-2 px, Modell-Ausrichtung) - Modell wird mit der UNGESTOERTEN Kamera gerendert."""
        import copy, cv2 as _cv2
        k = copy.copy(self); w = np.radians(np.random.default_rng(seed + 991).normal(0.0, grad, 3))
        k.R = _cv2.Rodrigues(w)[0] @ self.R; return k

    def f_fehler(self, rel, seed, ziel_abstand=None):
        """02.12.2026 Runde 5 (Kalibrierung): MODELL-Kamera mit falscher Brennweite f(1+e), e ~ N(0, rel) je Foto (seed) bzw. fest (rel als Liste [e]).
        Wie im SfM ausgeglichen: Kamera rueckt entlang der Blickachse um d*e zurueck, damit das Blickziel gleich gross bleibt - Fehler bleibt nur
        in der Tiefe (Teile vor/hinter der Zielebene, Laibungen, Kuppel). Echte Einzelkameras Schwabentor: f p10..p90 = 3 % (Std ~1,2 %)."""
        import copy
        e = float(rel[0]) if isinstance(rel, (list, tuple)) else float(np.random.default_rng(seed + 557).normal(0.0, rel))
        k = copy.copy(self); d = float(ziel_abstand or 10.0)
        k.f = self.f * (1.0 + e); k.C = self.C - self.R[2] * d * e; return k

    def K(self, s=1.0):
        return np.array([[self.f * s, 0, self.cx * s], [0, self.f * s, self.cy * s], [0, 0, 1.0]])

    def cam(self, P):
        return (np.asarray(P, float) - self.C) @ self.R.T


def newell(P):
    """Flaechennormale eines ebenen Polygons (robust auch bei fast kollinearen ersten Punkten)."""
    P = np.asarray(P, float); Q = np.roll(P, -1, 0)
    n = np.array([np.sum((P[:, 1] - Q[:, 1]) * (P[:, 2] + Q[:, 2])), np.sum((P[:, 2] - Q[:, 2]) * (P[:, 0] + Q[:, 0])), np.sum((P[:, 0] - Q[:, 0]) * (P[:, 1] + Q[:, 1]))])
    return n / np.linalg.norm(n)


def schatten_polys(polys, i, licht=None, eps=1e-6):
    """Schlagschatten auf die Ebene von Polygon i: jedes andere Polygon, soweit es auf der Lichtseite der Ebene liegt (Strahl q + t*LICHT, t > 0),
    entlang LICHT auf die Ebene projiziert -> Liste Welt-Polygone in der Ebene i. Exakt fuer ebene Polygone (Strahltest je Punkt der Ebene =
    Punkt-in-Projektion), Teil hinter der Ebene abgeschnitten (Sutherland-Hodgman an t = 0). Empfaenger parallel zum Licht: keine."""
    L = LICHT if licht is None else np.asarray(licht, float)
    n = newell(polys[i]["P"]); c = float(n @ polys[i]["P"].mean(0)); nl = float(n @ L)
    if abs(nl) < 1e-6: return []
    out = []
    for j, q in enumerate(polys):
        if j == i: continue
        P = q["P"]; t = (P @ n - c) / nl
        if t.max() <= eps: continue
        if t.min() <= eps:                                           # Polygon schneidet die Ebene: nur der Teil auf der Lichtseite wirft Schatten
            A = []
            for k in range(len(P)):
                a, b, ta, tb = P[k], P[(k + 1) % len(P)], t[k], t[(k + 1) % len(P)]
                if ta > eps: A.append(a)
                if (ta > eps) != (tb > eps): A.append(a + (b - a) * (ta - eps) / (ta - tb))
            if len(A) < 3: continue
            P = np.array(A); t = (P @ n - c) / nl
        out.append(P - np.outer(np.maximum(t, 0.0), L))
    return out


# 03.12.2026 GPU (Hausregel "alles, was auf die GPU kann"; Profil Schleife: _render + mauerwerk 33 %, T1 50 % der Zeit): Rasterung bleibt cv2.fillPoly
# auf der CPU (exakte Pixelmenge), Tiefe/z-Puffer/Textur/Licht je Pixel in float64 auf der GPU, Divisionen durch Zahlen als Geraete-Tensor (_div).
# Foto/Tiefe/Index bitgleich (Faelle M1 V1 L1 G1 B1 W1 T1 + Schleife, tools/test_kante_gpu.py Teil 3); sin auf CUDA darf 1 ulp abweichen (bisher
# nie sichtbar). Foto-Nachbearbeitung (resize, Blur, Verzeichnung, Rauschen, JPEG) bleibt CPU. SYNTH_GPU=aus = CPU wie bisher; ohne CUDA/torch CPU.
GPU = os.environ.get("SYNTH_GPU", "an")
GPU_BLOCK = 1 << 20          # Pixel je Rechenblock (VRAM-Spitze begrenzen; elementweise -> Ergebnis unabhaengig von der Blockgroesse)
_DEV = []


def _gpu_dev():
    """torch-Geraet oder None (SYNTH_GPU=aus, kein torch, keine CUDA)."""
    if GPU == "aus": return None
    if GPU not in ("an",): raise ValueError(f"SYNTH_GPU={GPU!r} - erlaubt: an, aus")
    if not _DEV:
        import sys
        _tools = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
        if _tools not in sys.path: sys.path.insert(0, _tools)              # kante_gpu.skalar
        import kante_gpu
        _DEV.append(kante_gpu.geraet())
    return _DEV[0]


def _div(a, b):
    """a / b wie numpy (korrekt gerundete Division). torch rechnet Tensor / Python-Zahl als a * (1/b) (CUDA-Optimierung, 1 ulp daneben) ->
    Zahl als 0-dim-Tensor auf dem Geraet."""
    import torch
    from kante_gpu import skalar
    if not torch.is_tensor(a): a = skalar(a, b.dtype, b.device)
    if not torch.is_tensor(b): b = skalar(b, a.dtype, a.device)
    return a / b


def _hash_t(a, b, seed):
    import torch
    x = a * 12.9898 + b * 78.233 + seed * 37.719
    return torch.frac(torch.abs(torch.sin(x) * 43758.5453))


def _mauerwerk_t(u, v, t, seed):
    """mauerwerk() auf torch (gleiche Formel, gleiche Reihenfolge der Operationen)."""
    import torch
    r = torch.floor(_div(v, t["reihe_m"])); lo, hi = t["laenge_m"]; L = lo + (hi - lo) * _hash_t(r, 1.0, seed)
    uu = u + L * _hash_t(r, 2.0, seed); k = torch.floor(_div(uu, L))
    fv = torch.minimum(v - r * t["reihe_m"], (r + 1) * t["reihe_m"] - v); fu = torch.minimum(uu - k * L, (k + 1) * L - uu)
    fuge = (torch.minimum(fv, fu) < t["fuge_m"] / 2)
    ton = (_hash_t(r, k, seed + 3) - 0.5) * 2 * t["stein_streu"]
    korn = (_hash_t(torch.floor(_div(u, t["korn_m"])), torch.floor(_div(v, t["korn_m"])), seed + 7) - 0.5) * 2 * t["korn_amp"]
    return ton + korn - fuge.double() * t["fuge_dunkel"]


def _render_gpu(polys, kam, s, mit_grau, schatten, dev):
    """wie _render, Pixelarbeit auf der GPU -> (D, I, G) als torch-Tensoren auf dev."""
    import torch
    from kante_gpu import skalar
    H, W = kam.H * s, kam.W * s; K = kam.K(s)
    D = torch.full((H, W), float("inf"), dtype=torch.float64, device=dev); I = torch.full((H, W), -1, dtype=torch.int32, device=dev)
    G = torch.zeros((H, W), dtype=torch.float32, device=dev) if mit_grau else None
    for i, p in enumerate(polys):
        V = kam.cam(p["P"])
        if (V[:, 2] < 0.05).any(): continue
        uv = np.stack([K[0, 0] * V[:, 0] / V[:, 2] + K[0, 2], K[1, 1] * V[:, 1] / V[:, 2] + K[1, 2]], 1)
        x0, y0 = np.floor(uv.min(0)).astype(int) - 1; x1, y1 = np.ceil(uv.max(0)).astype(int) + 2
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
        if x0 >= x1 or y0 >= y1: continue
        m = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.fillPoly(m, [np.round((uv - [x0, y0] - 0.5) * 256).astype(np.int32)], 1, lineType=cv2.LINE_8, shift=8)
        sm = None
        if mit_grau and schatten:
            sm = np.zeros_like(m)
            for Q in schatten_polys(polys, i):
                Vq = kam.cam(Q)
                if (Vq[:, 2] < 0.05).any(): continue
                uq = np.stack([K[0, 0] * Vq[:, 0] / Vq[:, 2] + K[0, 2], K[1, 1] * Vq[:, 1] / Vq[:, 2] + K[1, 2]], 1)
                if np.abs(uq).max() > 4e6: continue
                cv2.fillPoly(sm, [np.round((uq - [x0, y0] - 0.5) * 256).astype(np.int32)], 1, lineType=cv2.LINE_8, shift=8)
            sm = torch.from_numpy(sm).to(dev)
        nz = torch.nonzero(torch.from_numpy(m).to(dev))
        if not len(nz): continue
        n = newell(V); c = float(n @ V.mean(0))
        if mit_grau:
            nw = newell(p["P"]); licht0 = 0.45 + 0.55 * abs(float(nw @ LICHT))
            if p.get("textur"):
                e1 = np.cross([0.0, 1.0, 0.0], nw); e1 = e1 / np.linalg.norm(e1) if np.linalg.norm(e1) > 1e-6 else np.array([1.0, 0.0, 0.0])
                e2 = np.cross(nw, e1); R = kam.R; C = kam.C      # Pw = Pc @ R + C, q = Pw @ e - als Summen ausgeschrieben
        for b0 in range(0, len(nz), GPU_BLOCK):
            yy, xx = nz[b0:b0 + GPU_BLOCK, 0], nz[b0:b0 + GPU_BLOCK, 1]
            xn = _div((xx + x0).double() + 0.5 - K[0, 2], K[0, 0]); yn = _div((yy + y0).double() + 0.5 - K[1, 2], K[1, 1])   # wie numpy: int64 -> float64
            den = float(n[0]) * xn + float(n[1]) * yn + float(n[2]); gd = torch.abs(den) > 1e-9
            z = torch.where(gd, _div(c, torch.where(gd, den, torch.ones_like(den))), torch.full_like(den, float("inf")))
            Y, X = yy + y0, xx + x0; vor = (z > 0) & (z < D[Y, X])
            Yv, Xv, zv = Y[vor], X[vor], z[vor]
            D[Yv, Xv] = zv; I[Yv, Xv] = i
            if mit_grau:
                g_ = torch.full((len(zv),), p["grau"], dtype=torch.float32, device=dev)
                if p.get("textur"):
                    P0, P1 = xn[vor] * zv, yn[vor] * zv
                    Pw = [P0 * float(R[0, j]) + P1 * float(R[1, j]) + zv * float(R[2, j]) + float(C[j]) for j in range(3)]
                    q1 = Pw[0] * float(e1[0]) + Pw[1] * float(e1[1]) + Pw[2] * float(e1[2]); q2 = Pw[0] * float(e2[0]) + Pw[1] * float(e2[1]) + Pw[2] * float(e2[2])
                    g_ = g_ + _mauerwerk_t(q1, q2, p["textur"], p.get("seed", i)).float()
                if sm is not None:
                    im_schatten = sm[yy[vor], xx[vor]].bool()
                    licht = torch.where(im_schatten, skalar(SCHATTEN_RESTLICHT, torch.float32, dev), skalar(licht0, torch.float32, dev))
                    G[Yv, Xv] = g_ * licht
                else:
                    G[Yv, Xv] = g_ * licht0
    return D, I, G


def _render(polys, kam, s, mit_grau, schatten=False):
    """-> depth (inf leer), idx (-1 leer), grau. Tiefe exakt je Pixelmitte (Strahl-Ebene), z-Puffer.
    schatten (03.12. Runde 11): Pixel im Schlagschatten eines anderen Polygons (schatten_polys, ins Bild projiziert) bekommen nur SCHATTEN_RESTLICHT."""
    dev = _gpu_dev()
    if dev is not None:
        D, I, G = _render_gpu(polys, kam, s, mit_grau, schatten, dev)
        return D.cpu().numpy(), I.cpu().numpy(), (None if G is None else G.cpu().numpy())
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
            g_ = np.full(int(vor.sum()), p["grau"], np.float32)
            if p.get("textur"):                                        # Flaechenkoordinaten: Weltpunkt je Pixel, Basis waagerecht/entlang der Flaeche
                Pc = np.stack([xn[vor] * z[vor], yn[vor] * z[vor], z[vor]], 1); Pw = Pc @ kam.R + kam.C
                e1 = np.cross([0.0, 1.0, 0.0], nw); e1 = e1 / np.linalg.norm(e1) if np.linalg.norm(e1) > 1e-6 else np.array([1.0, 0.0, 0.0])
                e2 = np.cross(nw, e1); q = Pw                       # Weltursprung als Bezug: angrenzende Flaechen derselben Ebene nahtlos
                g_ = g_ + mauerwerk(q @ e1, q @ e2, p["textur"], p.get("seed", i)).astype(np.float32)
            licht = 0.45 + 0.55 * abs(float(nw @ LICHT))
            if schatten:
                sm = np.zeros_like(m)
                for Q in schatten_polys(polys, i):
                    Vq = kam.cam(Q)
                    if (Vq[:, 2] < 0.05).any(): continue                  # ANNAHME: Schatten hinter/nahe der Kamera kommen in unseren Szenen nicht vor
                    uq = np.stack([K[0, 0] * Vq[:, 0] / Vq[:, 2] + K[0, 2], K[1, 1] * Vq[:, 1] / Vq[:, 2] + K[1, 2]], 1)
                    if np.abs(uq).max() > 4e6: continue                    # int32-Grenze von fillPoly (shift 8); nur bei Schatten fast in der Kamera

                    cv2.fillPoly(sm, [np.round((uq - [x0, y0] - 0.5) * 256).astype(np.int32)], 1, lineType=cv2.LINE_8, shift=8)
                im_schatten = sm[yy, xx][vor].astype(bool)
                licht = np.where(im_schatten, np.float32(SCHATTEN_RESTLICHT), np.float32(licht))
            G[Y[vor], X[vor]] = g_ * licht
    return D, I, G


def foto(polys, kam, hinter=120.0, unschaerfe=0.8, rauschen=3.0, seed=0, s=3, jpg=None, schatten=None):
    """Synthetisches Foto (uint8) MIT Verzeichnung der Kamera. schatten None = Schalter SCHATTEN (SCHLEIFE_SCHATTEN=1)."""
    sch = SCHATTEN if schatten is None else bool(schatten); dev = _gpu_dev()
    if dev is not None:                                               # GPU: nur das Graubild zurueck (Tiefe/Index der 3-fach-Abtastung bleiben dort)
        _, I, G = _render_gpu(polys, kam, s, True, sch, dev); G[I < 0] = hinter; G = G.cpu().numpy(); del I
    else:
        D, I, G = _render(polys, kam, s, True, schatten=sch)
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


_MODELL_CACHE = {}


def _modell_render(polys, kam):
    """03.12.2026 LAUFZEIT: Render des GANZEN Modells (Tiefe, Index) je Kamera einmal statt je Teil (Schleife: 8 Teile je Foto = 8 x dieselbe Arbeit).
    Schluessel = Inhalt (Eckpunkte, Teilnamen, Kamera), kein id() -> nie veraltet; Ergebnis nur gelesen. Letzte 4 Eintraege."""
    import hashlib
    h = hashlib.sha1()
    for p in polys: h.update(np.ascontiguousarray(p["P"], np.float64).tobytes()); h.update(p["teil"].encode())
    for a in (kam.R, kam.C, kam.K(), np.array([kam.W, kam.H], float)): h.update(np.ascontiguousarray(a, np.float64).tobytes())
    k = h.hexdigest()
    if k not in _MODELL_CACHE:
        D, I, _ = _render(polys, kam, 1, False)
        while len(_MODELL_CACHE) >= 4: _MODELL_CACHE.pop(next(iter(_MODELL_CACHE)))
        _MODELL_CACHE[k] = (D, I)
    return _MODELL_CACHE[k]


def teilkarten(polys, kam, teil):
    """Modellrender ohne Verzeichnung -> (teil_fin, teil_vis, teil_d, modell_d) fuer kante_signiert.messen."""
    D, I = _modell_render(polys, kam)
    ids =[i for i, p in enumerate(polys) if p["teil"] == teil]
    Dt, It, _ = _render([polys[i] for i in ids], kam, 1, False)
    fin = np.isfinite(Dt); vis = np.isin(I, ids)
    return fin, vis, np.where(fin, Dt, np.inf).astype(np.float32), np.where(np.isfinite(D), D, np.inf).astype(np.float32)


def foto_entzerrt(foto_polys, kam, k1_est=None, k2_est=0.0, seed=0, pose_grad=0.0, **kw):
    """Foto wie in messen() (Lagefehler, Verzeichnung, Entzerrung) - einmal je Standpunkt rechnen und an messen(g=...) geben (03.12. Runde 11:
    schleife_vorhersage renderte dasselbe Foto je Teil und fuer ref/ein neu, 16 x dieselbe Arbeit)."""
    g = foto(foto_polys, kam.gestoert(pose_grad, seed) if pose_grad else kam, seed=seed, **kw)
    return entzerren(g, kam, kam.k1 if k1_est is None else k1_est, kam.k2 if k1_est is None else k2_est)


def messen(foto_polys, modell_polys, kam, teil, k1_est=None, k2_est=0.0, seed=0, knick=False, pose_grad=0.0, f_rel=0.0, ziel_abstand=None, g=None, **kw):
    """f_rel (Runde 5): Modell-Kamera mit Brennweitenfehler (Kamera.f_fehler); Foto immer mit der wahren Brennweite.
    g: schon gerechnetes Foto aus foto_entzerrt (gleiche Argumente) - sonst hier gerechnet (bitgleich)."""
    import kante_signiert as KS
    if g is None: g = foto_entzerrt(foto_polys, kam, k1_est, k2_est, seed=seed, pose_grad=pose_grad, **kw)
    km = kam.f_fehler(f_rel, seed, ziel_abstand) if (f_rel if not isinstance(f_rel, (list, tuple)) else f_rel[0]) else kam
    fin, vis, td, md = teilkarten(modell_polys, km, teil)
    r_m = float(os.environ.get("SYNTH_R_M", KS.R_M))   # 03.12. Schwachstelle S1: Suchfenster als Messvariante (nur Synthetik-Schalter)
    # 03.12.2026 Hauptpunkt fuer die Verkuerzung (KS.verkuerzung): Pixel i hat hier die Mitte i + 0,5 (_render) -> in Indexkoordinaten cx - 0,5
    return KS.messen(g, fin, vis, td, md, km.f, punkte=False, knick=knick, r_m=r_m, pp=(km.cx - 0.5, km.cy - 0.5))


# ---- Bausteine ----
def poly(P, grau, teil, textur=None, seed=None):
    d = {"P": np.asarray(P, float), "grau": float(grau), "teil": teil}
    if textur: d["textur"] = STEIN if textur is True else textur
    if seed is not None: d["seed"] = seed
    return d


def bautoleranz(polys, sigma_m, seed, nur=None):
    """02.12.2026 Realismus Runde 4: das echte Bauteil weicht vom (richtigen) Modell um Bautoleranz/Kantenrundung ab - je TEIL eigene kleine
    Verschiebung in der Flaechenebene (x, y je N(0, sigma_m)) und Groessenaenderung (Kantenversatz N(0, sigma_m) um den Schwerpunkt).
    Gemessen an V3: nach Abzug des Fotoanteils bleiben ~1,2 px je Zone -> Synthetik ohne Toleranz 0,04-0,27 px."""
    rng = np.random.default_rng(seed + 4242); teile = sorted({p["teil"] for p in polys}); out = []
    T = {t: (rng.normal(0, sigma_m, 2), rng.normal(0, sigma_m)) for t in teile}
    for t in teile:
        P = np.concatenate([p["P"] for p in polys if p["teil"] == t]); c = P.mean(0); halb = max(float(np.ptp(P[:, 0])), float(np.ptp(P[:, 1])), 0.2) / 2
        T[t] = (T[t][0], 1.0 + T[t][1] / halb, c)
    for p in polys:
        q = dict(p)
        if nur is None or p["teil"] in nur:
            v, sk, c = T[p["teil"]]; P = c + (p["P"] - c) * np.array([sk, sk, 1.0]); P[:, :2] += v; q["P"] = P
        out.append(q)
    return out


def unmodelliert(polys, seed, n_je_teil=4, tiefe=(0.02, 0.06), groesse=(0.06, 0.25), grau_d=12):
    """03.12.2026 Realismus Runde 8: das echte Bauteil hat Kleinform, die das Modell NICHT hat (Profillippen, Bossen, Ornamentreste, 2-6 cm vor
    der Teilflaeche, 6-25 cm gross) - an echten Fotos die Ursache der Stueck-Falschmeldungen (Pruefsatz: Laterne/Traufkasten/Ortsteine/Uhr,
    Stueckurteil 7 falsch, Synthetik mit glatten Quadern 0). Je Teil n Kloetzchen an zufaelliger Stelle des Teilrands (halb ueber den Rand
    hinaus), gleicher Teilname (Textur passt), Seed fest. Nur fuer die WAHRHEIT (Fotos), nie fuers Modell."""
    rng = np.random.default_rng(seed + 777); out = list(polys)
    for t in sorted({p["teil"] for p in polys}):
        P = np.concatenate([p["P"] for p in polys if p["teil"] == t]); g = int(np.median([p["grau"] for p in polys if p["teil"] == t]))
        x0, y0, zf = P[:, 0].min(), P[:, 1].min(), P[:, 2].min(); x1, y1 = P[:, 0].max(), P[:, 1].max()
        for _ in range(n_je_teil):
            a, b = rng.uniform(*groesse, 2) / 2; tf = rng.uniform(*tiefe); seite = rng.integers(4)
            if seite < 2: cx = rng.uniform(x0, x1); cy = (y0, y1)[seite]
            else: cy = rng.uniform(y0, y1); cx = (x0, x1)[seite - 2]
            out += quader_offen(cx - a, cx + a, cy - b, cy + b, zf - tf, zf, int(np.clip(g + rng.integers(-grau_d, grau_d + 1), 0, 255)), t, ohne=("hinten",))
    return out


def einheitlich(polys, streu=6.0, seed=0):
    """03.12.2026 Realismus Runde 9: ECHTES Mauerwerk ist EIN Material - Teile unterscheiden sich vom Hintergrund nur durch Schattierung und kleine
    Farbstreuung, nicht durch eigene Grauwerte (Synthetik bisher 95..215 je Teil -> jede Aussenkante kontrastreich; echt aussen_ohne_kante p50 0,54
    gegen synth 0,14). Alle Teile auf den Median-Grauwert der Szene, je Teil +- streu (Seed fest)."""
    g0 = float(np.median([p["grau"] for p in polys])); rng = np.random.default_rng(seed + 99)
    d = {t: rng.uniform(-streu, streu) for t in sorted({p["teil"] for p in polys})}
    return [dict(p, grau=g0 + d[p["teil"]]) for p in polys]


def mit_textur(polys, textur=True, nur=None):
    """Kopie der Szene, Polygone (alle oder Teile in `nur`) mit Mauerwerk; Seed je Teilname, damit Nachbarflaechen eines Teils zusammenpassen."""
    out = []
    for p in polys:
        q = dict(p)
        if nur is None or p["teil"] in nur:
            q["textur"] = STEIN if textur is True else textur; q["seed"] = (sum(map(ord, p["teil"])) % 97) + 0.5
        out.append(q)
    return out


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
