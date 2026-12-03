#!/usr/bin/env python3
"""synth_foto_suche.py - Synthetik ALT (Rueckrechnung, enges Fenster um das Startmodell) gegen NEU (tools/foto_suche.py: Fotowahl + Suche vom Foto aus)
(03.12.2026, Methodenwechsel 22:00; Befunde echt kette_echt6: Start ausserhalb des Fensters, verwackeltes Foto zaehlt mit, Mauerwerk um das Bauteil).

Szene (tests/synth_szene.py, GPU): Wand bei Z0 10 m, Rundbogen-freie NISCHE 2,0 m breit (0,07 m tief, wahr u0 = -1,0) mit Fenster darin
(0,66 m, Laibung 0,35 m, dunkles Glas) - also eine zweite, nahe Kantenschar wie am Schwabentor f00 Fenster 0. Gesucht: Nische u0 (linke Kante).
9 Kameras X -7..7 m im Abstand 10 m, Lagefehler 0,1 Grad je Foto (SfM), Modellkamera mit f-Fehler 1,2 % (wie R1).
Startmodell = Nische als Ganzes um d verschoben (d = -1,0 / -0,6 / -0,3 / +0,3 / +0,6 m) - die Lage der Kette ist falsch, die Form (Breite) bekannt.
Faelle: (a) Putz glatt; (b) wie (a) + 1 verwackeltes Foto (Bewegungsunschaerfe 25 px waagerecht) + 1 Schraegfoto 75 Grad;
        (c) Mauerwerk mit Fugen auf der Wand um die Nische.
ALT = tools/rueckrechnung.schleife (wie tests/synth_3d_befund.r1_lauf, Teil 'nische', Nullniveau 'wand'), alle Fotos des Satzes.
NEU = tools/foto_suche.suche (Fotowahl, Sweep in der ganzen Zone, Zuordnung zum Muster, Triangulation).
GRUEN = Mass auf <= 1 cm (Betrag); ROT sonst (auch 'kein Urteil'/'kein Mass').
Aufruf: /media/oem/scan/venv-seg/bin/python -I tests/synth_foto_suche.py [--faelle a,b,c] [--d -1.0,-0.6,-0.3,0.3,0.6] [--ohne-alt]
"""
import os, sys, time, json, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)
for p in (HIER, os.path.join(ROOT, "tools")):
    if p not in sys.path: sys.path.insert(0, p)
import synth_szene as S

Z0 = 10.0
WAHR_U0 = -1.0; BREITE = 2.0; NY0, NY1 = 0.0, 2.2; TIEFE = 0.07
STAENDE = (-7.0, -5.25, -3.5, -1.75, 0.0, 1.75, 3.5, 5.25, 7.0)
ZIEL = (0.0, 1.1, Z0)
GRENZE_M = 0.01


def szene(u0, stein=False):
    """Wand mit Nische [u0, u0 + BREITE] x [NY0, NY1], Tiefe TIEFE; darin Fenster 0,66 m breit, Laibung 0,35 m, Glas dunkel."""
    nx0, nx1 = u0, u0 + BREITE; m = 0.5 * (nx0 + nx1); wx0, wx1, wy0, wy1 = m - 0.33, m + 0.33, 0.4, 1.8
    P = S.wand_mit_loch(-5.0, 5.0, -2.5, 4.5, Z0, (nx0, nx1, NY0, NY1), 170, "wand")
    P += S.wand_mit_loch(nx0, nx1, NY0, NY1, Z0 + TIEFE, (wx0, wx1, wy0, wy1), 185, "nische")
    P += S.quader_offen(nx0, nx1, NY0, NY1, Z0, Z0 + TIEFE, 160, "nische", ohne=("vorn", "hinten"))
    P += S.quader_offen(wx0, wx1, wy0, wy1, Z0 + TIEFE, Z0 + TIEFE + 0.35, 140, "laibung", ohne=("vorn", "hinten"))
    P.append(S.poly([(wx0 - 0.2, wy0 - 0.2, Z0 + 0.42), (wx1 + 0.2, wy0 - 0.2, Z0 + 0.42), (wx1 + 0.2, wy1 + 0.2, Z0 + 0.42), (wx0 - 0.2, wy1 + 0.2, Z0 + 0.42)], 50, "glas"))
    return S.mit_textur(P, nur=("wand",)) if stein else P


