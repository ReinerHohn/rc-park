#!/usr/bin/env python3
"""vorkoerper_gestalt.py - GESTALT EINES KOERPERS VOR DER WAND AUS FOTO-SILHOUETTEN (P0-C Stufe 2, 18.12.2026, Finder-Luecke M1).

Eingang: eine ZONE (Kasten x0,y0,z0,x1,y1,z1 im Modellrahmen m) = LAGEGRENZE aus tools/vorkoerper_wolke.py (Wolke nur Lage, nie Gestalt).
Gestalt (OBERSTE REGEL, modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md): nur aus FOTOKANTEN = Umriss des Koerpers je Foto.
  1. Kameras: Zonenachse frei sichtbar (erster_treffer gegen das Modell OHNE den Koerper), <= KAM_DIST, je 30-Grad-Richtung reihum, Serien einmal.
  2. Umriss je Foto: SAM (facebook/sam-vit-base, Apache-2.0) mit Kastenprompt = Projektion der Zone, Plus-Punkte auf der Zonenachse, Minus-Punkte
     knapp ausserhalb der Zone (nur wenn ihre Projektion ausserhalb der projizierten Zone liegt). Maske auf die projizierte Zone beschnitten.
  3. Sichthuelle in der Zone (Voxel VOX): je Foto Stimme 'innen' / 'aussen' (Veto); unbekannt, wenn Stoerer (foto_stoermaske roh), ausserhalb des Bildes
     oder Modell (Wand) davor (Tiefenbild des Modells). Voxel bleibt, wenn Vetos <= VETO_MAX und Innen-Stimmen >= MIN_FOTOS aus >= MIN_RICHTUNGEN Richtungen.
  4. Wandrahmen: Normale n der naechsten Modellflaeche an der Zone (zeigt vom Bau weg), u = Ausladung vor der Wandflucht, v = laengs der Wand.
     Je z-Scheibe: u_max (P95), v_min/v_max (P3/P97) der Voxel. Stueckweise lineare Schichten (Dynamik, Mindestdicke MIN_SCHICHT_M = Druckmass)
     -> 'schichten' fuer bauteile.vorkoerper_aus_json (Umriss unten/oben je Schicht, geboescht wenn u(z) schraeg).
  5. Weniger als MIN_RICHTUNGEN belegte Richtungen in einer Scheibe -> Scheibe nicht gebaut (Fotoauftrag in der Ausgabe).
Ausgabe: <aus>/<name>.json (koerper[] im Format von audit/fuss_koerper.json mit schichten + gestalt_quelle), <name>_masken.jpg (Umriss je Foto), <name>_hull.npz.
Aufruf: tools/py tools/vorkoerper_gestalt.py --stl MODELL_OHNE_KOERPER.stl --zone x0,y0,z0,x1,y1,z1 --name NAME --kdir K --fotos F --aus DIR
Test: tools/test_vorkoerper_gestalt.py (Schichten aus Attrappen-Huelle, ohne GPU).
"""
import sys, os, json, math, argparse
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

# --- Schwellen (Herkunft: tools/schwellen_register.json, Abschnitt vorkoerper_gestalt) ---
LANG_PX = 1024          # SAM-Eingang (lange Seite)
KAM_DIST, MAX_KAM, RICHTUNG_GRAD = 25.0, 14, 30.0
VOX = 0.03              # m Voxel (3 cm = 0,34 mm bei 1:87, unter dem Druckmass 0,8 mm)
VETO_MAX = 1            # eine fehlerhafte SAM-Maske darf einen Voxel nicht loeschen
VETO_ANTEIL = 0.2       # ... oder bis ein Fuenftel der Innen-Stimmen (hoechstens eine fehlerhafte Maske je fuenf sehende Fotos)
IOU_MIN, PLUS_ANTEIL = 0.7, 0.8   # SAM-Maskenwahl: Guete und Anteil der Plus-Punkte (Zonenachse) in der Maske
RAND_VOX = 2            # >= MIN_FLAECHE_VOX Voxel der Scheibe in den 2 aeussersten Voxelreihen der Zone = von der Zone (Lage), nicht von Fotos begrenzt
MIN_FLAECHE_VOX = 9     # groesste Flaeche je Scheibe >= 9 Voxel (9 x 9 cm, ~1 mm bei 1:87 = ueber dem Druckmass)
KOMPAKT_ANTEIL = 0.6    # ... und >= 60 % der Scheibenvoxel, sonst Huelle zerfallen (verstreut) -> nicht belegt
STOER_RAND_PX = int(os.environ.get("VKG_STOER_RAND_PX", "15"))   # Stoermaske um 15 px (bei 1024 px) erweitern: Kante neben Stoerer zaehlt nicht
ZONE_VOLL = 0.85        # Maske > 85 % der projizierten Zone = Wand mitgenommen, kein Umriss
STOER_WAHL = os.environ.get("VKG_STOER_WAHL") == "1"   # Standard AUS (18.12.: an = Sockel z 0,72-1,29 belegt, aber Kranz 1,03 -> 0,96 und Becken im Sockel; Bericht)
STOER_STUFE = 0.10      # Kamerawahl je Sektor: erst nach Stoeranteil in der Zone (Stufen zu 10 %), dann nach Abstand (18.12.: Sockel ohne Seitensicht, weil die
                        # naechste Kamera je Sektor Fahrraeder vor dem Sockel hatte; stoerfreie Seitenfotos 153456-153516 lagen ungenutzt)
