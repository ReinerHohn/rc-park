"""Wandebene Nordwand (G1): Auswertung nach regel_nord.md. Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/versuche/wandebene_nord_1213/auswerten.py <messordner> <ausordner>
Liest messung_wand/echt/dach.jsonl (messen.py), schreibt ergebnis.json + aufriss_grundriss.jpg. Schritt 4 (Traufecken) erst NACH regel_nord.md-Commit."""
import sys, os, json, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, H)
import messen as M

FEHLER_M, MIN_FOTOS, MIN_SPREIZ, MIN_PUNKTE = 0.12, 4, 30.0, 6


def lies(d, n):
    p = os.path.join(d, f"messung_{n}.jsonl"); return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def zaehlung(R):
    ok, verw = [], []
    for r in R:
        g = r.get("gueltig") and (r.get("n_fotos") or 0) >= MIN_FOTOS and (r.get("spreizung_grad") or 0) >= MIN_SPREIZ and (r.get("fehler_m_median") is not None and r["fehler_m_median"] <= FEHLER_M)
        (ok if g else verw).append(r)
    uniq = []                                                  # benachbarte Fenster liefern denselben Punkt: < 0,1 m Abstand zaehlt einmal
    for r in ok:
        if all(np.linalg.norm(np.array(r["punkt"]) - np.array(q["punkt"])) > 0.1 for q in uniq): uniq.append(r)
        else: verw.append(dict(r, gueltig=False, grund="Duplikat eines anderen Fensters (< 0,1 m)"))
    return uniq, verw


def modell_y(m, x, z):
    o = np.array([[x, 30.0, z]]); d = np.array([[0, -1.0, 0]]); loc, _, tri = m.ray.intersects_location(o, d, multiple_hits=True)
    h = [(l[1], m.face_normals[t][1]) for l, t in zip(loc, tri) if m.face_normals[t][1] > 0.5 and l[1] < 22.5]
    return max(h)[0] if h else None


def ransac(P, tol=0.08, n=2000, seed=1213):
    """y = a + b*x + c*z; Inlier |res| <= tol; -> (a,b,c,inlier-Maske)."""
    rng = np.random.default_rng(seed); A = np.c_[np.ones(len(P)), P[:, 0], P[:, 2]]; best = None
    for _ in range(n):
        i = rng.choice(len(P), 3, replace=False)
        try: k = np.linalg.solve(A[i], P[i, 1])
        except np.linalg.LinAlgError: continue
        if abs(k[1]) > 0.1 or abs(k[2]) > 0.1: continue       # Wand ist lotrecht/Nordflaeche: Neigung < ~6 Grad
        ins = np.abs(A @ k - P[:, 1]) <= tol
        if best is None or ins.sum() > best[1].sum(): best = (k, ins)
    if best is None: return None
    k, ins = best; k = np.linalg.lstsq(A[ins], P[ins, 1], rcond=None)[0]; return k, np.abs(A @ k - P[:, 1]) <= tol


def urteil(ebene, trauf, m):
    """ebene aus fit_wand; trauf: Liste (name, xyz). -> dict mit U1/U2/U3 nach regel_nord.md."""
    P, k, ins, dm = ebene["P"], ebene["k"], ebene["ins"], ebene["d_modell"]
    n = int(ins.sum()); res = P[ins, 1] - (k[0] + k[1] * P[ins, 0] + k[2] * P[ins, 2]); s_fit = 1.4826 * float(np.median(np.abs(res - np.median(res))))
    d = np.array(dm)[ins]; dmed = float(np.median(d)); s_d = 1.4826 * float(np.median(np.abs(d - dmed))); s = max(s_fit, s_d)
    gr = max(0.05, 2 * s); out = dict(n_punkte=n, streuung_fit_m=round(s_fit, 3), streuung_vs_modell_m=round(s_d, 3), streuung_m=round(s, 3), abstand_modellwand_m=round(dmed, 3), grenze_m=round(gr, 3))
    if n < MIN_PUNKTE: out["urteil"] = "U3"; out["grund"] = f"nur {n} Wandpunkte (< {MIN_PUNKTE})"; return out
    if abs(dmed) > gr: out["urteil"] = "U1"; out["grund"] = f"|d| {abs(dmed):.3f} > {gr:.3f}"; return out
    ab = {nm: round(float(p[1] - (k[0] + k[1] * p[0] + k[2] * p[2])), 3) for nm, p in trauf}; out["trauf_abstand_zur_ebene_m"] = ab
    pos = [a for a in ab.values() if a > 0.05]; neg = [a for a in ab.values() if a < -0.05]
    if max(len(pos), len(neg)) >= 3: out["urteil"] = "U2"; out["grund"] = f"Ebene = Modellwand (|d| {abs(dmed):.3f} <= {gr:.3f}), {max(len(pos), len(neg))} Traufecken gleichen Vorzeichens > 0,05 m"
    else: out["urteil"] = "U3"; out["grund"] = f"Ebene = Modellwand, aber nur {max(len(pos), len(neg))} (< 3) Traufecken gleichen Vorzeichens > 0,05 m (Wetterdach/First fehlen)"
    return out


