#!/usr/bin/env python3
"""test_uhr_zwei_zeiger.py - STUNDEN- UND MINUTENZEIGER JE EIGENE EBENE + GEMESSENE BREITE (17.12.2026 P-N, eigene Sichtpruefung Stand k224400 + ANNAHME 4/5
des Zeigerabstand-Fixes 266e1dc9a: nur die Nabe war gemessen, beide Zeiger lagen in EINER Platte; Zeigerbreite = Druckminimum, nicht gemessen. Im Foto
stehen die Zeiger sichtbar getrennt, der Minutenzeiger vor dem Stundenzeiger, und sind breiter). Synthetisch, CPU, < 60 s. Generisch: keine Uhr-Kennung.
  M1 zeiger_ebenen_aus_rohfotos + zeiger_ebenen_entscheiden: 8 synthetische Rohfoto-Orthos der Nabenebene (Kamerahebel g wie Schwabentor f00), Minutenzeiger
     +0,01 m, Stundenzeiger -0,10 m gegen die Nabe -> beide Ebenen +- 0,025 m, getrennt, Minute vor Stunde; Breite Minutenarm 0,13 / Stundenarm 0,06 +- 0,015 m;
     Laenge Nabe->Sonne 1,15 +- 0,03 m (Laengs-Parallaxe, vorher Nabenebene angenommen).
  M2 ohne Hebel (alle Kameras gleich): KEINE Ebenen, nicht getrennt (nie erfinden); zeiger_ebenen_ergaenzen schreibt Fotoauftrag.
  B1 Bau getrennt: zwei Platten - Vorderkante Minutenzeiger = Randwulst + h_minute, Sonne (Stundenplatte) = Randwulst + h_stunde (+- 1 cm), Minute VOR Stunde.
  B2 Minutenschaft so breit wie gemessen (0,13 m): Saeule 0,05 m neben der Achse trifft den Schaft (alt: d_min 0,07 -> verfehlt).
  B3 ein zusammenhaengender Koerper (Achse traegt beide Platten, auch mit Nabenstern - erster Bau f00 zerfiel in 3 Teile); Luft zwischen Blatt und Stundenplatte >= d_min.
  B4 Finder-Kapseln je Zeiger in SEINER Ebene (Minutenkapsel tiefer als Sonnenkapsel um h_minute - h_stunde).
  B5 nicht getrennt -> EINE Platte + Hinweis 'Zeigerebenen NICHT getrennt' (nie still).
Rote Probe: --alt <ordner> laedt uhren_wandbild_alt.py / bauteile_alt.py / relief_einsatz_alt.py (git show <basis>:tools/... dorthin) - muss ROT sein.
Aufruf: tools/py tools/test_uhr_zwei_zeiger.py. rc 0 = gruen.
"""
import os, sys, types, json, copy
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.setdefault("SCALE", "87"); os.environ.setdefault("MINMM", "0.8")
if "--alt" in sys.argv:
    sys.path.insert(0, sys.argv[sys.argv.index("--alt") + 1]); import uhren_wandbild_alt as UW, bauteile_alt as BT, relief_einsatz_alt as RE
    sys.modules["relief_einsatz"] = RE
else:
    import uhren_wandbild as UW, bauteile as BT
from manifold3d import Manifold
from pfade import temp_ordner
from test_uhr_ein_mass import vektor, npz

