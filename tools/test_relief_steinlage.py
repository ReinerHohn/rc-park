#!/usr/bin/env python3
"""Test Planschritt P-S Klasse B (16.12.2026): Fotoraster einer Reliefschicht darf vom Bau nicht verschluckt werden.

Befund (Abdeckungsmessung 16.12., Doku/projekt/wolke-wandbild/relief_abdeckung_v3_gegen_kette.md): <w>_mono_q_kb_kg.npz traegt ein volles Quaderraster aus dem
Wandbild (79-100 % Steine, Rillen 0,8/0,4 mm H0), im STL der Kette 161602 kam es an w01 z 2-9 kaum an (Hochpass-Korrelation 0,19), an w05 mit halber Streuung.
Mechanismus (gemessen 16.12.): relief_einsatz.koerper(stein_max) kappt das Hoehenbild auf putz_niveau_m +- stein_max (0,07 m). In den Mono-Schichten liegt das
Putzniveau (3-6 % der Zellen) 5-12 cm VOR der Steinlage (64-82 % der Zellen) -> w01 79 % der Steinzellen auf eine Ebene geklemmt, Rillen weg.
Klasse: Bezugshoehe einer Kappung aus einer Minderheitsflaeche. Fix: relief_einsatz.kappung_mitte - Steinlage (Median der stein_id-Zellen), wenn
Stein die Schicht traegt (mehr Steinzellen als Putzzellen), sonst Putzniveau wie bisher.

  A Echte Kettendaten kurz_20261216_161602 (w01/w03/w05/w07 mono_q_kb_kg): gekappte Schicht behaelt im Feld z 2-9 m >= 80 % der Hochpass-Streuung
    der Steinzellen und Korrelation >= 0,85 zur ungekappten Schicht (vorher 31-58 % der Streuung, Korrelation 0,50-0,85; nachher 82-89 %, 0,90-0,96 -
    der Rest sind Zellen > stein_max vor/hinter der Steinlage = Bauteile, die gewollt gekappt bleiben). Ohne Kettendaten: uebersprungen (gemeldet).
  B Synthetisch: Steinraster (80 %) auf +0,01, Putz (5 %) auf +0,13 -> Mitte = Steinlage; reine Putzwand (kein stein_id) -> Mitte = Putzniveau (alter Stand).
  C Gegenprobe Bauteil: ein 0,5 m tiefer Ausreisser in der Steinschicht wird weiter gekappt (stein_max bleibt wirksam).
  D Bau: relief_einsatz.koerper(stein_max) auf der synthetischen Schicht - die Rillen stehen im Koerper (Zellraster, Hoehe der Oberflaeche je Spalte).
rc 0 = alles bestanden."""
import os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import relief_einsatz as RE

F = 0
LAUF = os.environ.get("RCPARK_TEST_LAUF_161602", "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602/repo/modelle/schwabentor-1122/relief")
SM = 0.8 * 87 / 1000.0


def pruef(ok, text):
    global F
    print(("OK   " if ok else "FEHL ") + text); F += 0 if ok else 1


def mitte(Z, rel, mz):
    if hasattr(RE, "kappung_mitte"): return RE.kappung_mitte(Z, rel, mz)
    return float(Z["putz_niveau_m"]), "putzniveau (alter Stand: relief_einsatz.kappung_mitte fehlt)"   # Messung des alten Codes


def gekappt(Z, rel):
    mz = np.isfinite(rel) & (rel != 0.0); c, _ = mitte(Z, rel, mz)
    return np.where(mz, np.clip(rel, c - SM, c + SM), rel)


def hochpass(x, band):
    from scipy.ndimage import uniform_filter
    return (x - uniform_filter(x, 15))[band][:, 5:-5]


# A echte Kettendaten
if os.path.isdir(LAUF):
    for w in ("w01", "w03", "w05", "w07"):
        p = os.path.join(LAUF, w + "_mono_q_kb_kg.npz")
        if not os.path.exists(p): pruef(False, f"A {w}: {p} fehlt"); continue
        Z = np.load(p); rel = Z["rel"].astype(np.float64); H = rel.shape[0]; px = float(Z["px"]); z0 = float(Z["z0"])
        zc = z0 + (H - 1 - np.arange(H) + 0.5) * px; band = (zc >= 2) & (zc <= 9); st = (Z["stein_id"] > 0)[band][:, 5:-5]
        r = hochpass(rel, band); h = hochpass(gekappt(Z, rel), band)
        s0, s1, c = r[st].std(), h[st].std(), np.corrcoef(r[st], h[st])[0, 1]
        pruef(s1 >= 0.8 * s0 and c >= 0.85, f"A {w} z 2-9: Hochpass-Streuung der Steinzellen {s1 * 100:.2f} von {s0 * 100:.2f} cm, Korrelation {c:.2f} (Soll >= 80 %, >= 0,85)")
