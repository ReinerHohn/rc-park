#!/usr/bin/env python3
"""kanten_tiefenprobe_nah.py - KANTEN-TIEFENPROBE NUR MIT NAHKAMERAS (11.12.2026, Plan P-J, Finder-Luecke Sued-Torbogen).
Synonyme: Tiefenprobe, Kantentiefe nah, Nahkamera-Sweep, Laibungskante, Vorderkante/Hinterkante, Parallaxe-Kante, Mehrbild-Kantenlage, Tiefenfehler einer Kante.
Verwandt: tools/abweichungsfinder.py (sieht Kanten nur im Bild bis TOL_M; kantentiefe() bei 1280 px ohne Signal am Bogen), tools/fotowahl.py (EINE Fotowahl:
sicht/Blick/Aufloesung/Kameralage/Stoermaske/Schaerfe/Standort), tools/foto_mass.py --tri (Handpicks), tools/kanten_tiefe_sweep.py (Sweep fuer Fotokanten ohne Modell).

WARUM: Der Finder vergleicht Modell- und Fotokanten IM BILD. Liegt eine Modellkante in der falschen TIEFE, aber im Bild auf einer echten Fotokante
(Sued-Torbogen 11.12.: runde Innenkante aus der 0,75 m tiefen Laibungs-Hinterkante gebaut, von der Strasse fallen beide im Bild zusammen), bleibt der
Fehler unter der Toleranz (Scheitel: 'zuviel' 0,08-0,10 m). Eine Kante in 3D legt erst die MEHRBILD-Uebereinstimmung fest: nur am wahren Ort passt die
Kante in allen Nahfotos zugleich. Diese Probe misst das - ohne Gestalt zu bauen (nur Pruefung, OBERSTE REGEL: Gestalt bleibt bei den Fotokanten-Stufen).

VERFAHREN (generisch, jede Kante, jedes Objekt):
 1. Modellkanten im Kasten: Knick > abweichungsfinder.KNICK_GRAD zwischen Nachbarflaechen, Proben alle PROBE_M; Tiefe w je Probe entlang der Wandnormale N
    (Vorgabe oder flaechengewichtete Hauptnormale im Kasten). 'vorn' = Tiefe <= halbes Tiefenfenster hinter der vordersten Kante, sonst 'tief'
    (Laibungs-Hinterkanten, Ruecksprung). Kanten, die selbst in die Tiefe laufen (Winkel zu N < 60 Grad), haben keinen Tiefen-Rahmen.
 2. Nahkameras ueber fotowahl.fotowahl JE KACHEL (KACHELN x KACHELN der Kastenansicht, Vereinigung; nur SfM-Klasse 'gut', m/px <= aufl_max_m, Kameralage
    <= RP.KAMERA_MAX_M, frei laut Stoermaske, scharf, ein Foto je Standort vordach_profil.STANDORT_MIN_M, mind. RP.MIN_RICHTUNGEN Richtungen),
    Fotos in VOLLER Aufloesung (K-Datei 'bild'). Ohne Kacheln fielen Nahfotos, die nur einen Teil des Kastens zeigen, an 'sicht' heraus.
 3. Je Probe ein Suchgitter in der Ebene senkrecht zur Kante: a = Tiefe (in die Wand, + = tiefer), b = quer (+ = hoeher, wenn die Querachse ueberwiegend
    senkrecht ist - Sturz, Bogenscheitel; sonst + = weg von der Kastenmitte - Gewaende), Schritt PROBE_M, Fenster +-fenster_tiefe / +-fenster_quer;
    zusaetzlich versatz_welt (dx, dy, dz) je Abschnitt. Antwort je Kamera = Fotokante (FK.otsu_canny wie Finder/fotokanten_tor, KONTRASTUNABHAENGIG)
    x cos^2(Kantenrichtung im Foto gegen die projizierte Modellkante), nur wo die Probe laut Modell sichtbar ist (Strahl trifft nicht vorher, SICHT_TOL_M).
 4. Je Abschnitt (Kantenzug x Wuerfel ABSCHNITT_M): Mittel ueber die Proben je Kamera, Karte je Kamera auf ihr Maximum normiert (jede Kamera EINE Stimme),
    Mittel ueber die Kameras -> Karte (a, b). Spitze = unter den lokalen Maxima >= NAH_ANTEIL x Maximum die dem Modell naechste (eine parallele
    Nachbarkante - Steinring 0,44 m ueber dem Scheitel - gewinnt nicht, nur weil sie im Foto staerker ist) = Mehrbild-Triangulation der Kante.
    Leave-one-out je Kamera = Streuung. Urteil 'abweichung', wenn |Versatz| > RP.DRUCK_MIN_M (unter dem Druckmass nicht baubar) UND > 2 x LOO-Streuung
    UND Spitze nicht am Fensterrand UND Spitze/Median >= SPITZE_MIN. Tiefe 'unbestimmt', wenn die Blickrichtungen in der Ebene senkrecht zur Kante
    weniger als PARALLAXE_MIN_GRAD streuen: dann nur Zeile a = 0, und ein Querversatz, den eine Kante in anderer Tiefe auf demselben Sichtstrahl
    erklaeren kann, heisst 'tiefe/quer nicht trennbar'.
 GRENZEN: LOO misst nur Zufall zwischen Kameras, keinen gemeinsamen Posen-/Rahmenfehler; die Tiefe einer Kante ist nur so gut wie die Parallaxe
    (Synthetik T4: 0,1 m hinter einer echten Kante = 'passt'). Gegenprobe Nord-Torbogen f00 (11.12.): Median |Versatz| vorn 0,09 m = Grundrauschen.
Ausgabe: <aus>/tiefenprobe.json (je STL: Abschnitte mit mitte, klasse vorn|tief, versatz_tiefe/quer, loo, urteil; Kameras mit Grund) + Bilder
<aus>/<stl>_<foto>.jpg (Modellkanten ROT, triangulierte Fotokante GRUEN, Ausschnitt in voller Aufloesung). Zeilen 'TIEFENPROBE <stl> <klasse> ...' fuer Logs.
Aufruf: tools/py seg tools/kanten_tiefenprobe_nah.py OBJEKT.json --stl NAME=PFAD [--stl NAME2=PFAD2 ...] --kasten x0 x1 y0 y1 z0 z1 --aus DIR
        [--normale nx ny nz] [--aufl_max_m 0.017] [--n_max 12] [--fenster_tiefe 0.3] [--fenster_quer 0.7] [--kameras a,b,c]
        Mehrere --stl = GEPAARTE Messung: dieselben Kameras fuer alle Staende (Wahl einmal, unabhaengig vom STL).
GPU: torch ueber kante_gpu.geraet_flexibel (GPU frei -> GPU, sonst CPU, gleiches Ergebnis). Budget gpu_budget.txt bzw. JOB_GPU_MB.
Test: tools/test_kanten_tiefenprobe_nah.py (Synthetik ohne GPU: Null, Quer-, Tiefenfehler, Parallaxe-Fall, eine Richtung = unbestimmt, Nachbarkante).
rc 0 = gemessen, 2 = zu wenig Nahkameras (< RP.MIN_FOTOS) oder keine Modellkante im Kasten, 1 = Absturz."""
import os, sys, json, math, argparse, time
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
if HIER not in sys.path: sys.path.insert(0, HIER)

