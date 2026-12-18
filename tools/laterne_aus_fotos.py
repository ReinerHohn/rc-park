#!/usr/bin/env python3
"""laterne_aus_fotos.py - LATERNE (Dachreiter) auf der Dachspitze aus den Fotos: Eckenzahl der Pfosten und der Haube, Pfostenbreite, Zonenhoehen,
Haubenform, Knauf, Nadel (22.11.2026, Schwabentor-1120).

Anlass: spitze_aus_umriss.py baute die Laterne als runde Zwiebel ("rund" in allen Hoehen); im Foto (eigen__IMG_20261106_113231/113056, eigen__033) steht eine OFFENE
Laterne mit Pfosten, Krempe, facettierter Haube, Knauf und Nadel. URSACHE dort: (1) querschnitt() kennt nur Quadrat gegen Kreis - ein Achteck schwankt in der
sichtbaren Halbbreite nur um 8 % (Quadrat 41 %), unter der Masken-Aufloesung (1600 px, ~20 px/m: 6 cm = 1,3 px); (2) 16 der 17 Fotos sehen die Spitze aus 25 Grad
Blickrichtung (az -23..+1) - die Breite ueber dem Blickwinkel ist dort nicht periodisch messbar (Periode 45 Grad beim Achteck); (3) die Himmelsmaske sieht die
Laterne nur als Umriss - die offenen Pfosten und die Facetten der Haube liegen INNEN.
Darum hier die KANTEN IM INNERN der Silhouette in voller Fotoaufloesung (KERNMETHODE: Form aus Fotokanten mit den SfM-Kameras):

 1. Je Foto (Kameras aus messprotokoll, Achse aus dach_profil.json 'spitze_foto') wird die Zeile quer zur Blickrichtung an der Achse in voller Aufloesung
    abgetastet (Median ueber ein Hoehenband): Helligkeit I(x), Dunkelheit gegen den Himmel s(x) in 0..1, x in Metern quer zur Blickrichtung.
 2. PFOSTEN (offene Zone je Foto aus der Silhouette: Zeilen mit Himmel zwischen den Pfosten, unter Glocke/Krempe, ueber dem First): ein regelmaessiges n-Eck mit Umkreis R und Lage phase zeigt
    seine Pfosten bei x = c + R sin(az - alpha_k) (vorne UND hinten sichtbar, weil offen). Bewertung je (n, phase, R): mittlere Dunkelheit an den Pfosten minus
    mittlere Dunkelheit an den Kantenmitten (dort muss Himmel sein). Ein Achteck bei einem Quadrat verliert, weil seine Zwischenpfosten im Himmel liegen.
 3. HAUBE (geschlossen): Facettenkanten sind Helligkeitsstufen (Flaechen verschiedener Neigung zum Licht), Blechnaehte nur duenne Linien -> Stufensignal
    |mean I(x+w) - mean I(x-w)|. Vorhersage nur fuer vordere Ecken, normiert auf die Silhouette: u_k = sin(az - alpha_k) / max|sin|. Gleiche Kontrastbewertung.
 4. Breitenprofil in voller Aufloesung (aeussere Ausdehnung der Dunkelheit) ueber alle Fotos -> Median je Hoehe; Zonen: Pfosten (bis Krempe), Krempe (Breitensprung),
    Haube (Taille -> Bauch -> Hals), Knauf (Maximum ueber dem Hals), Nadel (schmal bis zum obersten dunklen Pixel). Umkreis = Silhouette / mittleres max|sin|.
 5. Formfamilie der Haube je Foto (zwiebel / geschweift / gerade aus dem Breitenprofil); gilt nur, wenn >= MIN_FAMILIE Fotos einig sind.
 6. (23.11.2026) HAUBE ALS DREHKOERPER: Farbsilhouette je Foto (Farbabstand zum Himmel), Seiten- und Hoehenversatz je Foto registriert, Sehstrahl-Huelle ueber der
    Pfostenoberkante (Krempe, Taille, Bauch, Hals, Knauf) = Profil r(z) + Zonen; Querschnitt rund/n-Eck durch Synthese (haube_huelle, querschnitt_haube).
    Familie aus der Huelle schlaegt die Einzelprofile (die Krempe verdeckt von unten die Taille).
Ausgabe: Block 'laterne_foto' in audit/dach_profil.json (oder --aus); bauteile.laterne baut daraus (bauteile.dach_aus_profil nimmt ihn, wenn gueltig).
Aufruf: laterne_aus_fotos.py <objekt.json> [--profil audit/dach_profil.json] [--aus datei.json] [--bild datei.jpg] [--min-ppm 25]
rc 0 = gueltig, rc 3 = kein spitze_foto-Block, rc 4 = zu wenig Fotos/keine eindeutige Eckenzahl (Block mit gueltig=false).
"""
import sys, os, json, argparse, math, numpy as np

H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
# 23.11.2026: Drehkoerper-Bausteine (Fotoauswahl, Farbsilhouette, Sehstrahl-Huelle, Registrierung, Querschnitt-Synthese) liegen GENERISCH in drehkoerper_aus_fotos.py
# (auch fuer Treppentuermchen/Rundkoerper: tools/rund_aus_huelle.py); hier nur die Laternen-Teile (Pfosten, Facetten, Zonen, Krempe, Knauf, Nadel).
from drehkoerper_aus_fotos import (N_KAND, MIN_FOTOS, MIN_FAMILIE, DUNKEL, MIN_HIMMEL, SEKTOR_GRAD, MAX_JE_SEKTOR, MAX_FOTOS, T975, t_grenze, ausdehnung, himmel_anteil,
                                   fotos_streuen, K_HUELLE, QS_PUNKTE, RUND_TOL, EGAL_TOL, querschnitt_einheit, ebene_abbilden, farb_halb, profil_raster, huelle_foto,
                                   silhouette_vorhersage, drehprofil, huelle_restfehler, DZ_MAX, DZ_SCHRITT, REST_AUSREISSER, zentrieren, registrieren, GLATT_ZEILEN, glaetten, zeile)
from drehkoerper_aus_fotos import querschnitt_synthese as querschnitt_haube    # Laternenhaube = allgemeine Querschnitt-Synthese (Facetten/Pfosten als Ersatz)

# ---- Schwellen (Grund je Zeile; nicht an einem Bauwerk eingestellt) ---------------------------------------------------------------------------
HB_BAND = (0.1, 0.4)    # Facettenband der Haube als Anteil Bauch -> Hals: obere, vom Himmel beleuchtete Haelfte (unter dem Bauch liegt die Haube im eigenen
                        # Schatten - die Licht/Schatten-Grenze ist eine waagrecht gekruemmte Stufe und taeuschte im ersten Lauf Kanten vor)
BAUCH_ANTEIL = 0.04     # Zwiebel: Bauch mind. 4 % breiter als die Taille (Breitenstreuung je Foto 2-3 %; 1,1 x war am Schwabentor mit Bauch/Taille 1,095 zu streng)
MIN_T = t_grenze(8)     # nur fuer Tests/Anzeige; im Lauf je Fotozahl
STUFE_W_M = 0.10        # Fensterbreite des Stufensignals (Facette ~0,5 m breit, Blechnaht ~1-2 cm -> Naht gibt kaum Stufe)
NADEL_DUNKEL = 0.3      # duenne Nadel (2-3 px) ist im Foto nur halb dunkel (Mischpixel)
ABW_M = 0.15            # Foto-Ausreisser: Halbbreiten im Median > 15 cm neben dem Median aller Fotos (Profilstreuung guter Fotos 2-5 cm)
NADEL_STREUUNG_M = 0.3  # Nadelende nur gueltig, wenn die Fotos auf 30 cm einig sind (sonst Mischpixel/Ueberbelichtung - Fallback Himmelsmasken-Spitze)
NADEL_FENSTER_M = 0.12  # Nadel/Kreuzstange: Fenster quer um die Knaufmitte (Stange 3-10 cm, Achse/Knaufmitte auf ~5 cm)
MIN_OFFEN = 0.2        # Pfostenband nur verwendbar, wenn >= 20 % zwischen den aeusseren Pfosten Himmel ist (offene Laterne gesehen, nicht verdeckt)
# 23.11.2026 (Kette 1122q, Befund 'Laterne geschlossen statt offen', laterne_foto: 'Pfosten None'): das feste Band (30-45 % der Pfostenhoehe) lag in den Fotos
# von unten am Dachfirst; die hellgruenen Pfosten erreichten gegen die tiefschwarze Krempen-Untersicht (lo = 3-%-Wert der ganzen Laterne) die Schwelle DUNKEL nicht.
# Jetzt je Foto die OFFENE ZONE aus der Silhouette (Zeilen mit Himmel zwischen den Pfosten), Dunkelheit je Zeile normiert, und Fotos aus allen Blickrichtungen.
OFFEN_REL = 0.85       # offene Zeilen: Himmelsanteil >= 85 % des offensten Werts dieses Fotos (darunter Dachfirst/Glocke zwischen den Pfosten)
BREITE_REL = 0.15      # ... und Silhouetten-Halbbreite auf 15 % wie der Median der offenen Zeilen (Dachflaeche/Krempe sind breiter)
MIN_ZEILEN = 3         # offene Zone mind. 3 Zeilen (0,15 m bei 5 cm Schritt), sonst Foto fuer die Pfosten nicht verwendbar
ZEILE_LO_ANTEIL = 0.3  # Zeilen-Normierung: Nenner mind. 30 % des Foto-Kontrasts (reine Himmelszeile bleibt hell, Rauschen wird nicht zu 'dunkel')


def ecken_x(n, phase, az, R=1.0):
    """Seitliche Lage der Ecken eines regelmaessigen n-Ecks (Umkreis R, Ecke 0 bei Weltwinkel phase, Grad) fuer eine Kamera in Richtung az (Grad, von der Achse aus).
    -> (x [n], vorne [n] bool). x quer zur Blickrichtung (wie spitze_aus_umriss: q = (sin az, -cos az))."""
    a = np.radians(phase + np.arange(n) * 360.0 / n); b = math.radians(az)
    return R * np.sin(b - a), np.cos(a - b) > 1e-6


def kanten_mitten_x(n, phase, az, R=1.0):
    """Mitten der Vieleckseiten (Abstand R cos(pi/n)) - dort darf kein Pfosten/keine Facettenkante sein."""
    a = np.radians(phase + (np.arange(n) + 0.5) * 360.0 / n); b = math.radians(az); r = R * math.cos(math.pi / n)
    return r * np.sin(b - a), np.cos(a - b) > 1e-6


def ecken_bewerten_beide(beob, offen, **kw):
    """ecken_bewerten im Drehsinn der Kameras UND gespiegelt (x -> -x je Foto, gleichwertig az -> -az). Der Drehsinn ist nur bei geschlossenen Koerpern (vordere
    Kanten) messbar; gewinnt der gespiegelte deutlich, stimmt der Drehsinn der Kamera-Azimute nicht mit dem Bild (Seitenverwechslung/Spiegelung - im Ergebnis gemeldet).
    -> (erg, n, abstand, drehsinn 'kameras'|'gespiegelt')."""
    e1 = ecken_bewerten(beob, offen, **kw)
    sp = [dict(B, x=-B["x"][::-1], s=B["s"][::-1], c=-B["c"]) for B in beob]
    e2 = ecken_bewerten(sp, offen, **kw)
    return (*e1, "kameras") if e1[0][e1[1]]["kontrast"] >= e2[0][e2[1]]["kontrast"] else (*e2, "gespiegelt")


def aussen_breite(B, schwelle=None):
    """Breite der aeussersten dunklen Laeufe links und rechts (Pfostenbreite) eines Pfostenbands -> Liste (m)."""
    schwelle = DUNKEL if schwelle is None else schwelle; x, s = B["x"], B["s"]; j = np.where(s > schwelle)[0]; out = []
    if not len(j): return out
    for k0, sg in ((j[0], 1), (j[-1], -1)):
        k = k0
        while 0 <= k + sg < len(x) and s[k + sg] > schwelle: k += sg
        out.append(abs(float(x[k] - x[k0])) + float(x[1] - x[0]))
    return out


