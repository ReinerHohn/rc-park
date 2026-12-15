#!/usr/bin/env python3
"""ecken_linienschnitt.py - Kandidatenquelle 'linienschnitt' fuer die Ecken-Klickseite (14.12.2026, Plan G1; Messgeraet, aendert nichts am Modell, Standard AUS)
Warum: Befund TOR189 - die Peilung (tools/ecken_peilung.py) nimmt die AUFFAELLIGSTE Ecke (Strukturtensor); bei B/R liegen die Kandidaten auf der Dachspitze bzw. am Dachrand
statt am Kontakt Dach-Wand. Der gesuchte Punkt ist aber der KONTAKT zweier Kanten (Dach-/Traufkante x Wandkante). Hier wird er als SCHNITT zweier Kantenlinien gesucht:
 1. je Foto im projizierten Suchfenster gerade Segmente (cv2 LineSegmentDetector, wie tools/lsd_edges.py; Bild wie ecken_peilung auf <= BILD_MAX), fast-kollineare Stuecke zusammengefasst;
 2. je Foto Linienpaare mit Richtungsunterschied >= MIN_WINKEL_GRAD -> Schnittpunkt der Geraden; gueltig nur, wenn er auf BEIDEN Segmenten liegt (Verlauf +- SCHLUPF_PX), also
    nicht auf der Verlaengerung ueber eine Spitze/ein Ende hinaus; Schnittpunkt im Suchfenster;
 3. ueber Fotos: Strahlen-Triangulation (ecken_peilung._tri, vorhandene SfM-Kameras), Zustimmung in >= MIN_FOTOS Fotos mit Spreizung >= MIN_SPREIZ, in jedem stuetzenden Foto liegt
    der Punkt <= TOL_PX am Schnittpunkt UND auf beiden Linien (Abstand <= TOL_PX, innerhalb des Verlaufs); Restfehler in Metern (tor_meter.meter_median) <= METER_TOR.
Ausgabe im Format der Peilungsdateien (n_L.json: gueltig, grund, punkt, n_fotos, alternativen[{n, punkt, fehler_px_mittel}], suchfenster, tol_px, rc) plus Feld `quelle: "linienschnitt"`
(Kopf und je Alternative) und `fehler_m`; die Klickseite liest sie ueber `kandidaten_zusatz_lesen` (Aufruf --kandidaten_zusatz, Doku regel_linienschnitt.md). Kein Einbau in Kette/Klickseite.
Aufruf: tools/py tools/ecken_linienschnitt.py <objekt.json> --peilung n_L.json [--aus linienschnitt_L.json] [--max_fotos 40] [--protokoll DIR] [--fotos DIR]
        (Suchfenster = suchfenster der Peilungsdatei; alternativ --punkt X Y Z --radius R [--radius_z RZ])
rc 0 mindestens eine bestaetigte Linienschnitt-Ecke, 3 keine, 4 weniger als MIN_FOTOS sehende Fotos.
Verwandt: tools/ecken_peilung.py (Fotowahl, Triangulation), tools/tor_meter.py, tools/lsd_edges.py, tools/ecken_kantenpruefung.py, Doku/projekt/pipeline/ecken_klickseite_1214/regel_linienschnitt.md
Grenzen: keine Verdeckungspruefung (wie Peilung); die Linien werden nicht ueber Fotos als dieselbe 3D-Gerade bestaetigt, nur ihr Schnittpunkt; Laub/Geruest liefert Scheinlinien."""
import sys, os, json, math, argparse
import numpy as np, cv2

H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import ecken_peilung as EP
import tor_meter as TM

