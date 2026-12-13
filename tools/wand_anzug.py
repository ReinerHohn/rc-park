#!/usr/bin/env python3
"""wand_anzug.py - TURMWAND AUF DIE GEPEILTE EBENE (Lage + Anzug je Seite) und ALLES, WAS AN DER WAND HAENGT, MIT (13.12.2026, Planschritt E, Befund ABW67).

Warum: tools/wandebenen.py peilt je Seite eine Wandebene aus Fotopunkten (>= 3 Fotos je Punkt, trianguliert). Nord f00 neigt sich -0,0068 m/m (z35 -0,556 gegen
gebaut -0,405), West f03 -0,010 m/m (z30 -0,226 gegen -0,013) - der Generator baute jede Turmwand SENKRECHT (turm_vektor.wand_teil, ein w je Wand). Die Uhr
brauchte darum einen Wand-Rueckschnitt (bauteile.uhr_v3_bauen 'Wandkonflikt'), das Band in Uhrhoehe stand schief (ABW67).

Bauweise (V3: "Wandebene -> Masse auf der Ebene -> Baustein"): der Generator baut wie bisher lotrecht auf der Massliste (w_gebaut), am ENDE verschiebt
verziehen() jeden Eckpunkt des fertigen Koerpers um  sum_f  dw_f(z) * n_f * s_f(p)  mit  dw_f(z) = w_ebene_f(z) - w_gebaut_f  (Ebene der Peilung an ihrer
Punktmitte u_m). s_f = 1 an der Wand f und bis TIEFE_VOLL_M dahinter / AUSSEN_VOLL_M davor / SEITE_VOLL_M ueber ihre Ecken hinaus, linear auf 0 bis *_NULL_M.
Folge: Wandflaeche, Fenster/Laibungen, Gesimse/Baender, Vorbau, Steine/Relief, Eckquader, Umgang folgen der geneigten Ebene ihrer Wand OHNE eigenen Code
(eine Abbildung, keine Sonderloesung je Bauteil); an der Ecke addieren sich beide Waende (~rechtwinklig) -> Ecke = Schnitt der beiden geneigten Ebenen, keine
Luecke/kein Ueberstand. Ein Punkt folgt Wand g nur, wenn er nicht deutlich naeher an einer anderen Wand liegt (Eckzone ECK_VOLL_M/ECK_NULL_M) - sonst
wuerden Fenster nahe der Ecke seitlich mit der Nachbarwand wandern. Ueber dem Wandkopf (Dach, Laterne) wird nichts bewegt; absolut gemessene Punkte im Wandbereich (Traufkasten-Unterkante, Uhr auf der
gepeilten Ebene) rechnet der Bau vorher mit zurueck() bzw. dw() zurueck, damit sie nach dem Verziehen wieder auf ihrer Messung stehen.
GUARD je Seite (sonst senkrecht wie bisher + laute Zeile): Ebene vorhanden, >= ANZUG_MIN_PUNKTE Punkte in der Ebene, Hoehenspanne der Punkte >=
wandlage_fotokanten.ANZUG_MIN_SPANNE, |c_z| <= wandlage_fotokanten.ANZUG_MAX (tan 2 Grad), gebaute Wand der Peilung = Massliste (sonst Altstand). Ost f02 hat
nur Punkte bis z 10 -> senkrecht (nie extrapoliert). Drehung im Grundriss (b_u der Ebene) wird NICHT angewandt (Ecken bleiben Silhouetten-geprueft) - Bericht.
Quelle der Gestalt = Fotopunkte (wandebenen.json); dichte Wolke/LoD2/DOM1 kommen nicht vor. Abschalten (Vergleich): RCPARK_WAND_ANZUG=aus.
13.12.2026 WANDPROFIL statt Gerade (Zweig wand-stufe-1213): stehen die Peilpunkte in wandebenen.json, waehlt wandebenen.wandprofil je Seite senkrecht | gerade |
1 Stufe | 2 Stufen (MSAC-BIC, Occam-Fenster, Guards je Segment) - Brueche NUR auf horizontalen Fotokanten der Seite (audit/linien_auto.json: Gesims/Band, >= 3 Fotos,
Oberkante), Punkte auf dem Band zaehlen nicht. Stufenwand: verziehen() schneidet den Koerper an jedem Bruch waagrecht (split_by_plane), verschiebt jede Scheibe mit der
Lage ihres Segments und vereinigt -> Ruecksprung als waagrechter Absatz; Fenster/Uhr/Gesimse/Eckquader/Ortsteine folgen dem Segment, in dem sie liegen (ein Teil
genau ueber dem Bruch wird mitgeschnitten - Bericht). Segmente sind senkrecht: eine Rahmenkippung (tools/lot_wandneigung.py) wird nicht als Anzug gebaut, das Modell
bleibt im Kamerarahmen der Kette. Ohne Punkte (alte JSON) gilt die Ebene wie bisher. Vergleich: RCPARK_WAND_PROFIL=ebene (alte Gerade aus der Ebene).

Verwandt: tools/wandebenen.py (Peilung, Quelle), tools/turm_vektor.py (lotrechter Turmkoerper, Absatz je Wand), tools/wandlage_fotokanten.py (Anzug nur fuer die
Messflaeche, ABW106), fassaden_kette.koerper_flaeche_neigung (Relief folgt einer im Grundriss gedrehten Wand).
Vorlaeufer: keiner am Koerper (ABW106/107: Koerperwand blieb lotrecht, Anzug nur Messflaeche).

Aufruf (Bericht):  tools/py tools/wand_anzug.py <objektordner>      -> Zeile je Seite (aktiv/senkrecht + Grund), rc 0
Im Generator:      A = wand_anzug.laden(objektordner); koerper = wand_anzug.verziehen(koerper, A)   (bauteile.wand_anzug_anwenden)
Test: tools/test_wand_anzug.py (synthetisch: geneigte Ebene gemessen, Wand senkrecht gebaut -> rot; verzogen -> gruen; Ecke, Anbau, Dach, Guard).
"""
import os, sys, json
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
ANZUG_MIN_PUNKTE = 12      # Punkte in der Ebene (je >= 3 Fotos): unter 12 bestimmen 2-3 Ausreisser die Steigung (RANSAC TOL 6 cm, Spanne >= 12 m -> 1 Punkt je Meter)
TIEFE_VOLL_M = 1.5         # m hinter der Wand: bis hier folgt alles voll (Laibungen/Nischen <= 1,0 m, hohle Wand 0,10 m, Torbogen-Gewaende)
TIEFE_NULL_M = 3.0         # m hinter der Wand: ab hier nichts mehr (Durchfahrt-Inneres, Gegenwand) - dazwischen linear
AUSSEN_VOLL_M = 2.5        # m vor der Wand: Vorbau/Erker/Galerie (Ausladung <= 2 m), folgen voll
AUSSEN_NULL_M = 4.0        # m vor der Wand: Nachbarteile (Rundkoerper, Gelaende) bleiben
SEITE_VOLL_M = 0.5         # m ueber die Ecke hinaus: Eckquader/Ortsteine (Vorsprung <= 0,3 m) folgen voll
SEITE_NULL_M = 2.0         # m ueber die Ecke hinaus: nichts mehr
ECK_VOLL_M = 0.6           # m: Punkt liegt hoechstens so viel tiefer hinter Wand g als hinter seiner eigenen Wand -> folgt g voll (Eckzone: Eckquader, Ortsteine)
ECK_NULL_M = 1.2           # m: ab hier gehoert der Punkt nur zu seiner eigenen Wand (Fenster 2 m neben der Ecke wandern nicht seitlich mit der Nachbarwand)
KOPF_EPS_M = 0.001         # Punkte bis Wandkopf + 1 mm gehoeren zur Wand; darueber Dach (unbewegt)
GEBAUT_TOL_M = 0.002       # Peilung verglich gegen eine andere Massliste (w gebaut weicht ab) -> Altstand, Guard


