"""Pruefstein Kanten-Waehler (13.12.2026): vergleicht die Wahl (Ausgaben von tools/kanten_waehler.py punkt) mit der Marken-Triangulation der Codex-Marken. NUR Nachrechnen, nie Eingabe.
Verwandt: tools/kanten_waehler.py, Doku/projekt/pipeline/kanten_waehler_1213/regel_waehler.md.
Aufruf: tools/py tools/versuche/kanten_waehler_1213/pruefstein.py <ausgabeordner> <marken_alle.json> <objekt.json> <doku_ordner>   (liest aus_/an_<P>.json, schreibt pruefstein.json + bild_waehler.jpg)"""
import sys, os, json, glob
import numpy as np, cv2
T = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, T)
import kanten_waehler as KW, anschlussdach_mass as AM, fassade_ein_foto as FE
PUNKTE = [("B", "B"), ("L", "L"), ("R", "R08"), ("SCHLITZ", "SCHLITZ")]


def marken_fotos(v):
    return [(k["foto"], k["markiert_px"]) for k in v["kameras"]] if "kameras" in v else list(v["marken"].items())


def main(ordner, marken, objekt, doku):
    M = json.load(open(marken))["punkte"]; od = os.path.dirname(os.path.abspath(objekt)); fd = KW._fd(od); res = {}; tafeln = []
    for name, datei in PUNKTE:
        Xm = np.array(M[name]["trianguliert_m"], float); mf = marken_fotos(M[name]); Ks = {}
        for foto, _ in mf: Ks[foto] = FE.kamera(os.path.join(od, "messprotokoll", f"K-{foto}.json"))
        for mod in ("aus", "an"):
            d = json.load(open(os.path.join(ordner, f"{mod}_{datei}.json"))); L = d["kandidaten"]
            for o in L:
                X = np.array(o["punkt"]); o["abstand_marke_m"] = round(float(np.linalg.norm(X - Xm)), 3)
                px = [float(np.hypot(*(np.array(AM.projektion(Ks[f])[2](X[None])[:2]).ravel() - np.array(AM.projektion(Ks[f])[2](Xm[None])[:2]).ravel()))) for f, _ in mf]
                o["abstand_marke_px_median"] = round(float(np.median(px)), 1)
            im = min(range(len(L)), key=lambda i: L[i]["abstand_marke_m"]); iw = min(range(len(L)), key=lambda i: L[i]["rang"]); iv = max(range(len(L)), key=lambda i: (L[i]["stimmen_peilung"], -L[i]["rang"]))
            rv = sorted(range(len(L)), key=lambda i: (-L[i]["stimmen_peilung"], i)); rang_stimmen = {i: q + 1 for q, i in enumerate(rv)}
            loo = {}
            for lab, gw in [("nur K1", (1, 0, 0, 0)), ("nur K2", (0, 1, 0, 0)), ("nur K3", (0, 0, 1, 0)), ("nur K4", (0, 0, 0, 1)), ("ohne K1", (0, 1, 1, 1)), ("ohne K2", (1, 0, 1, 1)), ("ohne K3", (1, 1, 0, 1)), ("ohne K4", (1, 1, 1, 0))]:
                r = KW.rang_mit(L, gw); loo[lab] = r[im]
            res[f"{name}_{mod}"] = dict(n_kand=len(L), gewaehlt=iw, marken_kandidat=im, stimmenfavorit=iv, abstand_gewaehlt_m=L[iw]["abstand_marke_m"], abstand_gewaehlt_px=L[iw]["abstand_marke_px_median"],
                abstand_marken_kandidat_m=L[im]["abstand_marke_m"], rang_waehler_marken_kandidat=L[im]["rang"], rang_stimmen_marken_kandidat=rang_stimmen[im], rang_waehler_stimmenfavorit=L[iv]["rang"],
                T1=bool(iw == im and L[iw]["abstand_marke_m"] <= 0.15), marken_kandidat_innerhalb_015=bool(L[im]["abstand_marke_m"] <= 0.15), rang_marken_kandidat_leave_one_out=loo,
                kriterien_gewaehlt={k: L[iw][k] for k in ("k1", "k2", "k3", "k4", "wertung", "stimmen_peilung")}, kriterien_marken_kandidat={k: L[im][k] for k in ("k1", "k2", "k3", "k4", "wertung", "stimmen_peilung")},
                kriterien_stimmenfavorit={k: L[iv][k] for k in ("k1", "k2", "k3", "k4", "wertung", "stimmen_peilung")})
            if mod == "aus": tafeln.append((name, mf, L, iw, im, iv, Ks, fd))
    json.dump(res, open(os.path.join(doku, "pruefstein.json"), "w"), indent=1, ensure_ascii=False)
    bilder = []
    for name, mf, L, iw, im, iv, Ks, fd in tafeln:                                                                    # Foto mit gutem Blick: das Marken-Foto mit der groessten Streuung der Kandidaten
        best = None
        for foto, px in mf:
            pr = AM.projektion(Ks[foto])[2]; uv = np.array([np.array(pr(np.array(o["punkt"])[None])[:2]).ravel() for o in L]); s = float(np.ptp(uv, axis=0).max())
            if best is None or s > best[0]: best = (s, foto, uv)
        s, foto, uv = best; p = (sorted(glob.glob(os.path.join(fd, glob.escape(foto) + ".*"))) or sorted(glob.glob(os.path.join(fd, glob.escape(foto) + "_*"))))[0]
        im_ = cv2.imread(p); c = uv.mean(0); h = int(max(120, s * 0.9 + 60)); x0, y0 = int(c[0] - h * 4 / 3), int(c[1] - h); x1, y1 = int(c[0] + h * 4 / 3), int(c[1] + h)
        pad = cv2.copyMakeBorder(im_, 400, 400, 400, 400, cv2.BORDER_CONSTANT); cr = pad[y0 + 400:y1 + 400, x0 + 400:x1 + 400]; f = 800.0 / cr.shape[1]; cr = cv2.resize(cr, (800, int(cr.shape[0] * f)))
        for i, o in enumerate(L):
            x = int((uv[i, 0] - x0) * f); y = int((uv[i, 1] - y0) * f)
            if i == iv: cv2.circle(cr, (x, y), 22, (0, 0, 255), 3)
            if i == im: cv2.circle(cr, (x, y), 15, (255, 80, 0), 3)
            if i == iw: cv2.circle(cr, (x, y), 9, (0, 220, 0), -1)
            else: cv2.circle(cr, (x, y), 4, (255, 255, 255), -1)
            cv2.putText(cr, str(i + 1), (x + 12, y - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2, cv2.LINE_AA)
        r = res[f"{name}_aus"]; t1 = f"{name}: gewaehlt #{iw + 1} (gruen)  Marke #{im + 1} (blau)  Stimmen #{iv + 1} (rot)"; t2 = f"Foto {foto[-22:]}  Abstand Wahl-Marke {r['abstand_gewaehlt_m']} m  T1 {'JA' if r['T1'] else 'NEIN'}"
        cv2.rectangle(cr, (0, 0), (800, 64), (0, 0, 0), -1); cv2.putText(cr, t1, (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 2, cv2.LINE_AA); cv2.putText(cr, t2, (6, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 255, 200), 2, cv2.LINE_AA)
        bilder.append(cv2.resize(cr, (800, 620)))
    z = np.vstack([np.hstack(bilder[:2]), np.hstack(bilder[2:])]); cv2.imwrite(os.path.join(doku, "bild_waehler.jpg"), z, [cv2.IMWRITE_JPEG_QUALITY, 70])
    for k, r in res.items(): print(k, "T1", r["T1"], f"gew #{r['gewaehlt'] + 1} Marke #{r['marken_kandidat'] + 1} Stimm #{r['stimmenfavorit'] + 1}", f"d_gew {r['abstand_gewaehlt_m']} m/{r['abstand_gewaehlt_px']} px d_marke {r['abstand_marken_kandidat_m']} m",
                 f"Rang W/S Marke {r['rang_waehler_marken_kandidat']}/{r['rang_stimmen_marken_kandidat']} Rang W Stimmenfav {r['rang_waehler_stimmenfavorit']}")
    for k, r in res.items(): print(k, "LOO Rang Marken-Kandidat", r["rang_marken_kandidat_leave_one_out"])


if __name__ == "__main__":
    main(*sys.argv[1:5])
