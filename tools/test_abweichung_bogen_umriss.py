#!/usr/bin/env python3
"""test_abweichung_bogen_umriss.py - BEWEIS fuer die Finder-Arten 'fehlt_bogen' und 'umriss_innen' (06.12.2026, Auftrag AF2, Methoden-Review 05.12.
Abschnitt 1 Punkt 4: "Finder blind fuer Boegen/Kreise, Umriss nur gegen Himmel").
Verwandt: tools/abweichungsfinder.py (bogenlinien, fehlt_bogen, umriss_innen), tools/test_abweichungsfinder.py (kamera), tools/test_abweichung_kantentiefe.py
(Szenenaufbau mit Seg-Cache).

Wahrheit = Turm 8 x 8 x 20 m mit BRUCHSTEIN-TEXTUR (3D-Voronoi-Zellen 0,45 m, dunkle Fugen + Farbstreuung je Stein, in allen Fotos derselbe Stein -
wie echt: Canny findet ueberall Kanten). Ohne Textur bestaetigt kein Fotorauschen eine falsche Modellkante, und die Luecke waere nicht nachgestellt.
  +x Wand: Torbogen (Rundbogen r 1,5 m, Kaempfer z 3, Laibung 0,5 m) und Kreisring (r 1,5-1,8 m, 0,2 m vor der Wand, Mitte z 10).
  -y Wand: Rundturm (Zylinder r 2 m, h 14 m) vor der Wand - sein Umriss steht vor der Turmwand, nicht vor Himmel.
  +y Wand: Anbau mit Pultdach, das an die Turmwand anschliesst.
Modelle (je ein Fehler):
  B  Torbogen als RECHTECK bis zum Scheitel (Abweichung an den Schultern bis 0,44 m)   -> fehlt_bogen am Bogen.
  K  Kreisring auf einer Seite ABGEFLACHT (Sehne 0,7 m innerhalb des Rings)              -> fehlt_bogen am Ring.
  Z  Rundturm auf einer Seite ABGEFLACHT (Schnitt 0,7 m)                                 -> umriss_innen an der abgeflachten Seite (vor der Wand).
  N  Pultdach endet 0,8 m VOR der Turmwand (Spalt)                                       -> umriss_innen am Dachende.
  L  LUECKE REPRODUZIERT: im jeweiligen Lauf melden die alten Arten (fehlt_kante/zuviel_kante/versetzt/Umriss gegen Himmel) dort nichts Deutliches (S < 0,5).
  G  Gegenprobe Modell = Wahrheit: kein fehlt_bogen/umriss_innen mit Schwere > 0,3.
  J  Nullkontrolle Kamera-Rauschen: Modell = Wahrheit, Kameras 0,1 m / 0,1 Grad verrauscht (unter der Toleranz): kein neuer Befund > 0,3.
  (P-J 11.12.: L und A laufen mit --schwere_streifen = Schwere-Lineal vor dem 11.12.; sie pruefen die Arten, nicht das Lineal. B/K/Z/N/G/J mit neuem.)
  A  Gegenprobe alt/neu (Modell = Wahrheit, --ohne_bogen_umriss = altes Messgeraet): Schwere-Summe aendert sich hoechstens um 0,3; jeder geaenderte
     alte Befund hat in 3 x BUENDEL_M einen neuen (neue Art oder umgebuendelt) - nichts verschwindet still. fehlt_kante-Pixel auf einem Bogen und zuviel_kante-Pixel auf einem Verdeckungsumriss WANDERN in die neue Art (ein Beleg je Kante).
  Q  Quelltext der neuen Funktionen ohne Einzelfall-Literale.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_bogen_umriss.py   (~3 min, CPU)
"""
import sys, os, json, math, inspect, re
import numpy as np, cv2, trimesh
from shapely.geometry import Point, box as sbox
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichungsfinder as TA
import fotokanten_tor as FT

F = []
NEU = ("fehlt_bogen", "umriss_innen")
ALT = ("fehlt_kante", "zuviel_kante", "versetzt", "zuviel_umriss", "fehlt_umriss")


def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b


