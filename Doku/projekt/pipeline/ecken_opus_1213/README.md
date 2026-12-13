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

## Ergebnis (eigenes, VOR dem Vergleich committet)
Werkzeug: `opus_ecken.py` (liste/bild/kachel/tri auf K-*.json der Kurzkette 20261213_003812, k1-Modell wie ecken_peilung).
Klicks: `klicks_opus.json`. Bild: `opus_punkte_ov0038.jpg` (B, R gross beschriftet; L ist von dort verdeckt).
Gestalt-Deutung aus den Fotos: der weisse Treppenturm steht an der Eckquaderung des Hauptturms; sein Kegeldach
stoesst an die Putzwand (Blickrichtung Az 115-166) mit einem Anschlussblech von B (oben, verschwindet unter einem
vorstehenden Eckquader) bis R (unten an der Traufe). L liegt auf der Gegenseite an den rauen Eckquadern.

- B First (oberes Ende Anschlussblech): (1,353; 21,531; 14,072) m, 5 Fotos, Spreizung 31,2 Grad, Restfehler Median 14,1 px
  (153447 14,1 | ov_0038 20,8 | 153502 5,2 | 114011 14,1 | 153229 9,7).
- R Traufe rechts (unteres Blechende an der Traufe): (-0,237; 21,404; 11,865) m, 7 Fotos, 42,7 Grad, Median 14,7 px
  (153256 15,1 | 153447 14,7 | ov_0038 8,2 | 153502 5,2 | 114011 10,1 | 153229 18,3 | 153521 14,9).
- L Traufe links (Traufband trifft Eckquader-Umriss): (2,763; 21,243; 12,197) m, 7 Fotos, NUR 23,8 Grad (Regel >= 30 VERFEHLT),
  Median 31,0 px (ov_0041 35,0 | orig2_189 16,5 | 153406 28,8 | 114125 33,0 | 153352 31,0 | 153337 33,6 | 153341 24,0).
  Nach eigener Regel KEINE sichere Ecke: der sichtbare Punkt ist ein Verdeckungs-T-Stoss (vorstehende Bossenquader
  verdecken das Traufende; der Stoss wandert mit dem Blick, Rueckprojektion streut in alle Richtungen ~30 px).
  Frontalblicke (Az 72-103) sehen L nicht (Turmkoerper davor). L wird nur unter Vorbehalt gemeldet.
- Restfehler 14 px auch bei B/R trotz Klick am selben Merkmal (Overlay geprueft): ANNAHME Kalibrierrest der SfM-Kameras
  (Sitzungen 06.11./23.11./Netzfoto gemischt) + Klickstreuung ~3-5 px; nicht weiter zerlegt.

Nullkontrolle (Blick, je 4 Fotos, Kachel 260 px um die Projektion):
- null_wand04: NEIN. 1 freie Sicht zeigt glatten Putz; 3 Fotos zeigen Himmel+Aeste bzw. unscharfe Streifen (Ast/keine Sicht = Ausschluss).
- null_dach03: NEIN. Kabel/Leitung (Ausschluss), rauer Putz ohne Kantenpaar, 2 Fotos zu dunkel.
- null_wand15: NEIN. Ein Foto zeigt Fallrohr-Bogen (nur dort, Parallaxe -> Ausschluss), 3 Fotos unscharfe Wand mit Schattenkanten.
- echt_schlitz_oben (obere linke Laibungsecke Schlitzfenster Treppenturm, Lage grob per Strahl x Zylinder nur zur Kamerawahl):
  JA in 4/4 (114035, 114112, 114059, 153420 unscharf).
- echt_schlitz_unten (untere rechte Ecke desselben Schlitzes): JA in 4/4 (114112 nur knapp, Krümmung des Zylinders).
Alle Vorab-Urteile bestaetigt (3 NEIN, 2 JA).

## Vergleich (NACH Commit a2d184a4e gelesen: origin/codex-s0a-1213 anschluss_fotomarken.json; `vergleich.py`, `vergleich.json`)
FEHLER ZUERST: meine Bezeichnung links/rechts ist gegen die Handmarken VERTAUSCHT (ich habe aus Blick Az 140 benannt).
Mit Tausch (`klicks_opus_LR_getauscht.json`) gilt, px = Rueckprojektion meines Punktes in die Markenfotos gegen die Marke:
- B First: 3D 0,32 m zur Handmarke; px Median 6,9 (8,0 / 1,1 / 6,9 / 6,5 / 27,1) -> T1 GRUEN (<= 17,3).
- Hand-L (= mein R, Blechende Putzseite): 3D 0,19 m; px Median 9,2 (6,4/5,4/12,0/4,0/18,2/11,9) -> T1 GRUEN (<= 22,3).
- Hand-R (= mein L, Eckquaderseite): 3D 0,86 m; px Median 59,6 (16,4/62,4/82,7/56,9) -> T1 ROT (> 18,6).
  Genau der Punkt, den mein Auge vorab als unsicheren Verdeckungs-T-Stoss gemeldet hat (Median 31 px, Spreizung 23,8 Grad).
- Automatik der Markendatei (`automatisch_m`): Abstand meiner Punkte B 1,36 m / Hand-L 0,47 m / Hand-R 1,36 m.
- T2 Nullkontrolle GRUEN (3/3 NEIN, 2/2 JA); T3 GRUEN (Regel-Commit 6adc70919 20:01, Vergleich nach 20:10).
- Aufwand: ca. 80 Werkzeugaufrufe gesamt (davon ~25 Bild-Ansichten), ~10 min Rechenzeit, kein GPU.
