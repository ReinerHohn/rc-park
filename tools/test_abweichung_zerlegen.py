#!/usr/bin/env python3
"""test_abweichung_zerlegen.py - BEWEIS fuer abweichungsfinder.teilflecken (Sammelfleck in Teilflecken je Kante/Bauteil, Befund AF1, 06.12.2026).

Befund: Fleck auto12051636#2 (zuviel_kante Sued, 10,6 m) verkettete Ziffernring, Traufband, Zeigerzone, Kaesten und Turmecke zu EINEM Befund ohne
Bauteil und ohne Mass - daraus entsteht kein Bauauftrag. Ursache: voxel_gruppen verbindet Voxel ueber EINE zusammenhaengende Fotokomponente; das Netz
der Modellkanten ohne Fotokante ist im Bild zusammenhaengend, sobald sich zwei falsche Teile beruehren.
Teil A (synthetisch, gerendert wie test_abweichungsfinder.py, CPU, ~40 s):
  Z1 ROT->GRUEN: Wahrheit = Turm 8 x 8 x 20 m + Haube. Modell = Wahrheit + ZWEI erfundene, sich beruehrende Teile an der Wand +x: waagerechtes Gesims
     (y -2..1,5, z 13,8..14,2) und senkrechte Lisene (y 1,5..1,9, z 9,5..14,2), Ausladung 0,3 m. Ohne Zerlegung EIN zuviel_kante-Befund ueber beide, mit Zerlegung ZWEI
     (waagerecht bei z ~14, senkrecht bei y ~2,3), Summe der Teil-Schweren = Schwere des Ganzen, je Teil >= 3 Fotos, Bauteil-Beschriftung aus
     elemente.json nur zusaetzlich (Lisene steht drin, Gesims nicht -> Vermerk 'kein Bauteil').
  Z2 GEGENPROBE: Modell = Wahrheit + EIN langes Gesims (y -3..3) -> genau EIN Befund (Ober-/Unterkante und Enden bleiben zusammen).
  Z3 NULLKONTROLLE: Modell = Wahrheit -> kein Kantenbefund mit Schwere > 0,5 und kein Teilfleck.
Teil B (reine Funktion, < 1 s): L-Form (zwei Kanten) -> 2 Teile; gerade Linie -> 1; Kreisring mit Ziffernstrichen -> 1 (Kantenzug folgt der Kruemmung,
  Striche liegen im Kasten des Rings); Schwere-Summe exakt; ohne Merkmale (alter Fleck) unveraendert; Quelltext ohne Objekt-/Bauteil-Literale.
Teil C: abweichung_bilanz.pakete legt zwei Teile desselben Sammelflecks nie in ein Paket (auch nicht ueber einen dritten Fleck); auto_schleife-Auftrag
  nennt Teilfleck, Kantenrichtung und Kasten.
Aufruf: CUDA_VISIBLE_DEVICES= /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_zerlegen.py
"""
import sys, os, json, math, glob, inspect, re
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


# ---------------------------------------------------------------- Teil B: reine Funktion
def fleck(nr, P, E, art="zuviel_kante"):
    P = np.asarray(P, np.float32); N = np.tile(np.array([[1.0, 0, 0]], np.float32), (len(P), 1))
    return dict(nr=nr, art=art, P=P, N=N, E=np.asarray(E, np.float32), A=np.full(len(P), 0.3, np.float32), fl_m2=0.5)


def befund(fl_, art="zuviel_kante", schwere=2.0):
    P = np.concatenate([x["P"] for x in fl_])
    return dict(art=art, schwere=schwere, n_sichtbar=6, flaeche_m2=0.5, ausdehnung_m=5.0, mitte=np.median(P, 0).tolist(), _flecken=fl_, duenn=False), P


def linie(a, b, n=150, rausch=0.0, rng=None):
    t = np.linspace(0, 1, n)[:, None]; P = np.asarray(a) + t * (np.asarray(b) - np.asarray(a))
    if rausch: P = P + rng.normal(0, rausch, P.shape)
    d = (np.asarray(b) - np.asarray(a)) / np.linalg.norm(np.asarray(b) - np.asarray(a)); return P, np.tile(d, (n, 1))


