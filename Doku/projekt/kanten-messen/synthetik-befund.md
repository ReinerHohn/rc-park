# Synthetik-Befund Kantenmessung (Stand 03.12.2026, Schwachstellen-Stand unten)

Ziel (Nutzer, /goal): Methode an synthetischen Objekten mit bekannten Kanten prüfen, Lücken prüfen, Schwachstellen mit Zahlen belegen.
Stand (02.12. abends): 2D-Faelle A-FK und 3D-Simulator (`tests/synth_szene.py`: ebene Flaechen mit Schattierung, mehrere Standpunkte, Brown-Verzeichnung im Foto) mit 5 Faellen M1/V1/L1/G1/B1. Gefundene Messfehler behoben (siehe Spalte Konsequenz), Grenzen mit Zahlen benannt. Kein Beweis, dass die Methode an echten Fotos funktioniert.

Messgerät: `tools/kante_signiert.py` (`messen`, `urteil`). Kamera: f = 1500 px, Z = 10 m. Tests: `tests/test_kante_richtung.py`, `tests/synth_form_befund.py` (beide im Schnelltest), `tests/synth_3d_befund.py` (3D-Faelle, ~2 min).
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
| FK2 | Formklasse Gegenprobe | Kuppel RICHTIG, Fremdkante (Ring) 0,2-0,4 m dahinter, Teil des Randes ohne Eigenkontrast (gleiche Farbe wie der Ring), 5 Fotos vom SELBEN Standpunkt | falscher Formalarm in 9 von 36 Faellen schon mit enger Suche, 14 von 36 mit Grob-Fein | damals SCHWACHSTELLE; behoben durch 'naechste Modellkante' (M1: 0 Falschalarme an der richtigen Kuppel, 1 und 5 Standpunkte) |
| K1 | Kalibrierung | Selbsttest 8 synthetische Fotos | f 1500,05 / 1499,96 px, k1 0,0996, RMS 0,05 px | Kalibrierprogramm rechnet richtig |
| K2 | Kalibrierwerkzeug | vorhandenes `tools/kamera_profil.py` (ChArUco 11x8, 20 mm) an 24 synthetischen Tafelfotos, f 1500, k1 -0,08, k2 0,02 | f 1499,8 (0,01 %), Hauptpunkt 0,2 px, k1 -0,0795; Verzeichnung am Rand (nach Abzug der Bildmitte) max 0,49 px, wenn die Tafel in die Ecken reicht; Tafel nur mittig (Ecken leer): 1,26 px in den Ecken (~1 cm Scheinfehler) | Werkzeug rechnet richtig; NEU Eckenpruefung (Feld ecken_ok + WARNUNG); Test `tests/synth_kamera_profil.py` |
| M1 | 3D Parallaxe | Kuppel/Kegel als Relief, Fremdkante (groessere Kuppel) 3 m dahinter, linke Kuppelhaelfte ohne Eigenkontrast; 1 bzw. 5 Standpunkte (X -3..3 m), h 1,0/0,3 m | richtige Kuppel: kein Zahlenurteil (alle Richtungen < 2 mm), Zone 'kante fehlt' (= Hinweis: linke Haelfte ohne Fotokante); Kegel: 'zu klein' -0,21/-0,086 m bzw. 'form falsch' in allen 4 Faellen | richtig; 'kante fehlt' ist bei kontrastlosem Rand nicht von einem Phantom zu unterscheiden (Hinweis, keine Zahl) |
| V1 | 3D Verzeichnung | Teil am Bildrand, k1 -0,10, 5 Standpunkte | entzerrt richtig: passt (0,8 mm); nicht entzerrt: 'zu gross' 9,4 cm (falsch); k1 um 0,01 falsch: 'zu gross' 1,3 cm (falsch); um 0,03: 2,8 cm (falsch); Kegel in allen Varianten erkannt | GRENZE: k1 muss am Bildrand auf etwa 0,005 stimmen (Stueckurteil ist empfindlicher als der Richtungsmedian) - Handyprofil `tools/kamera_profil.py` noch nie gerechnet |
| L1 | 3D Laibungstiefe | Fenster 1,2 x 1,6 m, Laibung wahr 0,35 m, Modell 0,25/0,35/0,45 m, 5 Standpunkte bis 22 Grad | Glas: keine Kante (0/5 Fotos, kein Urteil); Laibung/Wand: 'passt' fuer alle drei Tiefen; vorher falsches 'zu klein' -1,4 cm an der RICHTIGEN Laibung (Scheinkanten steiler Flaechen) | Scheinkanten BEHOBEN (Bezug = fortgesetzte eigene Flaeche); LUECKE: Laibungstiefe ist mit Silhouettenkanten nicht messbar (Knickkante Laibung/Glas ohne Tiefensprung) -> Tiefen-Sweep (`fassade_fein`) oder Knickkanten-Messung noetig |
| G1 | 3D Gewaende | Rahmen 0,15 m breit, wahr 0,10 m vor der Wand, Modell 0,05/0,10/0,15 m, Standpunkte bis 22 bzw. 45 Grad | vorher: fast alles 'kein Urteil' (Streifenpruefung verwarf die eigene Innenkante) bzw. bis 10 cm Fehler am RICHTIGEN Rahmen (staerkere Innenkante im Suchfenster); jetzt: richtig 'passt' (< 1 mm), 0,05 'zu klein' -2,0 cm, 0,15 'passt' (verfehlt) | BEHOBEN: Streifenpruefung modellbewusst (`modell_sprung`), Suche nur bis zur halben Distanz zur naechsten Modellkante (`modell_grenzen`); GRENZE: Tiefe zeigt sich nur in Schraegsicht als Versatz Tiefe x sin(Winkel), der Median ueber alle Fotos verduennt ihn |
| B1 | 3D Fensterbogen | Foto Rundbogen r 0,6 m; Modell Rundbogen / gerader Sturz in Kaempferhoehe / in Scheitelhoehe, 5 Standpunkte | vorher alle drei 'passt' (Sturz geht im Median der 7 m Wandkante unter); jetzt: Rundbogen 'passt', Sturz Kaempfer 'zu gross' 0,36 m, Sturz Scheitel 'kante fehlt' | BEHOBEN: Urteil je Kantenstueck (`stuecke_je_richtung`, schlechtestes Stueck je Richtung, mit weiter Suche) + Hinweis 'kante fehlt' |
| N1 | Verbraucher | `rueckprojektion._ohne_null` (Nullniveau je Foto) | zog den Nullversatz nur vom Gesamtmedian ab, nicht von den Werten je Richtung, die seit 5484d0550 maszgeblich sind | BEHOBEN (je_richtung ebenfalls verschoben) |
| W1 | 3D Wirkprobe-Eichung | je Foto Modell mit Parameter p und p + delta rendern, Kantenversatz beider messen, Empfindlichkeit je Foto/Richtung, kleinste Quadrate (`kante_signiert.wirkprobe_schaetzung`, generisch fuer jeden Bauparameter) | Gewaende-Ausladung (wahr 0,10): ein Schritt 0,05->0,077, 0,10->0,092, 0,15->0,115; Schleife 0,04->0,082->0,095 und 0,16->0,104 (Abweichung <= 5 mm = 0,06 mm H0); Laibungstiefe: 'unmessbar' (keine Empfindlichkeit) | Tiefen mit Silhouettenkante sind per Eichung messbar und konvergieren; Laibungstiefe bleibt ohne Knickkanten-/Tiefenmessung unmessbar (ehrlich gemeldet) |
| W2 | 3D Laibungstiefe per Knickkante + Wirkprobe | `messen(..., knick=True)`: Kontaktkante zu einem anderen Teil ohne Tiefensprung (Glas->Laibung), Normale aus der sichtbaren Flaeche; Wirkprobe am Teil Glas, 5 Standpunkte bis 22 Grad | richtiges Modell 0,35: Korrektur 1,7 mm; Schleife 0,20->0,334->0,347->0,349->0,351->0,352 und 0,50->0,393->0,357->0,351 (wahr 0,35) | Laibungstiefe MESSBAR und konvergent (<= 2 mm); Knickkanten sind Option (Standard aus, Kette unveraendert) |
| T1 | 3D tiefe Turmszene (03.12.) | Turm 40 m von unten, Baender 12/20/28/36 m (Abstand 20-40 m), 5 Standpunkte, Brennweite im SfM ausgeglichen (`tests/synth_3d_befund.py T1`) | (a) Messung = Bildebene: wahr +-0,30 m -> gemessen 0,25/0,19/0,15/0,13 = 0,30 x cos(Blickwinkel 37-67 Grad), d. h. oben am Turm wird ein Fehler um bis 60 % unterschaetzt (0,10 m oben = 0,04 < Druckmass 0,07 -> 'passt'); (b) f je Foto 1,2 % + Lage 0,1 Grad am richtigen Modell harmlos (max 0,011 m), f FEST +3 % (systematisch) -> Scheinbefund 'zu gross' 0,07/0,10 m unten und oben; (c) schwacher Kontrast 160/150: nur 'kein Urteil'/'kante fehlt', keine Phantome | (a) BEHOBEN als Schalter RCPARK_VERKUERZUNG (d_m_3d/d_m_grob_3d, Faktor aus der Modellflaeche, < 0,3 kein Wert): gemessen/wahr 0,88-1,07, Treffer 27,8 -> 33,3 %; Standard aus bis echte Gegenprobe; OFFEN: (b) gemeinsame Kamera darf f nicht systematisch verschieben (Tor gegen Massstab/GPS)

