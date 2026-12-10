#!/usr/bin/env python3
"""test_lineal_gepaart.py - BEWEIS Planschritt S2 (10.12.2026): GEPAARTE Foto-Tore messen alle verglichenen Staende mit DEMSELBEN Kamerarauschen kam_px.
Anlass (Maschine, Kurzketten 030824 int1210e -> 040357 int1210f): bestenliste_tor rote Kante 718 -> 818/837 m, an der Westecke [-7.6,9.6,31.3] 43 -> 129 m
bei geometrisch gleichem STL (<= 0,03 m). Ursache: abweichungsfinder.foto_messen tol_px = max(TOL_M/mpp, KAM_FAKTOR x kam_px), kam_px = Median ueber den
GANZEN Modellumriss am Himmel des Fotos - die Haubenaenderung verschob es in commons_orig2__054 3,0 -> 2,8 px, zuviel_umriss an der Westecke 250 -> 306 px.
KLASSE: eine Toleranz je Foto aus dem ganzen Modell koppelt entfernte Stellen; gepaarte Tore buchen das als Rueckschritt an unveraenderten Stellen.
Fix: Referenz-Lineal (aenderung_foto_tor.lineal_der_referenz): der gepruefte Stand wird mit dem kam_px der Referenz gemessen (foto_messen kam_px_fest),
Cache-Schluessel je Lineal (bestenliste_tor._kam_kennung). Ungepaart (Finder-Lauf) unveraendert.
Verwandt: tools/aenderung_foto_tor.py, tools/bestenliste_tor.py, tools/erfindung_tor.py, tools/abweichungsfinder.py, Doku/projekt/kanten-messen/foto-tore.md.

Synthetisch (CPU, embreex, ~40 s). Wahrheit = Turm + Haube + Band; Fotos mit Posenfehler (kam_px ~ 3 px, Toleranz von kam_px bestimmt).
  REF = Wahrheit mit Band 0,5 m tiefer (Abweichung am Band), N1 = REF mit Band an der Wahrheit (echte Aenderung am Band),
  N2 = N1 mit hoeherer Haube (Aenderung NUR oben, verschiebt kam_px).
  P1 ROT vorher: ungepaart (eigenes kam_px) unterscheiden sich (REF->N1) und (REF->N2) am BAND (z < 15) in mindestens einem Foto.
  P2 gepaart: (REF->N1) und (REF->N2) am Band je Foto bitgleich (schlechter/besser Laenge je Voxel), lineal_ungepaart nie gesetzt.
  P3 Gegenprobe Empfindlichkeit: gepaart sieht die Haube (REF->N2 oben schlechter > 0) und die Bandaenderung (REF->N1 am Band Aenderung > 0).
  P4 Ungepaart unveraendert: foto_messen ohne Lineal == foto_messen mit dem eigenen kam_px (alle Masken bitgleich); Restkarte (Finder 'rest_rueckschritt')
     haengt nicht von kam_px ab (Beitraege bei anderem Lineal bitgleich).
  P5 Cache: masken_packen/entpacken traegt kam_px; Dateiname je Lineal verschieden; Eintrag ohne Lineal (vor 10.12.) = Cache-Fehlgriff (neu rechnen).
  P6 Quelltext: keine Objekt-/Foto-Literale in den neuen Funktionen.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_lineal_gepaart.py
"""
import sys, os, json, math, re, inspect, shutil
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import aenderung_foto_tor as AT
import bestenliste_tor as BT
import test_abweichungsfinder as TA

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def turm(band_z=10.0, haube_h=4.0):
    T = [trimesh.creation.box(extents=[8, 8, 20.0])]; T[0].apply_translation([0, 0, 10.0])
    b = trimesh.creation.box(extents=[8.8, 8.8, 0.6]); b.apply_translation([0, 0, band_z]); T.append(b)
    k = trimesh.creation.cone(radius=2.5, height=haube_h, sections=24); k.apply_translation([0, 0, 20.0]); T.append(k)
    return trimesh.util.concatenate(T)