def teil_b():
    if not hasattr(AF, "teilflecken"):
        pruef(False, "B abweichungsfinder.teilflecken fehlt - Sammelflecken werden nicht zerlegt"); return
    rng = np.random.default_rng(0)
    # L-Form: waagerechte Kante 5 m + senkrechte Kante 5 m, Ecke gemeinsam, je 4 Fotos
    fl_ = []
    for k in range(4):
        P1, E1 = linie((0, 0, 10), (0, 5, 10), rausch=0.02, rng=rng); P2, E2 = linie((0, 5, 10), (0, 5, 5), rausch=0.02, rng=rng)
        fl_.append(fleck(f"f{k}", np.r_[P1, P2], np.r_[E1, E2]))
    b, P = befund(fl_)
    T = AF.teilflecken(b, P, "S1")
    pruef(len(T) == 2 and sorted(t["richtung_art"] for t in T) == ["senkrecht", "waagerecht"],
          f"B1 L-Form -> 2 Teile (waagerecht + senkrecht): {[(t.get('richtung_art'), t.get('anteil')) for t in T]}")
    pruef(abs(sum(t["schwere"] for t in T) - 2.0) < 1e-9 and all(t["teil_von"] == "S1" and t["sammel"]["n_teile"] == 2 for t in T),
          f"B1 Summe der Teil-Schweren = Ganzes (2,0): {[t['schwere'] for t in T]}")
    # gerade Linie 9 m -> 1 Teil
    fl_ = [fleck(f"f{k}", *linie((0, 0, 10), (0, 9, 10), rausch=0.02, rng=rng)) for k in range(4)]
    b, P = befund(fl_); T = AF.teilflecken(b, P, "S2")
    pruef(len(T) == 1 and T[0] is b and b.get("teile") == 1, f"B2 gerade Linie bleibt EIN Fleck ({len(T)} Teile)")
    # Kreisring r 2,5 m mit 12 radialen Ziffernstrichen (0,4 m) -> 1 Teil
    fl_ = []
    for k in range(4):
        w = np.linspace(0, 2 * np.pi, 400, endpoint=False); P = np.c_[np.zeros(400), 2.5 * np.cos(w), 30 + 2.5 * np.sin(w)]
        E = np.c_[np.zeros(400), -np.sin(w), np.cos(w)]
        for s in range(12):
            a = 2 * np.pi * s / 12; r = np.linspace(1.9, 2.3, 12)
            P = np.r_[P, np.c_[np.zeros(12), r * np.cos(a), 30 + r * np.sin(a)]]; E = np.r_[E, np.tile([0, np.cos(a), np.sin(a)], (12, 1))]
        fl_.append(fleck(f"f{k}", P + rng.normal(0, 0.02, P.shape), E))
    b, P = befund(fl_); T = AF.teilflecken(b, P, "S3")
    pruef(len(T) == 1, f"B3 Ring mit Ziffernstrichen bleibt EIN Fleck ({len(T)} Teile: {[(t.get('richtung_art'), t.get('anteil')) for t in T]})")
    # alter Fleck ohne Merkmale (N/E) -> unveraendert; Umriss-Art -> unveraendert
    alt = [{k: v for k, v in x.items() if k not in ("N", "E")} for x in fl_]; b, P = befund(alt)
    pruef(AF.teilflecken(b, P) == [b], "B4 Fleck ohne Merkmale (alter Finder) bleibt unveraendert")
    b, P = befund(fl_, art="zuviel_umriss"); pruef(AF.teilflecken(b, P) == [b], "B4 Umriss-Art wird nicht zerlegt")
    # Quelltext-Beweis: keine Objekt-/Bauteil-Literale in teilflecken/richtung_3d
    src = re.sub(r'""".*?"""', "", inspect.getsource(AF.teilflecken) + inspect.getsource(AF.richtung_3d), flags=re.S)
    src = "\n".join(z.split("#")[0] for z in src.splitlines())
    lit = re.findall(r"(?i)uhr|ziffer|trauf|schwabentor|zeiger|kasten_ueber|turmecke|elemente", src)
    pruef(not lit, f"B5 Quelltext ohne Objekt-/Bauteil-Literale (Zerlegung generisch aus Geometrie): {lit[:5]}")


