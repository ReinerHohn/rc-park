#!/usr/bin/env python3
"""test_linien_kappa_nachbar.py - TOR45 (Kette 1201c gegen Bestand: "linie_gesims f00 Nord u +0.07 z 27.57 fehlt gegenueber Bestand").
Verwandt/Vorlaeufer: tools/test_linien_kappa_uebertragen.py (kappa-Fehlkante zwei Lagerfugen), tools/test_bauteil_bestand_waechter.py (Zuordnung Linien).
KLASSE: linien_bauteile.kante_im_foto sucht +-0,3 m um eine Kante den naechsten STARKEN Sprung. Ist die eigene Kante schwach (Sweep-Phantom: Eckquaderkoepfe ueber
dem Gesims, Putz - bewiesen bestand/beweis_gesims_f00_z28_phantom_1201.jpg), misst kappa die starke Nachbarkante (Gesimskante) und deren Ausladung wird der
Phantomkante zugeschrieben: Kante z 27,907 -> kappa-Hoehe 27,683 (= Gesimskante 27,695). Profil 27,695..27,977 liegt ganz UEBER dem Fotoband 27,48..27,66
(Bestand, Foto-Messung 15 Einzelfotos, Nutzerfreigabe 01.12.) -> Waechter: fehlt.
Daten = Kanten aus modelle/schwabentor-1122/audit/linien_auto.json (Lauf 1201c, f00). Prueft:
 A  kappa der Phantomkante wird als Nachbarbeleg erkannt (kein Beleg), kappa der echten Kante bleibt.
 B  Gesims f00 danach: z-Bereich trifft das Fotoband (bauteil_bestand_waechter._linie_wert > 0) und reicht nicht in die Phantomzone (z1 < 27,93).
 C  Gegenprobe: kappa 0,12 m neben der eigenen Kante OHNE Nachbarkante bleibt Beleg (Regel greift nur bei naeherer Nachbarkante).
"""
import os, sys, copy
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
FEHLER = []


def pruef(ok, txt):
    print(("ok    " if ok else "FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


DMIN = 0.07
K1 = dict(z=27.695, u0=-6.02, u1=5.98, fotos=43, punkte=3187, w_med=0.086, w_q25=0.01, w_q75=0.15,
          kappa=dict(d=-0.013, streuung=0.019, z=27.684, fotos=15, spanne=0.778, resid_mad=0.011, d_wand=0.117))
K2 = dict(z=27.907, u0=-4.27, u1=4.98, fotos=25, punkte=1686, w_med=0.03, w_q25=-0.05, w_q75=0.12,       # Sweep nicht eindeutig -> entschied 1201c ueber kappa
          kappa=dict(d=0.011, streuung=0.029, z=27.683, fotos=16, spanne=0.778, resid_mad=0.013, d_wand=0.141))
BAND = dict(u0=-6.02, u1=6.15, z0=27.48, z1=27.66)                                                     # bestand/bauteile.json ersetzt_durch (Foto-Messung)


def gesims(L, kanten):
    for K in kanten: L.ausladung_entscheiden(K, DMIN)
    P = L.profile_bilden(kanten, DMIN)
    return [L.bauteil_aus_profil(p, 12.17, [], DMIN) for p in P]


def main():
    import linien_bauteile as L, bauteil_bestand_waechter as BW
    ks = [copy.deepcopy(K1), copy.deepcopy(K2)]
    if hasattr(L, "kappa_nachbar_pruefen"): L.kappa_nachbar_pruefen(ks)
    else: pruef(False, "A: linien_bauteile.kappa_nachbar_pruefen fehlt")
    pruef("d" not in ks[1]["kappa"], f"A: Phantomkante z 27,907: kappa (Hoehe 27,683) = Nachbarkante -> kein Beleg ({str(ks[1]['kappa'])[:90]})")
    pruef("d" in ks[0]["kappa"], "A: echte Gesimskante z 27,695 behaelt ihr kappa (Hoehe 27,684, innerhalb einer Hoehenzeile)")
    B = gesims(L, ks)
    pruef(len(B) == 1, f"B: ein Gesims ({len(B)})")
    if B:
        b = B[0]; w = BW._linie_wert(BW_box(BAND), BW_box(b))
        pruef(w > 0, f"B: Gesims z {b['z0']:.3f}..{b['z1']:.3f} trifft das Fotoband 27,48..27,66 (Zuordnungswert {w:.2f})")
        pruef(b["z1"] < 27.93, f"B: Gesims reicht nicht in die Phantomzone ueber 27,93 (z1 {b['z1']:.3f})")
    # B2: Uebertragung (Schritt 4) darf die Phantomkante nicht mit dem Profil einer anderen Wand fuellen (Probelauf 01.12. ohne diese Sperre: Nord z 27,11..28,24
    # = 1,13-m-Gesims von f03). Quelle wie 1201c f03: Gesims 26,78..27,91, Ausladung 0,372 aus kappa.
    f03 = dict(typ="gesims", u0=-4.7, u1=5.9, z0=26.78, z1=27.91, ausladung=0.372, profil=[[26.78, 0.372], [27.6, 0.2], [27.91, 0.0]],
               kanten=[dict(z=26.78, aus="kappa (3 Fotos, +-0.016)", kappa=dict(d=0.372, streuung=0.016, z=26.79, d_wand=0.372))])
    W = dict(f00=dict(bauteile=list(B), unbestimmt=[k for k in ks if k.get("zustand") == "unbestimmt"]), f03=dict(bauteile=[f03], unbestimmt=[]))
    L.ausladung_uebertragen(W, DMIN)
    zz = [(round(x["z0"], 3), round(x["z1"], 3)) for x in W["f00"]["bauteile"]]
    pruef(all(z1 < 27.93 for _, z1 in zz), f"B2: keine Uebertragung auf die Phantomkante (f00 Bauteile z {zz})")
    # C: Gegenprobe ohne Nachbarkante
    k3 = copy.deepcopy(K2); k3["z"] = 27.80; k3["kappa"]["z"] = 27.68
    if hasattr(L, "kappa_nachbar_pruefen"): L.kappa_nachbar_pruefen([k3])
    pruef("d" in k3["kappa"], "C: kappa 0,12 m neben der Kante ohne Nachbarkante bleibt Beleg")
    print("FEHLER:", len(FEHLER)); return 1 if FEHLER else 0


def BW_box(b): return {k: float(b[k]) for k in ("u0", "u1", "z0", "z1")}


if __name__ == "__main__":
    sys.exit(main())
