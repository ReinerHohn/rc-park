# Massnachweis Schwabentor Nachbarhaus (Fachwerkhaus + Haus mit Torbogen, LoD2 Tvdv) (automatisch aus masstabelle.json, 2026-11-16)

Status je Mass: **OK** = Istwert im Sollbereich der Quelle; **WIDERSPRUCH** = Quellen uneins (nicht gemittelt); **FEHLER** = Modell verletzt die Quelle.
Massstab: *dokument/lod2/laser* = absolut; *foto_intern* = bekanntes Mass im selben Foto; *modell* = zirkulaer (nur Richtung belastbar).

| Merkmal | Ist | Soll | Quelltyp | Massstab | Status | Quelle |
|---|---|---|---|---|---|---|
| Wasserdicht (1=ja) | 1.00 | 1..1 | modell | - | OK | Druckfaehigkeit |
| Anzahl getrennte Koerper | 1.00 | 1..1 | modell | - | OK | Schwebende Teile |
| Durchfahrt (tor_n_scheitel) (m) | 6.36 | 6.15..6.55 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py --kamera/--ebene auf der Fassadenebene (Wandgerade aus der dichten Wolke), Kameras aus dem SfM-Neuaufbau; Torbogen Nord Scheitel innen 6,35 m (Foto 113310) |
| Durchfahrt (tor_s_scheitel) (m) | 6.40 | 6.2..6.6 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py --kamera/--ebene auf der Fassadenebene (Wandgerade aus der dichten Wolke), Kameras aus dem SfM-Neuaufbau; Torbogen Sued Scheitel innen 6,39 m (Foto commons 217) |
| Laube Nordost (laube_scheitel) (m) | 5.84 | 5.65..6 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py --kamera/--ebene auf der Nordost-Fassade (Wandgerade aus der dichten Wolke), Foto 113529: Scheitel innen 5,83 m |
| Laube Nordost (laube_halb_w) (m) | 2.71 | 2.55..2.85 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py --kamera/--ebene auf der Nordost-Fassade (Wandgerade aus der dichten Wolke), Foto 113529: lichte Breite 5,41 m, Achse u 4,535 |
| Laube Nordost (laube_halb_o) (m) | 2.70 | 2.55..2.85 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py --kamera/--ebene auf der Nordost-Fassade (Wandgerade aus der dichten Wolke), Foto 113529: lichte Breite 5,41 m |
| Nordgiebel: Lage der Geschossflaeche A (x, m) | 4.10 | 4..4.16 | sfm_bodenanker | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | dichte Wolke sfm_neu (Lage der Fachwerkflaeche je Geschoss, Haeufigkeitsmaximum in x, Raster 5 cm) |
| Nordgiebel: Lage der Geschossflaeche B (x, m) | 4.29 | 4.19..4.35 | sfm_bodenanker | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | dichte Wolke sfm_neu (Lage der Fachwerkflaeche je Geschoss, Haeufigkeitsmaximum in x, Raster 5 cm) |
| Nordgiebel: Lage der Geschossflaeche C (x, m) | 4.49 | 4.39..4.55 | sfm_bodenanker | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | dichte Wolke sfm_neu (Lage der Fachwerkflaeche je Geschoss, Haeufigkeitsmaximum in x, Raster 5 cm) |
| Nordgiebel: Lage der Geschossflaeche D (x, m) | 4.67 | 4.57..4.73 | sfm_bodenanker | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | dichte Wolke sfm_neu (Lage der Fachwerkflaeche je Geschoss, Haeufigkeitsmaximum in x, Raster 5 cm) |
| Nordgiebel: Firsthoehe (m) | 25.34 | 25.15..25.55 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Ortgangebene x 5,12, Fernfoto 113033 (72 m): First z 25,35, y 2,72 |
| Dach Teil 1, Westflaeche bei y 6,0 (m) | 19.90 | 19.7..20.1 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py Ortgang rechts: Neigung 1,66 ab First (y 2,72 / z 25,35) -> z 19,9 bei y 6,0 |
| Nordgiebel Fenster A3: Breite der Fensternische (m) | 2.26 | 2.15..2.31 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Geschossebene, Picks ueber wand_ortho.py |
| Nordgiebel Fenster A2: Breite der Fensternische (m) | 1.50 | 1.37..1.53 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Geschossebene, Picks ueber wand_ortho.py |
| Nordgiebel Fenster B3: Breite der Fensternische (m) | 0.72 | 0.6..0.72 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Geschossebene, Picks ueber wand_ortho.py |
| Nordgiebel Fenster C2: Breite der Fensternische (m) | 1.48 | 1.34..1.5 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Geschossebene, Picks ueber wand_ortho.py |
| Nordgiebel Fenster D: Breite der Fensternische (m) | 1.50 | 1.42..1.58 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Geschossebene, Picks ueber wand_ortho.py |
| Sued: Front des Vorbaus 2. OG (|x|, m) | 8.00 | 7.85..8.25 | sfm_bodenanker | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | dichte Wolke sfm_neu: Front bei x -7,9 (Ostteil) bis -8,15 (Westteil) |
| Sued: Front des Erkers 1. OG (|x|, m) | 7.90 | 7.8..8.15 | sfm_bodenanker | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | dichte Wolke sfm_neu: Erkerfront x -7,97..-8,02 |
| Sued: Giebelwand (|x|, m) | 6.93 | 6.77..6.99 | sfm_bodenanker | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | dichte Wolke sfm_neu: Giebelwand x -6,87 (z 15-21) |
| Sued 2. OG Fenster (2. von links): Breite der Fensternische (m) | 0.60 | 0.52..0.68 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Fassadenebene, Picks ueber wand_ortho.py |
| Sued Zwischengeschoss Vierer-Fenster: Breite eines Lichts zwischen den Steinpfosten (m) | 0.54 | 0.44..0.62 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | Ablesung am entzerrten Foto 113857 (Wandebene): vier Lichter je ~0,5 m, Steinpfosten ~0,3 m; Gesamtbreite 2,96 m aus foto_mass (M-113857-007) |
| Sued Giebel Doppelfenster links: Breite der Fensternische (m) | 1.76 | 1.67..1.87 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Fassadenebene, Picks ueber wand_ortho.py |
| Sued: kleiner Rundbogen, Scheitel (m) | 3.84 | 3.7..3.95 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Wandebene, Foto 113857 |
| Querdach zum Turm: Firsthoehe bei y 8,5 (m) | 22.48 | 22.2..22.8 | sfm_bodenanker | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | dichte Wolke sfm_neu: Median z je 0,5-m-Streifen, Scheitel 22,52 bei x -2,0 (911 Punkte) |
| Nordost Loggia: groesstes Feld zwischen den Saeulen (m) | 2.18 | 2.1..2.6 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | Ablesung am entzerrten Foto 113529: Saeulen bei u 2,84 und 5,25, Oeffnung u 0,63..7,69 (lichte Breite 7,05 m aus foto_mass) |
| Nordost Doppelfenster 1. OG: Breite der Fensternische (m) | 1.40 | 1.3..1.5 | foto_kalibriert | SfM-Neuaufbau, Rahmen = Lasermassstab 0,933 | OK | foto_mass.py auf der Fassadenebene, Foto 113529 |