def kameras(tmp, wahr, n=8, stoer=0.006):
    """n Fotos rundum aus der Wahrheit, gespeicherte Pose um 'stoer' rad gedreht (Posenfehler -> kam_px > TOL_M/mpp)."""
    fd = os.path.join(tmp, "fotos"); hd = os.path.join(tmp, "himmel"); os.makedirs(fd); os.makedirs(hd); cams = []
    rng = np.random.default_rng(7)
    for i in range(n):
        az = 2 * math.pi * i / n + 0.3; C = [55 * math.cos(az), 55 * math.sin(az), 3.0 + 14 * (i % 2)]
        k = TA.kamera(C, T=(0, 0, 13.0)); im, sky = TA.foto(wahr, k)
        nr = f"k{i}"; p = os.path.join(fd, nr + ".png"); cv2.imwrite(p, im); cv2.imwrite(os.path.join(hd, f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        R = cv2.Rodrigues(np.array(k["rvec"]))[0]; dR = cv2.Rodrigues(rng.normal(0, stoer, 3))[0]; C_ = np.asarray(C, float)
        k2 = dict(k, rvec=cv2.Rodrigues(dR @ R)[0].ravel().tolist()); k2["t"] = (-(dR @ R) @ C_).tolist()
        cams.append(dict(nr=nr, foto=p, k=k2, R=dR @ R))
    return cams, [hd]


EIGEN = getattr(AF, "KAM_EIGEN", "eigen")
VOR_FIX = not hasattr(AT, "lineal_der_referenz")        # Stand vor S2: Test laeuft trotzdem durch und zeigt ROT (kein Absturz)


def lineal(a): return EIGEN if VOR_FIX else AT.lineal_der_referenz(a)


def masken(cam, m, hd, kam=EIGEN):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    if VOR_FIX: return AT._finder_masken(cam, RayMeshIntersector(m), m, hd, None, {}, 800)
    return AT._finder_masken(cam, RayMeshIntersector(m), m, hd, None, {}, 800, kam_px_fest=kam)


def band_vox(r, zmax=15.0):
    return {k: tuple(round(x, 6) for x in v) for k, v in (r.get("voxel") or {}).items() if (k[2] + 0.5) * AT.BUENDEL_M < zmax}


def oben_schlechter(r, zmin=19.5):
    return sum(v[0] for k, v in (r.get("voxel") or {}).items() if (k[2] + 0.5) * AT.BUENDEL_M >= zmin)


def main():
    AF.KANTENTIEFE = False; AF.VERD = None; AF.NACHBAR = None
    tmp = __import__("pfade").temp_ordner(prefix="lineal_test_")
    try:
        wahr = turm(); REF = turm(band_z=9.5); N1 = turm(); N2 = turm(haube_h=6.0)
        cams, hd = kameras(tmp, wahr); rv = np.zeros(3)
        ung_diff = 0; gep_diff = 0; ungepaart_flag = 0; n_ok = 0; oben = 0.0; band_aend = 0.0; kams = []
        for cam in cams:
            a, g = masken(cam, REF, hd)
            if a is None: print(f"  {cam['nr']}: REF {g}"); continue
            u1, _ = masken(cam, N1, hd); u2, _ = masken(cam, N2, hd)
            p1, _ = masken(cam, N1, hd, lineal(a)); p2, _ = masken(cam, N2, hd, lineal(a))
            if None in (u1, u2, p1, p2): print(f"  {cam['nr']}: nicht gemessen"); continue
            n_ok += 1; kams.append((cam["nr"], a.get("kam_px"), u1.get("kam_px"), u2.get("kam_px")))
            ru1, _ = AT.masken_vergleich(cam["nr"], a, u1, rv, False); ru2, _ = AT.masken_vergleich(cam["nr"], a, u2, rv, False)
            rp1, _ = AT.masken_vergleich(cam["nr"], a, p1, rv, False); rp2, _ = AT.masken_vergleich(cam["nr"], a, p2, rv, False)
            ung_diff += int(band_vox(ru1) != band_vox(ru2)); gep_diff += int(band_vox(rp1) != band_vox(rp2))
            ungepaart_flag += int(bool(rp1.get("lineal_ungepaart")) or bool(rp2.get("lineal_ungepaart")))
            oben += oben_schlechter(rp2); band_aend += sum(v[0] + v[1] for v in band_vox(rp1).values())
            if cam is cams[0] and not VOR_FIX:
                # P4 ungepaart unveraendert: Standard == eigenes kam_px ausdruecklich; Restkarte unabhaengig vom Lineal
                from trimesh.ray.ray_pyembree import RayMeshIntersector
                def lauf(kam):
                    AF.RESTKARTE.clear(); AF.REST.clear()
                    r, _ = AF.foto_messen(cam, N2, RayMeshIntersector(N2), hd, None, {}, 800, kam_px_fest=kam)
                    return r, {k: tuple(np.round(v, 9)) for k, v in AF.RESTKARTE.items()}
                r0, rk0 = lauf(AF.KAM_EIGEN); r1, rk1 = lauf(r0[1]["kam_px_eigen"]); r2, rk2 = lauf(3.0 * (r0[1]["kam_px_eigen"] or 1.5) + 2.0)
                gleich = all(np.array_equal(r0[1]["erg"][k], r1[1]["erg"][k]) for k in r0[1]["erg"])
                pruef(gleich and len(r0[0]) == len(r1[0]), f"P4 ungepaart unveraendert: Standard == eigenes kam_px {r0[1]['kam_px_eigen']} (Masken bitgleich, {len(r0[0])} Flecken)")
                pruef(rk0 == rk2 and len(rk0) > 0, f"P4 Restkarte unabhaengig vom Lineal ({len(rk0)} Zellen, kam {r0[1]['kam_px_eigen']} vs {r2[1]['kam_px']})")
                pruef(r2[1]["kam_px"] != r2[1]["kam_px_eigen"] and r2[1]["kam_px_eigen"] == r0[1]["kam_px_eigen"], "P4 info traegt benutztes und eigenes kam_px getrennt")
        print(f"  kam_px je Foto (REF, N1, N2 eigen): {[(n, *(None if x is None else round(x, 2) for x in k)) for n, *k in kams]}")
        pruef(n_ok >= 4, f"Messbasis: {n_ok}/{len(cams)} Fotos gemessen")
        pruef(ung_diff >= 1, f"P1 ROT vorher reproduziert: ungepaart unterscheidet sich das unveraenderte Band in {ung_diff}/{n_ok} Fotos (nur die Haube aendert sich)")
        pruef(gep_diff == 0, f"P2 gepaart: Band je Foto bitgleich in {n_ok - gep_diff}/{n_ok} Fotos")
        pruef(ungepaart_flag == 0, f"P2 lineal_ungepaart nie gesetzt ({ungepaart_flag})")
        pruef(oben > 1.0, f"P3 Gegenprobe: gepaart sieht die Haube weiter als schlechter ({oben:.1f} m)")
        pruef(band_aend > 1.0, f"P3 Gegenprobe: gepaart sieht die Bandaenderung ({band_aend:.1f} m)")
        if VOR_FIX:
            pruef(False, "P4/P5/P6 NICHT PRUEFBAR: Stand vor S2 (aenderung_foto_tor.lineal_der_referenz fehlt)")
            return 1
        # lineal_paar sichtbar: verschiedene Lineale -> gemeldet
        r_, _ = AT.masken_vergleich("x", dict(a, kam_px=2.0), dict(a, kam_px=3.0), rv, False)
        pruef(r_.get("lineal_ungepaart") is True, "P2 verschiedenes kam_px Referenz/neu wird als lineal_ungepaart gemeldet (nie still)")
        # P5 Cache
        z = BT.masken_packen(a); e = BT.masken_entpacken(z)
        pruef(e.get("kam_px") == a["kam_px"] and e.get("kam_px_eigen") == a["kam_px_eigen"], f"P5 Packen traegt kam_px ({e.get('kam_px')})")
        zN = BT.masken_entpacken(BT.masken_packen(dict(a, kam_px=None)))
        pruef(zN.get("kam_px") is None and "kam_px" in zN, "P5 Lineal None (Rueckfall) bleibt None")
        ks = {BT._kam_kennung(AF.KAM_EIGEN), BT._kam_kennung(None), BT._kam_kennung(2.8), BT._kam_kennung(3.0)}
        pruef(len(ks) == 4 and BT._kam_kennung(AF.KAM_EIGEN) == "", f"P5 Dateiname je Lineal verschieden, eigen = alter Name ({sorted(ks)})")
        stl = os.path.join(tmp, "r.stl"); REF.export(stl)
        M = BT.Masken(stl, {}, dict(rv=np.zeros(3), hdirs=hd, seg_dir=None, segnamen={}), 800, cache=os.path.join(tmp, "cache"), objname="x")
        cam = cams[0]; p = M._pfad(cam, AF.KAM_EIGEN); os.makedirs(os.path.dirname(p), exist_ok=True)
        alt = {k: v for k, v in z.items() if k != "kam"}; np.savez(p, **alt)
        pruef(M._laden(p) is None, "P5 Cache-Eintrag ohne Lineal (vor 10.12.) wird neu gerechnet")
        # P6 Quelltext
        src = "".join(inspect.getsource(f) for f in (AT.lineal_der_referenz, AT.lineal_paar, BT._kam_kennung))
        src = "\n".join(l.split("#")[0] for l in re.sub(r'""".*?"""', "", src, flags=re.S).splitlines())
        pruef(not re.search(r"schwabentor|commons|westecke|haube|\b0?54\b", src, re.I), "P6 keine Objekt-/Foto-Literale in den Lineal-Funktionen")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"ERGEBNIS test_lineal_gepaart: {len(F)} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
