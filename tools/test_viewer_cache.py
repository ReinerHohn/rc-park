#!/usr/bin/env python3
"""test_viewer_cache.py - synthetischer Test (CPU, venv-seg, ~30 s) fuer Netz-Cache + parallele Staende in tools/viewer_v2_bauen.py (01.12.2026).
Anlass (Laufzeitmessung 01.12. 09:13): viewer_staende brauchte fuer 5 Staende > 15 min auf 1 Kern; beim Ergaenzen EINES Stands wurde jeder Stand neu
vereinfacht (Schweben-Guard je Netz 30-70 s) und gepackt. Nutzer: "ich will es jetzt halt schnell haben".

Prueft (3 synthetische Staende: Kugeln/Kasten, --dreiecke klein, --max_mb so knapp, dass die Seite eine zweite Stufe braucht):
  1 Lauf ohne Cache, seriell (RCPARK_VIEWER_PARALLEL=1) = Bezug; Stufe 2 wurde wirklich gerechnet
  2 Lauf mit leerem Cache, parallel -> Seite BITGLEICH zum Bezug, 0 von 3 aus dem Cache
  3 zweiter Lauf mit Cache -> bitgleich, 3 von 3 Staende und Stufe 2 aus dem Cache, keine Zeile 'gerechnet'
  4 ein STL geaendert -> nur dieser Stand neu (2 von 3 aus dem Cache), Seite bitgleich zu einem Lauf ohne Cache mit dem geaenderten STL
  5 Code-Stand aendert sich mit MINMM (Schweben-Schwelle) -> anderer Schluessel; kerne_einstellen: Kette aktiv -> nur E-Kerne 16-27 + nice 19, sonst unveraendert
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_viewer_cache.py      Exit 0 = bestanden.
Verwandt: tools/test_viewer_anzeige.py (Seiteninhalt), tools/test_viewer_staende.py (Standliste).
"""
import json, os, subprocess, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
from pfade import temp_ordner

F = []


