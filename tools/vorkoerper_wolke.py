#!/usr/bin/env python3
"""vorkoerper_wolke.py - KOERPER VOR EINER MODELLFLAECHE ERKENNEN (Finder-Luecke M1, P0-C 18.12.2026): Wolke = LAGE, Fotos = BELEG.

Frage: wo steht etwas VOR einer Modellflaeche, das das Modell nicht hat - an jeder Stelle des Baus, ohne Bauteilnamen?
Warum nicht vorkoerper_finden (Raumschnitzen gegen die Modellflaeche): nach vorn unterbestimmt (hinter dem Koerper liegt oft kein Modell) -> Klumpen
aus Fahrraedern/Personen (Doku Doku/projekt/kanten-messen/finder_fuss_koerper_1210.md, Abschnitt 18.12.).
Verfahren (OBERSTE REGEL: die Wolke liefert nur die LAGE, nie die Gestalt; ausgegeben wird eine 3D-ZONE als Lagegrenze fuer die Gestaltstufe):
  1. LAGE: Punkte der dichten Wolke, die mehr als das Rauschband (gemessen an der Wolke selbst: P95 |Abstand| auf der Modellflaeche) VOR der
     naechsten Modellflaeche liegen (Vorzeichen = Flaechennormale) und ueber dem Gelaende (Wolkenboden je 0,5-m-Zelle). 0,1-m-Voxel mit >= 3 Punkten,
     zusammenhaengend -> Kandidat. Stufen: Band, 2x Band, 4x Band (tieferer Kern in flacher Zone wird eigener Kandidat).
  2. BELEG je Kandidat aus FOTOS (Bestaendigkeit statt Einzelbild): je Foto i und Wolkenpunkt X wird das Pixelfenster um X auf zwei Hypothesen
     in Partnerfotos j ANDERER Aufnahmeserie (anderer Tag) verzerrt: W = Ebene durch X (Wolkennormale), M = Modellflaeche, die der Strahl i->X trifft.
     NCC(W) gut und klar ueber NCC(M) -> Stimme Koerper; umgekehrt -> Stimme Modell. Stoerer-Pixel (foto_stoermaske, roh) zaehlen nicht.
     Ein Fahrrad/Passant ist nur in seiner Serie da -> gegen andere Tage keine Koerper-Stimme. Baum = Stoerermaske -> grund 'stoerer'.
     Fleck belegt: >= MIN_FOTOS Fotos aus >= 2 Serien stimmen mehrheitlich fuer Koerper UND Anteil an den entschiedenen Fotos >= ANTEIL_BELEG.
Ausgabe: JSON mit Flecken (art fehlt_koerper | grund nicht_belegt/stoerer/zu_wenig_fotos), Zone (Kasten = LAGE-Grenze), Belegfotos, Kennzahlen.
Kontrollen: --ohne x0,y0,z0,x1,y1,z1 entfernt die Modellflaechen VOR der Wand in diesem Kasten (Positivkontrolle: gebauten Koerper herausnehmen).

Aufruf: tools/py tools/vorkoerper_wolke.py --stl STL --wolke NPY --kdir MESSPROTOKOLL --fotos DIR --aus x.json [--kasten ...] [--ohne ...]
Exit 0 = gelaufen (auch ohne Fund), 2 = Eingabefehler.
"""
import sys, os, json, glob, re, argparse
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from vorkoerper_finden import strahlen, projizieren   # gleiche Kameramathematik (k1) wie der Vorgaenger

