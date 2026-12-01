#!/usr/bin/env python3
"""fenster_fit_ab.py - A/B Fotokanten-Quelle fuer den Baustein-Fit: Canny (heute, wie foto_diff) gegen DeepLSD (MIT), Rechteck der Fensteroeffnung
(4 Parameter auf der Wandebene) ueber alle kalibrierten Fotos einer Zone. Messplan: MESSPLAN.md (gleicher Ordner, Skill versuch-messen, 30.11.2026).
GESTALT NUR AUS FOTOKANTEN: beide Arme fitten nur gegen Fotokanten; V3 (Handmodell) ist nur Referenz.

Aufruf (venv-seg; DeepLSD aus venv-limap per --deeplsd_pfad, dessen cv2 ist mit numpy 2 kaputt):
  python fenster_fit_ab.py --zone fenster_f01 --dv /media/oem/rcdaten/tmp/turm_vektor_1130/dv3 --stl <frame-stl> --aus <ordner>
     [--deeplsd_pfad DIR --gewichte deeplsd_md.tar] [--ref_stl teile/v3/fenster_f01.stl]
Ausgaben: <aus>/ergebnis.json, <aus>/bilder/<foto>_<arm>.jpg (Kanten + Startkasten + Fit), Zeilen auf stdout.
"""
import sys, os, json, glob, argparse, time
import numpy as np, cv2, trimesh

HIER = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(os.path.dirname(HIER)); sys.path.insert(0, TOOLS)
R0 = "/home/oem/git/rc-park"
OBJP = os.path.join(R0, "modelle", "schwabentor-1122", "objekt.json")
FACHER = 12; FACH_TOL = np.radians(20.0); KAPPE_PX = 8.0; PROBE_M = 0.02


# ------------------------------------------------------------------ Geometrie
def welt(geo, u, z, w=0.0):
    o, d, n = (np.asarray(geo[k], float) for k in ("o", "d", "n"))
    xy = o[None] + np.asarray(u, float)[:, None] * d[None] + w * n[None]
    return np.c_[xy, np.asarray(z, float)]


def projizieren(P, cam):
    X = (np.asarray(cam["R"]) @ (P + np.asarray(cam["tr"])).T).T + np.asarray(cam["t"])
    z = X[:, 2]; u = cam["f"] * X[:, 0] / z + cam["cx"] - cam["x0"]; v = cam["f"] * X[:, 1] / z + cam["cy"] - cam["y0"]
    return np.c_[u, v], z


def rechteck_proben(p):
    """Kantenproben (u, z, Richtung im Fassadenrahmen: 0 = waagerecht, 1 = senkrecht) alle PROBE_M."""
    ul, ur, zu, zo = p; out = []
    for z_ in (zu, zo):
        uu = np.arange(ul, ur + 1e-9, PROBE_M); out += [(u_, z_, 0) for u_ in uu]
    for u_ in (ul, ur):
        zz = np.arange(zu, zo + 1e-9, PROBE_M); out += [(u_, z_, 1) for z_ in zz]
    return np.asarray(out, float)


# ------------------------------------------------------------------ Phase 1: Kameras + Ausschnitte
def ausschnitte(zone, geo, fotos, stl, aus):
    import teil_fotoform as TF, fehlteile_finden as FF, foto_diff as FD
    obj = json.load(open(OBJP)); C = {}
    rand = 0.6
    ecken = welt(geo, [geo["u0"] - rand, geo["u1"] + rand, geo["u1"] + rand, geo["u0"] - rand], [geo["z0"] - rand, geo["z0"] - rand, geo["z1"] + rand, geo["z1"] + rand])
    for nr in fotos:
        kp = FF.k_datei(OBJP, obj, R0, nr)
        if not kp: continue
        K = json.load(open(kp)); kk = K["kamera"]
        b = glob.glob(os.path.join(R0, obj["fotos_dir"], nr + ".*")) or glob.glob(os.path.join(R0, obj["fotos_dir"], nr + "_*")) or __import__("pfade").foto_aus_k(kk)
        if not b: continue
        im0, K = FD.foto_skalieren(cv2.imread(b[0]), K); kk = K["kamera"]; H, W = im0.shape[:2]
        R, t, f, _, _ = FF.kamera_laden(K, obj, nr, R0, W, H); cx, cy = float(kk.get("cx", W / 2)), float(kk.get("cy", H / 2))
        tr = TF.rahmen(stl, obj, kk); ent = FF.foto_entzerren(im0, kk)[0]
        cam = dict(R=np.asarray(R, float).tolist(), t=np.asarray(t, float).ravel().tolist(), f=float(f), cx=cx, cy=cy, tr=np.asarray(tr, float).tolist(), x0=0, y0=0)
        uv, zc = projizieren(ecken, cam)
        if (zc <= 1).any(): continue
        x0, y0 = int(max(0, np.floor(uv[:, 0].min()))), int(max(0, np.floor(uv[:, 1].min()))); x1, y1 = int(min(W, np.ceil(uv[:, 0].max()))), int(min(H, np.ceil(uv[:, 1].max())))
        if x1 - x0 < 40 or y1 - y0 < 40: continue
        cam.update(x0=x0, y0=y0, tiefe=float(np.median(zc)))
        cv2.imwrite(os.path.join(aus, "crop", nr + ".png"), ent[y0:y1, x0:x1]); C[nr] = cam
    return C


