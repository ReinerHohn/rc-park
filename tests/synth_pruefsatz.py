#!/usr/bin/env python3
"""synth_pruefsatz.py - SYNTHETISCHER PRUEFSATZ "GLEICHE ARTEN" (03.12.2026, Etappe Synthetik-Vorhersagekraft, Nutzer 03.12.: die Synthetik soll
die ECHTE Trefferquote vorhersagen, Abweichung <= ~10 Prozentpunkte; Memory project-ziel-synthetik-vorhersagekraft).

Warum (Bestandsaufnahme Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md 'Pruefsatz angleichen'): der echte Pruefsatz
(tools/testdaten/befund_pruefsatz.json) erkennt seine 11 Nutzerbefunde ueber ARTEN und GEPAART gegen V3/Bestand (Bauart, F1-Rueckgang, Einzelteil-
Familien), die Synthetik (schleife_vorhersage.py) pflanzte nur 10/20/30-cm-Verschiebungen ein und zaehlte selbst -> 29-57 % gegen echt 82-91 %.

Hier dieselben ARTEN mit derselben VERTEILUNG und demselben URTEILSWEG:
  Szene  TURM in der geeichten Welt (wie schleife_vorhersage: EIN MATERIAL Streuung 6, Mauerwerk Fuge 20, Bautoleranz 0,02 m, Lage 0,1 Grad,
         unmodellierte Kleinform 4 je Bauteil): Tuer mit Gewaende, 2 Fenster, Uhr mit 12 Ziffern + 2 Zeigern, Galerie mit 6 Konsolen, Ortsteine
         links/rechts, Gesims, Traufkasten-Ring, Walmdach mit Laterne + Spitze, Ecktuermchen mit Haube. Zonen = Bauteilgruppen + Einzelteile
         'gruppe~teil' (wie endmodell_tor.einzelteil_zonen; Familienkorrektur in rueckprojektion.familie).
  Modelle REFERENZ (= V3, richtiges Modell) und drei STAENDE wie im echten Satz (gleiche Fehler je Stand wie dort):
         Stand A (wie k1129a): Haube als Kegel (form), Traufkasten offen (bauart), Ziffern/Zeiger zu klein (feinteil), Laterne 0,6 m zu niedrig
                 (fehlt), Ortsteine rechts oben 2 m fehlen (fehlt), Ortsteine links 0,9 m zu hoch (erfunden)
         Stand B (wie z1122zf): Dach 1,3 m zu hoch (dach_hoch), Tueroeffnung kleiner (rueckschritt), siebte Konsole dicht neben k3 (erfunden)
         Stand C (wie k1129d): Ziffern/Zeiger zu klein, andere Variante (feinteil), Tuernische flach ohne Gewaende (rueckschritt)
         = 11 Befunde je Welt, Arten: fehlt 2, form 1, bauart 1, feinteil 2, erfunden 2, dach_hoch 1, rueckschritt 2 (echt ebenso, ECHT_ART).
  Messung je Zone und Foto mit dem Code von teil_fotoform/foto_diff: Modellkanten foto_diff.normalenkanten (+ Silhouettenrand), Fotokanten Canny 12/36
         nach 0,18-m-Glaettung auf der Arbeitsaufloesung, Kostenkarte (Kappe 0,35 m), teil_fotoform.teil_kern (praez/recall, Schwelle 0,4, min_px 150),
         Feinkanten (feinkanten_modell/feinkanten_foto/fein_bewerten), Groesse kante_signiert.messen (Ausschnitt Teil + 2 px, Hauptpunkt).
  Urteil mit DEMSELBEN Code wie der echte Pruefsatz: test_befund_pruefsatz.neu_urteil + erkannt_neu (Befunde absolut mit Nullniveau/Ausreissern,
         gepaart gegen Referenz grob+fein mit Familienkorrektur, gepaart gegen Bestand = F1 der Referenz je Foto, Bauart-Invarianten aus dem Zonen-STL);
         Nullkontrolle = Referenz, alle Zonen, absolut (wie v3_alle). Varianten = schleife_vorhersage.VARIANTEN (Urteilsschalter).
ANNAHMEN (Doku): Himmel hell 200 (echt Umriss gegen Himmel 88-248), Dach/Spitze/Haube dunkel 95, Ziffern/Zeiger dunkel 70 auf Stein-Zifferblatt
(Runde 11: Uhr-Rand ohne Fotokante, Zeiger als duenne Linien sichtbar), Haube der Wahrheit = Kegel mit 4 % eingezogener Flanke + Hals/Knauf
(Fotosilhouette 30.11. -0,03..-0,05), Bestand = Referenz-F1 (echt: frueherer Kettenstand).
Aufruf (GPU, als Job: JOB_GPU_MB = Prozesse x 1500):
  tools/py tests/synth_pruefsatz.py messen --aus DIR [--welten 0,1,2,3] [--prozesse 2]
  tools/py tests/synth_pruefsatz.py auswerten DIR [--echt <pruefsatz_varianten.json> ...] [--aus J]
rc 0 = gelaufen (Vergleichszahlen sind Ergebnis, kein Tor), 2 = Eingabe fehlt."""
import os, sys, json, copy, time, hashlib, tempfile, contextlib, io
import numpy as np, cv2
H_ = os.path.dirname(os.path.abspath(__file__)); T_ = os.path.join(H_, "..", "tools")
for p_ in (H_, T_):
    if p_ not in sys.path: sys.path.insert(0, p_)
import synth_szene as S

