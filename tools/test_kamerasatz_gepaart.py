#!/usr/bin/env python3
"""test_kamerasatz_gepaart.py - gepaarte Foto-Tore (bestenliste_tor, aenderung_foto_tor) messen ALLE verglichenen Staende mit DEMSELBEN Kamerasatz (10.12.2026).

Anlass (Kurzketten int1210e kurz_20261210_030824 -> int1210f kurz_20261210_040357): rote Kante gesamt 718 -> 818 m, Regionen [-7.6,9.6,31.3] 34 -> 129 m,
[4.7,11.6,16.2] 26 -> 39 m, [3.0,21.2,29.4] 14 -> 34 m - Verdacht Kneif-Wirkungsgrenze. Gemessen: Geometrie an allen drei Stellen gleich (STL-Abstand <= 0,03 m,
Differenz ganzes Modell nur Treppenturm-Haube + Nordkonsole). Kreuzmessung: das Ergebnis folgt dem STL, nicht dem Messaufbau. Ursache: aenderung_foto_tor.umgebung
waehlt die Kameras am NEUEN STL (abweichungsfinder.kameras_mit_modell, Render-Probe Abdeckungsluecke >= ABDECK_ANTEIL 0,04); die Nahsicht
eigen__video_frames_VID20261123154247__vf_001 liegt an der Schwelle (030824 0,042 gewaehlt, 040357/022100 darunter, main1206d 0,040 gewaehlt) -> 161 statt 160
Kameras, ~100 m rote Kante Unterschied ohne Modellaenderung an diesen Stellen.
Klasse: "Messgeraet wechselt mit dem gemessenen Stand" (Methoden-Messpruefer messgeraet_wechsel) - ein Vergleich zweier Staende darf nicht mit je eigenem Kamerasatz
messen. Fix: Kamerasatz = Vereinigung der Wahl an allen verglichenen Modellen (neu + Referenzen), stabil gegen Schwellen-Kippen an EINEM Stand.
  U  kameras_vereinigen: Vereinigung nach Foto, ohne Doppelte, Reihenfolge nach nr.
  E  (--echt, ~ Minuten) echte STL: Kamerasatz fuer 030824 und 040357 gegen Referenz main1206d identisch (vorher 161 / 160).
Aufruf: tools/py tools/test_kamerasatz_gepaart.py [--echt]
Verwandt: tools/aenderung_foto_tor.py, tools/bestenliste_tor.py, tools/abweichungsfinder.py (kameras_mit_modell), tools/methoden_messpruefer.py.
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def main():
    print("test_kamerasatz_gepaart:")
    import aenderung_foto_tor as AT
    if not hasattr(AT, "kameras_vereinigen") or not hasattr(AT, "kameras_gepaart"):
        pruef(False, "U: aenderung_foto_tor.kameras_vereinigen/kameras_gepaart fehlen (Kamerasatz je Stand einzeln gewaehlt)")
    else:
        A = [dict(foto="a", nr=3), dict(foto="b", nr=1)]; B = [dict(foto="b", nr=1), dict(foto="c", nr=2)]
        v = AT.kameras_vereinigen([A, B])
        pruef([c["foto"] for c in v] == ["b", "c", "a"], f"U: Vereinigung nach Foto, Reihenfolge nr, ohne Doppelte ({[c['foto'] for c in v]})")
        pruef(AT.kameras_vereinigen([B, A]) and [c["foto"] for c in AT.kameras_vereinigen([B, A])] == [c["foto"] for c in v], "U: unabhaengig von der Reihenfolge der Staende")
        d_ = AT.kameras_vereinigen([[dict(foto="x.jpg", nr=5), dict(foto="x.jpg", nr=7)]])
        pruef(len(d_) == 2, f"U: gleicher Fotoname in zwei SfM-Teilmodellen (nr 5/7) = zwei Kameras ({len(d_)}) - Schluessel nr, nicht Foto")
    if "--echt" in sys.argv:
        R = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/"
        objp = R + "kurz_20261210_040357/repo/modelle/schwabentor-1122/objekt.json"
        ref = "/media/oem/rcdaten/rc-park_bestand/schwabentor-1122/bestenliste/main1206d_436da1599f43e900.stl"
        neu = [R + l + "/repo/modelle/stl/schwabentor-1122_1-87.stl" for l in ("kurz_20261210_030824", "kurz_20261210_040357")]
        if not all(os.path.isfile(p) for p in neu + [ref, objp]): pruef(False, "E: echte Eingaben fehlen (Platte?)")
        else:
            obj = json.load(open(objp)); root = os.path.dirname(os.path.dirname(os.path.dirname(objp))); mR, _ = AT.mesh_laden(ref, obj); S = []; E = []
            for p in neu:
                mN, _ = AT.mesh_laden(p, obj)
                e_, _, _ = AT.AF.kameras_mit_modell(objp, obj, root, 0, None, mN.bounds.T.copy(), mesh=mN); E.append(len(e_))
                if hasattr(AT, "kameras_gepaart"): k_, _ = AT.kameras_gepaart(objp, obj, root, 0, [mN, mR])
                else: k_ = e_
                S.append({(str(c.get("nr")), os.path.basename(str(c.get("foto")))) for c in k_})
            pruef(S[0] == S[1], f"E: Kamerasatz 030824 / 040357 gegen main1206d gleich ({len(S[0])} / {len(S[1])}, Unterschied {sorted(x[1] for x in S[0] ^ S[1])})")
            pruef(min(len(s) for s in S) >= max(E), f"E: gepaarter Satz verliert keine Kamera der Einzelwahl ({[len(s) for s in S]} >= Einzelwahl {E})")
    print(f"test_kamerasatz_gepaart: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
