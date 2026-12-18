#!/usr/bin/env python3
"""test_kameras_wie_exakt.py - abweichungsfinder --kameras_wie FIXIERT DEN FOTOSATZ EXAKT (P0-C 18.12.2026).

Anlass: bestand/finder_fotosatz.json hat seit 16.12. (KET195) 176 Kameras (160 + 16 Handyfotos). Der Finder auf main nahm davon nur die Kameras, die
fotokanten_tor.kameras_waehlen noch liefert (`kams = [alle_k[k] for k in wl if k in alle_k]`) - die 16 Handykameras ohne SfM-Klasse fielen STILL weg
(Baseline 18.12.: 160 statt 176 gemessen). Mit klasse_nachtrag (1217y) liefert der Pool sie wieder -> 176. Zwei Laeufe mit "demselben" Satz massen
also verschiedene Fotos, ohne dass es ein Werkzeug meldete (nur kurzkette.finder_liste prueft nachtraeglich; messnachweis/gepaart_messen/abweichung_rauschen nicht).
Regel: fehlt eine Satzkamera im Kamerapool, gibt der Finder KEIN URTEIL (rc 2) und nennt die fehlenden - nie ein geschrumpfter Satz.
  A) Satz mit einer Kamera, die es nicht gibt -> rc 2, Ausgabe nennt 'KAMERAS_WIE UNVOLLSTAENDIG' und die Nummer.
  B) Gegenprobe: vollstaendiger Satz -> rc 0, kamera_liste == Satz (Reihenfolge des Satzes).
Aufruf: tools/py tools/test_kameras_wie_exakt.py   (CPU, synthetisch)"""
import sys, os, json, math, io, contextlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichung_fuss_koerper as TF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def lauf(sz, name, satz):
    import trimesh
    p = os.path.join(sz["tmp"], "modelle", "stl", name + ".stl"); trimesh.util.concatenate(TF.relief_wand()).export(p)
    fp = os.path.join(sz["tmp"], name + "_satz.json"); json.dump(satz, open(fp, "w"))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = AF.main([sz["op"], "--stl", p, "--root", sz["tmp"], "--aus", os.path.join(sz["tmp"], "aus"), "--name", name, "--kameras", "0", "--breite", "400",
                      "--seg_dir", sz["sd"], "--wolke", "aus", "--elemente", "aus", "--bilder", "0", "--kameras_wie", fp])
    j = os.path.join(sz["tmp"], "aus", name, "abweichungen.json")
    return rc, buf.getvalue(), (json.load(open(j)) if os.path.exists(j) else None)


def main():
    tmp = __import__("pfade").temp_ordner(prefix="kam_wie_")
    kams = [(np.array([40 * math.cos(a), 40 * math.sin(a), 6.0]), (0, 0, 8.0), f"k{i}") for i, a in enumerate(np.radians((150, 180, 210)))]
    sz = TF.szene(tmp, "K", TF.relief_wand(), kams)
    rc, out, _ = lauf(sz, "luecke", ["k0", "geist7", "k2"])
    pruef(rc == 2 and "KAMERAS_WIE UNVOLLSTAENDIG" in out and "geist7" in out,
          f"A) Satzkamera fehlt im Pool -> rc 2 + Meldung (rc {rc}, Zeile: {[z for z in out.splitlines() if 'KAMERAS' in z.upper()][:2]})")
    rc, out, J = lauf(sz, "voll", ["k2", "k0", "k1"])
    pruef(rc == 0 and J and J.get("kamera_liste") == ["k2", "k0", "k1"], f"B) Gegenprobe voller Satz -> rc 0, kamera_liste = Satz (rc {rc}, {J and J.get('kamera_liste')})")
    print(f"test_kameras_wie_exakt: {len(F)} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