def ecken_bewerten(beob, offen, n_kand=N_KAND, phase_schritt=1.0, r_anteile=np.linspace(0.3, 1.0, 36), breite=None):
    """Eckenzahl aus Kantenlagen in mehreren Fotos (ANALYSE DURCH SYNTHESE). beob: Liste dict(az, x [m, Gitter], s [Signal], c [Mitte m], h [Silhouetten-Halbbreite m]).
    Je Hypothese (n, phase[, R]) wird das Signal vorhergesagt und mit dem gemessenen korreliert (Pearson, Mittel ueber die Fotos):
    offen=True (Pfosten): Dunkelheit = Kaesten der Breite 'breite' (Standard: Median der aeusseren Laufbreiten) an x = c + R sin(az - alpha), vorne UND hinten; R frei (Anteil von h).
      Ein Achteck-Modell bei einem Quadrat sagt Pfosten in den Himmel voraus, ein Quadrat-Modell beim Achteck laesst Pfosten aus - beides senkt die Korrelation.
    offen=False (Haube): Stufensignal = Dreiecke (Halbbreite STUFE_W_M) an den vorderen Ecken, normiert u = sin(...)/max|sin| auf die Silhouette (c, h); nur im Inneren
      (|x - c| < 0,92 h; die Silhouette selbst ist keine Facettenkante).
    -> dict(n -> dict(kontrast [Korrelation], phase, R_anteil)), bestes n, Abstand zum zweiten.
    23.11.2026: offen - Umkreis R in METERN fuer alle Fotos gleich, je (n, phase) aus den Silhouetten bestimmt (aeussere Pfostenkante = Ausdehnung:
    R_F = (h_F - breite/2) / halbe Spannweite der Ecken; R = Median) statt R = Anteil x h je Foto (ein Vieleck ist je Blickrichtung verschieden breit; das freie R
    liess die Pfosten nach innen rutschen - Kette 1122: Marken bei R 0,55 m zwischen Pfosten bei 0,75 m). Bewertet nur im Silhouettenbereich (|x - c| <= h + breite).
    Je Foto die beste Eckenzahl -> 'stimmen' (Formfamilie aus >= 3 Fotos, main prueft)."""
    if offen and breite is None:
        bb = [b for B in beob for b in aussen_breite(B)]; breite = float(np.median(bb)) if bb else 0.1
    erg = {}
    for n in n_kand:
        best = (-np.inf, 0.0, 1.0)
        for ph in np.arange(0.0, 360.0 / n, phase_schritt):
            if offen:
                X_ = [ecken_x(n, ph, B["az"])[0] for B in beob]
                R_ = float(np.median([(B["h"] - breite / 2) / max((x_.max() - x_.min()) / 2, 1e-3) for B, x_ in zip(beob, X_)]))
            for ra in ([R_] if offen else [1.0]):
                ks = []
                for i, B in enumerate(beob):
                    x, s = B["x"], B["s"]; xe, ve = ecken_x(n, ph, B["az"])
                    if offen:
                        m = np.zeros_like(x); reg = np.abs(x - B["c"]) <= B["h"] + breite; c_ = B["c"] - ra * (xe.max() + xe.min()) / 2     # Mitte der Eckenspannweite = Mitte der Ausdehnung
                        for p in c_ + ra * xe: m = np.maximum(m, (np.abs(x - p) <= breite / 2).astype(float))
                    else:
                        lo, hi = xe.min(), xe.max(); m_ = (lo + hi) / 2; hh = max((hi - lo) / 2, 1e-9); ue = (xe - m_) / hh
                        reg = np.abs(x - B["c"]) < 0.92 * B["h"]; m = np.zeros_like(x)
                        for u in ue[ve & (np.abs(ue) < 0.92)]: m = np.maximum(m, np.clip(1 - np.abs(x - (B["c"] + B["h"] * u)) / STUFE_W_M, 0, 1))
                    a_, b_ = m[reg], s[reg]
                    if a_.std() < 1e-9 or b_.std() < 1e-9: ks.append(0.0); continue
                    ks.append(float(np.corrcoef(a_, b_)[0, 1]))
                k = float(np.mean(ks)) if ks else -np.inf
                if k > best[0]: best = (k, float(ph), float(ra), ks)
        erg[n] = dict(kontrast=round(best[0], 3), phase=round(best[1], 1), R_anteil=round(best[2], 3), einzel=[round(v, 3) for v in (best[3] if len(best) > 3 else [])])
        if offen: erg[n].update(R=round(best[2], 3), R_anteil=round(best[2] / max(float(np.median([B["h"] for B in beob])), 1e-6), 3), breite=round(breite, 3))
    o = sorted(erg, key=lambda n: -erg[n]["kontrast"])
    # Stimmen: je Foto die Eckenzahl mit der hoechsten Einzel-Korrelation (Formfamilie erst aus >= MIN_FAMILIE Fotos)
    ein = {n: erg[n]["einzel"] for n in erg if len(erg[n]["einzel"]) == len(beob)}
    if ein:
        st = {}
        for i in range(len(beob)):
            nb = max(ein, key=lambda n: ein[n][i]); st[nb] = st.get(nb, 0) + 1
        erg[o[0]]["stimmen"] = {str(k): v for k, v in sorted(st.items())}
    # Sicherheit: gepaarter t-Wert der Korrelations-Differenz bestes - zweites n ueber die Fotos (Streuung der Fotos statt fester Schwelle)
    d_ = np.array(erg[o[0]]["einzel"]) - np.array(erg[o[1]]["einzel"]) if len(erg[o[0]]["einzel"]) == len(erg[o[1]]["einzel"]) and len(erg[o[0]]["einzel"]) > 1 else np.array([0.0])
    erg[o[0]]["t"] = round(float(d_.mean() / max(d_.std(ddof=1) if len(d_) > 1 else 1.0, 1e-6) * math.sqrt(len(d_))), 2)
    return erg, o[0], round(erg[o[0]]["kontrast"] - erg[o[1]]["kontrast"], 3)


# ---- 17.12.2026 P-W GLOCKE / INNENKOERPER im offenen Pfostenfeld ------------------------------------------------------------------------------------------
# Anlass: eigene Sichtpruefung 3D-Seite k224400/k004231 gegen 114655/033/087 - im Foto haengt zwischen den Pfosten eine dunkle Glocke, im Modell Himmel (Befund WER164
# seit 09.12. offen; Finder-Fleck 'zuviel_kante' z 47,8 an den Pfosten dort). Ursache: laterne_aus_fotos mass nur die AUSSENSILHOUETTE und die Pfosten; ein Koerper auf
# der Achse INNERHALB der Pfosten war nie Messgroesse ('Glocke/Zifferblaetter im Inneren nicht gebaut'). Jetzt generisch: je Foto und Zeile die dunkle Strecke um die
# Achse zwischen den Pfosten (Pfostenlagen aus der gemessenen Pfostenzahl/-phase/-umkreis, Spalten an einem Pfosten maskiert), Halbbreite = Drehprofil des Innenkoerpers;
# Zeile zaehlt nur, wenn die Strecke beidseits an HIMMEL endet (nicht an einem Pfosten/Dach). Mehrheit/MAD je Hoehe ueber >= MIN_FOTOS Fotos aus >= 2 Sektoren.
GLOCKE_DZ = 0.05          # Zeilenabstand wie das Breitenprofil (5-cm-Raster)
GLOCKE_RAND_M = 0.04      # Pfostenmaske: halbe Pfostenbreite + 4 cm (Kamerarest ~1 px bei 25-50 px/m, Unschaerfe)
GLOCKE_MITTE_M = 0.10     # Strecke muss die Achse (Pfostenmitte des Fotos) auf 10 cm enthalten (Registrierung der Mitte ~5 cm, Laterne_aus_fotos mitten)


# 17.12.2026 P1-L "Glocke - sind die Fotos wirklich uneinig?" (Bau-Tor 4 besser / 12 schlechter): NEIN - Messmodell-Fehler. Die Pfostenmaske kannte nur die Pfosten;
# von steil unten (40-50 Grad, die scharfen Nahfotos 1131xx/1608xx) liegt HINTER der Achse die Krempen-Untersicht der fernen Seite und erscheint in der Achsenebene als
# dunkle Raute bis R tan(e) ~ 1,4 m unter der Kante (z 48,36 -> ~46,9), unten spitz -> 'Glocke' 46,88..47,73, nach oben breiter. Fotos mit freiem Blick zeigen dort
# Himmel -> 'uneinig'. Fix (generisch): Sichtpruefung je Pixel gegen das GEBAUTE Modell ohne das gesuchte Teil (freie_sicht: Sehstrahl Kamera -> Achsenebene trifft das
# Modell nirgends = Hintergrund laut Modell Himmel); nur diese Pixel zaehlen fuer Messung und Bau-Tor. Entzerrte Achsenebene je Foto:
# /media/oem/rcdaten/tmp/p1l_teller_glocke_1217/achse_glocke.jpg. Test tools/test_glocke_freie_sicht.py.


def strahl_netz(mesh):
    """trimesh-Netz -> Strahlschnitt (embree, sonst trimesh-Standard)."""
    try:
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        return RayMeshIntersector(mesh)
    except Exception:
        from trimesh.ray.ray_triangle import RayMeshIntersector
        return RayMeshIntersector(mesh)


def freie_sicht(C, A, q, zs, xs, ray, rand_m=GLOCKE_RAND_M):
    """[len(zs), len(xs)] bool: True = der Sehstrahl Kamera C -> Achsenebenen-Punkt (A + x q, z) trifft das Modell (ray, OHNE das gesuchte Teil) nirgends - weder davor
    (Pfosten) noch dahinter (Krempen-Untersicht, ferne Pfosten, Haube): Hintergrund laut Modell Himmel. Verdeckte Spalten werden um rand_m verbreitert (Kamerarest).
    C, A, z im selben (registrierten) Rahmen."""
    xs = np.asarray(xs, float); zs = np.asarray(zs, float); C = np.asarray(C, float)
    X = np.c_[np.repeat(np.c_[A[0] + xs * q[0], A[1] + xs * q[1]][None], len(zs), 0).reshape(-1, 2), np.repeat(zs, len(xs))]
    hit = np.asarray(ray.intersects_any(np.repeat(C[None], len(X), 0), X - C[None]), bool).reshape(len(zs), len(xs))
    if rand_m > 0 and len(xs) > 1:
        k = int(round(rand_m / abs(float(xs[1] - xs[0]))))
        if k > 0:
            h2 = hit.copy()
            for d in range(1, k + 1): h2[:, d:] |= hit[:, :-d]; h2[:, :-d] |= hit[:, d:]
            hit = h2
    return ~hit


def glocke_zeilen(S, x, c, posts, b_halb, maske_zeilen=None):
    """Halbbreite des Innenkoerpers je Zeile in EINEM Foto. S [Zeilen, x] Dunkelheit, c Achse (x), posts x-Lagen der Pfosten, b_halb halbe Pfostenbreite.
    maske_zeilen [Zeilen, x] bool (P1-L 17.12.): True = Pixel nicht frei (Modell davor/dahinter, freie_sicht) - ersetzt die reine Pfostenmaske.
    -> Liste je Zeile: h >= 0 (0 = Himmel an der Achse), None = nicht messbar (Achse verdeckt, Strecke endet an Pfosten/Modell/Bildrand)."""
    if maske_zeilen is None: return _glocke_zeilen(S, x, c, posts, b_halb)
    return [_glocke_zeilen(np.asarray(s)[None], x, c, [], b_halb, mask=np.asarray(m, bool))[0] for s, m in zip(S, maske_zeilen)]


