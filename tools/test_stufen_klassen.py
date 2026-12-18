#!/usr/bin/env python3
"""test_stufen_klassen.py - Klassentabelle je Stufe (tools/stufen_klassen.py, P-O 16.12.2026): Code-Klasse (beides/nur_gpu/nur_cpu, auch ueber Importe),
Messfenster je Stufe (Mittel GPU/Kerne, Spitze VRAM, ohne Probe = None), Beleg aus laufzeit-gpu.md. Synthetisch, ohne GPU, < 5 s. rc 0 = gut."""
import os, sys, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stufen_klassen as SK
F = []
def pruef(ok, t):
    print(("ok   " if ok else "FEHLT") + " " + t)
    if not ok: F.append(t)
d = tempfile.mkdtemp(prefix="test_sk_")
try:
    open(os.path.join(d, "a.py"), "w").write("import hilfe\nx = 1\n")
    open(os.path.join(d, "hilfe.py"), "w").write("import torch\ndev = 'cuda'\nS = os.environ.get('RCPARK_HILFE_GPU')\n")
    open(os.path.join(d, "b.py"), "w").write("import torch\nt = torch.zeros(3).cuda()\n")
    open(os.path.join(d, "c.py"), "w").write("import numpy as np\n")
    pruef(SK.code_klasse("a.py", d)[0] == "beides", f"GPU-Kern mit Schalter im importierten Modul -> beides ({SK.code_klasse('a.py', d)})")
    pruef(SK.code_klasse("b.py", d)[0] == "nur_gpu", "CUDA ohne CPU-Weg -> nur_gpu")
    pruef(SK.code_klasse("c.py", d)[0] == "nur_cpu", "kein GPU-Code -> nur_cpu")
    st = SK.messen([dict(stufe="x", start=100.0, sekunden=20.0), dict(stufe="y", start=200.0, sekunden=5.0)],
                   [dict(t=105, gpu=10.0, kerne=2.0, vram_kette_mb=500), dict(t=115, gpu=0.0, kerne=4.0, vram_kette_mb=100), dict(t=150, gpu=99.0)])
    pruef(st[0]["gpu"] == 5.0 and st[0]["kerne"] == 3.0 and st[0]["vram_kette_mb"] == 500 and st[0]["gpu_genutzt"] is True, f"Fenster x: Mittel/Spitze ({st[0]})")
    pruef(st[1]["proben"] == 0 and st[1]["gpu_genutzt"] is None, "Stufe ohne Probe = ungemessen (None), nicht 'ohne GPU'")
    doku = os.path.join(d, "l.md"); open(doku, "w").write("- rund_umriss: NICHT portiert\n- anderes\n")
    pruef(SK.beleg_doku(["rund_umriss"], doku)[0].startswith("laufzeit-gpu.md:1:"), "Beleg = Zeile aus laufzeit-gpu.md")
    pruef(SK.werkzeuge(["py", "-I", "tools/x.py", "a.json"]) == ["x.py"], "Werkzeug aus dem Befehl")
finally: shutil.rmtree(d)
print(f"test_stufen_klassen: {len(F)} Fehler"); sys.exit(1 if F else 0)