F = 0
D_MIN = 0.8 * 87 / 1000.0
PX = 0.005; RI = 1.64; H_N = 0.25; DH_M = 0.01; DH_S = -0.10; A_S = 1.15; B_M = 0.13; B_S = 0.06


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def bild(g, th, tm):
    """Rohfoto-Ortho der Nabenebene: Nabe (Scheibe 0,12) unverschoben; Stundenzeiger (Mond-Arm, Sonnen-Arm Breite B_S, Sonne 0,24 + 12 Strahlen bis 0,40)
    um -DH_S g, Minutenzeiger (Gegenarm, Pfeilarm Breite B_M, Pfeil) um -DH_M g verschoben (u, z; Zeile 0 = oben)."""
    halb = RI + 2 * D_MIN; N = int(round(2 * halb / PX)); c = (np.arange(N) + 0.5) * PX - halb; X, Y = np.meshgrid(c, -c); g = np.asarray(g, float)
    def stab(p, q, b):
        d = q - p; L = np.linalg.norm(d); e = d / L; t = (X - p[0]) * e[0] + (Y - p[1]) * e[1]; s = np.abs((X - p[0]) * e[1] - (Y - p[1]) * e[0])
        return (t >= 0) & (t <= L) & (s <= 0.5 * b)
    eh = np.array([np.cos(np.radians(th)), np.sin(np.radians(th))]); em = np.array([np.cos(np.radians(tm)), np.sin(np.radians(tm))])
    os_ = -DH_S * g; om = -DH_M * g; sc = os_ + A_S * eh; G = np.zeros_like(X, bool)
    G |= stab(os_ - 1.30 * eh, os_, 0.04) | stab(os_, sc, B_S)
    r = np.hypot(X - sc[0], Y - sc[1]); a = np.arctan2(Y - sc[1], X - sc[0]); G |= r <= 0.24
    G |= (r <= 0.40) & (np.abs(((a * 12 / (2 * np.pi)) % 1.0) - 0.5) * 2 * np.pi * r / 12 < np.maximum(0.06 * (0.40 - r) / 0.16, 0.0))
    cm = os_ - 1.40 * eh; G |= (np.hypot(X - cm[0], Y - cm[1]) <= 0.3) & ~(np.hypot(X - cm[0] - 0.12 * eh[0], Y - cm[1] - 0.12 * eh[1]) <= 0.24)
    G |= stab(om - 1.55 * em, om, 0.065) | stab(om, om + 1.30 * em, B_M)
    q = np.array([-em[1], em[0]]); P = np.array([om + 1.30 * em + 0.24 * q, om + 1.75 * em, om + 1.30 * em - 0.24 * q])
    Gp = np.zeros(X.shape, np.uint8); cv2.fillPoly(Gp, [np.round(np.c_[(P[:, 0] + halb) / PX - 0.5, (halb - P[:, 1]) / PX - 0.5]).astype(np.int32)], 1); G |= Gp.astype(bool)
    G |= np.hypot(X, Y) <= 0.12
    B = np.where(G, 200, 60).astype(np.float32); B[np.hypot(X, Y) > RI] = 120
    return cv2.GaussianBlur(B, (0, 0), 1.0).astype(np.uint8)


def szene(gs):
    """Fake-SfM: je Kamera g = (T.d, T_z) / D bezogen auf die Nabenebene (Fassade o=(0,0), d=(1,0), n=(0,1), Uhr u 0 z 30); mitte_orthos -> Einheitskarten."""
    Fz = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], id="fx"); U = dict(u=0.0, z=30.0, mitte_fotos=dict(w=0.0), zeigerebene=dict(h=H_N, benutzt=H_N, n=7, mad=0.02))
    M = np.array([0.0, H_N, 30.0]); kams = {}; bilder = {}; D = 20.0
    for i, (g, th, tm) in enumerate(gs):
        kams[f"k{i}"] = types.SimpleNamespace(C=M + np.array([g[0] * D, D, g[1] * D])); bilder[f"k{i}"] = bild(g, th, tm)
    N = next(iter(bilder.values())).shape[0]; xx, yy = np.meshgrid(np.arange(N, dtype=np.float32), np.arange(N, dtype=np.float32))
    UW.mitte_orthos = lambda F_, U_, k_, px, halb, fotopx_max=None, w_vor=0.0: [(0.008, nm, xx, yy) for nm in kams]
    return Fz, U, kams, bilder.get


def V_syn():
    return dict(richtung=1, ri=RI, ra=2.5, zeiger=dict(stunde_w=330.0, sonne_r=0.24, sonne_abstand=1.10, sonne_r_strahl=0.40, minute_w=30.0, minute_r=1.75, gegen_r=1.55,
                                                    pfeil_b=0.48, pfeil_l=0.45, pfeil_basis=1.30, schaft_b=0.02, nabe_r=0.12, mond=dict(x=-0.6, y=-1.2, r=0.3, abstand=1.40)))


