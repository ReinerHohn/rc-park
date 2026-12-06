#!/usr/bin/env python3
"""test_hoehen_kreis.py - Hoehen-Angleich darf ein RUNDES Bauteil nicht verformen (Kreis bleibt Kreis; Befund ABW65 Nord-Uhr eifoermig, 06.12.2026).

Anlass (Kettenlauf auto12051636, audit/hoehen_angleich.json): Zug '+x z 29.73 t 14.34..17.34 vz +1' = UNTERE TANGENTE der Nord-Uhr f00 (Mitte z 32,262,
r 2,5235 -> Unterkante 29,74) wurde als waagerechte Linie gezaehlt; Fotokanten-Spitze bei z 30,425 (4 Fotos, Wolke ohne Linie -> kein Veto) -> Korrektur
+0,695 m angenommen. bauteile.hoehen_aus_json (letzter Bauschritt, warp_batch) schob die Unterseite des Zifferblatts 0,7 m hoch: Ring unten weg, Uhr eifoermig
(neben_detail_uhr_f00.jpg; Strahlprofil des STL: Ring fehlt unter z 30,5, nur die Uhr allein + dieselbe JSON reproduziert das Bild).
Klasse: "Nachtraegliche Hoehenabbildung verformt ein Bauteil mit fester Form" (Geschwister des Traufe-Guards 29.11.: Traufe bleibt Gerade).
  B  Beleg: bauteile.uhren_aus_json schreibt je Uhr das Feld 'kreis' (mitte x/y/z im Modellrahmen, n, r) - Form fuer den Guard, kein neues Mass.
  K  hoehen_angleich.kreise_rund_pruefen: Korrektur, die den Kreis um mehr als das Druckmindestmass (traufe_schwelle, MINMM x SCALE) ungleich verschiebt,
     wird verworfen (angenommen=False, Anker 'verworfen', Meldung ROT KREIS-RUND); eine Korrektur weit weg (Gesims z 11,8, andere t) bleibt angenommen.
  G  Generator mit der ALTEN JSON des Laufs (angenommen=True) + elemente.json mit 'kreis': Scheibe bleibt rund (Unterkante bleibt 29,74), Bericht nicht stumm.
Nur CPU, < 10 s. Aufruf: ~/.venvs/rcpark/bin/python -W ignore -I tools/test_hoehen_kreis.py  (braucht manifold3d)
Verwandt: tools/test_hoehen_veto.py (Generator mit alter JSON), tools/test_hoehen_angleich.py (Stufe), tools/test_uhr_ein_mass.py (Uhr-Beleg).
Vorlaeufer: Traufe-Guard hoehen_angleich.traufen_gerade_pruefen (29.11.2026, Kette 1129b) - dieselbe Pruefung fuer eine Gerade statt einen Kreis.
"""
import sys, os, io, json, contextlib
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import hoehen_angleich as HA
import gestalt_quelle as GQ

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


# Zahlen aus dem Lauf auto12051636 (audit/uhren_auto.json f00, hoehen_angleich.json seiten_rahmen +x / Korrektur z 29.73)
O, D, N = [3.736338765143183, 15.285188595694338], [-0.029655713502864632, 0.999560172604249], [0.999560172604249, 0.029655713502864632]
U_, Z_, R_ = 0.143, 32.262, 2.5235
SR = [dict(achse="+x", i=0, sg=1.0, j=1, mitte=-1.8657586574554443, r_wand=5.226345062255859)]


def korr_tangente():
    gq = GQ.messung("hoehen_angleich", n_fotos=4, achse="+x", z=30.425, punkte=162)
    return dict(achse="+x", z=29.73, dz=0.695, t0=14.34, t1=17.34, stuetze=0.333, angenommen=True, bauteile=[], gestalt_quelle=gq, grund="Fotokanten +0.69 m (4 Fotos)")


def korr_fern():
    gq = GQ.messung("hoehen_angleich", n_fotos=7, achse="+x", z=11.6, punkte=500)
    return dict(achse="+x", z=11.78, dz=-0.18, t0=21.34, t1=25.34, stuetze=0.8, angenommen=True, bauteile=[], gestalt_quelle=gq, grund="Fotokanten -0.18 m (7 Fotos)")


