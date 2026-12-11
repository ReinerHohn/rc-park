#!/usr/bin/env python3
"""test_wandanzug.py - WANDANZUG je Seite (11.12.2026, Befunde ABW65/KET126/ABW107/ABW108/TOR102/TOR123/KET104, audit/wandebenen_abgleich.json):
turm_vektor baute je Seite EINE lotrechte Wand, die Fotokanten zeigen einen Anzug w(z) = a + c_z (z - z_ref) -> oben (Uhr/Galerie/Umgang) bis 0,2 m Versatz.
Synthetischer Turm 10 x 10 m, Wandkopf 36 m, Wand 'N' mit Anzug: w(0) = 0, w(35) = -0,2 (c_z = -0,2/35). Prueft:
  (1) Massliste-Guard: gemessener Anzug gilt; Hub unter Druckmindestmass / zu wenig Baender / Wand nicht belastbar / RCPARK_WANDANZUG=0 -> lotrecht (nie erfinden).
  (2) Koerper: wand_teil folgt der geneigten Ebene (Punkt 0,1 m innen bei z 35 liegt AUSSERHALB, bei z 1 innerhalb), lotrecht ohne Anzug.
  (3) Anbauteile: bauteile.wandversatz_fassade MIT Hoehe liest die Korrektur 'wandanzug' (z 35 -> -0,2), ohne Hoehe unveraendert; Absatz je Wand addiert sich;
      wand_hoehenbaender teilt die geneigte Wand in Baender <= WANDANZUG_BAND_M; wandversatz_tiefste = tiefste Lage; RCPARK_WANDANZUG=0 -> alter Wert.
  (4) Dach: ecken_bei(T, Wandkopf) folgt dem Anzug (Traufkasten sitzt auf der geneigten Wand).
Rot vor dem Fix (turm_vektor ohne anzug_pruefen/wand_w, bauteile ohne 'wandanzug')."""
import os, sys, json, tempfile
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
import turm_vektor as TV
import bauteile as B

F = []
def pruefe(ok, text):
    print(("ok   " if ok else "FEHLER ") + text)
    if not ok: F.append(text)

C_Z = -0.2 / 35.0
AZ = dict(a=C_Z * 17.5, c_z=C_Z, z_ref=17.5, baender=40, spanne=34.0, resid=0.03, hub_m=-0.2)   # w(17,5) = -0,1 -> w(0) = 0, w(35) = -0,2


def wand(f, n, o, w=0.0):
    n = np.asarray(n, float); o = np.asarray(o, float)
    return dict(fassade=f, id=f + "_wand", n=n.tolist(), o=o.tolist(), w=w, c=float(n @ o + w), z_oben=36.0, belastbar=True, grund=None)


def turm(anzug=True):
    W = [wand("N", [0, 1], [0, 5]), wand("W", [-1, 0], [-5, 0]), wand("S", [0, -1], [0, -5]), wand("O", [1, 0], [5, 0])]
    for w in W: w["anzug"] = TV.anzug_pruefen(AZ if (anzug and w["fassade"] == "N") else dict(a=0.0, c_z=0.0005, z_ref=17.5, baender=40, spanne=34.0, resid=0.02), w)
    W.sort(key=lambda w: np.arctan2(w["n"][1], w["n"][0]))
    T = dict(waende=W, umlauf=[w["fassade"] for w in W], wandkopf=dict(z=36.0), gueltig=True)
    T["ecken"] = [[round(float(p[0]), 4), round(float(p[1]), 4)] for p in (TV._schnitt(a, b) for a, b in zip(W, W[1:] + W[:1]))]
    return T