## Belegt durch

- **modell**: 2 von 2 Pruefungen gruen (Druckbarkeit, keine Realitaetsaussage)
- **foto_kalibriert**: 18 von 18 Pruefungen gruen (Kamera aus amtlichen Ankern (LoD2/DOM1), Pixel->Meter auf bekannter Ebene; +-0,1-0,3 m je Mass, +-1 m systematisch in der Hoehe (Ankerhoehen))
- **sfm_bodenanker**: 8 von 8 Pruefungen gruen (COLMAP-Netz je Fassadenseite (tools/sfm_ausrichten.py), 7 Parameter aus LoD2-Eckkanten in >= 4 Fotos, Hoehenlage aus ANNAHME Strassenkamera 1,7 +- 0,6 m; Massstab +-2-3 %, Hoehe +-0,7 m systematisch; sieht keine Fassadenzaehlung (Punkte, keine Semantik). Register AH)

## Elemente des Generators: 20 belegt, 0 Annahmen

- dach: Dach Teil 0 (sattel_a) - Laser DOM1 (tools/dach_vermessen.py) ueber LoD2 DEBW_0010007Tvdv-Grundriss Teil 0
- wand: Grundriss Teil 0 - LoD2 DEBW_0010007Tvdv GroundSurface 0
- dach: Dach Teil 1 (sattel_b) - Laser DOM1 (tools/dach_vermessen.py) ueber LoD2 DEBW_0010007Tvdv-Grundriss Teil 1
- wand: Grundriss Teil 1 - LoD2 DEBW_0010007Tvdv GroundSurface 1
- dach: Dach Teil 2 (sattel_b) - Laser DOM1 (tools/dach_vermessen.py) ueber LoD2 DEBW_0010007Tvdv-Grundriss Teil 2
- wand: Grundriss Teil 2 - LoD2 DEBW_0010007Tvdv GroundSurface 2
- dach: Fluegel (Teil 0): Dach als Hoehenfeld aus dem DOM1-Laser - DOM1-Laser 1 m (LGL), bilinear auf 0,5 m; Grundriss LoD2
- wand: Fachwerkbalken Nordgiebel, Geschosse A-D (flaches Relief 3,5 cm) - Mehrfoto-Fassadenbild (fassade_ortho.py, 12 Fotos, Median) -> tools/fachwerk_aus_ortho.py (Helligkeitsschwelle)
- wand: Fachwerk oberstes Giebelfeld (Pfosten, 2 Riegel, 2 Streben) - foto_mass.py Foto 113033 auf der Giebelflaeche (M-113033-011..-013)
- wand: Nordgiebel: fuenf Fachwerkgeschosse mit Auskragungen, Ortgang, 9 Fenster, Steinfenster 1. OG - foto_mass.py (M-113033-001..-007, M-113210-001..-007, M-113144-001/-002), Picks ueber wand_ortho.py; Geschossebenen aus der dichten Wolke
- wand: Stufenquader an den Ortgaengen des Suedgiebels (7 Bloecke) - foto_mass.py auf der Suedwandebene, Foto dl_openverse__ov_0005 (M-ov_0005-001..-007)
- wand: Blendmasswerk der Erkerbruestung Sued (4 Felder, Mandel mit S-Schwung) - Foto 113857: Felder unter den vier Erkerfenstern (Fensterlagen M-113857-005/-006)
- wand: Suedfassade scharf: Giebel, Vorbau 2. OG mit 10 Fenstern, Erker 1. OG, Pultdach, 10 Wand-/Giebelfenster, kleiner Rundbogen - foto_mass.py (M-113857-001..-011, M-113855-001..-003), Picks ueber wand_ortho.py; Ebenen aus der dichten Wolke
- dach: Querdach zum Turm (Sattel, First z 22,5 in der Turmachse) - dichte Wolke sfm_neu (Median je 0,5-m-Streifen); Augenschein Nord-Fernfoto 113033
- wand: Masswerk der Loggia-Bruestung (3 Felder, Fischblasen, durchbrochen) - Foto 113529: Feldteilung abgelesen, Bruestungshoehe M-113529-007
- wand: Nordost-Fassade scharf: Loggia mit Bruestung und zwei Saeulen, 2 Doppelfenster, Rundfenster - foto_mass.py auf der Fassadenebene, Foto 113529 (M-113529-005..-011), Picks ueber wand_ortho.py
- wand: Laube Nordost (dritter Bogen) - foto_mass.py auf der Fassadenebene, Foto 113529 (M-113529-001..-004), Gegenprobe Foto 113452 (gleiche Kanten aus anderem Winkel)
- wand: Durchfahrt (zweiter Torbogen) Nord und Sued - foto_mass.py auf den Fassadenebenen, Fotos 113310 (Nord) und commons 217 (Sued): M-113310-001..-004, M-commons217-001..-003
- dach: Firststange und Kamin am Nordgiebel - foto_mass.py Foto 113033 (M-113033-008..-010)
- wand: Gebaeude hohl, 37 Fenster durchgebrochen - Nutzerauftrag 16.11.2026; Fensterrechtecke wie oben gemessen

