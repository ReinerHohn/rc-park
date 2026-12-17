#!/usr/bin/env python3
"""kamera_kanten_guete.py - POSENBEWERTUNG je Kamera aus der RUECKPROJEKTION des Modells gegen die Fotokanten (10.12.2026, Planschritt M1).

Anlass (Trichter je Umgang-Ecke, /media/oem/rcdaten/tmp/m1_kameras/trichter.json): fotokanten_tor.kameras_waehlen laesst nur sfm_guete.klasse 'gut'
durch. 512 Kameras haben KEINE Klasse (426 Handy-Zusatzkameras: kameras_zusatz schrieb nur n_beob; 86 kamera_verfeinern ohne SfM-Beobachtungen),
322 sind 'grob' (SfM-Reprojektion 1-2 px in Originalpixeln - eine Pixelschwelle, die Bildgroesse und Merkmalsart der Netze nicht kennt).
Darunter ALLE Handyfotos, die die Umgang-Ecken frei zeigen (je Ecke 40-132). Regel 08.12. "unbewertet = keine belegte Pose" bleibt richtig;
dieses Werkzeug LIEFERT den Beleg aus dem Foto selbst, statt die Regel zu lockern.

Mass je Kamera (CPU, Strahl-Render wie abweichungsfinder.rendern):
  Modellkanten (Umriss + innere Kanten, abweichungsfinder.modellkanten) im Arbeitsbild BREITE px; Fotokanten otsu_canny; Distanzkarte dt.
  Kosten(dx, dy) = Mittel min(dt(Modellkante + (dx, dy)), TAU) / TAU ueber alle Modellkantenpixel (gekappte Fasenentfernung, 0 = deckungsgleich).
  c0 = Kosten an der gespeicherten Pose, Suche der besten Bildverschiebung im Fenster +-SUCH_ANTEIL der langen Seite -> versatz_proz (|d| in % der
  langen Seite) und gewinn = c0 - cmin. Eine falsche Pose zeigt sich als Gewinn (Verschieben bringt Deckung); eine richtige hat das Minimum bei ~0.
  versatz_proz allein taugt nicht (flache Kostenlandschaft: Probe video_..._vf_070 'gut', versatz 2,3 % bei gewinn 0,014) - nur Bericht.
Klasse 'kanten_gut' (datengetrieben, kein Handwert): die SfM-'gut'-Kameras sind die Referenz. Schwellen = Quantil Q_REF ihrer Verteilung von
  gewinn und c0. Eine Kamera ist kanten_gut, wenn BEIDE Werte innerhalb liegen: sie ist mind. so gut wie Q_REF der belegten Kameras.
  TRENNSCHAERFE crand / c0 (crand = Kosten am Fensterrand, also einer klar falschen Lage): unter dem (1 - Q_REF)-Quantil der Referenz -> 'kanten_unscharf'
  (Modell auf dichter Fremdtextur: jede Lage deckt gleich gut, die Deckung belegt keine Pose).
  Zu wenige Modellkantenpixel (MIN_KANTEN_ANTEIL des Bilds) -> 'nicht_pruefbar' (bleibt draussen, gezaehlt) - nie still 'gut'.
GRENZE: misst die Pose GEGEN DAS MODELL. Wo das Modell falsch ist, steigt c0 fuer alle Kameras gleich (Referenz enthaelt das); ein gemeinsamer
  Lagefehler Modell+Netz bleibt unsichtbar (wie kamera_sfm_guete). Bildverschiebung misst Translation/Drehung quer zur Blickachse, nicht Massstab.
Aufruf: tools/py seg tools/kamera_kanten_guete.py modelle/<obj>/objekt.json --stl STL [--wurzel REPO] [--aus audit/kamera_kanten_guete.json]
        [--prozesse 8] [--nur nr1,nr2] [--stoer GRAD,METER]  (--stoer: Gegenprobe, Pose jeder Kamera kuenstlich gedreht/verschoben)
Leser: fotokanten_tor.kameras_waehlen (Klasse fehlt/'grob' + kanten_gut -> zugelassen, gezaehlt). Test: tools/test_kamera_kanten_guete.py.
Verwandt: tools/kamera_sfm_guete.py (SfM-Reprojektion je Foto, Klasse gut/grob/schlecht), tools/pose_vertrauen.py (Zusatzfotos: Posen zweier Laeufe), abweichungsfinder.foto_messen
  (kam_px = Kamerarauschen am Himmelsumriss), tools/strahl_gpu.py (GPU-Strahltreffer). Vorlaeufer: keiner - Zusatzkameras hatten keine Posenbewertung (Regel 08.12.)."""
