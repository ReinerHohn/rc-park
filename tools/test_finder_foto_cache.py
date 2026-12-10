#!/usr/bin/env python3
"""test_finder_foto_cache.py - B6 (10.12.2026, Plan plan_befunde_2026-12-10 B6, teuerste CPU-Stufe bauplan_umgang_eckbeleg 263-357 s bei GPU 4 %):
FOTO-SEITE DES FINDER-LINEALS NUR EINMAL JE FOTO. erfindung_tor misst je Kamera den gebauten Stand UND bis zu 8 Gegenvarianten mit
abweichungsfinder.foto_messen; jede Messung rechnete die reine Foto-Arbeit neu (Profil auf echter Eingabe kurz_20261210_173934, 168 Aufrufe fuer
44 Fotos: LSD 504x = 22 s - dreimal je Aufruf auf DEMSELBEN geglaetteten Grauwertbild, kabel_maske 22 s, foto_arbeit imread/undistort 13 s).
Fix: abweichungsfinder.lsd_segmente / kabel_maske / foto_arbeit merken ihr Ergebnis nach INHALT (Bild-Hash, Datei-Stat, Konstanten), Kopie zurueck.
Schalter RCPARK_FINDER_FOTO_CACHE=0 = alter Weg.
  T1 Schalter/Funktionen vorhanden (alter Stand: fehlen -> ROT, kein Absturz).
  T2 BITGLEICH: foto_messen fuer 4 Fotos x 3 Modelle (Wahrheit, Band versetzt, Haube hoeher) mit Cache == ohne Cache, ALLE Ausgaben
     (Ergebnis-Flecken, Masken je Art, Tiefe, Kanten, Bild-JPEG, Modellbild, kam_px, Restkarte) - Reihenfolge wie erfindung_tor (Kamera aussen).
  T3 Wirkung: LSD-Aufrufe mit Cache = 2 je Foto (Sigma 1,0 + Bogen-Sigma), ohne = 3 je Messung; Treffer gezaehlt (sichtbar).
  T4 Gegenprobe: anderes Foto / anderes Sigma / geaenderte Konstante / geaenderte Datei treffen NICHT; Veraendern der Rueckgabe aendert den Cache nicht.
  T5 Abschalter RCPARK_FINDER_FOTO_CACHE=0 (FOTO_CACHE False): 0 Treffer.
  T6 Quelltext: keine Objekt-/Foto-Literale in den Cache-Funktionen.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_finder_foto_cache.py   rc 0 = bestanden, 1 = Fehler."""
import sys, os, re, inspect, shutil, time, copy
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_lineal_gepaart as TL

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


ZAEHL = {"lsd": 0}
_lsd0 = cv2.createLineSegmentDetector
class _ZLSD:
    def __init__(self, *a): self.d = _lsd0(*a)
    def detect(self, *a, **k): ZAEHL["lsd"] += 1; return self.d.detect(*a, **k)
cv2.createLineSegmentDetector = lambda *a: _ZLSD(*a)


def gleich(a, b, pfad="r"):
    """Tiefer Vergleich (Arrays bitgleich inkl. NaN-Lage und dtype)."""
    if isinstance(a, dict):
        if set(a) != set(b): return f"{pfad}: Schluessel {sorted(set(a) ^ set(b))}"
        for k in a:
            g = gleich(a[k], b[k], f"{pfad}.{k}")
            if g: return g
        return ""
    if isinstance(a, (list, tuple)):
        if len(a) != len(b): return f"{pfad}: Laenge"
        for i, (x, y) in enumerate(zip(a, b)):
            g = gleich(x, y, f"{pfad}[{i}]")
            if g: return g
        return ""
    if isinstance(a, np.ndarray):
        if not isinstance(b, np.ndarray) or a.dtype != b.dtype or a.shape != b.shape: return f"{pfad}: Form/Typ"
        return "" if a.tobytes() == b.tobytes() else f"{pfad}: Werte"
    if isinstance(a, float) and isinstance(b, float) and np.isnan(a) and np.isnan(b): return ""
    return "" if a == b else f"{pfad}: {a!r} != {b!r}"


