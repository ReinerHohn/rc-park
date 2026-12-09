#!/usr/bin/env python3
"""test_kamera_baender.py - Messluecke obere Wandbaender (ABW106, 06.12.2026, Schwabentor-1122 Ost f02 Gesims z ~27,5 / Nord f03 z >= 27: 0-1 von 37 Einzelorthos).

Synthetische Wand 12 x 36 m mit Bandkante oben (z 27,5), Anzug -8 mm/m. Prueft je mit ROTER PROBE des alten Wegs:
  A Kamerawahl (kamera_baender.band_wahl): 50 Kameras sehen den unteren Teil (grosser Anteil der Wand), 10 nur das obere Drittel. Alte globale Wahl
    (Anteil/mpp, max_fotos 20) gibt den Baendern ueber 24 m 0 Kameras (ROT); neue Wahl >= MIN_JE_BAND je Band, Obermenge der alten Wahl (kein Band verliert).
  A2 Aufloesung je Band (band_grenzen): oben nur 2 Kameras unter --max-mpp (ROT) -> Grenze dieses Bandes gelockert (<= MPP_LOCKER x), unten unveraendert.
  B Anzug aus eigenen Fotokanten (wandlage_fotokanten.anzug_aus_sweep): Sweep-Punkte w(z) = -0,40 - 0,008 z + Rauschen, Gesims-Ausreisser oben ->
    c_z ~ -0,008; zu kurze Hoehenspanne -> kein Anzug (lotrecht, Grund genannt).
  C Messflaeche (fassade_ortho.messflaeche_anzug/messkoerper, wandbild_daten.messflaeche_w): Korrektur 'messflaeche_anzug' wird gelesen; Messkoerper oben
    auf w(z_oben); Anzug weit neben dem Wandversatz -> verworfen (laut); 08.12. TOR123: Standard verwirft Anzug neben lotrechtem Koerper (koerper_max).
  D Parallaxe: Bandkante z 27,5 auf der geneigten Wand, Kameras mit Blickhoehe 10-60 Grad. Abbildung in das Ortho auf der LOTRECHTEN Scheibe (alter Weg)
    streut die Kante um > 0,15 m in z (ROT, wie f02: 27,0-27,6), auf der Anzug-Flaeche < 2 cm.
  E Verdecker-Saum (fassade_ortho.verdecker_saum, Standard AUS, Vergleichsweg): Strahl 0,8 m ueber einem LoD2-Nachbardach gilt ohne Saum als frei (ROT: Kamine/Nachbardach auf der Wand,
    f02 1128-Fotos), mit Saum verdeckt; 3,5 m darueber frei.
  F linien_bauteile.unbestimmte_melden: Kante in >= MIN_FOTOS Einzelorthos, aber deren Blickspanne klein -> Ursache 'nur Fotos aehnlicher Blickhoehe' statt 'Kamerawahl pruefen'.
CPU, < 5 s. Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_kamera_baender.py"""
import os, sys, json, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import kamera_baender as KB, wandlage_fotokanten as WL, wandbild_daten as WD
fehler = []


def pruef(ok, text):
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: fehler.append(text)


# ---------- A Kamerawahl je Hoehenband
rg = np.random.default_rng(3); N = 4000; z = rg.uniform(0, 36, N); u = rg.uniform(-6, 6, N)
sicht, mpp = {}, {}
for k in range(50):                                                                   # Strassenkameras: sehen z < 22 (Turm darueber zu steil/zu fern), scharf
    sicht[f"unten{k:02d}"] = (z < 22 - rg.uniform(0, 3)) & (rg.uniform(0, 1, N) > 0.05); mpp[f"unten{k:02d}"] = np.full(N, 0.008 + 0.0001 * k)
for k in range(10):                                                                   # Fernkameras (Schlossberg/Fenster gegenueber): nur z > 23, etwas groeber
    sicht[f"oben{k}"] = (z > 23 + rg.uniform(0, 1)); mpp[f"oben{k}"] = np.full(N, 0.012 + 0.0002 * k)