Fortsetzung als Schleife mit der Realitaet: [schleife-synthetik-realitaet](schleife-synthetik-realitaet.md).

## Lücken und Grenzen (Stand 02.12. abends)
- **Tiefen:** Ausladung (Gewaende) per Wirkprobe-Eichung messbar und konvergent (W1); der einfache Zonenmedian bleibt dafuer blind. Laibungstiefe mit Knickkanten + Wirkprobe messbar (W2). Die Wirkprobe ist in der Kette noch NICHT eingebaut (braucht je Probe einen Render, vgl. KET52 R4).
- **Phantom oder kontrastlos:** 'kante fehlt' sagt nur 'Modellkante ohne Fotokante'. Kontrastloser Rand (M1) und Phantombauteil sehen gleich aus -> Hinweis, keine Zahl, Auge/Foto pruefen.
- **Kalibrierung:** k1-Fehler 0,01 am Bildrand ergibt schon 1,3 cm Scheinfehler (V1). `tools/kamera_profil.py` ist synthetisch geprueft (K2), aber fuer das Handy noch nie gerechnet (Tafel: `kamera_profil.py vorlage tafel.png`, am Bildschirm/ausgedruckt, ~24 Fotos, Tafel auch in allen 4 Bildecken). Ob die SfM-Verzeichnung der Kette genau genug ist, ist ungemessen.
- **Formmass bei halb fehlender Kante instabil:** c springt zwischen Rauschzustaenden desselben Standpunkts von -1,9 auf 16,5 px (M1, 60 % ohne Kante); die Mehrheit ueber Standpunkte faengt es ab.
- **Formklassen:** Kegel gegen Kuppel synthetisch erkannt (FK1, M1, V1), an echten Fotos NICHT (Tuermchen, c-Streuung -12..+20 px je Foto). Schirm, Kugel und Gesims-Profil nicht getestet.
- **Wirkung an der echten Kette ungemessen:** Alle Aenderungen vom 02.12. (Richtungsurteil, Streifen, Grob-Fein, naechste Modellkante, steile Flaechen, Stueckurteil) aendern die Zahlen der Kette; ein Kettenlauf mit Vergleich gegen den Bestand steht aus. Der Pruefsatz (`tools/test_befund_pruefsatz.py`, Tuermchen-Kegel statt Haube 1129a war 'nicht trennscharf') ist noch nicht neu gerechnet.
- **Gegenprobe an echten Fotos (02.12. abends):** Pruefsatz Runde 3 (30.11., 236 Zonen, 49 Fotos, 4 Modelle) neu gemessen mit dem Werkzeugstand `b9b778e4a` und NUR dem heutigen `tools/kante_signiert.py` (Ordner `/media/oem/rcdaten/tmp/synth_echt_0212/`, Skript `lauf_r3k.sh`, Vergleich `vergleich.py --neu`). Alt: 10/11 erkannt, 1 Falschmeldung, Tuermchen-Kegel verfehlt (mit RCPARK_FORM_BEFUND=1: 3 Falschmeldungen). Lehre: mit dem HEUTIGEN dreiervergleich ist der Vergleich nicht gleich (97 statt 225 Einzelteil-Zonen, 33 statt 49 Fotos, 6 Befund-Zonen fehlen) - nur Code-Stand des Laufs + eine Datei tauschen. 2 Modelle parallel lokal = 7,1 + 3,5 GB RSS (Swap) -> nacheinander.
  - **Zwischenergebnis V3 (Nullkontrolle):** mit Stueckurteil als Befund 7 Falschmeldungen statt 1 (Laterne/Spitze links -0,11..-0,13 m, Traufkasten unten +0,13, Ortsteine oben -0,13, Uhr +0,14 - ALLE aus dem Stueckurteil, Richtungsurteil ueberall 'passt'). Ursache: schlechtestes von vielen kurzen Stuecken (20-30 Punkte ~ 0,4 m) an echter Steinstruktur. -> Stueckurteil nur noch Hinweis (`stueck_hinweis`, Befund mit `RCPARK_STUECK_BEFUND=1`), wie Form am 30.11. Danach 2 Falschmeldungen: uhr_f00 'fehlt' (schon alt) und ortsteine_f03 'fehlt' (Trefferquote identisch; Gute-Foto-Rang nach Schaerfe kippt, fast verdecktes Foto ov_0035 mit 2,6 % Kante rutscht in die obere Haelfte - Grenzfall der Fotowahl, kein Messfehler). Synthetik B1 danach: fehlender Bogen 'kante fehlt' (Hinweis) statt 'zu gross 0,36 m'.
  - **Zwischenergebnis 1129a (Trefferquote):** Tuermchen-Kegel bleibt VERFEHLT (alle Varianten: Standard, FORM_BEFUND, STUECK_BEFUND). Ursache gemessen: Formwert c je Foto am Tuermchen streut an echten Fotos von -12 bis +20 px (V3 und 1129a gleich), der Unterschied Kegel/Kuppel ist wenige px; Grob-Fein greift kaum (weiter Anteil 1-7 %, Abweichung liegt schon im engen Fenster). Gleiche Schwaeche wie Synthetik M1 (halbe Kante fehlt: c -1,9..16,5 px), an echter Steinkante in jedem Foto. Die Synthetik-Verbesserung FK1 uebertraegt sich NICHT. Uebrige 1129a-Befunde wie alt erkannt (Traufe, Uhr, Umriss 0/1/2).
