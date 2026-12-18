#!/usr/bin/env python3
"""schattenrelief.py - MISST RELIEF-HOEHE gegen das Foto (18.12.2026, Plan P0-C, Kandidat fuer die Fleckart 'Oberflaeche zu glatt/zu rau').
Befund davor (detail_treue K1/K2, Finder): alle Kandidaten messen, ob KANTEN da sind, nicht wie HOCH das Relief ist. Hier zwei Kandidaten:
  S  Schattenrelief: je Foto Lichtrichtung L (2 Parameter: Azimut, Hoehe) SCHAETZEN = die Richtung, deren Lambert-Schattierung des Modells am
     besten mit dem Foto-Hochpass korreliert, nur auf Pixeln AUSSERHALB des Messkastens (dort sind alle Varianten gleich -> L ist fuer alle
     Varianten dieselbe, gepaarter Vergleich). Dann mit L und Schlagschatten rendern; im Messkasten Hochpass-Kontrast Foto c_f gegen Render c_m:
       r    = 0,5 ln(E_f / E_m)          Energieverhaeltnis (+ = Foto rauer als Modell = Modell zu glatt; Albedo erhoeht r immer etwas)
       beta = sum(c_f c_m) / E_m         Verstaerkung (Albedo faellt heraus, wenn unkorreliert): Modell zu flach -> beta > 1
     Foto ohne Sonne (bedeckt, Gegenlicht): beste Korrelation rho_est < RHO_MIN -> nicht verwertbar (gezaehlt, Schwelle erst in der Auswertung).
     EXIF-Zeit + GPS (wo vorhanden): Sonnenstand nach NOAA-Naeherung als Gegenprobe zur Schaetzung (Welt +x = Nord, +y = West, ANNAHME +-3 Grad).
  U  Silhouetten-Rauheit (ohne Licht): an Modellumriss gegen Himmel im Messkasten Rauheit der Fotokontur (Nicht-Himmel) gegen Modellkontur:
     Rauheit = Uebergaenge der Maske / Uebergaenge der geglaetteten Maske (sigma SIL_SIGMA_M); u = ln(Rauheit Foto) - ln(Rauheit Modell).
Nutzt die Bausteine von tools/detail_treue.py (eingefrorener Finder nur lesend, Zonenmodus Originalaufloesung, alle registrierten Kameras).
Aufruf messen:    schattenrelief.py messen --stl X.stl --rahmen_stl BEZUG.stl --zone '{"wand":"f01","u":[2,5],"z":[1,5]}' --fenster F.json --aus DIR [--licht DIR_BEZUG]
Aufruf auswerten: schattenrelief.py auswerten --bezug DIR_A --dosen DIR_B [DIR_C ...]
Test: tools/test_schattenrelief.py."""
import os, sys, json, math, time, argparse
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import detail_treue as DT

VERSION = "sr1-20261218"
SIGMA_M = 0.25        # B Hochpass: Kontrast gegen Mittel ueber ~25 cm (Steingroesse 30-60 cm, Fugen 2-4 cm)
GLATT_PX = 1.0        # B Rauschglaettung beider Bilder (px)
AMB = 0.3             # ANNAHME Himmelslicht relativ zur Sonne (bei Sonne 0,2-0,4); wirkt auf beta, nicht auf rho
RAND_M = 1.0          # B Messzone = Kasten + 1 m Rand; Rand = Pixel fuer die Lichtschaetzung
AZ_SCHRITT, EL_WERTE = 15, (5, 15, 25, 35, 45, 55, 65, 75, 85)   # B Lichtgitter (Grad)
RHO_MIN = 0.15        # B verwertbares Foto: Lichtschaetzung erklaert Foto-Hochpass mind. so gut (Schwelle in der Auswertung aenderbar)
MAX_CMPX = 2.0        # B Fotos bis 2 cm/px an der Zone (Relief 2-7 cm braucht >= 1 px)
SIL_SIGMA_M = 0.10    # B Glaettung der Kontur fuer die Rauheit
SIL_BAND_M = 0.15     # B Band um den Modellumriss
MIN_PX = 2000         # B Mindestpixel im Kasten je Foto


def welt_licht(az, el):
    """Azimut (Grad von Nord ueber Ost) und Hoehe -> Richtung zur Lichtquelle im Weltrahmen (+x Nord, +y West, +z oben)."""
    a, e = math.radians(az), math.radians(el)
    return np.array([math.cos(e) * math.cos(a), -math.cos(e) * math.sin(a), math.sin(e)])


