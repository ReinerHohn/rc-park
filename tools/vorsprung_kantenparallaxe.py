#!/usr/bin/env python3
"""vorsprung_kantenparallaxe.py - VORSPRUNG von Ortsteinen/Eckquadern/Lisenen gegen den Putz aus der PARALLAXE ihrer Innenkante (18.12.2026, Plan P0-C).

Warum: ortsteine.vorsprung_messen nimmt den Ebenen-Sweep (Stufe 5 cm) - an 7 von 11 Kanten 'unter der Aufloesung', dort baut die Kette die
ANNAHME Formfamilie 3,5 cm. Die Innenkante eines Steins (Stein | Putz) ist aber eine lange, scharfe Fotokante; ihre Lage in vielen
Originalfotos legt die Tiefe fest (Kanten-Tiefen-Sweep mit den SfM-Kameras, OBERSTE REGEL: Gestalt nur aus Fotokanten).

Geometrie (Grundriss in Wandkoordinaten u entlang der Wand, w vor der Wand): Steine liegen auf der Seite -r der Innenkante u_e (r=+1 am
Wandanfang), ihre Stirn (Rueckseite der Verzahnung) zeigt nach +r.
  Gruppe A = Kameras auf der Putzseite ((u_C-u_e)*r > 0): sehen die Stirn, die Farbkante Stein|Putz liegt AUF der Putzflaeche (u_e, w_putz).
  Gruppe B = Kameras auf der Steinseite: die Stirn ist verdeckt, die Farbkante ist die Vorderkante (u_e, w_putz + v).
Je Kamera: Farbkante im Originalfoto entlang der projizierten Steinkante (Median ueber die Hoehe, Suche +-such_m) -> Strahl im Grundriss
(durch Kantenpunkt und Kamerazentrum). Schnitt der Strahlen je Gruppe (kleinste Quadrate) -> (u_A, w_A), (u_B, w_B); Vorsprung v = w_B - w_A,
selbstbezogen (keine Putzebene von aussen noetig, keine Wolke/LoD2). Unsicherheit per Bootstrap ueber Kameras. Fotos nur mit <= mpp_max m/px.
Gilt nur, wenn beide Gruppen je >= min_kam Kameras mit Winkelspreizung haben; sonst 'kein Mass' (laut, nie Ersatzwert).

Aufruf: tools/py tools/vorsprung_kantenparallaxe.py OBJEKT.json ORTSTEINE_AUTO.json --fassade f00 --ende anfang [--z0 19 --z1 27]
        [--kanten_index 0] [--mpp_max 0.015] [--aus x.json] [--bilder ordner]
Exit 0 = Mass, 3 = kein Mass (Gruppen zu klein/streuen), 2 = Eingabefehler.
"""
import sys, os, json, math, argparse
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

MPP_MAX = 0.015        # m/px an der Kante (Auftrag P0-C: nur Fotos <= 1,5 cm/px)
SUCH_M = 0.25          # Suche der Farbkante +- um die Wandbild-Kante (halbe kuerzeste Zahnung)
SEITE_M = (0.005, 0.04) # Abtastband links/rechts der Kantenhypothese (m); Luecke klein halten, sonst Plateau +-Luecke -> argmax nimmt den Rand (Test: +1,6 cm Bias)
MIN_KAM = 3            # je Gruppe (Formfamilie >= 3 Fotos)
REST_MAX = 0.08        # robuster Rest je Foto-Kantenstrahl (m): Synthetik 0,003; Schwabentor f03 unten 0,048-0,056 (Mass); f03 oben/f00 0,11-0,15 = Fotos uneinig -> kein Mass
TAN_MIN = 0.15         # fast frontale Kameras (|tan| < 0,15) sind keiner Seite sicher zuzuordnen -> raus


def strahl_schnitt(P, D):
    """Kleinste-Quadrate-Schnitt von Geraden P_i + t D_i (2D). -> Punkt, Konditionszahl."""
    A = np.zeros((2, 2)); b = np.zeros(2)
    for p, d in zip(P, D):
        d = d / np.linalg.norm(d); M = np.eye(2) - np.outer(d, d); A += M; b += M @ p
    ev = np.linalg.eigvalsh(A)
    if ev[0] < 1e-6: return None, float("inf")
    return np.linalg.solve(A, b), float(ev[1] / ev[0])