def _wl():
    sys.path.insert(0, HIER)
    import wandlage_fotokanten as WL
    return WL


def kanten_laden(od):
    """Horizontale Fotokanten je Seite aus audit/linien_auto.json (Gesims/Band/Verdachung/Stufe: z0, z1, u0, u1, fotos). Datei fehlt -> {} (= keine Stufe baubar)."""
    p = os.path.join(od, "audit", "linien_auto.json"); K = {}
    if not os.path.exists(p): return K
    try: F = json.load(open(p)).get("fassaden") or {}
    except Exception: return K
    for f, v in F.items():
        L = v if isinstance(v, list) else ((v or {}).get("bauteile") or [])
        K[f] = [dict(z0=float(t["z0"]), z1=float(t["z1"]), u0=t.get("u0"), u1=t.get("u1"), fotos=int(t.get("fotos") or 0), typ=t.get("typ") or t.get("art"))
                for t in L if isinstance(t, dict) and t.get("z0") is not None and t.get("z1") is not None]
        for k in K[f]:
            if k["u0"] is None: k.pop("u0")
            if k["u1"] is None: k.pop("u1")
    return K


def profil_lage(r, z):
    """Wandlage des LOTRECHTEN Profils (Lotrahmen, ohne Rahmenkippung): Stufenprofil (Lage des Segments) oder Gerade a + c_z (z - z_ref)."""
    if r.get("brueche"): return np.asarray(r["lagen"], float)[np.searchsorted(np.asarray(r["brueche"], float), np.asarray(z, float), side="right")]
    return r["a"] + r["c_z"] * (np.asarray(z, float) - r["z_ref"])


