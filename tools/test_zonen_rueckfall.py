#!/usr/bin/env python3
"""test_zonen_rueckfall.py - ZONENABLEITUNG HAENGT STILL AN KETTENAUSGABEN (Befund Nachtlauf 02./03.12.2026, Schleife Synthetik<->Realitaet).

Anlass: dreiervergleich fuer Martinstor/Kaufhaus (Einpflanz-Test) -> "Zonen: 0 (0 aus dem Bestand eingefroren)", rc 0; schleife_einpflanzen danach
"FEHLER: keine Zone". Zonen kamen nur aus audit/neben_details.json (Erkennung) bzw. dem Bestand; beide sind Kettenausgaben, die Objekte ohne aktuellen
Kettenlauf nicht haben. elemente.json (jedes gebaute Bauteil) war da. Projektregel: SEHEN FUER JEDES FEATURE - jedes Bauteil aus elemente.json hat
automatisch eine Messzone, ungemessen = ROT.
KLASSE: Zonenquelle fehlt -> 0 Zonen, rc 0 (stilles Scheitern). Dazu: Objekt ohne fassade/fassaden.json -> Zonen ohne Fotos (fotos_waehlen leer).
 Z1 Objekt nur mit elemente.json (Rundbaender mit r + Hoehenbereich, keine Kettenausgaben) -> Rueckfall Zonen aus dem gebauten Modell, sichtbarer Hinweis,
    >= 4 Rundzonen, Achsen aus dem STL (Ecktuermchen an den 4 Ecken), jede Zone mit Fotos.                                    (vor dem Fix ROT: 0 Zonen)
 Z2 Objekt ohne jede Zonenquelle -> FEHLER + rc != 0 (nie mehr still rc 0).                                                 (vor dem Fix ROT: rc 0)
 Z3 Zonen aus Erkennung/Bestand vorhanden -> KEIN Rueckfall, Zonen unveraendert (Schwabentor bitgleich).
 Z4 endmodell_tor.zonen_ableiten ohne STL = bisheriges Verhalten (Element mit r ohne Achse -> Grundriss-Scheibe).
 Z5 schleife_einpflanzen.auto_wahl: zwei Fenster nebeneinander in gleicher Hoehe sind beide waehlbar (vorher nur z-Ueberlappung -> 1).  (vor dem Fix ROT)
 Z6 Einpflanzung am Teil (schleife_einpflanzen --teile_aus schreibt einpflanzung.json): messen_alle schneidet NICHT neu; passt der Vermerk nicht ->
    laute WARNUNG. (vor dem Fix ROT: Frische-Pruefung loeschte den Ordner ohne Marke und schnitt aus dem Gesamt-STL neu = Lauf-1-Fehler Schwabentor, still)
Synthetisch (teil_fotoform und Zuschnitt durch Attrappen ersetzt, Turm + 4 Zylinder aus trimesh), < 10 s.
"""
import sys, os, json, types, io, contextlib
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); R_ = os.path.dirname(H_)
sys.path.insert(0, H_); sys.path.insert(0, os.path.join(H_, "versuche", "dreiervergleich_1128")); sys.path.insert(0, os.path.join(R_, "tests"))
from pfade import temp_ordner
import trimesh
import dreiervergleich as DV
import endmodell_tor as ET

F_ = 0


def pr(ok, txt):
    global F_; F_ += (not ok); print(("OK   " if ok else "FEHL ") + txt)


T = temp_ordner("zonen_rueckfall_"); DV.R0 = T
MM = 1000.0 / 87


def turm_stl(p):
    """Turm 8 x 8 x 30 m, vier Ecktuermchen (Zylinder r 1,2, z 20..26) mit Gesimsring (r 1,5, z 22..22,6) an den Ecken (+-4, +-4)."""
    T_ = [trimesh.creation.box(extents=(8, 8, 30), transform=trimesh.transformations.translation_matrix((0, 0, 15)))]
    for sx in (-4, 4):
        for sy in (-4, 4):
            T_.append(trimesh.creation.cylinder(radius=1.2, height=6.0, sections=48, transform=trimesh.transformations.translation_matrix((sx, sy, 23.0))))
            T_.append(trimesh.creation.cylinder(radius=1.5, height=0.6, sections=48, transform=trimesh.transformations.translation_matrix((sx, sy, 22.3))))
    m = trimesh.util.concatenate(T_); m.apply_scale(MM); m.export(p)


