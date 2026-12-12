#!/usr/bin/env python3
"""test_sehstrahl_freiraum.py - FREIRAUMPRUEFUNG aus Sehstrahlen (08.12.2026, Zweig freiraum-tor-1208; Werkzeug tools/sehstrahl_freiraum.py).

Synthetisch (Wahrheit bekannt, CPU; GPU-Gleichheit nur wenn CUDA sichtbar): Fotos aus der WAHRHEIT gerendert (test_abweichungsfinder.foto).
Szene: Haus mit Satteldach vor einem Turm mit Fensterkaesten (Hintergrundkanten hinter dem Dach), Kameras aus 3 Blickwinkelgruppen.
  F1 ECHTES Satteldach: Modell = Wahrheit ohne Dach, Koerper = Dach -> NICHT schein (ok); keine Falsch-Ablehnung eines echten Koerpers.
  F2 Schein-Quader in leerer Luft (zwischen Dach und Turm, nicht im Foto) -> schein.
  F3 Schein-FLAECHE aus 1 Ebene (offen, wie der KSR-Koerper N3) -> schein.
  F4 Zeugenfilter VOR dem Tor: dieselben Kameras zusaetzlich 5 px versetzt (Pose-/Rahmenfehler) -> zeugen_filtern entfernt alle versetzten, Urteil F2 bleibt.
  F5 zu wenige Kameras (2) -> 'ungesehen', nie 'ok'.
  F6 Strahl-Dreieck-Schnitt GPU == CPU (nur mit CUDA).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_sehstrahl_freiraum.py
"""
import sys, os, copy
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verbindung_kanten as VK
import test_abweichungsfinder as TA
import sehstrahl_freiraum as SF
from trimesh.ray.ray_pyembree import RayMeshIntersector

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b


def szene():
    """Haus (x -4..4, y -3..3, z 0..6) + Turm dahinter (y 5..9, z 0..20) mit Fensterkaesten auf der Suedseite (Hintergrundkanten)."""
    haus = box(-4, 4, -3, 3, 0, 6); turm = box(-4, 4, 5, 9, 0, 20)
    fenster = [box(x - 0.35, x + 0.35, 4.85, 5.0, z - 0.45, z + 0.45) for x in (-2.8, -1.4, 0.0, 1.4, 2.8) for z in (7.0, 8.6, 10.2, 11.8, 13.4)]
    dach = trimesh.convex.convex_hull(np.array([[x, y, 6.0] for x in (-4.2, 4.2) for y in (-3.3, 3.3)] + [[x, 0.0, 9.0] for x in (-4.2, 4.2)]))
    return haus, turm, fenster, dach


def kameras(n_je=4):
    K = []
    for az in (235.0, 270.0, 305.0):
        for i in range(n_je):
            a = np.radians(az + 4.0 * (i - (n_je - 1) / 2)); h = (3.0, 6.0, 9.0, 12.0)[i % 4]
            K.append(TA.kamera([22 * np.cos(a), 2.0 + 22 * np.sin(a), h], T=(0.0, 3.0, 8.5), f=1800.0, W=1600, H=1200))
    return K


def ansichten(wahr, modell, kasten, K, fotos=None):
    ray = RayMeshIntersector(modell); V = []
    for i, k in enumerate(K):
        im = fotos[i] if fotos is not None else TA.foto(wahr, k)[0]
        a, _ = VK.ansicht(f"k{i}", k, im, ray, modell, kasten)
        if a is not None: V.append(a)
    return V


