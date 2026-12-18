#!/usr/bin/env python3
"""test_gewaende_einzelfotos.py - P0-C 18.12.2026, Tordurchfahrt f00 'katalog' (Kurzkette kurz_20261217_164222, Bauweise-Element 112, Erfindungs-Tor ROT).
Verwandt: tools/test_tor_gewaende_abschluss.py (TOR41 Abschluss-Regel), tools/test_kette_1122c.py (Gewaende-Wahl mit Ruecksprung).

Ursache (Klasse): oeffnungen_aus_kanten.gewaende_waehlen nahm eine 'zweite parallele Kante' 0,41 m innen als Gewaende an (lichte Weite 4,40 statt Aussenkante 5,21),
die nur im MOSAIK (feines Wandbild/Mittelbild mischen Fotos) stand: Einzelfoto-Beleg der Innenkante 1 von 29 sehenden Fotos (Aussenkante 20 von 29) - und das bei
JEDER Kantentiefe -0,3..1,5 m (Tiefen-Sweep, Parallaxe je Foto). gestalt_quelle bekam 1 Foto -> Bauweise 'katalog', lichte Oeffnung erfunden.
Regel: die zweite Kante muss - sobald die erste in der Mehrheit der Einzelfotos steht - selbst in der Mehrheit stehen, bei ihrer eigenen Tiefe
(tiefe_sweep_beleg: je Tiefe dt Umriss in jedem Einzelfoto um dt x (ru, rz) verschoben; Spitze >= 2 x Untergrund, >= 3 Fotos).
Proben (synthetisch: 8 Einzelfoto-Orthos mit echter Parallaxe, Spitzbogen 4 m):
  1 echte tiefe Innenkante (0,5 m hinter der Wand): Sweep findet Tiefe 0,5 +- 0,06 und die Mehrheit; einzelfoto_beleg in der Wandebene NICHT (Grund fuer den Sweep)
  2 Mosaik-Kante (in keinem Einzelfoto): Sweep spitze_ok False / keine Mehrheit
  3 Aussenkante in der Wandebene: einzelfoto_beleg Mehrheit; Sweep Tiefe ~0
  4 gewaende_waehlen: einzeln_ok False -> keine zweite Kante (lichte Weite = Aussenkante); True -> Gewaende bleibt; None -> wie bisher (echte Kandidaten f00 1201c)
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_gewaende_einzelfotos.py (cv2, scipy; < 60 s)."""
import sys, os, json
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import oeffnungen_aus_kanten as O
F_ = 0


def pruef(ok, t):
    global F_
    print(("  ok     " if ok else "  FEHLER ") + t); F_ += not ok


ZL = 0.01; U0, U1, Z0, Z1 = -4.0, 4.0, -0.5, 8.5
F = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], raster=dict(u0=U0, z1=Z1, zelle=ZL))
E = dict(o=[0.0, 0.0], d=[1.0, 0.0])
NJ, NI = int((U1 - U0) / ZL), int((Z1 - Z0) / ZL)
KAM = [np.array(c, float) for c in ([-6, 9, 1.6], [-3, 12, 1.7], [0, 10, 1.6], [3, 11, 1.8], [6, 9, 1.6], [-4, 15, 6.0], [4, 14, 9.0], [0, 18, 3.0])]
AUSSEN = dict(uL=-2.0, uR=2.0, zk=3.5, h=2.8)
INNEN = O.versetzt(AUSSEN, "spitzbogen", -0.4)
ZS = 0.2


def parallaxe(A, C):
    P = np.c_[A[:, 0], np.zeros(len(A)), A[:, 1]]; v = C[None, :] - P; vn = v[:, 1]
    return np.c_[v[:, 0] / vn, v[:, 2] / vn]


def polygon(s_, dt, C):
    import cv2
    M, teil = O.umriss(s_["uL"], s_["uR"], s_["zk"], s_["h"], ZS - 0.5, schritt=0.01)
    L, R, T = M[teil == 0], M[teil == 1], M[teil == 2]
    P = np.vstack([L, T[::-1], R[::-1]]); P = P + dt * parallaxe(P, C)
    return np.c_[(P[:, 0] - U0) / ZL - 0.5, (Z1 - P[:, 1]) / ZL - 0.5].round().astype(np.int32)


