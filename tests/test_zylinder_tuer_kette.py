#!/usr/bin/env python3
"""test_zylinder_tuer_kette.py - KET51 (02.12.2026): Tuer auf dem RUNDEN Treppenturm (Schwabentor f04) kam in Kette 1201e zackig heraus - das Portal war der
ebene Wandbild-Umriss der Farbmaske auf der Facette f04 (loch_gewaende), obwohl tools/zylinder_oeffnung_mass.py (V3-Rezept: Zylinder-Abwicklung je Foto,
Kanten trianguliert, Teilbau 30.11. F1 0,25 -> 0,46, V3 0,47) seit 30.11. existiert. Ursache-Klasse: Baustein ohne Kettenstufe (Sektor nur von Hand: --az -55 60).
Synthetisch, CPU, Sekunden:
  1. tueren_auf_rundkoerpern: Tuer (art 'tuer') auf einer Facette 0,1 m innerhalb eines Foto-Kreises -> Auftrag, Sektor enthaelt die Tuer + je Seite eine
     Tuerbreite (Bogenlaenge), z Zone - Z_UNTEN .. + Z_OBEN; Gegenproben: Tuer weit weg vom Kreis -> kein Auftrag; Fenster (keine Tuer) -> kein Auftrag;
     Kreis aus der Wolke (ohne Foto-Quelle) -> kein Auftrag.
  2. bauteile.zylinder_ersetzt/_ist_ersetzt: gueltige + baubare Zylinder-Oeffnung ersetzt den ebenen Eintrag; ohne r_blatt (nicht baubar) NICHT ersetzt (sonst
     fehlte die Tuer ganz); OHNE_ZYLINDER_TUER=1 -> nichts ersetzt.
  3. bauteile.fenster_aus_json: ersetzter Tuereintrag wird nicht in die Facette geschnitten (Volumen unveraendert), ohne Zylinderdatei wie bisher (Loch).
  4. gesamtkette.py hat die Stufe bauplan_zylinder_oeffnungen (zylinder_oeffnung_mass --auto), Teilbau-Familie rundbogenfenster rechnet sie.
ROT am alten Code: tueren_auf_rundkoerpern / zylinder_ersetzt fehlen, keine Kettenstufe.
"""
import os, sys, json, math
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(os.path.dirname(HIER), "tools"); sys.path.insert(0, T)
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


