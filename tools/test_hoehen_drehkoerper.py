#!/usr/bin/env python3
"""test_hoehen_drehkoerper.py - Hoehen-Angleich darf einen DREHKOERPER (Rundturm, Treppenturm mit Kegeldach) nicht schief ziehen (10.12.2026).

Anlass (Kurzkette kurz_20261210_030824, Finder-Fleck rest_rueckschritt [2.1, 23.8, 11.7] Schwere 2,23): Treppenturm-Haubenfuss mit dunklem Spalt und schiefer
Traufe. Datei-Spur auf den Eingaben des Laufs: alter und neuer kneifkanten_schliessen zeigen den Spalt GLEICH (Kneif-Obergrenze widerlegt). Ursache:
audit/hoehen_angleich.json Korrektur '+x z 11.777 dz -0.417 t 21.34..24.34' (angenommen, Bauteile 'Rundkoerper bei x 1.48 y 22.81 ... Kegeldach Traufe') -
die letzte Bauabbildung (bauteile.hoehen_aus_json, warp_batch) senkt nur den Teil des Traufrings im t-Fenster: Ring kippt, Haube klafft vom Schaft.
Klasse: "Nachtraegliche Hoehenabbildung verformt ein Bauteil mit fester Form" - Geschwister des Kreis-Guards (Uhr, senkrechter Kreis, ABW65 06.12.) und des
Traufe-Guards (29.11.). Der Kreis-Guard kannte nur Kreise IN der Wand; ein Drehkoerper hat waagerechte Kreise (Achse senkrecht) ueber seine ganze Hoehe.
  K  hoehen_angleich.kreise_rund_pruefen: Kreis mit senkrechter Achse (n = [0, 0, 1], Hoehenbereich mitte_z..z1) - Korrektur, die einen Ring ungleich verschiebt,
     wird verworfen (ROT KREIS-RUND); gleichmaessige Verschiebung des ganzen Rings / Korrektur weit weg bleibt angenommen; senkrechter Kreis (Uhr) unveraendert.
  B  bauteile.drehkoerper_aus_wolkenrest: Rundkoerper-Beleg traegt Feld 'kreis' (Achse senkrecht, r = groesster Radius inkl. Traufe, z 0..Traufe/Spitze) und
     meldet ihn in KREISE_GEBAUT (Guard auch beim ersten Bau nach dem Fix).
  G  Generator-Schritt hoehen_aus_json mit der ALTEN JSON des Laufs (angenommen=True): Traufring des Turms bleibt waagerecht, Bericht nicht stumm.
Zahlen aus kurz_20261210_030824/repo/modelle/schwabentor-1122/audit (hoehen_angleich.json seiten_rahmen +x, Korrektur; elemente.json Rundkoerper/Kegeldach).
Nur CPU, < 20 s. Aufruf: ~/.venvs/rcpark/bin/python -W ignore -I tools/test_hoehen_drehkoerper.py   (braucht manifold3d)
Verwandt: tools/test_hoehen_kreis.py (Uhr), tools/test_hoehen_veto.py.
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


SR = [dict(achse="+x", i=0, sg=1.0, j=1, mitte=-1.9131300449371338, r_wand=5.262094497680664),
      dict(achse="-x", i=0, sg=-1.0, j=1, mitte=-1.9131300449371338, r_wand=5.8261260986328125)]
XT, YT, RS, ZT, RT, ZS = 1.48, 22.81, 1.67, 11.90, 1.93, 14.30          # Treppenturm: Achse, Schaft r, Traufe z/r, Spitze


def korr_haube(dz=-0.417):
    gq = GQ.messung("hoehen_angleich", n_fotos=5, achse="+x", z=11.36, punkte=200)
    return dict(achse="+x", z=11.777, dz=dz, t0=21.34, t1=24.34, stuetze=1.0, angenommen=True, bauteile=[], gestalt_quelle=gq, grund="Fotokanten -0.42 m (5 Fotos)")


def korr_fern():
    gq = GQ.messung("hoehen_angleich", n_fotos=10, achse="-x", z=10.259, punkte=300)
    return dict(achse="-x", z=9.992, dz=0.267, t0=16.34, t1=21.34, stuetze=0.2, angenommen=True, bauteile=[], gestalt_quelle=gq, grund="Fotokanten +0.27 m (10 Fotos)")


def turm_kreis():
    return dict(element="Rundkoerper Treppenturm", mitte=[XT, YT, 0.0], n=[0.0, 0.0, 1.0], r=RT, z1=ZS)


def main():
    print("test_hoehen_drehkoerper:")
    from manifold3d import Manifold as M
    import bauteile as BT
    R0 = temp_ordner("test_hoehen_drehkoerper_"); au = os.path.join(R0, "audit"); os.makedirs(au, exist_ok=True)
    # --- K: Guard
    korr = [korr_haube(), korr_fern()]; anker = []
    try: meld = HA.kreise_rund_pruefen(korr, anker, SR, [turm_kreis()], HA.traufe_schwelle())
    except Exception as ex: meld = [f"AUSNAHME {type(ex).__name__}: {ex}"]
    pruef(not korr[0]["angenommen"] and any("KREIS-RUND" in m for m in meld), f"K: Korrektur +x z 11,78 -0,42 (t 21..24) am Traufring verworfen, rot ({[m[:110] for m in meld]})")
    pruef(korr[1]["angenommen"], "K: Korrektur -x z 9,99 (andere Seite, Turm ausserhalb) bleibt angenommen")
    k2 = [korr_haube(dz=-0.03)]; m2 = HA.kreise_rund_pruefen(k2, [], SR, [turm_kreis()], HA.traufe_schwelle())
    pruef(k2[0]["angenommen"] and not m2, f"K: Verformung unter dem Druckmindestmass ({HA.traufe_schwelle():.3f} m) bleibt angenommen")
    kr_u = dict(element="Uhr", mitte=[3.32, 15.50, 32.35], n=[0.99956, 0.029656], r=2.52)
    try: ru_ = HA.kreis_rest(dict(korrekturen=[korr_haube()], anker=[], seiten_rahmen=SR), kr_u)
    except Exception as ex: ru_ = 99.0; print("      ", type(ex).__name__, ex)
    pruef(ru_ < 1e-9, f"K: senkrechter Kreis (Uhr, 2-D-Normale) unveraendert gerechnet (Rest {ru_:.3f}, weit weg = 0)")
    # --- B: Beleg des Rundkoerpers traegt den waagerechten Kreis
    P = [[z, RS] for z in np.arange(0.25, ZT - 0.2, 0.5).round(3).tolist()]
    dach = dict(gueltig=True, z_traufe=ZT, r_traufe=RT, z_spitze=ZS, quelle="test")
    kj = os.path.join(au, "koerper_auto.json")
    json.dump(dict(haufen=[dict(id="rund0", form="rund", kreis=dict(x=XT, y=YT, rest=0.0), profil=P, dach=dach, punkte=100)]), open(kj, "w"))
    getattr(BT, "KREISE_GEBAUT", []).clear()
    with contextlib.redirect_stdout(io.StringIO()): kt, bel = BT.drehkoerper_aus_wolkenrest(M.cube((4.0, 4.0, 13.0)).translate((XT + 1.55, YT - 2.0, 0.0)), kj)
    kb = [b["kreis"] for b in bel if str(b.get("element", "")).startswith("Rundkoerper") and isinstance(b.get("kreis"), dict)]
    ok_b = bool(kb) and np.allclose(kb[0]["mitte"][:2], [XT, YT], atol=1e-3) and abs(float(kb[0]["n"][2]) - 1.0) < 1e-9 and float(kb[0]["r"]) >= RT - 1e-6 and float(kb[0].get("z1", 0)) >= ZT
    pruef(ok_b, f"B: Rundkoerper-Beleg hat waagerechten 'kreis' (Achse, r >= Traufe, bis Traufe/Spitze): {kb[:1]}")
    pruef(any(abs(float(k.get("n", [0, 0, 0])[-1]) - 1.0) < 1e-9 for k in getattr(BT, "KREISE_GEBAUT", []) if len(k.get("n", [])) == 3),
          "B: Drehkoerper in KREISE_GEBAUT gemeldet (Guard beim ersten Bau)")
    # --- G: Generator-Schritt mit der alten JSON
    jp = os.path.join(au, "hoehen_angleich.json")
    json.dump(dict(korrekturen=[korr_haube()], anker=[], seiten_rahmen=SR), open(jp, "w"))
    json.dump([dict(seite="wand", element="Rundkoerper rund0", kreis=turm_kreis())], open(os.path.join(R0, "elemente.json"), "w"))
    turm = M.cylinder(ZT, RS, RS, 96).translate((XT, YT, 0.0)) + M.cylinder(0.07, RT, RT, 96).translate((XT, YT, ZT - 0.07)) + M.cylinder(ZS - ZT, RT, 0.05, 96).translate((XT, YT, ZT))

    def traufe_schief(k):                                                 # Unterkante des Traufbretts je Himmelsrichtung (Strahl von aussen unter den Ueberstand)
        zs = []
        for w in np.linspace(0, 2 * np.pi, 16, endpoint=False):
            c, s = np.cos(w), np.sin(w); r_ = 0.5 * (RS + RT)
            b = k.trim_by_plane((c, s, 0.0), float(c * XT + s * YT + r_ - 0.02)).trim_by_plane((-c, -s, 0.0), -float(c * XT + s * YT + r_ + 0.02))
            b = b.trim_by_plane((0.0, 0.0, 1.0), 10.5)
            if not b.is_empty(): zs.append(b.bounding_box()[2])
        return (max(zs) - min(zs)) if zs else 99.0
    GQ.zuruecksetzen(); getattr(BT, "KREISE_GEBAUT", []).clear()
    s0 = traufe_schief(turm)
    with contextlib.redirect_stdout(io.StringIO()): k1, bel1 = BT.hoehen_aus_json(turm, jp)
    s1 = traufe_schief(k1)
    pruef(s1 < HA.traufe_schwelle(), f"G: Traufring bleibt waagerecht - Hoehenspanne der Traufunterkante {s1:.3f} m (vorher {s0:.3f}, Schwelle {HA.traufe_schwelle():.3f})")
    pruef(any("KREIS-RUND" in str(b.get("element", "")) for b in bel1), f"G: Bericht nicht stumm ({[str(b.get('element'))[:90] for b in bel1]})")
    print(f"test_hoehen_drehkoerper: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