def sonnenstand(utc, lat, lon):
    """NOAA-Naeherung (+-0,5 Grad): datetime UTC, Breite, Laenge -> (Azimut von Nord ueber Ost, Hoehe) in Grad."""
    n = utc.timetuple().tm_yday; h = utc.hour + utc.minute / 60 + utc.second / 3600
    g = 2 * math.pi / 365 * (n - 1 + (h - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dec = 0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g)
    ha = math.radians(((h * 60 + eqt + 4 * lon) / 4) - 180); la = math.radians(lat)
    ce = math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha); ze = math.acos(max(-1, min(1, ce)))
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(dec) * math.cos(la))) + 180
    return az % 360, 90 - math.degrees(ze)


def exif_zeit_gps(pfad):
    """(datetime UTC, lat, lon) aus EXIF oder None. Ortszeit ohne Offset-Tag: Freiburg MEZ/MESZ (ANNAHME, Sommerzeit Ende Maerz-Ende Okt)."""
    try:
        from PIL import Image
        import datetime as dt
        ex = Image.open(pfad)._getexif() or {}
        s = ex.get(36867) or ex.get(306); gps = ex.get(34853)
        if not s or not gps or 2 not in gps or 4 not in gps: return None
        t = dt.datetime.strptime(s.strip("\x00")[:19], "%Y:%m:%d %H:%M:%S")
        def deg(v): return float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
        lat = deg(gps[2]) * (-1 if gps.get(1) == "S" else 1); lon = deg(gps[4]) * (-1 if gps.get(3) == "W" else 1)
        off = ex.get(36881)
        if off: hh = int(off[:3]); mm = int(off[0] + off[4:6]) if len(off) >= 6 else 0; t = t - dt.timedelta(hours=hh, minutes=mm)
        else: t = t - dt.timedelta(hours=2 if 4 <= t.month <= 10 else 1)
        return t, lat, lon
    except Exception:
        return None


def gblur(x, s):
    import cv2
    return cv2.GaussianBlur(x, (0, 0), s)


def kontrast(I, m, s):
    """Hochpass-Kontrast I / lokales Mittel - 1 (nur Pixel in m; maskennormiertes Mittel)."""
    mm = m.astype(np.float32); den = gblur(mm, s); num = gblur(I * mm, s)
    with np.errstate(divide="ignore", invalid="ignore"): c = I / np.where(den > 0.2, num / np.maximum(den, 1e-6), np.nan) - 1
    c = np.where(m & np.isfinite(c), c, 0).astype(np.float32)
    return gblur(c, GLATT_PX) * m


def schattierung(nrm, L, vis=None, amb=AMB):
    S = amb + np.clip(nrm @ L.astype(np.float32), 0, None)
    return S if vis is None else amb + (S - amb) * vis


def korr(a, b, m):
    x, y = a[m].astype(np.float64), b[m].astype(np.float64)
    if len(x) < 100: return float("nan")
    x -= x.mean(); y -= y.mean(); d = math.sqrt((x * x).sum() * (y * y).sum())
    return float((x * y).sum() / d) if d > 0 else float("nan")


def licht_schaetzen(nrm, c_f, m_est, s, amb=AMB, step=2):
    """Gittersuche Azimut x Hoehe (ohne Schlagschatten, verkleinert um step): beste Korrelation c_m(L) ~ c_f auf m_est. -> (az, el, rho)."""
    n_ = nrm[::step, ::step]; cf = c_f[::step, ::step]; me = m_est[::step, ::step]; best = (None, None, -2.0)
    nw = n_[me].mean(0) if me.any() else np.array([0, 0, 1.0])
    for el in EL_WERTE:
        for az in range(0, 360, AZ_SCHRITT):
            L = welt_licht(az, el)
            if L @ nw < 0.05: continue                           # Licht hinter der Wand: nur Himmelslicht, keine Schattierung
            r = korr(kontrast(schattierung(n_, L, amb=amb), me, s / step), cf, me)
            if np.isfinite(r) and r > best[2]: best = (az, el, r)
    return best


def schatten(ray, P3, nrm, m, L, eps=0.02):
    """Sichtbarkeit der Lichtquelle je Pixel in m (Strahl ab P3 + eps*n Richtung L)."""
    vis = np.ones(m.shape, np.float32); idx = np.nonzero(m)
    if len(idx[0]) == 0: return vis
    O = P3[idx] + eps * nrm[idx]; D = np.repeat(L[None, :], len(O), 0)
    hit = ray.intersects_any(O.astype(np.float64), D.astype(np.float64)); vis[idx] = (~hit).astype(np.float32)
    return vis


