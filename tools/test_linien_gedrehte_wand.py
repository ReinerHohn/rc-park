#!/usr/bin/env python3
"""test_linien_gedrehte_wand.py - Linien-Bauteile (Gesims/Band) auf einer GEDREHTEN gebauten Wand (29.11.2026, Grundkoerper aus Fotokanten R3, Runde 3).

Befund (schwabentor-1122, Vergleich alt/neu 29.11.): die Westwand f03 steht im Grundkoerper aus Fotokanten ~1 Grad gedreht gegen die Fassadenebene (LoD2-Rahmen);
bauteile.linien_aus_json setzte das Gesims mit EINER Sondentiefe (Median aus 3 Stellen) parallel zum Fassadenrahmen -> am einen Ende im Mauerwerk eingegraben
(Vorstand 0), am anderen 0,1 m zu weit vorn. Klasse: jedes waagerechte Linienbauteil auf einer Wand, die nicht parallel zur Messebene steht.
Soll: Vorstand des Gesimses vor der gebauten Wand ist an jeder Stelle = Fotomass (Ausladung), auch bei 1 Grad Drehung.
Szene: Wand u 0..12, z 0..20, Vorderflaeche w(u) = b (u - 6) mit b = tan(1 Grad); Gesims-Profil z 10,0..10,5, Ausladung 0,20 (wie test_linien_bauteile).
Pruefungen: (1) Vorstand an u 1 / 6 / 11 je 0,20 +- 0,01; (2) ein Stueck; (3) Beleg nennt die Wanddrehung;
GUARD: (4) parallele Wand -> Ergebnis volumengleich mit dem bisherigen Weg (kein Drehen bei Drehung unter der Schwelle);
(5) unruhige Wand (Relief-Stufen, Sonden ohne Gerade) -> bisheriger Weg (Median) + Vermerk, kein Drehen.
Quelle der Gestalt: Profil/Ausladung aus den Fotokanten (JSON), Lage der Rueckseite an der gebauten Wand (Grundkoerper aus Fotokanten). Nur CPU, < 30 s.
"""
import sys, os, json, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
import bauteile as BT
from manifold3d import Manifold as M
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def wand_koerper(Wd, b, stufen=False):
    """Wandquader u 0..12, z 0..20, Rueckseite w -1, Vorderflaeche w = b (u - 6); stufen=True: Relief-Stufen +-4 cm im 1-m-Raster (unruhig)."""
    if not stufen: return Wd.huelle([(u, z, w) for u in (0.0, 12.0) for z in (0.0, 20.0) for w in (-1.0, b * (u - 6.0))])
    k = Wd.kasten(0, 12, 0, 20, -1.0, -0.04)
    for i in range(12):
        k = k + Wd.kasten(i, i + 1, 0, 20, -0.5, 0.04 if i % 2 else -0.02)
    return k


def vorstand(k, Wd, u):
    g = BT.flaeche_w(k, Wd, u, 10.45, halb=0.02); w = BT.flaeche_w(k, Wd, u, 9.0, halb=0.02)
    return None if g is None or w is None else g - w


def main():
    d = temp_ordner("test_linien_gedreht_"); Wd = BT.Wand([0, 0], [1, 0], aussen=[0, -1])
    jd = os.path.join(d, "bau.json")
    json.dump(dict(fassaden=dict(f00=dict(o=[0, 0], d=[1, 0], n=[0, -1], bauteile=[dict(typ="gesims", u0=0.5, u1=11.5, z0=10.0, z1=10.5, ausladung=0.2, fotos=10,
              kanten=[dict(aus="sweep")], profil=[[10.0, 0.0], [10.4, 0.2], [10.5, 0.2]])]))), open(jd, "w"))
    b = np.tan(np.radians(1.0))
    wand = wand_koerper(Wd, b); k, bel = BT.linien_aus_json(wand, jd)
    vs = {u: vorstand(k, Wd, u) for u in (1.0, 6.0, 11.0)}
    print("   Vorstand je u:", {u: (None if v is None else round(v, 3)) for u, v in vs.items()})
    pruef(all(v is not None and abs(v - 0.2) <= 0.01 for v in vs.values()), f"(1) Gesims-Vorstand ueberall 0,20 +- 0,01 auf der um 1 Grad gedrehten Wand: {vs}")
    pruef(len(k.decompose()) == 1, f"(2) ein Stueck ({len(k.decompose())})")
    h = " ".join(str(x.get("hinweis", "")) for x in bel)
    pruef("Wand gedreht" in h, f"(3) Beleg nennt die Wanddrehung: {h[:200]}")
    # GUARD (4): parallele Wand -> wie bisher
    wp = wand_koerper(Wd, 0.0); kp, belp = BT.linien_aus_json(wp, jd)
    soll = 11.0 * (0.5 * 0.4 * 0.2 + 0.1 * 0.2)
    pruef(abs((kp.volume() - wp.volume()) - soll) < 0.02 * soll and "Wand gedreht" not in " ".join(str(x.get("hinweis", "")) for x in belp),
          f"(4) parallele Wand: Zuwachs {kp.volume() - wp.volume():.4f} (soll {soll:.4f}), nicht gedreht")
    # GUARD (5): unruhige Wand -> keine Drehung, Vermerk
    wu = wand_koerper(Wd, 0.0, stufen=True); ku, belu = BT.linien_aus_json(wu, jd); hu = " ".join(str(x.get("hinweis", "")) for x in belu)
    pruef("Wand gedreht" not in hu and len(ku.decompose()) == 1, f"(5) Relief-Stufen ohne Gerade: nicht gedreht, gebaut ({hu[:160]})")
    print("ERGEBNIS:", "OK" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)


if __name__ == "__main__":
    main()
