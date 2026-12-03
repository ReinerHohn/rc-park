"""Verkuerzung des Kantenversatzes (03.12.2026, Synthetik-Befund T1, tests/synth_3d_befund.py T1).

Befund: kante_signiert.messen rechnet den Versatz Modellkante <-> Fotokante als d_px x Tiefe/f = Versatz in der BILDEBENE. Liegt die Verschiebung des
Teilrands schraeg zur Bildebene (Turm von unten, Bandoberkante 36 m, Blick 67 Grad), wird der wahre Fehler um cos(Blickwinkel) unterschaetzt:
wahr 0,30 m -> gemessen 0,13 m (0,10 m oben -> 0,04 < Druckmass, 'passt').
Fix (kante_signiert.verkuerzung): je Randpunkt Meter je px IN DER MODELLFLAECHE (Ebene aus der Tiefenkarte, Rueckprojektion mit Hauptpunkt) ->
je_richtung d_m_3d; Urteil daraus bei RCPARK_VERKUERZUNG=an.

Faelle (eine Datei, schnell):
  1 ROT/GRUEN: T1-Band 36 m, Modell +0,30 und -0,30 -> Urteil |d_m| >= 0,8 x 0,30 mit richtigem Vorzeichen (alter Code: 0,13)
  1b ROT/GRUEN: T1-Band 20 m, Modell +0,30: Fotokante ausserhalb des engen Fensters (grob-dann-fein, d_m_grob_3d) -> 0,24..0,375 (vorher 0,19)
  2 Gegenprobe richtiges Modell 36 m -> 'passt', |d| klein
  3 frontal (Band 10 m vor der Kamera, Blick senkrecht): Faktor ~1, d_m_3d = d_m (Standard bleibt praktisch gleich)
  4 streifender Blick (Platte 80 Grad gedreht): Punkte unter VERKUERZUNG_MIN zaehlen nicht -> d_m_3d None statt Riesenwert
  5 alter Bericht ohne 3D-Felder / ohne Hauptpunkt: Urteil an == aus (Rueckfall auf d_m)
  6 Quelltext: verkuerzung() ohne Einzelfall-Literale (Hoehen, Teilnamen)"""
import os, sys, re, inspect
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER); sys.path.insert(0, os.path.join(HIER, "..", "tools"))
import synth_szene as S
import synth_3d_befund as B
import kante_signiert as KS

STAND = (-6.0, -3.0, 0.0, 3.0, 6.0)


def turm_je(d, h=36.0, pp=True):
    fp, mod = B.turm(), B.turm(d); je = {}
    for i, X in enumerate(STAND):
        kam = S.Kamera(C=(X, 1.5, 0.0), ziel=B.T_ZIEL)
        if pp: je[f"f{i}"] = S.messen(fp, mod, kam, f"band{int(h)}", seed=i)
        else:
            g = S.foto_entzerrt(fp, kam, seed=i); fin, vis, td, md = S.teilkarten(mod, kam, f"band{int(h)}")
            je[f"f{i}"] = KS.messen(g, fin, vis, td, md, kam.f)
    return je


def urteil(je, modus):
    alt = getattr(KS, "VERKUERZUNG", None); KS.VERKUERZUNG = modus   # alter Code ohne Schalter: Urteil wie bisher (Rot sichtbar, kein Absturz)
    try: return KS.urteil(je)
    finally: KS.VERKUERZUNG = alt


