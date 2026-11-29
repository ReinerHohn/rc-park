#!/usr/bin/env python3
"""test_grundkoerper_fotokanten.py - fester synthetischer Test (29.11.2026, Spec H0 R3 'Grundkoerper aus Fotokanten', Randfaelle E1/E2) fuer
tools/grundkoerper_fotokanten.py, den Verbraucher dach_bauen.grundriss_aus_fotokanten und bauteile.korrekturen_aus_json ('im_grundkoerper').
Wahre Waende: Rechteck x +-5, y +-4, z 0..10 (Testgeometrie, kein Objektmass). Der LoD2-Grundriss ist ABSICHTLICH um 1,5 Grad verdreht und 0,25/-0,15 m versetzt.
Fotokanten-Sweep synthetisch auf den WAHREN Waenden (Rauschen 3 cm, 30 Referenzfotos).
  A Grundriss folgt den Fotokanten: Ecken = Schnitt der Foto-Wandebenen (<= 5 cm von der wahren Ecke), Richtung gegen LoD2 ~1,5 Grad gemessen, nicht LoD2.
  B Wand f01 ohne belastbare Fotokanten (120 Punkte): 'nicht belegt', Linie = LoD2-Ebene (Veto-Rueckhalt), Beleg 'ohne Fotomass' -> Quellen-Waechter ROT fuer genau
    diese Wand, Hauptbeleg 'Grundriss Teil 0' GRUEN (Quelle Fotokanten, nicht umbenannt: die Masse kommen aus dem Sweep).
  C LoD2-Fassade f00 1,5 m neben der wahren Wand: Ecke > Veto-Grenze -> rc 5 'konflikt_foto_lod2', die Waende der Ecke NICHT aus Fotos gebaut und NICHT still verschoben.
  D Wandhoehe aus Fotokanten (traufe_foto) gegen LoD2/Wolke nur Gegenprobe: Abweichung wird gemeldet, Grundriss/rc bleiben gleich.
  E1 Fotohaelften uneinig (gerade Referenzen 0,22 m vor den ungeraden - Lage-Guard allein sieht es nicht): 'nicht belegt' mit Ursache, nie gemittelt.
  F Generator: dach_bauen.grundriss_aus_fotokanten liefert das Fotopolygon (GRUNDKOERPER_LOD2=1 = alter Weg); bauteile.korrekturen_aus_json traegt eine
    'wandversatz'-Scheibe mit 'im_grundkoerper' nicht noch einmal ab (ohne Marke / mit GRUNDKOERPER_LOD2=1 wie bisher).
Laeuft mit ~/.venvs/rcpark (manifold3d). < 15 s."""
import os, sys, json, subprocess
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner

fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)

WAHR = np.array([[5.0, -4.0], [5.0, 4.0], [-5.0, 4.0], [-5.0, -4.0]])            # ccw; Kante i: f00 (+x), f03 (+y), f01 (-x), f02 (-y)
KANTE_ID = ["f00", "f03", "f01", "f02"]


def lod2_ring(winkel=1.5, versatz=(0.25, -0.15), f00_aussen=0.0):
    a = np.radians(winkel); R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]); P = WAHR @ R.T + np.array(versatz)
    if f00_aussen:                                                                   # nur die f00-Kante nach aussen schieben
        t = P[1] - P[0]; n = np.array([t[1], -t[0]]) / np.linalg.norm(t); P[0] += f00_aussen * n; P[1] += f00_aussen * n
    return P