def _glocke_zeilen(S, x, c, posts, b_halb, mask=None):
    if mask is None:
        mask = np.zeros(len(x), bool)
        for p in posts: mask |= np.abs(x - (c + p)) <= b_halb + GLOCKE_RAND_M
    i0 = int(np.argmin(np.abs(x - c))); out = []
    ml = mr = None
    if mask[i0]:                                              # Pfosten vor/hinter der Achse: Koerper nur messbar, wo er seitlich ueber die Pfostenmaske hinausragt
        ml = i0; mr = i0
        while ml > 0 and mask[ml - 1]: ml -= 1
        while mr < len(x) - 1 and mask[mr + 1]: mr += 1
        # P1-L 17.12.: nur hinter einem SCHMALEN Verdecker (ein Pfosten: Breite + 2 x Rand je Seite). Mit der Modellmaske verdeckt sonst die ganze Krempe/Haube
        # die Achse, und 'dunkel beidseits daneben' waere nur die Krempenkante des Fotos neben der Modellkante (gemessen: r 0,9-1,4 m in z 47,5-48,6)
        if float(x[mr] - x[ml]) > 2.0 * (b_halb + 2.0 * GLOCKE_RAND_M) + 1e-9: return [None] * len(S)
    for s in S:
        s = np.nan_to_num(s, nan=0.0)
        if ml is not None:
            if ml == 0 or mr == len(x) - 1 or not (s[ml - 1] > DUNKEL and s[mr + 1] > DUNKEL): out.append(None); continue   # nichts ragt beidseits heraus
            l = ml - 1; r = mr + 1
            while l > 0 and s[l - 1] > DUNKEL and not mask[l - 1]: l -= 1
            while r < len(x) - 1 and s[r + 1] > DUNKEL and not mask[r + 1]: r += 1
            out.append(None if (l == 0 or r == len(x) - 1 or mask[l - 1] or mask[r + 1]) else float(x[r] - x[l]) / 2); continue
        if mask[max(0, i0 - 1):i0 + 2].any(): out.append(None); continue
        if s[i0] <= DUNKEL:                                   # Himmel an der Achse; dunkel daneben (<= GLOCKE_MITTE_M) = Achse knapp verfehlt -> nicht messbar
            nb = np.abs(x - c) <= GLOCKE_MITTE_M
            out.append(None if (s[nb & ~mask] > DUNKEL).any() else 0.0); continue
        l = i0; r = i0
        while l > 0 and s[l - 1] > DUNKEL and not mask[l - 1]: l -= 1
        while r < len(x) - 1 and s[r + 1] > DUNKEL and not mask[r + 1]: r += 1
        if l == 0 or r == len(x) - 1 or mask[l - 1] or mask[r + 1]: out.append(None); continue     # endet an Pfosten/Rand: Breite unbekannt
        out.append(float(x[r] - x[l]) / 2)
    return out


GLOCKE_KANTE_FENSTER_M = 0.04   # Fotokante am vorhergesagten Umriss c +- r: groesster Gradient im Fenster +-4 cm (wie GLOCKE_RAND_M: ~1-2 px Kamerarest/Unschaerfe)


def glocke_paar_foto(S, x, c, posts, b_halb, r_zeilen, maske_zeilen=None):
    """GEPAARTE Punktzahl EINES Fotos fuer den Innenkoerper (17.12.2026, Bau-Tor): S [Zeilen, x] Dunkelheit, r_zeilen Radius des gebauten Koerpers je Zeile (None = dort
    kein Koerper). Je Zeile mit Koerper: d = mittlere Dunkelheit im Band |x - c| <= r ausserhalb der Pfostenmaske, e = Fotokante (Gradient, relativ zum staerksten
    Gradienten der Zeile) an den Umrisspunkten c +- r ausserhalb der Maske. MIT Koerper = min(d, e) (dunkel UND Kante am Umriss), OHNE = 1 - d (Himmel).
    maske_zeilen [Zeilen, x] bool (P1-L 17.12.): True = Pixel nicht frei (freie_sicht gegen das Modell ohne das Teil) - ersetzt die reine Pfostenmaske.
    -> (ohne, mit) gemittelt ueber die Zeilen oder None (keine Zeile messbar). Dunkles ohne Kante am Umriss (Pfostenschatten, Untersicht) belegt den Koerper nicht."""
    x = np.asarray(x, float); mask0 = np.zeros(len(x), bool)
    for p in posts: mask0 |= np.abs(x - (c + p)) <= b_halb + GLOCKE_RAND_M
    oh, mi = [], []
    for i, (s, r) in enumerate(zip(S, r_zeilen)):
        if r is None or r <= 0: continue
        mask = mask0 if maske_zeilen is None else np.asarray(maske_zeilen[i], bool)
        s = np.nan_to_num(np.asarray(s, float), nan=0.0); band = (np.abs(x - c) <= r) & ~mask
        if band.sum() < 2: continue
        g = np.abs(np.gradient(s)); gm = float(g.max())
        e_ = []
        for xo in (c - r, c + r):
            if xo < x[0] or xo > x[-1]: continue
            io = int(np.argmin(np.abs(x - xo)))
            if mask[io]: continue
            w = np.abs(x - x[io]) <= GLOCKE_KANTE_FENSTER_M
            e_.append(float(g[w].max()) / gm if gm > 1e-6 else 0.0)
        if not e_: continue
        d = float(s[band].mean()); oh.append(1.0 - d); mi.append(min(d, float(np.mean(e_))))
    return (float(np.mean(oh)), float(np.mean(mi))) if oh else None


def modell_netz(LF, SF=None):
    """Gebaute Laterne OHNE Innenkoerper aus dem (Zwischen-)Block (bauteile.laterne_aus_block + bauteile.laterne, wie der Bau) + Dachkopf unter den Pfosten
    (Drehkoerper aus spitze_foto.profil, Fotosilhouette) -> (Strahlschnitt, None) | (None, Grund).
    Messmodell = Baumodell (MM88): die Sichtmaske nutzt dieselbe Geometrie, die gebaut wird (Pfosten, Rahmen, Krempe in ihrer Form, Haube); das Dach dahinter/davor
    macht die Zeilen am Pfostenfuss dunkel (P-W: 'in 46,3-46,6 kam dunkel vom Dach')."""
    try:
        import bauteile as BT, trimesh
        r_ = BT.laterne_aus_block(dict(LF, gueltig=True, glocke=None), SF)
        if r_ is None: return None, "Laternenblock nicht baubar (laterne_aus_block None)"
        k_, _ = BT.laterne(**dict(r_[0], glocke=None)); m_ = k_.to_mesh()
        teile = [trimesh.Trimesh(np.asarray(m_.vert_properties)[:, :3], np.asarray(m_.tri_verts), process=False)]
        zf = float(r_[0]["z_fuss"]); pr = [(float(p[1]), float(p[0])) for p in (SF or {}).get("profil") or [] if float(p[0]) <= zf and float(p[1]) > 0]
        if len(pr) >= 2:
            lin = [(0.0, pr[0][1])] + pr + [(0.0, pr[-1][1])]
            d_ = trimesh.creation.revolve(np.array(lin), sections=48); d_.apply_translation([float(LF["achse"][0]), float(LF["achse"][1]), 0.0]); teile.append(d_)
        return strahl_netz(trimesh.util.concatenate(teile)), None
    except Exception as ex:
        return None, f"Modellnetz nicht baubar: {type(ex).__name__}: {str(ex)[:160]}"


GLOCKE_FREI_MIN = 0.3     # Zusatzfoto nur, wenn >= 30 % der Pfostenfeld-Zeilen an der Achse frei durch das Modell sehen (sonst sieht es den Innenkoerper kaum)
GLOCKE_ZUSATZ_MAX = 40    # hoechstens 40 Zusatzfotos (Speicher wie drehkoerper_aus_fotos.MAX_FOTOS: 40 x 12 MP Graustufen ~ 0,5 GB)


def glocke_fotos_waehlen(kand, A, zg, netz, FO, frei_min=GLOCKE_FREI_MIN, n_max=GLOCKE_ZUSATZ_MAX):
    """Zusatzfotos fuer den Innenkoerper NACH SICHT (MM72): kand [(ppm0, az, nr, c, pf, ha)] (Filter der Laternenauswahl bestanden: ganz im Bild, gross genug, frei vor
    Himmel). Je Kamera Anteil der Hoehen zg, an denen der Strahl Kamera -> Achse das Modell ohne Innenkoerper nicht trifft; >= frei_min, dann die meisten freien
    Zeilen zuerst (Anteil auf 0,05 gerundet), bei Gleichstand die meisten px/m. -> (Liste kand, Zaehler dict(zugelassen, frei, gewaehlt, ...))."""
    erg = []; Z = dict(zugelassen=len(kand), frei=0, gewaehlt=0, nicht_ladbar=0, ohne_achse=0, ohne_registrierung=0)
    for k in kand:
        c = k[3]; C = FO.projektion(np.array([[A[0], A[1], 0.0]]), c)[2]; az = math.radians(k[1]); q = np.array([math.sin(az), -math.cos(az)])
        f = float(freie_sicht(C, A, q, zg, np.array([0.0]), netz, rand_m=0.0)[:, 0].mean()) if len(zg) else 0.0
        if f >= frei_min: erg.append(((round(f * 20) / 20, k[0]), k)); Z["frei"] += 1
    erg.sort(key=lambda t: (-t[0][0], -t[0][1])); aus = [k for _, k in erg[:n_max]]; Z["gewaehlt"] = len(aus)
    return aus, Z


def foto_hoehenversatz(F, Z_med, punkte):
    """Hoehenversatz (Registrierung) EINES Zusatzfotos wie drehprofil_punkte.punkte_laterne: Median der direkten Punkte (Bauch, Knauf, Spitze) minus registrierter
    Mehrheit der Laternenmessung; None ohne Punkt oder |dz| > DZ_MAX (Kameralage)."""
    import drehprofil_punkte as DP
    B = punkte_beob([F], Z_med)
    if not B or B[0].get("schlecht"): return None
    B = B[0]; w = np.array([np.nan if v is None else v for v in B["r"]], float) if not isinstance(B["r"], np.ndarray) else B["r"]
    d = DP.punkte_direkt(np.asarray(B["zg"], float), DP.halbbreite(dict(l=-np.abs(w), r=np.abs(w))), float(Z_med["z_pfosten_oben"]), float(Z_med["r_pfosten_silh"]))
    ab = [(d[k][0] if isinstance(d[k], tuple) else d[k]) - float(punkte[k]["z"]) for k in ("bauch", "knauf", "spitze") if k in d and (punkte.get(k) or {}).get("z") is not None]
    if not ab: return None
    dz = float(np.median(ab)); return round(dz, 3) if abs(dz) <= DP.DZ_MAX else None


