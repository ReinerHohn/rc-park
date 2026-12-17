#!/usr/bin/env python3
"""test_loch_gewaende_tuer.py - Tuer/Loch am Wandbildrand: Gewaende-Streifen, Fransen unter der Schwelle/neben dem Gewaende, angeschnittene Seite aus
Mehrfotokanten (25.11.2026), < 20 s, nur CPU, synthetisch (keine Bauwerkswerte).

Anlass (Kette 1122zf, Tuer Treppenturm Nord, Zone fenster_tuer_f04: F1 0,81 -> 0,63, Vergleichsbild am Foto):
  2 GEWAENDE-STREIFEN 3 cm am rechten Wandbildrand: dunkle Lochzellen jenseits des Lochkastens lagen im Gewaende-Umriss (Relief = Umriss minus Lochkasten).
  3 FRANSEN: Umriss 0,57 -> 1,47 m2 mit Pfeilersteinen/Boden gleicher Farbe unter und neben der Schwelle (Fall 'weit').
  4 TUER ZU SCHMAL: rechte Seite 'angeschnitten' kam aus dem Erkennerkasten; die Fotos zeigen die Tuer weiter.
Teile:
  A Tuer im Portal, Wandbild endet rechts mitten im Tuerblatt, Boden/Stufe in Gewaendefarbe unter der Schwelle -> loch_messen(art='tuer'): kein Gewaende unter der
    Schwelle, kein Gewaende naeher als LEER_RAND an Zellen ohne Foto, kein Streifen jenseits des Lochkastens. ROT-Proben: art=None zieht den Boden mit; alter Umriss
    (Loch ohne Kastengrenze) reicht bis an den Bildrand.
  B Fenster mit breitem Keilstein-Faecher (Fall 'weit', Wand = Farbe aussen) + Franse in Gewaendefarbe zwischen Bruchstein und Boden -> Faecher bleibt (Strahl von der Lochmitte
    verlaesst ihn an einer Fotokante gegen die Wand), Franse weg (Austritt in Bruchstein/Sockel). ROT-Probe: ohne strahl_beleg -> Franse bleibt.
  C seite_aus_fotos: 6 synthetische Fotos einer Wand, Tuer u 0,30..1,20, Wandbild endet bei 1,00 -> Seite 1,20 +-0,02 aus >= 3 einigen Fotos. Gegenprobe: Tuer endet an
    der Schnittkante -> 1,00 +-0,02. Guard: Rauschbilder -> keine Seite (Grund).
  F (26.11.2026, Bestand-Tor 1122zj f04 0,727 -> 0,499) Tuer mit 0,25-m-Laibung, Fotos mit 3D-Strahl gerendert (Laibung sichtbar je nach Blick), Wandbild-Kante links
    0,25 statt Lichte 0,15 -> seiten_messen: links 0,15 aus Fotos, rechts bestaetigt, Gewaende-Franse jenseits der Aussenkante gekappt. ROT-Probe alter Weg (nur
    angeschnittene Seiten) bleibt 0,25; Guard: Laibung ANNAHME -> nichts.
  G Profiliertes Gewaende (Fase staerker als Sandstein/Putz): Aussenkante = aeusserste deutliche Kante 1,40; ROT-Probe staerkste Kante -> Fase 1,27."""
import sys, os, json, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import loch_gewaende as LG

F = 0
WAND, SAND, TUER, GRAU, BODEN = (200, 205, 212), (95, 108, 165), (60, 55, 25), (105, 112, 118), (70, 72, 74)


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def raster(U0, U1, Z0, Z1, C):
    H, W = int(round((Z1 - Z0) / C)), int(round((U1 - U0) / C)); uu = U0 + C * (np.arange(W) + 0.5); zz = Z1 - C * (np.arange(H) + 0.5)
    return np.meshgrid(uu, zz), H, W


def umriss_flaeche(um):
    P = np.asarray(um, float); return 0.5 * abs(float(np.dot(P[:, 0], np.roll(P[:, 1], 1)) - np.dot(P[:, 1], np.roll(P[:, 0], 1))))


def teil_a():
    import cv2
    print("A) Tuer am Wandbildrand")
    U0, U1, Z0, Z1, C = -2.0, 2.0, -0.5, 4.0, 0.01; (UU, ZZ), H, W = raster(U0, U1, Z0, Z1, C)
    rng = np.random.default_rng(4); im = np.zeros((H, W, 3)) + np.array(WAND) + rng.normal(0, 3.0, (H, W, 1))
    def feld(u0, u1, z0, z1, f): im[(UU >= u0) & (UU <= u1) & (ZZ >= z0) & (ZZ <= z1)] = f
    feld(-2.0, 2.0, -0.5, 0.3, BODEN); feld(-0.4, 1.6, 0.0, 0.3, SAND)            # Boden, Stufe in Gewaendefarbe unter der Schwelle
    feld(0.0, 1.6, 0.3, 2.75, SAND); feld(0.25, 1.30, 0.3, 2.45, TUER)             # Portal + Tuerblatt
    UE = 1.0; im[UU > UE] = 0                                                       # Wandbild endet mitten im Tuerblatt (Polygonkante)
    bgr = np.clip(im, 0, 255).astype(np.uint8); R = LG.Raster(U0, Z1, C, H, W)
    zone = [-0.1, 0.95, 0.25, 2.8]
    e = LG.loch_messen(bgr, R, zone, [(0.2, 0.98, 0.3, 2.5)], art="tuer"); i0, j0, m, g = e.pop("_masken")
    L = e.get("loch") or {}
    pruef("rechts" in (L.get("angeschnitten") or []), f"Loch rechts angeschnitten {L.get('angeschnitten')} (u {L.get('u0')}..{L.get('u1')})")
    G = e.get("gewaende") or {}; um = np.asarray(G.get("umriss") or [[0, 0]], float)
    pruef(bool(G) and um[:, 1].min() >= L.get("z0", 9) - 0.03, f"Tuer: kein Gewaende unter der Schwelle (Umriss z min {um[:, 1].min():.2f}, Schwelle {L.get('z0')})")
    pruef(bool(G) and um[:, 0].max() <= max(L.get("u1", 0), UE - LG.LEER_RAND) + 0.03, f"kein Streifen am Bildrand: Umriss u max {um[:, 0].max():.3f} (Lochkasten {L.get('u1')}, Bildrand {UE})")
    Ug, Zg = UU[i0:i0 + g.shape[0], j0:j0 + g.shape[1]], ZZ[i0:i0 + g.shape[0], j0:j0 + g.shape[1]]
    pruef(not (g & (Ug > UE - LG.LEER_RAND + C)).any(), f"keine Gewaendezelle naeher als LEER_RAND {LG.LEER_RAND} an Zellen ohne Foto")
    pruef(bool(G) and 0.5 <= G.get("flaeche_m2", 0) <= 1.0, f"Gewaendeflaeche {G.get('flaeche_m2')} m2 (Portal links 0,25 x 2,15 + Sturz 0,3 x ~0,75 ~ 0,8)")
    # ROT-Proben alter Weg
    e0 = LG.loch_messen(bgr, R, zone, [(0.2, 0.98, 0.3, 2.5)], art=None); e0.pop("_masken")
    um0 = np.asarray((e0.get("gewaende") or {}).get("umriss") or [[0, 9]], float)
    pruef(um0[:, 1].min() < L.get("z0", 0) - 0.1, f"ROT-Probe ohne Tuer-Regel: Gewaende unter der Schwelle (z min {um0[:, 1].min():.2f})")
    voll = (g | cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)).astype(np.uint8)
    cs, _ = cv2.findContours(voll, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); P = max(cs, key=cv2.contourArea)[:, 0, :]
    umax_alt = R.u0 + (j0 + P[:, 0].max()) * C
    pruef(umax_alt > L.get("u1", 9) + 0.015, f"ROT-Probe alter Umriss (Loch ohne Kastengrenze): u max {umax_alt:.3f} > Lochkasten {L.get('u1')} (Streifen)")


def teil_b():
    print("B) weites Gewaende: Faecher bleibt, Franse weg")
    U0, U1, Z0, Z1, C = -3.0, 3.0, -0.5, 6.0, 0.01; (UU, ZZ), H, W = raster(U0, U1, Z0, Z1, C)
    rng = np.random.default_rng(6); im = np.zeros((H, W, 3)) + np.array(WAND) + rng.normal(0, 3.0, (H, W, 1))
    def feld(m_, f): im[m_] = f
    r_ = np.hypot(UU, ZZ - 2.6)
    feld((r_ <= 1.45) & (ZZ >= 2.6), SAND); feld((np.abs(UU) <= 0.75) & (ZZ >= 1.3) & (ZZ <= 2.6), SAND)        # Faecher + Gewaende 0,75 breit um die Tuer
    feld((np.abs(UU) <= 0.45) & (ZZ >= 1.3) & (ZZ <= 2.6) | (np.hypot(UU, ZZ - 2.6) <= 0.45) & (ZZ >= 2.6), TUER)   # Rundbogentuer (Tuerblatt dunkel), Schwelle z 1,3
    feld((ZZ >= 0.9) & (ZZ < 1.3), BODEN)                                           # Boden/Stufe unter der Schwelle
    feld((UU >= -2.2) & (UU <= -0.75) & (ZZ >= 1.3) & (ZZ < 1.4), BODEN)            # Sockelband links
    feld((UU >= -1.9) & (UU <= -0.75) & (ZZ >= 1.4) & (ZZ < 1.65), SAND)            # FRANSE in Gewaendefarbe zwischen Sockel und Bruchstein (ueber der Schwelle)
    feld((UU >= -1.9) & (UU <= -0.75) & (ZZ >= 1.65) & (ZZ <= 2.4), GRAU)           # Bruchstein links neben dem Gewaende
    bgr = np.clip(im, 0, 255).astype(np.uint8); R = LG.Raster(U0, Z1, C, H, W); zone = [-0.5, 0.5, 1.25, 3.1]
    fan = lambda g_, U_, Z_: (g_ & (Z_ > 3.4) & (np.hypot(U_, Z_ - 2.6) > 1.0)).sum() * C * C
    e = LG.loch_messen(bgr, R, zone, [], art="tuer"); i0, j0, m, g = e.pop("_masken")
    Ug, Zg = UU[i0:i0 + g.shape[0], j0:j0 + g.shape[1]], ZZ[i0:i0 + g.shape[0], j0:j0 + g.shape[1]]
    pruef(e.get("wand_weit") is True, f"Fall weit erkannt (Gewaende fuellt den Wandring): {e.get('wand_weit')}; Erweiterung {e.get('weit_erweiterung')}")
    pruef(fan(g, Ug, Zg) > 0.3, f"Tuer: Faecher bleibt: {fan(g, Ug, Zg):.2f} m2 ueber der Tuer jenseits r 1,0 (Austritt an der Wand)")
    fr = (Ug < -0.95) & (Zg >= 1.4) & (Zg < 1.65)
    pruef(not (g & fr).any(), f"Tuer: Franse zwischen Bruchstein und Sockel weg ({int((g & fr).sum())} Zellen)")
    alt = LG.strahl_beleg; LG.strahl_beleg = lambda ext, *a_, **k_: ext            # alter Weg: jede Erweiterung in Gewaendefarbe zaehlt
    try:
        e2 = LG.loch_messen(bgr, R, zone, [], art="tuer"); g2 = e2.pop("_masken")[3]
    finally: LG.strahl_beleg = alt
    pruef((g2 & fr).sum() * C * C > 0.05, f"ROT-Probe alter Weg (ohne Strahl-Beleg): Franse bleibt ({(g2 & fr).sum() * C * C:.2f} m2)")
    e3 = LG.loch_messen(bgr, R, zone, []); g3 = e3.pop("_masken")[3]
    pruef(fan(g3, Ug, Zg) > 0.3, f"Gegenprobe Fenster (art None, Verhalten wie bisher): Faecher {fan(g3, Ug, Zg):.2f} m2, Erweiterung ungeprueft {e3.get('weit_erweiterung')}")


