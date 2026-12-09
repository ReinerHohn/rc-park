#!/usr/bin/env python3
"""test_abweichung_nachbar.py - BEWEIS fuer die Klasse 'Nachbarhaus der Strassenzeile verdeckt das Modell, die objekteigene Wolke kennt es nicht'
(09.12.2026, Finder-Lauf kurz_20261209_142513: Rang 1 'versetzt' Nord z 14,3 S 2,77 ('eckquader_z100-267' = nur z-Scheibe) und Rang 2 z 11,5 S 2,59 an der
Holzgalerie - am Foto keine Formabweichung der Galerie (Mittelpfosten y 15,65 = Modell 15,65, Holm z 11,95 / 11,97, Schwelle 10,65 / 10,65), sondern Malerei,
Oberleitung und Kanten der NACHBARHAEUSER vor der Galerie: Kameras 48-120 m oben in der Gasse, Fotowolke dort 0-3 Punkte je m2, commons_orig2__015 zeigt nur
Haeuser (Turm zu 98 % verdeckt) und wurde trotzdem gemessen).
Verwandt: tools/abweichungsfinder.py (nachbarn_laden, nachbar_maske, Verbraucher stoer), tools/fassade_ortho.py (nachbarn_netz = LoD2-Nachbarn, dieselbe Quelle),
tools/test_abweichungsfinder.py (Kamera-Helfer), tools/wolke_verdeckung.py (Wolken-Verdecker, blind ohne Punkte).

Teil A synthetisch (CPU, embreex, < 5 s) - nachbar_maske, viele Varianten in EINEM Test:
  A1 Nachbar 7-12 m VOR der Wand verdeckt Modellpixel -> maskiert (Wand +x und -y, zwei Abstaende).
  A2 Gegenprobe angebauter Nachbar, 0,3 m stark an der Wand (innerhalb NACHBAR_BAND_M) -> NICHT maskiert (kann fehlender eigener Anbau sein).
  A3 Gegenprobe Nachbar HINTER dem Modell neben dem Umriss -> NICHT maskiert (dort kann das Foto einen fehlenden eigenen Teil zeigen).
  A4 'nichts gefunden': Nachbar ausserhalb des Bilds -> leere Maske (kein None), ohne Nachbar-Verdecker -> None.
Teil B ECHTE EINGABEN (Schwabentor-1122, neuester abgeschlossener Kurzlauf - Befund aus kurz_20261209_142513, STL + Kameras + LoD2; fehlen sie: 'NICHT PRUEFBAR', zaehlt als Fehler, nie still gruen):
  B1 Stand vor dem Fix (ohne Nachbar-Verdecker): in den Gassenfotos liegen Fleckpixel (fehlt/zuviel/umriss_innen-Teile) HINTER dem LoD2-Nachbarn - ROT reproduziert.
  B2 mit LoD2-Nachbarn: dort 0 Fleckpixel.
  B3 Gegenprobe in allen 4 Fotos (auch commons_orig2__009, Galerie frei): Fleckpixel weiter als 40 px vom Nachbarn mit/ohne gleich (+-5 %).
Teil C N4/N5: nachbarn_laden ohne LoD2 -> None mit Grund (nicht still); Quelltext ohne Objekt-/Seiten-/Zahl-Literale.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_nachbar.py   (~60 s, CPU)
"""
import sys, os, json, re, inspect
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichungsfinder as TA

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)

def _lauf():
    """Neuester ABGESCHLOSSENER Kurzlauf (kurzkette_ergebnis.json da) mit objekt.json + STL; Laufordner rotieren (142513 war am selben Tag weg)."""
    if os.environ.get("TEST_NACHBAR_LAUF"): return os.environ["TEST_NACHBAR_LAUF"]
    import glob
    for d in sorted(glob.glob("/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_*"), reverse=True):
        r = os.path.join(d, "repo")
        if os.path.exists(os.path.join(d, "kurzkette_ergebnis.json")) and os.path.exists(os.path.join(r, "modelle", "schwabentor-1122", "objekt.json")) \
                and os.path.exists(os.path.join(r, "modelle", "stl", "schwabentor-1122_1-87.stl")):
            return r
    return "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/(kein abgeschlossener Kurzlauf)/repo"