def kante_in_foto(img_g, cam, proj, o, d, n, u_e, w_ref, zs, r):
    """Farbkante Stein|Putz entlang der senkrechten Kante bei Tiefe w_ref: je Hoehe Profil quer zur Kante, Kante = staerkster Sprung
    (Putz hell auf +r-Seite). Liefert (u_kante bei w_ref, Guete) oder None."""
    du = np.arange(-SUCH_M, SUCH_M + 1e-9, 0.005)
    best = []
    for z in zs:
        U = u_e + du
        X = np.c_[o[0] + U * d[0] + w_ref * n[0], o[1] + U * d[1] + w_ref * n[1], np.full(len(U), z)]
        # Abtastband: Mittel ueber SEITE_M links/rechts je Hypothese = Differenz der kumulierten Profile
        Ud = np.arange(-SUCH_M - SEITE_M[1], SUCH_M + SEITE_M[1] + 1e-9, 0.005)
        Xd = np.c_[o[0] + (u_e + Ud) * d[0] + w_ref * n[0], o[1] + (u_e + Ud) * d[1] + w_ref * n[1], np.full(len(Ud), z)]
        px, zc, _ = proj(Xd, cam)
        if (zc <= 1).any(): return None
        H, W = img_g.shape
        if px[:, 0].min() < 0 or px[:, 1].min() < 0 or px[:, 0].max() >= W - 1 or px[:, 1].max() >= H - 1: continue
        # Kamera-Konvention COLMAP: Pixelmitte bei +0,5; cv2.remap: Pixelmitte bei 0 -> -0,5 (sonst 0,5 px Versatz = bis 1,1 cm Bias je Schraegsicht, Test)
        prof = cv2.remap(img_g, (px[:, 0] - 0.5).reshape(1, -1).astype(np.float32), (px[:, 1] - 0.5).reshape(1, -1).astype(np.float32), cv2.INTER_LINEAR)[0].astype(float)
        a, b_ = int(round(SEITE_M[0] / 0.005)), int(round(SEITE_M[1] / 0.005)); k0 = int(round(SEITE_M[1] / 0.005))
        sc = []
        for j in range(len(du)):
            c = k0 + j
            plus = prof[c + a:c + b_ + 1].mean(); minus = prof[c - b_:c - a + 1].mean()
            sc.append((plus - minus) * r)                      # Putz (hell) auf der +r-Seite
        sc = np.array(sc); j = int(np.argmax(sc))
        if sc[j] > 15:
            pl = np.where(sc >= sc[j] - 0.05 * abs(sc[j]))[0]; pl = pl[np.abs(pl - j) <= 6]       # Plateau-Mitte statt erstem Maximum
            best.append((float(du[pl].mean()), sc[j]))
    if len(best) < max(5, len(zs) // 3): return None
    b = np.array(best); med = float(np.median(b[:, 0])); mad = float(np.median(np.abs(b[:, 0] - med)))
    if mad > 0.04: return None                                 # Kante entlang der Hoehe nicht einig (Verdecker, falsche Kante)
    if abs(med) > SUCH_M - 0.015: return None                  # Treffer am Rand des Suchfensters = keine Kante gefunden (18.12.: 4 Kameras genau -0,25)
    return u_e + med, dict(n_hoehen=len(best), mad_m=round(mad, 4), sprung=round(float(np.median(b[:, 1])), 1))


def _fit(bs, nseg, wr, iter_=8):
    """Robuste (Huber-IRLS) Kleinste Quadrate: u_i = u_e[seg] + (wr - w_p) * t_i - v * t_i * [B], t_i = (uC - u_i)/(wC - wr) (Strahlneigung).
    -> dict(u_e, w_p, v, rest_m) oder None."""
    if len(bs) < 2 * MIN_KAM: return None
    segs = sorted(set(b["seg"] for b in bs)); ix = {s: i for i, s in enumerate(segs)}
    A = np.zeros((len(bs), len(segs) + 2)); y = np.zeros(len(bs))
    for k, b in enumerate(bs):
        t = (b["uC"] - b["u"]) / max(b["wC"] - wr, 1e-6)
        A[k, ix[b["seg"]]] = 1.0; A[k, -2] = -t; A[k, -1] = -t * (b["gruppe"] == "B"); y[k] = b["u"] - wr * t
    # u = u_e + (wr - w_p) t - v t B  ->  u - wr t = u_e - w_p t - v t B
    if np.linalg.matrix_rank(A) < A.shape[1]: return None
    w = np.ones(len(bs))
    for _ in range(iter_):
        sw = np.sqrt(w); x, *_ = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None); res = y - A @ x
        s = 1.4826 * np.median(np.abs(res)) + 1e-4; k_ = 1.5 * s; w = np.where(np.abs(res) <= k_, 1.0, k_ / np.abs(res))
    return dict(u_e={s: round(float(x[ix[s]]), 4) for s in segs}, w_p=float(x[-2]), v=float(x[-1]), rest_m=float(1.4826 * np.median(np.abs(res))))


