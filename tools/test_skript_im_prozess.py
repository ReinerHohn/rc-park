#!/usr/bin/env python3
"""test_skript_im_prozess.py - Kanten-Sweep IM PROZESS statt Unterprozess (10.12.2026, Planschritt M2 Laufzeit: bauplan_ebenen 141 s, 14 Sweep-Unterprozesse).
Szene (Testgeometrie, keine Objektwerte): Ebene y = -1, Zone u -3..3, z 4..8, unregelmaessiges Kantenmuster, 10 Frontkameras (wie test_zonen_kameras).
Pruefungen:
 1. tools/skript_im_prozess.py existiert, ebenen_bauplan.sweep_starten nutzt es (alt: Unterprozess je Sweep -> ROT).
 2. BITGLEICH: Sweep im Prozess == Unterprozess (P, s, ref, fotos) fuer ZWEI verschiedene Aufrufe (maxpx, Kamerasatz, --nb_geo), dazu derselbe Aufruf
    ein drittes Mal im Prozess nach einem anderen (kein Zustand zwischen Laeufen); Laufzeit-Variante ueber ebenen_bauplan.sweep_starten (breite 1).
 3. Fehlerpfad sichtbar: fehlende Kameradatei -> rc != 0, Traceback in stderr, sys.argv/sys.path unveraendert.
 4. Gegenprobe/Abschalter: breite 2 (Faeden) und RCPARK_SKRIPT_IM_PROZESS=0 -> Unterprozess (args beginnen mit dem Interpreter), Ergebnis gleich.
 5. Laufzeit: 3 Sweeps im Prozess schneller als 3 Unterprozesse (Start/Import/CUDA einmal statt je Sweep), Zahlen im Ausdruck.
Geraet: testgeraet.geraet() (GPU wenn >= 1200 MiB frei, sonst CPU mit 2 Faeden). Exit 0 = bestanden, 1 = Fehler."""
import os, sys, json, time, subprocess
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner; import testgeraet as TG
os.environ.update({k: v for k, v in TG.env_cpu().items() if k.endswith("_NUM_THREADS")})
import numpy as np, cv2, trimesh
fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)


def kam(C, ziel, f=1500.0, W=1500, H_=2000):
    C = np.array(C, float); z = np.array(ziel, float) - C; z /= np.linalg.norm(z); up = np.array([0, 0, 1.0])
    x = np.cross(z, up); x /= np.linalg.norm(x); y = np.cross(z, x); R = np.stack([x, y, z])
    return dict(Rn=R.tolist(), tn=(-R @ C).tolist(), C=C.tolist(), f=f, cx=W / 2, cy=H_ / 2, W=W, H=H_, modell="SIMPLE_RADIAL", params=[f, W / 2, H_ / 2, 0.0])


def karte(k):
    im = np.zeros((k["H"], k["W"]), np.uint8); R = np.array(k["Rn"]); t = np.array(k["tn"])
    L = [((-3, -1, z), (3, -1, z)) for z in (4.2, 5.0, 6.1, 7.3)] + [((u, -1, 4), (u, -1, 8)) for u in (-2.6, -1.1, 0.4, 1.7, 2.8)]
    for a_, b_ in L:
        a_, b_ = np.array(a_, float), np.array(b_, float); P = a_[None] + np.linspace(0, 1, 300)[:, None] * (b_ - a_)[None]; X = P @ R.T + t
        uv = np.c_[k["f"] * X[:, 0] / X[:, 2] + k["cx"], k["f"] * X[:, 1] / X[:, 2] + k["cy"]]
        cv2.polylines(im, [np.round(uv).astype(np.int32)], False, 255, 2)
    return im


K = {f"front_{i:02d}.jpg": kam([x, -14 - (i % 3) * 2, 1.5 + (i % 2)], [0, -1, 6]) for i, x in enumerate(np.linspace(-7, 7, 10))}
TMP = temp_ordner("test_skript_im_prozess_"); SD = os.path.join(TMP, "stabil"); os.makedirs(SD)
for f, k in K.items(): cv2.imwrite(os.path.join(SD, os.path.splitext(f)[0] + ".png"), karte(k))
V = np.array([[-3.2, -1, 3.8], [3.2, -1, 3.8], [3.2, -1, 8.2], [-3.2, -1, 8.2]]); stl = os.path.join(TMP, "ebene.stl"); trimesh.Trimesh(V, [[0, 1, 2], [0, 2, 3]]).export(stl)
box = ",".join(f"{x:.2f}" for x in np.r_[V.min(0) - 1.5, V.max(0) + 1.5]); G = TG.geraet(); print(f"Geraet {G}", flush=True)


def args(name, namen, maxpx, geo):
    kj = os.path.join(TMP, f"kam_{name}.json"); json.dump({f: K[f] for f in namen}, open(kj, "w"))
    return [kj, SD, os.path.join(TMP, f"{name}.npz"), "--flaeche", stl, "--flaeche_skala", "1.0", "--box3", box, "--band", "0.5", "--ziel_auto", "--nbdist", "80",
            "--refs", str(len(namen)), "--nb_rel", "1.3", "--nb", "12", "--maxpx", str(maxpx), "--geraet", G] + (["--nb_seite", "0.26", "--nb_geo", "15"] if geo else [])