PROBE_M = 0.02            # A Rechenraster: Probenabstand entlang der Kante und Gitterschritt der Suche (2 cm ~ 1-2 px der Nahfotos)
ABSCHNITT_M = 0.25        # A Rechengroesse: Abschnittwuerfel je Kantenzug (Versatz je Abschnitt als konstant angenommen)
SICHT_TOL_M = 0.05        # B Sichtpruefung: Strahl darf die Modellflaeche hoechstens so weit VOR der Probe treffen (Probe liegt auf der Flaeche)
SPITZE_MIN = 1.5          # B Spitze/Median der Abschnittskarte darunter = kein Kantenbeleg (flache Karte, Rauschen)
PARALLAXE_MIN_GRAD = 10.0 # B Blickrichtungen senkrecht zur Kante muessen so weit streuen, sonst ist die Tiefe nicht bestimmt
TIEFEN_RAHMEN_MIN = 0.5   # A Geometrie: |N senkrecht zur Kante| darunter (Kante < 60 Grad zur Normale) = Tiefenkante ohne Tiefen-Rahmen
GRAD_SIGMA_PX = 1.0       # A Glaettung vor dem Gradienten (1 Fotopixel)
FENSTER_TIEFE_M = 0.3     # B Suchfenster Tiefe +-: kleiner als der halbe Abstand Vorder-/Hinterkante einer Laibung (Sued-Torbogen 0,6-0,75 m)
NAH_ANTEIL = 0.8          # B Spitzenwahl: naechste lokale Spitze zum Modell, wenn sie >= 0,8 x der hoechsten ist (parallele Nachbarkante, z. B. Steinring 0,44 m ueber dem Scheitel)
KACHELN = 3               # A Fotowahl je Kachel (3 x 3 der Kastenansicht), damit Nahfotos, die nur einen Teil des Kastens zeigen, gewaehlt werden koennen
FENSTER_QUER_M = 0.7      # B Suchfenster quer +-: groesser als der groesste bekannte Formfehler am Bogen (Scheitel 0,56 m, sued_torbogen_1211)


# ------------------------------------------------------------------------------------------------ Modellkanten
def _norm(v):
    v = np.asarray(v, float); n = np.linalg.norm(v, axis=-1, keepdims=True); return v / np.maximum(n, 1e-12)


def hauptnormale(mesh, kasten, kam_mitte=None):
    """Flaechengewichtete Hauptnormale der Flaechen im Kasten, die zu den Kameras zeigen (kam_mitte = mittlerer Kamerastandort; ohne: groesste Flaechenklasse)."""
    lo, hi = np.asarray(kasten[0::2], float), np.asarray(kasten[1::2], float)
    c = mesh.triangles_center; sel = np.all((c >= lo) & (c <= hi), axis=1)
    if not sel.any(): return None
    n = mesh.face_normals[sel]; a = mesh.area_faces[sel]
    if kam_mitte is not None:
        zu = ((np.asarray(kam_mitte, float) - c[sel]) * n).sum(1) > 0; n, a = n[zu], a[zu]
    n = n.copy(); n[:, 2] = 0.0                                             # Wandnormale waagrecht (Fassaden); Decken/Boeden zaehlen nicht
    ok = np.linalg.norm(n, axis=1) > 0.5
    if not ok.any(): return None
    n = _norm(n[ok]); a = a[ok]
    # Hauptrichtung: Flaechensumme je Richtungsklasse (45 Grad), dann gewichtetes Mittel dieser Klasse
    az = (np.degrees(np.arctan2(n[:, 1], n[:, 0])) + 22.5) % 360 // 45
    k = max(set(az.tolist()), key=lambda q: a[az == q].sum())
    return _norm((n[az == k] * a[az == k, None]).sum(0))