def rauheit(X, R, s):
    """Konturuebergaenge (4er-Nachbarn) der Maske X im Bereich R, roh und geglaettet -> (roh, glatt)."""
    Xs = gblur(X.astype(np.float32), s) > 0.5
    def tr(Y): return int(((Y[:, 1:] != Y[:, :-1]) & R[:, 1:] & R[:, :-1]).sum() + ((Y[1:] != Y[:-1]) & R[1:] & R[:-1]).sum())
    return tr(X), tr(Xs)


def messen(a):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    t0 = time.time(); G = DT.Geraet(a.code, a.objekt, a.fotosatz, a.cache, DT.BREITE)
    off = G.rahmen(a.rahmen_stl or a.stl)
    mesh = G.FK.stl_laden(a.stl, G.massstab); mesh.apply_translation(-off + G.rv); ray = RayMeshIntersector(mesh)
    welt_zu_stl = off - G.rv
    kx = json.loads(a.zone); fen = json.load(open(a.fenster)); o = np.asarray(fen[kx["wand"]]["o"], float); nn = np.asarray(fen[kx["wand"]]["n"], float); nn /= np.linalg.norm(nn)
    dd = np.asarray(fen[kx["wand"]].get("d") or (-nn[1], nn[0]), float); dd /= np.linalg.norm(dd)
    def ecken(u, z, r): return np.array([[*(o + uu * dd + ww * nn), zz] for uu in (min(u) - r, max(u) + r) for zz in (min(z) - r, max(z) + r) for ww in DT.ZONE_W]) - welt_zu_stl
    Ez, Ek = ecken(kx["u"], kx["z"], a.rand_m), ecken(kx["u"], kx["z"], 0.0)
    licht_alt = {}
    if a.licht: licht_alt = json.load(open(os.path.join(a.licht, "meta.json")))["fotos"]
    kams = G.alle_kameras; vor = []; gruende = {}
    for c in kams:
        aus_, g = G.ausschnitt(c, Ez)
        if aus_ is None: gruende[c["nr"]] = g; continue
        dist = float(np.linalg.norm(Ez.mean(0) - DT.kamera_zentrum(c["R"], np.asarray(c["k"]["t"], float)))); cp = 100 * dist / float(c["k"]["f_px"])
        if cp > a.max_cmpx * 1.5: gruende[c["nr"]] = f"zu grob {cp:.1f} cm/px (Vorauswahl)"; continue
        vor.append((cp, c["nr"], c))
    vor = [c for _, _, c in sorted(vor, key=lambda x: (x[0], x[1]))]          # feinste zuerst (nur Kamera + Zone: fuer alle Varianten gleich)
    if a.max_fotos and len(vor) > a.max_fotos:
        for c in vor[a.max_fotos:]: gruende[c["nr"]] = f"ueber max_fotos {a.max_fotos}"
        vor = vor[:a.max_fotos]
    print(f"  ZONE {kx} (+{a.rand_m} m): {len(vor)} Kameras in der Vorauswahl", flush=True)
    if a.seg_dir: G.seg_sicherstellen(vor, a.seg_dir)
    fotos = {}; zellen = {}
    for i, cam in enumerate(vor):
        r, g = G.foto(cam, mesh, ray, zone=Ez)
        if r is None: gruende[cam["nr"]] = g; continue
        P_ = r["P3"]
        def drin(E): lo, hi = E.min(0), E.max(0); return np.all((P_ >= lo) & (P_ <= hi), axis=-1) & r["hit"]
        inz, ink = drin(Ez), drin(Ek)
        if ink.sum() < MIN_PX: gruende[cam["nr"]] = "Kasten verdeckt/zu klein"; continue
        cp = float(np.median(r["mpp"][ink])) * 100
        if cp > a.max_cmpx: gruende[cam["nr"]] = f"zu grob {cp:.1f} cm/px"; continue
        s = max(2.0, SIGMA_M / (cp / 100)); gm = r["gueltig"] & inz; m_box = gm & ink; m_est = gm & ~ink
        Lf = (r["gray"].astype(np.float32) / 255.0) ** 2.2
        c_f = kontrast(Lf, gm, s); nrm = r["nrm"]
        rec = dict(cmpx=round(cp, 2), px_kasten=int(m_box.sum()), px_rand=int(m_est.sum()))
        ex = exif_zeit_gps(cam["foto"])
        if ex: az_s, el_s = sonnenstand(*ex); rec.update(exif_utc=ex[0].isoformat(), sonne_az=round(az_s, 1), sonne_el=round(el_s, 1))
        if cam["nr"] in licht_alt and licht_alt[cam["nr"]].get("az") is not None:
            az, el, rho_est = licht_alt[cam["nr"]]["az"], licht_alt[cam["nr"]]["el"], licht_alt[cam["nr"]]["rho_est"]; rec["licht_aus"] = a.licht
        elif m_est.sum() >= MIN_PX:
            az, el, rho_est = licht_schaetzen(nrm, c_f, m_est, s)
        else: az = el = None; rho_est = float("nan")
        rec.update(az=az, el=el, rho_est=round(rho_est, 4) if np.isfinite(rho_est) else None)
        if az is not None and m_box.sum() >= MIN_PX:
            L = welt_licht(az, el); vis = schatten(ray, P_, nrm, gm, L); S = schattierung(nrm, L, vis)
            c_m = kontrast(S, gm, s)
            cf, cm = c_f[m_box].astype(np.float64), c_m[m_box].astype(np.float64)
            rec.update(Eff=float((cf * cf).sum()), Emm=float((cm * cm).sum()), Efm=float((cf * cm).sum()), n=int(len(cf)),
                       rho_kasten=round(korr(c_f, c_m, m_box), 4), schatten_anteil=round(float(1 - vis[m_box].mean()), 3))
            keys = DT.zell_schluessel(P_[m_box] + welt_zu_stl)
            u_, s_ = DT.zellen_summen(keys, dict(Eff=cf * cf, Emm=cm * cm, Efm=cf * cm, n=np.ones(len(cf))))
            zellen[cam["nr"]] = dict(keys=u_, **{k: v.astype(np.float32) for k, v in s_.items()})
        # U Silhouette: Modellumriss im Kasten, wo das Foto Himmel kennt
        if r.get("sky") is not None and r["sky"].any():
            import cv2
            b = max(3, int(round(SIL_BAND_M / (cp / 100)))); k_ = np.ones((2 * b + 1, 2 * b + 1), np.uint8)
            um = r["ms"] & r["hit"] & ink
            R_ = cv2.dilate(um.astype(np.uint8), k_).astype(bool) & cv2.dilate(r["sky"].astype(np.uint8), k_).astype(bool)
            if um.sum() >= 30 and R_.sum() >= 500:
                ss = max(2.0, SIL_SIGMA_M / (cp / 100)); fo = ~r["sky"]
                tf, tfs = rauheit(fo, R_, ss); tm, tms = rauheit(r["hit"], R_, ss)
                if min(tf, tfs, tm, tms) >= 20: rec.update(sil_f=tf, sil_fs=tfs, sil_m=tm, sil_ms=tms, sil_px=int(R_.sum()))
        fotos[cam["nr"]] = rec
        if i % 10 == 0: print(f"  [{i + 1}/{len(vor)}] {cam['nr'][:34]} {cp:.1f} cm/px L=({az},{el}) rho_est {rec['rho_est']} rho_k {rec.get('rho_kasten')} {time.time() - t0:.0f} s", flush=True)
    os.makedirs(a.aus, exist_ok=True)
    meta = dict(werkzeug=VERSION, code_sha=DT._sha_datei(os.path.abspath(__file__))[:12], stl=os.path.abspath(a.stl), stl_sha1=DT._sha_datei(a.stl)[:16],
                rahmen_stl=os.path.abspath(a.rahmen_stl or a.stl), zone=kx, rand_m=a.rand_m, max_cmpx=a.max_cmpx, sigma_m=SIGMA_M, amb=AMB,
                licht_aus=a.licht, fotos=fotos, gruende=gruende, laufzeit_s=round(time.time() - t0, 1))
    np.savez_compressed(os.path.join(a.aus, "zellen.npz"), **{f"{n}|{k}": v for n, d in zellen.items() for k, v in d.items()})
    json.dump(meta, open(os.path.join(a.aus, "meta.json"), "w"), indent=1, ensure_ascii=False)
    print(f"SCHATTENRELIEF gemessen {os.path.basename(a.stl)}: {len(fotos)} Fotos, {sum(1 for f in fotos.values() if 'Eff' in f)} mit Licht, "
          f"{sum(1 for f in fotos.values() if 'sil_f' in f)} mit Silhouette, {meta['laufzeit_s']:.0f} s -> {a.aus}", flush=True)
    return 0