else:
    print(f"UEBERSPRUNGEN A: Kettendaten {LAUF} nicht da")

# B synthetisch
H, W = 200, 150; rng = np.random.default_rng(0)
rel = np.full((H, W), 0.01); sid = np.zeros((H, W), np.int32); putz = np.zeros((H, W), bool)
for i in range(0, H, 20):
    for j in range(0, W, 30): sid[i:i + 18, j:j + 28] = 1 + i * 10 + j
rel[sid == 0] = -0.025                                                   # Stirn +0,01 (0 = keine Daten), Rillen 3,5 cm dahinter
putz[:10, :] = True; sid[:10, :] = 0; rel[:10, :] = 0.13                 # 5 % Putz, 12 cm vor der Steinlage
Z = dict(rel=rel, stein_id=sid, putz=putz, putz_niveau_m=np.float64(0.13))
class _Z(dict):
    files = property(lambda s: list(s.keys()))
Zs = _Z(Z); mz = rel != 0
c, q = mitte(Zs, rel, mz)
pruef(abs(c - 0.01) < 0.005 and q == "steinlage", f"B Steinschicht: Mitte {c:+.3f} ({q}), Soll Steinlage +0,010")
Zp = _Z(dict(rel=rel, putz=putz, putz_niveau_m=np.float64(0.13))); c2, q2 = mitte(Zp, rel, mz)
pruef(abs(c2 - 0.13) < 1e-9 and q2.startswith("putzniveau"), f"B ohne Steinraster: Mitte {c2:+.3f} ({q2}), Soll Putzniveau (alter Stand)")
g = gekappt(Zs, rel); rille = (sid == 0) & ~putz
pruef(np.allclose(g[rille], -0.025) and np.allclose(g[sid > 0], 0.01), "B Rillen und Stirnflaechen bleiben ungekappt")

# C Gegenprobe Bauteil
rel2 = rel.copy(); rel2[100:110, 50:60] = -0.5; g2 = gekappt(_Z(dict(Z, rel=rel2)), rel2)
pruef(np.isclose(g2[105, 55], 0.01 - SM), f"C Ausreisser -0,5 m weiter gekappt auf {g2[105, 55]:+.3f} (stein_max wirksam)")

# D Bau: Rillen im Koerper (Zellraster)
try:
    import tempfile
    d = tempfile.mkdtemp(); f = os.path.join(d, "s.npz")
    np.savez(f, rel=rel.astype(np.float32), stein_id=sid, putz=putz, putz_niveau_m=0.13, a=np.array([0.0, 0.0, 0.0]), t=np.array([1.0, 0.0, 0.0]), n=np.array([0.0, -1.0, 0.0]),
             u0=0.0, z0=0.0, px=0.02, trend_je_m=np.array([0.0, 0.0]), ebene_abstand_m=0.0)
    m = RE.koerper(f, tiefe=0.4, flaeche=0.0, stein_max=SM, kontur=False, rand_auslauf=False)
    V = np.asarray(m.to_mesh().vert_properties)[:, :3]; front = -V[:, 1]           # Abstand nach aussen (n = -y); Rueckwand bei -tiefe ausgenommen
    zmid = (V[:, 2] > 0.5) & (V[:, 2] < 3.5) & (front > -0.3); hub = np.percentile(front[zmid], 95) - np.percentile(front[zmid], 5)
    pruef(hub >= 0.03, f"D Bau: Hub der Oberflaeche im Steinfeld {hub * 100:.1f} cm (Soll >= 3 cm = Rillentiefe 3,5 cm)")
except Exception as e:
    pruef(False, f"D Bau: {type(e).__name__}: {e}")

print("ERGEBNIS:", "alle bestanden" if F == 0 else f"{F} FEHLER")
sys.exit(1 if F else 0)