def teil_c():
    import cv2
    print("C) seite_aus_fotos (Mehrfotokanten)")
    d_ = temp_ordner("test_loch_tuer_"); Wd, Hd, Fp = 400, 560, 520.0
    def farbe(u, z, tuer_u1):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float)
        f[(u >= 0.05) & (u <= tuer_u1 + 0.2) & (z >= 0.3) & (z <= 2.75)] = SAND; f[(u >= 0.3) & (u <= tuer_u1) & (z >= 0.3) & (z <= 2.45)] = TUER; f[z < 0.3] = BODEN
        return f
    def fotos(tuer_u1, rausch=False, tag=""):
        kams = {}; rng = np.random.default_rng(9)
        for i, (cu, cz, ab) in enumerate([(-0.8, 1.5, 4.5), (0.2, 1.6, 5.0), (0.8, 1.4, 4.0), (1.5, 1.7, 5.5), (2.2, 1.5, 4.8), (0.6, 2.0, 6.0)]):
            C = np.array([cu, ab, cz]); zv = np.array([0.7, 0.0, 1.4]) - C; zv /= np.linalg.norm(zv); xv = np.cross(zv, [0, 0, 1.0]); xv /= np.linalg.norm(xv); yv = np.cross(zv, xv)
            Rm = np.stack([xv, yv, zv]); c = dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=(-Rm @ C).tolist(), f_px=Fp, cx=Wd / 2, cy=Hd / 2)
            u, v = np.meshgrid(np.arange(Wd) + 0.5, np.arange(Hd) + 0.5); dw = np.stack([(u - Wd / 2) / Fp, (v - Hd / 2) / Fp, np.ones_like(u)], -1) @ Rm
            s = -C[1] / np.where(np.abs(dw[..., 1]) < 1e-9, -1e-9, dw[..., 1]); X = C + s[..., None] * dw
            img = farbe(X[..., 0], X[..., 2], tuer_u1); img[s <= 0] = 0
            if rausch: img = rng.uniform(0, 255, img.shape)
            img = np.clip(img + rng.normal(0, 4, img.shape), 0, 255).astype(np.uint8); p = os.path.join(d_, f"foto{tag}_{i}.png"); cv2.imwrite(p, img); kams[f"foto{tag}_{i}"] = (c, p)
        return kams
    Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0]); loch = dict(u0=0.3, u1=1.0, z0=0.3, z1=2.45)
    q = LG.seite_aus_fotos(fotos(1.2, tag="a"), Fw, loch, "rechts")
    pruef("wert" in q and abs(q["wert"] - 1.2) <= 0.02 and q["einig"] >= 3, f"Tuer bis 1,20, Wandbild bis 1,00: Seite {q.get('wert')} aus {q.get('einig')}/{q.get('fotos')} Fotos ({q.get('grund')})")
    q2 = LG.seite_aus_fotos(fotos(1.0, tag="b"), Fw, loch, "rechts")
    pruef("wert" in q2 and abs(q2["wert"] - 1.0) <= 0.02, f"Gegenprobe Tuer endet an der Schnittkante: Seite {q2.get('wert')} ({q2.get('grund')})")
    q3 = LG.seite_aus_fotos(fotos(1.2, rausch=True, tag="c"), Fw, loch, "rechts")
    pruef("wert" not in q3, f"Guard Rauschbilder: keine Seite ({q3.get('grund')})")
    # D (25.11.2026, Kette 1122zh f04): Gewaende-Aussenkante an der angeschnittenen Seite (Gewaende Sandstein bis tuer_u1 + 0,2)
    print("D) Gewaende-Aussenkante + Streifen an der angeschnittenen Seite")
    ga = q.get("aussen") or {}
    pruef("wert" in ga and abs(ga["wert"] - 1.4) <= 0.02 and ga["einig"] >= 3, f"Aussenkante Gewaende 1,40: {ga.get('wert')} aus {ga.get('einig')}/{ga.get('fotos')} ({ga.get('grund')})")
    ga2 = q2.get("aussen") or {}
    pruef("wert" in ga2 and abs(ga2["wert"] - 1.2) <= 0.02, f"Gegenprobe Tuer bis 1,00: Aussenkante 1,20: {ga2.get('wert')} ({ga2.get('grund')})")
    def farbe_ohne(u, z, tuer_u1):                                       # Tuer ohne Gewaende rechts (Putz bis an das Loch)
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float); f[(u >= 0.3) & (u <= tuer_u1) & (z >= 0.3) & (z <= 2.45)] = TUER; f[z < 0.3] = BODEN; return f
    alt_f = farbe; farbe = farbe_ohne                                   # fotos() liest farbe aus diesem Rahmen
    q4 = LG.seite_aus_fotos(fotos(1.2, tag="d"), Fw, loch, "rechts"); farbe = alt_f
    pruef("wert" in q4 and "wert" not in (q4.get("aussen") or {}), f"Tuer ohne Gewaende: Seite {q4.get('wert')}, keine Aussenkante ({(q4.get('aussen') or {}).get('grund')})")
    um0 = [[0.05, 0.3], [0.97, 0.3], [0.97, 2.75], [0.05, 2.75]]                        # Gewaende-Umriss endet am Wandbildrand (1,00 - LEER_RAND)
    e = dict(u0=0.3, u1=1.2, z0=0.3, z1=2.45, art="tuer", gewaende=dict(umriss=[list(p) for p in um0], flaeche_m2=0.5))
    pruef(max(p[0] for p in e["gewaende"]["umriss"]) < 1.0, "ROT-Probe alter Stand: Gewaende endet am Wandbildrand (u < 1,00), Loch bis 1,20 ohne Rahmen")
    t = LG.gewaende_seite_ergaenzen(e, "rechts", 1.4, 1.0, art="tuer"); U_ = [p[0] for p in e["gewaende"]["umriss"]]; Z_ = [p[1] for p in e["gewaende"]["umriss"]]
    pruef(t is not None and abs(max(U_) - 1.4) < 0.01 and min(Z_) >= 0.3 - 1e-6 and abs(max(Z_) - 2.75) < 0.01 and abs(min(U_) - 0.05) < 0.01,
          f"Streifen: Umriss u {min(U_):.2f}..{max(U_):.2f} z {min(Z_):.2f}..{max(Z_):.2f} ({t})")
    fl = e["gewaende"]["flaeche_m2"]; soll = (1.4 - 0.05) * (2.75 - 0.3) - 0.9 * 2.15
    pruef(abs(fl - soll) < 0.02, f"Gewaendeflaeche ohne Loch {fl:.3f} m2 (soll {soll:.3f})")
    e3 = dict(u0=0.3, u1=1.2, z0=0.3, z1=2.45, art="tuer", gewaende=dict(umriss=[list(p) for p in um0], flaeche_m2=0.5))
    pruef(LG.gewaende_seite_ergaenzen(e3, "unten", 0.1, 0.3, art="tuer") is None and min(p[1] for p in e3["gewaende"]["umriss"]) >= 0.3,
          "Guard Tuer: kein Gewaendestreifen unter der Schwelle (Seite unten)")
    # E (26.11.2026, Teilbau f04 'schiefes Trapez'): Bauteilzone = Loch + Gewaende, sonst waehlt ecken_im_kasten nur Splitter der Gewaendeplatte
    import befundliste as BL, neben_details as ND
    dz_ = temp_ordner("test_loch_tuer_zone_")
    # Masse wie 1122 f04 (Loch 0,24..1,135 x 0,29..2,45, Gewaende -0,26..1,35 x 0,31..2,88: links und oben ueber das Spiel des Lochkastens hinaus)
    ef = dict(u0=0.24, u1=1.135, z0=0.29, z1=2.45, art="tuer", gewaende=dict(umriss=[[-0.26, 0.31], [1.35, 0.31], [1.35, 2.88], [-0.26, 2.88]]))
    json.dump({"f04": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], fenster=[ef])}, open(os.path.join(dz_, "fenster_auto.json"), "w"))
    zt = [z for z in BL.bauteil_zonen(dz_) if z["fassade"] == "f04"]
    pruef(len(zt) == 1 and abs(zt[0]["u1"] - 1.35) < 0.01 and abs(zt[0]["u0"] + 0.26) < 0.01 and abs(zt[0]["z1"] - 2.88) < 0.01 and abs(zt[0]["z0"] - 0.29) < 0.01,
          f"Zone = Loch + Gewaende: {[(z['u0'], z['u1'], z['z0'], z['z1']) for z in zt]}")
    def platte(b):                                                       # Gewaende-Vorderflaeche als 2 Dreiecke (Diagonale), w = 0,07
        P = lambda u, z: [u, 0.07, z]; T_ = np.array([[P(-0.26, 0.31), P(1.35, 0.31), P(1.35, 2.88)], [P(-0.26, 0.31), P(1.35, 2.88), P(-0.26, 2.88)]], float)
        return ND.auswahl(T_, dict(b, art="fassade", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], w0=-0.3, w1=0.3))
    s_neu = platte(zt[0]) if zt else np.zeros(2, bool); s_alt = platte(dict(u0=0.24, u1=1.135, z0=0.29, z1=2.45))
    pruef(bool(s_neu.all()), f"Gewaendeplatte ganz im Bauteil ({int(s_neu.sum())}/2 Dreiecke)")
    pruef(not s_alt.all(), f"ROT-Probe alter Kasten (nur Loch): Platte nur als Splitter ({int(s_alt.sum())}/2 Dreiecke)")
    e2 = dict(u0=0.3, u1=1.2, z0=0.3, z1=2.45, art="tuer")
    pruef(LG.gewaende_seite_ergaenzen(e2, "rechts", 1.4, 1.0, art="tuer") is None and "gewaende" not in e2, "Guard: ohne gemessenes Gewaende kein Streifen (kein Rahmen erfinden)")


