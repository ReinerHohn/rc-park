#!/usr/bin/env python3
"""test_abweichung_anbaudach.py - FINDER-LUECKE 'Verbindung zwischen zwei Koerpern fehlt' (08.12.2026, Treppentuermchen-Anschlussdach Schwabentor).

Anlass: Am Schwabentor sitzt das runde Treppentuermchen an der Turmwand; im Foto laeuft vom Tuermchendach ein angebautes Dach (First) bis an die
Turmwand (V3: First vom Haubenhals zur Wand). Die Kette baut nur Kegel + Wand (Kegel schneidet die Wand tiefer). Der Abweichungsfinder meldete dort
nur Kleinflecken (S < 0,4). Klasse: zwei Koerper im Modell vorhanden, die VERBINDUNG (Anschlussdach, Kehle, First zur Wand) fehlt; das Foto zeigt ihre
Kanten (First, Kehlen, Traufe) vor der Wand bzw. gegen den Himmel.

Synthetisch (Wahrheit bekannt, CPU, Hilfen aus test_abweichungsfinder): Turm 8 x 8 x 20 m, Rundanbau r 1,6 m (Achse 1,4 m vor der Wand +y), Kegeldach
r 1,9 m bis z 12,5; Wahrheit zusaetzlich mit Anschlussdach (Satteldach vom Kegel zur Wand, First z 12,2, Traufe z 10,4).
  A1 Modell ohne Anschlussdach -> Befund (fehlt_kante/versetzt/fehlt_umriss/umriss_innen) im Kasten zwischen Kegelachse und Wand, z 10-13,
     Schwere > 0,5, >= 3 Fotos.
  A2 Nullkontrolle: Modell = Wahrheit (mit Anschlussdach) -> kein Befund mit Schwere > 0,5 in diesem Kasten.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_anbaudach.py
"""
import sys, os, json, math, shutil
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichungsfinder as TA

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)

WAND_Y = 4.0; ACHSE = (0.0, WAND_Y + 1.4)


def anbau(verbindung=True, fugen=False):
    T = [trimesh.creation.box(extents=[8, 8, 20])]; T[0].apply_translation([0, 0, 10.0])
    if fugen:        # Eckquader/Quaderraster an der Wand +y: Steinlagen 0,35 m, Fuge 0,07 m breit, 0,04 m vorstehende Stirn (wie das Quaderraster der Kette)
        for z0 in np.arange(0.0, 20.0, 0.35):
            s = trimesh.creation.box(extents=[8.0, 0.04, 0.28]); s.apply_translation([0, WAND_Y + 0.02, z0 + 0.07 + 0.14]); T.append(s)
    z = trimesh.creation.cylinder(radius=1.6, height=10.0, sections=48); z.apply_translation([ACHSE[0], ACHSE[1], 5.0]); T.append(z)
    k = trimesh.creation.cone(radius=1.9, height=2.5, sections=48); k.apply_translation([ACHSE[0], ACHSE[1], 10.0]); T.append(k)
    if verbindung:   # Satteldach vom Kegel bis an die Wand: First z 12,2 (ueber dem Schnitt Kegel/Wand ~11,7), Traufe z 10,4, Breite 2 x 1,5 m
        v = [[0.0, WAND_Y - 0.05, 12.2], [0.0, ACHSE[1], 12.2]] + [[s * 1.5, y, 10.4] for s in (-1, 1) for y in (WAND_Y - 0.05, ACHSE[1] - 0.6)]
        T.append(trimesh.convex.convex_hull(np.array(v, float)))
    return trimesh.util.concatenate(T)


def main():
    tmp = __import__("pfade").temp_ordner(prefix="abwf_anbau_")
    try:
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w")); json.dump([], open(os.path.join(od, "elemente.json"), "w"))
        for fugen in (False, True):
            teil(fugen, tmp, od, fd, op)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


def teil(fugen, tmp, od, fd, op):
        tag = "mit Quaderfugen" if fugen else "glatte Wand"
        wahr = anbau(True, fugen)
        for f_ in os.listdir(os.path.join(od, "messprotokoll")): os.remove(os.path.join(od, "messprotokoll", f_))
        # 12 Kameras im Halbkreis vor der Wand +y (Anbauseite), Hoehe 2 / 9 / 16 m im Wechsel, Blick auf den Anbau
        for i in range(12):
            az = math.radians(25 + 130 * i / 11); C = [24 * math.cos(az), WAND_Y + 24 * math.sin(az), (2.0, 9.0, 16.0)[i % 3]]
            k = TA.kamera(C, T=(0, WAND_Y, 10.0)); nr = f"k{i}"; json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
            im, sky = TA.foto(wahr, k); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
            cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        def lauf(m, name):
            p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
            rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", "12", "--breite", "800", "--ohne_seg", "--bilder", "0"])
            return rc, json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))["befunde"]
        def im_kasten(b):
            x, y, z = b["mitte"]; return abs(x - ACHSE[0]) <= 2.2 and WAND_Y - 0.5 <= y <= ACHSE[1] + 0.5 and 10.0 <= z <= 13.0
        ARTEN = ("fehlt_kante", "versetzt", "fehlt_umriss", "umriss_innen", "fehlt_bogen")
        rc, B = lauf(anbau(False, fugen), "ohne_verbindung")
        tr = [b for b in B if b["art"] in ARTEN and im_kasten(b)]
        je_s = {}
        for b in tr: je_s[b.get("teil_von") or b["id"]] = je_s.get(b.get("teil_von") or b["id"], 0.0) + b["schwere"]
        pruef(rc == 0 and any(v > 0.5 for v in je_s.values()) and any(b["n_fotos"] >= 3 for b in tr),
              f"A1 ({tag}) Anschlussdach fehlt -> Befund zwischen Kegel und Wand (S > 0,5, >= 3 Fotos): "
              f"{[(b['art'], [round(v, 2) for v in b['mitte']], round(b['schwere'], 2), b['n_fotos'], b.get('quote'), b.get('flaeche_m2'), b.get('abweichung_m'), b.get('teilgroesse_m'), b.get('rel_teil')) for b in tr][:5]}; "
              f"alle: {[(b['art'], [round(v, 1) for v in b['mitte']], round(b['schwere'], 2)) for b in B][:6]}")
        rc, B = lauf(wahr, "null")
        fa = [b for b in B if b["art"] in ARTEN and im_kasten(b) and b["schwere"] > 0.5]
        pruef(rc == 0 and not fa, f"A2 ({tag}) Nullkontrolle mit Anschlussdach: kein Befund S > 0,5 im Kasten {[(b['art'], b['mitte'], b['schwere']) for b in fa][:3]}")


if __name__ == "__main__":
    sys.exit(main())
