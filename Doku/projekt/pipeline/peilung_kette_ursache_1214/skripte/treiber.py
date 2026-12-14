import json, subprocess, os, sys, concurrent.futures as cf
W = "/home/oem/git/rc-park/.claude/worktrees/agent-ac410237820145112"
K = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261214_084218/repo"
OBJ = K + "/modelle/schwabentor-1122/objekt.json"
HYP = {"kette": K + "/modelle/schwabentor-1122/audit/anschlussdach.json", "echt13": "/media/oem/rcdaten/tmp/anschlussdach_1213/echt13/anschlussdach.json"}
FOT = K + "/daten/schwabentor-1122/fotos"
S = "/tmp/claude-29999/s/679559159377/scratchpad/out"
os.makedirs(S, exist_ok=True)
jobs = []
for h in HYP:
    for n in (24, 60):
        for e in "LRB":
            jobs.append((f"{h}_{n}_{e}", ["--hypothese", HYP[h], "--ecke", e, "--max_fotos", str(n)]))
st = json.load(open("/media/oem/rcdaten/tmp/ecken_zufall_1213/stellen.json"))["stellen"]
nul = [x for x in st if x["id"].startswith("null_") and x["id"] != "null_rot_alt"][:3]
for x in nul:
    for n in (24, 60):
        z = x["zentrum"]
        jobs.append((f"{x['id']}_{n}", ["--punkt", *map(str, z), "--radius", str(x["rh"]), "--radius_z", str(x["rv"]), "--max_fotos", str(n)]))


def lauf(j):
    name, a = j
    out = f"{S}/{name}.json"
    if os.path.exists(out): return name, "vorhanden"
    r = subprocess.run(["nice", "-n", "15", W + "/tools/py", W + "/tools/ecken_peilung.py", OBJ, "--fotos", FOT, "--aus", out] + a, capture_output=True, text=True, cwd=W)
    open(f"{S}/{name}.log", "w").write(r.stdout + r.stderr)
    return name, r.returncode

with cf.ThreadPoolExecutor(4) as ex:
    for name, rc in ex.map(lauf, jobs): print(name, rc, flush=True)
