#!/usr/bin/env python3
"""test_durchfahrt_kamerawahl.py - KAMERAWAHL DER DURCHFAHRT NACH SICHT AUF DIE INNENWAND (M1, 10.12.2026). Ohne Dateien, ohne GPU, < 60 s.

Anlass (Trichter kurz_20261210_113528, /media/oem/rcdaten/tmp/m1_kameras/trichter.json): durchfahrt_innen_fotos.kameras_hinein nimmt nur Kameras VOR der
Oeffnung (u innerhalb der lichten Breite + RAND, Blick in die Wand). Pfeilerende Ost-Sued: 307 frei sehende Kameras, 166 naeher als 25 m, davon 8 in
kameras_hinein; West-Nord 241 -> 42 -> 3. Eine Innenwand sieht man am besten SCHRAEG von der Gegenseite durch die Oeffnung - genau die fielen heraus.
Klasse: Kamerawahl nach Standort-Faustregel statt nach Sicht (wie erfindung_tor vor kameras_fuer_raum).
  1. Synthetik Torweg (Stirn x = 0, Torweg nach -x): Kamera schraeg rechts vor der Stirn sieht die LINKE Innenwand durch die Oeffnung -> kameras_sicht(links)
     waehlt sie, kameras_hinein nicht (Beleg der alten Blindheit). Gegenprobe: schraeg links (Strahl trifft die Stirnmauer), hinter dem Torweg, abgewandt -> nicht.
     Spiegelbild fuer die rechte Wand.
  2. Messung mit der Wahl: waende_messen(je_seite) misst den Ruecksprung (0,5 m) der linken Wand auch mit den zusaetzlichen Schraegkameras (+-0,15 m).
  3. Nullbeweis: ohne je_seite rechnet waende_messen wie vorher (gleiches Ergebnis wie je_seite = alle Fotos fuer beide Seiten ohne NCC-Runde).
  4. Quelltext: kameras_sicht / wand_proben ohne Koordinaten-Literale.
Aufruf: tools/py tools/test_durchfahrt_kamerawahl.py"""
import sys, os, re, inspect, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import durchfahrt_innen_fotos as DI

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

HAT = hasattr(DI, "kameras_sicht")
pruef(HAT, "durchfahrt_innen_fotos.kameras_sicht vorhanden (Kamerawahl nach Sicht auf die Innenwand)")

HB, DICKE, HC = 2.0, 8.0, 5.0
X = dict(u=0.0, breite=2 * HB, kaempfer=3.5, scheitel=5.0, form="spitz", unten=0.0, wand_tiefe_m=0.0)
O, D, N = np.array([0.0, 0.0]), np.array([0.0, 1.0]), np.array([1.0, 0.0])
W_, H_, F_ = 640, 480, 420.0


def kamera(C, ziel, pitch=-5.0):
    v = np.array(ziel, float) - np.array(C, float); yaw = np.degrees(np.arctan2(v[1], v[0]))
    fw = np.array([np.cos(np.radians(yaw)) * np.cos(np.radians(pitch)), np.sin(np.radians(yaw)) * np.cos(np.radians(pitch)), np.sin(np.radians(pitch))])
    re_ = np.cross(fw, [0, 0, 1.0]); re_ /= np.linalg.norm(re_); return np.stack([re_, np.cross(fw, re_), fw])


def K_aus(C, R):
    rv, _ = cv2.Rodrigues(R); return dict(rvec=rv.ravel().tolist(), t=(-R @ np.array(C, float)).tolist(), f_px=F_, cx=W_ / 2, cy=H_ / 2, bild=[W_, H_])


def textur(a, b):
    v = 128.0
    for fa, fb, ph, am in ((3.1, 1.7, 0.0, 25), (7.3, -2.9, 1.0, 20), (23.0, 17.0, 2.0, 18), (61.0, -37.0, 0.5, 16), (97.0, 71.0, 1.7, 14), (143.0, -113.0, 2.9, 12)):
        v = v + am * np.sin(fa * a + fb * b + ph)
    return v


