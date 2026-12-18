#!/usr/bin/env python3
"""test_bestenliste_render_schluessel.py - Bestenliste-Tor: Finder-Masken je Kamera nach RENDER-INHALT wiederverwenden (17.12.2026, Plan B4,
Kurzkette kurz_20261217_102929: bestenliste_pruefung 659 s, davon Masken rechnen 271 s fuer 295 Renders des neuen STL + 237 des Vorlaufs, obwohl eine
Kurzkette meist nur wenige Bauteile aendert). Klasse: Cache-Schluessel = sha des GANZEN STL -> eine Aenderung irgendwo rendert JEDE Kamera neu.
Fix (RCPARK_BESTENLISTE_RENDER=1): Schluessel je Kamera = sha der Render-Felder (Treffer, Tiefe, Normale, Kosinus), die foto_messen als EINZIGE
Modell-Eingabe liest; foto_messen bekommt genau diesen Render (Vorgabe je Faden) -> Ergebnis ist per Konstruktion dasselbe.
Ohne GPU, mit Embree (venv-seg), foto_messen durch eine Attrappe ersetzt, die AF.rendern ruft wie das Original:
  1. Nullpaar: dasselbe STL zweimal (zweiter Cache-Ordner per anderem Namen) -> zweites Mal 0 Finder-Aufrufe, Masken bitgleich.
  2. Aenderung AUSSERHALB des Blickfelds (zweiter Kasten hinter der Kamera) -> Render gleich -> Treffer, Masken bitgleich zur Vollmessung.
  3. Aenderung IM Bild (Kasten verschoben) -> Render anders -> neu gemessen, Masken = Vollmessung (ohne Schalter).
  4. Anderes Lineal (kam) -> eigener Eintrag (kein Treffer ueber Lineal-Grenzen).
  5. Vorgabe nicht verbraucht (Attrappe rendert nicht) -> KEIN Eintrag im Render-Index (kein unbelegter Treffer).
rc 0 = gruen, 1 = FEHLER."""
import os, sys, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ["RCPARK_FINDER_FOTO_CACHE"] = "0"
import cv2, trimesh
import aenderung_foto_tor as AT
import bestenliste_tor as BT

fehler = []
def pruef(bed, text):
    if not bed: fehler.append(text); print("FEHLER:", text)

AUFRUFE = [0]
def attrappe(cam, ray, mesh, hdirs, seg_dir, segnamen, breite, kam_px_fest=AT.AF.KAM_EIGEN):
    """Wie _finder_masken: Foto lesen, AF.rendern (globaler Name wie in foto_messen), Masken aus dem Render (+ Lineal)."""
    AUFRUFE[0] += 1
    im, P0 = AT.AF.foto_arbeit(cam, breite)
    hit, dep, nrm, cosv, R, t, C = AT.AF.rendern(cam, ray, mesh, P0)
    kp = 2.0 if kam_px_fest is AT.AF.KAM_EIGEN else kam_px_fest
    bad = (cosv > 0.5) & hit; me = np.zeros_like(hit); me[:, 1:] = hit[:, 1:] ^ hit[:, :-1]
    return dict(hit=hit, dep=np.where(hit, dep, np.nan), bad=bad, me=me, R=R, t=t, kam_px=kp, kam_px_eigen=2.0,
                P0=dict(W=P0["W"], H=P0["H"], f=P0["f"], cx=P0["cx"], cy=P0["cy"])), None

def stl_schreiben(p, kaesten):
    trimesh.util.concatenate([trimesh.creation.box(extents=e, transform=trimesh.transformations.translation_matrix(z)) for z, e in kaesten]).export(p)

