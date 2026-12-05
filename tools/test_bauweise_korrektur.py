#!/usr/bin/env python3
"""test_bauweise_korrektur.py - BAUWEISE: Hoehenangleich-Korrekturen sind keine Bauteile, Bezug gepaart umgezaehlt, Schummelschutz (TOR84, 05.12.2026).

Anlass: Kurzkette tor84-stufigkeit (Veto-Sperre e35b169f6) meldete 'BAUWEISE gesunken 69/76 -> 63/70', obwohl kein Bauteil fehlte: die 6 per rotem
Wolken-Veto verworfenen 'Hoehenangleich: Linie ...'-Eintraege hatten als vektor_fotomass gezaehlt (Korrektur verformt vorhandene Bauteile, warp z).
  K  Hoehenangleich-Eintrag (alt ohne rolle: quelle tools/hoehen_angleich.py / gestalt_quelle hoehen_angleich; neu rolle 'korrektur') -> nicht in x, nicht in N.
  P  Bezug mit alter Regel (r1, Eintragsliste) wird gepaart umgezaehlt -> Veto-Sperre (Korrektur faellt weg) ist KEIN Rueckschritt; Log-Zeile UMGEZAEHLT.
  B  Bestand-Format (elemente_vektor) ebenso umzaehlbar.
  S  SCHUMMELSCHUTZ: faellt ein ECHTES Bauteil weg (Gesims), bleibt es Rueckschritt (rc 5) - auch gegen den umgezaehlten Bezug.
Nur CPU, < 5 s. Aufruf: python3 -I tools/test_bauweise_korrektur.py
"""
import sys, os, io, json, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import bauweise_bilanz as BB
import gestalt_quelle as GQ

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def gesims(i=0):
    return dict(seite="wand", element=f"Gesims f01 z 26.86-27.48 m #{i}", quelle="tools/linien_bauteile.py: waagerechte Fotokanten (Ebenen-Sweep, 48 Fotos)",
                gestalt_quelle=GQ.messung("linien_bauteile", n_fotos=48))


def angleich(rolle=True):
    e = dict(seite="+y", element="Hoehenangleich: Linie z 26.77 t -7.9..4.1 um +0.62 m", quelle="tools/hoehen_angleich.py: Fotokanten +0.62 m (13 Fotos)",
             bauteile=["Gesims f01"], gestalt_quelle=GQ.messung("hoehen_angleich", n_fotos=13))
    if rolle: e["rolle"] = "korrektur"
    return e