# ------------------------------------------------------------------ Kantenfelder (richtungsgetrennt)
DT_MAX = 80.0
def felder_aus_kanten(maske, winkel, shape):
    """maske bool (h,w), winkel (h,w) Kantenrichtung in [0, pi). -> Array (FACHER, h, w) Distanzfelder in px (bis DT_MAX; Kappung metrisch je Foto in kosten)."""
    F = np.empty((FACHER,) + shape, np.float32)
    for k in range(FACHER):
        a = k * np.pi / FACHER; dd = np.abs((winkel - a + np.pi / 2) % np.pi - np.pi / 2)
        m = maske & (dd < FACH_TOL)
        F[k] = np.minimum(cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 5), DT_MAX)
    return F


def canny_felder(gray, cam):
    sig = max(0.7, 0.07 * cam["f"] / cam["tiefe"])          # ~7 cm Glaettung wie foto_diff (ANNAHME: fester Wert statt dmed-Regel)
    g = cv2.GaussianBlur(gray, (0, 0), sig); e = cv2.Canny(g, 12, 36) > 0
    gx = cv2.Sobel(g.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g.astype(np.float32), cv2.CV_32F, 0, 1, ksize=3)
    win = (np.arctan2(gy, gx) + np.pi / 2) % np.pi               # Kante senkrecht zum Gradienten
    return felder_aus_kanten(e, win, gray.shape), e


_DL = {}
def deeplsd_felder(gray, cam, pfad, gewichte):
    import torch
    if "m" not in _DL:
        sys.path.append(pfad); from deeplsd.models.deeplsd_inference import DeepLSD
        conf = {"detect_lines": True, "line_detection_params": {"merge": False, "filtering": True, "grad_thresh": 3, "grad_nfa": True}}
        ck = torch.load(gewichte, map_location="cpu", weights_only=False); m = DeepLSD(conf); m.load_state_dict(ck["model"]); _DL["m"] = m.cuda().eval()
    with torch.no_grad():
        L = _DL["m"]({"image": torch.tensor(gray, dtype=torch.float, device="cuda")[None, None] / 255.})["lines"][0]
    e = np.zeros(gray.shape, np.uint8); win = np.zeros(gray.shape, np.float32)
    for (xa, ya), (xb, yb) in L:
        a = np.arctan2(yb - ya, xb - xa) % np.pi; m_ = np.zeros(gray.shape, np.uint8)
        cv2.line(m_, (int(round(xa)), int(round(ya))), (int(round(xb)), int(round(yb))), 1, 1); e |= m_; win[m_ > 0] = a
    return felder_aus_kanten(e > 0, win, gray.shape), e > 0


# ------------------------------------------------------------------ Kosten + Fit
KAPPE_M = 0.03
def richtung_fach(geo, cam, Pu, Pz, art):
    """Bildposition und Facher-Index der Rechteckkante an jeder Probe."""
    du = np.where(art == 0, 0.01, 0.0); dz = np.where(art == 1, 0.01, 0.0)
    a, _ = projizieren(welt(geo, Pu, Pz), cam); b, _ = projizieren(welt(geo, Pu + du, Pz + dz), cam)
    w = np.arctan2(b[:, 1] - a[:, 1], b[:, 0] - a[:, 0]) % np.pi
    return a, np.round(w / (np.pi / FACHER)).astype(int) % FACHER


