#!/usr/bin/env python3
"""relief_wolke_gegen_kanten.py <relief_scan.npz> <kam.json> <stabil_ordner> <aus_ordner> [--wand w00] [--dmax 0.30] [--schritt 0.01] [--zelle 0.02]
                                [--maske_roh ORDNER] [--cos 0.5] [--dist 25] [--min_fotos 3] [--min_spreiz 20] [--sigma 0.24]

MESSUNG 16.12.2026 (Planschritt P-S, Methoden-Review 16.12. R2): Wie weit weicht die Relieftiefe, die die Kette heute aus der dichten Wolke nimmt
(Tiefpass des Scan-Reliefs, tools/relief_aus_fotos_mono.py Z. 12-15, Gauss sigma = trenn/2,5 = 0,24 m), von einer Tiefe aus FOTOKANTEN ab?
NUR MESSEN - aendert kein Modell, schreibt nur in <aus_ordner>. CPU (cv2.remap), 0 MiB GPU.

Foto-Seite (unabhaengig von der Wolke bis auf den Suchmittelpunkt):
  Ebenen-Sweep auf den Stabilkarten (Kantenstufe, gleiche Karten wie tools/kanten_tiefe_sweep_flaeche.py, Stoermaske wie dort):
  je Wandzelle (2 cm) und Tiefe d in [-dmax, +dmax] (1 cm) vor der Referenzebene des Reliefs: in wie vielen Fotos liegt an der Projektion eine
  stabile Kante (Wert >= 0,4*255, 1 px Toleranz)? Zelle gilt als FOTOKANTEN-Tiefe, wenn am besten d:
    >= --min_fotos Fotos treffen, Treffer-Anteil der sehenden Fotos >= 0,4, die treffenden Fotos >= --min_spreiz Grad auseinander (Azimut oder Hoehe),
    und der Gipfel eindeutig ist (bester Wert >= 1,25 x bester Wert ausserhalb +-4 cm).
  Die Referenzebene (ebene_abstand_m + trend_je_m des Scan-Reliefs) ist nur Suchmittelpunkt (Wolke = Lage-Veto), die Tiefe kommt aus der Kantenuebereinstimmung.
Vergleich:
  (a) an den Kantenzellen: Scan-Relief roh (Wolke) gegen Fotokanten-Tiefe;
  (b) auf Tiefpass-Skala: Gauss-Tiefpass (sigma) der Wolke gegen gewichteten Gauss-Tiefpass der Kantentiefen (nur wo Kantengewicht reicht);
  (c) Wiederholbarkeit der Foto-Seite: Kameras in zwei Haelften (abwechselnd nach Azimut) -> Foto A gegen Foto B (Rauschboden der Methode).
Ausgabe: messung.json, karte.png (Wolke | Foto-Sweep | Differenz, gleicher Ausschnitt), felder.npz.
"""
import sys, os, json, argparse, time, numpy as np, cv2

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def gauss_maske(x, m, s):
    """normierter Gauss-Tiefpass nur ueber die Maske m (wie relief_aus_fotos_mono.gauss_maske): (glatt, gewicht)."""
    k = int(4 * s) | 1
    w = cv2.GaussianBlur(m.astype(np.float64), (k, k), s); v = cv2.GaussianBlur(np.where(m, x, 0.0), (k, k), s)
    return v / np.maximum(w, 1e-9), w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("relief"); ap.add_argument("kam"); ap.add_argument("stabil"); ap.add_argument("aus")
    ap.add_argument("--wand", default="w00"); ap.add_argument("--dmax", type=float, default=0.30); ap.add_argument("--schritt", type=float, default=0.01)
    ap.add_argument("--zelle", type=float, default=0.02); ap.add_argument("--maske_roh", default=None); ap.add_argument("--cos", type=float, default=0.5)
    ap.add_argument("--dist", type=float, default=25.0); ap.add_argument("--min_fotos", type=int, default=3); ap.add_argument("--min_spreiz", type=float, default=20.0)
    ap.add_argument("--sigma", type=float, default=0.24); ap.add_argument("--hit", type=float, default=0.4)
    a = ap.parse_args(); os.makedirs(a.aus, exist_ok=True); T0 = time.time()
    Z = dict(np.load(a.relief)); rel = Z["rel"].astype(np.float64); H, W = rel.shape; rp = float(Z["px"]); u0 = float(Z["u0"]); z0 = float(Z["z0"])
    A = Z["a"]; t = Z["t"]; n = Z["n"]; tu, tz = [float(v) for v in Z["trend_je_m"]]
    assert abs(rp - a.zelle) < 1e-9, "Zelle = Rasterweite des Scan-Reliefs"
    jj, ii = np.meshgrid(np.arange(W), np.arange(H)); U = u0 + (jj + 0.5) * rp; ZZ = z0 + H * rp - (ii + 0.5) * rp
    dpl = float(Z["ebene_abstand_m"]) + tu * (U - u0) - tz * ((z0 + H * rp) - ZZ)            # Referenzebene d(u,z) (relief_einsatz.py Z. 189)
    echt = (np.abs(rel) > 1e-6)
    for k in ("putz", "generiert", "oeffnung", "vordergrund"):
        if k in Z: echt &= ~Z[k].astype(bool)
    K = json.load(open(a.kam)); fs = [f for f in sorted(K) if os.path.exists(os.path.join(a.stabil, os.path.splitext(f)[0] + ".png"))]
    nn = np.array([n[0], n[1], 0.0]); Pc = np.array([A[0] + (U.mean()) * t[0], A[1] + U.mean() * t[1], ZZ.mean()])
    wahl = []
    for f in fs:
        c = K[f]; C = np.array(c["C"]); v = Pc - C; dist = np.linalg.norm(v); cf = -(v @ nn) / dist
        if cf >= a.cos and dist <= a.dist: wahl.append(f)
    sys.path.insert(0, HIER); import stoer_sicht as SS
    V = [cv2.imread(os.path.join(a.stabil, os.path.splitext(f)[0] + ".png"), 0) for f in wahl]
    smb = SS.karten_maskieren(V, wahl, a.maske_roh) if a.maske_roh else dict(maskiert=0)
    HIT = [cv2.dilate((v >= 255 * a.hit).astype(np.uint8), np.ones((3, 3), np.uint8)) for v in V]
    D = np.arange(-a.dmax, a.dmax + 1e-9, a.schritt); ND = len(D); NC = len(wahl)
    print(f"Wand {a.wand}: {W}x{H} Zellen, {NC} Fotos (cos>={a.cos}, <= {a.dist} m), {ND} Tiefen, Stoermaske {smb.get('maskiert')}", flush=True)
    Xb = A[0] + U * t[0]; Yb = A[1] + U * t[1]
    # Kamerawinkel je Zelle (Azimut in der Wand-Normalenebene, Hoehenwinkel), Haelfte A/B abwechselnd nach mittlerem Azimut
    az_m = []
    for f in wahl:
        C = np.array(K[f]["C"]); v = C - Pc; az_m.append(np.degrees(np.arctan2(v @ np.array([t[0], t[1], 0]), v @ nn)))
    rang = np.argsort(az_m); haelfte = np.zeros(NC, int); haelfte[rang[1::2]] = 1
    S = np.zeros((3, ND, H, W), np.int16)          # Treffer: alle, Haelfte A, Haelfte B
    NV = np.zeros((3, H, W), np.int16)             # sehende Fotos (in Bild, vor Kamera) an d = 0
    AZ = np.full((ND, H, W, 2), np.nan, np.float32); EL = np.full((ND, H, W, 2), np.nan, np.float32)   # min/max Azimut/Hoehe der treffenden Fotos (alle)
    for j, f in enumerate(wahl):
        c = K[f]; R = np.array(c["Rn"]); tt = np.array(c["tn"]); C = np.array(c["C"]); fl = float(c["f"]); cx = float(c["cx"]); cy = float(c["cy"]); k1 = float(c["params"][3])
        hh, ww = HIT[j].shape; sj = ww / float(c["W"])
        X0 = Xb + dpl * n[0]; Y0 = Yb + dpl * n[1]; vx = C[0] - X0; vy = C[1] - Y0; vz = C[2] - ZZ
        az = np.degrees(np.arctan2(vx * t[0] + vy * t[1], vx * n[0] + vy * n[1])).astype(np.float32); el = np.degrees(np.arctan2(vz, np.hypot(vx, vy))).astype(np.float32)
        for di, d in enumerate(D):
            dd = dpl + d; X = Xb + dd * n[0]; Y = Yb + dd * n[1]
            Xc = R[0, 0] * X + R[0, 1] * Y + R[0, 2] * ZZ + tt[0]; Yc = R[1, 0] * X + R[1, 1] * Y + R[1, 2] * ZZ + tt[1]; Zc = R[2, 0] * X + R[2, 1] * Y + R[2, 2] * ZZ + tt[2]
            x = Xc / np.maximum(Zc, 0.3); y = Yc / np.maximum(Zc, 0.3); q = 1 + k1 * (x * x + y * y)
            mx = ((fl * x * q + cx) * sj).astype(np.float32); my = ((fl * y * q + cy) * sj).astype(np.float32)
            drin = (Zc > 0.3) & (mx >= 0) & (my >= 0) & (mx < ww - 1) & (my < hh - 1)
            h = (cv2.remap(HIT[j], mx, my, cv2.INTER_NEAREST, borderValue=0) > 0) & drin
            if di == ND // 2:
                NV[0] += drin; NV[1 + haelfte[j]] += drin
            S[0, di] += h; S[1 + haelfte[j], di] += h
            AZ[di, ..., 0] = np.where(h, np.fmin(AZ[di, ..., 0], az), AZ[di, ..., 0]); AZ[di, ..., 1] = np.where(h, np.fmax(AZ[di, ..., 1], az), AZ[di, ..., 1])
            EL[di, ..., 0] = np.where(h, np.fmin(EL[di, ..., 0], el), EL[di, ..., 0]); EL[di, ..., 1] = np.where(h, np.fmax(EL[di, ..., 1], el), EL[di, ..., 1])
        if j % 10 == 0: print(f"  Foto {j + 1}/{NC} {time.time() - T0:.0f}s", flush=True)

    def entscheiden(Sx, NVx, mit_spreiz):
        best = Sx.argmax(0); sb = np.take_along_axis(Sx, best[None], 0)[0].astype(np.float64)
        di = np.arange(ND)[:, None, None]; weit = np.abs(di - best[None]) * a.schritt >= 0.04 - 1e-9
        s2 = np.where(weit, Sx, 0).max(0).astype(np.float64)
        ok = (sb >= a.min_fotos) & (sb >= 0.4 * np.maximum(NVx, 1)) & (sb >= 1.25 * s2) & echt
        if mit_spreiz:
            # Spreizung QUER zur Kante (Blendenproblem, Lauf 1 16.12.: waagerechte Fugen mit nur seitlich versetzten Fotos gaben rot/blaue Doppelbaender):
            # Kantenrichtung je Zelle aus dem Strukturtensor der Trefferkarte; waagerechte Kante -> Hoehenwinkel-Spreizung, senkrechte -> Azimut-Spreizung.
            azb = np.take_along_axis(AZ, best[None, ..., None].repeat(2, -1), 0)[0]; elb = np.take_along_axis(EL, best[None, ..., None].repeat(2, -1), 0)[0]
            sm = cv2.GaussianBlur(Sx.max(0).astype(np.float32), (0, 0), 1.0); gx = cv2.Sobel(sm, cv2.CV_32F, 1, 0); gy = cv2.Sobel(sm, cv2.CV_32F, 0, 1)
            jxx = cv2.GaussianBlur(gx * gx, (0, 0), 2.0); jyy = cv2.GaussianBlur(gy * gy, (0, 0), 2.0)
            spr_az = np.nan_to_num(azb[..., 1] - azb[..., 0]); spr_el = np.nan_to_num(elb[..., 1] - elb[..., 0])
            spr = np.where(jyy > jxx, spr_el, spr_az); ok &= spr >= a.min_spreiz
            # Lauf 2 16.12.: Kantenzellen bildeten weiter rot/blaue Doppelbaender (Nachbarzellen neben der Kante treffen bei falscher Tiefe dieselbe Kante).
            # Nicht-Maximum-Unterdrueckung QUER zur Kante: Zelle nur, wenn ihr Trefferwert >= den Nachbarn +-1/+-2 Zellen senkrecht zur Kante.
            sp = np.pad(sb, 2, constant_values=-1); Hh_, Ww_ = sb.shape
            nms_v = np.ones_like(ok); nms_h = np.ones_like(ok)
            for k in (1, 2):
                nms_v &= (sb >= sp[2 - k:2 - k + Hh_, 2:2 + Ww_]) & (sb >= sp[2 + k:2 + k + Hh_, 2:2 + Ww_])
                nms_h &= (sb >= sp[2:2 + Hh_, 2 - k:2 - k + Ww_]) & (sb >= sp[2:2 + Hh_, 2 + k:2 + k + Ww_])
            ok &= np.where(jyy > jxx, nms_v, nms_h)
        else: spr = None
        return D[best], ok, sb, spr

    dF, okF, sbF, sprF = entscheiden(S[0], NV[0], True)
    dA, okA, _, _ = entscheiden(S[1], NV[1], True); dB, okB, _, _ = entscheiden(S[2], NV[2], True)
    # Wolke: Scan-Relief roh und Tiefpass wie relief_aus_fotos_mono (Gauss sigma = trenn/2,5 auf 'echt')
    sg = a.sigma / rp
    wl, ww_ = gauss_maske(rel, echt, sg)
    fl_, fw = gauss_maske(np.where(okF, dF, 0.0), okF, sg)
    gilt = echt & (fw >= 0.02)                       # Kantengewicht: >= 2 % der Zellen im Gauss-Fenster sind Kantenzellen
    def stat(x, m):
        v = np.abs(x[m]);
        if v.size == 0: return dict(n=0)
        return dict(n=int(v.size), median_cm=round(float(np.median(v)) * 100, 2), p90_cm=round(float(np.percentile(v, 90)) * 100, 2),
                    ueber_1cm=round(float((v > 0.01).mean()), 3), ueber_2cm=round(float((v > 0.02).mean()), 3), ueber_3_5cm_H0_0_4mm=round(float((v > 0.035).mean()), 3),
                    ueber_7cm_H0_0_8mm=round(float((v > 0.07).mean()), 3))
    # (a) roh an Kantenzellen: Versatz (Median) getrennt ausweisen
    off_a = float(np.median((rel - dF)[okF])) if okF.any() else 0.0
    # (b) Tiefpass
    diff_b = wl - fl_; off_b = float(np.median(diff_b[gilt])) if gilt.any() else 0.0
    # (c) Foto A gegen Foto B
    beide = okA & okB; off_c = float(np.median((dA - dB)[beide])) if beide.any() else 0.0
    fA, wA = gauss_maske(np.where(okA, dA, 0.0), okA, sg); fB, wB = gauss_maske(np.where(okB, dB, 0.0), okB, sg); giltAB = echt & (wA >= 0.02) & (wB >= 0.02)
    # erfindet / verschluckt (Tiefpass, nach Versatz): Wolke |lp| > 2 cm wo Foto |lp| < 1 cm und umgekehrt (je relativ zum Feldmedian)
    wc = wl - np.median(wl[gilt]) if gilt.any() else wl; fc = fl_ - np.median(fl_[gilt]) if gilt.any() else fl_
    erfindet = gilt & (np.abs(wc) > 0.02) & (np.abs(fc) < 0.01); verschluckt = gilt & (np.abs(fc) > 0.02) & (np.abs(wc) < 0.01)
    kor = float(np.corrcoef(wc[gilt], fc[gilt])[0, 1]) if gilt.sum() > 10 else None
    # Zonen: Hoehenbaender
    zonen = {}
    for z_a, z_b in [(0, 3), (3, 6), (6, 9.1)]:
        m = gilt & (ZZ >= z_a) & (ZZ < z_b); zonen[f"z{z_a}-{z_b}"] = dict(stat(diff_b - off_b, m), kantenzellen=int((okF & (ZZ >= z_a) & (ZZ < z_b)).sum()))
    E = dict(wand=a.wand, relief=a.relief, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), fotos=len(wahl), fotos_liste=wahl, stoermaske=smb.get("maskiert"),
             zellen_echt=int(echt.sum()), zellen_feld=int(H * W), zelle_m=rp, tiefen=[float(D[0]), float(D[-1]), a.schritt],
             kantenzellen=int(okF.sum()), kantenzellen_anteil_echt=round(float(okF.sum() / max(echt.sum(), 1)), 3),
             treffer_median=float(np.median(sbF[okF])) if okF.any() else 0, spreizung_median_grad=float(np.nanmedian(sprF[okF])) if okF.any() else 0,
             a_roh_an_kanten=dict(versatz_median_cm=round(off_a * 100, 2), ohne_versatz=stat(rel - dF - off_a, okF), mit_versatz=stat(rel - dF, okF)),
             b_tiefpass=dict(sigma_m=a.sigma, zellen=int(gilt.sum()), anteil_echt=round(float(gilt.sum() / max(echt.sum(), 1)), 3), versatz_median_cm=round(off_b * 100, 2),
                             ohne_versatz=stat(diff_b - off_b, gilt), mit_versatz=stat(diff_b, gilt), korrelation_relief=kor,
                             wolke_erfindet_anteil=round(float(erfindet.sum() / max(gilt.sum(), 1)), 3), wolke_verschluckt_anteil=round(float(verschluckt.sum() / max(gilt.sum(), 1)), 3),
                             hub_p5_p95_wolke_cm=round(float(np.ptp(np.percentile(wc[gilt], [5, 95]))) * 100, 2) if gilt.any() else None,
                             hub_p5_p95_foto_cm=round(float(np.ptp(np.percentile(fc[gilt], [5, 95]))) * 100, 2) if gilt.any() else None, zonen=zonen),
             c_foto_wiederholbarkeit=dict(haelfte_fotos=[int((haelfte == 0).sum()), int((haelfte == 1).sum())], kantenzellen_beide=int(beide.sum()),
                                          versatz_cm=round(off_c * 100, 2), roh_ohne_versatz=stat(dA - dB - off_c, beide),
                                          tiefpass=stat((fA - fB) - (np.median((fA - fB)[giltAB]) if giltAB.any() else 0), giltAB)),
             sekunden=round(time.time() - T0, 1))
    json.dump(E, open(os.path.join(a.aus, "messung.json"), "w"), indent=1, ensure_ascii=False)
    np.savez_compressed(os.path.join(a.aus, "felder.npz"), wolke_roh=rel.astype(np.float32), wolke_lp=wl.astype(np.float32), foto_d=np.where(okF, dF, np.nan).astype(np.float32),
                        foto_lp=fl_.astype(np.float32), gilt=gilt, echt=echt, ok=okF, treffer=sbF.astype(np.int16), fotoA=np.where(okA, dA, np.nan).astype(np.float32), fotoB=np.where(okB, dB, np.nan).astype(np.float32))
    # Bild: Wolke-Tiefpass | Foto-Kantentiefe (Punkte) | Foto-Tiefpass | Differenz (nach Versatz), gleicher Ausschnitt, Skala +-5 cm
    def farbe(x, m, s=0.05):
        v = np.clip((x + s) / (2 * s), 0, 1); im = cv2.applyColorMap((v * 255).astype(np.uint8), cv2.COLORMAP_JET); im[~m] = (40, 40, 40); return im
    sc = 2
    tafeln = [("Wolke Tiefpass (heute)", farbe(wc, gilt)), ("Fotokanten-Tiefe je Kantenzelle", farbe(np.where(okF, dF - off_b - (np.median(fl_[gilt]) if gilt.any() else 0), 0), okF)),
              ("Foto-Sweep Tiefpass", farbe(fc, gilt)), ("Differenz Wolke-Foto", farbe(diff_b - off_b, gilt))]
    rows = []
    for name, im in tafeln:
        im = cv2.resize(im, (W * sc, H * sc), interpolation=cv2.INTER_NEAREST); kopf = np.full((40, W * sc, 3), 255, np.uint8)
        cv2.putText(kopf, name, (6, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 0, 0), 2); rows.append(np.vstack([kopf, im]))
    leiste = np.full((60, W * sc * 4 + 30, 3), 255, np.uint8)
    for i in range(256): leiste[10:35, 20 + i * 2:22 + i * 2] = cv2.applyColorMap(np.array([[i]], np.uint8), cv2.COLORMAP_JET)[0, 0]
    cv2.putText(leiste, "-5 cm (hinter)          0          +5 cm (vor)   grau = keine Daten / kein Kantenbeleg; Wand " + a.wand + f", {len(wahl)} Fotos",
                (20, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
    sp = np.full((rows[0].shape[0], 10, 3), 255, np.uint8)
    bild = np.hstack([rows[0], sp, rows[1], sp, rows[2], sp, rows[3]]); bild = np.vstack([bild, cv2.resize(leiste, (bild.shape[1], 60))])
    cv2.imwrite(os.path.join(a.aus, "karte.png"), bild)
    print(json.dumps({k: E[k] for k in ("kantenzellen", "kantenzellen_anteil_echt", "a_roh_an_kanten", "b_tiefpass", "c_foto_wiederholbarkeit")}, ensure_ascii=False)[:3000])
    return 0


if __name__ == "__main__": sys.exit(main())