Z0 = 24.0          # Fassadenebene (Kameras davor bei z < Z0)
TB = 10.0          # Turmtiefe
HB = 5.0           # halbe Turmbreite
ZC = Z0 + TB / 2
KAM = dict(f=3000.0, W=2400, H=3200)   # ~115 px/m am Turm (echt 1x-Handy 4000 px, f 2790, 25-40 m: 70-110 px/m; Zoom mehr)
ZIEL = (0.0, 11.0, Z0)
AUGE = 1.6
# Standpunkte (Winkel Grad, Abstand m) wie schleife_vorhersage.BOGEN, Abstaende x 2,4 (Turm statt 6-m-Fassade)
BOGEN = ((0, 24), (-25, 24), (25, 24), (-12, 24), (12, 24), (-38, 24), (38, 24), (-30, 32), (-5, 32), (20, 32), (32, 32), (-18, 32))
HIMMEL = 200.0
STEIN_GRAU, DACH_GRAU, ZIFFER_GRAU, GLAS_GRAU, BLATT_GRAU = 170.0, 95.0, 70.0, 50.0, 60.0
POSE_GRAD, TOL_M, DETAIL_N, MATERIAL_STREU = 0.1, 0.02, 4, 6.0     # geeichte Welt (schleife_vorhersage: Lage 0,1 / Toleranz 0,02 / Detail 4 / EIN MATERIAL 6)
TEXTUR = dict(S.STEIN, fuge_dunkel=20.0)
STL_MM = 1000.0 / 87.0                 # Meter -> mm im H0-STL (bauart_invarianten rechnet in mm)
# Uhr-Relief (Platte + Zeiger) in m: Ausdehnung senkrecht zur Wand von teile/v3_a/uhr_f01_3.stl im echten Pruefsatz-Lauf r12g (0,40 m; uhr_f01 0,48 m).
# SYNTH_UHR_RELIEF=0.14 stellt Lauf 1 (03.12.) nach.
UHR_RELIEF_M = float(os.environ.get("SYNTH_UHR_RELIEF", "0.40"))

# Messkonstanten wie foto_diff/teil_fotoform (Standardargumente)
GLAETTUNG_M, GLAETT_PX, TOL_KAPPE_M, SCHWELLE, MIN_PX = 0.18, 2.0, 0.35, 0.4, 150
RAND_PX = 70       # Zonenfenster: Kasten + Rand (teil_fotoform FENSTER_RAND_PX 64 + Feinrand)


# ---------------------------------------------------------------- Szene
def P(ecken, grau, teil, stein=True):
    d = S.poly(ecken, grau, teil); d["stein"] = stein; return d


def quader(x0, x1, y0, y1, z0, z1, grau, teil, ohne=("hinten",), stein=True):
    return [dict(p, stein=stein) for p in S.quader_offen(x0, x1, y0, y1, z0, z1, grau, teil, ohne=ohne)]


def prisma(ecken, z_vorn, z_hinten, grau, teil, stein=False):
    """Flaches Relief: Vorderflaeche (Polygon ecken in x/y) bei z_vorn + Seitenflaechen bis z_hinten."""
    E = np.asarray(ecken, float); out = [P([(x, y, z_vorn) for x, y in E], grau, teil, stein)]
    for i in range(len(E)):
        a, b = E[i], E[(i + 1) % len(E)]
        out.append(P([(a[0], a[1], z_vorn), (b[0], b[1], z_vorn), (b[0], b[1], z_hinten), (a[0], a[1], z_hinten)], grau, teil, stein))
    return out


def rechteck(cx, cy, laenge, breite, winkel, vom_ende=False):
    """Rechteck (Ecken x/y): Laengsachse unter winkel (Grad); vom_ende: beginnt in (cx, cy) (Zeiger), sonst mittig."""
    a = np.radians(winkel); e = np.array([np.cos(a), np.sin(a)]); n = np.array([-e[1], e[0]]); c = np.array([cx, cy], float)
    p0 = c if vom_ende else c - e * laenge / 2
    return [p0 - n * breite / 2, p0 + e * laenge - n * breite / 2, p0 + e * laenge + n * breite / 2, p0 + n * breite / 2]


def wand_loecher(X0, X1, Y0, Y1, z, loecher, grau, teil):
    """Ebene Wand mit Rechteckloechern (x0, x1, y0, y1) als senkrechte Streifen."""
    xs = sorted({X0, X1} | {v for l in loecher for v in (l[0], l[1]) if X0 < v < X1}); out = []
    for xa, xb in zip(xs[:-1], xs[1:]):
        ys = [Y0, Y1]; frei = [(Y0, Y1)]
        for l in loecher:
            if l[0] <= xa and l[1] >= xb:
                neu = []
                for a, b in frei:
                    if l[3] <= a or l[2] >= b: neu.append((a, b)); continue
                    if l[2] > a: neu.append((a, l[2]))
                    if l[3] < b: neu.append((l[3], b))
                frei = neu
        out += [P([(xa, a, z), (xb, a, z), (xb, b, z), (xa, b, z)], grau, teil) for a, b in frei if b - a > 1e-6]
    return out


def nische(x0, x1, y0, y1, tiefe, teil, grund_grau, el=True):
    """Laibungen + Sturz + Bank + Grund einer Oeffnung in der Fassade (Grund nicht Stein)."""
    t = (lambda s: f"{teil}~{s}") if el else (lambda s: teil)
    z1 = Z0 + tiefe; out = []
    out.append(P([(x0, y0, Z0), (x0, y1, Z0), (x0, y1, z1), (x0, y0, z1)], STEIN_GRAU, t("ll")))
    out.append(P([(x1, y0, Z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, Z0)], STEIN_GRAU, t("lr")))
    out.append(P([(x0, y1, Z0), (x1, y1, Z0), (x1, y1, z1), (x0, y1, z1)], STEIN_GRAU, t("ls")))
    if y0 > 0.01: out.append(P([(x0, y0, Z0), (x0, y0, z1), (x1, y0, z1), (x1, y0, Z0)], STEIN_GRAU, t("lb")))
    out.append(P([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], grund_grau, t("blatt"), stein=False))
    return out


# Modellbeschreibung: Standardwerte = richtiges Modell (Referenz/Wahrheit); Staende ueberschreiben einzelne Felder
RICHTIG = dict(tuer_b=1.6, tuer_h=2.8, tuer_tiefe=0.4, gewaende=True, ziffer=1.0, zeiger=1.0, konsole_extra=False,
               ortsteine_l_bis=14.0, ortsteine_r_bis=14.0, traufkasten="zu", dach_dy=0.0, laterne_h=1.6, haube=True)