- **Textur am echten Gebaeude:** Synthetische Wand ist glatt bis auf Rauschen; C7 (schwacher Kontrast + Textur, Zahlen ohne Warnung) bleibt offen.

## Schwachstellen-Stand 03.12. (Synthetik gegen Realitaet, Einpflanz-Test)
Details und Zahlen: [schleife-synthetik-realitaet](schleife-synthetik-realitaet.md).
- **S1 Suchfenster gegen echte Kantenlage (HAUPTSCHWAECHE):** Echt haben an V3 im Median 54 % der Aussenkanten keine Fotokante im Fenster ±0,15 m. Die Kante fehlt wirklich (wenig Kontrast, Teil und Wand aus EINEM Material); "weit gefunden" liegt meist unter 15 %.
  - Folge: Eingepflanzte 10-cm-Fehler an Laterne, rundem Dach, Gesims und Vorbau werden echt 0/4 erkannt, in allen Varianten.
  - Die Synthetik mit Teilfarben sagte 33 % voraus. Erst die Welt EIN MATERIAL kommt nahe an die Realitaet (1/12).
  - Konsequenz: Kleine Fehler (≈ 10 cm) erkennt die Methode echt nur an kontrastreichen Raendern; grobe Fehler schon (Pruefsatz 10/11).
