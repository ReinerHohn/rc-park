#!/usr/bin/env python3
"""test_loch_tuer_bestandsschutz.py - Rot-Probe Befund Kette 1129c-1130b (30.11.2026, Bestand-Tor rc 5): Tuer Treppenturm Nord f04 fehlt, F1 0,727 -> 0,28
("BAUTEIL fenster f04 (Nord, u +0.49, z 1.37, 0.68 x 2.17 m) fehlt gegenueber Bestand").
Ursache (Tauschtest, gleicher Code tools/oeffnungen_wandbild.py seit 24.11.): Parallaxen-Sweep der Tuerzone 1129a Tiefe +0,04 (innen -0,04, Ring -0,08),
1130b +0,06 (Ring -0,10, EIN Sweep-Schritt 0,02 m) -> 'flach' = Tiefe < loch_stufe 0,06 kippte auf False. loch_gewaende.tueren nahm nur flache Tueren, und
kein anderer Verbraucher baut eine nicht flache Aussentuer (oeffnungen_aus_wandbild nur Innenwaende/Laube) -> Tuer still verloren.
Methode (Spec Invariante 7, EINE Rueckprojektion entscheidet; wie tests/test_schlitze_bestandsschutz.py): eine Tuer, die nur die WEICHE Tiefenschwelle
ausschliesst und ein Bauteil des besten Stands deckt, wird gemessen (Loch/Gewaende aus dem Wandbild DIESES Laufs); Verwurf nur bei Rueckprojektion 'erfunden'.
Synthetische Wand aus tools/test_loch_gewaende.py (Fall 3: Tuer im Sandsteinportal), Tuer in oeffnungen_aussen mit tiefe 0,06, flach False.
  1. mit Bestand (Tuer, Standardpfad <objekt>/bestand/bauteile.json), Rueckprojektion ohne Zone: Tuer gemessen, Loch = Tuerblatt, 'bestand_schutz' im Eintrag.
     ROT-Probe des alten Codes (LOCH_MODUL=<alte loch_gewaende.py>): keine Tuer.
  2. Gegenprobe ohne Bestand: keine Tuer, aber Bericht 'NICHT GEMESSEN' (kein stiller Verlust).
  3. Gegenprobe Bestand + Rueckprojektion meldet 'erfunden': keine Tuer.
  4. Gegenprobe flache Tuer ohne Bestand: wie bisher gemessen (Verhalten unveraendert).
Aufruf: python3 tests/test_loch_tuer_bestandsschutz.py (venv mit cv2/scipy, < 20 s).
"""
import sys, os, json, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(os.path.dirname(HIER), "tools"); sys.path.insert(0, T)
from pfade import temp_ordner
_m = os.environ.get("LOCH_MODUL")
if _m:
    _s = importlib.util.spec_from_file_location("loch_gewaende", _m); LG = importlib.util.module_from_spec(_s); _s.loader.exec_module(LG)
else:
    import loch_gewaende as LG
import test_loch_gewaende as TL

ZONE = [1.95, 3.65, -0.02, 2.65]          # Erkennerkasten der Tuer (Fall 3 in test_loch_gewaende)
n_ok = 0


def ok(b, t):
    global n_ok
    if not b: print("FEHLER:", t); sys.exit(1)
    n_ok += 1; print("    ok", t)


