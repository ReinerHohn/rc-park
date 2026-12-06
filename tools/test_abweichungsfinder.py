#!/usr/bin/env python3
"""test_abweichungsfinder.py - BEWEIS (bekannte Wahrheit) fuer tools/abweichungsfinder.py, synthetisch, CPU (embreex, venv-seg), ohne SegFormer.

Wahrheit = Turm (Quader 8 x 8 x 20 m) + Haube (Kegel r 2,5 m, h 4 m) auf dem Dach + Band (Vorsprung 0,4 m bei z 10). "Fotos" aus der Wahrheit gerendert
(Schattierung nach Normale, Himmel blau), Himmelsmaske = leer in der Wahrheit (nicht aus dem Modell). 8 Kameras rundum, unten + erhoeht.
  T1 Nullkontrolle: Modell = Wahrheit -> keine Befunde mit Schwere > 0,5 (Fehlalarm).
  T2 Formklasse/fehlt: Haube fehlt (Dach flach) -> Befund fehlt_umriss oben (z >= 20), >= 3 Fotos.
  T3 zu viel: Turm 2 m hoeher -> Befund zuviel_umriss oben.
  T4 Band fehlt -> Befund fehlt_kante bei z ~10 (Kante im Foto, nicht im Modell).
  T5 Reihenfolge: in T2 steht der Hauben-Befund unter den ersten 3 (kleines Teil nicht untergewichtet).
  T8 (Fleck 1204j#1, 05.12.2026) ferne Stadtsilhouette: Modell = Turm richtig, die Fotos zeigen dahinter einen Haeuserring (r 150 m) am Horizont im Band
     um den Turmumriss -> KEIN fehlt_umriss mit Schwere > 1,0 (Raumschnitt: andere Fotos sehen an den Kreuzungs-Voxeln Himmel). Vorher S 4,04.
     Grenze (ehrlich): Kreuzungs-Voxel knapp UEBER dem Dach (S ~0,6) bleiben - die tiefen Kameras sehen dort die echte Haube, nicht Himmel.
  T9 Tiefen-Gegenprobe umriss_tiefen_veto: Wolke 60 m hinter / 10 m vor dem naechsten Modellpixel = fremd (weg), Wolke in Modelltiefe oder keine Wolke = bleibt.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichungsfinder.py   (~30 s)
"""
import sys, os, json, math, shutil
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fotokanten_tor as FT
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def turm(haube=True, hoehe=20.0, band=True):
    T = [trimesh.creation.box(extents=[8, 8, hoehe])]; T[0].apply_translation([0, 0, hoehe / 2])
    if band:
        b = trimesh.creation.box(extents=[8.8, 8.8, 0.6]); b.apply_translation([0, 0, 10.0]); T.append(b)
    if haube:
        k = trimesh.creation.cone(radius=2.5, height=4.0, sections=24); k.apply_translation([0, 0, hoehe]); T.append(k)
    return trimesh.util.concatenate(T)


