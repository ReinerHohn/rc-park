#!/usr/bin/env python3
"""test_wolke_vereinigen_sicht.py - roter Test 'Quellen nur nach Pruefung' in tools/wolke_vereinigen.py (07.12.2026, synthetisch).

Szene aus tools/test_wolke_tiefen_freiraum.szene: Wand + schwebende Phantomplatte 3 m davor, 12 Wand-Kameras + Video-Frames, die das Phantom tragen.
Bezug A = nur Wand. Neue Quelle B (wie Kachelfusion/Video) = Wand + Phantom, Register-Feld 'sicht' = ihre Tiefenkarten.
Erwartet: vereint ohne Phantom (>= 90 % weg), Wand vollstaendig (vereint >= Bezug im Wandbereich), Grund 5 anerkannt (Zellentest nicht rot),
Bericht nennt die Sichtpruefung; Quelle C ohne 'sicht' -> 'ungeprueft' im Bericht; Quelle D mit 'sicht' auf fehlende Tiefenkarten -> NICHT vereint.
Mutation SICHT_AUS = True -> Phantom bleibt (Test waere rot).
"""
import json, os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wolke_vereinigen as WV  # noqa: E402
import wolke_tiefen_freiraum as WTF  # noqa: E402
import test_wolke_tiefen_freiraum as TW  # noqa: E402


def lauf(tmp, bilder, wand, phantom, aus):
    dicht = os.path.join(tmp, "dicht"); os.makedirs(os.path.join(dicht, "stereo", "depth_maps"), exist_ok=True)
    au = os.path.join(tmp, "au.json"); json.dump({"transformation": {"s": 1.0, "rvec": [0, 0, 0], "t": [0, 0, 0]}}, open(au, "w"))
    WTF.bilder_laden = lambda d, a: (bilder, 1.0, np.eye(3), np.zeros(3))          # synthetische Tiefenkarten statt COLMAP-Ordner
    rng = np.random.default_rng(1)
    np.save(os.path.join(tmp, "a.npy"), wand[::2]); np.save(os.path.join(tmp, "b.npy"), np.r_[wand[1::2] + rng.normal(0, 0.002, (len(wand[1::2]), 3)), phantom])
    np.save(os.path.join(tmp, "c.npy"), wand[::3] + 0.001)
    q = [dict(name="A", pfad="a.npy", rahmen="modell"), dict(name="B", pfad="b.npy", rahmen="modell", sicht="dicht@au.json"),
         dict(name="C", pfad="c.npy", rahmen="modell"), dict(name="D", pfad="c.npy", rahmen="modell", sicht="fehlt@au.json")]
    B = WV.vereinigen(q, aus, voxel=0.02, stichprobe=20000, bloecke=20000, basis=tmp, log=lambda s_: None)
    V = np.load(os.path.join(aus, "punkte_modell.npy")); qn = np.load(os.path.join(aus, "vereint_modell.ply.quellen.npy"))
    ph = (V[:, 1] < -1.0).sum() / max(1, len(phantom)); wd = (np.abs(V[:, 1]) < 0.05).sum()
    return B, ph, wd, qn


def main():
    f = 0
    with tempfile.TemporaryDirectory() as tmp:
        wand, phantom, bilder = TW.szene(tmp); phantom = phantom[::25]           # Phantom ~2 % der Quelle (echt 0,4 %); 33 % loest den Guard aus = 'nicht pruefbar' wie Quelle D
        B, ph, wd, _ = lauf(tmp, bilder, wand, phantom, os.path.join(tmp, "v1")); zq = {z["name"]: z for z in B["quellen"]}
        print(f"mit Sichtpruefung: Phantom uebrig {ph:.1%}, Wandpunkte vereint {wd} (Bezug {len(wand[::2])}); B: {zq['B'].get('sicht')}")
        if ph > 0.1: print("FEHLER: Phantom der neuen Quelle uebernommen"); f += 1
        if wd < len(wand[::2]): print("FEHLER: Wand verliert Punkte"); f += 1
        if B["rot"]: print("FEHLER: rot", B["rot"][:3]); f += 1
        if "C" not in (B.get("ungeprueft") or []): print("FEHLER: Quelle ohne 'sicht' nicht als ungeprueft gemeldet"); f += 1
        if zq["D"].get("angenommen"): print("FEHLER: Quelle mit nicht pruefbarer Sicht wurde vereint"); f += 1
        if not zq["B"].get("angenommen") or not zq["B"].get("sicht_punkte_weg"): print("FEHLER: B nicht angenommen / keine Sichtzahl"); f += 1
        WV.SICHT_AUS = True
        try: _, phm, _, _ = lauf(tmp, bilder, wand, phantom, os.path.join(tmp, "v2"))
        finally: WV.SICHT_AUS = False
        print(f"Mutation SICHT_AUS: Phantom uebrig {phm:.1%} (muss > 10 % sein = Test waere rot)")
        if phm <= 0.1: print("FEHLER: Mutation nicht erkannt"); f += 1
    print("OK" if f == 0 else f"{f} FEHLER"); return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())
