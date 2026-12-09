#!/usr/bin/env python3
"""dachflaeche_aus_umriss.py - FORM DER HAUPTDACHFLAECHE (gerade / geschweift / gewoelbt) und FUSSPUNKT DES AUFSATZES aus den Foto-Silhouetten, 21.11.2026.

Anlass (Koordinator, Kontrollbild IMG_20261106_113056 Schwabentor): im Foto ist das Zeltdach eine GERADE Pyramide mit geraden Graten von der Traufkante bis
zum kleinen Aufsatz; das Kettenmodell (Wolkenscheiben + DOM1-Veto) ist glockig/konkav mit 0,5-m-Stufen und einem breiten Absatz unter dem Aufsatz.
KERNMETHODE: Form aus Fotos, Wolke/DOM1 nur Veto. Vorbild tools/vordach_profil.py (Profilfamilie g(s, c)) und tools/spitze_aus_umriss.py (Himmelskante an der Achse).

 1. Achse aus dach_profil.json (spitze_foto.achse bzw. o + achse_uv). Traufe z_t = Aussenkante aus 'traufe_foto' (Median der gueltigen Seiten), sonst z0.
 2. Je kalibriertem Foto mit Himmelsmaske (Cache audit/himmel_cache, keine neue Segmentierung) in mind. ABSTAND_MIN m: an jeder Hoehe z die Zeile durch den
    Achsenpunkt quer zur Blickrichtung nach links und rechts bis zum Himmel (beide Seiten, sonst Nachbar/Bildrand) -> sichtbare Halbbreite h(z) in m an der Achse.
 3. FUSS DES AUFSATZES je Foto: unterste Hoehe ueber z_t + 2 m, ab der h(z) ueber 0,4 m nicht mehr mit der Dachneigung abnimmt (Steigung < KNICK x Dachsteigung):
    dort endet die Dachflaeche, darueber steht der Aufsatz. Median ueber die Fotos.
 4. FORM je Foto zwischen z_t und Fuss: h(s) = h_t - (h_t - h_f) * g^-1(s; c), s = (z - z_t)/(z_f - z_t), g wie vordach_profil (c = 0 gerade, c > 0 geschweift =
    flach an der Traufe/steil oben = glockig, c < 0 gewoelbt). h_t, h_f je c per Ausgleich, c = kleinster Fehler. Familie gilt, wenn >= MIN_FOTOS Fotos sie
    waehlen und sie die Mehrheit hat (Formfamilie aus >= 3 Fotos).
    29.11.2026: fuer den Segment-Polygonzug wird der Fuss NICHT aus dieser knickfreien Familie uebernommen, sondern je Foto gemeinsam mit dem Knick gemessen
    (fuss_segmente_foto, Konsens fuss_konsens, Block 'fuss_segmente'; --fuss_familie = alter Weg). Synthetisch hebt die Familie den Fuss eines Aufschiebling-Dachs um 0,5 m.
 5. Fussquerschnitt: spitze_aus_umriss.querschnitt aus h_f je Blickrichtung (eckig/rund, Lage, Halbseite).
 6. DOM1-VETO (23.11.2026, war bis dahin nur angekuendigt): Laser-Isolinien je 0,1 m Hoehe (Regeln wie dach_profil_wolke.dom1_veto, Klippe an der Traufe) in den
    Block 'dom1_veto'; bauteile.flaeche_aus_foto setzt jede Ringseite, die > 0,3 m ausserhalb steht, auf die Isolinie (Traufring bleibt). Schwabentor-1122p ohne Veto:
    HOEHEN-TOR +1,73 m (Foto-Ebene ab der Ueberstand-Aussenkante 6,77 m statt Aufschiebling + 56-Grad-Flaeche wie im Laser).
    Beim Segment-Polygonzug (Block 'segmente') verschiebt das Veto nur die KNOTEN (knoten_dom1_veto, 25.11.2026 abends nach Kette 1122zf +1,43 m): gleiches t je Seite,
    Guard, Grenze aus den Laserdaten (veto_toleranz), Traufmischzelle ausgenommen; ohne gueltigen Zug bleibt der Fotozug mit WIDERSPRUCH im Beleg.
Ausgabe: Block 'flaeche_foto' in audit/dach_profil.json {gueltig, familie, c, z_traufe, z_fuss, fuss {form, theta, halb}, fotos, stimmen, je_foto, grund}
-> bauteile.dach_aus_profil baut bei 'gerade' die Dachflaeche als Ebenen von der Foto-Traufe bis zum Fuss (statt Wolkenscheiben), darueber Aufsatz aus spitze_foto.
Bild audit/dachflaeche_umriss.jpg. Aufruf: dachflaeche_aus_umriss.py <objekt.json> [--profil P] [--aus A] [--bild B] [--max-fotos 300] [--nur-messen] [--root R]
rc 0 gueltig, rc 3 kein Profil, rc 4 keine Formfamilie.
"""
import sys, os, json, argparse, math, numpy as np

H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

ABSTAND_MIN = 20.0     # Silhouette an der Achse ~ Querschnitt nur aus der Ferne (nah verzerrt die Perspektive die Grate; 20 m = Dachbreite x 1,5)
MAX_HALB_M = 10.0      # groesser als jede Traufe am Turm (Schwabentor 6,5 m + Blick uebers Eck x 1,41)
SCHRITT = 0.1
KNICK = 0.35           # Aufsatz beginnt, wo die Breite weniger als 35 % so schnell abnimmt wie auf der Dachflaeche (Laterne/Aufsatz: fast senkrecht)
KNICK_LAENGE = 0.4     # ... ueber mind. 0,4 m (Maskenrauschen an Ziegeln/Firstziegeln ist kuerzer)
MIN_FOTOS = 3          # Formfamilie aus >= 3 Fotos
MIN_DECKUNG = 0.6      # Foto zaehlt fuer die Form, wenn es 60 % der Hoehen zwischen Traufe und Fuss misst
C_GITTER = np.round(np.arange(-3.0, 6.01, 0.25), 2)
FAMILIE_SCHWELLE = 0.75   # wie vordach_profil.familie
GUT_DECKUNG = 0.45     # gutes Foto: sieht mind. 45 % der Hoehen Traufe..Fuss (von unten verdeckt die Traufe den unteren Teil)
GUT_FEHLER = 0.30      # ... und die beste Hypothese trifft die Himmelskante auf 30 cm (Median)
C_GROB = np.round(np.arange(-2.0, 4.01, 0.5), 2)   # Gitter im Werkzeuglauf (13 c x 9 Fusshoehen je Foto; Familienbreite 0,75 > Schritt)
KONSENS = 0.6          # 60 % der guten Fotos innerhalb der Familienbreite um den Median


def g_profil(s, c):
    s = np.asarray(s, float); return s if abs(c) < 1e-6 else (np.exp(c * s) - 1.0) / (np.exp(c) - 1.0)


def g_inv(s, c):
    s = np.clip(np.asarray(s, float), 0.0, 1.0); return s if abs(c) < 1e-6 else np.log1p(s * (np.exp(c) - 1.0)) / c


def familie(c): return "gerade" if abs(c) < FAMILIE_SCHWELLE else ("geschweift" if c > 0 else "gewoelbt")


def projektor(c, s):
    """X -> (Pixel * s, Tiefe) wie flaeche_ortho.projektion(np.atleast_2d(X), c), BITGLEICH (gleiche Operationen in gleicher Reihenfolge), aber Rodrigues
    EINMAL je Kamera und EINE Projektion je Aufruf. 09.12.2026 (GPU-Wache: dach_veto_fototor 18-20 CPU-Kerne ohne GPU; cProfile kurz_20261208_220518 seriell:
    177k Hypothesen je ~1,5 ms, flaeche_ortho.projektion 3,1 Mio. Aufrufe = 98 s von ~300 s, davon die Haelfte doppelt (Lambda rief projektion fuer Pixel UND
    Tiefe), Rodrigues 4,9 s, np.c_ 44 s). Test tools/test_dach_laufzeit.py."""
    import cv2
    R = cv2.Rodrigues(np.asarray(c["rvec"], float))[0]; t = np.asarray(c["t"], float); tr = np.asarray(c.get("rahmen_verschiebung", [0, 0, 0]), float)
    k1 = float(c.get("k1") or 0.0); f = c["f_px"]; cx, cy = c["cx"], c["cy"]
    def pj(X):
        Xc = (np.atleast_2d(X) + tr) @ R.T + t; z = Xc[:, 2]; zz = np.where(np.abs(z) < 1e-9, 1e-9, z); xn = Xc[:, 0] / zz; yn = Xc[:, 1] / zz
        sk = 1 + k1 * (xn * xn + yn * yn); q = np.empty((len(z), 2)); q[:, 0] = f * xn * sk + cx; q[:, 1] = f * yn * sk + cy
        return q * s, z
    return pj


def breite_messen(maske, proj, A, zs, C):
    """Sichtbare Halbbreite je Hoehe (dict z -> h) an der Achse A; maske True = Himmel. Beide Seiten muessen Himmel erreichen.
    30.11.2026 (Befund LZ1, Profil: 35 % der Dachstufe in der Python-Schleife je Hoehe): alle Hoehen und beide Seiten auf einmal (numpy, gleiche Gleitkomma-
    Rechnung je Element wie _breite_messen_schleife -> bitgleich, tools/test_dach_laufzeit.py)."""
    H, W = maske.shape; X = np.c_[np.tile(A, (len(zs), 1)), zs]; p, zc = proj(X)
    if (zc <= 0.5).any(): return {}
    b = np.array([A[0] - C[0], A[1] - C[1], 0.0]); b /= max(np.linalg.norm(b), 1e-9); q = np.array([-b[1], b[0], 0.0])
    p1, _ = proj(X + q); ppm = np.linalg.norm(p1 - p, axis=1); e = (p1 - p) / np.maximum(ppm[:, None], 1e-9); out = {}
    ii = [i for i in range(len(zs)) if 2 <= p[i, 0] < W - 2 and 2 <= p[i, 1] < H - 2 and not maske[int(p[i, 1]), int(p[i, 0])]]
    if not ii: return out
    ii = np.array(ii); nm = np.array([int(MAX_HALB_M * ppm[i]) for i in ii]); K = np.arange(int(nm.max()) + 1); gilt = K[None, :] <= nm[:, None]
    erst = []
    for sg in (-1, 1):
        sk = sg * K
        x = np.round(p[ii, 0][:, None] + sk[None, :] * e[ii, 0][:, None]).astype(int); y = np.round(p[ii, 1][:, None] + sk[None, :] * e[ii, 1][:, None]).astype(int)
        ok = ((x >= 0) & (x < W) & (y >= 0) & (y < H)) | ~gilt
        hi = maske[np.clip(y, 0, H - 1), np.clip(x, 0, W - 1)] & gilt
        erst.append((ok.all(axis=1), hi.any(axis=1), hi.argmax(axis=1)))
    (ok0, an0, k0), (ok1, an1, k1) = erst
    for j, i in enumerate(ii):
        if ok0[j] and ok1[j] and an0[j] and an1[j]: out[round(float(zs[i]), 2)] = (int(k0[j]) + int(k1[j])) / 2 / ppm[i]
    return out


def _breite_messen_schleife(maske, proj, A, zs, C):
    """Bisheriger Weg (Schleife je Hoehe) - nur Referenz fuer den Gleichheitstest tools/test_dach_laufzeit.py."""
    H, W = maske.shape; X = np.c_[np.tile(A, (len(zs), 1)), zs]; p, zc = proj(X)
    if (zc <= 0.5).any(): return {}
    b = np.array([A[0] - C[0], A[1] - C[1], 0.0]); b /= max(np.linalg.norm(b), 1e-9); q = np.array([-b[1], b[0], 0.0])
    p1, _ = proj(X + q); ppm = np.linalg.norm(p1 - p, axis=1); e = (p1 - p) / np.maximum(ppm[:, None], 1e-9); out = {}
    for i, z in enumerate(zs):
        if not (2 <= p[i, 0] < W - 2 and 2 <= p[i, 1] < H - 2) or maske[int(p[i, 1]), int(p[i, 0])]: continue
        nmax = int(MAX_HALB_M * ppm[i]); k_ = np.arange(nmax + 1); seiten = []
        for sg in (-1, 1):
            x = np.round(p[i, 0] + sg * k_ * e[i, 0]).astype(int); y = np.round(p[i, 1] + sg * k_ * e[i, 1]).astype(int)
            ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
            if not ok.all(): seiten.append(None); break          # Bildrand vor dem Himmel
            hi = np.nonzero(maske[y, x])[0]; seiten.append(int(hi[0]) if hi.size else None)
        if len(seiten) == 2 and None not in seiten: out[round(float(z), 2)] = (seiten[0] + seiten[1]) / 2 / ppm[i]
    return out


def fuss_finden(zs, h):
    """Fuss des Aufsatzes in einem Foto: laengster Lauf, in dem die Breite mit Dachneigung abnimmt (Steigung < -0,4, unten verdeckt die Traufe die Dachflaeche
    bei Fotos von unten - dort ist die Breite konstant/steigend), danach die erste Hoehe, ab der sie KNICK_LAENGE lang nicht mehr so abnimmt. -> (z_fuss, s0, z_lauf0) | None"""
    ok = np.isfinite(h); m = int(round(0.3 / SCHRITT)); sl = np.full(len(zs), np.nan)
    for i in range(m, len(zs) - m):
        if ok[i - m] and ok[i + m]: sl[i] = (h[i + m] - h[i - m]) / (2 * m * SCHRITT)
    steil = np.isfinite(sl) & (sl < -0.4); best = (0, 0); i = 0
    while i < len(zs):
        if steil[i]:
            j = i
            while j + 1 < len(zs) and steil[j + 1]: j += 1
            if j - i > best[1] - best[0]: best = (i, j)
            i = j + 1
        else: i += 1
    if (best[1] - best[0]) * SCHRITT < 1.5: return None                          # mind. 1,5 m Dachflaeche gesehen
    s0 = float(np.median(sl[best[0]:best[1] + 1])); n_ = int(round(KNICK_LAENGE / SCHRITT))
    for i in range(best[0], len(zs) - n_):
        w = sl[i:i + n_]
        if np.isfinite(w).all() and (w > KNICK * s0).all(): return float(zs[i]), s0, float(zs[best[0]])
    return None


def ringe(eave, fuss, z_t, z_f, c, n=10):
    """Ringe der Dachflaeche (Liste von (4, 3)-Punkten) von der Traufe (Rechteck eave = (o, d, n, u_lo, u_hi, v_lo, v_hi)) zum Fussquadrat (Mitte A, halb a, theta)
    mit Profil g(t; c): t = Anteil des Weges nach innen, z = z_t + (z_f - z_t) g(t)."""
    E, F = ecken(eave, fuss)
    return [np.c_[E + t * (F - E), np.full(4, z_t + (z_f - z_t) * float(g_profil(t, c)))] for t in np.linspace(0, 1, n + 1)]


