#!/usr/bin/env python3
"""test_kamera_kanten_guete.py - POSENBELEG AUS DEN FOTOKANTEN fuer Kameras ohne SfM-Klasse / 'grob' (M1, 10.12.2026). Ohne echte Daten, ohne GPU, < 10 s.

Anlass: fotokanten_tor.kameras_waehlen (Finder-Kameraquelle, auch erfindung_tor) laesst nur sfm_guete.klasse 'gut' durch; 512 Kameras ohne Klasse (426 Handy-
Zusatzkameras) und 322 'grob' bleiben draussen - an den Umgang-Ecken ALLE Handyfotos, die die Ecke frei zeigen. Regel 08.12. ("unbewertet = keine belegte Pose")
bleibt; tools/kamera_kanten_guete.py liefert den Beleg (Modell-Rueckprojektion gegen Fotokanten, Schwellen aus den SfM-'gut'-Kameras).
  A) kosten_suche findet einen kuenstlichen Bildversatz (Attrappe: Fotokanten = Modellkanten + (dx, dy)) und meldet bei Deckung Gewinn ~0.
  B) schwellen: Quantil der Referenz; < 20 Referenzkameras -> None (kein Urteil ohne Beleg); klassifizieren: nicht_pruefbar / ohne_referenz sichtbar.
  C) kameras_waehlen: Kamera ohne Klasse bzw. 'grob' MIT kanten_gut und gleicher Pose-Kennung -> zugelassen (gezaehlt im Grund); Gegenproben bleiben draussen:
     Pose seither geaendert (Kennung passt nicht), 'schlecht' trotz kanten_gut, kanten_schlecht, Gegenprobe-Datei (--stoer).
  D) Nullbeweis: ohne Bewertungsdatei bzw. RCPARK_KANTEN_GUETE=0 dieselbe Auswahl wie vorher.
  E) Quelltext kosten_suche / klassifizieren / schwellen ohne Einzelwerte.
Aufruf: tools/py tools/test_kamera_kanten_guete.py"""
import os, sys, re, json, io, inspect, tempfile, contextlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
fehler = []
def pruef(ok, t):
    print(("    ok   " if ok else "FEHLER  ") + t)
    if not ok: fehler.append(t)

try:
    import kamera_kanten_guete as KKG
except ImportError as e:
    KKG = None; pruef(False, f"tools/kamera_kanten_guete.py fehlt ({e}) - Kameras ohne SfM-Klasse haben keinen Posenbeleg")
import fotokanten_tor as FK
import cv2

