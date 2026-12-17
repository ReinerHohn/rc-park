#!/usr/bin/env python3
"""test_laterne_bautor.py - P-W 17.12.2026 Rueckschritt Laterne (Bestenliste kurz_20261217_021934, z 47,89: 100 Fotos schlechter / 58 besser, 398 m Kante neu).
Klasse: ein gemessenes Zusatzteil (Glocke + Joch) wurde aus 'Mehrheit/MAD' gebaut, obwohl die Fotos uneinig waren (je Zeile 1-4 von 3-10 Fotos Himmel an der
Achse, darunter die scharfen Nahfotos 113148/149/201) -> gestapelte Modellkanten ohne Fotokante. Regel: nur bauen, was GEPAART (mit/ohne, gleiche Beobachtungen)
in >= 3 Fotos belegt besser ist (tools/bau_tor.py, wie Fuss aus Silhouetten).
Rot auf dem Stand vor dem Fix (Glocke aus dem echten Block ohne Bau-Tor gebaut; bau_tor/glocke_paar_foto fehlen), gruen danach.
Aufruf: tools/py tools/test_laterne_bautor.py   (rc 0 = gruen)"""
import sys, os, json
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

FEHLER = []
def ok(c, t): print(("    ok   " if c else "    ROT  ") + t); (None if c else FEHLER.append(t))

LF = json.load(open(os.path.join(H_, "testdaten", "p_w_laterne_1217.json")))


def test_bau_tor_regel():
    import bau_tor as BT
    u = BT.urteil({f"b{i}": (0.1, 0.6) for i in range(12)} | {f"s{i}": (0.9, 0.2) for i in range(5)})
    ok(u["bauen"], f"R1 12 besser / 5 schlechter, Mittel {u['delta_mittel']:+.3f} -> bauen ({u['grund']})")
    u = BT.urteil({f"b{i}": (0.1, 0.6) for i in range(5)} | {f"s{i}": (0.9, 0.2) for i in range(5)})
    ok(not u["bauen"], f"R2 5 besser / 5 schlechter -> nicht bauen ({u['grund']})")
    u = BT.urteil({"a": (0.1, 0.6), "b": (0.1, 0.6), "c": (0.5, 0.51)})
    ok(not u["bauen"], f"R3 nur 2 Fotos besser -> nicht bauen ({u['grund']})")
    u = BT.urteil({f"b{i}": (0.1, 0.6) for i in range(6)} | {f"s{i}": (0.9, 0.2) for i in range(5)})
    ok(not u["bauen"], f"R4 6 besser / 5 schlechter (nicht > 1,2 x) -> nicht bauen ({u['grund']})")
    ok(not BT.urteil({})["bauen"], "R5 keine Beobachtung -> nicht bauen")


def zeilen(art, x, n=8):
    """Synthetische Dunkelheitszeilen: Pfosten bei +-0,65 (b 0,18) + art: 'glocke' (r 0,25, scharfe Kanten), 'himmel', 'schatten' (dunkel ueber die ganze offene Zone)."""
    s = np.zeros(len(x)); s[np.abs(np.abs(x) - 0.65) <= 0.09] = 1.0
    if art == "glocke": s[np.abs(x) <= 0.25] = 1.0
    if art == "schatten": s[np.abs(x) <= 0.56] = np.maximum(s[np.abs(x) <= 0.56], 0.7 - 0.5 * np.abs(x[np.abs(x) <= 0.56]))
    return np.array([s] * n)


def test_paar_foto():
    import laterne_aus_fotos as LA
    if not hasattr(LA, "glocke_paar_foto"): ok(False, "P0 laterne_aus_fotos hat keine gepaarte Glocken-Messung (glocke_paar_foto fehlt)"); return
    x = np.arange(-1.0, 1.0, 0.01); posts = np.array([-0.65, 0.65]); r = [0.25] * 8
    for art, soll in (("glocke", "besser"), ("himmel", "schlechter"), ("schatten", "nicht besser")):
        o, m = LA.glocke_paar_foto(zeilen(art, x), x, 0.0, posts, 0.09, r); d = m - o
        hit = d >= 0.05 if soll == "besser" else (d <= -0.05 if soll == "schlechter" else d < 0.05)
        ok(hit, f"P1 {art}: mit {m:.2f} ohne {o:.2f} Delta {d:+.2f} -> {soll}")
    ok(LA.glocke_paar_foto(zeilen("glocke", x), x, 0.0, posts, 0.09, [None] * 8) is None, "P2 keine Koerperzeile -> None (zaehlt nicht)")


