"""Kanten-Waehler (13.12.2026, Plan F, Zweig kanten-waehler-1213): waehlt unter den Kandidaten einer Ecken-Peilung den gemeinten Eckpunkt OHNE Klick.
Verwandt: tools/ecken_peilung.py (Kandidaten, Sicht), tools/tor_meter.py (Meter), tools/ecken_fotowahl.py, Doku/projekt/pipeline/kanten_waehler_1213/regel_waehler.md (VORAB festgelegte Regel).

Warum: die Stimmenzahl (Fotos je Kandidat) waehlt an der rechten Traufe die falsche Stein-Putz-Kante (17 Stimmen) statt Dach-trifft-Wand (14). Der Waehler wertet je Kandidat
vier unabhaengige Kriterien (je 0..1, gleiche Gewichte, nicht getunt): K1 Zwei-Kanten-Test im 16-px-Fenster an der Projektion (zwei Kantenrichtungen >= 30 Grad statt einer durchlaufenden
Kante), K2 Verdeckungsfreiheit (Strahl gegen Modell-STL), K3 Triangulationsrestfehler in Metern (tor_meter), K4 Foto-Spreizung. Wertung = Mittel; Rang absteigend; Stimmenzahl nur Information.
Gestalt nur aus Fotokanten; das Modell-STL dient allein der Verdeckung.

Aufruf (Bibliothek): bewerten(punkte, fotos, zentrum, radius, radius_z=None, mesh=None) -> Liste dict je Kandidat (k1..k4, wertung, rang); waehle(liste, wert_min) -> Eintrag oder None.
Aufruf (CLI): tools/py tools/kanten_waehler.py punkt <n_X.json> <objekt.json> <stl> --aus <out.json> [--verdeckung_an]
              tools/py tools/kanten_waehler.py stellen <stellen.json> <objekt.json> <stl> --aus <out.jsonl> [--nur ID,ID]
rc 0 gewaehlt (Wertung >= WERT_MIN), 3 keine gueltige Wahl."""
import sys, os, json, math, argparse, time
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ecken_peilung as EP
import tor_meter as TM

FENSTER_PX = 8           # Halbfenster des Zwei-Kanten-Tests: 16 x 16 px im auf <= 1600 px verkleinerten Bild (Auftrag 13.12.)
WINKEL_MIN = 30.0        # Grad zwischen den zwei Kantenrichtungen (Auftrag)
ZWEIT_ENERGIE = 0.15     # Energieanteil der zweiten Richtung (wie RICHT_ZWEIT der Peilung, aus ecken_richtung_1213 uebernommen; Arbeitswert)
BETRAG_MIN = 0.3         # Gradientenbetrag (auf p95 des Fotos normiert), ab dem ein Pixel zum Richtungshistogramm zaehlt (Arbeitswert)
SPREIZ_SOLL = 30.0       # Grad (Auftrag K4)
VERDECK_TOL_M = 0.3      # m: Strahl trifft die Wand bis hierher vor dem Punkt = noch frei (wie nullverteilung.sicht)
WERT_MIN = None          # Gueltigkeit: wird aus den 6 echten Stellen gesetzt (regel_waehler.md), Standard None = nur Rang
GEWICHTE = (0.25, 0.25, 0.25, 0.25)   # K1..K4 gleich, NIE an den vier Punkten getunt


def felder(gray):
    """Gradientenfelder wie EP.kandidaten (Bild <= 1600 px, p95-normiert) -> (gx, gy, lam2 (kleinerer Eigenwert, SIGMA_T), Massstab s)."""
    h, w = gray.shape; s = min(1.0, EP.BILD_MAX / max(h, w)); g = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else gray
    g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.0); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    ref = max(float(np.percentile(np.hypot(gx, gy), 95)), EP.REF_MIN); gx, gy = gx / ref, gy / ref
    jxx = cv2.GaussianBlur(gx * gx, (0, 0), EP.SIGMA_T); jyy = cv2.GaussianBlur(gy * gy, (0, 0), EP.SIGMA_T); jxy = cv2.GaussianBlur(gx * gy, (0, 0), EP.SIGMA_T)
    return gx, gy, 0.5 * (jxx + jyy) - np.sqrt(0.25 * (jxx - jyy) ** 2 + jxy ** 2), s


