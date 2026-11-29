#!/usr/bin/env python3
"""test_traufe_gerade.py - TRAUFKANTE BLEIBT EINE WAAGERECHTE GERADE (Befund Kette 1129b, 29.11.2026; Guard in tools/hoehen_angleich.py + bauteile.hoehen_aus_json).

Fehlerklasse: "Kante, die am Bau eine Gerade ist, wird aus uneinigen Messungen stueckweise gebaut." Befund: West-Traufe (+y) des Schwabentors im Endmodell 1129b
wellig/schief direkt unter dem Dach; 1129a gerade. Ursache (Gut-gegen-Schlecht, /media/oem/rcdaten/tmp/agent_traufe_1129/traufe_west.jpg): Traufe/Traufring/
Dachflaeche in dach_profil.json a/b gleich; NEU nur der Hoehen-Angleich '+x z36.79 t 9.2..22.2 um +0.89 m' (Log 1129b bauplan_hoehen, mit TAUSCHTEST WARNUNG
angenommen). Die Abbildung (hoehen_angleich._seite_dz) wirkt in der 3-m-Aussenschale der Seite +x und im t-Bereich +-1 m Rampe - dieser reicht ueber die Ecke in
den UEBERSTAND der Nachbarseiten +y/-y: dort hob sie den Traufkasten im +x-Drittel um 0,3..0,8 m (unten mehr als oben), Rest 0 bis x 0,4 m -> Knick + Schraege.
Nachgebaut mit den Rahmen-/Korrekturwerten aus 1129b (audit/hoehen_angleich.json 29.11. 14:06):
  R  Korrektur +x z 36.79 dz +0.885 bei Traufkaesten z 36.0..38.16 (Ueberstand 1,12 m) -> VERWORFEN (Grund 'Traufkante'), Abbildung danach an allen Traufen 0
  G  gleiche Korrektur tief (z 18, wie 1129b -x) -> bleibt angenommen (Traufe unberuehrt)
  U  Traufring ringsum gleich verschoben (alle vier Seiten gleiche Korrektur ueber die ganze Seite) -> bleibt (Gerade bleibt Gerade)
  S  Schwelle = Druckmindestmass MINMM x SCALE (0,8 mm x 87 = 0,0696 m), nicht fest
  B  bauteile.hoehen_aus_json wendet eine Datei mit welliger Traufe NICHT an (alte JSONs aus frueheren Laeufen), Beleg ROT im elemente-Eintrag
  N  ohne Traufkasten-Beleg -> keine Pruefung (None), Korrektur bleibt
Nur CPU, < 5 s. Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_traufe_gerade.py
"""
import sys, os, json, copy
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hoehen_angleich as HA
from pfade import temp_ordner

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


SR = [dict(achse="+x", i=0, sg=1.0, j=1, mitte=-1.8425, r_wand=5.2233), dict(achse="-x", i=0, sg=-1.0, j=1, mitte=-1.8425, r_wand=5.8864),
      dict(achse="+y", i=1, sg=1.0, j=0, mitte=16.535, r_wand=4.6638), dict(achse="-y", i=1, sg=-1.0, j=0, mitte=16.535, r_wand=6.9951)]
ANKER = [dict(achse="+x", z=36.273, t0=10.22, t1=20.22), dict(achse="+x", z=39.608, t0=14.22, t1=17.22), dict(achse="+x", z=34.777, t0=14.22, t1=17.22)]
ELEM = [dict(seite="dach", element="Traufkasten -d aus Fotos: Ueberstand 1.12 m vor dem Wandanschluss, Aussenkante z 37.72 m, Wandanschluss z 36.04 m",
             ueberstand=1.12, z_wand=36.04, z_oben=37.72, z_unten=None),
        dict(seite="dach", element="Traufkasten +d aus Fotos: Ueberstand 1.00 m vor dem Wandanschluss, Aussenkante z 38.16 m, Wandanschluss z 36.00 m",
             ueberstand=1.0, z_wand=36.0, z_oben=38.16, z_unten=37.56),
        dict(seite="wand", element="Gesims f00 z 27.70-27.98 m")]


def korr(achse="+x", z=36.787, dz=0.885, t0=9.22, t1=22.22):
    return dict(achse=achse, z=z, dz=dz, t0=t0, t1=t1, stuetze=0.69, angenommen=True, grund="Wolke +0.84 m und Fotokanten +0.92 m einig", bauteile=[])


