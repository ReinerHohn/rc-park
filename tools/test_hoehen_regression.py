#!/usr/bin/env python3
"""test_hoehen_regression.py - Nullpunkt oder Massstab? (tools/hand_vergleich.py hoehen_regression, 25.11.2026, Befund 1122zf: Kette +0,40 m Median gegen schwab_v3).
Synthetisch, ohne Bibliotheken, < 1 s:
  A  Kette = 0,14 + 1,03 x Hand (Nullpunkt 0,14 wie DGM1-Paar, Massstab +3 %) -> a 0,14, b +3 %, Nullpunkt einig, Massstab signifikant; DOM1: Kette k 0,965,
     Referenz k 1,007 -> 'Laser stuetzt die REFERENZ'.
  R  ROTE PROBE (Zirkel 21.11.): die Sollwerte ueber 11,42 m sind mit dem KETTEN-Verhaeltnis 'berichtigt' und das Original fehlt -> b nahe 0, Massstab NICHT
     signifikant (genau das versteckte den Massstab im Lauf 1122zf). Mit hand_original wird er wieder sichtbar (A).
  N  reiner Nullpunkt (Kette = Hand + 0,40) -> b ~ 0, nicht signifikant, a 0,40 ANDERS als DGM1 0,14.
  E  echte Zahlen 1122zf (11 Paare, Originale): a +0,14 +- 0,04, b +2,88 +- 0,17 %.
"""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hand_vergleich as HV

F = 0
def pruef(ok, t):
    global F
    print(("    ok    " if ok else "    FEHLER ") + t)
    if not ok: F += 1

HOEHEN = {"schwelle_unten", "holm_oben", "traufe_z", "anschluss_z", "mitte_z", "scheitel", "scheitel_aussen", "sohlbank_z", "spitze_z", "krempe_z", "traufe"}
HAND = [("galerie", "schwelle_unten", 10.22), ("galerie", "holm_oben", 11.42), ("vordach", "traufe_z", 16.09), ("vordach", "anschluss_z", 19.43), ("uhr", "mitte_z", 31.25),
        ("tor", "scheitel", 6.42), ("tor", "scheitel_aussen", 6.72), ("rundbogenfenster", "sohlbank_z", 22.59), ("laterne", "spitze_z", 51.76), ("laterne", "krempe_z", 47.0),
        ("treppenturm", "traufe", 11.57)]


def fall(kette, berichtige=False, original=True):
    """-> (erg, R) wie in hand_vergleich.main: Sollwerte ueber 11,42 m mit dem Kettenverhaeltnis berichtigt (wie 21.11.), Originale unter hand_original."""
    erg = {}; R = dict(bauteile=[])
    ro = {}
    for b, k, h in HAND:
        soll = h
        if berichtige and h > 11.42: soll = round(11.42 + (h - 11.42) * 1.034, 2); ro.setdefault(b, {})[k] = h
        erg.setdefault(b, dict(bauteil=b, masse={}))["masse"][k] = dict(soll=soll, ist=round(kette(h), 3), ok=False)
    for b in erg: R["bauteile"].append(dict(bauteil=b, **({"hand_original": ro[b]} if (original and b in ro) else {})))
    return list(erg.values()), R


with tempfile.TemporaryDirectory() as T:
    KA, RA = os.path.join(T, "kette", "audit"), os.path.join(T, "ref", "audit"); os.makedirs(KA); os.makedirs(RA)
    json.dump(dict(massstab_k=0.965, median_modell_minus_laser_m=1.43), open(os.path.join(KA, "hoehe_gegen_dom1.json"), "w"))
    json.dump(dict(massstab_k=1.007, median_modell_minus_laser_m=-0.28), open(os.path.join(RA, "hoehe_gegen_dom1.json"), "w"))
    rp = os.path.join(RA, "boden_dgm1.json"); bel = dict(wert_m=0.142, unsicherheit_m=0.01)
    print("test_hoehen_regression:")
    e, R = fall(lambda h: 0.14 + 1.03 * h, berichtige=True)
    r = HV.hoehen_regression(e, R, HOEHEN, bel, KA, rp)
    pruef(r and abs(r["a_m"] - 0.14) < 0.02 and abs(r["b_prozent"] - 3.0) < 0.1, f"A: a {r and r['a_m']} m, b {r and r['b_prozent']} %")
    pruef(r and r["nullpunkt_einig"] and r["massstab_signifikant"] and len(r["referenz_berichtigt"]) == sum(1 for _, _, h in HAND if h > 11.42), f"A: Nullpunkt einig mit DGM1, Massstab signifikant, alle berichtigten Sollwerte erkannt")
    pruef(r and "REFERENZ" in r.get("urteil_massstab", "") and r["dom1"]["gleiche_richtung"], f"A: DOM1 stuetzt die Referenz ({r and r.get('urteil_massstab')})")
    e, R = fall(lambda h: 0.14 + 1.03 * h, berichtige=True, original=False)
    r = HV.hoehen_regression(e, R, HOEHEN, bel, KA, rp)
    pruef(r and not r["massstab_signifikant"], f"R: ROTE PROBE berichtigte Sollwerte ohne Original verstecken den Massstab (b {r and r['b_prozent']} +- {r and r['b_sigma_prozent']} %)")
    e, R = fall(lambda h: h + 0.40)
    r = HV.hoehen_regression(e, R, HOEHEN, bel, KA, rp)
    pruef(r and not r["massstab_signifikant"] and abs(r["a_m"] - 0.40) < 0.02 and not r["nullpunkt_einig"], f"N: reiner Nullpunkt 0,40 -> kein Massstab, a anders als DGM1 ({r and r['text'][:120]})")
    K = dict(zip([(b, k) for b, k, _ in HAND], (10.73, 11.97, 16.62, 20.19, 32.273, 6.666, 7.121, 23.44, 53.41, 48.46, 11.88)))
    erg = {}
    for b, k, h in HAND: erg.setdefault(b, dict(bauteil=b, masse={}))["masse"][k] = dict(soll=h, ist=K[(b, k)], ok=False)
    r = HV.hoehen_regression(list(erg.values()), dict(bauteile=[]), HOEHEN, bel, KA, rp)
    pruef(r and abs(r["a_m"] - 0.139) < 0.005 and abs(r["b_prozent"] - 2.88) < 0.02 and abs(r["b_sigma_prozent"] - 0.17) < 0.02, f"E: 1122zf a {r and r['a_m']} +- {r and r['a_sigma_m']}, b {r and r['b_prozent']} +- {r and r['b_sigma_prozent']} %")
    print(f"test_hoehen_regression: {F} Fehler")
sys.exit(1 if F else 0)
