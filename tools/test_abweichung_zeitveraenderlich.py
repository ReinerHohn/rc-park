#!/usr/bin/env python3
"""test_abweichung_zeitveraenderlich.py - BEWEIS fuer die Klasse 'Form aus einem Foto, das ein zeitveraenderliches Detail zeigt' (06.12.2026,
Fleck auto12051636#2 Sued-Uhr: zuviel_kante S 3,05; Zerlegung: 23 % der Fleckflaeche auf den Zeigern, deren Stellung aus EINEM Foto stammt - in 33 Fotos
liegen die Fotokanten des Innenfelds nur zu 22 % auf den Modellzeigern = Zufall bei gleichverteilten Richtungen).
Verwandt: tools/abweichungsfinder.py (zeitv_laden/zeitv_maske, Verbraucher), tools/bauteile.py (uhr_zeiger_kapseln, Erzeuger im Uhr-Beleg),
tools/test_abweichungsfinder.py (Szene, Kameras, Foto-Render werden wiederverwendet).

Synthetisch, CPU (embreex, venv-seg), ohne SegFormer:
  Wahrheit je Foto = Turm + 'Zeiger' (Balken 3 m, 0,3 m vor der Wand +x, Drehpunkt z 15) mit ANDERER Stellung je Foto (45..315 Grad, wie Uhrzeiten).
  Modell = Turm + Zeiger in Stellung 0 (aus einem Foto) + erfundener Kasten auf derselben Wand (z 4..5,5, nicht deklariert).
  Z1 ohne Deklaration (Gegenprobe, = Zustand vor dem Fix): Zeiger erscheint als Befund mit Schwere > 0,5 (der Finder sieht ihn).
  Z2 mit elemente.json 'zeitveraenderlich' (Kapsel um den Modellzeiger): KEIN Befund mit Schwere > 0,5 am Zeiger; Ausgabe 'zeitveraenderlich' nennt Element,
     >= 3 Fotos und maskierte Pixel (nie still).
  Z3 Gegenprobe im selben Lauf: erfundener Kasten (nicht deklariert) bleibt Befund mit Schwere > 0,5.
  Z4 bauteile.uhr_zeiger_kapseln deckt die Zeigerflaeche aus zifferblatt_vektor_flaeche (gleiche Masse) zu >= 98 % (Kapsel + 2 cm), Ziffernring zu <= 15 %.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_zeitveraenderlich.py   (~40 s)
"""
import sys, os, json, math, shutil, glob
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichungsfinder as TA

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)

DREH = np.array([4.0, 0.0, 15.0])     # Drehpunkt des Zeigers auf der Wand +x


def zeiger(winkel, laenge=3.0):
    b = trimesh.creation.box(extents=[0.3, 0.4, laenge]); b.apply_translation([0.15, 0, laenge / 2])
    b.apply_transform(trimesh.transformations.rotation_matrix(math.radians(winkel), [1, 0, 0]))
    b.apply_translation(DREH); return b


def kasten():
    b = trimesh.creation.box(extents=[0.4, 1.0, 1.5]); b.apply_translation([4.2, -2.5, 4.75]); return b


def nahe_zeiger(b):
    return b["mitte"][0] > 3.0 and abs(b["mitte"][1]) <= 1.5 and 12.0 <= b["mitte"][2] <= 19.0


def nahe_kasten(b):
    return b["mitte"][0] > 3.0 and -3.6 <= b["mitte"][1] <= -1.4 and 3.0 <= b["mitte"][2] <= 6.5