def kamera(C, T=(0, 0, 12.0), f=700.0, W=800, H=600):
    C = np.asarray(C, float); fw = np.asarray(T, float) - C; fw /= np.linalg.norm(fw)
    r = np.cross(fw, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(fw, r); R = np.vstack([r, d, fw]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2, k1=0.0, bild=[W, H], sfm_guete={"klasse": "gut"},
                rahmen_verschiebung=[0, 0, 0])


def ring(r=150.0, h=26.0):
    m = trimesh.creation.annulus(r_min=r, r_max=r + 3.0, height=h, sections=96); m.apply_translation([0, 0, h / 2]); return m


def foto(mesh, k):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    R, _ = cv2.Rodrigues(np.array(k["rvec"])); W, H = k["bild"]
    O, D, _ = FT.strahlen(R, np.array(k["t"]), k["f_px"], k["cx"], k["cy"], W, H)
    fid = RayMeshIntersector(mesh).intersects_first(O, D).reshape(H, W); hit = fid >= 0
    n = np.asarray(mesh.face_normals)[fid[hit]]; hell = 60 + 160 * np.abs(n @ np.array([0.5, 0.3, 0.8]) / np.linalg.norm([0.5, 0.3, 0.8]))
    im = np.zeros((H, W, 3), np.uint8); im[:] = (215, 160, 110); im[hit] = hell[:, None].astype(np.uint8)
    im[-40:] = (90, 100, 95)                                                                     # Boden unten (Himmelsbereinigung: Bauwerk steht auf dem Boden)
    return cv2.GaussianBlur(im, (3, 3), 0), ~hit & (np.arange(H)[:, None] < H - 40)


def test_befund_ansichten():
    mitte = np.array([3.0, 23.0, 2.5])
    pos = {"gross": np.array([100., 0., 0.]), "aehnlich": np.array([90., 10., 0.]), "seitlich": np.array([25., -24., 0.])}
    infos = {nr: {"R": np.eye(3), "t": -(mitte + dp)} for nr, dp in pos.items()}
    flecken = [dict(nr="gross", fl_m2=2.0), dict(nr="gross", fl_m2=1.5),
               dict(nr="aehnlich", fl_m2=0.9), dict(nr="seitlich", fl_m2=0.4)]
    pruef(AF.befund_ansichten(flecken, mitte, infos) == ["gross", "seitlich"],
          "Detailbeleg zeigt trotz groesserer aehnlicher Flecken die unabhaengige Blickrichtung")


def main():
    # Frontale Sicht eines Pfostens vor paralleler Wand: der Sprung ist unter 3 % der Kameratiefe.
    tiefe = np.full((32, 48), 86.0, np.float32)
    tiefe[:, :3] = np.nan
    tiefe[:, 24:28] -= 1.27
    hit = np.isfinite(tiefe)
    nrm = np.zeros((*hit.shape, 3), np.float32)
    nrm[..., 1] = -1
    ms, mi, _ = AF.modellkanten(hit, tiefe, nrm)
    vorher = AF.modellbild(hit, np.where(hit, 86.0, np.nan), nrm, ms | mi)
    bild = AF.modellbild(hit, tiefe, nrm, ms | mi)
    pruef(not mi[:, 22:30].any() and np.ptp(bild[16, 22:30]) >= 30
          and np.array_equal(bild[:, :12], vorher[:, :12]),
          "Sichtbeleg zeigt Pfosten vor paralleler Rueckwand bei unveraenderter Messkante und Silhouette")
    # Nahe Pfostenkante bei grosser Distanz und schraeg gesehenes, ebenes Negativ.
    yy, xx = np.indices(tiefe.shape, dtype=np.float32)
    punkte = np.stack((xx * 0.1, tiefe, yy * 0.1), axis=-1)
    _, mi_neu, _ = AF.modellkanten(hit, tiefe, nrm, punkte=punkte)
    pruef(mi_neu[16, 24] and mi_neu[16, 27] and not mi_neu[16, 25:27].any(),
          "Geometrische Sprungmessung sieht beide Pfostenkanten unter 3 % der Kameratiefe")
    schraeg = 20 + 4 * xx
    pk = np.stack((xx, schraeg, yy), axis=-1)
    nn = np.broadcast_to(np.array([4.0, -1.0, 0.0]) / math.sqrt(17), nrm.shape)
    _, mi_alt, _ = AF.modellkanten(np.ones_like(hit), schraeg, nn)
    _, mi_neu, _ = AF.modellkanten(np.ones_like(hit), schraeg, nn, punkte=pk)
    pruef(mi_alt.any() and not mi_neu.any(), "Schraege Ebene ohne Scheinkante trotz 4 m z-Differenz je Pixel")
    test_befund_ansichten()
    tmp = __import__("pfade").temp_ordner(prefix="abwf_test_")
    try:
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
        # Abdeckungskarte (T7): Band ist gebaut und sichtbar, 'Spitze' z 26-28 steht in elemente.json, das Modell hat dort nichts -> UNGEPRUEFT ROT
        json.dump([dict(element="Band z 9.7-10.3", z0=9.7, z1=10.3), dict(element="Spitze z 26-28", z0=26.0, z1=28.0)], open(os.path.join(od, "elemente.json"), "w"))
        wahr = turm()
        def fotos(welt):
            for i in range(8):
                az = 2 * math.pi * i / 8 + 0.3; C = [40 * math.cos(az), 40 * math.sin(az), 3.0 + 20 * (i % 2)]
                k = kamera(C); nr = f"k{i}"; json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
                im, sky = foto(welt, k); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
                cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        fotos(wahr)
        bounds = wahr.bounds.T
        alle_kameras, _, n_geeignet = AF.kameras_mit_modell(op, obj, tmp, 0, None, bounds)
        stichprobe, _, _ = AF.kameras_mit_modell(op, obj, tmp, 2, None, bounds)
        pruef(len(alle_kameras) == n_geeignet == 8 and len(stichprobe) == 2,
              "Kette misst alle geeigneten Kameras; Stichprobe bleibt explizit waehlbar")
        def lauf(m, name):
            p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
            rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", "8", "--breite", "800", "--ohne_seg", "--bilder", "2"])
            e = json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))
            return rc, e["befunde"]
        # T6 (Befund 30.11.: aus dem Cache gelesene Klassennamen hatten Text-Schluessel -> Stoerer-/Gebaeudemaske leer, fehlt_umriss nie moeglich)
        sd = os.path.join(tmp, "seg"); os.makedirs(sd); json.dump({"1": "building", "4": "tree"}, open(os.path.join(sd, "namen.json"), "w"))
        cv2.imwrite(os.path.join(sd, "k0.png"), np.zeros((4, 4), np.uint8))
        nm = AF.seg_rechnen([{"nr": "k0"}], sd, 800)
        pruef(nm.get(4) == "tree" and all(isinstance(k_, int) for k_ in nm), f"T6 SegFormer-Cache: Klassenschluessel int ({list(nm)[:3]})")
        rc, B = lauf(wahr, "null")
        schwer = [b for b in B if b["schwere"] > 0.5]
        pruef(rc == 0 and not schwer, f"T1 Nullkontrolle: rc {rc}, {len(B)} Befunde, davon Schwere > 0,5: {[(b['art'], b['mitte'], b['schwere']) for b in schwer][:3]}")
        messen = AF.foto_messen
        try:
            AF.foto_messen = lambda *args: (None, "Kamera passt nicht (Test)")
            rc_leer = AF.main([op, "--stl", os.path.join(tmp, "modelle", "stl", "null.stl"),
                               "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", "alle_verworfen",
                               "--kameras", "8", "--breite", "800", "--ohne_seg"])
        finally:
            AF.foto_messen = messen
        pruef(rc_leer == 2 and not os.path.exists(os.path.join(tmp, "aus", "alle_verworfen", "abweichungen.json")),
              "Kamerator verwirft alle Fotos: kein Urteil und keine leere Messdatei")
        A = {z["element"].split("_")[0]: z for z in json.load(open(os.path.join(tmp, "aus", "null", "abweichungen.json")))["abdeckung"]}
        ba, sp = A.get("band"), A.get("spitze")
        pruef(bool(ba) and ba["fotos_messen"] >= 3 and ba["urteil"] != "UNGEPRUEFT ROT" and bool(sp) and sp["urteil"] == "UNGEPRUEFT ROT"
              and any(b["art"] == "ungeprueft" and b["element"] == sp["element"] for b in B),
              f"T7 Abdeckung: Band {ba and (ba['urteil'], ba['fotos_messen'])}, Spitze {sp and (sp['urteil'], sp['grund'])}")
        rc, B = lauf(turm(haube=False), "ohne_haube"); B = [b for b in B if b["art"] != "ungeprueft"]
        oben = [i for i, b in enumerate(B) if b["art"] == "fehlt_umriss" and b["mitte"][2] >= 19.5 and b["n_fotos"] >= 3]
        pruef(bool(oben), f"T2 Haube fehlt -> fehlt_umriss oben: {[(b['art'], b['mitte'][2], b['n_fotos']) for b in B][:4]}")
        pruef(bool(oben) and oben[0] < 3, f"T5 Hauben-Befund unter den ersten 3 (Rang {oben[0] + 1 if oben else None})")
        rc, B = lauf(turm(hoehe=22.0), "zu_hoch")
        pruef(any(b["art"] == "zuviel_umriss" and b["mitte"][2] >= 19.5 for b in B), f"T3 Turm 2 m zu hoch -> zuviel_umriss oben: {[(b['art'], b['mitte'][2]) for b in B][:4]}")
        rc, B = lauf(turm(band=False), "ohne_band")
        pruef(any(b["art"] in ("fehlt_kante", "versetzt") and 8.5 <= b["mitte"][2] <= 11.5 for b in B), f"T4 Band fehlt -> fehlt_kante z~10: {[(b['art'], b['mitte'][2]) for b in B][:5]}")
        # T10 STETIGER RESTWERT je Foto (05.12., Konvergenz-Rauschen): jedes gewaehlte Foto steht in rest_je_foto (kam_hash, finder_version);
        # Nullkontrolle hat den kleinsten mittleren Restwert, jede Formabweichung hebt ihn (ohne Fleck-Schwellen)
        R = {n: json.load(open(os.path.join(tmp, "aus", n, "abweichungen.json"))) for n in ("null", "ohne_haube", "zu_hoch", "ohne_band")}
        mr = {n: float(np.mean([v["rest_m"] for v in e["rest_je_foto"].values() if v["rest_m"] is not None])) for n, e in R.items()}
        e0 = R["null"]
        pruef(len(e0["rest_je_foto"]) == e0["kameras"] and all(v.get("kam_hash") for v in e0["rest_je_foto"].values()) and len(e0.get("finder_version") or "") == 12
              and e0.get("stl_sha1"), f"T10 rest_je_foto fuer jedes gewaehlte Foto + kam_hash + finder_version ({len(e0['rest_je_foto'])}/{e0['kameras']})")
        pruef(all(mr["null"] < mr[n] for n in ("ohne_haube", "zu_hoch", "ohne_band")), f"T10 Restwert Nullkontrolle kleiner als jede Abweichung: { {k: round(v, 4) for k, v in mr.items()} }")
        # T11 Messgeraet-Kennung: Doku/Kommentar aendern das Lineal nicht, Code schon
        vd = os.path.join(tmp, "fv"); os.makedirs(vd)
        for n_ in ("abweichungsfinder.py", "fotokanten_tor.py"): shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), n_), vd)
        v0 = AF.finder_version(vd); q = os.path.join(vd, "abweichungsfinder.py"); src = open(q).read()
        open(q, "w").write(src.replace('"""abweichungsfinder.py -', '"""abweichungsfinder.py (Doku geaendert) -', 1).replace("# ---- Modulkonstanten", "# ---- Modulkonstanten (Kommentar)", 1))
        v1 = AF.finder_version(vd); open(q, "w").write(src.replace("TOL_M = 0.2 ", "TOL_M = 0.25", 1)); v2 = AF.finder_version(vd)
        pruef(v0 == v1 and v0 != v2 and v0 == AF.finder_version(), f"T11 finder_version: Doku gleich ({v0} {v1}), Code anders ({v2})")
        # T9 Tiefen-Gegenprobe (reine Funktion)
        tv = getattr(AF, "umriss_tiefen_veto", None)
        if tv is None: pruef(False, "T9 umriss_tiefen_veto fehlt (keine Tiefen-Gegenprobe fuer fehlt_umriss)")
        else:
            fu = np.ones((1, 4), bool); zv = np.full((1, 4), 40.0, np.float32); zf = np.array([[100.0, 25.0, 41.0, np.inf]], np.float32)
            r_, n_ = tv(fu, zf, zv)
            pruef(r_.tolist() == [[False, False, True, True]] and n_ == 2 and tv(fu, None, zv)[0].all(), f"T9 Tiefen-Gegenprobe: {r_.tolist()} verworfen {n_}")
        # T8 ferne Stadtsilhouette am Horizont (Fotos neu: Turm + Haeuserring), Modell = Turm richtig -> kein fehlt_umriss
        fotos(trimesh.util.concatenate([wahr, ring()]))
        rc, B = lauf(wahr, "horizont")
        fu_ = [(b["mitte"], b["schwere"], b["n_fotos"]) for b in B if b["art"] == "fehlt_umriss" and b["schwere"] > 1.0]
        pruef(rc == 0 and not fu_, f"T8 ferne Stadtsilhouette (Ring r 150 m) -> kein fehlt_umriss: {fu_[:3]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