def kosten_je_foto(p, geo, FE, w=0.0):
    """{foto: (kosten 0..1, Anteil Proben im Bild)}; Kappe metrisch KAPPE_M x f / Tiefe."""
    S = rechteck_proben(p); g = geo if w == 0 else dict(geo, o=(np.asarray(geo["o"]) + w * np.asarray(geo["n"])).tolist()); out = {}
    for nr, (cam, F) in FE.items():
        uv, fa = richtung_fach(g, cam, S[:, 0], S[:, 1], S[:, 2]); _, h, wd = F.shape
        drin = (uv[:, 0] >= 0) & (uv[:, 0] < wd - 0.5) & (uv[:, 1] >= 0) & (uv[:, 1] < h - 0.5)
        ix = np.clip(np.round(uv[:, 0]).astype(int), 0, wd - 1); iy = np.clip(np.round(uv[:, 1]).astype(int), 0, h - 1)
        kap = max(1.5, KAPPE_M * cam["f"] / cam["tiefe"]); c = np.minimum(F[fa, iy, ix], kap) / kap; c[~drin] = 1.0
        out[nr] = (float(c.mean()), float(drin.mean()))
    return out


def kosten(p, geo, FE, w=0.0):
    K = kosten_je_foto(p, geo, FE, w); v = [c for c, a in K.values() if a >= 0.5]
    return float(np.mean(v)) if v else 1.0


def fitten(p0, geo, FE, weite=0.30):
    p = np.asarray(p0, float); best = kosten(p, geo, FE)
    for schritt, wt in ((0.02, weite), (0.005, 0.03)):
        besser = True
        while besser:
            besser = False
            for i in range(4):
                for s in np.arange(-wt, wt + 1e-9, schritt):
                    q = p.copy(); q[i] += s
                    if q[1] - q[0] < 0.2 or q[3] - q[2] < 0.2 or np.abs(q - p0).max() > weite + 1e-9: continue
                    c = kosten(q, geo, FE)
                    if c < best - 1e-6: best, p, besser = c, q, True
    return p, best


# ------------------------------------------------------------------ Referenz V3
def v3_rechteck(stl_teil, geo, fk=0.087):
    m = trimesh.load(stl_teil, force="mesh"); P, _ = trimesh.sample.sample_surface(m, 400000, seed=0); P = np.asarray(P) * fk
    o, d, n = (np.asarray(geo[k], float) for k in ("o", "d", "n"))
    u = (P[:, :2] - o) @ d; w = (P[:, :2] - o) @ n; z = P[:, 2]
    c = 0.01; U = np.round((u - geo["u0"] + 0.5) / c).astype(int); Z = np.round((z - geo["z0"] + 0.5) / c).astype(int)
    nu, nz = U.max() + 1, Z.max() + 1; G = np.full((nz, nu), -np.inf)
    np.maximum.at(G, (Z, U), w)
    h_, b_ = np.histogram(w, bins=120); vorne = float(b_[np.argmax(h_)] + 0.5 * (b_[1] - b_[0]))    # Wandflaeche = haeufigste Tiefe
    tief = (G < vorne - 0.10) | ~np.isfinite(G)                                                   # Ruecksprung ODER Loch (keine Flaeche)
    rz = slice(int(round(0.5 / c)), int(round((geo["z1"] - geo["z0"] + 0.5) / c))); ru = slice(int(round(0.5 / c)), int(round((geo["u1"] - geo["u0"] + 0.5) / c)))
    innen = np.zeros_like(tief); innen[rz, ru] = True; tief &= innen                                # nur im Zonenkasten (Rand ausserhalb = leer)
    k, lab = cv2.connectedComponents(tief.astype(np.uint8), 4)
    cu, cz = int(round((0.5 * (geo["u0"] + geo["u1"]) - geo["u0"] + 0.5) / c)), int(round((0.5 * (geo["z0"] + geo["z1"]) - geo["z0"] + 0.5) / c))
    l = lab[cz, cu] if 0 <= cz < nz and 0 <= cu < nu else 0
    if l == 0:
        ids, cnt = np.unique(lab[lab > 0], return_counts=True); l = ids[np.argmax(cnt)] if len(ids) else 0
    if l == 0: return None, dict(vorne_w=float(vorne))
    zz, uu = np.nonzero(lab == l)
    return [uu.min() * c + geo["u0"] - 0.5, (uu.max() + 1) * c + geo["u0"] - 0.5, zz.min() * c + geo["z0"] - 0.5, (zz.max() + 1) * c + geo["z0"] - 0.5], dict(vorne_w=float(vorne), zellen=int(len(zz)))


