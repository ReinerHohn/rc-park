#!/usr/bin/env python3
"""Test tools/speicher_profil.py (22.11.2026): Proben den Stufen eines Kettenlogs zuordnen (auch ueber Mitternacht), Spitze je Stufe, Probe am eigenen cgroup.
Aufruf: python3 -I tools/test_speicher_profil.py  (rc 0 = ok, < 2 s)"""
import os, sys, time, tempfile, shutil, csv
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import speicher_profil as SP
t = tempfile.mkdtemp(prefix="sprof_"); log = os.path.join(t, "k.log"); cs = os.path.join(t, "p.csv")
open(log, "w").write("[23:59:50] sfm: python x\n    rc 0\n[00:00:10] tor_gps: python y\nirgendwas\n[00:00:30] fassaden_kette: python z\n")
os.utime(log, (time.mktime(time.strptime("2026-11-23 00:01:00", "%Y-%m-%d %H:%M:%S")),) * 2)
S = SP.stufen_aus_log(log)
assert [n for _, n in S] == ["sfm", "tor_gps", "fassaden_kette"] and S[1][0] - S[0][0] == 20 and S[2][0] - S[1][0] == 20, S
t0 = S[0][0]
with open(cs, "w", newline="") as f:
    w = csv.DictWriter(f, SP.SPALTEN); w.writeheader()
    for dt, anon, v in ((0, 100, 0), (5, 3000, 500), (15, 2000, 0), (25, 400, 0), (42, 9000, 2200), (45, 8000, 0)):
        w.writerow(dict({k: 0 for k in SP.SPALTEN}, t=t0 + dt, anon_mb=anon, cur_mb=anon + 50, vram_job_mb=v, avail_mb=10000 - anon))
E = SP.stufen(cs, log)
assert E["sfm"]["anon_max"] == 3000 and E["sfm"]["vram_job_max"] == 500 and E["tor_gps"]["anon_max"] == 400 and E["fassaden_kette"]["anon_max"] == 9000 and E["fassaden_kette"]["avail_min"] == 1000, E
cg = "/sys/fs/cgroup" + open("/proc/self/cgroup").read().strip().split("::", 1)[1]
p = SP.probe(cg, nvsmi="/bin/false"); assert p["cur_mb"] > 0 and p["n_proz"] >= 1 and p["avail_mb"] > 0, p
shutil.rmtree(t); print("ok speicher_profil")
