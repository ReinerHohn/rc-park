#!/usr/bin/env python3
"""test_ortsteine_fotokante_fortsetzung.py - 18.12.2026, Agentenbefund Eckquader f03 NW (anfang): im Foto laufen dunkle Eckquader durchgehend bis zur Dachkante,
im Modell enden sie bei z 28,3 (Stein-Anteil z 28-35 nur 0,00-0,08, 'unbekannt' 0,8-1,0: Farbklassen-Schwelle erkennt Schattenstein nicht).

Klasse: eine Eckquaderzeile bricht ab, sobald die FARBKLASSE im Schatten nichts mehr sieht, obwohl die FOTOKANTE (Dunkel->Hell-Sprung Stein/Putz je Zeile,
Lagerfugen) weiterlaeuft. Fix: ortsteine.kante_fortsetzen setzt eine bereits gebaute (Tor bestanden) Kante nach oben fort - nur wo die Fotokante je Zeile in
>= 3 ausgerichteten Einzelfotos uebereinstimmt, die Nachbarzone (Gegenseite) dort Quader belegt; ohne Fotobeleg nichts.
Proben: (a) synthetisch ROT vorher: Fortsetzung bis zur Wandoberkante, Breiten +-5 cm; (b) nur 2 Fotos -> nichts; (c) Fotos uneinig -> nichts;
(d) keine Stein/Putz-Kante (glatte Wand) -> nichts; (e) Gegenseite ohne Quader -> nichts; (f) Kante mit Tor durchgefallen wird nicht fortgesetzt (Aufrufer);
(g) echte Zahlen f03 anfang (Mosaik + 37 Einzelfotos der Datenplatte; uebersprungen ohne Daten): Fortsetzung z 28,3 -> >= 34,5.
"""
import os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ortsteine as OT
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


C = 0.02; Z1 = 40.0; U0 = 0.0; NZ = 990; NS = 260; JK = 10


def wand(seed, versatz=(0, 0), kante=True, breiten=None):
    """NZ x NS Graubild: ab Spalte JK dunkler Stein (70) der Breite b(Lage) (lang 1,2 / kurz 0,8 m, Lagen 0,3 m, 1 Zeile Lagerfuge 35), dahinter Putz 200. Zeile 0 = z 40."""
    rng = np.random.default_rng(seed); h = np.full((NZ, NS), 200.0)
    b_je_zeile = np.zeros(NZ)
    if kante:
        for q, i in enumerate(range(0, NZ, 15)):
            b = 1.2 if q % 2 == 0 else 0.8
            if breiten: b = breiten(q, b)
            h[i:i + 15, JK:JK + int(b / C)] = 70; h[i + 14, JK:JK + int(b / C)] = 35; b_je_zeile[i:i + 15] = b
    h = h + rng.normal(0, 4, h.shape); h = np.clip(h, 0, 255)
    return OT.verschieben(h, versatz[0], versatz[1]), b_je_zeile


def kante_alt(z0, z1, wahr):
    """Bestehende Kante (Farbklasse fand nur z <= 28)."""
    st = []
    return dict(ende="anfang", u_kante=U0 + JK * C, u_stein=U0 + JK * C, richtung=1, z0=z0, z1=z1, lagen=1, tor=dict(bestanden=True),
                steine=[dict(z0=z0, z1=z1, b=1.2, teile=[[U0 + JK * C, U0 + JK * C + 1.2]])])


def lauf(n_fotos=4, uneinig=False, kante=True, gegen=((30.0, 40.0),), seed=1):
    h0, b0 = wand(0)
    if not kante: h0, b0 = wand(0, kante=False)
    fotos = []
    for q in range(n_fotos):
        hq, _ = wand(10 + q, versatz=(q % 2, 0), kante=kante, breiten=(lambda k, b, q=q: b + 0.25 * q) if (uneinig and q > 0) else None)
        fotos.append((hq, np.ones_like(hq, bool)))
    K = kante_alt(30.0, 32.0, b0)
    z_unten = Z1 - 400 * C                                                     # Zeile 400 = z 32
    K["z0"], K["z1"] = z_unten - 3.0, z_unten
    info = OT.kante_fortsetzen(K, h0, np.ones_like(h0, bool), fotos, C, U0, Z1, 40.0, gegen_z=gegen)
    return K, info, b0


