#!/usr/bin/env python3
"""test_loch_dunkel_farbton.py - P-W 16.12.2026 (Kurzkette kurz_20261216_170815, Bestand-Tor rot: Schlitz f03 West u +0,93 z 18,2 'fehlt gegenueber Bestand').

KLASSE: Der Farbton-Ausschluss in loch_gewaende.loch_messen ("dunkle Zellen mit >= halbem Gewaende-Farbanteil sind beschattetes Gewaende, nicht Loch", f04-Portal)
wirkte auch dort, wo das Loch selbst den Steinfarbton traegt (Lichtschlitz in Sandsteinlaibung: L 6-8, a/b-Projektion 3-10 bei Gewaende-Chroma 11,7). Die Werte des
Lochs liegen dann um die Schwelle 0,5 x Chroma verteilt -> der Ausschluss zerlegt EIN gleichfoermig schwarzes Loch in Stuecke; die groesste Komponente (0,08 x 0,20 m)
ersetzte die Zone aus 14/14 Einzelfotos (0,14 x 1,00 m). Echtes Wandbild: Lab-Profil des Schlitzes L 5,9-9,0 durchgehend.

Fix (generisch): ausgeschlossen wird nur, wenn der Farbton der dunklen Zellen ZWEI Gruppen bildet (Otsu, Abstand der Mediane >= derselben Schwelle 0,5 x Chroma) -
beschattete Laibung neben dunklem Tuerblatt (Fall 3 in test_loch_gewaende.py) bleibt ausgeschlossen, ein einheitlich steinfarbenes Loch bleibt ganz.
LOCH_FARBTON_GRUPPEN=0 = alter Stand (ROT-Probe).
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_loch_dunkel_farbton.py   rc 0 = gruen."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loch_gewaende as LG

F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


TESTBILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "testdaten", "wandbild_f03_schlitz_z18_kurz1216.png")
# Ausschnitt des echten feinen Wandbilds ortho_f03_fein.png (Lauf kurz_20261216_170815, Zelle 0,01 m): linke obere Ecke u -0.3953, z 20.001


def bild():
    import cv2
    im = cv2.imread(TESTBILD); return im, LG.Raster(-0.39529150726394846, 20.000999999999998, 0.01, im.shape[0], im.shape[1])


def main():
    im, R = bild(); zone = [0.825, 0.965, 17.811, 18.811]
    for env, soll_ganz in (("0", False), ("1", True)):
        os.environ["LOCH_FARBTON_GRUPPEN"] = env
        e = LG.loch_messen(im, R, zone); L = e.get("loch") or {}
        h = (L.get("z1", 0) - L.get("z0", 0)) if L else 0.0
        print(f"LOCH_FARBTON_GRUPPEN={env}: Loch {L.get('u0')}..{L.get('u1')} z {L.get('z0')}..{L.get('z1')} (Hoehe {h:.2f} m) {e.get('fehler', '')}")
        if soll_ganz:
            pruef(abs(h - 0.90) <= 0.04, f"Schlitz mit steinfarbenem Inneren bleibt ganz: Hoehe {h:.2f} m (soll 0,90 +-0,04: Lab-Profil des Wandbilds L < 10 von z 17,85 bis 18,75)")
            pruef(L and abs(L["u0"] - 0.85) <= 0.03 and abs(L["u1"] - 0.96) <= 0.03, f"Breite aus dem Loch: u {L.get('u0')}..{L.get('u1')} (soll 0,85..0,96)")
        else:
            print(f"  (ROT-Probe alter Stand: Hoehe {h:.2f} m - {'zerlegt wie im Lauf' if h < 0.8 else 'NICHT zerlegt, Probe zeigt den Fehler nicht'})")
            pruef(h < 0.8, "ROT-Probe: alter Stand zerlegt den Schlitz (sonst beweist der Test nichts)")
    os.environ.pop("LOCH_FARBTON_GRUPPEN", None)
    print("ERGEBNIS:", "alle Pruefungen bestanden" if F == 0 else f"{F} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
