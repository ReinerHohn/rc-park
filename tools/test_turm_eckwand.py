#!/usr/bin/env python3
"""test_turm_eckwand.py - Guard und Einbau der Wandlage aus Eck-Silhouetten (tools/turm_vektor.py eckwand_baender / eckwand_absatz / eckwand_korrekturen,
18.12.2026 P0-C), CPU, < 2 s. Synthetischer Turm 10 x 10 m (Waende n = +-x, +-y), Massliste-Ebenen 0,2 m zu weit aussen.
(1) beide Ecken einig -> Band 'unten' gesetzt (c = gemessen), Band 'oben' -> Absatz je Wand ab der Grenze z;
(2) Ecken uneinig (Wand gedreht: Lagen 0,3 m auseinander, Rest-MAD 0,05) -> Bestand mit Grund;
(3) eine Ecke ohne Eckpunkt / zu wenig Tangenten je Seite / Rest-MAD zu gross -> Bestand;
(4) Korrekturen: wl_<f> wird abgeschaltet und ek_<f> gesetzt; zweiter Lauf ohne Eck-Band stellt wl_<f> wieder her (idempotent);
(5) Nullkontrolle: ohne eckwand bleibt der Absatz unveraendert."""
import sys, os, copy
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
import turm_vektor as TV

ROT = []


def pruefe(name, ok, txt):
    print(("OK  " if ok else "ROT ") + name + ": " + txt)
    if not ok: ROT.append(name)


def massliste(aussen=0.2):
    # Waende im Umlauf nach Normalenwinkel: f01 (-x? nein) - wie massliste: sortiert nach atan2(n): -y (f02), +x (f00), +y (f03), -x (f01)
    W = [dict(fassade="f02", n=[0.0, -1.0], o=[5.0, 0.0], c=0.0 + aussen, w=aussen), dict(fassade="f00", n=[1.0, 0.0], o=[10.0, 5.0], c=10.0 + aussen, w=aussen),
         dict(fassade="f03", n=[0.0, 1.0], o=[5.0, 10.0], c=10.0 + aussen, w=aussen), dict(fassade="f01", n=[-1.0, 0.0], o=[0.0, 5.0], c=0.0 + aussen, w=aussen)]
    T = dict(waende=W, umlauf=[w["fassade"] for w in W], wandkopf=dict(z=37.0))
    T["ecken"] = [list(TV._schnitt(a, b)) for a, b in zip(W, W[1:] + W[:1])]
    return T


def punkt(x, y, sd=0.02, rest=0.05, nplus=10, nminus=10):
    return dict(x=x, y=y, sd=[sd, sd], linien=nplus + nminus, rest_mad=rest, rest_seite_plus=0.01, rest_seite_minus=0.01, n_plus=nplus, n_minus=nminus)


def ek(T, unten, oben, z=28.8):
    """unten/oben: Liste je Massliste-Ecke (x, y) oder dict-Punkt oder None."""
    E = []
    for k, c in enumerate(T["ecken"]):
        b = {}
        for nm, L, z0, z1 in (("unten", unten, z - 5.6, z - 0.6), ("oben", oben, z + 0.6, 35.0)):
            P = L[k]
            if P is not None: b[nm] = dict(z0=z0, z1=z1, foto=P if isinstance(P, dict) else punkt(*P))
        E.append(dict(ecke=[float(c[0]), float(c[1])], stufe=dict(z=z), baender=b))
    return dict(ecken=E)


