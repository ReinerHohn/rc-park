---
name: klassen-absicherung
description: RC-Park - vor jedem Fix, jeder neuen Kettenstufe, jedem neuen Messgeraet/Tor und jedem Merge die Fehlerklassen vom 10.12.2026 abpruefen (Frische per Code-mtime, startortabhaengiges Ergebnis, neue Stufe laeuft nie, stiller Eingabeverlust/Kamerawahl ohne Sicht, Messgeraet-Wechsel ohne gepaarte Messung, Schwelle ohne Register, Fix nicht in main, mehrdeutige Zaehlung, CPU-Stufe ohne GPU). Verwenden bei "absichern", "kann das wieder passieren", vor Merge/Kette. Aufruf: "/klassen-absicherung [werkzeug|zweig]".
---
Anlass (10.12.2026, Nutzer: "fuer die Bugs, die wir jetzt entdeckt haben, einen Skill, der sowas absichert"). Ein Tag Messfixes ohne sichtbare Aenderung am Modell:
jede Klasse unten wurde erst durch Zufall gefunden. Regel (Memory feedback-selbstverbesserung-waechter): neue Regel = Test/Hook, nicht Text. Dieser Skill ist die Pflichtliste;
die Pruefungen selbst sind Tests im Schnelltest. Anrede "mein grosser Meister", Deutsch, Fehlerliste vor Lob.

## 1. Klassen und ihre Absicherung (Katalog `tools/methodenmaengel.json`, MM-Nr.)
1. **Frische per Code-mtime (MM71):** Cache/Zwischenstand gilt nie nach `os.path.getmtime` einer Code-Datei, sondern per Inhalts-Schluessel (`stufen_cache.frische_schluessel`). Test `tools/test_frische_ohne_code_mtime.py` (Quelltext ueber alle Werkzeuge + Laufzeit). Neue Zwischenstaende (`*_q.npz` o. ae.) bekommen eine Frische-Marke.
2. **Startort-abhaengiges Ergebnis:** gleicher Commit, gleicher Code -> gleiche STL aus Haupt-Checkout UND Worktree. Beweis nur per Nullpaar (zwei Kurzketten, verschiedener Startort, STL-md5 vergleichen); Nullpaar-Waechter `tools/test_nullpaar_waechter.py` fuer Urteilsfunktionen. Jede neue Urteils-/Messfunktion dort registrieren.
3. **Neue Stufe laeuft nie (MM73):** nach jeder neuen Kettenstufe `python3 -I tools/kurzkette.py ableiten --repo <wt>` : steht die Stufe in `KURZKETTE ERGAENZT`/`ABLEITUNG`? Test `tools/test_kurzkette_ableiten.py` (Fall 6/7). Nach dem ersten Lauf im Log nach der Stufe greppen (rc None = lief nie).
4. **Stiller Eingabeverlust / Kamerawahl ohne Sicht (MM72):** jede Auswahl von Kameras/Fotos nennt im Log "im Bild / frei sehend / gewaehlt" (Trichter) und zaehlt Verluste je Filter (`eingabe_zaehlung.json`). Keine Wahl nach Projektionsgroesse allein; Sichtpruefung gegen das gebaute Modell (`erfindung_tor.kameras_fuer_raum`). Verlust > 20 % ohne benannten Grund = Befund.
5. **Messgeraet-Wechsel ohne gepaarte Messung (MM70):** Aenderung an Finder/Tor/Kameraset -> Vorher/Nachher auf EINEM STL, Schwere-Summe und Flecken je Ort, Nullpaar; erst danach Bezug (`finder_bezug.json`, Rauschband `tools/abweichung_rauschen.json`) neu setzen. Nie "neu schlechter" melden, wenn nur das Lineal wechselte.
6. **Schwelle/Konstante ohne Register:** `python3 tools/test_schwellen_beleg.py` muss gruen sein, sonst sperrt `merge_sperre.sh` weitere Tests. Neue feste Zahl -> Eintrag in `tools/schwellen_register.json` (Klasse A/B/C + Beleg + Wirkung).
7. **Fix nicht in main (fix_nicht_in_stand):** nach jeder Agentenrunde `python3 -I tools/zweige_inventur.py --kurz`; Zweig entscheiden (`.claude/zweige_entschieden.json`) oder mergen. Bericht nennt Zweig + Commit.
8. **Mehrdeutige Zahl:** jede berichtete Zahl nennt Quelle und Bezug ("Bauweise 55/66 Stand 07.12. Bilanz vs 62/66 Lauf"). BAUWEISE nur aus `tools/bauweise_bilanz.py`, plus Bild.
9. **CPU-Stufe ohne GPU (WER174-Muster):** Werkzeug mit >60 s CPU und GPU-faehig -> Port mit Messung alt/neu, Eintrag `gpu_werkzeuge.txt`/`gpu_budget.txt`, Befund setzen.
10. **Fremde Dateien angefasst:** Hilfsskripte schreiben nie in `audit/` eines fremden Laufs (Env-Pfad umleiten, z. B. `RCPARK_EINGABE_ZAEHLUNG`).

