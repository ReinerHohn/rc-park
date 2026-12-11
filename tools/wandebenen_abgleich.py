#!/usr/bin/env python3
"""wandebenen_abgleich.py - Wandebene je Seite und Hoehe: EIGENE Foto-Peilung der Wandecken gegen die Wandebene der Kette (11.12.2026, Plan P-B).

Warum: V3 setzt jedes Bauteil auf eine aus Fotos gepeilte Wandebene je Seite. Liegt die Wandebene der Kette zu weit innen/aussen (oder die Wand
ist im Obergeschoss anders als unten), schweben/versinken Uhr, Galerie, Fenster darauf. Die Kette misst die Ebene per Kanten-Tiefen-Sweep
(tools/wandlage_fotokanten.py, daten/ebenen/ebenen.json). Dieses Werkzeug ist die UNABHAENGIGE Gegenprobe: Peilung der senkrechten Wandecken
(Bildpunkte auf der Eckkante in je >= 3 Fotos verschiedener Standpunkte, SfM-Kameras der Kette) in mehreren Hoehen, Strahlen in der Grundrissebene
(gleiche Mathematik wie tools/foto_mass.py --tri2d, Pickhoehe wird mitgefuehrt) -> Eckposition als Gerade X(z) = X0 + S*(z - z_ref) (Lean) ->
Lage der angrenzenden Wand je Hoehe -> Abstand zur gebauten Wand (turm_massliste.json) und zum gemessenen Anzug der Kette (wandlage_fotokanten.json).
Verwandt: tools/wandlage_fotokanten.py (Kette misst w), tools/foto_mass.py (--tri2d, gleiche Strahlmathematik), tools/turm_vektor.py. Vorlaeufer: keiner.
Quelle der Gestalt = Fotokanten; Wolke/LoD2/DOM1 kommen hier nicht vor. V3-Zahlen kommen nie in dieses Werkzeug.

Eingaben:  picks.json {"beobachtungen":[{"ecke":0..3,"foto":"x.jpg","z":10,"px":[x,y]}]} (Index = Eintrag in turm_massliste.ecken, Ecke k liegt zwischen
           umlauf[k] und umlauf[k+1]), kameras.json {foto: {Rn,C,f,cx,cy,params[..,k1]}} (daten/ebenen/*/kam_*.json), turm_massliste.json, wandlage_fotokanten.json.
Ausgabe:   audit-JSON (je Seite + Hoehe: eigene Peilung w_eigen +- Jackknife, Fotozahl, Restfehler; Kette gebaut / Anzug; Abstaende in m; Urteil).
Aufruf:    tools/py tools/wandebenen_abgleich.py --picks P --kameras K --massliste M --wandlage W --aus OUT.json [--seiten f00=Nord,...]
Grenze:    Eckpeilung sieht die AEUSSERSTE Eckkante (Eckquader/Gesims stehen vor der Wandflaeche): ein konstanter Auswaertsversatz ist moeglich,
           belastbar ist v. a. die HOEHENABHAENGIGKEIT (Lean) und der Seitenvergleich; Urteil nutzt deshalb beide Abstaende getrennt (absolut, ohne Mittelwert)."""
import sys, os, json, math, argparse
import numpy as np

Z_REF = 22.0
HOEHEN = (10, 20, 30, 35)
try:
    from wandlage_fotokanten import ANZUG_MAX         # |dw/dz| <= tan(2 Grad), keine zweite Schwelle
except Exception:
    ANZUG_MAX = 0.035
TOL_M = 0.15                 # wie wandlage_fotokanten.tol (Versatz-Schwelle, kein neuer Wert)
DROP_M = 0.20                # Strahl-Ausreisser: Restabstand > 0,2 m (Pixelpick auf falscher Kante, Gesims/Regenrohr statt Ecke)
MIN_FOTOS = 3                # Formfamilie/Peilung >= 3 Fotos (CLAUDE.md)
SEITEN_STANDARD = {"f00": "Nord", "f01": "Sued", "f02": "Ost", "f03": "West"}   # Kettenrahmen: +x = Nord (objekt.json seiten_konvention / fenster_auto.json)


