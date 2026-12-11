"""S04e Gegenprobe 2 (nur messen): faire Zufallskontrolle fuer die Teilmenge 'beste9' - Zufalls-9 nur aus den 19 Kameras MIT Posenwert (20 Seeds),
dazu 'alle19' (ohne die 4 Kameras ohne SIFT-Paar). Gleiche Funktionen wie messen_e.py (exec), Infos aus dem Cache (gleiche STL, gleiche Kameras)."""
import sys, os, json, pickle
_s = open("/media/oem/rcdaten/tmp/s04e_pose/messen_e.py").read().split("\nimport pickle\nCACHE")[0]
exec(compile(_s, "/media/oem/rcdaten/tmp/s04e_pose/messen_e.py", "exec"))
infos = pickle.load(open(os.path.join(AUS_, "infos_o8_o4.pkl"), "rb"))
E = json.load(open(os.path.join(AUS_, "messung_e.json")))["ort8"]; rang = E["rang_sift"]
io = ort_io(infos, O["o8"]["kameras"], O["o8"]["kasten"]); T = {}
T["alle19"] = trenn({n: io[n] for n in rang}, BOX_BRUNNEN)
print("alle19", json.dumps({k: T["alle19"][k] for k in ("V0", "V3g")}), flush=True)
for seed in range(20):
    sub = [str(x) for x in np.random.default_rng(200 + seed).choice(rang, 9, replace=False)]; r = trenn({n: io[n] for n in sub}, BOX_BRUNNEN)
    r["kameras"] = sub; r["posen_median"] = float(np.median([E["je_kamera"][n]["sift"]["median"] for n in sub])); T[f"z19_9_s{seed}"] = r
    print(seed, r["V0"].get("trennschaerfe"), r["V3g"].get("trennschaerfe"), r["V0"].get("punkte"), round(r["posen_median"], 2), flush=True)
json.dump(T, open(os.path.join(AUS_, "messung_e2.json"), "w"), indent=1)
ks = [k for k in T if k.startswith("z19")]
v0 = [T[k]["V0"]["trennschaerfe"] for k in ks]; v3 = [T[k]["V3g"]["trennschaerfe"] for k in ks]; pm = [T[k]["posen_median"] for k in ks]
pu = [T[k]["V0"]["punkte"] for k in ks]
print("Z19_9 V0 median %.3f q90 %.3f max %.3f | V3g median %.3f q90 %.3f max %.3f | corr(posen,V0) %.2f corr(posen,V3g) %.2f corr(punkte,V0) %.2f" % (
    np.median(v0), np.quantile(v0, .9), max(v0), np.median(v3), np.quantile(v3, .9), max(v3), np.corrcoef(pm, v0)[0, 1], np.corrcoef(pm, v3)[0, 1],
    np.corrcoef(pu, v0)[0, 1]), flush=True)
print("MESSUNG FERTIG")
