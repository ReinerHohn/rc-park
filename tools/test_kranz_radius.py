#!/usr/bin/env python3
"""test_kranz_radius.py - fester synthetischer Test (25.11.2026): KRANZ-RADIUS eines Rundkoerpers (rund_aus_umriss.kranz_radius in kranz_messen).
Anlass: Nutzerbefund Kette 1122zd ("so ganz viele komische eckige Quader ... war mal besser"): Treppenturm mit breiter Scheibe r 2,08 m (0,5 m Ausladung) statt Gesims
r 1,85 (Handmass M-054: Schaft 1,56, Gesims bis r 1,85). Ursache: kranz_messen nahm den Radius als Median ALLER Silhouetten-Zonenhoehen (z 11,25..13,75); die Hoehen
UEBER der gemessenen Oberkante 11,90 sind Haube/angebautes Dach (r 2,06-2,10), kein Kranz. Die Fotokanten-Spitze der Oberkante lag bei r 1,85.
Verwandt: tools/test_rund_kranz.py (Hoehen, L31), tools/test_kegeldach_rund.py. Szene = Profil + Kantenpunkte wie 1122zd (koerper_auto.json rund0 umriss.kranz).
 ROT:  alter Weg (Zonenmedian) -> r 2,075.
 A: Fotokanten-Ring bei r 1,85 (Ober- und Unterkante) -> r 1,85 +- 0,05, Quelle Fotokanten.
 B: keine Kanten, Wolke liefert die Hoehen -> Silhouette nur im Kranzband (kleiner als Zonenmedian), Quelle im Audit.
 C: Gegenprobe echter breiter Kranz (Kanten r 2,07 = Silhouette) -> r bleibt 2,07 (kein falsches Schrumpfen).
 D: Guard: Kanten-Radius nicht ueber dem Schaft (Fuge am Schaft) -> nicht genommen, Silhouette im Band.
 E: kranz_einbauen baut den Kranz mit dem neuen Radius (Profil-Hoechstradius im Kranz <= 1,90).
Ohne Objektdaten, CPU, < 5 s."""
import sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rund_aus_umriss as RU

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

X, Y, RS = 1.52, 22.89, 1.57
rng = np.random.default_rng(7)
# Profil wie 1122zd (profil_silhouette): Schaft 1,57-1,64 bis z 10,75, darueber Zone 11,25..13,75 (Kranz unten, Haube/Anschlussdach oben)
prof = [[z, r, 70, 0.3] for z, r in [(1.25, 1.58), (2.25, 1.585), (3.25, 1.575), (4.25, 1.565), (5.25, 1.57), (6.25, 1.57), (7.25, 1.575), (8.25, 1.58), (9.25, 1.59),
                                     (9.75, 1.595), (10.25, 1.595), (10.75, 1.635), (11.25, 1.83), (11.75, 1.935), (12.25, 2.055), (12.75, 2.095), (13.25, 2.095), (13.75, 2.095)]]
Z_TRAUFE = 12.75

def ring(r, z, a0, a1, n):
    a = np.radians(rng.uniform(a0, a1, n)); rr = r + rng.normal(0, 0.02, n)
    return np.c_[X + rr * np.cos(a), Y + rr * np.sin(a), z + rng.normal(0, 0.015, n)]
stoer = np.c_[X + rng.uniform(-2.6, 2.6, 300), Y + rng.uniform(-2.6, 2.6, 300), rng.uniform(9.5, 14.2, 300)]
still = lambda *a: None
Z_ = RU.kranz_zone(prof, RS, Z_TRAUFE, 0.5)
pruef(Z_ is not None and abs(Z_[2] - 2.075) < 0.01, f"Zone wie 1122zd: Median {Z_ and round(Z_[2], 3)} (alter Weg = Scheibe)")

# ---- A: Fotokanten bei r 1,85 ----
KP_A = np.vstack([ring(1.85, 11.90, 0, 200, 260), ring(1.85, 11.70, 20, 180, 120), stoer])
KA = RU.kranz_messen(prof, RS, X, Y, 0.5, Z_TRAUFE, KP=KP_A, W=None, tan_blick=0.73, log=still)
pruef(KA.get("gueltig") and KA.get("quelle_oberkante") == "kanten", f"A gueltig, Oberkante {KA.get('z_oberkante')} ({KA.get('quelle_oberkante')}) ({KA.get('grund')})")
pruef(KA.get("gueltig") and abs(KA["r"] - 1.85) <= 0.05 and "Fotokanten" in KA.get("quelle_radius", ""),
      f"A Kranzradius {KA.get('r')} (Soll 1,85 = Kantenring, Hand M-054), Quelle {KA.get('quelle_radius')}, Kandidaten {KA.get('radien')}")
