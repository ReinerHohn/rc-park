"""Test speicher_bomben.py (01.12.2026): (1) OOM-Parser erkennt die Bombe von 1201q (ein Prozess 8,2 GB RAM + 14,9 GB Swap bei 15,3 GB RAM) und nicht einen Fall mit vielen kleinen Verbrauchern;
(2) statischer Scan findet die lazy Schleife (Muster der alten bauteile.hohlraum) und nicht die ausgewertete Fassung; (3) der Code enthaelt keine HOCH-Verdachtsstelle mehr."""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import speicher_bomben as SB

K = "Dez 01 14:18:31 michaeld-i7 kernel: "
def tab(pid, rss_mb, swap_mb, name): return K + "[%7d]     0 %7d  3000000 %8d %8d 0 0 100000 %8d 200 %s" % (pid, pid, rss_mb * 256, rss_mb * 256, swap_mb * 256, name)
def log(zeilen, swap_frei=0): return "\n".join([K + "nvidia-powerd invoked oom-killer: gfp_mask=0x140cca, order=0, oom_score_adj=0"] + zeilen + [K + "Free swap  = %dkB" % swap_frei,
    K + "oom-kill:constraint=CONSTRAINT_NONE,nodemask=(null),cpuset=x,mems_allowed=0,global_oom,task_memcg=/user.slice/a/rcpark-kurzkette-x.service,task=python,pid=1,uid=1",
    K + "Out of memory: Killed process 18734 (python) total-vm:27945416kB, anon-rss:8595900kB, file-rss:1320kB, shmem-rss:0kB, UID:1 pgtables:48128kB oom_score_adj:200"])

ev = SB.oom_ereignisse(log([tab(18734, 8395, 15249, "python"), tab(4013, 280, 0, "claude"), tab(2362, 48, 40, "cinnamon")]), ram_kb=15 * 1048576)
assert len(ev) == 1 and ev[0]["bombe"] and ev[0]["groesster"]["name"] == "python" and 22 < ev[0]["groesster"]["gesamt_gb"] < 24, ev
assert ev[0]["swap_frei_kb"] == 0 and ev[0]["memcg"].endswith("rcpark-kurzkette-x.service") and "SPEICHER-BOMBE" in SB.beschreibung(ev[0])
ev2 = SB.oom_ereignisse(log([tab(1, 3000, 1000, "python"), tab(2, 3000, 1000, "colmap"), tab(3, 3000, 1000, "chrome"), tab(4, 2000, 500, "claude")]), ram_kb=15 * 1048576)
assert len(ev2) == 1 and not ev2[0]["bombe"] and "viele Verbraucher" in SB.beschreibung(ev2[0]), ev2

ALT = "import manifold3d\nfor dx, dy in ((1, 0), (0, 1)):\n    v = v ^ koerper.translate((dx, dy, 0.0))\n"
NEU = "import manifold3d\nfor dx, dy in ((1, 0), (0, 1)):\n    v = v ^ koerper.translate((dx, dy, 0.0)); v.num_tri()\n"
assert [x[4] for x in SB.verdacht_in_quelle(ALT)] == ["HOCH"], SB.verdacht_in_quelle(ALT)
assert SB.verdacht_in_quelle(NEU) == []
r = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "speicher_bomben.py"), "statisch"], capture_output=True, text=True)
assert r.returncode == 0, "HOCH-Verdacht im Code: " + r.stdout[-400:]
print("test_speicher_bomben ok")

import speicher_wache as SW
st = "Name:\tpython\nVmRSS:\t 8595900 kB\nVmSwap:\t15600000 kB\n"
assert SW.prozess_gesamt_kb(st) == ("python", 8595900 + 15600000)
R = 15 * 1048576
assert SW.pruefen({1: ("python", 24 * 1048576)}, R, 8 * 1048576, 16 * 1048576)[0].startswith("SPEICHER-BOMBE")
assert SW.pruefen({1: ("python", 6 * 1048576)}, R, 8 * 1048576, 16 * 1048576) == []
assert SW.pruefen({1: ("python", 6 * 1048576)}, R, 1 * 1048576, 16 * 1048576)[0].startswith("SPEICHERDRUCK")
print("test_speicher_wache ok")

import types, tempfile, json, numpy as np, ram_profil as RP
mod = types.ModuleType("dummy_rp")
def gross(): a = np.ones(400 * 1024 * 1024 // 8); a.sum(); return 1      # 400 MB, wirklich beschrieben
def klein(): return 2
for f in (gross, klein): f.__module__ = "dummy_rp"; setattr(mod, f.__name__, f)
with tempfile.TemporaryDirectory() as td:
    d = os.path.join(td, "p.json"); daten = RP.einhaengen(mod, schwelle_mb=200, datei=d)
    assert mod.gross() == 1 and mod.klein() == 2
    assert "gross" in daten and daten["gross"]["delta_mb"] >= 300 and "klein" not in daten, daten
    mod._ram_profil_schreiben()
    assert json.load(open(d))["aufrufe"][0]["name"] == "gross"
print("test_ram_profil ok")