def messen():
    print("M1 Ebenen und Breiten je Zeiger aus synthetischen Rohfotos")
    if not hasattr(UW, "zeiger_ebenen_aus_rohfotos"): pruef(False, "zeiger_ebenen_aus_rohfotos fehlt (alt: nur die Nabe gemessen, beide Zeiger EINE Ebene)"); return
    gs = [((-0.10, -0.41), 100, 20), ((-0.26, -0.76), 101, 330), ((-0.57, -1.45), 102, 200), ((-0.82, -3.0), 103, 45), ((0.30, -0.80), 104, 160),
          ((0.20, -2.50), 105, 250), ((-0.10, -1.60), 106, 10), ((0.45, -0.78), 107, 300)]
    Fz, U, kams, bl = szene(gs); roh = UW.zeiger_ebenen_aus_rohfotos(Fz, U, kams, bl, V_syn(), H_N)
    K = UW.zeiger_ebenen_entscheiden(roh, H_N)
    Mi, St = K.get("minute") or {}, K.get("stunde") or {}
    pruef(Mi and abs(Mi["h"] - (H_N + DH_M)) <= 0.025, f"Minutenebene {Mi.get('h')} (Soll {H_N + DH_M}, SE {Mi.get('se')}, n {Mi.get('n')})")
    pruef(St and abs(St["h"] - (H_N + DH_S)) <= 0.025, f"Stundenebene {St.get('h')} (Soll {H_N + DH_S}, SE {St.get('se')}, n {St.get('n')})")
    pruef(K.get("getrennt") and Mi.get("h", 0) > St.get("h", 1), f"getrennt + Minute vor Stunde: {K.get('grund')}")
    br = K.get("breiten") or {}
    pruef(abs((br.get("minute_pfeil") or {}).get("wert", 0) - B_M) <= 0.015, f"Breite Minutenarm {br.get('minute_pfeil')} (Soll {B_M})")
    pruef(abs((br.get("stunde_sonne") or {}).get("wert", 0) - B_S) <= 0.015, f"Breite Stundenarm {br.get('stunde_sonne')} (Soll {B_S})")
    pruef(abs(St.get("laenge", 0) - A_S) <= 0.03, f"Laenge Nabe->Sonne {St.get('laenge')} (Soll {A_S}; ohne Laengs-Parallaxe |y| im Mittel kuerzer)")
    print("M2 ohne Hebel: keine Ebenen, Fotoauftrag")
    Fz, U, kams, bl = szene([((-0.10, -0.41), 100 + i, 20 + 40 * i) for i in range(5)]); V = V_syn()
    K = UW.zeiger_ebenen_ergaenzen(V, U, Fz, kams, bl)
    pruef(not K.get("getrennt") and K.get("fotoauftrag") and not (K.get("stunde") or {}).get("h"), f"gleiche Kamera x5 -> getrennt {K.get('getrennt')}, Stunde {K.get('stunde')}, Fotoauftrag {bool(K.get('fotoauftrag'))}")


def json_uhr(d, ZZ):
    U = dict(u=0.0, z=10.0, d_aussen=5.0, d_innen=3.2, zifferblatt=npz(d, "uhr_z.npz"), zifferblatt_fotos=["a", "b", "c"], variante="vektor", vektor=vektor(2.5),
             zeigerebene=dict(h=0.20, mad=0.02, n=7, benutzt=0.20))
    U["vektor"]["zeiger"].update(minute_b=B_M, minute_b_gegen=0.07, stunde_b=B_S, stunde_b_mond=0.05, nabe_strahlen=8, nabe_r_strahl=0.27, nabe_phase=10.0)   # Stern: Stundenarme muessen unter ihm durchlaufen (Bild f00: 3 Teile)
    if ZZ is not None: U["zeigerebenen"] = ZZ
    p = os.path.join(d, "uhren_auto.json"); json.dump(dict(f00=dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], uhren=[U])), open(p, "w")); return p


def saeule(k, u, z, b=0.02):
    s = k ^ Manifold.cube((b, 4.0, b)).translate((u - b / 2, -2.0, z - b / 2)); st = []
    for p in s.decompose():
        V = np.asarray(p.to_mesh().vert_properties)[:, :3]; st.append((float(V[:, 1].min()), float(V[:, 1].max())))
    return sorted(st)


