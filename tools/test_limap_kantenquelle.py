#!/usr/bin/env python3
"""test_limap_kantenquelle.py - synthetisch, CPU, < 3 s (28.11.2026, Nutzer: "so viele Daten, dass ein Mensch ein geiles Modell bauen koennte").

Anlass: 2734 LIMAP-3D-Linien (K2, BERICHT_K2_K8_2026-11-27) lagen ungenutzt neben der Ebenen-Stufe. tools/limap_kantenquelle.py macht sie zur
zweiten Kantenquelle je Ebene (Format wie sweep.npz['P']). Geprueft:
  1. Linien IN der Ebene (lot, waag, schraeg in der Ebene, +-Band) werden zu Punkten entlang der Segmente; Schritt = Punktabstand des Sweeps.
  2. Verworfen: Linie quer zur Ebene, Linie ausserhalb des Bandes, Linie ausserhalb der Zone, Spur < 3 Bilder.
  3. Gewicht s steigt mit der Spurlaenge (Spur 5 > Spur 3).
  4. GUARD Rahmen: Linien 0,5 m hinter der Sweep-Wand (anderer Rahmen) -> nicht zusammengefuehrt, alter Sweep bleibt (Fallback).
  5. Ohne Datei / leere Datei / Schalter aus -> alter Weg bitgleich (ebenen_bauplan.limap_ergaenzen gibt den alten Pfad zurueck).
  6. Mit Schalter + passendem Rahmen: sweep_linien.npz = Sweep + Linienpunkte, ref = -1 und quelle = 1 fuer Linienpunkte, ebene['linien'] belegt.
"""
import os, sys, json, tempfile, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

F = []
def pruef(b, t):
    print(("ok     " if b else "FEHLER ") + t)
    if not b: F.append(t)


from limap_kantenquelle import linien_laden, linien_punkte, zusammenfuehren   # rot, solange das Modul fehlt
from ebenen_bauplan import limap_ergaenzen

# Ebene: Wand x = 2 (o = (2, 0), d = +y, n = +x), Zone u -5..5, z 0..10, Band 0,5
e = dict(id="f00_wand", art="wand", o=[2.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], w=0.0, zone=[-5.0, 5.0, 0.0, 10.0], band=0.5)
def lin(s, e_, track, i): return dict(id=i, s=list(map(float, s)), e=list(map(float, e_)), track=track, laenge=float(np.linalg.norm(np.subtract(e_, s))), fehler_px=0.3)
L = [lin((2.0, -1, 2), (2.0, -1, 4), 5, 1),          # lot in der Ebene, 2 m
     lin((2.05, 0, 5), (2.05, 3, 5), 3, 2),          # waag in der Ebene, 3 m
     lin((1.95, 1, 1), (1.95, 2, 2), 4, 3),          # schraeg IN der Ebene (Strebe), 1,41 m
     lin((2.0, 0, 6), (3.5, 0, 6), 6, 4),            # quer zur Ebene -> weg
     lin((3.2, 0, 7), (3.2, 2, 7), 6, 5),            # 1,2 m vor der Ebene (ausserhalb Band) -> weg
     lin((2.0, 8, 3), (2.0, 9, 3), 6, 6),            # ausserhalb der Zone (u 8..9) -> weg
     lin((2.0, -3, 8), (2.0, -1, 8), 2, 7)]          # Spur 2 -> weg
