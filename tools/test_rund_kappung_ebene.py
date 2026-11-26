#!/usr/bin/env python3
"""test_rund_kappung_ebene.py - Rundkoerper-KAPPUNG als EINE Ebene + Probe-Fenster ueber Oeffnungen (25.11.2026), < 5 s, nur CPU, synthetisch (keine Bauwerkswerte).

Anlass (Kette 1122zf, Tuer am Treppenturm Nord: F1 0,81 -> 0,63, Befund am Foto + Wolke): die Kappungen zweier Nachbarsektoren (rund_aus_umriss.querschnitt_tor ->
bauteile.rund_kappen) schnitten sich genau an der rechten Tuerkante -> senkrechter KNICK ueber die ganze Turmhoehe, die Wolke zeigt dort EINE Ebene; und das Probe-Band
ueber der Tuer mass das Tuerblatt statt der Turmflaeche (Kappung zu tief).
 A) Sehne x <= 1,18 an einem Kreis r 1,30: Sektor 0 und 15 melden je eine Kappung -> kappung_zusammenfassen: EINE Ebene (Sektor 0); Modellflaeche weicht im Winkel
    0..20 Grad hoechstens 1 cm von der Sehne ab. ROT-Probe alter Weg (zwei Ebenen): Knick, Abweichung > 3 cm.
 B) Gegenprobe echter Polygonknick (Sektor 15 0,30 tiefer): bleibt getrennt.
 C) Wolken-VETO: Probe erlaubt das Zusammenfassen knapp, die Wolke liegt auf zwei Ebenen -> getrennt; Wolke auf der Sehne -> zusammengefasst.
 D) oeffnungen_ausnehmen: Probe-Baender vor einer Tuer (Tuerblatt d -0,30) zaehlen nicht, ein Schlitz (< halbe Fensterflaeche) und eine Oeffnung auf einer fernen
    Wand schon; Kappung d -0,08 statt -0,20 (ROT-Probe alter Weg: mit den Tuerbaendern -0,20)."""
import sys, os, math, copy, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rund_aus_umriss as RU

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)


R0 = 1.30


def band(theta, z0, d, gueltig=True):
    return dict(theta=theta, z0=z0, z1=z0 + 1.5, r_kreis=R0, d=d, tiefe=round(R0 + d, 3), gueltig=gueltig, grund=None, fotos=12, streuung=0.01, schaerfe=0.6)


def flaeche(kap, phi):
    """Radius des gekappten Kreises je Winkel (Grad) - wie bauteile.rund_kappen (Halbraeume n.X <= abstand)."""
    r = np.full(np.shape(phi), R0)
    for k in kap:
        c = np.cos(np.radians(phi - k["theta"])); r = np.where(c > 1e-3, np.minimum(r, k["abstand"] / np.maximum(c, 1e-3)), r)
    return r


# ---- A) Sehne: zwei Sektor-Kappungen -> eine Ebene ----
print("A) kappung_zusammenfassen: Sehne x <= 1,18")
XS = 1.18
tief15 = XS / math.cos(math.radians(15))                                     # wahre Flaechentiefe im Sektor 15 (1,222)
PR = [band(0, z, XS - R0 + e) for z, e in ((0.0, 0.0), (1.5, -0.01), (3.0, 0.01))] + [band(15, z, -0.09 + e) for z, e in ((0.0, 0.0), (1.5, -0.01))] + \
     [band(30, z, 0.0) for z in (0.0, 1.5, 3.0)] + [band(-15, z, -0.02) for z in (0.0, 1.5, 3.0)]
Q = RU.querschnitt_tor(PR, 0.0, 0.0)
pruef(sorted(k["theta"] for k in Q["kappung"]) == [0, 15], f"querschnitt_tor: Kappung je Sektor {[(k['theta'], k['abstand']) for k in Q['kappung']]} (Ausgangslage wie 1122zf)")
phi = np.linspace(0, 20, 81); wahr = np.minimum(R0, XS / np.cos(np.radians(phi)))
alt = flaeche(Q["kappung"], phi); knick = float(np.max(np.abs(alt - wahr)))
pruef(knick > 0.03, f"ROT-Probe alter Weg (zwei Ebenen): Abweichung von der Sehne bis {knick:.3f} m (Knick)")
kap, ber = RU.kappung_zusammenfassen(Q["kappung"], 0.0, 0.0, tol=Q["toleranz"])
neu = flaeche(kap, phi); ab = float(np.max(np.abs(neu - wahr)))
pruef(len(kap) == 1 and kap[0]["theta"] == 0 and kap[0].get("zusammengefasst") == [0, 15], f"EINE Kappung (Sektor {kap[0]['theta'] if kap else None}, zusammengefasst {kap[0].get('zusammengefasst') if kap else None}); {ber[0]['urteil'] if ber else ''}")
pruef(ab <= 0.012, f"Modellflaeche weicht von der Sehne hoechstens {ab:.3f} m ab (<= 0,012)")
pruef(kap and kap[0]["z0"] == min(k["z0"] for k in Q["kappung"]) and kap[0]["z1"] == max(k["z1"] for k in Q["kappung"]), "Hoehenbereich = Vereinigung der Sektor-Kappungen")

