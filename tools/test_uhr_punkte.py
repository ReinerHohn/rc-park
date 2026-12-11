#!/usr/bin/env python3
"""test_uhr_punkte.py - Uhr aus Fotopunkten (V3-Rezept Hybrid, 11.12.2026; Nutzer: "Uhren nach V3, die Uhr in V3 war sehr gut").
Befund vorher (ABW65/ABW67/KET126/UH1): Uhr aus zerrissener Goldmaske, Nord eifoermig, Zifferblatt im Abweichungsbild doppelt, zu klein (Kette d 5,04 m).
Prueft:
  1. Synthetik: konzentrische Kreise aus 4 Kameras (Picks mit 0,5 px Rauschen) -> kreise_fit trifft Mitte < 2 cm, Radien < 1 cm, Restfehler klein.
  2. uhr_punkte.pruefen: 2 Fotos -> nicht baufaehig; fehlende Pflichtmasse -> nicht baufaehig; alles da -> baufaehig.
  3. Baustein bauteile.uhr_vektor_aus_punkten: ra = Fit-Radius (vorzeichenfrei), Mitte u/z aus der Triangulation, Drehsinn aus der Normalen
     (Fassadenrichtung umgedreht -> richtung -1), gueltige gestalt_quelle (Werkzeug uhr_punkte_tri), nicht freigegeben -> None.
  4. Messung ist Stand: modelle/schwabentor-1122/uhren_punkte.json gibt beide Uhren frei (f00, f01), Aussenradius 2,4..2,7 m.
  5. Zifferblatt aus dem Baustein ist eine nicht leere, druckbare Flaeche (zifferblatt_vektor_flaeche, Stege >= 0,8 mm per Bau).
Rot vorher: bauteile ohne uhr_vektor_aus_punkten / tools ohne uhr_punkte.py (TEST_TOOLS=<alter tools-Ordner> zeigt das).
Python: tools/py (scipy, manifold3d)."""
import os, sys, json
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); T = os.environ.get("TEST_TOOLS") or HIER; sys.path.insert(0, T)
FEHLER = []
def pruef(b, txt):
    print(("ok     " if b else "FEHLER ") + txt)
    if not b: FEHLER.append(txt)

try:
    import uhr_punkte as UP
    import bauteile as B
    import gestalt_quelle as GQ
    _ = B.uhr_vektor_aus_punkten
except Exception as e:
    print(f"FEHLER Baustein fehlt: {type(e).__name__}: {e}"); sys.exit(1)


class Kam:
    def __init__(self, C, ziel, f=3000.0, W=4000, H=3000):
        self.C = np.asarray(C, float); z = np.asarray(ziel, float) - self.C; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
        self.R = np.stack([x, y, z]); self.f = f; self.cx = W / 2; self.cy = H / 2; self.k1 = 0.0
    def proj(self, P):
        P = np.asarray(P, float); Q = (P - self.C) @ self.R.T; z = Q[..., 2]
        return self.f * Q[..., 0] / z + self.cx, self.f * Q[..., 1] / z + self.cy, z


# 1. Synthetik
rng = np.random.default_rng(3); c = np.array([0.0, 0.0, 30.0]); n = np.array([1.0, 0.0, 0.0]); RR = dict(aussen=2.57, gold_innen=2.49, feld=1.72, feld_innen=1.63)
kams = {f"k{i}": Kam(C, c) for i, C in enumerate([(25, -8, 2), (22, 5, 4), (30, 0, 8), (20, 10, 1)])}
ex, ez = UP.achsen(n); picks = {}
for kn, r in RR.items():
    for f, k in kams.items():
        t = np.radians([15, 75, 105, 165, 195, 255, 285, 345]); P = c + r * (np.cos(t)[:, None] * ex + np.sin(t)[:, None] * ez); x, y, _ = k.proj(P)
        picks.setdefault(kn, []).append(dict(foto=f, px=(np.c_[x, y] + rng.normal(0, 0.5, (len(t), 2))).tolist()))
K = UP.kreise_fit(picks, kams, dict(c=(c + [0.1, 0.2, -0.2]).tolist(), n=[0.98, 0.15, 0.05], R={k_: 0.95 * v for k_, v in RR.items()}))
pruef(np.linalg.norm(np.asarray(K["c"]) - c) < 0.02, f"Synthetik Mitte {K['c']} (Soll {c.tolist()}, < 2 cm)")
pruef(all(abs(abs(K["R"][k_]) - v) < 0.01 for k_, v in RR.items()), f"Synthetik Radien {K['R']} (< 1 cm)")
pruef(max(K["rest_px"].values()) < 2.0 and K["n_fotos"] == 4 and K["jack"]["c_ebene_m"] < UP.UHR_PUNKTE_JACK_M, f"Synthetik Rest {K['rest_px']} px, Jackknife {K['jack']['c_ebene_m']} m")

# 2. pruefen
masse = {m: dict(wert=0.1, ok=True, fotos=["k0", "k1", "k2"]) for m in UP.PFLICHT}
pruef(UP.pruefen(dict(kreis=K, masse=masse))[0], "alles da -> baufaehig")
K2 = UP.kreise_fit({kn: [e for e in L if e["foto"] in ("k0", "k1")] for kn, L in picks.items()}, kams, dict(c=c.tolist(), n=n.tolist(), R=RR))
pruef(not UP.pruefen(dict(kreis=K2, masse=masse))[0], "2 Fotos -> nicht baufaehig: " + UP.pruefen(dict(kreis=K2, masse=masse))[1])
pruef(not UP.pruefen(dict(kreis=K, masse={m: v for m, v in masse.items() if m != "strich"}))[0], "Strichbreite fehlt -> nicht baufaehig")