def main():
    import zylinder_oeffnung_mass as Z
    print("1. tueren_auf_rundkoerpern")
    ax = (1.48, 22.81); r = 1.665
    # Facette f04 tangential vor der Achse: o so, dass u 0..1 an der Achse vorbeilaeuft, Abstand 1,55 (innerhalb r)
    fen = {"f04": dict(o=[ax[0] - 0.6, ax[1] - 1.55], d=[1.0, 0.0], n=[0.0, -1.0], fenster=[
        dict(u0=0.14, u1=1.06, z0=0.29, z1=2.40, art="tuer"),
        dict(u0=0.50, u1=0.62, z0=7.6, z1=8.2)])}
    kor = dict(haufen={"rund0": dict(id="rund0", kreis=dict(x=ax[0], y=ax[1], r=r), mass_quelle="foto_umriss"),
                       "rund9": dict(id="rund9", kreis=dict(x=40.0, y=40.0, r=1.0))})
    A = Z.tueren_auf_rundkoerpern(fen, kor)
    pruef(len(A) == 1 and A[0]["rund_id"] == "rund0", f"genau ein Auftrag auf rund0 (Tuer; Fenster und Wolkenkreis nicht): {[(a['rund_id'], a['zone']) for a in A]}")
    if A:
        a = A[0]; az_t = [math.degrees(math.atan2(ax[1] - 1.55 - ax[1], u - 0.6)) for u in (0.14, 1.06)]
        rand = math.degrees(Z.SEKTOR_RAND_BREITEN * 0.92 / r)
        pruef(a["az"][0] <= min(az_t) - rand + 0.2 and a["az"][1] >= max(az_t) + rand - 0.2, f"Sektor {a['az']} enthaelt Tuer {[round(x, 1) for x in az_t]} + je Seite {rand:.1f} Grad")
        pruef(abs(a["z"][0] - (0.29 - Z.Z_UNTEN)) < 1e-6 and abs(a["z"][1] - (2.40 + Z.Z_OBEN)) < 1e-6, f"z {a['z']}")
    fen2 = {"f00": dict(o=[30.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], fenster=[dict(u0=0.1, u1=1.0, z0=0.3, z1=2.4, art="tuer")])}
    pruef(Z.tueren_auf_rundkoerpern(fen2, kor) == [], "Tuer auf ebener Wand weit weg vom Kreis -> kein Auftrag")

    print("2. zylinder_ersetzt")
    import bauteile as BT
    d = temp_ordner("test_zyl_kette_"); fa = os.path.join(d, "fenster_auto.json"); zp = os.path.join(d, "zylinder_oeffnungen.json")
    tuer = dict(u0=0.14, u1=1.06, z0=0.29, z1=2.40, art="tuer", stimmen_min=3, tiefe=0.25, loch=dict(u0=0.14, u1=1.06, z0=0.29, z1=2.40), bogen=dict(form="gerade", kaempfer=2.40, scheitel=2.40))
    json.dump({"f04": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], fenster=[tuer])}, open(fa, "w"))
    oe = dict(gueltig=True, gestalt_quelle=dict(id="fm:x", werkzeug="zylinder_oeffnung_mass", art="foto", n_fotos=5), y0=-0.3, y1=0.3, z0=0.0, z1=2.1, r_blatt=1.35, r_gewaende=1.6,
              az_frontal=-90.0, achse=[0.5, 3.0], ersetzt=dict(fassade="f04", zone=[0.14, 1.06, 0.29, 2.40]))
    json.dump(dict(achse=[0.5, 3.0], radius=1.6, oeffnungen=[oe]), open(zp, "w"))
    E = BT.zylinder_ersetzt(fa)
    pruef(BT._ist_ersetzt(E, "f04", tuer), f"gueltige baubare Zylinder-Oeffnung ersetzt den ebenen Eintrag: {E}")
    json.dump(dict(achse=[0.5, 3.0], radius=1.6, oeffnungen=[dict(oe, r_blatt=None)]), open(zp, "w"))
    pruef(not BT._ist_ersetzt(BT.zylinder_ersetzt(fa), "f04", tuer), "ohne r_blatt (zylinder_tuer_spaet baut nicht) -> ebener Eintrag bleibt")
    json.dump(dict(achse=[0.5, 3.0], radius=1.6, oeffnungen=[oe]), open(zp, "w"))
    os.environ["OHNE_ZYLINDER_TUER"] = "1"; E0 = BT.zylinder_ersetzt(fa); del os.environ["OHNE_ZYLINDER_TUER"]
    pruef(E0 == {}, "OHNE_ZYLINDER_TUER=1 -> nichts ersetzt (alter Stand)")

    print("3. fenster_aus_json")
    from manifold3d import Manifold as M
    wand = M.cube((4.0, 1.0, 4.0)).translate((-1.5, 0.0, 0.0))                     # Wand y 0..1, Aussenseite y = 0 (n = -y)
    k1, _ = BT.fenster_aus_json(wand, fa)
    os.remove(zp); k0, _ = BT.fenster_aus_json(wand, fa)
    pruef(abs(k1.volume() - wand.volume()) < 1e-6, f"ersetzte Tuer nicht in die Facette geschnitten (Volumen {wand.volume():.3f} -> {k1.volume():.3f})")
    pruef(k0.volume() < wand.volume() - 0.1, f"ohne Zylinderdatei wie bisher: Loch geschnitten ({wand.volume():.3f} -> {k0.volume():.3f})")

    print("4. Kettenstufe")
    gk = open(os.path.join(T, "gesamtkette.py")).read()
    pruef('"bauplan_zylinder_oeffnungen"' in gk and "zylinder_oeffnung_mass.py" in gk and '"--auto"' in gk, "gesamtkette: Stufe bauplan_zylinder_oeffnungen (zylinder_oeffnung_mass --auto)")
    import bauteil_schleife as BS
    pruef("bauplan_zylinder_oeffnungen" in BS.FAMILIEN["rundbogenfenster"]["stufen"], "Teilbau-Familie rundbogenfenster rechnet die Stufe")
    print("5. BAUWEISE: gestalt_quelle der Zylinder-Tuer ist gueltig (Teilbau KET51: 'ungemessen', Werkzeug nicht in FOTO_WERKZEUGE)")
    import gestalt_quelle as GQ
    ok_, gr_ = GQ.gueltig(oe["gestalt_quelle"])
    pruef(ok_, f"gestalt_quelle zylinder_oeffnung_mass gueltig ({gr_})")
    print("6. Portal sichtbar (Teilbau KET51: Stirn r_gewaende 1,629 hinter dem Mantel 1,665 -> Zylinderschale ging unter, Bestand-Tor 0,727 -> 0,625)")
    zp6 = os.path.join(d, "zylinder_oeffnungen6.json"); A6 = (0.0, 0.0); R6 = 1.665
    o6 = dict(gueltig=True, art="tuer", rund_id="rund0", gestalt_quelle=oe["gestalt_quelle"], az_frontal=0.0, achse=list(A6), y0=-0.393, y1=0.425, z0=0.335, z1=2.365,
              g_y0=-0.614, g_y1=0.734, g_z1=2.735, r_blatt=1.463, r_gewaende=1.629)
    json.dump(dict(achse=list(A6), radius=1.5645, oeffnungen=[o6]), open(zp6, "w"))
    zyl = M.cylinder(4.0, R6, R6, 96)
    BT._oberflaeche_w_leeren(); k6, b6 = BT.zylinder_tuer_spaet(zyl, zp6)
    me = k6.to_mesh(); import trimesh
    tm = trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts), process=False)
    seite = [[math.sqrt(R6 ** 2 - y ** 2) + 0.05, y, 1.0] for y in (-0.55, 0.65)] + [[math.sqrt(R6 ** 2 - y ** 2) + 0.05, y, 2.6] for y in (-0.55, 0.65)]
    pruef(bool(tm.contains(np.array(seite)).all()), f"Portal steht seitlich vor dem gekruemmten Mantel (Punkte 5 cm vor dem Mantel bei y -0,55/+0,65 im Koerper): {b6[0]['element'] if b6 else b6}")
    pruef(not tm.contains(np.array([[1.55, 0.0, 1.2], [1.60, 0.0, 2.0]])).any(), "Tuerloch offen bis zum Blatt (r 1,463)")
    pruef(bool(tm.contains(np.array([[1.40, 0.0, 1.2]])).all()), "Tuerblatt in der Laibung (hinter r_blatt Material)")
    print(f"test_zylinder_tuer_kette: {'FEHLER ' + str(len(FEHLER)) if FEHLER else 'alle ok'}")
    return 1 if FEHLER else 0


if __name__ == "__main__": sys.exit(main())