# Sweep: Punkte auf der Wand entlang zweier Kanten, Abstand 2 cm
rng = np.random.default_rng(0)
zs = np.arange(0.0, 10.0, 0.02); us = np.arange(-5.0, 5.0, 0.02)
ts = np.arange(0.0, 1.0, 0.014)
PS = np.r_[np.c_[np.full_like(zs, 2.0), np.full_like(zs, -1.0), zs], np.c_[np.full_like(us, 2.0), us, np.full_like(us, 5.0)], np.c_[np.full_like(ts, 1.95), 1 + ts, 1 + ts]]
PS[:, 0] += rng.normal(0, 0.02, len(PS))
Ls = linien_laden(None); pruef(Ls is None, "ohne Pfad -> None (alter Weg)")
with tempfile.TemporaryDirectory() as T:
    p = os.path.join(T, "linien.json"); json.dump(L, open(p, "w"))
    leer = os.path.join(T, "leer.json"); json.dump([], open(leer, "w"))
    pruef(linien_laden(leer) is None, "leere Datei -> None (alter Weg)")
    pruef(linien_laden(os.path.join(T, "gibtsnicht.json")) is None, "fehlende Datei -> None (alter Weg)")
    LL = linien_laden(p); P, s, st = linien_punkte(LL, e, schritt=0.02)
    ids = set(st["linien_ids"])
    pruef(ids == {1, 2, 3}, f"nur Linien in Ebene/Band/Zone mit Spur >= 3 (gefunden {sorted(ids)})")
    pruef(abs(len(P) - (2 + 3 + 2 ** 0.5) / 0.02) < 12, f"Punkte entlang der Segmente im Sweep-Schritt ({len(P)} ~ {(2 + 3 + 2 ** 0.5) / 0.02:.0f})")
    pruef(P.shape[1] == 3 and P.dtype == np.float32, "Format wie sweep.npz['P'] (N x 3 float32)")
    pruef(st["lot"] == 1 and st["waag"] == 1 and st["schraeg"] == 1, f"Richtungen lot/waag/schraeg gezaehlt ({st['lot']}/{st['waag']}/{st['schraeg']})")
    s1 = s[np.abs(P[:, 1] + 1.0) < 1e-3].mean(); s2 = s[np.abs(P[:, 2] - 5.0) < 1e-3].mean()
    pruef(s1 > s2, f"Gewicht Spur 5 ({s1:.2f}) > Spur 3 ({s2:.2f})")
    # Guard Rahmen: alles um 0,5 m in n verschoben (Linien-Rahmen passt nicht zur Wand) -> nicht zusammenfuehren
    Lv = [dict(l, s=[l["s"][0] - 0.45, *l["s"][1:]], e=[l["e"][0] - 0.45, *l["e"][1:]]) for l in L]
    pv = os.path.join(T, "versetzt.json"); json.dump(Lv, open(pv, "w")); Pv, sv, _ = linien_punkte(linien_laden(pv), e, schritt=0.02)
    Z0 = dict(P=PS.astype(np.float32), s=np.full(len(PS), 0.8, np.float32), ref=np.zeros(len(PS), np.int64), fotos=np.array(["a.jpg"]))
    M, g = zusammenfuehren(Z0, Pv, sv, e, tol=0.15)
    pruef(M is None and not g["ok"] and "Rahmen" in g["grund"], f"Guard: Linien 0,45 m neben der Sweep-Wand -> kein Merge ({g.get('grund')})")
    M1, g1 = zusammenfuehren(Z0, P, s, e, tol=0.15, linie=np.zeros(len(P), int))
    pruef(M1 is None and "Linie" in g1["grund"], f"Guard: nur 1 Linie ueberdeckt den Sweep -> Gegenprobe nicht belastbar ({g1.get('grund')})")
    M, g = zusammenfuehren(Z0, P, s, e, tol=0.15)
    pruef(M is not None and g["ok"] and len(M["P"]) == len(PS) + len(P), f"passender Rahmen -> Merge ({g.get('grund', '')}, Versatz {g.get('versatz_m')})")
    pruef(M is not None and (M["ref"][len(PS):] == -1).all() and (M["quelle"][len(PS):] == 1).all() and (M["quelle"][:len(PS)] == 0).all(), "Linienpunkte: ref -1, quelle 1; Sweep quelle 0")
    pruef(0.5 < g["bestaetigt"] <= 1.0, f"Gegenprobe: Anteil Linienpunkte mit Sweep-Nachbar ({g['bestaetigt']})")
    # Kette: ebenen_bauplan.limap_ergaenzen hinter Schalter RCPARK_LIMAP_LINIEN
    ed = os.path.join(T, "f00_wand"); os.makedirs(ed); sw = os.path.join(ed, "sweep.npz"); np.savez(sw, **Z0); ee = dict(e, sweep=sw, punkte=len(PS))
    os.environ.pop("RCPARK_LIMAP_LINIEN", None)
    pruef(limap_ergaenzen(dict(ee)) == sw, "Schalter aus -> alter Sweep-Pfad")
    os.environ["RCPARK_LIMAP_LINIEN"] = leer; e2 = dict(ee)
    pruef(limap_ergaenzen(e2) == sw and "linien" not in e2 or not e2.get("linien", {}).get("ok"), "Schalter auf leere Datei -> alter Weg")
    os.environ["RCPARK_LIMAP_LINIEN"] = p; e3 = dict(ee); r = limap_ergaenzen(e3)
    pruef(r != sw and os.path.exists(r) and e3.get("sweep_nur") == sw and e3["linien"]["ok"], f"Schalter an -> {os.path.basename(r)}, sweep_nur = alter Sweep")
    Zr = np.load(r); pruef((Zr["quelle"] == 0).sum() == len(PS) and (Zr["quelle"] == 1).sum() > 200 and set(Zr.files) >= {"P", "s", "ref", "fotos", "quelle"}, "sweep_linien.npz hat alle Felder des Sweeps + quelle")
    os.environ.pop("RCPARK_LIMAP_LINIEN", None)
print("ALLE OK" if not F else f"{len(F)} FEHLER"); sys.exit(1 if F else 0)
