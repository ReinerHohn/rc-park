#!/usr/bin/env python3
"""test_stirn_nicht_spiegeln.py - P-D 16.12.2026 (Kurzkette kurz_20261216_092156/004625, Befund KET194 'ERFINDUNG OHNE FOTOBELEG Tordurchfahrt f00/f01'):
die Stirntiefe der GEGENSEITE wurde von der eigenen Stirn GESPIEGELT ('ANNAHME: Stirntiefe hinten = vorn', 'ANNAHME: Stirntiefe dieser Seite = Gegenseite'),
obwohl die Gegenseite ihre eigene Pfeilertiefe aus ihren eigenen Fotos gemessen hatte (f01 links: Pfeiler 0,65 m, gebaut wurde 0,75 m von f00).
Klasse: Wert der einen Stirn ersetzt die Messung der anderen. Fix: durchfahrt_innen_fotos.stirn_quellen (je Ende nur Messungen DIESES Endes: Decke,
Pfeilertiefe der Innenwand, Durchblick-Sweep stirn_sweep von der Gegenseite); nichts gemessen -> ausdruecklich ANNAHME (Platzhalter, ROT/Fotoauftrag).
Rein (ohne GPU/Fotos): Messdicts wie im Lauf, eintragen(), stirn_urteil(), _in_gegenoeffnung().
Aufruf: tools/py tools/test_stirn_nicht_spiegeln.py   rc 0 = gruen."""
import sys, os, copy
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import durchfahrt_innen_fotos as DI

