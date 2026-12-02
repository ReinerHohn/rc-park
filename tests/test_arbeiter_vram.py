"""02.12.2026: arbeiter_zahl('auto') darf nie mehr VRAM einplanen, als frei/gebucht ist (Kette 1201g: 4 Kinder x ~1,9 GB auf 8,19 GB = Selbstblockade, 0 Teile beurteilt)."""
import os, sys, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import teil_fotoform as TF
echt = subprocess.run
def fake(mib):
    class R: stdout = f"{mib}\n"
    return lambda *a, **k: R()
fehler = []
for frei in (4000, 6000, 7400, 7700):
    for gebucht in (None, "6500"):
        subprocess.run = fake(frei)
        if gebucht: os.environ["RCPARK_GPU_MB"] = gebucht
        else: os.environ.pop("RCPARK_GPU_MB", None)
        n = TF.arbeiter_zahl("auto"); deckel = min(frei, float(gebucht)) if gebucht else frei
        if n > 1 and n * 1900 + 500 > deckel: fehler.append(f"frei {frei} gebucht {gebucht}: {n} Arbeiter x 1900 MB + 500 > {deckel}")
subprocess.run = echt
if fehler: print("FEHLER:\n" + "\n".join(fehler)); sys.exit(1)
print("OK arbeiter_zahl plant nie mehr VRAM als verfuegbar")
