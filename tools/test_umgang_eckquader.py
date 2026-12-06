#!/usr/bin/env python3
"""test_umgang_eckquader.py - fester synthetischer Test (21.11.2026) fuer
  (1) tools/umgang_aus_fotos.py: Zone unter der Traufe aus Zeilenkanten (dunkler Ruecksprung ueber heller Wand), Pfosten als schmale dunkle Senken
      (breite dunkle Eckflaeche zaehlt nicht), Konsens ueber Fotos (Kabel in einem Foto faellt heraus), Ecken aus Wandfluchten;
  (2) bauteile.umgang_aus_json: baut nur bei gefunden=true, Ruecksprung wirklich im Koerper, Pfosten stehen;
  (3) bauteile.eckquader_aus_relief + fassaden_kette.wandende_ist_ecke: verzahnte Steine am Eckende erkannt, Steinwand ohne Putz und Wandmitte nicht.
  (4) 24.11.2026: Entzerrung auf der GESETZTEN Wandlage (rote Probe LoD2-Ebene: Unterkante um Versatz x tan(Blickhoehe) falsch), wandlage() Fallback 0,
      oberkante_belegt(): Fotokanten-Linie auf der gesetzten Wand hebt den LoD2-Deckel auf, Rauschen/keine Datei/falsche Ebene nicht.
  (5) Pfostenzahl je Wand/Kante aus deren Fotos (rote Probe: Mehrheit 2 statt f00 = 4), Mehrheit nur als ANNAHME, Generator baut die Liste.
  (7) 26.11.2026 durchblick_schwelle: DURCHBLICK aus den Fotos des Objekts (rote Probe anderes Licht: feste 0,3 laesst blinde Fotos mitstimmen), Fallbacks.
  (2d) 06.12.2026 Paket A3: Ruecksprungtiefe + Decke des Laufgangs aus der triangulierten Rueckwand-Kante (umgang_ruecksprung_aus_kanten).
Werte sind Testgeometrie, kein Objektmass. < 5 s."""
import os, sys, json, tempfile
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import umgang_aus_fotos as U, bauteile as B, fassaden_kette as FK
from manifold3d import Manifold as M

fehler = []
Z = U.ZELLE
# --- (1) synthetisches entzerrtes Band: z 31.4 .. 37.0 (Zeile 0 oben), u 0..8 m; Wand hell 0.8, Ruecksprung z 35..36.6 dunkel 0.3, Dach darueber 0.1
zz = np.arange(37.0, 31.4, -Z); uu = np.arange(0.0, 8.0, Z)
def band(pfosten_u, kabel=None):
    g = np.full((len(zz), len(uu)), 0.8, np.float32)
    g[(zz >= 35.0) & (zz < 36.6)] = 0.3; g[zz >= 36.6] = 0.1
    zone = (zz >= 35.0) & (zz < 36.6)
    g[np.ix_(zone, uu < 0.6)] = 0.12; g[np.ix_(zone, uu > 7.4)] = 0.12           # dunkle Ecken (Eckpfosten vor Eckquadern)
    g[np.ix_(zone, (uu > 0.6) & (uu < 1.5))] = 0.18                                 # breite dunkle Flaeche (Rueckwand-Quader) - kein Pfosten
    for p in pfosten_u: g[np.ix_(zone, np.abs(uu - p) < 0.08)] = 0.08
    if kabel is not None: g[np.ix_(zone, np.abs(uu - kabel) < 0.03)] = 0.05
    return g + np.random.default_rng(1).normal(0, 0.01, g.shape).astype(np.float32)
ok = np.ones((len(zz), len(uu)), bool); listen = []
for i, kab in enumerate((None, 5.1, None)):
    g = band([2.8, 5.4], kab); r = U.zone_aus_band(g, ok, zz)
    if r is None or abs(r[0] - 35.0) > 0.1 or r[1] < 36.4: fehler.append(f"Zone falsch: {r and r[:2]} statt 35,0..36,6"); continue
    n, L = U.pfosten_zaehlen(g, ok, zz, uu, r[0], min(r[1], 36.6)); listen.append(L)
    if kab is None and n != 4: fehler.append(f"Pfosten {n} statt 4 (2 innen + 2 Ecken), Lagen {L}")