def rahmen(r, z):
    """Anteil der RAHMENKIPPUNG an der Wandlage im Kamerarahmen der Kette: k_f (z - z0), k_f = t.n (Lot-Tor tools/lot_wandneigung.py, t in m/m), z0 = halbe
    Wandhoehe (die Massliste w gilt als mittlere Lage). 0 ohne Lot-Messung."""
    return r.get("rahmen_k", 0.0) * (np.asarray(z, float) - r.get("rahmen_z0", 0.0))


def lage(r, z):
    """Wandlage (m, Wandrahmen der Kette = Kamerarahmen) auf Hoehe z: lotrechtes Profil + Rahmenkippung."""
    return profil_lage(r, z) + rahmen(r, z)


def lot_laden(od):
    """Rahmenkippung t (m/m, Richtung, in die die Spitze im Kamerarahmen wandert) aus audit/lot_wandneigung.json, oder None (fehlt / ohne Urteil / aus)."""
    if os.environ.get("RCPARK_RAHMEN_KIPPUNG") == "aus": return None
    p = os.path.join(od, "audit", "lot_wandneigung.json")
    try: L = json.load(open(p))
    except Exception: return None
    t = L.get("t_cm_m")
    if not t or L.get("rc") not in (0, 3): return None
    return dict(t=[float(t[0]) / 100.0, float(t[1]) / 100.0], quelle=p, betrag_cm_m=L.get("betrag_cm_m"), sigma_cm_m=L.get("sigma_cm_m"), anzug_cm_m=L.get("anzug_cm_m"))