def kanten_proben(mesh, kasten, normale, schritt=PROBE_M, knick_grad=None):
    """-> dict(P, T, gt, gq, w, zug, abschnitt, n) aller Knickkanten-Proben im Kasten (Modellrahmen), None ohne Kante."""
    import trimesh, abweichungsfinder as AF
    kg = AF.KNICK_GRAD if knick_grad is None else float(knick_grad)
    lo, hi = np.asarray(kasten[0::2], float), np.asarray(kasten[1::2], float); rand = 2 * ABSCHNITT_M
    c = mesh.triangles_center; sel = np.all((c >= lo - rand) & (c <= hi + rand), axis=1)
    if not sel.any(): return None
    sub = trimesh.Trimesh(vertices=mesh.triangles[sel].reshape(-1, 3), faces=np.arange(3 * sel.sum()).reshape(-1, 3), process=False)
    sub.merge_vertices(digits_vertex=5)
    if len(sub.face_adjacency) == 0: return None
    scharf = sub.face_adjacency_angles > math.radians(kg)
    E = sub.face_adjacency_edges[scharf]; F = sub.face_adjacency[scharf]
    if not len(E): return None
    V = sub.vertices; N = _norm(np.asarray(normale, float)); kmitte = 0.5 * (lo + hi)
    # Kantenzuege: Kanten, die einen Eckpunkt teilen (Union-Find)
    eltern = {}
    def fnd(x):
        while eltern.get(x, x) != x: eltern[x] = eltern.get(eltern[x], eltern[x]); x = eltern[x]
        return x
    for a, b in E: ra, rb = fnd(int(a)), fnd(int(b)); eltern[ra] = rb
    P, T, Z = [], [], []
    for (a, b) in E:
        A, B = V[a], V[b]; L = float(np.linalg.norm(B - A))
        if L < 1e-6: continue
        m = max(1, int(math.ceil(L / schritt))); s = (np.arange(m) + 0.5) / m
        P.append(A + s[:, None] * (B - A)); T.append(np.repeat(((B - A) / L)[None], m, 0)); Z.append(np.full(m, fnd(int(a))))
    P = np.concatenate(P); T = np.concatenate(T); Z = np.concatenate(Z)
    drin = np.all((P >= lo) & (P <= hi), axis=1); P, T, Z = P[drin], T[drin], Z[drin]
    if not len(P): return None
    gt = -(N[None] - (T @ N)[:, None] * T); lgt = np.linalg.norm(gt, axis=1)       # Tiefenachse: -N senkrecht zur Kante (+ = in die Wand)
    rahmen = lgt >= TIEFEN_RAHMEN_MIN
    P, T, Z, gt = P[rahmen], T[rahmen], Z[rahmen], gt[rahmen] / lgt[rahmen, None]
    if not len(P): return None
    # quer + = nach OBEN, wenn die Querachse ueberwiegend senkrecht ist (|z| >= 0,5: Sturz, Bogenscheitel), sonst weg von der Kastenmitte (Gewaende)
    gq = np.cross(T, gt); sg = np.where(np.abs(gq[:, 2]) >= 0.5, np.sign(gq[:, 2]), np.sign(((P - kmitte) * gq).sum(1))); sg[sg == 0] = 1.0; gq = gq * sg[:, None]
    w = -(P @ N); w = w - w.min()                                            # Tiefe hinter der vordersten Kantenprobe
    zid = {z: i for i, z in enumerate(sorted(set(Z.tolist())))}; Zi = np.array([zid[z] for z in Z.tolist()])
    q = np.floor((P - lo) / ABSCHNITT_M).astype(np.int64)
    sch = Zi * 10 ** 9 + q[:, 0] * 10 ** 6 + q[:, 1] * 10 ** 3 + q[:, 2]
    _, ab = np.unique(sch, return_inverse=True)
    return dict(P=P, T=T, gt=gt, gq=gq, w=w, zug=Zi, abschnitt=ab, n=len(P))


# ------------------------------------------------------------------------------------------------ Sicht
# 16.12.2026 LAUFZEIT P-O (Profil kurz_20261216_161602, Fleck 10: 35 Kameras, 17,3 von 60 s im Embree-Szenenaufbau): sichtbar() baute JE KAMERA einen neuen
# RayMeshIntersector (0,49 s Szene) - je Tiefenprobe-Lauf ~584 Aufbauten ~ 285 s von 539 s. Jetzt EIN Intersector je Mesh-Objekt (gleiches Mesh, gleiche
# Szene, gleiche Treffer; trimesh baut die Szene selbst neu, wenn sich das Mesh aendert - Schluessel = Mesh-Hash). Schalter RCPARK_TIEFENPROBE_RAY_CACHE=0
# = alter Weg (Neubau je Aufruf). Nullprobe: tools/test_tiefenprobe_laufzeit.py + gepaarter Lauf (Kopie 161602, nachprobe.json gleich).
_RAY = {}


def _ray_fuer(mesh):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    if os.environ.get("RCPARK_TIEFENPROBE_RAY_CACHE", "1") == "0": return RayMeshIntersector(mesh)
    e = _RAY.get(id(mesh))
    if e is None or e[0] is not mesh:
        _RAY.clear(); e = _RAY[id(mesh)] = (mesh, RayMeshIntersector(mesh))       # nur das juengste Mesh halten (Speicher)
    return e[1]


def sichtbar(mesh, C, P, tol=SICHT_TOL_M):
    """bool (n,): Strahl Kamera -> Probe trifft das Modell nicht frueher als |P-C| - tol."""
    try:
        ray = _ray_fuer(mesh)
    except Exception:
        ray = mesh.ray
    D = P - C[None]; d = np.linalg.norm(D, axis=1); D = D / d[:, None]
    loc, ir, _ = ray.intersects_location(np.repeat(C[None], len(P), 0), D, multiple_hits=False)
    erst = np.full(len(P), np.inf)
    if len(ir): erst[ir] = np.linalg.norm(loc - C[None], axis=1)
    return erst >= d - tol


# ------------------------------------------------------------------------------------------------ Probe
def _geraet():
    try:
        import kante_gpu as KG
        dev = KG.geraet_flexibel("kanten_tiefenprobe_nah", "RCPARK_TIEFENPROBE_GPU")
        if dev is not None: return dev
    except Exception: pass
    import torch; return torch.device("cpu")


