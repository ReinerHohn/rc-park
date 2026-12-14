#!/usr/bin/env python3
"""Diagnose Ecke B (First) - warum zeigt die Fotowahl keine Fotos mit sichtbarem First? (14.12.2026, Planschritt G1)
Nur lesend: zaehlt je Foto der Kamerastand kurz_20261213_003812: im Bild / frei (STL-Verdeckung) / Pose / Relevanz / Lagebeleg, fuer
(a) die 6 Kandidaten aus kand_B5.json (Raum der Fotowahl), (b) den Hypothesenpunkt der Stufe (Wandfuss x,y, z_B), (c) die Linienschnitt-Punkte.
Ausgabe: diagnose.json (je Foto), Kontaktbild (bis 16 beste) -> /media/oem/rcdaten/tmp/klickseite_1214/.
Aufruf: tools/py Doku/projekt/pipeline/ecke_b_diagnose_1214/diagnose.py"""
import sys, os, json, glob, math
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); WT = os.path.abspath(os.path.join(HIER, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(WT, "tools"))
import ecken_klickseite as KS, ecken_peilung as EP, ecken_fotowahl as EF, ecken_kantenpruefung as KP
from ecken_klickseite import projiziere

AUS = "/media/oem/rcdaten/tmp/klickseite_1214"
KURZ = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812"
OD = KURZ + "/repo/modelle/schwabentor-1122"; MP = OD + "/messprotokoll"; FD = "/media/oem/rcdaten/rc-park_daten/schwabentor-1122/fotos"
STL = KURZ + "/repo/modelle/stl/schwabentor-1122_1-87.stl"
T3 = json.load(open(AUS + "/anschlussdach_T3.json")); KAND = json.load(open(AUS + "/kand_B5.json"))["ecken"]["B"]["kandidaten"]
P6 = np.array([k["punkt"] for k in KAND], float)
HYP = np.array([T3["wand"]["fuss"][0], T3["wand"]["fuss"][1], T3["z_B"]], float)      # Hypothese der Stufe: Wandfuss (x,y), z_B
LS = json.load(open(AUS + "/linienschnitt/linienschnitt_B.json"))
PLS = np.array([LS["punkt"]] + [a["punkt"] for a in LS["alternativen"]], float)


def stl_modell():
    import fotokanten_tor as FK, trimesh
    m_ = FK.stl_laden(STL, 87 / 1000.0); m = trimesh.Trimesh(m_.vertices, m_.faces, process=True); m.merge_vertices(); return m


def stufe(P, modell, label):
    """Trichter fuer einen Raum P: im Bild (ohne Verdeckung), frei (mit), verdeckt -> (Liste Kandidaten im Bild, Liste frei, Zaehler)."""
    X = P.mean(0); r = float(np.linalg.norm(P - X, axis=1).max()) + 0.3 if len(P) > 1 else 0.83
    bild, z0 = EP.sicht_kandidaten(OD, FD, X, r, MP, r, verdeckung=False, log=lambda *a: None)
    frei, z1 = EP.sicht_kandidaten(OD, FD, X, r, MP, r, verdeckung=True, modell=modell, log=lambda *a: None)
    print(f"{label}: Mitte {np.round(X, 2).tolist()} Radius {r:.2f} m | K-Dateien {z0['k_dateien']} im Bild {z0['im_bild']} frei {z1['frei']} verdeckt {z1['verdeckt']} streifend {z1['streifend']}")
    return bild, frei, dict(zentrum=X.tolist(), radius=r, **{k: z1[k] for k in ("k_dateien", "verdeckt", "streifend", "frei")}, im_bild=z0["im_bild"])


def main():
    modell = stl_modell(); out = dict(kandidaten=KAND, hypothese=HYP.tolist())
    bild, frei, z = stufe(P6, modell, "B-Kandidatenraum (6 Kandidaten)"); out["trichter_kand"] = z
    _, frei_h, zh = stufe(HYP[None], modell, "Hypothesenpunkt der Stufe"); out["trichter_hyp"] = zh
    _, frei_l, zl = stufe(PLS, modell, "Linienschnitt-Punkte"); out["trichter_linienschnitt"] = zl
    nf = {c[4] for c in frei}; nh = {c[4] for c in frei_h}
    ok_pose, weg_pose = EF.pose_filter(frei); out["pose_verworfen"] = len(weg_pose); npose = {c[4] for c in ok_pose}
    print(f"Pose/Herkunft: {len(weg_pose)} von {len(frei)} freien verworfen")
    je = []
    # ALLE Fotos im Bild (auch verdeckt/Pose-verworfen) bewerten: Lagebeleg + Relevanz (Tiefe, Bildlage mit)
    for c in sorted(bild, key=lambda c: -c[0]):
        K, pfad, n = c[5], c[6], c[4]; uv = projiziere(K, P6); X = P6.mean(0)
        crop, (x0, y0, _, _), _, sf = KS.ausschnitt_bild(K, pfad, uv)
        rm = KP.relevanz_mass(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), [((u - x0) * sf, (v - y0) * sf) for u, v in uv], sf); rok, rgr = KP.relevanz_urteil(rm)
        lg = KS.lagebeleg(K, pfad, P6)
        je.append(dict(name=n, rp=round(c[0], 1), az=round(c[1]), el=round(c[2]), tiefe=round(KS._tiefe(K, X), 1), frei=n in nf, frei_hyp=n in nh, pose=n in npose,
                       herkunft=EF.herkunft(n), relevanz=rok, rel_grund=rgr, rang=round(rm["rang"], 3), lage=lg["ok"], lage_px=lg["abstand_px"], lage_tol=lg["tol_px"], lage_grund=lg["grund"]))
    out["fotos"] = je
    n = lambda f: sum(1 for j in je if f(j))
    z = dict(im_bild=len(je), frei=n(lambda j: j["frei"]), frei_pose=n(lambda j: j["frei"] and j["pose"]), frei_pose_rel=n(lambda j: j["frei"] and j["pose"] and j["relevanz"]),
             lage_unter_allen_im_bild=n(lambda j: j["lage"]), lage_frei=n(lambda j: j["lage"] and j["frei"]), lage_frei_pose=n(lambda j: j["lage"] and j["frei"] and j["pose"]),
             lage_verdeckt=n(lambda j: j["lage"] and not j["frei"]), lage_pose_verworfen=n(lambda j: j["lage"] and j["frei"] and not j["pose"]))
    out["zaehlung"] = z; print(json.dumps(z))
    json.dump(out, open(os.path.join(HIER, "diagnose.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