def render_fotos(farbe_vorn, oeffnung, T, posen, tag, d_, Wd=400, Hd=560, Fp=520.0, laibung=(110, 125, 180), blatt=TUER):
    """Synthetische Fotos einer Wand w = 0 (n = +y) mit einer OEFFNUNG (uf0, uf1, z0, z1) und Laibung der Tiefe T: Strahl trifft die Ebene in der Oeffnung -> weiter bis
    w = -T: in der Oeffnung Tuerblatt, sonst Laibungsflaeche (Sandstein). farbe_vorn(u, z) = Farben der Vorderebene. -> {nr: (kamera, pfad)}"""
    import cv2
    kams = {}; rng = np.random.default_rng(11); uf0, uf1, z0, z1 = oeffnung
    for i, (cu, cz, ab) in enumerate(posen):
        C = np.array([cu, ab, cz]); zv = np.array([0.6, 0.0, 1.4]) - C; zv /= np.linalg.norm(zv); xv = np.cross(zv, [0, 0, 1.0]); xv /= np.linalg.norm(xv); yv = np.cross(zv, xv)
        Rm = np.stack([xv, yv, zv]); c = dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=(-Rm @ C).tolist(), f_px=Fp, cx=Wd / 2, cy=Hd / 2)
        u, v = np.meshgrid(np.arange(Wd) + 0.5, np.arange(Hd) + 0.5); dw = np.stack([(u - Wd / 2) / Fp, (v - Hd / 2) / Fp, np.ones_like(u)], -1) @ Rm
        dy = np.where(np.abs(dw[..., 1]) < 1e-9, -1e-9, dw[..., 1])
        s0 = -C[1] / dy; X0 = C + s0[..., None] * dw; s1 = (-T - C[1]) / dy; X1 = C + s1[..., None] * dw
        img = farbe_vorn(X0[..., 0], X0[..., 2])
        inn = (X0[..., 0] > uf0) & (X0[..., 0] < uf1) & (X0[..., 2] > z0) & (X0[..., 2] < z1)
        hint = inn & (X1[..., 0] > uf0) & (X1[..., 0] < uf1) & (X1[..., 2] > z0) & (X1[..., 2] < z1)
        img[inn] = laibung; img[hint] = blatt; img[s0 <= 0] = 0
        img = np.clip(img + rng.normal(0, 4, img.shape), 0, 255).astype(np.uint8); p = os.path.join(d_, f"foto{tag}_{i}.png"); cv2.imwrite(p, img); kams[f"foto{tag}_{i}"] = (c, p)
    return kams


def teil_f():
    """F (26.11.2026, Bestand-Tor 1122zj f04: F1 0,727 -> 0,499): Wandbild-Lochkante um die sichtbare Laibung verschoben, Aussenkante = Randmaximum/Profilkante,
    Gewaende-Umriss mit Sockel-Fransen jenseits der gemessenen Aussenkante."""
    print("F) Laibung verschiebt die Wandbild-Kante: Seiten aus Mehrfotokanten, Aussenkante, Kappen")
    d_ = temp_ordner("test_loch_tuer_laibung_"); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
    OE = (0.15, 1.15, 0.3, 2.45); GA = (-0.05, 1.35, 2.8)                      # Oeffnung vorn (Lichte), Gewaende-Aussenkanten links/rechts/oben
    def vorn(u, z):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float)
        f[(u >= GA[0]) & (u <= GA[1]) & (z >= 0.3) & (z <= GA[2])] = SAND; f[z < 0.3] = BODEN
        return f
    posen = [(-0.8, 1.5, 4.5), (0.4, 1.6, 5.0), (1.6, 1.4, 4.0), (2.2, 1.7, 5.5), (2.8, 1.5, 4.8), (3.2, 1.4, 4.2), (2.0, 2.0, 6.0), (-1.4, 1.6, 5.0)]
    kams = render_fotos(vorn, OE, 0.25, posen, "f", d_)
    um_wb = [[-0.26, 0.3], [1.35, 0.3], [1.35, 2.8], [-0.05, 2.8], [-0.05, 0.62], [-0.26, 0.62]]     # Wandbild-Gewaende mit Sockel-Franse links unten (bis -0,26)
    neu = lambda tq="Ebenen-Sweep: Loch gegen den Wandring": dict(u0=0.25, u1=1.15, z0=0.3, z1=2.45, art="tuer", tiefe=0.25, tiefe_quelle=tq,
                                                                  loch=dict(u0=0.25, u1=1.15, z0=0.3, z1=2.45), gewaende=dict(umriss=[list(p) for p in um_wb], flaeche_m2=1.6))
    e = neu(); tx = LG.seiten_messen(e, kams, Fw, {})
    sf = e["loch"].get("seite_fotos") or {}
    pruef(abs(e["u0"] - OE[0]) <= 0.03 and abs(e["loch"]["u0"] - OE[0]) <= 0.03, f"Loch links aus Fotos {e['u0']:.3f} (Lichte {OE[0]}, Wandbild 0,25) {tx[:160]}")
    pruef(abs(e["u1"] - OE[1]) <= 0.03, f"Loch rechts {e['u1']:.3f} (Wandbild stimmt: {(sf.get('rechts') or {}).get('urteil') or (sf.get('rechts') or {}).get('grund')})")
    um = np.asarray(e["gewaende"]["umriss"], float); seite = um[um[:, 1] <= e["z1"]]
    pruef(seite[:, 0].min() >= GA[0] - LG.SEITE_TOL - 0.005, f"Gewaende links gekappt an der Fotokante: u min {seite[:, 0].min():.3f} (Aussenkante {GA[0]}, Franse -0,26 weg)")
    pruef(abs(((sf.get("links") or {}).get("aussen") or {}).get("wert", 9) - GA[0]) <= 0.03, f"Aussenkante links {((sf.get('links') or {}).get('aussen') or {})}")
    # ROT-Proben / Gegenproben
    e0 = neu(); LG.seiten_messen(e0, kams, Fw, {}, laibung_min=9.0, vorderkante=False)
    pruef(abs(e0["u0"] - 0.25) < 1e-9 and min(p[0] for p in e0["gewaende"]["umriss"]) < -0.2, f"ROT-Probe alter Weg (nur angeschnittene Seiten): Loch links bleibt {e0['u0']} (Laibungsband), Franse bleibt")
    e1 = neu("ANNAHME 0.12 m (Sweep im Loch nicht messbar)"); LG.seiten_messen(e1, kams, Fw, {})
    pruef(abs(e1["u0"] - 0.25) < 1e-9, f"Guard: Laibung nicht gemessen (ANNAHME) -> Wandbild-Kante bleibt {e1['u0']}")
    # G: profiliertes Gewaende (Fase 7 cm neben dem Loch, staerker als Sandstein/Putz): Aussenkante = aeusserste deutliche Kante, nicht die staerkste
    print("G) Aussenkante bei profiliertem Gewaende")
    FASE, SAND_H = (90, 90, 90), (140, 150, 175)
    def vorn_p(u, z):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float)
        f[(u >= 0.05) & (u <= 1.4) & (z >= 0.3) & (z <= 2.75)] = SAND_H; f[(u >= 1.2) & (u <= 1.27) & (z >= 0.3) & (z <= 2.45)] = FASE
        f[(u >= 0.3) & (u <= 1.2) & (z >= 0.3) & (z <= 2.45)] = TUER; f[z < 0.3] = BODEN; return f
    kp = render_fotos(vorn_p, (0.3, 1.2, 0.3, 2.45), 0.0, [(-0.8, 1.5, 4.5), (0.2, 1.6, 5.0), (0.8, 1.4, 4.0), (1.5, 1.7, 5.5), (2.2, 1.5, 4.8), (0.6, 2.0, 6.0)], "g", d_)
    loch = dict(u0=0.3, u1=1.0, z0=0.3, z1=2.45)
    q = LG.seite_aus_fotos(kp, Fw, loch, "rechts"); ga = q.get("aussen") or {}
    pruef("wert" in q and abs(q["wert"] - 1.2) <= 0.02 and abs(ga.get("wert", 9) - 1.4) <= 0.02, f"Lochkante {q.get('wert')}, Aussenkante {ga.get('wert')} (soll 1,40, Fase 1,27) {ga.get('grund', '')}")
    LG.AUSSEN_LOKAL = False
    try: q0 = LG.seite_aus_fotos(kp, Fw, loch, "rechts")
    finally: LG.AUSSEN_LOKAL = True
    g0 = q0.get("aussen") or {}
    pruef(abs(g0.get("wert", 1.4) - 1.4) > 0.03, f"ROT-Probe alter Weg (staerkste Kante): Aussenkante {g0.get('wert')} {g0.get('grund', '')} statt 1,40")


