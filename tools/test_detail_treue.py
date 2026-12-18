#!/usr/bin/env python3
"""Test tools/detail_treue.py + tools/detail_dosen.py (Attrappen, ohne Finder/GPU/Fotos, < 10 s).
Prueft: Zellschluessel hin/zurueck; K1 zufallsbereinigt (dichtes Zufallsmuster bestaetigt keine Modellkante, deckungsgleiche Kante schon, erfundene Kante
auf glatter Flaeche = Ueberschuss); K2-NCC (gleiches Bild 1, verschobene Textur kleiner, glatt = kein Urteil); Nullkontrolle (gleiche Eingabe -> Delta 0);
roter Gegentest (bekannte Aenderung im Kasten -> richtiges Vorzeichen, ausserhalb 0); Dosen: Ebene aus Aussenflaechen (nicht Rueckseite), Glaetten
monoton und nur im Kasten, Schieben laesst die Ebene eben, Quader geschlossen."""
import os, sys, json
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import detail_treue as DT, detail_dosen as DD

F = []
def ok(c, t):
    print(("OK   " if c else "FEHL ") + t)
    if not c: F.append(t)


def test_zellen():
    P = np.array([[-7.9, 14.9, 23.2], [3.74, 15.3, 0.1], [0.24, -0.26, 52.9]])
    M = DT.zell_mitte(DT.zell_schluessel(P)); ok(np.all(np.abs(M - P) <= DT.ZELLE_M / 2 + 1e-9), "Zellmitte liegt hoechstens halbe Zelle vom Punkt")


def test_k1():
    rng = np.random.default_rng(1); H, W = 200, 200; mpp = np.full((H, W), 0.01, np.float32); g = np.ones((H, W), bool)
    fe = rng.random((H, W)) < 0.08                                          # dichtes Zufallsmuster (Bruchstein)
    me = np.zeros((H, W), bool); me[:, 100] = True                          # Modellkante unabhaengig vom Muster
    K = DT.kantenabgleich(fe, me, g, mpp, 31); am = K["a_m"].sum() / K["lm"].sum()
    ok(abs(am) < 0.1, f"K1: Zufallsmuster bestaetigt eine Modellkante nicht (a_m/L {am:.3f})")
    fe2 = np.zeros((H, W), bool); fe2[:, 101] = True                        # Fotolinie deckungsgleich (1 px daneben)
    K2 = DT.kantenabgleich(fe2, me, g, mpp, 31); ok(K2["a_m"].sum() / K2["lm"].sum() > 0.5, "K1: deckungsgleiche Fotolinie bestaetigt die Modellkante")
    K3 = DT.kantenabgleich(np.zeros((H, W), bool), me, g, mpp, 31)
    ok(K3["ue"].sum() > 0.9 * K3["lm"].sum() and abs(K3["a_m"].sum()) < 1e-6, "K1: erfundene Kante auf glatter Flaeche = voller Ueberschuss")
    ok(K["ue"].sum() < 0.5 * K3["ue"].sum(), "K1: im dichten Muster wiegt eine fehlende Fotokante weniger als auf Putz")


def test_ncc():
    rng = np.random.default_rng(2); a = (rng.random((120, 120)) * 255).astype(np.float32); import cv2
    a = cv2.GaussianBlur(a, (0, 0), 1.5); m = np.ones(a.shape, bool)
    n0 = DT.ncc_karte(a, a, m); n3 = DT.ncc_karte(a, np.roll(a, 3, 1), m); glatt = DT.ncc_karte(np.full(a.shape, 100, np.float32), a, m)
    ok(np.nanmedian(n0) > 0.99, f"K2: gleiches Bild NCC {np.nanmedian(n0):.3f}")
    ok(np.nanmedian(n3) < 0.5, f"K2: 3 px Parallaxe senkt NCC ({np.nanmedian(n3):.3f})")
    ok(np.isnan(glatt).all(), "K2: glatte Flaeche ohne Textur = kein Urteil (NaN), nicht 'gut'")


def _attrappe(delta_kasten=0.0):
    """K1/K2 je Foto: 5 Fotos, Zellen auf einer Wand x=-0.5..; Kasten-Zellen bekommen delta."""
    keys = DT.zell_schluessel(np.array([[0.0, y, z] for y in np.arange(0, 5, 0.5) for z in np.arange(20, 26, 0.5)]) + 0.01)
    M = DT.zell_mitte(keys); ink = (M[:, 1] > 1) & (M[:, 1] < 2.5) & (M[:, 2] > 22) & (M[:, 2] < 24)
    k1, k2 = {}, {}
    for f in range(5):
        base = 1.0 + 0.1 * f
        k1[f"f{f}"] = dict(keys=keys, a_m=np.full(len(keys), base, np.float32) + delta_kasten * ink, a_f=np.zeros(len(keys), np.float32),
                           ue=np.zeros(len(keys), np.float32), u_m=np.zeros(len(keys), np.float32), u_f=np.ones(len(keys), np.float32),
                           lf=np.ones(len(keys), np.float32), fl=np.ones(len(keys), np.float32))
        k2[f"f{f}~f{(f + 1) % 5}"] = dict(keys=keys, ncc=(0.5 + 0.2 * delta_kasten * ink) * 30, n=np.full(len(keys), 30.0), fehl=np.zeros(len(keys)))
    return k1, k2


