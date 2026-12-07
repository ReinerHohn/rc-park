#!/usr/bin/env python3
"""test_absatz_je_wand.py - synthetischer Test (07.12.2026, Befund ABW109 Schwabentor-1122: Absatz mit EINER Bruchstelle z 28,5 fuer alle Waende lag
0,7-1,0 m ueber den Gesims-Oberkanten (f00 27,82 / f01 27,48 / f03 27,65) und stufte auch Waende, deren Kanten-Sweep keinen Ruecksprung zeigt (f01);
Finder 45,6 -> 55,7 (ABW107) / 59,4 (ABW108)). Prueft turm_vektor.absatz_je_wand / ecken_bei / wand_teil / abschnitt_korrekturen:
  (1) Bruchstelle je Wand = Gesims-Oberkante DIESER Wand (linien_auto), nicht ein gemeinsames z;
  (2) gestuft nur, wenn Silhouette (wandecken_profil) UND Kanten-Sweep (Hoehenband-Modi) einig nach innen springen; sonst lotrecht + 'strittig';
  (3) gleichmaessiger Anzug -> keine Stufe ('anzug' oder 'lotrecht'); Wand ohne Gesimskante -> nicht gestuft ('strittig').
Synthetisch, < 5 s, ohne Daten. Aufruf: python tools/test_absatz_je_wand.py   rc 0 = alle ok."""
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import turm_vektor as TV

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text)
    if not ok: F.append(text)

H = 5.0; ZK = 34.0
NW = {"f00": [0.0, -1.0], "f01": [1.0, 0.0], "f02": [0.0, 1.0], "f03": [-1.0, 0.0]}     # Umlauf ccw: -y, +x, +y, -x; Ecke k = Wand k / Wand k+1
UM = ["f00", "f01", "f02", "f03"]
RNG = np.random.default_rng(3)


def massliste():
    W = [dict(fassade=f, n=NW[f], o=(H * np.array(NW[f])).tolist(), w=0.0, c=H) for f in UM]
    T = dict(umlauf=UM, waende=W, wandkopf=dict(z=ZK))
    T["ecken"] = TV.ecken_mit_absatz(T, {}).round(4).tolist()
    return T


def lage(f, z, stufe, anzug):
    """Wandlage entlang der Aussennormalen (0 = Ebene) einer Wand auf Hoehe z."""
    zb, r = stufe.get(f, (None, 0.0))
    return (r if zb is not None and z > zb else 0.0) + anzug.get(f, 0.0) * (z - 17.0)


def profil(T, sil_stufe, anzug, rausch=0.012):
    """Silhouetten-Kantenprofil je Ecke [[z, x, y, fotos, rest]] (0,5-m-Baender); Ecke k = Schnitt der verschobenen Ebenen Wand k / Wand k+1."""
    PR = []
    for k in range(4):
        a, b = UM[k], UM[(k + 1) % 4]; pr = []
        for z in np.arange(5.25, ZK - 0.5, 0.5):
            P = TV.ecken_mit_absatz(T, {a: lage(a, z, sil_stufe, anzug), b: lage(b, z, sil_stufe, anzug)})[k] + RNG.normal(0, rausch, 2)
            pr.append([float(z), float(P[0]), float(P[1]), 60, 0.03])
        PR.append(pr)
    return dict(wandecken_profil=PR)


def sweep(sw_stufe, anzug, h=0.45, rausch=0.03):
    """wandlage_fotokanten.json: je Wand Hoehenband-Modi (z, w) auf 0,04-m-Raster (wie ebene_aus_sweep)."""
    W = []
    for f in UM:
        z = np.arange(1.0, ZK, h); w = np.array([lage(f, zz, sw_stufe, anzug) for zz in z]) - 0.3 + RNG.normal(0, rausch, len(z))
        W.append(dict(fassade=f, anzug=dict(modi=[[round(float(a), 2), round(float(np.round(b / 0.04) * 0.04), 3)] for a, b in zip(z, w)])))
    return dict(waende=W)