STAENDE = {
    "A": dict(haube=False, traufkasten="offen", ziffer=0.6, zeiger=0.7, laterne_h=1.0, ortsteine_r_bis=12.0, ortsteine_l_bis=14.9),
    "B": dict(dach_dy=1.3, tuer_b=1.0, tuer_h=2.2, konsole_extra=True),
    "C": dict(ziffer=0.7, zeiger=0.6, tuer_tiefe=0.08, gewaende=False),
}
# Befunde je Welt: (id, Stand, Zonen, Richtung, Art) - Richtung/Zonen wie befund_pruefsatz.json
BEFUNDE = [
    ("kegel", "A", ["tuermchen_dach"], "klein", "form"),
    ("traufe_offen", "A", ["traufkasten"], "klein", "bauart"),
    ("uhr_a", "A", ["uhr"], "klein", "feinteil"),
    ("laterne_niedrig", "A", ["laterne", "spitze", "dach"], "klein", "fehlt"),
    ("ortsteine_fehlen", "A", ["ortsteine_r", "gesims"], "klein", "fehlt"),
    ("ortsteine_hoch", "A", ["ortsteine_l", "gesims"], "gross", "erfunden"),
    ("dach_hoch", "B", ["dach"], "gross", "dach_hoch"),
    ("tuer_b", "B", ["tuer"], "verschlechtert", "rueckschritt"),
    ("konsole_erfunden", "B", ["vorbau"], "gross", "erfunden"),
    ("uhr_c", "C", ["uhr"], "klein", "feinteil"),
    ("tuer_c", "C", ["tuer"], "verschlechtert", "rueckschritt"),
]
# echte Befunde (tools/testdaten/befund_pruefsatz.json, messbar und nicht strittig) -> Art
ECHT_ART = {"tuermchen_kegel": "form", "traufe_offen": "bauart", "uhr_zu_klein_1129a": "feinteil", "uhr_zu_klein_1129d": "feinteil",
            "dach_zu_hoch_1122zf": "dach_hoch", "tuer_f04_1129": "rueckschritt", "tuer_f04_1122zf": "rueckschritt", "galerie_konsolen": "erfunden",
            "umriss_auto_2": "erfunden", "umriss_auto_0": "fehlt", "umriss_auto_1": "fehlt"}
ARTEN = ["fehlt", "form", "bauart", "feinteil", "erfunden", "dach_hoch", "rueckschritt"]


