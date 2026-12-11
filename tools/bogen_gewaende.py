#!/usr/bin/env python3
"""bogen_gewaende.py - GEWAENDE (Werkstein-Rahmenband) um gebaute Tor-/Bogenoeffnungen aus dem feinen Wandbild (24.11.2026, Kettenstufe 'bauplan' nach oeffnungen_aus_kanten).

Anlass (Kettenlauf 1122w, Schwabentor, audit/neben_detail_oeffnung_bogen_f00/_f01.jpg, neben_sued_w): beide Torboegen haben im Foto ein deutlich abgesetztes
Sandstein-Gewaende (Bogensteine als Ring um den Spitzbogen, glatter als die Bruchsteinquader), im Modell nur ein glattes Loch. Ursache: bauteile.oeffnungen_aus_json
schneidet nur das Loch; das 'gewaende' aus oeffnungen_aus_kanten ist nur der Abstand Aussen-/Innenkante (Fase, 0,12-0,15 m) und wird nicht gebaut;
loch_gewaende.py behandelt nur Fenster/geschlossene Tueren (dunkles Loch), nie gebaute Durchblicke.
Methode (WANDBILD = BAUPLAN, keine Musterteile, keine generierten Bogensteine): je gebauter Oeffnung in audit/oeffnungen_auto.json
  1. ABROLLEN: der lichte Umriss (bogen_querschnitt wie im Bau) wird in 1-cm-Schritten abgegangen, je Punkt die Aussennormale; das Wandbild wird entlang der Normalen
     0..dmax m abgetastet -> Streifen S[d, s] (Zeile = Abstand vom Loch, Spalte = Weg entlang des Umrisses).
  2. BAND im Bogen/Sturz (Umrissteil ueber dem Kaempfer): die Bogensteine laufen RADIAL ueber die ganze Bandbreite - jede Streifenzeile im Band zeigt dieselben
     Stossfugen (Zeilenkorrelation hoch), ausserhalb liegen die Lagerfugen des Mauerwerks quer dazu (Korrelation ~0). Kernzeile r0 = Zeile mit der hoechsten
     Korrelation zu ihren +-10-cm-Nachbarn; Band = zusammenhaengende Zeilen mit Korrelation zur Kernzeile >= --schwelle; Aussenkante b = erste Zeile darunter.
     GUARD: Kontrast (Band gegen 5-30 cm ausserhalb) >= --kontrast, Bandbreite >= 0,08 m, b <= dmax - 0,3; sonst kein Band (Grund im Bericht).
  3. PFOSTEN: die Pfostensteine sind mit dem Mauerwerk verzahnt (Lagerfugen laufen durch) - im Wandbild nicht trennbar (gemessen 1122w: Kante je Spalte streut
     0,1-0,7 m). Breite = Bogenband (ANNAHME im Eintrag).
  4. VORSPRUNG: Tiefe je Zelle (fassade/tiefe_<fid>.npz, w positiv = vor der Wand): Median im Band gegen Median im Wandring b+0,1..b+0,4; plausibel 0,01-0,30 m,
     sonst ANNAHME Druckmindestmass (MINMM x SCALE).
  5. FUGEN (24.11.2026, Nutzer: Fugen zwischen den Bogensteinen sehen; Regel 15.11. bleibt: Bogensteine NIE generieren): je Einzelfoto-Ortho (ortho_<fid>_einzeln,
     auf das Wandbild ausgerichtet: Ring-NCC, dann Restversatz entlang des Bogens) im Band innen..aussen schmale RADIALE Linien (hell = Kalkmoertel oder dunkel,
     beide Seiten anders als die Mitte - keine Stufenkante, >= 60 % der Bandzeilen). Fuge gilt nur mit Mehrfoto-Beleg (>= 3 Fotos und >= 40 % der sehenden, +- 3 cm),
     Kopien desselben Bilds (Download + Original, Serienbild, Streifen-Korrelation >= 0,85) zaehlen einmal. Keine Teilung, kein Mittelwert: jede Fuge an ihrer
     gemessenen Stelle, unbelegte Abschnitte bleiben glatt. 1122 Schwabentor: f00 21, f01 22 Fugen aus 20/29 Fotos; Sichtzaehlung am Foto je ~19-20 Steine.
  6. BOGENSTEINE + RAHMENSTUFE (30.11.2026, V3-Rezept oeffnung_bogen_f00): zweiter radialer Kohaerenz-Ring ausserhalb des Bands (steinring_messen), je
     Einzelfoto-Ortho gemessen, Mehrheit >= STEIN_MEHRHEIT Fotos (+- STEIN_TOL), Fugen im Ring gemessen; Rahmenstufe aus der Tiefe je Zelle sonst ANNAHME
     Druckmindestmass -> 'bogensteine' {innen, aussen, stufe, vorsprung, fugen, gestalt_quelle}; Bau bauteile.bogensteine_bauen (Rahmen zurueck, Steine je Prisma).
Ausgabe: oeffnungen_auto.json bekommt je gebauter Oeffnung 'gewaende_band' {aussen (m vom lichten Umriss), innen, vorsprung, *_quelle, kontrast, ...} und, wenn
  belegt, 'gewaende_fugen' {fugen: [{s, winkel_grad, q, n, fotos, sehen, breite_foto}], quelle, fotos_benutzt, doppel}; Bericht bogen_gewaende.json und Bild
  bogen_gewaende_<fid>.jpg (rot = lichter Umriss, gelb = Aussenkante des Bands, gruen = gemessene Fuge mit Fotozahl; ANSEHEN). Bau: bauteile.bogen_gewaende_spaet
  (auf der echten Oberflaeche nach allen Anbauten, Generator-Vorlage objekt_anlegen.py) mit Rillen aus bauteile.bogen_fugen_rillen (Breite >= Druckmindestmass,
  Tiefe ANNAHME FUGE_TIEFE_MM 0,5 mm H0, zu enge Nachbarfuge entfaellt mit Vermerk).
Aufruf:  bogen_gewaende.py <audit/oeffnungen_auto.json> <fassade_fein-ordner> [--fassade <fassade-ordner mit tiefe_fNN.npz>] [--aus ordner] [--nur f00 f01] [--ohne_fugen]
rc 0 = mindestens ein Band vermessen, 3 = nichts geaendert.
"""
import sys, os, json, argparse
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SCHRITT = 0.01


def druck_min():
    return float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0


