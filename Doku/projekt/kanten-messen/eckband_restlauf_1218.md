# Eckquaderband-Luecken + Band f03 z 6,15 (18.12.2026)  ← [kanten-messen](../kanten-messen.md)

Befund eckquaderband-luecken-1218. Skill linien-features + bauteil-runde. Modell geaendert: Code ja (Detektor), gebautes Modell NEIN (nicht gebaut/gemessen).

## A. Band f03 z 6,15-6,52 (linien_bauteile) - Ursache BELEGT, Fix + Test
Rohdaten: sweep.npz f03_wand der Laeufe 154736 (17.12.) und 171934 (18.12.), `kanten_finden` einzeln nachgerechnet (Skripte nur CPU).
- `kanten_finden` nahm je z-Bin (5 cm) nur den LAENGSTEN Lauf (Zellen 0,25 m, Luecke <= 0,5 m). Bin z 6,40/6,45/6,50 hat je zwei Laeufe (u 1,15..2,9 und
  u 3,9..5,15). Vorlauf: Lauf 129 hat zwei gleich lange Laeufe (4 Zellen), erster gewinnt (1,9..2,9) -> Kette 128/129/130 ueberlappt -> Band u 1,15..5,15,
  1399 Punkte, 30 Fotos. Heute: 129 hat 3,9..5,15 (5 Zellen) -> gewinnt gegen 1,9..2,9 (4) -> kein Ueberlapp mit Bin 128 (1,15..2,9) -> zwei Kanten
  z 6,433 (84 Pkt, 3 Fotos) und z 6,491 (388 Pkt, 17 Fotos), beide 'nicht unter den 30 staerksten' (Rang nach Punkten) -> Band weg. Aenderung der Sweep-Daten
  0,3 % (255754 -> 260783 Punkte; ANNAHME: EXIF-Offset-Fix 7c2f22ddc) kippte nur den Gleichstand: das Verfahren war instabil, kein Fotoverlust.
- Fix (tools/linien_bauteile.py `kanten_finden`): Restlaeufe (nicht der laengste ihres Bins) haengen sich an GENAU EINE Hauptgruppe (laengster Ueberlapp, Nachbarbin <= 2,
  gleiche Tiefe <= druck_min); sie verbinden nie zwei Hauptgruppen, schliessen nie eine Luecke ohne Lauf. Ohne Restlauf bitgleich zum alten Weg.
  Verworfener Versuch: Union-Find ueber alle Laeufe -> Baender z 6,03/6,07/6,15 verschmolzen (Rueckschritt).
- Messung am Rohdetektor (171934 f03): Kante z 6,453 u 2,4..5,15 1366 Punkte (Soll-Vorlauf 6,448 u 1,15..5,15 1399; der Teil u 1,15..2,4 hat nur 5-9 Punkte je Zelle und
  bleibt ohne durchgehenden Lauf offen = nicht belegt). Nebenwirkung: Kantenzentren verschieben sich um 1-4 cm (f03 6,154 -> 6,12; 6,072 -> 6,059), weil Restlaeufe
  Punkte beisteuern; auf f00/f01 kommen 12-18 Rohkanten dazu. NICHT im Gesamtlauf geprueft.
- Test `tools/test_linien_restlauf.py` (Schnelltest): Teil 1 echte Zellzahlen (alter Code rot: 84 + 388 Punkte, neuer gruen), Teil 2 keine Verschmelzung, Teil 3 einfache Kante unveraendert.
- Gesims f03 'groesser' (27,315 Ausladung 0,196): neue ROH-Kante 27,315 (1363 Pkt, 35 Fotos, Sweep-Median +0,196) im neuen Sweep, im Vorlauf nur z 27,152 mit 259 Pkt
  (w -0,03). Datengetrieben, kappa dort 6 Fotos streuung 4,6 (unbrauchbar) -> OFFEN: Foto-Parallaxe (Mehrfoto) der Stufe z 27,3 pruefen, bevor sie als Gesimsprofil gilt.

## B. Eckquader-Luecken (ortsteine_auto, Lauf 171934, Z-Intervalle der Lagen)
Modell-Lagen je Ecke (Luecke > 12 cm zwischen Steinen):
- f00 anfang (NW der Nordwand) z 17,42-36,26 durchgehend (nichts unter z 17,4: Sockel, eigene Stufe).
- f00 ende z 17,9-28,36 und 29,46-36,32: Luecke z 28,36-29,46 (1,10 m, Gesims-Hoehe 27,5-28,8).
- f03 anfang z 13,22-28,32 (Luecke 27,40-27,60), OBEN NICHTS: z 28,32 bis Dachkante ~36 = 7,7 m ohne Eckquader (Foto: Quader bis Dachkante, Bild unten).
- f03 ende z 8,96-26,32, Luecke z 26,32-27,58 (1,26 m), dann 27,58-35,76.
Bild: /media/oem/rcdaten/tmp/eckband_f03_oben_1218.jpg (Foto-Mosaik | Modell-Lagen cyan, f03 oben).
Ursache f03 anfang oben (gemessen am Mosaik ortho_f03_fein.png, Randstreifen 0,9 m ab Wandkante, Klassenbild `ortsteine.stein_putz_karte`):
Stein-Anteil z 28-35 = 0,00-0,08 (Datenanteil 0,6-0,8), 'unbekannt' 0,8-1,0; Gegenseite f03 ende 0,28-0,77. Das Foto zeigt dort dunkle Quader
(NW-Ecke im Schatten, Randfarbe blaustichig) -> die Farbklassen-Schwelle sieht sie nicht -> keine Ortsteinzeile (`kanten_zonen` min_hoehe 3 m). Das ist eine FARBSCHWELLE
(gegen die Regel linien-features/SPEC) - Fix bauen heisst: Quaderzeilen aus Fotokanten (Lagerfugen/Stosskanten, Mehrfoto) statt Farbklasse; OFFEN, nicht gebaut.
Luecken am Gesims (f00 ende, f03 ende) sind echt Gesims-/Putzband-Hoehe (Foto: Gesims quert die Ecke) - keine Fehler.

## Pruefung nach Lauf 3/4 (Kurzkette)
1. `audit/linien_auto.json` f03: Bauteil `band` u 1,15..5,15 (oder 2,4..5,15) z 6,15-6,52 wieder da; Zahl der Linien-Bauteile je Wand gegen Vorlauf (f00/f01/f02 keine verlorenen).
2. `audit/neben_*` f03 Zone z 5-8 gegen Bestandsbild; Bau-Tor/Bestand-Tor linien unveraendert.
3. Ortsteine f03 anfang: unveraendert (Fix B nicht gebaut) - Luecke z 28,32-36 bleibt als Befund.