def satz(fall, seed0=0):
    """Fotosatz: [(name, S.Kamera, Bild entzerrt float)]; (b): + verwackelt + 75 Grad schraeg."""
    fp = szene(WAHR_U0, stein=(fall == "c")); out = []
    for i, X in enumerate(STAENDE):
        k = S.Kamera(C=(X, 0.0, 0.0), ziel=ZIEL); out.append((f"f{i}", k, S.foto_entzerrt(fp, k, seed=seed0 + i, pose_grad=0.1)))
    if fall == "b":
        import cv2
        k = S.Kamera(C=(1.0, 0.0, 0.0), ziel=ZIEL); g = S.foto_entzerrt(fp, k, seed=seed0 + 40, pose_grad=0.1)
        ker = np.zeros((25, 25), np.float32); ker[12, :] = 1.0 / 25
        out.append(("verwackelt", k, cv2.filter2D(np.asarray(g, np.float32), -1, ker, borderType=cv2.BORDER_REPLICATE)))
        a = np.radians(75.0); k = S.Kamera(C=(ZIEL[0] - 10.0 * np.sin(a), 0.0, Z0 - 10.0 * np.cos(a)), ziel=ZIEL)
        out.append(("schraeg75", k, S.foto_entzerrt(fp, k, seed=seed0 + 41, pose_grad=0.1)))
    return fp, out


def fw_kam(name, k):
    import fotowahl as FW
    R = np.asarray(k.R, float); return FW.Kam(name, R, -R @ np.asarray(k.C, float), k.f, k.cx - 0.5, k.cy - 0.5, k.W, k.H)


def neu(fotos, d):
    """foto_suche.suche mit dem Startmodell 'Nische um d verschoben' -> (u0 gemessen oder None, Ausgabe)."""
    import fotowahl as FW, foto_suche as FS
    u0s = WAHR_U0 + d
    E, kasten, rechner = FS.erwartete_kanten_aus_teil(dict(u0=u0s, u1=u0s + BREITE, z0=NY0, z1=NY1), "nische/u0", "kasten")
    R = FS.RAND_M
    zone = FW.zone_achsen((0.0, 0.0, Z0), (1, 0, 0), (0, 1, 0), (0, 0, -1), kasten[0] - R, kasten[1] + R, kasten[2] - R, kasten[3] + R, -R, R)
    kams = {n: fw_kam(n, k) for n, k, _ in fotos}; bilder = {n: np.asarray(g, np.float32) for n, _, g in fotos}
    out = FS.suche(zone, kams, bilder.get, E)
    w = rechner(out.get("kanten") or {}) if out.get("kanten") else None
    return (None if w is None else w["wert"]), out, w


