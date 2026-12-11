#!/usr/bin/env python3
"""foto_mass.py - REPRODUZIERBARE Fotomessung: zwei Bildpunkte + Massstabskette -> Meter, als Protokoll (JSON + markierter Ausschnitt).

Bisher standen Fotomasse als "44 px x 1,5 cm" in Kommentaren - nicht nachpruefbar. Jede Messung bekommt jetzt eine Protokollnummer, die in der
Masstabelle als Quelle steht (z. B. "M-049-003"), mit Pixelkoordinaten, Massstabsherkunft und Bild.

  foto_mass.py OBJEKT.json FOTO-NR  --mess x1 y1 x2 y2  --massstab-px x1 y1 x2 y2 --massstab-m L --massstab-von "Tafel 3,4 m (MASSPRUEFUNG Teil 5)"
  foto_mass.py OBJEKT.json FOTO-NR  --mess ... --px-pro-m 97 --massstab-von "..."          (Massstab aus frueherem Protokoll)
  [--name "Eckturm Durchmesser"] [--merkmal duennes_bauteil] [--richtung h|v|frei]
Schreibt modelle/<objekt>/messprotokoll/M-<foto>-<nr>.json + .jpg. Senkrechte Masse in Schraegaufnahmen sind gestaucht -> --richtung v mit --stauchung 0.88.
Weitere Modi: --tri2d K-A xa ya K-B xb yb ... (Grundrisslage einer senkrechten Kante aus >= 2 Kameras), --tri (3D-Punkt aus >= 2 Kameras),
  --kreis K-A x y K-A x y ... K-B x y ... [--z H --z_von M-...] (waagerechter Kreis z/Mitte/R aus Punkten auf derselben runden Kante, >= 2 Kameras,
  >= 5 Punkte; jackknife je Kamera = Uneinigkeit; --z fixiert die Ebenenhoehe aus einer --tri-Messung, wenn die Standpunkte z nicht tragen).
Umgebung: cv2 -> /media/oem/scan/venv-seg/bin/python -I tools/foto_mass.py ... (oder `tools/py tools/foto_mass.py ...`). Exit 0 = Protokoll geschrieben,
Abbruch mit Text (z. B. "--tri braucht >= 2 Kameras"). Einzige zulaessige Quelle fuer Fotomasse (CLAUDE.md).
"""
import sys, os, json, glob, math, cv2, numpy as np

def strahl_ebene(kam, uv, ebene):
    """Pixel -> 3D-Punkt auf einer Ebene 'x=4.85' | 'y=-5.6' | 'z=31.5' (Modellrahmen) oder beliebig 'nx,ny,nz=d' (Ebene n.X = d, z. B. gedrehte
    Fassadenebene '0.3347,0.9423,0=6.54'), mit kalibrierter Kamera (foto_kalibrieren / Kamera-Bruecke). Radiale Verzeichnung k1 (falls im K-Protokoll)
    wird vor dem Strahl entfernt (Fixpunkt-Iteration, SIMPLE_RADIAL)."""
    import cv2
    R, _ = cv2.Rodrigues(np.array(kam["rvec"])); t = np.array(kam["t"]); cam = -R.T @ t
    x, y = (uv[0] - kam["cx"]) / kam["f_px"], (uv[1] - kam["cy"]) / kam["f_px"]; k1 = float(kam.get("k1") or 0.0); xu, yu = x, y
    for _ in range(10): r2 = xu * xu + yu * yu; xu, yu = x / (1 + k1 * r2), y / (1 + k1 * r2)
    d = R.T @ np.array([xu, yu, 1.0])
    ax, val = ebene.split("="); val = float(val)
    nv = np.array([float(v) for v in ax.split(",")]) if "," in ax else np.eye(3)["xyz".index(ax.strip())]
    s = (val - nv @ cam) / (nv @ d); return cam + s * d, float(np.linalg.norm(s * d))

