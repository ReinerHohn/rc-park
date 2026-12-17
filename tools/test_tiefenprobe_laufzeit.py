#!/usr/bin/env python3
"""test_tiefenprobe_laufzeit.py - LAUFZEIT der Tiefenprobe ohne Ergebnisaenderung (16.12.2026, Plan P-O, Profil kurz_20261216_161602). Ohne GPU.
  L1 RAY-CACHE   kanten_tiefenprobe_nah.sichtbar: EIN RayMeshIntersector je Mesh ueber viele Kameras (alt: je Aufruf neu, 0,49 s Szene, ~584 je Lauf);
                 Ergebnis gleich dem Neubau; anderes Mesh -> neuer Intersector; Schalter RCPARK_TIEFENPROBE_RAY_CACHE=0 = alter Weg (Neubau je Aufruf).
  L2 VORRAT      nahkameras(vorrat=...) liest keine K-Dateien und waehlt dieselben Kameras wie ohne vorrat (gleiche Fotowahl-Eingaben, gleiche Reihenfolge).
  L3 NACHPROBE   tiefenprobe_flecken nachprobe mit 3 Kantenflecken: fotowahl.kameras_kdateien EINMAL (alt: 1 + je Fleck); Schalter RCPARK_TIEFENPROBE_VORRAT=0
                 = alter Weg (1 + je Fleck); Liste/nachprobe.json beider Wege bitgleich (ohne Datum).
Rot mit altem Stand (tools vor P-O): L1 baut je Aufruf neu, L2 kennt kein vorrat=, L3 liest je Fleck neu.
Gepaarte Nullprobe am echten Lauf (Kopie 161602, alle 41 Flecken, alt vs neu): siehe tools/index Laufzeit-Eintrag / Bericht P-O.
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_tiefenprobe_laufzeit.py  (rc 0 gruen, 1 rot)"""
import os, sys, json, tempfile
os.environ["RCPARK_TIEFENPROBE_GPU"] = "cpu"
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np, trimesh
import kanten_tiefenprobe_nah as KT, tiefenprobe_flecken as TF, fotowahl as FW

FEHLER = []
def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)


def l1_ray_cache():
    import trimesh.ray.ray_pyembree as RPE
    echt = RPE.RayMeshIntersector; zahl = [0]
    class Zaehl(echt):
        def __init__(s, *a, **k): zahl[0] += 1; super().__init__(*a, **k)
    RPE.RayMeshIntersector = Zaehl
    try:
        m = trimesh.creation.box(extents=(2, 2, 2)); m2 = trimesh.creation.box(extents=(1, 1, 1))
        P = np.array([[1.0, 0, 0], [-1.0, 0, 0], [0, 1.0, 0], [0, 0, -1.0]])
        Cs = [np.array([5.0, 0, 0]), np.array([0, 5.0, 0]), np.array([-5.0, 0.3, 0]), np.array([0, 0, -6.0])]
        os.environ.pop("RCPARK_TIEFENPROBE_RAY_CACHE", None); zahl[0] = 0
        neu = [KT.sichtbar(m, C, P) for C in Cs]; n_neu = zahl[0]
        os.environ["RCPARK_TIEFENPROBE_RAY_CACHE"] = "0"; zahl[0] = 0
        alt = [KT.sichtbar(m, C, P) for C in Cs]; n_alt = zahl[0]
        os.environ.pop("RCPARK_TIEFENPROBE_RAY_CACHE", None)
        pruef(n_neu == 1, f"L1 RAY-CACHE: {len(Cs)} Kameras auf einem Mesh -> {n_neu} Intersector-Aufbau(ten) (Soll 1; alt je Aufruf)")
        pruef(n_alt == len(Cs), f"L1 SCHALTER: RCPARK_TIEFENPROBE_RAY_CACHE=0 -> {n_alt} Aufbauten (Soll {len(Cs)} = alter Weg)")
        pruef(all(np.array_equal(a, b) for a, b in zip(neu, alt)), "L1 GLEICH: Sicht je Kamera mit Cache == Neubau je Aufruf")
        zahl[0] = 0; KT.sichtbar(m2, Cs[0], P * 0.5); s2 = KT.sichtbar(m2, Cs[1], P * 0.5)
        pruef(zahl[0] == 1 and s2.dtype == bool, f"L1 ANDERES MESH: neuer Intersector ({zahl[0]} Aufbau, Soll 1)")
    finally:
        RPE.RayMeshIntersector = echt; os.environ.pop("RCPARK_TIEFENPROBE_RAY_CACHE", None)


class _Kam:
    def __init__(s, n, x): s.name, s.guete, s.C = n, "gut", np.array([x, -10.0, 2.0])


def _vorrat():
    kams = {f"k{i}": _Kam(f"k{i}", float(i)) for i in range(6)}
    return kams, (lambda n: np.zeros((4, 4), np.uint8)), (lambda n: None)


