# Finder-Recall an dokumentierten Befunden (08.12.2026, nur Lesen/Zaehlen)

Quelle der Fleckenliste: `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261208_120747/repo/modelle/schwabentor-1122/audit/abweichungen.json`
(finder_version 9abff42e2d5d, 141 gemessene Fotos, 110 Flecken ohne "ungeprueft", Schwere-Summe 44,1; der juengste Finder-Lauf, die
Kurzketten des Tages haben 3 verschiedene Dateien gleicher Groesse). Konstanten: TOL_M 0,2, BUENDEL_M 0,8, MIN_FLECK_M2 0,04, MIN_FOTOS 3.
Achsen: +x Nord, -x Sued, +y West, -y Ost; Nordwand x~3,3, Suedwand x~-7,9, Ostwand y~9,4, Westwand y~21-23, Treppenturm (1,5; 22,8).

## Grenze der Messung (wichtig)
Kein einziger Befund BL3..BL15 oder ABW65..69 traegt eine 3D-Koordinate (`tools/befunde_status.json`: nur Text, Seite, Foto-Namen).
Die Trefferregel "Fleckmitte <= 0,8 m von der Stelle" ist damit NICHT streng anwendbar. Ersatz: je Befund eine Zonenkiste aus Seite +
Hoehenband (Text, Bauteilzonen `abdeckung` des Finders, TOR119/125/126/130 fuer Koordinaten), Treffer = Fleckmitte <= 0,8 m von der Kiste.
Das ist schwaecher als die Punktregel (ANNAHME: Kisten richtig geschnitten). Ausserdem stammen BL3..BL15 vom wand1-Stand 30.11.; das
Modell hat sich seither geaendert, ein fehlender Fleck kann also auch "inzwischen behoben" heissen. Ausgenommen: gebaut (BL1, BL2, BL7, BL19),
widerlegt (BL6, BL16, BL17, BL18).

## Ergebnis je Befund
- BL3 Ostwand glatt: GEFUNDEN (Zone). Ost z 25-38,5: 15 Flecken, u. a. #13 fehlt_kante S 0,88 (-2,3; 9,3; 31,0; 1,32 m2, 26 Fotos), #5 versetzt S 1,18.
- BL4 Sockel Buckelquader: GEFUNDEN, schwach. Zone feinrelief_z0-100 BEFUND (34 Flecken); Sockel z <= 4: West 4, Sued 6, Nord 8 Flecken, groesster
  #16 versetzt Sued S 0,81. Es sind Einzelkanten, nicht "falsche Oberflaechenform" (flaechige Textur sieht der Kantenvergleich nicht).
- BL5 Eckquaderung: GEFUNDEN (Zone). eckquader_z100-267 / z180-361 / z311-361 BEFUND mit 33, 15 Flecken.
- BL7: gebaut, ausgenommen. BL8 Sichel unter Haube: GEFUNDEN. rund_rund0_dach BEFUND [46, 101]; #46 zuviel_kante (3,0; 22,6; 11,8) S 0,33.
- BL9 Platte links Nordgalerie: GEFUNDEN. Kiste aus TOR126 (ANNAHME gleiche Stelle): #6 (3,7; 10,4; 11,2) versetzt S 1,17 und #85 (4,1; 10,3; 11,8), Abstand 0.
- BL11 Suedfenster ueber Georgsbild: GEFUNDEN. #25 fehlt_kante S 0,62 (-7,7; 15,2; 23,3; 0,90 m2, 62 Fotos), Fenster f01 laut TOR119/130 z 23,9 -> ~0,7 m.
- BL14 Westfenster-Rahmen/Kritzelstriche: NICHT GEFUNDEN. Alle fenster_f03_*-Zonen "gemessen, ohne Befund"; einziger Fleck #111 ist ungeprueft (1 Foto).
- BL15 Durchfahrt-Decke: NICHT GEFUNDEN (Decke selbst). `kantentiefe.befunde` = 0 in diesem Lauf (1206a: 1 Fleck z 6,59, S 1,48). Nur Randflecken:
  #81 Innen fehlt_kante S 0,15 (-5,1; 12,9; 5,8), #19 umriss_innen S 0,75 (3,3; 15,5; 5,6, Stirnbogen), #83 Nord zuviel_kante S 0,15.