def npz(p): Z = np.load(p); return {k: Z[k] for k in Z.files}


def gleich(A, B): return set(A) == set(B) and all(A[k].dtype == B[k].dtype and np.array_equal(A[k], B[k]) for k in A)


SWEEP = os.path.join(H, "kanten_tiefe_sweep_flaeche.py")
# 1. Werkzeug vorhanden, ebenen_bauplan nutzt es
try:
    import skript_im_prozess as SIP, ebenen_bauplan as EB
    ok1 = hasattr(EB, "sweep_starten") and "skript_im_prozess" in open(os.path.join(H, "ebenen_bauplan.py")).read()
except ImportError as x: SIP = None; ok1 = False; print(f"  ({x})")
pruef(ok1, "1. tools/skript_im_prozess.py vorhanden und ebenen_bauplan.sweep_starten startet den Sweep darueber")
if not ok1: print(f"ERGEBNIS: {len(fehler)} FEHLER"); sys.exit(1)

# 2. bitgleich, zwei Aufrufe + Wiederholung nach anderem Aufruf
A1 = args("a", list(K), 3000, True); A2 = args("b", list(K)[1:9], 1500, False)
ref = {}
for nm, A in (("a", A1), ("b", A2)):
    r = subprocess.run([sys.executable, "-I", SWEEP] + A, capture_output=True, text=True); pruef(r.returncode == 0, f"2. Unterprozess {nm} rc 0 ({r.stderr.strip()[-200:]})")
    ref[nm] = npz(A[2]); os.remove(A[2])
na = len(ref["a"]["P"]); pruef(na > 500, f"2. Szene liefert Kantenpunkte ({na})")
r = EB.sweep_starten(A1, 1); a1 = npz(A1[2]); pruef(r.returncode == 0 and r.args[0] == sys.executable and "Ref " in r.stdout, f"2. im Prozess a rc {r.returncode}, stdout gefangen ({r.stdout.strip()[-80:]!r})")
pruef(gleich(a1, ref["a"]), f"2. im Prozess a BITGLEICH zum Unterprozess ({len(a1['P'])} / {na} Punkte)")
r = EB.sweep_starten(A2, 1); pruef(r.returncode == 0 and gleich(npz(A2[2]), ref["b"]), "2. im Prozess b (anderer Kamerasatz, maxpx, ohne nb_geo) BITGLEICH")
os.remove(A1[2]); r = EB.sweep_starten(A1, 1); pruef(gleich(npz(A1[2]), ref["a"]), "2. a nochmal nach b im selben Prozess BITGLEICH (kein Zustand zwischen Laeufen)")

# 3. Fehlerpfad
argv0, pfad0 = sys.argv[:], sys.path[:]
r = SIP.lauf(SWEEP, [os.path.join(TMP, "fehlt.json"), SD, os.path.join(TMP, "x.npz")], im_prozess=True)
pruef(r.returncode != 0 and "Traceback" in r.stderr and "fehlt.json" in r.stderr, f"3. Fehler sichtbar: rc {r.returncode}, stderr '{(r.stderr.strip().splitlines() or ['?'])[-1][:100]}'")
pruef(sys.argv == argv0 and sys.path == pfad0, "3. sys.argv/sys.path nach dem Fehler unveraendert")

# 4. Gegenprobe Faeden + Abschalter = Unterprozess
os.remove(A2[2]); r = EB.sweep_starten(A2, 2); pruef(r.args[:2] == [sys.executable, "-I"] and r.returncode == 0 and gleich(npz(A2[2]), ref["b"]), "4. breite 2 (Faeden) -> Unterprozess, Ergebnis gleich")
os.environ["RCPARK_SKRIPT_IM_PROZESS"] = "0"; os.remove(A2[2]); r = EB.sweep_starten(A2, 1)
pruef(r.args[:2] == [sys.executable, "-I"] and gleich(npz(A2[2]), ref["b"]), "4. RCPARK_SKRIPT_IM_PROZESS=0 -> Unterprozess (alter Weg), Ergebnis gleich"); del os.environ["RCPARK_SKRIPT_IM_PROZESS"]

# 5. Laufzeit: 3 Sweeps
t0 = time.time()
for _ in range(3): subprocess.run([sys.executable, "-I", SWEEP] + A2, capture_output=True, text=True)
t_alt = time.time() - t0; t0 = time.time()
for _ in range(3): EB.sweep_starten(A2, 1)
t_neu = time.time() - t0
pruef(t_neu < t_alt, f"5. Laufzeit 3 Sweeps: Unterprozess {t_alt:.1f} s, im Prozess {t_neu:.1f} s ({(t_alt - t_neu) / 3:.2f} s je Sweep gespart)")
print(f"ERGEBNIS: {len(fehler)} FEHLER" if fehler else "ERGEBNIS: alles bestanden"); sys.exit(1 if fehler else 0)
