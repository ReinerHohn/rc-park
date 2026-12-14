import json, glob, os, sys, numpy as np
sys.path.insert(0, "/home/oem/git/rc-park/.claude/worktrees/agent-ac410237820145112/tools")
import tor_meter as TM
S = "/tmp/claude-29999/s/679559159377/scratchpad"
K = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261214_084218/repo/modelle/schwabentor-1122/messprotokoll"


def kcam(name):
    c = glob.glob(f"{K}/K-{name}.json") or glob.glob(f"{K}/K-*{name}*.json")
    import fassade_ein_foto as FE
    return FE.kamera(c[0]) if c else None


def meter(o):
    if not o.get("punkt") or not o.get("fotos"): return None
    Ks, px = [], []
    for f in o["fotos"]:
        k = kcam(f["foto"])
        if k: Ks.append(k); px.append(f["reproj_px"])
    if not Ks: return None
    m, d, _ = TM.meter_median(Ks, o["punkt"], px); return round(m, 3), round(d, 1)


rows = []
for f in sorted(glob.glob(S + "/out/*.json")) + sorted(glob.glob(S + "/sweep/*.json")):
    b = os.path.basename(f)[:-5]
    if b.startswith("stellen"): continue
    o = json.load(open(f))
    if not isinstance(o, dict): continue
    z = o.get("zufall") or {}; p = o.get("punkt")
    rows.append(dict(id=("sweep_" if "sweep" in f else "") + b, gueltig=bool(o["gueltig"]), n=o.get("n_fotos"), z=z.get("z"), erw=z.get("erwartet"), punkt=p and [round(x, 3) for x in p],
                     rest_m=meter(o), grund=(o.get("grund") or "")[:60], spreiz=o.get("spreizung_grad")))
json.dump(rows, open(S + "/tabelle.json", "w"), indent=1)
for r in rows: print(r["id"], "OK" if r["gueltig"] else "UNGUELTIG", "n", r["n"], "z", r["z"], "erw", r["erw"], r["punkt"], "rest_m/dist", r["rest_m"], "|", r["grund"])
