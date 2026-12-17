#!/usr/bin/env python3
"""test_umriss_grund_abdeckung.py - Umriss-Messung nennt die ECHTE Ursache bei zu wenig Standpunkten + EXIF-Zeitzone mit NUL-Fuellbytes (17.12.2026), < 5 s, nur CPU.

Aufruf: tools/py tools/test_umriss_grund_abdeckung.py   (rc 0 = gruen, rc 1 = Fehler)
Befund (maschinell, TOR186/187/102 Dauer-Rot f03 West Kasten z 34; Doku/projekt/pipeline/foto_reichen_f03_f04_1217.md): kopf_umriss meldete
"nur 1 Standpunkte mit bekanntem Licht (< 3)", obwohl 33 von 37 Einzelorthos im Kasten-Fenster KEINE Pixel hatten (Ursache Abdeckung, nicht Licht).
Klasse: Sammelgrund verschluckt die Filterstufe, an der die Fotos verloren gingen (stiller Eingabeverlust mit falschem Etikett).
Proben: (1) 5 Standpunkte mit Sonne, 4 decken das Fenster nur zur Haelfte -> Grund nennt Abdeckung + Zahlen (Kandidaten, volle Abdeckung, Licht);
(2) 5 Standpunkte voll abgedeckt, 4 ohne Aufnahmezeit -> Grund nennt Licht, nicht Abdeckung; (3) schatten.exif_offset liest "+01:00\\x00\\x00\\x00"
(Handy-EXIF) und Bytes; (4) sonne_je_foto auf einem JPEG mit NUL-gefuelltem OffsetTimeOriginal -> zeit_quelle "EXIF OffsetTime +01:00", keine ANNAHME.
"""
import sys, os, json, tempfile, datetime as dt, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import linien_bauteile as L
F_ = 0


def pruef(ok, t):
    global F_; print(("  ok     " if ok else "  FEHLER ") + t); F_ += not ok


c = 0.01; rast = (0.0, 12.0, c); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0])
BOX = (5.85, 6.20, 6.00, 6.50)


def ortho(halb=False):
    g = np.full((1200, 1200), 200, np.uint8)
    u0, u1, z0, z1 = BOX; g[int((12 - z1) / c):int((12 - z0) / c), int(u0 / c):int(u1 / c)] = 40
    if halb: g[:int((12 - 6.25) / c), :] = 0                       # obere Haelfte des Fensters ohne Pixel (Foto deckt nicht)
    return g


Cs = [(0.0, -8.0, 1.5), (3.0, -8.0, 1.5), (6.0, -8.0, 1.5), (9.0, -8.0, 1.5), (12.0, -8.0, 1.5)]
sonne = {f"p{i}": dict(v=[0.3, -0.6, 0.5], licht="sonne", zeit_quelle="test", sitzung=i) for i in range(5)}

# (1) Abdeckung fehlt
fotos = [(f"p{i}", ortho(halb=i > 0), C) for i, C in enumerate(Cs)]
U = L.kopf_umriss(fotos, rast, Fw, 0.0, BOX, sonne, 0.008)
g = U.get("grund") or ""; print("   grund:", g)
pruef(U.get("d") is None, "(1) kein Wert bei 1 voll abgedecktem Standpunkt")
pruef("Abdeckung" in g, "(1) Grund nennt Abdeckung als Ursache")
z = U.get("zaehlung") or {}
pruef(z.get("kandidaten") == 5 and z.get("abdeckung_voll") == 1 and z.get("standpunkte_licht") == 1, f"(1) Zaehlung Kandidaten 5 / volle Abdeckung 1 / Standpunkte mit Licht 1: {z}")
pruef("bekanntem Licht" not in g.split(";")[0], "(1) Hauptursache nicht 'Licht'")

# (2) Licht fehlt
so2 = {k: (v if k == "p0" else dict(v=None, licht="ohne_zeit", zeit_quelle="ohne EXIF-Zeit", sitzung=int(k[1:]))) for k, v in sonne.items()}
fotos = [(f"p{i}", ortho(), C) for i, C in enumerate(Cs)]
U = L.kopf_umriss(fotos, rast, Fw, 0.0, BOX, so2, 0.008)
g = U.get("grund") or ""; print("   grund:", g); z = U.get("zaehlung") or {}
pruef(U.get("d") is None and "Licht" in g and "Abdeckung" not in g.split(";")[0], "(2) Licht-Mangel heisst Licht")
pruef(z.get("abdeckung_voll") == 5 and z.get("standpunkte_abdeckung") == 5 and z.get("standpunkte_licht") == 1, f"(2) Zaehlung: {z}")

# (3) exif_offset
import schatten as SCH
for roh, soll in (("+01:00\x00\x00\x00", 60), (b"+02:00\x00", 120), ("-03:30", -210), ("+01:00", 60)):
    tz, txt = SCH.exif_offset(roh)
    pruef(tz is not None and tz.utcoffset(None) == dt.timedelta(minutes=soll) and "\x00" not in (txt or ""), f"(3) exif_offset {roh!r} -> {txt!r}")
for roh in (None, "", "\x00\x00", "abc", "+1"):
    pruef(SCH.exif_offset(roh) == (None, None), f"(3) exif_offset {roh!r} -> None")

# (4) sonne_je_foto mit NUL-OffsetTime im JPEG
from PIL import Image
with tempfile.TemporaryDirectory() as td:
    ex = Image.Exif(); ex[0x8769] = {36867: "2026:11:23 13:30:00", 36881: "+01:00\x00\x00\x00"}
    Image.new("RGB", (8, 8)).save(os.path.join(td, "IMG_test.jpg"), exif=ex)
    ob = os.path.join(td, "objekt.json"); json.dump(dict(lage=dict(lat=47.99, lon=7.85), rahmen=dict(xhat_utm=[1, 0], yhat_utm=[0, 1])), open(ob, "w"))
    S = L.sonne_je_foto(ob, ["IMG_test"], td)["IMG_test"]; print("   zeit_quelle:", S.get("zeit_quelle"))
    pruef("ANNAHME" not in (S.get("zeit_quelle") or "") and "+01:00" in (S.get("zeit_quelle") or "") and "\x00" not in (S.get("zeit_quelle") or ""), "(4) Zeitzone aus EXIF statt ANNAHME")

print(f"test_umriss_grund_abdeckung: {'GRUEN' if F_ == 0 else f'{F_} FEHLER'}")
sys.exit(1 if F_ else 0)
