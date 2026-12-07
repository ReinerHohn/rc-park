#!/usr/bin/env python3
"""test_aenderung_foto_tor.py - Abstimmung des Aenderungs-Tors (tools/aenderung_foto_tor.py, Befund TOR124 Vordach flach, 07.12.2026).
Prueft die reine Abstimmung regionen() mit kuenstlichen Voxel-Laengen je Foto (kein Rendern, keine GPU):
  1. Rueckschritt: 6 Fotos sehen am Vordach-Voxelband nur beim neuen Modell Widerspruch -> genau 1 Region SCHLECHTER.
  2. Detail-Umbau (Uhrziffern-Fall): je Foto Voxel A schlechter, Nachbarvoxel B gleich viel besser -> netto 0 -> KEINE Region.
  3. Verbesserung spiegelbildlich -> Region BESSER, keine SCHLECHTER.
  4. Uneinig (Haelfte der Fotos besser) -> keine Region SCHLECHTER (Zweidrittelmehrheit).
  5. Nullkontrolle: keine Voxel (gleiches STL) -> nichts.
rc 0 = gruen, 1 = FEHLER."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aenderung_foto_tor as T

fehler = []
def pruef(bed, text):
    if not bed: fehler.append(text); print("FEHLER:", text)

L = 4 * T.STIMME_M          # deutlich ueber der Stimmschwelle
band = [(10, 20, z) for z in range(25, 28)]

def foto(nr, vox): return dict(nr=nr, voxel=vox)

# 1 Rueckschritt
F = [foto(f"f{i}", {k: [L, 0.0] for k in band}) for i in range(6)]
R = T.regionen(F); s = [r for r in R if r["urteil"] == "schlechter"]
pruef(len(s) == 1 and s[0]["n_schlechter"] == 6, f"Rueckschritt nicht als 1 Region SCHLECHTER erkannt: {[(r['urteil'], r['n_schlechter']) for r in R]}")

# 2 Detail-Umbau: A schlechter, Nachbar B besser, gleich lang
F = [foto(f"f{i}", {(0, 0, 40): [L, 0.0], (1, 0, 40): [0.0, L]}) for i in range(6)]
R = T.regionen(F)
pruef(not R, f"Detail-Umbau (netto 0) meldet Regionen: {[(r['urteil'], r['n_schlechter'], r['n_besser']) for r in R]}")

# 3 Verbesserung
F = [foto(f"f{i}", {k: [0.0, L] for k in band}) for i in range(6)]
R = T.regionen(F)
pruef(any(r["urteil"] == "besser" for r in R) and not any(r["urteil"] == "schlechter" for r in R), "Verbesserung falsch beurteilt")

# 4 uneinig
F = [foto(f"f{i}", {k: ([L, 0.0] if i % 2 else [0.0, L]) for k in band}) for i in range(6)]
R = T.regionen(F)
pruef(not any(r["urteil"] == "schlechter" for r in R), "uneinige Fotos ergeben SCHLECHTER")

# 5 Null
pruef(T.regionen([foto(f"f{i}", {}) for i in range(6)]) == [], "Nullkontrolle nicht leer")

print("GRUEN test_aenderung_foto_tor" if not fehler else f"ROT test_aenderung_foto_tor: {len(fehler)} Fehler")
sys.exit(1 if fehler else 0)
