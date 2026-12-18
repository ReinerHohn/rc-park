#!/usr/bin/env python3
"""vorkoerper_finden.py - FOTO ZEIGT KOERPER VOR DER MODELLFLAECHE: allgemeiner Detektor + Vermessung (18.12.2026, P0-C Folgeauftrag, Finder-Luecke M1).

Frage: wo steht in den Fotos etwas VOR einer Modellflaeche, das das Modell nicht hat (an jeder Stelle des Baus, ohne Bauteilnamen)?
Prinzip (Mehrbild-Konsistenz auf der Modellflaeche, kein Kantenabgleich - der saettigt auf Bossenquadern, S04b/S04c):
  1. Je Foto i wird das Modell gerendert (Tiefe je Pixel). Jeder Pixel p zeigt laut Modell den Flaechenpunkt X(p).
  2. X wird in Partnerfotos j projiziert (nur wo j den Punkt laut Modell frei sieht). Das Foto-Fenster um p wird mit dem ueber die Modellgeometrie
     verzerrten Fenster aus j verglichen (NCC). Stimmt das Modell, zeigen alle Fotos dort dieselbe Steinoberflaeche -> konsistent.
     Steht ein Koerper vor der Flaeche, zeigt Foto i an p den Koerper, die Partner zeigen an X etwas anderes (Wand oder eine andere Koerperstelle) -> inkonsistent.
  3. Maske je Foto: inkonsistent = Mehrheit der sehenden Partner widerspricht (>= MIN_PARTNER); texturarm (Putz, Himmel) und Stoerer = unbekannt.
  4. Raumschnitzen (Sichthuelle): Voxel vor der Modellflaeche ist Koerper, wenn er in der Mehrheit der Fotos, die ihn sehen, auf deren inkonsistenter
     Maske liegt (und in >= MIN_FOTOS Fotos). Zusammenhaengende Voxel = Fleck 'fehlt_koerper' mit Lage, Fussabdruck, Hoehe.
Gestalt: Die Huelle ist der Schnitt der Foto-Umrisse (Silhouette des Koerpers gegen die Modellflaeche je Foto) = Fotokanten-Triangulation per Sichthuelle;
die Wolke wird nicht benutzt. Formklasse und Masse: siehe formklasse() - wenige generische Klassen (prisma_an_flaeche, anlauf_an_flaeche, nicht_bestimmt).

Aufruf: tools/py tools/vorkoerper_finden.py --stl STL --kdir messprotokoll --fotos DIR --kasten x0,y0,z0,x1,y1,z1 [--kameras a,b,..] --aus x.json
Exit 0 = gelaufen (auch ohne Fund), 2 = Eingabefehler.
"""
import sys, os, json, math, argparse
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__))
LANG_PX = 800           # Arbeitsaufloesung (lange Bildseite) - Fenster 7 px ~ 5-15 cm bei 5-20 m
FENSTER = 7             # NCC-Fenster (px)
NCC_GUT = 0.5           # Partner stimmt zu (Flaechenabgleich V3a, S04c: einziger Abgleich mit Trennschaerfe am Bossenquader)
STD_MIN = 4.0           # Grauwert-Streuung im Fenster: darunter texturarm -> unbekannt
MIN_PARTNER = 3         # sehende Partner je Pixel, sonst unbekannt
ANTEIL_WIDER = 0.67     # Pixel inkonsistent, wenn hoechstens 1/3 der sehenden Partner zustimmt
SICHT_TOL = 0.05        # Sichtpruefung Tiefe (m) + 2 % der Entfernung
VOXEL = 0.10            # Raumschnitzen (m)
VOR_MIN, VOR_MAX = 0.05, 2.5   # Voxel liegt so weit vor der Modellflaeche (m)
VOX_ANTEIL = 0.8        # Voxel = Koerper, wenn hoechstens 20 % der sehenden Fotos dort frei auf die Modellflaeche blicken (Raumschnitzen)
MIN_FOTOS = 3
FREI_MAX = 1             # Raumschnitzen: hoechstens so viele Fotos duerfen durch den Voxel frei auf die Modellflaeche (im Konsens) blicken


