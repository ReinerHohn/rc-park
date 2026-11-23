#!/usr/bin/env python3
"""bruecke_ba_stufe2.py --fall NAME=<teilA>:<teilB>:<eck.json>[:<lg.npz>] ... --orig <sparse> --m-je X --aus DIR   (23.11.2026)

GEMEINSAMER BUENDELAUSGLEICH (tools/bruecke_ba.py) am SELBSTTEST STUFE 2 (Wahrheit = Ursprungsmodell, wie tools/versuche/bruecke2_stufe2.py: Teil A per Sim3
ueber seine Kamerazentren auf das Ursprungsmodell, B-Kameras gemessen an der Naht (20 % naechst an A), am Ende (20 % fernste), Median; Meter).
Je Fall, nur CPU (LightGlue-Zuordnungen aus dem Cache, kein GPU-Matching):
  0. Eigenfehler A und B (beste Sim3 des Teils allein auf die Wahrheit, Naht/Ende) = Untergrenze jeder starren Kopplung.
  1. teil_ba je Teil (letzter globaler BA, Mapper-Abschluss nachgeholt) -> Eigenfehler danach (ist die Eigenverformung ein Mapper-Artefakt?).
  2. starre Startkopplung wie die Kette (Zwischenmodell E -> ausgleich_e -> gefuehrte direkte Spuren -> direkt_ausgleich), Kennzahlen.
  3. gemeinsamer BA (A fest; E + direkt / nur E / nur direkt; dazu 'frei' mit A beweglich) -> Kennzahlen + Urteil.
  4. teil_ba zuerst, dann Kopplung + gemeinsamer BA.
  5. PFLICHT-NEGATIVFALL: Startkopplung um 2 Grad (um die B-Mitte, Lotachse) + 0,5 m verschoben, direkte Paare unter dieser Naeherung neu geprueft -> Urteil.
Ausgabe: <aus>/<fall>.json, <aus>/zusammenfassung.json, Zeilen 'BA2 ...'."""
import os, sys, json, argparse, time, numpy as np, pycolmap
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, T)
import bruecke_hebel as BH, seiten_eck_koppeln as EK, bruecke_ba as BB
from sim3_robust import sim3_meter, anwenden, matrix


def zentren(rec): return {im.name: np.asarray(im.projection_center(), float) for im in rec.images.values() if im.has_pose}


class Wahrheit:
    def __init__(self, O, m_je): self.O, self.m = O, m_je

    def lager_a(self, CA):
        na = [n for n in CA if n in self.O]; f = sim3_meter(np.array([CA[n] for n in na]), np.array([self.O[n] for n in na]), schwelle_m=float("inf"), min_anteil=0)
        return f["M"], np.array([self.O[n] for n in na]), f["rest_median_m"] * self.m

    def messen(self, CB, TA, OA, M=np.eye(4)):
        nb = [n for n in CB if n in self.O]; X = np.array([CB[n] for n in nb]); Y = np.array([self.O[n] for n in nb])
        dA = np.min(np.linalg.norm(Y[:, None] - OA[None], axis=2), axis=1); q20, q80 = np.percentile(dA, [20, 80]); Pp = anwenden(TA @ M, X); d = np.linalg.norm(Pp - Y, axis=1) * self.m
        s, R, _ = EK.zerlegen(sim3_meter(Pp, Y, schwelle_m=float("inf"), min_anteil=0)["M"])
        return dict(naht_m=round(float(np.median(d[dA <= q20])), 3), ende_m=round(float(np.median(d[dA >= q80])), 3), median_m=round(float(np.median(d)), 3),
                    drehung_grad=round(EK.winkel(R), 3), massstab_prozent=round((1 / s - 1) * 100, 3))

    def eigen(self, C, OA=None):
        """Beste Sim3 eines Teils allein auf die Wahrheit -> Rest (m) median, an der Naht/am Ende (wenn OA gegeben)."""
        n = [k for k in C if k in self.O]; X = np.array([C[k] for k in n]); Y = np.array([self.O[k] for k in n]); M = sim3_meter(X, Y, schwelle_m=float("inf"), min_anteil=0)["M"]
        d = np.linalg.norm(anwenden(M, X) - Y, axis=1) * self.m; out = dict(median_m=round(float(np.median(d)), 3), p90_m=round(float(np.percentile(d, 90)), 3))
        if OA is not None:
            dA = np.min(np.linalg.norm(Y[:, None] - OA[None], axis=2), axis=1); q20, q80 = np.percentile(dA, [20, 80])
            out.update(naht_m=round(float(np.median(d[dA <= q20])), 3), ende_m=round(float(np.median(d[dA >= q80])), 3))
        return out


