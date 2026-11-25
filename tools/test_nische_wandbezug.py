#!/usr/bin/env python3
"""test_nische_wandbezug.py - ROTE PROBE Rundbogenfenster in Blendnische (25.11.2026, Kette 1122zd f00 'eckig mit L-/Kreuzformen'), < 30 s, nur CPU.
Verwandt: test_laibung_aus_fotos.py, test_sohlbank.py, test_nische_annahme.py, test_fenster_form.py; Vorlaeufer: keiner fuer den Wandbezug.

Synthetisch, keine Objektwerte. Fassadenebene w = 0, die GEBAUTE Wand liegt bei w = -0,30 (Eintrag 'wandversatz' in audit/schleife_korrekturen.json, wie
tools/wandlage_fotokanten.py), die Einzelfoto-Orthos liegen auf der Modellflaeche s = -0,30 (relief_f00.png).
 A laibung_aus_fotos: Laden 0,50 m hinter der WAND (w = -0,80) -> tiefe_ab_wand 0,50 +-0,04 (alter Stand: 0,80 = ab der Fassadenebene).
 B sohlbank_aus_fotos: Sohlbank Unterkante 10,00 an der Wand, 0,08 hoch, 0,08 Auskragung, Fotos von unten -> z0 10,00 +-0,03 (alter Stand: 0,30 kappa zu tief).
 C bauteile.sohlbank: gemessene Auskragung 0,04 < Druckmindestmass 0,0696 bleibt 0,04 (Vermerk), Hoehe 0,05 bleibt (alter Stand: beides auf 0,07 gezogen).
 D nischen_fenster.form_bestaetigen: Einzelfotos korb 8 : rund 6 : stich 1 -> rund (Gleichstand im Binomialrauschen); korb 14 : rund 2 bleibt korb; gerade 10 : rund 7 bleibt gerade.
 E fassaden_kette.freiraeume: die Reliefplatte bleibt ueber dem NISCHEN-Umriss offen (Rundbogen), nicht nur ueber dem Fensterrechteck.
 F bauteile.rueckwaende: Fenster in Nische bekommt die Rueckwand (Umfeld = Nische), kein Durchblick ins Hohlinnere.
"""
import sys, os, json, shutil, subprocess, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
WB = -0.30                                                                 # gebaute Wand gegen die Fassadenebene
F_ = 0


def pruef(ok, t):
    global F_; print(("  ok     " if ok else "  FEHLER ") + t); F_ += not ok


def grundordner(name, KAM, ortho, U0, Z1, C, fenster):
    import cv2
    d = temp_ordner(name); ff = os.path.join(d, "fassade_fein"); ez = os.path.join(ff, "ortho_f00_einzeln"); mp = os.path.join(d, "messprotokoll"); au = os.path.join(d, "audit")
    for x in (ez, mp, au): os.makedirs(x)
    for n_, (Cu, Cw) in enumerate(KAM):
        g, rel = ortho(Cu, Cw, n_); cv2.imwrite(os.path.join(ez, f"k{n_}.png"), g)
        json.dump(dict(kamera=dict(rvec=[0, 0, 0], t=[-Cu, Cw, -1.5], f_px=1000, cx=0, cy=0)), open(os.path.join(mp, f"K-k{n_}.json"), "w"))   # Zentrum (Cu, -Cw, 1,5): w = Cw
    cv2.imwrite(os.path.join(ff, "relief_f00.png"), rel)
    json.dump(dict(fassaden=[dict(id="f00", o=[0, 0], d=[1, 0], n=[0, -1], raster=dict(u0=U0, z1=Z1, zelle=C))]), open(os.path.join(ff, "fassaden.json"), "w"))
    ob = os.path.join(d, "objekt.json"); json.dump({}, open(ob, "w"))
    json.dump(dict(korrekturen=[dict(art="wandversatz", id="wl_f00", o=[0, 0], n=[0, -1], w_soll=WB, angenommen=True, quelle="tools/wandlage_fotokanten.py")]),
              open(os.path.join(au, "schleife_korrekturen.json"), "w"))
    fa = os.path.join(au, "fenster_auto.json"); json.dump(dict(f00=dict(o=[0, 0], d=[1, 0], n=[0, -1], fenster=fenster)), open(fa, "w"))
    return d, ff, ob, fa