def kantenkarte(gray):
    """FOTOKANTEN wie Finder/fotokanten_tor (FK.otsu_canny, kontrastunabhaengig: jede Kante zaehlt gleich, ein dunkles Band ueberstimmt keine Bogenkante)
    mit Richtung im Doppelwinkel: Kanaele E, E cos 2theta, E sin 2theta (theta = Gradientenrichtung), je mit GRAD_SIGMA_PX geglaettet.
    Antwort fuer erwartete Bildnormale phi = 0,5 (E + C cos 2phi + S sin 2phi) = Kante x cos^2(theta - phi). -> float32 (3, H, W)."""
    import cv2, fotokanten_tor as FK
    E = FK.otsu_canny(gray).astype(np.float32)
    g = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), GRAD_SIGMA_PX)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3); m2 = gx * gx + gy * gy + 1e-9
    c2 = (gx * gx - gy * gy) / m2; s2 = 2 * gx * gy / m2
    return np.stack([cv2.GaussianBlur(x, (0, 0), GRAD_SIGMA_PX) for x in (E, E * c2, E * s2)])


def proben_messen(pr, kams, bilder, mesh, fenster_tiefe=FENSTER_TIEFE_M, fenster_quer=FENSTER_QUER_M, schritt=PROBE_M, dev=None):
    """pr = kanten_proben(...); kams {name: fotowahl.Kam} (Originalpixel, Modellrahmen); bilder {name: Graubild W x H}.
    -> dict(karten (n_abschnitt, n_kam, A, B) Summe, zahl (n_abschnitt, n_kam) Proben, a, b, sicht {kam: Anteil}, blick (n_abschnitt, n_kam, 3))."""
    import torch
    dev = dev or _geraet()
    a = np.arange(-fenster_tiefe, fenster_tiefe + 1e-9, schritt); b = np.arange(-fenster_quer, fenster_quer + 1e-9, schritt)
    nA, nB, nS = len(a), len(b), int(pr["abschnitt"].max()) + 1
    namen = list(kams); K = len(namen)
    summe = np.zeros((nS, K, nA, nB), np.float64); zahl = np.zeros((nS, K), np.int64); blick = np.zeros((nS, K, 3)); sicht_ant = {}
    P = torch.tensor(pr["P"], dtype=torch.float64, device=dev); GT = torch.tensor(pr["gt"], dtype=torch.float64, device=dev)
    GQ = torch.tensor(pr["gq"], dtype=torch.float64, device=dev); TT = torch.tensor(pr["T"], dtype=torch.float64, device=dev)
    At = torch.tensor(a, dtype=torch.float64, device=dev); Bt = torch.tensor(b, dtype=torch.float64, device=dev)
    ab = torch.tensor(pr["abschnitt"], dtype=torch.long, device=dev)
    for ki, nm in enumerate(namen):
        k = kams[nm]; img = bilder.get(nm)
        if img is None: continue
        vis = sichtbar(mesh, k.C, pr["P"]); sicht_ant[nm] = round(float(vis.mean()), 3)
        R = torch.tensor(k.R, dtype=torch.float64, device=dev); t = torch.tensor(k.t, dtype=torch.float64, device=dev)

        def proj(X):
            Xc = X @ R.T + t; z = Xc[..., 2].clamp(min=1e-6); x = Xc[..., 0] / z; y = Xc[..., 1] / z; g = 1 + k.k1 * (x * x + y * y)
            return k.f * x * g + k.cx, k.f * y * g + k.cy, Xc[..., 2]
        u0, v0, z0 = proj(P); u1, v1, _ = proj(P + 0.05 * TT)
        dn = torch.stack([-(v1 - v0), u1 - u0], -1); dn = dn / dn.norm(dim=-1, keepdim=True).clamp(min=1e-9)   # Bildnormale der Kante (x, y)
        H0, W0 = img.shape
        ok0 = (z0 > 0.3) & (u0 >= 0) & (u0 < W0) & (v0 >= 0) & (v0 < H0) & torch.tensor(vis, device=dev)
        if int(ok0.sum()) == 0: continue
        # Kantenkarte nur im Ausschnitt Proben +- Suchfenster (volle Aufloesung, Rand 8 px fuer die Glaettung)
        r = int(max(8, 1.5 * math.hypot(fenster_quer, fenster_tiefe) * k.f / float(z0[ok0].min()))) + 8
        x0, x1 = int(max(0, float(u0[ok0].min()) - r)), int(min(W0, float(u0[ok0].max()) + r)); y0, y1 = int(max(0, float(v0[ok0].min()) - r)), int(min(H0, float(v0[ok0].max()) + r))
        if x1 - x0 < 16 or y1 - y0 < 16: continue
        Gn = torch.from_numpy(kantenkarte(np.ascontiguousarray(img[y0:y1, x0:x1]))).to(dev).unsqueeze(0)    # (1, 3, h, w)
        H, W = y1 - y0, x1 - x0
        c2p = (dn[:, 0] ** 2 - dn[:, 1] ** 2).float(); s2p = (2 * dn[:, 0] * dn[:, 1]).float()
        idx = torch.nonzero(ok0).flatten()
        for s0 in range(0, len(idx), 512):
            ii = idx[s0:s0 + 512]
            X = P[ii, None, None] + At[None, :, None, None] * GT[ii, None, None] + Bt[None, None, :, None] * GQ[ii, None, None]   # (m, A, B, 3)
            u, v, z = proj(X); u = u - x0; v = v - y0
            gx = 2 * (u - 0.5) / (W - 1) - 1; gy = 2 * (v - 0.5) / (H - 1) - 1         # Pixelmitte-Konvention (Arrayindex i bei Bildkoordinate i + 0,5)
            grid = torch.stack([gx, gy], -1).reshape(1, -1, 1, 2).float()
            sm = torch.nn.functional.grid_sample(Gn, grid, mode="bilinear", padding_mode="zeros", align_corners=True).reshape(3, len(ii), nA, nB)
            antw = 0.5 * (sm[0] + sm[1] * c2p[ii, None, None] + sm[2] * s2p[ii, None, None])
            antw = antw * ((z > 0.3) & (u >= 0) & (u < W) & (v >= 0) & (v < H)).float()
            s_ab = ab[ii]
            acc = torch.zeros((nS, nA, nB), dtype=torch.float64, device=dev); acc.index_add_(0, s_ab, antw.double())
            summe[:, ki] += acc.cpu().numpy()
            zahl[:, ki] += np.bincount(s_ab.cpu().numpy(), minlength=nS)
            cv = torch.tensor(k.C, dtype=torch.float64, device=dev)[None] - P[ii]; cv = cv / cv.norm(dim=1, keepdim=True)
            bb = torch.zeros((nS, 3), dtype=torch.float64, device=dev); bb.index_add_(0, s_ab, cv); blick[:, ki] += bb.cpu().numpy()
    return dict(karten=summe, zahl=zahl, a=a, b=b, namen=namen, sicht=sicht_ant, blick=blick)