def main():
    haus, turm, fenster, dach = szene(); umfeld = trimesh.util.concatenate([haus, turm] + fenster)
    wahr = trimesh.util.concatenate([umfeld, dach]); K = kameras(); fotos = [TA.foto(wahr, k)[0] for k in K]
    # F1 echtes Satteldach (Modell ohne Dach, Fotos mit Dach)
    kasten = SF.kiste(dach)
    V = ansichten(wahr, umfeld, kasten, K, fotos); r1 = SF.pruefe_teil(dach, V)
    pruef(r1["ergebnis"] == "ok", f"F1 echtes Satteldach besteht: {SF.kurz(r1)}")
    # F2 Schein-Quader in leerer Luft (nicht im Foto)
    schein = box(-1.2, 1.2, 3.8, 4.6, 9.2, 11.6); kasten = SF.kiste(schein)
    V2 = ansichten(wahr, wahr, kasten, K, fotos); r2 = SF.pruefe_teil(schein, V2)
    pruef(r2["ergebnis"] == "schein", f"F2 Schein-Quader in Luft abgelehnt: {SF.kurz(r2)}")
    # F3 Schein-Flaeche aus EINER Ebene (offen)
    flaeche = trimesh.Trimesh(np.array([[-1.5, 4.2, 9.5], [1.5, 4.2, 9.5], [1.5, 4.0, 12.0], [-1.5, 4.0, 12.0]]), np.array([[0, 1, 2], [0, 2, 3]]))
    kasten = SF.kiste(flaeche); V3 = ansichten(wahr, wahr, kasten, K, fotos); r3 = SF.pruefe_teil(flaeche, V3)
    pruef(r3["ergebnis"] == "schein", f"F3 Schein-Flaeche (1 Ebene) abgelehnt: {SF.kurz(r3)}")
    # F4 Zeugenfilter vor dem Tor: zusaetzlich dieselben Kameras 5 px versetzt
    kasten = SF.kiste(schein); ray = RayMeshIntersector(wahr); Vv = list(V2); n_vers = 0
    for i, k in enumerate(K):
        a, _ = VK.ansicht(f"k{i}", k, fotos[i], ray, wahr, kasten)
        if a is None: continue
        k2 = copy.deepcopy(k); k2["cy"] = float(k2["cy"]) + 5.0 / a["s"]
        b, _ = VK.ansicht(f"v{i}", k2, fotos[i], ray, wahr, kasten)
        if b is not None: Vv.append(b); n_vers += 1
    r4 = SF.pruefe_teil(schein, Vv); aus = r4["zeugenfilter"].get("ausgeschlossen") or []
    pruef(n_vers >= 6 and sum(1 for x in aus if x.startswith("v")) == n_vers and not any(x.startswith("k") for x in aus) and r4["ergebnis"] == "schein",
          f"F4 Zeugenfilter vor dem Tor: {n_vers} versetzte Ansichten, ausgeschlossen {len(aus)} ({aus[:4]}...), Urteil {r4['ergebnis']}")
    # F5 zu wenige Kameras
    r5 = SF.pruefe_teil(schein, V2[:2])
    pruef(r5["ergebnis"] == "ungesehen", f"F5 zwei Kameras -> ungesehen: {SF.kurz(r5)}")
    # F7 UND-Tor (Schnittstelle der Bausteine): echt -> offen, schein -> zu, ungesehen -> zu (nie als ok)
    t1, _ = SF.und_tor(True, dach, V); t2, _ = SF.und_tor(True, schein, V2); t3, b3 = SF.und_tor(True, schein, V2[:2]); t4, _ = SF.und_tor(False, dach, V)
    pruef(t1 and not t2 and not t3 and not t4, f"F7 UND-Tor: echt {t1}, schein {t2}, ungesehen {t3} ({b3.get('ergebnis')}), Rueckprojektion zu {t4}")
    # F6 GPU == CPU
    import torch
    if torch.cuda.is_available():
        rng = np.random.default_rng(3); O = rng.uniform(-5, 5, (5000, 3)); P = rng.uniform(-5, 5, (5000, 3)); T = np.asarray(dach.triangles)
        a_ = SF.strahl_treffer(O, P, T, geraet="cpu"); b_ = SF.strahl_treffer(O, P, T, geraet="cuda")
        gl = np.isfinite(a_) == np.isfinite(b_); d = np.abs(np.nan_to_num(a_ - b_, posinf=0, neginf=0))
        pruef(bool(gl.all() and d.max() < 1e-5), f"F6 GPU == CPU: {int((~gl).sum())} Abweichungen, max {d.max():.2e}")
    else: print("info F6 ohne CUDA uebersprungen")
    print("FEHLER gesamt:", len(F)); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
