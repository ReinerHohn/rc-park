#!/usr/bin/env python3
"""drehprofil_punkte.py - DREHPROFIL ALS PUNKTE aus guten Fotos (V3-Rezept, 29.11.2026): Laterne/Haube = wenige Profilpunkte (Krempe, Haubenfuss, Bauch, Hals,
Knauf, Spitze + Formbeiwerte der Schweifung) je Foto, dann MEHRHEIT/MAD ueber die Fotos - statt Median aller Halbbreiten oder k-kleinster Sehstrahl-Huelle.

Anlass (Plan modelle/PLAN_HANDMODELL_IN_KETTE.md, BEWEIS 29.11. 16:45 + UMSETZUNG 17:30): V3 mass die Laterne als PUNKTE auf der Ebene durch die Achse
(Krempe, groesste Haubenbreite, Hals, Knauf, Spitze) und baute daraus ein Drehprofil; die Kette nahm Volumenverfahren (Sehstrahl-Huelle k=3, Median-Profil).
Am Schwabentor sehen fast alle Fotos die Laterne von schraeg unten (Hoehenwinkel 30-54 Grad): jeder waagrechte Ring erscheint in der Achsenebene als Ellipse,
die bis r * tan(e) ueber und unter seine Hoehe reicht. Darum verschmieren Taille/Hals (Minima) im Breitenprofil, die k-kleinste Huelle schnuert ein
(Stand 032940: 'Krempe z 49,76, Taille r 0,05'). MAXIMA und die SPITZE bleiben dagegen an ihrer Hoehe (die Seitenpunkte des Rings liegen in der Achsenebene).
VERFAHREN (Quelle der Gestalt: Fotokanten = Farbsilhouetten je Foto mit den SfM-Kameras, tools/laterne_aus_fotos.py):
 1. DIREKTE PUNKTE je Foto aus dem eigenen Halbbreitenprofil: Krempe = erstes inneres Maximum nach dem Breitensprung ueber den Pfosten, Bauch = inneres Maximum
    darueber, Knauf = Maximum ueber der Einschnuerung, Spitze = oberstes dunkles Pixel der Nadel.
 2. MEHRHEIT/MAD je Punkt: Median, Ausreisser > max(MAD_K x 1,4826 x MAD, Mindesttoleranz) raus, Wert = Median der Uebrigen; < MIN_FOTOS -> kein Mass.
    Je Foto Hoehenversatz dz = Median seiner Punkte gegen die Mehrheit (Kameralage); |dz| > DZ_MAX -> Foto raus (falsche Kamera).
 3. QUERSCHNITT aus den Breiten je Blickrichtung (querschnitt_aus_breiten): n-Eck nur mit gepaartem t-Test gegen rund (wie drehkoerper_aus_fotos.querschnitt_synthese).
 4. SYNTHESE fuer die verdeckten Punkte (Hals, Haubenfuss, Schweifung): je Foto das Profil aus den Mehrheitspunkten abbilden (drehkoerper_aus_fotos.ebene_abbilden,
    gleiche Perspektive wie das Foto) und Hals z/r, Formbeiwerte und Fussradius so waehlen, dass die Silhouette DIESES Fotos am besten passt; dann wieder Mehrheit/MAD.
 5. Vektor-Profil (laterne_profil): Haube = Viertelellipse Fuss -> Bauch, Schweifung (1 - t^a)^b Bauch -> Hals, Knauf als Kugel, Nadel; Baustein bauteile.laterne.
Verwandt: tools/drehkoerper_aus_fotos.py (Sehstrahl-Huelle/Synthese, Vorlaeufer der Haube), tools/laterne_aus_fotos.py (Silhouetten je Foto), tools/dach_profil_wolke.py (Schichtprofil aus der Wolke, abgeloest fuer die Gestalt).
Aufruf: als Bibliothek aus tools/laterne_aus_fotos.py (Block laterne_foto.profil_punkte); Nachrechnung aus einer Rohdatei: drehprofil_punkte.py <roh.json> [--aus x.json].
"""
import sys, os, math, json
import numpy as np

H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
from drehkoerper_aus_fotos import silhouette_vorhersage, querschnitt_einheit, t_grenze, MIN_FOTOS, MIN_FAMILIE, DZ_MAX
from drehkoerper_aus_fotos import SEKTOR_GRAD as SEKTOR   # Blickrichtungs-Sektor 45 Grad (Fotoauswahl der Drehkoerper)

# MIN_FOTOS / MIN_FAMILIE = 3 (Mass/Formfamilie aus >= 3 Fotos, CLAUDE.md); DZ_MAX = 0,8 m (Kameralage an der Laternenspitze einige dm unsicher) - wie drehkoerper_aus_fotos
MIN_SEKTOREN = 2         # ... aus mind. 2 verschiedenen Blickrichtungs-Sektoren (V3-Rezept: "verschiedene Richtungen"; 1 Sektor = keine Gegenrichtung)
MAD_K = 3.0              # Ausreisser: |x - Median| > 3 x 1,4826 x MAD (3 Sigma einer Normalverteilung)
TOL_Z = 0.10             # Mindesttoleranz Hoehe: 2 Zeilen des 5-cm-Rasters (bei MAD ~0 wuerde sonst jede Rasterstufe zum Ausreisser)
TOL_R_REL = 0.05         # Mindesttoleranz Radius: 5 % (Breitenstreuung guter Fotos 2-3 %, laterne_aus_fotos BAUCH_ANTEIL)
SPRUNG = 1.3             # Krempe: Breite > 1,3 x Pfostensilhouette (laterne_aus_fotos.zonen_aus_profil)
KREMPE_FENSTER = 0.6     # Krempenkante im Fenster 0,6 m ueber dem Sprung (Krempe selbst 0,1-0,3 m hoch, Schuerze darunter)
BAUCH_AB = 0.25          # Bauch mind. 0,25 m ueber der Krempe ...
BAUCH_BIS = 3.0          # ... hoechstens 3 m (Haubenhoehe Dachreiter 1-3 m)
HALS_ANTEIL = 0.35       # Haubenende: erste Hoehe ueber dem Bauch unter 35 % der Bauchbreite (laterne_aus_fotos.zonen_ab_krempe)
KNAUF_FENSTER = 1.0      # Knauf im 1 m ueber dem Haubenende
KNAUF_DELLE = 0.85       # ... nur als Knauf, wenn darunter eine Einschnuerung < 85 % seiner Breite liegt (sonst Nadel/Haubenrest)
KNAUF_EL_MAX = 30.0      # 06.12.2026 (AF-SPITZE): Knaufhoehe nur aus FLACHEN Blicken - ein Ring vom Radius r erscheint von unten um +-r sin(e) hoeher/tiefer; bei e <= 30 Grad
                         # ist das <= r/2 und von der Hoehe trennbar (Schwabentor: 1548xx e 13-14 Grad FWHM 0,32 m einig; von 40-55 Grad 0,24-0,48 m)
KNAUF_FWHM = 0.5         # Knaufhoehe = Hoehe, in der die Breite ueber der halben Hoehe zwischen Grund (Hals/Nadel) und Knaufmaximum liegt (Halbwertsbreite, kantensymmetrisch)
NADEL_LUECKE = 3         # Spitze: Luecken bis 3 Zeilen (0,15 m) in der Nadel ueberbruecken (Mischpixel)
# Krempenplatte: im Foto 1-3 px (nicht messbar) -> Druckmindestmass (MINMM x SCALE, wie bauteile/schweben_pruefen), ANNAHME im Beleg
KREMPE_DICKE = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
FORM_A = (1.5, 2.0, 2.5, 3.0, 4.0)      # Rechenraster der Schweifung r = r_h + (r_b - r_h) (1 - t^a)^b: a = Schulter (gross = voll), b = Spitze (>1 = konkav, Zwiebel)
FORM_B = (1.0, 1.5, 2.0, 2.5, 3.0)
# 09.12.2026 (G2, Abweichungsfinder 07.12. #1 bzw. 09.12. #4 West z 47,8, Lesart Plan "Zwiebel zu voll"): Unterteil Fuss -> Bauch als Superellipse
# r = r_f + (r_b - r_f) (1 - (1 - t)^p)^(1/p) (p = 2 = Viertelellipse wie bisher). Raster fuer p aus den Fotos GEMESSEN UND VERWORFEN: an 31 Fotos (Kurzkette 181526)
# besser (Median |Modell-Foto| 0,0707 -> 0,0651 m, 19/31), aber die Fotos sind UNEINIG - die steilen (e 33-53 Grad, Krempe verdeckt den Unterteil) wollen ihn
# schmaler (p 1,3), das unabhaengige flache Foto IMG_20261128_114655 und das Kantenbild zeigen ihn VOLLER (Modell dort 4-10 cm zu schmal, mit p 1,3 bis 20 cm).
# Regel "Fotos uneinig -> nicht bauen": p bleibt 2, bis Fotos den Unterteil frei sehen (flache Blicke in der Auswahl). Raster erweitern = nur FORM_U aendern.
FORM_U = (2.0,)          # Kandidaten p (Probe: (0.7, 1.0, 1.3, 1.6, 2.0, 2.5, 3.0)); p = 1 gerade Flanke, < 1 eingezogen, > 2 voller
# GLEICHSTAND (gleiche Klasse): min() ueber ein Raster nahm bei gleichem Restfehler den ERSTEN Rasterwert - ein Parameter, den ein Foto nicht sieht (Haubenfuss
# hinter der Krempe, von unten), landete so stumm am Rasterrand und gewann die Mehrheit. Jetzt: Rasterwerte mit Restfehler <= Minimum + GLEICH_M sind gleich gut;
# sind das mehr als GLEICH_ANTEIL des Rasters, gibt dieses Foto fuer den Parameter KEINE Stimme (nicht beobachtbar), sonst zaehlt die Mitte der Gleichen.
GLEICH_M = 0.002         # 2 mm mittlerer Halbbreitenfehler: < 1/10 px bei 50 px/m, Mittel ueber >= 20 Zeilen (Rauschen je Zeile ~1 px)
GLEICH_ANTEIL = 0.5      # mehr als die Haelfte des Rasters gleich gut = vom Foto nicht unterscheidbar
HAUBE_SICHT_M = 0.03     # Haube bildet die Kante, wenn das Foto dort >= 3 cm (1-2 px bei 40-60 px/m) breiter ist als Pfosten + Krempe allein (Vorhersage)
N_RUND = 48              # wie bauteile.N_RUND
# 17.12.2026 P-W "Zwiebel facettiert" (eigene Sichtpruefung 3D-Seite k224400/k004231): laterne_profil gab 12 Stuetzpunkte (n_fuss 4, n_schweif 7, Abstand 0,22-0,28 m)
# - Sehne gegen die Viertelellipse am Fuss bis 0,17 m daneben, Knicke bis 29 Grad zwischen den Ringen. Jetzt so viele Stuetzpunkte, dass jede Sehne hoechstens
# PROFIL_PFEIL neben der gemessenen Kurve liegt: 1/20 Druckmindestmass (3,5 mm real = 0,04 mm H0, unter der Schichthoehe 0,05 mm).
PROFIL_PFEIL = KREMPE_DICKE / 20.0
# 17.12.2026 P-W "Teller unter der Zwiebel falsch herum": die Krempe war als SCHUERZE vom Rahmen (z_rahmen, r Pfosten) schraeg hinauf zur Kante gebaut = Trichter
# (oben breiter) - eine nie gemessene Form. Probe (Synthese je Foto mit Oberseiten-Hut 0..0,5 m und Untersicht-Abfall 0..1, Gleichstand-Regel; Diff
# /media/oem/rcdaten/tmp/laterne_1217/hut_probe.diff): aus Silhouetten NICHT bestimmbar - synthetisch wahr flach -> 0,5, Hut 0,25 -> 0, Hut tauscht mit dem
# Unterteil (p 0,7: Hut 0,15-0,30 statt 0); echt Hut 0,45 am Rasterrand. Darum keine erfundene Schraege mehr: Krempe = Platte KREMPE_DICKE auf der gemessenen
# Kantenhoehe (Untersicht flach, Pfosten tragen bis dorthin); Neigung von Ober-/Untersicht offen (Fleck + Fotoauftrag, Innenkanten aus flachen Fotos).
# 17.12.2026 (spaeter, P-W Krempe): Bau 'flach' im Bestenliste-Tor ROT -> bauteile.laterne baut wieder die Schuerze. P1-L: die Vorhersage hier folgt dem Bau
# (KREMPE_FORM, im Block 'krempe_form'); Neigung bleibt offen (Fotoauftrag). 'flach' nur, wenn ein Messblock es belegt.
KREMPE_FORMEN = ("schuerze", "flach")
KREMPE_FORM = "schuerze"