def main():
    print("test_hoehen_kreis:")
    from manifold3d import Manifold as M
    import bauteile as BT
    R0 = temp_ordner("test_hoehen_kreis_"); au = os.path.join(R0, "audit"); os.makedirs(au, exist_ok=True)
    # --- B: Uhr-Beleg traegt die Kreisform (einfacher Zweig ohne Zifferblatt-npz; Vektor-Zweig: gleicher Code-Pfad fuer das Feld, Test G nutzt das Feld)
    uj = os.path.join(au, "uhren_auto.json")
    json.dump({"f00": dict(o=O, d=D, n=N, uhren=[dict(u=U_, z=Z_, d_aussen=2 * R_, d_innen=3.18)])}, open(uj, "w"))
    with contextlib.redirect_stdout(io.StringIO()): _, bel = BT.uhren_aus_json(M(), uj)
    kr = (bel[0].get("kreis") if bel else None) or {}
    mx = np.array(O) + U_ * np.array(D)
    pruef(bool(kr) and abs(float(kr.get("r", 0)) - R_) < 1e-6 and np.allclose(kr.get("mitte", [0, 0, 0])[:2], mx, atol=0.5) and abs(kr.get("mitte", [0, 0, 0])[2] - Z_) < 1e-6
          and np.allclose(kr.get("n", [0, 0]), N, atol=1e-6), f"B: Uhr-Beleg hat Feld 'kreis' (mitte {kr.get('mitte')}, n {kr.get('n')}, r {kr.get('r')})")
    fe_ = [x for x in ("quelle", "mitte_u", "mitte_z", "d_aussen", "d_innen", "hinweis") if not bel or x not in bel[0]]
    pruef(not fe_, f"B: uebrige Beleg-Felder unveraendert vorhanden (fehlen: {fe_})")
    kreis = dict(element="Uhr f00", mitte=[float(mx[0]), float(mx[1]), Z_], n=N, r=R_) if not kr else dict(kr, element="Uhr f00")
    # --- K: Guard in der Stufe
    if not hasattr(HA, "kreise_rund_pruefen"): pruef(False, "K: HA.kreise_rund_pruefen fehlt (Tangente der Uhr als waagerechte Linie verschoben, Uhr eifoermig)")
    else:
        korr = [korr_tangente(), korr_fern()]; anker = []
        meld = HA.kreise_rund_pruefen(korr, anker, SR, [kreis], HA.traufe_schwelle())
        pruef(not korr[0]["angenommen"] and any("KREIS-RUND" in m for m in meld) and any(a.get("fest") == "verworfen" for a in anker),
              f"K: Tangente z 29,73 +0,70 verworfen, rot gemeldet ({[m[:120] for m in meld]})")
        pruef(korr[1]["angenommen"], "K: Korrektur weit weg (z 11,78, t 21..25) bleibt angenommen (kein Fehlalarm)")
        k2 = [korr_tangente()]; k2[0]["dz"] = 0.03; m2 = HA.kreise_rund_pruefen(k2, [], SR, [kreis], HA.traufe_schwelle())
        pruef(k2[0]["angenommen"] and not m2, f"K: Verformung unter dem Druckmindestmass ({HA.traufe_schwelle():.3f} m) bleibt angenommen")
        pruef(HA.kreise_aus_elementen([dict(element="Uhr f00", kreis=kreis), dict(element="Gesims")]) == [dict(kreis, element="Uhr f00")] if hasattr(HA, "kreise_aus_elementen") else False,
              "K: kreise_aus_elementen liest nur Belege mit Feld 'kreis'")
    # --- G: Generator mit der ALTEN JSON (angenommen=True) + elemente.json mit 'kreis' (liegt neben audit/ wie im Objektordner)
    jp = os.path.join(au, "hoehen_angleich.json")
    json.dump(dict(korrekturen=[korr_tangente()], anker=[], seiten_rahmen=SR), open(jp, "w"))
    json.dump([dict(seite="wand", element="Uhr f00 (Durchmesser 5.05 m): Zifferblatt", mitte_z=Z_, kreis=kreis)], open(os.path.join(R0, "elemente.json"), "w"))
    tv = np.array([-N[1], N[0], 0.0]); nv = np.array([N[0], N[1], 0.0]); c = np.array([mx[0], mx[1], Z_])
    Rm = np.c_[tv, np.array([0.0, 0.0, 1.0]), nv]                         # lokal (t, z, n) -> Modellrahmen
    wand = M.cube((12.0, 40.0, 0.5)).translate((-6.0, 0.0, -0.5)).transform(np.c_[Rm, [mx[0], mx[1], 0.0]])
    scheibe = M.cylinder(0.1, R_, R_, 128).transform(np.c_[Rm, c])         # Scheibe vor der Wand, Achse = n
    k0 = wand + scheibe
    unterkante = lambda k: k.trim_by_plane((float(nv[0]), float(nv[1]), 0.0), float(c[:2] @ nv[:2]) + 0.02).bounding_box()[2]
    GQ.zuruecksetzen(); getattr(BT, "KREISE_GEBAUT", []).clear()             # G1: nur elemente.json (Lauf-Register leer)
    with contextlib.redirect_stdout(io.StringIO()): k1, bel = BT.hoehen_aus_json(k0, jp)
    pruef(abs(unterkante(k1) - (Z_ - R_)) < 0.03, f"G: Scheibe bleibt rund - Unterkante {unterkante(k1):.3f} (Soll {Z_ - R_:.3f}, alte JSON verschob +0,70)")
    pruef(any("KREIS-RUND" in str(b.get("element", "")) for b in bel), f"G: Bericht nicht stumm ({[str(b.get('element'))[:90] for b in bel]})")
    # G2: erster Bau nach dem Fix - elemente.json des Standes OHNE 'kreis' (Kurzkette auf eingefrorenem Stand); die Uhr dieses Laufs meldet ihren Kreis selbst
    json.dump([dict(seite="wand", element="Uhr f00 (Durchmesser 5.05 m)", mitte_z=Z_)], open(os.path.join(R0, "elemente.json"), "w"))
    getattr(BT, "KREISE_GEBAUT", []).clear()
    with contextlib.redirect_stdout(io.StringIO()): BT.uhren_aus_json(M(), uj); k2, bel2 = BT.hoehen_aus_json(k0, jp)
    pruef(abs(unterkante(k2) - (Z_ - R_)) < 0.03, f"G2: ohne 'kreis' in elemente.json, Uhr im selben Lauf gebaut -> Scheibe bleibt rund (Unterkante {unterkante(k2):.3f})")
    print(f"test_hoehen_kreis: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
