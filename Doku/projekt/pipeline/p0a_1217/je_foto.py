"""Foto-F1 je Foto der Zone fenster_tuer_f04 fuer mehrere STL (gleicher Fotosatz = Bestand-Fotos), gepaart. Aufruf (cwd Haupt-Checkout): je_foto.py TAG=STL ..."""
import sys, os, json
sys.path.insert(0, "/home/oem/git/rc-park/tools")
import teil_fotoform as TF, bestand_tor as BT
A = "/media/oem/rcdaten/tmp/p0a_f04"
B = json.load(open("/home/oem/git/rc-park/.claude/worktrees/agent-abb2090b6773954ae/modelle/schwabentor-1122/bestand/bestand.json"))
z = "fenster_tuer_f04"; best = B["zonen"][z]["f1"]; fotos = sorted(best)
print("Bestand", {f[-14:]: best[f] for f in fotos})
erg = {}
for x in sys.argv[1:]:
    n, p = x.split("=", 1); td = f"{A}/teile_{n}"
    arg = ["modelle/schwabentor-1122/objekt.json", "--teile_dir", td, "--nur", z, "--fotos", ",".join(fotos), "--stl", p]
    M = TF.main(arg); v = BT.zonen_f1(M, {z}).get(z, {}); erg[n] = v
    print("ERG", n, json.dumps({f[-14:]: round(float(s), 3) for f, s in v.items()}))
json.dump(erg, open(f"{A}/je_foto.json", "w"), indent=1)
for n, v in erg.items():
    gem = [f for f in fotos if f in v and all(f in w for w in erg.values())]
    import numpy as np
    print("GEPAART", n, "n", len(gem), "F1", round(float(np.mean([v[f] for f in gem])), 4), "Bestand", round(float(np.mean([best[f] for f in gem])), 4))