- **S2 Streifenfilter verwirft ganze Richtungen:** An echten nahen Fotos (200-240 px/m) liegt `streifen_anteil` bei 0,6-0,98. Ausgerechnet die besten Fotos fallen dadurch aus dem Richtungsurteil.
  - Synthetisch erkennt punktweise Auswertung (`d_m_frei`) 11/12 statt 4/12, in der Welt EIN MATERIAL 5/8 statt 1/12.
  - Echte Gegenprobe laeuft (rcpark-felder2). Erst danach wird umgestellt.
- **S3 Messung ist nur so gut wie Modellumriss + Pose:** Laterne ov_0035 zeigt den Umriss mehr als 0,15 m neben der Kuppel; gemessen werden nur Innenkanten, die mitwandern. Siehe C2/B4: Pose 0,5 Grad ergibt 9 cm Fehler.
- **S4 Pruefmittel-Fehler gefunden und behoben:**
  - Einpflanzung kam nicht im gemessenen Teil an, weil die Teile neu ausgeschnitten wurden (`schleife_einpflanzen --teile_ref`).
  - Kanten-Sweep war nicht reproduzierbar (randperm ohne Seed, TOR50).
  - CPU-Waechter meldete 0 W, weil energy_uj nur fuer root lesbar ist.
- **S5 Kamera:** Gemeinsame Kamera je Format und Zoomstufe ist in der Kette (Rueckprojektion 1,198 -> 1,188 px). Synthetisch wirkt ein Brennweitenfehler kaum auf die Kanten. Tiefe Turmszene T1 (03.12.): zufaelliger f-Fehler harmlos, systematischer +3 % gibt Scheinbefunde bis 0,10 m; Hauptbefund Verkuerzung cos(Blickwinkel).

## Schwellen (Annahmen, vom Nutzer im Interview bestaetigt)
- Genauigkeit: 0,2 mm im Modell (etwa 1,7 cm echt).
- Unsicher: kein Urteil statt Zahl.
- Linse: Brennweite aus EXIF, Verzeichnung durch Gitternetz-Kalibrierung.

## Reproduzieren
- Band, Verzeichnung, Pose, Rauschen, Schatten, Textur: `tools/`-unabhaengig im Scratchpad der Sitzung (`stufe_b.py`, `stufe_c.py`, `stufe_c2.py`, `stufe_d.py`, `fenster_test.py`, `zone_urteil.py`), Messfunktion aus `tools/kante_signiert.py`.
- Regression: `tests/test_kante_richtung.py` (Band, Kreis, Giebel, Farbfuge, unsicherer Kontrast, Zonenurteil, Fenster-Laibung).
- 3D: `python tests/synth_3d_befund.py [M1 V1 L1 G1 B1]` (Simulator `tests/synth_szene.py`).
- Kalibrierung: vorhandenes Werkzeug `tools/kamera_profil.py vorlage|rechnen` (ChArUco).