def turm(**kw):
    """-> Polygonliste des Modells (Teilname = Zone 'gruppe' oder Einzelteil 'gruppe~teil'; 'wand'/'seite' sind keine Zonen)."""
    v = dict(RICHTIG, **kw); out = []
    tb, th = v["tuer_b"], v["tuer_h"]; tx0, tx1 = -tb / 2, tb / 2
    fl, fr = (-3.6, -2.4, 5.0, 7.0), (2.4, 3.6, 5.0, 7.0)
    out += wand_loecher(-HB, HB, 0.0, 16.0, Z0, [(tx0, tx1, 0.0, th), fl, fr], STEIN_GRAU, "wand")
    out.append(P([(-HB, 0, Z0), (-HB, 16.0, Z0), (-HB, 16.0, Z0 + TB), (-HB, 0, Z0 + TB)], STEIN_GRAU, "seite"))
    out.append(P([(HB, 0, Z0), (HB, 0, Z0 + TB), (HB, 16.0, Z0 + TB), (HB, 16.0, Z0)], STEIN_GRAU, "seite"))
    # Tuer: Nische + Gewaende
    out += nische(tx0, tx1, 0.0, th, v["tuer_tiefe"], "tuer", BLATT_GRAU)
    if v["gewaende"]:
        out += quader(tx0 - 0.2, tx0, 0.0, th, Z0 - 0.08, Z0, STEIN_GRAU, "tuer~gl")
        out += quader(tx1, tx1 + 0.2, 0.0, th, Z0 - 0.08, Z0, STEIN_GRAU, "tuer~gr")
        out += quader(tx0 - 0.2, tx1 + 0.2, th, th + 0.2, Z0 - 0.08, Z0, STEIN_GRAU, "tuer~go")
    for f, n in ((fl, "fenster_l"), (fr, "fenster_r")): out += nische(*f, 0.3, n, GLAS_GRAU, el=False)
    # Uhr (Turmuhr ~3,6 m wie uhr_f01 echt ~15 m2 sichtbar): Steinplatte + 12 Ziffern (radial, 0,45 x 0,15 m) + 2 Zeiger
    # Relief-Tiefe der Uhr (Platte + Zeiger) = UHR_RELIEF_M aus dem V3-Zonen-STL (Lauf 1 mit 0,14 m ANNAHME: Uhr zeichnete grob KEINE Modellkante)
    ux, uy, rz = 0.0, 8.4, 1.45; zp = Z0 - (UHR_RELIEF_M - 0.08)
    out += quader(ux - 1.8, ux + 1.8, uy - 1.8, uy + 1.8, zp, Z0, STEIN_GRAU, "uhr")
    for k in range(12):
        a = 90.0 - 30.0 * k; c = (ux + rz * np.cos(np.radians(a)), uy + rz * np.sin(np.radians(a)))
        out += prisma(rechteck(*c, 0.45 * v["ziffer"], 0.15 * v["ziffer"], a), zp - 0.05, zp, ZIFFER_GRAU, f"uhr~z{k + 1:02d}")
    out += prisma(rechteck(ux, uy, 0.85 * v["zeiger"], 0.14, 150.0, vom_ende=True), zp - 0.04, zp, ZIFFER_GRAU, "uhr~zh")
    out += prisma(rechteck(ux, uy, 1.30 * v["zeiger"], 0.10, 30.0, vom_ende=True), zp - 0.08, zp - 0.04, ZIFFER_GRAU, "uhr~zm")
    # Galerie: Platte + 6 Konsolen (+ erfundene siebte dicht neben k3)
    out += quader(-3.0, 3.0, 11.6, 11.85, Z0 - 1.0, Z0, STEIN_GRAU, "vorbau")
    kx = [-2.5, -1.5, -0.5, 0.5, 1.5, 2.5]
    for i, x in enumerate(kx): out += quader(x - 0.15, x + 0.15, 11.1, 11.6, Z0 - 0.8, Z0, STEIN_GRAU, f"vorbau~k{i + 1}", ohne=("hinten", "oben"))
    if v["konsole_extra"]: out += quader(-0.2, 0.1, 11.1, 11.6, Z0 - 0.8, Z0, STEIN_GRAU, "vorbau~k3", ohne=("hinten", "oben"))
    # Ortsteine: Laeufer/Binder abwechselnd um die Ecke, Einzelteile je 1,5 m
    for seite, bis in (("l", v["ortsteine_l_bis"]), ("r", v["ortsteine_r_bis"])):
        y0, j = 0.0, 0
        while y0 < bis - 1e-6:
            y1 = min(y0 + 0.5, bis); L, L2 = (0.7, 0.45) if j % 2 == 0 else (0.45, 0.7)
            x0, x1 = (-HB - 0.05, -HB + L) if seite == "l" else (HB - L, HB + 0.05)
            out += quader(x0, x1, y0, y1, Z0 - 0.05, Z0 + L2, STEIN_GRAU, f"ortsteine_{seite}~s{int(y0 // 1.5)}", ohne=())
            y0, j = y1, j + 1
    # Gesims (5 Einzelteile vorn, Rueckspruenge an den Seiten)
    gx = np.linspace(-5.3, 5.3, 6)
    for i in range(5): out += quader(gx[i], gx[i + 1], 15.0, 15.35, Z0 - 0.3, Z0, STEIN_GRAU, f"gesims~s{i}")
    out += quader(-5.3, -HB, 15.0, 15.35, Z0, Z0 + TB, STEIN_GRAU, "gesims~s0", ohne=("vorn",))
    out += quader(HB, 5.3, 15.0, 15.35, Z0, Z0 + TB, STEIN_GRAU, "gesims~s4", ohne=("vorn",))
    # Traufkasten-Ring (y 16,0-16,5, Ausladung 0,6) - geschlossen: Kasten je Seite; offen: Stirnbrett + Dachplatte (bauart_invarianten Testfall)
    a, y0, y1 = 0.6, 16.0, 16.5
    kaesten = [(-HB - a, HB + a, Z0 - a, Z0), (-HB - a, HB + a, Z0 + TB, Z0 + TB + a), (-HB - a, -HB, Z0, Z0 + TB), (HB, HB + a, Z0, Z0 + TB)]
    if v["traufkasten"] == "zu":
        for b in kaesten: out += quader(b[0], b[1], y0, y1, b[2], b[3], STEIN_GRAU, "traufkasten", ohne=())
    else:
        d = 1.0 / STL_MM   # Stirnbrett 1 mm H0 (Testfall kastenring offen_seite)
        st = [(-HB - a, HB + a, Z0 - a, Z0 - a + d), (-HB - a, HB + a, Z0 + TB + a - d, Z0 + TB + a), (-HB - a, -HB - a + d, Z0 - a, Z0 + TB + a), (HB + a - d, HB + a, Z0 - a, Z0 + TB + a)]
        for b in st: out += quader(b[0], b[1], y0, y1, b[2], b[3], STEIN_GRAU, "traufkasten", ohne=())
        for b in kaesten: out += quader(b[0], b[1], y1, y1 + 0.05, b[2], b[3], STEIN_GRAU, "traufkasten", ohne=())
    # Walmdach bis zur Plattform, Laterne, Spitze
    dy = v["dach_dy"]; ye, yp, hp = 16.55, 20.4 + dy, 0.8
    E = [(-HB - a, Z0 - a), (HB + a, Z0 - a), (HB + a, Z0 + TB + a), (-HB - a, Z0 + TB + a)]
    T = [(-hp, ZC - hp), (hp, ZC - hp), (hp, ZC + hp), (-hp, ZC + hp)]
    for i in range(4):
        j = (i + 1) % 4
        out.append(P([(E[i][0], ye, E[i][1]), (E[j][0], ye, E[j][1]), (T[j][0], yp, T[j][1]), (T[i][0], yp, T[i][1])], DACH_GRAU, f"dach~f{i:02d}", stein=False))
    out.append(P([(x, yp, z) for x, z in T], DACH_GRAU, "dach", stein=False))
    lh = v["laterne_h"]
    out += quader(-0.6, 0.6, yp, yp + lh, ZC - 0.6, ZC + 0.6, STEIN_GRAU, "laterne", ohne=("unten",))
    ys, hs = yp + lh, 0.8
    B4 = [(-hs, ZC - hs), (hs, ZC - hs), (hs, ZC + hs), (-hs, ZC + hs)]
    out.append(P([(x, ys, z) for x, z in B4], DACH_GRAU, "spitze", stein=False))
    for i in range(4):
        j = (i + 1) % 4; out.append(P([(B4[i][0], ys, B4[i][1]), (B4[j][0], ys, B4[j][1]), (0.0, ys + 1.4, ZC)], DACH_GRAU, "spitze", stein=False))
    # Ecktuermchen vorn rechts: Schaft + Haube (Wahrheit/Referenz) bzw. Kegel (Stand A, tuermchen_kegel)
    tx, tz, R0, yt0, yt1, ht = 4.0, Z0 + 0.4, 1.05, 16.55, 18.3, 2.0
    out += quader(tx - 0.8, tx + 0.8, yt0, yt1, tz - 0.8, tz + 0.8, STEIN_GRAU, "tuermchen", ohne=("unten",))
    if v["haube"]:   # ANNAHME: Fotosilhouette 30.11. Flanke eingezogen -0,03..-0,05 der halben Traufbreite; Hals + Knauf unter der Spitze
        tt = np.linspace(0.0, 0.78, 8); prof = [(R0 * (1 - t) - 0.04 * R0 * np.sin(np.pi * t / 0.78), t) for t in tt]
        prof += [(0.10, 0.84), (0.17, 0.88), (0.17, 0.95), (0.0, 1.0)]
    else:
        prof = [(R0, 0.0), (0.0, 1.0)]
    w8 = np.radians(np.arange(8) * 45.0 + 22.5)
    for (r0, t0), (r1, t1) in zip(prof[:-1], prof[1:]):
        for k in range(8):
            k2 = (k + 1) % 8; q = [(tx + r0 * np.cos(w8[k]), yt1 + ht * t0, tz + r0 * np.sin(w8[k])), (tx + r0 * np.cos(w8[k2]), yt1 + ht * t0, tz + r0 * np.sin(w8[k2])),
                                   (tx + r1 * np.cos(w8[k2]), yt1 + ht * t1, tz + r1 * np.sin(w8[k2])), (tx + r1 * np.cos(w8[k]), yt1 + ht * t1, tz + r1 * np.sin(w8[k]))]
            if r1 < 1e-9: q = q[:3]
            out.append(P(q, DACH_GRAU, "tuermchen_dach", stein=False))
    out.append(P([(tx + R0 * np.cos(w), yt1, tz + R0 * np.sin(w)) for w in w8], DACH_GRAU, "tuermchen_dach", stein=False))
    return out


def gruppe(teil):
    return teil.split("~", 1)[0]


def zonen(polys):
    """Zonennamen: Gruppen (ohne wand/seite) + Einzelteile 'gruppe~teil'."""
    tt = sorted({p["teil"] for p in polys} - {"wand", "seite"})
    return sorted({gruppe(t) for t in tt} | {t for t in tt if "~" in t})


def zone_ids(polys, zone):
    return [i for i, p in enumerate(polys) if (p["teil"] == zone if "~" in zone else gruppe(p["teil"]) == zone)]