with tempfile.TemporaryDirectory() as td:
    foto = os.path.join(td, "f.jpg"); cv2.imwrite(foto, np.full((120, 160, 3), 128, np.uint8))
    # Kamera bei z=+20 (Modellmeter) schaut nach -z (R: Bild-z = -Welt-z), Massstab 1:87 -> STL in mm (stl_massstab 87)
    cam = dict(nr="0001_a", foto=foto, R=np.diag([1.0, -1.0, -1.0]), k=dict(t=[0.0, 0.0, 20.0], f_px=150, cx=80, cy=60, k1=0, bild=[160, 120]))
    obj = {"stl_massstab": 87, "zentrierung": "keine"}
    s = 1000 / 87.0
    kasten = ((0, 0, 0), (6 * s, 6 * s, 6 * s)); hinten = ((0, 0, 40 * s), (2 * s, 2 * s, 2 * s)); verschoben = ((1.0 * s, 0, 0), (6 * s, 6 * s, 6 * s))
    A = os.path.join(td, "a.stl"); A2 = os.path.join(td, "a2.stl"); B = os.path.join(td, "b.stl"); C_ = os.path.join(td, "c.stl")
    stl_schreiben(A, [kasten]); stl_schreiben(A2, [kasten, ((0, 0, -9 * s), (0.001 * s, 0.001 * s, 0.001 * s))])  # A2: anderes STL, winziges Teil weit hinten
    stl_schreiben(B, [kasten, hinten]); stl_schreiben(C_, [verschoben])
    U = dict(seg_dir=None, wolke=None, hdirs=[], segnamen={}, rv=np.zeros(3))
    alt = AT._finder_masken; AT._finder_masken = attrappe
    try:
        def masken(stl, cache, an, kam=BT.Masken.EIGEN, name="x"):
            BT.RENDER_AN = an
            M = BT.Masken(stl, obj, U, 160, cache=cache, objname=name); AUFRUFE[0] = 0
            m, g = M.holen(cam, kam); return M, m, AUFRUFE[0]
        def gleich(a, b): return all(np.array_equal(a[k], b[k], equal_nan=True) for k in ("hit", "dep", "bad", "me"))
        voll = {n: masken(p, None, False)[1] for n, p in (("A", A), ("A2", A2), ("B", B), ("C", C_))}
        pruef(voll["A"]["hit"].sum() > 100, f"Testaufbau: Kasten nicht im Bild ({voll['A']['hit'].sum()} px)")
        pruef(gleich(voll["A"], voll["B"]), "Testaufbau: Kasten hinter der Kamera aendert den Render")
        pruef(not gleich(voll["A"], voll["C"]), "Testaufbau: verschobener Kasten aendert den Render nicht")
        cache = os.path.join(td, "cache")
        M1, m1, n1 = masken(A, cache, True)
        pruef(n1 == 1 and gleich(m1, voll["A"]), f"erste Messung: {n1} Finder-Aufrufe, Masken gleich {gleich(m1, voll['A'])}")
        # 1 Nullpaar (gleicher Render, anderer STL-Ordner)
        M2, m2, n2 = masken(A2, cache, True)
        pruef(n2 == 0, f"Nullpaar/gleicher Render: {n2} Finder-Aufrufe statt 0 (Render-Schluessel greift nicht)")
        pruef(m2 is not None and gleich(m2, voll["A2"]), "Nullpaar: Masken aus dem Render-Index != Vollmessung")
        pruef(getattr(M2, "render_treffer", 0) == 1, f"Render-Treffer nicht gezaehlt: {getattr(M2, 'render_treffer', None)}")
        pruef(M2.vorhanden(cam), "Treffer nicht im STL-Ordner abgelegt (bild_fuer laedt nach dem Block neu -> wuerde neu rechnen)")
        # 2 Aenderung ausserhalb des Blickfelds
        _, m3, n3 = masken(B, cache, True)
        pruef(n3 == 0 and m3 is not None and gleich(m3, voll["B"]), f"Aenderung ausserhalb: {n3} Aufrufe, gleich Vollmessung {m3 is not None and gleich(m3, voll['B'])}")
        # 3 Aenderung im Bild
        _, m4, n4 = masken(C_, cache, True)
        pruef(n4 == 1 and gleich(m4, voll["C"]), f"Aenderung im Bild: {n4} Aufrufe (soll 1), gleich Vollmessung {gleich(m4, voll['C'])}")
        # 4 anderes Lineal
        _, m5, n5 = masken(A2, cache, True, kam=3.5, name="y")
        pruef(n5 == 1, f"anderes Lineal kam 3.5: {n5} Aufrufe (soll 1 - eigener Eintrag)")
        # 5 Vorgabe nicht verbraucht -> kein Index-Eintrag
        def ohne_render(cam, ray, mesh, *a, **k):
            AUFRUFE[0] += 1; return None, "Foto nicht lesbar (Attrappe)"
        AT._finder_masken = ohne_render
        c2 = os.path.join(td, "cache2"); masken(A, c2, True)
        AT._finder_masken = attrappe
        _, _, n6 = masken(A2, c2, True)
        pruef(n6 == 1, f"unverbrauchte Vorgabe: Ergebnis ohne Render landete im Render-Index ({n6} Aufrufe statt 1)")
    finally:
        AT._finder_masken = alt

print("GRUEN test_bestenliste_render_schluessel" if not fehler else f"ROT test_bestenliste_render_schluessel: {len(fehler)} Fehler")
sys.exit(1 if fehler else 0)