k = U.pfosten_konsens(listen)
if k is None or len(k) != 2 or abs(k[0] - 2.8) > 0.1 or abs(k[1] - 5.4) > 0.1: fehler.append(f"Konsens {k} statt [2.8, 5.4] (Kabel nur in einem Foto)")
W4 = [dict(id=str(i), o=o, d=d, u=[-4, 4], z=[0, 36.6]) for i, (o, d) in enumerate((([4, 0], [0, 1]), ([0, 4], [-1, 0]), ([-4, 0], [0, -1]), ([0, -4], [1, 0])))]
E = U.ecken_aus_waenden(W4)
if E is None or len(E) != 4 or any(abs(abs(x) - 4) > 1e-6 for e in E for x in e): fehler.append(f"Ecken {E}")

# --- (2) Bau aus JSON
turm = M.cube((8, 8, 37)).translate((-4, -4, 0))
with tempfile.TemporaryDirectory() as T:
    f = os.path.join(T, "u.json")
    json.dump(dict(gefunden=False, grund="test"), open(f, "w")); k0, b0 = B.umgang_aus_json(turm, f)
    if abs(k0.volume() - turm.volume()) > 1e-6 or "NICHT" not in b0[0]["element"] or "umgang" in b0[0]["element"].lower(): fehler.append("gefunden=false baut trotzdem / Beleg heisst Umgang")
    json.dump(dict(gefunden=True, z0=35.0, z1=36.6, pfosten_je_seite=4, ecken=E, fotos_gut=3, waende=[]), open(f, "w")); k1, b1 = B.umgang_aus_json(turm, f)
    if not b1 or b1[0].get("pfosten_je_seite") != 4: fehler.append(f"Beleg ohne Pfostenzahl: {b1}")
    # Ruecksprung: Mitte der Nordwand in Umganghoehe 0,5 m innen ist leer, Pfosten an der Ecke steht
    probe = lambda x, y, z: (k1 ^ M.cube((0.04, 0.04, 0.04)).translate((x - 0.02, y - 0.02, z - 0.02))).volume() > 1e-6
    if probe(3.5, 1.0, 35.8): fehler.append("kein Ruecksprung hinter den Pfosten")
    if not probe(3.98, 3.85, 35.8): fehler.append("Eckpfosten fehlt")
    if not probe(3.5, 1.0, 34.0): fehler.append("Wand unter dem Umgang fehlt")
    # (2b) Paket A 06.12.2026: turm_massliste.umgang_oben (Wandkopf = Untersicht der Traufe 36,93) -> Laufgang offen bis dorthin, nicht nur bis z1 36,6
    #      (rote Probe alter Weg: bei z 36,62 stand hinter den Pfosten volle Wand = Wandband unter der Traufe)
    A_ = os.path.join(T, "obj", "audit"); os.makedirs(A_); f2 = os.path.join(A_, "umgang_auto.json")
    json.dump(dict(gefunden=True, z0=35.0, z1=36.6, pfosten_je_seite=4, ecken=E, fotos_gut=3, waende=[]), open(f2, "w"))
    json.dump(dict(gueltig=True, umgang_oben=dict(z=36.93, z1_foto=36.6)), open(os.path.join(A_, "turm_massliste.json"), "w"))
    k2, b2 = B.umgang_aus_json(turm, f2)
    probe2 = lambda x, y, z: (k2 ^ M.cube((0.04, 0.04, 0.04)).translate((x - 0.02, y - 0.02, z - 0.02))).volume() > 1e-6
    if probe2(3.5, 1.0, 36.62): fehler.append("umgang_oben: Wand hinter den Pfosten bei z 36,62 (Laufgang endet an der Zeilenkante statt unter der Traufe)")
    if not probe2(3.98, 3.85, 36.62) or not b2 or abs(b2[0].get("umgang_z1", 0) - 36.93) > 1e-6: fehler.append(f"umgang_oben: Pfosten/Beleg z1 falsch ({b2[0].get('umgang_z1') if b2 else None})")
    if abs(b1[0].get("umgang_z1", 0) - 36.6) > 1e-6: fehler.append("ohne turm_massliste z1 veraendert")
    # (2c) Paket A2 06.12.2026: Schwelle/Raehm aus den triangulierten Fotokanten (audit/traufband_kanten.json, tools/traufband_kanten.py) statt ANNAHME 0,25.
    #      Wand -x: Schwelle-Kante 35,30, KEINE Kante in der oberen Zonenhaelfte -> kein Raehm (Laufgang offen bis z1); Wand +x: Raehm-Kante 36,30 -> Raehm 36,30..36,6;
    #      Kante 0,6 m hinter der Riegelfront (w -0,52) zaehlt nicht. ROTE PROBE alter Weg: Raehm 36,35..36,6 auf jeder Wand, Schwelle bis 35,25.
    A3 = os.path.join(T, "obj3", "audit"); os.makedirs(A3); f3 = os.path.join(A3, "umgang_auto.json")
    json.dump(dict(gefunden=True, z0=35.0, z1=36.6, pfosten_je_seite=4, ecken=E, fotos_gut=3, waende=[]), open(f3, "w"))
    kn = lambda z, w, n=12: dict(z=z, w=w, sz=0.01, sw=0.02, n_kam=n, belegt=True)
    json.dump(dict(waende=[dict(seite="-x", kameras=20, kanten=[kn(36.42, -0.52, 20), kn(35.30, 0.0), kn(35.01, 0.05)]),
                           dict(seite="+x", kameras=20, kanten=[kn(36.30, 0.05), kn(35.30, 0.0)]), dict(seite="+y", kameras=2, kanten=[kn(36.30, 0.05)])]),
              open(os.path.join(A3, "traufband_kanten.json"), "w"))
    k3, b3 = B.umgang_aus_json(turm, f3)
    probe3 = lambda x, y, z: (k3 ^ M.cube((0.04, 0.04, 0.04)).translate((x - 0.02, y - 0.02, z - 0.02))).volume() > 1e-6
    if probe3(-3.95, 1.0, 36.5): fehler.append("(2c) rote Probe: Raehm auf -x ohne Fotokante (ANNAHME-Riegel statt offen bis z1)")
    if not probe3(-3.95, 1.0, 35.28): fehler.append("(2c) Schwelle -x endet nicht an der Fotokante 35,30")
    if not probe3(3.95, 1.0, 36.45) or probe3(3.95, 1.0, 36.2): fehler.append("(2c) Raehm +x nicht an der Fotokante 36,30")
    if not probe3(1.0, 3.95, 36.5) or not any("+y" in a_ and "ANNAHME" in a_ for a_ in [b3[0].get("hinweis", "")]): fehler.append("(2c) Wand +y mit < 3 Kameras: ANNAHME-Raehm fehlt / nicht als ANNAHME belegt")
    if not probe3(3.98, 3.85, 36.5): fehler.append("(2c) Eckpfosten ohne Raehm reicht nicht bis z1")
    # (2d) Paket A3 06.12.2026: RUECKSPRUNG + DECKE aus der triangulierten Rueckwand-Kante (Ost 37,96 / w -1,25, 31 Kameras) statt ANNAHME 0,9 m.
    #      +x: Rueckwand w -1,30 bis z 36,75 (ueber z1 36,6); dazu eine Kante w -0,8 mit MEHRDEUTIGER Tiefe (zaehlt nicht) und eine Riegelkante w -0,3 (zu flach);
    #      -x: Rueckwand w -1,20; +y/-y ohne eigene Kante -> Median 1,25. ROTE PROBE alter Weg: bei w -1,1 stand volle Wand (Ruecksprung 0,9), Decke = z1.
    A4 = os.path.join(T, "obj4", "audit"); os.makedirs(A4); f4 = os.path.join(A4, "umgang_auto.json")
    json.dump(dict(gefunden=True, z0=35.0, z1=36.6, pfosten_je_seite=4, ecken=E, fotos_gut=3, waende=[]), open(f4, "w"))
    km = dict(kn(36.5, -0.8, 40), tiefe_mehrdeutig=True, w_bereich=[-1.6, -0.8])
    json.dump(dict(waende=[dict(seite="+x", kameras=30, kanten=[kn(36.75, -1.30, 30), km, kn(36.2, -0.3, 35), kn(35.30, 0.0)]),
                           dict(seite="-x", kameras=25, kanten=[kn(36.70, -1.20, 25), kn(35.30, 0.0)]),
                           dict(seite="+y", kameras=20, kanten=[kn(35.30, 0.0)]), dict(seite="-y", kameras=20, kanten=[kn(35.30, 0.0)])]),
              open(os.path.join(A4, "traufband_kanten.json"), "w"))
    k4, b4 = B.umgang_aus_json(turm, f4)
    probe4 = lambda x, y, z: (k4 ^ M.cube((0.04, 0.04, 0.04)).translate((x - 0.02, y - 0.02, z - 0.02))).volume() > 1e-6
    if probe4(4 - 1.1, 1.0, 36.0): fehler.append("(2d) rote Probe: +x bei w -1,1 volle Wand (Ruecksprung ANNAHME 0,9 statt Fotokante 1,30)")
    if not probe4(4 - 1.4, 1.0, 36.0): fehler.append("(2d) +x Rueckwand fehlt hinter w -1,30")
    if probe4(4 - 1.0, 1.0, 36.68): fehler.append("(2d) +x Decke nicht an der Fotokante 36,75 (Wand bis z1 36,6)")
    if not probe4(4 - 1.0, 1.0, 36.8): fehler.append("(2d) +x ueber der Decke 36,75 offen")
    if probe4(1.0, 4 - 1.1, 36.0) or not probe4(1.0, 4 - 1.35, 36.0): fehler.append("(2d) +y ohne eigene Kante nicht auf dem Median 1,25 der Nachbarwaende")
    if not probe4(3.98, 3.85, 36.7): fehler.append("(2d) Eckpfosten reicht nicht bis an die Decke")
    if "traufband_kanten" not in b4[0].get("hinweis", "") or "ANNAHME: Ruecksprung" in b4[0].get("hinweis", ""): fehler.append("(2d) Beleg nennt den Ruecksprung nicht als Fotomass")

