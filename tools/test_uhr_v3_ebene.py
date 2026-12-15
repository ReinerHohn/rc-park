#!/usr/bin/env python3
"""test_uhr_v3_ebene.py - UHR NACH V3 AUF DER GEPEILTEN WANDEBENE (13.12.2026, Planschritt U1; synthetisch, CPU, < 5 s).
WARUM: Die Kette setzte die Uhr auf die GEBAUTE Wand (turm_massliste w, senkrecht); die aus Fotos gepeilte Flaeche liegt in Uhrhoehe Nord ~0,15 m dahinter
(Agent 11.12., Tor ROT; ABW65 Ei, Flecken stein1212 #11/#19). V3 setzt die Uhr auf die gepeilte Ebene und baut den Baukasten Wand.zifferblatt mit fester Zeit.
  A Wandebene (tools/wandebenen.ebene_fit): Ebene mit Anzug aus Punkten + 30 % Ausreisser (Vorbau/Eckquader) -> a/c_z auf 1 cm genau; tri_strahlen trifft den Punkt.
  B Kreis je Foto (tools/uhr_auf_ebene.kreis_ransac): Rand mit 30 % Fremdkanten (Zeiger/Draht) -> Mitte/Radius auf 1 cm.
  C Bau: uhren_auto mit U['v3'] (w_ebene -0,15, gebaute Wand 0) -> Uhr-Kreis liegt AUF der Ebene (lage_pruefen gruen), Scheibe geschlossen (Feld vorhanden),
    Zeiger als zeitveraenderlich, Stege >= 0,8 mm, Wand im Uhrkreis zurueck (Koerper hat dort keine Flaeche vor der Ebene + Ring).
  D ROT-Probe: dieselbe Uhr ohne v3 (alter Weg, Uhr auf der verschobenen gebauten Wand) bzw. OHNE_UHR_V3=1 -> lage_pruefen ROT (|w Kreis - w_ebene| 0,15 m).
  F (15.12.2026, Planschritt P-N): Ziffern ERHABEN mindestens 0,8 mm (h_min = UHR_DRUCK_MIN_M) ueber dem Ring - vorher 0,03 m (0,34 mm), im Detailbild
    eingeritzt statt erhaben; Zeiger/Sonne/Mond stehen auf dem Blatt (keine Bruecke ueber dem Feld); ohne h_min bleibt schwab_v3 unveraendert.
  E Feste Zeit aus objekt.json 'uhr_zeit' (nie aus Fotos); ohne Eintrag UHR_ZEIT_STANDARD.
Aufruf: ~/.venvs/rcpark/bin/python -W ignore -I tools/test_uhr_v3_ebene.py (tools/py). rc 0 = gruen.
"""
import os, sys, json, shutil
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.setdefault("SCALE", "87"); os.environ.setdefault("MINMM", "0.8")
import bauteile as BT, wandebenen as WE, uhr_auf_ebene as UE
from pfade import temp_ordner

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def teil_a():
    rng = np.random.default_rng(1); n = 60; U = rng.uniform(-5, 5, n); Z = rng.uniform(2, 34, n)
    W = -0.40 + 0.004 * U - 0.007 * (Z - 18) + rng.normal(0, 0.015, n); aus = rng.random(n) < 0.3; W[aus] += rng.uniform(0.3, 1.5, aus.sum())
    E = WE.ebene_fit(U, Z, W, z_ref=18.0, u_m=0.0)
    pruef(E and abs(E["a"] + 0.40) < 0.01 and abs(E["c"] + 0.007) < 0.001 and abs(E["b"] - 0.004) < 0.002, f"A Ebene mit Anzug trotz 30 % Ausreisser: a {E['a']:.3f} c_z {E['c']:.4f} b_u {E['b']:.4f}")
    X = np.array([1.0, 2.0, 30.0]); C = [np.array([20.0, 0, 2]), np.array([18, 10, 1.5]), np.array([25, -8, 2])]; D = [(X - c) / np.linalg.norm(X - c) for c in C]
    Xt, r = WE.tri_strahlen(C, D); pruef(np.linalg.norm(Xt - X) < 1e-6 and r.max() < 1e-6, "A Triangulation (foto_mass --tri) trifft den Punkt")


