#!/usr/bin/env python3
"""test_ecken_fotozahl.py - Fotozahl der per Klick gewaehlten Ecke (n_fotos = unabhaengige Fotos, die den gewaehlten Punkt mit Restfehler <= METER_TOR stuetzen,
NICHT die Klickzahl) und Zusammenfuehren mehrerer Exporte (tools/ecken_wahl_zusammen.py). Synthetisch (< 5 s). rc 0 alles gruen.
Regel: Doku/projekt/pipeline/ecken_gewaehlt_stufe_1214/regel_fotozahl.md
Verwandt: tools/anschlussdach_ecken.py, tools/ecken_wahl_zusammen.py, tools/test_ecken_wahl_stufe.py, tools/tor_meter.py, tools/gestalt_quelle.py"""
import sys, os, json, tempfile, subprocess
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import anschlussdach_ecken as AE, tor_meter as TM, gestalt_quelle as GQ

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)

def hyp():
    prof = [[10.0, 1.9], [12.0, 0.1]]
    return dict(rund_id="t0", achse=[0.0, 8.5], wand=dict(fuss=[0.0, 10.0], d=[0.0, 1.0], e=[1.0, 0.0], abstand=1.5), raster=dict(z_B=[11.0, 12.4], z_E=[9.9, 10.9]),
                kegel=dict(z_traufe=10.0, r_traufe=1.9, z_spitze=12.0, profil=prof), schaft_profil=[[0.0, 1.9], [9.9, 1.9]], z_B=11.8, gueltig=False, grund="x",
                punkte=dict(L=[-1.2, 10.0, 10.6], B=[0.0, 10.0, 11.8], R=[1.5, 10.0, 10.4]), seiten=dict(L=dict(w=1.2, z_E=10.6), R=dict(w=1.5, z_E=10.4)))
def pg(punkt, n=8): return dict(gueltig=True, grund="ok", punkt=punkt, n_fotos=n, spreizung_grad=60.0, fehler_px_median=3.0, zufall=dict(z=7.0), fotos=[dict(foto=f"f{i}") for i in range(n)])
def pu(grund): return dict(gueltig=False, grund=grund, punkt=None, n_fotos=0, spreizung_grad=0.0, fehler_px_median=None, fotos=[])
def peil(d): return lambda k, E_: (d[k], [])
def wahl(**kw): return dict(ecken={k: dict(punkt=p, gewaehlt=True, kandidat=2, klicks=[dict(foto="klick1", pixel_orig=[100.0, 100.0], foto_sha256="x")]) for k, p in kw.items()})
def je(ms): return [dict(foto=f"s{i}", px=3.0, m=m) for i, m in enumerate(ms)]
P0 = dict(L=pg([-1.3, 10.1, 10.55]), R=pu("mehrdeutig"), B=pu("mehrdeutig"))

# Z1 5 stuetzende Fotos (alle <= METER_TOR), 1 Klick -> n_fotos 5, gueltig, klick_fotos genannt, gestalt_quelle gueltig (Tor >= 3)
E = hyp(); AE.anwenden(E, "", "", peil=peil(P0), ecken_wahl=wahl(R=[1.7, 10.0, 10.2]), stuetz_fn=lambda k, p: je([0.03, 0.05, 0.08, 0.1, 0.12]), kamera_fn=lambda f: None)
r = E["ecken"]["ecke"]["R"]
pruefe(r.get("n_fotos") == 5 and r.get("klick_fotos") == ["klick1"] and E["gueltig"], f"Z1 5 stuetzende Fotos -> n_fotos {r.get('n_fotos')}, klick_fotos {r.get('klick_fotos')}, gueltig {E['gueltig']}")
gq = E.get("gestalt_quelle") or {}; ok, g = GQ.gueltig(gq) if gq else (False, "keine gestalt_quelle")
pruefe(gq.get("n_fotos") == 5 and ok, f"Z1 gestalt_quelle.n_fotos {gq.get('n_fotos')} (min L 8 / R 5), Tor gestalt_quelle.gueltig {ok} ({g})")
# Z2 nur 2 stuetzende (3 weitere zu weit) -> Ecke gueltig=false mit Ursache, Stufe nicht gueltig, Schwelle 3 unveraendert
E = hyp(); AE.anwenden(E, "", "", peil=peil(P0), ecken_wahl=wahl(R=[1.7, 10.0, 10.2]), stuetz_fn=lambda k, p: je([0.05, 0.1, 0.13, 0.2, 0.5]), kamera_fn=lambda f: None)
r = E["ecken"]["ecke"]["R"]
pruefe(not r["gueltig"] and r["n_fotos"] == 2 and "2" in (r["grund"] or "") and not E["gueltig"] and "Ecke R" in (E["grund"] or ""), f"Z2 2 stuetzende Fotos -> Ecke gueltig=false ({r['grund']}); Stufe: {E['grund']}")
pruefe(GQ.MIN_FOTOS == 3, "Z2 Schwelle MIN_FOTOS bleibt 3")
# Z3 Zaehlung: Grenze = tor_meter.METER_TOR (<=), gleiche Foto-Namen zaehlen einmal, ohne Meterwert zaehlt nicht
z = AE.stuetzende_fotos([dict(foto="a", px=3, m=TM.METER_TOR), dict(foto="b", px=3, m=TM.METER_TOR + 0.001), dict(foto="c", px=3, m=0.02), dict(foto="c", px=3, m=0.03), dict(foto="d", px=3, m=None)])
pruefe(z["n_fotos"] == 2 and [f["foto"] for f in z["fotos"]] == ["a", "c"] and z["n_geprueft"] == 4, f"Z3 Zaehlung Restfehler <= METER_TOR {TM.METER_TOR} m, Namen einmal: {z['n_fotos']} von {z['n_geprueft']}")
pruefe(z["restfehler_m"] is not None and z["restfehler_m"] <= TM.METER_TOR, f"Z3 Restfehler (Median der Stuetzenden) {z['restfehler_m']} m")
z0 = AE.stuetzende_fotos([])
pruefe(z0["n_fotos"] == 0 and z0["restfehler_m"] is None, "Z3 keine Fotos -> 0 und Restfehler None (nicht 0)")
# Z4 ohne Fotoquelle (od leer, kein stuetz_fn) -> nie still gueltig: laut ungueltig mit Ursache
E = hyp(); AE.anwenden(E, "", "", peil=peil(P0), ecken_wahl=wahl(R=[1.7, 10.0, 10.2]), kamera_fn=lambda f: None)
r = E["ecken"]["ecke"]["R"]
pruefe(not r["gueltig"] and not E["gueltig"] and r["grund"], f"Z4 keine Fotoquelle -> Ecke ungueltig mit Ursache: {r['grund']}")