# --- (a) Fortsetzung bis zur Wandoberkante ---
K, info, b0 = lauf()
pruef(info is not None and K["z1"] >= 39.5, f"(a) Fortsetzung bis Wandoberkante (z1 {K['z1']:.2f}, soll >= 39,5)")
pruef(info is not None and info["lagen"] >= 15, f"(a) Lagen aus Fotokanten: {info and info['lagen']} (>= 15 von ~27 erwartet bei 0,3 m)")
if info is not None:
    neu = [s for s in K["steine"] if s["z0"] >= 32.0 - 1e-6]; fehl = []
    for s in neu:
        i_mitte = int((Z1 - 0.5 * (s["z0"] + s["z1"])) / C); fehl.append(abs(s["b"] - b0[i_mitte]))
    pruef(neu and np.median(fehl) <= 0.05 and np.percentile(fehl, 80) <= 0.40, f"(a) Steinbreiten gegen Wahrheit: Median {np.median(fehl):.3f} m, P80 {np.percentile(fehl, 80):.3f} m (Median <= 0,05)")
    pruef(all(K["steine"][i]["z0"] <= K["steine"][i + 1]["z0"] for i in range(len(K["steine"]) - 1)), "(a) Steine nach z sortiert")
    pruef(K["lagen"] == len(K["steine"]) and K.get("fortsetzung", {}).get("fotos_min", 0) >= 3, "(a) Kopf aktualisiert, Fotozahl >= 3 vermerkt")
# --- (b) nur 2 Fotos ---
K, info, _ = lauf(n_fotos=2); pruef(info is None and K["z1"] < 32.5, "(b) nur 2 Einzelfotos -> keine Fortsetzung")
# --- (c) Fotos uneinig ---
K, info, _ = lauf(n_fotos=4, uneinig=True); pruef(info is None and K["z1"] < 32.5, "(c) Fotos uneinig ueber die Kante -> keine Fortsetzung")
# --- (d) glatte Wand ---
K, info, _ = lauf(kante=False); pruef(info is None and K["z1"] < 32.5, "(d) keine Stein/Putz-Kante im Foto -> nichts erfunden")
# --- (e) Gegenseite ohne Quader ---
K, info, _ = lauf(gegen=()); pruef(info is None and K["z1"] < 32.5, "(e) Gegenseite ohne Quader -> keine Fortsetzung")
K, info, _ = lauf(gegen=((10.0, 20.0),)); pruef(info is None and K["z1"] < 32.5, "(e2) Gegenseite hat dort keine Quader (andere Hoehe) -> keine Fortsetzung")
# --- (g) echte Zahlen ---
FEIN = "/media/oem/scan/rc-park_daten/schwabentor-1122/fassade_fein"
if os.path.isdir(FEIN + "/ortho_f03_einzeln"):
    import json, glob
    FA = json.load(open(FEIN + "/fassaden.json")); FA = FA if isinstance(FA, list) else FA.get("fassaden", FA)
    Fa = [f for f in FA if f["id"] == "f03"][0]
    J = OT.fassade_ortsteine(Fa, FEIN, os.path.dirname(FEIN) + "/fassade", fortsetzung=True)
    ka = [k for k in J["kanten"] if k["ende"] == "anfang"][0]
    pruef(ka["z1"] >= 34.5, f"(g) f03 anfang (NW) z1 {ka['z1']:.2f} (vorher 28,32; Foto: bis Dachkante ~36)")
    fz = ka.get("fortsetzung") or {}
    pruef(fz.get("fotos_min", 0) >= 3, f"(g) Fotobeleg je Zeile >= 3 Fotos: {fz.get('fotos_min')}")
    neu = [s for s in ka["steine"] if s["z0"] >= 28.3 - 1e-6]
    pruef(len(neu) >= 8, f"(g) neue Lagen oberhalb 28,3: {len(neu)}; Hoehen {[round(s['z1'] - s['z0'], 2) for s in neu][:12]}")
    hn = [s["z1"] - s["z0"] for s in neu]
    pruef(neu and 0.2 <= np.median(hn) <= 0.9 and fz.get("z0", 99) <= 28.5, f"(g) Lagenhoehe oben Median {np.median(hn):.2f} m im Bereich 0,2-0,9 (Foto: grosse Quader 0,4-0,9; unten 0,36), Fortsetzung beginnt am Anschluss z {fz.get('z0')}")
else:
    print("  (g) uebersprungen: keine Wandbilddaten")
print("FEHLER gesamt:", F); sys.exit(1 if F else 0)
