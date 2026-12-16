#!/usr/bin/env python3
"""test_uhr_zeigerebene.py - ZEIGER VOR DEM BLATT (16.12.2026 P-N, eigene Sichtpruefung Stand k200237: Zeiger, Nabe, Sonne, Mond lagen in der Blattflaeche;
im Foto stehen sie sichtbar davor). Synthetisch, CPU, < 10 s.
KLASSE: Reliefstaffelung im Vektor-Baukasten verloren - bauteile.zifferblatt_vektor_flaeche lieferte Blatt UND Zeiger als EINE 2D-Flaeche, relief_einsatz.koerper_uhr
extrudierte sie auf EINE Hoehe (Feld + hoch = 0,135 m, niedriger als die Ziffern 0,175 m); die gemessene Zeigerebene (uhren_wandbild.zeigerebene_aus_parallaxe,
U['zeigerebene']) kam im Bau nie an. V3 (Wand.zifferblatt) staffelte Zeiger 0,13..0,25 m vor der Wand.
  A Vorderkante Zeiger = Vorderkante Randwulst + gemessenes h (+- 1 cm).
  B Unter dem Minutenzeiger und unter der Sonne: Luft >= d_min zwischen Blatt und Zeiger (zwei getrennte Stuecke in einer Saeule senkrecht zur Wand).
  C Zeiger haelt: ein zusammenhaengender Koerper (Achse an der Nabe verbindet Zeiger mit dem Blatt).
  D Ohne Zeigerebene (keine Messung) -> bisheriger Bau + Hinweis 'OHNE Zeigerebene' im Beleg (nie still).
  E Finder-Maske (zeitveraenderlich.teile) liegt in der Zeigerebene (Tiefe +- 2 cm), nicht mehr fest 0,10 m.
Rote Probe: --alt (Zeigerebene aus U entfernen) muss A/B/E rot machen.
Aufruf: tools/py tools/test_uhr_zeigerebene.py. rc 0 = gruen.
"""
import os, sys, copy, json
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.setdefault("SCALE", "87"); os.environ.setdefault("MINMM", "0.8")
import bauteile as BT
from manifold3d import Manifold
from pfade import temp_ordner
from test_uhr_ein_mass import vektor, npz

F = 0
D_MIN = 0.8 * 87 / 1000.0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def json_uhr(d, h):
    U = dict(u=0.0, z=10.0, d_aussen=5.0, d_innen=3.2, zifferblatt=npz(d, "uhr_z.npz"), zifferblatt_fotos=["a", "b", "c"], variante="vektor", vektor=vektor(2.5))
    if h is not None: U["zeigerebene"] = dict(h=h, mad=0.02, n=7, benutzt=h)
    p = os.path.join(d, "uhren_auto.json"); json.dump(dict(f00=dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], uhren=[U])), open(p, "w")); return p


def saeule(k, u, z, b=0.03):
    """Stuecke des Koerpers in einer duennen Saeule senkrecht zur Wand bei (u, z): Liste (w_min, w_max) nach w sortiert."""
    s = k ^ Manifold.cube((b, 4.0, b)).translate((u - b / 2, -2.0, z - b / 2)); st = []
    for p in s.decompose():
        V = np.asarray(p.to_mesh().vert_properties)[:, :3]; st.append((float(V[:, 1].min()), float(V[:, 1].max())))
    return sorted(st)


def main():
    alt = "--alt" in sys.argv; h = 0.20
    d0 = temp_ordner("test_uhr_zeigerebene_"); os.environ.pop("UHR_VARIANTE", None); os.environ.pop("OHNE_ZIFFERBLATT", None)
    dA = os.path.join(d0, "a"); os.makedirs(dA)
    k, bel = BT.uhren_aus_json(BT.M(), json_uhr(dA, None if alt else h))
    V = np.asarray(k.to_mesh().vert_properties)[:, :3]
    rand = 0.10 + 0.005 + 0.07                                          # w_ring + Sockel + hoch = Vorderkante Randwulst (keine Wandversetzung)
    pruef(abs(float(V[:, 1].max()) - (rand + h)) < 0.01, f"A Vorderkante Zeiger w {V[:, 1].max():.3f} = Randwulst {rand:.3f} + h {h} (alt: Zeiger in der Blattflaeche)")
    Zg = vektor(2.5)["zeiger"]
    for nm, (wi, r) in (("Minutenzeiger", (Zg["minute_w"], 1.2)), ("Sonne", (Zg["stunde_w"], Zg["sonne_abstand"]))):
        x, y = np.sin(np.radians(wi)) * r, np.cos(np.radians(wi)) * r; st = saeule(k, x, 10.0 + y)
        luft = max([st[i + 1][0] - st[i][1] for i in range(len(st) - 1)], default=0.0)
        pruef(len(st) >= 2 and luft >= D_MIN - 1e-3, f"B {nm}: {len(st)} Stuecke in der Saeule {[(round(a, 3), round(b, 3)) for a, b in st]}, Luft {luft:.3f} m >= d_min {D_MIN:.3f}")
    pruef(len(k.decompose()) == 1, f"C ein zusammenhaengender Koerper ({len(k.decompose())} Teile; Achse an der Nabe traegt den Zeiger)")
    hw = bel[0].get("hinweis", "") if bel else ""
    pruef(("OHNE Zeigerebene" in hw) == alt, f"D Hinweis 'OHNE Zeigerebene' {'da' if 'OHNE Zeigerebene' in hw else 'fehlt'} (erwartet {'da' if alt else 'nicht'})")
    tl = ((bel[0].get("zeitveraenderlich") or {}).get("teile") or []) if bel else []
    ws = [t_["a"][1] for t_ in tl]
    pruef(bool(ws) and all(abs(w - (rand + h - 0.5 * D_MIN)) < 0.02 for w in ws), f"E Finder-Maske Tiefe {sorted(set(round(w, 3) for w in ws))} = Zeigermitte {rand + h - 0.5 * D_MIN:.3f}")
    # D ohne Messung: bisheriger Bau, Hinweis im Beleg
    if not alt:
        dD = os.path.join(d0, "d"); os.makedirs(dD); kD, bD = BT.uhren_aus_json(BT.M(), json_uhr(dD, None))
        pruef("OHNE Zeigerebene" in bD[0].get("hinweis", ""), "D ohne Messung: Hinweis 'OHNE Zeigerebene' im Beleg")
    print(f"{'ROTE PROBE (--alt): ' if alt else ''}{F} Fehler"); sys.exit(1 if F else 0)


if __name__ == "__main__":
    main()
