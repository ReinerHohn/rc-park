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

## Nachtrag 08.12. nachmittags: Recall maschinell (`tools/finder_recall.py`, Zweig finder-recall-ort-1208)
Schema `ort` in `tools/befunde_status.json` (Pruefung `befund_status.ort_fehler`, Teil von `--pruefen`): genau eines von `xyz [x,y,z]` oder
`kiste {min,max}`, `seite`, `quelle` NUR `finder_fleck` | `foto_triangulation`, `beweis` Pflicht (finder_fleck: abweichungen + fleck_id +
finder_version; foto_triangulation: fotos >= 2). Setzen nur per `finder_recall.py ort_setzen <id> --abweichungen <json> --fleck <n>`.
Messen je Lauf: `finder_recall.py messen <audit/abweichungen.json> --lauf <L> [--laufbuch <datei>]` -> `audit/recall.json` + Zeile
`FINDER-RECALL ... g/n (%), ort fehlt k, nicht gefunden: ...`. Gezaehlt: Befunde des Objekts, nicht gebaut/widerlegt.

ort gesetzt (eindeutiger Fleck <= 0,8 m zur Befundstelle, Quelllauf kurz_20261208_120747, finder_version 9abff42e2d5d):
- BL8 <- #46 zuviel_kante West (2,97; 22,56; 11,83): Haubenfuss rund_rund0_dach z 11,7, einziger Formfleck im 1,6-m-Umkreis (#101 liegt 2,9 m weg, Innen).
- BL9 <- #6 versetzt (3,68; 10,43; 11,21), band_f00_z114-119 = Galeriebodenhoehe; #85 liegt 0,71 m daneben (< BUENDEL_M = dieselbe Stelle).
- BL11 <- #25 fehlt_kante Sued (-7,71; 15,16; 23,34), Fenster f01 laut TOR119/130 z 23,9 -> ~0,6 m; kein weiterer Fleck im 1,6-m-Umkreis.