def anzug_je_wand(WE, T, kanten=None, lot=None):
    """WE = Inhalt audit/wandebenen.json, T = turm_massliste (gueltig), kanten = kanten_laden() (None = {} : keine Stufe). -> {fassade: dict(ok, grund, n, c,
    w_gebaut, a, c_z, z_ref, [brueche, lagen], modell, profil, rahmen_k, u_lo, u_hi, ...)}. dw(z) = lage(r, z) - w_gebaut bei ok, sonst nur rahmen(r, z).
    lot = lot_laden(): Peilpunkte werden VOR der Modellwahl in den Lotrahmen gerechnet (w - k_f (z - z0)) - die Rahmenkippung ist kein Anzug (Nutzer 13.12.:
    Modell lotrecht, Kippung nicht als Wandneigung); gebaut wird im Kamerarahmen der Kette = Profil + Rahmenkippung (Fotoabgleich ohne Aenderung im selben Rahmen,
    Druck lotrecht ueber lot_drehung)."""
    WL = _wl(); out = {}
    sys.path.insert(0, HIER)
    import wandebenen as WEB
    ecken = np.asarray(T.get("ecken") or [], float)
    for w in T.get("waende") or []:
        f = w.get("fassade"); r = dict(fassade=f, ok=False, grund=None)
        try:
            n = np.asarray(w["n"], float)[:2]; ln = float(np.linalg.norm(n)); n = n / ln; c = float(w["c"]) / ln; wg = float(w["w"])
        except Exception:
            r["grund"] = "Wand ohne n/c/w in der Massliste"; out[f] = r; continue
        t = np.array([-n[1], n[0]]); r.update(n=n.tolist(), c=c, w_gebaut=wg)
        zk_ = float((T.get("wandkopf") or {}).get("z") or 0.0)
        if lot: r.update(rahmen_k=round(float(np.dot(lot["t"], n)), 6), rahmen_z0=round(0.5 * zk_, 3))
        if len(ecken):
            auf = ecken[np.abs(ecken @ n - c) < 0.01]
            if len(auf) >= 2: r.update(u_lo=float((auf @ t).min()), u_hi=float((auf @ t).max()))
        S = ((WE or {}).get("seiten") or {}).get(f) or {}; E = S.get("ebene")
        if not E: r["grund"] = "keine gepeilte Ebene (" + str(S.get("fehlt") or "Seite nicht gemessen") + ")"; out[f] = r; continue
        zs = E.get("z_spanne") or [0, 0]; sp = float(zs[1]) - float(zs[0]); np_ = int(E.get("punkte_in_ebene") or 0); cz = float(E["c_z"])
        r.update(fotos=int(E.get("fotos_in_ebene") or 0), a=float(E["a"]), c_z=cz, z_ref=float(E["z_ref"]), b_u=float(E.get("b_u") or 0.0), punkte=np_, z_spanne=[float(zs[0]), float(zs[1])], rms_m=E.get("rms_m"))
        wk = S.get("kette_w_gebaut"); r["modell"] = "ebene"
        if S.get("punkte") and os.environ.get("RCPARK_WAND_PROFIL") != "ebene":       # Wandprofil aus denselben Peilpunkten (Brueche nur auf Fotokanten)
            k_, z0_ = r.get("rahmen_k", 0.0), r.get("rahmen_z0", 0.0)
            P_lot = [dict(p, w=float(p["w"]) - k_ * (float(p["z"]) - z0_)) for p in S["punkte"] if all(x in p for x in ("u", "z", "w"))]
            Pr = WEB.wandprofil(P_lot, (kanten or {}).get(f, []))
            r["profil"] = {k: v for k, v in Pr.items() if k != "kandidaten"}; r["profil_kandidaten"] = {k: {x: c.get(x) for x in ("ok", "bic", "grund", "brueche", "lagen")} for k, c in Pr["kandidaten"].items()}
            if Pr.get("modell") is None:
                r["grund"] = "Wandprofil: " + str(Pr.get("grund")); out[f] = r; continue
            r["modell"] = Pr["modell"]; zs = Pr.get("z_spanne_in_toleranz") or [0.0, 0.0]          # nur Punkte, die das Profil tragen (Ausreisser spannen nichts auf)
            np_ = int(Pr.get("punkte_in_toleranz") or 0); sp = float(zs[1]) - float(zs[0])
            r.update(punkte=np_, z_spanne=[float(zs[0]), float(zs[1])], z_ref=0.0, fotos=int(Pr.get("fotos_in_toleranz") or 0), rms_m=Pr.get("rms_msac_m"), b_u=float(Pr.get("b_u") or 0.0))
            if Pr.get("brueche"): r.update(brueche=list(Pr["brueche"]), lagen=list(Pr["lagen"]), a=float(Pr["lagen"][0]), c_z=0.0, stufen=Pr.get("stufen"))
            else: r.update(a=float(Pr["a"]), c_z=float(Pr["c_z"])); r.pop("brueche", None); r.pop("lagen", None)
            cz = float(r["c_z"])
        if np_ < ANZUG_MIN_PUNKTE: r["grund"] = f"nur {np_} Punkte in der Ebene (< {ANZUG_MIN_PUNKTE})"
        elif sp < WL.ANZUG_MIN_SPANNE: r["grund"] = f"Hoehenspanne der Punkte {sp:.1f} m (z {zs[0]:.1f}-{zs[1]:.1f}) < {WL.ANZUG_MIN_SPANNE:.0f} m - nicht extrapoliert"
        elif abs(cz) > WL.ANZUG_MAX: r["grund"] = f"|Anzug| {abs(cz):.4f} m/m > {WL.ANZUG_MAX} (steiler = Fehlmessung)"
        elif wk is None or abs(float(wk) - wg) > GEBAUT_TOL_M: r["grund"] = f"Peilung gegen andere Massliste (w gebaut {wk} statt {wg:+.3f}) - Altstand"
        else: r["ok"] = True
        out[f] = r
    return out