import os, sys, json, glob, math, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BREITE = 960           # A Arbeitsbild (lange Seite px) - Rechenraster; Finder misst mit 1280, Posenpruefung braucht nur die groben Kanten
TAU_ANTEIL = 0.01      # B Kappung der Fasenentfernung = 1 % der langen Seite (Kanten weiter weg zaehlen als 'fehlt', nicht mehr)
SUCH_ANTEIL = 0.03     # B Suchfenster der Bildverschiebung +-3 % der langen Seite (Posenfehler > 3 % gilt ohnehin als falsch: versatz am Rand)
Q_REF = 0.9            # B Quantil der SfM-gut-Referenz: Kamera mind. so gut wie 90 % der belegten Kameras (herleitung: schwellen())
MIN_KANTEN_ANTEIL = 0.002  # B mind. 0,2 % der Bildpixel Modellkante, sonst nicht pruefbar (Nahansicht eines Steins, Briefmarke)
ZULASSBAR = (None, "grob", "ungeprueft")  # Klassen, die kanten_gut heben darf (17.12.: ungeprueft = kamera_verfeinern, vorher None); 'schlecht' (< 150 Beobachtungen oder > 2 px) bleibt draussen


def pose_kennung(k):
    """Kennung der Pose einer K-Datei (rvec, t, f_px, cx, cy, k1, rahmen_verschiebung gerundet): eine Bewertung gilt nur fuer genau diese Pose."""
    import hashlib
    w = [k.get("rvec"), k.get("t"), k.get("f_px"), k.get("cx"), k.get("cy"), k.get("k1"), k.get("rahmen_verschiebung")]
    return hashlib.sha1(json.dumps(w, default=lambda v: [round(float(x), 6) for x in np.ravel(v)]).encode()).hexdigest()[:12]


def laden(od, pfad=None):
    """Bewertung fuer fotokanten_tor.kameras_waehlen: {nr: (klasse, pose)} aus <od>/audit/kamera_kanten_guete.json (oder pfad bzw. RCPARK_KANTEN_GUETE=<datei.json>).
    {} wenn keine Datei (Verhalten wie vor M1) oder RCPARK_KANTEN_GUETE=0."""
    v = os.environ.get("RCPARK_KANTEN_GUETE", "1")
    if v == "0": return {}
    p = pfad or (v if v.endswith(".json") else os.path.join(od, "audit", "kamera_kanten_guete.json"))     # RCPARK_KANTEN_GUETE=<datei.json>: Messung von ausserhalb
    try: J = json.load(open(p))
    except Exception: return {}
    if J.get("stoerung"): return {}                                                   # Gegenprobe-Datei nie als Bewertung benutzen
    return {nr: (m.get("klasse"), m.get("pose")) for nr, m in (J.get("kameras") or {}).items()}


def frisch(pfad, stl, t0=None):
    """Gehoert die Bewertung zu DIESEM STL (Kettenstufe M1d)? -> (ok, grund). Fehlt, nicht lesbar, Gegenprobe, aelter als t0 oder anderes stl_sha1 -> nicht ok."""
    import hashlib
    if not os.path.exists(pfad): return False, "Datei fehlt"
    if t0 is not None and os.path.getmtime(pfad) < t0 - 1: return False, "nicht in diesem Lauf geschrieben"
    try: J = json.load(open(pfad))
    except Exception as e: return False, f"nicht lesbar ({type(e).__name__})"
    if J.get("stoerung"): return False, "Gegenprobe-Datei (--stoer)"
    s = hashlib.sha1(open(stl, "rb").read()).hexdigest()[:16] if os.path.exists(stl) else None
    if not s or J.get("stl_sha1") != s: return False, f"anderes STL (stl_sha1 {J.get('stl_sha1')} != {s})"
    return True, "frisch"