def test_null_und_gegentest():
    fen = {"fw": dict(o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0])}; kx = dict(wand="fw", u=[1.2, 2.3], z=[22.2, 23.8])
    a1, a2 = _attrappe(); b1, b2 = _attrappe()
    Za, Zb = DT.zellwerte(a1, a2), DT.zellwerte(b1, b2); k = DT.kennzahlen(Za, Zb)
    ok(k["k1"]["summe"] == 0 and k["k2"]["summe"] == 0, "Nullkontrolle: gleiche Eingabe -> Delta exakt 0")
    c1, c2 = _attrappe(-0.5); Zc = DT.zellwerte(c1, c2)
    kk = DT.kennzahlen(Za, Zc, lambda ks: DT.im_kasten(ks, kx, fen)); ko = DT.kennzahlen(Za, Zc, lambda ks: ~DT.im_kasten(ks, kx, fen))
    ok(kk["k1"]["summe"] < 0 and kk["k2"]["summe"] < 0, f"Gegentest: Verschlechterung im Kasten -> K1 {kk['k1']['summe']} K2 {kk['k2']['summe']} negativ")
    ok(ko["k1"]["summe"] == 0 and ko["k2"]["summe"] == 0, "Gegentest: ausserhalb des Kastens Delta 0")
    ok(len(DT.zellwerte({n: d for n, d in list(a1.items())[:2]}, {})) == 0, f"weniger als MIN_FOTOS={DT.MIN_FOTOS} Fotos -> keine Zelle (kein Urteil)")


def _wand_mit_block():
    """Wand x=0 (Aussennormale +x), 4 x 4 m, plus Block 0,07 m vor der Wand (u 1..2, z 1..2) und Wand-Rueckseite bei x=-0,5."""
    import trimesh
    w = trimesh.creation.box(extents=[0.5, 4.0, 4.0]); w.apply_translation([-0.25, 2.0, 2.0])
    b = trimesh.creation.box(extents=[0.07, 1.0, 1.0]); b.apply_translation([0.035, 1.5, 1.5])
    s = trimesh.util.concatenate([w, b]); s = s.subdivide().subdivide()
    return np.asarray(s.vertices, float), np.asarray(s.faces)


def test_dosen():
    V, Fc = _wand_mit_block(); o, d, n = np.array([0.0, 0.0]), np.array([0.0, 1.0]), np.array([1.0, 0.0])
    e = DD.ebene(V, Fc, o, d, n, (1.0, 2.0), (1.0, 2.0)); ok(abs(e) < 0.011, f"Dosen: Ebene aus Aussenflaechen {e:+.3f} (nicht Rueckseite -0,5)")
    tiefe = []
    for p in (0, 33, 67, 100):
        W, k, e_, t = DD.glaetten(V, Fc, o, d, n, (0.9, 2.1), (0.9, 2.1), p); tiefe.append(float((W[:, 0]).max()))
    ok(all(tiefe[i] > tiefe[i + 1] for i in range(3)) and tiefe[-1] <= DD.REST_M + 1e-9, f"Dosen: Glaetten monoton {np.round(tiefe, 4)}")
    W, k, _, _ = DD.glaetten(V, Fc, o, d, n, (2.5, 3.5), (2.5, 3.5), 100); ok(np.allclose(W, V), "Dosen: Glaetten ausserhalb des Blocks aendert nichts")
    W, k = DD.schieben(V, o, d, n, (1.0, 2.0), (1.0, 2.0), 3)
    vor = V[:, 0] > 0.01; ok(np.allclose(W[vor, 1] - V[vor, 1], 0.03) and np.allclose(W[:, 0], V[:, 0]), "Dosen: Schieben verschiebt den Block 3 cm, Ebene bleibt")
    P, Fq = DD.quader(o, d, n, (1.0, 2.0), (3.0, 3.5), 0.0, 5)
    import trimesh
    q = trimesh.Trimesh(P, Fq); ok(q.is_watertight and q.volume > 0 and abs(P[:, 0].max() - 0.05) < 1e-9, f"Dosen: Quader geschlossen, 5 cm vor der Ebene (Volumen {q.volume:.4f})")


if __name__ == "__main__":
    test_zellen(); test_k1(); test_ncc(); test_null_und_gegentest(); test_dosen()
    print(f"test_detail_treue: {len(F)} Fehler"); sys.exit(1 if F else 0)