ort NICHT gesetzt (Grund):
- BL3, BL4, BL5: flaechige Befunde (ganze Ostwand / Sockel dreier Seiten / Eckquaderung aller Seiten), 15-34 Flecken je Zone - kein eindeutiger Fleck; eine Wandkiste waere ANNAHME (Zonenkisten des Berichts), keine Daten-Herkunft.
- ABW67 (3 Seiten, nur Nord hat Fleck #31), ABW69 (Dachhoehe + Traufkasten + Laterne, mehrere Stellen): ein Ort je Befund passt nicht; Aufteilen in Einzelbefunde waere neue Befund-IDs (Hauptsitzung).
- BL14, BL15, ABW65 (nicht gefunden): ort nur aus Foto-Triangulation erlaubt; die Belegfotos der Blindpruefung (`/media/oem/rcdaten/tmp/blindpruefung_1130/`) tragen keine Pixelmarken, es gibt keine Triangulation -> 'ort fehlt'.
  Naechster Schritt: je Befund 2 Fotos, Pixelpunkt am Fehler, `tools/foto_mass.py`, Eintrag mit quelle foto_triangulation.

Recall am Quelllauf: 3/3 (100 %) - ZIRKULAER (Orte stammen aus genau diesem Lauf), kein Guetewert. Aussagekraeftig ab dem naechsten Finder-Lauf
(neues STL/neuer Finder). ort fehlt: 54 offene Befunde des Objekts (u. a. alle TOR/ABW ohne Fleck-Zuordnung).
ACHTUNG: der Quelllauf liegt in einem Kurzketten-Ordner, den `vorab-tor raeumen` loeschen kann; der Beweis traegt deshalb Fleck-Art, Schwere,
Bauteil, finder_version und stl_sha1 selbst.


## Aus kanten-messen.md verschoben (Budget 110 Zeilen, 08.12.)
- Recherche Stand der Technik 08.12. (`modelle/RECHERCHE_STAND_DER_TECHNIK_1208.md`): Render-gegen-Foto-Vergleich und Linien-Mapping 2023-2026 gesichtet; kein Fund mit gemessener < 10-cm-Fassadenaufloesung; IncreLM (BSD-3, geprueft) + Line3D++ (MPL-2.0, geprueft) lizenzfrei testbar, S23DR (Gewichte NC, Wolke-Gestalt) und LiP-Map (keine Lizenz) nein; Ideen DINOv2-Differenz + SAM-Masken-Ausbreitung -> ℹ Plan, ungemessen
- 08.12. · FINDER-RECALL MASCHINELL (Synonyme: recall.json, Befund-Ort, ort_aus_fleck; Zweig finder-recall-ort-1208): Befund-Feld `ort` (xyz|kiste, nur finder_fleck/foto_triangulation mit Beweis, Schema in `befund_status.ort_fehler`), `tools/finder_recall.py messen` (Fleckmitte <= BUENDEL_M bzw. in Kiste, ungeprueft trifft nie, ort fehlt gezaehlt) → ✓ Werkzeug + Test; ort gesetzt BL8/BL9/BL11 (eindeutiger Fleck), 8 ohne ort mit Grund; Recall am Quelllauf 3/3 = zirkulaer, aussagekraeftig erst ab naechstem Lauf [kanten-messen/finder_recall.md]


## TOR78 Kranz ohne Wolke (aus kanten-messen.md verschoben, Budget 110)
- 08.12. · TOR78 KRANZ OHNE WOLKE (Rundturm-Kranz, Kranz-Unterkante, Ringkante, quelle_unterkante wolke; Zweig tor78-fotokanten-1208) → ✓ Code / ⚠ Kurzkette offen · `rund_aus_umriss.kranz_foto_sweep` (waagrechter Kreis (r, z), Gradient quer je Foto, Triangulation ueber Hoehenwinkel, Fotohaelften, Grat-Guard) VOR Silhouette L31; Wolke nur Gegenprobe. Schwabentor real (120 Fotos): Summenkarte = GRAT 11,55-12,25 (alle Fotos ~gleicher Hoehenwinkel, tan ~1,1) - keine triangulierte Kante -> Kranz 11,50..12,00 aus Silhouette L31 (ANNAHME) + Fotoauftrag (steile + flache Blicke); vorher Wolke 11,70..11,95. Bauweise: Teilmass aus Wolke (gestalt_quelle.teilquellen) = huelle; 30 Steinoberflaechen mit Hoehe aus Scan-Relief ausgewiesen (hoehe_quelle). Tests test_rund_kranz B/G/G2/G3, test_bauweise_bilanz I/J


## TOR78 Kranz: Ergaenzung Gruppenschnitt (aus kranz-gruppenschnitt-1208)



## Aus kanten-messen.md verschoben (Budget 110)
- 09.12. abends · TOR132 STUFE 2 nach Lauf kurz_20261209_151426 (Nord-Region y 19,9 z 36,8 10,2 -> 51,0 m): Klasse = Wand ohne eindeutige Rueckwandkante bekam den MEDIAN ANDERER WAENDE (1,17/37,95; Nordfotos stuetzen diese Linie nicht, Kantenanteil 0,10 gegen 0,32 auf der eigenen Geraden) und Riegel/Raehm wurden nach Rasterspitzen-Zaehlung n_kam gewaehlt. Fix: `bauteile.umgang_sichtgerade` (eigene Kanten der Wand liegen auf einer Sichtgeraden z = a + m w, m < 0 -> ANNAHME Mindesttiefe W_MIN auf dieser Geraden + Fotoauftrag erhoehte Blicke; Median nur noch ohne eigene Gerade), `traufband_kanten.stuetze_eintragen` (Rueckprojektion jeder Kante in alle Karten; `waagrecht` = nur Blicke |Neigung| <= T_STREU_MIN) und Riegel-Veto, wenn >= min_kam waagrechte Blicke eine Vorderkante NICHT sehen (Sued-Raehm 37,16: 16 waagrechte Kameras Median 0,7 Sigma, Schwelle 36,26: 12,8). Test `tools/test_traufband_phasen.py` H/H2 mit echten Lauf-Eingaben (`tools/testdaten/tor132_lauf151426_traufband.json`, `tor132_sued_karten.json`). Nord jetzt 0,55/37,58, Ost/Sued unveraendert. Offen: Kettenlauf zur Bestaetigung; Nord-Tiefe bleibt ANNAHME bis erhoehte Fotos.
- 09.12. nachts · TOR132 STUFE 3 nach Lauf kurz_20261209_163803 (Nord-Ecke x-7,8 y20,3 z37,1 weiter 49 m, Stufe 2 half nicht): Varianten-Neubau aus der Laufkopie + bestenliste_tor (Skript /tmp/.../t132/varianten.sh, Belege /media/oem/rcdaten/tmp/t132/var*.log) - Nordparameter wirkungslos (Tiefe 0,56/0,96/1,14, Decke 38,01: 49/91/131 m), Sued-Decke wirkungslos, Sued-TIEFE 0,96 statt 1,14 loescht die Region, Rueckwand je Wandabschnitt aber ueberall 1,11-1,16 (u_bereich-Messung). Klasse = ECKFELD: `bauteile.umgang` schnitt jede Wand von u -0,05 bis L+0,05, die tiefe Wand also quer durch die Ecke in die Nachbarwand (Nord, Tiefe nur ANNAHME) - erfundene Oeffnung. Fix: `umgang(..., tiefe_gemessen=)` Eckfeld nur offen, wenn beide Waende ihre Rueckwand selbst messen, sonst Mauer (ANNAHME, Beleg-Zeile). Neubau: gesamt 794,7 -> 717,7 m, Nord-Ecke 49 -> < 10, Sued [-6,9 10,3 37,4] 57,6 -> < 10; NEU Suedost-Ecke x3,6 y10,3 z36,1 23,2 m (Fotos zeigen dort Oeffnung, -y misst nicht selbst -> Fotoauftrag -y erhoeht). Test `test_traufband_phasen.py` I. Verworfen: Eckfeld nur Schnittmenge der z-Bereiche (118 m), Eckfeld min-Tiefe (53 m), Keil-Rueckwand (Fotos zeigen keinen Keil).
- 10.12. · TOR132 FORTSETZUNG ECKBELEG + REGISTER (Zweig worktree-agent-a2a542f5289cebbe6): Kurzkette kurz_20261210_004631 zeigte offene Umgang-Ecken rot (Ecke 0 58 m, Ecke 3 49 m), weil niemand `eck_beleg` erzeugte. Neue Stufe `bauplan_umgang_eckbeleg` (`tools/umgang_eckbeleg.py`, nach traufband_kanten): Eckpfeiler-Prisma je Ecke im Vorlauf-STL, Erfindungs-Tor art `auto`, Ergebnis in eigener Datei `audit/umgang_eckbeleg.json` (gilt nur bei Ecken-Lage <= 5 cm, `bauteile.eck_beleg_lesen`). Auf dem 004631-STL mit vollem Finder-Lineal eck_beleg [3,0,0,0], ABER Kontrolle Tordurchfahrt f01 (Foto offen, Strassenbahn) stimmte mit vollem Lineal 8:3 fuer ZU = Schatten-Fehler (zuviel_kante im dunklen Raum). Erfindungs-Tor jetzt nur mit POSITIVEN Finder-Arten (`aenderung_foto_tor.POSITIV_ARTEN`, `erfindung_tor.LINEAL`): f01 belegt 5 (71 %), f00 weiter 4:3 falsch (Restfehler); eck_beleg 004631 dann [0,0,0,0] (Umgang-Ecken im Schatten ohne positive Fotokante) -> Ecken bleiben offen, Fotoauftrag Umgang-Ecken (Streiflicht/Nahfoto). Register jetzt mit Raum in `ortsteine` (Vorsprung-ANNAHME, art voll) und `oeffnungen_aus_json` (Tiefe/Querschnitt-ANNAHME, art leer); Raeume duenner als Finder-TOL_M 0,2 m = "nicht pruefbar (unter Aufloesung)" (Ortstein-Vorsprung 3,5 cm). Nebenbefund Prueffall: Nord-Klotz [3.6,19.2,9.2] kommt aus `bauteile.kneifkanten_schliessen` (Runde 6, 4r ~ 0,66 m, ohne Obergrenze), Sued [-8.1,19.8,8.7] aus verworfener Hoehenkorrektur (bauplan_hoehen mehrdeutig) - beide nicht aus den Integrationszweigen.
- 09.12. spaet · TOR132 NACHBESSERUNG UMGANG-ECKEN (Nutzer 23:18 Viewer kurz_20261209_213122: Ecken geschlossen, begehbarer Gang; Zweig worktree-agent-a2a542f5289cebbe6) → ✗ Stufe 3 widerrufen / ✓ Tor · Stufe-3-"Eckfeld bleibt Mauer" war selbst ERFINDUNG (alle 4 Ecken, weil -y/+y nicht selbst messen). Finder-Widerspruch je Eckausschnitt offen/zu fast gleich (179/184, 258/252, 185/185, 92/88 m, 30-48 Fotos) = Lineal im dunklen Laufgang BLIND; Bestenliste 852 → 714 m war kein Beleg. Fix: `bauteile.umgang(eck_beleg=)` + `eckfeld_geschlossen` (ohne >= 3 Fotos Beleg offen; MIT Beleg nur Eckpfeiler in der Frontschicht 0,3 m, Gang dahinter begehbar - von aussen ungesehen; Meldezeile je Ecke). Foto-Rueckprojektion je Ecke (5-10 Fotos, 2560 px): Ecke 3 (+y/-x) zeigt Eckquader bis unter die Traufe = Frontschicht zu; Tor nachher (offen): Ecke 1 4 Fotos, Ecke 3 3 Fotos fuer "zu" (Finder-Signal nur 0,5 m je Foto). Offene Stufe: Kettenstufe, die eck_beleg je Ecke misst (`umgang_eckpfeiler` + Erfindungs-Tor art voll) - bis dahin Ecken vorn offen, ANNAHME-REGISTER `gestalt_quelle.annahme` → audit/annahme_register.json, neues Tor `tools/erfindung_tor.py` (Modell gegen Gegenvariante ohne/mit ANNAHME-Prisma, Beleg = >= 3 Fotos und 2/3 dafuer, sonst ROT) in der Kurzkette. Echt 213122: 4 Eckmauern ROT (max. 2 Fotos dafuer), Laufgang -y belegt (4). ⚠ Grenzen: Teile unter der Finder-Aufloesung (Schwelle 0,29 m) bleiben "unentschieden" = ROT; 108 ANNAHME-Saetze in 72 Belegen haben noch keinen Ort (nur gezaehlt, nicht pruefbar) - Bausteine muessen `GQ.annahme(kaesten=)` aufrufen. MM69. Tests `test_erfindung_tor.py`, `test_traufband_phasen.py` I-NEU.
- 07.12. nachts · TOR131 PAAR-GEGENPROBE HOEHENANGLEICH (`hoehen_angleich.partner_gegenprobe`, Zweig worktree-agent-acc50174384513acf): Sued(-x) Laufgang-Bruestung z 36,27 wurde seit Kurzkette 1207 12:55 per Kantenpaar (36,545/37,395) um +0,27 gehoben, nur Streifen t 14..20 → Zelt, Oeffnungsunterkanten im Foto schraeg (Bestenlisten-Tor z 36,6 rot gegen main1206d+Vorlauf); an der Modellhoehe stand die staerkere Kante (57 vs 41,5), Partner 37,12 fand selbst kein Paar und blieb. Fix: Korrektur mit Partner nur, wenn der Partner dieselbe Verschiebung misst (EINIG_M), sonst behalten + Anker → ✓ Test `tools/test_hoehen_paar_gegenprobe.py` (alt rot 4, neu gruen); Kurzkette kurz_20261207_224528 + Bestenlisten-Tor: Region 255 → 110 m und nur noch gegen main1206d (nicht mehr gegen Vorlauf), Traufe x3.7y21.7z36.9 verschwunden, ROT gesamt 20 → 20, -x z 10.2 13,8 → 23,1 m (Ecken-Mittelung der weggefallenen +y-Korrektur, ~1,5 cm), Rest TOR132 (Decke 37,6 vs 38,0, Ruecksprung). Nebenwirkung: +y-Traufkasten (-0,11/+0,27 gegenlaeufig) faellt auch weg. Verdacht TOR127/linien_bauteile widerlegt. Offen: Sued-Ruecksprung Laufgang 0,96 → 0,66 seit 18:19 (`umgang_ruecksprung_aus_kanten` waehlt die Rueckwandkante nach n_kam 34 vs 28; Kanten w -0,66/-0,86/-0,96/-1,14 alle "Rueckwand"); Belege /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261207_224528/tor131_beleg
- 09.12. · TOR132 RASTERPHASE DER TRAUFBAND-KANTEN (`traufband_kanten.phasen_vereinen` + PHASEN=3, `bauteile.umgang_ruecksprung_aus_kanten` tiefste eindeutige Kante, `umgang_riegel_aus_kanten` nur phasenfeste Kanten; Zweig worktree-agent-abd56c54ac8fad16d): Ursache-Klasse = Spitzensuche/Triangulation auf EINEM z-Raster; 1,2 cm anderer Wandkopf (37,633 statt 37,621) kippte Sued-Rueckwand 37,39/-0,66 zwischen eindeutig und mehrdeutig (-1,08) und verlor 37,80/-1,12, Wahl nach n_kam → Ruecksprung 0,96 → 0,66. Fix: Konsens auf 3 Rasterphasen, Kante nur in Minderheit = phasen_instabil, Tiefenspanne ueber Phasen > 0,3 = mehrdeutig, Medoid statt Phase 0 → ✓ Test `tools/test_traufband_phasen.py` (echte Phasen-Eingaben `tools/testdaten/tor132_traufband_phasen.json`). Nachmessung Lauf kurz_20261209_121041 (beide Wandkoepfe): Sued 0,66/37,39 → 1,11/37,78 bzw. 1,14/37,82 (phasenfest), Ost 1,18-1,20/38,05-38,07 unveraendert. ⚠ Rest: Sued-Raehm 37,16 (Oeffnungs-Oberkante) bleibt wandkopfabhaengig (Wandkopf 37,633: 2 von 3 Phasen → Raehm 0,46; 37,621: keiner); Foto od_07 (Blick waagrecht) zeigt Oeffnung bis ~37,6, kein Raehm bei 37,16 · +y (Nord) verliert die eigene Kante (37,55/-0,51 < W_MIN 0,55) → Median der Waende (ANNAHME, widerspricht "jede Seite eigen messen"); -y nur bei Wandkopf 37,621 eigene Kante. Belege /media/oem/rcdaten/tmp/tor132_beleg (tor132_alt_neu.jpg, v5_621/633.json)