def linien(gesims):
    return dict(fassaden={f: dict(zone=[-H, H, 0.0, ZK], bauteile=[dict(typ="gesims", z0=g[0], z1=g[1], fotos=30)], kanten=[]) for f, g in gesims.items()})


def main():
    T = massliste()
    GES = {"f00": (27.5, 27.8), "f01": (27.0, 27.5), "f02": (26.8, 27.6), "f03": (27.2, 27.6)}
    # ---- 1. f00 / f01 springen je an IHRER Gesims-Oberkante (Silhouette und Sweep einig); f02: nur die Silhouette springt (Sweep flach, wie Schwabentor f01)
    #         -> strittig, lotrecht; f03: lotrecht in beiden
    st = {"f00": (27.8, -0.30), "f01": (27.5, -0.25), "f02": (27.6, -0.30)}
    sw = {"f00": (27.8, -0.30), "f01": (27.5, -0.25)}
    AB = TV.absatz_je_wand(T, profil(T, st, {}), linien(GES), sweep(sw, {}), z_kopf=ZK)
    S = {b["fassade"]: b for b in AB["bewertung"]}
    print("   " + "; ".join(f"{f}: {b['status']} ({b.get('grund')})" for f, b in S.items()))
    pruef(AB.get("gueltig"), f"Absatz gueltig ({AB.get('grund')})")
    pruef(S["f00"]["status"] == "gestuft" and S["f01"]["status"] == "gestuft", f"f00/f01 gestuft (Silhouette + Sweep einig): {S['f00']['status']}/{S['f01']['status']}")
    pruef(S["f02"]["status"] == "strittig" and "f02" not in AB["waende"], f"f02 nur Silhouette -> strittig, nicht gestuft: {S['f02']['status']}")
    pruef(S["f03"]["status"] == "lotrecht" and "f03" not in AB["waende"], f"f03 ohne Ruecksprung -> lotrecht: {S['f03']['status']}")
    Wd = AB.get("waende") or {}
    pruef(abs(Wd.get("f00", {}).get("z", 0) - 27.8) < 1e-6 and abs(Wd.get("f01", {}).get("z", 0) - 27.5) < 1e-6,
          f"Bruchstelle je Wand = eigene Gesims-Oberkante: f00 {Wd.get('f00', {}).get('z')} (27,8), f01 {Wd.get('f01', {}).get('z')} (27,5)")
    pruef(all(abs(Wd.get(f, {}).get("ruecksprung_m", 0) - r) <= 0.06 for f, r in (("f00", -0.30), ("f01", -0.25))),
          f"Ruecksprung f00 {Wd.get('f00', {}).get('ruecksprung_m')} (-0,30), f01 {Wd.get('f01', {}).get('ruecksprung_m')} (-0,25)")
    # Bau: zwischen den beiden Bruchstellen ist nur f01 zurueck, darueber beide; Koerper ein Stueck
    if AB.get("gueltig"):
        T["absatz"] = AB; K = TV.wand_teil(T); A0 = (2 * H) ** 2
        r0, r1 = Wd["f00"]["ruecksprung_m"], Wd["f01"]["ruecksprung_m"]
        a_mid, a_oben, a_unten = K.slice(27.65).area(), K.slice(30.0).area(), K.slice(20.0).area()
        pruef(abs(a_unten - A0) < 0.02, f"Schnitt z 20 = lotrecht unten {a_unten:.2f} m2 ({A0:.2f})")
        pruef(abs(a_mid - 2 * H * (2 * H + r1)) < 0.02, f"Schnitt z 27,65 (zwischen den Bruchstellen): nur f01 zurueck {a_mid:.2f} m2 ({2 * H * (2 * H + r1):.2f})")
        pruef(abs(a_oben - (2 * H + r0) * (2 * H + r1)) < 0.02, f"Schnitt z 30: f00 und f01 zurueck {a_oben:.2f} m2 ({(2 * H + r0) * (2 * H + r1):.2f})")
        pruef(len(K.decompose()) == 1, "Turmkoerper ein Stueck")
        e_mid = np.asarray(TV.ecken_bei(T, 27.65)); e_ob = np.asarray(TV.ecken_bei(T, ZK))
        pruef(np.allclose(TV.ecken_bei(T, 20.0), T["ecken"]) and np.allclose(e_ob, AB["ecken_oben"]) and abs(e_mid[:, 0].max() - (H + r1)) < 1e-3 and abs(e_mid[:, 1].min() + H) < 1e-3,
              "ecken_bei: unten Ebenenschnitt, zwischen den Bruchstellen nur f01 versetzt, Kopf = obere Ecken")
        ka = {x["fassade"]: x for x in TV.abschnitt_korrekturen(T)}
        pruef(set(ka) == {"f00", "f01"} and abs(ka["f00"]["z0"] - 27.8) < 1e-6 and abs(ka["f01"]["z0"] - 27.5) < 1e-6,
              f"Abschnitt-Korrekturen je Wand ab eigener Bruchstelle: {[(f, x['z0']) for f, x in ka.items()]}")
    # ---- 2. Gleichmaessiger Anzug (Silhouette und Sweep linear, 0,03 m/m < wandlage_fotokanten.ANZUG_MAX -> zwischen den Fenstern ~0,13 m) -> keine Stufe
    T2 = massliste(); az = {f: -0.03 for f in UM}
    A2 = TV.absatz_je_wand(T2, profil(T2, {}, az), linien(GES), sweep({}, az), z_kopf=ZK)
    pruef(not A2.get("gueltig") and all(b["status"] in ("anzug", "lotrecht") for b in A2["bewertung"]),
          f"ROT-Probe Anzug -> keine Stufe: {[(b['fassade'], b['status']) for b in A2['bewertung']]}")
    # ---- 3. Wand ohne Gesimskante -> nicht gestuft (Bruchstelle nicht gebunden), auch wenn beide Quellen springen
    T3 = massliste(); st3 = {f: (27.6, -0.3) for f in UM}
    G3 = {f: g for f, g in GES.items() if f != "f02"}; G3 = {f: (27.3, 27.6) for f in G3}
    A3 = TV.absatz_je_wand(T3, profil(T3, st3, {}), linien(G3), sweep(st3, {}), z_kopf=ZK)
    S3 = {b["fassade"]: b for b in A3["bewertung"]}
    pruef(S3["f02"]["status"] == "strittig" and "f02" not in (A3.get("waende") or {}) and all(S3[f]["status"] == "gestuft" for f in ("f00", "f01", "f03")),
          f"ohne Gesimskante: f02 {S3['f02']['status']} (nicht gestuft), andere {[S3[f]['status'] for f in ('f00', 'f01', 'f03')]}")
    # ---- 4. Silhouette springt 0,9 m UEBER der Gesims-Oberkante (Schwabentor-Lage), Sweep flach -> keine Wand gestuft
    T4 = massliste(); st4 = {f: (28.5, -0.25) for f in UM}
    A4 = TV.absatz_je_wand(T4, profil(T4, st4, {}), linien(GES), sweep({}, {}), z_kopf=ZK)
    pruef(not A4.get("gueltig"), f"Silhouette-Stufe ueber dem Gesims ohne Sweep-Beleg -> nicht gestuft: {[(b['fassade'], b['status']) for b in A4['bewertung']]}")
    eb = [x for b in A4["bewertung"] for x in (b.get("silhouette_eigene_bruchstelle") or []) if x]
    pruef(len(eb) == 8 and all(abs(x["z"] - 28.5) <= 0.5 for x in eb), f"Bericht: eigene Silhouetten-Bruchstelle je Ecke ~28,5: {[x['z'] for x in eb]}")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