def bild(gray, e, cam, geo, p0, pf, ziel):
    ov = cv2.cvtColor(gray // 2, cv2.COLOR_GRAY2BGR); ov[e] = (0, 200, 255)
    for p, col in ((p0, (255, 80, 80)), (pf, (0, 255, 0))):
        S = welt(geo, [p[0], p[1], p[1], p[0], p[0]], [p[2], p[2], p[3], p[3], p[2]]); uv, _ = projizieren(S, cam)
        cv2.polylines(ov, [np.round(uv).astype(np.int32)], False, col, 1)
    cv2.imwrite(ziel, ov)


def arm_messen(arm, ARME, nrs, hold, geo, p0, ref, aus, G):
    D = ARME[arm]; FE = {nr: (D[nr][0], D[nr][1]) for nr in nrs if nr not in hold}
    pf, c = fitten(p0, geo, FE); r = dict(fit=np.round(pf, 4).tolist(), kosten=round(c, 4), kosten_start=round(kosten(p0, geo, FE), 4), fotos_fit=len(FE))
    r["am_suchrand"] = bool(np.abs(pf - np.asarray(p0)).max() > 0.30 - 0.006)
    r["holdout"] = {a2: round(kosten(pf, geo, {nr: (ARME[a2][nr][0], ARME[a2][nr][1]) for nr in hold}), 4) for a2 in ARME}   # HAUPTMASS: in beiden Feldern
    if ref:
        r["abw_v3"] = dict(breite=round((pf[1] - pf[0]) - (ref[1] - ref[0]), 3), hoehe=round((pf[3] - pf[2]) - (ref[3] - ref[2]), 3),
                           mitte_u=round(0.5 * (pf[0] + pf[1] - ref[0] - ref[1]), 3), mitte_z=round(0.5 * (pf[2] + pf[3] - ref[2] - ref[3]), 3),
                           kanten_summe=round(float(np.abs(np.asarray(pf) - np.asarray(ref)).sum()), 3))
    rng = np.random.default_rng(0); fl = list(FE); B = []
    for _ in range(100):                                         # Bootstrap ueber Fotos
        zg = rng.choice(len(fl), len(fl), replace=True); FB = {f"{fl[k]}#{i}": FE[fl[k]] for i, k in enumerate(zg)}
        B.append(fitten(pf, geo, FB, weite=0.10)[0])
    B = np.asarray(B); lo, hi = np.percentile(B, 5, 0), np.percentile(B, 95, 0)
    r["boot90"] = [[round(float(a_), 3), round(float(b_), 3)] for a_, b_ in zip(lo, hi)]; r["boot90_breite_mittel"] = round(float((hi - lo).mean()), 4)
    starts = [np.asarray(p0) + np.asarray(s) for s in ([0.1, 0.1, 0, 0], [-0.1, -0.1, 0, 0], [0, 0, 0.1, 0.1], [0, 0, -0.1, -0.1], [-0.15, 0.15, -0.15, 0.15], [0.1, -0.1, 0.1, -0.1], [0.15, 0.15, 0.15, 0.15], [-0.15, -0.15, -0.15, -0.15])]
    ziele = [fitten(s, geo, FE)[0] for s in starts]
    r["einzug"] = round(float(np.mean([np.abs(z_ - pf).max() < 0.01 for z_ in ziele])), 3); r["einzug_max_abw"] = round(float(max(np.abs(z_ - pf).max() for z_ in ziele)), 3)
    gw = pf + np.array([-0.15, 0.15, -0.15, 0.15]); br = pf[1] - pf[0]; sv = pf + np.array([br, br, 0, 0])
    r["kontrolle"] = dict(gewaende_groesser=round(kosten(gw, geo, FE), 4), seitlich=round(kosten(sv, geo, FE), 4), wand_plus_05=round(kosten(pf, geo, FE, w=0.5), 4))
    rot = {}
    for i in range(len(fl)):
        a_, b_ = fl[i], fl[(i + 1) % len(fl)]
        rot[a_] = (dict(FE[b_][0], tiefe=FE[a_][0]["tiefe"]), FE[a_][1])   # Kamera eines anderen Fotos auf diesem Kantenfeld (Proben ausserhalb zaehlen als 1)
    r["null_falsche_kamera"] = dict(n=len(rot), kosten=round(kosten(pf, geo, rot), 4) if rot else None, faktor=round(kosten(pf, geo, rot) / max(c, 1e-6), 2) if rot else None)
    for nr in nrs: bild(G[nr], D[nr][2], D[nr][0], geo, p0, pf, os.path.join(aus, "bilder", f"{nr}_{arm}.jpg"))
    return r


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--zone", default="fenster_f01"); ap.add_argument("--dv", required=True); ap.add_argument("--stl", required=True)
    ap.add_argument("--aus", required=True); ap.add_argument("--deeplsd_pfad", default="/media/oem/rcdaten/tmp/kanten_fit_ab_1130/pfad")
    ap.add_argument("--gewichte", default="/media/oem/rcdaten/tmp/limap_agent/gewichte/line2d/DeepLSD/deeplsd_md.tar"); ap.add_argument("--ref_stl")
    ap.add_argument("--modell", default="v3", help="Modell im dv-Ergebnis, dessen gewertete Fotos genommen werden")
    a = ap.parse_args(); os.makedirs(os.path.join(a.aus, "crop"), exist_ok=True); os.makedirs(os.path.join(a.aus, "bilder"), exist_ok=True)
    Z = json.load(open(os.path.join(a.dv, "zonen.json")))["zonen"][a.zone]; geo = Z["geo"]
    E = json.load(open(os.path.join(a.dv, "ergebnis.json")))["zonen"][a.zone]; fotos = list(E["modelle"][a.modell]["f1_je_foto"])
    t0 = time.time(); C = ausschnitte(a.zone, geo, fotos, a.stl, a.aus); print(f"{len(C)} von {len(fotos)} Fotos mit Ausschnitt ({time.time() - t0:.0f} s)", flush=True)
    G = {nr: cv2.imread(os.path.join(a.aus, "crop", nr + ".png"), cv2.IMREAD_GRAYSCALE) for nr in C}
    ARME = {}
    t0 = time.time(); ARME["canny"] = {nr: (C[nr],) + canny_felder(G[nr], C[nr]) for nr in C}; tc = time.time() - t0
    t0 = time.time(); ARME["deeplsd"] = {nr: (C[nr],) + deeplsd_felder(G[nr], C[nr], a.deeplsd_pfad, a.gewichte) for nr in C}; td_ = time.time() - t0
    um, zm = 0.5 * (geo["u0"] + geo["u1"]), 0.5 * (geo["z0"] + geo["z1"]); p0 = [um - 0.4, um + 0.4, zm - 0.6, zm + 0.6]   # neutraler Start 0,8 x 1,2 m
    ref, ref_info = v3_rechteck(a.ref_stl, geo) if a.ref_stl else (None, {})
    nrs = list(C); hold = nrs[::5]
    out = dict(zone=a.zone, geo=geo, fotos=nrs, holdout=hold, start=p0, v3=ref, v3_info=ref_info, zeit_felder_s=dict(canny=round(tc, 1), deeplsd=round(td_, 1)), arme={})
    print(f"V3-Referenz Rechteck {np.round(ref, 3).tolist() if ref else None} {ref_info}; Holdout {hold}", flush=True)
    for arm in ARME:
        r = arm_messen(arm, ARME, nrs, hold, geo, p0, ref, a.aus, G); out["arme"][arm] = r
        print(f"{arm}: fit {r['fit']} Kosten {r['kosten']} (Start {r['kosten_start']}, Rand {r['am_suchrand']}) | HOLDOUT {r['holdout']} | V3-Abw {r.get('abw_v3')} | "
              f"Boot90 {r['boot90']} | Einzug {r['einzug']} (max {r['einzug_max_abw']} m) | Kontrolle {r['kontrolle']} | Null {r['null_falsche_kamera']}", flush=True)
    json.dump(out, open(os.path.join(a.aus, "ergebnis.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