def kosten_suche(dt, ys, xs, tau, such):
    """Gekappte Fasenentfernung je Bildverschiebung. Grob (Schritt 2) im Fenster +-such, dann fein (Schritt 1) um das Minimum.
    Rueckgabe c0, cmin, (dx, dy), crand (mittlere Kosten am Rand des Fensters = Kosten einer klar falschen Lage). Reine Funktion (Test mit Attrappe)."""
    H, W = dt.shape
    def c(dx, dy):
        y = ys + dy; x = xs + dx; ok = (y >= 0) & (y < H) & (x >= 0) & (x < W)
        if ok.sum() < 0.5 * len(ys): return 1.0
        return float(np.minimum(dt[y[ok], x[ok]], tau).mean() / tau)
    c0 = c(0, 0); best = (c0, 0, 0); rand = []
    for dy in range(-such, such + 1, 2):
        for dx in range(-such, such + 1, 2):
            v = c(dx, dy)
            if max(abs(dx), abs(dy)) >= such - 1: rand.append(v)
            if v < best[0] - 1e-9: best = (v, dx, dy)
    _, bx, by = best
    for dy in range(by - 2, by + 3):
        for dx in range(bx - 2, bx + 3):
            if abs(dx) > such or abs(dy) > such: continue
            v = c(dx, dy)
            if v < best[0] - 1e-9: best = (v, dx, dy)
    return c0, best[0], (best[1], best[2]), float(np.mean(rand)) if rand else 1.0


def kosten_suche_gpu(dt, ys, xs, tau, such, geraet="cuda", block=64):
    """kosten_suche auf der GPU (torch, 10.12.2026 WER174 'alles auf die GPU'): alle Verschiebungen des Grobrasters auf einmal (Bloecke zu block
    Verschiebungen), Mittel in float64 wie die CPU. Gleiche Regel 'erst wenn um > 1e-9 besser' (erster Treffer in Zeilenreihenfolge). -> wie kosten_suche."""
    import torch as T
    H, W = dt.shape; D = T.from_numpy(np.ascontiguousarray(dt, np.float32)).to(geraet); Y = T.from_numpy(ys.astype(np.int64)).to(geraet); X = T.from_numpy(xs.astype(np.int64)).to(geraet)
    def kosten(sh):
        out = []
        for i in range(0, len(sh), block):
            S = T.tensor(sh[i:i + block], dtype=T.int64, device=geraet); y = Y[None, :] + S[:, 1:2]; x = X[None, :] + S[:, 0:1]
            ok = (y >= 0) & (y < H) & (x >= 0) & (x < W); v = T.clamp(D[y.clamp(0, H - 1), x.clamp(0, W - 1)], max=tau).to(T.float64)
            n = ok.sum(1); m = (v * ok).sum(1) / n.clamp(min=1) / tau
            out.append(T.where(n >= 0.5 * len(ys), m, T.ones_like(m)))
        return T.cat(out).cpu().numpy()
    c0 = float(kosten([(0, 0)])[0]); best = (c0, 0, 0)
    grob = [(dx, dy) for dy in range(-such, such + 1, 2) for dx in range(-such, such + 1, 2)]; v = kosten(grob)
    rand = [float(v[i]) for i, (dx, dy) in enumerate(grob) if max(abs(dx), abs(dy)) >= such - 1]
    for (dx, dy), w in zip(grob, v):
        if w < best[0] - 1e-9: best = (float(w), dx, dy)
    _, bx, by = best
    fein = [(dx, dy) for dy in range(by - 2, by + 3) for dx in range(bx - 2, bx + 3) if abs(dx) <= such and abs(dy) <= such]
    for (dx, dy), w in zip(fein, kosten(fein)):
        if w < best[0] - 1e-9: best = (float(w), dx, dy)
    return c0, best[0], (best[1], best[2]), float(np.mean(rand)) if rand else 1.0


