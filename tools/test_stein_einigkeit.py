#!/usr/bin/env python3
"""test_stein_einigkeit.py - Steinurteil und Fugen aus MEHRFOTO-EINIGKEIT (steine_aus_foto.mehrfoto_urteil), 12.12.2026, Befund BL4 (Buckelquader Sockel).

ANLASS: Schwabentor Sued w06 / Nord w02 - Buckelquader ueber dem Torbogen im Foto klar sichtbar, das Schichttor (durchlaufende Lagerfugen 25-70 cm in EINEM Foto)
fand 0 tragende Lagerfugen (Fugen springen +-5..8 cm, rauhe Stirnflaechen heben die Rauschschwelle auf 14 Grauwerte, Fotos zweier Standorte 3-4 cm versetzt)
-> 'kein Quader' -> Steinzone glatt (steinzone_tor rc 5). Echte Wandbilder aus der Kurzkette kurz_20261212_152822 unter tools/testdaten/stein_einigkeit_*.npz.
Proben:
  a  w06 Steinzone (3 Fotos dreier Standorte) und w02 z 0-10 (Fotos der ganzen Wand) -> Stein, Steine >= 10
  b  Gegenproben -> KEIN Stein: w06 Putz mit Wandgemaelde/Fenstergewaenden (z 12-25), w06 Uhr (z 25-34), Kaufhaus Hauptfassade roter Putz (auch mit nur 2 Fotos
     verlangt - die Einigkeit allein darf es nicht als Stein sehen), synthetischer Putz (Rauschen)
  c  Oeffnung (Durchfahrt): keine Steine/Fugen innerhalb der Oeffnungsmaske
  d  Schaerfe: das verwackelte Serienbild 113939 ist unschaerfer als 113937 vom selben Standort (Fotowahl je Standort)
  e  Fotos uneinig (eins um 25 cm verschoben) -> kein Stein (nicht bauen)
  f  Fotoreihenfolge umgekehrt -> gleiches Urteil, gleiche Steine (Nullpaar-Klasse 'reihenfolge')
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_stein_einigkeit.py   (rc 0 = ok; ~1-2 min, GPU wenn frei)"""
import os, sys, time, numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
TD = os.path.join(HIER, "testdaten")
F = []