def sweep_npz(loecher, u0=-2.0, u1=3.0, z0=0.0, z1=4.0, c=0.04, wand=0.0, tiefe=0.30):
    """Synthetischer Ebenen-Sweep (tiefe_<fid>.npz): Wand w = wand, in jeder Oeffnung (uf0, uf1, z0, z1) w = wand - tiefe, alles gut."""
    W_, H_ = int(round((u1 - u0) / c)), int(round((z1 - z0) / c)); w = np.full((H_, W_), wand, float)
    uu = u0 + (np.arange(W_) + 0.5) * c; zz = z1 - (np.arange(H_) + 0.5) * c
    for a0, a1, b0, b1 in loecher: w[np.ix_((zz > b0) & (zz < b1), (uu > a0) & (uu < a1))] = wand - tiefe
    return dict(w=w, gut=np.ones_like(w, bool), u0=u0, z1=z1, zelle=c)


def teil_h():
    """H (29.11.2026, Dreiervergleich 1129a, Rundbogenfenster Sued f01: Kette 0,56 / V3 0,82): Loch aus der dunklen Komponente liegt INNEN (Farbschwelle), Laibung
    nicht gemessen (Sweep 0,05 < LAIBUNG_SEITE_MIN) -> seiten_messen nimmt links/rechts als Vorderkante aus den Fotos, die die Laibung der Seite NICHT sehen.
    Oeffnung vorn 0,20..1,00 (Lichte), Laibung 0,30 tief, Gitter dunkel; Eintrag 0,25..0,95 (5 cm innen je Seite)."""
    print("H) Vorderkante ohne gemessene Laibung (Farbschwellen-Loch liegt innen)")
    d_ = temp_ordner("test_loch_vorderkante_"); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
    OE = (0.20, 1.00, 1.0, 2.4)
    def vorn(u, z):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float)
        f[(u >= -0.15) & (u <= 1.35) & (z >= 0.8) & (z <= 2.7)] = SAND; return f
    posen = [(-1.0, 1.5, 4.5), (-0.6, 1.6, 5.0), (-0.2, 1.4, 4.0), (0.1, 1.7, 5.5), (0.6, 1.5, 5.0), (1.3, 1.5, 4.8), (1.7, 1.4, 4.2), (2.1, 2.0, 6.0), (2.5, 1.6, 5.0)]
    kams = render_fotos(vorn, OE, 0.30, posen, "h", d_, blatt=(20, 20, 24))
    neu = lambda u0=0.25, u1=0.95, tq="Ebenen-Sweep: Loch gegen den Wandring", t=0.05: dict(u0=u0, u1=u1, z0=1.05, z1=2.35, tiefe=t, tiefe_quelle=tq, loch=dict(u0=u0, u1=u1, z0=1.05, z1=2.35))
    NZ = sweep_npz([OE])                                                  # 29.11.2026 TIEFENBELEG: Sweep zeigt die Oeffnung hinter der Wand
    e = neu(); tx = LG.seiten_messen(e, kams, Fw, {}, npz=NZ)
    pruef(abs(e["u0"] - OE[0]) <= 0.02 and abs(e["loch"]["u0"] - OE[0]) <= 0.02, f"links Vorderkante {e['u0']:.3f} (Lichte {OE[0]}, Farbschwelle 0,25) {tx[:140]}")
    pruef(abs(e["u1"] - OE[1]) <= 0.02, f"rechts Vorderkante {e['u1']:.3f} (Lichte {OE[1]}, Farbschwelle 0,95)")
    pruef(abs(e["z1"] - 2.35) < 1e-9, f"oben bleibt {e['z1']} (kein Foto ueber dem Sturz sieht die Vorderkante ohne Laibung)")
    pruef(abs(float(e.get("tiefe") or 0) - 0.30) <= 0.04 and "Fotokanten" in str(e.get("tiefe_quelle")),
          f"Laibung aus Fotokanten {e.get('tiefe')} (echt 0,30, Sweep 0,05): {str(e.get('tiefe_quelle'))[:120]}")
    LG.LAIBUNG_AUS_FOTOS = False
    try: eL = neu(); LG.seiten_messen(eL, kams, Fw, {}, npz=NZ)
    finally: LG.LAIBUNG_AUS_FOTOS = True
    pruef(abs(float(eL["tiefe"]) - 0.05) < 1e-9, f"ROT-Probe alter Weg: Laibung bleibt Sweep {eL['tiefe']} (fast buendig gebaut)")
    kf = render_fotos(vorn, OE, 0.0, posen, "hf", d_, blatt=(20, 20, 24))     # Gegenprobe: buendiges (gemaltes) Fenster ohne Laibung -> keine erfundene Tiefe
    eF = neu(); LG.seiten_messen(eF, kf, Fw, {}, npz=NZ)
    pruef(abs(float(eF["tiefe"]) - 0.05) < 1e-9, f"Guard: ohne Laibung kein Fotomass, Tiefe bleibt {eF['tiefe']} ({[((eF['loch'].get('seite_fotos') or {}).get(x) or {}).get('laibung', {}).get('grund', '')[:50] for x in ('links', 'rechts')]})")
    sf = e["loch"].get("seite_fotos") or {}
    pruef(all("Vorderkante" in str((sf.get(s) or {}).get("anlass", "")) for s in ("links", "rechts")) and min(p[0] for p in (e.get("gewaende") or {}).get("umriss", [[0, 0]])) == 0,
          "Anlass 'Vorderkante' im Bericht, kein Gewaende-Umbau")
    e0 = neu(); LG.seiten_messen(e0, kams, Fw, {}, vorderkante=False)
    pruef(abs(e0["u0"] - 0.25) < 1e-9 and abs(e0["u1"] - 0.95) < 1e-9, f"ROT-Probe alter Weg (nur mit gemessener Laibung): Loch bleibt {e0['u0']}..{e0['u1']} (5 cm innen)")
    e1 = neu(tq="ANNAHME 0.12 m (Sweep im Loch nicht messbar)", t=0.12); LG.seiten_messen(e1, kams, Fw, {}, npz=NZ)
    pruef(abs(e1["u0"] - OE[0]) <= 0.02 and abs(e1["u1"] - OE[1]) <= 0.02, f"Laibung ANNAHME: Vorderkante ebenso {e1['u0']:.3f}..{e1['u1']:.3f} (tiefenfrei)")
    e2 = neu(u0=0.20, u1=1.00); LG.seiten_messen(e2, kams, Fw, {}, npz=NZ)
    pruef(e2["u0"] == 0.20 and e2["u1"] == 1.00 and ((e2["loch"].get("seite_fotos") or {}).get("links") or {}).get("urteil") == "Wandbild-Kante bestaetigt",
          f"Gegenprobe: Loch schon an der Lichte -> bestaetigt, unveraendert ({e2['u0']}..{e2['u1']})")
    k3 = {k: v for k, v in kams.items() if k in ("fotoh_0", "fotoh_1", "fotoh_7", "fotoh_8")}
    e3 = neu(); LG.seiten_messen(e3, k3, Fw, {}, npz=NZ)
    pruef(abs(e3["u0"] - 0.25) < 1e-9 and abs(e3["u1"] - 0.95) < 1e-9, f"Guard: je Seite nur 2 Fotos ohne Laibung (< {LG.SEITE_MIN_FOTOS}) -> Wandbild-Kante bleibt ({e3['u0']}..{e3['u1']})")


def teil_i():
    """I (29.11.2026, Abnahme Fenster Runde 2, Teilbau 085535 Schlitz f03): Vorderkante rechts sprang vom Schlitz (1,01) auf die Kante Sandsteinquader -> Putz
    (1,35) = FARBKANTE, Loch 0,46 statt 0,12 m breit (L-Arm). Regel TIEFENBELEG: Vergroesserung nur, wenn der Sweep den Streifen HINTER der Wand zeigt."""
    print("I) Lochkante aus Farb-/Fugenkante statt aus Tiefe (Malkante)")
    d_ = temp_ordner("test_loch_malkante_"); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
    OE = (0.89, 1.01, 1.0, 2.0); QUADER = (45, 50, 85)                       # Schlitz (Lichte), dunkler Sandsteinquader rechts bis 1,35, dann heller Putz
    def vorn(u, z):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float)
        f[(u >= 0.55) & (u <= 1.35) & (z >= 0.8) & (z <= 2.2)] = QUADER; return f
    posen = [(-1.0, 1.5, 4.5), (-0.6, 1.6, 5.0), (-0.2, 1.4, 4.0), (0.4, 1.7, 5.5), (0.9, 1.5, 5.0), (1.5, 1.5, 4.8), (1.9, 1.4, 4.2), (2.3, 2.0, 6.0), (2.7, 1.6, 5.0)]
    kams = render_fotos(vorn, OE, 0.30, posen, "i", d_, blatt=(20, 20, 24))
    neu = lambda: dict(u0=OE[0], u1=OE[1], z0=1.05, z1=1.95, tiefe=0.12, tiefe_quelle="ANNAHME 0.12 m (Sweep im Loch nicht messbar)", loch=dict(u0=OE[0], u1=OE[1], z0=1.05, z1=1.95))
    LG.TIEFENBELEG = False
    try: e0 = neu(); LG.seiten_messen(e0, kams, Fw, {}, npz=sweep_npz([OE]))
    finally: LG.TIEFENBELEG = True
    pruef(e0["u1"] > 1.2, f"ROT-Probe alter Weg (Farbkante reicht): Schlitz rechts {e0['u1']:.3f} statt {OE[1]} (Loch auf die Quaderkante verbreitert)")
    e = neu(); tx = LG.seiten_messen(e, kams, Fw, {}, npz=sweep_npz([OE]))
    sr = (e["loch"].get("seite_fotos") or {}).get("rechts") or {}
    pruef(abs(e["u1"] - OE[1]) < 1e-9 and (sr.get("tiefenbeleg") or {}).get("art") == "malkante", f"Schlitz rechts bleibt {e['u1']} (Streifen in der Wandebene = MALKANTE: {sr.get('urteil')})")
    e2 = neu(); LG.seiten_messen(e2, kams, Fw, {})
    pruef(abs(e2["u1"] - OE[1]) < 1e-9, f"Guard ohne Sweep: Tiefe nicht belegt -> Wandbild-Kante bleibt {e2['u1']}")
    # Gegenprobe: echtes Loch bis 1,35 (Sweep zeigt den Streifen hinten) -> Vergroesserung gilt
    tb = LG.streifen_tiefe(sweep_npz([(0.89, 1.35, 1.0, 2.0)]), e["loch"], "rechts", 1.35)
    pruef(tb["gilt"] and tb["art"] == "loch", f"Gegenprobe: Streifen 0,30 hinter der Wand -> Loch belegt ({tb['grund']})")


