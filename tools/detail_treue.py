#!/usr/bin/env python3
"""detail_treue.py - KANDIDATEN-MASSE FUER DETAILTREUE (18.12.2026, Plan P0-C, Korb B Messgeraet-Aufbau; KEIN Merge-Tor, keine Leitgroesse
bevor Nullkontrolle, Rauschband und Positivkontrolle (tools/detail_dosen.py) belegt sind und das Diskussions-Panel entschieden hat).
Anlass: der Restwert je Foto (tools/abweichungsfinder.py, Toleranz TOL_M 0,2 m) bewegt sich bei Detail-Bauten (Gewaende, Haube, Tordurchfahrt)
nur im Rauschen; Details unter ~10 cm sieht er nicht. Der eingefrorene Finder wird hier NUR gelesen (Render, Foto-Arbeitsbild, Himmel, SegFormer-
Stoerer, Modellkanten); seine Hash-Dateiliste bleibt unberuehrt.

Je Foto des festen Satzes (--fotosatz, Kamera = SfM-Pose, Modell mit derselben Kamera gerendert), nur WANDPIXEL (Modell getroffen, Blick nicht
streifend, kein Himmel, kein SegFormer-Stoerer, kein Bildrand):
  K1 KANTENABGLEICH (Struktur): Fotokanten fe (Canny Grau/Farbe wie der Finder) gegen innere Modellkanten me (Knick/Sprung/weich, ohne Umriss).
     Treffer = Abstand <= TOL_PX. Zufallsbereinigt: je Pixel wird der oertliche Zufallsanteil (Anteil der Wandpixel im Fenster ~FENSTER_M, die nahe
     an einer Kante liegen) abgezogen -> dichtes Bruchsteinmuster bestaetigt eine Modellkante nicht zufaellig.
       a_m = Summe ueber Modellkanten (Foto nahe - Zufall) x m/px   (bestaetigte Modelldetails, im Zufallsmittel 0)
       ue  = Summe ueber Modellkanten (kein Foto nahe) x (1 - Zufall) x m/px (Detailueberschuss; auf glattem Putz voll, im Bruchstein kaum)
       a_f = Summe ueber Fotokanten (Modell nahe - Zufall) x m/px   (erklaerte Fotostruktur; fehlt = Detailarmut)
     zusaetzlich roh: u_f = Fotokanten ohne Modellkante (Detailarmut), u_m = Modellkanten ohne Fotokante (Detailueberschuss), Flaeche.
  K2 FOTO-KONSISTENZ (Geometrie, ohne Modellkanten): Foto j wird ueber die MODELLTIEFE in Foto i abgebildet (Strahl i -> Modellpunkt -> Kamera j,
     sichtbar laut Tiefe j); oertliche NCC (Fenster NCC_PX) zwischen i und j->i. Stimmt die Modelltiefe (Relief, Laibung, Vorsprung), liegen Fugen/
     Malkanten/Steinkanten deckungsgleich -> NCC hoch; falsche Tiefe verschiebt sie um Parallaxe = Tiefenfehler x sin(Basiswinkel) / (m/px).
     Bemalung auf ebener Wand ist bei richtiger (ebener) Tiefe konsistent - K2 bevorzugt die Malkante vor einem erfundenen Block. Ohne Textur
     (glatter Putz) kein Urteil (Varianz-Schwelle), ehrlich gezaehlt.
Zellen: 3D-Wuerfel ZELLE_M im STL-Meterrahmen (= Rahmen der Fensterliste/Wandbilder, Wandkoordinaten o/d/n), je Zelle und Foto Summen.
Gesamt: K1 = je Zelle (>= MIN_FOTOS Fotos) Median ueber Fotos von (a_m + a_f - ue) / Flaeche; K2 = Mittel ueber Zellen des Mittels der NCC.
  + = besser (beide). Gepaart vergleichen (gleicher Fotosatz, gleiches Geraet), oertlich je Kasten (Wand, u, z) und gesamt.
Rauschband: Teilsaetze (80 %, Seed k wie tools/messnachweis.teilsatz) aus denselben Je-Foto-Werten (keine neue Rechnung).
Aufruf (venv-seg; GPU nicht noetig, Embree-Render auf CPU):
  detail_treue.py messen  --stl X.stl --aus DIR/name [--code REPO] [--fotosatz J] [--rahmen_stl BEZUG.stl]
  detail_treue.py vergleich --alt DIR/a --neu DIR/b [--kasten wand,u0,u1,z0,z1 ...] [--fenster fenster_auto.json]
  detail_treue.py rangliste --mess DIR/a --aus DIR/bilder [--n 10]
Test: tools/test_detail_treue.py (Attrappe: Zellen, Zufallsbereinigung, NCC, Nullkontrolle identisch, roter Gegentest)."""
import os, sys, json, time, math, random, hashlib, argparse
import numpy as np

