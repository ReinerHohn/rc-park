# Synthetik-Befund Kantenmessung (Stand 02.12.2026)

Ziel (Nutzer, /goal): Methode an synthetischen Objekten mit bekannten Kanten prüfen, Lücken prüfen, Schwachstellen mit Zahlen belegen.
Stand: Schwachstellen belegt, Lücken benannt. Kein Beweis, dass die Methode an echten Fotos funktioniert.

Messgerät: `tools/kante_signiert.py` (`messen`). Kamera: f = 1500 px, Z = 10 m, Wand/Band, Testskripte in `tests/test_kante_richtung.py`.
Alle Werte sind Versatz in Metern, Wahrheit = bekannte Verschiebung bzw. 0.

## Befunde

| # | Stufe | Bedingung | Ergebnis | Konsequenz |
|---|---|---|---|---|
| A1 | Band | obere Kante -0,10 .. +0,10 m | Gesamtmedian ~0,001 m (blind) | Gesamtmedian mittelt gegenlaeufige Kanten weg |
| A2 | Band | obere Kante je Richtung | -0,099 .. +0,101 m (richtig) | Richtungsmedian behebt A1 (`je_richtung`, bcd1accc1) |
| A3 | Band | gemalter Streifen ohne Geometrie | vorher -0,099 m (falsch) | Streifenpruefung: kein Urteil (streifen_anteil 0,997), b7d14ed57 |
| A4 | Band | Suchfenster +-0,15 m | Kante bei -0,20 m nicht gefunden (n = 0) | Grenze des Fensters, nicht behoben |
| B1 | Verzeichnung | k1 = 0,10, perfekt kalibriert | 0,001 m | kalibriert: unproblematisch |
| B2 | Verzeichnung | k1 1 % falsch | -0,006 m am Rand | 1 % Kalibrierfehler = etwa 6 mm |
| B3 | Verzeichnung | unkalibriert | bis -0,073 m am Rand | Kalibrierung ist Pflicht |
| B4 | Pose | Modell 5 cm verschoben | 5 cm Messfehler, eins zu eins | Pose muss besser als 1 cm sein |
| C1 | Pose | Rotation 0,1 Grad | -0,020 m (Erwartung -0,018) | Messung folgt der Pose |
| C2 | Pose | Rotation 0,5 Grad | -0,093 m (Erwartung -0,091) | 0,5 Grad = 9 cm bei 10 m |
| C3 | Rauschen | Rauschen, Unschaerfe, JPEG | 0,001 m | unkritisch bei hohem Kontrast |
| C4 | Schatten | Schattenkante 0,15 m unter Band | 0,000 m | keine Taeuschung |
| C5 | Kontrast | Band 15 Grauwerte, Textur 12 | Fehler unter 6 mm | Grenze liegt bei etwa 15 Grauwerten |
| C6 | Kontrast | Band 8 Grauwerte ohne Textur | keine Kante gefunden | sichtbar, kein Urteil |
| C7 | Kontrast | Band 8 Grauwerte mit Textur | Zahlen bis 1,9 cm daneben, ohne Warnung | gefaehrlichster Befund, offen |
| D1 | Kreis | Radius +-5/+10 cm | -0,050 / +0,050 / +0,101 m (richtig) | Gesamtmedian funktioniert nur bei gleichsinniger Verschiebung |
| D2 | Giebel | Spitze +10 cm | Gesamtmedian 0,0075 m, Schenkel 0,033 m (Erwartung 0,033) | Richtungsmedian noetig |
| F1 | Fenster | Laibung links -0,05 / +0,05 / +0,10 m | je Richtung rechts: -0,046 / +0,054 / +0,101 m (richtig); Gesamtmedian blind | je Richtung behebt es auch am Loch |
| U1 | Zone | 5 Fotos, Band -0,10 / 0 / +0,10 m | Zonenurteil zu gross / passt / zu klein (richtig); Gesamtmedian 'passt' | Urteil in urteil() auf Richtungsurteil umgestellt |
| U2 | Zone | 5 Fotos, Farbfuge ohne Geometrie | kein Urteil (vorher 'zu klein' -0,099 m) | Streifenpruefung wirkt auch im Zonenurteil |
| FK1 | Formklasse | Kuppel (richtig) gegen Kegel (falsch), Dachhoehe 1,0/0,5/0,3/0,15 m, 5 Fotos | vorher: Kegel 'form passt' bei 1,0 und 0,5 m (c -0,22/0,47), weil die Fotokante bis 0,29 m ausserhalb des Suchfensters 0,15 m liegt (24 % der Aussenkante ohne Kante); nach Grob-Fein: Kegel 'form falsch' bei allen 4 Hoehen (c 13,3/7,9/4,4/2,2 px), Kuppel 'form passt' (c -0,03..0,02) | BEHOBEN (`grob_fein`, nur fuer den Formfit). Hinweis: die erste Fassung vom Vormittag (Commit 0d9eeec1c) hatte falsch geordnete Umrisspunkte (Pruefbild: Kuppel halb leer, Kegel Zickzack) - ihre Zahlen waren ungueltig |
| FK2 | Formklasse Gegenprobe | Kuppel RICHTIG, Fremdkante (Ring) 0,2-0,4 m dahinter, Teil des Randes ohne Eigenkontrast (gleiche Farbe wie der Ring), 5 Fotos vom SELBEN Standpunkt | falscher Formalarm in 9 von 36 Faellen schon mit enger Suche, 14 von 36 mit Grob-Fein | SCHWACHSTELLE nur bei Einzelstandpunkt: das Bild ist dort auch fuer das Auge mehrdeutig; Abwehr = Parallaxe ueber mehrere Standpunkte (Test M1) |
| K1 | Kalibrierung | Selbsttest 8 synthetische Fotos | f 1500,05 / 1499,96 px, k1 0,0996, RMS 0,05 px | Kalibrierprogramm rechnet richtig |

