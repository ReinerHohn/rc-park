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
    u0s = WAHR_U0 + d; m = u0s + 0.5 * BREITE
    # Massliste wie fenster_auto (bauteile.fenster_aus_json): Fenster mit Nische - erwartete Kanten aus dem Baustein (bauart_kanten, 04.12.)
    J = {"f00": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], fenster=[dict(u0=m - 0.33, u1=m + 0.33, z0=0.4, z1=1.8, tiefe=0.35,
                                                                             nische=dict(u0=u0s, u1=u0s + BREITE, z0=NY0, z1=NY1, tiefe=TIEFE))])}
    import tempfile, shutil
    tmp = tempfile.mkdtemp(prefix="synth_nische_"); json.dump(J, open(os.path.join(tmp, "fenster_auto.json"), "w"))
    try: E, kasten, rechner = FS.erwartete_kanten(J, "audit/fenster_auto.json", "f00/fenster/0/nische/u0", "breite", audit_dir=tmp)
    finally: shutil.rmtree(tmp, ignore_errors=True)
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


# ================================================================================================ Tor mit Gewaende (04.12.2026, echt schwabentor f00 Durchfahrt)
# Echt 03.12. (foto_suche echt2 fs_98489846): Breite 4,870 statt ~4,42 - links wurde die Gewaende-AUSSENkante (Grenze Mauerwerk|Gewaende, lange
# senkrechte Fuge) als Laibung genommen, weil die duenne Kantenliste nur die zwei Innenkanten kannte und der naechste Kandidat ohne Suchfenster gewann.
# Welt: Mauerwerk (Fugen), Gewaende 0,4 m breit (Sandstein, Lagerfugen), darin eine DURCHGEHENDE senkrechte Fuge 0,2 m neben der Laibung, Durchfahrt
# 3,0 m licht x 3,0 m, 4 m tief (Putz-Laibung, Durchblick auf eine Mauerwerkswand 12 m hinten). Startmodell (Massliste wie oeffnungen_auto): lichte Weite
# und Aussenmass richtig in der FORM, das Tor als Ganzes um d verschoben, lichte Weite um e falsch (Wandbild-Fehler wie echt: Fuge als Laibung).
T_L, T_FUGE, T_G, T_H, T_GH, T_TIEFE = 1.5, 0.2, 0.4, 3.0, 0.4, 4.0
T_ZIEL = (0.0, 1.5, Z0)
T_GEWAENDE = dict(S.STEIN, reihe_m=0.45, laenge_m=(9.0, 9.0), stein_streu=8.0)   # Gewaende: Lagerfugen alle 0,45 m, keine Stossfugen im Band


def szene_tor():
    L, G, F, H, GH = T_L, T_L + T_G, T_L + T_FUGE, T_H, T_H + T_GH
    P = [S.poly([(-7, -0.3, Z0), (-G, -0.3, Z0), (-G, 7, Z0), (-7, 7, Z0)], 170, "wand"), S.poly([(G, -0.3, Z0), (7, -0.3, Z0), (7, 7, Z0), (G, 7, Z0)], 170, "wand"),
         S.poly([(-G, GH, Z0), (G, GH, Z0), (G, 7, Z0), (-G, 7, Z0)], 170, "wand")]
    P = S.mit_textur(P)
    gw = lambda x0, x1, y0, y1: S.poly([(x0, y0, Z0), (x1, y0, Z0), (x1, y1, Z0), (x0, y1, Z0)], 120, "gewaende", textur=T_GEWAENDE, seed=11.5)
    fw = 0.015                                                                                   # halbe Fugenbreite (3 cm, wie S.STEIN fuge_m 2 cm + Kante)
    for s in (-1, 1):
        a, b = sorted((s * G, s * (F + fw))); c, d = sorted((s * (F - fw), s * L))
        P += [gw(a, b, -0.3, GH), gw(c, d, -0.3, H)]
        x0, x1 = sorted((s * (F + fw), s * (F - fw))); P.append(S.poly([(x0, -0.3, Z0), (x1, -0.3, Z0), (x1, H, Z0), (x0, H, Z0)], 60, "fuge"))
    P.append(gw(-(F - fw), F - fw, H, GH))
    P += S.quader_offen(-L, L, -0.3, H, Z0, Z0 + T_TIEFE, 205, "laibung", ohne=("vorn", "hinten"))
    P += S.mit_textur([S.poly([(-8, -0.3, Z0 + 12), (8, -0.3, Z0 + 12), (8, 8, Z0 + 12), (-8, 8, Z0 + 12)], 150, "hinten")])
    return P


def satz_tor(seed0=100):
    fp = szene_tor(); out = []
    for i, X in enumerate(STAENDE):
        k = S.Kamera(C=(X, 1.5, 0.0), ziel=T_ZIEL); out.append((f"f{i}", k, S.foto_entzerrt(fp, k, seed=seed0 + i, pose_grad=0.1)))
    return fp, out


def tor_massliste(d, e):
    """Massliste im Format oeffnungen_auto (eine Fassade f00, Rahmen = Weltachsen: u = X, z = Y, w = -Z + Z0): lichte Weite 2 T_L + e, Aussenmass richtig,
    Mitte um d verschoben."""
    b = 2 * T_L + e; A = 2 * (T_L + T_G)
    o = dict(u=d, breite=b, kaempfer=T_H, scheitel=T_H, form="gerade", unten=-0.3, kasten=[d - A / 2, d + A / 2, -0.3, T_H + T_GH], durchfahrt=True, tiefe_m=T_TIEFE,
             aussenmass=dict(breite=A, kaempfer=T_H + T_GH, scheitel=T_H + T_GH), gewaende=dict(breite=0.5 * (A - b)))
    return {"f00": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], oeffnungen=[o])}


