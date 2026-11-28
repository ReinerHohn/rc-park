#!/usr/bin/env python3
"""Test EINGANGS-TOR mit Herkunft der Bestwerte (28.11.2026, Kette 1127b Exit 6; Verwandt: tools/test_bestand_tor.py Punkt 8; Vorlaeufer: keiner).
Befund: Bestwerte f01/f02/f03_wand (208883/30404/331940 Kantenpunkte) kamen aus Laeufen mit Code /media/oem/scan/rc-park_tmp/merge_probe34
(Kamerawahl je Zone 36f69b8e7, nie auf main); der Lauf von main rechnete die Ebenen nach altem Weg (+24 frontale Kameras) -> 94530/1911/116281.
Das Tor meldete nur 'EINGANG f02_wand:kantenpunkte 30404->1911' - die Ursache (fremder Code-Stand) musste per Log-Archaeologie gesucht werden.
  1. eingang_fortschreiben schreibt je neuem Maximum die Herkunft (Wurzel + Commit), Maximum bleibt.
  2. ROTE PROBE: Bestwert aus einem Commit, der nicht im laufenden Stand ist -> Zeile nennt 'nicht in diesem Code-Stand' + Wurzel.
  3. Bestwert aus dem laufenden Stand oder ohne Herkunft (Altbestand) -> Zeile unveraendert (merge_sperre/Tests lesen sie exakt).
  4. (28.11. abends, Kette 1128e/f aus main ohne merge-1128) code_hinweis: Zonen-Bestand aus fremdem Commit -> 'Lauf ohne Commit X des Bestands' (ROTE PROBE);
     Bestand aus laufendem Stand -> leer; Altbestand ohne 'code' -> Hinweis 'Herkunft unbekannt'."""
import os, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bestand_tor as BT

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

ST = BT.code_stand()
pruef(bool(ST.get("commit")) and os.path.isdir(ST["wurzel"]), f"0. code_stand liefert Wurzel + Commit ({ST.get('commit', '')[:9]})")
B = dict(eingang={"f02_wand:kantenpunkte": 1707})
BT.eingang_fortschreiben(B, {"f02_wand:kantenpunkte": 30404, "f03_wand:kantenpunkte": 330727}, dict(wurzel="/tmp/merge_probe34", commit="f" * 40))
h = B["eingang_herkunft"]
pruef(B["eingang"]["f02_wand:kantenpunkte"] == 30404 and h["f02_wand:kantenpunkte"]["commit"] == "f" * 40 and h["f03_wand:kantenpunkte"]["wurzel"] == "/tmp/merge_probe34",
      f"1. Maximum + Herkunft geschrieben ({h})")
BT.eingang_fortschreiben(B, {"f02_wand:kantenpunkte": 1911}, ST)
pruef(B["eingang"]["f02_wand:kantenpunkte"] == 30404 and h["f02_wand:kantenpunkte"]["commit"] == "f" * 40, "1. kleinerer Wert aendert weder Maximum noch Herkunft")
L = BT.eingang_urteil(B["eingang"], {"f02_wand:kantenpunkte": 1911}, herkunft=B["eingang_herkunft"], stand=ST)
pruef(len(L) == 1 and L[0].startswith("EINGANG f02_wand:kantenpunkte 30404->1911 [Bestwert aus Code /tmp/merge_probe34") and "nicht in diesem Code-Stand" in L[0],
      f"2. ROTE PROBE fremder Code-Stand benannt: {L}")
L = BT.eingang_urteil(B["eingang"], {"f02_wand:kantenpunkte": 1911}, herkunft={"f02_wand:kantenpunkte": dict(ST)}, stand=ST)
pruef(L == ["EINGANG f02_wand:kantenpunkte 30404->1911"], f"3. Bestwert aus laufendem Stand: Zeile unveraendert {L}")
L = BT.eingang_urteil(B["eingang"], {"f02_wand:kantenpunkte": 1911})
pruef(L == ["EINGANG f02_wand:kantenpunkte 30404->1911"], f"3. ohne Herkunft (Altbestand): Zeile unveraendert {L}")
H = BT.code_hinweis(dict(code=dict(wurzel="/tmp/merge_1128", commit="e" * 40)), ST)
pruef(H.startswith("Lauf ohne Commit eeeeeeeee des Bestands") and "merge-base --is-ancestor" in H, f"4. ROTE PROBE Bestand aus fremdem Commit benannt: {H[:90]}")
pruef(BT.code_hinweis(dict(code=dict(ST)), ST) == "", "4. Bestand aus laufendem Stand -> kein Hinweis")
pruef("Herkunft der Zonen-F1 unbekannt" in BT.code_hinweis(dict(zonen={}), ST), "4. Altbestand ohne Codestand -> Hinweis")
pruef("fremdem Codestand" in BT.code_hinweis(dict(code=dict(ST)), ST, ["EINGANG x 1->0 [Bestwert aus Code /a @f]"]), "4. fremde Eingangs-Herkunft -> Hinweis")
print("ERGEBNIS: " + ("alle Pruefungen bestanden" if not FEHLER else f"{len(FEHLER)} FEHLER"))
sys.exit(1 if FEHLER else 0)
