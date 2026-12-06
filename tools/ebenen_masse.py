#!/usr/bin/env python3
"""ebenen_masse.py - MASSE eines Vorbaus aus den dichten triangulierten Fotokanten seiner Ebene (21.11.2026, Kettenstufe 'bauplan', Schritt 2 der Schleife).

Nutzer 21.11.: "So wenig allgemeine Bauteile wie moeglich. Untersuche, wie weit du aus Kanten triangulieren kannst, und was nicht moeglich ist, wird aus allgemeinen
Bauteilen gebaut ... durch das Kantenerkennen muessen wir umso genauer werden mit Massen." Untersuchung Erker Schwabentor (Logbuch 21.11.): waagrechte Kanten, Breite,
Ausladung, Konsolenzahl und Strebenneigung gehen; Pfosten nur als Lage; Dachflaeche nicht.
Eingang: <ebenen>/ebenen.json (tools/ebenen_bauplan.py, Ebenen der Art 'vorbau') + audit/vorbauten_auto.json (Grobband aus dem Sweep als SUCHFENSTER).
Je Vorbau (alles aus Kantenpunkten, keine Stueckzahl vorgegeben):
  front       haeufigste Tiefe der Kantenpunkte vor der Wand (Histogramm 5 cm) -> Ausladung = Median der Punkte +-0,2 m um die Spitze.
  kasten      waagrechte Kantenlinien in Fronttiefe (z-Histogramm 2 cm), die mindestens halb so lang belegt sind wie die laengste Linie, im Grobband +-0,5 m: unterste = Unterkante, oberste = Oberkante (Holm);
              Breite = belegter u-Bereich der Unterkante.
  konsolen    kurze Kantenstuecke (0,15-0,9 m) in Fronttiefe auf der naechsten Linie bis 0,5 m UNTER der Unterkante: Zahl, Lage, Unterkante.
  streben     Kantenpunkte unter den Konsolen zwischen Wand und Front: Fusspunkt z = 5. Perzentil der Punkte ZWISCHEN Wand und Front (0,12 m .. Ausladung - 0,2 m) -> Strebe vom Wandfuss zur Konsole (gerade = ANNAHME).
  pfosten     senkrechte Kantenhaufen in Fronttiefe ueber der Oberkante (u-Histogramm 2 cm, Haufen < 0,5 m zusammen): Lage; Breite nur bei zwei belegten Flanken, sonst None.
TAUSCHTEST (25.11.2026, tools/tauschtest.py): Ausladung zusaetzlich mit Schwelle -/+ 0,2 m und aus zwei Fotohaelften -> Block 'tauschtest' je Vorbau (rot = Mass haengt an
              der eigenen Schwelle, Muster Median-ueber-Schwelle; das Tauschtest-Tor der Kette liest den Block, fehlt er = NICHT GEMESSEN).
HOLZ (25.11.2026, tools/holz_tiefe.py): Pfosten-Breite/-Tiefe und Mitte aus der Silhouette in allen Fotos (Block 'holz_tiefe'), Streben-Neigung/-Fuss/-Dicke aus dem
              Median-Seitenbild quer zur Wand ('streben'.'foto'); Kopfband-Paar: Fuesse/Kopf aus den Kantenpunkten des inneren Bruestungsfelds (kopfband_kanten) statt Haufenbreite.
Schreibt je Gruppe 'kanten_mass' in audit/vorbauten_auto.json (bauteile.vorbauten_aus_json baut daraus) und audit/ebenen_masse.json. rc 0 / rc 3 = kein Vorbau mit Kantenmass.
"""
import sys, os, json, argparse, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tauschtest as TT

VORN_SCHWELLE = 0.4      # m vor der Wand: Punkte dahinter gehoeren nicht zur Front (24.11.2026: Wandpunkte am Bandrand w ~ 0,45 nur aus der Wandebene) - nur FALLBACK (ANNAHME): vorn_schwelle() aus Sweep-Band + Wandschicht (25.11.)
KONSOLE_MIN_FOTOS = 3    # Konsole im Abstands-Konflikt bleibt nur mit Kanten aus >= 3 verschiedenen Fotos (CLAUDE.md 'Formfamilie aus >= 3 Fotos'; Klasse A)
KONSOLE_SIGMA = 3.0      # Ausreisser = ausserhalb Median -/+ 3 x robuste Streuung (1,4826 x MAD) - Definitionsgroesse (Klasse A)
KONSOLE_B = (0.15, 0.9)  # m: Breite eines Konsolen-Stuecks auf der Konsolenlinie (bisher fest im Konsolenfilter; jetzt auch Kriterium 'Konsolenreihe statt Kastenlinie')


def konsolenreihe(st, b=KONSOLE_B):
    """01.12.2026 (Lauf 1201a: 'keine Konsolen', punkte_zwischen nicht gemessen): die Konsolenlinie z 10,49 war 4,30 m belegt (7 Stuecke 0,4..1,35 m) und
    zaehlte mit 4,30 >= 0,5 x 8,40 als 'durchgehende' Kastenlinie -> Kastenunterkante 10,49 statt 10,73, Konsolensuche darunter leer. Eine Linie, deren Belegung
    mehrheitlich aus Stuecken in Konsolenbreite besteht (>= 2 Stuecke), ist eine Reihe von Einzelteilen, keine Kastenkante. st = [[u0, u1], ...].
    06.12.2026 TOR96 (Lauf main1206b: Scharfwahl -> dichtere Kanten, zwei Konsolen mit Pfostenfuss zu 1,40/1,25 m verschmolzen, Reihe galt als Kastenkante, 'keine
    Konsolen'): ein Stueck, das breiter als eine Konsole, aber schmaler als der Mittenabstand der schmalen Stuecke ist, traegt hoechstens EIN Einzelteil (Platzregel
    wie stuecke_teilen) und zaehlt zur Reihe. Abstand nur aus >= 3 schmalen Stuecken; Kastenkanten (4,85 / 8,40 m) liegen weit darueber. OHNE_KONSOLEN_ABSTAND=1 = alter Weg."""
    L = [s_[1] - s_[0] for s_ in st]
    sm = sorted(0.5 * (float(s_[0]) + float(s_[1])) for s_ in st if float(s_[1]) - float(s_[0]) <= b[1])
    ab = float(np.median(np.diff(sm))) if len(sm) >= 3 and os.environ.get("OHNE_KONSOLEN_ABSTAND") != "1" else 0.0
    k = [x for x in L if b[0] <= x <= b[1] or b[1] < x < ab]
    return len(k) >= 2 and sum(k) > 0.5 * sum(L)
from scipy import ndimage as ndi
from scipy.signal import find_peaks