def teil_j():
    """J (29.11.2026 Runde 4, f01 Sued: Laibung so dunkel wie das Loch, Weg 1 ohne Mass): Laibungstiefe aus der LAIBUNGSBREITE im Schraegfoto
    (laibung_aus_schraegfotos, Gradientenbetrag, Sichtbarkeit je Kamera). Nische 0,30 m, Laibung hell, Loch dunkel; Gegenprobe buendig -> kein Mass."""
    print("J) Laibungstiefe aus der Laibungsbreite im Schraegfoto")
    d_ = temp_ordner("test_loch_schraeg_"); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0]); OE = (0.20, 1.00, 1.0, 2.4); L = dict(u0=0.2, u1=1.0, z0=1.0, z1=2.4)
    def vorn(u, z):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float); f[(u >= -0.15) & (u <= 1.35) & (z >= 0.8) & (z <= 2.7)] = SAND; return f
    posen = [(-1.0, 1.5, 4.5), (-0.6, 1.6, 5.0), (-0.2, 1.4, 4.0), (0.1, 1.7, 5.5), (1.3, 1.5, 4.8), (1.7, 1.4, 4.2), (2.1, 2.0, 6.0), (2.5, 1.6, 5.0), (0.6, 0.2, 4.0), (0.3, 0.0, 3.5)]
    k = render_fotos(vorn, OE, 0.30, posen, "j", d_, laibung=(200, 220, 235), blatt=(20, 20, 24))
    for s_, v_ in (("links", 0.2), ("rechts", 1.0), ("oben", 2.4)):
        r = LG.laibung_aus_schraegfotos(k, Fw, L, s_, v_)
        pruef(abs(r.get("tiefe", 9) - 0.30) <= 0.03, f"{s_}: Tiefe {r.get('tiefe')} aus {r.get('einig')}/{r.get('fotos')} Fotos (echt 0,30) {r.get('grund', '')}")
    kb = render_fotos(vorn, OE, 0.0, posen, "jb", d_, laibung=(200, 220, 235), blatt=(20, 20, 24))
    rb = [LG.laibung_aus_schraegfotos(kb, Fw, L, s_, v_) for s_, v_ in (("links", 0.2), ("rechts", 1.0), ("oben", 2.4))]
    pruef(all("tiefe" not in r for r in rb), f"Gegenprobe buendiges Fenster: kein Mass ({[r.get('grund', '')[:40] for r in rb]})")
    k2 = {n_: v for n_, v in k.items() if n_ in ("fotoj_0", "fotoj_1")}
    pruef("tiefe" not in LG.laibung_aus_schraegfotos(k2, Fw, L, "links", 0.2), "Guard: < 3 Schraegfotos -> kein Mass")


def teil_k():
    """K (29.11.2026 Runde 5, Quaderteilung als Malkanten): Fugen im Wandbild gelten nur mit Mehrfoto-Beleg auf der Wandebene (>= 3 Fotos, >= 2/3);
    eine Linie NUR im Wandbild (nicht in den Fotos) faellt weg; zwei Fugen 7 cm auseinander (< 2 Rillenbreiten) -> eine, Vermerk."""
    print("K) Quaderfugen als Malkanten mit Mehrfoto-Beleg")
    d_ = temp_ordner("test_loch_fugen_"); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0]); OE = (0.45, 0.75, 1.0, 2.2); FUGE = (40, 40, 40)
    def vorn(u, z, fake=False):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float); g = (u >= -0.15) & (u <= 1.35) & (z >= 0.8) & (z <= 2.7); f[g] = SAND
        f[g & (np.abs(z - 1.6) <= 0.01) & (u <= 0.45)] = FUGE                                   # Lagerfuge links
        f[g & (np.abs(u - 0.15) <= 0.01) & (z <= 1.6)] = FUGE                                   # Stossfuge links unten
        f[g & ((np.abs(z - 1.30) <= 0.01) | (np.abs(z - 1.37) <= 0.01)) & (u >= 0.75)] = FUGE   # zwei Fugen 7 cm auseinander rechts (< 2 x Rille 0,05)
        if fake: f[g & (np.abs(z - 2.0) <= 0.01) & (u >= 0.75)] = FUGE                         # nur im Wandbild
        return f
    posen = [(-0.4, 1.5, 4.5), (0.2, 1.6, 5.0), (0.6, 1.4, 4.0), (1.0, 1.7, 5.5), (1.5, 1.5, 4.8), (0.6, 2.0, 6.0)]
    kams = render_fotos(vorn, OE, 0.30, posen, "k", d_, blatt=(20, 20, 24))
    c = 0.01; R = LG.Raster(-0.5, 3.0, c, 300, 250); jj, ii = np.meshgrid(np.arange(250), np.arange(300))
    bgr = vorn(R.u0 + (jj + 0.5) * c, R.z1 - (ii + 0.5) * c, fake=True).astype(np.uint8)
    um = [[-0.15, 0.8], [1.35, 0.8], [1.35, 2.7], [-0.15, 2.7]]
    e = dict(u0=OE[0], u1=OE[1], z0=OE[2], z1=OE[3], loch=dict(u0=OE[0], u1=OE[1], z0=OE[2], z1=OE[3]), gewaende=dict(umriss=um))
    tx = LG.fugen_messen(e, bgr, R, kams, Fw, {}, rille=0.05)
    mk = e["gewaende"].get("malkanten") or []
    lage = lambda m: (m["p0"][1] if abs(m["p1"][0] - m["p0"][0]) > abs(m["p1"][1] - m["p0"][1]) else m["p0"][0], abs(m["p1"][0] - m["p0"][0]) > abs(m["p1"][1] - m["p0"][1]))
    L_ = [lage(m) for m in mk]
    pruef(any(w and abs(x - 1.6) <= 0.03 for x, w in L_) and any((not w) and abs(x - 0.15) <= 0.03 for x, w in L_), f"Lagerfuge 1,60 + Stossfuge 0,15 belegt: {L_} {tx[:120]}")
    pruef(not any(w and abs(x - 2.0) <= 0.03 for x, w in L_), "Linie nur im Wandbild (z 2,0) ohne Mehrfoto-Beleg -> keine Malkante")
    pruef(sum(1 for x, w in L_ if w and 1.27 <= x <= 1.40) == 1 and " 0 ausgeduennt" not in e["gewaende"].get("malkanten_vermerk", ""), f"zwei Fugen 7 cm auseinander (< 2 Rillen) -> eine (Vermerk: {e['gewaende'].get('malkanten_vermerk')})")
    pruef(all(m["art"] == "malkante" and m["fotos"] >= LG.SEITE_MIN_FOTOS for m in mk), "jede Malkante mit Fotobeleg (>= 3 Fotos)")
    import bauteile as BT
    W = BT.Wand(np.array([0.0, 0.0]), np.array([1.0, 0.0]), aussen=np.array([0.0, 1.0])); fm = BT.fugen_malkanten(W, mk, 0.07)
    pruef(fm is not None and fm.volume() > 0, "bauteile.fugen_malkanten baut je Fuge eine Rille")


