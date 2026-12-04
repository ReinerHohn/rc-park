#!/usr/bin/env python3
"""test_stufigkeit_fehlalarm.py - STUFIGKEITS-TOR ohne Fehlalarm bei 0,0 % / 0,0 cm (M4 aus .claude/auftraege/rote_meldungen_plan.md, 04.12.2026).

Befund Lauf 1204a (job_logs/kette-schwabentor-1204a.log, stufigkeit_tor rc 7):
  "spitze STUFIGER ALS FOTOTOLERANZ verrauscht (0.0 % Flaeche ..., Breite 0.0 cm ...)" + "spitze STUFIGER ALS BESTAND stufig 0.0->0.0 %", dasselbe fuer laterne.
Ursache (Klasse): Signifikanztest OHNE Mindest-Effekt - Kacheln fast alle exakt 0, also Standardfehler ~0, und 5 cm2 Splitterflanken (Breite 0,4 mm)
auf 50 m2 Zone sind 'signifikant'; die Anzeige rundet auf 0.0. Fix: stufige Flaeche muss mindestens eine nicht aufgeloeste Zelle W x W
(W = schmal_m = max(Fototoleranz, d_min/2), dieselbe Groesse, mit der das Tor 'schmal' definiert) erreichen; rote Zeilen zeigen die Flaeche in cm2.
Werte unten sind aus modelle/schwabentor-1122/audit/stufigkeit_tor.json (Lauf 1204a, 10:37) KOPIERT - die Datei selbst wird nicht gelesen.
Faelle:
  1 spitze/laterne 1204a (5,0 bzw. 3,7 cm2 stufig < W^2 12,1 cm2) -> NICHT rot (weder Foto noch Bestand).
  2 fenster_f03 1204a Ecken/m 3,4 -> 11,6 (Bild audit/stufigkeit_fenster_f03.jpg: zackiger Wandlappen um das Fenster) -> bleibt ROT.
  3 linien_f01_7 1204a 1,2 % = 2967 cm2 verpixelt -> bleibt ROT (Fix darf echte Treppe nicht verschlucken).
  4 Gleichstand: identische Messung als Bestand und neu -> kein 'STUFIGER ALS BESTAND'.
  5 UNGEMESSEN: stufig_anteil None / NaN, Kacheln NaN -> laute Zeile '<zone> NICHT GEMESSEN' in rot (nie still gruen).
  6 Keine rote Zeile liest sich wie Gleichstand ('0.0->0.0', '0.0 %' ohne cm2).
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_stufigkeit_fehlalarm.py   (CPU, < 1 s; rc 0 = gruen, 1 = Fehler)
"""
import sys, os, re, copy
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import stufigkeit_tor as ST

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

def M(dreiecke, flaeche, schraeg, stufig, ecken, kanten, ejm, zf, zk, tol, schmal, rahmen, ks, ke):
    return dict(dreiecke=dreiecke, flaeche_m2=flaeche, schraeg_anteil=schraeg, stufig_anteil=stufig, ecken=ecken, kanten_m=kanten, ecken_je_m=ejm,
                zelle_flanke_m=zf, zelle_kontur_m=zk, toleranz_m=tol, schmal_m=schmal, achsen=16, kacheln=dict(rahmen=rahmen, stufig=ks, ecken=ke))

