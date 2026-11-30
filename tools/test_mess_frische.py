#!/usr/bin/env python3
"""test_mess_frische.py - MESS-ZWISCHENSTAENDE NUR WIEDERVERWENDEN, WENN IHRE EINGABEN GLEICH SIND (Befund UH1, 30.11.2026).

Anlass: tools/uhr_variante.py -> dreiervergleich.messen_alle nahm mess_<name>.json, sigma/ref.stl und die Zonen-Teile (teile/<name>/*.stl, teile/_vereinigt)
wieder, sobald die DATEI existierte ("raster: Messung vorhanden"). Seit 29.11. 21:26 entschied die Uhr-Stufe vektor/raster jeden Lauf auf derselben alten Messung
(F1 vektor 0.1736 / raster 0.1938 identisch in 1129d, 1130a, 1130b), obwohl die Messbauten neu waren.
KLASSE: Wiederverwendung nach Existenz statt nach Eingabe. Baustein: stufen_cache.frische_schluessel / frisch_oder_weg / merken (Inhalt-Hash der Eingaben +
Code-Stand + Parameter, Marke <ausgabe>.frische.json; ohne Marke = alter Stand = neu rechnen).
 M1 gleiche Eingabe -> Messung wiederverwendet (Cache wirkt weiter).
 M2 STL-Inhalt geaendert (gleicher Pfad, alte mtime wie shutil.copy2) -> neu gemessen, Zonen-Teile neu geschnitten, ref.stl erneuert.  (vor dem Fix ROT)
 M3 Fotosatz geaendert -> neu gemessen.
 M4 Bestand OHNE Marke (Stand vor dem Fix) -> neu gemessen, nicht still uebernommen.
 M5 Baustein: Code-Stand-Aenderung (andere Werkzeugliste) aendert den Schluessel; Datei/Ordner werden bei 'veraltet' entfernt.
Synthetisch (teil_fotoform und teile_ausschneiden durch Attrappen ersetzt), < 5 s.
"""
import sys, os, json, types, shutil, argparse
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_); sys.path.insert(0, os.path.join(H_, "versuche", "dreiervergleich_1128"))
from pfade import temp_ordner
import stufen_cache as SC
import dreiervergleich as DV

F_ = 0


def pr(ok, txt):
    global F_; F_ += (not ok); print(("OK   " if ok else "FEHL ") + txt)


T = temp_ordner("mess_frische_"); DV.R0 = T
os.makedirs(os.path.join(T, "modelle", "_dv_obj"), exist_ok=True); os.makedirs(os.path.join(T, "messprotokoll")); open(os.path.join(T, "messprotokoll", "K-f1.json"), "w").write('{"kamera": 1}')
json.dump({"stl": "x", "masstabelle": os.path.join(T, "masstabelle.json")}, open(os.path.join(T, "modelle", "_dv_obj", "objekt.json"), "w"))
MESS = []; SCHNITT = []


def fake_tf_main(arg):
    p = arg[arg.index("--stl") + 1]; fo = arg[arg.index("--fotos") + 1]; MESS.append((os.path.basename(p), fo))
    ref = open(os.path.join(arg[arg.index("--sigma_dir") + 1], "ref.stl"), "rb").read()
    return {"stl_inhalt": open(p, "rb").read().decode(), "ref": ref.decode(), "teil": open(os.path.join(arg[arg.index("--teile_dir") + 1], "uhr_f00.stl"), "rb").read().decode()}


def fake_schneiden(p, obj, Z, td):
    os.makedirs(td, exist_ok=True); SCHNITT.append(os.path.basename(p))
    for z in Z: open(os.path.join(td, z + ".stl"), "wb").write(b"TEIL-" + open(p, "rb").read())
    return len(Z)


sys.modules["teil_fotoform"] = types.SimpleNamespace(main=fake_tf_main); DV.BT.teile_ausschneiden = fake_schneiden
DV.stl_zusammen = lambda pp, ziel: open(ziel, "wb").write(b"|".join(open(q, "rb").read() for q in pp))
st = {"raster": os.path.join(T, "raster.stl"), "vektor": os.path.join(T, "vektor.stl")}
aus = os.path.join(T, "dv"); A = argparse.Namespace(aus=aus, vereinigt_aus=None, sigma_ref="raster", nur_messen=None, stoermaske="an", _objekt="obj")