def lauf(od, EL, vergleich):
    json.dump(EL, open(os.path.join(od, "elemente.json"), "w"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out): rc = BB.main([od, "--aus", os.path.join(od, "audit", "bb.json"), "--vergleich", vergleich])
    return rc, out.getvalue(), json.load(open(os.path.join(od, "audit", "bb.json")))


def main():
    print("test_bauweise_korrektur:")
    pruef(GQ.gueltig(gesims()["gestalt_quelle"])[0], "Vorbedingung: Gesims hat gueltige gestalt_quelle (zaehlt als Vektor)")
    for alt in (False, True):
        k, g = BB.klasse(angleich(rolle=not alt))
        pruef(k == "vorgang", f"K: Hoehenangleich ({'alt ohne rolle' if alt else 'rolle korrektur'}) -> vorgang, nicht in x/N ({k}: {g[:70]})")
    od = temp_ordner("test_bauweise_korrektur_"); os.makedirs(os.path.join(od, "audit"), exist_ok=True)
    # Bezug nach ALTER Regel r1 (so stand er im Stand/Bestand): Gesims + 2 Korrekturen als vektor_fotomass
    r1 = dict(x=3, N=3, elemente=[dict(name="Gesims f01 z 26.86-27.48 m #0", klasse="vektor_fotomass", werkzeug="linien_bauteile"),
                                  dict(name="Hoehenangleich: Linie z 26.77 t -7.9..4.1 um +0.62 m", klasse="vektor_fotomass", werkzeug="hoehen_angleich"),
                                  dict(name="Hoehenangleich: Linie z 19.64 t 11.3..15.3 um -0.98 m", klasse="vektor_fotomass", werkzeug="hoehen_angleich")])
    rp = os.path.join(od, "bezug_r1.json"); json.dump(r1, open(rp, "w"))
    # P: Veto sperrt beide Korrekturen -> nur das Gesims bleibt: kein Rueckschritt (alt: 1 < 3 = ROT)
    rc, log, B = lauf(od, [gesims()], rp)
    pruef(rc == 0 and B["x"] == 1 and B["N"] == 1, f"P: Korrekturen verworfen, Gesims da -> gruen ({B['x']}/{B['N']}, rc {rc})")
    pruef("BAUWEISE BEZUG UMGEZAEHLT" in log and "3/3 -> 1/1" in log, f"P: Log zeigt gepaarte Umzaehlung: {[l for l in log.splitlines() if 'UMGEZAEHLT' in l][:1]}")
    pruef(B.get("regel") == getattr(BB, "REGEL", "fehlt") and (B.get("bezug") or {}).get("x_gespeichert") == 3, f"P: Ausgabe traegt Regel {B.get('regel')} + gespeicherten Bezug")
    # angenommene Korrektur bleibt ebenfalls ausserhalb von x/N
    rc, log, B = lauf(od, [gesims(), angleich()], rp)
    pruef(rc == 0 and B["x"] == 1 and B["N"] == 1, f"P: angenommene Korrektur zaehlt nicht ({B['x']}/{B['N']})")
    # B: Bestand-Format
    bp = os.path.join(od, "bestand_r1.json"); json.dump(dict(x=3, N=4, elemente_vektor=r1["elemente"]), open(bp, "w"))
    rc, log, B = lauf(od, [gesims()], bp)
    pruef(rc == 0 and (B.get("bezug") or {}).get("x") == 1 and (B.get("bezug") or {}).get("N") == 2, f"B: Bestand umgezaehlt 3/4 -> {(B.get('bezug') or {}).get('x')}/{(B.get('bezug') or {}).get('N')}")
    # S: echtes Bauteil faellt weg -> weiter ROT, egal wie viele Korrekturen dazukommen
    turm = dict(seite="wand", element="Turmkoerper", quelle="tools/turm_vektor.py", gestalt_quelle=GQ.messung("linien_bauteile", n_fotos=9))
    r1b = dict(r1, x=4, N=4, elemente=r1["elemente"] + [dict(name="Turmkoerper", klasse="vektor_fotomass", werkzeug="linien_bauteile")])
    rpb = os.path.join(od, "bezug_r1b.json"); json.dump(r1b, open(rpb, "w"))
    rc, log, B = lauf(od, [turm, angleich(), angleich(rolle=False)], rpb)
    pruef(rc == BB.RC_ROT and "BAUWEISE ROT" in log, f"S: Gesims fehlt (Turm + 2 Korrekturen da) -> Rueckschritt ROT (x {B['x']} < Bezug 2, rc {rc})")
    rc, log, B = lauf(od, [angleich(), angleich(rolle=False)], rp)
    pruef(rc == BB.RC_ROT and "BAUWEISE ROT" in log, f"S: nur noch Korrekturen (0 Bauteile) -> ROT statt 'nicht geprueft' (rc {rc})")
    r2 = dict(regel=BB.REGEL, x=2, N=2, elemente=[dict(name="Gesims A", klasse="vektor_fotomass", werkzeug="linien_bauteile"),
                                                  dict(name="Gesims B", klasse="vektor_fotomass", werkzeug="linien_bauteile")])
    rp2 = os.path.join(od, "bezug_r2.json"); json.dump(r2, open(rp2, "w"))
    rc, log, B = lauf(od, [gesims()], rp2)
    pruef(rc == BB.RC_ROT and "UMGEZAEHLT" not in log, f"S: gleiche Regel, 1 von 2 Gesimsen weg -> ROT ohne Umzaehlung (rc {rc})")
    pruef(not BB.kein_bauteil(dict(name="Gesims f01", werkzeug="linien_bauteile")), "S: kein_bauteil erkennt nur Korrekturen, nie ein Gesims")
    gl = dict(seite="wand", element="Feinrelief mono w01_mono_q_kb.npz: Feinrauschen ohne Fotokante geglaettet (1 % der Zellen, Fenster 10 cm)",
              quelle="tools/relief_kantenglatt.py (triangulierte Fotokanten der Wandebene, ebenen.json; Quaderraster bleibt)", gestalt_quelle=GQ.messung("putz_wandbild", n_fotos=5))
    k, g = BB.klasse(gl)
    pruef(k == "vorgang", f"F: Glaett-Bericht (Feinrelief ... geglaettet) ist kein Bauteil, auch ohne stein_max nicht in N ({k})")
    pruef(not BB.kein_bauteil(dict(name="Feinrelief mono w01_mono_q.npz: 1.36 m2 Relief", werkzeug="putz_wandbild")), "F: die Reliefplatte selbst bleibt gezaehlt")
    print(f"test_bauweise_korrektur: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
