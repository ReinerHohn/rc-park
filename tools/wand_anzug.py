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


def anzug_je_wand(WE, T):
    """WE = Inhalt audit/wandebenen.json, T = turm_massliste (gueltig). -> {fassade: dict(ok, grund, n, c, w_gebaut, a, c_z, z_ref, u_lo, u_hi, ...)}.
    dw(z) = (a + c_z (z - z_ref)) - w_gebaut nur bei ok."""
    WL = _wl(); out = {}
    ecken = np.asarray(T.get("ecken") or [], float)
    for w in T.get("waende") or []:
        f = w.get("fassade"); r = dict(fassade=f, ok=False, grund=None)
        try:
            n = np.asarray(w["n"], float)[:2]; ln = float(np.linalg.norm(n)); n = n / ln; c = float(w["c"]) / ln; wg = float(w["w"])
        except Exception:
            r["grund"] = "Wand ohne n/c/w in der Massliste"; out[f] = r; continue
        t = np.array([-n[1], n[0]]); r.update(n=n.tolist(), c=c, w_gebaut=wg)
        if len(ecken):
            auf = ecken[np.abs(ecken @ n - c) < 0.01]
            if len(auf) >= 2: r.update(u_lo=float((auf @ t).min()), u_hi=float((auf @ t).max()))
        S = ((WE or {}).get("seiten") or {}).get(f) or {}; E = S.get("ebene")
        if not E: r["grund"] = "keine gepeilte Ebene (" + str(S.get("fehlt") or "Seite nicht gemessen") + ")"; out[f] = r; continue
        zs = E.get("z_spanne") or [0, 0]; sp = float(zs[1]) - float(zs[0]); np_ = int(E.get("punkte_in_ebene") or 0); cz = float(E["c_z"])
        r.update(fotos=int(E.get("fotos_in_ebene") or 0), a=float(E["a"]), c_z=cz, z_ref=float(E["z_ref"]), b_u=float(E.get("b_u") or 0.0), punkte=np_, z_spanne=[float(zs[0]), float(zs[1])], rms_m=E.get("rms_m"))
        wk = S.get("kette_w_gebaut")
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
    if not r or not r.get("ok"): return 0.0
    return float(r["a"] + r["c_z"] * (float(z) - r["z_ref"]) - r["w_gebaut"])


def _rampe(x, voll, null):
    return np.clip((null - x) / max(null - voll, 1e-9), 0.0, 1.0)


def verschiebung(P, A):
    """P (N,3) -> Verschiebung (N,3) nach der Abbildung im Modulkopf (Wandkopf A['zk'])."""
    P = np.atleast_2d(np.asarray(P, float)); D = np.zeros_like(P)
    if not A: return D
    zk = float(A["zk"]); unter = P[:, 2] <= zk + KOPF_EPS_M; z = np.clip(P[:, 2], 0.0, zk)
    DA = {f: P[:, :2] @ np.asarray(r["n"], float) - r["c"] for f, r in A["waende"].items() if "n" in r}      # d > 0 vor der lotrechten Wand (alle Waende, auch Guard)
    dmax = np.max(np.stack(list(DA.values())), 0) if DA else None
    for f, r in A["waende"].items():
        if not r.get("ok"): continue
        n = np.asarray(r["n"], float); t = np.array([-n[1], n[0]]); d = DA[f]
        s = np.where(d < 0, _rampe(-d, TIEFE_VOLL_M, TIEFE_NULL_M), _rampe(d, AUSSEN_VOLL_M, AUSSEN_NULL_M)) * _rampe(dmax - d, ECK_VOLL_M, ECK_NULL_M)
        if "u_lo" in r:
            u = P[:, :2] @ t; aus = np.maximum(r["u_lo"] - u, u - r["u_hi"]); s = s * np.where(aus > 0, _rampe(aus, SEITE_VOLL_M, SEITE_NULL_M), 1.0)
        m = r["a"] + r["c_z"] * (z - r["z_ref"]) - r["w_gebaut"]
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
    if not A or not any(r.get("ok") for r in A["waende"].values()): return koerper
    return koerper.warp_batch(lambda V: np.asarray(V, float) + verschiebung(V, A))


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
    A = dict(zk=float(T["wandkopf"]["z"]), waende=anzug_je_wand(WE, T), quelle=p, zeilen=[])
    nur_ = [s for s in os.environ.get("RCPARK_WAND_ANZUG_SEITEN", "").split(",") if s]    # Vergleichsvariante: nur diese Seiten neigen (gepaarte Finder-Probe je Seite)
    for f_, r in A["waende"].items():
        if nur_ and f_ not in nur_ and r.get("ok"): r.update(ok=False, grund=f"RCPARK_WAND_ANZUG_SEITEN={','.join(nur_)} (Vergleichsvariante)")
    if os.environ.get("RCPARK_WAND_ANZUG") == "neigung":                  # Vergleichsvariante: nur die Neigung, Lage der Massliste bleibt auf Hoehe z_ref (Punktmitte)
        for r in A["waende"].values():
            if r.get("ok"): r["a"] = r["w_gebaut"]
        pr("WAND-ANZUG: Variante 'neigung' (RCPARK_WAND_ANZUG=neigung) - Lage der Massliste bei z_ref, nur Anzug")
    for f, r in A["waende"].items():
        if r.get("ok"):
            z = f"WAND-ANZUG {f}: aktiv, Anzug {r['c_z'] * 1000:+.1f} mm/m, Lage z0 {dw(A, f, 0.0):+.3f} / Wandkopf {dw(A, f, A['zk']):+.3f} m gegen senkrecht ({r['punkte']} Punkte, z {r['z_spanne'][0]:.1f}-{r['z_spanne'][1]:.1f}, rms {r.get('rms_m')}); Drehung b_u {r['b_u']:+.4f} nicht angewandt"
        else:
            z = f"WAND-ANZUG {f}: SENKRECHT wie bisher - {r.get('grund')}"
        A["zeilen"].append(z); pr(z)
    return A


if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    laden(os.path.abspath(sys.argv[1])); sys.exit(0)
