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

print(f"{'ALLES OK' if not F else str(F) + ' FEHLER'}")
sys.exit(1 if F else 0)
