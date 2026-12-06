#!/usr/bin/env python3
"""test_abweichung_innen.py - BEWEIS: der Abweichungsfinder sieht Formfehler an INNENFLAECHEN eines Durchgangs (06.12.2026, Befund BL15 Durchfahrt-Decke
Schwabentor: Modell Gewoelbe, Fotos flache Balkendecke; Lauf main1206a meldete innen nur Flecken S 0,03-0,64 mit Aussenseiten-Namen).
Verwandt: tools/abweichungsfinder.py (kameras_mit_modell/nahsicht, himmel_veto, innen_probe), tools/test_abweichungsfinder.py (Szene/Kameras/Foto-Render
wiederverwendet), tools/durchfahrt_innen_fotos.py (Innenform aus Fotos, Bauseite).

Wahrheit = Turm 8 x 8 x 20 m mit Durchfahrt entlang x (Breite 4 m, y -2..2): Stirnboegen (Rundbogen, Kaempfer 4,5 m, Scheitel 6,5 m) je 0,6 m tief an
beiden Stirnen, dazwischen FLACHE Decke auf 7,0 m. Modell (falsch) = derselbe Rundbogen durchgehend (Gewoelbe). Kameras: 8 rundum (40 m), 6 vor/in den
Muendungen mit Blick in die Durchfahrt, 1 Stein-Nahfoto (1 m vor der Wand). Cache-Himmel der Innenkameras FALSCH (helle Wand = Himmel, wie am Schwabentor
113450/113451/153636), SegFormer-Ersatz (synthetische Klassenkarte) sagt dort 'building'.
  K1 Kameraauswahl: die 6 Innenkameras werden per Render zugelassen (zulassung 'render'), das Stein-Nahfoto nicht (Ausdehnung < MIN_SICHT_M).
  K2 Himmel-Veto (Funktion): Cache-Himmel auf SegFormer-Bauwerk fern vom SegFormer-Himmel faellt weg; am SegFormer-Himmelsrand bleibt er; ohne Seg unveraendert.
  K3 Innen-Probe (Funktion): Punkt unter der Decke zwischen den Waenden -> innen; Fassade unter dem Band (Ueberhang, aussen frei) und freie Fassade -> nicht.
  T1 Gewoelbe statt flach: deutlicher Befund (Schwere >= 0,5, >= 2 Fotos) an der Decke INNEN (|x| <= 3,2, |y| <= 2,2, z 4,4..7,3), seite 'Innen'.
  T2 Gegenprobe: Modell = Wahrheit -> kein Befund innen mit Schwere > 0,3.
  T3 Nullkontrolle: Modell = Wahrheit -> kein Befund irgendwo mit Schwere > 0,5.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_innen.py   (~60 s, CPU)
"""
import sys, os, json, math, glob
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichungsfinder as TA

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b


def zwickel(x0, x1, z_decke, n=24, r=2.0, z_k=4.5):
    """Fuellung zwischen Rundbogen (Mitte y 0, Kaempfer z_k, Radius r) und z_decke, entlang x von x0 bis x1 (konvexe Scheiben je Bogenstueck)."""
    T = []
    for i in range(n):
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
        y0, z0, y1, z1 = -r * math.cos(a0), z_k + r * math.sin(a0), -r * math.cos(a1), z_k + r * math.sin(a1)
        P = [[x, y, z] for x in (x0, x1) for (y, z) in ((y0, z0), (y1, z1), (y1, z_decke), (y0, z_decke))]
        T.append(trimesh.convex.convex_hull(np.array(P, float)))
    return T


def turm_durchfahrt(decke="flach"):
    T = [box(-4, 4, -4, -2, 0, 20), box(-4, 4, 2, 4, 0, 20), box(-4, 4, -2, 2, 7.0, 20)]
    if decke == "flach": T += zwickel(3.4, 4.0, 7.0) + zwickel(-4.0, -3.4, 7.0)              # Stirnboegen, innen flache Decke 7,0 m
    else: T += zwickel(-4.0, 4.0, 7.0)                                                        # Gewoelbe durchgehend
    return trimesh.util.concatenate(T)


def innen_kameras():
    L = []
    for sx in (1, -1):
        for sy in (1, -1):
            L.append((np.array([6.0 * sx, 1.2 * sy, 1.6]), (-1.0 * sx, -0.5 * sy, 6.0)))
        L.append((np.array([2.5 * sx, 0.0, 1.6]), (-3.0 * sx, 0.0, 6.0)))
    return L