def aufbau(name, tuer, bestand=None, rp=None):
    import cv2, numpy as np
    d = temp_ordner(name); fo, ff, au = (os.path.join(d, x) for x in ("fassade", "fassade_fein", "audit"))
    for p in (fo, ff, au): os.makedirs(p)
    rast = dict(u0=TL.U0, z1=TL.Z1, zelle=TL.C, nu=int((TL.U1 - TL.U0) / TL.C), nz=int((TL.Z1 - TL.Z0) / TL.C))
    fas = dict(fassaden=[dict(id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], u=[TL.U0, TL.U1], z=[TL.Z0, TL.Z1],
                              polys_uz=[[[TL.U0, TL.Z0], [TL.U1, TL.Z0], [TL.U1, TL.Z1], [TL.U0, TL.Z1]]], raster=rast)])
    for p in (ff, fo): json.dump(fas, open(os.path.join(p, "fassaden.json"), "w"))
    cv2.imwrite(os.path.join(ff, "ortho_f00_fein.png"), TL.bild())
    json.dump(dict(fassaden={"f00": dict(elemente=[])}), open(os.path.join(fo, "elemente.json"), "w"))
    c4 = 0.04; H4, W4 = int((TL.Z1 - TL.Z0) / c4), int((TL.U1 - TL.U0) / c4)
    uu = TL.U0 + c4 * (np.arange(W4) + 0.5); zz = TL.Z1 - c4 * (np.arange(H4) + 0.5); UU, ZZ = np.meshgrid(uu, zz)
    w = np.zeros((H4, W4)); w[(UU >= 2.0) & (UU <= 3.6) & (ZZ <= 2.6)] = 0.05; w[(UU >= 2.3) & (UU <= 3.3) & (ZZ <= 2.2)] = -0.30
    np.savez(os.path.join(fo, "tiefe_f00.npz"), w=w, gut=np.ones_like(w, bool), sicher=np.ones_like(w), u0=TL.U0, z1=TL.Z1, zelle=c4)
    fa = os.path.join(au, "fenster_auto.json")
    json.dump({"f00": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], fenster=[])}, open(fa, "w"))
    oa, ob = os.path.join(au, "oeffnungen_aussen.json"), os.path.join(au, "oeffnungen_auto.json")
    json.dump({"f00": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], oeffnungen=[dict(klasse="tuer", zone=ZONE, **tuer)])}, open(oa, "w"))
    json.dump({"f00": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], oeffnungen=[])}, open(ob, "w"))
    if bestand is not None:                                     # Standardpfad der Kette: <objekt>/bestand/bauteile.json, Rueckprojektion im Bestands-Audit
        bd = os.path.join(d, "bestand"); ba = os.path.join(bd, "audit"); os.makedirs(ba)
        json.dump(dict(audit=ba, bauteile=bestand), open(os.path.join(bd, "bauteile.json"), "w"))
        json.dump(dict(zonen=rp or {}), open(os.path.join(ba, "endmodell_tor.json"), "w"))
    rc = LG.main([fa, fo, ff, "--oeffnungen", oa, "--oeffnungen_auto", ob])
    J = json.load(open(fa))["f00"]["fenster"]; B = json.load(open(os.path.join(au, "loch_gewaende.json"))).get("f00", [])
    return rc, next((e for e in J if e.get("art") == "tuer"), None), B


NICHT_FLACH = dict(tiefe=0.06, tiefe_innen=-0.04, tiefe_ring=-0.10, ncc_innen=0.93, flach=False)     # wie 1130b f04
BESTAND = [dict(familie="fenster", fassade="f00", u0=2.25, u1=3.35, z0=0.0, z1=2.25)]                 # Tuer des besten Stands (Loch 1129a)


def main():
    print("1. nicht flache Tuer + Bestandsbauteil, Rueckprojektion ohne Zone")
    rc, e, B = aufbau("test_tuer_bs1_", NICHT_FLACH, BESTAND)
    ok(e is not None, f"Tuer gemessen trotz weicher Tiefenschwelle (rc {rc}; alter Code: keine Tuer = Befund 1130b)")
    ok(TL.nahe(e["u0"], 2.3, 0.04) and TL.nahe(e["u1"], 3.3, 0.04) and TL.nahe(e["z1"], 2.2, 0.04), f"Loch = Tuerblatt aus dem Wandbild u {e['u0']:.2f}..{e['u1']:.2f} z1 {e['z1']:.2f}")
    ok(bool(e.get("bestand_schutz")) and not e["bestand_schutz"]["erfunden"], f"Grund im Eintrag: {str(e.get('bestand_schutz'))[:120]}")
    ok(any("BESTANDSSCHUTZ" in r.get("urteil", "") for r in B), "Bericht nennt BESTANDSSCHUTZ")
    print("2. Gegenprobe ohne Bestand")
    rc, e, B = aufbau("test_tuer_bs2_", NICHT_FLACH)
    ok(e is None, "ohne Bestandsbauteil keine Tuer (weiche Schwelle gilt)")
    ok(any(r.get("urteil", "").startswith("NICHT GEMESSEN") for r in B), f"kein stiller Verlust: {[r.get('urteil', '')[:70] for r in B]}")
    print("3. Gegenprobe Bestand + Rueckprojektion 'erfunden'")
    rp = {"fenster_f00_tuer": dict(urteil="ERFUNDEN", befunde=["erfunden"], fassade="f00", geo=dict(u0=2.2, u1=3.4, z0=0.0, z1=2.3))}
    rc, e, B = aufbau("test_tuer_bs3_", NICHT_FLACH, BESTAND, rp)
    ok(e is None, "Rueckprojektion am Bestand 'erfunden' -> keine Tuer")
    ok(any("ERFUNDEN" in r.get("urteil", "") for r in B), "Grund im Bericht")
    print("4. Gegenprobe flache Tuer ohne Bestand (unveraendert)")
    rc, e, B = aufbau("test_tuer_bs4_", dict(tiefe=0.04, flach=True))
    ok(e is not None and not e.get("bestand_schutz"), "flache Tuer wie bisher gemessen, ohne Bestandsschutz-Vermerk")
    print(f"test_loch_tuer_bestandsschutz: {n_ok} ok, 0 Fehler"); return 0


if __name__ == "__main__": sys.exit(main())