def main():
    os.environ.pop("RCPARK_WANDANZUG", None)
    T = turm()
    N = [w for w in T["waende"] if w["fassade"] == "N"][0]; O = [w for w in T["waende"] if w["fassade"] == "O"][0]
    # (1) Guard
    pruefe(N["anzug"]["gilt"], f"Anzug Nord gilt (Grund {N['anzug'].get('grund')})")
    pruefe(not O["anzug"]["gilt"] and "Hub" in str(O["anzug"]["grund"]), f"Ost c_z 0,0005 -> Hub 0,018 m < Druckmindestmass -> lotrecht ({O['anzug'].get('grund')})")
    pruefe(not TV.anzug_pruefen(dict(AZ, baender=3), N)["gilt"], "nur 3 Hoehenbaender -> lotrecht")
    pruefe(not TV.anzug_pruefen(AZ, dict(N, belastbar=False, grund="x"))["gilt"], "Wand nicht belastbar -> lotrecht")
    pruefe(not TV.anzug_pruefen(dict(grund="Restfehler"), N)["gilt"], "kein Anzug gemessen -> lotrecht (nichts erfunden)")
    os.environ["RCPARK_WANDANZUG"] = "0"; pruefe(not TV.anzug_pruefen(AZ, N)["gilt"], "RCPARK_WANDANZUG=0 -> lotrecht (alter Stand)"); os.environ.pop("RCPARK_WANDANZUG")
    pruefe(abs(TV.wand_w(N, 35.0) + 0.2) < 1e-6 and abs(TV.wand_w(N, 0.0)) < 1e-6, f"wand_w Nord z 0 / 35 = {TV.wand_w(N, 0.0):+.3f} / {TV.wand_w(N, 35.0):+.3f} (0 / -0,2)")
    # (4) Ecken je Hoehe
    E35 = np.asarray(TV.ecken_bei(T, 35.0)); ymax = float(E35[:, 1].max())
    pruefe(abs(ymax - 4.8) < 1e-3, f"ecken_bei z 35: Nordwand y {ymax:.3f} (4,8 = 5 - 0,2)")
    pruefe(np.allclose(np.asarray(TV.ecken_bei(T, 0.0)), np.asarray(T["ecken"]), atol=1e-4), "ecken_bei z 0 = lotrechte Ecken")
    T0 = turm(anzug=False); pruefe(TV.ecken_bei(T0, 35.0) == T0["ecken"], "ohne Anzug: ecken_bei unveraendert (bitgleich)")
    # (2) Koerper
    K = TV.wand_teil(T); K0 = TV.wand_teil(T0)
    def drin(M_, p):
        from manifold3d import Manifold as M
        return (M_ ^ M.cube([0.02, 0.02, 0.02], True).translate(p)).volume() > 1e-7
    pruefe(not drin(K, [0.0, 4.88, 35.0]), "Koerper mit Anzug: y 4,88 bei z 35 liegt AUSSERHALB (Wand bei 4,80)")
    pruefe(drin(K, [0.0, 4.88, 1.0]), "Koerper mit Anzug: y 4,88 bei z 1 innerhalb (Wand bei 4,994)")
    pruefe(drin(K0, [0.0, 4.88, 35.0]), "Koerper ohne Anzug: lotrecht (y 4,88 bei z 35 innen)")
    pruefe(K.genus() == 0 and abs(K.bounding_box()[5] - 36.0) < 1e-3, f"Koerper ein Stueck bis Wandkopf (genus {K.genus()}, z max {K.bounding_box()[5]:.3f})")
    # (3) Anbauteile ueber schleife_korrekturen.json
    d = tempfile.mkdtemp(); kp = os.path.join(d, "schleife_korrekturen.json")
    KK = [dict(id="wl_N", art="wandversatz", fassade="N", o=[0, 5], d=[1, 0], n=[0, 1], w_soll=0.0, w_ist=0.0, u0=-6, u1=6, z0=-0.05, z1=36, angenommen=True)] + TV.anzug_korrekturen(T)
    json.dump(dict(korrekturen=KK), open(kp, "w"))
    pruefe(len(TV.anzug_korrekturen(T)) == 1, f"anzug_korrekturen: genau 1 Eintrag (Nord), {len(TV.anzug_korrekturen(T))}")
    w35 = B.wandversatz_fassade(kp, [0.0, 5.0], [0, 1], z=(34.5, 35.5)); w_oz = B.wandversatz_fassade(kp, [0.0, 5.0], [0, 1])
    pruefe(abs(w35 + 0.2) < 1e-3, f"wandversatz_fassade Nord MIT Hoehe z 35 = {w35:+.3f} (-0,2: Uhr/Galerie/Umgang folgen)")
    pruefe(abs(w_oz) < 1e-9, f"ohne Hoehe unveraendert {w_oz:+.3f}")
    pruefe(abs(B.wandversatz_fassade(kp, [3.0, 5.1], [0, 1], z=(35, 35)) - (-0.2 - 0.1)) < 1e-3, "anderer Bezugspunkt (0,1 vor der Wand): Versatz relativ zum Abfragepunkt")
    pruefe(abs(B.wandversatz_tiefste(kp, [0.0, 5.0], [0, 1]) - TV.wand_w(N, 36.0)) < 1e-3, f"wandversatz_tiefste = Wandkopf-Lage {TV.wand_w(N, 36.0):+.3f}")
    BD = B.wand_hoehenbaender(kp, [0.0, 5.0], [0, 1], 0.0, 36.0)
    sp = max(abs(C_Z) * (b - a) for a, b in BD)
    pruefe(len(BD) > 1 and sp <= TV.WANDANZUG_BAND_M + 1e-9, f"wand_hoehenbaender: {len(BD)} Baender, groesster Sprung {sp:.3f} <= {TV.WANDANZUG_BAND_M}")
    pruefe(abs(B.wandversatz_fassade(kp, [0.0, -5.0], [0, -1], z=(35, 35))) < 1e-9, "Suedwand ohne Anzug: 0")
    # Absatz je Wand addiert sich zum Anzug
    KA = KK + [dict(id="ab_N", art="wandversatz_abschnitt", fassade="N", o=[0, 5], n=[0, 1], w_soll=-0.3, z0=30.0, z1=37.0, angenommen=True)]
    json.dump(dict(korrekturen=KA), open(kp, "w"))
    wa = B.wandversatz_fassade(kp, [0.0, 5.0], [0, 1], z=(35, 35))
    pruefe(abs(wa - (-0.2 - 0.3)) < 1e-3, f"Absatz -0,3 ueber z 30 + Anzug: z 35 = {wa:+.3f} (-0,5)")
    os.environ["RCPARK_WANDANZUG"] = "0"
    pruefe(abs(B.wandversatz_fassade(kp, [0.0, 5.0], [0, 1], z=(35, 35)) + 0.3) < 1e-9, "RCPARK_WANDANZUG=0: alter Wert (nur Absatz -0,3)")
    os.environ.pop("RCPARK_WANDANZUG")
    # korrekturen_aus_json: weder 'wandanzug' noch lotrechte 'wandversatz'-Scheibe der Anzug-Wand als Kasten
    from manifold3d import Manifold as M
    json.dump(dict(korrekturen=[dict(KK[0], w_soll=-0.1, w_ist=0.0)] + TV.anzug_korrekturen(T)), open(kp, "w"))
    k1, bel = B.korrekturen_aus_json(K, kp, art="wandversatz")
    pruefe(abs(k1.volume() - K.volume()) < 1e-6, f"korrekturen_aus_json: Anzug-Wand nicht lotrecht abgetragen (Volumen {K.volume():.3f} -> {k1.volume():.3f})")
    print("FEHLER gesamt:", len(F)); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
