#!/usr/bin/env python3
"""test_bestand_tor_buendel.py - ERGEBNISGLEICHHEIT bestand_tor.messen: EIN teil_fotoform-Aufruf fuer alle Zonen (Vereinigung der Fotos, je Zone gefiltert) gegen den
alten Weg (ein Aufruf je Fotosatz-Gruppe, RCPARK_BESTAND_EINZELN=1). Ohne GPU: der ECHTE Code von teil_fotoform.main laeuft (Sichtmaske, Verdeckung gegen das
Gesamtmodell, gemeinsamer Ausschnitt, Dilatation, Mindestpixel, Feinkanten), nur Rasterer/Kostenkarte/Kamera sind synthetisch ersetzt (25.11.2026).
Verwandt/Vorlaeufer: tools/test_bestand_tor.py (Urteilslogik mit --messung), tools/teil_fotoform.py (TFF_PRUEF = Schnellweg bitgleich).
  1. Zonen weit auseinander (Ausschnitt je Aufruf verschieden), Zonen teils verdeckt, Fotosaetze verschieden und ueberlappend -> beide Wege gleiche F1 je Zone und Foto.
  2. Nur EIN teil_fotoform-Aufruf statt einem je Gruppe; rahmen() laedt das Gesamt-STL einmal je Aufruf (nicht je Foto).
  3. ROTE PROBE: haengt die Messung eines Teils von den Mitgemessenen ab (absichtlich eingebauter Fehler), findet der Vergleich den Unterschied."""
import os, sys, json, io, contextlib, shutil
import numpy as np, cv2, trimesh
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.setdefault("OMP_NUM_THREADS", "4")
import teil_fotoform as TF, bestand_tor as BT
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