def kamera(kdir, nr):
    return json.load(open(os.path.join(kdir, "K-%s.json" % nr)))["kamera"]


def strahlen(K, uv):
    x = (uv[:, 0] - K["cx"]) / K["f_px"]; y = (uv[:, 1] - K["cy"]) / K["f_px"]; k1 = float(K.get("k1") or 0); xu, yu = x.copy(), y.copy()
    for _ in range(10): r2 = xu * xu + yu * yu; xu, yu = x / (1 + k1 * r2), y / (1 + k1 * r2)
    R, _ = cv2.Rodrigues(np.array(K["rvec"], float)); c = -R.T @ np.array(K["t"], float)
    d = np.c_[xu, yu, np.ones_like(xu)] @ R; d /= np.linalg.norm(d, axis=1, keepdims=True); return c, d


def projizieren(K, X):
    R, _ = cv2.Rodrigues(np.array(K["rvec"], float)); pc = X @ R.T + np.array(K["t"], float); z = pc[:, 2]
    x = pc[:, 0] / np.where(z > 1e-6, z, np.nan); y = pc[:, 1] / np.where(z > 1e-6, z, np.nan); k1 = float(K.get("k1") or 0); r2 = x * x + y * y
    return np.c_[K["f_px"] * x * (1 + k1 * r2) + K["cx"], K["f_px"] * y * (1 + k1 * r2) + K["cy"]], z


class Ansicht:
    """Foto in Arbeitsaufloesung + gerenderte Modelltiefe je Pixel."""
    def __init__(self, nr, K, foto, mesh, stoer=None):
        im = cv2.imread(foto, cv2.IMREAD_GRAYSCALE)
        if im is None: raise FileNotFoundError(foto)
        H0, W0 = im.shape; self.s0 = W0 / (2.0 * K["cx"])               # Foto-Pixel je K-Pixel
        f = LANG_PX / max(H0, W0); self.f = f; self.g = cv2.resize(im, (int(W0 * f), int(H0 * f)), interpolation=cv2.INTER_AREA).astype(np.float32)
        self.H, self.W = self.g.shape; self.nr, self.K = nr, K
        u, v = np.meshgrid(np.arange(self.W) + 0.5, np.arange(self.H) + 0.5); uv = np.c_[u.ravel(), v.ravel()] / (f * self.s0)
        c, d = strahlen(K, uv); self.c = c
        z = np.full(len(d), np.nan, np.float32); X = np.full((len(d), 3), np.nan, np.float32); CH = 100000      # in Paketen (Speicher)
        for k in range(0, len(d), CH):
            dd = d[k:k + CH]; loc, ri, fi = mesh.ray.intersects_location(np.tile(c, (len(dd), 1)), dd, multiple_hits=False)
            z[k + ri] = np.linalg.norm(loc - c, axis=1); X[k + ri] = loc
        self.tiefe = z.reshape(self.H, self.W); self.X = X.reshape(self.H, self.W, 3)
        self.stoer = None if stoer is None else cv2.resize(stoer.astype(np.uint8), (self.W, self.H), interpolation=cv2.INTER_NEAREST) > 0

    def pix(self, X):
        uv, z = projizieren(self.K, X.reshape(-1, 3)); return uv * (self.f * self.s0) - 0.5, z


def _lokal(a, w): return cv2.boxFilter(a, cv2.CV_32F, (w, w), normalize=True, borderType=cv2.BORDER_REFLECT)


