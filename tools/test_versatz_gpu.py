#!/usr/bin/env python3
"""test_versatz_gpu.py - GPU-Port foto_diff.versatz_schaetzen + Netz-Ladecache (Befund WER146 / KET148, 09.12.2026): BITGLEICH zur CPU.
  1. np_summe_gpu.mittel_wie_numpy == np.mean (float32, Zeilen n = 1..20000, Groessenordnungen 1..1e4) - jedes Bit.
  2. versatz_schaetzen GPU (RCPARK_VERSATZ_GPU=gpu) == CPU (=cpu), dict gleich, ueber VIELE Varianten: Versatz 0 / klein / gross, wenige und
     > n_max Kantenpixel (Stichprobe), Gleichstand-Muster (Gitterkanten, viele gleiche Kosten), schmales Bild (Rand-Clamp).
  3. Gegenprobe: zu wenige Kanten -> beide None (sichtbar), keine GPU-Rechnung noetig.
  4. Speicher voll (RCPARK_TEST_OOM_AB=7): Block halbiert, laute WARNUNG, Ergebnis gleich.
  5. foto_diff._netz Ladecache: zwei Kamerarahmen, ein trimesh.load; Punkte/Normalen == alter Weg (RCPARK_NETZ_LADECACHE=0); neuer Dateistand -> neu geladen.
  6. Quelltext: _versatz_kosten_stapel/np_summe_gpu ohne Objekt-/Foto-Literale.
Aufruf: tools/py tools/test_versatz_gpu.py   rc 0 = bestanden, 1 = Fehler. Ohne CUDA: 1, 2, 4 als UEBERSPRUNGEN gemeldet (rc 0), 3/5/6 laufen."""
import os, sys, re, io, inspect, tempfile, contextlib
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import numpy as np
os.environ.pop("RCPARK_TEST_OOM_AB", None)
import foto_diff as FD, np_summe_gpu as NS

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)

def cuda():
    try:
        import torch; return torch.cuda.is_available()
    except Exception: return False

def versatz(modus, *a, **kw):
    os.environ["RCPARK_VERSATZ_GPU"] = modus
    try: return FD.versatz_schaetzen(*a, **kw)
    finally: os.environ.pop("RCPARK_VERSATZ_GPU", None)

def fall(saat, H, W, dx, dy, n_kanten, gitter=False):
    rng = np.random.default_rng(saat); fk = np.zeros((H, W), bool)
    if gitter: fk[::17, :] = True; fk[:, ::23] = True                                   # periodisch -> viele gleiche Kosten (Gleichstand)
    else:
        for _ in range(n_kanten):
            y, x = rng.integers(0, H), rng.integers(0, W); L = rng.integers(10, 120)
            if rng.random() < 0.5: fk[y, x:x + L] = True
            else: fk[y:y + L, x] = True
    mk = np.roll(np.roll(fk, dy, 0), dx, 1) & (rng.random((H, W)) > 0.1)              # Modell = Foto verschoben, 10 % Kanten fehlen
    inner = np.ones((H, W), bool); inner[:5] = False
    return mk, fk, inner

GPU = cuda()
if not GPU: print("UEBERSPRUNGEN (keine CUDA-Karte): Teile 1, 2, 4 - nur CPU-Teile laufen")

if GPU:
    import torch
    print("1. numpy-genaues Mittel (Paarsumme float32)")
    rng = np.random.default_rng(1); ungleich = 0; n_t = 0
    for n in [1, 3, 7, 8, 9, 16, 50, 127, 128, 129, 136, 255, 256, 1000, 4097, 12345, 19999, 20000]:
        X = (rng.random((40, n)) * rng.choice([1.0, 37.5, 1e4], (40, 1))).astype(np.float32)
        ref = np.array([r.mean() for r in X], np.float32); got = NS.mittel_wie_numpy(torch.as_tensor(X, device="cuda"))
        ungleich += int((ref.view(np.uint32) != got.view(np.uint32)).sum()); n_t += len(X)
        # Gegenprobe: torch.mean ist NICHT numpy-genau (zeigt, dass der Test Rundung sieht)
    pruef(ungleich == 0, f"{n_t} Zeilen, {ungleich} Bitabweichungen zu np.mean")
    X = (np.random.default_rng(2).random((200, 20000)) * 35).astype(np.float32)
    tm = torch.as_tensor(X, device="cuda").mean(1).cpu().numpy(); ref = np.array([r.mean() for r in X], np.float32)
    print(f"    info: torch.mean weicht in {int((tm != ref).sum())}/200 Zeilen ab (darum die Nachbildung)")

    print("2. versatz_schaetzen GPU == CPU (viele Varianten)")
    varianten = [("ohne Versatz", fall(1, 300, 400, 0, 0, 60), 30.0), ("klein 3/-2 px", fall(2, 300, 400, 3, -2, 60), 30.0),
                 ("gross 25/14 px", fall(3, 400, 500, 25, 14, 90), 40.0), ("> n_max Stichprobe", fall(4, 700, 900, -8, 5, 900), 45.0),
                 ("Gitter Gleichstand", fall(5, 300, 400, 0, 0, 0, gitter=True), 30.0), ("schmal Rand-Clamp", fall(6, 60, 900, 4, 1, 40), 50.0),
                 ("ppm klein st=1", fall(7, 300, 400, 2, 2, 60), 12.0)]
    zaehl = [0]; orig_m = NS.mittel_wie_numpy
    def mz(X): zaehl[0] += 1; return orig_m(X)
    NS.mittel_wie_numpy = mz
    for name, (mk, fk, inner), ppm in varianten:
        c = versatz("cpu", mk, fk, inner, ppm, 1.0 / ppm); z0 = zaehl[0]; g = versatz("gpu", mk, fk, inner, ppm, 1.0 / ppm)
        pruef(c == g and c.get("versatz_px") is not None and zaehl[0] > z0, f"{name}: CPU {c} | GPU gleich={c == g}, GPU-Stapel {zaehl[0] - z0}x gerechnet")
    NS.mittel_wie_numpy = orig_m

    print("4. Speicher voll -> Block halbieren, Ergebnis gleich")
    mk, fk, inner = fall(3, 400, 500, 25, 14, 90); c = versatz("cpu", mk, fk, inner, 40.0, 1 / 40.0)
    os.environ["RCPARK_TEST_OOM_AB"] = "7"; buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): g = versatz("gpu", mk, fk, inner, 40.0, 1 / 40.0)
    finally: os.environ.pop("RCPARK_TEST_OOM_AB", None)
    pruef(c == g, "Ergebnis gleich nach Halbierung"); pruef("Speicher voll bei Block" in buf.getvalue(), "laute WARNUNG 'Speicher voll bei Block' ausgegeben")

