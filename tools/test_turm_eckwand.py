#!/usr/bin/env python3
"""test_turm_eckwand.py - Guard und Einbau der Wandlage aus Eck-Silhouetten (tools/turm_vektor.py eckwand_baender / eckwand_absatz / eckwand_korrekturen,
18.12.2026 P0-C), CPU, < 2 s. Synthetischer Turm 10 x 10 m (Waende n = +-x, +-y), Massliste-Ebenen 0,2 m zu weit aussen.
(1) beide Ecken einig -> Band 'unten' gesetzt, Band 'oben' -> Absatz je Wand ab der Grenze z;
(2) GEDREHTE Wand (f03 um 1,5 Grad): Foto-Ecken + Flaechen-Drehung einig -> Gerade durch beide Punkte (Lage + Drehung) gesetzt; ohne Flaechenquelle bzw.
    Flaeche uneinig -> Bestand mit Grund; gedrehte Wand im Einbau: Ecken = Schnitt, Absatz behaelt die Drehung;
(3) eine Ecke ohne Eckpunkt / zu wenig Tangenten je Seite / Rest-MAD zu gross -> Bestand;
(4) oberes Band aus EINER Ecke = ANNAHME; Sweep je Hoehenband widerspricht -> nicht gesetzt, stimmt -> gesetzt;
(5) Korrekturen: wl_<f> abgeschaltet, ek_<f> mit w_soll im Rahmen; zweiter Lauf ohne Eck-Band stellt wl_<f> wieder her (idempotent);
(6) Nullkontrolle: ohne eckwand bleibt der Absatz unveraendert."""
import sys, os, copy, math
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
import turm_vektor as TV
os.environ["RCPARK_ECKWAND_DREHUNG"] = "1"   # Drehungs-Pruefungen; Standard im Bau ist AUS (OOM-Befund 18.12.)

ROT = []


def pruefe(name, ok, txt):
    print(("OK  " if ok else "ROT ") + name + ": " + txt)
    if not ok: ROT.append(name)


def massliste(aussen=0.2):
    # Umlauf nach Normalenwinkel wie massliste: -y (f02), +x (f00), +y (f03), -x (f01); Ecke k = Schnitt Wand k / k+1
    W = [dict(fassade="f02", id="f02_wand", n=[0.0, -1.0], o=[5.0, 0.0], c=0.0 + aussen, w=aussen), dict(fassade="f00", id="f00_wand", n=[1.0, 0.0], o=[10.0, 5.0], c=10.0 + aussen, w=aussen),
         dict(fassade="f03", id="f03_wand", n=[0.0, 1.0], o=[5.0, 10.0], c=10.0 + aussen, w=aussen), dict(fassade="f01", id="f01_wand", n=[-1.0, 0.0], o=[0.0, 5.0], c=0.0 + aussen, w=aussen)]
    T = dict(waende=W, umlauf=[w["fassade"] for w in W], wandkopf=dict(z=37.0))
    T["ecken"] = [list(TV._schnitt(a, b)) for a, b in zip(W, W[1:] + W[:1])]
    return T


def punkt(x, y, sd=0.02, rest=0.05, nplus=10, nminus=10):
    return dict(x=x, y=y, sd=[sd, sd], linien=nplus + nminus, rest_mad=rest, rest_seite_plus=0.01, rest_seite_minus=0.01, n_plus=nplus, n_minus=nminus)


def ek(T, unten, oben, z=28.8):
    E = []
    for k, c in enumerate(T["ecken"]):
        b = {}
        for nm, L, z0, z1 in (("unten", unten, z - 5.6, z - 0.6), ("oben", oben, z + 0.6, 35.0)):
            P = L[k]
            if P is not None: b[nm] = dict(z0=z0, z1=z1, foto=P if isinstance(P, dict) else punkt(*P))
        E.append(dict(ecke=[float(c[0]), float(c[1])], stufe=dict(z=z), baender=b))
    return dict(ecken=E, z_grenze=z)