# ---- Schwellen (Register tools/schwellen_register.json); TOL_PX, MIN_FOTOS, MIN_SPREIZ, SAAT_WINKEL, BILD_MAX, MIN_PX_FENSTER, METER_TOR werden von Peilung/tor_meter uebernommen ----
MIN_WINKEL_GRAD = 25.0   # Richtungsunterschied zweier Linien im Foto (0-90): kleiner = fast parallel, Schnittpunkt unbestimmt (Strahl gleitet)
SCHLUPF_PX = 6.0         # px (Bild <= BILD_MAX): Schnittpunkt darf so weit ausserhalb des Segmentendes liegen (LSD-Endpunktfehler); = ep.ENDE_BAND_PX
MIN_LAENGE_PX = 15.0     # px (Bild <= BILD_MAX): kuerzere Segmente sind Textur, keine Kante
MERGE_WINKEL_GRAD = 4.0  # Segmente derselben Geraden (LSD zerlegt eine Kante in Stuecke): Richtungsunterschied hoechstens
MERGE_ABST_PX = 3.0      # ... Querabstand der Endpunkte zur Geraden hoechstens
MERGE_LUECKE_PX = 40.0   # ... Luecke laengs der Geraden hoechstens
FENSTER_FAKTOR = 1.0     # Segment gehoert zum Fenster, wenn sein Abstand zur Fenstermitte <= FENSTER_FAKTOR * Fensterradius
N_SEGMENTE = 40          # hoechstens so viele (laengste) Segmente je Foto
N_KAND_FOTO = 40         # hoechstens so viele Schnittpunkte je Foto (laengste Linienpaare)
BEIBEHALT_M = TM.METER_TOR   # Bestaetigte Hypothesen naeher als METER_TOR zaehlen als derselbe Kandidat
N_AUSGABE = 8
MAX_VERSUCHE = 240000


# ---------------------------------------------------------------- Linien im Foto
def _seg(p0, p1):
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); d = p1 - p0; L = float(np.linalg.norm(d))
    return dict(p0=p0, p1=p1, L=L, d=d / max(L, 1e-9))


def winkel_grad(a, b):
    """Spitzer Winkel (0-90 Grad) zwischen den Richtungen zweier Segmente."""
    c = abs(float(np.clip(a["d"] @ b["d"], -1, 1))); return math.degrees(math.acos(min(c, 1.0)))


def lage_auf_linie(s, X):
    """-> (Parameter laengs [0, L] in px, Querabstand px) des Punkts X zur Geraden des Segments s."""
    r = np.asarray(X, float) - s["p0"]; t = float(r @ s["d"]); q = float(abs(r[0] * s["d"][1] - r[1] * s["d"][0])); return t, q


def im_verlauf(s, X, schlupf=SCHLUPF_PX):
    """Punkt X liegt im Verlauf des Segments (Parameter in [-schlupf, L + schlupf]) - nicht auf der Verlaengerung ueber eine Spitze hinaus."""
    t, _ = lage_auf_linie(s, X); return -schlupf <= t <= s["L"] + schlupf


def schnitt_im_verlauf(a, b, min_winkel=MIN_WINKEL_GRAD, schlupf=SCHLUPF_PX):
    """Schnittpunkt der Geraden a, b (2D) - nur wenn Winkel >= min_winkel UND der Punkt auf BEIDEN Segmenten im Verlauf liegt; sonst None."""
    if winkel_grad(a, b) < min_winkel: return None
    M = np.array([a["d"], -b["d"]]).T; r = b["p0"] - a["p0"]
    try: s_, _ = np.linalg.solve(M, r)
    except np.linalg.LinAlgError: return None
    X = a["p0"] + s_ * a["d"]
    return X if (im_verlauf(a, X, schlupf) and im_verlauf(b, X, schlupf)) else None


def _passt(a, b, winkel, abst, luecke):
    """Exakte Einzelpruefung (wie die alte Schleife): b laesst sich mit a (a laenger/vorn) verbinden -> neues Segment oder None."""
    if winkel_grad(a, b) > winkel: return None
    if max(lage_auf_linie(a, b["p0"])[1], lage_auf_linie(a, b["p1"])[1]) > abst: return None
    ta = [0.0, a["L"]]; tb = [lage_auf_linie(a, b["p0"])[0], lage_auf_linie(a, b["p1"])[0]]
    if max(min(tb) - ta[1], ta[0] - max(tb)) > luecke: return None
    lo, hi = min(ta + tb), max(ta + tb); return _seg(a["p0"] + lo * a["d"], a["p0"] + hi * a["d"])