def platte_x(poly, x0, x1):
    """Shapely-Polygon in der (y, z)-Ebene als Platte von x0 bis x1."""
    m = trimesh.creation.extrude_polygon(poly, x1 - x0)                                     # Polygon in (X=y, Y=z), Hoehe entlang Z
    T = np.array([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)           # (X, Y, Z) -> (x = Z + x0, y = X, z = Y)
    m.apply_transform(T); return m


BOGEN = dict(y=-1.7, r=1.5, zk=3.0)
RING = dict(y=1.8, z=10.0, ri=1.5, ra=1.8)
RUND = dict(x=1.0, y=-5.2, r=2.0, h=14.0)


def front(bogen="rund", ring="rund"):
    """+x-Vorsatzschale x 3,5..4 mit Toroeffnung (rund = Rundbogen, rechteck = bis zum Scheitel) + Ring 0,2 m davor."""
    b = BOGEN
    if bogen == "rund": loch = sbox(b["y"] - b["r"], 0, b["y"] + b["r"], b["zk"]).union(Point(b["y"], b["zk"]).buffer(b["r"], 64))
    else: loch = sbox(b["y"] - b["r"], 0, b["y"] + b["r"], b["zk"] + b["r"])
    T = [platte_x(sbox(-4, 0, 4, 20).difference(loch), 3.5, 4.0)]
    r = RING; ringp = Point(r["y"], r["z"]).buffer(r["ra"], 96).difference(Point(r["y"], r["z"]).buffer(r["ri"], 96))
    if ring == "flach": ringp = ringp.intersection(sbox(-4, 0, r["y"] + r["ra"] - 0.7, 20))
    T.append(platte_x(ringp, 4.0, 4.2))
    return T


def rundturm(flach=False):
    r = RUND; c = trimesh.creation.cylinder(radius=r["r"], height=r["h"], sections=96); c.apply_translation([r["x"], r["y"], r["h"] / 2])
    if not flach: return c
    V = np.array(c.vertices); V[:, 0] = np.minimum(V[:, 0], r["x"] + r["r"] - 0.7); return trimesh.convex.convex_hull(V)


def anbau(y0=4.0):
    """Anbau an der +y-Wand (x -3..3, bis y 10), Pultdach (Oberkante z 9 an der Wand, Neigung 0,5, 0,3 m stark, Ueberstand 0,3 m)."""
    zt = lambda y: 9.0 - 0.5 * (y - 4.0)
    haus = trimesh.convex.convex_hull(np.array([[x, y, z] for x in (-3, 3) for y, z in ((y0, 0), (10, 0), (y0, zt(y0) - 0.3), (10, zt(10) - 0.3))], float))
    dach = trimesh.convex.convex_hull(np.array([[x, y, z] for x in (-3.3, 3.3) for y in (y0, 10.4) for z in (zt(y) - 0.3, zt(y))], float))
    return [haus, dach]


def welt(bogen="rund", ring="rund", rund_flach=False, spalt=0.0, albedo=False):
    """Mesh; albedo=True -> (Mesh, Albedo je Flaeche): Laibungsgrund in der Toroeffnung dunkel (Schatten), Ring dunkel (Zifferblattring, Farbe abgesetzt)."""
    kern = box(-4, 3.5, -4, 4, 0, 20); fr = front(bogen, ring); T = [kern] + fr + [rundturm(rund_flach)] + anbau(4.0 + spalt)
    m = trimesh.util.concatenate(T)
    if not albedo: return m
    a = np.ones(len(m.faces)); a[:len(kern.faces)][np.asarray(kern.face_normals)[:, 0] > 0.99] = 0.45
    i0 = len(kern.faces) + len(fr[0].faces); a[i0:i0 + len(fr[1].faces)] = 0.5
    return m, a


def foto(mesh, k, albedo=None):
    """Foto mit Bruchstein-Textur: Zellen eines gejitterten 3D-Gitters (0,45 m), Fuge = Abstand zur Zellgrenze < 3 cm (dunkel), Stein +-18 % Helligkeit."""
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    from scipy.spatial import cKDTree
    R, _ = cv2.Rodrigues(np.array(k["rvec"])); W, H = k["bild"]; t = np.array(k["t"], float)
    O, D, _ = FT.strahlen(R, t, k["f_px"], k["cx"], k["cy"], W, H)
    fid = RayMeshIntersector(mesh).intersects_first(O, D).reshape(H, W); hit = fid >= 0
    n = np.asarray(mesh.face_normals)[fid[hit]]; V0 = np.asarray(mesh.triangles[:, 0])[fid[hit]]; Dh = D.reshape(H, W, 3)[hit]; Oh = O[0]
    tw = ((V0 - Oh) * n).sum(1) / np.where(np.abs((Dh * n).sum(1)) < 1e-9, 1e-9, (Dh * n).sum(1)); P = Oh + tw[:, None] * Dh
    hell = 60 + 160 * np.abs(n @ np.array([0.5, 0.3, 0.8]) / np.linalg.norm([0.5, 0.3, 0.8]))
    if albedo is not None: hell = hell * np.asarray(albedo, float)[fid[hit]]
    g = 0.45; rng = np.random.default_rng(7); G = np.stack(np.meshgrid(*[np.arange(a, b, g) for a, b in ((-12, 12), (-12, 16), (-1, 24))], indexing="ij"), -1).reshape(-1, 3)
    S = G + rng.uniform(0, g, G.shape); sv = rng.uniform(0.82, 1.18, len(S))
    d, j = cKDTree(S).query(P, k=2)
    hell = hell * sv[j[:, 0]] * np.where(d[:, 1] - d[:, 0] < 0.03, 0.55, 1.0)
    im = np.zeros((H, W, 3), np.uint8); im[:] = (215, 160, 110); im[hit] = np.clip(hell, 0, 255)[:, None].astype(np.uint8)
    im[-40:] = (90, 100, 95)
    return cv2.GaussianBlur(im, (3, 3), 0), ~hit & (np.arange(H)[:, None] < H - 40)


def kameras():
    L = []
    for i in range(8):
        az = 2 * math.pi * i / 8 + 0.3; L.append((np.array([40 * math.cos(az), 40 * math.sin(az), 3.0 + 20 * (i % 2)]), (0, 0, 10.0), f"k{i}"))
    for s, (C0, T) in enumerate((((32.0, 0.0), (4.0, 0.0, 9.0)), ((0.0, -32.0), (1.5, -5.0, 9.0)), ((0.0, 34.0), (0.0, 5.5, 9.0)))):
        for j, (dl, z) in enumerate(((-8.0, 4.0), (0.0, 12.0), (8.0, 7.0), (-4.0, 16.0), (5.0, 2.0))):
            C = np.array([C0[0], C0[1], z], float)
            if C0[0]: C[1] += dl
            else: C[0] += dl
            L.append((C, T, f"s{s}_{j}"))
    return L


def kamera(C, T, nr):
    return TA.kamera(C, T=T, f=(1000.0 if nr.startswith("s") else 700.0))      # Seitenkameras naeher heran (Brennweite), ganzer Modellkasten im Bild


def szene(tmp, wahr, kams, rauschen=0.0, albedo=None):
    od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll"), exist_ok=True); hc = os.path.join(od, "audit", "himmel_cache"); os.makedirs(hc, exist_ok=True)
    fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd, exist_ok=True); os.makedirs(os.path.join(tmp, "modelle", "stl"), exist_ok=True)
    sd = os.path.join(tmp, "seg"); os.makedirs(sd, exist_ok=True)
    json.dump({"1": "building", "2": "sky", "3": "road"}, open(os.path.join(sd, "namen.json"), "w"))
    obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
               seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
    op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
    rng = np.random.default_rng(11)
    for C, T, nr in kams:
        k = kamera(C, T, nr); im, sky = foto(wahr, k, albedo)
        cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
        seg = np.where(sky, 2, 1).astype(np.uint8); seg[-40:] = 3; cv2.imwrite(os.path.join(sd, f"{nr}.png"), seg)
        cv2.imwrite(os.path.join(hc, f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        if rauschen:   # SfM-Kamera verrauscht (Foto bleibt): Zentrum +-rauschen m, Blick +-rauschen Grad
            Cn = np.asarray(C, float) + rng.uniform(-rauschen, rauschen, 3); k = kamera(Cn, T, nr)
            Rr = cv2.Rodrigues(np.radians(rng.uniform(-rauschen, rauschen, 3)))[0] @ cv2.Rodrigues(np.array(k["rvec"]))[0]
            k["rvec"] = cv2.Rodrigues(Rr)[0].ravel().tolist(); k["t"] = (-Rr @ Cn).tolist()
        json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
    return dict(tmp=tmp, op=op, sd=sd)


def lauf(sz, m, name, extra=()):
    p = os.path.join(sz["tmp"], "modelle", "stl", name + ".stl"); m.export(p)
    rc = AF.main([sz["op"], "--stl", p, "--root", sz["tmp"], "--aus", os.path.join(sz["tmp"], "aus"), "--name", name, "--kameras", "0", "--breite", "800",
                  "--seg_dir", sz["sd"], "--wolke", "aus", "--elemente", "aus", "--bilder", "0", "--ohne_kantentiefe", *extra])
    return rc, json.load(open(os.path.join(sz["tmp"], "aus", name, "abweichungen.json")))


def arten_von(b):
    """Arten eines Befunds; 'versetzt' traegt seine Teile (teil_arten: Foto- und Modellkante derselben Stelle)."""
    return set(b.get("teil_arten") or [b["art"]])


def ist_neu(b): return bool(arten_von(b) & set(NEU))


def kurz(L): return [("+".join(sorted(arten_von(b))) if b["art"] == "versetzt" else b["art"], [round(v, 1) for v in b["mitte"]], b["schwere"], b.get("n_fotos")) for b in L][:6]


def nahe(b, c, r): return float(np.linalg.norm(np.asarray(b["mitte"]) - np.asarray(c))) <= r


def im_kasten(b, k, rand=0.4): return all(k[0][i] - rand <= b["mitte"][i] <= k[1][i] + rand for i in range(3))


# Fehlerstellen als Kasten (Modellrahmen): Bogenschultern, abgeflachte Ringseite, abgeflachte Rundturmseite (ganze Hoehe), Dachende bis Turmwand
ORTE = dict(B=((3.5, BOGEN["y"] - BOGEN["r"], BOGEN["zk"]), (4.0, BOGEN["y"] + BOGEN["r"], BOGEN["zk"] + BOGEN["r"])),
            K=((4.0, RING["y"] + RING["ra"] - 0.7, RING["z"] - 1.2), (4.2, RING["y"] + RING["ra"], RING["z"] + 1.2)),
            Z=((RUND["x"] + RUND["r"] - 0.7, RUND["y"] - 1.5, 0.0), (RUND["x"] + RUND["r"], RUND["y"] + 1.5, RUND["h"])),
            N=((-3.3, 4.0, 8.0), (3.3, 4.8, 9.0)))


def main():
    tmp = __import__("pfade").temp_ordner(prefix="abw_bu_")
    kams = kameras(); wahr, alb = welt(albedo=True)
    sz = szene(tmp, wahr, kams, albedo=alb)
    modelle = dict(B=welt(bogen="rechteck"), K=welt(ring="flach"), Z=welt(rund_flach=True), N=welt(spalt=0.8))
    art_soll = dict(B="fehlt_bogen", K="fehlt_bogen", Z="umriss_innen", N="umriss_innen")
    text = dict(B="Torbogen als Rechteck", K="Kreisring abgeflacht", Z="Rundturm vor Wand abgeflacht", N="Pultdach mit Spalt zur Wand")
    for key, m in modelle.items():
        rc, e = lauf(sz, m, key); c = ORTE[key]; B = e["befunde"]
        # L misst die Luecke des ALTEN Messgeraets: Schwere-Lineal von damals (--schwere_streifen, P-J 11.12.: Schwere-Flaeche eines Kantenflecks seit
        # 11.12. Kantenlaenge x TOL_M; die Schwelle 0,5 ist in Einheiten des alten Lineals gesetzt)
        rc_s, e_s = lauf(sz, m, key + "_streifen", ["--schwere_streifen"])
        alt = [b for b in e_s["befunde"] if b["art"] in ALT and im_kasten(b, c) and b["schwere"] >= 0.5]
        pruef(rc == 0 and rc_s == 0 and not alt, f"L{key} Luecke reproduziert ({text[key]}): alte Arten dort ohne deutlichen Befund {kurz(alt)}")
        neu = [b for b in B if art_soll[key] in arten_von(b) and im_kasten(b, c) and b["n_fotos"] >= 3 and b["schwere"] > 0]
        pruef(rc == 0 and bool(neu), f"{key} {text[key]} -> {art_soll[key]} im Kasten {c}: {kurz(neu)} | alle neuen {kurz([b for b in B if ist_neu(b)])}")
        fremd = [b for b in B if ist_neu(b) and b["schwere"] > 0.3 and not any(im_kasten(b, ORTE[k2]) for k2 in ORTE)]
        pruef(not fremd, f"{key} keine neuen Flecken ausserhalb der Fehlerstellen > 0,3: {kurz(fremd)}")
    rc, e = lauf(sz, wahr, "wahr")
    g = [b for b in e["befunde"] if ist_neu(b) and b["schwere"] > 0.3]
    pruef(rc == 0 and not g, f"G Gegenprobe Modell = Wahrheit -> kein fehlt_bogen/umriss_innen > 0,3: {kurz(g)}")
    # A vergleicht die Arten (mit/ohne fehlt_bogen + umriss_innen) bei GLEICHEM Schwere-Lineal; Toleranz 0,3 in Einheiten des alten Lineals (P-J 11.12.)
    rc_w, e = lauf(sz, wahr, "wahr_streifen", ["--schwere_streifen"])
    rc0, e0 = lauf(sz, wahr, "wahr_alt", ["--ohne_bogen_umriss", "--schwere_streifen"])
    summe = lambda L: round(sum(b["schwere"] for b in L if b["art"] != "ungeprueft"), 3)
    sig = lambda b: (b["art"], tuple(b["mitte"]), b["schwere"])
    neu_sig = {sig(b) for b in e["befunde"]}
    weg = [b for b in e0["befunde"] if b["art"] != "ungeprueft" and sig(b) not in neu_sig]
    ohne = [sig(b) for b in weg if not any(nahe(b, c["mitte"], 3 * AF.BUENDEL_M) and (ist_neu(c) or c["art"] == b["art"]) for c in e["befunde"] if sig(c) not in
                                             {sig(x) for x in e0["befunde"]})]
    pruef(rc0 == 0 and abs(summe(e["befunde"]) - summe(e0["befunde"])) <= 0.3 and not ohne,
          f"A Gegenprobe: Schwere-Summe alt {summe(e0['befunde'])} -> neu {summe(e['befunde'])} (+-0,3); {len(weg)} alte Befunde geaendert, jeder mit "
          f"neuem Befund (neue Art/umgebuendelt) in 3 x BUENDEL_M - ohne: {ohne}")
    tmp2 = os.path.join(tmp, "rauschen"); os.makedirs(tmp2)
    sz2 = szene(tmp2, wahr, kams, rauschen=0.1, albedo=alb)
    rc, e = lauf(sz2, wahr, "wahr_rauschen")
    j = [b for b in e["befunde"] if ist_neu(b) and b["schwere"] > 0.3]
    pruef(rc == 0 and not j, f"J Nullkontrolle Kamera-Rauschen 0,1 m/0,1 Grad -> kein neuer Befund > 0,3: {kurz(j)}")
    srcs = []
    for nm in ("bogenlinien", "umriss_innen_karte"):
        fn = getattr(AF, nm, None)
        if fn is None: pruef(False, f"Q {nm}() fehlt"); continue
        src = "\n".join(l.split("#")[0] for l in inspect.getsource(fn).split("\n")); srcs.append(re.sub(r'"""[\s\S]*?"""', "", src))
    lit = re.findall(r"bogen\w*\s*=\s*[\d.]+|ring|rundturm|anbau|schwabentor|\.jpg|\.png", "\n".join(srcs), re.I)
    pruef(not lit, f"Q neue Funktionen ohne Einzelfall-Literale: {lit}")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
