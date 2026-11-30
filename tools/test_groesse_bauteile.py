#!/usr/bin/env python3
"""test_groesse_bauteile.py - RICHTUNG der Rueckprojektion (Feld 'groesse', tools/kante_signiert.py) synthetisch, < 2 s, ohne GPU (29.11.2026).
Nutzerbefund 29.11. 20:05: Uhr-Ziffern der Kette zu klein, Zeiger zu kurz - F1 ist vorzeichenlos und sah es nicht. Geprueft:
 1. Scheibe Modell r 40 px gegen Foto r 42 -> d = -2 px (zu klein), Foto r 37 -> +3 (zu gross), gleich -> 0; Steinfugen INNEN verschieben nichts.
 2. Verdeckungsrand (Nachbar liegt VOR dem Teil) zaehlt nicht als Aussenkante.
 3. Urteil ueber Fotos: 5 Fotos -4 cm (2 px = 1 cm) -> 'zu klein'; gemischte Vorzeichen -> 'passt'; 2 Fotos -> 'kein Urteil'.
 4. abdeckung_bauteile.urteilen traegt das Feld je Bauteil und setzt 'zu klein' auf naechste_teilbau (kein eigenes Tor).
"""
import sys, os
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kante_signiert as KS

FEHL = []
def pruef(ok, text):
    print(("OK   " if ok else "FEHL ") + text)
    if not ok: FEHL.append(text)

H = W = 200; yy, xx = np.mgrid[0:H, 0:W].astype(float); CY = CX = 100.3


def foto(r, fugen=False):
    S = 8; Y, X = np.mgrid[0:H * S, 0:W * S] / S - 0.5 + 0.5 / S
    im = cv2.resize((np.hypot(Y - CY, X - CX) <= r).astype(np.float32), (W, H), interpolation=cv2.INTER_AREA) * 120 + 60
    if fugen: im[(np.hypot(yy - CY, xx - CX) < r - 4) & ((yy.astype(int) % 7) == 0)] -= 50   # kraeftige Fugen innen
    return im


fin = np.hypot(yy - CY, xx - CX) <= 40; d = np.where(fin, 10.0, np.inf)
for rf, soll in ((42, -2.0), (37, 3.0), (40, 0.0)):
    for fu in (False, True):
        e = KS.messen(foto(rf, fu), fin, fin, d, d.copy(), f_px=1000.0)
        pruef(e and e["d_px"] is not None and abs(e["d_px"] - soll) < 0.35 and e["anteil"] > 0.9,
              f"Scheibe Modell 40 / Foto {rf} {'mit Fugen' if fu else 'glatt'}: d {e and e['d_px']} px (soll {soll:+.1f}), d_m {e and e['d_m']} (soll {soll * 0.01:+.3f})")

# 2. Verdeckung: rechte Haelfte des Randes grenzt an einen Verdecker VOR dem Teil -> diese Randpunkte fallen weg
md = d.copy(); vor = (xx > CX + 30) & ~fin; md[vor] = 5.0
ys, xs, ny, nx = KS.silhouette_rand(fin, fin, d, md)
pruef(len(xs) > 50 and not np.any(xs > CX + 33), f"Verdeckungsrand nicht als Aussenkante ({int(np.sum(xs > CX + 33))} Punkte rechts, soll 0)")

# 3. Urteil ueber Fotos
g = lambda dm, px=60.0, s=100.0: dict(d_m=dm, d_px=dm / 0.005, m_je_px=0.005, n=200, px_je_m=px, schaerfe=s)
U = KS.urteil({f"f{i}": g(-0.04 + 0.002 * i) for i in range(5)})
pruef(U["urteil"] == "zu klein" and U["d_m"] < -0.03, f"5 Fotos -4 cm: {U['urteil']} d {U.get('d_m')} Schwelle {U.get('schwelle_m')}")
U = KS.urteil({f"f{i}": g(v) for i, v in enumerate((-0.04, 0.05, -0.03, 0.04, 0.0))})
pruef(U["urteil"] == "passt", f"gemischte Vorzeichen: {U['urteil']}")
U = KS.urteil({"a": g(-0.05), "b": g(-0.06)})
pruef(U["urteil"] == "kein Urteil", f"2 Fotos: {U['urteil']}")
U = KS.urteil({f"f{i}": g(0.06, px=10 + i, s=1 + i) for i in range(4)} | {f"n{i}": g(-0.05, px=100 + i, s=200 + i) for i in range(4)})
pruef(U["urteil"] == "zu klein" and set(U["fotos_gut"]) == {f"n{i}" for i in range(4)}, f"gute Fotos (nah+scharf) entscheiden: {U['urteil']} {U['fotos_gut']}")