# --- (3) Eckquader: Wand 5 m breit, Putz 0, Steine (Bosse 0,05) am Anfang verzahnt 0,6 / 1,2 m breit in 0,5-m-Lagen ueber z 20..30; Wandmitte Putz
px = 0.05; h = int(16 / px); w = int(5 / px); rel = np.zeros((h, w), np.float32); z0 = 16.0
for j in range(20):                                        # Lagen von z 20 bis 30
    za, zb = 20 + 0.5 * j, 20 + 0.5 * (j + 1); r0, r1 = int((z0 + h * px - zb) / px), int((z0 + h * px - za) / px)
    rel[r0:r1, :int((1.2 if j % 2 else 0.6) / px)] = 0.05; rel[r0, :int(1.2 / px)] = -0.02     # Lagerfuge
q = B.eckquader_aus_relief(rel, px, z0, 0.0, True, True)
if len(q) != 1 or q[0]["ende"] != "anfang" or abs(q[0]["z0"] - 20) > 0.6 or abs(q[0]["z1"] - 30) > 0.6 or q[0]["lagen"] < 10: fehler.append(f"Eckquader nicht erkannt: {q}")
if B.eckquader_aus_relief(np.full((h, w), 0.05, np.float32), px, z0, 0.0, True, True): fehler.append("volle Steinwand als Eckquader gemeldet")
if B.eckquader_aus_relief(rel, px, z0, 0.0, False, True): fehler.append("Eckquader an einem Wandende ohne Ecke gemeldet")
WW = [dict(name="a", a=[0, 0], b=[4, 0]), dict(name="b", a=[4.2, 0], b=[9, 0]), dict(name="c", a=[9, 0], b=[9, 5])]
if FK.wandende_ist_ecke(WW, WW[0], "b") or not FK.wandende_ist_ecke(WW, WW[0], "a") or not FK.wandende_ist_ecke(WW, WW[1], "b"): fehler.append("wandende_ist_ecke falsch")