## Lücken (nicht getestet)
- **Formklassen:** Kegel gegen Kuppel getestet (FK1, FK2). Schirm, Kugel und Gesims-Profil nicht getestet.
- **Fenster und Gewaende:** Laibungslage (links) getestet (F1). Laibungstiefe, Gewaende-Profil und Fensterbogen nicht getestet.
- **Umstellung der Verbraucher:** urteil() (alle Werkzeuge, die urteil() aus kante_signiert nutzen) urteilt jetzt je Richtung. Direkte Lesereien von `d_m` in anderen Werkzeugen sind nicht einzeln geprueft.
- **Handykalibrierung mit echten Fotos:** Gitter noch nicht gedruckt/gemessen; Kalibrierprogramm steht bereit.
- **Textur am echten Gebaeude:** Synthetische Wand ist glatt bis auf den getesteten Rauschanteil.
- **Mehrere Sichtwinkel und Doppelkanten:** Streifenpruefung ist konservativ (echtes Gesims-Profil = kein Urteil).

## Schwellen (Annahmen, vom Nutzer im Interview bestaetigt)
- Genauigkeit: 0,2 mm im Modell (etwa 1,7 cm echt).
- Unsicher: kein Urteil statt Zahl.
- Linse: Brennweite aus EXIF, Verzeichnung durch Gitternetz-Kalibrierung.

## Reproduzieren
- Band, Verzeichnung, Pose, Rauschen, Schatten, Textur: `tools/`-unabhaengig im Scratchpad der Sitzung (`stufe_b.py`, `stufe_c.py`, `stufe_c2.py`, `stufe_d.py`, `fenster_test.py`, `zone_urteil.py`), Messfunktion aus `tools/kante_signiert.py`.
- Regression: `tests/test_kante_richtung.py` (Band, Kreis, Giebel, Farbfuge, unsicherer Kontrast, Zonenurteil, Fenster-Laibung).
- Kalibrierung: `kalibrieren.py` + `synth_schach.py` (Selbsttest).