def l2_vorrat():
    import inspect
    if "vorrat" not in inspect.signature(KT.nahkameras).parameters:
        pruef(False, "L2 VORRAT: nahkameras kennt kein vorrat= (alter Stand)"); return
    gelesen = [0]; e_kd, e_fw = FW.kameras_kdateien, FW.fotowahl
    def kd(objp, namen=None):
        gelesen[0] += 1; k, b, m = _vorrat(); return ({n: v for n, v in k.items() if namen is None or n in namen}, b, m)
    def fw(gut, zone, bl, ml, n_max=12, **kw):
        g = sorted(gut)[:3]; return dict(gewaehlt=g, je_foto={n: dict(m_je_px=0.01 * int(n[1:])) for n in g}, ausgeschlossen={}, konstanten={})
    FW.kameras_kdateien, FW.fotowahl = kd, fw
    try:
        k = [0, 1, 0, 1, 0, 1]; N = [0, -1.0, 0]
        a, _, wa = KT.nahkameras("x.json", k, N); n_alt = gelesen[0]
        v = _vorrat(); gelesen[0] = 0
        b, _, wb = KT.nahkameras("x.json", k, N, vorrat=v)
        pruef(gelesen[0] == 0 and n_alt == 1, f"L2 VORRAT: mit vorrat {gelesen[0]} K-Datei-Lesungen (Soll 0), ohne {n_alt} (Soll 1)")
        pruef(list(a) == list(b) and wa["gewaehlt"] == wb["gewaehlt"], f"L2 GLEICH: Wahl mit/ohne vorrat {list(b)} == {list(a)}")
        c, _, _ = KT.nahkameras("x.json", k, N, namen={"k1", "k4"}, vorrat=v)
        pruef(set(c) <= {"k1", "k4"}, f"L2 NAMEN: Filter namen gilt auch mit vorrat ({sorted(c)})")
    finally:
        FW.kameras_kdateien, FW.fotowahl = e_kd, e_fw


def l3_nachprobe():
    gelesen = [0]; e_kd, e_kp = FW.kameras_kdateien, TF.kasten_proben
    def kd(objp, namen=None): gelesen[0] += 1; return _vorrat()
    def kp(objp, mesh, kasten, speicher, dev, schwelle_m=None, normale=None, n_max=12, vorrat=None):
        kams, bl, w = KT.nahkameras(objp, kasten, [1.0, 0, 0], None, n_max, **({"vorrat": vorrat} if vorrat is not None else {}))
        ab = [dict(urteil="passt", betrag_m=0.05, versatz_tiefe_m=0.01 * j, versatz_quer_m=0.02, tiefe_bestimmt=True, tiefe_m=0.0, mitte=[0, 0, j]) for j in range(4)]
        return dict(status="ok", abschnitte=ab, kameras=list(kams), normale=[1.0, 0, 0])
    e_fw = FW.fotowahl
    FW.fotowahl = lambda gut, zone, bl, ml, n_max=12, **kw: dict(gewaehlt=sorted(gut)[:3], je_foto={n: dict(m_je_px=0.01) for n in sorted(gut)[:3]}, ausgeschlossen={}, konstanten={})
    FW.kameras_kdateien, TF.kasten_proben = kd, kp
    import pfade; d = pfade.temp_ordner("tp_laufzeit_"); os.environ["RCPARK_EINGABE_ZAEHLUNG"] = os.path.join(d, "ez.json")
    try:
        m = trimesh.creation.box(extents=(4, 4, 4)); stl = os.path.join(d, "m.stl"); m.apply_scale(1000.0 / 87); m.export(stl)
        obj = os.path.join(d, "objekt.json"); json.dump(dict(stl_massstab=87), open(obj, "w"))
        bef = [dict(art=a, kasten=[[1.9, -0.5, z], [2.1, 0.5, z + 0.5]], mitte=[2.0, 0, z], schwere=1.0, fotos=[]) for a, z in
               (("zuviel_kante", 0.0), ("versetzt", 1.0), ("umriss_innen", -1.0))] + [dict(art="fehlt_kante", kasten=[[0, 0, 0], [1, 1, 1]])]
        L = os.path.join(d, "liste.json"); json.dump(dict(befunde=bef, finder_version="t"), open(L, "w"))
        rb = os.path.join(d, "rb.json"); json.dump(dict(band=dict(abschnitt_m=0.3, kasten_versatz_m=0.128)), open(rb, "w"))
        erg = {}
        for wert in ("1", "0"):
            os.environ["RCPARK_TIEFENPROBE_VORRAT"] = wert; gelesen[0] = 0; aus = os.path.join(d, "aus" + wert)
            rc = TF.main(["nachprobe", obj, "--liste", L, "--stl", stl, "--aus", aus, "--rauschen", rb, "--bilder", "0"])
            J = json.load(open(os.path.join(aus, "abweichungen_liste_tiefenprobe.json"))); J["tiefenprobe_nachprobe"].pop("datum", None)
            erg[wert] = (rc, gelesen[0], json.dumps(J, sort_keys=True), open(os.path.join(aus, "nachprobe.json")).read())
        pruef(erg["1"][1] == 1, f"L3 NACHPROBE: 3 Kantenflecken -> kameras_kdateien {erg['1'][1]} x (Soll 1; alt 1 + je Fleck)")
        pruef(erg["0"][1] == 4, f"L3 SCHALTER: RCPARK_TIEFENPROBE_VORRAT=0 -> {erg['0'][1]} x (Soll 4 = alter Weg)")
        pruef(erg["1"][0] == erg["0"][0] == 0 and erg["1"][2:] == erg["0"][2:], "L3 GLEICH: Liste + nachprobe.json beider Wege bitgleich (ohne Datum)")
    finally:
        FW.kameras_kdateien, TF.kasten_proben, FW.fotowahl = e_kd, e_kp, e_fw
        for k in ("RCPARK_TIEFENPROBE_VORRAT", "RCPARK_EINGABE_ZAEHLUNG"): os.environ.pop(k, None)


if __name__ == "__main__":
    for f in (l1_ray_cache, l2_vorrat, l3_nachprobe):
        try: f()
        except Exception as e: pruef(False, f"{f.__name__} Absturz {type(e).__name__}: {e}")
    print(f"TEST tiefenprobe_laufzeit: {'GRUEN' if not FEHLER else 'ROT'} ({len(FEHLER)} Fehler)")
    sys.exit(1 if FEHLER else 0)
