# Entscheidungsregel Claude (Teil C) - VOR den Urteilen festgelegt (13.12.2026)

Zweck: Zeitstempel dieser Datei (Commit) liegt vor jedem Urteil in `rueckgabe_claude.json`. Gilt fuer Teil A (Stellen) und Teil B (neue Ecken).
Quelle: nur Fotos + SfM-Kameras der Kurzkette `kurz_20261213_003812` (K-Dateien mit k1). Keine Wolke/LoD2/Modellform als Urteilsgrund.

## Ablauf je Stelle (Teil A)
1. Fotowahl: kalibrierte Fotos, die den Stellen-Mittelpunkt im Bild haben (Bundle-Guete nicht "schlecht"), Auswahl per
   `ecken_peilung.fotos_laden` (Richtungsfaecher reihum), davon die 4-6 mit groesstem Fensterradius in px und verschiedenen Faechern.
2. Ausschnitt je Foto um die Projektion des Mittelpunkts, Fenster = Ellipsoid rh/rv der Stelle (projiziert als Kreis mit Radius
   f*max(rh,rv)/Tiefe), Pixelgitter 50 px (Originalpixel), Mittelpunkt als Kreuz.
3. Freie Sicht: Foto zaehlt nur, wenn der Fensterbereich nicht von Baum/Fahrzeug/Person/Schild/Bildrand verdeckt ist. < 3 freie Fotos
   -> Urteil "ecke": null (nicht beurteilbar), Grund nennen.
4. Urteil "Ecke ja" nur, wenn in >= 3 freien Fotos aus verschiedenen Richtungen INNERHALB des Fensters dieselbe physische Ecke liegt.

## Was als Ecke zaehlt
- Ein Punkt, an dem zwei oder mehr KOERPERKANTEN des Baus zusammenlaufen bzw. eine Koerperkante endet: Gebaeude-/Turmecke
  (Kante zwischen zwei Wandflaechen) mit Traufe/Sockel/Gesims, Fenster-/Tuerleibungsecke (Rahmen/Laibung mit Tiefe), Gesimsecke,
  Dachanschluss (Dachflaeche trifft Wand), Gratende/Firstende, Uhr-/Erkerrahmen-Ecke mit Relief.
- Merkmal einer Koerperkante: Helligkeitssprung durch unterschiedliche Flaechenneigung (Licht-/Schattenseite), die in Fotos aus
  verschiedenen Richtungen am GLEICHEN Bauort liegt (wandert nicht mit dem Blickwinkel) und deren Lage sich gegen die Wand
  parallaktisch passend verschiebt (Vorsprung/Ruecksprung).

## Was ausgeschlossen wird (keine Ecke)
- Gemalte Linie/Wandmalerei (Schwabentor-Ostseite Bild!), Farbgrenze ohne Tiefe: gleicher Helligkeitssprung unabhaengig vom Licht,
  keine Parallaxe gegen die Wandflaeche.
- Mauerfuge/Steinkante im Quaderverband: Fugenkreuz ist kein Bauteil-Eckpunkt (zu klein, wiederholt sich im Raster).
- Ast/Baum/Laterne/Kabel/Schild vor der Wand: Kreuzung wandert mit dem Blickwinkel (Verdeckungsstoss), Ort in den Fotos uneinig.
- Schattenkante/Schlagschatten: Lage haengt vom Aufnahmezeitpunkt ab, in Fotos anderer Tageszeit woanders.
- Verdeckungsstoss (T-Stoss): eine Kante endet scheinbar an einer naeheren Kante - Endpunkt liegt je Blickrichtung woanders.
- Bildrand/Ueberbelichtung/Unschaerfe: nicht beurteilbar statt "nein".
- Glatte Flaeche (Putz, Dachziegel-Feld, Quaderflaeche ohne Bauteilwechsel) im ganzen Fenster -> "Ecke nein".

## Endpunkt einer Firstkante (Teil C, Frage)
- First = Schnitt zweier Dachflaechen (Helligkeitswechsel hell/dunkel entlang einer geraden Linie). Endpunkt = dort, wo diese
  Linie in mehreren Fotos an derselben Stelle aufhoert: an der Wand (Anschluss) oder an der Kegel-/Turmspitze. Pruefung: der
  Endpunkt muss in >= 3 Fotos aus verschiedenen Richtungen auf dieselbe 3D-Lage triangulieren (Restfehler wenige px); liegt der
  scheinbare Endpunkt je Foto woanders, ist es ein Verdeckungsstoss (First verschwindet hinter naeherer Dachflaeche/Wand), keine Ecke.

## Teil B (neue Ecken)
- Nur Ecken an anderen Bauteilen als dem Treppenturm-Dach. Je Ecke >= 4 Fotos, Spreizung der Sehstrahlen >= 30 Grad,
  Pixel im kalibrierten Originalbild (inkl. k1), Triangulation `tools/foto_mass.py --tri` (Kurzketten-K-Dateien), Restfehler je Foto
  aus Rueckprojektion. Ecke wird verworfen, wenn ein Restfehler > 8 px (nach Nachklicken) oder Fotos uneinig sind.

## Haelften (Teil A, aus Ziehungsregel stellen.json: je Schicht abwechselnd A/B)
- Haelfte B (zuerst): null_wand01,03,05,07,09,11,13,15,17, null_dach01,03,05,07, null_rot_alt (Holdout extra).
- Haelfte A (danach): null_wand00,02,...,16, null_dach00,02,04,06.
- Die 6 Stellen echt_* sind nicht Teil der 27 und werden nicht beurteilt (Id verraet die Klasse).