def rendern(C, R, delta, pfeiler):
    """Wie test_durchfahrt_waende.rendern: Torweg mit Stirnpfeiler (Tiefe pfeiler) und Ruecksprung delta je Seite, Fassade, Strasse."""
    C = np.asarray(C, float); yy, xx = np.mgrid[0:H_, 0:W_].astype(float); r = (np.stack([(xx - W_ / 2) / F_, (yy - H_ / 2) / F_, np.ones_like(xx)], -1) @ R).reshape(-1, 3)
    best = np.full(len(r), np.inf); val = np.full(len(r), 128.0)
    def ebene(achse, wert, grenzen, uv):
        with np.errstate(divide="ignore", invalid="ignore"): lam = (wert - C[achse]) / r[:, achse]
        P = C[None, :] + lam[:, None] * r; ok = (lam > 0.05) & (lam < best)
        for ax, lo, hi in grenzen: ok &= (P[:, ax] >= lo) & (P[:, ax] <= hi)
        best[ok] = lam[ok]; val[ok] = textur(P[ok, uv[0]], P[ok, uv[1]] + 3.7 * achse + 0.9 * wert)
    yo = HB + delta
    for s in (-1, 1):
        ebene(1, s * HB, [(0, -pfeiler, 0.0), (2, 0, HC)], (0, 2)); ebene(1, s * yo, [(0, -DICKE, -pfeiler), (2, 0, HC)], (0, 2))
        if delta > 0: ebene(0, -pfeiler, [(1, min(s * HB, s * yo), max(s * HB, s * yo)), (2, 0, HC)], (1, 2))
    ebene(2, 0.0, [(0, -DICKE, 0.0), (1, -yo, yo)], (0, 1)); ebene(2, HC, [(0, -DICKE, 0.0), (1, -yo, yo)], (0, 1)); ebene(0, -DICKE, [(1, -yo, yo), (2, 0, HC)], (1, 2))
    for s in (-1, 1): ebene(0, 0.0, [(1, min(s * HB, s * 12.0), max(s * HB, s * 12.0)), (2, 0, 12.0)], (1, 2))
    ebene(0, 0.0, [(1, -HB, HB), (2, X["kaempfer"] + 1.2, 12.0)], (1, 2)); ebene(2, 0.0, [(0, 0.0, 12.0), (1, -12.0, 12.0)], (0, 1))
    return val.reshape(H_, W_).astype(np.float32)


# Standorte: Ziel = Punkt der jeweiligen Innenwand in halber Tiefe
LINKS_MITTE, RECHTS_MITTE = (-4.0, -2.2, 1.8), (-4.0, 2.2, 1.8)
STAND = {"vorn_mitte": ((5.0, 0.0, 1.6), (-4.0, 0.0, 1.8)), "schraeg_rechts": ((6.0, 7.0, 1.6), LINKS_MITTE), "schraeg_links": ((6.0, -7.0, 1.6), RECHTS_MITTE),
         "falsch_links": ((6.0, -7.0, 1.6), LINKS_MITTE), "hinten": ((-14.0, 0.0, 1.6), (-4.0, 0.0, 1.8)), "abgewandt": ((6.0, 7.0, 1.6), (12.0, 14.0, 1.6))}
kams = {nm: (K_aus(C, kamera(C, z)), None) for nm, (C, z) in STAND.items()}