# 4. Feld im Abdeckungs-Tor
import abdeckung_bauteile as AB
geo = dict(art="rund", achse=[0.0, 0.0], r=1.0, z0=0.0, z1=2.0)
B = [dict(name="teil_a", geo=geo, herkunft="test")]
Z = {"zone_a": dict(geo=dict(geo))}
G = KS.urteil({f"f{i}": g(-0.04) for i in range(5)})
R = AB.urteilen(B, Z, {"zone_a": dict(f1=0.8, n=5, groesse=G)})
pruef(R["bauteile"][0].get("groesse", {}).get("urteil") == "zu klein" and "teil_a" in R["naechste_teilbau"] and R["groesse"],
      f"Abdeckungs-Tor: Feld groesse {R['bauteile'][0].get('groesse', {}).get('urteil')}, naechste_teilbau {R['naechste_teilbau']}")

# 5. FORM GEPAART je Kantenstueck (30.11.): Turmdach als Umriss. Kegel = gerade Flanken, Haube = nach aussen gewoelbte Flanken (Bogenhoehe 4 px).
def dach(art, spitze=0.0, S=8):
    Y, X = np.mgrid[0:H * S, 0:W * S] / S - 0.5 + 0.5 / S
    t = np.clip((Y - 40.0 - spitze) / (160.0 - 40.0 - spitze), 0, 1)              # 0 an der Spitze, 1 an der Traufe
    b = 60.0 * t + (4.0 * 4 * t * (1 - t) if art == "haube" else 0.0)            # halbe Breite; Haube: Bogen 4 px in Flankenmitte
    m = (Y >= 40.0 + spitze) & (Y <= 160.0) & (np.abs(X - CX) <= b)
    return cv2.resize(m.astype(np.float32), (W, H), interpolation=cv2.INTER_AREA)
def form(modell, foto_):
    fin_ = dach(modell) > 0.5; d_ = np.where(fin_, 10.0, np.inf)
    return KS.messen(dach(foto_) * 120 + 60, fin_, fin_, d_, d_.copy(), f_px=1000.0)
e1, e2 = form("kegel", "haube"), form("haube", "haube")
pruef(e1 and e2 and e1.get("form_c_px", 0) > 1.5 and abs(e2.get("form_c_px", 9)) < 0.8,
      f"Form je Kantenstueck: Kegel-Modell gegen Haube-Foto c {e1 and e1.get('form_c_px')} px (soll > 1,5), Haube gegen Haube {e2 and e2.get('form_c_px')} (soll ~0)")
fin_ = dach("kegel") > 0.5; d_ = np.where(fin_, 10.0, np.inf)
e3 = KS.messen(cv2.resize((dach("kegel", spitze=6.0) > 0.5).astype(np.float32), (W, H)) * 120 + 60, fin_, fin_, d_, d_.copy(), f_px=1000.0)
pruef(e3 and abs(e3.get("form_c_px", 9)) < 0.8, f"Spitze 6 px versetzt, Flanken gerade: Stueck-c {e3 and e3.get('form_c_px')} (soll ~0; ganzer Umriss {e3 and e3.get('form_c_px_ganz')})")

# 6. LOCH (30.11.): Modell hat eine Vertiefung (innerer Tiefensprung), das Foto zeigt glatte Flaeche -> innen_ohne_kante hoch; Foto mit Kante -> niedrig
fin_ = np.hypot(yy - CY, xx - CX) <= 40; d_ = np.where(fin_, 10.0, np.inf); md_ = d_.copy(); loch = (np.abs(yy - CY) < 12) & (np.abs(xx - CX) < 20); md_[loch] = 10.5; d_l = d_.copy(); d_l[loch] = 10.5
vis_ = fin_ & ~loch
e4 = KS.messen(foto(40), fin_, vis_, d_l, md_, f_px=1000.0)
im5 = foto(40).copy(); im5[loch] -= 40
e5 = KS.messen(im5, fin_, vis_, d_l, md_, f_px=1000.0)
pruef(e4 and e5 and e4.get("innen_ohne_kante", 0) > 0.8 and e5.get("innen_ohne_kante", 1) < 0.2,
      f"Loch im Modell: Foto glatt innen_ohne_kante {e4 and e4.get('innen_ohne_kante')} (soll > 0,8), Foto mit Vertiefung {e5 and e5.get('innen_ohne_kante')} (soll < 0,2)")

print("FEHLER:", len(FEHL)); sys.exit(1 if FEHL else 0)