def lauf(fotos=("f1", "f2")):
    MESS.clear(); SCHNITT.clear(); Z = {"uhr_f00": {"fotos": list(fotos)}}
    DV.messen_alle(A, "_dv_obj", Z, st)
    return {nm: json.load(open(os.path.join(aus, f"mess_{nm}.json"))) for nm in st}


def schreiben(nm, txt, mtime=1_000_000_000):
    open(st[nm], "wb").write(txt.encode()); os.utime(st[nm], (mtime, mtime))     # gleiche mtime wie shutil.copy2 eines alten Stands


schreiben("raster", "R1"); schreiben("vektor", "V1"); m1 = lauf()
pr(len(MESS) == 2 and m1["raster"]["stl_inhalt"] == "R1", f"M0 erster Lauf misst beide ({MESS})")
lauf(); pr(MESS == [] and SCHNITT == [], f"M1 gleiche Eingabe -> wiederverwendet (gemessen {MESS}, geschnitten {SCHNITT})")
schreiben("raster", "R2"); schreiben("vektor", "V2"); m2 = lauf()
pr(m2["raster"]["stl_inhalt"] == "R2" and m2["vektor"]["stl_inhalt"] == "V2", f"M2 neue STL (gleiche mtime) -> neu gemessen: raster {m2['raster']['stl_inhalt']} vektor {m2['vektor']['stl_inhalt']} (Soll R2/V2)")
pr(m2["raster"]["ref"] == "R2" and m2["raster"]["teil"] == "TEIL-R2", f"M2b ref.stl {m2['raster']['ref']} (Soll R2), Zonen-Teil {m2['raster']['teil']} (Soll TEIL-R2)")
lauf(("f1", "f3")); pr(sorted(MESS) == [("raster.stl", "f1,f3"), ("vektor.stl", "f1,f3")], f"M3 anderer Fotosatz -> neu gemessen ({MESS})")
for nm in st:
    for q in (os.path.join(aus, f"mess_{nm}.json"),): SC.marke_weg(q) if hasattr(SC, "marke_weg") else None
lauf(("f1", "f3")); pr(len(MESS) == 2, f"M4 Bestand ohne Frische-Marke -> neu gemessen ({len(MESS)} Messungen)")
open(os.path.join(T, "messprotokoll", "K-f1.json"), "w").write('{"kamera": 2}'); lauf(("f1", "f3"))
pr(len(MESS) == 2, f"M6 Kamera K-f1.json geaendert -> neu gemessen ({len(MESS)} Messungen)")
lauf(("f1", "f3")); pr(len(MESS) == 0, f"M6b danach unveraendert -> wiederverwendet ({len(MESS)})")
# M5 Baustein
if hasattr(SC, "frische_schluessel"):
    k1 = SC.frische_schluessel(ein=[st["raster"]], code=["teil_fotoform.py"], werte={"a": 1}); k2 = SC.frische_schluessel(ein=[st["raster"]], code=["stufen_cache.py"], werte={"a": 1})     # foto_diff/teil_fotoform importieren sich gegenseitig (gleiche 55 Dateien)
    k3 = SC.frische_schluessel(ein=[st["raster"]], code=["teil_fotoform.py"], werte={"a": 2})
    d_ = os.path.join(T, "ordner"); os.makedirs(d_); open(os.path.join(d_, "x"), "w").write("x"); SC.merken(d_, k1)
    ok_ = SC.frisch_oder_weg(d_, k1, "Probe") and not SC.frisch_oder_weg(d_, k3, "Probe") and not os.path.exists(d_)
    pr(k1 != k2 and k1 != k3 and ok_, f"M5 Schluessel haengt an Code-Stand und Werten; veralteter Ordner entfernt ({ok_})")
else: pr(False, "M5 stufen_cache.frische_schluessel fehlt")
print(f"FEHLER: {F_}"); sys.exit(1 if F_ else 0)