if HAT:
    li, Zl = DI.kameras_sicht(kams, O, D, N, X, 0.0, DICKE, -1); re_, Zr = DI.kameras_sicht(kams, O, D, N, X, 0.0, DICKE, 1)
    hin = DI.kameras_hinein(kams, O, D, N, X, DICKE)
    print(f"    links {li} {Zl} | rechts {re_} {Zr} | hinein {hin}")
    pruef("schraeg_rechts" in li, "links: Kamera schraeg RECHTS vor der Stirn sieht die linke Innenwand durch die Oeffnung -> gewaehlt")
    pruef("schraeg_rechts" not in hin, "alt: kameras_hinein nimmt sie NICHT (Beleg der Luecke)")
    pruef("falsch_links" not in li, "Gegenprobe: schraeg LINKS mit Blick auf die linke Wand - Strahl trifft die Stirnmauer -> nicht gewaehlt")
    pruef("hinten" not in li and "hinten" not in re_ and Zl["hinten"] >= 1, "Gegenprobe: Kamera hinter dem Torweg -> nicht (Gegenseite misst sie), gezaehlt")
    pruef("abgewandt" not in li and "abgewandt" not in re_, "Gegenprobe: abgewandte Kamera -> nicht")
    pruef("schraeg_links" in re_ and "schraeg_rechts" not in re_, "Spiegelbild: rechte Wand von schraeg links, nicht von schraeg rechts")
    pruef("vorn_mitte" in li and "vorn_mitte" in re_, "vor der Mitte: sieht beide Waende (bisherige Wahl bleibt enthalten)")
    pruef(len(DI.kameras_sicht(kams, O, D, N, X, 0.0, DICKE, -1, max_kam=1)[0]) == 1, "max_kam begrenzt die Wahl (groesste Ansicht zuerst)")

    # 2. Messung mit Schraegkameras: Ruecksprung 0,5 m hinter Pfeiler 2 m
    DELTA, PF = 0.5, 2.0
    basis = [((4.0, -0.8, 1.6), (-4.0, -0.8, 1.6)), ((5.0, 0.9, 1.5), (-4.0, 0.9, 1.5)), ((3.0, 0.1, 1.7), (-4.0, 0.1, 1.7)),
             ((-1.3, -0.3, 1.6), (-6.0, 0.5, 1.6)), ((-0.7, 0.5, 1.4), (-4.0, -1.5, 1.6)), ((-1.1, -0.9, 1.8), (-4.0, 1.4, 1.8))]
    schraeg = [((6.0, 7.0, 1.6), LINKS_MITTE), ((7.5, 5.0, 1.6), (-3.0, -2.3, 1.8)), ((5.0, 8.5, 1.7), (-5.5, -2.3, 1.8))]
    def foto(C, z): R = kamera(C, z); return (K_aus(C, R), rendern(C, R, DELTA, PF), 1.0)
    fb = [foto(C, z) for C, z in basis]; nb = [f"b{i}" for i in range(len(fb))]
    fs = [foto(C, z) for C, z in schraeg]; ns = [f"s{i}" for i in range(len(fs))]
    E = DI.waende_messen(fb, nb, O, D, N, X, 0.0, DICKE, je_seite={"links": (fb + fs, nb + ns)})
    L = E["links"]; print(f"    links mit Schraegkameras: {({k: L.get(k) for k in ('ok', 'art', 'wand', 'pfeiler_vorn', 'sichere_zellen', 'grund')})}")
    pruef(L.get("ok") and L.get("art") == "ruecksprung" and abs(float(L.get("wand", 9)) - DELTA) <= 0.15, f"Ruecksprung links mit Schraegkameras gemessen (wand {L.get('wand')} ~ {DELTA})")
    pruef(set(L.get("fotos") or []) >= set(ns) - set(L.get("ncc_ausgeschlossen") or []) and "fotos" in L, "Beleg: benutzte Fotos je Seite im Ergebnis")
    # 3. Nullbeweis: ohne je_seite = bisheriger Weg (rechte Seite bekommt hier keine eigene Wahl -> gleiche Messung wie ohne je_seite)
    E0 = DI.waende_messen(fb, nb, O, D, N, X, 0.0, DICKE)
    pruef({k: E0["rechts"].get(k) for k in ("ok", "art", "wand", "sichere_zellen")} == {k: E["rechts"].get(k) for k in ("ok", "art", "wand", "sichere_zellen")},
          f"Nullbeweis: Seite ohne eigene Wahl unveraendert ({E0['rechts'].get('art')} {E0['rechts'].get('wand')})")

    # 4. Quelltext ohne Koordinaten-Literale
    def literale(f):
        src = re.sub(r"#.*", "", inspect.getsource(f)); src = re.sub(r'"""[\s\S]*?"""', "", src)
        return sorted({x for x in re.findall(r"(?<![\w.])\d+\.\d+|(?<![\w.])\d{2,}", src) if x not in ("0.0", "0.5", "1e-6")})
    lit = literale(DI.kameras_sicht) + literale(DI.wand_proben)
    pruef(not lit, f"Quelltext kameras_sicht/wand_proben ohne Einzelwerte (Literale ausser 0/0,5 Kamera-Mindestabstand wie kameras_fuer_raum: {lit})")

print("alle Tests bestanden" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
