#!/usr/bin/env python3
"""auswerten.py <dv-ordner> [--aus A] - Feld 'groesse' (kante_signiert) aus einem dreiervergleich-Lauf (k1129a gegen v3_a, gleicher Fotosatz) auswerten (29.11.2026).
Liste je Zone: Urteil + d (m, px) je Modell, Recall/Praezision; Muster 'Kette kleiner als Foto, V3 nicht'; Bild je betroffener Zone: Kette | V3 (bestes gutes Foto,
Pfeile Modellkante -> Fotokante, rot = Modell zu klein). Ausgabe <A>/groesse_bauteile.json, <A>/neben_<zone>.jpg.
"""
import sys, os, json, argparse, glob
import numpy as np, cv2

ap = argparse.ArgumentParser(); ap.add_argument("dv"); ap.add_argument("--aus"); ap.add_argument("--kette", default="k1129a"); ap.add_argument("--v3", default="v3_a")
ap.add_argument("--bilder", help="Ordner mit bilder/<modell>/ aus eigenem Bilderlauf (Standard: dv)")
a =ap.parse_args(); aus = a.aus or a.dv; os.makedirs(aus, exist_ok=True)
J = json.load(open(os.path.join(a.dv, "ergebnis.json")))
erg = {}; zeilen = []
for z, e in sorted(J["zonen"].items()):
    M = e.get("modelle") or {}; gk, gv = (M.get(a.kette) or {}).get("groesse"), (M.get(a.v3) or {}).get("groesse")
    if not gk and not gv: continue
    erg[z] = dict(n_fotos=e.get("n_fotos"), quelle=e.get("quelle"),
                  **{nm: dict(urteil=(g or {}).get("urteil"), d_m=(g or {}).get("d_m"), d_px=(g or {}).get("d_px"), schwelle_m=(g or {}).get("schwelle_m"),
                              mehrheit=(g or {}).get("mehrheit"), n_gut=(g or {}).get("n_gut"), fotos_gut=(g or {}).get("fotos_gut"),
                              f1=(M.get(nm) or {}).get("f1"), praez=(M.get(nm) or {}).get("praez"), recall=(M.get(nm) or {}).get("recall"),
                              r_durch_p=(g or {}).get("r_durch_p")) for nm, g in ((a.kette, gk), (a.v3, gv))})
U = lambda z, nm: erg[z][nm]["urteil"]
muster = [z for z in erg if U(z, a.kette) == "zu klein" and U(z, a.v3) != "zu klein"]
gegen = [z for z in erg if U(z, a.v3) == "zu klein" and U(z, a.kette) != "zu klein"]
beide = [z for z in erg if U(z, a.kette) == "zu klein" and U(z, a.v3) == "zu klein"]
gross = {nm: [z for z in erg if U(z, nm) == "zu gross"] for nm in (a.kette, a.v3)}
dk = [erg[z][a.kette]["d_m"] for z in erg if erg[z][a.kette]["d_m"] is not None and erg[z][a.kette]["urteil"] != "kein Urteil"]
dv = [erg[z][a.v3]["d_m"] for z in erg if erg[z][a.v3]["d_m"] is not None and erg[z][a.v3]["urteil"] != "kein Urteil"]
pp = [(erg[z][a.kette]["d_m"], erg[z][a.v3]["d_m"]) for z in erg if erg[z][a.kette]["d_m"] is not None and erg[z][a.v3]["d_m"] is not None
      and "kein Urteil" not in (U(z, a.kette), U(z, a.v3))]
S = dict(zonen=len(erg), kette_median_d_m=round(float(np.median(dk)), 4) if dk else None, v3_median_d_m=round(float(np.median(dv)), 4) if dv else None,
         gepaart_n=len(pp), gepaart_kette_minus_v3_median_m=round(float(np.median([k - v for k, v in pp])), 4) if pp else None,
         gepaart_kette_kleiner_anteil=round(float(np.mean([k < v for k, v in pp])), 3) if pp else None,
         kette_zu_klein_v3_nicht=muster, v3_zu_klein_kette_nicht=gegen, beide_zu_klein=beide, zu_gross=gross)
json.dump(dict(zusammenfassung=S, zonen=erg), open(os.path.join(aus, "groesse_bauteile.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(S, ensure_ascii=False, indent=1))
for z in sorted(erg, key=lambda z: (erg[z][a.kette]["d_m"] if erg[z][a.kette]["d_m"] is not None else 9)):
    k, v = erg[z][a.kette], erg[z][a.v3]
    f = lambda x: "-" if x is None else f"{x:+.3f}"
    print(f"{z}: Kette {k['urteil']} {f(k['d_m'])} m ({k['n_gut']} gute) | V3 {v['urteil']} {f(v['d_m'])} m ({v['n_gut']} gute) | R/P Kette {k['r_durch_p']} V3 {v['r_durch_p']}")


def bild_paar(z):
    gut = (erg[z][a.kette]["fotos_gut"] or []) + (erg[z][a.v3]["fotos_gut"] or [])
    for fo in dict.fromkeys(gut):
        bq = a.bilder or a.dv
        pk = os.path.join(bq, "bilder", a.kette, f"{z}_{fo}_groesse.jpg"); pv = os.path.join(bq, "bilder", a.v3, f"{z}_{fo}_groesse.jpg")
        if os.path.exists(pk) and os.path.exists(pv):
            A, B = cv2.imread(pk), cv2.imread(pv); h = max(A.shape[0], B.shape[0])
            sc = lambda X: cv2.copyMakeBorder(X, 0, h - X.shape[0], 0, 6, cv2.BORDER_CONSTANT, value=(40, 40, 40))
            P = np.hstack([sc(A), sc(B)]); s = max(1.0, 700 / P.shape[1]); P = cv2.resize(P, None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST)
            top = np.full((36, P.shape[1], 3), 30, np.uint8)
            t = f"{z} Foto {fo[:28]}  links Kette {f_(erg[z][a.kette]['d_m'])}  rechts V3 {f_(erg[z][a.v3]['d_m'])} m (- = Modell zu klein)"
            cv2.putText(top, t, (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            cv2.imwrite(os.path.join(aus, f"neben_{z}.jpg"), np.vstack([top, P]), [cv2.IMWRITE_JPEG_QUALITY, 85]); return True
    return False


f_ = lambda x: "-" if x is None else f"{x:+.3f}"
for z in muster + beide + gegen + gross[a.kette] + gross[a.v3]: print("Bild", z, bild_paar(z))