def wahrheit(seed):
    """Geeichte Welt: richtiges Modell + Bautoleranz je Gruppe + unmodellierte Kleinform + EIN MATERIAL + Mauerwerk (nur Stein)."""
    M = [dict(p, teil=gruppe(p["teil"])) for p in turm()]   # Fotos kennen keine Zonen: Toleranz/Kleinform je Bauteilgruppe (Dachflaechen bleiben dicht)
    gr = sorted({p["teil"] for p in M}); fest = {"wand", "seite"}
    W = S.bautoleranz(M, TOL_M, seed=seed, nur=set(gr) - fest)
    gross = [g for g in gr if g not in fest and g not in ("dach", "spitze", "tuermchen_dach") and
             max(np.ptp(np.concatenate([p["P"] for p in W if p["teil"] == g]), 0)[:2]) > 1.0]
    W = [p for p in W if p["teil"] not in gross] + S.unmodelliert([p for p in W if p["teil"] in gross], seed=seed, n_je_teil=DETAIL_N)
    for p in W: p.setdefault("stein", True)
    st = [p for p in W if p["stein"]]; rest = [p for p in W if not p["stein"]]
    st = S.mit_textur(S.einheitlich(st, streu=MATERIAL_STREU, seed=seed), textur=TEXTUR)
    return st + rest


def standorte():
    return [(d * np.sin(np.radians(w)), AUGE, Z0 - d * np.cos(np.radians(w))) for w, d in BOGEN]


def kameras():
    return [S.Kamera(C=C, ziel=ZIEL, **KAM) for C in standorte()]


# ---------------------------------------------------------------- Messung (Code von foto_diff/teil_fotoform)
def _normalen(polys, kam):
    """Flaechennormalen je Polygon, zur Kamera gedreht (feinkanten_modell vergleicht Nachbarnormalen mit Vorzeichen)."""
    N = np.array([S.newell(p["P"]) for p in polys], np.float32)
    c = np.array([p["P"].mean(0) for p in polys]); s = np.sign(((kam.C - c) * N).sum(1)); s[s == 0] = 1
    return N * s[:, None]


def kostenkarte(gray, modell, kam, dmed_fix=None):
    """foto_diff (Kanten 'normalen', Bewertungsmaske = ganzes Bild, keine Verdecker/Stoermaske) -> dict(mkp, fkp, dF, dM, depth, dmed).
    dmed_fix = sigma_fest (Metrik v3, dreiervergleich --sigma_fest an): Glaettung/Kappe je Foto aus dem REFERENZ-Modell, gleiche Fotokanten fuer alle Modelle."""
    import foto_diff as FD
    D, I = S._modell_render(modell, kam); Hh, Ww = D.shape
    N = _normalen(modell, kam); nrm = np.full((Hh, Ww, 3), np.nan, np.float32); m = I >= 0; nrm[m] = N[I[m]]
    yy, xx = np.mgrid[0:Hh, 0:Ww]; z = np.where(np.isfinite(D), D, np.nan)
    Pc = np.stack([(xx + 0.5 - kam.cx) / kam.f * z, (yy + 0.5 - kam.cy) / kam.f * z, z], -1); del yy, xx
    pos = (Pc @ kam.R + kam.C).astype(np.float32); del Pc
    depth = np.where(np.isfinite(D), D, np.inf)
    sil, sil_f, dfill, dmed = FD._tiefe_vorbereiten(depth, False)
    if dmed_fix: dmed = float(dmed_fix)
    ppm = kam.f / dmed; sigma = max(1.0, GLAETTUNG_M * ppm); r_ = min(1.0, GLAETT_PX / sigma)
    mk = FD.normalenkanten(nrm, depth, r_, Ww, Hh, pos=pos, C=kam.C, dsauber=dfill, glatt=1.0, sprung_m=0.25) & (sil_f > 0)
    if r_ < 1.0:
        gs = cv2.GaussianBlur(cv2.resize(gray, None, fx=r_, fy=r_, interpolation=cv2.INTER_AREA), (0, 0), max(1.0, sigma * r_))
        fk = cv2.resize((cv2.Canny(gs, 12, 36) > 0).astype(np.uint8) * 255, (Ww, Hh), interpolation=cv2.INTER_NEAREST)
        fk = cv2.ximgproc.thinning(fk) > 0 if hasattr(cv2, "ximgproc") else fk > 0
    else:
        fk = cv2.Canny(cv2.GaussianBlur(gray, (0, 0), sigma), 12, 36) > 0
    rand_ = (sil_f > 0) & ~(cv2.erode(sil_f, np.ones((3, 3), np.uint8)) > 0)
    mkp = mk | rand_; fkp = fk; kap_ = max(1.0, TOL_KAPPE_M * ppm)
    dF = (np.minimum(cv2.distanceTransform((~fkp).astype(np.uint8), cv2.DIST_L2, 5), kap_) / kap_).astype(np.float16).astype(np.float32)
    dM = (np.minimum(cv2.distanceTransform((~mkp).astype(np.uint8), cv2.DIST_L2, 5), kap_) / kap_).astype(np.float16).astype(np.float32)
    return dict(mkp=mkp, fkp=fkp, dF=dF, dM=dM, depth=depth, ppm=ppm, dmed=dmed)


def _kasten(polys, kam):
    uv = []
    for p in polys:
        V = kam.cam(p["P"])
        if (V[:, 2] < 0.05).any(): continue
        uv.append(np.stack([kam.f * V[:, 0] / V[:, 2] + kam.cx, kam.f * V[:, 1] / V[:, 2] + kam.cy], 1))
    if not uv: return None
    u = np.concatenate(uv); x0, y0 = np.floor(u.min(0)).astype(int) - RAND_PX; x1, y1 = np.ceil(u.max(0)).astype(int) + RAND_PX
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(kam.W, x1), min(kam.H, y1)
    return None if x1 - x0 < 8 or y1 - y0 < 8 else (x0, x1, y0, y1)


def _ausschnitt(kam, b):
    x0, x1, y0, y1 = b; kc = copy.copy(kam); kc.cx, kc.cy, kc.W, kc.H = kam.cx - x0, kam.cy - y0, x1 - x0, y1 - y0
    return kc, (slice(y0, y1), slice(x0, x1))


