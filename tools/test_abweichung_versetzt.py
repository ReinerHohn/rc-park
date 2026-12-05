#!/usr/bin/env python3
"""test_abweichung_versetzt.py - abweichungsfinder.versetzt_zusammen: 'versetzt' nur fuer DIESELBE Kante (Fleck 1204j#2, 05.12.2026).

Befund: Lauf 1204j meldete #2 'versetzt' Sued z 37,4 (S 4,84, 43 Fotos). Roh waren es ZWEI Befunde: fehlt_kante z 37,4 (Traufe, Ausdehnung 5,4 m,
S 1,00, 17 Fotos) und zuviel_kante z 31,4 (Uhrbereich z 22,6-37, Ausdehnung 16,6 m, S 3,84, 43 Fotos), Mittenabstand 6,0 m. Die alte Regel
(Abstand <= 1,5 x BUENDEL_M + 0,25 x (Summe der Ausdehnungen)) liess den GROSSEN Befund jeden kleinen in seiner Reichweite schlucken; Ort/Kasten kamen
vom kleinen, Schwere/Fotos vom grossen -> die Arbeitsliste schickt den Agenten an die falsche Stelle (Klasse: Paarung skaliert mit der groesseren
Ausdehnung, gilt fuer jede Seite/jedes Objekt; in 1204j 4 von 15 Paaren).
Regel: gleiche Kante versetzt = Mittenabstand <= 1,5 x BUENDEL_M + 0,5 x KLEINERE Ausdehnung; je fehlt_kante der NAECHSTE passende Partner;
der versetzt-Befund traegt den Vereinigungskasten beider Teile und die nach Schwere gewichtete Mitte.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_versetzt.py   (< 5 s, CPU)
"""
import sys, os, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def bef(art, mitte, aus, schwere, fotos):
    return dict(art=art, mitte=list(mitte), ausdehnung_m=aus, schwere=schwere, fotos=list(fotos), n_fotos=len(fotos), n_sichtbar=len(fotos), _flecken=[{}])


# (a) Fall 1204j#2 (Werte aus dem Lauf): kleiner fehlt_kante an der Traufe, grosser zuviel_kante im Uhrbereich 6 m tiefer -> zwei Befunde
fk = bef("fehlt_kante", (-8.29, 18.34, 37.37), 5.44, 1.002, ["a%d" % i for i in range(17)])
zk = bef("zuviel_kante", (-7.89, 18.14, 31.37), 16.65, 3.841, ["b%d" % i for i in range(43)])
r = AF.versetzt_zusammen([copy.deepcopy(fk), copy.deepcopy(zk)])
arten = sorted(b["art"] for b in r)
pruef(arten == ["fehlt_kante", "zuviel_kante"], f"(a) 1204j#2: fehlt_kante z 37,4 (5,4 m) + zuviel_kante z 31,4 (16,6 m), 6 m auseinander -> getrennt, ist {arten}")
z = {b["art"]: b for b in r}
if "zuviel_kante" in z:
    pruef(abs(z["zuviel_kante"]["mitte"][2] - 31.37) < 1e-6 and abs(z["zuviel_kante"]["schwere"] - 3.841) < 1e-6,
          "(a) Schwere 3,84 bleibt am Ort ihres Flecks (z 31,4), nicht an der Traufe z 37,4")

# (b) Gegenprobe echte Versetzung: zwei gleich lange Kanten 1,1 m auseinander -> ein Befund 'versetzt', Schwere summiert, Gegenstueck gesetzt
r = AF.versetzt_zusammen([bef("fehlt_kante", (3.3, 16.1, 30.2), 4.48, 0.95, ["a", "b", "c"]), bef("zuviel_kante", (3.3, 16.9, 31.0), 1.2, 0.25, ["c", "d"])])
pruef(len(r) == 1 and r[0]["art"] == "versetzt" and abs(r[0]["schwere"] - 1.2) < 1e-6 and r[0].get("gegenstueck") == [3.3, 16.9, 31.0] and r[0]["n_fotos"] == 4,
      f"(b) echte Versetzung 1,1 m -> 1 Befund versetzt, S 1,2, 4 Fotos, ist {[(b['art'], b['schwere']) for b in r]}")

# (c) naechster Partner: fehlt_kante hat zwei passende zuviel_kante -> paart mit dem naeheren, der fernere bleibt eigener Befund
r = AF.versetzt_zusammen([bef("fehlt_kante", (0, 0, 10), 3.0, 1.0, ["a"]), bef("zuviel_kante", (0, 0, 12.0), 3.0, 0.5, ["b"]),
                          bef("zuviel_kante", (0, 0, 10.5), 3.0, 0.4, ["c"])])
v = [b for b in r if b["art"] == "versetzt"]
pruef(len(v) == 1 and v[0].get("gegenstueck") == [0, 0, 10.5] and any(b["art"] == "zuviel_kante" and b["mitte"][2] == 12.0 for b in r),
      "(c) fehlt_kante paart mit dem NAECHSTEN zuviel_kante (z 10,5), z 12 bleibt eigener Befund")

# (d) Ort des versetzt-Befunds = beide Teile: Kasten = Vereinigung, Mitte nach Schwere gewichtet (Nachrechnung 1204j: grosser Uhrbereich z 22,6-37
#     paarte mit kleiner fehlt_kante z 33 und meldete nur deren Kasten)
a_ = bef("fehlt_kante", (0, 0, 33.0), 3.0, 1.0, ["a"]); a_["kasten"] = [[-0.5, -1, 32.5], [0.5, 1, 33.5]]
b_ = bef("zuviel_kante", (0, 0, 31.0), 16.0, 3.0, ["b"]); b_["kasten"] = [[-0.4, -4, 22.6], [0.4, 4, 37.0]]
r = AF.versetzt_zusammen([a_, b_])
pruef(len(r) == 1 and r[0]["kasten"] == [[-0.5, -4, 22.6], [0.5, 4, 37.0]] and abs(r[0]["mitte"][2] - 31.5) < 1e-6,
      f"(d) versetzt: Kasten = Vereinigung beider, Mitte z 31,5 (Schwere-gewichtet), ist {r[0].get('kasten')} {r[0].get('mitte')}")

print(f"test_abweichung_versetzt: {len(F)} Fehler")
sys.exit(1 if F else 0)