def zwei_kanten(F, u, v):
    """K1 je Foto: True, wenn im 16-px-Fenster um die (verzeichnete) Projektion (u, v) (Originalpixel) zwei deutlich verschiedene Kantenrichtungen liegen.
    (a) kleinerer Eigenwert >= ECK_MIN irgendwo im Fenster, (b) Orientierungshistogramm: zweite Spitze >= WINKEL_MIN Grad von der ersten mit >= ZWEIT_ENERGIE der Energie. -> (bool, Info)"""
    gx, gy, lam2, s = F; x = int(round(u * s)); y = int(round(v * s)); H, W = lam2.shape; x0, x1, y0, y1 = max(0, x - FENSTER_PX), min(W, x + FENSTER_PX + 1), max(0, y - FENSTER_PX), min(H, y + FENSTER_PX + 1)
    if x1 - x0 < 5 or y1 - y0 < 5: return False, dict(grund="Fenster ausserhalb")
    l2 = float(lam2[y0:y1, x0:x1].max()); ax = gx[y0:y1, x0:x1].ravel(); ay = gy[y0:y1, x0:x1].ravel(); b = np.hypot(ax, ay); m = b >= BETRAG_MIN
    info = dict(lam2=round(l2, 3), pixel=int(m.sum()))
    if l2 < EP.ECK_MIN or m.sum() < 6: return False, dict(info, grund="kleinerer Eigenwert zu klein" if l2 < EP.ECK_MIN else "zu wenig Kantenpixel")
    ori = (np.degrees(np.arctan2(ay[m], ax[m])) % 180.0); e = np.bincount((ori // 5).astype(int) % 36, weights=b[m] ** 2, minlength=36); tot = float(e.sum())
    es = e + np.roll(e, 1) + np.roll(e, -1); p1 = int(np.argmax(es)); d = np.minimum(np.abs(np.arange(36) - p1), 36 - np.abs(np.arange(36) - p1)) * 5.0
    cand = np.where(d >= WINKEL_MIN, es, -1.0); p2 = int(np.argmax(cand)); anteil = float(cand[p2]) / max(tot, 1e-9); wk = float(d[p2])
    ok = bool(cand[p2] > 0 and anteil >= ZWEIT_ENERGIE); return ok, dict(info, winkel=wk, zweit_anteil=round(anteil, 3))


def _spreizung(Cs, X):
    D = [(c - X) / np.linalg.norm(c - X) for c in Cs]; w = 0.0
    for i in range(len(D)):
        for j in range(i + 1, len(D)): w = max(w, math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(D[i], D[j])))))))
    return w