## Beobachtungen ohne Pruefung

- heute Anlage: Quellen sichten: Dokumente (Hoehe), LoD2 (Grundriss/Traufe), DOM1 (Dachform), Fotos je Seite -> objekt.json/quellen fuellen, Zeilen mit Quelle anlegen
- 2026-11-15 Claude: Durchfahrt: die halbe lichte Breite (Nord 3,20 m, Sued 3,15 m; M-113310-001, M-commons217-001) laesst sich an diesem Objekt nicht pruefen - der turmseitige Pfeiler liegt bei u 6,5 und damit AUSSERHALB des LoD2-Grundrisses dieses Hauses (Hausende u 6,35): der Bogen ueberspannt das ganze Erdgeschoss, die Pfeiler gehoeren zum Turm bzw. zur Nachbarwand. Zwei falsch gestellte Pruefungen wieder entfernt. -> Pfeiler der Durchfahrt als eigene Bauteile (am Turm-Eck und am Ostende) aus Fotokanten bauen, dann Breite pruefen; zweite Bogenhaelfte in einem Foto von Osten messen (Symmetrie ist ANNAHME)
- 2026-11-15 Claude: Nordfassade Teil 1 ist ein symmetrischer Fachwerk-Steilgiebel (First y 2,72 / z 25,35, Ortgangneigung 1,66 = 59 Grad; M-113033-001..-003), vier Auskragungen (Wolke: x 4,08 / 4,27 / 4,47 / 4,65 / 4,92), Fenster je Geschoss (M-113210-001..-007, M-113144-001/-002, M-113033-004..-007). Im Modell bisher: weiches Netz-Relief, Laserdach 0,4-0,9 m ueber dem gemessenen Ortgang, Haus endet bei y 9,3 statt 9,84 (Turmkante). -> Giebel scharf bauen (Geschossplatten, Fenster, Dach nach Ortgang); danach Fachwerkbalken per Mehrfoto-Sweep (kanten_tiefe_sweep_flaeche), Balkenkoepfe, Eckquader, Steinfenster-Pruefung (Zaehlung per foto_zaehlung.py)
- 2026-11-15 Nutzer (Bildschirmfotos 21:20, 'Fenster zu weiche Kanten, alles schaerfer'): Suedfassade Teil 1 besteht nur aus weichem Netz-Relief (Fenster matschig, Fetzen am Dach). Entzerrte Fotos 113857/113855: verputzter Steilgiebel (First u 1,7 / z 25,35, Ortgangfuss z 16,8, Breite dort 10,3 m), Vorbau 2. OG (11,4 m breit, 1,15 m vor der Wand, z 10,04-13,4, 10 Fenster), Erker 1. OG (4,12 m, Masswerkbruestung), Pultdach z 13,4-14,4, Wandfenster, kleiner Rundbogen (2,89 m, Scheitel 3,83). M-113857-001..-011, M-113855-001..-003. -> scharf bauen; offen: Steingewaende/Eckquader (Farbe), Masswerk der Erkerbruestung, Konsolenform, Stufenquader am Ortgang, Fenster im Erker-Seitenteil
- 2026-11-16 Nutzer (Bildschirmfoto 00:16: 'Warum fehlt dieses Dach, obwohl die Punktwolke da ist?'): Zwischen Giebel und Turm liegen 17 000 dunkle (ziegelfarbene) Wolkenpunkte bis 6 m UEBER der Hauptdachflaeche: ein QUERDACH zum Turm (Sattel, First Ost-West bei x -2,0 = Turmachse, z 22,5; Neigung Sued 1,55, Nord 1,44; reicht bis an die Turm-Ostwand y ~9,6). Im Modell fehlte es ganz. Auch im Nord-Fernfoto 113033 als waagerechte Firstlinie rechts hinter dem Fachwerkgiebel zu sehen. -> Querdach bauen (Form aus der dichten Wolke, Foto nur Augenschein); First/Traufen am Foto nachmessen, sobald ein Foto es frei zeigt
- 2026-11-16 Claude (Kontrollbild modell_ansicht von Nordost): Fluegel (LoD2-Teil 0) im Modell viel zu hoch: angepasstes Satteldach First 21,7 m ueber dem ganzen Teil, die Wand steht vor der linken Haelfte des Fachwerkgiebels (deshalb 3 Fenster nicht geoeffnet). Am Foto Traufe dort ~10-11 m. -> Dach des Fluegels als Laser-Hoehenfeld (tools/laserdach.py); danach Traufe/Gauben am Foto messen
- 2026-11-16 Claude (Modell neben Foto 113529): Nordost-Fassade (Fluegel mit Laube) ist nur weiches Netz-Relief: Loggia im 1. OG (7,05 m breit, Bruestung z 6,9-8,0 mit Masswerk, offen bis z 9,83, zwei Saeulen), zwei Doppelfenster rechts (1,40 x 1,46 und ~1,47 x 1,37), Rundfenster (Steinring 1,42 m, Mitte z 2,85), Traufe z 10,0. M-113529-005..-011. -> scharf bauen; offen: Masswerk der Bruestung, Saeulenform, Holzstreben der Laube, Walmdach (jetzt Laser-Sattel), Dachgelaender
- 2026-11-16 Nutzer: Nutzer (3D-Seite V38, 06:46): 'alles, was in Wirklichkeit durch ein Loch ist, zum Beispiel Fenster, muessen Loecher werden' - Fenster sind nur 12-17 cm tiefe Nischen im Vollkoerper. -> bauteile.aushoehlen (Wandstaerke ANNAHME), Fenster durchbrechen; Anzeige mit ebenen Flaechennormalen; Eckquader oben eben mit Fotokontur
- 2026-11-16 Nutzer (3D-Seite V39, 07:11): Dritter Bogen (Laube Nordost): 'das musst du noch durchbrechen, das ist keine Wand, das ist ein Tor'. Bisher 4 m tiefe Halle mit Rueckwand (ANNAHME). -> Durchgang bis zum kleinen Rundbogen der Suedseite verbinden (Weg im Inneren ANNAHME: gerader Gang vom Suedbogen nach Osten bis in die Halle)
- 2026-11-16 Claude (Modell neben Foto 113033): Am Nordgiebel fehlen die Firststange (1,36 m, M-113033-008) und der Kamin rechts hinter dem Ortgang (Haube 0,57 x 0,58 m, Oberkante z 24,78 bei angenommener Ebene x=3,0; M-113033-009/-010). -> bauen; Kamintiefe hinter dem Giebel ist ANNAHME
- 2026-11-16 Nutzer (Bild ~/Bilder/sdfsfssdfdsfs.png: Foto neben 3D-Seite, 5 Markierungen): (1) Turmdach: im Foto unten ausgeschweift (Aufschiebling) mit weitem Ueberstand, Modell gerade; (2) Eckquader oben links fehlen/zu schwach; (3) zwei Flecken unter dem linken Nordfenster; (4) Vordach/Galerie Nord: Riegel zwischen Wandbild und Bruestungsband fehlt; (5) zweiter Torbogen (Nachbarhaus): Bogenform falsch - bauteile.spitzbogen gab bei gedrueckten Boegen (Stich < halbe Breite) einen waagerechten Sturz statt eines Scheitels (betrifft auch Laube und Turmtor Sued). -> spitzbogen als Vier-Zentren-Bogen; Dachprofil am Foto messen; Fotoquader bis unter den Fries; Galerie am feinen Fassadenbild messen
- 2026-11-16 Claude (Foto 113857 neben Modell): Erkerbruestung Sued (z 6,95-7,95): vier Blendmasswerk-Felder an der Front (je eines unter jedem Fenster, stehende Mandel mit S-Schwung, nicht durchbrochen), dazu je eines an den Schraegseiten; im Modell glatte Wand. -> bauteile.Wand.blendfeld_mandel unter den vier Erkerfenstern; Schraegseiten spaeter
- 2026-11-16 Claude (Sonnenfoto dl_openverse__ov_0005 neben Modell): Suedgiebel: Stufenquader an beiden Ortgaengen fehlen (rechts oben eine Kette z 22,6-24,8, sonst Einzelpaare; M-ov_0005-001..-007), ebenso Quaderohren an den Giebelfenstern. -> bauteile.Wand.ortgang_quader mit den gemessenen Bloecken; Fensterohren spaeter

## Grenze

Offene Daten (Laser 1 m, Fotos +-5-10 %, Dokumente mit unklarer Bezugshoehe) beweisen keine Masse auf den Zentimeter.
Dieser Nachweis sagt je Mass, welche Quelle es stuetzt und wie belastbar der Massstab ist; mehr ist ehrlich nicht moeglich.
