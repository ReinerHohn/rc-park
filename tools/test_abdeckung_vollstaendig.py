#!/usr/bin/env python3
"""test_abdeckung_vollstaendig.py - ABDECKUNG OHNE STILLES VERSCHWINDEN (05.12.2026, Lauf abw_neu: Uhr-Eintraege aus elemente.json fehlten in der
Abdeckungsliste von tools/abweichungsfinder.py, weil endmodell_tor.zonen_ableiten sie ohne Meldung uebersprang).

Synthetisch (temp. Objektordner, keine Fotos/Kameras): elemente.json mit
  A  Element mit z0/z1 (wird Zone)                                     -> Abdeckungseintrag (wie bisher)
  B  Bauteil OHNE Hoehenschluessel, Lage als mitte_z/d_aussen          -> 16.12.2026 (KET196, Uhr f00/f01 ungeprueft): eigene Zone z 29,5-34,5
     aus den Bauteilgrenzen (mitte_z +- d/2, endmodell_tor.element_z_teile); vorher UNGEPRUEFT ROT
  B2 Bauteil ganz ohne Hoehenangabe                                    -> UNGEPRUEFT ROT, Grund 'nicht in der Zonenableitung' (wie B vor KET196)
  H  Oeffnung mit kaempfer/scheitel (Tordurchfahrt f01, KET196)        -> Zone z unten(0)..scheitel wie bauteile.oeffnungen (x.get('unten', 0.0))
  K  Kreis-Bauteil mit kreis{mitte, r} ohne mitte_z                    -> Zone mitte_z +- r
  C  zu duennes Bauteil (z-Bereich 5 cm < min_hoehe)                   -> UNGEPRUEFT ROT, Grund 'nicht in der Zonenableitung'
  D  zweites Bauteil mit gleichem Zonennamen wie A (gleiche Art + z)   -> UNGEPRUEFT ROT (Name vergeben = nicht eigens gemessen)
  E  rolle 'vorgang' (Protokoll), F bauweise 'raster_oberflaeche', G verworfen -> KEIN Eintrag (kein Bauteil nach bauweise_bilanz.klasse)
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abdeckung_vollstaendig.py   (< 5 s). rc 0 gruen, 1 rot.
"""
import sys, os, json, tempfile, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok     " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


E = [dict(element="Gesims rundum z 10,0-10,6 m", seite="wand", quelle="test", z0=10.0, z1=10.6),
     dict(element="Scheibe Testteil f00 (Durchmesser 5 m)", seite="wand", quelle="test_werkzeug.py", mitte_u=0.1, mitte_z=32.0, d_aussen=5.0, wand_w=-0.4),
     dict(element="Leiste duenn", seite="wand", quelle="test", z0=20.0, z1=20.05),
     dict(element="Gesims rundum z 10,0-10,6 m zweites Stueck", seite="wand", quelle="test", z0=10.0, z1=10.6),
     dict(element="Hohlraum bleibt geschlossen", seite="wand", quelle="bauteile.entlueften", rolle="vorgang"),
     dict(element="Putz Fassade w00 glatt", seite="wand", quelle="tools/putz_wandbild.py", bauweise="raster_oberflaeche"),
     dict(element="Altes Teil", seite="wand", quelle="test", z0=5.0, z1=6.0, verworfen=True),
     dict(element="Rueckwand ohne Mass", seite="wand", quelle="test", tiefe=0.2),
     dict(element="Tordurchfahrt Fassade f01 (spitz)", seite="wand", quelle="test", lichte_breite=4.7, kaempfer=3.8, scheitel=6.84, tiefe=5.9),
     dict(element="Ring rundum", seite="wand", quelle="test", kreis=dict(mitte=[1.0, 2.0, 20.0], n=[1.0, 0.0], r=1.5))]
import pfade
td = pfade.temp_ordner(prefix="abd_voll_")
try:
    json.dump(E, open(os.path.join(td, "elemente.json"), "w"))
    bounds = np.array([[-5.0, -5.0, 0.0], [5.0, 5.0, 40.0]])
    abd = AF.abdeckung(td, None, {}, [], bounds, np.zeros(3))
    her = {}
    for z_ in abd: her.setdefault(z_.get("herkunft"), []).append(z_)
    for z_ in abd: print(f"   {z_['urteil'][:14]:14s} {str(z_['element'])[:46]:46s} {z_.get('herkunft')}  {z_['grund'][:80]}")
    pruef("elemente.json#0" in her, "A (Zone) steht in der Abdeckung")
    def zone(i): return next((z_ for z_ in her.get(f"elemente.json#{i}") or [] if z_["urteil"] != "UNGEPRUEFT ROT" or "nicht in der Zonenableitung" not in z_["grund"]), None)
    for i, nm, soll in ((1, "B mitte_z/d_aussen (Uhr)", (29.5, 34.5)), (8, "H kaempfer/scheitel (Tordurchfahrt)", (0.0, 6.84)), (9, "K kreis mitte/r", (18.5, 21.5))):
        z_ = zone(i)
        pruef(z_ is not None and abs(z_["z"][0] - soll[0]) < 0.02 and abs(z_["z"][1] - soll[1]) < 0.02,
              f"{nm}: eigene Zone aus den Bauteilgrenzen z {soll} ({'keine' if z_ is None else z_['z']})")
    for i, nm in ((7, "B2 ganz ohne Hoehenangabe"), (2, "C zu duenn"), (3, "D Zonenname vergeben")):
        z_ = (her.get(f"elemente.json#{i}") or [None])[0]
        pruef(z_ is not None and z_["urteil"] == "UNGEPRUEFT ROT" and "nicht in der Zonenableitung" in z_["grund"],
              f"{nm}: UNGEPRUEFT ROT 'nicht in der Zonenableitung' ({'fehlt' if z_ is None else z_['urteil'] + ' / ' + z_['grund'][:60]})")
    for i, nm in ((4, "E rolle vorgang"), (5, "F raster_oberflaeche"), (6, "G verworfen")):
        pruef(f"elemente.json#{i}" not in her, f"{nm}: kein Bauteil -> kein Eintrag")
    # Folgecode in main(): Seite aus mitte[:2], Druckzeile mit z - Luecken-Eintraege muessen dieselben Felder tragen
    for z_ in abd:
        ok = isinstance(z_.get("mitte"), list) and len(z_["mitte"]) == 3 and isinstance(z_.get("z"), list) and len(z_["z"]) == 2
        if not ok: pruef(False, f"Felder mitte/z fehlen in {z_['element']}"); break
    else: pruef(True, "alle Eintraege tragen mitte[3] und z[2] (main: Seite + Druckzeile)")
finally:
    shutil.rmtree(td, ignore_errors=True)
print(f"test_abdeckung_vollstaendig: {len(F)} Fehler")
sys.exit(1 if F else 0)