LAUF = _lauf()
GASSE = ["netz_commons_geo__022_Freiburg_im_Breisgau_TodorBozhinov_11", "eigen__IMG_20261106_113019", "video_frames_Bbzk0Qpb5l0__vf_208"]
FREI = "commons_orig2__009"
HIMMEL_WIDERSPRUCH = ["video_frames_LMS3Va6psfY__vf_008", "video_frames_LMS3Va6psfY__vf_004"]   # LoD2 'davor', Foto zeigt Himmel


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b


def maske(nb, C, modell):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    k = TA.kamera(C); cam = dict(k=k, R=cv2.Rodrigues(np.array(k["rvec"]))[0], nr="s"); P0 = dict(W=800, H=600, f=700.0, cx=400.0, cy=300.0)
    hit, depth = AF.rendern(cam, RayMeshIntersector(modell), modell, P0)[:2]
    _, lb = cv2.distanceTransformWithLabels((~hit).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    hy, hx = np.nonzero(hit); zt = np.zeros(lb.max() + 1, np.float32); zt[lb[hy, hx]] = depth[hy, hx]; zvoll = np.where(hit, depth, zt[lb])
    AF.NACHBAR = None if nb is None else dict(mesh=nb, ray=RayMeshIntersector(nb))
    m = AF.nachbar_maske(cam, P0, hit, depth, zvoll); AF.NACHBAR = None
    return m, hit


def teil_a():
    turm = TA.turm(band=False)
    for C, nb, name in (([40.0, 1.0, 3.0], box(11, 14, 0.5, 3.5, 0, 8), "Wand +x, Nachbar 7 m davor"),
                        ([1.0, -45.0, 3.0], box(-3.5, -0.5, -20, -16, 0, 7), "Wand -y, Nachbar 12 m davor")):
        m, hit = maske(nb, C, turm)
        pruef(m is not None and (m & hit).sum() > 2000, f"A1 {name}: verdeckte Modellpixel maskiert ({int((m & hit).sum()) if m is not None else None} px)")
    m, hit = maske(box(-2, 2, 4.0, 4.3, 0, 8), [40.0, 25.0, 3.0], turm)                # angebaut an Wand +y, 0,3 m stark (Wandtiefe)
    pruef(m is not None and (m & hit).sum() == 0, f"A2 Gegenprobe angebauter Nachbar (Wandtiefe) nicht maskiert ({int((m & hit).sum())} px)")
    m, hit = maske(box(-14, -10, 5, 9, 0, 14), [40.0, -2.0, 3.0], turm)                # hinter dem Turm, schaut seitlich vorbei
    pruef(m is not None and m.sum() == 0, f"A3 Gegenprobe Nachbar HINTER dem Modell neben dem Umriss nicht maskiert ({int(m.sum())} px)")
    m, hit = maske(box(-5, -3, 200, 204, 0, 8), [40.0, 1.0, 3.0], turm)
    m0, _ = maske(None, [40.0, 1.0, 3.0], turm)
    pruef(m is not None and m.sum() == 0 and m0 is None, f"A4 Nachbar nicht im Bild -> leere Maske ({int(m.sum())} px); ohne Verdecker -> None ({m0})")
    AF.NACHBAR_UNTER_DACH.clear()
    m, hit = maske(box(30, 50, -10, 10, 0, 12), [40.0, 1.0, 3.0], turm)               # Kamera steht IN einem LoD2-Haus (Dach ueber ihr)
    pruef(m is None and "s" in AF.NACHBAR_UNTER_DACH, f"A5 Kamera unter LoD2-Dach -> kein Verdecker (sonst ganzes Bild 'verdeckt'), gemeldet ({m if m is None else int(m.sum())})")


def teil_b():
    objp = os.path.join(LAUF, "modelle", "schwabentor-1122", "objekt.json"); stl = os.path.join(LAUF, "modelle", "stl", "schwabentor-1122_1-87.stl")
    if not (os.path.exists(objp) and os.path.exists(stl)):
        pruef(False, f"B NICHT PRUEFBAR: echte Eingaben fehlen ({LAUF}) - Test auf neuen Kurzlauf umstellen"); return
    import fotokanten_tor as FK
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    obj = json.load(open(objp)); od = os.path.dirname(objp); root = os.path.dirname(os.path.dirname(od))
    alle = {c["nr"]: c for c in FK.kameras_waehlen(objp, obj, root, 100000, None)[0]}
    nb, txt = AF.nachbarn_laden(obj, None)
    if nb is None: pruef(False, f"B NICHT PRUEFBAR: {txt}"); return
    hdirs = FK.himmel_dirs(od, None); AF.KANTENTIEFE = False
    def flecken(c, mit):
        mesh = FK.stl_laden(stl, 87 / 1000.0); rv = np.asarray(c["k"].get("rahmen_verschiebung") or [0, 0, 0], float); mesh.apply_translation(rv)
        AF.NACHBAR_PX.clear()
        if mit: n_ = nb.copy(); n_.apply_translation(rv); AF.NACHBAR = dict(mesh=n_, ray=RayMeshIntersector(n_))
        else: AF.NACHBAR = None
        try: r, g = AF.foto_messen(c, mesh, RayMeshIntersector(mesh), hdirs, None, {}, AF.BREITE)
        finally: AF.NACHBAR = None
        return r, g, rv, dict(AF.NACHBAR_PX)
    for nr in GASSE + [FREI]:
        c = alle.get(nr)
        if c is None: pruef(False, f"B NICHT PRUEFBAR: Kamera {nr} fehlt"); continue
        r0, g0, rv, _ = flecken(c, False); r1, g1, _, px1 = flecken(c, True)
        if r0 is None or r1 is None: pruef(False, f"B {nr[:40]}: nicht gemessen ohne={g0} mit={g1}"); continue
        im, P0 = AF.foto_arbeit(c, AF.BREITE); n_ = nb.copy(); n_.apply_translation(rv)
        hn, dn = AF.rendern(c, RayMeshIntersector(n_), n_, P0)[:2]
        def hinter(Fl):   # Fleckpixel (uv-Stichprobe), an denen der LoD2-Nachbar mehr als NACHBAR_BAND_M vor dem Fleckpunkt steht
            n = 0
            for x in Fl:
                if x["art"] not in ("fehlt_kante", "zuviel_kante", "umriss_innen", "fehlt_bogen"): continue
                for (u, v), P in zip(x["uv"], x["P"][:len(x["uv"])]):
                    iu, iv = int(u), int(v)
                    if hn[iv, iu]:
                        zp = float(((np.asarray(P, float) + rv) @ c["R"].T + np.array(c["k"]["t"], float))[2])
                        n += int(dn[iv, iu] < zp - AF.NACHBAR_BAND_M)
            return n
        h0, h1 = hinter(r0[0]), hinter(r1[0])
        weit = cv2.dilate(hn.astype(np.uint8), np.ones((81, 81), np.uint8)).astype(bool)     # 40 px Abstand zum Nachbarn
        def fern(Fl): return sorted((x["art"], x["n_px"]) for x in Fl if not weit[x["box"][1]:x["box"][3] + 1, x["box"][0]:x["box"][2] + 1].any())
        s0, s1 = fern(r0[0]), fern(r1[0]); p0, p1 = sum(n for _, n in s0), sum(n for _, n in s1)
        # nicht bitgleich zu verlangen: die gerichtete Distanztransformation der Fotokanten ist global - eine Modellkante 50 px neben dem Nachbarn fand ihre
        # naechste Fotokante vorher evtl. AUF dem Nachbarn (kein Beleg). Soll: Fleckpixel fern vom Nachbarn +-5 %.
        pruef(abs(p1 - p0) <= 0.05 * max(p0, 1), f"B3 Gegenprobe {nr[:40]}: Flecken > 40 px vom Nachbarn bleiben ({len(s0)} -> {len(s1)} Flecken, "
              f"{p0} -> {p1} px, Soll +-5 %; Nachbarpixel {px1.get(nr)})")
        if nr != FREI:
            pruef(h0 > 0, f"B1 {nr[:40]} ohne Nachbar-Verdecker (Stand vor dem Fix): {h0} Fleckpixel hinter dem LoD2-Nachbarn - ROT reproduziert")
            pruef(h1 == 0, f"B2 {nr[:40]} mit LoD2-Nachbarn: {h1} Fleckpixel hinter dem Nachbarn (Soll 0), Flecken gesamt {len(r0[0])} -> {len(r1[0])}")
    # B4 (Finder-Lauf eckq_finder_1209 nachher: Summe 56,9 -> 62,5, neuer Rang 1 zuviel_umriss S 3,57 aus 13 Video-Frames, die vorher das Kamera-Tor
    # 'Modell auf Himmel' abwies): LoD2 nannte dort ~300 000 px verdeckt, wo das Foto Himmel zeigt -> der Verdecker darf das Kamera-Tor nie umstimmen.
    for nr in HIMMEL_WIDERSPRUCH:
        c = alle.get(nr)
        if c is None: pruef(False, f"B4 NICHT PRUEFBAR: Kamera {nr} fehlt"); continue
        AF.NACHBAR_UNTER_DACH.clear(); r0, g0, _, _ = flecken(c, False); r1, g1, _, px1 = flecken(c, True)
        pruef(nr in AF.NACHBAR_UNTER_DACH and not px1.get(nr), f"B4 {nr}: Kamera unter LoD2-Dach erkannt, keine Verdeckung ({px1.get(nr)} px)")
        pruef((r0 is None) == (r1 is None), f"B4 {nr}: Kamera-Tor ohne/mit LoD2-Verdecker gleich ({'abgewiesen' if r0 is None else 'gemessen'} / "
              f"{'abgewiesen' if r1 is None else 'gemessen'}; {g1 if r1 is None else ''}), verdeckt {px1.get(nr)} px, Himmel-Widerspruch {AF.NACHBAR_HIMMEL_PX.get(nr)} px")


def teil_c():
    N4 = AF.nachbarn_laden({}, None); N4b = AF.nachbarn_laden({"lod2": {"gml": "/gibt/es/nicht.gml", "id": "X"}, "rahmen": {"mitte_utm": [0, 0]}}, None)
    pruef(N4[0] is None and "kein LoD2" in N4[1] and N4b[0] is None and "fehlt" in N4b[1] and AF.nachbarn_laden({}, "aus")[0] is None,
          f"N4 ohne LoD2 / fehlende Datei / aus -> kein Verdecker, Grund sichtbar: {N4[1]!r}; {N4b[1]!r}")
    src = re.sub(r"#.*", "", inspect.getsource(AF.nachbarn_laden).split('"""')[-1] + inspect.getsource(AF.nachbar_maske).split('"""')[-1])
    lit = re.findall(r"schwab|martin|galerie|vorbau|f0\d|nord|sued|ost\b|west|commons|\b\d+\.\d+\b", src, re.I)
    pruef(not lit, f"N5 Quelltext nachbarn_laden/nachbar_maske ohne Objekt-/Seiten-/Zahl-Literale: {lit}")


def main():
    teil_c(); teil_a(); teil_b()
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