def objekt(nm, elemente):
    od = os.path.join(T, "modelle", nm); os.makedirs(os.path.join(od, "messprotokoll"), exist_ok=True)
    for f in ("a", "b", "c", "d", "e"): open(os.path.join(od, "messprotokoll", f"K-{f}.json"), "w").write('{"kamera": {}}')
    open(os.path.join(od, "messprotokoll", "K-p.json"), "w").write('{"punkte": {}}')     # Pick-Protokoll ohne Kamera (Martinstor 10 von 16) -> nie im Fotosatz
    stl = os.path.join(T, f"{nm}.stl"); turm_stl(stl)
    json.dump({"stl": stl, "stl_massstab": 87, "stl_einheit_mm": True, "masstabelle": os.path.join(od, "masstabelle.json"), "generator": "false"},
              open(os.path.join(od, "objekt.json"), "w"))
    if elemente is not None: json.dump(elemente, open(os.path.join(od, "elemente.json"), "w"))
    return od, stl


def fake_tf_main(arg):
    return {"teile": {}}


SCHNITT = []


def fake_schneiden(p, obj, Z, td):
    os.makedirs(td, exist_ok=True); SCHNITT.append(os.path.basename(p))
    for z in Z: open(os.path.join(td, z + ".stl"), "wb").write(b"TEIL")
    return len(Z)


sys.modules["teil_fotoform"] = types.SimpleNamespace(main=fake_tf_main); DV.BT.teile_ausschneiden = fake_schneiden
DV.stl_zusammen = lambda pp, ziel: open(ziel, "wb").write(b"|".join(open(q, "rb").read() for q in pp))
AUSWERTEN = DV.auswerten; DV.auswerten = lambda *a, **k: {}
DATEN = os.path.join(T, "daten"); os.makedirs(DATEN, exist_ok=True)         # ohne fassade/fassaden.json (wie Martinstor)


def lauf(od, stl, aus, extra=()):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try: rc = DV.main(["--objekt", os.path.join(od, "objekt.json"), "--stl", f"orig={stl}", "--aus", aus, "--daten", DATEN, "--stoermaske", "aus"] + list(extra))
        except SystemExit as x: rc = x.code if isinstance(x.code, int) else 1
    zp = os.path.join(aus, "zonen.json"); Z = json.load(open(zp))["zonen"] if os.path.exists(zp) else {}
    return rc, buf.getvalue(), Z


EL = [{"seite": "dach", "element": "Ecktuermchen Band stein 20.0-26.0 m, r 1.2", "z0": 20.0, "z1": 26.0, "r": 1.2},
      {"seite": "dach", "element": "Ecktuermchen Band gesims 22.0-22.6 m, r 1.5", "z0": 22.0, "z1": 22.6, "r": 1.5},
      {"seite": "-x", "element": "Torbogen mit Keilsteinen", "breite": 4.7, "scheitel": 5.0}]
od, stl = objekt("turm", EL)
rc, out, Z = lauf(od, stl, os.path.join(T, "dv1"))
rund = {z: e for z, e in Z.items() if e["geo"].get("art") == "rund"}
pr(rc == 0 and len(Z) >= 4 and "RUECKFALL" in out, f"Z1 nur elemente.json -> {len(Z)} Zonen (Soll >= 4), rc {rc}, Hinweis RUECKFALL {'ja' if 'RUECKFALL' in out else 'NEIN'}")
ecken = [(sx, sy) for sx in (-4, 4) for sy in (-4, 4)]
st_ = [e for e in rund.values() if abs(e["geo"]["z0"] - 20.0) < 1e-6]
pr(len(st_) == 4 and all(min(np.hypot(e["geo"]["achse"][0] - x, e["geo"]["achse"][1] - y) for x, y in ecken) < 0.15 for e in st_),
   f"Z1b Achsen aus dem STL: {len(st_)} Rundzonen Band stein an " + ", ".join(f"({e['geo']['achse'][0]:.2f}, {e['geo']['achse'][1]:.2f})" for e in st_) + " (Soll 4 an +-4/+-4)")
ohne = [z for z, e in Z.items() if not e.get("fotos")]
pr(Z and not ohne and not any("p" in e["fotos"] for e in Z.values()), f"Z1c jede Zone hat Fotos (ohne fassaden.json: Rueckfall alle Fotos mit Messkamera, "
   f"K-Datei ohne 'kamera' nie) - ohne Fotos: {ohne[:4]}, Satz {sorted(set(f for e in Z.values() for f in e['fotos']))}")

od2, stl2 = objekt("leer", None)
rc2, out2, Z2 = lauf(od2, stl2, os.path.join(T, "dv2"))
pr(rc2 not in (0, None) and "FEHLER" in out2, f"Z2 keine Zonenquelle -> rc {rc2} (Soll != 0), FEHLER-Zeile {'ja' if 'FEHLER' in out2 else 'NEIN'}, {len(Z2)} Zonen")