_SCHLUPF_VOR = 1e-6   # numerischer Spielraum der vektorisierten Vorauswahl (nur Kandidaten; entschieden wird exakt mit _passt) - keine fachliche Schwelle


def _vor(A, B, winkel, abst, luecke):
    """Vektorisierte Vorauswahl (A: vordere Segmente, B: hintere; je dict von Arrays p0, p1, d, L) -> Matrix len(A) x len(B), True = koennte passen (Obermenge von _passt)."""
    c = np.minimum(np.abs(np.clip(A["d"] @ B["d"].T, -1, 1)), 1.0); w_ok = np.degrees(np.arccos(c)) <= winkel + _SCHLUPF_VOR
    r0 = B["p0"][None, :, :] - A["p0"][:, None, :]; r1 = B["p1"][None, :, :] - A["p0"][:, None, :]; dx, dy = A["d"][:, 0][:, None], A["d"][:, 1][:, None]
    q = np.maximum(np.abs(r0[..., 0] * dy - r0[..., 1] * dx), np.abs(r1[..., 0] * dy - r1[..., 1] * dx)); t0 = r0[..., 0] * dx + r0[..., 1] * dy; t1 = r1[..., 0] * dx + r1[..., 1] * dy
    gap = np.maximum(np.minimum(t0, t1) - A["L"][:, None], -np.maximum(t0, t1))
    return w_ok & (q <= abst + _SCHLUPF_VOR * (1 + abst)) & (gap <= luecke + _SCHLUPF_VOR * (1 + luecke))


def zusammenfassen(segs, winkel=MERGE_WINKEL_GRAD, abst=MERGE_ABST_PX, luecke=MERGE_LUECKE_PX):
    """Fast kollineare, nahe Segmente zu einem verbinden (laengste zuerst, bis nichts mehr passt).
    15.12.2026 (Laufzeit, form_klickseite Durchfahrt > 5 h): gleiches Ergebnis wie zusammenfassen_alt (gleiche Reihenfolge: jeweils das erste passende Paar (i, j) der nach Laenge
    sortierten Liste, dann neu sortieren), aber jede Paarpruefung nur EINMAL statt nach jedem Verbinden die ganze O(n^2)-Schleife neu (vorher O(n^3): 3 Fotos = 580 s,
    128 Mio winkel_grad-Aufrufe). Umsetzung: Reihenfolge der stabil sortierten Liste = Schluessel (-L, Einfuegenummer); Kandidatenpaare (vektorisierte Vorauswahl _vor, Obermenge)
    in einem Heap nach (Schluessel vorn, Schluessel hinten) = genau die Abtastreihenfolge der alten Doppelschleife; entschieden wird exakt mit _passt (exakt nein bleibt nein,
    die Segmente aendern sich nie). Gleichheit + Laufzeit: tools/test_linienschnitt_tempo.py."""
    import heapq
    S = sorted(segs, key=lambda s: -s["L"]); n0 = len(S)
    if n0 < 2: return S
    cap = 2 * n0; P0 = np.zeros((cap, 2)); P1 = np.zeros((cap, 2)); D = np.zeros((cap, 2)); L = np.zeros(cap); lebt = np.zeros(cap, bool); key = [None] * cap; seg = [None] * cap
    def setze(k, s, nr): P0[k], P1[k], D[k], L[k] = s["p0"], s["p1"], s["d"], s["L"]; lebt[k] = True; key[k] = (-s["L"], nr); seg[k] = s
    for k, s in enumerate(S): setze(k, s, k)
    def sl(ix): return dict(p0=P0[ix], p1=P1[ix], d=D[ix], L=L[ix])
    ix = np.arange(n0); I, J = np.nonzero(np.triu(_vor(sl(ix), sl(ix), winkel, abst, luecke), 1))
    H = [(key[i], key[j], int(i), int(j)) for i, j in zip(I, J)]; heapq.heapify(H); frei = n0
    while H:
        _, _, i, j = heapq.heappop(H)
        if not (lebt[i] and lebt[j]): continue
        n = _passt(seg[i], seg[j], winkel, abst, luecke)
        if n is None: continue
        lebt[i] = lebt[j] = False; k = frei; frei += 1; setze(k, n, k)   # Einfuegenummer > alle bisherigen: gleichlange alte Segmente bleiben davor (wie list.sort stabil)
        al = np.flatnonzero(lebt[:k])
        if len(al):
            vorn = L[al] >= L[k]; A1 = sl(np.array([k]))   # vorn = key[a] < key[k], da k die hoechste Einfuegenummer hat; A1 = sl(np.array([k]))
            if vorn.any(): v = al[vorn]; [heapq.heappush(H, (key[a], key[k], int(a), k)) for a in v[_vor(sl(v), A1, winkel, abst, luecke)[:, 0]]]
            if (~vorn).any(): h = al[~vorn]; [heapq.heappush(H, (key[k], key[b], k, int(b))) for b in h[_vor(A1, sl(h), winkel, abst, luecke)[0]]]
    return [seg[k] for k in sorted(np.flatnonzero(lebt), key=lambda k: key[k])]