def strahl(K, x, y):
    """Pixel -> (Kamerazentrum, Einheitsrichtung) im Modellrahmen (gleiche Entzerrung wie --tri)."""
    R, _ = cv2.Rodrigues(np.array(K["rvec"], float)); c = -R.T @ np.array(K["t"], float)
    xn, yn = (x - K["cx"]) / K["f_px"], (y - K["cy"]) / K["f_px"]; k1 = float(K.get("k1") or 0.0); xu, yu = xn, yn
    for _ in range(10): r2 = xu * xu + yu * yu; xu, yu = xn / (1 + k1 * r2), yn / (1 + k1 * r2)
    d = R.T @ np.array([xu, yu, 1.0]); return c, d / np.linalg.norm(d)

KREIS_STUETZ = 720          # Stuetzpunkte je Kreis fuer den Strahl-Kreis-Abstand (0,5 Grad; bei R 1 m 9 mm Sehne - unter dem Pickfehler)

def kreis_aus_strahlen(strahlen, z_bereich=(-2.0, 6.0), z_fest=None):
    """WAAGERECHTER KREIS aus Strahlen von Kantenpunkten (z. B. Rand eines runden Trogs, Ring, Kragen) in >= 2 Fotos (11.12.2026, Brunnen Schwabentor).
    strahlen = [(kamera_id, C, d)]. Unbekannte z, cx, cy, R; Restfehler je Strahl = kuerzester 3D-Abstand Strahl <-> Kreis (keine Ebenenannahme, z kommt aus den
    verschiedenen Standpunkten). Start: Rastersuche ueber z (Strahl-Ebene-Schnitt + algebraischer Kreis), dann least_squares (soft_l1).
    Uneinigkeit der Fotos: Auslassen je Kamera (jackknife) -> Spannweite von z, R, Mitte; Rueckgabe dict.
    z_fest: Hoehe der Kreisebene aus einer unabhaengigen Messung (z. B. --tri eines Punkts auf derselben Kante) - noetig, wenn alle Standpunkte etwa gleich
    hoch und nah an derselben Blickrichtung liegen (z sonst unbestimmt: jackknife-Spanne z >> Rest; gemessen am Brunnentrog 11.12.: 0,9 m)."""
    from scipy.optimize import least_squares
    C = np.array([s[1] for s in strahlen], float); D = np.array([s[2] for s in strahlen], float); ids = [s[0] for s in strahlen]
    if len(set(ids)) < 2 or len(strahlen) < 5: raise ValueError(f"kreis braucht >= 2 Kameras und >= 5 Punkte (hat {len(set(ids))} / {len(strahlen)})")
    phi = np.linspace(0, 2 * np.pi, KREIS_STUETZ, endpoint=False); cs, sn = np.cos(phi), np.sin(phi)

    def rest(p, C_, D_):
        z, cx, cy, R = p; Q = np.stack([cx + R * cs, cy + R * sn, np.full_like(cs, z)], 1)          # Kreispunkte
        V = Q[None, :, :] - C_[:, None, :]; t = np.einsum("ijk,ik->ij", V, D_)
        dist = np.linalg.norm(V - t[:, :, None] * D_[:, None, :], axis=2); dist[t < 0] = 1e3            # nur vor der Kamera
        return dist.min(1)

    def start(C_, D_):
        best = None
        for z in ([z_fest] if z_fest is not None else np.arange(z_bereich[0], z_bereich[1], 0.05)):
            ok = np.abs(D_[:, 2]) > 1e-6; s = (z - C_[ok, 2]) / D_[ok, 2]
            if (s <= 0).any() or ok.sum() < 3: continue
            P = C_[ok] + s[:, None] * D_[ok]; A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]; b = (P[:, :2] ** 2).sum(1)
            cx, cy, c0 = np.linalg.lstsq(A, b, rcond=None)[0]; R2 = c0 + cx * cx + cy * cy
            if R2 <= 0: continue
            e = float(np.median(rest((z, cx, cy, np.sqrt(R2)), C_, D_)))
            if best is None or e < best[0]: best = (e, (z, cx, cy, float(np.sqrt(R2))))
        if best is None: raise ValueError("kein Startwert (alle Strahlen parallel zur Ebene?)")
        return best[1]

    def loesen(C_, D_):
        p0 = start(C_, D_)
        if z_fest is not None:
            r = least_squares(lambda q: rest((z_fest, *q), C_, D_), p0[1:], loss="soft_l1", f_scale=0.02); x = np.r_[z_fest, r.x]; return x, rest(x, C_, D_)
        r = least_squares(lambda p: rest(p, C_, D_), p0, loss="soft_l1", f_scale=0.02); return r.x, rest(r.x, C_, D_)
    p, res = loesen(C, D); jk = []
    for k in sorted(set(ids)):
        m = np.array([i != k for i in ids])
        if len(set(np.array(ids)[m])) >= 2 and m.sum() >= 5: jk.append(loesen(C[m], D[m])[0])
    jk = np.array(jk) if jk else np.zeros((0, 4))
    spann = {n: round(float(np.ptp(jk[:, j])), 3) if len(jk) else None for j, n in enumerate(("z", "cx", "cy", "R"))}
    z, cx, cy, R = p; P = []
    for (c_, d_) in zip(C, D):                                                                       # Fusspunkt je Strahl auf dem Kreis -> Bogenbereich
        Q = np.stack([cx + R * cs, cy + R * sn, np.full_like(cs, z)], 1); V = Q - c_; t = V @ d_
        P.append(float(np.degrees(phi[np.argmin(np.linalg.norm(V - t[:, None] * d_, axis=1))])))
    return dict(z=round(float(z), 3), mitte=[round(float(cx), 3), round(float(cy), 3)], R=round(float(R), 3), rest_m=[round(float(v), 3) for v in res],
                rest_median_m=round(float(np.median(res)), 3), bogen_grad=[round(v, 1) for v in P], jackknife_spanne_m=spann, kameras=sorted(set(ids)))