# Koerperflaeche messen (Fotosteine sitzen darauf statt auf der Netzebene): Wand bei x = 0, Wandebene bei x = 0,15 -> -0,15; Fensterloch in einer Probe faellt als Ausreisser heraus
kw = M.cube((10, 10, 30)).translate((-10, -5, 0)) - M.cube((1, 1, 1)).translate((-0.5, -0.5, 9.5))
fl = FK.koerper_flaeche(kw, [0.15, 0], [0, 1], [1, 0], [(0, 10), (1, 20), (-1, 5)])
if fl is None or abs(fl + 0.15) > 0.02: fehler.append(f"koerper_flaeche {fl} statt -0,15")


# --- (4) 24.11.2026 GESETZTE WANDLAGE (Befund Hoehen-Angleich 1122: entzerrt auf der LoD2-Ebene, Wand 0,29-0,36 m dahinter) + LoD2-Deckel nur ohne Fotokanten-Beleg
import cv2
F4 = dict(id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], u=[-4.0, 4.0], z=[0.0, 36.97]); WV = -0.4                 # Wand liegt 0,4 m HINTER der LoD2-Ebene
C4 = np.array([0.3, -15.0, 1.6]); fw = np.array([0.0, 15.0, 32.4]); fw /= np.linalg.norm(fw); rx = np.cross(fw, [0, 0, 1.0]); rx /= np.linalg.norm(rx); ry = np.cross(fw, rx)
R4 = np.array([rx, ry, fw]); K4 = dict(rvec=cv2.Rodrigues(R4)[0].ravel().tolist(), t=(-R4 @ C4).tolist(), f_px=900.0, cx=400.0, cy=500.0, k1=0.0)
uu4, vv4 = np.meshgrid(np.arange(800) + 0.5, np.arange(1000) + 0.5); r4 = np.stack([(uu4 - 400) / 900, (vv4 - 500) / 900, np.ones_like(uu4)], -1) @ R4
lam = (-WV - C4[1]) / r4[..., 1]; zw = C4[2] + lam * r4[..., 2]                                                              # Schnitt mit der wahren Wand y = 0,4
img = np.where(zw < 35.0, 0.8, np.where(zw < 36.6, 0.3, 0.1)) * 255; img = cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
def zone4(wv):
    zt = 36.97; dz_ = U.band_verschiebung(wv, C4, np.array(F4["o"]) + wv * np.array(F4["n"]), np.array(F4["n"]), zt, 5.0)
    b4, ok4, _, zz4 = U.band_entzerren(F4, K4, img, zt - 5.0 + dz_, zt + 0.6 + dz_, wv)
    return U.zone_aus_band(cv2.cvtColor(b4, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0, ok4, zz4)
z_alt, z_neu = zone4(0.0), zone4(WV); print(f"  (4) Umgang-Unterkante LoD2-Ebene {z_alt and round(z_alt[0], 2)}, gesetzte Wand {z_neu and round(z_neu[0], 2)} (Soll 35,0)")
if z_neu is None or abs(z_neu[0] - 35.0) > 0.06: fehler.append(f"(4) gesetzte Wandlage: Umgang-Unterkante {z_neu and round(z_neu[0], 2)} statt 35,0 +- 0,06")
if z_alt is None or abs(z_alt[0] - 35.0) < 0.2: fehler.append(f"(4) rote Probe: LoD2-Ebene muesste die Unterkante > 0,2 m falsch setzen (Versatz x tan Blickhoehe), ist {z_alt and round(z_alt[0], 2)}")
with tempfile.TemporaryDirectory() as td4:
    kj = os.path.join(td4, "schleife_korrekturen.json")
    if U.wandlage(F4, kj, (32.0, 37.6)) != 0.0: fehler.append("(4) ohne schleife_korrekturen.json: Wandlage muss 0 (LoD2, Fallback) sein")
    json.dump(dict(korrekturen=[dict(id="wl_f00", art="wandversatz", o=[0.0, 0.0], n=[0.0, -1.0], w_soll=WV, angenommen=True)]), open(kj, "w"))
    if abs(U.wandlage(F4, kj, (32.0, 37.6)) - WV) > 1e-9: fehler.append(f"(4) Wandlage aus schleife_korrekturen.json {U.wandlage(F4, kj, (32.0, 37.6))} statt {WV}")
rng4 = np.random.default_rng(4); n4 = 300
lin = np.c_[rng4.uniform(-3, 3, n4), np.full(n4, -WV) + rng4.normal(0, 0.03, n4), np.full(n4, 37.3) + rng4.normal(0, 0.02, n4)]; ref4 = np.resize(np.arange(5), n4)
rausch = np.c_[rng4.uniform(-3, 3, 200), np.full(200, -WV) + rng4.normal(0, 0.05, 200), rng4.uniform(36.5, 38.0, 200)]
b_ja, _ = U.oberkante_belegt(np.vstack([lin, rausch]), np.r_[ref4, rng4.integers(0, 9, 200)], [F4], {"f00": WV}, 37.3)
b_nein, _ = U.oberkante_belegt(rausch, rng4.integers(0, 9, 200), [F4], {"f00": WV}, 37.3)
b_lod2, _ = U.oberkante_belegt(np.vstack([lin, rausch]), np.r_[ref4, rng4.integers(0, 9, 200)], [F4], {"f00": 0.0}, 37.3)   # Linie liegt 0,4 m hinter der LoD2-Ebene
if not b_ja: fehler.append("(4) Fotokanten-Linie in z1 auf der gesetzten Wand nicht als Beleg erkannt (Deckel bliebe)")
if b_nein or U.oberkante_belegt(None, None, [F4], {}, 37.3)[0]: fehler.append("(4) Rauschen/keine Kanten duerfen den LoD2-Deckel nicht aufheben")
if b_lod2: fehler.append("(4) Kante 0,4 m hinter der gepruefen Ebene darf nicht belegen (Toleranz 0,15 m)")

# --- (5) 24.11.2026 PFOSTENZAHL JE WAND (Weg-Analyse WEG_HAND_ZU_KETTE: Mehrheit ueber alle Waende gab 2 je Seite, obwohl f00 allein 4 zaehlt)
W5 = [dict(id="f00", o=[5.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0]), dict(id="f01", o=[0.0, 5.0], d=[-1.0, 0.0], n=[0.0, 1.0]),
      dict(id="f02", o=[-5.0, 0.0], d=[0.0, -1.0], n=[-1.0, 0.0]), dict(id="f03", o=[0.0, -5.0], d=[1.0, 0.0], n=[0.0, -1.0])]
E5 = U.ecken_aus_waenden(W5); U5 = U.waende_umlauf(W5)
pk5, ann5 = U.pfosten_kanten(W5, {"f00": 4, "f01": 2, "f02": 2}, 2)                # f03 ohne eigene Zaehlung -> Mehrheit (ANNAHME)
kante_f00 = [k for k in range(4) if U5[(k + 1) % 4]["id"] == "f00"][0]; a5, b5 = np.array(E5[kante_f00]), np.array(E5[(kante_f00 + 1) % 4])
if not (abs(a5[0] - 5) < 1e-6 and abs(b5[0] - 5) < 1e-6): fehler.append(f"(5) Kante {kante_f00} liegt nicht auf f00 (x=5): {a5} {b5}")
if pk5[kante_f00] != 4: fehler.append(f"(5) rote Probe: Kante auf f00 muss die EIGENE Zaehlung 4 bauen, nicht die Mehrheit 2 ({pk5})")
if sorted(pk5) != [2, 2, 2, 4] or not any("f03" in a and "ANNAHME" in a for a in ann5): fehler.append(f"(5) Wand ohne Zaehlung: Mehrheit nur als ANNAHME ({pk5}, {ann5})")
k2 = B.umgang(M.cube((10, 10, 12)).translate((-5, -5, 0)), [tuple(e) for e in E5], 9.0, 10.6, pfosten=2)
kl = B.umgang(M.cube((10, 10, 12)).translate((-5, -5, 0)), [tuple(e) for e in E5], 9.0, 10.6, pfosten=pk5)
dv = kl.volume() - k2.volume(); erw = 2 * 0.24 * (0.3 + 0.08 - 0.01) * (10.6 - 9.0 - 2 * 0.25 + 0.04)          # zwei zusaetzliche Pfosten auf f00
if abs(dv - erw) > 0.15 * erw: fehler.append(f"(5) Generator: Liste je Kante baut {dv:.3f} m3 mehr als 2 je Seite (Soll 2 Pfosten = {erw:.3f})")
with tempfile.TemporaryDirectory() as td5:
    jp = os.path.join(td5, "umgang_auto.json")
    json.dump(dict(gefunden=True, z0=9.0, z1=10.6, pfosten_je_seite=2, pfosten_kanten=pk5, ecken=[list(e) for e in E5], waende=[]), open(jp, "w"))
    kj, bj = B.umgang_aus_json(M.cube((10, 10, 12)).translate((-5, -5, 0)), jp)
    if abs(kj.volume() - B.umgang(M.cube((10, 10, 12)).translate((-5, -5, 0)), [tuple(e) for e in E5], 9.0, 10.6, pfosten=pk5, riegel=min(0.25, 0.2 * 1.6)).volume()) > 1e-6:
        fehler.append("(5) umgang_aus_json nutzt pfosten_kanten nicht")
# --- (6) 26.11.2026 PFOSTEN UEBER DER SCHWELLE + BLINDE FOTOS (Fotozaehlung 1122: alle 4 Seiten 4 Pfosten mit Ecken; Kette zaehlte 2, weil das Zaehlfenster
# z0 + 10..45 % bei kurz erkannter Zone ganz auf dem dunklen Schwellenbalken lag, und Untersichten ohne Durchblick als '2' mitstimmten).
# Band wie im Foto: Wand hell, Schwellenbalken 35,0-35,3 dunkel, darueber Durchblick auf die helle Rueckwand mit 2 Pfosten (volle Hoehe) und einem
# Rueckwandfenster (schmal, nur 0,4 m hoch - kein Pfosten); Zone kurz erkannt (z1 = 35,64 wie 1122 f02 od_04: 36,03..36,67).
def band6(oeffnung=0.65):
    g = np.full((len(zz), len(uu)), 0.8, np.float32)
    g[(zz >= 35.0) & (zz < 35.3)] = 0.15; op = (zz >= 35.3) & (zz < 36.6); g[op] = oeffnung; g[zz >= 36.6] = 0.1
    g[np.ix_(op, uu < 0.5)] = 0.12; g[np.ix_(op, uu > 7.5)] = 0.12
    for p in (2.8, 5.4): g[np.ix_(op, np.abs(uu - p) < 0.1)] = 0.08
    g[np.ix_((zz >= 35.6) & (zz < 36.0), np.abs(uu - 4.1) < 0.15)] = 0.1           # Rueckwandfenster, kein Pfosten
    return g + np.random.default_rng(6).normal(0, 0.01, g.shape).astype(np.float32)
n6, L6 = U.pfosten_zaehlen(band6(), ok, zz, uu, 35.0, 35.64)
if n6 != 4 or len(L6) != 2 or abs(L6[0] - 2.8) > 0.1 or abs(L6[1] - 5.4) > 0.1:
    fehler.append(f"(6) rote Probe: Pfosten ueber der Schwelle {n6} {L6} statt 4 [2.8, 5.4] (Zaehlfenster auf dem Schwellenbalken / Rueckwandfenster als Pfosten)")
nb, Lb = U.pfosten_zaehlen(band6(oeffnung=0.13), ok, zz, uu, 35.0, 35.64)       # Untersicht: dunkle Umgangsdecke hinter den Pfosten
if nb is not None: fehler.append(f"(6) blindes Foto (kein Durchblick) muss None liefern, nicht {nb} - sonst stimmt es mit '2' gegen die sehenden")
zs6 = U.schwelle_oben(band6(), ok, zz, 35.0) if hasattr(U, "schwelle_oben") else None
if zs6 is None or abs(zs6 - 35.3) > 0.06: fehler.append(f"(6) Schwellen-Oberkante {zs6} statt 35,3")
# --- (7) 26.11.2026 Schwellen-Tor: DURCHBLICK aus den Fotos des Objekts (durchblick_schwelle), feste 0,3 nur Fallback (ANNAHME).
# ROTE PROBE anderes Licht: blinde Untersichten (keine Spalte zaehlt als Pfosten) mit Verhaeltnis 0,32-0,40, sehende 0,6-0,9 -> feste 0,3 laesst die blinden
# mitstimmen; hergeleitet = geometrische Mitte der Mediane (~0,52) schliesst sie aus. Werte = Testgeometrie, kein Objektmass.
if not hasattr(U, "durchblick_schwelle"): fehler.append("(7) umgang_aus_fotos.durchblick_schwelle fehlt (DURCHBLICK fest 0,3)")
else:
    blind7 = [(v, 0.3) for v in (0.32, 0.34, 0.36, 0.38, 0.40)]; seh7 = [(v, 0.95) for v in (0.6, 0.7, 0.75, 0.8, 0.9)]
    if sum(v >= U.DURCHBLICK for v, _ in blind7) != 5: fehler.append("(7) rote Probe: feste 0,3 sollte alle blinden Fotos mitstimmen lassen")
    D7, q7, a7 = U.durchblick_schwelle(blind7 + seh7)
    if a7 is not None or not (0.40 < D7 < 0.60) or any(v >= D7 for v, _ in blind7) or any(v < D7 for v, _ in seh7):
        fehler.append(f"(7) hergeleitet {D7} ({a7}): blinde und sehende Fotos nicht getrennt")
    # Laufwerte 1122 (Medianlage): blinde 0,21-0,28, sehende 0,35-0,74 -> Schwelle zwischen 0,28 und 0,35 (wie die Fotozaehlung, Erkenntnis 26.11.)
    D8, _, a8 = U.durchblick_schwelle([(v, 0.4) for v in (0.21, 0.23, 0.25, 0.26, 0.28)] + [(v, 1.0) for v in (0.35, 0.42, 0.47, 0.62, 0.74)])
    if a8 is not None or not (0.28 < D8 < 0.35): fehler.append(f"(7) 1122-Lage: Schwelle {D8} nicht zwischen blind 0,28 und sehend 0,35")
    # GUARD: kein beschattetes Fenster (Kaufhaus: Verhaeltnisse > 1) / zu wenige Fotos je Klasse -> Fallback feste Zahl als ANNAHME
    D9, _, a9 = U.durchblick_schwelle([(v, 0.9) for v in (1.1, 1.3, 1.8)] + [(v, 0.2) for v in (1.2, 4.0, 1.5)])
    if a9 is None or D9 != U.DURCHBLICK: fehler.append(f"(7) Fenster heller als Wand muss Fallback sein: {D9} {a9}")
    D10, _, a10 = U.durchblick_schwelle([(0.5, 0.9), (0.6, 0.9), (0.2, 0.1)])
    if a10 is None or D10 != U.DURCHBLICK: fehler.append(f"(7) zu wenige Fotos muss Fallback sein: {D10} {a10}")
if fehler: print("FEHLER umgang/eckquader:", "; ".join(fehler)); sys.exit(1)
print("OK umgang/eckquader: Zone + 4 Pfosten (Kabel/Eckflaeche ignoriert), Bau mit Ruecksprung, Eckquader nur an der Ecke mit Putz daneben; Umgang auf gesetzter Wandlage, LoD2-Deckel nur ohne Fotokanten-Beleg; Pfostenzahl je Wand; Pfosten ueber der Schwelle, blinde Fotos ohne Stimme")