def teil_b():
    rng = np.random.default_rng(2); th = np.radians(np.arange(0, 360, 3.0)); r = 2.5 + rng.normal(0, 0.005, len(th))
    P = np.c_[0.2 + r * np.sin(th), 32.0 + r * np.cos(th)]; k = rng.random(len(th)) < 0.3; P[k] = np.c_[0.2 + 1.2 * np.sin(th[k]), 32.0 + 1.2 * np.cos(th[k])]
    c = UE.kreis_ransac(P); pruef(c and abs(c["u"] - 0.2) < 0.01 and abs(c["z"] - 32.0) < 0.01 and abs(c["r"] - 2.5) < 0.01, f"B Kreis je Foto mit 30 % Fremdkanten: u {c['u']:.3f} z {c['z']:.3f} r {c['r']:.3f}")


def bauen(d, v3=True, zeit=None):
    U = dict(u=0.0, z=10.0, d_aussen=5.0, d_innen=3.3)
    if v3: U["v3"] = dict(u=0.0, z=10.0, d_aussen=5.0, d_innen=3.4, w_ebene=-0.15, n_fotos=12, d_aussen_mad=0.02, achsen_median=0.99)
    os.makedirs(os.path.join(d, "audit"), exist_ok=True); p = os.path.join(d, "audit", "uhren_auto.json")
    json.dump(dict(f00=dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], uhren=[U])), open(p, "w"))
    oj = os.path.join(d, "objekt.json"); json.dump(dict(uhr_zeit={"f00": list(zeit)}) if zeit else {}, open(oj, "w"))
    wand = BT.M.cube([12.0, 2.0, 20.0]).translate([-6.0, -2.0, 0.0])            # Wand: Flaeche bei y (= w) 0, Uhr bei u 0 / z 10
    BT.KREISE_GEBAUT.clear(); return BT.uhren_aus_json(wand, p)


def lage(belege): return UE.lage_pruefen(belege, {"f00": dict(o=[0.0, 0.0], n=[0.0, 1.0], uhren=[dict(ok=True, w_ebene=-0.15, d_aussen=5.0)])})


def teil_c(d):
    k, B = bauen(d); b = [x for x in B if "Uhr" in x.get("element", "")][0]; L = lage(B)
    pruef(L["urteil"] == "gruen", f"C Uhr-Kreis auf der gepeilten Ebene: {L['zeilen']}")
    pruef(b.get("variante") == "v3" and abs(b["wandkonflikt_m"] - 0.15) < 1e-6, f"C V3-Baukasten, Wandkonflikt 0,15 m benannt: {b.get('hinweis', '')[:90]}")
    V = np.asarray(k.to_mesh().vert_properties)[:, :3]; r = np.hypot(V[:, 0], V[:, 2] - 10.0)
    feld = (r < 1.0) & (np.abs(V[:, 1] - (-0.15 + BT.UHR_V3_FELD_M)) < 0.005)
    pruef(feld.any(), "C Scheibe geschlossen: Innenfeld-Flaeche bei w_ebene + Feld vorhanden")
    vor = (r < 2.4) & (np.abs(V[:, 1]) < 0.003)                                     # alte Wandflaeche (w 0) im Uhrkreis darf nicht mehr da sein (Ring oben bei -0,01)
    pruef(not vor.any(), f"C Wand im Uhrkreis bis auf die Ebene zurueck: {int(vor.sum())} Eckpunkte der alten Wandflaeche im Kreis")
    zv = (b.get("zeitveraenderlich") or {}).get("teile") or []
    pruef(len(zv) >= 5 and all(t["r"] > 0 for t in zv), f"C Zeiger/Sonne/Mond/Feld zeitveraenderlich ({len(zv)} Kapseln)")
    pruef(BT.UHR_DRUCK_MIN_M >= 0.0696 - 1e-9, "C Mindeststeg 0,8 mm bei 1:87")
    import bauweise_bilanz as BB, gestalt_quelle as GQ_      # Kurzkette 14.12. 200809: V3-Uhr ohne gestalt_quelle = 'katalog' (BAUWEISE 63 -> 61)
    kl, gr = BB.klasse(b); pruef(GQ_.gueltig(b.get("gestalt_quelle"))[0] and kl == "vektor_fotomass", f"C V3-Uhr traegt gestalt_quelle aus den Fotos der Ebenen-Messung, Bauweise {kl} ({gr[:70]})")
    pruef(tuple(b["zeit"]) == BT.UHR_ZEIT_STANDARD, f"E ohne objekt.json uhr_zeit: Standardzeit {b['zeit']}")
    k2, B2 = bauen(d, zeit=(12, 30)); b2 = [x for x in B2 if "Uhr" in x.get("element", "")][0]
    pruef(tuple(b2["zeit"]) == (12, 30), f"E feste Zeit aus objekt.json: {b2['zeit']}")


