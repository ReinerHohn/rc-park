#!/usr/bin/env python3
"""test_fenster_tiefe_eingang.py - der Bauplan-Fensterblock beginnt IMMER mit der Erkennerliste der Stufe 'fenster', nie mit seiner eigenen (alt gefilterten)
Ausgabe (07.12.2026, Befund TOR130), < 10 s, nur CPU.

Befund (Schwabentor-1122 Sued, Fenster u -0,64..0,34 z 23,1..24,6, Erkenner 6 Stimmen): der Vollauf 10:30 (stand_20261207_103053) lief mit dem alten
fenster_tiefe_tor (Bezug = Fassadentiefe) -> 'VERWORFEN: etwas steht davor'. TOR119 (16:xx) maß gegen die Wand am Ort -> 'bleibt'. Kurzkette 162909 startete
'ab fenster' (frische Erkennerliste) -> Fenster da. Kurzketten 181903/192942/202847 starteten 'ab bauplan': fenster_auto.json des Stands war schon die ENDLISTE
des Bauplanblocks (Fenster weg, Schlitz-Eintraege drin); fenster_tiefe_tor kopierte sie als 'Eingang' nach fenster_auto_roh.json und filterte weiter ->
der Fix konnte das verlorene Fenster nie zurueckholen; der Bestandswaechter schob es auf 'schlitze_wandbild: zu gross' (naechste Verwurfzeile).
Klasse: in-place-Filterkette ohne festen Eingang - eine Filterstufe, die ihre eigene Ausgabe wieder liest, ist nicht idempotent gegen Codeaenderungen
(was eine fruehere Codefassung verwarf, bleibt verworfen). Fix: fenster_tiefe_tor erkennt eine schon verarbeitete Liste (Marke 'bauplan_stufe' je Fassade
oder Eintraege mit Quelle einer Bauplan-Fensterstufe) und nimmt dann die unverarbeitete Rohliste fenster_auto_roh.json (die Erkennerliste); ohne solche
Rohliste WARNUNG (sichtbar, nie still).
Faelle (synthetische Szene wie test_fenster_tiefe_lokalwand, Fenster A bleibt beim heutigen Tor, Feld B wird verworfen):
  1  Eingang = alte Endliste (A fehlt, Schlitz-Eintrag drin), roh = Erkennerliste [A, B]   -> A wieder da, B weg, Schlitz-Eintrag nicht doppelt, roh unveraendert
  2  Eingang = eigene Ausgabe mit leerer Fassade (Marke, keine Eintraege), roh = [A, B]       -> A wieder da
  3  Eingang = frische Erkennerliste (Stufe 'fenster' lief neu) [A], alte roh [B]             -> frische Liste gilt, roh = frische Liste
  4  Eingang verarbeitet, keine Rohliste                                                      -> rc 0, WARNUNG im Log
ROT-PROBE: vor dem Fix fehlt A in Fall 1 und 2."""
import sys, os, json, subprocess, shutil, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
import cv2

F = 0
def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1

T = temp_ordner("test_fenster_tiefe_eingang_"); au = os.path.join(T, "audit"); fo = os.path.join(T, "fassade")
for p_ in (au, fo): os.makedirs(p_, exist_ok=True)
U0, Z1, C, H, W = -6.0, 14.0, 0.04, 350, 300
WAND, SAND, DUNKEL = (200, 205, 212), (95, 108, 165), (25, 25, 30)
im = np.zeros((H, W, 3), np.uint8); im[:] = WAND
px = lambda u, z: (int(round((u - U0) / C)), int(round((Z1 - z) / C)))
def kasten(u0, u1, z0, z1, farbe):
    a, b = px(u0, z1), px(u1, z0); cv2.rectangle(im, a, b, farbe, -1)
WW, WORT = -0.30, -0.20
w = np.full((H, W), WW, np.float32); g = np.ones((H, W), bool)
def tiefe(u0, u1, z0, z1, wert):
    a, b = px(u0, z1), px(u1, z0); w[a[1]:b[1], a[0]:b[0]] = wert
