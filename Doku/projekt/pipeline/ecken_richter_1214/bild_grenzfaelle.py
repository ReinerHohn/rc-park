"""Kontaktbild der Grenzfaelle des Richters: je Stelle ein Ausschnitt um die Marke (1. Foto), Zeile 1 Positive, Zeilen 2-3 die 6 hoechsten Negativen.
Aufruf: tools/py <dies> <kal.json> <aus.jpg>   (kal.json = Ausgabe von tools/ecken_richter_kalibrierung.py --aus)"""
import sys, os, json, cv2, numpy as np
WT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..")); sys.path.insert(0, os.path.join(WT, "tools"))
import ecken_richter_kalibrierung as KAL, ecken_klickseite as KS
kal = json.load(open(sys.argv[1]))["A_ecke_ja_nein"]; d = json.load(open(KAL.RUECK))
pos = {b["name"]: {m["foto"]: m["px"] for m in b["marken"]} for b in d["B"] if b.get("regel_bestanden")}
pos["traufe_R_codex"] = {m["foto"]: m["markiert_px"] for m in json.load(open(os.path.join(WT, "Doku/projekt/pipeline/ecken_klickseite_1214/marken_R.json")))["R"]["kameras"]}
pos["schlitzfenster_holdout"] = json.load(open(os.path.join(WT, "Doku/projekt/pipeline/ecken_peilung_1213/holdout_marken.json")))["punkte"]["SCHLITZ"]["marken"]
neg = {a["stelle"]: a["projektion_px"] for a in d["A"] if not a["ecke"]}
top = sorted(kal["score_neg"], key=lambda k: -kal["score_neg"][k])[:8]


def kachel(name, marken, s):
    f, (u, v) = next(iter(marken.items())); ph = KS.fotos_aus_namen(KAL.MP, KAL.FD, [f])[0]; im = cv2.imread(ph["pfad"])
    sf = im.shape[1] / float((ph["K"].get("bild") or [2 * ph["K"]["cx"]])[0]); cx, cy = int(u * sf), int(v * sf); h = int(80 * sf)
    im = cv2.copyMakeBorder(im, h, h, h, h, cv2.BORDER_CONSTANT); c = cv2.resize(im[cy:cy + 2 * h, cx:cx + 2 * h], (240, 240))
    cv2.circle(c, (120, 120), 14, (0, 0, 255), 1); cv2.putText(c, f"{name[:18]} {s:.2f}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1); return c


r1 = np.hstack([kachel(k, pos[k], kal["score_pos"][k]) for k in kal["score_pos"]])
r2 = np.hstack([kachel(k, neg[k], kal["score_neg"][k]) for k in top[:4]]); r3 = np.hstack([kachel(k, neg[k], kal["score_neg"][k]) for k in top[4:8]])
cv2.imwrite(sys.argv[2], np.vstack([r1, r2, r3]), [cv2.IMWRITE_JPEG_QUALITY, 80])