def umriss_pfad(x, schritt=SCHRITT):
    """Lichter Umriss der Oeffnung x (form, breite, kaempfer, scheitel, unten; u-Mitte = 0) ohne die Unterkante, gleichmaessig abgetastet.
    Liefert (Q [n,2] in (quer, z), N [n,2] Aussennormalen, teil [n] 'oben'/'links'/'rechts')."""
    import cv2
    from bauteile import bogen_querschnitt
    un = float(x.get("unten", 0.0))
    P = np.array(bogen_querschnitt(x["form"], float(x["breite"]), float(x["kaempfer"]), float(x["scheitel"]), un).to_polygons()[0], float)
    n = len(P); boden = [i for i in range(n) if P[i, 1] <= un + 1e-6 and P[(i + 1) % n, 1] <= un + 1e-6]
    if boden: P = np.roll(P, -(boden[0] + 1), axis=0)                  # Pfad beginnt an einer Unterecke und endet an der anderen
    Q = []
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]; L = float(np.hypot(*(b - a))); k = max(1, int(np.ceil(L / schritt)))
        Q += [a + (b - a) * t for t in np.arange(k) / k]
    Q.append(P[-1]); Q = np.array(Q)
    T = np.gradient(Q, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
    N = np.stack([T[:, 1], -T[:, 0]], 1)
    kont = P.astype(np.float32).reshape(-1, 1, 2)
    mitte = len(Q) // 2
    if cv2.pointPolygonTest(kont, (float(Q[mitte, 0] + 0.05 * N[mitte, 0]), float(Q[mitte, 1] + 0.05 * N[mitte, 1])), False) > 0: N = -N
    senk = np.abs(T[:, 1]) > 0.97
    teil = np.where(senk & (Q[:, 1] < float(x["kaempfer"]) + 0.02), np.where(Q[:, 0] < 0, "links", "rechts"), "oben")
    return Q, N, teil


def _belegt(bgr):
    """Belegt-Maske (irgendein Kanal != 0) = bgr.sum(2) > 0. 11.12.2026 (WER176): fuer uint8 per cv2.bitwise_or (bitgleich, ~6x schneller als die
    uint64-Summe, die im Profil 17 von 79 s kostete)."""
    import cv2
    if bgr.dtype == np.uint8 and bgr.ndim == 3 and bgr.shape[2] == 3:
        return cv2.bitwise_or(cv2.bitwise_or(bgr[..., 0], bgr[..., 1]), bgr[..., 2]) > 0
    return bgr.sum(2) > 0


# ---- EINZELFOTO-SPEICHER (11.12.2026, Befund WER176 'bogen_gewaende rechnet auf 5-6 CPU-Kernen ohne GPU', Profil Schwabentor kurz_20261211_022704:
# 79 s, davon 52 s cv2.imread (234 PNG-Dekodierungen fuer 70 Einzelfotos: fugen_messen, band_einzeln_messen, steinring_messen und die Steinring-Fugen laden
# jedes Foto neu) und 17 s Belegt-Maske des VOLLEN Bilds je Abrollung). PNG-Dekodierung hat in dieser Umgebung keinen GPU-Weg (torchvision decode_png nur CPU,
# kein nvImageCodec) -> nicht portiert, sondern einmal je Oeffnung dekodiert; gehalten wird nur der Ausschnitt um die Oeffnung (+ Maske), ~3 statt 15 MB je Foto.
# Ergebnis bitgleich (gleiche Pixel, Karten um ganze Pixel verschoben = exakt in float32); verlaesst eine Karte den Ausschnitt, gilt das volle Bild (voll_geladen).
AUSSCHNITT_RAND = 2.1  # m um die Oeffnung: Steinring-Abrollung 1,4 m + Ausrichtungsring 0,3 m + Versatzsuche 0,25 m + 0,15 Reserve


class Ausschnitt:
    """Einzelfoto-Ortho, einmal dekodiert, nur Fenster [i0:i1, j0:j1] (volles Raster-Pixelmass) im Speicher. shape = Groesse des VOLLEN Bilds."""

    def __init__(self, pfad, fenster):
        self.pfad, self.fenster, self.geladen, self.im, self.bel, self.shape = pfad, fenster, False, None, None, None
        self.i0 = self.j0 = 0; self.voll_geladen = 0

    def laden(self):
        import cv2
        if not self.geladen:
            self.geladen = True
            im = cv2.imread(self.pfad, cv2.IMREAD_COLOR)
            if im is not None:
                H, W = im.shape[:2]; i0, i1, j0, j1 = self.fenster
                self.i0, self.j0 = max(0, min(H, int(i0))), max(0, min(W, int(j0))); self.i1, self.j1 = max(self.i0, min(H, int(i1))), max(self.j0, min(W, int(j1)))
                self.shape = im.shape; self.im = np.ascontiguousarray(im[self.i0:self.i1, self.j0:self.j1]); self.bel = _belegt(self.im).astype(np.uint8)
        return self if self.im is not None else None

    def voll(self):
        import cv2
        self.voll_geladen += 1; return cv2.imread(self.pfad, cv2.IMREAD_COLOR)

    def teil(self, i0, i1, j0, j1):
        """= vollbild[i0:i1, j0:j1] (Grenzen liegen im Bild)."""
        if self.i0 <= i0 and i1 <= self.i1 and self.j0 <= j0 and j1 <= self.j1: return self.im[i0 - self.i0:i1 - self.i0, j0 - self.j0:j1 - self.j0]
        return self.voll()[i0:i1, j0:j1]

    def fuer_karte(self, mx, my):
        """(bild, maske, di, dj) fuer cv2.remap mit Karten mx - dj, my - di: Ausschnitt, wenn jede Abtastung (bilinear: Pixel floor und floor+1) im Ausschnitt
        liegt oder der Ausschnitt dort am Bildrand endet (Rand = 0 wie im vollen Bild); sonst das volle Bild."""
        H, W = self.shape[:2]
        ok = ((self.j0 == 0 or float(mx.min()) >= self.j0 + 1) and (self.j1 == W or float(mx.max()) <= self.j1 - 3)
              and (self.i0 == 0 or float(my.min()) >= self.i0 + 1) and (self.i1 == H or float(my.max()) <= self.i1 - 3))
        if ok: return self.im, self.bel, self.i0, self.j0
        v = self.voll(); return v, _belegt(v).astype(np.uint8), 0, 0


def ausschnitt_fenster(x, raster, rand=AUSSCHNITT_RAND):
    """Pixelfenster (i0, i1, j0, j1) im Raster des Wandbilds um die Oeffnung x (lichter Umriss + rand m)."""
    c = float(raster["zelle"]); u0, z1 = float(raster["u0"]), float(raster["z1"])
    ul, ur = float(x["u"]) - float(x["breite"]) / 2 - rand, float(x["u"]) + float(x["breite"]) / 2 + rand
    zo, zu = float(x["scheitel"]) + rand, float(x.get("unten", 0.0)) - rand
    return int(np.floor((z1 - zo) / c)), int(np.ceil((z1 - zu) / c)) + 1, int(np.floor((ul - u0) / c)), int(np.ceil((ur - u0) / c)) + 1


def _bild(im):
    """Einzelfoto-Eintrag -> Bild: Pfad (str) wird voll gelesen, Ausschnitt einmal geladen, Array bleibt. None = nicht lesbar."""
    import cv2
    if isinstance(im, str): return cv2.imread(im, cv2.IMREAD_COLOR)
    if isinstance(im, Ausschnitt): return im.laden()
    return im


def abrollen(bgr, raster, x, dmax=1.0, schritt=SCHRITT):
    """Wandbild entlang der Aussennormalen des lichten Umrisses abtasten. raster = {u0, z1, zelle} des Wandbilds. Liefert (S [D, n, 3] BGR, bel [D, n] bool, Q, N, teil, D).
    bgr = Array oder Ausschnitt (Einzelfoto-Speicher, bitgleiches Ergebnis)."""
    import cv2
    Q, N, teil = umriss_pfad(x, schritt)
    D = np.arange(0.0, dmax, schritt)
    UU = float(x["u"]) + Q[None, :, 0] + D[:, None] * N[None, :, 0]; ZZ = Q[None, :, 1] + D[:, None] * N[None, :, 1]
    c = float(raster["zelle"])
    mx = ((UU - float(raster["u0"])) / c).astype(np.float32); my = ((float(raster["z1"]) - ZZ) / c).astype(np.float32)
    if isinstance(bgr, Ausschnitt):
        quelle, maske, di, dj = bgr.fuer_karte(mx, my)
        if dj: mx = mx - np.float32(dj)      # ganze Pixel: exakt in float32 (|mx| < 2^24, Ergebnis >= 0)
        if di: my = my - np.float32(di)
    else:
        quelle, maske = bgr, _belegt(bgr).astype(np.uint8)
    S = cv2.remap(np.ascontiguousarray(quelle), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    bel = cv2.remap(maske, mx, my, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)
    return S, bel, Q, N, teil, D


def band_radial(L, schritt=SCHRITT, schwelle=0.45, kontrast_min=0.25, min_spalten=50, min_band=0.08, rand_aussen=0.3, kern=(0.08, 0.5)):
    """Rahmenband im abgerollten Helligkeitsstreifen L [D, n] (nur belegte Spalten): radiale Kohaerenz der Steinfugen.
    Liefert dict(aussen, innen, kern, kontrast, profil) oder dict(fehler=...)."""
    import cv2
    D, n = L.shape
    if n < min_spalten: return dict(fehler=f"nur {n} belegte Spalten ueber dem Kaempfer (< {min_spalten})")
    A = L.astype(np.float32)
    hp = A - cv2.GaussianBlur(A, (0, 0), sigmaX=0.15 / schritt, sigmaY=0.1)         # Helligkeitsverlauf entlang des Umrisses weg (Schatten, Licht)
    hp = (hp - hp.mean(1, keepdims=True)) / (hp.std(1, keepdims=True) + 1e-6)
    C = hp @ hp.T / n
    k10 = int(round(0.10 / schritt)); r_lo, r_hi = int(kern[0] / schritt), min(int(kern[1] / schritt), D - k10 - 1)
    if r_hi <= r_lo: return dict(fehler="Streifen zu kurz")
    wert = [float(np.mean(C[r, max(0, r - k10): r + k10 + 1])) for r in range(r_lo, r_hi)]
    r0 = r_lo + int(np.argmax(wert))
    k3 = int(round(0.03 / schritt))
    rho = C[max(0, r0 - k3): r0 + k3 + 1].mean(0)
    rho = np.convolve(rho, np.ones(3) / 3, mode="same")
    b = r0
    while b + 1 < D and rho[b + 1] >= schwelle: b += 1
    a = r0
    while a - 1 >= 0 and rho[a - 1] >= schwelle: a -= 1
    b += 1                                                                # erste Zeile ausserhalb
    aussen, innen = b * schritt, a * schritt
    prof = [round(float(v), 2) for v in rho[::3]]
    if aussen > D * schritt - rand_aussen: return dict(fehler=f"Band reicht bis {aussen:.2f} m - keine Aussenkante im Suchbereich", profil=prof)
    if aussen - innen < min_band: return dict(fehler=f"Band nur {aussen - innen:.2f} m breit", profil=prof)
    o0, o1 = b + int(0.05 / schritt), min(D, b + int(rand_aussen / schritt))
    kontrast = float(np.mean(rho[a:b]) - np.mean(rho[o0:o1]))
    if kontrast < kontrast_min: return dict(fehler=f"Band nicht vom Mauerwerk abgesetzt (Kontrast {kontrast:.2f} < {kontrast_min})", profil=prof)
    return dict(aussen=round(aussen, 3), innen=round(innen, 3), kern=round(r0 * schritt, 3), kontrast=round(kontrast, 2), profil=prof)


def farbe(lab, bel, d0, d1, schritt=SCHRITT):
    """Lab-Median der belegten Zellen in den Zeilen d0..d1 (m)."""
    a, b = int(d0 / schritt), int(d1 / schritt); m = bel[a:b]
    return [round(float(v), 1) for v in np.median(lab[a:b][m], axis=0)] if m.sum() >= 20 else None


def vorsprung_messen(npz, x, innen, aussen, ring=(0.1, 0.4)):
    """Vorsprung des Bands aus der Tiefe je Zelle (w positiv = vor der Wand): Median im Band (innen..aussen vom lichten Umriss) gegen Wandring
    aussen+ring. None, wenn zu wenig sichere Zellen oder unplausibel (< 0,01 oder > 0,30 m)."""
    import cv2
    from bauteile import bogen_querschnitt
    if npz is None: return None
    w, gut = np.asarray(npz["w"], float), np.asarray(npz["gut"]).astype(bool); c = float(npz["zelle"]); u0, z1 = float(npz["u0"]), float(npz["z1"])
    P = np.array(bogen_querschnitt(x["form"], float(x["breite"]), float(x["kaempfer"]), float(x["scheitel"]), float(x.get("unten", 0.0))).to_polygons()[0], float)
    pts = np.stack([(float(x["u"]) + P[:, 0] - u0) / c, (z1 - P[:, 1]) / c], 1).round().astype(np.int32)
    m = np.zeros(w.shape, np.uint8); cv2.fillPoly(m, [pts], 1)
    d = cv2.distanceTransform((1 - m).astype(np.uint8), cv2.DIST_L2, 5) * c
    H, _ = w.shape; z = z1 - np.arange(H)[:, None] * c + 0 * d
    ueber = z > float(x.get("unten", 0.0)) + 0.3
    band = (d > max(innen, c)) & (d <= aussen) & gut & ueber & np.isfinite(w)
    wand = (d >= aussen + ring[0]) & (d <= aussen + ring[1]) & gut & ueber & np.isfinite(w)
    if band.sum() < 10 or wand.sum() < 10: return None
    v = float(np.median(w[band]) - np.median(w[wand]))
    return round(v, 3) if 0.01 <= v <= 0.30 else None


def oeffnung_messen(bgr, raster, x, npz=None, dmax=1.0, schwelle=0.45, kontrast_min=0.25):
    """Gewaende-Band einer gebauten Oeffnung x. Liefert (gewaende_band dict | None, bericht dict, abrollung)."""
    import cv2
    S, bel, Q, N, teil, D = abrollen(bgr, raster, x, dmax)
    lab = cv2.cvtColor(S, cv2.COLOR_BGR2LAB).astype(np.float32); lab[..., 0] *= 100.0 / 255.0; lab[..., 1:] -= 128.0
    un = float(x.get("unten", 0.0))
    sp = (teil == "oben") & (Q[:, 1] > un + 0.3) & (bel.mean(0) >= 0.9)
    erg = band_radial(lab[:, sp, 0], kontrast_min=kontrast_min, schwelle=schwelle) if sp.any() else dict(fehler="kein Bogen/Sturz ueber dem Kaempfer im Wandbild")
    ber = dict(u=x["u"], breite=x["breite"], form=x["form"], spalten_oben=int(sp.sum()), **erg)
    if "fehler" in erg: return None, ber, (S, Q, N, D)
    fb = farbe(lab[:, sp], bel[:, sp], erg["innen"], erg["aussen"]); fw = farbe(lab[:, sp], bel[:, sp], erg["aussen"] + 0.05, erg["aussen"] + 0.3)
    v = vorsprung_messen(npz, x, erg["innen"], erg["aussen"])
    G = dict(aussen=erg["aussen"], innen=erg["innen"], kontrast=erg["kontrast"],
             quelle="bogen_gewaende: radiale Fugen-Kohaerenz im abgerollten feinen Wandbild (Bogen/Sturz ueber dem Kaempfer)",
             pfosten_quelle="ANNAHME: Pfosten so breit wie das Bogenband (Pfostensteine mit dem Mauerwerk verzahnt, im Wandbild nicht trennbar)",
             vorsprung=v if v is not None else round(druck_min(), 3),
             vorsprung_quelle="Tiefe je Zelle (fassade/tiefe_<fid>.npz): Band gegen Wandring" if v is not None else
             "ANNAHME Druckmindestmass (MINMM x SCALE) - Tiefe je Zelle misst das Band nicht (0,01-0,30 m)",
             farbe_band=fb, farbe_wand=fw)
    if fb and fw: G["farbabstand"] = round(float(np.linalg.norm(np.subtract(fb, fw))), 1)
    return G, ber, (S, Q, N, D)


# ---- FUGEN zwischen den Bogensteinen (24.11.2026, Nutzer: Fugen sehen; Regel 15.11.: Bogensteine NIE generieren) -----------------------------------------------
# Nur GEMESSENE Fugen: je Einzelfoto-Ortho (fassade_ortho --einzeln, gleiches Raster) wird das Bogenband abgerollt; eine Fuge ist eine dunkle Linie quer zum Umriss,
# die ueber die ganze Bandbreite laeuft (radial). Gilt erst, wenn sie in >= FUGE_FOTOS_MIN Fotos (und >= FUGE_ANTEIL der Fotos, die die Stelle sehen) an derselben
# Stelle (+- FUGE_TOL m entlang des Umrisses) liegt. Keine Teilung, kein Mittelwert ueber Abstaende: jede Fuge an ihrer gemessenen Stelle; unbelegt = glatt.
FUGE_FOTOS_MIN, FUGE_ANTEIL, FUGE_TOL = 3, 0.4, 0.03       # >= 3 Fotos (Kernmethode: Formfamilie aus >= 3 Fotos)
FUGE_SEITE = (0.03, 0.06)            # Liniendetektor: Mitte +-1 cm gegen beide Seiten 3-6 cm daneben
FUGE_TRENN = 2 * FUGE_SEITE[1]       # Fussbreite des Detektors (12 cm): naeher beieinander = dieselbe Antwort, die staerker belegte Stelle gilt
FUGE_STAERKE, FUGE_RADIAL = float(os.environ.get("FUGE_STAERKE", "1.0")), float(os.environ.get("FUGE_RADIAL", "0.6"))   # Linie je Foto: Median-Antwort in Bildstreuungen, Anteil der Bandzeilen


def _hochpass(g, sigma):
    import cv2
    g = g.astype(np.float32); return g - cv2.GaussianBlur(g, (0, 0), sigma)


def einzelbilder(fein, fid):
    """Einzelfoto-Orthos ortho_<fid>_einzeln/*.png (fassade_ortho --einzeln, gleiches Raster wie das Wandbild). Liste (name, pfad) - geladen wird erst beim Messen,
    eins nach dem anderen (38 Bilder x 15 MB)."""
    import glob
    return [(os.path.basename(q)[:-4], q) for q in sorted(glob.glob(os.path.join(fein, f"ortho_{fid}_einzeln", "*.png")))]


def ausrichten(ref, im, raster, x, aussen, max_m=0.25, schritt=SCHRITT):
    """Ganzzahliger Versatz (di, dj) des Einzelorthos 'im' gegen das Wandbild 'ref' im Bogenbereich (Einzelorthos liegen 0,1-1 m gegeneinander, fassade_fein):
    normierte Kreuzkorrelation der bandpassgefilterten Helligkeit (DoG 1,5/8 Zellen: Steinkanten, nicht Licht/Aufloesung) auf dem RING um den lichten Umriss
    (0..aussen+0,3 m, ohne den Durchblick, der je Standort anderes zeigt), Suche +- max_m. Liefert (di, dj, ncc) oder None (zu wenig gesehen)."""
    import cv2
    from bauteile import bogen_querschnitt
    c = float(raster["zelle"]); r = int(round(max_m / c)); a_ = float(aussen) + 0.3
    j0 = int((float(x["u"]) - float(x["breite"]) / 2 - a_ - float(raster["u0"])) / c); j1 = int((float(x["u"]) + float(x["breite"]) / 2 + a_ - float(raster["u0"])) / c)
    i0 = int((float(raster["z1"]) - float(x["scheitel"]) - a_) / c); i1 = int((float(raster["z1"]) - float(x["kaempfer"]) + 0.5) / c)
    H, W = ref.shape[:2]; i0, j0 = max(r, i0), max(r, j0); i1, j1 = min(H - r, i1), min(W - r, j1)
    if i1 - i0 < 20 or j1 - j0 < 20: return None
    P = np.array(bogen_querschnitt(x["form"], float(x["breite"]), float(x["kaempfer"]), float(x["scheitel"]), float(x.get("unten", 0.0))).to_polygons()[0], float)
    pts = np.stack([(float(x["u"]) + P[:, 0] - float(raster["u0"])) / c - j0, (float(raster["z1"]) - P[:, 1]) / c - i0], 1).round().astype(np.int32)
    loch = np.zeros((i1 - i0, j1 - j0), np.uint8); cv2.fillPoly(loch, [pts], 1)
    ring = (loch == 0) & (cv2.distanceTransform((1 - loch).astype(np.uint8), cv2.DIST_L2, 5) * c <= a_)
    g = lambda b: cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float32)
    dog = lambda a: cv2.GaussianBlur(a, (0, 0), 1.5) - cv2.GaussianBlur(a, (0, 0), 8.0)
    imt = im.teil(i0, i1, j0, j1) if isinstance(im, Ausschnitt) else im[i0:i1, j0:j1]
    ok_i = _belegt(imt) & ring
    if ok_i.sum() < 0.5 * ring.sum(): return None
    T = dog(g(imt)) *cv2.erode(ok_i.astype(np.uint8), np.ones((9, 9), np.uint8))
    Rr = ref[i0 - r:i1 + r, j0 - r:j1 + r]; Rg = dog(g(Rr)) * cv2.erode((Rr.sum(2) > 0).astype(np.uint8), np.ones((9, 9), np.uint8))
    M = cv2.matchTemplate(Rg, T, cv2.TM_CCORR_NORMED); _, v, _, p = cv2.minMaxLoc(M)
    return p[1] - r, p[0] - r, float(v)


def linien_antwort(B, schritt=SCHRITT, kern=0.01, seite=FUGE_SEITE):
    """Linien-Antwort je Zelle entlang s (Spalten) eines Streifens B [Zeilen, n]: Mitte (+-kern) gegen BEIDE Seiten (seite[0]..seite[1] links und rechts).
    dunkel = min(links, rechts) - Mitte, hell = Mitte - max(links, rechts): eine Stufenkante (eine Seite hell, eine dunkel) gibt ~0, nur eine LINIE antwortet."""
    import cv2
    k = max(1, int(round(kern / schritt))); s0, s1 = max(k + 1, int(round(seite[0] / schritt))), max(k + 2, int(round(seite[1] / schritt)))
    mitte = cv2.blur(B, (2 * k + 1, 1), borderType=cv2.BORDER_REPLICATE)
    w = s1 - s0 + 1; box = cv2.blur(B, (w, 1), borderType=cv2.BORDER_REPLICATE); o = (s0 + s1) // 2
    li = np.empty_like(B); re = np.empty_like(B)
    li[:, o:] = box[:, :-o]; li[:, :o] = box[:, :1]; re[:, :-o] = box[:, o:]; re[:, -o:] = box[:, -1:]
    return np.minimum(li, re) - mitte, mitte - np.maximum(li, re)


def fugen_kandidaten(L, bel, innen, aussen, schritt=SCHRITT, staerke_min=FUGE_STAERKE, radial_min=FUGE_RADIAL, rand=0.03, breite_max=0.07):
    """RADIALE Fugenlinien in einem abgerollten Helligkeitsstreifen L [D, n] (Zeile = Abstand vom Loch, Spalte = Weg s entlang des Umrisses), Bandzeilen innen..aussen.
    Fuge = schmale Linie quer zum Umriss, DUNKEL (Schattenfuge) oder HELL (Kalkmoertel, 1122w Sued: helle Fugen zwischen dunklen Bogensteinen), die ueber die
    Bandbreite laeuft: Linien-Antwort (linien_antwort, keine Stufenkanten) je Bandzeile; je Spalte Median ueber die Zeilen in Einheiten der Bildstreuung >= staerke_min
    und in >= radial_min der Zeilen positiv (kein Fleck), oertliches Maximum +-4 cm, Halbwertsbreite <= breite_max.
    Liefert (liste dict(s_idx, art, staerke, radial, breite), gesehen[n])."""
    import cv2
    a, b = int(round((innen + rand) / schritt)), int(round((aussen - rand) / schritt))
    if b - a < 3: return [], np.zeros(L.shape[1], bool)
    B = L[a:b].astype(np.float32); m = bel[a:b]
    gesehen = m.mean(0) >= 0.8
    if gesehen.sum() < 20: return [], gesehen
    B = np.where(m, B, np.median(B[m]))
    B = cv2.GaussianBlur(B, (0, 0), sigmaX=0.5, sigmaY=1.0)
    hp = B - cv2.GaussianBlur(B, (0, 0), sigmaX=0.05 / schritt, sigmaY=0.1)
    sd = 1.4826 * float(np.median(np.abs(hp[m] - np.median(hp[m])))) + 1e-6
    aus = []; k = int(round(0.04 / schritt))
    for art, R in zip(("dunkel", "hell"), linien_antwort(B, schritt)):
        R = R / sd; p = np.median(R, axis=0)
        frac = ((R > 0.3) & m).sum(0) / np.maximum(m.sum(0), 1)
        for s in range(k, len(p) - k):
            if not gesehen[s] or p[s] < staerke_min or p[s] != p[s - k: s + k + 1].max() or frac[s] < radial_min: continue
            h = p[s] / 2; l = s; r = s
            while l > 0 and p[l - 1] > h: l -= 1
            while r < len(p) - 1 and p[r + 1] > h: r += 1
            br = (r - l + 1) * schritt
            if br > breite_max: continue
            aus.append(dict(s_idx=s, art=art, staerke=round(float(p[s]), 2), radial=round(float(frac[s]), 2), breite=round(br, 3)))
    aus.sort(key=lambda c: -c["staerke"]); frei = []                       # dunkle und helle Antwort an derselben Stelle: die staerkere gilt
    for c in aus:
        if all(abs(c["s_idx"] - f["s_idx"]) > k for f in frei): frei.append(c)
    return sorted(frei, key=lambda c: c["s_idx"]), gesehen


def fugen_abstimmen(kand, gesehen, schritt=SCHRITT, tol=None, n_min=None, anteil=None):
    """Mehrfoto-Beleg: kand = je Foto Liste von s-Indizes, gesehen = je Foto bool[n]. Gierig: Stelle mit den meisten Fotos (Kandidat +- tol) nehmen, belegende Kandidaten
    verbrauchen, bis keine Stelle mehr >= max(n_min, anteil x sehende Fotos) Stimmen hat. Lage = Median der belegenden Kandidaten. Liefert Liste dict(s_idx, fotos, sehen)."""
    tol = FUGE_TOL if tol is None else tol; n_min = FUGE_FOTOS_MIN if n_min is None else n_min; anteil = FUGE_ANTEIL if anteil is None else anteil
    t = int(round(tol / schritt)); frei = [list(k) for k in kand]; aus = []
    if not kand: return aus
    n = len(gesehen[0])
    while True:
        S = np.zeros(n, int)
        for k in frei:
            v = np.zeros(n, bool)
            for s in k: v[max(0, s - t): s + t + 1] = True
            S += v
        if not S.any(): break
        sehen = np.sum([g for g in gesehen], 0)
        ok = (S >= n_min) & (S >= np.ceil(anteil * sehen))
        if not ok.any(): break
        s0 = int(np.argmax(np.where(ok, S, -1))); tr = []
        for k in frei:
            nah = [s for s in k if abs(s - s0) <= t]
            if nah: q = min(nah, key=lambda s: abs(s - s0)); tr.append(q); k.remove(q)
        aus.append(dict(s_idx=int(round(np.median(tr))), fotos=len(tr), sehen=max(len(tr), int(sehen[s0]))))
    trenn = int(round(FUGE_TRENN / schritt)); gilt = []                   # AUFLOESUNG: zwei Stellen innerhalb der Fussbreite des Liniendetektors sind nicht unabhaengig
    for f in sorted(aus, key=lambda f: -f["fotos"]):
        if all(abs(f["s_idx"] - g["s_idx"]) >= trenn for g in gilt): gilt.append(f)
    return sorted(gilt, key=lambda f: f["s_idx"])


def feinversatz(hp, ok, hp_ref, ok_ref, schritt=SCHRITT, fenster=0.8, takt=0.2, max_m=0.08, ncc_min=0.2):
    """Restversatz entlang des Bogenwegs je Spalte: Fenster (fenster m, alle takt m) des Fotostreifens gegen den Bezugsstreifen (Wandbild) um +- max_m verschoben,
    beste normierte Korrelation (>= ncc_min, sonst Fenster unbelegt). Foto-Spalte s entspricht Bezug-Spalte s + v[s]. Liefert (v int[n], belegt bool[n])."""
    n = hp.shape[1]; h = int(round(fenster / schritt / 2)); T = int(round(max_m / schritt)); st = max(1, int(round(takt / schritt)))
    mitten, werte = [], []
    for m0 in range(h, max(h + 1, n - h), st):
        a, b = m0 - h, min(n, m0 + h); best = None
        for t in range(-T, T + 1):
            if a + t < 0 or b + t > n: continue
            m = ok[a:b] & ok_ref[a + t:b + t]
            if m.sum() < 0.6 * (b - a): continue
            A_, B_ = hp[:, a:b][:, m].ravel(), hp_ref[:, a + t:b + t][:, m].ravel()
            r_ = float(np.dot(A_ - A_.mean(), B_ - B_.mean()) / (np.linalg.norm(A_ - A_.mean()) * np.linalg.norm(B_ - B_.mean()) + 1e-9))
            if best is None or r_ > best[0]: best = (r_, t)
        if best and best[0] >= ncc_min and abs(best[1]) < T: mitten.append(m0); werte.append(best[1])
    v = np.zeros(n, int); bel = np.zeros(n, bool)
    if not mitten: return v, bel
    v = np.round(np.interp(np.arange(n), mitten, werte)).astype(int)
    for m0 in mitten: bel[max(0, m0 - h):min(n, m0 + h)] = True
    return v, bel & ok


def fugen_messen(ref, einzeln, raster, x, G, dmax=1.0, schritt=SCHRITT, ncc_min=0.1, doppel_r=0.85):
    """Gemessene Fugen im Bogenband (Teil 'oben' des Umrisses) der Oeffnung x mit Band G. ref = Wandbild (Ausrichtung), einzeln = [(name, bgr)].
    Liefert (fugen [dict(s, winkel_grad, q, n, fotos, sehen, breite)], bericht dict)."""
    import cv2
    ber = dict(fotos_gesamt=len(einzeln))
    if len(einzeln) < FUGE_FOTOS_MIN: ber["fehler"] = f"nur {len(einzeln)} Einzelfotos - Mehrfoto-Beleg unmoeglich, Band bleibt glatt"; return [], ber
    un = float(x.get("unten", 0.0)); Q, N, teil = umriss_pfad(x, schritt)
    oben = (teil == "oben") & (Q[:, 1] > un + 0.3)
    kand, ges, benutzt, brei, streifen = [], [], [], {}, []
    a_, b_ = int(round((float(G.get("innen", 0.0)) + 0.03) / schritt)), int(round((float(G["aussen"]) - 0.03) / schritt)); c = float(raster["zelle"])
    S0, bel0, _, _, _, _ = abrollen(ref, raster, x, dmax, schritt)
    hp_ref = _hochpass(cv2.cvtColor(S0, cv2.COLOR_BGR2GRAY)[:, oben][a_:b_], 3.0); ok_ref = bel0[:, oben][a_:b_].mean(0) >= 0.8
    for name, im in einzeln:
        im = _bild(im)
        if im is None or im.shape[:2] != ref.shape[:2]: continue
        v = ausrichten(ref, im, raster, x, G["aussen"])
        if v is None or v[2] < ncc_min: continue
        di, dj, ncc = v
        rs = dict(raster, u0=float(raster["u0"]) + dj * c, z1=float(raster["z1"]) - di * c)   # Einzelpixel (i, j) = Wandbild (i + di, j + dj)
        S, bel, _, _, _, _ = abrollen(im, rs, x, dmax, schritt)
        L = cv2.cvtColor(S, cv2.COLOR_BGR2GRAY)[:, oben]; bo = bel[:, oben]
        hp = _hochpass(L[a_:b_], 3.0); ok = bo[a_:b_].mean(0) >= 0.8
        doppel = None                                                      # DOPPEL: dasselbe Bild zweimal im Bestand (Download + Original) ist KEIN zweiter Beleg
        for k_s, (h2, ok2, _) in enumerate(streifen):
            m = ok & ok2
            if m.sum() >= 50:
                A_, B_ = hp[:, m].ravel(), h2[:, m].ravel(); r_ = float(np.corrcoef(A_, B_)[0, 1])
                if r_ >= doppel_r: doppel = (k_s, r_); break
        eintrag = dict(foto=name, versatz_m=[round(dj * c, 2), round(-di * c, 2)], ncc=round(ncc, 2))
        if doppel is not None: eintrag["doppel_von"] = benutzt[doppel[0]]["foto"]; eintrag["r"] = round(doppel[1], 2); ber.setdefault("doppel", []).append(eintrag); continue
        streifen.append((hp, ok, name))
        vs, v_ok = feinversatz(hp, ok, hp_ref, ok_ref, schritt)          # Restversatz entlang des Bogens (schraege Fotos: Translation reicht nicht ueberall)
        k_, g_ = fugen_kandidaten(L, bo, G.get("innen", 0.0), G["aussen"], schritt)
        idx = np.where(oben)[0]; n_o = len(idx)
        k_ = [dict(k, s_ref=int(k["s_idx"] + vs[k["s_idx"]])) for k in k_ if v_ok[k["s_idx"]] and 0 <= k["s_idx"] + vs[k["s_idx"]] < n_o]
        kand.append([int(idx[k["s_ref"]]) for k in k_]); gg = np.zeros(len(Q), bool); gg[idx] = g_ & v_ok; ges.append(gg)
        for k in k_: brei.setdefault(int(idx[k["s_ref"]]), []).append(k["breite"])
        eintrag["kandidaten"] = len(k_); eintrag["feinversatz_m"] = [round(float(np.min(vs[v_ok])) * schritt, 2), round(float(np.max(vs[v_ok])) * schritt, 2)] if v_ok.any() else None
        benutzt.append(eintrag)
    ber["fotos_benutzt"] = benutzt
    if len(kand) < FUGE_FOTOS_MIN: ber["fehler"] = f"nur {len(kand)} Einzelfotos sehen das Bogenband ausgerichtet - Band bleibt glatt"; return [], ber
    F = fugen_abstimmen(kand, ges, schritt)
    s_weg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    aus = []
    for f in F:
        i = f["s_idx"]; bb = [b for s_, l_ in brei.items() if abs(s_ - i) <= int(round(FUGE_TOL / schritt)) for b in l_]
        aus.append(dict(s=round(float(s_weg[i]), 3), winkel_grad=round(float(np.degrees(np.arctan2(N[i, 1], N[i, 0]))), 1), q=[round(float(Q[i, 0]), 3), round(float(Q[i, 1]), 3)],
                        n=[round(float(N[i, 0]), 4), round(float(N[i, 1]), 4)], fotos=f["fotos"], sehen=f["sehen"], breite_foto=round(float(np.median(bb)), 3) if bb else None))
    ber["fugen"] = len(aus); ber["bogen_weg_m"] = [round(float(s_weg[np.where(oben)[0][0]]), 2), round(float(s_weg[np.where(oben)[0][-1]]), 2)] if oben.any() else None
    return aus, ber


# ---- BOGENSTEIN-RING + RAHMENSTUFE (30.11.2026, V3-Rezept Zone oeffnung_bogen_f00: "Bei uns fehlen die Rahmenstufe und die Bogensteine") -----------------------
# Wandbild Nord f00 (/media/oem/rcdaten/tmp/zonen_vb_1130/ringe_f00.jpg): um den lichten Umriss liegt ein GLATTER Werkstein-Rahmen (0..~0,46 m, Kantenzug
# aussenmass), dahinter der Ring der rauen BOGENSTEINE mit radialen Fugen (~0,5..0,9 m), dann das Mauerwerk. Das Rahmenband oben (Kohaerenz, 0,22 m) sieht nur
# den inneren Teil des Rahmens. Hier: ZWEITER Kohaerenz-Ring ausserhalb des Rahmenbands = Bogensteine (die Fugen laufen radial ueber den ganzen Ring), je
# Einzelfoto-Ortho gemessen, Mehrheit >= STEIN_MEHRHEIT Fotos (+- STEIN_TOL), Fugen im Ring wie oben (fugen_messen, nur gemessene). Rahmenstufe = Tiefe je Zelle
# (Foto-Plane-Sweep fassade_tiefe) Rahmen gegen Mauerwerk ausserhalb des Steinrings. Keine Teilung, kein Musterteil, kein Objektwert.
STEIN_DMAX = 1.4          # m Suchbereich vom lichten Umriss (Bogensteine reichen ~0,9 m, Kontrastring 0,2 m dahinter)
STEIN_RING_MIN = 0.15     # m Mindestbreite des Steinrings (kuerzere Ringe = Lagerfuge/Rahmenkante)
STEIN_TOL = 0.06          # m Lagetoleranz innen/aussen je Foto gegen das Wandbild (Ausrichtung ~1-3 cm + Kantenlage)
STEIN_MEHRHEIT = 5        # echte Mehrheit (oeffnung_bauart.MEHRHEIT_MIN_FOTOS = 2 x 3 - 1)


def steinring_streifen(L, innen_ab, schritt=SCHRITT, dmax=STEIN_DMAX, schwelle=0.45, kontrast_min=0.25):
    """Zweiter Kohaerenz-Ring (Kern ausserhalb innen_ab m) im abgerollten Helligkeitsstreifen L [D, n]. -> dict(innen, aussen, ...) oder dict(fehler)."""
    return band_radial(L, schritt, schwelle, kontrast_min, min_band=STEIN_RING_MIN, rand_aussen=0.2, kern=(float(innen_ab), dmax - 0.3))


def rahmenstufe_messen(npz, x, innen, ring_aussen, ring=(0.1, 0.4)):
    """Rahmen (0,4..1,0 x innen vom lichten Umriss; der Rand am Durchblick mischt Torweg-Tiefen) gegen Mauerwerk ring_aussen+ring: Stufe > 0 = Rahmen zurueck.
    None, wenn zu wenig sichere Zellen oder unplausibel (< 0,02 oder > 0,30 m)."""
    import cv2
    from bauteile import bogen_querschnitt
    if npz is None: return None
    w, gut = np.asarray(npz["w"], float), np.asarray(npz["gut"]).astype(bool); c = float(npz["zelle"]); u0, z1 = float(npz["u0"]), float(npz["z1"])
    P = np.array(bogen_querschnitt(x["form"], float(x["breite"]), float(x["kaempfer"]), float(x["scheitel"]), float(x.get("unten", 0.0))).to_polygons()[0], float)
    pts = np.stack([(float(x["u"]) + P[:, 0] - u0) / c, (z1 - P[:, 1]) / c], 1).round().astype(np.int32)
    m = np.zeros(w.shape, np.uint8); cv2.fillPoly(m, [pts], 1)
    d = cv2.distanceTransform((1 - m).astype(np.uint8), cv2.DIST_L2, 5) * c
    z = z1 - np.arange(w.shape[0])[:, None] * c + 0 * d; ok = (z > float(x["kaempfer"]) + 0.3) & gut & np.isfinite(w)
    rahmen = ok & (d > 0.4 * innen) & (d <= innen); wand = ok & (d >= ring_aussen + ring[0]) & (d <= ring_aussen + ring[1])
    if rahmen.sum() < 10 or wand.sum() < 10: return None
    v = float(np.median(w[wand]) - np.median(w[rahmen]))
    return round(v, 3) if 0.02 <= v <= 0.30 else None


def steinring_messen(ref, einzeln, raster, x, G, npz=None, schritt=SCHRITT, ncc_min=0.1):
    """Bogensteinring ausserhalb des Rahmenbands G (Teil 'oben'): Wandbild-Vorschlag, dann Mehrheit der Einzelfoto-Orthos. -> (eintrag | None, bericht)."""
    import cv2
    un = float(x.get("unten", 0.0)); c = float(raster["zelle"]); innen_ab = float(G["aussen"]) + 0.1
    S0, bel0, Q, N, teil, D = abrollen(ref, raster, x, STEIN_DMAX, schritt)
    sp0 = (teil == "oben") & (Q[:, 1] > un + 0.3) & (bel0.mean(0) >= 0.9)
    if sp0.sum() < 50: return None, dict(fehler="Bogen im Wandbild nicht belegt")
    v0 = steinring_streifen(cv2.cvtColor(S0, cv2.COLOR_BGR2GRAY)[:, sp0], innen_ab, schritt)
    ber = dict(wandbild=v0)
    if "fehler" in v0: return None, ber
    je = []; n_sehen = 0     # 11.12.2026 (P-J Sued-Tor f01: Ring 0,81-0,97 aus '5 von 5' - 24 weitere Einzelfotos sahen die Stelle OHNE Ring): Nenner = sehende Fotos
    for name, im in einzeln:
        im = _bild(im)
        if im is None or im.shape[:2] != ref.shape[:2]: continue
        v = ausrichten(ref, im, raster, x, G["aussen"])
        if v is None or v[2] < ncc_min: continue
        rs = dict(raster, u0=float(raster["u0"]) + v[1] * c, z1=float(raster["z1"]) - v[0] * c)
        S, bel, _, _, _, _ = abrollen(im, rs, x, STEIN_DMAX, schritt)
        sp = (teil == "oben") & (Q[:, 1] > un + 0.3) & (bel.mean(0) >= 0.9)
        if sp.sum() < 50: continue
        n_sehen += 1; r = steinring_streifen(cv2.cvtColor(S, cv2.COLOR_BGR2GRAY)[:, sp], innen_ab, schritt)
        if "fehler" not in r: je.append((name, r["innen"], r["aussen"]))
    ja = [t for t in je if abs(t[1] - v0["innen"]) <= STEIN_TOL and abs(t[2] - v0["aussen"]) <= STEIN_TOL]
    n_sehen = max(n_sehen, len(je)); ber.update(fotos_mit_ring=len(je), fotos_einig=len(ja), fotos_sehen=n_sehen, je_foto=[[n_, a_, b_] for n_, a_, b_ in je])
    if len(ja) < STEIN_MEHRHEIT or len(ja) < 0.5 * n_sehen:
        ber["fehler"] = f"Steinring nur in {len(ja)} von {n_sehen} sehenden Einzelfotos einig ({len(je)} mit Ring; noetig >= {STEIN_MEHRHEIT} und Mehrheit der sehenden) - nicht gebaut, Fotoauftrag"; return None, ber
    ri, ra = float(np.median([t[1] for t in ja])), float(np.median([t[2] for t in ja]))
    mad = lambda v: round(float(np.median(np.abs(np.asarray(v) - np.median(v)))), 3)
    st = rahmenstufe_messen(npz, x, ri, ra)
    import gestalt_quelle as GQ
    E = dict(innen=round(ri, 3), aussen=round(ra, 3), mad_innen=mad([t[1] for t in ja]), mad_aussen=mad([t[2] for t in ja]), fotos=len(ja), fotos_gesehen=n_sehen,
             quelle=f"bogen_gewaende.steinring_messen: zweiter radialer Fugen-Kohaerenz-Ring ausserhalb des Rahmenbands, Mehrheit {len(ja)} von {n_sehen} sehenden Einzelfoto-Orthos (+- {STEIN_TOL} m)",
             vorsprung=round(druck_min(), 3), vorsprung_quelle="ANNAHME Druckmindestmass (MINMM x SCALE): Steinkoepfe vor dem Mauerwerk, Tiefe je Zelle loest < 5 cm nicht auf",
             stufe=st if st is not None else round(druck_min(), 3),
             stufe_quelle="Tiefe je Zelle (fassade/tiefe_<fid>.npz, Foto-Plane-Sweep): Mauerwerk ausserhalb des Steinrings gegen Rahmen" if st is not None else
             "ANNAHME Druckmindestmass (MINMM x SCALE) - Tiefe je Zelle misst die Rahmenstufe nicht (0,02-0,30 m)",
             gestalt_quelle=GQ.messung("bogen_gewaende", fotos=[t[0] for t in ja], innen=round(ri, 3), aussen=round(ra, 3)))
    return E, ber


def band_einzeln_messen(ref, einzeln, raster, x, G, dmax=1.0, schwelle=0.45, kontrast_min=0.25, schritt=SCHRITT, ncc_min=0.1):
    """04.12.2026 (BAUWEISE 1204a #151 'Gewaende-Band ungemessen': Bandbreite kam aus EINEM Mosaik, test_bauweise_ungemessen E): dasselbe Rahmenband (band_radial,
    gleiche Parameter wie im Wandbild) in JEDEM Einzelfoto-Ortho messen (Ausrichtung wie Fugen/Steinring). Gilt nur bei Mehrheit: >= STEIN_MEHRHEIT Fotos und
    >= die Haelfte der Fotos mit Band einig mit dem Wandbild (+- STEIN_TOL innen und aussen). Dann innen/aussen = Median der einigen Fotos und gestalt_quelle
    'bogen_gewaende' (Foto-Messung); sonst bleibt das Band ehrlich ungemessen (kein Feld). Liefert (dict(innen, aussen, ..., gestalt_quelle) | None, bericht)."""
    import cv2
    un = float(x.get("unten", 0.0)); c = float(raster["zelle"])
    _, _, Q, _, teil, _ = abrollen(ref, raster, x, dmax, schritt)
    je = []
    for name, im in einzeln:
        im = _bild(im)
        if im is None or im.shape[:2] != ref.shape[:2]: continue
        v = ausrichten(ref, im, raster, x, G["aussen"])
        if v is None or v[2] < ncc_min: continue
        rs = dict(raster, u0=float(raster["u0"]) + v[1] * c, z1=float(raster["z1"]) - v[0] * c)
        S, bel, _, _, _, _ = abrollen(im, rs, x, dmax, schritt)
        sp = (teil == "oben") & (Q[:, 1] > un + 0.3) & (bel.mean(0) >= 0.9)
        if sp.sum() < 50: continue
        r = band_radial(cv2.cvtColor(S, cv2.COLOR_BGR2GRAY)[:, sp], schritt, schwelle, kontrast_min)
        if "fehler" not in r: je.append((name, r["innen"], r["aussen"]))
    ja = [t for t in je if abs(t[1] - float(G["innen"])) <= STEIN_TOL and abs(t[2] - float(G["aussen"])) <= STEIN_TOL]
    ber = dict(fotos_mit_band=len(je), fotos_einig=len(ja), je_foto=[[n_, a_, b_] for n_, a_, b_ in je])
    if len(ja) < STEIN_MEHRHEIT or len(ja) < 0.5 * len(je):
        ber["fehler"] = (f"Rahmenband nur in {len(ja)} von {len(je)} Einzelfotos einig mit dem Wandbild (noetig >= {STEIN_MEHRHEIT} und Mehrheit) - "
                         "Bandbreite nur aus dem Mosaik, ungemessen (Fotoauftrag)"); return None, ber
    ri, ra = float(np.median([t[1] for t in ja])), float(np.median([t[2] for t in ja]))
    mad = lambda v: round(float(np.median(np.abs(np.asarray(v) - np.median(v)))), 3)
    import gestalt_quelle as GQ
    return dict(innen=round(ri, 3), aussen=round(ra, 3), mad_innen=mad([t[1] for t in ja]), mad_aussen=mad([t[2] for t in ja]), fotos=len(ja), fotos_gesehen=len(je),
                gestalt_quelle=GQ.messung("bogen_gewaende", fotos=[t[0] for t in ja], innen=round(ri, 3), aussen=round(ra, 3), teil="rahmenband")), ber


def kontrollbild(bgr, raster, eintraege, pfad, rand=1.2):
    """rot = lichter Umriss, gelb = Aussenkante des Bands (gemessen), grau = kein Band, gruen = gemessene Fuge (Zahl = belegende Fotos)."""
    import cv2
    if not eintraege: return
    c = float(raster["zelle"]); P = lambda u, z: (int(round((u - float(raster["u0"])) / c)), int(round((float(raster["z1"]) - z) / c)))
    us = [x["u"] + s * (x["breite"] / 2 + rand) for x, _ in eintraege for s in (-1, 1)]; zs = [float(x.get("unten", 0.0)) for x, _ in eintraege] + [x["scheitel"] + rand for x, _ in eintraege]
    (j0, i0), (j1, i1) = P(min(us), max(zs)), P(max(us), min(zs))
    i0, j0 = max(0, i0), max(0, j0); i1, j1 = min(bgr.shape[0], i1), min(bgr.shape[1], j1)
    im = np.ascontiguousarray(bgr[i0:i1, j0:j1]).copy()
    for x, G in eintraege:
        Q, N, _ = umriss_pfad(x)
        innen = np.array([P(x["u"] + q[0], q[1]) for q in Q], np.int32) - [j0, i0]
        cv2.polylines(im, [innen], False, (0, 0, 255), 2)
        if G:
            au = np.array([P(x["u"] + q[0] + G["aussen"] * n_[0], q[1] + G["aussen"] * n_[1]) for q, n_ in zip(Q, N)], np.int32) - [j0, i0]
            cv2.polylines(im, [au], False, (0, 230, 255), 2)
            for f in G.get("fugen") or []:                                  # gemessene Fuge: Strich ueber die Bandbreite, Zahl = belegende Fotos
                q, n_ = np.array(f["q"]), np.array(f["n"]); a_, b_ = P(x["u"] + q[0], q[1]), P(x["u"] + q[0] + G["aussen"] * n_[0], q[1] + G["aussen"] * n_[1])
                cv2.line(im, (a_[0] - j0, a_[1] - i0), (b_[0] - j0, b_[1] - i0), (0, 255, 0), 2)
                cv2.putText(im, str(f["fotos"]), (b_[0] - j0 + 2, b_[1] - i0), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 0), 1)
            nf = len(G.get("fugen") or [])
            cv2.putText(im, f"Band {G['aussen']:.2f} m, vor {G['vorsprung']:.3f}" + (f", {nf} Fugen gemessen" if "fugen" in G else ""), (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 230, 255), 2)
    s = 900.0 / max(im.shape[:2]); im = cv2.resize(im, None, fx=s, fy=s) if s < 1 else im
    cv2.imwrite(pfad, im)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("oeffnungen"); ap.add_argument("fein")
    ap.add_argument("--fassade", help="Ordner mit tiefe_<fid>.npz (Vorsprung)"); ap.add_argument("--aus"); ap.add_argument("--nur", nargs="*")
    ap.add_argument("--dmax", type=float, default=1.0); ap.add_argument("--schwelle", type=float, default=0.45); ap.add_argument("--kontrast", type=float, default=0.25)
    ap.add_argument("--ohne_fugen", action="store_true", help="nur das Band, keine Fugenmessung")
    a = ap.parse_args(argv)
    import cv2
    from loch_gewaende import wandbild
    aus = a.aus or os.path.dirname(os.path.abspath(a.oeffnungen)); os.makedirs(aus, exist_ok=True)
    J = json.load(open(a.oeffnungen))
    FF = {F["id"]: F for F in json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]}
    bericht = {}; n_ok = 0; alt_weg = 0
    for fid, F in J.items():
        if not isinstance(F, dict) or (a.nur and fid not in a.nur): continue
        geb = [x for x in F.get("oeffnungen", []) if x.get("gebaut")]
        if not geb: continue
        bgr = wandbild(a.fein, fid)
        if fid not in FF or bgr is None: bericht[fid] = "kein feines Wandbild"; continue
        rs = FF[fid]["raster"]
        nz = os.path.join(a.fassade, f"tiefe_{fid}.npz") if a.fassade else None; npz = dict(np.load(nz)) if nz and os.path.exists(nz) else None
        br = []; bild = []; einz = None
        for x in geb:
            if x.pop("gewaende_band", None) is not None: alt_weg += 1     # zweiter Lauf: nur die neue Messung gilt
            if x.pop("gewaende_fugen", None) is not None: alt_weg += 1   # alte Fugen gelten nie weiter (auch wenn jetzt kein Band gemessen wird)
            if x.pop("bogensteine", None) is not None: alt_weg += 1      # 30.11.2026: alter Steinring gilt nie weiter
            G, ber, _ = oeffnung_messen(bgr, rs, x, npz, a.dmax, a.schwelle, a.kontrast)
            if G: x["gewaende_band"] = G; n_ok += 1
            if G and not a.ohne_fugen:                                      # 24.11.2026: Fugen nur GEMESSEN (Mehrfoto-Beleg), sonst bleibt das Band glatt
                if einz is None: einz = einzelbilder(a.fein, fid)
                # 11.12.2026 (WER176): je Oeffnung EIN Speicher fuer alle vier Messungen (Fugen, Rahmenband, Steinring, Steinring-Fugen) - jedes Foto einmal dekodiert,
                # nur der Ausschnitt um die Oeffnung gehalten; RCPARK_BOGEN_SPEICHER=0 = altes Verhalten (je Messung neu lesen, Pfad-Liste), fuer die Messung alt/neu
                ex = [(n_, Ausschnitt(p_, ausschnitt_fenster(x, rs))) for n_, p_ in einz] if os.environ.get("RCPARK_BOGEN_SPEICHER", "1") != "0" else einz
                fu, fb = fugen_messen(bgr, ex, rs, x, G, a.dmax)
                ber["fugen"] = {k: v for k, v in fb.items() if k != "fotos_benutzt"} | {"fotos_benutzt": len(fb.get("fotos_benutzt", []))}
                if fu:
                    x["gewaende_fugen"] = dict(fugen=fu, quelle="bogen_gewaende.fugen_messen: radiale Fugenlinie (hell oder dunkel, keine Stufenkante) ueber die Bandbreite je "
                                               f"Einzelfoto-Ortho, Mehrfoto-Beleg >= {FUGE_FOTOS_MIN} Fotos und >= {FUGE_ANTEIL:.0%} der sehenden; keine Teilung, unbelegt = glatt",
                                               winkel="winkel_grad = Richtung der Aussennormale des lichten Umrisses an der Fuge (0 = waagerecht nach rechts, 90 = senkrecht nach oben)",
                                               fotos_benutzt=fb.get("fotos_benutzt", []), doppel=fb.get("doppel", []))
                print(f"   Fugen: {len(fu)} gemessen aus {len(fb.get('fotos_benutzt', []))} Einzelfotos" + (f" ({fb['fehler']})" if fb.get("fehler") else ""))
                doppel = {d_["foto"] for d_ in fb.get("doppel", [])}            # Kopien desselben Bilds zaehlen nicht doppelt fuer die Mehrheit
                BE, bb = band_einzeln_messen(bgr, [(n_, p_) for n_, p_ in ex if n_ not in doppel], rs, x, G, a.dmax, a.schwelle, a.kontrast)
                ber["band_einzeln"] = {k: v for k, v in bb.items() if k != "je_foto"}
                if BE:                                                       # 04.12.2026: Bandbreite = Mehrheit der Einzelfotos, Foto-Messung als Feld (BAUWEISE #151)
                    G.update(innen=BE["innen"], aussen=BE["aussen"], aussen_wandbild=G["aussen"], innen_wandbild=G["innen"], fotos=BE["fotos"], fotos_gesehen=BE["fotos_gesehen"],
                             mad_aussen=BE["mad_aussen"], gestalt_quelle=BE["gestalt_quelle"],
                             quelle=G["quelle"] + f"; Bandbreite = Median von {BE['fotos']} einigen Einzelfoto-Orthos (von {BE['fotos_gesehen']} mit Band, +- {STEIN_TOL} m)")
                print(f"   Rahmenband je Einzelfoto: " + (f"{BE['innen']:.2f}..{BE['aussen']:.2f} m ({BE['fotos']}/{BE['fotos_gesehen']} Fotos einig) - gestalt_quelle" if BE else bb.get("fehler", "")))
                SR, sb = steinring_messen(bgr, [(n_, p_) for n_, p_ in ex if n_ not in doppel], rs, x, G, npz)
                ber["bogensteine"] = {k: v for k, v in sb.items() if k != "je_foto"}
                if SR:
                    fs, fsb = fugen_messen(bgr, ex, rs, x, dict(innen=SR["innen"], aussen=SR["aussen"]), STEIN_DMAX)
                    SR["fugen"] = fs; SR["fugen_fotos"] = len(fsb.get("fotos_benutzt", [])); x["bogensteine"] = SR
                print(f"   Bogensteine: " + (f"Ring {SR['innen']:.2f}..{SR['aussen']:.2f} m ({SR['fotos']}/{SR['fotos_gesehen']} Fotos einig), {len(SR['fugen'])} Fugen, Rahmenstufe {SR['stufe']:.3f} m"
                                         if SR else sb.get("fehler") or "Wandbild: " + str((sb.get("wandbild") or {}).get("fehler", "kein Ring"))))   # 11.12.: Fehler des Wandbild-Vorschlags nicht still
                sp_ = [b_ for _, b_ in ex if isinstance(b_, Ausschnitt)]
                if sp_: print(f"   Einzelfoto-Speicher: {sum(b_.geladen for b_ in sp_)}/{len(sp_)} Fotos je einmal dekodiert, {sum(b_.voll_geladen for b_ in sp_)} x volles Bild noetig "
                              f"(Karte ausserhalb des Ausschnitts {AUSSCHNITT_RAND} m)")
            br.append(ber); bild.append((x, dict(G, fugen=(x.get("gewaende_fugen") or {}).get("fugen", [])) if G else G))
            print(f"{fid} Oeffnung u {x['u']:.2f} ({x['form']}, {x['breite']:.2f} m): " + (f"Band {G['aussen']:.2f} m (innen {G['innen']:.2f}, Kontrast {G['kontrast']:.2f}), "
                  f"Vorsprung {G['vorsprung']:.3f} m" + (" ANNAHME" if "ANNAHME" in G["vorsprung_quelle"] else " gemessen") if G else "kein Band: " + ber["fehler"]))
        bericht[fid] = br; kontrollbild(bgr, rs, bild, os.path.join(aus, f"bogen_gewaende_{fid}.jpg"))
    json.dump(bericht, open(os.path.join(aus, "bogen_gewaende.json"), "w"), indent=1, ensure_ascii=False)
    if not n_ok:
        if alt_weg: json.dump(J, open(a.oeffnungen, "w"), indent=1, ensure_ascii=False); print(f"{alt_weg} alte(s) Gewaende-Band/Fugen entfernt (neue Messung ohne Band)")
        print("kein Gewaende-Band vermessen"); return 3
    json.dump(J, open(a.oeffnungen, "w"), indent=1, ensure_ascii=False)
    print(f"-> {a.oeffnungen}: {n_ok} Gewaende-Band/Baender vermessen"); return 0


if __name__ == "__main__": sys.exit(main())
