#!/usr/bin/env python3
"""test_teilbau_folgestufen.py - TOR103 (06.12.2026): Teilbau/Kurzkette zieht SPAETERE Stufen mit, die DIESELBE Datei schreiben wie eine laufende Stufe.
Fall: Sammel-Kurzkette kurz_20261206_200718 rechnete oeffnungen_bogen neu (schreibt audit/oeffnungen_auto.json frisch), liess aber bauplan_oeffnungen_wandbild
(Bogenform spitz aus dem Wandbild) und bauplan_bogen_gewaende (gewaende_band/_fugen/bogensteine IN dieselbe Datei) eingefroren -> deren Beitraege waren
weg (Bogen 'stich', kein Gewaendering, oeffnung_bogen_f01 F1 0.569 -> 0.351, BAUWEISE -2). Klasse: verlorene Anreicherung (Schreib-nach-Schreib) im Teilbau.
  1. folgestufen_schreibend: WAW-Folger wird mitgezogen (auch transitiv), reiner Leser NICHT, frueherer Schreiber NICHT, nicht teilbare Gruppe NICHT.
  2. Stufe des Standes ohne Spur-Eintrag -> 'unbekannt' (laut), nie still.
  3. Echter Stand + echte Spur (wenn vorhanden): planen(kurz=Stufen von kurz_20261206_200718) enthaelt bauplan_oeffnungen_wandbild + bauplan_bogen_gewaende.
"""
import os, sys, json, glob
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bauteil_schleife as BS

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


def main():
    print("1. folgestufen_schreibend (synthetisch, Muster des echten Falls)")
    reihe = ["fenster_ortho", "oeffnungen_bogen", "bauplan_nischen_fenster", "bauplan_oeffnungen_wandbild", "bauplan_bogen_gewaende", "bauplan_linien",
             "bauplan_eckstein", "bauplan_fremd"]
    spur = {"fenster_ortho": {"ausgaben": ["/d/fassade/fassaden.json"]},
            "oeffnungen_bogen": {"eingaben": ["/d/fassade/fassaden.json"], "ausgaben": ["/r/audit/oeffnungen_auto.json"]},
            "bauplan_nischen_fenster": {"eingaben": ["/r/audit/oeffnungen_auto.json"], "ausgaben": ["/r/audit/fenster_auto.json"]},
            "bauplan_oeffnungen_wandbild": {"ausgaben": ["/r/audit/oeffnungen_auto.json", "/r/audit/oeffnungen_kanten.json"]},
            "bauplan_bogen_gewaende": {"eingaben": ["/r/audit/oeffnungen_auto.json"], "ausgaben": ["/r/audit/oeffnungen_auto.json", "/r/audit/bogen_gewaende.json"]},
            "bauplan_linien": {"eingaben": ["/r/audit/oeffnungen_auto.json"], "ausgaben": ["/r/audit/linien_auto.json"]},
            "bauplan_eckstein": {"ausgaben": ["/r/audit/bogen_gewaende.json"]},          # transitiv: schreibt, was ein Mitgezogener schreibt
            "bauplan_fremd": {"ausgaben": ["/r/audit/oeffnungen_auto.json"]}}           # gleiche Datei, aber Gruppe nicht teilbar
    teilbar = lambda n: n != "bauplan_fremd"
    neu, unbekannt = BS.folgestufen_schreibend(reihe, {"oeffnungen_bogen"}, spur, teilbar)
    pruef("bauplan_oeffnungen_wandbild" in neu and "bauplan_bogen_gewaende" in neu, f"WAW-Folger mitgezogen ({sorted(neu)})")
    pruef("bauplan_eckstein" in neu, "transitiver WAW-Folger mitgezogen")
    pruef("bauplan_linien" not in neu and "bauplan_nischen_fenster" not in neu, "reiner Leser NICHT mitgezogen (veraltet bleibt Sache des vollen Laufs)")
    pruef("fenster_ortho" not in neu, "frueherer Schreiber nicht mitgezogen")
    pruef("bauplan_fremd" not in neu, "nicht teilbare Gruppe nicht mitgezogen")
    pruef(all(isinstance(v, str) and "oeffnungen_auto.json" in v for k, v in neu.items() if k != "bauplan_eckstein"), "Grund nennt die Datei")
    print("2. Stufe ohne Spur -> unbekannt")
    neu2, unb2 = BS.folgestufen_schreibend(reihe + ["bauplan_neu"], {"oeffnungen_bogen"}, spur, lambda n: True)
    pruef(unb2 == ["bauplan_neu"], f"spaetere Stufe ohne Spur gemeldet ({unb2})")
    neu3, unb3 = BS.folgestufen_schreibend(reihe, {"oeffnungen_bogen"}, {}, teilbar)
    pruef(not neu3 and len(unb3) >= 5, "ganz ohne Spur: nichts erfunden, alle Folgestufen unbekannt")

    print("3. echter Stand + Spur (Fall kurz_20261206_200718)")
    st = sorted(glob.glob(os.path.join(BS.WURZEL, "schwabentor-1122", "stand_*")))
    st = [s for s in st if os.path.exists(os.path.join(s, "stand.json"))]
    if not st or not BS.spur_pfad(st[-1], "schwabentor-1122"):
        print("    (uebersprungen: kein Stand oder keine stufen_spur.jsonl auf diesem Rechner)")
    else:
        kurz = ["fenster_ortho", "fenster_ortho_fein", "fenster_fein", "bauplan_ortsteine", "bauplan_schlitze", "oeffnungen_bogen", "oeffnungen_durchfahrt",
                "bauplan_oeffnungen_durchfahrt", "bauplan_durchfahrt_innen", "bauplan_linien"]
        P = BS.planen(st[-1], "kurzkette", HIER, kurz=kurz)
        pruef({"bauplan_oeffnungen_wandbild", "bauplan_bogen_gewaende"} <= set(P["laufen"]),
              f"Gewaende/Wandbild-Bogen laufen mit (mitgezogen: {sorted(P.get('mitgezogen') or {})})")
        pruef("bauplan_vorbauten" not in P["laufen"], "kein Leser-Rattenschwanz (nur Schreib-nach-Schreib)")
    print("FEHLER: " + "; ".join(FEHLER) if FEHLER else "alle Pruefungen bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