def konsolen_konsistenz(roh, kern, u, ref=None, zelle=0.05):
    """KONSOLEN-KONSISTENZ (25.11.2026, Lauf 1122zf: 7 statt 6 Konsolen, zwei nur 0,48 m auseinander (u -0,90 / -0,42); drei Fotos 113608/113206/113130 zeigen
    an u -0,90 KEINE Konsole, nur die Bodenkante. Das Stueck -0,97..-0,82 hatte 19 Punkte aus 3 Fotos in Tiefe 1,45 (Konsolenfronten 1,23, 310-780 Punkte aus
    14-20 Fotos) und bestand nur die Breitenpruefung 0,15-0,9 m.)
    roh = Kantenstuecke [(a, b)] (Stuetzpunkte), kern = dieselben Stuecke nach kern_breite [(a, b)], u = u der Linienpunkte, ref = Referenzfoto je Punkt (oder None).
    Regeln, alle Schwellen aus den Daten:
      Abstand   typischer Abstand = Median der Nachbarabstaende; KONFLIKT = Nachbarpaar naeher als Median - KONSOLE_SIGMA x robuste Streuung (min. 1 Rasterzelle).
      Beleg     je Stueck Zahl VERSCHIEDENER Fotos mit Kantenpunkten (ohne ref: Punktzahl); schwach = unter max(KONSOLE_MIN_FOTOS, schwaechste - KONSOLE_SIGMA x Streuung)
                der konfliktfreien Stuecke (Streuung min. 1 Foto bzw. 1 Punkt; 'schwaechste' statt Median: 1122zf Median 17,5 - 3 Sigma = 13,05 laege knapp unter der echten 14).
      Konflikt  schwaches Stueck faellt weg (Ausreisser ohne Mehrfoto-Beleg); beide belegt und Mitten naeher als die Median-Konsolenbreite = Doppeltreffer ->
                zu EINEM Stueck vereinigt; beide belegt und getrennt = echte unregelmaessige Konsole, bleibt.
    Guard: < 4 Stuecke (keine Abstandsstatistik) oder Ergebnis < 2 -> Eingang unveraendert (Fallback, 'annahme' im Bericht). -> (kern_neu, bericht)."""
    n = len(kern); ber = dict(eingang=n, regel="tools/ebenen_masse.py:konsolen_konsistenz")
    if n < 4:
        ber.update(ergebnis=n, annahme="< 4 Konsolen-Stuecke - keine Abstandsstatistik, Eingang unveraendert"); return [list(k_) for k_ in kern], ber
    u = np.asarray(u, float); ref = None if ref is None else np.asarray(ref)
    def beleg(a, b):
        m = (u >= a) & (u <= b)
        if ref is not None:
            r = ref[m]; r = r[r >= 0]; return int(len(set(r.tolist()))), int(m.sum())
        return None, int(m.sum())
    B = [beleg(a, b) for a, b in roh]; fotos_da = ref is not None and all(f_ is not None for f_, _ in B)
    st = np.array([f_ if fotos_da else p_ for f_, p_ in B], float); c = np.array([0.5 * (a + b) for a, b in kern]); o_ = np.argsort(c)
    kern = [list(kern[i]) for i in o_]; st = st[o_]; c = c[o_]; roh = [roh[i] for i in o_]; B = [B[i] for i in o_]
    def rob(x, boden):
        x = np.asarray(x, float); md = float(np.median(x)); return md, max(1.4826 * float(np.median(np.abs(x - md))), boden)
    dd = np.diff(c); d_med, d_s = rob(dd, zelle); d_min = d_med - KONSOLE_SIGMA * d_s
    konf = [i for i in range(len(dd)) if dd[i] < d_min]; in_k = set(konf) | {i + 1 for i in konf}
    frei = [i for i in range(n) if i not in in_k] or list(range(n)); s_med, s_s = rob(st[frei], 1.0)
    s_min = max(KONSOLE_MIN_FOTOS if fotos_da else 0, float(np.min(st[frei])) - KONSOLE_SIGMA * s_s); schwach = st < s_min
    b_med = float(np.median([b_ - a_ for a_, b_ in kern]))
    weg = set(); verein = []
    for i in konf:
        j = i + 1
        if i in weg or j in weg or any(j_ == i for _, j_ in verein): continue        # Kettenpaar (i im Paar davor schon aufgegangen) bleibt beim ersten Paar
        if schwach[i] or schwach[j]:
            for k_ in (i, j):
                if schwach[k_] and k_ in in_k: weg.add(k_)
        elif c[j] - c[i] < b_med: verein.append((i, j))
    neu = []; zus = {j: i for i, j in verein}
    for k_ in range(n):
        if k_ in weg or k_ in zus: continue
        a_, b_ = kern[k_]
        for i, j in verein:
            if i == k_: a_, b_ = min(a_, kern[j][0]), max(b_, kern[j][1])
        neu.append([round(float(a_), 3), round(float(b_), 3)])
    ber.update(abstand_median=round(d_med, 3), abstand_streuung=round(d_s, 3), abstand_min=round(d_min, 3), beleg_art="Fotos" if fotos_da else "Punkte (kein ref)",
               beleg_min=round(float(s_min), 2), beleg_median=round(s_med, 2), beleg_schwaechste=round(float(np.min(st[frei])), 2), beleg_streuung=round(s_s, 2),
               stuecke=[dict(lage=[round(float(a_), 3), round(float(b_), 3)], fotos=B[k_][0], punkte=B[k_][1], konflikt=k_ in in_k, schwach=bool(schwach[k_]),
                             status="weg (Abstands-Ausreisser ohne Mehrfoto-Beleg)" if k_ in weg else ("vereinigt (Doppeltreffer)" if k_ in zus or any(i == k_ for i, _ in verein) else "bleibt"))
                        for k_, (a_, b_) in enumerate(kern)])
    if len(neu) < 2:
        ber.update(ergebnis=n, annahme="nach Konsistenz < 2 Konsolen - Eingang unveraendert (Guard)"); return kern, ber
    ber["ergebnis"] = len(neu); return neu, ber


def stuecke(u, lo, hi, zelle=0.05, min_p=5):
    h, e = np.histogram(u, bins=np.arange(lo, hi + zelle, zelle)); L, _ = ndi.label(ndi.binary_closing(h >= min_p, np.ones(3)))
    return [(float(e[s[0].start]), float(e[s[0].stop]), int(h[s[0]].sum())) for s in ndi.find_objects(L)]


def stuecke_schmal(u, lo, hi, zelle=0.025, rel=0.35, min_p=3):
    """25.11.2026 (Galerie 1122, Kamerawahl je Zone: 3,7 x dichtere Kanten -> Konsolen 0,40-0,70 statt 0,25-0,35 m breit, zwei Konsolen zu EINEM 0,70-m-Klotz verschmolzen):
    'stuecke' nimmt jede 5-cm-Zelle mit >= 5 Punkten - bei dichten Kanten reichen die Streupunkte neben der Flanke dafuer, die Breite waechst mit der Punktdichte.
    Hier dichteunabhaengig: je zusammenhaengendem Haufen (2,5 cm, >= min_p) nur Zellen >= rel x Haufenmaximum (Kernbreite), getrennt an Taelern. -> [(a, b, punkte)]."""
    h, e = np.histogram(u, bins=np.arange(lo, hi + zelle, zelle)); hs = np.convolve(h, [1, 2, 1], "same") / 4.0; L, _ = ndi.label(hs >= min_p); out = []
    for sl in ndi.find_objects(L):
        s_ = sl[0]; t = max(min_p, rel * float(hs[s_].max())); K_, _ = ndi.label(hs[s_] >= t)
        for sk in ndi.find_objects(K_):
            a_, b_ = s_.start + sk[0].start, s_.start + sk[0].stop; out.append((float(e[a_]), float(e[b_]), int(h[a_:b_].sum())))
    return out


def stuecke_teilen(st, u, b=KONSOLE_B):
    """01.12.2026 (1201a: Konsolenlinie z 10,49 Stueck u -0,62..0,73 = 1,35 m - Konsole u ~-0,45 und Pfostenfuss/Kopfband verschmolzen, Foto 113130 zeigt 6 Konsolen,
    Kette 5): ein Stueck breiter als die Konsolenbreite wird an den Taelern seiner Kerne geteilt (stuecke_schmal, dichteunabhaengig); schmale Stuecke bleiben.
    Platz im Stueck: hoechstens 1 + Breite / Abstand der schmalen Stuecke (Median der Mittenabstaende) Konsolen - davon die punktstaerksten Kerne
    (1201a: Kerne -0,58..-0,31 / 0,06..0,21 / 0,41..0,73 aus 32 / 2 / 4 Fotos, Abstand 1,56 -> 1 Konsole: die mittlere Konsole u -0,45, der Rest = Pfostenfuss/Kopfband)."""
    sm = sorted(0.5 * (float(s_[0]) + float(s_[1])) for s_ in st if float(s_[1]) - float(s_[0]) <= b[1]); ab = float(np.median(np.diff(sm))) if len(sm) >= 3 else None
    out = []
    for s_ in st:
        a_, b_ = float(s_[0]), float(s_[1])
        if b_ - a_ <= b[1]: out.append([a_, b_]); continue
        t_ = stuecke_schmal(u[(u >= a_) & (u <= b_)], a_, b_)
        if len(t_) < 2: out.append([a_, b_]); continue
        if ab: t_ = sorted(t_, key=lambda x_: -x_[2])[:1 + int((b_ - a_) / ab)]
        out.extend([x_, y_] for x_, y_, _ in sorted(t_))
    return out


