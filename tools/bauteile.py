#!/usr/bin/env python3
"""bauteile.py - gemeinsame Bausteine fuer Generatoren (herausgezogen aus modelle/schwab_v3_gen.py, 15.11.2026, Nutzer: "so gut muss der Rest auch werden").

Alle Bauteile werden in WANDKOORDINATEN gebaut: u = waagerecht entlang der Wand ab Ecke a Richtung b, z = Hoehe, w = Abstand VOR der Wandebene (nach aussen).
Die Wand selbst (Ebene durch zwei am Foto gepeilte Ecken) liefert Wand(a, b, aussen). Masse kommen aus foto_mass.py-Protokollen; Picks bequem ueber
tools/wand_ortho.py. Reihenfolge im Generator: Relief (relief_einsatz.koerper) zur Wand addieren -> Oeffnungen abziehen -> Anbauten addieren.
  from bauteile import Wand, spitzbogen, rundbogen
  W = Wand((3.72, 9.22), (3.54, 21.38), aussen=(10, 15))
  rumpf = rumpf - W.prisma(spitzbogen(2.3, 4.3, 6.9), u=6.1, w0=-15, w1=1)          # Tordurchfahrt
  rumpf = rumpf - W.prisma(rundbogen(2.1, 24.2, 26.7), u=4.0, w0=-0.15, w1=0.6)      # Blendnische
  rumpf = rumpf + W.kasten(1.9, 10.5, 10.95, 11.3, -0.05, 1.55)                      # Galerieboden
Kein Kommandozeilenwerkzeug: Bibliothek, nur per import (Generator laeuft mit ~/.venvs/rcpark, braucht manifold3d/trimesh).
Neue Bauteile nur hier als generische Funktion (Katalog in modelle/PIPELINE_FASSADEN.md); am Generatorende bauteile.aushoehlen (Fenster = Loecher).
"""
import json, math, os, random, re, sys
import numpy as np
from manifold3d import Manifold as M, CrossSection, OpType, JoinType, FillRule
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gestalt_quelle as GQ   # 29.11.2026 QUELLE ALS FELD: jeder Bau-Baustein (Liste GESTALT_SCHRITTE am Dateiende) baut nur Elemente mit Foto-Messung

# 01.12.2026 KET48 (Speicher, keine Gestalt): kneifkanten_schliessen bricht bei mehr Kneifkanten laut ab (Normalfall 9-28, Flut 1201p 19 203; Beleg schwellen_register).
KNEIF_FLUT_MAX = 1000
# 01.12.2026 KET48: glibc legt je manifold/TBB-Thread eine eigene Speicher-Arena an und gibt Freigegebenes dort kaum zurueck (Zersplitterung). Gemessen am
# Generator der Kurzkette 1201p: nach mindestwand 5,4 GB (Standard) -> 3,6 GB (2 Arenen), Rechnung bitgleich (tools/test_kneif_flut.py). RCPARK_MALLOC_ARENEN=0 = glibc-Standard.
MALLOC_ARENEN = int(os.environ.get("RCPARK_MALLOC_ARENEN", "2"))
if MALLOC_ARENEN > 0 and sys.platform.startswith("linux"):
    try:
        import ctypes; ctypes.CDLL("libc.so.6").mallopt(-8, MALLOC_ARENEN)   # -8 = M_ARENA_MAX; gilt fuer Threads, die danach starten (TBB startet erst beim ersten Boolean)
    except Exception as _e: print("bauteile: Arenen-Grenze nicht gesetzt (%s)" % _e, file=sys.stderr); MALLOC_ARENEN = 0

# Seitenkonvention des Modellrahmens (+x Sued, +y Ost, z oben): je Fassadenseite die Tiefenachse, ihr Vorzeichen nach aussen und die Querachse.
# (18.11.2026 wieder eingefuegt: bei der Umstellung auf die Bibliothek 497af805 verloren gegangen -> regression.py martinstor, foto_silhouette_profil, masse_aus_profilen, wolke_baender brachen)
SEITEN = {"nord": ("x", -1.0, "y"), "sued": ("x", 1.0, "y"), "ost": ("y", 1.0, "x"), "west": ("y", -1.0, "x")}
def seite_achsen(seite):
    """(tief, sgn, quer) einer Fassadenseite: Punkte der Seite liegen bei sgn * koordinate[tief] > 0; quer laeuft in der Fassadenebene."""
    return SEITEN[seite.lower()]


def lade_masse(pfad):
    """Masse eines Bauwerks aus JSON laden: {"masse": {"NAME": {"wert": 9.8 | "DB / 2 - 0.8", "quelle": ...}}}.
    Zahlen direkt, Text als Formel ueber die bereits geladenen Namen (Reihenfolge der Datei). Rueckgabe: dict NAME -> float."""
    roh = json.load(open(pfad))["masse"]; w = {}
    for name, eintrag in roh.items():
        v = eintrag["wert"]
        w[name] = float(v) if not isinstance(v, str) else float(eval(v, {"__builtins__": {}}, dict(w)))
    return w


def spitzbogen(halb, kaempfer, scheitel, unten=-0.6, nseg=24, tief=0.3):
    """Querschnitt (quer, hoch) eines Spitzbogens aus zwei Kreisboegen: halbe lichte Breite, Kaempferhoehe, Scheitelhoehe; Pfeiler bis 'unten'."""
    h = scheitel - kaempfer
    if h < halb:                                                          # GEDRUECKTER Spitzbogen: zwei Kreisboegen, Mittelpunkte UNTER der Kaempferlinie (tief = 0,3 x halbe Breite, ANNAHME) -
        d = tief * halb; c = (h * h + 2 * h * d - halb * halb) / (2 * halb); r = float(np.hypot(halb + c, d)); w_a = np.arctan2(d, halb + c); w_b = np.arctan2(h + d, c)      # 16.11.2026: erst waagerechter Sturz (falsch), dann Vier-Zentren-Bogen
        re = [[-c + r * np.cos(w), kaempfer - d + r * np.sin(w)] for w in np.linspace(w_a, w_b, nseg)]                                                                      # (Nutzerbild: "spitzes Fehlerding" - Schultern zu flach, Spitze aufgesetzt); Foto zeigt glatte Boegen bis zur Spitze
        return CrossSection([[[-halb, unten], [halb, unten]] + re[:-1] + [[-x, z] for x, z in re[::-1]]])
    r = (halb * halb + h * h) / (2 * halb); w0 = np.arcsin(h / r)
    re = [[-(r - halb) + r * np.cos(w), kaempfer + r * np.sin(w)] for w in np.linspace(0, w0, nseg)]
    return CrossSection([[[-halb, unten], [halb, unten]] + re[:-1] + [[-x, z] for x, z in re[::-1]]])


def rundbogen(breite, unten, scheitel, nseg=20):
    """Querschnitt (quer, hoch) einer Rundbogenoeffnung: Breite, Unterkante, Scheitel (Halbkreis oben)."""
    r = breite / 2; return CrossSection([[[-r, unten], [r, unten]] + [[r * np.cos(w), scheitel - r + r * np.sin(w)] for w in np.linspace(0, np.pi, nseg)]])


class Wand:
    """Senkrechte Wandebene durch die Ecken a, b (Grundriss, Modellrahmen); 'aussen' = irgendein Punkt vor der Wand."""
    def __init__(self, a, b, aussen):
        self.a = np.array(a, float); b = np.array(b, float); self.t = (b - self.a) / np.linalg.norm(b - self.a); n = np.array([self.t[1], -self.t[0]])
        self.n = n if (np.array(aussen, float) - self.a) @ n > 0 else -n; self.laenge = float(np.linalg.norm(b - self.a))
        self.spiegel = (self.t[0] * self.n[1] - self.t[1] * self.n[0]) > 0          # (t, z, n) linkshaendig -> Querschnitte in u spiegeln, damit die Matrix eine Drehung bleibt
    def matrix(self, u0=0.0):
        s = -1.0 if self.spiegel else 1.0; o = self.a + u0 * self.t
        return [[s * self.t[0], 0.0, self.n[0], o[0]], [s * self.t[1], 0.0, self.n[1], o[1]], [0.0, 1.0, 0.0, 0.0]]
    def punkt(self, u, z, w=0.0): return [self.a[0] + u * self.t[0] + w * self.n[0], self.a[1] + u * self.t[1] + w * self.n[1], z]
    def prisma(self, querschnitt, u, w0, w1):
        """Querschnitt (quer um u, hoch = z) von w0 bis w1 durch die Wand ziehen (w0 < 0 = in die Wand hinein)."""
        return M.extrude(querschnitt, w1 - w0).translate((0, 0, w0)).transform(self.matrix(u))
    def kasten(self, u0, u1, z0, z1, w0, w1): return M.hull_points([self.punkt(u, z, w) for u in (u0, u1) for z in (z0, z1) for w in (w0, w1)])
    def ort(self, u0, u1, z0, z1, w0, w1):
        """Raum von kasten(...) als Register-Prisma dict(xy, z) im Modellrahmen (gestalt_quelle.annahme, tools/erfindung_tor.py; 10.12.2026)."""
        return dict(xy=[[round(float(c), 3) for c in self.punkt(u, 0.0, w)[:2]] for u, w in ((u0, w0), (u1, w0), (u1, w1), (u0, w1))], z=[round(float(z0), 3), round(float(z1), 3)])
    def huelle(self, pts): return M.hull_points([self.punkt(u, z, w) for u, z, w in pts])
    def scheibe(self, u, z, durchmesser, w0, w1, nseg=64): return M.cylinder(w1 - w0, durchmesser / 2, durchmesser / 2, nseg).translate((0, 0, w0)).transform(self.matrix(u)).translate((0, 0, z))
    def fenster(self, u0, u1, z0, z1, w, tiefe=0.12, teiler=(), kaempfer=None, b=0.07, rahmen=0.05, sprossen=(), b_sprosse=0.03):
        """Rechteckfenster in einer Wandflaeche bei w: liefert (abzug, zusatz). Nische 'tiefe' tief; Rahmen, Pfosten (teiler = u-Lagen) und Kaempfer (z) 'b' breit,
        5 cm hinter der Wandflaeche (so misst pruefstand.ebene_oeffnungen mit tiefe 0,03 die volle Nischenbreite). koerper = koerper - abzug + zusatz."""
        v0, v1 = w - tiefe - 0.01, w - 0.05; K_ = self.kasten; e = 0.005          # e: Rahmen greifen 5 mm in die Laibung (deckungsgleiche Flaechen gaben Splitterkoerper)
        zus = K_(u0 - e, u0 + rahmen, z0 - e, z1 + e, v0, v1) + K_(u1 - rahmen, u1 + e, z0 - e, z1 + e, v0, v1) + K_(u0 - e, u1 + e, z0 - e, z0 + rahmen, v0, v1) + K_(u0 - e, u1 + e, z1 - rahmen, z1 + e, v0, v1)
        for t_ in teiler: zus = zus + K_(t_ - b / 2, t_ + b / 2, z0 - e, z1 + e, v0, v1)
        if kaempfer: zus = zus + K_(u0 - e, u1 + e, kaempfer - b / 2, kaempfer + b / 2, v0, v1)
        for a0, c0, a1, c1 in sprossen: zus = zus + self.stab((a0, c0), (a1, c1), b_sprosse, v0, v1 - 0.01)      # Sprossen (u0, z0, u1, z1) aus fenster_aus_parsing.py, 1 cm hinter den Pfosten
        DURCH.append((self, u0, u1, z0, z1, w - tiefe))                    # fuer aushoehlen(): Fenster = echtes Loch (Nutzer 16.11.2026)
        return K_(u0, u1, z0, z1, w - tiefe, w + 0.02), zus
    def stab(self, p, q, b, w0, w1):
        """Gerader Stab von p = (u, z) nach q = (u, z), Breite b, von w0 bis w1 vor der Wand (Zeiger, Ziffernstriche, Leisten)."""
        p = np.array(p, float); q = np.array(q, float); d = q - p; d = d / np.linalg.norm(d); s = np.array([-d[1], d[0]]) * b / 2
        return self.huelle([(c[0], c[1], w_) for c in (p + s, p - s, q + s, q - s) for w_ in (w0, w1)])
    def galerie(self, u0, u1, z_boden, z_holm, z_dach, w, pfosten=3, streben=6, z_fuss=None, boden=0.35, b=0.22, tafeln=True, knaggen=True, w_wand=-0.05,
                bruestung=True, b_strebe=0.2, knagge_dicke=0.06, konsolen=None, nur_koepfe=False, knagge_richtung=None):
        """Auskragende Holzgalerie / Holzerker vor einer Wand (GENERISCH, Nutzer 16.11.2026: "lerne daraus und baue generische Tools").
        u0..u1 Breite, z_boden Unterkante Schwelle, z_holm Oberkante Bruestung, z_dach Oberkante der Pfosten (Anschluss Vordach), w Ausladung.
        Teile: Bodenplatte, Schwelle und Holm als vorstehende Riegel, geschlossene Bruestung, 'pfosten' Pfosten (Zahl oder Liste von u-Lagen),
        tafeln=True: Fuellung zwischen den Pfosten oberhalb des Holms (bemalte Tafeln, verglaste oder verbretterte Felder), 7 cm hinter der Pfostenflucht;
        knaggen=True: dreieckige Knaggen beidseits jedes Pfostens im Bruestungsband; 'streben' Kopfstreben vom Wandfuss z_fuss unter den Boden (0 = keine).
        Gemessen werden muessen nur u0, u1, z_boden, z_holm, z_dach, w und die Zahlen (am Foto zaehlen); Querschnitte sind Standardwerte = ANNAHME.
        29.11.2026 (V3-Rezept in der Kette, tools/galerie_punkte.py): 'streben' auch als Liste von u-Lagen (am Foto gemessen), bruestung=False = offene Bruestung
        (nur Holm + Schwelle + Knaggen, Feld dazwischen offen; Foto 113130: Wandbild hinter dem Holm sichtbar), b_strebe = Strebenbreite, knagge_dicke = Knaggenstaerke
        (Druck: >= 0,8 mm bei 1:87 = 0,07 m). Standardwerte = bisheriges Verhalten (schwab_v3 unveraendert).
        30.11.2026: konsolen = dict(h, b) -> BALKENKOPF/Konsole je Strebe: Balken unter dem Boden von der Wand bis zur Schwellenflucht, Hoehe h, Breite b
        (gemessen: tools/galerie_punkte.konsole_mass); die Strebe laeuft in ihn hinein. None = keine (bisher).
        16.12.2026 (F2, Fleck #2 'gespiegelt', Foto commons_orig2__051): knagge_richtung = RICHTUNG der Knaggen aus den Fotokanten (galerie_punkte.knaggen_richtung):
        'unten' = Lambda (breit auf der Schwelle, Spitze oben am Pfosten unter dem Holm, ganze Feldhoehe), 'oben'/None = V wie bisher (breit unter dem Holm, Spitze unten)."""
        K = self.kasten; ups = list(np.linspace(u0 + b / 2, u1 - b / 2, pfosten)) if np.isscalar(pfosten) else list(pfosten)
        g = K(u0, u1, z_boden, z_boden + boden, w_wand, w) + K(u0, u0 + 0.15, z_boden, z_holm, w_wand, w) + K(u1 - 0.15, u1, z_boden, z_holm, w_wand, w)
        if bruestung: g = g + K(u0, u1, z_boden, z_holm, w - 0.15, w)
        g = g + K(u0 - 0.05, u1 + 0.05, z_holm - 0.20, z_holm + 0.08, w - b, w + 0.06) + K(u0 - 0.05, u1 + 0.05, z_boden, z_boden + 0.22, w - b, w + 0.05)       # Holm und Schwelle stehen vor
        for up in ups:
            g = g + K(up - b / 2, up + b / 2, z_boden, z_dach, w - b, w + 0.02)
            if knaggen:
                for sg in (-1.0, 1.0):
                    kw_ = (w - 0.02, w - 0.02 + knagge_dicke)
                    if not (u0 + 0.3 < up + sg * 0.5 < u1 - 0.3): continue
                    if knagge_richtung == "unten":      # Lambda: Fuss auf der Schwelle (Oberkante z_boden + 0,22), Kopf am Pfosten unter dem Holm (z_holm - 0,20)
                        zs_, zk_ = z_boden + 0.22, z_holm - 0.2
                        g = g + self.huelle([(up + sg * b / 2, zk_, w_) for w_ in kw_] + [(up + sg * b / 2, zs_, w_) for w_ in kw_] + [(up + sg * (b / 2 + 0.38), zs_, w_) for w_ in kw_])
                    else: g = g + self.huelle([(up + sg * b / 2, z_holm - 0.2, w_) for w_ in kw_] + [(up + sg * (b / 2 + 0.38), z_holm - 0.2, w_) for w_ in kw_] + [(up + sg * b / 2, z_holm - 0.62, w_) for w_ in kw_])
        if tafeln:
            for ua, ub in zip(ups[:-1], ups[1:]): g = g + K(ua + b / 2 - 0.01, ub - b / 2 + 0.01, z_holm, z_dach, w - 0.17, w - 0.07)
            g = g + K(u0, u0 + 0.1, z_holm, z_dach, w_wand, w - 0.05) + K(u1 - 0.1, u1, z_holm, z_dach, w_wand, w - 0.05)                                      # Seiten geschlossen
        if streben and z_fuss is not None:
            hb_ = b_strebe / 2
            for us in (np.linspace(u0 + 0.3, u1 - 0.3, streben) if np.isscalar(streben) else list(streben)):
                if not nur_koepfe: g = g + self.huelle([(us + du, z_boden, w_) for du in (-hb_, hb_) for w_ in (w - 0.3, w - 0.05)] + [(us + du, z_, w_wand) for du in (-hb_, hb_) for z_ in (z_fuss, z_fuss + 0.35)])
                if konsolen: g = g + K(us - konsolen["b"] / 2, us + konsolen["b"] / 2, z_boden - konsolen["h"], z_boden + 0.01, w_wand, w + 0.05)
        return g
    def ortgang_quader(self, first_u, first_z, steigung, bloecke, w, laenge=(0.65, 0.42), schicht=0.30, staerke=0.04, rand=0.25):
        """Stufenquader entlang der Ortgaenge eines Steilgiebels (GENERISCH): je Block (seite +1/-1 = Richtung +u/-u vom First, z_oben, z_unten) liegen Quader am Ortgang
        und greifen abwechselnd lang/kurz in die Giebelflaeche (Schichthoehe ~'schicht'). Platte 'staerke' vor der Wandflaeche w. rand = Abstand der Quaderaussenkante
        von der Ortganglinie (Dachueberstand/Ortgangbrett). Zu messen: First (u, z), Neigung dz/du, je Block z_oben/z_unten; Laengen = Standard (am Foto pruefen)."""
        k = None
        for seite, zo, zu in bloecke:
            n = max(1, int(round((zo - zu) / schicht))); h = (zo - zu) / n
            for i in range(n):
                z1 = zo - i * h; z0 = z1 - h; ua = first_u + seite * ((first_z - z0) / steigung - rand); L = laenge[i % 2]       # Aussenkante am unteren Blockrand auf der Ortganglinie
                q = self.huelle([(u_, z_, w_) for w_ in (w - 0.01, w + staerke) for u_, z_ in ((ua, z0), (ua - seite * L, z0), (ua - seite * L, z1 - 0.01), (ua - seite * h / steigung, z1 - 0.01))])
                k = q if k is None else k + q
        return k
    def linienzug(self, pts, b, w0, w1):
        """Stab entlang eines Linienzugs (u, z)-Punkte (Masswerk, Ranken, geschwungene Leisten)."""
        k = None
        for p, q in zip(pts[:-1], pts[1:]):
            if np.hypot(q[0] - p[0], q[1] - p[1]) < 1e-4: continue
            s_ = self.stab(p, q, b, w0, w1); k = s_ if k is None else k + s_
        return k
    def masswerk_fischblase(self, u0, u1, z0, z1, w0, w1, b=0.07, n=14):
        """Vereinfachtes Fischblasen-Masswerk fuer ein Bruestungsfeld (spaetgotisch): Ring in der Mitte mit S-Schwung (zwei Blasen), links und rechts je zwei
        spitz zulaufende Blasen (Bogenstaebe zur Feldmitte der Schmalseite) und eine Mittelrippe. Form nach Foto 113529 (Loggia Schwabentor-Nachbarhaus), Einzelkurven ANNAHME.
        Liefert die Staebe; das Feld vorher ausschneiden: koerper - kasten(u0, u1, z0, z1, ...) + masswerk."""
        cu, cz = 0.5 * (u0 + u1), 0.5 * (z0 + z1); h = 0.5 * (z1 - z0); L = 0.5 * (u1 - u0); R = min(h - b / 2, 0.45 * L); t = np.linspace(0, 1, n)
        ring = [(cu + R * np.cos(a_), cz + R * np.sin(a_)) for a_ in np.linspace(0, 2 * np.pi, 33)]
        s_kurve = [(cu + 0.5 * R * np.sin(a_), cz + 0.5 * R + 0.5 * R * np.cos(a_)) for a_ in np.linspace(0, np.pi, n)] + [(cu - 0.5 * R * np.sin(a_), cz - 0.5 * R + 0.5 * R * np.cos(a_)) for a_ in np.linspace(0, np.pi, n)]
        k = self.linienzug(ring, b, w0, w1) + self.linienzug(s_kurve, b, w0, w1)
        def bez(p0, p1, p2): return [((1 - x) ** 2 * p0[0] + 2 * x * (1 - x) * p1[0] + x * x * p2[0], (1 - x) ** 2 * p0[1] + 2 * x * (1 - x) * p1[1] + x * x * p2[1]) for x in t]
        for sg in (-1.0, 1.0):
            e = cu + sg * (L + 0.01); a0 = cu + sg * R * 0.8
            for sz in (-1.0, 1.0):
                k = k + self.linienzug(bez((a0, cz + sz * R * 0.6), (cu + sg * 0.5 * (R + L), cz + sz * (h + 0.25 * h)), (e, cz + sz * 0.15 * h)), b, w0, w1)       # aeusserer Blasenbogen
                k = k + self.linienzug(bez((cu + sg * R, cz), (cu + sg * 0.5 * (R + L), cz + sz * 0.55 * h), (e, cz + sz * 0.9 * h)), b, w0, w1)                 # innerer Gegenschwung zur Feldecke
        return k ^ self.kasten(u0 - 0.01, u1 + 0.01, z0 - 0.01, z1 + 0.01, w0 - 0.01, w1 + 0.01)
    def blendfeld_mandel(self, u0, u1, z0, z1, w, tiefe=0.04, b=0.05, n=16):
        """Blendmasswerk-Feld (NICHT durchbrochen): vertieftes Feld mit stehender Mandel (zwei Spitzboegen) und S-Schwung darin - Bruestungsfelder spaetgotischer Erker.
        Liefert (abzug, zusatz) wie fenster(): koerper = koerper - abzug + zusatz. Zu messen: Feldrechteck; Kurven nach Foto 113857 vereinfacht (ANNAHME)."""
        cu, cz = 0.5 * (u0 + u1), 0.5 * (z0 + z1); h = 0.5 * (z1 - z0) - b; L = min(0.5 * (u1 - u0) - b, 0.55 * h); t = np.linspace(0, 1, n); w0, w1 = w - tiefe - 0.01, w
        def bez(p0, p1, p2): return [((1 - x) ** 2 * p0[0] + 2 * x * (1 - x) * p1[0] + x * x * p2[0], (1 - x) ** 2 * p0[1] + 2 * x * (1 - x) * p1[1] + x * x * p2[1]) for x in t]
        k = None
        for sg in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                s_ = self.linienzug(bez((cu + sg * L, cz), (cu + sg * L, cz + sz * 0.65 * h), (cu, cz + sz * h)), b, w0, w1); k = s_ if k is None else k + s_
        k = k + self.linienzug(bez((cu, cz + h), (cu + 0.9 * L, cz + 0.45 * h), (cu, cz)) + bez((cu, cz), (cu - 0.9 * L, cz - 0.45 * h), (cu, cz - h)), b, w0, w1)
        return self.kasten(u0, u1, z0, z1, w - tiefe, w + 0.02), k ^ self.kasten(u0 - 0.005, u1 + 0.005, z0 - 0.005, z1 + 0.005, w0, w1)
    def zifferblatt(self, u, z, d_aussen, d_innen, zeit=(2, 5), k=1.0, w_ring=0.10, w_feld=0.06):
        """Turmuhr-Details AUF einer vorhandenen Ringscheibe (Ring bis w_ring, Innenfeld bis w_feld vor der Wand): Wulst aussen und innen, 12 roemische Ziffern
        (radial, Fuss zur Mitte, IIII statt IV wie an Turmuhren ueblich), Nabe, Stundenzeiger mit Sonne und Mondsichel am Gegenende, Minutenzeiger mit Pfeil.
        Masse relativ zum Durchmesser (Ablesung Schwabentor Sued, entzerrtes Foto commons 127); k = Laengenfaktor fuer Tiefen/Breiten (Rohrahmen). Zeit = ANNAHME."""
        ra, ri = d_aussen / 2, d_innen / 2; sr = 1.0 if self.t @ np.array([-self.n[1], self.n[0]]) > 0 else -1.0; S = self.scheibe; e = 0.01 * k
        def P(r, phi, dx=0.0, dy=0.0):                                     # Uhrwinkel phi im Uhrzeigersinn ab 12; dx entlang des Uhrzeigersinns, dy nach aussen
            return (u + sr * (r * np.sin(phi) + dx * np.cos(phi) + dy * np.sin(phi)), z + r * np.cos(phi) - dx * np.sin(phi) + dy * np.cos(phi))
        t = (S(u, z, d_aussen, w_ring - e, w_ring + 0.04 * k) - S(u, z, d_aussen - 0.14 * k, w_ring - 2 * e, w_ring + 0.1 * k)) + (S(u, z, d_innen + 0.13 * k, w_feld - e, w_ring + 0.04 * k) - S(u, z, d_innen, w_feld - 2 * e, w_ring + 0.1 * k))
        rm = (ri + ra) / 2; h = 0.70 * (ra - ri) ; b = 0.075 * k; a_ = 0.13 * h / 0.63; w0, w1 = w_ring - e, w_ring + 0.03 * k
        for n_, txt in enumerate(("I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"), 1):
            phi = np.radians(30.0 * n_); br = [0.11 * h / 0.63 if c == "I" else 2 * a_ + 0.06 * h for c in txt]; x = -sum(br) / 2
            for c, bw in zip(txt, br):
                xm = x + bw / 2; x += bw
                if c == "I": t = t + self.stab(P(rm, phi, xm, -h / 2), P(rm, phi, xm, h / 2), b, w0, w1)
                elif c == "V": t = t + self.stab(P(rm, phi, xm - a_, h / 2), P(rm, phi, xm, -h / 2), b, w0, w1) + self.stab(P(rm, phi, xm + a_, h / 2), P(rm, phi, xm, -h / 2), b * 0.6, w0, w1)
                else: t = t + self.stab(P(rm, phi, xm - a_, h / 2), P(rm, phi, xm + a_, -h / 2), b, w0, w1) + self.stab(P(rm, phi, xm - a_, -h / 2), P(rm, phi, xm + a_, h / 2), b * 0.6, w0, w1)
        ph = np.radians(30.0 * (zeit[0] % 12) + 0.5 * zeit[1]); pm = np.radians(6.0 * zeit[1]); v0, v1, v2 = w_feld - e, w_feld + 0.10 * k, w_feld + 0.16 * k
        t = t + S(u, z, 0.30 * k, v0, v2 + 0.03 * k)                                                                            # Nabe traegt beide Zeiger
        t = t + self.stab(P(0.74 * ri, ph + np.pi), P(0.80 * ri, ph), 0.07 * k, v1 - 0.03 * k, v1) + S(*P(0.80 * ri, ph), 0.36 * ri, v1 - 0.03 * k, v1 + 0.02 * k)      # Stundenzeiger + Sonne
        mo = P(0.62 * ri, ph + np.pi); mi = P(0.62 * ri - 0.07 * ri, ph + np.pi, 0.05 * ri)
        t = t + (S(*mo, 0.34 * ri, v1 - 0.03 * k, v1) - S(*mi, 0.28 * ri, v1 - 0.05 * k, v1 + 0.02 * k))                         # Mondsichel am Gegenende
        t = t + self.stab(P(0.62 * ri, pm + np.pi), P(ra - 0.30 * (ra - ri), pm), 0.05 * k, v2 - 0.03 * k, v2)                   # Minutenzeiger bis in den Ziffernring
        sp = ra - 0.30 * (ra - ri); t = t + self.huelle([(c[0], c[1], w_) for c in (P(sp + 0.22 * ri, pm), P(sp - 0.10 * ri, pm, 0.07 * ri), P(sp - 0.10 * ri, pm, -0.07 * ri)) for w_ in (v2 - 0.03 * k, v2)])
        return t
    def halbraum_innen(self, koerper):
        """Koerper an der Wandebene abschneiden (alles VOR der Ebene faellt weg)."""
        return koerper.trim_by_plane((-self.n[0], -self.n[1], 0.0), float(-(self.n @ self.a)))
    def versetzt(self, d):
        """Parallele Wand, um d nach aussen (d < 0 = nach innen) verschoben; u-Ursprung und Richtung bleiben (u-Werte der alten Wand gelten weiter)."""
        a = self.a + d * self.n; return Wand(a, a + self.laenge * self.t, aussen=a + self.n)


def _wv_dreh(K, ok_, nk, p):
    """18.12.2026 P0-C: gedrehte Wand (Eintrag mit drehung_grad, tools/turm_vektor.py eckwand): w_soll gilt am Bezugspunkt o des Eintrags, entlang der Wand
    (u = (p - o).d, d = n um +90 Grad) w(u) = w_soll - u tan(drehung). Ohne Punkt p oder ohne Drehung 0."""
    g = K.get("drehung_grad")
    if p is None or not g: return 0.0
    dk = np.array([-nk[1], nk[0]]); return -float((np.asarray(p, float)[:2] - ok_) @ dk) * float(np.tan(np.radians(float(g))))


def wandversatz_fassade(korrekturen_json, o, n, winkel=5.0, abstand=0.3, z=None, p=None):
    """Gesetzte Wandlage (m, + = aussen) der Fassade mit Bezugspunkt o / Normale n aus audit/schleife_korrekturen.json (Eintraege art 'wandversatz', angenommen != false:
    tools/wandlage_fotokanten.py, tools/ebenen_schleife.py), zugeordnet ueber Normale (< winkel Grad) und Ebenenabstand (< abstand m) wie fassade_ortho.wandversatz.
    Mehrere Eintraege: der tiefste (wie korrekturen_aus_json: die Wand steht dort, wo die tiefste Korrektur sie hinsetzt). Ohne Eintrag 0.
    z = (z_unten, z_oben) (24.11.2026): nur Eintraege, deren Scheibe z0..z1 diesen Hoehenbereich ueberlappt (Umgang ueber der Fassaden-Oberkante bleibt auf der alten Wand).
    p = (x, y) (18.12.2026): Lage der gedrehten Wand (Eintrag drehung_grad) an dieser Stelle statt am Bezugspunkt (Ortsteine: gebaute Ecke der Nachbarwand)."""
    import json, os
    if not korrekturen_json or not os.path.exists(korrekturen_json): return 0.0
    try: KK = json.load(open(korrekturen_json)).get("korrekturen", [])
    except Exception: return 0.0
    n = np.asarray(n, float)[:2]; o = np.asarray(o, float)[:2]; ws = []
    # 07.12.2026 ABW107: 'wandversatz_abschnitt' (tools/turm_vektor.py, Absatz des Turmkoerpers) gilt nur fuer Abfragen MIT Hoehe, deren Mitte in seinem Abschnitt
    # liegt, und ersetzt dort die durchgehende Wandlage (Ortsteine je Stein, Umgang oben). Ohne Hoehe (Fenster, Messflaeche) unveraendert.
    if z is not None:
        zm = 0.5 * (float(z[0]) + float(z[1])); wa = []
        for K in KK:
            if K.get("art") != "wandversatz_abschnitt" or K.get("angenommen") is False or "w_soll" not in K or K.get("z0") is None or K.get("z1") is None: continue
            if not (float(K["z0"]) <= zm <= float(K["z1"])): continue
            try: nk = np.asarray(K["n"], float)[:2]; ok_ = np.asarray(K["o"], float)[:2]
            except Exception: continue
            if nk @ n > np.cos(np.radians(winkel)) and abs((ok_ - o) @ n) < abstand: wa.append(float(K["w_soll"]) + float((ok_ - o) @ n) + _wv_dreh(K, ok_, nk, p))
        if wa: return min(wa)
    for K in KK:
        if K.get("art") != "wandversatz" or K.get("angenommen") is False or "w_soll" not in K: continue
        try: nk = np.asarray(K["n"], float)[:2]; ok_ = np.asarray(K["o"], float)[:2]
        except Exception: continue
        if z is not None and K.get("z0") is not None and K.get("z1") is not None and not (float(K["z0"]) < z[1] and z[0] < float(K["z1"])): continue
        if nk @ n > np.cos(np.radians(winkel)) and abs((ok_ - o) @ n) < abstand: ws.append(float(K["w_soll"]) + float((ok_ - o) @ n) + _wv_dreh(K, ok_, nk, p))
    return min(ws) if ws else 0.0


WANDBAND_MIN_M = 0.02   # m: kleinster am Koerper gemessener Wandlagen-Sprung zwischen zwei Hoehenbaendern, ab dem ein Anbauteil je Band gebaut wird (ABW108; darunter eine Lage)


def wand_hoehenbaender(korrekturen_json, o, n, z0, z1, winkel=5.0, abstand=0.3):
    """Hoehenbaender [(za, zb), ...] von z0 bis z1, in denen die gesetzte Wandlage (wandversatz_fassade MIT Hoehe) einer Wand konstant ist.
    07.12.2026 ABW108 (Klasse: Anbauteile lasen EINE Wandlage je Wand, der Turmkoerper ist gestuft - Reliefplatten und Uhr, ueber die Platte auch die Ortsteine, standen
    oben an der alten Lage und rahmten die zurueckgesetzte Wand ein): Bruchstellen = z0/z1 der Eintraege 'wandversatz_abschnitt' (tools/turm_vektor.abschnitt_korrekturen,
    dieselbe Quelle wie der gestufte Koerper turm_vektor.wand_teil), Zuordnung wie wandversatz_fassade (Normale < winkel Grad, Ebenenabstand < abstand m).
    Ohne Abschnitt [(z0, z1)]."""
    import json, os
    z0, z1 = float(z0), float(z1)
    if not korrekturen_json or not os.path.exists(korrekturen_json) or z1 <= z0: return [(z0, z1)]
    try: KK = json.load(open(korrekturen_json)).get("korrekturen", [])
    except Exception: return [(z0, z1)]
    n = np.asarray(n, float)[:2]; o = np.asarray(o, float)[:2]; br = set()
    for K in KK:
        if K.get("art") != "wandversatz_abschnitt" or K.get("angenommen") is False or "w_soll" not in K: continue
        try: nk = np.asarray(K["n"], float)[:2]; ok_ = np.asarray(K["o"], float)[:2]
        except Exception: continue
        if not (nk @ n > np.cos(np.radians(winkel)) and abs((ok_ - o) @ n) < abstand): continue
        for zz in (K.get("z0"), K.get("z1")):
            if zz is not None and z0 < float(zz) < z1: br.add(round(float(zz), 4))
    zs = [z0] + sorted(br) + [z1]
    return [(a_, b_) for a_, b_ in zip(zs[:-1], zs[1:])]


def wand_gesetzt(korrekturen_json, F, z=None):
    """Bezugspunkt einer Fassade F (o, n aus einer Bauteil-JSON, LoD2-Ebene) auf die GESETZTE Wandlage verschoben (wandversatz_fassade) -> (o_neu, wv).
    Fuer alle Bauteile, die an einer Fassade haengen oder in sie schneiden (Oeffnungen, Laube, Wandbild-Oeffnungen): Tiefen gelten ab der gebauten Wand, nicht ab LoD2."""
    o = np.array(F["o"], float); wv = wandversatz_fassade(korrekturen_json, o, F["n"], z=z)
    return o + wv * np.array(F["n"], float)[:len(o)], wv


def _n_fotos(v):
    """Fotozahl aus einem Messfeld (Zahl oder Liste der Fotos); unbekannt = 0 (dann ist die Foto-Messung ungueltig, gestalt_quelle.gueltig)."""
    if isinstance(v, bool) or v is None: return 0
    if isinstance(v, (int, float)): return int(v)
    try: return len(v)
    except TypeError: return 0


def wand_lokal(koerper, W, u0, u1, z0, z1, rand=0.3, min_versatz=0.02, max_spanne=0.05):
    """Lage der GEBAUTEN Wand um ein Rechteck (Fenster/Nische) u0..u1, z0..z1 (29.11.2026, Grundkoerper aus Fotokanten R3: Westwand ~1 Grad gedreht -> an den
    Wandenden bis 0,1 m vor/hinter der Fassadenebene; Fenster wurden dort parallel zur Messebene geschnitten bzw. von der Vorsatz-Sonde verworfen).
    Stab-Sonden links/rechts neben dem Rechteck (3 Hoehen) und darunter; Median dw. Liegen die Sonden einig (Spanne <= max_spanne) und |dw| >= min_versatz,
    wird ein um dw verschobener Rahmen geliefert. -> (W_lokal, dw, vermerk). FENSTER_PARALLEL=1 = alter Stand."""
    if os.environ.get("FENSTER_PARALLEL") == "1": return W, 0.0, ""
    h = z1 - z0; pr = [(u_, z0 + f * h) for u_ in (u0 - rand, u1 + rand) for f in (0.25, 0.5, 0.75)] + [(0.5 * (u0 + u1), z0 - 0.15)]
    ws = [w for w in (flaeche_w(koerper, W, u_, z_, w_aussen=0.6, w_innen=-0.6, schritt=0.005) for u_, z_ in pr) if w is not None]
    if len(ws) < 3: return W, 0.0, ""
    dw = float(np.median(ws)); sp = float(max(ws) - min(ws))
    if abs(dw) < min_versatz: return W, 0.0, ""
    if sp > max_spanne: return W, 0.0, f"Wand um u {u0:.2f}..{u1:.2f} uneinig (Sonden-Spanne {sp:.3f} m) - Fenster auf der Fassadenebene"
    a_ = W.a + dw * W.n
    return Wand(a_, a_ + W.t, aussen=a_ + W.n), dw, f"Fenster u {u0:.2f}..{u1:.2f}: gebaute Wand {dw:+.3f} m gegen die Fassadenebene ({len(ws)} Sonden, Spanne {sp:.3f}) - Fenster dort geschnitten"


def gewaende_bauart():
    """29.11.2026 (Abnahme Fenster Runde 2, OFFENE Nutzerfrage: steht die Sandstein-Rahmung vor der Wand oder ist sie buendig?): Schalter RCPARK_GEWAENDE_BAUART
    'erhaben' (Standard = bisheriges Verhalten: Relief mit gemessener bzw. Mindest-Staerke) oder 'buendig' (kein Relief; Umriss als gravierte MALKANTE, Rille
    Druckmindestmass breit/tief entlang der Quaderstufen). Unbekannter Wert -> 'erhaben' (kein stilles Umbauen)."""
    import os
    b = os.environ.get("RCPARK_GEWAENDE_BAUART", "auto").strip().lower()
    return b if b in ("erhaben", "buendig", "auto") else "auto"


def gewaende_bauart_fuer(G):
    """29.11.2026 (Nutzer: 'das, was Sweet-Spot-maessig den Realismus erhoeht' -> die MESSUNG entscheidet): Standard 'auto' = je Oeffnung die gemessene Bauart
    (loch_gewaende.gewaende_bauart_messen: Ebenen-Sweep Rahmung gegen Putz) - 'erhaben' nur mit gemessenem Vorstand, sonst (buendig ODER Tiefe nicht belegt)
    'buendig' mit Malkante. 'erhaben'/'buendig' als feste Werte fuer A/B."""
    b = gewaende_bauart()
    if b != "auto": return b
    G = G or {}
    # Integration 01.12.2026: Eintraege aus tools/oeffnung_bauart.py (30.11., V3-Rezept Steingewaende) tragen gemessene STEINE mit gueltiger Foto-Messung, aber
    # keine Bauart-Messung (bauart_mess schreibt nur loch_gewaende). Dort bleibt es beim Stand 30.11.: Gewaende/Steine erhaben (Hoehe ANNAHME Druckmindestmass, im Beleg vermerkt).
    if not G.get("bauart_mess") and str((G.get("gestalt_quelle") or {}).get("werkzeug") or "") == "oeffnung_bauart": return "erhaben"
    return "erhaben" if (G.get("bauart_mess") or {}).get("bauart") == "erhaben" else "buendig"


def gewaende_mindest():
    """29.11.2026 Runde 8 (Abnahme r7: buendige Rahmung im Rohmodell praktisch unsichtbar, Nutzerfrage offen): MODELLBAU-REGEL, keine Messung.
    RCPARK_GEWAENDE_MINDEST_MM = Druckmass im Modell (mm, Standard 0 = rein gemessen). > 0: eine als buendig gemessene Rahmung tritt um GENAU dieses Mass vor die
    Wand (Form des Rands weiter aus den Fotos). -> m in echt (mm x SCALE / 1000)."""
    import os
    try: mm = float(os.environ.get("RCPARK_GEWAENDE_MINDEST_MM", "0") or 0.0)
    except ValueError: mm = 0.0
    return max(mm, 0.0) * float(os.environ.get("SCALE", "87")) / 1000.0


def gewaende_form(G, druck_min):
    """Bauart + Vorstand je Oeffnung -> (art 'erhaben'|'buendig', hoehe m, vermerk). Gemessen erhaben: max(Messhoehe, Druckmindestmass) wie bisher. Gemessen buendig
    (oder nicht belegt) mit gewaende_mindest() > 0: erhaben um genau den Modellbau-Vorstand, Vermerk 'ANNAHME Modellbau-Regel'. Sonst buendig (0)."""
    b = gewaende_bauart_fuer(G)
    if b == "erhaben": return "erhaben", max(float((G or {}).get("hoehe") or 0.0), druck_min), ""
    m = gewaende_mindest()
    if m > 0: return "erhaben", m, f"gemessen buendig, Modellbau-Vorstand {m / float(__import__('os').environ.get('SCALE', '87')) * 1000:.2f} mm (ANNAHME Modellbau-Regel)"
    return "buendig", 0.0, ""


def wand_versetzt(W, w):
    """Gleiche Wand um w (m) entlang der Aussennormalen verschoben (Rillen auf der echten Oberflaeche / Plattenvorderseite statt auf der Fassadenebene)."""
    return Wand(np.array(W.punkt(0, 0, w))[:2], np.array(W.punkt(1, 0, w))[:2], aussen=np.array(W.punkt(0, 0, w + 1.0))[:2])


def gewaende_malkante(W, umriss, rille):
    """BUENDIGES GEWAENDE: Rille (Breite = Tiefe = rille) innen entlang des Gewaende-Umrisses (Quelle der Gestalt: Wandbild-Umriss aus den Fotokanten, loch_gewaende).
    -> Manifold zum Abziehen (w -rille .. +0,05) oder None (Umriss < 3 Punkte / entartet)."""
    if len(umriss or []) < 3: return None
    s_ = -1.0 if W.spiegel else 1.0; P = [[s_ * u, z] for u, z in umriss]
    if sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) < 0: P = P[::-1]
    cs = CrossSection([P]); ring = cs - cs.offset(-float(rille), JoinType.Miter)
    if ring.area() <= 1e-6: return None
    return M.extrude(ring, rille + 0.05).translate((0, 0, -rille)).transform(W.matrix(0))


def fugen_malkanten(W, malkanten, rille):
    """QUADERFUGEN ALS MALKANTEN (29.11.2026; Quelle der Gestalt: loch_gewaende.fugen_messen - Fuge im Wandbild, >= 3 Fotos deckungsgleich auf der Wandebene):
    je Fuge eine Rille (Breite = Tiefe = rille = Druckmindestmass) entlang p0..p1. -> Manifold zum Abziehen oder None."""
    r = float(rille); teile = []
    for m in malkanten or []:
        (ua, za), (ub, zb) = m["p0"], m["p1"]
        if min(abs(ub - ua), abs(zb - za)) > 1e-3:                            # schraege Fuge (Keilsteinfuge, Strahl um den Bogenmittelpunkt): gedrehter Quader
            lg = math.hypot(ub - ua, zb - za); nu, nz = -(zb - za) / lg * r / 2, (ub - ua) / lg * r / 2
            teile.append(M.hull_points([W.punkt(u, z, w) for u, z in ((ua + nu, za + nz), (ua - nu, za - nz), (ub + nu, zb + nz), (ub - nu, zb - nz)) for w in (-r, 0.05)]))
            continue
        u0, u1 = min(ua, ub) - (r / 2 if abs(zb - za) > abs(ub - ua) else 0.0), max(ua, ub) + (r / 2 if abs(zb - za) > abs(ub - ua) else 0.0)
        z0, z1 = min(za, zb) - (r / 2 if abs(ub - ua) >= abs(zb - za) else 0.0), max(za, zb) + (r / 2 if abs(ub - ua) >= abs(zb - za) else 0.0)
        if u1 - u0 > 1e-3 and z1 - z0 > 1e-3: teile.append(W.kasten(u0, u1, z0, z1, -r, 0.05))
    if not teile: return None
    out = teile[0]
    for t in teile[1:]: out = out + t
    return out


GEWAENDE_ZEILE = 0.01           # m: Abtastzeile des Gewaende-Umrisses (Rechenraster = Zelle des feinen Wandbilds, 1 cm)
WERKSTEIN_FLAECHE_TOL = 0.15    # Anteil: Werkstein-Umriss weicht in der Flaeche hoechstens so weit vom Wandbild-Umriss ab, sonst Rohumriss (Guard, Bericht)


def _lagen_pass(cs, d_min, zeile):
    """Ein Durchgang von werkstein_umriss: Zeilen (z) -> Lagen -> Vereinigung der Lagen-Rechtecke (CrossSection) oder None."""
    bz = cs.bounds(); umin, zmin, umax, zmax = bz[0], bz[1], bz[2], bz[3]
    zeilen = []                                                               # je Zeile Liste von (links, rechts)
    for k in range(int(math.ceil((zmax - zmin) / zeile))):
        z0 = zmin + k * zeile; z1 = min(z0 + zeile, zmax)
        st = cs ^ CrossSection.square((umax - umin + 2.0, z1 - z0)).translate((umin - 1.0, z0))
        iv = sorted((float(np.min(np.asarray(q)[:, 0])), float(np.max(np.asarray(q)[:, 0]))) for q in st.to_polygons() if len(q) >= 3)
        mg = []
        for a, b in iv:                                                       # ueberlappende Stuecke vereinen
            if mg and a <= mg[-1][1] + 1e-9: mg[-1] = (mg[-1][0], max(mg[-1][1], b))
            else: mg.append((a, b))
        zeilen.append((z0, z1, mg))
    lagen = []                                                                # dict(z0, z1, L[], R[]) je Stueck
    offen = []
    for z0, z1, mg in zeilen:
        neu_offen = []
        for a, b in mg:
            pas = None
            for lg in offen:
                if abs(a - float(np.median(lg["L"]))) <= d_min and abs(b - float(np.median(lg["R"]))) <= d_min: pas = lg; break
            if pas is not None and pas not in neu_offen: pas["L"].append(a); pas["R"].append(b); pas["z1"] = z1; neu_offen.append(pas)
            else:
                lg = dict(z0=z0, z1=z1, L=[a], R=[b]); lagen.append(lg); neu_offen.append(lg)
        offen = neu_offen
    # zu niedrige Lagen (< d_min, nicht druckbar) in die passendste Nachbarlage (gleiche Hoehe angrenzend, kleinste Kantenabweichung)
    for _ in range(len(lagen)):
        kurz = [lg for lg in lagen if lg["z1"] - lg["z0"] < d_min - 1e-9]
        if not kurz or len(lagen) <= 1: break
        lg = min(kurz, key=lambda x: x["z1"] - x["z0"])
        nb = [x for x in lagen if x is not lg and (abs(x["z1"] - lg["z0"]) < 1e-6 or abs(x["z0"] - lg["z1"]) < 1e-6)
              and min(max(x["R"]), max(lg["R"])) > max(min(x["L"]), min(lg["L"]))]
        if not nb: lagen.remove(lg); continue
        ziel = min(nb, key=lambda x: abs(np.median(x["L"]) - np.median(lg["L"])) + abs(np.median(x["R"]) - np.median(lg["R"])))
        ziel["z0"], ziel["z1"] = min(ziel["z0"], lg["z0"]), max(ziel["z1"], lg["z1"]); ziel["L"] += lg["L"]; ziel["R"] += lg["R"]; lagen.remove(lg)
    for lg in lagen: lg["l"], lg["r"] = float(np.median(lg["L"])), float(np.median(lg["R"]))
    # Stufe <= d_min an EINER Kante (die andere Kante machte die neue Lage) ist keine Ohrenstufe: Kante der hoeheren Nachbarlage uebernehmen
    for _ in range(3):
        for lg in sorted(lagen, key=lambda x: x["z1"] - x["z0"]):
            nb = [x for x in lagen if x is not lg and (abs(x["z1"] - lg["z0"]) < 1e-6 or abs(x["z0"] - lg["z1"]) < 1e-6) and min(x["r"], lg["r"]) > max(x["l"], lg["l"])]
            for k_ in ("l", "r"):
                c_ = [x for x in nb if abs(x[k_] - lg[k_]) <= d_min and (x["z1"] - x["z0"]) >= (lg["z1"] - lg["z0"])]
                if c_: lg[k_] = max(c_, key=lambda x: x["z1"] - x["z0"])[k_]
    rechtecke = [CrossSection.square((lg["r"] - lg["l"], lg["z1"] - lg["z0"])).translate((lg["l"], lg["z0"])) for lg in lagen if lg["r"] - lg["l"] > 1e-3]
    if not rechtecke: return None
    return CrossSection.batch_boolean(rechtecke, OpType.Add) if len(rechtecke) > 1 else rechtecke[0]


def werkstein_umriss(umriss, d_min, zeile=None):
    """KET51 (02.12.2026, Kette 1201e fenster_f03/f03_2/f01 "zackig/ausgefranst"; Nutzer: "nur das machen, was wir in V3 gemacht haben"): Gewaende-Umriss
    als WERKSTEIN-VEKTOR statt Farbmasken-Kontur. Die Kontur (loch_gewaende/oeffnung_bauart: Nicht-Wand-Farbe am Loch, approxPolyDP) hat schraege Zacken und
    Kerben je Pixelgruppe; Malkante/Relief folgten ihr (Rille 0,07 m entlang jeder Kerbe = Ring aus Zacken). Ein Steingewaende besteht aus QUADERLAGEN mit
    lotrechten Stossflaechen und waagrechten Lagerfugen (Ohrensteine = Stufen) - Bauart wie V3 (Vektor je Bauteil, Baukasten Werkstein).
    Verfahren (nur der gemessene Umriss, keine neue Quelle): je Zeile (zeile, 1 cm) die u-Ausdehnung des Umrisses; Zeilen zu LAGEN zusammenfassen, solange
    linke und rechte Kante sich um hoechstens d_min (Druckmindestmass) gegen den Median der Lage aendern; eine Lage kuerzer als d_min geht in der Nachbarlage auf
    (nicht druckbar); je Lage ein Rechteck [Median links, Median rechts] -> Vereinigung. Mehrere getrennte Stuecke je Zeile bleiben getrennt (je Stueck eine Lage).
    -> (Punktliste [[u, z], ...] oder None, Bericht dict). None = Guard (Flaeche weicht > WERKSTEIN_FLAECHE_TOL ab / entartet) -> Aufrufer behaelt den Rohumriss."""
    zeile = GEWAENDE_ZEILE if zeile is None else zeile
    if len(umriss or []) < 3: return None, dict(grund="Umriss < 3 Punkte")
    P = [[float(u), float(z)] for u, z in umriss]
    if sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) < 0: P = P[::-1]
    cs = CrossSection([P], FillRule.NonZero); a0 = cs.area()
    if a0 <= 1e-6: return None, dict(grund="Umriss ohne Flaeche (entartet/selbstschneidend)")
    J_ = JoinType.Miter                                                       # Kerben/Spitzen schmaler als d_min (nicht druckbar) weg: schliessen, dann oeffnen
    cs = cs.offset(d_min / 2, J_).offset(-d_min, J_).offset(d_min / 2, J_)
    cs = cs.offset(-d_min / 2, J_).offset(d_min, J_).offset(-d_min / 2, J_)
    if cs.area() <= 1e-6: return None, dict(grund="Umriss schmaler als das Druckmindestmass")
    ws = _lagen_pass(cs, d_min, zeile)                                        # Lagen waagrecht (Lagerfugen) ...
    if ws is None: return None, dict(grund="keine Lage")
    tr_ = lambda c_: CrossSection([[[q[1], q[0]] for q in poly][::-1] for poly in c_.to_polygons()], FillRule.NonZero)
    ws2 = _lagen_pass(tr_(ws), d_min, zeile)                                  # ... dann lotrecht (Stossfugen): Stufen < d_min in z verschwinden ebenso
    if ws2 is not None: ws = tr_(ws2)
    polys = [q for q in ws.to_polygons() if len(q) >= 3]
    if not polys: return None, dict(grund="Vereinigung leer")
    Q = max(polys, key=lambda q: abs(CrossSection([q]).area()))
    a1 = ws.area(); ber = dict(punkte_roh=len(P), punkte=len(Q), flaeche_roh=round(a0, 3), flaeche=round(a1, 3), stuecke=len(polys))
    if abs(a1 - a0) > WERKSTEIN_FLAECHE_TOL * a0 or len(polys) > 1 and abs(CrossSection([Q]).area()) < (1 - WERKSTEIN_FLAECHE_TOL) * a1:
        return None, dict(ber, grund=f"Flaeche {a0:.3f} -> {a1:.3f} m2 / {len(polys)} Stuecke (Guard {WERKSTEIN_FLAECHE_TOL:.0%})")
    # gleiche Punkte entlang einer Geraden entfernen (Lagen mit gleicher Kante)
    Q = [list(map(float, q)) for q in Q]; R_ = []
    for i, q in enumerate(Q):
        a, c = Q[i - 1], Q[(i + 1) % len(Q)]
        if abs((q[0] - a[0]) * (c[1] - a[1]) - (q[1] - a[1]) * (c[0] - a[0])) > 1e-9: R_.append([round(q[0], 4), round(q[1], 4)])
    ber["punkte"] = len(R_)
    return R_, ber


def gewaende_vektor(G, d_min):
    """Kopie des Gewaende-Eintrags mit Werkstein-Umriss (werkstein_umriss); Rohumriss bleibt in 'umriss_roh', Bericht in 'werkstein'. Guard -> unveraendert
    mit Bericht. RCPARK_GEWAENDE_WERKSTEIN=0 -> Rohumriss wie bisher (Vergleich/rote Probe)."""
    import os
    if not G or len(G.get("umriss") or []) < 3 or os.environ.get("RCPARK_GEWAENDE_WERKSTEIN", "1") == "0": return G
    Q, ber = werkstein_umriss(G["umriss"], d_min)
    if Q is None: return dict(G, werkstein=dict(ber, gebaut=False))
    return dict(G, umriss=Q, umriss_roh=G["umriss"], werkstein=dict(ber, gebaut=True))


ZYL_TUER_NOETIG =("y0", "y1", "z0", "z1", "r_blatt")      # Masse, ohne die zylinder_tuer_spaet eine Zylinder-Oeffnung nicht baut


def portal_profil_gueltig(f):
    """04.12.2026 (TOR55 Tuer f04, Portal nur flacher Rechteckrahmen): Profil des Gewaendes aus tools/portal_profil.py (Fase + lichte Oeffnung, Kanten in (u, w)
    trianguliert) -> (stufen [fase, loch], grund). Gueltig nur mit gueltiger Foto-Messung (gestalt_quelle) und geschachtelten Stufen: Fase umschliesst das Loch,
    liegt nicht hinter ihm. PORTAL_PROFIL=0 = alter Stand (rote Probe)."""
    import os
    P = ((f or {}).get("gewaende") or {}).get("profil") or {}
    if os.environ.get("PORTAL_PROFIL", "1") == "0": return None, "PORTAL_PROFIL=0"
    if not P: return None, "kein Profil gemessen"
    ok, g = GQ.gueltig(P.get("gestalt_quelle"))
    if not ok: return None, "Profil ohne gueltige Foto-Messung: " + g
    S = P.get("stufen") or []
    if len(S) != 2 or [s.get("rolle") for s in S] != ["fase", "loch"]: return None, "Profil braucht Stufen [fase, loch]"
    a, b = S
    if not (a["u0"] < b["u0"] < b["u1"] < a["u1"] and b["z1"] <= a["z1"] and b["w"] < a["w"]): return None, f"Stufen nicht geschachtelt ({a} / {b})"
    return S, None


def portal_profil_schnitt(W, f, S, front, w_blatt):
    """Schnittkoerper 'Portal mit Profil' (Bauart-Baustein, Masse nur aus dem gemessenen Profil S = portal_profil_gueltig): von der Schwelle f['z0'] an
    (1) Fasen-Rechteck von der Vorderseite (front + 3 cm) bis zur Fasenkante w_fase, (2) FASE = Huelle Fasen-Rechteck (w_fase) -> Loch-Rechteck (w_loch),
    (3) lichte Oeffnung (Loch-Rechteck) von w_loch bis zum Tuerblatt w_blatt. Liefert Manifold (koerper - schnitt)."""
    a, b = S; z0 = float(f["z0"]); wf = min(float(a["w"]), front); wl = float(b["w"])
    ecken = lambda s, w: [W.punkt(u, z, w) for u in (s["u0"], s["u1"]) for z in (z0, s["z1"])]
    teile = [W.kasten(a["u0"], a["u1"], z0, a["z1"], wf, front + 0.03), M.hull_points(ecken(a, wf) + ecken(b, wl))]
    if w_blatt < wl - 1e-3: teile.append(W.kasten(b["u0"], b["u1"], z0, b["z1"], w_blatt, wl + 0.01))
    return M.batch_boolean(teile, OpType.Add)


def portal_eben(datei_fenster):
    """{fassade: [(u0, u1, z0, z1)]} der Eintraege mit gueltigem Portal-Profil (portal_profil_gueltig): diese baut loch_gewaende_spaet EBEN aus den triangulierten
    Fotokanten (absolut im Fassadenrahmen) - eine Zylinder-Abwicklung derselben Tuer (Tiefen relativ zum Kreis, dessen Scheitel an der Tuer 0,15-0,2 m vor den
    Fotokanten lag, TOR55) tritt dann zurueck."""
    import json, os
    out = {}
    try: J = json.load(open(datei_fenster))
    except Exception: return out
    for fid, F in J.items():
        if not isinstance(F, dict): continue
        for f in F.get("fenster") or []:
            if f.get("loch") and portal_profil_gueltig(f)[0]: out.setdefault(fid, []).append(tuple(float(f[k]) for k in ("u0", "u1", "z0", "z1")))
    return out


def zylinder_ersetzt(datei_fenster):
    """KET51 (02.12.2026): Eintraege der Fensterliste, die eine GUELTIGE Zylinder-Oeffnung (tools/zylinder_oeffnung_mass.py --auto -> audit/zylinder_oeffnungen.json,
    Feld 'ersetzt') als Vektor-Bauteil im Rundkoerper ersetzt -> {fassade: [(u0, u1, z0, z1), ...]}. Die ebene Wandbild-Variante (Gewaende-Umriss der Farbmaske auf der
    Facette) wird dann nicht zusaetzlich gebaut (Tuer f04 1201e: zackiges Portal auf dem Rundturm). OHNE_ZYLINDER_TUER=1 -> {} (alter Stand)."""
    import json, os
    p = os.path.join(os.path.dirname(os.path.abspath(datei_fenster)), "zylinder_oeffnungen.json")
    if os.environ.get("OHNE_ZYLINDER_TUER") == "1" or not os.path.exists(p): return {}
    out = {}
    try: J = json.load(open(p))
    except Exception: return {}
    eb_ = portal_eben(datei_fenster)                                              # 04.12.2026 TOR55: ebenes Portal mit trianguliertem Profil geht vor
    for o in J.get("oeffnungen", []):
        e = o.get("ersetzt") or {}
        baubar = all(o.get(k) is not None for k in ZYL_TUER_NOETIG)               # nur ersetzen, was zylinder_tuer_spaet auch wirklich baut
        if o.get("gueltig") and o.get("gestalt_quelle") and baubar and e.get("fassade") and len(e.get("zone") or []) == 4:
            z_ = tuple(map(float, e["zone"]))
            if _ist_ersetzt({e["fassade"]: eb_.get(e["fassade"], [])}, e["fassade"], dict(u0=z_[0], u1=z_[1], z0=z_[2], z1=z_[3])): continue
            out.setdefault(e["fassade"], []).append(z_)
    return out


def _ist_ersetzt(ers, fid, f):
    """Eintrag f der Fassade fid deckt sich (Ueberlappung >= 50 % des kleineren Kastens) mit einer ersetzten Zone."""
    for (u0, u1, z0, z1) in ers.get(fid, []):
        s = max(0.0, min(u1, f["u1"]) - max(u0, f["u0"])) * max(0.0, min(z1, f["z1"]) - max(z0, f["z0"]))
        if s >= 0.5 * min((u1 - u0) * (z1 - z0), (f["u1"] - f["u0"]) * (f["z1"] - f["z0"])): return True
    return False


def fenster_aus_json(koerper, datei, tiefe=0.12, min_stimmen=3):
    """Automatisch erkannte Fenster (tools/fenster_aus_parsing.py: je Fassade o, d, n und Rechtecke mit Pfosten/Kaempfer) in den Koerper schneiden.
    Fenster, vor denen im Modell schon etwas steht (Sonde 3-8 cm vor der Flaeche zu > 20 % gefuellt), werden ausgelassen. Liefert (koerper, belege).
    24.11.2026: Bezugsebene = GESETZTE Wandlage (wandversatz_fassade: Koerperwand auf die Fotokanten-Ebene zurueckgesetzt, tools/wandlage_fotokanten.py), sonst schnitte
    eine 0,12-m-Laibung 0,32 m vor der Wand ins Leere (Schwabentor f00) und die Sonde laege in der Wand."""
    import json, os
    if not os.path.exists(datei): return koerper, []
    belege = []; DRUCK_MIN = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0     # 0,8 mm bei 1:87 = 0,07 m
    kp_ = os.path.join(os.path.dirname(os.path.abspath(datei)), "schleife_korrekturen.json"); ers_ = zylinder_ersetzt(datei)
    for fid, F in json.load(open(datei)).items():
        o = np.array(F["o"], float); wv_ = wandversatz_fassade(kp_, o, F["n"]); o = o + wv_ * np.array(F["n"], float)[:len(o)]
        W = Wand(o, o + np.array(F["d"], float), aussen=o + np.array(F["n"], float)); n_ = 0; ann = []; formen = {}; gm_ = []; lage_ = []; pv_ = []
        if wv_: belege.append(dict(seite="wand", element=f"Fenster Fassade {fid}: Bezugsebene {wv_:+.2f} m (gesetzte Wandlage)", quelle="bauteile.wandversatz_fassade (audit/schleife_korrekturen.json)", rolle="bericht"))   # TOR78: Bezug fuer die Fenster, keine eigene Geometrie
        for f in F["fenster"]:
            if f.get("stimmen_min", 0) < min(min_stimmen, 2): continue          # Stimmen prueft schon fenster_aus_parsing.py (anteilig); hier nur noch Einzelstimmen aussieben
            if _ist_ersetzt(ers_, fid, f):                                     # KET51: Vektor-Oeffnung im Rundkoerper (zylinder_tuer_spaet) statt ebenem Wandbild-Umriss
                ann.append(f"{fid} u {f['u0']:.2f}: ersetzt durch Zylinder-Oeffnung (zylinder_oeffnung_mass, Vektor im Rundkoerper)"); continue
            N = f.get("nische"); A_ = N or f
            W_f, dw_f, vm_f = wand_lokal(koerper, W, A_["u0"], A_["u1"], A_["z0"], A_["z1"])   # 29.11.2026: Fenster an der GEBAUTEN Wand (gedrehte Fotowand)
            if vm_f: lage_.append(vm_f)
            sonde = W_f.kasten(A_["u0"], A_["u1"], A_["z0"], A_["z1"], 0.03, 0.08)
            if (koerper ^ sonde).volume() > 0.2 * sonde.volume(): continue
            if GQ.gueltig(f.get("gestalt_quelle"))[0]: gm_.append(f)            # 30.11.2026 BAUWEISE: Form aus Einzelfoto-Mehrheit (oeffnung_bauart) = Vektor aus Fotomass, eigener Beleg
            elif f.get("loch") and portal_profil_gueltig(f)[0]: pv_.append(f)   # 16.12.2026 P-W (#110): Vorschnitt, den loch_gewaende_spaet fuellt und als Portal mit Profil neu baut
            # 23.11.2026 tools/loch_gewaende.py (1122o: Fenster/Tuer = Erkennerkasten um Loch UND Gewaende): Gewaende als Relief aus dem Wandbild-Umriss VOR dem Lochschnitt,
            # Loch = dunkle Komponente (u0..z1 des Eintrags) mit Laibungstiefe 'tiefe'. Hoehe mindestens Druckmindestmass (sonst im Druck unsichtbar).
            G = gewaende_vektor(f.get("gewaende") or {}, DRUCK_MIN); w_vor = 0.05         # KET51: Werkstein-Umriss (Quaderlagen) statt Farbmasken-Kontur
            art_, hg_, vm_ = gewaende_form(G, DRUCK_MIN) if len(G.get("umriss") or []) >= 3 else ("buendig", 0.0, "")
            if vm_: ann.append(f"Gewaende {fid} u {f['u0']:.2f}: {vm_}")
            if len(G.get("umriss") or []) >= 3 and art_ == "buendig":
                gmk_ = gewaende_malkante(W_f, G["umriss"], DRUCK_MIN)
                if gmk_ is not None: koerper = koerper - gmk_; formen["Gewaende buendig (Malkante)"] = formen.get("Gewaende buendig (Malkante)", 0) + 1
                fm_ = fugen_malkanten(W_f, G.get("malkanten"), DRUCK_MIN)
                if fm_ is not None: koerper = koerper - fm_; formen["Quaderfugen (Malkante)"] = formen.get("Quaderfugen (Malkante)", 0) + len(G.get("malkanten") or [])
            elif len(G.get("umriss") or []) >= 3:
                h_ = hg_; s_ = -1.0 if W_f.spiegel else 1.0                  # Hoehe aus gewaende_form (gemessen erhaben bzw. Modellbau-Vorstand)
                def _flaeche(um_):
                    P = [[s_ * u, z] for u, z in um_]
                    return P[::-1] if sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) < 0 else P
                # 30.11.2026 (oeffnung_bauart, V3-Rezept Steingewaende): gemessene STEINE je als Vektor-Prisma, Fugen bleiben auf Wandniveau (Fugenkanten wie im Foto);
                # ohne Steine wie bisher EIN Umriss-Prisma
                ST_ = [s for s in (G.get("steine") or []) if len(s) >= 3] if os.environ.get("RCPARK_GEWAENDE_STEINE", "1") != "0" else []
                if ST_:                                                       # 01.12.2026 TOR44: Werkstein-Pruefung auch beim Bau (aeltere Fensterlisten mit Fransen-Steinen)
                    from oeffnung_bauart import steinteilung_pruefen
                    ok_st, gr_st = steinteilung_pruefen(ST_, G.get("steine_grenze"))      # Grenze der Messung (aus dem Loch hergeleitet), sonst Rueckfall
                    if not ok_st: ann.append(f"Gewaende {fid} u {f['u0']:.2f}: {gr_st}"); ST_ = []
                CS_ = CrossSection([_flaeche(s) for s in ST_], FillRule.NonZero) if ST_ else CrossSection([_flaeche(G["umriss"])])
                rel = M.extrude(CS_, h_ + 0.2).translate((0, 0, -0.2)).transform(W_f.matrix(0))     # 0,2 m eingebunden (gekruemmte Wand hinter der Fassadenebene)
                if ST_: formen["Gewaende-Steine"] = formen.get("Gewaende-Steine", 0) + len(ST_)
                if rel.volume() > 1e-6:
                    koerper = koerper + rel; w_vor = h_ + 0.03; formen["Gewaende-Relief"] = formen.get("Gewaende-Relief", 0) + 1
                    fm_ = fugen_malkanten(wand_versetzt(W_f, h_), G.get("malkanten"), DRUCK_MIN)      # Runde 8: Quaderfugen als Rillen IN der Platte
                    if fm_ is not None: koerper = koerper - fm_; formen["Quaderfugen (Malkante)"] = formen.get("Quaderfugen (Malkante)", 0) + len(G.get("malkanten") or [])
                    if "ANNAHME" in str(G.get("hoehe_quelle", "")): ann.append(f"Gewaende {fid} u {f['u0']:.2f}: Relief {h_:.3f} m (Druckmindestmass, nicht gemessen)")
            if f.get("loch") and not f.get("bogen"): f = dict(f, bogen=dict(form="gerade", kaempfer=f["z1"], scheitel=f["z1"]))     # Loch: immer Umriss-Schnitt mit gemessener Laibungstiefe
            if N or f.get("bogen"):                                           # 21.11.2026 tools/nischen_fenster.py: Nische und Fensteroeffnung als ZWEI Ebenen, Umriss je Ebene aus den Bildkanten
                t0 = float(N["tiefe"]) if N else 0.0; tf = float(f.get("tiefe") or tiefe)
                # 21.11.2026 spaet (Nutzer: 'zwei flache Rechtecke'): jede Stufe mindestens Druckmindestmass (MINMM im Massstab SCALE, Generatoraufruf), sonst ist
                # eine gemessene 5-cm-Nische im Druck 0,57 mm = unsichtbar. ANNAHME (Druckbarkeit, CLAUDE.md 'Mindestmass 0,8 mm'), je Fenster im Beleg vermerkt.
                if tf < DRUCK_MIN: ann.append(f"Fenster {fid} u {f['u0']:.2f}: {tf:.2f} -> {DRUCK_MIN:.3f} m"); tf = DRUCK_MIN
                if N:                                                         # 24.11.2026: Mindestmass + nicht tiefer als die massive Wand (nische_tiefe_guard)
                    t0, tf, v_ = nische_tiefe_guard(koerper, W_f, N, t0, tf, DRUCK_MIN); ann += [f"{fid}: {x}" for x in v_]
                    if "ANNAHME" in str(N.get("tiefe_quelle", "")): ann.append(f"Nische {fid} u {N['u0']:.2f}: Tiefe {t0:.3f} m - {str(N['tiefe_quelle'])[:90]}")
                if "ANNAHME" in str(f.get("tiefe_quelle", "")): ann.append(f"Laibung {fid} u {f['u0']:.2f}: {tf:.2f} m nicht gemessen")
                if N: koerper = koerper - _umriss_prisma(W_f, N, N["z0"], -t0, 0.05)
                z0_ = max(f["z0"], N["z0"]) if N else f["z0"]                  # Fenster unter der Nischensohle wuerde einen geschlossenen Hohlraum hinter der Wand schneiden
                koerper = koerper - _umriss_prisma(W_f, f, z0_, -(t0 + tf), w_vor); n_ += 1
                k_ = (f.get("art") + " " if f.get("art") else "") + (f.get("bogen") or {}).get("form", "gerade") + (" in Nische" if N else "") + (" (Loch aus Wandbild)" if f.get("loch") else ""); formen[k_] = formen.get(k_, 0) + 1
                b_ = f.get("bogen") or {}; DURCH.append((W_f, f["u0"], f["u1"], z0_, b_.get("kaempfer", f["z1"]) if b_.get("form", "gerade") != "gerade" else f["z1"], -(t0 + tf), dict(tiefe=t0 + tf, **({"umfeld": (N["u0"], N["u1"], N["z0"], N["z1"])} if N else {}))))   # 7. Feld: Laibungstiefe dieses Fensters fuer rueckwaende()
                continue
            ab, zu = W_f.fenster(f["u0"], f["u1"], f["z0"], f["z1"], 0.0, tiefe=tiefe, teiler=f.get("teiler", ()), kaempfer=f.get("kaempfer"), sprossen=f.get("sprossen", ())); koerper = koerper - ab + zu; n_ += 1
            formen["rechteck (Form nicht gemessen)"] = formen.get("rechteck (Form nicht gemessen)", 0) + 1
        # 21.11.2026 spaet (Schwabentor f00: Leiste unter den Rundbogennischen fehlte): gemessene Sohlbaenke (tools/sohlbank_aus_fotos.py) NACH allen Schnitten anbauen
        sb_ = [f["sohlbank"] for f in F["fenster"] if f.get("sohlbank") and f.get("stimmen_min", 0) >= min(min_stimmen, 2)]; n_sb = 0
        for S_ in sb_:
            k_neu, v_ = sohlbank(koerper, W, S_, DRUCK_MIN); ann += v_
            if "ANNAHME" in str(S_.get("auskragung_quelle", "")): ann.append(f"Sohlbank {fid} u {S_['u0']:.2f}: {str(S_['auskragung_quelle'])[:110]}")     # 24.11.2026
            if k_neu is not koerper: koerper = k_neu; n_sb += 1
        if n_sb: belege.append(dict(seite="wand", element=f"{n_sb} Sohlbank/Sohlbaenke Fassade {fid} (aus Fotos gemessen)", quelle="tools/sohlbank_aus_fotos.py: " + "; ".join(str(S_.get("quelle", "")) for S_ in sb_[:2]),
                                    masse=[{k: S_.get(k) for k in ("u0", "u1", "z0", "z1", "auskragung", "auskragung_streuung", "fotos")} for S_ in sb_], hinweis="Rueckseite in der gemessenen Koerperflaeche (bauteile.sohlbank)",
                                    gestalt_quelle=GQ.messung("sohlbank_aus_fotos", n_fotos=min(_n_fotos(S_.get("fotos")) for S_ in sb_), fassade=fid, n=n_sb)))   # 30.11.2026 BAUWEISE: kleinste Fotozahl der Sohlbaenke
        for g_ in gm_:                                                         # 30.11.2026 BAUWEISE (Irrfahrt-Bericht 2 A): OWLv2 = nur Zone; Form gemessen -> eigener Beleg mit gestalt_quelle
            belege.append(dict(seite="wand", element=f"Fenster Fassade {fid} u {g_['u0']:.2f}..{g_['u1']:.2f} z {g_['z0']:.2f}..{g_['z1']:.2f}: Form aus Einzelfoto-Mehrheit",
                               quelle=str(g_.get("form_quelle") or "tools/oeffnung_bauart.py")[:200], gestalt_quelle=g_["gestalt_quelle"], bauweise="vektor",
                               formen={k: v for k, v in (("Gewaende-Steine", len((g_.get("gewaende") or {}).get("steine") or [])),
                                                         ((g_.get("art") + " " if g_.get("art") else "") + (g_.get("bogen") or {}).get("form", "gerade"), 1)) if v}))
        for p_ in pv_:                                                         # 16.12.2026 P-W (#110 katalog '1 Fenster Fassade f04'): Gestalt kommt aus dem Profil (eigenes Vektor-Element)
            belege.append(dict(seite="wand", element=f"{'Tuer' if p_.get('art') == 'tuer' else 'Oeffnung'} Fassade {fid} u {p_['u0']:.2f}..{p_['u1']:.2f}: Vorschnitt in der Ebene "
                               "(loch_gewaende_spaet fuellt ihn und baut das Portal mit Profil aus triangulierten Fotokanten)", quelle="bauteile.fenster_aus_json -> loch_gewaende_spaet",
                               rolle="vorgang"))
        n_ -= len(gm_) + len(pv_)
        if n_: belege.append(dict(seite="wand", element=f"{n_} Fenster Fassade {fid} (automatisch erkannt)", formen=formen, **({"annahmen": "ANNAHME: " + "; ".join(ann)} if ann else {}), **({"wandlage": "; ".join(lage_)} if lage_ else {}), quelle="OWLv2 auf dem Mehrfoto-Ortho (fassade_ortho.py -> fassade_parsing.py -> fenster_aus_parsing.py), Fotos " + ", ".join(F.get("fotos", [])[:3]),
                                  hinweis="ERKENNUNG, am Bild fenster_<id>.jpg pruefen; Nischentiefe und Rahmenbreiten ANNAHME"))
    return koerper, belege


_OW_CACHE = [None, None]


def _oberflaeche_w_leeren(): _OW_CACHE[:] = [None, None]


def _oberflaeche_w(koerper, W, punkte, w_von=3.0, w_bis=-1.5, radius=4.0):
    """Aeusserste Koerperflaeche vor der Wandebene W an den Stellen [(u, z), ...]: Strahl von w_von gegen -n, erster Treffer -> w (None = kein Treffer).
    Nur Dreiecke im Umkreis 'radius' um die Punkte (schnell auch bei 1 Mio. Dreiecken).
    24.11.2026: Netz + Dreiecksmitten des zuletzt befragten Koerpers zwischengespeichert (Manifold ist unveraenderlich: gleicher Koerper = gleiches Netz) -
    loch_gewaende_spaet/ortsteine_bauen fragen denselben Koerper je Fenster/Kante neu (16 Aufrufe, 45 s je Bau). _oberflaeche_w_leeren() gibt den Speicher frei."""
    if _OW_CACHE[0] is koerper and os.environ.get("RCPARK_BAU_SERIELL") != "1": V, F, C, Rt = _OW_CACHE[1]
    else:
        me = koerper.to_mesh(); V = np.asarray(me.vert_properties)[:, :3].astype(float); F = np.asarray(me.tri_verts); C = V[F].mean(1)
        Rt = np.linalg.norm(V[F] - C[:, None, :], axis=2).max(1)          # Umkreis je Dreieck um die Mitte
        _OW_CACHE[:] = [koerper, (V, F, C, Rt)]
    P = np.array([W.punkt(u, z, 0.0) for u, z in punkte], float); m = P.mean(0)
    # 18.12.2026 (P0-C Runde 3, Ortstein f02 Wandanfang fehlte): Vorauswahl ueber Dreiecks-MITTE verlor GROSSE Dreiecke (glatte Wand = 2 Dreiecke, Mitte > radius
    # entfernt) -> Strahl ohne Treffer -> Stein still nicht gebaut. Jetzt Abstand Mitte minus Dreiecksumkreis.
    sel = np.linalg.norm(C - m, axis=1) - Rt < radius + float(np.max(np.linalg.norm(P - m, axis=1)))
    if not sel.any(): return [None] * len(punkte)
    A, B, Cc = V[F[sel, 0]], V[F[sel, 1]], V[F[sel, 2]]; e1, e2 = B - A, Cc - A; n3 = np.array([W.n[0], W.n[1], 0.0]); d = -n3
    pv = np.cross(d, e2); det = np.einsum("ij,ij->i", e1, pv); ok = np.abs(det) > 1e-12; inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    out = []
    for p in P:                                                          # Moeller-Trumbore je Strahl (ohne rtree/embree)
        o = p + w_von * n3; tv = o - A; uu = np.einsum("ij,ij->i", tv, pv) * inv; qv = np.cross(tv, e1); vv = (qv @ d) * inv; t = np.einsum("ij,ij->i", e2, qv) * inv
        hit = ok & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (t > 0)
        w = w_von - t[hit]; w = w[(w >= w_bis) & (w <= w_von)]
        out.append(float(w.max()) if w.size else None)
    return out


RUND_VOR = 0.0      # m: Gewaende-Vorderseite so weit vor der Rundkoerper-Oberflaeche im Umriss (26.11.2026 f04, Varianten am Foto-F1: buendig 0,677, +0,02 0,676, +0,07 0,663)


def _punkte_im_gewaende(um, f, schritt=0.05, max_n=400):
    """Rasterpunkte (u, z) im Gewaende-Umriss ohne den Lochkasten (Abstand >= schritt/2 vom Loch und vom Umrissrand) - Proben fuer die echte Oberflaeche unter
    der Platte. Ohne shapely (Generator-Umgebung): Strahl-Test je Punkt (gerade/ungerade Kreuzungen) + Randabstand ueber die Kanten."""
    P = np.asarray(um, float)
    if len(P) < 3: return []
    u0, z0 = P.min(0); u1, z1 = P.max(0)
    s = max(schritt, math.sqrt(max((u1 - u0) * (z1 - z0), 1e-9) / max_n))
    U, Z = np.meshgrid(np.arange(u0 + s / 2, u1, s), np.arange(z0 + s / 2, z1, s)); U = U.ravel(); Z = Z.ravel()
    A, B = P, np.roll(P, -1, axis=0); inn = np.zeros(len(U), bool); dmin = np.full(len(U), np.inf)
    for (au, az), (bu, bz) in zip(A, B):
        c = ((az > Z) != (bz > Z)) & (U < (bu - au) * (Z - az) / ((bz - az) if bz != az else 1e-12) + au); inn ^= c
        e = np.array([bu - au, bz - az]); L2 = max(float(e @ e), 1e-12); t = np.clip(((U - au) * e[0] + (Z - az) * e[1]) / L2, 0, 1)
        dmin = np.minimum(dmin, np.hypot(U - (au + t * e[0]), Z - (az + t * e[1])))
    loch = (U > f["u0"] - s / 2) & (U < f["u1"] + s / 2) & (Z > f["z0"] - s / 2) & (Z < f["z1"] + s / 2)
    k = inn & ~loch & (dmin >= s / 4)
    return [(float(a), float(b)) for a, b in zip(U[k], Z[k])][:max_n]


def loch_gewaende_spaet(koerper, datei, einbinden=0.3, min_vor=0.005, abtrag=0.3):
    """23.11.2026 (1122o, Tuer f04 im Treppenturm, Fenster f03): Loch + Gewaende (tools/loch_gewaende.py) auf der ECHTEN Oberflaeche NACH allen Anbauten nachziehen.
    fenster_aus_json schneidet in die LoD2-Fassadenebene; Rundkoerper/Vorbauten (wolkenrest_koerper, vorbauten_aus_json) kommen erst danach und decken das Loch zu
    (Schwabentor: Turmzylinder 0,98 m VOR der Facette f04 -> Tuer unsichtbar). Je Eintrag mit 'loch': Oberflaeche w_s = Median der Strahltreffer auf einem Ring 0,1 m um
    das Gewaende (bzw. das Loch). Liegt sie > min_vor vor der Ebene (Reliefplatte, Rundkoerper: das Gewaende muss ueber DIESER Flaeche Druckmindestmass zeigen) ODER ist das Loch zu (Treffer im Loch vor -tiefe/2), werden Gewaende-Relief (w_s - einbinden .. w_s + h)
    und Loch (bis w_s - tiefe) dort neu gebaut. Immer (24.11.2026, 1122w Sued f01 Beulen): Relief VOR dem Gewaende (ab w_s + h, 'abtrag' m) wird im Gewaende-Umriss abgetragen. GUARD: < 3 Ringtreffer oder Streuung > 0,5 m (kein ebenes Stueck Oberflaeche) -> nichts. Liefert (koerper, belege)."""
    import json, os
    if not datei or not os.path.exists(datei): return koerper, []
    DRUCK_MIN = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    belege = []; neu = []; aus = []; gq_neu = []; ers_ = zylinder_ersetzt(datei)
    for fid, F in json.load(open(datei)).items():
        if not isinstance(F, dict) or not F.get("fenster") or F.get("o") is None: continue
        o = np.array(F["o"], float); W = Wand(o, o + np.array(F["d"], float), aussen=o + np.array(F["n"], float))
        for f in F["fenster"]:
            if not f.get("loch") or f.get("nische"): continue
            if _ist_ersetzt(ers_, fid, f): aus.append(f"{fid} u {f['u0']:.2f}: ersetzt durch Zylinder-Oeffnung (Vektor im Rundkoerper)"); continue
            G = gewaende_vektor(f.get("gewaende") or {}, DRUCK_MIN); um = G.get("umriss") if len(G.get("umriss") or []) >= 3 else [[f["u0"], f["z0"]], [f["u1"], f["z0"]], [f["u1"], f["z1"]], [f["u0"], f["z1"]]]
            uu = [p[0] for p in um]; zz = [p[1] for p in um]; a0, a1, b0, b1 = min(uu) - 0.1, max(uu) + 0.1, min(zz) - 0.1, max(zz) + 0.1
            ring = [(a0, b0), (a1, b0), (a0, b1), (a1, b1), ((a0 + a1) / 2, b0), ((a0 + a1) / 2, b1), (a0, (b0 + b1) / 2), (a1, (b0 + b1) / 2)]
            mitte = ((f["u0"] + f["u1"]) / 2, (f["z0"] + f["z1"]) / 2)
            w = _oberflaeche_w(koerper, W, ring + [mitte]); wr = [x for x in w[:-1] if x is not None]; tf = max(float(f.get("tiefe") or 0.12), DRUCK_MIN)
            if len(wr) < 3 or float(np.max(wr) - np.min(wr)) > 0.5: aus.append(f"{fid} u {f['u0']:.2f}: Oberflaeche um das Loch nicht eben/nicht getroffen ({len(wr)} Treffer)"); continue
            ws = float(np.median(wr)); wl = w[-1]
            zu = wl is not None and wl > ws - 0.5 * tf
            art_, h_, vm_ = gewaende_form(G, DRUCK_MIN) if G.get("umriss") else ("buendig", 0.0, "")     # buendig: kein Relief (Rille, s. u.)
            if vm_: aus.append(f"{fid} u {f['u0']:.2f}: {vm_}")
            # 26.11.2026 (Bestand-Tor 1122zj, Tuer f04 im RUNDEN Treppenturm, F1 0,616 -> 0,676 nur durch die Gewaendehoehe): der Ring-Median ws liegt auf der Facette, der
            # Turmzylinder steht in der Tuermitte 0,15 m DAVOR - die 0,07-m-Gewaendeplatte (ANNAHME Druckmindestmass) lag in einer Mulde, oben/unten eine Stufe des
            # Zylinders vor dem Sturz, die Fotos zeigen ein ebenes Werksteinportal VOR dem gekruemmten Putz. Regel: steht die echte Oberflaeche IM Gewaende-Umriss
            # (ohne Loch; hoechster Strahltreffer = Scheitel, nur ws..ws+0,5) vor der Platte, dann ist die Plattenvorderseite = diese Oberflaeche + RUND_VOR (Portal tangential vor dem
            # Rundkoerper). GUARD: < 5 Treffer, nichts davor oder weniger als 2 Ringtreffer ebenfalls davor (dann ist es Netzrelief/Beulen IM Umriss, 1122w f01 - das wird
            # wie bisher abgetragen) -> wie bisher. Gemessene Gewaendehoehen (Sweep) bleiben Untergrenze.
            rund = False
            # Runde 8 (Abnahme r7, Tuer f04 0,647 -> 0,173): die Rundkoerper-Regel gilt AUCH buendig - sonst endet der Lochschnitt bei ws + 0,03, der Turmzylinder steht in
            # der Tuermitte 0,15 m davor und deckt Tuerblatt/Laibung zu (Tuer verschwunden). Buendig = Portal tangential am Zylinderscheitel (Vorstand nur RUND_VOR).
            hp_ = h_ if h_ > 0 else DRUCK_MIN
            # 04.12.2026 KET55 (Bestand-Tor TOR55 Tuer f04, F1 0,58-0,63 gegen 0,73-0,76): die Scheitel-Regel unten ist KEIN Fotomass - sie legte das Portal auf den
            # Scheitel des Modell-Rundkoerpers (w +0,13..+0,20), die Fotokanten zeigen es eben bei w +0,005 (tools/gewaende_vorderseite.py, Aussenkanten in (u, w)
            # trianguliert, beide Seiten einig). Gemessene Vorderseite gewinnt: Platte bis dorthin, Koerper davor im Umriss abgetragen (auch wenn sie HINTER dem
            # Ring liegt - flaches Portal in gekruemmter Wand). Guard: Vorderseite vor dem Lochgrund + Druckmindestmass. GEWAENDE_VORDERSEITE=0 = alter Stand (rote Probe).
            vsd_ = (f.get("gewaende") or {}).get("vorderseite") or {}; wfm = None
            if os.environ.get("GEWAENDE_VORDERSEITE", "1") != "0" and G.get("umriss") and vsd_.get("w") is not None and GQ.gueltig(vsd_.get("gestalt_quelle"))[0]:
                if float(vsd_["w"]) > ws - tf + DRUCK_MIN: wfm = float(vsd_["w"])
                else: aus.append(f"{fid} u {f['u0']:.2f}: gemessene Gewaende-Vorderseite {float(vsd_['w']):+.2f} hinter dem Lochgrund {ws - tf:+.2f} - nicht genutzt")
            if wfm is not None:
                h_alt = h_; h_ = round(wfm - ws, 3); rund = True
                aus.append(f"{fid} u {f['u0']:.2f}: Gewaende-Vorderseite w {wfm:+.3f} aus Fotokanten (gewaende_vorderseite, {vsd_['gestalt_quelle'].get('n_fotos')} Fotos) "
                           f"statt Koerperscheitel; Ring {ws:+.2f} -> Gewaende {h_alt:.2f} -> {h_:+.2f} m")
            elif G.get("umriss"):
                pin = _punkte_im_gewaende(um, f)
                wi = [x for x in (_oberflaeche_w(koerper, W, pin) if pin else []) if x is not None and ws - 0.05 <= x <= ws + 0.5]
                if len(wi) >= 5:
                    wv = float(np.max(wi))                                            # Scheitel des Rundkoerpers im Umriss (P90 0,11 statt 0,15: F1 0,634 statt 0,677)
                    vorn_ring = sum(1 for x in wr if x > ws + hp_ - 0.005)               # der Koerper steht auch AUSSERHALB des Umrisses vor (Rundkoerper), nicht nur Relief/Beulen darin
                    if wv > ws + hp_ - 0.005 and vorn_ring >= 2:
                        # Runde 9: KEIN Modellbau-Vorstand vor dem Rundkoerper - Bestand-Tor tuer_f04 faellt monoton mit ihm (Stand 0: 0,810, r8b 0,35 mm: 0,748,
                        # r9 0,8 mm: 0,612); das Portal steht ohnehin tangential vor dem Zylinder (sichtbar ohne Zuschlag)
                        h_alt = h_; h_ = round(wv - ws + RUND_VOR, 3); rund = True
                        aus.append(f"{fid} u {f['u0']:.2f}: Oberflaeche im Gewaende bis {wv - ws:+.2f} m vor dem Ring (Rundkoerper) -> Gewaende {h_alt:.2f} -> {h_:.2f} m (RUND_VOR {RUND_VOR})")
            if h_ > 0 or wfm is not None:
                s_ = -1.0 if W.spiegel else 1.0; P = [[s_ * u, z] for u, z in um]
                if sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) < 0: P = P[::-1]
                # 24.11.2026 (1122w Sued f01: Beulen am Fenster): Netzrelief/Kruemel VOR dem Gewaende abtragen - das Gewaende ist die gemessene Gestalt dort (wie bogen_gewaende_spaet)
                # nie unter max(w_s, 0) + h: das Gewaende von fenster_aus_json (Ebene 0 .. h) bleibt, auch wenn der Ring auf einer zurueckspringenden Nachbarflaeche liegt
                koerper = koerper - M.extrude(CrossSection([P]), abtrag).translate((0, 0, (ws if rund else max(ws, 0.0)) + h_)).transform(W.matrix(0))
            # Runde 8: Rillen (Umriss bei buendig, Quaderfugen immer) auf der ECHTEN Vorderflaeche nachziehen - in fenster_aus_json lagen sie auf der Fassadenebene
            # und waren hinter einer vorstehenden Oberflaeche / unter spaeteren Anbauten nur Haarlinien (Abnahme r7)
            wf_ = (ws if rund or ws > min_vor else max(ws, 0.0)) + h_
            if G.get("umriss"):
                Wf = wand_versetzt(W, wf_)
                gm_ = gewaende_malkante(Wf, G["umriss"], DRUCK_MIN) if art_ == "buendig" else None
                fm_ = fugen_malkanten(Wf, G.get("malkanten"), DRUCK_MIN)
                rillen_ = [r_ for r_ in (gm_, fm_) if r_ is not None]
            else: rillen_ = []
            if ws <= min_vor and not zu and not rund and not portal_profil_gueltig(f)[0]:
                for r_ in rillen_: koerper = koerper - r_
                continue                                                      # schon richtig gebaut (fenster_aus_json auf der Ebene)
            if wfm is not None:                                               # KET55: Platte bis zur gemessenen Vorderseite, eingebunden ab der tieferen von Ring/Vorderseite
                b0_ = min(ws, wfm) - einbinden
                koerper = koerper + M.extrude(CrossSection([P]), wfm - b0_).translate((0, 0, b0_)).transform(W.matrix(0))
            elif h_ > 0:
                koerper = koerper + M.extrude(CrossSection([P]), h_ + einbinden).translate((0, 0, ws - einbinden)).transform(W.matrix(0))
            b_ = f.get("bogen") or dict(form="gerade", kaempfer=f["z1"], scheitel=f["z1"])
            S_pp, g_pp = portal_profil_gueltig(f)
            if ws > min_vor or S_pp:                                          # den frueheren Schnitt in der Ebene (jetzt eingeschlossener Hohlraum hinter dem Anbau) erst fuellen
                koerper = koerper + _umriss_prisma(W, dict(f, bogen=b_), f["z0"], -(tf + 0.05), (max(ws, wfm) if (S_pp and wfm is not None) else ws))
            if S_pp:
                # 04.12.2026 TOR55 PORTAL MIT PROFIL (tools/portal_profil.py): Fase + lichte Oeffnung aus triangulierten Fotokanten statt Wandbild-Loch als Kasten;
                # Tuerblatt in der gemessenen Lochtiefe (ws - tf, loch_gewaende Ebenen-Sweep), nie vor der Lochkante.
                fr_ = (wfm if wfm is not None else ws + h_)
                koerper = koerper - portal_profil_schnitt(W, f, S_pp, fr_, min(ws - tf, float(S_pp[1]["w"]) - DRUCK_MIN))
                aus.append(f"{fid} u {f['u0']:.2f}: Portal mit Profil (portal_profil, {f['gewaende']['profil']['gestalt_quelle'].get('n_fotos')} Fotos): Fase u {S_pp[0]['u0']:.3f}..{S_pp[0]['u1']:.3f} "
                           f"w {S_pp[0]['w']:+.3f} -> Loch u {S_pp[1]['u0']:.3f}..{S_pp[1]['u1']:.3f} w {S_pp[1]['w']:+.3f} bis z {S_pp[1]['z1']:.2f}")
                # 04.12.2026 TOR75/KET76 (Kette 1204b2 BAUWEISE 68/78 -> 60/72): das ebene Portal ERSETZT die Zylinder-Oeffnung (zylinder_tuer_spaet meldet nur noch
                # 'ersetzt', rolle bericht) - der Baustein meldet sich darum selbst als Bauteil mit der gestalt_quelle seiner Messung (Profil), sonst faellt die Tuer
                # aus der Bilanz (Vektor-Element weg) bzw. das Sammel-Element wird ungemessen.
                pq_ = f["gewaende"]["profil"]["gestalt_quelle"]; vq_ = (vsd_.get("gestalt_quelle") if wfm is not None else None)
                belege.append(dict(seite="wand", element=f"{'Tuer' if f.get('art') == 'tuer' else 'Oeffnung'} Fassade {fid} u {f['u0']:.2f}: Portal mit Profil (Vektor) - "
                                   f"Fase u {S_pp[0]['u0']:.3f}..{S_pp[0]['u1']:.3f} -> Loch u {S_pp[1]['u0']:.3f}..{S_pp[1]['u1']:.3f} bis z {S_pp[1]['z1']:.2f}, Vorderseite w {fr_:+.3f}",
                                   quelle="tools/portal_profil.py (Fase/Loch trianguliert) + tools/gewaende_vorderseite.py (Vorderseite); Umriss tools/loch_gewaende.py; bauteile.loch_gewaende_spaet",
                                   gestalt_quelle=pq_, **({"gestalt_quelle_vorderseite": vq_} if vq_ else {}),
                                   masse=dict(stufen=S_pp, vorderseite_w=round(fr_, 3), oberflaeche_w=round(ws, 3), tuerblatt_w=round(min(ws - tf, float(S_pp[1]["w"]) - DRUCK_MIN), 3))))
            else:
                if (f.get("gewaende") or {}).get("profil"): aus.append(f"{fid} u {f['u0']:.2f}: Profil nicht gebaut ({g_pp})")
                koerper = koerper - _umriss_prisma(W, dict(f, bogen=b_), f["z0"], ws - tf, (max(ws, wfm) if wfm is not None else ws + h_) + 0.03)   # KET55: auch die Fuellung bis ws
            for r_ in rillen_: koerper = koerper - r_
            neu.append(dict(fassade=fid, u0=f["u0"], u1=f["u1"], z0=f["z0"], z1=f["z1"], art=f.get("art", "fenster"), oberflaeche_w=round(ws, 3), war_zu=bool(zu), gewaende_h=round(h_, 3), tiefe=round(tf, 3),
                            **({"vorderseite_w": round(wfm, 3), "vorderseite_quelle": "gewaende_vorderseite (Fotokanten)"} if wfm is not None else {})))
            # TOR75: ein mit Profil gebautes Portal-Loch hat seine Form aus der Profil-Messung (Fase/Loch trianguliert), nicht aus dem Eintrag
            gq_neu.append(f.get("gestalt_quelle") if GQ.gueltig(f.get("gestalt_quelle"))[0] or not S_pp else f["gewaende"]["profil"]["gestalt_quelle"])
    if neu or aus:
        # 01.12.2026 BAUWEISE (Befund 1130d ungemessen): die Lochform kommt aus dem Eintrag der Fensterliste (schlitze_wandbild / oeffnung_bauart: Mehrfoto-Kanten).
        # Feld nur, wenn JEDES nachgezogene Loch eine gueltige Foto-Messung traegt (kleinste Fotozahl gilt); sonst kein Feld = ehrlich ungemessen.
        ok_ = [g for g in gq_neu if GQ.gueltig(g)[0]]
        gq_ = min(ok_, key=lambda g: int(g.get("n_fotos") or 0)) if neu and len(ok_) == len(neu) else None
        belege.append(dict(seite="wand", element=f"{len(neu)} Loch/Gewaende auf der echten Oberflaeche nachgezogen (nach allen Anbauten)", quelle="bauteile.loch_gewaende_spaet: Strahltreffer um das Gewaende; Loch/Gewaende aus tools/loch_gewaende.py",
                           masse=neu, **({"gestalt_quelle": gq_} if gq_ else {}), **({"hinweis": "; ".join(aus)} if aus else {}),
                           **({} if neu else {"rolle": "bericht"})))                 # TOR75: 0 nachgezogen = nur Vermerke, kein (ungemessenes) Bauteil
    _oberflaeche_w_leeren()
    # 30.11.2026: Oeffnungen in GEKRUEMMTEN Waenden (tools/zylinder_oeffnung_mass.py -> audit/zylinder_oeffnungen.json) im selben spaeten Schritt
    koerper, b_zt = zylinder_tuer_spaet(koerper, os.path.join(os.path.dirname(os.path.abspath(datei)), "zylinder_oeffnungen.json")); belege += b_zt
    koerper, b_zs = zylinder_schlitze_spaet(koerper, os.path.join(os.path.dirname(os.path.abspath(datei)), "zylinder_schlitze.json")); belege += b_zs
    # 13.12.2026 KET185: Anschlussdach Rundkoerper-Dach -> Wand (tools/anschlussdach_mass.py -> audit/anschlussdach.json), nach allen Wand-/Rundkoerper-Schritten
    koerper, b_ad = anschlussdach_spaet(koerper, os.path.join(os.path.dirname(os.path.abspath(datei)), "anschlussdach.json")); belege += b_ad
    return koerper, belege


def bogen_gewaende_band(form, breite, kaempfer, scheitel, unten, aussen):
    """Querschnitt (quer um die Oeffnungsmitte, hoch = z) des GEWAENDE-Bands um eine Bogen-/Toroeffnung: lichter Umriss (bogen_querschnitt) um 'aussen' m
    nach aussen versetzt (rund), unten an der Schwelle abgeschnitten, ohne das Loch selbst. Pfosten = gleiche Breite wie der Bogen."""
    innen = bogen_querschnitt(form, breite, kaempfer, scheitel, unten - 0.5)
    huelle = bogen_querschnitt(form, breite, kaempfer, scheitel, unten).offset(float(aussen), JoinType.Round, circular_segments=48)
    x0, _, x1, z1 = huelle.bounds()
    ueber = CrossSection.square((x1 - x0 + 2.0, z1 - unten + 1.0)).translate((x0 - 1.0, unten))
    return (huelle ^ ueber) - innen


def bogen_fugen_rillen(fugen, innen, aussen, breite_min, steg_min=None):
    """RILLEN fuer GEMESSENE Fugen im Gewaende-Band (24.11.2026; Fugen aus tools/bogen_gewaende.py, je Fuge Umrisspunkt q (quer, z) und Aussennormale n).
    Je Fuge ein Streifen quer zum lichten Umriss von innen bis aussen (m vom Umriss), Breite max(gemessene Breite, breite_min = Druckmindestmass). Keine Teilung,
    keine erfundene Fuge: nur die uebergebenen Stellen. DRUCKBAR: verbleibender Steg zwischen zwei Rillen (an der engsten Stelle, Innenkante) >= steg_min (Standard
    breite_min); sonst entfaellt die schwaecher belegte Fuge (Vermerk). Liefert (CrossSection, gebaut [fuge], weg [text])."""
    steg_min = breite_min if steg_min is None else steg_min
    gebaut, weg = [], []
    for f in sorted(fugen, key=lambda f: -int(f.get("fotos", 0))):
        b = max(float(f.get("breite_foto") or 0.0), float(breite_min)); q = np.array(f["q"], float); n = np.array(f["n"], float); n = n / (np.linalg.norm(n) + 1e-12)
        p_in = q + innen * n; zu_nah = None
        for g in gebaut:
            d = float(np.linalg.norm(p_in - (np.array(g["q"], float) + innen * np.array(g["n"], float))))
            if d - 0.5 * (b + g["_b"]) < steg_min: zu_nah = g; break
        if zu_nah is not None:
            weg.append(f"Fuge s {f.get('s', '?')} ({f.get('fotos')} Fotos): Steg zur Fuge s {zu_nah.get('s', '?')} < {steg_min:.3f} m - nicht druckbar, nicht gebaut"); continue
        gebaut.append(dict(f, _b=b))
    cs = CrossSection()
    for g in gebaut:
        q = np.array(g["q"], float); n = np.array(g["n"], float); n = n / (np.linalg.norm(n) + 1e-12); m = q + 0.5 * (innen + aussen) * n
        cs = cs + CrossSection.square((aussen - innen, g["_b"]), center=True).rotate(float(np.degrees(np.arctan2(n[1], n[0])))).translate((float(m[0]), float(m[1])))
    return cs, [{k: v for k, v in g.items() if k != "_b"} | {"breite_gebaut": round(g["_b"], 3)} for g in sorted(gebaut, key=lambda g: g.get("s", 0))], weg


def hoehen_aus_json(koerper, datei):
    """24.11.2026 (Hoehensitz-Befund 1122: waagerechte Bauteile sitzen kaum ueber Zufall): HOEHEN-ANGLEICH als LETZTER Bauschritt - monotone Hoehenabbildung je Seite
    aus tools/hoehen_angleich.py (audit/hoehen_angleich.json; nur Korrekturen mit angenommen=true, d. h. Wolken-Linie UND triangulierte Fotokanten einig).
    Manifold.warp_batch verschiebt nur z (Steigung >= FALT_MIN, keine Faltung -> gueltige Huelle). Liefert (koerper, belege); Beleg-Name 'Hoehenangleich'."""
    if not os.path.exists(datei): return koerper, []
    J = json.load(open(datei))
    # 05.12.2026 (Lauf 1204j Sued z 19.644, Verdachung 0,98 m auf die gemalte Inschrift gezogen): eine Korrektur mit ROTEM Wolken-Veto wird nicht angewendet
    # (auch aus aelteren JSON, die sie noch angenommen=True fuehren) - die Linie bleibt beim Vormodell. Das Veto bleibt ROT in quellen_veto.json, auch wenn
    # danach keine Korrektur uebrig ist (nie stumm). Kennung je Zug aus der Fotokante (hoehen_angleich.zug_kennung), aeltere JSON: Achse + Vormodell-z.
    VET_ = {}
    for q in J.get("korrekturen", []):
        if not q.get("veto"): continue
        if q.get("angenommen"): q["angenommen"] = False; q["grund"] = str(q.get("grund", "")) + " | NICHT ANGEWENDET: Veto rot (Linie bleibt beim Vormodell)"
        kn_ = q.get("kennung") or f"Hoehenangleich {q.get('achse')} z {q.get('z')}"
        VET_[(q.get("achse"), q.get("z"), q.get("t0"))] = GQ.veto(kn_, "hoehe", q["veto"].get("wert_m"), q["veto"].get("grenze_m"), "dichte Wolke", seite=q.get("achse"),
                                                             text=q["veto"].get("text", "") + " - Korrektur nicht angewendet, Linie bleibt beim Vormodell (Ursache klaeren)", kennung=kn_)
    # 29.11.2026 QUELLE ALS FELD: nur Korrekturen mit gueltiger Foto-Messung (gestalt_quelle der Stufe); aeltere JSON ohne Feld -> nicht angewendet (nicht_gebaut.json)
    for q in J.get("korrekturen", []):
        if q.get("angenommen") and not GQ.zulassen(f"Hoehenangleich Linie {q.get('achse')} z {q.get('z')}", q.get("gestalt_quelle"), seite=q.get("achse"), versucht=str(q.get("grund"))[:120]): q["angenommen"] = False
    K_ = [q for q in J.get("korrekturen", []) if q.get("angenommen")]
    if not K_: return koerper, []
    import hoehen_angleich as HA_
    # 29.11.2026 (Kette 1129b, West-Traufe wellig): auch eine aeltere JSON darf die Traufkante nicht stueckweise verbiegen (Guard wie in der Stufe; Traufband aus
    # dem Block traufe_gerade bzw. elemente.json neben audit/) - sonst nicht angewendet + ROT-Beleg, nie still gebaut.
    TG = (J.get("traufe_gerade") or {}).get("traufe")
    if TG is None:
        ep_ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(datei))), "elemente.json")
        try: TG = HA_.traufe_aus_elementen(json.load(open(ep_))) if os.path.exists(ep_) else None
        except Exception: TG = None
    an_ = [dict(q) for q in J.get("korrekturen", [])]; ank_ = [dict(r) for r in J.get("anker", [])]
    rot_ = HA_.traufen_gerade_pruefen(an_, ank_, J.get("seiten_rahmen", []), TG, HA_.traufe_schwelle())
    bel0 = []
    if rot_:
        J = dict(J, korrekturen=an_, anker=ank_); K_ = [q for q in an_ if q.get("angenommen")]
        bel0 = [dict(seite="dach", element=f"Traufe-Guard ROT (Hoehenabbildung nicht angewendet): {m_[:240]}", quelle="bauteile.hoehen_aus_json (Guard Traufkante = waagerechte Gerade)", rolle="bericht") for m_ in rot_]
        for m_ in rot_: print(m_)
        if not K_: return koerper, bel0
    # 06.12.2026 (Befund ABW65 Nord-Uhr eifoermig, Lauf auto12051636: Korrektur +x z 29.73 +0,695 = untere Tangente der Uhr, warp schob die Zifferblatt-
    # Unterseite hoch): KREIS-GUARD wie in der Stufe - runde Bauteile (Feld 'kreis' in elemente.json neben audit/, z. B. uhren_aus_json) bleiben rund; auch eine
    # aeltere JSON mit angenommen=True wird hier nicht angewendet + ROT-Beleg (nie still). Test tools/test_hoehen_kreis.py.
    ep_k = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(datei))), "elemente.json")
    try: KR_ = HA_.kreise_aus_elementen(json.load(open(ep_k))) if os.path.exists(ep_k) else []
    except Exception as ex_: KR_ = []; print(f"Kreis-Guard: elemente.json nicht lesbar ({type(ex_).__name__}) - ohne Kreis-Guard"); bel0.append(dict(seite="wand", element=f"Kreis-Guard nicht geprueft: elemente.json nicht lesbar ({type(ex_).__name__})", quelle="bauteile.hoehen_aus_json", rolle="bericht"))
    sk_ = {tuple(round(float(x_), 2) for x_ in k_["mitte"]) for k_ in KR_}
    KR_ += [k_ for k_ in KREISE_GEBAUT if tuple(round(float(x_), 2) for x_ in k_["mitte"]) not in sk_]     # + Kreise dieses Laufs (erster Bau nach dem Fix)
    rk_ = HA_.kreise_rund_pruefen(an_, ank_, J.get("seiten_rahmen", []), KR_, HA_.traufe_schwelle())
    if rk_:
        J = dict(J, korrekturen=an_, anker=ank_); K_ = [q for q in an_ if q.get("angenommen")]
        bel0 += [dict(seite="wand", element=f"KREIS-RUND-Guard ROT (Hoehenabbildung nicht angewendet): {m_[:240]}", quelle="bauteile.hoehen_aus_json (Guard rundes Bauteil bleibt Kreis)", rolle="bericht") for m_ in rk_]
        for m_ in rk_: print(m_)
        if not K_: return koerper, bel0
    neu = koerper.warp_batch(lambda V: HA_.verschoben(V, J))
    if neu.is_empty() or neu.volume() < 0.5 * koerper.volume():                # Gueltigkeits-Guard: Abbildung darf den Koerper nicht zerstoeren
        return koerper, [dict(seite="wand", element=f"{HA_.ELEMENT_BELEG} NICHT angewendet (Koerper nach Abbildung ungueltig)", quelle="bauteile.hoehen_aus_json (Guard)", rolle="bericht")]
    bel = [dict(seite=q["achse"], element=f"{HA_.ELEMENT_BELEG}: Linie z {q['z']:.2f} t {q['t0']:.1f}..{q['t1']:.1f} um {q['dz']:+.2f} m", quelle="tools/hoehen_angleich.py: " + q.get("grund", ""),
                bauteile=q.get("bauteile", []), z_vorher=q["z"], dz=q["dz"], gestalt_quelle=q.get("gestalt_quelle"), rolle="korrektur",   # verformt vorhandene Bauteile (warp z), kein eigenes Bauteil -> nicht in BAUWEISE x/N (TOR84)
                **({"veto": VET_[(q.get("achse"), q.get("z"), q.get("t0"))]} if (q.get("achse"), q.get("z"), q.get("t0")) in VET_ else {})) for q in K_]
    return neu, bel0 + bel


def bogensteine_bauen(koerper, W, s_, x, BS, druck_min_m, einbinden=0.15, abtrag=0.3, ring=0.15, T_=0.6):
    """30.11.2026 (V3-Rezept Zone oeffnung_bogen_f00, Nutzer/Vorgaenger: "Rahmenstufe und Bogensteine fehlen"): BOGENSTEIN-RING + RAHMENSTUFE aus
    tools/bogen_gewaende.steinring_messen ('bogensteine' {innen, aussen, stufe, vorsprung, fugen, gestalt_quelle} der Oeffnung x, Masse m vom lichten Umriss).
    Rahmen 0..innen (mit Pfosten bis zur Schwelle) liegt 'stufe' hinter der echten Oberflaeche w_s; Bogensteine innen..aussen nur ueber dem Kaempfer, je Stein ein
    Vektor-Prisma bis w_s + vorsprung, getrennt an den GEMESSENEN Fugen (Rillen bis w_s, Breite >= Druckmindestmass, bogen_fugen_rillen) - keine Teilung, keine
    erfundene Fuge. w_s = Median der Strahltreffer auf einem Ring 'ring' m ausserhalb des Steinrings. GUARD wie bogen_gewaende_spaet (< 3 Treffer / Streuung > 0,5 m)
    -> nichts. Liefert (koerper, beleg dict) oder (koerper, Grund str)."""
    ri, ra = float(BS["innen"]), float(BS["aussen"]); st = max(float(BS.get("stufe") or 0.0), druck_min_m); v = max(float(BS.get("vorsprung") or 0.0), druck_min_m)
    fo, br, ka, sc, un = x["form"], float(x["breite"]), float(x["kaempfer"]), float(x["scheitel"]), float(x.get("unten", 0.0))
    if not 0.0 < ri < ra: return koerper, f"Bogensteine: Ring {ri:.2f}..{ra:.2f} ungueltig"
    rahmen = bogen_gewaende_band(fo, br, ka, sc, un, ri)
    ueber = CrossSection.square((br + 2 * ra + 4.0, sc + ra + 2.0)).translate((-(br / 2 + ra + 2.0), ka))
    steinring = (bogen_gewaende_band(fo, br, ka, sc, un, ra) - rahmen) ^ ueber
    if rahmen.is_empty() or steinring.is_empty(): return koerper, "Bogensteine: Ring leer"
    rp = [p for poly in bogen_querschnitt(fo, br, ka, sc, un).offset(ra + ring, JoinType.Round).to_polygons() for p in poly]
    rp = [p for p in rp if p[1] > ka + 0.3]; rp = rp[:: max(1, len(rp) // 16)]
    w = _oberflaeche_w(koerper, W, [(float(x["u"]) + s_ * float(p[0]), float(p[1])) for p in rp]); wr = [q for q in w if q is not None]
    if len(wr) < 3 or float(np.percentile(wr, 90) - np.percentile(wr, 10)) > 0.5: return koerper, f"Bogensteine: Oberflaeche ausserhalb des Steinrings nicht eben/nicht getroffen ({len(wr)} Treffer)"
    ws = float(np.median(wr)); u = float(x["u"]); w_lo = max(ws - st - einbinden, -T_ + 0.02)
    koerper = koerper - W.prisma(rahmen, u=u, w0=ws - st, w1=ws + v + abtrag)                     # Rahmenstufe: Rahmen hinter die Oberflaeche
    koerper = koerper + W.prisma(rahmen, u=u, w0=w_lo, w1=ws - st)
    rl, geb, weg = bogen_fugen_rillen(BS.get("fugen") or [], ri, ra, druck_min_m)
    rl = rl ^ steinring; steine = steinring - rl if not rl.is_empty() else steinring
    koerper = koerper - W.prisma(steinring, u=u, w0=ws + v, w1=ws + v + abtrag)                  # Relief vor den Steinkoepfen ab, Steine als Vektor-Prismen
    koerper = koerper + W.prisma(steine, u=u, w0=w_lo, w1=ws + v)
    if not rl.is_empty(): koerper = koerper - W.prisma(rl, u=u, w0=ws, w1=ws + v + abtrag)
    n_st = len(steine.decompose()) if hasattr(steine, "decompose") else None
    return koerper, dict(seite="wand", element=f"Bogensteine + Rahmenstufe Tor/Bogen u {u:.2f}", quelle="bauteile.bogensteine_bauen: tools/bogen_gewaende.steinring_messen (" + str(BS.get("quelle", "")) + ")",
                         masse=dict(u=u, form=fo, rahmen_aussen=round(ri, 3), steine_aussen=round(ra, 3), rahmenstufe=round(st, 3), stufe_quelle=BS.get("stufe_quelle"),
                                    vorsprung=round(v, 3), vorsprung_quelle=BS.get("vorsprung_quelle"), fugen_gemessen=len(BS.get("fugen") or []), fugen_gebaut=len(geb),
                                    steine=n_st, oberflaeche_w=round(ws, 3), fotos=BS.get("fotos")),
                         gestalt_quelle=BS.get("gestalt_quelle"), **({"hinweis": "; ".join(weg)} if weg else {}))


def bogen_gewaende_spaet(koerper, datei, einbinden=0.15, abtrag=0.3, ring=0.15):
    """24.11.2026 (1122w, Schwabentor Nord f00 / Sued f01: Torboegen nur glattes Loch, Foto zeigt Sandstein-Gewaende aus Bogensteinen): GEWAENDE-Band um gebaute
    Tor-/Bogenoeffnungen (audit/oeffnungen_auto.json, Eintrag 'gewaende_band' von tools/bogen_gewaende.py: Aussenkante 'aussen' m vom lichten Umriss, 'vorsprung')
    auf der ECHTEN Oberflaeche nach allen Anbauten. Oberflaeche w_s = Median der Strahltreffer auf einem Ring 'ring' m ausserhalb des Bands; im Band wird Relief
    vor w_s + vorsprung bis 'abtrag' abgetragen (glatte Werksteine statt Bruchsteinrelief) und das Band von w_s - einbinden bis w_s + vorsprung gebaut
    (vorsprung mindestens Druckmindestmass). Das Loch bleibt frei (Band ohne lichten Umriss). GUARD: < 3 Ringtreffer oder Streuung (P10-P90) > 0,5 m -> nichts.
    Liefert (koerper, belege)."""
    import json, os
    if not datei or not os.path.exists(datei): return koerper, []
    DRUCK_MIN = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    belege = []; neu = []; aus = []
    for fid, F in json.load(open(datei)).items():
        if not isinstance(F, dict) or F.get("o") is None: continue
        o = np.array(F["o"], float); W = Wand(o, o + np.array(F["d"], float), aussen=o + np.array(F["n"], float)); s_ = -1.0 if W.spiegel else 1.0
        for x in F.get("oeffnungen", []):
            G = x.get("gewaende_band")
            if not x.get("gebaut") or not G or not G.get("aussen"): continue
            b_ = float(G["aussen"]); h_ = max(float(G.get("vorsprung") or 0.0), DRUCK_MIN); T_ = float(x.get("tiefe_m") or 0.6); un = float(x.get("unten", 0.0))
            band = bogen_gewaende_band(x["form"], float(x["breite"]), float(x["kaempfer"]), float(x["scheitel"]), un, b_)
            if band.is_empty(): aus.append(f"{fid} u {x['u']:.2f}: Band leer"); continue
            rp = [p for poly in bogen_querschnitt(x["form"], float(x["breite"]), float(x["kaempfer"]), float(x["scheitel"]), un).offset(b_ + ring, JoinType.Round).to_polygons() for p in poly]
            rp = [p for p in rp if p[1] > un + 0.5]
            rp = rp[:: max(1, len(rp) // 16)]
            w = _oberflaeche_w(koerper, W, [(float(x["u"]) + s_ * float(p[0]), float(p[1])) for p in rp]); wr = [v for v in w if v is not None]
            if len(wr) < 3 or float(np.percentile(wr, 90) - np.percentile(wr, 10)) > 0.5:
                aus.append(f"{fid} u {x['u']:.2f}: Oberflaeche um das Gewaende nicht eben/nicht getroffen ({len(wr)} Treffer)"); continue
            ws = float(np.median(wr)); w_lo = max(ws - einbinden, -T_ + 0.02)
            koerper = koerper - W.prisma(band, u=float(x["u"]), w0=ws + h_, w1=ws + h_ + abtrag)
            koerper = koerper + W.prisma(band, u=float(x["u"]), w0=w_lo, w1=ws + h_)
            e_ = dict(fassade=fid, u=x["u"], form=x["form"], lichte_breite=x["breite"], band_aussen=round(b_, 3), vorsprung=round(h_, 3), oberflaeche_w=round(ws, 3),
                      vorsprung_quelle=G.get("vorsprung_quelle", ""), pfosten_quelle=G.get("pfosten_quelle", ""))
            if G.get("gestalt_quelle"): e_["gestalt_quelle"] = G["gestalt_quelle"]   # 04.12.2026: Bandbreite aus der Mehrheit der Einzelfotos (bogen_gewaende.band_einzeln_messen)
            FG = (x.get("gewaende_fugen") or {}).get("fugen")
            if FG:                                                            # 24.11.2026: nur GEMESSENE Fugen (Mehrfoto-Beleg), nie eine Teilung
                tf = min(float(os.environ.get("FUGE_TIEFE_MM", "0.5")) * float(os.environ.get("SCALE", "87")) / 1000.0, h_ + einbinden - 0.01)
                rl, geb, weg = bogen_fugen_rillen(FG, float(G.get("innen") or 0.0), b_, DRUCK_MIN)
                rl = rl ^ band
                if not rl.is_empty(): koerper = koerper - W.prisma(rl, u=float(x["u"]), w0=ws + h_ - tf, w1=ws + h_ + abtrag)
                e_.update(fugen_gebaut=len(geb), fugen_gemessen=len(FG), fugen_winkel_grad=[g.get("winkel_grad") for g in geb],
                          fugen_breite=round(DRUCK_MIN, 3), fugen_tiefe=round(tf, 3),
                          fugen_quelle="tools/bogen_gewaende.py: radiale Fugenlinien je Einzelfoto, Mehrfoto-Beleg; Breite >= Druckmindestmass (MINMM x SCALE)",
                          fugen_tiefe_quelle="ANNAHME: Rillentiefe FUGE_TIEFE_MM (0,5 mm H0) - Fugentiefe im Wandbild nicht messbar")
                if weg: aus += [f"{fid} u {x['u']:.2f}: {t}" for t in weg]
            neu.append(e_)
            BS = x.get("bogensteine")
            if BS and BS.get("aussen") and BS.get("gestalt_quelle"):
                koerper, bs_ = bogensteine_bauen(koerper, W, s_, x, BS, DRUCK_MIN, einbinden=einbinden, abtrag=abtrag, ring=ring, T_=T_)
                if isinstance(bs_, str): aus.append(f"{fid} u {x['u']:.2f}: {bs_}")
                else: belege.append(dict(bs_, fassade=fid))
            # 06.12.2026 (Befund TOR100, Nordbogen f00 Scheitel unter der Fotokante): Band und Rahmen werden vom LICHTEN Umriss aus gebaut und fuellten die Fase
            # (gewaende_fase in oeffnungen_aus_json: Aussenkante in der Wandebene offen, Fotos Scheitel ~7,0 statt lichter 6,69) wieder auf. Dieselbe Huelle ab
            # derselben gesetzten Wand noch einmal schneiden; Band/Steine ausserhalb der Aussenkante bleiben. Test tools/test_fase_nach_gewaende.py.
            # Nur, wenn die Innenkante BELEGT tiefer liegt als das Band selbst (mindestens eine gemessene Parallaxentiefe > einbinden, s. u.): sonst liegt die lichte Kante in der
            # Wandebene, Innen-/Aussenkante sind die Kanten des Werkstein-Bands (Sued f01: Tiefen 0,07 / -0,14 = Rauschen, Band mit 21 gemessenen Fugen) und das Band
            # ist die Foto-Gestalt (Kurzkette 06.12.: Nachschnitt dort F1 0,569 -> 0,377, Nord f00 Tiefe 1,28: 0,348 -> 0,733).
            # 07.12.2026 (TOR120, main1207b Nord f00: Parallaxe 0,37 / 0,066 statt 1,318 / 0,493 in main1206d -> F1 0,656 -> 0,163): EINE Laibung mit belegt tiefer
            # Innenkante reicht (wie oeffnungen_aus_kanten.ruecksprung_belegt) - die Parallaxentiefe faellt bei schmaler Blickspanne nur nach der FLACHEN Seite aus
            # (Hough-Gleichstand -> flachere Tiefe); vorher min() beider Seiten: eine verrauschte Seite sperrte den Nachschnitt. Sued f01 (0,07 / -0,14) bleibt ohne.
            Gw_ = x.get("gewaende") or {}; tt_ = [float(Gw_[k_]) for k_ in ("tiefe_innenkante_links", "tiefe_innenkante_rechts") if Gw_.get(k_) is not None]
            if tt_ and max(tt_) > einbinden:
                o_f, _ = wand_gesetzt(os.path.join(os.path.dirname(os.path.abspath(datei)), "schleife_korrekturen.json"), F, z=(x.get("unten", 0.0), x["scheitel"]))
                H_f, _ = fase_huelle(Wand(o_f, o_f + np.array(F["d"], float), aussen=o_f + np.array(F["n"], float)), x)
                if H_f is not None: koerper = koerper - H_f; e_["fase_offen"] = f"Fase nach Band/Steinen nachgeschnitten (Innenkante {max(tt_):.2f} m tief, Seiten {tt_})"
            elif x.get("aussenmass"): e_["fase_offen"] = f"kein Nachschnitt: Innenkante nicht tiefer als das Band ({tt_ or 'keine Parallaxe'} <= {einbinden:.2f} m) - Band = Gewaende in der Wandebene"
    if neu or aus:
        # 04.12.2026 (BAUWEISE #151): Feld nur, wenn JEDES gebaute Band seine Bandbreite aus der Einzelfoto-Mehrheit hat (sonst ehrlich ungemessen); kleinste Fotozahl gilt
        gq_ = [m_.get("gestalt_quelle") for m_ in neu]
        gq_ = min(gq_, key=lambda g: g.get("n_fotos") or 0) if neu and all(gq_) else None
        belege.append(dict(seite="wand", element=f"{len(neu)} Gewaende-Band um Tor-/Bogenoeffnungen (Werkstein-Rahmen)", quelle="bauteile.bogen_gewaende_spaet: Band aus tools/bogen_gewaende.py "
                           "(radiale Fugen-Kohaerenz im feinen Wandbild" + (", Bandbreite als Mehrheit der Einzelfoto-Orthos" if gq_ else "") + "), auf der echten Oberflaeche nach allen Anbauten",
                           masse=neu, **({"gestalt_quelle": gq_} if gq_ else {}), **({"hinweis": "; ".join(aus)} if aus else {})))
    return koerper, belege


def flaeche_w(koerper, W, u, z, w_aussen=1.0, w_innen=-1.0, schritt=0.002, halb=0.05):
    """Lage der Koerperflaeche vor der Wandebene W an (u, z): aeusserste Tiefe w, bei der ein Stab (2*halb breit/hoch) von w bis w_aussen den Koerper trifft
    (Halbierung, wie fassaden_kette.koerper_flaeche). None, wenn bis w_innen nichts getroffen wird (Loch, Oeffnung)."""
    # 01.12.2026 LAUFZEIT (Profil 30.11.: linien_aus_json 15-22 s, 1258 x 'koerper ^ Stab' gegen den ganzen 700k-Dreieck-Koerper): erst EINMAL den Stab
    # w_innen..w_aussen ausschneiden, die Halbierung schneidet nur noch dieses Stueck (alle Staebe liegen darin -> gleiche Schnittmenge, gleiche Entscheidungen).
    # FLAECHE_W_GANZ=1 = alter Weg (Bitgleich-Gegenprobe).
    if os.environ.get("FLAECHE_W_GANZ") != "1": koerper = koerper ^ W.kasten(u - halb, u + halb, z - halb, z + halb, w_innen, w_aussen)
    def trifft(w): return (koerper ^ W.kasten(u - halb, u + halb, z - halb, z + halb, w, w_aussen)).volume() > 1e-7
    if trifft(w_aussen - schritt) or not trifft(w_innen): return None
    lo, hi = w_innen, w_aussen
    while hi - lo > schritt:
        m_ = 0.5 * (lo + hi)
        if trifft(m_): lo = m_
        else: hi = m_
    return lo


def wand_dicke(koerper, W, u, z, w_vorn=0.0, w_max=3.0, schritt=0.01, halb=0.05):
    """Massive Tiefe des Koerpers hinter der Wandebene W an (u, z): groesstes t (<= w_max), bei dem der Stab w_vorn - t .. w_vorn (2*halb breit/hoch) zu >= 99 % im
    Koerper liegt (Halbierung). 0, wenn schon vorn kein Koerper ist. Fuer Guards 'Nische/Oeffnung nicht tiefer als die Wand' (24.11.2026)."""
    def voll(t):
        s_ = W.kasten(u - halb, u + halb, z - halb, z + halb, w_vorn - t, w_vorn); v = s_.volume()
        return v > 0 and (koerper ^ s_).volume() >= 0.99 * v
    if not voll(schritt): return 0.0
    if voll(w_max): return w_max
    lo, hi = schritt, w_max
    while hi - lo > schritt:
        m_ = 0.5 * (lo + hi)
        if voll(m_): lo = m_
        else: hi = m_
    return lo


def nische_tiefe_guard(koerper, W, N, t0, tf, druck_min):
    """Guard fuer eine Nische mit Fensteroeffnung (tools/nischen_fenster.py, 24.11.2026 Nutzerplan 'belegte Form bauen, Mass als ANNAHME'): Nischentiefe t0 mindestens
    Druckmindestmass, und Nische + Oeffnung (t0 + tf) nicht tiefer als die massive Wand an der Nischenmitte minus Druckmindestmass (Rueckwand bleibt druckbar).
    Liefert (t0, tf, vermerke)."""
    v = []
    if t0 < druck_min - 1e-6: v.append(f"Nische u {N['u0']:.2f}: {t0:.3f} -> {druck_min:.3f} m (Druckmindestmass)"); t0 = druck_min
    d_ = wand_dicke(koerper, W, 0.5 * (N["u0"] + N["u1"]), N["z0"] + 0.25 * (N["z1"] - N["z0"]), w_vorn=0.0, w_max=t0 + tf + 2 * druck_min)
    grenze = d_ - druck_min
    if t0 + tf > grenze:
        if grenze > 0.01:                                                    # Rueckwand bleibt: Oeffnung zuerst auf Druckmindestmass, dann die Nische flacher
            tf_n = min(tf, max(grenze - t0, druck_min)); t0_n = max(0.0, min(t0, grenze - tf_n))
            v.append(f"Nische u {N['u0']:.2f}: Wand nur {d_:.2f} m massiv -> Nische {t0:.3f}->{t0_n:.3f}, Oeffnung {tf:.3f}->{tf_n:.3f} m"
                     + (" (Nische unter Druckmindestmass)" if t0_n < druck_min else "")); t0, tf = t0_n, tf_n
        else: v.append(f"Nische u {N['u0']:.2f}: Wand nur {d_:.2f} m massiv (kein Platz fuer Rueckwand) - Tiefen unveraendert")
    return t0, tf, v


def sohlbank(koerper, W, sb, druck_min=None, einbinden=0.10):
    """SOHLBANK (vorspringende Leiste unter Fenster/Nische, 21.11.2026; Masse aus tools/sohlbank_aus_fotos.py: u0, u1, z0, z1, auskragung).
    Die Rueckseite sitzt 'einbinden' m IN der gemessenen Koerperflaeche (Stab-Sonde je 3 Stellen 0,15 m unter der Sohlbank - das Relief liegt nicht immer in der
    Fassadenebene), die Vorderkante 'auskragung' davor.
    25.11.2026 (Koordinator, Befund 1122zd f00: Bank 0,042 -> 0,07 vorgezogen und 0,062 -> 0,07 nach unten verlaengert): Hoehe und Auskragung bleiben das FOTOMASS,
    auch unter dem Druckmindestmass (MINMM x SCALE) - das Mindestmass gilt beim Druck, nicht im Modell; nur ein Vermerk 'unter Druckmindestmass'.
    Liefert (koerper, vermerke); ohne getroffene Flaeche unveraendert (nichts schwebend anbauen)."""
    if druck_min is None: druck_min = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    u0, u1, z0, z1, d = float(sb["u0"]), float(sb["u1"]), float(sb["z0"]), float(sb["z1"]), float(sb["auskragung"]); ann = []
    if u1 - u0 < druck_min or d <= 0 or z1 - z0 <= 0: return koerper, [f"Sohlbank u {u0:.2f}: unbrauchbar (Laenge {u1 - u0:.2f}, Hoehe {z1 - z0:.3f}, Auskragung {d:.3f})"]
    ws = [w for w in (flaeche_w(koerper, W, u0 + f * (u1 - u0), z0 - 0.15) for f in (0.2, 0.5, 0.8)) if w is not None]
    if not ws: return koerper, [f"Sohlbank u {u0:.2f}..{u1:.2f}: keine Wandflaeche unter der Sohlbank getroffen - nicht gebaut"]
    wf = float(np.median(ws))
    if d < druck_min: ann.append(f"Sohlbank u {u0:.2f}: Auskragung {d:.3f} m unter Druckmindestmass {druck_min:.3f} (Fotomass gebaut; Druck pruefen)")
    if z1 - z0 < druck_min: ann.append(f"Sohlbank u {u0:.2f}: Hoehe {z1 - z0:.3f} m unter Druckmindestmass {druck_min:.3f} (Fotomass gebaut; Druck pruefen)")
    return koerper + W.kasten(u0, u1, z0, z1, wf - einbinden, wf + d), ann


def linien_profil(W, u0, u1, profil, wf, einbinden=0.10, druck_min=None, w_rueck=None):
    """WAAGERECHTES LINIEN-BAUTEIL (Gesims/Band/Verdachung, 24.11.2026) als Prisma ueber u0..u1: Querschnitt = konvexe Huelle der gemessenen Kantenpunkte
    (z, Ausladung a ab der Koerperflaeche wf) + Rueckseite 'einbinden' m IN der Flaeche. Ausladung/Hoehe unter Druckmindestmass werden angehoben (Vermerk).
    w_rueck (29.11.2026, Kontakt-Guard linien_aus_json): Lage der Rueckseite, wenn die gebaute Wand in Bauteilhoehe tiefer liegt als wf - einbinden (Front bleibt gemessen).
    Liefert (koerper_teil, vermerke) oder (None, vermerke) bei unbrauchbarem Profil."""
    if druck_min is None: druck_min = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    pr = sorted((float(z), float(a)) for z, a in profil); ann = []
    if u1 - u0 < druck_min or not pr or max(a for _, a in pr) <= 0: return None, [f"Linienbauteil u {u0:.2f}..{u1:.2f}: unbrauchbar (Laenge {u1 - u0:.2f}, Profil {pr})"]
    if max(a for _, a in pr) < druck_min: ann.append(f"Ausladung {max(a for _, a in pr):.3f} -> {druck_min:.3f} m (Druckmindestmass)"); pr = [(z, druck_min if a > 0 else a) for z, a in pr]
    if pr[-1][0] - pr[0][0] < druck_min: ann.append(f"Hoehe {pr[-1][0] - pr[0][0]:.3f} -> {druck_min:.3f} m (Druckmindestmass, nach oben)"); pr.append((pr[0][0] + druck_min, pr[-1][1]))
    wr = wf - einbinden if w_rueck is None else min(float(w_rueck), wf - einbinden)
    pts = [(u, z, wf + a) for u in (u0, u1) for z, a in pr] + [(u, z, wr) for u in (u0, u1) for z in (pr[0][0], pr[-1][0])]
    return W.huelle(pts), ann


def wand_gerade_aus_sonden(P_, laenge, min_dreh=0.03, max_rest=0.015, min_sonden=4, min_anteil=0.6):
    """EINE Stelle fuer 'steht die gebaute Wand schraeg?' (29.11.2026; Linien, Relief, Fenster): Sonden [(u, w)] der gebauten Flaeche -> robuste Gerade w = c + m u
    (Theil-Sen: Median der Paarsteigungen, c = Median der Reste). gedreht = Gang |m| x laenge >= min_dreh UND mindestens min_anteil der Sonden liegen
    <= max_rest auf der Geraden (einzelne Reliefsteine/Fugen unter der Sonde stoeren nicht - Pod-Vergleich 29.11.: Gesims West blieb parallel, weil 2 von 5
    Sonden auf Steinen sassen); sonst Vermerk 'unruhig' bzw. parallel. None bei < min_sonden Sonden."""
    if len(P_) < min_sonden: return None
    uu = np.array([p[0] for p in P_], float); ww = np.array([p[1] for p in P_], float)
    sl = [(ww[j] - ww[i]) / (uu[j] - uu[i]) for i in range(len(uu)) for j in range(i + 1, len(uu)) if abs(uu[j] - uu[i]) > 1e-6]
    if not sl: return None
    m_ = float(np.median(sl)); c_ = float(np.median(ww - m_ * uu)); r_ = np.abs(ww - (c_ + m_ * uu)); rest = float(np.max(r_)); anteil = float(np.mean(r_ <= max_rest))
    gang = abs(m_) * float(laenge)
    if gang < min_dreh: return dict(gedreht=False, m=m_, c=c_, gang=gang, rest=rest, vermerk="")
    streu_k = float(np.median(np.abs(ww - np.median(ww)))); streu_g = float(np.median(r_))   # Streuung um eine Konstante (parallel) bzw. um die Gerade
    erklaert = streu_g <= max_rest and streu_k >= 2.0 * max(streu_g, 0.002)                # Gerade erklaert die Sonden klar besser als 'parallel'
    if anteil < min_anteil and not erklaert: return dict(gedreht=False, m=m_, c=c_, gang=gang, rest=rest,
                                        vermerk=f"Wand unruhig (nur {anteil:.0%} der Sonden <= {max_rest} m an der Geraden, Median-Rest {streu_g:.3f} gegen {streu_k:.3f} m parallel) - Gang {gang:.3f} m nicht als Drehung genommen, Sondentiefe Median")
    return dict(gedreht=True, m=m_, c=c_, gang=gang, rest=rest, vermerk=f"Wand gedreht {np.degrees(np.arctan(m_)):+.2f} Grad gegen die Messebene (Gang {gang:.3f} m, {len(P_)} Sonden, {anteil:.0%} an der Geraden, Median-Rest {streu_g:.3f} gegen {streu_k:.3f} m parallel)")


def wand_rahmen_gebaut(koerper, W, u0, u1, z_unten, z_oben, min_dreh=0.03, max_rest=0.015, anteile=(0.05, 0.16, 0.27, 0.38, 0.5, 0.62, 0.73, 0.84, 0.95)):
    """Rahmen der GEBAUTEN Wand ueber u0..u1 (29.11.2026, Grundkoerper aus Fotokanten R3): Stab-Sonden (flaeche_w) an 5 Stellen 0,15 m unter z_unten (sonst ueber z_oben),
    Ausgleichsgerade w(u). Steht die Wand schraeg (Gang ueber die Laenge >= min_dreh) UND liegen die Sonden auf der Geraden (groesster Rest <= max_rest), wird ein
    Wand-Rahmen entlang der gebauten Flaeche geliefert (Flaeche dort bei w = 0, u von 0 bis zur neuen Laenge). Sonst (parallel, zu wenig Sonden, unruhiges Relief)
    der bisherige Rahmen W (Vermerk bei unruhiger Wand). Die Lage kommt aus der gebauten Wand (Grundkoerper aus Fotokanten), nicht aus LoD2.
    -> (W_rahmen, u0_neu, u1_neu, vermerke)."""
    us = [u0 + f * (u1 - u0) for f in anteile]
    def sonden(z_):
        return [(u_, w_) for u_, w_ in ((u_, flaeche_w(koerper, W, u_, z_)) for u_ in us) if w_ is not None]
    P_ = sonden(z_unten - 0.15)
    if len(P_) < 4: P_ = sonden(z_oben + 0.15)
    G_ = wand_gerade_aus_sonden(P_, u1 - u0, min_dreh, max_rest)
    if G_ is None: return W, u0, u1, []
    if not G_["gedreht"]: return W, u0, u1, ([G_["vermerk"]] if G_["vermerk"] else [])
    m_, c_, gang, rest = G_["m"], G_["c"], G_["gang"], G_["rest"]
    pa = np.array(W.punkt(u0, 0.0, c_ + m_ * u0)[:2]); pb = np.array(W.punkt(u1, 0.0, c_ + m_ * u1)[:2])
    W2 = Wand(pa, pb, aussen=pa + W.n)
    return W2, 0.0, W2.laenge, [f"Wand gedreht {np.degrees(np.arctan(m_)):+.2f} Grad gegen die Messebene (Gang {gang:.3f} m ueber {u1 - u0:.2f} m, {len(P_)} Sonden, Rest {rest:.3f} m) - Bauteil entlang der gebauten Wand"]


def linien_aus_json(koerper, datei, einbinden=0.10, luecke_max=0.5):
    """Gesimse, Baender, Verdachungen und Balkenkopf-Reihen aus tools/linien_bauteile.py (audit/linien_auto.json, Kettenstufe 'bauplan_linien', 24.11.2026).
    Lage der Koerperflaeche je Bauteil per Stab-Sonde (flaeche_w, 3 Stellen 0,15 m unter dem Profil, sonst darueber) - das Bauteil haengt an der GEBAUTEN Wand
    (Relief/Wandversatz), nicht an der Messebene. Masse (Hoehe je Kante, Ausladung, Stueckzahl, Teilung) aus den Fotos; ANNAHMEN stehen im JSON und im Beleg.
    Ohne getroffene Flaeche wird nichts gebaut (nichts schwebend). Liefert (koerper, belege).
    29.11.2026 KONTAKT-GUARD (Abnahme schwabentor-1122, Kette 1128i/1129a: 'Koerperzahl 4', loses Teil 4,6 x 11,6 x 8,6 mm = Band f00 z 2,35-3,10): die Sonde
    0,15 m UNTER dem Band traf eine vorstehende Reliefzelle (w -0,17), in Bandhoehe lag die gebaute Wand 0,13 m tiefer -> Rueckseite 0,027 m VOR der Wand, Band frei.
    Jetzt wird die gebaute Wand IN Bauteilhoehe gesucht (wand_hinter_streifen, 3 Hoehen, wie kastenkoerper_aus_wolkenrest): liegt sie hinter wf, reicht nur die
    Rueckseite bis an sie (+ einbinden); Front/Profil bleiben aus den Fotokanten (Beleg rueckseite_verlaengert_m). Keine Wand bis luecke_max hinter wf -> NICHT gebaut
    (Beleg 'kein Kontakt'). ANNAHME luecke_max 0,5 m wie kastenkoerper_aus_wolkenrest (groesster gemessener Wandversatz 0,42 m + Rand)."""
    if not os.path.exists(datei): return koerper, []
    try: J = json.load(open(datei))
    except Exception as e: return koerper, [dict(seite="wand", element="Linien-Bauteile NICHT gebaut", quelle=datei, hinweis=f"JSON nicht lesbar: {e}")]
    belege = []; teile = []
    for fid, F in (J.get("fassaden") or {}).items():
        o = np.array(F["o"], float); W_ = Wand(o, o + np.array(F["d"], float), aussen=o + np.array(F["n"], float))
        def wand_bei(us, z_unten, z_oben):
            ws = [w for w in (flaeche_w(koerper, W_, u_, z_unten - 0.15) for u_ in us) if w is not None]
            if not ws: ws = [w for w in (flaeche_w(koerper, W_, u_, z_oben + 0.15) for u_ in us) if w is not None]
            return float(np.median(ws)) if ws else None
        for B in F.get("bauteile", []):
            if B.get("uebertragen"):          # 06.12.2026 KET104 Nutzerregel: Profil/Mass einer Seite nie auf eine andere - auch nicht aus einer alten linien_auto.json
                belege.append(dict(seite="wand", element=f"{B['typ']} {fid} z {B['z0']:.2f}: NICHT gebaut (Profil von Wand {B['uebertragen']}, hier nicht gemessen)",
                                   quelle="tools/linien_bauteile.py", hinweis="Nutzerregel 06.12.2026: jede Seite nur aus ihren eigenen Fotos")); continue
            u0, u1 = float(B["u0"]), float(B["u1"]); wf = wand_bei([u0 + f * (u1 - u0) for f in (0.2, 0.5, 0.8)], float(B["z0"]), float(B["z1"]))
            if wf is None: belege.append(dict(seite="wand", element=f"{B['typ']} {fid} z {B['z0']:.2f}: NICHT gebaut", quelle="tools/linien_bauteile.py", hinweis="keine Koerperflaeche an der Stelle getroffen")); continue
            # 29.11.2026 (Grundkoerper aus Fotokanten R3, Westwand schwabentor-1122 ~1 Grad gedreht: Gesims mit EINER Sondentiefe parallel zum Fassadenrahmen = am einen
            # Ende eingegraben): steht die GEBAUTE Wand schraeg zur Messebene, wird das Bauteil im Rahmen der gebauten Wand gezogen (Vorstand = Fotomass an jeder Stelle).
            W_b, ug0, ug1, ann_dreh = wand_rahmen_gebaut(koerper, W_, u0, u1, float(B["z0"]), float(B["z1"]))
            if W_b is not W_: wf = 0.0
            ann_dreh = list(ann_dreh)
            zp = sorted(float(z_) for z_, _a in B["profil"]); zp0, zp1 = zp[0], max(zp[-1], zp[0] + 1e-3)
            ws = [w for w in wand_hinter_streifen(koerper, W_b.a, W_b.t, W_b.n, ug0, ug1, wf - einbinden - luecke_max, wf, [zp0 + f * (zp1 - zp0) for f in (0.1, 0.5, 0.9)]) if w is not None]
            if not ws:
                belege.append(dict(seite="wand", element=f"{B['typ']} {fid} z {B['z0']:.2f}: NICHT gebaut (kein Kontakt: keine gebaute Wand in Bauteilhoehe bis {luecke_max:.2f} m hinter der Sonde)",
                                   quelle="tools/linien_bauteile.py; Kontakt-Guard bauteile.linien_aus_json (wand_hinter_streifen)", hinweis=f"Sonde w {wf:.3f} ausserhalb der Bauteilhoehe")); continue
            verl = max(0.0, wf - min(ws))
            t_, ann = linien_profil(W_b, ug0, ug1, B["profil"], wf, einbinden, w_rueck=min(ws) - einbinden if verl > 0 else None)
            ann = ann_dreh + ann
            if t_ is None: belege.append(dict(seite="wand", element=f"{B['typ']} {fid}: NICHT gebaut", quelle="tools/linien_bauteile.py", hinweis="; ".join(ann))); continue
            teile.append(t_)
            if verl > 0: ann = ann + [f"KONTAKT: Rueckseite um {verl:.2f} m bis an die gebaute Wand in Bauteilhoehe verlaengert (Sonde ausserhalb traf w {wf:.2f}), Front gemessen"]
            belege.append(dict(seite="wand", rueckseite_verlaengert_m=round(verl, 3), element=f"{B['typ'].capitalize()} {fid} z {B['z0']:.2f}-{B['z1']:.2f} m, u {u0:.2f}..{u1:.2f}, Ausladung {B['ausladung']:.2f} m",
                               quelle="tools/linien_bauteile.py: waagerechte Fotokanten (Ebenen-Sweep, " + str(B.get("fotos")) + " Fotos)" + (f", Profil von Wand {B['uebertragen']}" if B.get("uebertragen") else ""),
                               # 30.11.2026 BAUWEISE: Foto-Messung nur, wenn das Profil an DIESER Wand gemessen ist (uebertragen = nicht gemessen -> ungemessen)
                               **({} if B.get("uebertragen") else {"gestalt_quelle": GQ.messung("linien_bauteile", n_fotos=_n_fotos(B.get("fotos")), fassade=fid, typ=B["typ"], z0=B["z0"], z1=B["z1"])}),
                               z0=B["z0"], z1=B["z1"], u0=u0, u1=u1, ausladung=B["ausladung"], profil=B["profil"], wand_w=round(wf, 3), fehlende_kanten_haufen=len(B.get("haufen") or []),
                               hinweis="; ".join((B.get("annahmen") or []) + ann + [f"Ausladung aus {', '.join(sorted(set(str(k.get('aus') or '?') for k in B.get('kanten', []))))}"])))
        for R in F.get("balkenkoepfe", []):
            b, a, z0, z1 = float(R["b"]), float(R["ausladung"]), float(R["z0"]), float(R["z1"]); n_ok = 0
            for u_ in R["u"]:                                                # 25.11.2026 (Kopie 1122zd: Kopf Sued u 2,73 sass 0,3 m IN der Wand - eine Sonde traf eine Fuge/
                ws_ = [w for w in (flaeche_w(koerper, W_, uu, zz) for uu in (u_ - b / 3, u_, u_ + b / 3) for zz in (z0 - 0.15, z1 + 0.15)) if w is not None]   # Relieftiefe):
                wf = max(ws_) if ws_ else None                                 # 6 Sonden unter/ueber dem Kopf, AEUSSERSTE Flaeche (der Kopf liegt auf, Fugen sind tiefer)
                if wf is None: continue
                t_, ann = linien_profil(W_, u_ - b / 2, u_ + b / 2, [(z0, a), (z1, a)], wf, einbinden)
                if t_ is not None: teile.append(t_); n_ok += 1
            belege.append(dict(seite="wand", element=f"Balkenkopf-Reihe {fid}: {n_ok} von {R['n']} gebaut, z {z0:.2f}-{z1:.2f}, Breite {b:.2f}, Ausladung {a:.2f} m",
                               quelle="tools/linien_bauteile.py: kompakte vorstehende Kantenhaufen (Ebenen-Sweep, >= 3 Fotos je Kopf)", u=R["u"], teilung=R.get("teilung"), anzahl=n_ok,
                               gestalt_quelle=GQ.messung("linien_bauteile", n_fotos=_n_fotos(R.get("fotos")), fassade=fid, typ="balkenkopf_reihe", z0=z0, z1=z1,
                                                         **({"fotos_gesehen": int(R["fotos_gesehen"])} if R.get("fotos_gesehen") else {})),   # 06.12.: Mehrheit der sehenden Fotos (gueltig)   # 30.11.2026 BAUWEISE
                               hinweis=R.get("ausladung_aus", "") + "; Groesse = Ausdehnung der Kantenhaufen"))
    if teile: koerper = koerper + M.batch_boolean(teile, OpType.Add) if len(teile) > 1 else koerper + teile[0]
    return koerper, belege


def _umriss_prisma(W, o, unten, w0, w1):
    """Schnittkoerper eines Umrisses aus tools/nischen_fenster.py (u0, u1, z1, bogen{form, kaempfer, scheitel}) von Hoehe 'unten' an, Tiefe w0..w1."""
    b = o.get("bogen") or {}; br = o["u1"] - o["u0"]; m = (o["u0"] + o["u1"]) / 2
    if b.get("form", "gerade") == "gerade": return W.kasten(o["u0"], o["u1"], unten, o["z1"], w0, w1)
    return W.prisma(bogen_querschnitt(b["form"], br, b["kaempfer"], b["scheitel"], unten), u=m, w0=w0, w1=w1)


def stichbogen(breite, unten, kaempfer, scheitel, nseg=24):
    """Querschnitt (quer, hoch) einer Stichbogenoeffnung (Segmentbogen): Pfeiler von 'unten' bis zum Kaempfer, darueber ein Kreissegment mit Pfeilhoehe scheitel - kaempfer (< halbe Breite)."""
    a = breite / 2; h = scheitel - kaempfer; R = (a * a + h * h) / (2 * h); zc = scheitel - R; w0 = np.arcsin(min(a / R, 1.0))
    return CrossSection([[[-a, unten], [a, unten]] + [[R * np.sin(w), zc + R * np.cos(w)] for w in np.linspace(w0, -w0, nseg)]])


def korbbogen(breite, unten, kaempfer, scheitel, nseg=24):
    """Querschnitt (quer, hoch) einer Korbbogen-/Ellipsenbogenoeffnung: Pfeiler bis zum Kaempfer, darueber eine halbe Ellipse (Halbachsen breite/2 und scheitel - kaempfer).
    17.11.2026 Kaufhaus-Laube: die Boegen setzen am Kaempfer SENKRECHT an (kein Knick wie beim Stichbogen), sind aber flacher als ein Halbkreis (Pfeil 1,45 m bei 1,8 m halber Breite)."""
    a = breite / 2; h = scheitel - kaempfer
    return CrossSection([[[-a, unten], [a, unten]] + [[a * np.cos(w), kaempfer + h * np.sin(w)] for w in np.linspace(0, np.pi, nseg)][:-1] + [[-a, kaempfer]]])


def bogen_querschnitt(form, breite, kaempfer, scheitel, unten):
    """Querschnitt einer Bogenoeffnung nach Formfamilie (wie tools/element_einpassen.py / oeffnungen_bogen.py): 'rund' (Halbkreis ueber dem Kaempfer), 'stich' (Segmentbogen), 'spitz' (zwei Kreisboegen),
    'korb' (halbe Ellipse, senkrechter Ansatz am Kaempfer)."""
    if form == "korb": return korbbogen(breite, unten, kaempfer, scheitel)
    if form == "spitz": return spitzbogen(breite / 2, kaempfer, scheitel, unten=unten)
    if form == "stich" and scheitel - kaempfer < breite / 2 - 1e-3: return stichbogen(breite, unten, kaempfer, scheitel)
    return rundbogen(breite, unten, kaempfer + breite / 2)


def oeffnungen_aus_wandbild(koerper, datei, ncc_min=0.2, ersatz=None, steg_tiefe=0.05, vor=0.05, nur=None, nur_frei=False, frei_tiefe=0.3, frei_anteil=0.5):
    """OEFFNUNGEN AUS DEM WANDBILD bauen (18.11.2026, Rueckwand/Laube; Datei von tools/oeffnungen_wandbild.py): je Oeffnung der Bildumriss als Nische bis zur
    gemessenen Tiefe (Parallaxe der Einzelfoto-Orthos) - der flache Nischengrund IST die Rueckwand nach Regel A (Glas/Torblatt in Leibungstiefe). Bei Fenstern
    die Stege (Pfosten/Kaempfer/Rahmen = Zellen in Wandfarbe innerhalb des Umrisses) steg_tiefe dick vor dem Grund. 'flach' (Tafel, Bild) wird nicht gebaut.
    Tiefe unsicher (NCC innen < ncc_min): ersatz[klasse] = (tiefe, quelle) aus objekt.json (benannte Quelle), sonst Tiefe der sichersten Oeffnung derselben Klasse auf derselben Wand (ANNAHME), sonst nicht gebaut.
    VOR aushoehlen aufrufen: die Hohlraumschale folgt dann der Nische (kein Durchblick ins Innere). nur = Liste von Fassaden-ids. Liefert (koerper, belege).
    nur_frei (18.11.2026, Generator-Vorlage der Kette): eine Oeffnung wird nur gebaut, wenn vor ihr Luft ist (Sonde frei_tiefe vor der Wandebene ueber dem Umriss zu
    < frei_anteil gefuellt) - im Kettenmodell ist eine Innenwand ohne freilegendes Bauteil (Laube) noch im Vollkoerper; dort geschnitten gaebe es eingeschlossene Hohlraeume (Luftinseln)."""
    import json, os
    if not os.path.exists(datei): return koerper, []
    belege = []; ersatz = ersatz or {}
    for fid, F in json.load(open(datei)).items():
        if nur and fid not in nur: continue
        o, _ = wand_gesetzt(os.path.join(os.path.dirname(os.path.abspath(datei)), "schleife_korrekturen.json"), F)     # 24.11.2026: Nischentiefe ab der GESETZTEN Wand (wandlage_fotokanten)
        W = Wand(o, o + np.array(F["d"], float), aussen=o + np.array(F["n"], float)); s = -1.0 if W.spiegel else 1.0
        sicher = {}
        for e in F["oeffnungen"]:
            if e.get("tiefe") is not None and not e.get("flach") and e.get("ncc_innen", 0) >= ncc_min and e.get("ncc_innen", 0) > sicher.get(e["klasse"], (0, 0))[1]: sicher[e["klasse"]] = (e["tiefe"], e["ncc_innen"], e["zone"])
        ab = None; zu = None; liste = []; verdeckt = []
        for e in F["oeffnungen"]:
            if e.get("flach") or not e.get("umriss"): continue
            if e.get("tiefe") is not None and e.get("ncc_innen", 0) >= ncc_min: T, q = e["tiefe"], "gemessen (Parallaxe, NCC %.2f)" % e["ncc_innen"]
            elif e["klasse"] in ersatz: T, q = ersatz[e["klasse"]][0], "Ersatzquelle: " + ersatz[e["klasse"]][1] + " (eigene Messung %s, NCC %.2f zu schwach)" % (e.get("tiefe"), e.get("ncc_innen", 0))
            elif e["klasse"] in sicher: T, q = sicher[e["klasse"]][0], "ANNAHME: wie %s u %.2f..%.2f (eigene Messung %s, NCC %.2f zu schwach)" % (e["klasse"], sicher[e["klasse"]][2][0], sicher[e["klasse"]][2][1], e.get("tiefe"), e.get("ncc_innen", 0))
            else: continue
            P = [[s * u, z] for u, z in e["umriss"]]
            if sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) < 0: P = P[::-1]
            if nur_frei:
                u_ = [p_[0] for p_ in e["umriss"]]; z_ = [p_[1] for p_ in e["umriss"]]; so = W.kasten(min(u_), max(u_), min(z_), max(z_), 0.02, frei_tiefe)
                if (koerper ^ so).volume() > frei_anteil * so.volume(): verdeckt.append("%s u %.2f..%.2f" % (e["klasse"], min(u_), max(u_))); continue
            k = M.extrude(CrossSection([P]), T + vor).translate((0, 0, -T)).transform(W.matrix(0)); ab = k if ab is None else ab + k
            if e["klasse"] == "fenster":
                for st in e.get("stege", []):
                    S = [[s * u, z] for u, z in st]
                    if sum(S[i][0] * S[(i + 1) % len(S)][1] - S[(i + 1) % len(S)][0] * S[i][1] for i in range(len(S))) < 0: S = S[::-1]
                    k2 = M.extrude(CrossSection([S]), steg_tiefe + 0.01).translate((0, 0, -T - 0.01)).transform(W.matrix(0)); zu = k2 if zu is None else zu + k2
            liste.append(dict(klasse=e["klasse"], zone=e["zone"], tiefe=round(float(T), 3), tiefe_quelle=q))
        if ab is not None: koerper = koerper - ab
        if zu is not None: koerper = koerper + zu
        if verdeckt: belege.append(dict(seite="wand", element="Wand %s: %d Oeffnungen NICHT gebaut (Wand liegt im Vollkoerper, kein Bauteil legt sie frei)" % (fid, len(verdeckt)), quelle="bauteile.oeffnungen_aus_wandbild nur_frei; " + os.path.basename(datei), hinweis="; ".join(verdeckt) + " - Freilegung (Laube/Halle) fehlt im Generator (ZIEL_PIPELINE_H0 L3)"))
        if liste:
            belege.append(dict(seite="wand", element="Wand %s: %d Oeffnungen aus dem Wandbild (%s)" % (fid, len(liste), ", ".join("%s %.2f m tief" % (x["klasse"], x["tiefe"]) for x in liste)),
                               quelle="tools/oeffnungen_wandbild.py: Zone OWLv2, Umriss aus dem feinen Wandbild (Helligkeit + Farbabstand zur Wand), Tiefe Parallaxen-Sweep der Einzelfoto-Orthos; " + os.path.basename(datei),
                               hinweis="; ".join("%s u %.2f..%.2f: %s" % (x["klasse"], x["zone"][0], x["zone"][1], x["tiefe_quelle"]) for x in liste) + "; Stege 5 cm vor dem Grund = ANNAHME", oeffnungen=liste))
    return koerper, belege


NUR_MESSFLAECHE = ("messflaeche_anzug", "wandversatz_abschnitt")   # 07.12.2026 ABW107: Abschnitt-Wandlage (turm_vektor) ist nur Bezug fuer Ortsteine/Umgang, der Koerper ist schon gestuft (wand_teil); als Kasten: KeyError d, Generator abgestuerzt


def korrekturen_aus_json(koerper, datei, art=None, ohne=None):
    """Korrekturen der Abweichungsschleife (tools/ebenen_schleife.py, audit/schleife_korrekturen.json, 21.11.2026; Methode modelle/METHODE_EBENEN_BAUPLAN.md).
    Jede Korrektur setzt ein Rechteck einer Ebene auf die dort aus Fotokanten gemessene Tiefe: {fassade, o, d, n, u0, u1, z0, z1, w_ist, w_soll, grund}.
    w_soll > w_ist: Kasten von w_ist - 0,05 bis w_soll anfuegen; w_soll < w_ist: von w_soll bis w_ist + 0,05 abtragen. Nur Eintraege mit angenommen != false. Liefert (koerper, belege)."""
    if not os.path.exists(datei): return koerper, []
    plus, minus, belege = [], [], []; KL = json.load(open(datei)).get("korrekturen", [])
    # 21.11.2026: ein Zusatzkasten reicht bis hinter die GEMESSENE Wand seiner Fassade (Wandversatz), nicht nur bis w_ist - 0,05: w_ist war die Lage des damaligen Reliefs
    # (Putzwand 0,11 m vor der Ebene); seit das Relief auf der Koerperflaeche sitzt, schwebten die Kaesten (schwabentor-1120 f03: 2 freie Stuecke).
    wv_ = {}
    for K in KL:
        if K.get("art") == "wandversatz" and K.get("angenommen") is not False: wv_[K.get("fassade")] = min(wv_.get(K.get("fassade"), 0.0), float(K["w_soll"]))
    for K in KL:
        if K.get("art") in NUR_MESSFLAECHE: continue                     # 06.12.2026 ABW106: 'messflaeche_anzug' (wandlage_fotokanten) gilt nur fuer die Wandbild-Messflaeche, nie am Koerper
        if K.get("angenommen") is False or (art and K.get("art") != art) or (ohne and K.get("art") == ohne): continue      # art='wandversatz': am GRUNDKOERPER vor dem Relief (1. Fassung trug das Relief mit ab: Modellkanten 208 000 -> 38 000)
        if K.get("art") == "wandversatz" and K.get("im_grundkoerper") and os.environ.get("GRUNDKOERPER_LOD2") != "1":   # 29.11.2026 R3: Wand steht schon im Foto-Grundriss
            belege.append(dict(seite="wand", element=f"Korrektur {K.get('id', '')} {K.get('fassade', '')}: im Grundkoerper aus Fotokanten (kein zweiter Abtrag)",
                               quelle="tools/grundkoerper_fotokanten.py (audit/grundkoerper_fotokanten.json); Lage fuer Fenster/Relief bleibt w_soll %+.2f m: %s" % (K["w_soll"], K.get("grund", "")), rolle="bericht"))   # TOR78: kein Abtrag = keine Geometrie (Wand steht im Foto-Grundkoerper)
            continue
        o = np.array(K["o"], float); d = np.array(K["d"], float); n = np.array(K["n"], float)
        P = lambda u, z, w: [o[0] + u * d[0] + w * n[0], o[1] + u * d[1] + w * n[1], z]
        wa, wb = (min(K["w_ist"], wv_.get(K.get("fassade"), 0.0)) - 0.05, K["w_soll"]) if K["w_soll"] > K["w_ist"] else (K["w_soll"], K["w_ist"] + 0.05)
        (plus if K["w_soll"] > K["w_ist"] else minus).append(M.hull_points([P(u, z, w) for u in (K["u0"], K["u1"]) for z in (K["z0"], K["z1"]) for w in (wa, wb)]))
        belege.append(dict(seite="wand", element=f"Korrektur {K.get('id', '')} {K.get('fassade', '')}: u {K['u0']:.2f}..{K['u1']:.2f} z {K['z0']:.2f}..{K['z1']:.2f} von {K['w_ist']:+.2f} auf {K['w_soll']:+.2f} m",
                           quelle="Abweichungsschleife tools/ebenen_schleife.py: " + K.get("grund", ""), kennzahl_vorher=K.get("vorher"), kennzahl_nachher=K.get("nachher")))
    if minus: koerper = koerper - M.batch_boolean(minus, OpType.Add)
    if plus: koerper = koerper + M.batch_boolean(plus, OpType.Add)
    return koerper, belege


def drehkoerper_aus_wolkenrest(koerper, datei, nseg=48):
    """Runde Anbauten (Treppenturm, Rundturm, Saeule) aus tools/wolke_rest.py (--uebernehmen -> audit/koerper_auto.json, 21.11.2026): Haufen der dichten Wolke, der NICHT am Modell liegt, Form 'rund'.
    Achse = Kreisausgleich im Grundriss, Gestalt = gemessenes DREHPROFIL r(z) in 0,25-m-Scheiben (Schaft, Gesims) - kein Musterteil. Unter der ersten Scheibe bis z 0 mit deren Radius
    (Boden von der Wolke abgeschnitten); oben endet der Koerper, wo die Wolke endet (Haube/Dach nur, wenn die Wolke sie zeigt - sonst im Beleg als FEHLT). Nur Haufen mit angenommen != false."""
    if not os.path.exists(datei): return koerper, []
    belege = []; aus_vb = wolkenrest_im_vorbau(datei)
    for H in json.load(open(datei)).get("haufen", []):
        P = H.get("profil") or []
        if H.get("form") != "rund" or len(P) < 4 or H.get("angenommen") is False or H.get("id") in aus_vb: continue
        x, y = H["kreis"]["x"], H["kreis"]["y"]; dz = P[1][0] - P[0][0]; weg = []
        # 24.11.2026 GLATTER PUTZ-SCHAFT (Befund 1122zb f04, Treppenturm: Foto glatter weisser Putz bis zum Gesims, Modell 0,7-m-Kerbe z 10,5-12,2 und 48-Eck mit 0,2-m-Facetten):
        # (a) Profilhoehen am Suchrand der Umrissmessung sind kein Messwert (rund_aus_umriss.profil_bereinigen; Daten vor diesem Fix tragen sie noch);
        # (b) Facette <= Druckmindestmass (MINMM x SCALE, 0,07 m in H0): Segmentzahl aus dem groessten Radius statt fest 48 - glatter Putz ist rund, nicht 7,5-Grad-Knicke.
        r0_ = (H.get("umriss") or {}).get("start_wolke", {}).get("r") or (H.get("kreis_wolke") or {}).get("r")
        if H.get("mass_quelle") == "foto_umriss" and r0_:
            from rund_aus_umriss import profil_bereinigen
            P, weg = profil_bereinigen(P, r0_)
        dmin_ = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
        r_max_ = max([p[1] for p in P] + [float((H.get("dach") or {}).get("r_traufe") or 0.0)])
        nseg = max(int(nseg), int(np.ceil(2 * np.pi * r_max_ / max(dmin_, 1e-3))))
        if weg: belege.append(dict(seite="wand", rolle="bericht", element=f"Rundkoerper {H.get('id', '')}: {len(weg)} Profilhoehen am Suchrand verworfen (z {weg})", quelle="rund_aus_umriss.profil_bereinigen",
                                   hinweis="Radius am Rand des Suchbereichs = kein Umriss gefunden; Hoehe traegt den Radius der gemessenen Hoehe darunter"))
        kd, bel_k = kegeldach_teile(H.get("dach"), x, y, P, nseg)                   # 23.11.2026: Kegeldach aus den Foto-Umrissen (rund_aus_umriss.kegeldach), sonst flach wie bisher
        if kd: P = [p for p in P if p[0] < kd[0] - 1e-6]
        # 09.12.2026 TOR72 (Treppenturm rund_x2y23z1, Praezision 0,498: ~10 waagrechte Ringe im glatten Putz, die kein Foto zeigt). Klasse "Drehprofil als Stapel
        # ueberlappender Kegelstuempfe": jedes Stueck ragte 5 mm ueber die naechste Profilhoehe -> wo sich r aendert, eine Mikrostufe (waagrechte Flaeche, 90-Grad-Knick)
        # = erfundene Modellkante je 0,5 m. Wie Haube/Kegeldach (30.11.) jetzt EIN Drehkoerper aus denselben Profilpunkten (drehprofil_koerper): Knick nur, wo das Profil knickt.
        # 17.12.2026 P-W (Klasse "Modellboden = eine Ebene", tools/gelaende_fuss.py): steht der Koerper auf Gelaende UNTER z 0 (DGM1 + Rahmenversatz als Lage, Fotokante
        # der Kontaktlinie als Beleg, gepaart besser), reicht der Schaft bis dorthin (z_fuss); Gestalt bleibt das Drehprofil. Guard: 0 >= z_fuss >= -TIEF_MAX, sonst z 0 wie bisher.
        from gelaende_fuss import TIEF_MAX as _TM; zf_ = H.get("z_fuss"); zf_ = float(zf_) if isinstance(zf_, (int, float)) and -_TM <= float(zf_) <= 0.0 else 0.0
        teile = [schaft_aus_profil((x, y), P, (kd[0] + 0.005) if kd else P[-1][0] + dz / 2, nseg, z_unten=zf_)]
        if zf_ < 0: belege.append(dict(seite="wand", rolle="bericht", element=f"Rundkoerper {H.get('id', '')}: Fuss bis Gelaende z {zf_:+.2f} (statt z 0)",
                                       quelle="tools/gelaende_fuss.py: Lage DGM1 + Rahmenversatz, Fotobeleg Kontaktlinie, gepaart " + str((H.get("gelaende_fuss") or {}).get("gepaart")),
                                       hinweis="Hoehe = erlaubte Rolle (Lage); Gestalt = Drehprofil aus Fotokanten, unterster Radius nach unten verlaengert"))
        if kd: teile += kd[1]
        # 28.11.2026 (Kette 1128e, Nutzer "Anbau-Dach schlecht"): das LoD2-Prisma des Anbaus (ANNAHME Flachdach auf Wandoberkante 13,69 m, Ecken ausserhalb des Kreises) stand
        # als Kasten um das gemessene geschweifte Kegeldach (Spitze 14,30 m). Ein LoD2-Teil, dessen Grundriss der gemessene Rundkoerper deckt, wird durch ihn ERSETZT, nicht ergaenzt.
        r_d_ = max([p[1] for p in P] + [float((H.get("dach") or {}).get("r_traufe") or 0.0)])
        z_d_ = max(P[-1][0] + dz / 2, float((H.get("dach") or {}).get("z_spitze") or 0.0) if kd else 0.0)
        # 28.11.2026 (Quellen-Waechter #104 rot): Gestalt ist der Foto-Rundkoerper, LoD2 nur die Lage des abgetragenen Teils -> Fotomass im Beleg mitgeben
        koerper, bel_l = lod2_teil_durch_rund(koerper, lod2_teile_aus_objekt(datei), x, y, r_d_, z_d_,
                                              foto_umriss=H.get("id") if H.get("mass_quelle") == "foto_umriss" else None)
        ans_, bel_a = rund_anschluss(koerper, x, y, P, kd[0] if kd else P[-1][0] + dz / 2, nseg)
        Q_q = (H.get("umriss") or {}).get("querschnitt") or {}
        rk_, bel_kap = rund_kappen(M.batch_boolean(teile + ans_, OpType.Add), H.get("kappung"), x, y, float(np.median([p[1] for p in P])),   # 25.11.2026 Abflachung aus Fototextur
                                   z_schaft=kd[0] if kd else P[-1][0] + dz / 2, probe=Q_q.get("fenster_liste"), tol=float(Q_q.get("toleranz") or 0.08))
        koerper = koerper + rk_; gq_r = GQ.gestalt_aus_rund(H)
        if H.get("veto"): GQ.veto(f"Rundkoerper {H.get('id', '')}", H["veto"].get("art", "lage"), None, None, H["veto"].get("quelle"), seite="wand", text=H["veto"].get("text"))   # 29.11.: Lage-Veto nur rot
        belege += GQ.uebernehmen(bel_l + bel_a + bel_k + bel_kap, gq_r)                 # Teile desselben Foto-Rundkoerpers (Kegeldach, Anschluss, Kappung, LoD2-Ersatz)
        belege.append(dict(seite="wand", gestalt_quelle=gq_r, element=f"Rundkoerper {H.get('id', '')} bei x {x:.2f} y {y:.2f}: Schaft r {float(np.median([p[1] for p in P])):.2f} m, z 0..{P[-1][0] + dz / 2:.2f} m, groesster Radius {max(p[1] for p in P):.2f} m",
                           quelle=(f"FOTO-UMRISS (tools/rund_aus_umriss.py): {H.get('umriss', {}).get('fotos')} Fotos, {H.get('umriss', {}).get('beobachtungen')} Umrissbeobachtungen, Drehprofil in {len(P)} Hoehen, Traufe {H.get('traufe')}; Lage aus der dichten Wolke (Wolkenradius {H.get('kreis_wolke', {}).get('r')} m nur Startwert)"
                                   if H.get("mass_quelle") == "foto_umriss" else f"dichte Wolke: Rest am Modell ({H['punkte']} Punkte), Kreisausgleich Rest {H['kreis']['rest']} m, Drehprofil in {len(P)} Scheiben (tools/wolke_rest.py) - VORLAEUFIG, kein Fotomass"),
                           hinweis="ANNAHME: voll (nicht hohl), " + ("Kegeldach siehe eigener Beleg" if kd else "oben flach abgeschlossen, wo die Wolke endet - Haube/Dach FEHLT") + "; Oeffnungen fehlen (Abwicklung noch nicht in der Kette)",
                           # 10.12.2026 (Treppenturm-Haubenfuss schief, Kurzkette 030824): Drehkoerper = waagerechte Kreise z 0..Spitze -> Kreis-Guard der Hoehenabbildung
                           # (hoehen_angleich.kreis_rest, Achse senkrecht); Form fuer den Guard, kein neues Mass. Test tools/test_hoehen_drehkoerper.py.
                           kreis=dict(mitte=[round(float(x), 4), round(float(y), 4), 0.0], n=[0.0, 0.0, 1.0], r=round(float(r_d_), 4), z1=round(float(z_d_), 4))))
        KREISE_GEBAUT.append(dict(belege[-1]["kreis"], element=belege[-1]["element"][:60]))
    return koerper, belege


def rund_anschluss(koerper, x, y, P, z_oben, nseg=48, max_luecke=0.15, ueber=0.05, schritt=0.01):
    """28.11.2026: Anschluss eines gemessenen Rundkoerpers an den Baukoerper, wenn das LoD2-Nebenteil dazwischen entfaellt (dach_bauen.nebenteile_durch_rund).
    Schwabentor rund0: Schaft r 1,555 bei y 22,91, Hauptkoerper-Nordwand y ~21,34 - der Kreis BERUEHRT die Wand nur (Flaeche im Hauptgrundriss 0,000 m2) -> zweiter Koerper.
    Luecke g = kleinster Abstand Schaftkreis (kleinster Profilradius) -> Koerperschnitt in Schaftmitte, gesucht in 1-cm-Schritten bis max_luecke (Fototoleranz).
    g <= max_luecke: Schaft wird um g + ueber zum Koerper hin gezogen (Huelle zweier Zylinder, z 0..z_oben) - folgt dem gemessenen Radius, kein Musterteil.
    Ueberlappt der Schaft schon (g = 0, >= 0,01 m2): nichts. g > max_luecke: freistehend, nichts gebaut, Beleg. -> ([Teile], Belege)."""
    r = float(min(p[1] for p in P)); z_m = 0.5 * float(z_oben); cs = koerper.slice(z_m)
    if cs.is_empty(): return [], []
    kreis = lambda r_: CrossSection.circle(r_, nseg).translate((float(x), float(y)))
    if (cs ^ kreis(r)).area() >= 0.01: return [], []
    g = None
    for k in range(1, int(round(max_luecke / schritt)) + 1):
        if (cs ^ kreis(r + k * schritt)).area() > 1e-4: g = k * schritt; break
    if g is None:
        return [], [dict(seite="wand", element=f"Rundkoerper bei x {x:.2f} y {y:.2f} ohne Anschluss: Luecke zum Baukoerper > {max_luecke} m (z {z_m:.1f})", quelle="bauteile.rund_anschluss",
                         hinweis="freistehend gebaut (eigener Koerper im STL) - Lage pruefen, nicht verschoben")]
    c = np.array((cs ^ kreis(r + g + ueber)).bounds(), float); m_ = np.array([0.5 * (c[0] + c[2]), 0.5 * (c[1] + c[3])]) - np.array([x, y], float)
    dirn = m_ / max(np.linalg.norm(m_), 1e-9); v = dirn * (g + ueber)
    zyl = M.cylinder(float(z_oben), r, r, nseg)
    teil = M.hull(zyl.translate((float(x), float(y), 0.0)) + zyl.translate((float(x + v[0]), float(y + v[1]), 0.0)))
    return [teil], [dict(seite="wand", element=f"Rundkoerper bei x {x:.2f} y {y:.2f}: Anschluss an den Baukoerper, Luecke {g:.2f} m (<= {max_luecke}) ueberbrueckt, z 0..{z_oben:.2f}",
                         quelle="bauteile.rund_anschluss (Gueltigkeits-Guard, keine Messung)", hinweis=f"Schaft r {r:.2f} m um {g + ueber:.2f} m Richtung ({dirn[0]:+.2f}, {dirn[1]:+.2f}) gezogen")]


def lod2_teile_aus_objekt(datei):
    """LoD2-Grundrissteile im Modellrahmen (u/v wie tools/dach_bauen.gebaeude_aus_lod2) fuer audit/<datei> eines Objekts -> (polys, haupt, hoehen) oder None.
    hoehen[i] = Prismenhoehe, wie dach_bauen sie fuer einen Teil ohne Dachmessung baut (eigene LoD2-Wandoberkante, sonst LoD2 heights)."""
    oj = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(datei))), "objekt.json")
    try:
        obj = json.load(open(oj)); gml = obj["lod2"]["gml"]
        from lod2_gebaeude import grundflaechen
        from dach_bauen import ccw, _abstand_rand
        r = obj["rahmen"]; m0, xh, yh, g0 = np.array(r["mitte_utm"], float), np.array(r["xhat_utm"], float), np.array(r["yhat_utm"], float), float(r["gelaende"])
        meta, gr, wa = grundflaechen(obj, gml)
        if meta is None: return None
    except Exception: return None
    polys = [ccw(np.c_[(p[:, :2] - m0) @ xh, (p[:, :2] - m0) @ yh]) for p in gr]
    fl = [abs(CrossSection([p.tolist()]).area()) for p in polys]; haupt = int(np.argmax(fl)); hoehen = []
    for i, uv in enumerate(polys):
        mw = lambda w: np.r_[(w[:, :2].mean(0) - m0) @ xh, (w[:, :2].mean(0) - m0) @ yh]            # wie dach_bauen: nur EIGENE Waende (nicht am Nachbarteil)
        eig = [w for w in wa if len(w) >= 3 and _abstand_rand(mw(w), uv) < 0.3 and all(_abstand_rand(mw(w), q) > 0.5 for j, q in enumerate(polys) if j != i)]
        hs = meta.get("heights") or []
        hoehen.append(float(max(w[:, 2].max() for w in eig) - g0) if eig else (float(hs[i]) if i < len(hs) else None))
    return polys, haupt, hoehen


def lod2_teil_durch_rund(koerper, teile, x, y, r, z_oben, deckung_min=0.8, rand=0.1, foto_umriss=None):
    """Gemessener Rundkoerper (Achse x/y, groesster Radius r inkl. Traufe, oben bis z_oben) ERSETZT ein LoD2-Nebenteil, dessen Grundriss er zu >= deckung_min deckt
    (Kreis r + rand). Abgetragen wird das Teilprisma bis max(LoD2-Hoehe, z_oben) + 0,5 m, ohne den Raum der uebrigen LoD2-Teile (Hauptkoerper bleibt unberuehrt).
    Das Hauptteil wird nie ersetzt. -> (koerper, belege). teile = lod2_teile_aus_objekt(...) oder None (dann unveraendert)."""
    if not teile: return koerper, []
    polys, haupt, hoehen = teile; belege = []
    kreis = CrossSection.circle(float(r) + rand, 96).translate((float(x), float(y)))
    for i, p in enumerate(polys):
        if i == haupt: continue
        cs = CrossSection([p.tolist()]); a = cs.area()
        if a <= 1e-6: continue
        dk = (cs ^ kreis).area() / a
        if dk < deckung_min: continue
        andere = [CrossSection([q.tolist()]) for j, q in enumerate(polys) if j != i]
        frei = cs
        for q in andere: frei = frei - q
        h = min(max(float(hoehen[i] or 0.0), float(z_oben)) + 0.5, float(z_oben) + 3.0)      # Guard: nie hoeher als 3 m ueber dem Rundkoerper abtragen (Traufe/Ueberstand des Hauptdachs)
        lo = koerper.bounding_box()[2]
        v0 = koerper.volume(); koerper = koerper - M.extrude(frei, h - lo + 1.0).translate((0.0, 0.0, lo - 1.0))
        belege.append(dict(seite="wand", element=f"LoD2-Teil {i} durch Rundkoerper bei x {x:.2f} y {y:.2f} ersetzt (Deckung {dk:.2f})", quelle="bauteile.lod2_teil_durch_rund",
                           volumen_weg_m3=round(float(v0 - koerper.volume()), 2), **({"foto_umriss": foto_umriss, "rolle": "bericht"} if foto_umriss else {}),   # 29.11.: Abtrag unter dem Foto-Rundkoerper = bericht; ohne Fotomass Gestaltentscheid aus Wolke = rot
                           hinweis=f"LoD2-Prisma (Hoehe {hoehen[i]}) stand als Kasten um Schaft/Dach des gemessenen Rundkoerpers (Radius {r:.2f} m, oben {z_oben:.2f} m) - Form aus Fotos geht vor LoD2"))
    return koerper, belege


KAPPUNG_MIN = 0.5    # x Schaftradius: Kappebene mindestens einen halben Radius vor der Achse (sonst ist es kein abgeflachter Rundkoerper - Messung ungueltig)


def rund_kappen(koerper_r, kappung, x, y, r_s, z_schaft=None, probe=None, tol=0.08):
    """25.11.2026 (Treppenturm Tuer Nord f04: Kreis 0,12-0,15 m vor der Fototextur-Flaeche, tools/rund_aus_umriss.querschnitt_tor): Rundkoerper an gemessenen Halbraeumen
    n.X <= abstand im Hoehenbereich z0..z1 abflachen (Kappung = Ebenen-Sweep der Fototextur, kein Musterteil). Guard: Ebene >= KAPPUNG_MIN x Schaft vor der Achse, z1 > z0.
    -> (Koerper, Belege)."""
    if not kappung: return koerper_r, []
    bel = []; L = float(math.hypot(x, y)) + 4.0 * r_s + 20.0
    for K in kappung:
        try:
            nx, ny, c, z0, z1 = float(K["nx"]), float(K["ny"]), float(K["abstand"]), float(K["z0"]), float(K["z1"]); vor = c - (nx * x + ny * y); z1_m = z1
            # 30.11.2026 (Teilbau-Pruefung Treppenturm: Stufe am Probenende): Kappung endete am Ende des Probenbereichs -> bis zum Schaftende (Kranz/Dach), keine ungemessene Stufe
            if z_schaft is not None and z_schaft > z1 and os.environ.get("KAPPUNG_PROBENENDE") != "1":
                from rund_aus_umriss import kappung_offen_oben
                if kappung_offen_oben(K, probe, tol): z1 = float(z_schaft)
            if vor < KAPPUNG_MIN * r_s or z1 <= z0 + 0.05:
                bel.append(dict(seite="wand", element=f"Rundkoerper-Kappung Sektor {K.get('theta')} verworfen", quelle="bauteile.rund_kappen",
                                hinweis=f"Guard: Ebene {vor:.2f} m vor der Achse (min {KAPPUNG_MIN * r_s:.2f}) / z {z0}-{z1}")); continue
            box = M.cube((L, 2 * L, z1 - z0)).translate((0.0, -L, z0)).rotate((0.0, 0.0, math.degrees(math.atan2(ny, nx)))).translate((c * nx, c * ny, 0.0))
            koerper_r = koerper_r - box
            bel.append(dict(seite="wand", element=f"Rundkoerper abgeflacht: Sektor {K.get('theta')} Grad, Flaeche {vor:.2f} m vor der Achse (Kreis {K.get('r_kreis')}, d {K.get('d')}), z {z0}-{z1:.2f}"
                            + (f" (Probe bis {z1_m}, darueber nichts Rundes gemessen -> bis Schaftende)" if z1 > z1_m else ""),
                            quelle=("FOTOKANTEN (tools/portal_profil.py Oeffnungs-Vorderkanten trianguliert -> tools/rund_aus_umriss.lage_aus_fotokanten: Punkte in einer Ebene innerhalb des Kreises)"
                                    if K.get("quelle") == "fotokanten" else "FOTO-TEXTUR (tools/rund_aus_umriss.flaechen_probe/querschnitt_tor: Ebenen-Sweep frontal, beide Fotohaelften einig)"),
                            hinweis="Querschnitt an dieser Seite nicht kreisrund"))
        except Exception as e:
            bel.append(dict(seite="wand", element="FEHLER Rundkoerper-Kappung", quelle="bauteile.rund_kappen", hinweis=str(e)))
    return koerper_r, bel


def kegeldach_teile(KD, x, y, P, nseg=48):
    """KEGELDACH eines Rundkoerpers (23.11.2026) aus dem Block 'dach' (tools/rund_aus_umriss.kegeldach: Traufe z/r und Spitze aus den Umriss-Mantellinien der Fotos).
    Formfamilie gerade (ein Kegel) oder geschweift/gebaucht (Block "profil": Traufe -> Knick -> Spitze, je Stueck ein Kegelstumpf; Guard: z steigend, r nicht wachsend).
    -> ((z_traufe, [Teile]) | None, Belege). Gueltigkeits-Guard: Block gueltig, Spitze >= 0,2 m ueber der Traufe, Traufradius 0,5..2 x Schaft, mind. 2 Profilhoehen unter der Traufe;
    sonst None (Rundkoerper bleibt oben flach, Beleg nennt den Grund). Druckbar: Traufbrett mind. MINMM x SCALE dick (0,8 mm in H0 = 7 cm), Spitze als Kegelstumpf mit
    Radius MINMM/2 x SCALE (keine Nadelspitze unter dem Druckmass)."""
    if not KD: return None, []
    if not KD.get("gueltig"): return None, [dict(seite="dach", rolle="bericht", element=f"Kegeldach Rundkoerper bei x {x:.2f} y {y:.2f} NICHT gebaut", quelle="tools/rund_aus_umriss.kegeldach", hinweis=str(KD.get("grund")))]
    dmin = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    z_t, r_e, z_s = float(KD["z_traufe"]), float(KD["r_traufe"]), float(KD["z_spitze"]); r_s = float(np.median([p[1] for p in P if p[0] < z_t] or [p[1] for p in P]))
    unter = [p for p in P if p[0] < z_t - 1e-6]
    if z_s < z_t + 0.2 or not 0.5 * r_s <= r_e <= 2.0 * r_s or len(unter) < 2:
        return None, [dict(seite="dach", rolle="bericht", element=f"Kegeldach Rundkoerper bei x {x:.2f} y {y:.2f} NICHT gebaut (Guard)", quelle="bauteile.kegeldach_teile", hinweis=f"Traufe z {z_t} r {r_e}, Spitze z {z_s}, Schaft r {r_s:.2f}, Profilhoehen unter der Traufe {len(unter)}")]
    nseg_d = int(KD.get("n_ecken") or 0) if int(KD.get("n_ecken") or 0) >= 3 else nseg
    r_top = max(r_druck(dmin, nseg_d), 0.01); brett = dmin                                   # Spitze: schmalste Breite des gebauten n-Ecks >= dmin (30.11.2026)
    # 29.11.2026 Haube aus Profilpunkten (rund_aus_huelle.dach_block_punkte): Querschnitt n-Eck nur, wenn der t-Test es belegt (n_ecken), Lage phase (Ecke 0, Grad)
    n_e = int(KD.get("n_ecken") or 0); ph = float(KD.get("phase") or 0.0)
    # 23.11.2026 geschweiftes/gebauchtes Dach: Profil (Traufe -> Knick -> Spitze) aus rund_aus_umriss.kegeldach, je Stueck ein Kegelstumpf; gerade = ein Stumpf
    PR = [[float(z), float(r)] for z, r in (KD.get("profil") or [[z_t, r_e], [z_s, 0.0]])]
    if any(z1 <= z0 + 1e-3 or r1 > r0 + 1e-6 for (z0, r0), (z1, r1) in zip(PR[:-1], PR[1:])) or abs(PR[0][0] - z_t) > 1e-3 or abs(PR[-1][0] - z_s) > 1e-3:
        return None, [dict(seite="dach", rolle="bericht", element=f"Kegeldach Rundkoerper bei x {x:.2f} y {y:.2f} NICHT gebaut (Guard Profil)", quelle="bauteile.kegeldach_teile", hinweis=f"Profil {PR} nicht steigend/verjuengend")]
    z_o, r_o = PR[-2]; PR[-1] = [z_s - (z_s - z_o) * r_top / max(r_o, 1e-9), r_top]                 # Spitze als Stumpf mit Druckradius (auf der Mantellinie des obersten Stuecks)
    # 30.11.2026 (Blindpruefung, Klasse Ringpaar-Stuecke): Traufbrett + Haube als EIN Drehkoerper (drehprofil_koerper) statt gestapelter Kegelstuempfe mit 5 mm
    # Ueberlappung - die liessen an jeder Profilhoehe eine waagrechte Mikrostufe stehen (wand1: 0,02-0,04 m2 je Hoehe). Gestalt unveraendert (gleiche Profilpunkte).
    pr_ = [(z_t - brett, r_e), (z_t, r_e)] + ([(z_t + 1e-3, PR[0][1])] if abs(PR[0][1] - r_e) > 1e-6 else []) + [(z_, max(r_, r_top)) for z_, r_ in PR[1:]]   # Traufbrett (sonst Messerkante am Ueberstand)
    teile = [drehprofil_koerper((x, y), pr_, nseg_d, ph if n_e >= 3 else 0.0)]
    # Aufsatz (rund_aus_huelle.dach_block_punkte): Stange Hals -> Kugel (Radius = Druckmindestmass, im Foto unter der Kantenaufloesung) und Kugel aus den Fotos
    auf_txt = []
    for q in KD.get("aufsatz") or []:
        if q.get("art") == "stange" and float(q["z1"]) > float(q["z0"]) + 0.05:
            rs_ = max(float(q.get("r") or 0.0), 1.1 * dmin / math.sqrt(math.pi)); z0_ = float(q["z0"]) - 0.05   # Querschnitt >= dmin^2 (Schweben-Tor: Verbindung >= Druckmindestquerschnitt)
            teile.append(M.cylinder(float(q["z1"]) - z0_ + 0.02, rs_, rs_, 16).translate((x, y, z0_))); auf_txt.append(f"Stange z {q['z0']}..{q['z1']} r {rs_:.3f} (ANNAHME Druckmass)")
        elif q.get("art") == "kugel" and float(q.get("r") or 0) >= r_top:
            teile.append(M.sphere(float(q["r"]), 24).translate((x, y, float(q["z"])))); auf_txt.append(f"Kugel z {q['z']} r {q['r']} ({q.get('n')} Fotos)")
    fam = KD.get("familie") or "kegel"; kn = KD.get("knick")
    return (z_t - brett, teile), [dict(seite="dach", element=f"Kegeldach ({fam}) Rundkoerper bei x {x:.2f} y {y:.2f}: Traufe z {z_t:.2f} r {r_e:.2f} (Schaft {r_s:.2f}), "
                                       + (f"Knick z {kn['z']:.2f} r {kn['r']:.2f} (unten {KD.get('neigung_unten_grad')} / oben {KD.get('neigung_oben_grad')} Grad), " if kn else f"Neigung {KD.get('neigung_grad')} Grad, ")
                                       + f"Spitze z {z_s:.2f}" + (f", {n_e}-Eck" if n_e >= 3 else "") + (", " + ", ".join(auf_txt) if auf_txt else ""),
                                       quelle=(f"{KD['quelle']}: {KD.get('fotos')} Fotos, je Profilpunkt >= {KD.get('einig')} Fotos" if KD.get("profil_punkte") else
                                               f"tools/rund_aus_umriss.kegeldach: Umriss-Mantellinien in {KD.get('fotos')} kalibrierten Fotos, {KD.get('einig')} einig ueber die Spitze, Stuetze {KD.get('stuetze')}")
                                       + (f"; Formwahl {KD.get('formwahl')}" if KD.get("formwahl") else ""),
                                       hinweis=("Profil aus Profilpunkten je 0,15 m (Mehrheit/MAD je Hoehe), Querschnitt " + (f"{n_e}-Eck (t-Test)" if n_e >= 3 else "rund (n-Eck nicht belegt)") + "; "
                                                if KD.get("profil_punkte") else "ANNAHME: Traufhoehe = Traufe/Oberkante des Drehprofils (Mantellinie koppelt z und r); Profil aus geraden Kegelstuempfen (Knick statt stetiger Schweifung); ")
                                       + f"Traufbrett {brett:.2f} m und Spitzenradius {r_top:.3f} m = Druckmindestmass, nicht gemessen" + ("" if auf_txt else "; Knauf/Wetterfahne nicht gebaut"))]


def dach_aus_profil(koerper, datei):
    """Dach als SCHICHTKOERPER aus tools/dach_profil_wolke.py (audit/dach_profil.json, 21.11.2026): je Hoehenscheibe das Rechteck der dichten Wolke im Fassadenrahmen (Ueberstand, Neigung,
    Laternenkoerper ohne Musterteil). Das bisherige Modell wird ueber z0 abgetragen, die Scheiben werden als Huellen aufeinanderfolgender Rechtecke aufgesetzt; oben flach, wo die Wolke endet.
    Seiten ohne Wolke sind im Profil an der gemessenen Achse gespiegelt (ANNAHME, im Beleg)."""
    if not os.path.exists(datei): return koerper, []
    D = json.load(open(datei)); P = D.get("scheiben") or []
    if len(P) < 4 or D.get("angenommen") is False: return koerper, []
    o = np.array(D["o"], float); d = np.array(D["d"], float); n = np.array(D["n"], float); dz = float(D.get("schritt", 0.5)); z0 = float(D["z0"])
    R = lambda p, z: [[o[0] + u * d[0] + v * n[0], o[1] + u * d[1] + v * n[1], z] for u in (p[1], p[2]) for v in (p[3], p[4])]
    koerper0 = koerper                                                             # 29.11.2026: ohne Foto-Dach bleibt der Koerper wie er ist (nichts abgetragen, nichts aus der Wolke)
    import turm_vektor as TV                                                       # 30.11.2026: Turm-Massliste gueltig -> Traufkasten + Zeltdach-Ringe aus tools/turm_vektor.py (Rezept V3)
    TVM = TV.aktiv(os.path.dirname(os.path.dirname(os.path.abspath(datei))))
    if TVM is not None and TVM.get("dach"): z0 = float(TVM["wandkopf"]["z"])     # ueber dem Wandkopf gilt nur das Dach (Reliefreste/alte Dachteile weg)
    lo, hi = koerper.bounding_box()[:3], koerper.bounding_box()[3:]; koerper = koerper - M.cube((hi[0] - lo[0] + 20, hi[1] - lo[1] + 20, hi[2] - z0 + 40)).translate((lo[0] - 10, lo[1] - 10, z0))
    SF = D.get("spitze_foto") or {}; ab = spitze_ab(SF); bel_sp = []
    if TVM is not None and TVM.get("dach"):
        with GQ.im_schritt("turm_vektor_dach", os.path.dirname(os.path.dirname(os.path.abspath(datei)))):
            teile, rings_, z_ob, bel_fl = TV.dach_teile(TVM)
        fl_ = (0, rings_, z_ob); oben = [list(map(float, q)) for q in rings_[-1]]; z_r0 = float(min(q[2] for q in rings_[0])); bel_tr, kaesten_tr = [], []
        return _dach_aufsatz(koerper, teile, fl_, oben, SF, D, R, P, z0, z_r0, bel_sp, bel_tr, bel_fl, kaesten_tr, ab, quelle_dach="tools/turm_vektor.py (Rezept V3: Traufkasten + Zeltdach-Ringe aus triangulierten Traufecken)")
    if ab is not None: P = [p for p in P if p[0] + dz <= ab + 1e-6] or P[:1]       # 21.11.2026: ueber 'ab' kommt die Laterne/Spitze aus den Foto-Silhouetten (tools/spitze_aus_umriss.py), die Wolke ist dort duenn
    # 21.11.2026 (Nutzer "noch nicht gut", neben_eigen__IMG_20261106_113231.jpg: dicke dunkle Traufe im Foto, duenne 2-cm-Scheibe im Modell): Traufe der Seiten mit
    # Fotomessung (tools/traufe_aus_fotos.py, Block 'traufe_foto') als Traufkasten mit Untersicht + Stirn; Scheiben dort auf die Aussenkante begrenzt, Traufring eingefuegt.
    P, kaesten_tr, bel_tr = traufe_einbauen(P, D)
    rest_tr = [b_ for b_ in bel_tr if b_.get("rolle") == "nicht_gebaut"]          # Traufseiten ohne Foto-Messung (Traufring dort waere Wolke)
    # 22.11.2026 (Koordinator, Kontrollbild IMG_113056: Foto gerade Pyramide, Modell glockig gestuft + breiter Absatz unter dem Aufsatz): DACHFLAECHE aus den Foto-
    # Silhouetten (tools/dachflaeche_aus_umriss.py, Block 'flaeche_foto': Profil g(t; c) von der Foto-Traufkante bis zum Fuss des Aufsatzes) statt Wolkenscheiben.
    fl_, bel_fl = flaeche_aus_foto(P, D)
    # 29.11.2026 (BEWEIS PLAN_HANDMODELL_IN_KETTE: V3-Rezept Punkte statt Huelle): Zeltdach aus TRIANGULIERTEN Traufecken + Gratprofil (tools/dach_punkte.py, Block 'punkte_foto')
    # ersetzt die Fotoflaeche, wenn die Stufe es gewaehlt hat (Rueckprojektion <= bisher UND Laser-Hoehe gruen); DACH_PUNKTE=1 erzwingt es fuer Proben (Beleg sagt es).
    pk_, bel_pk = zeltdach_aus_punkten(P, D)
    if pk_ is not None: fl_, bel_fl = pk_, bel_pk + [dict(b_, element="ERSETZT (Punktedach gewaehlt): " + b_["element"], rolle="bericht") for b_ in bel_fl]
    elif bel_pk: bel_fl = bel_fl + bel_pk
    # 29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoss 1, Nutzer 21:45): das Dach ist NIE mehr das Schichtprofil der dichten Wolke. Gebaut wird nur mit Foto-Dachflaeche
    # (flaeche_foto/punkte_foto) UND Traufring aus Fotos auf allen Seiten; zwischen z0 und dem Traufring laeuft die Wand des Grundkoerpers senkrecht weiter (Querschnitt bei z0),
    # die Wolkenscheiben sind nur noch Rahmen/Lage. Sonst: Dach NICHT gebaut (audit/nicht_gebaut.json mit Fotoauftrag), Koerper unveraendert.
    if fl_ is None or rest_tr or not any(len(p_) > 6 and p_[6] == "traufe_foto" for p_ in P):
        grund_ = ("keine gueltige Foto-Dachflaeche (flaeche_foto/punkte_foto)" if fl_ is None else "") + ("; " if fl_ is None and rest_tr else "") + \
                 ("Traufe ohne Foto-Messung: " + ", ".join(b_["element"] for b_ in rest_tr) if rest_tr else ("" if fl_ is None else "kein Traufring aus Fotos"))
        nb_ = [GQ.nicht_bauen(f"Dach ab z {z0:.1f} m (Dachflaeche, Traufkasten, Laterne/Spitze)", grund_ + " - frueher: Schichtprofil der dichten Wolke", seite="dach",
                              versucht="dichte Wolke (tools/dach_profil_wolke.py)", wo="Dachflaeche und Traufe aller vier Seiten, Laterne")]
        return koerper0, nb_ + [dict(b_, rolle="bericht") for b_ in bel_fl if not b_.get("gestalt_quelle")] + [b_ for b_ in bel_tr if b_.get("rolle") == "nicht_gebaut"]
    rings_ = fl_[1][1:] if pk_ is not None else fl_[1]                          # Punktedach: Ring 0 = Anschlussscheibe der Wolke -> weg, Start an den Fotoecken
    oben = [list(map(float, q)) for q in rings_[-1]]; z_r0 = float(min(q[2] for q in rings_[0]))
    cs_ = koerper.slice(z0 - 0.05)
    teile = [M.extrude(cs_, max(z_r0 - z0 + 0.1, 0.05)).translate((0.0, 0.0, z0 - 0.05))] if not cs_.is_empty() else []   # Wand des Grundkoerpers bis zum Traufring
    teile += [M.hull_points(np.vstack([a_, b_]).tolist()) for a_, b_ in zip(rings_[:-1], rings_[1:])]
    return _dach_aufsatz(koerper, teile, (fl_[0], rings_, fl_[2]), oben, SF, D, R, P, z0, z_r0, bel_sp, bel_tr, bel_fl, kaesten_tr, ab)


def _dach_aufsatz(koerper, teile, fl_, oben, SF, D, R, P, z0, z_r0, bel_sp, bel_tr, bel_fl, kaesten_tr, ab, quelle_dach="bauteile.dach_aus_profil (29.11.2026 Quelle als Feld: Wolkenscheiben nur Rahmen, nie Gestalt)"):
    """Zweiter Teil von dach_aus_profil (30.11.2026 herausgezogen, damit tools/turm_vektor.py denselben Laterne-/Spitzen-Aufsatz nutzt): Dachkopf, Laterne bzw. Spitze aus Fotos
    auf die obersten Ringe, Traufkaesten anfuegen. -> (koerper, belege)."""
    ab = float(fl_[2]) if SF.get("gueltig") and SF.get("profil") and SF.get("angenommen") is not False else None
    LB = laterne_aus_block(D.get("laterne_foto"), SF) if ab is not None else None
    if LB is not None:
        lp, hq = LB
        # 28.11.2026 (Nutzer-Screenshots 1127b + Bestand: Laterne SCHWEBT ueber flacher Platte z ~46): bis dahin z_fuss = min(Messung, Dachkopf + 0,3) - zwei Messungen
        # (laterne_aus_fotos z_pfosten_unten, dachflaeche Fuss des Aufsatzes) ohne Kopplung an die Dachflaeche unter den Pfosten; Dach oben als flache Platte (Fussquadrat).
        # Jetzt: Dachkopf = oberste Dachflaeche bis zur Achse verlaengert (dach_spitze), Pfostenfuss auf der Dachflaeche (laterne_sitz), Guard: Laterne eigenes Teil -> ROT.
        rg_ = [np.asarray(r, float) for r in fl_[1]] if fl_ is not None else [np.asarray(R(p, p[0]), float) for p in P] + [np.asarray(oben, float)]
        sp_, sp_h = dach_spitze(rg_, lp["z_pfosten_oben"] - 0.1) if os.environ.get("OHNE_DACHKOPF") != "1" else (None, "OHNE_DACHKOPF (Rot-Probe)")
        if sp_ is not None: teile.append(M.hull_points(np.vstack([rg_[-1], [sp_]]).tolist())); rg_ = rg_ + [np.array([sp_])]
        zf_, lu_, ls_h = laterne_sitz(rg_, lp) if os.environ.get("OHNE_LATERNENSITZ") != "1" else (None, None, "OHNE_LATERNENSITZ (Rot-Probe)")
        if zf_ is not None: lp = dict(lp, z_fuss=zf_)
        else: z_dach = min(p[2] for p in oben); lp = dict(lp, z_fuss=max(min(lp["z_fuss"], z_dach + 0.3), z_dach + 0.05))   # alter Weg (Rot-Probe / Pfosten ueber dem Dachrand)
        lk, lh = laterne(**lp); LF = D["laterne_foto"]
        sitz_ = M.batch_boolean([t for t in teile] + [lk], OpType.Add); n_dach = len(M.batch_boolean(teile, OpType.Add).decompose()); n_mit = len(sitz_.decompose())
        teile.append(lk); rot_sitz = (n_mit > n_dach) or zf_ is None
        lh = [sp_h, ls_h] + lh + ([f"ROT LATERNE SCHWEBT: Laterne bildet ein eigenes Teil ({n_mit} statt {n_dach} Koerper) - Luecke zur Dachflaeche > 0"] if n_mit > n_dach else [])
        if lu_ is not None and lu_ > LATERNE_SITZ_TOL: lh.append(f"Kopplung noetig: Messung allein liesse {lu_:.2f} m Luecke (> {LATERNE_SITZ_TOL} m)")
        bel_sp = [dict(seite="dach", **(dict(klasse="ROT", rot_grund="Laterne sitzt nicht auf der Dachflaeche") if rot_sitz else {}), sitz=dict(dachkopf=sp_, luecke_ohne_kopplung_m=lu_, koerper_dach=n_dach, koerper_mit_laterne=n_mit),
                       element=("ROT " if rot_sitz else "") + f"Laterne aus Fotokanten: {lp['n']} Pfosten (b {lp['b_pfosten']:.2f} m, Umkreis {lp['r_pfosten']:.2f} m) z {lp['z_fuss']:.2f}..{lp['z_pfosten_oben']:.2f}, "
                                              f"Krempe z {lp['krempe']['z_kante']:.2f} (r {lp['krempe']['r_kante']:.2f}), Haube {LF.get('familie')} {lp['n_haube']}-Eck bis Hals z {lp['haube'][-1][0]:.2f}, "
                                              f"Knauf {lp['knauf']}, Nadel bis z {lp['nadel'][0] if lp['nadel'] else None}"
                                              + (f", Glocke z {lp['glocke']['z_unten']:.2f}..{lp['glocke']['z_oben']:.2f}" if lp.get("glocke") else ""),
                       quelle=f"tools/laterne_aus_fotos.py: {len(LF.get('fotos', [])) - len(LF.get('ausreisser', []))} Fotos (az {LF.get('az_bereich')}), Pfosten-Kontrastabstand {LF['pfosten'].get('abstand')}; bauteile.laterne",
                       gestalt_quelle=GQ.messung("laterne_aus_fotos", fotos=[f_ for f_ in LF.get("fotos", []) if f_ not in set(LF.get("ausreisser", []))]),
                       hinweis="; ".join([hq] + lh + list(LF.get("annahmen", [])) + ([LF["nadel_grund"]] if LF.get("nadel_grund") else []) + ["ANNAHME: Nadelradius 0,03 m (nicht gemessen)"]
                                     + ([f"OFFEN: Innenkoerper (Glocke) gemessen, NICHT GEBAUT - Bau-Tor: {((LF.get('glocke') or {}).get('bau_tor') or {}).get('grund') or 'kein gepaartes Urteil'} -> Fleck + Fotoauftrag (Innenraum der Laterne von mehreren Seiten, flach gegen Himmel)"]
                                        if (LF.get("glocke") or {}).get("gueltig") and not _glocke_bauen(LF) else [])
                                     + ["OFFEN: Krempen-Neigung (Ober-/Untersicht) aus Silhouetten nicht bestimmbar - gebaut Vorlauf-Form (Schuerze Rahmen -> Kante; flache Platte im Bestenliste-Tor ROT, 17.12.), Fotoauftrag Untersicht/Profil der Krempe"]))]
        ab = None
    if ab is not None:
        A = SF["achse"]; FP = [p for p in SF["profil"] if p[0] >= ab - 1e-6] or SF["profil"][-1:]
        def ring(p, z):
            if len(p) > 6 and p[4] == "eckig":
                t = math.radians(p[5]); a = p[6]; return [[A[0] + a * (sx * math.cos(t) - sy * math.sin(t)), A[1] + a * (sx * math.sin(t) + sy * math.cos(t)), z] for sx in (-1, 1) for sy in (-1, 1)]
            r = p[6] if len(p) > 6 else p[1]; return [[A[0] + r * math.cos(w), A[1] + r * math.sin(w), z] for w in np.linspace(0, 2 * math.pi, 24, endpoint=False)]
        teile.append(M.hull_points(list(oben) + ring(FP[0], FP[0][0])))                 # Anschluss Dach (Wolke bzw. Fotoflaeche) -> erste Fotohoehe des Aufsatzes
        teile += [M.hull_points(ring(a_, a_[0]) + ring(b_, b_[0])) for a_, b_ in zip(FP[:-1], FP[1:])]
        teile.append(M.hull_points(ring(FP[-1], FP[-1][0]) + spitze_stumpf(A, FP[-1], float(SF["spitze_z"]))))    # letzte Hoehe -> Spitze; 30.11.2026 (Blindpruefer Befund 17): Kegel endet als Stumpf mit Druckradius statt Nadelspitze
        nr_ = sum(1 for p in FP if len(p) > 6 and p[4] == "eckig")
        bel_sp = [dict(seite="dach", element=f"Laterne/Spitze aus Foto-Silhouetten ab z {ab:.2f} bis Spitze z {SF['spitze_z']:.2f} m" + (f", Krempe z {SF['krempe_z']:.2f} (Hals z {SF['hals_z']:.2f})" if SF.get("krempe_z") else ""),
                       quelle=f"tools/spitze_aus_umriss.py: Himmelskante in {SF.get('fotos')} kalibrierten Fotos aus Sektoren {SF.get('sektoren')}, Spitze Median (Streuung {SF.get('spitze_streuung')} m)",
                       gestalt_quelle=GQ.messung("spitze_aus_umriss", n_fotos=SF.get("fotos") if isinstance(SF.get("fotos"), int) else len(SF.get("fotos") or [])),
                       hinweis=f"ANNAHME: Querschnitt {nr_} von {len(FP)} Hoehen eckig, Rest rund (Blickrichtungs-Abhaengigkeit der Halbbreite); Laterne voll gebaut (offene Pfosten nicht aufgeloest); Spitze auf der Dachachse")]
    teile += kaesten_tr
    koerper = koerper + M.batch_boolean(teile, OpType.Add)
    return koerper, [dict(seite="dach", element=(f"Dach ab Wandkopf z {z0:.2f} m neu: Traufkasten + Zeltdach-Ringe (Traufe z {z_r0:.2f}) + Aufsatz aus Fotos" if quelle_dach.startswith("tools/turm_vektor") else f"Dach ab z {z0:.1f} m neu: Wand des Grundkoerpers senkrecht bis zum Traufring z {z_r0:.2f}, darueber Dachflaeche/Traufe/Aufsatz aus Fotos"),
                          quelle=quelle_dach, rolle="vorgang" if quelle_dach.startswith("tools/turm_vektor") else "basis",
                          hinweis="Wandverlaengerung = Querschnitt des Grundkoerpers bei z0 (Gestalt der Wand wie der Grundkoerper); " + ("Laterne/Spitze aus Fotos" if bel_sp else "Spitze/Knauf FEHLT (keine Foto-Messung)"))] + bel_sp + bel_tr + bel_fl


def dachflaeche_monoton(P, tol=0.02):
    """Gueltigkeits-Guard fuer Wolken-Dachscheiben [z, a0, a1, b0, b1, ...] von der breitesten Scheibe (Traufe) bis zur obersten (Laternenfuss, darueber Fotos):
    jede Seite darf nach oben nur zuruecktreten (a0/b0 steigend, a1/b1 fallend, laufendes Minimum der Halbbreite). Wolkenrauschen/Laternenstreuung erzeugte sonst
    umlaufende Absaetze. -> (P neu, Belege). Unterhalb der Traufscheibe bleibt alles (Ueberstand/Traufkasten)."""
    if len(P) < 3: return P, []
    w = [(p[2] - p[1]) + (p[4] - p[3]) for p in P]; i0 = int(np.argmax(w)); Q = [list(p) for p in P]; geaendert = []
    for i in range(i0 + 1, len(Q)):
        alt = Q[i][1:5]
        Q[i][1] = max(Q[i][1], Q[i - 1][1]); Q[i][2] = min(Q[i][2], Q[i - 1][2]); Q[i][3] = max(Q[i][3], Q[i - 1][3]); Q[i][4] = min(Q[i][4], Q[i - 1][4])
        d_ = max(abs(a_ - b_) for a_, b_ in zip(alt, Q[i][1:5]))
        if d_ > tol: geaendert.append((round(float(Q[i][0]), 2), round(float(d_), 2)))
    if not geaendert: return Q, []
    return Q, [dict(seite="dach", element=f"Dachflaeche monoton: {len(geaendert)} Wolkenscheiben ueber der Traufe auf die darunterliegende begrenzt (z, max. Rueckschnitt m: {geaendert})",
                    quelle="bauteile.dachflaeche_monoton (Gueltigkeits-Guard, keine Messung)",
                    hinweis="Wolkenscheibe breiter als die darunter = Rauschen/Streuung, keine belegte Gaube/Auskragung; Dachform weiter aus der Wolke (flaeche_foto ungueltig)")]


def zeltdach_aus_punkten(P, D):
    """ZELTDACH ALS VEKTOR aus triangulierten Fotokanten-Punkten (29.11.2026, Rezept Handmodell V3 schwab_v3_gen.py ~162-181, automatisch: tools/dach_punkte.py, Block 'punkte_foto').
    Ringe (je 4 Ecken, homothetisch zur Achse) von den 4 Traufecken ueber die Gratknicke bis zum oberen Messende; konkaver Knick (Aufschiebling) moeglich, da jede
    Flaeche zwischen zwei Ringen eben ist und kein Huellenschnitt gerechnet wird. Unter der Traufe bleibt die letzte Scheibe unter der Traufstirn (auf den Traufring
    begrenzt) als Anschluss (Untersicht = Ebene Scheibe -> Traufring). -> ((Index der Anschlussscheibe, Ringe, z oben) | None, Belege). Guard: 4 Ecken, Ringe steigend,
    Ringe schrumpfend; gebaut nur bei 'gewaehlt' (Foto-Rueckprojektion + Laser-Hoehenveto in der Stufe) oder DACH_PUNKTE=1 (Probe, Beleg ROT-markiert)."""
    PF = D.get("punkte_foto") or {}
    if not PF.get("gueltig") or PF.get("angenommen") is False or not P or not PF.get("ringe"): return None, []
    erzw = os.environ.get("DACH_PUNKTE") == "1"
    if not PF.get("gewaehlt") and not erzw:
        return None, [dict(seite="dach", element="Punktedach (triangulierte Traufecken + Gratprofil) gemessen, NICHT gewaehlt", quelle="tools/dach_punkte.py", hinweis=str(PF.get("wahl_grund")), rolle="bericht")]
    RG = [np.asarray(r, float) for r in PF["ringe"]]; zt = float(min(r[2] for r in RG[0]))
    zs = [float(r[:, 2].mean()) for r in RG]; A = RG[0][:, :2].mean(0); rad = [float(np.linalg.norm(r[:, :2] - A, axis=1).mean()) for r in RG]
    if len(RG) < 2 or any(b <= a for a, b in zip(zs, zs[1:])) or any(b >= a for a, b in zip(rad, rad[1:])):
        return None, [dict(seite="dach", element="Punktedach NICHT gebaut (Guard: Ringe nicht steigend/schrumpfend)", quelle="bauteile.zeltdach_aus_punkten", hinweis=f"z {zs}, r {rad}", rolle="bericht")]
    o = np.array(D["o"], float); d = np.array(D["d"], float); n = np.array(D["n"], float)
    uv = np.array([[(p[:2] - o) @ d, (p[:2] - o) @ n] for p in RG[0]]); lo, hi = uv.min(0), uv.max(0)
    ir = max([k for k, p in enumerate(P) if p[0] <= zt - 0.25] or [0])
    for p in P[:ir + 1]: p[1], p[2], p[3], p[4] = max(p[1], lo[0]), min(p[2], hi[0]), max(p[3], lo[1]), min(p[4], hi[1])     # Scheiben unter der Traufe nirgends ueber den Traufring
    an = [[*(o + u * d + v * n), float(P[ir][0])] for u in (P[ir][1], P[ir][2]) for v in (P[ir][3], P[ir][4])]
    PR = PF.get("profil") or {}; ec = PF.get("ecken") or []; ue = PF.get("ueberstand_m") or {}
    return (ir, [an] + [r.tolist() for r in RG], zs[-1]), [dict(
        seite="dach", **(dict(klasse="ROT", rot_grund=f"Punktedach ERZWUNGEN (DACH_PUNKTE=1), Stufe: {PF.get('wahl_grund')}") if erzw and not PF.get("gewaehlt") else {}),
        element=f"Zeltdach aus triangulierten Fotopunkten: 4 Traufecken z {', '.join(f'{r[2]:.2f}' for r in RG[0])}, Gratprofil {PR.get('modell')} Knoten {PR.get('knoten')}, "
                f"Ueberstand je Seite {ue} m",
        quelle=f"tools/dach_punkte.py: Traufecken je aus {[len(e.get('fotos', [])) for e in ec]} Fotos (Restfehler px {[e.get('rest_px') for e in ec]}), Gratprofil aus {PR.get('fotos')} Fotos "
               f"(Strahl x Gratebene); Rueckprojektion {PF.get('rueckprojektion')}; Laser {PF.get('laser')}",
        hinweis="Vektorkoerper (Ringe wie Handmodell V3); Profil gemeinsam fuer alle 4 Grate; ueber dem obersten Ring Dachkopf/Laterne wie bisher; Untersicht = Ebene Anschlussscheibe -> Traufring (ANNAHME)",
        gestalt_quelle=GQ.messung("dach_punkte", n_fotos=min([len(e.get("fotos", [])) for e in ec] + [int(PR.get("fotos") or 0) if isinstance(PR.get("fotos"), int) else len(PR.get("fotos") or [])]) if ec else 0))]


def flaeche_aus_foto(P, D, n=12):
    """Dachflaeche aus 'flaeche_foto' (tools/dachflaeche_aus_umriss.py): Ringe von der Traufe (Traufring aus traufe_einbauen, sonst oberste Scheibe unter der Traufe)
    bis zum Fuss des Aufsatzes mit dem gemessenen Profil c. -> ((Index der Anschlussscheibe, Ringe, z_fuss) | None, Belege). Gueltigkeits-Guard: Fuss ueber der Traufe,
    Fuss schmaler als die Traufe."""
    FF = D.get("flaeche_foto") or {}
    if not FF.get("gueltig") or FF.get("angenommen") is False or not FF.get("z_fuss") or not FF.get("fuss") or not P: return None, []
    ir = next((k for k, p in enumerate(P) if len(p) > 6 and p[6] == "traufe_foto"), None)
    if ir is None: ir = max([k for k, p in enumerate(P) if p[0] <= float(FF.get("z_traufe", P[0][0])) + 1e-6] or [0])
    r_ = P[ir]; z_t, z_f = float(r_[0]), float(FF["z_fuss"]); a_f = float(FF["fuss"]["halb"])
    if z_f < z_t + 1.0 or a_f >= 0.9 * min(r_[2] - r_[1], r_[4] - r_[3]) / 2: return None, [dict(seite="dach", element="Dachflaeche aus Fotos NICHT gebaut (Guard)", quelle="bauteile.flaeche_aus_foto", hinweis=f"Fuss z {z_f} / halb {a_f} gegen Traufe z {z_t}", rolle="bericht")]
    from dachflaeche_aus_umriss import ringe as _ringe, ringe_dom1_veto as _veto, ringe_knoten as _ringe_kn, knoten_guard as _kn_guard, knoten_dom1_veto as _kn_veto, segment_neigungen as _kn_neig
    from dachflaeche_aus_umriss import wolke_fuer_dach as _wolke, wolke_kosten as _w_kosten, veto_mehrheit as _w_mehrheit, flaeche_seiten as _fl_seiten, ringe_veto_mehrheit as _veto_mehr
    # 28.11.2026 (Schwabentor-1122 Lauf 1127b: gemessen c 0,5 aus 95 Fotos, Stimmen 39 gerade / 32 geschweift / 24 gewoelbt, gebaut c 0): das gemessene c wird NICHT
    # mehr auf die Familie gerundet - die Familie ist nur Name/Beleg, gebaut wird die gemessene Kurve (Regel "keine freien Multiplikatoren", hier: keine freie Rundung).
    A = np.array(FF.get("achse") or D["o"], float); c_ = float(FF.get("c", 0.0) or 0.0)
    # 23.11.2026 (Schwabentor-1122p HOEHEN-TOR +1,73 m): DOM1-Veto der Fotoflaeche (Block flaeche_foto.dom1_veto aus tools/dachflaeche_aus_umriss.py) - feinere Ringe (0,3 m),
    # damit die Flaeche dem Laser-Knick an der Traufe folgen kann; Seiten > tol ausserhalb der Isolinie auf die Isolinie
    V = FF.get("dom1_veto") or {}; iso = {round(float(q[0]), 2): q[1:5] for q in V.get("isolinien") or []} if V.get("aktiv") else {}
    # 29.11.2026: KEINE feineren Ringe mehr bei aktivem Veto (die dienten nur dem Umformen auf den Laser-Knick) - das Veto aendert die Gestalt nicht, auch nicht die Ringteilung
    eave_ = (np.array(D["o"], float), np.array(D["d"], float), np.array(D["n"], float), r_[1], r_[2], r_[3], r_[4]); fuss_ = (A, a_f, None if FF["fuss"].get("theta") is None else float(FF["fuss"]["theta"]))
    # 25.11.2026 (Kette 1122zd, Turmdach zerstueckelt): Profil als FOLGE GERADER SEGMENTE (Block flaeche_foto.segmente, dachflaeche_aus_umriss.segmente_auswerten) -
    # Ringe an den gemessenen Knoten (Traufring -> Knicke -> Fuss), jede Flaeche zwischen zwei Knoten eben. Knoten auf Traufring/Fuss dieses Baus umgelegt
    # (t bleibt, z der Endknoten = z_t/z_f); Guard (steigend, Mindestsegment, Neigung, Knick) sonst Familie g(t; c) wie bisher, mit Beleg.
    SG = FF.get("segmente") or {}; kn_ = None; bel_sg = []
    if SG.get("gueltig") and SG.get("knoten") and SG.get("angenommen") is not False:
        kn_ = [(float(t), float(z)) for t, z in SG["knoten"]]; kn_[0] = (0.0, z_t); kn_[-1] = (1.0, z_f); g_ = _kn_guard(kn_, eave_, fuss_)
        if g_: bel_sg = [dict(seite="dach", element="Dachprofil-Segmente aus Fotos NICHT gebaut (Guard)", quelle="dachflaeche_aus_umriss.knoten_guard", hinweis=f"Guard: {g_}; Knoten {SG['knoten']} -> Familie g(t; c)", rolle="bericht")]; kn_ = None
    vt = ""; rot = []; tol_v = float(V.get("tol_m", 0.3))
    # 29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoss 4, Nutzer 21:45): Knoten-/Ringveto per Laser/Wolken-MEHRHEIT formte die Dachflaeche um (Laserzug statt Fotozug,
    # Ringseiten auf die Laser-Isolinie). Jetzt: gebaut wird IMMER der Fotozug bzw. die Fotoringe; der Laser (DOM1-Isolinie) ist nur noch HOEHEN-/LAGE-VETO - steht die
    # Fotoflaeche > tol ausserhalb, wird das Element ROT (Ursache klaeren: Rahmen/Massstab/Foto) und das Veto steht in audit/quellen_veto.json. Die Wolke stimmt nicht mehr mit.
    if iso and kn_:
        kn_v, vi_ = _kn_veto(kn_, eave_, fuss_, iso)
        if kn_v:
            g_ = float(vi_.get("foto_minus_laser_max_m") or 0.0)
            GQ.veto("Dachflaeche (Fotozug)", "hoehe", g_, vi_.get("tol_m"), "DOM1 (Laser-Isolinie)", seite="dach", text=f"Laser wuerde den Zug auf {kn_v} legen ({vi_.get('tol_herleitung')}) - nicht umgeformt")
            rot.append(f"DOM1-VETO (formt nicht um): Fotozug bis {g_:.2f} m ausserhalb der Laser-Isolinie (Grenze {vi_.get('tol_m')} m) - Ursache klaeren")
            vt = f"; DOM1-VETO rot: Laser wuerde {kn_v} legen, gebaut bleibt der Fotozug"
        else: vt = f"; DOM1-Pruefung: Fotozug innerhalb der Laser-Isolinie ({vi_.get('grund')})"
    rs = _ringe_kn(eave_, fuss_, kn_, dz=None) if kn_ else _ringe(eave_, fuss_, z_t, z_f, c_, n=n)
    if iso and not kn_:
        _, ein_ = _veto([np.array(r, float) for r in rs], D["o"], D["d"], D["n"], iso, tol=tol_v)   # nur gemessen: die Ringe bleiben die Fotoringe
        if ein_:
            g_ = max(e['foto_m'] - e['laser_m'] for e in ein_)
            GQ.veto("Dachflaeche (Fotoringe)", "hoehe", g_, tol_v, "DOM1 (Laser-Isolinie)", seite="dach", text=f"{len(ein_)} Ringseiten > {tol_v} m ausserhalb - nicht umgeformt")
            rot.append(f"DOM1-VETO (formt nicht um): {len(ein_)} Ringseiten bis {g_:.2f} m ausserhalb der Laser-Isolinie - Ursache klaeren")
        vt = ("; DOM1-VETO rot: " + rot[-1]) if ein_ else "; DOM1-Pruefung: Fotoringe innerhalb der Laser-Isolinie"
    gq_ = GQ.messung("dachflaeche_aus_umriss", n_fotos=int((SG.get("fotos_gut") if kn_ else FF.get("fotos_gut")) or 0), form=("segmente" if kn_ else FF.get("familie")))
    kl_ = dict(klasse="ROT", rot_grund=" | ".join(rot)) if rot else {}               # Bauteilklasse ROT: Konflikt Laser gegen Foto/Wolke = Rahmen-/Messbefund, nicht still umgeformt
    if kn_:
        return (ir, rs, z_f), [dict(seite="dach", **kl_, element=("ROT " if rot else "") + f"Dachflaeche aus Foto-Silhouetten: {SG.get('form')} - Segment-Knoten (t, z) {[(round(t, 3), round(z, 2)) for t, z in kn_]}, Neigung je Segment {_kn_neig(kn_, eave_, fuss_)} Grad, "
                                                       f"von der Traufe z {z_t:.2f} bis zum Fuss des Aufsatzes z {z_f:.2f} (halb {a_f:.2f} m)",
                                    quelle=f"tools/dachflaeche_aus_umriss.py segmente_auswerten: Polygonzug je Foto (Analyse durch Synthese, Modellwahl 1..{SG.get('k_max', 3)} Segmente), Stimmen {SG.get('stimmen')} "
                                           f"aus {SG.get('fotos_gut')} guten Fotos; je Knick Fotos/Streuung {[(q.get('fotos'), q.get('streuung_z')) for q in SG.get('je_knoten', [])]}",
                                    hinweis="ersetzt die Wolkenscheiben ueber der Traufe; Flaechen zwischen den Knoten eben (Grate gerade von Knick zu Knick); ANNAHME: Fussquadrat " + str(FF["fuss"].get("quelle")) + vt, gestalt_quelle=gq_)]
    return (ir, rs, z_f), bel_sg + [dict(seite="dach", **kl_, element=("ROT " if rot else "") + f"Dachflaeche aus Foto-Silhouetten: {FF.get('familie')} (gemessen c {FF.get('c')}, gebaut c {c_}) von der Traufe z {z_t:.2f} bis zum Fuss des Aufsatzes z {z_f:.2f} (halb {a_f:.2f} m)",
                                quelle=f"tools/dachflaeche_aus_umriss.py: Himmelskante in {FF.get('fotos_gut')} guten Fotos gegen gerenderte Profil-Hypothesen, Konsens {FF.get('konsens')}, Restfehler {FF.get('fehler_median')} m (gerade {FF.get('fehler_gerade_median')} m)",
                                hinweis="ersetzt die Wolkenscheiben ueber der Traufe (Wolke/DOM1 dort glockig gestuft); ANNAHME: Fussquerschnitt " + str(FF["fuss"].get("quelle")) + ", Ecken der Traufe laufen gerade zu den Fussecken (Grate)" + vt, gestalt_quelle=gq_)]


TRAUF_SEITEN = {"-d": (1, -1), "+d": (2, 1), "-n": (3, -1), "+n": (4, 1)}      # Seite -> (Index in der Scheibe [z, u_lo, u_hi, v_lo, v_hi], Vorzeichen)


def traufkasten(o, e, t, w_innen, w_wand, z_wand, w_aussen, z_unten, z_oben, s0, s1):
    """TRAUFKASTEN (GENERISCH, 21.11.2026): Prisma entlang einer Dachseite mit Querschnitt Einbindung -> Wandanschluss (w_wand, z_wand) -> Untersicht -> Stirn-Unterkante
    (w_aussen, z_unten) -> Stirn -> Aussenkante (w_aussen, z_oben) -> waagrecht zurueck bis w_innen. w = Abstand von o entlang der Aussennormalen e (2D), s0..s1 entlang t.
    Gestalt nur aus den uebergebenen Massen (tools/traufe_aus_fotos.py), kein Musterteil. Konvexer Querschnitt (z_wand <= z_unten <= z_oben, w_innen < w_wand < w_aussen)."""
    o = np.asarray(o, float); e = np.asarray(e, float); t = np.asarray(t, float)
    q = [(w_innen, z_wand), (w_wand, z_wand), (w_aussen, z_unten), (w_aussen, z_oben), (w_innen, z_oben)]
    return M.hull_points([[*(o + w * e + s * t), z] for w, z in q for s in (s0, s1)])


def traufe_einbauen(P, D, einbinden=0.3):
    """Traufe der FOTO-gemessenen Seiten (dach_profil.json 'traufe_foto', tools/traufe_aus_fotos.py) in das Scheibenprofil einbauen -> (P neu, Traufkaesten, Belege).
    Je gueltiger Seite: alle Scheiben auf die Aussenkante begrenzt (das Dach steht nirgends weiter hinaus als die gemessene Traufe), ein Traufring in Hoehe der
    Aussenkante eingefuegt (die Dachflaeche beginnt an der Traufkante) und ein Traufkasten (Untersicht + Stirn) von der Wand bis zur Aussenkante, entlang der Seite
    bis zur Traufe der Nachbarseiten (Ecke). Seiten ohne gueltige Fotomessung: NICHT gebaut (29.11.2026, frueher Rueckfall Wolke/DOM1)."""
    TF = D.get("traufe_foto") or {}
    # 29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoss 8): eine Seite ohne gueltige Fotomessung bleibt NICHT mehr "wie Wolke/DOM1 sie liefern" - sie ist nicht gebaut
    # (Beleg rolle 'nicht_gebaut' + audit/nicht_gebaut.json); dach_aus_profil baut das Dach dann gar nicht.
    if not TF.get("gueltig") or TF.get("angenommen") is False or not P:
        return P, [], [GQ.nicht_bauen(f"Traufe {s_}", "keine gueltige Fotomessung der Traufe (traufe_foto fehlt/ungueltig)", seite="dach", versucht="dichte Wolke/DOM1", wo=f"Traufe Seite {s_}") for s_ in TRAUF_SEITEN] if P else []
    o = np.array(D["o"], float); d = np.array(D["d"], float); n = np.array(D["n"], float); wh = D["wand_halb"]
    gut = {}
    for s, E in (TF.get("seiten") or {}).items():
        if s not in TRAUF_SEITEN or not E.get("gueltig"): continue
        zu = E.get("z_unten") if E.get("z_unten") is not None else E.get("z_unten_bau", E["z_oben"] - 0.08); zw = E.get("z_wand_bau", E["z_wand"])   # z_wand_bau: ueber einem offenen Umgang
        if not (E["a_wand"] < E["a_aussen"] and zw <= zu <= E["z_oben"] and E["a_aussen"] - E["a_wand"] <= 2.5 and E["z_oben"] - zw <= 3.0): continue   # Gueltigkeits-Guard
        gut[s] = dict(E, _zu=zu, _zw=zw, _h=float(wh[0] if "d" in s else wh[1]))
    if not gut: return P, [], [GQ.nicht_bauen(f"Traufe {s_}", "Fotomessung ungueltig (Guard)", seite="dach", versucht="dichte Wolke/DOM1", wo=f"Traufe Seite {s_}") for s_ in TRAUF_SEITEN]
    P = [list(p) for p in P]
    for s, E in gut.items():                                                       # Dach nirgends weiter hinaus als die Traufkante dieser Seite
        i, sg = TRAUF_SEITEN[s]; ext = E["_h"] + E["a_aussen"]
        for p in P: p[i] = sg * min(sg * p[i], ext)
    zr = float(np.median([E["z_oben"] for E in gut.values()]))
    def lage(z):                                                                   # Scheibe bei z (linear zwischen den Nachbarn, ausserhalb die Randscheibe)
        zs = [p[0] for p in P]
        if z <= zs[0]: return list(P[0][1:5])
        if z >= zs[-1]: return list(P[-1][1:5])
        k = next(k for k in range(1, len(P)) if zs[k] >= z); f = (z - zs[k - 1]) / max(zs[k] - zs[k - 1], 1e-9)
        return [P[k - 1][j] + f * (P[k][j] - P[k - 1][j]) for j in range(1, 5)]
    ring = [round(zr, 3)] + lage(zr) + [0, "traufe_foto"]
    for s, E in gut.items(): i, sg = TRAUF_SEITEN[s]; ring[i] = sg * (E["_h"] + E["a_aussen"])
    P = sorted([p for p in P if abs(p[0] - zr) > 0.05] + [ring], key=lambda p: p[0])
    kaesten = []; bel = []
    for s, E in gut.items():
        e = {"-d": -d, "+d": d, "-n": -n, "+n": n}[s]; t = n if "d" in s else d
        s0, s1 = (ring[3], ring[4]) if "d" in s else (ring[1], ring[2])
        # 29.11.2026 (Kette 1128i/Probe Dach): Kasten-Oberkante = Hoehe des Traufrings zr (waagrechte Traufe, ANNAHME im Block), nicht z_oben DIESER Seite - sonst
        # steht der Kasten bis 0,3 m ueber/unter dem Dachrand (Doppelkante/Stufe am Foto: +d 38,16 gegen Ring 37,86). Stirn-Unterkante bleibt je Seite gemessen.
        zu_ = min(E["_zu"], zr - 0.08); zw_ = min(E["_zw"], zu_)
        h = E["_h"]; kaesten.append(traufkasten(o, e, t, h + E["a_wand"] - einbinden, h + E["a_wand"], zw_, h + E["a_aussen"], zu_, zr, s0, s1))
        st = (f"Stirn {E['z_oben'] - E['z_unten']:.2f} m (Unterkante z {E['z_unten']:.2f} gemessen)" if E.get("z_unten") is not None
              else (E.get("unterkante_quelle") or "ANNAHME: Stirn-Unterkante in den Fotos nicht aufgeloest -> Untersicht als Ebene Wandanschluss -> Aussenkante") + f" (Untersicht {E.get('untersicht_grad')} Grad, Stirn {E['z_oben'] - E['_zu']:.2f} m)")
        if E.get("umgang_z1") is not None: st += f"; offener Umgang darunter (Raehm z {E['umgang_z1']:.2f}): Kasten erst ab z {E['_zw']:.2f}, Laufgang bleibt offen"
        bel.append(dict(seite="dach", element=f"Traufkasten {s} aus Fotos: Ueberstand {E['ueberstand']:.2f} m vor dem Wandanschluss, Aussenkante z {E['z_oben']:.2f} m, Wandanschluss z {E['z_wand']:.2f} m",
                        quelle=f"tools/traufe_aus_fotos.py: Kanten-Sweep waagrechter Traufkanten in {E.get('fotos')} kalibrierten Fotos (Hoehenwinkel {E.get('el_bereich')}), in beiden Fotohaelften bestaetigt; bauteile.traufkasten",
                        ueberstand=E["ueberstand"], a_wand=E["a_wand"], a_aussen=E["a_aussen"], z_wand=E["z_wand"], z_oben=E["z_oben"], z_unten=E.get("z_unten"),
                        gestalt_quelle=GQ.messung("traufe_aus_fotos", n_fotos=E.get("fotos") if isinstance(E.get("fotos"), int) else len(E.get("fotos") or []), seite=s),
                        hinweis=st + f"; Wandanschluss {E['a_wand']:+.2f} m gegen die Profilwand (wand_halb) - die Modellwand darunter wird hier nicht verschoben"))
    rest = [s for s in TRAUF_SEITEN if s not in gut]
    for s in rest: bel.append(GQ.nicht_bauen(f"Traufe {s}", "keine gueltige Fotomessung: " + str(((TF.get('seiten') or {}).get(s) or {}).get('grund') or 'nicht gemessen'),
                                             seite="dach", versucht="dichte Wolke/DOM1 (bis 29.11. Rueckfall)", wo=f"Traufe Seite {s}"))
    return P, kaesten, bel


def spitze_stumpf(A, p_letzt, z_spitze, n=16):
    """Spitze eines Aufsatzes DRUCKBAR (30.11.2026, Blindpruefer Befund 17: Zwiebelspitze 0,4 mm): statt Kegel auf einen Punkt ein Stumpf mit Kopfradius
    MINMM/2 x SCALE (0,4 mm Radius = 0,8 mm Durchmesser im Druck) auf der Mantellinie letzter Ring -> Spitze; Hoehe der Spitze bleibt (Fotomass).
    p_letzt = letzter Profilpunkt (z, r, ... [6] = Halbbreite bei eckig). -> Punktliste fuer hull_points."""
    r_top = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0 / 2.0
    z0 = float(p_letzt[0]); r0 = float(p_letzt[6] if len(p_letzt) > 6 else p_letzt[1])
    z_t = z_spitze - (z_spitze - z0) * min(r_top / max(r0, 1e-9), 1.0)
    return [[A[0] + r_top * math.cos(w), A[1] + r_top * math.sin(w), z_t if r0 > r_top else z_spitze] for w in np.linspace(0, 2 * math.pi, n, endpoint=False)] + \
           ([[A[0] + r_top * math.cos(w), A[1] + r_top * math.sin(w), z_spitze] for w in np.linspace(0, 2 * math.pi, n, endpoint=False)] if r0 <= r_top else [])


def spitze_ab(SF):
    """Ab welcher Hoehe die Foto-Silhouette (dach_profil.json 'spitze_foto', tools/spitze_aus_umriss.py) das Wolkendach ersetzt: Beginn des Laternenhalses (erste Fotohoehe,
    deren Halbbreite hoechstens 10 % ueber dem Hals liegt - darunter misst die Wolke die Dachflaeche gut und der Querschnitt ist ein Rechteck), ohne Hals das Wolkenende.
    None = kein gueltiger Fotoblock (Generator baut nur das Wolkendach)."""
    if not SF.get("gueltig") or not SF.get("profil") or SF.get("angenommen") is False: return None
    if SF.get("hals_halb"):
        z = next((p[0] for p in SF["profil"] if p[1] <= 1.1 * SF["hals_halb"]), None)
        if z is not None: return float(z)
    z = next((p[0] for p in SF["profil"] if p[0] >= float(SF.get("wolke_ende_z", 1e9)) - 1e-6), None)
    return None if z is None else float(z)


def _ring_n(achse, n, phase_grad, r, z):
    """Ecken eines regelmaessigen n-Ecks (Umkreis r, Ecke 0 bei Weltwinkel phase_grad) in Hoehe z."""
    return [[achse[0] + r * math.cos(math.radians(phase_grad + k * 360.0 / n)), achse[1] + r * math.sin(math.radians(phase_grad + k * 360.0 / n)), z] for k in range(n)]


def laterne(achse, n, phase_grad, r_pfosten, b_pfosten, z_fuss, z_pfosten_oben, krempe, haube, knauf=None, nadel=None, n_haube=None, phase_haube=None,
            massstab=87.0, min_mm=0.8, deck=None, glocke=None):
    """OFFENE n-ECK-LATERNE (Dachreiter) mit Pfosten, Krempe, Haube, Knauf, Nadel (GENERISCH, 22.11.2026; Masse aus tools/laterne_aus_fotos.py, kein Musterteil).
    achse (x, y); n Pfosten an den Ecken eines regelmaessigen n-Ecks (Umkreis r_pfosten der Pfostenmitten, Ecke 0 bei phase_grad), Querschnitt b_pfosten x b_pfosten,
    von z_fuss bis z_pfosten_oben (Pfosten reichen 0,3 m unter z_fuss ins Dach).
    deck: Dicke des Rahmens auf den Pfosten (Standard = b_pfosten), Umkreis r_pfosten + b_pfosten.
    krempe: dict(z_kante, r_kante, dicke[, form]) - Schuerze vom Rahmen zur Kante (Vorlauf-Form, Standard) bzw. form 'flach' = Platte auf der Kantenhoehe (nur mit
            Beleg; 17.12.2026 Bestenliste: flach ROT), n-Eck wie die Pfosten, Oberseite bis zum Haubenfuss.
    glocke: Block laterne_foto.glocke (gueltig, profil [[z, r, n]], z_unten, z_oben) - Innenkoerper zwischen den Pfosten, None = keiner.
    haube: Liste (z, r_umkreis) aufsteigend (Haubenfuss .. Hals) - n_haube-Eck (Standard n) mit phase_haube (Standard phase_grad), Huellen je Ringpaar (geschweift/Zwiebel).
    knauf: (z_mitte, r) Kugel bzw. (z_mitte, r, c) Drehellipsoid (waagrecht r, senkrecht c; 06.12.2026 AF-SPITZE: Linsenknauf); nadel: (z_oben, r) Stange vom Knauf bis z_oben.
    DRUCKBAR (H0 1:massstab): Mindestmass min_mm -> d_min = min_mm * massstab / 1000 m (0,8 mm -> 7 cm). Pfosten schmaler als d_min: geschlossener n-Eck-Koerper
    (Umkreis r_pfosten + b/2) mit flachen Nischen zwischen den Pfosten (Andeutung, ANNAHME im Beleg). Nadel/Hals duenner als d_min werden auf d_min verdickt (ANNAHME).
    -> (Manifold, Liste Hinweise)."""
    d_min = min_mm * massstab / 1000.0; hin = []; teile = []; A = [float(achse[0]), float(achse[1])]
    nh = int(n_haube or n); ph_h = float(phase_grad if phase_haube is None else phase_haube); deck = float(deck if deck is not None else b_pfosten)
    z_u = z_fuss - 0.3; r_aussen = r_pfosten + b_pfosten / 2
    if b_pfosten >= d_min:
        for k in range(n):
            w = math.radians(phase_grad + k * 360.0 / n); c = (A[0] + r_pfosten * math.cos(w), A[1] + r_pfosten * math.sin(w)); h = b_pfosten / 2
            e = (math.cos(w), math.sin(w)); t = (-e[1], e[0])                                       # Pfosten radial ausgerichtet (Seite zur Achse)
            teile.append(M.hull_points([[c[0] + su * h * e[0] + sv * h * t[0], c[1] + su * h * e[1] + sv * h * t[1], z] for su in (-1, 1) for sv in (-1, 1) for z in (z_u, z_pfosten_oben)]))
        hin.append(f"{n} Pfosten {b_pfosten:.2f} m ({b_pfosten * 1000 / massstab:.1f} mm bei 1:{massstab:g}) offen")
    else:
        k_ = M.hull_points(_ring_n(A, n, phase_grad, r_aussen, z_u) + _ring_n(A, n, phase_grad, r_aussen, z_pfosten_oben)); t_ = min(0.5 * d_min, 0.3 * r_pfosten)
        for k in range(n):                                                                           # Nische je Seite zwischen zwei Pfosten (Andeutung der Oeffnung)
            w0 = math.radians(phase_grad + k * 360.0 / n); w1 = math.radians(phase_grad + (k + 1) * 360.0 / n); zb = (z_fuss + 0.15, z_pfosten_oben - 0.1)
            p0 = np.array([math.cos(w0), math.sin(w0)]) * r_aussen; p1 = np.array([math.cos(w1), math.sin(w1)]) * r_aussen; m_ = (p0 + p1) / 2; nm = m_ / max(np.linalg.norm(m_), 1e-9)
            q0 = p0 + (p1 - p0) * (b_pfosten + d_min) / max(np.linalg.norm(p1 - p0), 1e-9) * 0.5; q1 = p1 - (p1 - p0) * (b_pfosten + d_min) / max(np.linalg.norm(p1 - p0), 1e-9) * 0.5
            if np.dot(q1 - q0, p1 - p0) <= 0 or zb[1] <= zb[0]: continue
            pts = [[A[0] + q[0] + s * nm[0], A[1] + q[1] + s * nm[1], z] for q in (q0, q1) for s in (-t_, 0.3) for z in zb]
            k_ = k_ - M.hull_points(pts)
        teile.append(k_); hin.append(f"ANNAHME: Pfosten {b_pfosten:.2f} m unter dem Druckmindestmass {d_min:.3f} m -> geschlossener {n}-Eck-Koerper mit Nischen {t_:.3f} m (Andeutung der offenen Laterne)")
    zr0 = z_pfosten_oben; zk, rk, dk = float(krempe["z_kante"]), float(krempe["r_kante"]), float(krempe.get("dicke") or d_min)
    # 17.12.2026 P-W ("Teller unter der Zwiebel falsch herum"): Krempe als Platte auf der Kantenhoehe (flache Untersicht, Rahmen bis zur Untersicht) GEGEN die
    # Vorlauf-Form (Schuerze Rahmen -> Kante). Beide nie gemessen (Neigung aus Silhouetten nicht bestimmbar, drehprofil_punkte Kopf). Gepaart im Bestenliste-Tor
    # (Vorlauf kurz_20261217_004231, nur Laterne getauscht, /media/oem/rcdaten/tmp/laterne_bautor_1217): flach = ROT z 48,6 (62 Fotos schlechter / 33 besser,
    # 40,7 m Kante), Schuerze + dichtes Profil = 0 ROT. Darum Standard = Vorlauf-Form; 'flach' nur, wenn ein Messblock es belegt (krempe['form'] == 'flach').
    # OFFEN: Neigung von Ober-/Untersicht (Fleck + Fotoauftrag).
    hz0, hr0 = haube[0]
    if krempe.get("form") == "flach":
        zr1 = max(zr0 + deck, zk + 0.01)
        teile.append(M.hull_points(_ring_n(A, n, phase_grad, r_aussen, zr0 - 0.01) + _ring_n(A, n, phase_grad, r_aussen, zr1)))        # Rahmen bis zur Untersicht
        teile.append(M.hull_points(_ring_n(A, n, phase_grad, rk, zk) + _ring_n(A, n, phase_grad, rk, zk + dk)
                                   + _ring_n(A, nh, ph_h, max(hr0, d_min / 2), max(hz0, zk + dk) - 0.005)))   # 5 mm unter dem Haubenfuss: Haube greift hinein
    else:
        zr1 = zr0 + deck
        teile.append(M.hull_points(_ring_n(A, n, phase_grad, r_aussen, zr0 - 0.01) + _ring_n(A, n, phase_grad, r_aussen, zr1)))        # Rahmen auf den Pfosten
        teile.append(M.hull_points(_ring_n(A, n, phase_grad, r_aussen, zr1 - 0.01) + _ring_n(A, n, phase_grad, rk, zk) + _ring_n(A, n, phase_grad, rk, zk + dk)
                                   + _ring_n(A, nh, ph_h, max(hr0, d_min / 2), max(hz0, zk + dk) - 0.005)))   # Schuerze Rahmen -> Kante (Vorlauf-Form), Haube greift hinein
    if glocke:
        # 17.12.2026 P-W: INNENKOERPER (Glocke) aus laterne_aus_fotos.glocke_aus_fotos (Drehprofil je 5 cm, Mehrheit der Fotos), haengt an einem Joch r_druck(d_min, 16)
        # bis unter den Rahmen (ANNAHME Aufhaengung: im Foto nicht aufgeloest; druckbar verbunden, keine Insel)
        gp = [(float(p[0]), max(float(p[1]), d_min / 2)) for p in glocke["profil"]]        # [z, r, n_fotos]
        z_u, z_o = float(glocke["z_unten"]), float(glocke["z_oben"])
        pr_g = [(z_u, gp[0][1])] + gp + [(z_o, gp[-1][1])]
        teile.append(drehprofil_koerper(A, pr_g, N_RUND)); rj = r_druck(d_min, 16)
        if zr0 > z_o: teile.append(M.cylinder(zr0 - z_o + 0.02, rj, rj, 16).translate((A[0], A[1], z_o - 0.01)))
        hin.append(f"Glocke z {z_u:.2f}..{z_o:.2f} r max {max(r for _, r in gp):.2f} ({glocke.get('n_fotos')} Fotos), ANNAHME Joch r {rj:.3f} bis zum Rahmen")
    # 30.11.2026 (Blindpruefung Befund 17, Kerben im Zwiebelbauch): Haube als EIN Drehkoerper (drehprofil_koerper) statt Huellen je Ringpaar - die Ringpaar-Huellen
    # ueberlappten 1e-4 m und liessen an jeder Profilhoehe waagrechte Mikro-Stufen stehen (im Endmodell Kerben). Mindestmass am gebauten n-Eck (r_druck).
    rh_min = r_druck(d_min, nh)
    hb = [(float(z), max(float(r), rh_min)) for z, r in haube]
    if any(r < rh_min for _, r in haube): hin.append(f"ANNAHME: Haubenhals unter {rh_min:.3f} m Radius auf das Druckmindestmass verdickt")
    pr = [(hb[0][0] - 0.01, 0.98 * hb[0][1])] + hb                                                    # 1 cm in die Krempe eingebunden (keine beruehrenden Ringe)
    z_ob = hb[-1][0]; kn_ = None
    if knauf:
        zk_, rk_ = float(knauf[0]), max(float(knauf[1]), r_druck(d_min, 32))
        ck_ = max(float(knauf[2]), d_min / 2) if len(knauf) > 2 and knauf[2] else rk_      # senkrechte Halbachse (Linse < r < Ei), mind. halbes Druckmindestmass
        if zk_ > z_ob + 1e-3: pr.append((zk_, hb[-1][1]))                                       # Hals bis zur Knaufmitte im selben Profil (sonst Zylinder tangential an der Haube)
        kn_ = M.sphere(rk_, 32).scale((1.0, 1.0, ck_ / rk_)).translate((A[0], A[1], zk_)); z_ob = max(z_ob, zk_ + ck_ * 0.8)
        if abs(ck_ - rk_) > 1e-6: hin.append(f"Knauf Drehellipsoid r {rk_:.3f} m, Hoehe {2 * ck_:.3f} m (Fotosynthese)")
    teile.append(drehprofil_koerper(A, pr, nh, ph_h))
    if kn_ is not None: teile.append(kn_)
    if nadel:
        # 30.11.2026 (Befund 17: Spitze 0,4-0,5 mm): Nadel war Kegelstumpf r -> 0,6 r mit r = d_min/2 -> oben 0,48 mm. Jetzt ist der GEBAUTE Querschnitt
        # (16-Eck, schmalste Richtung) an jeder Hoehe >= d_min; dicker gemessene Nadeln verjuengen sich hoechstens bis auf dieses Mass.
        zn, rn = float(nadel[0]), float(nadel[1]); rn_min = r_druck(d_min, 16)
        if rn < rn_min: hin.append(f"ANNAHME: Nadel r {rn:.3f} m auf {rn_min:.3f} m verdickt (druckbar, {min_mm:g} mm am 16-Eck)")
        if zn > z_ob: teile.append(M.cylinder(zn - z_ob + 0.02, max(rn, rn_min), max(0.6 * rn, rn_min), 16).translate((A[0], A[1], z_ob - 0.02)))
    return M.batch_boolean(teile, OpType.Add), hin


def r_druck(d_min, n):
    """Umkreisradius eines regelmaessigen n-Ecks, dessen SCHMALSTE Breite (2 r cos(pi/n), Flachseite zu Flachseite bzw. Flachseite zu Ecke) d_min ist."""
    n = int(n); return d_min / 2.0 / (math.cos(math.pi / n) if n % 2 == 0 else (1 + math.cos(math.pi / n)) / 2)


def drehprofil_koerper(achse, profil, n, phase_grad=0.0):
    """EIN DREHKOERPER aus dem Profil [(z, r_umkreis), ...] (z aufsteigend) als regelmaessiges n-Eck (Ecke 0 bei phase_grad) um achse (x, y), unten/oben
    mit waagrechtem Deckel geschlossen (30.11.2026; ersetzt Huellen je Ringpaar - die liessen an jeder Profilhoehe Mikro-Stufen stehen).
    Generisch fuer Haube, Zwiebel, Knauf, Tuermchenkopf: Profil aus Fotosilhouetten (drehprofil_punkte), Querschnitt rund (n 48) oder n-Eck aus dem Fotobeleg."""
    pr = [(float(z), max(float(r), 0.0)) for z, r in profil]
    pr = [p for i, p in enumerate(pr) if i == 0 or p[0] > pr[i - 1][0] + 1e-6]           # z streng steigend
    if len(pr) < 2: raise ValueError("drehprofil_koerper: Profil braucht >= 2 Hoehen")
    poly = [(0.0, pr[0][0])] + [(r, z) for z, r in pr] + [(0.0, pr[-1][0])]
    k = M.revolve(CrossSection([poly]), int(n))                                            # manifold3d: Ecke 0 bei 180 Grad
    return k.rotate((0.0, 0.0, float(phase_grad) - 180.0)).translate((float(achse[0]), float(achse[1]), 0.0))


def schaft_aus_profil(achse, P, z_oben, n, z_unten=0.0):
    """SCHAFT eines Rundkoerpers/Stabs aus dem gemessenen Drehprofil P = [[z, r, ...], ...] (z steigend) als EIN Drehkoerper (09.12.2026, TOR72 Treppenturm):
    unter der ersten Profilhoehe bis z_unten mit deren Radius, zwischen den Hoehen linear (wie die frueheren Kegelstuempfe), ueber der letzten bis z_oben mit deren Radius.
    Ersetzt den Stapel M.cylinder(z1 - z0 + 0.005, r0, r1) je Hoehenpaar: die 5-mm-Ueberlappung liess an jeder Hoehe mit Radiuswechsel eine waagrechte Mikrostufe
    (90-Grad-Knick) stehen = erfundene Ringkante im glatten Putz. Gleiche Profilpunkte, also gleiche Gestalt (Quelle bleibt das Profil des Aufrufers)."""
    pr = [(float(z_unten), float(P[0][1]))] + [(float(p[0]), float(p[1])) for p in P] + [(float(z_oben), float(P[-1][1]))]
    return drehprofil_koerper(achse, pr, n)


N_RUND = 48             # Haube 'rund': 48-Eck (Sehne 3 mm bei r 1,1 m in H0 << Druckaufloesung)


LATERNE_SITZ_TOL = 0.05      # Laterne/Aufsatz darf hoechstens 5 cm ueber der Dachflaeche stehen (Auftrag 28.11.2026; < Druckmindestmass 0,8 mm x 87 = 7 cm: kleiner ist im Druck kein Spalt)


def _rand_abstand(ring, p):
    """Vorzeichenbehafteter waagrechter Abstand des Punkts p zum Rand des konvexen Rings (Ecken (k, >=2)): > 0 innen, < 0 aussen; ein Punkt-Ring = -Abstand zum Punkt."""
    q = np.asarray(ring, float)[:, :2]; p = np.asarray(p, float)[:2]
    if len(q) < 3: return -float(np.linalg.norm(p - q.mean(0)))
    c = q.mean(0); q = q[np.argsort(np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0]))]; ds = []
    for a, b in zip(q, np.roll(q, -1, 0)):
        e = b - a; L = np.linalg.norm(e)
        if L < 1e-9: continue
        nrm = np.array([e[1], -e[0]]) / L; nrm = nrm if np.dot(c - a, nrm) > 0 else -nrm; ds.append(float(np.dot(p - a, nrm)))
    return min(ds) if ds else -float(np.linalg.norm(p - c))


def dachhoehe_an(ringe, p):
    """Hoehe der Dachflaeche (Folge konvexer Ringe von der Traufe aufwaerts, letzter Ring darf ein Punkt = Spitze sein) ueber dem Grundrisspunkt p:
    zwischen dem obersten Ring, der p noch enthaelt, und dem naechsten linear im Randabstand. None, wenn p ausserhalb des untersten Rings."""
    R = [np.atleast_2d(np.asarray(r, float)) for r in ringe]; d = [_rand_abstand(r, p) for r in R]; z = [float(r[:, 2].mean()) for r in R]
    if d[0] < 0: return None
    for k in range(len(R) - 1):
        if d[k] >= 0 and d[k + 1] < 0: return z[k] + (z[k + 1] - z[k]) * d[k] / (d[k] - d[k + 1])
    return z[-1]


def dach_spitze(ringe, z_max):
    """DACHKOPF unter einer offenen Laterne (28.11.2026, Nutzer: Laterne schwebt ueber abgestumpftem Dach; Fotos laterne_foto.jpg: die Dachflaeche laeuft zwischen den Pfosten
    weiter bis zur Achse): oberste gemessene Dachflaeche je Seite mit ihrer Neigung bis zur Achse verlaengert, niedrigste Seite gilt, hoechstens z_max (Pfosten-Oberkante).
    -> ([x, y, z] Spitze | None, Hinweis)."""
    if len(ringe) < 2: return None, "keine Spitze (weniger als 2 Ringe)"
    b = np.asarray(ringe[-1], float); c = b[:, :2].mean(0); zb = float(b[:, 2].mean()); db = _rand_abstand(b, c)   # Randabstand der Achse (kuerzeste Seite) = waagrechter Weg bis zur Achse
    a = next((np.asarray(r, float) for r in ringe[-2::-1] if _rand_abstand(r, c) > db + 1e-3), np.asarray(ringe[-2], float))   # Wolkenscheiben: senkrechte Platte oben ueberspringen
    za = float(a[:, 2].mean()); da = _rand_abstand(a, c)
    if zb <= za or da <= db or db <= 0: return None, "keine Spitze (oberste Flaeche ohne Neigung)"
    z = zb + db * (zb - za) / (da - db)
    z_ = min(z, float(z_max)); return [float(c[0]), float(c[1]), z_], (f"ANNAHME Dachkopf: oberste Dachflaeche bis zur Achse verlaengert, Spitze z {z_:.2f}"
                                                                     + (f" (gekappt an der Pfosten-Oberkante, frei {z:.2f})" if z_ < z else "") + " - Fotos: Dach laeuft zwischen den Pfosten weiter")


def laterne_sitz(ringe, lp):
    """KOPPLUNG Laterne <-> Dach (28.11.2026): Fussecken jedes Pfostens auf der Dachflaeche (dachhoehe_an). -> (z_fuss neu, Luecke alt in m, Hinweis | ROT-Grund).
    z_fuss neu = niedrigste Dachhoehe unter den Pfostenecken + 0,25 (Pfosten reichen 0,3 m unter z_fuss -> 5 cm eingebunden). Pfostenecke ausserhalb des Dachs = ROT."""
    A = lp["achse"]; h = lp["b_pfosten"] / 2; zs = []
    for k in range(int(lp["n"])):
        w = math.radians(lp["phase_grad"] + k * 360.0 / lp["n"]); e = np.array([math.cos(w), math.sin(w)]); t = np.array([-e[1], e[0]]); c = np.array(A, float) + lp["r_pfosten"] * e
        for su in (-1, 1):
            for sv in (-1, 1): zs.append(dachhoehe_an(ringe, c + su * h * e + sv * h * t))
    if any(z is None for z in zs): return None, None, "ROT: Laternenpfosten stehen ueber den Dachrand hinaus (keine Dachflaeche darunter)"
    z_dach = min(zs); luecke = max(0.0, (lp["z_fuss"] - 0.3) - z_dach)
    return z_dach + 0.25, luecke, f"Laternenfuss auf der Dachflaeche: Pfostenecken z {z_dach:.2f}..{max(zs):.2f} (Messung z_fuss {lp['z_fuss']:.2f} -> Luecke ohne Kopplung {luecke:.2f} m)"


def _glocke_bauen(LF):
    """17.12.2026 P-W Rueckschritt (Bestenliste z 47,89, kurz_20261217_021934): Glocke + Joch nur mit bestandenem Bau-Tor (laterne_aus_fotos.glocke_bau_tor:
    gemessen UND gepaart mit/ohne je Foto belegt, tools/bau_tor.py) - 'Mehrheit/MAD' bei uneinigen Fotos baute ein Phantom."""
    g = (LF or {}).get("glocke") or {}
    return g if g.get("gueltig") and (g.get("bau_tor") or {}).get("bauen") else None      # ohne Bau-Tor-Urteil = nicht belegt -> nicht bauen


def laterne_aus_block(LF, SF=None, massstab=87.0):
    """Block 'laterne_foto' (tools/laterne_aus_fotos.py) -> Parameter fuer laterne(); None, wenn ungueltig/abgelehnt. Haube: eigene Eckenzahl nur wenn eindeutig,
    sonst die der Pfosten (ANNAHME im Beleg). Radien = Silhouetten-Halbbreite / Silhouettenfaktor des Vielecks. Nadel: eigene Messung, sonst spitze_foto.spitze_z."""
    if not LF or not LF.get("gueltig") or LF.get("angenommen") is False: return None
    Pf, Z, H = LF["pfosten"], LF["zonen"], LF.get("haube") or {}
    # 29.11.2026 V3-REZEPT (Plan PLAN_HANDMODELL_IN_KETTE.md UMSETZUNG): Profilpunkte aus guten Fotos (tools/drehprofil_punkte.py: Krempe, Haubenfuss, Bauch, Hals,
    # Knauf, Spitze je Foto, Mehrheit/MAD; Hals/Krempe/Schweifung durch Synthese mit der Fotoperspektive) gehen vor Huelle/Median-Profil. Pfosten bleiben aus der Pfostenmessung.
    PP = LF.get("profil_punkte") or {}
    if PP.get("gueltig") and PP.get("profil") and os.environ.get("LATERNE_OHNE_PUNKTE") != "1":
        p_ = PP["punkte"]; Qh = PP.get("querschnitt_haube") or {}; Qk = PP.get("querschnitt_krempe") or {}
        rund_ = Qh.get("art") != "n-eck"; d_min = 0.8 * massstab / 1000.0
        hb = [(float(z), float(r)) for z, r in PP["profil"]]
        zr1 = float(Z["z_pfosten_oben"]) + float(Pf["breite"])                                   # Rahmen auf den Pfosten (laterne: deck = b_pfosten)
        zk = max(float(p_["krempe"]["z"]), zr1 + 0.02)
        hq = (f"Haube aus Profilpunkten (V3-Rezept, tools/drehprofil_punkte.py): Krempe z {p_['krempe']['z']:.2f} R {p_['krempe']['r']:.2f} ({p_['krempe']['n']} Fotos), "
              f"Bauch z {p_['bauch']['z']:.2f} r {p_['bauch']['r']:.2f} ({p_['bauch']['n']} Fotos, MAD {p_['bauch']['mad']}), Hals z {p_['hals']['z']:.2f} r {p_['hals']['r']:.2f} ({p_['hals']['n']} Fotos), "
              f"Spitze z {p_['spitze']['z']:.2f} ({p_['spitze']['n']} Fotos); Querschnitt Haube {'rund ' + str(N_RUND) + '-Eck' if rund_ else str(Qh.get('n')) + '-Eck'}"
              + (f" (Breitenstreuung rund {Qh.get('streu_rund')}, bestes n-Eck {Qh.get('streu_eck')})" if Qh.get("streu_rund") is not None else ""))
        kn = p_.get("knauf")
        return dict(achse=LF["achse"], n=int(Pf["n"]), phase_grad=float(Pf["phase"]), r_pfosten=float(Pf["R"]), b_pfosten=float(Pf["breite"]), z_fuss=float(Z.get("z_pfosten_unten", LF["z_fuss"])),
                    z_pfosten_oben=float(Z["z_pfosten_oben"]), krempe=dict(z_kante=zk, r_kante=float(p_["krempe"]["r"]), dicke=max(float(PP.get("krempe_dicke") or d_min), d_min),
                                                                           **({"form": PP["krempe_form"]} if PP.get("krempe_form") else {})),   # P1-L: gebaut wie gemessen
                    haube=hb, knauf=((float(kn["z"]), float(kn["r"])) + ((float(kn["c"]),) if kn.get("c") else ())) if kn else None, nadel=(float(p_["spitze"]["z"]), 0.03),
                    n_haube=N_RUND if rund_ else int(Qh["n"]), phase_haube=0.0 if rund_ else float(Qh.get("phase") or 0.0), massstab=massstab,
                    glocke=_glocke_bauen(LF)), hq
    if H.get("eindeutig"): nh, phh, fh, hq = int(H["n"]), float(H["phase"]), float(H.get("silh_faktor") or 1.0), f"Haube {H['n']}-Eck aus Facettenstufen (Abstand {H.get('abstand')})"
    else: nh, phh, fh, hq = int(Pf["n"]), float(Pf["phase"]), float(Pf.get("silh_faktor") or 1.0), f"ANNAHME: Haube {Pf['n']}-Eck wie die Pfosten (Facettenprobe unentschieden: bestes {H.get('n')}-Eck, Abstand {H.get('abstand')})"
    fp = float(Pf.get("silh_faktor") or 1.0)
    hb = [(p[0], p[1] / fh) for p in LF["profil"] if Z["z_taille"] - 1e-6 <= p[0] <= Z["z_hals"] + 1e-6]
    # 23.11.2026 (Kette 1122r: Haube als Kasten statt Zwiebel): Haube als DREHKOERPER aus der Sehstrahl-Huelle (laterne_aus_fotos.haube_huelle: registrierte Farbsilhouetten,
    # Umkreis je Hoehe), Querschnitt rund/n-Eck nach Fotobeleg bzw. benannter ANNAHME (querschnitt_haube); ohne Huelle wie bisher Median-Halbbreite / Silhouettenfaktor.
    HH = LF.get("haube_huelle") or {}; Q = HH.get("querschnitt") or {}
    hh = [(float(p[0]), float(p[1])) for p in HH.get("profil") or [] if Z["z_taille"] - 1e-6 <= p[0] <= Z["z_hals"] + 1e-6]
    if Q.get("art") in ("rund", "n-eck") and len(hh) >= 3 and (Q["art"] == "rund" or Q.get("n")):
        hb = hh
        if Q["art"] == "rund": nh, phh, hq = N_RUND, 0.0, Q.get("annahme") or f"Haube rund ({Q.get('quelle')})"
        else: nh, phh, hq = int(Q["n"]), float(Q.get("phase") or 0.0), Q.get("annahme") or f"Haube {Q['n']}-Eck ({Q.get('quelle')})"
        hq += f"; Profil Sehstrahl-Huelle aus {len(HH.get('bindende_fotos') or [])} bindenden Fotos, Familie {HH.get('familie')}"
    if len(hb) < 3: return None
    nz = LF.get("nadel_z") or (SF or {}).get("spitze_z")
    return dict(achse=LF["achse"], n=int(Pf["n"]), phase_grad=float(Pf["phase"]), r_pfosten=float(Pf["R"]), b_pfosten=float(Pf["breite"]), z_fuss=float(Z.get("z_pfosten_unten", LF["z_fuss"])),
                z_pfosten_oben=float(Z["z_pfosten_oben"]), krempe=dict(z_kante=float(Z["z_krempe"]), r_kante=float(Z["r_krempe"]) / fp), haube=hb,
                knauf=(float(Z["z_knauf"]), float(Z["r_knauf"])) if Z.get("r_knauf", 0) > 1.05 * Z.get("r_hals", 0) else None,
                nadel=(float(nz), 0.03) if nz else None, n_haube=nh, phase_haube=phh, massstab=massstab), hq


ROEMISCH = ("I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")     # Turmuhren: IIII statt IV (am Foto gegengeprueft: uhren_wandbild.vektor_mass richtung)


def gegen_umriss_punkte(Zg, d_min):
    """UMRISS DES MINUTEN-GEGENARMS (17.12.2026 P-N, eigener Vergleich Foto/Modell Nord-Uhr: Endstueck am Gegenende fehlte, Stab konstanter Breite).
    Zg['gegen_profil'] = [[s, b], ...] aus uhren_wandbild.zeiger_ebenen_ergaenzen (Breite je 2,5-cm-Abschnitt, Median >= 3 Fotos); Ende = Zg['gegen_ende']
    (gesehene Enden) sonst Zg['gegen_r'] (Zeichenmasken). Jede Breite >= d_min (druckbar, 0,8 mm = 7 cm real); von der Nabe bis zum ersten Abschnitt die erste
    Breite, vom letzten gemessenen Abschnitt bis zum Ende die letzte (ANNAHME, ausgewiesen in klassen 'zeiger.gegen_umriss'). Kerbe am Ende nur, wenn
    Zg['gegen_kerbe'] >= d_min (sonst nicht druckbar). Rueckgabe Liste (s, t) eines geschlossenen Umrisses (s laengs, t quer) oder None (kein Profil)."""
    P = [(float(s), max(float(b), d_min)) for s, b in (Zg.get("gegen_profil") or [])]
    s_end = float(Zg.get("gegen_ende") or Zg.get("gegen_r") or 0.0)
    if len(P) < 3 or s_end <= P[0][0]: return None
    P = [p for p in P if p[0] < s_end]; b_end = P[-1][1]
    oben = [(0.0, 0.5 * P[0][1])] + [(s, 0.5 * b) for s, b in P] + [(s_end, 0.5 * b_end)]
    kerbe = float(Zg.get("gegen_kerbe") or 0.0); mitte = [(s_end - kerbe, 0.0)] if kerbe >= d_min and b_end >= 3 * d_min else []
    return oben + mitte + [(s, -t) for s, t in oben[::-1]]


def zifferblatt_vektor_flaeche(V, d_min=None, sehne=0.005, teil="alle"):
    """VEKTOR-BAUKASTEN eines Zifferblatts (29.11.2026, Nutzerentscheid 17:10: Baukasten erlaubt, wenn die Rueckprojektion ins Kantenmodell gut passt - Tor tools/uhr_variante.py).
    V = Masse aus tools/uhren_wandbild.vektor_mass (alles aus der Zeichenmaske der Fotos): richtung, ra/ri, band (Randwulstbreiten), ziffer (r0/r1, Strichbreite b,
    V/X-Breite wv, Abstand s), zeiger (Winkel Stunde/Minute im Ansichtsrahmen, Sonne mit Radius/Strahlen, Mond mit Mitte/Radius/Hoehlung, Pfeil, Schaft, Nabe).
    Baukasten (ANNAHME) ist nur die Glyphenform: I = senkrechter Strich, V = zwei Schraegstriche zur Fussmitte, X = zwei Diagonalen, Fuss zur Mitte, IIII statt IV;
    Mondsichel = Kreis minus Kreis 0,8 r um 0,45 r zur Hoehlung versetzt; Sonnenstrahlen Trapeze bis r_strahl.
    DRUCKBAR per Bau: jeder Strich/Abstand >= d_min (0,8 mm bei 1:87), am Ende morphologische Oeffnung mit 0,9 d_min (Spitzen/Haarstriche weg).
    Rueckgabe manifold3d CrossSection (m um die Scheibenmitte, x = +u, y = +z) - fuer relief_einsatz.koerper_uhr(G=...).
    teil (16.12.2026 P-N Zeigerebene): "alle" (bisher: Blatt + Zeiger in EINER Flaeche), "blatt" (Randwulste + Ziffern) oder "zeiger" (Nabe/Nabenstern, Sonne,
    Mond, Stundenschaft, Minutenzeiger mit Pfeil) - der Zeiger ist ein eigener Koerper VOR dem Blatt (koerper_uhr Gz=, Ebene aus uhren_wandbild.zeigerebene_aus_parallaxe).
    17.12.2026: "stunde" (Sonne, Mond, Stundenschaft + Nabenscheibe) und "minute" (Nabe/Nabenstern + Minutenzeiger mit Gegenarm und Pfeil) je eigene Platte
    (koerper_uhr platten=, Ebenen aus uhren_wandbild.zeiger_ebenen_ergaenzen); Breite je Arm aus V['zeiger'] stunde_b/_b_mond, minute_b/_b_gegen (>= d_min)."""
    from manifold3d import CrossSection as CS, JoinType
    d_min = float(d_min if d_min is not None else float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0)
    sg = float(V.get("richtung", 1)); ra, ri = float(V["ra"]), float(V["ri"]); B = V["band"]; Zf = V["ziffer"]; Zg = V["zeiger"]
    def poly(pts):
        p = np.array(pts, float); p[:, 0] *= sg
        if 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]) < 0: p = p[::-1]
        return CS([p.tolist()])
    def kreis(c, r): return CS.circle(float(r), max(48, int(np.ceil(np.pi / np.arccos(max(1 - sehne / max(r, sehne), -1.0)))))).translate((sg * float(c[0]), float(c[1])))
    def stab(p, q, b):
        p = np.array(p, float); q = np.array(q, float); d = q - p; d = d / max(np.linalg.norm(d), 1e-9); s = np.array([-d[1], d[0]]) * b / 2
        return poly([p + s, q + s, q - s, p - s])
    def ring(r0, r1): return kreis((0, 0), r1) - kreis((0, 0), max(r0, 0.01))
    vec = lambda w, r: np.array([np.sin(np.radians(w)), np.cos(np.radians(w))]) * r
    # Randwulste an den gemessenen Kreisen (Breite gemessen, mindestens d_min)
    G = ring(ra - max(float(B["rand_aussen"]), d_min), ra) + ring(ri - 0.5 * d_min, ri + max(float(B["rand_innen"]), 0.5 * d_min))
    # Ziffern
    bw = max(float(Zf["b"]), d_min); sp = max(float(Zf["s"]), d_min); wv = max(float(Zf["wv"]), 2 * bw + d_min); y0, y1 = float(Zf["r0"]), float(Zf["r1"])
    # 16.12.2026 P-N Teil 2 (Uhr f00: Luecke 0,053 < d_min 0,070 -> auf d_min geweitet, jede Ziffer um (k-1) x 1,7 cm breiter als im Foto, IIII-Striche bis 5 cm
    # neben den Fotostrichen): ist nur der Abstand zu klein, bleibt die gemessene TEILUNG (Strichmitten wie im Foto) und der Strich gibt den Rest ab
    # (b' = b + s - d_min, nur wenn b' >= d_min; sonst wie bisher beides auf d_min).
    if float(Zf["s"]) < d_min <= float(Zf["b"]) + float(Zf["s"]) - d_min: bw = float(Zf["b"]) + float(Zf["s"]) - d_min; sp = d_min; wv = max(float(Zf["wv"]), 2 * bw + d_min)
    for n_, txt in enumerate(ROEMISCH, 1):
        psi = np.radians(30.0 * n_); rh = np.array([np.sin(psi), np.cos(psi)]); th_ = np.array([np.cos(psi), -np.sin(psi)])
        P = lambda x, y: (x * th_ + y * rh).tolist()
        br = [bw if c == "I" else wv for c in txt]; x = -0.5 * (sum(br) + sp * (len(txt) - 1)); gl = None
        for c, w_ in zip(txt, br):
            x0, x1 = x, x + w_; xm = 0.5 * (x0 + x1); x = x1 + sp; e = bw
            if c == "I": t_ = stab(P(xm, y0), P(xm, y1), bw)
            elif c == "V": t_ = stab(P(x0 + bw / 2, y1 + e), P(xm, y0 - e), bw) + stab(P(x1 - bw / 2, y1 + e), P(xm, y0 - e), bw)
            else: t_ = stab(P(x0 + bw / 2, y1 + e), P(x1 - bw / 2, y0 - e), bw) + stab(P(x0 + bw / 2, y0 - e), P(x1 - bw / 2, y1 + e), bw)
            t_ = t_ ^ poly([P(x0, y0), P(x1, y0), P(x1, y1), P(x0, y1)]); gl = t_ if gl is None else gl + t_
        G = G + gl
    # Zeiger
    bs = max(float(Zg["schaft_b"]), d_min); hw = float(Zg["stunde_w"]); mw = float(Zg["minute_w"])
    G_blatt = G; G = kreis((0, 0), max(float(Zg["nabe_r"]), d_min))         # 16.12.2026: Zeiger als eigene Flaeche (teil="zeiger"), Blatt bleibt in G_blatt
    # 17.12.2026 P-N ZWEI ZEIGEREBENEN: Breite je Arm aus den Rohfotos (uhren_wandbild.zeiger_ebenen_ergaenzen: stunde_b/_b_mond, minute_b/_b_gegen), sonst bs.
    # Minutenplatte = Nabe/Nabenstern + Minutenzeiger (Nabe liegt in der Minutenebene: Quer-Parallaxe 0,01 m); Stundenplatte = Sonne, Mond, Stundenschaft + Nabenscheibe
    # (ANNAHME: Nabenscheibe r = nabe_r verbindet die Stundenplatte mit der Achse - Druckverbindung, im Foto vom Nabenstern verdeckt).
    jb_ = lambda k_: max(float(Zg[k_]), d_min) if Zg.get(k_) else None
    nn_ = int(Zg.get("nabe_strahlen") or 0); rn_ = float(Zg.get("nabe_r_strahl") or 0.0); ri_n = max(float(Zg["nabe_r"]), d_min)
    if nn_ >= 5 and rn_ > ri_n + d_min:                                    # 16.12.2026 P-N: Nabenstern (uhren_wandbild: Zackenzahl/Spitzenradius aus >= 3 Fotos), Zacken = Dreiecke ab der Nabe
        ph_ = float(Zg.get("nabe_phase") or 0.0)
        # 16.12.2026 P-N Teil 2: Zacke = Trapez mit der GEMESSENEN Spitzenbreite (uhren_wandbild.stern_polar 'spitze_b', Median der einigen Fotos; fehlt sie:
        # spitz). Die Druck-Oeffnung (0,45 d_min) kuerzt zu spitze Zacken - das ist die druckbare Teilmenge der Fotoform, keine Annahme.
        sb_ = max(0.0, float(Zg.get("nabe_spitze_b") or 0.0)); pk_ = []
        for j in range(nn_):
            a_ = ph_ + 360.0 * j / nn_; q_ = np.array([np.cos(np.radians(a_)), -np.sin(np.radians(a_))])
            pk_ += ([vec(a_, rn_) - 0.5 * sb_ * q_, vec(a_, rn_) + 0.5 * sb_ * q_] if sb_ > 1e-4 else [vec(a_, rn_)]) + [vec(a_ + 180.0 / nn_, ri_n)]
        G = G + poly(pk_)
    G_nabe = G                                                             # Nabe + Nabenstern (Minutenplatte)
    sonne = vec(hw, float(Zg["sonne_abstand"])); rs = max(float(Zg["sonne_r"]), d_min); G = G + kreis(sonne, rs)
    ns = int(Zg.get("sonne_strahlen") or 0); rst = float(Zg.get("sonne_r_strahl") or rs)
    if ns >= 6 and rst > rs + d_min and Zg.get("sonne_fuss_b") is not None:
        # 16.12.2026 P-N Teil 3 (Befund KET195 uhr_f00/f01: Foto = Scheibe mit Strahlenkranz, Modell = unregelmaessiger Stern): Strahl = Trapez von der
        # Scheibe (gemessene Fussbreite) zur Spitze (gemessene Spitzenbreite), Phase RELATIV ZUM STUNDENZEIGER (uhren_wandbild.sonne_ergaenzen, >= 3 Fotos
        # einig). Die Druck-Oeffnung (0,45 d_min) kuerzt die spitzen Strahlenenden - druckbare Teilmenge der Fotoform, ausgewiesen in uhren_wandbild.sonne_ergaenzen (klassen sonne.strahlen druck).
        # 17.12.2026 P-N (eigener Vergleich Foto/Modell Nord-Uhr: Strahlen im Modell halb so lang, stumpfe Stummel): die Druck-Oeffnung kuerzte jeden Strahl
        # um 0,065 m (Spitzenbreite 0,021 < 0,9 d_min). Jetzt druckbare Huelle mit kleinstem Kantenfehler: Breite = max(gemessenes Trapez, d_min) - bis zur
        # Breite d_min die Fotoform, danach ein d_min-Steg bis zur GEMESSENEN Spitze (Kantenfehler quer <= (d_min - Spitze) / 2 = 2,4 cm statt 6,5 cm Laenge),
        # wie Zeigerarme (>= d_min). Druckmerkmal: kein Strahlteil schmaler als d_min (0,8 mm = 7 cm real).
        fb0 = float(Zg["sonne_fuss_b"]); sb0 = max(float(Zg.get("sonne_spitze_b") or 0.0), 0.0); ph0 = hw + float(Zg.get("sonne_phase") or 0.0); r0 = 0.9 * rs
        r_d = r0 + (rst - r0) * min(1.0, max(0.0, (fb0 - d_min) / (fb0 - sb0))) if fb0 > d_min > sb0 else (rst if sb0 >= d_min else r0)
        def breite(r_): return max(fb0 + (sb0 - fb0) * (r_ - r0) / max(rst - r0, 1e-9), d_min)
        stuetz = sorted({r0, r_d, rst})
        for k in range(ns):
            a = np.radians(ph0 + 360.0 * k / ns); u_ = np.array([np.sin(a), np.cos(a)]); v_ = np.array([u_[1], -u_[0]])
            G = G + poly([sonne + r_ * u_ + 0.5 * breite(r_) * v_ for r_ in stuetz] + [sonne + r_ * u_ - 0.5 * breite(r_) * v_ for r_ in stuetz[::-1]])
    elif ns >= 6 and rst > rs + d_min:
        for k in range(ns):
            a = 2 * np.pi * k / ns; u_ = np.array([np.sin(a), np.cos(a)]); v_ = np.array([u_[1], -u_[0]]); bb = max(0.6 * np.pi * rs / ns, d_min)
            G = G + poly([sonne + 0.85 * rs * u_ + bb * v_, sonne + rst * u_ + 0.5 * d_min * v_, sonne + rst * u_ - 0.5 * d_min * v_, sonne + 0.85 * rs * u_ - bb * v_])
    M_ = Zg.get("mond"); start = np.zeros(2)
    if M_:
        c = np.array([float(M_["x"]), float(M_["y"])]); R = max(float(M_["r"]), 2 * d_min); zu = -c / max(np.linalg.norm(c), 1e-9)
        if M_.get("hoehlung") == "aussen": zu = -zu
        G = G + (kreis(c, R) - kreis(c + 0.45 * R * zu, 0.8 * R)); start = c - 0.6 * R * zu            # Schaft endet im Ruecken der Sichel
    G_arme = (stab(start, np.zeros(2), jb_("stunde_b_mond") or bs) + stab(np.zeros(2), sonne, jb_("stunde_b") or bs)) if (jb_("stunde_b") or jb_("stunde_b_mond")) else stab(start, sonne, bs)
    G = G + G_arme
    G_stunde = (G - G_nabe) + G_arme + kreis((0, 0), max(float(Zg["nabe_r"]), d_min)); G_min = G_nabe          # Arme durchgehend bis zur Nabenscheibe (Stern liegt davor)
    r_m = float(Zg["minute_r"]); pl = float(Zg.get("pfeil_l") or 0.0); pb = float(Zg.get("pfeil_b") or 0.0); bm_ = jb_("minute_b") or bs
    basis_ = r_m - pl if pl > d_min and pb > 2 * bm_ else r_m
    if jb_("minute_b") or jb_("minute_b_gegen"):
        Gm_ = stab(vec(mw + 180, float(Zg["gegen_r"])), np.zeros(2), jb_("minute_b_gegen") or bs) + stab(np.zeros(2), vec(mw, basis_ + 0.5 * bm_), bm_)
    else: Gm_ = stab(vec(mw + 180, float(Zg["gegen_r"])), vec(mw, basis_ + 0.5 * bs), bs)
    if basis_ < r_m:
        q_ = np.array([np.cos(np.radians(mw)), -np.sin(np.radians(mw))]); Gm_ = Gm_ + poly([vec(mw, basis_) + 0.5 * pb * q_, vec(mw, r_m), vec(mw, basis_) - 0.5 * pb * q_])
    gp_ = gegen_umriss_punkte(Zg, d_min)
    if gp_ is not None: Gm_ = Gm_ + poly([vec(mw + 180, s_) + t_ * np.array([np.cos(np.radians(mw + 180)), -np.sin(np.radians(mw + 180))]) for s_, t_ in gp_])
    G = G + Gm_; G_min = G_min + Gm_
    o = 0.45 * d_min; G = {"blatt": G_blatt, "zeiger": G, "stunde": G_stunde, "minute": G_min}.get(teil, G_blatt + G)
    return G.offset(-o, JoinType.Round).offset(o, JoinType.Round)


UHR_ZEIGER_W_M = 0.10   # B Mitte der Zeigerkapseln vor der gemessenen Wandflaeche (ANNAHME Feld 6 + Gold 7 cm; Finder-Toleranz TOL_M 0,2 m deckt +-0,2 m Tiefe)


def uhr_zeiger_kapseln(V, punkt, d_min=None, punkt_minute=None):
    """ZEITVERAENDERLICHE TEILE einer Uhr als 3D-Kapseln (06.12.2026, Fleck auto12051636#2: Zeigerstellung aus EINEM Foto, die anderen Fotos zeigen andere
    Uhrzeiten -> der Abweichungsfinder zaehlte die Zeiger als 'zuviel_kante'). Dieselben Masse und Formeln wie zifferblatt_vektor_flaeche (Nabe, Sonne samt
    Strahlen, Mond, Stundenschaft, Minutenzeiger mit Gegengewicht und Pfeil). punkt(x, y) -> 3D-Punkt im Modellrahmen (x im Ansichtsrahmen, also schon mit
    V['richtung'] auf u abzubilden, y = Hoehe ueber der Uhrmitte). Rueckgabe Liste dict(a, b, r) fuer elemente.json 'zeitveraenderlich.teile'
    (Verbraucher: tools/abweichungsfinder.py, maskiert Modellpixel in r + TOL_M wie einen Stoerer). Ohne Zeigermasse -> [].
    punkt_minute (17.12.2026, zwei Zeigerebenen): eigene Abbildung fuer Nabe + Minutenzeiger (Minutenplatte), punkt dann nur fuer den Stundenzeiger; Breiten je Arm
    (stunde_b/_b_mond, minute_b/_b_gegen) wie zifferblatt_vektor_flaeche."""
    Zg = (V or {}).get("zeiger") or {}
    if not Zg or Zg.get("stunde_w") is None or Zg.get("minute_w") is None: return []
    d_min = 0.8 * 87 / 1000.0 if d_min is None else d_min
    vec = lambda w, r: np.array([np.sin(np.radians(w)), np.cos(np.radians(w))]) * r
    bs = max(float(Zg.get("schaft_b") or 0.0), d_min); hw = float(Zg["stunde_w"]); mw = float(Zg["minute_w"])
    K = []
    pm_ = punkt_minute or punkt; jb_ = lambda k_: max(float(Zg[k_]), d_min) if Zg.get(k_) else bs
    def kap(p, q, r, f=None): f = f or punkt; K.append(dict(a=[round(float(x_), 4) for x_ in f(*p)], b=[round(float(x_), 4) for x_ in f(*q)], r=round(float(r), 4)))
    kap((0, 0), (0, 0), max(float(Zg.get("nabe_r") or 0.0), float(Zg.get("nabe_r_strahl") or 0.0) if int(Zg.get("nabe_strahlen") or 0) >= 5 else 0.0, d_min), pm_)   # 16.12.: Nabenstern
    sonne = vec(hw, float(Zg["sonne_abstand"])); rs = max(float(Zg.get("sonne_r") or 0.0), d_min); kap(sonne, sonne, max(rs, float(Zg.get("sonne_r_strahl") or rs)))
    M_ = Zg.get("mond"); start = np.zeros(2)
    if M_:
        c = np.array([float(M_["x"]), float(M_["y"])]); R = max(float(M_["r"]), 2 * d_min); kap(c, c, R); start = c
    kap(start, sonne, 0.5 * max(jb_("stunde_b"), jb_("stunde_b_mond")))
    if punkt_minute is not None: kap((0, 0), (0, 0), max(float(Zg.get("nabe_r") or 0.0), d_min))      # Nabenscheibe der Stundenplatte
    r_m = float(Zg["minute_r"]); pb = float(Zg.get("pfeil_b") or 0.0)
    kap(vec(mw + 180, float(Zg.get("gegen_r") or 0.0)), vec(mw, r_m), 0.5 * max(jb_("minute_b"), jb_("minute_b_gegen"), pb), pm_)
    gp_ = gegen_umriss_punkte(Zg, d_min)                                   # 17.12.2026: Endstueck des Gegenarms (breiter als der Stab)
    if gp_ is not None:
        s_e = max(s for s, _ in gp_); t_m = max(t for _, t in gp_); s_b = min(s for s, t in gp_ if t >= 0.75 * t_m)
        kap(vec(mw + 180, s_b), vec(mw + 180, s_e), t_m, pm_)
    return K


KREISE_GEBAUT = []   # 06.12.2026 (ABW65): runde Bauteile DIESES Generatorlaufs (Feld 'kreis' der Belege) - Kreis-Guard in hoehen_aus_json auch beim ersten Bau,
                     # wenn elemente.json neben audit/ noch vom Stand ohne 'kreis' stammt (Kurzkette auf eingefrorenem Stand)


def uhren_aus_json(koerper, datei, w_ring=0.10, w_feld=0.06, details=False):      # 21.11.2026: Katalog-Ziffern/Zeiger aus (Nutzer: kein Baukasten) - nur die gemessenen Kreise
    """Turmuhren aus tools/uhren_wandbild.py (audit/uhren_auto.json, Kettenstufe 'bauplan', 21.11.2026; vorher nur Hand-Generator schwab_v3/martinstor_v4).
    Gemessen: Mitte, Aussen- und (falls belegt) Innendurchmesser im feinen Wandbild. Ring bis w_ring vor der Wandebene, Innenfeld bis w_feld (ANNAHME 10 / 6 cm wie schwab_v3);
    details=True: Wand.zifferblatt (Wulste, 12 Ziffern, Zeiger) - Ziffernform/Zeit = ANNAHME. Ohne Innenkreis: Innenfeld = 0,66 x Aussen (ANNAHME, schwab_v3 3,52/5,36).
    29.11.2026: Verbot vom 21.11. (kein Baukasten) aufgehoben NUR mit Rueckprojektions-Tor - U["variante"] == "vektor" (tools/uhr_variante.py) baut zifferblatt_vektor_flaeche."""
    if not os.path.exists(datei): return koerper, []
    belege = []
    # 21.11.2026 (Kettenlauf 1121m: Abnahme 'Anzahl getrennte Koerper' = 2): die Schleife hatte die Wand um -0,15 m zurueckgesetzt (Korrektur 'wandversatz'), der Uhrring reichte
    # nur bis -0,05 m hinter die ALTE Wandebene und schwebte 10 cm vor der Wand. Der Ring reicht jetzt bis hinter die gemessene Wandlage dieser Fassade.
    wv_ = {}; kp_ = os.path.join(os.path.dirname(datei), "schleife_korrekturen.json")
    if os.path.exists(kp_):
        for K_ in json.load(open(kp_)).get("korrekturen", []):
            if K_.get("art") == "wandversatz" and K_.get("angenommen") is not False: wv_[K_.get("fassade")] = min(wv_.get(K_.get("fassade"), 0.0), float(K_["w_soll"]))
    wv_fid = dict(wv_)
    for fid, F in json.load(open(datei)).items():
        o = np.array(F["o"], float); W_ = Wand(o, o + np.array(F["d"], float), aussen=o + np.array(F["n"], float))
        for U in F.get("uhren", []):
            da = float(U["d_aussen"]); di = float(U["d_innen"]) if U.get("d_innen") else 0.66 * da
            # 07.12.2026 ABW108: Wandlage JE UHR aus wandversatz_fassade MIT Hoehe der Scheibe (dieselbe Funktion wie Ortsteine/Umgang/Relief, tools/bauteile.wand_hoehenbaender):
            # ueber einem Absatz (turm_vektor 'wandversatz_abschnitt') steht die Uhr auf der zurueckgesetzten Wand - vorher je Fassade 'wandversatz' (Schwabentor f00
            # 0,40 m vor der Wand). Ohne geometrisch zugeordneten Eintrag (0) bleibt die Fassaden-ID-Zuordnung von 21.11. (Rueckfall, alte JSON).
            wz_ = float(wandversatz_fassade(kp_, o, F["n"], z=(float(U["z"]) - 0.5 * da, float(U["z"]) + 0.5 * da)))
            wv_ = {fid: wz_ if wz_ != 0.0 else wv_fid.get(fid, 0.0)}
            zb_ = os.path.join(os.path.dirname(datei), U["zifferblatt"]) if U.get("zifferblatt") else ""
            if zb_ and os.path.exists(zb_) and os.environ.get("OHNE_ZIFFERBLATT") != "1":
                # 21.11.2026 (Nutzerbild: Uhr nur flacher Kreis): Zifferblatt-RELIEF aus dem Wandbild (tools/uhren_wandbild.zifferblatt_aus_fotos: Goldteile, Mehrheit der Einzelfotos,
                # Striche auf >= 0,8 mm verbreitert). Hoehen ueber der GEMESSENEN Wandflaeche (Wandversatz der Abweichungsschleife), nicht ueber der alten Fassadenebene.
                import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from relief_einsatz import koerper as _rk, koerper_uhr as _rku
                b_ = wv_.get(fid, 0.0); t_ = 0.05 - b_
                # 25.11.2026 (Nutzer: Uhr "verrauscht, verpixelt"): Vektorkonturen aus uhren_wandbild (glatt, senkrechte Flanken) statt Hoehenfeld; ohne Konturen (Guard) wie bisher
                # 29.11.2026 (Nutzerentscheid 17:10, Baukasten mit Rueckprojektions-Tor): Variante 'vektor' = Glyphen/Zeiger aus zifferblatt_vektor_flaeche mit den
                # Fotomassen U['vektor'] (uhren_wandbild.vektor_mass); gewaehlt von tools/uhr_variante.py (Foto-F1 beider Varianten + Druckbar-Pruefung) in U['variante'].
                # UHR_VARIANTE=raster|vektor erzwingt eine Variante (nur fuer die Messbauten des Tors).
                wahl_ = os.environ.get("UHR_VARIANTE") or U.get("variante") or "raster"
                # 04.12.2026 UHR EIN MASS (Auftrag Uebernahme foto_suche; Test tools/test_uhr_ein_mass.py): EIN Aussenradius treibt Basis, Randwulst
                # (koerper_uhr ra=, zifferblatt_vektor_flaeche V['ra']) und Schnittscheibe (d = 2 ra) - vorher sichtbarer Rand = min(npz d, JSON d, 2 vektor/ra),
                # eine Korrektur nach oben war wirkungslos. Mass = vektor/ra (Rueckrechnung-Parameter seit 04.12. 01:00, bauteil_korrektur FAMILIEN), ohne
                # Vektor-Masse d_aussen/2; das andere Feld ist abgeleitet (foto_suche.uebernehmen schreibt beide). Weicht es ab -> Hinweis im Beleg (nie still).
                ra_v_ = (U.get("vektor") or {}).get("ra")
                ra_ = float(ra_v_) if ra_v_ is not None else 0.5 * da; ra_ab_ = abs(0.5 * da - ra_); da_feld_ = da; da = 2.0 * ra_
                V_ = U.get("vektor") or None
                Zz_ = np.load(zb_)
                # 16.12.2026 P-N ZEIGEREBENE (Sichtpruefung k200237: Zeiger/Nabe/Sonne/Mond lagen IN der Blattflaeche, niedriger als die Ziffern; V3 Wand.zifferblatt
                # staffelt sie 0,13..0,25 m vor der Wand): Klasse 'Reliefstaffelung im Vektor-Baukasten verloren' - Blatt und Zeiger waren EINE 2D-Flaeche auf EINER
                # Hoehe, die gemessene Zeigerebene (uhren_wandbild.zeigerebene_aus_parallaxe, Nabenparallaxe >= 3 Fotos) kam im Bau nie an. Jetzt: Blatt-Flaeche +
                # Zeiger als eigene Platte h vor der Randwulst-Vorderkante (Test tools/test_uhr_zeigerebene.py). Ohne Messung bisheriger Bau + Hinweis im Beleg.
                ZE_ = U.get("zeigerebene") or {}; hz_ = ZE_.get("benutzt", ZE_.get("h"))
                hz_ = float(hz_) if hz_ is not None and float(hz_) > 0 and int(ZE_.get("n") or 0) >= 3 else None
                ze_ok_ = wahl_ == "vektor" and V_ and hz_ is not None
                Gv_ = zifferblatt_vektor_flaeche(V_, teil="blatt" if ze_ok_ else "alle") if wahl_ == "vektor" and V_ else None
                dz_ = float(Zz_["d_min"])
                # 17.12.2026 P-N ZWEI ZEIGEREBENEN (ANNAHME 4/5 des Zeigerabstand-Fixes): Stunden- und Minutenzeiger lagen in EINER Platte auf der Nabenebene, Breite =
                # Druckminimum. uhren_wandbild.zeiger_ebenen_ergaenzen misst je Zeiger die Ebene (Parallaxe) und je Arm die Breite -> je Zeiger eine Platte; nur wenn
                # die Fotos die Ebenen trennen ('getrennt'), sonst EINE Platte + Hinweis 'Zeigerebenen NICHT getrennt' (Fotoauftrag im Vektor-Beleg). Test tools/test_uhr_zwei_zeiger.py
                ZZ_ = U.get("zeigerebenen") or {}; zz_ok_ = bool(ze_ok_ and ZZ_.get("getrennt") and ZZ_.get("minute") and ZZ_.get("stunde"))
                hm_ = float(ZZ_["minute"]["h"]) if zz_ok_ else hz_; hs_ = float(ZZ_["stunde"]["h"]) if zz_ok_ else hz_; hs_druck_ = None
                if zz_ok_ and min(hm_, hs_) <= 0: zz_ok_ = False; hm_ = hs_ = hz_
                if zz_ok_ and hm_ > hs_ > hm_ - dz_: hs_druck_ = hs_; hs_ = hm_ - dz_             # Druck: Platten (Dicke d_min) duerfen sich nicht durchdringen
                elif zz_ok_ and hs_ > hm_ > hs_ - dz_: hs_druck_ = hs_; hs_ = hm_ + dz_
                Gz_ = zifferblatt_vektor_flaeche(V_, teil="zeiger") if ze_ok_ and not zz_ok_ else None
                pl_ = [(zifferblatt_vektor_flaeche(V_, teil="stunde"), hs_), (zifferblatt_vektor_flaeche(V_, teil="minute"), hm_)] if zz_ok_ else None
                h_vorn_ = max(hm_, hs_) if zz_ok_ else hz_
                zf_rel_ = float(Zz_["w_ring"]) + 0.005 + float(Zz_["hoch"]) + (h_vorn_ or 0.0)       # Vorderkante Zeiger ueber der Wandflaeche (Sockel 5 mm wie koerper_uhr)
                zk_ = _rku(zb_, tiefe=t_, flaeche=b_, G=Gv_, ra=ra_, Gz=Gz_, h_zeiger=hz_, d_zeiger=dz_, platten=pl_, r_achse=float(((V_ or {}).get("zeiger") or {}).get("nabe_r") or 0.0))
                koerper = koerper + ((zk_ if zk_ is not None else _rk(zb_, tiefe=t_, flaeche=b_, rand_auslauf=False)) ^ W_.scheibe(U["u"], U["z"], da, -t_ - 0.01, max(1.0, b_ + zf_rel_ + 0.1)))
                vk_ = Gv_ is not None
                # 04.12.2026: gestalt_quelle aus der Massliste (tools/foto_suche.uebernehmen: Uhr-Umriss trianguliert, >= 3 Fotos, SE <= rueckrechnung.SE_MAX_M) -> Beleg
                gq_ = U.get("gestalt_quelle") if GQ.gueltig(U.get("gestalt_quelle"))[0] else None
                # 07.12.2026 (UHR-VEKTOR, BAUWEISE main1206d: beide Uhren 'katalog'): das Vektor-Zifferblatt traegt die Foto-Messung seiner Masse
                # (uhren_wandbild.gestalt_quelle_vektor: punkte_mass >= 3 gute Fotos, Kernmasse Ziffernband) - nur wenn es auch als Vektor gebaut wird.
                if gq_ is None and vk_ and GQ.gueltig(U.get("gestalt_quelle_vektor"))[0]: gq_ = U["gestalt_quelle_vektor"]
                gqf_ = "" if gq_ is not None else (f"OHNE gestalt_quelle: {U.get('gestalt_quelle_vektor_fehlt') or 'keine Foto-Messung der Vektor-Masse'}; " if vk_ else "")
                hw_ = gqf_ + ((f"Zwei Zeigerplatten ({ZZ_.get('grund')}): Minutenzeiger + Nabe {hm_:.3f} m, Stundenzeiger {hs_:.3f} m vor dem Randwulst"
                               + (f" (gemessen {hs_druck_:.3f}; Druck: Platten der Dicke d_min duerfen sich nicht durchdringen)" if hs_druck_ is not None else "")
                               + f", Dicke je {dz_:.3f} m = d_min, Armbreiten aus den Fotos (>= d_min), beide an der Nabenachse (Druckmerkmal: zwei Ueberhaenge, Luft "
                               f"{max(min(hm_, hs_) - dz_, 0):.3f} m unter dem hinteren, {max(abs(hm_ - hs_) - dz_, 0):.3f} m zwischen den Zeigern); ") if zz_ok_ else
                              (f"Zeigerebenen NICHT getrennt ({ZZ_.get('grund') or 'nicht gemessen'}): EINE Zeigerplatte; " if ze_ok_ else "")) + (f"Zeiger als eigene Platte {hz_:.3f} m vor dem Randwulst (Zeigerebene aus Nabenparallaxe, {ZE_.get('n')} Fotos, MAD {ZE_.get('mad')} m), Dicke {dz_:.3f} m = d_min, "
                              f"freitragend an der Nabenachse (Druckmerkmal: Ueberhang, Luft {max(hz_ - dz_, 0):.3f} m unter dem Zeiger); " if ze_ok_ and not zz_ok_ else
                              ("OHNE Zeigerebene (keine Nabenparallaxe aus >= 3 Fotos): Zeiger in der Blattflaeche; " if wahl_ == "vektor" and V_ and not ze_ok_ else "")) + (f"ABWEICHUNG d_aussen/2 {0.5 * da_feld_:.4f} <-> vektor/ra {ra_:.4f} m ({ra_ab_ * 1000:.1f} mm): gebaut mit vektor/ra (EIN Mass, d = 2 ra); " if ra_ab_ > 0.001 else "")
                # 06.12.2026 (Fleck auto12051636#2) ZEITVERAENDERLICH: Zeigerstellung aus EINEM Foto (zeiger_foto), andere Fotos zeigen andere Uhrzeiten -> Zeiger als
                # Kapseln in den Beleg; der Abweichungsfinder misst dort nicht (kein Formfehler). Mitte der Kapseln 10 cm vor der Wandflaeche (Feld 6 + Gold 7 cm ANNAHME).
                sg_ = float((V_ or {}).get("richtung", 1))
                w_k_ = b_ + zf_rel_ - 0.5 * dz_ if ze_ok_ else b_ + UHR_ZEIGER_W_M      # 16.12.2026: Kapseln in der gebauten Zeigerebene (Mitte der Zeigerplatte)
                w0_ = b_ + float(Zz_["w_ring"]) + 0.005 + float(Zz_["hoch"]) - 0.5 * dz_  # 17.12.2026: zwei Platten -> Kapseln je Zeiger in SEINER Ebene
                zv_ = (uhr_zeiger_kapseln(V_, lambda x_, y_: W_.punkt(U["u"] + sg_ * x_, U["z"] + y_, w0_ + hs_),
                                          punkt_minute=lambda x_, y_: W_.punkt(U["u"] + sg_ * x_, U["z"] + y_, w0_ + hm_)) if zz_ok_ else
                       uhr_zeiger_kapseln(V_, lambda x_, y_: W_.punkt(U["u"] + sg_ * x_, U["z"] + y_, w_k_)))
                st_ = ((V_ or {}).get("punkte") or {}).get("stellung_je_foto") or {}
                zv_ = dict(teile=zv_, art="zeiger", stellung_aus=U.get("zeiger_foto"), stellung_je_foto=st_,
                           beleg="Zeigerstellung aus EINEM Foto (Uhrzeit dieses Fotos); jedes andere Foto zeigt die Uhrzeit seiner Aufnahme") if zv_ else None
                # 06.12.2026 (Befund ABW65): Kreisform im Beleg -> Kreis-Guard der Hoehenabbildung (hoehen_angleich.kreise_rund_pruefen, bauteile.hoehen_aus_json)
                belege.append(dict(seite="wand", **({"gestalt_quelle": gq_, "bauweise": "vektor" if vk_ else "raster"} if gq_ else {}),
                                   **({"zeitveraenderlich": zv_} if zv_ else {}),
                                   kreis=dict(mitte=[round(float(x_), 4) for x_ in W_.punkt(U["u"], U["z"], b_)], n=[round(float(x_), 6) for x_ in W_.n], r=round(0.5 * da, 4)),
                                   **({"foto_korrektur": list(U.get("foto_korrektur") or [])[-4:]} if U.get("foto_korrektur") else {}),
                                   element=f"Uhr {fid} (Durchmesser {da:.2f} m): Zifferblatt" + (" VEKTOR-Baukasten mit Fotomassen" if vk_ else "-Relief aus dem Wandbild"),
                                   quelle="tools/uhren_wandbild.py (Kreis im 1-cm-Wandbild) + zifferblatt_aus_fotos (Goldteile aus " + str(len(U.get("zifferblatt_fotos", []))) + " Einzelfotos, Mehrheit)"
                                          + (" + vektor_mass -> bauteile.zifferblatt_vektor_flaeche" if vk_ else ""),
                                   mitte_u=U["u"], mitte_z=U["z"], d_aussen=da, d_innen=di, gold_anteil=float(Zz_["gold_anteil"]), wand_w=b_, zeiger_foto=U.get("zeiger_foto"),
                                   variante="vektor" if vk_ else "raster", f1_vektor=U.get("f1_vektor"), f1_raster=U.get("f1_raster"),
                                   hinweis=hw_ + ("Vektor: Kreise, Ziffernband, Zifferbreiten, Strichbreite, Zeigerwinkel, Sonne/Mond/Pfeil gemessen (U['vektor']); ANNAHME Glyphenform I/V/X (Baukasten), "
                                            "Sichel-Innenkreis 0,8 r; Rueckprojektions-Tor tools/uhr_variante.py; " if vk_ else
                                            "Gestalt (Ziffernfelder, Randwulst, Zeiger) aus dem Wandbild; Zeiger aus dem schaerfsten Einzelfoto (Uhrzeit dieses Fotos); Striche auf 0,8 mm verbreitert; ")
                                           + "ANNAHME Hoehen: Feld 6 cm, Ring 10 cm, Gold +7 cm (0,8 mm); audit/" + U["zifferblatt"][:-4] + ".jpg ansehen"))
                KREISE_GEBAUT.append(dict(belege[-1]["kreis"], element=belege[-1]["element"][:60]))
                continue
            ab_ = wv_.get(fid, 0.0) - wv_fid.get(fid, 0.0)                     # ABW108: Absatz-Stufe dieser Hoehe gegen die Fassaden-Wandlage (ohne Abschnitt 0 = wie bisher)
            Wr_ = W_.versetzt(ab_) if abs(ab_) > 1e-9 else W_
            ring = Wr_.scheibe(U["u"], U["z"], da, min(-0.05, wv_.get(fid, 0.0) - ab_ - 0.05), w_ring) - Wr_.scheibe(U["u"], U["z"], di, w_feld, w_ring + 0.05)
            koerper = koerper + ring
            if details: koerper = koerper + Wr_.zifferblatt(U["u"], U["z"], da, di)
            gq_ = U.get("gestalt_quelle") if GQ.gueltig(U.get("gestalt_quelle"))[0] else None
            belege.append(dict(seite="wand", **({"gestalt_quelle": gq_} if gq_ else {}), element=f"Uhr {fid} (Durchmesser {da:.2f} m)",
                               kreis=dict(mitte=[round(float(x_), 4) for x_ in W_.punkt(U["u"], U["z"], wv_.get(fid, 0.0))], n=[round(float(x_), 6) for x_ in W_.n], r=round(0.5 * da, 4)),   # 06.12.2026 ABW65: Kreis-Guard
                               quelle=U.get("quelle", "tools/uhren_wandbild.py"), mitte_u=U["u"], mitte_z=U["z"], d_aussen=da, d_innen=di,
                               hinweis="ANNAHME: Ringtiefe 10 cm, Feld 6 cm" + ("" if U.get("d_innen") else ", Innendurchmesser 0,66 x Aussen (nicht gemessen)") + ("; Ziffern/Zeiger/Zeit generisch (Wand.zifferblatt)" if details else "")))
            KREISE_GEBAUT.append(dict(belege[-1]["kreis"], element=belege[-1]["element"][:60]))
    return koerper, belege


def vordach_profil_z(s, c):
    """Profil eines Vordachs 0..1 (s = 0 Traufe, s = 1 Wandanschluss): c = 0 gerade, c > 0 geschweift (flach an der Traufe, steil an der Wand), c < 0 gewoelbt."""
    s = np.asarray(s, float)
    return s if abs(c) < 1e-6 else (np.exp(c * s) - 1.0) / (np.exp(c) - 1.0)


def vordach_walm(W, u0, u1, w_wand, w_t, z_t, z_a, c=0.0, As=0.0, dk=0.15, einbinden=0.10, n=16, As_r=None):
    """WALM-VORDACH mit gemessenem Profil (GENERISCH, 21.11.2026; Masse aus tools/vordach_profil.py -> audit/vordach_profil.json).
    Front z = z_t + (z_a - z_t) * g(a / (w_t - w_wand)), Seiten dasselbe Profil auf den Walm-Ruecksprung As skaliert (As = 0: senkrechte Giebelseiten).
    Gebaut als Stapel von Huellen zwischen aufeinanderfolgenden Hoehenrechtecken (u0 + t As .. u1 - t As, w_wand - einbinden .. w_t - t A) - ein krummes Profil wird
    so stueckweise eben (n Stufen); Unterseite flach dk unter der Traufe (Traufkasten/Galeriedecke). Ziegel nicht modelliert (glatt).
    As_r (30.11.2026): Walm-Ruecksprung rechts, wenn vordach_profil das Vordach unsymmetrisch gemessen hat (Traufenden/Gratkoepfe links und rechts getrennt); None = As."""
    A = w_t - w_wand; wi = w_wand - einbinden; Ar = As if As_r is None else As_r
    if A <= 0.05 or u1 - u0 <= As + Ar + 0.1: return M()
    t = np.linspace(0.0, 1.0, n + 1); z = z_t + (z_a - z_t) * vordach_profil_z(t, c)
    def rect(tk, zk): return [(u, zk, w) for u in (u0 + tk * As, u1 - tk * Ar) for w in (wi, max(w_t - tk * A, wi + 0.02))]
    teile = [W.huelle(rect(0.0, z_t - dk) + rect(0.0, z_t))] + [W.huelle(rect(a_, za) + rect(b_, zb)) for a_, b_, za, zb in zip(t[:-1], t[1:], z[:-1], z[1:])]
    return M.batch_boolean(teile, OpType.Add)


def vorbau_kasten_ersatz(g, min_aus=0.15):
    """ERSATZ-KANTENMASS fuer einen Vorbau ohne Kantenkasten (24.11.2026, Rueckfall Treppenkloetze 1122z-zc). Liefert ein dict im Format von ebenen_masse 'kanten_mass'
    (kasten, ausladung, konsolen, streben), damit vorbauten_aus_json denselben Kasten-Zweig baut - nie das Hoehenfeld. Quellen in Rangfolge (alle aus den Fotos):
      1. galerie (vorbauten_bauplan.galerie_messen: Bruestungsband z_boden..z_holm, u0..u1, Ausladung w, Streben im feinen Wandbild gezaehlt, Strebenfuss)
      2. koerper (Grobband des Ebenen-Sweeps: u0..u1, z0..z1, w_median) = ein Kasten.
    GUARD: Breite 0,5..30 m, Hoehe 0,3..8 m, Ausladung min_aus..3 m, sonst naechste Quelle / None (nichts bauen)."""
    def ok(u0, u1, z0, z1, a):
        return all(np.isfinite([u0, u1, z0, z1, a])) and 0.5 <= u1 - u0 <= 30 and 0.3 <= z1 - z0 <= 8 and min_aus <= a <= 3.0
    G = g.get("galerie") or {}
    try:
        u0, u1, zb, zh, a = (float(G[k]) for k in ("u0", "u1", "z_boden", "z_holm", "w"))
        if ok(u0, u1, zb, zh, a):
            km = dict(ausladung=a, kasten=dict(z_unten=zb, z_oben=zh, u0=u0, u1=u1, breite=round(u1 - u0, 2)), ersatz="Galerie (Ebenen-Sweep + Wandbild)",
                      quelle="vorbauten_bauplan.galerie_messen (Ersatz, Kanten zu duenn)", ersatz_annahme="ERSATZ Galerie-Messung: Kasten = Bruestungsband, Ausladung Sweep (kein Kantenkasten)")
            # Konsolen/Streben NICHT im Ersatz: ihre Querschnitte waeren feste Zahlen (Nutzer 24.11.: "Alle Masse muessen aus Fotos kommen") - Beleg nennt die Luecke
            if G.get("streben_u"): km["ersatz_annahme"] += "; %d Streben im Wandbild gezaehlt, aber ohne gemessenen Querschnitt NICHT gebaut" % len(G["streben_u"])
            return km
    except (KeyError, TypeError, ValueError): pass
    k = g.get("koerper") or {}
    try:
        u0, u1, z0, z1, a = (float(k[x]) for x in ("u0", "u1", "z0", "z1", "w_median"))
        if ok(u0, u1, z0, z1, a):
            return dict(ausladung=a, kasten=dict(z_unten=z0, z_oben=z1, u0=u0, u1=u1, breite=round(u1 - u0, 2)), ersatz="Grobkoerper (Ebenen-Sweep)",
                        quelle="vorbauten_bauplan koerper (Ersatz, Kanten zu duenn)", ersatz_annahme="ERSATZ Grobkoerper: ein Kasten (Band + Median-Ausladung), keine Konsolen")
    except (KeyError, TypeError, ValueError): pass
    return None


def holz_querschnitt(km):
    """HOLZQUERSCHNITT einer Galerie/eines Vorbaus aus den Fotokanten seiner Ebene (25.11.2026, Nutzerentscheid 24.11.: "Alle Masse muessen aus Fotos kommen" - ersetzt die
    festen Zahlen Pfosten 0,22 / Raehm 0,25 / Knagge 0,12 m in vorbauten_aus_json). km = kanten_mass (tools/ebenen_masse.py). Rangfolge, alles Fotokanten:
      1. Pfosten mit zwei belegten Flanken (ebenen_masse 'pfosten'[].breite): Median = Breite (u) - gilt auch fuer die Geschwister-Pfosten derselben Galerie ohne zweite Flanke.
      2. sonst Konsolen-Kantenstuecke ('konsolen'.lage, Breite b - a je Stueck): Median = Holzbreite der Galerie (ANNAHME: gleicher Querschnitt wie die Konsolen, Herleitung im Beleg).
      3. sonst None -> Pfosten/Raehm werden NICHT gebaut (Beleg + Fotoauftrag), keine Festzahl.
    TIEFE (w, senkrecht zur Wand): aus der Frontebene nicht messbar (Kantenpunkte nur an der Vorderflaeche; die Seitenebenen *_li/_re der Ebenen-Sweeps haben am Schwabentor
    150 bzw. 3 Punkte) -> ANNAHME Tiefe = gemessene Breite (quadratischer Holzquerschnitt), bis Seitenansichten gemessen sind.
    25.11.2026: liegt km['holz_tiefe'] (tools/holz_tiefe.py, Silhouette frontal + schraeg + quer zur Wand, Guard + Tauschtest) mit gemessenen Pfosten vor, gilt DIESE
    Breite/Tiefe (gemessen=True); Pfosten ohne eigene Messung uebernehmen sie (Geschwister, ANNAHME gleiches Holz im Beleg). OHNE_HOLZ_TIEFE=1 = alte Regel (rote Probe).
    GUARD: Breite 0,05..0,6 m (Druck-Mindestmass / kein Brett), sonst naechste Quelle. -> dict(breite, tiefe, quelle, tiefe_quelle) oder None."""
    km = km or {}
    HT_ = km.get("holz_tiefe") or {}
    # 25.11.2026 NUTZERBEFUND (Bild vergleich_galerie_113231, "Pfostentiefe ist schlechter?"): der gemessene SCHAFT (0,15-0,16 m) als durchgehender Kasten macht die
    # gedrechselten Saeulen zu duennen Staeben - im Foto wirken Fuss-/Kopfblock (0,30-0,36 m frontal) mit. Bauwirkung daher standardmaessig AUS (nur Messung im Audit),
    # einschalten mit MIT_HOLZ_TIEFE_BAU=1 erst, wenn der Bau das Hoehenprofil (Fuss/Schaft/Kopf) nachbildet.
    if HT_.get("pfosten_t") and HT_.get("pfosten_b") and os.environ.get("MIT_HOLZ_TIEFE_BAU") == "1" and os.environ.get("OHNE_HOLZ_TIEFE") != "1":
        # 25.11.2026 GEMESSEN (tools/holz_tiefe.py): Breite UND Tiefe der Pfosten aus der Silhouette in vielen Fotos (frontal + schraeg, b*cos a + t*sin a) - ersetzt
        # die ANNAHME 'Tiefe = min(Breite, Konsolen-Quantil)'. Nur Pfosten mit GUARD 'bestimmt' (frontal + >= 2 schraeg, Streuung, Restfehler) zaehlen.
        g_ = [p_ for p_ in HT_.get("pfosten") or [] if (p_.get("ergebnis") or {}).get("gemessen")]
        b, t = float(HT_["pfosten_b"]), float(HT_["pfosten_t"])
        if g_ and 0.05 <= b <= 0.6 and 0.04 <= t <= 0.6:
            q = "Pfosten aus Fotos (Silhouette, %d von %d Pfosten gemessen, Form %s): Breite %.3f m (je Pfosten %s)" % (len(g_), len(HT_.get("pfosten") or []), HT_.get("pfosten_form", "?"), b,
                                                                                                         ", ".join("u %.2f: %.3f %s" % (p_["u"], p_["ergebnis"]["b"], p_["ergebnis"]["quelle_b"]) for p_ in g_))
            tq = "GEMESSEN: Tiefe %.3f m (je Pfosten %s) - tools/holz_tiefe.py" % (t, ", ".join("u %.2f: %.3f %s" % (p_["u"], p_["ergebnis"]["t"], p_["ergebnis"]["quelle_t"]) for p_ in g_))
            R_ = HT_.get("raehm") or {}
            out = dict(breite=round(b, 3), tiefe=round(t, 3), quelle=q, tiefe_quelle=tq, gemessen=True)
            if R_.get("bestimmt") and 0.04 <= float(R_["t"]) <= 0.6: out.update(raehm_tiefe=round(float(R_["t"]), 3), raehm_hoehe=round(float(R_["b"]), 3))
            return out
    gem = [float(p_["breite"]) for p_ in km.get("pfosten") or [] if p_.get("breite") and 0.05 <= float(p_["breite"]) <= 0.6]
    if gem:
        b = float(np.median(gem)); q = "Pfosten aus Fotokanten (zwei Flanken, %d Pfosten, Median %.2f m)" % (len(gem), b)
    else:
        kb = [float(b_) - float(a_) for a_, b_ in ((km.get("konsolen") or {}).get("lage") or []) if 0.05 <= float(b_) - float(a_) <= 0.6]
        if not kb: return None
        b = float(np.median(kb)); q = "ANNAHME aus Fotokanten: Holzbreite = Median der %d Konsolen-Kantenstuecke %.2f m (kein Pfosten mit zwei Flanken)" % (len(kb), b)
    # 25.11.2026 (Nutzer "Neu ist schlechter", Klotz-Pfosten): Tiefe nie pauschal = Breite, sondern nach unten durch Fotomasse begrenzt - nie dicker als die gemessene
    # Breite UND nie dicker als die schmalsten belegten Konsolen-Kantenstuecke (dasselbe Holzwerk, an der Front mit zwei Flanken gemessen).
    kb_ = [float(b_) - float(a_) for a_, b_ in ((km.get("konsolen") or {}).get("lage") or []) if 0.05 <= float(b_) - float(a_) <= 0.6]
    t = min([b] + ([float(np.percentile(kb_, 25))] if kb_ else [])); tq = "ANNAHME: Tiefe = min(gemessene Breite %.2f%s) = %.2f m - Seitenansicht der Galerie fehlt (Fotoauftrag)" % (
        b, ", Konsolen-Kantenstuecke 25%%-Quantil %.2f" % float(np.percentile(kb_, 25)) if kb_ else "", t)
    return dict(breite=round(b, 3), tiefe=round(t, 3), quelle=q, tiefe_quelle=tq)


def treppen_anteil(mesh, o, d, n, u0, u1, z0, z1, w_min=0.1, zelle=0.1, klein=(0.03, 0.4)):
    """TREPPEN-MASS einer Vorbau-Gestalt (24.11.2026, Guard gegen den Hoehenfeld-Rueckfall): Tiefenkarte der Front (Strahlen von vorn, Raster 'zelle') im Bereich u0..u1 x z0..z1,
    Tiefe w gegen die Ebene (o, d, n). Gezaehlt werden waagrecht benachbarte Zellen, die beide Vorbau sind (w > w_min): Anteil mit KLEINEM Tiefensprung (klein[0]..klein[1] m).
    Kasten/Galerie/Vordach: gleiche Tiefe entlang u, Spruenge nur an Kanten zur Wand (gross) -> ~0. Hoehenfeld: Laeufe verschiedener Tiefe je Zeile -> deutlich > 0.
    mesh: trimesh.Trimesh. Liefert (anteil, paare)."""
    import trimesh
    o = np.asarray(o, float); d = np.asarray(d, float); n = np.asarray(n, float)
    uu = np.arange(u0 + zelle / 2, u1, zelle); zz = np.arange(z0 + zelle / 2, z1, zelle); U, Z = np.meshgrid(uu, zz)
    w_vor = 6.0; ori = np.c_[o[0] + U.ravel() * d[0] + w_vor * n[0], o[1] + U.ravel() * d[1] + w_vor * n[1], Z.ravel()]
    dirs = np.tile([-n[0], -n[1], 0.0], (len(ori), 1))
    loc, idx, _ = mesh.ray.intersects_location(ori, dirs, multiple_hits=False)
    W = np.full(len(ori), -9.0)
    if len(idx): W[idx] = (loc[:, :2] - o[:2]) @ n[:2]
    W = W.reshape(U.shape); A = (W[:, 1:] > w_min) & (W[:, :-1] > w_min); dW = np.abs(np.diff(W, axis=1))
    paare = int(A.sum()); kl = int((A & (dW >= klein[0]) & (dW <= klein[1])).sum())
    return (kl / paare if paare else 0.0), paare


GALERIE_STREBE_EINE_STANDARD = ""  # 16.12.2026 (F2, Stelle 6 'Balken ungenau'): 'kanten' = je Konsole EIN Kragbalken + EINE Strebe aus den triangulierten Fotokanten (Konsolen-Zweig),
#   Wand.galerie baut dort weder Strebe noch Kopf. Gepaart auf kurz_20261216_004625 (Doku/projekt/kanten-messen/galerie_f2_1216.md): Fotos von vorn besser, Untersicht 113514
#   schlechter (Einzelstrebe duenner als am Foto) -> Standard bleibt der Doppelbau ('' = bisher), bis die Strebenbreite aus Fotos gemessen ist. 'fotos' = Strebe aus galerie_punkte.
GALERIE_BRUESTUNG_STANDARD = "offen"   # 29.11.2026 Baustein Wand.galerie in der Kette: Bruestungsfeld offen (Foto 113130: Wandbild zwischen Holm und Schwelle sichtbar); Wahl am Foto-F1 (Logbuch), GALERIE_BRUESTUNG=zu = geschlossen
DRUCK_MIN_M = 0.8 * 87 / 1000.0        # Druck-Mindestmass 0,8 mm bei 1:87 in Metern (CLAUDE.md "Mindestmass 0,8 mm") - Knaggenstaerke der Ketten-Galerie


STREBE_ORT_MEHRHEIT = 0.5   # Anteil der guten Fotos, die einen Strebenort DUNKEL sehen muessen, damit er ohne Konsolen-Partner gilt (05.12.2026, BL1/BL2 Nordgalerie)
STREBE_KONSOLE_TOL = 0.25   # m, Abstand einer Strebe zur Konsolenbreite (ebenen_masse konsolen.lage), bis zu dem sie dieser Konsole gehoert (= galerie_punkte.ORT_TOL)


def streben_ohne_phantome(st, konsolen_lage, mehrheit=None, tol=None):
    """(st', verworfen): Streben-Orte aus galerie_punkte (Methode je_ort) ohne Mehrheit der guten Fotos UND ohne triangulierte Konsole werden nicht gebaut.
    05.12.2026 (BL1/BL2 Nordgalerie, Ist-Pruefung Stand auto12050603): streben_je_ort nimmt einen Ort bei >= 3 dunklen Fotos und >= 60 % der ENTSCHEIDENDEN
    (hell+dunkel) - Ort u 3.446 war in 34 von 40 guten Fotos 'unbestimmt' (dunkel 6, hell 0) und wurde als 7. Strebe zwischen die 5. und 6. gebaut (Foto: 6 gleich-
    maessige Streben). Der echte Endort u 4.299 (Endstrebe vor dem dunklen Steinpfeiler) sieht in den Zahlen gleich aus (dunkel 4, unbestimmt 36) - Unterscheidung nur
    ueber ein zweites, unabhaengiges FOTOMASS: die aus den Fotokanten triangulierten Konsolen (ebenen_masse, 28+ Fotos je Konsole; Wolke/LoD2 spielen keine Rolle).
    Regel: dunkel >= mehrheit x fotos_gut ODER Strebe innerhalb tol der Konsolenbreite. Ohne Orte (Zahlenmehrheit) oder ohne Konsolen unveraendert. Eingabe bleibt
    unveraendert; verworfen = Liste dict(u, grund). OHNE_STREBEN_PHANTOM=1 = alter Weg (rote Probe)."""
    mehrheit = STREBE_ORT_MEHRHEIT if mehrheit is None else mehrheit; tol = STREBE_KONSOLE_TOL if tol is None else tol
    u = list(st.get("u") or []); orte = st.get("orte") or []; fg = st.get("fotos_gut") or 0
    if os.environ.get("OHNE_STREBEN_PHANTOM") == "1" or not konsolen_lage or len(orte) != len(u) or not fg: return dict(st), []
    keep, verw = [], []
    for i_, u_ in enumerate(u):
        dunkel = orte[i_].get("dunkel", 0); mit_k = any(float(a_) - tol <= u_ <= float(b_) + tol for a_, b_ in konsolen_lage)
        if dunkel >= mehrheit * fg or mit_k: keep.append(i_)
        else: verw.append(dict(u=u_, grund=f"nur {dunkel} von {fg} guten Fotos sehen den Ort dunkel (unbestimmt {orte[i_].get('unbestimmt', 0)}) und keine triangulierte Konsole im Abstand <= {tol} m - nicht gebaut"))
    if not verw: return dict(st), []
    s2 = dict(st)
    for k_ in ("u", "mad", "orte"):
        if isinstance(st.get(k_), list) and len(st[k_]) == len(u): s2[k_] = [st[k_][i_] for i_ in keep]
    s2["anzahl"] = len(keep); s2["verworfen_phantom"] = verw
    return s2, verw


def vorbauten_aus_json(koerper, datei, stufe=0.05, min_w=0.15, einbinden=0.10):
    """Vorbauten (Erker, Galerie, Vordach, Balkon) aus dem Ebenen-Sweep an die Wand bauen (20.11.2026, GENERISCH; Liste: tools/vorbauten_bauplan.py
    -> audit/vorbauten_auto.json, Kettenstufe 'bauplan'). Je Gruppe ein Hoehenfeld w[zeile][spalte] (m vor der gemessenen Wand, Raster 'raster', Zeile 0 = oben):
    zeilenweise gleich tiefe Laeufe (auf 'stufe' gerundet) werden Kaesten von 'einbinden' m in der Wand bis zur Front. Gestalt = gemessene Tiefe je Zelle, kein Musterteil.
    24.11.2026: das Hoehenfeld wird NICHT mehr als Gestalt gebaut (Treppenkloetze, Rueckfall 1122z-zc) - ohne kanten_mass.kasten baut der Kasten-Zweig aus
    vorbau_kasten_ersatz (Galerie-Messung / Grobkoerper); MIT_HOEHENFELD=1 nur fuer Vergleich und rote Probe (tools/test_vorbau_keine_treppe.py).
    Liefert (koerper, belege); ohne Datei unveraendert."""
    if not os.path.exists(datei): return koerper, []
    J = json.load(open(datei)); teile = []; belege = []; VPJ = {}; grenzen = []
    vpd = os.path.join(os.path.dirname(os.path.abspath(datei)), "vordach_profil.json")       # tools/vordach_profil.py (Kettenstufe 'bauplan'); OHNE_VORDACH_PROFIL=1 = ebene Platte wie bisher
    if os.path.exists(vpd) and os.environ.get("OHNE_VORDACH_PROFIL") != "1":
        try: VPJ = {(e.get("id"), e.get("gruppe", 0)): e for e in json.load(open(vpd)).get("fassaden", []) if e.get("profil") and not e.get("nicht_gebaut")}   # P1-L: Messung ohne baubare Form
        except Exception: VPJ = {}
    # 29.11.2026 V3-REZEPT (Nutzer 29.11.: "Baukasten ist erlaubt ... wenn wir das 3D-Modell ins Kantenmodell rueckprojizieren und es gut passt"): Galerie-Punkte aus guten
    # Fotos (tools/galerie_punkte.py: Strebenzahl/-lage/-fuss nach Mehrheit) -> Baustein Wand.galerie im Kasten-Zweig. OHNE_GALERIE_BAUKASTEN=1 = alter Weg (rote Probe).
    GPJ = {}; gpd = os.path.join(os.path.dirname(os.path.abspath(datei)), "galerie_punkte.json")
    if os.path.exists(gpd) and os.environ.get("OHNE_GALERIE_BAUKASTEN") != "1":
        try: GPJ = {(e.get("id"), e.get("gruppe", 0)): e for e in json.load(open(gpd)).get("fassaden", []) if ((e.get("streben") or {}).get("anzahl") or 0) >= 2}
        except Exception: GPJ = {}
    for F in J.get("fassaden", []):
        o = np.array(F["o"], float); d = np.array(F["d"], float); n = np.array(F["n"], float); ww = float(F.get("w_wand", 0.0))
        # 24.11.2026 (Risiko b, wandlage_fotokanten): Einbindung bis hinter die GESETZTE Wand (Front bleibt gemessen ww + Ausladung) - sonst Spalt, wenn die Wand hinter w_wand liegt
        wv_ = wandversatz_fassade(os.path.join(os.path.dirname(os.path.abspath(datei)), "schleife_korrekturen.json"), o, n); w0 = min(0.0, ww, wv_) - einbinden
        P = lambda u, z, w: [o[0] + u * d[0] + w * n[0], o[1] + u * d[1] + w * n[1], z]
        grenzen.append((F.get("id"), None, len(teile), n, len(belege)))
        for gi_, g in enumerate(F["gruppen"]):
            grenzen.append((F.get("id"), gi_, len(teile), n, len(belege)))   # 15.12.2026 Lage-Anker: Teile je Gruppe (Bereich in 'teile')
            if g.get("verworfen"): continue      # 23.11.2026: Beleg-/Fototor (tools/vorbau_fototor.py) hat die Gruppe verworfen (Phantom f03 1122t) - Index gi_ bleibt fuer vordach_profil gleich
            KM_ = g.get("kanten_mass"); G_ = g.get("galerie")
            if not (KM_ and KM_.get("kasten")) and os.environ.get("MIT_HOEHENFELD") != "1":
                # 24.11.2026 RUECKFALL 1122z/zb/zc (Nutzer: "wir hatten mal so einen geilen Stand und du machst KI-Muell"): ohne Kantenkasten fiel der Bau STILL auf das
                # Hoehenfeld je 0,2-m-Zelle zurueck = Treppenkloetze (bekannte Sackgasse 21.11., METHODE_EBENEN_BAUPLAN). Jetzt nie mehr Hoehenfeld als Gestalt: Ersatz-Kasten aus
                # den uebrigen Fotomessungen derselben Gruppe (Galerie-Messung, sonst Grobkoerper) im SELBEN Kasten-Zweig; ohne gueltigen Ersatz wird nichts gebaut (Beleg).
                KM_ = vorbau_kasten_ersatz(g)
                if not KM_:
                    belege.append(dict(seite="wand", element=f"Vorbau {F.get('id', '')} u {g['u0']:.2f}..{g['u1']:.2f} NICHT gebaut", quelle="bauteile.vorbau_kasten_ersatz",
                                       hinweis="kein Kantenkasten und keine gueltige Ersatzmessung (Galerie/Grobkoerper) - Hoehenfeld als Gestalt ist verworfen (Treppenkloetze)"))
                    continue
            if KM_ and KM_.get("kasten") and os.environ.get("OHNE_KANTENMASS") != "1":
                # 21.11.2026 (Nutzer: "so wenig allgemeine Bauteile wie moeglich ... was nicht moeglich ist, wird aus allgemeinen Bauteilen gebaut"): Vorbau aus den dichten triangulierten
                # Fotokanten seiner Ebene (tools/ebenen_bauplan.py -> tools/ebenen_masse.py). Aus Kanten: Kasten (Unter-/Oberkante, Breite, Ausladung), Konsolen (Zahl, Lage, Unterkante),
                # Strebenfuss, Pfostenlage. Nicht aus Kanten (ANNAHME, im Beleg): Pfostenquerschnitt, Strebe gerade, Raehm, Dachflaeche (nur Traufe/Anschluss gemessen).
                WG = Wand(o, o + d, aussen=o + n); Kb = KM_["kasten"]; wf = ww + float(KM_["ausladung"]); wi = min(ww, wv_) - einbinden; KK = WG.kasten; ann = []
                Br_ = KM_.get("bruestung") or {}; z_p0 = Kb["z_oben"] - 0.02          # z_p0: Pfostenfuss
                # 25.11.2026 (Nutzerentscheid 24.11. "Alle Masse muessen aus Fotos kommen"): Holzquerschnitt (Pfosten, Raehm, Knaggen) aus den Fotokanten statt 0,22 / 0,25 / 0,12 m
                QS_ = holz_querschnitt(KM_)
                ann.append("Holzquerschnitt: " + (QS_["quelle"] + "; " + QS_["tiefe_quelle"] if QS_ else "NICHT gemessen (kein Pfosten mit zwei Flanken, keine Konsolen) - Pfosten/Raehm/Knaggen nicht gebaut, Fotoauftrag Seitenansicht"))
                GP_ = GPJ.get((F.get("id"), gi_)) if QS_ else None          # Baustein Wand.galerie nur mit gemessenem Holzquerschnitt und Strebenzahl aus >= 3 Fotos
                if GP_:
                    pass                                                       # Schwelle/Boden/Holm/Knaggen/Streben/Pfosten baut unten Wand.galerie (nach der Pfostenliste)
                elif Br_.get("offen") and os.environ.get("OHNE_BRUESTUNG_OFFEN") != "1":
                    # 24.11.2026 (1122w, Foto 113130: Schwelle, vorstehender Holm, dazwischen offen mit Knaggen an den Pfosten, Gemaelde dahinter sichtbar; Kette baute einen
                    # vollen Kasten): Riegel und Knaggen aus den Kantenpunkten (ebenen_masse.bruestung), Feld offen. Schwelle traegt Boden und Pfosten.
                    hu_ = Br_["holm_unten"]; hh_m = Kb["z_oben"] - hu_                                                 # gemessene Holmhoehe (Kantenband)
                    so_ = Br_.get("schwelle_oben") or (Kb["z_unten"] + hh_m)                                              # ohne Schwellenkante: so hoch wie der gemessene Holm (ANNAHME, Beleg)
                    td_ = QS_["tiefe"] if QS_ else hh_m                                                                    # Holztiefe; ohne Querschnitt die gemessene Holmhoehe (quadratisch)
                    hf_ = max(ww + float(Br_["holm_front"]), wf); hh_ = ww + float(Br_["holm_hinten"]) if Br_.get("holm_hinten") is not None else wf - td_
                    hh_ = min(hh_, wf - td_)
                    teile.append(KK(Kb["u0"], Kb["u1"], Kb["z_unten"], so_, wi, wf))                                   # Schwelle + Boden
                    teile.append(KK(Kb["u0"] - 0.05, Kb["u1"] + 0.05, hu_, Kb["z_oben"], hh_, hf_))                     # Holm (steht vor)
                    for k_ in (Br_.get("knaggen") or []) if QS_ else []:                                                # Knaggen: Trapez, unten Haufenbreite, oben Pfostenbreite, Pfostentiefe
                        bq_ = 0.5 * QS_["breite"]
                        if k_.get("art") == "kopfband":                                                                # 25.11.2026: schraeges Holz Schwelle (u_fuss) -> Pfosten am Holm (u_kopf), Holzquerschnitt
                            uf_ = k_["u_fuss"] + (bq_ if k_["u_fuss"] < k_["u_kopf"] else -bq_); uk_ = k_["u_kopf"]
                            zk_ = min(float(k_.get("z_kopf", hu_)), hu_) + 0.02                                                 # 25.11.2026: Kopfhoehe aus der Kanten-Geraden (ebenen_masse.kopfband_kanten)
                            teile.append(WG.huelle([(u_ + s_ * bq_, z_, w_) for u_, z_ in ((uf_, so_ - 0.02), (uk_, zk_)) for s_ in (-1, 1) for w_ in (wf - QS_["tiefe"], wf)])); continue
                        um_ = 0.5 * (k_["u0"] + k_["u1"]); hb_ = max(0.5 * (k_["u1"] - k_["u0"]), bq_)
                        teile.append(WG.huelle([(um_ + s_ * hb_, so_ - 0.02, w_) for s_ in (-1, 1) for w_ in (wf - QS_["tiefe"], wf)] + [(um_ + s_ * bq_, hu_ + 0.02, w_) for s_ in (-1, 1) for w_ in (wf - QS_["tiefe"], wf)]))
                    z_p0 = so_ - 0.02
                    ann.append("Bruestung offen (Kanten): Schwelle z %.2f-%.2f%s, Holm z %.2f-%.2f vor bis w %.2f%s, %d Knaggen (Trapez: unten gemessene Haufenbreite, oben/stark = Holzquerschnitt)"
                               % (Kb["z_unten"], so_, "" if Br_.get("schwelle_oben") else " (Oberkante ANNAHME: Schwelle so hoch wie der gemessene Holm %.2f m)" % hh_m, hu_, Kb["z_oben"], hf_ - ww,
                                  "" if Br_.get("holm_hinten") is not None else " (Holmtiefe = Holztiefe %.2f m, ANNAHME)" % td_, len(Br_.get("knaggen") or []) if QS_ else 0))
                else: teile.append(KK(Kb["u0"], Kb["u1"], Kb["z_unten"], Kb["z_oben"], wi, wf))
                Ko = KM_.get("konsolen"); St = KM_.get("streben")
                if Ko:
                    for a_, b_ in Ko["lage"]:
                        teile.append(KK(a_, b_, Ko["z_unten"], Kb["z_unten"] + 0.02, wi, wf))
                        SF_ = (St or {}).get("foto") or {}
                        # 25.11.2026 NUTZERBEFUND: Streben aus dem Seitenbild wirkten duenn/uneinheitlich, Fuss z 9,13 statt 8,89 (Foto: bis zur Mauerkante) -> Bau AUS,
                        # nur Messung; einschalten mit MIT_STREBEN_FOTO_BAU=1
                        if St and SF_.get("winkel_grad") and SF_.get("dicke") and os.environ.get("MIT_STREBEN_FOTO_BAU") == "1" and os.environ.get("OHNE_STREBEN_FOTO") != "1":
                            # 25.11.2026 GEMESSEN (tools/holz_tiefe.streben_messen, Seitenbild quer zur Wand): gerader Balken Fuss (Wand) -> Konsole, Neigung + Dicke
                            # senkrecht zur Achse aus den Fotos statt Huelle Wandfuss..Front; Breite (u) = Konsolenbreite (ANNAHME, Beleg)
                            th_ = math.radians(float(SF_["winkel_grad"])); z0_ = float(SF_["z_fuss"]); z1_ = Ko["z_unten"] + 0.02; w0_ = ww + min(0.0, float(SF_.get("w_fuss", 0.0))) - einbinden
                            w1_ = min(w0_ + einbinden + (z1_ - z0_) / math.tan(th_), wf - 0.05); hd_ = 0.5 * float(SF_["dicke"]); nw_, nz_ = -math.sin(th_) * hd_, math.cos(th_) * hd_
                            teile.append(WG.huelle([(u_, z_ + s_ * nz_, w_ + s_ * nw_) for u_ in (a_, b_) for z_, w_ in ((z0_, w0_), (z1_, w1_)) for s_ in (-1, 1)]))
                        elif St and St["z_fuss"] < Ko["z_unten"] - 0.3 and not (GP_ and os.environ.get("GALERIE_STREBE_EINE") == "fotos"):
                            teile.append(WG.huelle([(u_, z_, w_) for u_ in (a_, b_) for z_, w_ in ((St["z_fuss"], wi), (St["z_fuss"] + 0.3, wi), (Ko["z_unten"] + 0.02, wf - 0.3), (Ko["z_unten"] + 0.02, wf - 0.05))]))
                    SF_ = (St or {}).get("foto") or {}
                    ann.append("Konsolen als Balken von der Wand bis zur Front" + (("; Streben GEMESSEN (Fotos quer zur Wand, %d von %d Streben): Neigung %.0f Grad (%s), Fuss z %.2f, Dicke %.2f m; Breite = Konsolenbreite (ANNAHME)"
                                                                                % (SF_["bestimmt"], len(SF_.get("je_konsole") or []), SF_["winkel_grad"], "%s..%s" % tuple(SF_["winkel_bereich"]), SF_["z_fuss"], SF_["dicke"]))
                                                                               if SF_.get("winkel_grad") and SF_.get("dicke") and os.environ.get("MIT_STREBEN_FOTO_BAU") == "1" and os.environ.get("OHNE_STREBEN_FOTO") != "1" else ("; Streben gerade vom Wandfuss zur Konsole" if St else "")))
                z_d = (G_ or {}).get("z_dach"); V_ = (G_ or {}).get("vordach"); Pf = KM_.get("pfosten") or []
                if 0 < len(Pf) < 2 and z_d and len((G_ or {}).get("pfosten") or []) >= 2 and os.environ.get("OHNE_SWEEP_PFOSTEN_ERGAENZEN") != "1":   # ein Schalter fuer beide Ergaenzungen (Merge 24.11.)
                    # 24.11.2026 (1122zc, duenne Kanten: nur 1 Pfosten aus einer Knagge) - Vordach auf einem Pfosten; Sweep-Pfostenspalten ergaenzen, die nicht schon belegt sind
                    Pf = sorted(list(Pf) + [dict(u=float(u_), breite=None) for u_ in G_["pfosten"] if all(abs(float(u_) - float(p_["u"])) >= 0.6 for p_ in Pf)], key=lambda p_: float(p_["u"]))
                    ann.append("Pfosten aus Kanten ergaenzt um Sweep-Pfostenspalten (nur %d aus Kanten)" % 1)
                if not Pf and z_d and len((G_ or {}).get("pfosten") or []) >= 2:
                    # 24.11.2026 (1122w, Nutzer: "Bild-Vorbau hatten wir mal fast perfekt"): ohne Kanten-Pfosten stand das Vordach ohne Stuetze ueber der Galerie (getrennter Koerper,
                    # offene Galerie fehlte). Ersatz = Pfostenspalten des Ebenen-Sweeps (vorbauten_bauplan.galerie_messen, ebenfalls aus den Fotos), Querschnitt Standard.
                    Pf = [dict(u=float(u_), breite=None) for u_ in G_["pfosten"]]; ann.append("Pfostenlage aus den Sweep-Pfostenspalten (Kanten ohne Pfosten)")
                elif Pf and z_d and os.environ.get("OHNE_SWEEP_PFOSTEN_ERGAENZEN") != "1":
                    # 24.11.2026 (Nutzer: Handstand schwab_v3 besser; Foto 113029 Galerie mit Pfosten an BEIDEN Enden, Kette 1122zc nur 1 Pfosten aus einer Knagge):
                    # Kanten-Pfosten und Sweep-Pfostenspalten sind beide Fotomessungen - Sweep-Pfosten ohne Kanten-Pfosten in 0,6 m werden ergaenzt (nicht ersetzt).
                    neu_ = [float(u_) for u_ in (G_ or {}).get("pfosten") or [] if not any(abs(float(u_) - float(p_["u"])) < 0.6 for p_ in Pf)]
                    if neu_: Pf = sorted(Pf + [dict(u=u_, breite=None) for u_ in neu_], key=lambda p_: p_["u"]); ann.append("Sweep-Pfosten ergaenzt bei u %s" % ", ".join("%.2f" % u_ for u_ in neu_))
                if GP_:
                    # 29.11.2026 V3-REZEPT: Baustein Wand.galerie (Bauart des Handstands schwab_v3) mit Massen aus Fotos: Kasten (Schwelle unten, Holm oben, Breite) und
                    # Ausladung = triangulierte Fotokanten (ebenen_masse), Pfostenlage = Kanten/Silhouette (+ Sweep), Holzquerschnitt = holz_querschnitt, Streben = Zahl/Lage/Fuss
                    # aus guten Fotos (galerie_punkte, Mehrheit + MAD). ANNAHME (Baukasten): Bodenplatte, Holm-/Schwellenhoehe, Knaggenform, Strebe gerade.
                    St_, vphan_ = streben_ohne_phantome(GP_["streben"], (Ko or {}).get("lage"))       # 05.12.2026 BL1/BL2: Ort ohne Foto-Mehrheit und ohne triangulierte Konsole = 7. Strebe ohne Foto
                    for v_ in vphan_: ann.append("Strebe u %.2f NICHT gebaut (Phantom): %s" % (v_["u"], v_["grund"]))
                    bp_ = float(QS_["breite"]); z_top = (z_d + 0.02) if z_d and z_d > Kb["z_oben"] + 0.5 else Kb["z_oben"]
                    zf_ = St_.get("z_fuss") if St_.get("z_fuss") is not None else (G_ or {}).get("z_fuss")
                    EINE_ = os.environ.get("GALERIE_STREBE_EINE", GALERIE_STREBE_EINE_STANDARD)        # 16.12.2026: Standard siehe GALERIE_STREBE_EINE_STANDARD
                    if EINE_ == "fotos" and St_.get("z_fuss") is None and (St or {}).get("z_fuss") is not None: zf_ = float(St["z_fuss"])
                    nur_koepfe_ = bool(EINE_ == "kanten" and Ko and St and St["z_fuss"] < Ko["z_unten"] - 0.3)
                    PH_ = GP_.get("pfosten_holm") or {}
                    if PH_.get("u") and os.environ.get("OHNE_PFOSTEN_HOLM") != "1":
                        # 30.11.2026 (Koordinator: keine Mehrheit im Pfostenband -> am oberen Holm zaehlen): Pfosten-Orte mit Fotomehrheit (galerie_punkte.pfosten_am_holm)
                        # ersetzen Kanten-/Sweep-Pfosten innerhalb 0,6 m (Lage aus mehr Fotos); weitere Orte kommen dazu, nicht bestaetigte Kanten-Pfosten bleiben (Endpfosten
                        # vor dem dunklen Steinpfeiler sind am Holm nicht unterscheidbar - nicht streichen, was ein anderes Fotomass belegt)
                        uh_ = [float(u_) for u_ in PH_["u"] if Kb["u0"] - 0.3 <= float(u_) <= Kb["u1"] + 0.3]
                        Pf = sorted([dict(u=u_, breite=None) for u_ in uh_] + [p_ for p_ in Pf if all(abs(float(p_["u"]) - u_) >= 0.6 for u_ in uh_)], key=lambda p_: float(p_["u"]))
                        ann.append("Pfosten am oberen Holm (Fotomehrheit je Ort, %d Fotos) bei u %s" % (PH_.get("fotos", 0), ", ".join("%.2f" % u_ for u_ in uh_)))
                    ups_ = [min(max(float(p_["u"]), Kb["u0"] + bp_ / 2), Kb["u1"] - bp_ / 2) for p_ in Pf] if z_top > Kb["z_oben"] else []
                    KN_ = St_.get("konsole") if (St_.get("konsole") or {}).get("gemessen") and os.environ.get("OHNE_KONSOLE_BAUKASTEN") != "1" else None
                    if KN_ and nur_koepfe_:
                        # 16.12.2026 (F2, Stelle 6 'Balken ungenau', Fotos 113514/051): der Konsolen-Zweig baut den Kragbalken schon aus den triangulierten Fotokanten
                        # (Breite je Konsole 0,13-0,30 m); der Streifen-Balkenkopf (konsole_mass, dunkle Breite in EINEM Frontstreifen inkl. Strebenkopf) kam als zweiter,
                        # breiterer Klotz dazu = dasselbe Bauteil doppelt. Ein Bauteil, eine Quelle: die 3D-Kantenmessung.
                        ann.append("Balkenkoepfe = Kragbalken der Kanten-Konsolen; Streifenmass (Hoehe %.2f, Breite %.2f) NICHT zusaetzlich gebaut (sonst doppelt)" % (KN_["h"], KN_["b"])); KN_ = None
                    offen_ = os.environ.get("GALERIE_BRUESTUNG", GALERIE_BRUESTUNG_STANDARD) == "offen"
                    # 16.12.2026 (F2, Fleck #2 'gespiegelt'): Knaggenrichtung aus den Fotokanten (galerie_punkte.knaggen) statt fester V-Form; Feld fehlt (alte JSON) = bisher (ANNAHME V);
                    # gemessen, aber uneinig = Knaggen NICHT bauen (Fotos uneinig -> nicht raten). OHNE_KNAGGEN_RICHTUNG=1 = alter Bau (rote Probe).
                    KR_ = GP_.get("knaggen") if os.environ.get("OHNE_KNAGGEN_RICHTUNG") != "1" else None
                    kn_bau_ = bool(ups_) and not (KR_ is not None and not KR_.get("richtung"))
                    if KR_ is None: ann.append("Knaggenrichtung nicht gemessen (V-Form = ANNAHME Baukasten)")
                    elif KR_.get("richtung"): ann.append("Knaggen Richtung '%s' aus Fotokanten (%s; %d Fotos)" % (KR_["richtung"], ", ".join("u %.2f: %d unten/%d oben" % (e_["u"], e_["unten"], e_["oben"]) for e_ in KR_.get("je_pfosten") or []), KR_.get("fotos") or 0))
                    else: ann.append("Knaggen NICHT gebaut: Richtung aus den Fotos uneinig (%s) - Fotoauftrag frontale Nahansicht der Pfostenfuesse" % (KR_.get("grund") or ""))
                    teile.append(WG.galerie(Kb["u0"], Kb["u1"], Kb["z_unten"], Kb["z_oben"], z_top, wf, pfosten=ups_, streben=[float(u_) for u_ in St_["u"]] if zf_ is not None else 0,
                                            z_fuss=float(zf_) if zf_ is not None else None, b=bp_, tafeln=False, knaggen=kn_bau_, w_wand=wi, bruestung=not offen_,
                                            b_strebe=bp_, knagge_dicke=max(0.06, DRUCK_MIN_M), konsolen=KN_, nur_koepfe=nur_koepfe_, knagge_richtung=(KR_ or {}).get("richtung")))
                    if KN_: ann.append("Balkenkoepfe je Strebe: Hoehe %.2f (MAD %.2f), Breite %.2f (MAD %.2f) aus %d guten Fotos; Tiefe Wand bis Schwelle = ANNAHME"
                                       % (KN_["h"], KN_["h_mad"], KN_["b"], KN_["b_mad"], KN_["fotos"]))
                    if nur_koepfe_: ann.append("Streben je Kanten-Konsole aus dem Konsolen-Zweig (GALERIE_STREBE_EINE=kanten); die folgenden Wand.galerie-Streben sind NICHT gebaut")
                    ann.append("Baustein Wand.galerie (V3-Bauart): %d Streben bei u %s aus %d/%d guten Fotos (MAD max %.2f m), Fuss z %s; Bruestung %s; %d Pfosten; Bodenplatte 0,35 m, "
                               "Holm/Schwelle 0,28/0,22 m, Knaggenform = ANNAHME (Baukasten)" % (St_["anzahl"], ", ".join("%.2f" % u_ for u_ in St_["u"]), St_["einig"], St_["fotos_gut"],
                               max(St_.get("mad") or [0.0]), ("%.2f aus Fotos (MAD %.2f)" % (zf_, St_["z_fuss_mad"])) if St_.get("z_fuss") is not None else ("%s Sweep (Fotos uneinig)" % zf_),
                               "offen (Holm, Schwelle, Knaggen)" if offen_ else "geschlossen", len(ups_)))
                if z_d and z_d > Kb["z_oben"] + 0.5:
                    for p_ in Pf if QS_ and not GP_ else []:
                        # 24.11.2026 (Kette 1122u: Abnahme "2 getrennte Koerper" = Pfosten f00 bei u 4,25 neben dem Kasten u -3,81..4,09 - stand frei zwischen Kasten und Raehm):
                        # Pfosten traegt Raehm und steht auf dem Kasten -> Mitte in dessen u-Bereich ziehen (Kanten-Pfostenlage und Kastenende uneinig = Messunschaerfe am Rand)
                        # 25.11.2026: Breite = eigene Kantenmessung (zwei Flanken), sonst Holzquerschnitt der Galerie (holz_querschnitt) - keine Festzahl 0,22 m mehr
                        # 25.11.2026: Silhouette aus Fotos (holz_tiefe, Schaft) geht vor der Flankenbreite des Kantenhaufens (die Kopf-/Fussbloecke mitzaehlt: 1122 u 4,24 Flanken 0,22, Schaft 0,16)
                        bp = QS_["breite"] if QS_.get("gemessen") else (float(p_["breite"]) if p_.get("breite") and 0.05 <= float(p_["breite"]) <= 0.6 else QS_["breite"]); tp = QS_["tiefe"]
                        up = min(max(float(p_["u"]), Kb["u0"] + bp / 2), Kb["u1"] - bp / 2)
                        if abs(up - float(p_["u"])) > 1e-6: ann.append("Pfosten u %.2f lag neben dem Kasten (u %.2f..%.2f) -> auf %.2f an dessen Ende gerueckt" % (p_["u"], Kb["u0"], Kb["u1"], up))
                        teile.append(KK(up - bp / 2, up + bp / 2, z_p0, z_d + 0.02, wf - tp, wf))
                    if Pf and GP_: ann.append("Pfosten (Wand.galerie) %.2f x %.2f m = Holzquerschnitt der Galerie, ab der Schwelle bis zum Raehm" % (QS_["breite"], QS_["breite"]))
                    elif Pf and QS_ and QS_.get("gemessen"): ann.append("Pfosten %.2f x %.2f m aus Fotos (Geschwister ohne eigene Messung uebernehmen den gemessenen Querschnitt, ANNAHME gleiches Holz)" % (QS_["breite"], QS_["tiefe"]))
                    elif Pf and QS_: ann.append("Pfostenbreite %s, Tiefe %.2f m (ANNAHME quadratisch)" % (", ".join(("%.2f m gemessen" % p_["breite"]) if p_.get("breite") else "%.2f m Holzquerschnitt" % QS_["breite"] for p_ in Pf), QS_["tiefe"]))
                    elif Pf: ann.append("%d Pfosten NICHT gebaut: Querschnitt nicht gemessen (Fotoauftrag Seitenansicht Galerie)" % len(Pf))
                    zt = V_["z_traufe"] if V_ else z_d + 0.3
                    VP_ = VPJ.get((F.get("id"), gi_))
                    if V_ and not VP_:              # 24.11.2026: ebene Platte steigt zur Wand an - an der Raehmflucht w = wf liegt ihre Unterseite ueber der Traufe; Raehm bis dorthin (+5 cm), sonst schwebt die Platte
                        wt_ = wf + 0.25; zt = V_["z_traufe"] + (V_["z_anschluss"] - 0.15 - V_["z_traufe"]) * (wt_ - wf) / max(wt_ - wi, 0.1) + 0.05
                    if QS_:                         # 25.11.2026: Raehm liegt auf den Pfosten -> so tief wie der Pfosten, Seitenstuecke so breit (Holzquerschnitt statt 0,25 m)
                        tr_ = QS_["tiefe"]; br_ = QS_["breite"]
                        teile.append(KK(Kb["u0"], Kb["u1"], z_d, zt, wf - tr_, wf)); teile.append(KK(Kb["u0"], Kb["u0"] + br_, z_d, zt, wi, wf)); teile.append(KK(Kb["u1"] - br_, Kb["u1"], z_d, zt, wi, wf))
                        ann.append("Raehm %.2f m tief / Seitenstuecke %.2f m breit = Holzquerschnitt (Hoehe aus dem Sweep-Band)" % (tr_, br_))
                    else: ann.append("Raehm NICHT gebaut: Holzquerschnitt nicht gemessen")
                    if V_ and VP_:                  # 21.11.2026 (Nutzer: Vordach im Foto geschweiftes Walmdach, Modell ebene Platte): Profil + Walm aus Foto-Silhouetten (tools/vordach_profil.py)
                        teile.append(vordach_walm(WG, VP_["u0"], VP_["u1"], ww, VP_["w_t"], VP_["z_t"], VP_["z_a"], c=VP_["c"], As=VP_["As"], As_r=VP_.get("As_r"), einbinden=einbinden + max(0.0, ww - wv_)))
                        ann.append(f"Vordach {VP_['familie']} (c {VP_['c']:+.1f}, Walm-Ruecksprung {VP_['As']:.2f} m, Traufe w {VP_['w_t']:.2f} z {VP_['z_t']:.2f}, Anschluss z {VP_['z_a']:.2f}) aus "
                                   f"{len(VP_.get('fotos', []))} Foto-Silhouetten ({VP_.get('fotos_familie')} Fotos einzeln gleiche Familie); {VP_.get('annahme', '')}")
                    elif V_:
                        ua, ub, dk, wt = Kb["u0"] - 0.15, Kb["u1"] + 0.15, 0.15, wf + 0.25
                        teile.append(WG.huelle([(u_, z_, w_) for u_ in (ua, ub) for z_, w_ in ((V_["z_anschluss"], wi), (V_["z_anschluss"] - dk, wi), (V_["z_traufe"] + dk, wt), (V_["z_traufe"], wt))]))
                        ann.append("Vordach = ebene Platte (allgemeines Bauteil): Traufe und Wandanschluss gemessen, Ueberstand 0,25 m und Dachhaut 0,15 m Standard")
                if KM_.get("ersatz"): ann.append(KM_["ersatz_annahme"])
                belege.append(dict(seite="wand", element=f"Vorbau {F.get('id', '')} aus {'Fotokanten' if not KM_.get('ersatz') else 'Ersatzmessung ' + KM_['ersatz']}: Kasten z {Kb['z_unten']:.2f}-{Kb['z_oben']:.2f}, Breite {Kb['breite']:.2f}, Ausladung {KM_['ausladung']:.2f} m"
                                   + (f", {Ko['anzahl']} Konsolen" if Ko else "") + (f", {len(Pf)} Pfosten" if Pf and z_d else "") + (", Vordach" if V_ and z_d else "")
                                   + (f", Baustein Wand.galerie mit {St_['anzahl']} Streben (galerie_punkte)" if GP_ else ""),
                                   quelle=KM_.get("quelle", "tools/ebenen_masse.py"), kasten=Kb, **({"gestalt_quelle": KM_["gestalt_quelle"]} if KM_.get("gestalt_quelle") and not KM_.get("ersatz") else {}), konsolen=(Ko or {}).get("anzahl"), konsolen_abstand=(Ko or {}).get("abstand"), strebenfuss=(St or {}).get("z_fuss"),
                                   pfosten_u=[p_["u"] for p_ in Pf], traufe=(V_ or {}).get("z_traufe"), anschluss=(V_ or {}).get("z_anschluss"), hinweis="ANNAHME: " + "; ".join(ann) if ann else ""))
                continue
            # 25.11.2026: Katalog-Galerie (Wand.galerie mit festen Querschnitten 0,22 m / Bodenplatte 0,35 m, Schalter MIT_KATALOG_GALERIE) ENTFERNT - Nutzerentscheid 24.11.
            # "Alle Masse muessen aus Fotos kommen"; die Galerie baut nur noch der Kasten-Zweig oben (Querschnitte: holz_querschnitt). Wand.galerie bleibt fuer den Handstand schwab_v3.
            # NUR NOCH MIT_HOEHENFELD=1 (Vergleich/Rote Probe): Hoehenfeld als Gestalt = Treppenkloetze, verworfen 21.11. und 24.11. (Rueckfall 1122z-zc)
            W_ = np.round(np.array(g["w"], float) / stufe) * stufe; r_ = float(g["raster"]); nk = 0
            # 24.11.2026 (Nutzer: Handstand schwab_v3 war besser - Vordach dort GENEIGT, Kette 1122w-zc baute das Vordach als Hoehenfeld-Stufen/flachen Kasten):
            # hat die Gruppe ein Foto-Profil (tools/vordach_profil.py, jetzt auch ohne Kanten-Kasten gemessen), ersetzt das geneigte Walm-Vordach die Hoehenfeld-Zellen
            # oberhalb seiner Unterkante (z_t - Dachhaut); darunter (Galerie, Raehm) bleibt das gemessene Hoehenfeld. Ohne Profil: unveraendert (Guard).
            VPh_ = VPJ.get((F.get("id"), gi_)); z_vd = None
            if VPh_ and (G_ or {}).get("vordach") and VPh_["z_a"] > VPh_["z_t"] + 0.3 and VPh_["w_t"] > ww + 0.2:
                z_vd = float(VPh_["z_t"]) - 0.15
                teile.append(vordach_walm(Wand(o, o + d, aussen=o + n), VPh_["u0"], VPh_["u1"], ww, VPh_["w_t"], VPh_["z_t"], VPh_["z_a"], c=VPh_["c"], As=VPh_["As"], As_r=VPh_.get("As_r"), einbinden=einbinden + max(0.0, ww - wv_)))
                belege.append(dict(seite="wand", element=f"Vordach {F.get('id', '')} {VPh_['familie']} (c {VPh_['c']:+.1f}, Walm {VPh_['As']:.2f} m, Traufe w {VPh_['w_t']:.2f} z {VPh_['z_t']:.2f}, Anschluss z {VPh_['z_a']:.2f})",
                                   quelle=f"tools/vordach_profil.py: {len(VPh_.get('fotos', []))} Foto-Silhouetten; Grenzen {VPh_.get('kasten_quelle', 'kanten_mass.kasten')}",
                                   hinweis="ANNAHME: " + (VPh_.get("annahme") or "") + "; Hoehenfeld-Zellen ueber z %.2f durch das Walm-Vordach ersetzt" % z_vd))
            for r in range(W_.shape[0]):
                za, zb = g["z1"] - (r + 1) * r_, g["z1"] - r * r_; s = 0
                if z_vd is not None:
                    if za >= z_vd: continue
                    zb = min(zb, z_vd + 0.02)
                while s < W_.shape[1]:
                    e = s
                    while e + 1 < W_.shape[1] and W_[r, e + 1] == W_[r, s]: e += 1
                    if W_[r, s] >= min_w:
                        ua, ub = g["u0"] + s * r_, g["u0"] + (e + 1) * r_; wf = ww + float(W_[r, s])
                        teile.append(M.hull_points([P(u, z, w) for u in (ua, ub) for z in (za, zb) for w in (w0, wf)])); nk += 1
                    s = e + 1
            k_ = g["koerper"]; d_ = g.get("dach")
            belege.append(dict(seite="wand", element=f"Vorbau {F.get('id', '')} u {g['u0']:.2f}..{g['u1']:.2f} z {g['z0']:.2f}..{g['z1']:.2f}",
                               quelle="Ebenen-Sweep tools/fassade_tiefe.py -> tools/vorbauten_bauplan.py (Hoehenfeld je Zelle)", breite=round(g["u1"] - g["u0"], 2),
                               ausladung_front=k_["w_median"], dach_ausladung=d_["w_median"] if d_ else None, kaesten=nk,
                               hinweis="Gestalt = gemessene Tiefe je %.2f-m-Zelle (3x3-Median); Unterseite geschlossen (Konsolen/Streben nicht einzeln) = ANNAHME" % r_))
    teile = vorbau_lage_anker(teile, grenzen, datei, einbinden, belege)
    if teile: koerper = koerper + M.batch_boolean(teile, OpType.Add)
    return koerper, belege


def vorbau_lage_anker(teile, grenzen, datei, einbinden, belege):
    """15.12.2026 (P-D, klick-anker-1215): Nutzer-Peilpunkte als LAGE-ANKER fuer die Vorbauten. Anker = Foto-Ecke am Klick-Sehstrahl (tools/peil_anker.py, Stufe
    bauplan_peil_anker -> audit/peil_anker.json neben vorbauten_auto.json), nur angenommene, Bauteilname 'vorbau_<fassade>_...'. Je Gruppe Verschiebung zur naechsten
    gebauten Oberflaeche NUR innerhalb der Anker-Toleranz und hoechstens 'einbinden' aus der Wand (peil_anker.anker_angleichen), sonst Warnung im Beleg. Absolut je Lauf
    (kein Aufsummieren). Abschalten: OHNE_PEIL_ANKER=1 (rote Probe / gepaarte Messung)."""
    if os.environ.get("OHNE_PEIL_ANKER") == "1" or not teile or not grenzen: return teile
    import peil_anker as PA
    od = os.path.dirname(os.path.dirname(os.path.abspath(datei))); pj = os.path.join(os.path.dirname(os.path.abspath(datei)), PA.AUDIT); A = PA.anker_fuer(od, bauteil=r"^vorbau_", datei=pj)
    if not A: return teile
    tor_m = PA.tor_m_aus_audit(od, pj) or 0.12   # 0,12 = tor_meter.METER_TOR (Stufe schreibt tor_m immer; Rueckfall nur fuer Altdateien)
    ber = {}; bel = {}
    for i, (fid, gi, s0, n, b0) in enumerate(grenzen):
        s1 = grenzen[i + 1][2] if i + 1 < len(grenzen) else len(teile); b1 = grenzen[i + 1][4] if i + 1 < len(grenzen) else len(belege)
        if gi is not None and s1 > s0: ber[(fid, gi)] = (s0, s1, n); bel[(fid, gi)] = (b0, b1)
    teile = list(teile)
    for fid in sorted({k[0] for k in ber}, key=str):
        Af = [a for a in A if re.match(r"^vorbau_%s(_|$)" % re.escape(str(fid)), a.get("bauteil") or "")]
        if not Af: continue
        G = {}
        for k, (s0, s1, _n) in ber.items():
            if k[0] != fid: continue
            m_ = M.batch_boolean(teile[s0:s1], OpType.Add).to_mesh() if s1 - s0 > 1 else teile[s0].to_mesh()
            G[k] = (np.asarray(m_.vert_properties)[:, :3], np.asarray(m_.tri_verts))   # Netz: Verschiebung zum naechsten OBERFLAECHENpunkt (kleinste noetige)
        n_ = next(v[2] for k, v in ber.items() if k[0] == fid)
        for k, r in PA.anker_angleichen(G, Af, normale=n_, max_aussen_m=einbinden, streu_max_m=tor_m).items():
            s0, s1, _n = ber[k]
            if r["verschiebung"] is not None:
                for j in range(s0, s1): teile[j] = teile[j].translate([float(x) for x in r["verschiebung"]])
            # KEIN eigener Beleg (Kurzkette 231326: eigener Beleg zaehlte in bauweise_bilanz als neues, ungemessenes Bauteil) - Feld am Beleg der Gruppe + Logzeile
            la = dict(status=r["status"], anker=r["anker"], quelle="tools/peil_anker.py", verschiebung_m=None if r["verschiebung"] is None else [round(float(x), 4) for x in r["verschiebung"]], grund=r["grund"])
            b0, b1 = bel.get(k, (0, 0)); ziel = next((belege[j] for j in range(b0, b1) if str(belege[j].get("element", "")).startswith("Vorbau")), None)
            if ziel is not None: ziel["lage_anker"] = la
            print(f"VORBAU-LAGE-ANKER {k[0]} Gruppe {k[1]}: {r['status']} - {r['grund']}")
    return teile


FASE_MIN_M = 0.02   # 06.12.2026 Paket D: Aussenkante muss die lichte Oeffnung um mehr als das ueberragen bzw. Parallaxentiefe der Innenkante mindestens das (Messauflösung Einzelfoto-Ortho 1-2 cm)


def gewaende_fase(koerper, W, x, vor=0.8, t_min=FASE_MIN_M):
    """FASE/GEWAENDE einer Bogenoeffnung aus der Aussenkante (Paket D 06.12.2026, Befund TOR82 oeffnung_bogen_f01). Gemessen: in 19 (Sued f01) / 12 (Nord f00)
    Einzelfoto-Orthos liegt der Oeffnungsrand IN der Wandebene beim Scheitel 6,77 +- 0,05 / 7,07 +- 0,04 m (Kontrastkante, Streuung klein = in der Ebene,
    sonst Parallaxe) = aussenmass von oeffnungen_aus_kanten (6,80 / 7,13); gebaut war nur die LICHTE Oeffnung (Innenkante 6,23 / 6,70) durch die ganze Tiefe ->
    der Rand zwischen Aussen- und Innenkante stand als Mauer in der Wandebene, im Foto ist er offen (Fase/Gewaende-Laibung).
    Schnitt = konvexe Huelle aus Aussenquerschnitt (aussenmass) in der Wandebene (bis 'vor' davor) und lichtem Querschnitt in Tiefe t:
    t = Parallaxentiefe der Innenkante (gewaende.tiefe_innenkante_links/rechts >= t_min, belegte = tiefste Seite), sonst ANNAHME 45-Grad-Fase (t = Gewaendebreite).
    Nur Formfamilien mit konvexem Querschnitt (rund, stich, spitz, korb) und aussenmass groesser als die lichte Oeffnung. Liefert (koerper, annahme-Text oder None).
    Der Schnitt selbst ist fase_huelle (06.12.2026 TOR100: bogen_gewaende_spaet schneidet DIESELBE Huelle nach Band/Bogensteinen noch einmal)."""
    H_, txt_ = fase_huelle(W, x, vor, t_min)
    if H_ is None: return koerper, None
    return koerper - H_, txt_


def fase_huelle(W, x, vor=0.8, t_min=FASE_MIN_M):
    """Schnittkoerper der Fase einer Bogenoeffnung x an der Wand W (gesetzte Wandebene w = 0): konvexe Huelle aus Aussenquerschnitt (aussenmass) von der Wandebene
    bis 'vor' davor und lichtem Querschnitt in Tiefe t (Regeln siehe gewaende_fase). -> (Manifold, Beleg-Text) oder (None, None) ohne Fase."""
    A = x.get("aussenmass") or {}; G = x.get("gewaende") or {}
    if x.get("form") not in ("rund", "stich", "spitz", "korb") or not A.get("breite") or not A.get("scheitel"): return None, None
    if A["breite"] <= x["breite"] + FASE_MIN_M or A["scheitel"] <= x["scheitel"] + FASE_MIN_M: return None, None
    tt = [float(G[k]) for k in ("tiefe_innenkante_links", "tiefe_innenkante_rechts") if G.get(k) is not None and float(G[k]) >= t_min]
    # 07.12.2026 (KET125, Nord f00 Parallaxe 0,37 / 0,066): Tiefe = die BELEGTE (tiefste) Seite, nicht der Median - die Parallaxentiefe faellt bei schmaler
    # Blickspanne nur nach der flachen Seite aus (wie bogen_gewaende_spaet-Gate und oeffnungen_aus_kanten.ruecksprung_belegt). Median 0,22 machte die Fase flach
    # und breit (Bogenstein-Ring im Bild nur Striche, Zone F1 0,25); Tiefe 0,37 auf denselben Eingaben F1 0,53. Test tools/test_fase_nach_gewaende.py Teil 6.
    t = float(max(tt)) if tt else float(G.get("breite") or 0.5 * (A["breite"] - x["breite"]))
    un = x.get("unten", 0.0) - 0.5
    QA = bogen_querschnitt(x["form"], A["breite"], float(A.get("kaempfer") or x["kaempfer"]), A["scheitel"], un); QI = bogen_querschnitt(x["form"], x["breite"], x["kaempfer"], x["scheitel"], un)
    H_ = M.batch_hull([W.prisma(QA, u=x["u"], w0=-0.005, w1=vor), W.prisma(QI, u=x["u"], w0=-t - 0.005, w1=-t)])
    return H_, (f"Fase aus Aussenkante (aussenmass b {A['breite']:.2f} s {A['scheitel']:.2f}, Fotokanten) auf lichte Oeffnung in Tiefe {t:.2f} m "
                + ("(Parallaxe der Innenkante)" if tt else "(ANNAHME 45-Grad-Fase: Tiefe = Gewaendebreite, Innenkante ohne Parallaxe)") + "; ANNAHME: gerade Fase statt Stufe/Profil")


def stirn_innenbogen(koerper, W, x, sb, wa, wv=0.0):
    """BOGEN DER STIRN-INNENSEITE einer Tordurchfahrt (P-D 16.12.2026, Foto 153636: am Ende des Torwegs zeigt das Foto die Gegenoeffnung als Rundbogen,
    das Modell einen Kasten mit gerader Oberkante bzw. nur die lichte Aussenoeffnung). sb = x['innen']['stirn_vorn_bogen'] aus
    durchfahrt_innen_fotos.gegenbogen_messen (Fotokanten von der Gegenseite durch den Torweg, >= 3 einige Fotos, Spreizung, Tiefe trianguliert):
    form/u/breite/kaempfer/scheitel im u-Rahmen dieser Fassade, tiefe ab ihrer Ebene. Gleicher Baustein wie die Aussenoeffnung (bogen_querschnitt + W.prisma):
    Prisma des gemessenen Querschnitts von der gemessenen Tiefe bis zum Kastenbeginn wa (Stirn-Innenflaeche), davor konvexe Huelle zur lichten Oeffnung
    (ANNAHME 45-Grad-Fase wie fase_huelle ohne Parallaxe: Tiefe = halber Breitenunterschied). Nur wenn der Innenbogen groesser als die lichte Oeffnung ist
    (sonst muesste Mauer ergaenzt werden - nicht gebaut, Text). Tiefe tiefer als wa (im Kasten) -> der Kasten reicht schon weiter, nichts zu tun.
    -> (koerper, Beleg-Text oder None)."""
    if not sb or sb.get("breite") is None: return koerper, None
    b, k, s = float(sb["breite"]), float(sb["kaempfer"]), float(sb["scheitel"])
    if b <= x["breite"] + FASE_MIN_M and s <= x["scheitel"] + FASE_MIN_M:
        return koerper, f"Stirn-Innenbogen b {b:.2f} s {s:.2f} nicht groesser als die lichte Oeffnung - nicht gebaut (Mauer ergaenzen waere Erfindung)"
    t = min(float(sb["tiefe"]) + wv, wa); tf = min(max(0.5 * (b - x["breite"]), FASE_MIN_M), max(t, FASE_MIN_M))
    un = x.get("unten", 0.0) - 0.5
    QB = bogen_querschnitt(sb.get("form") or x["form"], b, k, s, un); QI = bogen_querschnitt(x["form"], x["breite"], x["kaempfer"], x["scheitel"], un)
    H_ = M.batch_hull([W.prisma(QB, u=float(sb["u"]), w0=-t - 0.005, w1=-t), W.prisma(QI, u=x["u"], w0=-(t - tf) - 0.005, w1=-(t - tf))])
    koerper = koerper - W.prisma(QB, u=float(sb["u"]), w0=-wa - 0.01, w1=-t) - H_
    return koerper, (f"Stirn-Innenbogen {sb.get('form')} b {b:.2f} k {k:.2f} s {s:.2f} ab Tiefe {t:.2f} bis Kasten {wa:.2f} m aus Fotokanten ({sb.get('quelle')}, "
                     f"{sb.get('n_fotos')} Fotos, {sb.get('spreizung_grad')} Grad); ANNAHME: Uebergang zur lichten Oeffnung 45-Grad-Fase {tf:.2f} m")


def oeffnungen_aus_json(koerper, datei, vor=0.8, gewoelbe=0.5, innenwaende=None):
    """Automatisch erkannte Bogenoeffnungen / Tordurchfahrten (tools/oeffnungen_bogen.py: je Fassade o, d, n und 'oeffnungen' mit form, u, breite, kaempfer, scheitel, unten, tiefe_m)
    in den Koerper schneiden. Nur Eintraege mit gebaut = true (Durchblick im Ebenen-Sweep belegt, Form gegengeprueft). Der Schnitt reicht von 'vor' m vor der Fassadenebene
    (Reliefs, Vorsprung der LoD2-Wand) bis tiefe_m dahinter. Liefert (koerper, belege, z_massiv): z_massiv = hoechster Scheitel (bzw. Innendecke) einer DURCHFAHRT + gewoelbe (ANNAHME 0,5 m Gewoelbestaerke)
    fuer aushoehlen(z_min=...) - das Torgeschoss bleibt massiv, die Durchfahrt oeffnet sich nicht in den Hohlraum; None, wenn keine Durchfahrt gebaut wurde.
    innenwaende (objekt.json, Kettenstufe 'bauplan', 18.11.2026): liegt eine gebaute Nicht-Durchfahrt im u-Bereich einer Innenwand derselben Fassadenrichtung, reicht ihr
    Schnitt bis auf die Innenwandebene (gemessene Tiefe statt der Nischen-ANNAHME) - die Innenwand liegt dann im Bogen frei.
    innen (26.11.2026, tools/durchfahrt_pruefen.py innen_querschnitt): Durchfahrt mit x['innen'] = Bogen nur an den Stirnen (stirn_vorn / stirn_hinten), dazwischen Kasten
    u_links..u_rechts bis zur Decke; hat die Gegenseite eine eigene Durchfahrt zurueck, schneidet sie ihren Stirnbogen selbst. Ohne 'innen': Prisma ueber die ganze Tiefe."""
    import json, os
    if not os.path.exists(datei): return koerper, [], None
    belege = []; z_massiv = None; kp_ = os.path.join(os.path.dirname(os.path.abspath(datei)), "schleife_korrekturen.json"); OJ_ = json.load(open(datei))
    GQ._ANNAHME["oeffnungen_aus_json"] = []                                   # ANNAHME-Register je Bau neu (GQ.schreiben am Ende)
    # Gegenseiten mit EIGENER Durchfahrt zurueck auf diese Fassade (oeffnungen_bogen Fall a/b): deren Stirnbogen schneidet sie selbst
    eigen_ = {(fid_, x_.get("gegen")) for fid_, F_ in OJ_.items() if isinstance(F_, dict) for x_ in F_.get("oeffnungen", []) if x_.get("gebaut") and x_.get("durchfahrt")}
    for fid, F in OJ_.items():
        for x in F.get("oeffnungen", []):
            if not x.get("gebaut"): continue
            # 24.11.2026 (Risiko a, wandlage_fotokanten): Tiefe tiefe_m ab der GESETZTEN Wand - sonst schnitt das f00-Tor (0,6 m) bei Wand -0,32 nur noch 0,28 m ins Mauerwerk
            o, wv_ = wand_gesetzt(kp_, F, z=(x.get("unten", 0.0), x["scheitel"])); W = Wand(o, o + np.array(F["d"], float), aussen=o + np.array(F["n"], float))
            T_ = float(x["tiefe_m"]); iw_ = None
            for iw in (innenwaende or []) if not x.get("durchfahrt") else []:
                A_ = np.asarray(iw["a"], float); t_ = np.asarray(iw["b"], float) - A_; t_ /= np.linalg.norm(t_); n_ = np.asarray(iw["aussen"], float) - A_; n_ = n_ - (n_ @ t_) * t_; n_ /= np.linalg.norm(n_)
                if n_ @ W.n < 0.98: continue
                P_ = o + x["u"] * W.t; uu_ = sorted(float(iw_u) for iw_u in iw["u"]); ux_ = float((P_ - A_) @ t_)
                if uu_[0] <= ux_ <= uu_[1]: T_ = max(T_, float((o - (A_ + float(iw["versatz"]) * n_)) @ n_)); iw_ = iw.get("name")
            QS_ = bogen_querschnitt(x["form"], x["breite"], x["kaempfer"], x["scheitel"], x.get("unten", 0.0) - 0.5); I_ = x.get("innen") if x.get("durchfahrt") else None
            if I_ and I_.get("decke") is not None and I_["u_links"] < x["u"] < I_["u_rechts"] and I_["stirn_vorn"] + I_["stirn_hinten"] < I_["dicke"]:
                # 26.11.2026 (Freiraum-Tor Schwabentor x-1.8y15.3z6.5, Foto 113602: hinter dem Spitzbogen flache Balkendecke + gerade Waende; Prisma ueber 12,3 m liess die
                # Gewoelbezwickel 0,7-0,9 m im Freiraum stehen): Bogen nur an den Stirnen, dazwischen Kasten Innenwand bis Innenwand, Boden bis Decke (tools/durchfahrt_pruefen.py
                # innen_querschnitt). Tiefen ab der Fassadenebene -> ab der gesetzten Wand: -(w + wv_). Ueberlappung 0,01 m nur gegen deckungsgleiche Schnittflaechen.
                wa_, wb_ = I_["stirn_vorn"] + wv_, I_["dicke"] - I_["stirn_hinten"] + wv_
                hinten_eigen_ = (x.get("gegen"), fid) in eigen_          # Gegenseite schneidet ihren eigenen (gemessenen) Stirnbogen -> diesen Bogen dort nicht durchziehen
                G_ = OJ_.get(x.get("gegen")) if hinten_eigen_ else None
                dg_ = float(-(np.array(G_["o"], float) - np.array(F["o"], float)) @ np.array(F["n"], float)) if isinstance(G_, dict) and "o" in G_ else None
                if dg_ and dg_ > 0.5 and float(I_["dicke"]) < 0.9 * dg_:
                    # TOR101 (06.12.2026, Lauf main1206c): innen.dicke aus tiefe_m - 0,6 zurueckgerechnet (Fall a: tiefe_m = Dicke/2 + 0,05) -> 5,29 statt 11,68, Kasten
                    # endete je Seite 2 m vor der Mitte, der hintere Bogen wird hier nicht geschnitten -> 3-m-Pfropfen im Torweg. Innenkasten reicht wie bei richtiger Dicke
                    # bis zur Stirn der Gegenseite (Lage beider Fassaden). Alte Dateien heilen so; neue tragen die Gebaeudedicke (durchfahrt_innen_fotos.torweg_dicke).
                    wb_n_ = dg_ - I_["stirn_hinten"] + wv_
                    print(f"WARNUNG oeffnungen_aus_json {fid}: innen.dicke {I_['dicke']} < Gebaeudedicke {dg_:.2f} (Gegenseite {x.get('gegen')}) - Innenkasten {wb_:.2f} -> {wb_n_:.2f} m (TOR101)")
                    wb_ = wb_n_
                koerper = koerper - W.prisma(QS_, u=x["u"], w0=-wa_ - 0.01, w1=vor) - W.kasten(I_["u_links"], I_["u_rechts"], x.get("unten", 0.0) - 0.5, I_["decke"], -wb_, -wa_)
                koerper, sb_txt_ = stirn_innenbogen(koerper, W, x, I_.get("stirn_vorn_bogen"), wa_, wv_)
                if sb_txt_: x = dict(x, annahmen=list(x.get("annahmen", [])) + [sb_txt_])
                if not hinten_eigen_: koerper = koerper - W.prisma(QS_, u=x["u"], w0=-T_, w1=-wb_ + 0.01)
                tief_ = wb_ if hinten_eigen_ else max(T_, wb_)
                x = dict(x, annahmen=list(x.get("annahmen", [])) + [f"Innen: Kasten u {I_['u_links']:+.2f}..{I_['u_rechts']:+.2f} bis Decke {I_['decke']:.2f}, Bogen nur an den Stirnen "
                                                                      f"({I_['stirn_vorn']:.2f} / {I_['stirn_hinten']:.2f} m) - dichte Wolke; Stirnbogen hinten "
                                                                      + (f"von {x.get('gegen')} selbst" if hinten_eigen_ else "= dieser Bogen (ANNAHME, Gegenseite ohne eigene Durchfahrt)")])
            else:
                koerper = koerper - W.prisma(QS_, u=x["u"], w0=-T_, w1=vor); I_ = None; tief_ = T_
            an_ = [str(a_) for a_ in x.get("annahmen", []) if "ANNAHME" in str(a_)]
            if an_:      # 10.12.2026 TOR132 Fortsetzung: Oeffnung (Tiefe/Querschnitt) aus ANNAHME -> Register art 'leer' (Gegenvariante: zu), Raum = lichter Querschnitt x Schnitttiefe
                GQ.annahme(("Tordurchfahrt" if x.get("durchfahrt") else "Bogenoeffnung") + f" Fassade {fid} u {x['u']:+.2f}", "; ".join(an_)[:300],
                           kaesten=[W.ort(x["u"] - 0.5 * x["breite"], x["u"] + 0.5 * x["breite"], x.get("unten", 0.0), x["scheitel"], -tief_, 0.0)], art="leer",
                           volumen_m3=x["breite"] * (x["scheitel"] - x.get("unten", 0.0)) * tief_, schritt="oeffnungen_aus_json")
            koerper, fase_ = gewaende_fase(koerper, W, x, vor)                     # 06.12.2026 (Paket D, TOR82): Aussenkante in der Wandebene (aussenmass) ist offen, nicht Mauer
            if fase_: x = dict(x, annahmen=list(x.get("annahmen", [])) + [fase_])
            # 30.11.2026 (Blindpruefung Befund 15: Durchfahrt als Tonnengewoelbe, Fotos 113451/113459 zeigen flache Balkendecke): die TIEFENFORM einer Durchfahrt
            # (Decke/Laibung hinter der Stirn) ist nur mit Foto-Messung (tools/durchfahrt_innen_fotos.py -> innen.gestalt_quelle bzw. innen_foto 'gewoelbe') belegt;
            # sonst ist das gebaute Innere eine ANNAHME -> ROT in audit/quellen_veto.json mit Fotoauftrag (keine stille Annahme mehr).
            if x.get("durchfahrt"):
                IF_ = x.get("innen_foto") or {}; gq_ = (I_ or {}).get("gestalt_quelle") or (IF_.get("gestalt_quelle") if IF_.get("art") == "gewoelbe" else None)
                if not GQ.gueltig(gq_)[0]:
                    GQ._AKTIV.append("oeffnungen_aus_json")
                    try: GQ.veto(f"Innenform Tordurchfahrt Fassade {fid} u {x['u']:+.2f}", "annahme_innenform", None, None, "bauteile.oeffnungen_aus_json", seite=fid,
                                 text=("ANNAHME: " + ("Kasten bis Decke aus der dichten Wolke" if I_ else f"Querschnitt {x['form']} durch die ganze Tiefe") + " - nicht aus Fotos gemessen ("
                                       + str(IF_.get("grund") or "durchfahrt_innen_fotos nicht gelaufen") + "); Fotoauftrag: " + str(IF_.get("fotoauftrag") or GQ.fotoauftrag("Innenform Tordurchfahrt", fid))))
                    finally: GQ._AKTIV.pop()
                    x = dict(x, annahmen=list(x.get("annahmen", [])) + ["ROT: Innenform nicht aus Fotos gemessen (audit/quellen_veto.json, Fotoauftrag)"])
                elif I_ and I_.get("annahmen"):                                   # Decke gemessen, Teile (Laibung/Stirntiefe) noch ANNAHME -> auch ROT, eigener Typ
                    GQ._AKTIV.append("oeffnungen_aus_json")
                    try: GQ.veto(f"Innenform Tordurchfahrt Fassade {fid} u {x['u']:+.2f} (Teile)", "annahme_innenform_teil", None, None, "bauteile.oeffnungen_aus_json", seite=fid,
                                 text="; ".join(I_["annahmen"]) + "; Fotoauftrag: " + GQ.fotoauftrag("Laibungen + Stirntiefe Tordurchfahrt", fid))
                    finally: GQ._AKTIV.pop()
            if x.get("form_vorlaeufig"):                                            # 06.12.2026 (Paket D): Durchblick belegt, Bogenform nur aus dem Ebenen-Sweep (oeffnungen_bogen.durchgang_vorlaeufig) -> gebaut, aber ROT
                GQ._AKTIV.append("oeffnungen_aus_json")
                try: GQ.veto(f"Bogenform {'Tordurchfahrt' if x.get('durchfahrt') else 'Bogenoeffnung'} Fassade {fid} u {x['u']:+.2f} vorlaeufig", "form_vorlaeufig", None, None, "bauteile.oeffnungen_aus_json", seite=fid,
                             text="Durchblick in den Fotos belegt (offen gebaut), Form nur aus dem Ebenen-Sweep (" + str(x.get("grund_sweep") or "") + ") - Fotokanten-Form fehlt (oeffnungen_aus_kanten --uebernehmen); Fotoauftrag: " + GQ.fotoauftrag("Bogenkanten Tordurchfahrt frontal", fid))
                finally: GQ._AKTIV.pop()
            if iw_: x = dict(x, tiefe_m=round(T_, 3), annahmen=list(x.get("annahmen", [])) + [f"Tiefe bis Innenwand {iw_} (gemessen, Stufe bauplan)"])
            if x.get("durchfahrt"): z_massiv = max(z_massiv or -1e9, max(x["scheitel"], I_["decke"] if I_ else -1e9) + gewoelbe)   # Torgeschoss massiv ueber Scheitel bzw. Decke
            belege.append(dict(seite="wand", element=("Tordurchfahrt" if x.get("durchfahrt") else "Bogenoeffnung") + f" Fassade {fid} ({x['form']}, automatisch erkannt)",
                               quelle="OWLv2-Bogenkasten als Suchfenster (fassade_parsing.py) -> Ebenen-Sweep ueber die Fotos (fassade_tiefe.py: Durchblick = Fotos in der Wandtiefe nicht deckungsgleich) -> Formfamilie eingepasst (tools/oeffnungen_bogen.py), Fotos " + ", ".join(F.get("fotos", [])[:3]),
                               lichte_breite=x["breite"], kaempfer=x["kaempfer"], scheitel=x["scheitel"], tiefe=x["tiefe_m"], wandlage=round(wv_, 3),
                               # 11.12.2026 (P-J Sued-Torbogen): Bogenform aus Fotokanten je Einzelfoto (oeffnungen_aus_kanten.gestalt_aus_einzelfotos) -> Bauweise vektor_fotomass statt katalog
                               **({"gestalt_quelle": x["gestalt_quelle"]} if x.get("gestalt_quelle") else {}),
                               hinweis="ERKENNUNG, am Bild oeffnungen_<id>.jpg pruefen; " + "; ".join(x.get("annahmen", [])) + (f"; Tiefe ab gesetzter Wand {wv_:+.2f} m" if wv_ else "")))
    A_ = os.path.dirname(os.path.abspath(datei)); GQ.schreiben(os.path.dirname(A_) if os.path.basename(A_) == "audit" else A_, "oeffnungen_aus_json")   # ROT-Eintraege (Innenform-ANNAHME) je Lauf ersetzen
    return koerper, belege, z_massiv


def zylinder_oeffnungen(datei, tiefe=0.7, innen=0.45, nur=None):
    """Schnittkoerper fuer die Oeffnungen eines runden Bauteils aus tools/fassade_zylinder.py (<aus>.json: achse, radius, oeffnungen mit azimut/z0/z1/breite).
    Jeder Schnitt ist ein Quader radial durch den Mantel (von radius - innen bis radius - innen + tiefe). koerper = koerper - zylinder_oeffnungen(...). nur = Liste von Indizes."""
    import json
    J = json.load(open(datei)); ax = J["achse"]; r = J["radius"]; k = None
    for i, o in enumerate(J.get("oeffnungen", [])):
        if nur is not None and i not in nur: continue
        q = M.cube((tiefe, o["breite"], o["z1"] - o["z0"])).translate((r - innen, -o["breite"] / 2, o["z0"])).rotate((0, 0, o["azimut"])).translate((ax[0], ax[1], 0.0)); k = q if k is None else k + q
    return k


def zylinder_tuer_spaet(koerper, datei, nseg=96):
    """30.11.2026 (Befund Tuer f04 Schwabentor auf dem RUNDEN Treppenturm: Kette F1 0,11-0,28, V3 0,378; ebene Orthos sahen die Tuer nicht): Oeffnung + Gewaende aus
    tools/zylinder_oeffnung_mass.py (audit/zylinder_oeffnungen.json, je Foto Zylinder-Abwicklung, Kanten trianguliert ueber den Blickwinkel) als VEKTOR in die
    Zylinderwand - Bauart wie Handmodell V3 (Gewaende-Stueck des Zylindermantels + radial eingeschnittenes Tuerloch), Masse NUR aus den Fotos:
      Gewaende = Zylinderschale bis r_gewaende (Stirn), seitlich g_y0..g_y1, z 0..g_z1 (auf dem Koerper; steht vor, wo der Rundkoerper abgeflacht ist);
      Loch    = Quader y0..y1, z0..z1, von r_blatt (Tuerblatt in der Laibung) nach aussen.
    Rahmen: x = radial entlang der Normale bei az_frontal, y seitlich. Nur Eintraege mit gueltig + gestalt_quelle (>= 3 Fotos). OHNE_ZYLINDER_TUER=1 = alter Stand (rote Probe)."""
    import json, os
    if os.environ.get("OHNE_ZYLINDER_TUER") == "1" or not datei or not os.path.exists(datei): return koerper, []
    J = json.load(open(datei)); ax = J["achse"]; belege = []
    eb_ = portal_eben(os.path.join(os.path.dirname(os.path.abspath(datei)), "fenster_auto.json"))     # 04.12.2026 TOR55: ebenes Portal mit Profil geht vor
    for o in J.get("oeffnungen", []):
        e_ = o.get("ersetzt") or {}
        if e_.get("fassade") and len(e_.get("zone") or []) == 4:
            z_ = [float(v) for v in e_["zone"]]
            if _ist_ersetzt({e_["fassade"]: eb_.get(e_["fassade"], [])}, e_["fassade"], dict(u0=z_[0], u1=z_[1], z0=z_[2], z1=z_[3])):
                belege.append(dict(seite="wand", rolle="bericht", element=f"Zylinder-Oeffnung {o.get('art')} an {o.get('rund_id')} durch ebenes Portal mit Profil ersetzt",
                                   quelle="bauteile.zylinder_tuer_spaet / portal_eben", hinweis="Profil aus triangulierten Fotokanten (absolut, tools/portal_profil.py) statt Abwicklung "
                                   "(Tiefen relativ zum Kreis)")); continue
        need = ZYL_TUER_NOETIG
        if not o.get("gueltig") or not o.get("gestalt_quelle") or any(o.get(k) is None for k in need):
            belege.append(dict(seite="wand", rolle="nicht_gebaut", element=f"Zylinder-Oeffnung {o.get('art')} an {o.get('rund_id')} NICHT gebaut", quelle="bauteile.zylinder_tuer_spaet",
                               hinweis="Mass fehlt/uneinig (zylinder_oeffnung_mass): " + ", ".join(k for k in need if o.get(k) is None))); continue
        rb = float(o["r_blatt"]); rg = float(o.get("r_gewaende") or rb); hh = None; ax_ = o.get("achse") or ax      # KET51 --auto: Achse je Oeffnung (mehrere Rundkoerper)
        T = lambda m_: m_.rotate((0, 0, float(o["az_frontal"]))).translate((ax_[0], ax_[1], 0.0))
        bauart_ = "zylinderschale"
        if o.get("g_y0") is not None and o.get("g_y1") is not None and o.get("g_z1") is not None and rg > rb:
            gy0, gy1, gz = float(o["g_y0"]), float(o["g_y1"]), float(o["g_z1"])
            # KET51 R2 (02.12.2026, Teilbau: Portal unsichtbar, Bestand-Tor 0,727 -> 0,625): die Stirn r_gewaende (1,629) lag HINTER dem Mantel des Rundkoerpers
            # (Scheitel 1,665) - die Zylinderschale ging in der Vereinigung unter. Die Fotos zeigen ein EBENES Werksteinportal, das seitlich vor dem gekruemmten Putz
            # steht (wie loch_gewaende_spaet RUND_VOR, Bestand 26.11.). Bauart dann EBEN: Vorderseite = Scheitel der echten Koerperflaeche im Portal-Umriss
            # (Strahltreffer) + RUND_VOR, hinten bis in den Mantel an den Portalraendern (- Druckmindestmass). Umriss y/z bleibt das Fotomass.
            az_ = math.radians(float(o["az_frontal"])); nn_ = np.array([math.cos(az_), math.sin(az_)]); tt_ = np.array([-math.sin(az_), math.cos(az_)])
            W_ = Wand(np.array(ax_, float), np.array(ax_, float) + tt_, aussen=np.array(ax_, float) + nn_)
            pr_ = [(y_, z_) for y_ in np.linspace(gy0, gy1, 7) for z_ in np.linspace(0.2, gz - 0.05, 5)]
            ws_ = [w_ for w_ in _oberflaeche_w(koerper, W_, pr_, w_von=rg + 3.0) if w_ is not None]
            if len(ws_) >= 5 and max(ws_) >= rg:
                dmin_ = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
                # 04.12.2026 KET55 (TOR55 Tuer f04): die Stirn r_gewaende IST das Fotomass der Portal-Vorderseite (Zylinder-Abwicklung, trianguliert) - der
                # Koerperscheitel + RUND_VOR war keins und lag 0,04-0,2 m vor dem Foto-Portal (gewaende_vorderseite: Portal eben, Putz davor). Jetzt: Vorderseite
                # = Stirn rg, der Rundkoerper davor wird im Portalkasten abgetragen (flaches Portal in gekruemmter Wand). GEWAENDE_VORDERSEITE=0 = alter Stand.
                if os.environ.get("GEWAENDE_VORDERSEITE", "1") != "0" and rg - (min(ws_) - dmin_) > dmin_:
                    xf_ = rg; koerper = koerper - T(M.cube((max(ws_) + 0.3 - xf_, gy1 - gy0, gz)).translate((xf_, gy0, 0.0)))
                else: xf_ = max(ws_) + RUND_VOR
                xb_ = min(xf_, min(ws_)) - dmin_
                koerper = koerper + T(M.cube((xf_ - xb_, gy1 - gy0, gz)).translate((xb_, gy0, 0.0))); bauart_ = "eben"
                hh = dict(y0=gy0, y1=gy1, z1=gz, r=round(xf_, 3), bauart="eben", vorstand_seite=round(xf_ - min(ws_), 3))
            else:
                gw = M.cylinder(gz, rg, rg, nseg) ^ M.cube((rg - rb + 0.3, gy1 - gy0, gz)).translate((rb - 0.3, gy0, 0.0))
                koerper = koerper + T(gw); hh = dict(y0=gy0, y1=gy1, z1=gz, r=rg, bauart="zylinderschale")
            rg = max(rg, hh["r"])
        y0, y1, z0, z1 = float(o["y0"]), float(o["y1"]), float(o["z0"]), float(o["z1"])
        koerper = koerper - T(M.cube((rg + 0.6 - rb, y1 - y0, z1 - z0)).translate((rb, y0, z0)))
        belege.append(dict(seite="wand", element=f"{'Tuer' if o.get('art') == 'tuer' else 'Oeffnung'} im Rundkoerper {o.get('rund_id')} (Vektor): Loch {y1 - y0:.2f} x {z1 - z0:.2f} m, "
                           f"Laibung {rg - rb:.2f} m" + (f", Gewaende {hh['y1'] - hh['y0']:.2f} m breit bis z {hh['z1']:.2f} ({hh.get('bauart')}" + (f", steht seitlich {hh['vorstand_seite']:.2f} m vor" if hh.get('vorstand_seite') else "") + ")" if hh else ", ohne Gewaende (nicht gemessen)"),
                           quelle="tools/zylinder_oeffnung_mass.py: Zylinder-Abwicklung je Foto, Kanten ueber den Blickwinkel trianguliert (Lage frontal + Tiefe); bauteile.zylinder_tuer_spaet",
                           gestalt_quelle=o["gestalt_quelle"], masse=dict(y0=y0, y1=y1, z0=z0, z1=z1, r_blatt=rb, r_gewaende=rg, gewaende=hh, az_frontal=o["az_frontal"])))
    return koerper, belege


SCHLITZ_TIEFE = 0.30    # m Einschnitt hinter den Zylindermantel - nur Fallback; hergeleitet = gemessene Tuerlaibung desselben Rundkoerpers (zylinder_schlitze_spaet)


def zylinder_schlitze_spaet(koerper, datei):
    """30.11.2026 (Blindpruefung Nr. 7: Treppentuermchen ohne Schlitzfenster, V3 hat 6 aus der Mosaik-Abwicklung, Indizes von Hand gewaehlt): Schlitzfenster aus
    tools/zylinder_oeffnung_mass.py --art schlitz (audit/zylinder_schlitze.json: je Foto Abwicklung, Schlitze je Ort, Mehrheit >= 3 Fotos) als VEKTOR-Loch radial
    in den Mantel (Quader von radius - Tiefe nach aussen, Breite/Hoehe/Azimut aus den Fotos). Nur gueltig + gestalt_quelle. OHNE_ZYLINDER_SCHLITZE=1 = rote Probe."""
    import json, os
    if os.environ.get("OHNE_ZYLINDER_SCHLITZE") == "1" or not datei or not os.path.exists(datei): return koerper, []
    J = json.load(open(datei)); ax = J["achse"]; r = float(J["radius"]); belege = []
    # HERLEITUNG Tiefe: gemessene Laibung der Tuer im selben Rundkoerper (zylinder_oeffnungen.json, Blatt gegen Gewaende-Stirn trianguliert) = Mauerlaibung; sonst ANNAHME
    tiefe, t_quelle = SCHLITZ_TIEFE, f"ANNAHME {SCHLITZ_TIEFE} m (keine gemessene Laibung)"
    try:
        for o_ in json.load(open(os.path.join(os.path.dirname(datei), "zylinder_oeffnungen.json"))).get("oeffnungen", []):
            if o_.get("gueltig") and o_.get("rund_id") == J.get("rund_id") and o_.get("laibung_tiefe") and 0.05 <= float(o_["laibung_tiefe"]) <= 1.0:
                tiefe, t_quelle = float(o_["laibung_tiefe"]), f"Laibung {float(o_['laibung_tiefe']):.2f} m der Tuer im selben Rundkoerper (zylinder_oeffnung_mass)"
    except Exception: pass
    for o in J.get("oeffnungen", []):
        if not o.get("gueltig") or not o.get("gestalt_quelle") or o.get("azimut") is None: continue
        b_, z0, z1 = float(o["breite"]), float(o["z0"]), float(o["z1"])
        koerper = koerper - M.cube((tiefe + 0.6, b_, z1 - z0)).translate((r - tiefe, -b_ / 2, z0)).rotate((0, 0, float(o["azimut"]))).translate((ax[0], ax[1], 0.0))
        belege.append(dict(seite="wand", element=f"Schlitzfenster im Rundkoerper {J.get('rund_id')} (Vektor): az {o['azimut']:.1f}, {b_:.2f} x {z1 - z0:.2f} m, z {z0:.2f}",
                           quelle="tools/zylinder_oeffnung_mass.py --art schlitz: Zylinder-Abwicklung je Foto, Schlitze je Ort ueber >= 3 Fotos; bauteile.zylinder_schlitze_spaet",
                           gestalt_quelle=o["gestalt_quelle"], hinweis=f"Einschnitt-Tiefe {t_quelle}; {o['n_fotos']}/{o['gesehen_von']} Fotos einig",
                           schwellen_herleitung=[dict(name="SCHLITZ_TIEFE", wert=tiefe, quelle=t_quelle, annahme=tiefe == SCHLITZ_TIEFE)]))
    return koerper, belege


def _eingriff_nur_in_wand(teil, koerper, W0, d, e, ein, t_ber, z_ber, schritt=0.05):
    """16.12.2026 (P-B, tools/anschlussdach_luecke.py): das verdeckte Eingreifen eines Anbauteils in die Wand (ANNAHME, nur zur Vereinigung) bleibt nur dort, wo
    hinter der Wandebene WIRKLICH Modell ist. Klasse: ein Anbauteil ragt ueber die Wandkante (Traufecke der Fotos ausserhalb der Modellwand) - dann wird der
    erfundene Stummel hinter der Wandebene sichtbar. Wandmaterial im Streifen q in [-ein - schritt, schritt] (q = Abstand vor der Wandebene, Richtung -d) wird
    in Schritten nach vorn geschoben (Spur der Wand laengs der Normalen): Wand liegt etwas zurueck -> Stummel bleibt bis zu ihr (keine Luecke); keine Wand -> weg.
    Leerer koerper (anschlussdach_an_stl, Einzelteil): unveraendert. -> (teil, entferntes Volumen m3)."""
    if koerper.is_empty(): return teil, 0.0
    off = float(-np.dot(d, W0)); vorn, hinten = teil.split_by_plane((-d[0], -d[1], 0.0), off)
    if hinten.is_empty(): return teil, 0.0
    P = lambda t, q, z: (W0 + t * e - q * d + np.array([0, 0, z])).tolist()
    box = M.hull_points([P(t, q, z) for t in t_ber for q in (-ein - schritt, schritt) for z in z_ber])
    K2 = koerper ^ box
    if K2.is_empty(): return vorn, float(hinten.volume())
    n = int(np.ceil((ein + schritt) / schritt)) + 1
    spur = M.batch_boolean([K2.translate(tuple((-s * schritt * d).tolist())) for s in range(n + 1)], OpType.Add)
    bleibt = hinten ^ spur
    return vorn + bleibt, float(hinten.volume() - bleibt.volume())


def anschlussdach_spaet(koerper, datei):
    """13.12.2026 (KET185/KET184, Finder stein1212 Fleck 4 fehlt_kante am Schwabentor-Treppenturm): ANSCHLUSSDACH zwischen dem Kegeldach eines Rundkoerpers und der
    Wand, an die er stoesst - generischer Baustein (Satteldach-Anschluss: First vom Kegel zur Wand, zwei Traufen, Wandanschluss). Masse aus tools/anschlussdach_mass.py
    (audit/anschlussdach.json: First z_B und je Seite Traufe w/z_E an der Wand aus Fotokanten, >= 3 Fotos je Seite, Rueckprojektions-Tor).
    Vektor-Koerper: Querschnitt an der Wand (Traufe L -> First -> Traufe R, Unterseite eben zwischen den Traufen um die Druckdicke darunter) von EIN m in der Wand
    bis zur Achsebene; dort ist jeder Querschnittspunkt seitlich auf den Radius des Rundkoerpers in seiner Hoehe geklemmt (Einbindung in Kegel/Haube).
    Huelle beider Querschnitte. ANNAHMEN im Beleg: Unterseite eben, Eingreifen in die Wand, Kanten gerade. Nur gueltig + gestalt_quelle. OHNE_ANSCHLUSSDACH=1 = rote Probe."""
    import json, os
    if os.environ.get("OHNE_ANSCHLUSSDACH") == "1" or not datei or not os.path.exists(datei): return koerper, []
    J = json.load(open(datei))
    if not J.get("gueltig") or not GQ.gueltig(J.get("gestalt_quelle"))[0]:
        g_ = J.get("grund") or "; ".join(str(d_.get("grund")) for d_ in J.get("daecher", []) if d_.get("grund")) or GQ.gueltig(J.get("gestalt_quelle"))[1]
        return koerper, [dict(seite="dach", rolle="bericht", element="Anschlussdach Rundkoerper -> Wand NICHT gebaut", quelle="tools/anschlussdach_mass.py", hinweis=str(g_)[:400])]
    import anschlussdach_mass as AM
    dmin = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    W0 = np.array(J["wand"]["fuss"] + [0.0]); d = np.array(J["wand"]["d"] + [0.0]); e = np.array(J["wand"]["e"] + [0.0]); Dw = float(J["wand"]["abstand"])
    H_ = dict(kreis=dict(r=J["schaft_profil"][0][1] if J.get("schaft_profil") else J["kegel"]["r_traufe"]), profil=J.get("schaft_profil") or [], dach=J["kegel"]); rk_ = AM.r_koerper(H_)
    (tl, zl), (_, zb), (tr, zr) = J["querschnitt_wand"]
    # DACHHAUT an der Traufe (16.12.2026 P-B): Unterkante der Stirn aus Fotokanten (anschlussdach_mass.traufdicke, Profilschnitt Ober-/Unterkante), nie duenner als
    # das Druckmindestmass; ohne gueltige Messung Druckmindestmass (ANNAHME, Beleg). Unterseite eben zwischen den beiden Traufen (ANNAHME, von aussen unsichtbar).
    TP = J.get("traufprofil") or {}
    hs_ = {k: (max(dmin, float(z_) - float(TP[k]["unterkante_z"])) if (TP.get(k) or {}).get("gueltig") and TP[k].get("unterkante_z") is not None else None) for k, z_ in (("L", zl), ("R", zr))}
    hL, hR = hs_["L"] or dmin, hs_["R"] or dmin
    Q = [(tl, zl), (0.0, zb), (tr, zr), (tr, zr - hR), (tl, zl - hL)]
    P = lambda t, z, q: (W0 + t * e - q * d + z * np.array([0, 0, 1.0])).tolist()
    TE = J.get("tiefe_ecken")                                                                     # nur mit Schalter ANSCHLUSSDACH_OHNE_PROJEKTION: Tiefe der Ecken je Wandnormale d (m), sonst None = unveraendert
    def huelle(Q_):
        wand_q = [P(t, z, -AM.EIN) for t, z in Q_]
        if TE:                                                                                    # Wandkontakt am triangulierten Eckpunkt (ANNAHME): Dachfuss je Ecke auf der Tiefe s der Peilung (+ = hinter der Wand: zusaetzlich EIN eingreifen; - = vor der Wand: Fuss endet am Eckpunkt)
            sk = lambda t: float(TE["L"] if t < 0 else TE["R"] if t > 0 else TE["B"])
            wand_q = [P(t, z, -(sk(t) + (AM.EIN if sk(t) > 0 else 0.0)) if abs(sk(t)) > 1e-6 else -AM.EIN) for t, z in Q_]
        fern = [P(float(np.sign(t) * min(abs(t), max(float(rk_(z)) - 0.01, dmin / 2))), z, Dw) for t, z in Q_]   # an der Achsebene im Rundkoerper (seitlich auf dessen Radius)
        return M.hull_points(wand_q + fern)
    KW = J.get("kehle_wand")
    if KW and len(KW) >= 4:                                                                       # mind. eine Seite Polylinie (gerade beide: 3 Punkte = alte Huelle)
        # KEHLLINIE ALS POLYLINIE (Folgeauftrag 13.12.: geschweiftes Kehlblech): je Abschnitt ein konvexer Streifen (Oberkante = Abschnitt, Unterseite eben wie oben),
        # Vereinigung der Streifen folgt der gemessenen Polylinie (eine Huelle wuerde die Schweifung ueberbruecken)
        zu = lambda t: (zl - hL) + (t - tl) / max(tr - tl, 1e-9) * ((zr - hR) - (zl - hL))
        teil = None
        for (t0, z0), (t1, z1) in zip(KW[:-1], KW[1:]):
            st_ = huelle([(t0, z0), (t1, z1), (t1, min(zu(t1), z1 - dmin)), (t0, min(zu(t0), z0 - dmin))])
            if not st_.is_empty(): teil = st_ if teil is None else teil + st_
        teil = teil if teil is not None else M()
    else:
        teil = huelle(Q)
    if teil.is_empty() or teil.volume() <= 0: return koerper, [dict(seite="dach", rolle="bericht", element="Anschlussdach: Huelle leer (Guard)", quelle="bauteile.anschlussdach_spaet")]
    teil, stummel_ = _eingriff_nur_in_wand(teil, koerper, W0, d, e, AM.EIN + max([0.0] + [float(v) for v in (TE or {}).values()]),   # Tiefe hinter der Wand: EIN + Eckentiefe (ohne Projektion)
                                             (tl - 0.2, tr + 0.2), (min(zl - hL, zr - hR) - 0.1, zb + 0.1))
    v0 = koerper.volume(); koerper = koerper + teil
    S = J["seiten"]
    return koerper, [dict(seite="dach", element=f"Anschlussdach Rundkoerper {J.get('rund_id')} -> Wand (Vektor): First z {zb:.2f}, Traufe L w {-tl:.2f} z {zl:.2f} / R w {tr:.2f} z {zr:.2f}, "
                                                  f"Wand {Dw:.2f} m vor der Achse, +{koerper.volume() - v0:.2f} m3",
                          quelle=f"tools/anschlussdach_mass.py: Wandanschluss/Traufe/First als Hypothesenkanten gegen Bildgradienten, L {S['L']['n_fotos']}/{S['L']['gesehen']} und R {S['R']['n_fotos']}/{S['R']['gesehen']} Fotos, "
                                 f"Einigkeit {S['L']['einigkeit']}/{S['R']['einigkeit']}, Tor {J.get('tor', {}).get('anteil')}; bauteile.anschlussdach_spaet",
                          gestalt_quelle=J["gestalt_quelle"], hinweis="; ".join((J.get("annahmen") or []) + ([f"Eingreifen EIN nur wo Wand dahinter: {stummel_:.3f} m3 Stummel ohne Wand entfernt (tools/anschlussdach_luecke.py)"] if stummel_ > 0 else [])),
                          schwellen_herleitung=[dict(name="anschlussdach_mass.EIN", wert=AM.EIN, quelle="ANNAHME: verdecktes Eingreifen in die Wand", annahme=True),
                                                *[dict(name=f"Dachhaut {k}", wert=round(hs_[k], 4), quelle=f"anschlussdach_mass.traufdicke: Stirn-Unterkante z {TP[k]['unterkante_z']} aus {TP[k]['n_fotos']} Fotos "
                                                       f"(Spreizung {TP[k]['spreizung_grad']} Grad), mind. Druckmindestmass", annahme=False) if hs_[k] is not None else
                                                  dict(name=f"Dachhaut {k}", wert=round(dmin, 4), quelle="Druckmindestmass MINMM x SCALE (traufdicke: " + str((TP.get(k) or {}).get("grund") or "nicht gemessen")[:120] + ")", annahme=True)
                                                  for k in ("L", "R")]])]


def umgang(koerper, ecken, z0, z1, tiefe=0.9, pfosten=4, b=0.24, riegel=0.25, vor=0.08, riegel_oben=None, decke=None, tiefe_gemessen=None, eck_beleg=None, eckpfosten=None):
    """Offener Umgang / Laufgang unter der Traufe eines Turms (GENERISCH): rundum zurueckgesetzte Wand hinter einer Pfostenreihe.
    ecken: Wandecken (x, y) im Umlauf auf Hoehe des Umgangs; z0..z1: Schwelle unten bis Raehm oben (beide 'riegel' hoch, stehen 'vor' vor der Wand);
    dazwischen ist die Wand um 'tiefe' zurueckgesetzt und zwischen 'pfosten' Pfosten je Seite (Eckpfosten mitgezaehlt) offen; 'pfosten' als Liste = Zahl je Kante
    (Kante k = ecken[k] -> ecken[k+1], 24.11.2026: je Wand gezaehlt statt Mehrheit).
    Zu messen: z0, z1, Pfostenzahl (am Foto zaehlen); tiefe, Querschnitte = ANNAHME. Liefert den neuen Koerper.
    06.12.2026 (Paket A2): riegel = Schwellenhoehe, riegel_oben = Raehmhoehe (Standard = riegel); beide auch als Liste je Kante (aus Fotokanten,
    umgang_riegel_aus_kanten). riegel_oben 0 = kein Raehm: der Laufgang ist bis z1 offen (Pfosten tragen die Traufuntersicht).
    06.12.2026 (Paket A3): tiefe auch als Liste je Kante (Rueckwand aus Fotokanten, umgang_ruecksprung_aus_kanten); decke (je Kante oder None) = Oberkante der
    Rueckwand aus Fotokanten - liegt sie ueber z1 - Raehm, reicht der Ausschnitt (und die Pfosten) bis dorthin (Decke innen hoeher als die Traufuntersicht).
    09.12.2026 TOR132 (Lauf kurz_20261209_163803, Nord-Ecke x-7,8 y20,3 z37,1 49 m): tiefe_gemessen (je Kante bool, eigene Rueckwand-Fotokante) - das ECKFELD
    zwischen zwei Rueckwaenden wird nur ausgeschnitten, wenn BEIDE Waende ihre Tiefe selbst messen; sonst endet der Ausschnitt jeder Wand an der Rueckwand des
    Nachbarn (Eckfeld bleibt Mauer, ANNAHME). Vorher schnitt die tiefe Wand (Sued 1,14) quer durch die Ecke in die Nachbarwand (Nord, Tiefe nur ANNAHME 0,55)
    und erfand dort eine 1,14 m breite Oeffnung. None = alter Weg (jedes Eckfeld offen).
    09.12.2026 TOR132 NACHBESSERUNG (Nutzer 23:18 Viewer kurz_20261209_213122: "an den Ecken steht jetzt Wand, es ist aber ein begehbarer Gang"): die Mauer im
    Eckfeld war selbst eine ERFINDUNG (kein Foto zeigt sie; ungesehene Wand nie erfinden). Jetzt: ein Eckfeld wird NUR geschlossen, wenn eck_beleg[i] (Ecke
    ecken[i], zwischen Kante i-1 und i) >= GQ.MIN_FOTOS Fotos die Schliessung belegen; sonst bleibt es OFFEN (Laufgang rundum, wie vor Stufe 3). Auch belegt
    geschlossen wird NUR die Frontschicht (Eckpfeiler UMGANG_PFEILER_W tief, Fotos von aussen sehen nur sie), der Gang dahinter bleibt begehbar.
    tiefe_gemessen schliesst nichts mehr (nur noch Meldung in umgang_aus_json: Eckfeld-Tiefe einer Nachbarwand = ANNAHME, Register).
    10.12.2026 P-A (Fotomass Eckpfosten): eckpfosten = Liste je Ecke i (None oder {kante: (u0, u1)}, u = Abstand ab der Ecke entlang der Kante in die Wand,
    gemessen per tools/foto_mass.py, umgang_eckpfosten_lesen). Ecke mit Eintrag: die beiden Endpfosten der Nachbarkanten entfallen, an ihrer Stelle EIN Eckpfosten
    = Schnitt zweier Streifen (Kante i: u0..u1, Kante i-1: u0..u1 ab der Ecke; ungemessene Kante = bisherige Silhouette -vor..PFOSTEN_T). Ohne Eintrag unveraendert.
    Der Zuschlag (Pfosten, Schwelle, Raehm, Eckpfeiler) kommt nach MASSIV: aushoehlen() hoehlt ihn nicht aus (vorher Hohlkammer ~0,16 x 0,10 m in jedem Eckpfosten)."""
    m = np.mean(np.asarray(ecken, float), axis=0); zus = None; ab = None; pfeiler = None; n_ = len(ecken)
    ep_ = list(eckpfosten) if isinstance(eckpfosten, (list, tuple)) and len(eckpfosten) == n_ else [None] * n_
    wand_ = {}                                                         # je Kante (Wand, Laenge, Pfosten-Unterkante, -Oberkante) fuer die Eckpfosten
    pl = list(pfosten) if isinstance(pfosten, (list, tuple)) and len(pfosten) == len(ecken) else [int(pfosten if np.isscalar(pfosten) else max(pfosten))] * len(ecken)
    je = lambda x: [float(v) for v in x] if isinstance(x, (list, tuple)) and len(x) == len(ecken) else [float(x)] * len(ecken)
    rul = je(riegel); rol = je(riegel if riegel_oben is None else riegel_oben); tl = je(tiefe)
    dl = [None if v is None else float(v) for v in decke] if isinstance(decke, (list, tuple)) and len(decke) == len(ecken) else [None if decke is None else float(decke)] * len(ecken)
    for ki, (a_, b_) in enumerate(zip(ecken, list(ecken[1:]) + [ecken[0]])):
        pfosten_k = max(2, int(pl[ki])); ru, ro = rul[ki], rol[ki]
        mi = 0.5 * (np.asarray(a_, float) + np.asarray(b_, float)); W = Wand(a_, b_, aussen=tuple(2 * mi - m)); L = W.laenge
        zo_ = max(z1 - ro, dl[ki]) if dl[ki] is not None else z1 - ro      # Oberkante des offenen Laufgangs (Decke aus Fotokante, sonst Raehm-Unterkante)
        ua_, ub_ = -0.05, L + 0.05
        c_ = W.kasten(ua_, ub_, z0 + ru, zo_, -tl[ki], vor + 0.3); ab = c_ if ab is None else ab + c_
        # TOR132 Nachbesserung: belegt geschlossene Ecke = nur ECKPFEILER in der Frontschicht (w -EckPF..0, so tief wie die Pfosten), der Gang dahinter bleibt
        # offen (von aussen ungesehen -> nie zumauern). Pfeiler ueber die Eckfeld-Breite (Tiefe des Nachbar-Laufgangs).
        zu_ = eckfeld_geschlossen(eck_beleg, len(ecken)); n_ = len(ecken)
        if zu_[ki]: pf_ = W.kasten(-0.05, tl[(ki - 1) % n_], z0 + ru - 0.02, zo_ + 0.02, -UMGANG_PFEILER_W, 0.0); pfeiler = pf_ if pfeiler is None else pfeiler + pf_
        if zu_[(ki + 1) % n_]: pf_ = W.kasten(L - tl[(ki + 1) % n_], L + 0.05, z0 + ru - 0.02, zo_ + 0.02, -UMGANG_PFEILER_W, 0.0); pfeiler = pf_ if pfeiler is None else pfeiler + pf_
        t_ = W.kasten(-vor, L + vor, z0, z0 + ru, -0.3, vor)
        if ro > 1e-6: t_ = t_ + W.kasten(-vor, L + vor, z1 - ro, z1, -0.3, vor)
        po = (z1 - ro + 0.02) if ro > 1e-6 else z1                    # ohne Raehm: Pfosten bis an die Untersicht (keine Stufe ueber z1)
        if zo_ > z1 - ro + 1e-6: po = zo_ + 0.02                      # Decke hoeher: Pfosten bis an die Decke (sonst haengen sie frei unter dem Ausschnitt)
        for k_ in range(pfosten_k):
            if (k_ == 0 and ep_[ki]) or (k_ == pfosten_k - 1 and ep_[(ki + 1) % n_]): continue   # Endpfosten an gemessener Ecke -> Eckpfosten unten
            u_ = k_ * (L - b) / (pfosten_k - 1); t_ = t_ + W.kasten(u_, u_ + b, z0 + ru - 0.02, po, -PFOSTEN_T, vor - 0.01)
        wand_[ki] = (W, L, z0 + ru - 0.02, po)
        zus = t_ if zus is None else zus + t_
    for ei_ in range(n_):
        if not ep_[ei_]: continue
        kv, kn = (ei_ - 1) % n_, ei_                                    # Kante kv endet an der Ecke, Kante kn beginnt dort
        (Wv, Lv, zuv, pov), (Wn, Ln, zun, pon) = wand_[kv], wand_[kn]
        uv0, uv1 = ep_[ei_].get(kv, (-vor, PFOSTEN_T)); un0, un1 = ep_[ei_].get(kn, (-vor, PFOSTEN_T))
        B_ = max(uv1, un1) + vor + 0.05; zu_, zo_ = min(zuv, zun), max(pov, pon)
        ep_k = Wn.kasten(un0, un1, zu_, zo_, -B_, vor - 0.01) ^ Wv.kasten(Lv - uv1, Lv - uv0, zu_, zo_, -B_, vor - 0.01)
        zus = zus + ep_k
    if pfeiler is not None: zus = zus + pfeiler
    MASSIV.append(zus)                                                 # schlanke Anbauteile massiv lassen (aushoehlen zieht MASSIV vom Hohlraum ab)
    return koerper - ab + zus


PFOSTEN_T = 0.3   # Pfostentiefe hinter der Wandflucht (bauteile.umgang, bisher Literal -0,3; ANNAHME-Querschnitt wie UMGANG_PFEILER_W)


def umgang_eckpfosten_lesen(datei, ecken):
    """Fotomass der Umgang-Eckpfosten (10.12.2026 P-A) aus <objekt>/masstabelle.json konstanten.umgang_eckpfosten:
    {"<seite>|<seite>": {"<seite der Kante>": {"u": [u0, u1], "fotos": n, "protokolle": [...]}}} - Ecke ueber ihr Seitenpaar (umgang_kanten_seiten, z. B. "-x|-y"),
    NICHT ueber den Listenindex (Reihenfolge der Ecken kann wechseln). u = Abstand ab der Ecke entlang der Kante (m), Messung tools/foto_mass.py je Foto.
    GUARD: nur mit >= GQ.MIN_FOTOS Fotos, u0 < u1 und Breite >= Druckmass MINMM (H0); sonst ungenutzt + Meldung. -> (Liste je Ecke oder None, Meldung)."""
    import json, os
    mt = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(datei))), "masstabelle.json")
    try: K_ = (json.load(open(mt)).get("konstanten") or {}).get("umgang_eckpfosten") or {}
    except Exception as e_: return None, "masstabelle nicht lesbar (%s) - Eckpfosten ANNAHME" % type(e_).__name__
    if not K_: return None, ""
    s_ = umgang_kanten_seiten(ecken); n_ = len(ecken); out = [None] * n_; z_ = []
    b_min = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    for i in range(n_):
        kv, kn = (i - 1) % n_, i; e_ = K_.get("|".join(sorted((s_[kv], s_[kn])))) or {}
        for k_ in (kv, kn):
            m_ = e_.get(s_[k_])
            if not isinstance(m_, dict) or "u" not in m_: continue
            u0, u1 = (float(v) for v in m_["u"])
            if int(m_.get("fotos", 0)) < GQ.MIN_FOTOS or not u1 - u0 >= b_min:
                z_.append("Ecke %s Kante %s verworfen (%s Fotos, Breite %.3f m)" % ("|".join(sorted((s_[kv], s_[kn]))), s_[k_], m_.get("fotos"), u1 - u0)); continue
            out[i] = dict(out[i] or {}); out[i][k_] = (u0, u1); z_.append("Eckpfosten %s Kante %s u %.2f..%.2f m (%d Fotos, foto_mass)" % ("|".join(sorted((s_[kv], s_[kn]))), s_[k_], u0, u1, int(m_["fotos"])))
    return (out if any(out) else None), "; ".join(z_)


UMGANG_PFEILER_W = 0.3     # Eckpfeiler-Tiefe = Pfosten-Tiefe (bauteile.umgang Kasten w -0,3..vor, ANNAHME-Querschnitt; Register)


def eckfeld_geschlossen(eck_beleg, n):
    """GUARD (TOR132 Nachbesserung 09.12.2026): je Ecke True nur, wenn eck_beleg[i] eine Zahl >= GQ.MIN_FOTOS ist (Fotos, die die Schliessung zeigen).
    None/fehlend/zu wenige Fotos -> offen (ungesehene Wand nie erfinden)."""
    if not isinstance(eck_beleg, (list, tuple)) or len(eck_beleg) != n: return [False] * n
    return [isinstance(v, (int, float)) and not isinstance(v, bool) and v >= GQ.MIN_FOTOS for v in eck_beleg]


ECKBELEG_DATEI = "umgang_eckbeleg.json"   # Messstufe bauplan_umgang_eckbeleg (tools/umgang_eckbeleg.py), neben audit/umgang_auto.json
ECKBELEG_LAGE_M = 0.05                    # B Ecken der Messung muessen auf diese Lage mit dem Bauplan uebereinstimmen (sonst Messung veraltet -> ignoriert, laut)


def eck_beleg_lesen(datei, ecken):
    """eck_beleg fuer umgang(): aus audit/umgang_eckbeleg.json (Messstufe, eigene Datei statt Anreicherung von umgang_auto.json - TOR103 verlorene
    Anreicherung) nur, wenn deren Ecken mit dem Bauplan uebereinstimmen (<= ECKBELEG_LAGE_M); sonst umgang_auto.json 'eck_beleg' (alt). -> (Liste|None, Meldung)."""
    import json, os
    n = len(ecken); f = os.path.join(os.path.dirname(os.path.abspath(datei)), ECKBELEG_DATEI)
    if os.path.exists(f):
        try: M = json.load(open(f))
        except Exception as e_: return None, "Eckbeleg-Messung %s nicht lesbar (%s) - Eckfelder offen" % (ECKBELEG_DATEI, type(e_).__name__)
        eb, ek = M.get("eck_beleg"), M.get("ecken")
        if not (isinstance(eb, list) and len(eb) == n and isinstance(ek, list) and len(ek) == n):
            return None, "Eckbeleg-Messung ohne Urteil (%s) - Eckfelder offen" % str(M.get("grund") or "eck_beleg fehlt")[:120]
        d = float(np.max(np.linalg.norm(np.asarray(ek, float)[:, :2] - np.asarray(ecken, float)[:, :2], axis=1)))
        if d > ECKBELEG_LAGE_M: return None, "Eckbeleg-Messung VERALTET (Ecken %.2f m verschoben) - ignoriert, Eckfelder offen" % d
        return eb, "Eckbeleg gemessen (%s, %s)" % (ECKBELEG_DATEI, os.path.basename(str(M.get("stl") or "?")))
    J = json.load(open(datei)) if os.path.exists(datei) else {}
    eb = J.get("eck_beleg")
    return (eb if isinstance(eb, list) and len(eb) == n else None), ""


def umgang_eck_messorte(P):
    """Messorte je Ecke fuer die Eckbeleg-Stufe aus umgang_plan P: Eckpfeiler-Prisma (umgang_eckpfeiler) und Eckfeld-Prisma (umgang_eckfelder) im selben
    Hoehenband wie das Register (Schwelle + 5 cm .. Laufgang-Oberkante - 5 cm). -> Liste dict(i, pfeiler, eckfeld) (Ecken mit Band < 0,2 m fehlen)."""
    ecken, n = P["ecken"], len(P["ecken"]); z0, z1 = P["z0"], P["z1"]
    je = lambda x, d=None: [(None if v is None else float(v)) for v in x] if isinstance(x, (list, tuple)) and len(x) == n else [None if (x if x is not None else d) is None else float(x if x is not None else d)] * n
    ru = je(P["ri"]); ro = je(P["ro"], P["ri"]); dl = je(P["dk"]); tl = je(P["tiefe"])
    zo = [max(z1 - ro[i], dl[i]) if dl[i] is not None else z1 - ro[i] for i in range(n)]
    out = []
    for i in range(n):
        j = (i - 1) % n; zl, zh = z0 + max(ru[i], ru[j]) + 0.05, min(zo[i], zo[j]) - 0.05
        if zh - zl < 0.2: continue
        out.append(dict(i=i, pfeiler=umgang_eckpfeiler(ecken, tl, zl, zh)[i], eckfeld=umgang_eckfelder(ecken, tl, zl, zh)[i]))
    return out


def umgang_eckpfeiler(ecken, tiefe, z_lo, z_hi, d=None):
    """Raum des ECKPFEILERS je Ecke ecken[i] (Prisma, Modellrahmen): L-foermige Frontschicht d (UMGANG_PFEILER_W) tief, entlang Kante i so lang wie die Tiefe von
    Kante i-1 und entlang Kante i-1 so lang wie die Tiefe von Kante i - genau das, was umgang(eck_beleg=) bei belegt geschlossener Ecke stehen laesst.
    Fuer die Fotomessung eck_beleg (tools/erfindung_tor.py art voll). -> Liste dict(xy, z)."""
    d = UMGANG_PFEILER_W if d is None else float(d)
    E = np.asarray(ecken, float)[:, :2]; n = len(E); M_ = E.mean(0)
    tl = [float(v) for v in tiefe] if isinstance(tiefe, (list, tuple)) and len(tiefe) == n else [float(tiefe)] * n
    out = []
    for i in range(n):
        C = E[i]; dd = E[(i + 1) % n] - C; dd = dd / max(np.linalg.norm(dd), 1e-9); nn = np.array([dd[1], -dd[0]])
        if (0.5 * (C + E[(i + 1) % n]) - M_) @ nn > 0: nn = -nn
        S, T = tl[(i - 1) % n], tl[i]
        loc = [(0, 0), (S, 0), (S, d), (d, d), (d, T), (0, T)]
        out.append(dict(xy=[[round(float(x), 3) for x in (C + s_ * dd + t_ * nn)] for s_, t_ in loc], z=[round(float(z_lo), 3), round(float(z_hi), 3)]))
    return out


def umgang_eckfelder(ecken, tiefe, z_lo, z_hi, b=0.24, pfosten_tiefe=0.3):
    """Eckfeld-Raum je Ecke ecken[i] (Prisma im Modellrahmen) fuer Register/Tor: das Quadrat, in dem sich die Laufgaenge der Kanten i-1 und i treffen
    (entlang Kante i so breit wie die Tiefe von Kante i-1, nach innen so tief wie Kante i), OHNE den Eckpfosten-Fuss (pfosten_tiefe x pfosten_tiefe, beide
    Eckpfosten b breit stehen darin) - genau der Raum, den ein geschlossenes Eckfeld fuellt und ein offenes leer laesst. -> Liste dict(xy, z)."""
    E = np.asarray(ecken, float)[:, :2]; n = len(E); M_ = E.mean(0)
    tl = [float(v) for v in tiefe] if isinstance(tiefe, (list, tuple)) and len(tiefe) == n else [float(tiefe)] * n
    out = []
    for i in range(n):
        C = E[i]; d = E[(i + 1) % n] - C; d = d / max(np.linalg.norm(d), 1e-9); nn = np.array([d[1], -d[0]])
        if (0.5 * (C + E[(i + 1) % n]) - M_) @ nn > 0: nn = -nn                # nn = nach innen
        S, T, p = tl[(i - 1) % n], tl[i], min(pfosten_tiefe, 0.5 * min(tl[(i - 1) % n], tl[i]))
        loc = [(p, 0), (S, 0), (S, T), (0, T), (0, p), (p, p)]
        out.append(dict(xy=[[round(float(x), 3) for x in (C + s_ * d + t_ * nn)] for s_, t_ in loc], z=[round(float(z_lo), 3), round(float(z_hi), 3)]))
    return out


def eckquader_aus_relief(rel, px, z0, putz_niveau, ecke_links, ecke_rechts, streifen=1.5, innen_ab=2.0, schwelle=0.01, min_hoehe=3.0):
    """ECKQUADERUNG im gebauten Steinrelief erkennen (GENERISCH, 21.11.2026; Grundsatz WANDBILD = BAUPLAN - die Quader SIND schon das Fotorelief von steine_aus_foto.py,
    hier wird nur benannt, was davon an einer Gebaeudeecke steht). rel: Reliefbild (Zeile 0 = oben, Spalte 0 = Wandanfang), px m/Zelle, z0 = Unterkante,
    putz_niveau = Hoehe des glatten Putzes. Stein = |rel - putz_niveau| > schwelle, Anteil je Zelle im 0,5-m-Fenster gemittelt.
    Je Wandende, das eine Gebaeudeecke ist (ecke_links/ecke_rechts): Zeilen, in denen der Randstreifen (streifen m) ueberwiegend Stein ist (>= 50 %) und das
    Wandinnere (ab innen_ab m vom Rand) ueberwiegend Putz (<= 25 %) = Eckquaderzone. Verzahnung: Steinbreite ab der Ecke je Zeile, Wechsel lang/kurz = Quaderlagen.
    Liefert Liste dict(ende, z0, z1, hoehe, lagen, breite_lang, breite_kurz) - nur Zonen >= min_hoehe m."""
    def blur(a, ky, kx):                                     # Mittelwertfenster ky x kx (nur numpy: im Generator-venv ist OpenCV nicht ladbar)
        a = np.asarray(a, np.float64)
        for ax, k_ in ((0, ky), (1, kx)):
            if k_ <= 1: continue
            p_ = np.pad(a, [(k_ // 2, k_ - 1 - k_ // 2) if q == ax else (0, 0) for q in range(2)], mode='edge'); c_ = np.cumsum(p_, axis=ax)
            c_ = np.concatenate([np.zeros_like(np.take(c_, [0], axis=ax)), c_], axis=ax); a = (np.take(c_, range(k_, c_.shape[ax]), axis=ax) - np.take(c_, range(0, c_.shape[ax] - k_), axis=ax)) / k_
        return a
    rel = np.asarray(rel, np.float32); h, w = rel.shape
    if w * px < innen_ab + 0.5: return []
    st = (np.abs(rel - putz_niveau) > schwelle).astype(np.float32)
    k = max(3, int(0.5 / px) | 1); stg = blur(st, k, k)
    ns, ni = int(streifen / px), int(innen_ab / px); erg = []
    for ende, ok in (("anfang", ecke_links), ("ende", ecke_rechts)):
        if not ok: continue
        s_ = stg[:, :ns] if ende == "anfang" else stg[:, w - ns:][:, ::-1]          # Spalte 0 = Ecke
        i_ = stg[:, ni:] if ende == "anfang" else stg[:, :w - ni]
        zeile = (s_.mean(1) >= 0.5) & (i_.mean(1) <= 0.25)
        lz = int(1.0 / px); zi = np.flatnonzero(zeile)
        for a_, b_ in zip(zi[:-1], zi[1:]):                          # Luecken < 1 m schliessen
            if 1 < b_ - a_ <= lz: zeile[a_:b_] = True
        j = 0
        while j < h:
            if not zeile[j]: j += 1; continue
            e = j
            while e < h and zeile[e]: e += 1
            if (e - j) * px >= min_hoehe:
                roh = st[j:e, :ns * 2] if ende == "anfang" else st[j:e, w - 2 * ns:][:, ::-1]
                roh = blur(roh, max(3, int(0.3 / px) | 1), max(3, int(0.3 / px) | 1))
                breite = np.array([(np.argmin(r_ >= 0.5) if (r_ < 0.5).any() else len(r_)) * px for r_ in roh])     # Steinbreite ab der Ecke je Zeile
                b_lang, b_kurz = float(np.percentile(breite, 80)), float(np.percentile(breite, 20)); mitte = 0.5 * (b_lang + b_kurz)
                lagen = int(np.count_nonzero(np.diff((breite > mitte).astype(int)) != 0)) + 1 if b_lang - b_kurz >= 0.15 else 0
                erg.append(dict(ende=ende, z0=round(z0 + (h - e) * px, 2), z1=round(z0 + (h - j) * px, 2), hoehe=round((e - j) * px, 2), lagen=lagen,
                                breite_lang=round(b_lang, 2), breite_kurz=round(b_kurz, 2)))
            j = e
    return erg


def ecken_gesetzt(ecken, korrekturen_json, z=None):
    """Umlauf-Ecken (x, y) eines Bauteils rund um den Koerper (Umgang) auf die GESETZTEN Wandlagen (wandversatz_fassade je Kante, im Hoehenbereich z) verschieben:
    jede Kante parallel um ihren Versatz, neue Ecke = Schnitt der Nachbarkanten (parallele Nachbarn: verschobener Punkt). 24.11.2026 (Risiko b, wandlage_fotokanten:
    Umgang stand 0,32 m vor der zurueckgesetzten Wand). Liefert (ecken_neu, versatz je Kante)."""
    E = np.asarray(ecken, float)[:, :2]; m = E.mean(0); L = []; wvs = []
    for i in range(len(E)):
        a_, b_ = E[i], E[(i + 1) % len(E)]; t_ = (b_ - a_) / np.linalg.norm(b_ - a_); n_ = np.array([t_[1], -t_[0]])
        if (0.5 * (a_ + b_) - m) @ n_ < 0: n_ = -n_
        wv = wandversatz_fassade(korrekturen_json, 0.5 * (a_ + b_), n_, z=z); wvs.append(round(wv, 3)); L.append((a_ + wv * n_, t_))
    neu = []
    for i in range(len(E)):
        (p1, t1), (p2, t2) = L[i - 1], L[i]; A_ = np.array([t1, -t2]).T
        if abs(np.linalg.det(A_)) < 1e-6: neu.append(p2); continue
        s_ = np.linalg.solve(A_, p2 - p1)[0]; neu.append(p1 + s_ * t1)
    return [tuple(float(c) for c in q) for q in neu], wvs


UMGANG_KANTE_DZ = 0.07     # Riegel/Raehm erst ab Druckmindestmass 0,8 mm x 87 (duenner nicht druckbar; Register)
UMGANG_RIEGEL_MAX = 0.5   # Schwelle/Raehm hoechstens 0,5 m hoch (2 x ANNAHME-Querschnitt 0,25): eine Kante weiter innen ist Bruestung/Kopfband/Rueckwand, kein Riegel (Register)
UMGANG_KANTE_W = 0.25      # Fotokante gehoert zur Vorderkante von Schwelle/Raehm, wenn |w - vor| <= 0,25 + 2 sw (Register: Ost-Schwelle 35 Kameras 0,17 hinter vor; Riegeltiefe 0,38 ANNAHME)


def _seite_normale(n):
    """Seitenname (+x/-x/+y/-y) einer waagrechten Aussennormale (wie traufband_kanten.waende_aus_ecken)."""
    ax = int(np.argmax(np.abs(n[:2]))); return ("+" if n[ax] > 0 else "-") + "xy"[ax]


def umgang_riegel_aus_kanten(tbk, ecken, z0, z1, riegel, vor=0.08, min_kam=3):
    """06.12.2026 Paket A2 (Rueckprojektion Ost: Raehm-Unterkante z1 - 0,25 ANNAHME lag mitten im dunklen Laufgang, KEINE Fotokante dort).
    Schwellen- und Raehmhoehe je Kante aus den TRIANGULIERTEN waagrechten Fotokanten der Wand (tools/traufband_kanten.py -> audit/traufband_kanten.json):
      Schwelle = belegte Kante an der Riegel-Vorderflaeche (|w - vor| <= UMGANG_KANTE_W + 2 sw) in z0 + UMGANG_KANTE_DZ .. z0 + min(UMGANG_RIEGEL_MAX, h/2), meiste Kameras;
      Raehm    = ebenso in z1 - min(UMGANG_RIEGEL_MAX, h/2) .. z1 - UMGANG_KANTE_DZ; sieht die Wand >= min_kam Kameras und dort KEINE Kante -> 0 (kein Raehm: offen bis z1).
    Ohne Datei/Wand oder < min_kam Kameras: ANNAHME riegel (alter Weg). -> (riegel_je_kante, raehm_je_kante, notizen)."""
    E = np.asarray(ecken, float)[:, :2]; M_ = E.mean(0); h = z1 - z0; ru, ro, nz = [], [], []
    W = {w.get("seite"): w for w in (tbk or {}).get("waende", [])}
    for i in range(len(E)):
        a_, b_ = E[i], E[(i + 1) % len(E)]; d_ = (b_ - a_) / max(np.linalg.norm(b_ - a_), 1e-9); n_ = np.array([d_[1], -d_[0]])
        if (0.5 * (a_ + b_) - M_) @ n_ < 0: n_ = -n_
        s_ = _seite_normale(n_); w_ = W.get(s_)
        if not w_ or int(w_.get("kameras") or 0) < min_kam:
            ru.append(riegel); ro.append(riegel); nz.append(f"{s_}: keine Fotokanten ({'Wand fehlt' if not w_ else str(w_.get('kameras')) + ' Kameras'}) - Riegel/Raehm {riegel:.2f} ANNAHME"); continue
        def vorn(k):                                               # Tiefe der Kante an der Riegel-Vorderflaeche (w = vor)? mehrdeutige Tiefe: Spanne schneidet das Fenster
            t = UMGANG_KANTE_W + 2 * float(k.get("sw_boot") or k.get("sw") or 0)
            if k.get("tiefe_mehrdeutig") and k.get("w_bereich"): return min(k["w_bereich"]) - t <= vor <= max(k["w_bereich"]) + t
            return abs(float(k["w"]) - vor) <= t
        # TOR132 (09.12.2026): Vorderkante nur, wenn WAAGRECHTE Blicke sie sehen (traufband_kanten.stuetze_eintragen; Sued-Raehm 37,16: 16 waagrechte Kameras Median 0,7 Sigma
        # = keine Kante, Foto od_07 offen bis ~37,6) - sehen >= min_kam waagrechte Kameras sie NICHT, ist es keine Riegel-/Raehmkante; Wahl nach Rueckprojektions-Stuetze
        # (rasterfrei) statt n_kam (Rasterspitzen-Zaehlung, je Rasterphase anders: Nord-Schwelle 36,15 n 20 vs 36,45 n 21).
        def waag_veto(k):
            g = k.get("waagrecht") or {}; return int(g.get("n") or 0) >= min_kam and not g.get("gesehen")
        kk = [k for k in w_.get("kanten", []) if k.get("belegt") and "z" in k and "w" in k and not waag_veto(k) and vorn(k)]
        def beste(lo, hi):
            c = [k for k in kk if lo <= float(k["z"]) <= hi]
            return max(c, key=lambda k: (k.get("stuetze") is not None, float(k.get("stuetze") or 0), int(k.get("n_kam", 0)), -float(k.get("sz", 1)))) if c else None
        hr = min(UMGANG_RIEGEL_MAX, h / 2); ku = beste(z0 + UMGANG_KANTE_DZ, z0 + hr); ko = beste(z1 - hr, z1 - UMGANG_KANTE_DZ)
        ru.append(round(float(ku["z"]) - z0, 3) if ku else riegel); ro.append(round(z1 - float(ko["z"]), 3) if ko else 0.0)
        nz.append(f"{s_} ({w_.get('kameras')} Kameras): Schwelle " + (f"bis {float(ku['z']):.2f} ({ku.get('n_kam')} Kameras)" if ku else f"{riegel:.2f} ANNAHME (keine Kante)")
                  + ", Raehm " + (f"ab {float(ko['z']):.2f} ({ko.get('n_kam')} Kameras)" if ko else f"keiner - keine Fotokante {z1 - hr:.2f}..{z1 - UMGANG_KANTE_DZ:.2f}, offen bis {z1:.2f}"))
    return ru, ro, nz


UMGANG_RUECK_W_MIN = 0.55  # Rueckwand-Kante liegt hinter der Pfosten-/Riegel-Rueckseite (bauteile.umgang: Kasten bis w -0,3) + UMGANG_KANTE_W 0,25 (Register)


def umgang_ruecksprung_aus_kanten(tbk, ecken, z_lo, z_hi, min_waende=2):
    """06.12.2026 Paket A3 (Rueckprojektion Ost a2_ost_alt_neu: gelbe Modell-Innenkante 0,3 m unter/vor der Fotokante; Ruecksprung 0,9 m war ANNAHME).
    RUECKSPRUNGTIEFE und DECKE des Laufgangs je Kante aus den TRIANGULIERTEN Fotokanten (tools/traufband_kanten.py -> audit/traufband_kanten.json):
      Rueckwand-Kante = belegte Kante mit EINDEUTIGER Tiefe (nicht tiefe_mehrdeutig; traufband_kanten markiert auch Kanten, die nur in der Minderheit der
      Rasterphasen erscheinen), w <= -UMGANG_RUECK_W_MIN (hinter Pfosten/Riegel), z_lo <= z <= z_hi; die TIEFSTE (TOR132 09.12.2026, vorher meiste Kameras).
      tiefe = -w, decke = z (Oberkante der hellen Rueckwand unter der dunklen Decke).
    Waende ohne eigene Kante: Median der gemessenen Waende, wenn >= min_waende Waende messen (Laufgang rundum eine Formfamilie) - sonst None (Aufrufer: ANNAHME).
    -> (tiefe_je_kante | None, decke_je_kante | None, notizen, beleg)"""
    E = np.asarray(ecken, float)[:, :2]; M_ = E.mean(0); W = {w.get("seite"): w for w in (tbk or {}).get("waende", [])}; t_, d_, nz, gem = [], [], [], {}
    for i in range(len(E)):
        a_, b_ = E[i], E[(i + 1) % len(E)]; dd = (b_ - a_) / max(np.linalg.norm(b_ - a_), 1e-9); n_ = np.array([dd[1], -dd[0]])
        if (0.5 * (a_ + b_) - M_) @ n_ < 0: n_ = -n_
        s_ = _seite_normale(n_); w_ = W.get(s_) or {}
        c = [k for k in w_.get("kanten", []) if k.get("belegt") and "z" in k and "w" in k and not k.get("tiefe_mehrdeutig")
             and float(k["w"]) <= -UMGANG_RUECK_W_MIN and z_lo <= float(k["z"]) <= z_hi]
        # TOR132 09.12.2026: TIEFSTE eindeutige Kante statt meiste Kameras - eine helle Flaeche, die Fotos bei w hinter einer anderen Kante sehen, beweist,
        # dass der Laufgang mindestens bis dorthin offen ist; die flachere Kante ist Balken/Raehm davor (Sued: 37,39/-0,66 n34 vor 37,78/-1,11 n30).
        k = max(c, key=lambda q: (-float(q["w"]), int(q.get("n_kam", 0)))) if c else None
        t_.append(None if k is None else round(-float(k["w"]), 3)); d_.append(None if k is None else round(float(k["z"]), 3))
        if k is not None: gem[s_] = dict(tiefe=t_[-1], decke=d_[-1], n_kam=k.get("n_kam"), sw=k.get("sw_boot") or k.get("sw"), sz=k.get("sz_boot") or k.get("sz"))
        nz.append(f"{s_}: " + (f"Rueckwand w {float(k['w']):+.2f} bis z {float(k['z']):.2f} ({k.get('n_kam')} Kameras, sw {gem[s_]['sw']})" if k else
                               f"keine eindeutige Rueckwand-Kante (w <= -{UMGANG_RUECK_W_MIN}, z {z_lo:.2f}..{z_hi:.2f})"))
        if k is None:                                                  # TOR132: eigene Sichtgerade statt Median anderer Waende ("jede Seite eigen messen")
            sg = umgang_sichtgerade(w_.get("kanten", []), z_lo, z_hi)
            if sg:
                t_[-1], d_[-1] = sg["tiefe"], sg["decke"]
                nz.append(f"{s_}: ANNAHME Mindesttiefe {sg['tiefe']:.2f} auf der eigenen Sichtgeraden z = {sg['a']:.2f} {sg['m']:+.2f} w ({sg['n']} Kanten {sg['spanne']}, "
                          f"Tiefe entlang der Geraden nicht trennbar) -> Decke {sg['decke']:.2f}; Fotoauftrag: erhoehte Blicke auf diese Wand")
    offen = [i for i, v in enumerate(t_) if v is None]
    if not offen: return t_, d_, nz, gem
    if len(gem) < min_waende:
        return None, None, nz + [f"nur {len(gem)} Waende mit Rueckwand-Kante (< {min_waende}) - Ruecksprung ANNAHME"], gem
    tm = round(float(np.median([v["tiefe"] for v in gem.values()])), 3); dm = round(float(np.median([v["decke"] for v in gem.values()])), 3)
    nz.append(f"ohne eigene Kante und ohne eigene Sichtgerade: ANNAHME Median {len(gem)} Waende tiefe {tm:.2f} / decke {dm:.2f} (Spanne tiefe {min(v['tiefe'] for v in gem.values()):.2f}..{max(v['tiefe'] for v in gem.values()):.2f})")
    return [tm if v is None else v for v in t_], [dm if v is None else v for v in d_], nz, gem


def umgang_kanten_seiten(ecken):
    """Seite (+x/-x/+y/-y, Aussennormale) je Kante ecken[i] -> ecken[i+1], wie in umgang_ruecksprung_aus_kanten."""
    E = np.asarray(ecken, float)[:, :2]; M_ = E.mean(0); out = []
    for i in range(len(E)):
        a_, b_ = E[i], E[(i + 1) % len(E)]; dd = (b_ - a_) / max(np.linalg.norm(b_ - a_), 1e-9); n_ = np.array([dd[1], -dd[0]])
        if (0.5 * (a_ + b_) - M_) @ n_ < 0: n_ = -n_
        out.append(_seite_normale(n_))
    return out


def umgang_sichtgerade(kanten, z_lo, z_hi):
    """TOR132 (09.12.2026, Nord +y Lauf kurz_20261209_151426: 29 Kameras nur von der Strasse): eine Wand ohne eindeutige Rueckwand-Kante kann trotzdem EINE
    Bildkante zeigen, deren Triangulation entlang der Sichtgeraden der Kamerafamilie wandert (Nord: 36,90/-0,30, 37,14/-0,39, 37,32/-0,45, 37,51/-0,51, 37,65/-0,55
    = eine Gerade z = a + m w mit m < 0: tiefer = hoeher, Blick von unten). Die Fotos legen nur diese Gerade fest; jeder Punkt auf ihr sieht von der Strasse gleich aus.
    Gebaut wird der flachste zulaessige Punkt (w = -UMGANG_RUECK_W_MIN, ANNAHME Mindesttiefe) statt des Medians anderer Waende (dessen Linie stuetzen die
    Nordfotos nicht: Kantenanteil 0,10 gegen 0,32 auf der Geraden).
    Kanten: belegt, weder phasen_instabil noch tiefe_mehrdeutig, gleiches Vorzeichen, hinter der Pfostenrueckseite (w < -(UMGANG_RUECK_W_MIN - UMGANG_KANTE_W)),
    z_lo..z_hi; >= 2 Kanten, Ausgleichsgerade mit m < 0 und Rest <= groesste Bootstrap-Streuung sz der Kanten. -> dict(tiefe, decke, a, m, n, spanne) | None."""
    w_max = -(UMGANG_RUECK_W_MIN - UMGANG_KANTE_W); best = None
    for vz in (1, -1):
        c = [k for k in kanten if k.get("belegt") and "z" in k and "w" in k and not k.get("phasen_instabil") and not k.get("tiefe_mehrdeutig")
             and k.get("vorzeichen") == vz and float(k["w"]) < w_max and z_lo <= float(k["z"]) <= z_hi]
        if len(c) < 2: continue
        w = np.array([float(k["w"]) for k in c]); z = np.array([float(k["z"]) for k in c])
        if np.ptp(w) < 1e-6: continue
        m, a = np.polyfit(w, z, 1); rest = float(np.max(np.abs(z - (a + m * w))))
        tol = max(float(k.get("sz_boot") or k.get("sz") or 0) for k in c)
        if m >= 0 or rest > tol: continue
        if best is None or len(c) > best["n"]:
            dk = float(a + m * (-UMGANG_RUECK_W_MIN))
            best = dict(tiefe=round(UMGANG_RUECK_W_MIN, 3), decke=round(dk, 3), a=float(a), m=float(m), n=len(c), spanne="w %.2f..%.2f z %.2f..%.2f" % (w.min(), w.max(), z.min(), z.max()))
    if best and not (z_lo <= best["decke"] <= z_hi): return None
    return best


def umgang_plan(datei, tiefe=0.9):
    """Geometrie-Plan des offenen Umgangs genau so, wie umgang_aus_json ihn baut (10.12.2026 TOR132 Fortsetzung: die Messstufe tools/umgang_eckbeleg.py
    braucht dieselben Ecken/Tiefen/Hoehen, ohne zu bauen). -> dict(ok=True, J, z0, z1, p, pk, ri, ro, dk, tg, tiefe, ecken, wvs, t_quelle) oder dict(ok=False, belege=[...])."""
    import json, os
    if not os.path.exists(datei): return dict(ok=False, belege=[])
    J = json.load(open(datei))
    if not J.get("gefunden"):
        return dict(ok=False, belege=[dict(seite="wand", element="Laufgang unter der Traufe NICHT gebaut", quelle="bauteile.umgang_aus_json; " + os.path.basename(datei), hinweis=str(J.get("grund", ""))[:200])])
    z0, z1, p = float(J["z0"]), float(J["z1"]), int(J["pfosten_je_seite"])
    # Paket A 06.12.2026: Turm-Massliste (tools/turm_vektor.py) setzt den Wandkopf auf die Untersicht der Traufe, wenn die Umgang-Zeilenkante > 1 Stirn darunter liegt
    # (umgang_oben) - der offene Laufgang reicht dann bis unter die Traufe, sonst stuende zwischen z1 und Wandkopf eine volle Wand (statt vorher des Keils).
    try:
        import turm_vektor as _TV
        _T = _TV.aktiv(os.path.dirname(os.path.dirname(os.path.abspath(datei))))
        _uo = (_T or {}).get("umgang_oben") or {}
        if _uo.get("z") and float(_uo["z"]) > z1:
            J.setdefault("annahmen", []).append("Oberkante bis unter die Traufe %.2f (turm_massliste umgang_oben; Zeilenkante z1 %.2f = Kopfband/Riegel)" % (float(_uo["z"]), z1))
            z1 = float(_uo["z"])
    except Exception as e_:
        J.setdefault("annahmen", []).append("turm_massliste nicht lesbar (%s) - z1 aus umgang_auto.json" % type(e_).__name__)
    h = z1 - z0
    if h < 0.5 or p < 2 or len(J.get("ecken") or []) < 3:
        return dict(ok=False, belege=[dict(seite="wand", element="Laufgang unter der Traufe NICHT gebaut", quelle="bauteile.umgang_aus_json", hinweis="Zone %.2f m / %d Pfosten / Ecken ungueltig" % (h, p))])
    ri = min(0.25, 0.2 * h)
    ecken, wvs = ecken_gesetzt(J["ecken"], os.path.join(os.path.dirname(os.path.abspath(datei)), "schleife_korrekturen.json"), z=(z0, z1))
    pk = J.get("pfosten_kanten"); pk = [int(x) for x in pk] if isinstance(pk, list) and len(pk) == len(ecken) and all(int(x) >= 2 for x in pk) else p   # je Kante (24.11.2026), alt: Mehrheit
    ro = None; tb_ = os.path.join(os.path.dirname(os.path.abspath(datei)), "traufband_kanten.json")       # 06.12.2026 Paket A2: Riegel/Raehm aus Fotokanten
    if os.path.exists(tb_):
        try:
            ri, ro, nz_ = umgang_riegel_aus_kanten(json.load(open(tb_)), ecken, z0, z1, ri); J.setdefault("annahmen", []).append("Riegel/Raehm aus traufband_kanten: " + "; ".join(nz_))
        except Exception as e_:
            ro = None; ri = min(0.25, 0.2 * h); J.setdefault("annahmen", []).append("traufband_kanten.json nicht lesbar (%s) - Riegel/Raehm ANNAHME" % type(e_).__name__)
    dk = None; tg = None; t_quelle = "ANNAHME: Ruecksprung %.2f m" % tiefe                             # 06.12.2026 Paket A3: Ruecksprung/Decke aus Fotokanten
    if os.path.exists(tb_):
        try:
            import turm_vektor as _TV2
            tl_, dl_, nzr, gem_ = umgang_ruecksprung_aus_kanten(json.load(open(tb_)), ecken, z0 + UMGANG_KANTE_DZ, z1 + _TV2.STIRN_MAX)     # Band wie turm_vektor.massliste
            if tl_ is not None:
                J["annahmen"] = [a_ for a_ in J.get("annahmen", []) if "Ruecksprungtiefe" not in a_]      # alte ANNAHME-Zeile aus umgang_aus_fotos gilt nicht mehr
                tiefe, dk = tl_, dl_; t_quelle = "Ruecksprung %s m / Decke %s aus traufband_kanten (%s)" % ("/".join("%.2f" % x for x in tl_), "/".join("%.2f" % x for x in dl_), "; ".join(nzr))
                tg = [s_ in gem_ for s_ in umgang_kanten_seiten(ecken)]                                    # TOR132: welche Wand misst ihre Rueckwand selbst
                ez = [i for i in range(len(tg)) if not (tg[i] and tg[i - 1])]
                if ez: t_quelle += "; Eckfeld offen an Ecke %s (Tiefe einer Nachbarwand nicht selbst gemessen = ANNAHME; Schliessung nur mit >= %d Fotos Beleg, keiner vorhanden)" % (",".join(str(i) for i in ez), GQ.MIN_FOTOS)
            else: t_quelle += " (" + "; ".join(nzr) + ")"
        except Exception as e_:
            t_quelle += " (Ruecksprung aus traufband_kanten nicht lesbar: %s)" % type(e_).__name__
    return dict(ok=True, J=J, z0=z0, z1=z1, p=p, pk=pk, ri=ri, ro=ro, dk=dk, tg=tg, tiefe=tiefe, ecken=ecken, wvs=wvs, t_quelle=t_quelle)


def umgang_aus_json(koerper, datei, tiefe=0.9):
    """Offener Umgang aus der Kettenstufe 'bauplan' (tools/umgang_aus_fotos.py -> audit/umgang_auto.json: z0, z1, pfosten_je_seite, ecken). Baut nur bei gefunden=true.
    Schwelle/Raehm hoechstens 1/5 der Zonenhoehe (ANNAHME Querschnitt), Ruecksprung 'tiefe' = ANNAHME, ausser traufband_kanten.json misst die Rueckwand (umgang_ruecksprung_aus_kanten, 06.12.2026 Paket A3). VOR aushoehlen aufrufen (die Hohlraumschale folgt dem Ruecksprung).
    Liefert (koerper, belege)."""
    import os
    P_ = umgang_plan(datei, tiefe)
    if not P_["ok"]: return koerper, P_["belege"]
    J, z0, z1, p, pk, ri, ro, dk, tg, tiefe, ecken, wvs, t_quelle = (P_[k] for k in ("J", "z0", "z1", "p", "pk", "ri", "ro", "dk", "tg", "tiefe", "ecken", "wvs", "t_quelle"))
    eb, eb_z = eck_beleg_lesen(datei, ecken)                                                   # Fotos je Ecke, die eine Schliessung zeigen (Messstufe umgang_eckbeleg)
    if eb_z: t_quelle += "; " + eb_z
    epf, epf_z = umgang_eckpfosten_lesen(datei, ecken)                                         # 10.12.2026 P-A: Eckpfosten-Breite/Lage aus foto_mass (masstabelle)
    if epf_z: t_quelle += "; " + epf_z
    zu = eckfeld_geschlossen(eb, len(ecken))
    t_quelle += "; Eckfelder: " + ", ".join("Ecke %d %s" % (i, ("geschlossen (%d Fotos Beleg)" % eb[i]) if zu[i] else ("offen (Schliessung %s Fotos < %d)" % (eb[i] if eb else "ohne", GQ.MIN_FOTOS)))
                                            for i in range(len(ecken)))
    koerper = umgang(koerper, [tuple(e) for e in ecken], z0, z1, tiefe=tiefe, pfosten=pk, riegel=ri, riegel_oben=ro, decke=dk, tiefe_gemessen=tg, eck_beleg=eb, eckpfosten=epf)
    umgang_annahmen_registrieren(ecken, tiefe, z0, z1, ri, ro, dk, tg, eb)                    # TOR132 Nachbesserung: ANNAHME-Register (tools/erfindung_tor.py)
    if os.path.basename(os.path.dirname(os.path.abspath(datei))) == "audit":                     # nur im Objekt-Audit schreiben (Tests mit losen Dateien: kein Rest)
        try: GQ.schreiben(os.path.dirname(os.path.dirname(os.path.abspath(datei))), "umgang_aus_json")
        except Exception as e_: t_quelle += "; ANNAHME-Register nicht geschrieben (%s)" % type(e_).__name__
    if any(wvs): J.setdefault("annahmen", []).append("Ecken auf gesetzte Wandlage verschoben (Kanten %s m, bauteile.ecken_gesetzt)" % ", ".join("%+.2f" % w_ for w_ in wvs))
    wz = "; ".join("%s: %s Pfosten, innen u %s (%d Fotos)" % (w["id"], w["pfosten"], w.get("pfosten_u_konsens"), w.get("pfosten_fotos", 0)) for w in J.get("waende", []) if w.get("pfosten"))
    return koerper, [dict(seite="wand", gestalt_quelle=GQ.messung("umgang_aus_fotos", n_fotos=_n_fotos(J.get("fotos_gut")), z0=z0, z1=z1, pfosten=p),   # 30.11.2026 BAUWEISE: Zone/Pfosten aus Fotos
                          element="Umgang unter der Traufe (offener Laufgang, Pfosten je Seite %s)" % (pk if isinstance(pk, list) else p), quelle="Kettenstufe bauplan: tools/umgang_aus_fotos.py (%d Fotos, Zone aus Bildkanten, Pfosten gezaehlt) -> bauteile.umgang" % J.get("fotos_gut", 0),
                          umgang_z0=z0, umgang_z1=z1, pfosten_je_seite=p, hinweis="%s, Schwelle/Raehm %s m, Pfosten 0,24 m (ANNAHME); %s; " % (t_quelle, ("%.2f" % ri) if np.isscalar(ri) else "/".join("%.2f" % x for x in ri), wz) + "; ".join(J.get("annahmen", [])))]


def umgang_annahmen_registrieren(ecken, tiefe, z0, z1, riegel, riegel_oben, decke, tiefe_gemessen, eck_beleg, schritt="umgang_aus_json"):
    """ANNAHME-Register des Umgangs (GQ.annahme, TOR132 Nachbesserung): je offenem Eckfeld, dessen Tiefe aus einer ANNAHME kommt (Nachbarwand misst nicht selbst),
    und je Wand mit ANNAHME-Ruecksprung eine Zeile art 'mass' mit Prisma (Ort fuer Fotoauftrag; OFFEN ist die Regel-Rueckfallform "ungesehene Wand nie erfinden",
    keine Erfindung von Material - das Erfindungs-Tor zaehlt 'mass' als nicht pruefbar). Material ohne Beleg (art voll) entsteht hier nicht mehr (eckfeld_geschlossen).
    Ruecksprung gemessen = tiefe_gemessen[i] True; ohne Angabe gilt jede Wand als ANNAHME. -> Liste der Eintraege."""
    n = len(ecken); GQ._ANNAHME[schritt] = []
    tl = [float(v) for v in tiefe] if isinstance(tiefe, (list, tuple)) and len(tiefe) == n else [float(tiefe)] * n
    ru = [float(v) for v in riegel] if isinstance(riegel, (list, tuple)) and len(riegel) == n else [float(riegel)] * n
    ro = [float(v) for v in riegel_oben] if isinstance(riegel_oben, (list, tuple)) and len(riegel_oben) == n else [float(riegel if riegel_oben is None else riegel_oben)] * n
    dl = [None if v is None else float(v) for v in decke] if isinstance(decke, (list, tuple)) and len(decke) == n else [None if decke is None else float(decke)] * n
    zo = [max(z1 - ro[i], dl[i]) if dl[i] is not None else z1 - ro[i] for i in range(n)]
    tg = list(tiefe_gemessen) if isinstance(tiefe_gemessen, (list, tuple)) and len(tiefe_gemessen) == n else [False] * n
    zu = eckfeld_geschlossen(eck_beleg, n); seiten = umgang_kanten_seiten(ecken); out = []
    for i in range(n):
        j = (i - 1) % n; zl, zh = z0 + max(ru[i], ru[j]) + 0.05, min(zo[i], zo[j]) - 0.05
        if zh - zl < 0.2: continue
        k = umgang_eckfelder(ecken, tl, zl, zh)[i]; vol = tl[i] * tl[j] * (zh - zl)
        if not zu[i] and not (tg[i] and tg[j]):
            out.append(GQ.annahme("Umgang Eckfeld Ecke %d (%s/%s)" % (i, seiten[j], seiten[i]), "Eckfeld offen, Tiefe %s nicht selbst gemessen (ANNAHME)" %
                                  "/".join(s_ for s_, g_ in ((seiten[j], tg[j]), (seiten[i], tg[i])) if not g_), kaesten=[k], art="mass", volumen_m3=vol, schritt=schritt))
    for i in range(n):
        if tg[i]: continue
        E = np.asarray(ecken, float)[:, :2]; A_, B_ = E[i], E[(i + 1) % n]; d = (B_ - A_) / max(np.linalg.norm(B_ - A_), 1e-9); M_ = E.mean(0)
        nn = np.array([d[1], -d[0]]); nn = -nn if (0.5 * (A_ + B_) - M_) @ nn > 0 else nn; L = float(np.linalg.norm(B_ - A_))
        s0, s1 = tl[(i - 1) % n] + 0.3, L - tl[(i + 1) % n] - 0.3; zl, zh = z0 + ru[i] + 0.05, zo[i] - 0.05
        if s1 - s0 < 0.5 or zh - zl < 0.2: continue
        q = [A_ + s0 * d + 0.3 * nn, A_ + s1 * d + 0.3 * nn, A_ + s1 * d + tl[i] * nn, A_ + s0 * d + tl[i] * nn]
        out.append(GQ.annahme("Umgang Laufgang %s" % seiten[i], "Ruecksprung %.2f m ohne eigene Rueckwand-Fotokante (ANNAHME)" % tl[i],
                              kaesten=[dict(xy=[[round(float(c), 3) for c in p_] for p_ in q], z=[round(zl, 3), round(zh, 3)])], art="mass",
                              volumen_m3=(s1 - s0) * (tl[i] - 0.3) * (zh - zl), schritt=schritt))
    return out


def laube(koerper, W, boegen, tiefe, decke, pfeiler_tiefe=0.8, u0=None, u1=None, vor=0.8, unten=-0.5, stirn=(), frei=None):
    """OFFENE LAUBE / ARKADENHALLE hinter einer Bogenreihe (GENERISCH, 17.11.2026 Kaufhaus: "Arkaden nur 10 cm Ruecksprung").
    W: Wand der Bogenreihe (Aussenflaeche w = 0). boegen: Liste dict(u, breite, kaempfer, scheitel, form) mit LICHTEN Massen der Oeffnungen (form 'rund'|'stich'|'spitz'|'korb');
    jede Oeffnung wird von 'vor' m vor der Wand (Reliefplatten davor fallen mit) bis knapp hinter die Pfeilerflucht (pfeiler_tiefe) geschnitten.
    Halle: Quader u0..u1 (Standard: aeusserste Bogenkanten), w = -tiefe .. -pfeiler_tiefe, z = unten .. decke (flache Decke = ANNAHME statt Gewoelbe).
    stirn: Bogenoeffnungen in Stirnwaenden, je (Wand2, dict wie boegen + 'durch' = Schnitttiefe hinter Wand2, Standard 1,5 m).
    Zu messen: Bogenlagen und -masse (entzerrtes Frontfoto, tools/wand_ortho.py, 2 Fotos deckungsgleich), Zahl am Foto (foto_zaehlung.py), Hallentiefe (Ebenen-Sweep durch die Boegen).
    ANNAHME meist: pfeiler_tiefe, decke. Liefert (koerper, schnittkoerper).
    frei = (u0, u1, z1[, w_hinten]) oder Liste davon: Pfeilerzone u0..u1 unterhalb z1 (Kaempfer) freiraeumen (bis w_hinten, Standard ganz), von vor bis hinter die Pfeilerflucht - fuer freistehende Saeulen statt Wandpfeiler
    (17.11.2026 Runde 2: Foto zeigt runde Saeulen; die Saeulen selbst mit saeule() NACH aushoehlen addieren)."""
    sch = None
    for b in boegen:
        k = W.prisma(bogen_querschnitt(b.get("form", "rund"), b["breite"], b["kaempfer"], b["scheitel"], unten), u=b["u"], w0=-pfeiler_tiefe - 0.05, w1=vor); sch = k if sch is None else sch + k
    u0 = min(b["u"] - b["breite"] / 2 for b in boegen) if u0 is None else u0; u1 = max(b["u"] + b["breite"] / 2 for b in boegen) if u1 is None else u1
    sch = sch + W.kasten(u0, u1, unten, decke, -tiefe, -pfeiler_tiefe)
    for W2, b in stirn:
        sch = sch + W2.prisma(bogen_querschnitt(b.get("form", "rund"), b["breite"], b["kaempfer"], b["scheitel"], unten), u=b["u"], w0=-float(b.get("durch", 1.5)), w1=vor)
    for f_ in ([frei] if frei and np.isscalar(frei[0]) else (frei or ())):     # je Kasten (u0, u1, z1[, w_hinten]); w_hinten Standard = hinter der Pfeilerflucht
        sch = sch + W.kasten(f_[0], f_[1], unten, f_[2], f_[3] if len(f_) > 3 else -pfeiler_tiefe - 0.05, vor)
    return koerper - sch, sch


def laube_aus_wandbild(koerper, innenwaende, datei, pfeiler_tiefe=0.8, vor=0.8, klassen=("bogen", "tor", "tuer"), min_b=1.0, min_h=1.8, boden=1.0):
    """LAUBE / HALLE AUS DEM WANDBILD FREILEGEN (18.11.2026, Ziel H0 von null L2; Grundsatz WANDBILD = BAUPLAN). Kette: innenwaende (objekt.json, tools/innenwaende_finden.py:
    Ebenen-Sweep sieht durch grosse bodennahe Oeffnungen eine Flaeche 'versatz' m hinter der Aussenwand) + Oeffnungen der AUSSENWAND aus dem feinen Wandbild
    (datei = audit/oeffnungen_aussen.json von tools/oeffnungen_wandbild.py: Umriss je Oeffnung aus Bildkanten). Je Innenwand:
      Bogenoeffnungen = Bildumriss jeder grossen, bodennahen Oeffnung (klassen, >= min_b x min_h m, Unterkante <= Innenwand-z0 + boden) mit Mitte im u-Bereich der Innenwand,
      als Prisma von 'vor' m vor der Wand (Reliefplatten fallen mit) bis hinter die Pfeilerflucht; Gestalt NUR aus dem Bild, kein Katalogbogen;
      Halle = Quader u = Huelle der Umrisse, z = tiefste Umriss-Unterkante (ANNAHME ebener Boden) .. max(Innenwand-z1, hoechster Scheitel + 5 cm) (ANNAHME flache Decke),
      w = Innenwandebene (gemessen) .. -pfeiler_tiefe (ANNAHME 0,8 m wie laube(); hoechstens halbe Hallentiefe).
    VOR oeffnungen_aus_wandbild(nur_frei) der Innenwand-Oeffnungen und VOR aushoehlen aufrufen (die Innenwand liegt dann frei, die Hohlraumschale folgt der Halle).
    Liefert (koerper, belege). Ohne passende Oeffnung bleibt die Innenwand verdeckt (Beleg mit Grund)."""
    import json, os
    if not innenwaende or not os.path.exists(datei): return koerper, []
    FA = json.load(open(datei)); belege = []
    for iw in innenwaende:
        F = FA.get(iw.get("fassade"))
        if not F: belege.append(dict(seite="wand", element="Innenwand %s: Laube NICHT freigelegt" % iw.get("name"), quelle="bauteile.laube_aus_wandbild", hinweis="Fassade %s fehlt in %s" % (iw.get("fassade"), os.path.basename(datei)))); continue
        # 24.11.2026 (Risiko b, wandlage_fotokanten): Pfeilertiefe ab der GESETZTEN Aussenwand; die Innenwandebene w_iw bleibt absolut (gemessen) und wird gegen die neue Wand gerechnet
        o, _ = wand_gesetzt(os.path.join(os.path.dirname(os.path.abspath(datei)), "schleife_korrekturen.json"), F, z=tuple(float(x) for x in iw["z"]) if iw.get("z") else None)
        W = Wand(o, o + np.array(F["d"], float), aussen=o + np.array(F["n"], float)); s = -1.0 if W.spiegel else 1.0
        A_ = np.asarray(iw["a"], float); t_ = np.asarray(iw["b"], float) - A_; t_ /= np.linalg.norm(t_)
        n_ = np.asarray(iw["aussen"], float) - A_; n_ = n_ - (n_ @ t_) * t_; n_ /= np.linalg.norm(n_)
        if n_ @ W.n < 0.98: belege.append(dict(seite="wand", element="Innenwand %s: Laube NICHT freigelegt" % iw.get("name"), quelle="bauteile.laube_aus_wandbild", hinweis="Innenwand nicht parallel zur Fassade")); continue
        w_iw = float(((A_ + float(iw["versatz"]) * n_) - o) @ W.n); du = float((A_ - o) @ W.t)      # Innenwandebene und u-Versatz im Fassadenrahmen
        iu = sorted(float(x) + du for x in iw["u"]); iz = [float(x) for x in iw["z"]]
        pt = min(pfeiler_tiefe, 0.5 * abs(w_iw)); sch = None; gew = []
        for e in F.get("oeffnungen", []):
            if e.get("flach") or not e.get("umriss") or e["klasse"] not in klassen: continue
            U = [p_[0] for p_ in e["umriss"]]; Z_ = [p_[1] for p_ in e["umriss"]]
            if max(U) - min(U) < min_b or max(Z_) - min(Z_) < min_h or min(Z_) > iz[0] + boden: continue
            if not iu[0] <= 0.5 * (min(U) + max(U)) <= iu[1]:
                # 18.11.2026 (Kaufhaus gk2: 4. Laubenbogen u 4,96..8,90 offen 5,2 m tief, Innenwand-Kern endete bei u 4,73): angrenzendes Joch mitnehmen, wenn die Sweep-Tiefe passt
                luecke = max(iu[0] - max(U), min(U) - iu[1])
                if not (e["klasse"] == "bogen" and e.get("tiefe") is not None and luecke <= 1.5 and float(e["tiefe"]) >= 0.8 * abs(w_iw)): continue
                e = dict(e, angrenzend=True)
            P = [[s * u, z] for u, z in e["umriss"]]
            if sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) < 0: P = P[::-1]
            k = M.extrude(CrossSection([P]), pt + 0.05 + vor).translate((0, 0, -pt - 0.05)).transform(W.matrix(0)); sch = k if sch is None else sch + k
            gew.append((e["klasse"] + (" (ANNAHME angrenzendes Joch, Tiefe %.1f m aus Sweep-Karte)" % float(e["tiefe"]) if e.get("angrenzend") else ""), min(U), max(U), min(Z_), max(Z_)))
        if not gew:
            belege.append(dict(seite="wand", element="Innenwand %s: Laube NICHT freigelegt" % iw.get("name"), quelle="bauteile.laube_aus_wandbild; " + os.path.basename(datei), hinweis="keine grosse bodennahe Oeffnung mit Bildumriss im u-Bereich %.2f..%.2f" % tuple(iu))); continue
        ua, ub = min(g[1] for g in gew), max(g[2] for g in gew); za = min(g[3] for g in gew); zb = max(iz[1], max(g[4] for g in gew) + 0.05)
        sch = sch + W.kasten(ua, ub, za, zb, w_iw, -pt); koerper = koerper - sch
        belege.append(dict(seite="wand", element="Laube vor Innenwand %s: %d Oeffnungen aus dem Wandbild + Halle %.2f m tief" % (iw.get("name"), len(gew), -w_iw),
                           quelle="bauteile.laube_aus_wandbild: Umrisse aus dem feinen Wandbild der Fassade %s (%s), Hallentiefe = Innenwand %s (%s)" % (iw["fassade"], os.path.basename(datei), iw.get("name"), str(iw.get("quelle", ""))[:120]),
                           hinweis="ANNAHME: Pfeilertiefe %.2f m, ebener Boden z %.2f, flache Decke z %.2f; Oeffnungen " % (pt, za, zb) + "; ".join("%s u %.2f..%.2f z %.2f..%.2f" % g for g in gew)))
    return koerper, belege


def saeule(W, u, w, z0, z1, d, basis=None, kapitell=None, nseg=40):
    """RUNDE SAEULE mit Basis und Kapitell (GENERISCH, 17.11.2026 Kaufhaus-Laube Runde 2). Achse bei Wandkoordinaten (u, w) der Wand W, Schaft z0..z1, Durchmesser d.
    basis = dict(z1, breite, form='quadrat'|'rund', wulst=0.06): Plinthe z0..z1 (quadratisch = Kanten parallel zur Wand), darauf ein Wulst (Ring halbe Hoehe 'wulst',
    Durchmesser zwischen Schaft und Plinthe) als Uebergang. kapitell = dict(z0, z1, d_oben): Aufweitung (Kegelstumpf) vom Schaft auf d_oben - an der Laube laufen dort
    die Bogenprofile aus. Zu messen: Achse (Triangulation der Silhouettenmitte in >= 2 Fotos, foto_mass --tri2d), d (Silhouette am entzerrten Bild in der Achsebene),
    Plinthe Breite/Hoehe, Beginn der Aufweitung; Zahl am Foto. Liefert den Saeulenkoerper (z0 nicht unter die Modellunterkante legen: der Pruefstand setzt z = 0 dort)."""
    x, y, _ = W.punkt(u, 0.0, w); zs = (basis or {}).get("z1", z0); k = M.cylinder(z1 - zs + 0.02, d / 2, d / 2, nseg).translate((x, y, zs - 0.01))
    if basis:
        b = basis["breite"]
        k = k + (W.kasten(u - b / 2, u + b / 2, z0, basis["z1"], w - b / 2, w + b / 2) if basis.get("form", "quadrat") == "quadrat"
                 else M.cylinder(basis["z1"] - z0, b / 2, b / 2, nseg).translate((x, y, z0)))
        hw = basis.get("wulst", 0.06); dw = 0.5 * (d + min(b, d + 0.16))
        if hw > 0: k = k + M.cylinder(hw, dw / 2, d / 2, nseg).translate((x, y, basis["z1"] - 0.005))
    if kapitell:
        k = k + M.cylinder(kapitell["z1"] - kapitell["z0"], d / 2, kapitell["d_oben"] / 2, nseg).translate((x, y, kapitell["z0"]))
    return k


def balkon(W, u0, u1, z_boden, w_vorne, z_handlauf, docken, pfosten, konsolen=(), platte=0.11, ueber=0.05, d_docke=0.09, b_pfosten=0.16, schwelle=0.07,
           handlauf=(0.10, 0.18), konsole=(0.25, 0.62, 0.30), seiten_docken=3, w_wand=-0.05):
    """AUSKRAGENDER BALKON mit Docken-Gelaender (GENERISCH, 17.11.2026 Kaufhaus Runde 2) vor der Wand W (Aussenflaeche w = 0).
    u0..u1: Laenge (Aussenkanten der Eckpfosten), z_boden: Unterkante Bodenplatte, w_vorne: Vorderflucht des Gelaenders (Handlauf), z_handlauf: Oberkante Handlauf.
    docken: u-Lagen der Docken (Baluster, je Segment am Foto gezaehlt und abgelesen); pfosten: u-Lagen der Pfosten (inkl. Eckpfosten); konsolen: u-Lagen der Konsolen.
    Teile: Bodenplatte (platte hoch, 'ueber' vor der Gelaenderflucht), Schwelle, Handlauf (hoch, tief), Pfosten (b_pfosten quadratisch), Docken (Zylinder d_docke mit Fuss- und
    Kopfklotz), Seitenruecklaeufe mit 'seiten_docken' Docken je Seite, Konsolen (breite, hoehe, unten_tief): oben bis unter die Vorderkante, unten 'unten_tief' tief (Keil statt Volute).
    Zu messen: Vorderecke (Triangulation, foto_mass --tri), Hoehen am entzerrten Bild der Gelaenderebene, Zahlen am Foto. Querschnitte = ANNAHME. Liefert den Balkonkoerper."""
    K = W.kasten; zb1 = z_boden + platte; zs1 = zb1 + schwelle; hh, ht = handlauf; zh0 = z_handlauf - hh; wv = w_vorne; wm = wv - ht / 2
    g = K(u0 - ueber, u1 + ueber, z_boden, zb1, w_wand, wv + ueber)                                                  # Bodenplatte
    g = g + K(u0, u1, zb1 - 0.01, zs1, wv - ht + 0.02, wv - 0.02)                                                    # Schwelle (vorn)
    g = g + K(u0 - 0.03, u1 + 0.03, zh0, z_handlauf, wv - ht, wv + 0.02)                                            # Handlauf (vorn)
    for s_ in (u0 + b_pfosten / 2, u1 - b_pfosten / 2):                                                             # Seitenruecklaeufe: Schwelle, Handlauf, Docken
        g = g + K(s_ - b_pfosten / 2, s_ + b_pfosten / 2, zb1 - 0.01, zs1, w_wand, wv - 0.02) + K(s_ - b_pfosten / 2 - 0.01, s_ + b_pfosten / 2 + 0.01, zh0, z_handlauf, w_wand, wv)
        for i in range(seiten_docken):
            wd = (i + 1) * (wv - ht) / (seiten_docken + 1); g = g + M.cylinder(zh0 - zs1 + 0.02, d_docke / 2, d_docke / 2, 16).translate((*W.punkt(s_, 0.0, wd)[:2], zs1 - 0.01))
    for up in pfosten: g = g + K(up - b_pfosten / 2, up + b_pfosten / 2, zb1 - 0.01, zh0 + 0.01, wm - b_pfosten / 2, wm + b_pfosten / 2)
    kl = 0.06; kb = d_docke + 0.03
    for ud in docken:
        x, y, _ = W.punkt(ud, 0.0, wm)
        g = g + M.cylinder(zh0 - zs1 + 0.02, d_docke / 2, d_docke / 2, 16).translate((x, y, zs1 - 0.01)) + K(ud - kb / 2, ud + kb / 2, zs1 - 0.01, zs1 + kl, wm - kb / 2, wm + kb / 2) \
            + K(ud - kb / 2, ud + kb / 2, zh0 - kl, zh0 + 0.01, wm - kb / 2, wm + kb / 2)
    kb_, kh, kt = konsole
    for uk in konsolen:
        g = g + W.huelle([(uk + s * kb_ / 2, z_, w_) for s in (-1.0, 1.0) for z_, w_ in ((z_boden + 0.01, w_wand), (z_boden + 0.01, wv - 0.05), (z_boden - kh, w_wand), (z_boden - kh, kt))])
    return g


def vorhangbogen(breite, unten, schulter, spitze, mitte, feld, exponent=1.9, nseg=14):
    """Querschnitt (quer, hoch) einer VORHANGBOGEN-Oeffnung (spaetgotischer Fensterkopf, GENERISCH, 17.11.2026 Kaufhaus Runde 2): senkrechte Seiten bis zur Schulter,
    aussen je ein hohl geschwungener Bogen (z = schulter + (spitze - schulter) * s^exponent, s = 0 an der Seite .. 1 an der Spitze) bis zu den Spitzen bei +-feld/2,
    dazwischen ein haengender Bogen (Parabel) mit dem tiefsten Punkt 'mitte'. Zu messen: Breite, Schulter, Spitzen (Hoehe, Abstand = Breite des Mittelfeldes),
    Scheitel des Mittelfeldes, 3-5 Punkte eines Aussenbogens fuer den Exponenten (entzerrtes Bild, 2 Fotos)."""
    a = breite / 2; f = feld / 2; s = np.linspace(0, 1, nseg)
    re = [(a - si * (a - f), schulter + (spitze - schulter) * si ** exponent) for si in s]                       # rechts: Seite -> Spitze
    mi = [(x, mitte + (spitze - mitte) * (x / f) ** 2) for x in np.linspace(f, -f, nseg)][1:-1]                   # haengend, rechts -> links
    li = [(-x, z) for x, z in re[::-1]]                                                                        # links: Spitze -> Seite
    return CrossSection([[[-a, unten], [a, unten]] + [list(p) for p in re + mi + li]])


def vorhangbogen_fenster(W, u0, u1, z0, z1, schulter, spitze, mitte, feld, exponent=1.9, w_fuell=(-0.11, -0.005), schnitt=(-0.3, 0.4),
                         pfosten_b=0.07, rahmen=(-0.13, -0.05), kaempfer=None):
    """Rechteckiges Fenster (u0..u1, z0..z1, schon als Nische/Loch gebaut, z. B. fenster_aus_json + aushoehlen) zum VORHANGBOGEN-Fenster umbauen (GENERISCH, 17.11.2026):
    oberhalb der Schulter Wand zurueck (Fuellung w_fuell), dann die Vorhangbogenform durch die Wand schneiden (schnitt = w-Bereich, auch durch Reliefplatten davor) -
    die Spitzen duerfen hoeher als z1 liegen. Pfosten unter den beiden Spitzen (z0 bis Spitze) und Kaempfer = (z in den Seitenfeldern, z im Mittelfeld) in der Rahmenebene.
    NACH aushoehlen aufrufen. Liefert (zusatz, abzug, pfosten): koerper = (koerper + zusatz - abzug) + pfosten."""
    um = 0.5 * (u0 + u1); B = u1 - u0
    zus = W.kasten(u0 - 0.02, u1 + 0.02, schulter - 0.02, z1 + 0.03, w_fuell[0], w_fuell[1])
    ab = W.prisma(vorhangbogen(B, schulter - 0.3, schulter, spitze, mitte, feld, exponent), u=um, w0=schnitt[0], w1=schnitt[1])
    pf = None
    for uc in (um - feld / 2, um + feld / 2):
        q = W.kasten(uc - pfosten_b / 2, uc + pfosten_b / 2, z0 - 0.01, spitze + 0.04, rahmen[0], rahmen[1]); pf = q if pf is None else pf + q
    if kaempfer:
        zs_, zm_ = kaempfer; ul, ur = um - feld / 2, um + feld / 2
        for zk, ua, ub in ((zs_, u0 - 0.01, ul), (zs_, ur, u1 + 0.01), (zm_, ul, ur)): pf = pf + W.kasten(ua, ub, zk - 0.03, zk + 0.03, rahmen[0], rahmen[1])
    return zus, ab, pf


def staffelgiebel(W, mitte_u, spitze_breite, spitze_z, flanken, dicke=0.63, fuss_z=None, kappe=0.22, sims=0.08, ueber=0.08):
    """TREPPENGIEBEL / STAFFELGIEBEL (GENERISCH, 17.11.2026): Spitzblock + Stufenbloecke je Flanke in der Giebelebene W (Aussenflaeche w = 0, Dicke nach innen).
    flanken: Liste (seite, [(u_aussen, z_oben), ...] von oben nach unten); seite +1 = Stufen laufen Richtung +u, -1 Richtung -u. u_aussen = Aussenkante der Stufe,
    z_oben = Stufenoberkante unter der Abdeckung. Jede Stufe reicht waagerecht von der Aussenkante der naechsthoeheren Stufe (bzw. des Spitzblocks) bis zur eigenen,
    senkrecht hinab bis fuss_z (unter die Dachflaeche, im Rumpf versenkt). Abdeckung je Block: Gesimsplatte 'sims' hoch, 'ueber' ringsum vorstehend, darauf ein Satteldaechlein
    'kappe' hoch (First quer zur Wand, faellt nach beiden u-Seiten) - so am Kaufhaus (Fotos 022/050/024/110).
    Zu messen: Ebene (Sweep), Spitzblock (Mitte, Breite, Oberkante), je Stufe Aussenkante + Oberkante (entzerrtes Foto der Giebelebene, 2 Fotos deckungsgleich), Stufenzahl am Foto.
    ANNAHME: Dicke, Abdeckungsprofil. Liefert den Giebelkoerper (zum Rumpf addieren; Dach jenseits der Giebelflaeche vorher mit W.halbraum_innen abschneiden)."""
    zs = [spitze_z] + [z for _, st in flanken for _, z in st]; fuss_z = (min(zs) - 3.0) if fuss_z is None else fuss_z

    def block(ua, ub, zo):
        lo, hi = min(ua, ub), max(ua, ub); m = 0.5 * (lo + hi)
        k = W.kasten(lo, hi, fuss_z, zo, -dicke, 0.0) + W.kasten(lo - ueber, hi + ueber, zo - 0.01, zo + sims, -dicke - ueber, ueber)
        return k + W.huelle([(u_, zo + sims - 0.01, w_) for u_ in (lo - ueber, hi + ueber) for w_ in (-dicke - ueber, ueber)] + [(m, zo + sims + kappe, w_) for w_ in (-dicke - ueber, ueber)])
    g = block(mitte_u - spitze_breite / 2, mitte_u + spitze_breite / 2, spitze_z)
    for seite, stufen in flanken:
        prev = mitte_u + seite * spitze_breite / 2
        for ua, zo in stufen: g = g + block(prev, ua, zo); prev = ua
    return g


def schleppgaube(W, u, w_front, z_fuss, breite, hoehe, neigung, dach_z0, dach_s, dach_breite=None, ueberstand=0.15, platte=0.10, fenster=(0.5, 0.10, 0.43), tief=1.5):
    """SCHLEPPGAUBE auf einem geneigten Dach (GENERISCH, 17.11.2026 Kaufhaus). Wandkoordinaten der Traufwand W: Front senkrecht bei w = w_front (< 0 = hinter der Wand),
    Breite 'breite', Unterkante z_fuss (auf der Dachflaeche), Oberkante z_fuss + hoehe = Traufe der Gaube. Das Gaubendach steigt mit 'neigung' (dz/dm) nach hinten, bis es die
    Hauptdachflaeche z = dach_z0 + dach_s * (-w) trifft; Wangen dreieckig. Dachplatte 'platte' dick, 'ueberstand' vor der Front, seitlich bis dach_breite.
    fenster = (breite, Bruestung ueber z_fuss, Scheitel ueber z_fuss): Rundbogen-Nische 0,12 m tief (kein Durchbruch).
    Zu messen: u, w_front, Hoehen und Breiten (Frontfoto + Triangulation), neigung (Seitenfoto oder aus dem Frontfoto abgeleitet), Zahl je Reihe am Foto.
    Liefert (zusatz, abzug): koerper = koerper + zusatz - abzug."""
    zt = z_fuss + hoehe; wi = (dach_z0 - zt - neigung * w_front) / (dach_s - neigung)        # Schnitt Gaubendach / Hauptdach
    wb = min(wi, w_front - 0.2) - 0.3; zb = zt + neigung * (w_front - wb); zu = z_fuss - tief; b2 = breite / 2; db = (dach_breite or breite + 0.3) / 2
    k = W.huelle([(u + s * b2, z_, w_) for s in (-1.0, 1.0) for z_, w_ in ((zu, w_front), (zt, w_front), (zb, wb), (zu, wb))])
    wf = w_front + ueberstand; zf = zt - neigung * ueberstand
    k = k + W.huelle([(u + s * db, z_ + dz, w_) for s in (-1.0, 1.0) for z_, w_ in ((zf, wf), (zb, wb)) for dz in (0.0, platte)])
    ab = None
    if fenster: ab = W.prisma(rundbogen(fenster[0], z_fuss + fenster[1], z_fuss + fenster[2]), u=u, w0=w_front - 0.12, w1=w_front + 0.05)
    return k, ab


def _ngon(achse, phase, apothem, z, n):
    R = apothem / np.cos(np.pi / n); return [(achse[0] + R * np.cos(phase + (i + 0.5) * 2 * np.pi / n), achse[1] + R * np.sin(phase + (i + 0.5) * 2 * np.pi / n), z) for i in range(n)]


def erker_polygon(achse, front_n, apothem, zonen, konsole=None, fenster=None, helm=None, knauf=None, stange=None, n=8, felder=None, wirt=None, konsole_rippen=None):
    """POLYGONALER ERKER mit Konsole und Helm (GENERISCH, 17.11.2026 Kaufhaus-Eckerker; Nutzer: nicht wieder 'besserer Kasten').
    Grundriss: regelmaessiges n-Eck um achse (x, y), eine Flaeche mit der Normalen front_n (Plan), Abstand der Flaechen von der Achse = apothem.
    zonen: Liste (z0, z1, apothem) - Prismen gleicher Ausrichtung (Gesimse = groesserer Abstand, Bruestung, Fensterband ...).
    konsole: (z_spitze, apothem_spitze, z_oben, apothem_oben) - nach unten spitz zulaufender Unterbau (Pyramidenstumpf).
    fenster: dict(z0, z1, je_flaeche, pfosten=0.08, tiefe=0.08, flaechen=None) - Lichter als Nischen je Flaeche (flaechen = Indizes ab der Frontflaeche, gegen den Uhrzeigersinn; None = alle).
    felder: dict(z0, z1, tiefe=0.04, rand=0.12) - ein vertieftes Feld je Flaeche (Wappen-/Bruestungsfelder).
    wirt: Rumpf, an dem der Erker sitzt - Flaechen, die ihn beruehren (halb in der Wand), bekommen keine Nischen (sonst Null-Volumen-Splitter).
    helm: Liste (z, apothem) von unten nach oben - geschweifter n-eckiger Helm aus Stumpfstuecken; knauf: (z_mitte, radius); stange: (z_oben, radius).
    Zu messen: Achse (Triangulation der Helmspitze/des Knaufs in >= 3 Fotos), apothem (n-Eck in die Fotos projizieren, Pfosten treffen), Zonengrenzen (entzerrtes Frontfoto),
    Helmprofil r(z) (Silhouette), Lichter je Flaeche am Foto zaehlen. Liefert den Erkerkoerper (zum Rumpf addieren; Flaechen im Rumpf verschwinden dort).
    17.11.2026 Runde 3 (Masswerk/Rippen, alle Schluessel optional, ohne sie bitgleich wie vorher):
      fenster.kaempfer = (z, b): waagerechter Kaempferriegel (Querholz) durch alle Lichter; fenster.kopf = h: Lichtkopf spitz (Kielbogen-Huelle, Seiten bis z1 - h, Spitze z1).
      felder.medaillon = (r, w_front): runde Wappenscheibe je Feld (Mitte des Feldes, Front w_front vor der Flaeche, meist knapp dahinter, z. B. -0,01).
      konsole_rippen = dict(b, vor, grate=True, kreuz=True, n=10, kreuz_form=(s_ctrl, v_ctrl, s_ende)): Rippennetz auf dem Pyramiden-Unterbau - Grate (Kantenlinien)
        und je Flaeche zwei sich kreuzende gekruemmte Rippen von den oberen Ecken zur Spitze (Bezier, Flaechenparameter s quer 0..1, v nach unten 0..1).
        Vorlage: kaufhaus_grob3 erker_polygon unterbau.rippen/rippen_bogen (dort Pfade gemessen; hier generische Form, ANNAHME bis gemessen)."""
    ph = float(np.arctan2(front_n[1], front_n[0])); P = lambda a, z: _ngon(achse, ph, a, z, n)
    k = None
    for z0, z1, a in zonen:
        q = M.hull_points(P(a, z0) + P(a, z1)); k = q if k is None else k + q
    if konsole:
        zs, a_s, zo, a_o = konsole; k = k + M.hull_points(P(a_s, zs) + P(a_o, zo + 0.01))
    for spec, ist_fenster in ((fenster, True), (felder, False)):
        if not spec: continue
        s_ = 2 * apothem * np.tan(np.pi / n); z0, z1 = spec["z0"], spec["z1"]; ab = None; zus = []
        for i in (spec.get("flaechen") or range(n)):
            phi = ph + i * 2 * np.pi / n; e = np.array([np.cos(phi), np.sin(phi)]); t = np.array([-e[1], e[0]]); c = np.array(achse, float) + apothem * e
            if wirt is not None and not (wirt ^ M.hull_points([tuple(c + sg * s_ / 2 * t + w_ * e) + (z_,) for sg in (-1, 1) for w_ in (-0.02, 0.15) for z_ in (z0, z1)])).is_empty(): continue
            if ist_fenster:
                kk = int(spec["je_flaeche"]); pf = spec.get("pfosten", 0.08); lw = (s_ - (kk + 1) * pf) / kk; offs = [-s_ / 2 + pf + lw / 2 + j * (lw + pf) for j in range(kk)]; tf = spec.get("tiefe", 0.08)
            else:
                lw = s_ - 2 * spec.get("rand", 0.12); offs = [0.0]; tf = spec.get("tiefe", 0.04)
            kopf = float(spec.get("kopf") or 0.0) if ist_fenster else 0.0; kae = spec.get("kaempfer") if ist_fenster else None
            baender = [(z0, kae[0] - kae[1] / 2, 0.0), (kae[0] + kae[1] / 2, z1, kopf)] if kae else [(z0, z1, kopf)]
            for o in offs:
                for za, zb, hk in baender:
                    pts = [tuple(c + (o + sg * lw / 2) * t + w_ * e) + (z_,) for sg in (-1, 1) for w_ in (-tf, 0.3) for z_ in (za, zb - hk)]
                    if hk > 0: pts += [tuple(c + o * t + w_ * e) + (zb,) for w_ in (-tf, 0.3)]
                    q = M.hull_points(pts); ab = q if ab is None else ab + q
                if not ist_fenster and spec.get("medaillon"):
                    r_m, wf = spec["medaillon"]; zm = 0.5 * (z0 + z1); cc = c + o * t
                    zus.append(M.cylinder(wf + tf + 0.01, r_m, r_m, 32).transform([[t[0], 0, e[0], cc[0] - (tf + 0.01) * e[0]], [t[1], 0, e[1], cc[1] - (tf + 0.01) * e[1]], [0, 1, 0, zm]]))
        if ab is not None: k = k - ab
        for q in zus: k = k + q
    if konsole and konsole_rippen:
        zs, a_s, zo, a_o = konsole; R_ = konsole_rippen; b_, v_ = float(R_["b"]), float(R_["vor"]); nn_ = int(R_.get("n", 10)); sc, vc, se = R_.get("kreuz_form", (0.15, 0.75, 0.7))
        To = P(a_o, zo); Bu = P(a_s, zs); rip = []
        for i in range(n):
            phi = ph + i * 2 * np.pi / n; e = np.array([np.cos(phi), np.sin(phi)]); t = np.array([-e[1], e[0]])
            nf = np.r_[e * (zo - zs), -(a_o - a_s)]; nf /= np.linalg.norm(nf)                 # wahre Flaechennormale der Pyramidenflaeche (nach aussen-unten): Rippen stehen senkrecht darauf
            L_, R2 = (i - 1) % n, i                                                        # Flaeche i liegt zwischen den Ecken i-1 und i (_ngon: Ecken bei (j + 0,5) Teilung)
            def Q(s, v): return (1 - v) * ((1 - s) * np.array(To[L_]) + s * np.array(To[R2])) + v * ((1 - s) * np.array(Bu[L_]) + s * np.array(Bu[R2]))
            def rippe(pts):                                                                 # Abschnittshuellen: +-b/2 quer (t), -0,03..vor entlang der Flaechennormalen
                return M.batch_boolean([M.hull_points([tuple(np.asarray(x, float) + np.r_[sg * b_ / 2 * t, 0.0] + d * nf) for x in (p_, q_) for sg in (-1, 1) for d in (-0.03, v_)])
                                        for p_, q_ in zip(pts[:-1], pts[1:])], OpType.Add)
            if R_.get("grate", True): rip.append(rippe([Q(0.0, v) for v in np.linspace(0, 1, 3)]))
            if R_.get("kreuz", True):
                for s0, s1, s2 in ((0.0, sc, se), (1.0, 1 - sc, 1 - se)):
                    x = np.linspace(0, 1, nn_); S_ = (1 - x) ** 2 * s0 + 2 * x * (1 - x) * s1 + x * x * s2; V_ = 2 * x * (1 - x) * vc + x * x * 1.0
                    rip.append(rippe([Q(a_, b2) for a_, b2 in zip(S_, V_)]))
        k = k + M.batch_boolean(rip, OpType.Add)
    if helm:
        for (za, aa), (zb, ab_) in zip(helm[:-1], helm[1:]): k = k + M.hull_points(P(aa, za) + P(max(ab_, 0.01), zb))
    if knauf: k = k + M.sphere(knauf[1], 24).translate((achse[0], achse[1], knauf[0]))
    if stange: zt = helm[-1][0] - 0.05 if helm else knauf[0]; k = k + M.cylinder(stange[0] - zt, stange[1], stange[1], 12).translate((achse[0], achse[1], zt))
    return k


def dachflaechen(koerper, nz_min=0.3, nz_max=0.97, z_min=None, tol=0.05, min_m2=2.0):
    """Ebene Dachflaechen eines Koerpers: Dreiecke mit Normalen-z in [nz_min, nz_max] (geneigt, nicht flach), gruppiert nach Ebene (|n.n_g| > 0,999, Abstand < tol).
    Rueckgabe Liste (n, Dreiecke [k, 3, 3], Flaeche m2), groesste zuerst; Gruppen unter min_m2 fallen weg (Gaubendaechlein, Splitter)."""
    me = koerper.to_mesh(); V = np.asarray(me.vert_properties)[:, :3].astype(float); T = V[np.asarray(me.tri_verts)]
    N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); A = np.linalg.norm(N, axis=1); ok = A > 1e-9; N[ok] /= A[ok, None]
    sel = ok & (N[:, 2] >= nz_min) & (N[:, 2] <= nz_max)
    if z_min is not None: sel &= T[:, :, 2].min(1) >= z_min
    G = []
    for i in np.flatnonzero(sel)[np.argsort(-A[sel])]:
        d = float(N[i] @ T[i, 0])
        for g in G:
            if g[0] @ N[i] > 0.999 and abs(d - g[1]) < tol: g[2].append(i); break
        else: G.append([N[i].copy(), d, [i]])
    return [(g[0], T[g[2]], float(A[g[2]].sum() / 2)) for g in G if A[g[2]].sum() / 2 >= min_m2]


def schindeln(koerper, abstand, tiefe, nz_min=0.3, nz_max=0.97, z_min=None, min_m2=2.0, rand=0.0):
    """DACHDECKUNG ALS STUFENRELIEF (Biberschwanz-/Ziegelreihen, GENERISCH, 17.11.2026 Runde 3; Vorlage kaufhaus_grob3 satteldach ziegel_abstand/ziegel_tiefe).
    Je ebener Dachflaeche (dachflaechen) eine Saegezahn-Schicht: Reihe k = Keil zwischen zwei Reihenlinien (waagerecht in der Flaeche), am unteren Rand 'tiefe' ueber
    der Flaeche, am oberen Rand 0 (jede Reihe liegt ueber der naechsthoeheren wie die Ziegel). Reihen ab der Traufe (tiefste Kante der Flaeche) nach oben im Abstand
    'abstand' (entlang des Hangs). Begrenzt auf die Flaeche (Dreiecke entlang der Normalen extrudiert, rand m eingerueckt nicht noetig).
    Zu messen: abstand am Foto (Hang entzerrt, Autokorrelation: tools/foto_dachreihen.py bzw. messprotokoll ZR-dachreihen); tiefe ist im Foto nicht messbar
    (ANNAHME, im Druck >= 0,3 mm: tiefe >= 0,3 x Massstab/1000 m, H0 >= 0,026 m). Rueckgabe (Schicht, Anzahl Flaechen, Reihen gesamt). Zum Koerper ADDIEREN."""
    teile = []; n_r = 0; fl = dachflaechen(koerper, nz_min, nz_max, z_min, min_m2=min_m2)
    for n, T, _ in fl:
        dn = np.array([0.0, 0.0, -1.0]) - n * (-n[2]); dn /= np.linalg.norm(dn); e = np.cross(dn, n); e /= np.linalg.norm(e)
        X = T.reshape(-1, 3); s = X @ dn; q = X @ e; h0 = float(np.median(X @ n))
        s_hi = float(s.max()); s_lo = float(s.min()); q0, q1 = float(q.min()) - 0.1, float(q.max()) + 0.1
        P = lambda s_, q_, h_: (s_ * dn + q_ * e + (h0 + h_) * n).tolist()
        kz = []; k = 0
        while s_hi - k * abstand > s_lo - abstand:
            a_, b_ = s_hi - k * abstand, s_hi - (k + 1) * abstand                       # a_ = untere (traufseitige) Reihenkante, b_ = obere
            kz.append(M.hull_points([P(a_, qq, -0.01) for qq in (q0, q1)] + [P(a_, qq, tiefe) for qq in (q0, q1)] + [P(b_, qq, -0.01) for qq in (q0, q1)] + [P(b_, qq, 0.002) for qq in (q0, q1)]))
            k += 1
        clip = M.batch_boolean([M.hull_points([tuple(v + o * n) for v in tri for o in (-0.02, tiefe + 0.03)]) for tri in T], OpType.Add)
        teile.append(M.batch_boolean(kz, OpType.Add) ^ clip); n_r += k
    return (M.batch_boolean(teile, OpType.Add) if teile else M()), len(fl), n_r


def figur(W, u, w, konsole, koerper, nseg=16):
    """FREISTEHENDE FIGUR AUF RUNDKONSOLE vor einer Wand (GENERISCH, 17.11.2026; Vorlage kaufhaus_grob3 figurenreihe).
    konsole [[z, r], ...] = Rotationsprofil (Kreisringe), koerper [[z, breite_u, tiefe_w], ...] = Ellipsenringe um die senkrechte Achse bei (u, w);
    Teilkoerper = Huelle je zwei benachbarter Ringe. Arme/Attribute nicht modelliert (Huellkoerper, H0). KLIPSTEIL-KANDIDAT (tools/druck_klips.py): Figur getrennt drucken."""
    th = np.linspace(0, 2 * np.pi, nseg, endpoint=False)
    def ring(z, b, d): return [W.punkt(u + 0.5 * b * np.cos(t), z, w + 0.5 * d * np.sin(t)) for t in th]
    rs = [ring(z, 2 * r, 2 * r) for z, r in sorted(konsole)]; rk = [ring(z, b, d) for z, b, d in sorted(koerper)]
    return M.batch_boolean([M.hull_points(a + b) for R_ in (rs, rk) for a, b in zip(R_[:-1], R_[1:])], OpType.Add)


def baldachin(W, u, w_wand, z_spitze, stufen, fialen, einbindung=0.1, kegel_h=0.18, nseg=8):
    """WANDBALDACHIN (Wimperg-Haube mit Fialenkrone) ueber einer Figur (GENERISCH, 17.11.2026; Vorlage kaufhaus_grob3 baldachinreihe).
    stufen [[z0_rel, z1_rel, halbbreite, tiefe0, tiefe1(, wangendicke)]] relativ zur Fialenspitze z_spitze (negativ = darunter), Tiefen vor w_wand; wangendicke > 0 = hohle Haube
    (nur zwei Seitenwangen). fialen [[du, tiefe, radius, z_unten_rel, z_spitze_rel]]: Achteck-Schaft + Spitzkegel (kegel_h). KLIPSTEIL-KANDIDAT."""
    teile = []
    for st in stufen:
        z0, z1, hb, t0, t1 = st[:5]; dk = float(st[5]) if len(st) > 5 else 0.0
        for lo_, hi_ in ([(-hb, hb)] if dk <= 0 else [(-hb, -hb + dk), (hb - dk, hb)]):
            teile.append(W.huelle([(u + a, z_spitze + (z0 if zi == 0 else z1), w_wand - einbindung if c == 0 else w_wand + (t0 if zi == 0 else t1)) for zi in (0, 1) for a in (lo_, hi_) for c in (0, 1)]))
    for du, t, r, zu, zs in fialen:
        ztop = z_spitze + zs; zb = z_spitze + zu; zk = max(zb + 0.02, ztop - kegel_h); p = W.punkt(u + du, 0.0, w_wand + t)
        teile.append(M.cylinder(zk - zb, r, r, nseg).translate((p[0], p[1], zb))); teile.append(M.cylinder(ztop - zk, r, 0.012, nseg).translate((p[0], p[1], zk)))
    return M.batch_boolean(teile, OpType.Add)


HOHL = {}    # 30.11.2026: von aushoehlen() gemerkter Hohlraum (raum, schnitte, d, schaechte) fuer mindestwand() in stl_schreiben
DURCH = []   # von Wand.fenster gesammelte Oeffnungen (Wand, u0, u1, z0, z1, w der Nischenrueckwand)
MASSIV = []  # 10.12.2026 P-A: schlanke Anbauteile (Umgang-Pfosten/Schwelle/Eckpfosten), die aushoehlen() NICHT aushoehlt (sonst Hohlkammer im Pfosten = Harz-Einschluss)


def hohlraum(koerper, d, decke=None, boden=None):
    """Innenraum = Koerper, um die Wandstaerke d nach innen geschrumpft (Schnitt von 8 waagerecht und 2 senkrecht verschobenen Kopien = Erosion).
    01.12.2026 (Nutzer: "Hohlraum schrittweise"): jeder Schnitt wird SOFORT ausgewertet (num_tri). manifold3d wertet sonst alle 15 Kopien LAZY und
    gleichzeitig aus: bei ~1 Mio. Dreiecken > 20 GB (Kurzketten 1201m-q OOM, Rechner 15 GB). Spitze ~5x kleiner; Netzreihenfolge anders -> nicht bitgleich zu vor 01.12."""
    v = koerper; r = d * 0.7071
    def schnitt(a, b): c = a ^ b; c.num_tri(); return c               # num_tri() erzwingt die Auswertung, die lazy Kette waechst nicht
    for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d), (r, r), (r, -r), (-r, r), (-r, -r)): v = schnitt(v, koerper.translate((dx, dy, 0.0)))
    v = schnitt(schnitt(v, koerper.translate((0.0, 0.0, -(decke or d)))), koerper.translate((0.0, 0.0, boden or d)))
    for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d)):                    # schraeg nach oben/unten: sonst beruehrt der Raum waagerechte Aussenflaechen (Auskragungen) entlang einer Kante (4 Flaechen an einer Kan
        for dz in (-0.5 * d, 0.5 * d): v = schnitt(v, koerper.translate((0.7 * dx, 0.7 * dy, dz)))
    return v


def aushoehlen(koerper, d=0.3, schnitte=(), fenster=None, min_m3=0.5, decke=None, boden=None, z_min=None):
    """Nutzer 16.11.2026: "alles, was in Wirklichkeit ein Loch ist (Fenster ...), muss ein Loch werden". Gebaeude hohl (Wandstaerke d = ANNAHME), Fenster durchgebrochen.
    fenster: Liste wie DURCH (Standard: alle bisher mit Wand.fenster gebauten); schnitte: weitere Durchbruchkoerper (Rundfenster, Schlitze).
    Nur Hohlraumteile, die von einem Durchbruch erreicht werden, bleiben (sonst geschlossene Blasen = Extrakoerper im STL). Liefert (koerper, anzahl_offen, hohlraum_m3)."""
    fenster = DURCH if fenster is None else fenster
    cuts = [W.kasten(u0, u1, z0, z1, wr - d - 0.25, wr + 0.002) for W, u0, u1, z0, z1, wr, *_ in fenster] + list(schnitte)
    if not cuts: return koerper, 0, 0.0
    alle = cuts[0]
    for c in cuts[1:]: alle = alle + c
    raum = None; vol = 0.0
    roh = hohlraum(koerper, d, decke, boden)
    if z_min is not None: roh = roh.trim_by_plane((0.0, 0.0, 1.0), z_min)      # darunter massiv (Torgeschoss eines Turms: Pfeiler neben der Durchfahrt)
    if MASSIV:                                                            # 10.12.2026 P-A: Umgang-Pfosten/Schwelle massiv (Erosion reichte 0,16 x 0,10 m in jeden Eckpfosten)
        mv_ = MASSIV[0]
        for m_ in MASSIV[1:]: mv_ = mv_ + m_
        roh = roh - mv_; MASSIV.clear()                                   # vor decompose: abgetrennte Reste ohne Durchbruch fallen wie bisher weg (keine Blase)
    for t in roh.decompose():
        if t.volume() >= min_m3 and (t ^ alle).volume() > 1e-4: raum = t if raum is None else raum + t; vol += t.volume()
    offen = sum(1 for c in cuts if raum is not None and (c ^ raum).volume() > 1e-5)
    erg = (koerper - raum if raum is not None else koerper) - alle
    HOHL.clear(); HOHL.update(raum=raum, schnitte=alle, d=d, schaechte=[])  # 30.11.2026 fuer mindestwand(): spaetere Schnitte (Fugen, Relief) duerfen die Schale nicht unter das Druckmass duennen
    teile = erg.decompose()                                               # Spaene zwischen Hohlraum und Boegen/Nischen schweben frei (5 Extrakoerper am Nachbarhaus) -> weg
    if len(teile) > 1:
        gross = [t for t in teile if t.volume() >= 0.05]; erg = gross[0]
        for t in gross[1:]: erg = erg + t
    return kneifkanten_schliessen(erg), offen, vol


def _wand_inv(W):
    """Welt -> Wandkoordinaten (x = s*u wie in Wand.matrix, y = z, z = w) als 3x4-Matrix fuer Manifold.transform."""
    s = -1.0 if W.spiegel else 1.0
    return [[s * W.t[0], s * W.t[1], 0.0, -s * float(W.t @ W.a)], [0.0, 0.0, 1.0, 0.0], [float(W.n[0]), float(W.n[1]), 0.0, -float(W.n @ W.a)]]


def rueckwaende(koerper, felder, tiefe, d, rand=0.6, schliessen=0.05, schritt=0.01, w_bereich=(-1.0, 1.0), voll_ab=0.8, max_faktor=3.0):
    """REGEL A (Rueckwand/Laube 18.11.2026; Nutzer: im Render sah man durch die Obergeschossfenster in den Hohlraum mit diagonalen Innenkanten):
    hinter JEDER durchgebrochenen Oeffnung sitzt in Leibungstiefe eine ebene Rueckwand (Platte d dick), ein Kragen (Ring d breit um den Oeffnungsumriss,
    von der Wandschale bis zur Platte) schliesst den Hohlraum seitlich ab - durch kein Fenster sieht man ins Hohlinnere oder auf Innenkanten.
    Die Oeffnung selbst bleibt unberuehrt (Gewaende, Pfosten, Kaempfer, Masswerk in ihr bleiben); sie ist danach eine tiefe Nische, kein Durchblick mehr.
    Alles wird am GEBAUTEN Koerper je Feld gemessen (daher NACH allen Oeffnungsschnitten aufrufen, auch nach Umformungen wie vorhangbogen_fenster):
      1. Tiefenprofil im Umfeld (Feld + rand ohne das Feld): Belegung je w-Ebene (Manifold.slice in Wandkoordinaten). Wandflaeche 'vorn' = vorderste Ebene
         mit >= 50 % Belegung (Relief darf vor der Wandebene w = 0 liegen), Wandschale = zusammenhaengende Ebenen mit >= voll_ab Belegung ab dort.
      2. Umriss = leere Zellen in der Schale (Projektion), Pfosten/Kaempfer schmaler als 2*schliessen ueberbrueckt, nur Stuecke am Feld, vereinigt mit dem Feld.
      3. Rueckwand bei vorn - tiefe; liegt etwas IN der Oeffnung tiefer (Rahmen, Pfosten), dann 1 cm dahinter (gemeldet als tiefe_ist).
    tiefe = Leibungstiefe ab Wandflaeche (Fotomass oder ANNAHME im Beleg). felder: [(Wand, u0, u1, z0, z1, ...)] - im Generator bauteile.DURCH + eigene Felder.
    Liefert (koerper, info je Feld: u0, u1, z0, z1, vorn, schale, tiefe_ist, flaeche_m2, erkannt, nur_feld | fehlt)."""
    zus = None; info = []; w0, w1 = w_bereich
    for f in felder:
        W, u0, u1, z0, z1 = f[:5]; s = -1.0 if W.spiegel else 1.0
        t_f = float(f[6].get("tiefe", 0.0)) if len(f) > 6 and isinstance(f[6], dict) else None   # 21.11.2026: Laibung dieses Fensters AB WANDEBENE w = 0 (fenster_aus_json: Nische + Fenster)
        t_ = max(tiefe, t_f or 0.0)
        w0 = min(w_bereich[0], -(t_ + d + 0.3))                           # gemessene Laibung 0,85 m (Schwabentor f00): Profil muss bis hinter die Rueckwandplatte reichen
        # 25.11.2026 (1122zd f00, Reliefplatte ueber der Blendnische jetzt offen): das Umfeld Feld + rand lag halb im Nischengrund, halb auf der Wand -> keine Ebene
        # mit >= voll_ab Belegung ('keine Wandschale im Umfeld', Durchblick ins Hohlinnere). Fenster in einer Nische: zuerst die NISCHE als Umfeld (f[6]['umfeld']).
        UM_ = [f[6]["umfeld"]] if len(f) > 6 and isinstance(f[6], dict) and f[6].get("umfeld") else []
        for um_ in UM_ + [None]:
            U_ = (u0 - rand, u1 + rand, z0 - rand, z1 + rand) if um_ is None else tuple(um_)
            xa, xb = sorted((s * U_[0], s * U_[1])); fa, fb = sorted((s * u0, s * u1)); ya, yb = U_[2], U_[3]
            box = lambda q0, q1, xa=xa, xb=xb, ya=ya, yb=yb: M.cube((xb - xa, yb - ya, q1 - q0)).translate((xa, ya, q0))
            st = (koerper ^ box(w0, w1).transform(W.matrix(0))).transform(_wand_inv(W))
            feld = CrossSection.square((fb - fa, z1 - z0)).translate((fa, z0)); gross = CrossSection.square((xb - xa, yb - ya)).translate((xa, ya))
            umfeld = gross - feld.offset(0.05, JoinType.Miter); A_r = umfeld.area(); kern = None
            ws = np.arange(w1 - schritt / 2, w0, -schritt); SL = [st.slice(float(w)) for w in ws]; occ = np.array([(S ^ umfeld).area() / A_r for S in SL]) if A_r > 1e-6 else np.zeros(len(ws))
            if (occ >= voll_ab).any(): break
        e = dict(u0=round(float(u0), 3), u1=round(float(u1), 3), z0=round(float(z0), 3), z1=round(float(z1), 3))
        if not (occ >= voll_ab).any(): info.append(dict(e, fehlt="keine Wandschale im Umfeld")); continue
        vorn = float(ws[np.where(occ >= 0.5)[0][0]]); i0 = int(np.where(occ >= voll_ab)[0][0]); i1 = i0
        while i1 + 1 < len(ws) and occ[i1 + 1] >= voll_ab: i1 += 1
        sv, sh = float(ws[i0]) + schritt / 2, float(ws[i1]) - schritt / 2
        voll = (st ^ box(sh, sv)).project()
        offen = (gross - voll).offset(schliessen, JoinType.Miter).offset(-schliessen, JoinType.Miter); Q = feld; k = 0
        for p in offen.decompose():
            if p.area() >= 0.01 and (p ^ feld).area() > 1e-4: Q = Q + p; k += 1
        nur = Q.area() > max_faktor * feld.area()
        if nur: Q = feld; print("rueckwaende: Umriss bei u %.2f-%.2f zu gross -> nur Feld" % (u0, u1))
        innen = Q.offset(-0.03, JoinType.Miter); tiefst = None
        for w, S in zip(ws, SL):
            if vorn - 0.6 < w < sv and (S ^ innen).area() > 1e-4: tiefst = float(w)
        ziel = vorn - tiefe if t_f is None else min(vorn - tiefe, -t_f)       # gemessene Laibung absolut (vorn liegt bei einer Nische schon auf deren Grund - nicht doppelt zaehlen)
        wp = ziel if tiefst is None else min(ziel, tiefst - schritt / 2 - 0.01)
        ring = Q.offset(d, JoinType.Miter) - Q; h_ = 0.5 * (sv + sh) - (wp - d)
        if not h_ > 0: info.append(dict(e, fehlt="Kragenhoehe %.3f <= 0 (Platte vor der Wandschale: vorn %.2f, Schale %.2f..%.2f, Platte %.2f)" % (h_, vorn, sh, sv, wp))); continue   # 24.11.2026 (1122u): sonst InvalidConstruction -> ganzer Koerper leer
        k_ = M.extrude(ring, h_).translate((0, 0, wp - d)) + M.extrude(Q, d).translate((0, 0, wp - d))
        k_ = k_.transform(W.matrix(0))
        if k_.status() != k_.status().__class__.NoError or k_.num_tri() == 0: info.append(dict(e, fehlt="Rueckwand ungueltig (%s)" % k_.status())); continue
        zus = k_ if zus is None else zus + k_
        info.append(dict(e, vorn=round(vorn, 3), schale=[round(sh, 3), round(sv, 3)], tiefe_ist=round(vorn - wp, 3), flaeche_m2=round(float(Q.area()), 3), erkannt=k, nur_feld=bool(nur)))
    if zus is None: return koerper, info
    neu = koerper + zus
    if neu.num_tri() == 0 or neu.status() != neu.status().__class__.NoError:   # 24.11.2026: nie einen leeren Koerper zurueckgeben (1122u: STL 84 Byte, Kette meldete rc 0)
        print("rueckwaende: Vereinigung ungueltig (%s) - Rueckwaende weggelassen" % neu.status()); info.append(dict(fehlt="Vereinigung ungueltig (%s), alle Rueckwaende weggelassen" % neu.status())); return koerper, info
    return neu, info


def entlueften(koerper, breite=0.3, schritt=0.3):
    """GESCHLOSSENER HOHLRAUM -> Bodenoeffnung (18.11.2026, Ziel H0 L2; Kettenmodell schwab_l2): nach rueckwaende (Regel A) ist der Hohlraum von aushoehlen ringsum zu
    (jede Oeffnung hat Rueckwand + Kragen) - im STL zwei Flaechenkoerper (aussen + Hohlraumhaut), die Abnahme zaehlt 2 Koerper, im Druck eine eingeschlossene Luftblase.
    Abhilfe: je eingeschlossenem Hohlraum ein senkrechter Schacht breite x breite von der Unterseite des Modells bis in den Hohlraumboden, an einer Stelle, unter der
    das Modell VOLL ist (nie durch eine Durchfahrt/Oeffnung - nur die Standflaeche bekommt ein Loch, unsichtbar). Liefert (koerper, belege)."""
    import trimesh
    me = koerper.to_mesh(); tm = trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts), process=True); teile = tm.split(only_watertight=False)
    if len(teile) <= 1: return koerper, []
    bb = koerper.bounding_box(); zb = bb[2]; aussen = max(teile, key=lambda t: np.prod(t.extents)); belege = []
    for t in teile:
        if t is aussen or not t.is_watertight or t.volume > -1e-4: continue         # nur Hohlraumhaeute (geschlossen, Normalen nach innen = negatives Volumen); Rest = Flaechenstuecke, die nur an Kanten haengen
        (x0, y0, zf), (x1, y1, _) = t.bounds; c = t.vertices[t.vertices[:, 2] < zf + 0.05].mean(0); kand = []
        for x in np.arange(x0 + breite, x1 - breite + 1e-9, schritt):
            for y in np.arange(y0 + breite, y1 - breite + 1e-9, schritt): kand.append((np.hypot(x - c[0], y - c[1]), x, y))
        for _, x, y in sorted(kand):
            luft = M.cube((breite, breite, 0.04)).translate((x - breite / 2, y - breite / 2, zf + 0.02))
            if (luft ^ koerper).volume() > 1e-7: continue                       # Punkt nicht im Hohlraum
            if zf - zb < 0.05: continue
            saeule = M.cube((breite, breite, zf - zb - 0.03)).translate((x - breite / 2, y - breite / 2, zb))
            if (saeule ^ koerper).volume() < 0.98 * saeule.volume(): continue  # darunter Luft (Durchfahrt, Oeffnung) - nicht hier
            sch_ = M.cube((breite, breite, zf - zb + 0.15)).translate((x - breite / 2, y - breite / 2, zb - 0.1)); koerper = koerper - sch_
            if HOHL.get("raum") is not None: HOHL.setdefault("schaechte", []).append(sch_)          # mindestwand() haelt den Schacht offen
            belege.append(dict(seite="dach", element="Entlueftung: Hohlraum (Boden z %.2f) per Schacht %.2f x %.2f m zur Standflaeche geoeffnet" % (zf, breite, breite), quelle="bauteile.entlueften (geschlossener Hohlraum nach rueckwaende)",
                               hinweis="Druckhilfe, keine Bauwerksgeometrie; Loch nur in der Standflaeche bei x %.2f y %.2f, Schacht durch vollen Koerper" % (x, y), rolle="vorgang")); break   # TOR78: Drucktechnik
        else: belege.append(dict(seite="dach", element="Hohlraum (Boden z %.2f) bleibt geschlossen - keine Schachtstelle mit vollem Koerper darunter" % zf, quelle="bauteile.entlueften", hinweis="Luftinsel im Druck: von Hand entlueften", rolle="vorgang"))
    return koerper, belege


def unique_zeilen(A, inverse=False, counts=False, stellen=None):
    """Wie np.unique(A, axis=0, return_inverse=..., return_counts=...) (gleiche Zeilen, gleiche lexikografische Reihenfolge, gleiche Zuordnung), aber per lexsort
    statt Strukturtyp-Sortierung: 24.11.2026 Profil Schwabentor-1122 - np.unique(axis=0) auf 2-4 Mio. Ecken/Kanten kostete in kneifkanten_schliessen + stl_schreiben
    ~100 s je Bau. Ganzzahlen bzw. auf 'stellen' Nachkommastellen gerundete Werte: Zeile als ein int64-Schluessel (wenn <= 62 Bit), sonst lexsort.
    RCPARK_BAU_SERIELL=1 = alter Weg (np.unique)."""
    A = np.asarray(A)
    if os.environ.get("RCPARK_BAU_SERIELL") == "1" or A.ndim != 2 or len(A) == 0:
        r = np.unique(A, axis=0, return_inverse=inverse, return_counts=counts)
        if not (inverse or counts): return r
        r = list(r)
        if inverse: r[1] = r[1].ravel()
        return tuple(r)
    K = None
    if np.issubdtype(A.dtype, np.integer): K = A.astype(np.int64)
    elif stellen is not None: K = np.rint(A * 10.0 ** stellen).astype(np.int64)   # A ist schon auf 'stellen' gerundet: k = A * 10^stellen ist eindeutig und ordnungstreu
    if K is not None:
        K = K - K.min(0); bits = [int(r).bit_length() for r in K.max(0)]
        if sum(bits) <= 62:                                              # Zeile -> ein int64-Schluessel (lexikografisch = numerisch), dann 1-D-unique (schnell)
            key = np.zeros(len(K), np.int64)
            for j, b in enumerate(bits): key = (key << b) | K[:, j]
            o = np.argsort(key); ks = key[o]; neu = np.empty(len(A), bool); neu[0] = True; neu[1:] = ks[1:] != ks[:-1]
        else: K = None
    if K is None:
        o = np.lexsort(A.T[::-1]); As = A[o]
        neu = np.empty(len(A), bool); neu[0] = True; neu[1:] = (As[1:] != As[:-1]).any(1)
    u = A[o[neu]]; erg = [u]                                             # gleicher Schluessel = gleiche Werte (gerundet), welcher Vertreter ist egal
    if inverse: inv = np.empty(len(A), np.intp); inv[o] = np.cumsum(neu) - 1; erg.append(inv)
    if counts: erg.append(np.diff(np.r_[np.flatnonzero(neu), len(A)]))
    return erg[0] if len(erg) == 1 else tuple(erg)


def _zahl_teile(k):
    """Zahl der zusammenhaengenden Teile eines Manifold OHNE k.decompose() (01.12.2026, RAM-Bombe: decompose() auf dem 1,5-Mio.-Dreiecke-Modell in stl_schreiben brauchte > 8 GB
    zusaetzlich; Profil tools/ram_profil.py, Marke 'kneifkanten: Start' ohne 'decompose fertig'). Zaehlung ueber das Netz (scipy, wie _fahnen_vor_dem_schreiben): Ecken-Graph der Dreiecke."""
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    me = k.to_mesh(); F = np.asarray(me.tri_verts); n = len(me.vert_properties)
    if len(F) == 0: return 0
    a = np.r_[F[:, 0], F[:, 1]]; b = np.r_[F[:, 1], F[:, 2]]
    nk, _lab = connected_components(coo_matrix((np.ones(len(a), dtype=np.int8), (a, b)), shape=(n, n)), directed=False)
    return int(nk - (n - len(np.unique(F))))


KNEIF_R_MAX_FAKTOR = 4.0    # Kneif-Klotz hoechstens 4 x Start-r (halbe Kantenlaenge); Herkunft B (abgeleitet): Start 0,25 mm -> 1 mm = 2 mm Klotz im Druck (~17 cm echt)


def kneif_r_max(r, r_max=None):
    """Absolute Obergrenze der halben Klotz-Kantenlaenge (10.12.2026, Finder kurz_20261210_004631 #23/#43): ohne Grenze wuchs r ueber 6 Runden x 1,5 und der
    Teile-Waechter x 4 auf 0,25 x 1,5^5 x 4 = 7,6 mm (Druck) = 0,66 m echt - ein Klotz in Bauteilgroesse ohne Fotobeleg. r_max None -> KNEIF_R_MAX_FAKTOR x r;
    Umgebung RCPARK_KNEIF_R_MAX (gleiche Einheit wie r) ueberschreibt."""
    if os.environ.get("RCPARK_KNEIF_R_MAX"): return float(os.environ["RCPARK_KNEIF_R_MAX"])
    return float(r_max) if r_max is not None else KNEIF_R_MAX_FAKTOR * float(r)


def kneifkanten_schliessen(koerper, r=0.02, runden=6, stellen=4, ohne_neue_teile=False, r_max=None, bericht=None):
    """Kanten, an denen sich der Koerper nur beruehrt (4 Flaechen an einer Kante, z. B. Hohlraum tippt an eine Nische): im STL 'nicht wasserdicht'.
    Um jede solche Kante einen kleinen Klotz (r) auffuellen - schliesst die Beruehrung, oeffnet nie ein Loch.
    29.11.2026 TEILE-WAECHTER (Abnahme schwabentor-1122, Kette 1128i/1129a: 2 Splitter < 0,2 mm, Volumen ~0): der Rohkoerper war EIN Teil, erst die Kloetze dieser
    Stufe (Runde 2, r 0,375 mm, Kneifkanten an der Nahtstelle der Reliefeinsaetze z 9-10 m, w01/w07) liessen 0,5 mm neben der Kante Flaechenstuecke ohne Dicke als eigene
    Teile stehen (manifold-Vereinigung nahezu deckungsgleicher Flaechen). Jetzt: steigt die Teilezahl in einer Runde, wird die Runde Klotz fuer Klotz wiederholt und jeder
    Klotz, der ein Teil abspaltet, mit 2r / 4r gesetzt (der groessere Klotz schliesst den Spalt ein, statt ihn zu schneiden); bleibt es trotzdem, wird dieser Klotz
    weggelassen und gemeldet (die Kneifkante bleibt dann fuer das Tor sichtbar - lieber eine gemeldete Kante als ein stiller Splitter).
    Nur stl_schreiben (Druckmassstab, letzter Schritt) setzt ohne_neue_teile=True; aushoehlen (r 2 cm, Hohlraum-Kanten) bleibt beim alten Stand - dort meldete der Waechter
    im Probelauf 13-28 'abspaltende' Kloetze, die der Rohkoerper vor stl_schreiben NICHT als Teile hatte (1 Teil) -> nicht noetig, haette Kneifkanten offen gelassen."""
    def klotz(a_, b_, rr):
        o = np.array([[sx, sy, sz] for sx in (-rr, rr) for sy in (-rr, rr) for sz in (-rr, rr)])
        return M.hull_points(np.r_[a_ + o, b_ + o].tolist())
    # 10.12.2026 OBERGRENZE (Befund Kasten Nordkonsole, kurz_20261210_004631): Klotz nie groesser als r_max (halbe Kante); was groesser muesste, bleibt offen und wird
    # als 'weggelassen (Obergrenze)' gemeldet - lieber eine gemeldete Kneifkante als ein erfundener Kasten. bericht (dict) bekommt Zaehler/Orte fuer Tests/Belege.
    rmax = kneif_r_max(r, r_max); weg_gr = []; rep = bericht if isinstance(bericht, dict) else {}
    rep.update(r_max=rmax, weggelassen_obergrenze=0, orte_obergrenze=[], offen_ende=0, r_benutzt=[])
    _marke("kneifkanten: Start %d Dreiecke" % koerper.num_tri()); n_teile = _zahl_teile(koerper) if ohne_neue_teile else None; _marke("kneifkanten: decompose fertig, %s Teile" % n_teile)
    for runde in range(runden):
        me = koerper.to_mesh(); _marke("kneifkanten: to_mesh fertig"); V = np.array(me.vert_properties)[:, :3].astype(np.float64); F = np.asarray(me.tri_verts)
        _marke("kneifkanten: vor unique V=%d" % len(V)); vq, inv = unique_zeilen(np.round(V, stellen), inverse=True, stellen=stellen); _marke("kneifkanten: unique V fertig"); F = inv[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        e = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1); _marke("kneifkanten: vor unique Kanten %d" % len(e)); u, cnt = unique_zeilen(e, counts=True); bad = u[cnt > 2]; _marke("kneifkanten: %d Kneifkanten" % len(bad))
        if not len(bad): rep["offen_ende"] = 0; break
        rep["offen_ende"] = int(len(bad))
        _flut = int(os.environ.get("RCPARK_KNEIF_FLUT_MAX", KNEIF_FLUT_MAX))
        if len(bad) > _flut:                                              # 01.12.2026 KET48: Flut = Fehler weiter vorn (Splitter), nicht hier reparierbar
            raise SystemExit("KNEIFKANTEN-FLUT: %d Kneifkanten > %d (RCPARK_KNEIF_FLUT_MAX) bei %d Dreiecken, %s Teilen - Abbruch statt Einfrieren "
                             "(KET48: Vereinigung aller Kloetze + Teile-Waechter Klotz fuer Klotz am Vollmodell = > 22 GB / Stunden). Ursache weiter vorn suchen "
                             "(z. B. mindestwand-Splitter: viele Teile mit ~0 Volumen); nicht die Grenze erhoehen" % (len(bad), _flut, koerper.num_tri(), n_teile))
        r_n = r * (1.5 if runde else 1.0)                               # an gekruemmten Flaechen (Bogenlaibung) wandert die Beruehrung sonst nur weiter
        if r_n > rmax + 1e-12:
            # 10.12.2026 GRENZE NACH WIRKUNG (Folgeauftrag Kurzkette 030824: mit absoluter Grenze 4 statt 2 offene Kneifkanten): ueber r_max darf ein Klotz weiter
            # wachsen, wenn er (fast) ganz im Koerper liegt - Mass ist das NEU hinzukommende Volumen (Klotz minus Koerper) <= ein Klotz der Groesse r_max ((2 r_max)^3).
            # Der erfundene Kasten (Nordkonsole 004631: +1562 mm3 an einer 40-mm-Kante) bleibt weg, eine Kneifkante in einer Nische schliesst. Teile-Waechter gilt weiter.
            r = r_n; vmax = (2.0 * rmax) ** 3; neu = koerper; zu = []; weg = []
            for a_, b_ in vq[bad]:
                k_ = klotz(a_, b_, r); zus = float((k_ - neu).volume())
                if zus <= vmax:
                    t_ = neu + k_
                    if n_teile is None or _zahl_teile(t_) <= n_teile: neu = t_; zu.append(zus); continue
                weg.append(0.5 * (a_ + b_))
            rep.setdefault("wirkung_zugelassen", []).extend(round(z_, 6) for z_ in zu)
            if not zu:                                                    # nichts mehr wirkungsarm schliessbar -> offen lassen, melden
                weg_gr += weg
                print(f"kneifkanten Obergrenze: Runde {runde + 1} braeuchte r {r_n:.4g} > r_max {rmax:.4g}, Zusatzvolumen > {vmax:.4g} -> {len(bad)} Kneifkanten weggelassen (offen)"
                      + (" bei " + ", ".join("(%.3f %.3f %.3f)" % tuple(p) for p in weg[:4]) if weg else ""), flush=True)
                break
            print(f"kneifkanten Wirkungsgrenze: Runde {runde + 1} r {r:.4g} > r_max {rmax:.4g}: {len(zu)} Kloetze im Koerper zugelassen (Zusatzvolumen max {max(zu):.4g} <= {vmax:.4g}), "
                  f"{len(weg)} zurueckgestellt" + (" bei " + ", ".join("(%.3f %.3f %.3f)" % tuple(p) for p in weg[:4]) if weg else ""), flush=True)
            koerper = neu; continue
        r = r_n; rep["r_benutzt"].append(round(float(r), 6)); groesse = [f_ for f_ in (1.0, 2.0, 4.0) if r * f_ <= rmax + 1e-12]
        # 01.12.2026 RAM-Bombe (Generator > 13 GB in stl_schreiben, Profil tools/ram_profil.py): jeder Klotz einzeln auf das ganze Feinmodell = lazy Kette mit tausenden Vereinigungen.
        # Jetzt: die kleinen Kloetze zuerst fuer sich (batch_boolean), dann EINE Vereinigung mit dem Koerper (Vereinigung ist assoziativ; gleiche Gestalt, Netzreihenfolge anders).
        neu = koerper + M.batch_boolean([klotz(a_, b_, r) for a_, b_ in vq[bad]], OpType.Add); neu.num_tri()
        n_neu = _zahl_teile(neu) if n_teile is not None else None
        if n_teile is not None and n_neu > n_teile:                      # Runde spaltet Teile ab -> Klotz fuer Klotz
            neu = koerper; groesser = []; weg = []
            for a_, b_ in vq[bad]:
                for f_ in groesse:                                       # 2r/4r nur bis zur Obergrenze r_max
                    t_ = neu + klotz(a_, b_, r * f_)
                    if _zahl_teile(t_) <= n_teile: neu = t_; (groesser.append(f_) if f_ > 1 else None); break
                else: weg.append(0.5 * (a_ + b_))
            print(f"kneifkanten Teile-Waechter: Runde {runde + 1} spaltete Teile ab -> {len(groesser)} Kloetze vergroessert ({'/'.join('%gr' % f_ for f_ in groesse[1:]) or 'keine Vergroesserung unter r_max'}), {len(weg)} weggelassen"
                  + (" bei " + ", ".join("(%.3f %.3f %.3f)" % tuple(p) for p in weg[:4]) if weg else ""), flush=True)
        elif n_teile is not None: n_teile = n_neu                         # Kloetze duerfen Teile verbinden (Zahl sinkt) - neue Bezugszahl
        koerper = neu
        print("kneifkanten geschlossen:", len(bad))
    rep["weggelassen_obergrenze"] = len(weg_gr); rep["orte_obergrenze"] = [[round(float(x), 4) for x in p] for p in weg_gr[:50]]
    return koerper


def massstab(koerper, faktor, drehpunkt): return koerper.translate((-drehpunkt[0], -drehpunkt[1], -drehpunkt[2])).scale((faktor, faktor, faktor)).translate(drehpunkt)


def zwischenstand(koerper, name, muster=("relief/*.npz", "dach.json", "objekt.json", "audit/zyl_*.json", "audit/fenster_auto.json"), extra=()):
    """ZWISCHENSPEICHER im Generator (Aufgabenliste 1b, 16.11.2026): koerper = zwischenstand(koerper, "nord") an festen Stellen des Generators.
    Schluessel = Generatortext BIS zu dieser Zeile + Inhalt von bauteile.py/relief_einsatz.py/dach_bauen.py + Groesse/Zeit der Eingabedateien (muster, relativ zu modelle/<objekt>/)
    + Umgebungsvariablen (SCALE, WAND_MM, MINMM, OHNE_*) + extra. Treffer: der gespeicherte Koerper wird geladen, der bis hierher aufgebaute (noch nicht ausgerechnete) Baum verworfen -
    manifold3d rechnet erst bei der Ausgabe, deshalb kostet der Code davor dann fast nichts. Kein Treffer: ausrechnen, speichern, den GESPEICHERTEN Stand weitergeben (kalter und warmer Lauf sind so gleich).
    Wer am Generator Zeile N aendert, rechnet nur ab dem letzten Zwischenstand davor neu. OHNE_CACHE=1 schaltet ab. Ablage: /media/oem/scan/rc-park_daten/gen_cache/<objekt>/ (je Name nur der neueste Stand).
    Grenze: Dateien, die der Generator ausserhalb von `muster` liest, muessen ueber muster/extra gemeldet werden - sonst alter Stand trotz neuer Eingabe."""
    import inspect, hashlib, glob, os, time
    if os.environ.get("OHNE_CACHE") == "1": return koerper
    from manifold3d import Mesh64
    fr = inspect.stack()[1]; gen = os.path.abspath(fr.filename); h = hashlib.sha1("\n".join(open(gen).read().split("\n")[:fr.lineno]).encode()); td = os.path.dirname(os.path.abspath(__file__))
    for t_ in ("bauteile.py", "relief_einsatz.py", "dach_bauen.py"): h.update(open(os.path.join(td, t_), "rb").read())
    od = gen[:-len("_gen.py")] if gen.endswith("_gen.py") else os.path.splitext(gen)[0]
    for mu in muster:
        for f in sorted(glob.glob(os.path.join(od, mu))): st = os.stat(f); h.update(f"{os.path.relpath(f, od)}|{st.st_size}|{st.st_mtime_ns}".encode())
    h.update(repr(sorted((k, v) for k, v in os.environ.items() if k in ("SCALE", "WAND_MM", "MINMM") or k.startswith("OHNE_"))).encode()); h.update(repr(extra).encode())
    cd = os.path.join("/media/oem/scan/rc-park_daten/gen_cache", os.path.basename(od)); cf = os.path.join(cd, f"{name}_{h.hexdigest()[:16]}.npz"); t0 = time.time()

    import json as _js; fn = koerper if callable(koerper) else None      # TEURE SCHRITTE (aushoehlen: 80 s am Turm): koerper, info = zwischenstand(lambda: (aushoehlen(...), dict(...)), "hohl") - die Funktion laeuft nur ohne Treffer

    def laden():
        Z = np.load(cf); m = M(Mesh64(vert_properties=Z["V"], tri_verts=Z["F"], merge_from_vert=Z["mf"], merge_to_vert=Z["mt"]))
        return (m, _js.loads(str(Z["info"]))) if m.status().name == "NoError" and not m.is_empty() else None
    if os.path.exists(cf):
        try:
            m = laden()
            if m is not None: print(f"zwischenstand {name}: geladen ({time.time() - t0:.1f} s)", flush=True); return m if fn else m[0]
        except Exception as e: print(f"zwischenstand {name}: Datei unbrauchbar ({str(e)[:60]}) - rechne neu", flush=True)
    info = {}
    if fn: koerper, info = fn()
    try:
        me = koerper.to_mesh64(); os.makedirs(cd, exist_ok=True)
        for alt in glob.glob(os.path.join(cd, f"{name}_*.npz")): os.remove(alt)
        np.savez(cf[:-4] + ".tmp.npz", V=np.asarray(me.vert_properties)[:, :3], F=np.asarray(me.tri_verts), mf=np.asarray(me.merge_from_vert), mt=np.asarray(me.merge_to_vert), info=_js.dumps(info)); os.replace(cf[:-4] + ".tmp.npz", cf); m = laden()      # 16.11.2026: erst fertig schreiben, dann umbenennen (abgebrochener Lauf hinterlaesst keinen halben Stand)
        if m is None: os.remove(cf); print(f"zwischenstand {name}: gespeicherter Stand nicht ladbar - ohne Zwischenspeicher weiter", flush=True); return (koerper, info) if fn else koerper
        print(f"zwischenstand {name}: gerechnet und gespeichert ({time.time() - t0:.1f} s, {len(Z_F(me)) // 1000}k Dreiecke)", flush=True); return m if fn else m[0]
    except Exception as e: print(f"zwischenstand {name}: nicht gespeichert ({type(e).__name__}: {str(e)[:80]})", flush=True); return (koerper, info) if fn else koerper


def Z_F(me): return np.asarray(me.tri_verts)


def fahnen_schwellen():
    """Fahnen-Dreieck (Netzguete, nicht Gestalt): laengste Kante L > 25 x MINMM (20 mm bei 0,8 mm) UND Hoehe h < L / 20. ANNAHME: Faktoren 25/20 so gewaehlt,
    dass ein 1-mm-Gesimsband erst ab 20 mm Kantenlaenge zaehlt; der Faecher der 1128i-Wand w04 (Kanten bis 431 mm, h 0,003-4 mm) faellt klar darueber."""
    return 25.0 * float(os.environ.get("MINMM", "0.8")), 20.0


def fahnen_maske(V, F, l_min=None, q=None):
    """Vektorisiert: True je Dreieck, das eine Fahne ist (L > l_min und L / h > q, h = 2 x Flaeche / L). V in mm (Druckmassstab)."""
    l0, q0 = fahnen_schwellen(); l_min = l0 if l_min is None else l_min; q = q0 if q is None else q
    T = np.asarray(V, np.float64)[np.asarray(F)]
    L = np.stack([np.linalg.norm(T[:, 0] - T[:, 1], axis=1), np.linalg.norm(T[:, 1] - T[:, 2], axis=1), np.linalg.norm(T[:, 2] - T[:, 0], axis=1)], 1).max(1)
    h = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / np.maximum(L, 1e-12)
    return (L > l_min) & (L > q * h)


def _fahnen_seriell(V, F, l_min=None, q=None, tol=0.002, runden=16):
    """FAHNEN (lange, 1/20 bis 1/100000 schmale Dreiecke) im fertigen Netz aufloesen, OHNE die Form zu aendern - Netzguete, keine Gestalt.
    Anlass 28.11.2026 (Kette 1128i, schwabentor-1122): manifold3d trianguliert eine grosse EBENE Flaeche (Wand w04 ohne Relief, 124 x 414 mm; 89 % der Fahnen aber in den ebenen Relief-Schichten von w01 hinter dem Vorbau) als Faecher von
    EINER Ecke zu den vielen Ecken der Gegenkante (Ortstein-Verzahnung, 0,8-mm-Stufen): 19 522 Dreiecke mit Kante > 60 mm, bis 431 mm lang und 0,003 mm breit.
    Im vollen STL eben (Ebenenrest 0,4 um), aber die Quadrik-Vereinfachung der 3D-Seite (fast_simplification, 300k) klappt die Faecher zu einer sichtbaren
    schraegen 'Fahne' quer ueber die Wand. Weg: (1) laengste Kante jeder Fahne in der Mitte teilen - der neue Punkt liegt AUF der Kante, beide Nachbardreiecke
    werden mitgeteilt (wasserdicht, Form exakt gleich); (2) Delaunay-Kantenflips nur, wo das Viereck eben ist (jeder der 4 Punkte <= tol mm zur Ebene der anderen
    drei) und das Flippen nicht faltet; wiederholen bis keine Fahne bleibt oder 'runden' erreicht. Kanten mit != 2 Dreiecken bleiben unangetastet (Rest zaehlt das Tor).
    Rueckgabe V (float64), F (int64), dict(vorher, nachher, teilungen, flips)."""
    import time; t_start = time.time()
    l0, q0 = fahnen_schwellen(); l_min = l0 if l_min is None else l_min; q = q0 if q is None else q
    V = np.asarray(V, np.float32).astype(np.float64); F = np.asarray(F, np.int64)      # 28.11. (Bau 1128i im Worktree: 18 Koerper, nicht wasserdicht): alles in float32-Lagen
    fm = fahnen_maske(V, F, l_min, q); info = dict(vorher=int(fm.sum()), nachher=int(fm.sum()), teilungen=0, flips=0, abgelehnt_doppelt=0)
    if not fm.any(): return V, F, info
    # Nur der betroffene Bereich wird in Python-Strukturen geladen (3,5 Mio. Dreiecke als Listen/Dict = > 15 GB): FL = geladene/geaenderte Dreiecke, E = Kante -> Dreiecke,
    # jede Kante in E ist VOLLSTAENDIG (alle Dreiecke, die sie gerade haben); ungeladene Dreiecke sind unveraendert und werden ueber die sortierte Kantentabelle gefunden.
    nV, nF = len(V), len(F); NEU = []; FL = {}; E = {}; zaehler = [nF]
    hk = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1); hs = hk[:, 0] * (nV + 1) + hk[:, 1]; hf = np.tile(np.arange(nF), 3)
    o_ = np.argsort(hs, kind="stable"); hs, hf = hs[o_], hf[o_]; del hk, o_
    def kante_laden(k):
        if k in E: return
        s = k[0] * (nV + 1) + k[1]
        if k[1] >= nV: E[k] = []; return                                         # Kante mit neuem Punkt existiert nur in geladenen Dreiecken
        i0, i1 = np.searchsorted(hs, s, "left"), np.searchsorted(hs, s, "right"); E[k] = [int(f_) for f_ in hf[i0:i1] if int(f_) not in FL]
    def laden(fi):
        if fi in FL: return
        a, b, c = (int(x) for x in F[fi])
        for x, y in ((a, b), (b, c), (c, a)): kante_laden((x, y) if x < y else (y, x))
        FL[fi] = [a, b, c]
    def fl(fi): return FL[fi] if fi in FL else [int(x) for x in F[fi]]
    VL = V.tolist(); import struct; _f32 = struct.Struct("<3f")
    LAGE = None                                                                      # float32-Lage -> Punkt (erst beim ersten Teilen gebaut)
                                                                   # Punktrechnung in reinem Python (3er-Tupel): numpy je 3-Vektor ~50x langsamer
    def pt(i): return VL[i] if i < nV else NEU[i - nV]
    def sub(p_, q_): return (p_[0] - q_[0], p_[1] - q_[1], p_[2] - q_[2])
    def kreuz(u, v): return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    def skal(u, v): return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]
    def lang(u): return math.sqrt(u[0] * u[0] + u[1] * u[1] + u[2] * u[2])
    def kante_weg(k, fi):
        L_ = E.get(k)
        if L_ is not None:
            if fi in L_: L_.remove(fi)
            if not L_: del E[k]
    def kante_dazu(x, y, fi): E.setdefault((x, y) if x < y else (y, x), []).append(fi)
    def laengste(fi):
        a, b, c = fl(fi); pa, pb, pc = pt(a), pt(b), pt(c); d = [(lang(sub(pa, pb)), a, b), (lang(sub(pb, pc)), b, c), (lang(sub(pc, pa)), c, a)]
        return max(d)
    def ist_fahne(fi):
        a, b, c = fl(fi); pa, pb, pc = pt(a), pt(b), pt(c); Lm, _, _ = laengste(fi); h = lang(kreuz(sub(pb, pa), sub(pc, pa))) / max(Lm, 1e-12)
        return Lm > l_min and Lm > q * h
    def teilen(x, y):
        k = (x, y) if x < y else (y, x); kante_laden(k); fs = E.get(k)
        if fs is None or len(fs) != 2: return []
        for fi in fs: laden(fi)
        fs = E.get(k)
        if fs is None or len(fs) != 2: return []
        px, py = pt(x), pt(y); mp = _f32.unpack(_f32.pack(0.5 * (px[0] + py[0]), 0.5 * (px[1] + py[1]), 0.5 * (px[2] + py[2])))   # STL speichert float32: Mittelpunkt GLEICH so runden
        nonlocal LAGE
        if LAGE is None: LAGE = {tuple(r_): i_ for i_, r_ in enumerate(VL)}
        if mp in LAGE: info["abgelehnt_doppelt"] += 1; return []                    # faellt in float32 auf einen vorhandenen Punkt -> nach dem Einlesen verschweisst = Lappen/Loch
        m = nV + len(NEU); NEU.append(mp); LAGE[mp] = m; neu = []
        for fi in list(fs):
            f = FL[fi]; i = [j for j in range(3) if f[j] not in (x, y)][0]; r = f[i]; p_, q_ = f[(i + 1) % 3], f[(i + 2) % 3]   # Reihenfolge r -> p -> q
            nf = zaehler[0]; zaehler[0] += 1; FL[fi] = [r, p_, m]; FL[nf] = [r, m, q_]
            kante_weg(k, fi); kante_weg((min(q_, r), max(q_, r)), fi); kante_dazu(q_, r, nf)
            kante_dazu(p_, m, fi); kante_dazu(m, q_, nf); kante_dazu(r, m, fi); kante_dazu(r, m, nf); neu += [fi, nf]
        info["teilungen"] += 1; return neu
    def eben(pa, pb, pc, pd):
        for s_ in ((pa, pb, pc, pd), (pa, pb, pd, pc), (pc, pd, pa, pb), (pc, pd, pb, pa)):
            n_ = kreuz(sub(s_[1], s_[0]), sub(s_[2], s_[0])); ln = lang(n_)
            if ln < 1e-12 or abs(skal(sub(s_[3], s_[0]), n_)) / ln > tol: return False
        return True
    def winkel(pa, pb, pc):   # Winkel bei pa
        u, v = sub(pb, pa), sub(pc, pa); return math.acos(max(-1.0, min(1.0, skal(u, v) / max(lang(u) * lang(v), 1e-18))))
    def flip(k):
        kante_laden(k); fs = E.get(k)
        if fs is None or len(fs) != 2: return []
        f1, f2 = fs; a, b = k
        c = [v for v in fl(f1) if v not in k]; d = [v for v in fl(f2) if v not in k]
        if len(c) != 1 or len(d) != 1: return []
        c, d = c[0], d[0]
        kd = (min(c, d), max(c, d)); kante_laden(kd)
        if c == d or E.get(kd): return []                                            # Diagonale gibt es schon -> nicht-mannigfaltig
        pa, pb, pc, pd = pt(a), pt(b), pt(c), pt(d)
        u1, v1, u2, v2 = sub(pa, pc), sub(pb, pc), sub(pa, pd), sub(pb, pd)          # Delaunay: Winkel bei c + Winkel bei d > pi <=> sin(Summe) < 0 (ohne acos)
        if skal(u1, v1) * lang(kreuz(u2, v2)) + lang(kreuz(u1, v1)) * skal(u2, v2) >= -1e-12 * lang(u1) * lang(v1) * lang(u2) * lang(v2): return []   # schon Delaunay
        if not eben(pa, pb, pc, pd): return []
        laden(f1); laden(f2)
        g1, g2 = FL[f1], FL[f2]; i = g1.index(c); x_, y_ = g1[(i + 1) % 3], g1[(i + 2) % 3]      # f1 = c -> x_ -> y_ (x_, y_ = a/b in Umlaufrichtung)
        n1_, n2_ = kreuz(sub(pt(g1[1]), pt(g1[0])), sub(pt(g1[2]), pt(g1[0]))), kreuz(sub(pt(g2[1]), pt(g2[0])), sub(pt(g2[2]), pt(g2[0])))
        if skal(n1_, n2_) <= 0: return []                                             # Falte (Dreiecke uebereinander) - nie flippen
        t1, t2 = [c, x_, d], [c, d, y_]; a_neu = 0.0
        for t in (t1, t2):
            nt = kreuz(sub(pt(t[1]), pt(t[0])), sub(pt(t[2]), pt(t[0])))
            if skal(nt, n1_) <= 0 or skal(nt, n2_) <= 0: return []                    # Viereck nicht konvex -> Flip wuerde falten
            a_neu += lang(nt)
        a_alt = lang(n1_) + lang(n2_)
        if abs(a_neu - a_alt) > 1e-6 * a_alt + 1e-9: return []                         # Flaeche muss gleich bleiben (Form unveraendert)
        E.pop(k, None); E.pop(kd, None); kante_weg((min(y_, c), max(y_, c)), f1); kante_weg((min(x_, d), max(x_, d)), f2)
        FL[f1], FL[f2] = t1, t2; kante_dazu(c, d, f1); kante_dazu(c, d, f2); kante_dazu(x_, d, f1); kante_dazu(y_, c, f2)
        info["flips"] += 1
        return [(min(c, x_), max(c, x_)), (min(x_, d), max(x_, d)), (min(d, y_), max(d, y_)), (min(y_, c), max(y_, c))]
    def zusammen():
        F2 = F.copy()
        if FL:
            ids = np.fromiter(FL.keys(), np.int64, len(FL)); T_ = np.array([FL[i] for i in ids.tolist()], np.int64)
            alt = ids < nF; F2[ids[alt]] = T_[alt]; o2 = np.argsort(ids[~alt]); F2 = np.r_[F2, T_[~alt][o2]]
        return (np.r_[V, np.array(NEU, np.float64).reshape(-1, 3)] if NEU else V), F2
    def kanten_von(fis):
        kq = set()
        for fi in fis:
            a, b, c = fl(fi); kq.update({(min(a, b), max(a, b)), (min(b, c), max(b, c)), (min(c, a), max(c, a))})
        return list(kq)
    def flippen(kq):
        n_ = 0; grenze_ = 20 * len(kq) + 1000; drin = set(kq)                        # Kante nur einmal in der Schlange (sonst bis 4x dieselbe Pruefung)
        while kq and n_ < grenze_:
            k_ = kq.pop(); drin.discard(k_); r = flip(k_)
            if r:
                n_ += 1
                for e_ in r:
                    if e_ not in drin: drin.add(e_); kq.append(e_)
    offen = [int(i) for i in np.flatnonzero(fm)]
    flippen(kanten_von(offen))                                                       # (0) ohne diesen Schritt 1128i 83 statt 52 s, 112k statt 83k Teilungen (28.11.); erst Delaunay im ebenen Bereich: Faecher -> breitere Dreiecke
    for _ in range(runden):
        offen = [fi for fi in offen if ist_fahne(fi)]
        if not offen: break
        beruehrt = set(); geteilt = set()
        for fi in offen:                                                              # (1) je Fahne die laengste Kante EINMAL je Runde teilen (halbiert lange Kanten)
            if not ist_fahne(fi): continue
            _, x, y = laengste(fi); k = (min(x, y), max(x, y))
            if k in geteilt: continue
            geteilt.add(k); beruehrt.update(teilen(x, y))
        if not beruehrt: break                                                        # nichts mehr teilbar (Rest an nicht-mannigfaltigen Kanten)
        flippen(kanten_von(beruehrt))                                                 # (2) Delaunay-Flips im ebenen Bereich
        ids = list(FL); T_ = np.array([FL[i] for i in ids], np.int64)
        P_ = np.r_[V, np.array(NEU, np.float64).reshape(-1, 3)] if NEU else V
        offen = [ids[j] for j in np.flatnonzero(fahnen_maske(P_, T_, l_min, q))]     # nur geladene Dreiecke koennen sich geaendert haben
    V2, F2 = zusammen(); info["nachher"] = int(fahnen_maske(V2, F2, l_min, q).sum()); info["sekunden"] = round(time.time() - t_start, 1)
    return V2, F2, info


def _schalenband(solid, R, e, scheiben=None):
    """band = R - hohlraum(solid, e), SCHEIBENWEISE in z (01.12.2026, RAM-Bombe: mindestwand erodierte das ganze Feinmodell (~1 Mio. Dreiecke) auf einmal, Generator > 13 GB).
    Die Erosion wirkt nur auf Abstand e: eine z-Scheibe [a, b] braucht den Koerper nur in [a - m, b + m] mit m > e (Rand der Scheibe liegt dann ausserhalb des Kerns).
    Je Scheibe: Koerper auf [a-m, b+m] beschneiden, erodieren, Kern [a, b] von R minus Erosion = Teilband; Vereinigung der Teilbaender = band. Gleiche Gestalt, Netzreihenfolge anders.
    scheiben: Standard RCPARK_MINDESTWAND_SCHEIBEN (8); 1 = alte Rechnung in einem Stueck."""
    n = int(os.environ.get("RCPARK_MINDESTWAND_SCHEIBEN", "8")) if scheiben is None else scheiben
    if n <= 1: return R - hohlraum(solid, e)
    b = np.asarray(solid.bounding_box()); z0, z1 = float(b[2]), float(b[5]); m = 1.25 * e + 0.05; G = 1e4
    box = lambda a, c: M.cube((2 * G, 2 * G, c - a)).translate((-G, -G, a))
    band = None
    for i in range(n):
        a = z0 + (z1 - z0) * i / n; c = z0 + (z1 - z0) * (i + 1) / n if i < n - 1 else z1 + 1.0
        a_ = a if i else z0 - 1.0
        teil = (solid ^ box(a_ - m, c + m)); teil.num_tri()
        er = hohlraum(teil, e); er.num_tri(); del teil
        kern = box(a_, c); bi = (R ^ kern) - er; bi.num_tri()
        band = bi if band is None else band + bi
        band.num_tri()
    return band


def mindestwand(model, k=None, min_mm=None):
    """DRUCKBARKEIT HOHLWAND (30.11.2026, Blindpruefer Befund 6: Turm hohl mit 1,2 mm Schale, wo NACH aushoehlen Fugen/Relief/Ruecksprunge einschneiden
    ueber 1800 Querschnitte < 0,8 mm). Generisch, am FERTIGEN Modell (Druck-mm): Schale = Hohlraum minus (Modell + Hohlraum, um min_mm erodiert); dieses Band
    (nur dort nicht leer, wo die Wand duenner als min_mm ist) wird dem Modell zugeschlagen - der Hohlraum weicht nach innen zurueck, die Aussenseite (Gestalt aus
    Fotokanten) bleibt unberuehrt. Fensterdurchbrueche und Entlueftungsschaechte von aushoehlen/entlueften bleiben offen.
    k = Modell-mm je Meter (Standard 1000/SCALE), min_mm Standard MINMM (0,8). Ohne Hohlraum (kein aushoehlen) unveraendert.
    -> (model, info dict(band_mm3, min_mm)) | (model, None)."""
    raum = HOHL.get("raum")
    # 03.12.2026 Nutzer: "Mindestwand-Stufe raus aus der Kette" (Rueckrechnung-Agent: 23 982 Kneifkanten nach mindestwand -> KNEIFKANTEN-FLUT, Bau bricht ab;
    # Druckbarkeit zurueckgestellt). Nur noch mit MIT_MINDESTWAND=1 (OHNE_MINDESTWAND=1 bleibt aus).
    if raum is None or os.environ.get("MIT_MINDESTWAND", "0") != "1" or os.environ.get("OHNE_MINDESTWAND") == "1": return model, None
    k = 1000.0 / float(os.environ.get("SCALE", "87")) if k is None else k; mm = float(os.environ.get("MINMM", "0.8")) if min_mm is None else min_mm
    R = raum.scale((k, k, k)); bm, br = np.asarray(model.bounding_box()), np.asarray(R.bounding_box())
    if (br[:3] < bm[:3] - 1e-3).any() or (br[3:] > bm[3:] + 1e-3).any(): return model, None      # anderes Teil (Druckstueck, Nachbar) im selben Prozess: nicht anfassen
    SCH = [s_.scale((k, k, k)) for s_ in HOHL.get("schaechte", [])]
    e = 1.5 * mm; dk = float(HOHL.get("d") or 0.0) * k  # 8-Richtungs-Erosion (Achteck): an Kanten von Durchbruechen misst sie schraeg nur cos 45 -> Zuschlag 1,5 (Finne >= 1,06 x mm)
    if abs(e - dk) < 0.03: e = dk - 0.03 if (dk - 0.03) * 0.7071 >= mm else dk + 0.03   # e == Schalenstaerke: Flaechen deckungsgleich -> Null-Dicke-Splitter/Kneifkanten
    band = _schalenband(model + R, R, e)
    if HOHL.get("schnitte") is not None: band = band - HOHL["schnitte"].scale((k, k, k))   # Fensterdurchbrueche offen
    for S_ in SCH: band = band - S_ - S_.translate((0.0, 0.0, e))                      # Entlueftungsschacht + Kappe darueber offen
    v = band.volume()
    if v <= 1e-9: return model, dict(band_mm3=0.0, min_mm=mm)
    return model + band, dict(band_mm3=round(float(v), 3), min_mm=mm)


def splitter_entfernen(koerper, vol_min=1e-5):
    """Komponenten mit Volumen < vol_min entfernen, OHNE Manifold.decompose() (18.12.2026, P0-C Runde 3: decompose braucht Speicher ~ Komponenten x Dreiecke;
    Schwabentor mit gedrehten Turmwaenden lief damit > 11 GB RAM + 14 GB Swap in den OOM, Pruefkoerper 330k Dreiecke/800 Komponenten: +290 MB).
    Hier: Zusammenhang ueber gemeinsame Ecken des Netzes (scipy), Volumen je Komponente als Tetraeder-Summe, Netz der Rest-Komponenten neu als Manifold.
    -> (koerper, n_komponenten, n_splitter). Unveraenderter Koerper, wenn nichts zu entfernen ist."""
    import manifold3d as m3
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    me = koerper.to_mesh(); V = np.asarray(me.vert_properties)[:, :3].astype(np.float64); F = np.asarray(me.tri_verts).astype(np.int64)
    if len(F) == 0: return koerper, 0, 0
    nv = len(V)
    mf = np.asarray(me.merge_from_vert, np.int64).ravel() if me.merge_from_vert is not None and len(me.merge_from_vert) else np.zeros(0, np.int64)
    mt = np.asarray(me.merge_to_vert, np.int64).ravel() if me.merge_to_vert is not None and len(me.merge_to_vert) else np.zeros(0, np.int64)
    r = np.concatenate([F[:, 0], F[:, 1], mf]); c = np.concatenate([F[:, 1], F[:, 2], mt])          # Kanten + Naht-Ecken (Eigenschafts-Naehte)
    nk, lab = connected_components(coo_matrix((np.ones(len(r), np.int8), (r, c)), shape=(nv, nv)), directed=False)
    if nk <= 1: return koerper, int(nk), 0
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    vol = np.bincount(lab[F[:, 0]], weights=np.einsum("ij,ij->i", A, np.cross(B, C)) / 6.0, minlength=nk)
    hat_tri = np.bincount(lab[F[:, 0]], minlength=nk) > 0
    klein = hat_tri & (np.abs(vol) < vol_min)
    if not klein.any(): return koerper, int(hat_tri.sum()), 0
    keep = ~klein[lab[F[:, 0]]]
    Fk = F[keep]; used = np.unique(Fk); neu_ = -np.ones(nv, np.int64); neu_[used] = np.arange(len(used))
    kw = dict(vert_properties=np.ascontiguousarray(V[used], np.float32), tri_verts=np.ascontiguousarray(neu_[Fk], np.uint32))
    if len(mf):
        ok = (neu_[mf] >= 0) & (neu_[mt] >= 0)
        if ok.any(): kw.update(merge_from_vert=np.ascontiguousarray(neu_[mf[ok]], np.uint32), merge_to_vert=np.ascontiguousarray(neu_[mt[ok]], np.uint32))
    k2 = m3.Manifold(m3.Mesh(**kw))
    if k2.status() != m3.Error.NoError or k2.is_empty(): return koerper, int(hat_tri.sum()), 0       # Rueckfall: lieber Splitter behalten als Koerper verlieren
    return k2, int(hat_tri.sum()), int(klein.sum())


def stl_schreiben(model, pfad, kopf=b"rcpark"):
    """Binaeres STL; Ecken auf 1 Mikrometer verschweisst, entartete Dreiecke entfernt (sonst fallen Splitter als Einzelkoerper heraus)."""
    import os
    if model.num_tri() == 0 or model.status() != model.status().__class__.NoError:   # 24.11.2026 (1122u): leeres Modell nie als STL schreiben - Generator bricht ab statt still Erfolg zu melden
        raise SystemExit("stl_schreiben: Modell LEER oder ungueltig (%s, %d Dreiecke) - kein STL geschrieben: %s" % (model.status(), model.num_tri(), pfad))
    model, mw_ = mindestwand(model)                                                     # 30.11.2026: Hohlschale nie unter MINMM (Fugen/Relief nach aushoehlen)
    if mw_: print("mindestwand: %.1f mm3 Schale innen ergaenzt (Wand >= %.1f mm)" % (mw_["band_mm3"], mw_["min_mm"]))
    model = kneifkanten_schliessen(model, r=0.25, stellen=3, ohne_neue_teile=os.environ.get("OHNE_KNEIF_WAECHTER") != "1")   # im Druckmassstab (mm); Teile-Waechter 29.11.2026: Beruehrkanten, die erst nach dem Skalieren zusammenfallen (16.11.2026 Blendmasswerk)
    mesh = model.to_mesh(); V = np.array(mesh.vert_properties)[:, :3]; F = np.asarray(mesh.tri_verts)
    vq, inv = unique_zeilen(np.round(V.astype(np.float64), 3), inverse=True, stellen=3); F = inv[F]; V = vq.astype(np.float32)
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    fs = np.sort(F, axis=1); _u, inv2, cnt = unique_zeilen(fs, inverse=True, counts=True); F = F[cnt[inv2] == 1]      # Flaechenpaare mit denselben drei Ecken (Lappen ohne Dicke) entfernen
    try:                                                                 # 16.11.2026: Kruemel (<= 8 Dreiecke, z. B. 2-cm-Tetraeder nach dem Aushoehlen) fallen sonst als Einzelkoerper heraus
        from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
        e_ = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1); fi_ = np.tile(np.arange(len(F)), 3); o_ = np.lexsort((e_[:, 1], e_[:, 0])); e_, fi_ = e_[o_], fi_[o_]; g_ = np.flatnonzero((e_[1:] == e_[:-1]).all(1))      # Nachbarschaft ueber gemeinsame KANTEN (wie trimesh.split)
        # 30.11.2026 (Teilbau turm_vektor: 4-Flaechen-Tetraeder an einer Kneifkante blieb als 2. Koerper): nur Kanten mit GENAU 2 Flaechen verbinden - eine Kneifkante
        # (>= 3 Flaechen) haengt einen Kruemel nicht an den Hauptkoerper; _fahnen_vor_dem_schreiben trennt sie danach ohnehin (dann waere er ein Einzelkoerper).
        st_ = np.r_[0, np.flatnonzero((e_[1:] != e_[:-1]).any(1)) + 1]; ln_ = np.diff(np.r_[st_, len(e_)]); gl_ = np.repeat(ln_, ln_); g_ = g_[gl_[g_] == 2]
        nk_, fl_ = connected_components(coo_matrix((np.ones(len(g_)), (fi_[g_], fi_[g_ + 1])), shape=(len(F), len(F))), directed=False); F = F[np.bincount(fl_, minlength=nk_)[fl_] > 8]
    except ImportError: pass
    V, F = _fahnen_vor_dem_schreiben(V, F)
    return _stl_binaer(V, F, pfad, kopf)


def netz_kantenfehler(V, F):
    """Wie das STL nach dem Einlesen aussieht: Ecken mit gleicher float32-Lage verschweisst; Rueckgabe Zahl der Kanten mit != 2 Dreiecken (0 = wasserdicht, mannigfaltig)."""
    V = np.asarray(V, np.float32) + np.float32(0.0); _u, inv = np.unique(V.view(np.int32).reshape(-1, 3), axis=0, return_inverse=True); F = inv.ravel()[np.asarray(F)]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    e = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1); _u, c = np.unique(e[:, 0] * (int(e.max()) + 1) + e[:, 1], return_counts=True)
    return int((c != 2).sum())


def fahnen_aufloesen(V, F, l_min=None, q=None, tol=0.002):
    """Fahnen aufloesen (_fahnen_seriell) mit WAECHTER: nach dem Einlesen als float32-STL (verschweisst) darf es nicht mehr offene/nicht-mannigfaltige Kanten geben
    als vorher, sonst Rueckfall auf das Eingangsnetz (info['waechter'] nennt den Grund, das FAHNEN-TOR bleibt dann rot). Anlass 28.11.: erster Bau im Worktree 18 Koerper,
    nicht wasserdicht (neue Mittelpunkte fielen in float32 auf vorhandene Punkte). SERIELL mit Absicht: Parallelfassung je 160-mm-Zelle (8 Kerne, fork) war 42-52 s
    statt 60 s, aber eingefrorene Zellraender erzwangen 1,8x so viele Teilungen, 430 float32-Doppelpunkte und 8 Kantenfehler -> verworfen (Qualitaet vor Tempo);
    feinere Zellen (80 mm, Achtelung) waren langsamer (61-81 s)."""
    import time; t0 = time.time()
    V2, F2, info = _fahnen_seriell(V, F, l_min, q, tol)
    if info.get("teilungen", 0) or info.get("flips", 0):
        k0, k1 = netz_kantenfehler(V, F), netz_kantenfehler(V2, F2); info["kantenfehler"] = [k0, k1]
        if k1 > k0:
            info["waechter"] = "Kantenfehler nach float32 %d > vorher %d - Eingangsnetz behalten" % (k1, k0); print("fahnen_aufloesen WAECHTER: " + info["waechter"])
            V2, F2, info = np.asarray(V, np.float64), np.asarray(F, np.int64), dict(info, nachher=info["vorher"])
    info["sekunden"] = round(time.time() - t0, 1)
    return V2, F2, info


def _fahnen_vor_dem_schreiben(V, F):
    """Gemeinsamer Schritt aller STL-Schreibwege (stl_schreiben, stl_netz_schreiben): Fahnen aufloesen, Form unveraendert. OHNE_FAHNEN_AUFLOESEN=1 = alter Weg."""
    if os.environ.get("OHNE_FAHNEN_AUFLOESEN") == "1": return V, F
    V, F, fi_ = fahnen_aufloesen(V, F)                                    # 28.11.2026 (1128i 'Fahne' quer ueber die ebene Turmwand w04): Faecher-Dreiecke teilen/flippen
    if fi_["vorher"]: print("fahnen_aufloesen: Fahnen %d -> %d (%d Teilungen, %d Flips, %.1f s)" % (fi_["vorher"], fi_["nachher"], fi_["teilungen"], fi_["flips"], fi_.get("sekunden", 0.0)))
    return V, F


def _stl_binaer(V, F, pfad, kopf):
    V = np.asarray(V, np.float32); F = np.asarray(F)
    tri = V[F]; nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
    rec = np.zeros(len(F), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]); rec["n"], rec["v"] = nrm, tri; os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True)
    pfad = os.path.realpath(pfad)                  # modelle/stl/*.stl sind Verknuepfungen auf die Datenplatte - die Verknuepfung darf nicht durch eine Datei auf der Systemplatte ersetzt werden
    with open(pfad + ".teil", "wb") as f: f.write(kopf[:80].ljust(80, b" ")); f.write(np.uint32(len(F)).tobytes()); f.write(rec.tobytes())
    os.replace(pfad + ".teil", pfad)      # 16.11.2026: ein abgebrochener Bau (Speicher, Platte) liess sonst ein halbes STL liegen, das die naechste Stufe als frisch las
    return len(F)


def stl_netz_schreiben(V, F, pfad, kopf=b"rcpark"):
    """STL-Schreibpunkt fuer Generatoren OHNE stl_schreiben (eigenes Netz V/F im Druckmassstab mm: martinstor_v4/gk, schwabentor_gen, baukasten_gen, hintergrundhaus).
    28.11.2026 (Nutzer 'im Zweifel Qualitaet'): das FAHNEN-TOR in bauen_abnehmen gilt fuer jedes Objekt - deshalb hier derselbe fahnen_aufloesen wie in stl_schreiben.
    Form unveraendert: nur Ecken mit GLEICHEN float32-Koordinaten zusammengelegt (kein Runden), Dreiecke mit doppelter Ecke (Flaeche 0) weg, sonst nichts verworfen
    (keine Lappen-/Kruemel-Bereinigung wie stl_schreiben - das bleibt Sache des Generators). Rueckgabe (V, F) wie geschrieben."""
    V = np.asarray(V, np.float32) + np.float32(0.0); F = np.asarray(F, np.int64)      # + 0.0: -0.0 -> 0.0 (gleiche Lage, sonst andere Bits)
    vq, inv = unique_zeilen(V.view(np.int32).reshape(-1, 3).astype(np.int64), inverse=True); F = inv.ravel()[F]
    V = vq.astype(np.int32).view(np.float32).reshape(-1, 3)
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    V, F = _fahnen_vor_dem_schreiben(V, F)
    _stl_binaer(V, F, pfad, kopf); return np.asarray(V, np.float32), F


# ===== Generator-Bausteine (box, fbox, fcyl, frustum, prism, Bau, ...) =====
# 18.11.2026 wiederhergestellt aus Commit 711a82c1: der Umbau 497af805 (15.11.) hat sie versehentlich aus dieser Datei entfernt,
# die Martinstor-/Kaufhaus-Generatoren importieren sie weiter (martinstor_v4_gen, martinstor_gk_gen, ...). Unveraendert uebernommen.
def box(x0, x1, y0, y1, z0, z1):
    return M.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def fbox(face, u0, u1, z0, z1, n0, n1, c=(0.0, 0.0), h=(0.0, 0.0)):
    """Box an einer Fassade: u = waagrecht entlang Fassade, n = Abstand nach aussen, h = Halbmasse des Koerpers."""
    cx, cy = c; hx, hy = h
    if face == "+x": return box(cx + hx + n0, cx + hx + n1, cy + u0, cy + u1, z0, z1)
    if face == "-x": return box(cx - hx - n1, cx - hx - n0, cy - u1, cy - u0, z0, z1)
    if face == "+y": return box(cx - u1, cx - u0, cy + hy + n0, cy + hy + n1, z0, z1)
    return box(cx + u0, cx + u1, cy - hy - n1, cy - hy - n0, z0, z1)


def fcyl(face, u, z, r, n0, n1, c=(0.0, 0.0), h=(0.0, 0.0), seg=48):
    """Zylinder mit Achse senkrecht zur Fassade."""
    cx, cy = c; hx, hy = h
    cyl = M.cylinder(n1 - n0, r, circular_segments=seg)
    if face in ("+x", "-x"):
        s = 1 if face == "+x" else -1
        cyl = cyl.rotate((0, 90, 0))
        x0 = cx + hx + n0 if s > 0 else cx - hx - n1
        return cyl.translate((x0, cy + s * u, z))
    s = 1 if face == "+y" else -1
    cyl = cyl.rotate((-90, 0, 0))
    y0 = cy + hy + n0 if s > 0 else cy - hy - n1
    return cyl.translate((cx - s * u, y0, z))


def frustum(x0, y0, z0, sx0, sy0, z1, sx1, sy1):
    """Pyramidenstumpf/Walm: Rechteck (sx0,sy0) bei z0 -> (sx1,sy1) bei z1, zentriert."""
    pts = []
    for z, sx, sy in ((z0, sx0, sy0), (z1, sx1, sy1)):
        for a in (-1, 1):
            for b in (-1, 1):
                pts.append((x0 + a * sx / 2, y0 + b * sy / 2, z))
    return M.hull_points(pts)


def prism(face, pts, n0, n1, h):
    """Prisma (Polygon in u,z) an einer Fassade, Dicke n0..n1 nach aussen."""
    hx, hy = h
    P = [(n, u, z) for n in (n0, n1) for (u, z) in pts]
    m = M.hull_points(P)
    if face == "+x": return m.translate((hx, 0, 0))
    if face == "-x": return m.rotate((0, 0, 180)).translate((-hx, 0, 0))
    if face == "+y": return m.rotate((0, 0, 90)).translate((0, hy, 0))
    return m.rotate((0, 0, -90)).translate((0, -hy, 0))


class Bau:
    """Sammelstelle fuer einen Bau: Koerper (adds), Abzuege (cuts), Nachzuege (late) und der Massstab.

    `hx, hy` sind die Standard-Halbmasse des Rumpfs - Teile, die ohne eigenes `h` angelegt werden, sitzen auf dieser Flucht.
    `belegen()` fuehrt das Beleg-Register (jedes sichtbare Element mit Quelle), das der Pruefstand einfordert.
    """

    def __init__(self, k, minmm, hx=0.0, hy=0.0, seg=48, rng=None):
        self.adds, self.cuts, self.late, self.elemente = [], [], [], []
        self.k, self.minmm, self.hx, self.hy, self.seg = k, minmm, hx, hy, seg
        # WICHTIG: denselben Zufallsgenerator wie der Generator verwenden - Muster haengen von der REIHENFOLGE
        # der Aufrufe ab; zwei getrennte Generatoren wuerden Mauerwerk und Eckquader veraendern.
        self.rng = rng if rng is not None else random.Random(1900)

    def rel(self, m):
        """Relieftiefe in Metern, mindestens MINMM im Druck."""
        return max(m, self.minmm / self.k)

    def belegen(self, seite, element, quelle, **masse):
        self.elemente.append(dict(seite=seite, element=element, quelle=quelle, **masse))

    def _h(self, h):
        return (self.hx, self.hy) if h is None else h

    def fassade(self, gruppen, seite, hxy):
        """Oeffnungen einer Seite aus der Fassadenliste (JSON) bauen. Gibt den Beleg-Eintrag zurueck, damit der Aufrufer
        ihn registriert. Reihenfolge der Liste = Reihenfolge im CSG - wichtig, sonst aendert sich das Ergebnis."""
        for g in gruppen:
            if seite not in g["seiten"]: continue
            for o in g["oeffnungen"]:
                if o["typ"] == "fenster":
                    self.window(seite, o["u"], o["z"], o["breite"], o["hoehe"], hh=hxy(o["z"]))
            return g.get("beleg")
        return None

    def window(self, face, u, z, w, h, c=(0.0, 0.0), hh=None, deep=0.35):
        hh = self._h(hh)
        fr, sill = self.rel(0.08), self.rel(0.14)
        self.adds.append(fbox(face, u - w / 2 - 0.25, u + w / 2 + 0.25, z - 0.25, z + h + 0.25, -0.05, fr, c, hh))  # Gewaende
        self.adds.append(fbox(face, u - w / 2 - 0.4, u + w / 2 + 0.4, z - 0.42, z - 0.22, -0.05, sill, c, hh))      # Sohlbank
        self.adds.append(fbox(face, u - w / 2 - 0.35, u + w / 2 + 0.35, z + h + 0.25, z + h + 0.4, -0.05, sill, c, hh))  # Sturzgesims
        self.cuts.append(fbox(face, u - w / 2, u + w / 2, z, z + h, -deep, 0.5, c, hh))
        self.cuts.append(fbox(face, u - 0.05, u + 0.05, z, z + h, -deep - 0.1, 0.5, c, hh) if w > 0.8 else M())  # Fensterkreuz-Spalt -> Mittelpfosten
        if w > 0.8:  # Mittelpfosten + Kaempfer bleiben stehen
            self.adds.append(fbox(face, u - 0.07, u + 0.07, z, z + h, -deep, -0.02, c, hh))
            self.adds.append(fbox(face, u - w / 2, u + w / 2, z + h * 0.62, z + h * 0.62 + 0.12, -deep, -0.02, c, hh))
    
    def quoins(self, c, hx, hy, z0, z1, a=1.3, b=0.75, course=0.72, joint=0.07, pr=None):
        """Eckquader an allen 4 Kanten eines Rechteck-Koerpers (Mitte c, halbe Masse hx, hy)."""
        pr = pr or self.rel(0.12)
        cx, cy = c
        n = int((z1 - z0) / course)
        for sx in (-1, 1):
            for sy in (-1, 1):
                X, Y = cx + sx * hx, cy + sy * hy
                for i in range(n):
                    za, zb = z0 + i * course, z0 + (i + 1) * course - joint
                    lx, ly = (a, b) if i % 2 == 0 else (b, a)
                    xa, xb = sorted((X - sx * lx, X + sx * pr))
                    ya, yb = sorted((Y - sy * ly, Y + sy * pr))
                    self.adds.append(box(xa, xb, ya, yb, za, zb))

    # --- aus dem Martinstor-Generator uebernommen (2026-11-01), Objektgroessen jetzt als Parameter ---
    def clock(self, face, z, r=1.35):
        pr = self.rel(0.1)
        self.adds.append(fbox(face, -r - 0.65, r + 0.65, z - r - 0.65, z + r + 0.65, -0.05, pr))   # Sandstein-Rahmen
        self.cuts.append(fcyl(face, 0, z, r + 0.12, -0.15, 0.6))                                   # Nische
        self.adds.append(fcyl(face, 0, z, r, -0.2, -0.15 + self.rel(0.06)))                             # Zifferblatt
        self.adds.append(fcyl(face, 0, z, 0.18, -0.2, -0.15 + self.rel(0.16)))                          # Nabe
        for i in range(12):  # Stundenmarken
            ang = math.radians(i * 30)
            u, zz = math.sin(ang) * r * 0.82, z + math.cos(ang) * r * 0.82
            s = 0.16 if i % 3 == 0 else 0.1
            self.adds.append(fbox(face, u - s, u + s, zz - s, zz + s, -0.2, -0.15 + self.rel(0.12)))
        for ang, ln, wd in ((math.radians(300), 0.75, 0.09), (math.radians(60), 1.1, 0.06)):  # Zeiger 10:10
            steps = 6
            for k in range(steps):
                t = (k + 0.5) / steps * ln
                u, zz = math.sin(ang) * t, z + math.cos(ang) * t
                self.adds.append(fbox(face, u - wd, u + wd, zz - wd, zz + wd, -0.2, -0.15 + self.rel(0.14)))
    def clock3(self, face, z, r, hh):
        pr = self.rel(0.1)
        self.adds.append(fbox(face, -r - 0.9, r + 0.9, z - r - 0.9, z + r + 0.9, -0.05, pr, h=hh))   # Sandsteinrahmen
        self.cuts.append(fcyl(face, 0, z, r + 0.12, -0.15, 0.6, h=hh))
        self.late.append(fcyl(face, 0, z, r, -0.2, -0.15 + self.rel(0.06), h=hh))
        self.late.append(fcyl(face, 0, z, 0.2, -0.2, -0.15 + 3.2 * self.rel(0.06), h=hh))
        for i in range(12):
            ang = math.radians(i * 30)
            u, zz = math.sin(ang) * r * 0.82, z + math.cos(ang) * r * 0.82
            sz = 0.17 if i % 3 == 0 else 0.1
            self.late.append(fbox(face, u - sz, u + sz, zz - sz, zz + sz, -0.2, -0.15 + 2.2 * self.rel(0.06), h=hh))
        for ang, ln, wd in ((math.radians(300), 0.8, 0.09), (math.radians(60), 1.2, 0.06)):
            for k in range(6):
                t = (k + 0.5) / 6 * ln
                u, zz = math.sin(ang) * t, z + math.cos(ang) * t
                self.late.append(fbox(face, u - wd, u + wd, zz - wd, zz + wd, -0.2, -0.15 + 2.6 * self.rel(0.06), h=hh))
    def bruchstein(self, zb_, f, L, hh, frei):
        """Unregelmaessige Bruchstein-Quader auf einer Sockelseite (Foto: grobe Findlinge mit tiefen Fugen).
        frei(u0,u1,z0,z1) -> True, wenn dort schon etwas anderes sitzt (Tor, Tafel, Fenster)."""
        z = 0.95
        while z < zb_ - 0.3:
            hgt = self.rng.uniform(0.48, 0.78)
            z1 = min(z + hgt, zb_ - 0.02)
            u = -L / 2 + 0.35
            while u < L / 2 - 0.35:
                w = self.rng.uniform(0.7, 1.7)
                u1 = min(u + w, L / 2 - 0.35)
                if u1 - u > 0.3 and not frei(u, u1, z, z1):
                    pr = self.rel(self.rng.uniform(0.05, 0.22))
                    self.adds.append(fbox(f, u + 0.03, u1 - 0.03, z + 0.03, z1 - 0.03, -0.05, pr, h=hh))
                u = u1
            z = z1
    def falze(self, rz0, rz1, face, hb, ht, ub, ut):
        dz = rz1 - rz0
        th = math.degrees(math.atan2(hb - ht, dz))
        nseam = int(2 * ub / 0.62)
        for k in range(nseam):
            u = -ub + (k + 0.5) * 2 * ub / nseam
            t1 = min(1.0, (ub - abs(u) - 0.2) / (ub - ut))
            if t1 <= 0.15: continue
            t0 = 0.04
            L = (t1 - t0) * dz / math.cos(math.radians(th))
            zc = rz0 + (t0 + t1) / 2 * dz
            xc = hb - (hb - ht) * (t0 + t1) / 2
            cut = M.cube((0.16, 0.06, L)).translate((-0.08, -0.03, -L / 2)).rotate((0, -th, 0)).translate((xc, u, zc))
            if face == "-x": cut = cut.rotate((0, 0, 180))
            elif face == "+y": cut = cut.rotate((0, 0, 90))
            elif face == "-y": cut = cut.rotate((0, 0, -90))
            self.cuts.append(cut)


def okt_prisma(c, r, z0, z1):
    """Achteck mit Schluesselweite 2r (Flaechen zeigen nach +-x/+-y, wie Schnitt- und Strahlmessungen), von z0 bis z1."""
    R = r / math.cos(math.radians(22.5)); return M.cylinder(z1 - z0, R, R, 8).rotate((0, 0, 22.5)).translate((c[0], c[1], z0))

def okt_kegel(c, r0, z0, r1, z1):
    R0, R1 = r0 / math.cos(math.radians(22.5)), r1 / math.cos(math.radians(22.5)); return M.cylinder(z1 - z0, R0, max(R1, 0.03), 8).rotate((0, 0, 22.5)).translate((c[0], c[1], z0))

def baender_rundkoerper(c, baender, kegel, spitze, rel, nach_innen, adds, cuts, n_oeffnungen=2, knauf=True, oeffnungen=None, hohl={"wand": 0.2, "innen": 0.5}):
    """Rundkoerper (Erker/Tuermchen/Laterne) aus gemessenen Hoehenbaendern (tools/wolke_baender.py): je Band {z0, z1, r, klasse}.
    gesims/traufe = Kragplatte (Achteck r); hell = Bruestung mit Leisten und X-Schlitzen; offen = Band mit n_oeffnungen Rundbogenoeffnungen
    je Aussenflaeche; traufe zusaetzlich 8 Konsolen darunter; kegel {r0, z0} = Achteckkegel bis spitze - 0,5 + Knauf/Nadel.
    oeffnungen = {je_flaeche, breite_anteil} (am FOTO gezaehlt/gemessen, tools/foto_zaehlung.py) hat VORRANG vor den Wolken-Laeufen in b['oeffnungen']
    (Register CB: Wolken-Dunkellaeufe lieferten 2 Boegen + Zwischenpfeiler, am Bauwerk steht je Flaeche EIN Bogen); breite_anteil = Oeffnungsbreite / Flaechenbreite.
    stein-Baender baut der Aufrufer (Schaft mit Quadern/Fenstern ist bauwerksspezifisch). nach_innen(k) sagt, ob Flaeche k (Normale k*45 Grad)
    zum Hauptkoerper zeigt - dort keine Oeffnungen (sonst Hohlraeume). rel(m) = Relieftiefe mit Druck-Untergrenze. Fuegt in adds/cuts ein."""
    for b in baender:
        z0, z1, r, kl = b["z0"], b["z1"], b["r"], b["klasse"]
        if kl == "gesims":
            adds.append(okt_prisma(c, r, z0 - 0.02, z1))
        elif kl in ("hell", "fachwerk"):
            adds.append(okt_prisma(c, r, z0 - 0.02, z1))
            for zz in (z0, z1 - 0.12): adds.append(okt_prisma(c, r + rel(0.12), zz, zz + 0.12))
            for k in range(8):
                if nach_innen(k): continue
                for sg in (-1, 1):
                    hs = max(z1 - z0 - 0.3, 0.15)                                          # Schlitzhoehe nie <= 0 (sehr flache Baender)
                    cut = M.cube((0.4, 0.08, hs)).translate((-0.2 + r + 0.02, -0.04, -hs / 2)).rotate((sg * 38, 0, 0))
                    cuts.append(cut.translate((0, 0, (z0 + z1) / 2)).rotate((0, 0, k * 45)).translate((c[0], c[1], 0)))
        elif kl == "offen":
            # Koerper bis an die naechste AUSKRAGENDE Platte (r >= r + 0,2): Baender dazwischen (z. B. Nullstart 'stein' 34,5-35,0) baut sonst niemand -> Luecke unter dem Dach (Register CG)
            deck = [b2["z0"] for b2 in baender if b2["z0"] >= z1 - 1e-6 and b2["r"] >= r + 0.2]; z_deck = min(deck) if deck else z1
            adds.append(okt_prisma(c, r, z0 - 0.02, z_deck))
            fb = 2 * r * math.tan(math.radians(22.5))
            oe_d = b.get("oeffnungen") or {}                                                      # Wolke (wolke_baender): nur Hoehe/Rueckfall; Zahl und Breite haben Foto-Vorrang (oeffnungen=)
            n_o = int((oeffnungen or {}).get("je_flaeche") or oe_d.get("je_flaeche") or n_oeffnungen) or 1
            pf = 0.12                                                                             # Mindestpfeiler zwischen/neben den Oeffnungen
            b_ziel = (oeffnungen or {}).get("breite_anteil", 0) * fb / n_o if (oeffnungen or {}).get("breite_anteil") else float(oe_d.get("breite_median") or 0.36)
            bw = min(b_ziel, (fb - (n_o + 1) * pf) / n_o)
            # Oeffnungshoehe ROBUST (Register CG): Oberkante = Unterseite der naechsten AUSKRAGENDEN Platte (r >= r + 0,2) minus Sturz 0,08 m (ANNAHME, Foto 030:
            # Bogen fast an der Platte). Die Bandgrenze der Wolke springt von Lauf zu Lauf (Ref offen bis 35,0, Nullstart 34,5 + 'stein'); die Plattenunterkante nicht (beide 35,0).
            zu = (max(oe_d["hoehe"][0], z0 + 0.1) if oe_d.get("hoehe") else z0 + 0.1); zo = z_deck - 0.08; bh = max(zo - zu, bw)
            for k in range(8):
                if nach_innen(k): continue
                for j in range(n_o):
                    u = (j - (n_o - 1) / 2) * (bw + pf)
                    st_a = (oeffnungen or {}).get("stich_anteil")                                     # Bogenstich/Breite (Foto); None = Halbkreis (alt)
                    s_ = bw / 2 if not st_a else min(bw / 2, max(0.03, st_a * bw)); R_ = (bw * bw / 4 + s_ * s_) / (2 * s_); zt_ = zu + bh
                    oe = M.cube((0.45, bw, bh - s_ + 0.01)).translate((r - 0.35, u - bw / 2, zu))
                    bogen = M.cylinder(0.45, R_, R_, 64).rotate((0, 90, 0)).translate((r - 0.35, u, zt_ - R_))
                    oe = oe + (bogen ^ M.cube((0.45, bw, s_ + 0.01)).translate((r - 0.35, u - bw / 2, zt_ - s_)))   # Segmentbogen (Register CF)
                    cuts.append(oe.rotate((0, 0, k * 45)).translate((c[0], c[1], 0)))
            # Band 'offen' (Wolke: dunkler Anteil hoch = Durchblick) ist ein HOHLRAUM, keine Nischenreihe: sonst zeichnet die Nischenrueckwand jeden Bogen ein
            # zweites Mal kleiner/versetzt (Register CD). Innenraum = Achteck r - wand von Sohle bis Bandoberkante; zur Turmseite (Ursprung) hin nur bis
            # hohl_innen hinter die Achse, damit der Hauptkoerper nicht angeschnitten wird. ANNAHME wand 0,2 m (schlanke Pfosten, Foto 043), hohl_innen 0,5 m.
            if hohl:
                wand, hi = hohl.get("wand", 0.2), hohl.get("innen", 0.5)
                h = okt_prisma(c, r - wand, zu, z_deck - 0.01)
                sx = 0 if abs(c[0]) < 1e-6 else math.copysign(1, c[0]); sy = 0 if abs(c[1]) < 1e-6 else math.copysign(1, c[1]); L = 2 * r + 1
                bx0, bx1 = (c[0] - L, c[0] + L) if sx == 0 else ((c[0] - hi, c[0] + L) if sx > 0 else (c[0] - L, c[0] + hi))
                by0, by1 = (c[1] - L, c[1] + L) if sy == 0 else ((c[1] - hi, c[1] + L) if sy > 0 else (c[1] - L, c[1] + hi))
                cuts.append(h ^ M.cube((bx1 - bx0, by1 - by0, z_deck - zu + 1)).translate((bx0, by0, zu - 0.5)))
        elif kl == "traufe":
            adds.append(okt_prisma(c, r, z0, z1))
            for k in range(8):
                ang = math.radians(k * 45 + 22.5); rr = r - 0.22
                adds.append(M.cube((0.2, 0.2, 0.3)).translate((-0.1, -0.1, 0)).rotate((0, 0, k * 45 + 22.5)).translate((c[0] + rr * math.cos(ang), c[1] + rr * math.sin(ang), z0 - 0.28)))
    if kegel: adds.append(okt_kegel(c, kegel["r0"], kegel["z0"] - 0.02, 0.05, spitze - 0.5))
    if knauf: adds.append(M.sphere(0.2, 20).translate((c[0], c[1], spitze - 0.35))); adds.append(M.cylinder(0.35, 0.05, 0.015, 8).translate((c[0], c[1], spitze - 0.35)))


def segmentbogen_reihe(laeufe, n_soll, z_oben, hoehe, stich_anteil):
    """Oeffnungsreihe (Schallarkaden, Lauben ...) GENERISCH aus Wolken-Dunkellaeufen [[start, breite], ...] (wolke_baender.py, Register CD):
    Lage/Breite je Oeffnung aus der Wolke, ANZAHL n_soll aus der Foto-Zaehlung (Register CB). Stimmt die Laufzahl nicht, werden n_soll gleiche
    Oeffnungen ueber die Wolkenspanne verteilt (Pfeiler 0,3 m) und das gemeldet. Rueckgabe je Oeffnung dict(u0, u1, uc, zu, zk, zt, R) fuer einen
    Segmentbogen: Sohle zu, Kaempfer zk, Scheitel zt = z_oben, Kreisradius R (Mittelpunkt bei zt - R)."""
    L = [(float(a), float(a) + float(b)) for a, b in laeufe]
    hinweis = ""
    if len(L) != n_soll:
        a0, a1 = min(x for x, _ in L), max(y for _, y in L); pf = 0.3; w = (a1 - a0 - (n_soll - 1) * pf) / n_soll
        L = [(a0 + i * (w + pf), a0 + i * (w + pf) + w) for i in range(n_soll)]; hinweis = f"Wolke {len(laeufe)} Laeufe != Foto {n_soll}: gleich verteilt"
    out = []
    for u0, u1 in L:
        w = u1 - u0; s = max(0.05, stich_anteil * w); R = (w * w / 4 + s * s) / (2 * s)
        out.append(dict(u0=u0, u1=u1, uc=(u0 + u1) / 2, zu=z_oben - hoehe, zk=z_oben - s, zt=z_oben, R=R, hinweis=hinweis))
    return out


def mauerwerk_aus_protokollen(objekt_dir, bauteil, rueckfall):
    """Mauerwerksmasse eines Bauteils (z. B. 'Eckband') aus Foto-Messprotokollen (Register CI), GENERISCH fuer jedes Objekt.
    Liest messprotokoll/M-*.json mit name 'Mauerwerk_<bauteil>_Schichthoehe*' | '_Stein_lang*' | '_Stein_kurz*' (tools/foto_mass.py --kamera).
    Rueckgabe dict(kurs=f(z) -> Schichthoehe (lineare Interpolation ueber die Protokollhoehen, aussen konstant), lang, kurz, quelle, protokolle);
    fehlt eine Groesse in den Protokollen, gilt rueckfall[...] (Werte aus masse.json, Quelle dort)."""
    import glob, json, os
    sch, lang, kurz, ids = [], [], [], []
    for p in sorted(glob.glob(os.path.join(objekt_dir, "messprotokoll", "M-*.json"))):
        r = json.load(open(p)); n = str(r.get("name", ""))
        if not n.startswith(f"Mauerwerk_{bauteil}_"): continue
        rest = n[len(f"Mauerwerk_{bauteil}_"):]; ids.append(r["id"])
        if rest.startswith("Schichthoehe"): sch.append(((r["z1"] + r["z2"]) / 2, abs(r["dz"]) if abs(r["dz"]) > 0.5 * r["abstand"] else r["abstand"]))
        elif rest.startswith("Stein_lang"): lang.append(r["abstand"])
        elif rest.startswith("Stein_kurz"): kurz.append(r["abstand"])
    sch.sort()
    def kurs(z):
        if not sch: return rueckfall["kurs"](z)
        if z <= sch[0][0]: return sch[0][1]
        if z >= sch[-1][0]: return sch[-1][1]
        for (za, ka), (zb, kb) in zip(sch, sch[1:]):
            if za <= z <= zb: return ka + (kb - ka) * (z - za) / max(zb - za, 1e-9)
    med = lambda v: sorted(v)[len(v) // 2] if len(v) % 2 else (sorted(v)[len(v) // 2 - 1] + sorted(v)[len(v) // 2]) / 2
    return dict(kurs=kurs, lang=med(lang) if lang else rueckfall["lang"], kurz=med(kurz) if kurz else rueckfall["kurz"],
                quelle=("Foto-Messprotokolle " + ", ".join(ids)) if ids else "Rueckfall masse.json", protokolle=ids,
                n=dict(schicht=len(sch), lang=len(lang), kurz=len(kurz)))


def tuermchen_achse_je_quadrant(ta, seite, sx, sy):
    """Achse (x, y) eines Eck-/Abseitskoerpers aus wolke_profile.py['tuerm_achsen'] (Register CH), generisch fuer jede Seite.
    ta['je'] = {'quer+'|'quer-': {tief, quer_rel}}: quer RELATIV zur Zentralmitte (Wolkenverschiebung herausgerechnet), tief = Betrag.
    Quadranten auf der Rueckseite (von dieser Seite nicht gesehen) = Spiegelung des Quadranten mit gleichem quer-Vorzeichen (ANNAHME)."""
    tief, sgn, quer = seite_achsen(seite)
    s_tief, s_quer = (sx, sy) if tief == "x" else (sy, sx)
    q = ta["je"]["quer+" if s_quer > 0 else "quer-"]
    vt, vq = s_tief * q["tief"], s_quer * abs(q["quer_rel"])
    return (vt, vq) if tief == "x" else (vq, vt)


def oeffnungsreihe_aus_profil(profil_pfad, z_min, n_soll, hoehe, stich_anteil, traufabstand=None, rueckfall=None, aktiv=True):
    """GENERISCH (jedes Objekt): Oeffnungsreihe einer Fassade aus einem Wolken-Baenderprofil (wolke_baender.py) - Register CE/CG.
    Band = erstes 'offen' mit Dunkellaeufen oberhalb z_min. Lage/Breite je Oeffnung = Wolkenlaeufe; ANZAHL n_soll = Foto-Zaehlung (Register CB);
    hoehe = Foto-Mass; Scheitel ROBUST = Unterkante des naechsten 'traufe'-Bandes - traufabstand (Foto-Mass), sonst Oberkante des Dunkellaufs.
    Ohne Profil (erster Generatorlauf im Nullstart) -> rueckfall = dict(breite, pfeiler, scheitel) aus Fotomassen.
    Rueckgabe (liste segmentbogen_reihe, quelle 'wolke' | 'foto_rueckfall')."""
    import os as _os, json as _json
    ob, tr = None, []
    if aktiv and profil_pfad and _os.path.exists(profil_pfad):
        B = _json.load(open(profil_pfad))["baender"]
        ob = ([b["oeffnungen"] for b in B if b["klasse"] == "offen" and b.get("oeffnungen") and b["z0"] > z_min] or [None])[0]
        tr = [b["z0"] for b in B if b["klasse"] == "traufe" and b["z0"] > z_min]
    if ob:
        lf = ob["details"][0]["laeufe"]; zo = (min(tr) - traufabstand) if (tr and traufabstand is not None) else ob["hoehe"][1]; q = "wolke"
    else:
        if not rueckfall: return [], "keine"
        sp = n_soll * rueckfall["breite"] + (n_soll - 1) * rueckfall["pfeiler"]
        lf = [[-sp / 2 + i * (rueckfall["breite"] + rueckfall["pfeiler"]), rueckfall["breite"]] for i in range(n_soll)]; zo = rueckfall["scheitel"]; q = "foto_rueckfall"
    return segmentbogen_reihe(lf, n_soll, zo, hoehe, stich_anteil), q


# ------------------------------------------------------------------ Netz-Neuvernetzung (S4, 2026-11-05)
def netz_druckbar(V, F, zelle_m, vol_min=0.90, vol_max=1.00, sigma=0.5, max_unsicher=0.01, simpl=0.02):
    """Bild-zu-3D-Netz (TripoSR u. a.) auf Druckaufloesung neu vernetzen. V (n,3) Meter, F (m,3) Indizes; zelle_m = Duese x Massstab / 1000 (Zelle des Innen-Gitters).
    Warum (versuche.jsonl 'figuren-druckbar-ursache'): die Netze sind mannigfaltig, aber ihre Feinstruktur unter Druckaufloesung wird beim Export (simplify, float32-STL) zu
    Beruehrkanten (123-155 Koerper). Verfahren: Innen-Test = Paritaet entlang z-Strahlen (je Gitterzelle), Besetzung -> groesste zusammenhaengende Komponente ->
    Gauss-Glaettung (sigma Zellen) -> Oberflaeche bei Level l per manifold3d.level_set (Marching Tetrahedra, garantiert mannigfaltig; skimage-Marching-Cubes fehlt in der
    Generator-Umgebung). Der Level l wird aus 0,5/0,48/... (nach aussen wachsend) so gewaehlt, dass das Volumen in [vol_min, vol_max] des Originals liegt (Spec 90-100 %); sonst Verwerfen.
    Schwellen als Argumente: vol_min/vol_max aus Spec S4; sigma 0,5 (bei Nichtgelingen werden 0,4 und 0,6 probiert; gemessen an 4 TripoSR-Figuren: sigma 0,8 zerlegt das Netz in Teile, Hauptteil nur 42-57 % des Volumens; 0,4-0,5: 1 Koerper, 90-97 % bei Level 0,5); simpl = Kantenlaenge (Anteil der Zelle) unter der Level-Set-Dreiecke zusammengezogen werden (0,02: nur Entartete; mit trimesh process=True gemessen: ohne diesen Schritt 1 von 4 Netzen mit Nullflaechen-Dreiecken -> 4 Koerper/Loecher); max_unsicher = Anteil Strahlen mit
    ungerader Trefferzahl (Netz nicht geschlossen), darueber Verwerfen.
    Rueckgabe: (V2, F2, info) mit info = dict(ok, grund, zelle_m, vol_orig, vol_neu, anteil, level, dreiecke_alt, dreiecke_neu, unsicher); bei ok=False sind V2/F2 None."""
    import numpy as np
    from scipy import ndimage
    V = np.asarray(V, float); F = np.asarray(F, int); info = dict(ok=False, zelle_m=float(zelle_m), dreiecke_alt=int(len(F)))
    T = V[F]; vol0 = abs(float(np.einsum("ij,ij->i", T[:, 0], np.cross(T[:, 1], T[:, 2])).sum() / 6.0)); info["vol_orig"] = vol0
    if vol0 <= 0 or M is None: info["grund"] = "Volumen 0 oder manifold3d fehlt"; return None, None, info
    lo = V.min(0) - 3 * zelle_m; hi = V.max(0) + 3 * zelle_m; n = np.ceil((hi - lo) / zelle_m).astype(int); n = np.maximum(n, 4); hi = lo + n * zelle_m
    eps = np.array([0.4142135, 0.7320508]) * 1e-6 * zelle_m                                           # Strahlen leicht versetzt: keine Treffer genau auf Dreieckskanten
    p = T[:, :, :2]; a, b, c = p[:, 0], p[:, 1], p[:, 2]; d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok_t = np.abs(d) > 1e-18                                                                          # senkrechte Dreiecke (Projektionsflaeche 0) treffen keinen z-Strahl
    i0 = np.floor((p[:, :, 0].min(1) - lo[0]) / zelle_m - 0.5).astype(int) + 1; i1 = np.floor((p[:, :, 0].max(1) - lo[0]) / zelle_m - 0.5).astype(int) + 1
    j0 = np.floor((p[:, :, 1].min(1) - lo[1]) / zelle_m - 0.5).astype(int) + 1; j1 = np.floor((p[:, :, 1].max(1) - lo[1]) / zelle_m - 0.5).astype(int) + 1
    hits = []                                                                                         # (ray = i*ny + j, z)
    def treffer(idx, di, dj):
        i = i0[idx] + di; j = j0[idx] + dj; ok = ok_t[idx] & (i <= i1[idx]) & (j <= j1[idx]) & (i >= 0) & (j >= 0) & (i < n[0]) & (j < n[1]); idx, i, j = idx[ok], i[ok], j[ok]
        x = lo[0] + (i + 0.5) * zelle_m + eps[0]; y = lo[1] + (j + 0.5) * zelle_m + eps[1]
        l1 = ((b[idx, 1] - c[idx, 1]) * (x - c[idx, 0]) + (c[idx, 0] - b[idx, 0]) * (y - c[idx, 1])) / d[idx]; l2 = ((c[idx, 1] - a[idx, 1]) * (x - c[idx, 0]) + (a[idx, 0] - c[idx, 0]) * (y - c[idx, 1])) / d[idx]; l3 = 1 - l1 - l2
        im = (l1 >= 0) & (l2 >= 0) & (l3 >= 0); idx, i, j, l1, l2, l3 = idx[im], i[im], j[im], l1[im], l2[im], l3[im]
        hits.append((i * n[1] + j, l1 * T[idx, 0, 2] + l2 * T[idx, 1, 2] + l3 * T[idx, 2, 2]))
    span = np.maximum(i1 - i0, j1 - j0); klein = np.where(span <= 3)[0]; gross = np.where(span > 3)[0]
    for di in range(4):
        for dj in range(4): treffer(klein, di, dj)
    for t in gross:                                                                                   # wenige grosse Dreiecke (Deckel/Boden): einzeln
        for di in range(i1[t] - i0[t] + 1):
            for dj in range(j1[t] - j0[t] + 1): treffer(np.array([t]), di, dj)
    ray = np.concatenate([h[0] for h in hits]); zz = np.concatenate([h[1] for h in hits]); o = np.lexsort((zz, ray)); ray, zz = ray[o], zz[o]
    occ = np.zeros(tuple(n), bool); start = np.r_[0, np.where(np.diff(ray))[0] + 1, len(ray)]; ungerade = 0
    for s0, s1 in zip(start[:-1], start[1:]):
        if (s1 - s0) % 2: ungerade += 1; continue
        i, j = divmod(int(ray[s0]), int(n[1]))
        for q in range(s0, s1, 2):
            k0 = int(np.ceil((zz[q] - lo[2]) / zelle_m - 0.5)); k1 = int(np.ceil((zz[q + 1] - lo[2]) / zelle_m - 0.5)); occ[i, j, max(k0, 0):max(k1, 0)] = True
    info["unsicher"] = round(ungerade / max(1, len(start) - 1), 4)
    if info["unsicher"] > max_unsicher: info["grund"] = f"Netz nicht geschlossen ({info['unsicher']:.1%} Strahlen mit ungerader Trefferzahl)"; return None, None, info
    lab, nl = ndimage.label(occ)
    if nl == 0: info["grund"] = "Netz unter Druckaufloesung (keine besetzte Zelle)"; return None, None, info
    occ = lab == (1 + int(np.argmax(ndimage.sum(occ, lab, range(1, nl + 1)))))                        # groesste Komponente
    f = lambda x, y, z: float(ndimage.map_coordinates(gl, [[(x - lo[0]) / zelle_m - 0.5], [(y - lo[1]) / zelle_m - 0.5], [(z - lo[2]) / zelle_m - 0.5]], order=1, mode="constant")[0]) - lvl
    import trimesh as _tm
    gl = None; sg_alt = None; lvl = 0.5
    for ver, sg, lvl in [(v_, sg_, l_) for v_ in (0.0, 0.37, 0.71) for sg_ in (sigma, sigma - 0.1, sigma + 0.1) for l_ in (0.5, 0.49, 0.48, 0.47, 0.46, 0.45, 0.44, 0.42)]:   # ver = Versatz des Level-Set-Gitters in Zellen (anderes Schnappen der Punkte)
        if sg != sg_alt: gl = ndimage.gaussian_filter(occ.astype(float), sg, mode="constant"); sg_alt = sg
        m = M.level_set(f, list(lo + ver * zelle_m) + list(hi + ver * zelle_m), zelle_m)
        if m.is_empty(): continue
        parts = m.decompose(); m = max(parts, key=lambda q: q.volume()).simplify(simpl * zelle_m); r = m.volume() / vol0      # simplify: entartete Dreiecke aus dem Level-Set-Schnappen (Flaeche 0) entfernen
        mm = m.to_mesh(); t = _tm.Trimesh(np.asarray(mm.vert_properties)[:, :3].astype(np.float32).astype(float), np.asarray(mm.tri_verts), process=True)   # wie der STL-Export: float32 + Punkte verschweissen
        if not (t.is_watertight and len(t.split(only_watertight=False)) == 1): info["anteil"] = round(float(r), 4); info["grund"] = "Level-Set-Netz nach Verschweissen nicht wasserdicht"; continue   # Beruehrstellen (Level-Set erzeugt doppelte Punkte) -> naechster Level
        if vol_min <= r <= vol_max:
            info.update(ok=True, grund="", vol_neu=float(m.volume()), anteil=round(float(r), 4), level=lvl, dreiecke_neu=int(len(t.faces)), komponenten=sum(1 for q in parts if q.volume() > 0.01 * vol0))
            return np.asarray(t.vertices, float), np.asarray(t.faces, int), info
        info["anteil"] = round(float(r), 4)
    info["grund"] = f"Netz unter Druckaufloesung (letzter Versuch: Volumen {info.get('anteil', 0):.0%} ausserhalb {vol_min:.0%}-{vol_max:.0%} oder nicht wasserdicht nach Verschweissen: {info.get('grund', '')})"; return None, None, info


# --- 21.11.2026: Koerper aus dem Rest der dichten Wolke (tools/wolke_rest.py -> audit/koerper_auto.json, Annahme je Kandidat durch tools/koerper_schleife.py) ---------------------------------
def wolkenrest_im_vorbau(datei):
    """Eintraege aus koerper_auto.json, deren Kasten zu >= 50 % im Raum eines Vorbaus liegt (wolke_rest.vorbau_raeume aus audit/vorbauten_auto.json daneben) -> {id: (anteil, raum)}.
    25.11.2026 (Befund Kette 1122zd Schwabentor: Wolkenrest-Band 'band9' = Platte z 8,9-9,7 m unter der Galerie, im Foto nicht vorhanden - die Wolke sah die Streben):
    die Gestalt eines Vorbaus kommt aus den Fotokanten seiner Ebene, die Wolke ist dort nur Lage-Veto. MIT_WOLKENREST_IM_VORBAU=1 = alter Weg (nur rote Probe)."""
    if os.environ.get("MIT_WOLKENREST_IM_VORBAU") == "1" or not os.path.exists(datei): return {}
    from wolke_rest import vorbau_raeume, anteil_im_vorbau, SW as SW_WR
    VR = vorbau_raeume(os.path.join(os.path.dirname(os.path.abspath(datei)), "vorbauten_auto.json"))
    if not VR: return {}
    aus = {}
    for H in json.load(open(datei)).get("haufen", []):
        if H.get("angenommen") is False: continue                 # verworfene baut ohnehin niemand (kein Doppel-Beleg)
        an_, rid = anteil_im_vorbau(H.get("kasten"), VR)
        if an_ >= SW_WR["vorbau_anteil"]: aus[H.get("id")] = (an_, rid)
    return aus


def _wolkenrest_haufen(datei, formen):
    """Eintraege der Formen aus koerper_auto.json, ohne verworfene (angenommen == false), ohne solche ohne Masse und ohne solche im Raum eines Vorbaus (wolkenrest_im_vorbau)."""
    if not os.path.exists(datei): return []
    aus = wolkenrest_im_vorbau(datei)
    return [H for H in json.load(open(datei)).get("haufen", []) if H.get("form") in formen and H.get("angenommen") is not False and H.get("mass") and H.get("id") not in aus]


def wand_hinter_streifen(koerper, o, d, n, u0, u1, w_von, w_bis, zs):
    """Aeusserste Lage w (entlang n) des Modells im Streifen u0..u1 x w_von..w_bis (Rahmen o + u d + w n), je Hoehe in zs per Querschnitt koerper.slice(z).
    Liefert eine Liste (je z ein Wert oder None = kein Modell im Streifen). Zweck: pruefen, ob ein Anbauteil seine Wand im GEBAUTEN Koerper beruehrt."""
    o, d, n = (np.asarray(v, float)[:2] for v in (o, d, n))
    P = [o + u * d + w * n for u, w in ((u0, w_von), (u1, w_von), (u1, w_bis), (u0, w_bis))]
    if sum(P[i][0] * P[(i + 1) % 4][1] - P[(i + 1) % 4][0] * P[i][1] for i in range(4)) < 0: P = P[::-1]      # gegen den Uhrzeigersinn (Fuellregel positiv)
    st = CrossSection([[list(map(float, p)) for p in P]]); werte = []
    for z in zs:
        cs = koerper.slice(float(z)); i_ = None if cs.is_empty() else cs ^ st
        if i_ is None or i_.is_empty() or i_.area() < 1e-6: werte.append(None); continue
        Q = np.array([p for poly in i_.to_polygons() for p in poly], float); werte.append(float(((Q - o) @ n).max()))
    return werte


def kastenkoerper_aus_wolkenrest(koerper, datei, luecke_max=0.5, einbinden=0.05):
    """Quader an einer Wand (Anbau, Erker, Risalit) aus tools/wolke_rest.py, Form 'kasten': Wandrahmen o/d/n aus der Normale der naechsten Modellflaeche, Aussenflaechen = Ebenen-Fit der
    Wolkenpunkte (u0/u1 Seiten, w1 Front, z0/z1). Gebaut wird von 5 cm hinter der Wandflaeche (w0) bis zur Front; 'bis_boden': bis z 0 (Wolke am Boden abgeschnitten). Kein Musterteil:
    nur der gemessene Quader - Dach, Gliederung, Oeffnungen kommen aus Fotokanten auf seinen Ebenen. Guard: jede Kante >= 0,2 m, sonst nicht gebaut (Beleg).
    28.11.2026 KONTAKT-GUARD (Kette 1128d/e, Schwabentor kasten0: 7 x 7 x 13 mm loser Quader 0,24 m vor der Wand): w0 stammt aus dem Modell, gegen das tools/wolke_rest.py
    gemessen hat; die Abweichungsschleife verschiebt die Wand danach (Wandversatz f01 -0,26 m) -> der Quader stand frei. Jetzt wird die GEBAUTE Wand im Streifen hinter der
    Rueckseite gesucht (wand_hinter_streifen, 3 Hoehen): liegt sie hinter w0, wird nur die Rueckseite bis an sie verlaengert (+ einbinden), Front/Seiten/Hoehe bleiben gemessen
    (Beleg nennt die Verlaengerung). Keine Wand innerhalb luecke_max -> NICHT gebaut (Beleg 'kein Kontakt'), nie ein schwebender Koerper.
    ANNAHME luecke_max 0,5 m: groesster bisher gemessener Wandversatz der Abweichungsschleife 0,42 m (Schwabentor f02, 28.11.) + Rand."""
    belege = []
    for H in _wolkenrest_haufen(datei, ("kasten",)):
        m = H["mass"]; o = np.array(m["o"], float); d = np.array(m["d"], float); n = np.array(m["n"], float); z0 = 0.0 if m.get("bis_boden") else float(m["z0"]); w0 = float(m["w0"]) - einbinden
        if min(m["u1"] - m["u0"], m["w1"] - w0, m["z1"] - z0) < 0.2:
            belege.append(dict(seite="wand", element=f"Kasten {H.get('id', '')} NICHT gebaut (Kante < 0,2 m)", quelle="tools/wolke_rest.py; Gueltigkeits-Guard bauteile.kastenkoerper_aus_wolkenrest")); continue
        ws = [w for w in wand_hinter_streifen(koerper, o, d, n, m["u0"], m["u1"], float(m["w0"]) - luecke_max - einbinden, float(m["w1"]), [z0 + f * (m["z1"] - z0) for f in (0.25, 0.5, 0.75)]) if w is not None]
        if not ws:
            belege.append(dict(seite="wand", element=f"Kasten {H.get('id', '')} NICHT gebaut (kein Kontakt: keine Modellwand bis {luecke_max:.2f} m hinter der gemessenen Rueckseite)",
                               quelle="tools/wolke_rest.py; Kontakt-Guard bauteile.kastenkoerper_aus_wolkenrest (gebauter Koerper im Streifen hinter dem Quader)", hinweis="Fremdkoerper (Strassenmoebel?) oder Wand an anderer Stelle - aus Fotokanten pruefen")); continue
        verl = 0.0
        if min(ws) < float(m["w0"]):                                     # gebaute Wand liegt hinter der gemessenen Rueckseite -> Rueckseite bis an die Wand (an jeder der 3 Hoehen)
            verl = float(m["w0"]) - min(ws); w0 = min(ws) - einbinden
        koerper = koerper + M.hull_points([[o[0] + u * d[0] + w * n[0], o[1] + u * d[1] + w * n[1], z] for u in (m["u0"], m["u1"]) for w in (w0, m["w1"]) for z in (z0, m["z1"])])
        ohne = [k for k, v in (m.get("flaechen") or {}).items() if v < 0.03]
        verl_t = f"; KONTAKT: Rueckseite um {verl:.2f} m bis an die gebaute Wand verlaengert (gemessene Rueckseite lag davor - Wandversatz nach der Wolkenmessung?), Front gemessen" if verl > 0 else ""
        belege.append(dict(seite="wand", rueckseite_verlaengert_m=round(verl, 3), element=f"Kasten {H.get('id', '')}: breit {m['u1'] - m['u0']:.2f} m, {m['w1'] - m['w0']:.2f} m vor der Wand, z {z0:.2f}..{m['z1']:.2f} m (Mitte x {o[0] + 0.5 * (m['u0'] + m['u1']) * d[0]:.2f} y {o[1] + 0.5 * (m['u0'] + m['u1']) * d[1]:.2f})",
                           quelle=f"dichte Wolke: Rest am Modell ({H['punkte']} Punkte), Punkte liegen im Median {m['rest']} m an den Aussenflaechen des Quaders, Front {m.get('winkel_front')} Grad zur Wand (tools/wolke_rest.py)",
                           hinweis="ANNAHME: Quader (oben flach, keine Gliederung, voll)" + (", bis zum Boden verlaengert (Wolke unter 1 m abgeschnitten)" if m.get("bis_boden") else "") + (f"; Flaechen ohne Wolkenpunkte: {', '.join(ohne)} (Lage aus dem Rand der uebrigen Punkte)" if ohne else "") + verl_t + "; Masse aus Fotokanten nachmessen (offen)"))
    return koerper, belege


def ringkoerper_aus_wolkenrest(koerper, datei):
    """Umlaufende oder einseitige Auskragung auf einer Hoehe (Gesims, Umgang, Dachueberstand) aus tools/wolke_rest.py, Formen 'ring' / 'band': der QUERSCHNITT DES MODELLS in der Hoehenmitte
    des Haufens wird um die gemessene Ausladung nach aussen versetzt und von z0 bis z1 ausgezogen (folgt jedem Grundriss, kein Musterprofil). Gebaut wird nur, wo die Wolke den Koerper zeigt:
    'ring' in den belegten 15-Grad-Sektoren (+ je ein Nachbarsektor), 'band' im Grundriss-Rechteck des Haufens (+ 0,1 m). Fensternischen im Querschnitt werden mit 0,5 m geschlossen
    (sonst folgte der Ring jeder Nische). Guard: leerer Querschnitt oder Ausladung < 5 cm -> nicht gebaut (Beleg)."""
    belege = []; am_rund = wolkenrest_am_rundkoerper(datei)
    for H in _wolkenrest_haufen(datei, ("ring", "band")):
        m = H["mass"]; z0, z1, a_ = float(m["z0"]), float(m["z1"]), float(m["ausladung"]); name = "Ring" if H["form"] == "ring" else "Band"
        if H.get("id") in am_rund:              # 25.11.2026: Gesims/Kranz eines Rundkoerpers kommt aus dessen Drehprofil, nie als Rechteck-Versatz des Modellquerschnitts
            an_, rid = am_rund[H.get("id")]
            belege.append(dict(seite="wand", element=f"{name} {H.get('id', '')} NICHT gebaut (liegt zu {an_ * 100:.0f} % im Raum des Rundkoerpers {rid})", quelle="bauteile.wolkenrest_am_rundkoerper",
                               hinweis="Kranz/Gesims des Rundkoerpers = sein gemessenes Drehprofil (tools/rund_aus_umriss.py kranz_messen); MIT_WOLKENREST_AM_RUND=1 = alter Weg")); continue
        cs = koerper.slice(0.5 * (z0 + z1))
        if not cs.is_empty(): cs = CrossSection([p for p in cs.to_polygons() if len(p) >= 3 and CrossSection([p]).area() > 0.01])      # nur Aussenumrisse (Hohlraeume der Schale zaehlen nicht)
        if cs.is_empty() or a_ < 0.05 or z1 - z0 < 0.05:
            belege.append(dict(seite="wand", element=f"{name} {H.get('id', '')} NICHT gebaut (kein Modellquerschnitt bei z {0.5 * (z0 + z1):.2f} m oder Ausladung/Hoehe < 5 cm)", quelle="tools/wolke_rest.py; Gueltigkeits-Guard bauteile.ringkoerper_aus_wolkenrest")); continue
        cs = cs.offset(0.5, JoinType.Miter, 2.0).offset(-0.5, JoinType.Miter, 2.0); ring = cs.offset(a_, JoinType.Miter, 2.0) - cs.offset(-0.05, JoinType.Miter, 2.0); c = np.array(m["c"], float)
        if H["form"] == "band" or not m.get("sektoren"):
            g = m.get("grenzen") or [c[0] - 1e3, c[1] - 1e3, c[0] + 1e3, c[1] + 1e3]; ring = ring ^ CrossSection([[[g[0] - 0.1, g[1] - 0.1], [g[2] + 0.1, g[1] - 0.1], [g[2] + 0.1, g[3] + 0.1], [g[0] - 0.1, g[3] + 0.1]]]); wo = f"im Rechteck x {g[0]:.1f}..{g[2]:.1f} y {g[1]:.1f}..{g[3]:.1f}"
        else:
            S_ = m["sektoren"]; ns = len(S_); an = [bool(S_[i] or S_[(i - 1) % ns] or S_[(i + 1) % ns]) for i in range(ns)]; b = koerper.bounding_box(); R_ = float(np.hypot(b[3] - b[0], b[4] - b[1])) + a_ + 5.0
            if not all(an):
                keile = [CrossSection([[[c[0], c[1]]] + [[c[0] + R_ * math.cos(w), c[1] + R_ * math.sin(w)] for w in np.linspace(-math.pi + i * 2 * math.pi / ns - 0.01, -math.pi + (i + 1) * 2 * math.pi / ns + 0.01, 4)]]) for i in range(ns) if an[i]]
                ring = ring ^ CrossSection.batch_boolean(keile, OpType.Add)
            wo = f"{sum(S_)} von {ns} Sektoren belegt, {sum(an)} gebaut"
        if ring.is_empty():
            belege.append(dict(seite="wand", element=f"{name} {H.get('id', '')} NICHT gebaut (leer nach Beschnitt)", quelle="tools/wolke_rest.py; Gueltigkeits-Guard bauteile.ringkoerper_aus_wolkenrest")); continue
        koerper = koerper + M.extrude(ring, z1 - z0).translate((0, 0, z0))
        belege.append(dict(seite="wand", element=f"{name} {H.get('id', '')}: z {z0:.2f}..{z1:.2f} m, Ausladung {a_:.2f} m vor dem Modellquerschnitt, {wo}",
                           quelle=f"dichte Wolke: Rest am Modell ({H['punkte']} Punkte), Ausladung = Median der aeusseren Punkte je Sektor, Streuung {m['rest']} m (tools/wolke_rest.py)",
                           hinweis="ANNAHME: Rechteckprofil (kein Gesimsprofil, Unterseite waagrecht), voll; nur gebaut, wo die Wolke Punkte hat - uebrige Seiten FEHLEN (nicht gespiegelt); Profil/Hoehen aus Fotokanten nachmessen (offen)"))
    return koerper, belege


def wolkenrest_am_rundkoerper(datei, anteil=0.5, n=9):
    """Ring/Band-Eintraege aus koerper_auto.json, deren Kasten zu >= anteil im RAUM eines angenommenen Rundkoerpers liegt -> {id: (anteil, rund_id)}.
    25.11.2026 (Nutzerbefund Kette 1122zd "so ganz viele komische eckige Quader", Treppenturm): band0/band1 (z 10,2-11,6 m, Ausladung 0,40/0,55 m) sind Wolkenpunkte des
    Turmkranzes. ringkoerper_aus_wolkenrest baut sie VOR dem Rundkoerper als Versatz des Modellquerschnitts (dort: LoD2-Prisma des Rundanbaus) im Rechteck = eckige Platten
    am runden Turm. Kranz/Gesims eines Rundkoerpers kommen aus seinem gemessenen Drehprofil (rund_aus_umriss: Umriss + Fotokanten), die Wolke ist dort nur Lage.
    Raum je Rundkoerper: Achse (kreis), Radius = groesster gemessener Radius (Profil, gueltiges Dach) + die EIGENE gemessene Ausladung des Bandes, z 0 .. Oberkante (Profil/Dachspitze)
    + Ausladung. Kasten-Anteil auf einem n^3-Raster. anteil 0,5 = ANNAHME (wie wolke_rest SW vorbau_anteil). MIT_WOLKENREST_AM_RUND=1 = alter Weg (nur rote Probe)."""
    if os.environ.get("MIT_WOLKENREST_AM_RUND") == "1" or not os.path.exists(datei): return {}
    HH = json.load(open(datei)).get("haufen", [])
    rund = []
    for R in HH:
        P = R.get("profil") or []; k = R.get("kreis") or {}
        if R.get("form") != "rund" or R.get("angenommen") is False or not P or "x" not in k: continue
        D = R.get("dach") or {}; dg = bool(D.get("gueltig"))
        r_max = max([float(p[1]) for p in P] + ([float(D.get("r_traufe") or 0.0)] if dg else []))
        z_top = max([float(p[0]) for p in P] + ([float(D.get("z_spitze") or 0.0)] if dg else []))
        rund.append((R.get("id", "rund"), float(k["x"]), float(k["y"]), r_max, z_top))
    if not rund: return {}
    aus = {}
    for H in HH:
        if H.get("form") not in ("ring", "band") or H.get("angenommen") is False or not H.get("kasten") or len(H["kasten"]) < 6: continue
        a = np.asarray(H["kasten"], float); g = [np.linspace(a[i], a[i + 3], n) for i in range(3)]; X, Y, Z = np.meshgrid(*g, indexing="ij")
        aus_ = float((H.get("mass") or {}).get("ausladung") or 0.0); best = (0.0, None)
        for rid, x, y, r_max, z_top in rund:
            f = float(((np.hypot(X - x, Y - y) <= r_max + aus_) & (Z <= z_top + aus_)).mean())
            if f > best[0]: best = (f, rid)
        if best[0] >= anteil: aus[H.get("id")] = (round(best[0], 2), best[1])
    return aus


def stabkoerper_aus_wolkenrest(koerper, datei, nseg=16):
    """Schlanker hoher Koerper (Stange, Fiale, Schornstein, Helmstange) aus tools/wolke_rest.py, Form 'stab': lotrechte Achse (x, y), gemessenes Radiusprofil r(z) in 0,25-m-Scheiben
    als Kegelstuempfe. Unten um 0,4 m bis an das Modell verlaengert (Wolke naeher als 0,35 m am Modell zaehlt nicht zum Rest). Guard: Radius mindestens das halbe Druck-Mindestmass
    (MINMM x SCALE, Vorgabe 0,8 mm x 87 = 3,5 cm) - duennere Staebe waeren nicht druckbar (im Beleg)."""
    belege = []; rmin = 0.5 * float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    for H in _wolkenrest_haufen(datei, ("stab",)):
        m = H["mass"]; P = [[float(z), max(float(r), rmin)] for z, r, _ in (m.get("profil") or [])]; x, y = float(m["x"]), float(m["y"])
        if len(P) < 2: P = [[float(m["z0"]), max(float(m["r"]), rmin)], [float(m["z1"]), max(float(m["r"]), rmin)]]
        z_u = max(float(m["z0"]) - 0.4, 0.0)
        koerper = koerper + schaft_aus_profil((x, y), P, max(float(m["z1"]), P[-1][0] + 0.02), nseg, z_unten=z_u)   # 09.12. TOR72: ein Drehkoerper statt Stumpf-Stapel (keine Mikrostufen)
        belege.append(dict(seite="wand", element=f"Stab {H.get('id', '')} bei x {x:.2f} y {y:.2f}: z {z_u:.2f}..{float(m['z1']):.2f} m, Radius {float(np.median([p[1] for p in P])):.2f} m",
                           quelle=f"dichte Wolke: Rest am Modell ({H['punkte']} Punkte), Achse = Ausgleichsgerade, Radius = mittlerer Achsabstand je 0,25-m-Scheibe, Streuung {m['rest']} m, Neigung {m.get('neigung_grad')} Grad (tools/wolke_rest.py)",
                           hinweis="ANNAHME: runder Querschnitt, lotrecht, voll, unten 0,4 m bis an das Modell verlaengert" + (f"; Radius auf Druck-Mindestmass {rmin:.3f} m angehoben (gemessen {m['r']} m)" if float(m["r"]) < rmin else "") + "; Kopf/Knauf nur, soweit die Wolke ihn zeigt"))
    return koerper, belege


def kasten_aus_fotomass(koerper, H, q, luecke_max=0.5, einbinden=0.05):
    """Quader an einer Wand mit MASS AUS FOTOKANTEN (q = tools/wolkenrest_fotobeleg.beleg(...)['mass']: Rahmen o/d/n der Fassade, u0/u1 + z1 + Front w1 aus der Oberkante des
    Linien-Sweeps, z0 aus der Unterkante oder Boden). Rueckseite = gebaute Wand im Streifen dahinter (wand_hinter_streifen, Kontakt-Guard wie kastenkoerper_aus_wolkenrest, 28.11.);
    keine Wand bis luecke_max -> nicht gebaut. Aus der Wolke kommt nur die Lage (welche Fassade/welcher Bereich). Guard: jede Kante >= 0,2 m. -> (koerper, beleg)"""
    o, d, n = (np.asarray(q[k], float) for k in ("o", "d", "n")); u0, u1, z0, z1, w1 = (float(q[k]) for k in ("u0", "u1", "z0", "z1", "w1"))
    ws = [w for w in wand_hinter_streifen(koerper, o, d, n, u0, u1, -luecke_max, w1, [z0 + f * (z1 - z0) for f in (0.25, 0.5, 0.75)]) if w is not None]
    if not ws or w1 - min(ws) < 0.2 or u1 - u0 < 0.2 or z1 - z0 < 0.2:
        return koerper, dict(seite="wand", rolle="nicht_gebaut", element=f"Kasten {H.get('id', '')} NICHT gebaut (" + ("kein Kontakt: keine Modellwand hinter der Fotofront" if not ws else "Kante < 0,2 m") + ")", quelle="Fotokanten (tools/wolkenrest_fotobeleg.py); Guard bauteile.kasten_aus_fotomass")
    w0 = min(ws) - einbinden
    koerper = koerper + M.hull_points([[o[0] + u * d[0] + w * n[0], o[1] + u * d[1] + w * n[1], z] for u in (u0, u1) for w in (w0, w1) for z in (z0, z1)])
    return koerper, dict(seite="wand", gestalt_quelle=GQ.messung("wolkenrest_fotobeleg", n_fotos=int(q.get("fotos") or 0), fassade=q.get("fassade")), element=f"Kasten {H.get('id', '')}: breit {u1 - u0:.2f} m, Front {w1:.2f} m vor der Fassade, z {z0:.2f}..{z1:.2f} m", quelle="Quelle der Gestalt: Fotokanten (Linien-Sweep) - " + q.get("grund", ""),
                         hinweis="ANNAHME: Quader (oben flach, voll), Rueckseite an der gebauten Wand; Wolke nur Lage")


def fotokoerper_aus_wolkenlage(koerper, datei, linien=None, nseg=48, rund_nur_foto=True):
    """28.11.2026 FOTO-ANNAHMEREGEL (tools/wolkenrest_fotobeleg.py, SPEC_GESTALT_AUS_FOTOKANTEN Invariante 1-3): Haufen aus audit/koerper_auto.json liefern nur die LAGE.
    Band/Ring: nie aus der Wolke gebaut - Mass nur aus dem Linien-Sweep (das Foto-Bauteil baut linien_aus_json; Beleg 'ersetzt') oder Beleg 'kein Fotomass'.
    Kasten: nur mit Ober-(+Unter-)kante als Fotokante, Mass aus den Kanten (kasten_aus_fotomass). Stab: kein Fotomass -> nicht gebaut.
    Rund: rund_nur_foto=True (Vorlage objekt_anlegen) nur mit mass_quelle 'foto_umriss' (Drehprofil aus der Fotosilhouette, tools/rund_aus_umriss.py), False = wie bisher.
    linien: Pfad zu linien_auto.json (Vorgabe: neben datei). Liefert (koerper, belege)."""
    import wolkenrest_fotobeleg as FB
    if not os.path.exists(datei): return koerper, []
    L = FB.linien_laden(linien or os.path.join(os.path.dirname(datei), "linien_auto.json")); belege = []
    aus_vb = wolkenrest_im_vorbau(datei)                                            # Haufen im Raum eines Vorbaus: Gestalt aus dessen Ebene (Befund 1122zd), hier nie gebaut
    HH = [H for H in json.load(open(datei)).get("haufen", []) if H.get("angenommen") is not False and H.get("mass") and H.get("id") not in aus_vb]
    for H in HH:
        if H.get("form") not in ("band", "ring", "kasten", "stab"): continue
        b = FB.beleg(H, L)
        if b["art"] == "foto":
            koerper, bl = kasten_aus_fotomass(koerper, H, dict(b["mass"], grund=b["grund"])); belege.append(bl)
            if H.get("veto"): GQ.veto(f"{H['form'].capitalize()} {H.get('id', '')}", H["veto"].get("art", "lage"), H["veto"].get("wert"), H["veto"].get("grenze"), H["veto"].get("quelle"), seite="wand", text=H["veto"].get("text"))   # 29.11.: koerper_schleife-Lage-Veto nur rot
            continue
        belege.append(GQ.nicht_bauen(f"{H['form'].capitalize()} {H.get('id', '')} aus dem Wolkenrest ({b['art']})", b["grund"], seite="wand", versucht="dichte Wolke (wolke_rest)", wo=f"{H['form']} z {(H.get('mass') or {}).get('z0')}..{(H.get('mass') or {}).get('z1')}"))
    if any(H.get("form") == "rund" for H in json.load(open(datei)).get("haufen", [])):
        if rund_nur_foto:
            D = json.load(open(datei)); weg = [H for H in D.get("haufen", []) if H.get("form") == "rund" and H.get("angenommen") is not False and H.get("mass_quelle") != "foto_umriss"]
            for H in weg: H["angenommen"] = False; belege.append(GQ.nicht_bauen(f"Rund {H.get('id', '')} (Drehprofil)", "kein Fotomass: Drehprofil nur aus der Wolke (mass_quelle nicht foto_umriss, Umriss ungueltig: " + str((H.get("umriss") or {}).get("grund")) + ")", seite="wand", versucht="dichte Wolke (Wolkenkreis)", wo=f"Rundkoerper {H.get('id', '')}"))
            tmp = datei + ".nur_foto.json"; json.dump(D, open(tmp, "w"))
            try: koerper, b = drehkoerper_aus_wolkenrest(koerper, tmp, nseg)
            finally: os.remove(tmp)
        else: koerper, b = drehkoerper_aus_wolkenrest(koerper, datei, nseg)
        belege += b
    return koerper, belege


def wolkenrest_koerper(koerper, datei, nseg=48, foto_tor=True, linien=None):
    """SAMMELAUFRUF fuer den Generator (eine Zeile): alle Koerper aus audit/koerper_auto.json (tools/wolke_rest.py, angenommen/verworfen durch tools/koerper_schleife.py) -
    Ring/Band zuerst (Querschnitt des Modells OHNE die uebrigen Wolkenkoerper), dann rund (drehkoerper_aus_wolkenrest), Kasten, Stab. Liefert (koerper, belege).
    28.11.2026 foto_tor=True (Vorgabe): Band/Ring/Kasten/Stab nur nach der Foto-Annahmeregel (fotokoerper_aus_wolkenlage) - Wolkenmass baut nichts mehr; Rund unveraendert
    (Drehprofil aus Fotosilhouette oder Wolke, eigene Stufe). foto_tor=False = alter Wolkenweg, NUR fuer Gegenproben in Tests."""
    belege = [dict(seite="wand", rolle="nicht_gebaut", element=f"Wolkenrest-Koerper {i_} NICHT gebaut (liegt zu {a_ * 100:.0f} % im Raum des Vorbaus {r_})", quelle="bauteile.wolkenrest_im_vorbau (wolke_rest.vorbau_raeume)",
                   hinweis="Gestalt des Vorbaus aus den Fotokanten seiner Ebene (ebenen_masse, vordach_profil); Wolke dort nur Lage-Veto - Befund 1122zd: Platte unter der Galerie")
              for i_, (a_, r_) in wolkenrest_im_vorbau(datei).items()]
    if foto_tor:
        # 29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoss 7): rund_nur_foto=True - der Wolkenkreis baut nie mehr einen Rundkoerper (Rueckfall bei ungueltigem Umriss)
        koerper, b = fotokoerper_aus_wolkenlage(koerper, datei, linien=linien, nseg=nseg, rund_nur_foto=True); return koerper, belege + b
    for f in (ringkoerper_aus_wolkenrest, lambda k, d: drehkoerper_aus_wolkenrest(k, d, nseg), kastenkoerper_aus_wolkenrest, stabkoerper_aus_wolkenrest):
        koerper, b = f(koerper, datei); belege += b
    return koerper, belege


# ---------------------------------------------------------------- 29.11.2026 QUELLE ALS FELD: zentrale Gestalt-Pflicht (tools/gestalt_quelle.gestalt_pflicht)
# Jeder hier gelistete Bau-Baustein darf nur Belege mit gueltiger gestalt_quelle (Foto-Messung >= 3 Fotos) oder rolle ohne Gestalt (vorgang/bericht/nicht_gebaut/
# veto/basis) liefern - sonst nimmt der Dekorator den GANZEN Schritt zurueck und schreibt audit/nicht_gebaut.json (Grund + Fotoauftrag). Umgestellt sind die Bausteine
# der 9 Formverstoesse aus dem Tore-Audit 29.11. (Dach, Hoehen, Wolkenrest-Koerper; LoD2-Grundkoerper in dach_bauen.gebaeude_aus_lod2 als rolle basis).
# NOCH NICHT umgestellt (Belege ohne Feld, im Quellen-Waechter ROT, hier bewusst NICHT gelistet, weil der Dekorator sie sonst ganz zuruecknaehme - Liste der
# Gegenprobe `python3 -I tools/gestalt_quelle.py --gegenprobe <stand>`): linien_aus_json, fenster_aus_json, oeffnungen_aus_json, vorbauten_aus_json,
# umgang_aus_json, korrekturen_aus_json, loch_gewaende_spaet, bogen_gewaende_spaet, laube_aus_wandbild, oeffnungen_aus_wandbild, uhren_aus_json (Uhr-Zweig).
VORKOERPER_EINBINDE_MAX_M = 2.5   # Gueltigkeits-Guard vorkoerper_aus_json: groesste Ausladung vor der Wand (m) - weiter vorn ist eine Fehlzuordnung, kein Wandkoerper
VORKOERPER_HOEHE_M = (0.05, 8.0)  # Guard: Hoehe eines Koerpers am Turmfuss (m)


def vorkoerper_aus_json(koerper, datei):
    """18.12.2026 (P0-C, Finder-Luecke M1 Wandbrunnen): KOERPER VOR DER WANDFLUCHT (Brunnenstock, Becken, Sockel) aus tools/fuss_koerper_messen.py
    (audit/fuss_koerper.json; Masse aus gepickten, triangulierten Fotokanten). Je Koerper ein senkrechtes Prisma ueber dem Grundriss-Polygon
    (Modellrahmen m, greift EINBINDE_M in die Wand) von z0 bis z1, vereinigt mit dem Koerper. Guard: Polygon gueltig (Flaeche > 0, einfach),
    Hoehe in VORKOERPER_HOEHE_M, Ausladung <= VORKOERPER_EINBINDE_MAX_M, gestalt_quelle gueltig (>= 3 Fotos, sonst nimmt gestalt_pflicht den Schritt
    zurueck). Schalter OHNE_FUSSKOERPER=1 = alter Stand (bitgleich). Liefert (koerper, belege)."""
    if os.environ.get("OHNE_FUSSKOERPER") == "1" or not os.path.exists(datei): return koerper, []
    J = json.load(open(datei)); belege = []
    for k in J.get("koerper", []):
        P = [[float(x), float(y)] for x, y in k.get("grundriss", [])]; z0, z1 = (float(v) for v in k["z"])
        cs = CrossSection([P], FillRule.NonZero) if len(P) >= 3 else None
        aus = float((k.get("masse") or {}).get("ausladung_m", 0.0))
        grund = None
        if cs is None or cs.area() <= 1e-4: grund = "Grundriss ungueltig (Flaeche 0)"
        elif not (VORKOERPER_HOEHE_M[0] < z1 - z0 < VORKOERPER_HOEHE_M[1]): grund = "Hoehe %.2f m ausserhalb %s" % (z1 - z0, VORKOERPER_HOEHE_M)
        elif aus > VORKOERPER_EINBINDE_MAX_M: grund = "Ausladung %.2f m > %.2f m" % (aus, VORKOERPER_EINBINDE_MAX_M)
        if grund:
            belege.append(dict(seite=k.get("seite") or "wand", element="Vorkoerper %s NICHT GEBAUT" % k["name"], quelle="Guard vorkoerper_aus_json: " + grund, rolle="bericht")); continue
        PO = k.get("grundriss_oben")                                  # Anlauf/Boeschung: unten Grundriss, oben (z1) eigener Umriss -> konvexe Huelle
        if PO and len(PO) >= 3: koerper = koerper + M.hull_points([(x, y, z0) for x, y in P] + [(float(x), float(y), z1) for x, y in PO])
        else: koerper = koerper + M.extrude(cs, z1 - z0).translate((0, 0, z0))
        belege.append(dict(seite=k.get("seite") or "wand", element="Vorkoerper " + k["name"], quelle="tools/fuss_koerper_messen.py (gepickte Fotokanten trianguliert)",
                           formklasse=k.get("formklasse"), masse=k.get("masse"), grundriss=P, z=[z0, z1], bauweise="vektor", gestalt_quelle=k.get("gestalt_quelle")))
    for k in J.get("nicht_gebaut", []):
        belege.append(GQ.nicht_bauen("Vorkoerper " + str(k.get("name")), str(k.get("grund")), seite=k.get("seite"), versucht="tools/fuss_koerper_messen.py"))
    return koerper, belege


GESTALT_SCHRITTE = ("dach_aus_profil", "hoehen_aus_json", "wolkenrest_koerper", "vorkoerper_aus_json")
for _n in GESTALT_SCHRITTE:
    globals()[_n] = GQ.gestalt_pflicht(_n)(globals()[_n])
del _n

def _marke(text):
    """Messmarke fuer die RAM-Spur (tools/ram_profil.py); ohne RCPARK_RAMPROFIL=1 ohne Wirkung."""
    if os.environ.get("RCPARK_RAMPROFIL"):
        import ram_profil as _RP0; _RP0.marke(text)


if os.environ.get("RCPARK_RAMPROFIL"):                                   # 01.12.2026: Speicherspitze je Funktion messen (tools/ram_profil.py, Auswertung tools/speicher_bomben.py profil); ohne Variable kein Overhead
    import ram_profil as _RP
    _RP.einhaengen(sys.modules[__name__], schwelle_mb=int(os.environ.get("RCPARK_RAMPROFIL_MB", "100")))