tiefe(-6.0, 6.0, 6.0, 14.0, WORT)
kasten(-4.6, -3.3, 9.8, 11.4, SAND); kasten(-4.4, -3.5, 10.0, 11.2, DUNKEL); tiefe(-4.3, -3.6, 10.1, 11.1, WORT - 0.14)     # A: Fenster (Nische am Ort)
kasten(-1.0, 0.2, 10.0, 11.6, SAND); kasten(-0.9, 0.1, 10.1, 11.5, WAND)                                                  # B: helles Feld, keine Nische
rng = np.random.default_rng(1); im = np.clip(im.astype(int) + rng.integers(-3, 4, im.shape), 0, 255).astype(np.uint8)
cv2.imwrite(os.path.join(fo, "ortho_f00.png"), im)
json.dump(dict(fassaden=[dict(id="f00", raster=dict(u0=U0, z1=Z1, nu=W, nz=H, zelle=C))]), open(os.path.join(fo, "fassaden.json"), "w"))
np.savez(os.path.join(fo, "tiefe_f00.npz"), w=w, gut=g, sicher=g.astype(np.float32), zelle=C, u0=U0, z1=Z1, fenster_m=0.44)
json.dump(dict(wand_versatz_m=WW), open(os.path.join(fo, "vorbauten_f00.json"), "w"))
json.dump(dict(fassaden={"f00": dict(elemente=[])}), open(os.path.join(fo, "elemente.json"), "w"))
KA = dict(u0=-4.45, u1=-3.45, z0=9.95, z1=11.25, teiler=[], kaempfer=None, scheiben=1, stimmen_min=6, sprossen=[])
KB = dict(u0=-1.0, u1=0.2, z0=10.0, z1=11.6, teiler=[], kaempfer=None, scheiben=1, stimmen_min=3, sprossen=[])
SCHLITZ = dict(u0=3.0, u1=3.3, z0=12.0, z1=12.8, quelle="schlitze_wandbild: dunkle kleine Komponente im Wandbild", loch=dict(u0=3.0, u1=3.3, z0=12.0, z1=12.8))
FA, ROH = os.path.join(au, "fenster_auto.json"), os.path.join(au, "fenster_auto_roh.json")
liste = lambda fen, **x: {"f00": dict(o=[0, 0], d=[1, 0], n=[0, 1], fenster=fen, fotos=[], **x)}
def lauf():
    r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "fenster_tiefe_tor.py"), FA, fo, "--fein", fo], capture_output=True, text=True)
    return r, json.load(open(FA))["f00"]["fenster"]
da = lambda FE, k: sum(abs(q["u0"] - k["u0"]) < 1e-6 and abs(q["z0"] - k["z0"]) < 1e-6 for q in FE)

# 1: alte Endliste des Bauplanblocks als Eingang
json.dump(liste([SCHLITZ]), open(FA, "w")); json.dump(liste([KA, KB]), open(ROH, "w")); roh0 = open(ROH).read()
r, FE = lauf(); pruef(r.returncode == 0, f"1 rc 0 {r.stderr[-300:]}")
pruef(da(FE, KA) == 1, f"1 Fenster A aus der Erkennerliste wieder da (Eingang war die alte Endliste ohne A): {[(q['u0'], q['z0']) for q in FE]}")
pruef(da(FE, KB) == 0 and da(FE, SCHLITZ) == 0, "1 Feld B verworfen, Schlitz-Eintrag der alten Endliste nicht als Eingang (kommt aus schlitze_wandbild neu)")
pruef(open(ROH).read() == roh0, "1 Rohliste nicht mit der verarbeiteten Liste ueberschrieben")
pruef("Rohliste" in r.stdout, f"1 Log nennt den Wechsel auf die Rohliste: {r.stdout[-300:]}")

# 2: eigene Ausgabe (Marke) mit leerer Fassade - die alte Codefassung hatte A verworfen
J = json.load(open(FA)); J["f00"]["fenster"] = []; json.dump(J, open(FA, "w"))
r, FE = lauf(); pruef(r.returncode == 0 and da(FE, KA) == 1, f"2 leere Fassade mit Marke -> Rohliste, A wieder da: {[(q['u0'], q['z0']) for q in FE]}")

# 3: Stufe 'fenster' lief neu -> frische Erkennerliste ohne Marke gilt, alte roh wird ersetzt
json.dump(liste([KA]), open(FA, "w")); json.dump(liste([KB]), open(ROH, "w"))
r, FE = lauf(); pruef(r.returncode == 0 and da(FE, KA) == 1 and da(FE, KB) == 0, f"3 frische Liste gilt: {[(q['u0'], q['z0']) for q in FE]}")
pruef(da(json.load(open(ROH))["f00"]["fenster"], KA) == 1, "3 Rohliste = frische Erkennerliste")

# 4: verarbeitet, keine Rohliste -> sichtbar warnen
os.remove(ROH); json.dump(liste([SCHLITZ]), open(FA, "w"))
r, FE = lauf(); pruef(r.returncode == 0 and "WARNUNG" in r.stdout, f"4 keine Rohliste -> WARNUNG: {r.stdout[-300:]}")
shutil.rmtree(T, ignore_errors=True)
print("FEHLER: %d" % F if F else "alle Pruefungen bestanden"); sys.exit(1 if F else 0)
