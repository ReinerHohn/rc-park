#!/usr/bin/env python3
"""test_gewaende_vorderseite.py - synthetischer Test KET55 (04.12.2026, Bestand-Tor TOR55 Tuer f04 auf dem runden Treppenturm), < 10 s, nur CPU.

Befund: das Portal wurde auf den SCHEITEL des Modell-Rundkoerpers gelegt (bauteile.loch_gewaende_spaet Scheitel-Regel / zylinder_tuer_spaet max(ws)+RUND_VOR),
die Fotokanten zeigen es eben ~0,15-0,2 m dahinter. Teile:
  A tools/gewaende_vorderseite.kante_triangulieren: Kante (u0, w0) aus Einzelfoto-Kanten verschiedener Kameras (Ebene w = 0) zurueckrechnen; nur frontale Kameras
    -> 'Tiefe nicht bestimmt'; Ausreisser stoert nicht. vorderseite(): beide Seiten einig -> Mittel, verschieden tief -> kein Mass.
  B bauteile.loch_gewaende_spaet: Zylinder (Scheitel w +0,15) vor der Tuer, gemessene Vorderseite w +0,02 -> Portal (Laibungsseite und Sturz) bei +0,02, Loch bis
    ws - Laibung, Zylinder ausserhalb des Umrisses unveraendert. ROTE PROBE: GEWAENDE_VORDERSEITE=0 (alter Stand) gibt +0,15 (Scheitel). Ohne gueltige
    gestalt_quelle wird die Vorderseite nicht genutzt.
  C bauteile.zylinder_tuer_spaet: Stirn r_gewaende 0,05 hinter dem Mantelscheitel -> Portalvorderseite = Stirn (nicht Scheitel), Mantel ausserhalb unveraendert.
"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["RCPARK_GEWAENDE_BAUART"] = "erhaben"
from pfade import temp_ordner
import gewaende_vorderseite as GV
import gestalt_quelle as GQ

F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def nahe(a, b, tol): return a is not None and abs(a - b) <= tol


def strahlen(u0, w0, kams):
    """Einzelkante je Kamera in der Ebene w = 0 fuer den Punkt (u0, w0)."""
    return [dict(foto=k, wert=round(cu + (u0 - cu) * cw / (cw - w0), 4), ebene_w=0.0) for k, (cu, cw) in kams.items()]


def teil_a():
    o, d, n = np.zeros(2), np.array([1.0, 0.0]), np.array([0.0, 1.0])
    kams = {"li": (-3.9, 4.4), "fr": (1.5, 7.4), "re1": (6.5, 5.0), "re2": (6.9, 7.4), "mi": (3.5, 7.8)}
    r = GV.kante_triangulieren(strahlen(1.34, -0.01, kams), kams, o, d, n)
    pruef(nahe(r.get("u"), 1.34, 0.01) and nahe(r.get("w"), -0.01, 0.02), f"A: Kante (1,34 / -0,01) trianguliert -> {r}")
    e = strahlen(-0.02, 0.15, kams); e[1]["wert"] += 0.2                      # ein Ausreisser
    r = GV.kante_triangulieren(e, kams, o, d, n)
    pruef(nahe(r.get("u"), -0.02, 0.01) and nahe(r.get("w"), 0.15, 0.02) and r.get("einig") == 4, f"A: Ausreisser stoert nicht, Tiefe +0,15 gefunden -> {r}")
    fr = {"a": (0.5, 7.0), "b": (0.6, 7.2), "c": (0.4, 6.9)}
    r = GV.kante_triangulieren(strahlen(1.0, 0.1, fr), fr, o, d, n)
    pruef("Tiefe nicht bestimmt" in r.get("grund", ""), f"A: nur frontale Kameras -> keine Tiefe ({r.get('grund')})")
    w, g = GV.vorderseite({"links": dict(u=0.0, w=0.02), "rechts": dict(u=1.3, w=-0.01)})
    pruef(nahe(w, 0.005, 1e-6) and g is None, f"A: beide Seiten einig -> Vorderseite {w}")
    w, g = GV.vorderseite({"links": dict(u=0.0, w=0.15), "rechts": dict(u=1.3, w=-0.01)})
    pruef(w is None and "verschieden tief" in g, f"A: Seiten 0,16 m verschieden tief -> kein Mass ({g})")
    w, g = GV.vorderseite({"links": dict(grund="x"), "rechts": dict(u=1.3, w=-0.01)})
    pruef(w is None, "A: eine Seite ungemessen -> kein Mass")


def teil_b():
    from bauteile import fenster_aus_json, loch_gewaende_spaet, _oberflaeche_w, Wand
    from manifold3d import Manifold as M
    W = Wand((0.0, 0.0), (1.0, 0.0), aussen=(0.0, 1.0))
    gq = GQ.messung("gewaende_vorderseite", fotos=["a", "b", "c", "d"], n_fotos=4, w=0.02)

    def lauf(vs, umgeb=None):
        d5 = temp_ordner("test_vorderseite_")
        tuer = dict(u0=0.15, u1=1.15, z0=0.3, z1=2.45, art="tuer", stimmen_min=3, tiefe=0.25, tiefe_quelle="Ebenen-Sweep", loch=dict(u0=0.15, u1=1.15, z0=0.3, z1=2.45),
                    bogen=dict(form="gerade", kaempfer=2.45, scheitel=2.45),
                    gewaende=dict(umriss=[[-0.05, 0.3], [1.35, 0.3], [1.35, 2.8], [-0.05, 2.8]], hoehe=0.07, hoehe_quelle="ANNAHME Druckmindestmass", **({"vorderseite": vs} if vs else {})))
        f5 = os.path.join(d5, "fenster_auto.json"); json.dump({"f04": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], fenster=[tuer])}, open(f5, "w"))
        wand = M.cube((8.0, 3.0, 8.0)).translate((-4.0, -3.0, 0.0)); kf, _ = fenster_aus_json(wand, f5)
        zyl = M.cylinder(6.0, 1.95, 1.95, 96).translate((0.6, -1.8, 0.0))             # Scheitel w = +0,15 bei u 0,6
        alt = os.environ.get("GEWAENDE_VORDERSEITE")
        if umgeb is not None: os.environ["GEWAENDE_VORDERSEITE"] = umgeb
        try: k, b = loch_gewaende_spaet(kf + zyl, f5)
        finally:
            if alt is None: os.environ.pop("GEWAENDE_VORDERSEITE", None)
            else: os.environ["GEWAENDE_VORDERSEITE"] = alt
        return _oberflaeche_w(k, W, [(0.0, 1.5), (0.6, 2.6), (0.6, 1.5), (2.8, 1.5), (0.6, 3.2), (1.3, 1.0)]), b

    vs = dict(w=0.02, links=dict(u=-0.05, w=0.03), rechts=dict(u=1.35, w=0.01), gestalt_quelle=gq)
    s, b = lauf(vs)
    pruef(nahe(s[0], 0.02, 0.01) and nahe(s[1], 0.02, 0.01) and nahe(s[5], 0.02, 0.01),
          f"B: Portal an der gemessenen Vorderseite +0,02 (Seite {s[0]}, Sturz {s[1]}, rechts {s[5]}) - nicht am Zylinderscheitel +0,15")
    pruef(nahe(s[2], -0.25, 0.02), f"B: Loch bis ws - Laibung (w {s[2]}, soll -0,25)")
    pruef(nahe(s[3], 0.0, 0.01) and nahe(s[4], 0.15, 0.01), f"B: Wand/Zylinder ausserhalb des Umrisses unveraendert (w {s[3]}, {s[4]})")
    pruef(any("aus Fotokanten" in str(x.get("hinweis", "")) for x in b), "B: Beleg nennt die Vorderseite aus Fotokanten")
    s0, _ = lauf(vs, umgeb="0")
    pruef(nahe(s0[1], 0.15, 0.01), f"B ROTE PROBE: alter Stand (GEWAENDE_VORDERSEITE=0) legt das Portal auf den Scheitel (Sturz {s0[1]}, 0,15)")
    s1, _ = lauf(dict(vs, gestalt_quelle=None))
    pruef(nahe(s1[1], 0.15, 0.01), f"B: Vorderseite ohne gueltige gestalt_quelle wird nicht genutzt (Sturz {s1[1]})")


def teil_c():
    from bauteile import zylinder_tuer_spaet, _oberflaeche_w, Wand
    from manifold3d import Manifold as M
    d = temp_ordner("test_vorderseite_zyl_"); p = os.path.join(d, "zylinder_oeffnungen.json")
    R = 1.665
    o = dict(gueltig=True, gestalt_quelle=GQ.messung("zylinder_oeffnung_mass", fotos=["a", "b", "c"], n_fotos=3), art="tuer", rund_id="r0", az_frontal=90.0,
             y0=-0.45, y1=0.45, z0=0.3, z1=2.4, r_blatt=R - 0.3, r_gewaende=R - 0.05, g_y0=-0.68, g_y1=0.68, g_z1=2.9)
    json.dump(dict(achse=[0.0, 0.0], oeffnungen=[o]), open(p, "w"))
    zyl = M.cylinder(6.0, R, R, 192)
    W = Wand((-3.0, 0.0), (3.0, 0.0), aussen=(0.0, 1.0))                          # w = y (Normale +y bei az 90)
    k, b = zylinder_tuer_spaet(zyl, p)
    s = _oberflaeche_w(k, W, [(3.0 - 0.6, 1.5), (3.0, 2.6), (3.0, 1.5), (3.0, 3.5)], w_von=3.0)
    pruef(nahe(s[0], R - 0.05, 0.01) and nahe(s[1], R - 0.05, 0.01), f"C: Portal-Vorderseite = Stirn r_gewaende {R - 0.05:.3f} (Seite {s[0]}, Sturz {s[1]}) - nicht Scheitel {R}")
    pruef(nahe(s[2], R - 0.3, 0.01), f"C: Tuerblatt bei r_blatt (w {s[2]})")
    pruef(nahe(s[3], R, 0.01), f"C: Mantel ueber dem Portal unveraendert (w {s[3]})")
    os.environ["GEWAENDE_VORDERSEITE"] = "0"
    try: k0, _ = zylinder_tuer_spaet(zyl, p)
    finally: os.environ.pop("GEWAENDE_VORDERSEITE", None)
    s0 = _oberflaeche_w(k0, W, [(3.0, 2.6)], w_von=3.0)
    pruef(nahe(s0[0], R, 0.01), f"C ROTE PROBE: alter Stand legt das Portal auf den Scheitel (Sturz {s0[0]})")


def main():
    teil_a(); teil_b(); teil_c()
    print(f"test_gewaende_vorderseite: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