def glocke_aus_fotos(fotos, A, zs, Pf, mitten, dz_reg, d_min, netz=None):
    """Innenkoerper (Glocke) aus den Fotos. zs Hoehen (Pfostenfeld), Pf Pfostenblock (n, phase, R, breite), mitten {foto: Achse x}, dz_reg {foto: Hoehenversatz}.
    netz: Strahlschnitt (strahl_netz) der gebauten Laterne OHNE Innenkoerper (P1-L 17.12.): nur Pixel mit freier Sicht (freie_sicht) zaehlen; None = alte Pfostenmaske.
    -> Block dict(gueltig, profil [[z, r, n_fotos]], z_unten, z_oben, fotos, sektoren, je_foto, grund, bau_tor). gueltig = gemessen; GEBAUT wird nur mit
    bau_tor.bauen (17.12.2026: gepaart mit/ohne je Foto, tools/bau_tor.py)."""
    n, ph, R, b = int(Pf["n"]), float(Pf["phase"]), float(Pf["R"]), float(Pf.get("breite") or 0.0)
    Z = {}; je = {}; sek = {}; roh = {}; nfrei = dict(zeilen=0, zeilen_mit_freier_achse=0)
    for F in fotos:
        if F["nr"] not in mitten: continue
        px, _ = ecken_x(n, ph, F["az"], R)
        S = np.array([dunkel_zeile(zeile(F["im"], F["c"], F["sb"], A, F["q"], z, z, F["xs"], nz=1), F["hi"], F["lo"]) for z in zs])
        dz = float(dz_reg.get(F["nr"]) or 0.0); c_ = float(mitten[F["nr"]]); mz = None
        if netz is not None:                                  # Foto-Rahmen (Achse bei c_, Hoehe +dz) -> Modellrahmen: Kamera und Punkte um c_ q und dz verschieben
            q3 = np.r_[F["q"], 0.0]; C_ = np.asarray(F["C"], float) - c_ * q3 - np.array([0.0, 0.0, dz])
            mz = ~freie_sicht(C_, A, F["q"], np.asarray(zs, float) - dz, np.asarray(F["xs"], float) - c_, netz)
            nfrei["zeilen_mit_freier_achse"] += int((~mz[:, int(np.argmin(np.abs(np.asarray(F["xs"]) - c_)))]).sum()); nfrei["zeilen"] += len(zs)
        H = glocke_zeilen(S, F["xs"], c_, px, b / 2, maske_zeilen=mz); je[F["nr"]] = {}
        roh[F["nr"]] = (S, F["xs"], c_, px, b / 2, dz, mz)
        for z, h in zip(zs, H):
            if h is None: continue
            zr = round(round((float(z) - dz) / GLOCKE_DZ) * GLOCKE_DZ, 2); Z.setdefault(zr, {})[F["nr"]] = h; je[F["nr"]][zr] = round(h, 3)
        sek[F["nr"]] = int((F["az"] % 360.0) // SEKTOR_GRAD)
    prof = []
    for z in sorted(Z):
        v = Z[z]
        if len(v) < MIN_FOTOS or len({sek[k] for k in v}) < 2: continue
        a_ = np.array(list(v.values())); m = float(np.median(a_)); mad = float(np.median(np.abs(a_ - m)))
        ok = np.abs(a_ - m) <= max(3.0 * 1.4826 * mad, d_min / 2); m = float(np.median(a_[ok]))
        prof.append([z, round(m, 3), int(ok.sum())])
    # Koerper = zusammenhaengende Zeilen mit Halbbreite >= halbes Druckmindestmass, die oben an das Pfostenende reicht (haengt unter Rahmen/Krempe) oder darunter frei endet
    blk = [p for p in prof if p[1] >= d_min / 2]
    erg = dict(quelle="tools/laterne_aus_fotos.glocke_aus_fotos: dunkle Strecke um die Achse zwischen den Pfosten je Foto/Zeile (SfM-Kameras, "
                      + ("Sichtmaske gegen die gebaute Laterne ohne Innenkoerper (freie_sicht)" if netz is not None else "Pfostenmaske") + "), Mehrheit/MAD",
               fotos=sorted(je), je_foto=je, profil_alle=prof, gueltig=False, sichtmaske="modell" if netz is not None else "pfosten",
               **({"sicht": nfrei} if netz is not None else {}))
    if not blk: erg["grund"] = "keine Zeile mit Innenkoerper in >= 3 Fotos aus >= 2 Richtungen"; return erg
    # laengste zusammenhaengende Folge (Rasterabstand), darunter muss eine gemessene Himmelszeile liegen (Unterkante gesehen, kein Dach/Boden dahinter)
    folgen = []; cur = [blk[0]]
    for p in blk[1:]:
        if p[0] - cur[-1][0] <= GLOCKE_DZ + 1e-6: cur.append(p)
        else: folgen.append(cur); cur = [p]
    folgen.append(cur); g = max(folgen, key=len)
    unter = [p for p in prof if p[0] < g[0][0] - 1e-6]
    if len(g) < 3: erg["grund"] = f"Innenkoerper nur {len(g)} Zeilen (verlangt 3)"; return erg
    if not unter or unter[-1][1] >= d_min / 2: erg["grund"] = "Unterkante nicht gesehen (keine Himmelszeile unter dem Innenkoerper)"; return erg
    erg.update(gueltig=True, grund=None, profil=g, z_unten=round(g[0][0] - GLOCKE_DZ / 2, 3), z_oben=round(g[-1][0] + GLOCKE_DZ / 2, 3),
               n_fotos=int(np.median([p[2] for p in g])), sektoren=sorted({sek[k] for z in (p[0] for p in g) for k in Z[z]}))
    erg["bau_tor"] = glocke_bau_tor(g, roh, zs)
    return erg


def glocke_bau_tor(profil, roh, zs):
    """Bau-Tor des Innenkoerpers: je Foto glocke_paar_foto auf den Zeilen des Koerpers (Hoehe je Foto registriert), Urteil tools/bau_tor.py."""
    import bau_tor as BTOR
    P = {round(float(p[0]), 2): float(p[1]) for p in profil}; z0, z1 = min(P) - GLOCKE_DZ / 2, max(P) + GLOCKE_DZ / 2
    paare = {}
    for nr, (S, xs, c, px, bh, dz, mz) in roh.items():
        rz = []
        for z in zs:
            zr = round(round((float(z) - dz) / GLOCKE_DZ) * GLOCKE_DZ, 2); rz.append(P.get(zr) if z0 <= zr <= z1 else None)
        paare[nr] = glocke_paar_foto(S, xs, c, px, bh, rz, maske_zeilen=mz)
    U = BTOR.urteil(paare); U["punkte_je_foto"] = {k: (None if v is None else [round(v[0], 3), round(v[1], 3)]) for k, v in sorted(paare.items())}
    return U



def stufe(I, x, w):
    """Stufensignal |mittel(I, x..x+w) - mittel(I, x-w..x)| auf dem Gitter x (Facettenkante = Stufe, duenne Naht ~ 0)."""
    dx = float(x[1] - x[0]); k = max(1, int(round(w / dx))); c = np.r_[0.0, np.cumsum(I)]; n = len(I); s = np.zeros(n)
    for i in range(k, n - k): s[i] = abs((c[i + k] - c[i]) - (c[i] - c[i - k])) / k
    return s


def dunkelheit(I):
    """Helligkeit -> Dunkelheit 0 (Himmel) .. 1 (dunkelster Teil); Himmel = 95-%-Wert, dunkel = 5-%-Wert der Zeile."""
    hi, lo = np.percentile(I, 95), np.percentile(I, 5)
    return np.clip((hi - I) / max(hi - lo, 1e-6), 0, 1)


def dunkel_zeile(I, hi, lo_foto):
    """Dunkelheit einer Zeile gegen den Himmel (hi), normiert auf das Dunkelste DIESER Zeile (1-%-Wert): helle Pfosten vor Himmel werden ~1, auch wenn die Krempen-Untersicht
    im selben Foto viel dunkler ist; Nenner mind. ZEILE_LO_ANTEIL des Foto-Kontrasts (reine Himmelszeile bleibt ~0)."""
    lo = float(np.nanpercentile(I, 1)) if np.isfinite(I).any() else hi
    return np.clip((hi - I) / max(hi - lo, ZEILE_LO_ANTEIL * (hi - lo_foto), 1e-6), 0, 1)


def offene_zone(S, zs, x):
    """Offene Zone der Pfosten in EINEM Foto aus der Silhouette: S [Zeilen, x] Dunkelheit je Hoehe zs (Fuss .. Pfostenoberkante). Je Zeile aeussere Ausdehnung (> DUNKEL)
    und Himmelsanteil dazwischen. Offen = Himmelsanteil >= MIN_OFFEN und >= OFFEN_REL x offenster Wert, Halbbreite auf BREITE_REL wie der Median der offenen Zeilen
    (Dachfirst, Glocke hinter den Pfosten, Krempe fallen heraus). -> dict(s [Median der offenen Zeilen], z0, z1, zeilen, offen, c, h) oder (None, Grund)."""
    hf, of, ce = [], [], []
    for s in S:
        e_ = ausdehnung(np.nan_to_num(s, nan=0.0), x)
        if not e_: hf.append(np.nan); of.append(0.0); ce.append(np.nan); continue
        inn = (x > e_[0]) & (x < e_[1]); hf.append((e_[1] - e_[0]) / 2); ce.append((e_[0] + e_[1]) / 2)
        of.append(float(np.mean(s[inn] < 1 - DUNKEL)) if inn.any() else 0.0)
    hf, of, ce = np.array(hf), np.array(of), np.array(ce)
    k = of >= MIN_OFFEN
    if not k.any(): return None, f"kein Himmel zwischen den Pfosten (offen max {of.max():.2f})"
    k &= of >= OFFEN_REL * of[k].max(); hm = float(np.median(hf[k])); k &= np.abs(hf - hm) <= BREITE_REL * hm
    if k.sum() < MIN_ZEILEN: return None, f"offene Zone nur {int(k.sum())} Zeilen"
    s = np.median(np.asarray(S)[k], 0)
    e_ = ausdehnung(s, x)
    if not e_: return None, "Pfosten im Median der offenen Zeilen nicht dunkel"
    return dict(s=s, z0=float(zs[k].min()), z1=float(zs[k].max()), zeilen=int(k.sum()), offen=round(float(np.median(of[k])), 3), c=(e_[0] + e_[1]) / 2, h=(e_[1] - e_[0]) / 2), None


def profil_abweichung(halb, pm, k_grenze=1.45):
    """Abweichung eines Foto-Breitenprofils vom Median-Profil MIT freiem Massstab k (Vieleck: je Blickrichtung bis sqrt(2) breiter/schmaler - ohne k flogen am
    Schwabentor genau die Fotos aus anderen Richtungen als 'Ausreisser' raus). halb {z: (l, r)}, pm {z: halb}. -> (Median |h - k pm|, k)."""
    zz = [z for z in halb if z in pm]
    if not zz: return np.inf, 1.0
    h = np.array([(halb[z][1] - halb[z][0]) / 2 for z in zz]); p = np.array([pm[z] for z in zz])
    best = (np.inf, 1.0)
    for k in np.exp(np.linspace(-math.log(k_grenze), math.log(k_grenze), 41)):
        d = float(np.median(np.abs(h - k * p)))
        if d < best[0]: best = (d, float(k))
    return best


def familie_aus_profil(zr):
    """Haubenform aus dem Breitenprofil [(z, halb)] von der Taille (Fuss der Haube) bis zum Hals: 'zwiebel' (Bauch um > BAUCH_ANTEIL breiter als der Fuss, darueber eingezogen),
    'gerade' (monoton fallend, Rest einer Geraden < 4 % der Fussbreite), sonst 'geschweift'. None bei < 5 Hoehen."""
    if len(zr) < 5: return None
    z = np.array([p[0] for p in zr], float); r = np.array([p[1] for p in zr], float); i = int(np.argmax(r))
    if r[i] - r[0] > BAUCH_ANTEIL * r[i] and 0 < i < len(r) - 2 and r[-1] < 0.6 * r[i]: return "zwiebel"
    A = np.c_[z, np.ones_like(z)]; c = np.linalg.lstsq(A, r, rcond=None)[0]; rest = float(np.max(np.abs(A @ c - r)))
    return "gerade" if rest < 0.04 * max(r[0], 1e-6) and np.all(np.diff(r) <= 0.02 * r[0]) else "geschweift"


def zonen_aus_profil(P):
    """Zonen aus dem Median-Breitenprofil [(z, halb)] (aufsteigend, ab dem Fuss der Laterne): Pfosten bis zum Breitensprung (> 1,3 x Pfostenbreite = Krempe),
    Krempe = groesste Breite in 0,5 m ueber dem Sprung, Haubenfuss = schmalste Stelle darueber, Bauch = groesste darueber, Hals = schmalste ueber dem Bauch,
    Knauf = groesste ueber dem Hals, Nadel bis zum Ende. -> dict oder None."""
    if len(P) < 10: return None
    z = np.array([p[0] for p in P], float); r = np.array([p[1] for p in P], float)
    r_pf = float(np.percentile(r[:max(3, len(r) // 3)], 20))                     # Pfostenplateau: unten steht noch der Dachfirst (breiter) im Profil
    j0 = next((i for i in range(len(r)) if r[i] <= 1.1 * r_pf), 0)
    j = next((i for i in range(j0, len(r)) if r[i] > 1.3 * r_pf), None)
    if j is None: return None
    jk = j + int(np.argmax(r[j:][z[j:] <= z[j] + 0.5]))
    zk = zonen_ab_krempe(z, r, jk); zk["i"] = (j,) + zk["i"]
    return dict(z_pfosten_unten=float(z[j0]), z_pfosten_oben=float(z[j]), r_pfosten_silh=r_pf, **zk)


def zonen_ab_krempe(z, r, jk):
    """Haubenzonen ab der Krempe (Index jk) im Profil z/r: Taille = schmalste Stelle in 1 m darueber, Bauch = groesste darueber, Hals = schmalste ueber dem Bauch,
    Knauf = groesste in 1 m ueber dem Hals."""
    jt = jk + int(np.argmin(r[jk:][z[jk:] <= z[jk] + 1.0]))
    jb = jt + int(np.argmax(r[jt:]))
    # Hals: erste Hoehe ueber dem Bauch unter 35 % der Bauchbreite, dann weiter bis zum oertlichen Minimum (nicht das Nadelende: dort wird es wieder schmaler)
    jh = next((i for i in range(jb, len(r)) if r[i] < 0.35 * r[jb]), len(r) - 1)
    while jh + 1 < len(r) and r[jh + 1] <= r[jh] + 1e-9: jh += 1
    jn = jh + int(np.argmax(r[jh:][z[jh:] <= z[jh] + 1.0]))
    return dict(z_krempe=float(z[jk]), r_krempe=float(r[jk]), z_taille=float(z[jt]), r_taille=float(r[jt]),
                z_bauch=float(z[jb]), r_bauch=float(r[jb]), z_hals=float(z[jh]), r_hals=float(r[jh]), z_knauf=float(z[jn]), r_knauf=float(r[jn]), i=(jk, jt, jb, jh, jn))


KREMPE_DELLE = 0.05     # Krempe in der Huelle: erstes oertliches Maximum (+-0,15 m) ueber der Pfostenoberkante, ueber dem die Huelle in 0,6 m um >= 5 % einzieht (Taille)


def krempe_index(zh, r, z_median):
    """Krempe in der Huelle: die Kreis-Huelle der eckigen Krempe ist nur ihr Innenkreis (Schwabentor 0,84 m gegen Bauch 1,1 m), darum weder 'breiteste Stelle' noch fester
    Sprung ueber die Pfosten; im Median liegt sie wegen der Verschmierung von unten zu tief (Test: 0,3 m). Erstes oertliches Maximum (Fenster +-3 Zeilen) mit einer
    Einziehung >= KREMPE_DELLE in 0,6 m darueber; sonst die Zeile der Median-Krempe."""
    for i in range(1, len(zh) - 1):
        if r[i] < np.max(r[max(0, i - 3):i + 4]) - 1e-9 or r[i] <= 0: continue
        ob = (zh > zh[i]) & (zh <= zh[i] + 0.6)
        if ob.any() and np.min(r[ob]) <= (1 - KREMPE_DELLE) * r[i]: return i
    return int(np.argmin(np.abs(zh - z_median)))
KNAUF_FENSTER_M = 0.1   # Knaufradius: Halbbreiten +-0,1 m um die Knaufmitte (Restversatz der Registrierung ~5 cm)
KNAUF_MAX = 1.5


def haube_huelle(fotos, A, zs, P, Z):
    """Kreis-Huelle ueber der Krempe (Haube, Hals, Knauf, Nadelfuss) aus allen Fotos (dict mit C, az, halb) und Zonen neu: Profil = Median-Profil bis zur Krempe
    (Pfosten/Krempe wie bisher) + Huelle darueber. -> (dict(beob, zh, r, bindend), Zonen | None [Huelle ohne Taille/Bauch/Hals -> alte Zonen bleiben])."""
    beob = []
    for F in fotos:
        if len(F.get("halb_f") or F["halb"]) < 5 or F.get("C") is None: continue
        zg, l, r = profil_raster(F.get("halb_f") or F["halb"]); beob.append(dict(C=F["C"], az=F["az"], A0=np.asarray(A, float), zg=zg, l=l, r=r, nr=F["nr"]))
    if len(beob) < MIN_FOTOS: return None, None
    zh = zs[zs >= Z["z_pfosten_oben"] - 1e-6]                                    # ab der Pfostenoberkante: Krempe selbst gehoert in die Huelle (im Median zu tief verschmiert)
    if len(zh) < 10: return None, None
    band = (float(zh[0]), float(zh[-1])); zentrieren(beob, band); alle = list(beob)
    beob, weg = registrieren(beob, A, zh, band)
    if len(beob) < MIN_FOTOS: print(f"Haube Huelle: nach Registrierung nur {len(beob)} Fotos (raus {weg})"); return None, None
    r, S, bd = drehprofil(beob, A, zh); r = glaetten(r)
    P2 = [list(p) for p in P if p[0] < Z["z_pfosten_oben"] - 1e-6] + [[float(z), float(v), int(b)] for z, v, b in zip(zh, r, bd) if v > 0]
    HB = dict(beob=beob, zh=zh, r=r, S=S, bindend=bd, profil=P2, weg=weg, alle=alle)
    Z2 = zonen_ab_krempe(zh, r, krempe_index(zh, r, Z["z_krempe"]))
    if not Z2["z_krempe"] < Z2["z_taille"] < Z2["z_bauch"] < Z2["z_hals"]:
        print("Haube Huelle: Zonen ungeordnet", {k: round(v, 2) for k, v in Z2.items() if k != "i"}); return HB, None
    # Pfostenzone und Krempenbreite bleiben aus dem Median (offene Pfosten sind kein Drehkoerper; Krempe meist n-Eck wie die Pfosten - Kreis-Huelle gaebe den Innenkreis)
    Z3 = dict(Z2, z_pfosten_unten=Z["z_pfosten_unten"], z_pfosten_oben=Z["z_pfosten_oben"], r_pfosten_silh=Z["r_pfosten_silh"], r_krempe=max(Z["r_krempe"], Z2["r_krempe"]), i=None)
    Z3["z_krempe"] = max(Z2["z_krempe"], Z["z_pfosten_oben"])
    # KNAUF: kleine Kugel - die k-kleinste Huelle frisst sie bei Restversatz von wenigen cm an (Schwabentor 0,19 m, Fotos 0,22-0,27 m). Radius = Median der
    # gemessenen Halbbreiten der registrierten Fotos um die Knaufhoehe (+-KNAUF_FENSTER_M), hoechstens KNAUF_MAX x Huelle (Haubenrand von unten in den Knaufzeilen)
    kw = [float(np.nanmax(B["r"][np.abs(B["zg"] - Z3["z_knauf"]) <= KNAUF_FENSTER_M])) for B in beob if np.isfinite(B["r"][np.abs(B["zg"] - Z3["z_knauf"]) <= KNAUF_FENSTER_M]).any()]
    if len(kw) >= MIN_FOTOS and Z3["r_knauf"] > Z3["r_hals"]:
        Z3["r_knauf_huelle"] = Z3["r_knauf"]; Z3["r_knauf"] = float(max(Z3["r_knauf"], min(np.median(kw), KNAUF_MAX * Z3["r_knauf"])))
    return HB, Z3


# ---- 29.11.2026 V3-Rezept: gute Fotos + Eingabe fuer tools/drehprofil_punkte.py ------------------------------------------------------------------------
KANTE_REL = 2.0          # unscharf: Kantenbreite (px) > 2 x Median der Fotos (Bewegungs-/Fokusunschaerfe verschiebt die Silhouette um die halbe Breite)
STOER_CACHE = __import__("pfade").cache_ordner("stoermaske")   # wie stoer_sicht.CACHE / foto_stoermaske.CACHE
STOER_MAX = 0.05         # Stoermaske: > 5 % des Laternen-Ausschnitts Stoerer (Baum, Leitung, Kran) -> Foto nicht fuer Profilpunkte (stoer_sicht SICHT_MIN gilt fuer Zonen)


def foto_guete(im, c, sb, A, q, z0, z1, xr, nr, objekt):
    """Schaerfe und Stoeranteil im Laternen-Ausschnitt eines Fotos. Kantenbreite (px) = Kontrast (97.-3. Perzentil) / 99.-Perzentil des Gradienten:
    eine scharfe Himmelskante steigt in ~1-2 px, eine unscharfe in 5+. Stoerer = Anteil Stoermaske (tools/stoer_sicht.roh_maske_fuer) im Ausschnitt, None ohne Maske."""
    import cv2, flaeche_ortho as FO
    E = np.array([[A[0] + x * q[0], A[1] + x * q[1], z] for x in (-xr, xr) for z in (z0, z1)]); p = FO.projektion(E, c)[0] * sb
    x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int); H, W = im.shape[:2]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 8 or y1 - y0 < 8: return None, None
    g = im[y0:y1, x0:x1].astype(np.float32); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3) / 8.0; gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3) / 8.0
    gm = np.hypot(gx, gy); kon = float(np.percentile(g, 97) - np.percentile(g, 3)); st = None
    kb = round(kon / max(float(np.percentile(gm, 99)), 1e-6), 2)
    try:
        # Rohmaske der Kettenstufe 'stoermaske' (tools/foto_stoermaske.py --roh: Rahmen = Originalfoto, 0 = Stoerer), Ordner wie stoer_sicht.CACHE bzw. RCPARK_STOERMASKE_DIR
        W0, H0 = int(round(2 * c["cx"])), int(round(2 * c["cy"])); q0 = p / sb                     # Kamerarahmen (projektion ohne Bildskalierung sb)
        mp = os.path.join(os.environ.get("RCPARK_STOERMASKE_DIR") or STOER_CACHE, os.path.basename(os.path.dirname(os.path.abspath(objekt))), "roh", nr + ".png")
        m = cv2.imread(mp, 0) if os.path.exists(mp) else None
        if m is not None:
            m = cv2.resize(m, (W0, H0), interpolation=cv2.INTER_NEAREST) == 0 if m.shape != (H0, W0) else m == 0
            u0, v0 = np.clip(np.floor(q0.min(0)).astype(int), 0, None); u1, v1 = np.ceil(q0.max(0)).astype(int)
            st = round(float(m[v0:min(H0, v1), u0:min(W0, u1)].mean()), 4) if u1 > u0 and v1 > v0 else None
    except Exception as e_: print(f"  Stoermaske {nr}: {type(e_).__name__} {e_}")
    return kb, st


def punkte_beob(fotos, Z):
    """Fotos (dict mit C, az, halb_f/halb, ppm, el, schaerfe, stoer) -> Eingabe fuer drehprofil_punkte.punkte_laterne: Farbsilhouette in der Achsenebene auf den
    ROHEN Kamerahoehen, seitlich zentriert (zentrieren: Mitte aus dem Koerper, symmetrisch auf die schmalere Seite), Fotos mit Mangel als 'schlecht' (Grund)."""
    kb = [F["schaerfe"] for F in fotos if F.get("schaerfe")]; kb_m = float(np.median(kb)) if kb else None; out = []
    for F in fotos:
        h = F.get("halb_f") or F["halb"]
        if len(h) < 5 or F.get("C") is None: continue
        zg, l, r = profil_raster(h); B = dict(nr=F["nr"], C=F["C"], az=F["az"], A0=None, zg=zg, l=l, r=r, el=F.get("el"), ppm=F.get("ppm"), schaerfe=F.get("schaerfe"), stoer=F.get("stoer"))
        if kb_m and F.get("schaerfe") and F["schaerfe"] > KANTE_REL * kb_m: B["schlecht"] = f"unscharf: Kantenbreite {F['schaerfe']} px > {KANTE_REL} x Median {kb_m:.2f}"
        elif F.get("stoer") is not None and F["stoer"] > STOER_MAX: B["schlecht"] = f"Stoermaske {F['stoer']:.0%} > {STOER_MAX:.0%} im Laternen-Ausschnitt"
        out.append(B)
    zentrieren(out, (float(Z["z_pfosten_oben"]), float(max(B["zg"][-1] for B in out)) if out else 0.0))
    return out


# ---- Fotos ---------------------------------------------------------------------------------------------------------------------------------------
def main(argv=None):
    import cv2, flaeche_ortho as FO
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--profil"); ap.add_argument("--aus"); ap.add_argument("--bild"); ap.add_argument("--min-ppm", type=float, default=25.0)
    ap.add_argument("--root", help="Wurzel fuer fotos_dir (Standard wie flaeche_ortho)")
    ap.add_argument("--cache", help="Himmelsmasken-Cache (Standard audit/himmel_cache; nur lesen)")
    ap.add_argument("--roh", help="Foto-Profile (Kamera, Blickrichtung, Halbbreiten) als JSON fuer Nachrechnungen/Tests")
    a = ap.parse_args(argv)
    if a.root: FO.ROOT = a.root
    od = os.path.dirname(os.path.abspath(a.objekt)); Au = os.path.join(od, "audit"); pp = a.profil or os.path.join(Au, "dach_profil.json")
    try: D = json.load(open(pp))
    except Exception: print("kein Dachprofil", pp); return 3
    SF = D.get("spitze_foto") or {}
    if not SF.get("gueltig") or not SF.get("einzel"): print("kein gueltiger Block spitze_foto (tools/spitze_aus_umriss.py)"); return 3
    from bauteile import spitze_ab
    A = np.array(SF["achse"], float); z_fuss = spitze_ab(SF) or float(SF["profil"][0][0]); z_top = float(SF["spitze_z"]) + 1.5
    # 23.11.2026 FOTOAUSWAHL ueber ALLE Kameras (vorher nur spitze_foto.einzel: am Schwabentor 10 Fotos aus 16 Grad Blickrichtung): Laterne ganz im Bild, gross genug
    # (--min-ppm) und FREI VOR HIMMEL (Himmelsmaske aus dem Cache von spitze_aus_umriss/dach_aus_fotos: Randpunkte neben der Laterne von der Krempe bis zur Spitze);
    # Fotos ohne Maske nur, wenn spitze_aus_umriss sie schon vor dem Himmel gemessen hat (einzel). Je 45-Grad-Sektor die besten, damit viele Richtungen zaehlen.
    import dach_aus_fotos as DA
    _, cams = FO.kameras_laden(a.objekt); sf_ein = {e[0] for e in SF["einzel"]}; cache = a.cache or os.path.join(Au, "himmel_cache")
    r_max = max([float(p[1]) for p in SF["profil"] if p[0] >= z_fuss - 1e-6] or [1.5]); xr_ = (1.25 * r_max + 0.2, 1.25 * r_max + 0.5)
    z_rand = np.linspace(float(SF.get("krempe_roh_z") or SF.get("krempe_z") or z_fuss + 1.0), float(SF["spitze_z"]), 8)
    kand = []; gruende = {}
    def grund(g): gruende[g] = gruende.get(g, 0) + 1
    for nr, (c, pf) in sorted(cams.items()):
        W0, H0 = c.get("bild") or (c["cx"] * 2, c["cy"] * 2)
        C = FO.projektion(np.array([[A[0], A[1], 0.0]]), c)[2]; az = math.degrees(math.atan2(C[1] - A[1], C[0] - A[0])); q = np.array([math.sin(math.radians(az)), -math.cos(math.radians(az))])
        ecken = np.array([[A[0] + x * q[0], A[1] + x * q[1], z] for x in (-xr_[1], xr_[1]) for z in (z_fuss, z_top)])
        pe, ze, _ = FO.projektion(ecken, c)
        if (ze <= 0).any() or (pe[:, 0] < 0).any() or (pe[:, 1] < 0).any() or (pe[:, 0] > W0 - 1).any() or (pe[:, 1] > H0 - 1).any(): grund("Laterne nicht ganz im Bild"); continue
        p0 = FO.projektion(np.array([[A[0], A[1], z_fuss + 2]]), c)[0]; p1 = FO.projektion(np.array([[A[0] + q[0], A[1] + q[1], z_fuss + 2]]), c)[0]; ppm0 = float(np.linalg.norm(p1 - p0))
        if ppm0 < a.min_ppm: grund("zu klein (px/m)"); continue
        M_, s_ = DA.himmel_laden(dict(name=nr, W0=int(round(W0)), H0=int(round(H0)), foto=pf), cache, nur_cache=True)
        if M_ is None:
            if nr not in sf_ein: grund("keine Himmelsmaske"); continue
            ha = None
        else:
            sm = M_.shape[1] / float(W0); ha = himmel_anteil(M_, lambda X: (FO.projektion(X, c)[0] * sm,), A, q, z_rand, (-xr_[1], -xr_[0], xr_[0], xr_[1]))
            if ha < MIN_HIMMEL: grund("nicht frei vor Himmel"); continue
        kand.append((ppm0, az, nr, c, pf, ha))
    kand_alle = list(kand)                                                            # P1-L 17.12.: alle zugelassenen Fotos (Glocke waehlt daraus nach Sicht)
    kand = fotos_streuen(kand)
    print(f"Fotoauswahl: {len(kand)} Fotos aus Sektoren {sorted({int((k[1] % 360) // SEKTOR_GRAD) for k in kand})}; verworfen {gruende}")
    zs = np.round(np.arange(z_fuss, z_top, 0.05), 2); fotos = []

    def lade(ppm0, az, nr, c, pf, ha):
        """Ein Foto laden und vermessen (Breitenprofil, Farbsilhouette, Guete) -> dict F | None (17.12.2026 aus der Schleife gezogen: Glocke laedt Zusatzfotos)."""
        im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
        if im is None: return None
        sb = im.shape[1] / (c["cx"] * 2)                                                          # uint8 behalten (17 Fotos x 12 MP; float waeren 0,8 GB)
        q = np.array([math.sin(math.radians(az)), -math.cos(math.radians(az))]); ppm = ppm0 * sb
        if ppm < a.min_ppm: return None
        xs = np.arange(-max(2.5, xr_[1]), max(2.5, xr_[1]), 0.5 / ppm)
        # Breitenprofil in voller Aufloesung (aeussere Ausdehnung der Dunkelheit je Hoehe; Himmel/Dunkel je Foto aus einem Referenzband ueber die ganze Laterne)
        ref = zeile(im, c, sb, A, q, z_fuss, z_top - 1.0, xs, nz=25); hi = np.nanpercentile(ref, 97); lo = np.nanpercentile(ref, 3)
        dk = lambda I: np.clip((hi - I) / max(hi - lo, 1e-6), 0, 1)
        halb = {}
        for z in zs:
            s = dk(np.nan_to_num(zeile(im, c, sb, A, q, z, z, xs, nz=1), nan=hi)); e_ = ausdehnung(s, xs, schwelle=NADEL_DUNKEL if z > SF.get("krempe_z", z_fuss) + 3 else DUNKEL)
            if e_: halb[float(z)] = (e_[0], e_[1])
        # 23.11.2026 FARB-SILHOUETTE fuer die Haube (Huelle): Grauwert-Dunkelheit versagt vor tiefblauem Himmel (Himmel dunkler als das helle Kupfergruen - commons_orig2__190/191,
        # Haube 'endete' 1 m zu tief); Farbabstand zum Himmel (Median der Randpixel neben der Laterne, frei vor Himmel geprueft) trennt beides.
        imc = cv2.imread(pf)
        halb_f = farb_halb(lambda z0, z1, nz: zeile(imc, c, sb, A, q, z0, z1, xs, nz=nz), xs, zs, xr_[0], (z_fuss, z_top - 1.0),
                           lambda z: NADEL_DUNKEL if z > SF.get("krempe_z", z_fuss) + 3 else DUNKEL) if imc is not None else {}
        imc = None                                                                  # Farbbild freigeben (Speicher)
        C_ = FO.projektion(np.array([[A[0], A[1], 0.0]]), c)[2]; el = math.degrees(math.atan2(float(z_fuss + 3.0 - C_[2]), float(np.hypot(C_[0] - A[0], C_[1] - A[1]))))
        sch_, st_ = foto_guete(im, c, sb, A, q, z_fuss, z_top, xr_[1], nr, a.objekt)                # 29.11.2026 V3-Rezept: gute Fotos (scharf, Stoermaske frei)
        F = dict(nr=nr, az=az, ppm=ppm, c=c, sb=sb, q=q, xs=xs, dk=dk, hi=hi, lo=lo, halb=halb, im=im, pf=pf, himmel=ha, C=[float(v) for v in C_], el=el, halb_f=halb_f,
                          schaerfe=sch_, stoer=st_)
        print(f"{nr}: az {az:6.1f} Hoehenwinkel {el:5.1f} ppm {ppm:.0f} Hoehen {len(halb)} Kantenbreite {sch_} px Stoerer {st_}")
        return F

    for k_ in kand:
        F = lade(*k_)
        if F is not None: fotos.append(F)
    # NEBENFUND P1-L 17.12.2026 (bewusst NICHT mitgeaendert, MM70 ein Messgeraet-Wechsel je Schritt): in der alten Schleife band 'dk' (lambda) hi/lo spaet - ALLE Fotos
    # nutzten fuer F['dk'] (Nadel, Facettenband der Haube) die Normierung des LETZTEN Fotos. Mit eigener Normierung je Foto aendert sich auf 031419 die Facettenprobe
    # (haube n 12 -> 4) und die Nadelstreuung 0,42 -> 0,40 (Bau unveraendert: Profilpunkte rund gehen vor). Altes Verhalten hier nachgebildet; Umstellung = eigener Schritt.
    if fotos and os.environ.get("RCPARK_LATERNE_DK_JE_FOTO") != "1":
        hi_l, lo_l = fotos[-1]["hi"], fotos[-1]["lo"]
        for F in fotos: F["dk"] = lambda I, hi_=hi_l, lo_=lo_l: np.clip((hi_ - I) / max(hi_ - lo_, 1e-6), 0, 1)
    if len(fotos) < MIN_FOTOS: return schreiben(D, pp, a, dict(gueltig=False, grund=f"nur {len(fotos)} Fotos mit >= {a.min_ppm} px/m"), 4)
    # Median-Breitenprofil (Halbbreite = halbe Ausdehnung, Mitte = Mitte der Ausdehnung)
    def median_profil(fs):
        P_ = []
        for z in zs:
            v = [(F["halb"][float(z)][1] - F["halb"][float(z)][0]) / 2 for F in fs if float(z) in F["halb"]]
            if len(v) >= MIN_FOTOS: P_.append([float(z), float(np.median(v)), len(v)])
        return P_
    P = median_profil(fotos)
    # Ausreisser-Fotos (falsche Kamera, Laterne hinter Traufe/Giebel, Fremdkoerper): Halbbreiten weichen im Median > ABW_M vom Median aller ab -> raus
    pm = {p[0]: p[1] for p in P}; weg = []
    for F in fotos:
        d_, F["k_profil"] = profil_abweichung(F["halb"], pm)                     # freier Massstab: Vieleck je Blickrichtung verschieden breit
        if d_ > ABW_M: weg.append(F["nr"])
    fotos_alle = list(fotos)                                                      # Huelle der Haube: eigene Registrierung + Ausreisserprobe (Hoehenversatz, Farbsilhouette)
    if weg:
        fotos = [F for F in fotos if F["nr"] not in weg]; print("Ausreisser-Fotos (Breitenprofil):", weg)
        if len(fotos) < MIN_FOTOS: return schreiben(D, pp, a, dict(gueltig=False, grund=f"nach Ausreissern nur {len(fotos)} Fotos", ausreisser=weg), 4)
        P = median_profil(fotos)
    Z = zonen_aus_profil(P)
    if Z is None: return schreiben(D, pp, a, dict(gueltig=False, grund="Zonen (Pfosten/Krempe/Haube/Hals) im Breitenprofil nicht gefunden", profil=P), 4)
    # 23.11.2026 HAUBE ALS DREHKOERPER: ueber der Krempe Sehstrahl-Huelle (Kreis) statt Median der Halbbreiten (Krempe von unten ragt in die Taillen-Zeilen), Zonen neu
    HB, HZ = haube_huelle(fotos_alle, A, zs, P, Z)
    if HZ is not None: Z = HZ
    # 29.11.2026 V3-REZEPT: Profilpunkte aus guten Fotos (tools/drehprofil_punkte.py) - Krempe/Bauch/Hals/Knauf/Spitze je Foto, Mehrheit/MAD; Baustein nimmt sie vor der Huelle
    Z_med = zonen_aus_profil(P) or Z                                                 # Pfostenoberkante/-silhouette aus dem Median-Profil (Huelle aendert sie nicht)
    PPB = punkte_beob(fotos_alle, Z_med)
    if a.roh and HB is not None and "alle" in HB:
        json.dump(dict(achse=[float(A[0]), float(A[1])], zh=[float(z) for z in HB["zh"]], P=P, Z0={k: v for k, v in zonen_aus_profil(P).items() if k != "i"},
                       beob=[dict(nr=B["nr"], C=B["C"], az=B["az"], A0=[float(v) for v in B["A0"]], zg=[float(z) for z in B["zg"]], dz=B.get("dz"), mitte=B.get("mitte"), rest=B.get("rest"), l=[None if not np.isfinite(v) else round(float(v), 4) for v in B["l"]],
                                  r=[None if not np.isfinite(v) else round(float(v), 4) for v in B["r"]]) for B in HB["alle"]], gut=[B["nr"] for B in HB["beob"]],
                       Z_med={k: v for k, v in Z_med.items() if k != "i"}, pfosten=None, punkte_beob=[dict(nr=B["nr"], C=B["C"], az=B["az"], zg=[float(z) for z in B["zg"]], el=B.get("el"), ppm=B.get("ppm"), schlecht=B.get("schlecht"),
                                         schaerfe=B.get("schaerfe"), stoer=B.get("stoer"), w=[None if not np.isfinite(v) else round(float(v), 4) for v in B["r"]]) for B in PPB]), open(a.roh, "w"))
    # Nadel: ueber dem Knauf die oberste Hoehe, die durchgehend (Luecken <= 0,15 m) im schmalen Fenster an der Knaufmitte dunkel ist (Mischpixel: NADEL_DUNKEL);
    # nur das Fenster +-NADEL_FENSTER_M, damit Oberleitungen/Draehte weiter seitlich nicht zaehlen. Je Foto, dann Median.
    spitzen = []; nadel_einzel = {}
    for F in fotos:
        e_k = F["halb"].get(round(min(F["halb"], key=lambda z: abs(z - Z["z_knauf"])), 2)) if F["halb"] else None
        if not e_k: continue
        ck = (e_k[0] + e_k[1]) / 2; xw = ck + np.arange(-NADEL_FENSTER_M, NADEL_FENSTER_M, 0.25 / F["ppm"]); top = None; leer = 0
        for z in zs[zs >= Z["z_knauf"]]:
            if float(np.max(F["dk"](np.nan_to_num(zeile(F["im"], F["c"], F["sb"], A, F["q"], z, z, xw, nz=1), nan=255.0)))) > NADEL_DUNKEL: top = float(z); leer = 0
            elif top is not None:
                leer += 1
                if leer > 3: break
        if top is None: continue
        nadel_einzel[F["nr"]] = top
        if Z["z_knauf"] + 0.3 <= top <= zs[-1] - 0.2: spitzen.append(top)     # Nadel ueberhaupt gesehen (nicht nur der Knauf) und Himmel darueber (nicht Suchende)
    # Pfosten: OFFENE ZONE je Foto aus der Silhouette (23.11.2026; vorher festes Band PF_BAND der Pfostenhoehe - lag in Fotos von unten am Dachfirst):
    # Zeilen vom Laternenfuss bis zur Pfostenoberkante, Dunkelheit je Zeile normiert (helle Pfosten vor Himmel), offene Zeilen = Himmel zwischen den Pfosten.
    zpf = zs[(zs >= zs[0]) & (zs <= Z["z_pfosten_oben"] + 1e-6)]
    bp, bh = [], []; zu_offen = {}
    for F in fotos:
        S = np.array([dunkel_zeile(zeile(F["im"], F["c"], F["sb"], A, F["q"], z, z, F["xs"], nz=1), F["hi"], F["lo"]) for z in zpf])
        oz, g_ = offene_zone(S, zpf, F["xs"]) if len(zpf) >= MIN_ZEILEN else (None, "Pfostenzone zu kurz")
        if oz: bp.append(dict(az=F["az"], x=F["xs"], s=oz["s"], c=oz["c"], h=oz["h"], nr=F["nr"], band=[round(oz["z0"], 2), round(oz["z1"], 2)], offen=oz["offen"]))
        else: zu_offen[F["nr"]] = g_                  # kein Himmel zwischen den Pfosten (Glocke/Dach dahinter/verdeckt) -> fuer die Pfostenzahl nicht verwendbar
        zb0, zb1 = Z["z_bauch"] + HB_BAND[0] * (Z["z_hals"] - Z["z_bauch"]), Z["z_bauch"] + HB_BAND[1] * (Z["z_hals"] - Z["z_bauch"])
        I = np.nan_to_num(zeile(F["im"], F["c"], F["sb"], A, F["q"], zb0, zb1, F["xs"]), nan=255.0)
        sd = F["dk"](I); e_ = ausdehnung(sd, F["xs"])
        if e_:
            st = stufe(I, F["xs"], STUFE_W_M); inn = (F["xs"] > e_[0] + STUFE_W_M) & (F["xs"] < e_[1] - STUFE_W_M)
            if inn.sum() > 10:
                st = np.where(inn, (st - st[inn].mean()) / max(st[inn].std(), 1e-6), 0.0) / 10.0
                bh.append(dict(az=F["az"], x=F["xs"], s=st, c=(e_[0] + e_[1]) / 2, h=(e_[1] - e_[0]) / 2, nr=F["nr"]))
    erg = dict(quelle="tools/laterne_aus_fotos.py: Kanten im Inneren der Silhouette in voller Fotoaufloesung (Pfosten gegen Himmel, Facettenstufen der Haube) mit den SfM-Kameras",
               achse=[round(float(A[0]), 3), round(float(A[1]), 3)], z_fuss=round(z_fuss, 2), fotos=[F["nr"] for F in fotos],
               az_bereich=[round(min(F["az"] for F in fotos), 1), round(max(F["az"] for F in fotos), 1)], ausreisser=weg, pfosten_verdeckt=zu_offen,
               profil=[[round(p[0], 2), round(p[1], 3), p[2]] for p in P], zonen={k: round(v, 3) for k, v in Z.items() if k != "i"})
    if len(bp) >= MIN_FOTOS:
        E, n, ab = ecken_bewerten(bp, offen=True); hm = float(np.median([B["h"] for B in bp]))
        # Pfostenbreite: Breite der Dunkelheit (> DUNKEL) um die beiden aeussersten Pfosten je Foto
        br = []
        for B in bp:
            for sg in (-1, 1):
                j = np.where(B["s"] > DUNKEL)[0]; j = j[(B["x"][j] - B["c"]) * sg > 0]
                if not len(j): continue
                k0 = j[-1] if sg > 0 else j[0]; k = k0
                while 0 < k < len(B["x"]) - 1 and B["s"][k - sg] > DUNKEL: k -= sg
                br.append(abs(B["x"][k0] - B["x"][k]))
        b = float(np.median(br)) if br else None; R = E[n]["R"]
        st_ = E[n].get("stimmen") or {}; sn = int(st_.get(str(n), 0))      # Formfamilie: die Eckenzahl muss in >= MIN_FAMILIE Fotos einzeln gewinnen
        fpf = float(np.median([np.max(np.abs(ecken_x(n, E[n]["phase"], B["az"])[0])) for B in bp]))      # Silhouette eines n-Ecks in dieser Lage = Umkreis x max|sin|
        erg["pfosten"] = dict(n=n, phase=E[n]["phase"], R=round(R, 3), silh_faktor=round(fpf, 3), breite=None if b is None else round(b, 3), abstand=ab, fotos=len(bp),
                              band=[round(float(np.median([B["band"][0] for B in bp])), 2), round(float(np.median([B["band"][1] for B in bp])), 2)],
                              baender={B["nr"]: B["band"] for B in bp}, mitten={B["nr"]: round(float(B["c"]), 3) for B in bp}, offen={B["nr"]: B["offen"] for B in bp}, az_bereich=[round(min(B["az"] for B in bp), 1), round(max(B["az"] for B in bp), 1)],
                              kandidaten={str(k): v for k, v in E.items()}, t=E[n].get("t"), t_grenze=t_grenze(len(bp)), stimmen=st_,
                              eindeutig=bool(E[n].get("t", 0) >= t_grenze(len(bp)) and sn >= MIN_FAMILIE))
    else: erg["pfosten_grund"] = f"nur {len(bp)} Fotos mit offener Pfostenzone (verlangt {MIN_FOTOS}) - keine Pfostenzahl, kein offener Bau"
    if len(bh) >= MIN_FOTOS:
        E, n, ab, ds = ecken_bewerten_beide(bh, offen=False)
        sg = 1 if ds == "kameras" else -1
        f = float(np.median([np.max(np.abs(ecken_x(n, E[n]["phase"], sg * B["az"])[0])) for B in bh]))      # Silhouette = Umkreis x max|sin|
        erg["haube"] = dict(n=n, phase=sg * E[n]["phase"], silh_faktor=round(f, 3), abstand=ab, fotos=len(bh), drehsinn=ds, kandidaten={str(k): v for k, v in E.items()},
                            band=[round(zb0, 2), round(zb1, 2)], t=E[n].get("t"), t_grenze=t_grenze(len(bh)), eindeutig=bool(E[n].get("t", 0) >= t_grenze(len(bh))))
    # 23.11.2026 QUERSCHNITT + PROFIL DER HAUBE aus der Sehstrahl-Huelle (Kreis/n-Eck durch Synthese, Fotobeleg >= MIN_FAMILIE Fotos), Familie aus dem Huellenprofil
    fam_h = None
    if HB is not None and HZ is not None:
        zb_ = (Z["z_taille"], Z["z_hals"]); Pf_q = erg.get("pfosten") or {}
        Q = querschnitt_haube(HB["beob"], A, HB["zh"], zb_, Z["r_bauch"], facetten=erg.get("haube"), n_fallback=Pf_q.get("n"), phase_fallback=float(Pf_q.get("phase") or 0.0))
        rq, Sq, bq = (HB["r"], HB["S"], HB["bindend"]) if Q["art"] == "rund" else drehprofil(HB["beob"], A, HB["zh"], Q["n"], Q["phase"])
        if Q["art"] != "rund": rq = glaetten(rq)
        sel = (HB["zh"] >= zb_[0] - 1e-6) & (HB["zh"] <= zb_[1] + 1e-6)
        bind_f = sorted({HB["beob"][i]["nr"] for i in range(len(HB["beob"])) for j in np.where(sel)[0] if Sq[i, j] <= 1.05 * rq[j] + 1e-3})
        fam_h = familie_aus_profil([(float(z), float(v)) for z, v in zip(HB["zh"][sel], rq[sel])])
        oben = HB["zh"] <= Z["z_knauf"] + 0.5
        erg["haube_huelle"] = dict(querschnitt=Q, profil=[[round(float(z), 2), round(float(v), 3), int(b)] for z, v, b in zip(HB["zh"][oben], rq[oben], bq[oben])],
                                   familie=fam_h if len(bind_f) >= MIN_FAMILIE else None, bindende_fotos=bind_f, k_huelle=K_HUELLE,
                                   registrierung=dict(dz={B["nr"]: B["dz"] for B in HB["beob"]}, mitte={B["nr"]: round(B["mitte"], 3) for B in HB["beob"]},
                                                      rest={B["nr"]: B.get("rest") for B in HB["beob"]}, weg=HB["weg"]),
                                   quelle="Sehstrahl-Huelle ueber der Krempe: je Foto groesster Querschnitt ganz in der Silhouette, Radius = " + f"{K_HUELLE}.-kleinster Fotowert")
        print(f"Haube Huelle: Querschnitt {Q['art']} {Q.get('n')} ({Q['quelle']}; Kreis-Rest {Q['rest_kreis']} m, bestes {Q['n_best']}-Eck {Q['rest_best']} m, t {Q['t']}, besser {Q['besser_fotos']}), "
              f"Familie {fam_h}, bindend {len(bind_f)} Fotos, raus {list(HB['weg'])}, dz {[B['dz'] for B in HB['beob']]}; Taille z {Z['z_taille']:.2f} r {Z['r_taille']:.2f}, Bauch z {Z['z_bauch']:.2f} r {Z['r_bauch']:.2f}, Hals z {Z['z_hals']:.2f} r {Z['r_hals']:.2f}, Knauf z {Z['z_knauf']:.2f} r {Z['r_knauf']:.2f}")
    import drehprofil_punkte as DP
    Pf_pp = erg.get("pfosten") or {}
    erg["profil_punkte"] = DP.punkte_laterne(PPB, A, float(Z_med["z_pfosten_oben"]), float(Z_med["r_pfosten_silh"]), n_krempe=Pf_pp.get("n"), phase_krempe=float(Pf_pp.get("phase") or 0.0),
                                               rahmen_dicke=(float(Pf_pp["breite"]) if Pf_pp.get("breite") and os.environ.get("RCPARK_LATERNE_RAHMEN") == "1" else None))
    # P1-L 17.12.2026 (MM88): Rahmen wie gebaut in der Vorhersage nur als Probe (RCPARK_LATERNE_RAHMEN=1) - gepaart SCHLECHTER (40 Fotos g2_laterne_181526: 15 besser /
    # 24 schlechter, Fussradius 0,317 -> 0,696 m, MAD 0,063 -> 0,380 = Fotos uneinig). Ursache: die gebaute Schuerze (Trichter) ist nicht die Fotoform (Untersicht flach,
    # Fotoauftrag); Abweichung im Register tools/mess_bau_register.json als benannte Ausnahme.
    pp_ = erg["profil_punkte"]
    print("Profilpunkte:", "gueltig" if pp_["gueltig"] else f"UNGUELTIG ({pp_.get('grund')})", {k: (v.get("z"), v.get("r"), v.get("n")) for k, v in (pp_.get("punkte") or {}).items() if isinstance(v, dict) and "z" in v},
          "Querschnitt Haube", (pp_.get("querschnitt_haube") or {}).get("art"), "raus", pp_.get("fotos_weg"))
    # 17.12.2026 P-W: Innenkoerper (Glocke) zwischen den Pfosten - nur mit gemessenen Pfosten (Lagen) und Fotos mit gemessener Achse (offene Pfostenzone)
    if Pf_pp.get("n") and Pf_pp.get("R") and Pf_pp.get("mitten"):
        d_min_ = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
        zk_ = ((pp_.get("punkte") or {}).get("krempe") or {}).get("z") or float(Z_med["z_pfosten_oben"])
        zg_ = np.round(np.arange(float(Z_med.get("z_pfosten_unten", zs[0])), float(zk_) + 1e-6, GLOCKE_DZ), 2)
        netz_, netz_grund = (None, "RCPARK_GLOCKE_SICHT=pfosten (Rot-Probe: alte Pfostenmaske)") if os.environ.get("RCPARK_GLOCKE_SICHT") == "pfosten" else modell_netz(erg, SF)
        if netz_ is None: print(f"WARNUNG Glocke ohne Sichtmaske gegen das Modell: {netz_grund} - Messung wie vor P1-L (Pfostenmaske)")
        fg_, mit_, dzg_ = [F for F in fotos if F["nr"] in Pf_pp["mitten"]], dict(Pf_pp["mitten"]), dict(pp_.get("registrierung") or {})
        wahl_ = None
        if netz_ is not None and os.environ.get("RCPARK_GLOCKE_ZUSATZ") != "0":
            # P1-L 17.12.2026: Zusatzfotos fuer den Innenkoerper nach SICHT (MM72): die Laternenauswahl (fotos_streuen, je Sektor die meisten px/m) nimmt fast nur steile
            # Nahfotos - dort liegt hinter der Achse die Krempen-Untersicht; die flachen Fernblicke, die frei durch das Pfostenfeld sehen, fehlten (Probe 031419: 0 von 34).
            geladen_ = {F["nr"] for F in fotos}
            wahl_, zaehl_ = glocke_fotos_waehlen([k_ for k_ in kand_alle if k_[2] not in geladen_], A, zg_, netz_, FO)
            zpf_ = zs[(zs >= zs[0]) & (zs <= Z["z_pfosten_oben"] + 1e-6)]; Pk_ = pp_.get("punkte") or {}; zus_ = []
            for k_ in wahl_:
                F = lade(*k_)
                if F is None: zaehl_["nicht_ladbar"] += 1; continue
                S_ = np.array([dunkel_zeile(zeile(F["im"], F["c"], F["sb"], A, F["q"], z, z, F["xs"], nz=1), F["hi"], F["lo"]) for z in zpf_])
                oz_, _ = offene_zone(S_, zpf_, F["xs"]) if len(zpf_) >= MIN_ZEILEN else (None, None)
                dz_ = foto_hoehenversatz(F, Z_med, Pk_)
                if oz_ is None: zaehl_["ohne_achse"] += 1; F["im"] = None; continue
                if dz_ is None: zaehl_["ohne_registrierung"] += 1; F["im"] = None; continue
                mit_[F["nr"]] = round(float(oz_["c"]), 3); dzg_[F["nr"]] = dz_; zus_.append(F)
            zaehl_["dazu"] = len(zus_); fg_ = fg_ + zus_
            print(f"Glocke Kamerawahl nach Sicht: {zaehl_}")
        erg["glocke"] = glocke_aus_fotos(fg_, A, zg_, Pf_pp, mit_, dzg_, d_min_, netz=netz_)
        if wahl_ is not None: erg["glocke"].update(kamerawahl=zaehl_, zusatz_fotos={F["nr"]: dict(dz=dzg_[F["nr"]], mitte=mit_[F["nr"]]) for F in zus_})
        if netz_ is None: erg["glocke"]["sichtmaske_grund"] = netz_grund
        gl_ = erg["glocke"]
        bt_ = gl_.get("bau_tor") or {}
        print("Glocke:", (f"z {gl_['z_unten']:.2f}..{gl_['z_oben']:.2f}, r max {max(p[1] for p in gl_['profil']):.2f}, ~{gl_['n_fotos']} Fotos; BAU-TOR "
                          + (f"bestanden ({bt_.get('n_besser')} besser / {bt_.get('n_schlechter')} schlechter, Mittel {bt_.get('delta_mittel'):+.3f})" if bt_.get("bauen") else
                             f"NICHT GEBAUT ({bt_.get('grund')}) -> Fleck + Fotoauftrag Innenkoerper")) if gl_["gueltig"] else f"nicht gebaut ({gl_['grund']})")
    else: erg["glocke"] = dict(gueltig=False, grund="keine gemessenen Pfosten (Lage/Achse je Foto) - Innenkoerper nicht messbar")
    # Formfamilie der Haube je Foto (Taille .. Hals)
    fam = {}
    for F in fotos:
        zr = [(z, (e_[1] - e_[0]) / 2) for z, e_ in sorted(F["halb"].items()) if Z["z_taille"] - 1e-6 <= z <= Z["z_hals"] + 1e-6]
        f_ = familie_aus_profil(zr)
        if f_: fam[f_] = fam.get(f_, 0) + 1
    fa = max(fam, key=fam.get) if fam else None
    einig = fa is not None and fam[fa] >= MIN_FAMILIE and all(v < fam[fa] for k, v in fam.items() if k != fa)     # Mehrheit, kein Gleichstand
    if (erg.get("haube_huelle") or {}).get("familie"): fa, einig = erg["haube_huelle"]["familie"], True        # Huelle aus >= MIN_FAMILIE bindenden Fotos schlaegt Einzelprofile
    erg.update(familie=fa if einig else None, familie_stimmen=fam, nadel_einzel=nadel_einzel, nadel_z=round(float(np.median(spitzen)), 2) if len(spitzen) >= MIN_FOTOS else None,
               nadel_streuung=round(float(np.median(np.abs(np.array(spitzen) - np.median(spitzen)))), 2) if len(spitzen) >= MIN_FOTOS else None)
    if erg["nadel_z"] is not None and erg["nadel_streuung"] > NADEL_STREUUNG_M:
        erg.update(nadel_grund=f"Nadelende streut {erg['nadel_streuung']} m (> {NADEL_STREUUNG_M}) - Bauteil nimmt spitze_foto.spitze_z", nadel_z_roh=erg["nadel_z"], nadel_z=None)
    ok_ = erg.get("pfosten", {}).get("eindeutig") and erg.get("haube") is not None and erg["familie"] is not None
    Pf_ = erg.get("pfosten") or {}
    g_ = [] if ok_ else ([erg.get("pfosten_grund")] if not Pf_ else [] if Pf_.get("eindeutig") else
                         [f"Pfosten-Eckenzahl {Pf_.get('n')} nicht eindeutig (t {Pf_.get('t')} / Grenze {Pf_.get('t_grenze')}, Stimmen {Pf_.get('stimmen')}, verlangt >= {MIN_FAMILIE})"])
    g_ += [] if ok_ or erg.get("haube") is not None else [f"Haube ohne >= {MIN_FOTOS} Fotos"]
    g_ += [] if ok_ or erg["familie"] is not None else [f"Haubenfamilie ohne >= {MIN_FAMILIE} einige Fotos"]
    erg.update(gueltig=bool(ok_), grund=None if ok_ else "; ".join(g_),
               annahmen=["ANNAHME: regelmaessiges n-Eck um die Dachachse (Lage aus dach_profil.json)",
                         "ANNAHME: Krempe hat die Eckenzahl und Lage der Pfosten (Dach ueber dem Pfostenviereck); Haube: Querschnitt siehe haube_huelle.querschnitt (Fotobeleg oder benannte ANNAHME)",
                         "Pfostenbreite = Breite der Dunkelheit um die aeusseren Pfosten (Unschaerfe macht sie etwas breiter)", "Innenkoerper (Glocke) siehe Block glocke (Drehprofil aus der dunklen Strecke zwischen den Pfosten; Zifferblaetter nicht gebaut)"])
    if not ok_: print("UNGUELTIG:", erg["grund"])
    print(f"Pfosten {erg.get('pfosten', {}).get('n')} (Stimmen {erg.get('pfosten', {}).get('stimmen')}, t {erg.get('pfosten', {}).get('t')}, Band {erg.get('pfosten', {}).get('band')}, Abstand {erg.get('pfosten', {}).get('abstand')}, R {erg.get('pfosten', {}).get('R')}, Breite {erg.get('pfosten', {}).get('breite')}); "
          f"Haube {erg.get('haube', {}).get('n')} (Abstand {erg.get('haube', {}).get('abstand')}); Familie {erg['familie']} {fam}; Nadel z {erg['nadel_z']}")
    if a.bild:
        try: bild(fotos, A, erg, a.bild)
        except Exception as e: print("Bild fehlgeschlagen:", e)
    return schreiben(D, pp, a, erg, 0 if ok_ else 4)


def schreiben(D, pp, a, erg, rc):
    if a.aus: json.dump(erg, open(a.aus, "w"), indent=1); print("->", a.aus)
    else: D["laterne_foto"] = erg; json.dump(D, open(pp, "w"), indent=1); print("->", pp, "(Block laterne_foto)")
    return rc


def bild_auswahl(fotos, k=4, min_abstand=20.0):
    """Bis k Fotos fuer das Pruefbild: zuerst verschiedene Blickrichtungen (>= min_abstand Grad auseinander, je die meisten px/m), dann nach px/m auffuellen."""
    o = sorted(fotos, key=lambda F: -F["ppm"]); aus = []
    for F in o:
        if len(aus) < k and all(abs((F["az"] - G["az"] + 180) % 360 - 180) >= min_abstand for G in aus): aus.append(F)
    for F in o:
        if len(aus) < k and F not in aus: aus.append(F)
    return aus


def bild(fotos, A, erg, aus):
    """Pruefbild: bis 4 Fotos aus verschiedenen Blickrichtungen (Ausschnitt um die Laterne) mit den vorhergesagten Pfosten (gruen, in der offenen Zone DIESES Fotos,
    Zonengrenzen als kurze Querstriche) und Haubenkanten (magenta, im Bauchband)."""
    import cv2, flaeche_ortho as FO
    Z = erg["zonen"]; kach = []; Pf = erg.get("pfosten") or {}
    mit_pf = [F for F in fotos if F["nr"] in (Pf.get("baender") or {})]
    for F in bild_auswahl(mit_pf if len(mit_pf) >= 4 else fotos):                  # gezeigt werden die Fotos, die die Pfosten tragen (offene Zone gefunden)
        im = cv2.imread(F["pf"]) if F.get("pf") else cv2.cvtColor(F["im"], cv2.COLOR_GRAY2BGR); c, sb, q = F["c"], F["sb"], F["q"]
        P_ = lambda x, z: tuple(int(v) for v in (FO.projektion(np.array([[A[0] + x * q[0], A[1] + x * q[1], z]]), c)[0] * sb)[0])
        if Pf and F["nr"] in (Pf.get("baender") or {}):
            xe = ecken_x(Pf["n"], Pf["phase"], F["az"], Pf["R"])[0]; zb = Pf.get("baender", {}).get(F["nr"]) or Pf["band"]
            xe = xe + Pf.get("mitten", {}).get(F["nr"], 0.0) - (xe.max() + xe.min()) / 2          # wie ecken_bewerten: Mitte der Eckenspannweite = Mitte der Ausdehnung
            for x in xe: cv2.line(im, P_(x, zb[0]), P_(x, zb[1]), (0, 200, 0), 2)
            for zz in zb: cv2.line(im, P_(xe.min() - 0.35, zz), P_(xe.min() - 0.1, zz), (0, 200, 0), 2)     # Grenzen der offenen Zone
        E = erg.get("haube")
        if E:
            xe, sel = ecken_x(E["n"], E["phase"], F["az"], Z["r_bauch"] / E["silh_faktor"])
            for x in xe[sel]: cv2.line(im, P_(x, Z["z_bauch"] - 0.3), P_(x, Z["z_bauch"] + 0.3), (255, 0, 255), 2)
        a0 = P_(0, erg["z_fuss"] - 0.5); a1 = P_(0, (erg.get("nadel_z") or Z["z_knauf"]) + 0.5); h = abs(a0[1] - a1[1])
        k = im[max(0, a1[1]):a0[1], max(0, a0[0] - int(0.45 * h)):a0[0] + int(0.45 * h)]
        if k.size == 0: continue
        k = cv2.resize(k, (int(k.shape[1] * 500 / k.shape[0]), 500))
        cv2.putText(k, f"{F['nr'][-14:]} az {F['az']:.0f}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1); kach.append(k)
    if kach: cv2.imwrite(aus, np.hstack(kach), [cv2.IMWRITE_JPEG_QUALITY, 88]); print("Bild:", aus)


if __name__ == "__main__": sys.exit(main())