def dw(A, f, z):
    """Verschiebung der Wand f auf Hoehe z (m, + = aussen) gegen die lotrecht gebaute Wand; 0 ohne gueltigen Anzug."""
    r = (A or {}).get("waende", {}).get(f) if A else None
    if not r: return 0.0
    return float(_m(r, float(z), float(z)))


def _m(r, z_profil, z):
    """Verschiebung gegen die senkrecht gebaute Wand: aktives Profil (an z_profil) + Rahmenkippung (an z); Wand ohne gueltiges Profil nur Rahmenkippung."""
    if r.get("ok"): return profil_lage(r, z_profil) + rahmen(r, z) - r["w_gebaut"]
    return rahmen(r, z)


def _rampe(x, voll, null):
    return np.clip((null - x) / max(null - voll, 1e-9), 0.0, 1.0)


def verschiebung(P, A, z_seg=None):
    """P (N,3) -> Verschiebung (N,3) nach der Abbildung im Modulkopf (Wandkopf A['zk']). z_seg: Hoehe, an der Stufenwaende ausgewertet werden (eine Scheibe
    zwischen zwei Bruechen in verziehen(); Punkte genau auf dem Bruch gehoeren so zu IHRER Scheibe), sonst die Hoehe jedes Punktes."""
    P = np.atleast_2d(np.asarray(P, float)); D = np.zeros_like(P)
    if not A: return D
    zk = float(A["zk"]); unter = P[:, 2] <= zk + KOPF_EPS_M; z = np.clip(P[:, 2], 0.0, zk)
    DA = {f: P[:, :2] @ np.asarray(r["n"], float) - r["c"] for f, r in A["waende"].items() if "n" in r}      # d > 0 vor der lotrechten Wand (alle Waende, auch Guard)
    dmax = np.max(np.stack(list(DA.values())), 0) if DA else None
    for f, r in A["waende"].items():
        if not r.get("ok") and not r.get("rahmen_k"): continue
        n = np.asarray(r["n"], float); t = np.array([-n[1], n[0]]); d = DA[f]
        s = np.where(d < 0, _rampe(-d, TIEFE_VOLL_M, TIEFE_NULL_M), _rampe(d, AUSSEN_VOLL_M, AUSSEN_NULL_M)) * _rampe(dmax - d, ECK_VOLL_M, ECK_NULL_M)
        if "u_lo" in r:
            u = P[:, :2] @ t; aus = np.maximum(r["u_lo"] - u, u - r["u_hi"]); s = s * np.where(aus > 0, _rampe(aus, SEITE_VOLL_M, SEITE_NULL_M), 1.0)
        m = _m(r, np.full_like(z, z_seg) if (z_seg is not None and r.get("brueche")) else z, z)
        D[:, 0] += s * m * n[0] * unter; D[:, 1] += s * m * n[1] * unter
    return D