def fit_wand(R, m):
    P = np.array([r["punkt"] for r in R]); dm = []
    for p in P:
        y = modell_y(m, p[0], p[2]); dm.append(None if y is None else float(p[1] - y))
    keep = [i for i, v in enumerate(dm) if v is not None]; P = P[keep]; dm = [dm[i] for i in keep]
    if len(P) < 3: return None
    f = ransac(P)
    if f is None: return None
    return dict(P=P, k=f[0], ins=f[1], d_modell=dm, ids=[R[i]["id"] for i in keep])


def main():
    md, aus = sys.argv[1], sys.argv[2]; os.makedirs(aus, exist_ok=True); m = M.modell()
    W, D, E = lies(md, "wand"), lies(md, "dach2"), lies(md, "echt")
    ok, verw = zaehlung(W); res = dict(n_kandidaten=len(W), n_gueltig=len(ok), n_verworfen=len(verw), verworfen=[dict(id=r["id"], grund=(r.get("grund") or "")[:80], n=r.get("n_fotos"), spr=r.get("spreizung_grad"), m=r.get("fehler_m_median")) for r in verw])
    res["fotos_je_punkt"] = {r["id"]: r["n_fotos"] for r in ok}; res["fehler_m"] = {r["id"]: r["fehler_m_median"] for r in ok}
    fw = fit_wand(ok, m) if ok else None
    if not fw: res["urteil_wand"] = dict(urteil="U3", grund="kein Fit moeglich (< 3 Punkte)")
    else:
        # Traufecken NUR als Vergleich: Peilung gueltig (echt_L, echt_R) bzw. ungueltig gemeldet; Codex-Marken
        trauf = [(r["id"] + "_peilung", r["punkt"]) for r in E if r.get("gueltig") and r.get("punkt")]
        trauf_codex = [("codex_B", [1.6206, 21.3688, 14.1451]), ("codex_L", [-0.096, 21.369, 11.99]), ("codex_R", [3.442, 21.574, 11.776])]
        u = urteil(fw, trauf + trauf_codex, m); res["urteil_wand"] = u
        res["ebene"] = dict(a=float(fw["k"][0]), b_x=float(fw["k"][1]), c_z=float(fw["k"][2]), inlier=[i for i, f in zip(fw["ids"], fw["ins"]) if f], ausreisser=[i for i, f in zip(fw["ids"], fw["ins"]) if not f])
        res["trauf_peilung"] = {r["id"]: dict(gueltig=r.get("gueltig"), punkt=r.get("punkt"), grund=r.get("grund")) for r in E}
        res["trauf_ohne_codex"] = urteil(fw, trauf, m)
    if fw is not None:
        k = fw["k"]; ins = fw["ins"]; Pi = fw["P"][ins]
        yp = lambda x, z: float(k[0] + k[1] * x + k[2] * z)
        zus = dict(wandpunkte_x=[round(float(Pi[:, 0].min()), 2), round(float(Pi[:, 0].max()), 2)], wandpunkte_z=[round(float(Pi[:, 2].min()), 2), round(float(Pi[:, 2].max()), 2)],
                   y_median_lotrecht=round(float(np.median(Pi[:, 1])), 3), ebene_y_bei_3_0_14=round(yp(3.0, 14.0), 3), ebene_y_bei_3_3_12=round(yp(3.3, 12.0), 3),
                   modell_y_bei_3_0_14=modell_y(m, 3.0, 14.0), modell_y_bei_3_3_12=modell_y(m, 3.3, 12.0), neigung_x_grad=round(float(np.degrees(np.arctan(k[1]))), 2),
                   d_je_punkt={i: [round(float(q[0]), 2), round(float(q[2]), 2), round(v, 3), bool(f)] for i, v, q, f in zip(fw["ids"], fw["d_modell"], fw["P"], fw["ins"])}, hinweis_ebene="Stufenebene y(x) = 21,403 + 0,04*(x-3,3) (ANNAHME: Neigung 0,04 aus Modell-Nordwandnormale; Strahl am Modell bei x -0,1 bestaetigt y 21,265)")
        roh = {"L_peilung": [r for r in E if r["id"] == "echt_L"][0].get("punkt"), "R_peilung": [r for r in E if r["id"] == "echt_R"][0].get("punkt"), "L_codex": [-0.096, 21.369, 11.99], "R_codex": [3.442, 21.574, 11.776]}
        zus["projektion_ohne_mit"] = {n: dict(ohne_m=round(float(p[1] - (21.403 + 0.04 * (p[0] - 3.3))), 3), mit_m=0.0, zur_fotoebene_m=round(float(p[1] - yp(p[0], p[2])), 3)) for n, p in roh.items() if p}
        res["zusatz"] = zus
    okd, vd = zaehlung(D); res["T2_dachpunkte"] = dict(n=len(D), n_gueltig=len(okd), verworfen=[(r["id"], (r.get("grund") or "")[:60]) for r in vd])
    if len(okd) >= 3:
        fd = fit_wand(okd, m); res["T2_dach_fit"] = None if fd is None else urteil(fd, [(r["id"] + "_peilung", r["punkt"]) for r in E if r.get("gueltig")] + [("codex_B", [1.6206, 21.3688, 14.1451]), ("codex_L", [-0.096, 21.369, 11.99]), ("codex_R", [3.442, 21.574, 11.776])], m)
    json.dump(res, open(os.path.join(aus, "ergebnis.json"), "w"), indent=1, ensure_ascii=False); print(json.dumps({k: v for k, v in res.items() if k not in ("ebene",)}, ensure_ascii=False)[:3000])
    if fw is not None: bild(fw, E, aus, res)