def _spitze(M, nah_anteil=None):
    """Spitze der Karte M (A x B): unter den lokalen Maxima (5 x 5 Gitterschritte) mit Wert >= nah_anteil x Maximum die dem Modell (Kartenmitte) naechste.
    Grund (Sued-Torbogen 11.12., Teilbau-Stand): am Scheitel liegt die Oberkante des Steinrings 0,44 m ueber der Bogenkante und ist im Foto staerker -
    die hoechste Spitze sprang auf die Nachbarkante (quer +0,46), obwohl die Bogenkante selbst passte."""
    from scipy.ndimage import maximum_filter
    na = NAH_ANTEIL if nah_anteil is None else nah_anteil
    M2 = M if M.ndim == 2 else M[None]
    lok = (M2 == maximum_filter(M2, size=5, mode="nearest")) & (M2 >= na * float(M2.max()))
    ii = np.argwhere(lok)
    if not len(ii): i = np.unravel_index(int(np.argmax(M2)), M2.shape)
    else:
        c = (np.array(M2.shape) - 1) / 2.0; i = tuple(ii[int(np.argmin(((ii - c) ** 2).sum(1)))])
    return i if M.ndim == 2 else (i[1],)


def rauschband_laden(pfad=None):
    """Rauschband der Probe (tools/tiefenprobe_flecken.py rauschband, aus Gegenproben an passenden Kanten) -> dict oder None (Datei fehlt)."""
    p = pfad or os.path.join(HIER, "tiefenprobe_rauschen.json")
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return None


def auswerten(pr, mess, min_fotos=None, min_proben=3, schwelle_m=None):
    """Je Abschnitt: Versatz (Tiefe a, quer b) der Mehrbild-Spitze, LOO-Streuung, Parallaxe, Urteil. -> Liste dict.
    schwelle_m (11.12., Rauschband): 'abweichung' erst ueber max(RP.DRUCK_MIN_M, schwelle_m) - Grundrauschen der Probe an passenden Kanten
    (tiefenprobe_rauschen.json band.abschnitt_m); None = altes Verhalten (nur Druckmass). Gilt auch fuer 'unsicher' (LOO-Streuung ueber dem Band)."""
    import rueckprojektion as RP
    mf = RP.MIN_FOTOS if min_fotos is None else int(min_fotos)
    thr = max(RP.DRUCK_MIN_M, float(schwelle_m)) if schwelle_m is not None else RP.DRUCK_MIN_M
    a, b, S, Z = mess["a"], mess["b"], mess["karten"], mess["zahl"]; aus = []
    for s in range(S.shape[0]):
        sel = np.nonzero(pr["abschnitt"] == s)[0]
        kk = [ki for ki in range(S.shape[1]) if Z[s, ki] >= max(min_proben, 0.5 * len(sel))]
        mitte = pr["P"][sel].mean(0); T = _norm(pr["T"][sel].mean(0)); gt = _norm(pr["gt"][sel].mean(0)); gq = _norm(pr["gq"][sel].mean(0))
        e = dict(abschnitt=s, zug=int(pr["zug"][sel[0]]), mitte=[round(float(x), 3) for x in mitte], tangente=[round(float(x), 3) for x in T],
                 achse_tiefe=[round(float(x), 3) for x in gt], achse_quer=[round(float(x), 3) for x in gq],
                 tiefe_m=round(float(np.median(pr["w"][sel])), 3), proben=int(len(sel)), kameras=[mess["namen"][ki] for ki in kk])
        if len(kk) < mf: e.update(urteil="zu wenig Kameras", n_kameras=len(kk)); aus.append(e); continue
        Mk = np.stack([S[s, ki] / max(float(S[s, ki].max()), 1e-12) for ki in kk])
        # Parallaxe: Blickrichtungen in der Ebene senkrecht zur Kante (Tiefe nur bestimmt, wenn sie streuen)
        ang = []
        for ki in kk:
            v = mess["blick"][s, ki]; v = v - (v @ T) * T
            if np.linalg.norm(v) > 1e-9: ang.append(math.degrees(math.atan2(float(v @ gq), float(-(v @ gt)))))
        par = float(max(ang) - min(ang)) if ang else 0.0
        tiefe_ok = par >= PARALLAXE_MIN_GRAD
        # Tiefe unbestimmt -> nur die Zeile a = 0 (Modelltiefe) durchsuchen: Querversatz im Bild, nicht entlang des Sichtstrahl-Grats
        # (Synthetik T1: Laibungs-Hinterkante nur von unten gesehen, Grat-Spitze tiefe -0,24 / quer +0,14 statt 0 / 0)
        a0 = int(np.argmin(np.abs(a)))
        def spitze_(Mm):
            if tiefe_ok: return _spitze(Mm)
            return a0, int(_spitze(Mm[a0])[0])
        M = Mk.mean(0); ia, ib = spitze_(M)
        da, db = float(a[ia]), float(b[ib])
        loo = []
        for j in range(len(kk)):
            ja, jb = spitze_(np.delete(Mk, j, 0).mean(0)); loo.append((float(a[ja]), float(b[jb])))
        loo = np.array(loo); sa = float(np.abs(loo[:, 0] - da).max()); sb = float(np.abs(loo[:, 1] - db).max())
        ref = M if tiefe_ok else M[a0]
        ga = np.unravel_index(int(np.argmax(M)), M.shape) if tiefe_ok else (a0, int(np.argmax(M[a0])))
        if tuple(int(x) for x in ga) != (int(ia), int(ib)): e["hoechste_spitze"] = dict(tiefe_m=round(float(a[ga[0]]), 3), quer_m=round(float(b[ga[1]]), 3), anteil=round(float(M[ia, ib] / M[ga]), 2))
        spitze = float(M[ia, ib] / max(np.median(ref), 1e-9)); rand = (tiefe_ok and ia in (0, len(a) - 1)) or ib in (0, len(b) - 1)
        e.update(n_kameras=len(kk), versatz_tiefe_m=round(da, 3), versatz_quer_m=round(db, 3), versatz_welt=[round(float(x), 3) for x in da * gt + db * gq], loo_tiefe_m=round(sa, 3), loo_quer_m=round(sb, 3),
                 parallaxe_grad=round(par, 1), spitze_median=round(spitze, 2), am_rand=bool(rand))
        betrag = math.hypot(da, db); streu = math.hypot(sa, sb)
        # Tiefe unbestimmt: ein Querversatz db kann eine Kante in anderer Tiefe sein, die im Bild auf dem Sichtstrahl liegt (|a| = |db| / tan phi, phi = mittlerer
        # Blickwinkel zur Frontalen in der Ebene senkrecht zur Kante). Liegt diese Tiefe innerhalb der Modelltiefe im Kasten + Fenster -> nicht trennbar.
        # (Synthetik T1: Laibungs-Hinterkante nur von unten gesehen, die starke Vorderkante liegt auf demselben Strahl -> quer +0,2 'abweichung' ohne Fehler)
        mehrdeutig = False
        if not tiefe_ok and ang:
            tphi = abs(math.tan(math.radians(float(np.mean(ang))))); tiefe_max = float(pr["w"].max()) + float(max(abs(a[0]), abs(a[-1])))
            mehrdeutig = abs(db) > 0 and abs(db) <= tphi * tiefe_max
            e["strahl_tiefe_m"] = round(abs(db) / max(tphi, 1e-9), 2) if tphi > 1e-9 else None
        if spitze < SPITZE_MIN: u = "kein Kantenbeleg"
        elif rand: u = "Spitze am Fensterrand"
        elif mehrdeutig and betrag > thr: u = "tiefe/quer nicht trennbar"
        elif betrag > thr and betrag > 2 * streu: u = "abweichung"
        elif streu > thr: u = "unsicher"
        else: u = "passt"
        e.update(urteil=u, tiefe_bestimmt=tiefe_ok, betrag_m=round(betrag, 3))
        aus.append(e)
    return aus


