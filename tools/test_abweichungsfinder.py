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
  T12 (Fleck auto12051636#5, 06.12.) DIREKT ANGEBAUTES NACHBARHAUS: Fotos = Turm + Haus (breiter als der Turm, 8 m tief, Giebel) an der Wand +y, Modell =
     Turm richtig -> der Giebel steht in Modelltiefe (Tiefen-Gegenprobe greift nicht, ohne Wolke ohnehin nicht). Triangulation der Fleck-Voxel ueber >= 3
     getrennte Kameras liegt ausserhalb des Modellgrundrisses + FREMD_RAND_M -> 'fremd_umriss' Schwere 0 (bleibt in der Liste). Gegenprobe T2: Haube bleibt.
  T13 (Fleck auto12051636#3, 06.12.) MALEREI: gemaltes Rechteck (nur Farbe) auf der Wand +x und daneben echtes Fenster mit 0,5 m Laibung, Modell = glatte
     Wand -> Malerei 'farbkante_flach' Schwere 0 (Kanten-Tiefen-Sweep entlang der Sehstrahlen: Lage auf der Wandebene in >= 3 Kameras), Fenster bleibt
     fehlt_kante/versetzt mit Schwere > 0. Gegenprobe T4: Band (Ausladung 0,4 m) bleibt fehlt_kante.
  T14 (Fleck auto12051636#9, 06.12.) BILDFESTE EINBLENDUNG: 8 Bilder EINES Videos (Name <clip>__vf_NNN), Kamera faehrt 0,4 m je Bild, Untertitel 'AROUND'
     an fester Pixelstelle ueber dem Turm -> 'bildfest' Schwere 0 (Kante an derselben Pixelstelle, waehrend ein Weltpunkt dort >= 2 x Toleranz wandert).
     Gegenprobe: dieselben Videobilder ohne Untertitel, Modell ohne Band -> Band bleibt fehlt_kante/versetzt mit Schwere > 0, nie bildfest.
     T14b gemischt: Untertitel UND fehlendes Band -> Band bleibt (Schwere > 0,5), bildfeste Videobilder werden aus der Gruppe genommen (eigener Eintrag).
  T9 Tiefen-Gegenprobe umriss_tiefen_veto: Wolke 60 m hinter / 10 m vor dem naechsten Modellpixel = fremd (weg), Wolke in Modelltiefe oder keine Wolke = bleibt.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichungsfinder.py   (~30 s)
"""
import sys, os, json, math, shutil, glob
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


def nachbarhaus():
    """Haus direkt an der Turmwand +y (y 4..12), breiter als der Turm (x -6..6), Traufe z 13, Giebel z 17 (First entlang y)."""
    v = [[x, y, z] for x in (-6, 6) for y in (4, 12) for z in (0, 13)] + [[0, y, 17] for y in (4, 12)]
    return trimesh.convex.convex_hull(np.array(v, float))


def turm_fenster_malerei():
    """Wahrheit fuer T13: Turm wie turm(), Wand +x mit Fensteroeffnung (y -3..-1,6, z 4..6,5, Laibung 0,5 m) und gemaltem Rechteck
    (y 0,5..3, z 3..7, nur Farbe: Platte 4 mm). Rueckgabe (Mesh, Albedo je Flaeche)."""
    def box(x0, x1, y0, y1, z0, z1):
        b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b
    T = [box(-4, 3.5, -4, 4, 0, 20), box(3.5, 4, -4, 4, 0, 4), box(3.5, 4, -4, 4, 6.5, 20), box(3.5, 4, -4, -3, 4, 6.5), box(3.5, 4, -1.6, 4, 4, 6.5)]
    b = trimesh.creation.box(extents=[8.8, 8.8, 0.6]); b.apply_translation([0, 0, 10.0]); T.append(b)
    k = trimesh.creation.cone(radius=2.5, height=4.0, sections=24); k.apply_translation([0, 0, 20.0]); T.append(k)
    mal = box(4.0, 4.004, 0.5, 3.0, 3.0, 7.0)
    m = trimesh.util.concatenate(T + [mal]); alb = np.ones(len(m.faces)); alb[-len(mal.faces):] = 0.35
    return m, alb


def ring(r=150.0, h=26.0):
    m = trimesh.creation.annulus(r_min=r, r_max=r + 3.0, height=h, sections=96); m.apply_translation([0, 0, h / 2]); return m


def foto(mesh, k, albedo=None):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    R, _ = cv2.Rodrigues(np.array(k["rvec"])); W, H = k["bild"]
    O, D, _ = FT.strahlen(R, np.array(k["t"]), k["f_px"], k["cx"], k["cy"], W, H)
    fid = RayMeshIntersector(mesh).intersects_first(O, D).reshape(H, W); hit = fid >= 0
    n = np.asarray(mesh.face_normals)[fid[hit]]; hell = 60 + 160 * np.abs(n @ np.array([0.5, 0.3, 0.8]) / np.linalg.norm([0.5, 0.3, 0.8]))
    if albedo is not None: hell = hell * np.asarray(albedo, float)[fid[hit]]                     # Farbe je Flaeche (Malerei)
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
        def fotos(welt, n=8, albedo=None, video=0, text=None):
            for f_ in glob.glob(os.path.join(od, "messprotokoll", "K-*.json")): os.remove(f_)
            for i in range(video):                                                               # Videobilder: Kamera faehrt seitlich, Einblendung bildfest
                C = np.array([26.0, 18.0 + 0.4 * i, 14.0]); k = kamera(C, T=(0, 0.4 * i, 10.0)); nr = f"clip__vf_{i:03d}"
                json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
                im, sky = foto(welt, k, albedo)
                if text: cv2.putText(im, text, (300, 330), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (250, 250, 250), 5, cv2.LINE_8)
                cv2.imwrite(os.path.join(fd, f"{nr}.png"), im); cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
            for i in range(n):
                az = 2 * math.pi * i / n + 0.3; C = [40 * math.cos(az), 40 * math.sin(az), 3.0 + 20 * (i % 2)]
                k = kamera(C); nr = f"k{i}"; json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
                im, sky = foto(welt, k, albedo); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
                cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        fotos(wahr)
        bounds = wahr.bounds.T
        alle_kameras, _, n_geeignet = AF.kameras_mit_modell(op, obj, tmp, 0, None, bounds)
        stichprobe, _, _ = AF.kameras_mit_modell(op, obj, tmp, 2, None, bounds)
        pruef(len(alle_kameras) == n_geeignet == 8 and len(stichprobe) == 2,
              "Kette misst alle geeigneten Kameras; Stichprobe bleibt explizit waehlbar")
        def lauf(m, name, n=8):
            p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
            rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", str(n), "--breite", "800", "--ohne_seg", "--bilder", "2"])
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
        pruef(any(b["art"] in ("fehlt_kante", "versetzt") and 8.5 <= b["mitte"][2] <= 11.5 and b["schwere"] > 0 for b in B), f"T4 Band fehlt -> fehlt_kante z~10: {[(b['art'], b['mitte'][2]) for b in B][:5]}")
        pruef(not any(b["art"] == "farbkante_flach" and 8.5 <= b["mitte"][2] <= 11.5 for b in B), f"T4 Gegenprobe: Band mit Ausladung nie farbkante_flach {[(b['art'], b['mitte'][2], b.get('farbkante')) for b in B if 8.5 <= b['mitte'][2] <= 11.5][:3]}")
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
        for n_ in ("abweichungsfinder.py", "fotokanten_tor.py", "kamera_sfm_guete.py", "endmodell_tor.py"): shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), n_), vd)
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
        # T12 direkt angebautes Nachbarhaus (Fotos: Turm + Haus, Modell: Turm richtig)
        fotos(trimesh.util.concatenate([wahr, nachbarhaus()]), n=16)
        rc, B = lauf(wahr, "nachbar", n=16)
        haus = [b for b in B if b["art"] in ("fehlt_umriss", "fremd_umriss") and b["mitte"][1] > 4.0]
        pruef(rc == 0 and not [b for b in haus if b["art"] == "fehlt_umriss" and b["schwere"] > 0.5],
              f"T12 Nachbarhaus am Turm -> kein fehlt_umriss mit Schwere > 0,5: {[(b['art'], b['mitte'], b['schwere'], b.get('fremd')) for b in haus][:4]}")
        pruef(any(b["art"] == "fremd_umriss" and b["schwere"] == 0 and b.get("schwere_roh", 0) > 0 and b.get("fremd") == "belegt" for b in haus),
              "T12 Nachbarhaus bleibt in der Liste als fremd_umriss (Schwere 0, schwere_roh, fremd belegt)")
        # T13 Malerei + Fenster mit Laibung (Fotos: Wahrheit mit Farbe, Modell: glatte Wand)
        tw, alb = turm_fenster_malerei(); fotos(tw, n=16, albedo=alb)
        rc, B = lauf(wahr, "malerei", n=16)
        def bei(b, y0, y1): return b["mitte"][0] > 3.0 and y0 <= b["mitte"][1] <= y1 and 2.5 <= b["mitte"][2] <= 7.5
        mal = [b for b in B if bei(b, 0.3, 3.2) and b["art"] in ("fehlt_kante", "versetzt", "farbkante_flach")]
        fen = [b for b in B if bei(b, -3.3, -1.3) and b["art"] in ("fehlt_kante", "versetzt", "farbkante_flach")]
        pruef(bool(mal) and not [b for b in mal if b["schwere"] > 0] and any(b["art"] == "farbkante_flach" for b in mal),
              f"T13 Malerei -> farbkante_flach Schwere 0: {[(b['art'], b['mitte'], b['schwere'], b.get('farbkante')) for b in mal][:4]}")
        # 06.12. Teilflecken (abweichungsfinder.teilflecken): das Fenster kommt als Teile je Laibungskante (linke/rechte Kante, 1,4 m auseinander);
        # Schwere je Sammelfleck (teil_von) = Summe der Teile = Schwere des frueheren Einzelbefunds (vorher 0,882 = 0,489 + 0,393)
        je_s = {}
        for b in fen:
            if b["art"] in ("fehlt_kante", "versetzt"): je_s[b.get("teil_von") or id(b)] = je_s.get(b.get("teil_von") or id(b), 0.0) + b["schwere"]
        pruef(any(v > 0.5 for v in je_s.values()) and not any(b["art"] == "farbkante_flach" for b in fen),
              f"T13 Gegenprobe Fenster mit Laibung bleibt fehlt_kante: {[(b['art'], b['mitte'], b['schwere'], b.get('farbkante'), b.get('teil_von')) for b in fen][:4]}")
        # T14 bildfeste Einblendung (Video-Untertitel) + Gegenprobe Band
        fotos(wahr, n=16, video=8, text="AROUND")
        rc, B = lauf(wahr, "untertitel", n=24)
        vid = [b for b in B if b["art"] in ("fehlt_kante", "versetzt", "bildfest") and any("__vf_" in f_ for f_ in b["fotos"])]
        pruef(any(b["art"] == "bildfest" for b in vid) and not [b for b in vid if b["schwere"] > 0.5],
              f"T14 Untertitel -> bildfest Schwere 0: {[(b['art'], b['mitte'], b['schwere'], b.get('bildfest_probe')) for b in vid][:4]}")
        fotos(wahr, n=16, video=8)
        rc, B = lauf(turm(band=False), "video_band", n=24)
        bd = [b for b in B if 8.5 <= b["mitte"][2] <= 11.5 and b["art"] in ("fehlt_kante", "versetzt", "bildfest")]
        pruef(any(b["art"] in ("fehlt_kante", "versetzt") and b["schwere"] > 0 for b in bd) and not any(b["art"] == "bildfest" for b in bd),
              f"T14 Gegenprobe: Band in Videobildern bleibt fehlt_kante: {[(b['art'], b['mitte'], b['schwere']) for b in bd][:4]}")
        # T14b gemischt (Fleck #9: Einblendung in einem Teil der Fotos ueber einer echten Abweichung): Untertitel ueber dem fehlenden Band
        fotos(wahr, n=16, video=8, text="AROUND")
        rc, B = lauf(turm(band=False), "video_band_text", n=24)
        bd = [b for b in B if 8.5 <= b["mitte"][2] <= 11.5 and b["art"] in ("fehlt_kante", "versetzt", "bildfest")]
        pruef(any(b["art"] in ("fehlt_kante", "versetzt") and b["schwere"] > 0.5 for b in bd) and any(b["art"] == "bildfest" for b in B),
              f"T14b Untertitel ueber fehlendem Band: Band bleibt, Einblendung bildfest: {[(b['art'], b['mitte'], b['schwere'], len(b['fotos']), b.get('bildfest_entfernt') and len(b['bildfest_entfernt'])) for b in bd][:5]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