def messen(cams, modelle, hd, cache):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    AF.FOTO_CACHE = cache
    if hasattr(AF, "foto_cache_leeren"): AF.foto_cache_leeren()
    ZAEHL["lsd"] = 0; out = []
    for cam in cams:                                       # Kamera aussen, Modelle innen (wie erfindung_tor.pruefen)
        for m in modelle:
            AF.RESTKARTE.clear(); AF.REST.clear()
            r, g = AF.foto_messen(cam, m, RayMeshIntersector(m), hd, None, {}, 800)
            rk = (copy.deepcopy(AF.RESTKARTE), copy.deepcopy(AF.REST))
            out.append((r, g, rk))
    return out, ZAEHL["lsd"], dict(getattr(AF, "FOTO_CACHE_ZAEHLER", {}))


def main():
    AF.KANTENTIEFE = False; AF.VERD = None; AF.NACHBAR = None
    print("T1 Schalter/Funktionen")
    neu = all(hasattr(AF, n) for n in ("FOTO_CACHE", "lsd_segmente", "foto_cache_leeren", "FOTO_CACHE_ZAEHLER"))
    pruef(neu, "abweichungsfinder.FOTO_CACHE / lsd_segmente / foto_cache_leeren / FOTO_CACHE_ZAEHLER vorhanden (alter Stand: fehlen)")
    tmp = __import__("pfade").temp_ordner(prefix="finder_foto_cache_")
    try:
        wahr = TL.turm(); modelle = [TL.turm(), TL.turm(band_z=9.5), TL.turm(haube_h=6.0)]
        cams, hd = TL.kameras(tmp, wahr, n=4); cams = cams[:4]
        print("T2 bitgleich mit/ohne Cache (4 Fotos x 3 Modelle)")
        t0 = time.time(); alt, n_alt, _ = messen(cams, modelle, hd, False); ta = time.time() - t0
        t0 = time.time(); ne, n_neu, z = messen(cams, modelle, hd, True); tn = time.time() - t0
        n_gem = sum(1 for r, g, _ in alt if r is not None)
        pruef(n_gem >= 9, f"{n_gem} von {len(alt)} Messungen mit Ergebnis (Szene traegt den Test)")
        abw = [gleich(a, b, f"m{i}") for i, (a, b) in enumerate(zip(alt, ne))]; abw = [x for x in abw if x]
        pruef(not abw, f"alle {len(alt)} Messungen bitgleich (Flecken, Masken, Tiefe, Bild, Modellbild, kam_px, Restkarte)" + (f": {abw[:3]}" if abw else ""))
        print(f"   Zeit ohne Cache {ta:.1f} s, mit {tn:.1f} s")
        print("T2b Finder-Lineal aenderung_foto_tor._finder_masken (ohne Modellbild bei Cache an) == alter Weg")
        import aenderung_foto_tor as AT
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        fm = {}
        for c_ in (False, True):
            AF.FOTO_CACHE = c_; AF.foto_cache_leeren() if neu else None; fm[c_] = []
            for cam in cams:
                for m in modelle:
                    AF.RESTKARTE.clear(); AF.REST.clear(); fm[c_].append((AT._finder_masken(cam, RayMeshIntersector(m), m, hd, None, {}, 800), copy.deepcopy(AF.RESTKARTE)))
        abw = [gleich(a, b, f"fm{i}") for i, (a, b) in enumerate(zip(fm[False], fm[True]))]; abw = [x for x in abw if x]
        pruef(not abw, f"alle {len(fm[True])} Finder-Lineal-Messungen bitgleich" + (f": {abw[:3]}" if abw else ""))
        print("T3 Wirkung")
        pruef(n_alt == 3 * n_gem or n_alt >= 3 * len(cams) * len(modelle) - 3, f"ohne Cache {n_alt} LSD-Laeufe (3 je Messung)")
        pruef(neu and n_neu <= 2 * len(cams), f"mit Cache {n_neu} LSD-Laeufe (<= 2 je Foto = {2 * len(cams)})")
        pruef(neu and z.get("treffer", 0) > 0, f"Treffer gezaehlt: {z}")
        if neu:
            print("T4 Gegenprobe")
            AF.FOTO_CACHE = True; AF.foto_cache_leeren()
            g1 = cv2.cvtColor(cv2.imread(cams[0]["foto"]), cv2.COLOR_BGR2GRAY); g2 = cv2.cvtColor(cv2.imread(cams[1]["foto"]), cv2.COLOR_BGR2GRAY)
            L1 = AF.lsd_segmente(g1, 1.0); L2 = AF.lsd_segmente(g2, 1.0); L3 = AF.lsd_segmente(g1, AF.BOGEN_SIGMA_PX)
            pruef(gleich(L1, cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(cv2.GaussianBlur(g1, (0, 0), 1.0))[0]) == "", "lsd_segmente == LSD direkt")
            pruef(not np.array_equal(L1, L2) and not (L1.shape == L3.shape and np.array_equal(L1, L3)), "anderes Foto / anderes Sigma: eigenes Ergebnis (kein Fehltreffer)")
            L1[:] = -7; pruef(not (AF.lsd_segmente(g1, 1.0) == -7).any(), "Veraendern der Rueckgabe aendert den Cache nicht (Kopie)")
            sky = np.zeros_like(g1, bool); sky[:150] = True
            k1 = AF.kabel_maske(g1, sky); h0 = AF.FOTO_CACHE_ZAEHLER["treffer"]; g0 = AF.FOTO_CACHE_ZAEHLER["gerechnet"]; k1b = AF.kabel_maske(g1, sky)
            pruef(AF.FOTO_CACHE_ZAEHLER["treffer"] == h0 + 1 and AF.FOTO_CACHE_ZAEHLER["gerechnet"] == g0 and np.array_equal(k1, k1b), "kabel_maske: zweiter Aufruf trifft, gleich")
            # Fehltreffer-Probe: ein Kabel-MISS rechnet neu (gerechnet +1; das LSD darin darf treffen)
            alt_k = AF.KABEL_HIMMEL; AF.KABEL_HIMMEL = 0.99; g0 = AF.FOTO_CACHE_ZAEHLER["gerechnet"]; AF.kabel_maske(g1, sky); AF.KABEL_HIMMEL = alt_k
            pruef(AF.FOTO_CACHE_ZAEHLER["gerechnet"] == g0 + 1, "geaenderte Konstante KABEL_HIMMEL: kein Treffer (neu gerechnet)")
            sky2 = sky.copy(); sky2[150:160] = True; g0 = AF.FOTO_CACHE_ZAEHLER["gerechnet"]; AF.kabel_maske(g1, sky2)
            pruef(AF.FOTO_CACHE_ZAEHLER["gerechnet"] == g0 + 1, "andere Himmelsmaske: kein Treffer (neu gerechnet)")
            im1, P1 = AF.foto_arbeit(cams[0], 800); im1[:] = 0; im1b, _ = AF.foto_arbeit(cams[0], 800)
            pruef(im1b.any(), "foto_arbeit: Rueckgabe ist Kopie")
            p = cams[0]["foto"]; b = cv2.imread(p); b[:20] = 255; time.sleep(0.01); cv2.imwrite(p, b); os.utime(p, None)
            im2, _ = AF.foto_arbeit(cams[0], 800)
            pruef(not np.array_equal(im1b, im2), "geaenderte Fotodatei: neu gelesen (Schluessel Datei-Stat)")
            print("T5 Abschalter")
            AF.FOTO_CACHE = False; AF.foto_cache_leeren(); AF.lsd_segmente(g1, 1.0); AF.lsd_segmente(g1, 1.0); AF.kabel_maske(g1, sky); AF.kabel_maske(g1, sky)
            pruef(AF.FOTO_CACHE_ZAEHLER["treffer"] == 0, f"FOTO_CACHE aus: 0 Treffer ({AF.FOTO_CACHE_ZAEHLER})")
            AF.FOTO_CACHE = True
            print("T6 Quelltext")
            src = "".join(inspect.getsource(f) for f in (AF.lsd_segmente, AF.kabel_maske, AF.foto_arbeit, AF._foto_cache))
            src = "\n".join(z.split("#")[0] for z in src.splitlines() if not z.strip().startswith(('"', "'")))
            lit = re.findall(r"schwabentor|martinstor|kaufhaus|IMG_|usb0|f0\d", src, re.I)
            pruef(not lit, f"keine Objekt-/Foto-Literale ({lit})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ERGEBNIS:", "BESTANDEN" if not F else f"{len(F)} FEHLER")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