def zusammenfassen(abschnitte, vorn_m=None):
    """Je Klasse vorn|tief (vorn = Tiefe <= halbes Tiefenfenster hinter der vordersten Kante: naeher ist sie von der Vorderkante nicht zu trennen):
    Anzahl, gemessen, Abweichungen, Median/Max |Versatz|, Median Tiefe/Quer (nur Abschnitte mit Urteil passt/abweichung)."""
    vm = 0.5 * FENSTER_TIEFE_M if vorn_m is None else vorn_m; out = {}
    for e in abschnitte:
        kl = "vorn" if e["tiefe_m"] <= vm else "tief"; e["klasse"] = kl
        o = out.setdefault(kl, dict(abschnitte=0, gemessen=0, abweichung=0, betraege=[], dt=[], dq=[]))
        o["abschnitte"] += 1
        if e["urteil"] in ("passt", "abweichung"):
            o["gemessen"] += 1; o["betraege"].append(e["betrag_m"]); o["dq"].append(e["versatz_quer_m"])
            if e.get("tiefe_bestimmt"): o["dt"].append(e["versatz_tiefe_m"])
        if e["urteil"] == "abweichung": o["abweichung"] += 1
    for o in out.values():
        bt, dt, dq = o.pop("betraege"), o.pop("dt"), o.pop("dq")
        o["median_m"] = round(float(np.median(bt)), 3) if bt else None; o["max_m"] = round(float(max(bt)), 3) if bt else None
        o["median_tiefe_m"] = round(float(np.median(dt)), 3) if dt else None; o["median_quer_m"] = round(float(np.median(dq)), 3) if dq else None
    return out