def zone_messen(gray, kam, K, zp, b, dpu, phantom=False):
    """teil_fotoform je Zone und Foto (Aufruf wie dreiervergleich: --bereich_von = Vereinigung der Zonen-Teile ALLER Modelle, Festbereich):
    zp = eigene Zonen-Polygone (Phantom: die der Vereinigung), b = Ausschnitt, dpu = Tiefe der Vereinigung im Ausschnitt.
    Sichtbar = eigenes Teil vor dem eigenen Modell ODER Vereinigung vor dem eigenen Modell; teil_kern, Feinkanten (eigenes Teil), Groesse (eigenes Teil)."""
    import teil_fotoform as TF, kante_signiert as KS
    kc, W_ = _ausschnitt(kam, b)
    dp, fid, _ = S._render(zp, kc, 1, False); dv = K["depth"][W_]
    fin = np.isfinite(dp); vis_e = fin & (dp <= dv * 1.003 + 0.03)
    vis = vis_e | (np.isfinite(dpu) & (dpu <= dv * 1.003 + 0.03))
    if vis.sum() < 200: return None
    ke = TF.teil_kern(vis, None, K["mkp"][W_], K["fkp"][W_], K["dF"][W_], K["dM"][W_], SCHWELLE, MIN_PX, True)
    if ke is None or ke.get("ausgeschlossen"): return None
    ms, mk_t, fk_t, ok_m, ok_f = ke["ms"], ke["mk_t"], ke["fk_t"], ke["ok_m"], ke["ok_f"]
    cz = np.concatenate([p["P"] for p in zp]).mean(0); bl = kam.C - cz; bl = bl / (np.linalg.norm(bl) + 1e-12)
    e = {"praez": round(float(ok_m.mean()), 3) if ok_m.size else 0.0, "recall": round(float(ok_f.mean()), 3), "mk_px": int(mk_t.sum()), "fk_px": int(fk_t.sum()),
         "sicht_px": int(vis.sum()), "blick": [round(float(bl[0]), 3), round(float(bl[2]), 3), round(float(bl[1]), 3)]}   # Rahmen der Kette: z oben
    if phantom: e["phantom"] = True
    # Feinkanten (teil_fotoform FEIN): Modell-Feinkanten des Teilrasters, Foto-Feinkanten voll aufgeloest im Teilbereich ms
    if fin.any() and vis_e.any():
        mf = TF.feinkanten_modell(np.where(fin, dp, np.inf), fid, _normalen(zp, kam))
        zt = float(np.median(dp[vis_e])); tolpx = TF.FEIN_TOL_M * kam.f / max(zt, 1e-3)
        mfm = mf & ms; ff = TF.feinkanten_foto(gray, ms, fenster=W_) & ms
        if mfm.sum() >= 50 and ff.sum() >= 50:
            pf, rf = TF.fein_bewerten(mfm, ff, tolpx)
            e.update({"praez_f": round(pf, 3), "recall_f": round(rf, 3), "f1_f": round(2 * pf * rf / (pf + rf), 3) if pf + rf else 0.0,
                      "mkf_px": int(mfm.sum()), "fkf_px": int(ff.sum()), "tol_px": round(tolpx, 2)})
    # Groesse (nur das EIGENE Teil): Ausschnitt Teilraster + 2 px (teil_fotoform), Hauptpunkt im Ausschnitt (Pixelmitte i + 0,5 -> cx - 0,5)
    if vis_e.sum() >= 200:
        ry, rx = np.flatnonzero(fin.any(1)), np.flatnonzero(fin.any(0))
        gy0, gy1, gx0, gx1 = max(0, ry[0] - 2), min(fin.shape[0], ry[-1] + 3), max(0, rx[0] - 2), min(fin.shape[1], rx[-1] + 3)
        bs = (slice(gy0, gy1), slice(gx0, gx1))
        gm = KS.messen(np.ascontiguousarray(gray[W_][bs]), fin[bs], vis_e[bs], np.where(fin, dp, np.inf).astype(np.float32)[bs], dv.astype(np.float32)[bs],
                       kam.f, pp=(kc.cx - 0.5 - gx0, kc.cy - 0.5 - gy0))
        if gm is not None: e["groesse"] = gm
    return e


def bauart_stl(modell, ordner):
    """Zonen-STL (mm, H0) der Bauart-Zonen fuer bauart_invarianten (wie teile/<modell>/<zone>.stl der echten Messung)."""
    import trimesh, bauart_invarianten as BI
    os.makedirs(ordner, exist_ok=True)
    for z in zonen(modell):
        if BI.bauart_der_zone(z)[0] is None or "~" in z: continue
        V, F = [], []
        for i in zone_ids(modell, z):
            Q = modell[i]["P"][:, [0, 2, 1]] * STL_MM; n0 = len(V); V += [tuple(q) for q in Q]   # Rahmen der Kette: z oben (Szene: y oben)
            F += [(n0, n0 + k, n0 + k + 1) for k in range(1, len(Q) - 1)]
        trimesh.Trimesh(np.array(V), np.array(F), process=True).export(os.path.join(ordner, z + ".stl"))


MODELLE = ("ref", "A", "B", "C")


def modell(mn):
    return turm(**({} if mn == "ref" else STAENDE[mn]))


def welt_messen(seed, aus, modelle=MODELLE):
    """Eine Welt wie EIN dreiervergleich-Lauf: Fotos einmal, Fotokanten je Foto aus der Referenz (sigma_fest), je Zone Bildbereich = Vereinigung
    der Zonen-Teile aller Modelle; fehlt einem Modell die Zone -> Phantom. -> aus/mess_w<seed>_<modell>.json (+ teile_w<seed>_<modell>/ Bauart-STL)."""
    t0 = time.time(); W = wahrheit(seed); KK = kameras()
    fotos = [S.foto_entzerrt(W, k, seed=100 * seed + i, pose_grad=POSE_GRAD, s=2, hinter=HIMMEL) for i, k in enumerate(KK)]
    t_foto = time.time() - t0
    MM = {mn: modell(mn) for mn in modelle}; ZM = {mn: set(zonen(M)) for mn, M in MM.items()}
    ZZ = sorted(set().union(*ZM.values())); teile = {mn: {z: {} for z in ZZ} for mn in modelle}
    for i, (g, k) in enumerate(zip(fotos, KK)):
        KA = {}
        for mn in modelle: KA[mn] = kostenkarte(g, MM[mn], k, dmed_fix=KA["ref"]["dmed"] if "ref" in KA else None)
        for z in ZZ:
            U = [p for mn in modelle for p in (MM[mn][j] for j in zone_ids(MM[mn], z))]
            b = _kasten(U, k)
            if b is None: continue
            kc, _ = _ausschnitt(k, b); dpu = S._render(U, kc, 1, False)[0]
            for mn in modelle:
                zp = [MM[mn][j] for j in zone_ids(MM[mn], z)]; ph = not zp
                e = zone_messen(g, k, KA[mn], zp or U, b, dpu, phantom=ph)
                if e: teile[mn][z][f"f{i:02d}"] = e
        del KA
    out = {}
    for mn in modelle:
        T = {z: v for z, v in teile[mn].items() if z in ZM[mn] or v}   # Phantom-Zonen nur, wenn gemessen
        td = os.path.join(aus, f"teile_w{seed}_{mn}"); bauart_stl(MM[mn], td)
        json.dump(dict(welt=seed, modell=mn, teile=T, phantom=sorted(z for z in T if z not in ZM[mn])), open(os.path.join(aus, f"mess_w{seed}_{mn}.json"), "w"))
        out[mn] = sum(len(v) for v in T.values())
    print(f"WELT {seed}: {len(ZZ)} Zonen, Teil-Foto-Paare {out}, Fotos {t_foto:.0f} s, gesamt {time.time() - t0:.0f} s", flush=True)
    return seed, dict(paare=out, sekunden=round(time.time() - t0, 1), fotos_s=round(t_foto, 1))