def test_laibung():
    U0, U1, Z0, Z1, C = -3.0, 3.0, 9.0, 13.0, 0.01; T = 0.50; b = (-0.3, 0.3)
    KAM = [(-12.0, 30.0), (-8.0, 15.0), (-6.0, 8.0), (9.0, 20.0), (7.0, 9.0), (5.0, 6.0)]

    def ortho(Cu, Cw, n_):
        rng = np.random.default_rng(n_); H_, W_ = int((Z1 - Z0) / C), int((U1 - U0) / C)
        g = np.full((H_, W_), 200.0) + rng.normal(0, 2, (H_, W_)); rel = np.full((H_, W_), int(round((WB + 10) * 1000)), np.uint16)
        uu = U0 + C * (np.arange(W_) + 0.5); zz = Z1 - C * (np.arange(H_) + 0.5)
        j = (uu >= b[0]) & (uu <= b[1]); i = (zz >= 10.0) & (zz <= 11.8)
        lam = (Cw - (WB - T)) / (Cw - WB); ub = Cu + lam * (uu - Cu)             # Strahl durch die Modellflaeche (u, s = WB) bis zum Laden w = WB - T
        g[np.ix_(i, j)] = np.where((ub >= b[0]) & (ub <= b[1]), 60.0, 235.0)[j][None, :]
        return np.clip(g, 1, 255).astype(np.uint8), rel
    fe = [dict(u0=b[0], u1=b[1], z0=10.0, z1=11.8, tiefe=0.12, tiefe_quelle="ANNAHME")]
    d, ff, ob, fa = grundordner("test_nwb_laib_", KAM, ortho, U0, Z1, C, fe)
    r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(H, "laibung_aus_fotos.py"), fa, ff, ob], capture_output=True, text=True)
    q = json.load(open(fa))["f00"]["fenster"][0]; L = q.get("laibung") or {}
    pruef(r.returncode == 0 and abs(L.get("tiefe_ab_wand", -9) - T) <= 0.04,
          f"A Laibung ab der gebauten Wand {L.get('tiefe_ab_wand')} m (soll {T}, Wand {WB}), {L.get('fotos')} Fotos, rc {r.returncode} {r.stdout.strip()[-160:]} {r.stderr[-200:]}")
    shutil.rmtree(d, ignore_errors=True)


def test_sohlbank():
    U0, U1, Z0, Z1, C = -4.0, 4.0, 9.3, 12.0, 0.01
    SB = [dict(u0=-3.05, u1=-0.95, z0=10.0, z1=10.08, d=0.08), dict(u0=0.95, u1=3.05, z0=10.0, z1=10.08, d=0.08)]
    FE = [dict(u0=-2.3, u1=-1.7, z0=10.12, z1=11.6, nische=dict(u0=-3.0, u1=-1.0, z0=10.08, z1=11.9, tiefe=0.07)),
          dict(u0=1.7, u1=2.3, z0=10.12, z1=11.6, nische=dict(u0=1.0, u1=3.0, z0=10.08, z1=11.9, tiefe=0.07))]
    KAM = [(-10.0, 30.0), (-6.0, 22.0), (-3.0, 14.0), (0.0, 9.0), (2.0, 11.0), (5.0, 18.0), (9.0, 26.0), (1.0, 7.5), (-1.0, 40.0), (4.0, 8.0)]

    def ortho(Cu, Cw, n_):
        from scipy import ndimage as ndi
        rng = np.random.default_rng(n_); H_, W_ = int((Z1 - Z0) / C), int((U1 - U0) / C)
        uu = U0 + C * (np.arange(W_) + 0.5); zz = Z1 - C * (np.arange(H_) + 0.5); UU, ZZ = np.meshgrid(uu, zz)
        g = np.full((H_, W_), 205.0)
        for f in FE:
            N = f["nische"]; g[(UU >= N["u0"]) & (UU <= N["u1"]) & (ZZ >= N["z0"]) & (ZZ <= N["z1"])] = 225.0
            g[(UU >= f["u0"]) & (UU <= f["u1"]) & (ZZ >= f["z0"]) & (ZZ <= f["z1"])] = 70.0
        for s in SB:                                                       # Strahl Kamera -> Modellflaeche (u, WB, z): Punkt bei Tiefe w zwischen Wand und Vorderkante
            for w in np.linspace(WB, WB + s["d"], 17):
                f_ = (Cw - w) / (Cw - WB); uw = Cu + (UU - Cu) * f_; zw = 1.5 + (ZZ - 1.5) * f_
                g[(uw >= s["u0"]) & (uw <= s["u1"]) & (zw >= s["z0"]) & (zw <= s["z1"])] = 55.0
        g = ndi.gaussian_filter(g, 1.5) + rng.normal(0, 2, g.shape)
        return np.clip(g, 1, 255).astype(np.uint8), np.full((H_, W_), int(round((WB + 10) * 1000)), np.uint16)
    d, ff, ob, fa = grundordner("test_nwb_sb_", KAM, ortho, U0, Z1, C, FE)
    r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(H, "sohlbank_aus_fotos.py"), fa, ff, ob], capture_output=True, text=True)
    J = json.load(open(fa))["f00"]["fenster"]
    for q, s in zip(J, SB):
        S = q.get("sohlbank") or {}
        pruef(r.returncode == 0 and abs(S.get("z0", -9) - s["z0"]) <= 0.03 and abs(S.get("z1", -9) - s["z1"]) <= 0.03,
              f"B Sohlbank u {q['u0']}: Hoehe {S.get('z0')}..{S.get('z1')} (soll {s['z0']}..{s['z1']}, Wand {WB}), Auskragung {S.get('auskragung')}, rc {r.returncode} {r.stderr[-200:]}")
    shutil.rmtree(d, ignore_errors=True)


