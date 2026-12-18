#!/usr/bin/env python3
"""oeffnung_bauart.py - BAUART-BAUSTEIN "Oeffnung im Steingewaende" nach dem V3-Rezept (30.11.2026, Wandzonen-Runde; Skill v3-rezept, Kettenstufe 'bauplan'
nach loch_gewaende/schlitze_wandbild). QUELLE DER GESTALT = Fotokanten/Fotofarbe der EINZELFOTO-ORTHOS (fassade_fein ortho_<id>_einzeln, 1 cm), Mehrheit >= 3 Fotos.
Wolke/LoD2/DOM1/V3-Werte werden NICHT gelesen.
Verwandt: tools/loch_gewaende.py (loch_messen/wandfarbe je Einzelfoto wiederverwendet), tools/schlitze_wandbild.py (liefert die Eintraege), tools/bauteile.py fenster_aus_json (baut die Steine).

Warum (dreiervergleich 30.11., /media/oem/rcdaten/tmp/turm_vektor_1130/dv3): V3 gewinnt fenster_f01 (+0,37), fenster_f03/_2 (+0,14/+0,27) klar. Handmodell:
Rundbogen-Prisma als Loch + STEINGEWAENDE aus dem Fassadenbild (Quader mit Fugen, steine_aus_foto). Kette: f01 = Rechteck aus schlitze_wandbild (Form nie
gemessen, loch_gewaende uebersprang den Eintrag), f03 = EIN Gewaende-Polygon aus dem fusionierten Wandbild (keine Fugen, Umriss aus einem Bild).
Baustein (generisch, keine Objektwerte):
  1. LOCH + GEWAENDE JE FOTO: loch_gewaende.loch_messen (wiederverwendet, nichts dupliziert) auf JEDEM Einzelfoto-Ortho der Fassade, das die Zone deckt
     (Belegung >= BELEG_MIN) und von tools/fotowahl.py gewaehlt ist (seit 03.12.2026; vorher Laplace-Varianz >= SCHAERFE_REL x bestes Foto). -> je Foto Loch-Maske, Gewaende-Maske, Bogenform.
  2. MEHRHEIT: Zelle ist Loch/Gewaende, wenn >= max(MIN_FOTOS, Haelfte) der Fotos zustimmen (Mehrheit statt Median ueber alle; CLAUDE.md >= 3 Fotos).
     Bogenform = Mehrheit der Formfamilien je Foto (rund/stich/gerade); Masse = Median der Fotos dieser Familie, Streuung = MAD (im Eintrag).
  3. FUGEN (Steine): je Foto duenne Linien im Gewaende = |L - Median 9 cm| ueber dem 80-%-Wert im Gewaende (helle Moertel- UND dunkle Schattenfugen, keine
     Farbregel), Mehrheit >= max(3, Haelfte). Steine = Gewaende ohne Fugen, Teile >= STEIN_MIN_M2 (druckbar, keine Inseln < 1 mm2 bei 1:87), Umriss je Stein als
     Vektorpolygon (approxPolyDP 1,5 cm). Fugen bleiben auf Wandniveau -> die Fugenkanten stehen im Modell wie im Foto.
  4. Eintrag (fenster_auto.json): Lochkasten, bogen, gewaende{umriss, steine, hoehe, gestalt_quelle}; Bau: bauteile.fenster_aus_json (Steine je Vektor-Prisma).
GUARD: < MEHRHEIT_MIN_FOTOS (5) gueltige Fotos -> Eintrag unveraendert + Fotoauftrag-Zeile im Bericht (nie aus Wolke/V3 ergaenzen). Formfamilie ohne Mehrheit -> Form bleibt.
Relief-Hoehe der Steine: ANNAHME Druckmindestmass (MINMM x SCALE) - die Fotos messen die Ausladung nicht (im Eintrag vermerkt).

  tools/py seg tools/oeffnung_bauart.py <fenster_auto.json> <fassade_fein-Ordner> [--nur f01,f03] [--zonen u0,u1,z0,z1@fid ...] [--aus DIR] [--bilder]
Ausgaben: <aus>/<fenster_auto.json> (Vorlage *_vor_bauart.json), <aus>/oeffnung_bauart.json (Bericht je Eintrag), <aus>/oeffnung_bauart_<fid>_<n>.jpg (--bilder).
Exit 0 = mindestens ein Eintrag gemessen, 3 = keiner.
"""
import os, sys, json, glob, argparse, shutil, functools, copy
print = functools.partial(print, flush=True)
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
try: import bild_cache; bild_cache.installieren()   # 05.12.2026 LZ1: grosse Orthos nur einmal entkodieren (RCPARK_BILD_CACHE_MB=0 = aus)
except Exception as _e: print(f'WARNUNG bild_cache nicht installiert ({type(_e).__name__}: {str(_e)[:80]}) - Bilder werden jedes Mal neu gelesen', flush=True)

