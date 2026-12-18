#!/usr/bin/env python3
"""test_turm_eckstufe.py - Absatz (Turmoberteil-Ruecksprung) als STUFE JE ECKE (tools/turm_vektor.py _eckwand_stufe + eckwand_absatz, 18.12.2026), CPU, < 2 s.
Synthetischer Turm wie test_turm_eckwand (10 x 10 m). Pruefungen:
(1) Positivkontrolle: f03 um 1,5 Grad gedreht (NW-Ecke 0,26 m tiefer), Oberteil ueberall 0,30 m zurueck: die ABSOLUTE obere Wandlage ist uneinig (oben None),
    die Stufe je Ecke ist -0,30 und einig -> Absatz -0,30 gebaut;
(2) Dosen 0,10 m -> gefunden, 0,02 m (unter Signifikanz) -> nicht;
(3) Nullkontrolle: oben = unten -> kein Absatz;
(4) eine Ecke ohne oberes Band oder Ecken uneinig (-0,30 / 0,00) -> keine Stufe, mit Grund;
(5) Schalter RCPARK_ECKSTUFE=0 -> kein Stufen-Pfad (Vergleich/Rueckfall)."""
import sys, os
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import test_turm_eckwand as TE
import turm_vektor as TV
os.environ["RCPARK_ECKWAND_DREHUNG"] = "0"          # Standard im Bau; Drehung wird hier gerade NICHT genutzt
ROT = []


def pruefe(name, ok, txt):
    print(("OK  " if ok else "ROT ") + name + ": " + txt)
    if not ok: ROT.append(name)


def lauf(T, u, o):
    EW = TV.eckwand_baender(T, TE.ek(T, u, o))
    T2 = TE.einbau(T, EW)
    AB = TV.eckwand_absatz(T2, dict(gueltig=False, waende={}))
    return EW, AB


def main():
    T = TE.massliste()
    u = [(10.0, 0.0), (10.0, 10.0), (0.0, 9.74), (0.0, 0.0)]
    # Ecke 2 gedreht (f03: (10,10)-(0,9.74)); alle Oberteil-Ecken 0,30 m weiter innen
    def oben(d):
        return [(10.0 - d, 0.0 + d), (10.0 - d, 10.0 - d), (0.0 + d, 9.74 - d), (0.0 + d, 0.0 + d)]
    EW, AB = lauf(T, u, oben(0.30))
    f3 = EW["waende"]["f03"]
    pruefe("absolut_uneinig_stufe_einig", f3["oben"] is None and f3.get("stufe") and abs(f3["stufe"]["ruecksprung_m"] + 0.30) < 1e-3,
           f"oben {f3['oben']} Grund {f3.get('oben_grund')}; Stufe {f3.get('stufe')}")
    ok = AB.get("gueltig") and "f03" in AB["waende"] and abs(AB["waende"]["f03"]["ruecksprung_m"] + 0.30) < 1e-3
    pruefe("absatz_f03_gebaut", ok, f"{ {f: v['ruecksprung_m'] for f, v in (AB.get('waende') or {}).items()} }")
    # (2) Dosen
    _, AB1 = lauf(T, u, oben(0.10)); _, AB2 = lauf(T, u, oben(0.02))
    pruefe("dosis_0,10_gefunden", AB1.get("gueltig") and abs(AB1["waende"]["f03"]["ruecksprung_m"] + 0.10) < 1e-3, str((AB1.get("waende") or {}).get("f03")))
    pruefe("dosis_0,02_nicht", not (AB2.get("gueltig") and "f03" in (AB2.get("waende") or {})), "unter Signifikanz/Druckmass: " + str((AB2.get("waende") or {}).keys()))
    # (3) Nullkontrolle
    E0, AB0 = lauf(T, u, oben(0.0))
    pruefe("null_kein_absatz", "f03" not in (AB0.get("waende") or {}) and not AB0.get("gueltig"), f"Stufe {E0['waende']['f03'].get('stufe')} Grund {E0['waende']['f03'].get('stufe_grund')}")
    # (4) uneinig: Ecke 1 oben 0,30 zurueck, Ecke 2 oben 0,74 (absolut UND als Stufe uneinig)
    o = oben(0.30); o[2] = (0.0, 9.0)
    E4, _ = lauf(T, u, o)
    pruefe("uneinig_keine_stufe", E4["waende"]["f03"].get("stufe") is None and "uneinig" in (E4["waende"]["f03"].get("stufe_grund") or ""), str(E4["waende"]["f03"].get("stufe_grund")))
    o = oben(0.30); o[2] = None
    E5, _ = lauf(T, u, o)
    pruefe("ecke_ohne_band", E5["waende"]["f03"].get("stufe") is None, str(E5["waende"]["f03"].get("stufe_grund")))
    # (5) Schalter
    os.environ["RCPARK_ECKSTUFE"] = "0"
    E6, _ = lauf(T, u, oben(0.30)); del os.environ["RCPARK_ECKSTUFE"]
    pruefe("schalter_aus", "stufe" not in E6["waende"]["f03"] and "stufe_grund" not in E6["waende"]["f03"], "kein Stufenpfad")
    print("ROT: %s" % ROT if ROT else "alle OK")
    return 1 if ROT else 0


if __name__ == "__main__":
    sys.exit(main())
