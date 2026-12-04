#!/usr/bin/env python3
"""test_uhr_ein_mass.py - UHR: EIN MASS treibt den Rand (04.12.2026, Auftrag "Uebernahme foto_suche + Uhr ein Mass"; synthetisch, CPU, < 5 s).
WARUM: bauteile.uhren_aus_json (Variante vektor) baute die Basis aus dem npz-Radius (relief_einsatz.koerper_uhr: kr(npz d_aussen/2)), den Randwulst aus
U['vektor']['ra'] und schnitt mit W_.scheibe(JSON d_aussen) -> sichtbarer Rand = min(npz d, JSON d, 2 ra). Eine Massliste-Korrektur (foto_suche/
rueckrechnung) von d_aussen nach OBEN war wirkungslos (npz klemmt), eine von vektor/ra allein auch (Scheibe klemmt).
  Das EINE Mass: vektor/ra (Rueckrechnung-Parameter), ohne Vektor-Masse d_aussen/2; das andere Feld ist abgeleitet (foto_suche.uebernehmen schreibt beide).
  A Vektor-Variante: vektor/ra 2,70 (JSON d_aussen 5,00 veraltet, npz 5,00) -> Aussenradius des Koerpers = 2,70 (+- Sehne/Polygon), Randwulst oben bei 2,70.
  B Raster-Variante ohne Vektor-Masse (Konturen im npz): Aussenradius aus JSON d_aussen 5,40 (npz nur Zeichenflaeche/Textur).
  C Probe: vektor/ra +5 cm allein -> Aussenradius +0,05 m (+- 5 mm); alt wirkungslos.
  D Beleg: gestalt_quelle der Massliste (foto_suche, >= 3 Fotos) landet im Uhr-Beleg -> bauweise_bilanz 'vektor_fotomass'; ohne Feld bleibt 'katalog'.
  E Abweichung d_aussen/2 <-> vektor/ra > 1 mm steht im Beleg-Hinweis (nie still).
Aufruf: ~/.venvs/rcpark/bin/python -W ignore -I tools/test_uhr_ein_mass.py  (tools/py waehlt die Umgebung). rc 0 = gruen.
"""
import os, sys, json
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.setdefault("SCALE", "87"); os.environ.setdefault("MINMM", "0.8")
import bauteile as BT, bauweise_bilanz as BB, gestalt_quelle as GQ
from pfade import temp_ordner

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def vektor(ra=2.50, ri=1.60):
    """Vektor-Masse wie tools/test_uhr_variante.soll_v (Schwabentor f00, Stand 1129)."""
    return dict(richtung=1, ra=ra, ri=ri, band=dict(rand_aussen=0.09, rand_innen=0.05), ziffer=dict(r0=1.77, r1=2.36, b=0.09, wv=0.25, s=0.07),
                zeiger=dict(stunde_w=340.0, sonne_r=0.2, sonne_abstand=1.3, sonne_strahlen=0, sonne_r_strahl=0.2, minute_w=190.0, minute_r=1.5, gegen_r=0.9,
                            pfeil_b=0.32, pfeil_l=0.4, schaft_b=0.08, nabe_r=0.13, mond=dict(x=0.3, y=-0.9, r=0.3, hoehlung="innen")))


def npz(d, name, d_npz=5.0, kontur=False):
    """Zifferblatt-npz wie uhren_wandbild.zifferblatt_aus_fotos (Fassade o=(0,0), d=(1,0), n=(0,1)); Mitte u 0, z 10."""
    px = 0.05; H = 112; S = 0.5 * H * px
    k = {}
    if kontur:                                                         # ein Quadrat als Zeichenkontur (Raster-Variante)
        q = np.array([[-0.3, -0.3], [0.3, -0.3], [0.3, 0.3], [-0.3, 0.3]], np.float32); k = dict(kontur_xy=q, kontur_n=np.array([4]))
    p = os.path.join(d, name)
    np.savez(p, rel=np.zeros((H, H), np.float32), a=np.array([0.0, 0.0]), t=np.array([1.0, 0.0]), n=np.array([0.0, 1.0]), u0=np.array(-S), z0=np.array(10.0 - S),
             px=np.array(px), d_aussen=np.array(d_npz), d_innen=np.array(3.2), gold_anteil=np.array(0.3), w_ring=np.array(0.1), w_feld=np.array(0.06),
             hoch=np.array(0.07), wulst_innen=np.array(True), d_min=np.array(0.0696), **k)
    return name


def masse(d, da, ra, variante="vektor", gq=None, kontur=False, d_npz=5.0):
    U = dict(u=0.0, z=10.0, d_aussen=da, d_innen=3.2, zifferblatt=npz(d, f"uhr_{variante}.npz", d_npz, kontur), zifferblatt_fotos=["a", "b", "c"], variante=variante)
    if ra is not None: U["vektor"] = vektor(ra)
    if gq: U["gestalt_quelle"] = gq
    J = dict(f00=dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], uhren=[U]))
    p = os.path.join(d, "uhren_auto.json"); json.dump(J, open(p, "w")); return p