def zusammenfassen_alt(segs, winkel=MERGE_WINKEL_GRAD, abst=MERGE_ABST_PX, luecke=MERGE_LUECKE_PX):
    """Alte Fassung (bis 14.12.2026, O(n^3)), nur noch fuer den Gleichheitstest tools/test_linienschnitt_tempo.py."""
    segs = sorted(segs, key=lambda s: -s["L"]); ok = True
    while ok:
        ok = False
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                a, b = segs[i], segs[j]
                if winkel_grad(a, b) > winkel: continue
                if max(lage_auf_linie(a, b["p0"])[1], lage_auf_linie(a, b["p1"])[1]) > abst: continue
                ta = [0.0, a["L"]]; tb = [lage_auf_linie(a, b["p0"])[0], lage_auf_linie(a, b["p1"])[0]]
                if max(min(tb) - ta[1], ta[0] - max(tb)) > luecke: continue
                lo, hi = min(ta + tb), max(ta + tb); n = _seg(a["p0"] + lo * a["d"], a["p0"] + hi * a["d"])
                segs = [s for k, s in enumerate(segs) if k not in (i, j)] + [n]; segs.sort(key=lambda s: -s["L"]); ok = True; break
            if ok: break
    return segs


def fenster_px(K, zentrum, rmax):
    """-> (u, v, rp) Fenstermitte und -radius im Foto (verzeichnete Originalpixel, wie EP.kandidaten) oder None."""
    _, _, pr = EP._AM().projektion(K); u, v, zc = pr(np.asarray(zentrum, float)[None]); zc = float(zc[0])
    if zc < 0.5: return None
    rp = K["f_px"] * rmax / zc * 1.1
    return (float(u[0]), float(v[0]), rp) if rp >= EP.MIN_PX_FENSTER else None


def segmente_im_fenster(gray, K, zentrum, rmax):
    """LSD-Segmente (Originalpixel) im Fenster -> (Liste Segmente, rp) ; leer wenn das Foto das Fenster nicht sieht."""
    w = fenster_px(K, zentrum, rmax)
    if w is None: return [], 0.0
    u, v, rp = w; h, wd = gray.shape[:2]; s = min(1.0, EP.BILD_MAX / max(h, wd)); g = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else gray
    m = int(max(2.0 * rp * s, 80)); x0, y0 = max(0, int(u * s) - m), max(0, int(v * s) - m); x1, y1 = min(g.shape[1], int(u * s) + m), min(g.shape[0], int(v * s) + m)
    if x1 - x0 < 30 or y1 - y0 < 30: return [], rp
    cut = np.ascontiguousarray(g[y0:y1, x0:x1]); cut = cut if cut.dtype == np.uint8 else np.clip(cut, 0, 255).astype(np.uint8)
    L = cv2.createLineSegmentDetector().detect(cut)[0]
    if L is None: return [], rp
    segs = [_seg((np.array([l[0], l[1]]) + [x0, y0]) / s, (np.array([l[2], l[3]]) + [x0, y0]) / s) for l in np.asarray(L, float).reshape(-1, 4)]
    segs = zusammenfassen([q for q in segs if q["L"] * s >= MIN_LAENGE_PX]); c = np.array([u, v]); res = []
    for q in segs:
        t, _ = lage_auf_linie(q, c); tt = min(max(t, 0.0), q["L"]); dist = float(np.linalg.norm(q["p0"] + tt * q["d"] - c))
        if dist <= FENSTER_FAKTOR * rp: res.append(q)
    return sorted(res, key=lambda q: -q["L"])[:N_SEGMENTE], rp


