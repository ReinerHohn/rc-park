# Ecken per Opus-Auge (Blindversuch 13.12.2026, Planschritt F)

Frage: Setzt ein Opus-Agent durch eigenes Ansehen der Fotos die Anschlussecken (First, Traufecke links/rechts
des Treppenturm-Kegeldachs an der Hauptturmwand) so gut wie die Handmarken? Erkennt sein Blick Nicht-Ecken
(Nullstellen), wo die Peilung scheiterte? Zweig `ecken-opus-augen-1213` (von `ecken-zufall-1213`).
OBERSTE REGEL: Gestalt nur aus Fotokanten; hier ausschliesslich Fotopixel + SfM-Kameras, keine Wolke.

## ENTSCHEIDUNGSREGEL (vorab committet, VOR jedem Blick auf Handmarken/Peilung/Tore)

Ein Bildpunkt ist eine ECKE, wenn ALLE gelten:
1. Kantenpaar: zwei gerade (oder schwach gekruemmte) Kanten mit deutlich verschiedener Richtung
   (Winkel >= ~25 Grad) enden bzw. schneiden sich im Punkt; beide Kanten sind je >= ~15 px lang sichtbar.
2. Flaechenwechsel: an den Kanten wechselt Material/Farbe/Helligkeit flaechig (z. B. gruenes/kupfernes
   Dach gegen Stein/Putz, Dach gegen Himmel, Putz gegen dunkle Oeffnung), nicht nur eine Linie auf
   gleicher Flaeche.
3. Silhouette/Tiefensprung bevorzugt: mindestens eine der Kanten ist Umriss (Dach gegen Wand/Himmel,
   Laibung gegen Oeffnung). Beim Anschluss: First = oberster Punkt, an dem die Dachflaechen-Umrisslinie
   die Wand trifft; Traufe links/rechts = Punkte, an denen die untere Dachkante (Traufe) die Wand trifft.
4. Mehrfoto-Konsistenz: derselbe Punkt ist in >= 3 Fotos aus verschiedenen Richtungen nach 1-3 erkennbar
   (fuer Triangulation >= 5 Fotos, Blickspreizung >= 30 Grad zwischen den aeussersten Kameras);
   Triangulation mit Restfehler <= ~8 px je Foto, sonst Foto pruefen/streichen (mit Grund).

NICHT-ECKE (Ausschluss), wenn eines gilt:
- gemalte/gefugte Linie: Linie ohne Flaechenwechsel links/rechts (Fuge, Quaderung, Farbstreifen,
  Putzriss) - beide Seiten gleiches Material, kein Tiefensprung;
- Ast/Laub/Kabel/Mast: duenne Struktur, die sich ueber Fotos hinweg gegen die Wand verschiebt
  (Parallaxe) oder in anderen Fotos fehlt;
- Schatten-/Lichtkante: Helligkeitswechsel, aber gleiche Textur/Farbton beidseitig, Lage wandert
  mit Sonnenstand/Foto;
- Spiegelung/Textur-Zufall: nur in 1-2 Fotos sichtbar, nicht triangulierbar konsistent;
- glatte Flaeche ohne Kantenpaar (Wandmitte, Dachmitte, Himmel).

Fotowahl-Regel (vorab): je Punkt >= 5 Fotos, Punkt frei sichtbar (kein Baum/Fahrzeug/Bildrand davor,
nicht unscharf), Ausschnitt mit Pixelgitter angesehen, Blickrichtungen der gewaehlten Kameras ueberdecken
>= 30 Grad. Unsicherheit je Klick ehrlich nennen (Ziel ~3 px).

## Nullkontrolle - VORAB-Urteil (vor dem Ansehen, nur Lage aus stellen.json, Fenster rh 0,6 / rv 0,5 m)
- null_wand04 (-7,69; 17,06; 17,51): erwartet NEIN - Zufallsstelle auf grosser Wandflaeche in 17,5 m Hoehe, keine bekannte Oeffnung/Kante dort.
- null_dach03 (-1,19; 10,87; 7,81): erwartet NEIN - Zufallsstelle auf einer Dachflaeche (vermutlich Gangdach/Bruecke), Flaechenmitte ohne Kantenpaar; Risiko: Dachrand im 0,6-m-Fenster.
- null_wand15 (1,90; 9,76; 13,16): erwartet NEIN - Wandflaeche; Risiko: Fenster/Fuge/Schatten im Fenster.
- echt_schlitz_oben / echt_schlitz_unten (Schlitzfenster im weissen Treppenturm, Ecken selbst gesucht): erwartet JA -
  Laibung dunkel gegen weissen Putz, Kantenpaar senkrecht/waagrecht.

## Ergebnis
(folgt nach der Triangulation; Vergleich mit Handmarken/Peilung erst nach eigenem Commit)