def bewerten(punkte, fotos, zentrum, radius, radius_z=None, mesh=None, gewichte=GEWICHTE, log=lambda *a: None):
    """punkte: (n,3) Kandidaten; fotos: Liste dict(name, K, gray). -> Liste dict je Kandidat mit stimmen, k1..k4, wertung, rang (1 = bester). mesh (trimesh) fuer K2; ohne mesh K2 = 1 (Eintrag 'k2_ohne_modell')."""
    AM = EP._AM(); P = np.asarray(punkte, float).reshape(-1, 3); n = len(P); zentrum = np.asarray(zentrum, float); rmax = max(radius, radius_z or 0)
    ri = EP.ray_modell(mesh) if mesh is not None else None; N = EP.flaechennormale(mesh, zentrum) if mesh is not None else None
    Cs = []
    for f in fotos: R, t, _ = AM.projektion(f["K"]); Cs.append(-R.T @ t)
    im = np.zeros((n, len(fotos)), bool); fr = np.ones((n, len(fotos)), bool); uv = np.zeros((n, len(fotos), 2))
    for j, f in enumerate(fotos):
        W, H = (f["K"].get("bild") or [2 * f["K"]["cx"], 2 * f["K"]["cy"]])[:2]; u, v, zc = AM.projektion(f["K"])[2](P)
        im[:, j] = (zc > 0.5) & (u >= 0) & (u < W) & (v >= 0) & (v < H); uv[:, j, 0] = u; uv[:, j, 1] = v
    if ri is not None:
        for i in range(n):
            g = EP.sicht_frei(ri, Cs, P[i], N, VERDECK_TOL_M); fr[i] = np.array([x == "" for x in g])
    k1n = np.zeros(n); k1d = np.zeros(n); stimm = [[] for _ in range(n)]; res_px = [[] for _ in range(n)]; k1info = [[] for _ in range(n)]
    for j, f in enumerate(fotos):                                                                                              # Foto aussen: Felder einmal rechnen, dann verwerfen
        if not im[:, j].any(): continue
        F = felder(f["gray"]); c, _, rp = EP.kandidaten(f["gray"], f["K"], zentrum, rmax)
        for i in range(n):
            if not im[i, j]: continue
            if len(c):
                dd = float(np.min(np.hypot(c[:, 0] - uv[i, j, 0], c[:, 1] - uv[i, j, 1])))
                if dd <= EP.TOL_PX: stimm[i].append(j); res_px[i].append(dd)
            if fr[i, j]:
                ok, info = zwei_kanten(F, uv[i, j, 0], uv[i, j, 1]); k1d[i] += 1; k1n[i] += ok; k1info[i].append(dict(foto=f["name"], ok=ok, **{k: v for k, v in info.items() if k != "pixel"}))
        del F
    out = []
    for i in range(n):
        k1 = float(k1n[i] / k1d[i]) if k1d[i] else 0.0; n_im = int(im[i].sum()); k2 = float(fr[i][im[i]].sum() / n_im) if n_im else 0.0
        if len(stimm[i]) >= EP.MIN_FOTOS:
            ms, ds = zip(*[TM.meter_je_foto(fotos[j]["K"], P[i], px) for j, px in zip(stimm[i], res_px[i])]); m_med = float(np.median(ms)); k3 = 1.0 / (1.0 + m_med / TM.METER_TOR)
            sp = _spreizung([Cs[j] for j in stimm[i]], P[i])
        else: m_med = None; k3 = 0.0; sp = _spreizung([Cs[j] for j in stimm[i]], P[i]) if len(stimm[i]) >= 2 else 0.0
        k4 = min(1.0, sp / SPREIZ_SOLL); k = (k1, k2, k3, k4)
        out.append(dict(punkt=np.round(P[i], 4).tolist(), stimmen=len(stimm[i]), im_bild=n_im, frei=int(fr[i][im[i]].sum()), k1=round(k1, 3), k1_fotos=int(k1d[i]), k2=round(k2, 3), k3=round(k3, 3), meter_median=None if m_med is None else round(m_med, 3),
                        k4=round(k4, 3), spreizung_grad=round(sp, 1), wertung=round(float(np.dot(gewichte, k)), 4), k2_ohne_modell=mesh is None, k1_fotos_info=k1info[i]))
    for r, i in enumerate(sorted(range(n), key=lambda i: -out[i]["wertung"])): out[i]["rang"] = r + 1
    log(f"KANTEN-WAEHLER {n} Kandidaten, {len(fotos)} Fotos: " + " ".join(f"#{o['rang']}={o['wertung']}" for o in out))
    return out


def rang_mit(liste, gewichte):
    """Rang je Kandidat bei anderen Gewichten (Leave-one-out) -> Liste Raenge (1 = bester). Gleichstand: Reihenfolge der Eingabe."""
    w = [sum(g * o[k] for g, k in zip(gewichte, ("k1", "k2", "k3", "k4"))) for o in liste]; r = [0] * len(w)
    for q, i in enumerate(sorted(range(len(w)), key=lambda i: -w[i])): r[i] = q + 1
    return r


def waehle(liste, wert_min=None):
    """-> bester Eintrag oder None, wenn die Wertung unter wert_min (Standard WERT_MIN) liegt oder keine Kandidaten da sind."""
    wm = WERT_MIN if wert_min is None else wert_min
    if not liste: return None
    b = min(liste, key=lambda o: o["rang"]); return b if wm is None or b["wertung"] >= wm else None


