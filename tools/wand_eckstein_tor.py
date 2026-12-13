#!/usr/bin/env python3
"""wand_eckstein_tor.py - Tor T2 (Codex-Marken, NUR Pruefwert, nie Eingabe) fuer tools/wand_eckstein.py (13.12.2026, Zweig wand-eckstein-1213).
Aufruf: python3 tools/wand_eckstein_tor.py <objekt.json> <wand_eckstein.json> <marken.json> <anschlussdach.json (m60)> [--aus tor_t2.json]
L bleibt unveraendert (Kontur nur an der rechten Ecke bestimmt, px_auf_kontur = px_roh). Fotokontur = Kette der staerksten Gipfel (n_stuetz >= N_STUETZ, Summe >= 0,9 x Maximum), nach x sortiert. Die rohe Peilung R wird auf diese Kette projiziert
(naechster Punkt im Plan, z unveraendert) und in die Foto-Marken-Ansichten projiziert (Median px). Grenzen: R 18,6 px; L 22,3; First 17,3 (Vorgabe).
Verwandt: tools/wand_eckstein.py (Messung), tools/ecken_peilung_tor.py (Codex-Tor der Ecken-Peilung).
rc 0 = T2 erfuellt, 3 = nicht."""
import sys, os, json, argparse
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wand_eckstein as WE

GRENZE = {"R": 18.6, "L": 22.3, "B": 17.3}


def kette(gipfel):
    mx = max(g["summe"] for g in gipfel); k = sorted([g for g in gipfel if g["summe"] >= 0.9 * mx], key=lambda g: g["x"]); return [(g["x"], g["y"]) for g in k]


def auf_kette(P, ketten_xy):
    from shapely.geometry import LineString, Point
    if len(ketten_xy) < 2: return np.array([ketten_xy[0][0], ketten_xy[0][1], P[2]])
    ls = LineString(ketten_xy); q = ls.interpolate(ls.project(Point(P[0], P[1]))); return np.array([q.x, q.y, P[2]])


def median_px(od, marken_ecke, P):
    import fassade_ein_foto as FE
    d = []; je = {}
    for c in marken_ecke["kameras"]:
        K = FE.kamera(os.path.join(od, "messprotokoll", f"K-{c['foto']}.json"))
        if K is None: continue
        je[c["foto"]] = round(WE.marke_px(K, P, c["markiert_px"]), 2); d.append(je[c["foto"]])
    return round(float(np.median(d)), 2), je


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("eckstein"); ap.add_argument("marken"); ap.add_argument("anschlussdach"); ap.add_argument("--aus"); a = ap.parse_args(argv)
    od = os.path.dirname(os.path.abspath(a.objekt)); E = json.load(open(a.eckstein)); M = json.load(open(a.marken))["punkte"]; D = json.load(open(a.anschlussdach)); D = D["daecher"][0] if "daecher" in D else D
    ck = kette(E["gipfel"]); roh = {k: np.array(v["punkt"], float) for k, v in D["ecken"]["ecke"].items() if v.get("gueltig")}; out = {"kette_xy": ck, "ecken": {}}
    for k in ("R", "L"):
        if k not in roh: continue
        px_roh, _ = median_px(od, M[k], roh[k]); Q = auf_kette(roh[k], ck) if k == "R" else roh[k]; px_neu, je = median_px(od, M[k], Q)
        out["ecken"][k] = dict(roh=list(roh[k]), auf_kontur=[round(float(x), 3) for x in Q], abstand_roh_zur_kontur_m=round(float(np.hypot(*(roh[k][:2] - Q[:2]))), 3), px_roh=px_roh, px_auf_kontur=px_neu, grenze=GRENZE[k], je_foto=je)
    ok = out["ecken"]["R"]["px_auf_kontur"] <= GRENZE["R"] and out["ecken"].get("L", {}).get("px_auf_kontur", 0) <= GRENZE["L"]
    out["T2_erfuellt"] = bool(ok); print(json.dumps(out, indent=1, ensure_ascii=False))
    if a.aus: json.dump(out, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