def ray_aus_pixel(kam, x, y):
    """Pixel -> (Kamerazentrum xy, Einheitsrichtung xy in der Grundrissebene); k1 wird wie in foto_mass.strahl_ebene entfernt."""
    R = np.array(kam["Rn"], float); k1 = float(kam["params"][3]) if len(kam.get("params", [])) > 3 else 0.0
    xn, yn = (x - kam["cx"]) / kam["f"], (y - kam["cy"]) / kam["f"]; xu, yu = xn, yn
    for _ in range(10):
        r2 = xu * xu + yu * yu; xu, yu = xn / (1 + k1 * r2), yn / (1 + k1 * r2)
    d = R.T @ np.array([xu, yu, 1.0]); dh = d[:2] / np.linalg.norm(d[:2])
    return np.array(kam["C"], float)[:2], dh


def lean_fit(obs, z_ref=Z_REF, drop=DROP_M, min_fotos=MIN_FOTOS):
    """obs = [(foto, z, c_xy, dh_xy)]. Robuste LS-Geraden X(z) = X0 + S*(z-z_ref) durch alle Strahlen; Ausreisser (Restabstand > drop) werden
    einzeln entfernt, solange >= min_fotos verschiedene Fotos bleiben. Hat nur eine Hoehe Beobachtungen, ist S = 0 (reine Lage).
    Rueckgabe dict(X0, S, n_obs, fotos, res_max, verworfen) oder None (zu wenig Fotos)."""
    keep = list(range(len(obs)))
    def loesen(idx):
        zs = {round(obs[i][1], 3) for i in idx}; lean = len(zs) >= 2
        A = np.zeros((4, 4) if lean else (2, 2)); b = np.zeros(A.shape[0])
        for i in idx:
            _, z, c, dh = obs[i]; Pm = np.eye(2) - np.outer(dh, dh); dz = z - z_ref
            J = np.hstack([Pm, Pm * dz]) if lean else Pm
            A += J.T @ J; b += J.T @ (Pm @ c)
        th = np.linalg.lstsq(A, b, rcond=None)[0]; X0 = th[:2]; S = th[2:] if lean else np.zeros(2)
        if lean and np.any(np.abs(S) > ANZUG_MAX):           # schlecht bestimmter Lean (kurze Basis): auf die physikalische Grenze klemmen, Lage neu loesen
            S = np.clip(S, -ANZUG_MAX, ANZUG_MAX); A2 = np.zeros((2, 2)); b2 = np.zeros(2)
            for i in idx:
                _, z, c, dh = obs[i]; Pm = np.eye(2) - np.outer(dh, dh); A2 += Pm; b2 += Pm @ (c - S * (z - z_ref))
            X0 = np.linalg.solve(A2, b2)
        res = []
        for i in idx:
            _, z, c, dh = obs[i]; Pm = np.eye(2) - np.outer(dh, dh); res.append(float(np.linalg.norm(Pm @ (X0 + S * (z - z_ref) - c))))
        return X0, S, res
    if len({obs[i][0] for i in keep}) < min_fotos: return None
    while True:
        X0, S, res = loesen(keep); m = int(np.argmax(res))
        if res[m] <= drop: break
        weg = keep[:m] + keep[m + 1:]
        if len({obs[i][0] for i in weg}) < min_fotos: break
        keep = weg
    return dict(X0=X0.tolist(), S=S.tolist(), n_obs=len(keep), fotos=sorted({obs[i][0] for i in keep}), z_min=min(obs[i][1] for i in keep), z_max=max(obs[i][1] for i in keep), res_max=round(max(res), 3),
                verworfen=[(obs[i][0], obs[i][1]) for i in range(len(obs)) if i not in keep])