glob_ = [n for _, n in sorted(((float(s.mean()) / float(np.median(mpp[n][s])), n) for n, s in sicht.items()), reverse=True)]
alt = set(glob_[:20])
def je_band(gew):
    bb = KB.baender(z); return {b: sum(sicht[n][bb == b].mean() >= KB.SICHT_MIN for n in gew) for b in sorted(set(bb.tolist()))}
JA = je_band(alt); oben_alt = min(JA[b] for b in JA if b * KB.BAND_M >= 24)
pruef(oben_alt == 0, f"ROTE PROBE alter Weg (global Anteil/mpp, 20 Plaetze): Baender ab z 24 haben {oben_alt} Kameras (Messluecke wie f02/f03)")
gew, ber = KB.band_wahl(sicht, mpp, z, 20, glob_)
JN = je_band(gew); oben_neu = min(JN[b] for b in JN if b * KB.BAND_M >= 24)
pruef(oben_neu >= min(KB.MIN_JE_BAND, 10), f"neue Wahl: jedes Band ab z 24 hat >= {min(KB.MIN_JE_BAND, 10)} sehende Kameras (min {oben_neu}); Bericht zusatz {ber['zusatz']}, knapp {ber['knapp']}")
pruef(alt <= gew, "neue Wahl ist Obermenge der alten (kein Band verliert ein Foto)")
pruef(all(JN[b] >= JA[b] for b in JA), "kein Band schlechter als vorher")
pruef(ber["zusatz"] <= 20 // 2, f"Zusatzkameras gedeckelt (max_fotos // 2): {ber['zusatz']}")
# A2 Aufloesung je Band: oben sehen 10 Kameras das Band, aber nur 2 unter max_mpp 0,02 (Fernkameras 0,03-0,05) -> Grenze des Bandes gelockert, unten unveraendert
geo2 = {n: sicht[n] for n in sicht}; mpp2 = {n: (np.full(N, 0.03 + 0.002 * int(n[4:])) if n.startswith("oben") and int(n[4:]) >= 2 else mpp[n].copy()) for n in sicht}
L = KB.band_grenzen(geo2, mpp2, z, 0.02); gz = KB.grenze_bei(L, np.array([5.0, 30.0]))
pruef(abs(gz[0] - 0.02) < 1e-12 and 0.02 < gz[1] <= KB.MPP_LOCKER * 0.02, f"Aufloesung je Band: unten {gz[0]} (unveraendert), oben {gz[1]:.4f} (gelockert, <= {KB.MPP_LOCKER} x)")
n_scharf = sum((mpp2[n][(z > 30) & (z < 33)] < 0.02).mean() > 0.25 for n in sicht if n.startswith("oben"))
n_neu = sum(((mpp2[n] < KB.grenze_bei(L, z)) & geo2[n])[(z > 30) & (z < 33)].mean() > 0.25 for n in sicht)
pruef(n_scharf < KB.MIN_JE_BAND <= n_neu, f"ROTE PROBE feste Grenze: Band z 30 sehen {n_scharf} Kameras; mit Bandgrenze {n_neu} (>= {KB.MIN_JE_BAND})")
L0 = KB.band_grenzen(sicht, mpp, z, 0.06)
pruef(L0[1] is None, "genug scharfe Kameras in allen Baendern -> keine Lockerung (alter Weg bitgleich)")
g2, b2 = KB.band_wahl(sicht, mpp, z, 20, glob_, zusatz_max=3)
pruef(b2["zusatz"] == 3 and b2["knapp"], f"Deckel erreicht -> laut 'knapp' {b2['knapp']}")

# ---------- B Anzug aus den eigenen Sweep-Punkten
C_SOLL = -0.008
def sweep_ebene(d, zmax=36.0, gesims=True):
    rg = np.random.default_rng(5); n = 30000; zz = rg.uniform(0, zmax, n); uu = rg.uniform(-5.5, 5.5, n)
    ww = -0.40 + C_SOLL * zz + rg.normal(0, 0.03, n)
    if gesims:                                                                         # Gesims z 27-28: Punkte 0,3 m vor der Wand (Ausreisser fuer die Gerade)
        g = (zz > 27) & (zz < 28.2); ww[g] += 0.3
    o = np.array([0.0, 0.0]); dd = np.array([1.0, 0.0]); nn = np.array([0.0, -1.0])
    P = np.c_[o[0] + uu * dd[0] + ww * nn[0], o[1] + uu * dd[1] + ww * nn[1], zz]; sw = os.path.join(d, f"sweep_{int(zmax)}.npz"); np.savez(sw, P=P)
    return dict(id="fx_wand", art="wand", fassade="fx", o=list(o), d=list(dd), n=list(nn), w=0.0, w_such=-0.5, band=0.5, zone=[-6, 6, 0, zmax], sweep=sw)
with tempfile.TemporaryDirectory() as d:
    A, g = WL.anzug_aus_sweep(sweep_ebene(d))
    pruef(A is not None and abs(A["c_z"] - C_SOLL) < 0.0015, f"Anzug aus Fotokanten-Baendern: c_z {A and A['c_z']} (soll {C_SOLL}) {g}")
    pruef(A is not None and abs((A["a"] + A["c_z"] * (27.5 - A["z_ref"])) - (-0.40 + C_SOLL * 27.5)) < 0.04, "Gerade trifft die Wand bei z 27,5 (+-4 cm) trotz Gesims-Ausreisser")
    A2, g2 = WL.anzug_aus_sweep(sweep_ebene(d, zmax=8.0))
    pruef(A2 is None and ("spanne" in g2.lower() or "baender" in g2.lower()), f"kurze Hoehenspanne -> kein Anzug, Grund: '{g2}'")
    K = WL.anzug_korrektur(dict(sweep_ebene(d), fassade="fx", id="fx_wand"), A)

# ---------- C Messflaeche liest den Anzug
    import fassade_ortho as FO
    od = os.path.join(d, "obj"); os.makedirs(os.path.join(od, "audit")); ob = os.path.join(od, "objekt.json"); json.dump({}, open(ob, "w"))
    json.dump(dict(korrekturen=[dict(id="wl_fx", art="wandversatz", n=[0.0, -1.0], o=[0.0, 0.0], w_soll=-0.48, angenommen=True), K]), open(os.path.join(od, "audit", "schleife_korrekturen.json"), "w"))
    F = dict(n=[0.0, -1.0], d=[1.0, 0.0], o=[0.0, 0.0], polys_uz=[[[-6, 0, 0], [6, 0, 0], [6, 36, 0], [-6, 36, 0]]])
    F["polys_uz"] = [[[p[0], p[1]] for p in F["polys_uz"][0]]]
    w_, _ = FO.wandversatz(ob, F)
    az0, h0 = FO.messflaeche_anzug(ob, F, w_)                                          # 09.12.2026 KET144: Hub 0,29 m neben lotrechtem Koerper, aber die Modi sind eine GERADE
    pruef(az0 is not None and "Gerade" in az0.get("form", ""), f"Standard: gerader Anzug weit neben dem lotrechten Koerper bleibt (KET144; Stufe faellt, test_messflaeche_koerper): '{h0[:80] or az0.get('form', '')[:80]}'")
    az, h = FO.messflaeche_anzug(ob, F, w_, koerper_max=1.0)                           # Lesen/Geometrie des Anzugs (Koerper folgt der Wandlage)
    pruef(az is not None and abs(az["c_z"] - C_SOLL) < 0.0015, f"fassade_ortho liest Korrektur 'messflaeche_anzug' ({h or az['quelle']})")
    F["messflaeche"] = dict(art="eben", versatz=w_, anzug=az)
    pruef(abs(float(WD.messflaeche_w(F, 36.0)) - (-0.40 + C_SOLL * 36)) < 0.05 and abs(float(WD.messflaeche_w(F, 0.0)) - (-0.40)) < 0.05, "messflaeche_w folgt der Wand unten und oben")
    MK = FO.messkoerper([], [F]); top = MK.vertices[MK.vertices[:, 2] > 35.9]
    pruef(len(top) and abs(float(np.median(-top[:, 1])) - (-0.40 + C_SOLL * 36)) < 0.05, f"Messkoerper oben auf der Wand (w {float(np.median(-top[:, 1])):+.3f})")
    az_x, hx = FO.messflaeche_anzug(ob, F, w_ + 0.5)
    pruef(az_x is None and "verworfen" in hx, f"Anzug weit neben dem Wandversatz -> verworfen, laut: '{hx[:70]}'")
    import bauteile as BT                                                              # Generator: Anzug-Eintrag ist nur Messflaeche (kein KeyError, Koerper unveraendert)
    kp1 = os.path.join(d, "nur_anzug.json"); json.dump(dict(korrekturen=[K]), open(kp1, "w"))
    try: r1 = BT.korrekturen_aus_json("KOERPER", kp1); ok1 = r1 == ("KOERPER", [])
    except Exception as x_: ok1 = False; print("      ", type(x_).__name__, x_)
    pruef(ok1, "bauteile.korrekturen_aus_json uebergeht 'messflaeche_anzug' (Koerperwand bleibt lotrecht)")
    F0 = dict(F, messflaeche=dict(art="eben", versatz=-0.48))
    pruef(abs(float(WD.messflaeche_w(F0, 30.0)) + 0.48) < 1e-9, "ohne Anzug: lotrecht wie bisher (bitgleicher alter Weg)")

# ---------- D Parallaxe der Bandkante je Foto
w_echt = lambda zz: -0.40 + C_SOLL * zz                                               # Wand (n = -y): Punkt (u, y = -w, z)
E = np.array([0.0, -w_echt(27.5), 27.5])
def ortho_z(C, w_flaeche):
    """Strahl Kamera -> Kantenpunkt bis zur Messflaeche w(z) (+ = aussen, -y) schneiden -> z der Kante im Ortho."""
    r = E - C; t = 1.0
    for _ in range(30):                                                                # Fixpunkt: Flaeche y = -w(z)
        X = C + t * r; t = (-w_flaeche(X[2]) - C[1]) / r[1]
    return float((C + t * r)[2])
kams = [np.array([rg.uniform(-5, 5), -(27.5 / np.tan(np.radians(h))) - 0.4, 0.0 + 1.6]) for h in (10, 20, 30, 45, 60)]
for i, h in enumerate((10, 20, 30, 45, 60)): kams[i][1] = -(27.5 - 1.6) / np.tan(np.radians(h))
z_lot = [ortho_z(C, lambda zz: -0.40) for C in kams]                                   # alter Weg: lotrechte Scheibe auf dem Kanten-Median (unten)
z_anz = [ortho_z(C, lambda zz: float(WD.messflaeche_w(F, zz))) for C in kams]
pruef(np.ptp(z_lot) > 0.15, f"ROTE PROBE lotrechte Messflaeche: Kante je Foto z {min(z_lot):.2f}..{max(z_lot):.2f} (Spanne {np.ptp(z_lot):.2f} m, wie f02 27,0-27,6)")
pruef(np.ptp(z_anz) < 0.02 and abs(np.mean(z_anz) - 27.5) < 0.02, f"Messflaeche mit Anzug: Kante je Foto z {min(z_anz):.3f}..{max(z_anz):.3f} (Spanne {np.ptp(z_anz) * 100:.1f} cm)")

# ---------- E Verdecker-Saum: Nachbardach (LoD2 ohne Kamine) knapp unter dem Strahl
import trimesh
nb = trimesh.creation.box(extents=(10, 8, 10)); nb.apply_translation([0, -14, 5])         # Nachbarhaus vor der Wand, Dach z 10, Kamin (nicht in LoD2) bis z 11
Cam = np.array([0.0, -30.0, 1.6])
def verdeckt(netz, ziel):
    r = ziel - Cam; L = np.linalg.norm(r); loc, _, _ = netz.ray.intersects_location([Cam], [r / L])
    return bool(len(loc) and (np.linalg.norm(loc - Cam, axis=1) < L - 0.1).any())
ziel_knapp = Cam + (np.array([0.0, -18.0, 10.8]) - Cam) * (0.0 - Cam[1]) / (-18.0 - Cam[1])   # Strahl streift 0,8 m ueber die vordere Dachkante (y -18)
ziel_frei = Cam + (np.array([0.0, -18.0, 13.5]) - Cam) * (0.0 - Cam[1]) / (-18.0 - Cam[1])                          # 3,5 m ueber dem Dach
os.environ.pop("RCPARK_VERDECKER_SAUM", None); pruef(FO.verdecker_saum(nb)[1] == 0.0, "Standard: kein Saum (gemessen 06.12.: nahm gute Fernblicke weg)")
os.environ["RCPARK_VERDECKER_SAUM"] = "an"; nbs, sm = FO.verdecker_saum(nb)
pruef(not verdeckt(nb, ziel_knapp), "ROTE PROBE nur LoD2-Nachbar: Strahl 0,8 m ueber dem Dach gilt als frei (Kaminbereich liefert Wandfarbe)")
pruef(sm > 0 and verdeckt(nbs, ziel_knapp), f"mit Saum {sm} m: Strahl knapp ueber dem Nachbardach verdeckt")
pruef(not verdeckt(nbs, ziel_frei), "mit Saum: Strahl 3,5 m ueber dem Dach bleibt frei (Wand darueber weiter gemessen)")
os.environ["RCPARK_VERDECKER_SAUM"] = "aus"; pruef(FO.verdecker_saum(nb)[1] == 0.0, "RCPARK_VERDECKER_SAUM=aus = alter Weg"); os.environ.pop("RCPARK_VERDECKER_SAUM")

# ---------- F Meldung: Kante sichtbar nur in Fotos aehnlicher Blickhoehe (f02 Gesims: 76 Kameras im Bild, 8 Einzelorthos, deren Spanne klein) -> nicht 'Kamerawahl pruefen'
import linien_bauteile as LB
def meld(fz, fotos=5):
    W = {"fx": dict(unbestimmt=[dict(z=27.59, u0=-3.8, u1=-0.5, fotos=fotos, foto_zaehlung=fz)], bauteile=[])}; LB.unbestimmte_melden(W); return " ".join(W["fx"]["messluecke"] + W["fx"]["foto_auftrag"])
t1 = meld(dict(kameras_zone=100, kameras_im_bild=76, spanne_tan=2.9, einzelorthos=8, einzelorthos_gesamt=28))
pruef("Kamerawahl pruefen" not in t1, f"8 Einzelorthos >= MIN_FOTOS: nicht mehr 'Kamerawahl pruefen' (alte Regel 2 x 8 < 76 meldete das, KET105 f02): '{t1[-90:]}'")
t2 = meld(dict(kameras_zone=100, kameras_im_bild=76, spanne_tan=2.9, einzelorthos=8, einzelorthos_gesamt=28, spanne_tan_orthos=0.05))
pruef("aehnlicher Blickhoehe" in t2 and "68 Kameras im Bild ohne Ortho" in t2, f"sichtbare Fotos mit kleiner Blickspanne -> Ursache benannt: '{t2[-160:]}'")
t3 = meld(dict(kameras_zone=100, kameras_im_bild=76, spanne_tan=2.9, einzelorthos=1, einzelorthos_gesamt=28, spanne_tan_orthos=0.0), fotos=2)
pruef("Kamerawahl pruefen" in t3, "kaum Einzelorthos trotz vieler Kameras -> weiter 'Kamerawahl pruefen'")

print("test_kamera_baender: " + ("ALLE OK" if not fehler else f"{len(fehler)} FEHLER"))
sys.exit(1 if fehler else 0)