def rendern_gpu(cam, tri, mesh, P0, geraet="cuda"):
    """Wie abweichungsfinder.rendern (Strahlen fotokanten_tor.strahlen, Tiefe = Ebenenabstand des getroffenen Dreiecks, Normale zur Kamera), aber ganz auf der
    GPU: Strahlen und Nachrechnung in torch float64, erster Treffer je Strahl mit tools/strahl_gpu.erster_treffer (Triton) statt Embree. tri = mesh.triangles.
    Abweichung zu Embree nur bei Strahlen genau auf Dreieckskanten (strahl_gpu); Messung 10.12.: c0/cmin <= 6e-4, Versatz gleich (32 Kameras)."""
    import torch as T, strahl_gpu as SG
    k = cam["k"]; W, H = P0["W"], P0["H"]
    key = ("gpu", id(mesh))
    if key not in _G:
        _G[key] = (T.from_numpy(np.asarray(mesh.face_normals, np.float64)).to(geraet), T.from_numpy(np.ascontiguousarray(tri[:, 0], np.float64)).to(geraet))
    Fn, V0 = _G[key]
    R = T.from_numpy(np.asarray(cam["R"], np.float64)).to(geraet); t = T.tensor(np.array(k["t"], float), dtype=T.float64, device=geraet)
    u = T.arange(W, dtype=T.float64, device=geraet) + 0.5; v = T.arange(H, dtype=T.float64, device=geraet) + 0.5
    vv, uu = T.meshgrid(v, u, indexing="ij")
    Dc = T.stack([(uu - P0["cx"]) / P0["f"], (vv - P0["cy"]) / P0["f"], T.ones_like(uu)], -1).reshape(-1, 3)
    D = Dc @ R; D = D / T.linalg.norm(D, dim=1, keepdim=True); C = -(R.T @ t)
    fid = SG.erster_treffer(C.cpu().numpy(), D.to(T.float32), tri, geraet=geraet).to(T.int64); hit = fid >= 0
    fh = fid[hit]; nn = Fn[fh]; den = (D[hit] * nn).sum(1); den = T.where(den.abs() < 1e-9, T.full_like(den, 1e-9), den)
    tw = ((V0[fh] - C[None]) * nn).sum(1) / den; dcz = Dc[hit]
    depth = T.full((H * W,), float("nan"), dtype=T.float32, device=geraet); depth[hit] = (tw * dcz[:, 2] / T.linalg.norm(dcz, dim=1)).to(T.float32)
    nrm = T.zeros((H * W, 3), dtype=T.float32, device=geraet); nrm[hit] = (nn * -T.sign(den)[:, None]).to(T.float32)
    return hit.reshape(H, W).cpu().numpy(), depth.reshape(H, W).cpu().numpy(), nrm.reshape(H, W, 3).cpu().numpy()


def schwellen(werte, q=Q_REF):
    """Schwellen aus der Referenz (Liste von dicts mit c0, cmin). None, wenn < 20 Referenzkameras (kein Urteil ohne Beleg)."""
    v = [w for w in werte if w.get("c0") is not None]
    if len(v) < 20: return None
    tr = [w["crand"] / max(w["c0"], 1e-6) for w in v if w.get("crand") is not None]
    return dict(gewinn=round(float(np.quantile([w["c0"] - w["cmin"] for w in v], q)), 4), c0=round(float(np.quantile([w["c0"] for w in v], q)), 4),
                trenn=round(float(np.quantile(tr, 1 - q)), 4) if len(tr) >= 20 else None, n_ref=len(v), q=q, herkunft="C gemessen: Quantil der Kameras mit sfm_guete.klasse 'gut' (kamera_kanten_guete.schwellen)")


def klassifizieren(m, s):
    if m.get("c0") is None: return "nicht_pruefbar"
    if s is None: return "ohne_referenz"
    # TRENNSCHAERFE (10.12., Kontaktbogen IMG_20261126_163416_1: Modell auf dichter Fremdtextur, c0 klein, aber jede Lage gleich gut): crand / c0 mind. wie
    # das (1 - q)-Quantil der Referenz - sonst sagt die Deckung nichts ueber die Pose
    if s.get("trenn") is not None and m.get("crand") is not None and m["crand"] / max(m["c0"], 1e-6) < s["trenn"]: return "kanten_unscharf"
    return "kanten_gut" if (m["c0"] - m["cmin"] <= s["gewinn"] and m["c0"] <= s["c0"]) else "kanten_schlecht"


def art(nr):
    return "video" if ("__vf_" in nr or "video" in nr) else "eigen" if nr.startswith("eigen") else "netz" if nr.startswith(("commons", "online", "netz")) \
        else "zusatz" if not nr[:1].isdigit() else "sfm"