def schnittpunkte(segs, zentrum_px, rp, schlupf=SCHLUPF_PX, min_winkel=MIN_WINKEL_GRAD, n_max=N_KAND_FOTO):
    """Alle Paar-Schnittpunkte (auf beiden Linien im Verlauf, im Fensterkreis) -> Liste dict(uv, a, b), staerkste (kuerzeste der zwei Laengen) zuerst."""
    out = []
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            X = schnitt_im_verlauf(segs[i], segs[j], min_winkel, schlupf)
            if X is None or np.linalg.norm(X - zentrum_px) > rp: continue
            out.append(dict(uv=X, a=segs[i], b=segs[j], g=min(segs[i]["L"], segs[j]["L"])))
    out.sort(key=lambda c: -c["g"]); return out[:n_max]


# ---------------------------------------------------------------- Mehrfoto-Zustimmung
def _stuetzen(P, F, tol):
    """Je Foto der naechste Schnittpunkt <= tol px von der Projektion von P, an dem P auch AUF BEIDEN Linien liegt (Querabstand <= tol, im Verlauf) -> [(foto, kand, px)]."""
    out = []
    for i, f in enumerate(F):
        u, v, zc = f["pr"](P[None])
        if zc[0] < 0.5 or len(f["cand"]) == 0: continue
        X = np.array([u[0], v[0]]); d = np.hypot(f["cand"][:, 0] - X[0], f["cand"][:, 1] - X[1])
        for j in np.argsort(d):
            if d[j] > tol: break
            c = f["kand"][j]; ta, qa = lage_auf_linie(c["a"], X); tb, qb = lage_auf_linie(c["b"], X)
            if qa <= tol and qb <= tol and im_verlauf(c["a"], X, tol) and im_verlauf(c["b"], X, tol): out.append((i, int(j), float(d[j]))); break
    return out


def _meter(P, F, z):
    return TM.meter_median([F[i]["K"] for i, _, _ in z], P, [e for _, _, e in z])[0]