def kern_breite(u, a, b, zelle=0.025, rel=0.35, min_n=150):
    """Kernbreite eines Kantenstuecks a..b (25.11.2026): Zellen (2,5 cm, geglaettet) >= rel x Maximum; zwei Gipfel = zwei Flanken -> Gipfelabstand, sonst aeusserste Zellen. Bei dichten Kanten (Kamerawahl je Zone)
    zaehlte 'stuecke' die Streupunkte neben den Flanken mit (Konsolen 0,40-0,70 statt 0,25-0,35 m). Bei duenner Linie (< min_n Punkte) bleibt a..b (Kern unterschaetzt dort)."""
    m = (u >= a - zelle) & (u <= b + zelle)
    if m.sum() < min_n: return (a, b)
    h, e = np.histogram(u[m], bins=np.arange(a - zelle, b + 2 * zelle, zelle)); hs = np.convolve(h, [1, 2, 1], "same") / 4.0; i = np.flatnonzero(hs >= rel * hs.max())
    c_ = 0.5 * (e[:-1] + e[1:]); mx = [j for j in i if hs[j] >= hs[max(j - 1, 0)] and hs[j] >= hs[min(j + 1, len(hs) - 1)]]
    if len(mx) >= 2 and c_[mx[-1]] - c_[mx[0]] >= 0.08: a2, b2 = float(c_[mx[0]]), float(c_[mx[-1]])     # zwei Flanken: Abstand der Flankengipfel = Holzbreite
    else: a2, b2 = float(e[i[0]]), float(e[i[-1] + 1])
    return (round(max(a, a2), 3), round(min(b, b2), 3)) if b2 - a2 >= 0.08 else (a, b)


def boden_verdeckt(Cuwz, u, z, w, K, aus, rand=0.03, kante=0.15):
    """25.11.2026 SELBSTVERDECKUNG (Galerie 1122: 1398 Scheinpunkte im offenen Bruestungsfeld, fast alle aus zwei Steilblicken von unten): ein Foto unter dem Galerieboden sieht
    das Feld ueber dem Boden nicht - der Strahl Kamera -> Punkt kreuzt die Bodenebene z_unten INNERHALB des Kastens (0 < w < Ausladung, u0 < u < u1). Solche Punkte sind
    falsch zugeordnete Kanten des Bodens/der Konsolen. Strahlen, die die Bodenvorderkante nur streifen (bis 'kante' m davor), zaehlen mit: dort liegt die Schwellenkante
    selbst auf dem Strahl, ein Steilblick verschiebt sie in der Tiefe entlang des fast senkrechten Strahls nach oben (Probe 1122: Feldpunkte w 1,09 z 11,3 aus Kamera
    w 3,4 z 1,7 kreuzen den Boden bei w 1,23 = Vorderkante). Cuwz: (N, 3) Kamerazentrum je Punkt (u, w, z). -> Maske 'verdeckt'."""
    zb = K["z_unten"]; uc, wc, zc = Cuwz[:, 0], Cuwz[:, 1], Cuwz[:, 2]; ob = (z > zb + rand) & (zc < zb - rand)
    t = np.where(ob, (zb - zc) / np.maximum(z - zc, 1e-6), 0.0); wx = wc + t * (w - wc); ux = uc + t * (u - uc)
    return ob & (wx > rand) & (wx < aus + kante) & (ux > K["u0"]) & (ux < K["u1"])


def laeufe(c, t, luecke=3, min_lauf=3):
    """Laeufe von Zellen mit c >= t (Luecken bis 'luecke' Zellen ueberbrueckt), nur Laeufe mit >= min_lauf belegten Zellen: [(i0, i1 inkl.)]."""
    r, a, b, n, gap = [], None, None, 0, 0
    for i, v in enumerate(c):
        if v >= t:
            if a is None: a, n = i, 0
            b, n, gap = i, n + 1, 0
        elif a is not None:
            gap += 1
            if gap > luecke:
                if n >= min_lauf: r.append((a, b))
                a, gap = None, 0
    if a is not None and n >= min_lauf: r.append((a, b))
    return r


def kopfband_kanten(u, z, pm, fz0, fz1, zelle=0.05, luecke=3, rand=0.15):
    """KOPFBAND-PAAR um einen Pfosten aus den Front-Kantenpunkten des Bruestungsfelds (25.11.2026, Befund Galerie-Kamera-Agent: A-Form 2,3 m breit = Haufenbreite in
    10-cm-Zellen inkl. Schwellen-/Holmkanten und Konsolenoberkanten; Fotos 113604/113130 und 16 frontale Fotos (Median-Kantenbild): Fuesse ~0,4 m beidseits).
    Nur das INNERE Feld (Schwellen-/Holmkanten liegen oben/unten waagrecht, nicht dazwischen): 5-cm-Zellen >= max(2, 15 % Spitze), zusammenhaengend um den Pfosten
    (Luecken <= 'luecke' Zellen) -> Fusslagen = Enden. Neigung je Seite: Gerade u(z) durch die Punkte zwischen Fuss und Pfosten (Fotokanten des schraegen Holzes),
    Kopf = Hoehe, in der sie den Pfosten erreicht; ohne belastbare Gerade Kopf am Holm (ANNAHME im Beleg). -> Liste je Seite oder None."""
    h_ = fz1 - fz0
    if h_ < 0.3 or len(u) < 20: return None
    mi = (z > fz0 + 0.25 * h_) & (z < fz1 - 0.1 * h_); ed = np.arange(pm - 1.5, pm + 1.5 + 1e-6, zelle); c, _ = np.histogram(u[mi], bins=ed)
    if c.max() < 3: return None
    occ = c >= max(2, 0.15 * c.max()); i0 = int((pm - ed[0]) / zelle)
    near = [i for i in range(max(0, i0 - 3), min(len(c), i0 + 4)) if occ[i]]
    if not near: return None
    a_ = b_ = min(near, key=lambda i: abs(i - i0)); gap = 0
    for i in range(a_ - 1, -1, -1):
        if occ[i]: a_, gap = i, 0
        else:
            gap += 1
            if gap > luecke: break
    gap = 0
    for i in range(b_ + 1, len(c)):
        if occ[i]: b_, gap = i, 0
        else:
            gap += 1
            if gap > luecke: break
    out = []
    for s_, uf_ in ((-1, float(ed[a_])), (1, float(ed[b_ + 1]))):
        if abs(uf_ - pm) < rand: continue
        lo_, hi_ = (uf_, pm - 0.08) if s_ < 0 else (pm + 0.08, uf_); ms_ = (u >= lo_) & (u <= hi_) & (z > fz0) & (z < fz1)
        zk_, q_ = fz1, "ANNAHME Kopf am Holm (keine belastbare Gerade)"
        if ms_.sum() >= 8:
            cf_ = np.polyfit(z[ms_], u[ms_], 1)
            if cf_[0] * (-s_) > 0.05:                                                     # Holz laeuft nach oben zum Pfosten hin
                zk_ = float(np.clip((pm - s_ * 0.08 - cf_[1]) / cf_[0], fz0 + 0.2, fz1)); q_ = "Gerade durch %d Kantenpunkte" % int(ms_.sum())
        out.append(dict(art="kopfband", u_fuss=round(uf_, 2), u_kopf=round(float(pm), 2), z_fuss=round(fz0 - 0.02, 2), z_kopf=round(zk_, 2), u0=round(min(uf_, pm), 2), u1=round(max(uf_, pm), 2),
                        winkel_grad=round(float(np.degrees(np.arctan2(zk_ - fz0, abs(pm - uf_)))), 1), quelle="Kantenpunkte inneres Feld (ebenen_masse.kopfband_kanten); Kopf: " + q_))
    return out or None


