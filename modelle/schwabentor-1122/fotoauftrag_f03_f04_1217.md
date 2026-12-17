# Fotoauftrag Schwabentor-1122: Westfenster f03 und Treppentuer f04 (17.12.2026, Planschritt P0-A)

Bild: `fotoauftrag_f03_f04_1217.jpg` (Draufsicht, Luftbild DOP20, Norden oben, nummerierte Standpunkte mit Blickpfeil).
Eingabe: `fotoauftrag_f03_f04_1217_ziele.json`, erzeugt mit `tools/foto_auftrag_ziele.py` (Stand Modell: p0a_f04/stl_alt.stl).
Warum jetzt: TOR102/TOR123/TOR186/TOR187 sind Dauer-Rot, ein Belegbild entscheidet nicht (Fotos fehlen); der Nutzer entscheidet erst danach (Plan P0-A).
Regel: Gestalt nur aus Fotokanten; ungesehene Wand nie spiegeln. Darum Fotos, kein Modellbau.

## Gemeinsam fuer alle Fotos
- Handy Hauptkamera 1x, KEIN Zoom (digitaler Zoom taugt nicht, `modelle/ANLEITUNG_FOTOS_NUBIA.md`), Hochformat, GPS und Uhrzeit an (Kamerauhr stimmt, EXIF-Zeit wird fuer den Sonnenstand gebraucht).
- Mindestens 20 Grad zwischen Blickrichtungen der Standpunkte (Triangulation); Standpunkte stehen in der Skizze 25 bis 50 Grad auseinander.
- Nicht erlaubt: Zoom, Panorama-Modus, Bildfilter, HDR-Nachbearbeitung, Foto aus dem fahrenden Auto.
- Verkehr: Platz Oberlinden, Fussgaenger, Cafe-Moebel, Strassenbahnhaltestelle in der Naehe. Nur Gehweg und Platz, nie auf die Gleise.
- Gleich nach dem Auftrag Fotos pruefen: `tools/foto_auftrag_skizze.py --pruefen` bzw. Skill `foto-vor-ort` (naechster Standpunkt aus EXIF-GPS).

## (a) Westfenster f03: Kasten z 34 und Schlitz z 18 (gleiche Standpunkte 1-3)

Lage (Objektrahmen, +x Nord, +y West): Wand f03 ist die Westwand (Normale -0,04 / 1,0), Punkt = o + u*d mit o (-1,546; 21,217), d (-0,999; -0,041).
Kasten u 0,73-1,17, z 33,8-35,2, etwa x -2,5, y 21,2. Schlitz u 0,87-0,98, z 17,8-18,8, etwa x -2,48, y 21,2. ANNAHME: Lage aus `fassade_fein/fassaden.json`, nicht am Modell nachgemessen.

Warum (welche Messung fehlt):
- Kasten: `linien_alt.log` meldet "Umriss-Messung Kasten u 0.73..1.17 z 33.89-34.90: kein Wert, nur 1 Standpunkt mit bekanntem Licht (< 3)". Der dunkle Koerper und sein Schatten wechseln mit dem Licht; ohne drei Standpunkte mit bekannter Sonne ist Vorsprung oder Oeffnung nicht zu entscheiden. Bestand z 33,82-34,80, neu z 34,14-35,24, Ueberlappung 0,37 gegen Schwelle 0,39.
- Schlitz: drei Modellstaende (Bestand z 17,83-18,58; Kurzkette z 18,38-18,58; neu z 17,85-18,77) streuen in z um 0,55 m. Gebraucht: Unter- und Oberkante aus >= 3 getrennten Blicken, Streuung als Zahl.
- Vorhanden laut Werkzeug: 4 Posen sehen den Bereich frei, davon 0 zugelassen und nicht streifend. Luecke = 0 von mindestens 3 Standpunkten.

Standpunkte (Draufsicht in der Skizze, GPS Breite, Laenge, Blick, Abstand zur Wand):
- 1: 47.992772, 7.853962, Blick 25 Grad (NO), 15 m. Kasten 65 Grad Neigung, Schlitz 48 Grad.
- 2: 47.992806, 7.853891, Blick 50 Grad (NO), 15 m. Kasten 65 Grad, Schlitz 47 Grad.
- 3: 47.992915, 7.853840, Blick 98 Grad (O), 15 m. Kasten 65 Grad, Schlitz 47 Grad.
- Je Standpunkt und Ziel 6 Bilder im Seitenschritt 4,0 m quer zum Blick (Ueberlappung 60 %), also bis 36 Fotos fuer beide Ziele; Mindestens: 3 Standpunkte x je 3 Bilder je Ziel.
- Aufloesung bei 1x: Kasten etwa 5,3 mm je Pixel an der Wand, im Schraegblick bis etwa 12 mm (Kasten 0,44 m breit = rund 35 Pixel); Schlitz etwa 8 mm je Pixel (0,11 m = rund 14 Pixel). Naeher geht nicht (Platz, Gebaeude davor), 1x reicht fuer die Messung, Zoom verschlechtert.
- Sichtlinie: Der Bereich "Winkel -50 Grad" (Suedwestseite, schraeger Blick) hat KEINEN freien Standpunkt (15 bis 68 m "im Haus"); dort kann kein Foto verlangt werden.

