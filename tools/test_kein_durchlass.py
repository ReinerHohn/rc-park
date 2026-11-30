#!/usr/bin/env python3
"""Test tools/kein_durchlass.py (30.11.2026, Irrfahrt-Bericht 2 E; < 2 s).
  A ROT-Probe (echt, falls vorhanden): Kettenbericht 1130b + seine ERGEBNIS-Zeile -> Durchlaesse (abdeckung_bauteile_urteil NICHT GEMESSEN, bestand_diff_ergebnis
    'nicht gemessen', endmodell_tor_urteil rot bei ok=True) werden gefunden.
  B ROT-Probe (synthetisch): Status konflikt / nicht geprueft / uebersprungen / ohne Referenz / ohne_urteil bei ok=True, Zeile ohne sie -> je ein Verstoss.
  C Kein Fehlalarm: Freitext 'uebersprungen: schon vermessen' in 'ende' ist kein Status; Stufe ok=False mit 'konflikt' steht schon rot.
  D Gruen: markieren() (wie gesamtkette.abschluss) + Zeile im Format der Kette -> 0 Verstoesse.
  E gesamtkette.py ruft markieren() vor der roten Liste und haengt B['durchlass_zeile'] an die ERGEBNIS-Zeile."""
import os, sys, json, re
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import kein_durchlass as KD

F = 0
BERICHT_1130B = "/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261130_054619/daten/gesamtkette_bericht.json"
LOG_1130B = "/media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main-1130b.log"


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def zeile_wie_kette(B, n_start):
    rot = [e for e in B["schritte"][n_start:] if e.get("ok") is False]
    return (f"ERGEBNIS DES LAUFS: {len(B['schritte']) - n_start} Stufen, " + (f"{len(rot)} NICHT in Ordnung: " + ", ".join(e["stufe"] for e in rot) if rot else "alle in Ordnung")
            + (f" - {B['durchlass_zeile']}" if B.get("durchlass_zeile") else ""))


def main():
    if os.path.exists(BERICHT_1130B) and os.path.exists(LOG_1130B):
        V = KD.pruefen(json.load(open(BERICHT_1130B)), KD.ergebnis_zeile_aus_log(LOG_1130B)); st = {v["stufe"] for v in V}
        pruef({"abdeckung_bauteile_urteil", "bestand_diff_ergebnis"} <= st, f"A ROT-Probe Lauf 1130b: {len(V)} Durchlaesse {sorted(st)}")
    else: print("  (A uebersprungen: Bericht/Log 1130b nicht vorhanden - B prueft synthetisch)")
    S = [dict(stufe="LAUF_START", ok=True),
         dict(stufe="hoehen_tor", ok=True, urteil="konflikt_foto_laser"),
         dict(stufe="handstand", ok=True, status="nicht geprueft: referenz fehlt"),
         dict(stufe="seiten_nachholen", ok=True, zeile="Nachholen UEBERSPRUNGEN"),
         dict(stufe="hand_vergleich", ok=True, urteil="ohne Referenz"),
         dict(stufe="stufigkeit", ok=True, ohne_urteil=True),
         dict(stufe="abdeckung_bauteile_urteil", ok=True, modus="melden", rot=["band_e119 NICHT GEMESSEN"]),
         dict(stufe="endmodell_tor_urteil", ok=True, modus="melden", rot=["rund_x NICHT BELEGT: Praezision 0.47 < 0.5"]),
         dict(stufe="loch_gewaende", ok=True, ende=["f04 fenster: uebersprungen: schon vermessen"]),
         dict(stufe="quellen_waechter_urteil", ok=False, urteil="konflikt", fehler="x")]
    B = dict(schritte=[dict(e) for e in S])
    V = KD.pruefen(B, zeile_wie_kette(B, 1)); st = sorted(v["stufe"] for v in V)
    soll = sorted(["hoehen_tor", "handstand", "seiten_nachholen", "hand_vergleich", "stufigkeit", "abdeckung_bauteile_urteil", "endmodell_tor_urteil"])
    pruef(st == soll, f"B ROT-Probe synthetisch: {len(V)} Verstoesse {st}")
    pruef("loch_gewaende" not in st and "quellen_waechter_urteil" not in st, "C kein Fehlalarm (Freitext in 'ende', Stufe schon rot)")
    notiz = lambda B_, name, ok, **k: B_["schritte"].append(dict(stufe=name, ok=ok, **k))
    KD.markieren(B, 1, notiz); z = zeile_wie_kette(B, 1); V2 = KD.pruefen(B, z)
    pruef(not V2 and "kein_durchlass" in z and "DURCHLASS ROT: hoehen_tor (konflikt)" in z, f"D gruen nach markieren(): {len(V2)} Verstoesse; Zeile ...{z[-160:]}")
    src = open(os.path.join(T, "gesamtkette.py")).read(); i_m = src.find('__import__("kein_durchlass").markieren(B, n_start, notiz)')
    i_rot = src.find('rot = [e for e in B["schritte"][n_start:] if e.get("ok") is False]'); i_erg = src.find('print(f"ERGEBNIS DES')
    pruef(0 < i_m < i_rot < i_erg and "durchlass_zeile" in src[i_erg:i_erg + 3000], "E gesamtkette: markieren() vor der roten Liste, DURCHLASS-Zeile in der ERGEBNIS-Zeile")
    print(f"test_kein_durchlass: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