# --- Schwellen (Herkunft in tools/schwellen_register.json) ---
BAND_QUANTIL = 95       # Rauschband = P95 |Abstand Wolke-Modell| auf der Flaeche (gemessen je Lauf, nicht fest)
VOR_MAX = 4.0           # m vor der Flaeche: weiter weg ist nicht mehr 'an' der Flaeche (Strassenmoebel, Nachbarhaeuser)
GELAENDE_ZELLE, GELAENDE_UEBER, GELAENDE_Q = 0.5, 0.2, 0.10
VOXEL, PKT_JE_VOXEL, MIN_VOXEL = 0.10, 3, 27   # 27 Voxel = 0,3-m-Wuerfel: kleinster Koerper, den ein 9-px-Fenster aus 10-20 m noch belegt
MIN_KANTE_VOX = 3       # Mindesthoehe 3 Voxel (0,3 m), gleiche Herleitung wie MIN_VOXEL
STUFEN = (1, 2, 4)      # Vielfache des Bandes
OFFEN_ANTEIL = 0.9      # Rand des Suchfensters: Punkte ab 90 % von VOR_MAX
OFFEN_RAND = 0.03       # offen, wenn >= 3 % der Fleckpunkte am Rand liegen (gemessen 18.12.: Nachbarhaus Ost 0,068-0,33, Vorbau+Baum 0,004-0,009)
LANG_PX, FENSTER = 800, 9
NCC_GUT, NCC_ABSTAND, STD_MIN = 0.5, 0.15, 4.0
WINKEL_MIN, WINKEL_MAX = 3.0, 50.0
MAX_KAM, MAX_PARTNER, MAX_PUNKTE, KAM_DIST = 30, 6, 150, 45.0
MIN_STIMMEN, FOTO_MEHRHEIT = 10, 0.6
MIN_FOTOS, MIN_SERIEN, ANTEIL_BELEG, STOER_ANTEIL = 3, 2, 0.5, 0.5


def serie(nr):
    """Aufnahmeserie = Aufnahmetag aus dem Dateinamen (IMG_JJJJMMTT); ohne Datum (commons/netz) = eigene Serie je Foto."""
    m = re.search(r"(20\d{6})_\d{6}", nr)
    return m.group(1) if m else nr


def signierter_abstand(mesh, Q, n_proben=2000000, radius=0.02):
    import trimesh
    from scipy.spatial import cKDTree
    S, fi = trimesh.sample.sample_surface_even(mesh, n_proben, radius=radius, seed=0)
    N = mesh.face_normals[fi]; d, i = cKDTree(S).query(Q, workers=8)
    return d, np.einsum("ij,ij->i", Q - S[i], N[i]), N[i]


def flaechen_klasse(N):
    """Richtung der naechsten Modellflaeche (+-x, +-y, +-z als 0..5): ein Koerper steht VOR EINER Flaeche - Gruppen je Richtung bilden, damit
    Nachbarhaus vor der Ostwand und Sockel vor der Suedwand nicht ueber die Ecke zu einem Klumpen verwachsen."""
    a = np.argmax(np.abs(N), 1); return a * 2 + (np.take_along_axis(N, a[:, None], 1)[:, 0] < 0)


def gelaende(Q, zelle=GELAENDE_ZELLE):
    from scipy import ndimage
    ij = np.floor(Q[:, :2] / zelle).astype(int); ij -= ij.min(0); sh = ij.max(0) + 1
    lin = ij[:, 0] * sh[1] + ij[:, 1]; o = np.lexsort((Q[:, 2], lin)); ls = lin[o]
    st = np.r_[0, np.where(np.diff(ls))[0] + 1]; n = np.diff(np.r_[st, len(ls)])
    g = np.full(sh[0] * sh[1], np.inf); g[ls[st]] = Q[o[st + (n * GELAENDE_Q).astype(int)], 2]   # unteres Quantil je Zelle (Ausreisser unter dem Pflaster)
    g = g.reshape(sh)
    g = ndimage.grey_erosion(np.where(np.isfinite(g), g, 1e3), size=3)
    return g[ij[:, 0], ij[:, 1]]