# ------------------------------------------------------------------ Auswerten
def kennwerte(f):
    """Je Foto: r, beta, rho (S) und u (Silhouette) oder None."""
    out = {}
    if f.get("Emm", 0) > 0 and f.get("Eff", 0) > 0:
        out.update(r=0.5 * math.log(f["Eff"] / f["Emm"]), beta=f["Efm"] / f["Emm"], rho=f["Efm"] / math.sqrt(f["Eff"] * f["Emm"]))
    if f.get("sil_fs"): out["u"] = math.log(f["sil_f"] / f["sil_fs"]) - math.log(f["sil_m"] / f["sil_ms"])
    return out


def gepaart(A, B, rho_min=RHO_MIN):
    """Gepaarte Differenzen B - A je Foto (nur Fotos, deren Lichtschaetzung in A rho_est >= rho_min hat, fuer S). -> dict je Groesse."""
    out = {}
    for g in ("r", "beta", "u"):
        d = []; va = []
        for k, fa in A.items():
            if k not in B: continue
            if g != "u" and (fa.get("rho_est") is None or fa["rho_est"] < rho_min): continue
            ka, kb = kennwerte(fa), kennwerte(B[k])
            if g in ka and g in kb: d.append(kb[g] - ka[g]); va.append(ka[g])
        d = np.array(d)
        if len(d) >= 2:
            sd = d.std(ddof=1); t = d.mean() / (sd / math.sqrt(len(d))) if sd > 0 else (0.0 if d.mean() == 0 else float("inf") * np.sign(d.mean()))
            out[g] = dict(n=len(d), mittel_a=round(float(np.mean(va)), 4), delta=round(float(d.mean()), 4), median=round(float(np.median(d)), 4),
                          t=round(float(t), 2), plus=int((d > 0).sum()), minus=int((d < 0).sum()))
        else: out[g] = dict(n=len(d))
    return out


