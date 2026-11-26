#!/usr/bin/env python3
"""Test bestand_tor.lage_vergleich / lage_gegenprobe (25.11.2026, Kette 1122zf fenster_tuer_f04: Bestand-Tuer 0,28 m vor der Wolke, neu 0,02 m - die Zonen-F1
belohnte den falsch gelagerten Bestand). Synthetisch (CPU, Sekunden): Wand mit Tuernische, Bestand = dieselbe Nische 0,28 m weiter vorn, Wolke auf der neuen Lage.
Erwartet: 'neu naeher an der Wolke'; ROTE PROBE (Wolke auf der Bestandslage) -> 'Bestand naeher'; NULLKONTROLLE (gleiches Modell) -> 'gleich nah';
lage_gegenprobe aendert das Urteil NIE (nur Bericht) und meldet fehlende Wolke als 'kein Urteil'."""
import sys, os, json, tempfile, copy
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bestand_tor as BT

GEO = dict(art="fassade", fassade="f04", o=[2.0, 5.0], d=[0.0, 1.0], n=[1.0, 0.0], u0=0.2, u1=0.8, z0=0.3, z1=2.4, w0=-0.3, w1=0.3)
fehler = []


def quad(a, b, c, d_):
    return [np.array([a, b, c]), np.array([a, c, d_])]


def nische(w_wand, tiefe, u0=0.2, u1=0.8, z0=0.3, z1=2.4):
    """Wandplatte bei w = w_wand (u -1..2, z 0..3) mit rechteckiger Nische (Tuerblatt bei w_wand - tiefe), Weltkoordinaten (x = o.x + w, y = o.y + u)."""
    o = np.array(GEO["o"])
    def X(u, w, z): return np.array([o[0] + w, o[1] + u, z])
    T = []
    wb = w_wand - tiefe
    # Wand um die Nische (vier Platten)
    T += quad(X(-1, w_wand, 0), X(u0, w_wand, 0), X(u0, w_wand, 3), X(-1, w_wand, 3))
    T += quad(X(u1, w_wand, 0), X(2, w_wand, 0), X(2, w_wand, 3), X(u1, w_wand, 3))
    T += quad(X(u0, w_wand, 0), X(u1, w_wand, 0), X(u1, w_wand, z0), X(u0, w_wand, z0))
    T += quad(X(u0, w_wand, z1), X(u1, w_wand, z1), X(u1, w_wand, 3), X(u0, w_wand, 3))
    # Tuerblatt + Laibungen
    T += quad(X(u0, wb, z0), X(u1, wb, z0), X(u1, wb, z1), X(u0, wb, z1))
    T += quad(X(u0, wb, z0), X(u0, w_wand, z0), X(u0, w_wand, z1), X(u0, wb, z1))
    T += quad(X(u1, wb, z0), X(u1, w_wand, z0), X(u1, w_wand, z1), X(u1, wb, z1))
    return np.array(T, float)


def wolke(w_wand, tiefe, n=40000, rausch=0.01, seed=0):
    rng = np.random.default_rng(seed); o = np.array(GEO["o"])
    u = rng.uniform(-0.5, 1.5, n); z = rng.uniform(0.0, 3.0, n)
    tuer = (u > 0.2) & (u < 0.8) & (z > 0.3) & (z < 2.4)
    w = np.where(tuer, w_wand - tiefe, w_wand) + rng.normal(0, rausch, n)
    return np.c_[o[0] + w, o[1] + u, z]


def pruefe(name, ok, info=""):
    print(("OK    " if ok else "FEHLER ") + name + (f"  ({info})" if info else ""))
    if not ok: fehler.append(name)


T_neu = nische(0.05, 0.27); T_alt = nische(0.33, 0.28)
P = wolke(0.05, 0.27)
r = BT.lage_vergleich(T_alt, T_neu, GEO, P)
pruefe("neu naeher an der Wolke (Bestand 0,28 m vorn)", r.get("urteil") == "neu naeher an der Wolke" and abs(r["alt"] - 0.28) < 0.04 and r["neu"] < 0.03, json.dumps(r))
r2 = BT.lage_vergleich(T_alt, T_neu, GEO, wolke(0.33, 0.28, seed=1))
pruefe("ROTE PROBE: Wolke auf der Bestandslage -> Bestand naeher", r2.get("urteil") == "Bestand naeher an der Wolke", json.dumps(r2))
r3 = BT.lage_vergleich(T_neu, T_neu.copy(), GEO, P)
pruefe("NULLKONTROLLE: gleiches Modell -> gleich nah", r3.get("urteil") == "gleich nah" and r3["d"] == 0.0, json.dumps(r3))
r4 = BT.lage_vergleich(T_alt, T_neu, GEO, P[:3])
pruefe("zu wenig Wolke -> kein Urteil", r4.get("urteil") == "kein Urteil", json.dumps(r4))

# lage_gegenprobe: Urteil bleibt, Bericht haengt an; ohne Wolke 'kein Urteil'
td = __import__("pfade").temp_ordner(prefix="test_bestand_lage_")
def stl_schreiben(T, p, fk):
    V = (T / fk).astype("<f4"); A = np.zeros(len(V), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); A["v"] = V
    with open(p, "wb") as fh: fh.write(b"\0" * 80 + np.uint32(len(V)).tobytes() + A.tobytes())
obj = dict(stl_massstab=87, stl_einheit_mm=True); fk = 0.087
pa, pn, pw = os.path.join(td, "alt.stl"), os.path.join(td, "neu.stl"), os.path.join(td, "wolke.npy")
stl_schreiben(T_alt, pa, fk); stl_schreiben(T_neu, pn, fk); np.save(pw, P)
B = dict(zonen=dict(tuer=dict(geo=GEO, f1={}), uhr=dict(geo=dict(GEO, u0=5, u1=6), f1={})))
U = dict(zonen=dict(tuer=dict(urteil="RUECKSCHRITT", alt=0.81, neu=0.63), uhr=dict(urteil="gleich")), rueckschritt=["tuer F1 0.810->0.630"])
U0 = copy.deepcopy(U)
BT.lage_gegenprobe(U, B, pn, pa, obj, pw)
pruefe("lage_gegenprobe: Urteil + Rueckschritt-Liste unveraendert", U["zonen"]["tuer"]["urteil"] == "RUECKSCHRITT" and U["rueckschritt"] == U0["rueckschritt"])
pruefe("lage_gegenprobe: Bericht an der roten Zone, nicht an gleichen Zonen", (U["zonen"]["tuer"].get("lage_wolke") or {}).get("urteil") == "neu naeher an der Wolke"
       and "lage_wolke" not in U["zonen"]["uhr"], json.dumps(U["zonen"]["tuer"].get("lage_wolke")))
U5 = copy.deepcopy(U0); BT.lage_gegenprobe(U5, B, pn, pa, obj, os.path.join(td, "fehlt.npy"))
pruefe("ohne Wolke -> kein Urteil, kein Absturz", (U5["zonen"]["tuer"].get("lage_wolke") or {}).get("urteil") == "kein Urteil")
import shutil; shutil.rmtree(td, True)
print("ALLE OK" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