MIN_FOTOS, MIN_RICHTUNGEN = 3, 3
SICHT_TOL = 0.10        # m: Modell weiter als Voxel - Toleranz vor der Kamera = verdeckt
MIN_SCHICHT_M = 0.07    # 0,8 mm Druckmindestmass x 87
STRAFE_FAKTOR = 3.0     # Kosten je neue Schicht = Faktor x Mindestscheiben x Rauschen (Median |Sprung| der Profile, je Lauf gemessen)
RUND_ANTEIL = 0.85      # Flaeche konvexe Huelle / Rechteck < 0,85 -> Grundriss rund/abgeschraegt (Huelle), sonst Kasten
SCHRAEG_GEWINN = 0.7    # Schraege nur, wenn sie den Profilfehler gegen senkrecht um >= 30 % senkt
SCHRAEG_MIN_M = 0.30    # Schraege (Boeschung/Verjuengung) nur aus Schichten >= 0,3 m Hoehe (10 Scheiben), kuerzere senkrecht
LUECKE_MAX = 2          # Luecken bis 2 Scheiben (6 cm < Druckmass) zwischen belegten Scheiben werden linear geschlossen
EINBINDE_M = 0.10       # Koerper greift so tief in die Wand (wie fuss_koerper_messen)


def huelle_regel(n_in, n_veto, nrich):
    """Voxel gehoert zur Huelle: >= MIN_FOTOS Innen-Stimmen aus >= MIN_RICHTUNGEN Richtungen und Vetos <= max(VETO_MAX, VETO_ANTEIL x Innen).
    Anteil statt fester Zahl: im Fussbereich (Stoerer, Becken davor) schneiden einzelne SAM-Masken Leisten ab (18.12.: z 1,33 m 9-13 innen, 2-4 Vetos)."""
    return (n_veto <= np.maximum(VETO_MAX, VETO_ANTEIL * n_in)) & (n_in >= MIN_FOTOS) & (nrich >= MIN_RICHTUNGEN)


def stoer_in_zone(mp, K, ecken):
    """Anteil Stoerer-Pixel (Stoermaske == 0) in der projizierten Zone (konvexe Huelle der Zonenecken); ohne Maske 0."""
    if not os.path.exists(mp): return 0.0
    r = cv2.imread(mp, cv2.IMREAD_GRAYSCALE)
    if r is None: return 0.0
    from vorkoerper_wolke import projizieren
    uv, zc = projizieren(K, ecken)
    if np.any(zc <= 0): return 1.0
    s = r.shape[1] / (2.0 * K["cx"]); z = np.zeros_like(r); cv2.fillConvexPoly(z, cv2.convexHull((uv * s).astype(np.float32)).astype(np.int32), 1)
    return float((r[z > 0] == 0).mean()) if z.any() else 1.0