def teil_l():
    """L (29.11.2026 Runde 6, Quaderfugen je Einzelfoto): 5 Fotos mit je 1-2 px Lagefehler (Kamerazentrum versetzt, wie die gemessene Reprojektionsstreuung an f01),
    duenne Fugen (1 cm) auf strukturiertem Sandstein -> fugen_aus_fotos findet Lagerfugen 1,30 / 1,75 und die Stossfuge 0,15 (je >= 3 Fotos, >= 2/3).
    ROT-Probe: das Wandbild-Mittel derselben 5 Fotos (mit ihren Lagefehlern) ueber fugen_messen findet sie nicht. Guard: Stoermaske ueber dem Fugenbereich in
    3 Fotos -> diese zaehlen weder als Beleg noch im Nenner (maskiert = 3)."""
    import cv2, flaeche_ortho as FO
    print("L) Quaderfugen je Einzelfoto (Lagefehler 1-2 px)")
    d_ = temp_ordner("test_loch_fugen_l_"); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0]); OE = (0.45, 0.75, 1.0, 2.2); FUGE = (60, 66, 95)
    def tex(u, z): return 22.0 * np.sin(u * 37.0 + 3.0 * np.sin(z * 23.0)) * np.cos(z * 29.0 + 2.0 * np.sin(u * 19.0))     # Steinstruktur, staerker als die Fuge im Mittel
    def vorn(u, z):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float); g = (u >= -0.15) & (u <= 1.35) & (z >= 0.8) & (z <= 2.7)
        f[g] = np.array(SAND, float) + tex(u, z)[g][:, None]
        j = g & (((np.abs(z - 1.30) <= 0.005) | (np.abs(z - 1.75) <= 0.005)) & ((u <= 0.45) | (u >= 0.75)) | ((np.abs(u - 0.15) <= 0.005) & (z <= 1.30)))
        f[j] = FUGE; return f
    posen = [(-0.4, 1.5, 4.5), (0.2, 1.6, 5.0), (0.6, 1.4, 4.0), (1.0, 1.7, 5.5), (1.5, 1.5, 4.8)]
    kams = render_fotos(vorn, OE, 0.30, posen, "l", d_, Wd=600, Hd=840, Fp=780.0, blatt=(20, 20, 24))
    fehler = [(0.0, +1.5), (+1.2, -1.0), (-1.5, +2.0), (+1.0, -2.0), (-2.0, -1.2)]       # Lagefehler je Foto in px (u, z)
    for (nr, (c, pf)), (fu, fz) in zip(sorted(kams.items()), fehler):
        Rm = cv2.Rodrigues(np.array(c["rvec"]))[0]; C = -Rm.T @ np.array(c["t"]); ab = float(np.linalg.norm(C - np.array([0.6, 0.0, 1.5])))
        C2 = C + np.array([fu, 0.0, fz]) * ab / c["f_px"]; c["t"] = (-Rm @ C2).tolist()
    um = [[-0.15, 0.8], [1.35, 0.8], [1.35, 2.7], [-0.15, 2.7]]
    e = dict(u0=OE[0], u1=OE[1], z0=OE[2], z1=OE[3], loch=dict(u0=OE[0], u1=OE[1], z0=OE[2], z1=OE[3]), gewaende=dict(umriss=[list(p) for p in um]))
    tx = LG.fugen_aus_fotos(e, kams, Fw, {}, rille=0.05); mk = e["gewaende"]["malkanten"]
    wq = lambda m: abs(m["p1"][0] - m["p0"][0]) > abs(m["p1"][1] - m["p0"][1])
    L_ = [(m["p0"][1] if wq(m) else m["p0"][0], wq(m)) for m in mk]
    hat = lambda x0, w: any(w_ == w and abs(x - x0) <= 0.03 for x, w_ in L_)
    pruef(hat(1.30, True) and hat(1.75, True) and hat(0.15, False), f"je Einzelfoto: Lagerfugen 1,30 + 1,75 und Stossfuge 0,15 gefunden: {L_}{tx[:80]}")
    pruef(all(m["fotos"] >= LG.SEITE_MIN_FOTOS and m["fotos"] >= LG.LAIBUNG_EINIG_ANTEIL * m["geprueft"] - 1e-9 for m in mk), "jede Fuge >= 3 Fotos und >= 2/3 der freien")
    # ROT-Probe: Wandbild-Mittel der 5 Fotos (1 cm Zelle) mit denselben Lagefehlern -> alter Weg fugen_messen
    c_ = 0.01; R = LG.Raster(-0.5, 3.0, c_, 300, 250); jj, ii = np.meshgrid(np.arange(250), np.arange(300)); uu = R.u0 + (jj + 0.5) * c_; zz = R.z1 - (ii + 0.5) * c_
    X = np.c_[uu.ravel(), np.zeros(uu.size), zz.ravel()]; summe = np.zeros(uu.shape + (3,)); nn = 0
    for nr, (c, pf) in kams.items():
        px = FO.projektion(X, c)[0]; im = cv2.imread(pf)
        summe += cv2.remap(im, px[:, 0].reshape(uu.shape).astype(np.float32), px[:, 1].reshape(uu.shape).astype(np.float32), cv2.INTER_LINEAR).astype(float); nn += 1
    bgr = (summe / nn).astype(np.uint8)
    e2 = dict(u0=OE[0], u1=OE[1], z0=OE[2], z1=OE[3], loch=dict(u0=OE[0], u1=OE[1], z0=OE[2], z1=OE[3]), gewaende=dict(umriss=[list(p) for p in um]))
    LG.fugen_messen(e2, bgr, R, kams, Fw, {}, rille=0.05); mk2 = e2["gewaende"].get("malkanten") or []
    L2 = [(m["p0"][1] if wq(m) else m["p0"][0], wq(m)) for m in mk2]
    alle2 = all(any(w_ == w and abs(x - x0) <= 0.03 for x, w_ in L2) for x0, w in ((1.30, True), (1.75, True), (0.15, False)))
    pruef(not alle2, f"ROT-Probe Wandbild-Mittel allein (fugen_messen) findet die Fugen nicht vollstaendig: {L2}")
    # Guard: Stoermaske ueber dem ganzen Bild in 3 Fotos -> maskiert, nicht im Nenner
    namen = sorted(kams)[:3]; e3 = dict(e2); e3["gewaende"] = dict(umriss=[list(p) for p in um])
    LG.fugen_aus_fotos(e3, kams, Fw, {}, rille=0.05, stoer=lambda nr, W_, H_: np.ones((H_, W_), bool) if nr in namen else None)
    v3 = e3["gewaende"]["malkanten_vermerk"]
    pruef("'maskiert': 3" in v3 and not e3["gewaende"]["malkanten"], f"3 von 5 Fotos maskiert -> nur 2 frei, keine Fuge (< 3 Fotos): {v3[-160:]}")
    # Guard Umrisskante: Fotokante 3 cm neben einer parallelen Umrisskante = Stein-Putz-Rand, keine Fuge; an einer Stufe bleibt nur das Stueck zwischen zwei Steinen
    k_ = [((1.0, 0.8), (1.0, 2.0)), ((0.6, 1.5), (1.4, 1.5))]
    pruef(LG._ohne_randkanten(k_, 1.03, False, (0.9, 1.9), 0.14) is None and LG._ohne_randkanten(k_, 1.52, True, (0.2, 1.4), 0.14) == (0.2, 0.6),
          "Fotokante an der Umrisskante verworfen, Lagerfuge an der Stufe auf den Steinteil gekuerzt")


def teil_m():
    """M (29.11.2026 Runde 7, Keilsteinfugen): Rundbogen (Kaempfer 1,70, Scheitel 2,00, Mittelpunkt 0,60/1,70) mit 5 radialen Fugen (-60/-30/0/30/60 Grad) im
    Faecher, 5 Fotos mit 1 px Lagefehler -> fugen_aus_fotos findet 5 Strahlen durch den Bogenmittelpunkt (je >= 3 Fotos, >= 2/3). ROT-Probe alter Weg
    (FUGEN_RADIAL = False, Sturzband waagrecht/senkrecht) findet hoechstens 1. Guard: ueberbelichtete Fotos zaehlen nicht; schraege Rille wird gebaut."""
    import cv2
    print("M) Keilsteinfugen radial im Bogenfaecher")
    d_ = temp_ordner("test_loch_fugen_m_"); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0]); cu, cz, R = 0.6, 1.7, 0.3; WINK = (-60, -30, 0, 30, 60)
    def tex(u, z): return 22.0 * np.sin(u * 37.0 + 3.0 * np.sin(z * 23.0)) * np.cos(z * 29.0 + 2.0 * np.sin(u * 19.0))
    def vorn(u, z):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float); g = (u >= -0.1) & (u <= 1.3) & (z >= 0.8) & (z <= 2.6)
        f[g] = np.array(SAND, float) + tex(u, z)[g][:, None]
        rr = np.hypot(u - cu, z - cz); ww = np.degrees(np.arctan2(u - cu, z - cz))
        for w0 in WINK: f[g & (rr > R) & (rr < 0.95) & (np.abs(np.radians(ww - w0)) * rr <= 0.006)] = (60, 66, 95)
        f[(rr <= R) & (z >= cz)] = (20, 20, 24); return f
    posen = [(-0.4, 1.8, 4.5), (0.2, 1.9, 5.0), (0.6, 1.7, 4.0), (1.0, 2.0, 5.5), (1.5, 1.8, 4.8)]
    kams = render_fotos(vorn, (0.3, 0.9, 1.0, 1.7), 0.30, posen, "m", d_, Wd=600, Hd=840, Fp=780.0, blatt=(20, 20, 24))
    for (nr, (c, pf)), (fu, fz) in zip(sorted(kams.items()), [(1.0, 0.0), (0.0, -1.0), (-1.0, 0.5), (0.5, 1.0), (-0.5, -1.0)]):
        Rm = cv2.Rodrigues(np.array(c["rvec"]))[0]; C = -Rm.T @ np.array(c["t"]); ab = float(np.linalg.norm(C - np.array([0.6, 0.0, 1.8])))
        c["t"] = (-Rm @ (C + np.array([fu, 0.0, fz]) * ab / c["f_px"])).tolist()
    bg = dict(form="rund", kaempfer=1.7, scheitel=2.0); um = [[-0.1, 0.8], [1.3, 0.8], [1.3, 2.6], [-0.1, 2.6]]
    neu = lambda: dict(u0=0.3, u1=0.9, z0=1.0, z1=2.0, bogen=dict(bg), loch=dict(u0=0.3, u1=0.9, z0=1.0, z1=2.0, bogen=dict(bg)), gewaende=dict(umriss=[list(p) for p in um]))
    e = neu(); LG.fugen_aus_fotos(e, kams, Fw, {}, rille=0.05)
    rad = [m for m in e["gewaende"]["malkanten"] if abs(m["p1"][0] - m["p0"][0]) > 1e-3 or m["p0"][1] > cz + R]
    wk = sorted(round(math.degrees(math.atan2(m["p1"][0] - cu, m["p1"][1] - cz))) for m in rad)
    durch = all(abs(math.atan2(m["p0"][0] - cu, m["p0"][1] - cz) - math.atan2(m["p1"][0] - cu, m["p1"][1] - cz)) < 0.02 for m in rad)
    pruef(len(wk) == 5 and all(abs(a - b) <= 4 for a, b in zip(wk, WINK)) and durch, f"5 Keilsteinfugen als Strahlen durch den Mittelpunkt: {wk} Grad, {e['gewaende']['malkanten_vermerk'][-200:]}")
    pruef(all(m["fotos"] >= LG.SEITE_MIN_FOTOS and m["fotos"] >= LG.LAIBUNG_EINIG_ANTEIL * m["geprueft"] - 1e-9 for m in rad), "jede Keilsteinfuge >= 3 Fotos und >= 2/3")
    LG.FUGEN_RADIAL = False; e2 = neu(); LG.fugen_aus_fotos(e2, kams, Fw, {}, rille=0.05); LG.FUGEN_RADIAL = True
    alt = [m for m in e2["gewaende"]["malkanten"] if min(m["p0"][1], m["p1"][1]) > cz]
    pruef(len(alt) <= 1, f"ROT-Probe alter Weg (Sturzband waagrecht/senkrecht) findet hoechstens 1 der 5: {[(m['p0'], m['p1']) for m in alt]}")
    hellbild = {}
    for nr, (c, pf) in list(kams.items())[:3]: hellbild[pf] = np.full_like(cv2.imread(pf, cv2.IMREAD_GRAYSCALE), 255)
    e3 = neu(); LG.fugen_aus_fotos(e3, kams, Fw, hellbild, rille=0.05)
    pruef("'ueberbelichtet': 3" in e3["gewaende"]["malkanten_vermerk"] and not e3["gewaende"]["malkanten"], "3 ueberbelichtete Fotos zaehlen weder als Beleg noch im Nenner -> keine Fuge")
    import bauteile as BT
    W = BT.Wand(np.array([0.0, 0.0]), np.array([1.0, 0.0]), aussen=np.array([0.0, 1.0])); fm = BT.fugen_malkanten(W, rad[:1] if rad else [], 0.05)
    L_ = math.hypot(rad[0]["p1"][0] - rad[0]["p0"][0], rad[0]["p1"][1] - rad[0]["p0"][1]) if rad else 0
    pruef(fm is not None and 0.7 * L_ * 0.05 * 0.10 < fm.volume() < 1.3 * L_ * 0.05 * 0.10, "schraege Rille (Keilsteinfuge) gebaut, Volumen ~ Laenge x Rille x (Rille + 5 cm)")