def main():
    a = sys.argv[1:]; obj = json.load(open(a[0])); nr = a[1]; root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(a[0]))))
    if "--kreis" in a:                                                    # Modus 5 (11.12.2026): waagerechter Kreis (runder Trog-/Ringrand) aus Kantenpunkten in >= 2 Fotos
        # foto_mass.py OBJ FOTO --kreis K-A xa1 ya1 K-A xa2 ya2 ... K-B xb1 yb1 ... --name "..."   (beliebige Punkte AUF derselben Kreiskante, je Foto mehrere)
        od = os.path.join(root, os.path.dirname(obj["masstabelle"])); i = a.index("--kreis") + 1; obs = []
        while i + 2 < len(a) and a[i].startswith("K-"): obs.append((a[i], float(a[i + 1]), float(a[i + 2]))); i += 3
        name = a[a.index("--name") + 1] if "--name" in a else "Kreis waagerecht"; Ks = {}
        for kid, _, _ in obs:
            if kid not in Ks:
                Ks[kid] = json.load(open(os.path.join(od, "messprotokoll", kid + ".json")))["kamera"]
                if Ks[kid].get("tiefe_unsicher"): print(f"WARNUNG {kid}: Kamera 'tiefe_unsicher' ({Ks[kid]['tiefe_unsicher']})", flush=True)
        zf = float(a[a.index("--z") + 1]) if "--z" in a else None                        # Ebenenhoehe aus unabhaengiger Messung (Protokoll in --z_von nennen)
        try: erg = kreis_aus_strahlen([(kid, *strahl(Ks[kid], x, y)) for kid, x, y in obs], z_fest=zf)
        except ValueError as e: sys.exit(f"--kreis: {e}")
        d = os.path.join(od, "messprotokoll"); n = len(glob.glob(os.path.join(d, f"M-{nr}-*.json"))) + 1; pid = f"M-{nr}-{n:03d}"
        rec = dict(id=pid, typ="kreis_waagerecht", foto=nr, name=name, beobachtungen=[dict(kamera=k_, px=[x_, y_]) for k_, x_, y_ in obs], **erg,
                   unsicherheit_m=round(max(erg["rest_median_m"], *(v or 0 for v in erg["jackknife_spanne_m"].values())), 3),
                   z_fest=zf, z_von=(a[a.index("--z_von") + 1] if "--z_von" in a else None),
                   massstab_von="Kameras " + ", ".join(erg["kameras"]) + " aus SfM-Buendel (KEINE amtlichen Anker); Kreis aus Strahl-Kreis-Abstand, "
                                + ("z fest aus " + str(a[a.index("--z_von") + 1] if "--z_von" in a else "--z") if zf is not None else "z aus den Standpunkten"))
        json.dump(rec, open(os.path.join(d, pid + ".json"), "w"), indent=1, ensure_ascii=False)
        print(f"{pid}: {name}: z {erg['z']} Mitte {erg['mitte']} R {erg['R']} | Rest median {erg['rest_median_m']} m (max {max(erg['rest_m'])}) | "
              f"Bogen {min(erg['bogen_grad'])}..{max(erg['bogen_grad'])} Grad | jackknife {erg['jackknife_spanne_m']} | +-{rec['unsicherheit_m']} m"); return
    if "--tri2d" in a:                                                   # Modus 4 (2026-11-09 R7): Grundriss-Position einer SENKRECHTEN Kante (Pfosten/Ecke) aus Peilungen in 2+ Fotos - Hoehe der Picks egal
        # foto_mass.py OBJ FOTO --tri2d K-A xa ya K-B xb yb [K-C ...] --name "..." [--achse_n nx ny]   (Pixel irgendwo auf der Kante; nur die waagerechte Peilrichtung zaehlt)
        od = os.path.join(root, os.path.dirname(obj["masstabelle"])); i = a.index("--tri2d") + 1; obs = []
        while i + 2 < len(a) and a[i].startswith("K-"): obs.append((a[i], float(a[i + 1]), float(a[i + 2]))); i += 3
        if len(obs) < 2: sys.exit("--tri2d braucht >= 2 Kameras")
        name = a[a.index("--name") + 1] if "--name" in a else "Peilung senkrechte Kante"; A_ = np.zeros((2, 2)); b_ = np.zeros(2); L = []
        for kid, x, y in obs:
            K = json.load(open(os.path.join(od, "messprotokoll", kid + ".json")))["kamera"]; R, _ = cv2.Rodrigues(np.array(K["rvec"])); c = -R.T @ np.array(K["t"])
            if K.get("tiefe_unsicher"): print(f"WARNUNG {kid}: Kamera 'tiefe_unsicher' ({K['tiefe_unsicher']}) - Masse nur IN der Wandebene dieses Fotos belastbar, nicht davor/dahinter", flush=True)
            xn, yn = (x - K["cx"]) / K["f_px"], (y - K["cy"]) / K["f_px"]; k1 = float(K.get("k1") or 0.0); xu, yu = xn, yn
            for _ in range(10): r2 = xu * xu + yu * yu; xu, yu = xn / (1 + k1 * r2), yn / (1 + k1 * r2)
            d = R.T @ np.array([xu, yu, 1.0]); dh = d[:2] / np.linalg.norm(d[:2]); Pm = np.eye(2) - np.outer(dh, dh); A_ += Pm; b_ += Pm @ c[:2]; L.append((kid, c[:2], dh, K))
        X = np.linalg.solve(A_, b_); res = [round(float(np.linalg.norm((X - c) - ((X - c) @ dh) * dh)), 3) for _, c, dh, _ in L]
        winkel = [float(np.degrees(np.arccos(np.clip(L[j][2] @ L[l][2], -1, 1)))) for j in range(len(L)) for l in range(j + 1, len(L))]
        an = [float(v) for v in a[a.index("--achse_n") + 1:a.index("--achse_n") + 3]] if "--achse_n" in a else None
        d = os.path.join(od, "messprotokoll"); n = len(glob.glob(os.path.join(d, f"M-{nr}-*.json"))) + 1; pid = f"M-{nr}-{n:03d}"
        dist = max(float(np.linalg.norm(X - c)) for _, c, _, _ in L); fmin = min(k_["f_px"] for *_, k_ in L)
        rec = dict(id=pid, typ="triangulation_plan", foto=nr, name=name, beobachtungen=[dict(kamera=k_, px=[x_, y_]) for k_, x_, y_ in obs], P_xy=X.round(3).tolist(),
                   strahl_abstand_m=res, schnittwinkel_grad=[round(w, 1) for w in winkel],
                   unsicherheit_m=round(float(max(res) + 3.0 * dist / fmin / max(np.sin(np.radians(max(winkel))), 0.05)), 3),
                   massstab_von="Kameras " + ", ".join(o_[0] for o_ in obs) + " aus SfM-Buendel (KEINE amtlichen Anker); waagerechte Peilung einer senkrechten Kante, Pickhoehe beliebig, keine Ebenenannahme")
        if an: nn = np.array(an) / np.linalg.norm(an); rec["n"] = round(float(X @ nn), 3); rec["u"] = round(float(X @ np.array([nn[1], -nn[0]])), 3)
        json.dump(rec, open(os.path.join(d, pid + ".json"), "w"), indent=1, ensure_ascii=False)
        bilder = []
        for kid, x, y in obs:
            fn = (glob.glob(os.path.join(root, obj["fotos_dir"], kid[2:] + "_*")) or glob.glob(os.path.join(root, obj["fotos_dir"], kid[2:] + ".*")))
            if fn:
                im = cv2.imread(fn[0]); cv2.circle(im, (int(x), int(y)), 14, (0, 255, 255), 3)
                c_ = im[max(0, int(y) - 300):int(y) + 300, max(0, int(x) - 300):int(x) + 300].copy(); c_ = cv2.resize(c_, (600, 600)); cv2.putText(c_, kid, (8, 26), 0, 0.8, (0, 0, 255), 2); bilder.append(c_)
        if bilder: b0 = np.hstack(bilder); cv2.putText(b0, f"{pid}: {name}", (8, 590), 0, 0.7, (0, 0, 255), 2); cv2.imwrite(os.path.join(d, pid + ".jpg"), b0)
        print(f"{pid}: {name}: P_xy {X.round(3).tolist()}" + (f" n {rec['n']} u {rec['u']}" if an else "") + f" | Strahlabstand {res} m | Schnittwinkel {rec['schnittwinkel_grad']} Grad | +-{rec['unsicherheit_m']} m"); return
    if "--tri" in a:                                                      # Modus 3 (2026-11-09): Triangulation desselben Punkts in 2+ Fotos -> Tiefe direkt, ohne angenommene Ebene
        # foto_mass.py OBJ FOTO --tri K-A xa ya K-B xb yb [K-C xc yc ...] --name "..." [--achse_n nx ny]   (Pixel je Kamera, gleicher Objektpunkt)
        od = os.path.join(root, os.path.dirname(obj["masstabelle"])); i = a.index("--tri") + 1; obs = []
        while i + 2 < len(a) and a[i].startswith("K-"): obs.append((a[i], float(a[i + 1]), float(a[i + 2]))); i += 3
        if len(obs) < 2: sys.exit("--tri braucht >= 2 Kameras")
        name = a[a.index("--name") + 1] if "--name" in a else "Triangulation"; A_ = np.zeros((3, 3)); b_ = np.zeros(3); strahlen = []
        for kid, x, y in obs:
            K = json.load(open(os.path.join(od, "messprotokoll", kid + ".json")))["kamera"]; R, _ = cv2.Rodrigues(np.array(K["rvec"])); c = -R.T @ np.array(K["t"])
            if K.get("tiefe_unsicher"): print(f"WARNUNG {kid}: Kamera 'tiefe_unsicher' ({K['tiefe_unsicher']}) - Masse nur IN der Wandebene dieses Fotos belastbar, nicht davor/dahinter", flush=True)
            xn, yn = (x - K["cx"]) / K["f_px"], (y - K["cy"]) / K["f_px"]; k1 = float(K.get("k1") or 0.0); xu, yu = xn, yn
            for _ in range(10): r2 = xu * xu + yu * yu; xu, yu = xn / (1 + k1 * r2), yn / (1 + k1 * r2)
            d = R.T @ np.array([xu, yu, 1.0]); d /= np.linalg.norm(d); Pm = np.eye(3) - np.outer(d, d); A_ += Pm; b_ += Pm @ c; strahlen.append((kid, c, d, K))
        X = np.linalg.solve(A_, b_); res = []; winkel = []
        for kid, c, d, K in strahlen:
            v = X - c; dist = float(np.linalg.norm(v)); res.append(round(float(np.linalg.norm(v - (v @ d) * d)), 3))
        for j in range(len(strahlen)):
            for l in range(j + 1, len(strahlen)): winkel.append(float(np.degrees(np.arccos(np.clip(strahlen[j][2] @ strahlen[l][2], -1, 1)))))
        an = [float(v) for v in a[a.index("--achse_n") + 1:a.index("--achse_n") + 3]] if "--achse_n" in a else None
        d = os.path.join(od, "messprotokoll"); n = len(glob.glob(os.path.join(d, f"M-{nr}-*.json"))) + 1; pid = f"M-{nr}-{n:03d}"
        rec = dict(id=pid, typ="triangulation", foto=nr, name=name, beobachtungen=[dict(kamera=k_, px=[x_, y_]) for k_, x_, y_ in obs], P=X.round(3).tolist(),
                   strahl_abstand_m=res, schnittwinkel_grad=[round(w, 1) for w in winkel], z=round(float(X[2]), 3),
                   unsicherheit_m=round(float(max(res) + 3.0 * max(np.linalg.norm(X - s[1]) for s in strahlen) / min(s[3]["f_px"] for s in strahlen) / max(np.sin(np.radians(max(winkel))), 0.05)), 3),
                   massstab_von="Kameras " + ", ".join(o_[0] for o_ in obs) + " aus SfM-Buendel (KEINE amtlichen Anker); Tiefe aus Strahlschnitt, keine Ebenenannahme")
        if an: nn = np.array(an) / np.linalg.norm(an); rec["n"] = round(float(X[:2] @ nn), 3); rec["u"] = round(float(X[:2] @ np.array([nn[1], -nn[0]])), 3)
        json.dump(rec, open(os.path.join(d, pid + ".json"), "w"), indent=1, ensure_ascii=False)
        bilder = []
        for kid, x, y in obs:
            fn = (glob.glob(os.path.join(root, obj["fotos_dir"], kid[2:] + "_*")) or glob.glob(os.path.join(root, obj["fotos_dir"], kid[2:] + ".*")))
            if fn:
                im = cv2.imread(fn[0]); H, W = im.shape[:2]; cv2.circle(im, (int(x), int(y)), 14, (0, 255, 255), 3)
                c_ = im[max(0, int(y) - 300):int(y) + 300, max(0, int(x) - 300):int(x) + 300].copy(); c_ = cv2.resize(c_, (600, 600)); cv2.putText(c_, kid, (8, 26), 0, 0.8, (0, 0, 255), 2); bilder.append(c_)
        if bilder: b0 = np.hstack(bilder); cv2.putText(b0, f"{pid}: {name}", (8, 590), 0, 0.7, (0, 0, 255), 2); cv2.imwrite(os.path.join(d, pid + ".jpg"), b0)
        print(f"{pid}: {name}: P {X.round(3).tolist()}" + (f" n {rec['n']} u {rec['u']}" if an else "") + f" | Strahlabstand {res} m | Schnittwinkel {rec['schnittwinkel_grad']} Grad | +-{rec['unsicherheit_m']} m"); return
    if "--kamera" in a:                                                 # Modus 2: echte Meter ueber kalibrierte Kamera + bekannte Ebene
        od = os.path.join(root, os.path.dirname(obj["masstabelle"])); kid = a[a.index("--kamera") + 1]; K = json.load(open(os.path.join(od, "messprotokoll", kid + ".json")))["kamera"]
        ebene = a[a.index("--ebene") + 1]; pts = [float(x) for x in a[a.index("--mess") + 1:a.index("--mess") + 5]]; name = a[a.index("--name") + 1] if "--name" in a else "Messung"
        P1, d1 = strahl_ebene(K, pts[:2], ebene); P2, d2 = strahl_ebene(K, pts[2:], ebene)
        tiefe_sigma = float(a[a.index("--tiefe-sigma") + 1]) if "--tiefe-sigma" in a else 0.3        # Unsicherheit der Ebenenlage (m)
        rel = tiefe_sigma / max(d1, 1.0); pix_m = 3.0 * d1 / K["f_px"]                                   # 3 px Pickfehler in Meter
        d = os.path.join(od, "messprotokoll"); n = len(glob.glob(os.path.join(d, f"M-{nr}-*.json"))) + 1; pid = f"M-{nr}-{n:03d}"
        rec = dict(id=pid, foto=nr, kamera=kid, ebene=ebene, name=name, mess_px=pts, P1=P1.round(3).tolist(), P2=P2.round(3).tolist(),
                   dz=round(float(P2[2] - P1[2]), 3), dy=round(float(P2[1] - P1[1]), 3), dx=round(float(P2[0] - P1[0]), 3), abstand=round(float(np.linalg.norm(P2 - P1)), 3),
                   z1=round(float(P1[2]), 3), z2=round(float(P2[2]), 3), unsicherheit_rel=round(rel, 4), unsicherheit_m=round(float(np.linalg.norm(P2 - P1)) * rel + pix_m * 1.4, 3),
                   massstab_von=(f"Kamera {kid} aus SfM-Buendel ({kq.get('typ')}, KEINE amtlichen Anker)" if (kq := json.load(open(os.path.join(od, "messprotokoll", kid + ".json")))).get("typ", "").startswith("kamera_bruecke")
                                 else f"Kamera {kid} aus amtlichen Ankern (LoD2/DOM1/Dokument)") + f", Ebene {ebene} (+-{tiefe_sigma} m)")
        json.dump(rec, open(os.path.join(d, pid + ".json"), "w"), indent=1, ensure_ascii=False)
        fn = (glob.glob(os.path.join(root, obj["fotos_dir"], nr + "_*")) or glob.glob(os.path.join(root, obj["fotos_dir"], nr + ".*")))                                 # markierter Ausschnitt zum Nachpruefen der Picks
        if fn:
            im = cv2.imread(fn[0]); H, W = im.shape[:2]; cv2.line(im, (int(pts[0]), int(pts[1])), (int(pts[2]), int(pts[3])), (0, 0, 255), 3)
            for q_ in (pts[:2], pts[2:]): cv2.circle(im, (int(q_[0]), int(q_[1])), 12, (0, 255, 255), 3)
            x0, x1 = int(max(0, min(pts[0], pts[2]) - 300)), int(min(W, max(pts[0], pts[2]) + 300)); y0, y1 = int(max(0, min(pts[1], pts[3]) - 300)), int(min(H, max(pts[1], pts[3]) + 300))
            c = im[y0:y1, x0:x1].copy(); cv2.putText(c, f"{pid}: {name} = {rec['abstand']:.2f} m", (8, 30), 0, 0.9, (0, 0, 255), 2); cv2.imwrite(os.path.join(d, pid + ".jpg"), c)
        print(f"{pid}: {name}: P1 z={rec['z1']:.2f} y={P1[1]:.2f} | P2 z={rec['z2']:.2f} y={P2[1]:.2f} | dz {rec['dz']:.2f} dy {rec['dy']:.2f} Abstand {rec['abstand']:.2f} m +-{rec['unsicherheit_m']} m"); return
    def opt(k, n=1, d=None):
        if k not in a: return d
        i = a.index(k); return a[i + 1] if n == 1 else a[i + 1:i + 1 + n]
    mess = [float(x) for x in opt("--mess", 4)]; name = opt("--name", d="Messung"); richtung = opt("--richtung", d="frei"); st = float(opt("--stauchung", d="1.0"))
    von = opt("--massstab-von", d="?"); merkmal = opt("--merkmal", d="-")
    fn = (glob.glob(os.path.join(root, obj["fotos_dir"], nr + "_*")) or glob.glob(os.path.join(root, obj["fotos_dir"], nr + ".*")))[0]; im = cv2.imread(fn); H, W = im.shape[:2]
    if opt("--px-pro-m"): ppm = float(opt("--px-pro-m")); mpx = None
    else:
        mpx = [float(x) for x in opt("--massstab-px", 4)]; L = float(opt("--massstab-m")); ppm = math.hypot(mpx[2] - mpx[0], mpx[3] - mpx[1]) / L
    dx, dy = mess[2] - mess[0], mess[3] - mess[1]
    px = abs(dx) if richtung == "h" else abs(dy) / st if richtung == "v" else math.hypot(dx, dy)
    meter = px / ppm
    d = os.path.join(root, os.path.dirname(obj["masstabelle"]), "messprotokoll"); os.makedirs(d, exist_ok=True)
    n = len(glob.glob(os.path.join(d, f"M-{nr}-*.json"))) + 1; pid = f"M-{nr}-{n:03d}"
    rec = dict(id=pid, foto=os.path.basename(fn), bild=[W, H], name=name, merkmal=merkmal, mess_px=mess, richtung=richtung, stauchung=st,
               massstab_px=mpx, px_pro_m=round(ppm, 2), massstab_von=von, pixel=round(px, 1), meter=round(meter, 3),
               unsicherheit_m=round(meter * 0.08 + 2 / ppm, 3), hinweis="+-8 % Ablesung/Perspektive + 2 px")
    json.dump(rec, open(os.path.join(d, pid + ".json"), "w"), indent=1, ensure_ascii=False)
    o = im.copy(); cv2.line(o, (int(mess[0]), int(mess[1])), (int(mess[2]), int(mess[3])), (0, 0, 255), 3)
    if mpx: cv2.line(o, (int(mpx[0]), int(mpx[1])), (int(mpx[2]), int(mpx[3])), (0, 200, 0), 3)
    xs = [mess[0], mess[2]] + ([mpx[0], mpx[2]] if mpx else []); ys = [mess[1], mess[3]] + ([mpx[1], mpx[3]] if mpx else [])
    x0, x1 = int(max(0, min(xs) - 150)), int(min(W, max(xs) + 150)); y0, y1 = int(max(0, min(ys) - 150)), int(min(H, max(ys) + 150))
    c = o[y0:y1, x0:x1]; cv2.putText(c, f"{pid}: {name} = {meter:.2f} m ({px:.0f} px, {ppm:.1f} px/m)", (8, 28), 0, 0.8, (0, 0, 255), 2)
    cv2.imwrite(os.path.join(d, pid + ".jpg"), c)
    print(f"{pid}: {name} = {meter:.2f} m +- {rec['unsicherheit_m']} m  ({px:.0f} px bei {ppm:.1f} px/m, Massstab: {von})  -> {d}/{pid}.json/.jpg")

if __name__ == "__main__":
    main()