def linienschnitt(fotos, zentrum, radius, tol=EP.TOL_PX, radius_z=None, log=lambda *a: None):
    """fotos: Liste dict(name, K, gray) wie EP.peilen. -> dict im Format der Peilungsdateien (Hauptpunkt = bestes bestaetigtes Hypothese, alternativen = weitere), quelle 'linienschnitt'."""
    zentrum = np.asarray(zentrum, float); rz = radius if radius_z is None else radius_z; rmax = max(radius, rz); AM = EP._AM(); F = []
    tr = dict(fotos=len(fotos), mit_fenster=0, mit_segmenten=0, mit_schnittpunkten=0, schnittpunkte=0)
    for f in fotos:
        segs, rp = segmente_im_fenster(f["gray"], f["K"], zentrum, rmax)
        if rp < EP.MIN_PX_FENSTER: continue
        tr["mit_fenster"] += 1
        if len(segs) < 2: continue
        tr["mit_segmenten"] += 1; w = fenster_px(f["K"], zentrum, rmax); kand = schnittpunkte(segs, np.array(w[:2]), rp)
        if not kand: continue
        tr["mit_schnittpunkten"] += 1; tr["schnittpunkte"] += len(kand); c = np.array([k["uv"] for k in kand]); C, d = EP.strahl(f["K"], c[:, 0], c[:, 1])
        F.append(dict(name=f["name"], K=f["K"], cand=c, kand=kand, C=C, d=d, pr=AM.projektion(f["K"])[2], rp=rp))
    out = dict(quelle="linienschnitt", gueltig=False, grund="", punkt=None, fotos=[], n_fotos=0, spreizung_grad=0.0, fehler_px_median=None, fehler_m=None, trichter=tr,
               suchfenster=dict(zentrum=zentrum.tolist(), radius_m=radius, radius_z_m=rz), tol_px=tol, meter_tor=TM.METER_TOR, alternativen=[], rc=3)
    if tr["mit_schnittpunkten"] < EP.MIN_FOTOS:
        out["grund"] = f"nur {tr['mit_schnittpunkten']} Fotos mit Linienschnittpunkt im Fenster (< {EP.MIN_FOTOS}; Fenster {tr['mit_fenster']}, Segmente {tr['mit_segmenten']})"
        out["rc"] = 4 if tr["mit_fenster"] < EP.MIN_FOTOS else 3; return out
    hyp = []; versuche = 0
    for a in range(len(F)):
        for b in range(a + 1, len(F)):
            P, ab, wk, _, _ = EP._tri(F[a]["C"], F[a]["d"], F[b]["C"], F[b]["d"]); versuche += P.shape[0] * P.shape[1]; dd = P - zentrum
            ok = (wk >= EP.SAAT_WINKEL) & ((np.hypot(dd[..., 0], dd[..., 1]) / radius) ** 2 + (dd[..., 2] / rz) ** 2 <= 1.0) & (ab < 0.5 * rmax)
            for ia, ib in zip(*np.nonzero(ok)):
                z = _stuetzen(P[ia, ib], F, tol)
                if len(z) >= EP.MIN_FOTOS: hyp.append((len(z), -sum(q[2] for q in z), P[ia, ib], z))
            if versuche > MAX_VERSUCHE: break
        if versuche > MAX_VERSUCHE: break
    hyp.sort(key=lambda h: (h[0], h[1]), reverse=True); best = []
    for n0, _, P0, z0 in hyp[:200]:
        if any(np.linalg.norm(P0 - q["P"]) < BEIBEHALT_M for q in best): continue
        for _ in range(3):
            P1 = EP._verfeinern(P0, F, z0, tol); z1 = _stuetzen(P1, F, tol)
            if len(z1) < len(z0): break
            P0, z0 = P1, z1
        if not EP.im_fenster(P0, zentrum, radius, rz): continue
        idx = [i for i, _, _ in z0]; sp = EP.spreizung(P0, F, idx); m = _meter(P0, F, z0)
        if len(z0) < EP.MIN_FOTOS or sp < EP.MIN_SPREIZ or m > TM.METER_TOR: continue
        if any(np.linalg.norm(P0 - q["P"]) < BEIBEHALT_M for q in best): continue
        best.append(dict(P=P0, z=z0, n=len(z0), sp=sp, m=m, err=float(np.mean([e for _, _, e in z0]))))
        if len(best) >= N_AUSGABE: break
    best.sort(key=lambda q: (-q["n"], q["m"]))
    out["trichter"]["hypothesen"] = len(hyp); out["trichter"]["bestaetigt"] = len(best)
    if not best:
        out["grund"] = f"keine Hypothese mit >= {EP.MIN_FOTOS} Fotos, Spreizung >= {EP.MIN_SPREIZ} Grad und Restfehler <= {TM.METER_TOR} m (Startpaare {versuche}, Fotos {len(F)})"; return out
    b0 = best[0]; z0 = b0["z"]
    out.update(gueltig=True, grund="ok (Linienschnitt; nicht eindeutig gegen weitere Kandidaten - die Wahl trifft der Mensch)" if len(best) > 1 else "ok", rc=0, punkt=np.round(b0["P"], 4).tolist(),
               n_fotos=b0["n"], spreizung_grad=round(b0["sp"], 1), fehler_m=round(b0["m"], 4), fehler_px_median=round(float(np.median([e for _, _, e in z0])), 2),
               fotos=[dict(foto=F[i]["name"], kandidat_px=np.round(F[i]["cand"][j], 1).tolist(), reproj_px=round(e, 2),
                           linie_a_px=np.round(np.r_[F[i]["kand"][j]["a"]["p0"], F[i]["kand"][j]["a"]["p1"]], 1).tolist(), linie_b_px=np.round(np.r_[F[i]["kand"][j]["b"]["p0"], F[i]["kand"][j]["b"]["p1"]], 1).tolist()) for i, j, e in z0],
               alternativen=[dict(n=q["n"], punkt=np.round(q["P"], 3).tolist(), fehler_px_mittel=round(q["err"], 2), fehler_m=round(q["m"], 4), quelle="linienschnitt") for q in best[1:]])
    return out


