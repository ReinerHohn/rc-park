#!/usr/bin/env python3
"""test_foto_suche.py - Schnelltest fuer tools/fotowahl.py + tools/foto_suche.py (03.12.2026, Methodenwechsel: Fotowahl + Suche vom Foto aus).
1. Rechenteile ohne Bild: Peilstrahl-Triangulation (_strahl_ls), Zuordnung zum Muster mit gemeinsamer Verschiebung + rolle aussen/innen (Doppelkante),
   Tiefen-Mass nur mit BEIDEN Kanten trianguliert (_wert_tiefe), erwartete Kanten aus der Massliste (Kasten/Oeffnung/Kreis).
2. Synthetik (tests/synth_foto_suche.py, GPU wenn da): Fall (b) Nische, Startmodell 0,6 m daneben, verwackeltes + 75-Grad-Foto im Satz ->
   Fotowahl wirft beide mit Grund raus, Mass u0 auf <= 1 cm. (Vollvergleich ALT/NEU: tests/synth_foto_suche.py)
rc 0 = gruen."""
import os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)
for p in (HIER, os.path.join(ROOT, "tests")):
    if p not in sys.path: sys.path.insert(0, p)
import foto_suche as FS

F = 0
def pruef(ok, text):
    global F
    print(("ok    " if ok else "FEHLER ") + text)
    F += (not ok)

# 1a Triangulation: Punkt (u 1,0 / w 0,3) aus drei Kameras
P = np.array([1.0, 0.3]); cams = [(-5.0, 10.0), (0.0, 10.0), (6.0, 9.0)]
obs = [(c[0] + (P[0] - c[0]) * (c[1] - 0.0) / (c[1] - P[1]), 0.0) for c in cams]          # Peilpunkt auf der Ebene w 0
X, r, cov = FS._strahl_ls(cams, obs)
pruef(np.allclose(X, P, atol=1e-6), f"Triangulation (u, w) = {np.round(X, 4).tolist()} (wahr [1.0, 0.3])")

# 1b Zuordnung: Startmodell 0,6 m daneben, dazu Fenster-Kanten innen; Doppelkante (Rahmen 0,08 m daneben) -> rolle aussen
E = [dict(name="links", art="senkrecht", lage=-0.4, bereich=[0, 2], w=None, rolle="aussen", seite="links"),
     dict(name="rechts", art="senkrecht", lage=1.6, bereich=[0, 2], w=None, rolle="aussen", seite="rechts")]
K = [dict(lage=x, w=0.0, c=0.9) for x in (-1.0, -0.33, 0.33, 0.92, 1.0)]
wahl, info = FS.zuordnen(E, {"links": K, "rechts": K})
pruef(wahl is not None and wahl["links"]["lage"] == -1.0 and wahl["rechts"]["lage"] == 1.0,
      f"Zuordnung mit gemeinsamer Verschiebung + rolle aussen: {None if wahl is None else {k: v['lage'] for k, v in wahl.items()}} {info}")

# 1c Tiefe nur mit beiden Kanten trianguliert
m1 = dict(urteil="gemessen", lage=0, w=1.3, se_w=0.01, fotos=["a"]); m2 = dict(urteil="gemessen", lage=1, w=1.8, se_w=None, fotos=["b"])
pruef(FS._wert_tiefe({"links": m1, "rechts": m2}, 0.0) is None, "Ausladung mit nur einer triangulierten Kante -> kein Mass")
pruef(abs(FS._wert_tiefe({"links": m1, "rechts": dict(m1, w=1.32)}, 0.0)["wert"] - 1.31) < 1e-6, "Ausladung aus zwei triangulierten Kanten")

# 1d erwartete Kanten aus der Massliste
Ek, ka, _ = FS.erwartete_kanten_aus_teil(dict(u=0.1, z=30.0, d_aussen=5.0), "uhren/0/d_aussen", "kreis")
pruef(Ek and Ek[0]["art"] == "kreis" and Ek[0]["rolle"] == "aussen" and abs(Ek[0]["lage"][2] - 2.5) < 1e-9, "Uhr -> erwarteter Kreis r 2,5, rolle aussen")
Ek, ka, _ = FS.erwartete_kanten_aus_teil(dict(u=0.0, breite=4.4, kasten=[-2.2, 2.2, 0.0, 6.0], kaempfer=4.0), "oeffnungen/0/breite", "oeffnung")
pruef(Ek and [e["lage"] for e in Ek] == [-2.2, 2.2] and Ek[0]["bereich"] == [0.0, 4.0] and Ek[0]["rolle"] == "innen", "Oeffnung -> zwei Laibungskanten bis Kaempfer, rolle innen")

# 2 Synthetik Fall (b)
import synth_foto_suche as T
fp, fotos = T.satz("b")
v, out, w = T.neu(fotos, 0.6)
aus = out["fotowahl"]["ausgeschlossen"]
pruef("verwackelt" in aus and "unscharf" in aus["verwackelt"], f"Fotowahl: verwackeltes Foto raus ({aus.get('verwackelt')})")
pruef("schraeg75" in aus and "schraeg" in aus["schraeg75"], f"Fotowahl: 75-Grad-Foto raus ({aus.get('schraeg75')})")
pruef(sum(1 for n in aus if n.startswith("f")) == 0, f"Fotowahl: kein scharfes Foto f0..f8 raus ({ {n: a[:30] for n, a in aus.items() if n.startswith('f')} })")
pruef(v is not None and abs(v - T.WAHR_U0) <= T.GRENZE_M, f"Nische u0 vom Foto aus: {v} (wahr {T.WAHR_U0}, Start {T.WAHR_U0 + 0.6}, Grenze {T.GRENZE_M} m)")
print(f"{F} Fehler")
sys.exit(1 if F else 0)