def kopplung(rA, rB, E, npz, M_start=None):
    """Starre Kopplung wie die Kette (bruecke2_stufe2). M_start: Naeherung fuer die Paarpruefung (Negativfall), sonst ausgleich_e. -> dict."""
    A, B = BH.Modell(rA), BH.Modell(rB); XA_, YA_, tA_, _ = BH.punkte(E, A); XB_, YB_, tB_, _ = BH.punkte(E, B)
    MA, pa, oka, _ = EK.kopplung_pruefen(XA_, YA_, E.ausdehnung(), A.ausdehnung(), tiefe=tA_); MB, pb, okb, _ = EK.kopplung_pruefen(XB_, YB_, E.ausdehnung(), B.ausdehnung(), tiefe=tB_)
    if MA is None or MB is None: return dict(grund="keine Zwischenmodell-Kopplung")
    M0 = MA @ np.linalg.inv(MB); sig = float(np.sqrt(sum(p["rest_rel"] ** 2 + p["massstab_haelften_rel"] ** 2 for p in (pa, pb)))); q = {}
    for k, M, X, Y, td in (("ea", MA, XA_, YA_, tA_), ("eb", MB, XB_, YB_, tB_)):
        w = np.flatnonzero(BH._rest(M, X, Y, td) <= EK.SCHWELLE_REL)[:4000]; q[k] = (X[w], Y[w], td[w])
    Me = BH.ausgleich(q, M0, MA)["M_AB"]; out = dict(M_e=Me, sig=sig, z2d=[], M=Me if M_start is None else M_start, quelle="ausgleich_e")
    if npz and os.path.isfile(npz):
        st, sp = BH.paare_pruefen(npz, A, B, out["M"], sig); out["z2d"] = st.pop("_z2d", []); out["fuehren"] = st
        Md, prd, okd, gd, X, Y, td = BH.direkt_koppeln(A, B, sp); out["direkt"] = dict(ok=okd, grund=gd, **prd)
        if Md is not None:
            w = np.flatnonzero(BH._rest(Md, X, Y, td) <= EK.SCHWELLE_REL); Mda = BH.ausgleich(dict(direkt=(X[w], Y[w], td[w])), Md)["M_AB"]
            out["bestaetigt"] = BH.bestaetigt(Mda, out["M"], B.P, sig)
            if M_start is None: out["M"], out["quelle"] = Mda, "direkt_ausgleich"
    return out


def kopie(r): return pycolmap.Reconstruction(r)