def neu_tor(fotos, d, e, tmp):
    """foto_suche mit den erwarteten Kanten der Kette (FS.erwartete_kanten: Bauart-Baustein bzw. vor 04.12. erwartete_kanten_aus_teil) -> (breite, out, w)."""
    import fotowahl as FW, foto_suche as FS
    J = tor_massliste(d, e); os.makedirs(tmp, exist_ok=True); json.dump(J, open(os.path.join(tmp, "oeffnungen_auto.json"), "w"))
    pfad = "f00/oeffnungen/0/breite"
    if hasattr(FS, "erwartete_kanten"): E, kasten, rechner = FS.erwartete_kanten(J, "audit/oeffnungen_auto.json", pfad, "breite", audit_dir=tmp)
    else: E, kasten, rechner = FS.erwartete_kanten_aus_teil(J["f00"]["oeffnungen"][0], pfad, "breite")          # ALT (Stand e34c2f034)
    R = FS.RAND_M
    zone = FW.zone_achsen((0.0, 0.0, Z0), (1, 0, 0), (0, 1, 0), (0, 0, -1), kasten[0] - R, kasten[1] + R, kasten[2] - R, kasten[3] + R, -R, R)
    kams = {n: fw_kam(n, k) for n, k, _ in fotos}; bilder = {n: np.asarray(g, np.float32) for n, _, g in fotos}
    out = FS.suche(zone, kams, bilder.get, E)
    w = rechner(out.get("kanten") or {}) if out.get("kanten") else None
    return (None if w is None else w["wert"]), out, w


def main_tor(a):
    import tempfile
    fp, fotos = satz_tor(); rot = 0; zeilen = []
    print(f"SYNTHETIK foto_suche TOR: lichte Weite wahr {2 * T_L:.3f} m, Gewaende {T_G} m mit durchgehender Fuge {T_FUGE} m neben der Laibung, Mauerwerk, "
          f"{len(fotos)} Fotos, GRUEN = |Fehler| <= {GRENZE_M * 100:.0f} cm", flush=True)
    tmp = tempfile.mkdtemp(prefix="synth_tor_")
    for d, e in [tuple(map(float, x.split(":"))) for x in a.tor.split(",")]:
        t = time.time(); v, out, w = neu_tor(fotos, d, e, tmp); dt = time.time() - t
        err = None if v is None else v - 2 * T_L; g = err is not None and abs(err) <= GRENZE_M; rot += (not g)
        K = out.get("kanten") or {}
        lagen = ", ".join(f"{k}={m.get('lage')}" for k, m in K.items() if m.get("urteil") == "gemessen")
        print(f"  Start Mitte {d:+.2f} m, lichte Weite {e:+.2f} m falsch: {'GRUEN' if g else 'ROT  '} "
              + (f"{v:.4f} ({100 * err:+.2f} cm, SE {w['se_m'] * 100:.2f} cm)" if v is not None else f"kein Mass ({str(out.get('grund') or [m.get('grund') for m in K.values()])[:120]})")
              + f" | {lagen} [{dt:.0f} s]", flush=True)
        zeilen.append(dict(fall="tor", d=d, e=e, neu=v, neu_fehler_cm=None if err is None else round(100 * err, 2), neu_gruen=g))
    import shutil; shutil.rmtree(tmp, ignore_errors=True)
    print(f"ERGEBNIS TOR: {len(zeilen) - rot}/{len(zeilen)} GRUEN", flush=True)
    return rot, zeilen


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--faelle", default="a,b,c"); ap.add_argument("--d", default="-1.0,-0.6,-0.3,0.3,0.6")
    ap.add_argument("--tor", default="0:0,0.3:0,-0.3:0,0:0.4,0.2:0.4", help="Tor-Faelle 'd:e' (Mitte verschoben d, lichte Weite falsch e); leer = keine")
    ap.add_argument("--ohne-alt", action="store_true"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    namen = dict(a="(a) Putz glatt, Start daneben", b="(b) + verwackeltes + 75-Grad-Foto", c="(c) Mauerwerk mit Fugen um die Nische")
    print(f"SYNTHETIK foto_suche: Nische u0 wahr {WAHR_U0:+.3f} m, {len(STAENDE)} Fotos +-35 Grad, Lagefehler 0,1 Grad, GRUEN = |Fehler| <= {GRENZE_M * 100:.0f} cm", flush=True)
    zeilen = []; t0 = time.time(); rot_neu = 0
    for f in [x for x in a.faelle.split(",") if x]:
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
    n_alt = sum(1 for z in zeilen if z.get("alt_gruen")); n_n = len(zeilen)
    if a.tor:
        rt, zt = main_tor(a); rot_neu += rt; zeilen += zt
    n_neu = sum(1 for z in zeilen if z["neu_gruen"])
    print(f"ERGEBNIS: Nische ALT {'-' if a.ohne_alt else n_alt}/{n_n} GRUEN; NEU gesamt {n_neu}/{len(zeilen)} GRUEN (Nische + Tor) ({round(time.time() - t0)} s)", flush=True)
    if a.json: json.dump(zeilen, open(a.json, "w"), indent=1)
    return 0 if rot_neu == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