def bauen():
    hm, hs = 0.26, 0.15; rand = 0.10 + 0.005 + 0.07
    ZZ = dict(getrennt=True, grund="synthetisch", minute=dict(h=hm, dh=0.01, se=0.004, n=9), stunde=dict(h=hs, dh=-0.1, se=0.02, n=9, laenge=1.3))
    d0 = temp_ordner("test_uhr_zwei_zeiger_"); os.environ.pop("UHR_VARIANTE", None); os.environ.pop("OHNE_ZIFFERBLATT", None)
    dA = os.path.join(d0, "a"); os.makedirs(dA); k, bel = BT.uhren_aus_json(BT.M(), json_uhr(dA, ZZ))
    Zg = vektor(2.5)["zeiger"]; vec = lambda w, r: (np.sin(np.radians(w)) * r, 10.0 + np.cos(np.radians(w)) * r)
    stM = saeule(k, *vec(Zg["minute_w"], 0.9)); stS = saeule(k, *vec(Zg["stunde_w"], Zg["sonne_abstand"]))
    print("B1 zwei Platten, Minute vor Stunde")
    fM = stM[-1][1] if stM else 0; fS = stS[-1][1] if stS else 0
    pruef(abs(fM - (rand + hm)) < 0.01, f"Vorderkante Minutenzeiger {fM:.3f} = Randwulst {rand:.3f} + {hm}")
    pruef(abs(fS - (rand + hs)) < 0.01, f"Vorderkante Sonne/Stundenplatte {fS:.3f} = Randwulst {rand:.3f} + {hs} (alt: eine Platte {rand + 0.20:.3f})")
    pruef(fM > fS + D_MIN - 1e-3, f"Minute vor Stunde um {fM - fS:.3f} m >= d_min")
    print("B2 Breite wie gemessen")
    e = np.array([np.cos(np.radians(Zg["minute_w"])), -np.sin(np.radians(Zg["minute_w"]))]); u0, z0 = vec(Zg["minute_w"], 0.9)
    st2 = saeule(k, u0 + 0.05 * e[0], z0 + 0.05 * e[1], 0.01)
    pruef(bool(st2) and abs(st2[-1][1] - (rand + hm)) < 0.01, f"Saeule 0,05 m neben der Minutenachse trifft den Schaft (Breite {B_M}): {[(round(a, 3), round(b, 3)) for a, b in st2]}")
    print("B3 haelt + Luft")
    pruef(len(k.decompose()) == 1, f"ein zusammenhaengender Koerper ({len(k.decompose())} Teile)")
    luft = max([stS[i + 1][0] - stS[i][1] for i in range(len(stS) - 1)], default=0.0)
    pruef(len(stS) >= 2 and luft >= D_MIN - 1e-3, f"Luft Blatt -> Stundenplatte {luft:.3f} >= d_min ({stS})")
    print("B4 Finder-Kapseln je Ebene")
    tl = ((bel[0].get("zeitveraenderlich") or {}).get("teile") or []) if bel else []; ws = sorted(set(round(t_["a"][1], 3) for t_ in tl))
    pruef(len(ws) >= 2 and abs((ws[-1] - ws[0]) - (hm - hs)) < 0.01, f"Kapsel-Tiefen {ws} (Abstand Soll {hm - hs})")
    hw = bel[0].get("hinweis", "") if bel else ""
    pruef("Zwei Zeigerplatten" in hw, "Beleg nennt 'Zwei Zeigerplatten' + Druckmerkmal")
    print("B5 nicht getrennt -> eine Platte + Hinweis")
    dB = os.path.join(d0, "b"); os.makedirs(dB); ZN = dict(ZZ, getrennt=False, grund="Ebenen nicht getrennt (synthetisch)")
    kB, bB = BT.uhren_aus_json(BT.M(), json_uhr(dB, ZN)); stB = saeule(kB, *vec(Zg["stunde_w"], Zg["sonne_abstand"]))
    pruef("Zeigerebenen NICHT getrennt" in bB[0].get("hinweis", "") and stB and abs(stB[-1][1] - (rand + 0.20)) < 0.01,
          f"Hinweis + Sonne in der Nabenebene {stB[-1][1] if stB else None:.3f}")


def main():
    messen(); bauen()
    print(f"{'ROTE PROBE (--alt): ' if '--alt' in sys.argv else ''}{F} Fehler"); sys.exit(1 if F else 0)


if __name__ == "__main__":
    main()
