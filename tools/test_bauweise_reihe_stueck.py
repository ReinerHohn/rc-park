#!/usr/bin/env python3
"""test_bauweise_reihe_stueck.py - BAUWEISE r3: Reihen zaehlen je gebautem Stueck (07.12.2026), < 3 s, nur CPU.

Anlass: Kurzkette int-integration-1206c (53e377227) ROT 'BAUWEISE gesunken 56/66 < 62/72': die widerlegten Konsolen-'Fenster' (je 1 Element) wurden zu
Balkenkoepfen, die linien_bauteile in EINE Reihe je Wand legt (f00 '2 von 2', f01 '3 von 3' = je 1 Element). Gleich viele gebaute Teile, weniger Zaehler.
  1. ROT-FALL: Stand 4 Loch-Fenster + Reihe '1 von 1'; neu Reihe '2 von 2' + Reihe '3 von 3' (5 Koepfe) -> x neu >= x Stand (alt: 2 < 5).
  2. Zusammenlegen: zwei Reihen '1 von 1' -> eine Reihe '2 von 2' = gleiches x.
  3. SCHUMMELSCHUTZ: Reihe '3 von 3' -> '2 von 3' (ein Kopf weg) senkt x -> ROT (rc 5).
  4. Feld 'anzahl' (bauteile.py) hat Vorrang vor dem Text; Bezug mit Regel r2 (gespeichert, Name mit 'n von m gebaut') wird gepaart umgezaehlt.
"""
import sys, os, io, json, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import bauweise_bilanz as BB
import gestalt_quelle as GQ

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def reihe(fid, n, m=None, anzahl=None):
    e = dict(seite="wand", element=f"Balkenkopf-Reihe {fid}: {n} von {m or n} gebaut, z 34.00-34.40, Breite 0.36, Ausladung 0.32 m",
             quelle="tools/linien_bauteile.py: kompakte vorstehende Kantenhaufen", u=[0.0] * (m or n),
             gestalt_quelle=GQ.messung("linien_bauteile", n_fotos=5, fassade=fid, typ="balkenkopf_reihe", z0=34.0, z1=34.4))
    if anzahl is not None: e["anzahl"] = anzahl
    return e


def loch(i):
    return dict(seite="wand", element=f"Fenster Fassade f00 u {i}.0..{i}.3 z 34.30..34.80: Form aus Einzelfoto-Mehrheit", quelle="oeffnung_bauart",
                gestalt_quelle=GQ.messung("oeffnung_bauart", n_fotos=9))


def zaehle(EL, vergleich=None):
    od = temp_ordner("test_bauweise_reihe_"); os.makedirs(os.path.join(od, "audit"), exist_ok=True)
    json.dump(EL, open(os.path.join(od, "elemente.json"), "w")); out = io.StringIO()
    arg = [od, "--aus", os.path.join(od, "audit", "bb.json")] + (["--vergleich", vergleich] if vergleich else ["--ohne_vergleich"])
    with contextlib.redirect_stdout(out): rc = BB.main(arg)
    return rc, json.load(open(os.path.join(od, "audit", "bb.json"))), out.getvalue(), od


def main():
    print("test_bauweise_reihe_stueck:")
    pruef(GQ.gueltig(reihe("f00", 2)["gestalt_quelle"])[0] and GQ.gueltig(loch(1)["gestalt_quelle"])[0], "Vorbedingung: gueltige gestalt_quelle (Vektor)")
    _, S, _, od = zaehle([loch(1), loch(2), loch(3), loch(4), reihe("f01", 1)])
    sp = os.path.join(od, "stand.json"); json.dump(S, open(sp, "w"))
    rc, B, log, _ = zaehle([reihe("f00", 2), reihe("f01", 3)], sp)
    pruef(rc == 0 and B["x"] >= S["x"], f"1. ROT-FALL Loecher -> Koepfe in Reihen: x {S['x']} -> {B['x']} (rc {rc}, Soll nicht gesunken)")
    _, A, _, _ = zaehle([reihe("f00", 1), reihe("f00", 1)]); _, Z, _, _ = zaehle([reihe("f00", 2)])
    pruef(A["x"] == Z["x"] == 2 and A["N"] == Z["N"] == 2, f"2. zwei Reihen '1 von 1' = eine Reihe '2 von 2': {A['x']}/{A['N']} vs {Z['x']}/{Z['N']}")
    _, D, _, od3 = zaehle([reihe("f01", 3)]); dp = os.path.join(od3, "d.json"); json.dump(D, open(dp, "w"))
    rc, B, log, _ = zaehle([reihe("f01", 2, 3)], dp)
    pruef(rc == BB.RC_ROT and B["x"] == 2, f"3. SCHUMMELSCHUTZ ein Kopf weg (3 -> 2 von 3) -> ROT: x {B['x']}, rc {rc}")
    pruef(BB.stueck(reihe("f00", 2, anzahl=4)) == 4 and BB.stueck(dict(element="Gesims f01 z 26.86-27.48 m")) == 1 and BB.stueck(reihe("f00", 0, 2)) == 1,
          "4. anzahl vor Text; ohne Reihe 1; '0 von 2' zaehlt mindestens 1")
    r2 = dict(regel="r2-korrektur-kein-bauteil", x=2, N=2, elemente=[dict(name="Balkenkopf-Reihe f00: 2 von 2 gebaut, z 34.25-34.64", klasse="vektor_fotomass", werkzeug="linien_bauteile"),
                                                                      dict(name="Balkenkopf-Reihe f01: 3 von 3 gebaut, z 34.00-34.40", klasse="vektor_fotomass", werkzeug="linien_bauteile")])
    x_, N_, _, h_ = BB.umzaehlen(r2)
    pruef(x_ == 5 and N_ == 5 and "Reihen je Stueck" in h_, f"4b. Bezug r2 gepaart umgezaehlt: 2/2 -> {x_}/{N_} ({h_})")
    print(f"test_bauweise_reihe_stueck: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
