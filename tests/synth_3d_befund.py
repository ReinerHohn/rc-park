"""Synthetik-Befund 3D (02.12.2026): mehrere Objekte, mehrere Standpunkte, Linsenverzeichnung -> kante_signiert.messen/urteil.
Faelle (Aufruf: python synth_3d_befund.py [M1 V1 L1 G1 B1]):
  M1 Parallaxe-Gegenprobe zu FK2: Kuppel richtig/Kegel falsch, Fremdkante (groessere Kuppel) 3 m dahinter, linke Haelfte ohne Eigenkontrast
     a) alle Fotos vom selben Standpunkt  b) 5 Standpunkte X -3..3 m
  V1 Verzeichnung: Kuppel/Kegel am Bildrand, k1 -0,10: entzerrt richtig / gar nicht / k1 um 0,01 falsch
  L1 Laibungstiefe: Fenster 1,2 x 1,6 m, Laibung wahr 0,35 m, Modell 0,25/0,35/0,45 m, 5 Standpunkte
  G1 Gewaende: Rahmen 0,15 m breit, wahr 0,10 m vor der Wand, Modell 0,05/0,10/0,15 m, 5 Standpunkte
  B1 Fensterbogen: Foto Rundbogen, Modell Rundbogen (richtig) / gerader Sturz in Kaempferhoehe bzw. Scheitelhoehe (falsch)
  W1 Wirkprobe-Eichung: Gewaende-Ausladung und Laibungstiefe aus Modell und Modell+delta (kante_signiert.wirkprobe_schaetzung)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import synth_szene as S
import kante_signiert as KS

Z0 = 10.0
STAND5 = (-3.0, -1.5, 0.0, 1.5, 3.0)


def kurz(u):
    jr = u.get("je_richtung_urteil") or {}
    r = " ".join(f"{k}={(v or {}).get('d_m')}" for k, v in jr.items() if (v or {}).get("d_m") is not None)
    return f"urteil={u.get('urteil')} d_m={u.get('d_m')} form={u.get('form_urteil')} c={u.get('form_c_px')} | {r}"


def reihe(foto_p, modell_p, teil, staende, ziel=(0.0, 0.5, Z0), k1=0.0, k1_est=None, seeds=None):
    je = {}
    for i, X in enumerate(staende):
        kam = S.Kamera(C=(X, 0.0, 0.0), ziel=ziel, k1=k1)
        je[f"f{i}"] = S.messen(foto_p, modell_p, kam, teil, k1_est=k1_est, seed=(seeds or range(100))[i])
    return KS.urteil(je), je


# ---- M1 / V1: Kuppel als flaches Relief, zwei Haelften (linke Haelfte eigene Farbe) ----
def kuppel_poly(h, grau_l, grau_r, teil, z=Z0, x0=0.5, x1=2.5, y0=1.0, yd=2.0, kegel=False, n=60):
    cx, rx = (x0 + x1) / 2, (x1 - x0) / 2
    if kegel:
        rechts = [(x1, yd), (cx, yd + h)]; links = [(cx, yd + h), (x0, yd)]
    else:
        a = np.linspace(0, np.pi / 2, n); rechts = [(cx + rx * np.cos(t), yd + h * np.sin(t)) for t in a]
        a = np.linspace(np.pi / 2, np.pi, n); links = [(cx + rx * np.cos(t), yd + h * np.sin(t)) for t in a]
    R = [(cx, y0), (x1, y0)] + rechts
    L = links + [(x0, y0), (cx, y0)]
    return [S.poly([(x, y, z) for x, y in R], grau_r, teil), S.poly([(x, y, z) for x, y in L], grau_l, teil)]


def fall_M1():
    print("M1 Parallaxe-Gegenprobe (Fremdkante 3 m dahinter, linke Kuppelhaelfte ohne Eigenkontrast)")
    for h in (1.0, 0.3):
        ring = kuppel_poly(h + 0.3, 160, 160, "ring", z=Z0 + 3.0, x0=0.2, x1=2.8)
        foto_p = kuppel_poly(h, 160, 220, "kuppel") + ring
        for lab, mod in (("Kuppel richtig", kuppel_poly(h, 160, 220, "kuppel")), ("Kegel falsch", kuppel_poly(h, 160, 220, "kuppel", kegel=True))):
            for sl, st in (("1 Standpunkt", (0.0,) * 5), ("5 Standpunkte", STAND5)):
                u, _ = reihe(foto_p, mod + ring, "kuppel", st, ziel=(1.5, 2.0, Z0))
                print(f"  h={h} {lab:15s} {sl:13s}: {kurz(u)}")


def fall_V1():
    print("V1 Verzeichnung k1 -0,10 (Teil am Bildrand)")
    for lab, kegel in (("Kuppel richtig", False), ("Kegel falsch", True)):
        foto_p = kuppel_poly(0.5, 200, 200, "kuppel", x0=3.0, x1=5.0)
        mod = kuppel_poly(0.5, 200, 200, "kuppel", x0=3.0, x1=5.0, kegel=kegel)
        for el, k1e in (("entzerrt richtig", None), ("nicht entzerrt", 0.0), ("k1 +0,01 falsch", -0.09), ("k1 +0,03 falsch", -0.07)):
            u, _ = reihe(foto_p, mod, "kuppel", STAND5, ziel=(0.0, 0.0, Z0), k1=-0.10, k1_est=k1e)
            print(f"  {lab:15s} {el:17s}: {kurz(u)}")


# ---- L1 / G1 / B1: Wand mit Fenster ----
LOCH = (-0.6, 0.6, -1.0, 0.6)


def fenster(t, gewaende=0.0, gb=0.15, bogen=0, sturz=None):
    lx0, lx1, ly0, ly1 = LOCH
    P = S.wand_mit_loch(-3, 3, -2.5, 3, Z0, LOCH if sturz is None else (lx0, lx1, ly0, sturz), 170, "wand", n_bogen=bogen)
    top = (ly1 + (lx1 - lx0) / 2) if bogen else (ly1 if sturz is None else sturz)
    P += S.quader_offen(lx0, lx1, ly0, top, Z0, Z0 + t, 150, "laibung", ohne=("vorn", "hinten"))
    P.append(S.poly([(lx0 - 0.5, ly0 - 0.5, Z0 + t), (lx1 + 0.5, ly0 - 0.5, Z0 + t), (lx1 + 0.5, top + 0.5, Z0 + t), (lx0 - 0.5, top + 0.5, Z0 + t)], 50, "glas"))
    if gewaende:   # Rahmen gb breit um das Loch, gewaende m vor der Wand: 4 Leisten als offene Quader
        z = Z0 - gewaende
        for (a, b, c, d) in ((lx0 - gb, lx0, ly0 - gb, top + gb), (lx1, lx1 + gb, ly0 - gb, top + gb), (lx0, lx1, ly0 - gb, ly0), (lx0, lx1, top, top + gb)):
            P += S.quader_offen(a, b, c, d, z, Z0, 200, "gewaende", ohne=("hinten",))
    return P


def fall_L1():
    print("L1 Laibungstiefe (wahr 0,35 m)")
    fp = fenster(0.35)
    for tm in (0.25, 0.35, 0.45):
        for teil in ("glas", "laibung", "wand"):
            u, je = reihe(fp, fenster(tm), teil, (-4.0, -2.0, 0.0, 2.0, 4.0), ziel=(0.0, 0.0, Z0))
            n_ok = sum(1 for e in je.values() if e and e.get("d_m") is not None)
            print(f"  Modell {tm:.2f} Teil {teil:8s}: Fotos mit Kante {n_ok}/5 | {kurz(u)}")


def fall_G1():
    print("G1 Gewaende (wahr 0,10 m vor der Wand)")
    fp = fenster(0.35, gewaende=0.10)
    for gm in (0.05, 0.10, 0.15):
        u, je = reihe(fp, fenster(0.35, gewaende=gm), "gewaende", (-4.0, -2.0, 0.0, 2.0, 4.0), ziel=(0.0, 0.0, Z0))
        jf = {f: {k: (v or {}).get("d_m") for k, v in (e or {}).get("je_richtung", {}).items()} for f, e in je.items()}
        print(f"  Modell {gm:.2f}: {kurz(u)}")
        print(f"     je Foto: {jf}")


def fall_B1():
    print("B1 Fensterbogen (Foto Rundbogen r 0,6 m)")
    fp = fenster(0.35, bogen=40)
    for lab, mod in (("Rundbogen richtig", fenster(0.35, bogen=40)), ("Sturz Kaempferhoehe", fenster(0.35, sturz=0.6)), ("Sturz Scheitelhoehe", fenster(0.35, sturz=1.2))):
        u, je = reihe(fp, mod, "wand", STAND5, ziel=(0.0, 0.3, Z0))
        print(f"  {lab:20s}: {kurz(u)}")




# ---- W1: Wirkprobe (Eichung) fuer Tiefen: Gewaende-Ausladung und Laibungstiefe ----
def wirk(foto_p, modell_fn, p0, delta, teil, staende, ziel=(0.0, 0.0, Z0), knick=False):
    paare = {}
    for i, X in enumerate(staende):
        kam = S.Kamera(C=(X, 0.0, 0.0), ziel=ziel)
        paare[f"f{i}"] = (S.messen(foto_p, modell_fn(p0), kam, teil, seed=i, knick=knick), S.messen(foto_p, modell_fn(p0 + delta), kam, teil, seed=i, knick=knick))
    return KS.wirkprobe_schaetzung(paare, delta)


def fall_W1():
    print("W1 Wirkprobe-Eichung (Modell + delta rendern, Empfindlichkeit je Foto/Richtung, kleinste Quadrate)")
    st = (-4.0, -2.0, 0.0, 2.0, 4.0)
    fp = fenster(0.35, gewaende=0.10)
    for p0 in (0.05, 0.10, 0.15):
        w = wirk(fp, lambda g: fenster(0.35, gewaende=g), p0, 0.03, "gewaende", st)
        print(f"  Gewaende wahr 0,10, Modell {p0:.2f}: {w} -> geschaetzt {None if w['korrektur_m'] is None else round(p0 + w['korrektur_m'], 3)}")
    print("  Konvergenz (Schleife: Modell <- Modell + Korrektur, Abbruch |Korrektur| < 2 SE):")
    for p0 in (0.04, 0.16):
        p_, weg = p0, [p0]
        for _ in range(5):
            w = wirk(fp, lambda g: fenster(0.35, gewaende=g), p_, 0.03, "gewaende", st)
            if w["korrektur_m"] is None: break
            p_ = round(p_ + w["korrektur_m"], 4); weg.append(p_)
            if abs(w["korrektur_m"]) < 2 * (w["se_m"] or 0): break
        print(f"    Start {p0:.2f}: {weg} (wahr 0,10)")
    fp = fenster(0.35)
    for t0 in (0.25, 0.45):
        for teil in ("laibung", "wand"):
            w = wirk(fp, lambda t: fenster(t), t0, 0.05, teil, st)
            print(f"  Laibung wahr 0,35, Modell {t0:.2f}, Teil {teil}: {w}")
    print("  Laibungstiefe mit Knickkanten (Glas->Laibung, knick=True), Schleife:")
    for t0 in (0.20, 0.50):
        t_, weg = t0, [t0]
        for _ in range(5):
            w = wirk(fp, lambda t: fenster(t), t_, 0.05, "glas", st, knick=True)
            if w["korrektur_m"] is None: weg.append(w["urteil"]); break
            t_ = round(t_ + w["korrektur_m"], 4); weg.append(t_)
            if abs(w["korrektur_m"]) < 2 * (w["se_m"] or 0): break
        print(f"    Start {t0:.2f}: {weg} (wahr 0,35)")


# ---- T1: tiefe Turmszene (03.12.2026, offen seit Runde 5 'S5 Kamera: tiefe Turmszene fehlt noch') ----
# Turmwand 15 m entfernt, Baender in 12/20/28/36 m Hoehe (Abstand 20-40 m), 0,3 m vorstehend, Fotos vom Boden schraeg nach oben.
# Brennweitenfehler wie im SfM ausgeglichen (Kamera.f_fehler: Fehler bleibt nur in der Tiefe) -> Scheinbefund am RICHTIGEN Modell?
T_Z, T_HOEHEN, T_ZIEL = 15.0, (12.0, 20.0, 28.0, 36.0), (0.0, 22.0, 15.0)


def turm(d_oben=0.0, grau_band=210, grau_wand=150):
    P = [S.poly([(-8, 0, T_Z), (8, 0, T_Z), (8, 42, T_Z), (-8, 42, T_Z)], grau_wand, "wand")]
    for h in T_HOEHEN:
        P += S.quader_offen(-2.0, 2.0, h, h + 0.6 + d_oben, T_Z - 0.3, T_Z, grau_band, f"band{int(h)}", ohne=("hinten",))
    return P


def fall_T1():
    print("T1 tiefe Turmszene (Baender 12-36 m hoch, Abstand 20-40 m, 5 Standpunkte am Boden, Brennweite im SfM ausgeglichen)")
    st = (-6.0, -3.0, 0.0, 3.0, 6.0); dz = float(np.hypot(T_ZIEL[1] - 1.5, T_ZIEL[2]))
    for kl, gb in (("Kontrast 210/150", 210), ("schwach 160/150", 160)):
        fp = turm(grau_band=gb)
        for ml, d in (("richtig", 0.0), ("+0,10", 0.10), ("+0,30", 0.30), ("-0,30", -0.30)):
            mod = turm(d, grau_band=gb)
            for fl, fr, pg in (("f exakt", 0.0, 0.0), ("f je Foto 1,2 % + Lage 0,1 Grad", 0.012, 0.1), ("f fest +3 %", [0.03], 0.0)):
                zeile = []
                for h in T_HOEHEN:
                    je = {}
                    for i, X in enumerate(st):
                        kam = S.Kamera(C=(X, 1.5, 0.0), ziel=T_ZIEL)
                        je[f"f{i}"] = S.messen(fp, mod, kam, f"band{int(h)}", seed=i, pose_grad=pg, f_rel=fr, ziel_abstand=dz)
                    u = KS.urteil(je); zeile.append(f"{int(h)}m:{u.get('urteil')}" + (f" {u.get('d_m')}" if u.get('d_m') is not None else ""))
                print(f"  {kl} Modell {ml:7s} {fl:30s}: " + " | ".join(zeile))


if __name__ == "__main__":
    faelle = sys.argv[1:] or ["M1", "V1", "L1", "G1", "B1", "W1"]
    for f in faelle: globals()["fall_" + f]()
