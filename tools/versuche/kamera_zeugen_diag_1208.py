#!/usr/bin/env python3
"""kamera_zeugen_diag_1208.py - Diagnose zu kamera_zeugen_1208 (08.12.2026): (a) Bruecken-Quote ohne Ansichten-Deckel (alle sichtbaren Kameras) ohne Filter,
nur px/m-Filter, px/m + Lage; (b) Lage-Guete nur aus Umrisskanten (Modell gegen Himmel/Hintergrund, keine Mauerwerk-Textur) mit +-25 px Suche,
je Foto der Treppendach-Kiste, Referenzen IMG_20261128_113731 / 153501 / 153212 hervorgehoben.
Aufruf wie kamera_zeugen_1208.py (--objekt --stl --abweichungen --aus)."""
import sys, os, json, argparse
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verbindung_kanten as VK
import kamera_zeugen_1208 as KZ


def leicht(V):
    """Quote + Gruppen der Bruecke aus den leichten Eintraegen (sieht/anteil je Ansicht) wie verbindung_kanten.bewerten."""
    S = np.array([[v["sieht"] for v in V]]); An = np.array([[v["anteil"] for v in V]], np.float32); Bw = VK.bewerten(S, An, V)
    vis = [i for i, v in enumerate(V) if v["sieht"]]; g = VK.gruppen(np.array([V[i]["blick"] for i in vis])) if vis else []; G = []
    for gg in sorted(set(list(g))):
        f_ = [V[vis[m]] for m in range(len(vis)) if g[m] == gg]; st = sum(f["anteil"] >= VK.STUETZ_MIN for f in f_)
        G.append((round(float(np.median([f["az"] for f in f_]))), len(f_), int(st)))
    return dict(sieht=int(Bw["n_sicht"][0]), stuetzt=int(Bw["n_stuetz"][0]), quote=round(float(Bw["quote"][0]), 3), gruppen_stuetzend=int(Bw["n_gruppen"][0]),
                ok=bool(Bw["ok"][0]), gruppen=G)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--objekt", required=True); ap.add_argument("--stl", required=True); ap.add_argument("--abweichungen", required=True)
    ap.add_argument("--aus", required=True); a = ap.parse_args(); os.makedirs(a.aus, exist_ok=True)
    import fotokanten_tor as FK
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); od = os.path.dirname(objp); root = os.path.dirname(os.path.dirname(od))
    mesh = FK.stl_laden(a.stl, obj.get("stl_massstab", 87) / 1000.0)
    if obj.get("zentrierung", "huelle") == "huelle":
        c = mesh.bounds.mean(0); mesh.apply_translation(-np.array([c[0], c[1], mesh.bounds[0, 2]]))
    B_ = [b for b in json.load(open(a.abweichungen))["befunde"] if b["art"] in ("fehlt_kante", "versetzt", "fehlt_umriss", "umriss_innen")]
    fl = min(B_, key=lambda b: np.linalg.norm(np.array(b["mitte"]) - np.array([0.91, 21.34, 13.17]))); kasten = VK.kasten_aus_fleck(fl, 1.5)
    kams, _ = VK.kameras_laden(objp, obj, root, True); _, ray_fuer = VK.ray_cache(mesh); erg = {}
    VK.ZEUGEN_FILTER = False; A_, B_ = np.array(KZ.BRUECKE[0])[None], np.array(KZ.BRUECKE[1])[None]; V = []; leer = 0; nicht = {}
    for c in kams:                                   # STROM: je Kamera Ansicht -> Stuetzung der Bruecke + Lage, dann grosse Karten verwerfen (Speicher)
        ray_, m_ = ray_fuer(c["k"].get("rahmen_verschiebung") or [0, 0, 0]); ok, g, gr, pm = VK.kiste_sichtbar(c["k"], kasten, ray_, px_min=0.0)
        if not ok: nicht[g.split(" (")[0]] = nicht.get(g.split(" (")[0], 0) + 1; continue
        v, g = VK.ansicht(c["nr"], c["k"], c["foto"], ray_, m_, kasten)
        if v is None: nicht[g] = nicht.get(g, 0) + 1; continue
        S, An = VK.stuetzung([v], A_, B_); v["lage_umriss"] = VK.lage_guete(v["Eu"], v["dF"], such=25) if v["Eu"].sum() >= 50 else dict(messbar=False)
        V.append(dict(nr=v["nr"], az=v["az"], el=v["el"], blick=v["blick"], px_je_m=v["px_je_m"], lage=v["lage"], lage_umriss=v["lage_umriss"],
                      sieht=bool(S[0, 0]), anteil=float(An[0, 0])))
    print(f"alle sichtbaren (ohne Deckel, ohne Filter): {len(V)}, nicht: {nicht}", flush=True)
    varianten = dict(ohne_filter=V, nur_px_je_m=[v for v in V if v["px_je_m"] >= VK.PX_JE_M_MIN],
                     px_je_m_und_lage=[v for v in V if v["px_je_m"] >= VK.PX_JE_M_MIN and not v["lage"].get("versetzt")],
                     nur_lage=[v for v in V if not v["lage"].get("versetzt")],
                     px_je_m_und_umriss_lage=[v for v in V if v["px_je_m"] >= VK.PX_JE_M_MIN and not v["lage_umriss"].get("versetzt")])
    def quelle12(L):                                  # wie verbindung_kanten.je_quelle: <= QUELLE_MAX je Quelle, ueber den Blickwinkel verteilt
        Q = {}
        for v in L: Q.setdefault(VK.quelle_von(v["nr"]), []).append(v)
        out = []
        for q, l in Q.items():
            l = sorted(l, key=lambda v: (v["az"], v["el"])); out += l if len(l) <= VK.QUELLE_MAX else [l[i] for i in np.linspace(0, len(l) - 1, VK.QUELLE_MAX).astype(int)]
        return out
    for k in list(varianten): varianten[k + "_quelle12"] = quelle12(varianten[k])
    for k, Vv in varianten.items():
        b = leicht(Vv); erg[k] = b
        print(f"{k}: {len(Vv)} Ansichten, Bruecke {b['stuetzt']}/{b['sieht']} = {b['quote']} ok {b['ok']} Gruppen (az, n, stuetzt) {b['gruppen']}", flush=True)
    erg["je_foto"] = [dict({x: v[x] for x in v if x != "blick"}) for v in V]
    for e in erg["je_foto"]:
        if any(e["nr"].startswith(x) for x in KZ.REF): print("REF", json.dumps(e, default=float), flush=True)
    json.dump(erg, open(os.path.join(a.aus, "diag.json"), "w"), indent=1, default=float)
    return 0


if __name__ == "__main__":
    sys.exit(main())