def radien(k, w_oben=None):
    """Koerper -> (groesster Radius um (u 0, z 10) in der Fassadenebene, groesster Radius der Punkte mit w >= w_oben)."""
    V = np.asarray(k.to_mesh().vert_properties)[:, :3]
    r = np.hypot(V[:, 0], V[:, 2] - 10.0)
    ro = float(r[V[:, 1] >= w_oben].max()) if w_oben is not None and (V[:, 1] >= w_oben).any() else None
    return float(r.max()), ro


def bau(p):
    k, b = BT.uhren_aus_json(BT.M(), p)
    return k, b


def main():
    d0 = temp_ordner("test_uhr_ein_mass_")
    os.environ.pop("UHR_VARIANTE", None); os.environ.pop("OHNE_ZIFFERBLATT", None)
    # A Vektor-Variante: vektor/ra 2,70 (das EINE Mass), JSON d_aussen 5,00 (veraltet), npz 5,00 -> Rand 2,70
    dA = os.path.join(d0, "a"); os.makedirs(dA)
    kA, bA = bau(masse(dA, 5.00, 2.70))
    hR = 0.1 + 0.0 + 0.005                                             # w_ring + Bezugsflaeche (kein Wandversatz) + Sockel; Wulst/Zeichen hR .. hR + hoch
    rA, roA = radien(kA, w_oben=hR + 0.03)
    pruef(abs(rA - 2.70) < 0.01, f"A Vektor: Aussenradius {rA:.3f} m = vektor/ra 2,70 (alt: min(npz 2,50, JSON d/2 2,50, ra 2,70) = 2,50)")
    pruef(roA is not None and abs(roA - 2.70) < 0.01, f"A Vektor: Randwulst oben reicht bis {roA if roA is None else round(roA, 3)} m = 2,70 (Wulst aus demselben Mass)")
    # B Raster-Variante mit Konturen, ohne Vektor-Masse: JSON d_aussen 5,40 ist das Mass (npz 5,00)
    dB = os.path.join(d0, "b"); os.makedirs(dB)
    kB, bB = bau(masse(dB, 5.40, None, variante="raster", kontur=True))
    rB, roB = radien(kB, w_oben=hR + 0.03)
    pruef(abs(rB - 2.70) < 0.01 and roB is not None and abs(roB - 2.70) < 0.01, f"B Raster: Aussenradius {rB:.3f} / Wulst {roB} m = 2,70 (npz 2,50 nur Zeichenflaeche)")
    # C Probe vektor/ra +0,05 m allein (d_aussen und npz unveraendert 5,00) - wie die Rueckrechnung-Probe
    dC = os.path.join(d0, "c"); os.makedirs(dC)
    rC0, _ = radien(bau(masse(dC, 5.00, 2.50))[0]); rC1, _ = radien(bau(masse(dC, 5.00, 2.55))[0])
    pruef(abs((rC1 - rC0) - 0.05) < 0.005, f"C Probe ra +0,05 -> Rand {rC0:.3f} -> {rC1:.3f} (+{rC1 - rC0:.3f}, soll +0,05; alt +0,000 = wirkungslos)")
    # D Beleg traegt gestalt_quelle -> bauweise vektor_fotomass
    gq = GQ.messung("foto_suche", fotos=["f1", "f2", "f3", "f4"], parameter=["f00/uhren/0/d_aussen"])
    dD = os.path.join(d0, "d"); os.makedirs(dD)
    _, bD = bau(masse(dD, 5.40, 2.70, gq=gq)); _, bD0 = bau(masse(dD, 5.40, 2.70))
    kD = [BB.klasse(b)[0] for b in bD if "Uhr" in str(b.get("element"))]; kD0 = [BB.klasse(b)[0] for b in bD0 if "Uhr" in str(b.get("element"))]
    pruef(kD == ["vektor_fotomass"] and kD0 == ["katalog"], f"D Beleg mit gestalt_quelle foto_suche -> {kD}, ohne -> {kD0} (soll vektor_fotomass / katalog)")
    # E Abweichung ra <-> d/2 laut
    hA = " ".join(str(b.get("hinweis")) for b in bA if "Uhr" in str(b.get("element")))
    hD = " ".join(str(b.get("hinweis")) for b in bD if "Uhr" in str(b.get("element")))
    pruef("ABWEICHUNG d_aussen" in hA and "ABWEICHUNG" not in hD, f"E Abweichung d_aussen/2 2,50 <-> vektor/ra 2,70 im Hinweis genannt, bei gleichem Mass nicht")
    print(f"test_uhr_ein_mass: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
