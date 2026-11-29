#!/usr/bin/env python3
"""test_nische_geschwister_zone.py - Geschwister-Regel in tools/nischen_fenster.py vergleicht ZONE gegen ZONE (29.11.2026), < 15 s, nur CPU.

Anlass: Kettenlauf schwabentor-1122 1129b, Nordwand f00 - das LINKE Rundbogenfenster (1129a gebaut) fehlte. Der Erkenner hatte fuer die linke Nische nur den
Bogenkasten (2,19 m), der innere Fensterkasten fiel weg. Die Geschwister-Regel verglich diese ERKENNERZONE mit der GEMESSENEN Nische des rechten Paars (1,64 m):
|0,55| > 0,25 x 2,19 = 0,547 -> kein Geschwister -> Zone still verworfen (kein Berichteintrag).
Synthetische Wand (1 cm/px): A Rundbogennische 2,00 m mit Rundbogenfenster 0,60 m, NUR Aussenkasten 2,20 m (kein innerer Kasten);
B Rundbogennische 1,50 m mit Fenster 0,60 m, Kaesten aussen 1,90 m / innen. Gemessene B-Nische 1,50 gegen A-Zone 2,20 = 32 % > 25 % (alter Weg ROT),
B-Zone 1,90 gegen A-Zone 2,20 = 14 % (neuer Weg GRUEN). Zusaetzlich: E eine Zone 1,30 m ohne inneren Kasten (41 % Abweichung) -> Berichtzeile 'ohne_paar'
(NICHT GEBAUT, nicht still).
Rote Probe gegen den alten Stand:  NF_PFAD=<alte nischen_fenster.py> python3 tools/test_nische_geschwister_zone.py  -> rc 1.
"""
import sys, os, json, importlib.util, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner

pfad = os.environ.get("NF_PFAD") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "nischen_fenster.py")
spec = importlib.util.spec_from_file_location("nischen_fenster_t", pfad); NF = importlib.util.module_from_spec(spec); spec.loader.exec_module(NF)

U0, U1, Z0, Z1, C = -4.0, 6.0, 20.0, 28.0, 0.01
F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


NISCHEN = [(-3.0, -1.0, 23.0, 24.4, 25.4, -2.3, -1.7, 24.5, 24.8),      # A: uL uR Sohle Kaempfer Scheitel | Fenster uL uR Kaempfer Scheitel
           (1.25, 2.75, 23.0, 24.65, 25.4, 1.7, 2.3, 24.5, 24.8)]        # B


def bild():
    rng = np.random.default_rng(11); H, W = int((Z1 - Z0) / C), int((U1 - U0) / C)
    g = np.full((H, W), 180.0) + rng.normal(0, 2.0, (H, W))
    uu = U0 + C * (np.arange(W) + 0.5); zz = Z1 - C * (np.arange(H) + 0.5); UU, ZZ = np.meshgrid(uu, zz)

    def rund(uL, uR, zs, zk, zt):
        a = (uR - uL) / 2; m = (uL + uR) / 2
        return (UU >= uL) & (UU <= uR) & (ZZ >= zs) & ((ZZ <= zk) | (((UU - m) / a) ** 2 + ((ZZ - zk) / (zt - zk)) ** 2 <= 1))
    for n in NISCHEN:
        g[rund(*n[:5])] = 160; g[rund(n[5], n[6], n[2], n[7], n[8])] = 60
    return np.clip(g, 0, 255).astype(np.uint8), (UU, ZZ, rund)


def tiefe():
    c = 0.04; H, W = int((Z1 - Z0) / c), int((U1 - U0) / c)
    uu = U0 + c * (np.arange(W) + 0.5); zz = Z1 - c * (np.arange(H) + 0.5); UU, ZZ = np.meshgrid(uu, zz); w = np.zeros((H, W), np.float32)
    for (uL, uR, zs, zk, zt, fL, fR, fk, ft) in NISCHEN:
        a = (uR - uL) / 2; m = (uL + uR) / 2
        w[(UU > uL) & (UU < uR) & (ZZ > zs) & ((ZZ < zk) | (((UU - m) / a) ** 2 + ((ZZ - zk) / (zt - zk)) ** 2 < 1))] = -0.15
        a = (fR - fL) / 2; m = (fL + fR) / 2
        w[(UU > fL) & (UU < fR) & (ZZ > zs) & ((ZZ < fk) | (((UU - m) / a) ** 2 + ((ZZ - fk) / (ft - fk)) ** 2 < 1))] = -0.35
    return dict(w=w, gut=np.ones_like(w, bool), sicher=np.ones_like(w), u0=U0, z1=Z1, zelle=c)