def einbau(T, EW):
    """wie turm_vektor.massliste: unteres Band setzt n + c, Ecken neu."""
    T2 = copy.deepcopy(T); T2["eckwand"] = EW
    for w in T2["waende"]:
        b = (EW["waende"].get(w["fassade"]) or {}).get("unten")
        if not b: continue
        w["n_rahmen"] = list(w["n"]); w["w_sweep"] = w["w"]; w["n"] = list(b["n"]); w["c"] = b["c"]; w["drehung_grad"] = b["drehung_grad"]
        w["w"] = round(w["c"] - float(np.dot(w["n"], w["o"])), 4); w["w_quelle"] = "eck_silhouette"
    T2["ecken"] = [list(TV._schnitt(a, b)) for a, b in zip(T2["waende"], T2["waende"][1:] + T2["waende"][:1])]
    return T2


def main():
    T = massliste()
    wahr_u = [(10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (0.0, 0.0)]                  # Wahrheit unten: Turm 10 x 10
    wahr_o = [(9.7, 0.3), (9.7, 9.7), (0.3, 9.7), (0.3, 0.3)]                      # oben Absatz 0,3 m
    EW = TV.eckwand_baender(T, ek(T, wahr_u, wahr_o))
    ok1 = all(abs(EW["waende"][f]["unten"]["versatz_m"] + 0.2) < 1e-6 and abs(EW["waende"][f]["oben"]["c"] - EW["waende"][f]["unten"]["c"] + 0.3) < 1e-6 for f in ("f00", "f01", "f02", "f03"))
    pruefe("einig_gesetzt", ok1, str({f: (b["unten"] and b["unten"]["versatz_m"], b["oben"] and round(b["oben"]["c"] - b["unten"]["c"], 3)) for f, b in EW["waende"].items()}))
    T2 = einbau(T, EW); AB = TV.eckwand_absatz(T2, dict(gueltig=False, waende={}))
    pruefe("absatz_gebaut", AB.get("gueltig") and all(abs(v["ruecksprung_m"] + 0.3) < 1e-6 and abs(v["z"] - 28.8) < 1e-6 for v in AB["waende"].values()),
           f"Ruecksprung {[v['ruecksprung_m'] for v in AB['waende'].values()]} ab z {[v['z'] for v in AB['waende'].values()]}")
    T2["absatz"] = AB; oben = TV.ecken_bei(T2, 30.0); unten = TV.ecken_bei(T2, 20.0)
    pruefe("ecken_bei", np.allclose(sorted(map(tuple, np.round(oben, 3))), sorted(wahr_o)) and np.allclose(sorted(map(tuple, np.round(unten, 3))), sorted(wahr_u)),
           f"unten {np.round(unten, 3).tolist()} oben {np.round(oben, 3).tolist()}")
    # (2) gedrehte Wand f03: Ecke NW (Ecke 2 = f03/f01) 0,26 m tiefer -> Gerade (10,10)-(0,9.74) = 1,49 Grad; oben gleiche Drehung, 0,3 m zurueck
    g = math.degrees(math.atan2(0.26, 10.0))
    u2 = list(wahr_u); u2[2] = (0.0, 9.74); o2 = list(wahr_o); o2[1] = (9.7, 9.7); o2[2] = (0.3, 9.7 - 0.26 * 0.94)
    FD_ok = {"f03": dict(grad=round(g, 3), sd=0.05, quelle="Sweep test")}
    FD_neb = {"f03": dict(grad=0.2, sd=0.05, quelle="Sweep test")}
    E_ok = TV.eckwand_baender(T, ek(T, u2, o2), FD_ok); E_ohne = TV.eckwand_baender(T, ek(T, u2, o2)); E_neb = TV.eckwand_baender(T, ek(T, u2, o2), FD_neb)
    b3 = E_ok["waende"]["f03"]["unten"]
    pruefe("gedreht_gesetzt", b3 is not None and abs(b3["drehung_grad"] - g) < 0.01 and b3["rest_m"] < 1e-6, f"f03 unten Drehung {b3 and b3['drehung_grad']} (soll {g:.3f}), {b3 and b3['drehung_quelle']}")
    pruefe("gedreht_ohne_flaeche_bestand", E_ohne["waende"]["f03"]["unten"] is None and "uneinig" in E_ohne["waende"]["f03"]["unten_grund"], E_ohne["waende"]["f03"]["unten_grund"])
    pruefe("gedreht_flaeche_uneinig_bestand", E_neb["waende"]["f03"]["unten"] is None and "uneinig" in E_neb["waende"]["f03"]["unten_grund"], E_neb["waende"]["f03"]["unten_grund"])
    T3 = einbau(T, E_ok); A3 = TV.eckwand_absatz(T3, dict(gueltig=False, waende={})); T3["absatz"] = A3
    e_u = np.asarray(TV.ecken_bei(T3, 20.0)); e_o = np.asarray(TV.ecken_bei(T3, 30.0))
    pruefe("gedreht_einbau", np.allclose(e_u[1], [10, 10], atol=1e-3) and np.allclose(e_u[2], [0, 9.74], atol=1e-3) and A3.get("gueltig") and abs(A3["waende"]["f03"]["ruecksprung_m"] + 0.3 * math.cos(math.radians(g))) < 0.01,
           f"Ecken unten NE {np.round(e_u[1], 3).tolist()} NW {np.round(e_u[2], 3).tolist()}, f03 Ruecksprung {A3.get('waende', {}).get('f03', {}).get('ruecksprung_m')}, oben NE {np.round(e_o[1], 3).tolist()}")
    # (3) Ecke fehlt / zu wenig Tangenten je Seite / Rest-MAD gross
    u3 = list(wahr_u); u3[1] = None
    u4 = list(wahr_u); u4[3] = punkt(0.0, 0.0, nminus=2)
    u5 = list(wahr_u); u5[0] = punkt(10.0, 0.0, rest=0.2)
    E3, E4, E5 = TV.eckwand_baender(T, ek(T, u3, wahr_o)), TV.eckwand_baender(T, ek(T, u4, wahr_o)), TV.eckwand_baender(T, ek(T, u5, wahr_o))
    pruefe("guard_fehlt", E3["waende"]["f00"]["unten"] is None and E3["waende"]["f03"]["unten"] is None and E3["waende"]["f01"]["unten"] is not None, E3["waende"]["f00"]["unten_grund"])
    pruefe("guard_seite", E4["waende"]["f01"]["unten"] is None and "je Seite" in E4["waende"]["f01"]["unten_grund"], E4["waende"]["f01"]["unten_grund"])
    pruefe("guard_rest", E5["waende"]["f02"]["unten"] is None and "Rest-MAD" in E5["waende"]["f02"]["unten_grund"], E5["waende"]["f02"]["unten_grund"])
    # (4) oberes Band aus EINER Ecke: SO oben (Ecke 0) unscharf -> f00 oben aus NE + Drehung unten = ANNAHME; Sweep widerspricht / stimmt
    o6 = list(wahr_o); o6[0] = punkt(9.5, 0.5, rest=0.3)
    E6 = TV.eckwand_baender(T, ek(T, wahr_u, o6)); b6 = E6["waende"]["f00"]["oben"]
    pruefe("oben_eine_ecke_annahme", b6 is not None and (b6.get("annahme") or "").startswith("ANNAHME") and abs(b6["c"] - 9.7) < 1e-6, f"f00 oben {b6 and b6['c']} {b6 and b6.get('annahme', '')[:80]}")
    T6 = einbau(T, E6)
    for nm, sw, soll in (("oben_sweep_widerspricht", dict(r_roh=0.0, sigma=0.02), False), ("oben_sweep_stimmt", dict(r_roh=-0.28, sigma=0.05), True)):
        T6b = copy.deepcopy(T6); A6 = TV.eckwand_absatz(T6b, dict(gueltig=False, waende={}, bewertung=[dict(fassade="f00", sweep=sw)]))
        hat = "f00" in (A6.get("waende") or {})
        pruefe(nm, hat == soll, f"f00 Absatz {'gesetzt' if hat else 'nicht gesetzt'}: {T6b['eckwand']['waende']['f00'].get('oben_grund') or (T6b['eckwand']['waende']['f00']['oben'] or {}).get('gegenprobe_sweep')}")
    # (5) Korrekturen
    KK = [dict(id="wl_f00", art="wandversatz", fassade="f00", o=[10.0, 5.0], n=[1.0, 0.0], d=[0.0, 1.0], w_soll=0.2, angenommen=True, im_grundkoerper=True, quelle="tools/wandlage_fotokanten.py"),
          dict(id="x", art="messflaeche_anzug", fassade="f00", angenommen=True)]
    K1, g1 = TV.eckwand_korrekturen(KK, T2)
    wl = [k for k in K1 if k["id"] == "wl_f00"][0]; ekf = [k for k in K1 if k["id"] == "ek_f00"]
    K3, _ = TV.eckwand_korrekturen(KK, T3); ek3 = [k for k in K3 if k["id"] == "ek_f03"][0]
    pruefe("korrektur_gesetzt", wl["angenommen"] is False and wl.get("ersetzt_durch") == "ek_f00" and ekf and abs(ekf[0]["w_soll"] - 0.0) < 1e-6 and len(g1) == 4
           and np.allclose(ek3["n"], [0, 1]) and abs(ek3["w_soll"] - (-0.13)) < 1e-3,
           f"wl_f00 angenommen {wl['angenommen']}, ek_f00 w_soll {ekf and ekf[0]['w_soll']}, gedreht ek_f03 w_soll {ek3['w_soll']} (soll -0,13 an o) n {ek3['n']}")
    # (5b) Leser im Rahmen: wandversatz_fassade mit Punkt p folgt der gedrehten Wand (Ortsteine: gebaute Ecke), Abschnitt (Absatz) ebenso
    import json, tempfile, bauteile as BT
    KA = K3 + TV.abschnitt_korrekturen(T3)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh: json.dump(dict(korrekturen=KA), fh); kj = fh.name
    o3 = np.array([5.0, 10.0]); n3 = np.array([0.0, 1.0])
    w_nw = BT.wandversatz_fassade(kj, o3, n3, p=[0.0, 9.74]); w_ne = BT.wandversatz_fassade(kj, o3, n3, p=[10.0, 10.0]); w_mid = BT.wandversatz_fassade(kj, o3, n3)
    w_nw_o = BT.wandversatz_fassade(kj, o3, n3, z=(30.0, 31.0), p=[0.3, 9.7 - 0.26 * 0.94])
    os.unlink(kj)
    pruefe("leser_gedreht", abs(w_nw + 0.26) < 2e-3 and abs(w_ne - 0.0) < 2e-3 and abs(w_mid + 0.13) < 2e-3 and abs(w_nw_o - (-0.26 * 0.94 - 0.3)) < 0.01,
           f"w an NW {w_nw:+.3f} (soll -0,26), NE {w_ne:+.3f} (0), Mitte ohne p {w_mid:+.3f} (-0,13), oben NW {w_nw_o:+.3f} (soll {-0.26 * 0.94 - 0.3:+.3f})")
    K2, g2 = TV.eckwand_korrekturen(K1, T)
    wl2 = [k for k in K2 if k["id"] == "wl_f00"][0]
    pruefe("korrektur_idempotent", wl2["angenommen"] is True and "ersetzt_durch" not in wl2 and not any(k["id"].startswith("ek_") for k in K2) and len(K2) == 2 and not g2,
           f"wl_f00 wieder {wl2['angenommen']}, Eintraege {len(K2)}")
    # (6) Nullkontrolle: ohne eckwand bleibt der Absatz wie er war
    T4 = copy.deepcopy(T); AB0 = dict(gueltig=False, grund="x")
    pruefe("null_ohne_eckwand", TV.eckwand_absatz(T4, AB0) is AB0, "AB unveraendert")
    print("ERGEBNIS: " + ("alle gruen" if not ROT else "ROT " + ", ".join(ROT)))
    sys.exit(1 if ROT else 0)


if __name__ == "__main__":
    main()