def bruestung(u, z, w, aus, K, zelle=0.02, d_min=0.08, rel_feld=0.25, pfosten_u=(), vorn=VORN_SCHWELLE):
    """BRUESTUNG zwischen Unter- und Oberkante des Kastens aus den Kantenpunkten (24.11.2026, Befund 1122w: Bild-Vorbau Nord als glatter Kasten, im Foto
    Schwelle + vorstehender Holm, dazwischen offen mit Knaggen an den Pfosten, Wandgemaelde dahinter sichtbar). Alles in Tiefe w ab der Wand.
      holm      zusammenhaengendes Kantenband (Luecken <= 3 Zellen) von der Oberkante abwaerts -> Unterkante; Front = Median-Tiefe der Punkte vor der Bruestungsfront,
                Rueckseite = Median der Holmpunkte hinter der Front (Unterkanten-Ansicht), sonst None.
      schwelle  erster dichter Lauf ueber Unterkante + 0,15 m = Oberkante der Schwelle (dort beginnt das Feld); keiner -> None (Bau nimmt ANNAHME).
      knaggen   u-Haufen der Frontpunkte im Feld (10 cm, >= 3 Punkte je Zelle, Luecken <= 0,3 m, >= 20 Punkte, <= 1,2 m breit).
      offen     Feld ohne waagrechte Frontkanten ausserhalb der Knaggen (belegt < 15 % der Breite) und >= 2 Knaggen - geschlossene Bretter mit Fugen/Kanten bleiben Kasten.
    Mindestdicke d_min (0,08 m = 0,9 mm in H0, Druckmindestmass 0,8 mm)."""
    zu, zo, ua, ub = K["z_unten"], K["z_oben"], K["u0"], K["u1"]
    if zo - zu < 0.6: return None
    mu = (u > ua - 0.1) & (u < ub + 0.1); m = mu & (w > vorn) & (w < aus + 0.4)      # vorn = Front-Schwelle der Ebene (vorn_schwelle)
    zb = np.arange(zo - 0.45, zo + 0.06 + 1e-6, zelle); c, _ = np.histogram(z[m], bins=zb); io = int(min(len(c) - 1, (zo - zb[0]) / zelle))
    top = c[max(0, io - 2): io + 3].max() if len(c) else 0
    if top < 15: return None
    L = [l_ for l_ in laeufe(c, max(15, 0.05 * top)) if l_[0] <= io + 2 and l_[1] >= io - 2]
    if not L: return None
    hu = float(min(zb[L[0][0]], zo - d_min)); hu_q = "Kantenband"
    if L[0][0] == 0: hu, hu_q = zo - 0.15, "ANNAHME 0,15 m (Kantenband reicht ueber das Suchfenster)"
    hb = m & (z >= hu) & (z <= zo + 0.04); hv = hb & (w > aus - 0.15); hh = hb & (w <= aus - 0.15)
    h_front = round(max(float(np.median(w[hv])) if hv.sum() >= 15 else aus, aus), 2); h_hinten = round(float(np.median(w[hh])), 2) if hh.sum() >= 30 else None
    zs = np.arange(zu + 0.15, hu - 0.2 + 1e-6, zelle); cs, _ = np.histogram(z[m], bins=zs) if len(zs) > 1 else (np.zeros(0), None)
    Ls = laeufe(cs, 12, luecke=1) if len(cs) else []
    so = round(float(zs[Ls[0][0]]), 2) if Ls else None
    if so is not None and so - zu < d_min: so = None
    fz0, fz1 = (so if so is not None else zu + 0.3) + 0.02, hu - 0.02
    if fz1 - fz0 < 0.2: return None
    fm = mu & (np.abs(w - aus) < 0.25) & (z > fz0) & (z < fz1)
    ub_ = np.arange(ua - 0.1, ub + 0.1 + 1e-6, 0.1); cu, _ = np.histogram(u[fm], bins=ub_)
    # 25.11.2026 DICHTEUNABHAENGIG (Kamerawahl je Zone: 3-4 x dichtere Kanten, Holmband 102 statt 32 Punkte je 10 cm): eine Feldzelle ist 'belegt' erst ab rel_feld x
    # Median des Holmbands je Zelle (vorher fest 3 Punkte - bei dichten Kanten fuellte die Streuung das ganze Feld, Bruestung offen -> geschlossene Platte).
    hm_ = m & (z >= hu) & (z <= zo + 0.04) & (np.abs(w - aus) < 0.25); ch_, _ = np.histogram(u[hm_], bins=ub_); ref_ = float(np.median(ch_[ch_ > 0])) if (ch_ > 0).any() else 0.0
    alt_ = os.environ.get("OHNE_FELD_RELATIV") == "1"
    t_ = 3 if alt_ else max(3, int(round(rel_feld * ref_))); tk_ = 20 if alt_ else max(20, int(round(0.8 * ref_)))
    kn, belegt, bel_u = [], 0.0, []
    for a_, b_ in laeufe(cu, t_ if alt_ else max(3, t_ // 2), luecke=3, min_lauf=1):
        n_ = int(cu[a_:b_ + 1].sum()); breite = ub_[b_ + 1] - ub_[a_]
        am_pf = (not alt_) and any(ub_[a_] - 0.1 <= p_ <= ub_[b_ + 1] + 0.1 for p_ in pfosten_u)      # Kopfband-Paar beidseits eines Kanten-Pfostens (Foto 1122: Mitte 2,3 m breit), bis 30 % der Kastenbreite
        # 01.12.2026 (1201a + Kastenfix: Schein-Knagge u -0,92..-0,52, 210 Punkte aus 5 Fotos, alle bei z 10,90-10,94 = Oberkante der Schwelle -> Schein-Pfosten u -0,72;
        # Foto 113130: 3 Pfosten, Knaggen nur an den Pfosten): eine Knagge steht schraeg zwischen Schwelle und Holm - ein Haufen, dessen Punkte hoechstens d_min hoch
        # streuen (z p10..p90), ist eine waagrechte Kante, keine Knagge. Echte Knaggen 1201: 0,16-0,47 m.
        zk_ = z[fm & (u >= ub_[a_]) & (u < ub_[b_ + 1])]
        flach_ = (not alt_) and os.environ.get("OHNE_KNAGGE_HOEHE") != "1" and len(zk_) and float(np.subtract(*np.percentile(zk_, [90, 10]))) < d_min
        if n_ >= tk_ and breite <= 1.2 and not flach_: kn.append(dict(u0=round(float(ub_[a_]), 2), u1=round(float(ub_[b_ + 1]), 2), punkte=n_))
        elif n_ >= tk_ and am_pf and not flach_ and breite <= 0.3 * (ub - ua):
            # breiter Haufen um einen Kanten-Pfosten = Kopfband-PAAR (Foto: A-Form, zwei schraege Hoelzer vom Pfosten am Holm zur Schwelle) - zwei Kopfbaender,
            # keine volle Trapezplatte (die waere bei 2,3 m Breite eine Wand im Feld)
            pm_ = min(pfosten_u, key=lambda p_: abs(p_ - 0.5 * (ub_[a_] + ub_[b_ + 1])))
            KB_ = None if alt_ or os.environ.get("OHNE_KOPFBAND_KANTEN") == "1" else kopfband_kanten(u[fm], z[fm], pm_, fz0, fz1)
            if KB_:
                for k_ in KB_: k_["punkte"] = n_ // 2; kn.append(k_)
                continue
            for uf_ in (float(ub_[a_]), float(ub_[b_ + 1])):
                if abs(uf_ - pm_) >= 0.2: kn.append(dict(art="kopfband", u_fuss=round(uf_, 2), u_kopf=round(float(pm_), 2), u0=round(min(uf_, pm_), 2), u1=round(max(uf_, pm_), 2), punkte=n_ // 2,
                                                         quelle="Haufenbreite 10 cm (Kantenhaufen um den Pfosten)"))
        else: belegt += float((cu[a_:b_ + 1] >= t_).sum()) * 0.1; bel_u.extend(round(float(ub_[i_]), 2) for i_ in range(a_, b_ + 1) if cu[i_] >= t_)
    offen = (len(kn) >= 2 or (len(pfosten_u) >= 2 and not alt_)) and belegt < 0.15 * (ub - ua)      # 25.11.2026: Knaggen sitzen an den Pfosten - >= 2 Kanten-Pfosten belegen sie mit
    return dict(holm_unten=round(hu, 2), holm_unten_quelle=hu_q, holm_front=h_front, holm_hinten=h_hinten, schwelle_oben=so, knaggen=kn, feld_belegt_m=round(belegt, 2), offen=bool(offen),
                feld=[round(fz0, 2), round(fz1, 2)], feld_schwelle=t_, feld_belegt_u=bel_u, quelle="Kantenpunkte der Vorbau-Ebene (ebenen_masse.bruestung)",
                hinweis="offen = keine waagrechten Frontkanten im Feld ausser an den Knaggen; Knaggenform (Trapez) und Brettstaerke = ANNAHME")


def front_ausladung(w, vb_, schwelle=VORN_SCHWELLE, maske=None, min_p=100):
    """Front des Vorbaus: Modus (5-cm-Histogramm) der Tiefe w der Vorbau-Ebenen-Punkte vor 'schwelle', Ausladung = Median der Punkte +-0,2 m um den Modus.
    -> (ausladung, modus, maske_front) oder (None, None, None) bei < min_p Punkten vor der Schwelle."""
    m_ = vb_ if maske is None else (vb_ & maske); vorn = (w > schwelle) & m_
    if vorn.sum() < min_p: return None, None, None
    h, ed = np.histogram(w[vorn], bins=np.arange(schwelle, max(w[m_].max() if m_.any() else schwelle + 0.2, schwelle + 0.2) + 0.05, 0.05)); wp = float(ed[h.argmax()] + 0.025)
    fr = (np.abs(w - wp) < 0.2) & m_
    return float(np.median(w[fr])), wp, fr


def vorn_schwelle(e, w, vb_, q=0.995, min_wand=500):
    """Front-Schwelle AUS DEN DATEN (25.11.2026, tools/schwellen_beleg.py; vorher feste VORN_SCHWELLE 0,4): 'Punkte dahinter gehoeren nicht zur Front' heisst - die
    Wandebene derselben Fassade koennte sie ebenso erklaeren. Belegt wird das zweifach: (1) Unterkante des Vorbau-Sweep-Bands (ebenen.json: w - w_wand - band),
    (2) NULLKONTROLLE Wandschicht: q-Quantil der Tiefe w der Wandebenen-Punkte (~vb_; derselbe Sweep, der die Wand misst, reicht bis hierher).
    Schwelle = das groessere (vor beiden liegt nur noch die Front). -> (schwelle, quelle, annahme_grund) - annahme_grund != None = Fallback VORN_SCHWELLE."""
    teile = []
    try:
        if e.get("band") is not None and e.get("w") is not None and e.get("w_wand") is not None: teile.append((float(e["w"]) - float(e["w_wand"]) - float(e["band"]), "Unterkante Vorbau-Sweep-Band"))
    except (TypeError, ValueError): pass
    ww = w[~vb_]
    if len(ww) >= min_wand: teile.append((float(np.quantile(ww, q)), f"Wandschicht {q:.1%}-Quantil aus {len(ww)} Wandebenen-Punkten"))
    teile = [(v, t) for v, t in teile if np.isfinite(v) and 0.0 < v < 2.0]      # parametrisch gueltig: vor der Wand, innerhalb der Vorbau-Tiefe
    if not teile: return VORN_SCHWELLE, "", "weder Sweep-Band noch Wandschicht messbar"
    v, t = max(teile); return round(v, 3), f"{t} {v:.3f} m (" + "; ".join(f"{t_} {v_:.3f}" for v_, t_ in teile) + ")", None


def ausladung_tauschtest(eid, w, vb_, ref, aus, dschwelle=0.2, schwelle=VORN_SCHWELLE):
    """TAUSCHTEST der Ausladung (25.11.2026, tools/tauschtest.py; Erkenntnis 'Zirkulaere Messung', Muster Median-ueber-eigener-Schwelle): die Ausladung ist ein Median
    NUR der Punkte vor VORN_SCHWELLE - liegt der Modus nahe an der Schwelle (1122zc: 0,46 statt 1,28 m), bestimmt die Schwelle das Mass. Gegenproben: Schwelle -/+ dschwelle
    (= Halbbreite des Medianfensters; prueft_primaer, rot bei Abweichung), Toleranz aus zwei Fotohaelften (Referenzfoto gerade/ungerade, sweep.npz 'ref'). Ohne 'ref' -> Mindesttoleranz."""
    gegen = {}
    for nm, sw in (("schwelle_tief", schwelle - dschwelle), ("schwelle_hoch", schwelle + dschwelle)):
        a_, _, _ = front_ausladung(w, vb_, sw); gegen[nm] = dict(wert=None if a_ is None else round(a_, 3), prueft_primaer=True, art="schwelle", schwelle=sw)
    st = None
    if ref is not None and len(ref) == len(w) and (ref >= 0).any():
        ha = front_ausladung(w, vb_, schwelle, maske=(ref >= 0) & (ref % 2 == 0))[0]; hb = front_ausladung(w, vb_, schwelle, maske=(ref >= 0) & (ref % 2 == 1))[0]; st = TT.haelften_streuung(ha, hb)
    e = TT.gegenprobe("bauplan_ebenen_masse", f"{eid}:ausladung", round(aus, 3), gegen, streuung=st)
    if st is not None: e["haelften"] = [round(ha, 3), round(hb, 3)]
    return e


KNAGGE_PFOSTEN_TOL = 0.3     # nur FALLBACK (ANNAHME): Pfosten gehoert zur Knagge, wenn er hoechstens so weit neben ihrer Spanne steht; hergeleitet in knaggen_toleranz
KNAGGE_LAGE_RASTER = 0.02    # Histogrammraster der Kanten-Pfostensuche (bins 0,02 m): Lageunsicherheit, wenn keine zweite unabhaengige Achsmessung vorliegt


def knaggen_toleranz(pfosten, holz=None):
    """KNAGGE_PFOSTEN_TOL AUS DEN DATEN (26.11.2026, Schwellen-Tor; vorher fest 0,3 nur an 1122 gemessen). Eine Knagge setzt an der SEITENFLAECHE des Pfostens an,
    d. h. ihr Spannenende liegt eine halbe Pfostenbreite neben der Pfostenachse - plus die Lageunsicherheit beider Messungen. Je Pfosten p:
        tol_p = b_p / 2 + delta
      b_p   = Breite aus der Silhouette (tools/holz_tiefe.py, >= 3 frontale Fotos, Restfehler <= 2 cm), sonst Breite des Kantenhaufens, sonst Median der gemessenen Breiten;
      delta = groesste Abweichung zweier UNABHAENGIGER Achsmessungen desselben Pfostens (Silhouette gegen Kantenhaufen, u - u_kanten), ohne Paar das Suchraster
              KNAGGE_LAGE_RASTER.
    GUARD (parametrisch gueltig): 0 < tol_p <= halber kleinster Pfostenabstand (sonst haengt jede Knagge an irgendeinem Pfosten). Ohne jede Breitenmessung FALLBACK
    KNAGGE_PFOSTEN_TOL (ANNAHME). -> (liste tol je Pfosten in der Reihenfolge von pfosten, quelle, annahme_grund)."""
    P = list(pfosten or []); n = len(P)
    if not n: return [], "", "keine Pfosten"
    H = (holz or {}).get("pfosten") or [] if isinstance(holz, dict) else []
    b = [None] * n; bq = [None] * n
    for i, p_ in enumerate(P):
        r_ = min(H, key=lambda r: abs(float(r.get("qc", 1e9)) - float(p_["u"]))) if H else None
        if r_ and abs(float(r_.get("qc", 1e9)) - float(p_["u"])) < 0.2 and r_.get("n_frontal", 0) >= 3 and r_.get("rest_median", 1) <= 0.02 and r_.get("b"):
            b[i], bq[i] = float(r_["b"]), "Silhouette"
        elif p_.get("breite"): b[i], bq[i] = float(p_["breite"]), "Kantenhaufen"
    gem = [x for x in b if x is not None and 0.0 < x < 1.0]
    if not gem: return [KNAGGE_PFOSTEN_TOL] * n, "", "keine Pfostenbreite gemessen (weder Silhouette noch Kantenhaufen)"
    bm = float(np.median(gem)); b = [x if (x is not None and 0.0 < x < 1.0) else bm for x in b]
    d_ = [abs(float(p_["u"]) - float(p_["u_kanten"])) for p_ in P if p_.get("u_kanten") is not None]
    delta = max(d_) if d_ else KNAGGE_LAGE_RASTER; dq = (f"max |Silhouette - Kantenhaufen| {delta:.3f} aus {len(d_)} Pfosten" if d_ else f"Suchraster {KNAGGE_LAGE_RASTER}")
    us = sorted(float(p_["u"]) for p_ in P); cap = 0.5 * min(np.diff(us)) if n >= 2 else None
    tol = []
    for x in b:
        t_ = 0.5 * x + delta
        if cap is not None: t_ = min(t_, cap)
        tol.append(round(t_, 3))
    if not all(np.isfinite(t_) and t_ > 0 for t_ in tol): return [KNAGGE_PFOSTEN_TOL] * n, "", "Herleitung ungueltig (tol <= 0)"
    q = "b/2 + delta je Pfosten: b " + ", ".join(f"{x:.3f} ({s_ or 'Median'})" for x, s_ in zip(b, bq)) + f"; delta {dq}" + (f"; Deckel halber Pfostenabstand {cap:.3f}" if cap is not None else "")
    return tol, q, None


def knaggen_pfosten(pfosten, knaggen, tol=KNAGGE_PFOSTEN_TOL):
    """Knagge sitzt am Pfostenfuss: eine Knagge, an deren Spanne (u0..u1) kein Kanten-Pfosten steht, ergaenzt einen Pfosten in ihrer Mitte
    (1122w: Mittelpfosten im Band Holm..Raehm ohne Punkte). 26.11.2026 (Fotozaehlung Galerie 1122: 3 Pfosten in 3 Fotos, Kette 4): vorher zaehlte der
    Abstand zur KNAGGENMITTE < 0,6 m - die 1,1 m breite Eckknagge (u -3,42..-2,32) setzt am Eckpfosten -3,57 an, ihre Mitte liegt aber 0,7 m daneben
    -> Phantompfosten -2,87. Massgeblich ist der Abstand des Pfostens zur Knaggen-SPANNE. tol = Zahl oder Liste je Pfosten (knaggen_toleranz; ergaenzte
    Pfosten bekommen den Median). Liefert die sortierte Pfostenliste."""
    out = [dict(p_) for p_ in pfosten]
    tl = list(tol) if isinstance(tol, (list, tuple)) else [tol] * len(out)
    if len(tl) != len(out): tl = [float(np.median(tl)) if tl else KNAGGE_PFOSTEN_TOL] * len(out)
    for p_, t_ in zip(out, tl): p_["_tol"] = float(t_)
    tm = float(np.median(tl)) if tl else KNAGGE_PFOSTEN_TOL
    for k_ in knaggen:
        a_, b_ = sorted((float(k_["u0"]), float(k_["u1"])))
        if not any(max(0.0, a_ - p_["u"], p_["u"] - b_) <= p_.get("_tol", tm) for p_ in out):
            out.append(dict(u=round(0.5 * (a_ + b_), 2), breite=None, punkte=k_.get("punkte"), quelle="Knagge im Bruestungsfeld"))
    for p_ in out: p_.pop("_tol", None)
    return sorted(out, key=lambda p_: p_["u"])


def duenne_linien(imb, bmax, breite_zone, galerie, min_anteil=0.2, min_spanne=0.6, rand=0.3):
    """STUFE 2 der Kastensuche bei DUENNEN Kanten (24.11.2026, Rueckfall 1122z/zb/zc: Vorbau-Ebene f00_vb0 nur 3375 statt 13 116 Kantenpunkte, die frontalen Galerie-Fotos
    fehlten in kam_wahl; Holm/Unterkante nur 3,2 / 1,6 m belegt < 0,4 x Zonenbreite 8,92 m -> kein Kasten -> Generator baute das Hoehenfeld als Treppenkloetze).
    Die Linien sind da, nur luechig: angenommen werden Linien mit belegt >= 0,5 x laengste, wenn
      - die laengste >= min_anteil x Zonenbreite belegt ist,
      - jede Linie ueber >= min_spanne der Zonenbreite STREUT (erstes bis letztes Stueck - eine durchgehende Kante mit Luecken, kein Einzelfleck),
      - eine UNABHAENGIGE Messung desselben Vorbaus (galerie: Bruestungsband aus Ebenen-Sweep + Wandbild, vorbauten_bauplan.galerie_messen) beide Linien im Band
        z_boden - rand .. z_holm + rand bestaetigt. Ohne Galerie-Messung keine Stufe 2 (Phantom-Schutz).
    -> Liste der angenommenen Linien (leer = kein Kasten)."""
    G = galerie or {}
    if bmax < min_anteil * breite_zone or G.get("z_boden") is None or G.get("z_holm") is None: return []
    out = []
    for l_ in imb:
        st = l_.get("stuecke") or []
        if l_["belegt_m"] < 0.5 * bmax or not st: continue
        if max(b_ for _, b_ in st) - min(a_ for a_, _ in st) < min_spanne * breite_zone: continue
        if not (G["z_boden"] - rand <= l_["z"] <= G["z_holm"] + rand): continue
        out.append(l_)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("ebenen"); a = ap.parse_args()
    od = os.path.dirname(os.path.abspath(a.objekt)); vp = os.path.join(od, "audit", "vorbauten_auto.json")
    if not os.path.exists(vp): print("keine vorbauten_auto.json"); return 3
    VB = json.load(open(vp)); EJ = {e["id"]: e for e in json.load(open(os.path.join(a.ebenen, "ebenen.json")))["ebenen"]}; n_ok = 0; ber = {}
    for F in VB.get("fassaden", []):
        for k, g in enumerate(F["gruppen"]):
            g.pop("kanten_mass", None); e = EJ.get(f"f{F['nr']:02d}_vb{k}")
            if not e or not e.get("sweep") or not os.path.exists(e["sweep"]): continue
            o = np.array(e["o"]); d = np.array(e["d"]); n = np.array(e["n"]); ww = float(e.get("w_wand", 0.0)); P = np.load(e["sweep"])["P"].astype(float)
            ew = EJ.get(f"f{F['nr']:02d}_wand"); vb_ = np.ones(len(P), bool)    # Kanten der Wandebene derselben Fassade dazu (Strebenfuesse liegen an der Wand, ausserhalb des Bands der Vorbau-Ebene)
            if ew and ew.get("sweep") and os.path.exists(ew["sweep"]):
                Pw_ = np.load(ew["sweep"])["P"].astype(float); P = np.vstack([P, Pw_]); vb_ = np.r_[vb_, np.zeros(len(Pw_), bool)]
            CC = np.full((len(P), 3), np.nan)                                     # 25.11.2026: Kamerazentrum (Referenzfoto) je Vorbau-Punkt fuer die Selbstverdeckung
            try:
                sz_ = np.load(e["sweep"]); kd_ = os.path.dirname(e["sweep"])
                kj_ = next((os.path.join(kd_, x_) for x_ in ("kam_zone.json", "kam_wand.json") if os.path.exists(os.path.join(kd_, x_))), None) or e.get("kam_json")
                if kj_ and "ref" in sz_.files:
                    KJ_ = json.load(open(kj_)); fs_ = list(sz_["fotos"]); Cf_ = np.array([KJ_[f_]["C"] if f_ in KJ_ else [np.nan] * 3 for f_ in fs_], float); CC[:len(sz_["ref"])] = Cf_[sz_["ref"]]
            except Exception: pass
            u = (P[:, :2] - o) @ d; z = P[:, 2]; ne = e.get("neigung")
            uC = (CC[:, :2] - o) @ d; wC = (CC[:, :2] - o) @ n - ww; zC = CC[:, 2]
            w = (P[:, :2] - o) @ n - ww - ((ne["b_u"] * (u - ne["u_ref"]) + ne["c_z"] * (z - ne["z_ref"])) if ne else 0.0)      # 22.11.2026: Tiefe gegen die oertliche (geneigte) Wand
            u0, u1, z0, z1 = e["zone"]; ok = (u >= u0) & (u <= u1) & (z >= z0) & (z <= z1); u, z, w, vb_ = u[ok], z[ok], w[ok], vb_[ok]; uC, wC, zC = uC[ok], wC[ok], zC[ok]
            # 24.11.2026 (1122zc: Ausladung 0,46 statt 1,28 m): seit die Wandebene frontale Zusatzkameras bekommt (65349fca7), liegen viele Wandpunkte am Bandrand w ~ 0,45 -
            # die FRONT (Ausladung, Kasten-, Konsolen-, Pfostenlinien) kommt nur aus den Punkten der Vorbau-Ebene; Wandpunkte nur fuer die Streben
            if os.environ.get("VORN_SCHWELLE_FEST") == "1": vs_, vs_q, vs_a = VORN_SCHWELLE, "", "VORN_SCHWELLE_FEST=1 (Vergleichslauf)"
            else: vs_, vs_q, vs_a = vorn_schwelle(e, w, vb_)
            vorn = (w > vs_) & vb_
            if vorn.sum() < 500: continue
            aus, wp, fr = front_ausladung(w, vb_, vs_)
            km = dict(ausladung=round(aus, 2), ausladung_p10_p90=[round(float(x), 2) for x in np.percentile(w[fr], [10, 90])], punkte_front=int(fr.sum()), quelle=f"dichte triangulierte Fotokanten {e['id']} ({len(u)} Punkte)",
                      gestalt_quelle=__import__("gestalt_quelle").messung("ebenen_masse", n_fotos=int(e.get("kameras_zone") or 0), ebene=e["id"], punkte=len(u)))   # 30.11.2026 BAUWEISE
            ref_ = None
            try:
                Z_ = np.load(e["sweep"]); ref_ = Z_["ref"].astype(int) if "ref" in Z_.files else None
                if ref_ is not None: ref_ = np.r_[ref_, np.full(len(ok) - len(ref_), -1)][ok] if len(ref_) <= len(ok) else None      # Wandpunkte (angehaengt) ohne Ref = -1
            except Exception: ref_ = None
            km["tauschtest"] = dict(ausladung=ausladung_tauschtest(e["id"], w, vb_, ref_, aus, schwelle=vs_))
            import schwellen_beleg as SB
            km["schwellen_herleitung"] = [SB.herleitung_eintrag("VORN_SCHWELLE", vs_, vs_q, VORN_SCHWELLE, vs_a, ebene=e["id"])]
            if vs_a: print(f"{e['id']}: ANNAHME Front-Schwelle {VORN_SCHWELLE} m ({vs_a})")
            zb = np.arange(z0, z1 + 0.02, 0.02); hz, _ = np.histogram(z[fr], bins=zb); s = np.convolve(hz, np.ones(3), "same"); pk, _ = find_peaks(s, height=max(40, 0.01 * fr.sum()), distance=6)
            breite_zone = g["koerper"]["u1"] - g["koerper"]["u0"]; lin = []
            for p in pk:
                zl = float(zb[p] + 0.01); st = stuecke(u[fr & (np.abs(z - zl) < 0.05)], u0, u1); bel = sum(b_ - a_ for a_, b_, _ in st)
                lin.append(dict(z=round(zl, 2), belegt_m=round(bel, 2), stuecke=[[round(a_, 2), round(b_, 2)] for a_, b_, _ in st], punkte=int(s[p])))
            km["linien"] = [dict(z=l_["z"], belegt_m=l_["belegt_m"], punkte=l_["punkte"]) for l_ in lin]
            gz0, gz1 = g["koerper"]["z0"] - 0.5, g["koerper"]["z1"] + 0.5; imb = [l_ for l_ in lin if gz0 <= l_["z"] <= gz1]; bmax = max([l_["belegt_m"] for l_ in imb] or [0.0]); voll = [l_ for l_ in imb if l_["belegt_m"] >= 0.5 * bmax and bmax >= 0.4 * breite_zone and (os.environ.get("OHNE_KONSOLENREIHE") == "1" or not konsolenreihe(l_["stuecke"]))]      #'durchgehend' = mindestens halb so lang belegt wie die laengste Linie im Grobband (Holm Schwabentor: 4,85 von 7,6 m - Draehte/Schatten unterbrechen)
            if len(voll) < 2 and os.environ.get("OHNE_DUENNE_KANTEN") != "1":
                voll = duenne_linien(imb, bmax, breite_zone, g.get("galerie"))
                if len(voll) >= 2: km["kasten_stufe"] = "duenn (Kanten duenn, Galerie-Band bestaetigt)"
            if len(voll) >= 2:
                lu, lo_ = min(voll, key=lambda l_: l_["z"]), max(voll, key=lambda l_: l_["z"])
                if lo_["z"] - lu["z"] >= 0.5:
                    us = [x for s_ in lu["stuecke"] for x in s_]; km["kasten"] = dict(z_unten=lu["z"], z_oben=lo_["z"], u0=round(min(us), 2), u1=round(max(us), 2), breite=round(max(us) - min(us), 2))
                    kl = [l_ for l_ in lin if lu["z"] - 0.5 <= l_["z"] < lu["z"] - 0.08]
                    if kl:
                        # 24.11.2026 (1122w: 5 statt 6 Konsolen, Foto 113130 zeigt 6): die letzte Konsole (u 4,09..4,39) ragte 0,05 m ueber 'Kastenende + 0,2' hinaus - das
                        # Kastenende ist die belegte Unterkante und endet an der Wand frueher. Entscheidend ist die MITTE des Stuecks im Kastenbereich (+-0,2 m).
                        kb = max(kl, key=lambda l_: l_["punkte"]); st_kb = kb["stuecke"]
                        if os.environ.get("OHNE_KONSOLE_TEILEN") != "1": st_kb = stuecke_teilen(st_kb, u[fr & (np.abs(z - kb["z"]) < 0.05)])
                        ks = [s_ for s_ in st_kb if KONSOLE_B[0] <= s_[1] - s_[0] <= KONSOLE_B[1] and km["kasten"]["u0"] - 0.2 <= 0.5 * (s_[0] + s_[1]) <= km["kasten"]["u1"] + 0.2]
                        if os.environ.get("OHNE_KONSOLE_SCHMAL") != "1":       # 25.11.2026: Konsolenbreite dichteunabhaengig - Zahl/Lage aus 'stuecke', Breite = Kern je Stueck (kern_breite)
                            uk_ = u[fr & (np.abs(z - kb["z"]) < 0.05)]; ks_roh = [tuple(s_) for s_ in ks]; ks = [list(kern_breite(uk_, a_, b_)) for a_, b_ in ks]
                        else: ks_roh = [tuple(s_) for s_ in ks]
                        kkb_ = None
                        if os.environ.get("OHNE_KONSOLEN_KONSISTENZ") != "1" and len(ks) >= 2:
                            # 25.11.2026 (1122zf: 7 statt 6 Konsolen, Fehltreffer u -0,90 aus 3 Fotos 0,48 m neben einer echten): Abstands-Ausreisser nur mit Mehrfoto-Beleg
                            lm_ = fr & (np.abs(z - kb["z"]) < 0.05)
                            ks, kkb_ = konsolen_konsistenz(ks_roh, ks, u[lm_], None if ref_ is None else ref_[lm_])
                        if len(ks) >= 2:
                            km["konsolen"] = dict(z_unten=kb["z"], anzahl=len(ks), lage=[[s_[0], s_[1]] for s_ in ks], abstand=round(float(np.median(np.diff([0.5 * (s_[0] + s_[1]) for s_ in ks]))), 2))
                            if kkb_:
                                km["konsolen"]["konsistenz"] = kkb_
                                if "abstand_min" in kkb_:
                                    km["schwellen_herleitung"] += [SB.herleitung_eintrag("KONSOLE_ABSTAND_MIN", kkb_["abstand_min"], "Median %.3f - %.1f x Streuung %.3f der Konsolen-Nachbarabstaende" % (kkb_["abstand_median"], KONSOLE_SIGMA, kkb_["abstand_streuung"]), None, ebene=e["id"]),
                                                                   SB.herleitung_eintrag("KONSOLE_BELEG_MIN", kkb_["beleg_min"], "max(%d, schwaechste %.1f - %.1f x Streuung %.2f) der %s je konfliktfreier Konsole" % (KONSOLE_MIN_FOTOS, kkb_["beleg_schwaechste"], KONSOLE_SIGMA, kkb_["beleg_streuung"], kkb_["beleg_art"]), KONSOLE_MIN_FOTOS, ebene=e["id"])]
                            mu = np.zeros(len(u), bool)
                            for s_ in ks: mu |= (u > s_[0] - 0.3) & (u < s_[1] + 0.3)
                            q = mu & (z < kb["z"] - 0.1) & (w > 0.12) & (w < aus - 0.2)      # ZWISCHEN Wand und Front (Wandkanten = Fugen zaehlen nicht; 1. Fassung nahm sie mit: Fuss 7,95 = Zonenrand)
                            if q.sum() >= 50:
                                prof = [[round(float(za), 2), round(float(np.median(w[mu & (z >= za) & (z < za + 0.4) & (w > -0.3) & (w < aus + 0.2)])), 2)] for za in np.arange(max(z0, kb["z"] - 2.4), kb["z"], 0.4) if (mu & (z >= za) & (z < za + 0.4) & (w > -0.3) & (w < aus + 0.2)).sum() >= 30]
                                km["streben"] = dict(z_fuss=round(float(np.percentile(z[q], 5)), 2), punkte_zwischen=int(q.sum()), tiefenprofil=prof, hinweis="gerade Strebe vom Wandfuss zur Konsole = ANNAHME (Profil zeigt die gemessene Tiefe je Hoehenband)")
                    GS_ = [s_ for s_ in ((g.get("galerie") or {}).get("streben_u") or []) if km["kasten"]["u0"] - 0.2 <= s_ <= km["kasten"]["u1"] + 0.2]
                    if km.get("kasten_stufe") and km.get("konsolen") and len(GS_) > km["konsolen"]["anzahl"]:
                        # Stufe 'duenn': luechige Konsolenlinie zaehlt zu wenig - die Zahl/Lage kommt aus dem feinen Wandbild (galerie.streben_u, am Foto gezaehlt), Unterkante bleibt aus Kanten
                        bk_ = float(np.median([s_[1] - s_[0] for s_ in km["konsolen"]["lage"]]))
                        km["konsolen"].update(anzahl=len(GS_), lage=[[round(s_ - bk_ / 2, 2), round(s_ + bk_ / 2, 2)] for s_ in GS_], abstand=round(float(np.median(np.diff(GS_))), 2) if len(GS_) > 1 else None,
                                              lage_quelle="feines Wandbild (galerie.streben_u) - Kantenlinie duenn (%d Stuecke)" % km["konsolen"]["anzahl"])
                    sv_ = vb_.copy()                                                  # 25.11.2026: Punkte ueber dem Boden aus Fotos unter dem Boden = Selbstverdeckung, nicht verwenden
                    if os.environ.get("OHNE_SELBSTVERDECKUNG") != "1" and np.isfinite(zC).any():
                        vd_ = boden_verdeckt(np.c_[uC, wC, zC], u, z, w, km["kasten"], aus) & np.isfinite(zC); sv_ &= ~vd_; km["selbstverdeckt"] = int((vd_ & vb_).sum())
                    mz = fr & sv_ & (z > lo_["z"] + 0.2) & (z < (g.get("galerie") or {}).get("z_dach", g["z1"]) - 0.1)
                    # 24.11.2026 (Lauf 1122w: 'keine Pfosten belegt', Vordach schwebte ohne Stuetze ueber der Galerie): das Band zwischen Holm und Raehm war duenn
                    # trianguliert (94 Punkte), die zwei Pfosten aber klar (24 / 61 Punkte je 6 cm, wie 1122t-v: u -3,45 / 4,25). Das Sammeltor 'mz >= 100' warf sie weg -
                    # massgeblich ist der einzelne Haufen, nicht die Summe ueber das ganze Band. Haufen-Untergrenze 15 Punkte je 6 cm (vorher 25: linker Pfosten 1122w 24 Punkte);
                    # bei dichtem Band gilt weiter 4 % der Bandpunkte. Draehte/Riegel liegen waagrecht und bilden keine u-Spitze.
                    if mz.sum() >= 15:
                        hu, eu = np.histogram(u[mz], bins=np.arange(u0, u1 + 0.02, 0.02)); su = np.convolve(hu, np.ones(3), "same"); pu, _ = find_peaks(su, height=max(15, 0.04 * mz.sum()), distance=4); pf = []
                        for x in eu[pu] + 0.01:
                            if pf and x - pf[-1][-1] < 0.5: pf[-1].append(float(x))
                            else: pf.append([float(x)])
                        km["pfosten"] = [dict(u=round(float(np.mean(c_)), 2), breite=round(c_[-1] - c_[0], 2) if len(c_) >= 2 and c_[-1] - c_[0] >= 0.12 else None, punkte=int(((np.abs(u - np.mean(c_)) < 0.3) & mz).sum())) for c_ in pf]
                    if km.get("pfosten") and os.environ.get("OHNE_HOLZ_TIEFE") != "1":
                        # 25.11.2026: Holzquerschnitt (Breite + TIEFE) der Pfosten/des Raehms aus den Fotos (Silhouette frontal + schraeg + quer zur Wand, tools/holz_tiefe.py) -
                        # vorher ANNAHME Tiefe = min(Breite, Konsolen-Quantil). Fehlt die Messung, bleibt bauteile.holz_querschnitt bei der Annahme (Beleg + Fotoauftrag).
                        try:
                            import holz_tiefe as HTF; ht_ = HTF.messen(e, a.ebenen, km, g)
                        except Exception as ex_: ht_ = dict(fehler=str(ex_)[:300])
                        if ht_: km["holz_tiefe"] = ht_
                        try: sf_ = HTF.streben_aus_fotos(e, a.ebenen, km)
                        except Exception as ex_: sf_ = dict(fehler=str(ex_)[:300])
                        if sf_ and km.get("streben") is not None: km["streben"]["foto"] = sf_
                        for p_, r_ in zip(km["pfosten"], (ht_ or {}).get("pfosten") or []):
                            # Pfostenmitte aus der Silhouette (>= 3 frontale Fotos, beide Flanken) statt Mittel des Kantenhaufens (Kapitell/Knagge ziehen ihn seitlich; 1122: 0,23 -> 0,34)
                            if os.environ.get("OHNE_PFOSTENMITTE_SILHOUETTE") != "1" and r_.get("n_frontal", 0) >= 3 and r_.get("rest_median", 1) <= 0.02 and r_.get("qc") is not None and abs(float(r_["qc"]) - float(p_["u"])) < 0.2:
                                p_["u_kanten"] = p_["u"]; p_["u"] = round(float(r_["qc"]), 2); p_["u_quelle"] = "Silhouette %d frontale Fotos (tools/holz_tiefe.py)" % r_["n_frontal"]
                    br_ = bruestung(u[sv_], z[sv_], w[sv_], aus, km["kasten"], pfosten_u=[float(p_["u"]) for p_ in km.get("pfosten") or []], vorn=vs_)
                    if br_:
                        km["bruestung"] = br_
                        import schwellen_beleg as SB; kt_, kt_q, kt_a = knaggen_toleranz(km.get("pfosten") or [], km.get("holz_tiefe"))
                        km.setdefault("schwellen_herleitung", []).append(SB.herleitung_eintrag("KNAGGE_PFOSTEN_TOL", kt_ if kt_ else KNAGGE_PFOSTEN_TOL, kt_q, KNAGGE_PFOSTEN_TOL, kt_a, ebene=e["id"]))
                        if kt_a: print(f"{e['id']}: ANNAHME Knaggen-Pfosten-Toleranz {KNAGGE_PFOSTEN_TOL} m ({kt_a})")
                        pf_ = knaggen_pfosten(km.get("pfosten") or [], br_["knaggen"], tol=kt_ if kt_ else KNAGGE_PFOSTEN_TOL)
                        if pf_: km["pfosten"] = pf_
            if "kasten" in km:
                g["kanten_mass"] = km; n_ok += 1; K_ = km["kasten"]
                print(f"{e['id']}: KASTEN z {K_['z_unten']:.2f}..{K_['z_oben']:.2f}, u {K_['u0']:.2f}..{K_['u1']:.2f} (Breite {K_['breite']:.2f}), Ausladung {km['ausladung']:.2f} m"
                      + (f" | {km['konsolen']['anzahl']} Konsolen (Abstand {km['konsolen']['abstand']:.2f}, Unterkante {km['konsolen']['z_unten']:.2f})" if "konsolen" in km else " | keine Konsolen")
                      + (f" | Strebenfuss z {km['streben']['z_fuss']:.2f}" if "streben" in km else "") + (f" | Pfosten bei u {[p_['u'] for p_ in km['pfosten']]}" if km.get("pfosten") else " | keine Pfosten belegt"))
            else: print(f"{e['id']}: kein Kasten aus Kanten (volle Linien im Grobband: {[l_['z'] for l_ in voll]}) - Grobmass bleibt")
            ber[e["id"]] = km
    json.dump(VB, open(vp, "w"), indent=0); json.dump(ber, open(os.path.join(od, "audit", "ebenen_masse.json"), "w"), indent=1)
    # 25.11.2026: Holzmessung (Pfosten-Breite/-Tiefe/-Profil, Raehm, Streben) als eigenes Audit - Bauwirkung nur mit MIT_HOLZ_TIEFE_BAU / MIT_STREBEN_FOTO_BAU
    hj_ = {k_: dict(holz_tiefe=v_.get("holz_tiefe"), streben_foto=(v_.get("streben") or {}).get("foto")) for k_, v_ in ber.items() if v_.get("holz_tiefe") or (v_.get("streben") or {}).get("foto")}
    if hj_: json.dump(hj_, open(os.path.join(od, "audit", "holz_tiefe.json"), "w"), indent=1)
    return 0 if n_ok else 3


if __name__ == "__main__": sys.exit(main())