H, W = 320, 720
td = temp_ordner("test_bt_buendel_")
try:
    obj_d = os.path.join(td, "modelle", "obj_b"); os.makedirs(obj_d); fd = os.path.join(td, "fotos"); os.makedirs(fd)
    json.dump(dict(stl="m.stl", fotos_dir="fotos", stl_massstab=1000, kreis=dict(wolke=os.path.join(td, "keine_wolke.npy"))), open(os.path.join(obj_d, "objekt.json"), "w"))
    teile_d = os.path.join(td, "teile"); os.makedirs(teile_d)
    # Kaesten (x, y, z = Tiefe): a links, b mitte (teils hinter c), c davor, d weit rechts
    K_ = dict(zone_a=((-2.4, 0.0, 1.0), (0.9, 1.0, 0.4)), zone_b=((0.0, 0.0, 2.0), (1.4, 1.2, 0.4)), zone_c=((0.35, 0.1, 0.0), (0.7, 0.7, 0.3)), zone_d=((2.4, -0.2, 1.0), (0.9, 0.9, 0.4)))
    ms = []
    for n, (c, e) in K_.items():
        b = trimesh.creation.box(extents=e); b.apply_translation(c); b.export(os.path.join(teile_d, n + ".stl")); ms.append(b)
    stl = os.path.join(td, "m.stl"); trimesh.util.concatenate(ms).export(stl)
    FOTOS = [f"p{i}" for i in range(7)]; rng = np.random.default_rng(11)
    for f in FOTOS: cv2.imwrite(os.path.join(fd, f + ".jpg"), rng.integers(0, 255, (H, W, 3), dtype=np.uint8))
    kp = os.path.join(td, "K.json"); json.dump(dict(kamera=dict(cx=W / 2, cy=H / 2)), open(kp, "w"))

    def raster(m, R, t, f, cx, cy, W_, H_, nur_tiefe=False):
        """Synthetischer Rasterer: je zusammenhaengendem Teilkoerper ein Rechteck (Lochkamera ohne Drehung), Tiefe = Vorderseite, naechste gewinnt."""
        d = np.full((H_, W_), np.inf, np.float32); fid = np.full((H_, W_), -1, np.int64); pos = np.zeros((H_, W_, 3), np.float32)
        for k in m.split(only_watertight=False):
            (x0, y0, z0), (x1, y1, _) = k.bounds + t; z0 = z0 + 4.0            # Kamera 4 m vor der Vorderkante (rahmen() setzt die Modellunterkante auf 0)
            c0, c1 = int(round(cx + f * x0 / z0)), int(round(cx + f * x1 / z0)); r0, r1 = int(round(cy - f * y1 / z0)), int(round(cy - f * y0 / z0))
            sl = (slice(max(0, r0), max(0, r1)), slice(max(0, c0), max(0, c1))); naeher = d[sl] > z0
            d[sl][naeher] = z0; fid[sl][naeher] = 0; pos[sl][naeher] = (x0, y0, z0)
        return (d, None, None) if nur_tiefe else (d, fid, pos)

    def kamera(K, obj, nr, R0, W_, H_):
        i = int(nr[1:]); return np.eye(3), np.array([0.07 * (i - 3), 0.02 * i, 0.0]), 260.0 + 8 * i, None, None

    def fd_main(argv):
        nr = argv[1]; i = int(nr[1:]); r = np.random.default_rng(100 + i)
        M = _laden(stl, force="mesh"); c_ = M.bounds.mean(0); M.apply_translation([-c_[0], -c_[1], -M.bounds[0, 2]])   # gleicher Rahmen wie teil_fotoform.rahmen
        R, t, f, _, _ = kamera(None, None, nr, None, W, H); dv, _, pos = raster(M, R, t, f, W / 2, H / 2, W, H)
        mk = cv2.dilate((r.random((H, W)) > 0.93).astype(np.uint8), np.ones((2, 2), np.uint8)) > 0
        fk = cv2.dilate((r.random((H, W)) > 0.93).astype(np.uint8), np.ones((2, 2), np.uint8)) > 0
        dF = np.clip(cv2.distanceTransform((~fk).astype(np.uint8), cv2.DIST_L2, 5) / 6.0, 0, 1).astype(np.float16)
        dM = np.clip(cv2.distanceTransform((~mk).astype(np.uint8), cv2.DIST_L2, 5) / 6.0, 0, 1).astype(np.float16)
        TF.FD._RUECK.update(kosten=dict(mkp=mk, fkp=fk, dF=dF, dM=dM), depth=dv, pos=pos)

    LADEN = [0]; _laden = trimesh.load
    def laden_zaehlen(p, *a, **k):
        if os.path.abspath(str(p)) == os.path.abspath(stl): LADEN[0] += 1
        return _laden(p, *a, **k)
    TF.R0 = td; TF.FF.k_datei = lambda objp, obj, R0, nr: kp; TF.FF.kamera_laden = kamera; TF.FF.foto_entzerren = lambda im, kk: (im, None)
    TF.FD.foto_skalieren = lambda im, K: (im, K); TF.FD.main = fd_main; TF.RK.dreiecke_rastern = raster; TF.trimesh.load = laden_zaehlen
    AUFRUFE = []; _tf_main = TF.main
    def tf_main(argv): AUFRUFE.append(argv); return _tf_main(argv)
    TF.main = tf_main

    fotos_z = dict(zone_a=FOTOS[0:4], zone_b=FOTOS[2:7], zone_c=FOTOS[2:7], zone_d=[FOTOS[0], FOTOS[3], FOTOS[6], FOTOS[5]])
    op = os.path.join(obj_d, "objekt.json")
    def beide():
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            os.environ["RCPARK_BESTAND_EINZELN"] = "1"; AUFRUFE.clear(); alt = BT.messen(op, teile_d, stl, fotos_z); n_alt = len(AUFRUFE)
            os.environ.pop("RCPARK_BESTAND_EINZELN"); AUFRUFE.clear(); LADEN[0] = 0; TF._RAHMEN.clear(); neu = BT.messen(op, teile_d, stl, fotos_z); n_neu = len(AUFRUFE)
        return alt, neu, n_alt, n_neu
    alt, neu, n_alt, n_neu = beide()
    n_werte = sum(len(v) for v in alt.values())
    pruef(set(alt) == set(K_) and n_werte >= 12, f"1. alter Weg misst alle Zonen ({ {z: len(v) for z, v in alt.items()} })")
    pruef(alt == neu, f"1. EIN Aufruf == je Gruppe: {n_werte} F1-Werte bitgleich" + ("" if alt == neu else f" - Unterschied {[(z, f, alt[z].get(f), neu.get(z, {}).get(f)) for z in alt for f in alt[z] if alt[z].get(f) != neu.get(z, {}).get(f)][:4]}"))
    pruef(all(set(v) <= set(fotos_z[z]) for z, v in neu.items()), "1. je Zone nur Fotos ihres Satzes")
    pruef(n_alt == 3 and n_neu == 1, f"2. teil_fotoform-Aufrufe: alt {n_alt} (je Fotosatz), neu {n_neu}")
    pruef(LADEN[0] == 1, f"2. Gesamt-STL in teil_fotoform.rahmen {LADEN[0]}x geladen (nicht je Foto)")
    # 4. 04.12.2026 LAUFZEIT --teil_fotos (bestand_tor.teil_fotos_arg, RCPARK_TOR_TEILFOTOS): je Zone nur in IHREN Fotos gerastert -> gleiche Werte, weniger Raster
    if not hasattr(BT, "teil_fotos_arg"): pruef(False, "4. bestand_tor ohne teil_fotos_arg (Laufzeit-Port 04.12. fehlt)")
    else:
        RZ = [0]; _r = TF.RK.dreiecke_rastern
        def raster_z(*a_, **k_): RZ[0] += 1; return _r(*a_, **k_)
        TF.RK.dreiecke_rastern = raster_z
        erg4 = {}
        try:
            for an in (False, True):
                BT.TEILFOTOS_AN = an; RZ[0] = 0; TF._RAHMEN.clear()
                with contextlib.redirect_stdout(io.StringIO()): erg4[an] = (BT.messen(op, teile_d, stl, fotos_z), RZ[0])
        finally: TF.RK.dreiecke_rastern = _r; BT.TEILFOTOS_AN = True
        pruef(erg4[True][0] == erg4[False][0] == alt, f"4. --teil_fotos: Werte == ohne (bitgleich, {n_werte} F1)")
        pruef(erg4[True][1] < erg4[False][1], f"4. --teil_fotos: Raster {erg4[False][1]} -> {erg4[True][1]}")
    # 5. 04.12.2026 LAUFZEIT Gegenprobe gebuendelt (bestand_tor.gegenprobe_buendeln): rote Zonen mit --bereich_von in EINEM Aufruf je Seite == je Zone einzeln
    if not hasattr(BT, "gegenprobe_buendeln"): pruef(False, "5. bestand_tor ohne gegenprobe_buendeln (Laufzeit-Port 04.12. fehlt)")
    else:
        vorher_d = os.path.join(td, "vorher"); os.makedirs(vorher_d)
        for n, (c, e) in K_.items():                                             # Vorher-Stand: Kaesten leicht verschoben/groesser (anderer Bildbereich)
            b = trimesh.creation.box(extents=np.array(e) * 1.15); b.apply_translation(np.array(c) + (0.08, -0.05, 0.0)); b.export(os.path.join(vorher_d, n + ".stl"))
        U5 = dict(zonen={z: dict(urteil="RUECKSCHRITT") for z in ("zone_a", "zone_b", "zone_d")} | dict(zone_c=dict(urteil="gleich")))
        AUF5 = []
        def einzeln(z, s_): return BT.messen(op, teile_d, stl, {z: fotos_z[z]}, bereich_von=vorher_d).get(z) or {}
        def viele(FZ, s_): AUF5.append(s_); return BT.messen(op, teile_d, stl, FZ, bereich_von=vorher_d)
        with contextlib.redirect_stdout(io.StringIO()):
            soll5 = {(z, s_): einzeln(z, s_) for z in U5["zonen"] for s_ in ("alt", "neu")}
            mb = BT.gegenprobe_buendeln(einzeln, U5, lambda z: True, lambda z: fotos_z[z], viele)
            ist5 = {(z, s_): mb(z, s_) for z in U5["zonen"] for s_ in ("alt", "neu")}
        pruef(ist5 == soll5 and sum(len(v) for v in soll5.values()) >= 12, f"5. Gegenprobe gebuendelt == je Zone ({sum(len(v) for v in soll5.values())} F1-Werte, mit --bereich_von)")
        pruef(AUF5 == ["alt", "neu"], f"5. Gegenprobe: {len(AUF5)} Buendelaufrufe statt 6 Einzelaufrufe (3 rote Zonen x alt/neu)")
    # 6. 04.12.2026 13:40 (Befund: _teil_fotos.json landete im eingefrorenen Bestand-Zonenordner -> Fingerabdruck offen): messen schreibt NICHTS in td/bereich_von
    def stempel(d): return sorted((f, os.path.getsize(os.path.join(d, f)), os.path.getmtime(os.path.join(d, f))) for f in os.listdir(d))
    vorher_t, vorher_v = stempel(teile_d), stempel(vorher_d) if os.path.isdir(os.path.join(td, "vorher")) else None
    os.environ["RCPARK_TMP"] = tmp6 = os.path.join(td, "tmp6"); os.makedirs(tmp6)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            BT.messen(op, teile_d, stl, fotos_z)
            if vorher_v is not None: BT.messen(op, teile_d, stl, fotos_z, bereich_von=vorher_d)
    finally: os.environ.pop("RCPARK_TMP", None)
    pruef(stempel(teile_d) == vorher_t and (vorher_v is None or stempel(vorher_d) == vorher_v), "6. Zonenordner (td, bereich_von) unveraendert - keine Zwischendatei im Bestand")
    pruef(os.listdir(tmp6) == [], f"6. Arbeitsdatei --teil_fotos nach dem Aufruf entfernt ({os.listdir(tmp6)})")
    # 3. ROTE PROBE: Messung haengt von den Mitgemessenen ab (z. B. Schwelle aus dem gemeinsamen Ausschnitt) -> Vergleich muss es finden
    # 03.12.2026: seit Durchlauf 2 je Zone im Fenster rechnet (KET52-Laufzeit) ist der Ausschnitt je Zone gleich gross, egal wie viele Teile mitgemessen
    # werden - die alte Probe (Dilatation abhaengig von der Ausschnittbreite > 300 px) loeste nicht mehr aus. Neuer eingebauter Fehler: die Schwelle eines
    # Teils haengt davon ab, als wievieltes Teil es im selben Aufruf bewertet wird (= von den Mitgemessenen).
    _kern = TF.teil_kern; zaehl = [0]
    def kern_kaputt(vis, SMC, mkp, fkp, dF, dM, schwelle, *a, **kw):
        zaehl[0] += 1
        return _kern(vis, SMC, mkp, fkp, dF, dM, schwelle * (0.3 if zaehl[0] % 2 == 0 else 1.0), *a, **kw)
    TF.teil_kern = kern_kaputt
    try: alt3, neu3, _, _ = beide()
    finally: TF.teil_kern = _kern
    pruef(alt3 != neu3, "3. ROTE PROBE: von den Mitgemessenen abhaengige Messung -> Vergleich findet den Unterschied")
finally:
    shutil.rmtree(td, ignore_errors=True)
print("FEHLER:", len(FEHLER)) if FEHLER else print("test_bestand_tor_buendel: alle Pruefungen bestanden")
sys.exit(1 if FEHLER else 0)
