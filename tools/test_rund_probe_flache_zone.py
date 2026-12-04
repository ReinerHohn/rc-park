#!/usr/bin/env python3
"""test_rund_probe_flache_zone.py - Rundkoerper-QUERSCHNITT: als FLACH gemessene Erkennerzonen nehmen die Flaechenprobe nicht aus (04.12.2026, TOR55), < 3 s, nur CPU,
synthetisch (keine Bauwerkswerte).

Anlass (Bestand-Tor TOR55 Tuer f04 am runden Treppenturm, Kurzkette 0,58-0,62 gegen Bestand 0,756; Portal nach KET55 als NISCHE im Turm): OWLv2 meldete auf der
Tuerseite zwei riesige 'tuer'-Zonen (u -0,82..0,79, z 2,07..8,01 und z 6,58..12,05), die oeffnungen_wandbild selbst als FLACH gemessen hatte (Tiefe 0,00 bzw. -0,20 <
loch_stufe: keine Oeffnung). rund_aus_umriss.oeffnungen_lesen las sie trotzdem als Oeffnung -> oeffnungen_ausnehmen erklaerte ALLE Probe-Fenster der Sektoren -45..15
ueber z 2,5-10 fuer ungemessen ('misst Tuerblatt/Laibung') -> querschnitt_tor sah die Abflachung an der Tuerseite nicht (Fototextur d -0,08..-0,16, Fotokanten der
Schlitzfenster ~-0,19), der Silhouettenkreis stand dort bis 0,19 m vor dem gemessenen Portal.
Klasse: eine Ausnahmeregel (Oeffnung = ungemessen) griff auf Zonen, deren eigene Messung 'keine Oeffnung' sagt. Eine flache Zone liegt in der Wandflaeche - das
Probe-Fenster misst dort die Wand, die Begruendung der Ausnahme (Tuerblatt/Laibung liegt hinter der Wand) gilt nicht.
 A) oeffnungen_lesen: flache Zone (flach True), Koerper-vor-Wand-Zone und echte Tuer (flach False) -> nur die echte Tuer (+ fenster_auto) zaehlt; unentschiedene
    Zone (flach None) zaehlt weiter (keine Messung = vorsichtig ausnehmen).
 B) Querschnitt: Kreis r 1,60, Tuerseite (Sektor 0) in Wahrheit Sehne 0,18 m innen; flache Grosszone ueber z 2-10 -> Baender gueltig, Kappung Sektor 0 d -0,18
    ab Boden; das Tuerband (echte Tuer, Tuerblatt d -0,40) bleibt ungemessen und zieht die Kappung nicht tiefer.
    ROT-Probe alter Weg (flache Zone als Oeffnung): keine Kappung an der Tuerseite.
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rund_aus_umriss as RU
from pfade import temp_ordner

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)


R0, X0, Y0 = 1.60, 0.0, 0.0
# Wandebene der Tuerseite (Sektor 0 = +x): o auf der Sehne, d entlang +y, n = +x (aussen)
WAND = dict(o=[R0 - 0.18, -1.5], d=[0.0, 1.0], n=[1.0, 0.0])


def audit_ordner(alt=False):
    A = temp_ordner("test_rund_flach_")
    oa = {"f04": dict(WAND, innen=False, oeffnungen=[
        dict(klasse="tuer", zone=[0.6, 2.4, 2.0, 8.0], tiefe=0.0, flach=True),                       # OWLv2-Grosszone, selbst als flach gemessen
        dict(klasse="tuer", zone=[0.6, 2.4, 6.5, 12.0], tiefe=-0.2, flach=True),                      # zweite, ebenfalls flach
        dict(klasse="tuer", zone=[0.6, 2.4, 0.5, 9.0], tiefe=None, flach=True, koerper_vor_wand=True), # Koerper vor der Wand: keine Oeffnung
        dict(klasse="tuer", zone=[1.0, 2.0, 0.3, 2.6], tiefe=0.25, flach=False),                      # echte Tuer
        dict(klasse="tuer", zone=[5.0, 6.0, 0.3, 2.6], tiefe=None, flach=None, unentschieden=True)]   # unentschieden: zaehlt weiter
    )}
    if alt:                                                                                            # alter Weg: flach-Feld ignoriert (wie vor dem Fix)
        for e in oa["f04"]["oeffnungen"]: e.pop("flach", None); e.pop("koerper_vor_wand", None)
    json.dump(oa, open(os.path.join(A, "oeffnungen_aussen.json"), "w"))
    json.dump({"f04": dict(WAND, fenster=[dict(u0=1.0, u1=2.0, z0=0.3, z1=2.6)])}, open(os.path.join(A, "fenster_auto.json"), "w"))
    return A


def probe():
    """Probe-Baender Sektor -15/0/15: Tuerseite = Sehne 0,18 m innen (Sektor 0 d -0,18, Nachbarn innerhalb der Toleranz); Tuerband z 1,0-2,5 misst das Tuerblatt."""
    P = []
    for th, d in ((-15, -0.05), (0, -0.18), (15, -0.05)):
        for z0 in (1.0, 2.5, 4.0, 5.5, 7.0, 8.5):
            dd = -0.40 if (th == 0 and z0 == 1.0) else d
            P.append(dict(theta=th, z0=z0, z1=z0 + 1.5, r_kreis=R0, d=dd, tiefe=round(R0 + dd, 3), gueltig=True, grund=None, fotos=12, streuung=0.01, schaerfe=0.6))
    return P


print("A) oeffnungen_lesen: flache Zonen sind keine Oeffnung")
O = RU.oeffnungen_lesen(audit_ordner())
zonen = sorted((o["quelle"].split()[0], o["z0"], o["z1"]) for o in O)
pruef(("oeffnungen_aussen.json", 0.3, 2.6) in zonen, f"echte Tuer (flach False) zaehlt: {zonen}")
pruef(("fenster_auto.json", 0.3, 2.6) in zonen, "Tuer aus fenster_auto zaehlt")
pruef(not any(q == "oeffnungen_aussen.json" and z0 in (2.0, 6.5) for q, z0, _ in zonen), "flache OWLv2-Zonen (Tiefe 0,00 / -0,20) zaehlen nicht")
pruef(not any(q == "oeffnungen_aussen.json" and (z0, z1) == (0.5, 9.0) for q, z0, z1 in zonen), "Koerper-vor-Wand-Zone zaehlt nicht")
pruef(sum(1 for o in O if o["u0"] == 5.0) == 1, "unentschiedene Zone (flach None) zaehlt weiter")

print("B) Querschnitt Tuerseite: Abflachung trotz flacher Grosszone gemessen")
PR = probe(); n_oe = RU.oeffnungen_ausnehmen(PR, X0, Y0, RU.oeffnungen_lesen(audit_ordner()))
Q = RU.querschnitt_tor(PR, X0, Y0, tol=RU.PROBE_TOL, z_boden=0.0)
k0 = [k for k in Q["kappung"] if k["theta"] == 0]
pruef(len(k0) == 1, f"Kappung Sektor 0 vorhanden ({[(k['theta'], k['d']) for k in Q['kappung']]})")
if k0:
    pruef(abs(k0[0]["d"] + 0.18) < 0.011, f"Kappung d {k0[0]['d']} = Sehne -0,18 (Tuerblatt -0,40 zieht nicht mit)")
    pruef(k0[0]["z0"] == 0.0 and k0[0]["z1"] >= 10.0, f"Kappung z {k0[0]['z0']}..{k0[0]['z1']} ab Boden bis Probenende")
tb = [p for p in PR if p["theta"] == 0 and p["z0"] == 1.0][0]
pruef(not tb["gueltig"] and tb.get("oeffnung"), "Tuerband (echte Tuer) bleibt ungemessen")
pruef(all(p["gueltig"] for p in PR if p["theta"] == 0 and p["z0"] >= 2.5), "Baender ueber der Tuer (nur flache Zonen) gueltig")

print("ROT-Probe alter Weg: flache Zonen als Oeffnung gelesen")
PR2 = probe(); RU.oeffnungen_ausnehmen(PR2, X0, Y0, RU.oeffnungen_lesen(audit_ordner(alt=True)))
Q2 = RU.querschnitt_tor(PR2, X0, Y0, tol=RU.PROBE_TOL, z_boden=0.0)
pruef(not [k for k in Q2["kappung"] if k["theta"] == 0], f"alter Weg: keine Kappung an der Tuerseite (Befund TOR55) - {[(k['theta'], k['d']) for k in Q2['kappung']]}")

print(f"\n{'ALLE PRUEFUNGEN BESTANDEN' if not fehler else str(len(fehler)) + ' FEHLER'}")
sys.exit(1 if fehler else 0)