N_ = None
NEU = dict(
    spitze=M(5582, 49.6535, 1e-05, 1e-05, 97, 95.812, 1.012, 0.0004, 0.9877, 0.0148, 0.0348, [-6.1889, 6.1884, 44.6574, 53.71],
             [0.0, 0.0, 0.0, 0.0, 3e-05, 2e-05, 3e-05, 2e-05, 0.0, 0.0, 0.0, 0.0, N_, N_, N_, 0.0],
             [0.546, 0.43, 0.531, 0.565, 0.885, 0.426, 0.883, 1.181, N_, N_, N_, N_, N_, N_, N_, 3.02]),
    laterne=M(2979, 36.662, 1e-05, 1e-05, 89, 86.849, 1.025, 0.0004, 0.9758, 0.0151, 0.0348, [-3.8327, 3.8281, 45.7672, 53.71],
              [0.0, 0.0, 0.0, 0.0, 2e-05, 1e-05, 2e-05, 2e-05, 0.0, 0.0, 0.0, 0.0, N_, N_, N_, 0.0],
              [0.222, 0.206, 0.219, 0.292, 1.245, 0.536, 1.236, 1.664, N_, N_, N_, N_, N_, N_, N_, 3.02]),
    fenster_f03=M(12352, 26.5714, 1e-05, 0.0, 3412, 293.487, 11.626, 0.0001, 0.086, 0.0079, 0.0348, [-0.795, 3.0092, 21.6243, 25.4332],
                  [0.0] * 13 + [1e-05, 0.0, 0.0],
                  [N_, 15.952, N_, N_, 10.449, 5.726, 10.332, 16.284, N_, 10.407, 10.971, 10.768, N_, 9.947, 12.002, N_]),
    linien_f01_7=M(8788, 24.7485, 0.06701, 0.01199, 2365, 387.427, 6.104, 0.0232, 0.1638, 0.0183, 0.0348, [-6.0841, 5.575, 26.6002, 28.0081],
                   [0.04152, 0.0, 0.0, 0.0, 0.02262, 0.0, 0.0, 0.0, 0.02655, 0.0066, 0.0, 0.0, 0.03994, 0.0, 0.0, 0.0],
                   [10.778, 5.559, N_, 3.7, 8.265, N_, N_, N_, 1.818, 4.901, 1.247, 4.47, 9.328, 11.431, N_, 5.641]),
)
BEST = dict(
    spitze=M(3083, 50.7161, 0.09716, 0.0, 427, 485.491, 0.88, 0.0551, 1.137, 0.0148, 0.0348, [-6.1889, 6.1884, 44.6574, 53.71],
             [0.0] * 12 + [N_] * 4, [N_] * 4 + [0.651, 0.678, 0.629, 0.651, 1.188, 0.925, 1.037, 0.894] + [N_] * 4),
    laterne=M(1786, 33.6254, 0.08897, 0.0, 439, 472.498, 0.929, 0.0527, 1.0763, 0.0151, 0.0348, [-3.8327, 3.8281, 45.7672, 53.71],
              [0.0] * 12 + [N_] * 4, [N_] * 4 + [1.234, 0.997, 1.052, 0.783, 0.943, 0.845, 0.929, 0.946] + [N_] * 4),
    fenster_f03=M(1761, 2.3639, 0.02303, 0.0017, 48, 14.167, 3.388, 0.0222, 0.2951, 0.0079, 0.0348, [-0.795, 3.0092, 21.6243, 25.4332],
                  [N_] * 5 + [0.0, 0.00565, N_, N_, 0.0, 0.0] + [N_] * 5, [N_] * 5 + [5.103, 2.752, N_, N_, 0.0, 2.671] + [N_] * 5),
)

def rot_von(U, z): return [r for r in U["rot"] if r.startswith(z + " ")]

print("1 spitze/laterne 1204a: 0,0 % / 0,0 cm -> nicht rot")
U = ST.urteil(BEST, NEU)
for z in ("spitze", "laterne"):
    pruef(not rot_von(U, z), f"{z} nicht rot (rot: {rot_von(U, z)})")
print("2 fenster_f03 1204a: Ecken/m 3,4 -> 11,6 bleibt ROT (echt)")
pruef(any("STUFIGER ALS BESTAND Ecken/m" in r for r in rot_von(U, "fenster_f03")), f"fenster_f03 rot Ecken/m ({rot_von(U, 'fenster_f03')})")
print("3 linien_f01_7 1204a: 1,2 % verpixelt bleibt ROT")
pruef(any("STUFIGER ALS FOTOTOLERANZ" in r for r in rot_von(U, "linien_f01_7")), f"linien_f01_7 rot Foto ({rot_von(U, 'linien_f01_7')})")
print("4 Gleichstand: dieselbe Messung als Bestand -> kein 'STUFIGER ALS BESTAND'")
U4 = ST.urteil(copy.deepcopy(NEU), copy.deepcopy(NEU))
pruef(not any("ALS BESTAND" in r for r in U4["rot"]), f"Gleichstand ohne Bestand-Rot (rot: {[r for r in U4['rot'] if 'ALS BESTAND' in r]})")
print("5 UNGEMESSEN (None / NaN) -> laut 'NICHT GEMESSEN'")
for name, wert in (("None", None), ("NaN", float("nan"))):
    n5 = copy.deepcopy(NEU["spitze"]); n5["stufig_anteil"] = wert; n5["kacheln"]["stufig"] = [wert] * 16
    U5 = ST.urteil({}, dict(spitze=n5))
    pruef(any("NICHT GEMESSEN" in r for r in rot_von(U5, "spitze")), f"stufig_anteil {name} -> 'spitze NICHT GEMESSEN' rot (rot: {U5['rot']})")
    pruef(U5["zonen"]["spitze"].get("urteil") != "gruen", f"stufig_anteil {name} -> Zone nicht still gruen (urteil {U5['zonen']['spitze'].get('urteil')})")
print("6 keine rote Zeile liest sich wie Gleichstand")
gleich = [r for r in U["rot"] + U4["rot"] if re.search(r"(?<![\d.])0\.0->0\.0(?![\d])", r) or ("0.0 % Flaeche" in r and "cm2" not in r)]
pruef(not gleich, f"keine '0.0->0.0'/'0.0 %'-Zeile ohne cm2 (gefunden: {gleich})")

print(f"{'GRUEN' if not FEHLER else 'ROT'}: {len(FEHLER)} Fehler")
sys.exit(1 if FEHLER else 0)