def teil_n():
    """N (29.11.2026 Runde 9, Steinteilung aus guten Fotos): Umriss-Stufen (Ohrensteine) als Fugen-Kandidaten, Bestaetigung durch die Mehrheit der GUTEN Fotos.
    Echte Spitzen wie unteres f03 links (diag_fugen.json: 15 nahe Fotos, Fuge 11,45-11,53 in 9-11 Fotos, Lagefehler +-2,5 cm): die strenge freie Suche (Verkettung
    1 px, >= 2/3) findet sie nicht (ROT-Probe), die Stufe 11,51 des Umrisses wird mit > Haelfte der guten Fotos bestaetigt. Guards: Kandidat mit 5/15 Fotos
    verworfen; Kandidat naeher als 2 Rillen an einer schon belegten Fuge entfaellt; Stufe ueber dem Loch (nicht neben dem Loch) ist kein Kandidat.
    Lochseite: 4 von 7 Fotos einig = Minderheit unter 2/3 -> SEITE_EINIG_ANTEIL verwirft (Tuer f04 rechts 1,14 im Teilbau r7/r8)."""
    print("N) Steinteilung: Umriss-Stufen + Mehrheit guter Fotos")
    rng = np.random.default_rng(7); fotos = [f"g{i:02d}" for i in range(15)]
    sp = [(11.49 + float(rng.normal(0, 0.008)), nr) for nr in fotos[:9]]                   # Fuge in 9 von 15 nahen Fotos
    sp += [(float(x), nr) for nr in fotos for x in rng.uniform(11.15, 11.85, 1)]            # Textur-/Rauschspitzen, je Foto 1
    sp += [(11.70 + float(rng.normal(0, 0.005)), nr) for nr in fotos[:5]]                  # schwache Linie nur in 5 von 15
    um = [[0.445, 12.241], [0.445, 11.981], [0.335, 11.811], [0.335, 11.521], [0.405, 11.501], [0.395, 11.031], [0.445, 11.011], [0.455, 10.831], [1.445, 10.811],
          [1.355, 11.311], [1.375, 11.541], [1.485, 11.561], [1.485, 12.231]]
    L = dict(u0=0.89, u1=1.01, z0=11.056, z1=11.956)
    stl = LG.umriss_stufen(um, L, "links", L["z0"] + 0.07, L["z1"] - 0.07); str_ = LG.umriss_stufen(um, L, "rechts", L["z0"] + 0.07, L["z1"] - 0.07)
    pruef(len(stl) == 1 and abs(stl[0] - 11.511) < 0.01 and len(str_) == 1 and abs(str_[0] - 11.551) < 0.01, f"Umriss-Stufen links {stl}, rechts {str_} (je eine Stufe neben dem Loch)")
    oben = LG.umriss_stufen(um, L, "links", 11.9, 12.3)
    pruef(oben == [], f"Stufe/Kante ueber dem Loch ist kein Seiten-Kandidat: {oben}")
    gut = dict(spitzen=sp, n=15, tol=2.5 * 0.0067)
    b_ = LG.stufen_bestaetigen(stl + [11.70], gut, [], 0.14)
    pruef(len(b_) == 1 and abs(b_[0]["lage"] - 11.49) < 0.015 and b_[0]["fotos"] >= 8, f"Stufe 11,51 bestaetigt (Lage Median der Spitzen), 11,70 mit 5/15 verworfen: {b_}")
    pruef(LG.stufen_bestaetigen(stl, gut, [11.45], 0.14) == [], "Kandidat neben schon belegter Fuge entfaellt")
    s_ = sorted(sp); link = LG.FUGE_LINK_PX * 0.0067; gr = []
    for x in s_:
        if gr and x[0] - gr[-1][-1][0] <= link: gr[-1].append(x)
        else: gr.append([x])
    alt = [g for g in gr if len({x[1] for x in g}) >= LG.SEITE_MIN_FOTOS and len({x[1] for x in g}) >= LG.LAIBUNG_EINIG_ANTEIL * 15]
    pruef(not alt, f"ROT-Probe: strenge freie Suche (1 px, >= 2/3) findet die Fuge nicht ({len(alt)} Gruppen)")
    pruef(4 < LG.SEITE_EINIG_ANTEIL * 7 and 8 >= LG.SEITE_EINIG_ANTEIL * 12, "Lochseite: 4/7 einig verworfen, 8/12 gilt (SEITE_EINIG_ANTEIL 2/3)")


def teil_o():
    """O (29.11.2026 Runde 9, f00-Verbund): Oeffnung 0,3..0,9 x 1,0..2,0 in einer Nischenwand (Tiefe 0 fuer die Probe), Eintrag aus dem Wandbild endet 0,25 m zu
    tief (z1 1,75; f00 Stand 24,99 statt 25,24-25,31) -> verbund_messen hebt den Scheitel auf die Fotokante (5 nahe Fotos), Seiten bleiben (VERBUND_SEITEN False).
    ROT-Probe VERBUND_MESSEN-Weg aus (Eintrag unveraendert). Guard: Fotos zu fern (FUGE_GUT_MPP 0,001) -> nichts geaendert."""
    print("O) Verbund Nische + Oeffnung: Scheitel aus guten Fotos")
    d_ = temp_ordner("test_loch_verbund_o_"); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0]); OE = (0.3, 0.9, 1.0, 2.0)
    def vorn(u, z):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float); f[(u >= -0.2) & (u <= 1.4) & (z >= 0.9) & (z <= 2.6)] = SAND; return f
    kams = render_fotos(vorn, OE, 0.5, [(0.3, 1.5, 3.5), (0.6, 1.6, 3.0), (0.9, 1.4, 3.8), (0.5, 1.8, 3.2), (0.7, 1.3, 3.4)], "o", d_, Wd=600, Hd=840, Fp=780.0, blatt=(20, 20, 24))
    neu = lambda: dict(u0=0.3, u1=0.9, z0=1.0, z1=1.75, bogen=dict(form="rund", kaempfer=1.45, scheitel=1.75), nische=dict(u0=-0.2, u1=1.4, z0=0.9, z1=2.6, tiefe=0.0))
    e = neu(); t = LG.verbund_messen(e, kams, Fw, {}); vm = e.get("verbund_mess") or {}
    pruef(abs(e["z1"] - 2.0) <= 0.03 and e["bogen"]["scheitel"] == e["z1"] and abs(e["bogen"]["kaempfer"] - (e["z1"] - 0.3)) < 1e-6,
          f"Scheitel 1,75 -> {e['z1']} (Fotokante 2,00), Bogen nachgezogen {e['bogen']}{t}")
    pruef(e["u0"] == 0.3 and e["u1"] == 0.9, f"Seiten unveraendert (nur Beleg {vm.get('seiten_kanten')})")
    alt = LG.FUGE_GUT_MPP; LG.FUGE_GUT_MPP = 0.001; e2 = neu(); LG.verbund_messen(e2, kams, Fw, {}); LG.FUGE_GUT_MPP = alt
    pruef(e2["z1"] == 1.75, "keine guten Fotos -> Eintrag unveraendert")
    pruef(neu()["z1"] == 1.75, "ROT-Probe: ohne verbund_messen bleibt der Scheitel 0,25 m zu tief")


def teil_p():
    """P (frueher H in integ, 01.12.2026, Bestand-Tor 1201a f04 0,727 -> 0,275; 10 von 12 Laeufen rot): oeffnungen_wandbild setzt flach = Parallaxentiefe < loch_stufe 0,06 m.
    Die Turmtuer mit 0,25-m-Laibung lag mit 0,02/0,04/0,06 m genau an der Schwelle; bei 0,06 'nicht flach' nahm tueren() sie nicht, und keine andere Stufe baut eine
    nicht flache Tuer an einer Aussenwand ohne Innenwand (laube_aus_wandbild nur vor innenwaende) -> Tuer fehlte ganz. Regel: Tuer ohne gebaute Oeffnung und ohne
    Laube-Innenwand auf der Fassade -> loch_gewaende, egal ob flach. ROT-Probe: alte Regel (nur flach) verliert sie; Gegenproben: gebaute Oeffnung / Innenwand."""
    print("P) Tuer mit Laibung knapp ueber der Flach-Schwelle")
    F = lambda tiefe, flach: {"f04": {"oeffnungen": [{"klasse": "tuer", "zone": [-0.16, 0.79, 0.32, 2.78], "tiefe": tiefe, "flach": flach}]}}
    for t_, fl in ((0.02, True), (0.06, False)):
        T = LG.tueren(F(t_, fl), None, {})
        pruef(len(T.get("f04", [])) == 1, f"Tiefe {t_} flach {fl}: Tuer genommen ({len(T.get('f04', []))})")
    T = LG.tueren(F(0.06, False), {"f04": {"oeffnungen": [{"gebaut": True, "kasten": [-0.2, 0.8, 0.3, 2.8]}]}}, {})
    pruef(not T.get("f04"), "Gegenprobe: gebaute Oeffnung an der Stelle -> keine Tuer")
    T = LG.tueren(F(0.06, False), None, {}, innenwand_fassaden={"f04"})
    pruef(not T.get("f04"), "Gegenprobe: Fassade mit Innenwand (Laube baut nicht flache Oeffnungen) -> keine Tuer")
    T = LG.tueren(F(0.06, True), None, {}, innenwand_fassaden={"f04"})
    pruef(len(T.get("f04", [])) == 1, "flache Tuer auf Innenwand-Fassade bleibt (wie bisher)")
    LG.NICHT_FLACHE_TUEREN = False
    try: T0 = LG.tueren(F(0.06, False), None, {})
    finally: LG.NICHT_FLACHE_TUEREN = True
    pruef(not T0.get("f04"), "ROT-Probe alte Regel (nur flach): Tuer an der Schwelle fehlt")