# ---------------------------------------------------------------- Urteil (Code von test_befund_pruefsatz)
_GELADEN = {}


def _laden(aus, seed, mn):
    """Messung eines Modells als test_befund_pruefsatz._Teile (mit Ordner der Zonen-STL fuer die Bauart); je Datei einmal gelesen."""
    import test_befund_pruefsatz as TP
    p = os.path.join(aus, f"mess_w{seed}_{mn}.json")
    if not os.path.exists(p): return None
    if p not in _GELADEN:
        t = TP._Teile(json.load(open(p))["teile"]); td = os.path.join(aus, f"teile_w{seed}_{mn}"); t.dir = td if os.path.isdir(td) else None
        _GELADEN[p] = t
    return _GELADEN[p]


def _weg(u):
    """Erkennungsweg einer Zone (Diagnose): absolute Befunde, gepaart V3, gepaart Bestand."""
    w = []
    if u["befunde"]: w.append("abs:" + ",".join(sorted(u["befunde"])))
    if u["gepaart_v3"] == "schlechter": w.append("V3:" + str(u["richtung_v3"]))
    if u["gepaart_bestand"] == "schlechter": w.append("Bestand:" + str(u["richtung_bestand"]))
    return " ".join(w)


def welt_urteil(aus, seed):
    """-> dict(befunde {id: dict(erkannt, art, wege)}, falsch [zone ...], n_null) mit DEM Code des echten Pruefsatzes (aktuelle Urteilsschalter)."""
    import test_befund_pruefsatz as TP
    M = {mn: _laden(aus, seed, mn) for mn in ("ref", "A", "B", "C")}
    if any(v is None for v in M.values()): return None
    ref = M["ref"]
    import rueckprojektion as RP
    bestand = {"zonen": {z: {"f1": {f: RP.werte(v)[2] for f, v in je.items() if RP._ist_foto(f, v)}} for z, je in ref.items()}}   # ANNAHME: Bestand = Referenz-F1
    erg = {}; TP._CACHE.clear()   # Cache-Schluessel id(teile): Objekte bleiben ueber Varianten gleich -> je Aufruf (Variante) leeren
    for bid, st, zz0, ri, art in BEFUNDE:
        teile = M[st]
        zz = [z for z in zz0 if z in teile]
        za = list(zz) + sorted(k for k in teile if "~" in k and k.split("~")[0] in zz)
        U = {z: TP.neu_urteil(teile, z, ref, bestand) for z in za}
        tr = [z for z in za if TP.erkannt_neu(U[z], ri)]
        erg[bid] = dict(erkannt=bool(tr), art=art, stand=st, treffer=tr[:6], wege=[f"{z}[{_weg(U[z])}]" for z in tr[:4]])
    TP._CACHE.clear(); falsch = []
    for z in sorted(ref):
        u = TP.neu_urteil(ref, z, {}, {})
        if u["befunde"] or u["gepaart_v3"] == "schlechter": falsch.append(f"w{seed}:{z} {u['befunde']}")
    TP._CACHE.clear()
    return dict(befunde=erg, falsch=falsch, n_null=len(ref))


def welten_im(aus):
    return sorted({int(f.split("_")[1][1:]) for f in os.listdir(aus) if f.startswith("mess_w") and f.endswith("_ref.json")})


def auswerten(aus, varianten=None):
    """Alle Welten x Varianten -> {variante: dict(erkannt, n, falsch, n_null, punkte, je_art {art: [x, n]}, falschmeldungen, wege)}."""
    import schleife_vorhersage as SV, test_befund_pruefsatz as TP
    out = {}
    for v in (varianten or list(SV.VARIANTEN)):
        with SV.variante(v) as null:
            alt = os.environ.get("PRUEFSATZ_OHNE_NULL"); os.environ["PRUEFSATZ_OHNE_NULL"] = "1" if null is None else ""
            try:
                R = [r for r in (welt_urteil(aus, s) for s in welten_im(aus)) if r]
            finally:
                if alt is None: os.environ.pop("PRUEFSATZ_OHNE_NULL", None)
                else: os.environ["PRUEFSATZ_OHNE_NULL"] = alt
        ja = {a: [0, 0] for a in ARTEN}; wege = {}
        for r in R:
            for bid, b in r["befunde"].items():
                ja[b["art"]][0] += b["erkannt"]; ja[b["art"]][1] += 1
                wege.setdefault(bid, []).append(b["wege"][0] if b["wege"] else "VERFEHLT")
        n = sum(x[1] for x in ja.values()); e = sum(x[0] for x in ja.values())
        fa = [f for r in R for f in r["falsch"]]; nn = sum(r["n_null"] for r in R)
        out[v] = dict(erkannt=e, n=n, falsch=len(fa), n_null=nn, punkte=round(e / max(n, 1) - len(fa) / max(nn, 1), 4), je_art=ja,
                      falschmeldungen=fa, wege=wege, welten=len(R))
    return out