if KKG:
    # A) Attrappe: Rechtecke + Linien als Modellkanten, Fotokanten um (7, -4) versetzt
    H, W = 300, 400; me = np.zeros((H, W), np.uint8)
    cv2.rectangle(me, (60, 50), (200, 220), 1, 1); cv2.line(me, (230, 40), (360, 260), 1, 1); cv2.rectangle(me, (250, 60), (330, 120), 1, 1)
    ys, xs = np.nonzero(me)
    for dx, dy in ((7, -4), (0, 0), (-10, 9)):
        fe = np.zeros_like(me); fe[np.clip(ys + dy, 0, H - 1), np.clip(xs + dx, 0, W - 1)] = 1
        dt = cv2.distanceTransform((fe == 0).astype(np.uint8), cv2.DIST_L2, 5)
        c0, cmin, (bx, by), crand = KKG.kosten_suche(dt, ys, xs, 4.0, 12)
        pruef((bx, by) == (dx, dy) and cmin < 0.05 and (c0 - cmin > 0.5 if (dx, dy) != (0, 0) else c0 - cmin < 1e-6) and crand > 0.5,
              f"A Versatz ({dx},{dy}) gefunden: ({bx},{by}), c0 {c0:.3f}, cmin {cmin:.3f}, Rand {crand:.3f}")
    # A2) Fremdtextur: Fotokanten ueberall dicht (Schachbrett 3 px) -> jede Lage deckt gleich gut -> crand ~ c0 (Trennschaerfe ~1)
    fe = np.zeros((H, W), np.uint8); fe[::3, :] = 1; fe[:, ::3] = 1
    dt = cv2.distanceTransform((fe == 0).astype(np.uint8), cv2.DIST_L2, 5); c0, cmin, _, crand = KKG.kosten_suche(dt, ys, xs, 4.0, 12)
    pruef(crand / max(c0, 1e-6) < 1.5, f"A2 dichte Fremdtextur: Rand-Kosten ~ c0 ({crand:.3f} / {c0:.3f}) - Deckung ohne Aussage")
    # B) Schwellen / Klassen
    ref = [dict(c0=0.1 + 0.01 * i, cmin=0.1 + 0.01 * i - 0.001 * i) for i in range(30)]
    s = KKG.schwellen(ref, 0.9)
    pruef(s is not None and abs(s["c0"] - float(np.quantile([r["c0"] for r in ref], 0.9))) < 1e-3 and s["n_ref"] == 30 and s["herkunft"].startswith("C"),
          f"B Schwellen = Quantil der Referenz ({s})")
    pruef(KKG.schwellen(ref[:19]) is None, "B < 20 Referenzkameras -> keine Schwelle (kein Urteil)")
    pruef(KKG.klassifizieren(dict(grund="x"), s) == "nicht_pruefbar" and KKG.klassifizieren(dict(c0=0.1, cmin=0.1), None) == "ohne_referenz",
          "B ohne Messung -> nicht_pruefbar, ohne Referenz -> ohne_referenz (nie still gut)")
    pruef(KKG.klassifizieren(dict(c0=0.1, cmin=0.1), s) == "kanten_gut" and KKG.klassifizieren(dict(c0=0.1, cmin=0.0), s) == "kanten_schlecht"
          and KKG.klassifizieren(dict(c0=0.9, cmin=0.9), s) == "kanten_schlecht", "B Gewinn ueber Schwelle bzw. c0 ueber Schwelle -> kanten_schlecht")
    ref2 = [dict(r, crand=0.8) for r in ref]; s2 = KKG.schwellen(ref2, 0.9)
    pruef(s2.get("trenn") is not None and KKG.klassifizieren(dict(c0=0.1, cmin=0.1, crand=0.11), s2) == "kanten_unscharf"
          and KKG.klassifizieren(dict(c0=0.1, cmin=0.1, crand=0.8), s2) == "kanten_gut", f"B Trennschaerfe crand/c0 unter Referenz -> kanten_unscharf ({s2.get('trenn')})")

    # C/D) kameras_waehlen mit Bewertungsdatei
    with tempfile.TemporaryDirectory() as T:
        os.environ.pop("RCPARK_EINGABE_ZAEHLUNG", None); os.environ.pop("RCPARK_KANTEN_GUETE", None)
        od = os.path.join(T, "modelle", "obj"); mp = os.path.join(od, "messprotokoll"); fd = os.path.join(T, "daten", "obj", "fotos")
        for d in (mp, fd, os.path.join(od, "audit")): os.makedirs(d)
        obj = dict(fotos_dir="daten/obj/fotos"); objp = os.path.join(od, "objekt.json"); json.dump(obj, open(objp, "w"))
        KK = {}
        def k(nm, klasse=None, x=10.0):
            kk = dict(rvec=[0, 0, 0], t=[-x, 0, 0], f_px=1000, cx=500, cy=400, bild=[1000, 800])
            if klasse: kk["sfm_guete"] = dict(klasse=klasse, n_beob=300)
            json.dump(dict(kamera=kk), open(os.path.join(mp, f"K-{nm}.json"), "w")); open(os.path.join(fd, nm + ".jpg"), "wb").write(b"x"); KK[nm] = kk
        k("eigen__gut", "gut"); k("IMG_zusatz"); k("eigen__grob", "grob"); k("IMG_verschoben"); k("eigen__schlecht", "schlecht"); k("IMG_kschlecht"); k("IMG_ohne")
        def waehlen():
            with contextlib.redirect_stderr(io.StringIO()): L, n = FK.kameras_waehlen(objp, obj, T, 1000)
            return sorted(c["nr"] for c in L), n
        vorher = waehlen()
        pruef(vorher[0] == ["eigen__gut"], f"D ohne Bewertungsdatei: nur SfM-'gut' ({vorher[0]})")
        bew = {nm: dict(klasse="kanten_gut", pose=KKG.pose_kennung(KK[nm])) for nm in ("IMG_zusatz", "eigen__grob", "IMG_verschoben", "eigen__schlecht")}
        bew["IMG_kschlecht"] = dict(klasse="kanten_schlecht", pose=KKG.pose_kennung(KK["IMG_kschlecht"]))
        bew["IMG_verschoben"]["pose"] = "anderepose00"                                   # Pose seit der Messung geaendert
        jp = os.path.join(od, "audit", "kamera_kanten_guete.json"); json.dump(dict(stoerung=None, kameras=bew), open(jp, "w"))
        nachher = waehlen()
        pruef(nachher[0] == ["IMG_zusatz", "eigen__grob", "eigen__gut"], f"C kanten_gut hebt 'ohne Klasse' und 'grob' ({nachher[0]})")
        pruef("IMG_verschoben" not in nachher[0], "C Gegenprobe: Pose-Kennung passt nicht (Pose seither geaendert) -> draussen")
        pruef("eigen__schlecht" not in nachher[0] and "IMG_kschlecht" not in nachher[0] and "IMG_ohne" not in nachher[0],
              "C Gegenprobe: 'schlecht' trotz kanten_gut / kanten_schlecht / unbewertet -> draussen")
        st = json.load(open(os.path.join(od, "audit", "eingabe_zaehlung.json"))).get("stellen", {}).get("fotokanten_tor.kameras_waehlen") or {}
        pruef("2 per Kantenbeleg zugelassen" in st.get("grund", ""), f"C Zulassung gezaehlt im Grund ({st.get('grund')})")
        os.environ["RCPARK_KANTEN_GUETE"] = "0"; aus_ = waehlen(); os.environ.pop("RCPARK_KANTEN_GUETE")
        pruef(aus_ == vorher, "D Nullbeweis: RCPARK_KANTEN_GUETE=0 -> Auswahl wie ohne Datei")
        json.dump(dict(stoerung="0.3,0.3", kameras=bew), open(jp, "w"))
        pruef(waehlen() == vorher, "C Gegenprobe-Datei (stoerung) wird nie als Bewertung benutzt")
        with contextlib.redirect_stderr(io.StringIO()): Lg, _ = FK.kameras_waehlen(objp, obj, T, 1000, gute=("grob",))
        json.dump(dict(stoerung=None, kameras=bew), open(jp, "w"))
        with contextlib.redirect_stderr(io.StringIO()): Lg2, _ = FK.kameras_waehlen(objp, obj, T, 1000, gute=("grob",))
        pruef([c["nr"] for c in Lg] == [c["nr"] for c in Lg2], "D Aufrufer mit eigener Klassenliste ohne 'gut' unveraendert")

    # F) GPU-Port (WER174, 10.12.): Verschiebungssuche und Strahl-Render auf der GPU = CPU-Ergebnis (Attrappe: Quader-Netz, Kamera schraeg)
    try:
        import torch; gpu = torch.cuda.is_available()
    except Exception: gpu = False
    if not gpu: print("    --   F GPU nicht verfuegbar: GPU-Pfad NICHT geprueft (kein Urteil)")
    else:
        H, W = 300, 400; me = np.zeros((H, W), np.uint8); cv2.rectangle(me, (60, 50), (200, 220), 1, 1); cv2.line(me, (230, 40), (360, 260), 1, 1); ys, xs = np.nonzero(me)
        fe = np.zeros_like(me); fe[np.clip(ys - 3, 0, H - 1), np.clip(xs + 5, 0, W - 1)] = 1; dt = cv2.distanceTransform((fe == 0).astype(np.uint8), cv2.DIST_L2, 5)
        a_ = KKG.kosten_suche(dt, ys, xs, 4.0, 12); b_ = KKG.kosten_suche_gpu(dt, ys, xs, 4.0, 12)
        pruef(a_[2] == b_[2] and all(abs(x - y) < 1e-6 for x, y in ((a_[0], b_[0]), (a_[1], b_[1]), (a_[3], b_[3]))), f"F kosten_suche_gpu = kosten_suche ({a_} / {b_})")
        import trimesh, abweichungsfinder as AF
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        m = trimesh.creation.box(extents=(4.0, 6.0, 8.0)); m.apply_translation((0, 0, 4.0)); C = np.array([14.0, 9.0, 3.0])
        f_ = C - np.array([0, 0, 4.0]); f_ = -f_ / np.linalg.norm(f_); r_ = np.cross(f_, [0, 0, 1.0]); r_ /= np.linalg.norm(r_); Rm = np.stack([r_, np.cross(f_, r_), f_])
        cam = dict(R=Rm, k=dict(t=(-Rm @ C).tolist())); P0 = dict(W=160, H=120, f=150.0, cx=80.0, cy=60.0)
        h1, d1, n1, *_ = AF.rendern(cam, RayMeshIntersector(m), m, P0); h2, d2, n2 = KKG.rendern_gpu(cam, np.asarray(m.triangles), m, P0)
        gl = h1 & h2
        pruef((h1 != h2).mean() < 0.005 and np.nanmax(np.abs(d1[gl] - d2[gl])) < 1e-3 and np.abs(n1[gl] - n2[gl]).max() < 1e-4,
              f"F rendern_gpu = Embree-Render (Treffer ungleich {(h1 != h2).mean():.4f}, Tiefe max {np.nanmax(np.abs(d1[gl] - d2[gl])):.2e} m)")

    # E) Quelltext
    def literale(f):
        src = re.sub(r"#.*", "", inspect.getsource(f)); src = re.sub(r'"""[\s\S]*?"""', "", src)
        return sorted({x for x in re.findall(r"(?<![\w.])\d+\.\d+|(?<![\w.])\d{2,}", src) if x not in ("0.5", "1.0", "1e-9", "20")})
    lit = literale(KKG.kosten_suche) + literale(KKG.klassifizieren) + literale(KKG.schwellen)
    pruef(not lit, f"E Quelltext ohne Einzelwerte ({lit})")

print("ERGEBNIS:", "alle Pruefungen bestanden" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