def teil_f(d):
    k0, _ = bauen(d); V0 = np.asarray(k0.to_mesh().vert_properties)[:, :3]
    os.environ["RCPARK_UHR_RELIEF_DRUCK"] = "1"
    try: k, B = bauen(d)
    finally: os.environ.pop("RCPARK_UHR_RELIEF_DRUCK")
    z0_ = np.hypot(V0[:, 0], V0[:, 2] - (10.0 + 0.25 * (5.0 + 3.4))) < 0.35
    pruef(float(V0[z0_, 1].max()) < -0.15 + 0.10 + 0.05, f"F Standard (ohne RCPARK_UHR_RELIEF_DRUCK) wie V3: Ziffer XII {V0[z0_, 1].max() + 0.15:.3f} m ueber der Ebene (Finder-Rueckschritt 15.12. mit 0,8 mm)")
    b = [x for x in B if "Uhr" in x.get("element", "")][0]; ring = float(b["ring_m"]); feld = float(b["feld_m"]); we = -0.15
    V = np.asarray(k.to_mesh().vert_properties)[:, :3]; r = np.hypot(V[:, 0], V[:, 2] - 10.0)
    zr = np.hypot(V[:, 0], V[:, 2] - (10.0 + 0.25 * (5.0 + 3.4))) < 0.35; hoch = float(V[zr, 1].max() - (we + ring))     # Ziffer XII (Zeiger 10:10 liegen woanders)
    pruef(hoch >= BT.UHR_DRUCK_MIN_M - 1e-6, f"F Ziffern erhaben {hoch * 1000 / 87 * 1000 / 1000:.2f} mm bei H0 ({hoch:.3f} m) >= 0,8 mm ueber dem Ring")
    W_ = BT.Wand(np.array([0.0, we]), np.array([1.0, we]), aussen=np.array([0.0, 1.0]))
    for hm, soll in ((BT.UHR_DRUCK_MIN_M, True), (0.0, False)):
        t = W_.zifferblatt(0.0, 10.0, 5.0, 3.4, zeit=(10, 10), w_ring=ring, w_feld=feld, b_min=BT.UHR_DRUCK_MIN_M, h_min=hm)
        Vt = np.asarray(t.to_mesh().vert_properties)[:, :3]; rt = np.hypot(Vt[:, 0], Vt[:, 2] - 10.0); fz = (rt > 0.4) & (rt < 1.3)
        steht = float(Vt[fz, 1].min()) <= we + feld + 1e-6
        pruef(steht == soll, f"F h_min {hm:.3f}: Zeiger im Feld unten bei w {Vt[fz, 1].min() - we:.3f} m ueber der Ebene (Feld {feld:.3f}) -> {'steht auf dem Blatt' if steht else 'Bruecke wie schwab_v3'}")


def teil_d(d):
    k, B = bauen(d, v3=False); L = lage(B)
    pruef(L["urteil"] == "rot", f"D ROT-Probe Uhr auf verschobener (gebauter) Wand: {L['zeilen']}")
    os.environ["OHNE_UHR_V3"] = "1"
    try: k, B = bauen(d); L = lage(B)
    finally: os.environ.pop("OHNE_UHR_V3")
    pruef(L["urteil"] == "rot", f"D ROT-Probe OHNE_UHR_V3=1 (alter Weg): {L['zeilen']}")


if __name__ == "__main__":
    d = temp_ordner("test_uhr_v3_ebene")
    try:
        teil_a(); teil_b(); teil_c(d); teil_f(d); teil_d(d)
    finally: shutil.rmtree(d, ignore_errors=True)
    print("ERGEBNIS:", "GRUEN" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