def aufbauen(T, ring, schwach=("f01",), uneinig=(), rng=None):
    rng = rng or np.random.default_rng(3)
    OB = os.path.join(T, "obj"); A = os.path.join(OB, "audit"); EB = os.path.join(T, "ebenen"); FO = os.path.join(T, "fassade")
    for p_ in (A, EB, FO, os.path.join(OB, "messprotokoll")): os.makedirs(p_, exist_ok=True)
    json.dump(dict(name="test"), open(os.path.join(OB, "objekt.json"), "w"))
    json.dump(dict(transformation=dict(gps_ehrlich=dict(mass_sd_rel=0.02, dreh_sd_grad=1.1))), open(os.path.join(OB, "messprotokoll", "SFM-AUSRICHTUNG-obj.json"), "w"))
    FA = []; EBN = []
    for i, fid in enumerate(KANTE_ID):
        a, b = ring[i], ring[(i + 1) % 4]; t = (b - a) / np.linalg.norm(b - a); n = np.array([t[1], -t[0]]); d = np.array([-n[1], n[0]]); o = 0.5 * (a + b)
        L = float(np.linalg.norm(b - a)); FA.append(dict(id=fid, o=o.tolist(), d=d.tolist(), n=n.tolist(), u=[-L / 2, L / 2], z=[0.0, 10.0]))
        wa, wb = WAHR[i], WAHR[(i + 1) % 4]; tw = (wb - wa) / np.linalg.norm(wb - wa); nw = np.array([tw[1], -tw[0]])
        N = 120 if fid in schwach else 4000
        s = rng.uniform(0.1, np.linalg.norm(wb - wa) - 0.1, N); z = rng.uniform(0.0, 10.0, N); ref = rng.integers(0, 30, N)
        XY = wa + s[:, None] * tw + rng.normal(0, 0.03, N)[:, None] * nw
        if fid in uneinig: XY += np.where(ref % 2 == 0, 0.22, 0.0)[:, None] * nw
        P = np.c_[XY, z].astype(np.float32); sw = os.path.join(EB, f"{fid}_wand", "sweep.npz"); os.makedirs(os.path.dirname(sw), exist_ok=True)
        np.savez(sw, P=P, s=np.full(N, 0.8, np.float32), ref=ref, fotos=np.array([f"F{k:02d}.jpg" for k in range(30)]))
        w_ = float(np.median((XY - o) @ n))
        EBN.append(dict(id=f"{fid}_wand", art="wand", fassade=fid, o=o.tolist(), d=d.tolist(), n=n.tolist(), w=0.0, neigung=None, zone=[-L / 2 + 0.2, L / 2 - 0.2, 0.0, 10.0],
                        band=0.5, w_such=round(w_, 2), w_quelle="fassade_tiefe", sweep=sw, punkte=N, auf_ebene_anteil=0.8))
    json.dump(dict(fassaden=FA), open(os.path.join(FO, "fassaden.json"), "w")); json.dump(dict(ebenen=EBN), open(os.path.join(EB, "ebenen.json"), "w"))
    json.dump(dict(ring=ring.tolist(), teil=0, lod2_id="TEST"), open(os.path.join(T, "ring.json"), "w"))
    # Wandhoehe: traufe_foto je Seite (dach_profil-Rahmen d=(0,1), n=(1,0)); -d = f02 absichtlich 4 m zu tief (nur melden)
    json.dump(dict(d=[0.0, 1.0], n=[1.0, 0.0], traufe_foto=dict(seiten={"+n": dict(gueltig=True, z_wand=9.9, fotos=40), "-n": dict(gueltig=True, z_wand=9.95, fotos=40),
                                                                         "+d": dict(gueltig=True, z_wand=10.05, fotos=40), "-d": dict(gueltig=True, z_wand=6.0, fotos=40)})),
              open(os.path.join(A, "dach_profil.json"), "w"))
    json.dump(dict(traufe=dict(tol_m=0.5, waende=[dict(id=f"w0{k}", z_ende=10.0) for k in range(4)]), schwellen_herleitung=[dict(name="TOL_TRAUFE", quelle="Test")]),
              open(os.path.join(A, "massstab_hoehe.json"), "w"))
    json.dump(dict(korrekturen=[dict(id="wl_f00", art="wandversatz", fassade="f00", angenommen=True, quelle="tools/wandlage_fotokanten.py", w_soll=-0.2, w_ist=0.0)]),
              open(os.path.join(A, "schleife_korrekturen.json"), "w"))
    return OB, EB, FO


def lauf(T, OB, EB, FO, *extra):
    r = subprocess.run([sys.executable, "-I", os.path.join(H, "grundkoerper_fotokanten.py"), os.path.join(OB, "objekt.json"), EB, "--fassade", FO,
                        "--lod2_ring", os.path.join(T, "ring.json")] + list(extra), capture_output=True, text=True)
    p = os.path.join(OB, "audit", "grundkoerper_fotokanten.json")
    return r, (json.load(open(p)) if os.path.exists(p) else None)


T = temp_ordner("test_grundkoerper_")
import quellen_waechter as QW