# ---------------------------------------------------------------- Teil C: Abnehmer
def teil_c():
    import abweichung_bilanz as AB
    def fl(i, m, s, teil=None, art="zuviel_kante", halb=1.0):
        return dict(id=i, art=art, mitte=list(m), kasten=[[x - halb for x in m], [x + halb for x in m]], schwere=s, seite="Ost", fotos=["a", "b", "c"],
                    n_fotos=3, teil_von=teil, teil_nr=1, richtung_art="waagerecht", richtung=[0, 1, 0], anteil=0.5)
    # zwei Teile desselben Sammelflecks beruehren sich (Kaesten ueberlappen) + ein dritter Fleck beruehrt beide
    P = AB.pakete([fl(1, (0, 0, 10), 1.0, "S7"), fl(2, (0, 1.5, 10), 0.8, "S7"), fl(3, (0, 0.8, 11.0), 0.3)], 0.8)
    pruef(len(P) == 2 and all(len({f["teil_von"] for f in p["flecken"] if f.get("teil_von")}) <= 1 and sum(1 for f in p["flecken"] if f.get("teil_von")) <= 1 for p in P),
          f"C1 bilanz: Teile desselben Sammelflecks in getrennten Paketen (auch ueber dritten Fleck): {[[f['id'] for f in p['flecken']] for p in P]}")
    P0 = AB.pakete([fl(1, (0, 0, 10), 1.0), fl(2, (0, 1.5, 10), 0.8)], 0.8)
    pruef(len(P0) == 1, "C1 Gegenprobe: gewoehnliche benachbarte Flecken bilden weiter EIN Paket")
    import auto_schleife as AS
    txt = AS.auftrag_fleck(P[0], "t", "L1", "n/a", "/wt", "zw")
    pruef("Teilfleck" in txt and "waagerecht" in txt and "Kasten" in txt, "C2 auto_schleife-Auftrag nennt Teilfleck, Kantenrichtung und Kasten")