def eck_xy(fit, z, z_ref=Z_REF):
    return np.array(fit["X0"]) + np.array(fit["S"]) * (z - z_ref)


def w_eigen(fit_a, fit_b, wand, z):
    """Lage der Wand (Offset entlang n gegenueber o, wie wandlage_fotokanten 'w') aus ihren zwei Ecken in Hoehe z -> (w_mittel, w_a, w_b)."""
    n = np.array(wand["n"], float); o = np.array(wand["o"], float)
    wa = float(n @ (eck_xy(fit_a, z) - o)); wb = float(n @ (eck_xy(fit_b, z) - o)); return 0.5 * (wa + wb), wa, wb


def jackknife_w(obs_a, obs_b, wand, z, fit_args=None):
    """Streuung von w(z) beim Weglassen je eines Fotos (Standpunkt) - ehrliche Unsicherheit statt Strahlrest (der bei 3 Strahlen immer klein ist)."""
    fotos = sorted({o[0] for o in obs_a + obs_b}); vals = []
    for f in fotos:
        a = lean_fit([o for o in obs_a if o[0] != f]); b = lean_fit([o for o in obs_b if o[0] != f])
        if a and b: vals.append(w_eigen(a, b, wand, z)[0])
    if len(vals) < 2: return None
    v = np.array(vals); return float(math.sqrt((len(v) - 1) / len(v) * np.sum((v - v.mean()) ** 2)))


def w_anzug(wl_wand, z):
    a = (wl_wand or {}).get("anzug") or {}
    if "a" not in a: return None
    return float(a["a"] + a["c_z"] * (z - a["z_ref"]))


def w_baender(wl_wand, z, fenster=2.5):
    m = [w for zz, w in ((wl_wand or {}).get("anzug") or {}).get("modi", []) if abs(zz - z) <= fenster]
    return (float(np.median(m)), len(m)) if m else (None, 0)


def urteil(d_gebaut, d_anzug, unsich):
    """gruen: beide Abstaende <= TOL_M; rot: beide > TOL_M + Unsicherheit mit gleichem Vorzeichen; sonst gelb (uneinig / unsicher)."""
    if d_gebaut is None: return "unbekannt"
    u = unsich or 0.0; ds = [d for d in (d_gebaut, d_anzug) if d is not None]
    if all(abs(d) <= TOL_M for d in ds): return "gruen"
    if all(abs(d) > TOL_M + u for d in ds) and len({d > 0 for d in ds}) == 1: return "rot"
    return "gelb"