- ABW65 Nord-Uhr eifoermig: NICHT GEFUNDEN. "Uhr f00/f01" steht unter `zeitveraenderlich` (95 117 px ausgenommen) und als UNGEPRUEFT ROT (0 messende Fotos);
  nur #65 fehlt_kante S 0,20 am Rand (3,3; 16,5; 32,6).
- ABW67 Band/Gesims: TEILWEISE (1 von 3 Seiten). Nord #31 fehlt_kante S 0,49 (gesims_f00_z273-281 BEFUND). West (gesims_f03) und Sued (gesims_f01) "gemessen, ohne Befund".
- ABW69 Dach/Traufkasten/Laterne: TEILWEISE. umgang_z360-376 BEFUND (16 Flecken), laterne #1 zuviel_kante S 0,22; Dach 12 mm (~1 m) zu hoch: kein Fleck an der Dachspitze.
- ORT NICHT BESTIMMBAR: BL10 (Westecke Sued, "3-4 m hoch": Kandidaten #27 zuviel_kante S 0,56 bei z 2,6 y 17,3 = 1,2 m daneben, #36 S 0,44 z 0,2), BL12 (Wuerfel West, Lage
  nur "neben dem Turm"; 15 Flecken im 4-m-Kreis, aber kein Ort), BL13 (Zackenfacetten Galeriedach, Hoehe unbekannt), ABW66 (flaechige Nahtlinien), ABW68 (Klotz Sued unten rechts / Nord links).

## Recall
Bestimmbar: BL3, BL4, BL5, BL8, BL9, BL11, BL14, BL15, ABW65, ABW67, ABW69 = 11. Gefunden: 6 (BL3, 4, 5, 8, 9, 11) -> Recall 6/11 = 55 %;
mit zwei Teiltreffern je halb (ABW67, ABW69): 7/11 = 64 %. Nicht bestimmbar: 5 von 16. Stichprobe klein, Kisten geschaetzt: Groessenordnung, kein Gütewert.

## Nicht gefunden und vermutete Ursache
- BL15 Decke: glatte Flaeche gegen glatte Flaeche; Kantentiefe-Art (KT_MIN_M 0,3 m, >= 3 getrennte Ausgangsfotos) bleibt in diesem Lauf bei 0 Befunden; Tiefe 0,3-0,6 m ist nahe an TOL_M/Unschaerfe 0,08-0,45 m.
- BL14 West-Fenster: Relief/Rahmentiefe unter TOL_M 0,2 m und Kritzelstriche < MIN_FLECK_M2 bzw. keine Modellkante; Zone zaehlt als "gemessen ohne Befund" (Aufloesung, nicht Zone/Kamera).
- ABW65 Uhr: Zone-Ausschluss "zeitveraenderlich" (Zeiger), also kein Fleck moeglich - Konstruktionsluecke, nicht Aufloesung.
- ABW67 West/Sued: Band schief/vorstehend ist eine Tiefen-/Hoehenabweichung weniger Zentimeter (Ausladung 0,09 m < TOL_M); nur Nord hat eine fehlende Kante.
- ABW69 Dachhoehe 12 mm Modell ~1 m: kein Dachflaechen-/Spitzenumriss-Fleck; Himmelsumriss-Vergleich greift nur mit Kamerarauschen-Toleranz (> 0,2 m?), ANNAHME.
- Allgemein: kleine Flecken (S < 0,2, < 0,1 m2) liegen unter dem Bundel-/Beurteilungsrauschen; der Finder kennt nur Fleckflaeche, nicht "falsche Oberflaechenform" bei gleicher Kante (Buckelquader, BL4).

## Folge (Luecke im Messverfahren)
Es gibt kein recall.json. Befunde brauchen ein Feld `ort` (xyz oder Kiste + Seite) in `tools/befunde_status.json`/`masstabelle.json`, damit der Recall je Lauf
maschinell mit BUENDEL_M gezaehlt werden kann. Nicht erledigt (nur Lesen/Zaehlen).
