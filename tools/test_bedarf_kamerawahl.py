#!/usr/bin/env python3
"""test_bedarf_kamerawahl.py - rote Probe fuer die BEDARFSWAHL je Wand/Zone (tools/bedarf_kamerawahl.py, kantenstufe --bedarf_je_zone) und das
LUECKEN-TOR in tools/foto_nutzung_bilanz.py (29.11.2026, Kette 1129b: 36 Fotos eigens fuer die Ostwand-Luecke, 1 von 80 gewaehlt).
Synthetisch, CPU, < 10 s. Szene: Turm 10 x 10 x 20 m, Luecke auf der -y-Wand z 12-18 m (seiten_luecken-Format), Nachbarhaus (nur WOLKE, Hoehe 13 m) vor
der -y-Wand; 120 Ringkameras (12 Sektoren, 25 m, Boden) sehen den ganzen Turm; 5 'Zusatz'-Kameras 45 m vor der -y-Wand in 30 m Hoehe (Schlossberg-Fall)
sehen die Luecke ueber das Nachbardach.
  1 ALTE Wahl (kantenstufe.waehlen, Deckel 24 = 2 je Sektor) waehlt 0 der 5 Zusatzkameras (Sektor-Rang hinter den naeheren Ringkameras)    -> rote Probe
  2 NEUE Bedarfswahl mit Wolken-Veto waehlt >= 3 der 5 fuer die Luecken-Zone; die Boden-Ringkameras im -y-Sektor gelten dort als verdeckt
  3 foto_nutzung: kam_wahl = alte Wahl -> rc 3, Zeile 'LUECKEN-WAND f02 ... nur 0 gewaehlt - Grund: global: Sektor ...'; kam_wahl = alt + Bedarf -> rc 0
  4 ohne kam_bedarf.json: HINWEIS, kein Urteil (rc 0)
  5 kantenstufe.alte_refs: Referenzen der alten Wahl bleiben bitgleich (gleiches Ziehen wie kanten_tiefe_sweep_flaeche: sortiert, rng(0))
  6 je Quelle: zweite Aufnahmeserie (schlechterer Rang) bekommt fuer die Luecke eigene Plaetze (ohne Quellenangabe 0)
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_bedarf_kamerawahl.py"""
import os, sys, json, tempfile, shutil
import numpy as np, trimesh
T_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T_)
import bedarf_kamerawahl as BK, kantenstufe as KS, foto_nutzung_bilanz as FN

F, W_, H_ = 1000.0, 2000, 1500


def kamera(C, ziel):
    C = np.asarray(C, float); fw = np.asarray(ziel, float) - C; fw /= np.linalg.norm(fw); re = np.cross(fw, [0, 0, 1.0]); re /= np.linalg.norm(re); dn = np.cross(fw, re)
    R = np.array([re, dn, fw]); return dict(Rn=R.tolist(), tn=(-R @ C).tolist(), C=C.tolist(), f=F, cx=W_ / 2, cy=H_ / 2, W=W_, H=H_)


S = trimesh.creation.box(extents=(10, 10, 20)); S.apply_translation((0, 0, 10))
K = {}
for s in range(12):
    for j in range(10):
        a = np.radians(s * 30 + 3 * j); K[f"ring_{s:02d}_{j}.jpg"] = kamera((25 * np.cos(a), 25 * np.sin(a), 1.5), (0, 0, 10))
ZUS = [f"IMG_zusatz_{i}.jpg" for i in range(5)]
for i, n in enumerate(ZUS): K[n] = kamera((-10 + 5 * i, -45, 30), (0, -5, 15))      # 5 m Abstand (Schlossberg-Standpunkte 1129 streuen 20 m), > SERIE_WINKEL
LK = {"waende": [{"id": "f02", "normale": [0.0, -1.0], "zone_ohne_daten": {"z_von": 12.0, "z_bis": 18.0, "m2": 60.0}}]}
rg = np.random.default_rng(1)
nachbar = np.c_[rg.uniform(-6, 6, 60000), rg.uniform(-14, -7, 60000), rg.uniform(0, 13, 60000)]
turm = np.asarray(S.sample(40000, seed=2))
belegt = BK.Belegt(np.r_[nachbar, turm])
fehler = []
def pruef(ok, text):
    print(("ok   " if ok else "ROT  ") + text, flush=True)
    if not ok: fehler.append(text)