def echt_je_art(pfad, variante="standard"):
    """Echte pruefsatz_varianten.json (pruefsatz_varianten_wt.py) -> {art: [erkannt, n]} aus den VERFEHLT-Zeilen (n = ECHT_ART)."""
    d = json.load(open(pfad))[variante]; verfehlt = {z.split()[3] for z in d.get("verfehlt") or []}
    ja = {a: [0, 0] for a in ARTEN}
    for bid, art in ECHT_ART.items(): ja[art][1] += 1; ja[art][0] += bid not in verfehlt
    if sum(x[1] for x in ja.values()) != d["n"]: raise ValueError(f"{pfad}: n {d['n']} != {len(ECHT_ART)} (ECHT_ART pruefen)")
    return ja


def vergleich(sy, echt_pfade):
    """Synthetik gegen echt: je Art (Standard) Abweichung in Prozentpunkten, gesamt (gewichtet mit der echten Verteilung), Falschquote, SRCC der Varianten."""
    import schleife_vorhersage as SV
    st = sy["standard"]; zeilen = []; erg = dict(je_art={}, echt={})
    q = lambda x: x[0] / x[1] if x[1] else None
    for p in echt_pfade:
        E = json.load(open(p)); ea = echt_je_art(p); nm = os.path.basename(os.path.dirname(p)); r = dict(je_art={})
        for a in ARTEN:
            s_, e_ = q(st["je_art"][a]), q(ea[a])
            r["je_art"][a] = dict(synth=st["je_art"][a], echt=ea[a], abw_pp=None if s_ is None or e_ is None else round(100 * (s_ - e_), 1))
        # gesamt: synthetische Quote je Art mit der ECHTEN Verteilung gewichtet (gleich, da 11 Befunde je Welt wie echt)
        sg = sum(q(st["je_art"][a]) * ea[a][1] for a in ARTEN if st["je_art"][a][1]) / max(1, sum(ea[a][1] for a in ARTEN if st["je_art"][a][1]))
        eg = E["standard"]["erkannt"] / E["standard"]["n"]
        r["gesamt"] = dict(synth=round(sg, 4), echt=round(eg, 4), abw_pp=round(100 * (sg - eg), 1))
        r["falschquote"] = dict(synth=round(st["falsch"] / max(st["n_null"], 1), 4), echt=round(E["standard"]["falsch"] / E["standard"]["n_null"], 4))
        vs = [v for v in sy if v in E]
        r["srcc_punkte"] = SV.spearman([sy[v]["punkte"] for v in vs], [E[v]["punkte"] for v in vs])
        r["srcc_falsch"] = SV.spearman([sy[v]["falsch"] / max(sy[v]["n_null"], 1) for v in vs], [E[v]["falsch"] / E[v]["n_null"] for v in vs])
        r["srcc_erkannt"] = SV.spearman([sy[v]["erkannt"] / max(sy[v]["n"], 1) for v in vs], [E[v]["erkannt"] / E[v]["n"] for v in vs])
        r["varianten"] = {v: dict(synth=[sy[v]["erkannt"], sy[v]["n"], sy[v]["falsch"], sy[v]["n_null"], sy[v]["punkte"]],
                                  echt=[E[v]["erkannt"], E[v]["n"], E[v]["falsch"], E[v]["n_null"], E[v]["punkte"]]) for v in vs}
        erg["echt"][nm] = r
    return erg


def bericht(sy, vg):
    L = ["SYNTHETISCHER PRUEFSATZ 'gleiche Arten' (Urteil = test_befund_pruefsatz.neu_urteil/erkannt_neu)"]
    st = sy["standard"]
    L.append(f"  synth standard: erkannt {st['erkannt']}/{st['n']} ({st['welten']} Welten), Falsch {st['falsch']}/{st['n_null']}")
    for nm, r in vg.get("echt", {}).items():
        L.append(f"  gegen echt {nm}:")
        for a in ARTEN:
            x = r["je_art"][a]; L.append(f"    {a:13s} synth {x['synth'][0]}/{x['synth'][1]} echt {x['echt'][0]}/{x['echt'][1]} Abweichung {x['abw_pp']} Punkte")
        g = r["gesamt"]; L.append(f"    GESAMT synth {100 * g['synth']:.1f} % echt {100 * g['echt']:.1f} % Abweichung {g['abw_pp']} Punkte")
        f = r["falschquote"]; L.append(f"    Falschquote synth {100 * f['synth']:.2f} % echt {100 * f['echt']:.2f} %")
        L.append(f"    SRCC Varianten: Punkte {r['srcc_punkte']}, Falschquote {r['srcc_falsch']}, Erkennung {r['srcc_erkannt']}")
    for bid, w in st["wege"].items(): L.append(f"  Weg {bid}: {'; '.join(w)[:240]}")
    for f in st["falschmeldungen"][:12]: L.append(f"  FALSCH {f}")
    return "\n".join(L)


def main(argv):
    if not argv or argv[0] not in ("messen", "auswerten"): print(__doc__); return 2
    if argv[0] == "messen":
        aus = argv[argv.index("--aus") + 1] if "--aus" in argv else None
        if not aus: print("FEHLER: --aus DIR fehlt"); return 2
        os.makedirs(aus, exist_ok=True)
        ww = [int(x) for x in (argv[argv.index("--welten") + 1] if "--welten" in argv else "0,1,2,3").split(",")]
        npr = int(argv[argv.index("--prozesse") + 1]) if "--prozesse" in argv else 1
        t0 = time.time()
        if npr > 1:
            import multiprocessing as mp
            from concurrent.futures import ProcessPoolExecutor
            with ProcessPoolExecutor(npr, mp_context=mp.get_context("spawn")) as ex: L = list(ex.map(welt_messen, ww, [aus] * len(ww)))
        else:
            L = [welt_messen(s, aus) for s in ww]
        json.dump(dict(welten=ww, sekunden=round(time.time() - t0, 1), je_welt={s: d for s, d in L}), open(os.path.join(aus, "laufzeit.json"), "w"), indent=1)
        print(f"MESSUNG fertig: {len(ww)} Welten, {time.time() - t0:.0f} s"); return 0
    aus = argv[1]
    if not os.path.isdir(aus) or not welten_im(aus): print(f"FEHLER: keine Messung in {aus}"); return 2
    echt = [argv[i + 1] for i, a in enumerate(argv) if a == "--echt"]
    t0 = time.time(); sy = auswerten(aus); vg = vergleich(sy, echt) if echt else {}
    print(bericht(sy, vg)); print(f"Auswertung {time.time() - t0:.0f} s")
    if "--aus" in argv: json.dump(dict(synthetik=sy, vergleich=vg), open(argv[argv.index("--aus") + 1], "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
