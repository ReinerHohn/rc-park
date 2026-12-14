# Tore West-Rückschritt f03/f04 (S05, vorab festgelegt 14.12.2026, VOR der Messung)
Verwandt: tools/bestand_tor.py, tools/bestand_ersetzen.py, tools/bestand_zone_neu.py, tools/rot_inventar.py, Doku/projekt/pipeline/s0a_1213/bericht.md, Befunde TOR186, KET127, ABW183, TOR75, TOR121, TOR123.

Auftrag: Ursache des Bestand-Tor-Rots im Lauf stein1212 (fenster_tuer_f04 F1 0,727 -> 0,548; Bauteil fenster f03 West z 34,31 „fehlt") gegenüber `modelle/schwabentor-1122/bestand/` finden und belegen.
- T1 Ursache mit Beleg: entweder der verursachende Commit/Zweig mit Messung vorher/nachher (gleicher Fotosatz, gleiches Tor), oder eine Ausschlussliste mit Beleg je Kandidat (Reliefstufen/Projektionsverlust, Anschlussdach, Fassade je Wand, Durchfahrt GPU, Klickwahl-Kette) und der kleinste nächste Messschritt.
- T2 nur bei Fix: f03/f04 West im Einzelbauteil-Lauf mindestens so gut wie der Bestand (F1 und z als Zahlen, Bild neben dem Bestand). Kein Fix -> T2 „entfällt" mit Grund.
- T3 `bash tools/schnelltest.sh` nur, wenn kein anderer Schnelltest läuft (`pgrep -af '^bash tools/schnelltest.sh'`), sonst „nicht gelaufen"; `tools/baum_erzeugen.py`; Kopfzeile „Verwandt:"; test_schwellen_beleg, test_eine_fotowahl und temp_ordner grün.
Verboten: Sollwerte oder Bestand ohne Nutzerfreigabe ändern (`bestand_ersetzen.py`/`bestand_zone_neu.py` verlangen das Nutzerzitat), Sonderfall je Bauteil, voller Kettenlauf.