def kapsel_test():
    import bauteile as BT
    V = dict(richtung=1, ra=2.5, ri=1.6, band=dict(rand_aussen=0.1, rand_innen=0.08),
             ziffer=dict(r0=1.7, r1=2.4, b=0.08, wv=0.25, s=0.08),
             zeiger=dict(stunde_w=350.0, sonne_r=0.28, sonne_abstand=1.27, sonne_strahlen=12, sonne_r_strahl=0.39, minute_w=239.0, minute_r=1.79,
                         pfeil_basis=1.11, gegen_r=1.55, pfeil_b=0.31, pfeil_l=0.67, schaft_b=0.04, nabe_r=0.13,
                         mond=dict(x=0.23, y=-0.9, r=0.30, w=166.0, abstand=0.93, hoehlung="innen", frei=True)))
    G = BT.zifferblatt_vektor_flaeche(V)
    K = BT.uhr_zeiger_kapseln(V, lambda x, y: (x, y, 0.0))
    from matplotlib.path import Path
    g = np.arange(-2.6, 2.6, 0.01); X, Y = np.meshgrid(g, g); P = np.c_[X.ravel(), Y.ravel()]
    innen = np.zeros(len(P), bool)
    for poly in G.to_polygons():
        innen ^= Path(np.asarray(poly)).contains_points(P)
    r = np.hypot(P[:, 0], P[:, 1])
    def in_kap(Q, rand):
        m = np.zeros(len(Q), bool)
        for k in K:
            a, b = np.array(k["a"][:2]), np.array(k["b"][:2]); ab = b - a
            t = np.clip(((Q - a) @ ab) / max(ab @ ab, 1e-12), 0, 1); m |= np.linalg.norm(Q - (a + t[:, None] * ab), axis=1) <= k["r"] + rand
        return m
    zg = innen & (r < V["ri"] - 0.12)                                                    # Zeigerflaeche (Innenfeld ohne Randwulst)
    zf = innen & (r > V["ziffer"]["r0"]) & (r < V["ziffer"]["r1"])                        # Ziffernring
    a_ = float(in_kap(P[zg], 0.02).mean()) if zg.any() else 0.0; b_ = float(in_kap(P[zf], 0.02).mean()) if zf.any() else 1.0
    pruef(len(K) >= 4 and a_ >= 0.98 and b_ <= 0.15, f"Z4 Kapseln decken die Zeigerflaeche {a_:.1%} (>= 98 %), Ziffernring {b_:.1%} (<= 15 %), {len(K)} Kapseln")


def main():
    kapsel_test()
    tmp = __import__("pfade").temp_ordner(prefix="abwf_zeitv_")
    try:
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
        n = 16
        for i in range(n):                                                                     # je Foto andere 'Uhrzeit'
            az = 2 * math.pi * i / n + 0.3; C = [40 * math.cos(az), 40 * math.sin(az), 3.0 + 20 * (i % 2)]
            k = TA.kamera(C); nr = f"k{i}"; json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
            welt = trimesh.util.concatenate([TA.turm(), zeiger(45.0 + 18.0 * i)])
            im, sky = TA.foto(welt, k); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
            cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        modell = trimesh.util.concatenate([TA.turm(), zeiger(0.0), kasten()])
        p = os.path.join(tmp, "modelle", "stl", "m.stl"); modell.export(p)
        def lauf(name, elemente):
            json.dump(elemente, open(os.path.join(od, "elemente.json"), "w"))
            rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", str(n), "--breite", "800", "--ohne_seg", "--bilder", "0"])
            return rc, json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))
        ART = ("zuviel_kante", "fehlt_kante", "versetzt")
        rc, E0 = lauf("ohne", [])
        z0 = [b for b in E0["befunde"] if b["art"] in ART and nahe_zeiger(b) and b["schwere"] > 0.5]
        pruef(rc == 0 and bool(z0), f"Z1 Gegenprobe ohne Deklaration: Zeiger ist Befund mit Schwere > 0,5 {[(b['art'], b['mitte'], b['schwere']) for b in z0][:3]}")
        el = [dict(element="Uhr t (Test): Zeiger", zeitveraenderlich=dict(teile=[dict(a=(DREH + [0.15, 0, 0]).tolist(), b=(DREH + [0.15, 0, 3.0]).tolist(), r=0.2)],
                                                                         art="zeiger", beleg="Test: Stellung je Foto 45..315 Grad"))]
        rc, E1 = lauf("mit", el)
        z1 = [b for b in E1["befunde"] if b["art"] in ART and nahe_zeiger(b) and b["schwere"] > 0.5]
        pruef(rc == 0 and not z1, f"Z2 Zeiger deklariert zeitveraenderlich -> kein Befund > 0,5 am Zeiger: {[(b['art'], b['mitte'], b['schwere']) for b in z1][:3]}")
        zv = {z["element"]: z for z in (E1.get("zeitveraenderlich") or [])}.get(el[0]["element"])
        pruef(bool(zv) and zv.get("fotos", 0) >= 3 and zv.get("px", 0) > 0,
              f"Z2 Ausgabe 'zeitveraenderlich' nennt Element, Fotos, Pixel (nie still): {zv}")
        k1 = [b for b in E1["befunde"] if b["art"] in ART and nahe_kasten(b) and b["schwere"] > 0.5]
        pruef(bool(k1), f"Z3 Gegenprobe: erfundener Kasten (nicht deklariert) bleibt Befund > 0,5: {[(b['art'], b['mitte'], b['schwere']) for b in E1['befunde'] if nahe_kasten(b)][:3]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