Licht:
- Satz A bei bedecktem Himmel oder Wand im Schatten (keine harten Schatten): zeigt die Kontur des Koerpers.
- Satz B bei tiefer Sonne von Westen (Nachmittag, Dezember ab etwa 14 Uhr, nur bei Sonne): der Schatten faellt, der Koerper wirft ihn, eine Oeffnung nicht. Mit EXIF-Zeit kennt die Kette dann den Sonnenstand (`sonne.json`). Satz A und B von denselben Standpunkten.
- Nicht in Gegenlicht (Sonne im Bild) fotografieren.

Nicht verdeckt sein darf: freie Sicht auf die Westwand von z 17 bis 36 (Baeume, Schirme, Gerueste, Fahnen, Leitern, Fahrzeuge zwischen Handy und Wand); Cafe-Schirme und Passanten auf dem Platz vorher pruefen. Der Kasten und der Schlitz muessen mit Wandflaeche rundherum im Bild sein (keine Ausschnitte am Bildrand).

## (b) Treppentuer f04 am Treppenturm (Standpunkte 4-8)

Lage: Tuer an der Nordseite des Treppenturms, Wand f04 (Normale 1,0 / 0,03, o (2,968; 22,213)), u 0,15-1,06, z 0 bis 3,55. Modelloberflaeche dort x 2,65 bis 2,9, y 22,4 bis 23,3 (Strahlprobe im STL). ANNAHME: Mitte etwa (3,0; 22,8), Turm rund (Wand f04 ist die Tangentialebene).

Warum: Im Foto 113536 sind gebogener Sturz und seitliche Vorspruenge des roten Werksteins zu sehen, im Modell ist der Sturz gerade (TOR75/TOR121/TOR187, Bestand-Tor 0,73 auf 0,55, Formfehler im Stand geerbt). Fuer die Gestalt aus Fotokanten fehlen frontale und beidseitig schraege Blicke mit der Rundung im Profil: gebraucht werden mindestens 3 Standpunkte mit >= 20 Grad Fussversatz (links, Mitte, rechts) ohne Verdeckung, damit Sturzbogen und Gewaendevorsprung triangulierbar sind.
Vorhanden laut Werkzeug: 0 Posen sehen diese Stelle als frei und zugelassen (Zahl nicht belastbar, siehe Grenzen). Der Plan nennt ohnehin: bisher nur Fotos von 1-2 Seiten.

Standpunkte (Fussweg: Fan um die Normale, 5 m Abstand):
- 4: 47.992959, 7.853940, Blick 111 Grad (O)
- 5: 47.992979, 7.853956, Blick 138 Grad (SO)
- 6: 47.992991, 7.853986, Blick 164 Grad (S), frontal
- 7: 47.992992, 7.854021, Blick 191 Grad (S)
- 8: 47.992981, 7.854051, Blick 218 Grad (SW)
- Je Standpunkt 6 Bilder im Seitenschritt 1,3 m, Handy etwa waagrecht (3 Grad), Hochformat; Mindestens 3 Standpunkte (4, 6, 8) x 3 Bilder, dazu je ein Nahbild des Sturzes aus 2 m (Blick leicht nach oben).
- Aufloesung 1x: etwa 1,8 mm je Pixel; Sturz und Gewaende sind bildfuellend.

Licht: Die Tuer liegt an der Nordseite, bekommt keine direkte Sonne. Bedeckter Himmel oder Schatten ist ideal, Gegenlicht kommt nicht vor. Kein Blitz.

Nicht verdeckt sein darf: die Tuer ohne Plakatstaender, Fahrraeder, Schilder und Passanten (auf dem Bestandsfoto steht vor der Tuer ein Aufsteller und Fahrraeder daneben: kurz zur Seite stellen, danach zurueck); die ganze Tuerumrahmung vom Boden bis etwa 0,5 m ueber dem Sturz im Bild.

## Grenzen des Werkzeugs (benannt, nicht geraten)
- Die Lage von f03 und f04 stammt aus `fassade_fein/fassaden.json` und der STL-Strahlprobe; ein Fehler von etwa 1 m in Lage ist moeglich. Pruefung beim ersten Foto: Standpunkt aus EXIF-GPS gegen die Skizze.
- Bei der Tuer meldet das Werkzeug "frei sehen 0 Posen" (auch mit verschobenem Pruefkasten): entweder verdeckt die Rundung des eigenen Modells jede Sicht oder die Lage ist verrutscht. Die Zahl vorhandener Fotos der Tuer ist daher nicht belegt. Standpunkte 4-8 sind trotzdem rein aus Normale und Abstand abgeleitet.
- Das Werkzeug kennt keine Strassen, Zaeune, Baeume und Passanten; GPS-Punkte sind Orte, an denen ein freier Blick nach Modell, DOM1 und LoD2 moeglich ist. Auf dem Platz Hindernisse am Ort pruefen.
- Fuer den schraegen Blick von Suedwest (Winkel -50 Grad) fand das Werkzeug keinen freien Standpunkt; kein Auftrag dafuer.
- Handy-Neigung 65 Grad fuer den Kasten ist steil (Wand nur etwa 25 Grad zur Blickrichtung geneigt); der Abstand 15 m ist die Vorgabe dieser Eingabe (ANNAHME, ein flacherer Winkel hiesse weiter weg, dort sind nach Werkzeug Haeuser im Weg).