def pruef(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: F.append(text)


def stl_schreiben(p, art, h):
    import trimesh
    m = trimesh.creation.icosphere(subdivisions=4, radius=3.0) if art == "kugel" else trimesh.creation.box(extents=[6, 4, h])
    if art == "kugel": m.apply_scale([1, 1, h / 6.0])
    m.apply_translation([0, 0, h / 2]); m.apply_scale(1000 / 87); m.export(p)


def bauen(d, stl, aus, max_mb, cache=None, env=None):
    cmd = [sys.executable, "-I", os.path.join(HIER, "viewer_v2_bauen.py"), os.path.join(d, "modelle", "probe", "objekt.json"), aus, "--dreiecke", "3000",
           "--max_mb", str(max_mb), "--ohne_dom1", "--stand_abnahme", json.dumps(["Vergleich/Ziel", "bester Kettenstand", "nicht abgenommen"])]
    cmd += ["--cache", cache] if cache else ["--ohne_cache"]
    for i, p in enumerate(stl): cmd += ["--stand", f"S{i}|{p}|Probe {i}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=dict(os.environ, **(env or {})))
    return r.returncode, r.stdout + r.stderr, (open(aus, "rb").read() if os.path.exists(aus) else b"")


def main():
    d = temp_ordner("test_viewer_cache_"); ob = os.path.join(d, "modelle", "probe"); os.makedirs(ob)
    json.dump(dict(name="Probe", rahmen=dict(mitte_utm=[413000.0, 5317000.0], xhat_utm=[1.0, 0.0], yhat_utm=[0.0, 1.0], gelaende=280.0), stl_massstab=87, stl="s0.stl"), open(os.path.join(ob, "objekt.json"), "w"))
    stl = [os.path.join(d, f"s{i}.stl") for i in range(3)]
    for p, (art, h) in zip(stl, (("kugel", 10), ("kugel", 12), ("kasten", 11))): stl_schreiben(p, art, h)
    # Eichung: Seitengroesse mit vollem Budget, dann max_mb knapp darunter -> zweite Stufe (kleineres Budget) noetig
    rc, log, h0 = bauen(d, stl, os.path.join(d, "eich.html"), 50, env=dict(RCPARK_VIEWER_PARALLEL="1"))
    if rc != 0: print(log[-1500:]); pruef(False, f"Eichlauf rc {rc}"); print(f"ROT: {len(F)} Fehler"); return 1
    mb = round(len(h0) / 1e6 * 0.985, 4)
    # 1 Bezug: ohne Cache, seriell
    rc, logA, hA = bauen(d, stl, os.path.join(d, "a.html"), mb, env=dict(RCPARK_VIEWER_PARALLEL="1"))
    pruef(rc == 0 and hA, f"Bezug ohne Cache, seriell: rc {rc}"); pruef("Stufe " in logA and "gerechnet" in logA and "Seite bauen: Wolke 900000, Dreiecke je Stand <= 3000" in logA and logA.count("Seite bauen") >= 2,
                                                                       "Bezug braucht eine zweite Stufe (Seite zu gross)")
    cache = os.path.join(d, "cache")
    # 2 leerer Cache, parallel
    rc, logB, hB = bauen(d, stl, os.path.join(d, "b.html"), mb, cache, env=dict(RCPARK_VIEWER_PARALLEL="3"))
    pruef(rc == 0 and hB == hA, f"leerer Cache + parallel: Seite bitgleich zum Bezug ({len(hB)} / {len(hA)} Byte)")
    pruef("aus Cache 0 von 3" in logB and "3 parallel" in logB, "leerer Cache: 0 von 3 Treffer, 3 Kinder parallel")
    # 3 zweiter Lauf: alles aus dem Cache
    rc, logC, hC = bauen(d, stl, os.path.join(d, "c.html"), mb, cache)
    pruef(rc == 0 and hC == hA, "zweiter Lauf mit Cache: Seite bitgleich zum Bezug")
    pruef("aus Cache 3 von 3" in logC and "gerechnet" not in logC, f"zweiter Lauf: 3 von 3 aus dem Cache, nichts gerechnet ({[z for z in logC.splitlines() if 'Cache' in z][-2:]})")
    # 4 ein STL geaendert -> nur dieser Stand neu
    stl_schreiben(stl[1], "kugel", 13)
    rc, logD, hD = bauen(d, stl, os.path.join(d, "d.html"), mb, cache)
    rc2, logE, hE = bauen(d, stl, os.path.join(d, "e.html"), mb, env=dict(RCPARK_VIEWER_PARALLEL="1"))
    pruef(rc == 0 and rc2 == 0 and hD == hE and hD != hA, "geaenderter STL: Seite mit Cache bitgleich zum Lauf ohne Cache, anders als vorher")
    s1 = [z for z in logD.splitlines() if " Stand S1: " in z and "Stufe" not in z]
    pruef("aus Cache 2 von 3" in logD and len(s1) == 1 and "gerechnet" in s1[0] and all("CACHE" in z for z in logD.splitlines() if (" Stand S0: " in z or " Stand S2: " in z) and "Stufe" not in z),
          "geaenderter STL: nur dieser Stand neu gerechnet (2 von 3 aus dem Cache)")
    # 5 Code-Stand / Kerne (in Kindprozessen: aendert nice/Affinitaet)
    k = subprocess.run([sys.executable, "-I", "-c", "import sys,os; sys.path.insert(0, %r); import viewer_v2_bauen as V; a = V.code_stand(); os.environ['MINMM'] = '0.5'; print(a != V.code_stand())" % HIER],
                       capture_output=True, text=True); pruef(k.stdout.strip() == "True", f"Code-Stand haengt an MINMM: {k.stdout.strip()} {k.stderr[-200:]}")
    k = subprocess.run([sys.executable, "-I", "-c", "import sys,os; sys.path.insert(0, %r); import viewer_v2_bauen as V; vor = os.sched_getaffinity(0); "
                        "s, _ = V.kerne_einstellen(False); print(s == vor); s, _ = V.kerne_einstellen(True); print(s <= V.E_KERNE or not (vor & V.E_KERNE), os.nice(0))" % HIER],
                       capture_output=True, text=True); z = k.stdout.split()
    pruef(z[:2] == ["True", "True"] and z[2:] == ["19"], f"kerne_einstellen: ohne Kette alle Kerne, mit Kette E-Kerne + nice 19: {z} {k.stderr[-200:]}")
    if F: print(f"ROT: {len(F)} Fehler"); return 1
    print("OK test_viewer_cache: Cache-Treffer, Ungueltigkeit bei geaendertem STL, Seite bitgleich (Cache/parallel = ohne Cache/seriell), Kernregel"); return 0


if __name__ == "__main__":
    sys.exit(main())