# ---------------- A + B + D: verdrehter/versetzter LoD2, f01 schwach
TA = os.path.join(T, "a"); ringA = lod2_ring(); OB, EB, FO = aufbauen(TA, ringA)
r, G = lauf(TA, OB, EB, FO)
pruef(r.returncode == 2 and G is not None, f"A/B rc 2 (eine Wand nicht belegt) und Audit geschrieben: rc {r.returncode} {r.stderr[-300:]}")
if G:
    W = {w_["fassade"]: w_ for w_ in G["waende"]}
    pruef(sorted(G["waende_foto"]) == ["f00", "f02", "f03"] and G["waende_nicht_belegt"] == ["f01"], f"A/B Waende aus Fotos {G['waende_foto']}, nicht belegt {G['waende_nicht_belegt']}")
    rg = W["f00"].get("linie", {}).get("richtung_grad")
    pruef(rg is not None and abs(abs(rg) - 1.5) <= 0.2, f"A Richtung f00 gegen LoD2 aus Fotokanten gemessen ({rg} Grad, wahr 1,5) - nicht LoD2-Richtung")
    E = {x["ecke"]: x for x in G["ecken"]}; wahr = {"f00/f03": WAHR[1], "f02/f00": WAHR[0]}
    for k, wp in wahr.items():
        x = E.get(k); dd = None if x is None else float(np.linalg.norm(np.array(x["foto_uv"]) - wp))
        pruef(x is not None and dd <= 0.05 and x["quelle"] == "Fotokanten (beide Waende)" and x["urteil"] == "vereinbar",
              f"A Ecke {k} = Schnitt der Foto-Wandebenen, {dd if dd is None else round(dd, 3)} m von der wahren Ecke (LoD2-Ecke {x and x['abstand_m']} m weg, Grenze {x and x['veto_grenze_m']})")
    x = E.get("f03/f01"); l01 = np.array(FO and json.load(open(os.path.join(FO, "fassaden.json")))["fassaden"][2]["o"]); n01 = np.array(json.load(open(os.path.join(FO, "fassaden.json")))["fassaden"][2]["n"])
    pruef(x is not None and abs(float((np.array(x["foto_uv"]) - l01) @ n01)) <= 2e-3 and x["quelle"] == "Fotokante + LoD2-Rueckhalt",
          f"B Ecke f03/f01 liegt auf der LoD2-Ebene von f01 (Veto-Rueckhalt), Quelle '{x and x['quelle']}'")
    pruef("Lage nicht belastbar" in W["f01"]["grund"], f"B Grund f01: {W['f01']['grund'][:120]}")
    sh = [h_ for h_ in G["schwellen_herleitung"] if h_["name"] == "VETO_GRENZE_ECKE"]
    pruef(len(sh) == 4 and all("sigma_foto" in h_["quelle"] and "GPS" in h_["quelle"] for h_ in sh), f"Veto-Grenze je Ecke mit Herleitung (Foto, LoD2, Rahmen aus GPS): {len(sh)} Eintraege")
    hd = {f: W[f].get("hoehe", {}) for f in W}
    pruef(hd["f02"].get("urteil", "").startswith("konflikt") and hd["f00"].get("urteil") == "vereinbar" and W["f02"]["belegt"],
          f"D Wandhoehe nur Gegenprobe: f02 {hd['f02'].get('z_wand_foto')} gegen LoD2 {hd['f02'].get('z_lod2')} gemeldet ({hd['f02'].get('urteil')}), Wand bleibt aus Fotos")
    # Generator-Verbraucher + Quellen-Waechter
    try:
        import dach_bauen
        fb = dach_bauen.grundriss_aus_fotokanten(OB, "TEST", 0)
    except Exception as x_: fb = None; print("   ", type(x_).__name__, x_)
    pruef(fb is not None and np.allclose(fb[0], np.array(G["polygon_uv"])), "F dach_bauen.grundriss_aus_fotokanten liefert das Fotopolygon")
    if fb:
        haupt = [b_ for b_ in fb[1] if b_["element"] == "Grundriss Teil 0"]; nb = [b_ for b_ in fb[1] if "Wand f01" in b_["element"]]
        pruef(len(haupt) == 1 and QW.pruefe_eintrag(haupt[0]) is None and "Fotokanten" in haupt[0]["quelle"], f"B Waechter: Hauptbeleg gruen ({haupt and haupt[0]['quelle'][:90]})")
        pruef(len(nb) == 1 and QW.pruefe_eintrag(nb[0]) is not None, f"B Waechter: Wand f01 rot ({nb and QW.pruefe_eintrag(nb[0])})")
        os.environ["GRUNDKOERPER_LOD2"] = "1"; alt = dach_bauen.grundriss_aus_fotokanten(OB, "TEST", 0); del os.environ["GRUNDKOERPER_LOD2"]
        pruef(alt is None, "F GRUNDKOERPER_LOD2=1 -> alter Weg (None)")
    # wandversatz-Scheibe der aus Fotos gebauten Wand f00 wird nicht noch einmal abgetragen
    KO = json.load(open(os.path.join(OB, "audit", "schleife_korrekturen.json")))["korrekturen"]
    pruef(KO[0].get("im_grundkoerper") is True, "F wandversatz-Scheibe f00 als 'im_grundkoerper' markiert")
    try:
        from manifold3d import Manifold as M, CrossSection
        import bauteile
        F0 = json.load(open(os.path.join(FO, "fassaden.json")))["fassaden"][0]
        k0 = M.extrude(CrossSection([np.array(G["polygon_uv"]).tolist()]), 10.0); v0 = k0.volume()
        kp = os.path.join(T, "ko.json"); K_ = dict(KO[0], o=F0["o"], d=F0["d"], n=F0["n"], u0=-5.0, u1=5.0, z0=-0.05, z1=10.0, w_ist=0.0, w_soll=-0.2)
        json.dump(dict(korrekturen=[K_]), open(kp, "w")); k1, _ = bauteile.korrekturen_aus_json(k0, kp, art="wandversatz")
        json.dump(dict(korrekturen=[dict(K_, im_grundkoerper=False)]), open(kp, "w")); k2, _ = bauteile.korrekturen_aus_json(k0, kp, art="wandversatz")
        os.environ["GRUNDKOERPER_LOD2"] = "1"; json.dump(dict(korrekturen=[K_]), open(kp, "w")); k3, _ = bauteile.korrekturen_aus_json(k0, kp, art="wandversatz"); del os.environ["GRUNDKOERPER_LOD2"]
        pruef(abs(k1.volume() - v0) < 1e-6 and k2.volume() < v0 - 0.1 and k3.volume() < v0 - 0.1,
              f"F korrekturen_aus_json: markiert {k1.volume() - v0:+.3f} m3 (nichts doppelt), ohne Marke {k2.volume() - v0:+.2f}, GRUNDKOERPER_LOD2=1 {k3.volume() - v0:+.2f}")
    except ImportError as x_: pruef(False, f"F manifold3d fehlt ({x_}) - Test mit ~/.venvs/rcpark starten")