def gemeinsam(beob, nseg, wr, rng, boot=300):
    nA = sum(b["gruppe"] == "A" for b in beob); nB = len(beob) - nA
    if nA < MIN_KAM or nB < MIN_KAM: return dict(grund=f"Gruppen zu klein (A {nA}, B {nB}, je >= {MIN_KAM})", v_m=None)
    f = _fit(beob, nseg, wr)
    if f is None: return dict(grund="Gleichungssystem singulaer", v_m=None)
    fotos = sorted(set(b["foto"] for b in beob)); vs = []; wps = []
    for _ in range(boot):                                      # Bootstrap ueber FOTOS (Beobachtungen eines Fotos sind nicht unabhaengig)
        zieh = rng.choice(fotos, len(fotos)); bs = [b for fo in zieh for b in beob if b["foto"] == fo]
        g = _fit(bs, nseg, wr, iter_=4)
        if g is not None: vs.append(g["v"]); wps.append(g["w_p"])
    q = lambda a: [round(float(np.quantile(a, p)), 4) for p in (0.05, 0.5, 0.95)] if a else None
    if f["rest_m"] > REST_MAX:
        return dict(grund=f"Fotos uneinig: Rest je Kantenstrahl {f['rest_m']:.3f} m > {REST_MAX} (Kamera-/Kantenfehler groesser als der gesuchte Vorsprung)", v_m=None,
                    v_roh_m=round(f["v"], 4), rest_m=round(f["rest_m"], 4), n_A=nA, n_B=nB)
    return dict(v_m=round(f["v"], 4), w_putz=round(f["w_p"], 4), rest_m=round(f["rest_m"], 4), n_A=nA, n_B=nB, n_fotos=len(fotos),
                v_boot_sd=round(float(np.std(vs)), 4) if vs else None, v_boot_q=q(vs), w_putz_boot_q=q(wps), u_e=f["u_e"])