# Z3: Erkennung/Bestand liefert Zonen -> kein Rueckfall, Zonen genau die der Erkennung
ERK = {"uhr_f00": dict(geo=dict(art="fassade", o=[0, -4], d=[1, 0], n=[0, -1], u0=-1, u1=1, w0=-0.5, w1=1, z0=10, z1=12), fotos=["a", "b", "c"])}
alt_zb = DV.zonen_bestimmen
DV.zonen_bestimmen = lambda od_, daten_, n_, bp_: (json.loads(json.dumps(ERK)), {"uhr_f00": "erkennung"})
rc3, out3, Z3 = lauf(od, stl, os.path.join(T, "dv3"))
DV.zonen_bestimmen = alt_zb
pr(rc3 == 0 and Z3 == ERK and "RUECKFALL" not in out3, f"Z3 Erkennung vorhanden -> kein Rueckfall, Zonen unveraendert ({sorted(Z3)})")

# Z4: zonen_ableiten ohne STL wie bisher; seit 16.12.2026 (KET196) bekommt der Torbogen (scheitel 5.0, kein z-Schluessel) seine Zone z 0-5 aus den
# Bauteilgrenzen (endmodell_tor.element_z_teile, wie bauteile.oeffnungen: unten 0 .. scheitel) statt still zu fehlen
Z4 = ET.zonen_ableiten(od, DATEN, (-6, -6, 6, 6), 30.0)
pr(sorted(Z4) == ["ecktuermchen_z200-260", "ecktuermchen_z220-226", "torbogen_z0-50"] and all(e["geo"]["art"] == "fassade" for e in Z4.values()),
   f"Z4 zonen_ableiten ohne STL unveraendert (Scheiben): {sorted(Z4)}")

# Z5: auto_wahl raeumlich statt nur nach Hoehe
import schleife_einpflanzen as SE
FZ = {f"fenster_f02_u{u}": dict(geo=dict(art="fassade", o=[0, 0], d=[1, 0], n=[0, 1], u0=u - 1.0, u1=u + 1.0, w0=-0.3, w1=0.3, z0=6.5, z1=9.0)) for u in (-6, -2, 2, 6)}
FZ["fenster_f02_ueber"] = dict(geo=dict(art="fassade", o=[0, 0], d=[1, 0], n=[0, 1], u0=-2.5, u1=-1.5, w0=-0.3, w1=0.3, z0=9.2, z1=10.0))   # ueber fenster u-2, Abstand < 0,5
W5 = SE.auto_wahl(FZ, 4, 0.1)
pr(len(W5) == 4 and not any(w.startswith("fenster_f02_ueber") for w in W5), f"Z5 auto_wahl: 4 Fenster nebeneinander waehlbar, Nachbar darueber nicht: {W5}")

# Z6: Einpflanzung am Teil (schleife_einpflanzen --teile_aus + einpflanzung.json) wird von messen_alle NICHT neu geschnitten
import argparse, hashlib
os.makedirs(os.path.join(T, "modelle", "_dv_z6"), exist_ok=True)
json.dump({"stl": "x", "masstabelle": os.path.join(T, "masstabelle.json")}, open(os.path.join(T, "modelle", "_dv_z6", "objekt.json"), "w"))
st6 = {"orig": os.path.join(T, "o6.stl"), "ein": os.path.join(T, "e6.stl")}
open(st6["orig"], "wb").write(b"ORIG"); open(st6["ein"], "wb").write(b"GESAMT-EIN")
aus6 = os.path.join(T, "dv6"); Z6 = {"z1": {"fotos": ["a", "b", "c"]}}


def z6(sha):
    import shutil
    shutil.rmtree(aus6, ignore_errors=True)
    for nm, inh in (("orig", b"TEIL-ORIG"), ("ein", b"EINGEPFLANZT")):
        os.makedirs(os.path.join(aus6, "teile", nm)); open(os.path.join(aus6, "teile", nm, "z1.stl"), "wb").write(inh)
    json.dump(dict(gesamt_sha1=sha, teile=["z1"]), open(os.path.join(aus6, "teile", "ein", "einpflanzung.json"), "w"))
    SCHNITT.clear(); buf = io.StringIO()
    A6 = argparse.Namespace(aus=aus6, vereinigt_aus="orig", sigma_ref="orig", nur_messen="ein", stoermaske="aus", _objekt="obj")
    with contextlib.redirect_stdout(buf): DV.messen_alle(A6, "_dv_z6", Z6, st6)
    return open(os.path.join(aus6, "teile", "ein", "z1.stl"), "rb").read(), buf.getvalue()


