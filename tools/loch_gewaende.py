#!/usr/bin/env python3
"""loch_gewaende.py - LOCH UND GEWAENDE eines Fensters/einer Tuer aus dem feinen Wandbild (23.11.2026, Kettenstufe 'bauplan' nach nischen_fenster.py).

Anlass (Kettenlauf 1122o, Schwabentor von null, audit/neben_detail_*.jpg):
  fenster_f03    Foto: kleines vergittertes Rechteckfenster in verzahntem Sandsteingewaende. Kette: 2,8 x 3,1 m Rechteck (= Erkennerkasten um das GANZE Gewaende,
                 nischen_fenster 'Zone ohne Fotozellen', weil das Wandbild oben angeschnitten ist), 0,12 m ANNAHME-Tiefe, kein Gewaende.
  fenster_f03_2  Foto: schmaler Lichtschlitz (~0,2 m) in einem Sandsteinfeld. Kette: 1,28 m Rundbogenfenster - der Erkennerkasten und die Bildkanten folgen dem
                 FARBFELD (Sandstein gegen weissen Putz), nicht dem Loch.
  oeffnung f04   Foto: Rechtecktuer (dunkles Tuerblatt) in profiliertem Sandsteinportal. Kette: nichts gebaut (oeffnungen_bogen: kein Durchblick -> verworfen,
                 oeffnungen_wandbild: 'tuer', flach) - eine geschlossene Aussentuer kam in keinem Bauteil an.
Gemeinsame Ursache: der Erkennerkasten umfasst Loch UND Gewaende; die Kette hatte nur 'Kasten = Oeffnung'. Im Wandbild sind es drei Klassen:
  WAND     = Farbe des Wandrings um die Zone (Lab-Median der belegten Zellen 0,15-0,45 m ausserhalb),
  GEWAENDE = deutlich andere Farbe als die Wand, aber NICHT dunkel (Sandstein, Putzfaschen),
  LOCH     = dunkel gegen Wand UND Gewaende (Glas, Gitter im Schatten, Tuerblatt, Schlitz) - Otsu auf der Helligkeit der Nicht-Wand-Zellen (hoechstens
             --dunkel x Wand-L); ist das Gewaende farbig (Sandstein), zaehlen dunkle Zellen mit seinem Farbton nicht (beschattete Laibung ist kein Loch).
Methode (KERNMETHODE, WANDBILD = BAUPLAN; Erkennen = nur Zone): je Eintrag der Fensterliste OHNE Nische (Paare aus nischen_fenster bleiben unberuehrt) und je
geschlossener Tuer aus oeffnungen_aussen.json (klasse 'tuer', flach oder nicht (01.12.2026), keine gebaute Oeffnung/Laube an der Stelle):
  1. Loch = groesste dunkle Komponente nahe der Zonenmitte (Schliessen 4 cm gegen Gitterstaebe), Kasten = 2-/98-%-Werte ihrer Zellen.
     Gueltig nur: lange Seite >= 0,1 m, schmale Seite >= max(Druckmindestmass, 3 Zellen) (Schlitze, 24.11.2026), >= 40 % Fuellung des Kastens, Mitte in der Zone, Loch deutlich dunkler (L <= --dunkel x Wand-L).
     Beruehrt das Loch den Rand der belegten Zellen (Wandbild angeschnitten), gilt fuer diese Seite der kleinste Erkennerkasten, der das Loch enthaelt (sonst bleibt
     die Seite mit 'angeschnitten' im Eintrag).
  2. Gewaende = Nicht-Wand-Zellen, die das Loch beruehren (Komponente am um 10 cm gewachsenen Loch), ohne Loch; Umriss (2 cm vereinfacht) in u/z.
     Gilt nur mit >= 15 % der Lochflaeche. Fuellt das Gewaende den Wandring (wandfarbe: Ring + Band bis RING_WEIT zweifarbig, aussen andere Mehrheit;
     1122w Sued f01), ist die Wand die Farbe aussen und das Gewaende darf bis zur Lochbreite reichen, dort nur in seiner Farbe am Loch. Relief-Hoehe: Ebenen-Sweep (Gewaendezellen gegen Wandring, nur 0,02-0,30 m vor der Wand plausibel), sonst
     ANNAHME Druckmindestmass (MINMM x SCALE) - im Eintrag vermerkt.
  3. Form: Eintrag ohne Bogen -> Bogen aus der Oberkante des Lochs (bogen_aus_loch: Stich/Rund), wenn messbar. Der Eintrag behaelt seine Bogenform nur, wenn das Loch dieselbe Groesse hat (Breite und Hoehe je +-25 %); sonst war die Form die des Gewaendes -> Rechteck
     (form_quelle nennt den Grund). Tiefe: Sweep im Loch gegen den Wandring (nischen_fenster.tiefe_einzeln); sonst bleibt eine gemessene Tiefe, sonst ANNAHME.
  ERKENNERKASTEN-PRUEFUNG (24.11.2026, 1122zb f04): Tuerzonen sind Erkennerkaesten - erst erkennerkasten_pruefen.pruefen (Loch fuellt die Box / Rahmen mit
  Loch / Tiefensprung, dazu Boden oder Schwelle); sonst 'Erkennerkasten verworfen' im Bericht. Eine Tuer, deren Loch schon Eintrag ist (IoU >= 0,5): 'Doppelung'.
  GUARD + FALLBACK: kein gueltiges Loch -> Eintrag unveraendert (Grund im Bericht). Ein Loch, das > 90 % der Zone fuellt, aendert nichts (Zone war schon das Loch).
Ausgabe: fenster_auto.json neu (Eingang als fenster_auto_vor_loch.json daneben); Eintraege bekommen 'loch' (Mass + Quelle) und ggf. 'gewaende'
  {umriss [[u, z]..], hoehe, hoehe_quelle}; Tueren kommen als Eintrag mit art 'tuer' dazu. Bericht loch_gewaende.json, Bild loch_gewaende_<fid>.jpg (ANSEHEN:
  rot = Loch, gelb = Gewaende, grau = Zone). Gebaut von bauteile.fenster_aus_json (Gewaende als Relief vor der Wand, dann das Loch geschnitten).
Aufruf:  loch_gewaende.py <fenster_auto.json> <fassade-ordner (elemente.json, tiefe_fNN.npz)> <fassade_fein-ordner> [--oeffnungen audit/oeffnungen_aussen.json]
         [--oeffnungen_auto audit/oeffnungen_auto.json] [--nur f03] [--aus ordner]
rc 0 = mindestens ein Loch vermessen, 3 = nichts geaendert.
"""
import sys, os, json, argparse, shutil, math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RING = (0.15, 0.45)        # Wandring um die Zone (m)
RING_WEIT = 1.0            # aeusseres Band (RING[1] .. RING_WEIT) fuer die Wandfarbe, wenn ein breites Gewaende den Wandring fuellt (1122w Sued f01)
RAND = 0.25                # Suchbereich um die Zone (Anteil der Zonengroesse; das Gewaende ragt oft ueber den Erkennerkasten)
# 25.11.2026 (Kette 1122zf, Tuer Treppenturm Nord f04, F1 0,81 -> 0,63; Befund am Foto): drei Formfehler am Gewaende/Loch
#  (a) 3-cm-Gewaendestreifen rechts (u 0,83-0,86): dunkle Lochzellen AUSSERHALB des Lochkastens bis an den Wandbildrand landeten im Gewaende-Umriss -> Umriss nur mit
#      dem Loch IM Kasten, und kein Gewaende entlang Zellen ohne Foto (LEER_RAND).
#  (b) Fransen unten (Umriss 0,57 -> 1,47 m2: Pfeilersteine/Boden unter der Schwelle, gleiche Sandsteinfarbe; Fall 'weit'): bei Tueren kein Gewaende unter der Schwelle,
#      und die weite Erweiterung (ueber gewaende_rand hinaus) bei Tueren nur, wo sie an der Kante gegen die WAND endet (strahl_beleg: Farbklassen-Grenze im
#      Mehrfoto-Wandbild, Mehrheit je Richtungssektor) - Fransen enden an Bruchstein/Boden.
#  (c) Tuer zu schmal: rechte Seite 'angeschnitten' (Wandbild endet an der Polygonkante u 0,80) kam aus dem Erkennerkasten -> Seite aus MEHRFOTOKANTEN (seite_aus_fotos:
#      Streifen der Wandebene jenseits der Schnittkante in >= 3 Fotos abgetastet, senkrechte Kante dunkel->hell, Fotos einig) statt Erkennerkasten.
LEER_RAND = 0.05           # m: Gewaendezellen so nah an Zellen ohne Foto zaehlen nicht (Wandbildrand: Ausrichtung/Mischpixel ~2-3 Zellen, Fransen < 3 cm)
KANTE_STRENG = False       # Versuch 25.11.: Austritt zusaetzlich auf Gradienten-Kante (KANTE_PZT) -> f03-Gewaende 3,97 -> 3,26 m2 mit Strahlen-Streifen (weiche Sandstein/Putz-Grenze); aus
KANTE_PZT = 90            # Perzentil des Helligkeitsgradienten im Fenster ab dem eine Zelle Kante ist (Daten-relativ, keine feste Grauwertschwelle)
SEITE_EINIG_ANTEIL = 2.0 / 3.0   # Runde 9: Lochseite aus Fotokanten nur mit >= 2/3 einigen Fotos (vorher 0,5; Tuer f04 rechts 4/7 -> 1,14 statt 0,83)
SEITE_TOL = 0.03           # m: Kantenlagen der Einzelfotos muessen auf +-3 cm einig sein (~2 Fotopixel bei 1,5 cm/px + Ausrichtung)
SEITE_MIN_FOTOS = 3        # Formfamilie/Mass aus >= 3 Fotos (CLAUDE.md)
SEITE_COS = 0.5            # Blick hoechstens 60 Grad schraeg auf die Wandebene
# 25.11.2026 (Kette 1122zh, Tuer f04 Treppenturm: Loch rechts 0,80 -> 1,14 aus Fotokanten richtig, Foto 113536; aber Gewaende endet am Wandbildrand u 0,81 ->
#  rechte Gewaendehaelfte und der Sturz rechts fehlten, das Loch lag ohne Rahmen in der Wand): an einer angeschnittenen Seite misst seite_aus_fotos zusaetzlich
#  die AUSSENKANTE des Gewaendes (Gewaende -> Wand) aus denselben Fotos (Vorderebene, staerkste Kante jenseits der Lochkante, >= 3 Fotos einig) und
#  gewaende_seite_ergaenzen() setzt dort einen Gewaendestreifen an (Lochkante .. Aussenkante, Hoehe = Gewaende-Umriss). Kein Gewaende gemessen -> kein Streifen.
NICHT_FLACHE_TUEREN = True  # 01.12.2026 (Bestand-Tor 1201a f04 0,727 -> 0,275): auch Tueren mit 'flach' False (Parallaxentiefe >= loch_stufe, z. B. Laibung) messen,
                            # wenn keine gebaute Oeffnung dort liegt und die Fassade keine Laube-Innenwand hat (laube_aus_wandbild baut nur dort nicht flache Oeffnungen)
SEITE_TIEFE_MAX = 0.5      # m: Tiefen-Sweep der Einzelkanten (Rundturm/Vorsprung: Kante bis 0,5 m vor/hinter der Facette; f04 rechts -0,13)
SEITE_TIEFE_SCHRITT = 0.01 # m: Schritt des Tiefen-Sweeps (unter SEITE_TOL)
GEW_MIN = 0.05             # m: Aussenkante mindestens so weit jenseits der Lochkante (sonst dieselbe Kante)
GEW_MAX = RING[1]          # m: Gewaende hoechstens so breit wie der Wandring der Lochmessung
# 26.11.2026 (Bestand-Tor 1122zj, Tuer f04 Treppenturm: F1 0,727 -> 0,499, Praezision 0,88 -> 0,52; Bild: Band paralleler Modellkanten in der linken Laibung,
#  Kanten mitten im rechten Sandstein, aeussere Gewaendekante fehlt). Ursachen am Foto + Schnitt nachgemessen:
#  (1) LOCHKANTE IM WANDBILD UM DIE SICHTBARE LAIBUNG VERSCHOBEN: das Mehrfoto-Wandbild liegt auf w = 0; Fotos rechts der Tuer sehen die linke Laibung (Sandstein,
#      k x T breit, T 0,25 m) - der Median zeigt dort Gewaende statt Loch -> Loch links 0,24 statt 0,13-0,15 (Mehrfotokanten 9/11 einig, Foto 113426 ohne Laibung 0,126).
#      Das Modell schnitt die Laibung 0,1 m zu weit rechts: ihre Kanten liegen im Foto auf dem Tuerblatt / neben der echten Kante. Fix: bei GEMESSENER Laibung
#      >= LAIBUNG_SEITE_MIN auch die NICHT angeschnittenen Seiten links/rechts/oben aus Mehrfotokanten (seite_aus_fotos: wer die Laibung sieht, misst die Hinterkante
#      auf w = -T, wer sie nicht sieht, die Vorderkante) - nur nach aussen (das Loch wird nie kleiner als im Wandbild), Guard wie bisher (>= 3 Fotos einig, >= Haelfte).
#  (2) AUSSENKANTE = RANDMAXIMUM: _aussenkante nahm den staerksten Gradienten ab Lochkante + GEW_MIN - der Auslauf der Lochkante selbst (rechts 5x 1,19-1,195 = erste
#      erlaubte Stelle) schlug die echte Sandstein/Putz-Kante (1,35-1,38). Jetzt nur echte lokale Maxima mit Nachbarn im erlaubten Bereich (AUSSEN_LOKAL).
#  (3) GEWAENDE-UMRISS JENSEITS DER GEMESSENEN AUSSENKANTE: das Wandbild-Gewaende reichte links bis -0,26 (Pfeilersteine/Sockel unter dem Portal, Raster-Treppe mit
#      22 Ecken), die Fotos zeigen die Aussenkante bei -0,05 (8/9 einig). gewaende_seite_ergaenzen kappt jetzt an einer GEMESSENEN Seite den Umriss jenseits der
#      Aussenkante (nur in der Hoehe der Lochseite, Sturz/Ohren darueber bleiben aus dem Wandbild).
LAIBUNG_SEITE_MIN = 0.10   # m: ab dieser gemessenen Laibungstiefe verschiebt die sichtbare Laibung die Wandbild-Lochkante messbar (k x T >= 2-3 Zellen bei k >= 0,3)
AUSSEN_IN_LOCHEBENE = False  # 17.12.2026 P0-A Teil 3: True = Aussenkante in der Tiefe der Lochkante (dw) suchen (Stand vorher, ROT-Probe); False = auf der Wandflaeche
AUSSEN_ZWEIGIPFLIG = "innen"  # 17.12.2026 P0-A Teil 3: zweigipflige Aussenkante (zwei Gruppen >= SEITE_MIN_FOTOS, > 2 x SEITE_TOL) -> 'innen' | 'aussen' | 'dicht' (Stand vorher)
AUSSEN_LOKAL = True        # _aussenkante: nur lokale Maxima mit beiden Nachbarn im erlaubten Bereich (False = alter Weg, nur fuer ROT-Proben)
VORDERKANTE = True         # 29.11.2026 seiten_messen: ohne gemessene Laibung links/rechts/oben als Vorderkante aus Fotos ohne sichtbare Laibung (False = Stand vorher, ROT-Proben)
# 29.11.2026 (Abnahme Fenster Runde 2, Teilbau 085535, Schlitz f03 u 0,89-1,01 z 11,1-12,0): die Vorderkante rechts sprang auf 1,348 (6/12 Fotos, zwei Gruppen
#  ~1,00 und ~1,35) - die Kante Sandsteinquader -> Putz, eine FARBKANTE; das Loch wurde 0,46 statt 0,12 m breit (L-Arm im Bild, Foto-F1 0,156 -> 0,516 fuer eine
#  Kante am falschen Ort). Fehlerklasse 'Lochkante aus Farb-/Fugenkante statt aus Tiefe'. Regel (Spec R8): eine Lochkante, die das Loch VERGROESSERT, gilt nur,
#  wenn die Tiefe im hinzukommenden Streifen belegt ist (Ebenen-Sweep tiefe_<fid>.npz aus den Fotos: Streifen liegt >= LOCH_TIEFE_MIN hinter dem Wandring);
#  liegt der Streifen in der Wandebene, ist die Kante eine MALKANTE (kein Loch); ist er nicht messbar, bleibt die Wandbild-Kante (nicht raten).
TIEFENBELEG = True         # False = Stand vorher (Farbkante reicht), nur fuer ROT-Proben
LOCH_TIEFE_MIN = 0.04      # m: Streifen mindestens so weit hinter der Wand -> Loch belegt (Sweep-Loch f01 selbst nur 0,05 tief; f03-Fugenstreifen 0,00)
WAND_TOL = 0.03            # m: Streifen innerhalb +- so viel von der Wand -> Malkante
LAIBUNG_AUS_FOTOS = True   # 29.11.2026 seiten_messen: Laibungstiefe aus den Fotokanten der Laibung, wenn nicht gemessen (False = Stand vorher)
GEWAENDE_VOR_MIN = 0.02    # m: Rahmung (Gewaende) steht messbar vor dem Putz ab 2 cm Sweep-Abstand (wie sweep_werte: Gewaendehoehe erst ab 0,02 plausibel)
GEWAENDE_STREU_MAX = 0.08  # m: Interquartilsabstand der Sweep-Tiefe im Gewaende hoechstens so gross, sonst uneinig (Tiefe nicht belegt)