MIN_FOTOS = 3          # Formfamilie/Mass aus >= 3 Fotos (CLAUDE.md, gestalt_quelle.MIN_FOTOS)
# 30.11.2026 (Foto-F1 fenster_f01: 3 Fotos -> Mehrheit k = 3 = EINSTIMMIGKEIT, Loch/Steine = Schnitt aller Masken, F1 0,500 -> 0,378 klar schlechter;
# f03-Fenster mit 5/12 Fotos klar besser 0,19 -> 0,35/0,39): eine echte Mehrheit von >= MIN_FOTOS Stimmen, die EIN abweichendes Foto ueberstimmt,
# braucht n >= 2*MIN_FOTOS - 1 Fotos. Darunter: Eintrag unveraendert + Fotoauftrag (kein Raten aus der Schnittmenge).
MEHRHEIT_MIN_FOTOS = 2 * MIN_FOTOS - 1
BELEG_MIN = 0.80       # Anteil belegter Zellen im Messfenster eines Einzelfotos (sonst angeschnitten/verdeckt)
SCHAERFE_REL = 0.30    # Laplace-Varianz relativ zum schaerfsten Foto der Zone (unscharfe Fernfotos zaehlen nicht)
FUGE_MEDIAN_M = 0.09   # m: Fenster des oertlichen Medians fuer die Fugen-Linien
FUGE_PZT = 80          # Perzentil von |L - Median| im Gewaende ab dem eine Zelle Fuge ist (daten-relativ)
FUGE_MIN_L = 4.0       # Mindestabweichung (L*), sonst Rauschen
STEIN_MIN_M2 = 0.012   # m2: kleinere Steinstuecke werden nicht einzeln gebaut (1 mm2 Insel bei 1:87 = 0,0076 m2, Sicherheitsfaktor 1,5)
POLY_EPS_M = 0.015     # m: Vereinfachung des Steinumrisses
ZONE_WEIT = 0.25       # Anteil der Kastengroesse, um den die Lochsuche ueber den Eintrag hinaus reicht (mind. 0,2 m)
FUGE_MIN_LANG_M = 0.12  # m: kuerzere Fugenstuecke zaehlen nicht
FUGE_TOL_PX = 2        # Zellen: Lagetoleranz der Fugen zwischen den Einzelfotos (Ausrichtung ~1-2 cm)
# 01.12.2026 (TOR44, Kette 1201c fenster_f03_2 "ausgefranst", Stufigkeits-Tor Ecken/m 1,0 -> 6,3): WERKSTEIN-PRUEFUNG der Steinteilung. Ein Gewaendestein ist ein
# Werkstein - Quader/Keilstein (Umfang = Umfang der konvexen Huelle, 1,00), Bogenstein mit gekruemmter Leibung (Viertelring r 0,40/0,65: 1,03), Haken-/Ohrenstein
# (L mit Ohr bis zur halben Steinbreite: 1,068 -> WERKSTEIN_FORM_MAX 1,08, Definition). Dazu die Digitalisierung DIESER Messung: HERGELEITET je Oeffnung aus dem
# Umfangsverhaeltnis des gemessenen LOCHS (Rechteck, gleiche Masken-Mehrheit, gleiches Raster/approxPolyDP) -> Grenze = FORM_MAX x Loch-Verhaeltnis (werkstein_grenze).
# WERKSTEIN_UMFANG_MAX = Rueckfall ohne Lochmaske (Bau aus aelteren Listen): 1,08 + 0,04 (synthetische Steine <= 1,05).
# Die Kettensteine 1201c (Fugen = Rauschen ueber dem 80-%-Perzentil, Fugenanteil 34-44 %) lagen bei 1,16-1,64 (33-73 Ecken). Faellt EIN Stein durch, ist die
# Fugenmessung der ganzen Oeffnung unzuverlaessig -> keine Steine, Gewaende als EIN Umriss-Prisma (bisheriger Weg), Grund im Eintrag.
WERKSTEIN_FORM_MAX = 1.08
WERKSTEIN_UMFANG_MAX = 1.12