def auswerten(a):
    A = json.load(open(os.path.join(a.bezug, "meta.json")))["fotos"]
    ok = [k for k, f in A.items() if f.get("rho_est") is not None and f["rho_est"] >= a.rho_min and "Eff" in f]
    print(f"BEZUG {a.bezug}: {len(A)} Fotos, {len(ok)} mit Licht (rho_est >= {a.rho_min}), {sum(1 for f in A.values() if 'sil_f' in f)} mit Silhouette")
    absolut = {g: [kennwerte(A[k]).get(g) for k in ok] for g in ("r", "beta", "rho")}
    print("  absolut Bezug: " + " ".join(f"{g} {np.median([x for x in v if x is not None]):+.3f}" for g, v in absolut.items() if any(x is not None for x in v)))
    for d in a.dosen:
        B = json.load(open(os.path.join(d, "meta.json")))["fotos"]; P = gepaart(A, B, a.rho_min)
        print(f"  {os.path.basename(d.rstrip('/')):18s} " + " | ".join(f"{g} d {v['delta']:+.4f} t {v['t']:+.2f} ({v['plus']}+/{v['minus']}-, n {v['n']})" if "delta" in v else f"{g} n {v['n']}" for g, v in P.items()))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("messen"); m.add_argument("--stl", required=True); m.add_argument("--rahmen_stl"); m.add_argument("--zone", required=True)
    m.add_argument("--fenster", required=True); m.add_argument("--aus", required=True); m.add_argument("--licht", help="Lichtrichtung je Foto aus diesem Messordner uebernehmen")
    m.add_argument("--code", default=DT.CODE_STANDARD); m.add_argument("--objekt", default="schwabentor-1122"); m.add_argument("--fotosatz", default=DT.FOTOSATZ_STANDARD)
    m.add_argument("--cache", default=DT.CACHE_STANDARD); m.add_argument("--seg_dir"); m.add_argument("--max_cmpx", type=float, default=MAX_CMPX); m.add_argument("--rand_m", type=float, default=RAND_M)
    m.add_argument("--max_fotos", type=int, default=0, help="nur die N feinsten Fotos an der Zone (0 = alle)")
    w = sp.add_parser("auswerten"); w.add_argument("--bezug", required=True); w.add_argument("--dosen", nargs="+", required=True); w.add_argument("--rho_min", type=float, default=RHO_MIN)
    a = ap.parse_args(argv)
    return messen(a) if a.cmd == "messen" else auswerten(a)


if __name__ == "__main__":
    sys.exit(main())
