#!/usr/bin/env python3
"""test_bogen_gewaende_speicher.py - Einzelfoto-Speicher von tools/bogen_gewaende.py (11.12.2026, Befund WER176), synthetisch, nur CPU, wenige Sekunden.

Anlass: GPU-Wache meldete bogen_gewaende.py 3x 'rechnet auf 5-6 CPU-Kernen ohne GPU'. Profil Schwabentor (kurz_20261211_022704): 79 s, davon 52 s cv2.imread
(234 PNG-Dekodierungen fuer 70 Einzelfotos - jede der vier Messungen las jedes Foto neu) und 17 s Belegt-Maske des vollen Bilds je Abrollung. PNG-Dekodierung hat hier
keinen GPU-Weg -> Speicher statt Port: je Oeffnung jedes Foto einmal dekodiert, nur der Ausschnitt um die Oeffnung gehalten. Prueft:
  1 BITGLEICH   gleiche Szene mit Speicher (Standard) und ohne (RCPARK_BOGEN_SPEICHER=0): oeffnungen_auto.json und bogen_gewaende.json byte-gleich.
  2 EINMAL      mit Speicher wird jedes Einzelfoto je Oeffnung hoechstens einmal dekodiert (ohne: mehrfach - Rot-Probe des alten Verhaltens).
  3 RUECKFALL   Ausschnitt viel zu klein (AUSSCHNITT_RAND 0,2 m): Karten verlassen den Ausschnitt -> volles Bild, Ergebnis trotzdem bitgleich.
  4 MASKE       _belegt (bitwise_or) == sum(2) > 0 auf Zufallsbild mit vielen Nullen.
rc 0 = alles gruen.
"""
import sys, os, json, shutil
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER); sys.path.insert(0, os.path.join(os.path.dirname(HIER), "tests"))
F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def lauf(BG, oa0, ff, fo, au_basis, name, speicher, zaehler):
    d = os.path.join(au_basis, name); os.makedirs(d, exist_ok=True); oa = os.path.join(d, "oeffnungen_auto.json"); shutil.copy(oa0, oa)
    os.environ["RCPARK_BOGEN_SPEICHER"] = "1" if speicher else "0"; zaehler.clear()
    rc = BG.main([oa, ff, "--aus", d])
    return rc, open(oa, "rb").read(), open(os.path.join(d, "bogen_gewaende.json"), "rb").read(), dict(zaehler)


def main():
    import cv2
    os.environ.setdefault("MINMM", "0.8"); os.environ.setdefault("SCALE", "87")
    import bogen_gewaende as BG
    if not hasattr(BG, "Ausschnitt"): print("FEHLER bogen_gewaende.Ausschnitt fehlt (jedes Einzelfoto wird je Messung neu dekodiert, WER176)"); return 1
    import test_bogen_fugen as TF
    soll, *_ = TF.fugen_soll()
    oa0, ff, fo, au = TF.ordner(soll)
    zaehler = {}; echt = cv2.imread

    def imread_zaehlen(p, *a, **k):
        if "_einzeln" in str(p): zaehler[os.path.basename(p)] = zaehler.get(os.path.basename(p), 0) + 1
        return echt(p, *a, **k)
    cv2.imread = imread_zaehlen
    try:
        alt = lauf(BG, oa0, ff, fo, au, "alt", False, zaehler)
        neu = lauf(BG, oa0, ff, fo, au, "neu", True, zaehler)
        print("1 bitgleich mit/ohne Speicher")
        pruef(alt[0] == neu[0] == 0, f"beide rc 0 (alt {alt[0]}, neu {neu[0]})")
        pruef(alt[1] == neu[1], "oeffnungen_auto.json byte-gleich")
        pruef(alt[2] == neu[2], "bogen_gewaende.json byte-gleich")
        x = json.loads(neu[1])["f00"]["oeffnungen"][0]
        pruef("gewaende_band" in x and "gewaende_fugen" in x, "Szene misst Band und Fugen (sonst prueft 1 nichts)")
        print("2 jedes Einzelfoto einmal dekodiert")
        pruef(neu[3] and max(neu[3].values()) == 1, f"mit Speicher je Foto {sorted(set(neu[3].values()))} Dekodierung(en) ({len(neu[3])} Fotos)")
        pruef(alt[3] and max(alt[3].values()) >= 2, f"Rot-Probe ohne Speicher: je Foto bis {max(alt[3].values()) if alt[3] else 0} Dekodierungen")
        print("3 Rueckfall auf volles Bild bei zu kleinem Ausschnitt")
        rand0 = BG.AUSSCHNITT_RAND; voll = []; echt_voll = BG.Ausschnitt.voll
        BG.Ausschnitt.voll = lambda self: (voll.append(1), echt_voll(self))[1]
        try:
            BG.AUSSCHNITT_RAND = 0.2
            BG.ausschnitt_fenster.__defaults__ = (0.2,)
            klein = lauf(BG, oa0, ff, fo, au, "klein", True, zaehler)
        finally:
            BG.AUSSCHNITT_RAND = rand0; BG.ausschnitt_fenster.__defaults__ = (rand0,); BG.Ausschnitt.voll = echt_voll
        pruef(len(voll) > 0, f"Karten ausserhalb des Ausschnitts -> {len(voll)} x volles Bild gelesen")
        pruef(klein[1] == alt[1] and klein[2] == alt[2], "trotzdem byte-gleich")
    finally:
        cv2.imread = echt; os.environ.pop("RCPARK_BOGEN_SPEICHER", None)
    print("4 Belegt-Maske")
    rng = np.random.default_rng(3); im = (rng.integers(0, 3, (300, 200, 3)) * rng.integers(0, 2, (300, 200, 1))).astype(np.uint8)
    pruef(np.array_equal(BG._belegt(im), im.sum(2) > 0) and (im.sum(2) == 0).any(), "_belegt == sum(2) > 0")
    print("FEHLER gesamt:", F)
    return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