def main():
    import cv2
    d = temp_ordner("test_nische_geschw_"); fo = os.path.join(d, "fassade"); ff = os.path.join(d, "fassade_fein"); au = os.path.join(d, "audit")
    for x in (fo, ff, au): os.makedirs(x)
    cv2.imwrite(os.path.join(ff, "ortho_f00.png"), bild()[0]); np.savez(os.path.join(fo, "tiefe_f00.npz"), **tiefe())
    json.dump(dict(fassaden=[dict(id="f00", raster=dict(u0=U0, z1=Z1, nu=int((U1 - U0) / C), nz=int((Z1 - Z0) / C), zelle=C))]), open(os.path.join(ff, "fassaden.json"), "w"))
    el = [dict(klasse="bogen", u0=-3.12, u1=-0.92, z0=22.95, z1=25.50, stimmen=4),                                   # A: nur Aussenkasten (innerer Kasten fehlt)
          dict(klasse="bogen", u0=1.05, u1=2.95, z0=23.00, z1=25.55, stimmen=4), dict(klasse="fenster", u0=1.68, u1=2.33, z0=23.05, z1=24.85, stimmen=5),   # B
          dict(klasse="bogen", u0=4.0, u1=5.3, z0=23.0, z1=25.5, stimmen=3)]                                         # E: 1,30 m ohne Innenkasten, ohne Kanten
    json.dump(dict(fassaden=dict(f00=dict(elemente=el))), open(os.path.join(fo, "elemente.json"), "w"))
    fa = os.path.join(au, "fenster_auto.json")
    json.dump(dict(f00=dict(o=[0, 0], d=[1, 0], n=[0, -1], fotos=[], fenster=[])), open(fa, "w"))
    sys.argv = ["nischen_fenster.py", fa, fo, ff]
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()): rc = NF.main()
    J = sorted(json.load(open(fa))["f00"]["fenster"], key=lambda q: q["u0"]); R = json.load(open(os.path.join(au, "nischen_fenster.json")))["f00"]
    pruef(rc == 0, f"rc {rc}")
    nb = [q for q in J if q.get("nische")]
    pruef(len(nb) == 2, f"2 Fenster mit Nische gebaut (ist {len(nb)}: " + ", ".join(f"u {q['u0']:+.2f}..{q['u1']:+.2f}" for q in J) + ")")
    A = [q for q in nb if q["u1"] < 0]
    if A:
        q = A[0]; N = q["nische"]
        pruef(abs(q["u0"] + 2.3) <= 0.05 and abs(q["u1"] + 1.7) <= 0.05 and q["bogen"]["form"] == "rund", f"A Fenster u {q['u0']:+.2f}..{q['u1']:+.2f} {q['bogen']['form']} (soll -2,30..-1,70 rund)")
        pruef(abs(N["u0"] + 3.0) <= 0.05 and abs(N["u1"] + 1.0) <= 0.05, f"A Nische u {N['u0']:+.2f}..{N['u1']:+.2f} (soll -3,00..-1,00; Umriss aus Kanten HIER, nicht vom Geschwister)")
    else: pruef(False, "A (linke Nische ohne Innenkasten) fehlt - Geschwister-Regel Kasten gegen Messung")
    oh = [r for r in R if r.get("art") == "ohne_paar" and r["zone_aussen"][0] > 3.5]
    pruef(len(oh) == 1 and oh[0]["urteil"].startswith("NICHT GEBAUT"), "E ohne Geschwister -> Berichtzeile 'NICHT GEBAUT' statt still: " + (oh[0]["urteil"][:90] if oh else "keine"))
    pruef(not any(q["u0"] > 3.5 for q in J), "E nicht gebaut")
    import shutil; shutil.rmtree(d, ignore_errors=True)
    print(f"test_nische_geschwister_zone: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