# ------------------------------------------------------------------------------------------------ Kameras
def nahkameras(objp, kasten, normale, aufl_max_m=None, n_max=12, namen=None, vorrat=None):
    """EINE Fotowahl (fotowahl.fotowahl) auf eine Flaechenzone vor dem Kasten; nur SfM-Klasse 'gut'. -> (kams {name: Kam}, bild_laden, wahl-dict).
    vorrat = (kams, bild_laden, maske_laden) aus EINEM fotowahl.kameras_kdateien(objp) des Aufrufers (16.12.2026 LAUFZEIT P-O: je Fleck neu gelesen = 2,3 s
    K-Dateien + Glob und Masken-Cache verloren; gleiche Dateien, gleiche Kameras). Ohne vorrat: wie bisher je Aufruf neu."""
    import fotowahl as FW, rueckprojektion as RP, vordach_profil as VP
    if vorrat is None: kams, bl, ml = FW.kameras_kdateien(objp, namen)
    else:
        kams, bl, ml = vorrat
        if namen is not None: kams = {n: k for n, k in kams.items() if n in namen}
    gut = {n: k for n, k in kams.items() if k.guete == "gut"}
    lo, hi = np.asarray(kasten[0::2], float), np.asarray(kasten[1::2], float); N = _norm(normale)
    ez = np.array([0.0, 0.0, 1.0]); eu = _norm(np.cross(ez, N)); M = 0.5 * (lo + hi)
    E = np.array([[x, y, z] for x in kasten[0:2] for y in kasten[2:4] for z in kasten[4:6]]) - M
    O = M + float((E @ N).max()) * N; u0, u1, z0, z1 = float((E @ eu).min()), float((E @ eu).max()), float(E[:, 2].min()), float(E[:, 2].max())
    # Je Kachel eine Fotowahl (Nahfotos zeigen oft nur einen Teil des Kastens und fielen an 'sicht' der ganzen Zone heraus - Lauf 1 Sued-Torbogen:
    # gewaehlt nur Fotos aus 13-56 m), Vereinigung in Rangfolge; je_foto/ausgeschlossen aus der ganzen Zone + Kacheln.
    gew, je, aus, kon = [], {}, {}, None
    du, dz = (u1 - u0) / KACHELN, (z1 - z0) / KACHELN
    for i in range(KACHELN):
        for j in range(KACHELN):
            zk = FW.zone_achsen(O, eu, ez, N, u0 + i * du, u0 + (i + 1) * du, z0 + j * dz, z0 + (j + 1) * dz)
            w = FW.fotowahl(gut, zk, bl, ml, n_max=n_max, aufl_max_m=aufl_max_m, standort_min_m=VP.STANDORT_MIN_M, richtungen_min=RP.MIN_RICHTUNGEN)
            kon = w["konstanten"]
            for r, n in enumerate(w["gewaehlt"]):
                if n not in gew: gew.append(n)
                je.setdefault(n, dict(w["je_foto"][n], kacheln=[]))["kacheln"].append(f"{i}{j}")
            for n, g in w["ausgeschlossen"].items(): aus.setdefault(n, g)
    gew.sort(key=lambda n: (je[n]["m_je_px"], n))
    for n in gew: aus.pop(n, None)
    return {n: gut[n] for n in gew}, bl, dict(gewaehlt=gew, je_foto=je, ausgeschlossen=aus, konstanten=kon, vorrat=len(kams), klasse_gut=len(gut))


# ------------------------------------------------------------------------------------------------ Bild
def bild_ueberlagerung(pfad, gray, k, pr, abschnitte, kasten_px_rand=60):
    """Ausschnitt (volle Aufloesung) mit Modellkanten ROT und der triangulierten Fotokante GRUEN (Proben um den Abschnittsversatz verschoben)."""
    import cv2
    x, y, z = k.proj(pr["P"]); ok = z > 0.3
    if not ok.any(): return False
    im = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR); H, W = gray.shape
    x0, x1 = int(max(0, x[ok].min() - kasten_px_rand)), int(min(W, x[ok].max() + kasten_px_rand)); y0, y1 = int(max(0, y[ok].min() - kasten_px_rand)), int(min(H, y[ok].max() + kasten_px_rand))
    if x1 - x0 < 16 or y1 - y0 < 16: return False
    vers = {e["abschnitt"]: e for e in abschnitte}
    for i in np.nonzero(ok)[0]:
        cv2.circle(im, (int(x[i]), int(y[i])), 1, (0, 0, 255), -1)
        e = vers.get(int(pr["abschnitt"][i]))
        if e and e.get("urteil") in ("passt", "abweichung"):
            da = e["versatz_tiefe_m"] if e.get("tiefe_bestimmt") else 0.0
            Q = pr["P"][i] + da * pr["gt"][i] + e["versatz_quer_m"] * pr["gq"][i]; qx, qy, qz = k.proj(Q[None])
            if qz[0] > 0.3: cv2.circle(im, (int(qx[0]), int(qy[0])), 1, (0, 255, 0), -1)
    cr = im[y0:y1, x0:x1]; s = min(1.0, 1400.0 / max(cr.shape[:2]))
    if s < 1: cr = cv2.resize(cr, (int(cr.shape[1] * s), int(cr.shape[0] * s)), interpolation=cv2.INTER_AREA)
    return bool(cv2.imwrite(pfad, cr, [cv2.IMWRITE_JPEG_QUALITY, 85]))