def zurueck(P, A, schritte=4):
    """Absolut gemessene Punkte Q so zurueckrechnen, dass verziehen() sie genau auf Q legt: P + D(P) = Q (Fixpunkt, D aendert sich langsam)."""
    Q = np.atleast_2d(np.asarray(P, float)); X = Q.copy()
    if not A: return X
    for _ in range(schritte): X = Q - verschiebung(X, A)
    return X


def verziehen(koerper, A):
    """Manifold -> Manifold mit jedem Eckpunkt verschoben (manifold3d warp_batch). Ohne aktiven Anzug unveraendert."""
    if not A or not any(r.get("ok") or r.get("rahmen_k") for r in A["waende"].values()): return koerper
    zk = float(A["zk"]); br = sorted({float(b) for r in A["waende"].values() if r.get("ok") for b in (r.get("brueche") or []) if 0.0 < float(b) < zk})
    if not br: return koerper.warp_batch(lambda V: np.asarray(V, float) + verschiebung(V, A))
    # Stufenwand: waagrechte Schnitte an jedem Bruch, jede Scheibe mit der Lage ihres Segments verschoben, dann vereinigt -> Absatz waagrecht (kein Keil ueber Dreiecke)
    from manifold3d import Manifold as _M
    teile = []; rest = koerper; grenzen = [-1e9] + br + [1e9]
    for b in br:
        oben, unten = rest.split_by_plane((0.0, 0.0, 1.0), b); teile.append(unten); rest = oben
    teile.append(rest); out = []
    for k, t in enumerate(teile):
        if t.is_empty(): continue
        zm = 0.5 * (max(grenzen[k], 0.0) + min(grenzen[k + 1], zk))
        out.append(t.warp_batch(lambda V, zm=zm: np.asarray(V, float) + verschiebung(V, A, z_seg=zm)))
    return _M.batch_boolean(out, __import__("manifold3d").OpType.Add) if len(out) > 1 else out[0]


def lot_drehung(lot):
    """3x3-Drehung Kamerarahmen -> Lotrahmen (Druck lotrecht): bildet die gekippte Rahmenachse (t_x, t_y, 1) auf (0, 0, 1) ab (Rodrigues). None/ohne t -> Einheit."""
    if not lot or not lot.get("t"): return np.eye(3)
    a = np.array([lot["t"][0], lot["t"][1], 1.0]); a /= np.linalg.norm(a); b = np.array([0.0, 0.0, 1.0])
    v = np.cross(a, b); s_ = np.linalg.norm(v); c_ = float(a @ b)
    if s_ < 1e-12: return np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K * ((1 - c_) / s_ ** 2)