def kameras_alle(od, root, obj):
    """ALLE K-Dateien mit Pose und Foto (ohne Klassenfilter) - gleiche Fotosuche wie fotokanten_tor.kameras_waehlen. ohne = ohne Foto ODER ohne Bildgroesse/f_px."""
    import cv2, pfade
    L, ohne = [], []
    for kp in sorted(glob.glob(os.path.join(od, "messprotokoll", "K-*.json"))):
        try: k = json.load(open(kp)).get("kamera")
        except Exception: continue
        if not k or "rvec" not in k: continue
        nr = os.path.basename(kp)[2:-5]
        if not k.get("bild") or not k.get("f_px"): ohne.append(nr); continue           # kamera_verfeinern: ohne Bildgroesse - Finder kann sie ohnehin nicht rendern
        fd = os.path.join(root, obj["fotos_dir"])
        fp = glob.glob(os.path.join(fd, nr + "_*")) or glob.glob(os.path.join(fd, nr + ".*")) or pfade.foto_aus_k(k)
        if not fp: ohne.append(nr); continue
        R, _ = cv2.Rodrigues(np.array(k["rvec"], float))
        L.append(dict(nr=nr, k=k, foto=fp[0], R=R, C=-R.T @ np.array(k["t"], float), sfm_klasse=__import__("kamera_sfm_guete").klasse(k)))
    return L, ohne


_G = {}
_G_PROZ = [1]
VRAM_MB = 1500         # A VRAM-Budget aller GPU-Prozesse zusammen (Auftrag: <= 1500 MiB neben der Kurzkette) = tools/gpu_budget.txt
PROZ_MB = 500          # C VRAM je GPU-Prozess: Spitze 416 MiB gemessen (3 Prozesse, 10.12. WER174) + 20 % wie gpu_budget.txt -> Prozesse = Budget // PROZ_MB


def geraet_args(env):
    """GPU-BUCHUNG DER KETTENSTUFE (M1d 10.12.2026): Geraet/Prozesse aus der VRAM-Buchung des Kettenjobs (RCPARK_GPU_MB, tools/job_start.sh).
    Budget = min(VRAM_MB, Buchung) im Job, ausserhalb eines Jobs VRAM_MB (gpu_budget.txt). Budget < PROZ_MB -> CPU (Embree, 0 MiB), laut. -> (args, zeile)."""
    b = VRAM_MB
    if env.get("RCPARK_JOB"):
        g = int(env.get("RCPARK_GPU_MB") or 0)
        b = min(VRAM_MB, g) if g > 0 else VRAM_MB
    n = b // PROZ_MB
    if n < 1:
        return ["--geraet", "cpu"], f"KANTENBELEG AUF CPU: VRAM-Buchung {b} MiB < {PROZ_MB} MiB je GPU-Prozess (Embree, ~1,6x langsamer)"
    return ["--geraet", "cuda", "--prozesse_gpu", str(n), "--vram_mb", str(b)], f"KANTENBELEG GPU: {n} Prozesse, VRAM {b} MiB"


def _init(stl, objp, stoer, geraet="cpu"):
    import aenderung_foto_tor as AT
    obj = json.load(open(objp)); m, off = AT.mesh_laden(stl, obj); _G.update(mesh=m, rays={}, stoer=stoer, geraet=geraet)
    if geraet != "cpu":
        import torch
        torch.cuda.set_per_process_memory_fraction(min(1.0, VRAM_MB * 2 ** 20 / max(1, _G_PROZ[0]) / torch.cuda.get_device_properties(0).total_memory))


def _init_gpu(stl, objp, stoer, geraet, n, vram=None):
    global VRAM_MB
    if vram: VRAM_MB = vram
    _G_PROZ[0] = n; _init(stl, objp, stoer, geraet)


