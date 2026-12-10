"""S04e Zusatz (nur messen, Cache): Fotokanten-DICHTE im Bildbereich je Ort = Wahrscheinlichkeit, dass ein beliebiger Pixel innerhalb kt_tol einer
Fotokante (beliebige Richtung bzw. Richtungsklasse +-1 gemittelt) liegt. Bezug fuer das Zufallsniveau (Ort 8 0,30 vs Ort 4 0,20).
Bereich: Ort 8 = Stockkasten (BOX_BRUNNEN) und Ort-8-Kasten; Ort 4 = Kontrollkasten b4 und Ort-4-Kasten; ohne Stoerer/Himmel."""
import sys, os, json, pickle
_s = open("/media/oem/rcdaten/tmp/s04e_pose/messen_e.py").read().split("\nimport pickle\nCACHE")[0]
exec(compile(_s, "/media/oem/rcdaten/tmp/s04e_pose/messen_e.py", "exec"))
infos = pickle.load(open(os.path.join(AUS_, "infos_o8_o4.pkl"), "rb"))
Q = np.asarray(O["b4"][0]["punkte_kante"], float); B4 = (Q.min(0) - 0.2, Q.max(0) + 0.2)
out = {}
for name, o, B in (("ort8", "o8", BOX_BRUNNEN), ("ort4_kontrolle", "o4", B4)):
    io = ort_io(infos, O[o]["kameras"], O[o]["kasten"]); r = {"kasten_klein": [], "kasten_ort": [], "richtung_klein": []}
    for nr, inf in io.items():
        st = stoermaske(inf); tol = float(inf.get("kt_tol") or AF.KT_TOL_PX); kb = inf["kt"]["bin"]
        nah = cv2.distanceTransform((~(kb > 0)).astype(np.uint8), cv2.DIST_L2, 5) <= tol
        nb = AF._kt_nah(inf, tol); rich = np.mean(np.stack(nb), 0)          # Anteil der 8 Richtungsklassen mit Treffer je Pixel
        for key, BB in (("kasten_klein", B), ("kasten_ort", (np.asarray(O[o]["kasten"][0]), np.asarray(O[o]["kasten"][1])))):
            m = kasten_maske(inf, BB) & ~st & np.isfinite(inf["tiefe"].astype(np.float32)) if key == "kasten_ort" else kasten_maske(inf, BB) & ~st
            if m.sum() < 200: continue
            r[key].append(float(nah[m].mean()))
            if key == "kasten_klein": r["richtung_klein"].append(float(rich[m].mean()))
    out[name] = {k: verteilung(v) for k, v in r.items()}
    print(name, json.dumps(out[name]), flush=True)
json.dump(out, open(os.path.join(AUS_, "dichte_e3.json"), "w"), indent=1)