# 3. Baustein
Mz = dict(masse, ziffer_r0=dict(wert=1.72, ok=True, fotos=["k0", "k1", "k2"]), ziffer_r1=dict(wert=2.48, ok=True, fotos=["k0", "k1", "k2"]),
          zeiger_minute_r=dict(wert=2.0, ok=True, fotos=["k0", "k1", "k2"]), zeiger_stunde_r=dict(wert=1.1, ok=True, fotos=["k0", "k1", "k2"]),
          winkel_stunde=dict(wert=10.0, ok=False, fotos=["k0"]), winkel_minute=dict(wert=120.0, ok=False, fotos=["k0"]))
Kn = dict(K, R=dict(K["R"], feld=-abs(K["R"]["feld"])))                     # Fit darf ein negatives R liefern (Kreis r = Kreis -r)
U = dict(kreis=Kn, masse=Mz, tor=dict(ok=True))
r = B.uhr_vektor_aus_punkten(U, o=[0.0, -1.0], t=[0.0, 1.0])
pruef(r is not None and abs(r["ra"] - RR["aussen"]) < 0.01 and abs(r["V"]["ri"] - RR["feld_innen"]) < 0.01 and r["V"]["band"]["rand_innen"] > 0,
      f"Baustein ra {r and r['ra']:.4f}, ri {r and r['V']['ri']:.4f}, Randwulst innen {r and r['V']['band']['rand_innen']:.4f} (vorzeichenfrei)")
pruef(r is not None and abs(r["u"] - 1.0) < 0.03 and abs(r["z"] - 30.0) < 0.02, f"Mitte u {r and r['u']:.3f} (Soll 1,0), z {r and r['z']:.3f} (Soll 30)")
pruef(r is not None and r["V"]["richtung"] == 1 and B.uhr_vektor_aus_punkten(U, o=[0.0, 1.0], t=[0.0, -1.0])["V"]["richtung"] == -1, "Drehsinn aus der Normalen (Fassade umgedreht -> -1)")
pruef(r is not None and GQ.gueltig(r["gestalt_quelle"])[0] and r["gestalt_quelle"]["werkzeug"] == "uhr_punkte_tri", f"gestalt_quelle gueltig: {GQ.gueltig(r['gestalt_quelle']) if r else None}")
pruef(B.uhr_vektor_aus_punkten(dict(kreis=K2, masse=Mz), [0, 0], [0, 1]) is None, "nicht freigegeben (2 Fotos) -> kein Baustein (Aufrufer baut wie bisher)")
pruef(B.uhr_vektor_aus_punkten(dict(U, tor=dict(ok=False)), [0, 0], [0, 1]) is None, "Rueckprojektions-Tor ROT -> kein Baustein (nie schlechter als der Stand)")
pruef(B.uhr_vektor_aus_punkten(dict(U, tor=None), [0, 0], [0, 1]) is None, "ohne Tor-Eintrag -> kein Baustein")
G0 = B.zifferblatt_vektor_flaeche(r["V"])

# 6. Zeitabhaengiger Teil (11.12.2026, V3-Methode Tor): Zeiger/Sonne/Mond haben in jedem Foto eine andere Stellung -> die ganze UEBERSTRICHENE Innenflaeche
#    (r <= ri um die Nabe) ist zeitveraenderlich (Finder maskiert Modell- und Fotokanten dort); Ring + Ziffernband zaehlen weiter.
Kz = B.uhr_zeiger_kapseln(r["V"], lambda x_, y_: [x_, 0.0, 30.0 + y_])
pruef(any(abs(k_["a"][0]) < 1e-6 and abs(k_["a"][2] - 30.0) < 1e-6 and k_["r"] >= r["V"]["ri"] - 1e-6 for k_ in Kz), f"Zeiger-Ueberstreichflaeche r >= ri ({r['V']['ri']:.3f}) als zeitveraenderlich deklariert")
pruef(all(k_["r"] < r["V"]["ziffer"]["r0"] for k_ in Kz if abs(k_["a"][0]) < 1e-6 and abs(k_["a"][2] - 30.0) < 1e-6), "Ziffernband bleibt gemessen (keine Kapsel ueber r0)")
Gs, Gz = B.zifferblatt_vektor_flaeche(r["V"], zeiger_getrennt=True)
pruef(Gz.area() > 0.1 and Gs.area() > 1.0 and abs((Gs + Gz).area() - G0.area()) < 0.05 * G0.area(), f"Zeiger getrennt (Zeigerebene vor der Scheibe): Scheibe {Gs.area():.2f} + Zeiger {Gz.area():.2f} m2 ~ ganz {G0.area():.2f}")

# 5. Flaeche
G = B.zifferblatt_vektor_flaeche(r["V"]); pruef(G.area() > 1.0 and len(G.to_polygons()) >= 12, f"Zifferblatt-Flaeche {G.area():.2f} m2, {len(G.to_polygons())} Konturen")

# 4. Stand
pj = os.path.join(os.path.dirname(HIER), "modelle", "schwabentor-1122", "uhren_punkte.json")
if os.path.exists(pj):
    J = json.load(open(pj))
    for fid in ("f00", "f01"):
        ok, gr = UP.pruefen(J.get(fid) or {}); R_ = abs(((J.get(fid) or {}).get("kreis") or {}).get("R", {}).get("aussen", 0))
        pruef(ok and 2.4 < R_ < 2.7 and "tor" in (J.get(fid) or {}), f"Stand {fid}: Messung {gr}, Aussenradius {R_:.3f} m, Tor eingetragen {((J.get(fid) or {}).get('tor') or {}).get('ok')}")
else:
    pruef(False, f"{pj} fehlt")

print(("FEHLER: " + str(len(FEHLER))) if FEHLER else "alle Pruefungen bestanden"); sys.exit(1 if FEHLER else 0)
