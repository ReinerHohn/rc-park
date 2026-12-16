# Restfehler der Ecken-Triangulation: Ursache (13.12.2026, Planschritt F)

Zweig `restfehler-ursache-1213` (von `claude-ecken-rueckgabe-1213`). Nur Messung und Erklaerung; kein Eingriff in Kette/Finder.
Datenbasis: SfM-Kameras `K-*.json` der Kurzkette `kurz_20261213_003812`, Klicks Opus (`klicks.json`, aus Zweig
`ecken-opus-augen-1213`), Handmarken Codex (`anschluss_fotomarken.json`, Zweig `origin/codex-s0a-1213`).
n = 34 Beobachtungen (Opus B 5, R 7, L 7; Codex B 5, L 6, R 4). Opus-Medians (14,1 / 14,7 / 30,9 px) werden mit
`ana.py` exakt reproduziert. Bild: `restfehler.jpg`. Rohzeilen: `rows.json`. Aufruf: `python3 ana.py`, dann `ana2.py`
(Pfade oben in den Skripten auf Scratchpad zeigen; Marken-JSON vorher aus dem Codex-Zweig holen).
Zuordnung der Namen: Opus-R = Codex-L (3D 0,05 m), Opus-B = Codex-B (0,31 m), Opus-L = Codex-R (0,87 m; Verdeckungs-T-Stoss).

## Kernbefund (Fehler zuerst)
Der Restfehler in Pixeln ist KEIN Kamera-Kennwert, er haengt am Abstand: Opus-Fotos sind nah (Median 17 m, 173 px/m),
Codex-Fotos fern (Median 31 m, 80 px/m). In Metern am Punkt (Restfehler * Entfernung / f) sind beide gleich:
Opus 0,085-0,094 m, Codex 0,078 m. Derselbe Codex-Punkt L zeigt 15 px in den nahen Fotos (06.11./23.11.) und 4-5 px in den fernen
(commons, Video). Ein Kalibrierrest der Kameras kann nicht die 14 px sein: Codex-R bleibt in 4 nahen Fotos (13-18 m) bei 3,5 px
(0,021 m) mit denselben Sitzungen 06.11./23.11./26.11.

## Urteile
H1 Sitzungsmix: formal T1 (px) erfuellt, aber VERWECHSELT mit Entfernung -> als Ursache NICHT belegt.
- Median je Sitzung (ohne Opus-L, n >= 3): S23.11 14,4 px (n 10), S26.11 5,0 (3), commons_orig2 4,6 (4), S06.11 12,1 (4 Fotos). Faktor 3,1 (>2x).
- Aber in Metern: S06 0,067, S23 0,082, S26 0,055, commons 0,083 m (Faktor 1,5), dazu Sitzungen sind nach Entfernung gestaffelt.
- Nur-Sitzung-Triangulation (S23.11, n >= 3): Opus-R 14,9 px (Punkt wandert 0,03 m, Fehler unveraendert); Opus-B 4,0 px aus nur 3 Fotos
  (3 Freiheitsgrade, Punkt wandert 0,25 m: wenig aussagekraeftig).
- Kameratyp: Buendel (k1 aus SfM) 8,6 px, abgeleitet/zusatz (k1 = 0) 5,3 px - keine schlechteren abgeleiteten Kameras.
H2 Verzeichnung: WIDERLEGT (fuer das, was das Modell kann).
- Spearman Randabstand/Restfehler = +0,03 (alle ohne Opus-L), +0,00 nach Abzug der Entfernung; mit allen -0,04 (Tor >= 0,5 verfehlt).
- Triangulation mit k1 = 0 statt SfM-k1: Median alle Beobachtungen 11,0 -> 12,4 px (+13 %, schlechter statt -30 %); je Satz -17 bis +18 %.
- Kameramodell der Kurzkette ist in `K-*.json` wie im COLMAP-Modell `pipe/sfm/sparse_dicht`: SIMPLE_RADIAL (f, Bildmitte fest, ein k1;
  `colmap_modelle.py`). Ein "volles Modell" (k2, Tangential, freier Hauptpunkt) existiert nicht -> dort nicht testbar.
  Grenze: die Opus-Punkte liegen nur im Randabstand 0,06-0,61, wenig Leistung fuer Randeffekte.
H3 Klickrauschen +-3 px: als Erklaerung WIDERLEGT. Monte-Carlo (150 Ziehungen je Satz): sigma 3 px -> erwarteter Median 3,0-3,2 px
  (5-95 %: 1,5-4,8), sigma 5 px -> 4,8-5,4. Gemessen 14,1 / 14,7 px braucht sigma ~15 px je Koordinate (Codex 6-9 px). Reines
  Klickzittern erzeugt keine 14 px.
H4 Punktidentitaet: mit den Daten KONSISTENT / gestuetzt (nicht isoliert bewiesen). Streuung konstant in Metern (~0,08-0,13 m),
  nicht in Pixeln: Kreuzprojektion Opus-B in Codex-B-Fotos 6,9 px, Codex-B in Opus-B-Fotos 21,6 px (Faktor 3,1; px/m-Faktor 2,2);
  Opus-L gegen Codex-R: 0,87 m auseinander, 60-75 px (Verdeckungs-T-Stoss wandert mit dem Blick, Spreizung nur 24 Grad).
  Der Anschlussblech-/Traufpunkt ist nach Opus-Auge und Codex-Hand je ~8-13 cm unscharf (Blech verschwindet unter Eckquader),
  die Fensterecken (<= 7 px) sind scharf.

## T3 Fix-Vorschlag (nicht umgesetzt), ehrlich eingeordnet
Keine Hypothese belegt einen Kamerafehler; also kein Eingriff in SfM/Verzeichnung.
1. Tore in Metern: Restfehler als `px * Entfernung / f_px` (Tor ~0,10-0,12 m fuer Anschlussecken) statt fester px (<= 8). Erwarteter Gewinn:
   Opus-B/R (0,085-0,09 m) und Codex wuerden gleich bewertet; heute meldet das px-Tor nahe Fotos zu Unrecht rot.
2. Ecken aus fernen Fotos (>= 25 m, <= 80 px/m) klicken oder gewichten und mindestens eine Blickgruppe ohne Verdeckungsstoss; erwartet
   Restfehler 4-6 px statt 14 (Codex-Werte), Punkt aendert sich dabei nur um ~0,05 m (R) bis 0,3 m (B).
3. Opus-L-Typ (Spreizung < 30 Grad, Verdeckungsstoss) im Finder als "keine Ecke" fuehren (Restfehler 31 px, 0,87 m Abweichung).

## Nicht geprueft / ANNAHMEN
- ANNAHME: Kleiner Kalibrierrest (<= 3-4 px) bleibt moeglich; mit diesen Daten nicht von Klickrauschen trennbar (Codex-R 3,5 px = Obergrenze).
- Hauptpunktfehler/k2 nicht testbar (Modell hat nur k1). Keine Neu-Optimierung der Kameras (Buendelausgleich) gerechnet.
- Nur ein Objekt, 6 Punktsaetze, 34 Beobachtungen; je Sitzung kleine n (2-14). Kameras ohne `kamera_ok`-Rahmenpruefung direkt aus JSON gelesen
  (Opus-Werte dennoch exakt reproduziert).
- Fensterecken (<= 7 px) nicht erneut ausgewertet, Wert aus Auftrag uebernommen.
