#!/usr/bin/env python3
"""test_bauteil_waechter_linien_relief.py - Bauteil-Waechter (tools/bauteil_bestand_waechter.py) fuer LINIEN-Bauteile und RELIEF-Flaeche je Wand (29.11.2026), < 2 s, CPU.

Anlass Kette schwabentor-1122 1129a -> 1129b (Zahlen aus audit/linien_auto.json und elemente.json):
  Nord f00: zwei Gesimse (z 27,93-28,07 Ausladung 0,14; z 26,89-27,81 Ausladung 0,27, Hoehe 0,92) -> eines (z 27,70-27,98, 0,15, Hoehe 0,28).
  Sued w01: 'Relief w01_foto.npz hinter Vorbau' Tiefensprung belegt 0,98 -> 0,0 m2.
  1. ROT: Gesims z 27,93 fehlt; Gesims z 26,89 Hoehe 0,92 -> 0,28 (unter die Haelfte) -> ROT 'Hoehe'.
  2. ROT: Relief w01_foto 0,98 -> 0,0 m2 belegt (unter die Haelfte, Abfall >= RELIEF_MIN_M2).
  3. GRUEN: gleiche Linien, 3 cm verschoben, Ausladung 0,27 -> 0,22 (> Haelfte), Relief 0,98 -> 0,80 -> rc 0.
  4. Neue Linie (Band z 5,7 Ausladung 0,75) ist 'neu', nicht rot; kleines Relief 0,06 -> 0,0 nicht rot (unter RELIEF_MIN_M2).
"""
import os, sys, json, io, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bauteil_bestand_waechter as BW
from pfade import temp_ordner

F = []
def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F.append(text)

N = [0.9996, 0.0297]
def lin(art, u0, u1, z0, z1, a): return dict(typ=art, art=art, u0=u0, u1=u1, z0=z0, z1=z1, ausladung=a)
GUT_L = [lin("gesims", -4.27, 6.15, 27.929, 28.067, 0.137), lin("gesims", -6.02, 6.15, 26.891, 27.808, 0.271)]
GUT_R = [("Relief w01_foto.npz hinter Vorbau", 0.98), ("Feinrelief mono w01_mono_q.npz", 1.96), ("Relief w03_voll.npz hinter Vorbau", 0.06)]


def stand(od, linien, relief):
    au = os.path.join(od, "audit"); os.makedirs(au, exist_ok=True)
    json.dump(dict(fassaden=dict(f00=dict(n=N, bauteile=linien))), open(os.path.join(au, "linien_auto.json"), "w"))
    json.dump([dict(seite="wand", element=f"{k}: 1.0 m2 ohne Kantenbeleg auf Wandniveau, {v} m2 Tiefensprung belegt") for k, v in relief], open(os.path.join(od, "elemente.json"), "w"))
    return au


def lauf(op, au):
    q = io.StringIO()
    with contextlib.redirect_stdout(q): rc = BW.main([op, "--audit", au])
    return rc, [l for l in q.getvalue().splitlines() if "ROT" in l], q.getvalue()


def main():
    td = temp_ordner("test_bw_linien_"); od = os.path.join(td, "obj"); os.makedirs(od); op = os.path.join(od, "objekt.json")
    json.dump(dict(seiten_konvention={"+x": "Nord", "-x": "Sued"}), open(op, "w"))
    gut = stand(os.path.join(td, "gut"), GUT_L, GUT_R)
    with contextlib.redirect_stdout(io.StringIO()): BW.main([op, "--anlegen_aus", gut, "--audit", gut])
    B = json.load(open(os.path.join(od, "bestand", "bauteile.json")))
    pruef(sum(1 for b in B["bauteile"] if b["familie"] == "linie_gesims") == 2 and B.get("relief", {}).get("w01"), "Bestand traegt 2 Gesimse + Relief w01")
    # 1 + 2
    au = stand(od, [lin("gesims", -5.145, 5.48, 27.697, 27.979, 0.15), lin("band", -6.02, -1.52, 5.541, 6.134, 0.752)],
               [("Relief w01_foto.npz hinter Vorbau", 0.0), ("Feinrelief mono w01_mono_q.npz", 1.8), ("Relief w03_voll.npz hinter Vorbau", 0.0)])
    rc, rot, o = lauf(op, au)
    pruef(rc == BW.RC_ROT and any("linie_gesims f00" in l and "z 28.00" in l and "fehlt" in l for l in rot), "1. Gesims z 27,93-28,07 fehlt -> ROT: " + " | ".join(l[19:110] for l in rot if "gesims" in l))
    pruef(any("linie_gesims f00" in l and "Hoehe 0.92 -> 0.28" in l for l in rot), "1. Gesims Hoehe 0,92 -> 0,28 -> ROT")
    pruef(any("RELIEF w01" in l and "0.98 -> 0.00" in l for l in rot), "2. Relief w01_foto 0,98 -> 0,0 m2 -> ROT: " + " | ".join(l[19:120] for l in rot if "RELIEF" in l))
    pruef(not any("w03" in l for l in rot), "4. Relief w03 0,06 -> 0 (< RELIEF_MIN_M2) nicht rot")
    pruef(not any("linie_band" in l for l in rot) and "linie_band f00" in o, "4. neues Band = 'neu', nicht rot")
    # 3 GRUEN
    au = stand(od, [lin("gesims", -4.24, 6.15, 27.96, 28.10, 0.13), lin("gesims", -6.02, 6.15, 26.86, 27.78, 0.22)],
               [("Relief w01_foto.npz hinter Vorbau", 0.80), ("Feinrelief mono w01_mono_q.npz", 1.9), ("Relief w03_voll.npz hinter Vorbau", 0.05)])
    rc, rot, o = lauf(op, au)
    pruef(rc == 0 and not rot, f"3. leicht verschoben / Ausladung 0,27 -> 0,22 / Relief 0,98 -> 0,80 -> rc {rc} " + " | ".join(rot))
    import shutil; shutil.rmtree(td, ignore_errors=True)
    print(f"test_bauteil_waechter_linien_relief: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
