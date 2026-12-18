#!/usr/bin/env python3
"""Gepaarte Messung Fotowahl alt (L8/B8/R9) gegen neu (L9/B9/R10) auf EINEM STL (14.12.2026, klassen-absicherung Klasse 5).
Je Ecke und Seite: Hauptfotos (nicht 'weitere'): Anzahl, davon frei/verdeckt/streifend (STL-Strahl Kamera -> Kandidatenmitte, Toleranz = Kandidatenkreis, wie die Fotowahl; zusaetzlich mit METER_TOR als
Empfindlichkeit), Lagebeleg-Anteil (aus der Seite), Blickspreizung der Hauptfotos (groesster Winkel zweier Sehstrahlen an der Kandidatenmitte).
Aufruf: tools/py Doku/projekt/pipeline/ecken_klickseite_1214/paarung_sicht.py  -> paarung_sicht.json (Hauptfotos je Seite mit Status)."""
import sys, os, json, re, math
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); WT = os.path.abspath(os.path.join(HIER, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(WT, "tools"))
import ecken_peilung as EP, tor_meter as TM
A = "/media/oem/rcdaten/tmp/klickseite_1214"
KURZ = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812"
STL = KURZ + "/repo/modelle/stl/schwabentor-1122_1-87.stl"
PAARE = [("L", "L8", "L9"), ("B", "B8", "B9"), ("R", "R9", "R10")]


def seite(n):
    t = open(f"{A}/{n}.html", encoding="utf-8").read(); return json.loads(re.search(r'id="daten">(.*?)</script>', t, re.S).group(1).replace("<\\/", "</"))["ecken"][0]


def winkel(a, b): return math.degrees(math.acos(max(-1, min(1, float(np.dot(a, b))))))


def main():
    import fotokanten_tor as FK, trimesh
    m_ = FK.stl_laden(STL, 87 / 1000.0); mesh = trimesh.Trimesh(m_.vertices, m_.faces, process=True); mesh.merge_vertices(); ri = EP.ray_modell(mesh)
    out = {}
    for ecke, alt, neu in PAARE:
        e0 = seite(alt); P = np.array([k["punkt"] for k in e0["kandidaten"]], float); X = P.mean(0); r = float(np.linalg.norm(P - X, axis=1).max()) + 0.3; N = EP.flaechennormale(mesh, X)
        for lab, nm in (("alt", alt), ("neu", neu)):
            e = seite(nm); haupt = [f for f in e["fotos"] if not f.get("weitere")]
            Cs = [-np.array(f["R"]).T @ np.array(f["K"]["t"], float) for f in haupt]
            s_k = EP.sicht_frei(ri, Cs, X, N, r) if Cs else []; s_m = EP.sicht_frei(ri, Cs, X, N, TM.METER_TOR) if Cs else []
            D = [(c - X) / np.linalg.norm(c - X) for c in Cs]; sp = round(max([winkel(a, b) for a in D for b in D] or [0.0]), 1)
            bel = [bool((f.get("lage") or {}).get("ok")) for f in haupt]
            out[f"{ecke}_{lab}"] = dict(seite=nm, n=len(haupt), frei=s_k.count(""), verdeckt=s_k.count("verdeckt"), streifend=s_k.count("streifend"), verdeckt_tol012=s_m.count("verdeckt"), belegt=sum(bel), spreizung_grad=sp,
                                        fotos=[dict(name=f["name"], sicht=s or "frei", sicht_tol012=m or "frei", lage_ok=b) for f, s, m, b in zip(haupt, s_k, s_m, bel)], lage_zeile=e.get("lage_zeile"), sicht_hinweis=e.get("sicht_hinweis"))
            print(f"{ecke} {lab} {nm}: Hauptfotos {len(haupt)} frei {s_k.count('')} verdeckt {s_k.count('verdeckt')} streifend {s_k.count('streifend')} (Tol 0,12 m: verdeckt {s_m.count('verdeckt')}) belegt {sum(bel)} Spreizung {sp} Grad")
    json.dump(out, open(os.path.join(HIER, "paarung_sicht.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