def bild(fw, E, aus, res):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    P, ins, k = fw["P"], fw["ins"], fw["k"]; fig, ax = plt.subplots(1, 2, figsize=(14, 6.5))
    zz = np.linspace(8.5, 16.5, 5); xx = np.linspace(-0.5, 5.5, 5)
    a = ax[0]; a.set_title("AUFRISS Nordwand (x, z) - Farbe = Abstand Foto-Punkt minus Modellwand [m]", fontsize=11)
    sc = a.scatter(P[:, 0], P[:, 2], c=fw["d_modell"], cmap="coolwarm", vmin=-0.15, vmax=0.15, s=90, edgecolors=["k" if i else "r" for i in ins]); plt.colorbar(sc, ax=a)
    for p, i in zip(P, fw["ids"]): a.annotate(i[4:], p[[0, 2]], fontsize=7, xytext=(3, 3), textcoords="offset points")
    for r in E:
        if r.get("punkt"): a.plot(r["punkt"][0], r["punkt"][2], "g^", ms=11); a.annotate(r["id"][5:], (r["punkt"][0], r["punkt"][2]), color="g", fontsize=9)
    a.set_xlabel("x [m]"); a.set_ylabel("z [m]"); a.set_aspect("equal"); a.grid(alpha=.3)
    b = ax[1]; b.set_title("GRUNDRISS (x, y): Fotopunkte, gefittete Ebene, Modellwand ~ y 21,3-21,4", fontsize=11)
    b.scatter(P[ins, 0], P[ins, 1], c="k", s=50, label="Wandpunkte (Inlier)"); b.scatter(P[~ins, 0], P[~ins, 1], c="r", s=50, label="Ausreisser")
    xs = np.array([-0.5, 5.5]); zm = float(np.median(P[:, 2])); b.plot(xs, k[0] + k[1] * xs + k[2] * zm, "b-", label="gefittete Ebene (z Median)")
    ym = [M.modell_y(None, 0, 0)] if False else None
    for r in E:
        if r.get("punkt"): b.plot(r["punkt"][0], r["punkt"][1], "g^", ms=11)
    for nm, p in (("codex_B", [1.62, 21.369]), ("codex_L", [-0.096, 21.369]), ("codex_R", [3.442, 21.574])): b.plot(p[0], p[1], "m*", ms=13); b.annotate(nm, p, color="m", fontsize=9)
    u = res["urteil_wand"]; b.axhline(21.403, color="gray", ls="--", label="Modellwand Stufe y 21,403"); b.set_xlabel("x [m]"); b.set_ylabel("y [m] (Nord ->)"); b.set_ylim(21.0, 21.8); b.grid(alpha=.3); b.legend(fontsize=8, loc="upper left")
    fig.suptitle(f"Wandebene Nordwand G1: {u['urteil']}  n={u.get('n_punkte')}  d_Modell {u.get('abstand_modellwand_m')} m  Streuung {u.get('streuung_m')} m", fontsize=13, fontweight="bold")
    fig.tight_layout(); fig.savefig(os.path.join(aus, "aufriss_grundriss.jpg"), dpi=75, pil_kwargs=dict(quality=70))


if __name__ == "__main__":
    main()