def kandidaten(P, sdv, band, kl):
    """Zusammenhaengende Voxelgruppen je Stufe -> Liste dict(stufe, idx(Punkte), voxel, min, max)."""
    from scipy import ndimage
    out = []
    for s, c in [(s, c) for s in STUFEN for c in np.unique(kl)]:
        m = (sdv > s * band) & (kl == c)
        if m.sum() < MIN_VOXEL * PKT_JE_VOXEL: continue
        ix = np.where(m)[0]; vi = np.floor(P[ix] / VOXEL).astype(int); vo = vi.min(0); vi -= vo
        cnt = np.zeros(vi.max(0) + 1, np.int32); np.add.at(cnt, tuple(vi.T), 1)
        lab, n = ndimage.label(cnt >= PKT_JE_VOXEL, structure=np.ones((3, 3, 3)))
        nv = ndimage.sum(lab > 0, lab, np.arange(1, n + 1))
        pl = lab[tuple(vi.T)]
        for k in np.where(nv >= MIN_VOXEL)[0]:
            sel = ix[pl == k + 1]; w = np.argwhere(lab == k + 1)
            if np.ptp(w[:, 2]) + 1 < MIN_KANTE_VOX: continue        # flach auf dem Boden (Bordstein, Gelaendestufe) ist kein Koerper
            out.append(dict(stufe=s, flaeche="+-"[c % 2] + "xyz"[c // 2], idx=sel, voxel=int(nv[k]), min=((w.min(0) + vo) * VOXEL).round(2).tolist(),
                            max=((w.max(0) + 1 + vo) * VOXEL).round(2).tolist()))
    return out


class Foto:
    def __init__(self, nr, K, bild, maskdir):
        im = cv2.imread(bild, cv2.IMREAD_GRAYSCALE)
        if im is None: raise FileNotFoundError(bild)
        H0, W0 = im.shape; self.s0 = W0 / (2.0 * K["cx"]); f = LANG_PX / max(H0, W0); self.f = f
        self.g = cv2.resize(im, (int(W0 * f), int(H0 * f)), interpolation=cv2.INTER_AREA).astype(np.float32); self.H, self.W = self.g.shape
        self.nr, self.K, self.serie = nr, K, serie(nr)
        mp = os.path.join(maskdir, nr + ".png") if maskdir else ""
        mk = cv2.imread(mp, cv2.IMREAD_GRAYSCALE) if mp and os.path.exists(mp) else None
        self.stoer = None if mk is None else cv2.resize(mk, (self.W, self.H), interpolation=cv2.INTER_NEAREST) == 0   # roh: 255 = benutzen
        R, _ = cv2.Rodrigues(np.array(K["rvec"], float)); self.c = -R.T @ np.array(K["t"], float)

    def pix(self, X):
        uv, z = projizieren(self.K, X.reshape(-1, 3)); return uv * (self.f * self.s0) - 0.5, z

    def strahl(self, uv):
        return strahlen(self.K, (uv + 0.5) / (self.f * self.s0))

    def innen(self, uv, rand=FENSTER):
        return (uv[:, 0] >= rand) & (uv[:, 0] < self.W - rand) & (uv[:, 1] >= rand) & (uv[:, 1] < self.H - rand)

    def gestoert(self, uv):
        if self.stoer is None: return np.zeros(len(uv), bool)
        u = np.clip(uv[:, 0].round().astype(int), 0, self.W - 1); v = np.clip(uv[:, 1].round().astype(int), 0, self.H - 1); return self.stoer[v, u]


def erster_treffer(mesh, c, X):
    """Abstand bis zum ersten Modelltreffer auf dem Strahl c->X (inf ohne Treffer), Trefferpunkt und Flaechennormale."""
    d = X - c; L = np.linalg.norm(d, axis=1); d = d / L[:, None]
    loc, ri, fi = mesh.ray.intersects_location(np.tile(c, (len(d), 1)), d, multiple_hits=False)
    t = np.full(len(d), np.inf); Y = np.full((len(d), 3), np.nan); N = np.full((len(d), 3), np.nan)
    if len(ri): t[ri] = np.linalg.norm(loc - c, axis=1); Y[ri] = loc; N[ri] = mesh.face_normals[fi]
    return t, Y, N, L


def _bilinear(g, uv):
    return cv2.remap(g, uv[..., 0].astype(np.float32), uv[..., 1].astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)


def _ncc(a, b):
    a = a - np.nanmean(a, -1, keepdims=True); b = b - np.nanmean(b, -1, keepdims=True)
    return np.nansum(a * b, -1) / np.sqrt(np.nansum(a * a, -1) * np.nansum(b * b, -1) + 1e-6)


def fenster_auf_ebene(A, uv0, P0, n):
    """Pixelfenster um uv0 in Foto A auf die Ebene (P0, n) zurueckprojizieren -> 3D-Punkte (k, F*F, 3)."""
    r = FENSTER // 2; du, dv = np.meshgrid(np.arange(-r, r + 1), np.arange(-r, r + 1)); off = np.c_[du.ravel(), dv.ravel()]
    uv = (uv0[:, None, :] + off[None]).reshape(-1, 2); c, d = A.strahl(uv); d = d.reshape(len(uv0), -1, 3)
    nn = np.repeat(n[:, None, :], d.shape[1], 1); den = np.einsum("kij,kij->ki", d, nn)
    t = np.einsum("kj,kj->k", P0 - c, n)[:, None] / np.where(np.abs(den) > 1e-3, den, np.nan)
    return c + d * t[..., None], uv.reshape(len(uv0), -1, 2)


def normalen(P, k=12):
    from scipy.spatial import cKDTree
    _, nb = cKDTree(P).query(P, k=min(k, len(P)))
    Z = P[nb] - P[nb].mean(1, keepdims=True); C = np.einsum("kni,knj->kij", Z, Z)
    w, v = np.linalg.eigh(C); return v[:, :, 0]


def beleg(mesh, fotos, P, rng):
    """Fotobeleg fuer einen Kandidaten (Wolkenpunkte P, Lage). -> dict mit Stimmen je Foto."""
    if len(P) > MAX_PUNKTE: P = P[rng.choice(len(P), MAX_PUNKTE, replace=False)]
    nP = normalen(P) if len(P) >= 6 else np.tile([1.0, 0, 0], (len(P), 1))
    sicht = {}
    for F in fotos:                                     # Sicht auf X (kein Modell davor), im Bild, Stoerer
        uv, z = F.pix(P); ok = (z > 0) & F.innen(uv)
        if ok.sum() == 0: continue
        t, Y, NY, L = erster_treffer(mesh, F.c, P)
        frei = ok & (t > L - 0.05); st = frei & F.gestoert(uv)
        sicht[F.nr] = dict(F=F, uv=uv, frei=frei & ~st, stoer=st, Y=Y, NY=NY)
    ergeb = []
    for F in fotos:
        s = sicht.get(F.nr)
        if s is None or (s["frei"].sum() + s["stoer"].sum()) == 0: continue
        res = dict(foto=F.nr, serie=F.serie, frei=int(s["frei"].sum()), stoer=int(s["stoer"].sum()), koerper=0, modell=0)
        ix = np.where(s["frei"])[0]
        if len(ix) == 0: ergeb.append(res); continue
        uv0 = s["uv"][ix]
        Xw, uvi = fenster_auf_ebene(F, uv0, P[ix], nP[ix])
        hatM = np.isfinite(s["Y"][ix, 0]); nM = np.where(hatM[:, None], s["NY"][ix], nP[ix]); YM = np.where(hatM[:, None], s["Y"][ix], P[ix])
        Xm, _ = fenster_auf_ebene(F, uv0, YM, nM)
        pa = _bilinear(F.g, uvi)
        textur = np.nanstd(pa, 1) >= STD_MIN
        richt_i = P[ix] - F.c; richt_i /= np.linalg.norm(richt_i, axis=1, keepdims=True)
        n_part = np.zeros(len(ix), int)
        for G in fotos:
            if G.serie == F.serie or G.nr not in sicht: continue
            sg = sicht[G.nr]; fr = sg["frei"][ix]
            rj = P[ix] - G.c; rj /= np.linalg.norm(rj, axis=1, keepdims=True); w = np.degrees(np.arccos(np.clip((richt_i * rj).sum(1), -1, 1)))
            ok = fr & (w >= WINKEL_MIN) & (w <= WINKEL_MAX) & textur & (n_part < MAX_PARTNER)
            if not ok.any(): continue
            uw, zw = G.pix(Xw[ok].reshape(-1, 3)); um, zm = G.pix(Xm[ok].reshape(-1, 3))
            nk = ok.sum(); uw = uw.reshape(nk, -1, 2); um = um.reshape(nk, -1, 2)
            bw = _bilinear(G.g, uw); bm = _bilinear(G.g, um)
            # Modellhypothese nur, wo G die Modellflaeche selbst frei sieht (sonst unbekannt -> NCC nan)
            mfrei = np.zeros(nk, bool); yk = YM[ok]; hk = hatM[ok]
            if hk.any():
                t, _, _, L = erster_treffer(mesh, G.c, yk[hk]); mfrei[np.where(hk)[0]] = t > L - 0.05
            cw = _ncc(pa[ok], bw); cm = np.where(mfrei, _ncc(pa[ok], bm), np.nan)
            cw = np.where(np.isfinite(bw).all(1), cw, np.nan)
            res["koerper"] += int(np.sum((cw >= NCC_GUT) & ~(cm > cw - NCC_ABSTAND)))
            res["modell"] += int(np.sum((cm >= NCC_GUT) & (cm >= cw + NCC_ABSTAND)))
            n_part[np.where(ok)[0]] += 1
        ergeb.append(res)
    return ergeb


def urteil(ergeb):
    ent = [e for e in ergeb if e["koerper"] + e["modell"] >= MIN_STIMMEN]
    fuer = [e for e in ent if e["koerper"] >= FOTO_MEHRHEIT * (e["koerper"] + e["modell"])]
    sieht = [e for e in ergeb if e["frei"] + e["stoer"] > 0]
    stoer = np.mean([e["stoer"] > e["frei"] for e in sieht]) if sieht else 0.0
    anteil = len(fuer) / len(ent) if ent else 0.0; serien = sorted({e["serie"] for e in fuer})
    if sieht and stoer >= STOER_ANTEIL: g = "stoerer"
    elif len(ent) < MIN_FOTOS: g = "zu_wenig_fotos"
    elif len(fuer) >= MIN_FOTOS and len(serien) >= MIN_SERIEN and anteil >= ANTEIL_BELEG: g = "belegt"
    else: g = "nicht_belegt"
    return dict(grund=g, fotos_entschieden=len(ent), fotos_koerper=len(fuer), serien=len(serien), anteil=round(anteil, 2),
                stoer_anteil=round(float(stoer), 2), belegfotos=[e["foto"] for e in fuer][:20])


def art(e, rand_anteil, band):
    """Art des Flecks (Ausgaenge des Finders, generisch):
    offen        - ein merklicher Teil der Punkte (>= OFFEN_RAND) liegt am Rand des Suchfensters (>= OFFEN_ANTEIL x VOR_MAX): Koerper ist vor der
                   Flaeche nicht abgeschlossen (Nachbarhaus) -> keine Zone. Einzelne angehaengte Punkte (Baum, Laterne) machen ihn nicht offen.
    ebenenversatz- flach: P90 der Ausladung < 2x Rauschband (Sockel, Laibung, Wandlage) -> Wandlage pruefen, kein Vorkoerper
    fehlt_koerper- abgeschlossen, tiefer als 2x Band UND fotobelegt
    kandidat     - sonst (nicht belegt / Stoerer / zu wenig Fotos)"""
    if rand_anteil >= OFFEN_RAND: return "offen"
    if e.get("grund", "belegt") != "belegt": return "kandidat"
    if e["ausladung_p90_m"] < 2 * band: return "ebenenversatz"
    return "fehlt_koerper"


def ohne_koerper(mesh, o):
    """Positivkontrolle: Flaechen mit Mitte im Kasten x0,y0,z0,x1,y1,z1 entfernen; optional ',achse,wert,richtung' (z. B. y,21.25,+1) schliesst das Loch
    mit einem Rechteck auf der Wandebene (Normale richtung), damit das Modell aussieht, als waere der Koerper nie gebaut (sonst liegt hinter ihm ein Loch)."""
    import trimesh
    t = o.split(","); b = np.array([float(v) for v in t[:6]]).reshape(2, 3); cen = mesh.triangles_center
    weg = np.all((cen >= b[0]) & (cen <= b[1]), axis=1); m = mesh.copy(); m.update_faces(~weg); m.remove_unreferenced_vertices()
    if len(t) >= 9:
        ax = "xyz".index(t[6]); w = float(t[7]); sg = float(t[8]); u, v = [i for i in range(3) if i != ax]
        ecken = []
        for cu, cv in [(0, 0), (1, 0), (1, 1), (0, 1)]:
            p = np.zeros(3); p[ax] = w; p[u] = b[cu, u]; p[v] = b[cv, v]; ecken.append(p)
        f = np.array([[0, 1, 2], [0, 2, 3]]); q = trimesh.Trimesh(np.array(ecken), f, process=False)
        if np.sign(q.face_normals[0, ax]) != np.sign(sg): q.faces = q.faces[:, ::-1]
        m = trimesh.util.concatenate([m, q])
    print("OHNE %s: %d Flaechen entfernt%s" % (o, int(weg.sum()), ", Loch geschlossen" if len(t) >= 9 else ""))
    return m


def kameras_laden(kdir, fotodir):
    out = {}
    for p in sorted(glob.glob(os.path.join(kdir, "K-*.json"))):
        nr = os.path.basename(p)[2:-5]
        try: K = json.load(open(p)).get("kamera")
        except (OSError, ValueError): continue
        if not K or "rvec" not in K or (K.get("sfm_guete") or {}).get("klasse") == "schlecht": continue
        b = glob.glob(os.path.join(fotodir, glob.escape(nr) + ".*"))
        if b: out[nr] = (K, b[0])
    return out


def kameras_fuer(kams, mitte, n=MAX_KAM):
    """Kameras mit dem Punkt vor sich und im Bild, nach Abstand; Serienbilder (< 0,3 m Standpunktabstand) nur einmal."""
    kand = []
    for nr, (K, b) in kams.items():
        uv, z = projizieren(K, mitte[None])
        if not (z[0] > 0 and 0 <= uv[0, 0] < 2 * K["cx"] and 0 <= uv[0, 1] < 2 * K["cy"]): continue
        R, _ = cv2.Rodrigues(np.array(K["rvec"], float)); c = -R.T @ np.array(K["t"], float); dist = np.linalg.norm(c - mitte)
        if dist <= KAM_DIST: kand.append((dist, nr, c))
    kand.sort(); wahl = []
    for dist, nr, c in kand:
        if all(np.linalg.norm(c - c2) > 0.3 for _, _, c2 in wahl): wahl.append((dist, nr, c))
        if len(wahl) >= n: break
    return [nr for _, nr, _ in wahl]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stl", required=True); ap.add_argument("--wolke", required=True); ap.add_argument("--kdir", required=True); ap.add_argument("--fotos", required=True)
    ap.add_argument("--masken", default="/media/oem/scan/rc-park_tmp/stoermaske/schwabentor-1122/roh"); ap.add_argument("--massstab", type=float, default=87.0)
    ap.add_argument("--kasten", help="nur Kandidaten mit Mitte in x0,y0,z0,x1,y1,z1"); ap.add_argument("--ohne", action="append", default=[],
                    help="Positivkontrolle: Modellflaechen in diesem Kasten entfernen (x0,y0,z0,x1,y1,z1; mehrfach)")
    ap.add_argument("--aus", required=True); ap.add_argument("--ohne_beleg", action="store_true", help="nur Lage-Kandidaten (Schnelllauf)")
    a = ap.parse_args(argv)
    import trimesh
    mesh = trimesh.load(a.stl, force="mesh"); mesh.apply_scale(a.massstab / 1000.0)
    for o in a.ohne:
        mesh = ohne_koerper(mesh, o)
    lo, hi = mesh.bounds; W = np.load(a.wolke, mmap_mode="r")
    sel = np.all((W > lo - VOR_MAX) & (W < hi + VOR_MAX), axis=1); Q = np.asarray(W[sel], float)
    d, sd, NQ = signierter_abstand(mesh, Q)
    an = (d < 0.6) & (Q[:, 2] > lo[2] + 5)               # Rauschband an der Flaeche (oberhalb des Fusses, dort ist der Befund gesucht)
    band = float(np.percentile(np.abs(sd[an]), BAND_QUANTIL)); gz = gelaende(Q)
    vor = (sd > band) & (d < VOR_MAX) & (Q[:, 2] > gz + GELAENDE_UEBER)
    print("WOLKE %d Punkte im Kasten, Band P%d = %.3f m, vor der Flaeche %d" % (len(Q), BAND_QUANTIL, band, int(vor.sum())))
    P = Q[vor]; K_ = kandidaten(P, sd[vor], band, flaechen_klasse(NQ[vor]))
    if a.kasten:
        kb = np.array([float(v) for v in a.kasten.split(",")]).reshape(2, 3)
        K_ = [k for k in K_ if np.all((np.add(k["min"], k["max"]) / 2 >= kb[0]) & (np.add(k["min"], k["max"]) / 2 <= kb[1]))]
    print("KANDIDATEN %d" % len(K_))
    np.savez_compressed(a.aus[:-5] + "_punkte.npz", P=P.astype(np.float32), sd=sd[vor].astype(np.float32),
                        **{"f%d" % i: k["idx"].astype(np.int32) for i, k in enumerate(K_)})   # Lage je Fleck fuer Bilder/Gestaltstufe (Zone, nie Gestalt)
    kams = {} if a.ohne_beleg else kameras_laden(a.kdir, a.fotos); cache = {}; rng = np.random.default_rng(0); fl = []
    for i, k in enumerate(K_):
        mitte = (np.array(k["min"]) + k["max"]) / 2; e = dict(id=i, stufe=k["stufe"], flaeche=k["flaeche"], band_m=round(band, 3), voxel=k["voxel"], volumen_m3=round(k["voxel"] * VOXEL ** 3, 3),
                                                            zone=dict(min=k["min"], max=k["max"]), mitte=mitte.round(2).tolist(), punkte=int(len(k["idx"])),
                                                            ausladung_p90_m=round(float(np.percentile(sd[vor][k["idx"]], 90)), 2))
        if not a.ohne_beleg:
            nrs = kameras_fuer(kams, mitte); fotos = []
            for nr in nrs:
                if nr not in cache:
                    try: cache[nr] = Foto(nr, kams[nr][0], kams[nr][1], a.masken)
                    except (FileNotFoundError, OSError) as ex: print("WARNUNG %s: %s" % (nr, ex)); continue
                fotos.append(cache[nr])
            if len(cache) > 300: cache = {n: cache[n] for n in nrs if n in cache}
            erg = beleg(mesh, fotos, P[k["idx"]], rng); e.update(urteil(erg)); e["kameras"] = len(fotos)
        e["rand_anteil"] = round(float(np.mean(sd[vor][k["idx"]] >= OFFEN_ANTEIL * VOR_MAX)), 3); e["art"] = art(e, e["rand_anteil"], band)
        fl.append(e)
        print("FLECK %3d st%d vox %5d aus %.2f  x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f  %s %s/%s ser %s ant %s stoer %s" % (
            i, k["stufe"], k["voxel"], e["ausladung_p90_m"], k["min"][0], k["max"][0], k["min"][1], k["max"][1], k["min"][2], k["max"][2],
            e.get("grund", "-"), e.get("fotos_koerper", "-"), e.get("fotos_entschieden", "-"), e.get("serien", "-"), e.get("anteil", "-"), e.get("stoer_anteil", "-")), flush=True)
    json.dump(dict(werkzeug="tools/vorkoerper_wolke.py", stl=a.stl, wolke=a.wolke, ohne=a.ohne, band_m=band, flecken=fl,
                   schwellen=dict(BAND_QUANTIL=BAND_QUANTIL, VOR_MAX=VOR_MAX, VOXEL=VOXEL, MIN_VOXEL=MIN_VOXEL, NCC_GUT=NCC_GUT, NCC_ABSTAND=NCC_ABSTAND,
                                  MIN_FOTOS=MIN_FOTOS, MIN_SERIEN=MIN_SERIEN, ANTEIL_BELEG=ANTEIL_BELEG)), open(a.aus, "w"), indent=1)
    import collections
    print("BELEGT %d von %d, Arten %s" % (sum(f.get("grund") == "belegt" for f in fl), len(fl), dict(collections.Counter(f["art"] for f in fl))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