T = os.path.dirname(os.path.abspath(__file__))
VERSION = "dt1-20261218"
CODE_STANDARD = "/media/oem/rcdaten/tmp/baseline1218/code"            # eingefrorener Finder de8c15bbe218 (nur lesen)
FOTOSATZ_STANDARD = "/media/oem/rcdaten/rc-park_wt/int1217x/modelle/schwabentor-1122/bestand/finder_fotosatz.json"
CACHE_STANDARD = "/media/oem/rcdaten/tmp/baseline1218/mess/bezug"      # Himmel-/SegFormer-Cache des Baseline-Laufs (gleicher Fotosatz)
BREITE = 1600         # A Arbeitsbild laengste Seite px (Finder 1280; feiner fuer cm-Details)
TOL_PX = 3.0          # B Kantentreffer-Abstand px (Kamerarauschen am Himmelsumriss 2-3 px bei 1280)
FENSTER_M = 0.75      # B Fenster fuer den Zufallsanteil (Auftrag: 0,5-1 m Wandbreite)
ZELLE_M = 0.5         # B Zellkante 3D
COS_MIN = 0.3         # B streifender Blick (< 72 Grad) zaehlt nicht
MIN_FOTOS = 3         # A Nutzerregel: Urteil je Stelle aus >= 3 Fotos
NCC_PX = 9            # B NCC-Fenster px (ungerade)
NCC_STD_MIN = 4.0     # B Grauwert-Streuung im Fenster (0-255), darunter keine Textur -> kein Urteil
NCC_DECKUNG = 0.7     # B Anteil gueltiger Pixel im NCC-Fenster
PARTNER_N = 3         # B Partnerfotos je Foto fuer K2
PARTNER_WINKEL = (6.0, 40.0)   # B Basiswinkel (Grad) am Modellzentrum: < 6 keine Parallaxe, > 40 Perspektive zu verschieden
PARTNER_MASSSTAB = 1.6         # B Entfernungsverhaeltnis hoechstens
SICHT_TOL = (0.03, 0.05)       # B Sichtbarkeit in j: |z - Tiefe_j| < 3 % + 5 cm
ANTEIL_PROZENT = 80   # B Teilsatz fuer das Rauschband (wie messnachweis)
ZONE_W = (-1.0, 0.5)  # B Zonentiefe um die Wandlinie o (m, + = aussen): Wandebene liegt je Wand -0,4..0
MAX_CMPX = 1.5        # B Zonenmodus: nur Fotos mit <= 1,5 cm je Pixel an der Zone (Dosen 1-5 cm sollen >= 1 px Parallaxe/Versatz geben)


def zell_schluessel(P, zelle=ZELLE_M):
    """Punkte (N,3) m -> int64-Schluessel der Wuerfelzelle (eindeutig fuer |Koordinate| < 500 m)."""
    q = np.floor(P / zelle).astype(np.int64) + 2000
    return (q[:, 0] * 4096 + q[:, 1]) * 4096 + q[:, 2]