def messen(objekt, ortsteine, fid, ende, z0=None, z1=None, kanten_index=None, mpp_max=MPP_MAX, w_ref=None, bilder=None, boot=300, log=print, cams=None):
    """ortsteine: Pfad oder dict (ortsteine_auto.json); cams: optional {nr: (kamera, bildpfad)} statt K-Dateien des Objekts (Test, Mehrfachaufruf)."""
    import flaeche_ortho as FO
    J = ortsteine if isinstance(ortsteine, dict) else json.load(open(ortsteine)); Fa = next(F for F in J["fassaden"] if F.get("id") == fid)
    ks = [K for K in (Fa.get("kanten") or []) if K["ende"] == ende]
    if kanten_index is not None: ks = [ks[kanten_index]]
    if not ks: sys.exit(f"keine Kante {fid} {ende}")
    o = np.asarray(Fa["o"], float); d = np.asarray(Fa["d"], float); n = np.asarray(Fa["n"], float)
    if cams is None: _, cams = FO.kameras_laden(objekt)
    log(f"Kameras mit Bild: {len(cams)}")
    ergebnisse = []
    for K in ks:
        r = int(K["richtung"]); u_s = K.get("u_stein", K["u_kante"])
        za, zb = max(K["z0"], z0 if z0 is not None else -1e9), min(K["z1"], z1 if z1 is not None else 1e9)
        # Steinenden (u_e) je Lage aus dem Wandbild; Lagen mit gleicher Kante (+-0,15 m) zu Segmenten zusammenfassen
        segs = []
        for s in K["steine"]:
            if s["z1"] < za or s["z0"] > zb or s["z1"] - s["z0"] < 0.2: continue
            ue = u_s + r * s["b"]
            if segs and abs(segs[-1]["u_e"] - ue) < 0.15 and s["z0"] - segs[-1]["z1"] < 0.15:
                S = segs[-1]; S["u_e"] = (S["u_e"] * S["n"] + ue) / (S["n"] + 1); S["n"] += 1; S["z1"] = s["z1"]
            else: segs.append(dict(u_e=ue, z0=s["z0"], z1=s["z1"], n=1))
        segs = [S for S in segs if S["z1"] - S["z0"] >= 0.3]
        wr = w_ref if w_ref is not None else 0.0
        log(f"{fid} {ende} z {za:.1f}-{zb:.1f}: {len(segs)} Kantensegmente (u_e {', '.join('%.2f' % S['u_e'] for S in segs[:12])})")
        beob = []          # je (Segment, Kamera): u bei w_ref, Kamerazentrum (u,w), Gruppe
        bildcache = {}
        for nr, (cam, pfad) in cams.items():
            C = None; ok_any = False
            for si, S in enumerate(segs):
                zs = np.arange(S["z0"] + 0.06, S["z1"] - 0.06, 0.03)
                um = S["u_e"]; Xm = np.array([[o[0] + um * d[0] + wr * n[0], o[1] + um * d[1] + wr * n[1], 0.5 * (S["z0"] + S["z1"])]])
                px, zc, Cw = FO.projektion(Xm, cam)
                if zc[0] <= 1: continue
                W, H = cam["cx"] * 2, cam["cy"] * 2
                if not (0 <= px[0, 0] < W and 0 <= px[0, 1] < H): continue
                v = Cw - Xm[0]; dist = np.linalg.norm(v); cosw = float(v[:2] @ n) / max(np.linalg.norm(v[:2]), 1e-9)
                if cosw < 0.1: continue                                   # hinter/entlang der Wand
                mpp = dist / cam["f_px"]
                if mpp > mpp_max: continue
                uC, wC = float((Cw[:2] - o) @ d), float((Cw[:2] - o) @ n)
                tan_ = (uC - um) / max(wC - wr, 1e-6)
                if abs(tan_) < TAN_MIN: continue
                if nr not in bildcache:
                    im = cv2.imread(pfad, cv2.IMREAD_GRAYSCALE)
                    if im is None: break
                    if im.shape[1] != int(W):
                        sc_ = im.shape[1] / W; cam = dict(cam, f_px=cam["f_px"] * sc_, cx=cam["cx"] * sc_, cy=cam["cy"] * sc_)
                    bildcache = {nr: (im, cam)}                           # nur ein Bild im Speicher
                im, cam_ = bildcache[nr]
                k = kante_in_foto(im, cam_, FO.projektion, o, d, n, S["u_e"], wr, zs, r)
                if k is None: continue
                u_k, q = k
                gruppe = "A" if (uC - u_k) * r > 0 else "B"
                beob.append(dict(seg=si, foto=nr, u=round(u_k, 4), uC=round(uC, 3), wC=round(wC, 3), tan=round(tan_, 3), mpp=round(mpp, 4), gruppe=gruppe, **q))
        log(f"  Beobachtungen: {len(beob)} (A {sum(b['gruppe'] == 'A' for b in beob)}, B {sum(b['gruppe'] == 'B' for b in beob)}) aus {len(set(b['foto'] for b in beob))} Fotos")

        def schnitt(bs):
            P = [np.array([b["u"], wr]) for b in bs]; D = [np.array([b["uC"] - b["u"], b["wC"] - wr]) for b in bs]
            return strahl_schnitt(P, D)

        # je Segment: Gruppe A und B getrennt schneiden, v = w_B - w_A
        seg_erg = []
        rng = np.random.default_rng(0)
        for si, S in enumerate(segs):
            A_ = [b for b in beob if b["seg"] == si and b["gruppe"] == "A"]; B_ = [b for b in beob if b["seg"] == si and b["gruppe"] == "B"]
            e = dict(u_e_wandbild=round(S["u_e"], 3), z0=S["z0"], z1=S["z1"], n_A=len(A_), n_B=len(B_))
            if len(A_) >= MIN_KAM and len(B_) >= MIN_KAM:
                pA, cA = schnitt(A_); pB, cB = schnitt(B_)
                if pA is not None and pB is not None:
                    vs = []
                    for _ in range(boot):
                        a_ = [A_[i] for i in rng.integers(0, len(A_), len(A_))]; b_ = [B_[i] for i in rng.integers(0, len(B_), len(B_))]
                        qa, _ = schnitt(a_); qb, _ = schnitt(b_)
                        if qa is not None and qb is not None: vs.append(qb[1] - qa[1])
                    e.update(u_A=round(pA[0], 3), w_A=round(pA[1], 3), kond_A=round(cA, 1), u_B=round(pB[0], 3), w_B=round(pB[1], 3), kond_B=round(cB, 1),
                             v_m=round(pB[1] - pA[1], 4), v_boot_sd=round(float(np.std(vs)), 4) if vs else None,
                             v_boot_q=[round(float(np.quantile(vs, q)), 4) for q in (0.05, 0.5, 0.95)] if vs else None)
            seg_erg.append(e)
        # gepoolt: alle Segmente gemeinsam (Kante je Segment anders, Tiefe gleich): w aus Strahlen relativ zum Segment-u
        gueltig = [e for e in seg_erg if e.get("v_m") is not None]
        if gueltig:
            ws_ = np.array([1.0 / max(e["v_boot_sd"] or 0.05, 0.003) ** 2 for e in gueltig]); vs_ = np.array([e["v_m"] for e in gueltig])
            v_med = float(np.median(vs_)); v_gew = float((ws_ * vs_).sum() / ws_.sum()); v_sd = float(1.0 / math.sqrt(ws_.sum()))
            mad = float(np.median(np.abs(vs_ - v_med))) * 1.4826 if len(vs_) > 2 else None
        else: v_med = v_gew = v_sd = mad = None
        gem = gemeinsam(beob, len(segs), wr, rng, boot)
        log(f"  GEMEINSAM (u_e je Segment, w_putz und v fuer alle): {json.dumps({k: v for k, v in gem.items() if k != 'u_e'}, ensure_ascii=False)}")
        erg = dict(fassade=fid, ende=ende, z0=za, z1=zb, richtung=r, mpp_max=mpp_max, w_ref=wr, gemeinsam=gem, segmente=seg_erg, beobachtungen=beob,
                   n_fotos=len(set(b["foto"] for b in beob)), n_segmente_gemessen=len(gueltig),
                   vorsprung_m=gem.get("v_m"), vorsprung_sd_boot_m=gem.get("v_boot_sd"),
                   vorsprung_segmente_m=None if v_gew is None else round(v_gew, 4), vorsprung_median_m=None if v_med is None else round(v_med, 4),
                   vorsprung_sd_m=None if v_sd is None else round(v_sd, 4), segment_streuung_m=None if mad is None else round(mad, 4),
                   quelle="tools/vorsprung_kantenparallaxe.py: Farbkante Stein|Putz in Originalfotos (<= %.3f m/px), Strahlschnitt Gruppe A (Putzseite) gegen B (Steinseite)" % mpp_max)
        log(f"  => Vorsprung {erg['vorsprung_m']} m (Bootstrap sd {erg['vorsprung_sd_boot_m']}; je Segment gewichtet {erg['vorsprung_segmente_m']}, Median Segmente {erg['vorsprung_median_m']}, sd {erg['vorsprung_sd_m']}, Streuung {erg['segment_streuung_m']}), "
            f"{len(gueltig)}/{len(segs)} Segmente gemessen, {erg['n_fotos']} Fotos")
        ergebnisse.append(erg)
    return ergebnisse


