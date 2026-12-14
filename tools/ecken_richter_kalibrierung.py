"""ecken_richter_kalibrierung.py - Kalibrierung des Ecken-Richters (14.12.2026): (A) Ecke ja/nein an Fotomarken, (B) Kandidatenwahl R gegen Codex-Marken, (C) L/B ohne Wahrheit.
Aufruf: tools/py tools/ecken_richter_kalibrierung.py [--aus <json>]   (liest Fotos der Kurzkette; CPU, kein GPU, keine Kette noetig)
ABGRENZUNG: Es gibt KEINE echte Menschenwahl unter den Klickexporten L9/B9/R10 (alle drei in derselben Millisekunde geschrieben, Kandidat 1 = bester Peilkandidat bei 18-19 px Abstand =
Skriptausgabe) und keine in R_nutzer/R_klick/R_simuliert (Browser-/Skript-Selbsttests). Wahrheit hier = Augen-Marken von Codex/Claude (Hand), nicht die Klickseite."""
import sys, os, json, argparse
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ecken_richter as ER, ecken_klickseite as KS

WT = os.path.abspath(os.path.join(HIER, ".."))
KC = os.environ.get("RICHTER_KURZKETTE", "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261214_183105")
MP = os.path.join(KC, "repo/modelle/schwabentor-1122/messprotokoll"); FD = os.path.join(KC, "daten/fotos")
RUECK = os.path.join(WT, "Doku/projekt/pipeline/codex_ecken_auftrag/rueckgabe_claude.json")
KANTEN = os.path.join(WT, "Doku/projekt/pipeline/ecken_klickseite_1214/kantenpruefung.json")


def merkmale_stelle(marken):
    """marken: {foto: [u, v]} (Originalpixel der Kamera) -> Merkmale des Punkts ueber alle Fotos."""
    je = []
    for n, (u, v) in marken.items():
        ph = KS.fotos_aus_namen(MP, FD, [n])[0]; im = cv2.imread(ph["pfad"], cv2.IMREAD_GRAYSCALE)
        WK = (ph["K"].get("bild") or [2 * ph["K"]["cx"]])[0]; sf = im.shape[1] / float(WK)
        je.append(ER.foto_mass_an_punkt(im, u * sf, v * sf, sf))
    return ER.merkmale(je), je


def main(aus=None):
    d = json.load(open(RUECK)); erg = {}
    pos = {b["name"]: {m["foto"]: m["px"] for m in b["marken"]} for b in d["B"] if b.get("regel_bestanden")}
    neg = {a["stelle"]: a["projektion_px"] for a in d["A"] if not a["ecke"]}
    # weitere Positive mit Handmarken (je >= 3 Fotos): Codex-Marken Traufe R (14.12.), Holdout Schlitzfenster (Agent ecken-peilung-1213, +-3 px)
    pos["traufe_R_codex"] = {m["foto"]: m["markiert_px"] for m in json.load(open(os.path.join(WT, "Doku/projekt/pipeline/ecken_klickseite_1214/marken_R.json")))["R"]["kameras"]}
    pos["schlitzfenster_holdout"] = json.load(open(os.path.join(WT, "Doku/projekt/pipeline/ecken_peilung_1213/holdout_marken.json")))["punkte"]["SCHLITZ"]["marken"]
    P = {k: merkmale_stelle(v)[0] for k, v in pos.items()}; N = {k: merkmale_stelle(v)[0] for k, v in neg.items()}
    sp = {k: ER.score(m) for k, m in P.items()}; sn = {k: ER.score(m) for k, m in N.items()}
    lp, ln = list(sp.values()), list(sn.values()); loo = ER.leave_one_out(lp, ln)
    erg["A_ecke_ja_nein"] = dict(n_pos=len(lp), n_neg=len(ln), auc=ER.auc(lp, ln), loo=dict(treffer_pos=loo["treffer_pos"], treffer_neg=loo["treffer_neg"]),
                                 loo_fehler=[(a, i, round(w, 3), round(t, 3)) for a, i, w, t in loo["fehler"]], schwelle_alle=ER.schwelle_waehlen(lp, ln),
                                 score_pos={k: round(v, 3) for k, v in sp.items()}, score_neg={k: round(v, 3) for k, v in sn.items()},
                                 median_pos=dict(zweit=float(np.median([m["zweit_med"] for m in P.values()])), staerke=float(np.median([m["staerke_med"] for m in P.values()]))),
                                 median_neg=dict(zweit=float(np.median([m["zweit_med"] for m in N.values()])), staerke=float(np.median([m["staerke_med"] for m in N.values()]))))
    kp = json.load(open(KANTEN)); wahr = {"R": 2}  # R: Kandidat 2 = Codex-Marken (marken_R.json, triangulierte Ecke); L/B: keine Wahrheit
    erg["B_kandidatenwahl"] = {}
    for e, v in kp["ecken"].items():
        smax = max((k.get("stimmen") or 0) for k in v["kandidaten"]) or None
        ms = [ER.aus_kantenpruefung(k, smax) for k in v["kandidaten"]]; r = ER.richte(ms)
        erg["B_kandidatenwahl"][e] = dict(entscheid=r["entscheid"], gewaehlt_kandidat=None if r["gewaehlt"] is None else r["gewaehlt"] + 1, bester_kandidat=r["bester"] + 1, marge=r["marge"],
                                          konfidenz=r["konfidenz"], grund=r["grund"], scores=r["scores"], wahrheit_kandidat=wahr.get(e))
    print(json.dumps(erg, indent=1, ensure_ascii=False))
    if aus: json.dump(erg, open(aus, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--aus", default=None); sys.exit(main(ap.parse_args().aus))