pruef(KA.get("gueltig") and KA["r"] < Z_[2] - 0.15, f"ROT-Probe: alter Zonenmedian {Z_[2]:.3f} waere {Z_[2] - KA.get('r', 0):.2f} m breiter (Scheibe)")

# ---- B: keine Kanten, Hoehen aus der Wolke ----
def zyl(r, z0, z1, n, a0=0, a1=250):
    a = np.radians(rng.uniform(a0, a1, n)); rr = r + rng.normal(0, 0.02, n)
    return np.c_[X + rr * np.cos(a), Y + rr * np.sin(a), rng.uniform(z0, z1, n)]
W_B = np.vstack([zyl(1.66, 9.5, 11.75, 9000), zyl(1.93, 11.75, 12.0, 3000), zyl(1.62, 12.0, 14.0, 4000)])
KB = RU.kranz_messen(prof, RS, X, Y, 0.5, Z_TRAUFE, KP=None, W=W_B, tan_blick=0.73, log=still)
# 08.12.2026 TOR78 (OBERSTE REGEL): die Wolke liefert KEINE Kranzhoehen mehr (nur Gegenprobe) - ohne Fotokanten/Foto-Sweep keine Wolken-Hoehen im Kranz
pruef("wolke" not in (KB.get("quelle_oberkante"), KB.get("quelle_unterkante")) and KB.get("unterkanten_gegenprobe", {}).get("wolke") is not None,
      f"B ohne Kanten: Hoehen nie aus der Wolke ({KB.get('quelle_oberkante')}/{KB.get('quelle_unterkante')}, gueltig {KB.get('gueltig')}, {KB.get('grund')}), Wolke nur Gegenprobe {KB.get('unterkanten_gegenprobe')}")
R_B, q_B, _ = RU.kranz_radius(prof, RS, Z_[2], 11.75, 12.0, 0.5)                   # Radius bei gemessenem Band (Hoehen aus Fotos): Silhouette nur im Kranzband
pruef("Kranzband" in q_B and R_B < Z_[2] - 0.05, f"B Radius im gemessenen Band: r {R_B} aus {q_B} (Zonenmedian {Z_[2]:.3f})")

# ---- C: Gegenprobe breiter Kranz ----
KP_C = np.vstack([ring(2.07, 11.90, 0, 200, 260), ring(2.07, 11.70, 20, 180, 120), stoer])
KC = RU.kranz_messen(prof, RS, X, Y, 0.5, Z_TRAUFE, KP=KP_C, W=None, tan_blick=0.73, log=still)
pruef(KC.get("gueltig") and abs(KC["r"] - 2.07) <= 0.05, f"C Gegenprobe echter breiter Kranz: r {KC.get('r')} (Soll 2,07), Quelle {KC.get('quelle_radius')}")

# ---- D: Guard - Kantenradius nicht ueber dem Schaft ----
rD, qD, rqD = RU.kranz_radius(prof, RS, Z_[2], 11.70, 11.90, 0.5, [dict(z=11.9, r_median=1.62)])
pruef("Kranzband" in qD and rD > RU.KRANZ_UEBER * RS and rD < Z_[2], f"D Guard: Kanten r 1,62 <= {RU.KRANZ_UEBER} x Schaft -> {qD} r {rD} ({rqD})")
rD2, qD2, _ = RU.kranz_radius([[1.0, 1.57, 9, .3]], RS, 2.0, 11.7, 11.9, 0.5, [])
pruef("alter Weg" in qD2 and rD2 == 2.0, f"D ohne Kanten und ohne Bandhoehe -> Zonenmedian (alter Weg, im Audit): {qD2}")

# ---- E: Profil fuer den Generator ----
Pn = RU.kranz_einbauen(prof, KA)
rk = [p[1] for p in Pn if KA["z_unterkante"] - 1e-6 <= p[0] <= KA["z_oberkante"] + 1e-6]
pruef(rk and max(rk) <= 1.90 and max(p[1] for p in Pn if p[0] <= KA["z_oberkante"] + 0.03) <= 1.90,
      f"E kranz_einbauen: Kranz im Profil r {max(rk) if rk else None} (<= 1,90; alt 2,075)")
print("alle Tests bestanden" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