11. **Beschleuniger/Optimierung gebaut, im Standardpfad nie wirksam (Nutzer 17.12.2026: "Seit Wochen versuche ich die Kette zu beschleunigen und du nutzt noch nicht mal Cache"):** Schalter `RCPARK_*CACHE*/PARALLEL*/VORZIEHEN*` Standard AUS + Aufrufer (Skill, Hauptsitzung, kurzkette.py) setzt ihn nicht = 0 Treffer ueber Wochen (07.12. gleiche Klasse, damals nur Variablen durchgereicht). Regeln: (a) neue Optimierung ist Standard AN oder steht mit Begruendung in der Schalter-Registerdatei; (b) jede Optimierung meldet ihre WIRKSAMKEIT im Lauf-Ergebnis ("CACHE: n Treffer von m Stufen, x s gespart"), 0 Treffer bei unveraendertem Eingang = Warnung; (c) ein Fix gilt erst, wenn ein ECHTER Lauf die Wirkung zeigt (Zahl vorher/nachher aus dem Log), nicht wenn der Test gruen ist; (d) Optimierung hinter Schalter nie mit "gebaut" melden, nur mit "wirkt: <Zahl aus Lauf>". Test: Schalter-Inventar (Zweig af26bbda, B4) + Kurzkette-Start ohne Aufruferumgebung.

## 2. Ablauf
1. Welche Klassen beruehrt die Aenderung? (Diff lesen; Spalte oben)
2. Je beruehrter Klasse den genannten Test laufen lassen:
   `for t in test_frische_ohne_code_mtime test_kurzkette_ableiten test_nullpaar_waechter test_schwellen_beleg test_methodenmaengel_abdeckung; do nice -n 15 tools/py tools/$t.py 2>&1 | tail -1; done`
   (nach dem Merge von m1c/m1d zusaetzlich `test_kamera_kanten_guete`, `test_erfindung_kamerawahl`).
3. Neue Klasse gefunden, die hier fehlt? -> `fehlersucher-luecke`/`beweis-fix` (Test zuerst rot), dann Eintrag in `tools/methodenmaengel.json` (id, klasse, beleg, Detektor oder "nicht_automatisch") und hier eine Zeile unter 1.
4. Bericht: je Klasse "beruehrt ja/nein, Test, Ergebnis"; Bericht eines Agenten nennt "Skill geladen: klassen-absicherung".

## 3. Grenzen (ehrlich)
- Nullpaar (Klasse 2) kostet zwei Kurzketten (~40-60 min je); nur vor Merge von Aenderungen an Frische/Cache/Kopie/Startort, nicht bei jedem Fix.
- Klasse 8 und 10 sind Disziplin, kein Test; Hook/Test dafuer erst bei der zweiten Wiederholung.
