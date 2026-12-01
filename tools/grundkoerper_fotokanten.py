#!/usr/bin/env python3
"""grundkoerper_fotokanten.py - GRUNDKOERPER AUS FOTOKANTEN (29.11.2026, Spec H0 R3, Kettenstufe 'bauplan_grundkoerper' direkt nach 'bauplan_wandlage').
Synonyme: Grundriss aus Fotokanten, Wandebenen, Ecken als Schnitt, Rohkoerper, Footprint, Wandflucht, LoD2-Veto.

ANLASS: der Grundkoerper kam aus dem LoD2-Grundriss (dach_bauen.gebaeude_aus_lod2: Prisma der GroundSurface; Quellen-Waechter rot 'Grundriss Teil 0 - Gestalt aus
LoD2 ohne Fotomass'). bauplan_wandlage (tools/wandlage_fotokanten.py) verschob je Wand nur die LAGE lotrecht zur LoD2-Ebene; RICHTUNG und ECKEN blieben LoD2.
OBERSTE REGEL: Gestalt nur aus Fotokanten - LoD2/Wolke nur Lage-Veto, Hoehe, Gegenprobe.

JE WAND (ebenen.json art 'wand' aus tools/ebenen_bauplan.py = triangulierte Fotokanten des Kanten-Sweeps; jeder Sweep-Punkt ist ein Kantenpixel einer Referenz,
das in >= 70 % von >= 5 sehenden Nachbarfotos wieder auf einer Kante liegt):
  (1) Lage-Beleg wie bauplan_wandlage (WL.entscheiden, Guard Punkte/Anteil/Streuung, Wolke nur Lage-Veto bei Widerspruch > tol) -> w_lot. Nicht belastbar -> 'nicht belegt'.
  (2) Linie w(u) = a + b (u - u_m) aus den MEDIANEN gleich breiter u-Abschnitte der Punkte auf der Ebene (+- tol); ein Abschnitt zaehlt nur mit >= min_refs VERSCHIEDENEN
      Referenzfotos (Spec: >= 3 Fotos je Kante) - jeder Abschnitt wiegt gleich (ein dichter Eckhaufen kippt die Wand nicht).
      Richtung belegt, wenn >= 3 Abschnitte und 3 sigma_b * L/2 <= tol (Unsicherheit der Drehung an den Wandenden unter der Fototoleranz).
  (3) LOTRECHT nur, wenn die Fotos es stuetzen: Neigung c aus Hoehenabschnitten (gleich gewichtet), |c| H <= tol UND 3 sigma_c H <= tol. Sonst 'nicht belegt' (keine
      erzwungene Lotrechte).
  (4) E1 Fotos uneinig: Linie getrennt aus den Referenzen gerader/ungerader Nummer (Zufallshaelften); weichen sie an einem Wandende um mehr als tol ab -> 'nicht belegt',
      Ursache 'Fotohaelften uneinig' (nie mitteln).
  (5) Wandoberkante aus Fotokanten: dach_profil.json traufe_foto (tools/traufe_aus_fotos.py, waagrechte Traufkanten) je Seite; LoD2-Wandoberkante und Wolken-Wandende
      (massstab_hoehe.json traufe.waende) nur GEGENPROBE (Grenze = deren hergeleitete TOL_TRAUFE). Die gebaute Hoehe bleibt das Fotodach (dach_aus_fotos).
JE ECKE (Schnitt benachbarter Wandlinien in Ringfolge des LoD2-Grundrisses; LoD2 liefert nur Reihenfolge/Zuordnung, nie Mass):
  Abstand Fotokanten-Ecke gegen LoD2-Ecke (Schnitt der LoD2-Fassadenebenen), Veto-Grenze = 3 sqrt(sigma_foto^2 + sigma_lod2^2 + sigma_rahmen^2):
    sigma_foto   = Unsicherheit der beiden Fotolinien am Eckpunkt (Fehlerfortpflanzung a/b), / sin(Eckwinkel);
    sigma_lod2   = innere Streuung des LoD2-Grundrisses (RMS-Abstand seiner Ringpunkte von der eigenen Fassadenebene, beide Waende);
    sigma_rahmen = UNABHAENGIGE Lage des Modellrahmens (GPS, messprotokoll SFM-AUSRICHTUNG transformation.gps_ehrlich: mass_sd_rel x r, dreh_sd x r; r = Eckabstand
                   vom SCHWERPUNKT des LoD2-Grundrisses - ANNAHME: Drehung/Massstab der Ausrichtung wirken um das ausgerichtete Gebaeude, nicht um den
                   historischen Rahmenursprung). Fehlt der Block: 0 (ANNAHME im Beleg, Grenze dann enger).
  Abstand > Grenze -> ROT 'konflikt_foto_lod2' (E2): beide Waende der Ecke werden NICHT aus den Fotos gebaut (Veto blockiert), nichts wird still verschoben.
NICHT BELEGTE Wand: Linie = LoD2-Fassadenebene, Rolle 'veto_rueckhalt', im Beleg 'ohne Fotomass' -> der Quellen-Waechter bleibt fuer GENAU diese Wand rot.
Ausgabe: audit/grundkoerper_fotokanten.json (waende, ecken, polygon_uv, schwellen_herleitung) - Verbraucher dach_bauen.gebaeude_aus_lod2 (Prisma des Hauptteils aus
polygon_uv, Beleg 'Grundriss Teil i' mit Quelle Fotokanten); die 'wandversatz'-Scheiben (bauplan_wandlage) der aus Fotos gebauten Waende bekommen 'im_grundkoerper'
(bauteile.korrekturen_aus_json traegt sie dann nicht noch einmal ab; Lage-Angabe fuer Fenster/Relief bleibt). GRUNDKOERPER_LOD2=1 = alter Weg (Vergleich).
Kettenlog: je Wand 'GRUNDKOERPER fNN: ...', je Ecke 'ECKE fNN/fMM: ...'.
Aufruf: grundkoerper_fotokanten.py <objekt.json> <ebenen-ordner> --fassade <fassade-ordner> [--wolke npy] [--tol 0.15] [--lod2_ring ring.json] [--ausrichtung json] [--trocken]
rc 0 = alle Waende aus Fotokanten, 2 = Wand(e) nicht belegt (gemeldet), 5 = ROT konflikt_foto_lod2, 3 = nicht anwendbar (keine ebenen.json / kein Grundriss / Ring nicht
als Schnittfolge darstellbar; alte Datei wird entfernt). Test: tools/test_grundkoerper_fotokanten.py. Vorlaeufer: tools/wandlage_fotokanten.py (nur Versatz).
"""
import sys, os, json, argparse, time, numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import wandlage_fotokanten as WL
import gestalt_quelle as GQ

