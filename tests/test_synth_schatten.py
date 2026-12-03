#!/usr/bin/env python3
"""test_synth_schatten.py - 03.12.2026 Runde 11 Synthetik-Realitaet: Schlagschatten im Simulator (tests/synth_szene.py, Schalter SCHLEIFE_SCHATTEN=1).
Anlass: echte V3-Falschmeldungen 'zu gross' (ortsteine_f00 rechts, Fotos 1123_153335/153336 von unten): die beschattete Unterseite des Teils und der
beschattete Grund dahinter haben denselben Grauwert -> die Modellkante hat keine Fotokante, die Kante hell/dunkel INNEN gewinnt. Der Renderer hatte nur
Lambert mit |n.L| (Unter- und Oberseite gleich hell), keine Schlagschatten.
Proben:
  1 AUS bitgleich: Foto der Mehrteil-Fassade (Material, Kleinform, Mauerwerk) ohne Schalter = Pruefsumme des Renders vor der Aenderung.
  2 Vorsprung + Licht, Wand rechts neben dem Kasten (ausserhalb des Modellumrisses): ohne Schatten keine Kante, mit Schatten Kante am erwarteten Ort
    x1 + Tiefe * |L_x / L_z|.
  3 Kasten von rechts gesehen: Seitenflaeche im Eigenschatten deutlich dunkler als die Front (ohne Schatten fast gleich hell).
  4 Foto einmal je Standpunkt (foto_entzerrt + messen(g=...)) = bisheriger Weg (bitgleich).
  5 schatten_polys: Polygon, das die Empfaengerebene schneidet, wird an der Ebene abgeschnitten (nur Lichtseite wirft Schatten).
Aufruf: /media/oem/scan/venv-seg/bin/python -I tests/test_synth_schatten.py   rc 0 = gruen."""
import os, sys, hashlib
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "tools")]
import synth_szene as S

Z0 = 10.0
# Pruefsummen des Renders VOR Runde 11 (Commit 9be9a45da, numpy/cv2 der venv-seg) - Schalter aus muss genau das liefern
SHA_VORHER = {(0.0, 0.0, 0.0): "1ab1cfad156c1d5f88184172d43c850773c6a3f1", (4.0, -1.0, 2.0): "cc650b77a1aa81933731fa23fca6312482c231a5"}


def kasten(tiefe=0.4, grau=160):
    P = [S.poly([(-3, -3, Z0), (3, -3, Z0), (3, 3, Z0), (-3, 3, Z0)], grau, "wand")]
    return P + S.quader_offen(-0.8, 0.8, -0.6, 0.6, Z0 - tiefe, Z0, grau, "kasten", ohne=("hinten",))