FEHLER = []
def pruef(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: FEHLER.append(text)

GQ_ = dict(id="fm:durchfahrt_innen_fotos:t", werkzeug="durchfahrt_innen_fotos", art="foto", n_fotos=26, fotos=[f"k{i}" for i in range(26)])
X00 = dict(form="spitz", u=0.238, breite=4.398, kaempfer=3.813, scheitel=6.652, unten=0.0, durchfahrt=True, gebaut=True, gegen="f01", dicke_m=11.684, tiefe_m=5.892)
X01 = dict(form="spitz", u=-0.188, breite=4.748, kaempfer=3.8, scheitel=6.841, unten=0.0, durchfahrt=True, gebaut=True, gegen="f00", dicke_m=11.683, tiefe_m=5.892)
# Messungen wie kurz_20261216_092156 (audit/oeffnungen_auto.json innen_foto): f00 flache Decke ab 0,75; f01 keine Decke, aber Innenwand links Pfeiler vorn 0,65
B00 = dict(ok=True, art="flach", decke=7.313, decke_mad=0.55, stirn_vorn=0.75, gestalt_quelle=GQ_,
           waende=dict(links=dict(ok=True, art="ruecksprung", wand=0.55, pfeiler_vorn=None, pfeiler_hinten=None), rechts=dict(ok=True, art="ruecksprung", wand=0.425)))
B01 = dict(ok=False, grund="weder flache Decke noch Bogenlinie ueberwiegt",
           waende=dict(links=dict(ok=True, art="ruecksprung", wand=0.5, pfeiler_vorn=0.65, pfeiler_hinten=None), rechts=dict(ok=False, grund="weder")))


def an(x): return " | ".join(x["innen"].get("annahmen", []))


print("A Gegenseite hat eigene Pfeilertiefe gemessen -> nicht spiegeln")
x0 = copy.deepcopy(X00); DI.eintragen(x0, copy.deepcopy(B00), copy.deepcopy(B01), fid="f00", w={})
x1 = copy.deepcopy(X01); DI.eintragen(x1, copy.deepcopy(B01), copy.deepcopy(B00), fid="f01", w={})
pruef(x0["innen"]["stirn_vorn"] == 0.75, f"f00 Stirn vorn 0,75 aus eigener Decke ({x0['innen']['stirn_vorn']})")
pruef(x0["innen"]["stirn_hinten"] == 0.65, f"f00 Stirn hinten = Pfeiler f01 0,65 gemessen, nicht 0,75 gespiegelt ({x0['innen']['stirn_hinten']})")
pruef(x1["innen"]["stirn_vorn"] == 0.65, f"f01 Stirn vorn 0,65 aus eigener Pfeilermessung ({x1['innen']['stirn_vorn']})")
pruef(x1["innen"]["stirn_hinten"] == 0.75, f"f01 Stirn hinten = Decke f00 0,75 ({x1['innen']['stirn_hinten']})")
pruef(not any(a.startswith("ANNAHME: Stirntiefe") for a in x0["innen"]["annahmen"] + x1["innen"]["annahmen"]), "keine Stirntiefe-ANNAHME mehr (beide Enden gemessen)")
pruef(abs(x0["innen"]["dicke"] - x0["innen"]["stirn_hinten"] - (x1["innen"]["stirn_vorn"] and x1["innen"]["dicke"] - x1["innen"]["stirn_vorn"])) < 0.01,
      "beide Fassadenrahmen bauen dieselbe Gegenstirn (f00 hinten = f01 vorn)")
pruef("f01" in str(x0["innen"].get("stirn_beleg", {}).get("hinten")), f"Beleg nennt die messende Seite ({x0['innen'].get('stirn_beleg', {}).get('hinten')})")

print("B Gegenseite ohne jede Messung -> ANNAHME ausdruecklich (Platzhalter, nicht still)")
B01_leer = dict(ok=False, grund="nur 2 passende Kameras")
x0b = copy.deepcopy(X00); DI.eintragen(x0b, copy.deepcopy(B00), B01_leer, fid="f00", w={})
pruef("ANNAHME: Stirntiefe hinten NICHT gemessen" in an(x0b), f"Platzhalter als ANNAHME benannt ({an(x0b)[:120]})")

print("C Durchblick-Sweep der Gegenseite zaehlt als Messung dieses Endes (tiefste Quelle)")
B01_sg = dict(B01_leer, stirn_gegen=dict(ok=True, stirn_hinten=1.2, n_fotos=4))
x0c = copy.deepcopy(X00); DI.eintragen(x0c, dict(B00, stirn_gegen=dict(ok=True, stirn_hinten=1.1, n_fotos=3)), B01_sg, fid="f00", w={})
pruef(x0c["innen"]["stirn_vorn"] == 1.2, f"f00 vorn = max(Decke 0,75, Durchblick von f01 1,2) ({x0c['innen']['stirn_vorn']})")
pruef(x0c["innen"]["stirn_hinten"] == 1.1, f"f00 hinten = eigener Durchblick 1,1 ({x0c['innen']['stirn_hinten']})")

print("D stirn_urteil: >= 3 einige Fotos belegt, 2 Fotos / uneinig nicht")
def S_(ws):
    return dict(sicher=np.ones((10, 3), bool), referenzen=list(ws), je_ref={k: dict(w=[v] * 12, zelle=[[i, 0] for i in range(12)]) for k, v in ws.items()})
U = DI.stirn_urteil(S_(dict(a=10.0, b=10.1, c=9.95)), 11.684)
pruef(U["ok"] and abs(U["stirn_hinten"] - 1.68) < 0.02, f"3 einige Fotos -> Stirn {U.get('stirn_hinten')} (Soll 1,68)")
U = DI.stirn_urteil(S_(dict(a=10.0, b=10.1)), 11.684); pruef(not U["ok"], f"2 Fotos -> kein Urteil ({U.get('grund')})")
U = DI.stirn_urteil(S_(dict(a=9.0, b=10.1, c=11.2)), 11.684); pruef(not U["ok"], f"uneinig -> kein Urteil ({U.get('grund')})")
pruef(not DI.stirn_urteil(None, 11.0)["ok"], "ohne Sweep kein Urteil")

print("E Gegenoeffnung ist keine Stirnflaeche")
gb = dict(u=0.0, breite=4.0, kaempfer=3.0, scheitel=5.0, form="spitz")
m = DI._in_gegenoeffnung(np.array([0.0, 0.0, 2.6, 1.0]), np.array([1.0, 5.5, 1.0, 4.6]), gb, rand=0.0)
pruef(m.tolist() == [True, False, False, True], f"Punkte in/ausser Bogen {m.tolist()}")

print("ERGEBNIS:", "alles gruen" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