def gemeinsam(rA, rB, rE, K, W, TA, OA, modus="a_fest", mit_e=True, mit_direkt=True, intrinsik=False):
    t0 = time.time(); rec, info = BB.zusammenfuehren(rA, rB, K["M"], rE, BB.direkte_zuordnungen(K["z2d"]), mit_e=mit_e, mit_direkt=mit_direkt)
    erg = BB.ausgleichen(rec, info, modus=modus, intrinsik=intrinsik); gut, sb, gr = BB.urteil(erg, K["M"], BH.Modell(rB).P, K["sig"])
    CB = {rec.images[i].name: np.asarray(rec.images[i].projection_center(), float) for i in info["ids_b"]}
    CA = {rec.images[i].name: np.asarray(rec.images[i].projection_center(), float) for i in info["ids_a"]}
    return dict(wahrheit=W.messen(CB, TA, OA), gut=gut, start_bestaetigt=sb, urteil=gr, zaehler=info["zaehler"], zuordnungen_direkt=info["zuordnungen_direkt"],
                eigen_a_nachher=W.eigen(CA), **{k: v for k, v in erg.items() if k not in ("b_starr",)}, b_starr={k: v for k, v in erg["b_starr"].items() if k != "M"},
                sekunden=round(time.time() - t0, 1))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--fall", action="append", required=True); ap.add_argument("--orig", required=True); ap.add_argument("--m-je", type=float, required=True)
    ap.add_argument("--aus", required=True); a = ap.parse_args(); os.makedirs(a.aus, exist_ok=True)
    W = Wahrheit(zentren(pycolmap.Reconstruction(a.orig)), a.m_je); zus = {}
    for fall in a.fall:
        name, rest = fall.split("=", 1); t = rest.split(":"); ta, tb, ej = t[:3]; npz = t[3] if len(t) > 3 else None; e = json.load(open(ej))
        kb = [k for k in e.get("kanten", []) if k.get("im_baum")]; rE = pycolmap.Reconstruction(e["zwischenmodelle"][kb[0]["zwischenmodell"] if kb else 0]["modell"]); E = BH.Modell(rE)
        rA, rB = pycolmap.Reconstruction(ta), pycolmap.Reconstruction(tb); TA, OA, ra = W.lager_a(zentren(rA)); erg = dict(fall=name, teil_a=ta, teil_b=tb, eck=ej, npz=npz, a_auf_orig_rest_m=round(ra, 3))
        erg["eigen_a"] = W.eigen(zentren(rA)); erg["eigen_b"] = W.eigen(zentren(rB), OA)
        K = kopplung(rA, rB, E, npz)
        if "M" not in K: erg["grund"] = K["grund"]; zus[name] = erg; continue
        erg["starr"] = dict(quelle=K["quelle"], ausgleich_e=W.messen(zentren(rB), TA, OA, K["M_e"]), start=W.messen(zentren(rB), TA, OA, K["M"]), fuehren=K.get("fuehren"), direkt=K.get("direkt"))
        V = {}
        V["a_fest"] = gemeinsam(rA, rB, rE, K, W, TA, OA)
        V["a_fest_nur_e"] = gemeinsam(rA, rB, rE, K, W, TA, OA, mit_direkt=False)
        if K["z2d"]: V["a_fest_nur_direkt"] = gemeinsam(rA, rB, rE, K, W, TA, OA, mit_e=False)
        V["frei"] = gemeinsam(rA, rB, rE, K, W, TA, OA, modus="frei")
        V["a_fest_intrinsik"] = gemeinsam(rA, rB, rE, K, W, TA, OA, intrinsik=True)
        erg["gemeinsam"] = V
        # 1 + 4: teil_ba je Teil zuerst
        rA1, rB1 = kopie(rA), kopie(rB); erg["teil_ba"] = dict(a=BB.teil_ba(rA1), b=BB.teil_ba(rB1)); TA1, OA1, ra1 = W.lager_a(zentren(rA1))
        erg["teil_ba"].update(eigen_a=W.eigen(zentren(rA1)), eigen_b=W.eigen(zentren(rB1), OA1), a_auf_orig_rest_m=round(ra1, 3))
        K1 = kopplung(rA1, rB1, E, npz)
        if "M" in K1:
            erg["teil_ba"]["starr"] = W.messen(zentren(rB1), TA1, OA1, K1["M"]); erg["teil_ba"]["quelle"] = K1["quelle"]
            erg["teil_ba"]["gemeinsam"] = gemeinsam(rA1, rB1, rE, K1, W, TA1, OA1)
        # 5 Negativfall
        PB = anwenden(K["M"], BH.Modell(rB).P); cB = np.median(PB, 0); s0 = float(np.cbrt(np.linalg.det(K["M"][:3, :3])))
        Rf = BH._rot(np.radians([0.0, 0.0, 2.0])); Mf = matrix(1.0, Rf, cB - Rf @ cB + np.array([0.5 / a.m_je, 0.0, 0.0])) @ K["M"]
        Kf = kopplung(rA, rB, E, npz, M_start=Mf); erg["negativ"] = dict(start=W.messen(zentren(rB), TA, OA, Mf), fuehren=Kf.get("fuehren"), direkt=Kf.get("direkt"),
                                                                      direkt_bestaetigt=Kf.get("bestaetigt"), gemeinsam=gemeinsam(rA, rB, rE, Kf, W, TA, OA))
        json.dump(erg, open(os.path.join(a.aus, name + ".json"), "w"), indent=1, default=str); zus[name] = erg
        kurz = lambda d: f"Naht {d['naht_m']} Ende {d['ende_m']} Mass {d['massstab_prozent']}%"
        print(f"BA2 {name}: eigen_b {erg['eigen_b']} | starr {kurz(erg['starr']['start'])} | " + " | ".join(f"{k} {kurz(v['wahrheit'])} gut {v['gut']}" for k, v in V.items()), flush=True)
        tb_ = erg["teil_ba"]; print(f"BA2 {name} teil_ba: eigen_b {tb_['eigen_b']} b {tb_['b']['fehler_px_vorher']}->{tb_['b']['fehler_px_nachher']} px verf {tb_['b']['verformung_rel_median']}"
                                    + (f" | starr {kurz(tb_['starr'])} | gemeinsam {kurz(tb_['gemeinsam']['wahrheit'])}" if "starr" in tb_ else ""), flush=True)
        ng = erg["negativ"]["gemeinsam"]; print(f"BA2 {name} negativ: start {kurz(erg['negativ']['start'])} -> {kurz(ng['wahrheit'])} gut {ng['gut']} start_bestaetigt {ng['start_bestaetigt']}", flush=True)
    json.dump(zus, open(os.path.join(a.aus, "zusammenfassung.json"), "w"), indent=1, default=str)


if __name__ == "__main__": main()