def main():
    # K2 Himmel-Veto (reine Funktion)
    hv = getattr(AF, "himmel_veto", None)
    if hv is None: pruef(False, "K2 himmel_veto fehlt (Cache-Himmel ohne Gegenprobe)")
    else:
        nm = {1: "building", 2: "sky"}; seg = np.ones((100, 200), np.uint8); seg[:20] = 2
        sky = np.zeros((100, 200), bool); sky[:22] = True; sky[50:70, 80:120] = True              # Rand 2 px unter SegFormer-Himmel + Scheinhimmel mitten im Bau
        s2, n2 = hv(sky, seg, nm)
        pruef(s2 is not None and s2[:22].all() and not s2[50:70, 80:120].any() and n2 == 800 and hv(sky, None, nm)[0] is sky,
              f"K2 Himmel-Veto: Scheinhimmel weg ({n2} px), SegFormer-Rand bleibt, ohne Seg unveraendert")
    tmp = __import__("pfade").temp_ordner(prefix="abw_innen_")
    od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); hc = os.path.join(od, "audit", "himmel_cache"); os.makedirs(hc)
    fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl")); sd = os.path.join(tmp, "seg"); os.makedirs(sd)
    json.dump({"1": "building", "2": "sky", "3": "road"}, open(os.path.join(sd, "namen.json"), "w"))
    obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
               seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
    op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
    wahr = turm_durchfahrt("flach"); falsch = turm_durchfahrt("gewoelbe")
    kams = [(np.array([40 * math.cos(2 * math.pi * i / 8 + 0.3), 40 * math.sin(2 * math.pi * i / 8 + 0.3), 3.0 + 20 * (i % 2)]), (0, 0, 12.0), f"k{i}") for i in range(8)]
    kams += [(C, T, f"innen{i}") for i, (C, T) in enumerate(innen_kameras())] + [(np.array([5.0, -3.0, 3.0]), (4.0, -3.0, 3.0), "stein")]
    for C, T, nr in kams:
        k = TA.kamera(C, T=T); json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
        im, sky = TA.foto(wahr, k); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
        seg = np.where(sky, 2, 1).astype(np.uint8); seg[-40:] = 3; cv2.imwrite(os.path.join(sd, f"{nr}.png"), seg)
        if nr.startswith("innen"):                                                               # Cache-Fehler wie am Schwabentor: helle Wand = Himmel
            hell = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) > 150; sky = sky | (hell & ~sky)
        cv2.imwrite(os.path.join(hc, f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
    # K1 Kameraauswahl
    try:
        gut, _, _ = AF.kameras_mit_modell(op, obj, tmp, 0, None, falsch.bounds.T.copy(), mesh=falsch)
    except TypeError as e:
        gut = AF.kameras_mit_modell(op, obj, tmp, 0, None, falsch.bounds.T.copy())[0]; print(f"  (alte Signatur: {e})")
    nr_ = {c["nr"]: c.get("zulassung") for c in gut}
    pruef(all(nr_.get(f"innen{i}") == "render" for i in range(6)) and "stein" not in nr_ and all(f"k{i}" in nr_ for i in range(8)),
          f"K1 Kameraauswahl: Innenkameras per Render zugelassen, Stein-Nahfoto nicht ({sorted(nr_)})")
    # K3 Innen-Probe (reine Funktion): Kamera bei (0, 0, 1,6) bzw. vor der Fassade
    ip = getattr(AF, "innen_probe", None)
    if ip is None: pruef(False, "K3 innen_probe fehlt (Innenflecken tragen Aussenseiten-Namen)")
    else:
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        ray = RayMeshIntersector(TA.turm())                                                      # Turm mit Band (Ueberhang) als Gegenprobe
        ray_d = RayMeshIntersector(wahr)
        def bef(P, C):
            return dict(seite="Nord", _flecken=[dict(nr="c", P=np.array([P], np.float32))]), {"c": dict(R=np.eye(3), t=-np.asarray(C, float))}
        b1, i1 = bef([0.5, 0.0, 7.0], [5.0, 0.0, 1.6]); ip([b1], i1, ray_d, np.zeros(3))
        b2, i2 = bef([4.0, 1.0, 9.0], [30.0, 1.0, 5.0]); ip([b2], i2, ray, np.zeros(3))
        b3, i3 = bef([4.0, 1.0, 5.0], [30.0, 1.0, 5.0]); ip([b3], i3, ray, np.zeros(3))
        pruef(b1["seite"] == "Innen" and b1.get("seite_aussen") == "Nord" and b2["seite"] == "Nord" and b3["seite"] == "Nord",
              f"K3 Innen-Probe: Decke {b1['seite']}, Fassade unter Band {b2['seite']}, freie Fassade {b3['seite']}")
    def lauf(m, name):
        p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
        rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", "0", "--breite", "800",
                      "--seg_dir", sd, "--wolke", "aus", "--elemente", "aus", "--bilder", "0"])
        e = json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))
        return rc, e
    def innen(b): return abs(b["mitte"][0]) <= 3.2 and abs(b["mitte"][1]) <= 2.2 and 4.4 <= b["mitte"][2] <= 7.3 and b["art"] != "ungeprueft"
    rc, e = lauf(falsch, "gewoelbe"); B = e["befunde"]
    ib = [b for b in B if innen(b)]
    pruef(rc == 0 and any(b["schwere"] >= 0.5 and b["n_fotos"] >= 2 and b["seite"] == "Innen" for b in ib),
          f"T1 Gewoelbe statt flach -> deutlicher Befund innen an der Decke: gemessen {e['fotos_gemessen']}, nicht {list(e['fotos_nicht'])[:4]}, "
          f"innen {[(b['art'], b['seite'], b['mitte'], b['schwere'], b['n_fotos']) for b in sorted(ib, key=lambda b: -b['schwere'])][:4]}")
    rc, e = lauf(wahr, "richtig"); B = e["befunde"]
    ib = [b for b in B if innen(b) and b["schwere"] > 0.3]
    pruef(rc == 0 and not ib, f"T2 Gegenprobe richtige Decke -> kein Befund innen > 0,3: {[(b['art'], b['mitte'], b['schwere']) for b in ib][:4]}")
    sw = [b for b in B if b["schwere"] > 0.5]
    pruef(rc == 0 and not sw, f"T3 Nullkontrolle -> kein Befund > 0,5: {[(b['art'], b['seite'], b['mitte'], b['schwere']) for b in sw][:4]}")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
