#!/usr/bin/env python3
"""Test TOR78 (04.12.2026, Kette 1204b2: 93 Elemente "keine Foto-Messung (Feld gestalt_quelle fehlt)"): Belege tragen ihre Herkunft als FELD.
  C Druck-Vorgaenge (Drucktechnik, keine Bauwerksgestalt): jeder Beleg von bauteile.entlueften / bauteile.aushoehlen / Splitter-Bereinigung traegt rolle 'vorgang'
    - zur Laufzeit (entlueften an einem synthetischen geschlossenen Hohlraum) und im Quelltext JEDES Generators (modelle/*_gen.py) und der Vorlage
    tools/objekt_anlegen.py (statisch: jeder beleg(...)-Aufruf mit einer Drucktechnik-Quelle aus gestalt_quelle.DRUCK_VORGAENGE nennt rolle="vorgang").
    Quellen-Waechter: ein solcher Beleg ist nicht rot.
Synthetisch, < 5 s. rc 0 = alles OK, 1 = Fehler."""
import os, sys, re, glob
HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)
sys.path.insert(0, HIER)
import gestalt_quelle as GQ, quellen_waechter as QW

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


# ---------------------------------------------------------------- C Druck-Vorgaenge
DV = getattr(GQ, "DRUCK_VORGAENGE", None)
pruef(isinstance(DV, tuple) and len(DV) >= 3, f"C0 gestalt_quelle.DRUCK_VORGAENGE (Herkunftstexte der Drucktechnik) vorhanden: {DV}")
DV = DV or ("bauteile.aushoehlen", "bauteile.entlueften", "Generator (decompose")

from manifold3d import Manifold as M
import bauteile as BT
aussen = M.cube((4.0, 4.0, 4.0)); innen = M.cube((2.0, 2.0, 1.5)).translate((1.0, 1.0, 1.5))
k0 = aussen - innen                                                   # geschlossener Hohlraum ueber vollem Sockel -> Schacht moeglich
k1, bel = BT.entlueften(k0)
pruef(len(bel) >= 1, f"C1 entlueften meldet den geschlossenen Hohlraum ({len(bel)} Beleg(e))")
pruef(all(b.get("rolle") == "vorgang" for b in bel), "C2 jeder entlueften-Beleg traegt rolle 'vorgang': " + "; ".join(f"{b.get('rolle')}: {b['element'][:50]}" for b in bel))
pruef(all(QW.pruefe_feld(b) is None for b in bel), "C3 Quellen-Waechter: entlueften-Belege nicht rot")
# Zweig 'bleibt geschlossen' (keine Schachtstelle mit vollem Koerper darunter): Hohlraum bis knapp ueber den Boden, darunter kein voller Sockel
k2 = M.cube((4.0, 4.0, 4.0)) - M.cube((3.0, 3.0, 3.0)).translate((0.5, 0.5, 0.04))
_, bel2 = BT.entlueften(k2)
pruef(bool(bel2) and all(b.get("rolle") == "vorgang" for b in bel2), "C4 auch 'bleibt geschlossen' traegt rolle 'vorgang': " + "; ".join(f"{b.get('rolle')}: {b['element'][:50]}" for b in bel2))


def beleg_aufrufe(text):
    """Alle beleg(...)/dict(...)-Aufrufe (Klammern gezaehlt) als Text."""
    out = []
    for m in re.finditer(r"\b(beleg|dict)\(", text):
        i = m.end(); tiefe = 1
        while i < len(text) and tiefe:
            tiefe += {"(": 1, ")": -1}.get(text[i], 0); i += 1
        out.append(text[m.start():i])
    return out


dateien = sorted(glob.glob(os.path.join(ROOT, "modelle", "*_gen.py"))) + [os.path.join(HIER, "objekt_anlegen.py"), os.path.join(HIER, "bauteile.py")]
treffer = 0; ohne = []
for p in dateien:
    for a in beleg_aufrufe(open(p, encoding="utf-8").read()):
        if "quelle" not in a and not a.startswith("beleg("): continue
        if not any(f'"{d}' in a or f"'{d}" in a for d in DV): continue
        treffer += 1
        if not re.search(r"""rolle\s*=\s*["']vorgang["']""", a): ohne.append(f"{os.path.relpath(p, ROOT)}: {a[:110]}")
pruef(treffer >= 10, f"C5 Drucktechnik-Belege im Quelltext gefunden: {treffer}")
pruef(not ohne, f"C6 jeder Drucktechnik-Beleg (aushoehlen/entlueften/Splitter) nennt rolle='vorgang' - ohne: {len(ohne)}" + "".join("\n       " + x for x in ohne[:12]))

# ---------------------------------------------------------------- B Beleg-Weitergabe (Fotos je Messung -> gestalt_quelle; ohne Geometrie -> rolle bericht)
import json, numpy as np
from pfade import temp_ordner
T = temp_ordner("tor78_")
kj = os.path.join(T, "schleife_korrekturen.json")
json.dump(dict(korrekturen=[dict(id="wl_f00", art="wandversatz", fassade="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], u0=0.0, u1=4.0, z0=0.0, z1=4.0,
                                 w_ist=0.0, w_soll=-0.3, im_grundkoerper=True, grund="Test")]), open(kj, "w"))