# ---------------------------------------------------------------- Teil A: synthetisch gerendert
def teil_a():
    tmp = __import__("pfade").temp_ordner(prefix="abwz_test_")
    od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
    fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
    obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
               seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
    op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
    json.dump([dict(element="Lisene z 9.5-13", z0=9.5, z1=13.0)], open(os.path.join(od, "elemente.json"), "w"))
    wahr = TA.turm(band=False)
    for i in range(16):
        az = 2 * math.pi * i / 16 + 0.3; C = [40 * math.cos(az), 40 * math.sin(az), 3.0 + 20 * (i % 2)]
        k = TA.kamera(C); nr = f"k{i}"; json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
        im, sky = TA.foto(wahr, k); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
        cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
    def lauf(m, name):
        p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
        rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", "16", "--breite", "800", "--ohne_seg", "--bilder", "4"])
        return rc, [b for b in json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))["befunde"] if b["art"] != "ungeprueft"]
    gesims = box(4.0, 4.3, -2.0, 1.5, 13.8, 14.2); lisene = box(4.0, 4.3, 1.5, 1.9, 9.5, 14.2)
    wand = lambda b: b["mitte"][0] > 3.0 and b["art"] in ("zuviel_kante", "versetzt", "fehlt_kante") and b["schwere"] > 0.3
    # Z1 vorher (Zerlegung aus): EIN Befund ueber beide Teile
    orig = getattr(AF, "teilflecken", None)
    try:
        AF.teilflecken = lambda b, P, sammel="S": [b]
        rc, B = lauf(trimesh.util.concatenate([wahr, gesims, lisene]), "zwei_alt")
    finally:
        if orig is None: del AF.teilflecken
        else: AF.teilflecken = orig
    W0 = [b for b in B if wand(b)]
    gross = [b for b in W0 if b["kasten"][0][2] <= 11.0 and b["kasten"][1][2] >= 13.5 and b["kasten"][0][1] <= -1.0]
    pruef(rc == 0 and len(gross) == 1, f"Z1 vorher (ohne Zerlegung): EIN Sammelbefund ueber Gesims + Lisene {[(b['art'], b['mitte'], b['kasten'], b['schwere']) for b in W0][:4]}")
    rc, B = lauf(trimesh.util.concatenate([wahr, gesims, lisene]), "zwei")
    W = [b for b in B if wand(b)]
    ges = [b for b in W if 13.0 <= b["mitte"][2] <= 15.0 and b["mitte"][1] < 1.2 and b.get("richtung_art") == "waagerecht"]
    lis = [b for b in W if 1.2 <= b["mitte"][1] <= 2.4 and b["mitte"][2] < 13.3 and b.get("richtung_art") == "senkrecht"]
    pruef(rc == 0 and len(ges) == 1 and len(lis) == 1, f"Z1 nachher: Gesims (waagerecht) und Lisene (senkrecht) als ZWEI Teilflecken "
          f"{[(b['art'], b['mitte'], b.get('richtung_art'), b.get('teil_von'), b['schwere']) for b in W][:5]}")
    if ges and lis:
        g, l = ges[0], lis[0]; S = g.get("sammel") or {}
        pruef(g.get("teil_von") == l.get("teil_von") and g.get("teil_von") and abs(g["schwere"] + l["schwere"] - S.get("schwere", -1)) < 2e-3 * max(1, S.get("schwere", 1)),
              f"Z1 Summe der Teile = Ganzes: {g['schwere']} + {l['schwere']} = {S.get('schwere')} (teil_von {g.get('teil_von')})")
        pruef(g["n_fotos"] >= AF.MIN_FOTOS and l["n_fotos"] >= AF.MIN_FOTOS and g.get("abweichung_m") and l.get("abweichung_m"),
              f"Z1 je Teil Fotos ({g['n_fotos']}, {l['n_fotos']}) und Abweichung m ({g.get('abweichung_m')}, {l.get('abweichung_m')})")
        pruef((l.get("bauteil") or "").lower().startswith("lisene") and g.get("bauteil") is None and "kein Bauteil" in (g.get("bauteil_vermerk") or ""),
              f"Z1 Bauteil nur zusaetzlich: Lisene {l.get('bauteil')}, Gesims {g.get('bauteil')} / {g.get('bauteil_vermerk')}")
        pruef(os.path.exists(l.get("bild") or "") or os.path.exists(g.get("bild") or ""), "Z1 Detailbild fuer den Teilfleck geschrieben")
    # Z2 Gegenprobe: ein langes Gesims allein bleibt ein Fleck
    rc, B = lauf(trimesh.util.concatenate([wahr, box(4.0, 4.4, -3.0, 3.0, 13.7, 14.3)]), "band")
    W = [b for b in B if wand(b) and 12.5 <= b["mitte"][2] <= 15.5]
    pruef(rc == 0 and len(W) == 1 and not W[0].get("teil_von"), f"Z2 Gegenprobe langes Gesims bleibt EIN Fleck: {[(b['art'], b['mitte'], b.get('teil_von'), b.get('teile')) for b in W]}")
    # Z3 Nullkontrolle
    rc, B = lauf(wahr, "null")
    pruef(rc == 0 and not [b for b in B if b["schwere"] > 0.5] and not [b for b in B if b.get("teil_von")],
          f"Z3 Nullkontrolle leer: {[(b['art'], b['mitte'], b['schwere']) for b in B if b['schwere'] > 0.5][:3]}")


if __name__ == "__main__":
    teil_b(); teil_c(); teil_a()
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); sys.exit(1 if F else 0)
