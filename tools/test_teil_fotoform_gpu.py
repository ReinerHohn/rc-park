#!/usr/bin/env python3
"""test_teil_fotoform_gpu.py - ERGEBNISGLEICHHEIT teil_fotoform Durchlauf 1 auf der GPU (durchlauf1_gpu, 30.11.2026 Laufzeit) gegen die alte numpy-Schleife
(TFF_ALT_SCHLEIFE=1). Der ECHTE Code von teil_fotoform.main laeuft (Sichtmaske, Vorher-Bereich --bereich_von, Feinkanten, Groesse, Bilder); ersetzt sind nur
Rasterer/Kostenkarte/Kamera (synthetisch wie tools/test_bestand_tor_buendel.py, ohne GPU: torch-CPU).
Verwandt: tools/test_bestand_tor_buendel.py (gleicher synthetischer Aufbau), tools/render_kern.py (tiefe_torch/ohne_pos), tools/wolke_verdeckung.py (dp als Tensor).
  1. Bericht (alle Felder: praez/recall/Flecken/fein/groesse/Bilanz) alt == neu, Wert fuer Wert (JSON gleich), Bilder gleich.
  2. Mit GPU zusaetzlich: echter Rasterer render_kern (tiefe_torch / ohne_pos) == numpy-Weg bitgleich, Wolkenverdeckung (Tensor-dp) == numpy-dp;
     2b (03.12.): RK.NetzVerschoben (Dreiecke auf der GPU, ohne Normalen) == trimesh-Verschiebung bitgleich, rote Probe 1 um.
  3. ROTE PROBE: verschiebt die neue Schleife die Sichtschwelle (+0,03 -> +3 m), findet der Vergleich den Unterschied.
  4. Fotos auf Kindprozesse verteilt (--arbeiter 2/3, Kinder hier im selben Prozess): Bericht == Einzelprozess (gleiche Schluesselreihenfolge), Wiederaufnahme-
     Datei geschrieben, Kinddateien weg; ROTE PROBE: vertauschte Fotoreihenfolge beim Einsortieren wird gefunden."""
import os, sys, json, io, contextlib, glob
import numpy as np, cv2, trimesh
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.setdefault("OMP_NUM_THREADS", "4")
import teil_fotoform as TF
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