def _huelle_umfang(P):
    """Umfang der konvexen Huelle einer Punktliste (monotone Kette, nur numpy - laeuft auch in der Generator-Umgebung ohne cv2)."""
    P = sorted(set(map(tuple, np.asarray(P, float).tolist())))
    if len(P) < 3: return 0.0
    def kreuz(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    unten, oben = [], []
    for p in P:
        while len(unten) >= 2 and kreuz(unten[-2], unten[-1], p) <= 0: unten.pop()
        unten.append(p)
    for p in reversed(P):
        while len(oben) >= 2 and kreuz(oben[-2], oben[-1], p) <= 0: oben.pop()
        oben.append(p)
    H = np.array(unten[:-1] + oben[:-1], float)
    return float(np.linalg.norm(H - np.roll(H, -1, 0), axis=1).sum())


def werkstein_umfang(stein):
    """Umfang des Steinumrisses / Umfang seiner konvexen Huelle (1,0 = konvex; Zacken und Fransen treiben den Wert hoch)."""
    S = np.asarray(stein, float); hu = _huelle_umfang(S)
    return float(np.linalg.norm(S - np.roll(S, -1, 0), axis=1).sum()) / hu if hu > 0 else float("inf")


def steinteilung_pruefen(steine, grenze=None):
    """WERKSTEIN-PRUEFUNG (siehe WERKSTEIN_UMFANG_MAX) -> (ok, grund). Leere Liste ist ok (nichts zu bauen)."""
    g = WERKSTEIN_UMFANG_MAX if grenze is None else float(grenze)
    w = [round(werkstein_umfang(s), 2) for s in steine or [] if len(s) >= 3]
    schlecht = [x for x in w if x > g]
    if not schlecht: return True, ""
    return False, (f"Steinteilung verworfen: {len(schlecht)} von {len(w)} Steinen kein Werkstein (Umfang/Huelle {max(schlecht):.2f} > {g:.2f}; "
                   f"Fugen nicht verlaesslich) -> Gewaende als ein Umriss")


def werkstein_grenze(loch, i0, j0, R):
    """HERLEITUNG der Werkstein-Grenze je Oeffnung: das gemessene Loch ist ein Rechteck aus derselben Masken-Mehrheit und demselben Raster/approxPolyDP wie die
    Steine -> sein Umfang/Huelle-Verhaeltnis ist die Digitalisierung DIESER Messung. Grenze = WERKSTEIN_FORM_MAX x max(1, Loch-Verhaeltnis).
    -> (grenze, schwellen_herleitung-Eintrag); ohne messbares Loch ODER gegliedertes Loch (Verhaeltnis selbst > WERKSTEIN_UMFANG_MAX: Gitter/Sprossen, TOR62)
    Rueckfall WERKSTEIN_UMFANG_MAX (ANNAHME im Eintrag) - die Grenze waechst nur mit einem Loch, das selbst die Rueckfall-Grenze einhaelt."""
    import schwellen_beleg as SB
    P = sorted(_poly(np.asarray(loch, bool), i0, j0, R, POLY_EPS_M / R.c), key=len, reverse=True) if loch is not None and np.asarray(loch).any() else []
    if not P: return WERKSTEIN_UMFANG_MAX, SB.herleitung_eintrag("WERKSTEIN_UMFANG_MAX", WERKSTEIN_UMFANG_MAX, "", WERKSTEIN_UMFANG_MAX, "kein Loch-Umriss")
    r = werkstein_umfang(P[0])
    if r > WERKSTEIN_UMFANG_MAX:
        # 04.12.2026 TOR62 (Kette 1204a fenster_f03 "ausgefranster Klecks", Stufigkeit Ecken/m 3,4 -> 11,6): das Loch ist nur dann eine Digitalisierungsprobe, wenn es
        # selbst als Rechteck/Bogen digitalisiert ist. Ein VERGITTERTES Fenster (f03 #0: Gitterstaebe hell im dunklen Loch) kerbt die Loch-Maske (50 Ecken, Umfang/Huelle
        # 1,495) -> die Grenze stieg auf 1,615 und liess Fransen-Steine (1,20 / 1,46, 47/63 Ecken) durch. Gegliedertes Loch -> Rueckfall wie ohne Loch.
        return WERKSTEIN_UMFANG_MAX, SB.herleitung_eintrag("WERKSTEIN_UMFANG_MAX", WERKSTEIN_UMFANG_MAX, "", WERKSTEIN_UMFANG_MAX,
                                                           f"Loch-Umriss gegliedert (Umfang/Huelle {r:.3f} > {WERKSTEIN_UMFANG_MAX}: Gitter/Sprossen kerben die Lochmaske) - keine Digitalisierungsprobe")
    g = WERKSTEIN_FORM_MAX * max(1.0, r)
    return g, SB.herleitung_eintrag("WERKSTEIN_UMFANG_MAX", g, f"WERKSTEIN_FORM_MAX {WERKSTEIN_FORM_MAX} x Umfang/Huelle des gemessenen Lochs {r:.3f} (Digitalisierung dieser Messung)",
                                    WERKSTEIN_UMFANG_MAX)


def _cv2():
    import cv2
    return cv2


def einzelfotos(fein, fid):
    return sorted(glob.glob(os.path.join(fein, f"ortho_{fid}_einzeln", "*.png")))


def orthos_vorrat(fein, fid, R, zone, rand=0.6):
    """VORRAT (bis 03.12.2026 Teil von 'fotos_waehlen'): Einzelfoto-Orthos, die das Messfenster (Zone + rand) belegen (>= BELEG_MIN, Kern >= 98 %) - ohne
    Pixel im Fenster kann nichts gemessen werden. -> [(name, bgr)]. Die WAHL (scharf, nah, frontal, frei) trifft tools/fotowahl.py (fotos_fuer_oeffnung)."""
    cv2 = _cv2(); u0, u1, z0, z1 = zone
    i0, i1, j0, j1 = R.fenster(u0 - rand, u1 + rand, z0 - rand, z1 + rand); out = []
    ki0, ki1, kj0, kj1 = R.fenster(u0, u1, z0, z1)
    for p in einzelfotos(fein, fid):
        im = cv2.imread(p, cv2.IMREAD_COLOR)
        if im is None or im.shape[0] != R.H or im.shape[1] != R.W: continue
        A = im[i0:i1, j0:j1]; bel = A.sum(2) > 0
        if bel.mean() < BELEG_MIN or (im[ki0:ki1, kj0:kj1].sum(2) > 0).mean() < 0.98: continue
        out.append((os.path.basename(p)[:-4], im))
    return out


def _schaerfe_alt(vor, R, zone):
    """ALTER WEG (nur Schalter RCPARK_OEFFNUNG_FOTOWAHL=0 bzw. ohne Kameras, laut): Laplace-Varianz im Kern >= SCHAERFE_REL x bestes Ortho."""
    cv2 = _cv2(); ki0, ki1, kj0, kj1 = R.fenster(*zone)
    s = [float(cv2.Laplacian(cv2.cvtColor(im[ki0:ki1, kj0:kj1], cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()) for _, im in vor]
    return [(nm, im) for (nm, im), v in zip(vor, s) if v >= SCHAERFE_REL * max(s)] if s else []


FOTOWAHL_AN = os.environ.get("RCPARK_OEFFNUNG_FOTOWAHL", "1") != "0"
_KAMS = {}


def fotos_fuer_oeffnung(fein, fid, R, zone, F=None, objp=None, rand=0.6):
    """03.12.2026 EINE FOTOWAHL (tools/fotowahl.py, Waechter tools/test_eine_fotowahl.py): Vorrat (orthos_vorrat) -> fotowahl.vorrat_waehlen auf dem Messfenster
    in der Wandebene der Fassade F (fassaden.json o/d/n, Messflaeche-Versatz) mit den Messkameras der K-Dateien (objp). Vorher: Laplace-Varianz im ORTHO
    relativ zum besten (misst Aufloesung + Bildinhalt gemischt, keine Verdeckung/Blick/Kamera-Lage). -> ([(name, bgr)], aus {name: Grund})."""
    import fotowahl as FW
    vor = orthos_vorrat(fein, fid, R, zone, rand)
    if not FOTOWAHL_AN: return _schaerfe_alt(vor, R, zone), {}
    try:
        if not (F and all(k in F for k in ("o", "d", "n")) and objp and os.path.exists(objp)): raise ValueError(f"ohne Fassadenrahmen/objekt.json ({objp})")
        if objp not in _KAMS: _KAMS[objp] = FW.kameras_kdateien(objp)
        kams, bl, ml = _KAMS[objp]
        if not kams: raise ValueError(f"keine Messkamera in den K-Dateien von {objp}")
    except Exception as e:
        print(f"  WARNUNG Fotowahl oeffnung_bauart {fid}: {type(e).__name__}: {e} - alter Weg (Laplace-Schaerfe im Ortho)"); return _schaerfe_alt(vor, R, zone), {}
    u0, u1, z0, z1 = zone; v = float((F.get("messflaeche") or {}).get("versatz") or 0.0)
    zf = FW.zone_fassade(F["o"], F["d"], F["n"], u0 - rand, u1 + rand, z0 - rand, z1 + rand, v - 0.5, v + 1.0, v)
    r = FW.vorrat_waehlen([nm for nm, _ in vor], kams, zf, bl, ml, quelle=f"oeffnung_bauart {fid}", schaerfe_m_rel=FW.SCHAERFE_REL)   # Mehrheit je Zelle im 1-cm-Raster
    if r["fehler"]: return _schaerfe_alt(vor, R, zone), {}
    im_ = dict(vor)
    return [(nm, im_[nm]) for nm in r["fotos"]], r["aus"]


def _poly(mask, i0, j0, R, eps_px):
    cv2 = _cv2(); cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); out = []
    for c_ in cs:
        P = cv2.approxPolyDP(c_, max(1.0, eps_px), True)[:, 0, :]
        if len(P) >= 3: out.append([[round(R.u0 + (j0 + p[0]) * R.c, 3), round(R.z1 - (i0 + p[1]) * R.c, 3)] for p in P])
    return out


def fugen(L, gew, c):
    """FUGEN/STOSSKANTEN im Gewaende eines Fotos -> bool-Maske: duenne Linien (|L - Median 9 cm|, helle Moertel- und dunkle Schattenfugen) ODER Helligkeitskanten
    zwischen Steinen verschiedenen Tons (Sobel auf 1,5-px-geglaettetem L), je ueber dem FUGE_PZT-Perzentil im Gewaende-INNEREN (Aussenrand = Gewaendekante,
    keine Fuge). Keine Farbregel."""
    cv2 = _cv2(); k = 2 * int(round(FUGE_MEDIAN_M / c / 2)) + 1
    inn = cv2.erode(gew.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
    if inn.sum() < 20: return np.zeros_like(gew)
    L8 = np.clip(L, 0, 255).astype(np.uint8); med = cv2.medianBlur(L8, k).astype(np.float32); a = np.abs(L - med)
    g = cv2.GaussianBlur(L.astype(np.float32), (0, 0), 1.5); sb = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
    t1 = max(FUGE_MIN_L, float(np.percentile(a[inn], FUGE_PZT))); t2 = max(FUGE_MIN_L, float(np.percentile(sb[inn], FUGE_PZT)))
    return ((a > t1) | (sb > t2)) & inn


def gewaende_maske(lab, U, Z, bel, loch, m, c):
    """GEWAENDE eines Fotos: Nicht-Wand-Farbe (loch_gewaende.wandfarbe um den LOCHKASTEN, zweifarbiger Ring -> Wand = aussen weiterlaufende Farbe),
    zusammenhaengend mit dem Loch, hoechstens LG.RING_WEIT vom Lochkasten. Eigene Messung, weil loch_messen das Gewaende auf Zone + 10 cm begrenzt (Schlitz f03:
    Erkennerzone = Loch -> Gewaende 0,3 statt 1,3 m2)."""
    import loch_gewaende as LG
    cv2 = _cv2()
    du = np.maximum(np.maximum(loch["u0"] - U, U - loch["u1"]), 0.0); dz = np.maximum(np.maximum(loch["z0"] - Z, Z - loch["z1"]), 0.0); d = np.hypot(du, dz)
    if ((d >= LG.RING[0]) & (d <= LG.RING[1]) & bel).sum() < 50: return None
    wand, rausch, weit = LG.wandfarbe(lab, d, bel); dist = np.linalg.norm(lab - wand, axis=2)
    nw = (dist > max(1.5 * rausch, 10.0)) & bel & (d <= LG.RING_WEIT) & ~m
    nw = cv2.morphologyEx(nw.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    nb, lb = cv2.connectedComponents(nw, connectivity=8)
    ring = cv2.dilate(m.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
    ids = set(np.unique(lb[ring & (nw > 0)])) - {0}
    return np.isin(lb, list(ids)) if ids else np.zeros_like(m)


def messen(fein, fid, R, zone, art=None, F_=None, objp=None):
    """Mehrfoto-Messung einer Oeffnung. -> dict(ok=True, loch, bogen, gewaende, fotos, ...) oder dict(ok=False, grund, fotos)."""
    import loch_gewaende as LG
    cv2 = _cv2(); u0, u1, z0, z1 = zone
    gu, gz = max(0.2, ZONE_WEIT * (u1 - u0)), max(0.2, ZONE_WEIT * (z1 - z0))     # Zone = Erkenner-/Schlitzkasten -> fuer das Loch etwas weiter (Bogen ueber dem Kasten)
    zx = [u0 - gu, u1 + gu, z0 - gz, z1 + gz]
    F, fw_aus = fotos_fuer_oeffnung(fein, fid, R, zone, F_, objp); J = []
    for nm, im in F:
        erg = LG.loch_messen(im, R, zx, art=art)
        if "fehler" in erg: J.append(dict(foto=nm, fehler=erg["fehler"])); continue
        i0, j0, m, _g = erg.pop("_masken"); A = im[i0:i0 + m.shape[0], j0:j0 + m.shape[1]]; lab = LG._lab(A); bel = A.sum(2) > 0
        II, JJ = np.mgrid[0:m.shape[0], 0:m.shape[1]]; U_ = R.u0 + (j0 + JJ) * R.c; Z_ = R.z1 - (i0 + II) * R.c
        g = gewaende_maske(lab, U_, Z_, bel, erg["loch"], m, R.c)
        if g is None: J.append(dict(foto=nm, fehler="kein Wandring")); continue
        J.append(dict(foto=nm, erg=erg, i0=i0, j0=j0, m=m, g=g, L=lab[..., 0]))
    ok = [x for x in J if "erg" in x and x["m"].shape == next(y for y in J if "erg" in y)["m"].shape] if any("erg" in x for x in J) else []
    fotos = [x["foto"] for x in ok]
    if len(ok) < MEHRHEIT_MIN_FOTOS:
        return dict(ok=False, grund=f"nur {len(ok)} Einzelfotos mit Loch+Gewaende (< {MEHRHEIT_MIN_FOTOS} fuer eine echte Mehrheit von {MIN_FOTOS}) von {len(F)} scharfen/deckenden", fotos=fotos, fotowahl_aus=fw_aus,
                    fehler_je_foto={x["foto"]: x["fehler"] for x in J if "fehler" in x})
    n = len(ok); k = max(MIN_FOTOS, int(np.ceil(0.5 * n))); i0, j0 = ok[0]["i0"], ok[0]["j0"]; c = R.c
    M = sum(x["m"].astype(np.int32) for x in ok); G = sum(x["g"].astype(np.int32) for x in ok)
    loch = M >= k
    ncc, lab_, st, _ = cv2.connectedComponentsWithStats(loch.astype(np.uint8), 8)
    if ncc <= 1: return dict(ok=False, grund=f"keine Mehrheit fuer ein Loch ({n} Fotos, Mehrheit {k})", fotos=fotos)
    loch = lab_ == (1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])))
    H_, W_ = loch.shape; II, JJ = np.mgrid[0:H_, 0:W_]; U = R.u0 + (j0 + JJ) * c; Z = R.z1 - (i0 + II) * c
    lu0, lu1 = (float(np.percentile(U[loch], q)) for q in (1, 99)); lz0, lz1 = (float(np.percentile(Z[loch], q)) for q in (1, 99))
    lu0, lu1, lz0, lz1 = lu0 - c / 2, lu1 + c / 2, lz0 - c / 2, lz1 + c / 2
    # Formfamilie: Mehrheit der Einzelfotos, Masse = Median dieser Fotos
    formen = [(x["erg"]["loch"].get("bogen") or {}).get("form", "gerade") for x in ok]
    # Familie BOGEN = rund oder stich (bogen_aus_loch trennt sie nur am Pfeil; am Einzelfoto schwankt das bei steilen Randspalten) -> erst Bogen ja/nein per
    # Mehrheit, dann rund/stich am MEDIAN-Pfeil der Bogenfotos (rund, wenn Pfeil >= 0,9 x halbe Breite)
    fam_ = ["bogen" if f in ("rund", "stich") else f for f in formen]; fam = max(set(fam_), key=fam_.count); n_fam = fam_.count(fam)
    if fam == "bogen":
        hh = [x["erg"]["loch"]["bogen"]["scheitel"] - x["erg"]["loch"]["bogen"]["kaempfer"] for x in ok if fam_[ok.index(x)] == "bogen"]
        fam = "rund" if float(np.median(hh)) >= 0.9 * (lu1 - lu0) / 2 else "stich"
    formen_fam = [f if fam_[i] != "bogen" else fam for i, f in enumerate(formen)]
    mass = {q: [x["erg"]["loch"][q] for x in ok] for q in ("u0", "u1", "z0", "z1")}
    streu = {q: round(float(np.median(np.abs(np.array(v) - np.median(v)))), 3) for q, v in mass.items()}
    bogen = dict(form="gerade", kaempfer=round(lz1, 3), scheitel=round(lz1, 3))
    if n_fam >= MIN_FOTOS and fam != "gerade":
        bb = [x["erg"]["loch"]["bogen"] for i, x in enumerate(ok) if formen_fam[i] == fam and x["erg"]["loch"].get("bogen")]
        sch = float(np.median([b["scheitel"] for b in bb])); h = float(np.median([b["scheitel"] - b["kaempfer"] for b in bb]))
        if fam == "rund": h = min(h, (lu1 - lu0) / 2)
        lz1 = max(lz1, sch); bogen = dict(form=fam, kaempfer=round(sch - h, 3), scheitel=round(sch, 3), fotos=len(bb),
                                         streuung_scheitel=round(float(np.median(np.abs(np.array([b["scheitel"] for b in bb]) - sch))), 3))
    elif n_fam < MIN_FOTOS:
        bogen["hinweis"] = f"Formfamilie ohne Mehrheit ({', '.join(sorted(set(formen)))}) -> gerade"
    # Gewaende: Mehrheit, ohne Loch; Fransen < 3 cm weg
    ko = 2 * int(round(0.03 / c)) + 1
    gew = (G >= k) & ~cv2.dilate(loch.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    gew = cv2.morphologyEx(gew.astype(np.uint8), cv2.MORPH_OPEN, np.ones((ko, ko), np.uint8)).astype(bool)
    nb, lb, sb, _ = cv2.connectedComponentsWithStats(gew.astype(np.uint8), 8)
    ring = cv2.dilate(loch.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)          # nur Teile, die das Loch beruehren (Gewaende), keine Nachbarbauteile
    gew = np.isin(lb, [q for q in range(1, nb) if (ring & (lb == q)).any()])
    out = dict(ok=True, fotos=fotos, fotowahl_aus=fw_aus, n_fotos=n, mehrheit=k, formen=formen, n_familie=n_fam,
               loch=dict(u0=round(lu0, 3), u1=round(lu1, 3), z0=round(lz0, 3), z1=round(lz1, 3), streuung=streu), bogen=bogen)
    if gew.sum() * c * c < 0.05: out["gewaende"] = None; out["gewaende_grund"] = f"Gewaende-Mehrheit {gew.sum() * c * c:.3f} m2 (< 0,05)"; return out
    voll = gew | cv2.dilate(loch.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    um = sorted(_poly(voll, i0, j0, R, 0.02 / c), key=len, reverse=True)[:1]
    # Fugen je Foto -> Mehrheit -> Steine
    kf = 2 * FUGE_TOL_PX + 1; FJ = sum(cv2.dilate(fugen(x["L"], gew, c).astype(np.uint8), np.ones((kf, kf), np.uint8)).astype(np.int32) for x in ok)
    fu = (FJ >= k) & gew
    nf, lf, sf, _ = cv2.connectedComponentsWithStats(fu.astype(np.uint8), 8)          # Fugen sind Linien: Stuecke < FUGE_MIN_LANG_M weg (Flecken, Rauschen)
    fu = np.isin(lf, [q for q in range(1, nf) if max(sf[q, cv2.CC_STAT_WIDTH], sf[q, cv2.CC_STAT_HEIGHT]) * c >= FUGE_MIN_LANG_M])
    fu = cv2.ximgproc.thinning(fu.astype(np.uint8) * 255).astype(bool) if hasattr(cv2, "ximgproc") else cv2.erode(fu.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)   # Toleranzband zurueck auf die Fugenmitte
    st_ = gew & ~cv2.dilate(fu.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    st_ = cv2.morphologyEx(st_.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    ns, ls, ss, _ = cv2.connectedComponentsWithStats(st_, 4); steine = []; amin = STEIN_MIN_M2 / (c * c)
    for q in range(1, ns):
        if ss[q, cv2.CC_STAT_AREA] < amin: continue
        steine += _poly(ls == q, i0, j0, R, POLY_EPS_M / c)
    grenze, gr_her = werkstein_grenze(loch, i0, j0, R)
    st_ok, st_grund = steinteilung_pruefen(steine, grenze)                              # TOR44: gezackte Restflecken sind keine Steine
    out["gewaende"] = dict(umriss=um[0] if um else None, flaeche_m2=round(float(gew.sum()) * c * c, 3), steine=steine if st_ok else [],
                           fugen_anteil=round(float(fu.sum()) / max(1, gew.sum()), 3), steine_grenze=round(grenze, 3),
                           **({} if st_ok else {"steine_verworfen": len(steine), "steine_grund": st_grund}))
    out["schwellen_herleitung"] = [gr_her]
    out["_masken"] = (i0, j0, loch, gew, fu)
    return out


def kontrollbild(fein, fid, R, erg, pfad, rand=0.6):
    cv2 = _cv2(); i0, j0, loch, gew, fu = erg["_masken"]; H_, W_ = loch.shape
    p = os.path.join(fein, f"ortho_{fid}_fein.png"); im = cv2.imread(p, cv2.IMREAD_COLOR)
    A = im[i0:i0 + H_, j0:j0 + W_].copy(); B = A.copy()
    B[gew] = (0.5 * B[gew] + [0, 90, 0]).astype(np.uint8); B[fu] = (0, 0, 255); B[loch] = (0.5 * B[loch] + [120, 0, 0]).astype(np.uint8)
    for s in erg["gewaende"]["steine"]:
        q = np.array([[(u - R.u0) / R.c - j0, (R.z1 - z) / R.c - i0] for u, z in s], np.int32); cv2.polylines(B, [q], True, (255, 255, 0), 1)
    s = max(1, int(400 / max(H_, 1))); cv2.imwrite(pfad, cv2.resize(np.hstack([A, B]), None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST))


def _eigen(e):
    """Eintrag traegt schon eine Messung dieser Stufe."""
    return str((e.get("loch") or {}).get("quelle", "")).startswith("oeffnung_bauart")


def eingabe_zuruecksetzen(J, V=None):
    """Zweiter Lauf auf derselben Fensterliste: NUR die eigenen Eintraege (_eigen) auf ihren Vor-Stand setzen - aus e['vor_bauart'], sonst (aeltere Listen) der
    Vorlage-Eintrag V derselben Fassade ohne eigene Messung und ohne Nische mit der groessten Ueberlappung. Alle anderen Eintraege (Nischen, Schlitze, Loecher der
    Vorstufen dieses Laufs) bleiben aus J. -> (J, Hinweise); ein eigener Eintrag ohne Vor-Stand bleibt wie er ist (Hinweis, nie still)."""
    hinw = []
    for fid, F in J.items():
        if not isinstance(F, dict) or not isinstance(F.get("fenster"), list): continue
        VF = [v for v in (((V or {}).get(fid) or {}).get("fenster") or []) if not _eigen(v) and not v.get("nische")]; benutzt = set(); neu = []
        for e in F["fenster"]:
            if not _eigen(e): neu.append(e); continue
            if isinstance(e.get("vor_bauart"), dict): neu.append(copy.deepcopy(e["vor_bauart"])); continue
            best, bi = 0.0, None
            for i, v in enumerate(VF):
                if i in benutzt: continue
                try: ov = max(0.0, min(e["u1"], v["u1"]) - max(e["u0"], v["u0"])) * max(0.0, min(e["z1"], v["z1"]) - max(e["z0"], v["z0"]))
                except (KeyError, TypeError): continue
                if ov > best: best, bi = ov, i
            if bi is None:
                hinw.append(f"{fid} u {e.get('u0')}..{e.get('u1')} z {e.get('z0')}: oeffnung_bauart-Eintrag ohne Vor-Stand (kein vor_bauart, keine Vorlage) - bleibt wie gemessen"); neu.append(e); continue
            benutzt.add(bi); neu.append(copy.deepcopy(VF[bi]))
        F["fenster"] = neu
    return J, hinw


def eintrag_setzen(e, erg, druck_min):
    """Eintrag der Fensterliste auf die Mehrfoto-Messung setzen (Lochkasten, Bogen, Gewaende mit Steinen, gestalt_quelle)."""
    import gestalt_quelle as GQ
    L = erg["loch"]; vor = {q: e.get(q) for q in ("u0", "u1", "z0", "z1")}
    e["vor_bauart"] = copy.deepcopy({k: v for k, v in e.items() if k != "vor_bauart"})       # 16.12.2026: Vor-Stand im Eintrag (Wiederholung ohne Vorlage-Datei)
    e.update({q: L[q] for q in ("u0", "u1", "z0", "z1")}); e["bogen"] = {q: v for q, v in erg["bogen"].items() if q in ("form", "kaempfer", "scheitel")}
    e["loch"] = dict(L, quelle="oeffnung_bauart: Mehrheit der Einzelfoto-Orthos (loch_gewaende.loch_messen je Foto)")
    e.pop("klein", None)
    gq = GQ.messung("oeffnung_bauart", fotos=erg["fotos"], u0=L["u0"], u1=L["u1"], z0=L["z0"], z1=L["z1"], form=e["bogen"]["form"])
    e["gestalt_quelle"] = gq; e["form_quelle"] = f"oeffnung_bauart: Formfamilie {e['bogen']['form']} aus {erg.get('n_familie')} von {erg['n_fotos']} Einzelfotos (Mehrheit {erg['mehrheit']}), vorher {vor}"
    G = erg.get("gewaende")
    if G and G.get("umriss"):
        e["gewaende"] = dict(umriss=G["umriss"], steine=G["steine"], flaeche_m2=G["flaeche_m2"], fugen_anteil=G["fugen_anteil"], hoehe=round(druck_min, 3),
                             hoehe_quelle="ANNAHME Druckmindestmass (MINMM x SCALE) - Ausladung der Steine aus Fotos nicht gemessen",
                             quelle=f"oeffnung_bauart: Gewaende = Nicht-Wand-Farbe, Fugen = duenne Linien, je Zelle Mehrheit von {erg['n_fotos']} Einzelfotos",
                             gestalt_quelle=GQ.messung("oeffnung_bauart", fotos=erg["fotos"], steine=len(G["steine"]), flaeche_m2=G["flaeche_m2"]),
                             **({"steine_grenze": G["steine_grenze"]} if G.get("steine_grenze") else {}),
                             **({"steine_grund": G["steine_grund"]} if G.get("steine_grund") else {}))
    return e


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("fenster"); ap.add_argument("fein"); ap.add_argument("--nur"); ap.add_argument("--aus"); ap.add_argument("--bilder", action="store_true")
    ap.add_argument("--min_flaeche", type=float, default=0.05, help="m2: kleinere Loecher (Schlitze ohne Gewaende) bleiben, wie sie sind")
    ap.add_argument("--objekt", help="objekt.json (Messkameras fuer die Fotowahl); Standard: neben dem Ordner der Fensterliste (<obj>/audit/fenster_auto.json)")
    a = ap.parse_args(argv)
    import loch_gewaende as LG
    aus = a.aus or os.path.dirname(os.path.abspath(a.fenster)); os.makedirs(aus, exist_ok=True)
    J = json.load(open(a.fenster)); vor = a.fenster[:-5] + "_vor_bauart.json"
    # 30.11.2026 (2. Lauf auf derselben Datei: Eingabe war schon die eigene Ausgabe, Messzonen + Vorlage verschoben - f03 #1 12 -> 11 Fotos): idempotent -
    # traegt die Eingabe schon Eintraege dieser Stufe und gibt es die Vorlage, wird die Vorlage gemessen und nie ueberschrieben
    # 16.12.2026 P-N (Kurzkette 150641: Nische f00 rechts in fenster_auto.json alt 1,28..2,64 statt 1,28..3,40 aus nischen_fenster): die GANZE Vorlage ersetzte
    # die Eingabe und verwarf damit alles, was Vorstufen DIESES Laufs neu gerechnet hatten. Jetzt werden nur die eigenen Eintraege auf ihren Vor-Stand gesetzt
    # (eingabe_zuruecksetzen); RCPARK_BAUART_VORLAGE_ALT=1 = altes Verhalten (nur fuer den Rot-Beweis tools/test_bauart_vorlage_veraltet.py --alt).
    schon = any(_eigen(e) for F in J.values() if isinstance(F, dict) for e in (F.get("fenster") or []))
    if schon and os.environ.get("RCPARK_BAUART_VORLAGE_ALT") == "1" and os.path.exists(vor):
        print(f"Eingabe enthaelt schon oeffnung_bauart-Eintraege -> Vorlage {vor} (ALTES Verhalten)", flush=True); J = json.load(open(vor))
    elif schon:
        J, hinw_ = eingabe_zuruecksetzen(J, json.load(open(vor)) if os.path.exists(vor) else None)
        print(f"Eingabe enthaelt schon oeffnung_bauart-Eintraege -> nur diese auf ihren Vor-Stand gesetzt (Vorstufen dieses Laufs bleiben)", flush=True)
        for h_ in hinw_: print("WARNUNG " + h_, flush=True)
    FF = {F["id"]: F for F in json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]}
    objp = a.objekt or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(a.fenster))), "objekt.json")
    dmin = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    bericht = {}; n_ok = 0
    for fid, F in J.items():
        if not isinstance(F, dict) or "fenster" not in F or (a.nur and fid not in a.nur.split(",")) or fid not in FF: continue
        rs = FF[fid]["raster"]; R = LG.Raster(rs["u0"], rs["z1"], rs["zelle"], rs["nz"], rs["nu"]); br = []
        for ix, e in enumerate(F["fenster"]):
            r = dict(zone=[round(e[q], 3) for q in ("u0", "u1", "z0", "z1")])
            if e.get("nische"): r["urteil"] = "uebersprungen: Fenster in Nische (nischen_fenster)"; br.append(r); continue
            if (e["u1"] - e["u0"]) * (e["z1"] - e["z0"]) < a.min_flaeche: r["urteil"] = "uebersprungen: kleiner als --min_flaeche"; br.append(r); continue
            erg = messen(a.fein, fid, R, r["zone"], art=e.get("art"), F_=FF[fid], objp=objp)
            if not erg["ok"]:
                r["urteil"] = "unveraendert: " + erg["grund"]; r["fotowahl_aus"] = erg.get("fotowahl_aus"); r["fotoauftrag"] = __import__("gestalt_quelle").fotoauftrag(f"Oeffnung {fid} u {e['u0']:.2f} z {e['z0']:.2f}", seite=fid); br.append(r); continue
            if a.bilder and erg.get("gewaende"): kontrollbild(a.fein, fid, R, erg, os.path.join(aus, f"oeffnung_bauart_{fid}_{ix}.jpg"))
            erg.pop("_masken", None); eintrag_setzen(e, erg, dmin); n_ok += 1
            r.update(urteil="gemessen", loch=erg["loch"], bogen=erg["bogen"], fotos=erg["fotos"], fotowahl_aus=erg.get("fotowahl_aus"), formen=erg["formen"],
                     steine=len((erg.get("gewaende") or {}).get("steine") or []), gewaende_m2=(erg.get("gewaende") or {}).get("flaeche_m2"),
                     **({"steine_grund": erg["gewaende"]["steine_grund"]} if (erg.get("gewaende") or {}).get("steine_grund") else {}),
                     **({"schwellen_herleitung": erg["schwellen_herleitung"]} if erg.get("schwellen_herleitung") else {}))
            br.append(r); print(f"{fid} #{ix} {r['zone']}: Loch {erg['loch']['u1'] - erg['loch']['u0']:.2f} x {erg['loch']['z1'] - erg['loch']['z0']:.2f} m, "
                               f"Bogen {erg['bogen']['form']}, {r['steine']} Steine, Gewaende {r['gewaende_m2']} m2, {erg['n_fotos']} Fotos (Mehrheit {erg['mehrheit']})")
        bericht[fid] = br
    json.dump(bericht, open(os.path.join(aus, "oeffnung_bauart.json"), "w"), indent=1, ensure_ascii=False)
    if not n_ok: print("keine Oeffnung gemessen - Fensterliste unveraendert"); return 3
    ziel = os.path.join(aus, os.path.basename(a.fenster))
    if os.path.abspath(ziel) == os.path.abspath(a.fenster) and not (schon and os.path.exists(vor)): shutil.copy(a.fenster, vor)
    json.dump(J, open(ziel, "w"), indent=1, ensure_ascii=False); print(f"-> {ziel}: {n_ok} Oeffnung(en) gemessen"); return 0


if __name__ == "__main__": sys.exit(main())