def kanten_schluessel(fid, ende, z0):
    return f"{fid}|{ende}|{float(z0):.2f}"


def alle_messen(objekt, ortsteine, aus, mpp_max=MPP_MAX, nur_ungemessen=True, log=print):
    """Alle Ortstein-Kanten (Standard: nur die, deren Ebenen-Sweep keinen Vorsprung aufloest) -> aus-JSON {kanten: {fid|ende|z0: Ergebnis}}.
    w_ref = Putzflaeche aus dem gebauten Koerper (elemente.json 'ortsteine'[].w, nur Suchfenster - das Mass ist selbstbezogen), sonst 0."""
    import flaeche_ortho as FO
    J = json.load(open(ortsteine)); od = os.path.dirname(os.path.abspath(objekt))
    try: EL = json.load(open(os.path.join(od, "elemente.json")))
    except Exception: EL = []
    _, cams = FO.kameras_laden(objekt); rng = None; out = {}
    for Fa in J["fassaden"]:
        idx = {}
        for K in Fa.get("kanten") or []:
            i = idx[K["ende"]] = idx.get(K["ende"], -1) + 1
            if nur_ungemessen and K.get("vorsprung_m") is not None: continue
            ws = [g["w"] for e in EL if isinstance(e, dict) and str(e.get("element", "")).startswith(f"Ortsteine/Eckverzahnung Fassade {Fa['id']} am Wand{K['ende']}")
                  and f"z {K['z0']:.1f}" in str(e.get("element", "")) for g in (e.get("ortsteine") or []) if "w" in g]
            wr = float(np.median(ws)) if ws else 0.0
            E = messen(objekt, J, Fa["id"], K["ende"], kanten_index=i, mpp_max=mpp_max, w_ref=wr, log=log, cams=cams)[0]
            E.pop("beobachtungen", None)
            out[kanten_schluessel(Fa["id"], K["ende"], K["z0"])] = E
    D = dict(werkzeug="tools/vorsprung_kantenparallaxe.py", ortsteine=os.path.abspath(ortsteine), mpp_max=mpp_max, rest_max=REST_MAX, kanten=out)
    json.dump(D, open(aus, "w"), indent=1, ensure_ascii=False); log(f"geschrieben {aus}: {len(out)} Kanten, Mass {sum(e['vorsprung_m'] is not None for e in out.values())}")
    return D


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("ortsteine")
    ap.add_argument("--fassade"); ap.add_argument("--ende", choices=["anfang", "ende"])
    ap.add_argument("--alle", action="store_true", help="alle Kanten ohne Sweep-Mass -> --aus (Standard audit/ortsteine_vorsprung_parallaxe.json)")
    ap.add_argument("--z0", type=float); ap.add_argument("--z1", type=float); ap.add_argument("--kanten_index", type=int)
    ap.add_argument("--mpp_max", type=float, default=MPP_MAX); ap.add_argument("--w_ref", type=float); ap.add_argument("--aus")
    a = ap.parse_args()
    if not os.path.exists(a.objekt) or not os.path.exists(a.ortsteine): sys.exit(2)
    if a.alle:
        aus = a.aus or os.path.join(os.path.dirname(os.path.abspath(a.objekt)), "audit", "ortsteine_vorsprung_parallaxe.json")
        D = alle_messen(a.objekt, a.ortsteine, aus, a.mpp_max); sys.exit(0 if any(e["vorsprung_m"] is not None for e in D["kanten"].values()) else 3)
    if not (a.fassade and a.ende): sys.exit("--fassade und --ende (oder --alle)")
    E = messen(a.objekt, a.ortsteine, a.fassade, a.ende, a.z0, a.z1, a.kanten_index, a.mpp_max, a.w_ref)
    if a.aus: json.dump(E, open(a.aus, "w"), indent=1, ensure_ascii=False)
    sys.exit(0 if any(e["vorsprung_m"] is not None for e in E) else 3)


if __name__ == "__main__":
    main()