def main():
    if not hasattr(HA, "traufen_gerade_pruefen") or not hasattr(HA, "traufe_aus_elementen"):
        pruef(False, "hoehen_angleich.traufen_gerade_pruefen/traufe_aus_elementen fehlen (Guard 'Traufkante = Gerade' nicht gebaut)"); print(f"{F} FEHLER"); return 1
    T = HA.traufe_aus_elementen(ELEM)
    pruef(T is not None and abs(T["z_lo"] - 36.0) < 1e-6 and abs(T["z_hi"] - 38.16) < 1e-6 and abs(T["ueberstand"] - 1.12) < 1e-6, f"Traufband aus Traufkasten-Belegen: {T}")
    pruef(HA.traufe_aus_elementen([ELEM[2]]) is None, "N ohne Traufkasten-Beleg -> None (keine Pruefung)")
    S = HA.traufe_schwelle()
    pruef(abs(S - 0.8 * 87 / 1000.0) < 1e-9, f"S Schwelle hergeleitet = MINMM x SCALE = {S:.4f} m")
    os.environ["MINMM"] = "0.4"; S2 = HA.traufe_schwelle(); del os.environ["MINMM"]
    pruef(abs(S2 - 0.4 * 87 / 1000.0) < 1e-9, f"S Schwelle folgt MINMM ({S2:.4f} m)")

    # R: Befund 1129b
    K = [korr()]; A = copy.deepcopy(ANKER)
    vor = HA.traufe_rest(dict(korrekturen=K, anker=A, seiten_rahmen=SR), SR, T)
    pruef(vor["rest_max"] > 0.25, f"R vorher (1129b nachgebaut): Traufe Rest {vor['rest_max']:.2f} m an {vor['seite']} (Befund 0,3..0,8)")
    meld = HA.traufen_gerade_pruefen(K, A, SR, T, S)
    pruef(not K[0]["angenommen"] and "Traufkante" in K[0]["grund"], f"R Korrektur +x z36.79 verworfen: {K[0]['grund'][-160:]}")
    pruef(any("ROT" in m for m in meld), f"R rote Meldung: {meld[:1]}")
    nach = HA.traufe_rest(dict(korrekturen=K, anker=A, seiten_rahmen=SR), SR, T)
    pruef(nach["rest_max"] <= S, f"R nachher Traufe Rest {nach['rest_max']:.3f} m <= {S:.3f}")
    pruef(any(a.get("fest") == "verworfen" and a["z"] == 36.787 for a in A), "R verworfene Linie wird Anker (bleibt, wo die Fotos sie hatten)")

    # G: tiefe Korrektur bleibt
    K = [korr(z=18.039, dz=0.617, t0=11.22, t1=17.22)]
    meld = HA.traufen_gerade_pruefen(K, copy.deepcopy(ANKER), SR, T, S)
    pruef(K[0]["angenommen"] and not meld, "G Korrektur z 18 (weit unter der Traufe) bleibt angenommen, keine Meldung")

    # U: ganzer Traufring gleich verschoben -> bleibt Gerade
    K = [korr(achse=s["achse"], z=37.0, dz=0.3, t0=-20.0, t1=40.0) for s in SR]
    meld = HA.traufen_gerade_pruefen(K, [], SR, T, S)
    pruef(all(q["angenommen"] for q in K) and not meld, f"U ringsum gleiche Verschiebung bleibt ({meld[:1]})")

    # B: Generator wendet alte JSON mit welliger Traufe nicht an
    try:
        from manifold3d import Manifold
        d = temp_ordner("test_traufe_gerade_"); os.makedirs(os.path.join(d, "audit"), exist_ok=True)
        GQ_ = dict(id="fm:hoehen_angleich:t", werkzeug="hoehen_angleich", art="foto", n_fotos=12)   # 29.11.2026 Quelle als Feld: Korrektur MIT Foto-Messung, damit der Guard (nicht die Pflicht) urteilt
        json.dump(dict(korrekturen=[dict(korr(), gestalt_quelle=GQ_)], anker=ANKER, seiten_rahmen=SR), open(os.path.join(d, "audit", "hoehen_angleich.json"), "w"))
        json.dump(ELEM, open(os.path.join(d, "elemente.json"), "w"))
        import bauteile
        K0 = Manifold.cube((10.0, 12.0, 38.0)).translate((-7.0, 10.0, 0.0))
        K1, bel = bauteile.hoehen_aus_json(K0, os.path.join(d, "audit", "hoehen_angleich.json"))
        pruef(abs(K1.volume() - K0.volume()) < 1e-6 and any("ROT" in b.get("element", "") and "Hoehenangleich" not in b.get("element", "") for b in bel),
              f"B Generator: wellige Traufe nicht gebaut, Beleg ROT ({[b.get('element') for b in bel][:1]})")
    except ImportError as ex:
        pruef(False, f"B manifold3d fehlt ({ex})")
    print(f"{F} FEHLER" if F else "alle Pruefungen bestanden")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