def richtungs_wahl(kand, n=MAX_KAM, sektor=RICHTUNG_GRAD):
    """kand: [(rang, nr, az_grad, c, ...)] -> reihum je Sektor die Kamera mit kleinstem Rang (Stoerstufe, dann Abstand), Standpunkte >= 0,5 m auseinander."""
    kand = sorted(kand); fach = {}
    for k in kand: fach.setdefault(int((k[2] % 360) // sektor), []).append(k)
    wahl = []
    while len(wahl) < n and any(fach.values()):
        for s in sorted(fach):
            while fach[s]:
                k = fach[s].pop(0)
                if all(np.linalg.norm(k[3] - w[3]) > 0.5 for w in wahl): wahl.append(k); break
            if len(wahl) >= n: break
    return wahl


def schichten_aus_profil(z, umax, vmin, vmax, min_dicke=MIN_SCHICHT_M, strafe=None):
    """Stueckweise lineare Segmentierung der Profile (u_max, v_min, v_max ueber z), optimale Zerlegung per Dynamik.
    Rueckgabe [(i0, i1)] Indexbereiche (i1 exklusiv). NaN-Scheiben trennen Bereiche (nicht gebaut)."""
    z = np.asarray(z, float); Y = np.c_[umax, vmin, vmax]; n = len(z); ok = np.all(np.isfinite(Y), 1)
    dz = float(np.median(np.diff(z))) if n > 1 else 1.0; m = max(2, int(math.ceil(min_dicke / dz - 1e-9)))
    if strafe is None:
        dY = np.abs(np.diff(Y, axis=0)); dY = dY[np.all(np.isfinite(dY), 1)]
        rausch = max(float(np.median(dY)) if len(dY) else 0.0, VOX / 3)
        strafe = STRAFE_FAKTOR * m * 3 * rausch

    def kost(i, j):
        zz = z[i:j]; A = np.c_[zz - zz.mean(), np.ones_like(zz)]; c, *_ = np.linalg.lstsq(A, Y[i:j], rcond=None)
        return float(np.abs(A @ c - Y[i:j]).sum())

    out = []; i = 0
    while i < n:
        if not ok[i]: i += 1; continue
        j = i
        while j < n and ok[j]: j += 1
        L = j - i
        if L < m: i = j; continue
        best = np.full(L + 1, np.inf); arg = np.zeros(L + 1, int); best[0] = 0.0
        for b in range(m, L + 1):
            for a in range(0, b - m + 1):
                if not np.isfinite(best[a]) or (a and a < m): continue
                c = best[a] + kost(i + a, i + b) + strafe
                if c < best[b]: best[b], arg[b] = c, a
        b = L; seg = []
        while b > 0: a = arg[b]; seg.append((i + a, i + b)); b = a
        out += seg[::-1]; i = j
    return out


def scheiben_profil(V, voll, U, Vv, zs, vox=VOX):
    """Je z-Scheibe groesste zusammenhaengende Voxelflaeche (8er-Nachbarschaft) -> u_max (P95), v_min/v_max (P3/P97).
    Nicht belegt (NaN), wenn die groesste Flaeche < MIN_FLAECHE_VOX Voxel hat oder < KOMPAKT_ANTEIL der Scheibenvoxel enthaelt (Huelle zerfallen:
    verstreute Reste hinter unbekannten Verdeckern/Stoerern). Schmale, aber geschlossene Teile (Aufsatz, Figur) bleiben."""
    from scipy import ndimage
    n = len(zs); umax = np.full(n, np.nan); vmin = np.full(n, np.nan); vmax = np.full(n, np.nan); nvox = np.zeros(n, int); teile = [None] * n
    ix = np.round((V[:, 0] - V[:, 0].min()) / vox).astype(int); iy = np.round((V[:, 1] - V[:, 1].min()) / vox).astype(int)
    for i, z in enumerate(zs):
        s = voll & (np.abs(V[:, 2] - z) < vox / 2 + 1e-6); nvox[i] = s.sum()
        if s.sum() < MIN_FLAECHE_VOX: continue
        g = np.zeros((ix.max() + 1, iy.max() + 1), bool); g[ix[s], iy[s]] = True
        lab, nl = ndimage.label(g, structure=np.ones((3, 3)))
        gr = np.bincount(lab[ix[s], iy[s]]); k = int(np.argmax(gr[1:]) + 1) if nl else 0
        if not k or gr[k] < MIN_FLAECHE_VOX or gr[k] < KOMPAKT_ANTEIL * s.sum(): continue
        t = np.nonzero(s)[0][lab[ix[s], iy[s]] == k]; teile[i] = t
        umax[i] = np.percentile(U[t], 95); vmin[i] = np.percentile(Vv[t], 3); vmax[i] = np.percentile(Vv[t], 97)
    # Lagegrenze statt Fotokante: reicht die Scheibe bis an den Zonenrand, hat KEIN Foto sie begrenzt (Huelle = Zone) -> nicht belegt
    rand = ((ix < RAND_VOX) | (iy < RAND_VOX) | (ix > ix.max() - RAND_VOX) | (iy > iy.max() - RAND_VOX)) & (U > 0)   # Zonenseite hinter der Wandflucht zaehlt nicht
    grenze = np.array([t_ is not None and int(rand[t_].sum()) >= MIN_FLAECHE_VOX for t_ in teile])
    zonengrenze = [round(float(z), 3) for z, g in zip(zs, grenze) if g]
    umax[grenze] = vmin[grenze] = vmax[grenze] = np.nan
    scheiben_profil.zonengrenze = zonengrenze
    ok = np.isfinite(umax); idx = np.nonzero(ok)[0]
    for a_, b_ in zip(idx[:-1], idx[1:]):
        if 1 < b_ - a_ <= LUECKE_MAX + 1:
            for y in (umax, vmin, vmax): y[a_ + 1:b_] = np.interp(zs[a_ + 1:b_], [zs[a_], zs[b_]], [y[a_], y[b_]])
    return umax, vmin, vmax, nvox, teile


def schicht_polygone(z, umax, vmin, vmax, seg, o, n, t, dz, UV=None, teile=None):
    """Je Segment lineare Fits -> Umriss unten/oben (Rechteck im Wandrahmen: u von -EINBINDE bis u_max, v von v_min bis v_max) in Weltkoordinaten."""
    S = []
    for i0, i1 in seg:
        zz = z[i0:i1]; za, zb = zz[0] - dz / 2, zz[-1] + dz / 2

        def fit(y):
            if zb - za < SCHRAEG_MIN_M: q = float(np.median(y[i0:i1])); return q, q      # kurze Schicht: senkrecht (Schraege erst ab SCHRAEG_MIN_M belegt)
            p = np.polyfit(zz, y[i0:i1], 1); q = float(np.median(y[i0:i1]))
            r_lin = np.abs(np.polyval(p, zz) - y[i0:i1]).sum(); r_kon = np.abs(q - y[i0:i1]).sum()
            if r_lin > SCHRAEG_GEWINN * r_kon: return q, q                    # Schraege erklaert das Profil nicht klar besser: senkrecht
            return float(np.polyval(p, za)), float(np.polyval(p, zb))
        (ua, ub), (va0, vb0), (va1, vb1) = fit(umax), fit(vmin), fit(vmax)

        def rect(u, v0, v1, zq):
            return [[float(x), float(y)] for x, y, _ in (o + np.outer([-EINBINDE_M, -EINBINDE_M, u, u], n) + np.outer([v0, v1, v1, v0], t))[:, :3]]
        form, un, ob = "kasten", rect(ua, va0, va1, za), rect(ub, vb0, vb1, zb)
        if UV is not None and teile is not None:          # Grundrissform: konvexe Huelle der Schicht vs. Rechteck (rund/abgeschraegt -> Huelle)
            idx = np.concatenate([teile[i] for i in range(i0, i1) if teile[i] is not None]) if any(teile[i] is not None for i in range(i0, i1)) else None
            if idx is not None and len(idx) >= 8:
                from scipy.spatial import ConvexHull
                q = UV[idx]; ulo, uhi = np.percentile(q[:, 0], [0, 97]); vlo, vhi = np.percentile(q[:, 1], [3, 97])
                q = q[(q[:, 0] <= uhi) & (q[:, 1] >= vlo) & (q[:, 1] <= vhi)]
                try:
                    q0 = UV[idx]; q0 = q0[q0[:, 0] >= 0]                            # Formvergleich ab Wandflucht, ungekappt (Teil ist schon zusammenhaengend)
                    fl = ConvexHull(np.r_[q0, [[0.0, q0[:, 1].min()], [0.0, q0[:, 1].max()]]]).volume; fr = np.ptp(q0[:, 1]) * q0[:, 0].max()
                    q = np.r_[q, [[-EINBINDE_M, vlo], [-EINBINDE_M, vhi]]]          # Umriss an der Wand angeschlossen (Einbindung)
                    h = ConvexHull(q)
                    if fr > 0 and fl / fr < RUND_ANTEIL:
                        P = q[h.vertices]; P = (o + np.outer(P[:, 0], n) + np.outer(P[:, 1], t))[:, :2]
                        form = "huelle"; un = ob = [[float(x), float(y)] for x, y in P]
                except Exception:
                    pass
        S.append(dict(z=[round(float(za), 3), round(float(zb), 3)], unten=un, oben=ob, form=form,
                      u=[round(ua, 3), round(ub, 3)], v_unten=[round(va0, 3), round(va1, 3)], v_oben=[round(vb0, 3), round(vb1, 3)]))
    # abgesetzte kurze Reste: zusammenhaengende Laeufe von Schichten (Luecke <= LUECKE_MAX Scheiben) mit Gesamthoehe < SCHRAEG_MIN_M = zerfallene Huelle, nicht bauen
    laeufe = []
    for s_ in S:
        if laeufe and s_["z"][0] - laeufe[-1][-1]["z"][1] <= (LUECKE_MAX + 0.5) * dz: laeufe[-1].append(s_)
        else: laeufe.append([s_])
    behalten = []
    for l_ in laeufe:
        if l_[-1]["z"][1] - l_[0]["z"][0] >= SCHRAEG_MIN_M: behalten += l_
        else: print("REST z %.2f..%.2f nicht gebaut (abgesetzt, < %.2f m)" % (l_[0]["z"][0], l_[-1]["z"][1], SCHRAEG_MIN_M))
    S = behalten
    return S


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stl", required=True); ap.add_argument("--zone", required=True); ap.add_argument("--name", required=True)
    ap.add_argument("--kdir", required=True); ap.add_argument("--fotos", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--masken", default="/media/oem/scan/rc-park_tmp/stoermaske/schwabentor-1122/roh"); ap.add_argument("--massstab", type=float, default=87.0)
    ap.add_argument("--kameras", help="feste Kameraliste (Komma), sonst automatisch")
    ap.add_argument("--huelle", help="gespeicherte <name>_hull.npz: nur Profil/Schichten neu (ohne SAM)")
    ap.add_argument("--ersetzt", default="", help="Pick-Koerper (Namen, Komma), die dieser Koerper bei VORKOERPER_AUTO=1 ersetzt")
    ap.add_argument("--annahme", action="append", default=[], help="zusaetzliche benannte ANNAHME (mehrfach)")
    a = ap.parse_args(argv)
    import trimesh, torch
    from vorkoerper_wolke import kameras_laden, erster_treffer, projizieren
    from vorkoerper_finden import strahlen
    os.makedirs(a.aus, exist_ok=True)
    zb = np.array([float(v) for v in a.zone.split(",")]).reshape(2, 3); lo, hi = zb
    mesh = trimesh.load(a.stl, force="mesh"); mesh.apply_scale(a.massstab / 1000.0)
    mitte = (lo + hi) / 2
    # Wandrahmen: naechste Modellflaeche zur Zonenmitte (Hoehe Mitte)
    cp, dist, fi = trimesh.proximity.closest_point(mesh, mitte[None]); nw = mesh.face_normals[fi[0]].copy(); nw[2] = 0; nw /= np.linalg.norm(nw)
    o = cp[0].copy(); o[2] = 0.0; tw = np.array([-nw[1], nw[0], 0.0]); nw3 = np.r_[nw[:2], 0.0]
    print("WAND Punkt %s Normale %s (Abstand Zonenmitte %.2f m)" % (o.round(2).tolist(), nw3.round(3).tolist(), dist[0]))
    def _huelle():
        kams = kameras_laden(a.kdir, a.fotos)
        achse = np.array([[mitte[0], mitte[1], z] for z in np.linspace(lo[2] + 0.1 * (hi[2] - lo[2]), hi[2] - 0.05 * (hi[2] - lo[2]), 6)])
        kand = []; ecken0 = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        for nr, (K, b) in kams.items():
            if a.kameras and nr not in a.kameras.split(","): continue
            R, _ = cv2.Rodrigues(np.array(K["rvec"], float)); c = -R.T @ np.array(K["t"], float); d = np.linalg.norm(c - mitte)
            if d > KAM_DIST: continue
            uv, zc = projizieren(K, achse); inb = (zc > 0) & (uv[:, 0] >= 0) & (uv[:, 0] < 2 * K["cx"]) & (uv[:, 1] >= 0) & (uv[:, 1] < 2 * K["cy"])
            if inb.sum() < 3: continue
            t, _, _, L = erster_treffer(mesh, c, achse)
            if ((t > L - SICHT_TOL) & inb).sum() < 3: continue
            st = stoer_in_zone(os.path.join(a.masken, nr + ".png"), K, ecken0) if STOER_WAHL else 0.0
            kand.append((int(st / STOER_STUFE) * 1000.0 + d, nr, math.degrees(math.atan2(c[1] - mitte[1], c[0] - mitte[0])), c, d, st))
        wahl = richtungs_wahl(kand)
        print("KAMERAS %d Kandidaten, gewaehlt %d: %s" % (len(kand), len(wahl), ", ".join("%s(az %.0f st %.2f)" % (w[1][-14:], w[2], w[5]) for w in wahl)))
        from transformers import SamModel, SamProcessor
        from PIL import Image
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        model = SamModel.from_pretrained("facebook/sam-vit-base").to(dev).eval(); proc = SamProcessor.from_pretrained("facebook/sam-vit-base")
        ecken = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        # Minus-Punkte: Ring knapp ausserhalb der Zone (0,35 m) auf drei Hoehen
        ring = []
        for z in np.linspace(lo[2] + 0.2, hi[2] - 0.2, 3):
            for s in np.linspace(0, 1, 9)[:-1]:
                ring += [[lo[0] - 0.35 + s * (hi[0] - lo[0] + 0.7), lo[1] - 0.35, z], [lo[0] - 0.35 + s * (hi[0] - lo[0] + 0.7), hi[1] + 0.35, z],
                         [lo[0] - 0.35, lo[1] - 0.35 + s * (hi[1] - lo[1] + 0.7), z], [hi[0] + 0.35, lo[1] - 0.35 + s * (hi[1] - lo[1] + 0.7), z]]
        ring += [[x, y, max(lo[2], 0) + 0.05] for x in np.linspace(lo[0] - 0.6, lo[0] - 0.2, 2) for y in np.linspace(lo[1], hi[1], 3)]
        ring = np.array(ring)
        gx = np.arange(lo[0] + VOX / 2, hi[0], VOX); gy = np.arange(lo[1] + VOX / 2, hi[1], VOX); gz = np.arange(lo[2] + VOX / 2, hi[2], VOX)
        V = np.stack(np.meshgrid(gx, gy, gz, indexing="ij"), -1).reshape(-1, 3)
        n_in = np.zeros(len(V), np.int16); n_veto = np.zeros(len(V), np.int16); richt = np.zeros((len(V), 12), bool)
        kacheln = []; benutzt = []
        for _, nr, az, c, d, _ in wahl:
            K, bild = kams[nr]; im = cv2.imread(bild)
            H0, W0 = im.shape[:2]; s0 = W0 / (2.0 * K["cx"]); f = LANG_PX / max(H0, W0)
            sm = cv2.resize(im, (int(W0 * f), int(H0 * f)), interpolation=cv2.INTER_AREA); H, W = sm.shape[:2]; sk = f * s0

            def pix(X):
                uv, zc = projizieren(K, X.reshape(-1, 3)); return uv * sk - 0.5, zc
            ue, ze = pix(ecken)
            if np.any(ze <= 0): continue
            hull = cv2.convexHull(ue.astype(np.float32)); zmask = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(zmask, hull.astype(np.int32), 1)
            x0, y0 = np.clip(ue.min(0), 0, [W - 1, H - 1]); x1, y1 = np.clip(ue.max(0), 0, [W - 1, H - 1])
            if (x1 - x0) < 20 or (y1 - y0) < 20: continue
            ua, za_ = pix(achse); tt, _, _, LL = erster_treffer(mesh, c, achse)
            plus = [p for p, z_, t_, l_ in zip(ua, za_, tt, LL) if z_ > 0 and 0 <= p[0] < W and 0 <= p[1] < H and t_ > l_ - SICHT_TOL]
            ur, zr = pix(ring)
            minus = [p for p, z_ in zip(ur, zr) if z_ > 0 and 2 <= p[0] < W - 2 and 2 <= p[1] < H - 2 and cv2.pointPolygonTest(hull, (float(p[0]), float(p[1])), True) < -6]
            pts = [[[float(p[0]), float(p[1])] for p in plus + minus]]; lab = [[1] * len(plus) + [0] * len(minus)]
            pil = Image.fromarray(cv2.cvtColor(sm, cv2.COLOR_BGR2RGB))
            inp = proc(images=pil, input_boxes=[[[float(x0), float(y0), float(x1), float(y1)]]], input_points=[pts], input_labels=[lab], return_tensors="pt").to(dev)
            with torch.no_grad():
                out = model(**inp, multimask_output=True)
            ms = proc.image_processor.post_process_masks(out.pred_masks.cpu(), inp["original_sizes"].cpu(), inp["reshaped_input_sizes"].cpu())[0][0].numpy()
            sc = out.iou_scores.cpu().numpy()[0, 0]
            # Maskenwahl: von den drei SAM-Ebenen (Teil/Objekt/Ganzes) die KLEINSTE, die die Plus-Punkte enthaelt und iou >= IOU_MIN hat
            # (die groesste schliesst sonst gleichfarbige Wandquader mit ein; beobachtet 18.12. an 5 von 14 Fotos)
            def _plus_anteil(m_):
                return np.mean([m_[int(np.clip(p[1], 0, H - 1)), int(np.clip(p[0], 0, W - 1))] for p in plus]) if plus else 0.0
            kand_m = [(int((ms[j] & (zmask > 0)).sum()), j) for j in range(len(sc)) if sc[j] >= IOU_MIN and _plus_anteil(ms[j]) >= PLUS_ANTEIL]
            k = min(kand_m)[1] if kand_m else int(np.argmax(sc)); mk = ms[k] & (zmask > 0)
            if mk.sum() > ZONE_VOLL * zmask.sum(): mk = None          # Maske fuellt die ganze Zone: kein Umriss (Wand mitgenommen) -> Foto ohne Stimme
            # Stoerer + Modell davor
            stoer = np.zeros((H, W), bool); mp = os.path.join(a.masken, nr + ".png")
            if os.path.exists(mp):
                r = cv2.imread(mp, cv2.IMREAD_GRAYSCALE)
                if r is not None: stoer = cv2.resize(r, (W, H), interpolation=cv2.INTER_NEAREST) == 0
            if STOER_RAND_PX > 0 and stoer.any():     # Rand um Stoerer (Fahrrad vor der Kante): SAM-Umriss dort unsicher -> keine Stimme
                stoer = cv2.dilate(stoer.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * STOER_RAND_PX + 1,) * 2)) > 0
            uv, zc = pix(V); iu = np.round(uv[:, 0]).astype(int); iv = np.round(uv[:, 1]).astype(int)
            inb = (zc > 0) & (iu >= 0) & (iu < W) & (iv >= 0) & (iv < H); iu = np.clip(iu, 0, W - 1); iv = np.clip(iv, 0, H - 1)
            # Modelltiefe nur auf den Zonenpixeln rendern
            yy, xx = np.nonzero(zmask); tiefe = np.full((H, W), np.inf, np.float32)
            cc, dd = strahlen(K, (np.c_[xx, yy] + 0.5) / sk)
            loc, ri, _ = mesh.ray.intersects_location(np.tile(cc, (len(dd), 1)), dd, multiple_hits=False)
            tiefe[yy[ri], xx[ri]] = np.linalg.norm(loc - cc, axis=1)
            dv = np.linalg.norm(V - c, axis=1); verdeckt = tiefe[iv, iu] < dv - SICHT_TOL
            gilt = inb & ~stoer[iv, iu] & ~verdeckt
            if mk is None:
                print("FOTO %s az %4.0f: Maske fuellt die Zone (> %.0f %%) - keine Stimme" % (nr[-28:], az, 100 * ZONE_VOLL)); continue
            drin = mk[iv, iu]
            n_in += (gilt & drin); n_veto += (gilt & ~drin); richt[gilt & drin, int((az % 360) // RICHTUNG_GRAD)] = True
            benutzt.append(dict(foto=nr, az=round(az, 1), dist=round(d, 2), iou=round(float(sc[k]), 3), plus=len(plus), minus=len(minus),
                                masken_px=int(mk.sum()), zone_px=int(zmask.sum()), stoer_anteil=round(float(stoer[zmask > 0].mean()), 3)))
            print("FOTO %s az %4.0f d %.1f iou %.2f plus %d minus %d Maske %.2f der Zone, Stoerer %.2f" % (nr[-28:], az, d, sc[k], len(plus), len(minus),
                  mk.sum() / max(zmask.sum(), 1), benutzt[-1]["stoer_anteil"]), flush=True)
            # Kachel
            vis = sm.copy(); ov = vis.copy(); ov[mk] = (0, 0, 255); vis = cv2.addWeighted(vis, 0.6, ov, 0.4, 0)
            vis[stoer & (zmask > 0)] = (vis[stoer & (zmask > 0)] * 0.4).astype(np.uint8)
            cv2.polylines(vis, [hull.astype(np.int32)], True, (0, 255, 255), 2)
            for p in plus: cv2.circle(vis, (int(p[0]), int(p[1])), 5, (0, 255, 0), -1)
            for p in minus: cv2.circle(vis, (int(p[0]), int(p[1])), 4, (255, 0, 0), -1)
            m_ = 40; cx0, cy0 = int(max(x0 - m_, 0)), int(max(y0 - m_, 0)); cx1, cy1 = int(min(x1 + m_, W)), int(min(y1 + m_, H))
            kach = vis[cy0:cy1, cx0:cx1]; s_ = 420 / kach.shape[0]; kach = cv2.resize(kach, (max(1, int(kach.shape[1] * s_)), 420))
            cv2.putText(kach, "%s az%.0f" % (nr[-16:], az), (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
            kacheln.append(kach)
        if kacheln:
            zeilen = []; rw = 1800; cur = []; w_ = 0
            for kk in kacheln:
                if w_ + kk.shape[1] > rw and cur: zeilen.append(cur); cur = []; w_ = 0
                cur.append(kk); w_ += kk.shape[1]
            zeilen.append(cur)
            cv2.imwrite(os.path.join(a.aus, a.name + "_masken.jpg"), np.vstack([np.hstack(z + [np.zeros((420, rw - sum(k.shape[1] for k in z), 3), np.uint8)]) for z in zeilen]),
                        [cv2.IMWRITE_JPEG_QUALITY, 80])
        nrich = richt.sum(1)
        voll = huelle_regel(n_in, n_veto, nrich)
        np.savez_compressed(os.path.join(a.aus, a.name + "_hull.npz"), V=V.astype(np.float32), n_in=n_in, n_veto=n_veto, nrich=nrich.astype(np.int8), voll=voll)
        return V, voll, benutzt
    gz = np.arange(lo[2] + VOX / 2, hi[2], VOX)
    if a.huelle:                                     # Profilstufe erneut auf gespeicherter Huelle (ohne SAM)
        h_ = np.load(a.huelle); V, voll = h_["V"].astype(float), huelle_regel(h_["n_in"], h_["n_veto"], h_["nrich"])
        alt = os.path.join(os.path.dirname(a.huelle), a.name + ".json"); benutzt = json.load(open(alt))["fotos"] if os.path.exists(alt) else []
    else:
        V, voll, benutzt = _huelle()
    # Profil im Wandrahmen
    U = (V - o) @ nw3; Vv = (V - o) @ tw
    zs = gz; umax = np.full(len(zs), np.nan); vmin = np.full(len(zs), np.nan); vmax = np.full(len(zs), np.nan); nvox = np.zeros(len(zs), int)
    umax, vmin, vmax, nvox, teile = scheiben_profil(V, voll, U, Vv, zs)
    seg = schichten_aus_profil(zs, umax, vmin, vmax)
    S = schicht_polygone(zs, umax, vmin, vmax, seg, o, nw3, tw, VOX, UV=np.c_[U, Vv], teile=teile)
    fotos = sorted({b["foto"] for b in benutzt}); richtungen = sorted({int((b["az"] % 360) // RICHTUNG_GRAD) for b in benutzt})
    erg = dict(werkzeug="tools/vorkoerper_gestalt.py", zone=dict(min=lo.tolist(), max=hi.tolist()), stl=a.stl, wand=dict(punkt=o.tolist(), normale=nw3.tolist()),
               fotos=benutzt, profil=dict(z=zs.round(3).tolist(), u_max=np.round(umax, 3).tolist(), v_min=np.round(vmin, 3).tolist(), v_max=np.round(vmax, 3).tolist(), voxel=nvox.tolist()),
               zonengrenze_z=getattr(scheiben_profil, "zonengrenze", []),
               nicht_belegt_z=[round(float(z), 2) for z, u in zip(zs, umax) if not np.isfinite(u)],
               koerper=[dict(name=a.name, formklasse="profilkoerper_an_wand", grundriss=S[0]["unten"] if S else [], z=[S[0]["z"][0], S[-1]["z"][1]] if S else [0, 0],
                             schichten=S, masse=dict(ausladung_m=round(max(max(x["u"]) for x in S), 3) if S else 0.0),
                             gestalt_quelle=dict(id="vorkoerper_gestalt:" + a.name, art="foto", werkzeug="vorkoerper_gestalt", n_fotos=len(fotos), fotos=fotos,
                                                 richtungen=len(richtungen)),
                             ersetzt=[x.strip() for x in a.ersetzt.split(",") if x.strip()],
                             annahmen=["ANNAHME: Rueckseite nicht gemessen - Koerper reicht bis -%.2f m hinter die Wandflucht (Einbindung)" % EINBINDE_M]
                                      + (["Unter z %.2f nicht belegt (Huelle zerfallen/am Zonenrand) - bei VORKOERPER_AUTO=1 bleibt dort der Pick-Rest (ANNAHME)" % S[0]["z"][0]]
                                         if S and S[0]["z"][0] > lo[2] + 0.1 else []) + list(a.annahme))] if S else [],
               schwellen=dict(VOX=VOX, VETO_MAX=VETO_MAX, MIN_FOTOS=MIN_FOTOS, MIN_RICHTUNGEN=MIN_RICHTUNGEN, MIN_SCHICHT_M=MIN_SCHICHT_M, STRAFE_FAKTOR=STRAFE_FAKTOR))
    json.dump(erg, open(os.path.join(a.aus, a.name + ".json"), "w"), indent=1)
    print("HUELLE %d Voxel (%.3f m3), Schichten %d" % (int(voll.sum()), voll.sum() * VOX ** 3, len(S)))
    for s in S: print("SCHICHT z %.2f..%.2f %s u %.2f->%.2f v %s->%s" % (s["z"][0], s["z"][1], s["form"], s["u"][0], s["u"][1], s["v_unten"], s["v_oben"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