QUELLE = "tools/grundkoerper_fotokanten.py"
DATEI = "grundkoerper_fotokanten.json"
RC_TEIL, RC_NICHT, RC_ROT = 2, 3, 5


def ccw(p, dmin=0.05):
    """Ring gegen den Uhrzeigersinn, Punkte naeher als dmin zusammengefasst (wie dach_bauen.entdoppeln/ccw - gleiches Polygon wie der Generator)."""
    p = np.asarray(p, float); q = [p[0]]
    for x in p[1:]:
        if np.hypot(*(x - q[-1])) >= dmin: q.append(x)
    if len(q) > 2 and np.hypot(*(q[0] - q[-1])) < dmin: q.pop()
    p = np.asarray(q, float); a = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]); return p if a > 0 else p[::-1]


def sweep_lesen(e, ebenen):
    """Sweep-Datei der Ebene: e['sweep'], sonst <ebenen>/<id>/sweep.npz (Kopie eines Standes). -> (P, ref) oder (None, None); setzt e['sweep'] auf den lesbaren Pfad."""
    for p in (e.get("sweep"), os.path.join(ebenen, e["id"], "sweep.npz")):
        if p and os.path.exists(p):
            try:
                Z = np.load(p); e["sweep"] = p
                return Z["P"].astype(float), (Z["ref"] if "ref" in Z.files else np.zeros(len(Z["P"]), int))
            except Exception: pass
    return None, None