def ecken(eave, fuss):
    """Traufecken E und zugeordnete Fussecken F (je (4, 2)) - Traufe-Rechteck eave = (o, d, n, u_lo, u_hi, v_lo, v_hi), Fussquadrat (Mitte A, halb a, theta)."""
    o, d, n_, ul, uh, vl, vh = eave; A, a, th = fuss
    E = np.array([o + u * d + v * n_ for u, v in ((ul, vl), (uh, vl), (uh, vh), (ul, vh))])
    if th is None: F = np.array([A + a * (sx * d + sy * n_) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])   # nicht gemessen: parallel zur Traufe
    else: tr = math.radians(th); F = np.array([A + a * np.array([sx * math.cos(tr) - sy * math.sin(tr), sx * math.sin(tr) + sy * math.cos(tr)]) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    # Ecken zuordnen: Fussecke mit gleicher Richtung wie die Traufecke
    return E, np.array([F[int(np.argmax([(f - A) @ (e - A) for f in F]))] for e in E])


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# DACHPROFIL ALS FOLGE GERADER SEGMENTE (25.11.2026, Befund Kette 1122zd "Turmdach zerstueckelt"): die Familie g(t; c) kennt zwischen Traufkante und Fuss nur
# EINE Kurve; ein Dach mit Knick (Aufschiebling, Mansarde, mehrfach geknickt) liegt dann in der Mitte bis 1,6 m neben den Fotos, das DOM1-Veto zieht 70 Ringseiten
# einzeln auf die Laser-Isolinien (Absatz an der Traufe, senkrechtes Band, schiefe Grate = Hoehenfeld als Gestalt). Hier: Profil = Polygonzug in (t, z)
# (t 0 = Traufring, 1 = Fussquadrat; Ringe E + t (F - E) - jede Flaeche zwischen zwei Knoten bleibt eben), Segmentzahl 1..K_MAX je Foto per Analyse durch Synthese
# + Modellwahl (ein Knick mehr nur bei SEG_GEWINN weniger Restfehler und Guard), Konsens ueber >= MIN_FOTOS gute Fotos, Knoten = Median nach MAD-Ausreissern.
K_MAX = 3              # hoechstens 3 gerade Segmente (2 Knicke)
SEG_GEWINN = 0.2       # ein Segment mehr nur, wenn der Restfehler dieses Fotos um >= 20 % sinkt (Nachbarhoehen sind korreliert -> relativer statt BIC-Gewinn)
SEG_GEWINN_M = 0.03    # ... und um >= 3 cm (unter dem Maskenrauschen ist jeder relative Gewinn Zufall) - nur FALLBACK (ANNAHME): je Foto gewinn_aus_foto (Kantenrauschen, 25.11.)
SEG_RAND_M = 0.08      # gleichmaessiger Versatz der Himmelskante (Maskenrand) bis 0,08 m wird je Foto herausgerechnet, bevor Formen verglichen werden
SEG_MIN_ANTEIL = 0.08  # jedes Segment >= 8 % der Gratlaenge Traufe..Fuss (sonst ist es Maskenrauschen an der Traufkante); flache Segmente begrenzt SEG_MIN_NEIGUNG
SEG_MIN_KNICK = 4.0    # Neigungsaenderung am Knick >= 4 Grad (darunter ist es eine Gerade)
SEG_MIN_NEIGUNG, SEG_MAX_NEIGUNG = 3.0, 87.0   # parametrisch gueltig: kein waagrechtes Brett, keine senkrechte Wand als Dachsegment
SEG_KONSENS = 0.5      # Segmentzahl k gilt, wenn >= 50 % der guten Fotos mindestens k Segmente sehen (verschachtelte Mehrheit) und >= MIN_FOTOS
SEG_MAX_STREU_S, SEG_MAX_STREU_T = 0.12, 0.12  # Knick robust: MAD der Knotenlage <= 12 % der Hoehe bzw. des Weges, sonst ein Knick weniger
SEG_PROBE = 0.05       # Probeverschiebung eines Knotens (Anteil von Weg bzw. Hoehe) fuer die Bestimmtheit
SEG_BESTIMMT_M = 0.01  # ... die den Restfehler um >= 1 cm erhoehen muss, sonst sieht das Foto diesen Knick nicht (verdeckt / unter der Traufe)
SEG_GITTER = np.round(np.arange(0.1, 0.91, 0.1), 2)


def ringe_knoten(eave, fuss, knoten, dz=None):
    """Ringe an den Profilknoten [(t, z)] (t 0 = Traufring, 1 = Fussquadrat). dz: zusaetzliche Ringe AUF den Segmenten (gleiche Gestalt, nur fuer das DOM1-Veto)."""
    E, F = ecken(eave, fuss); kn = [(float(t), float(z)) for t, z in knoten]
    if dz:
        fein = [kn[0]]
        for (t0, z0), (t1, z1) in zip(kn[:-1], kn[1:]):
            m = max(1, int(math.ceil((z1 - z0) / dz))); fein += [(t0 + (t1 - t0) * k / m, z0 + (z1 - z0) * k / m) for k in range(1, m + 1)]
        kn = fein
    return [np.c_[E + t * (F - E), np.full(4, z)] for t, z in kn]


def knoten_aus_x(x, z_t, z_f):
    """Parametervektor [t1, s1, t2, s2, ...] (s = Hoehenanteil) -> Knoten [(0, z_t), (t1, z1), ..., (1, z_f)]."""
    return [(0.0, z_t)] + [(float(x[2 * i]), z_t + (z_f - z_t) * float(x[2 * i + 1])) for i in range(len(x) // 2)] + [(1.0, z_f)]


def segment_neigungen(knoten, eave, fuss):
    """Neigung (Grad) je Segment und Seite: waagrechter Weg = Abstand Traufkante -> Fusskante entlang der Seitennormalen x Anteil t. -> {seite: [Grad je Segment]}."""
    E, F = ecken(eave, fuss); d, n_ = eave[1], eave[2]; out = {}
    for nm, ax, ix in (("-d", d, (0, 3)), ("+d", d, (1, 2)), ("-n", n_, (0, 1)), ("+n", n_, (2, 3))):
        L = abs(float(np.mean([(E[i] - F[i]) @ ax for i in ix])))
        out[nm] = [round(math.degrees(math.atan2(z1 - z0, max((t1 - t0) * L, 1e-9))), 1) for (t0, z0), (t1, z1) in zip(knoten[:-1], knoten[1:])]
    return out


def knoten_guard(knoten, eave, fuss):
    """Parametrisch gueltig: t und z streng steigend, jedes Segment >= SEG_MIN_ANTEIL der Gratlaenge, Neigung je Segment SEG_MIN..SEG_MAX_NEIGUNG, Knick je Knoten >= SEG_MIN_KNICK.
    -> None (gueltig) oder Grund."""
    E, F = ecken(eave, fuss); L = float(np.mean(np.linalg.norm(E - F, axis=1)))       # waagrechter Weg Traufecke -> Fussecke (Grat)
    for (t0, z0), (t1, z1) in zip(knoten[:-1], knoten[1:]):
        if t1 <= t0 + 1e-9 or z1 <= z0 + 1e-9: return f"Polygonzug nicht steigend ({t0:.2f}->{t1:.2f}, z {z0:.2f}->{z1:.2f})"
    lg = [math.hypot((t1 - t0) * L, z1 - z0) for (t0, z0), (t1, z1) in zip(knoten[:-1], knoten[1:])]
    if min(lg) < SEG_MIN_ANTEIL * sum(lg) - 1e-9: return f"Segment zu kurz ({min(lg):.2f} m Gratlaenge von {sum(lg):.2f} m)"
    ng = segment_neigungen(knoten, eave, fuss); w = np.array(list(ng.values()))     # (4 Seiten, k)
    if (w < SEG_MIN_NEIGUNG).any() or (w > SEG_MAX_NEIGUNG).any(): return f"Neigung ausserhalb {SEG_MIN_NEIGUNG}..{SEG_MAX_NEIGUNG} Grad: {ng}"
    if w.shape[1] > 1 and (np.abs(np.diff(w, axis=1)).mean(0) < SEG_MIN_KNICK).any(): return f"Knick < {SEG_MIN_KNICK} Grad: {ng}"
    return None


def foto_segmente(maske, proj, A, C, eave, fuss, z_t, z_f, unterbau, hz, k_max=K_MAX, z_hi=None, x_start=None):
    """Je Foto: bester Polygonzug mit 1..k_max Segmenten (Analyse durch Synthese wie foto_form, Fuss fest z_f). Grob-Gitter fuer einen Knick, Musterverfeinerung,
    weitere Knicke durch Einfuegen in jedes Segment + Verfeinerung. -> {k: (knoten, fehler)} | None (zu wenige Hoehen).
    z_hi (29.11.2026, fuss_segmente_foto): feste Obergrenze der Vergleichshoehen statt z_f + 0,8 und Aufsatz bis dorthin - nur so sind Restfehler verschiedener
    Fusshoehen vergleichbar. x_start: Startlage des Knicks (t, Hoehenanteil) statt Grob-Gitter (Nachbar-Fusshoehe)."""
    z_hi_ = z_f + 0.8 if z_hi is None else float(z_hi)
    zz = np.array([z for z in hz if z_t + 0.3 <= z <= z_hi_])
    if len(zz) < 15: return None
    auf = aufsatz(fuss[0], fuss[1], z_f, hoehe=max(1.5, z_hi_ + 0.3 - z_f)); cache = {}
    def fehler(x):
        key = tuple(np.round(x, 3))
        if key in cache: return cache[key]
        kn = knoten_aus_x(x, z_t, z_f); ts = [t for t, _ in kn]; ss = [z for _, z in kn]
        if any(b <= a + 1e-6 for a, b in zip(ts[:-1], ts[1:])) or any(b <= a + 1e-6 for a, b in zip(ss[:-1], ss[1:])): cache[key] = np.inf; return np.inf
        hs = breite_messen(hypothese_maske(maske.shape, proj, ringe_knoten(eave, fuss, kn), list(unterbau) + [auf]), proj, A, zz, C)
        d_ = np.array([hz[round(float(z), 2)] - hs[round(float(z), 2)] for z in zz if round(float(z), 2) in hs])
        if len(d_) < 0.7 * len(zz): cache[key] = np.inf; return np.inf
        b_ = float(np.clip(np.median(d_), -SEG_RAND_M, SEG_RAND_M))                  # gleichmaessiger Maskenrand (Segmentierung +-1..3 px) ist keine Form
        cache[key] = float(np.mean(np.minimum(np.abs(d_ - b_), 1.5))); return cache[key]
    def verfeinern(x, f):
        x = np.array(x, float)
        for st in (0.1, 0.05, 0.025, 0.0125, 0.00625):
            besser = True
            while besser:
                besser = False
                for i in range(len(x)):
                    for sg in (-1, 1):
                        y = x.copy(); y[i] = min(max(y[i] + sg * st, 0.01), 0.99); fy = fehler(y)
                        if fy < f - 1e-6: x, f, besser = y, fy, True
        return x, f
    erg = {1: (knoten_aus_x([], z_t, z_f), fehler(np.array([])))}
    if k_max >= 2:
        g = min(((fehler(np.array([t, s])), (t, s)) for t in SEG_GITTER for s in SEG_GITTER), key=lambda q: q[0]) if x_start is None else (fehler(np.array(x_start, float)), tuple(x_start))
        x, f = verfeinern(g[1], g[0]); erg[2] = (knoten_aus_x(x, z_t, z_f), f); xb = x
        for k in range(3, k_max + 1):
            kn = knoten_aus_x(xb, z_t, z_f); best = (np.inf, None)
            for i, a_ in [(i, a_) for i in range(len(kn) - 1) for a_ in (1 / 3, 1 / 2, 2 / 3)]:     # neuen Knoten in jedes Segment einfuegen (3 Startlagen)
                neu = kn[:i + 1] + [(kn[i][0] + a_ * (kn[i + 1][0] - kn[i][0]), kn[i][1] + a_ * (kn[i + 1][1] - kn[i][1]))] + kn[i + 1:]
                x0 = np.array([v for t, z in neu[1:-1] for v in (t, (z - z_t) / (z_f - z_t))]); x1, f1 = verfeinern(x0, fehler(x0))
                if f1 < best[0]: best = (f1, x1)
            if best[1] is None: break
            erg[k] = (knoten_aus_x(best[1], z_t, z_f), best[0]); xb = best[1]
    # BESTIMMTHEIT je Knoten: von unten verdeckt die Traufe den unteren Dachteil - dort ist der Knoten in DIESEM Foto frei verschiebbar (flaches Fehlertal).
    # Knoten zaehlt fuer den Konsens nur, wenn jede Verschiebung um SEG_PROBE (t bzw. Hoehenanteil) den Restfehler um >= SEG_BESTIMMT_M erhoeht.
    for k, (kn, f) in list(erg.items()):
        x = np.array([v for t, z in kn[1:-1] for v in (t, (z - z_t) / (z_f - z_t))]); bt = []
        for i in range(len(x) // 2):
            anst = []
            for j in (2 * i, 2 * i + 1):
                for sg in (-1, 1): y = x.copy(); y[j] = min(max(y[j] + sg * SEG_PROBE, 0.01), 0.99); anst.append(fehler(y) - f)
            bt.append(bool(min(anst) >= SEG_BESTIMMT_M))
        erg[k] = (kn, f, bt)
    return erg


def segmente_waehlen(erg, eave, fuss, gewinn_m=None):
    """Modellwahl je Foto: mehr Segmente nur bei SEG_GEWINN (und gewinn_m) weniger Restfehler als das bisher gewaehlte und gueltigem Polygonzug (knoten_guard). Ein ungueltiger
    Zwischenschritt (z. B. 2 Segmente mit zu kurzem Fuss) sperrt den naechsten nicht (der 3-Segment-Zug kann gueltig sein). gewinn_m = Mindestgewinn in m aus dem Kantenrauschen
    DIESES Fotos (gewinn_aus_foto); None = feste Zahl SEG_GEWINN_M (ANNAHME). -> k"""
    gm = SEG_GEWINN_M if gewinn_m is None else float(gewinn_m); k = 1
    for k1 in range(2, max(erg) + 1):
        if np.isfinite(erg[k1][1]) and erg[k1][1] <= min((1 - SEG_GEWINN) * erg[k][1], erg[k][1] - gm) and not knoten_guard(erg[k1][0], eave, fuss): k = k1
    return k


def kantenrauschen(hz, schritt=SCHRITT, min_n=8):
    """Rauschen der Himmelskante EINES Fotos in m (25.11.2026, tools/schwellen_beleg.py: SEG_GEWINN_M war feste 3 cm 'unter dem Maskenrauschen'): zweite Differenzen
    der Halbbreite h(z) in aufeinanderfolgenden Hoehen (Abstand schritt) - eine Gerade/ein Knick gibt dort 0 bzw. einen Einzelwert, Maskenrauschen sigma gibt
    Var = 6 sigma^2 -> sigma = 1,4826 x MAD / sqrt(6) (robust gegen die wenigen Knickstellen). -> sigma oder None (< min_n Tripel)."""
    zs = sorted(hz); d2 = []
    for a, b, c in zip(zs, zs[1:], zs[2:]):
        if abs(b - a - schritt) < 1e-6 and abs(c - b - schritt) < 1e-6: d2.append(hz[a] - 2 * hz[b] + hz[c])
    if len(d2) < min_n: return None
    d2 = np.asarray(d2, float); return float(1.4826 * np.median(np.abs(d2 - np.median(d2))) / np.sqrt(6.0))


def px_an_achse(proj, A, C, z):
    """Pixelgroesse der Maske in m an der Dachachse A in Hoehe z (quer zur Blickrichtung) - Quantisierung der Halbbreite = 0,5 px (Mittel zweier Kanten)."""
    X = np.array([[A[0], A[1], z]], float); b = np.array([A[0] - C[0], A[1] - C[1], 0.0]); b /= max(np.linalg.norm(b), 1e-9); q = np.array([-b[1], b[0], 0.0])
    p0, zc = proj(X); p1, _ = proj(X + q); ppm = float(np.linalg.norm(np.asarray(p1) - np.asarray(p0)))
    return 1.0 / ppm if ppm > 1e-9 and float(np.atleast_1d(zc)[0]) > 0.5 else None


def gewinn_aus_foto(hz, proj=None, A=None, C=None, z=None):
    """Mindestgewinn eines weiteren Segments fuer DIESES Foto: Kantenrauschen sigma der Himmelskante, mindestens die Quantisierung 0,5 px an der Achse.
    -> (gewinn_m, quelle) bzw. (None, grund) -> Aufrufer nimmt SEG_GEWINN_M als ANNAHME."""
    s = kantenrauschen(hz)
    if s is None: return None, f"Kantenrauschen nicht messbar (< 8 Hoehentripel)"
    px = px_an_achse(proj, A, C, z) if proj is not None and A is not None and C is not None and z is not None else None
    q = 0.5 * px if px else 0.0
    return max(s, q), (f"Kantenrauschen {s * 100:.1f} cm" + (f", Quantisierung 0,5 px = {q * 100:.1f} cm" if px else ""))


def _mad(x): x = np.asarray(x, float); return float(np.median(np.abs(x - np.median(x))))


def segmente_auswerten(je, eave, fuss, z_t, z_f):
    """je: Liste dict(foto, gut, k, fits {k: (knoten, fehler)}). Segmentzahl = groesstes k, das >= SEG_KONSENS der guten Fotos (mind. MIN_FOTOS) mindestens sehen;
    Knoten je Index: MAD-Ausreisser (> 3 x 1,4826 MAD) weg, dann Median; Knick nicht robust (Streuung) -> ein Segment weniger. Guard auf den Konsens-Polygonzug,
    sonst Fallback ein Segment weniger. -> Block 'segmente' {gueltig, k, knoten, je_knoten (Fotos, Streuung), neigung_grad, stimmen, grund}."""
    gut = [j for j in je if j["gut"]]; st = {}
    for j in gut: st[j["k"]] = st.get(j["k"], 0) + 1
    out = dict(gueltig=False, fotos_gut=len(gut), stimmen={str(k): v for k, v in sorted(st.items())}, z_traufe=round(z_t, 2), z_fuss=round(z_f, 2))
    if len(gut) < MIN_FOTOS: out["grund"] = f"nur {len(gut)} gute Fotos (verlangt {MIN_FOTOS})"; return out
    k = 1
    for k1 in range(2, K_MAX + 1):
        n1 = sum(1 for j in gut if j["k"] >= k1)
        if n1 >= MIN_FOTOS and n1 >= SEG_KONSENS * len(gut): k = k1
    gruende = []
    while True:
        if k == 1: kn = [(0.0, z_t), (1.0, z_f)]; jk = []; break
        tr = [j["fits"][k] for j in gut if j["k"] >= k]; jk = []; kn = [(0.0, z_t)]; robust = True
        for i in range(1, k):
            tq = [q[0] for q in tr if len(q) < 3 or q[2][i - 1]]                       # nur Fotos, in denen dieser Knoten bestimmt ist
            if len(tq) < MIN_FOTOS: robust = False; jk.append(dict(t=None, z=None, fotos=len(tq), ausreisser=0, streuung_t=None, streuung_z=None, grund="Knick in < %d Fotos bestimmt" % MIN_FOTOS)); kn.append((np.nan, np.nan)); continue
            T = np.array([q[i][0] for q in tq]); S = np.array([(q[i][1] - z_t) / (z_f - z_t) for q in tq]); keep = np.ones(len(T), bool)
            for v in (T, S):
                m_ = _mad(v); keep &= np.abs(v - np.median(v)) <= 3 * 1.4826 * max(m_, 0.01)
            t_, s_ = float(np.median(T[keep])), float(np.median(S[keep])); mt, ms = _mad(T[keep]), _mad(S[keep])
            jk.append(dict(t=round(t_, 3), z=round(z_t + (z_f - z_t) * s_, 2), fotos=int(keep.sum()), ausreisser=int((~keep).sum()), unbestimmt=len(tr) - len(tq), streuung_t=round(mt, 3), streuung_z=round(ms * (z_f - z_t), 2)))
            kn.append((t_, z_t + (z_f - z_t) * s_)); robust &= ms <= SEG_MAX_STREU_S and mt <= SEG_MAX_STREU_T
        kn.append((1.0, z_f)); g_ = knoten_guard(kn, eave, fuss) if robust else None
        if robust and g_ is None: break
        gruende.append(f"{k} Segmente verworfen: " + (g_ or f"Knick nicht robust (Fotos/Streuung {[(q['fotos'], q['streuung_t'], q['streuung_z']) for q in jk]})")); k -= 1
    out.update(gueltig=True, k=k, knoten=[[round(t, 3), round(z, 2)] for t, z in kn], je_knoten=jk, neigung_grad=segment_neigungen(kn, eave, fuss),
               fehler_median=round(float(np.median([j["fits"][k][1] for j in gut if k in j["fits"]])), 3), grund=None, verworfen=gruende,
               form="gerade" if k == 1 else f"{k} gerade Segmente ({k - 1} Knick{'e' if k > 2 else ''})")
    return out


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# FUSSHOEHE MIT KNICK (29.11.2026, Ursache-Agent Dach Schwabentor-1122, Hoehen-Tor +1,25 m): die Fusshoehe z_f kam aus foto_form, also aus der Familie g(t; c)
# OHNE Knick, und wurde dann fuer den Polygonzug festgehalten. Bei einem Dach mit Aufschiebling/Knick passt die knickfreie Kurve nur mit einem zu HOHEN Fuss
# (synthetisch: wahrer Fuss 27,5, foto_form-Median 28,0 = Gitterrand); der Polygonzug kann das nur am Knick ausgleichen, die obere Flaeche kippt nach aussen.
# Hier: je Foto Fusshoehe UND Knick gemeinsam (gleiches Gitter z_fs wie foto_form, feste Vergleichshoehen bis max(z_fs) + 0,8), Restfehler je z_f, Scheitel der
# Parabel; Foto zaehlt nur, wenn beide Nachbarn um >= SEG_BESTIMMT_M schlechter sind (sonst sieht es den Fuss nicht); Konsens Median nach MAD-Ausreissern
# (wie segmente_auswerten) aus >= MIN_FOTOS Fotos, sonst bleibt der Familien-Fuss (gemeldet).
def fuss_segmente_foto(maske, proj, A, C, eave, fuss, z_t, z_fs, unterbau, hz):
    """Je Foto: Restfehler des besten Polygonzugs (1 oder 2 Segmente) je Fusshoehe z_f aus z_fs. -> dict(fehler {z_f: f}, z_f, bestimmt, grund) | None."""
    z_fs = sorted(float(z) for z in z_fs); z_hi = max(z_fs) + 0.8; fe = {}; xs = None
    for z_f in z_fs:
        erg = foto_segmente(maske, proj, A, C, eave, fuss, z_t, z_f, unterbau, hz, k_max=2, z_hi=z_hi, x_start=xs)
        if erg is None: return None
        f_ = min(float(erg[k][1]) for k in erg)
        if np.isfinite(f_): fe[round(z_f, 2)] = f_
        if 2 in erg and np.isfinite(erg[2][1]): xs = [v for t, z in erg[2][0][1:-1] for v in (t, (z - z_t) / (z_f - z_t))]
    if len(fe) < 3: return None
    zk = sorted(fe); i = int(np.argmin([fe[z] for z in zk])); out = dict(fehler={str(z): round(fe[z], 4) for z in zk})
    if i == 0 or i == len(zk) - 1: out.update(z_f=zk[i], bestimmt=False, grund="Minimum am Gitterrand"); return out
    a_, b_, c_ = fe[zk[i - 1]], fe[zk[i]], fe[zk[i + 1]]; h_ = zk[i + 1] - zk[i]
    # Scheitel der V-Form (Restfehler = mittlerer Betrag -> zwei Geraden gleicher Steigung): Versatz h (a - c) / (2 (max(a, c) - b))
    dz = 0.5 * h_ * (a_ - c_) / max(max(a_, c_) - b_, 1e-9); z_ = zk[i] + float(np.clip(dz, -h_ / 2, h_ / 2))
    # Bestimmtheit wie beim Knick (SEG_PROBE x Dachhoehe, auf ganze Gitterschritte aufgerundet): diese Verschiebung muss den Restfehler um >= SEG_BESTIMMT_M erhoehen
    m_ = max(1, int(math.ceil(SEG_PROBE * (z_ - z_t) / h_ - 1e-9))); tief = min(fe[zk[j]] for j in (i - m_, i + m_) if 0 <= j < len(zk)) - b_ if (i - m_ >= 0 or i + m_ < len(zk)) else 0.0
    if tief < SEG_BESTIMMT_M: out.update(z_f=round(z_, 3), bestimmt=False, grund=f"flaches Tal ({tief:.3f} m < {SEG_BESTIMMT_M} bei +-{m_ * h_:.2f} m)"); return out
    out.update(z_f=round(z_, 3), bestimmt=True, grund=None, tal_m=round(tief, 3)); return out


_FS_AUFG = None
_FS_FN = None


def _fs_eine(i):
    try:        # 29.11.2026: je Kind ein BLAS-Faden, sonst ueberbucht jobs x BLAS-Faeden die Kerne (Ergebnis unabhaengig davon)
        import threadpoolctl; threadpoolctl.threadpool_limits(1)
    except Exception: pass
    a = _FS_AUFG[i]
    return _FS_FN(*a[0], **a[1]) if isinstance(a, _MitKw) else _FS_FN(*a)


class _MitKw(tuple):
    """Aufgabe (args, kwargs) fuer je_foto_parallel."""


def mit_kw(*args, **kw): return _MitKw((args, kw))


def je_foto_parallel(fn, aufg, jobs=None):
    """fn(*a) fuer jede Aufgabe a (Tupel, oder mit_kw(...) fuer Schluesselwoerter) - Fotos sind unabhaengig -> Prozesse per fork (proj sind Lambdas, nicht
    picklebar; die Kinder erben fn und aufg). Reihenfolge = Eingabe, Ergebnis bitgleich zum seriellen Weg (tools/test_dach_fuss_knick.py T6,
    tools/test_dach_laufzeit.py). jobs: None = Umgebung DACHFLAECHE_JOBS, sonst die erlaubten Kerne (sched_getaffinity, keine eigene Kernbindung - die
    Buchung von tools/job_start.sh entscheidet ueber P-/E-Kerne); 1 = seriell. 30.11.2026 (Befund LZ1) verallgemeinert aus fuss_segmente_alle."""
    global _FS_AUFG, _FS_FN
    aufg = list(aufg)
    if jobs is None:
        try: jobs = int(os.environ.get("DACHFLAECHE_JOBS") or 0) or len(os.sched_getaffinity(0))
        except Exception: jobs = os.cpu_count() or 1
    jobs = max(1, min(int(jobs), len(aufg)))
    if jobs == 1 or _FS_FN is not None: return [fn(*a[0], **a[1]) if isinstance(a, _MitKw) else fn(*a) for a in aufg]     # verschachtelt: seriell
    import multiprocessing as mp
    _FS_AUFG, _FS_FN = aufg, fn
    try:
        with mp.get_context("fork").Pool(jobs) as pool: return pool.map(_fs_eine, range(len(aufg)), chunksize=1)
    finally: _FS_AUFG, _FS_FN = None, None


def fuss_segmente_alle(aufg, jobs=None):
    """29.11.2026 (Laufzeit Dachstufe 13 -> 24 min durch die Fusssuche): fuss_segmente_foto fuer jede Aufgabe (maske, proj, A, C, eave, fuss, z_t, z_fs, unterbau, hz)
    parallel ueber die Fotos (je_foto_parallel)."""
    return je_foto_parallel(fuss_segmente_foto, aufg, jobs)


def fuss_konsens(je, z_alt):
    """je: Liste dict(foto, gut, z_f, bestimmt). -> Block {gueltig, z_fuss, streuung, fotos, ausreisser, unbestimmt, z_fuss_familie, grund}."""
    gut = [j for j in je if j.get("gut")]; b = [j for j in gut if j.get("bestimmt")]; out = dict(z_fuss_familie=round(float(z_alt), 2), fotos_gut=len(gut), unbestimmt=len(gut) - len(b))
    if len(b) < MIN_FOTOS: out.update(gueltig=False, grund=f"Fuss nur in {len(b)} guten Fotos bestimmt (verlangt {MIN_FOTOS}) - Familien-Fuss bleibt"); return out
    z = np.array([j["z_f"] for j in b], float); m_ = _mad(z); keep = np.abs(z - np.median(z)) <= 3 * 1.4826 * max(m_, 0.01)
    out.update(gueltig=True, z_fuss=round(float(np.median(z[keep])), 2), streuung=round(_mad(z[keep]), 2), fotos=int(keep.sum()), ausreisser=int((~keep).sum()), grund=None)
    return out


VETO_TOL = 0.3      # wie dach_profil_wolke --dom1_tol: Fotoflaeche darf hoechstens 0,3 m weiter hinaus stehen als die Laser-Isolinie ihrer Hoehe
VETO_RASTER = 0.1   # Hoehenraster der gespeicherten Isolinien (m)


def laser_isolinien(D, hoehe, zs):
    """DOM1-Isolinien je Hoehe im Dachrahmen (o, d, n aus dach_profil.json): {z: [l_-d, l_+d, l_-n, l_+n]} = groesster Abstand nach aussen, an dem der Laser
    noch >= z misst; None = Laser blind (Laterne, Spitze, Sektor ohne Flaeche) -> dort kein Veto. Gleiche Regeln wie dach_profil_wolke.dom1_veto (Klippe an der Traufe)."""
    from dach_profil_wolke import dom1_veto
    P = [[float(z), -99.0, 99.0, -99.0, 99.0] for z in zs]
    ein = dom1_veto(P, D["o"], D["d"], D["n"], hoehe, tol=0.0); iso = {round(float(z), 2): [None] * 4 for z in zs}
    for e in ein: iso[round(float(e["z"]), 2)][("-d", "+d", "-n", "+n").index(e["seite"])] = float(e["laser_m"])
    # Glaetten: 1-m-Laserraster + bilinear gibt je 0,1 m zackige Isolinien (Schwabentor 1122p: Seite -d 3,00 -> 3,08 m bei 0,9 m mehr Hoehe). Gleitender Median
    # ueber +-0,5 m, dann nach oben nicht breiter werdend (eine Dachflaeche wird mit der Hoehe schmaler; Laterne ist blind = None und bleibt aussen vor).
    zk = sorted(iso); k_ = int(round(0.5 / max(float(np.median(np.diff(zk))) if len(zk) > 1 else 0.1, 1e-3)))
    for j in range(4):
        w = np.array([np.nan if iso[z][j] is None else iso[z][j] for z in zk], float); g = w.copy()
        for i in range(len(w)):
            s_ = w[max(0, i - k_):i + k_ + 1]
            if np.isfinite(w[i]) and np.isfinite(s_).any(): g[i] = float(np.nanmedian(s_))
        lauf = np.inf
        for i, z in enumerate(zk):
            if not np.isfinite(g[i]): lauf = np.inf; continue                              # blinde Hoehe trennt die Laeufe
            lauf = min(lauf, g[i]); iso[z][j] = round(float(lauf), 3)
    return iso


def ringe_dom1_veto(rs, o, d, n, iso, tol=VETO_TOL):
    """DOM1-VETO DER FOTO-DACHFLAECHE (23.11.2026, Schwabentor-1122p: HOEHEN-TOR +1,73 m / k 0,958 - die Foto-Ebene Traufkante 6,77 m -> Fuss 0,8 m lag auf
    r 2-5 m je Seite 1,2-1,3 m weiter draussen als die Laser-Dachflaeche (56 Grad), weil die Familie g(t; c) zwischen der Ueberstand-Aussenkante und dem Fuss keinen
    Knick (Aufschiebling) kennt; die Stufe ersetzte die schon DOM1-geprueften Wolkenscheiben ohne eigenes Veto). Wie dach_profil_wolke.dom1_veto: steht eine Ringseite
    mehr als tol weiter hinaus als die Laser-Isolinie ihrer Hoehe, kommt sie auf die Isolinie (nicht + tol). Ring 0 (Traufkante aus Fotos) bleibt. iso: {z: [4 Werte|None]}.
    -> (Ringe, Eingriffe [dict(ring, z, seite, foto_m, laser_m)])."""
    o, d, n = (np.asarray(x, float) for x in (o, d, n)); zi = np.array(sorted(iso)); out = [rs[0]]; ein = []
    for k, r in enumerate(rs[1:], 1):
        z = float(r[0, 2]); L = iso[float(zi[int(np.argmin(np.abs(zi - z)))])] if len(zi) else [None] * 4
        if len(zi) and abs(float(zi[int(np.argmin(np.abs(zi - z)))]) - z) > 0.3: L = [None] * 4     # ausserhalb der gemessenen Hoehen: kein Urteil
        u = (r[:, :2] - o) @ d; v = (r[:, :2] - o) @ n
        for j, (nm, w, sg) in enumerate((("-d", u, -1), ("+d", u, 1), ("-n", v, -1), ("+n", v, 1))):
            if L[j] is None: continue
            zu = sg * w > L[j] + tol
            if zu.any(): ein.append(dict(ring=k, z=round(z, 2), seite=nm, foto_m=round(float((sg * w).max()), 2), laser_m=round(L[j], 2))); w[zu] = sg * L[j]
        out.append(np.c_[o + u[:, None] * d + v[:, None] * n, r[:, 2]])
    return out, ein


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# DOM1-VETO DES POLYGONZUGS (25.11.2026, Kette 1122zf HOEHEN-TOR +1,43 m / k 0,965): seit cd693bf62 war DOM1 beim Segment-Polygonzug nur PRUEFUNG (das Veto je
# Ringseite hatte das Dach zerstueckelt = Hoehenfeld als Gestalt). Folge: Fotoflaeche 68 Ringseiten im Median 1,00 m (bis 1,59 m) ausserhalb der Laser-Isolinie,
# an z 39-42 auf ALLEN vier Seiten (keine Verschiebung) - Laser UND dichte Wolke (massstab_hoehe_tor: Wolkendach - DOM1 +0,12 m) sagen schmaler.
# Hier: das Veto verschiebt nur die KNOTEN des Polygonzugs (gleiches t auf allen Seiten -> ebene Flaechen, gerade Grate, hoechstens K_MAX Segmente, knoten_guard),
# Traufring und Fuss bleiben aus den Fotos. Grenze aus Daten: Lasertoleranz waagrecht aus DOM1-Hoehenfehler / Laserneigung, Rasterquantisierung und Isolinien-
# Rauschen; die erste Rasterzelle innen an der Traufkante (Mischzelle Dach/Strasse) zaehlt nicht. Kein gueltiger Polygonzug -> Foto bleibt, Beleg WIDERSPRUCH.
DOM1_SIGMA_Z = 0.3      # Hoehenfehler DOM1 (LGL-Angabe, wie massstab_hoehe_tor TOL_DACH "DOM1 0.3")
DOM1_RASTER = 1.0       # Rasterweite DOM1 (m)
VETO_PASST_M = 0.05     # Polygonzug gilt als vetotreu, wenn er hoechstens 5 cm ausserhalb der Vetogrenze steht
TRAUF_SEITEN_IX = (("-d", 1, (0, 3), -1), ("+d", 1, (1, 2), 1), ("-n", 2, (0, 1), -1), ("+n", 2, (2, 3), 1))   # Seite, Achse (1 = d, 2 = n in eave), Ecken, Vorzeichen


def seiten_abstaende(eave, fuss):
    """Je Seite (Reihenfolge -d, +d, -n, +n) Abstand der Traufkante e und der Fusskante f von o nach aussen; Ring bei t steht bei e + t (f - e)."""
    E, F = ecken(eave, fuss); o = np.asarray(eave[0], float); out = []
    for _, ax, ix, sg in TRAUF_SEITEN_IX:
        a = np.asarray(eave[ax], float); out.append((float(np.mean([sg * (E[i] - o) @ a for i in ix])), float(np.mean([sg * (F[i] - o) @ a for i in ix]))))
    return out


def veto_toleranz(iso, z_lo, z_hi):
    """Waagrechte Vetogrenze aus den Laserdaten: tan(alpha) = Theil-Sen-Steigung dz/dL der Isolinien zwischen z_lo..z_hi (Paare 1..3 m Hoehenabstand, Plateaus der
    Klemmung "nach oben nicht breiter" ohne Wegaenderung zaehlen nicht), tol = sqrt((sigma_z / tan)^2 + (Raster/sqrt 12)^2 + sigma_iso^2), sigma_iso = 1,48 MAD
    der zweiten Differenzen / sqrt(1,5). -> (tol | None, tan | None, Herleitung)."""
    zk = [z for z in sorted(iso) if z_lo - 1e-6 <= z <= z_hi + 1e-6]; sl = []; r2 = []
    for j in range(4):
        w = np.array([np.nan if iso[z][j] is None else float(iso[z][j]) for z in zk]); zz = np.array(zk, float); ok = np.isfinite(w)
        if ok.sum() < 5: continue
        w_, z_ = w[ok], zz[ok]; dz_ = z_[None, :] - z_[:, None]; dw_ = w_[:, None] - w_[None, :]
        m = (dz_ >= 1.0 - 1e-6) & (dz_ <= 3.0 + 1e-6) & (dw_ > 0.05)
        if m.sum() >= 3: sl.append(float(np.median(dz_[m] / dw_[m])))
        r2 += list(w_[1:-1] - 0.5 * (w_[:-2] + w_[2:]))
    if not sl: return None, None, "Laser ohne messbare Dachneigung (Isolinien konstant/blind) - kein Veto"
    tan_ = float(np.median(sl)); s_iso = 1.4826 * float(np.median(np.abs(r2))) / math.sqrt(1.5) if r2 else 0.0
    tol = math.sqrt((DOM1_SIGMA_Z / tan_) ** 2 + (DOM1_RASTER / math.sqrt(12)) ** 2 + s_iso ** 2)
    return tol, tan_, (f"sqrt((DOM1 {DOM1_SIGMA_Z} m / tan {tan_:.2f})^2 + (Raster {DOM1_RASTER} m / sqrt 12)^2 + Isolinienrauschen {s_iso:.3f}^2) = {tol:.2f} m waagrecht")


def knoten_dom1_veto(knoten, eave, fuss, iso, k_max=K_MAX):
    """Polygonzug [(t, z)] (t 0 Traufring .. 1 Fuss) gegen die Laser-Isolinien {z: [l_-d, l_+d, l_-n, l_+n] | None}. Steht die Fotoflaeche an einer vertrauenswuerdigen
    Laserhoehe (ueber der Traufmischzelle) im Seitenmedian mehr als tol ausserhalb, muss sie dort auf die Isolinie (sonst nur bis tol); gesucht wird der Polygonzug mit
    1..k_max Segmenten, gleichen Endknoten, Guard, der dem Fotozug am naechsten liegt (Nelder-Mead, mehrere Starts). -> (Knoten neu | None, Info)."""
    from scipy.optimize import minimize
    kn = [(float(t), float(z)) for t, z in knoten]; z_t, z_f = kn[0][1], kn[-1][1]; sa = seiten_abstaende(eave, fuss)
    spann = np.array([e - f for e, f in sa]); info = dict(angewandt=False)
    if (spann <= 0.1).any(): return None, dict(info, grund="Traufe nicht breiter als der Fuss")
    tol, tan_, herl = veto_toleranz(iso, z_t, z_f); info.update(tol_m=None if tol is None else round(tol, 3), tol_herleitung=herl)
    if tol is None: return None, dict(info, grund=herl)
    z_ab = z_t + DOM1_RASTER * tan_; info["z_ab"] = round(z_ab, 2)                     # erste Rasterzelle innen an der Traufkante = Mischzelle
    t_von_z = lambda k_, z: np.interp(z, [q[1] for q in k_], [q[0] for q in k_])
    zs, cs, vs = [], [], []
    for z in sorted(iso):
        if not (z_ab - 1e-6 <= z <= z_f + 1e-6): continue
        L = iso[z]; js = [j for j in range(4) if L[j] is not None]
        if len(js) < 2: continue
        tf = float(t_von_z(kn, z)); v = float(np.median([(sa[j][0] + tf * (sa[j][1] - sa[j][0])) - L[j] for j in js]))   # Fotoflaeche minus Laser (m, + = draussen)
        t_iso = float(np.median([(sa[j][0] - L[j]) / spann[j] for j in js])); t_tol = float(np.median([(sa[j][0] - L[j] - tol) / spann[j] for j in js]))
        zs.append(z); vs.append(v); cs.append(min(1.0, t_iso if v > tol else t_tol))
    if not zs: return None, dict(info, grund=f"keine Laserhoehe ueber der Traufmischzelle (ab z {z_ab:.2f})")
    zs = np.array(zs); cs = np.array(cs); vs = np.array(vs); sp = float(np.mean(spann))
    info.update(foto_minus_laser_median_m=round(float(np.median(vs)), 2), foto_minus_laser_max_m=round(float(vs.max()), 2), hoehen=len(zs))
    if (vs <= tol).all(): return None, dict(info, grund="Fotoflaeche innerhalb der Vetogrenze")
    zd = np.linspace(z_t, z_f, 200); tf_d = t_von_z(kn, zd)
    def zug(x): return [(0.0, z_t)] + sorted((float(x[2 * i]), float(x[2 * i + 1])) for i in range(len(x) // 2)) + [(1.0, z_f)]
    def kosten(x):
        k_ = zug(x)
        if any(b[0] <= a[0] + 1e-3 or b[1] <= a[1] + 1e-3 for a, b in zip(k_[:-1], k_[1:])): return 1e6
        return float(np.mean((t_von_z(k_, zd) - tf_d) ** 2) + 1e4 * np.mean(np.maximum(0.0, cs - t_von_z(k_, zs)) ** 2))
    env = np.maximum.accumulate(np.maximum(t_von_z(kn, zs), cs))                     # Startwerte auf der Huellkurve (Foto oder Veto, nach oben nicht zurueck)
    best = []
    for m in range(1, k_max):
        starts = []
        if len(kn) - 2 == m: starts.append([v for q in kn[1:-1] for v in q])
        for q in (np.linspace(0, 1, m + 2)[1:-1], np.linspace(0, 1, m + 2)[1:-1] ** 0.6, np.linspace(0, 1, m + 2)[1:-1] ** 1.6):
            zq = zs[0] + q * (zs[-1] - zs[0]); starts.append([v for zz, tt in zip(zq, np.interp(zq, zs, env)) for v in (float(tt), float(zz))])
        for x0 in starts:
            r = minimize(kosten, np.array(x0, float), method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-9, maxiter=4000 * m))
            k_ = zug(r.x); aus = float(np.max((cs - t_von_z(k_, zs)) * sp))
            if r.fun < 1e5 and aus <= VETO_PASST_M and knoten_guard(k_, eave, fuss) is None:
                best.append((float(np.mean((t_von_z(k_, zd) - tf_d) ** 2)), m, k_, aus))
    if not best: return None, dict(info, grund="kein gueltiger Polygonzug (Guard) haelt die Laser-Vetogrenze - WIDERSPRUCH Foto gegen Laser, Fotozug bleibt")
    b0 = min(b[0] for b in best); kos, m, k_, aus = min([b for b in best if b[0] <= 1.2 * b0 + 1e-9], key=lambda b: (b[1], b[0]))
    v_neu = [float(np.median([(sa[j][0] + float(t_von_z(k_, z)) * (sa[j][1] - sa[j][0])) - iso[z][j] for j in range(4) if iso[z][j] is not None])) for z in zs]
    return [(round(t, 4), round(z, 3)) for t, z in k_], dict(info, angewandt=True, segmente=m + 1, knoten_foto=[(round(t, 3), round(z, 2)) for t, z in kn],
                                                                 abstand_foto_t_rms=round(math.sqrt(kos), 4), restueberstand_m=round(aus, 3),
                                                                 neu_minus_laser_median_m=round(float(np.median(v_neu)), 2), neu_minus_laser_max_m=round(float(np.max(v_neu)), 2))


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# MEHRHEIT FOTO / WOLKE / LASER FUER DAS DOM1-VETO (28.11.2026, Befund Schwabentor-1122 Lauf 1127b: Turmdach 84 % der Dachpunkte > 15 cm neben dem Modell,
# waagrechte Krempe 1,6 m an der Traufe, senkrechtes Band z 42-43): das Ringveto setzte 72 Ringseiten bis 1,64 m nach innen auf die Hoehenlinie des 1-m-Laserrasters
# ("Laser gewinnt immer") - die Kettenwolke stand dort auf der Fotoflaeche (Aufschiebling + gerade Flaeche), nicht auf dem Laser. Hier: ein Veto gilt nur, wo die rohe
# Kettenwolke (Punkte, NICHT die schon DOM1-gekappten Scheiben - Lehre 1122zh "Wolke und Laser einig" war zirkulaer) der Laserflaeche naeher liegt als der Fotoflaeche.
# Jedes Veto meldet, wie viele Wolkenpunkte es kostet (Punkte im Band um die Fotoflaeche, die nach dem Umformen ausserhalb liegen) und gewinnt. Ohne Wolkenbeleg oder
# gegen die Wolke: KEIN Umformen, Bauteilklasse ROT im Beleg (Konflikt Laser gegen Foto+Wolke ist ein Rahmen-/Messbefund, kein Bauauftrag).
WOLKE_BAND = 0.15        # Punkt "liegt auf" einer Flaeche, wenn waagrecht <= 0,15 m (Herleitung siehe wolke_band_herleitung; Schwellen-Register)
WOLKE_MIN_PUNKTE = 60    # Wolkenbeleg: >= 60 Punkte im Band um alt ODER neu (3 Scheiben x 20 Punkte = dach_profil_wolke seiten_messen max(min_p // 4, 15) bei min_p 80)
WOLKE_R_RAND = 1.0       # Dachpunkte bis 1 m ausserhalb der Traufkante (Traufkasten/Rauschsaum gehoeren dazu, Nachbardaecher nicht)


def wolke_band_herleitung(pz, pj, pa, fl):
    """Robuste Streuung der Wolkenpunkte um die Flaeche, auf der sie liegen (1,4826 MAD der waagrechten Abweichung im 0,5-m-Fenster) -> (sigma | None).
    Bericht neben WOLKE_BAND: Band = max(WOLKE_BAND, 2 sigma) waere die datengetriebene Grenze; gemeldet, nicht stillschweigend benutzt."""
    if pz is None or not len(pz): return None
    s = flaeche_an(fl, pz, pj); r = pa - s; r = r[np.abs(r) <= 0.5]
    return float(1.4826 * np.median(np.abs(r - np.median(r)))) if len(r) >= WOLKE_MIN_PUNKTE else None


_WOLKE_CACHE = {}


def wolke_dachpunkte(pfad, o, d, n, z_lo, z_hi, r_max, quellen=None):
    """Rohe Wolkenpunkte im Dachbereich als Seitenpunkte (z, Seite 0..3 = -d, +d, -n, +n, Abstand nach aussen a) im Rahmen o, d, n. Seite = dominante Richtung.
    pfad: .npy (N, >= 3) im Modellrahmen; quellen: optional .quellen.npy gleicher Laenge + Liste erlaubter Quellen-Nummern (vereinte Wolke ohne Fremdteilnetz).
    -> (z, j, a) Arrays oder (None, None, None), wenn nicht lesbar. Liest blockweise (RAM)."""
    key = (str(pfad), tuple(np.round(o, 3)), tuple(np.round(d, 4)), round(float(z_lo), 2), round(float(z_hi), 2), round(float(r_max), 2), str(quellen))
    if key in _WOLKE_CACHE: return _WOLKE_CACHE[key]
    out = (None, None, None)
    try:
        if pfad and os.path.exists(str(pfad)):
            P = np.load(str(pfad), mmap_mode="r"); Q = None
            if quellen and os.path.exists(str(quellen[0])): Q = np.load(str(quellen[0]), mmap_mode="r")
            o, d, n = (np.asarray(x, float) for x in (o, d, n)); zz, jj, aa = [], [], []
            for i in range(0, P.shape[0], 2_000_000):
                c = np.asarray(P[i:i + 2_000_000, :3], float); m = (c[:, 2] >= z_lo) & (c[:, 2] <= z_hi)
                if Q is not None: m &= np.isin(np.asarray(Q[i:i + 2_000_000]), list(quellen[1]))
                c = c[m]; u = (c[:, :2] - o) @ d; v = (c[:, :2] - o) @ n; m2 = np.maximum(np.abs(u), np.abs(v)) <= r_max; c, u, v = c[m2], u[m2], v[m2]
                j = np.where(np.abs(u) >= np.abs(v), np.where(u < 0, 0, 1), np.where(v < 0, 2, 3)); a = np.where(j < 2, np.abs(u), np.abs(v))
                zz.append(c[:, 2]); jj.append(j); aa.append(a)
            out = (np.concatenate(zz), np.concatenate(jj).astype(np.int8), np.concatenate(aa))
    except Exception as ex:
        print(f"Wolke {pfad} nicht lesbar: {ex}")
    _WOLKE_CACHE[key] = out; return out


def flaeche_seiten(rs, o, d, n):
    """Ringflaeche -> (z je Ring, (k, 4) Abstand nach aussen je Seite -d, +d, -n, +n) wie ringe_dom1_veto (Ring = Viereck um die Achse)."""
    o, d, n = (np.asarray(x, float) for x in (o, d, n)); zs, A = [], []
    for r in rs:
        r = np.asarray(r, float); u = (r[:, :2] - o) @ d; v = (r[:, :2] - o) @ n; zs.append(float(r[0, 2])); A.append([(-u).max(), u.max(), (-v).max(), v.max()])
    zs = np.array(zs); A = np.array(A); ix = np.argsort(zs, kind="stable"); return zs[ix], A[ix]


def flaeche_an(fl, pz, pj):
    """Abstand der Flaeche nach aussen in Hoehe pz auf Seite pj (lineare Interpolation zwischen den Ringen; ausserhalb NaN)."""
    zs, A = fl; out = np.full(len(pz), np.nan)
    for j in range(4):
        m = pj == j
        if m.any(): out[m] = np.interp(pz[m], zs, A[:, j], left=np.nan, right=np.nan)
    return out


WOLKE_FENSTER = 0.5      # Punkte bis 0,5 m vor/hinter den beiden Flaechen zaehlen fuer die Lage der Wolke (= Laenge des laengsten Vetos + Rauschsaum; ferner: Nachbar/Traufkasten)


def wolke_kosten(pz, pj, pa, fl_alt, fl_neu, band=WOLKE_BAND, seiten=(0, 1, 2, 3)):
    """Was ein Umformen alt -> neu die Wolke kostet: verloren = Punkte im Band um alt, nicht mehr im Band um neu; gewonnen umgekehrt; belegt = Punkte im Fenster
    zwischen den Flaechen (+- WOLKE_FENSTER); med_alt / med_neu = Median (Wolke minus Flaeche) waagrecht dieser Punkte (+ = Wolke weiter draussen).
    Nur Hoehen, die beide Flaechen abdecken, nur die genannten Seiten. -> dict(verloren, gewonnen, belegt, med_alt, med_neu)."""
    leer = dict(verloren=0, gewonnen=0, belegt=0, med_alt=None, med_neu=None)
    if pz is None or not len(pz): return leer
    m = np.isin(pj, list(seiten)); z, j, a = pz[m], pj[m], pa[m]
    sa, sn = flaeche_an(fl_alt, z, j), flaeche_an(fl_neu, z, j); ok = np.isfinite(sa) & np.isfinite(sn)
    ok &= (a >= np.minimum(sa, sn) - WOLKE_FENSTER) & (a <= np.maximum(sa, sn) + WOLKE_FENSTER)
    if not ok.any(): return leer
    na = ok & (np.abs(a - sa) <= band); nn = ok & (np.abs(a - sn) <= band)
    return dict(verloren=int((na & ~nn).sum()), gewonnen=int((nn & ~na).sum()), belegt=int(ok.sum()),
                med_alt=round(float(np.median(a[ok] - sa[ok])), 3), med_neu=round(float(np.median(a[ok] - sn[ok])), 3))


def veto_mehrheit(kosten, tol=VETO_TOL, min_punkte=WOLKE_MIN_PUNKTE):
    """Mehrheit aus Foto (alt), Laser (neu) und Wolke (rohe Punkte):
    'laser'       = Wolke liegt auf der Laserflaeche (|Median| <= tol) und naeher an ihr als an der Fotoflaeche -> Veto darf umformen;
    'foto'        = Wolke liegt naeher an der Fotoflaeche (oder gleich nah) -> Laser allein gegen Foto + Wolke: NICHT umformen, ROT;
    'widerspruch' = Wolke naeher am Laser, aber nicht auf ihm (> tol) -> keine Mehrheit: NICHT umformen, ROT;
    'ohne_wolke'  = < min_punkte Punkte -> kein Wolkenbeleg: NICHT umformen, ROT (Rot-Probe "Veto ohne Wolkenbeleg -> Fehler"). -> (urteil, Text)."""
    k = kosten; txt = f"Wolke {k['belegt']} Punkte, Veto kostet {k['verloren']} / gewinnt {k['gewonnen']} Punkte im {WOLKE_BAND:.2f}-m-Band"
    if k["belegt"] < min_punkte or k["med_alt"] is None: return "ohne_wolke", txt + f" (< {min_punkte} = KEIN WOLKENBELEG)"
    txt += f", Wolke minus Foto {k['med_alt']:+.2f} m / minus Laser {k['med_neu']:+.2f} m (Grenze {tol:.2f})"
    if abs(k["med_neu"]) < abs(k["med_alt"]): return ("laser", txt + " -> Wolke stuetzt den Laser") if abs(k["med_neu"]) <= tol else ("widerspruch", txt + " -> Wolke auf keiner der beiden")
    return "foto", txt + " -> Wolke stuetzt das Foto"


WOLKE_MIN_LOKAL = 20     # Wolkenbeleg je Ringseite (Fenster +- WOLKE_Z_FENSTER): 20 Punkte = dach_profil_wolke.seiten_messen max(min_p // 4, 15) je 0,5-m-Scheibe und Seite
VETO_STUFE_MAX = 0.5     # waagrechte Stufe zwischen zwei Ringen gegenueber der Fotoflaeche: 0,5 m = halbe Zelle des 1-m-DOM1-Rasters (groesser = Rasterkante als Gestalt)
WOLKE_Z_FENSTER = 0.25   # Hoehenfenster je Ringseite = halbe Scheibe (0,5 m) von dach_profil_wolke; 1. Fassung (je ganze Seite) liess an der Traufe die 1,5-m-Krempe stehen


def ringe_veto_mehrheit(rs, o, d, n, iso, pts, tol=VETO_TOL):
    """Ringveto NUR fuer die Ringseiten, an denen die Wolke (Hoehenfenster +- WOLKE_Z_FENSTER, dieselbe Seite) den Laser stuetzt (veto_mehrheit).
    28.11.2026 erste Fassung je ganze Seite: Seite -d im Mittel 'laser' (oben passt der Laser), an der Traufe aber 1,5 m Krempe gegen die Wolke -> je Ringseite.
    -> (Ringe, angewandte Eingriffe, {seite: dict(urteil (laser/foto/gemischt/ohne_wolke/widerspruch), text, kosten (Summe), eingriffe, angewandt)})."""
    rv, ein = ringe_dom1_veto(rs, o, d, n, iso, tol=tol); pz, pj, pa = pts if pts is not None else (None, None, None)
    fa, fv = flaeche_seiten(rs, o, d, n), flaeche_seiten(rv, o, d, n); urt = {}; o_, d_, n_ = (np.asarray(x, float) for x in (o, d, n))
    rn = [np.array(r, float).copy() for r in rs]; ein_n = []; SN = ("-d", "+d", "-n", "+n"); ur = {}
    zr_ = [float(np.asarray(r)[0, 2]) for r in rs]; tw_ = veto_toleranz(iso, min(zr_), max(zr_))[0] if iso else None
    tol_w = max(tol, tw_ or 0.0)                                                         # Wolke "auf dem Laser": Lasergrenze aus den Daten (wie knoten_dom1_veto), mind. VETO_TOL
    for e in ein:
        j = SN.index(e["seite"]); z = float(e["z"])
        if pz is None: k = dict(verloren=0, gewonnen=0, belegt=0, med_alt=None, med_neu=None)
        else:
            m = (pj == j) & (np.abs(pz - z) <= WOLKE_Z_FENSTER); k = wolke_kosten(pz[m], pj[m], pa[m], fa, fv, seiten=(j,))
        ur[(e["ring"], j)] = (veto_mehrheit(k, tol=tol_w, min_punkte=WOLKE_MIN_LOKAL), k)
    for e in ein:
        j = SN.index(e["seite"]); (u, t), k = ur[(e["ring"], j)]
        # Lauf >= 2 Ringe: eine einzelne Ringseite (0,3 m) liegt unter der Aufloesung der Wolkenfenster (0,5 m) und gaebe eine Kerbe (Probe 28.11.: Seite -n z 42,3)
        if u == "laser" and not any(ur.get((e["ring"] + s_, j), ((None,),))[0][0] == "laser" for s_ in (-1, 1)): u = "einzeln"
        s = urt.setdefault(e["seite"], dict(urteile={}, kosten=dict(verloren=0, gewonnen=0, belegt=0), eingriffe=0, angewandt=0))
        s["urteile"][u] = s["urteile"].get(u, 0) + 1; s["eingriffe"] += 1
        for q in ("verloren", "gewonnen", "belegt"): s["kosten"][q] += k[q]
        if u == "laser":                                                                 # nur diese Ringseite auf die Isolinie (wie ringe_dom1_veto)
            r = rn[e["ring"]]; w = (r[:, :2] - o_) @ (d_ if j < 2 else n_); sg = -1 if j in (0, 2) else 1; zu = sg * w > e["laser_m"] + tol
            if zu.any():
                w2 = np.where(zu, sg * e["laser_m"], w); uu = (r[:, :2] - o_) @ d_; vv = (r[:, :2] - o_) @ n_
                if j < 2: uu = w2
                else: vv = w2
                rn[e["ring"]] = np.c_[o_ + uu[:, None] * d_ + vv[:, None] * n_, r[:, 2]]; ein_n.append(e); s["angewandt"] += 1
    # STUFEN-GUARD: ein Veto darf zwischen zwei Ringen keine waagrechte Stufe > VETO_STUFE_MAX gegenueber der Fotoflaeche erzeugen (Krempe an der Traufe, Kopf/Kerbe);
    # sonst wird die betroffene Ringseite zurueckgenommen (bis nichts mehr springt) und als 'stufe' gezaehlt -> Bauteilklasse ROT im Beleg.
    while True:
        A0 = np.array([[(-(np.asarray(r)[:, :2] - o_) @ d_).max(), ((np.asarray(r)[:, :2] - o_) @ d_).max(), (-(np.asarray(r)[:, :2] - o_) @ n_).max(), ((np.asarray(r)[:, :2] - o_) @ n_).max()] for r in rs])
        A1 = np.array([[(-(r[:, :2] - o_) @ d_).max(), ((r[:, :2] - o_) @ d_).max(), (-(r[:, :2] - o_) @ n_).max(), ((r[:, :2] - o_) @ n_).max()] for r in rn])
        weg = None
        for j in range(4):
            # nur der UNTERE Anfang eines Veto-Laufs (Ring darunter nicht umgeformt -> Krempe nach innen); Traufring -> erster Ring ausgenommen (Kante der Traufe:
            # dort darf Laser + Wolke einen flachen Aufschiebling setzen); zurueckgenommen wird der untere Ring des Laufs, der Lauf rueckt so lange nach oben, bis kein Sprung bleibt
            dv = np.abs(np.diff(A1[:, j]) - np.diff(A0[:, j])); vet = np.abs(A1[:, j] - A0[:, j]) > 1e-6
            ix = [i for i in np.nonzero(dv > VETO_STUFE_MAX)[0] if i >= 1 and vet[i + 1] and not vet[i]]
            if ix: weg = (int(ix[0]) + 1, j); break
        if weg is None: break
        k_, j = weg; r = rn[k_]; uu = (r[:, :2] - o_) @ d_; vv = (r[:, :2] - o_) @ n_; r0 = np.asarray(rs[k_], float); sg = -1 if j in (0, 2) else 1
        if j < 2: u0 = (r0[:, :2] - o_) @ d_; uu = np.where(sg * u0 > 0, u0, uu)               # nur die Ecken DIESER Seite zurueck (die Gegenseite behaelt ihr Veto)
        else: v0 = (r0[:, :2] - o_) @ n_; vv = np.where(sg * v0 > 0, v0, vv)
        rn[k_] = np.c_[o_ + uu[:, None] * d_ + vv[:, None] * n_, r[:, 2]]
        e_ = next((e for e in ein_n if e["ring"] == k_ and e["seite"] == SN[j]), None)
        if e_ is not None:
            ein_n.remove(e_); s = urt[SN[j]]; s["angewandt"] -= 1; s["urteile"]["laser"] -= 1; s["urteile"]["stufe"] = s["urteile"].get("stufe", 0) + 1
            if not s["urteile"]["laser"]: s["urteile"].pop("laser")
    for nm, s in urt.items():
        uu_ = s.pop("urteile"); s["urteil"] = next(iter(uu_)) if len(uu_) == 1 else "gemischt"; s["urteile_je_ring"] = uu_; k = s["kosten"]
        s["text"] = (f"{s['angewandt']} von {s['eingriffe']} Ringseiten mit Wolkenmehrheit umgeformt ({uu_}); das volle Laser-Veto dieser Seite kostet {k['verloren']} / gewinnt {k['gewonnen']} "
                     f"Wolkenpunkte im {WOLKE_BAND:.2f}-m-Band ({k['belegt']} Punkte in den Hoehenfenstern)")
    return rn, ein_n, urt


def wolke_fuer_dach(D, eave, z_t, z_f):
    """Rohe Kettenwolke des Dachprofils (D['wolke'], ohne Fremdteilnetz) als Seitenpunkte zwischen Traufe und Fuss. -> (pz, pj, pa) oder None (keine Wolke)."""
    r_ = max(abs(float(x)) for x in eave[3:7]) + WOLKE_R_RAND; pf = D.get("wolke"); qu = None
    vj = os.path.join(os.path.dirname(str(pf or "")), "vereint.json")
    if pf and os.path.exists(vj):
        # vereinte Wolke (tools/wolke_vereinigen.py): nur die Bezugsquelle (Kettenwolke) stimmt ab - Fremdteilnetze koennen am Dach versetzt liegen (1122: handy_teil ~1,3 m daneben)
        try:
            V_ = json.load(open(vj)); qs_ = V_.get("quellen") or []; ix_ = [i for i, q in enumerate(qs_) if q.get("rolle") == "Bezug"] or [0]
            qf_ = os.path.join(os.path.dirname(str(pf)), os.path.basename(str(V_.get("ply") or "vereint_modell.ply")) + ".quellen.npy")
            if os.path.exists(qf_): qu = (qf_, ix_)
        except Exception as ex: print(f"vereint.json nicht lesbar ({ex}) - alle Quellen stimmen ab")
    pz, pj, pa = wolke_dachpunkte(pf, D["o"], D["d"], D["n"], z_t + 0.05, z_f, r_, quellen=qu)
    return None if pz is None else (pz, pj, pa)


def segmente_block(je, sicht, A, eave, fuss, z_t, z_f, unterbau, n_max, k_max=K_MAX):
    """Polygonzug je Foto (foto_segmente + segmente_waehlen) fuer alle Fotos mit genug Hoehen, gut = Deckung >= GUT_DECKUNG und Restfehler <= GUT_FEHLER;
    Konsens segmente_auswerten. -> Block 'segmente' (mit je_foto: k, Knoten, Restfehler je k)."""
    sj = []; jj = [j for j in je if j["foto"] in sicht and j["hoehen"] >= GUT_DECKUNG * n_max]
    # 30.11.2026 (Befund LZ1: 55 % der Dachstufe, ein Kern): foto_segmente je Foto parallel (je_foto_parallel, bitgleich)
    ergs = je_foto_parallel(foto_segmente, [mit_kw(sicht[j["foto"]][0], sicht[j["foto"]][1], A, sicht[j["foto"]][2], eave, fuss, z_t, z_f, unterbau, sicht[j["foto"]][3], k_max=k_max) for j in jj])
    for j, erg in zip(jj, ergs):
        mk_, pj_, C0_, hz = sicht[j["foto"]]
        if erg is None: continue
        gm, gq = gewinn_aus_foto(hz, pj_, A, C0_, 0.5 * (z_t + z_f)) if os.environ.get("SEG_GEWINN_FEST") != "1" else (None, "SEG_GEWINN_FEST=1 (Vergleichslauf)")
        k = segmente_waehlen(erg, eave, fuss, gm); sj.append(dict(foto=j["foto"], k=k, fits=erg, gut=bool(erg[k][1] <= GUT_FEHLER), gewinn_m=gm, gewinn_quelle=gq))
    out = segmente_auswerten(sj, eave, fuss, z_t, z_f); out["k_max"] = k_max
    import schwellen_beleg as SB
    gms = [q["gewinn_m"] for q in sj if q["gewinn_m"] is not None]; n_fb = sum(1 for q in sj if q["gewinn_m"] is None)
    out["schwellen_herleitung"] = [SB.herleitung_eintrag("SEG_GEWINN_M", float(np.median(gms)) if gms else SEG_GEWINN_M,
                                                         f"je Foto aus dem Kantenrauschen der Himmelskante (Median {np.median(gms) * 100:.1f} cm, Spanne {min(gms) * 100:.1f}..{max(gms) * 100:.1f} cm, {len(gms)} Fotos)" if gms else "",
                                                         SEG_GEWINN_M, None if gms else "kein Foto mit messbarem Kantenrauschen", fotos_fallback=n_fb)]
    out["je_foto"] = [dict(foto=q["foto"], k=q["k"], gut=q["gut"], gewinn_m=None if q["gewinn_m"] is None else round(q["gewinn_m"], 4), gewinn_quelle=q["gewinn_quelle"],
                           fehler={str(k): round(float(v[1]), 3) for k, v in q["fits"].items()},
                           knoten=[[round(t, 3), round(z, 2)] for t, z in q["fits"][q["k"]][0]], bestimmt=q["fits"][q["k"]][2] if len(q["fits"][q["k"]]) > 2 else None) for q in sj]
    return out


def hypothese_maske(shape, proj, rs, unterbau):
    """Himmelsmaske (True = Himmel) einer Hypothese: konvexe Huellen zwischen aufeinanderfolgenden Ringen + Unterbau-Koerper (Liste von Punktwolken)."""
    import cv2
    m = np.zeros(shape, np.uint8)
    for P in [np.vstack([a, b]) for a, b in zip(rs[:-1], rs[1:])] + list(unterbau):
        q, zc = proj(P)
        if (zc <= 0.3).any(): continue
        cv2.fillConvexPoly(m, cv2.convexHull(np.round(q).astype(np.int32)), 255)
    return m == 0


def aufsatz(A, a, z_f, hoehe=1.5):
    """Aufsatz-Koerper der Hypothese (nur fuer die Silhouette): Quader halb a ueber dem Fuss."""
    return np.array([[A[0] + sx * a, A[1] + sy * a, z] for sx in (-1, 1) for sy in (-1, 1) for z in (z_f, z_f + hoehe)])


def foto_form(maske, proj, A, zs, C, eave, fuss, z_t, z_fs, unterbau, cs=None, hz=None):
    """Analyse durch Synthese: gemessene Halbbreiten h(z) gegen die der gerenderten Hypothese (Dachflaeche g(t; c) Traufe -> Fuss bei z_f, darauf der Aufsatz)
    je (z_f, c). Vergleich ueber z_t + 0,3 .. max(z_fs) + 0,8 (der Fuss selbst steckt im Bild hoeher als in 3D, weil die hintere Dachflaeche von unten
    ueber ihn ragt - deshalb nicht am Knick der Breite ablesen, sondern mitrendern). -> (c, z_f, {(z_f, c): fehler}, n_hoehen) oder None."""
    z_fs = np.atleast_1d(z_fs); hz = hz if hz is not None else breite_messen(maske, proj, A, zs, C); zz = [z for z in hz if z_t + 0.3 <= z <= max(z_fs) + 0.8]
    if len(zz) < 15: return None
    zz = np.array(zz); fe = {}
    for z_f in z_fs:
        for c in (C_GITTER if cs is None else cs):
            hs = breite_messen(hypothese_maske(maske.shape, proj, ringe(eave, fuss, z_t, float(z_f), c), list(unterbau) + [aufsatz(fuss[0], fuss[1], float(z_f))]), proj, A, zz, C)
            d_ = [abs(hz[round(float(z), 2)] - hs[round(float(z), 2)]) for z in zz if round(float(z), 2) in hs]
            if len(d_) >= 0.7 * len(zz): fe[(round(float(z_f), 2), float(c))] = float(np.mean(np.minimum(d_, 1.5)))   # Ausreisser (Nachbar/Kabel) gedeckelt
    if not fe: return None
    k = min(fe, key=fe.get); return k[1], k[0], fe, len(zz)


def auswerten(je, n_hoehen_max):
    """je: Liste dict(foto, c, fehler, fehler_gerade, hoehen). Nur GUTE Fotos zaehlen (mind. GUT_DECKUNG der Hoehen Traufe..Fuss gesehen, Restfehler <= GUT_FEHLER m:
    sonst verdeckt ein Nachbar/Bildrand die Grate oder die Kamera ist ungenau). c = Median der guten Fotos, Familie = familie(c); gueltig, wenn >= MIN_FOTOS gute Fotos
    und >= KONSENS davon innerhalb +-FAMILIE_SCHWELLE um c liegen (Formfamilie aus >= 3 Fotos, nicht ein Einzelfoto)."""
    erg = dict(gueltig=False, fotos=len(je)); gut = [j for j in je if j["hoehen"] >= GUT_DECKUNG * n_hoehen_max and j["fehler"] <= GUT_FEHLER]
    st = {}
    for j in je: j["familie"] = familie(j["c"]); j["gut"] = j in gut
    for j in gut: st[j["familie"]] = st.get(j["familie"], 0) + 1
    erg.update(stimmen_gut=st, fotos_gut=len(gut))
    if len(gut) < MIN_FOTOS: erg["grund"] = f"nur {len(gut)} gute Fotos (verlangt {MIN_FOTOS})"; return erg
    c = float(np.median([j["c"] for j in gut])); k = sum(abs(j["c"] - c) <= FAMILIE_SCHWELLE for j in gut)
    if all("z_fuss" in j for j in gut): zf_ = [j["z_fuss"] for j in gut]; erg.update(z_fuss=round(float(np.median(zf_)), 2), z_fuss_streuung=round(float(np.median(np.abs(np.array(zf_) - np.median(zf_)))), 2))
    erg.update(c=round(c, 2), familie=familie(c), konsens=round(k / len(gut), 2), fehler_median=round(float(np.median([j["fehler"] for j in gut])), 3),
               fehler_gerade_median=round(float(np.median([j["fehler_gerade"] for j in gut])), 3))
    if k < MIN_FOTOS or k < KONSENS * len(gut): erg["grund"] = f"Fotos uneins: nur {k} von {len(gut)} bei c {c:+.2f} +-{FAMILIE_SCHWELLE}"; return erg
    erg.update(gueltig=True, grund=None); return erg


PF_TOL_MIN = 0.07      # Fototoleranz der Profilform mindestens 7 cm (= 0,8 mm Druck-Mindestmass in H0 1:87; feiner ist im Modell nicht darstellbar)
PF_TOL_PX = 3.0        # ... sonst 3 Pixel an der Achse (Maskenkante +-1 px, Ziegel-/Firstrauschen)
PF_MIN_LAENGE = 1.5    # mind. 1,5 m Dachflaeche oberhalb des Traufschattens je Foto
PF_RAND = 0.3          # Abstand ueber der Traufschatten-Grenze
PF_K_SIGMA = 3         # Toleranz = 3 Sigma des gemessenen Kantenrauschens (Definitionsfaktor)


def pf_toleranz(m):
    """Fototoleranz der Pfeilhoehe EINES Fotos, aus den Daten (Schwellen-Tor 28.11.2026): max(PF_K_SIGMA x Kantenrauschen der Himmelskante (kantenrauschen),
    PF_TOL_MIN = Druck-Mindestmass). Kantenrauschen nicht messbar (< 8 Hoehentripel) -> ANNAHME PF_TOL_PX x m/px. -> (tol, quelle)."""
    s_ = kantenrauschen(m["hz"])
    if s_ is not None: return max(PF_K_SIGMA * s_, PF_TOL_MIN), f"{PF_K_SIGMA} x Kantenrauschen {s_ * 100:.1f} cm (min {PF_TOL_MIN})"
    return max(PF_TOL_PX * float(m.get("mpp") or 0.0), PF_TOL_MIN), f"ANNAHME: feste Zahl PF_TOL_PX {PF_TOL_PX} px (Kantenrauschen nicht messbar)"


def traufschatten_z(z_t, r_ecke, elev_grad):
    """Bis zu welcher Hoehe die Traufe (Ecke, Abstand r_ecke von der Achse) die Silhouette an der Achse VERDECKT: von unten unter dem Hoehenwinkel elev sieht man
    an der Achsenzeile noch die Traufkante, nicht die Dachflaeche (Perspektive). Reine Geometrie, keine Objektkonstante."""
    return z_t + r_ecke * math.tan(math.radians(max(elev_grad, 0.0))) + PF_RAND


def profil_form(mess, z_t, r_ecke, z_f):
    """EBEN oder GEKRUEMMT aus den Fotos selbst (28.11.2026, Nutzer: 'Kette muss die Dachform automatisch erkennen').
    mess: Liste dict(foto, hz {z: Halbbreite an der Achse}, elev Grad, mpp m/px). Je Foto nur der Teil OBERHALB des Traufschattens (traufschatten_z) bis z_f:
    Gerade h(z) und Parabel einpassen; Pfeilhoehe der Parabel ueber die gemessene Laenge (= groesste Abweichung einer gleichmaessigen Kruemmung von der Geraden, m)
    gegen die Fototoleranz pf_toleranz (3 x Kantenrauschen, min PF_TOL_MIN; ANNAHME PF_TOL_PX x m/px). Foto stimmt 'eben', wenn Pfeil < Toleranz, sonst 'konkav'/'konvex' (Vorzeichen).
    Form gilt, wenn >= MIN_FOTOS Fotos messen und >= KONSENS davon dieselbe Stimme haben; sonst 'unbestimmt' (Aufrufer: Fallback Ebene, gemeldet)."""
    je = []
    for m in mess:
        z0 = traufschatten_z(z_t, r_ecke, m["elev"]); zz = np.array([z for z in sorted(m["hz"]) if z0 <= z <= z_f], float)
        if len(zz) < 5 or zz[-1] - zz[0] < PF_MIN_LAENGE: continue
        h = np.array([m["hz"][round(float(z), 2)] for z in zz]); L = zz[-1] - zz[0]
        A1 = np.c_[zz, np.ones_like(zz)]; r1 = h - A1 @ np.linalg.lstsq(A1, h, rcond=None)[0]
        q = np.linalg.lstsq(np.c_[(zz - zz.mean()) ** 2, zz, np.ones_like(zz)], h, rcond=None)[0]
        pfeil = float(abs(q[0]) * L * L / 8.0); tol, tol_q = pf_toleranz(m)
        st = "eben" if pfeil < tol else ("konkav" if q[0] > 0 else "konvex")      # q > 0: Halbbreite nimmt nach oben immer langsamer ab = Flaeche oben steiler (geschweift)
        st_ = float(m.get("stuetz") or 1.0); pp_ = np.polyfit(zz, h, 1); sl_ = float(pp_[0]) / st_      # Halbbreite an der Achse = Stuetzfunktion des Rechtecks (|cos| + |sin| x Abstand)
        r_ref = float(np.polyval(pp_, z_f - 1.0)) / st_                               # Abstand Achse -> Flaeche 1 m unter dem Fuss (Ebene aus dem freien Silhouettenteil)
        je.append(dict(foto=m["foto"], z0=round(float(zz[0]), 2), z1=round(float(zz[-1]), 2), pfeil=round(pfeil, 3), tol=round(tol, 3), tol_quelle=tol_q,
                       neigung_grad=round(math.degrees(math.atan2(1.0, abs(sl_))), 1) if abs(sl_) > 1e-6 else 90.0, r_ref=round(r_ref, 3), dr_dz=round(sl_, 4),
                       rms_gerade=round(float(np.sqrt((r1 ** 2).mean())), 3), steigung=round(float(np.polyfit(zz, h, 1)[0]), 3), stimme=st))
    erg = dict(fotos=len(je), quelle="dachflaeche_aus_umriss.profil_form: Silhouette oberhalb des Traufschattens, Pfeilhoehe gegen Fototoleranz", je_foto=je)
    if len(je) < MIN_FOTOS: erg.update(form="unbestimmt", grund=f"nur {len(je)} Fotos sehen >= {PF_MIN_LAENGE} m Dachflaeche ueber dem Traufschatten"); return erg
    st = {}
    for j in je: st[j["stimme"]] = st.get(j["stimme"], 0) + 1
    best = max(st, key=st.get); erg.update(stimmen=st, pfeil_median=round(float(np.median([j["pfeil"] for j in je])), 3), tol_median=round(float(np.median([j["tol"] for j in je])), 3),
                                          rms_gerade_median=round(float(np.median([j["rms_gerade"] for j in je])), 3),
                                          neigung_grad_median=round(float(np.median([j["neigung_grad"] for j in je])), 1),
                                          # EBENE aus dem freien Teil (Median ueber die Fotos, ANNAHME: alle Seiten gleich geneigt - je Seite trennen ist offen): r(z) = r_ref + dr_dz (z - z_ref).
                                          # Liegt die Traufkante (r_ecke-Rechteck) AUSSERHALB dieser Ebene auf Traufhoehe, hat das Dach unten einen flacheren Teil (Aufschiebling/Knick):
                                          # z_ebene_trifft_traufe = Hoehe, auf der die Ebene die Traufhalbbreite erreicht (Bauplan: Knick zwischen z_t und dort, Lage aus Traufkante).
                                          ebene=dict(z_ref=round(z_f - 1.0, 2), r_ref=round(float(np.median([j["r_ref"] for j in je])), 3), dr_dz=round(float(np.median([j["dr_dz"] for j in je])), 4)))
    if st[best] < MIN_FOTOS or st[best] < KONSENS * len(je): erg.update(form="unbestimmt", grund=f"Fotos uneins {st}"); return erg
    erg.update(form="eben" if best == "eben" else "gekruemmt", kruemmung=None if best == "eben" else best, konsens=round(st[best] / len(je), 2), grund=None); return erg


def main(argv=None):
    import cv2, flaeche_ortho as FO, dach_aus_fotos as DA
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--profil"); ap.add_argument("--aus"); ap.add_argument("--bild"); ap.add_argument("--max-fotos", type=int, default=300)
    ap.add_argument("--nur-messen", action="store_true"); ap.add_argument("--root"); ap.add_argument("--cache")
    ap.add_argument("--ohne_dom1", action="store_true", help="kein DOM1-Veto der Fotoflaeche (nur Test)")
    ap.add_argument("--neue-masken", type=int, default=250, help="hoechstens so viele fehlende Himmelsmasken neu rechnen (CPU ~1,3 s je Foto; 0 = nur Cache wie bis 28.11.)")
    ap.add_argument("--ohne_segmente", action="store_true", help="kein Segment-Profil (alter Stand: nur Familie g(t; c); Vergleich/Rotprobe)")
    ap.add_argument("--fuss_familie", action="store_true", help="Fuss des Polygonzugs aus der Familie g(t; c) wie bis 29.11.2026 (Vergleich/Rotprobe)")
    a = ap.parse_args(argv)
    od = os.path.dirname(os.path.abspath(a.objekt)); Au = os.path.join(od, "audit"); pp = a.profil or os.path.join(Au, "dach_profil.json")
    try: D = json.load(open(pp))
    except Exception: print("kein Dachprofil", pp); return 3
    if a.root: FO.ROOT = a.root
    SF = D.get("spitze_foto") or {}; TF = D.get("traufe_foto") or {}
    A = np.array(SF["achse"], float) if SF.get("achse") else np.array(D["o"], float) + D["achse_uv"][0] * np.array(D["d"]) + D["achse_uv"][1] * np.array(D["n"])
    zo = [E["z_oben"] for E in (TF.get("seiten") or {}).values() if E.get("gueltig")]; z_t = float(np.median(zo)) if zo and TF.get("gueltig") else float(D["z0"])
    z_hi = float(SF.get("spitze_z") or (D["scheiben"][-1][0] + 2)); zs = np.round(np.arange(z_t, z_hi + 1e-9, SCHRITT), 2)
    obj, cams = FO.kameras_laden(a.objekt); cache = a.cache or os.path.join(Au, "himmel_cache"); mess = []; bilder = []; pf_mess = []; n_neu = 0
    print(f"Achse {A.round(2)}, Traufe z {z_t:.2f} ({'traufe_foto' if zo else 'z0'}), Suche bis z {z_hi:.2f}; {len(cams)} Kameras")
    for nr, (c, pf) in sorted(cams.items()):
        if len(mess) >= a.max_fotos: break
        _, _, C = FO.projektion(np.array([[A[0], A[1], z_t]]), c)
        if math.hypot(C[0] - A[0], C[1] - A[1]) < ABSTAND_MIN: continue
        wh = c.get("bild"); W0, H0 = (int(wh[0]), int(wh[1])) if wh else (int(round(c["cx"] * 2)), int(round(c["cy"] * 2)))
        q_, zc_, _ = FO.projektion(np.array([[A[0], A[1], z_t], [A[0], A[1], z_hi]]), c)
        if (zc_ <= 0).any() or not ((q_[:, 0] >= 0) & (q_[:, 0] < W0) & (q_[:, 1] >= 0) & (q_[:, 1] < H0)).any(): continue    # Dachachse nicht im Bild: keine Maske rechnen
        neu_ = not os.path.exists(os.path.join(cache, f"umriss_{nr}.png")) and not os.path.exists(os.path.join(cache, f"{nr}.kein"))
        if neu_ and n_neu >= a.neue_masken: continue
        M_, s = DA.himmel_laden(dict(name=nr, W0=W0, H0=H0, foto=pf), cache, nur_cache=not neu_)
        n_neu += int(neu_)
        if M_ is None: continue
        proj = projektor(c, s)
        hz = breite_messen(M_, proj, A, zs, C)
        if len(hz) >= 20:
            mess.append((nr, math.degrees(math.atan2(C[1] - A[1], C[0] - A[0])), hz)); bilder.append((nr, pf, c, s, hz))
            p0_, _ = proj(np.array([[A[0], A[1], z_t]])); b_ = np.array([A[0] - C[0], A[1] - C[1]]); b_ /= max(np.linalg.norm(b_), 1e-9)
            p1_, _ = proj(np.array([[A[0] - b_[1], A[1] + b_[0], z_t]])); mpp_ = 1.0 / max(float(np.linalg.norm(p1_ - p0_)), 1e-9)      # m je Maskenpixel (dort wird gemessen)
            dd_ = np.asarray(D["d"], float)[:2]; dd_ = dd_ / max(np.linalg.norm(dd_), 1e-9); cphi = abs(float(b_ @ dd_)); sphi = math.sqrt(max(0.0, 1 - cphi * cphi))
            pf_mess.append(dict(foto=nr, hz=hz, elev=math.degrees(math.atan2(z_t - C[2], math.hypot(C[0] - A[0], C[1] - A[1]))), mpp=mpp_, stuetz=cphi + sphi))
    if os.environ.get("DACHFLAECHE_DIAG"):
        for nm, az, hz in mess:
            zz = sorted(hz); print(f"  {nm[-24:]:24s} az {az:6.0f} z {zz[0]:.1f}..{zz[-1]:.1f} n {len(zz):3d} | " + " ".join(f"{z:.0f}:{hz[z]:.2f}" for z in zz[::10]))
    E = dict(z_traufe=round(z_t, 2), fotos_gemessen=len(mess), achse=[round(float(A[0]), 3), round(float(A[1]), 3)],
             quelle="tools/dachflaeche_aus_umriss.py: Himmelskante der kalibrierten Fotos an der Dachachse gegen gerenderte Profil-Hypothesen (Analyse durch Synthese)")
    fu = []
    for nm, az, hz in mess:
        h = np.array([hz.get(round(float(z), 2), np.nan) for z in zs]); f = fuss_finden(zs, h)
        if f: fu.append((nm, f))
    E["fotos_mit_fuss"] = len(fu)
    if len(fu) < MIN_FOTOS:
        E.update(gueltig=False, grund=f"Fuss des Aufsatzes nur in {len(fu)} Fotos")
    else:
        z_f = float(np.median([f[1][0] for f in fu])); E.update(z_fuss=round(z_f, 2), z_fuss_streuung=round(float(np.median([abs(f[1][0] - z_f) for f in fu])), 2))
        pr = [p for p in (SF.get("profil") or []) if len(p) > 6]; pf_ = min(pr, key=lambda p: abs(p[0] - z_f)) if pr else None
        if pf_ is not None and abs(pf_[0] - z_f) <= 0.3: fuss = (A, float(pf_[6]), float(pf_[5]) if pf_[4] == "eckig" else None); fq = f"spitze_foto-Profil z {pf_[0]} ({pf_[4]}" + (")" if pf_[4] == "eckig" else ", ANNAHME Quadrat parallel zur Traufe)")
        else: fuss = (A, float(np.median([hz.get(round(z_f, 2), np.nan) for _, _, hz in mess if round(z_f, 2) in hz])) / 1.2, None); fq = "Median der sichtbaren Halbbreite / 1,2 (ANNAHME Quadrat parallel zur Traufe)"
        z_fs = np.round(np.arange(z_f - 1.5, z_f + 0.51, 0.25), 2); E["z_fuss_knick"] = E.pop("z_fuss"); E["z_fuss_knick_streuung"] = E.pop("z_fuss_streuung")
        import bauteile as BT
        P2, _, _ = BT.traufe_einbauen([list(p) for p in D["scheiben"]], D); rg = next((p for p in P2 if len(p) > 6 and p[6] == "traufe_foto"), None) or P2[0]
        o_, d_, n_ = np.array(D["o"], float), np.array(D["d"], float), np.array(D["n"], float); eave = (o_, d_, n_, rg[1], rg[2], rg[3], rg[4]); wh = D["wand_halb"]
        zu = min([E_.get("z_wand_bau", E_["z_wand"]) for E_ in (TF.get("seiten") or {}).values() if E_.get("gueltig")] or [z_t - 0.9])
        Rk = lambda ul, uh, vl, vh, z0_, z1_: np.array([[*(o_ + u * d_ + v * n_), z] for u in (ul, uh) for v in (vl, vh) for z in (z0_, z1_)])
        unterbau = [Rk(rg[1], rg[2], rg[3], rg[4], zu, z_t), Rk(-wh[0], wh[0], -wh[1], wh[1], 0.0, zu)]
        E.update(fuss=dict(halb=round(fuss[1], 3), theta=fuss[2], quelle=fq), traufring=[round(float(x), 3) for x in rg[:5]])
        je = []; sicht = {}; ff_ = []
        for nm, pf, c, s, hz in bilder:
            mk_ = DA.himmel_laden(dict(name=nm, W0=int(c["bild"][0]) if c.get("bild") else int(round(c["cx"] * 2)), H0=int(c["bild"][1]) if c.get("bild") else int(round(c["cy"] * 2)), foto=pf), cache, nur_cache=True)[0]
            pj_ = projektor(c, s); C0_ = FO.projektion(np.array([[A[0], A[1], 0.0]]), c)[2]
            ff_.append((nm, mk_, pj_, C0_, hz))
        # 30.11.2026 (Befund LZ1): foto_form je Foto parallel (je_foto_parallel, bitgleich), Masken oben seriell geladen
        rr_ = je_foto_parallel(foto_form, [mit_kw(mk_, pj_, A, zs, C0_, eave, fuss, z_t, z_fs, unterbau, cs=C_GROB, hz=hz) for nm, mk_, pj_, C0_, hz in ff_])
        for (nm, mk_, pj_, C0_, hz), r_ in zip(ff_, rr_):
            if r_ is None: continue
            cb, zb, fe, nz = r_; je.append(dict(foto=nm, c=cb, z_fuss=zb, fehler=round(fe[(zb, cb)], 3), fehler_gerade=round(min([v for (z_, c_), v in fe.items() if c_ == 0.0] or [float("nan")]), 3), hoehen=nz))
            sicht[nm] = (mk_, pj_, C0_, hz)
        n_max = int(round((max(z_fs) + 0.8 - z_t - 0.3) / SCHRITT)) + 1
        E.update(auswerten(je, n_max)); E["je_foto"] = je
        # 25.11.2026 DACHPROFIL ALS FOLGE GERADER SEGMENTE (Kette 1122zd, Turmdach zerstueckelt): auch wenn die Familie uneins ist (ein Knick spaltet die c-Stimmen)
        if not a.ohne_segmente and len(je) >= MIN_FOTOS:
            z_f_seg = float(E.get("z_fuss") or np.median([j["z_fuss"] for j in je]))
            if not a.fuss_familie:      # 29.11.2026: Fuss gemeinsam mit dem Knick messen (fuss_segmente_foto), nicht aus der knickfreien Familie uebernehmen
                fj = []; jf = [j for j in je if j["foto"] in sicht and j["hoehen"] >= GUT_DECKUNG * n_max]; t_fs = __import__("time").time()
                rs_ = fuss_segmente_alle([(sicht[j["foto"]][0], sicht[j["foto"]][1], A, sicht[j["foto"]][2], eave, fuss, z_t, z_fs, unterbau, sicht[j["foto"]][3]) for j in jf])
                for j, r_ in zip(jf, rs_):
                    if r_ is None: continue
                    r_.update(foto=j["foto"], gut=bool(min(r_["fehler"].values()) <= GUT_FEHLER)); fj.append(r_)
                print(f"  Fusssuche {len(jf)} Fotos in {__import__('time').time() - t_fs:.0f} s")
                FK = fuss_konsens(fj, z_f_seg); FK["je_foto"] = fj; FK["quelle"] = "dachflaeche_aus_umriss.fuss_segmente_foto: Fusshoehe und Knick gemeinsam je Foto (Gitter z_fs), Konsens Median"
                import schwellen_beleg as SB
                FK["schwellen_herleitung"] = [SB.herleitung_eintrag("FUSS_PROBE_M", SEG_PROBE * (z_f_seg - z_t), f"SEG_PROBE {SEG_PROBE} x Dachhoehe {z_f_seg - z_t:.2f} m (wie die Knick-Bestimmtheit), "
                                                                    f"aufgerundet auf Gitterschritte {float(z_fs[1] - z_fs[0]):.2f} m; Talmindesttiefe SEG_BESTIMMT_M {SEG_BESTIMMT_M} m", None),
                                              SB.herleitung_eintrag("FUSS_GITTER", [float(min(z_fs)), float(max(z_fs))], "dasselbe Gitter z_fs wie foto_form (Knick der Halbbreite -1,5 .. +0,5 m), Vergleich bis max + 0,8 m", None)]
                E["fuss_segmente"] = FK
                print(f"FUSS MIT KNICK: " + (f"z {FK['z_fuss']} (Streuung {FK['streuung']}, {FK['fotos']} Fotos, {FK['ausreisser']} Ausreisser, {FK['unbestimmt']} unbestimmt) statt Familie {FK['z_fuss_familie']}"
                                             if FK["gueltig"] else FK["grund"]))
                if FK["gueltig"]: z_f_seg = float(FK["z_fuss"]); E.update(z_fuss_familie=E.get("z_fuss"), z_fuss=z_f_seg)
            E["segmente"] = segmente_block(je, sicht, A, eave, fuss, z_t, z_f_seg, unterbau, n_max)
            SG = E["segmente"]
            print(f"SEGMENTE: " + (f"{SG['form']} - Knoten (t, z) {SG['knoten']}, Neigung je Segment {SG['neigung_grad']} Grad, Stimmen {SG['stimmen']} aus {SG['fotos_gut']} guten Fotos, "
                                   f"je Knick {[(q['z'], q['fotos'], q['streuung_z']) for q in SG['je_knoten']]} (z, Fotos, Streuung m), Restfehler {SG['fehler_median']} m"
                                   + (f"; verworfen {SG['verworfen']}" if SG.get("verworfen") else "") if SG.get("gueltig") else f"UNGUELTIG {SG.get('grund')}"))
            if SG.get("gueltig") and not E.get("gueltig") and SG.get("k", 1) > 1:
                E.update(gueltig=True, grund_familie=E.get("grund"), grund=None, z_fuss=SG["z_fuss"]); E.setdefault("familie", "segmente"); E.setdefault("c", 0.0)
        # 28.11.2026 PROFILFORM eben/gekruemmt aus dem Silhouettenteil OBERHALB des Traufschattens (die c-Familie oben mischt den Traufschatten ein: von unten zeigt
        # die Achsenzeile bis z_t + r_ecke tan(Hoehenwinkel) die Traufkante -> scheinbar flache Traufe = 'geschweift'). Eben + Konsens -> Familie 'gerade' (Ebenen),
        # gekruemmt -> c-Familie bleibt; unbestimmt -> nichts geaendert (Fallback wie bisher), gemeldet.
        r_ecke = max(float(np.linalg.norm(o_ + u * d_ + v * n_ - A)) for u in (rg[1], rg[2]) for v in (rg[3], rg[4]))
        PF = profil_form(pf_mess, z_t, r_ecke, float(E.get("z_fuss") or E.get("z_fuss_knick") or z_f)); E["profil_form"] = {k: v for k, v in PF.items() if k != "je_foto"}
        E["profil_form"]["je_foto"] = PF["je_foto"][:400]; E["profil_form"]["r_ecke"] = round(r_ecke, 3)
        if PF["form"] == "eben":
            if E.get("familie") != "gerade" or not E.get("gueltig"):
                E.update(familie_c=E.get("familie"), grund_c=E.get("grund"), familie="gerade", c_gebaut_grund=f"Profilform eben aus {PF['fotos']} Fotos (Pfeil {PF['pfeil_median']} m < Toleranz {PF['tol_median']} m)")
            if E.get("z_fuss") is None: E["z_fuss"] = E.get("z_fuss_knick")
            E.update(gueltig=True, grund=None)
        print(f"PROFILFORM {PF['form']} {PF.get('kruemmung') or ''}: {PF['fotos']} Fotos ueber dem Traufschatten, Stimmen {PF.get('stimmen')}, Pfeil {PF.get('pfeil_median')} m "
              f"(Toleranz {PF.get('tol_median')} m, RMS Gerade {PF.get('rms_gerade_median')} m), Neigung {PF.get('neigung_grad_median')} Grad, Ebene {PF.get('ebene')}; {PF.get('grund') or ''}")
        if PF["form"] == "gekruemmt" and E.get("familie") == "gerade": E["hinweis_profil"] = f"Profilform {PF['kruemmung']} ({PF['stimmen']}), c-Familie sagt gerade - c-Familie gebaut"
        if E.get("gueltig") and not a.ohne_dom1: E.update(veto_block(D, obj, eave, fuss, z_t, E))
    print(f"{len(mess)} Fotos mit Silhouette; Fuss in {E.get('fotos_mit_fuss')} (z {E.get('z_fuss')}, Streuung {E.get('z_fuss_streuung')}, {E.get('fuss')}); "
          + (f"FAMILIE {E['familie']} (c {E['c']}, Konsens {E['konsens']}, Restfehler {E['fehler_median']} m, gerade waere {E['fehler_gerade_median']} m), gute Fotos {E['fotos_gut']} {E['stimmen_gut']}" if E.get("gueltig") else f"UNGUELTIG: {E.get('grund')} {E.get('stimmen_gut', '')}"))
    for j in E.get("je_foto", [])[:80] if os.environ.get("DACHFLAECHE_DIAG") else []: print(f"   {j['foto'][-24:]:24s} c {j['c']:+.2f} zf {j['z_fuss']} Fehler {j['fehler']:.2f} (gerade {j['fehler_gerade']:.2f}) n {j['hoehen']}")
    try: bild(a.bild or os.path.join(Au, "dachflaeche_umriss.jpg"), bilder, A, E)
    except Exception as ex: print("Bild fehlgeschlagen:", ex)
    if not a.nur_messen: D["flaeche_foto"] = E; json.dump(D, open(a.aus or pp, "w"), indent=1); print("->", a.aus or pp, "(Block flaeche_foto)")
    return 0 if E.get("gueltig") else 4


def veto_block(D, obj, eave, fuss, z_t, E, hoehe=None):
    """DOM1-Isolinien zwischen Traufe und Fuss (+0,5 m) fuer bauteile.flaeche_aus_foto + Bericht, wie weit die gebaute Fotoflaeche draussen steht.
    -> dict(dom1_veto=...) bzw. {} ohne Rahmen/Laser."""
    if hoehe is None:
        from dach_profil_wolke import laser_im_rahmen
        hoehe = laser_im_rahmen(obj, klippe=3.0)
    if hoehe is None: return dict(dom1_veto=dict(aktiv=False, grund="kein Rahmen/Laser"))
    z_f = float(E["z_fuss"]); zs = np.round(np.arange(z_t, z_f + 0.5 + 1e-9, VETO_RASTER), 2)
    try: iso = laser_isolinien(D, hoehe, zs)
    except Exception as ex: return dict(dom1_veto=dict(aktiv=False, grund=f"Laser nicht lesbar: {ex}"))
    c_ = float(E.get("c", 0.0) or 0.0); SG = E.get("segmente") or {}                    # 28.11.2026: gemessenes c, nicht auf die Familie gerundet (wie bauteile.flaeche_aus_foto)
    if SG.get("gueltig") and SG.get("knoten"): rs = ringe_knoten(eave, fuss, [(t, z) for t, z in SG["knoten"][:-1]] + [(1.0, z_f)], dz=0.3)   # gebaut wird der Polygonzug (bauteile.flaeche_aus_foto)
    else: rs = ringe(eave, fuss, z_t, z_f, c_, n=max(12, int(math.ceil((z_f - z_t) / 0.3))))
    pts = wolke_fuer_dach(D, eave, z_t, z_f)
    _, ein_mehr, urt = ringe_veto_mehrheit(rs, D["o"], D["d"], D["n"], iso, pts)
    _, ein = ringe_dom1_veto(rs, D["o"], D["d"], D["n"], iso)
    ueber = [e["foto_m"] - e["laser_m"] for e in ein]
    V = dict(aktiv=True, tol_m=VETO_TOL, isolinien=[[z] + iso[z] for z in sorted(iso)], eingriffe=len(ein),
             groesster_ueberstand_m=round(max(ueber), 2) if ueber else 0.0, median_ueberstand_m=round(float(np.median(ueber)), 2) if ueber else 0.0,
             quelle="dach_profil_wolke.dom1_veto-Regeln (Klippe 3 m) auf die Ringe der gebauten Fotoflaeche; bauteile.flaeche_aus_foto setzt eine Seite nur auf die Isolinie, wenn die Wolke den Laser stuetzt",
             wolke=dict(pfad=D.get("wolke"), punkte=0 if pts is None else int(len(pts[0])), band_m=WOLKE_BAND, min_punkte=WOLKE_MIN_PUNKTE,
                        ringveto_je_seite={k: dict(urteil=u["urteil"], **u["kosten"]) for k, u in urt.items()}, ringveto_angewandt=len(ein_mehr)))
    sg_ = wolke_band_herleitung(*pts, flaeche_seiten(rs, D["o"], D["d"], D["n"])) if pts is not None else None
    V["schwellen_herleitung"] = [dict(name="WOLKE_BAND", wert=WOLKE_BAND, gemessen_sigma_m=None if sg_ is None else round(sg_, 3),
                                      daten_grenze_m=None if sg_ is None else round(max(WOLKE_BAND, 2 * sg_), 3), status="hergeleitet" if sg_ is not None else "annahme",
                                      quelle="tools/dachflaeche_aus_umriss.py:wolke_band_herleitung (1,4826 MAD der Wolke um die Fotoflaeche; gemeldet, Band bleibt WOLKE_BAND)")]
    if SG.get("gueltig") and SG.get("knoten"):                                      # Polygonzug: Veto der Knoten (knoten_dom1_veto, wie bauteile.flaeche_aus_foto)
        kf = [(0.0, z_t)] + [(float(t), float(z)) for t, z in SG["knoten"][1:-1]] + [(1.0, z_f)]
        kv, vi = knoten_dom1_veto(kf, eave, fuss, iso)
        if kv:
            wk = wolke_kosten(*(pts or (None, None, None)), flaeche_seiten(ringe_knoten(eave, fuss, kf, dz=0.1), D["o"], D["d"], D["n"]),
                              flaeche_seiten(ringe_knoten(eave, fuss, kv, dz=0.1), D["o"], D["d"], D["n"]))
            wu, wt = veto_mehrheit(wk, tol=float(vi.get("tol_m") or VETO_TOL)); vi["wolke"] = dict(urteil=wu, text=wt, **wk); print(f"DOM1-VETO WOLKE (Knoten): {wt} -> {wu}")
        V.update(quelle="dachflaeche_aus_umriss.knoten_dom1_veto: Polygonzug-Knoten gegen die Laser-Isolinien (gleiches t je Seite, Guard, Grenze aus Laserdaten); bauteile.flaeche_aus_foto baut diese Knoten nur mit Wolkenmehrheit",
                 knoten=vi)
        print(f"DOM1-VETO Polygonzug: " + (f"Knoten {vi['knoten_foto']} -> {kv} (Foto bis {vi['foto_minus_laser_max_m']} m draussen, Grenze {vi['tol_m']} m, neu minus Laser Median {vi['neu_minus_laser_median_m']} m)"
                                             if kv else f"nicht angewandt: {vi.get('grund')}"))
    print(f"DOM1-VETO Fotoflaeche: {len(ein)} Ringseiten mehr als {VETO_TOL} m ausserhalb der Laser-Isolinie (Median {V['median_ueberstand_m']} m, groesster {V['groesster_ueberstand_m']} m)"
          + (f" -> mit Wolkenmehrheit {len(ein_mehr)} umgeformt; je Seite " + "; ".join(f"{k} {u['text']} -> {u['urteil']}" for k, u in urt.items()) if ein else " -> Fotoflaeche passt zum Laser"))
    return dict(dom1_veto=V)


def bild(aus, bilder, A, E):
    """Pruefbild: bis 6 Fotos (Ausschnitt), gruen gemessene Halbbreiten, rot Traufe, blau Fuss des Aufsatzes, gelb gerade Verbindung Traufe->Fuss dieses Fotos."""
    import cv2, flaeche_ortho as FO
    je = {j["foto"]: j for j in E.get("je_foto", [])}; pick = [b for b in bilder if b[0] in je] or bilder
    pick = [pick[int(i)] for i in np.linspace(0, len(pick) - 1, min(6, len(pick)))] if pick else []; kach = []
    for nr, pf, c, s, hz in pick:
        im = cv2.imread(pf)
        if im is None: continue
        sb = im.shape[1] / (c["bild"][0] if c.get("bild") else c["cx"] * 2); P_ = lambda X: FO.projektion(np.atleast_2d(np.asarray(X, float)), c)[0][0] * sb
        C = FO.projektion(np.array([[A[0], A[1], 0.0]]), c)[2]; b = np.array([A[0] - C[0], A[1] - C[1], 0.0]); b /= np.linalg.norm(b); q = np.array([-b[1], b[0], 0.0])
        pts = []
        for z, h in list(hz.items())[::3]:
            for sg in (-1, 1): p = P_(np.array([A[0], A[1], z]) + sg * h * q); pts.append(p); cv2.circle(im, (int(p[0]), int(p[1])), max(2, im.shape[1] // 700), (0, 220, 0), -1)
        j = je.get(nr)
        for zz, col in ((E.get("z_traufe"), (0, 0, 255)), (E.get("z_fuss"), (255, 0, 0))):
            if zz is None: continue
            hh = hz.get(min(hz, key=lambda z_: abs(z_ - zz)), 3.0)
            l_ = P_(np.array([A[0], A[1], zz]) - hh * q); r_ = P_(np.array([A[0], A[1], zz]) + hh * q); cv2.line(im, tuple(int(v) for v in l_), tuple(int(v) for v in r_), col, max(2, im.shape[1] // 600))
        if not pts: continue
        P = np.array(pts); r = int(0.15 * np.ptp(P[:, 1]) + 40); x0, y0 = np.maximum(P.min(0) - r, 0).astype(int); x1, y1 = (P.max(0) + r).astype(int); k = im[y0:y1, x0:x1]
        if k.size == 0: continue
        k = cv2.resize(k, (max(1, int(k.shape[1] * 420 / k.shape[0])), 420)); cv2.putText(k, f"{nr[-16:]} {j['familie'] + ' c' + str(j['c']) + ' f' + str(j['fehler']) if j else ''}", (4, 16), 0, 0.45, (255, 0, 255), 1); kach.append(k)
    if kach: cv2.imwrite(aus, np.hstack(kach), [cv2.IMWRITE_JPEG_QUALITY, 85]); print("Bild:", aus)


if __name__ == "__main__": sys.exit(main())