# 1 alte Wahl
V = np.asarray(S.sample(4000, seed=0)); grund = {}; alt, sek = KS.waehlen(K, V, 24, grund)
n_alt = sum(f in alt for f in ZUS)
pruef(n_alt == 0, f"1 alte Wahl (Deckel 24, Sektoren {len(sek)}): Zusatzkameras gewaehlt {n_alt} von 5 (rote Probe erwartet 0); Grund z. B. '{grund.get(ZUS[0])}'")
# 2 neue Bedarfswahl
B = BK.waehlen(K, S, alt, LK, belegt, rest=2.5)
neu = alt + [f for f in B["neu"] if f not in alt]; n_neu = sum(f in neu for f in ZUS); zl = [z for z in B["zonen"] if z["luecke"]]
pruef(n_neu >= 3, f"2 Bedarfswahl: Zusatzkameras gewaehlt {n_neu} von 5 (>= 3), gesamt {len(alt)} -> {len(neu)}; Luecken-Zone {zl[0]['zone'] if zl else '-'}: {zl[0]['kandidaten'] if zl else 0} frei sehend")
QB = [f"IMG_quelleB_{i}.jpg" for i in range(3)]          # zweite Aufnahmeserie, schlechter im Rang (schraeger), sieht die Luecke ebenfalls frei
K2 = dict(K, **{n: kamera((18 + 5 * i, -38, 26), (0, -5, 15)) for i, n in enumerate(QB)})
B2 = BK.waehlen(K2, S, alt, LK, belegt, rest=2.5, quellen={**{BK.stamm(n): "A" for n in ZUS}, **{BK.stamm(n): "B" for n in QB}})
B3 = BK.waehlen(K2, S, alt, LK, belegt, rest=2.5)
pruef(sum(f in B2["neu"] for f in QB) >= 2 and sum(f in B2["neu"] for f in ZUS) >= 3, f"6 je Quelle: Serie B {sum(f in B2['neu'] for f in QB)} von 3, Serie A {sum(f in B2['neu'] for f in ZUS)} von 5 gewaehlt (ohne Quellen: B {sum(f in B3['neu'] for f in QB)})")
boden = [f for f in K if f.startswith("ring_09_")]       # Sektor 270 Grad = -y, Boden
vb = [B["sicht"].get(f, {}).get(zl[0]["zone"], 0.0) for f in boden] if zl else [1.0]
pruef(max(vb) < BK.MIN_SICHT, f"2b Boden-Ringkameras vor der -y-Wand: freie Sicht auf die Luecke max {max(vb):.2f} (< {BK.MIN_SICHT}, Nachbarhaus verdeckt)")
# 3 foto_nutzung Luecken-Tor
d = tempfile.mkdtemp(prefix="test_bedarf_", dir="/media/oem/rcdaten/tmp" if os.path.isdir("/media/oem/rcdaten/tmp") else None)
try:
    zo = os.path.join(d, "zusatz", "lg"); os.makedirs(zo); kd = os.path.join(d, "kanten"); os.makedirs(kd)
    json.dump({"bilder": {n: {"status": "registriert"} for n in ZUS}}, open(os.path.join(zo, "registrierung.json"), "w"))
    obj = {"zusatzfotos": [zo]}; A = {"kameras": {os.path.splitext(n)[0]: {} for n in K}}
    Bj = dict(B, grund_global=grund); json.dump(Bj, open(os.path.join(kd, "kam_bedarf.json"), "w"))
    json.dump({f: {} for f in alt}, open(os.path.join(kd, "kam_wahl.json"), "w")); b, rc = FN.bilanz(obj, A, kd)
    zeile = next((x for x in b["fehler"] if "LUECKEN-WAND" in x), "")
    pruef(rc == 3 and "f02" in zeile and "nur 0 gewaehlt" in zeile and "Sektor" in zeile, f"3a foto_nutzung mit ALTER Wahl: rc {rc}, Zeile: {zeile[:220]}")
    json.dump({f: {} for f in neu}, open(os.path.join(kd, "kam_wahl.json"), "w")); b, rc = FN.bilanz(obj, A, kd)
    pruef(rc == 0 and not any("LUECKEN-WAND" in x for x in b["fehler"]), f"3b foto_nutzung mit Bedarfswahl: rc {rc}, Luecke: {b.get('luecken')}")
    os.remove(os.path.join(kd, "kam_bedarf.json")); b, rc = FN.bilanz(obj, A, kd)
    pruef(rc == 0 and any("Sichtliste" in x for x in b.get("hinweise", [])), f"4 ohne kam_bedarf.json: rc {rc}, Hinweis da")
    # 5 alte Referenzen bitgleich
    sd = os.path.join(d, "stabil"); os.makedirs(sd)
    for f in neu: open(os.path.join(sd, os.path.splitext(f)[0] + ".png"), "w").close()
    fs = sorted(alt); ref_sweep = [fs[i] for i in np.random.default_rng(0).choice(np.arange(len(fs)), 10, replace=False)]
    pruef(KS.alte_refs(alt, sd, 10) == ref_sweep, "5 alte_refs = Ziehung des Sweeps auf der alten Wahl (bitgleich, auch wenn Bedarfskameras im Satz sind)")
finally:
    shutil.rmtree(d, ignore_errors=True)
print("FEHLER:" if fehler else "ok test_bedarf_kamerawahl", *fehler, sep="\n  " if fehler else "")
sys.exit(1 if fehler else 0)
