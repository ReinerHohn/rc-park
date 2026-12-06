#!/usr/bin/env python3
"""test_ortstein_basis_stein.py - Ortstein-Sperre ab der FOTOKANTE der Steine (u_stein), nicht ab u_kante (06.12.2026, Befund KET101), < 2 s, CPU.
Befund: Kurzkette kurz_20261206_154925 baut auf f01 einen Balkenkopf u 3,95 z 34,0-34,4 (Sweep-Haufen 6 von 12 Fotos, Reihenpartner der echten
Konsolen u -2,98/2,70). Fotos od_02, ov_0035, ov_0044, commons_orig2__044, online_orig__od_08: dort ist nur das Ende eines LANGEN Eckquaders, kein Kopf
(Beweisbild modelle/schwabentor-1122/bestand/beweis_kopf_f01_u395_z340_phantom_1206.jpg).
KLASSE: ortsteine.py misst lang_m / steine[].b ab u_stein (Fotokante der Steine), Verbraucher rechneten ab u_kante (Wandende aus der Ebene) - auf f01 rechts
liegt u_kante 0,39 m weiter aussen (5,981 gegen 5,589), die Ortstein-Sperre endete bei u 4,27 statt am Zahnende u 3,88; Haufen an den Zahnenden zaehlten
als Kopf. Geschwister: bauart_kanten.ortstein_kanten (erwartete Steinkanten ebenfalls ab u_kante).
Proben: (1) linien_bauteile.ausschluss + in_zone sperrt den Haufen u 3,75-4,15 z 34,0-34,4 mit den echten Zahlen aus ortsteine_auto.json f01 'ende';
(2) Gegenprobe: ein Haufen auf dem Putz u 2,5-2,9 (echte Konsole) bleibt frei; (3) ohne u_stein (alte Dateien) gilt u_kante wie bisher;
(4) bauart_kanten.ortstein_kanten: Steinrechteck beginnt bei u_stein.
Aufruf: tools/py tools/test_ortstein_basis_stein.py   (rc 0 = gruen)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import linien_bauteile as L

F = 0
def pruef(ok, text):
    global F
    print(("OK   " if ok else "ROT  ") + text)
    if not ok: F += 1


def main():
    # echte Werte ortsteine_auto.json f01 'ende' (Kurzkette kurz_20261206_154925), Lage am Kopf mit der Breite aus dem Foto (Zahn bis u ~3,86)
    K = dict(ende="ende", u_kante=5.981, u_stein=5.589, richtung=-1, z0=26.787, z1=36.127, lang_m=1.71, kurz_m=1.24,
             steine=[dict(z0=33.5, z1=33.95, b=1.24), dict(z0=33.95, z1=34.5, b=1.72), dict(z0=34.5, z1=35.0, b=1.24)])
    aud = dict(ortsteine=dict(fassaden=[dict(id="f01", kanten=[K])]))
    R, _, _ = L.ausschluss("f01", aud, [-6.5, 6.5, 0, 40])
    g = L.in_zone(3.75, 4.15, 34.2, R, koepfe=True)
    pruef(g is not None and "Ortstein" in g, f"(1) Haufen u 3,75-4,15 z 34,2 am Ende des langen Eckquaders gesperrt: {g!r}")
    g2 = L.in_zone(2.5, 2.9, 34.2, R, koepfe=True)
    pruef(g2 is None, f"(2) Gegenprobe Konsole auf Putz u 2,5-2,9 bleibt frei: {g2!r}")
    K3 = {k: v for k, v in K.items() if k not in ("u_stein", "steine")}
    R3, _, _ = L.ausschluss("f01", dict(ortsteine=dict(fassaden=[dict(id="f01", kanten=[K3])])), [-6.5, 6.5, 0, 40])
    o = [r for r in R3 if "Ortstein" in r[4]]
    pruef(len(o) == 1 and abs(o[0][0] - (5.981 - 1.71)) < 1e-6 and abs(o[0][1] - 5.981) < 1e-6, f"(3) ohne u_stein wie bisher ab u_kante: {[r[:4] for r in o]}")
    try:
        import bauart_kanten as BK
        class Fake:
            fid = "f01"; teile = []
            def neu(self, t, art, kind, P, w): self.teile.append(np.asarray(P, float))
        fk = Fake(); BK.ortstein_kanten(fk, dict(K, lagen=2), 0)
        u_max = max(float(P[:, 0].max()) for P in fk.teile) if fk.teile else None
        pruef(u_max is not None and abs(u_max - 5.589) < 1e-6, f"(4) bauart_kanten Steinrechteck ab u_stein 5,589 (nicht u_kante 5,981): u_max {u_max}")
    except ImportError as e:
        pruef(False, f"(4) bauart_kanten nicht ladbar: {e}")
    print(f"test_ortstein_basis_stein: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
