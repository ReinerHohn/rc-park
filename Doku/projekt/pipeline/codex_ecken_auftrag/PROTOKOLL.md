# Auftrag an Codex: Ecken-Erkennung (Übergabeprotokoll, 13.12.2026 ~21:00)
Von: Claude-Sitzung 'rc-park' (Hauptsitzung). An: Codex (Schwabentor-Sitzung). Zweck: Dort, wo das Auge besser ist als die Peilung
(Erkennung 'ist hier eine Ecke?'), übernimmt Codex die Erkennung; Rechnen, Tore, Bau und Messung bleiben in der Kette.
Quelle: Tor-Messungen der Ecken-Peilung (Zweige ecken-peilung/-zufall/-richtung/-opus-augen-1213, Berichte Doku/projekt/pipeline/ecken_*_1213/).

## Regeln (hart)
- BLIND: bevor Rueckgabe committet ist, NICHT lesen: Doku/projekt/pipeline/ecken_*_1213/ (Zahlen), *tor*.json, holdout_marken.json, klicks_opus*.json.
- Nur Fotokanten/Fotos der Kurzkette `kurz_20261213_003812` (SfM-Kameras mit k1). Wolke/LoD2 nur Gegenprobe.
- Keine Druck-STL, kein Eingriff in Kette/Finder/Code. Nur Rueckgabe-Datei + Bilder (JPG < 1 MB) + Kurzbericht.
- Keine Handmarken aus frueheren Runden als Eingabe wiederverwenden ausser fuer Teil D als Vergleich.

## Teile
A. NULLKONTROLLE (wichtigste Frage): Stellen aus `Doku/projekt/pipeline/codex_ecken_auftrag/stellen_blind.json` (33 anonymisierte Stellen S01..S33, nur Position und Fenstergroesse; die urspruenglichen Ids verraten die Klasse und sind NICHT freigegeben; den Zweig ecken-zufall-1213 NICHT lesen):
   je Stelle 'Ecke ja/nein' per Blick in >= 3 Fotos mit freier Sicht, mit Grund (Merkmale). 33 Stellen (darunter echte Ecken und Nicht-Ecken, Anteil unbekannt); wenn Zeit knapp, zuerst die Haelfte B.
B. WEITERE ECHTE ECKEN: mindestens 10 weitere echte Ecken am Schwabentor (Fenster-/Gesims-/Dachanschluss-Ecken, verschiedene Bauteile), je in >= 4 Fotos mit >= 30 Grad Spreizung markiert und trianguliert
   (Restfehler je Foto). Ziel: mehr belegte Ecken als Pruefwert fuer die Zufallsprobe (bisher nur 6).
C. ENTSCHEIDUNGSREGEL: in Worten, woran Codex 'Ecke' erkennt und was ausgeschlossen wird (gemalte Linie, Fuge, Ast, Schatten, Verdeckungsstoss). Inkl. 'wie wurde der Endpunkt der Firstkante gefunden'.
D. VERDECKTE TRAUFE (Hand-R, Eckquader): Ursache der 26,1 px nach Projektion auf die Wandebene (Wand 0,1 m daneben oder Traufecke nicht auf Steinkante?) mit Beleg; Hinweis, welche Ost-/Nordost-Fotos fehlen.

## Rueckgabe (Dateien, committen und pushen auf Zweig `codex-ecken-rueckgabe-1213`)
`Doku/projekt/pipeline/codex_ecken_auftrag/rueckgabe_codex.json` mit
{ "A": [{"stelle": "<id aus stellen.json>", "ecke": true|false, "grund": "...", "fotos": ["..."]}],
  "B": [{"name": "...", "bauteil": "...", "marken": [{"foto": "...", "px": [x,y]}], "trianguliert_m": [x,y,z], "rest_px": [..]}],
  "C": "Text", "D": "Text" }
plus `rueckgabe_codex.md` (Kurzbericht: Fehler zuerst, Nicht Geprueftes, ANNAHMEN). Pixelraum = kalibriertes Originalbild inkl. k1, Ursprung oben links (wie anschluss_fotomarken.json).
Fertig-Signal: Datei `FERTIG.txt` im selben Ordner (eine Zeile: Zeit + Commit).

## Danach (Kette, nicht Codex)
Claude: Peilung/Tor gegen Teil A+B (AUC der Zufallsprobe neu), Regel C in Filter uebernehmen, Teil D in anschlussdach-Stufe pruefen. Ergebnis zurueck an den Nutzer.