H, W = 320, 720
td = temp_ordner("test_tff_gpu_")
try:
    obj_d = os.path.join(td, "modelle", "obj_g"); os.makedirs(obj_d); fd = os.path.join(td, "fotos"); os.makedirs(fd)
    json.dump(dict(stl="m.stl", fotos_dir="fotos", stl_massstab=1000, kreis=dict(wolke=os.path.join(td, "keine_wolke.npy"))), open(os.path.join(obj_d, "objekt.json"), "w"))
    teile_d = os.path.join(td, "teile"); vorher_d = os.path.join(td, "vorher"); os.makedirs(teile_d); os.makedirs(vorher_d)
    K_ = dict(zone_a=((-2.4, 0.0, 1.0), (0.9, 1.0, 0.4)), zone_b=((0.0, 0.0, 2.0), (1.4, 1.2, 0.4)), zone_c=((0.35, 0.1, 0.0), (0.7, 0.7, 0.3)), zone_d=((2.4, -0.2, 1.0), (0.9, 0.9, 0.4)))
    ms = []
    for n, (c, e) in K_.items():
        b = trimesh.creation.box(extents=e); b.apply_translation(c); b.export(os.path.join(teile_d, n + ".stl")); ms.append(b)
        v = trimesh.creation.box(extents=np.asarray(e) * (1.15 if n != "zone_c" else 0.8)); v.apply_translation(np.asarray(c) + (0.05, 0.03, 0)); v.export(os.path.join(vorher_d, n + ".stl"))
    stl = os.path.join(td, "m.stl"); trimesh.util.concatenate(ms).export(stl)
    FOTOS = [f"p{i}" for i in range(5)]; rng = np.random.default_rng(7)
    for f in FOTOS:
        im = rng.integers(0, 60, (H, W, 3), dtype=np.uint8); cv2.rectangle(im, (200, 90), (520, 250), (230, 230, 230), -1); cv2.imwrite(os.path.join(fd, f + ".jpg"), im)
    kp = os.path.join(td, "K.json"); json.dump(dict(kamera=dict(cx=W / 2, cy=H / 2)), open(kp, "w"))

    def raster(m, R, t, f, cx, cy, W_, H_, nur_tiefe=False, **_):
        d = np.full((H_, W_), np.inf, np.float32); fid = np.full((H_, W_), -1, np.int64); pos = np.zeros((H_, W_, 3), np.float32)
        for k in m.split(only_watertight=False):
            (x0, y0, z0), (x1, y1, _) = k.bounds + t; z0 = z0 + 4.0
            c0, c1 = int(round(cx + f * x0 / z0)), int(round(cx + f * x1 / z0)); r0, r1 = int(round(cy - f * y1 / z0)), int(round(cy - f * y0 / z0))
            sl = (slice(max(0, r0), max(0, r1)), slice(max(0, c0), max(0, c1))); naeher = d[sl] > z0
            Z = np.float32(z0) + np.float32(0.0007) * (np.arange(W_, dtype=np.float32)[None, :] % 7) + np.zeros((H_, 1), np.float32)   # leichte Tiefenstreuung je Spalte
            d[sl][naeher] = Z[sl][naeher]
            fid[sl][naeher] = np.arange(naeher.sum()) % max(1, len(k.faces)); pos[sl][naeher] = (x0, y0, z0)
        return (d, None, None) if nur_tiefe else (d, fid, pos)

    def kamera(K, obj, nr, R0, W_, H_):
        i = int(nr[1:]); return np.eye(3), np.array([0.07 * (i - 2), 0.02 * i, 0.0]), 260.0 + 8 * i, None, None

    def fd_main(argv):
        nr = argv[1]; i = int(nr[1:]); r = np.random.default_rng(100 + i)
        M = trimesh.load(stl, force="mesh"); c_ = M.bounds.mean(0); M.apply_translation([-c_[0], -c_[1], -M.bounds[0, 2]])
        R, t, f, _, _ = kamera(None, None, nr, None, W, H); dv, _, pos = raster(M, R, t, f, W / 2, H / 2, W, H)
        mk = cv2.dilate((r.random((H, W)) > 0.93).astype(np.uint8), np.ones((2, 2), np.uint8)) > 0
        fk = cv2.dilate((r.random((H, W)) > 0.93).astype(np.uint8), np.ones((2, 2), np.uint8)) > 0
        dF = np.clip(cv2.distanceTransform((~fk).astype(np.uint8), cv2.DIST_L2, 5) / 6.0, 0, 1).astype(np.float16)
        dM = np.clip(cv2.distanceTransform((~mk).astype(np.uint8), cv2.DIST_L2, 5) / 6.0, 0, 1).astype(np.float16)
        TF.FD._RUECK.update(kosten=dict(mkp=mk, fkp=fk, dF=dF, dM=dM), depth=dv, pos=pos)

    TF.R0 = td; TF.FF.k_datei = lambda objp, obj, R0, nr: kp; TF.FF.kamera_laden = kamera; TF.FF.foto_entzerren = lambda im, kk: (im, None)
    TF.FD.foto_skalieren = lambda im, K: (im, K); TF.FD.main = fd_main; TF.RK.dreiecke_rastern = raster

    def lauf(alt, etikett, arbeiter="1", aus=None):
        bd = os.path.join(td, "bilder_" + etikett); os.environ["TFF_ALT_SCHLEIFE"] = "1" if alt else "0"; TF._RAHMEN.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            e = TF.main(["obj_g", "--teile_dir", teile_d, "--fotos", ",".join(FOTOS), "--stl", stl, "--bereich_von", vorher_d, "--bilder", "--bilder_dir", bd,
                         "--stoermaske", "aus", "--wolke_verdeckung", "aus", "--fein", "an", "--groesse", "an", "--min_px", "40", "--arbeiter", arbeiter]
                        + (["--aus", aus] if aus else []))
        e = json.loads(json.dumps(e)); e.pop("bilder_dir", None)
        return e, {os.path.basename(p): open(p, "rb").read() for p in glob.glob(os.path.join(bd, "*.jpg"))}
    alt, b_alt = lauf(True, "alt"); neu, b_neu = lauf(False, "neu")
    n = sum(1 for v in alt["teile"].values() for k in v if not k.startswith("_"))
    pruef(n >= 8, f"1. alter Weg misst Teil-Foto-Paare ({n})")
    pruef(alt == neu, "1. Bericht alt == neu (JSON gleich, alle Felder)" + ("" if alt == neu else f": Unterschied in {[k for k in alt if alt.get(k) != neu.get(k)]}"))
    pruef(b_alt == b_neu and len(b_alt) > 0, f"1. Bilder gleich ({len(b_alt)} Ausschnitte)")

    # 1b. Durchlauf 2 im Fenster je Zone (02.12.2026 KET52 Laufzeit) == alter Weg auf dem ganzen Ausschnitt; ROTE PROBE: zu kleiner Rand faellt auf
    os.environ["TFF_ALT_DURCHLAUF2"] = "1"
    try: d2_alt, b2_alt = lauf(False, "d2alt")
    finally: os.environ.pop("TFF_ALT_DURCHLAUF2", None)
    pruef(d2_alt == neu, "1b. Durchlauf 2 im Fenster == ganzer Ausschnitt (JSON gleich, alle Felder)" + ("" if d2_alt == neu else f": Unterschied in {[k for k in neu if neu.get(k) != d2_alt.get(k)]}"))
    pruef(b2_alt == b_neu, f"1b. Bilder Fenster == ganzer Ausschnitt ({len(b2_alt)} Ausschnitte)")
    # 1c. --teil_fotos (02.12.2026 KET52): jede Zone nur in ihrem Fotosatz gemessen == voller Lauf eingeschraenkt auf diesen Fotosatz; fremde Fotos fehlen
    zonen_ = sorted(neu["teile"]); fs_ = {z: FOTOS[i % 2::2] for i, z in enumerate(zonen_)}
    tfp_ = os.path.join(td, "teil_fotos.json"); json.dump(fs_, open(tfp_, "w"))
    _main0 = TF.main; TF.main = lambda argv, _m=_main0: _m(argv + ["--teil_fotos", tfp_])
    try: sub_, _ = lauf(False, "teilfotos")
    finally: TF.main = _main0
    soll_ = {z: {f: v for f, v in neu["teile"][z].items() if f in fs_[z]} for z in zonen_}
    ist_ = {z: {f: v for f, v in (sub_["teile"].get(z) or {}).items() if not f.startswith("_")} for z in zonen_}   # _gesamt = Zusammenfassung ueber die gemessenen Fotos
    pruef(ist_ == soll_ and sum(len(v) for v in ist_.values()) > 0, f"1c. --teil_fotos: je Zone nur ihr Fotosatz, Werte == voller Lauf ({sum(len(v) for v in ist_.values())} Paare)"
          + ("" if ist_ == soll_ else f": abweichend {[z for z in zonen_ if ist_[z] != soll_[z]]}"))
    rand0 = TF.FENSTER_RAND_PX; TF.FENSTER_RAND_PX = 1
    try: d2_rot, b2_rot = lauf(False, "d2rot")
    finally: TF.FENSTER_RAND_PX = rand0
    pruef(d2_rot != neu or b2_rot != b_neu, "1b. ROTE PROBE: Rand 1 px (Fenster schneidet Masken/Bilder ab) -> Unterschied gefunden")

    # 2. echter Rasterer auf der GPU
    import torch
    if torch.cuda.is_available() and os.environ.get("TFF_TEST_OHNE_GPU") != "1":
        RK = TF._RASTER_ECHT.__globals__
        mm = trimesh.creation.icosphere(3, 0.8); mm.apply_translation((0.1, 0.0, 6.0)); Rr = np.eye(3); tt = np.zeros(3)
        d_np = TF._RASTER_ECHT(mm, Rr, tt, 300.0, W / 2, H / 2, W, H, nur_tiefe=True)[0]
        d_t = TF._RASTER_ECHT(mm, Rr, tt, 300.0, W / 2, H / 2, W, H, nur_tiefe=True, tiefe_torch=True)[0]
        pruef(torch.is_tensor(d_t) and np.array_equal(d_np, d_t.cpu().numpy()), "2. render_kern tiefe_torch == numpy-Tiefe (bitgleich)")
        dn, fid_n, _ = TF._RASTER_ECHT(mm, Rr, tt, 300.0, W / 2, H / 2, W, H)
        dt2, fid_t, pos_t = TF._RASTER_ECHT(mm, Rr, tt, 300.0, W / 2, H / 2, W, H, als_torch=True, tiefe_torch=True, ohne_pos=True)
        pruef(pos_t is None and np.array_equal(dn, dt2.cpu().numpy()) and np.array_equal(fid_n, fid_t.cpu().numpy()), "2. render_kern ohne_pos: Tiefe + Dreiecksnummer bitgleich")
        pruef(np.array_equal(d_np, dn), "2. nur_tiefe ohne Normalen (03.12.) == Tiefe des Vollrasters mit Normalen (bitgleich)")
        # 2b. 03.12.2026 NetzVerschoben: Dreiecke (V + tr)[F] auf der GPU == trimesh copy().apply_translation(tr) (Dreiecke und Tiefe bitgleich); ROTE PROBE
        RKm = sys.modules[TF._RASTER_ECHT.__module__]
        mb = trimesh.creation.icosphere(4, 0.7); mb.vertices = mb.vertices * np.array([1.37, 0.91, 1.13]) + np.array([123.4567891, -98.7654321, 0.3141592])
        tr_ = np.array([-123.3456789, 98.7012345, 6.0271828]); mt = mb.copy(); mt.apply_translation(tr_)
        tri_g = RKm.NetzVerschoben(mb, tr_).dreiecke_gpu().cpu().numpy()
        pruef(np.array_equal(tri_g, np.asarray(mt.triangles)), f"2b. NetzVerschoben: Dreiecke (V+tr)[F] auf der GPU == trimesh-Verschiebung bitgleich ({len(mb.faces)} Flaechen)")
        d_alt = TF._RASTER_ECHT(mt, Rr, tt, 300.0, W / 2, H / 2, W, H, nur_tiefe=True, tiefe_torch=True)[0]
        d_neu = TF._RASTER_ECHT(RKm.NetzVerschoben(mb, tr_), Rr, tt, 300.0, W / 2, H / 2, W, H, nur_tiefe=True, tiefe_torch=True)[0]
        pruef(int(torch.isfinite(d_alt).sum()) > 1000 and torch.equal(d_alt, d_neu), f"2b. NetzVerschoben: Tiefe bitgleich ({int(torch.isfinite(d_alt).sum())} Pixel)")
        d_rot = TF._RASTER_ECHT(RKm.NetzVerschoben(mb, tr_ + np.array([0.0, 0.0, 1e-6])), Rr, tt, 300.0, W / 2, H / 2, W, H, nur_tiefe=True, tiefe_torch=True)[0]
        pruef(not torch.equal(d_alt, d_rot), "2b. ROTE PROBE: Verschiebung um 1 um in z -> Tiefe verschieden (Vergleich ist scharf)")
        mn = RKm.NetzVerschoben(mb, tr_).mit_normalen()
        pruef(np.array_equal(mn.triangles, np.asarray(mt.triangles)) and np.array_equal(mn.face_normals, np.asarray(mt.face_normals)),
              "2b. mit_normalen: Dreiecke + Normalen == trimesh-Kopie face_normals (bitgleich)")
        ra = TF._RASTER_ECHT(mt, Rr, tt, 300.0, W / 2, H / 2, W, H, als_torch=True, tiefe_torch=True, ohne_pos=True)
        rb = TF._RASTER_ECHT(mn, Rr, tt, 300.0, W / 2, H / 2, W, H, als_torch=True, tiefe_torch=True, ohne_pos=True)
        pruef(torch.equal(ra[0], rb[0]) and torch.equal(ra[1], rb[1]), "2b. mit_normalen: Tiefe + Dreiecksnummer (Feinkanten) bitgleich")
        try: TF._RASTER_ECHT(RKm.NetzVerschoben(mb, tr_), Rr, tt, 300.0, W / 2, H / 2, W, H); pruef(False, "2b. NetzVerschoben ohne nur_tiefe muss abbrechen (keine Normalen)")
        except ValueError: pruef(True, "2b. NetzVerschoben ohne nur_tiefe bricht ab (keine Normalen -> kein fid)")
        import wolke_verdeckung as WV
        P = np.c_[np.random.default_rng(3).uniform(-1, 1, (4000, 2)), np.full(4000, 3.0)].astype(np.float32)
        V = WV.Verdecker(P); zc = V.zkarte(Rr, tt, 300.0, W / 2, H / 2, W, H)
        a_ = V.verdeckt(zc, d_np, 12); b_ = V.verdeckt(zc, d_t, 12)
        pruef(a_.sum() > 0 and np.array_equal(a_, b_.cpu().numpy()), f"2. Wolkenverdeckung mit Tensor-dp == numpy-dp ({int(a_.sum())} verdeckte Pixel)")
    else: print("    (ohne GPU: Teil 2 uebersprungen)")

    # 3. ROTE PROBE
    import inspect
    code = inspect.getsource(TF.durchlauf1_gpu).replace("dvt * 1.003 + 0.03", "dvt * 1.003 + 3.0")
    ns = {}; exec(compile(code, "rote_probe", "exec"), vars(TF), ns); orig = TF.durchlauf1_gpu; TF.durchlauf1_gpu = ns["durchlauf1_gpu"]
    try: rot, _ = lauf(False, "rot")
    finally: TF.durchlauf1_gpu = orig
    pruef(rot != alt, "3. ROTE PROBE: veraenderte Sichtschwelle -> Vergleich findet den Unterschied")

    # 4. Kindprozesse (im selben Prozess nachgebildet: gleicher Code, Teilmenge der Fotos, eigene --aus)
    class _Fertig:
        pid = None
        def __init__(self, rc): self.returncode = rc
        def wait(self): return self.returncode
    def kind_im_prozess(args, env):
        alt_env = dict(os.environ); os.environ["TFF_ALT_SCHLEIFE"] = "0"
        try:
            with contextlib.redirect_stdout(io.StringIO()): TF.main(args)
            return _Fertig(0)
        finally: os.environ.clear(); os.environ.update(alt_env)
    TF._kind_starten = kind_im_prozess
    ref = json.dumps(neu, sort_keys=False)
    for n_ in ("2", "3"):
        ap_ = os.path.join(td, f"par{n_}.json"); par, b_par = lauf(False, "par" + n_, arbeiter=n_, aus=ap_)
        pruef(json.dumps(par, sort_keys=False) == ref, f"4. --arbeiter {n_}: Bericht == Einzelprozess (auch Schluesselreihenfolge)")
        pruef(b_par == b_neu, f"4. --arbeiter {n_}: Bilder gleich")
        pruef(os.path.exists(ap_ + ".teil") and not glob.glob(ap_ + ".kind*"), f"4. --arbeiter {n_}: Zwischenstand geschrieben, Kinddateien entfernt")
    # ROTE PROBE: Einsortieren in umgekehrter Fotoreihenfolge
    orig_km = TF.kinder_messen
    def km_rot(argv_liste, a, offen, n, erg, teil_namen, TEIL): return orig_km(argv_liste, a, list(reversed(offen)), n, erg, teil_namen, TEIL)
    TF.kinder_messen = km_rot
    try: rot2, _ = lauf(False, "rot2", arbeiter="2")
    finally: TF.kinder_messen = orig_km
    pruef(json.dumps(rot2) != ref, "4. ROTE PROBE: falsche Einsortier-Reihenfolge -> Unterschied gefunden")
finally:
    import shutil; shutil.rmtree(td, True)
if FEHLER: print("test_teil_fotoform_gpu: FEHLER"); sys.exit(1)
print("test_teil_fotoform_gpu: alle Pruefungen bestanden")