def test_bau():
    import bauteile as BT
    W = BT.Wand([0, 0], [1, 0], aussen=[0, -5]); wand = W.kasten(-4, 4, 0, 12, -1.0, -0.15)
    k, v = BT.sohlbank(wand, W, dict(u0=0.95, u1=3.05, z0=10.0, z1=10.05, auskragung=0.04), druck_min=0.0696)
    dv = k.volume() - wand.volume(); soll = 2.1 * 0.05 * 0.04
    pruef(abs(dv - soll) < 0.02 * soll + 1e-5 and any("unter Druckmindestmass" in x for x in v), f"C Sohlbank-Fotomass 0,04 x 0,05 gebaut: Zuwachs {dv:.5f} m3 (soll {soll:.5f}), Vermerke {v}")


def test_form():
    import nischen_fenster as NF
    alt_ff = NF.form_fotos
    try:
        for stimmen, alt, soll in (({"korb": 8, "rund": 6, "stich": 1}, "korb", "rund"), ({"korb": 14, "rund": 2}, "korb", "korb"), ({"gerade": 10, "rund": 7}, "gerade", "gerade")):
            NF.form_fotos = lambda *a_, st=stimmen, **k_: (dict(st), {})
            r = dict(bogen=dict(form=alt, kaempfer=10.9, scheitel=11.9), kaempfer_je_form=dict(rund=10.9, korb=10.95, gerade=11.9, stich=11.0))
            NF.form_bestaetigen(r, [("x", None)], (0, 2, 10, 11.9))
            pruef(r["bogen"]["form"] == soll, f"D Fotostimmen {stimmen}: Form {r['bogen']['form']} (soll {soll}) {r.get('form_gleichstand', '')}")
    finally: NF.form_fotos = alt_ff


def test_freiraeume():
    import bauteile as BT, fassaden_kette as FK
    d = temp_ordner("test_nwb_frei_"); fa = os.path.join(d, "fenster_bau.json")
    N = dict(u0=-1.0, u1=1.0, z0=10.0, z1=12.4, bogen=dict(form="rund", kaempfer=11.4, scheitel=12.4), tiefe=0.12)
    json.dump(dict(f00=dict(o=[0, 0], d=[1, 0], n=[0, -1], fenster=[dict(u0=-0.3, u1=0.3, z0=10.0, z1=11.6, bogen=dict(form="rund", kaempfer=11.3, scheitel=11.6), nische=N)])), open(fa, "w"))
    W = BT.Wand([0, 0], [1, 0], aussen=[0, -5]); platte = W.kasten(-3, 3, 9, 13, WB - 0.04, WB)          # Reliefplatte vor dem Nischengrund
    pl = platte
    for n_, k_ in FK.freiraeume(fa, 0.4): pl = pl - k_
    weg = platte.volume() - pl.volume(); soll = (2.0 * 1.4 + np.pi * 1.0 ** 2 / 2) * 0.04            # Nischenumriss: Rechteck bis Kaempfer + Halbkreis
    pruef(abs(weg - soll) < 0.03 * soll, f"E Reliefplatte ueber der Nische offen: {weg:.4f} m3 (soll {soll:.4f}; nur Fensterrechteck waere {0.6 * 1.6 * 0.04:.4f})")
    shutil.rmtree(d, ignore_errors=True)


def test_rueckwand():
    """F (25.11.2026, Testbau Kopie: nach E war die Nische offen, rueckwaende fand 'keine Wandschale im Umfeld' -> Durchblick ins Hohlinnere): hohle Schale 0,10 m,
    in der Nische 0,15 m zurueckgesetzt, Fenster durch die Schale. Mit 'umfeld' = Nische muss die Rueckwand entstehen."""
    import bauteile as BT
    W = BT.Wand([0, 0], [1, 0], aussen=[0, -5])
    Nk = (-1.0, 1.0, 10.0, 12.4); Fk = (-0.3, 0.3, 10.0, 11.6)
    k = W.kasten(-4, 4, 8, 14, -0.10, 0.0) - W.kasten(*Nk, -0.15, 0.05) + W.kasten(*Nk, -0.25, -0.15) - W.kasten(*Fk, -2.0, 0.05)
    k2, info = BT.rueckwaende(k, [(W, *Fk, -0.69, dict(tiefe=0.69, umfeld=Nk))], 0.12, 0.1)
    i0 = info[0] if info else {}
    pruef("fehlt" not in i0 and k2.volume() > k.volume() + 0.6 * 1.6 * 0.1 * 0.9 and abs(i0.get("tiefe_ist", 0) - (i0.get("vorn", 0) + 0.69)) < 0.05,
          f"F Rueckwand hinter Fenster in Nische: {i0}")


def main():
    for t in (test_laibung, test_sohlbank, test_bau, test_form, test_freiraeume, test_rueckwand):
        try: t()
        except Exception as e: pruef(False, f"{t.__name__}: {type(e).__name__}: {e}")
    print(f"test_nische_wandbezug: {F_} Fehler"); return 1 if F_ else 0


if __name__ == "__main__": sys.exit(main())