def konsistenz(A, partner):
    """Je Pixel von A: Zahl sehender Partner, Zahl zustimmender (NCC >= NCC_GUT). Unbekannt: texturarm oder ohne Modell."""
    g = A.g; mu = _lokal(g, FENSTER); sd = np.sqrt(np.maximum(_lokal(g * g, FENSTER) - mu * mu, 0))
    ok = np.isfinite(A.tiefe) & (sd >= STD_MIN)
    if A.stoer is not None: ok &= ~A.stoer
    nsicht = np.zeros(g.shape, np.int16); nja = np.zeros(g.shape, np.int16)
    Xf = np.nan_to_num(A.X.reshape(-1, 3))
    for B in partner:
        uv, z = B.pix(Xf); mx = uv[:, 0].reshape(g.shape).astype(np.float32); my = uv[:, 1].reshape(g.shape).astype(np.float32)
        gb = cv2.remap(B.g, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)
        iu = np.clip(np.round(mx).astype(int), 0, B.W - 1); iv = np.clip(np.round(my).astype(int), 0, B.H - 1)
        tb = B.tiefe[iv, iu]; dist = np.linalg.norm(Xf - B.c, axis=1).reshape(g.shape)
        sicht = ok & np.isfinite(gb) & (mx >= 0) & (my >= 0) & (mx < B.W - 1) & (my < B.H - 1) & np.isfinite(tb) & (np.abs(tb - dist) < SICHT_TOL + 0.02 * dist)
        if B.stoer is not None: sicht &= ~B.stoer[iv, iu]
        gb = np.where(np.isfinite(gb), gb, 0).astype(np.float32)
        mb = _lokal(gb, FENSTER); sb = np.sqrt(np.maximum(_lokal(gb * gb, FENSTER) - mb * mb, 0)); cov = _lokal(g * gb, FENSTER) - mu * mb
        ncc = cov / np.maximum(sd * sb, 1e-3)
        # Fensterrand: sicht muss im ganzen Fenster gelten (Erosion)
        sicht = cv2.erode(sicht.astype(np.uint8), np.ones((FENSTER, FENSTER), np.uint8)) > 0
        nsicht += sicht; nja += sicht & (ncc >= NCC_GUT)
    return nsicht, nja


def _ncc(a, b, ma, sa, w=FENSTER):
    mb = _lokal(b, w); sb = np.sqrt(np.maximum(_lokal(b * b, w) - mb * mb, 0))
    return (_lokal(a * b, w) - ma * mb) / np.maximum(sa * sb, 1e-3), sb


