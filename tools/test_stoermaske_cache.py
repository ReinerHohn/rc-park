#!/usr/bin/env python3
"""test_stoermaske_cache.py - Laufzeit-Port 05.12.2026 (LZ1, bauplan_loch_gewaende 109 s, imread 21 s: foto_stoermaske.maske_laden 1350 x auf dieselben Dateien):
  1. PackMaske (bitgepackt) == bool-Maske: voll(), Pixelproben m[yi, xi] (Breite nicht durch 8 teilbar), maske_laden == direktes Lesen (cv2.imread == 0), auch mit
     Groessenanpassung (INTER_NEAREST) und Rohmaske (<objekt>/roh/<foto>.png).
  2. Cache: zweiter Zugriff = Treffer (kein erneutes Lesen), geaenderte Datei (mtime/Groesse) = neu gelesen (nie veraltet), LRU-Grenze RCPARK_MASKEN_CACHE_MB wirkt
     (aelteste raus), 0 = ohne Cache; Zugriff aus 8 Faeden gleichzeitig liefert dieselben Pixel und eine stimmige Byte-Buchfuehrung.
  3. loch_gewaende._fotos_frontal (erst Blickwinkel mit gemerktem Kamerazentrum, dann Projektion) == die alte Reihenfolge (erst Projektion): gleiche Fotos, gleiche px.
  4. loch_gewaende nutzt maske_gepackt + Vorablader (Quelltext).
Rechnet auf der CPU, < 10 s. rc 0 = gut."""
import os, sys, tempfile, shutil, time
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FEHLER = []
def pruef(ok, txt):
    print(("    ok " if ok else "    FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


def main():
    import foto_stoermaske as FS
    tmp = tempfile.mkdtemp(prefix="smcache_", dir=os.environ.get("RCPARK_TMP", "/media/oem/rcdaten/tmp") if os.path.isdir("/media/oem/rcdaten/tmp") else None)
    try:
        r = np.random.default_rng(1); od = os.path.join(tmp, "objX"); os.makedirs(os.path.join(od, FS.ROH))
        def schreibe(pfad, h, w, seed):
            m = (np.random.default_rng(seed).random((h, w)) > 0.6).astype(np.uint8) * 255; cv2.imwrite(pfad, m); return m
        m1 = schreibe(os.path.join(od, "a.png"), 37, 53, 1)                                   # 53 Pixel breit: nicht durch 8 teilbar
        m2 = schreibe(os.path.join(od, FS.ROH, "b.png"), 20, 31, 2)                           # nur Rohmaske
        print("1. Gleichheit")
        for (nr, m, W, H) in (("a", m1, 53, 37), ("a", m1, 80, 60), ("b", m2, 31, 20)):
            ref = cv2.imread(os.path.join(od, "a.png" if nr == "a" else os.path.join(FS.ROH, "b.png")), 0)
            if ref.shape != (H, W): ref = cv2.resize(ref, (W, H), interpolation=cv2.INTER_NEAREST)
            ref = ref == 0; g = FS.maske_gepackt("objX", nr, W, H, tmp); v = FS.maske_laden("objX", nr, W, H, tmp)
            yi = r.integers(0, H, (7, 9)); xi = r.integers(0, W, (7, 9))
            pruef(np.array_equal(g.voll(), ref) and np.array_equal(v, ref) and v.dtype == bool and v.shape == (H, W), f"{nr} {W}x{H}: voll/maske_laden == direktes Lesen")
            pruef(np.array_equal(g[yi, xi], ref[yi, xi]) and g[yi, xi].shape == (7, 9) and np.array_equal(np.asarray(g), ref), f"{nr} {W}x{H}: Pixelproben m[yi, xi] + np.asarray gleich")
        pruef(FS.maske_gepackt("objX", "gibtsnicht", 5, 5, tmp) is None and FS.maske_laden("objX", "gibtsnicht", 5, 5, tmp) is None, "fehlende Maske -> None")
        print("2. Cache")
        FS._MC["d"].clear(); FS._MC.update(bytes=0, treffer=0, fehl=0, raus=0)
        FS.maske_gepackt("objX", "a", 53, 37, tmp); FS.maske_gepackt("objX", "a", 53, 37, tmp); FS.maske_gepackt("objX", "a", 53, 37, tmp)
        pruef(FS._MC["fehl"] == 1 and FS._MC["treffer"] == 2, f"3 Zugriffe = 1 Lesen + 2 Treffer (gelesen {FS._MC['fehl']}, Treffer {FS._MC['treffer']})")
        n_alt = FS._MC["fehl"]; neu = schreibe(os.path.join(od, "a.png"), 37, 53, 99); st = os.stat(os.path.join(od, "a.png")); os.utime(os.path.join(od, "a.png"), ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
        g2 = FS.maske_gepackt("objX", "a", 53, 37, tmp)
        pruef(FS._MC["fehl"] == n_alt + 1 and np.array_equal(g2.voll(), neu == 0), "geaenderte Datei wird neu gelesen (nie veralteter Cache)")
        for i in range(6): schreibe(os.path.join(od, f"m{i}.png"), 400, 400, 10 + i)
        FS._MC["d"].clear(); FS._MC.update(bytes=0, treffer=0, fehl=0, raus=0); os.environ["RCPARK_MASKEN_CACHE_MB"] = str(3 * 400 * 50 / 2 ** 20)    # Platz fuer ~3 Masken (je 400 x 50 Byte)
        for i in range(6): FS.maske_gepackt("objX", f"m{i}", 400, 400, tmp)
        pruef(FS._MC["raus"] >= 2 and len(FS._MC["d"]) <= 3 and FS._MC["bytes"] == sum(x.nbytes for x in FS._MC["d"].values()), f"LRU-Grenze: {len(FS._MC['d'])} im Cache, {FS._MC['raus']} verdraengt, Buchfuehrung stimmt")
        FS.maske_gepackt("objX", "m5", 400, 400, tmp); pruef(FS._MC["treffer"] >= 1, "juengste Maske noch im Cache")
        os.environ["RCPARK_MASKEN_CACHE_MB"] = "0"; FS._MC["d"].clear(); FS._MC.update(bytes=0, treffer=0, fehl=0, raus=0)
        FS.maske_gepackt("objX", "m1", 400, 400, tmp); FS.maske_gepackt("objX", "m1", 400, 400, tmp)
        pruef(FS._MC["fehl"] == 2 and not FS._MC["d"], "RCPARK_MASKEN_CACHE_MB=0: ohne Cache")
        os.environ["RCPARK_MASKEN_CACHE_MB"] = "100"; FS._MC["d"].clear(); FS._MC.update(bytes=0, treffer=0, fehl=0, raus=0)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as ex: res = list(ex.map(lambda i: FS.maske_gepackt("objX", f"m{i % 6}", 400, 400, tmp), range(48)))
        ok = all(np.array_equal(res[i].voll(), cv2.imread(os.path.join(od, f"m{i % 6}.png"), 0) == 0) for i in range(48))
        pruef(ok and FS._MC["bytes"] == sum(x.nbytes for x in FS._MC["d"].values()) and len(FS._MC["d"]) == 6, "8 Faeden gleichzeitig: gleiche Pixel, Buchfuehrung stimmt, 6 Masken je einmal im Cache")
        os.environ.pop("RCPARK_MASKEN_CACHE_MB", None)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("3. _fotos_frontal: neue Reihenfolge == alte")
    import loch_gewaende as LG, flaeche_ortho as FO
    rr = np.random.default_rng(5); kams = {}
    for k in range(60):
        ang = rr.uniform(0, 2 * np.pi); dist = rr.uniform(8, 40); C = np.array([dist * np.cos(ang), dist * np.sin(ang), rr.uniform(0, 10)]); z = -C / np.linalg.norm(C)    # blickt zur Mitte
        x = np.cross([0, 0, 1], z); x /= np.linalg.norm(x); y = np.cross(z, x); R = np.stack([x, y, z]); rv = cv2.Rodrigues(R)[0].ravel()
        kams[f"f{k}"] = (dict(rvec=rv.tolist(), t=(-R @ C).tolist(), f_px=3000.0, cx=2000.0, cy=1500.0, k1=0.01, rahmen_verschiebung=[0.0, 0.0, 0.0]), f"/x/f{k}.jpg")
    F = dict(n=[0.0, -1.0]); X = np.c_[np.linspace(-1, 1, 400), np.zeros(400), np.linspace(2, 5, 400)]
    def alt(kams, F, X):
        n = np.asarray(F["n"], float); out = []
        for nr, (c, pf) in kams.items():
            px, zc, C = FO.projektion(X, c)
            if not (zc > 0.5).all(): continue
            v = C - X.mean(0); cosw = float(v[:2] @ n) / max(np.linalg.norm(v), 1e-9)
            if cosw < LG.SEITE_COS: continue
            if px[:, 0].min() < 1 or px[:, 1].min() < 1 or px[:, 0].max() > c["cx"] * 2 - 2 or px[:, 1].max() > c["cy"] * 2 - 2: continue
            out.append((nr, c, pf, px, float(np.linalg.norm(v)) / c["f_px"]))
        return out
    a_, b_ = alt(kams, F, X), LG._fotos_frontal(kams, F, X); b2 = LG._fotos_frontal(kams, F, X)
    pruef(len(a_) >= 3 and len(a_) < 60, f"Szene nicht trivial ({len(a_)} von 60 Kameras frontal)")
    pruef([t[0] for t in a_] == [t[0] for t in b_] == [t[0] for t in b2] and all(np.array_equal(p[3], q[3]) and p[4] == q[4] for p, q in zip(a_, b_)), "gleiche Fotos, gleiche Bildpunkte, gleiche Aufloesung (erster und zweiter Aufruf mit Kamerazentrum-Cache)")
    kams["f0"] = (dict(kams["f0"][0], t=[0.0, 0.0, 1.0]), kams["f0"][1]); a3, b3 = alt(kams, F, X), LG._fotos_frontal(kams, F, X)
    pruef([t[0] for t in a3] == [t[0] for t in b3], "andere Kamera unter demselben Namen: Cache nicht veraltet")
    print("4. Quelltext")
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "loch_gewaende.py"), encoding="utf-8").read()
    pruef("FS_.maske_gepackt(_on, nr, W, H_, _sd)" in src and "ThreadPoolExecutor(min(8, len(fo)))" in src, "loch_gewaende nutzt maske_gepackt und laedt Fotos/Masken vorab nebeneinander")
    print("ROT: %d FEHLER" % len(FEHLER) if FEHLER else "alle Pruefungen bestanden"); return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
