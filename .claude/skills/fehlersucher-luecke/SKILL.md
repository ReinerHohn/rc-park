---
name: fehlersucher-luecke
description: RC-Park - ein Nutzerfund (Screenshot/Hinweis "X ist kaputt", "Dach flach", "fehlt"), den der Abweichungsfinder bzw. die Kette NICHT gemeldet hat - Ursache im Finder suchen, Finder/Tor fixen, mit dem alten Stand BEWEISEN, dass er den Fehler jetzt gefunden haette. Verwenden bei "warum wurde das nicht automatisch gefunden", "fix den Fehlersucher", "beweise, dass der Finder das gefunden haette", Nutzerfund ohne roten Befund. Aufruf: "/fehlersucher-luecke <befund-id oder beschreibung>".
---
Anlass (07.12.2026, TOR124): Vordach Nord-Galerie wurde in main1207b flach (STL-Dachoberkante 222,3 -> 201,4 mm). Nutzer am Handy: "Du hast das
Dach kaputt gemacht ... Warum wurde es nicht automatisch gefunden? Suche die Ursache. Fixe den Fehlersucher. Beweise, dass der Fehlersucher den
Fehler gefunden haette." CLAUDE.md-METHODE: Nutzerfund, den der Finder nicht sah = Luecke im Finder (Ursache suchen), nie Spezialtor je Bauteil.
Anrede "mein grosser Meister", Deutsch, Fehlerliste vor Lob, Bild vor Zahl. Nutzerhinweis selbst nie woertlich an Agenten (verdeckte Liste/Wächter).

## 1. Befund festnageln (Bild + Zahl, vor jeder Theorie)
- Befund-ID anlegen/finden (Befund-Status, `modelle/<obj>/masstabelle.json` beobachtungen_offen). Ort in Modellkoordinaten (x, y, z, Seite).
- Seit wann? STL-Staende vergleichen (`/media/oem/rcdaten/tmp/viewer_*/main*.stl`, eingefrorene `stand_*`): erster Stand mit Fehler = Ausloeser,
  Commit-Bereich dazwischen nennen. Beweisbild nach `modelle/<obj>/bestand/beweis_<thema>_<datum>.png`.

## 2. Hat der Finder es GESEHEN? (je Lauf seit dem Ausloeser)
- `stand_*/repo/modelle/<obj>/audit/abweichungen.json`: Flecken im Kasten um den Ort (Art, Fotos, Quote, S, Bauteil-Beschriftung) + Bild `bilder/bNNN.jpg`.
- Drei Ausgaenge, jeder ist eine eigene Ursache-KLASSE:
  a) nicht gesehen -> Finder blind (Kantenart, Kameras, Himmel/Verdecker, Toleranz): Finder-Test mit Attrappe des Fehlers, rot -> Fix in abweichungsfinder.
  b) gesehen, aber nicht als Rueckschritt gemeldet -> fehlender VERGLEICH mit dem Vorlauf: das ist der TOR124-Fall, Werkzeug `tools/aenderung_foto_tor.py`.
  c) gemeldet, aber niemand reagierte -> Kette/lauf-auswerten/Befund-Status liest die Zeile nicht: dort den grep/Waechter fixen.
- Summen taugen nicht als Beleg: ein oertlicher Rueckschritt verschwindet, wenn anderes besser wird (47,36 -> 44,14 trotz Vordach).
- Ungepaarter Fleck-Abgleich zwischen Laeufen taugt nicht als Tor (Nullkontrolle 07.12.: neue Flecken bis S 4,10 nur durch Fotosatz).

## 3. Fix (generisch, nie je Bauteil)
- Test zuerst rot (Attrappe/kuenstliche Daten, ohne GPU, in `tools/schnelltest.sh`), dann Fix, dann gruen. Skill `tools-pruefen`.
- Schwellen mit Herkunft (A Nutzerregel / B abgeleitet / C gemessen) ins Schwellenregister; nie auf den einen Fall einstellen.

## 4. BEWEIS mit altem Stand (Pflicht, sonst nicht fertig)
- Treffer: Werkzeug auf das echte Paar Vorlauf-STL -> Fehler-STL: der Befund muss unter den ersten Meldungen stehen, Bild zeigt genau den Fehler.
  TOR124: `tools/py seg tools/aenderung_foto_tor.py modelle/<obj>/objekt.json --alt main1206d.stl --neu main1207c.stl --aus DIR` (Objekt aus dem
  Haupt-Checkout angeben, sonst "keine Kameras").
- Praezision: Gegenlauf zwischen zwei Staenden OHNE bekannten Rueckschritt + Nulllauf (alt = neu -> 0 Meldungen). Anzahl Meldungen beider melden.
- Danach: Werkzeug in die Kette (Bezug = STL des neuesten eingefrorenen Stands), Zeile `RUECKSCHRITT ...`, damit `lauf-auswerten` sie greppt.

## 5. Bericht an den Nutzer
- Fehlerliste zuerst (was der Finder weiter nicht kann, Fehlalarm-Zahl), dann Beweisbild (SendUserFile), dann Ursache-Klasse + Commit.
- Logbuchzeile + Wissensbaum `Doku/projekt/pipeline/...` (Versucht), Lehre ins Erkenntnis-Register (Skill `erkenntnis`).
- METHODENMANGEL-KATALOG (08.12.): ist die Luecke ein Mess-/Pruef-/Ablaufmangel (nicht nur Finder-Blindstelle), Eintrag in `tools/methodenmaengel.json` (Klasse, Beleg, Detektor = Klasse in `tools/methoden_messpruefer.py` oder bestehende Pruefung, sonst `nicht_automatisch` + Grund) und - wenn zaehlbar - Detektor mit Attrappe in `tools/test_methoden_messpruefer.py` ergaenzen; `tools/test_methodenmaengel_abdeckung.py` muss gruen sein. Bericht nennt die MM-id.
