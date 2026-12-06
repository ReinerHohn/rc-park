#!/usr/bin/env python3
"""test_bestand_ersetzt_widerlegt.py - Bauteil-Waechter: widerlegtes Bestands-'Loch' mit Kopf an seiner Stelle = ERSETZT, nicht 'fehlt' (07.12.2026), < 3 s, nur CPU.

Anlass: Kurzkette int-integration-1206c (53e377227) ROT 'BAUTEIL fenster f00 (Nord, u -2.73, z 34.55) fehlt gegenueber Bestand' (ebenso u +3.07, f01 u -3.05):
die Bestands-'Fenster' waren Konsolen-Koepfe mit nur ANGENOMMENER Lochtiefe; linien_bauteile hat sie per Umriss/Parallaxe widerlegt (fenster_widerlegt) und
baut an ihrer Stelle Balkenkoepfe. Proben:
  1. Bestand-Fenster + Widerlegungsbeleg + Kopf an der Stelle -> nicht 'fehlt', Zeile 'ersetzt durch balkenkopf ..., Beleg: ...', kein ROT.
  2. Gegenprobe ohne Widerlegungsbeleg (Kopf steht da) -> bleibt ROT 'fehlt gegenueber Bestand'.
  3. Gegenprobe Beleg da, aber kein Bauteil an der Stelle (Kopf 1 m daneben) -> bleibt ROT.
  4. Gegenprobe Beleg trifft ein ANDERES Fenster -> bleibt ROT.
  5. bauteile_lesen liest gebaute Koepfe je Kopf aus linien_auto.json (Reihe mit 2 u-Werten -> 2 Bauteile 'balkenkopf').
"""
import os, sys, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bauteil_bestand_waechter as BW
from pfade import temp_ordner

F = []
def pruef(ok, t):
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F.append(t)


LOCH = dict(familie="fenster", fassade="f00", seite="Nord", u0=-2.89, u1=-2.55, z0=34.26, z1=34.84, quelle="fenster_bau.json")
BELEG = ("f00", dict(u0=-2.886, u1=-2.566, z0=34.295, z1=34.805), "Balkenkopf u -2.74 steht vor: Umriss d +0.350 +- 0.028 aus 5 Fotos")


def kopf(du=0.0):
    return dict(familie="balkenkopf", fassade="f00", seite="Nord", u0=-2.90 + du, u1=-2.58 + du, z0=34.25, z1=34.64, quelle="linien_auto.json")


def main():
    V = BW.vergleichen([LOCH], [kopf()], widerlegt=[BELEG])
    pruef(not V["rot"] and len(V.get("ersetzt") or []) == 1 and "ersetzt durch balkenkopf" in V["ersetzt_zeilen"][0] and "Beleg: Balkenkopf" in V["ersetzt_zeilen"][0],
          f"1. widerlegtes Loch, Kopf an der Stelle -> ersetzt, kein ROT: rot {V['rot']} ersetzt {V.get('ersetzt_zeilen')}")
    V = BW.vergleichen([LOCH], [kopf()], widerlegt=[])
    pruef(len(V["rot"]) == 1 and "fehlt gegenueber Bestand" in V["rot"][0], f"2. ohne Widerlegungsbeleg -> ROT bleibt: {V['rot']}")
    V = BW.vergleichen([LOCH], [kopf(du=1.0)], widerlegt=[BELEG])
    pruef(len(V["rot"]) == 1, f"3. Beleg, aber kein Bauteil an der Stelle -> ROT bleibt: {V['rot']}")
    V = BW.vergleichen([LOCH], [kopf()], widerlegt=[("f00", dict(u0=2.89, u1=3.24, z0=34.3, z1=34.8), "anderes Fenster")])
    pruef(len(V["rot"]) == 1, f"4. Beleg fuer ein anderes Fenster -> ROT bleibt: {V['rot']}")
    td = temp_ordner("test_bestand_ersetzt_"); au = os.path.join(td, "audit"); os.makedirs(au)
    json.dump(dict(fassaden=dict(f00=dict(n=[0.9996, 0.03], bauteile=[], fenster_widerlegt=[dict(BELEG[1], grund=BELEG[2])],
                                          balkenkoepfe=[dict(u=[-2.74, 3.04], b=0.32, z0=34.25, z1=34.64, ausladung=0.36)]))), open(os.path.join(au, "linien_auto.json"), "w"))
    L, ok = BW.bauteile_lesen(au, {"+x": "Nord"}); K = [b for b in L if b["familie"] == "balkenkopf"]
    pruef(len(K) == 2 and abs(K[0]["u0"] + 2.90) < 1e-6 and K[0].get("ausladung") == 0.36, f"5. Koepfe je Kopf gelesen: {K}")
    W = BW.widerlegungen_lesen(au)
    pruef(len(W) == 1 and W[0][0] == "f00" and "Umriss" in W[0][2], f"5b. Widerlegungsbeleg gelesen: {W}")
    V = BW.vergleichen([LOCH], L, widerlegt=W)
    pruef(not V["rot"] and len(V["ersetzt"]) == 1, f"5c. Ende-zu-Ende aus Dateien -> ersetzt: {V.get('ersetzt_zeilen')}")
    print(f"test_bestand_ersetzt_widerlegt: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
