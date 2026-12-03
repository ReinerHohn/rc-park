#!/usr/bin/env python3
"""test_kamera_lage_tor.py - 03.12.2026 Befund Einpflanz-Test Martinstor (Pod zonen_fremd_0312): die 6 Messkameras (Hand-K-Dateien, Anker-RMS 4-146 px) liegen am
Turm 0,4-2,5 m neben dem Modell (Bild lage_fremd_0312/orig/lage_030.jpg: Modellumriss ragt 0,5-1,2 m in den Himmel); die eingepflanzten 0,10/0,30 m waren nicht
messbar, die Rueckprojektion meldete trotzdem Urteile ('kante fehlt' an 10 von 18 Kontrollzonen). Soll: ein Teil-Foto-Paar, dessen Kamera am Teil ungenauer liegt
als das Druckmass (teil_fotoform-Feld kamera_m > rueckprojektion.KAMERA_MAX_M), zaehlt nicht; reichen die uebrigen Fotos nicht -> 'kein Urteil' MIT Grund.
Gegenprobe: dieselben Werte mit kamera_m 0,02 m (Schwabentor-SfM typisch 0,01-0,03) -> Urteil wie bisher; Bericht ohne kamera_m (alt) -> unveraendert.
Aufruf: /media/oem/scan/venv-seg/bin/python -I tests/test_kamera_lage_tor.py   rc 0 = gruen (ohne GPU, < 2 s)."""
import os, sys, copy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import rueckprojektion as RP


def eintrag(i, kam):
    import math
    w = math.radians(60 * i); v = dict(praez=0.3, recall=0.4, mk_px=900, fk_px=700, sicht_px=3000, blick=[round(math.cos(w), 3), round(math.sin(w), 3), -0.3],
                                       groesse=dict(px_je_m=50.0 + i, schaerfe=1000.0 + i, tiefe_m=45.0))
    if kam is not None: v["kamera_m"] = kam
    return v


def main():
    fehler = []
    for kam, soll_urteil in ((0.9, False), (0.02, True), (None, True)):
        je = {f"f{i}": eintrag(i, kam) for i in range(6)}
        r = RP.bauteil(copy.deepcopy(je))
        hat = r["urteil"] != "kein Urteil"
        print(f"kamera_m {kam}: urteil {r['urteil']}, n_gut {r['n_gut']}, grund {r.get('grund', '-')[:120]}")
        if hat != soll_urteil: fehler.append(f"kamera_m {kam}: Urteil {r['urteil']} (erwartet {'ein Urteil' if soll_urteil else 'kein Urteil'})")
        if kam == 0.9 and "Kamera" not in (r.get("grund") or ""): fehler.append("kamera_m 0,9: Grund nennt die Kamera-Lage nicht (stiller Ausschluss)")
    if fehler:
        print("FEHLER Kamera-Lage-Tor:\n  " + "\n  ".join(fehler)); return 1
    print(f"OK Kamera-Lage-Tor: Fotos mit Kamera-Lagefehler > {RP.KAMERA_MAX_M:.3f} m am Teil zaehlen nicht, Grund im Urteil"); return 0


if __name__ == "__main__":
    sys.exit(main())