# ---- B) Gegenprobe: echter Knick ----
print("B) Gegenprobe Polygonknick")
PRb = [band(0, z, -0.10) for z in (0.0, 1.5, 3.0)] + [band(15, z, -0.30) for z in (0.0, 1.5)] + [band(30, z, 0.0) for z in (0.0, 1.5)]
Qb = RU.querschnitt_tor(PRb, 0.0, 0.0); kb, bb = RU.kappung_zusammenfassen(Qb["kappung"], 0.0, 0.0, tol=Qb["toleranz"])
pruef(sorted(k["theta"] for k in kb) == [0, 15], f"Sektor 15 0,20 m tiefer: getrennt ({bb[0]['urteil'] if bb else None}; Pruefung {bb[0]['pruef'] if bb else None})")

# ---- C) Wolken-Veto ----
print("C) Wolke nur Veto")
PRc = [band(0, z, -0.10) for z in (0.0, 1.5, 3.0)] + [band(15, z, -0.15) for z in (0.0, 1.5)]
Qc = RU.querschnitt_tor(PRc, 0.0, 0.0)
rng = np.random.default_rng(2)
def wolke(kap_):
    ph = rng.uniform(-12, 28, 30000); z = rng.uniform(0.0, 3.0, ph.size); r = flaeche(kap_, ph) + rng.normal(0, 0.01, ph.size)
    return np.c_[r * np.cos(np.radians(ph)), r * np.sin(np.radians(ph)), z].astype(np.float32)
k_ohne, _ = RU.kappung_zusammenfassen(Qc["kappung"], 0.0, 0.0, tol=Qc["toleranz"])
pruef(len(k_ohne) == 1, f"ohne Wolke: Probe erlaubt EINE Ebene ({len(k_ohne)} Kappung)")
k_v, b_v = RU.kappung_zusammenfassen(Qc["kappung"], 0.0, 0.0, tol=Qc["toleranz"], W=wolke(Qc["kappung"]))
pruef(len(k_v) == 2 and "Veto" in b_v[0]["urteil"], f"Wolke auf zwei Ebenen: Veto -> getrennt ({b_v[0]['urteil']}, {b_v[0].get('wolke')})")
k_e, b_e = RU.kappung_zusammenfassen(Qc["kappung"], 0.0, 0.0, tol=Qc["toleranz"], W=wolke(k_ohne))
pruef(len(k_e) == 1, f"Wolke auf einer Ebene: zusammengefasst ({b_e[0]['urteil']}, {b_e[0].get('wolke')})")

# ---- D) Probe-Fenster ueber Oeffnungen ----
print("D) oeffnungen_ausnehmen")
PRd = [band(0, 0.0, -0.30), band(0, 1.5, -0.30), band(0, 3.0, -0.10), band(0, 4.5, -0.06)]
# Wandebene x = 1,22 (Sehne), u entlang +y; Tuer u -0,5..0,5 (y), z 0..3,0; Schlitz u -0,05..0,05 z 3,2..3,8; Fremde Tuer auf einer Wand 3 m weiter aussen
WA = dict(o=[1.22, 0.0], d=[0.0, 1.0], n=[1.0, 0.0]); WF = dict(o=[4.5, 0.0], d=[0.0, 1.0], n=[1.0, 0.0])
OE = [dict(WA, u0=-0.5, u1=0.5, z0=0.0, z1=3.0, quelle="Tuer"), dict(WA, u0=-0.05, u1=0.05, z0=3.2, z1=3.8, quelle="Schlitz"), dict(WF, u0=-0.5, u1=0.5, z0=4.5, z1=6.0, quelle="fern")]
alt_d = RU.querschnitt_tor(copy.deepcopy(PRd), 0.0, 0.0)["kappung"]
pruef(alt_d and alt_d[0]["d"] <= -0.18, f"ROT-Probe alter Weg (Tuerbaender gezaehlt): Kappung d {alt_d[0]['d'] if alt_d else None} (Tuerblatt zieht die Flaeche nach innen)")
n = RU.oeffnungen_ausnehmen(PRd, 0.0, 0.0, OE)
pruef(n == 2 and [p["z0"] for p in PRd if p.get("oeffnung")] == [0.0, 1.5], f"Tuerbaender ausgenommen ({n}: {[p['z0'] for p in PRd if p.get('oeffnung')]}); Schlitz/ferne Wand nicht")
kd = RU.querschnitt_tor(PRd, 0.0, 0.0)["kappung"]
pruef(kd and abs(kd[0]["d"] + 0.08) <= 0.011 and kd[0]["z0"] == 0.0, f"Kappung aus den Wandbaendern: d {kd[0]['d'] if kd else None} (Soll -0,08), ab z {kd[0]['z0'] if kd else None}")

print("FEHLER:", len(fehler)); sys.exit(1 if fehler else 0)
