#!/usr/bin/env python3
"""test_torweg_dicke.py - TORWEG-DICKE NICHT AUS DER SCHNITTTIEFE ZURUECKRECHNEN (TOR101, 06.12.2026). Ohne Dateien, < 30 s.

Anlass: voller Lauf main1206c - Tordurchfahrt Nord UND Sued im Seitenrender geschlossen (Vorlauf main1206b offen). Strahltest im STL:
x-Strahl durch den Torweg (y 14,6..15,4, z 0..6 m) trifft einen 3-m-Pfropfen x -3,6..-0,6 m (main1206b: 0 Treffer).
Ursache (Klasse): tools/durchfahrt_innen_fotos.py rechnete die Gebaeudedicke als tiefe_m - 0,6 zurueck. Das stimmt nur fuer Fall b
(oeffnungen_bogen.paaren / durchfahrt_pruefen: tiefe_m = Dicke + 0,6, eine Seite schneidet durch). Seit Paket D (durchgang_vorlaeufig, 1eef4c952)
sind beide Stirnen schon bei paaren gebaut -> Fall a: tiefe_m = Dicke/2 + 0,05 -> innen.dicke 5,29 statt 11,68. bauteile.oeffnungen_aus_json
schnitt den Kasten je Seite nur bis Dicke - Stirn hinten (3,9 / 4,1 m) und den hinteren Stirnbogen gar nicht (Gegenseite schneidet ihn selbst) ->
dazwischen blieb Mauer.
Fix: (1) paaren/durchfahrt_pruefen legen die Dicke als Feld ab (dicke_m), durchfahrt_innen_fotos.torweg_dicke nimmt Beleg -> Feld -> Geometrie der
Gegenseite, tiefe_m - 0,6 nur noch fuer Fall b (laut mit Meldung); (2) Generator heilt alte Dateien: bei eigener Gegenseite reicht der Innenkasten
mindestens bis zur eigenen Schnitttiefe tiefe_m (die Schnitte beider Seiten treffen sich immer).
 1. paaren (Fall a) legt dicke_m = Gebaeudedicke ab; torweg_dicke liefert sie (nicht tiefe_m - 0,6).
 2. eintragen: innen.dicke = Gebaeudedicke (11,68), nicht 5,29.
 3. Generator mit innen aus 2: Strahl durch den Torweg (z 1/2/3,5 m) trifft nichts; ueber der Decke + neben dem Tor Mauer.
 4. Generator mit ALTER Datei (innen.dicke 5,292 wie main1206c): Torweg trotzdem offen (Heilung im Generator).
 5. Fall b (eine Seite, tiefe_m = Dicke + 0,6, ohne Feld): Rueckrechnung bleibt gueltig.
Verwandt: tools/test_durchgang_vorlaeufig.py (Paket D), tools/durchfahrt_innen_fotos.py, tools/oeffnungen_bogen.py (paaren), bauteile.oeffnungen_aus_json."""
import sys, os, json, copy, tempfile, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oeffnungen_bogen as OB, durchfahrt_innen_fotos as DI, bauteile as BT, gestalt_quelle as GQ, pfade
from manifold3d import Manifold as M

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

# echte Lage Schwabentor (oeffnungen_auto.json main1206c, gekuerzt): f00 Nord, f01 Sued, Normalen entgegengesetzt
def fas(o, d, n, x): return dict(o=o, d=d, n=n, fotos=["a"], oeffnungen=[x])
X0 = dict(art="bogen", gebaut=True, form="spitz", u=0.248, breite=4.286, kaempfer=3.922, scheitel=6.625, unten=-0.028, wand_tiefe_m=-0.35, annahmen=[])
X1 = dict(art="bogen", gebaut=True, form="spitz", u=-0.185, breite=4.396, kaempfer=3.934, scheitel=6.308, unten=-0.028, wand_tiefe_m=-0.25, annahmen=[])
ROH = {"f00": fas([3.7363, 15.2852], [-0.029656, 0.99956], [0.99956, 0.029656], X0), "f01": fas([-7.9413, 14.9032], [0.043685, -0.999045], [-0.999045, -0.043685], X1)}
DICKE = float(-(np.array(ROH["f01"]["o"]) - np.array(ROH["f00"]["o"])) @ np.array(ROH["f00"]["n"]))
class A_: nische, offen, offen_flaeche = OB.NISCHE_M, 0.6, 0.3