def wandfarbe(lab, d, bel, trennung=15.0, it=12):
    """WANDFARBE um eine Zone (24.11.2026, Befund 1122w Sued-Fenster f01: breites Sandstein-Gewaende mit Keilsteinfaecher fuellt den Wandring 0,15-0,45 m -> der
    Ring-Median WAR der Sandstein, das Gewaende galt als Wand und fehlte im Modell). Liefert (wand_lab, rausch, weit):
    Standard wie bisher: Median des Wandrings, rausch = 2 x Median-Abstand im Ring. Ist der Ring + das aeussere Band (bis RING_WEIT) ZWEIFARBIG (2-Mittel, Abstand
    der Mitten >= trennung) und ist die Mehrheitsfarbe des AEUSSEREN Bands nicht die des Rings, dann ist die Wand das Material, das nach aussen weiterlaeuft:
    wand = Median dieser Klasse, rausch nur aus ihren Zellen, weit = True (das Gewaende reicht ueber den Ring hinaus)."""
    nah = (d >= RING[0]) & (d <= RING[1]) & bel; fern = (d > RING[1]) & (d <= RING_WEIT) & bel
    w0 = np.median(lab[nah], axis=0); r0 = 2.0 * float(np.percentile(np.linalg.norm(lab[nah] - w0, axis=1), 50))
    if fern.sum() < 50: return w0, r0, False
    alle = nah | fern; X = lab[alle]; Xs = X[:: max(1, len(X) // 20000)]
    c = np.stack([w0, np.median(lab[fern], axis=0)])
    if np.linalg.norm(c[0] - c[1]) < 1e-3: c[1] = Xs[np.argmax(np.linalg.norm(Xs - w0, axis=1))]
    for _ in range(it):                                                    # 2-Mittel (Lab), Start: Ring-Median und Band-Median
        k = np.linalg.norm(Xs[:, None, :] - c[None], axis=2).argmin(1)
        if (k == 0).sum() < 10 or (k == 1).sum() < 10: return w0, r0, False
        c = np.stack([np.median(Xs[k == 0], axis=0), np.median(Xs[k == 1], axis=0)])
    if np.linalg.norm(c[0] - c[1]) < trennung: return w0, r0, False       # einfarbig: wie bisher
    kf = np.linalg.norm(lab[fern][:, None, :] - c[None], axis=2).argmin(1); kw = int(np.bincount(kf, minlength=2).argmax())
    if (kf == kw).mean() < 0.5: return w0, r0, False
    if np.linalg.norm(w0 - c[kw]) < 0.5 * np.linalg.norm(c[0] - c[1]): return w0, r0, False     # Ring-Median ist schon die Wand (Normalfall)
    ka = np.linalg.norm(X[:, None, :] - c[None], axis=2).argmin(1); Xw = X[ka == kw]
    w = np.median(Xw, axis=0); return w, 2.0 * float(np.percentile(np.linalg.norm(Xw - w, axis=1), 50)), True


def bogen_aus_loch(m, U, Z, lu0, lu1, lz1, c, rest_max=0.025):
    """OBERKANTE DES LOCHS -> Bogenform (24.11.2026, 1122w Sued f01: Bogen kam als Stich 9 cm aus dem Erkennerumriss, das Wandbild zeigt den Bogen des Lochs selbst).
    Je Spalte die oberste Lochzelle; Modelle (Breite b = lu1 - lu0, a = b/2, Scheitel = lz1): gerade (Pfeil 0), Stich (Kreissegment, Pfeil h < a), Rund (h = a).
    Scheitel = P90 der Mittelspalten. Gewinner = kleinster Median-Rest; gilt nur mit Rest <= rest_max und >= 5 Spalten. None = kein Bogen messbar (Pfeil < max(3 cm, 3 Zellen)) -> Kasten bleibt."""
    sp = np.nonzero(m.any(0))[0]
    if len(sp) < 5: return None
    top = np.array([Z[:, j][m[:, j]].max() for j in sp]) + c / 2; uj = U[0, sp]
    a = (lu1 - lu0) / 2; mu = (lu0 + lu1) / 2; x = uj - mu; s = (np.abs(x) <= 0.95 * a)
    if s.sum() < 5 or a < 0.05: return None
    x, top = x[s], top[s]; best = None
    mi = np.abs(x) <= 0.2 * a
    sz = float(np.percentile(top[mi], 90)) if mi.sum() >= 2 else lz1      # Scheitel = Oberkante der Mittelspalten (P98 aller Lochzellen liegt beim Bogen tiefer)
    rest = {}
    for h in list(np.arange(0.0, a, max(c, 0.005))) + [a]:
        if h < 1e-6: pred = np.full_like(x, sz)
        else:
            R = (a * a + h * h) / (2 * h); pred = sz - R + np.sqrt(np.maximum(R * R - x * x, 0.0))
        r = float(np.median(np.abs(top - pred))); rest[h] = r
        if best is None or r < best[0] - 1e-9: best = (r, h)
    r, h = best
    if r > rest_max: return None
    if h < max(0.03, 3 * c): return None                                   # kein messbarer Bogen: Kasten der Komponente bleibt (gerade)
    if h >= 0.9 * a or rest[a] <= r + max(c, 0.005):                       # Halbkreis gleich gut (Randspalten steil, Pfeil dort unscharf) -> Formfamilie rund
        return dict(form="rund", kaempfer=round(float(sz - a), 3), scheitel=round(sz, 3), rest_m=round(rest[a], 3))
    return dict(form="stich", kaempfer=round(float(sz - h), 3), scheitel=round(sz, 3), rest_m=round(r, 3))


def _lab(bgr):
    import cv2
    L = cv2.cvtColor(np.ascontiguousarray(bgr, np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
    L[..., 0] *= 100.0 / 255.0; L[..., 1:] -= 128.0
    return L


def _otsu(v):
    """Otsu-Schwelle einer 1-D-Werteliste (float)."""
    v = np.asarray(v, float)
    if v.size < 10 or v.max() - v.min() < 1e-6: return None
    h, e = np.histogram(v, 128); m = 0.5 * (e[1:] + e[:-1]); w0 = np.cumsum(h); w1 = w0[-1] - w0
    s0 = np.cumsum(h * m); mu0 = s0 / np.maximum(w0, 1); mu1 = (s0[-1] - s0) / np.maximum(w1, 1)
    k = int(np.argmax(w0 * w1 * (mu0 - mu1) ** 2)); return float(e[k + 1])


def _zwei_farbgruppen(v, abstand, min_n=20):
    """Farbton-Projektion v der dunklen Zellen einer Zone -> True, wenn sie in ZWEI Gruppen zerfaellt (Otsu; je Gruppe >= min_n Zellen, Mediane >= abstand
    auseinander): beschattete Laibung (Steinfarbe) neben dunklem Loch/Tuerblatt. Eine Gruppe (einheitlich steinfarbenes Loch) -> False (16.12.2026 P-W)."""
    v = np.asarray(v, float); t = _otsu(v)
    if t is None: return False
    lo, hi = v[v <= t], v[v > t]
    return bool(lo.size >= min_n and hi.size >= min_n and float(np.median(hi)) - float(np.median(lo)) >= abstand)


class Raster:
    """Wandbild-Ausschnitt: Pixel (i, j) <-> (u, z); u0, z1 = linke obere Ecke des GANZEN Bildes, c = Zellgroesse (m)."""
    def __init__(self, u0, z1, c, H, W): self.u0, self.z1, self.c, self.H, self.W = float(u0), float(z1), float(c), int(H), int(W)
    def ij(self, u, z): return int(round((self.z1 - z) / self.c)), int(round((u - self.u0) / self.c))
    def fenster(self, u0, u1, z0, z1):
        i0, j0 = self.ij(u0, z1); i1, j1 = self.ij(u1, z0)
        return max(0, i0), min(self.H, i1), max(0, j0), min(self.W, j1)


def fotokanten(L, bel):
    """Kantenkarte des Wandbilds (Mehrfoto-Median): Helligkeitsgradient >= KANTE_PZT-Perzentil der belegten Zellen im Fenster (daten-relativ), 1 Zelle Spielraum."""
    import cv2
    g = cv2.GaussianBlur(L.astype(np.float32), (0, 0), 1.0); gm = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
    if bel.sum() < 50: return np.zeros(L.shape, bool)
    k = (gm >= float(np.percentile(gm[bel], KANTE_PZT))) & bel
    return cv2.dilate(k.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)


def strahl_beleg(ext, g, ziel, mitte, max_schritte, sektoren=0):
    """ERWEITERUNG NUR, WO FOTOKANTEN DAS GEWAENDE BELEGEN (25.11.2026, Fransen f04): je Erweiterungszelle den Strahl von der Lochmitte (mitte = (i, j)) nach aussen
    verfolgen, bis er das Gewaende g verlaesst. Die Zelle bleibt nur, wenn die Austrittszelle in 'ziel' liegt (Aufrufer: WAND auf einer Fotokante = Gewaende endet mit
    Materialwechsel an der Wand). Franse zwischen Bruchstein/Boden (Austritt in Fremdes, kein Wandrand) oder bis an den Fensterrand faellt weg.
    -> Maske der belegten Erweiterungszellen."""
    ii, jj = np.nonzero(ext)
    if not len(ii): return np.zeros_like(ext)
    di = ii - float(mitte[0]); dj = jj - float(mitte[1]); nr = np.hypot(di, dj); nr[nr < 1e-9] = 1.0; di /= nr; dj /= nr
    H, W = g.shape; offen = np.ones(len(ii), bool); ok = np.zeros(len(ii), bool)
    for k in range(1, int(max_schritte) + 1):
        if not offen.any(): break
        pi = np.rint(ii + k * di).astype(int); pj = np.rint(jj + k * dj).astype(int); drin = (pi >= 0) & (pj >= 0) & (pi < H) & (pj < W)
        raus = offen & ~drin; offen &= ~raus                                          # Fensterrand: keine Kante gesehen -> nicht belegt
        q = offen & drin; aus_ = np.zeros(len(ii), bool); aus_[q] = ~g[pi[q], pj[q]]
        ok[aus_] = ziel[pi[aus_], pj[aus_]]; offen &= ~aus_
    if sektoren:                                                                  # Mehrheit je Richtungssektor: einzelne weiche Randstellen reissen keine Strahlen-Streifen
        b = ((np.arctan2(di, dj) + np.pi) / (2 * np.pi) * sektoren).astype(int) % sektoren
        anteil = np.bincount(b, weights=ok.astype(float), minlength=sektoren) / np.maximum(np.bincount(b, minlength=sektoren), 1)
        ok = anteil[b] >= 0.5
    out = np.zeros_like(ext); out[ii[ok], jj[ok]] = True
    return out


def loch_messen(bgr, R, zone, kleine_kaesten=(), dunkel=0.6, min_m=0.1, fuell_min=0.4, gewaende_min=0.15, gewaende_rand=0.10, art=None):
    """Loch und Gewaende in der Zone [u0, u1, z0, z1] eines Wandbilds (bgr, 0 = keine Fotozelle). Liefert dict mit 'loch' {u0,u1,z0,z1,...} und ggf.
    'gewaende' {umriss, flaeche_m2} oder 'fehler'. art 'tuer' (25.11.2026): kein Gewaende unter der Schwelle (Lochunterkante)."""
    import cv2
    u0, u1, z0, z1 = map(float, zone); bu, bz = u1 - u0, z1 - z0
    ru, rz = max(RAND * bu, RING[1] + 0.05), max(RAND * bz, RING[1] + 0.05); rw = RING_WEIT + 0.05
    i0, i1, j0, j1 = R.fenster(u0 - max(ru, rw), u1 + max(ru, rw), z0 - max(rz, rw), z1 + max(rz, rw))
    if i1 - i0 < 5 or j1 - j0 < 5: return dict(fehler="Zone ausserhalb des Wandbilds")
    A = np.asarray(bgr[i0:i1, j0:j1]); bel = A.reshape(-1, 3).sum(1).reshape(A.shape[:2]) > 0
    c = R.c; II, JJ = np.mgrid[i0:i1, j0:j1]; U = R.u0 + JJ * c; Z = R.z1 - II * c
    du = np.maximum(np.maximum(u0 - U, U - u1), 0.0); dz = np.maximum(np.maximum(z0 - Z, Z - z1), 0.0); d = np.hypot(du, dz)
    inn = (d == 0) & bel; ring = (d >= RING[0]) & (d <= RING[1]) & bel
    if inn.sum() < 50: return dict(fehler="Zone ohne Fotozellen im Wandbild")
    if ring.sum() < 50: return dict(fehler="kein Wandring mit Fotozellen um die Zone")
    lab = _lab(A)
    # Median statt P90: im Ring liegen oft Nachbarbauteile (Bossenquader, Schilder) - die Wand ist die Mehrheit; fuellt ein breites Gewaende den Ring: wandfarbe()
    wand, rausch, weit = wandfarbe(lab, d, bel); dist = np.linalg.norm(lab - wand, axis=2)
    schwelle = max(1.5 * rausch, 10.0)      # KEIN Otsu ueber die Zone: der trennt dann Tuerblatt gegen Sandstein statt Nicht-Wand gegen Wand (f04-Portal fiel weg)
    fremd = (dist > schwelle) & bel & (d <= (RING_WEIT if weit else max(ru, rz)))
    Lw = float(wand[0]); Lf = lab[..., 0]
    kand = fremd & (d == 0)
    if kand.sum() < 20: return dict(fehler=f"in der Zone kaum Nicht-Wand-Farbe (Schwelle {schwelle:.1f})", wand_L=round(Lw, 1))
    tL = _otsu(Lf[kand]); tL = min(tL if tL is not None else Lw, dunkel * Lw)
    dk = (Lf <= tL) & bel & (d <= 0.05 + 2 * c)
    # Farbton des Gewaendes (helle Nicht-Wand-Zellen): beschattete Gewaendeflaechen (Laibung im Schatten) sind dunkel, behalten aber den Farbton -
    # ist das Gewaende deutlich farbig (|a,b| > 8), zaehlen dunkle Zellen mit >= halbem Gewaende-Farbanteil nicht zum Loch (f04: Portal-Laibung im Schatten)
    hell = kand & (Lf > tL); gab = np.median(lab[hell][:, 1:], axis=0) if hell.sum() >= 20 else np.zeros(2); gn = float(np.hypot(*gab))
    if gn > 8.0:
        proj = (lab[..., 1] * gab[0] + lab[..., 2] * gab[1]) / gn
        # 16.12.2026 P-W (Kurzkette kurz_20261216_170815, Schlitz f03 West z 17,8-18,8 aus 14/14 Fotos -> Loch 0,08 x 0,20 m, Bestand-Tor rot): traegt das LOCH selbst
        # den Steinfarbton (Lichtschlitz in Sandsteinlaibung, L 6-8, Projektion 3-10 bei Chroma 11,7), streuen seine Zellen um 0,5 x Chroma und der Ausschluss zerlegt
        # EIN schwarzes Loch. Ausschluss nur, wenn der Farbton der dunklen Zellen ZWEI Gruppen bildet (Mediane >= 0,5 x Chroma auseinander, wie Laibung neben Tuerblatt).
        if os.environ.get("LOCH_FARBTON_GRUPPEN", "1") == "0" or _zwei_farbgruppen(proj[dk & (d == 0)], 0.5 * gn): dk &= proj < 0.5 * gn
    k = max(3, 2 * int(round(0.02 / c)) + 1); dk = cv2.morphologyEx(dk.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    dk = cv2.morphologyEx(dk, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab_k, st, _ = cv2.connectedComponentsWithStats(dk, 8)
    if n <= 1: return dict(fehler="kein dunkles Loch in der Zone", wand_L=round(Lw, 1), schwelle_L=round(tL, 1))
    mu, mz = (u0 + u1) / 2, (z0 + z1) / 2; best = None
    for q in range(1, n):
        m = lab_k == q; fl = float(m.sum()) * c * c
        if fl < (schmal_minimum(c, min_m) * min_m) * 0.5: continue
        cu, cz = float(U[m].mean()), float(Z[m].mean())
        if not (u0 <= cu <= u1 and z0 <= cz <= z1): continue
        wert = fl / (1.0 + np.hypot((cu - mu) / bu, (cz - mz) / bz))
        if best is None or wert > best[0]: best = (wert, q)
    if best is None: return dict(fehler="kein dunkles Loch (>= %.2f m) mit Mitte in der Zone" % min_m, wand_L=round(Lw, 1), schwelle_L=round(tL, 1))
    m = lab_k == best[1]
    lu0, lu1 = (float(np.percentile(U[m], p)) for p in (2, 98)); lz0, lz1 = (float(np.percentile(Z[m], p)) for p in (2, 98))
    lu0 -= c / 2; lu1 += c / 2; lz0 -= c / 2; lz1 += c / 2
    Lloch = float(np.median(Lf[m])); fuell = float(m.sum()) * c * c / max((lu1 - lu0) * (lz1 - lz0), 1e-9)
    if Lloch > dunkel * Lw: return dict(fehler=f"Loch nicht dunkel genug (L {Lloch:.0f} gegen Wand {Lw:.0f})")
    # 24.11.2026 (Kettenlauf 1122zb, neben_detail fenster_f03_3): Lichtschlitz 0,09 x 0,73 m im gestuften Sandsteingewaende fiel hier mit 'Loch zu klein' weg
    # (min_m 0,1 in BEIDEN Richtungen) -> der Eintrag blieb der Erkennerkasten des GEWAENDES (1,33 x 1,66 m) und wurde ein Rundbogenfenster. Schlitze sind schmal:
    # die SCHMALE Seite braucht nur das Druckmindestmass und 3 Zellen (messbar), die LANGE Seite weiter min_m.
    schmal_min = schmal_minimum(c, min_m)
    if min(lu1 - lu0, lz1 - lz0) < schmal_min or max(lu1 - lu0, lz1 - lz0) < min_m:
        return dict(fehler=f"Loch zu klein ({lu1 - lu0:.2f} x {lz1 - lz0:.2f} m; schmale Seite >= {schmal_min:.2f}, lange >= {min_m:.2f} m)")
    if fuell < fuell_min: return dict(fehler=f"Loch fuellt seinen Kasten nur zu {fuell * 100:.0f} % (kein Rechteck/Bogen, eher Schatten/Fleck)")
    # angeschnitten: Lochrand neben Zellen ohne Foto -> Seite aus dem kleinsten Erkennerkasten, der das Loch enthaelt
    leer = cv2.dilate((~bel).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & m
    an = []
    if leer.any():
        for s_, wert, ach in (("oben", lz1, Z), ("unten", lz0, Z), ("links", lu0, U), ("rechts", lu1, U)):
            if np.any(np.abs(ach[leer] - wert) < 3 * c): an.append(s_)
    loch = dict(u0=round(lu0, 3), u1=round(lu1, 3), z0=round(lz0, 3), z1=round(lz1, 3), L=round(Lloch, 1), wand_L=round(Lw, 1), fuellung=round(fuell, 2))
    if an:
        kk = [k_ for k_ in kleine_kaesten if k_[0] <= (lu0 + lu1) / 2 <= k_[1] and k_[2] <= (lz0 + lz1) / 2 <= k_[3]]
        kk = [k_ for k_ in kk if (k_[1] - k_[0]) * (k_[3] - k_[2]) < bu * bz * 0.9]
        if kk:
            k_ = min(kk, key=lambda k_: (k_[1] - k_[0]) * (k_[3] - k_[2])); ersetzt = []
            for s_, idx, key in (("oben", 3, "z1"), ("unten", 2, "z0"), ("links", 0, "u0"), ("rechts", 1, "u1")):
                if s_ in an: loch[key] = round(max(loch[key], k_[idx]) if s_ in ("oben", "rechts") else min(loch[key], k_[idx]), 3); ersetzt.append(s_)
            loch["angeschnitten"] = an; loch["ersatz"] = f"Seiten {', '.join(ersetzt)} aus dem kleinsten Erkennerkasten {[round(x, 2) for x in k_[:4]]} (Wandbild dort ohne Fotozellen)"
        else: loch["angeschnitten"] = an
    if "oben" not in an:                                                  # Oberkante im Bild -> Bogenform aus dem Loch selbst (nicht aus dem Erkennerumriss)
        bg = bogen_aus_loch(m, U, Z, lu0, lu1, lz1, c)
        if bg: loch["bogen"] = bg                                         # Scheitel = Bogenoberkante; loch z1 bleibt der 98-%-Wert (Zonenvergleich wie bisher)
    out = dict(loch=loch, schwelle_farbe=round(schwelle, 1), schwelle_L=round(tL, 1))
    # Gewaende: Nicht-Wand-Zellen, die das Loch beruehren
    kw = 2 * int(round(0.10 / c)) + 1; mw = cv2.dilate(m.astype(np.uint8), np.ones((kw, kw), np.uint8)).astype(bool)
    fr = cv2.morphologyEx(fremd.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    n2, l2, _, _ = cv2.connectedComponentsWithStats(fr, 8); ids = set(np.unique(l2[mw & (fr > 0)])) - {0}
    g = np.isin(l2, list(ids)) & ~cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) if ids else np.zeros_like(m)
    # 25.11.2026 (f04 Fransen/Streifen): kein Gewaende entlang Zellen ohne Foto (Wandbildrand) und bei Tueren keins unter der Schwelle (Boden, Pfeilerfuss)
    kl_ = 2 * int(round(LEER_RAND / c)) + 1; leer_rand = cv2.dilate((~bel).astype(np.uint8), np.ones((kl_, kl_), np.uint8)).astype(bool)
    g &= ~leer_rand
    if art == "tuer": g &= Z >= loch["z0"] - c
    nahe_g = g & (d <= gewaende_rand)
    if weit and nahe_g.sum() >= 20:
        # 24.11.2026 (1122w Sued f01): das Gewaende fuellt den Wandring -> es reicht ueber 'gewaende_rand' hinaus (Keilsteinfaecher 0,8 m). Weiter als der Rand nur
        # bis zur Lochbreite/-hoehe UND nur in der Farbe des Gewaendes am Loch (Median der Gewaendezellen am Rand): Schild/Bruchstein-Eckquader neben einem
        # Portal (Schwabentor f04) haben eine andere Farbe und bleiben draussen; danach nur, was mit dem Loch zusammenhaengt.
        out["wand_weit"] = True; weit_rand = min(RING_WEIT, max(gewaende_rand, min(lu1 - lu0, lz1 - lz0)))
        gc = np.median(lab[nahe_g], axis=0); dg = np.linalg.norm(lab - gc, axis=2); tg = max(12.0, 2.5 * float(np.median(dg[nahe_g])))
        g_farbe = g & (dg <= tg)
        g2 = (g_farbe & (d <= weit_rand)) | nahe_g
        g2 = cv2.morphologyEx(g2.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2 * int(round(0.03 / c)) + 1,) * 2, np.uint8))
        n3, l3, _, _ = cv2.connectedComponentsWithStats(g2, 8); ids3 = set(np.unique(l3[mw & (g2 > 0)])) - {0}
        g = np.isin(l3, list(ids3)) if ids3 else nahe_g
        out["gewaende_farbe_lab"] = [round(float(x), 1) for x in gc]
        # 25.11.2026 (f04: Pfeilersteine/Boden gleicher Farbe kamen als 'weites' Gewaende mit): Erweiterung (ausserhalb gewaende_rand) nur, wo der Strahl von der
        # Lochmitte das Gewaende an der Kante gegen die WAND verlaesst (strahl_beleg) oder an der Suchgrenze in Gewaendefarbe weiterlaeuft (Faecher groesser als
        # die Suche); Fransen enden an Bruchstein/Boden ohne Wandkante. Danach nur, was mit dem Loch zusammenhaengt.
        # Nur bei TUEREN (am Boden: Pfeilerfuss, Stufen, Bruchstein in Gewaendefarbe): an Fenstern (1122 f03, Verzahnung 3,97 m2) riss der Strahl-Beleg Sektoren aus
        # dem echten Gewaende (3,26 m2, Austritt in beschattete Quader) - dort bleibt die Erweiterung wie bisher.
        ext = g & ~nahe_g & (d > gewaende_rand) if art == "tuer" else np.zeros_like(g)
        if ext.any():
            wandz = bel & ~fremd & ~leer_rand; weiter = g_farbe & (d >= weit_rand - 2 * c)
            # Gewaende fuer den Strahl ohne innere Luecken (Fugen, Flecken, Loch): Austritt nur am Aussenrand
            gv = (g | m).astype(np.uint8); cs_, _ = cv2.findContours(gv, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); gv = np.zeros_like(gv); cv2.drawContours(gv, cs_, -1, 1, -1)
            ziel = cv2.dilate(((wandz & fotokanten(Lf, bel) if KANTE_STRENG else wandz) | weiter).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
            # Richtungssektoren: Bogen am Suchrand je Sektor = gewaende_rand (Aufloesung der Gewaende-Messung), Mehrheit der Strahlen je Sektor entscheidet
            n_sek = int(np.ceil(2 * np.pi * (0.5 * np.hypot(lu1 - lu0, lz1 - lz0) + weit_rand) / gewaende_rand))
            ii_, jj_ = np.nonzero(m); beleg = strahl_beleg(ext, gv.astype(bool), ziel, (ii_.mean(), jj_.mean()), int(weit_rand / c) + 3, sektoren=n_sek)
            g5 = (nahe_g | beleg).astype(np.uint8); n5, l5, _, _ = cv2.connectedComponentsWithStats(g5, 8); ids5 = set(np.unique(l5[mw & (g5 > 0)])) - {0}
            g_neu = np.isin(l5, list(ids5)) if ids5 else nahe_g
            out["weit_erweiterung"] = dict(zellen_m2=round(float(ext.sum()) * c * c, 3), belegt_m2=round(float((g_neu & ext).sum()) * c * c, 3),
                                           quelle="strahl_beleg: Austritt in die Wand (Farbklassen-Grenze im Mehrfoto-Wandbild) oder Gewaendefarbe an der Suchgrenze, Mehrheit je Richtungssektor")
            g = g_neu
    else: g = nahe_g                                                      # nur Zone + Rand: angrenzende fremde Bauteile (Eckquader des Turms, Schilder) sind kein Gewaende
    ko = 2 * int(round(0.03 / c)) + 1; g = cv2.morphologyEx(g.astype(np.uint8), cv2.MORPH_OPEN, np.ones((ko, ko), np.uint8)).astype(bool)   # Fransen < 3 cm weg (druckbar)
    gfl = float(g.sum()) * c * c
    if gfl >= gewaende_min * float(m.sum()) * c * c:
        # Loch + Gewaende EIN Umriss (g spart 1 px um das Loch aus). 25.11.2026: nur der Lochteil IM Lochkasten - dunkle Lochzellen jenseits des Kastens (bis an den
        # Wandbildrand, f04 u 0,83-0,86) waeren sonst ein Gewaendestreifen (Relief = Umriss minus Lochkasten)
        # (nur an angeschnittenen Seiten begrenzen: sonst liegt zwischen dem 2-/98-%-Kasten und dem 1-px-Ring des Gewaendes eine Luecke und der Umriss zerfiele)
        im_kasten = np.ones_like(m)
        for s_, cond in (("rechts", U <= loch["u1"]), ("links", U >= loch["u0"]), ("oben", Z <= loch["z1"]), ("unten", Z >= loch["z0"])):
            if s_ in an or (s_ == "unten" and art == "tuer"): im_kasten &= cond          # Tuer: unter der Schwelle auch kein Lochsaum
        voll = (g | cv2.dilate((m & im_kasten).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)).astype(np.uint8)
        cs, _ = cv2.findContours(voll, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cs = sorted(cs, key=cv2.contourArea, reverse=True)[:1]
        if cs:
            P = cv2.approxPolyDP(cs[0], max(1.0, 0.02 / c), True)[:, 0, :]
            um = [[round(R.u0 + (j0 + p[0]) * c, 3), round(R.z1 - (i0 + p[1]) * c, 3)] for p in P]
            if len(um) >= 3:
                out["gewaende"] = dict(umriss=um, flaeche_m2=round(gfl, 3))
    out["_masken"] = (i0, j0, m, g)
    return out


def seite_aus_fotos(kams, F, loch, seite, tiefe=None, max_fotos=12, du=0.005, dz=0.02, bilder=None, nur_vorderkante=False, nur_laibung=False, aussen=True, w_kante=0.0,
                    aussen_einzel=None):
    """SEITE EINES ANGESCHNITTENEN LOCHS AUS MEHRFOTOKANTEN (25.11.2026, f04 Treppenturm Nord: Wandbild endet an der Polygonkante u 0,80, Tuer laut Fotos bis ~1,0;
    die Seite kam aus dem Erkennerkasten). kams: {nr: (kamera, foto)} (flaeche_ortho.kameras_laden), F: Wand (o, d, n; messflaeche.versatz), loch dict(u0,u1,z0,z1),
    seite links/rechts/oben/unten, tiefe = Laibung (m, sonst 0). Je Foto (frontal >= SEITE_COS, Streifen ganz im Bild) wird ein Streifen der Wandebene von der
    Schnittkante bis RING[1] nach aussen abgetastet (mittlere 80 % der anderen Lochrichtung); Kante = Maximum des zeilenweise gemittelten, VORZEICHENRICHTIGEN Gradienten
    (Loch dunkel innen -> hell aussen). Sieht das Foto die Laibungsflaeche dieser Seite, liegt die sichtbare Hell-Dunkel-Kante an der Tuerblatt-Ecke (w = -tiefe), sonst
    an der Vorderkante (w = 0). Ergebnis gilt nur, wenn >= SEITE_MIN_FOTOS Fotos auf +-SEITE_TOL einig sind und mindestens die Haelfte der Fotos -> dict(wert, fotos,
    einig, streuung, einzel) oder dict(grund). Nie gemittelt mit dem Erkennerkasten."""
    import cv2, flaeche_ortho as FO
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); vs = float((F.get("messflaeche") or {}).get("versatz", 0.0) or 0.0)
    senkrecht = seite in ("links", "rechts"); s = 1.0 if seite in ("rechts", "oben") else -1.0
    kante = float(loch["u1" if seite == "rechts" else "u0" if seite == "links" else "z1" if seite == "oben" else "z0"])
    a0, a1 = (loch["z0"], loch["z1"]) if senkrecht else (loch["u0"], loch["u1"]); a0, a1 = a0 + 0.1 * (a1 - a0), a1 - 0.1 * (a1 - a0)
    ts = kante + s * np.arange(-2 * SEITE_TOL, RING[1] + 1e-9, du)                 # Suchachse (u bzw. z), von etwas innerhalb der Schnittkante nach aussen
    qs = np.arange(a0, a1 + 1e-9, dz if senkrecht else du * 4)
    TT, QQ = np.meshgrid(ts, qs); uu, zz = (TT, QQ) if senkrecht else (QQ, TT)
    t_ = float(tiefe or 0.0); einzel = []; kand = []
    for nr, (c, pf) in kams.items():
        Cc = FO.projektion(np.array([[o[0], o[1], 0.0]]), c)[2]; cu = float((Cc[:2] - o) @ d); cw = float((Cc[:2] - o) @ n)
        if cw <= 0: continue
        # sieht das Foto die Laibungsflaeche dieser Seite? (nur fuer links/rechts; oben/unten: Laibung oben sieht, wer tiefer steht)
        sieht = (cu < kante) if seite == "rechts" else (cu > kante) if seite == "links" else (float(Cc[2]) < kante) if seite == "oben" else (float(Cc[2]) > kante)
        if nur_vorderkante and sieht: continue                              # 29.11.2026: Laibungstiefe unbekannt -> nur Fotos, die die VORDERKANTE sehen (w = 0, tiefenfrei)
        if nur_laibung and not sieht: continue                              # 29.11.2026 laibung_aus_fotos: nur Fotos, die die Laibung dieser Seite sehen
        w = vs + float(w_kante) - (t_ if sieht else 0.0)                         # w_kante (Runde 9): Kante liegt vor (+) / hinter (-) der Wandebene (gekruemmter Turm)
        X = np.c_[o[0] + uu.ravel() * d[0] + w * n[0], o[1] + uu.ravel() * d[1] + w * n[1], zz.ravel()]
        px, zc, C = FO.projektion(X, c)
        if not (zc > 0.5).all(): continue
        v = C - X.mean(0); cosw = float(v[:2] @ n) / max(np.linalg.norm(v), 1e-9)
        if cosw < SEITE_COS: continue
        Wc, Hc = c["cx"] * 2, c["cy"] * 2
        if px[:, 0].min() < 1 or px[:, 1].min() < 1 or px[:, 0].max() > Wc - 2 or px[:, 1].max() > Hc - 2: continue
        kand.append((cosw * c["f_px"] / max(np.linalg.norm(v), 1e-9), nr, c, pf, px, sieht))
    kand.sort(key=lambda k: -k[0])
    for gue, nr, c, pf, px, sieht in kand[:max_fotos]:
        im = (bilder or {}).get(pf)
        if im is None:
            im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
            if im is None: continue
            if bilder is not None: bilder[pf] = im
        sk = im.shape[1] / (c["cx"] * 2); mx = (px[:, 0] * sk).reshape(TT.shape).astype(np.float32); my = (px[:, 1] * sk).reshape(TT.shape).astype(np.float32)
        S = cv2.remap(im, mx, my, cv2.INTER_LINEAR).astype(np.float32); S = cv2.GaussianBlur(S, (0, 0), 1.0)
        gx = cv2.Sobel(S, cv2.CV_32F, 1, 0, ksize=3)                                # entlang der Suchachse (Spalten = ts)
        prof = np.median(gx, axis=0)                                                # vorzeichenrichtig: Suchachse laeuft nach aussen, Loch dunkel -> positiv
        prof[:2] = prof[-2:] = -np.inf; jm = int(np.argmax(prof))
        # Kante nur, wo der ZEILEN-MEDIAN des Gradienten so stark ist wie die staerksten KANTE_PZT-% Einzelwerte des Streifens (durchgehende Kante, kein Rauschen/Textur)
        thr = max(float(np.percentile(np.abs(gx), KANTE_PZT)), 1e-6)
        if not np.isfinite(prof[jm]) or prof[jm] < thr: einzel.append(dict(foto=nr, grund="keine durchgehende Hell-Dunkel-Kante")); continue
        # ERSTE deutliche Kante von innen (Loch -> Gewaende), nicht die staerkste: Gewaende (Sandstein) -> heller Putz ist oft staerker als Tuerblatt -> Gewaende
        lok = [k for k in range(2, len(prof) - 2) if prof[k] >= max(thr, 0.5 * prof[jm]) and prof[k] >= prof[k - 1] and prof[k] >= prof[k + 1]]
        j = lok[0] if lok else jm
        einzel.append(dict(foto=nr, wert=round(float(ts[j]), 3), staerke=round(float(prof[j]), 1), laibung_sichtbar=bool(sieht), guete=round(float(gue), 1)))
    werte = np.array([e["wert"] for e in einzel if "wert" in e])
    if len(werte) < SEITE_MIN_FOTOS: return dict(grund=f"nur {len(werte)} Fotos mit Kante (>= {SEITE_MIN_FOTOS})", einzel=einzel, kandidaten=len(kand))
    m0 = float(np.median(werte)); ein = werte[np.abs(werte - m0) <= SEITE_TOL]; dw = 0.0
    # Runde 9 (Tuer f04 rechts 0,83 -> 1,14 im Teilbau r7/r8): Stand 032940 hatte 12 Fotos, 4 einig -> uneinig, Seite aus dem Erkennerkasten 0,83; der Teilbau sah
    # 7 Fotos (ohne die Handyfotos 26.11.), 4 einig = 57 % >= Haelfte -> 1,14 gebaut. Kanten-Tiefen-Sweep (diag_tuer.json, 24 Fotos): einig nur bei w 0..+0,05
    # mit 6/10 bzw. 5/10, sonst <= 4/10 - eine Minderheit. Regel wie bei der Laibung (Koordinator 29.11. 'Fotos uneinig -> nicht bauen'): >= SEITE_EINIG_ANTEIL.
    # Integration 01.12.2026: erst der Tiefen-Sweep (Kante vor/hinter der Messebene, s. u.), gilt aber ebenfalls nur mit >= SEITE_EINIG_ANTEIL einigen Fotos.
    if len(ein) < SEITE_MIN_FOTOS or len(ein) < SEITE_EINIG_ANTEIL * len(werte) - 1e-9:
        # 01.12.2026 (f04 Turmtuer rechts, Bestand-Tor 0,584): die Einzelkanten 1,07..1,22 liefen MIT DEM BLICKWINKEL (frontal 1,07-1,10, von rechts 1,19-1,22) -
        # die Kante liegt nicht in der Facettenebene (Rundturm: jenseits der Sehnenkante u 0,80 biegt die Wand 0,13 m zurueck). Tiefen-Sweep = Triangulation der
        # Einzelkanten: jede Fotokante ist ein Strahl (Kamera -> Abtastebene); je Tiefe dw die Schnittlage aller Strahlen, gewaehlt die Tiefe mit den meisten einigen Fotos.
        sw = None if nur_laibung else _seite_tiefe_sweep(einzel, kams, o, d, n, vs + float(w_kante), t_, senkrecht)   # laibung_aus_fotos tastet die Tiefe selbst ab
        if sw is None:
            return dict(grund=f"Fotos uneinig: {len(ein)} von {len(werte)} auf +-{SEITE_TOL} m (< {SEITE_EINIG_ANTEIL:.2f}; auch im Tiefen-Sweep +-{SEITE_TIEFE_MAX} m)", einzel=einzel)
        dw, werte, ein = sw
    wert = float(np.median(ein))
    if s * (wert - kante) < -SEITE_TOL: return dict(grund=f"Fotokante {wert:.3f} innerhalb der Schnittkante {kante:.3f} (Wandbild zeigt dort Loch)", einzel=einzel)
    out = dict(wert=round(wert, 3), fotos=len(werte), einig=len(ein), streuung=round(float(np.percentile(np.abs(ein - wert), 90)), 3), einzel=einzel)
    if dw: out["tiefe_kante"] = round(dw, 3)
    # 26.11.2026 (f04 rechts: Lochkanten der Einzelfotos 1,10-1,19, gemeinsam 1,135): Aussenkante je Foto erst jenseits SEINER eigenen Lochkante suchen - sonst ist
    # in einem Foto mit Lochkante 1,19 die Lochkante selbst die 'Aussenkante' (5 von 9 Fotos 1,19-1,195)
    basis = {e_["foto"]: e_.get("wert_tief", e_["wert"]) for e_ in einzel if "wert" in e_}
    # 17.12.2026 P0-A Teil 3 (Tuer f04, Kurzkette 081022/102929): die Aussenkante wurde in der Ebene der LOCHKANTE gesucht (vs + dw). dw ist die Tiefe der
    # Hell-Dunkel-Kante am Loch (Laibung/Tuerblatt-Ecke gemischt: rechts -0,13, oben +0,29), nicht die der Gewaende-Vorderflaeche. portal_profil trianguliert
    # dieselben Aussenkanten in (u, w) auf w -0,00/+0,03 (15-16 Fotos, 5-6 Standpunkte). In der falschen Ebene lag die rechte Aussenkante bei 1,245 statt 1,34
    # (Rahmen im Stein, Malkante als Strich auf der Wand). Unterscheidung: mischt der Sweep zwei Ebenen (Laibung t_ > 0: Fotos mit sichtbarer Laibung in -t_),
    # ist dw die Tiefe der LOCHKANTE -> Aussenkante auf der Wandflaeche (vs + w_kante, wie gewaende_vorderseite ANNAHME). Ohne Laibung (t_ 0) ist dw die Tiefe der
    # ganzen Wand (Rundturm hinter der Sehne, Teil Q) -> Aussenkante dort wie bisher. AUSSEN_IN_LOCHEBENE = True = Stand vorher (ROT-Probe).
    w_aus = aussen_ebene(vs, w_kante, dw, t_)
    if dw: out["aussen_ebene_w"] = round(w_aus, 3)
    if aussen: out["aussen"] = _aussenkante(kand[:max_fotos], bilder, o, d, n, w_aus, wert, s, senkrecht, a0, a1, du, dz, basis=basis,
                                            einzel_fotos=aussen_einzel)
    return out


def aussen_ebene(vs, w_kante, dw, t_):
    """Abtastebene (w) der Gewaende-Aussenkante (17.12.2026, P0-A Teil 3): Wandflaeche vs + w_kante; die Sweep-Tiefe dw der Lochkante nur, wenn der Sweep keine
    Laibungsebene mischte (t_ <= 0: dann liegt die ganze Wand dort) oder AUSSEN_IN_LOCHEBENE (Stand vorher)."""
    return float(vs) + float(w_kante) + (float(dw) if (AUSSEN_IN_LOCHEBENE or float(t_ or 0.0) <= 0.0) else 0.0)


def _seite_tiefe_sweep(einzel, kams, o, d, n, vs, t_, senkrecht):
    """Tiefen-Sweep der Einzelfoto-Kanten (01.12.2026): Fotokante 'wert' wurde in der Ebene w_i (vs, bzw. vs - t_ fuer Fotos, die die Laibung sehen) gemessen. Der Strahl
    Kamera -> (wert, w_i) schneidet die Ebene vs + dw bei cq + (wert - cq) * (cw - vs - dw) / (cw - w_i) (cq = Kamera-u bzw. -z, cw = Kamera-w; Laibungsfotos mit dw - t_).
    Gewaehlt wird dw in +-SEITE_TIEFE_MAX mit den meisten Fotos auf +-SEITE_TOL um die dichteste Lage (Gleichstand: kleinere Streuung, dann kleineres |dw|).
    Gilt nur mit >= SEITE_MIN_FOTOS und >= SEITE_EINIG_ANTEIL (Integration 01.12.: wie die Ebene, Runde 9) -> (dw, werte, einige) und je Foto 'wert_tief' im Eintrag, sonst None."""
    import flaeche_ortho as FO
    E = [e for e in einzel if "wert" in e]; Q = []
    for e in E:
        c = kams[e["foto"]][0]; Cc = FO.projektion(np.array([[o[0], o[1], 0.0]]), c)[2]
        cq = float((Cc[:2] - o) @ d) if senkrecht else float(Cc[2]); cw = float((Cc[:2] - o) @ n)
        Q.append((float(e["wert"]), cq, cw, vs - (t_ if e.get("laibung_sichtbar") else 0.0), t_ if e.get("laibung_sichtbar") else 0.0))
    best = None
    for dw in np.arange(-SEITE_TIEFE_MAX, SEITE_TIEFE_MAX + 1e-9, SEITE_TIEFE_SCHRITT):
        v = np.array([cq + (w0 - cq) * (cw - (vs + dw - tl)) / max(cw - wi, 1e-6) for w0, cq, cw, wi, tl in Q])
        nb = np.array([int((np.abs(v - x) <= SEITE_TOL).sum()) for x in v]); m0 = float(v[int(np.argmax(nb))]); ein = v[np.abs(v - m0) <= SEITE_TOL]
        sc = (len(ein), -float(np.std(ein)), -abs(float(dw)))
        if best is None or sc > best[0]: best = (sc, float(dw), v, ein)
    if best is None: return None
    (ne, _, _), dw, v, ein = best
    if ne < SEITE_MIN_FOTOS or ne < SEITE_EINIG_ANTEIL * len(v) - 1e-9: return None
    for e, x in zip(E, v): e["wert_tief"] = round(float(x), 3)
    return dw, v, ein


LAIBUNG_TIEFEN = np.round(np.arange(0.04, 0.80 + 1e-9, 0.02), 3)   # m: Suchgitter der Laibungstiefe aus Fotokanten
LAIBUNG_SCHAERFE = 2.0     # Abweichung bei T* +- 0,10 m muss >= so viel x der Abweichung bei T* sein (deutliches Minimum, sonst nicht messbar)


def laibung_aus_fotos(kams, F, loch, seite, vorn, bilder=None, tiefen=LAIBUNG_TIEFEN):
    """LAIBUNGSTIEFE AUS FOTOKANTEN (29.11.2026, Abnahme Fenster Runde 2, f01 Sued: Kette baute die Rundbogenoeffnung fast buendig (Sweep 0,05 m im dunklen Loch,
    Glas/Gitter ohne Textur), V3 und Foto zeigen eine tiefe Laibung). Fotos, die die Laibung der Seite SEHEN, zeigen die Hell-Dunkel-Kante an der HINTERKANTE der
    Laibung (w = -T). Fuer jede Probetiefe T wird diese Kante in der Ebene w = -T gemessen (seite_aus_fotos nur_laibung, >= SEITE_MIN_FOTOS einig); die richtige T
    legt sie auf die VORDERKANTE 'vorn' (aus den Fotos ohne Laibungssicht). ANNAHME: Laibung senkrecht zur Wand (Hinterkante ueber der Vorderkante, nicht geschraegt).
    Guard: Abweichung am Minimum <= SEITE_TOL, Minimum deutlich (LAIBUNG_SCHAERFE), T nicht am Rand des Gitters -> dict(tiefe, fotos, abweichung) oder dict(grund)."""
    ab = []
    for T in tiefen:
        q = seite_aus_fotos(kams, F, loch, seite, float(T), bilder=bilder, nur_laibung=True, aussen=False)
        ab.append((abs(q["wert"] - vorn), q["einig"]) if "wert" in q else (np.inf, 0))
    a = np.array([x[0] for x in ab]); i = int(np.argmin(a))
    if not np.isfinite(a[i]): return dict(grund=f"keine Probetiefe mit >= {SEITE_MIN_FOTOS} einigen Laibungsfotos")
    if a[i] > SEITE_TOL: return dict(grund=f"Hinterkante trifft die Vorderkante nicht (bestens {a[i]:.3f} m bei T {tiefen[i]:.2f})")
    if i == 0 or i == len(tiefen) - 1: return dict(grund=f"Minimum am Rand des Tiefengitters (T {tiefen[i]:.2f}) - nicht messbar")
    k = max(1, int(round(0.10 / float(tiefen[1] - tiefen[0])))); nb = [a[j] for j in (i - k, i + k) if 0 <= j < len(a)]
    if not nb or min(nb) < LAIBUNG_SCHAERFE * max(a[i], 0.005): return dict(grund=f"Minimum flach (T {tiefen[i]:.2f}: {a[i]:.3f} m, +-0,10: {[round(float(x), 3) for x in nb]})")
    return dict(tiefe=float(tiefen[i]), fotos=int(ab[i][1]), abweichung=round(float(a[i]), 3))


SCHRAEG_K_MIN = 0.25       # tan(Blickwinkel gegen die Wandnormale in der Suchrichtung): darunter ist die Laibung im Foto zu schmal
SCHRAEG_K_MAX = 2.0        # darueber (> 63 Grad, streifender Blick) verdeckt die Vorderkante die Hinterkante bald und das Band laeuft ueber das Loch hinaus
LAIBUNG_TOL = 0.04         # m: Einzeltiefen der Fotos auf +- so viel einig
LAIBUNG_T_MAX = 0.8        # m: tiefste gesuchte Laibung
LAIBUNG_EINIG_ANTEIL = 2.0 / 3.0   # 29.11.2026 (Koordinator, Regel 'Fotos uneinig -> nicht bauen'): eine Seite gilt nur mit >= 2/3 einigen Fotos


def laibung_aus_schraegfotos(kams, F, loch, seite, vorn, bilder=None, max_fotos=12, du=0.005, dz=0.02, t_min=0.04):
    """LAIBUNGSTIEFE AUS DER LAIBUNGSBREITE IM SCHRAEGFOTO (29.11.2026, Abnahme Fenster Runde 4, f01 Sued; Weg 1 laibung_aus_fotos scheiterte, weil die
    Seitenlaibung so dunkel ist wie das Loch). Je Foto, das die Laibung DIESER Seite sieht (aus der Kamera berechnet: linke Laibung nur von rechts, obere nur von unten):
    Streifen der Wandebene (w = versatz) von der Vorderkante 'vorn' nach INNEN, Profil = Zeilenmedian des GRADIENTENBETRAGS (beide Seiten duerfen dunkel sein).
    Vorderkante = staerkstes lokales Maximum bei vorn (+- SEITE_TOL); Innenkante (Fensterebene, Hinterkante der Laibung) = staerkstes lokales Maximum weiter innen
    (bis k x LAIBUNG_T_MAX, hoechstens 60 % der Lochbreite). Die Hinterkante (vorn, w = -T) erscheint in der Wandebene um k x T nach innen verschoben, k = Abstand der
    Kamera quer zur Kante / Abstand vor der Wand -> T = Bandbreite / k. 'oben' am Bogen: nur das mittlere Drittel (Scheitel, dort waagrecht).
    ANNAHME senkrechte Laibung. Guard: >= SEITE_MIN_FOTOS einig auf +- LAIBUNG_TOL und >= Haelfte -> dict(tiefe, fotos, einig, streuung, einzel) oder dict(grund)."""
    import cv2, flaeche_ortho as FO
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); vs = float((F.get("messflaeche") or {}).get("versatz", 0.0) or 0.0)
    senk = seite in ("links", "rechts"); s = 1.0 if seite in ("rechts", "oben") else -1.0
    breite = (loch["u1"] - loch["u0"]) if senk else (loch["z1"] - loch["z0"])
    if senk: a0, a1 = loch["z0"] + 0.1 * (loch["z1"] - loch["z0"]), loch["z1"] - 0.1 * (loch["z1"] - loch["z0"])
    else:
        m_, h_ = 0.5 * (loch["u0"] + loch["u1"]), (loch["u1"] - loch["u0"]) / 6.0; a0, a1 = m_ - h_, m_ + h_
    einzel = []; kand = []
    for nr, (c, pf) in kams.items():
        Cc = FO.projektion(np.array([[o[0], o[1], 0.0]]), c)[2]; cu = float((Cc[:2] - o) @ d); cw = float((Cc[:2] - o) @ n) - vs
        if cw <= 0.5: continue
        quer = (vorn - cu) if seite == "rechts" else (cu - vorn) if seite == "links" else (vorn - float(Cc[2])) if seite == "oben" else (float(Cc[2]) - vorn)
        k = quer / cw                                                           # > 0: Kamera auf der Gegenseite -> sieht diese Laibung
        if not SCHRAEG_K_MIN <= k <= SCHRAEG_K_MAX: continue
        innen = min(k * LAIBUNG_T_MAX, 0.6 * breite)
        ts = vorn + s * np.arange(-innen, 2 * SEITE_TOL + 1e-9, du); qs = np.arange(a0, a1 + 1e-9, dz if senk else du * 4)
        TT, QQ = np.meshgrid(ts, qs); uu, zz = (TT, QQ) if senk else (QQ, TT)
        X = np.c_[o[0] + uu.ravel() * d[0] + vs * n[0], o[1] + uu.ravel() * d[1] + vs * n[1], zz.ravel()]
        px, zc, C = FO.projektion(X, c)
        if not (zc > 0.5).all(): continue
        Wc, Hc = c["cx"] * 2, c["cy"] * 2
        if px[:, 0].min() < 1 or px[:, 1].min() < 1 or px[:, 0].max() > Wc - 2 or px[:, 1].max() > Hc - 2: continue
        kand.append((c["f_px"] / max(float(np.linalg.norm(C - X.mean(0))), 1e-9), nr, c, pf, px, TT.shape, ts, k))      # Guete = Pixel je Meter
    kand.sort(key=lambda x: -x[0])
    for _g, nr, c, pf, px, shp, ts, k in kand[:max_fotos]:
        im = (bilder or {}).get(pf)
        if im is None:
            im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
            if im is None: continue
            if bilder is not None: bilder[pf] = im
        sk = im.shape[1] / (c["cx"] * 2); mx = (px[:, 0] * sk).reshape(shp).astype(np.float32); my = (px[:, 1] * sk).reshape(shp).astype(np.float32)
        S = cv2.GaussianBlur(cv2.remap(im, mx, my, cv2.INTER_LINEAR).astype(np.float32), (0, 0), 1.0)
        g = np.abs(cv2.Sobel(S, cv2.CV_32F, 1, 0, ksize=3)); prof = np.median(g, axis=0); prof[:2] = prof[-2:] = 0.0
        thr = max(float(np.percentile(g, KANTE_PZT)), 1e-6)
        lok = np.zeros(len(prof), bool); lok[1:-1] = (prof[1:-1] >= prof[:-2]) & (prof[1:-1] >= prof[2:]) & (prof[1:-1] >= thr)
        ab = s * (ts - vorn)                                                    # > 0 aussen, < 0 innen
        vk = np.nonzero(lok & (np.abs(ab) <= SEITE_TOL))[0]
        # Vorderkante im Foto (falls sichtbar), sonst die gemessene 'vorn' selbst: Gewaende und Laibung sind oft derselbe Stein (keine Kante dazwischen)
        jv = vk[np.argmax(prof[vk])] if len(vk) else int(np.argmin(np.abs(ab)))
        ik = np.nonzero(lok & (ab < ab[jv] - k * t_min))[0]
        if not len(ik): einzel.append(dict(foto=nr, grund="keine Innenkante")); continue
        ji = ik[np.argmax(prof[ik])]
        einzel.append(dict(foto=nr, tiefe=round(float((ab[jv] - ab[ji]) / k), 3), k=round(float(k), 2), band=round(float(ab[jv] - ab[ji]), 3), vorderkante_im_foto=bool(len(vk))))
    T = np.array([e["tiefe"] for e in einzel if "tiefe" in e])
    if len(T) < SEITE_MIN_FOTOS: return dict(grund=f"nur {len(T)} Schraegfotos mit Laibungsband (>= {SEITE_MIN_FOTOS}), {len(kand)} sehen die Laibung", einzel=einzel)
    nb = np.array([int((np.abs(T - x) <= LAIBUNG_TOL).sum()) for x in T]); m0 = float(T[int(np.argmax(nb))]); ein = T[np.abs(T - m0) <= LAIBUNG_TOL]
    if len(ein) < SEITE_MIN_FOTOS or len(ein) < LAIBUNG_EINIG_ANTEIL * len(T) - 1e-9:
        return dict(grund=f"Fotos uneinig: {len(ein)} von {len(T)} auf +-{LAIBUNG_TOL} m (< 2/3)", einzel=einzel, kandidat=round(float(np.median(ein)), 3))
    t_ = float(np.median(ein))
    return dict(tiefe=round(t_, 3), fotos=len(T), einig=len(ein), streuung=round(float(np.percentile(np.abs(ein - t_), 90)), 3), einzel=einzel)


def _gruppen(werte):
    """Gruppen der Einzelfoto-Lagen (17.12.2026): wiederholt das dichteste Fenster der Breite 2 x SEITE_TOL (= +-SEITE_TOL um seine Mitte) heraus, danach
    alles naeher als SEITE_TOL am Fenster weg; nur Gruppen mit >= SEITE_MIN_FOTOS Fotos -> Liste von Arrays (dichteste zuerst)."""
    w = np.sort(np.asarray(werte, float)); out = []
    while len(w) >= SEITE_MIN_FOTOS:
        nb = np.array([int(((w >= x - 1e-9) & (w <= x + 2 * SEITE_TOL + 1e-9)).sum()) for x in w]); a = float(w[int(np.argmax(nb))])
        g = w[(w >= a - 1e-9) & (w <= a + 2 * SEITE_TOL + 1e-9)]
        if len(g) < SEITE_MIN_FOTOS: break
        out.append(g); w = w[(w < a - SEITE_TOL) | (w > a + 3 * SEITE_TOL)]
    return out


def zweigipflig_waehlen(werte, s, regel=None):
    """Zweigipflige Aussenkante (>= 2 Gruppen aus _gruppen): Gruppe nach regel (Standard AUSSEN_ZWEIGIPFLIG) -> (Array, Gruppen) oder (None, Gruppen).
    s = +1 fuer rechts/oben (aussen = groesser), -1 fuer links/unten. 'dicht' -> immer (None, ...) (Stand vorher)."""
    regel = AUSSEN_ZWEIGIPFLIG if regel is None else regel; gr = _gruppen(werte)
    if regel == "dicht" or len(gr) < 2: return None, gr
    lage = lambda g: s * float(np.median(g))
    return (min(gr, key=lage) if regel == "innen" else max(gr, key=lage)), gr


def _aussenkante(kand, bilder, o, d, n, vs, wert, s, senkrecht, a0, a1, du, dz, basis=None, einzel_fotos=None):
    """AUSSENKANTE DES GEWAENDES jenseits der gemessenen Lochkante 'wert' (25.11.2026, f04: Gewaende endete am Wandbildrand). Je Foto ein Streifen der VORDEREBENE
    (w = versatz; die Aussenkante liegt auf der Wandflaeche, keine Laibung) von wert + GEW_MIN bis wert + GEW_MAX; Kante = staerkster |Gradient| (Gewaende kann heller oder
    dunkler als die Wand sein), nur wo der Zeilenmedian die KANTE_PZT-Schwelle erreicht. Gilt mit >= SEITE_MIN_FOTOS einigen Fotos (+-SEITE_TOL, >= Haelfte) ->
    dict(wert, fotos, einig, streuung) oder dict(grund). basis {foto: Lochkante dieses Fotos} (26.11.2026): je Foto beginnt die Suche erst GEW_MIN jenseits der
    weiter aussen liegenden von gemeinsamer und eigener Lochkante (nur mit AUSSEN_LOKAL)."""
    import cv2, flaeche_ortho as FO
    ts = wert + s * np.arange(GEW_MIN - 2 * SEITE_TOL, GEW_MAX + 1e-9, du); qs = np.arange(a0, a1 + 1e-9, dz if senkrecht else du * 4)
    TT, QQ = np.meshgrid(ts, qs); uu, zz = (TT, QQ) if senkrecht else (QQ, TT)
    X = np.c_[o[0] + uu.ravel() * d[0] + vs * n[0], o[1] + uu.ravel() * d[1] + vs * n[1], zz.ravel()]
    werte = []; namen = []
    for gue, nr, c, pf, _px, _s in kand:
        im = (bilder or {}).get(pf)
        if im is None: im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
        if im is None: continue
        px, zc, _ = FO.projektion(X, c)
        if not (zc > 0.5).all(): continue
        sk = im.shape[1] / (c["cx"] * 2); mx = (px[:, 0] * sk).reshape(TT.shape).astype(np.float32); my = (px[:, 1] * sk).reshape(TT.shape).astype(np.float32)
        if mx.min() < 1 or my.min() < 1 or mx.max() > im.shape[1] - 2 or my.max() > im.shape[0] - 2: continue
        S = cv2.GaussianBlur(cv2.remap(im, mx, my, cv2.INTER_LINEAR).astype(np.float32), (0, 0), 1.0)
        gx = cv2.Sobel(S, cv2.CV_32F, 1, 0, ksize=3); prof = np.abs(np.median(gx, axis=0))
        prof[:2] = prof[-2:] = 0.0; prof[np.abs(ts - wert) < GEW_MIN] = 0.0
        if AUSSEN_LOKAL and basis and nr in basis: prof[s * (ts - wert) < max(0.0, s * (float(basis[nr]) - wert)) + GEW_MIN] = 0.0
        thr = max(float(np.percentile(np.abs(gx), KANTE_PZT)), 1e-6)
        if AUSSEN_LOKAL:
            # 26.11.2026 (f04 rechts 1,19 statt 1,35-1,38): nur lokale Maxima, deren beide Nachbarn im erlaubten Bereich liegen (ein Maximum an der ersten erlaubten
            # Stelle ist der Auslauf der Lochkante), und davon die AEUSSERSTE deutliche (>= Schwelle und >= halbe staerkste): profilierte Gewaende haben innen
            # Zwischenkanten (Fase/Falz 5 cm neben dem Loch), der Materialwechsel Gewaende -> Wand ist die letzte Kante nach aussen.
            ok_ = prof > 0; lok = np.zeros_like(ok_); lok[1:-1] = ok_[1:-1] & ok_[:-2] & ok_[2:] & (prof[1:-1] >= prof[:-2]) & (prof[1:-1] >= prof[2:])
            pl = np.where(lok, prof, 0.0); kk = np.nonzero(lok & (pl >= max(thr, 0.5 * float(pl.max()))))[0]
            if len(kk): werte.append(float(ts[kk.max()])); namen.append(nr)
            continue
        jm = int(np.argmax(prof))
        if prof[jm] >= thr: werte.append(float(ts[jm])); namen.append(nr)
    werte = np.array(werte); ez = [round(float(x), 3) for x in werte]
    # 04.12.2026 (KET55, tools/gewaende_vorderseite.py): je Einzelwert das Foto + die Abtastebene, damit die Aussenkante nachtraeglich trianguliert werden kann
    if einzel_fotos is not None: einzel_fotos[:] = [dict(foto=nm_, wert=round(float(x_), 3), laibung_sichtbar=False, ebene_w=round(float(vs), 3)) for nm_, x_ in zip(namen, werte)]
    if len(werte) < SEITE_MIN_FOTOS: return dict(grund=f"nur {len(werte)} Fotos mit Gewaende-Aussenkante (>= {SEITE_MIN_FOTOS})", einzel=ez)
    # dichteste Gruppe statt Median: profilierte Gewaende haben Zwischenkanten (Stufen, f04 rechts 1,19 / 1,35) - der Median zweier Gruppen laege dazwischen
    nb = np.array([int((np.abs(werte - x) <= SEITE_TOL).sum()) for x in werte]); m0 = float(werte[int(np.argmax(nb))]); ein = werte[np.abs(werte - m0) <= SEITE_TOL]
    # 17.12.2026 P0-A Teil 3 (Tuer f04): ZWEIGIPFLIG = zwei Gruppen mit je >= SEITE_MIN_FOTOS Fotos, > 2 x SEITE_TOL auseinander (oben 2,59/2,72 in der Lochebene,
    # rechts 1,19/1,35 auf der Wand). AUSSEN_ZWEIGIPFLIG: 'dicht' = Stand vorher (dichteste Gruppe, sonst uneinig/mehrdeutig), 'innen' = nur die Lage naeher am
    # Loch (bis dorthin zeigen alle Fotos Gewaende; aeusseres Band nicht erfunden), 'aussen' = aeusserste Gruppe (Zwischenkanten des Profils innen).
    g_, gr_ = zweigipflig_waehlen(werte, s)
    if g_ is not None:
        w_ = float(np.median(g_))
        return dict(wert=round(w_, 3), fotos=len(werte), einig=len(g_), streuung=round(float(np.percentile(np.abs(g_ - w_), 90)), 3), einzel=ez,
                    zweigipflig=dict(gruppen=[[round(float(np.median(g)), 3), len(g)] for g in gr_], regel=AUSSEN_ZWEIGIPFLIG,
                                     urteil=f"Fotos uneinig (zweigipflig): {AUSSEN_ZWEIGIPFLIG}e Lage gebaut, Band dazwischen nicht als eigene Kante"))
    rest = werte[np.abs(werte - m0) > 2 * SEITE_TOL]; n2 = max([int((np.abs(rest - x) <= SEITE_TOL).sum()) for x in rest] or [0])
    if len(ein) < SEITE_MIN_FOTOS or len(ein) < 0.5 * len(werte): return dict(grund=f"Aussenkante uneinig: {len(ein)} von {len(werte)} auf +-{SEITE_TOL} m", einzel=ez)
    if n2 >= len(ein): return dict(grund=f"Aussenkante mehrdeutig: zwei Gruppen mit {len(ein)} und {n2} Fotos", einzel=ez)
    w_ = float(np.median(ein))
    return dict(wert=round(w_, 3), fotos=len(werte), einig=len(ein), streuung=round(float(np.percentile(np.abs(ein - w_), 90)), 3), einzel=ez)


def gewaende_seite_ergaenzen(e, seite, aussen, alt, art=None, kappen=True):
    """Gewaende-Umriss des Eintrags e an der angeschnittenen 'seite' bis zur Aussenkante 'aussen' (Mehrfotokanten) verlaengern: Streifen von der alten Schnittkante
    (alt - LEER_RAND: dort fehlt das Gewaende wegen des Wandbildrands) bis aussen, quer ueber die Ausdehnung des vorhandenen Umrisses (Tuer: nicht unter die Schwelle).
    Nur mit vorhandenem Gewaende (kein Gewaende gemessen = kein Rahmen erfinden). Rueckgabe: Text fuer den Bericht oder None.
    kappen (26.11.2026, f04 links: Wandbild-Gewaende bis -0,26 mit Sockelsteinen, Fotos -0,05): an links/rechts wird der Umriss JENSEITS der gemessenen Aussenkante
    (+ SEITE_TOL) in der Hoehe der Lochseite (bis zur Lochoberkante) abgeschnitten - die Fotokante schlaegt die Farbklasse des Wandbilds; darueber (Sturz) bleibt er."""
    G = e.get("gewaende") or {}; um = G.get("umriss") or []
    if len(um) < 3 or (art == "tuer" and seite == "unten"): return None          # Tuer: kein Gewaende unter der Schwelle (wie loch_messen)
    from shapely.geometry import Polygon, box
    P = Polygon(um).buffer(0); uu = [p[0] for p in um]; zz = [p[1] for p in um]
    if seite in ("links", "rechts"):
        z0 = max(min(zz), float(e["z0"])) if art == "tuer" else min(zz); z1 = max(zz)
        a, b = (alt - LEER_RAND, aussen) if seite == "rechts" else (aussen, alt + LEER_RAND); R_ = box(min(a, b), z0, max(a, b), z1)
        if kappen:
            gross = max(uu) - min(uu) + 10.0; zk = float(e["z1"])
            K_ = box(aussen + SEITE_TOL, min(zz) - 1.0, max(uu) + gross, zk) if seite == "rechts" else box(min(uu) - gross, min(zz) - 1.0, aussen - SEITE_TOL, zk)
            P = P.difference(K_)
            if P.is_empty: return None
    else:
        if kappen and seite == "oben":                                              # Sturz: Umriss ueber der gemessenen Oberkante (+ SEITE_TOL) weg
            P = P.difference(box(min(uu) - 1.0, aussen + SEITE_TOL, max(uu) + 1.0, max(zz) + 1.0))
            if P.is_empty: return None
            if P.geom_type != "Polygon": P = max(P.geoms, key=lambda g: g.area)
            uu = [p[0] for p in P.exterior.coords]
        u0, u1 = min(uu), max(uu); a, b = (alt - LEER_RAND, aussen) if seite == "oben" else (aussen, alt + LEER_RAND); R_ = box(u0, min(a, b), u1, max(a, b))
    V = P.union(R_)
    if V.geom_type != "Polygon": V = max(V.geoms, key=lambda g: g.area)
    V = V.simplify(0.005)
    alt_fl = float(G.get("flaeche_m2") or P.area)
    G["umriss"] = [[round(float(x), 3), round(float(y), 3)] for x, y in list(V.exterior.coords)[:-1]]
    # Flaeche wie in loch_messen: Gewaende ohne Loch
    L = box(float(e["u0"]), float(e["z0"]), float(e["u1"]), float(e["z1"])); G["flaeche_m2"] = round(float(V.difference(L).area), 3)
    G["seite_aus_fotos"] = dict(G.get("seite_aus_fotos") or {}, **{seite: round(float(aussen), 3)})
    e["gewaende"] = G
    return f"Gewaende {seite} bis {aussen:.2f} (Aussenkante aus Fotos), {alt_fl:.2f} -> {G['flaeche_m2']:.2f} m2"


def sweep_werte(npz, umriss, loch, ring=RING, min_gut=0.3):
    """Tiefe je Zelle (Ebenen-Sweep, w positiv = vor der Wand) gegen den WANDRING AUSSERHALB des Gewaendes (0,15-0,45 m um Gewaende + Loch):
    (hoehe, tiefe) = (Gewaende-Median - Wand, Wand - Loch-Median). hoehe nur 0,02-0,30 m plausibel, tiefe nur 0,02-1,0 m (sonst None: Glas/Tuerblatt ohne Textur,
    Mehrdeutigkeit auf glattem Putz - nischen_fenster.plausibel gilt auch hier). Ohne Gewaende-Umriss: Ring um das Loch."""
    import cv2
    if npz is None: return None, None
    import nischen_fenster as NF
    w, gut = npz["w"], npz["gut"].astype(bool); c = float(npz["zelle"]); u0, z1 = float(npz["u0"]), float(npz["z1"]); H, W = w.shape
    a_ = lambda u, z: (int(round((u - u0) / c)), int(round((z1 - z) / c)))
    li = np.zeros((H, W), np.uint8); cv2.rectangle(li, a_(loch["u0"], loch["z1"]), a_(loch["u1"], loch["z0"]), 1, -1); li = li.astype(bool)
    voll = li.astype(np.uint8).copy()
    if umriss:
        P = np.array([[(u - u0) / c, (z1 - z) / c] for u, z in umriss]).round().astype(np.int32); cv2.fillPoly(voll, [P], 1)
    g = voll.astype(bool) & ~li
    k1, k0 = 2 * int(round(ring[1] / c)) + 1, 2 * int(round(ring[0] / c)) + 1
    r = cv2.dilate(voll, np.ones((k1, k1), np.uint8)).astype(bool) & ~cv2.dilate(voll, np.ones((k0, k0), np.uint8)).astype(bool)
    if not r.any() or gut[r].mean() < min_gut: return None, None
    gut = gut & NF.plausibel(w, gut, r); wand = float(np.median(w[r & gut]))
    h = t = None
    if umriss and (g & gut).sum() >= 5: d = float(np.median(w[g & gut])) - wand; h = round(d, 3) if 0.02 <= d <= 0.30 else None
    if li.any() and gut[li].mean() >= min_gut: d = wand - float(np.median(w[li & gut])); t = round(d, 3) if 0.02 <= d <= 1.0 else None
    return h, t


def streifen_tiefe(npz, loch, seite, neu, ring=RING, min_gut=0.3):
    """TIEFENBELEG fuer eine Lochvergroesserung (29.11.2026, TIEFENBELEG oben): Streifen zwischen der bisherigen Lochkante und 'neu' (mittlere 80 % der anderen
    Richtung) gegen den Wandring um Loch + Streifen (Ebenen-Sweep, w positiv = vor der Wand). -> dict(gilt, art 'loch'/'malkante'/'unbelegt', tiefe, gut, grund)."""
    import cv2
    if npz is None: return dict(gilt=False, art="unbelegt", grund="Tiefe nicht belegt (kein Ebenen-Sweep)")
    w, gut = npz["w"], npz["gut"].astype(bool); c = float(npz["zelle"]); u0, z1 = float(npz["u0"]), float(npz["z1"]); H, W = w.shape
    a_ = lambda u, z: (int(round((u - u0) / c)), int(round((z1 - z) / c)))
    L = dict(u0=loch["u0"], u1=loch["u1"], z0=loch["z0"], z1=loch["z1"]); key = dict(rechts="u1", links="u0", oben="z1", unten="z0")[seite]
    S = dict(L); senk = seite in ("links", "rechts")
    if senk: S.update(u0=min(L[key], neu), u1=max(L[key], neu)); dz_ = 0.1 * (L["z1"] - L["z0"]); S.update(z0=L["z0"] + dz_, z1=L["z1"] - dz_)
    else: S.update(z0=min(L[key], neu), z1=max(L[key], neu)); du_ = 0.1 * (L["u1"] - L["u0"]); S.update(u0=L["u0"] + du_, u1=L["u1"] - du_)
    ms = np.zeros((H, W), np.uint8); cv2.rectangle(ms, a_(S["u0"], S["z1"]), a_(S["u1"], S["z0"]), 1, -1); ms = ms.astype(bool)
    ges = dict(u0=min(L["u0"], S["u0"]), u1=max(L["u1"], S["u1"]), z0=min(L["z0"], S["z0"]), z1=max(L["z1"], S["z1"]))
    vo = np.zeros((H, W), np.uint8); cv2.rectangle(vo, a_(ges["u0"], ges["z1"]), a_(ges["u1"], ges["z0"]), 1, -1)
    k1, k0 = 2 * int(round(ring[1] / c)) + 1, 2 * int(round(ring[0] / c)) + 1
    r = cv2.dilate(vo, np.ones((k1, k1), np.uint8)).astype(bool) & ~cv2.dilate(vo, np.ones((k0, k0), np.uint8)).astype(bool)
    if ms.sum() < 2: return dict(gilt=False, art="unbelegt", grund=f"Streifen schmaler als 2 Sweep-Zellen ({c:.2f} m) - Tiefe nicht messbar")
    g_s = float(gut[ms].mean()); g_r = float(gut[r].mean()) if r.any() else 0.0
    if g_s < min_gut or g_r < min_gut: return dict(gilt=False, art="unbelegt", gut=round(g_s, 2), grund=f"Tiefe nicht belegt (Sweep gut {g_s:.0%} im Streifen, {g_r:.0%} im Ring)")
    wand = float(np.median(w[r & gut])); t = wand - float(np.median(w[ms & gut]))
    if t >= LOCH_TIEFE_MIN: return dict(gilt=True, art="loch", tiefe=round(t, 3), gut=round(g_s, 2), grund=f"Streifen {t:.2f} m hinter der Wand")
    if abs(t) <= WAND_TOL: return dict(gilt=False, art="malkante", tiefe=round(t, 3), gut=round(g_s, 2), grund=f"MALKANTE: Streifen in der Wandebene ({t:+.2f} m) - Farb-/Fugenkante, kein Loch")
    return dict(gilt=False, art="unbelegt", tiefe=round(t, 3), gut=round(g_s, 2), grund=f"Tiefe {t:+.2f} m weder Wand noch Loch (< {LOCH_TIEFE_MIN})")


def gewaende_bauart_messen(npz, umriss, loch, ring=RING, min_gut=0.3, min_zellen=6):
    """BAUART DER RAHMUNG AUS DER MESSUNG (29.11.2026, Nutzer zur Sandstein-Rahmung: 'das, was Sweet-Spot-maessig den Realismus erhoeht' -> die Messung entscheidet):
    Ebenen-Sweep (Mehrfoto-Tiefe je Zelle) im Gewaende-Umriss ohne Loch gegen den Wandring (wie sweep_werte). d = Median Gewaende - Median Wand.
    d >= GEWAENDE_VOR_MIN -> 'erhaben' (Staerke d); |d| < GEWAENDE_VOR_MIN -> 'buendig' (Malkante); zu wenig gute Zellen, Interquartilsabstand > GEWAENDE_STREU_MAX
    oder d < -GEWAENDE_VOR_MIN (Rahmung hinter dem Putz?) -> 'unbelegt' (Bau: buendig + Vermerk). -> dict(bauart, tiefe, zellen, streuung, gut, grund)."""
    import cv2
    if npz is None or not umriss or len(umriss) < 3: return dict(bauart="unbelegt", grund="kein Ebenen-Sweep / kein Gewaende-Umriss")
    w, gut = npz["w"], npz["gut"].astype(bool); c = float(npz["zelle"]); u0, z1 = float(npz["u0"]), float(npz["z1"]); H, W = w.shape
    a_ = lambda u, z: (int(round((u - u0) / c)), int(round((z1 - z) / c)))
    li = np.zeros((H, W), np.uint8); cv2.rectangle(li, a_(loch["u0"], loch["z1"]), a_(loch["u1"], loch["z0"]), 1, -1)
    voll = li.copy(); P = np.array([[(u - u0) / c, (z1 - z) / c] for u, z in umriss]).round().astype(np.int32); cv2.fillPoly(voll, [P], 1)
    g = cv2.erode(voll, np.ones((3, 3), np.uint8)).astype(bool) & ~cv2.dilate(li, np.ones((3, 3), np.uint8)).astype(bool)     # Randzellen weg (Kantenmischung)
    k1, k0 = 2 * int(round(ring[1] / c)) + 1, 2 * int(round(ring[0] / c)) + 1
    r = cv2.dilate(voll, np.ones((k1, k1), np.uint8)).astype(bool) & ~cv2.dilate(voll, np.ones((k0, k0), np.uint8)).astype(bool)
    ng = int((g & gut).sum()); gg = float(gut[g].mean()) if g.any() else 0.0; gr = float(gut[r].mean()) if r.any() else 0.0
    if ng < min_zellen or gg < min_gut or gr < min_gut:
        return dict(bauart="unbelegt", zellen=ng, gut=round(gg, 2), grund=f"Tiefe nicht belegt ({ng} gute Zellen im Gewaende, gut {gg:.0%}/{gr:.0%})")
    wg = w[g & gut]; wand = float(np.median(w[r & gut])); d = float(np.median(wg)) - wand; iqr = float(np.percentile(wg, 75) - np.percentile(wg, 25))
    uq = np.unique(np.round(w[(g | r) & gut], 4)); df_ = np.diff(uq); schritt = float(df_[df_ > 1e-4].min()) if (df_ > 1e-4).any() else 0.0
    vm = max(GEWAENDE_VOR_MIN, 0.5 * schritt)                                   # Sweep in Tiefenschritten (Schwabentor 0,05 m): darunter nicht unterscheidbar
    out = dict(tiefe=round(d, 3), zellen=ng, streuung=round(iqr, 3), gut=round(gg, 2), sweep_schritt=round(schritt, 3), schwelle=round(vm, 3))
    if iqr > GEWAENDE_STREU_MAX: return dict(out, bauart="unbelegt", grund=f"Tiefe nicht belegt (uneinig: Interquartil {iqr:.2f} m)")
    if d >= vm: return dict(out, bauart="erhaben", grund=f"Rahmung {d:.2f} m vor dem Putz")
    if d > -vm: return dict(out, bauart="buendig", grund=f"Rahmung in der Wandebene ({d:+.2f} m, Sweep-Schritt {schritt:.2f}) - Malkante")
    return dict(out, bauart="unbelegt", grund=f"Tiefe nicht belegt (Rahmung {d:+.2f} m hinter dem Putz?)")


FUGE_MIN_LAENGE = 0.15     # m: kuerzeste Fuge (Stossfuge eines 0,25-m-Quaders abzueglich Rand)
FUGE_WINKEL = 10.0         # Grad: Fugen nur waagrecht/senkrecht (Quaderverband), Abweichung hoechstens so viel


def fuge_beleg(kams, F, seg, bilder=None, du=0.005, quer=0.10, max_fotos=12):
    """MEHRFOTO-BELEG EINER FUGE (29.11.2026, Malkanten der Quaderteilung): seg = (u0, z0, u1, z1) waagrecht oder senkrecht in der Wandebene. Je frontalem Foto
    (SEITE_COS, Streifen ganz im Bild) Streifen quer zur Fuge (+-quer) auf w = versatz, Profil = Median des Gradientenbetrags quer zur Fuge; Fuge belegt, wenn das
    ein lokales Maximum (>= KANTE_PZT-Perzentil) auf +-SEITE_TOL an der Fugenlage liegt. -> (belegt, geprueft, lage_median)."""
    import cv2, flaeche_ortho as FO
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); vs = float((F.get("messflaeche") or {}).get("versatz", 0.0) or 0.0)
    ua, za, ub, zb = seg; waag = abs(zb - za) < abs(ub - ua)
    lage = 0.5 * (za + zb) if waag else 0.5 * (ua + ub)
    ts = lage + np.arange(-quer, quer + 1e-9, du); entl = np.linspace(min(ua, ub), max(ua, ub), 12) if waag else np.linspace(min(za, zb), max(za, zb), 12)
    TT, QQ = np.meshgrid(ts, entl); uu, zz = (QQ, TT) if waag else (TT, QQ)
    X = np.c_[o[0] + uu.ravel() * d[0] + vs * n[0], o[1] + uu.ravel() * d[1] + vs * n[1], zz.ravel()]
    kand = []
    for nr, (c, pf) in kams.items():
        px, zc, C = FO.projektion(X, c)
        if not (zc > 0.5).all(): continue
        v = C - X.mean(0); cosw = float(v[:2] @ n) / max(np.linalg.norm(v), 1e-9)
        if cosw < SEITE_COS: continue
        if px[:, 0].min() < 1 or px[:, 1].min() < 1 or px[:, 0].max() > c["cx"] * 2 - 2 or px[:, 1].max() > c["cy"] * 2 - 2: continue
        kand.append((cosw * c["f_px"] / max(np.linalg.norm(v), 1e-9), c, pf, px))
    kand.sort(key=lambda k_: -k_[0]); bel = 0; ger = 0; lagen = []
    for _g, c, pf, px in kand[:max_fotos]:
        im = (bilder or {}).get(pf)
        if im is None:
            im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
            if im is None: continue
            if bilder is not None: bilder[pf] = im
        sk = im.shape[1] / (c["cx"] * 2); mx = (px[:, 0] * sk).reshape(TT.shape).astype(np.float32); my = (px[:, 1] * sk).reshape(TT.shape).astype(np.float32)
        S = cv2.GaussianBlur(cv2.remap(im, mx, my, cv2.INTER_LINEAR).astype(np.float32), (0, 0), 1.0)
        gq = np.abs(cv2.Sobel(S, cv2.CV_32F, 1, 0, ksize=3)); prof = np.median(gq, axis=0); prof[:2] = prof[-2:] = 0.0; ger += 1
        thr = max(float(np.percentile(gq, KANTE_PZT)), 1e-6)
        lok = np.nonzero((prof[1:-1] >= prof[:-2]) & (prof[1:-1] >= prof[2:]) & (prof[1:-1] >= thr))[0] + 1
        nah = lok[np.abs(ts[lok] - lage) <= SEITE_TOL] if len(lok) else lok         # eine deutliche Kante an der Fugenlage (Nachbarfugen duerfen staerker sein)
        if len(nah): j = nah[np.argmax(prof[nah])]; bel += 1; lagen.append(float(ts[j]))
    return bel, ger, (round(float(np.median(lagen)), 3) if lagen else None)


def fugen_messen(e, bgr, R, kams, F, bilder=None, rille=None):
    """QUADERTEILUNG ALS MALKANTEN (29.11.2026, Nutzer: Realismus; Koordinator Runde 4: 'einzelne Steine wie im Foto, keine glatte Platte, kein Musterteil'):
    Kandidaten = waagrechte/senkrechte Liniensegmente (Canny + HoughLinesP) im feinen Wandbild INNERHALB des Gewaende-Umrisses (ohne Loch, ohne Randstreifen
    einer Rillenbreite); jede gilt nur, wenn >= SEITE_MIN_FOTOS frontale Fotos sie auf der Wandebene deckungsgleich zeigen (fuge_beleg) und >= 2/3 der geprueften.
    Breite im Druck = Druckmindestmass; zwei parallele Fugen naeher als 2 Rillenbreiten -> die schwaecher belegte faellt weg (Vermerk). Schreibt
    e['gewaende']['malkanten'] = [dict(art='malkante', p0, p1, fotos, geprueft, quelle)] und e['gewaende']['malkanten_vermerk']. -> Zusatztext."""
    import cv2
    G = e.get("gewaende") or {}; um = G.get("umriss")
    if not um or len(um) < 3 or bgr is None: return ""
    r_ = float(rille or druck_min()); c = R.c
    uu = [p[0] for p in um]; zz = [p[1] for p in um]
    i0, i1, j0, j1 = R.fenster(min(uu), max(uu), min(zz), max(zz))
    if i1 - i0 < 5 or j1 - j0 < 5: return ""
    crop = cv2.cvtColor(np.ascontiguousarray(bgr[i0:i1, j0:j1]), cv2.COLOR_BGR2GRAY)
    m = np.zeros(crop.shape, np.uint8)
    P = np.array([[(u - R.u0) / c - j0, (R.z1 - z) / c - i0] for u, z in um]).round().astype(np.int32); cv2.fillPoly(m, [P], 1)
    L = e.get("loch") or e; lp = [[(L["u0"] - R.u0) / c - j0, (R.z1 - L["z1"]) / c - i0], [(L["u1"] - R.u0) / c - j0, (R.z1 - L["z0"]) / c - i0]]
    cv2.rectangle(m, tuple(int(round(x)) for x in lp[0]), tuple(int(round(x)) for x in lp[1]), 0, -1)
    rk = max(1, int(round(r_ / c))); m = cv2.erode(m, np.ones((2 * rk + 1, 2 * rk + 1), np.uint8))
    if m.sum() < 20: return ""
    gm_ = np.hypot(cv2.Sobel(crop, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(crop, cv2.CV_32F, 0, 1, ksize=3))[m > 0]      # Canny-Schwellen daten-relativ (Gradient im Gewaende)
    lo_, hi_ = float(np.percentile(gm_, 70)), float(np.percentile(gm_, KANTE_PZT)); kanten = cv2.Canny(crop, max(1, int(lo_ / 4)), max(2, int(hi_ / 4))) * m
    seg = cv2.HoughLinesP(kanten, 1, np.pi / 180, threshold=max(8, int(0.5 * FUGE_MIN_LAENGE / c)), minLineLength=int(FUGE_MIN_LAENGE / c), maxLineGap=max(2, int(0.03 / c)))
    kand = []
    for x0, y0, x1, y1 in (seg.reshape(-1, 4) if seg is not None else []):
        w_ = math.degrees(math.atan2(abs(y1 - y0), abs(x1 - x0)))
        if not (w_ <= FUGE_WINKEL or w_ >= 90 - FUGE_WINKEL): continue
        ua, ub = R.u0 + (j0 + x0) * c, R.u0 + (j0 + x1) * c; za, zb = R.z1 - (i0 + y0) * c, R.z1 - (i0 + y1) * c
        if w_ <= FUGE_WINKEL: zm = 0.5 * (za + zb); kand.append((ua, zm, ub, zm))           # waagrecht begradigt
        else: um_ = 0.5 * (ua + ub); kand.append((um_, za, um_, zb))
    # gleiche Linien (Hough liefert Duplikate) zusammenfassen
    zus = []
    for k_ in kand:
        w_ = abs(k_[3] - k_[1]) < abs(k_[2] - k_[0]); lg = k_[1] if w_ else k_[0]
        for z_ in zus:
            if z_["waag"] == w_ and abs(z_["lage"] - lg) <= SEITE_TOL and (min(k_[0], k_[2]) <= z_["b"] + 0.05 if w_ else min(k_[1], k_[3]) <= z_["b"] + 0.05) and \
               (max(k_[0], k_[2]) >= z_["a"] - 0.05 if w_ else max(k_[1], k_[3]) >= z_["a"] - 0.05):
                a_, b_ = (min(k_[0], k_[2]), max(k_[0], k_[2])) if w_ else (min(k_[1], k_[3]), max(k_[1], k_[3])); z_["a"] = min(z_["a"], a_); z_["b"] = max(z_["b"], b_); break
        else:
            a_, b_ = (min(k_[0], k_[2]), max(k_[0], k_[2])) if w_ else (min(k_[1], k_[3]), max(k_[1], k_[3])); zus.append(dict(waag=w_, lage=lg, a=a_, b=b_))
    gut = []; verworfen = 0
    for z_ in zus:
        sg = (z_["a"], z_["lage"], z_["b"], z_["lage"]) if z_["waag"] else (z_["lage"], z_["a"], z_["lage"], z_["b"])
        b_, g_, lg_ = fuge_beleg(kams, F, sg, bilder) if kams else (0, 0, None)
        if b_ >= SEITE_MIN_FOTOS and b_ >= LAIBUNG_EINIG_ANTEIL * g_ - 1e-9:
            if lg_ is not None: z_["lage"] = lg_
            gut.append(dict(z_, fotos=b_, geprueft=g_))
        else: verworfen += 1
    gut.sort(key=lambda x: -(x["fotos"] / max(x["geprueft"], 1))); bleib = []; duenn = 0
    for x in gut:
        if any(y["waag"] == x["waag"] and abs(y["lage"] - x["lage"]) < 2 * r_ and min(y["b"], x["b"]) > max(y["a"], x["a"]) for y in bleib): duenn += 1; continue
        bleib.append(x)
    G["malkanten"] = [dict(art="malkante", p0=[round(x["a"], 3), round(x["lage"], 3)] if x["waag"] else [round(x["lage"], 3), round(x["a"], 3)],
                           p1=[round(x["b"], 3), round(x["lage"], 3)] if x["waag"] else [round(x["lage"], 3), round(x["b"], 3)], breite=round(r_, 3),
                           fotos=x["fotos"], geprueft=x["geprueft"], quelle="loch_gewaende.fugen_messen: Fuge im Wandbild, Mehrfoto-Beleg auf der Wandebene (fuge_beleg)") for x in bleib]
    G["malkanten_vermerk"] = f"{len(zus)} Kandidaten, {len(bleib)} belegt, {verworfen} ohne Mehrfoto-Beleg, {duenn} ausgeduennt (naeher als 2 x {r_:.2f} m)"
    return f", Malkanten {len(bleib)} ({G['malkanten_vermerk']})"


FUGEN_JE_FOTO = True        # 29.11.2026 Runde 6: Quaderfugen je Einzelfoto + Gruppierung (False = Wandbild-Kandidaten fugen_messen, Stand vorher)
FUGEN_RADIAL = True         # 29.11.2026 Runde 7: Keilsteinfugen als Strahlen um den Bogenmittelpunkt (False = Sturzband waagrecht/senkrecht, Stand Runde 6)
FUGE_SATT_MAX = 0.2         # Anteil ueberbelichteter Punkte (>= 250) im Fugenbereich, ab dem ein Foto die Stelle nicht sieht (weder Beleg noch Nenner)
FUGE_STOER_MAX = 0.2       # Anteil des Fugenbereichs unter der Stoermaske, ab dem ein Foto die Stelle nicht frei sieht (zaehlt weder als Beleg noch im Nenner)
FUGE_LINK_PX = 1.0         # Cluster-Verkettung der Einzelfoto-Fugenlagen: 1 Fotopixel (Median der Fotos, m/px) - Reprojektionsstreuung f01 sigma 2,5 cm bei 2-3 cm/px
# 29.11.2026 Runde 9 (Koordinator: 'Steinzahl, Fugenlagen ... als Punkte aus GUTEN Fotos: scharf, frontal/nah, laut Stoermaske frei, mindestens 3 Fotos, Mehrheit/MAD'):
# Diagnose r9 (diag_fugen.json, unteres f03 links): die Lagerfuge liegt in 11 von 15 nahen Fotos bei 11,45-11,52 (Streuung der Reprojektion 2-3 cm), die Verkettung
# mit 1 px (0,8 cm) zerreisst die Gruppe an Luecken von 1 cm, und die fernen Fotos (2-6 cm/px: Fuge unter einem Pixel) zaehlen im Nenner mit.
# Freie Suche mit 'Mehrheit der guten Fotos' (> 1/2, Fenster 2,5 px) VERWORFEN: im synthetischen Test L/M bestehen Texturlinien mit 3/5 Fotos (Fuge 2,35 ueber dem
# Loch, Strahlen -135/-61 Grad) - die Zahl der Fotos trennt Fuge und Textur dort nicht (echte Fugen f01 6/10). Darum: freie Suche streng wie bisher (alle Fotos,
# >= 2/3), und die STUFEN DES GEWAENDE-UMRISSES (Ohrensteine: jede waagrechte Umrisskante endet an einer Lagerfuge, Umriss aus den Fotokanten) sind Kandidaten,
# die mit der Mehrheit der GUTEN Fotos bestaetigt werden (Lage = Median ihrer Spitzen, Streuung 1,4826 x MAD).
FUGEN_GUTE_FOTOS = True     # False = Stand Runde 8 (keine Umriss-Stufen-Kandidaten)
FUGE_GUT_MPP = 0.015        # m je Fotopixel hoechstens: nur NAHE Fotos zaehlen fuer die Bestaetigung (Beleg UND Nenner); eine 1-2-cm-Fuge ist darueber kein ganzer Pixel
FUGE_TOL_PX = 2.5          # Fenster +- um die Fugenlage, in dem ein Foto zustimmt, in Fotopixeln (Median m/px der guten Fotos): f01 (1,1 cm/px) 2,8 cm ~ Reprojektionsstreuung sigma 2,5 cm (Runde 6)
STUFE_LAGE_TOL = 0.02      # m: die Fuge darf so weit neben der Umriss-Stufe liegen (Umriss aus dem 1-cm-Wandbild, Kontur geglaettet)
FUGE_MEHRHEIT = 0.5         # Anteil der guten Fotos, der zustimmen muss (Mehrheit: > Haelfte), zusaetzlich >= SEITE_MIN_FOTOS


_KAM_C = {}                                                                       # Foto -> (Kameradict, Kamerazentrum); gueltig nur fuer genau dieses Dict-Objekt


def cv2_Rodrigues(r):
    import cv2
    return cv2.Rodrigues(r)[0]


def _fotos_frontal(kams, F, X, max_fotos=None):
    """Fotos, die die Punkte X der Wandebene frontal genug (SEITE_COS) und ganz im Bild sehen -> [(nr, c, pf, px, m_je_px)]."""
    import flaeche_ortho as FO
    n = np.asarray(F["n"], float); out = []; xm = X.mean(0)
    for nr, (c, pf) in kams.items():
        # 05.12.2026 LZ1 (bauplan_loch_gewaende: 45 807 Projektionen je 55 us): erst die billige Blickwinkelpruefung mit dem (gemerkten) Kamerazentrum, projiziert wird nur,
        # was sie besteht - dieselben UND-verknuepften Bedingungen wie vorher, nur in anderer Reihenfolge (gleiche Ausgabe)
        e_ = _KAM_C.get(nr)
        if e_ is None or e_[0] is not c: e_ = _KAM_C[nr] = (c, -cv2_Rodrigues(np.asarray(c["rvec"], float)).T @ np.asarray(c["t"], float) - np.asarray(c.get("rahmen_verschiebung", [0, 0, 0]), float))
        C = e_[1]
        v = C - xm; cosw = float(v[:2] @ n) / max(np.linalg.norm(v), 1e-9)
        if cosw < SEITE_COS: continue
        px, zc, C = FO.projektion(X, c)
        if not (zc > 0.5).all(): continue
        if px[:, 0].min() < 1 or px[:, 1].min() < 1 or px[:, 0].max() > c["cx"] * 2 - 2 or px[:, 1].max() > c["cy"] * 2 - 2: continue
        out.append((nr, c, pf, px, float(np.linalg.norm(v)) / c["f_px"]))
    return out[:max_fotos] if max_fotos else out


def fugen_je_foto(kams, F, bereich, waag=True, bilder=None, du=0.005, stoer=None, polar=None, diag=None):
    """FUGEN JE EINZELFOTO (29.11.2026 Runde 6). Gut-gegen-Schlecht f01 linkes Gewaende (36 frontale Fotos ohne Bewuchs): die Lagerfugen z 23,72 / 24,13 / 24,47
    liegen in 27 / 22 / 8 Einzelfotos, Reprojektionsstreuung sigma 2,5 cm, Spanne 9 cm (Versatz je Foto gleichsinnig an beiden Fugen = Kameralage); das Wandbild
    verschmiert NICHT (Halbwertsbreite 4-5 cm wie im Einzelfoto, Spitzen 23,70 / 24,08 / 24,44 vorhanden). Ursache des alten Fehlschlags: Canny/Hough im Wandbild
    liefert kurze, um 4-10 cm versetzte Bruchstuecke (24,04 / 24,21 / 23,81 statt 24,08 / 23,70) und der Beleg +-SEITE_TOL am Kandidaten ist enger als die Streuung.
    bereich = (u0, u1, z0, z1) der Wandebene; waag = Lagerfugen (Profil ueber z), sonst Stossfugen (Profil ueber u). Je Foto (frontal, ganz im Bild, Stoermaske
    hoechstens FUGE_STOER_MAX des Bereichs) Ortho auf w = versatz, Profil = Median des Gradientenbetrags quer zur Fuge, Spitzen >= KANTE_PZT-Perzentil. Die Spitzen
    aller Fotos werden mit Verkettungsabstand FUGE_LINK_PX x (Median m/px der Fotos) gruppiert; eine Fuge gilt mit >= SEITE_MIN_FOTOS Fotos und >= LAIBUNG_EINIG_ANTEIL
    der Fotos, die den Bereich frei sehen. stoer(nr, W, H) -> bool-Maske (True = Stoerer) oder None. -> dict(fugen=[dict(lage, fotos, geprueft, streuung)], ...).
    Runde 7: Foto mit mehr als FUGE_SATT_MAX ueberbelichteten Punkten (Grauwert >= 250) sieht die Stelle nicht (f01 links: 3 Gegenfotos 114720/721/729 Median 249-251).
    polar = (cu, cz, Rm): Keilsteinfugen im Bogenfaecher - bereich = (r0, r1, s0, s1) mit Radius r um den Bogenmittelpunkt und Bogenlaenge s = Winkel x Rm (Winkel
    von der Senkrechten, positiv nach +u); Lage der Fuge = s."""
    import cv2
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); vs = float((F.get("messflaeche") or {}).get("versatz", 0.0) or 0.0)
    u0, u1, z0, z1 = bereich
    qa, qb, la, lb = (u0, u1, z0, z1) if waag else (z0, z1, u0, u1)               # q = entlang der Fuge, l = quer (Lage); polar: waag = Strahlen (l = Bogenlaenge), sonst Ringe (l = Radius)
    ls = np.arange(la, lb, du); qs = np.linspace(qa, qb, max(4, int((qb - qa) / 0.02)))
    if len(ls) < 8: return dict(fugen=[], geprueft=0, grund="Bereich zu schmal")
    LL, QQ = np.meshgrid(ls, qs, indexing="ij"); uu, zz = (QQ, LL) if waag else (LL, QQ)
    if polar: cu, cz, Rm = polar; r__, s__ = (QQ, LL) if waag else (LL, QQ); uu, zz = cu + r__ * np.sin(s__ / Rm), cz + r__ * np.cos(s__ / Rm)
    X = np.c_[o[0] + uu.ravel() * d[0] + vs * n[0], o[1] + uu.ravel() * d[1] + vs * n[1], zz.ravel()]
    fo = _fotos_frontal(kams, F, X)
    sp = []; ger = 0; mpp = []; maskiert = 0; hell = 0; gute = []; sp_gut = []; mpp_gut = []
    if len(fo) > 1:                                                                   # 05.12.2026 LZ1: Fotos + Stoermasken dieses Bereichs vorab NEBENEINANDER laden (cv2.imread gibt die Sperre frei; vorher nacheinander, 4 s von 12 s)
        from concurrent.futures import ThreadPoolExecutor
        def _vor(t_):
            pf_ = t_[2]; im_ = (bilder or {}).get(pf_)
            if im_ is None:
                im_ = cv2.imread(pf_, cv2.IMREAD_GRAYSCALE)
                if im_ is None: return None
            if stoer: stoer(t_[0], im_.shape[1], im_.shape[0])
            return pf_, im_
        with ThreadPoolExecutor(min(8, len(fo))) as ex_:
            for r_ in ex_.map(_vor, fo):
                if r_ is not None and bilder is not None and r_[0] not in bilder: bilder[r_[0]] = r_[1]
    for nr, c, pf, px, m_ in fo:
        im = (bilder or {}).get(pf)
        if im is None:
            im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
            if im is None: continue
            if bilder is not None: bilder[pf] = im
        sk = im.shape[1] / (c["cx"] * 2); mx = (px[:, 0] * sk).reshape(LL.shape).astype(np.float32); my = (px[:, 1] * sk).reshape(LL.shape).astype(np.float32)
        sm = stoer(nr, im.shape[1], im.shape[0]) if stoer else None
        if sm is not None:
            xi = np.clip(mx.astype(int), 0, im.shape[1] - 1); yi = np.clip(my.astype(int), 0, im.shape[0] - 1)
            if float(sm[yi, xi].mean()) > FUGE_STOER_MAX: maskiert += 1; continue      # Stelle nicht frei sichtbar: weder Beleg noch Nenner
        S0 = cv2.remap(im, mx, my, cv2.INTER_LINEAR)
        if float((S0 >= 250).mean()) > FUGE_SATT_MAX: hell += 1; continue                # ueberbelichtet: Stelle nicht sichtbar, weder Beleg noch Nenner
        S = cv2.GaussianBlur(S0.astype(np.float32), (0, 0), 1.0)
        g = np.abs(cv2.Sobel(S, cv2.CV_32F, 0, 1, ksize=3)); p = np.median(g, axis=1); p[:2] = p[-2:] = 0.0
        thr = max(float(np.percentile(g, KANTE_PZT)), 1e-6); ger += 1; mpp.append(m_)
        lok = np.nonzero((p[1:-1] >= p[:-2]) & (p[1:-1] >= p[2:]) & (p[1:-1] >= thr))[0] + 1
        sp += [(float(ls[k]), nr) for k in lok]
        if m_ <= FUGE_GUT_MPP: gute.append(nr); sp_gut += [(float(ls[k]), nr) for k in lok]; mpp_gut.append(m_)     # Runde 9: Spitzen der guten (nahen) Fotos
        if diag is not None:                                                     # Runde 9: Gutes-Foto-Merkmale je Foto (Schaerfe = Laplace-Varianz / Helligkeit^2 im Bereich)
            sch = float(cv2.Laplacian(S0.astype(np.float32), cv2.CV_32F).var()) / max(float(S0.mean()) ** 2, 1.0) * 1e3
            diag.append(dict(nr=nr, mpp=round(m_, 4), schaerfe=round(sch, 3), spitzen=[round(float(ls[k]), 3) for k in lok]))
    if not ger: return dict(fugen=[], geprueft=0, grund="kein Foto sieht den Bereich", maskiert=maskiert, ueberbelichtet=hell, gut=dict(spitzen=[], n=0, tol=None))
    gut_ = dict(spitzen=sp_gut, n=len(gute), tol=round(FUGE_TOL_PX * float(np.median(mpp_gut)), 4) if mpp_gut else None)
    link = FUGE_LINK_PX * float(np.median(mpp)); sp.sort(); gr = []
    for x in sp:
        if gr and x[0] - gr[-1][-1][0] <= link: gr[-1].append(x)
        else: gr.append([x])
    fugen = []; verw = 0
    for g_ in gr:
        nrs = {x[1] for x in g_}; lagen = [x[0] for x in g_]
        if len(nrs) >= SEITE_MIN_FOTOS and len(nrs) >= LAIBUNG_EINIG_ANTEIL * ger - 1e-9:
            fugen.append(dict(lage=round(float(np.median(lagen)), 3), fotos=len(nrs), geprueft=ger, streuung=round(float(np.std(lagen)), 3)))
        elif len(nrs) >= 2: verw += 1
    return dict(fugen=fugen, geprueft=ger, link=round(link, 3), verworfen=verw, maskiert=maskiert, ueberbelichtet=hell, gut=gut_)


def fugen_mehrheit(sp, ger, tol=None, anteil=None, min_fotos=None):
    """Runde 9: Fugenlagen aus Einzelfoto-Spitzen sp = [(lage, foto)] per MEHRHEIT: wiederholt das Fenster +-tol mit den meisten VERSCHIEDENEN Fotos nehmen
    (je Foto die Spitze naechst der Fenstermitte), gilt mit >= min_fotos und > anteil x ger (ger = gute Fotos, die die Stelle frei sehen); Lage = Median dieser
    Spitzen, MAD als Streuung; alle Spitzen bis 2 x tol um die Lage sind verbraucht. -> (fugen, verworfen)."""
    tol = 0.025 if tol is None else tol; anteil = FUGE_MEHRHEIT if anteil is None else anteil; mf = SEITE_MIN_FOTOS if min_fotos is None else min_fotos
    rest = sorted(sp); fugen = []; verw = 0
    while rest:
        L_ = np.array([x[0] for x in rest]); best = None
        for x0 in L_:
            im_ = np.abs(L_ - x0) <= tol; je = {}
            for k in np.nonzero(im_)[0]:
                l_, nr_ = rest[k]
                if nr_ not in je or abs(l_ - x0) < abs(je[nr_] - x0): je[nr_] = l_
            v_ = np.array(list(je.values())); key = (len(je), -float(np.median(np.abs(v_ - np.median(v_)))))
            if best is None or key > best[0]: best = (key, x0, v_, im_)
        (n_, _), x0, v_, im_ = best
        if n_ < 2: break
        m_ = float(np.median(v_))
        if n_ >= mf and n_ > anteil * ger:
            fugen.append(dict(lage=round(m_, 3), fotos=int(n_), geprueft=int(ger), streuung=round(float(np.median(np.abs(v_ - m_))) * 1.4826, 3)))
        else: verw += 1
        rest = [x for x in rest if abs(x[0] - m_) > 2 * tol]                    # verbraucht: Spitzen bis 2 x tol (eine breite Fuge hat je Foto 2-3 Spitzen; Fugen naeher als 2 Rillen werden ohnehin ausgeduennt)
    fugen.sort(key=lambda f: f["lage"])
    return fugen, verw


def _umriss_schnitt(um, lage, waag, ab, seite):
    """Strecke der Fuge (waagrecht z = lage bzw. senkrecht u = lage) innerhalb des Gewaende-Umrisses: Schnittpunkte mit dem Polygon, das Intervall, das an die
    Lochseite grenzt (links: groesstes Ende <= ab[1], rechts: kleinstes Anfang >= ab[0]), auf ab begrenzt; None, wenn kuerzer als FUGE_MIN_LAENGE/2."""
    P = np.asarray(um, float); q = P[:, 1] if waag else P[:, 0]; r = P[:, 0] if waag else P[:, 1]; xs = []
    for i in range(len(P)):
        j = (i + 1) % len(P)
        if (q[i] > lage) != (q[j] > lage): xs.append(r[i] + (lage - q[i]) / (q[j] - q[i]) * (r[j] - r[i]))
    xs = sorted(xs); iv = [(xs[k], xs[k + 1]) for k in range(0, len(xs) - 1, 2)]
    iv = [(max(x0, ab[0]), min(x1, ab[1])) for x0, x1 in iv if min(x1, ab[1]) - max(x0, ab[0]) > 0]
    if not iv: return None
    x0, x1 = max(iv, key=lambda t: t[1] - t[0]) if seite not in ("links", "rechts") else (iv[-1] if seite == "links" else iv[0])
    return (round(float(x0), 3), round(float(x1), 3)) if x1 - x0 >= FUGE_MIN_LAENGE / 2 else None


def bogen_kreis(b, u0, u1):
    """Mittelpunkt/Radius des gemessenen Bogens (Formfamilie wie bauteile.bogen_querschnitt): 'rund' Halbkreis ueber dem Kaempfer, 'stich' Kreissegment mit
    Pfeil scheitel - kaempfer. -> (cu, cz, R, halbwinkel) oder None (gerade, spitz, korb: kein einzelner Mittelpunkt)."""
    b = b or {}; f = b.get("form", "gerade"); a = (u1 - u0) / 2; m = (u0 + u1) / 2
    if f == "rund": return (m, float(b["kaempfer"]), a, math.pi / 2)
    if f == "stich":
        h = float(b["scheitel"]) - float(b["kaempfer"])
        if h <= 1e-3 or h > a: return None
        R = (a * a + h * h) / (2 * h); return (m, float(b["scheitel"]) - R, R, math.asin(min(a / R, 1.0)))
    return None


def _im_polygon(P, x, y):
    """Punkte (x, y) im Polygon P (Strahl-Paritaet)."""
    P = np.asarray(P, float); x = np.asarray(x, float); y = np.asarray(y, float); inn = np.zeros(x.shape, bool)
    for i in range(len(P)):
        (x0, y0), (x1, y1) = P[i], P[(i + 1) % len(P)]
        k = (y0 > y) != (y1 > y)
        xs = x0 + (y - y0) / np.where(y1 == y0, 1e-12, y1 - y0) * (x1 - x0); inn ^= k & (x < xs)
    return inn


def _ohne_randkanten(kanten, lage, waag, ab, abstand):
    """Fuge (waagrecht z = lage bzw. senkrecht u = lage, Strecke ab) ohne die Stuecke, die naeher als 'abstand' parallel an einer Umriss- oder Lochkante liegen:
    dort ist die Fotokante der Stein-Putz- bzw. Lochrand (schon Umriss/Loch), keine Fuge. Rest < FUGE_MIN_LAENGE/2 -> None, sonst das laengste Reststueck."""
    frei = [tuple(ab)]
    for (x0, y0), (x1, y1) in kanten:
        q0, q1, r0, r1 = (y0, y1, x0, x1) if waag else (x0, x1, y0, y1)        # q = quer (Lage), r = entlang
        if abs(q1 - q0) > 0.3 * abs(r1 - r0) or abs(0.5 * (q0 + q1) - lage) >= abstand: continue   # nicht parallel oder zu weit
        c0, c1 = min(r0, r1), max(r0, r1); neu = []
        for f0, f1 in frei:
            if c1 <= f0 or c0 >= f1: neu.append((f0, f1)); continue
            if c0 > f0: neu.append((f0, c0))
            if c1 < f1: neu.append((c1, f1))
        frei = neu
    frei = [t for t in frei if t[1] - t[0] >= FUGE_MIN_LAENGE / 2]
    return tuple(round(float(x), 3) for x in max(frei, key=lambda t: t[1] - t[0])) if frei else None


def umriss_stufen(um, L, seite, z0, z1, min_laenge=0.03, max_neigung=0.025):
    """Runde 9: waagrechte Kanten des Gewaende-Umrisses (Stufen der Ohrensteine) neben dem Loch (links: ganz links von L.u0, rechts: rechts von L.u1) mit
    z in (z0, z1) -> Kandidaten-Lagen der Lagerfugen (eine Stufe des Umrisses liegt in einer Lagerfuge). Umriss = Fotokanten (Wandbild loch_gewaende)."""
    P = [tuple(map(float, p)) for p in um or []]; out = []
    for i in range(len(P)):
        (u0_, z0_), (u1_, z1_) = P[i], P[(i + 1) % len(P)]
        if abs(u1_ - u0_) < min_laenge or abs(z1_ - z0_) > max_neigung: continue
        if seite == "links" and max(u0_, u1_) >= L["u0"]: continue
        if seite == "rechts" and min(u0_, u1_) <= L["u1"]: continue
        zm = 0.5 * (z0_ + z1_)
        if z0 < zm < z1 and not any(abs(zm - c) < 0.02 for c in out): out.append(zm)
    return sorted(out)


def stufen_bestaetigen(kandidaten, gut, schon, abstand):
    """Runde 9: Kandidat c gilt als Lagerfuge, wenn >= SEITE_MIN_FOTOS gute Fotos UND mehr als FUGE_MEHRHEIT der guten Fotos eine Spitze in +- gut['tol'] um c
    haben (je Foto die naechste); Lage = Median dieser Spitzen. Kandidaten naeher als 'abstand' an einer schon belegten Fuge entfallen. -> [dict(lage, fotos, ...)]"""
    sp = gut.get("spitzen") or []; n = int(gut.get("n") or 0); tol = gut.get("tol"); out = []
    if not sp or not n or not tol: return out
    for c in kandidaten:
        if any(abs(c - x) < abstand for x in schon): continue
        best = {}
        for x0 in [l_ for l_, _ in sp if abs(l_ - c) <= tol + STUFE_LAGE_TOL]:      # Fugenlage nahe der Stufe (Umriss-Lage +- STUFE_LAGE_TOL), Fenster +- tol
            je = {}
            for l_, nr_ in sp:
                if abs(l_ - x0) <= tol and (nr_ not in je or abs(l_ - x0) < abs(je[nr_] - x0)): je[nr_] = l_
            if len(je) > len(best): best = je
        je = best
        if any(abs(float(np.median(list(je.values()))) - x) < abstand for x in schon) if je else False: continue
        if len(je) >= SEITE_MIN_FOTOS and len(je) > FUGE_MEHRHEIT * n:
            v_ = np.array(list(je.values())); m_ = float(np.median(v_))
            out.append(dict(lage=round(m_, 3), fotos=len(je), geprueft=n, streuung=round(float(np.median(np.abs(v_ - m_))) * 1.4826, 3), kandidat=round(c, 3)))
    return out


def fugen_aus_fotos(e, kams, F, bilder=None, rille=None, stoer=None):
    """QUADERFUGEN JE EINZELFOTO (Runde 6, ersetzt die Wandbild-Kandidaten von fugen_messen): Lager- UND Stossfugen in den vier Gewaendebaendern
    (links/rechts in Lochhoehe, Sturz/Sohlbank in Lochbreite) ueber fugen_je_foto; Malkanten wie fugen_messen (Ausduennen < 2 Rillen, e['gewaende']['malkanten'])."""
    G = e.get("gewaende") or {}; um = G.get("umriss"); L = e.get("loch") or e
    if not um or len(um) < 3: return ""
    r_ = float(rille or druck_min()); U = [p[0] for p in um]; Z = [p[1] for p in um]; rand = r_
    # Runde 9 verworfen: Seitenspalten ueber die ganze Umrisshoehe (Sturz-/Sohlbankfuge) - im Test L Textur-Fuge 2,35 aus 3/5 Fotos ueber dem Loch, im Bogen (M)
    # schneiden die Keilsteinfugen die Spalte; Seitenspalten bleiben in Lochhoehe
    zs0, zs1 = L["z0"] + rand, L["z1"] - rand
    bereiche = [("links", (min(U) + rand, L["u0"] - rand, zs0, zs1)),
                ("rechts", (L["u1"] + rand, max(U) - rand, zs0, zs1)),
                ("oben", (L["u0"] - rand, L["u1"] + rand, L["z1"] + rand, max(Z) - rand)),
                ("unten", (L["u0"] - rand, L["u1"] + rand, min(Z) + rand, L["z0"] - rand))]
    mk = []; bericht = {}
    P_ = [tuple(map(float, p)) for p in um]; kanten = [(P_[i], P_[(i + 1) % len(P_)]) for i in range(len(P_))]
    v_ = 2 * r_                                                              # Lochkanten um 2 Rillen verlaengert: Ecke/Laibungsschatten setzt sich ins Band fort
    kanten += [((L["u0"] - v_, L["z0"]), (L["u1"] + v_, L["z0"])), ((L["u1"], L["z0"] - v_), (L["u1"], L["z1"] + v_)),
               ((L["u1"] + v_, L["z1"]), (L["u0"] - v_, L["z1"])), ((L["u0"], L["z1"] + v_), (L["u0"], L["z0"] - v_))]
    verdeckt = []; gut_band = {}
    def suche(key, ber, waag, seite):
        a0, a1, b0, b1 = ber; la, qa = (b1 - b0, a1 - a0) if waag else (a1 - a0, b1 - b0)      # quer (Lage) / entlang der Fuge
        if la < 0.05 or qa < FUGE_MIN_LAENGE / 2: bericht[key] = "zu klein"; return []
        r = fugen_je_foto(kams, F, ber, waag, bilder, stoer=stoer); bericht[key] = {k: v for k, v in r.items() if k not in ("fugen", "gut")} | dict(n=len(r["fugen"]))
        gut_band[key] = r.get("gut") or {}
        return fugen_strecken(r["fugen"], ber, waag, seite)
    def fugen_strecken(fugen, ber, waag, seite):
        a0, a1, b0, b1 = ber; out = []
        for f in fugen:
            ab = _umriss_schnitt(um, f["lage"], waag, (a0, a1) if waag else (b0, b1), seite)
            if ab is None: continue                                             # Fuge nur im Stein: am Umriss dieser Hoehe/Lage abgeschnitten
            ab = _ohne_randkanten(kanten, f["lage"], waag, ab, 2 * r_)
            if ab is None: verdeckt.append(round(f["lage"], 3)); continue        # liegt auf Umriss-/Lochkante: Stein-Putz- bzw. Lochrand, keine Fuge
            out.append(dict(waag=waag, lage=f["lage"], a=ab[0], b=ab[1], fotos=f["fotos"], geprueft=f["geprueft"], streuung=f["streuung"]))
        return out
    bg = e.get("bogen") if (e.get("bogen") or {}).get("form", "gerade") != "gerade" else L.get("bogen")
    kreis = bogen_kreis(bg, L["u0"], L["u1"]) if (FUGEN_RADIAL and bg) else None
    if kreis:                                                               # Runde 7: Keilsteinfugen = Strahlen um den Bogenmittelpunkt, statt Sturzband
        bereiche = [b for b in bereiche if b[0] != "oben"]; cu, cz, R0, th = kreis; Pu = np.asarray(um, float)
        wk = np.arctan2(Pu[:, 0] - cu, Pu[:, 1] - cz); rr = np.hypot(Pu[:, 0] - cu, Pu[:, 1] - cz)
        r0, r1 = R0 + rand, float(rr[np.abs(wk) <= th + 0.2].max(initial=R0)) - rand; Rm = 0.5 * (r0 + r1)
        if r1 - r0 >= FUGE_MIN_LAENGE / 2:
            # wie Stossfugen je Steinlage: erst die Ringfugen (Keilstein-Enden, Profil ueber den Radius), dann die Strahlen je Ring - ein Strahl, der nur ueber
            # die Keilsteine reicht, ginge im Profil-Median ueber den ganzen Faecher (bis in die Quader darueber) unter (f01: 0,99..1,76 m -> 24/32, 0,99..1,37 -> 29/36)
            rg = fugen_je_foto(kams, F, (r0, r1, -th * Rm, th * Rm), False, bilder, stoer=stoer, polar=(cu, cz, Rm))
            bericht["bogen_ringe"] = {k: v for k, v in rg.items() if k != "fugen"} | dict(lagen=[f["lage"] for f in rg["fugen"]])
            gr = [r0] + sorted(f["lage"] for f in rg["fugen"]) + [r1]
            for k in range(len(gr) - 1):
                ra_, rb_ = gr[k] + 0.02, gr[k + 1] - 0.02
                if rb_ - ra_ < FUGE_MIN_LAENGE / 2: continue
                Rk = 0.5 * (ra_ + rb_); r = fugen_je_foto(kams, F, (ra_, rb_, -th * Rk, th * Rk), True, bilder, stoer=stoer, polar=(cu, cz, Rk))
                bericht[f"bogen_radial{k}"] = {k_: v for k_, v in r.items() if k_ != "fugen"} | dict(n=len(r["fugen"]), form=bg.get("form"), R=round(R0, 3))
                for f in r["fugen"]:
                    w = f["lage"] / Rk; rs = np.arange(ra_, rb_ + 1e-9, 0.01); inn = _im_polygon(um, cu + rs * math.sin(w), cz + rs * math.cos(w))
                    if not inn.any(): continue
                    k1 = int(np.argmin(inn)) if not inn.all() else len(rs)            # erster Austritt aus dem Umriss
                    if k1 == 0 or rs[k1 - 1] - ra_ < FUGE_MIN_LAENGE / 2: verdeckt.append(round(f["lage"], 3)); continue
                    ra, rb = ra_, float(rs[k1 - 1])
                    mk.append(dict(waag="radial", lage=round(w * Rm, 3), a=ra, b=rb, fotos=f["fotos"], geprueft=f["geprueft"], streuung=f["streuung"],
                                   p0=[round(cu + ra * math.sin(w), 3), round(cz + ra * math.cos(w), 3)], p1=[round(cu + rb * math.sin(w), 3), round(cz + rb * math.cos(w), 3)]))
        else: bericht["bogen_radial"] = "Faecher zu schmal"
    for nm, (a0, a1, b0, b1) in bereiche:
        # zuerst die durchgehenden Fugen des Bandes (Seiten: Lagerfugen, Sturz/Sohlbank: Stossfugen), dann je Steinlage dazwischen die kurzen quer dazu
        # (eine Stossfuge reicht nur ueber EINE Steinlage: im Profil-Median des ganzen Bandes ginge sie unter)
        seitl = nm in ("links", "rechts"); prim = suche(nm + ("_lager" if seitl else "_stoss"), (a0, a1, b0, b1), seitl, nm if seitl else "laengste"); mk += prim
        if FUGEN_GUTE_FOTOS and seitl:                                          # Runde 9: Umriss-Stufen als Kandidaten, Bestaetigung durch die Mehrheit der guten Fotos
            st_ = umriss_stufen(um, L, nm, b0, b1); g_ = gut_band.get(nm + "_lager") or {}
            kb_ = [x for x in stufen_bestaetigen(st_, g_, [p_["lage"] for p_ in prim], 2 * r_)]
            bericht[nm + "_stufen"] = dict(kandidaten=[round(c, 3) for c in st_], gute=g_.get("n"), tol=g_.get("tol"), bestaetigt=[(f["lage"], f["fotos"]) for f in kb_])
            neu_ = fugen_strecken(kb_, (a0, a1, b0, b1), True, nm)
            for x in neu_: x["quelle_zusatz"] = "Umriss-Stufe, Mehrheit guter Fotos"
            prim = prim + neu_; mk += neu_
        lo, hi = (b0, b1) if seitl else (a0, a1); gr = [lo] + sorted(x["lage"] for x in prim) + [hi]
        for k in range(len(gr) - 1):
            s0, s1 = gr[k] + 0.02, gr[k + 1] - 0.02
            if s1 - s0 < FUGE_MIN_LAENGE / 2: continue
            mk += suche(f"{nm}_lage{k}", (a0, a1, s0, s1) if seitl else (s0, s1, b0, b1), not seitl, "laengste")
    mk.sort(key=lambda x: -x["fotos"] / max(x["geprueft"], 1)); bleib = []; duenn = 0
    for x in mk:
        if any(y["waag"] == x["waag"] and abs(y["lage"] - x["lage"]) < 2 * r_ and min(y["b"], x["b"]) > max(y["a"], x["a"]) for y in bleib): duenn += 1; continue
        bleib.append(x)
    for x in bleib:
        if "p0" not in x: x["p0"], x["p1"] = ([round(x["a"], 3), x["lage"]], [round(x["b"], 3), x["lage"]]) if x["waag"] else ([x["lage"], round(x["a"], 3)], [x["lage"], round(x["b"], 3)])
    G["malkanten"] = [dict(art="malkante", p0=x["p0"], p1=x["p1"], breite=round(r_, 3), fotos=x["fotos"], geprueft=x["geprueft"],
                           streuung=x["streuung"], quelle="loch_gewaende.fugen_aus_fotos: Fuge je Einzelfoto auf der Wandebene, ueber die Fotos gruppiert") for x in bleib]
    G["malkanten_vermerk"] = (f"{len(mk)} Fugen belegt, {len(bleib)} gebaut, {duenn} ausgeduennt (naeher als 2 x {r_:.2f} m), {len(verdeckt)} auf Umriss-/Lochkante "
                              f"{verdeckt}; Bereiche {bericht}")
    return f", Malkanten {len(bleib)} aus Einzelfotos ({len(mk)} belegt, {duenn} ausgeduennt)"


VERBUND_MESSEN = True       # 29.11.2026 Runde 9: Oeffnung im Nischen-Verbund (f00 Rundbogenfenster) aus Kantenlagen guter Fotos nachmessen (False = Stand vorher)
VERBUND_RAND = 0.25         # m: so weit um die bisherige Oeffnungsseite wird die Vorderkante gesucht
VERBUND_SEITEN = False      # Oeffnungsseiten aus den guten Fotos UEBERNEHMEN? Nein: diag_f00 (Ebene w 0) zeigt Kantenpaare -2,261/-2,201 und -1,641/-1,584 (Fenster 0)
                            # bzw. 1,897/1,959 und 2,512/2,564 (Fenster 1), auf der Nischenebene (w -0,10) nur -2,206 / -1,564 bzw. 1,954 - welche Kante die Vorderkante ist,
                            # haengt von der Ebene ab (Fotos uneinig -> nicht bauen). Seiten nur als Beleg in e['verbund_mess']; der Scheitel ist in beiden Ebenen
                            # und beiden Fenstern belegt (25,24-25,31, 7-8 von 9-11 guten Fotos).


def _kanten_gut(kams, F, bereich, waag, bilder, stoer):
    """Kantenlagen im Bereich aus den GUTEN Fotos (<= FUGE_GUT_MPP) per Mehrheit (fugen_mehrheit: >= SEITE_MIN_FOTOS, > FUGE_MEHRHEIT, Fenster FUGE_TOL_PX px)."""
    r = fugen_je_foto(kams, F, bereich, waag, bilder, stoer=stoer); g = r.get("gut") or {}
    if not g.get("n") or not g.get("tol"): return [], 0
    return fugen_mehrheit(g["spitzen"], g["n"], tol=g["tol"])[0], int(g["n"])


def verbund_messen(e, kams, F, bilder=None, stoer=None):
    """VERBUND NISCHE + OEFFNUNG + SOHLBANK (29.11.2026 Runde 9, Koordinator: 'Nische, Oeffnung und Sohlbank-z als Punkte aus mindestens 3 guten Fotos neu
    messen'). Diagnose r9 (diag_f00.json, f00, 9-11 gute Fotos je Profil): Oeffnungsscheitel 25,24 / 25,235 (Stand 24,99 / 24,93 - die dunkle Komponente im
    Wandbild endet unter dem Scheitel), Oeffnung rechts 2,564 (Stand 2,449; links 1,897, Fenster 0: -2,261 / -1,584 wie Stand), Oeffnungsunterkante 23,465-23,475
    und Nischenscheitel 25,84-25,91 wie Stand. Profile auf der NISCHENEBENE (w = versatz - Nischentiefe): B Spalte Oeffnungsmitte +-0,12 (waagrechte Kanten
    von z1 - 0,4 bis Nischenscheitel - 0,2: Scheitel = Kante mit den meisten Fotos), C Zeile in Oeffnungshoehe (senkrechte Kanten +- VERBUND_RAND um u0/u1:
    jeweils die AEUSSERSTE = Vorderkante, innen liegen Laibungskanten). Uebernommen nur, was > SEITE_TOL vom Stand abweicht; Rundbogen: Kaempfer = Scheitel -
    halbe Breite. Sohlbank/Unterkante: A-Spalten neben der Oeffnung (Kanten z0 +- 0,15) nur als Beleg (e['verbund_mess']). -> Zusatztext."""
    N = e.get("nische") or {}
    if not N: return ""
    F_ = dict(F); F_["messflaeche"] = dict(F.get("messflaeche") or {}); F_["messflaeche"]["versatz"] = float((F.get("messflaeche") or {}).get("versatz", 0.0) or 0.0) - float(N.get("tiefe") or 0.0)
    m = 0.5 * (e["u0"] + e["u1"]); vm = dict(quelle="loch_gewaende.verbund_messen: Kantenlagen je gutem Foto (<= %.3f m/px), Mehrheit" % FUGE_GUT_MPP); tx = []
    kb, nb = _kanten_gut(kams, F_, (m - 0.12, m + 0.12, e["z1"] - 0.4, float(N["z1"]) - 0.2), True, bilder, stoer)
    vm["scheitel_kanten"] = [(k["lage"], k["fotos"], nb) for k in kb]
    zc, n_ = 0.5 * (e["z0"] + min(e["z1"], (e.get("bogen") or {}).get("kaempfer") or e["z1"])), 0
    kc, nc = _kanten_gut(kams, F_, (e["u0"] - VERBUND_RAND, e["u1"] + VERBUND_RAND, zc - 0.3, zc + 0.3), False, bilder, stoer)
    vm["seiten_kanten"] = [(k["lage"], k["fotos"], nc) for k in kc]
    # je Seite die Kante mit den MEISTEN Fotos (f00 Fenster 0: Vorderkanten -2,261 / -1,584 in 10/11, Laibungskanten -2,201 / -1,641 in 7/11), Gleichstand -> die
    # aeussere (die Laibung liegt innen); Mitte der Oeffnung trennt links/rechts
    links = [k for k in kc if k["lage"] < m]; rechts = [k for k in kc if k["lage"] > m]
    alt = dict(u0=e["u0"], u1=e["u1"], z1=e["z1"])
    if not VERBUND_SEITEN: links = rechts = []                                # Runde 9: Seiten nur Beleg (s. VERBUND_SEITEN)
    if links:
        u_ = max(links, key=lambda k: (k["fotos"], -k["lage"]))["lage"]
        if abs(u_ - e["u0"]) > SEITE_TOL: e["u0"] = round(u_, 3); tx.append(f"links {alt['u0']:.2f} -> {e['u0']:.2f}")
    if rechts:
        u_ = max(rechts, key=lambda k: (k["fotos"], k["lage"]))["lage"]
        if abs(u_ - e["u1"]) > SEITE_TOL: e["u1"] = round(u_, 3); tx.append(f"rechts {alt['u1']:.2f} -> {e['u1']:.2f}")
    if kb:
        s_ = max(kb, key=lambda k: (k["fotos"], -k["streuung"]))["lage"]
        if abs(s_ - e["z1"]) > SEITE_TOL: e["z1"] = round(s_, 3); tx.append(f"Scheitel {alt['z1']:.2f} -> {e['z1']:.2f}")
    b_ = e.get("bogen") or {}
    if tx and b_.get("form") == "rund":
        e["bogen"] = dict(b_, scheitel=e["z1"], kaempfer=round(e["z1"] - 0.5 * (e["u1"] - e["u0"]), 3))
    elif tx and b_: e["bogen"] = dict(b_, scheitel=e["z1"], kaempfer=round(min(float(b_.get("kaempfer") or e["z1"]), e["z1"]), 3))
    ka, na = _kanten_gut(kams, F_, (float(N["u0"]) + 0.12, e["u0"] - 0.08, e["z0"] - 0.15, e["z0"] + 0.15), True, bilder, stoer)
    vm["unterkante_kanten"] = [(k["lage"], k["fotos"], na) for k in ka]
    vm["alt"] = alt; vm["neu"] = dict(u0=e["u0"], u1=e["u1"], z1=e["z1"]); vm["geaendert"] = tx; e["verbund_mess"] = vm
    if tx: e["quelle"] = str(e.get("quelle", "")) + " | Verbund aus guten Fotos (Runde 9): " + ", ".join(tx)
    return ", Verbund " + (", ".join(tx) if tx else "bestaetigt") + f" ({nb}/{nc}/{na} gute Fotos)"


def druck_min():
    return float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0


def schmal_minimum(c, min_m=0.1):
    """Mindestbreite der SCHMALEN Lochseite: Druckmindestmass (MINMM x SCALE), mindestens 3 Zellen des Wandbilds, hoechstens min_m (24.11.2026, Schlitz f03_3)."""
    return min(min_m, max(druck_min(), 3.0 * float(c)))


def eintrag_anpassen(e, erg, npz, fenster_tiefe=0.12):
    """Fensterlisten-Eintrag e mit dem Messergebnis erg (loch_messen) anpassen. Liefert Urteilstext."""
    L = erg["loch"]; bu, bz = e["u1"] - e["u0"], e["z1"] - e["z0"]; lb, lh = L["u1"] - L["u0"], L["z1"] - L["z0"]
    if lb * lh > 0.9 * bu * bz:
        e["loch"] = dict(L, quelle="loch_gewaende: Zone war schon das Loch")
        tx = "Zone = Loch (unveraendert)"
        if L.get("bogen") and (e.get("bogen") or {}).get("form", "gerade") == "gerade":                # Bogen am Loch gemessen, Eintrag ohne Bogen (s. u.)
            e.update(u0=L["u0"], u1=L["u1"]); tx = "Zone = Loch (Seiten aus dem Loch)"
    else:
        gleich = abs(lb - bu) <= 0.25 * bu and abs(lh - bz) <= 0.25 * bz
        alt = dict(u0=e["u0"], u1=e["u1"], z0=e["z0"], z1=e["z1"])
        e.update(u0=L["u0"], u1=L["u1"], z0=L["z0"], z1=L["z1"]); e["loch"] = dict(L, zone_vorher=alt, quelle="loch_gewaende: dunkle Komponente im feinen Wandbild")
        b_ = e.get("bogen")
        if b_ and b_.get("form", "gerade") != "gerade":
            if gleich:
                # 24.11.2026 (Schwabentor-1122 Sued, Stichbogen k 24,46 / s 24,61, Loch oben 24,21): min(kaempfer, z1) gab kaempfer = scheitel -> Stich 0 -> Generator
                # ZeroDivisionError in bauteile.stichbogen. Jetzt: gemessene Bogenhoehe (scheitel - kaempfer) am neuen Scheitel behalten, hoechstens bis z0.
                k_, s_ = b_.get("kaempfer"), b_.get("scheitel"); h_ = (s_ - k_) if (k_ is not None and s_ is not None) else 0.0
                h_ = min(max(h_, 0.0), e["z1"] - e["z0"])
                e["bogen"] = dict(b_, scheitel=e["z1"], kaempfer=round(e["z1"] - h_, 3)) if h_ > 1e-3 else dict(form="gerade", kaempfer=e["z1"], scheitel=e["z1"])
            else:
                e["form_vorher"] = b_; e["bogen"] = dict(form="gerade", kaempfer=e["z1"], scheitel=e["z1"])
                e["form_quelle"] = f"loch_gewaende: Bogen '{b_.get('form')}' war die Form des Gewaendes/Farbfelds ({bu:.2f} m), Loch {lb:.2f} x {lh:.2f} m -> Rechteck"
        if not e.get("bogen"): e["bogen"] = dict(form="gerade", kaempfer=e["z1"], scheitel=e["z1"]); e.setdefault("form_quelle", "loch_gewaende: Kasten der dunklen Komponente (Rechteck)")
        e["scheiben"] = 1; e["teiler"] = []; e["sprossen"] = []
        tx = f"LOCH {lb:.2f} x {lh:.2f} m statt Zone {bu:.2f} x {bz:.2f} m"
    gb = L.get("bogen")
    if gb and gb.get("scheitel") is not None:
        # 24.11.2026 (1122w Sued f01): gemessene Oberkante des Lochs schlaegt die geerbte Form (Erkennerumriss / Stichhoehe vom Gewaende)
        # Nur wenn der Eintrag KEINEN Bogen hat (gerade / verworfen): ein Bogen aus nischen_fenster (Kanten in >= 3 Einzelfotos) bleibt - die Oberkante EINER dunklen
        # Komponente ist bei Gitter/Schatten im Bogenfeld unsicherer (Schwabentor Nord f00: rund aus den Kanten, Komponente nur Stich 8 cm).
        b_ = e.get("bogen") or {}
        if b_.get("form", "gerade") == "gerade" and (b_.get("form"), b_.get("kaempfer")) != (gb["form"], gb["kaempfer"]):
            e.setdefault("form_vorher", b_); e["z1"] = gb["scheitel"]; e["bogen"] = dict(form=gb["form"], kaempfer=gb["kaempfer"], scheitel=gb["scheitel"])
            e["form_quelle"] = f"loch_gewaende: Oberkante der dunklen Komponente im Wandbild ({gb['form']}, Pfeil {gb['scheitel'] - gb['kaempfer']:.2f} m, Rest {gb['rest_m']:.3f} m)"
            tx += f", Bogen {gb['form']} aus dem Loch"
    G = erg.get("gewaende")
    h, t = sweep_werte(npz, (G or {}).get("umriss"), e)
    if t is not None:
        e["tiefe"] = t; e["tiefe_quelle"] = "Ebenen-Sweep: Loch gegen den Wandring ausserhalb des Gewaendes (loch_gewaende, Tiefe je Zelle)"
        tx += f", Laibung {t:.2f} m (Sweep)"
    elif e.get("tiefe") is None or "ANNAHME" in str(e.get("tiefe_quelle", "")):
        e["tiefe"] = e.get("tiefe") or fenster_tiefe; e["tiefe_quelle"] = f"ANNAHME {e['tiefe']} m (Sweep im Loch nicht messbar); Bau mindestens Druckmindestmass"
    if G:
        bm_ = gewaende_bauart_messen(npz, G.get("umriss"), e)                    # 29.11.2026: Bauart der Rahmung aus der Messung (bauteile: RCPARK_GEWAENDE_BAUART=auto)
        if bm_.get("bauart") == "erhaben": h = bm_["tiefe"]
        e["gewaende"] = dict(umriss=G["umriss"], flaeche_m2=G["flaeche_m2"], bauart_mess=bm_, hoehe=h if h is not None else round(druck_min(), 3),
                             hoehe_quelle="Ebenen-Sweep (Gewaende gegen Wandring)" if h is not None else
                             "ANNAHME Druckmindestmass (MINMM x SCALE) - Sweep misst das Gewaende nicht (0,02-0,30 m vor der Wand)",
                             quelle="loch_gewaende: Nicht-Wand-Farbe am Loch im feinen Wandbild (Lab-Abstand zum Wandring > 3 x Median-Abstand im Ring, mind. 10)")
        tx += f", Gewaende {G['flaeche_m2']:.2f} m2 ({len(G['umriss'])} Ecken), Bauart {bm_['bauart']} ({bm_.get('tiefe')} m, {bm_.get('zellen')} Zellen)"
    return tx


def seiten_messen(e, kams, F, bilder=None, laibung_min=None, vorderkante=None, npz=None):
    """LOCHSEITEN AUS MEHRFOTOKANTEN fuer den Eintrag e (nach eintrag_anpassen). Gemessen werden
      - die ANGESCHNITTENEN Seiten (25.11.2026, f04: Wandbild endet an der Polygonkante -> Seite sonst aus dem Erkennerkasten) und
      - bei GEMESSENER Laibung (tiefe nicht ANNAHME, >= laibung_min, Standard LAIBUNG_SEITE_MIN) auch die uebrigen Seiten links/rechts/oben (26.11.2026, f04: die
        sichtbare Laibung verschiebt die Wandbild-Lochkante zur Mitte, Loch links 0,24 statt 0,14). Unten nie zusaetzlich (Schwelle/Sohlbank, keine Laibung).
      - 29.11.2026 OHNE gemessene Laibung (ANNAHME oder < laibung_min): links/rechts/oben als VORDERKANTE nur aus den Fotos, die die Laibung dieser Seite NICHT
        sehen (seite_aus_fotos nur_vorderkante, tiefenfrei). Anlass Dreiervergleich 1128i/1129a, Rundbogenfenster Sued f01 (Foto-F1 Kette 0,56, V3 0,82): das Loch
        kam aus der DUNKLEN Komponente des Wandbilds (Farbschwelle <= 0,6 x Wand-L), deren Kasten liegt um den Kantenverlauf INNEN - Loch -0,616..0,254, die
        Mehrfotokanten zeigen -0,666 / 0,314 (9/12 Fotos einig), das Fotokanten-Mass ist 0,98 statt 0,87 m breit; ebenso f03-Schlitz links 0,87 statt 0,89.
        Nur Lochseiten, kein Gewaende-Umbau (die Aussenkante bleibt aus dem Wandbild). vorderkante=False = Stand vor dem 29.11. (ROT-Probe).
    Je Seite seite_aus_fotos (Guard: >= SEITE_MIN_FOTOS einig, >= Haelfte; nie nach innen); ohne Einigkeit bleibt der Wandbild-Wert. Gewaende-Aussenkante aus denselben
    Fotos -> gewaende_seite_ergaenzen (verlaengern + jenseits kappen). Schreibt e['loch']['seite_fotos']. -> Zusatztext fuer das Urteil."""
    L = e.get("loch") or {}; an_ = list(L.get("angeschnitten") or []); tx = ""
    gemessen = "ANNAHME" not in str(e.get("tiefe_quelle", "ANNAHME")); t_m = float(e["tiefe"]) if gemessen and e.get("tiefe") is not None else None
    lm = LAIBUNG_SEITE_MIN if laibung_min is None else float(laibung_min)
    extra = [s_ for s_ in ("links", "rechts", "oben") if s_ not in an_] if (t_m is not None and t_m >= lm) else []
    vk = (VORDERKANTE if vorderkante is None else bool(vorderkante)) and not extra
    vorn = [s_ for s_ in ("links", "rechts", "oben") if s_ not in an_] if vk else []
    extra = extra + vorn
    if not an_ and not extra: return ""
    sf = {}; gew = {}
    # Phase 1 MESSEN in der bisherigen Reihenfolge (angeschnittene zuerst - deren Suchband haengt an den Lochseiten wie vor dem 26.11.), Phase 2 GEWAENDE in der
    # Reihenfolge links, rechts, oben, unten: der Sturz-Streifen spannt so ueber den schon gekappten Seitenumriss (sonst Ohr aus den Sockel-Fransen, f04 -0,26)
    for s_ in an_ + extra:
        if s_ == "oben" and (e.get("bogen") or {}).get("form", "gerade") != "gerade": sf[s_] = dict(grund="Bogen: Oberkante aus dem Bogen"); continue
        key = dict(rechts="u1", links="u0", oben="z1", unten="z0")[s_]; nv_ = s_ in vorn
        q_ = seite_aus_fotos(kams, F, e["loch"], s_, None if nv_ else t_m, bilder=bilder, nur_vorderkante=nv_)
        sf[s_] = {k_: v_ for k_, v_ in q_.items() if k_ != "einzel"}; sf[s_]["einzel"] = [x for x in q_.get("einzel", []) if "wert" in x][:12]
        sf[s_]["anlass"] = ("angeschnitten" if s_ in an_ else "Vorderkante aus Fotos ohne sichtbare Laibung (Laibung nicht gemessen; Farbschwellen-Kasten liegt innen)" if nv_
                            else f"Laibung {t_m:.2f} m verschiebt die Wandbild-Kante")
        if "wert" in q_:
            alt_ = e["loch"][key]
            if s_ in extra and abs(q_["wert"] - alt_) <= SEITE_TOL:                     # Wandbild-Kante bestaetigt: nichts aendern (kein Gewaende-Umbau ohne Grund)
                sf[s_]["urteil"] = "Wandbild-Kante bestaetigt"; continue
            if nv_ and TIEFENBELEG and (q_["wert"] - alt_) * (1.0 if s_ in ("rechts", "oben") else -1.0) > SEITE_TOL:
                tb_ = streifen_tiefe(npz, e["loch"], s_, q_["wert"]); sf[s_]["tiefenbeleg"] = tb_      # 29.11.2026: Vergroesserung nur mit Tiefe dahinter (Malkante sonst)
                if not tb_["gilt"]:
                    sf[s_]["urteil"] = f"Fotokante {q_['wert']:.3f} verworfen: {tb_['grund']}"; tx += f", {s_} bleibt ({tb_['grund'][:60]})"; continue
            e["loch"][key] = q_["wert"]
            if abs(float(e[key]) - float(alt_)) < 1e-6: e[key] = q_["wert"]
            if key == "z1" and (e.get("bogen") or {}).get("form", "gerade") == "gerade": e["bogen"] = dict(form="gerade", kaempfer=e["z1"], scheitel=e["z1"])
            tx += f", {s_} {alt_:.2f} -> {q_['wert']:.2f} aus {q_['einig']}/{q_['fotos']} Fotokanten" + ("" if s_ in an_ else " (Vorderkante)" if nv_ else " (Laibung sichtbar)")
            ga_ = q_.get("aussen") or {}
            if nv_: continue                                                   # 29.11.2026: nur die Lochseite, Gewaende bleibt aus dem Wandbild
            if "wert" in ga_: gew[s_] = (ga_, alt_)
            elif ga_: tx += f", Gewaende {s_} bleibt ({ga_.get('grund', '')[:60]})"
        else: tx += f", {s_} bleibt ({q_['grund'][:60]})"
    for s_ in [x for x in ("links", "rechts", "oben", "unten") if x in gew]:
        ga_, alt_ = gew[s_]; t_g = gewaende_seite_ergaenzen(e, s_, ga_["wert"], alt_, art=e.get("art"))
        if t_g: tx += f", {t_g} aus {ga_['einig']}/{ga_['fotos']} Fotos"
    if vk and LAIBUNG_AUS_FOTOS:                                                # 29.11.2026: Laibungstiefe aus den Fotokanten der Laibung (laibung_aus_fotos)
        lt = {}
        for s_ in [x for x in ("links", "rechts", "oben") if x in vorn]:
            q_ = sf.setdefault(s_, {})
            if str(q_.get("urteil", "")).startswith("Fotokante"): continue      # Vorderkante als Malkante verworfen
            v_ = float(e["loch"][dict(links="u0", rechts="u1", oben="z1")[s_]])
            # 29.11.2026 Runde 4: zuerst die Laibungsbreite im Schraegfoto (Gradientenbetrag, Sichtbarkeit je Kamera), sonst Weg 1 (Hinterkante auf die Vorderkante)
            r_ = laibung_aus_schraegfotos(kams, F, e["loch"], s_, v_, bilder=bilder)
            if "tiefe" not in r_ and s_ != "oben" and "wert" in q_:
                r1_ = laibung_aus_fotos(kams, F, e["loch"], s_, v_, bilder=bilder)
                r_ = dict(r1_, weg="hinterkante") if "tiefe" in r1_ else dict(r_, weg1=r1_.get("grund"))
            q_["laibung"] = {k_: v__ for k_, v__ in r_.items() if k_ != "einzel"}
            if "tiefe" in r_: lt[s_] = r_
        tv = [v["tiefe"] for v in lt.values()]
        if tv and (len(tv) == 1 or max(tv) - min(tv) <= 2 * SEITE_TOL):
            alt_t = e.get("tiefe"); e["tiefe"] = round(float(np.median(tv)), 3)
            e["tiefe_quelle"] = (f"Laibung aus Fotokanten{' aus 1 Seite' if len(tv) == 1 else ''} ({', '.join(f'{k} {v['tiefe']:.2f} aus {v.get('einig', v['fotos'])}/{v['fotos']} Fotos' for k, v in lt.items())}; "
                                 f"vorher {alt_t} {str(e.get('tiefe_quelle', ''))[:40]}) - ANNAHME senkrechte Laibung")
            tx += f", Laibung {e['tiefe']:.2f} m aus Fotokanten"
        elif tv: tx += f", Laibung uneinig ({', '.join(f'{k} {v['tiefe']:.2f}' for k, v in lt.items())}) - kein Fotomass"
    e["loch"]["seite_fotos"] = sf
    return tx


def _iou(a, b):
    """Ueberdeckung (IoU) zweier Kaesten dict(u0, u1, z0, z1)."""
    iu = max(0.0, min(a["u1"], b["u1"]) - max(a["u0"], b["u0"])); iz = max(0.0, min(a["z1"], b["z1"]) - max(a["z0"], b["z0"])); s = iu * iz
    return s / max((a["u1"] - a["u0"]) * (a["z1"] - a["z0"]) + (b["u1"] - b["u0"]) * (b["z1"] - b["z0"]) - s, 1e-9)


def tueren(oeff, oeff_auto, fenster, innenwand_fassaden=(), nicht=None):
    """Geschlossene Tueren aus oeffnungen_aussen.json: klasse 'tuer', keine gebaute Oeffnung und kein Fenster an der Stelle.
    01.12.2026: 'flach' (oeffnungen_wandbild: Parallaxentiefe < loch_stufe 0,06 m) entscheidet nicht mehr allein. Die Turmtuer f04 (Laibung 0,25 m) lag mit
    0,02/0,04/0,06 m genau an der Schwelle; bei 'nicht flach' baute KEINE Stufe sie (laube_aus_wandbild nur vor innenwaende) -> Tuer fehlte in 10 von 12 Laeufen.
    Nicht flache Tueren bleiben nur dort aussen vor, wo eine Innenwand-Laube sie freilegt (innenwand_fassaden = Fassaden-ids aus objekt.json innenwaende).
    02.12.2026 (KET51, Zweig worktree-agent-a0573651 neu aufgesetzt - dessen Bestandsschutz ist durch NICHT_FLACHE_TUEREN ersetzt): KEIN STILLER VERLUST -
    jede uebergangene Tuer steht mit Grund in nicht[fid] (Bericht loch_gewaende.json 'NICHT GEMESSEN'), statt nur zu fehlen."""
    out = {}
    ueber = lambda a, b: min(a[1], b[1]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[2], b[2])
    for fid, F in (oeff or {}).items():
        if not isinstance(F, dict): continue
        geb = [x.get("kasten") for x in ((oeff_auto or {}).get(fid) or {}).get("oeffnungen", []) if x.get("gebaut") and x.get("kasten")]
        fe = [(q["u0"], q["u1"], q["z0"], q["z1"]) for q in ((fenster or {}).get(fid) or {}).get("fenster", [])]
        for e in F.get("oeffnungen", []):
            if e.get("klasse") != "tuer" or not e.get("zone"): continue
            z = e["zone"]; tq_ = f"Tiefe {e['tiefe']:+.2f} m" if e.get("tiefe") is not None else "Tiefe nicht gemessen"
            weg_ = None
            if not e.get("flach") and (not NICHT_FLACHE_TUEREN or fid in set(innenwand_fassaden or ())):
                weg_ = f"nicht flach ({tq_} >= loch_stufe) " + ("auf einer Innenwand-Fassade - baut nur laube_aus_wandbild (Laube)" if NICHT_FLACHE_TUEREN else "(NICHT_FLACHE_TUEREN aus)")
            elif any(ueber(z, g) for g in geb): weg_ = "gebaute Oeffnung an der Stelle (oeffnungen_auto)"
            elif any(ueber(z, q) for q in fe): weg_ = "Fenster/Eintrag der Fensterliste an der Stelle"
            if weg_:
                if nicht is not None: nicht.setdefault(fid, []).append(dict(zone=[round(float(x), 3) for x in z], art="tuer", urteil="NICHT GEMESSEN: " + weg_))
                continue
            st = max([x.get("stimmen", 0) for x in ((oeff_auto or {}).get(fid) or {}).get("oeffnungen", []) if x.get("kasten") and ueber(z, x["kasten"])] + [2])
            out.setdefault(fid, []).append(dict(u0=z[0], u1=z[1], z0=z[2], z1=z[3], teiler=[], kaempfer=None, scheiben=1, stimmen_min=int(st), sprossen=[], art="tuer",
                                                quelle="loch_gewaende: geschlossene Tuer aus oeffnungen_aussen.json (klasse tuer, kein Durchblick) -> Loch/Gewaende aus dem Wandbild"))
    return out


def wandbild(fein, fid):
    """Feines Wandbild wie oeffnungen_wandbild/uhren_wandbild: ortho_<id>_fein.png (fassade_fein, Mehrfoto-Median ausgerichtet); wo es leer ist, ortho_<id>.png
    auf demselben Raster. None = keins da."""
    import cv2
    p1, p0 = os.path.join(fein, f"ortho_{fid}_fein.png"), os.path.join(fein, f"ortho_{fid}.png")
    a = cv2.imread(p1, cv2.IMREAD_COLOR) if os.path.exists(p1) else None; b = cv2.imread(p0, cv2.IMREAD_COLOR) if os.path.exists(p0) else None
    if a is None: return b
    if b is not None and b.shape == a.shape:
        leer = a.sum(2) == 0; a[leer] = b[leer]
    return a


def kontrollbild(bgr, R, eintraege, pfad, rand=0.8):
    import cv2
    if not eintraege: return
    Zs = [x["zone"] for x in eintraege]
    i0, i1, j0, j1 = R.fenster(min(z[0] for z in Zs) - rand, max(z[1] for z in Zs) + rand, min(z[2] for z in Zs) - rand, max(z[3] for z in Zs) + rand)
    im = np.ascontiguousarray(bgr[i0:i1, j0:j1]).copy()
    P = lambda u, z: (int(round((u - R.u0) / R.c)) - j0, int(round((R.z1 - z) / R.c)) - i0)
    for x in eintraege:
        z = x["zone"]; cv2.rectangle(im, P(z[0], z[3]), P(z[1], z[2]), (160, 160, 160), 1)
        if x.get("gewaende"):
            cv2.polylines(im, [np.array([P(u, zz) for u, zz in x["gewaende"]["umriss"]], np.int32)], True, (0, 220, 255), 2)
        if x.get("loch"):
            L = x["loch"]; cv2.rectangle(im, P(L["u0"], L["z1"]), P(L["u1"], L["z0"]), (0, 0, 255), 2)
        cv2.putText(im, x["urteil"][:50], (P(z[0], z[3])[0], max(12, P(z[0], z[3])[1] - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 120, 0), 1)
    s = 900.0 / max(im.shape[:2]); im = cv2.resize(im, None, fx=s, fy=s) if s < 1 else im
    cv2.imwrite(pfad, im)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("fenster"); ap.add_argument("ordner"); ap.add_argument("fein")
    ap.add_argument("--oeffnungen", help="audit/oeffnungen_aussen.json (geschlossene Tueren)"); ap.add_argument("--oeffnungen_auto", help="audit/oeffnungen_auto.json (gebaute Oeffnungen)")
    ap.add_argument("--nur", nargs="*"); ap.add_argument("--aus"); ap.add_argument("--dunkel", type=float, default=0.6, help="Loch-Helligkeit hoechstens so viel x Wand-L")
    ap.add_argument("--fenster_tiefe", type=float, default=0.12, help="ANNAHME wie nischen_fenster/bauteile.fenster_aus_json")
    ap.add_argument("--ohne_kastenpruefung", action="store_true", help="Tuerzonen (Erkennerkaesten) ungeprueft messen (Stand vor 24.11.2026, nur Vergleich)")
    ap.add_argument("--objekt", help="25.11.2026: objekt.json (Kameras messprotokoll/K-*.json) -> angeschnittene Lochseiten aus Mehrfotokanten (seite_aus_fotos)")
    a = ap.parse_args(argv)
    import cv2
    import erkennerkasten_pruefen as EK
    aus = a.aus or os.path.dirname(os.path.abspath(a.fenster)); os.makedirs(aus, exist_ok=True)
    J = json.load(open(a.fenster)); FF = {F["id"]: F for F in json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]}
    try: E = json.load(open(os.path.join(a.ordner, "elemente.json")))["fassaden"]
    except Exception: E = {}
    lies = lambda p: json.load(open(p)) if p and os.path.exists(p) else None
    iw_ = []
    try: iw_ = [w.get("fassade") for w in (json.load(open(a.objekt)).get("innenwaende") or [])] if a.objekt else []
    except Exception as ex: print("innenwaende nicht lesbar (nicht flache Tueren ohne Innenwand-Pruefung):", ex)
    NT = {}
    T = tueren(lies(a.oeffnungen), lies(a.oeffnungen_auto), J, innenwand_fassaden=iw_, nicht=NT)
    for fid_, L_ in NT.items():
        for r_ in L_: print(f"{fid_} tuer {r_['zone']}: {r_['urteil']}")
    bericht = {}; n_ok = 0; kams_ = None; bild_cache = {}; malk_geaendert = False
    if a.objekt:                                                            # 25.11.2026: Kameras fuer seite_aus_fotos (angeschnittene Lochseiten)
        try:
            import flaeche_ortho as FO_; kams_ = FO_.kameras_laden(a.objekt)[1]
        except Exception as ex: print("Kameras nicht ladbar (Seiten bleiben aus dem Erkennerkasten):", ex)
    stoer_ = None
    if kams_ is not None:                                                   # 29.11.2026 Runde 6: Stoermaske je Foto fuer den Fugenbeleg (fehlt sie, zaehlt das Foto unmaskiert)
        try:
            import foto_stoermaske as FS_
            _on = os.path.basename(os.path.dirname(os.path.abspath(a.objekt))); _sd = os.environ.get("RCPARK_STOERMASKE_DIR") or FS_.CACHE
            stoer_ = lambda nr, W, H_: FS_.maske_gepackt(_on, nr, W, H_, _sd)      # 05.12.2026 LZ1: gepackt + Speichercache (nur Pixelproben sm[yi, xi])
        except Exception as ex: print("Stoermaske nicht ladbar (Fugenbeleg unmaskiert):", ex)
    for fid in sorted(set(k for k, v in J.items() if isinstance(v, dict) and "fenster" in v) | set(T)):
        if a.nur and fid not in a.nur: continue
        if fid not in J:
            F0 = (lies(a.oeffnungen) or {}).get(fid) or {}; J[fid] = dict(o=F0.get("o"), d=F0.get("d"), n=F0.get("n"), fenster=[])
        F = J[fid]; bgr = wandbild(a.fein, fid)
        if fid not in FF or bgr is None: bericht[fid] = "kein feines Wandbild"; continue
        rs = FF[fid]["raster"]; R = Raster(rs["u0"], rs["z1"], rs["zelle"], *bgr.shape[:2])
        nz = os.path.join(a.ordner, f"tiefe_{fid}.npz"); npz = dict(np.load(nz)) if os.path.exists(nz) else None
        kl = [(e["u0"], e["u1"], e["z0"], e["z1"]) for e in (E.get(fid) or {}).get("elemente", []) if e.get("klasse") in ("fenster", "tuer", "bogen")]
        br = []; neu_tueren = []; rgb_ = None; mk_ = []
        for e in list(F["fenster"]) + T.get(fid, []):
            r = dict(zone=[round(e[k], 3) for k in ("u0", "u1", "z0", "z1")], art=e.get("art", "fenster"))
            if e.get("nische"):
                r["urteil"] = "uebersprungen: Fenster in Nische (nischen_fenster, zwei Ebenen)"
                if kams_ is not None and VERBUND_MESSEN: r["urteil"] += verbund_messen(e, kams_, FF[fid], bild_cache, stoer=stoer_)     # Runde 9
                br.append(r); continue
            if e.get("loch"): r["urteil"] = "uebersprungen: schon vermessen (zweiter Lauf auf derselben Liste)"; br.append(r); continue
            if e.get("art") == "tuer" and not a.ohne_kastenpruefung:
                # 24.11.2026 (1122zb f04): Tuerzone = Erkennerkasten -> erst pruefen, ob das Wandbild/die Tiefe dort eine Tuer belegt (Loch/Rahmen/Tiefe + Boden/Schwelle);
                # zwei falsche Tuerkaesten auf weissem Putz gaben sonst eine ZWEITE Tuer (Loch = echte Tuer darunter) und je Zone einen Schlitz.
                if rgb_ is None: rgb_ = np.ascontiguousarray(bgr[..., ::-1]); bel_ = rgb_.astype(np.int32).sum(2) > 0
                pk = EK.pruefen(rgb_, bel_, R.u0, R.z1, R.c, r["zone"], "tuer", npz, FF[fid])
                if not pk["gilt"]: r["urteil"] = "Erkennerkasten verworfen: " + pk["grund"]; r["erkennerkasten"] = pk["werte"]; br.append(r); continue
            erg = loch_messen(bgr, R, r["zone"], kl, dunkel=a.dunkel, art=e.get("art"))
            if "fehler" in erg:
                r["urteil"] = "unveraendert: " + erg["fehler"]; br.append(r); continue
            erg.pop("_masken", None)
            if e.get("art") == "tuer":
                # Doppelung: das Loch dieser Tuer ist schon ein Eintrag (Fensterliste oder fruehere Tuer) -> nicht noch einmal
                Lq = erg["loch"]; da = next((q for q in list(F["fenster"]) + neu_tueren if _iou(Lq, q.get("loch") or q) >= 0.5), None)
                if da is not None: r["urteil"] = f"Doppelung: Loch {Lq['u1'] - Lq['u0']:.2f} x {Lq['z1'] - Lq['z0']:.2f} m ist schon Eintrag u {da['u0']:.2f}..{da['u1']:.2f} z {da['z0']:.2f}..{da['z1']:.2f}"; br.append(r); continue
            r["urteil"] = eintrag_anpassen(e, erg, npz, a.fenster_tiefe)
            if kams_ is not None: r["urteil"] += seiten_messen(e, kams_, FF[fid], bild_cache, npz=npz)
            if kams_ is not None and e.get("gewaende"):                               # 29.11.2026: Quaderteilung als Malkanten (Mehrfoto-Beleg)
                r["urteil"] += (fugen_aus_fotos(e, kams_, FF[fid], bild_cache, stoer=stoer_) if FUGEN_JE_FOTO else fugen_messen(e, bgr, R, kams_, FF[fid], bild_cache))
                mk_ += [dict(m_, fassade=fid, oeffnung=[round(e[k_], 3) for k_ in ("u0", "u1", "z0", "z1")]) for m_ in (e["gewaende"].get("malkanten") or [])]
            r["loch"] = e.get("loch"); r["gewaende"] = e.get("gewaende"); n_ok += 1; br.append(r)
            if e.get("art") == "tuer": neu_tueren.append(e)
        F["fenster"] = F["fenster"] + neu_tueren
        bericht[fid] = br + NT.get(fid, []); kontrollbild(bgr, R, br, os.path.join(aus, f"loch_gewaende_{fid}.jpg"))
        if kams_ is not None and isinstance(E, dict) and fid in E:                    # 29.11.2026: Malkanten mit Fotobeleg in elemente.json (eigener Schluessel, 'elemente' unberuehrt)
            E[fid]["malkanten"] = mk_; malk_geaendert = True
        for r in br: print(f"{fid} {r['art']} {r['zone']}: {r['urteil']}")
    json.dump(bericht, open(os.path.join(aus, "loch_gewaende.json"), "w"), indent=1, ensure_ascii=False)
    if malk_geaendert:
        try:
            ep_ = os.path.join(a.ordner, "elemente.json"); EJ = json.load(open(ep_))
            for fid_, v_ in E.items():
                if "malkanten" in v_ and fid_ in EJ.get("fassaden", {}): EJ["fassaden"][fid_]["malkanten"] = v_["malkanten"]
            json.dump(EJ, open(ep_, "w"), indent=1, ensure_ascii=False)
        except Exception as ex: print("Malkanten nicht in elemente.json geschrieben:", type(ex).__name__, ex)
    if not n_ok: print("kein Loch vermessen - Fensterliste unveraendert"); return 3
    ziel = os.path.join(aus, os.path.basename(a.fenster))
    if os.path.abspath(ziel) == os.path.abspath(a.fenster): shutil.copy(a.fenster, a.fenster[:-5] + "_vor_loch.json")
    json.dump(J, open(ziel, "w"), indent=1, ensure_ascii=False)
    print(f"-> {ziel}: {n_ok} Loch/Loecher vermessen"); return 0


if __name__ == "__main__": sys.exit(main())