def main():
    fehler = []
    # 1 + 2: T1-Geometrie, Bandoberkante 36 m
    for d in (0.30, -0.30, 0.0):
        je = turm_je(d); u = urteil(je, "an"); ua = urteil(je, "aus")
        ob = [(e["je_richtung"]["oben"].get("d_m"), e["je_richtung"]["oben"].get("d_m_3d"), e["je_richtung"]["oben"].get("verk")) for e in je.values() if e]
        print(f"T1 36 m Modell {d:+.2f}: an {u['urteil']} {u.get('d_m')} | aus {ua['urteil']} {ua.get('d_m')} | oben (d_m, d_m_3d, verk) {ob}")
        if d:
            soll = "zu gross" if d > 0 else "zu klein"
            if u["urteil"] != soll or u.get("d_m") is None or abs(u["d_m"]) < 0.8 * abs(d) or np.sign(u["d_m"]) != np.sign(d):
                fehler.append(f"T1 36 m Modell {d:+.2f}: erwartet {soll} |d| >= {0.8 * abs(d):.2f}, bekam {u['urteil']} {u.get('d_m')}")
            if abs(u.get("d_m") or 0) > 1.25 * abs(d): fehler.append(f"T1 36 m Modell {d:+.2f}: Ueberschaetzung {u.get('d_m')}")
        else:
            if u["urteil"] != "passt": fehler.append(f"T1 36 m richtiges Modell: erwartet passt, bekam {u['urteil']} {u.get('d_m')}")
            d3 = [x for _, x, _ in ob if x is not None]
            if len(d3) < 3 or abs(float(np.median(d3))) > 0.03: fehler.append(f"T1 36 m richtiges Modell: Median d_m_3d {d3} > 0,03 m")
    # 1b grob-dann-fein (03.12. Nachtrag): Band 20 m, wahr +0,30 liegt in der Bildebene (0,19) AUSSERHALB des engen Fensters -> Urteil aus d_m_grob;
    # auch das muss in der Modellflaeche gelten (vorher 0,19 = 63 %)
    je = turm_je(0.30, h=20.0); u = urteil(je, "an"); ua = urteil(je, "aus")
    print(f"T1 20 m Modell +0.30 (grob): an {u['urteil']} {u.get('d_m')} | aus {ua['urteil']} {ua.get('d_m')}")
    if u["urteil"] != "zu gross" or not (0.8 * 0.30 <= (u.get("d_m") or 0) <= 1.25 * 0.30):
        fehler.append(f"T1 20 m Modell +0,30 (grob): erwartet zu gross 0,24..0,375, bekam {u['urteil']} {u.get('d_m')}")
    # 3 frontal: Faktor ~1, d_m_3d = d_m
    fp = [S.poly([(-4, -3, 10), (4, -3, 10), (4, 3, 10), (-4, 3, 10)], 150, "wand")] + S.quader_offen(-1.5, 1.5, -0.3, 0.3, 9.8, 10.0, 210, "band", ohne=("hinten",))
    mod = [fp[0]] + S.quader_offen(-1.5, 1.5, -0.3, 0.4, 9.8, 10.0, 210, "band", ohne=("hinten",))
    e = S.messen(fp, mod, S.Kamera(C=(0.0, 0.0, 0.0), ziel=(0.0, 0.0, 10.0)), "band", seed=3)
    o = e["je_richtung"]["oben"]; print(f"frontal: oben d_m {o.get('d_m')} d_m_3d {o.get('d_m_3d')} verk {o.get('verk')}")
    if o.get("d_m_3d") is None or abs(o["d_m_3d"] - o["d_m"]) > 0.002 or not (0.97 <= (o.get("verk") or 0) <= 1.03):
        fehler.append(f"frontal: d_m_3d {o.get('d_m_3d')} weicht von d_m {o.get('d_m')} ab (verk {o.get('verk')})")
    # 4 streifender Blick: Platte um 80 Grad um die senkrechte Achse gedreht (Kante oben laeuft schraeg weg, Flaeche fast von der Seite)
    a = np.radians(80.0); c_, s_ = np.cos(a), np.sin(a)
    def platte(ob_):
        P = [(-1.0, -0.5), (1.0, -0.5), (1.0, ob_), (-1.0, ob_)]
        return S.poly([(u_ * c_, y, 10.0 + u_ * s_) for u_, y in P], 210, "platte")
    hint = S.poly([(-4, -3, 13), (4, -3, 13), (4, 3, 13), (-4, 3, 13)], 120, "wand")
    e = S.messen([hint, platte(0.5)], [hint, platte(0.6)], S.Kamera(C=(0.0, 0.0, 0.0), ziel=(0.0, 0.0, 10.0)), "platte", seed=5)
    vals = {k: (v.get("d_m"), v.get("d_m_3d"), v.get("verk"), v.get("n_3d"), v.get("n")) for k, v in ((e or {}).get("je_richtung") or {}).items()}
    print(f"streifend 80 Grad: {vals}")
    for k, (dm, d3, vk, n3, n) in vals.items():
        if d3 is not None and (vk or 0) < getattr(KS, "VERKUERZUNG_MIN", 0.3): fehler.append(f"streifend {k}: d_m_3d {d3} trotz Faktor {vk}")
        if d3 is not None and abs(d3) > 0.5: fehler.append(f"streifend {k}: Riesenwert d_m_3d {d3}")
    # 5 Rueckfall: ohne Hauptpunkt keine 3D-Felder, Urteil an == aus; alter Bericht (Felder entfernt) ebenso
    je = turm_je(0.30, pp=False)
    if any("d_m_3d" in v for e in je.values() if e for v in e["je_richtung"].values()): fehler.append("ohne Hauptpunkt: d_m_3d trotzdem gesetzt")
    ua, un = urteil(je, "aus"), urteil(je, "an")
    if (ua["urteil"], ua.get("d_m")) != (un["urteil"], un.get("d_m")): fehler.append(f"ohne 3D-Felder: an {un['urteil']} {un.get('d_m')} != aus {ua['urteil']} {ua.get('d_m')}")
    # 6 Quelltext ohne Einzelfall-Literale (Turmhoehen, Teilnamen, Testwinkel)
    fn = getattr(KS, "verkuerzung", None)
    if fn is None: fehler.append("kante_signiert.verkuerzung() fehlt")
    src = re.sub(r"#.*", "", inspect.getsource(fn)) if fn else ""; src = re.sub(r'"""[\s\S]*?"""', "", src)
    for lit in ("36", "67", "band", "turm", "0.30", "laibung"):
        if lit in src: fehler.append(f"verkuerzung(): Einzelfall-Literal {lit!r} im Funktionskoerper")
    if fehler:
        print("ROT:"); [print("  " + f) for f in fehler]; sys.exit(1)
    print("GRUEN: Verkuerzung T1 behoben, frontal unveraendert, streifend kein Riesenwert, Rueckfall ohne 3D-Felder")


if __name__ == "__main__":
    main()
