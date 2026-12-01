#!/usr/bin/env python3
"""test_nische_enthalten.py - nischen_fenster._eintrag: eine Nische wird nur gebaut, wenn das GEMESSENE Fenster in ihr liegt und ihre Form (bei geprueften
Einzelfotos) aus >= MIN_FOTOS Fotos belegt ist (01.12.2026, dreiervergleich 1130d fenster_f01: V3 0,83 / Kette 0,56).

Befund: Schwabentor f01 - Erkennerkasten des Sandsteingewaendes (3 Stimmen) als 'Nische', Umriss aus EINEM Einzelfoto, Sohle 0,54 m UEBER der Fenstersohle,
Sweep 5 cm (Stein gegen Putz). bauteile.fenster_aus_json schneidet ein Fenster in Nische erst ab der Nischensohle -> untere 35 % des Fensters blieben Wand.
Synthetisch (Masse des Befunds, keine Objektwerte im Code):
  A  Fenster ragt 0,54 m unter die Nischensohle, Nischenform 1 Foto  -> KEINE Nische (vorher: Nische gebaut = rot mit NF_ALT)
  B  Fenster ganz in der Nische, Nischenform 1 von 4 Fotos, Sweep misst -> KEINE Nische (Form nicht belegt)
  C  Fenster in der Nische, Form aus 8 von 10 Fotos, Sweep misst     -> Nische gebaut (Gegenprobe: belegte Nischen bleiben)
  D  Fenster 5 cm unter der Nischensohle (Schwabentor f00, real)      -> Nische gebaut (>= 90 % enthalten)
  E  ohne Einzelfotos (form_fotos None, alte Laeufe), Sweep misst     -> Nische gebaut (Verhalten wie vorher)
Aufruf: python3 -I tools/test_nische_enthalten.py   (rote Probe: NF_ALT=<ordner mit nischen_fenster.py vor 01.12.> python3 tools/test_nische_enthalten.py -> A und B FEHLER)
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if os.environ.get("NF_ALT"): sys.path.insert(0, os.environ["NF_ALT"])      # rote Probe: Ordner mit alter nischen_fenster.py
import nischen_fenster as NF

FEHLER = []


def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: FEHLER.append(text)


def fenster(u0, u1, z0, z1):
    return dict(u0=u0, u1=u1, z0=z0, z1=z1, bogen=dict(form="stich", kaempfer=z1 - 0.14, scheitel=z1), form_quelle="6 von 6 Einzelfotos")


def nische(u0, u1, z0, z1, **kw):
    return dict(u0=u0, u1=u1, z0=z0, z1=z1, bogen=dict(form="stich", kaempfer=z1 - 0.9, scheitel=z1), **kw)


def main():
    a = argparse.Namespace(kante=4.0, anteil_min=0.5, nische_min=0.05, flaeche_max_anteil=0.5, fenster_tiefe=0.12)
    t = dict(nische=-0.05, fenster=None, fenster_roh=0.0)
    F = [
        ("A", fenster(-0.66, 0.30, 23.06, 24.60), nische(-0.77, 1.16, 23.60, 25.17, form_unsicher="Formfamilie nur aus 1 Einzelfoto(s) (< 3)", form_fotos={"stich": 1}), False),
        ("B", fenster(-0.30, 0.30, 10.0, 11.5), nische(-0.8, 0.8, 9.95, 12.2, form_unsicher="Formfamilie nur aus 1 Einzelfoto(s) (< 3)", form_fotos={"rund": 1, "stich": 1, "gerade": 1, "korb": 1}), False),
        ("C", fenster(-0.30, 0.30, 10.0, 11.5), nische(-0.8, 0.8, 9.95, 12.2, form_quelle="8 von 10 Einzelfotos", form_fotos={"stich": 8, "rund": 2}), True),
        ("D", fenster(-2.27, -1.58, 23.47, 24.99), nische(-2.95, -0.82, 23.52, 25.6, form_quelle="17 von 23 Einzelfotos", form_fotos={"rund": 17}), True),
        ("E", fenster(-0.30, 0.30, 10.0, 11.5), nische(-0.8, 0.8, 9.95, 12.2, form_fotos=None), True),
    ]
    for nm, f, n, soll in F:
        r = {}; e = NF._eintrag(f, n, t, 3, a, "test", r); hat = "nische" in e
        pruef(hat == soll, f"{nm}: Nische {'gebaut' if hat else 'nicht gebaut'} (soll {'gebaut' if soll else 'nicht gebaut'}) - {str(r.get('urteil'))[:120]}")
        if not hat: pruef(e["z0"] == f["z0"] and e["u0"] == f["u0"], f"{nm}: Fenster ohne Nische behaelt seinen gemessenen Umriss (z0 {e['z0']})")
    print(f"test_nische_enthalten: {len(FEHLER)} Fehler"); return 1 if FEHLER else 0


if __name__ == "__main__": sys.exit(main())