def zell_mitte(k, zelle=ZELLE_M):
    k = np.asarray(k, np.int64); z = k % 4096; y = (k // 4096) % 4096; x = k // (4096 * 4096)
    return (np.stack([x, y, z], -1) - 2000 + 0.5) * zelle


def box_mittel(x, m, w):
    """Mittel von x ueber gueltige Pixel m im Fenster w x w (Box-Filter); Rueckgabe (Mittel, Deckung)."""
    import cv2
    s = cv2.boxFilter((x * m).astype(np.float32), -1, (w, w), normalize=True, borderType=cv2.BORDER_CONSTANT)
    c = cv2.boxFilter(m.astype(np.float32), -1, (w, w), normalize=True, borderType=cv2.BORDER_CONSTANT)
    return np.where(c > 1e-6, s / np.maximum(c, 1e-6), 0.0).astype(np.float32), c


def kantenabgleich(fe, me, gueltig, mpp, fenster_px, tol=TOL_PX):
    """K1 je Pixel. fe/me: Kantenmasken, gueltig: Wandpixel, mpp: m je px. Rueckgabe dict von (H,W)-Karten a_m, a_f, u_m, u_f, lf, lm, fl."""
    import cv2
    nf = cv2.distanceTransform((~fe).astype(np.uint8), cv2.DIST_L2, 3) <= tol
    nm = cv2.distanceTransform((~me).astype(np.uint8), cv2.DIST_L2, 3) <= tol
    pf, _ = box_mittel(nf.astype(np.float32), gueltig, fenster_px); pm, _ = box_mittel(nm.astype(np.float32), gueltig, fenster_px)
    fg = fe & gueltig; mg = me & gueltig; z = np.zeros(fe.shape, np.float32)
    return dict(a_m=np.where(mg, (nf - pf) * mpp, z), ue=np.where(mg, (~nf) * (1 - pf) * mpp, z), a_f=np.where(fg, (nm - pm) * mpp, z), u_m=np.where(mg, (~nf) * mpp, z),
                u_f=np.where(fg, (~nm) * mpp, z), lf=np.where(fg, mpp, z), lm=np.where(mg, mpp, z), fl=np.where(gueltig, mpp * mpp, z))


def ncc_karte(a, b, m, w=NCC_PX, std_min=NCC_STD_MIN, deckung=NCC_DECKUNG):
    """Oertliche NCC von a und b (float) ueber Maske m im Fenster w. Ungueltig (keine Textur/Deckung) = NaN."""
    ma, c = box_mittel(a, m, w); mb, _ = box_mittel(b, m, w)
    aa, _ = box_mittel(a * a, m, w); bb, _ = box_mittel(b * b, m, w); ab, _ = box_mittel(a * b, m, w)
    va = np.maximum(aa - ma * ma, 0); vb = np.maximum(bb - mb * mb, 0)
    r = (ab - ma * mb) / np.sqrt(va * vb + 1e-6)
    ok = m & (c >= deckung) & (np.sqrt(va) >= std_min) & (np.sqrt(vb) >= std_min)
    return np.where(ok, np.clip(r, -1, 1), np.nan).astype(np.float32)


def zellen_summen(keys, werte):
    """keys (N,), werte dict name -> (N,) -> (eindeutige Schluessel, dict name -> Summen)."""
    u, inv = np.unique(keys, return_inverse=True)
    return u, {k: np.bincount(inv, v.astype(np.float64), minlength=len(u)) for k, v in werte.items()}


# ------------------------------------------------------------------ Messen (eine STL, alle Fotos)
class Geraet:
    """Finder-Bausteine (nur lesen) + Kameras + Masken je Foto."""
    def __init__(self, code, objekt, fotosatz, cache, breite=BREITE, alle=False):
        sys.path.insert(0, os.path.join(code, "tools"))
        import abweichungsfinder as AF, fotokanten_tor as FK
        self.AF, self.FK = AF, FK; self.breite = breite
        self.objp = os.path.join(code, "modelle", objekt, "objekt.json"); self.obj = json.load(open(self.objp)); od = os.path.dirname(self.objp)
        root = os.path.dirname(os.path.dirname(od)); S = json.load(open(fotosatz)); wl = S if isinstance(S, list) else S["kamera_liste"]
        alle = {c["nr"]: c for c in FK.kameras_waehlen(self.objp, self.obj, root, 100000, None)[0]}
        self.kams = [alle[k] for k in wl if k in alle]; self.fehlt = [k for k in wl if k not in alle]
        self.alle_kameras = list(alle.values())
        self.hdirs = FK.himmel_dirs(od, os.path.join(cache, "himmel")); self.seg_dir = os.path.join(cache, "seg")
        self.segnamen = {int(k): v for k, v in json.load(open(os.path.join(self.seg_dir, "namen.json"))).items()}
        self.massstab = self.obj.get("stl_massstab", 87) / 1000.0
        self.rv = np.asarray(self.kams[0]["k"].get("rahmen_verschiebung") or [0, 0, 0], float)
        self.version = dict(werkzeug=VERSION, code_sha=_sha_datei(os.path.abspath(__file__))[:12], finder=AF.finder_version(),
                            breite=breite, tol_px=TOL_PX, fenster_m=FENSTER_M, zelle_m=ZELLE_M, ncc_px=NCC_PX)

    def rahmen(self, rahmen_stl):
        """Versatz STL-Meter -> Finder-Modellrahmen (zentrierung 'huelle') aus einem FESTEN Bezug-STL (sonst wandert der Rahmen mit jeder Dosis)."""
        m = self.FK.stl_laden(rahmen_stl, self.massstab)
        if self.obj.get("zentrierung", "huelle") == "huelle":
            c = m.bounds.mean(0); return np.array([c[0], c[1], m.bounds[0, 2]])
        return np.zeros(3)

    def seg_sicherstellen(self, kams, seg_dir):
        """SegFormer-Klassenkarten (Finder seg_rechnen, Arbeitsbild 1280) fuer Kameras ausserhalb des Fotosatzes: vorhandene aus dem Cache kopieren,
        fehlende rechnen (GPU). Danach liest foto() aus seg_dir."""
        import shutil
        os.makedirs(seg_dir, exist_ok=True)
        for c in kams:
            q = os.path.join(self.seg_dir, c["nr"] + ".png"); z = os.path.join(seg_dir, c["nr"] + ".png")
            if os.path.exists(q) and not os.path.exists(z): shutil.copyfile(q, z)
        if not os.path.exists(os.path.join(seg_dir, "namen.json")): shutil.copyfile(os.path.join(self.seg_dir, "namen.json"), os.path.join(seg_dir, "namen.json"))
        self.AF.seg_rechnen(kams, seg_dir, self.AF.BREITE); self.seg_dir = seg_dir

    def ausschnitt(self, cam, ecken, max_px=2000, rand_rel=0.2):
        """Zone (8 Weltecken) ins ORIGINALFOTO projizieren -> (Arbeitsbreite, x0, y0, x1, y1 im Arbeitsbild) oder (None, Grund).
        Arbeitsbreite = Originalbreite, nur wenn der Ausschnitt laenger als max_px waere, verkleinert (dann ist er ohnehin fein)."""
        k = cam["k"]; W0, H0 = int(k["bild"][0]), int(k["bild"][1]); R = cam["R"]; t = np.asarray(k["t"], float)
        f0 = float(k["f_px"]); cx0 = float(k.get("cx", W0 / 2)); cy0 = float(k.get("cy", H0 / 2))
        xc = ecken @ R.T + t
        if (xc[:, 2] <= 0.5).any(): return None, "Zone hinter/an der Kamera"
        u = f0 * xc[:, 0] / xc[:, 2] + cx0; v = f0 * xc[:, 1] / xc[:, 2] + cy0
        mu, mv = rand_rel * (u.max() - u.min()), rand_rel * (v.max() - v.min())
        x0, x1 = max(0.0, u.min() - mu), min(float(W0), u.max() + mu); y0, y1 = max(0.0, v.min() - mv), min(float(H0), v.max() + mv)
        if x1 - x0 < 48 or y1 - y0 < 48: return None, "Zone ausserhalb/zu klein im Foto"
        s = min(1.0, max_px / max(x1 - x0, y1 - y0)); br = int(round(max(W0, H0) * s))
        return (br, int(x0 * s), int(y0 * s), int(np.ceil(x1 * s)), int(np.ceil(y1 * s))), None

    def foto(self, cam, mesh, ray, zone=None, max_px=2000):
        """Render + Masken eines Fotos (zone=None: ganzes Arbeitsbild BREITE; zone = 8 Weltecken: Ausschnitt in Originalaufloesung).
        Rueckgabe dict oder (None, Grund)."""
        import cv2
        AF = self.AF; aus_ = None
        if zone is not None:
            aus_, g = self.ausschnitt(cam, zone, max_px)
            if aus_ is None: return None, g
        im, P0 = AF.foto_arbeit(cam, self.breite if aus_ is None else aus_[0])
        if im is None: return None, "Foto nicht lesbar"
        P0v = P0
        if aus_ is not None:
            _, x0, y0, x1, y1 = aus_; x1 = min(x1, P0["W"]); y1 = min(y1, P0["H"])
            P0 = dict(P0, W=x1 - x0, H=y1 - y0, cx=P0["cx"] - x0, cy=P0["cy"] - y0); im = im[y0:y1, x0:x1]
        W, H, f = P0["W"], P0["H"], P0["f"]
        hit, depth, nrm, cosv, R, t, C = AF.rendern(cam, ray, mesh, P0)
        if hit.sum() < (3000 if zone is None else 500): return None, "Modell kaum im Bild"
        d_, lb = cv2.distanceTransformWithLabels((~hit).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        hy, hx = np.nonzero(hit); ztab = np.zeros(lb.max() + 1, np.float32); ztab[lb[hy, hx]] = depth[hy, hx]
        zvoll = np.where(hit, depth, ztab[lb]).astype(np.float32); mpp = zvoll / f
        u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
        Xc = np.stack([(u - P0["cx"]) / f * zvoll, (v - P0["cy"]) / f * zvoll, zvoll], -1).astype(np.float32)
        P3 = (Xc - t.astype(np.float32)) @ R.astype(np.float32)
        ms, mi, mw = AF.modellkanten(hit, depth, nrm, punkte=P3)
        gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        sky = AF.himmel(cam, P0v, self.hdirs)
        seg = cv2.imread(os.path.join(self.seg_dir, cam["nr"] + ".png"), cv2.IMREAD_GRAYSCALE)
        if seg is not None and seg.shape != (P0v["H"], P0v["W"]): seg = cv2.resize(seg, (P0v["W"], P0v["H"]), interpolation=cv2.INTER_NEAREST)
        if aus_ is not None:
            sky = sky[y0:y1, x0:x1] if sky is not None else None; seg = seg[y0:y1, x0:x1] if seg is not None else None
            if sky is not None and not sky.any(): sky = None
        sky, _ = AF.himmel_veto(sky, seg, self.segnamen)
        if seg is not None:
            sid = [k for k, v_ in self.segnamen.items() if v_ in AF.STOER]
            stoer = cv2.dilate(np.isin(seg, sid).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
            seg_sky = np.isin(seg, [k for k, v_ in self.segnamen.items() if v_ == "sky"])
        else: stoer = np.zeros((H, W), bool); seg_sky = None
        if sky is not None or seg_sky is not None: stoer |= AF.kabel_maske(gray, sky, seg_sky)
        rb = max(4, int(0.012 * max(W, H))) if aus_ is None else 4
        rand = cv2.dilate((gray == 0).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool); rand[:rb] = rand[-rb:] = True; rand[:, :rb] = rand[:, -rb:] = True
        gueltig = hit & (cosv >= COS_MIN) & ~stoer & ~rand
        if sky is not None: gueltig &= ~cv2.dilate(sky.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
        # innere Modellkanten (ohne Umriss, der gehoert dem Restwert); Umriss-Nachbarschaft nicht werten (Kamerarauschen am Rand)
        gueltig &= ~cv2.dilate(ms.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        fe = (AF.otsu_canny(gray) | AF.chroma_canny(im)) & ~rand & ~stoer
        me = (mi | mw) & ~ms
        return dict(nr=cam["nr"], P0=P0, R=R, t=t, gray=gray, depth=depth.astype(np.float32), hit=hit, gueltig=gueltig, P3=P3, mpp=mpp,
                    fe=fe, me=me, nrm=nrm, im=im, sky=sky, ms=ms, masken=dict(stoer=round(float((stoer & hit).mean()), 3), rand=round(float(rand.mean()), 3), schraeg=round(float((hit & (cosv < COS_MIN)).mean()), 3),
                                                              himmel=round(float(sky.mean()), 3) if sky is not None else None, umriss=round(float(ms.mean()), 3))), None


def _sha_datei(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def kamera_zentrum(R, t): return -R.T @ t


def partner_waehlen(infos, mitte, n=PARTNER_N, winkel=PARTNER_WINKEL, mst=PARTNER_MASSSTAB):
    """Je Foto bis n Partner: Basiswinkel am Modellzentrum im Bereich, Entfernungsverhaeltnis <= mst; Ziel ~ Mitte des Bereichs."""
    C = {k: kamera_zentrum(v["R"], v["t"]) for k, v in infos.items()}; out = {}
    ziel = 0.5 * (winkel[0] + winkel[1])
    for i in infos:
        a = C[i] - mitte; da = np.linalg.norm(a); kand = []
        for j in infos:
            if j == i: continue
            b = C[j] - mitte; db = np.linalg.norm(b); w = math.degrees(math.acos(np.clip(a @ b / (da * db), -1, 1)))
            if winkel[0] <= w <= winkel[1] and max(da, db) / min(da, db) <= mst: kand.append((abs(w - ziel), j))
        out[i] = [j for _, j in sorted(kand)[:n]]
    return out


def p3_aus_tiefe(depth, P0, R, t):
    """Weltpunkt je Pixel aus der Render-Tiefe (NaN ohne Treffer)."""
    H, W = depth.shape; f = P0["f"]; u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    Xc = np.stack([(u - P0["cx"]) / f * depth, (v - P0["cy"]) / f * depth, depth], -1).astype(np.float32)
    return (Xc - t.astype(np.float32)) @ R.astype(np.float32)


def abbilden(fi, fj, P=None):
    """Foto j ueber die Modelltiefe von i in das Bild i. Rueckgabe (Grau j->i, gueltig)."""
    import cv2
    P = p3_aus_tiefe(fi["depth"], fi["P0"], fi["R"], fi["t"]) if P is None else P; H, W = P.shape[:2]; Rj, tj, P0 = fj["R"], fj["t"], fj["P0"]
    Xc = P.reshape(-1, 3) @ Rj.T.astype(np.float32) + tj.astype(np.float32); z = Xc[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        u = P0["f"] * Xc[:, 0] / z + P0["cx"] - 0.5; v = P0["f"] * Xc[:, 1] / z + P0["cy"] - 0.5
    Hj, Wj = fj["gray"].shape
    inb = (z > 0.5) & (u >= 0) & (v >= 0) & (u <= Wj - 1) & (v <= Hj - 1)
    ui = np.clip(np.round(np.nan_to_num(u, nan=-1.0)), 0, Wj - 1).astype(int); vi = np.clip(np.round(np.nan_to_num(v, nan=-1.0)), 0, Hj - 1).astype(int)
    dj = fj["depth"][vi, ui]; sicht = inb & np.isfinite(dj) & (np.abs(dj - z) < SICHT_TOL[0] * z + SICHT_TOL[1]) & fj["gueltig"][vi, ui]
    mx = np.where(inb, u, -1).reshape(H, W).astype(np.float32); my = np.where(inb, v, -1).reshape(H, W).astype(np.float32)
    g = cv2.remap(fj["gray"].astype(np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return g, sicht.reshape(H, W) & fi["gueltig"]


def messen(a):
    import trimesh
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    t0 = time.time(); G = Geraet(a.code, a.objekt, a.fotosatz, a.cache, a.breite)
    off = G.rahmen(a.rahmen_stl or a.stl)
    mesh = G.FK.stl_laden(a.stl, G.massstab); mesh.apply_translation(-off + G.rv); ray = RayMeshIntersector(mesh)
    welt_zu_stl = off - G.rv                                                   # Finder-Welt (mit Kamerarahmen) -> STL-Meterrahmen
    os.makedirs(a.aus, exist_ok=True)
    infos = {}; k1 = {}; gruende = {}; cmpx = {}
    zone = kasten = None; kams = G.kams
    if a.zone:   # ZONENMODUS: Kasten (Wand, u, z) in Originalaufloesung, alle registrierten Kameras (nicht nur der Fotosatz), nur fein genug aufgeloeste
        kasten = json.loads(a.zone); fen = json.load(open(a.fenster)); o = np.asarray(fen[kasten["wand"]]["o"], float); nn = np.asarray(fen[kasten["wand"]]["n"], float)
        nn /= np.linalg.norm(nn); dd = np.asarray(fen[kasten["wand"]].get("d") or (-nn[1], nn[0]), float); dd /= np.linalg.norm(dd); us = kasten["u"]
        E = np.array([[*(o + uu * dd + ww * nn), zz] for uu in (min(us), max(us)) for zz in kasten["z"] for ww in ZONE_W])
        zone = E - welt_zu_stl; zmin, zmax = zone.min(0) - 0.25, zone.max(0) + 0.25
        kams = G.alle_kameras if a.alle else G.kams
        vor = []
        for c in kams:   # Vorauswahl ohne Foto: Zone sichtbar gross genug + Aufloesung an der Zonenmitte (Abstand / f_px)
            aus_, g = G.ausschnitt(c, zone)
            if aus_ is None: gruende[c["nr"]] = g; continue
            dist = float(np.linalg.norm(zone.mean(0) - kamera_zentrum(c["R"], np.asarray(c["k"]["t"], float)))); cp = 100 * dist / float(c["k"]["f_px"])
            if cp > a.max_cmpx * 1.5: gruende[c["nr"]] = f"zu grob {cp:.1f} cm/px (Vorauswahl)"; continue
            vor.append(c)
        kams = vor; print(f"  ZONE {kasten}: {len(kams)} Kameras in der Vorauswahl", flush=True)
        if a.seg_dir: G.seg_sicherstellen(kams, a.seg_dir)
    for i, cam in enumerate(kams):
        r, g = G.foto(cam, mesh, ray, zone=zone)
        if r is None: gruende[cam["nr"]] = g; continue
        if zone is not None:   # nur Pixel in der Zone werten; Aufloesung an der Zone messen
            P_ = r["P3"]; inz = np.all((P_ >= zmin) & (P_ <= zmax), axis=-1) & r["hit"]
            if inz.sum() < 200: gruende[cam["nr"]] = "Zone verdeckt/nicht getroffen"; continue
            cp = float(np.median(r["mpp"][inz])) * 100; cmpx[cam["nr"]] = round(cp, 2)
            if cp > a.max_cmpx: gruende[cam["nr"]] = f"zu grob {cp:.1f} cm/px"; continue
            r["gueltig"] = r["gueltig"] & inz
        fp = max(5, int(round(FENSTER_M / max(float(np.median(r["mpp"][r["gueltig"]])) if r["gueltig"].any() else 0.02, 1e-3))) | 1)
        fp = min(fp, 151)
        K = kantenabgleich(r["fe"], r["me"], r["gueltig"], r["mpp"], fp)
        sel = r["gueltig"]; keys = zell_schluessel(r["P3"][sel] + welt_zu_stl)
        u_, s_ = zellen_summen(keys, {k: v[sel] for k, v in K.items()})
        k1[cam["nr"]] = dict(keys=u_, **{k: v.astype(np.float32) for k, v in s_.items()})
        infos[cam["nr"]] = dict((k, r[k]) for k in ("P0", "R", "t", "gray", "depth", "gueltig"))
        if i % 20 == 0: print(f"  [{i + 1}/{len(kams)}] {cam['nr'][:34]} K1 Zellen {len(u_)}, Fenster {fp} px, {time.time() - t0:.0f} s", flush=True)
    print(f"  K1: {len(k1)} Fotos, {len(gruende)} ohne Urteil, {time.time() - t0:.0f} s", flush=True)
    mitte = np.asarray(mesh.bounds.mean(0)) if zone is None else zone.mean(0); par = partner_waehlen(infos, mitte)
    k2 = {}
    for i, js in par.items():
        fi = infos[i]; P = p3_aus_tiefe(fi["depth"], fi["P0"], fi["R"], fi["t"])
        for j in js:
            g, m = abbilden(fi, infos[j], P)
            if m.sum() < 500: continue
            n = ncc_karte(fi["gray"].astype(np.float32), g, m)
            ok = np.isfinite(n)
            if ok.sum() < 200: continue
            w = np.ones(int(ok.sum()), np.float32)                              # gleiches Gewicht je Pixel
            keys = zell_schluessel(P[ok] + welt_zu_stl)
            u_, s_ = zellen_summen(keys, dict(ncc=n[ok], n=w, fehl=(n[ok] < 0.5).astype(np.float32)))
            k2[f"{i}~{j}"] = dict(keys=u_, **{k: v.astype(np.float32) for k, v in s_.items()})
    print(f"  K2: {len(k2)} Paare aus {len(par)} Fotos, {time.time() - t0:.0f} s", flush=True)
    meta = dict(G.version, stl=os.path.abspath(a.stl), stl_sha1=_sha_datei(a.stl)[:16], rahmen_stl=os.path.abspath(a.rahmen_stl or a.stl), welt_zu_stl=welt_zu_stl.tolist(),
                fotosatz=a.fotosatz, zone=kasten, alle_kameras=bool(a.alle), max_cmpx=a.max_cmpx if zone is not None else None, cmpx=cmpx,
                fotos=len(kams), fotos_gemessen=len(k1), fotos_fehlen=G.fehlt, gruende=gruende, paare=len(k2), partner=par,
                laufzeit_s=round(time.time() - t0, 1))
    np.savez_compressed(os.path.join(a.aus, "k1.npz"), **{f"{n}|{k}": v for n, d in k1.items() for k, v in d.items()})
    np.savez_compressed(os.path.join(a.aus, "k2.npz"), **{f"{n}|{k}": v for n, d in k2.items() for k, v in d.items()})
    json.dump(meta, open(os.path.join(a.aus, "meta.json"), "w"), indent=1, ensure_ascii=False)
    print(f"DETAILTREUE gemessen {os.path.basename(a.stl)}: {len(k1)} Fotos, {len(k2)} Paare, {meta['laufzeit_s']:.0f} s -> {a.aus}", flush=True)
    return 0


# ------------------------------------------------------------------ Auswerten
def laden(d):
    meta = json.load(open(os.path.join(d, "meta.json"))); out = {}
    for nm in ("k1", "k2"):
        z = np.load(os.path.join(d, nm + ".npz")); D = {}
        for k in z.files:
            n, f = k.rsplit("|", 1); D.setdefault(n, {})[f] = z[k]
        out[nm] = D
    return meta, out["k1"], out["k2"]


def zellwerte(k1, k2, fotos=None):
    """Je Zelle: K1 = Median ueber Fotos von (a_m + a_f) / Flaeche (>= MIN_FOTOS), Armut/Ueberschuss je m2 (Median), K2 = NCC-Mittel ueber Paare.
    fotos: Teilsatz (Liste) oder None = alle."""
    A = {}
    for n, d in k1.items():
        if fotos is not None and n not in fotos: continue
        fl = d["fl"]; ok = fl > 1e-4; ue = d["ue"] if "ue" in d else np.zeros_like(fl)
        for i in np.nonzero(ok)[0]:
            A.setdefault(int(d["keys"][i]), []).append(((d["a_m"][i] + d["a_f"][i] - ue[i]) / fl[i], d["u_f"][i] / fl[i], d["u_m"][i] / fl[i], d["lf"][i] / fl[i], fl[i]))
    Z = {}
    for k, L in A.items():
        if len(L) < MIN_FOTOS: continue
        # K1 GEPOOLT je Zelle (Summe ueber Fotos / Summe Flaeche): der Median duenner Kantenwerte ist meist 0 und kippte am 18.12. das Vorzeichen
        # (f03 glatt: gepoolt 90 -> 41, Summe der Mediane +5,2); k1_med bleibt als Vergleich (Mehrheit gegen Einzelstoerer)
        L = np.asarray(L); w = L[:, 4]; Z[k] = dict(k1=float((L[:, 0] * w).sum() / w.sum()), k1_med=float(np.median(L[:, 0])), armut=float((L[:, 1] * w).sum() / w.sum()),
                                                    ueber=float((L[:, 2] * w).sum() / w.sum()), dichte_f=float(np.median(L[:, 3])), n1=len(L), flaeche=float(np.median(w)),
                                                    k1_zaehler=float((L[:, 0] * w).sum()), k1_flaeche=float(w.sum()))
    B = {}
    for p, d in k2.items():
        i, j = p.split("~")
        if fotos is not None and (i not in fotos or j not in fotos): continue
        for kk, s, n, fe in zip(d["keys"], d["ncc"], d["n"], d["fehl"]):
            b = B.setdefault(int(kk), [0.0, 0.0, 0, 0.0]); b[0] += s; b[1] += n; b[2] += 1; b[3] += fe
    for k, (s, n, c, fe) in B.items():
        if c < MIN_FOTOS or n < 20: continue
        Z.setdefault(k, {}).update(k2=float(s / n), k2_fehl=float(fe / n), n2=c, k2_zaehler=float(s), k2_n=float(n))
    return Z


def im_kasten(keys, kasten, fenster):
    """Zellschluessel -> Maske 'Zellmitte im Kasten' (Wand aus der Fensterliste, u/z-Bereich(e), |w| < 1,5 m)."""
    o = np.asarray(fenster[kasten["wand"]]["o"], float); n = np.asarray(fenster[kasten["wand"]]["n"], float); n /= np.linalg.norm(n)
    d = np.asarray(fenster[kasten["wand"]].get("d") or (-n[1], n[0]), float); d /= np.linalg.norm(d)
    M = zell_mitte(keys); X = M[:, :2] - o; u = X @ d; w = X @ n; z = M[:, 2]; us = kasten["u"]; m = np.zeros(len(keys), bool)
    for q in range(0, len(us), 2):
        m |= (u > us[q] - ZELLE_M / 2) & (u < us[q + 1] + ZELLE_M / 2)
    return m & (z > kasten["z"][0] - ZELLE_M / 2) & (z < kasten["z"][1] + ZELLE_M / 2) & (np.abs(w) < 1.5)


def kennzahlen(Za, Zb, maske_fn=None):
    """Gepaart je Zelle (gemeinsame Zellen): Summe Delta K1 (x Flaeche), Mittel Delta K2. + = besser."""
    ks = sorted(set(Za) & set(Zb)); out = {}
    for g in ("k1", "k1_med", "k2", "armut", "ueber"):
        kk = [k for k in ks if g in Za[k] and g in Zb[k]]
        if maske_fn is not None and kk: kk = [k for k, m in zip(kk, maske_fn(np.asarray(kk, np.int64))) if m]
        if not kk: out[g] = dict(n=0, summe=0.0, mittel=None); continue
        dlt = np.array([Zb[k][g] - Za[k][g] for k in kk])
        out[g] = dict(n=len(kk), summe=round(float(dlt.sum()), 4), mittel=round(float(dlt.mean()), 5))
        if g in ("k1", "k2"):   # GEPOOLT ueber alle gemeinsamen Zellen und Fotos/Paare: (Summe Zaehler / Summe Gewicht) neu - alt = Leitwert je Kasten
            nn_ = "k1_flaeche" if g == "k1" else "k2_n"
            pa = sum(Za[k][g + "_zaehler"] for k in kk) / max(1e-9, sum(Za[k][nn_] for k in kk)); pb = sum(Zb[k][g + "_zaehler"] for k in kk) / max(1e-9, sum(Zb[k][nn_] for k in kk))
            out[g].update(gepoolt_alt=round(pa, 5), gepoolt_neu=round(pb, 5), gepoolt=round(pb - pa, 5))
    return out


def teilsatz(liste, seed, anteil=ANTEIL_PROZENT):
    k = max(1, round(len(liste) * anteil / 100.0)); w = set(random.Random(seed).sample(list(liste), k)); return [x for x in liste if x in w]


def vergleich(a):
    ma, A1, A2 = laden(a.alt); mb, B1, B2 = laden(a.neu)
    for k in ("werkzeug", "breite", "tol_px", "fenster_m", "zelle_m", "ncc_px", "fotosatz", "rahmen_stl", "code_sha"):
        if ma.get(k) != mb.get(k): print(f"MESSGERAET GEMISCHT: {k} {ma.get(k)} != {mb.get(k)}"); return 3
    fenster = json.load(open(a.fenster)) if a.fenster else None
    kasten = [json.loads(k) for k in (a.kasten or [])]
    fotos = sorted(set(A1) & set(B1)); out = dict(alt=a.alt, neu=a.neu, fotos=len(fotos), gesamt={}, kasten={}, rausch={})
    Za, Zb = zellwerte(A1, A2, set(fotos)), zellwerte(B1, B2, set(fotos))
    out["gesamt"] = kennzahlen(Za, Zb)
    for kx in kasten: out["kasten"][json.dumps(kx)] = kennzahlen(Za, Zb, lambda ks, kx=kx: im_kasten(ks, kx, fenster))
    if a.rausch:   # Wirkung je Teilsatz (gleiche Fotos fuer alt und neu): Streuung der Wirkung -> Vertrauensband
        R = {}
        for s in range(1, a.rausch + 1):
            sub = set(teilsatz(fotos, s)); za, zb = zellwerte(A1, A2, sub), zellwerte(B1, B2, sub)
            R[s] = dict(gesamt=kennzahlen(za, zb), kasten={json.dumps(kx): kennzahlen(za, zb, lambda ks, kx=kx: im_kasten(ks, kx, fenster)) for kx in kasten},
                        # Nullpaar (gleiches STL alt, voller Satz gegen Teilsatz): wie stark wandert der Wert nur durch die Fotoauswahl
                        null=dict(gesamt=kennzahlen(Za, za), kasten={json.dumps(kx): kennzahlen(Za, za, lambda ks, kx=kx: im_kasten(ks, kx, fenster)) for kx in kasten}))
        out["rausch"] = R
    json.dump(out, open(a.json, "w"), indent=1) if a.json else None
    g = out["gesamt"]; print(f"VERGLEICH {os.path.basename(a.alt)} -> {os.path.basename(a.neu)}: K1 {g['k1']['summe']:+.4f} ({g['k1']['n']} Zellen), "
                            f"K2 {g['k2']['mittel']} ({g['k2']['n']})")
    for kx, v in out["kasten"].items(): print(f"  KASTEN {kx}: K1 gepoolt {v['k1'].get('gepoolt')} Zellsumme {v['k1']['summe']:+.4f} ({v['k1']['n']}), K2 gepoolt {v['k2'].get('gepoolt')} Zellsumme {v['k2']['summe']:+.4f} ({v['k2']['n']}), "
                                              f"Armut {v['armut']['summe']:+.3f}, Ueber {v['ueber']['summe']:+.3f}")
    return 0


def stellen(Z, n=10, min_fotos=MIN_FOTOS):
    """Rangliste der Stellen mit dem groessten Gewinn: Zellen mit K2 (Foto-Konsistenz) zu Inseln (26er-Nachbarschaft) verbunden, Gewinn je Insel =
    Summe (1 - K2) ueber ihre Zellen (= so viel Konsistenz fehlt); K1-Armut/Ueberschuss nur als Beschriftung. Rueckgabe Liste dicts."""
    ks = [k for k, z in Z.items() if "k2" in z and z.get("n2", 0) >= min_fotos]
    if not ks: return []
    M = zell_mitte(np.asarray(ks, np.int64)); fehl = np.array([1.0 - Z[k]["k2"] for k in ks])
    med = float(np.median(fehl)); sel = fehl > med                                        # nur Zellen schlechter als der Median (Rest = Grundrauschen)
    idx = np.nonzero(sel)[0]; pos = {tuple(np.round(M[i] / ZELLE_M).astype(int)): i for i in idx}; lab = {}
    for start in pos:
        if start in lab: continue
        st = [start]; lab[start] = start
        while st:
            p = st.pop()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        q = (p[0] + dx, p[1] + dy, p[2] + dz)
                        if q in pos and q not in lab: lab[q] = start; st.append(q)
    G = {}
    for p, s in lab.items(): G.setdefault(s, []).append(pos[p])
    out = []
    for s, L in G.items():
        L = np.asarray(L); g = float((fehl[L] - med).sum())
        out.append(dict(gewinn=round(g, 3), zellen=len(L), mitte=np.round(M[L].mean(0), 2).tolist(), kasten=[np.round(M[L].min(0) - ZELLE_M / 2, 2).tolist(), np.round(M[L].max(0) + ZELLE_M / 2, 2).tolist()],
                        k2=round(float(np.mean([Z[ks[i]]["k2"] for i in L])), 3), armut=round(float(np.mean([Z[ks[i]].get("armut", 0) for i in L])), 2),
                        ueber=round(float(np.mean([Z[ks[i]].get("ueber", 0) for i in L])), 3), schluessel=[int(ks[i]) for i in L]))
    return sorted(out, key=lambda x: -x["gewinn"])[:n]


def rangliste(a):
    meta, K1, K2 = laden(a.alt); Z = zellwerte(K1, K2); S = stellen(Z, a.n)
    os.makedirs(a.aus, exist_ok=True)
    if a.bilder:
        import cv2, trimesh
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        G = Geraet(a.code, a.objekt, meta["fotosatz"], a.cache, meta["breite"]); off = G.rahmen(meta["rahmen_stl"])
        mesh = G.FK.stl_laden(meta["stl"], G.massstab); mesh.apply_translation(-off + G.rv); ray = RayMeshIntersector(mesh); welt = -np.asarray(meta["welt_zu_stl"])
        kams = {c["nr"]: c for c in G.kams}
        for r, s in enumerate(S, 1):
            sk = set(s["schluessel"]); best = max(K1, key=lambda n: float(sum(v for k, v in zip(K1[n]["keys"], K1[n]["fl"]) if int(k) in sk)))
            f, _ = G.foto(kams[best], mesh, ray)
            if f is None: continue
            X = np.asarray(s["mitte"]) + welt; R, t, P0 = f["R"], f["t"], f["P0"]; xc = R @ X + t
            u = P0["f"] * xc[0] / xc[2] + P0["cx"]; v = P0["f"] * xc[1] / xc[2] + P0["cy"]; hw = int(max(60, min(400, 2.5 / (xc[2] / P0["f"]))))
            H, W = f["gray"].shape; x0, x1 = int(max(0, u - hw)), int(min(W, u + hw)); y0, y1 = int(max(0, v - hw)), int(min(H, v + hw))
            sh = np.where(f["hit"], 60 + 150 * np.abs(f["nrm"] @ np.array([0.4, 0.5, -0.75])), 0).astype(np.uint8)
            foto = f["im"][y0:y1, x0:x1].copy(); ren = cv2.cvtColor(sh[y0:y1, x0:x1], cv2.COLOR_GRAY2BGR)
            for im_ in (foto, ren): cv2.circle(im_, (int(u - x0), int(v - y0)), int(0.5 / (xc[2] / P0["f"])), (0, 0, 255), 2)
            bild = np.hstack([foto, ren]); sk_ = 500.0 / max(1, bild.shape[0]); bild = cv2.resize(bild, None, fx=sk_, fy=sk_)
            cv2.putText(bild, f"#{r} {best[:30]} K2 {s['k2']} Gewinn {s['gewinn']}", (5, 18), 0, 0.5, (0, 0, 255), 2)
            p = os.path.join(a.aus, f"stelle_{r:02d}.jpg"); cv2.imwrite(p, bild); s["bild"] = p; s["foto"] = best
    for s in S: s.pop("schluessel", None)
    json.dump(dict(mess=a.alt, stellen=S), open(os.path.join(a.aus, "rangliste.json"), "w"), indent=1)
    for r, s in enumerate(S, 1): print(f"  STELLE {r}: Gewinn {s['gewinn']} ({s['zellen']} Zellen) STL-m {s['mitte']} K2 {s['k2']} Armut {s['armut']} Ueber {s['ueber']} {s.get('foto', '')}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["messen", "vergleich", "rangliste"])
    ap.add_argument("--n", type=int, default=10); ap.add_argument("--bilder", action="store_true")
    ap.add_argument("--stl"); ap.add_argument("--aus"); ap.add_argument("--code", default=CODE_STANDARD); ap.add_argument("--objekt", default="schwabentor-1122")
    ap.add_argument("--fotosatz", default=FOTOSATZ_STANDARD); ap.add_argument("--cache", default=CACHE_STANDARD); ap.add_argument("--rahmen_stl")
    ap.add_argument("--breite", type=int, default=BREITE)
    ap.add_argument("--zone", help='Zonenmodus: JSON {"wand":"f03","u":[a,b],"z":[c,d]} (mit --fenster), Originalaufloesung')
    ap.add_argument("--alle", action="store_true", help="Zonenmodus: alle registrierten Kameras statt nur des Fotosatzes")
    ap.add_argument("--max_cmpx", type=float, default=MAX_CMPX); ap.add_argument("--seg_dir", help="eigener SegFormer-Cache (fehlende werden gerechnet)")
    ap.add_argument("--alt"); ap.add_argument("--neu"); ap.add_argument("--kasten", action="append", help='JSON {"wand":"f03","u":[a,b],"z":[c,d]}')
    ap.add_argument("--fenster"); ap.add_argument("--rausch", type=int, default=0); ap.add_argument("--json")
    a = ap.parse_args(argv)
    if a.modus == "messen":
        if not (a.stl and a.aus): print("--stl/--aus fehlt"); return 2
        return messen(a)
    if a.modus == "rangliste":
        if not (a.alt and a.aus): print("--alt (Messordner) / --aus fehlt"); return 2
        return rangliste(a)
    if not (a.alt and a.neu): print("--alt/--neu fehlt"); return 2
    return vergleich(a)


if __name__ == "__main__":
    sys.exit(main())
