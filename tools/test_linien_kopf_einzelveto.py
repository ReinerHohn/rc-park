#!/usr/bin/env python3
"""test_linien_kopf_einzelveto.py - Einzel-Balkenkoepfe ohne Fotobeleg (rot_inventar Lauf 1204j, Klasse abdeckung_bauteile|balkenkopf_e#, 05.12.2026), < 5 s, nur CPU.

Aufruf: tools/py tools/test_linien_kopf_einzelveto.py   (rc 0 = alle Proben gruen, rc 1 = Fehler)
Zweck: linien_bauteile.balkenkoepfe baute EINZELNE Koepfe (Reihe n 1), die es im Foto nicht gibt:
  - f01 u 4,05-4,45 z 28,8-31,2: drei Einzelkoepfe senkrecht UEBEREINANDER an derselben Stelle u (Ortsteine rechts; Parallaxe d_ortho 0,12-0,15 aus 6 Fotos,
    alle mit derselben Vorlage) -> ein Balkenkopf ist ein Einzelstueck einer WAAGERECHTEN Reihe, ein senkrechter Stapel ist eine senkrechte Struktur (Eckquader).
  - f03 u 6,0 z 8,0: d_ortho -0,015 (Parallaxe gegen die Fotoflaeche: steht NICHT vor); die Ausladung 0,089 kam nur aus Fotoflaeche minus Wandebene (Wandwoelbung).
Regeln (generisch, keine Objektwerte): Einzelkopf verworfen, wenn (a) d_ortho < Druckmass, (c) mehrere Einzelkoepfe senkrecht an derselben Stelle u gestapelt.
(b) Ortstein-Veto: ein Kopf in einer erkannten Ortsteinzone ist schon Ausschlusszone (ausschluss/in_zone) - hier als Probe abgesichert.
Gegenproben: echte 2er-Reihe bleibt, Einzelkopf mit d_ortho ueber dem Druckmass und ohne Stapelpartner bleibt, ohne d_ortho (alte Messung) unveraendert.
"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import linien_bauteile as L
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def wuerfel(rng, P, Rf, u0, u1, z0, z1, w=0.22, n=60):
    P.append(np.c_[rng.uniform(u0, u1, n), rng.uniform(z0, z1, n), rng.normal(w, 0.02, n)]); Rf.append(rng.integers(0, 8, n))


def main():
    rng = np.random.default_rng(5); dmin = 0.0696
    # Szene: senkrechter Stapel aus drei Einzelkoepfen (Lage wie f01 1204j, Luecken >= 1 Zelle, damit _haufen sie getrennt sieht), ein Einzelkopf wie f03,
    # ein echter Einzelkopf weit weg (u 1,0 z 14,0) und eine echte 2er-Reihe (u 8 / 10, z 18,0)
    P, Rf = [], []
    for z0, z1 in ((28.8, 29.2), (29.6, 30.2), (30.6, 31.2)): wuerfel(rng, P, Rf, 4.15, 4.55, z0, z1)
    wuerfel(rng, P, Rf, 5.9, 6.1, 7.8, 8.2)
    wuerfel(rng, P, Rf, 0.8, 1.2, 13.8, 14.2)
    for uc in (8.0, 10.0): wuerfel(rng, P, Rf, uc - 0.2, uc + 0.2, 17.8, 18.2)
    P = np.vstack(P); Rf = np.concatenate(Rf)

    def messen(h):                                                        # Parallaxe wie im Lauf 1204j (f01: d_ortho 0,12-0,15 aus 6 Fotos; f03: d_ortho -0,015 aus 21 Fotos)
        if 4.0 <= h["u"] <= 4.7: return dict(d=0.20, streuung=0.035, fotos=6, d_ortho=0.12)
        if 5.8 <= h["u"] <= 6.2: return dict(d=0.089, streuung=0.005, fotos=21, d_ortho=-0.015)
        if h["u"] < 2: return dict(d=0.15, streuung=0.01, fotos=9, d_ortho=0.14)
        return dict(d=0.22, streuung=0.02, fotos=7, d_ortho=0.20)
    rk, Hk = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [-1, 12, 0, 40], [], 0.3, 39.0, [], dmin, messen)
    lage = [(r["n"], r["u"], r["z0"]) for r in rk]
    ver = {(round(h["u"], 1), round(h["z"], 1)): h["verworfen"][:70] for h in Hk if h.get("verworfen")}
    pruef(not any(r["n"] == 1 and 4.0 <= r["u"][0] <= 4.7 for r in rk),
          f"(c) f01-Fall: drei Einzelkoepfe senkrecht gestapelt an u 4,35 z 28,8-31,2 werden NICHT gebaut: Reihen {lage}")
    pruef(sum(1 for (u_, z_), g in ver.items() if 4.0 <= u_ <= 4.7 and "gestapelt" in g) == 3, f"(c) alle drei Stapelkoepfe mit Grund 'gestapelt' verworfen: {ver}")
    pruef(not any(r["n"] == 1 and 5.8 <= r["u"][0] <= 6.2 for r in rk), f"(a) f03-Fall: Einzelkopf u 6,0 z 8,0 mit d_ortho -0,015 < Druckmass nicht gebaut: Reihen {lage}")
    pruef(any(5.8 <= u_ <= 6.2 and "d_ortho" in g for (u_, z_), g in ver.items()), f"(a) Grund nennt d_ortho: {ver}")
    pruef(any(r["n"] == 1 and abs(r["u"][0] - 1.0) < 0.1 for r in rk), f"ROT (a/c) echter Einzelkopf (d_ortho 0,14, kein Stapelpartner) bleibt: Reihen {lage}")
    pruef(any(r["n"] == 2 for r in rk), f"ROT echte 2er-Reihe u 8/10 z 18 bleibt: Reihen {lage}")
    # Gegenprobe: Messung ohne d_ortho (aeltere Laeufe) -> Regel (a) greift nicht, Regel (c) weiter
    alt = lambda h: {k: v for k, v in messen(h).items() if k != "d_ortho"}
    rk2, _ = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [-1, 12, 0, 40], [], 0.3, 39.0, [], dmin, alt)
    pruef(any(r["n"] == 1 and 5.8 <= r["u"][0] <= 6.2 for r in rk2) and not any(r["n"] == 1 and 4.0 <= r["u"][0] <= 4.7 for r in rk2),
          f"ROT ohne d_ortho bleibt der f03-Kopf (keine Behauptung ohne Messung), Stapel bleibt verworfen: {[(r['n'], r['u']) for r in rk2]}")
    # Gegenprobe Stapel: zwei Einzelkoepfe an derselben u, aber 5 m auseinander = zwei Geschosse, kein Stapel
    P3, R3 = [], []
    for z0 in (10.0, 15.0): wuerfel(rng, P3, R3, 3.0, 3.4, z0, z0 + 0.4)
    P3 = np.vstack(P3); R3 = np.concatenate(R3)
    rk3, _ = L.balkenkoepfe(P3[:, 0], P3[:, 1], P3[:, 2], R3, [-1, 12, 0, 40], [], 0.3, 39.0, [], dmin, lambda h: dict(d=0.2, streuung=0.01, fotos=8, d_ortho=0.18))
    pruef(len(rk3) == 2, f"ROT zwei Einzelkoepfe gleicher u, 5 m senkrecht getrennt, sind kein Stapel (beide gebaut): {[(r['n'], r['u'], r['z0']) for r in rk3]}")
    # (b) Ortstein-Veto: Kopf in einer erkannten Ortsteinzone derselben Fassade entsteht nicht (ausschluss + in_zone)
    R_, _, _ = L.ausschluss("f01", dict(ortsteine=dict(fassaden=[dict(id="f01", kanten=[dict(u_kante=5.98, richtung=-1, lang_m=2.2, z0=28.0, z1=36.1)])])), [-6, 6, 0, 40])
    rk4, _ = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [-1, 12, 0, 40], R_, 0.3, 39.0, [], dmin, alt)
    pruef(not any(4.0 <= r["u"][0] <= 4.7 for r in rk4) and any(r["n"] == 2 for r in rk4), f"(b) Kopf in Ortsteinzone (u 3,78-5,98 z 28-36) nicht gebaut, Reihe bleibt: {[(r['n'], r['u']) for r in rk4]}")
    print(f"test_linien_kopf_einzelveto: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