def test_echter_block_nicht_gebaut():
    """Echter Block aus kurz_20261217_004231/021934: Glocke 'gueltig' (Mehrheit/MAD), aber ohne bestandenes Bau-Tor -> keine Glocke, kein Joch im Bau."""
    import bauteile as BT, trimesh
    lp, _ = BT.laterne_aus_block(LF)
    ok(lp.get("glocke") is None, f"E1 Glocke ohne Bau-Tor-Urteil wird nicht gebaut (glocke={'ja' if lp.get('glocke') else None})")
    k, hin = BT.laterne(**dict(lp, z_fuss=46.26)); m_ = k.to_mesh(); m = trimesh.Trimesh(m_.vert_properties[:, :3], m_.tri_verts)
    g = LF["glocke"]; zm = 0.5 * (g["z_unten"] + g["z_oben"]); A = LF["achse"]
    ok(not bool(m.contains([[A[0], A[1], zm]])[0]), f"E2 Achse zwischen den Pfosten bei z {zm:.2f} ist frei (kein Phantom-Innenkoerper)")
    LF2 = dict(LF, glocke=dict(LF["glocke"], bau_tor=dict(bauen=True)))
    lp2, _ = BT.laterne_aus_block(LF2)
    ok(lp2.get("glocke") is not None, "E3 mit bestandenem Bau-Tor wird die gemessene Glocke gebaut (Regel sperrt nicht pauschal)")


def test_krempe_vorlauf_form():
    """Krempe: flache Platte (08d9535ac) im Bestenliste-Tor gepaart gegen den Vorlauf ROT (z 48,6: 62 Fotos schlechter / 33 besser, 40,7 m Kante), Vorlauf-Form
    (Schuerze Rahmen -> Kante) + dichtes Profil 0 ROT -> ohne Beleg wird die Vorlauf-Form gebaut, 'flach' nur mit krempe form 'flach'."""
    import bauteile as BT, trimesh
    lp, _ = BT.laterne_aus_block(LF); zk = lp["krempe"]["z_kante"]; r_a = lp["r_pfosten"] + lp["b_pfosten"] / 2; A = LF["achse"]
    def rmax(kr, z):
        k, _ = BT.laterne(**dict(lp, krempe=kr, z_fuss=46.26)); m_ = k.to_mesh(); m = trimesh.Trimesh(m_.vert_properties[:, :3], m_.tri_verts)
        s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); P = np.asarray(s.vertices)[:, :2]; return float(np.hypot(P[:, 0] - A[0], P[:, 1] - A[1]).max())
    z = zk - 0.05
    ok(rmax(lp["krempe"], z) > r_a * np.sqrt(2) + 0.05, f"K1 Standard: Schuerze unter der Kante breiter als der Rahmen (r {rmax(lp['krempe'], z):.2f} > {r_a * np.sqrt(2):.2f})")
    ok(rmax(dict(lp["krempe"], form="flach"), z) <= r_a * np.sqrt(2) + 0.02, "K2 form 'flach' (mit Beleg) baut die Platte")


if __name__ == "__main__":
    for f in (test_bau_tor_regel, test_paar_foto, test_echter_block_nicht_gebaut, test_krempe_vorlauf_form):
        print(f.__name__)
        try: f()
        except Exception as ex: ok(False, f"{f.__name__}: {type(ex).__name__} {ex}")
    print(f"{len(FEHLER)} Fehler" + (": " + "; ".join(FEHLER[:4]) if FEHLER else ""))
    sys.exit(1 if FEHLER else 0)