def _stoeren(cam, grad, meter, nr):
    """Gegenprobe: Pose kuenstlich verfaelschen (Drehung grad um eine zufaellige Achse, Standort meter quer) - deterministisch je Name."""
    import cv2
    import zlib
    rng = np.random.default_rng(zlib.crc32(nr.encode())); ax = rng.normal(size=3); ax /= np.linalg.norm(ax)
    dR, _ = cv2.Rodrigues(ax * math.radians(grad)); R = dR @ cam["R"]; C = cam["C"] + meter * np.cross(ax, [0, 0, 1.0]) / max(1e-9, np.linalg.norm(np.cross(ax, [0, 0, 1.0])))
    k = dict(cam["k"]); k["rvec"] = cv2.Rodrigues(R)[0].ravel().tolist(); k["t"] = (-R @ C).tolist()
    return dict(cam, k=k, R=R, C=C)


def messen(cam):
    import cv2, abweichungsfinder as AF, fotokanten_tor as FK
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    if _G.get("stoer"): cam = _stoeren(cam, _G["stoer"][0], _G["stoer"][1], cam["nr"])
    out = dict(nr=cam["nr"], art=art(cam["nr"]), sfm_klasse=cam["sfm_klasse"], pose=pose_kennung(cam["k"]))
    try:
        rv = tuple(np.round(np.asarray(cam["k"].get("rahmen_verschiebung") or [0, 0, 0], float), 6))
        gpu = _G.get("geraet", "cpu") != "cpu"
        if rv not in _G["rays"]:
            m_ = _G["mesh"].copy(); m_.apply_translation(np.asarray(rv))
            _G["rays"][rv] = (None if gpu else RayMeshIntersector(m_), m_, np.asarray(m_.triangles, np.float64))
        ray, mesh, tri = _G["rays"][rv]
        im, P0 = AF.foto_arbeit(cam, BREITE)
        if im is None: out["grund"] = "Foto nicht lesbar"; return out
        if gpu: hit, depth, nrm = rendern_gpu(cam, tri, mesh, P0, _G["geraet"])
        else: hit, depth, nrm, cosv, R, t, C = AF.rendern(cam, ray, mesh, P0)
        ms, mi, mw = AF.modellkanten(hit, depth, nrm)
        W, H = P0["W"], P0["H"]; rb = max(4, int(0.012 * max(W, H)))
        me = ms | mi; me[:rb, :] = me[-rb:, :] = False; me[:, :rb] = me[:, -rb:] = False
        out["kanten_anteil"] = round(float(me.mean()), 5); out["modell_anteil"] = round(float(hit.mean()), 4)
        if me.mean() < MIN_KANTEN_ANTEIL: out["grund"] = "zu wenig Modellkante im Bild"; return out
        gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); fe = FK.otsu_canny(gray)
        dt = cv2.distanceTransform((~fe).astype(np.uint8), cv2.DIST_L2, 5)
        ys, xs = np.nonzero(me)
        if len(ys) > 40000: s_ = np.random.default_rng(0).choice(len(ys), 40000, replace=False); ys, xs = ys[s_], xs[s_]
        L = max(W, H); tau = TAU_ANTEIL * L; such = max(2, int(round(SUCH_ANTEIL * L)))
        c0, cmin, (dx, dy), crand = (kosten_suche_gpu(dt, ys, xs, tau, such, _G["geraet"]) if gpu else kosten_suche(dt, ys, xs, tau, such))
        out.update(c0=round(c0, 4), cmin=round(cmin, 4), crand=round(crand, 4), dx=dx, dy=dy, versatz_proz=round(100.0 * math.hypot(dx, dy) / L, 3), am_rand=bool(max(abs(dx), abs(dy)) >= such - 1))
    except Exception as e:
        out["grund"] = f"Fehler {type(e).__name__}: {e}"
    return out