def abgleich(picks, kameras, massliste, wandlage, hoehen=HOEHEN, seiten=None):
    seiten = seiten or SEITEN_STANDARD
    W = {w["fassade"]: w for w in massliste["waende"]}; WL = {w["fassade"]: w for w in wandlage.get("waende", [])}
    umlauf = massliste["umlauf"]; n = len(umlauf)
    obs = {k: [] for k in range(n)}; fehlend = []
    for b in picks["beobachtungen"]:
        kam = kameras.get(b["foto"])
        if kam is None: fehlend.append(b["foto"]); continue
        c, dh = ray_aus_pixel(kam, b["px"][0], b["px"][1]); obs[int(b["ecke"])].append((b["foto"], float(b["z"]), c, dh))
    fits = {k: lean_fit(v) for k, v in obs.items()}
    out = dict(werkzeug="tools/wandebenen_abgleich.py", z_ref=Z_REF, tol_m=TOL_M, drop_m=DROP_M, kameras_ohne_eintrag=sorted(set(fehlend)), ecken={}, seiten={})
    for k in range(n):
        f = fits[k]
        out["ecken"][str(k)] = None if f is None else dict(zwischen=[umlauf[k], umlauf[(k + 1) % n]], kette_xy=massliste["ecken"][k], z_beobachtet=[f["z_min"], f["z_max"]], X0=[round(x, 3) for x in f["X0"]],
            lean_m_pro_m=[round(x, 4) for x in f["S"]], fotos=len(f["fotos"]), beobachtungen=f["n_obs"], res_max_m=f["res_max"], verworfen=len(f["verworfen"]))
    for fid in umlauf:
        wand = W[fid]; ks = [k for k in range(n) if fid in (umlauf[k], umlauf[(k + 1) % n])]
        if len(ks) != 2 or any(fits[k] is None for k in ks):
            out["seiten"][fid] = dict(seite=seiten.get(fid), fehlt="Ecken ohne >= %d Fotos" % MIN_FOTOS, hoehen={}); continue
        ea, eb = (obs[ks[0]], obs[ks[1]]); fa, fb = fits[ks[0]], fits[ks[1]]; hh = {}
        for z in hoehen:
            wm, wa, wb = w_eigen(fa, fb, wand, z); jk = jackknife_w(ea, eb, wand, z); wa_k = w_anzug(WL.get(fid), z); wb_k, nb = w_baender(WL.get(fid), z)
            gebaut = float(wand["w"])
            beob = all(f["z_min"] - 1.0 <= z <= f["z_max"] + 1.0 for f in (fa, fb))   # ausserhalb der gepeilten Hoehen nur Verlaengerung der Geraden - kein Urteil
            dg = wm - gebaut; da = None if wa_k is None else wm - wa_k
            hh[str(z)] = dict(w_eigen=round(wm, 3), w_eigen_ecken=[round(wa, 3), round(wb, 3)], unsicherheit_jackknife=None if jk is None else round(jk, 3),
                fotos=len(set(fa["fotos"]) | set(fb["fotos"])), res_max_m=max(fa["res_max"], fb["res_max"]), kette_gebaut=round(gebaut, 3),
                kette_anzug=None if wa_k is None else round(wa_k, 3), kette_baender_median=None if wb_k is None else round(wb_k, 3), kette_baender_n=nb,
                abstand_eigen_minus_gebaut=round(dg, 3), abstand_eigen_minus_anzug=None if da is None else round(da, 3),
                abstand_anzug_minus_gebaut=None if wa_k is None else round(wa_k - gebaut, 3), beobachtet=beob, urteil=urteil(dg, da, jk) if beob else "extrapoliert")
        z0, z1 = hoehen[0], hoehen[-1]
        lean_eigen = (hh[str(z1)]["w_eigen"] - hh[str(z0)]["w_eigen"]) / (z1 - z0)
        out["seiten"][fid] = dict(seite=seiten.get(fid), normale=wand["n"], hoehen=hh, lean_eigen_m_pro_m=round(lean_eigen, 4),
            lean_anzug_m_pro_m=((WL.get(fid) or {}).get("anzug") or {}).get("c_z"))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--picks", required=True); ap.add_argument("--kameras", required=True); ap.add_argument("--massliste", required=True)
    ap.add_argument("--wandlage", required=True); ap.add_argument("--aus", required=True); ap.add_argument("--seiten", default="")
    a = ap.parse_args(); L = lambda p: json.load(open(p))
    seiten = dict(SEITEN_STANDARD); seiten.update(dict(s.split("=") for s in a.seiten.split(",") if "=" in s))
    kam = L(a.kameras)
    out = abgleich(L(a.picks), kam, L(a.massliste), L(a.wandlage), seiten=seiten)
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(out, open(a.aus, "w"), indent=1, ensure_ascii=False)
    for fid, s in out["seiten"].items():
        print(fid, s.get("seite"), s.get("fehlt") or "")
        for z, h in s.get("hoehen", {}).items():
            print(f"  z{z:>3}: eigen {h['w_eigen']:+.3f} +-{h['unsicherheit_jackknife']} | gebaut {h['kette_gebaut']:+.3f} | Anzug {h['kette_anzug']} | d_geb {h['abstand_eigen_minus_gebaut']:+.3f} | {h['urteil']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