# ---------------------------------------------------------------- Lesen fuer die Klickseite
def kandidaten_zusatz_lesen(pfad, ecke=None):
    """Zusatzkandidaten aus einer Linienschnitt-Datei -> {ecke: {kandidaten: [{punkt, stimmen, quelle}]}} (wie ecken_klickseite.kandidaten_lesen, Hauptpunkt zuerst).
    pfad None/leer oder Datei ohne gueltigen Punkt -> {} (Standard AUS: ohne Schalter aendert sich nichts)."""
    if not pfad: return {}
    d = json.load(open(pfad))
    if d.get("quelle") != "linienschnitt" or not d.get("gueltig") or not d.get("punkt"): return {}
    name = ecke or os.path.splitext(os.path.basename(pfad))[0]
    k = [dict(punkt=[float(x) for x in d["punkt"]], stimmen=int(d.get("n_fotos") or 0), quelle="linienschnitt")]
    k += [dict(punkt=[float(x) for x in a["punkt"]], stimmen=int(a.get("n") or 0), quelle="linienschnitt") for a in d.get("alternativen") or []]
    return {name: dict(kandidaten=k)}


def kandidaten_zusammen(basis, zusatz, abstand_m=BEIBEHALT_M):
    """Liste der Peilungskandidaten + Zusatzkandidaten -> eine Liste (Basis zuerst, Reihenfolge/Nummern der Basis unveraendert; Zusatz, der < abstand_m an einem vorhandenen liegt, entfaellt)."""
    out = [dict(k, quelle=k.get("quelle", "peilung")) for k in basis]
    for z in zusatz or []:
        if all(np.linalg.norm(np.array(z["punkt"], float) - np.array(k["punkt"], float)) >= abstand_m for k in out): out.append(dict(z))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("objekt"); ap.add_argument("--peilung", default=None); ap.add_argument("--punkt", type=float, nargs=3)
    ap.add_argument("--radius", type=float); ap.add_argument("--radius_z", type=float, default=None); ap.add_argument("--aus", default=None); ap.add_argument("--max_fotos", type=int, default=40)
    ap.add_argument("--protokoll", default=None); ap.add_argument("--fotos", default=None); a = ap.parse_args(argv)
    od = os.path.dirname(os.path.abspath(a.objekt)); obj = json.load(open(a.objekt)); fd = a.fotos or os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    if a.peilung:
        sw = json.load(open(a.peilung))["suchfenster"]; a.punkt = sw["zentrum"]; a.radius = sw["radius_m"]; a.radius_z = sw.get("radius_z_m", a.radius_z)
    if a.punkt is None or a.radius is None: print("LINIENSCHNITT FEHLER: --peilung oder --punkt + --radius"); return 2
    fo = EP.fotos_laden(od, fd, a.punkt, a.radius, a.max_fotos, a.protokoll, radius_z=a.radius_z); out = linienschnitt(fo, a.punkt, a.radius, radius_z=a.radius_z)
    print(f"LINIENSCHNITT {'GUELTIG' if out['gueltig'] else 'KEIN KANTENKONTAKT'}: {out['grund']}; Punkt {out['punkt']}, {out['n_fotos']} Fotos, Restfehler {out['fehler_m']} m, {len(out['alternativen'])} weitere; Trichter {out['trichter']}")
    if a.aus: json.dump(out, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return out["rc"]


if __name__ == "__main__":
    sys.exit(main())