print("3. Gegenprobe: zu wenige Kanten -> nicht beurteilbar (None), beide Wege")
mk = np.zeros((100, 100), bool); mk[50, 10:40] = True; fk = mk.copy(); inner = np.ones_like(mk)
for modus in ("cpu", "gpu"):
    r = versatz(modus, mk, fk, inner, 20.0, 0.05); pruef(r.get("versatz_px") is None and r.get("deutlich") is False, f"{modus}: {r}")

print("5. Netz-Ladecache in foto_diff._netz")
import trimesh
td = tempfile.mkdtemp(prefix="test_versatz_netz_"); pfad = os.path.join(td, "k.stl")
trimesh.creation.box(extents=(4000, 3000, 9000)).export(pfad)
obj = dict(stl_massstab=87, zentrierung="huelle"); geladen = [0]; orig = trimesh.load
def zaehl_load(*a, **k): geladen[0] += 1; return orig(*a, **k)
trimesh.load = zaehl_load
try:
    erg = {}
    for modus in ("1", "0"):
        os.environ["RCPARK_NETZ_LADECACHE"] = modus; FD._NETZ.clear(); FD._NETZ_L0.clear(); geladen[0] = 0; e = []
        for kk in ({}, {"rahmen_verschiebung": [1.5, -2.0, 0.25]}):
            m, P, N = FD._netz(pfad, obj, kk); e.append((np.asarray(m.vertices).copy(), np.asarray(P)[:5000].copy(), np.asarray(N)[:5000].copy()))
        erg[modus] = (e, geladen[0])
    pruef(erg["1"][1] == 1 and erg["0"][1] == 2, f"trimesh.load: Cache {erg['1'][1]}x (soll 1), alter Weg {erg['0'][1]}x (soll 2)")
    gleich = all(np.array_equal(a, b) for x, y in zip(erg["1"][0], erg["0"][0]) for a, b in zip(x, y))
    pruef(gleich, "Ecken, Punkte, Normalen je Rahmen bitgleich zum alten Weg")
    pruef(not np.array_equal(erg["1"][0][0][0], erg["1"][0][1][0]), "Rahmenverschiebung wirkt (Kopie, Cache-Netz unveraendert)")
    os.environ["RCPARK_NETZ_LADECACHE"] = "1"; geladen[0] = 0
    trimesh.creation.box(extents=(4100, 3000, 9000)).export(pfad); FD._netz(pfad, obj, {})
    pruef(geladen[0] == 1, "neuer Dateistand -> neu geladen")
finally:
    trimesh.load = orig; os.environ.pop("RCPARK_NETZ_LADECACHE", None); FD._NETZ.clear(); FD._NETZ_L0.clear()
    import shutil; shutil.rmtree(td, ignore_errors=True)

print("6. Quelltext ohne Einzelfall-Literale")
for f in (FD._versatz_kosten_stapel, NS.summe_wie_numpy, NS._plan):
    src = "\n".join(l.split("#")[0] for l in inspect.getsource(f).splitlines() if not l.strip().startswith('"""'))
    pruef(not re.search(r"schwabentor|martinstor|kaufhaus|\bf0\d\b|IMG_|\.jpg", src, re.I), f"{f.__name__}: keine Objekt-/Foto-Namen")

print("ERGEBNIS:", "BESTANDEN" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