inh, o6 = z6(hashlib.sha1(b"GESAMT-EIN").hexdigest())
pr(inh == b"EINGEPFLANZT" and SCHNITT == [] and "VORBELEGT" in o6, f"Z6 vorbelegte Teile (einpflanzung.json passt) bleiben: Teil {inh[:14]}, geschnitten {SCHNITT}")
inh, o6 = z6("falsch")
pr(SCHNITT == ["e6.stl"] and "WARNUNG" in o6, f"Z6b einpflanzung.json passt nicht -> laut WARNUNG + neu geschnitten ({SCHNITT})")

# Z7: Auswertung mit EINEM Modell (Original allein gemessen, erster Schritt des Einpflanz-Tests) - vorher IndexError rang[1]
aus7 = os.path.join(T, "dv7"); os.makedirs(aus7, exist_ok=True)
je7 = {f: dict(praez=0.6, recall=0.5, mk_px=100, fk_px=100) for f in ("a", "b", "c", "d")}
json.dump({"teile": {"z1": je7}}, open(os.path.join(aus7, "mess_orig.json"), "w"))
A7 = argparse.Namespace(aus=aus7, sigma_ref="orig", k=2.0, nur_fotosatz=False, fotos_praefix=None, min_fotos=3, ergebnis_name="ergebnis")
try:
    with contextlib.redirect_stdout(io.StringIO()): E7 = AUSWERTEN(A7, {"z1": {"fotos": ["a", "b", "c", "d"]}}, {"z1": "rueckfall"}, {"orig": "x.stl"})
    ok7 = "z1" in E7["zonen"] and "sieger" not in E7["zonen"]["z1"] and os.path.exists(os.path.join(aus7, "ergebnis.txt")); g7 = ""
except Exception as x: ok7 = False; g7 = f"{type(x).__name__}: {x}"
pr(ok7, f"Z7 Auswertung mit einem Modell laeuft (kein Sieger, ergebnis.txt) {g7}")

# Z8: Null-Bezug (schleife_einpflanzen --null_aus): gleicher Aufbau des Gesamt-STL mit Betrag 0, gleiche Zonen, Teile unveraendert
d8 = os.path.join(T, "dv8"); os.makedirs(os.path.join(d8, "teile", "orig"), exist_ok=True)
zg8 = "eck_x40y40_z200-260"; g8 = dict(art="rund", achse=[4.0, 4.0], r=1.2, z0=20.0, z1=26.0)
json.dump({"zonen": {zg8: {"geo": g8, "fotos": ["a"]}}}, open(os.path.join(d8, "zonen.json"), "w"))
zyl = trimesh.creation.cylinder(radius=1.2, height=6.0, sections=48, transform=trimesh.transformations.translation_matrix((4, 4, 23.0))); zyl.apply_scale(MM)
zyl.export(os.path.join(d8, "teile", "orig", zg8 + ".stl"))
try:
    with contextlib.redirect_stdout(io.StringIO()):
        SE.main(["--stl", stl, "--zonen", os.path.join(d8, "zonen.json"), "--aus", os.path.join(d8, "ein.stl"), "--teile_ref", os.path.join(d8, "teile", "orig"),
                 "--teile_aus", os.path.join(d8, "teile", "ein"), "--umriss_min", "0", "--ein", f"{zg8}:radius:+0.30",
                 "--null_aus", os.path.join(d8, "null.stl"), "--null_teile", os.path.join(d8, "teile", "null")])
    W8 = json.load(open(os.path.join(d8, "ein.stl.json")))["wahrheit"]; N8 = json.load(open(os.path.join(d8, "null.stl.json")))["wahrheit"]
    te, tn, to = (len(trimesh.load(os.path.join(d8, p), force="mesh").faces) for p in ("ein.stl", "null.stl", os.path.join("teile", "orig", zg8 + ".stl")))
    pn = trimesh.load(os.path.join(d8, "teile", "null", zg8 + ".stl"), force="mesh"); po = trimesh.load(os.path.join(d8, "teile", "orig", zg8 + ".stl"), force="mesh")
    ok8 = (sorted(W8) == sorted(N8) == [zg8] and N8[zg8]["betrag_m"] == 0.0 and N8[zg8]["erwartet"] == "unveraendert" and te == tn
           and np.allclose(pn.bounds, po.bounds, atol=1e-4) and os.path.exists(os.path.join(d8, "teile", "null", "einpflanzung.json"))); g8_ = f"Dreiecke ein {te} / null {tn}"
except SystemExit as x: ok8 = False; g8_ = f"SystemExit {x}"
pr(ok8, f"Z8 Null-Bezug: gleiche Zonen, Betrag 0, gleicher Aufbau ({g8_}), Teil unveraendert, Vermerk einpflanzung.json")

print(f"\n{'ALLE OK' if F_ == 0 else f'{F_} FEHLER'}")
sys.exit(1 if F_ else 0)
