import subprocess, os, concurrent.futures as cf
W = "/home/oem/git/rc-park/.claude/worktrees/agent-ac410237820145112"
K = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261214_084218/repo"
OBJ = K + "/modelle/schwabentor-1122/objekt.json"; FOT = K + "/daten/schwabentor-1122/fotos"
S = "/tmp/claude-29999/s/679559159377/scratchpad/sweep"; os.makedirs(S, exist_ok=True)
jobs = [(x, n) for x in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7) for n in (24, 60)]
def lauf(j):
    x, n = j; out = f"{S}/L_x{x:.1f}_{n}.json"
    r = subprocess.run(["nice", "-n", "15", W + "/tools/py", W + "/tools/ecken_peilung.py", OBJ, "--fotos", FOT, "--aus", out, "--punkt", str(x), "21.283", "11.9",
                        "--radius", "0.6", "--radius_z", "0.5", "--max_fotos", str(n)], capture_output=True, text=True, cwd=W)
    return x, n, r.returncode
with cf.ThreadPoolExecutor(4) as ex:
    for r in ex.map(lauf, jobs): print(*r, flush=True)