E = copy.deepcopy(ROH); OB.paaren(E, {}, A_); x0, x1 = E["f00"]["oeffnungen"][0], E["f01"]["oeffnungen"][0]
# ---- 1 ----
pruef(x0.get("durchfahrt") and abs(x0["tiefe_m"] - (DICKE / 2 + 0.05)) < 0.01, f"Fall a: tiefe_m {x0['tiefe_m']} = Dicke/2 + 0,05 (Dicke {DICKE:.2f})")
td0 = DI.torweg_dicke(x0, E, "f00") if hasattr(DI, "torweg_dicke") else float(x0["tiefe_m"]) - 0.6
pruef(abs(td0 - DICKE) < 0.02, f"torweg_dicke f00 = {td0:.3f} (soll Gebaeudedicke {DICKE:.3f}, nicht tiefe_m - 0,6 = {x0['tiefe_m'] - 0.6:.3f})")

# ---- 2: eintragen (flache Decke gemessen, beide Seiten) ----
B = dict(ok=True, art="flach", decke=7.472, stirn_vorn=0.95, gestalt_quelle=GQ.messung("durchfahrt_innen_fotos", ["k1", "k2", "k3"], art_innen="flach", decke=7.472, stirn_vorn=0.95))
def eintragen_alle(E_):
    for fid, gid in (("f00", "f01"), ("f01", "f00")):
        x = E_[fid]["oeffnungen"][0]
        try: DI.eintragen(x, dict(B), dict(B), oe=E_, fid=fid)
        except TypeError: DI.eintragen(x, dict(B), dict(B))          # Code vor dem Fix
eintragen_alle(E)
pruef(abs(x0["innen"]["dicke"] - DICKE) < 0.02 and abs(x1["innen"]["dicke"] - DICKE) < 0.02, f"innen.dicke f00 {x0['innen']['dicke']} / f01 {x1['innen']['dicke']} = Gebaeudedicke {DICKE:.2f}")

# ---- 3/4: Generator ----
def bauen(auto):
    turm = M.cube((11.68, 12.5, 20.0)).translate((-7.94, 9.0, 0.0)); GQ.zuruecksetzen()
    with tempfile.TemporaryDirectory(dir=pfade.temp_ordner()) as td:
        a_ = os.path.join(td, "audit"); os.makedirs(a_); oj = os.path.join(a_, "oeffnungen_auto.json"); json.dump(auto, open(oj, "w"))
        k, bel, zm = BT.oeffnungen_aus_json(turm, oj)
    return k, zm
def voll(k, px, py, pz, a=0.06): return (k ^ M.cube((a, a, a)).translate((px - a / 2, py - a / 2, pz - a / 2))).volume() > 1e-7
def zu(k, z, y=15.1): return [round(float(px), 2) for px in np.arange(-7.6, 3.4, 0.05) if voll(k, px, y, z)]
k, zm = bauen(E)
for z in (1.0, 2.0, 3.5):
    s = zu(k, z); pruef(not s, f"Torweg z {z} m offen ({len(s)} volle Zellen{', x ' + str(s[0]) + '..' + str(s[-1]) if s else ''})")
pruef(voll(k, -2.0, 15.1, 8.2) and voll(k, -2.0, 10.0, 2.0), "ueber der Decke (7,47) und neben dem Torweg bleibt Mauer")
ALT = copy.deepcopy(E)
for F in ALT.values():
    F["oeffnungen"][0]["innen"]["dicke"] = 5.292; F["oeffnungen"][0].pop("dicke_m", None)     # Datei wie main1206c
k, _ = bauen(ALT); s = zu(k, 2.0)
pruef(not s, f"alte Datei (innen.dicke 5,292): Generator heilt, Torweg z 2 m offen ({len(s)} volle Zellen{', x ' + str(s[0]) + '..' + str(s[-1]) if s else ''})")

# ---- 5: Fall b ----
xb = dict(X0, durchfahrt=True, gegen="f01", tiefe_m=round(DICKE + 0.6, 3))
tb = DI.torweg_dicke(xb, {"f00": dict(ROH["f00"], oeffnungen=[xb])}, "f00") if hasattr(DI, "torweg_dicke") else xb["tiefe_m"] - 0.6
pruef(abs(tb - DICKE) < 0.02, f"Fall b ohne Gegenseite in der Datei: Rueckrechnung tiefe_m - 0,6 = {tb:.3f}")

print(f"{'FEHLER: ' + str(len(fehler)) if fehler else 'alle Tests bestanden'}")
sys.exit(1 if fehler else 0)