# ------------------------------------------------------------------------------------------------ Hauptlauf
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("objekt"); ap.add_argument("--stl", action="append", required=True, help="NAME=PFAD (mehrfach = gepaart)")
    ap.add_argument("--kasten", type=float, nargs=6, required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--normale", type=float, nargs=3); ap.add_argument("--aufl_max_m", type=float); ap.add_argument("--n_max", type=int, default=12)
    ap.add_argument("--fenster_tiefe", type=float, default=FENSTER_TIEFE_M); ap.add_argument("--fenster_quer", type=float, default=FENSTER_QUER_M)
    ap.add_argument("--kameras", help="Kommaliste: nur diese Fotos in die Fotowahl")
    ap.add_argument("--bilder", type=int, default=4, help="Ueberlagerungsbilder je STL (beste Kameras)")
    ap.add_argument("--bild_kameras", help="Kommaliste: Ueberlagerungsbilder genau fuer diese Fotos (gleiche fuer alle STL, gepaarter Bildvergleich)")
    ap.add_argument("--rauschen", help="Rauschband-Datei (Standard tools/tiefenprobe_rauschen.json); fehlt sie, gilt nur das Druckmass")
    ap.add_argument("--ohne_rauschband", action="store_true", help="altes Urteil je Abschnitt (nur Druckmass), z. B. fuer Gegenproben")
    a = ap.parse_args(argv); t0 = time.time()
    band = None if a.ohne_rauschband else rauschband_laden(a.rauschen)
    schwelle = band["band"]["abschnitt_m"] if band else None
    if band is None: print("TIEFENPROBE Rauschband: aus (nur Druckmass je Abschnitt)", flush=True)
    else: print(f"TIEFENPROBE Rauschband: Abschnitt {schwelle} m, Kasten-Versatz (systematisch) {band['band']['kasten_versatz_m']} m ({band.get('datum')})", flush=True)
    import fotokanten_tor as FK, rueckprojektion as RP
    obj = json.load(open(a.objekt)); os.makedirs(a.aus, exist_ok=True)
    stls = [s.split("=", 1) if "=" in s else (os.path.splitext(os.path.basename(s))[0], s) for s in a.stl]
    meshes = {n: FK.stl_laden(p, obj.get("stl_massstab", 87) / 1000.0) for n, p in stls}
    m0 = meshes[stls[0][0]]
    N = _norm(a.normale) if a.normale else None
    if N is None:
        # Kamerafreie Erstschaetzung: groesste Flaechenklasse im Kasten; danach mit dem Mittel der gewaehlten Kameras bestaetigt
        N = hauptnormale(m0, a.kasten)
        if N is None: print("TIEFENPROBE keine Flaeche im Kasten - Abbruch", flush=True); return 2
    kams, bl, wahl = nahkameras(a.objekt, a.kasten, N, a.aufl_max_m, a.n_max, a.kameras.split(",") if a.kameras else None)
    print(f"TIEFENPROBE Kameras: {len(kams)} gewaehlt von {wahl['klasse_gut']} (SfM gut) / {wahl['vorrat']} K-Dateien; normale {np.round(N, 3).tolist()}", flush=True)
    for n in wahl["gewaehlt"]:
        g = wahl["je_foto"][n]; print(f"  KAMERA {n}: {100 * g['m_je_px']:.2f} cm/px, Abstand {g['abstand_m']} m, Blick cos {g['blick_cos']}, Lage {g.get('kamera_m')}, Kacheln {','.join(g.get('kacheln', []))}", flush=True)
    if len(kams) < RP.MIN_FOTOS:
        print(f"TIEFENPROBE zu wenig Nahkameras ({len(kams)} < {RP.MIN_FOTOS}) - kein Urteil", flush=True)
        json.dump(dict(urteil="zu wenig Nahkameras", wahl={k: v for k, v in wahl.items() if k != "je_foto"}), open(os.path.join(a.aus, "tiefenprobe.json"), "w"), indent=1)
        return 2
    bilder = {n: bl(n) for n in kams}
    dev = _geraet(); print(f"TIEFENPROBE Geraet {dev}", flush=True)
    erg = dict(objekt=a.objekt, kasten=a.kasten, normale=[round(float(x), 4) for x in N], kameras=list(kams), geraet=str(dev),
               konstanten=dict(PROBE_M=PROBE_M, ABSCHNITT_M=ABSCHNITT_M, SICHT_TOL_M=SICHT_TOL_M, SPITZE_MIN=SPITZE_MIN, PARALLAXE_MIN_GRAD=PARALLAXE_MIN_GRAD,
                               FENSTER_TIEFE_M=a.fenster_tiefe, FENSTER_QUER_M=a.fenster_quer, DRUCK_MIN_M=RP.DRUCK_MIN_M, RAUSCH_ABSCHNITT_M=schwelle, AUFL_MAX_M=wahl["konstanten"]["AUFLOESUNG_MAX_M"]),
               wahl_ausgeschlossen={k: v for k, v in wahl["ausgeschlossen"].items() if not v.startswith("Zone nicht im Bild")},
               je_foto={n: wahl["je_foto"][n] for n in kams}, staende={})
    rc = 0
    for name, pfad in stls:
        mesh = meshes[name]; pr = kanten_proben(mesh, a.kasten, N)
        if pr is None: print(f"TIEFENPROBE {name}: keine Modellkante im Kasten", flush=True); rc = 2; continue
        mess = proben_messen(pr, kams, bilder, mesh, a.fenster_tiefe, a.fenster_quer, dev=dev)
        ab = auswerten(pr, mess, schwelle_m=schwelle); zs = zusammenfassen(ab, 0.5 * a.fenster_tiefe)
        for kl, o in sorted(zs.items()):
            print(f"TIEFENPROBE {name} {kl}: Abschnitte {o['abschnitte']}, gemessen {o['gemessen']}, abweichung {o['abweichung']}, |Versatz| Median {o['median_m']} max {o['max_m']} m, Median tiefe {o['median_tiefe_m']} quer {o['median_quer_m']} m", flush=True)
        for e in sorted(ab, key=lambda e: -e.get("betrag_m", 0)):
            if e["urteil"] == "abweichung":
                print(f"  ABSCHNITT {name} {e['klasse']} mitte {e['mitte']} tiefe {e['tiefe_m']}: Versatz tiefe {e['versatz_tiefe_m']:+.2f} (LOO {e['loo_tiefe_m']}, "
                      f"{'bestimmt' if e['tiefe_bestimmt'] else 'UNBESTIMMT'} Parallaxe {e['parallaxe_grad']} Grad) quer {e['versatz_quer_m']:+.2f} (LOO {e['loo_quer_m']}), "
                      f"{e['n_kameras']} Kameras, Spitze/Median {e['spitze_median']}", flush=True)
        bilder_aus = []
        def im_bild(n):   # Bilder fuer die Fotos, die die meisten Proben im Bild UND sichtbar haben (nicht die ersten der Liste)
            k = kams[n]; x, y, z = k.proj(pr["P"]); return float(((z > 0.3) & (x >= 0) & (x < k.W) & (y >= 0) & (y < k.H)).mean()) * mess["sicht"].get(n, 0.0)
        bk = [n for n in a.bild_kameras.split(",") if n in kams] if a.bild_kameras else sorted(kams, key=lambda n: (-im_bild(n), n))[:a.bilder]
        for n in bk:
            p = os.path.join(a.aus, f"{name}_{n}.jpg")
            if bild_ueberlagerung(p, bilder[n], kams[n], pr, ab): bilder_aus.append(p)
        erg["staende"][name] = dict(stl=os.path.abspath(pfad), proben=pr["n"], sicht=mess["sicht"], zusammenfassung=zs, abschnitte=ab, bilder=bilder_aus)
    erg["laufzeit_s"] = round(time.time() - t0, 1)
    json.dump(erg, open(os.path.join(a.aus, "tiefenprobe.json"), "w"), indent=1)
    print(f"TIEFENPROBE fertig {erg['laufzeit_s']} s -> {os.path.join(a.aus, 'tiefenprobe.json')}", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