def maske(A, partner):
    """KONSENS statt Mehrheit gegen A (Grund: ein Stoerer in EINEM Partner machte A faelschlich inkonsistent, Lauf sw1 18.12.):
    je Pixel von A die Fenster aller sehenden Fotos (A + Partner, ueber die Modellflaeche in A verzerrt) paarweise per NCC vergleichen.
    Konsens = Fotos, die mit mindestens der Haelfte der anderen sehenden uebereinstimmen; braucht >= MIN_PARTNER Mitglieder.
    frei  = A gehoert zum Konsens (A sieht dort die Modellflaeche)  -> Voxel vor dieser Flaeche sind in A leer
    fremd = Konsens besteht, A gehoert nicht dazu (A sieht dort etwas VOR der Flaeche oder die Flaeche liegt woanders)
    Rueckgabe (fremd, bekannt=frei|fremd, n_sicht, n_konsens)."""
    g = A.g; mu = _lokal(g, FENSTER); sd = np.sqrt(np.maximum(_lokal(g * g, FENSTER) - mu * mu, 0))
    ok = np.isfinite(A.tiefe) & (sd >= STD_MIN)
    if A.stoer is not None: ok &= ~A.stoer
    Xf = np.nan_to_num(A.X.reshape(-1, 3)); bilder, sicht_l = [g], [ok]
    for B in partner:
        uv, z = B.pix(Xf); mx = uv[:, 0].reshape(g.shape).astype(np.float32); my = uv[:, 1].reshape(g.shape).astype(np.float32)
        gb = cv2.remap(B.g, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)
        iu = np.clip(np.round(mx).astype(int), 0, B.W - 1); iv = np.clip(np.round(my).astype(int), 0, B.H - 1)
        tb = B.tiefe[iv, iu]; dist = np.linalg.norm(Xf - B.c, axis=1).reshape(g.shape)
        s = ok & np.isfinite(gb) & (mx >= 0) & (my >= 0) & (mx < B.W - 1) & (my < B.H - 1) & np.isfinite(tb) & (np.abs(tb - dist) < SICHT_TOL + 0.02 * dist)
        if B.stoer is not None: s &= ~B.stoer[iv, iu]
        s = cv2.erode(s.astype(np.uint8), np.ones((FENSTER, FENSTER), np.uint8)) > 0
        bilder.append(np.where(np.isfinite(gb), gb, 0).astype(np.float32)); sicht_l.append(s)
    n = len(bilder); stat = [(_lokal(b, FENSTER), None) for b in bilder]
    sds = []
    for b, (m_, _) in zip(bilder, stat): sds.append(np.sqrt(np.maximum(_lokal(b * b, FENSTER) - m_ * m_, 0)))
    zust = [np.zeros(g.shape, np.int16) for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            both = sicht_l[i] & sicht_l[j] & (sds[j] >= STD_MIN) & (sds[i] >= STD_MIN)
            if not both.any(): continue
            c = (_lokal(bilder[i] * bilder[j], FENSTER) - stat[i][0] * stat[j][0]) / np.maximum(sds[i] * sds[j], 1e-3)
            ja = both & (c >= NCC_GUT); zust[i] += ja; zust[j] += ja
    nsicht = np.sum([s.astype(np.int16) for s in sicht_l], axis=0)          # sehende inkl. A
    andere = np.maximum(nsicht - 1, 1)
    im_konsens = [s & (z * 2 >= andere) & (z >= 1) for s, z in zip(sicht_l, zust)]
    nk = np.sum([k.astype(np.int16) for k in im_konsens], axis=0)
    hat_konsens = nk >= MIN_PARTNER
    viele = nsicht >= MIN_PARTNER + 1
    frei = ok & im_konsens[0]
    fremd = ok & viele & ~im_konsens[0]          # Konsens ohne A ODER gar kein Konsens trotz Textur und >= 4 sehenden Fotos (Flaeche dahinter
                                                 # ist in fast allen Fotos verdeckt - Lauf sw3: Stock frontal sonst 'unbekannt')
    return fremd, frei | fremd, nsicht, nk


def partner_waehlen(A, alle, k=8, wmin=4.0, wmax=45.0):
    """Partner: sehen denselben Ort (Mittelpunkt der Modellpixel von A) unter 4-45 Grad Basiswinkel, nach Winkel sortiert gestreut."""
    X = A.X[np.isfinite(A.tiefe)]
    if len(X) == 0: return []
    P = np.median(X, axis=0); da = A.c - P; da /= np.linalg.norm(da); kand = []
    for B in alle:
        if B is A: continue
        db = B.c - P; db /= np.linalg.norm(db); w = math.degrees(math.acos(np.clip(da @ db, -1, 1)))
        uv, z = B.pix(P[None])
        if wmin <= w <= wmax and z[0] > 0 and 0 <= uv[0, 0] < B.W and 0 <= uv[0, 1] < B.H: kand.append((w, B))
    kand.sort(key=lambda t: t[0])
    if len(kand) <= k: return [b for _, b in kand]
    idx = np.linspace(0, len(kand) - 1, k).round().astype(int); return [kand[i][1] for i in idx]


def schnitzen(ansichten, masken, mesh, kasten, voxel=None):
    """Voxel im Kasten, ausserhalb des Modells, VOR_MIN..VOR_MAX vor der Modellflaeche: Anteil der sehenden Fotos mit inkonsistenter Maske."""
    voxel = voxel or VOXEL; a, b = np.array(kasten[:3], float), np.array(kasten[3:], float)
    g = np.stack(np.meshgrid(*[np.arange(a[i] + voxel / 2, b[i], voxel) for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
    # Kein Abstandsfeld zum ganzen Modell (Speicher: 16 GB am Turm): 'vor der Flaeche' wird je Foto ueber dessen Modelltiefe geprueft;
    # Voxel im Modell liegen in jedem Foto hinter der Flaeche und werden nie gezaehlt.
    n_sieht = np.zeros(len(g), np.int16); n_wider = np.zeros(len(g), np.int16)
    for A, (wider, bekannt) in zip(ansichten, masken):
        uv, z = A.pix(g); iu = np.round(uv[:, 0]).astype(int); iv = np.round(uv[:, 1]).astype(int)
        im = (z > 0) & (iu >= 0) & (iv >= 0) & (iu < A.W) & (iv < A.H); iu, iv = np.clip(iu, 0, A.W - 1), np.clip(iv, 0, A.H - 1)
        dist = np.linalg.norm(g - A.c, axis=1); tb = A.tiefe[iv, iu]
        vor = im & np.isfinite(tb) & (tb - dist >= VOR_MIN) & (tb - dist <= VOR_MAX)                          # Voxel vor der Modellflaeche, die das Foto dort zeigt
        b_ = vor & bekannt[iv, iu]; n_sieht += b_; n_wider += b_ & wider[iv, iu]
    anteil = np.where(n_sieht > 0, n_wider / np.maximum(n_sieht, 1), 0.0)
    return g, n_sieht, n_wider, anteil


def flecken(g, n_sieht, anteil, voxel=None):
    """Zusammenhaengende Koerper-Voxel (26er Nachbarschaft) -> Flecken."""
    voxel = voxel or VOXEL
    k = (n_sieht - np.round(anteil * n_sieht) <= FREI_MAX) & (np.round(anteil * n_sieht) >= MIN_FOTOS + 1)
    if not k.any(): return []
    P = g[k]; idx = np.round(P / voxel).astype(int); key = {tuple(v): i for i, v in enumerate(idx)}; lab = -np.ones(len(P), int); n = 0
    for i in range(len(P)):
        if lab[i] >= 0: continue
        st = [i]; lab[i] = n
        while st:
            j = st.pop()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        q = key.get((idx[j][0] + dx, idx[j][1] + dy, idx[j][2] + dz))
                        if q is not None and lab[q] < 0: lab[q] = n; st.append(q)
        n += 1
    out = []
    for l in range(n):
        Q = P[lab == l]
        if len(Q) < 3: continue
        out.append(dict(voxel=int(len(Q)), volumen_m3=round(len(Q) * voxel ** 3, 4), mitte=Q.mean(0).round(3).tolist(), min=Q.min(0).round(3).tolist(),
                        max=Q.max(0).round(3).tolist(), punkte=Q.round(3).tolist()))
    out.sort(key=lambda f: -f["voxel"]); return out


PROFIL_VOXEL = 0.03     # Gestaltstufe: Voxel 3 cm (Auftrag 2-3 cm)
PROFIL_DZ = 0.03        # Hoehenschicht
PROFIL_STUFE_M = 0.07   # neue Profilstufe, wenn der Umriss um mehr als das abweicht (= Druck-Mindestmass 0,8 mm bei 1:87)
PROFIL_MIN_M3 = 0.05    # kleinere Flecken bekommen keine Gestalt (Rauschen)
EINBINDE_M = 0.10       # Koerper greift so tief in die Modellflaeche (Verbindung, kein Gestaltmass)


def _huelle(P2):
    if len(P2) < 3: return None
    h = cv2.convexHull(P2.astype(np.float32)).reshape(-1, 2).astype(float)
    return h if len(h) >= 3 and cv2.contourArea(h.astype(np.float32)) > 1e-4 else None


def _hd(A, B):
    from scipy.spatial import cKDTree
    return float(max(cKDTree(B).query(A)[0].max(), cKDTree(A).query(B)[0].max()))


def wand_anschluss(mesh, h, z):
    """Umriss h (Hoehe z) bis in die Modellflaeche verlaengern: Randpunkte, die naeher als 0,3 m an der Flaeche liegen, bekommen ihren
    naechsten Flaechenpunkt + EINBINDE_M dazu (Lage aus dem Modell, keine Gestalt)."""
    s = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: return h
    seg = np.vstack([np.c_[e[:-1, :2], e[1:, :2]] for e in s.discrete])
    a, b = seg[:, :2], seg[:, 2:]; extra = []
    for p in h:
        ab = b - a; t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1); q = a + t[:, None] * ab; d = np.linalg.norm(q - p, axis=1); i = int(np.argmin(d))
        if d[i] < 0.3: extra.append(q[i] + (q[i] - p) / max(d[i], 1e-6) * EINBINDE_M)
    return _huelle(np.vstack([h] + ([np.array(extra)] if extra else []))) if extra else h


def profil(Q, mesh):
    """Voxel eines Koerpers (fein) -> Profilkoerper: je Hoehenschicht konvexer Umriss, Schichten mit gleichem Umriss (Abweichung <= PROFIL_STUFE_M)
    zusammengefasst; je Gruppe Umriss unten/oben (Schraege = Huelle zwischen beiden). Formklasse generisch."""
    zs = np.round(Q[:, 2] / PROFIL_DZ).astype(int); schichten = []
    for k in range(zs.min(), zs.max() + 1):
        h = _huelle(Q[zs == k, :2])
        if h is not None: schichten.append((k * PROFIL_DZ, h))
    if not schichten: return None
    gruppen = [[schichten[0]]]
    for z, h in schichten[1:]:
        g0 = gruppen[-1]
        if abs(z - g0[-1][0]) > 1.5 * PROFIL_DZ or _hd(h, g0[0][1]) > PROFIL_STUFE_M and _hd(h, g0[-1][1]) > 0.5 * PROFIL_STUFE_M: gruppen.append([(z, h)])
        else: g0.append((z, h))
    out = []
    for g in gruppen:
        if len(g) < 2: continue
        z0, z1 = g[0][0] - PROFIL_DZ / 2, g[-1][0] + PROFIL_DZ / 2
        u = _huelle(np.vstack([h for _, h in g[:max(1, len(g) // 3)]])); o = _huelle(np.vstack([h for _, h in g[-max(1, len(g) // 3):]]))
        u, o = wand_anschluss(mesh, u, z0 + 0.01), wand_anschluss(mesh, o, z1 - 0.01)
        out.append(dict(z=[round(z0, 3), round(z1, 3)], unten=np.round(u, 4).tolist(), oben=np.round(o, 4).tolist()))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--stl", required=True); ap.add_argument("--kdir", required=True); ap.add_argument("--fotos", required=True)
    ap.add_argument("--kasten", required=True); ap.add_argument("--kameras", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--massstab", type=float, default=87.0); ap.add_argument("--bilder"); ap.add_argument("--profil", help="Gestaltstufe: Profilkoerper je Fleck -> JSON fuer bauteile.vorkoerper_aus_json")
    a = ap.parse_args(argv)
    import trimesh
    mesh = trimesh.load(a.stl, force="mesh"); mesh.apply_scale(a.massstab / 1000.0)
    kasten = [float(v) for v in a.kasten.split(",")]
    namen = [n for n in a.kameras.split(",") if n]
    ans = []
    for nr in namen:
        try: ans.append(Ansicht(nr, kamera(a.kdir, nr), os.path.join(a.fotos, nr + ".jpg"), mesh))
        except (FileNotFoundError, KeyError, OSError) as e: print("WARNUNG Kamera %s: %s" % (nr, e))
    masken = []; cache = a.aus[:-5] + "_masken.npz"; C = dict(np.load(cache)) if os.path.exists(cache) else {}
    for A in ans:
        if "w_" + A.nr in C and C["w_" + A.nr].shape == A.tiefe.shape:
            masken.append((C["w_" + A.nr], C["b_" + A.nr])); continue
        P = partner_waehlen(A, ans); w, b, ns, nj = maske(A, P); masken.append((w, b)); C["w_" + A.nr] = w; C["b_" + A.nr] = b; np.savez_compressed(cache, **C)
        print("MASKE %-45s partner %d bekannt %6d inkonsistent %6d" % (A.nr[-45:], len(P), int(b.sum()), int(w.sum())))
        if a.bilder:
            os.makedirs(a.bilder, exist_ok=True); bild = cv2.cvtColor(A.g.astype(np.uint8), cv2.COLOR_GRAY2BGR)
            bild[b & ~w] = (0.5 * bild[b & ~w] + [0, 110, 0]).astype(np.uint8); bild[w] = (0.4 * bild[w] + [0, 0, 160]).astype(np.uint8)
            cv2.imwrite(os.path.join(a.bilder, "maske_%s.jpg" % A.nr), bild)
    g, ns, nw, an = schnitzen(ans, masken, mesh, kasten); F = flecken(g, ns, an)
    np.savez_compressed(a.aus[:-5] + "_voxel.npz", g=g.astype(np.float32), n_sieht=ns, n_wider=nw)
    json.dump(dict(werkzeug="tools/vorkoerper_finden.py", kasten=kasten, kameras=[A.nr for A in ans], flecken=F,
                   schwellen=dict(NCC_GUT=NCC_GUT, ANTEIL_WIDER=ANTEIL_WIDER, VOX_ANTEIL=VOX_ANTEIL, VOXEL=VOXEL)), open(a.aus, "w"))
    for f in F[:10]: print("FLECK voxel %4d  mitte %s  min %s  max %s" % (f["voxel"], f["mitte"], f["min"], f["max"]))
    if a.profil:
        K_ = []
        for i, f in enumerate(F):
            if f["volumen_m3"] < PROFIL_MIN_M3: continue
            kb = [f["min"][0] - 0.15, f["min"][1] - 0.15, max(kasten[2], f["min"][2] - 0.15), f["max"][0] + 0.15, f["max"][1] + 0.15, f["max"][2] + 0.15]
            g2, ns2, nw2, an2 = schnitzen(ans, masken, mesh, kb, PROFIL_VOXEL); F2 = flecken(g2, ns2, an2, PROFIL_VOXEL)
            if not F2: continue
            Q = np.array(F2[0]["punkte"]); sch = profil(Q, mesh)
            if not sch: continue
            fotos = [A.nr for A in ans]
            K_.append(dict(name="vorkoerper_%d" % i, formklasse="profilkoerper_an_flaeche", schichten=sch, z=[sch[0]["z"][0], sch[-1]["z"][1]],
                           grundriss=sch[0]["unten"], masse=dict(volumen_m3=F2[0]["volumen_m3"], stufen=len(sch), ausladung_m=0.0),
                           gestalt_quelle=dict(id="vorkoerper:%d" % i, art="foto", werkzeug="vorkoerper_finden", n_fotos=len(fotos), fotos=fotos[:40],
                                               verfahren="Mehrbild-Konsens auf der Modellflaeche + Raumschnitzen (Sichthuelle) %d cm" % round(PROFIL_VOXEL * 100))))
            print("PROFIL %s: %d Stufen, z %.2f-%.2f, Volumen %.3f m3" % (K_[-1]["name"], len(sch), K_[-1]["z"][0], K_[-1]["z"][1], F2[0]["volumen_m3"]))
        json.dump(dict(werkzeug="tools/vorkoerper_finden.py", koerper=K_, nicht_gebaut=[]), open(a.profil, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