def laden(od, log=None):
    """Objektordner -> A = dict(zk, waende{fassade: ...}, zeilen[]) oder None (aus/ohne Massliste/ohne Peilung). Druckt je Seite eine laute Zeile."""
    pr = log or (lambda s: print(s, flush=True))
    if os.environ.get("RCPARK_WAND_ANZUG") == "aus": pr("WAND-ANZUG: aus (RCPARK_WAND_ANZUG=aus) - alle Waende senkrecht"); return None
    sys.path.insert(0, HIER)
    import turm_vektor as TV
    T = TV.aktiv(od)
    if T is None: return None
    p = os.path.join(od, "audit", "wandebenen.json")
    if not os.path.exists(p): pr("WAND-ANZUG: audit/wandebenen.json fehlt - alle Waende senkrecht (Stufe bauplan_wandebenen nicht gelaufen)"); return None
    try: WE = json.load(open(p))
    except Exception as e: pr(f"WAND-ANZUG: wandebenen.json nicht lesbar ({type(e).__name__}) - alle Waende senkrecht"); return None
    KA = kanten_laden(od); LOT = lot_laden(od)
    A = dict(zk=float(T["wandkopf"]["z"]), waende=anzug_je_wand(WE, T, KA, LOT), quelle=p, zeilen=[], kanten_quelle=os.path.join(od, "audit", "linien_auto.json") if KA else None, lot=LOT)
    pr(f"WAND-RAHMEN: Rahmenkippung {'t ' + str([round(x * 100, 2) for x in LOT['t']]) + ' cm/m aus ' + LOT['quelle'] + ' - Profile im Lotrahmen gewaehlt, gebaut im Kamerarahmen' if LOT else 'keine (audit/lot_wandneigung.json fehlt/ohne Urteil oder RCPARK_RAHMEN_KIPPUNG=aus) - Profile im Kamerarahmen'}")
    if not KA: pr("WAND-PROFIL: audit/linien_auto.json fehlt/leer - keine Fotokanten, darum keine Stufe baubar (nur senkrecht/gerade)")
    nur_ = [s for s in os.environ.get("RCPARK_WAND_ANZUG_SEITEN", "").split(",") if s]    # Vergleichsvariante: nur diese Seiten neigen (gepaarte Finder-Probe je Seite)
    for f_, r in A["waende"].items():
        if nur_ and f_ not in nur_ and r.get("ok"): r.update(ok=False, grund=f"RCPARK_WAND_ANZUG_SEITEN={','.join(nur_)} (Vergleichsvariante)")
    if os.environ.get("RCPARK_WAND_ANZUG") == "neigung":                  # Vergleichsvariante: nur die Neigung, Lage der Massliste bleibt auf Hoehe z_ref (Punktmitte)
        for r in A["waende"].values():
            if r.get("ok"): r["a"] = r["w_gebaut"]
        pr("WAND-ANZUG: Variante 'neigung' (RCPARK_WAND_ANZUG=neigung) - Lage der Massliste bei z_ref, nur Anzug")
    for f, r in A["waende"].items():
        if r.get("ok") and r.get("brueche"):
            z = (f"WAND-ANZUG {f}: aktiv, Profil {r['modell']}: " + ", ".join(f"Bruch z {s_['z']:.2f} {s_['art']} {s_['tiefe_m']:+.3f} m" for s_ in r.get("stufen") or [])
                 + f"; Lagen {[round(x, 3) for x in r['lagen']]} gegen gebaut {r['w_gebaut']:+.3f} ({r['punkte']} Punkte, z {r['z_spanne'][0]:.1f}-{r['z_spanne'][1]:.1f}); Segmente senkrecht")
        elif r.get("ok"):
            z = f"WAND-ANZUG {f}: aktiv, Profil {r.get('modell')} (Lotrahmen), Anzug {r['c_z'] * 1000:+.1f} mm/m, Lage z0 {dw(A, f, 0.0):+.3f} / Wandkopf {dw(A, f, A['zk']):+.3f} m gegen senkrecht ({r['punkte']} Punkte, z {r['z_spanne'][0]:.1f}-{r['z_spanne'][1]:.1f}, rms {r.get('rms_m')}); Drehung b_u {r['b_u']:+.4f} nicht angewandt"
        else:
            z = f"WAND-ANZUG {f}: SENKRECHT (lotrecht) - {r.get('grund')}"
        if r.get("rahmen_k"): z += f"; Rahmenkippung {r['rahmen_k'] * 1000:+.2f} mm/m (Kamerarahmen, kein Anzug)"
        A["zeilen"].append(z); pr(z)
    return A


if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    laden(os.path.abspath(sys.argv[1])); sys.exit(0)
