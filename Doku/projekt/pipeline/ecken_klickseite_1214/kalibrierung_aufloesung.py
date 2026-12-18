#!/usr/bin/env python3
"""Kalibrierung Aufloesungs-/Rauschmass (14.12.2026, Zweig fotowahl-aufloesung-1214): je Foto der Seiten L9/B9/R10 (Haupt- und Weitere-Fotos) den PRODUKTIONSPFAD
(ecken_klickseite.fotos_aus_namen + ausschnitt_bild + ecken_aufloesung.bewerte) rechnen; Positive/Negative aus dem Kontaktbild kontakt_sicht_L9_B9_R10.jpg (Auge).
Aufruf: tools/py Doku/projekt/pipeline/ecken_klickseite_1214/kalibrierung_aufloesung.py  -> kalibrierung_aufloesung.json + Tabelle."""
import sys, os, re, json
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); WT = os.path.abspath(os.path.join(HIER, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(WT, "tools"))
import ecken_klickseite as KS, ecken_aufloesung as AU
A = "/media/oem/rcdaten/tmp/klickseite_1214"
KURZ = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/repo/modelle/schwabentor-1122"
POS = {"L9": ["153211", "orig2__192", "153241", "163723"], "B9": ["112411", "163453"], "R10": ["114114", "113532", "113441"]}
NEG = {"L9": ["MmtSdI6hBgA__vf_017"], "B9": [], "R10": ["Bbzk0Qpb5l0__vf_221", "VID20261123154345__vf_002"]}


def main():
    obj = json.load(open(KURZ + "/objekt.json")); fd = os.path.join(os.path.dirname(os.path.dirname(KURZ)), obj["fotos_dir"]); out = []
    for s in ("L9", "B9", "R10"):
        t = open(f"{A}/{s}.html", encoding="utf-8").read(); e = json.loads(re.search(r'id="daten">(.*?)</script>', t, re.S).group(1).replace("<\\/", "</"))["ecken"][0]
        P = np.array([k["punkt"] for k in e["kandidaten"]], float)
        for f in e["fotos"]:
            nm = f["name"]; lab = "POS" if any(p in nm for p in POS[s]) else ("NEG" if any(nm.endswith(q) for q in NEG[s]) else "?")
            ph = KS.fotos_aus_namen(KURZ + "/messprotokoll", fd, [nm])[0]; uv = KS.projiziere(ph["K"], P); crop = KS.ausschnitt_bild(ph["K"], ph["pfad"], uv)[0]; b = AU.bewerte(ph["K"], P, crop)
            out.append(dict(seite=s, name=nm, label=lab, weitere=bool(f.get("weitere")), tor_px=round(b["aufl"]["tor_px"], 2), radius_px=round(b["aufl"]["radius_px"], 1), px_je_m=round(b["aufl"]["px_je_m"], 1),
                            **{k: round(v, 3) for k, v in b["rausch"].items()}, faktor=round(b["faktor"], 2), ok=b["ok"], art=b["art"]))
    json.dump(out, open(os.path.join(HIER, "kalibrierung_aufloesung.json"), "w"), indent=1, ensure_ascii=False)
    for r in out: print(f"{r['seite']:4s} {r['name'][-30:]:30s} {r['label']:3s}{'w' if r['weitere'] else ' '} tor_px {r['tor_px']:5.1f} r_px {r['radius_px']:5.1f} px/m {r['px_je_m']:6.1f} dichte {r['dichte']:.3f} unkoh {r['unkoh']:.2f} dkl {r['dunkel_fein']:.3f} faktor {r['faktor']:.2f} -> {'ok' if r['ok'] else r['art']}")


if __name__ == "__main__":
    main()
