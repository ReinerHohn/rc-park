#!/usr/bin/env python3
"""test_umriss_vektor.py - Laufzeit LZ1 05.12.2026: nischen_fenster.umriss ohne Python-Schleife ueber die Segmente (cProfile Lauf auto12050603: bauplan_nischen_fenster
113 s bei GPU 0 %, umriss 123 395 Aufrufe mit 11,7 Mio. np.linspace/np.linalg.norm). Beleg BITGLEICH (np.array_equal, kein Toleranzband) zur Schleifenfassung (hier als
Referenz umriss_alt, woertlich aus dem Stand vor dem 05.12.): alle Formen (gerade, rund, korb, stich, spitz), schritt 0,02/0,01/0,005/0,015, mit und ohne nur_oben_ab, 4000
Zufallsfaelle + Grenzfaelle (Segmentlaenge genau Vielfaches von schritt, entartete Breite/Hoehe, ungueltige Form -> ValueError wie vorher).
Ausgabe auch die Zeit je Aufruf (Schleife gegen Vektor). rc 0 = gleich, 1 = Abweichung."""
import sys, os, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nischen_fenster as NF

FEHLER = []
def pruef(ok, txt):
    print(("    ok " if ok else "    FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


def umriss_alt(form, uL, uR, zs, zk, zt, schritt=0.01, nur_oben_ab=None):
    """Punkte (u, z) und Normalen (nu, nz) des Umrisses einer Oeffnung: Laibung links/rechts von zs bis Kaempfer zk, oberer Abschluss bis Scheitel zt, Sohlbank bei zs.
    nur_oben_ab: nur der Teil oberhalb dieser Hoehe (Formvergleich)."""
    a = (uR - uL) / 2; m = (uL + uR) / 2; h = zt - zk; P = []
    if form == "gerade": oben = [(uL, zt), (uR, zt)]; zk = zt
    else:
        t = np.linspace(np.pi, 0, max(9, int(np.pi * max(a, h) / schritt)))
        if form == "rund": oben = [(m + a * np.cos(x), zk + a * np.sin(x)) for x in t]
        elif form == "korb": oben = [(m + a * np.cos(x), zk + h * np.sin(x)) for x in t]
        elif form == "stich":
            R = (a * a + h * h) / (2 * h); zc = zt - R; w0 = np.arcsin(min(a / R, 1.0))
            oben = [(m + R * np.sin(x), zc + R * np.cos(x)) for x in np.linspace(-w0, w0, len(t))]
        elif form == "spitz":                                              # zwei Kreisboegen, Mittelpunkte auf Kaempferhoehe (lanzett/gleichseitig je nach h)
            r = (a * a + h * h) / (2 * a); x0 = uL + r; x1 = uR - r; wl = np.arcsin(min(h / r, 1.0))
            oben = [(x0 - r * np.cos(x), zk + r * np.sin(x)) for x in np.linspace(0, wl, len(t) // 2)] + [(x1 + r * np.cos(x), zk + r * np.sin(x)) for x in np.linspace(wl, 0, len(t) // 2)]
        else: raise ValueError(form)
    zug = [(uL, zs), (uL, zk)] + oben + [(uR, zk), (uR, zs), (uL, zs)]
    for (p, q) in zip(zug[:-1], zug[1:]):                               # dicht abtasten, Normale = Tangente gedreht
        p, q = np.array(p), np.array(q); L = np.linalg.norm(q - p)
        if L < 1e-6: continue
        n = max(1, int(L / schritt)); s = np.linspace(0, 1, n, endpoint=False)[:, None]; T = (q - p) / L
        for x in p + s * (q - p): P.append((x[0], x[1], T[1], -T[0]))
    P = np.array(P)
    if nur_oben_ab is not None: P = P[P[:, 1] >= nur_oben_ab - 1e-9]
    return P


# (kein Anhaengen an das Modul: die Importpruefung liest NF.<name> als Import)

def main():
    rng = np.random.default_rng(11); formen = ("gerade", "rund", "korb", "stich", "spitz"); schritte = (0.02, 0.01, 0.005, 0.015)
    faelle = []
    for _ in range(4000):
        uL = float(rng.uniform(-5, 5)); b = float(rng.uniform(0.2, 2.5)); zs = float(rng.uniform(0, 30)); hh = float(rng.uniform(0.3, 3.0)); zk = zs + float(rng.uniform(0.1, 1.0)) * hh
        zt = zk + float(rng.uniform(0.05, 1.0)) * b / 2 * (1.0 if rng.random() < 0.5 else 1.3)
        f = formen[int(rng.integers(0, 5))]; sc = schritte[int(rng.integers(0, 4))]; nob = None if rng.random() < 0.6 else float(zk - rng.uniform(-0.2, 0.3))
        faelle.append((f, uL, uL + b, zs, zk, zt, sc, nob))
    # Grenzfaelle: Segmentlaenge genau Vielfaches von schritt (n springt bei 1 ulp), Gerade, Spitzbogen mit h = a, ganze Zahlen
    faelle += [("gerade", 0.0, 0.5, 0.0, 1.0, 1.0, 0.01, None), ("gerade", 0.0, 0.5, 0.0, 1.0, 1.0, 0.02, None), ("rund", 0.0, 1.0, 0.0, 2.0, 2.5, 0.01, None),
               ("spitz", 0.0, 1.0, 0.0, 2.0, 2.5, 0.02, None), ("korb", 0.0, 1.0, 0.0, 2.0, 2.2, 0.005, 2.0), ("stich", 0.0, 1.0, 0.0, 2.0, 2.2, 0.02, 2.1),
               ("gerade", 0.1, 0.7, 0.3, 0.9, 0.9, 0.02, None), ("rund", 0.0, 0.2, 0.0, 0.0, 0.1, 0.01, None), ("gerade", 0.0, 0.5, 1.0, 1.0, 1.0, 0.01, None)]
    for _ in range(300):                                                                       # ganzzahlige/runde Masse (Kanten liegen genau auf dem Raster)
        uL = float(rng.integers(-3, 3)); b = float(rng.integers(1, 4)) * 0.5; zs = float(rng.integers(0, 20)); zk = zs + float(rng.integers(1, 6)) * 0.5; zt = zk + float(rng.integers(0, 4)) * 0.25
        faelle.append((formen[int(rng.integers(0, 5))], uL, uL + b, zs, zk, zt, schritte[int(rng.integers(0, 4))], None))
    schlecht = 0; n_pkt = 0; erste = None
    for f in faelle:
        try: alt = umriss_alt(*f[:6], schritt=f[6], nur_oben_ab=f[7]); ea = None
        except Exception as ex: alt = None; ea = type(ex).__name__
        try: neu = NF.umriss(*f[:6], schritt=f[6], nur_oben_ab=f[7]); en = None
        except Exception as ex: neu = None; en = type(ex).__name__
        gleich = (ea == en) and (alt is None or (alt.shape == neu.shape and alt.dtype == neu.dtype and np.array_equal(alt, neu)))
        if not gleich:
            schlecht += 1; erste = erste or (f, ea, en, None if alt is None else alt.shape, None if neu is None else neu.shape)
        elif alt is not None: n_pkt += len(alt)
    pruef(schlecht == 0, f"{len(faelle)} Faelle bitgleich zur Schleifenfassung ({n_pkt} Umrisspunkte)" + (f"; erster Abweichler {erste}" if erste else ""))
    try: NF.umriss("dreieck", 0, 1, 0, 1, 1.5); pruef(False, "ungueltige Form muss ValueError werfen")
    except ValueError: pruef(True, "ungueltige Form -> ValueError wie vorher")
    f = ("rund", 0.0, 1.2, 0.0, 2.0, 2.6, 0.02, None); t = time.time()
    for _ in range(300): umriss_alt(*f[:6], schritt=f[6])
    ta = (time.time() - t) / 300; t = time.time()
    for _ in range(300): NF.umriss(*f[:6], schritt=f[6])
    tn = (time.time() - t) / 300
    print(f"    Zeit je Aufruf (rund, schritt 0,02): Schleife {1000 * ta:.2f} ms, Vektor {1000 * tn:.2f} ms, Faktor {ta / max(tn, 1e-9):.1f} (nur Messwert, kein Tor)")
    print("ROT: %d FEHLER" % len(FEHLER) if FEHLER else "alle Pruefungen bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
