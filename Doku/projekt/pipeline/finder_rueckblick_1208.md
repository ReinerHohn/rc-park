# Rueckblick-Validierung Abweichungsfinder an 5 Faellen (08.12.2026)

Quelle: Methoden-Review Lauf 3, Schritt 1 (`methoden_review_20261208.md`), Gegenstueck zu `rueckblick_tore_1208.md` (Branch rueckblick-tore-1208, Tore).
Nur gemessen, nichts gebaut. Finder-Stand 91a6a8792 (Branch treppendach-luecke-1208, mit teil_nachbar-Fix) fuer alle Laeufe, B_alt mit HEAD 445932cc4 (ohne Fix).
Fester Fotosatz: `--kameras 0`, alle Folgelaeufe `--kameras_wie C/C/abweichungen.json` (160 Kameras gewaehlt, 142 gemessen, in allen Laeufen gleich).
Objekt `/home/oem/git/rc-park/modelle/schwabentor-1122/objekt.json` (Haupt-Checkout). Ergebnisse, Logs, Skripte: `/media/oem/rcdaten/tmp/finder_rueckblick_1208/`
(`<lauf>/<lauf>/abweichungen.json`, `lauf.sh`, `lauf2.sh`, `auswerten.py` = Paarung Fleckmitte <= 0,8 m, `geo_probe.py` = hat sich das STL im Kasten wirklich geaendert).

STL: C = main1206d (ef8f0c8a), A = kurz_20261208_105634 (b8735ab9), B = kurz_20261208_120747 (9b9b7955), E = main1207c (2d89b781),
F = kurz_20261207_181903 (b7a8527f, letzter Stand VOR den Gewinnen TOR130/131), C2 = C nochmal, C_v2cm = C um 2 cm in x verschoben.

## Nullkontrolle / Rauschband
- Gleiches STL zweimal (C/C2): 131 = 131 Flecken, 0 neu, 0 weg, max |dS| 0,000, Summe 57,21 = 57,21. Finder ist deterministisch, Fehlalarm 0.
- Realistischer: gleiches STL um 2 cm verschoben (C/C_v2cm): 131 -> 109 Flecken, 84 gepaart, 25 NEU (5 davon in den Top 30, max S 2,87), 47 WEG,
  |dS| der Paare p50 0,04 / p90 0,34 / p95 0,50, Summe 57,21 -> 50,48 (-6,7). Fehlalarmquote 25/109 = 23 % neue Flecken durch 2 cm Lage.
- Gleiches Mass zwischen echten Staenden: |dS| p95 0,77 (C/A), 0,79 (A/B), 1,11 (C/E); je 44-48 NEU. Echte Aenderung und Rauschen liegen in der gleichen Groessenordnung.
- Als Band fuer die Urteile unten: |dS| > 0,5 (p95 der 2-cm-Kontrolle) = GEWACHSEN/KLEINER, sonst "im Rauschen".

## Faelle (je Zeile: gesehen ja/nein, Zahlen)
1. A gegen C, Fenster f03 West (u +0,95 -> x -2,5, y 21,2, z 34,3): NEIN. Kein Fleck im Kasten x -6..2, y 19,5..23,5, z 28..35,5, weder in C noch in A
   (auch nicht in C_v2cm). Geometrie hat sich dort geaendert (geo_probe: 9 % der Flaechenpunkte im Fensterkasten > 5 cm vom anderen STL, max 0,22 m).
   Ursache-Klasse a) Finder blind (kleine Oeffnung 0,45 x 0,98 m, Tiefe <= 0,22 m).
2. B gegen A, Gesims f00 Nord z 27,5: NEIN (im Rauschen). A hatte schon fehlt_kante (3,4/13,2/27,6) S 1,26 Quote 0,92 (44/48); in B 1,8 m daneben
   fehlt_kante S 1,66 Quote 0,47 (47/99), Rang 11 -> 7. Kasten-Summe 1,40 -> 1,66 (+0,26 < 0,5). Formal NEU (Mitte > 0,8 m), inhaltlich derselbe Linienfleck.
   Relief w02 (Nord, y 12,8-17,7, z 0-10): NEIN. Im Relieffeld z 0-9 nur KLEINER/WEG (umriss_innen 0,50 -> 0,28). Einziger Zuwachs am Feldrand
   z 9,2 -> 9,8: fehlt_kante S 0,89 -> 2,05 (Rang 21 -> 3, Quote 0,95 -> 0,88, Mitte 0,86 m versetzt) - dieselbe Stelle aendert sich in der 2-cm-Kontrolle um -0,97,
   ANNAHME: Galerie-Unterkante, nicht Relief.