def main():
    global VRAM_MB
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl", required=True); ap.add_argument("--wurzel"); ap.add_argument("--aus")
    ap.add_argument("--prozesse", type=int, default=8); ap.add_argument("--nur"); ap.add_argument("--stoer")
    ap.add_argument("--prozesse_gpu", type=int, default=3)
    ap.add_argument("--vram_mb", type=int, default=VRAM_MB, help="VRAM-Budget aller GPU-Prozesse zusammen (Kettenstufe: geraet_args nach RCPARK_GPU_MB)")
    ap.add_argument("--geraet", default="cuda", help="cuda (Standard: Strahl-Render strahl_gpu + Verschiebungssuche torch) | cpu (Embree + numpy, Pool --prozesse)")
    a = ap.parse_args()
    objp = os.path.abspath(a.objekt); od = os.path.dirname(objp); obj = json.load(open(objp))
    root = a.wurzel or os.path.abspath(os.path.join(od, "..", ".."))
    kams, ohne = kameras_alle(od, root, obj)
    if a.nur: s_ = set(a.nur.split(",")); kams = [c for c in kams if c["nr"] in s_]
    stoer = tuple(float(x) for x in a.stoer.split(",")) if a.stoer else None
    print(f"kamera_kanten_guete: {len(kams)} Kameras mit Foto (ohne Foto/Bildgroesse {len(ohne)}), Prozesse {a.prozesse}{', STOERUNG ' + a.stoer if stoer else ''}", flush=True)
    import time; t0 = time.time(); M = []
    VRAM_MB = min(VRAM_MB, a.vram_mb) if a.vram_mb > 0 else VRAM_MB                 # spawn-Kinder importieren neu: Budget per initargs (_init_gpu)
    if a.geraet != "cpu":
        # GPU: Strahl-Render (strahl_gpu) + Verschiebungssuche (torch) je Foto; Foto lesen/Kanten bleiben CPU -> a.prozesse_gpu Prozesse (spawn, eigener
        # CUDA-Kontext ~0,2-0,5 GB je Prozess) ueberlappen CPU- und GPU-Anteil. VRAM-Anteil je Prozess = VRAM_MB / Prozesse.
        import multiprocessing as mp
        _G_PROZ[0] = a.prozesse_gpu
        with mp.get_context("spawn").Pool(a.prozesse_gpu, initializer=_init_gpu, initargs=(a.stl, objp, stoer, a.geraet, a.prozesse_gpu, VRAM_MB)) as p:
            for i, r in enumerate(p.imap(messen, kams, chunksize=4)):
                M.append(r)
                if (i + 1) % 100 == 0: print(f"  {i + 1}/{len(kams)}", flush=True)
    else:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(a.prozesse, initializer=_init, initargs=(a.stl, objp, stoer, "cpu")) as p:
            for i, r in enumerate(p.imap(messen, kams, chunksize=4)):
                M.append(r)
                if (i + 1) % 100 == 0: print(f"  {i + 1}/{len(kams)}", flush=True)
    print(f"Rechenzeit {time.time() - t0:.1f} s ({a.geraet})", flush=True)
    nf = sum(1 for m in M if str(m.get("grund", "")).startswith("Fehler"))
    if nf: print(f"WARNUNG kamera_kanten_guete: {nf} von {len(M)} Kameras mit Fehler (z. B. {next(m['grund'] for m in M if str(m.get('grund', '')).startswith('Fehler'))[:160]})", file=sys.stderr, flush=True)
    if M and nf == len(M): print("ABBRUCH: alle Kameras mit Fehler (GPU fehlt? --geraet cpu)", file=sys.stderr); sys.exit(2)
    s = schwellen([m for m in M if m["sfm_klasse"] == "gut"])
    import collections
    for m in M: m["klasse"] = klassifizieren(m, s)
    zaehl = collections.Counter((str(m["sfm_klasse"]), m["klasse"]) for m in M)
    import hashlib
    erg = dict(werkzeug="kamera_kanten_guete.py", geraet=a.geraet, stl=os.path.abspath(a.stl), stl_sha1=hashlib.sha1(open(a.stl, "rb").read()).hexdigest()[:16], stoerung=a.stoer, breite=BREITE, tau_anteil=TAU_ANTEIL, such_anteil=SUCH_ANTEIL,
               schwellen=s, schwellen_herleitung=dict(gewinn=s and s["herkunft"], c0=s and s["herkunft"]), zulassbar=[str(x) for x in ZULASSBAR],
               n=len(M), ohne_foto=len(ohne), zaehlung={f"{k[0]}|{k[1]}": v for k, v in sorted(zaehl.items())}, kameras={m["nr"]: m for m in M})
    aus = a.aus or os.path.join(od, "audit", "kamera_kanten_guete.json")
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True); json.dump(erg, open(aus, "w"), indent=0, ensure_ascii=False)
    print("Schwellen:", s); [print(f"  sfm {k[0]:9s} -> {k[1]:16s} {v}") for k, v in sorted(zaehl.items())]
    print("geschrieben:", aus)


if __name__ == "__main__":
    main()