os.environ.pop("GRUNDKOERPER_LOD2", None)
_, bk = BT.korrekturen_aus_json(aussen, kj)
pruef(bk and all(b.get("rolle") == "bericht" for b in bk), "B1 Korrektur 'im Grundkoerper (kein zweiter Abtrag)' = keine Geometrie -> rolle bericht: " + "; ".join(f"{b.get('rolle')}: {b['element'][:40]}" for b in bk))
fj = os.path.join(T, "fenster_auto.json")
json.dump({"f00": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], fenster=[])}, open(fj, "w"))
_, bf = BT.fenster_aus_json(aussen, fj)
bz = [b for b in bf if "Bezugsebene" in b["element"]]
pruef(bz and all(b.get("rolle") == "bericht" for b in bz), "B2 'Fenster Fassade: Bezugsebene (gesetzte Wandlage)' = Bezug, keine Geometrie -> rolle bericht: " + "; ".join(f"{b.get('rolle')}" for b in bz))

import putz_wandbild as PW
# Sweep mit 4 Referenzfotos, davon 3 mit Kanten im Relief-Feld (u 0..2, z 0..2), eines ausserhalb
ed = os.path.join(T, "ebenen"); os.makedirs(os.path.join(ed, "f00_wand"), exist_ok=True)
json.dump(dict(ebenen=[dict(id="f00_wand", art="wand", fassade="f00", o=[0.0, 0.0], n=[0.0, -1.0], w=0.0)]), open(os.path.join(ed, "ebenen.json"), "w"))
P = np.array([[0.5, 0.0, 0.5], [1.0, 0.0, 1.0], [1.5, 0.0, 1.5], [9.0, 0.0, 9.0]]); np.savez(os.path.join(ed, "f00_wand", "sweep.npz"), P=P, s=np.ones(4), ref=np.array([0, 1, 2, 3]),
                                                                                                fotos=np.array(["a.jpg", "b.jpg", "c.jpg", "d.jpg"]))
Z = dict(a=np.array([0.0, 0.0, 0.0]), t=np.array([1.0, 0.0, 0.0]), n=np.array([0.0, -1.0, 0.0]), u0=0.0, z0=0.0, px=0.1, rel=np.zeros((20, 20)))
kf = PW.kanten_fotos(os.path.join(ed, "ebenen.json"), Z) if hasattr(PW, "kanten_fotos") else None
pruef(kf == ["a.jpg", "b.jpg", "c.jpg"], f"B3 putz_wandbild.kanten_fotos: Fotos der Kanten IM Relief-Feld (3 von 4): {kf}")
ffn = os.path.join(T, "fein"); os.makedirs(os.path.join(ffn, "ortho_f00_einzeln"), exist_ok=True)
json.dump(dict(fassaden=[dict(id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0])]), open(os.path.join(ffn, "fassaden.json"), "w"))
for nm in ("x1", "x2"): open(os.path.join(ffn, "ortho_f00_einzeln", nm + ".png"), "w").close()
wf = PW.wandbild_fotos(Z, ffn) if hasattr(PW, "wandbild_fotos") else None
pruef(wf == ["x1", "x2"], f"B4 putz_wandbild.wandbild_fotos: Einzelfotos der Putzkarte: {wf}")
import fassaden_kette as FK
g2 = FK._gq_feld("putz_wandbild", ["x1", "x2"]) if hasattr(FK, "_gq_feld") else None
g3 = FK._gq_feld("putz_wandbild", kf or []) if hasattr(FK, "_gq_feld") else None
pruef(g2 == {}, f"B5 nur 2 Fotos -> KEIN Feld (ehrlich ungemessen): {g2}")
pruef(bool(g3) and GQ.gueltig(g3["gestalt_quelle"])[0] and g3["gestalt_quelle"]["n_fotos"] == 3, f"B6 3 Fotos -> gueltige gestalt_quelle putz_wandbild: {(g3 or {}).get('gestalt_quelle', {}).get('id')}")
# Quelltext: jeder Beleg der Kanten-/Putz-Urteile in fassaden_kette traegt die Foto-Messung, die Lage-Sonde ist rolle bericht
src = open(os.path.join(HIER, "fassaden_kette.py"), encoding="utf-8").read(); ohne = []
for a in beleg_aufrufe(src):
    if any(m in a for m in ('quelle="putz_wandbild.relief_kanten_beleg', 'quelle="tools/relief_kantenglatt.py', 'quelle="putz_wandbild.relief_vorbau_flach', 'quelle="tools/putz_wandbild.py: entzerrte')):
        if "_gq_feld(" not in a: ohne.append(a[:90])
    if 'quelle="fassaden_kette.koerper_flaeche (Stab-Sonde' in a or 'quelle="fassaden_kette.flaeche_relief (Stab-Sonde' in a:
        if 'rolle="bericht"' not in a: ohne.append(a[:90])
pruef(not ohne, f"B7 fassaden_kette: Kanten-/Putz-Urteile mit _gq_feld, Lage-Sonde rolle bericht - ohne: {len(ohne)}" + "".join("\n       " + x for x in ohne[:6]))
import shutil; shutil.rmtree(T, ignore_errors=True)

print(f"{'ALLES OK' if not F else str(F) + ' FEHLER'}")
sys.exit(1 if F else 0)