# ---------------- C: LoD2-Fassade f00 1,5 m daneben -> konflikt_foto_lod2, Veto blockiert, nichts still verschoben
TC = os.path.join(T, "c"); ringC = lod2_ring(f00_aussen=1.5); OB, EB, FO = aufbauen(TC, ringC, schwach=())
r, G = lauf(TC, OB, EB, FO)
pruef(r.returncode == 5 and G is not None and "konflikt_foto_lod2" in r.stdout, f"C rc 5 konflikt_foto_lod2 im Kettenlog: rc {r.returncode}")
if G:
    E = {x["ecke"]: x for x in G["ecken"]}; W = {w_["fassade"]: w_ for w_ in G["waende"]}
    pruef(E["f02/f00"]["urteil"] == "konflikt_foto_lod2" and E["f00/f03"]["urteil"] == "konflikt_foto_lod2" and E["f02/f00"]["abstand_m"] > E["f02/f00"]["veto_grenze_m"],
          f"C Ecken an f00 rot: {E['f02/f00']['abstand_m']} m > Grenze {E['f02/f00']['veto_grenze_m']} m")
    pruef(not W["f00"]["belegt"] and W["f00"].get("veto") and "f00" not in G["waende_foto"], f"C f00 nicht aus Fotos gebaut (Veto): {W['f00']['grund'][:100]}")
    F0 = json.load(open(os.path.join(FO, "fassaden.json")))["fassaden"][0]; EB_ = {x["ecke"]: x for x in (G.get("ecken_bau") or [])}
    on = [abs(float((np.array(EB_[k]["foto_uv"]) - np.array(F0["o"])) @ np.array(F0["n"]))) for k in ("f02/f00", "f00/f03") if k in EB_] or [99.0]
    pruef(max(on) <= 2e-3 and [x["foto_uv"] for x in G["ecken_bau"]] == G["polygon_uv"], f"C kein stilles Verschieben: Bau-Ecken an f00 liegen auf der LoD2-Ebene (Abstand {max(on):.2e}), die Fotolage steht nur im Audit (Ursache klaeren)")

# ---------------- E1: Fotohaelften uneinig
TE = os.path.join(T, "e"); OB, EB, FO = aufbauen(TE, lod2_ring(), schwach=(), uneinig=("f03",))
r, G = lauf(TE, OB, EB, FO)
if G:
    W = {w_["fassade"]: w_ for w_ in G["waende"]}
    pruef(not W["f03"]["belegt"] and "Fotohaelften uneinig" in W["f03"]["grund"] and r.returncode == 2,
          f"E1 f03 Fotos uneinig -> nicht belegt mit Ursache: {W['f03']['grund'][:140]}")
else: pruef(False, f"E1 kein Audit (rc {r.returncode}) {r.stdout[-200:]}")

# ---------------- ohne ebenen.json -> rc 3, alte Datei weg, Marken entfernt
os.remove(os.path.join(EB, "ebenen.json")); r, G = lauf(TE, OB, EB, FO)
pruef(r.returncode == 3 and G is None, f"ohne ebenen.json rc 3, kein Altstand: rc {r.returncode}")

print("ERGEBNIS:", "OK" if not fehler else f"{len(fehler)} FEHLER"); sys.exit(1 if fehler else 0)
