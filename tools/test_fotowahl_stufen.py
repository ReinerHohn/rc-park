#!/usr/bin/env python3
"""test_fotowahl_stufen.py - die Kettenstufen endmodell_tor, vordach_profil, oeffnung_bauart, dach_wandbild waehlen ihre Fotos mit der EINEN Fotowahl
(tools/fotowahl.py) (03.12.2026, Nutzer: "Warum haben wir es nicht schon lange drin? Ich dachte, das ist die Methode").
Befund (Schwabentor 03.12.): endmodell_tor gab jeder Zone einer Fassade dieselben 8 Fotos (Fenster z 34 m und Band z 5 m gleich, verwackelte 153336/153340
mit drin); vordach_profil nahm die groesste Abbildung ohne Schaerfe; oeffnung_bauart Laplace im Ortho; dach_wandbild nur Geometrie.
Synthetisch (Wand y = 0, Schachbrett-Quader, Kameras y = -12, ein Foto verwackelt), ohne GPU, < 5 s:
  A fotowahl generisch: Volumenzone (Blick = Hoehenwinkel), standort_min_m (Serienbild raus mit Grund), richtungen_min (3 Richtungen trotz besserer
    Fotos aus einer Richtung), aufl_max_m (Rechenraster der Stufe), Kam.aus_kdatei == flaeche_ortho.projektion, schmale Zone: Schaerfe messbar.
  B endmodell_tor.fotos_je_zone: verwackeltes Foto raus ('unscharf/verwackelt'), Zone oben ohne die Kamera, die sie nicht sieht ('nicht im Bild');
    ohne K-Dateien laut WARNUNG + alter Weg.
  C vordach_profil.fotos_fuer_vordach: verwackelt raus, gleicher Standort raus; Schalter aus = alter Weg.
  D oeffnung_bauart.fotos_fuer_oeffnung ruft fotowahl.vorrat_waehlen (Zone in der Wandebene der Fassade); ohne Kameras laut WARNUNG + alter Weg.
  E dach_wandbild.fotos_fuer_seite: verwackeltes Foto raus.
  F Quelltext: keine der vier Stufen hat noch eine eigene Fotowahl-Funktion (test_eine_fotowahl-Muster).
Rot auf altem Code: fotos_je_zone / fotos_fuer_vordach / fotos_fuer_oeffnung / fotos_fuer_seite fehlen (AttributeError), F findet fotos_waehlen.
Verwandt: tools/test_eine_fotowahl.py, tools/test_rr_fotowahl.py, tools/test_foto_suche.py. Vorlaeufer: keiner.
Aufruf: python3 -I tools/test_fotowahl_stufen.py   (rc 0 = gruen)"""
import os, sys, io, json, contextlib, shutil, types
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import fotowahl as FW
from pfade import temp_ordner

F = 0
def pruef(ok, text):
    global F
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: F += 1

W_, H_, FPX = 800, 600, 1200.0
def textur(P):                                                       # Quader 0,4 x 0,25 m mit Fugen, jede Reihe versetzt (Kanten in allen Richtungen)
    r = np.floor(P[..., 2] / 0.25); u = P[..., 0] + 0.2 * (r % 2)
    fuge = (np.abs(P[..., 2] - (r + 0.5) * 0.25) > 0.11) | (np.abs(u - (np.floor(u / 0.4) + 0.5) * 0.4) > 0.18)
    return np.where(fuge, 40.0, 150.0 + 60.0 * ((r + np.floor(u / 0.4)) % 2))

def kamera(C, ziel):
    C = np.asarray(C, float); f_ = np.asarray(ziel, float) - C; f_ /= np.linalg.norm(f_); r_ = np.cross(f_, [0, 0, 1.0]); r_ /= np.linalg.norm(r_); u_ = np.cross(f_, r_)
    R = np.stack([r_, u_, f_]); return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=(-R @ C).tolist(), f_px=FPX, cx=W_ / 2, cy=H_ / 2, bild=[W_, H_], k1=0.0), R, C

def rendern(R, C, unscharf=0.0):
    yy, xx = np.mgrid[0:H_, 0:W_].astype(float); d_ = np.stack([(xx - W_ / 2) / FPX, (yy - H_ / 2) / FPX, np.ones_like(xx)], -1) @ R
    lam = -C[1] / np.where(np.abs(d_[..., 1]) < 1e-9, 1e-9, d_[..., 1]); P = C + lam[..., None] * d_
    im = np.where(lam > 0, textur(P), 128.0).astype(np.float32)
    if unscharf: im = cv2.GaussianBlur(im, (0, 0), unscharf)
    return np.clip(im, 0, 255).astype(np.uint8)

