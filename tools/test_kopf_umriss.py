#!/usr/bin/env python3
"""test_kopf_umriss.py - Kopf-Ausladung aus Umriss + Seitenflaeche + Schlagschatten je Foto (06.12.2026), < 10 s, nur CPU.

Aufruf: tools/py tools/test_kopf_umriss.py   (rc 0 = gruen, rc 1 = Fehler)
Befund: Fleck auto12051442#1, Konsolen neben den Uhren. Sued (f01): Kopf-Parallaxe nicht messbar (je Aufnahmesitzung 1 Standpunkt), Uebernahme der Nord-Form
vom Nutzer verworfen ('jede Seite fuer sich'). Nord (f00): Ring-Parallaxe 0,19/0,25, Silhouette ohne Sonne ~0,40. ANNAHME 'der dunkle Fleck wandert nur halb':
Fleck = feste Wandflaeche des Kopfes + dunkle Seitenflaeche + verschobene Stirn -> seine Mitte wandert d*a/2.
Messung (generisch, linien_bauteile.kopf_umriss): je Einzelortho dunkler Umriss (Kopf + Seitenflaeche + Schlagschatten) unter q * Wandhelligkeit;
Breite = b0 + d * E_u, Hoehe = h0 + d * E_z, E = Spannweite von {0, Blick a, -Sonne k} (a = (p - C)/C_w, k = v_wand / v_normal, Sonnenrichtung aus
Aufnahmezeit + Lage). Ausgleich je Schwelle q im Band 0,45..0,85; Wert nur bei stabilem Plateau (Spanne < Druckmass), >= 3 Standpunkte mit
unterschiedlicher Ausdehnung. Proben: (1) Kopf 0,30 mit Sonne/Schatten -> d 0,30; (2) flaches Loch (dunkle Oeffnung in der Wand) -> d ~ 0, kein Kopf;
(3) Schatten so hell, dass er nur bei manchen Schwellen zaehlt -> Plateau instabil -> kein Wert; (4) < 3 Ausdehnungen -> kein Wert;
(5) ANNAHME 'Fleck wandert halb' synthetisch geprueft: ausladung_parallaxe auf demselben Kopf (dunkle Seitenflaeche) UNTERSCHAETZT (0,30 -> 0,05; nicht
genau halb, haengt am Vorlagenfenster); (6) kopf_tiefe_entscheiden: Parallaxe zwischen 0 und Umriss = Ursache belegt -> Umriss; sonst Befund, kein Bau.
"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import cv2
import linien_bauteile as L
F_ = 0


def pruef(ok, t):
    global F_; print(("  ok     " if ok else "  FEHLER ") + t); F_ += not ok


c = 0.01; rast = (0.0, 12.0, c); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0])     # Wand y = 0, Kameras bei y < 0 (C_w = -C_y)
BOX = (5.85, 6.20, 6.00, 6.50)                                                            # Kopf-Stirn (u0, u1, z0, z1), 0,35 x 0,50


def px(u, z): return int(round((u - rast[0]) / c)), int(round((rast[1] - z) / c))


def ortho(C, d, k=None, loch=False, schatten_grau=0.6, rng=None, verlauf=False):
    """Einzelortho auf der Wandebene: Putz 200; Kopf (Stirn BOX, d vor der Wand) dunkel 40 inkl. Seitenflaechen (Huelle Fuss..Stirn);
    Schlagschatten (Huelle Fuss..Fuss - d*k) grau; loch: dunkle Oeffnung IN der Wand (bewegt sich nicht)."""
    g = np.full((1200, 1200), 200.0, np.float32)
    u0, u1, z0, z1 = BOX; pu, pz = 0.5 * (u0 + u1), 0.5 * (z0 + z1); Cw = float(-C[1])
    a = np.array([(pu - C[0]) / Cw, (pz - C[2]) / Cw])
    if loch:
        j0, i0 = px(u0, z1); j1, i1 = px(u1, z0); g[i0:i1, j0:j1] = 40
    else:
        if k is not None:                                                 # Schatten des Kopfes auf der Wand: Fuss .. Fuss - d*k
            su, sz = -d * k[0], -d * k[1]
            j0, i0 = px(min(u0, u0 + su), max(z1, z1 + sz)); j1, i1 = px(max(u1, u1 + su), min(z0, z0 + sz)); g[i0:i1, j0:j1] = 200 * schatten_grau
            if verlauf:                                                   # Halbschatten: Schatten hellt nach aussen von 0,4 auf 1,0 der Wand auf (jede Schwelle sieht ihn anders lang)
                jj, ii = np.meshgrid(np.arange(j0, j1), np.arange(i0, i1)); t = np.hypot((jj - j0) / max(j1 - j0, 1), (ii - i0) / max(i1 - i0, 1)) / np.sqrt(2)
                g[i0:i1, j0:j1] = 200 * (0.4 + 0.6 * t)
        fu, fz = d * a[0], d * a[1]                                       # Stirn verschoben um d*a (Punkt d vor der Ortho-Flaeche)
        j0, i0 = px(min(u0, u0 + fu), max(z1, z1 + fz)); j1, i1 = px(max(u1, u1 + fu), min(z0, z0 + fz)); g[i0:i1, j0:j1] = 40
        j0, i0 = px(u0 + fu, z1 + fz); j1, i1 = px(u1 + fu, z0 + fz); g[i0 + 8:i0 + 14, j0 + 5:j1 - 5] = 90     # Stirn-Merkmal (Augen)
    rng = rng or np.random.default_rng(1); g = g + rng.normal(0, 2.0, g.shape).astype(np.float32)
    cv2.circle(g, (300, 200), 60, 120, 6)                                  # Wandstruktur fern vom Kopf
    return np.clip(g, 1, 255).astype(np.uint8)


KAMS = [np.array(x) for x in ((6.0, -30.0, 0.0), (2.0, -25.0, -8.0), (11.0, -28.0, -4.0), (8.0, -14.0, -12.0), (4.5, -40.0, 3.0))]
SONNEN = [np.array(v) / np.linalg.norm(v) for v in ((0.3, -0.6, 0.7), (-0.5, -0.5, 0.6), (0.1, -0.8, 0.5), (0.6, -0.4, 0.8), (-0.2, -0.7, 0.4))]   # zur Sonne (v_y < 0 = vor der Wand)


def szene(d, loch=False, schatten_grau=0.6, kams=KAMS, verlauf=False, grau_je=None):
    fotos = []; sonne = {}
    for i, C in enumerate(kams):
        v = SONNEN[i % len(SONNEN)]; vn = float(v @ np.array([0.0, -1.0, 0.0])); k = np.array([v[0] / vn, v[2] / vn])
        nm = f"k{i}"; g = ortho(C, d, k=k, loch=loch, schatten_grau=(grau_je or {}).get(i, schatten_grau), rng=np.random.default_rng(i), verlauf=verlauf)
        fotos.append((nm, g, C)); sonne[nm] = dict(v=v, licht="sonne", zeit_quelle="test")
    return fotos, sonne


def main():
    dmin = 0.0696
    f, s = szene(0.30)
    U = L.kopf_umriss(f, rast, Fw, 0.0, BOX, s, dmin)
    pruef(U is not None and U.get("d") is not None and abs(U["d"] - 0.30) <= 0.04,
          f"ROT-FALL Kopf 0,30 vor der Wand, Sonne + Schlagschatten, 5 Fotos -> Umriss-Ausladung 0,30: {U and {k: U.get(k) for k in ('d', 'streuung', 'fotos', 'plateau', 'grund')}}")
    pruef(U is not None and len(U.get("je_foto") or []) == 5, f"Log je Foto (5 Eintraege): {U and len(U.get('je_foto') or [])}")
    f0, s0 = szene(0.30, loch=True)
    U0 = L.kopf_umriss(f0, rast, Fw, 0.0, BOX, s0, dmin)
    pruef(U0 is not None and U0.get("d") is not None and abs(U0["d"]) <= 0.04, f"Gegenprobe flaches Loch -> d ~ 0 (kein Kopf): {U0 and {k: U0.get(k) for k in ('d', 'streuung', 'grund')}}")
    pruef(not L.umriss_belegt(U0, dmin), "flaches Loch: umriss_belegt False")
    fi, si = szene(0.30, verlauf=True)                                     # Halbschatten-Verlauf: je Schwelle gilt die Lesart mit/ohne Schatten mit kleinerem Rest
    Ui = L.kopf_umriss(fi, rast, Fw, 0.0, BOX, si, dmin)
    pruef(Ui is not None and (Ui.get("d") is None or abs(Ui["d"] - 0.30) <= 0.04),
          f"Halbschatten-Verlauf: kein falscher Wert (Lesart ohne/mit Schatten je Schwelle): {Ui and {k: Ui.get(k) for k in ('d', 'plateau', 'lesart', 'grund')}}")
    pruef(U is not None and U.get("box") is not None and max(abs(x - y) for x, y in zip(U["box"], BOX)) <= 0.03,
          f"Kopf-Lage aus dem Umriss (Raender minus Blick-/Schattenanteil) = Fuss an der Wand {BOX}, nicht der Umriss mit Schatten: {U and U.get('box')}")
    # 07.12.2026 Sued rechts (f01 ov_0044): EIN Foto mit langem HELLGRAUEM Schatten (0,68 der Wand), die anderen dunkel (0,45) -> bei q < 0,68 fehlt dort der Schatten
    grau = {i: 0.45 for i in range(5)}; ilang = int(np.argmax([np.hypot(*(v[[0, 2]] / -v[1])) for v in SONNEN])); grau[ilang] = 0.68
    fh, sh = szene(0.30, grau_je=grau)
    Uh = L.kopf_umriss(fh, rast, Fw, 0.0, BOX, sh, dmin)
    pruef(Uh.get("d") is not None and abs(Uh["d"] - 0.30) <= 0.04,
          f"ROT-FALL heller Schatten in einem Foto (k{ilang} 0,68): Schwellen ohne vollstaendige Schattenflaeche zaehlen dort nicht -> 0,30: {Uh.get('d')} {Uh.get('plateau')} {Uh.get('grund')}")
    pruef(any(j.get("schatten_unvollstaendig") for j in Uh.get("je_foto") or []), f"Log nennt die Schwellen mit unvollstaendigem Schatten: {[(j['foto'], j.get('schatten_unvollstaendig')) for j in Uh.get('je_foto') or []]}")
    pruef(not L.schatten_unvollstaendig((0.3, 0.5, 1.0, 1.3, 2.0, 2.5), (0.6, 1.0, 0.85, 1.45, 1.75, 2.75), (-0.5, 1.0), dmin),
          "Gegenprobe: Umriss waechst auf ALLEN Seiten (Nachbarstruktur) -> kein Schatteneffekt, Foto bleibt")
    Q = L.UMRISS_Q; dz = {q: (0.10 if i % 2 else 0.30) for i, q in enumerate(Q)}
    pruef(len(L.umriss_plateau(dz, Q, dmin)) < L.UMRISS_PLATEAU_N, f"Gegenprobe Schwelle instabil (d springt 0,10/0,30 je Schwelle) -> kein Plateau: {L.umriss_plateau(dz, Q, dmin)}")
    fz, sz_ = szene(0.30)
    alt_ = L.umriss_im_foto
    def zwei(g, rast_, box, q, **kw):                                      # Umriss ab q >= 0,7 um 0,3 m breiter (z. B. dunkle Nachbarfuge): zwei Plateaus, verschiedenes d
        m = alt_(g, rast_, box, q, **kw)
        return m if m is None or q < 0.7 else (m[0] * 2.0, m[1] * 2.0)
    L.umriss_im_foto = zwei
    try: Uz = L.kopf_umriss(fz, rast, Fw, 0.0, BOX, sz_, dmin)
    finally: L.umriss_im_foto = alt_
    pruef(Uz.get("d") is None and "zwei Plateaus" in Uz.get("grund", ""), f"Gegenprobe zwei Plateaus mit verschiedenem d -> kein Wert: {Uz.get('d')} {Uz.get('grund')}")
    dz2 = {q: 0.10 + 0.04 * i for i, q in enumerate(Q)}
    pruef(len(L.umriss_plateau(dz2, Q, dmin)) < L.UMRISS_PLATEAU_N, f"Gegenprobe Schwelle driftet (+0,04 je Schwelle) -> kein Plateau: {L.umriss_plateau(dz2, Q, dmin)}")
    fs = [(n, g, C) for n, g, C in szene(0.30)[0]]; ss = dict(szene(0.30)[1])

    pruef(L.kopf_umriss(fs, rast, Fw, 0.0, BOX, ss, dmin, schwellen=(0.45, 0.85))["d"] is None, "Gegenprobe nur 2 Schwellen (< Plateau-Mindestlaenge) -> kein Wert")
    f2, s2 = szene(0.30, kams=[KAMS[0], KAMS[0] + np.array([0.3, 0, 0]), KAMS[0] + np.array([0.0, 0.0, 0.3])])
    for i, nm in enumerate(s2): s2[nm]["v"] = SONNEN[0]
    U2 = L.kopf_umriss([(n, ortho(C, 0.30, k=np.array([SONNEN[0][0], SONNEN[0][2]]) / float(-SONNEN[0][1])), C) for n, g, C in f2], rast, Fw, 0.0, BOX, s2, dmin)
    pruef(U2 is None or U2.get("d") is None, f"Gegenprobe < 3 unterschiedliche Ausdehnungen -> kein Wert: {U2 and {k: U2.get(k) for k in ('d', 'grund')}}")
    # (5) ANNAHME 'Fleck wandert halb': Parallaxe der Vorlagensuche auf demselben Kopf (ohne Schatten, dunkle Seitenflaeche)
    fp = [(f"p{i}", ortho(C, 0.30), C) for i, C in enumerate(KAMS)]
    P = L.ausladung_parallaxe(fp, rast, Fw, 0.0, (BOX[0], BOX[1], BOX[2], BOX[3]))
    pruef(P is not None and 0.0 <= P["d"] <= 0.75 * 0.30, f"ANNAHME geprueft: Fleck-Parallaxe UNTERSCHAETZT bei dunkler Seitenflaeche (0 <= P < 0,75 d; nicht genau halb): {P and {k: P.get(k) for k in ('d', 'streuung', 'fotos')}}")
    # (6) Entscheid Parallaxe gegen Umriss
    Uok = dict(d=0.40, streuung=0.03, fotos=5)
    e1 = L.kopf_tiefe_entscheiden(dict(d=0.21, streuung=0.04, fotos=8), Uok, dmin)
    pruef(e1 is not None and e1.get("quelle") == "umriss" and abs(e1["d"] - 0.40) < 1e-6 and "zu kurz" in e1.get("grund", ""),
          f"Parallaxe 0,21 zwischen 0 und Umriss -> Ursache belegt, Umriss 0,40 gilt: {e1}")
    e2 = L.kopf_tiefe_entscheiden(dict(d=-0.30, streuung=0.04, fotos=8), Uok, dmin)
    pruef(e2 is not None and e2.get("d") is None and "uneinig" in e2.get("befund", ""), f"Parallaxe -0,30 gegen Umriss 0,40 -> Befund, kein Bau: {e2}")
    e3 = L.kopf_tiefe_entscheiden(None, Uok, dmin)
    pruef(e3 is not None and e3.get("quelle") == "umriss" and abs(e3["d"] - 0.40) < 1e-6, f"nur Umriss -> Umriss: {e3}")
    e4 = L.kopf_tiefe_entscheiden(dict(d=0.25, streuung=0.03, fotos=6), None, dmin)
    pruef(e4 is not None and e4.get("quelle") == "parallaxe" and abs(e4["d"] - 0.25) < 1e-6, f"nur Parallaxe -> Parallaxe: {e4}")
    print(f"test_kopf_umriss: {F_} Fehler"); return 1 if F_ else 0


if __name__ == "__main__":
    sys.exit(main())