# M1 Zusammenfuehren L+R+B-Export -> eine Datei
import ecken_wahl_zusammen as EZ
def export(ecke, kand, punkt, seite, foto="fx"):
    return dict(format="ecken_wahl_v1", seite_id=seite, kamera_bezug="kb", keine_wahl=[], wahlen=[dict(ecke=ecke, kandidat=kand, punkt_m=punkt, verfahren="einzelklick", zeit="t", klicks=[dict(foto=foto, foto_sha256="s", pixel_orig=[1.0, 2.0])])])
eL, eR, eB = export("L", 1, [-0.1, 21.4, 11.8], "sL"), export("R", 2, [3.37, 21.5, 11.86], "sR"), export("B", 3, [1.6, 21.4, 14.0], "sB")
d, meld = EZ.zusammen([eL, eR, eB])
pruefe(sorted(d["ecken"]) == ["B", "L", "R"] and all(d["ecken"][k]["gewaehlt"] for k in "LRB") and len(d["quelle"]["quellen"]) == 3, f"M1 L+R+B -> eine Datei mit Ecken {sorted(d['ecken'])}")
# M2 gleiche Wahl doppelt (anderes Foto, gleicher Kandidat, 0,02 m Abstand) -> bestaetigt mit Abstand
eR2 = export("R", 2, [3.37, 21.52, 11.86], "sR2", foto="fy")
d, meld = EZ.zusammen([eL, eR, eR2])
b = d["ecken"]["R"].get("bestaetigt")
pruefe(b and abs(b["abstand_m"] - 0.02) < 1e-6 and sorted(k["foto"] for k in d["ecken"]["R"]["klicks"]) == ["fx", "fy"], f"M2 gleicher Kandidat doppelt -> bestaetigt {b}")
# M3 verschiedene Kandidaten fuer dieselbe Ecke -> Fehler (kein stilles Ueberschreiben)
eR3 = export("R", 4, [2.0, 21.0, 12.5], "sR3")
try: EZ.zusammen([eR, eR3]); ok = False
except ValueError as x: ok = "R" in str(x) and "Kandidat" in str(x)
pruefe(ok, "M3 verschiedene Kandidaten derselben Ecke -> ValueError")
# M4 bereits gelesene Ecken-Dateien (ecken_wahl_lesen) + Export gemischt; CLI schreibt Datei; CLI-rc 2 bei Konflikt, nichts geschrieben
with tempfile.TemporaryDirectory() as tmp:
    pe = lambda n, o: (json.dump(o, open(os.path.join(tmp, n), "w")), os.path.join(tmp, n))[1]
    fL, fR, fR3 = pe("L.json", eL), pe("R.json", eR), pe("R3.json", eR3)
    lesen = os.path.join(tmp, "R_gelesen.json")
    rc = subprocess.run([sys.executable, os.path.join(H, "ecken_wahl_lesen.py"), fR, "--aus", lesen], capture_output=True).returncode
    aus = os.path.join(tmp, "alle.json")
    rc2 = subprocess.run([sys.executable, os.path.join(H, "ecken_wahl_zusammen.py"), fL, lesen, "--aus", aus], capture_output=True).returncode
    pruefe(rc == 0 and rc2 == 0 and sorted(json.load(open(aus))["ecken"]) == ["L", "R"], f"M4 Export + gelesene Datei -> eine Datei (rc {rc}/{rc2})")
    aus2 = os.path.join(tmp, "konflikt.json")
    rc3 = subprocess.run([sys.executable, os.path.join(H, "ecken_wahl_zusammen.py"), fR, fR3, "--aus", aus2], capture_output=True).returncode
    pruefe(rc3 == 2 and not os.path.exists(aus2), f"M4 Konflikt -> rc {rc3}, keine Datei geschrieben")

print(f"\n{len(FEHLER)} FEHLER" if FEHLER else "\nalle gruen"); sys.exit(1 if FEHLER else 0)