td = temp_ordner("test_fotowahl_stufen_")
try:
    # Szene: Wand y = 0 (Aussennormale -y), u = x, Kameras vor der Wand bei y = -12
    STAND = {"k_a": ((-3, -12, 2), (0, 0, 4)), "k_b": ((3, -12, 2), (0, 0, 4)), "k_c": ((0, -11, 1.6), (0, 0, 4)), "k_unscharf": ((1.5, -12.5, 1.7), (0, 0, 4)),
             "k_serie": ((-2.9, -12, 2), (0, 0, 4)), "k_tief": ((-1, -10, 1.5), (0, 0, 2))}
    od = os.path.join(td, "modelle", "obj"); os.makedirs(os.path.join(od, "messprotokoll")); fd = os.path.join(td, "daten", "obj", "fotos"); os.makedirs(fd)
    json.dump(dict(fotos_dir="daten/obj/fotos", stl="x.stl"), open(os.path.join(od, "objekt.json"), "w"))
    KD, KJ, IM = {}, {}, {}
    for n, (C, Z) in STAND.items():
        c, R, C_ = kamera(C, Z); KD[n] = c; IM[n] = rendern(R, C_, 4.0 if n == "k_unscharf" else 0.0)
        cv2.imwrite(os.path.join(fd, n + ".jpg"), IM[n], [cv2.IMWRITE_JPEG_QUALITY, 95])
        json.dump(dict(kamera=c), open(os.path.join(od, "messprotokoll", f"K-{n}.json"), "w"))
        KJ[n + ".jpg"] = dict(Rn=R.tolist(), tn=(-R @ C_).tolist(), C=C_.tolist(), f=FPX, cx=W_ / 2, cy=H_ / 2, W=W_, H=H_, params=[FPX, W_ / 2, H_ / 2, 0.0])
    o, d, n_ = [0.0, 0.0], [1.0, 0.0], [0.0, -1.0]

    # --- A generisch
    kams, bl, ml = FW.kameras_kdateien(os.path.join(od, "objekt.json"))
    import flaeche_ortho as FO
    X = np.array([[0.5, 0.0, 3.0], [-2.0, 0.0, 6.0]]); px, _, _ = FO.projektion(X, KD["k_a"]); x, y, _ = kams["k_a"].proj(X)
    pruef(len(kams) == len(STAND) and np.allclose(px[:, 0], x, atol=1e-6) and np.allclose(px[:, 1], y, atol=1e-6), "A1 Kam.aus_kdatei == flaeche_ortho.projektion, kameras_kdateien laedt alle K-Dateien")
    zone = FW.zone_fassade(o, d, n_, -1.5, 1.5, 2.5, 5.5, -0.5, 1.0, 0.0)
    r = FW.fotowahl(kams, zone, bl, None)
    pruef("k_unscharf" in r["ausgeschlossen"] and r["ausgeschlossen"]["k_unscharf"].startswith("unscharf"), f"A2 verwackeltes Foto raus: {r['ausgeschlossen'].get('k_unscharf')}")
    r2 = FW.fotowahl(kams, zone, bl, None, standort_min_m=1.0)
    pruef("gleicher Standort" in (r2["ausgeschlossen"].get("k_serie") or r2["ausgeschlossen"].get("k_a") or ""), f"A3 standort_min_m: Serienbild raus ({r2['ausgeschlossen'].get('k_serie')})")
    r3 = FW.fotowahl(kams, zone, bl, None, aufl_max_m=0.005)
    pruef(not r3["gewaehlt"] and all("zu fern" in g for g in r3["ausgeschlossen"].values()), "A4 aufl_max_m 5 mm: alle 'zu fern' (Rechenraster der Stufe greift)")
    # richtungen_min: zwei nahe Fotos aus einer Richtung ranken vor; mit richtungen_min 2 und n_max 2 kommt die zweite Richtung dazu
    zk = {k: kams[k] for k in ("k_a", "k_serie", "k_b")}
    r4 = FW.fotowahl(zk, zone, bl, None, n_max=2); r5 = FW.fotowahl(zk, zone, bl, None, n_max=2, richtungen_min=2)
    az = lambda k: np.degrees(np.arctan2(*(kams[k].C[[1, 0]] - np.array([0.0, 0.0])))) % 360
    nr = lambda L: len({round(az(k) / 20) for k in L})
    pruef(nr(r5["gewaehlt"]) == 2 and "k_b" in r5["gewaehlt"], f"A5 richtungen_min: {r5['gewaehlt']} (ohne: {r4['gewaehlt']})")
    zv = FW.zone_volumen([[x_, y_, z_] for x_ in (-1, 1) for y_ in (0.0, 2.0) for z_ in (2.5, 5.5)])
    rv = FW.fotowahl(kams, zv, bl, None)
    pruef(rv["gewaehlt"] and all(rv["je_foto"][k]["blick_cos"] > 0.8 for k in rv["gewaehlt"]), f"A6 Volumenzone: Ansicht je Kamera, Blick = Hoehenwinkel ({rv['gewaehlt']})")
    zs = FW.zone_fassade(o, d, n_, -1.5, 1.5, 3.9, 4.1, -0.5, 1.0, 0.0)     # 0,2 m hoch = ~12 Fotopixel
    s_ = FW.schaerfe(kams["k_a"], zs, bl("k_a"), 0.06)
    pruef(s_ is not None, f"A7 schmale Zone (0,2 m): Schaerfe messbar ({s_ and s_['unschaerfe_px']})")

    # --- B endmodell_tor
    import endmodell_tor as ET
    dd = os.path.join(td, "daten", "obj"); os.makedirs(os.path.join(dd, "fassade"), exist_ok=True)
    json.dump(dict(fassaden=[dict(id="f00", o=o, d=d, n=n_, u=[-4, 4], fotos={k: dict(zellen=100 - i) for i, k in enumerate(["k_unscharf", "k_a", "k_b", "k_c", "k_serie", "k_tief"])})]),
              open(os.path.join(dd, "fassade", "fassaden.json"), "w"))
    geo = lambda z0, z1: dict(art="fassade", o=o, d=d, n=n_, u0=-1.5, u1=1.5, w0=-0.5, w1=1.0, z0=z0, z1=z1)
    Z = {"band_f00_unten": dict(geo=geo(2.5, 4.0), fassade="f00"), "band_f00_oben": dict(geo=geo(9.0, 10.0), fassade="f00")}
    info = {}; buf = io.StringIO()
    with contextlib.redirect_stderr(buf): FZ = ET.fotos_je_zone(os.path.join(od, "objekt.json"), od, dd, Z, n=8, info=info)
    alt = ET.fotos_vorrat(od, dd, Z, 8)
    pruef(alt["band_f00_unten"] == alt["band_f00_oben"] and "k_unscharf" in alt["band_f00_unten"], "B0 alter Weg (fotos_vorrat): beide Zonen dieselben Fotos, verwackeltes dabei")
    pruef("k_unscharf" not in FZ["band_f00_unten"] and info["band_f00_unten"]["aus"]["k_unscharf"].startswith("unscharf"), f"B1 endmodell_tor: verwackelt raus ({info['band_f00_unten']['aus'].get('k_unscharf')})")
    pruef("k_tief" not in FZ["band_f00_oben"] and "nicht im Bild" in info["band_f00_oben"]["aus"].get("k_tief", ""), f"B2 Zone oben: Kamera ohne Sicht raus ({info['band_f00_oben']['aus'].get('k_tief')})")
    pruef(FZ["band_f00_unten"] != FZ["band_f00_oben"], "B3 Fotos je Zone, nicht je Fassade")
    od2 = os.path.join(td, "modelle", "leer"); os.makedirs(os.path.join(od2, "messprotokoll")); shutil.copy(os.path.join(od, "objekt.json"), od2)
    for k in STAND: open(os.path.join(od2, "messprotokoll", f"K-{k}.json"), "w").write("{}")
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf): FZ2 = ET.fotos_je_zone(os.path.join(od2, "objekt.json"), od2, dd, Z, n=8)
    pruef("WARNUNG" in buf.getvalue() and FZ2 == ET.fotos_vorrat(od2, dd, Z, 8), "B4 ohne Messkameras: laute WARNUNG + alter Weg")

    # --- C vordach_profil
    import vordach_profil as VP
    welt = lambda P: np.stack([o[0] + P[:, 0] * d[0] + P[:, 2] * n_[0], o[1] + P[:, 0] * d[1] + P[:, 2] * n_[1], P[:, 1]], 1)
    aussen = lambda C: float((np.asarray(C)[:2] - np.array(o)) @ np.array(n_))
    box = np.array([[u, z, w] for u in (-1.5, 1.5) for z in (2.5, 5.0) for w in (0.0, 1.0)])
    with contextlib.redirect_stdout(io.StringIO()):
        nm, aus = VP.fotos_fuer_vordach(KJ, welt, box, aussen, 3.0, 16, fd, o, d, n_, ((-1.5, 1.5), (2.5, 5.0), (0.0, 1.0), 0.5), None, log=lambda *a: None)
    pruef("k_unscharf.jpg" not in nm and str(aus.get("k_unscharf.jpg", "")).startswith("unscharf"), f"C1 vordach: verwackelt raus ({aus.get('k_unscharf.jpg')})")
    pruef(("k_serie.jpg" in aus and "gleicher Standort" in aus["k_serie.jpg"]) or ("k_a.jpg" in aus and "gleicher Standort" in aus["k_a.jpg"]), "C2 vordach: je Standort ein Foto (fotowahl standort_min_m)")
    VP.FOTOWAHL_AN = False; nm0, _ = VP.fotos_fuer_vordach(KJ, welt, box, aussen, 3.0, 16, fd, o, d, n_, ((-1.5, 1.5), (2.5, 5.0), (0.0, 1.0), 0.5)); VP.FOTOWAHL_AN = True
    pruef("k_unscharf.jpg" in nm0, "C3 Schalter aus = alter Weg (verwackelt drin) - Vergleichsweg bleibt")

    # --- D oeffnung_bauart
    import oeffnung_bauart as OB
    R_ = types.SimpleNamespace(fenster=lambda *a: (0, 2, 0, 2), H=4, W=4)
    OB.orthos_vorrat = lambda fein, fid, R, zone, rand=0.6: [(k, np.zeros((4, 4, 3), np.uint8)) for k in STAND]
    Fs = dict(id="f00", o=o, d=d, n=n_, messflaeche=dict(versatz=0.0))
    gew, aus = OB.fotos_fuer_oeffnung("x", "f00", R_, [-1.0, 1.0, 3.0, 5.0], Fs, os.path.join(od, "objekt.json"))
    pruef("k_unscharf" not in [g[0] for g in gew] and str(aus.get("k_unscharf", "")).startswith("unscharf") and len(gew) >= 3, f"D1 oeffnung: verwackelt raus, {len(gew)} gewaehlt")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): gew0, aus0 = OB.fotos_fuer_oeffnung("x", "f00", R_, [-1.0, 1.0, 3.0, 5.0], Fs, None)
    pruef("WARNUNG" in buf.getvalue() and aus0 == {}, "D2 oeffnung ohne objekt.json: laute WARNUNG + alter Weg")

    # --- E dach_wandbild (Seite = senkrechte Wand als Sonderfall einer Flaeche: M von z 2,5 nach 5,5, e = +x, Normale -y)
    import dach_wandbild as WB
    s = np.linspace(0, 3.0, 13); G = dict(name="-n", M=np.stack([np.zeros_like(s), np.zeros_like(s), 2.5 + s], 1), e=np.tile([1.0, 0, 0], (13, 1)), L=np.full(13, 3.0), s=s, c=0.0)
    Xg, Ng, inn, _, _ = WB.raster(G, 0.1)
    class A_: zelle = 0.04; n_fotos = 10; max_winkel = 75.0; max_mpp = 0.06
    cams = {k: (KD[k], os.path.join(fd, k + ".jpg")) for k in STAND}
    with contextlib.redirect_stdout(io.StringIO()): wahl, aus = WB.fotos_fuer_seite(G, Xg, Ng, inn, cams, FO, A_)
    pruef("k_unscharf" not in [w[1] for w in wahl] and str(aus.get("k_unscharf", "")).startswith("unscharf") and len(wahl) >= 3, f"E1 dach_wandbild: verwackelt raus, {len(wahl)} gewaehlt")

    # --- F Quelltext: keine eigene Fotowahl mehr
    import test_eine_fotowahl as TE
    fu = TE.funde()
    pruef(not any(k in fu for k in ("endmodell_tor.py", "vordach_profil.py", "oeffnung_bauart.py", "dach_wandbild.py")), f"F1 keine eigene Fotowahl-Funktion mehr in den vier Stufen ({ {k: v for k, v in fu.items() if k in ('endmodell_tor.py', 'vordach_profil.py', 'oeffnung_bauart.py', 'dach_wandbild.py')} })")
finally:
    shutil.rmtree(td, ignore_errors=True)
print(f"ERGEBNIS: {'OK' if F == 0 else f'{F} FEHLER'}")
sys.exit(1 if F else 0)
