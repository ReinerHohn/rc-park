---
name: lauf-auswerten
description: RC-Park - nach JEDEM vollen Kettenlauf in einem Zug auswerten - Bild neben Bestand (schicken), BAUWEISE vorher->nachher, Rueckschritte gegen Vorlauf UND gegen bekannte Phantome pruefen, Laufzeit je Stufe vergleichen, Befunde eintragen, neuen Kurzketten-Stand einfrieren, naechste Agenten. Verwenden bei JOB_ENDE einer Kette, "Lauf fertig", "Kette ist durch", "was hat der Lauf gebracht". Aufruf: "/lauf-auswerten [log]".
---
Anlass (04.12.2026): Nach Lauf 1204a von Hand: Bild vs. Bestand, 5 "neue" Rueckschritte gemeldet - 2 davon waren laengst belegte Phantome (TOR42/43);
Laufzeit netto gleich, weil endmodell_tor sich unbemerkt verdoppelt hatte; Kurzkette mass 4 Tage gegen den Stand vom 01.12. und sah die Rueckschritte nicht.
Anrede "mein grosser Meister", Fehlerliste vor Lob, Bild vor Zahl, Realitaets-%. Kein Merge, solange eine Kette laeuft.

## 1. Bild zuerst (HART, Bestand-Regel)
- `audit/neben_details.jpg`, `audit/seiten.jpg`, die `neben_detail_*` der roten Zonen ansehen; daneben `modelle/<obj>/bestand/neben_details__*.jpg` (neuestes).
- Pruefen, dass die Bilder AUS DIESEM LAUF sind (`stat` Zeit >= Laufstart). Beide per SendUserFile schicken, erst dann Zahlen.
- **1b V3-Vergleich (Nutzer 04.12. "selber sehen"):** `tools/py tools/v3_vergleich.py --bezug modelle/stl/schwab_v3_1-87.stl --kette modelle/stl/<obj>_1-87.stl --wolke /media/oem/scan/rc-park_daten/<obj>/wolke_anzeige/punkte_modell_<obj>.npy --aus <lauf-audit>/v3_vergleich` -> `diff_<seite>.jpg` ansehen + schicken; Zeilen WOLKENPASSUNG / V3-ABWEICHUNG gegen Vorlauf: neue Flecken = Befund (quelle abweichungsfinder). V3 ist nicht Wahrheit - Fotos entscheiden.
- Wurde waehrend des Laufs nach main gemergt (`git log --merges --since=<Laufstart>`)? -> im Bericht "gemischter Codestand" nennen.

## 2. Zahlen
- `bauweise_bilanz.json` -> "BAUWEISE x/N vorher -> nachher" (vorher = letzter voller Lauf bzw. Bestand-Bezug). Klassen ungemessen/katalog benennen.
- `grep -E "RUECKSCHRITT|STUFIGKEIT ROT|ERGEBNIS DES LAUFS" <log>`.
- `RUECKSCHRITT-KANDIDAT AENDERUNG #1..5` (Aenderungs-Tor, 07.12. TOR124): Bilder `<daten>/aenderung_tor/kette/bilder/r01..r05.jpg` ANSEHEN (rot = nur im neuen Modell falsch); echter Rueckschritt -> Befund (quelle tor), Fehlalarm -> Klasse notieren (Skill fehlersucher-luecke).
- Flecken-Arbeitsliste (11.12. MM79): `python3 -I tools/abweichung_bilanz.py fortschreiben --lauf <lauf>` druckt `TIEFENPROBE: ...` und ordnet Pakete mit
  `tiefenprobe.urteil == abweichung` (Kante in falscher Tiefe, Kopie `audit/tiefenprobe/*_tiefenprobe.json`) VOR der Schwere - diese zuerst nennen/vergeben;
  Schwere nicht aendern. `TIEFENPROBE FEHLT/VERALTET/NICHT MESSBAR` = Befund (quelle kette), nie still uebergehen.
- Laufzeit: `python3 -I tools/laufzeit_vergleich.py <vorletzter voller Lauf>.log <log>` -> LAUFZEIT-RUECKSCHRITT = Befund (quelle kette).

## 3. Rueckschritte sortieren (vor dem Melden!)
Je rote Zone:
1. Schon bekannt? `python3 -I tools/befund_status.py liste` + `grep -i <zone> tools/befunde_status.json` -> war sie widerlegt (Phantom) oder gebaut?
   Phantom-Beweisbilder: `ls modelle/<obj>/bestand/beweis_*phantom*`. Bekanntes Phantom = NICHT als neu melden; Zone noch im Bestand -> Streichung dem Nutzer vorschlagen.
2. Im Vorlauf schon rot? `grep <zone> <vorletzter>.log` -> "alt, nicht von diesem Lauf".
3. Nur echte neue -> `befund_status.py neu --quelle tor ...`, dann Ursache-Agent (Merge seit Vorlauf eingrenzen, Kurzkette gepaart auf neuem Stand).

## 4. Stand einfrieren (damit Kurzketten gegen HEUTE messen)
- `nice -n 15 ionice -c3 tools/py tools/bauteil_schleife.py einfrieren <obj>` -> Zeile `EINGEFROREN: ... stand_<lauf>`.
- Laufende Agenten mit Kurzkette per SendMessage informieren (neuer Stand, fuer Paarvergleich gleiches --stand).
- Alte Staende/Kurzkopien nur nach "Ja" loeschen; vorher pruefen: kein laufender Job (`systemctl --user show <unit> -p ExecStart`), keine Verweise
  (`find <kopien> -type l -lname "*<stand>*"`), Ergebnis-JSONs sichern (`kurzkette_ergebnis.json` -> rc-park_kurzkette/archiv_ergebnisse_<obj>/).

## 5. Melden + weiter
Fehlerliste (echte neue Rueckschritte, Laufzeit-Rueckschritte, gemischter Codestand) -> was besser ist (Bild) -> BAUWEISE vorher->nachher -> Realitaets-% (ANNAHME)
-> was laeuft / naechster Agent (Skill `stand-und-hebel` Schritt 3). Befunde committen + pushen. Danach naechster Lauf nach `kette-schleife` (mind. 1 voller Lauf je Tag).