def teil_q():
    """Q (frueher I in integ, 01.12.2026, Teilbau f04 Turmtuer rechts: Einzelkanten 1,07..1,22 liefen mit dem Blickwinkel, 4 von 12 einig): die Wand mit der Tuerkante liegt 0,20 m HINTER
    der Messebene (Rundturm jenseits der Facetten-Sehne). seite_aus_fotos in der Ebene -> uneinig; Tiefen-Sweep der Einzelstrahlen -> Kante 1,20 +-0,02, Tiefe -0,20.
    ROT-Probe: Sweep aus (SEITE_TIEFE_MAX 0) -> 'Fotos uneinig'. Gegenprobe: Wand IN der Ebene -> Tiefe 0 (kein Sweep, wie bisher)."""
    import cv2
    print("Q) Tuerkante hinter der Messebene (Tiefen-Sweep)")
    d_ = temp_ordner("test_loch_tuer_tief_"); Wd, Hd, Fp = 480, 600, 700.0
    def farbe(u, z):
        f = np.zeros(u.shape + (3,)) + np.array(WAND, float); f[(u >= 0.3) & (u <= 1.2) & (z >= 0.3) & (z <= 2.45)] = TUER; f[z < 0.3] = BODEN; return f
    def fotos(wp, tag):
        kams = {}; rng = np.random.default_rng(11)
        for i, (cu, cz, ab) in enumerate([(-1.5, 1.5, 4.0), (-0.5, 1.6, 5.0), (0.8, 1.4, 6.0), (2.0, 1.7, 4.5), (3.0, 1.5, 4.0), (3.6, 2.0, 5.0), (1.2, 1.5, 3.0)]):
            C = np.array([cu, ab, cz]); zv = np.array([0.8, wp, 1.4]) - C; zv /= np.linalg.norm(zv); xv = np.cross(zv, [0, 0, 1.0]); xv /= np.linalg.norm(xv); yv = np.cross(zv, xv)
            Rm = np.stack([xv, yv, zv]); c = dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=(-Rm @ C).tolist(), f_px=Fp, cx=Wd / 2, cy=Hd / 2)
            u, v = np.meshgrid(np.arange(Wd) + 0.5, np.arange(Hd) + 0.5); dw = np.stack([(u - Wd / 2) / Fp, (v - Hd / 2) / Fp, np.ones_like(u)], -1) @ Rm
            s = (wp - C[1]) / np.where(np.abs(dw[..., 1]) < 1e-9, -1e-9, dw[..., 1]); X = C + s[..., None] * dw
            img = farbe(X[..., 0], X[..., 2]); img[s <= 0] = 0
            img = np.clip(img + rng.normal(0, 4, img.shape), 0, 255).astype(np.uint8); p = os.path.join(d_, f"foto{tag}_{i}.png"); cv2.imwrite(p, img); kams[f"foto{tag}_{i}"] = (c, p)
        return kams
    Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0]); loch = dict(u0=0.3, u1=1.0, z0=0.3, z1=2.45)
    k_t = fotos(-0.20, "t")
    q = LG.seite_aus_fotos(k_t, Fw, loch, "rechts")
    pruef("wert" in q and abs(q["wert"] - 1.2) <= 0.02 and abs(q.get("tiefe_kante", 0) + 0.20) <= 0.03, f"Kante 0,20 m hinter der Ebene: Seite {q.get('wert')} Tiefe {q.get('tiefe_kante')} aus {q.get('einig')}/{q.get('fotos')} ({q.get('grund')})")
    alt = LG.SEITE_TIEFE_MAX; LG.SEITE_TIEFE_MAX = 0.0
    try: q0 = LG.seite_aus_fotos(k_t, Fw, loch, "rechts")
    finally: LG.SEITE_TIEFE_MAX = alt
    pruef("wert" not in q0 or abs(q0["wert"] - 1.2) > 0.02, f"ROT-Probe ohne Tiefen-Sweep: {q0.get('wert', q0.get('grund'))}")
    q2 = LG.seite_aus_fotos(fotos(0.0, "e"), Fw, loch, "rechts")
    pruef("wert" in q2 and abs(q2["wert"] - 1.2) <= 0.02 and "tiefe_kante" not in q2, f"Gegenprobe Wand in der Ebene: Seite {q2.get('wert')}, kein Sweep ({q2.get('tiefe_kante')})")


def teil_r():
    """R (17.12.2026, P0-A Teil 3, Tuer f04 Kurzkette 081022/102929 Foto-F1 0,542 gegen Bestand 0,727): (1) die Gewaende-Aussenkante wurde in der Sweep-Tiefe
    der LOCHKANTE gesucht (rechts -0,13, oben +0,29: Laibungsebene gemischt) -> rechts 1,245 (Phantom zwischen Fase 1,19 und Aussenkante 1,35, portal_profil
    trianguliert 1,342 bei w -0,00), oben zweigipflig 2,59/2,72. Aussenkante gehoert auf die Wandflaeche, ausser der Sweep mischte keine Laibung (ganze Wand
    hinter der Sehne, Teil Q). (2) Zweigipflige Aussenkante (zwei Gruppen >= SEITE_MIN_FOTOS) = Fotos uneinig -> Regel AUSSEN_ZWEIGIPFLIG statt dichteste
    Gruppe. Attrappen = echte Einzelwerte aus kurz_20261217_102929 (Lochebene) und dem Nachrechnen auf der Wandflaeche."""
    print("R) Aussenkante: Abtastebene und zweigipflige Gruppen (Tuer f04)")
    pruef(abs(LG.aussen_ebene(0.0, 0.0, -0.13, 0.25)) < 1e-9, f"Sweep mit Laibung (t 0,25): Aussenkante auf der Wand w {LG.aussen_ebene(0.0, 0.0, -0.13, 0.25):+.3f}")
    pruef(abs(LG.aussen_ebene(0.05, 0.0, 0.29, 0.25) - 0.05) < 1e-9, "oben +0,29 mit Laibung: Wand (vs 0,05)")
    pruef(abs(LG.aussen_ebene(0.0, 0.0, -0.20, 0.0) + 0.20) < 1e-9, "Gegenprobe Teil Q (keine Laibung, ganze Wand -0,20): Aussenkante in der Sweep-Tiefe")
    pruef(abs(LG.aussen_ebene(0.0, 0.0, -0.20, None) + 0.20) < 1e-9, "Gegenprobe tiefe None = keine Laibung")
    alt = LG.AUSSEN_IN_LOCHEBENE; LG.AUSSEN_IN_LOCHEBENE = True
    try: w0 = LG.aussen_ebene(0.0, 0.0, -0.13, 0.25)
    finally: LG.AUSSEN_IN_LOCHEBENE = alt
    pruef(abs(w0 + 0.13) < 1e-9, f"ROT-Probe alter Weg: Aussenkante in der Lochkanten-Tiefe w {w0:+.3f}")
    oben_loch = np.array([2.593, 2.593, 2.708, 2.558, 2.718, 2.728, 2.718, 2.723, 2.653])
    rechts_wand = np.array([1.345, 1.18, 1.19, 1.38, 1.35, 1.19, 1.345, 1.35, 1.15])
    einig = np.array([2.783, 2.783, 2.758, 2.783, 2.768, 2.778, 2.768, 2.763, 2.798, 2.773])
    g, gr = LG.zweigipflig_waehlen(oben_loch, 1.0, "innen")
    pruef(g is not None and len(gr) == 2 and abs(float(np.median(g)) - 2.593) < 0.01, f"oben zweigipflig {[(round(float(np.median(x)), 3), len(x)) for x in gr]} -> innen {None if g is None else float(np.median(g))}")
    g, gr = LG.zweigipflig_waehlen(rechts_wand, 1.0, "aussen")
    pruef(g is not None and abs(float(np.median(g)) - 1.35) < 0.01, f"rechts (Fase 1,19 / Aussenkante 1,35) aussen -> {None if g is None else float(np.median(g))}")
    g, gr = LG.zweigipflig_waehlen(rechts_wand, 1.0, "innen")
    pruef(g is not None and abs(float(np.median(g)) - 1.185) < 0.01, f"rechts innen -> {None if g is None else float(np.median(g))}")
    g, gr = LG.zweigipflig_waehlen(-rechts_wand, -1.0, "aussen")
    pruef(g is not None and abs(float(np.median(g)) + 1.35) < 0.01, "links gespiegelt: aussen = kleinster Wert")
    g, gr = LG.zweigipflig_waehlen(einig, 1.0, "innen")
    pruef(g is None and len(gr) == 1, f"Gegenprobe einig (10 Fotos 2,76-2,80): eine Gruppe, keine Sonderregel ({len(gr)})")
    g, gr = LG.zweigipflig_waehlen(oben_loch, 1.0, "dicht")
    pruef(g is None, "ROT-Probe 'dicht' (Stand vorher): keine Gruppenwahl, dichteste Gruppe 2,72 gewinnt")


def main():
    teil_a(); teil_b(); teil_c(); teil_f(); teil_h(); teil_i(); teil_j(); teil_k(); teil_l(); teil_m(); teil_n(); teil_o(); teil_p(); teil_q(); teil_r()
    print(f"test_loch_gewaende_tuer: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
