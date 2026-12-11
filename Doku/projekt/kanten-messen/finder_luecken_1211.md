# Finder-Luecken WER177/WER178: Restkarte aus 1 Foto, FLACH_M ohne Band (P-J, 11.12.2026)  ← [kanten-messen](../kanten-messen.md)

Anlass: [nord_torbogen_1211](nord_torbogen_1211.md) (Zweig worktree-agent-a95e0859b86087c96) - Zone und Bild besser, Finder-Gesamtsumme 55,09 -> 59,61 (+4,52),
davon zwei Messartefakte: +2,72 rest_rueckschritt Ostwand innen Durchfahrt (Restkarte, n_fotos 1) und +1,34 fehlt_kante Nord z 25,6 (wolke_m -0,14 -> -0,15 an FLACH_M).
Zweig: worktree-agent-a05e80361746d9855. Daten/Logs: `/media/oem/rcdaten/tmp/finder_luecken_1211/` (lauf.sh, job.log, neu_stand.log, neu_bogen.log, alt_stand_nullprobe.log, finder/*).

## Ursache (Klassen, MM80/MM81 in `tools/methodenmaengel.json`)
- WER177 / MM80 `befund_ohne_unabhaengige_fotos`: Fleck-Schwere der Restkarte = Wurzel(Delta / Fotos). Die Saatzelle (Kastensumme > Band) hatte 1 Foto
  (Delta 0,13 m2), ihr Fleck-Delta 7,4 m2 kam aus den Nachbarzellen (3/7/8 Fotos, neu sichtbare Innenwand) -> 7,4 / 1. Laeufe 10./11.12.: Flecken mit 1-2 Fotos
  S 1,56-2,72, mit >= 6 Fotos hoechstens 0,73. Serienbilder vom selben Standpunkt zaehlten als unabhaengig.
- WER178 / MM81 `harte_schwelle_auf_rauschgroesse`: FLACH_M 0,15 schaltete Daempfung x 0,5 (und die Malerei-Probe Schwere 0 / voll) hart.
  |Aenderung wolke_m| derselben Stelle zwischen gepaarten Laeufen (lokal unveraendert): 90 Paare, Median 0,01, p90 0,02, max 0,03 -> 1 cm Rauschen = Faktor 2.

## Fix (generisch, `tools/restkarte_vergleich.py`, `tools/abweichungsfinder.py`)
- Restkarte bekommt Spalte `n_standpunkte` (Kamerazentren < ORT_STANDPUNKT_M 1,5 m = ein Standpunkt, wie ort_kameras). Zelle zaehlt fuer einen Befund nur mit
  >= REST_MIN_BELEG 3 Standpunkten (B = MIN_FOTOS, Nutzerregel >= 3 Fotos). Belegte und unbelegte Zellen werden getrennt (eigene Kastensumme): eine Saatzelle
  ohne Beleg traegt keinen Fleck mehr. Unbelegte Flecken laut als `rest_unbelegt` (Schwere 0, schwere_roh, Grund "unbelegt (n Standpunkte, m Fotos < 3)",
  Zeile `RESTKARTE UNBELEGT ... Fotoauftrag-Kandidat`) + `eingabe_zaehlung` Stelle `abweichungsfinder.restkarte_beleg` (art vorfilter, nur gezaehlt).
  Alte Restkarten ohne die Spalte: n_fotos. Ortsprobe sichert RK_FOTOS/RK_C wie RESTKARTE (Nullbeweis O3 in test_finder_ortsprobe fand das Vergessen).
- `flach_rampe`: weiches Band der Halbbreite w = max(FLACH_BAND_M 0,02, Standardfehler des Medians der wolke_m je Foto); Daempfung linear von 0,5 (|wm| <= 0,15 - w)
  bis 1 (|wm| >= 0,15 + w); Malerei-Probe im Band mit stetigem Schwere-Anteil statt 0 / voll. Ausserhalb des Bands wie bisher.
- Tests (rot mit altem Code, gruen neu): `tools/test_restkarte_vergleich.py` Teil 11 (1 Foto, Saatzelle, Serienbild, Dach bleibt, Standpunkte im Finder),
  `tools/test_abweichung_flach_band.py` (neu im Schnelltest). Register: FLACH_BAND_M, REST_MIN_BELEG.

## Messung gepaart (gleicher 160er Fotosatz, gleiche Daten/Bezug eck-1210 finder_bezug.json; alter Finder 16a4ff10b583, neuer 4c541f2ce05c)
- Nullprobe Messaufbau: alter Code neu gerechnet auf dem Stand-STL = Lauf des Nord-Bogen-Agenten bitgleich (132 Befunde, Summe 55,09, Restkarte gleich; nur Bildpfade anders, `alt_stand_nullprobe.log`).
- Stand (STL kurz_20261211_022704, 327468df): alt 55,09 / 110 Befunde -> neu 54,89 / 111. Alte Top 20 in neuen Top 22: 19/20; einzig fehlt der gewollte
  2-Foto-Fleck rest_rueckschritt x -7,97 y 16,56 (S 1,56); an seiner Stelle belegter Fleck x -4,88 y 17,79 z 0,9 (7 Fotos, 6 Standpunkte, S 0,83).
  Eckquader Nord z 25,6 1,34 -> 1,91 (wolke -0,14 jetzt im Band, Anteil 0,43).
- Nord-Torbogen-STL (c45d957c): alt 59,61 -> neu 57,04. Anstieg Stand -> Bogen: ALT +4,52, NEU +2,15. Zerlegung neu: Eckquader 1,91 -> 2,05 (+0,14 statt +1,34);
  rest_rueckschritt 2,05 -> 4,22 (+2,17): Ostwand innen jetzt x -4,78 y 12,41 z 2,6 aus 6 Fotos / 6 Standpunkten (S 0,99 statt 2,72), dazu belegte Flecken in der
  Durchfahrt x 3,12 y 18,29 (23 Fotos/6 Sp., 0,70), x -6,43 y 17,61 (15/7, 0,71), x -6,45 y 17,39 z 5,4 (14/8, 0,60). Alte Top 20 in neuen Top 22: 20/20.
- unbelegt: Stand 1997 / Bogen 2034 von ~5400 Zellen (37 %) unter 3 Standpunkten; je 1 Fleck rest_unbelegt in der Durchfahrt x -2,4..-2,8 y 18 (4 Fotos, 2 Standpunkte,
  roh S 2,03 / 1,83) - Fotoauftrag-Kandidat.

## Urteil / Offen
- WER177 und WER178 als Messartefakte beseitigt (1-Foto-Fleck weg, 1 cm kippt nicht mehr). Der Rest-Anstieg +2,15 ist KEIN Ein-Foto-Artefakt: neu sichtbare
  Innenflaechen der Durchfahrt (Zelle nur im neuen Lauf = ganzer Beitrag in zell_delta) aus 6-23 Fotos. Klasse "neu sichtbar ohne Bezug" (Innenform unbelegt,
  quellen_veto Innenform rot seit 1204b2) ist eine eigene Frage: echter Mangel der Innenform oder Lineal? Nicht in diesem Auftrag geaendert.
- Messgeraet-Wechsel: finder_version 16a4ff10b583 -> 4c541f2ce05c. Naechster Schritt (Hauptsitzung, klassen-absicherung Klasse 5): nach dem Merge Finder-Bezug
  neu einfrieren (`tools/restkarte_vergleich.py bezug modelle/schwabentor-1122 <neuester eingefrorener Lauf mit neuem Finder>`) - der jetzige Bezug
  (kurz_20261209_204451, Finder a5f6538804b0) hat keine Spalte n_standpunkte (Rueckfall n_fotos fuer weggefallene Zellen); Rauschband
  `tools/restkarte_rauschen.json` per Nullpaar zweier Kurzketten mit neuem Finder neu messen (`restkarte_vergleich.py band`). Bis dahin "FINDER-CODE GEWECHSELT"
  Hinweis in jeder Kurzkette (gewollt).
- 37 % der Restkarten-Zellen unter 3 Standpunkten: der Rueckschritt-Test ist dort blind (laut gezaehlt). Ob die Schwelle 3 Standpunkte zu streng ist (Innenraum),
  nach dem naechsten Nullpaar pruefen.