def ortho(kanten, C, rng):
    """Graubild: Wand 190, je Kante (Umriss, Tiefe, Ton innen) eine dunklere Flaeche, Textur-Rauschen."""
    import cv2
    g = np.full((NI, NJ), 190.0, np.float32)
    for s_, dt, ton in kanten:
        m = np.zeros((NI, NJ), np.uint8); cv2.fillPoly(m, [polygon(s_, dt, C)], 1); g[m > 0] = ton
    g += rng.normal(0, 6, g.shape).astype(np.float32); return np.clip(g, 1, 255).astype(np.uint8)


def wandbild(kanten):
    rng = np.random.default_rng(7)
    einz = [(f"k{i}", ortho(kanten, C, rng), C) for i, C in enumerate(KAM)]
    return O.wandbild_aus(F, np.full((NI, NJ), 190, np.float32), E, einz, quelle="test")


# 1 + 3: Aussenkante in der Wandebene, Innenkante (Gewaende) 0,5 m tief
W = wandbild([(AUSSEN, 0.0, 120.0), (INNEN, 0.5, 40.0)])
b = O.tiefe_sweep_beleg(W, INNEN, "spitzbogen", ZS)
n_e = len(O.einzelfoto_beleg(W, INNEN, "spitzbogen", ZS)["fotos"])
pruef(b is not None and b["spitze_ok"] and abs(b["tiefe"] - 0.5) <= 0.06 and len(b["fotos"]) >= 0.5 * b["gesehen"],
      f"1 tiefe Innenkante: Sweep Tiefe {b and b['tiefe']} (soll 0,5), {b and len(b['fotos'])}/{b and b['gesehen']} Fotos, Untergrund {b and b['untergrund']}")
pruef(n_e < 0.5 * len(KAM), f"1b dieselbe Kante in der Wandebene (alter Beleg): nur {n_e}/{len(KAM)} Fotos - darum der Sweep")
ba = O.einzelfoto_beleg(W, AUSSEN, "spitzbogen", ZS); bs = O.tiefe_sweep_beleg(W, AUSSEN, "spitzbogen", ZS)
pruef(len(ba["fotos"]) >= 0.5 * ba["gesehen"] and abs(bs["tiefe"]) <= 0.06, f"3 Aussenkante: Wandebene {len(ba['fotos'])}/{ba['gesehen']}, Sweep-Tiefe {bs['tiefe']}")

# 2: Mosaik-Kante - die Einzelfotos zeigen nur die Aussenkante
W2 = wandbild([(AUSSEN, 0.0, 40.0)])
b2 = O.tiefe_sweep_beleg(W2, INNEN, "spitzbogen", ZS)
pruef(b2 is not None and not (b2["spitze_ok"] and len(b2["fotos"]) >= 0.5 * b2["gesehen"]),
      f"2 Mosaik-Kante: Sweep {b2 and len(b2['fotos'])}/{b2 and b2['gesehen']} Fotos, spitze_ok {b2 and b2['spitze_ok']} -> kein Beleg")

# 4: gewaende_waehlen mit echten Kandidaten (f00 1201c, test_tor_gewaende_abschluss Probe 2)
X = json.load(open(os.path.join(H, "testdata", "tor_gewaende_1201c.json")))["tore"]["f00_wand_o0"]
kand = [(g, bv, (dict(X["innen"]), be, ba_)) for g, bv, be, ba_ in X["kand"]]
args = [dict(X["s"]), kand, X["untergrund"], X["quellen"], O.kurve_streuung(X["kurve"])]
zw0, g0, _ = O.gewaende_waehlen(*args)
zw1, g1, gp1 = O.gewaende_waehlen(*args, einzeln_ok=lambda u_: (False, dict(fotos=1, gesehen=29)))
zw2, g2, _ = O.gewaende_waehlen(*args, einzeln_ok=lambda u_: (True, dict(fotos=20, gesehen=29)))
pruef(zw0 is not None and g0 < 0, f"4a ohne Einzelfoto-Pruefung wie bisher: Gewaende g {g0:+.2f}")
pruef(zw1 is None and g1 == 0.0 and any(p.get("einzelfotos_ok") is False for p in gp1), f"4b Einzelfotos belegen die zweite Kante nicht -> keine (g {g1})")
pruef(zw2 is not None and abs(g2 - g0) < 1e-9, f"4c Einzelfotos belegen sie -> Gewaende bleibt (g {g2:+.2f})")
print(f"test_gewaende_einzelfotos: {F_} Fehler"); sys.exit(1 if F_ else 0)