def alt(fp, fotos, d, delta=0.05):
    """Rueckrechnung wie tests/synth_3d_befund.r1_lauf (Teil 'nische', Nullniveau 'wand'), Modell(p) = Nische [p, p + BREITE]."""
    import rueckrechnung as RR
    dz = float(np.linalg.norm(np.asarray(ZIEL))); cache = {}
    def m1(p, i, t="nische"):
        key = (round(p, 6), i, t)
        if key not in cache: cache[key] = S.messen(fp, szene(p), fotos[i][1], t, seed=i, g=fotos[i][2], f_rel=0.012, ziel_abstand=dz)
        return cache[key]
    def mess(p, dd):
        nl = {f"f{i}": RR.null_aus_messung(m1(p, i, "wand")) for i in range(len(fotos))}
        return RR.wirkprobe({f"f{i}": (m1(p, i), m1(p + dd, i)) for i in range(len(fotos))}, dd, null=nl)
    r = RR.schleife(mess, WAHR_U0 + d, delta, unten=-5.0, oben=5.0)
    ok = r["status"] in ("bestaetigt", "konvergiert")
    return (r["p_end"] if ok else None), r


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--faelle", default="a,b,c"); ap.add_argument("--d", default="-1.0,-0.6,-0.3,0.3,0.6")
    ap.add_argument("--ohne-alt", action="store_true"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    namen = dict(a="(a) Putz glatt, Start daneben", b="(b) + verwackeltes + 75-Grad-Foto", c="(c) Mauerwerk mit Fugen um die Nische")
    print(f"SYNTHETIK foto_suche: Nische u0 wahr {WAHR_U0:+.3f} m, {len(STAENDE)} Fotos +-35 Grad, Lagefehler 0,1 Grad, GRUEN = |Fehler| <= {GRENZE_M * 100:.0f} cm", flush=True)
    zeilen = []; t0 = time.time(); rot_neu = 0
    for f in a.faelle.split(","):
        fp, fotos = satz(f)
        print(f"{namen[f]} ({len(fotos)} Fotos im Satz)", flush=True)
        for d in (float(x) for x in a.d.split(",")):
            t = time.time(); vn, out, w = neu(fotos, d); tn = time.time() - t
            en = None if vn is None else vn - WAHR_U0; gn = en is not None and abs(en) <= GRENZE_M; rot_neu += (not gn)
            aus = ", ".join(f"{k} ({v.split(' (')[0]})" for k, v in (out["fotowahl"].get("ausgeschlossen") or {}).items())
            z = dict(fall=f, d=d, neu=vn, neu_fehler_cm=None if en is None else round(100 * en, 2), neu_gruen=gn, neu_s=round(tn, 1),
                     neu_fotos=None if w is None else w.get("n_fotos"), neu_aus=aus, neu_se=None if w is None else w.get("se_m"))
            if not a.ohne_alt:
                t = time.time(); va, r = alt(fp, [x for x in fotos], d); ta = time.time() - t
                ea = None if va is None else va - WAHR_U0; ga = ea is not None and abs(ea) <= GRENZE_M
                z.update(alt=va, alt_fehler_cm=None if ea is None else round(100 * ea, 2), alt_gruen=ga, alt_status=r["status"], alt_grund=str(r.get("grund"))[:90], alt_s=round(ta, 1))
                alt_txt = (f"ALT {'GRUEN' if ga else 'ROT  '} {r['status']:18s} " + (f"{va:+.4f} ({100 * ea:+.2f} cm)" if va is not None else f"- ({str(r.get('grund'))[:60]})"))
            else:
                alt_txt = "ALT -"
            neu_txt = (f"NEU {'GRUEN' if gn else 'ROT  '} " + (f"{vn:+.4f} ({100 * en:+.2f} cm, SE {w['se_m'] * 100:.2f} cm, {w.get('n_fotos')} Fotos)" if vn is not None
                                                          else f"kein Mass ({(out.get('grund') or '')[:60]})"))
            print(f"  Start {d:+.1f} m: {alt_txt} | {neu_txt}" + (f" | Fotowahl raus: {aus}" if aus else ""), flush=True)
            zeilen.append(z)
    n_alt = sum(1 for z in zeilen if z.get("alt_gruen")); n_neu = sum(1 for z in zeilen if z["neu_gruen"])
    print(f"ERGEBNIS: ALT {n_alt}/{len(zeilen)} GRUEN, NEU {n_neu}/{len(zeilen)} GRUEN ({round(time.time() - t0)} s)", flush=True)
    if a.json: json.dump(zeilen, open(a.json, "w"), indent=1)
    return 0 if rot_neu == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