def main():
    fehler = []
    # 1 AUS bitgleich
    import schleife_vorhersage as SV
    F = S.mit_textur(S.unmodelliert(S.einheitlich(SV.fassade(), 6.0, 0), seed=0, n_je_teil=2), textur=SV.TEXTUR)
    for C, soll in SHA_VORHER.items():
        kam = S.Kamera(C=C, ziel=(0.0, 0.4, SV.Z0), f=800.0, W=640, H=480)
        ist = hashlib.sha1(S.foto(F, kam, seed=3).tobytes()).hexdigest(); ist2 = hashlib.sha1(S.foto(F, kam, seed=3, schatten=False).tobytes()).hexdigest()
        ok = ist == soll == ist2
        print(f"1 AUS bitgleich {C}: {'ok' if ok else 'FEHLER'} ({ist[:10]} / {ist2[:10]}, soll {soll[:10]})")
        if not ok: fehler.append(f"Render ohne Schatten nicht bitgleich {C}")
    # 2 Aussenkante neben dem Vorsprung (frontal, ein Grauwert, ohne Textur/Rauschen)
    tiefe = 0.4; P = kasten(tiefe); kam = S.Kamera(C=(0, 0, 0), ziel=(0, 0, Z0)); x1 = 0.8
    xs = np.linspace(x1 * Z0 / (Z0 - tiefe) + 0.03, x1 + 0.6, 400)                      # Wandpunkte ausserhalb des Modellumrisses (Front projiziert breiter)
    u = kam.f * xs / Z0 + kam.cx; v = int(round(kam.cy + kam.f * 0.3 / Z0))                     # Zeile y = -0,3 m (Wand); u = kam.f * xs / Z0 + kam.cx; v = int(round(kam.cy + kam.f * 0.3 / Z0))   # Zeile y = -0,3 m (Wand)
    soll_x = x1 + tiefe * abs(S.LICHT[0] / S.LICHT[2])
    for sch in (False, True):
        g = S.foto(P, kam, rauschen=0.0, seed=0, schatten=sch).astype(float)
        pr = np.interp(u, np.arange(g.shape[1]), g[v]); c = np.concatenate([[0.0], np.cumsum(pr)])
        st = np.array([abs((c[k] - c[k - 20]) - (c[k + 20] - c[k])) / 20 for k in range(20, len(pr) - 20)]); k = 20 + int(np.argmax(st)); stufe = float(st.max())
        print(f"2 Vorsprung {tiefe} m, Wand rechts daneben {'MIT' if sch else 'ohne'} Schatten: groesste Stufe {stufe:.1f} Grauwerte bei x {xs[k]:.3f} m (Schattenkante soll {soll_x:.3f})")
        if not sch and stufe > 3.0: fehler.append(f"ohne Schatten Kante ausserhalb des Modells ({stufe:.1f})")
        if sch and (stufe < 20.0 or abs(xs[k] - soll_x) > 0.02): fehler.append(f"mit Schatten keine Kante am Schattenrand (Stufe {stufe:.1f} bei {xs[k]:.3f}, soll {soll_x:.3f})")
    # 3 Eigenschatten der Seitenflaeche (Licht von links oben vorn -> rechte Seitenflaeche dunkel)
    kam = S.Kamera(C=(4, 0, 2), ziel=(0, 0, Z0))
    D, I, G = S._render(P, kam, 1, True, schatten=True); D0, I0, G0 = S._render(P, kam, 1, True, schatten=False)
    idx = {n: [i for i, p in enumerate(P) if p["teil"] == "kasten" and np.allclose(p["P"][:, 0], v_)] for n, v_ in (("rechts", 0.8),)}
    vorn = [i for i, p in enumerate(P) if p["teil"] == "kasten" and np.allclose(p["P"][:, 2], Z0 - tiefe)]
    r_mit = float(np.median(G[np.isin(I, idx["rechts"])])) / float(np.median(G[np.isin(I, vorn)]))
    r_ohne = float(np.median(G0[np.isin(I0, idx["rechts"])])) / float(np.median(G0[np.isin(I0, vorn)]))
    print(f"3 Seitenflaeche/Front von rechts: ohne Schatten {r_ohne:.2f}, mit Schatten {r_mit:.2f} (soll < 0,65)")
    if not r_mit < 0.65: fehler.append(f"Seitenflaeche im Eigenschatten nicht dunkel ({r_mit:.2f})")
    # 4 Foto einmal je Standpunkt = bisheriger Weg
    kam = S.Kamera(C=(2, 0, 1), ziel=(0, 0, Z0)); Fk = S.mit_textur(kasten())
    a = S.messen(Fk, P, kam, "kasten", seed=5, pose_grad=0.1); b = S.messen(Fk, P, kam, "kasten", seed=5, pose_grad=0.1, g=S.foto_entzerrt(Fk, kam, seed=5, pose_grad=0.1))
    ok = repr(a) == repr(b); print(f"4 foto_entzerrt + messen(g=...) bitgleich: {'ok' if ok else 'FEHLER'}")
    if not ok: fehler.append("messen mit vorgerechnetem Foto weicht ab")
    # 5 Abschneiden an der Empfaengerebene
    Q = [S.poly([(-1, 0, Z0), (1, 0, Z0), (1, 1, Z0), (-1, 1, Z0)], 100, "wand"), S.poly([(0, 0.5, Z0 - 0.5), (0, 0.5, Z0 + 0.5), (0.2, 0.7, Z0 + 0.5), (0.2, 0.7, Z0 - 0.5)], 100, "stab")]
    sp = S.schatten_polys(Q, 0); n_ok = len(sp) == 1 and np.allclose(sp[0][:, 2], Z0)
    print(f"5 Schnitt an der Ebene: {len(sp)} Schattenpolygon(e), alle Punkte in der Ebene: {bool(n_ok)}")
    if not n_ok: fehler.append("schatten_polys: Schnitt an der Empfaengerebene falsch")
    if fehler:
        print("FEHLER:", "; ".join(fehler)); return 1
    print("alle Proben gruen"); return 0


if __name__ == "__main__":
    sys.exit(main())