def main():
    # Ecken der Massliste (aussen 0,2): f02/f00 (10.2,-0.2), f00/f03 (10.2,10.2), f03/f01 (-0.2,10.2), f01/f02 (-0.2,-0.2)
    T = massliste()
    wahr_u = [(10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (0.0, 0.0)]                  # Wahrheit unten: Turm 10 x 10
    wahr_o = [(9.7, 0.3), (9.7, 9.7), (0.3, 9.7), (0.3, 0.3)]                      # oben Absatz 0,3 m
    EW = TV.eckwand_baender(T, ek(T, wahr_u, wahr_o))
    ok1 = all(abs(EW["waende"][f]["unten"]["versatz_m"] + 0.2) < 1e-6 and abs(EW["waende"][f]["oben"]["versatz_m"] + 0.5) < 1e-6 for f in ("f00", "f01", "f02", "f03"))
    pruefe("einig_gesetzt", ok1, str({f: (b["unten"] and b["unten"]["versatz_m"], b["oben"] and b["oben"]["versatz_m"]) for f, b in EW["waende"].items()}))
    # Einbau wie massliste: c setzen, Absatz
    T2 = copy.deepcopy(T); T2["eckwand"] = EW
    for w in T2["waende"]:
        b = EW["waende"][w["fassade"]]; w["c"] = b["unten"]["c"]; w["w_sweep"] = w["w"]; w["w"] = round(w["c"] - float(np.dot(w["n"], w["o"])), 4); w["w_quelle"] = "eck_silhouette"
    T2["ecken"] = [list(TV._schnitt(a, b)) for a, b in zip(T2["waende"], T2["waende"][1:] + T2["waende"][:1])]
    AB = TV.eckwand_absatz(T2, dict(gueltig=False, waende={}))
    oben = TV.ecken_bei(T2, 30.0); unten = TV.ecken_bei(T2, 20.0)
    pruefe("absatz_gebaut", AB.get("gueltig") and all(abs(v["ruecksprung_m"] + 0.3) < 1e-6 and abs(v["z"] - 28.8) < 1e-6 for v in AB["waende"].values()),
           f"Ruecksprung {[v['ruecksprung_m'] for v in AB['waende'].values()]} ab z {[v['z'] for v in AB['waende'].values()]}")
    T2["absatz"] = AB; oben = TV.ecken_bei(T2, 30.0); unten = TV.ecken_bei(T2, 20.0)
    pruefe("ecken_bei", np.allclose(sorted(map(tuple, np.round(oben, 3))), sorted(wahr_o)) and np.allclose(sorted(map(tuple, np.round(unten, 3))), sorted(wahr_u)),
           f"unten {np.round(unten, 3).tolist()} oben {np.round(oben, 3).tolist()}")
    # (2) gedrehte Wand f03: Ecken (10,10) und (0,9.7) -> Lagen 0,3 auseinander, Rest 0,15 > Rest-MAD 0,05
    u2 = list(wahr_u); u2[2] = (0.0, 9.7)
    EW2 = TV.eckwand_baender(T, ek(T, u2, wahr_o))
    pruefe("gedreht_bestand", EW2["waende"]["f03"]["unten"] is None and "uneinig" in EW2["waende"]["f03"]["unten_grund"] and EW2["waende"]["f00"]["unten"] is not None,
           f"f03 unten: {EW2['waende']['f03'].get('unten_grund')}")
    # (3) Ecke fehlt / zu wenig Tangenten je Seite / Rest-MAD gross
    u3 = list(wahr_u); u3[1] = None
    u4 = list(wahr_u); u4[3] = punkt(0.0, 0.0, nminus=2)
    u5 = list(wahr_u); u5[0] = punkt(10.0, 0.0, rest=0.2)
    E3, E4, E5 = TV.eckwand_baender(T, ek(T, u3, wahr_o)), TV.eckwand_baender(T, ek(T, u4, wahr_o)), TV.eckwand_baender(T, ek(T, u5, wahr_o))
    pruefe("guard_fehlt", E3["waende"]["f00"]["unten"] is None and E3["waende"]["f03"]["unten"] is None and E3["waende"]["f01"]["unten"] is not None, E3["waende"]["f00"]["unten_grund"])
    pruefe("guard_seite", E4["waende"]["f01"]["unten"] is None and "je Seite" in E4["waende"]["f01"]["unten_grund"], E4["waende"]["f01"]["unten_grund"])
    pruefe("guard_rest", E5["waende"]["f02"]["unten"] is None and "Rest-MAD" in E5["waende"]["f02"]["unten_grund"], E5["waende"]["f02"]["unten_grund"])
    # (4) Korrekturen
    KK = [dict(id="wl_f00", art="wandversatz", fassade="f00", o=[10.0, 5.0], n=[1.0, 0.0], d=[0.0, 1.0], w_soll=0.2, angenommen=True, im_grundkoerper=True, quelle="tools/wandlage_fotokanten.py"),
          dict(id="x", art="messflaeche_anzug", fassade="f00", angenommen=True)]
    K1, g1 = TV.eckwand_korrekturen(KK, T2)
    wl = [k for k in K1 if k["id"] == "wl_f00"][0]; ekf = [k for k in K1 if k["id"] == "ek_f00"]
    pruefe("korrektur_gesetzt", wl["angenommen"] is False and wl.get("ersetzt_durch") == "ek_f00" and ekf and abs(ekf[0]["w_soll"] - 0.0) < 1e-6 and len(g1) == 4,
           f"wl_f00 angenommen {wl['angenommen']}, ek_f00 w_soll {ekf and ekf[0]['w_soll']}, gesetzt {g1}")
    K2, g2 = TV.eckwand_korrekturen(K1, T)
    wl2 = [k for k in K2 if k["id"] == "wl_f00"][0]
    pruefe("korrektur_idempotent", wl2["angenommen"] is True and "ersetzt_durch" not in wl2 and not any(k["id"].startswith("ek_") for k in K2) and len(K2) == 2 and not g2,
           f"wl_f00 wieder {wl2['angenommen']}, Eintraege {len(K2)}")
    # (5) Nullkontrolle: ohne eckwand bleibt der Absatz wie er war
    T3 = copy.deepcopy(T); AB0 = dict(gueltig=False, grund="x")
    pruefe("null_ohne_eckwand", TV.eckwand_absatz(T3, AB0) is AB0, "AB unveraendert")
    print("ERGEBNIS: " + ("alle gruen" if not ROT else "ROT " + ", ".join(ROT)))
    sys.exit(1 if ROT else 0)


if __name__ == "__main__":
    main()
