#!/usr/bin/env python3
"""test_rest_gepaart.py - Pruefungen zu tools/rest_gepaart.py (18.12.2026): Nullpaar = 0, Dosis mit Vorzeichen, kamera_tor ausgeschlossen,
fehlender Umriss wird nicht gemischt, Buendelung macht abhaengige Videobilder nicht zu vielen Belegen, gemischtes Messgeraet = kein Urteil."""
import os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rest_gepaart as RG

F = 0


def pr(ok, text):
    global F
    print(("  ok   " if ok else "  FEHL ") + text)
    if not ok: F += 1


def lauf(n=40, version="v1"):
    r = {}
    for i in range(n):
        nr = f"foto__{i:03d}" if i < 30 else f"video_frames_A__vf_{i:03d}"
        r[nr] = dict(rest_m=0.3, chamfer_fehlt_m=0.2 + 0.001 * i, chamfer_zuviel_m=0.05, umriss_xor_m=(None if i % 5 == 0 else 0.6), kamera_tor=None, kam_hash="h%d" % i)
    return dict(finder_version=version, rest_je_foto=r)


A = lauf()
e = RG.vergleichen(A, copy.deepcopy(A))
pr(all(s["mittel"] == 0 and s["hinweis"] == "kein Nachweis" for s in e["teile"].values()), "Nullpaar: alle Teile Mittel 0, kein Nachweis")

B = copy.deepcopy(A)
for i, (nr, x) in enumerate(B["rest_je_foto"].items()):
    if i < 30: x["chamfer_fehlt_m"] += 0.002 + 0.0001 * (i % 3)
e = RG.vergleichen(A, B); s = e["teile"]["chamfer_fehlt_m"]
pr(s["hinweis"] == "schlechter" and s["mittel"] > 0 and s["plus"] == 30, f"Dosis in chamfer_fehlt: schlechter (t {s['t']:.1f}, {s['plus']} Fotos)")
pr(e["teile"]["chamfer_zuviel_m"]["hinweis"] == "kein Nachweis", "unberuehrter Teil bleibt ohne Nachweis")
pr(e["teile"]["umriss_xor_m"]["ohne_wert"] == 8 and e["teile"]["umriss_xor_m"]["n"] == 32, "Fotos ohne Umrisswert werden gezaehlt und nicht gemischt")

C = copy.deepcopy(A); C["rest_je_foto"]["foto__003"]["kamera_tor"] = "Kamera passt nicht"; C["rest_je_foto"]["foto__003"]["chamfer_fehlt_m"] += 5.0
e = RG.vergleichen(A, C)
pr(e["verworfen_kamera_tor"] == 1 and e["teile"]["chamfer_fehlt_m"]["mittel"] == 0, "Foto mit kamera_tor zaehlt nicht mit (Ausreisser 5 m ohne Wirkung)")

D = copy.deepcopy(A)
for nr, x in D["rest_je_foto"].items():
    if "__vf_" in nr: x["chamfer_zuviel_m"] += 0.01
e = RG.vergleichen(A, D); s = e["teile"]["chamfer_zuviel_m"]
pr(s["plus"] == 10 and s["hinweis"] == "kein Nachweis", f"nur ein Videoclip schlechter (10 Bilder, ein Buendel): kein Nachweis (t {s['t']:.1f})")

e = RG.vergleichen(A, lauf(version="v2"))
pr("fehler" in e and "gemischt" in e["fehler"], "verschiedene finder_version: kein Urteil")
E = copy.deepcopy(A); E["rest_je_foto"]["foto__001"]["kam_hash"] = "anders"
pr("fehler" in RG.vergleichen(A, E), "gewechselte Kamera (kam_hash): kein Urteil")
pr(RG.buendel("video_frames_X__vf_012") == RG.buendel("video_frames_X__vf_099") != RG.buendel("video_frames_Y__vf_012"), "Buendel: gleicher Clip gleich, anderer Clip anders")

print(f"{F} Fehler")
sys.exit(1 if F else 0)