def mesh_laden(stl):
    import fotokanten_tor as FK, trimesh
    m = FK.stl_laden(stl, 87 / 1000.0); m = trimesh.Trimesh(m.vertices, m.faces, process=True); m.merge_vertices(); return m


def _fd(od):
    obj = json.load(open(os.path.join(od, "objekt.json"))); return os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])


def kandidatenliste(out):
    """Peilung-Ausgabe -> (Punkte, Stimmen): Hauptpunkt (falls vorhanden) + Alternativen."""
    pts = []; st = []
    if out.get("punkt"): pts.append(out["punkt"]); st.append(out["n_fotos"])
    for a in out.get("alternativen") or []: pts.append(a["punkt"]); st.append(a["n"])
    return pts, st


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["punkt", "stellen"]); ap.add_argument("eingabe"); ap.add_argument("objekt"); ap.add_argument("stl"); ap.add_argument("--aus", required=True)
    ap.add_argument("--verdeckung_an", action="store_true", help="Peilung mit verdeckungsgeprueftem Fotosatz neu rechnen (Zweig ecken-verdeckung-1213)"); ap.add_argument("--nur", default=None); ap.add_argument("--max_fotos", type=int, default=60)
    ap.add_argument("--wert_min", type=float, default=None); a = ap.parse_args(argv); od = os.path.dirname(os.path.abspath(a.objekt)); fd = _fd(od); mesh = mesh_laden(a.stl); stumm = lambda *x: None
    if a.modus == "punkt":
        pe = json.load(open(a.eingabe)); sf = pe["suchfenster"]; Z = sf["zentrum"]; r = sf["radius_m"]; rz = sf.get("radius_z_m") or r
        if a.verdeckung_an:
            fo = EP.fotos_laden(od, fd, Z, r, a.max_fotos, None, log=stumm, radius_z=rz, verdeckung=True, modell=mesh); pe = EP.peilen(fo, Z, r, radius_z=rz); pts, st = kandidatenliste(pe)
        else:
            fo = EP.fotos_laden(od, fd, Z, r, a.max_fotos, None, log=stumm, radius_z=rz, verdeckung=False); pts, st = kandidatenliste(pe)
        L = bewerten(pts, fo, Z, r, rz, mesh, log=print) if pts else []
        for o, s_ in zip(L, st): o["stimmen_peilung"] = s_
        json.dump(dict(suchfenster=sf, verdeckung_an=a.verdeckung_an, n_fotos_geladen=len(fo), kandidaten=L), open(a.aus, "w"), indent=1, ensure_ascii=False)
        b = waehle(L, a.wert_min); print("KANTEN-WAEHLER gewaehlt:", b and (b["punkt"], b["wertung"])); return 0 if b else 3
    S = json.load(open(a.eingabe))["stellen"]; fertig = set()
    if os.path.exists(a.aus): fertig = {json.loads(l)["id"] for l in open(a.aus)}
    for s in S:
        if s["id"] in fertig or (a.nur and s["id"] not in a.nur.split(",")): continue
        t0 = time.time(); fo = EP.fotos_laden(od, fd, s["zentrum"], s["rh"], a.max_fotos, None, log=stumm, radius_z=s["rv"]); pe = EP.peilen(fo, s["zentrum"], s["rh"], radius_z=s["rv"])
        pts, st = kandidatenliste(pe); L = bewerten(pts, fo, s["zentrum"], s["rh"], s["rv"], mesh) if pts else []
        for o, s_ in zip(L, st): o["stimmen_peilung"] = s_; o.pop("k1_fotos_info", None)
        r = dict(id=s["id"], art=s["art"], n_fotos=len(fo), n_kand=len(L), max_wertung=max([o["wertung"] for o in L], default=0.0), kandidaten=L, sek=round(time.time() - t0, 1))
        open(a.aus, "a").write(json.dumps(r, ensure_ascii=False) + "\n"); print(f"{s['id']:14s} {s['art']:5s} Kand {len(L)} max Wertung {r['max_wertung']} {r['sek']} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