def pruef(ok, text):
    print(("    ok    " if ok else "    FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def laden(name):
    Z = np.load(os.path.join(TD, name)); h, w = [int(v) for v in Z["form"]]
    oe = np.unpackbits(Z["oeffnung"])[:h * w].reshape(h, w).astype(bool)
    bilder = [cv2.imdecode(Z[f"foto_{k}"], cv2.IMREAD_COLOR) for k in range(len(Z["namen"]))]
    masken = [(b.max(2) > 8) & ~oe for b in bilder]
    return bilder, masken, float(Z["c"]), oe


def main():
    try:
        import steine_aus_foto as SF
        mf = SF.mehrfoto_urteil
    except (ImportError, AttributeError) as e:
        print("FEHLER steine_aus_foto.mehrfoto_urteil fehlt:", e); return 1
    t0 = time.time()
    # a + c
    B, M, c, oe = laden("stein_einigkeit_w06.npz")
    r = mf(B[:3], M[:3], c); print("    w06:", r["grund"])
    pruef(r["stein"] is True and r["steine"] >= 10, f"a w06 Steinzone (3 Standorte) -> Stein mit >= 10 Steinen (ist {r['stein']}, {r.get('steine')} Steine)")
    if "lab" in r:
        drin = int((((r["lab"] > 0) | r["fuge"]) & oe).sum())
        pruef(oe.sum() > 10000 and drin == 0, f"c keine Steine/Fugen in der Oeffnung (Oeffnung {oe.sum() * c * c:.1f} m2, Stein/Fuge darin {drin} Zellen)")
        r2 = mf(B[:3][::-1], M[:3][::-1], c)
        pruef(r2["stein"] == r["stein"] and r2["steine"] == r["steine"] and int((r2["lab"] > 0).sum()) == int((r["lab"] > 0).sum()),
              f"f Fotoreihenfolge umgekehrt -> gleiches Urteil/gleiche Steine ({r2['stein']}, {r2['steine']} vs {r['steine']} Steine)")
    sv = [SF.schaerfe(b, m) for b, m in zip(B, M)]
    pruef(sv[3] < sv[2], f"d Schaerfe verwackelt 113939 {sv[3]:.3f} < 113937 {sv[2]:.3f}")
    B2 = [b.copy() for b in B[:3]]; M2 = [m.copy() for m in M[:3]]; s = int(round(0.25 / c))
    B2[2] = np.roll(B2[2], (s, s), (0, 1)); M2[2] = np.roll(M2[2], (s, s), (0, 1))
    r = mf(B2, M2, c); print("    w06 ein Foto 25 cm verschoben:", r["grund"])
    pruef(r["stein"] is not True, f"e Fotos uneinig (ein Foto 25 cm daneben) -> kein Stein (ist {r['stein']})")
    B, M, c, _ = laden("stein_einigkeit_w02.npz")
    r = mf(B, M, c); print("    w02:", r["grund"])
    pruef(r["stein"] is True and r["steine"] >= 10, f"a w02 z 0-10 -> Stein mit >= 10 Steinen (ist {r['stein']}, {r.get('steine')} Steine)")
    # b
    for name, mn, text in (("stein_einigkeit_putz_w06.npz", 3, "w06 Putz mit Wandgemaelde/Fenstergewaenden"), ("stein_einigkeit_uhr_w06.npz", 3, "w06 Uhr"),
                           ("stein_einigkeit_kaufhaus_w04.npz", 2, "Kaufhaus Hauptfassade (roter Putz, 2 Fotos)")):
        B, M, c, _ = laden(name); r = mf(B, M, c, min_fotos=mn); print(f"    {text}:", r["grund"])
        pruef(r["stein"] is not True, f"b {text} -> kein Stein (ist {r['stein']})")
    rng = np.random.default_rng(3); g = cv2.GaussianBlur(rng.normal(0, 1, (400, 400)).astype(np.float32), (0, 0), 20.0); g = (200 + 6 * g / g.std()).astype(np.float32)
    B = [np.clip(g[..., None] + rng.normal(0, 3, (400, 400, 3)), 0, 255).astype(np.uint8) for _ in range(3)]; M = [np.ones((400, 400), bool)] * 3
    r = mf(B, M, 0.01); print("    synthetischer Putz:", r["grund"])
    pruef(r["stein"] is not True, f"b synthetischer Putz (Flecken 6 Grauwerte/20 cm + Rauschen je Foto, 3 Fotos) -> kein Stein (ist {r['stein']})")
    # GRENZE (bekannt, kein Fehler): ein GEMALTES Muster mit Steinkontrast im Steinmassstab (Wolken 25 Grauwerte, 6 cm) liegt wie Mauerwerk in der Ebene und ist
    # fuer die Kanten-Einigkeit Stein - Wandgemaelde/Uhr scheitern an der Steindeckung, ein steinartiges Gemaelde nicht. Wird nur gemeldet.
    g = cv2.GaussianBlur(rng.normal(0, 1, (400, 400)).astype(np.float32), (0, 0), 6.0); g = (200 + 25 * g / g.std()).astype(np.float32)
    B = [np.clip(g[..., None] + rng.normal(0, 3, (400, 400, 3)), 0, 255).astype(np.uint8) for _ in range(3)]
    print(f"    GRENZE gemaltes Steinmuster (Wolken 25 Grauwerte/6 cm): Urteil {mf(B, M, 0.01)['stein']} (erwartet True = nicht unterscheidbar, nur Meldung)")
    print(f"    ({time.time() - t0:.0f} s)")
    print("\n".join("FEHLER " + x for x in F) if F else "test_stein_einigkeit ok"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