def _gerade(x, y):
    """Gleich gewichtete Ausgleichsgerade y = a + b (x - x_m) -> (a, b, x_m, sigma_a, sigma_b, Reststreuung); None bei < 3 Werten."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    if len(x) < 3 or np.ptp(x) <= 0: return None
    xm = float(x.mean()); b, a = np.polyfit(x - xm, y, 1); r = y - (a + b * (x - xm)); s = float(np.sqrt((r ** 2).sum() / max(len(x) - 2, 1)))
    return float(a), float(b), xm, s / np.sqrt(len(x)), s / np.sqrt(((x - xm) ** 2).sum()), s


def _abschnitte(t, w, ref, lo, hi, breite, min_refs, min_punkte):
    """Mediane von w in gleich breiten t-Abschnitten [lo, hi): nur Abschnitte mit >= min_punkte Punkten und >= min_refs verschiedenen Referenzfotos -> (t_med, w_med, info)."""
    T, W, I = [], [], []
    k = max(1, int(np.ceil((hi - lo) / breite)))
    for j in range(k):
        m = (t >= lo + j * breite) & (t < lo + (j + 1) * breite)
        nr = len(np.unique(ref[m])) if m.any() else 0
        I.append(dict(von=round(lo + j * breite, 2), n=int(m.sum()), fotos=int(nr)))
        if m.sum() >= min_punkte and nr >= min_refs: T.append(float(np.median(t[m]))); W.append(float(np.median(w[m]))); I[-1]["w"] = round(W[-1], 3)
    return np.array(T), np.array(W), I


def wand_linie(e, P, ref, w_lot, tol=0.15, bin_u=1.0, bin_z=2.0, min_refs=3, min_punkte=30):
    """Linie der Wand aus den Fotokanten (Kopf 2-4) im Fassadenrahmen o/d/n (LoD2) -> dict (a, b, u_m, richtung_grad, sigma, lotrecht, haelften, ...)."""
    o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float); u0, u1, z0, z1 = e["zone"]; z0 = max(z0, 0.0)
    u, w, z = (P[:, :2] - o) @ d, (P[:, :2] - o) @ n, P[:, 2]
    zo = (u >= u0) & (u <= u1) & (z >= z0) & (z <= z1); u, w, z, ref = u[zo], w[zo], z[zo], ref[zo]
    m = np.abs(w - w_lot) <= tol; g = None
    for _ in range(6):                                                       # Ebene +- tol um die GEFITTETE Linie (eine gedrehte Wand verlaesst das Band um w_lot an den Enden)
        tu, wu, iu = _abschnitte(u[m], w[m], ref[m], u0, u1, bin_u, min_refs, min_punkte); g = _gerade(tu, wu)
        if g is None: break
        m_neu = np.abs(w - (g[0] + g[1] * (u - g[2]))) <= tol
        if (m_neu == m).all(): break
        m = m_neu
    u, w, z, rf = u[m], w[m], z[m], ref[m]; L = float(u1 - u0); H = float(z1 - z0)
    tu, wu, iu = _abschnitte(u, w, rf, u0, u1, bin_u, min_refs, min_punkte); g = _gerade(tu, wu)
    out = dict(punkte=int(m.sum()), fotos=int(len(np.unique(rf))), laenge_m=round(L, 3), hoehe_m=round(H, 3), w_lot=round(float(w_lot), 3))
    out.update(abschnitte_u=iu, abschnitte_gueltig=int(len(tu)))
    if g is None: out.update(richtung_belegt=False, grund=f"nur {len(tu)} u-Abschnitte mit >= {min_refs} Fotos (< 3)"); return out
    a, b, um, sa, sb, s = g
    out.update(a=round(a, 4), b=round(b, 6), u_m=round(um, 3), sigma_a=round(sa, 4), sigma_b=round(sb, 6), streuung_abschnitte=round(s, 4),
               richtung_grad=round(float(np.degrees(np.arctan(b))), 3), dreh_ende_m=round(abs(b) * L / 2, 3), dreh_ende_3sigma_m=round(3 * sb * L / 2, 3),
               streuung=round(float(np.median(np.abs(w - (a + b * (u - um))))), 4), u_spanne=[round(float(tu.min()), 2), round(float(tu.max()), 2)])
    out["richtung_belegt"] = bool(3 * sb * L / 2 <= tol)
    if not out["richtung_belegt"]: out["grund"] = f"Drehung nicht belegt: 3 sigma_b x L/2 = {3 * sb * L / 2:.3f} m > Fototoleranz {tol}"
    r_ = w - (a + b * (u - um)); tz, wz, iz = _abschnitte(z, r_, rf, z0, z1, bin_z, min_refs, min_punkte); gz = _gerade(tz, wz)
    if gz is None: out.update(lotrecht=False, neigung=None, grund_lot=f"nur {len(tz)} Hoehenabschnitte - Neigung nicht messbar, Lotrechte nicht gestuetzt")
    else:
        c, sc = gz[1], gz[4]
        out.update(neigung=dict(c_je_m=round(c, 6), sigma_c=round(sc, 6), dw_ueber_hoehe_m=round(c * H, 3), dw_3sigma_m=round(3 * sc * H, 3), abschnitte=iz),
                   lotrecht=bool(abs(c) * H <= tol and 3 * sc * H <= tol))
        if not out["lotrecht"]: out["grund_lot"] = f"Neigung {c * H:+.3f} m ueber {H:.1f} m (3 sigma {3 * sc * H:.3f}) - Fotos stuetzen die Lotrechte nicht (Grenze {tol})"
    ha = {}
    for k_, sel in (("gerade", rf % 2 == 0), ("ungerade", rf % 2 == 1)):
        t_, w_, _ = _abschnitte(u[sel], w[sel], rf[sel], u0, u1, bin_u, max(1, min_refs // 2 + 1), min_punkte); g_ = _gerade(t_, w_)
        ha[k_] = None if g_ is None else [round(g_[0] + g_[1] * (x - g_[2]), 3) for x in (u0, u1)]
    if ha["gerade"] and ha["ungerade"]:
        dmax = max(abs(p - q) for p, q in zip(ha["gerade"], ha["ungerade"])); ha["abweichung_ende_m"] = round(dmax, 3); out["haelften_einig"] = bool(dmax <= tol)
    else: ha["abweichung_ende_m"] = None; out["haelften_einig"] = None
    out["haelften"] = ha
    return out


def wand_messen(e, ebenen, w_wolke, tol=0.15, min_punkte=300, min_anteil=0.5, **kw):
    """Eine Wand -> dict(fassade, belegt, grund, lage (WL-Beleg), linie). belegt = Lage + Richtung + Lotrechte aus Fotokanten, Fotohaelften einig."""
    P, ref = sweep_lesen(e, ebenen)
    E = WL.entscheiden(e, w_wolke, tol, min_punkte, min_anteil, min_versatz=0.0)          # Lage-Beleg wie bauplan_wandlage; Versatz-Guard (b) ist hier kein Belegkriterium
    W = dict(fassade=e["fassade"], ebene=e["id"], lage=dict(w_lot=E["beleg"]["w_fotokanten"], belastbar=E["uebernommen"], grund=E["grund"], beleg=dict(
        (k, v) for k, v in E["beleg"].items() if k not in ("modi",))))
    if not E["uebernommen"]: W.update(belegt=False, grund="Lage nicht belastbar: " + E["grund"]); return W
    if P is None: W.update(belegt=False, grund="kein lesbarer Sweep"); return W
    L_ = wand_linie(e, P, ref, E["beleg"]["w_fotokanten"], tol, **kw); W["linie"] = L_
    gr = [x for x in (L_.get("grund"), L_.get("grund_lot")) if x]
    if L_.get("haelften_einig") is False: gr.append(f"Fotohaelften uneinig (gerade/ungerade Referenzen {L_['haelften']['abweichung_ende_m']} m > {tol} am Wandende)")
    if L_.get("haelften_einig") is None: gr.append("Fotohaelften nicht einzeln messbar")
    W.update(belegt=not gr and bool(L_.get("richtung_belegt")) and bool(L_.get("lotrecht")), grund="; ".join(gr) if gr else "Lage, Richtung und Lotrechte aus Fotokanten")
    return W


def linie_2d(e, W=None):
    """Wandlinie im Grundriss (Punkt p, Richtung r): aus den Fotokanten (W belegt) oder die LoD2-Fassadenebene (w = 0)."""
    o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float)
    if W and W.get("belegt"):
        L_ = W["linie"]; p = o + L_["u_m"] * d + L_["a"] * n; r = d + L_["b"] * n; return p, r / np.linalg.norm(r)
    return o, d / np.linalg.norm(d)


def schnitt(p1, r1, p2, r2):
    A = np.array([[r1[0], -r2[0]], [r1[1], -r2[1]]], float)
    if abs(np.linalg.det(A)) < 1e-9: return None
    t = np.linalg.solve(A, np.asarray(p2, float) - np.asarray(p1, float)); return np.asarray(p1, float) + t[0] * np.asarray(r1, float)


def ring_zuordnen(ring, fass, winkel=10.0, such=1.0):
    """LoD2-Ring (ccw) -> Waende in Ringfolge: je Fassade die Ringkanten mit paralleler Aussennormale (< winkel Grad) und Mittelpunkt <= such m von ihrer Ebene.
    LoD2 liefert nur ZUORDNUNG und REIHENFOLGE. -> (Liste [(fassade_id, ring_pos, kanten_idx, rms_ringpunkte)], nicht zugeordnete Kanten [(i, laenge)])."""
    R = ccw(ring); N = len(R); c = np.cos(np.radians(winkel)); zuw = []
    for i in range(N):
        a, b = R[i], R[(i + 1) % N]; t = b - a; l = float(np.linalg.norm(t)); best = None
        if l >= 1e-6:
            an = np.array([t[1], -t[0]]) / l; mitte = 0.5 * (a + b)
            for F in fass:
                nf = np.array(F["n"], float); of = np.array(F["o"], float); dist = abs(float((mitte - of) @ nf))
                uu = float((mitte - of) @ np.array(F["d"], float)); ub = F.get("u") or [-np.inf, np.inf]             # Kantenmitte auch IN der Fassadenbreite (+- such)
                if an @ nf >= c and dist <= such and ub[0] - such <= uu <= ub[1] + such and (best is None or dist < best[1]): best = (F["id"], dist)
        zuw.append((best[0] if best else None, l))
    # Ringanfang an einen Wandwechsel legen (eine Wand ueber den Ringanfang hinweg zaehlt sonst doppelt in der Reihenfolge)
    i0 = next((i for i in range(N) if zuw[i][0] is not None and zuw[i][0] != zuw[i - 1][0]), 0)
    zu = {}; frei = []; per = 0.0
    for k in range(N):
        i = (i0 + k) % N; f, l = zuw[i]
        if f: zu.setdefault(f, []).append((i, per + l / 2))
        elif l >= 1e-6: frei.append((i, round(l, 3)))
        per += l
    out = []
    for F in fass:
        if F["id"] not in zu: continue
        ks = [i for i, _ in zu[F["id"]]]; nf = np.array(F["n"], float); o = np.array(F["o"], float)
        pk = np.unique(np.array(sum(([R[i], R[(i + 1) % N]] for i in ks), [])), axis=0)
        rms = float(np.sqrt(np.mean(((pk - o) @ nf) ** 2)))
        out.append((F["id"], min(p for _, p in zu[F["id"]]), ks, round(rms, 4)))
    out.sort(key=lambda x: x[1])
    return out, frei, per


def rahmen_sigma(ausrichtung):
    """Unabhaengige Lage des Modellrahmens aus der GPS-Probe der Ausrichtung -> (mass_sd_rel, dreh_sd_rad, quelle) oder (0, 0, ANNAHME)."""
    try:
        g = json.load(open(ausrichtung))["transformation"]["gps_ehrlich"]
        if isinstance(g, str): g = __import__("ast").literal_eval(g)
        return float(g["mass_sd_rel"]), float(np.radians(g["dreh_sd_grad"])), f"GPS-Probe {os.path.basename(ausrichtung)} gps_ehrlich (Massstab +-{100 * g['mass_sd_rel']:.1f} %, Drehung +-{g['dreh_sd_grad']:.2f} Grad)"
    except Exception as x:
        return 0.0, 0.0, f"ANNAHME: keine unabhaengige Rahmenlage lesbar ({type(x).__name__}) - sigma_rahmen 0, Veto-Grenze nur aus Foto- und LoD2-Streuung"


def _sigma_w(W, u):
    L_ = W["linie"]; return float(np.sqrt(L_["sigma_a"] ** 2 + ((u - L_["u_m"]) * L_["sigma_b"]) ** 2))


def grundriss(ring, fass, waende, ausrichtung=None, tol=0.15, winkel_min=30.0):
    """Ring + Fassadenebenen + Wandmessungen {fassade: wand_messen-dict} -> Grundriss-dict (waende, ecken, polygon_uv, rc, urteil, schwellen_herleitung).
    Veto: Ecke > Grenze -> konflikt_foto_lod2, beide Waende 'veto' (nicht aus Fotos gebaut). Polygon = Schnitt aufeinanderfolgender Linien (Foto oder LoD2-Rueckhalt)."""
    folge, frei, umfang = ring_zuordnen(ring, fass); FI = {F["id"]: F for F in fass}
    ms, dr, rq = rahmen_sigma(ausrichtung) if ausrichtung else (0.0, 0.0, "ANNAHME: keine Ausrichtungsdatei - sigma_rahmen 0")
    G = dict(quelle=QUELLE, zeit=time.strftime("%Y-%m-%d %H:%M"), tol=tol, rahmen_sigma=dict(mass_sd_rel=ms, dreh_sd_grad=round(float(np.degrees(dr)), 4), quelle=rq),
             ring_lod2=np.round(ccw(ring), 3).tolist(), ring_frei=frei, schwellen_herleitung=[])
    if len(folge) < 3: G.update(rc=RC_NICHT, urteil=f"nur {len(folge)} Fassadenebenen am LoD2-Grundriss - nicht als Schnittfolge darstellbar"); return G
    if sum(l for _, l in frei) > 0.25 * umfang: G.update(rc=RC_NICHT, urteil=f"{sum(l for _, l in frei):.1f} von {umfang:.1f} m Grundrissumfang ohne Fassadenebene - Grundriss nicht durch Wandebenen abgedeckt"); return G
    ids = [f for f, *_ in folge]; rms = {f: r for f, _, _, r in folge}
    WA = {f: dict(waende.get(f) or dict(fassade=f, belegt=False, grund="keine Wandebene (ebenen.json)")) for f in ids}
    for f in ids:
        W = WA[f]; W["sigma_lod2_m"] = rms[f]
        if W.get("linie") and W["linie"].get("a") is not None:
            W["linie"]["versatz_mitte_m"] = W["linie"]["a"]
    RQ_ = ccw(ring); mitte_ = RQ_.mean(0)                                             # Hebel der Rahmen-Unsicherheit (Drehung/Massstab) um das Gebaeude
    def ecken_rechnen():
        E = []
        for k, f in enumerate(ids):
            g = ids[(k + 1) % len(ids)]; ef, eg = FI[f], FI[g]
            pf, rf = linie_2d(ef, WA[f]); pg, rg = linie_2d(eg, WA[g]); qf, sf = linie_2d(ef); qg, sg = linie_2d(eg)
            wink = float(np.degrees(np.arccos(min(1.0, abs(float(sf @ sg))))))
            if wink < winkel_min: return None, f"Ecke {f}/{g}: Waende fast parallel ({wink:.1f} Grad < {winkel_min}) - Stufe/Versatz nicht als Schnitt darstellbar"
            cf = schnitt(pf, rf, pg, rg); cl = schnitt(qf, sf, qg, sg)
            if cf is None or cl is None: return None, f"Ecke {f}/{g}: kein Schnitt"
            sinw = abs(float(rf[0] * rg[1] - rf[1] * rg[0])); sig_f = 0.0
            for h, eh in ((f, ef), (g, eg)):
                if WA[h].get("belegt"): sig_f += _sigma_w(WA[h], float((cf - np.array(eh["o"], float)) @ np.array(eh["d"], float))) ** 2
            sig_f = float(np.sqrt(sig_f) / max(sinw, 1e-6)); sig_l = float(np.sqrt(rms[f] ** 2 + rms[g] ** 2)); r_ = float(np.linalg.norm(cl - mitte_))
            sig_r = float(np.hypot(ms * r_, dr * r_)); grenze = 3.0 * float(np.sqrt(sig_f ** 2 + sig_l ** 2 + sig_r ** 2)); ab = float(np.linalg.norm(cf - cl))
            RQ = np.array(G["ring_lod2"]); nah = float(np.min(np.linalg.norm(RQ - cf, axis=1)))
            beide = WA[f].get("belegt") and WA[g].get("belegt"); eine = WA[f].get("belegt") or WA[g].get("belegt")
            urt = ("konflikt_foto_lod2" if ab > grenze else "vereinbar") if eine else "nicht belegt (beide Waende LoD2-Rueckhalt)"
            E.append(dict(ecke=f"{f}/{g}", waende=[f, g], foto_uv=np.round(cf, 3).tolist(), lod2_uv=np.round(cl, 3).tolist(), abstand_m=round(ab, 3),
                          abstand_naechster_ringpunkt_m=round(nah, 3), eckwinkel_grad=round(wink, 2), quelle="Fotokanten (beide Waende)" if beide else
                          ("Fotokante + LoD2-Rueckhalt" if eine else "LoD2-Rueckhalt"), veto_grenze_m=round(grenze, 3),
                          veto_herleitung=dict(sigma_foto_m=round(sig_f, 4), sigma_lod2_m=round(sig_l, 4), sigma_rahmen_m=round(sig_r, 4), r_m=round(r_, 2),
                                               formel="3 x sqrt(sigma_foto^2 + sigma_lod2^2 + sigma_rahmen^2), sigma_rahmen = r x sqrt(mass_sd^2 + dreh_sd^2), r = Abstand LoD2-Ecke vom Grundriss-Schwerpunkt"), urteil=urt))
        return E, ""
    E, warum = ecken_rechnen()
    if E is None: G.update(rc=RC_NICHT, urteil=warum, waende=list(WA.values())); return G
    konf = [x for x in E if x["urteil"] == "konflikt_foto_lod2"]
    for x in konf:
        for f in x["waende"]:
            if WA[f].get("belegt"):
                WA[f].update(belegt=False, veto=True, grund=f"VETO konflikt_foto_lod2 an Ecke {x['ecke']}: {x['abstand_m']} m > Grenze {x['veto_grenze_m']} m - nicht aus Fotos gebaut, nicht verschoben")
    E_bau, _ = ecken_rechnen() if konf else (E, "")
    for x in E: G["schwellen_herleitung"].append(dict(name="VETO_GRENZE_ECKE", ecke=x["ecke"], wert=x["veto_grenze_m"], fallback=None, annahme=ms == 0.0,
                                                      quelle=f"3 x sqrt(sigma_foto {x['veto_herleitung']['sigma_foto_m']} + sigma_lod2 {x['veto_herleitung']['sigma_lod2_m']} "
                                                             f"+ sigma_rahmen {x['veto_herleitung']['sigma_rahmen_m']}) [quadratisch]; Rahmen: {rq}"))
    G["schwellen_herleitung"] += [dict(name="TOL", wert=tol, fallback=0.15, annahme=False, quelle="Fototoleranz wie bauplan_wandlage (--tol): Ebene +- tol, Drehung 3 sigma an den Enden, Neigung, Haelften"),
                                  dict(name="MIN_FOTOS_ABSCHNITT", wert=3, fallback=3, annahme=False, quelle="Spec H0 R3 / KERNMETHODE: Mass erst ab >= 3 Fotos (verschiedene Referenzen je Abschnitt)"),
                                  dict(name="ABSCHNITT_U_M / _Z_M", wert=[1.0, 2.0], fallback=None, annahme=False, quelle="Rechenraster (Klasse A): gleich gewichtete Mediane; Urteil haengt an sigma, nicht an der Breite")]
    poly = [x["foto_uv"] for x in E_bau]                                          # Ecken in Ringfolge (Wand k zwischen Ecke k-1/k und k/k+1)
    nb = [f for f in ids if not WA[f].get("belegt")]
    G.update(waende=list(WA.values()), ecken=E, ecken_bau=E_bau if konf else None, polygon_uv=poly, waende_foto=[f for f in ids if WA[f].get("belegt")], waende_nicht_belegt=nb,
             konflikte=[x["ecke"] for x in konf])
    p_ = np.array(poly); fl = 0.5 * float(np.sum(p_[:, 0] * np.roll(p_[:, 1], -1) - np.roll(p_[:, 0], -1) * p_[:, 1])); G["flaeche_m2"] = round(fl, 2)
    q_ = np.array([x["lod2_uv"] for x in E_bau]); gleich = (((np.roll(p_, -1, 0) - p_) * (np.roll(q_, -1, 0) - q_)).sum(1) > 0).all()
    if fl <= 0 or not gleich: G.update(rc=RC_NICHT, urteil="Polygon aus den Schnitten verdreht/ueberschlagen (Kante gegen die LoD2-Richtung) - nicht gebaut"); return G
    if konf: G.update(rc=RC_ROT, urteil=f"ROT konflikt_foto_lod2 an {', '.join(G['konflikte'])} - betroffene Waende NICHT aus Fotos (Veto), Ursache klaeren")
    elif nb: G.update(rc=RC_TEIL, urteil=f"{len(ids) - len(nb)} von {len(ids)} Waenden aus Fotokanten; nicht belegt (LoD2-Rueckhalt, ohne Fotomass): {', '.join(nb)}")
    else: G.update(rc=0, urteil=f"alle {len(ids)} Waende und Ecken aus Fotokanten, LoD2 nur Veto (alle Ecken vereinbar)")
    return G


def hoehen_gegenprobe(G, od, fass):
    """Wandoberkante aus Fotokanten (dach_profil.json traufe_foto) je Wand gegen LoD2 (Fassaden-Oberkante) und Wolke (massstab_hoehe.json traufe.waende) - nur Gegenprobe."""
    A = os.path.join(od, "audit"); out = []
    try: DP = json.load(open(os.path.join(A, "dach_profil.json")))
    except Exception: DP = {}
    try: MH = json.load(open(os.path.join(A, "massstab_hoehe.json")))
    except Exception: MH = {}
    tf = (DP.get("traufe_foto") or {}).get("seiten") or {}
    tr = MH.get("traufe") or {}; ww = {w_["id"]: w_ for w_ in tr.get("waende", [])}; grenze = tr.get("tol_m")
    hl = next((h for h in (MH.get("schwellen_herleitung") or []) if h.get("name") == "TOL_TRAUFE"), None)
    for W in G.get("waende", []):
        F = next(F for F in fass if F["id"] == W["fassade"]); nf = np.array(F["n"], float); best = None
        for k, s in tf.items():
            v = DP.get(k[1]) if k[1] in ("d", "n") else None
            if v is None or not s.get("gueltig"): continue
            dot = float((1 if k[0] == "+" else -1) * np.array(v, float)[:2] @ nf)
            if dot > 0.9 and (best is None or dot > best[1]): best = (k, dot, s)
        wid = "w" + W["fassade"][1:]; z_l = float(F["z"][1]) if F.get("z") else None; z_w = (ww.get(wid) or {}).get("z_ende")
        h = dict(seite_traufe=best[0] if best else None, z_wand_foto=best[2].get("z_wand") if best else None, fotos=best[2].get("fotos") if best else None,
                 z_lod2=None if z_l is None else round(z_l, 3), z_wolke=z_w, grenze_m=grenze, grenze_quelle=(hl or {}).get("quelle"))
        if h["z_wand_foto"] is not None:
            for k, v in (("lod2", z_l), ("wolke", z_w)):
                if v is not None: h[f"foto_minus_{k}_m"] = round(h["z_wand_foto"] - v, 3)
            ds = [abs(h[k]) for k in ("foto_minus_lod2_m", "foto_minus_wolke_m") if k in h]
            h["urteil"] = "keine Gegenprobe" if not ds or grenze is None else ("vereinbar" if max(ds) <= grenze else "konflikt_foto_lod2 (Hoehe, nur gemeldet)")
        else: h["urteil"] = "keine Wandoberkante aus Fotokanten (traufe_foto fehlt)"
        W["hoehe"] = h; out.append(h)
    return out


def korrekturen_markieren(kp, waende_foto, aus=False):
    """'wandversatz'-Scheiben (bauplan_wandlage) der aus Fotos gebauten Waende: 'im_grundkoerper' True (aus=True: alle Marken entfernen). -> Anzahl markiert."""
    if not os.path.exists(kp): return 0
    KO = json.load(open(kp)); n = 0
    for K in KO.get("korrekturen", []):
        if K.get("art") != "wandversatz": continue
        if not aus and K.get("fassade") in waende_foto: K["im_grundkoerper"] = True; n += 1
        else: K.pop("im_grundkoerper", None)
    json.dump(KO, open(kp, "w"), indent=1); return n


def fuer_bau(od, lod2_id, teil):
    """Verbraucher dach_bauen.gebaeude_aus_lod2: -> (polygon_uv (k, 2), belege) fuer den LoD2-Teil 'teil', oder None (alter Weg). Nur wenn die Datei zum Objekt passt
    (lod2_id, teil), ein Polygon da ist, mindestens eine Wand aus Fotokanten kommt und GRUNDKOERPER_LOD2 != 1."""
    if os.environ.get("GRUNDKOERPER_LOD2") == "1": return None
    p = os.path.join(od, "audit", DATEI)
    try: G = json.load(open(p))
    except Exception: return None
    if G.get("lod2_id") != lod2_id or G.get("teil") != teil or not G.get("polygon_uv") or not G.get("waende_foto") or G.get("rc") == RC_NICHT: return None
    P = np.array(G["polygon_uv"], float); su, sv = np.ptp(P[:, 0]), np.ptp(P[:, 1])
    ws = {W["fassade"]: W for W in G["waende"]}
    bel = [dict(seite="wand", element=f"Grundriss Teil {teil}",
                quelle=f"Fotokanten: Wandebenen aus dem Kanten-Sweep je Wand (tools/grundkoerper_fotokanten.py, {G.get('zeit')}): {len(G['waende_foto'])} von {len(ws)} Waenden mit Lage, "
                       f"Richtung und Lotrechte aus triangulierten Fotokanten (>= 3 Fotos je Abschnitt), Ecken = Schnitt der Foto-Wandebenen; LoD2 {lod2_id} nur Veto/Zuordnung",
                breite_u=round(float(su), 2), tiefe_v=round(float(sv), 2), flaeche_m2=G.get("flaeche_m2"), beleg=f"audit/{DATEI}",
                waende={f: dict(versatz_m=W["linie"]["a"], richtung_grad=W["linie"]["richtung_grad"], fotos=W["linie"]["fotos"], punkte=W["linie"]["punkte"])
                        for f, W in ws.items() if W.get("belegt")},
                ecken={x["ecke"]: dict(abstand_lod2_m=x["abstand_m"], veto_grenze_m=x["veto_grenze_m"], urteil=x["urteil"]) for x in G.get("ecken", [])},
                hinweis=G.get("urteil"),
                # 01.12.2026 Integration (QUELLE ALS FELD, quellen_waechter liest nur noch gestalt_quelle): kleinste Fotozahl der belegten Waende
                gestalt_quelle=GQ.messung("grundkoerper_fotokanten", n_fotos=min([int((W.get("linie") or {}).get("fotos") or 0) for W in ws.values() if W.get("belegt")] or [0]),
                                          teil=teil, waende=sorted(f for f, W in ws.items() if W.get("belegt"))))]
    for f in G.get("waende_nicht_belegt", []):
        W = ws[f]
        bel.append(dict(seite="wand", element=f"Grundriss Teil {teil} Wand {f} (nicht belegt)", rolle="veto_rueckhalt_ohne_fotomass",
                        quelle=f"LoD2 {lod2_id} Fassadenebene {f} als Veto-Rueckhalt, ohne Fotomass - Grund: {W.get('grund', '')}",
                        laenge_m=(W.get("linie") or {}).get("laenge_m")))
    return P, bel


def ring_aus_objekt(obj):
    """LoD2-Hauptteil (groesste GroundSurface) im Modellrahmen u/v wie dach_bauen -> (ring, teil_index, lod2_id) oder (None, None, None)."""
    from lod2_gebaeude import grundflaechen
    r = obj["rahmen"]; m0 = np.array(r["mitte_utm"], float); xh = np.array(r["xhat_utm"], float); yh = np.array(r["yhat_utm"], float)
    meta, gr, _ = grundflaechen(obj, obj["lod2"]["gml"])
    if meta is None or not gr: return None, None, None
    polys = [ccw(np.c_[(p[:, :2] - m0) @ xh, (p[:, :2] - m0) @ yh]) for p in gr]
    fl = [0.5 * abs(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])) for p in polys]; h = int(np.argmax(fl))
    return polys[h], h, obj["lod2"]["id"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("ebenen"); ap.add_argument("--fassade", required=True); ap.add_argument("--wolke")
    ap.add_argument("--tol", type=float, default=0.15); ap.add_argument("--lod2_ring", help="JSON {ring, teil, lod2_id} statt GML (Tests / Objekte ohne GML)")
    ap.add_argument("--ausrichtung", help="SFM-AUSRICHTUNG-*.json (GPS-Probe fuer sigma_rahmen); Standard messprotokoll/SFM-AUSRICHTUNG-<ordnername>.json")
    ap.add_argument("--trocken", action="store_true"); a = ap.parse_args()
    od = os.path.dirname(os.path.abspath(a.objekt)); A = os.path.join(od, "audit"); aus = os.path.join(A, DATEI); kp = os.path.join(A, "schleife_korrekturen.json")
    def nicht(t):
        print(f"GRUNDKOERPER: {t} - Grundkoerper bleibt LoD2 (Waechter rot)", flush=True)
        if not a.trocken:
            if os.path.exists(aus): os.remove(aus)
            korrekturen_markieren(kp, [], aus=True)
        return RC_NICHT
    ej = os.path.join(a.ebenen, "ebenen.json"); fj = os.path.join(a.fassade, "fassaden.json")
    if not (os.path.exists(ej) and os.path.exists(fj)): return nicht(f"{ej} oder {fj} fehlt")
    obj = json.load(open(a.objekt))
    if a.lod2_ring: R_ = json.load(open(a.lod2_ring)); ring, teil, lid = np.array(R_["ring"], float), R_.get("teil", 0), R_.get("lod2_id")
    elif (obj.get("lod2") or {}).get("gml") and os.path.exists(obj["lod2"]["gml"]): ring, teil, lid = ring_aus_objekt(obj)
    else: ring = None
    if ring is None: return nicht("kein LoD2-Grundriss (Zuordnung/Reihenfolge der Waende)")
    au = a.ausrichtung or os.path.join(od, "messprotokoll", f"SFM-AUSRICHTUNG-{os.path.basename(od)}.json")
    fass = json.load(open(fj))["fassaden"]
    WO = np.asarray(np.load(a.wolke, mmap_mode="r")[::4, :3], dtype=np.float64) if a.wolke and os.path.exists(a.wolke) else None
    waende = {}
    for e in json.load(open(ej))["ebenen"]:
        if e.get("art") != "wand": continue
        ww, nw = WL.wolke_modus(WO, e); W = wand_messen(e, a.ebenen, ww, a.tol); W["lage"]["wolke_punkte"] = nw; waende[e["fassade"]] = W
    G = grundriss(ring, fass, waende, au if os.path.exists(au) else None, a.tol); G.update(lod2_id=lid, teil=teil, objekt=os.path.basename(od))
    hoehen_gegenprobe(G, od, fass)
    for W in G.get("waende", []):
        L_ = W.get("linie") or {}; h = W.get("hoehe") or {}
        print(f"GRUNDKOERPER {W['fassade']}: {'AUS FOTOKANTEN' if W.get('belegt') else 'NICHT BELEGT (LoD2-Rueckhalt, ohne Fotomass)'} - Versatz {L_.get('a', '-')} m, Richtung "
              f"{L_.get('richtung_grad', '-')} Grad gegen LoD2 (3 sigma an den Enden {L_.get('dreh_ende_3sigma_m', '-')} m), Neigung {(L_.get('neigung') or {}).get('dw_ueber_hoehe_m', '-')} m, "
              f"{L_.get('punkte', '-')} Pkt, {L_.get('fotos', '-')} Fotos, Streuung {L_.get('streuung', '-')}; Wandoberkante Foto {h.get('z_wand_foto')} / LoD2 {h.get('z_lod2')} / Wolke {h.get('z_wolke')} "
              f"({h.get('urteil')}); {W.get('grund')}", flush=True)
    for x in G.get("ecken", []):
        print(f"ECKE {x['ecke']}: Foto {x['foto_uv']} LoD2 {x['lod2_uv']} Abstand {x['abstand_m']} m, Veto-Grenze {x['veto_grenze_m']} m -> {x['urteil']} ({x['quelle']})", flush=True)
    print(f"-> GRUNDKOERPER rc {G['rc']}: {G['urteil']}", flush=True)
    if G["rc"] == RC_NICHT: return nicht(G["urteil"])
    if a.trocken: return G["rc"]
    os.makedirs(A, exist_ok=True); json.dump(G, open(aus, "w"), indent=1)
    n = korrekturen_markieren(kp, G["waende_foto"]); print(f"-> {aus} ({n} wandversatz-Scheiben im Grundkoerper)", flush=True)
    return G["rc"]


if __name__ == "__main__": sys.exit(main())