def wahl(kand):
    """kand: [(restfehler, wert), ...] in Rasterreihenfolge -> (wert, beobachtbar). Gleich gute Werte (Rest <= Minimum + GLEICH_M) -> mittlerer davon statt des
    ersten (Rasterrand); beobachtbar = False, wenn mehr als GLEICH_ANTEIL des Rasters gleich gut ist (das Foto unterscheidet die Werte nicht)."""
    if not kand: return None, False
    m = min(k[0] for k in kand); gl = [k[1] for k in kand if k[0] <= m + GLEICH_M]
    return gl[(len(gl) - 1) // 2], len(gl) <= GLEICH_ANTEIL * len(kand)


def unterteil(t, p):
    """Formfunktion Fuss -> Bauch (t 0..1 -> 0..1): Superellipse (1 - (1 - t)^p)^(1/p); p = 2 Viertelellipse."""
    return max(0.0, 1.0 - (1.0 - min(max(t, 0.0), 1.0)) ** p) ** (1.0 / p)


def sektor(az): return int((float(az) % 360.0) // SEKTOR)


def mehrheit(werte, tol_min):
    """werte {foto: x} -> dict(wert [Median der Mehrheit | None bei < MIN_FOTOS], mad, n, fotos, weg [Ausreisser])."""
    w = {k: float(v) for k, v in werte.items() if v is not None and np.isfinite(v)}
    if not w: return dict(wert=None, mad=None, n=0, fotos=[], weg=[])
    x = np.array(list(w.values())); med = float(np.median(x)); mad = float(np.median(np.abs(x - med)))
    g = max(MAD_K * 1.4826 * mad, tol_min); gut = {k: v for k, v in w.items() if abs(v - med) <= g + 1e-12}; weg = sorted(k for k in w if k not in gut)
    if len(gut) < MIN_FOTOS: return dict(wert=None, mad=round(mad, 4), n=len(gut), fotos=sorted(gut), weg=weg, grund=f"nur {len(gut)} einige Fotos (verlangt {MIN_FOTOS})")
    xs = np.array(list(gut.values())); m2 = float(np.median(xs))
    return dict(wert=m2, mad=round(float(np.median(np.abs(xs - m2))), 4), n=len(gut), fotos=sorted(gut), weg=weg)


def silh_faktor(n, phase, az):
    """Sichtbare Halbbreite eines regelmaessigen n-Ecks (Umkreis 1, Ecke 0 bei phase) aus Blickrichtung az = max |sin(az - alpha_k)|; n None = Kreis (1)."""
    if not n: return 1.0
    a = np.radians(phase + np.arange(n) * 360.0 / n); return float(np.max(np.abs(np.sin(math.radians(az) - a))))


def querschnitt_aus_breiten(breiten, n_kand=(4, 8, 12), phase_fest=None, phase_schritt=1.0):
    """breiten {foto: (az, halbbreite)} -> dict(art 'rund'|'n-eck', n, phase, R [Umkreis], streu_rund, streu_eck, t, besser).
    Je Hypothese (Kreis bzw. n-Eck in Lage phase) der Umkreis je Foto = Halbbreite / Silhouettenfaktor; Restfehler je Foto = |Umkreis - Median| / Median.
    n-Eck nur mit FOTOBELEG wie drehkoerper_aus_fotos.querschnitt_synthese: in >= MIN_FAMILIE Fotos kleinerer Restfehler als rund UND gepaarter t-Wert >= t_grenze
    (keine eigene Schwelle; Kreis = keine Eckenzahl belegt)."""
    if len(breiten) < MIN_FOTOS: return dict(art="rund", n=None, phase=0.0, R=None, grund=f"nur {len(breiten)} Fotos")
    az = np.array([v[0] for v in breiten.values()], float); w = np.array([v[1] for v in breiten.values()], float)
    def rest(R): m = float(np.median(R)); return np.abs(R - m) / max(m, 1e-9), m
    e0, m0 = rest(w); best = None
    for n in n_kand:
        for ph in ([phase_fest] if phase_fest is not None else np.arange(0.0, 360.0 / n, phase_schritt)):
            e, m = rest(w / np.array([silh_faktor(n, ph, a) for a in az]))
            if best is None or np.median(e) < np.median(best[0]): best = (e, n, float(ph), m)
    d = e0 - best[0]; t = float(d.mean() / max(d.std(ddof=1), 1e-9) * math.sqrt(len(d))) if len(d) > 1 else 0.0; besser = int((d > 0).sum())
    erg = dict(streu_rund=round(1.4826 * float(np.median(e0)), 4), streu_eck=round(1.4826 * float(np.median(best[0])), 4), bestes_n=best[1], t=round(t, 2), t_grenze=t_grenze(len(d)), besser=besser)
    if besser >= MIN_FAMILIE and t >= t_grenze(len(d)): return dict(erg, art="n-eck", n=best[1], phase=best[2], R=best[3])
    return dict(erg, art="rund", n=None, phase=0.0, R=m0)


# ---- Profil aus Punkten (Vektor) --------------------------------------------------------------------------------------------------------------------
def haube_profil(P, dz=0.05):
    """Runder Teil (Haube, Hals, Knauf, Nadel) als (zs, rs) aus den Punkten P: fuss (z, r) -> bauch (z, r) Viertelellipse, bauch -> hals Schweifung (1 - t^a)^b,
    hals -> knauf (Kugel um knauf), Nadel bis spitze (r 0,03 -> 0,01; im Bau auf Druckmindestmass)."""
    zf, rf = P["fuss"]; zb, rb = P["bauch"]; zh, rh = P["hals"]; a, b = P.get("form") or (2.0, 1.5); pu = float(P.get("form_u") or 2.0)
    zs = []; rs = []
    for z in np.arange(zf, zb, dz):
        t = (z - zf) / max(zb - zf, 1e-6); zs.append(z); rs.append(rf + (rb - rf) * unterteil(t, pu))
    for z in np.arange(zb, zh, dz):
        t = (z - zb) / max(zh - zb, 1e-6); zs.append(z); rs.append(rh + (rb - rh) * max(0.0, 1 - t ** a) ** b)
    zs.append(zh); rs.append(rh); z_ob = zh
    if P.get("knauf"):
        # 06.12.2026 (AF-SPITZE): Knauf als DREHELLIPSOID - waagrechte Halbachse rn (Breite), senkrechte cn = P['knauf_c'] (Halbwertshoehe flacher Fotos); ohne Messung Kugel
        zn, rn = P["knauf"]; cn = float(P.get("knauf_c") or rn)
        if zn - cn > zh + 1e-3: zs.append(zn - cn); rs.append(min(rh, 0.6 * rn))
        for z in np.arange(max(zn - cn, zh) + dz / 4, zn + cn, min(dz / 2, cn / 6)): zs.append(z); rs.append(rn * math.sqrt(max(0.0, 1.0 - ((z - zn) / cn) ** 2)))
        z_ob = zn + cn
    if P.get("spitze") and P["spitze"] > z_ob + dz: zs += [z_ob + 1e-3, P["spitze"]]; rs += [0.03, 0.01]
    o = np.argsort(zs, kind="stable"); zs = np.array(zs)[o]; rs = np.array(rs)[o]; k = np.r_[True, np.diff(zs) > 1e-6]
    return zs[k], np.maximum(rs[k], 0.0)


def laterne_teile(P, r_pfosten_silh=None):
    """Teile fuer die Silhouetten-Vorhersage: [(zs, rs, n | None, phase)]. Pfosten (als Silhouette rund r_pfosten_silh bis z_rahmen), Krempe (n-Eck) in der
    Form P['krempe_form'] (Standard KREMPE_FORM) - DIESELBE Form, die bauteile.laterne baut -, Haube rund."""
    T = []; zk, Rk = P["krempe"]; zr = P["z_rahmen"]; nk, phk = P.get("n_krempe"), float(P.get("phase_krempe") or 0.0)
    # 17.12.2026 P1-L: die Vorhersage MUSS die gebaute Krempenform zeigen. P-W stellte hier auf 'flach' um, der Bau blieb (Bestenliste-Tor) bei der Schuerze ->
    # Synthese passte Fussradius/Krempe an eine nie gebaute Form an (Fussradius 0,317 -> 0,823 m, MAD 0,063 -> 0,443 m, kurz_20261217_081022) und der
    # gebaute Haubenfuss wurde zu voll (Bestenliste z 48,5/49,0 SCHLECHTER als main1206d und Vorlauf). Eine Quelle: KREMPE_FORM, im Block 'krempe_form'.
    if krempe_form(P) == "flach":
        if r_pfosten_silh: T.append((np.array([zr - 1.5, max(zr, zk)]), np.array([r_pfosten_silh, r_pfosten_silh]), None, 0.0))
        T.append((np.array([zk, zk + KREMPE_DICKE]), np.array([Rk, Rk]), nk, phk))
    else:                                                        # Schuerze Rahmen -> Kante + Platte (bauteile.laterne Standard)
        # 17.12.2026 P1-L Register (tools/test_mess_gleich_bau.py, MM88): bauteile.laterne setzt auf die Pfosten den RAHMEN (Dicke deck = Pfostenbreite, Umkreis
        # r_pfosten + b/2 ~ r_pfosten_silh) und beginnt die Schuerze erst an dessen Oberkante. Ohne 'rahmen_dicke' begann die Vorhersage die Schuerze am Rahmen
        # UNTEN -> bis 0,21 m breiter als gebaut (z 48,1). Mit Feld: Rahmen + Schuerze wie gebaut.
        d_r = float(P.get("rahmen_dicke") or 0.0); zr1 = min(zr + d_r, zk - 1e-3) if zk > zr + 1e-3 else zr
        if r_pfosten_silh: T.append((np.array([zr - 1.5, zr1]), np.array([r_pfosten_silh, r_pfosten_silh]), None, 0.0))
        r0 = r_pfosten_silh or 0.5 * Rk
        if zk > zr + 1e-3: T.append((np.array([zr1, zk, zk + KREMPE_DICKE]), np.array([r0, Rk, Rk]), nk, phk))
        else: T.append((np.array([zk, zk + KREMPE_DICKE]), np.array([Rk, Rk]), nk, phk))
    zs, rs = haube_profil(P); T.append((zs, rs, P.get("n_haube"), float(P.get("phase_haube") or 0.0))); return T


def krempe_form(P):
    """Krempenform eines Punkte-dicts/Blocks: 'schuerze' (Standard, = bauteile.laterne ohne Beleg) oder 'flach'."""
    f = (P or {}).get("krempe_form") or KREMPE_FORM
    if f not in KREMPE_FORMEN: raise ValueError(f"krempe_form {f!r} unbekannt (erlaubt {KREMPE_FORMEN})")
    return f


def vorhersage(B, A, zs, rs, quer):
    """Silhouette (l, r) des Drehteils im Foto B (Gitter B['zg']) - drehkoerper_aus_fotos.silhouette_vorhersage."""
    return silhouette_vorhersage(B, A, np.asarray(zs, float), np.asarray(rs, float), quer)


def vorhersage_breite(B, A, P, r_pfosten_silh=None, nur_rund=False, ohne_haube=False):
    """Halbbreite je Zeile von B['zg'] fuer die ganze Laterne aus den Punkten P (NaN = nichts); ohne_haube: nur Pfosten + Krempe (Haube = letztes Teil)."""
    l = np.full(len(B["zg"]), np.inf); r = np.full(len(B["zg"]), -np.inf)
    T = laterne_teile(P, r_pfosten_silh)
    for zs, rs, n, ph in (T[:-1] if ohne_haube else T):
        if nur_rund and n: continue
        lp, rp = vorhersage(B, A, zs, rs, querschnitt_einheit(n, ph, m=48))
        l = np.fmin(l, np.where(np.isfinite(lp), lp, np.inf)); r = np.fmax(r, np.where(np.isfinite(rp), rp, -np.inf))
    w = (r - l) / 2; w[~(np.isfinite(l) & np.isfinite(r))] = np.nan; return w


# ---- direkte Punkte je Foto ------------------------------------------------------------------------------------------------------------------------
def halbbreite(B):
    """Halbbreite je Zeile (symmetrisch: zentrierte Silhouetten haben l = -w, r = w; sonst (r - l) / 2)."""
    l, r = np.asarray(B["l"], float), np.asarray(B["r"], float); w = (r - l) / 2; w[~(np.isfinite(l) & np.isfinite(r))] = np.nan; return w


def _inneres_max(z, w, z0, z1):
    sel = np.where((z >= z0 - 1e-9) & (z <= z1 + 1e-9) & np.isfinite(w))[0]
    if len(sel) < 3: return None
    i = sel[int(np.argmax(w[sel]))]
    if i == sel[-1] or i == sel[0]: return None              # Rand des Fensters = kein Maximum (Profil steigt weiter)
    return int(i)


def halbwert(z, w, i_n, i_unten):
    """Halbwertshoehe des Knaufs (Maximum i_n) in EINEM Foto: Grund = max(Einschnuerung darunter, Nadel/Himmel darueber), Schwelle Grund + KNAUF_FWHM x (Max - Grund),
    Durchgang = Mitte zwischen den Zeilen ueber/unter der Schwelle. -> (z_unten, z_oben, Schwelle als Anteil der Knaufbreite) | None (Rand erreicht/Luecke)."""
    j = i_n
    while j + 1 < len(z) and np.isfinite(w[j + 1]) and w[j + 1] <= w[j] + 0.005 and z[j + 1] - z[i_n] < 1.0: j += 1     # oberer Fuss (Nadel)
    wo = w[j] if np.isfinite(w[j]) else 0.0
    if j + 1 < len(z) and not np.isfinite(w[j + 1]): wo = 0.0                                                     # ueber dem Knauf Himmel (keine Nadel gesehen)
    g = max(float(w[i_unten]), float(wo)); s = g + KNAUF_FWHM * (float(w[i_n]) - g)
    if w[i_n] - g < 0.02: return None
    def kreuz(i, d):
        while 0 <= i + d < len(z) and np.isfinite(w[i + d]) and w[i + d] >= s: i += d
        if not (0 <= i + d < len(z)) or not np.isfinite(w[i + d]): return None
        return float(0.5 * (z[i] + z[i + d]))          # Zeilenmitte zwischen letzter Zeile ueber und erster unter der Schwelle: Zeilen sind Band-Werte (5 cm),
                                                       # lineare Interpolation ueber eine steile Knaufkante schaetzte die Hoehe im Test um 50 % zu gross
    lo, hi = kreuz(i_n, -1), kreuz(i_n, 1)
    return (lo, hi, s / float(w[i_n])) if lo is not None and hi is not None else None


def knauf_c(halb, r, el):
    """Senkrechte Halbachse c eines Drehellipsoids (waagrecht r) aus der Halbwertshoehe (lo, hi, f) bei Hoehenwinkel el [Grad]: scheinbare Halbachse
    h = (hi - lo) / (2 sqrt(1 - f^2)) (Ellipsen-Umriss, Schwelle f als Anteil der Knaufbreite), h^2 = c^2 cos^2 e + r^2 sin^2 e. -> c | None."""
    f = min(float(halb[2]) if len(halb) > 2 else KNAUF_FWHM, 0.95)
    h = (halb[1] - halb[0]) / (2.0 * math.sqrt(1.0 - f * f)); e = math.radians(abs(float(el)))
    q = h * h - (r * math.sin(e)) ** 2
    return math.sqrt(q) / math.cos(e) if q > 0 else None


def punkte_direkt(z, w, z_pf_oben, w_pf):
    """Direkte Punkte EINES Fotos (Rohhoehen der Kamera): dict krempe/bauch/knauf -> (z, halbbreite), spitze -> z, ende -> z (Haubenende 35 %)."""
    z = np.asarray(z, float); w = np.asarray(w, float); out = {}
    j = next((i for i in range(len(z)) if z[i] >= z_pf_oben - 0.2 and np.isfinite(w[i]) and w[i] > SPRUNG * w_pf), None)
    if j is None: return out
    ik = _inneres_max(z, w, z[j], z[j] + KREMPE_FENSTER)
    if ik is not None: out["krempe"] = (float(z[ik]), float(w[ik]))
    zk = z[ik] if ik is not None else z[j]
    ib = _inneres_max(z, w, zk + BAUCH_AB, zk + BAUCH_BIS)
    if ib is None: return out
    out["bauch"] = (float(z[ib]), float(w[ib]))
    ie = next((i for i in range(ib, len(z)) if np.isfinite(w[i]) and w[i] < HALS_ANTEIL * w[ib]), None)
    if ie is None: return out
    out["ende"] = float(z[ie])
    im = ie                                                    # Einschnuerung: vom Haubenende aufwaerts, solange die Breite faellt (Rauschen 1 cm)
    while im + 1 < len(z) and np.isfinite(w[im + 1]) and w[im + 1] <= w[im] + 0.01: im += 1
    sel = np.where((z > z[im]) & (z <= z[im] + KNAUF_FENSTER) & np.isfinite(w))[0]
    if len(sel) >= 3:
        i_n = sel[int(np.argmax(w[sel]))]
        if w[im] < KNAUF_DELLE * w[i_n] and i_n != sel[-1]:
            out["knauf"] = (float(z[i_n]), float(w[i_n]))
            hb = halbwert(z, w, i_n, im)
            if hb: out["knauf_halbwert"] = hb
    top = None; leer = 0
    for i in range(ie, len(z)):
        if np.isfinite(w[i]) and w[i] > 0: top = float(z[i]); leer = 0
        else:
            leer += 1
            if leer > NADEL_LUECKE: break
    if top is not None: out["spitze"] = top
    return out


# ---- Synthese je Foto ------------------------------------------------------------------------------------------------------------------------------
def _rest(B, A, P, band, r_pf, maske=None):
    wp = vorhersage_breite(B, A, P, r_pf); wm = halbbreite(B); sel = (B["zg"] >= band[0]) & (B["zg"] <= band[1])
    if maske is not None: sel = sel & maske
    gm = np.isfinite(wm) & sel; gp = np.isfinite(wp) & sel
    e = np.where(gm & gp, np.abs(wm - wp), np.where(gm, wm, np.where(gp, wp, np.nan)))[gm | gp]
    return float(np.mean(e)) if len(e) else np.inf


def synthese_foto(B, A, P0, r_pf, runden=2):
    """Verdeckte/perspektivisch verschobene Punkte fuer EIN Foto (zg schon um dz verschoben) durch Synthese: Krempe (z, Umkreis; n-Eck-Ecken ausserhalb der
    Achsenebene erscheinen von unten um d tan(e) versetzt), Haubenfuss r, Hals (z, r), Schweifung (a, b). Koordinatenabstieg auf dem Raster, Restfehler der
    Halbbreiten im Band Rahmen..Bauch bzw. Bauch..Knauf. -> dict(krempe=(z, R), hals=(z, r), form=(a, b), fuss_r, rest)."""
    P = dict(P0); zb, rb = P["bauch"]; zn = P["knauf"][0] - P["knauf"][1] if P.get("knauf") else (P.get("spitze") or zb + 3.0) - 0.5
    b_oben = (zb, (P["knauf"][0] if P.get("knauf") else zn + 0.3)); b_unten = (P["z_rahmen"], zb)
    zh_grid = np.arange(zb + 0.5, zn + 1e-6, 0.05); rh_grid = np.arange(0.04, 0.32, 0.02); rf_grid = np.linspace(0.2, 1.0, 17) * rb
    zk_grid = np.arange(P["z_rahmen"] + 0.05, zb - 0.3 + 1e-6, 0.05); Rk_grid = np.arange(0.6, 1.5001, 0.025) * rb
    if len(zh_grid) == 0 or len(zk_grid) == 0: return None
    def fuss(P_): return (P_["krempe"][0] + KREMPE_DICKE, P_["fuss"][1])
    P.setdefault("form_u", FORM_U[0] if len(FORM_U) == 1 else 2.0); sicht = {}
    def w(name, kand):                                       # Rasterwahl mit Gleichstand-Regel; Sichtbarkeit je Parameter aus der letzten Runde
        v, ok = wahl(kand); sicht[name] = ok; return v
    for _ in range(runden):
        P["krempe"] = (w("krempe_z", [(_rest(B, A, dict(P, krempe=(z, P["krempe"][1]), fuss=fuss(dict(P, krempe=(z, 0)))), b_unten, r_pf), z) for z in zk_grid]), P["krempe"][1]); P["fuss"] = fuss(P)
        P["krempe"] = (P["krempe"][0], w("krempe_r", [(_rest(B, A, dict(P, krempe=(P["krempe"][0], R)), b_unten, r_pf), R) for R in Rk_grid]))
        # Haubenunterteil nur in den Zeilen, in denen die HAUBE die Fotokante bildet: Foto-Halbbreite > Pfosten + Krempe allein (Vorhersage) + HAUBE_SICHT_M.
        # Von steil unten verdeckt die Krempe den Unterteil; dort stimmte sonst ein Krempenfehler ueber Fussradius/Form ab (09.12.: steile Fotos "Unterteil zu breit",
        # flache "zu schmal"). Keine Zeile -> alle Rasterwerte gleich gut -> keine Stimme (Gleichstand-Regel). (Probe 09.12.: Maske aus der Modellgeometrie statt
        # aus dem Foto - Median |Modell-Foto| 0,0675 statt 0,0654 m, Fuss schmaler als das unabhaengige flache Foto 114655 - verworfen.)
        mh_ = halbbreite(B) > np.nan_to_num(vorhersage_breite(B, A, P, r_pf, ohne_haube=True), nan=0.0) + HAUBE_SICHT_M
        P["fuss"] = (P["fuss"][0], w("fuss_r", [(_rest(B, A, dict(P, fuss=(P["fuss"][0], r)), b_unten, r_pf, mh_), r) for r in rf_grid]))
        P["form_u"] = w("form_u", [(_rest(B, A, dict(P, form_u=p), b_unten, r_pf, mh_), p) for p in FORM_U]) if len(FORM_U) > 1 else FORM_U[0]
        P["hals"] = (w("hals_z", [(_rest(B, A, dict(P, hals=(z, P["hals"][1])), b_oben, r_pf), z) for z in zh_grid]), P["hals"][1])
        P["hals"] = (P["hals"][0], w("hals_r", [(_rest(B, A, dict(P, hals=(P["hals"][0], r)), b_oben, r_pf), r) for r in rh_grid]))
        P["form"] = w("form", [(_rest(B, A, dict(P, form=(a, b)), b_oben, r_pf), (a, b)) for a in FORM_A for b in FORM_B])
    return dict(krempe=P["krempe"], hals=P["hals"], form=P["form"], fuss_r=P["fuss"][1], form_u=P["form_u"], sicht=sicht,
                rest=round(_rest(B, A, P, (b_unten[0], b_oben[1]), r_pf), 4))


# ---- Gesamtablauf -------------------------------------------------------------------------------------------------------------------------------
def punkte_laterne(beob, A, z_pfosten_oben, r_pfosten_silh, n_krempe=4, phase_krempe=0.0, log=None, rahmen_dicke=None):
    """beob: Fotos dict(nr, C, az, A0, zg [Kamerahoehen], l, r [Silhouette in der Achsenebene], optional el, schlecht [Grund]). -> Block 'profil_punkte'."""
    A = np.asarray(A, float); weg = {}; D = {}
    for B in beob:
        if B.get("A0") is None: B["A0"] = A
    for B in beob:
        if B.get("schlecht"): weg[B["nr"]] = B["schlecht"]; continue
        D[B["nr"]] = punkte_direkt(np.asarray(B["zg"], float), halbbreite(B), z_pfosten_oben, r_pfosten_silh)
    erg = dict(quelle="tools/drehprofil_punkte.py: Profilpunkte je Foto (Farbsilhouette in der Achsenebene, SfM-Kameras), Mehrheit/MAD; Hals/Schweifung durch Synthese je Foto",
               fotos_weg=weg, gueltig=False)
    def mh(k, i, tol, nur=None):
        return mehrheit({nr: d[k][i] if isinstance(d[k], tuple) else d[k] for nr, d in D.items() if k in d and (nur is None or nr in nur)}, tol)
    # 1. Hoehen der direkten (robusten) Punkte -> Mehrheit, Hoehenversatz je Foto, Fotos mit falscher Kamera raus, Mehrheit neu.
    #    Die Krempe zaehlt hier NICHT: ihre n-Eck-Ecken liegen ausserhalb der Achsenebene und erscheinen von unten um d tan(e) versetzt -> Synthese (Schritt 2).
    ROB = ("bauch", "knauf", "spitze")
    for runde in range(2):
        Hz = {k: mh(k, 0, TOL_Z) for k in ROB}
        dz = {}
        for nr, d in D.items():
            ab = [(d[k][0] if isinstance(d[k], tuple) else d[k]) - Hz[k]["wert"] for k in Hz if k in d and Hz[k]["wert"] is not None]
            if ab: dz[nr] = float(np.median(ab))
        neu = {nr: f"Hoehenversatz {v:+.2f} m > {DZ_MAX} (Kameralage)" for nr, v in dz.items() if abs(v) > DZ_MAX}
        if not neu: break
        weg.update(neu); D = {nr: d for nr, d in D.items() if nr not in neu}
    # Breiten: Foto mit Fremdkoerper/falscher Breite -> Mehrheit der Bauchbreiten (rund oder n-Eck nach Querschnitt)
    by = {B["nr"]: B for B in beob}
    br_b = {nr: (by[nr]["az"], d["bauch"][1]) for nr, d in D.items() if "bauch" in d}
    Qb = querschnitt_aus_breiten(br_b)
    if os.environ.get("DREHPROFIL_NUR_RUND") == "1" and Qb.get("art") != "rund":          # A/B-Probe: Querschnitt rund erzwingen (Foto-F1 rund gegen n-Eck)
        Qb = dict(Qb, art="rund", n=None, phase=0.0, R=float(np.median([v[1] for v in br_b.values()])), probe="DREHPROFIL_NUR_RUND=1 (A/B)")
    Rb = mehrheit({nr: w / silh_faktor(Qb.get("n"), Qb.get("phase", 0.0), az) for nr, (az, w) in br_b.items()}, TOL_R_REL * (Qb.get("R") or 1.0))
    for nr in Rb["weg"]: weg[nr] = f"Bauchbreite weicht ab (Mehrheit {Rb['wert']})"
    D = {nr: d for nr, d in D.items() if nr not in Rb["weg"]}
    Hz = {k: mh(k, 0, TOL_Z) for k in ROB}
    Rn = mh("knauf", 1, 0.02)
    sek = sorted({sektor(by[nr]["az"]) for nr in D})
    fehlt = [k for k in ("bauch", "spitze") if Hz[k]["wert"] is None] + (["Bauchbreite"] if Rb["wert"] is None else [])
    Qk = dict(art="n-eck" if n_krempe else "rund", n=n_krempe, phase=float(phase_krempe or 0.0), quelle="ANNAHME: Krempe hat Eckenzahl und Lage der Pfosten")
    erg.update(sektoren=sek, querschnitt_haube=Qb, querschnitt_krempe=Qk, fotos=sorted(D))
    if len(D) < MIN_FOTOS or fehlt or len(sek) < MIN_SEKTOREN:
        erg["grund"] = "; ".join(([f"nur {len(D)} Fotos (verlangt {MIN_FOTOS})"] if len(D) < MIN_FOTOS else []) + ([f"ohne Mehrheit: {', '.join(fehlt)}"] if fehlt else [])
                                 + ([f"nur {len(sek)} Richtung(en) (Sektoren {sek}, verlangt {MIN_SEKTOREN})"] if len(sek) < MIN_SEKTOREN else []))
        erg["punkte_roh"] = {k: v for k, v in Hz.items()}; return erg
    dzf = {}
    for nr, d in D.items():
        ab = [(d[k][0] if isinstance(d[k], tuple) else d[k]) - Hz[k]["wert"] for k in Hz if k in d and Hz[k]["wert"] is not None]
        dzf[nr] = round(float(np.median(ab)), 3) if ab else 0.0
    # Hoehen der robusten Punkte REGISTRIERT (Rohhoehe - Hoehenversatz des Fotos): Kameralage-Fehler streuen sonst jeden Punkt um einige dm (MAD 0,3-0,4 m roh)
    Hz_roh = Hz
    # Kleine Teile (Knauf, Nadelspitze) nur aus NAHEN Fotos (V3-Rezept "frontal/nah"): eine 3-cm-Nadel verschwindet bei wenigen px/m im Mischpixel (nur verlieren,
    # nie erfinden) - px/m >= Median der Fotos, sofern davon >= MIN_FOTOS bleiben.
    pp_ = {nr: by[nr].get("ppm") for nr in D if by[nr].get("ppm")}
    nah = {nr for nr, v in pp_.items() if v >= float(np.median(list(pp_.values())))} if len(pp_) >= 2 * MIN_FOTOS else set(D)
    Hz = {k: mehrheit({nr: (d[k][0] if isinstance(d[k], tuple) else d[k]) - dzf[nr] for nr, d in D.items() if k in d and (k == "bauch" or nr in nah)}, TOL_Z) for k in ROB}
    for k in ROB:
        if Hz[k]["wert"] is None: Hz[k] = Hz_roh[k]
    if nah != set(D): Rn = mehrheit({nr: d["knauf"][1] for nr, d in D.items() if "knauf" in d and nr in nah}, 0.02) if sum(1 for nr in nah if "knauf" in D[nr]) >= MIN_FOTOS else Rn
    erg["nah_fotos"] = sorted(nah)
    zk0 = mh("krempe", 0, TOL_Z)["wert"]; zb_ = Hz["bauch"]["wert"]
    zk0 = zk0 if zk0 is not None and z_pfosten_oben < zk0 < zb_ - 0.3 else (z_pfosten_oben + zb_ - 0.3) / 2
    P0 = dict(z_rahmen=float(z_pfosten_oben), rahmen_dicke=rahmen_dicke, krempe=(zk0, Rb["wert"]), krempe_form=KREMPE_FORM, n_krempe=Qk.get("n"), phase_krempe=Qk.get("phase", 0.0), n_haube=Qb.get("n"), phase_haube=Qb.get("phase", 0.0),
              bauch=(zb_, Rb["wert"]), spitze=Hz["spitze"]["wert"], form=(2.0, 1.5),
              knauf=(Hz["knauf"]["wert"], Rn["wert"]) if Hz["knauf"]["wert"] is not None and Rn["wert"] is not None else None)
    P0["fuss"] = (P0["krempe"][0] + KREMPE_DICKE, 0.7 * P0["bauch"][1])
    P0["hals"] = (((P0["knauf"][0] - P0["knauf"][1]) if P0["knauf"] else P0["spitze"] - 0.5) - 0.1, 0.1)
    # 2. Synthese je Foto (Rohhoehen um dz verschoben): Krempe, Haubenfuss, Hals, Schweifung
    S = {}
    for nr in D:
        B = dict(by[nr]); B["zg"] = np.asarray(B["zg"], float) - dzf[nr]
        s_ = synthese_foto(B, A, P0, r_pfosten_silh)
        if s_: S[nr] = s_
        if log: log(f"  {nr}: dz {dzf[nr]:+.2f} {s_}")
    # 09.12.2026 GLEICHSTAND: je Parameter stimmen nur Fotos, die ihn SEHEN (synthese_foto 'sicht'); sehen ihn < MIN_FOTOS, Mehrheit ueber alle als benannte ANNAHME
    unbeob = []
    def ms(name, f, tol):
        seh = {nr: f(s) for nr, s in S.items() if (s.get("sicht") or {}).get(name, True)}
        if len(seh) >= MIN_FOTOS: return mehrheit(seh, tol)
        unbeob.append(f"{name} ({len(seh)} von {len(S)} Fotos sehen ihn)"); return mehrheit({nr: f(s) for nr, s in S.items()}, tol)
    Mk_z = ms("krempe_z", lambda s: s["krempe"][0], TOL_Z); Mk_r = ms("krempe_r", lambda s: s["krempe"][1], TOL_R_REL * Rb["wert"])
    Mh_z = ms("hals_z", lambda s: s["hals"][0], TOL_Z); Mh_r = ms("hals_r", lambda s: s["hals"][1], 0.03)
    Ma = ms("form", lambda s: s["form"][0], 0.5); Mb = ms("form", lambda s: s["form"][1], 0.5)
    Mf = ms("fuss_r", lambda s: s["fuss_r"], TOL_R_REL * Rb["wert"]); Mu = ms("form_u", lambda s: s.get("form_u", 2.0), 0.3)
    # Knauf-Hoehe (senkrechte Halbachse) wie Knauf-Breite nur aus NAHEN Fotos (kleines Teil), sonst aus allen; ohne Mehrheit -> Kugel (ANNAHME im Beleg)
    # Knauf-Hoehe (senkrechte Halbachse): Halbwertshoehe je Foto, nur flache Blicke (KNAUF_EL_MAX), Mehrheit/MAD; zu wenige -> Kugel (ANNAHME im Beleg)
    Sk = {nr: knauf_c(d["knauf_halbwert"], Rn["wert"], by[nr]["el"]) for nr, d in D.items()
          if d.get("knauf_halbwert") and by[nr].get("el") is not None and abs(float(by[nr]["el"])) <= KNAUF_EL_MAX and Rn["wert"]}
    Mc = mehrheit(Sk, TOL_R_REL) if P0["knauf"] else None
    if Mc is not None and Mc["wert"] is None and not Mc.get("grund"): Mc["grund"] = f"keine Fotos mit Hoehenwinkel <= {KNAUF_EL_MAX:g} Grad"
    syn_fehlt = [n_ for n_, m in (("Krempe z", Mk_z), ("Krempe r", Mk_r), ("Hals z", Mh_z), ("Hals r", Mh_r), ("Schweifung a", Ma), ("Schweifung b", Mb), ("Fussradius", Mf), ("Unterteil p", Mu)) if m["wert"] is None]
    def pk(mz, mr=None):
        d = dict(z=round(mz["wert"], 3), n=mz["n"], mad=mz["mad"], fotos=mz["fotos"], weg=mz["weg"])
        if mr is not None: d.update(r=round(mr["wert"], 3), n_r=mr["n"], mad_r=mr["mad"], weg=sorted(set(mz["weg"]) | set(mr["weg"])))
        return d
    punkte = dict(bauch=pk(Hz["bauch"], Rb), spitze=pk(Hz["spitze"]))
    if P0["knauf"]:
        punkte["knauf"] = pk(Hz["knauf"], Rn)
        if Mc and Mc["wert"] is not None: punkte["knauf"].update(c=round(Mc["wert"], 3), n_c=Mc["n"], mad_c=Mc["mad"])
        else: punkte["knauf"]["c_grund"] = "ANNAHME: Knauf Kugel (senkrechte Halbachse ohne Mehrheit: " + str((Mc or {}).get("grund") or "keine Messung") + f", Fotos <= {KNAUF_EL_MAX:g} Grad)"
    if not syn_fehlt:
        punkte["krempe"] = pk(Mk_z, Mk_r); punkte["hals"] = pk(Mh_z, Mh_r)
        punkte["fuss"] = dict(z=round(Mk_z["wert"] + KREMPE_DICKE, 3), r=round(Mf["wert"], 3), n=Mf["n"], mad=Mf["mad"], fotos=Mf["fotos"], weg=Mf["weg"])
        punkte["form"] = dict(a=Ma["wert"], b=Mb["wert"], n=min(Ma["n"], Mb["n"]), u=Mu["wert"], n_u=Mu["n"], mad_u=Mu["mad"])
    erg.update(punkte=punkte, registrierung=dzf, synthese={nr: dict(krempe=[round(s["krempe"][0], 3), round(s["krempe"][1], 3)], hals=[round(s["hals"][0], 3), round(s["hals"][1], 3)],
                                                                      form=list(s["form"]), fuss_r=round(s["fuss_r"], 3), form_u=s.get("form_u"),
                                                                      unsichtbar=sorted(k for k, v in (s.get("sicht") or {}).items() if not v), rest=s["rest"]) for nr, s in S.items()},
               krempe_dicke=KREMPE_DICKE, z_rahmen=float(z_pfosten_oben), krempe_form=KREMPE_FORM, rahmen_dicke=rahmen_dicke,
               annahmen=[f"ANNAHME: Krempenplatte {KREMPE_DICKE} m dick (im Foto nicht aufgeloest), Form '{KREMPE_FORM}' in Messung UND Bau - Neigung von Ober-/Untersicht aus Silhouetten nicht bestimmbar (17.12.2026), offen: Fotoauftrag",("ANNAHME: Haube Superellipse Fuss -> Bauch (1 - (1 - t)^p)^(1/p), Schweifung (1 - t^a)^b Bauch -> Hals (Formbeiwerte p, a, b aus den Fotos)" if len(FORM_U) > 1 else
                          f"ANNAHME: Haube Fuss -> Bauch Superellipse mit festem p {FORM_U[0]:g} (Viertelellipse; p aus den Fotos uneinig: steil schmaler, flach voller - 09.12.2026), Schweifung (1 - t^a)^b Bauch -> Hals (a, b aus den Fotos)"),
                         f"ANNAHME: Haubenfuss auf der Krempenplatte (z Krempe + {KREMPE_DICKE})", Qk["quelle"]]
                       + [f"ANNAHME: {u} - von den Fotos nicht unterscheidbar, Mehrheit ueber alle (Gleichstand-Regel: Mitte der gleich guten Rasterwerte)" for u in unbeob])
    if syn_fehlt: erg["grund"] = f"Synthese ohne Mehrheit: {', '.join(syn_fehlt)}"; return erg
    erg["gueltig"] = True; erg["grund"] = None
    erg["profil"] = [[round(float(z), 3), round(float(r), 3)] for z, r in zip(*laterne_profil(erg))]
    return erg


def punkte_als_P(blk):
    """Block 'profil_punkte' -> Punkte-dict fuer haube_profil/laterne_teile."""
    p = blk["punkte"]
    return dict(z_rahmen=blk.get("z_rahmen"), rahmen_dicke=blk.get("rahmen_dicke"), krempe=(p["krempe"]["z"], p["krempe"]["r"]), krempe_form=blk.get("krempe_form"), n_krempe=(blk.get("querschnitt_krempe") or {}).get("n"),
                phase_krempe=(blk.get("querschnitt_krempe") or {}).get("phase", 0.0), n_haube=(blk.get("querschnitt_haube") or {}).get("n"),
                phase_haube=(blk.get("querschnitt_haube") or {}).get("phase", 0.0), fuss=(p["fuss"]["z"], p["fuss"]["r"]), bauch=(p["bauch"]["z"], p["bauch"]["r"]),
                hals=(p["hals"]["z"], p["hals"]["r"]), form=(p["form"]["a"], p["form"]["b"]), knauf=(p["knauf"]["z"], p["knauf"]["r"]) if p.get("knauf") else None,
                knauf_c=(p.get("knauf") or {}).get("c"), spitze=p["spitze"]["z"], form_u=p["form"].get("u") or 2.0)


def pfeil_stuetzen(f, pfeil, n_fein=4000):
    """Stuetzpunkte t in [0, 1] der ebenen Kurve f(t) -> (z, r), so dass jede Sehne hoechstens 'pfeil' (m) neben der Kurve liegt (Douglas-Peucker auf einer feinen
    Abtastung; Anfang/Ende immer dabei). Generisch fuer jedes Drehprofil."""
    t = np.linspace(0.0, 1.0, n_fein); Q = np.array([f(x) for x in t], float); keep = np.zeros(len(t), bool); keep[[0, -1]] = True; st = [(0, len(t) - 1)]
    while st:
        i, j = st.pop()
        if j <= i + 1: continue
        d = Q[j] - Q[i]; L = float(np.hypot(*d)); v = Q[i + 1:j] - Q[i]
        e = np.abs(v[:, 0] * d[1] - v[:, 1] * d[0]) / L if L > 1e-12 else np.hypot(v[:, 0], v[:, 1])
        k = int(np.argmax(e))
        if e[k] > pfeil: m_ = i + 1 + k; keep[m_] = True; st += [(i, m_), (m_, j)]
    return t[keep]


def laterne_profil(blk, pfeil=None):
    """Vektor-Profil der Haube (Fuss .. Hals) als Stuetzpunkte (z, r) fuer bauteile.laterne: Unterteil Fuss -> Bauch und Schweifung Bauch -> Hals so dicht, dass jede
    Sehne hoechstens pfeil (Standard PROFIL_PFEIL) neben der gemessenen Kurve liegt (17.12.2026; vorher fest 12 Punkte = sichtbare Facetten)."""
    P = punkte_als_P(blk); zf, rf = P["fuss"]; zb, rb = P["bauch"]; zh, rh = P["hals"]; a, b = P["form"]; pu = float(P.get("form_u") or 2.0)
    pf = PROFIL_PFEIL if pfeil is None else float(pfeil)
    fu = lambda t: (zf + t * (zb - zf), rf + (rb - rf) * unterteil(t, pu)); fs = lambda t: (zb + t * (zh - zb), rh + (rb - rh) * max(0.0, 1 - t ** a) ** b)
    out = [fu(t) for t in pfeil_stuetzen(fu, pf)[:-1]] + [fs(t) for t in pfeil_stuetzen(fs, pf)]
    z = np.array([p[0] for p in out]); r = np.array([p[1] for p in out]); return z, r


# ---- 29.11.2026 HAUBE EINES RUNDKOERPERS (Treppentuermchen) aus EINSEITIGEN Silhouetten -------------------------------------------------------------
# Anlass: Nutzer 29.11. 18:27 (Stand 1129a): Tuermchen mit glattem Kegel und kleiner Spitze. Die Haube kam aus der Sehstrahl-Huelle (rund_aus_huelle: k-kleinster
# Wert je Hoehe), also aus dem Foto mit dem SCHMALSTEN Umriss je Zeile - eine Volumenschranke, keine Punkte. Hier wie bei der Laterne: Punkte je Foto, Mehrheit/MAD.
# Das Tuermchen steht vor der Turmwand: je Foto ist meist nur EINE Seite gegen Himmel messbar (l = -inf bzw. r = +inf = Seite nicht messbar) -> Vergleich je Seite.
HAUBE_FORM_A = (1.0, 1.5, 2.0, 3.0)                 # r = r_h + (r_f - r_h) (1 - t^a)^b: a = 1, b > 1 geschweift (unten ausgestellt), b < 1 gebaucht, a > 1 Schulter
HAUBE_FORM_B = (0.6, 0.8, 1.0, 1.3, 1.6, 2.0, 2.5)
HAUBE_TRAUFE_BAND = 0.6   # Traufe je Foto: groesste Breite im Band +-0,6 m um die Huellen-Traufe (Ueberstand/Traufbrett, Kamerahoehe einige dm unsicher)
HAUBE_N = (6, 8, 12, 16)  # Eckenzahlen fuer den t-Test gegen rund (Haube eines Treppentuermchens: Schiefer-/Kupferfelder)
HAUBE_DZ = 0.15          # Profilpunkte alle 0,15 m (Haube 2 m = 14 Punkte; Fotoaufloesung 2-5 cm/px, Vektorprofil statt Raster)
HAUBE_TOL_R = 0.05       # Mindesttoleranz Radius je Hoehe 5 cm (MAD ~0 bei gleichen Rasterwerten)
HAUBE_HALS_R = 0.12      # Hals: Profil endet, wenn r nicht mehr faellt und <= 12 cm (darueber Stange/Kugel als Aufsatz)
AUFSATZ_FENSTER = 1.5     # Kugel/Knauf/Fahne: abgesetzter Koerper bis 1,5 m ueber der Haubenoberkante (Stange dazwischen unter der Kantenaufloesung)


def einseitig_breite(B):
    """Halbbreite je Zeile aus den MESSBAREN Seiten (|l| bzw. r endlich), Mittel beider, wenn beide messbar; NaN = keine Seite messbar oder Himmel an der Achse."""
    l, r = np.asarray(B["l"], float), np.asarray(B["r"], float); A = np.where(np.isfinite(l), -l, np.nan); Bv = np.where(np.isfinite(r), r, np.nan)
    with np.errstate(invalid="ignore"): return np.nanmean(np.c_[A, Bv], 1) if len(l) else np.zeros(0)


def traufbrett_dicke():
    """Dicke des Traufbretts, das bauteile.kegeldach_teile UNTER den Haubenfuss setzt (Druckmindestmass MINMM x SCALE) - EINE Quelle fuer Messung und Bau (P1-L)."""
    return float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0


UNTERBAU_TIEFE = 1.0    # B: Unterbau der Haubenvorhersage bis 1 m unter den Fuss (Synthese-Band reicht 0,4 m + Fuss-Suche 0,3 m darunter)


def haube_profil_punkte(P, dz=0.05):
    """Haube Fuss (z_f, r_f) -> Hals (z_h, r_h) mit Schweifung (a, b) als (zs, rs).
    P['unterbau'] (P1-L 17.12.2026, Messmodell = Baumodell): mit dem Traufbrett (traufbrett_dicke() unter dem Fuss, Radius r_f) wie bauteile.kegeldach_teile;
    den Schaft darunter liefert unterbau_teil (rund, eigener Querschnitt)."""
    zf, rf = P["fuss"]; zh, rh = P["hals"]; a, b = P["form"]; zs = np.arange(zf, zh, dz)
    t = (zs - zf) / max(zh - zf, 1e-6); rs = rh + (rf - rh) * np.maximum(0.0, 1 - t ** a) ** b
    if P.get("unterbau"):
        return np.r_[zf - traufbrett_dicke(), zs, zh], np.r_[rf, rs, rh]
    if P.get("schaft"):                                                    # Schaft darunter (nur fuer die Silhouetten-Vorhersage: Zeilen unter dem Fuss)
        return np.r_[zf - 1.5, zf - 1e-3, zs, zh], np.r_[P["schaft"], P["schaft"], rs, rh]
    return np.r_[zs, zh], np.r_[rs, rh]


def unterbau_teil(P):
    """GEBAUTER Schaft unter dem Haubenfuss (P['unterbau'] = Schaftprofil [[z, r], ...] wie bauteile.drehkoerper_aus_wolkenrest es baut): Profilhoehen unter
    z_fuss - Traufbrett, oben mit dem letzten Radius bis an das Traufbrett (schaft_aus_profil, z_oben = Brett-Unterkante + 5 mm). -> (zs, rs) | None.
    P1-L 17.12.2026: vorher sagte die Synthese einen glatten Schaft r_schaft voraus, gebaut wurden Kranz (r 1,945) und Kerbe (r 1,36) unter der Traufe."""
    U = P.get("unterbau")
    if not U: return None
    zf = float(P["fuss"][0] if P.get("fuss") else P["profil"][0][0]); zb = zf - traufbrett_dicke()
    pts = sorted((float(p[0]), float(p[1])) for p in U if float(p[0]) < zb - 1e-6)
    if not pts: return None
    z0 = zf - UNTERBAU_TIEFE; zs = np.array([p[0] for p in pts]); rs = np.array([p[1] for p in pts])
    keep = zs >= z0
    zz = np.r_[([z0] if zs[0] < z0 else []), zs[keep], zb + 0.005]; rr = np.r_[([float(np.interp(z0, zs, rs))] if zs[0] < z0 else []), rs[keep], rs[-1]]
    return zz, rr


QUER_RUND = querschnitt_einheit(None, m=48)


def haube_teile(P):
    """MESSMODELL der Haube als Teile [(zs, rs, 'haube' | 'rund')]: Haube (Profil aus fuss/hals/form oder - Register-Pruefung - das gemessene P['profil'] [[z, r]])
    samt Traufbrett, Schaft darunter (unterbau_teil bzw. glatter Schaft P['schaft']). Dieselbe Vorhersage, die synthese_haube anpasst."""
    if P.get("profil"):
        pr = np.asarray(P["profil"], float)[:, :2]; zs, rs = pr[:, 0], pr[:, 1]
        if P.get("unterbau"): zs, rs = np.r_[zs[0] - traufbrett_dicke(), zs], np.r_[rs[0], rs]
        elif P.get("schaft"): zs, rs = np.r_[zs[0] - 1.5, zs[0] - 1e-3, zs], np.r_[P["schaft"], P["schaft"], rs]
    else: zs, rs = haube_profil_punkte(P)
    T = [(zs, rs, "haube")]; U = unterbau_teil(P)
    if U is not None: T.append((U[0], U[1], "rund"))
    return T


def haube_vorhersage(B, A, P, quer):
    """Silhouette (l, r) der GEBAUTEN Haube (Haube + Traufbrett im Querschnitt quer, Schaft rund) bzw. ohne unterbau wie bisher."""
    lp = rp = None
    for zs, rs, art in haube_teile(P):
        l_, r_ = silhouette_vorhersage(B, A, zs, rs, quer if art == "haube" else QUER_RUND)
        lp, rp = (l_, r_) if lp is None else (np.fmin(lp, l_), np.fmax(rp, r_))
    return lp, rp


def _rest_einseitig(B, A, P, band, quer):
    """Mittlere Abweichung gemessene - vorhergesagte Kante je MESSBARER Seite in den Zeilen von band; Zeile nur in Messung oder nur in Vorhersage = ganze Breite."""
    lp, rp = haube_vorhersage(B, A, P, quer); sel = (B["zg"] >= band[0]) & (B["zg"] <= band[1]); e = []
    for m, p, sg in ((np.asarray(B["l"], float), lp, -1), (np.asarray(B["r"], float), rp, 1)):
        gm = np.isfinite(m) & sel; gp = np.isfinite(p) & sel
        ok_seite = ~np.isinf(m) & sel                                         # +-inf = Seite nicht messbar -> kein Beitrag; NaN = Himmel an der Achse (Vorhersage dort = zu hoch)
        both = gm & gp; e += list(np.abs(m[both] - p[both])); e += list(np.abs(m[gm & ~gp])); e += list(np.abs(p[gp & ~gm & ok_seite]))
    return float(np.mean(e)) if e else np.inf


def synthese_haube(B, A, P0, quer, runden=2):
    """Haubenpunkte EINES Fotos durch Synthese (perspektivisch richtig: von unten liegt der Umriss einer sich verjuengenden Haube hoeher/breiter als das Profil):
    Fussradius, Hals (z, r), Schweifung (a, b). -> dict oder None."""
    P = dict(P0); zf, rf = P["fuss"]; zt = P["top"]; band = (zf - 0.4, zt)
    zh_grid = np.arange(zf + 0.5, zt + 1e-6, 0.05); rh_grid = np.array([0.0, 0.04, 0.08, 0.12, 0.18, 0.25, 0.35]); rf_grid = rf * np.linspace(0.85, 1.15, 13)
    zf_grid = zf + np.arange(-0.3, 0.301, 0.05)      # die direkte Traufe liegt von unten gesehen zu hoch (Vorderkante des Traufrings erscheint hoeher, Rezept L31)
    if len(zh_grid) == 0: return None
    R = lambda **kw: _rest_einseitig(B, A, dict(P, **kw), band, quer)
    for _ in range(runden):
        # Hals-Hoehe und Schweifung GEMEINSAM (gekoppelt: tiefer Hals + volle Schulter ~ hoher Hals + starke Schweifung), dann Fuss (z, r) GEMEINSAM
        _, zh_, ab_ = min((R(hals=(z, P["hals"][1]), form=(a, b)), z, (a, b)) for z in zh_grid[::2] for a in HAUBE_FORM_A for b in HAUBE_FORM_B)
        P["hals"] = (zh_, P["hals"][1]); P["form"] = ab_
        P["hals"] = (P["hals"][0], min((R(hals=(P["hals"][0], r)), r) for r in rh_grid if r < P["fuss"][1])[1])
        P["fuss"] = min((R(fuss=(z, r)), (z, r)) for z in zf_grid for r in rf_grid)[1]
    return dict(fuss_z=P["fuss"][0], fuss_r=P["fuss"][1], hals=P["hals"], form=P["form"], rest=round(_rest_einseitig(B, A, P, band, quer), 4))


def punkte_direkt_haube(z, w, himmel, z_t0, ab_luecke=NADEL_LUECKE):
    """Direkte Punkte eines Fotos: traufe (z, w) = groesste Breite im Band um die Huellen-Traufe; top = letzte Zeile mit Koerper vor > ab_luecke Zeilen HIMMEL AN DER
    ACHSE (himmel = l und r NaN; nur so ist die Oberkante 'frei' - ohne bestaetigten Himmel darueber steht etwas dahinter, kein top); aufsatz (z, w) = abgesetzter
    Koerper bis AUFSATZ_FENSTER ueber top, oben wieder Himmel (Kugel/Knauf auf einer Stange unter der Kantenaufloesung)."""
    out = {}; z = np.asarray(z, float); w = np.asarray(w, float); himmel = np.asarray(himmel, bool)
    sel = np.where((np.abs(z - z_t0) <= HAUBE_TRAUFE_BAND) & np.isfinite(w))[0]
    if len(sel) < 3: return out
    i_t = sel[int(np.argmax(w[sel]))]; out["traufe"] = (float(z[i_t]), float(w[i_t]))
    # Haubenende (top) = erste Zeile ueber Traufe + 0,5 m mit Himmel an der Achse oder Breite <= HAUBE_HALS_R (Stange/Hals: duenner als die Kantenaufloesung,
    # im Foto mal da, mal nicht - darum NICHT das letzte Koerperpixel). 'Frei' nur, wenn bis AUFSATZ_FENSTER darueber bestaetigter Himmel an der Achse folgt.
    top = None
    for i in range(i_t, len(z)):
        if z[i] < z[i_t] + 0.5: continue
        if himmel[i] or (np.isfinite(w[i]) and w[i] <= HAUBE_HALS_R): top = i; break
    if top is None: return out
    oben = [i for i in range(top, len(z)) if z[i] <= z[top] + AUFSATZ_FENSTER + 0.5]
    lauf = 0; frei = False
    for i in oben:
        lauf = lauf + 1 if himmel[i] else 0
        if lauf > ab_luecke: frei = True; break
    if not frei: return out
    out["top"] = float(z[top])
    # Aufsatz (Kugel/Knauf): Breite > HAUBE_HALS_R ueber dem Haubenende, bis AUFSATZ_FENSTER, oben wieder Himmel (abgeschlossener Koerper)
    k = [i for i in oben if z[top] < z[i] <= z[top] + AUFSATZ_FENSTER and not himmel[i] and np.isfinite(w[i]) and w[i] > HAUBE_HALS_R]
    if k and any(himmel[j] for j in range(k[-1] + 1, min(len(z), k[-1] + 2 + ab_luecke))):
        i_k = k[int(np.argmax(w[k]))]; out["aufsatz"] = (float(z[i_k]), float(w[i_k]))
    return out


def punkte_haube(beob, A, z_t0, r_t0, log=None, n_kand=HAUBE_N, r_schaft=None, unterbau=None):
    """beob: Fotos aus rund_aus_huelle (dict nr, C, az, A0, zg, l, r [+-inf = Seite nicht messbar], ppm); A Achse; z_t0/r_t0 = Huellen-Traufe (nur Suchmitte).
    unterbau (P1-L): gebautes Schaftprofil [[z, r], ...] - die Synthese sagt dann Schaft + Traufbrett so voraus, wie bauteile sie baut (sonst glatter Schaft r_schaft).
    -> Block 'haube_punkte' (gueltig, punkte mit Fotozahl/MAD, querschnitt, profil [z, r], aufsatz, Fotos, messmodell)."""
    A = np.asarray(A, float); by = {B["nr"]: B for B in beob}; D = {}; weg = {}
    for B in beob:
        d = punkte_direkt_haube(B["zg"], einseitig_breite(B), np.isnan(np.asarray(B["l"], float)) & np.isnan(np.asarray(B["r"], float)), z_t0)
        if "traufe" in d and "top" in d: D[B["nr"]] = d
        else: weg[B["nr"]] = "Silhouette oben nicht frei (kein Himmel an der Achse ueber der Haube) oder keine Traufe gegen Himmel"
    erg = dict(quelle="tools/drehprofil_punkte.punkte_haube: Punkte je Foto aus einseitigen Farbsilhouetten gegen Himmel (rund_aus_huelle, SfM-Kameras), Mehrheit/MAD; "
                      "Hals/Schweifung/Fussradius durch Synthese je Foto (perspektivisch abgebildet)", gueltig=False, fotos_weg=weg)
    # 1. Hoehen: Traufe und Oberkante je Foto -> Mehrheit; Hoehenversatz je Foto (Kameralage) = Median der Abweichungen
    for _ in range(2):
        Mt = mehrheit({nr: d["traufe"][0] for nr, d in D.items()}, TOL_Z); Mo = mehrheit({nr: d["top"] for nr, d in D.items()}, TOL_Z)
        if Mt["wert"] is None or Mo["wert"] is None: break
        # Hoehenversatz nur aus der OBERKANTE (Punkt auf der Achse): die direkte Traufhoehe haengt vom Blickwinkel ab (Traufring von unten hoeher), das ist Perspektive,
        # kein Kamerafehler - die Synthese bildet sie ab
        dzf = {nr: float(d["top"] - Mo["wert"]) for nr, d in D.items()}
        neu = {nr: f"Hoehenversatz {v:+.2f} m > {DZ_MAX} (Kameralage)" for nr, v in dzf.items() if abs(v) > DZ_MAX}
        if not neu: break
        weg.update(neu); D = {nr: d for nr, d in D.items() if nr not in neu}
    sek = sorted({sektor(by[nr]["az"]) for nr in D})
    if len(D) < MIN_FOTOS or len(sek) < MIN_SEKTOREN or Mt["wert"] is None or Mo["wert"] is None:
        erg["grund"] = f"{len(D)} Fotos mit Traufe+Oberkante (verlangt {MIN_FOTOS}), Sektoren {sek} (verlangt {MIN_SEKTOREN})"; return erg
    dzf = {nr: round(float(d["top"] - Mo["wert"]), 3) for nr, d in D.items()}
    # 2. Querschnitt aus den Traufbreiten je Blickrichtung (n-Eck nur mit gepaartem t-Test)
    Q = querschnitt_aus_breiten({nr: (by[nr]["az"], d["traufe"][1]) for nr, d in D.items()}, n_kand=n_kand)
    if os.environ.get("DREHPROFIL_NUR_RUND") == "1" and Q.get("art") != "rund": Q = dict(Q, art="rund", n=None, phase=0.0, probe="DREHPROFIL_NUR_RUND=1 (A/B)")
    quer = querschnitt_einheit(Q.get("n"), Q.get("phase", 0.0), m=48)
    Rt = mehrheit({nr: d["traufe"][1] / silh_faktor(Q.get("n"), Q.get("phase", 0.0), by[nr]["az"]) for nr, d in D.items()}, TOL_R_REL * r_t0)
    for nr in Rt["weg"]: weg[nr] = f"Traufbreite weicht ab (Mehrheit {Rt['wert']})"
    D = {nr: d for nr, d in D.items() if nr not in Rt["weg"]}
    if Rt["wert"] is None: erg["grund"] = "Traufradius ohne Mehrheit"; return erg
    # 3. Synthese je Foto (registriert): Fussradius, Hals, Schweifung
    P0 = dict(fuss=(Mt["wert"], Rt["wert"]), hals=(Mo["wert"] - 0.2, 0.08), form=(1.0, 1.0), top=Mo["wert"], schaft=r_schaft); S = {}
    if unterbau: P0["unterbau"] = [[float(p[0]), float(p[1])] for p in unterbau]
    erg["messmodell"] = dict(unterbau="gebautes Schaftprofil + Traufbrett" if unterbau else f"glatter Schaft r {r_schaft}", traufbrett=round(traufbrett_dicke(), 3) if unterbau else None)
    for nr in D:
        B = dict(by[nr]); B["zg"] = np.asarray(B["zg"], float) - dzf[nr]; s_ = synthese_haube(B, A, P0, quer)
        if s_: S[nr] = s_
        if log: log(f"  {nr}: dz {dzf[nr]:+.2f} {s_}")
    Mf = mehrheit({nr: s["fuss_r"] for nr, s in S.items()}, TOL_R_REL * Rt["wert"]); Mfz = mehrheit({nr: s["fuss_z"] for nr, s in S.items()}, TOL_Z); Mhz = mehrheit({nr: s["hals"][0] for nr, s in S.items()}, TOL_Z)
    Mhr = mehrheit({nr: s["hals"][1] for nr, s in S.items()}, 0.03); Ma = mehrheit({nr: s["form"][0] for nr, s in S.items()}, 0.5); Mb = mehrheit({nr: s["form"][1] for nr, s in S.items()}, 0.3)
    Mk = mehrheit({nr: d["aufsatz"][0] - dzf[nr] for nr, d in D.items() if "aufsatz" in d}, TOL_Z); Mkr = mehrheit({nr: d["aufsatz"][1] for nr, d in D.items() if "aufsatz" in d}, 0.03)
    def pk(m, nm): return dict(wert=None if m["wert"] is None else round(m["wert"], 3), n=m["n"], mad=m["mad"], fotos=m["fotos"], weg=m["weg"], name=nm)
    punkte = dict(traufe_z=pk(Mt, "Traufe z (direkt)"), traufe_r=pk(Rt, "Traufradius (Umkreis, direkt)"), oberkante=pk(Mo, "Oberkante (direkt)"), fuss_z=pk(Mfz, "Fuss/Traufe z (Synthese)"), fuss_r=pk(Mf, "Fussradius (Synthese)"),
                  hals_z=pk(Mhz, "Hals z (Synthese)"), hals_r=pk(Mhr, "Hals r (Synthese)"), form_a=pk(Ma, "Schweifung a"), form_b=pk(Mb, "Schweifung b"),
                  aufsatz_z=pk(Mk, "Aufsatz/Kugel z (direkt)"), aufsatz_r=pk(Mkr, "Aufsatz/Kugel r (direkt)"))
    erg.update(punkte=punkte, querschnitt=Q, sektoren=sek, fotos=sorted(D), registrierung=dzf, synthese={nr: dict(s, hals=[round(s["hals"][0], 3), round(s["hals"][1], 3)]) for nr, s in S.items()})
    fehlt = [k for k in ("fuss_z", "fuss_r", "hals_z") if punkte[k]["wert"] is None]
    if fehlt: erg["grund"] = "Synthese ohne Mehrheit: " + ", ".join(fehlt); return erg
    # PROFILPUNKTE je Hoehe: Hals/Schweifung sind gekoppelt (tiefer Hals + volle Schulter ~ hoher Hals + starke Schweifung) - Mehrheit je PARAMETER mischt Fotos zu
    # einer Form, die kein Foto zeigt. Darum je Foto seine Synthese-Kurve r(z) und je Hoehe (Raster HAUBE_DZ ab dem Mehrheits-Fuss) Mehrheit/MAD ueber die Fotos.
    zf0 = Mfz["wert"]; zz = np.arange(zf0, max(s["hals"][0] for s in S.values()) + 1e-6, HAUBE_DZ); PP = []
    for z in zz:
        w_ = {}
        for nr, s in S.items():
            if z > s["hals"][0] + 1e-6: w_[nr] = float(s["hals"][1]); continue
            t = (z - s["fuss_z"]) / max(s["hals"][0] - s["fuss_z"], 1e-6)
            w_[nr] = float(s["hals"][1] + (s["fuss_r"] - s["hals"][1]) * max(0.0, 1 - max(t, 0.0) ** s["form"][0]) ** s["form"][1]) if t >= 0 else float(s["fuss_r"])
        m = mehrheit(w_, max(HAUBE_TOL_R, TOL_R_REL * float(np.median(list(w_.values())))))
        if m["wert"] is None: break
        PP.append(dict(z=round(float(z), 3), r=round(m["wert"], 3), n=m["n"], mad=m["mad"]))
    for i in range(1, len(PP)): PP[i]["r"] = min(PP[i]["r"], PP[i - 1]["r"])              # Haube verjuengt sich (Guard bauteile.kegeldach_teile)
    while len(PP) > 2 and PP[-1]["r"] <= PP[-2]["r"] + 1e-6 and PP[-2]["r"] <= HAUBE_HALS_R: PP.pop()   # flaches Ende = Hals erreicht
    if len(PP) < 3: erg["grund"] = f"nur {len(PP)} Profilhoehen mit Mehrheit"; return erg
    erg["profil_punkte"] = PP
    zs = np.array([q["z"] for q in PP]); rs = np.array([q["r"] for q in PP]); P = dict(fuss=(zs[0], rs[0]), hals=(zs[-1], rs[-1]))
    erg["profil"] = [[float(z), float(r)] for z, r in zip(zs, rs)]
    Mhz = dict(Mhz, wert=float(zs[-1]))
    # Formfamilie aus der FORM (nicht aus a/b - verschiedene a/b geben fast gleiche Kurven): Radius auf halber Haubenhoehe gegen die Gerade Fuss-Hals
    from rund_aus_huelle import FAMILIE_TOL
    zm = (P["fuss"][0] + P["hals"][0]) / 2; rm = float(np.interp(zm, zs, rs)); rg = (P["fuss"][1] + P["hals"][1]) / 2
    erg["familie"] = "geschweift" if rm < (1 - FAMILIE_TOL) * rg else "gebaucht" if rm > (1 + FAMILIE_TOL) * rg else "kegel"
    erg["r_halbe_hoehe"] = round(rm, 3); erg["r_gerade"] = round(rg, 3)
    erg["aufsatz"] = []
    if Mk["wert"] is not None and Mkr["wert"] is not None and Mk["wert"] > Mhz["wert"]:
        erg["aufsatz"] = [dict(art="stange", z0=round(Mhz["wert"], 3), z1=round(Mk["wert"], 3), r=None, hinweis="ANNAHME: Stange Hals -> Kugel, Radius = Druckmindestmass (im Foto unter der Kantenaufloesung)"),
                          dict(art="kugel", z=round(Mk["wert"], 3), r=round(Mkr["wert"], 3), z_oben=round(Mk["wert"] + Mkr["wert"], 3), n=min(Mk["n"], Mkr["n"]))]
    elif Mo["wert"] > Mhz["wert"] + 0.15:
        erg["aufsatz"] = [dict(art="stange", z0=round(Mhz["wert"], 3), z1=round(Mo["wert"], 3), r=None, z_oben=round(Mo["wert"], 3),
                               hinweis="Oberkante ueber dem Hals in der Mehrheit gesehen, keine Kugel belegt; Radius = Druckmindestmass")]
    erg["gueltig"] = True; erg["grund"] = None
    return erg


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("roh", help="Rohdatei aus laterne_aus_fotos.py --roh"); ap.add_argument("--aus"); ap.add_argument("--n_krempe", type=int, default=None)
    ap.add_argument("--phase_krempe", type=float, default=None)
    ap.add_argument("--rahmen_dicke", type=float, default=None, help="Probe P1-L: Rahmendicke ueber den Pfosten (= Pfostenbreite, wie bauteile.laterne baut); Standard aus (gepaart schlechter)")
    a = ap.parse_args(argv)
    R = json.load(open(a.roh)); A = np.array(R["achse"], float)
    beob = []
    if R.get("punkte_beob"):                                                          # laterne_aus_fotos --roh ab 29.11.2026: Rohhoehen, zentriert, mit Fotoguete
        for B in R["punkte_beob"]:
            w = np.array([np.nan if v is None else v for v in B["w"]], float)
            beob.append(dict(B, zg=np.array(B["zg"], float), l=-w, r=w, A0=A))
    for B in ([] if beob else R["beob"]):
        zg = np.array(B["zg"], float) - float(B.get("dz") or 0.0)
        beob.append(dict(B, zg=zg, l=np.array([np.nan if v is None else v for v in B["l"]], float), r=np.array([np.nan if v is None else v for v in B["r"]], float), A0=A))
    Pf = R.get("pfosten") or {}
    Z0 = R.get("Z_med") or R["Z0"]
    erg = punkte_laterne(beob, A, Z0["z_pfosten_oben"], Z0["r_pfosten_silh"], n_krempe=a.n_krempe or Pf.get("n") or 4,
                         phase_krempe=a.phase_krempe if a.phase_krempe is not None else float(Pf.get("phase") or 0.0), log=print,
                         rahmen_dicke=a.rahmen_dicke or None)
    print(json.dumps({k: v for k, v in erg.items() if k in ("gueltig", "grund", "punkte", "querschnitt_haube", "querschnitt_krempe", "fotos_weg", "sektoren")}, indent=1, ensure_ascii=False))
    if a.aus: json.dump(erg, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return 0 if erg["gueltig"] else 4


if __name__ == "__main__":
    sys.exit(main())