3. TOR124 Vordach flach (C main1206d -> E main1207c): NEIN/schwach. Kasten Galerie+Vordach (x 2,5-6,5, y 10-21, z 11-18) Summe 6,80 -> 8,13 (+1,33;
   2-cm-Kontrolle im gleichen Kasten +0,48 mit einem NEU S 2,87). Groesster Zuwachs auf der Dachflaeche: (4,7/12,1/16,8) S 0,24 -> 0,66, Quote 0,49 -> 0,76,
   Rang 76 -> 30 (+0,43 < 0,5); +0,54 bei z 11,5 ist der Galerie-Kasten, nicht das Dach. Kein Top-20-Fleck auf dem flachen Dach.
4. Gewinne: TOR130 Fenster f01 Sued z 23,7 (F -> A/B): JA, knapp. Ortsgenau fehlt_kante (-7,7/14,7/23,6) S 0,45 Quote 0,93 (62/67) in F, in A und B WEG;
   Kasten 1,47 -> 1,13 (A) / 1,06 (B). Aber S 0,45 < Band 0,5 und Rang nur 44 - der Rueckschritt selbst war in F kein Top-30-Fleck.
   TOR131 Traufzone Sued (F -> A/B): JA. versetzt (-7,8/17,1/36,0) S 2,02 Rang 2 Quote 0,67 -> A: S 1,10 1,9 m daneben (Kasten -0,63) -> B: WEG (Kasten 2,06 -> 0,07,
   2-cm-Kontrolle -0,19). Deckt sich mit Bestenliste (110 -> 67 m).
5. Treppendach-Verbindung (Achse x 1,48 y 22,81, Wand y 21,3, z 12,8-13,4): JA mit neuem Finder, nur in C und B. B: fehlt_kante (0,9/21,3/13,2) S 1,16 Rang 12
   Quote 0,31 (10/32); alter Finder am gleichen STL und Fotosatz (B_alt): S 0,10 Rang 84 -> Fix 91a6a8792 hebt ihn von 84 auf 12. C: Rang 7 (S 1,32).
   In A, E, F kein fehlt_kante an der Stelle (nur versetzt/zuviel bei x 3). Nebenwirkung des Fixes: Summe B 42,03 -> 50,95 (+8,9) - Konvergenzreihe vor/nach Fix nicht vergleichbar.

## Laufzeit je Lauf (s, 160 Kameras, 142 gemessen, GPU-Buchung 1800 MiB)
C 263, C2 513, A 456, B 254, E 252, F 252, C_v2cm 253, B_alt 241. Speicherspitze python 7,4 GB; mit JOB_RAM_MB=4500 (MemoryHigh 4,3 G) lagert der Dienst aus
(Swap-Spitze 3 GB) und braucht bis 2x so lang (C2, A). Fuer die Kurzkette JOB_RAM_MB >= 7500 buchen oder Kamerazahl senken.

## Trefferquote
- Echte Rueckschritte (1, 2, 3): 0 von 3 ueber dem Rauschband (Tore: 2 von 3, rueckblick_tore_1208.md). Gewinne (4): 1 klar (TOR131) + 1 knapp (TOR130) von 2.
- Finder-Luecke (5): mit Fix 91a6a8792 gefunden (Rang 84 -> 12).
- Empfehlung: Finder in der Kurzkette NICHT als Rueckschritt-Tor (Einzelfleck-Paarung zu verrauscht: 2 cm Lage = 25 neue Flecken bis S 2,87); JA als Arbeitsliste
  mit festem Fotosatz (4-5 min) und Delta je Foto/Region gegen den Bezug (bestenliste_tor macht das schon), Fleck-Abgleich nur als Ort-Hinweis.
