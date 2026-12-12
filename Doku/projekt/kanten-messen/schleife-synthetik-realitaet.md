# Schleife Synthetik <-> Realitaet (Kantenmessung)

Nutzer 02.12.2026: "Synthetiktests an der Realitaet testen. Dann kannst du in der Realitaet merken, was in der Synthetik noch fehlt, so
zurueckspielen und so eine richtige Verbesserungsloop bauen."

## Ziel (Interview Nutzer 02.12.2026)
- **Vorhersagekraft:** die Synthetik sagt fuer jede Methodenaenderung richtig voraus, ob sie echt besser oder schlechter wird -
  Rangkorrelation (Spearman) der Punktzahlen synthetisch/echt >= 0,8 ueber >= 5 Varianten (`tests/schleife_vorhersage.py`).
- Realitaet an **Schwabentor, Martinstor, Kaufhaus**. Ohne Nutzerbefunde: **Einpflanz-Test** (`tests/schleife_einpflanzen.py`): echtes Modell
  bekommt in einzelnen Zonen bekannte Kantenverschiebungen (z. B. +-0,10 m), Messung an echten Fotos; Wahrheit bekannt, unveraenderte Zonen = Gegenprobe.
  Synthetisch dasselbe an einer Mehrteil-Fassade (>= 5 Zonen je Foto) in der geeichten Welt. Punktzahl = Trefferquote - Falschquote.
- Kamera-Kalibrierung (gemeinsame Kamera je Format/Zoomstufe) in die Kette, wenn nicht schlechter. Autonom bis Ziel; nach 2 Runden ohne Fortschritt Bild + Frage.

## Ziel neu (Interview Nutzer 03.12.2026 abends) - ersetzt die Messgroesse oben
- Stand vorher: beste SRCC +0,46 (nur Falschmeldungen), Punkte-SRCC -0,83..+0,35; echt finden fast alle Varianten 10/11 -> Rang kaum messbar.
  Realismus: aussen_ohne_kante Kontrastwelt ~28 % der Realitaet, EIN MATERIAL ~55-60 %, Streifen ~100 %; Treffer 30 cm Kontrastwelt 94 % vs. echt 0 %.
- **Richtung:** zuerst Schwachstellen reparieren (Verkuerzung von unten T1, fremde Verdeckungswolke lot2, Kameralage), je Fix synthetisch + echter Pruefsatz.
- **Messgroesse:** Synthetik sagt die ECHTE TREFFERQUOTE eingepflanzter Fehler voraus; Abweichung in Prozentpunkten, Ziel <= ~10 Punkte.
- **Verdeckungswolke:** nur objekteigene Wolke (Lage-Pruefung), sonst aus mit Hinweis. **Budget:** RunPod bis 10 USD fuer die Etappe.

## Ablauf je Runde
1. **Synthetik:** Faelle mit bekannter Wahrheit (`tests/synth_3d_befund.py`, `tests/synth_form_befund.py`, `tests/test_kante_richtung.py`).
2. **Realitaet:** derselbe Code am Pruefsatz (11 Nutzerbefunde + V3 als Nullkontrolle, `tools/test_befund_pruefsatz.py`).
   Fairer Vergleich = Code-Stand des Pruefsatz-Laufs + NUR das geaenderte Modul tauschen (Runde 3: Commit `b9b778e4a`,
   Lauf `/media/oem/rcdaten/tmp/synth_echt_0212/lauf_r3k.sh`, Auswertung `vergleich.py --neu`). Urteilsaenderungen brauchen keine Neumessung.
3. **Realismus-Eichung:** `tests/synth_realismus.py` misst dieselben Stoerkennzahlen an V3 (echt) und an RICHTIGEN synthetischen Modellen
   (richtung_px, stueck_px, form_c_px, in px). Synthetik deutlich sauberer (p90 < 0,5 x echt) = **Synthetik-Luecke**.
4. **Zurueckspielen:** fehlendes Phaenomen in den Simulator (`tests/synth_szene.py`), bis die Kennzahl passt und der echte Fehler in der
   Synthetik von selbst auftritt.
5. **Methode verbessern:** erst dann; gilt nur, wenn Synthetik (geeichte Welt) UND Realitaet (Pruefsatz) gruen sind.

## Runden
- **Runde 1 (02.12.):** Realitaet: Stueckurteil 5 Fehlalarme an V3, Synthetik glatt gruen. Luecke stueck_px (3,7 gegen 13,1 px) und form_c_px
  (0,2 gegen 9,1 px). Phaenomen **Mauerwerk** (Quader, Fugen, Steinton, Korn; `synth_szene.mauerwerk`, `mit_textur`) -> stueck_px 20,1, form_c_px 8,8;
  Fehlalarm 'zu gross' an der richtigen Kuppel tritt synthetisch auf (mit Stueckurteil als Befund). Methode: Stueckurteil nur Hinweis.
  Erklaert auch, warum der Tuermchen-Kegel an echten Fotos verfehlt wird (Formwert-Streuung durch Steinstruktur).
- **Runde 2 (02.12.):** Luecke richtung_px (1,1 gegen 7,1 px), Mauerwerk aendert sie nicht. Phaenomen **Kamera-Lagefehler**
  (`Kamera.gestoert`, Std je Achse; Modell mit ungestoerter Kamera) -> bei 0,25 Grad alle drei Kennzahlen wie echt:
  richtung 2,95/6,11 (echt 2,04/7,10), stueck 3,87/12,87 (4,45/13,13), form 9,21 p90 (9,13). = **geeichte Welt** "Mauerwerk+Lage 0,25".
- **Runde 3 (02.12.):** Methodenidee aus der geeichten Welt: Nullniveau je Foto UND Kantenrichtung (`rueckprojektion.nullniveau_richtung`, Lagefehler verschiebt links +s / rechts -s, der skalare Median sieht das nicht). Realitaet (Pruefsatz): 3 statt 2 Falschmeldungen, Trefferquote gleich -> NICHT uebernommen (Schalter `RCPARK_NULL_RICHTUNG=1`, Standard aus). Ursache gemessen (neue Kennzahl richtung_rest_px = Streuung nach Abzug des Medians je Foto+Richtung): echt 2,04 -> 1,17 px (nur ~die Haelfte kamera-artig), Synthetik Lage 0,25 4,5 -> 0,27 px (fast rein kamera-artig) = Welt aus Runde 2 'richtig aus falschem Grund'.
- **Runde 4 (02.12.):** Phaenomen **Bautoleranz** je Teil (`synth_szene.bautoleranz`: Verschiebung + Groesse je Teil, Std sigma) + kleinerer Lagefehler. Welt **Mauerwerk + Lage 0,1 Grad + Toleranz 0,02 m** trifft alle 4 Kennzahlen (p50/p90): richtung 3,61/7,95 (echt 2,04/7,10), stueck 4,00/12,38 (4,45/13,13), form 2,25/9,00 (1,45/9,13), rest 2,34/5,67 (1,17/5,74) = **geeichte Welt** (Stand). Meldungen gegen die WAHRHEIT gezaehlt (wahre Abweichung der Toleranz bekannt, Befund wie rueckprojektion erst ab Druckmass 7 cm): Standardmessung 0 FALSCH in allen Welten (nur 'richtig' oder Grenzfall wahr 5,8 cm / gemessen 9,1 cm); Stueckurteil als Befund 1 FALSCH (Mauerwerk) -> Entscheidung Hinweis bestaetigt. Beobachtung: Wand-Groesse wird um 0,4-3,4 cm UEBERschaetzt (4 Faelle) - naechste Runde.
- **Runde 5 (02.12.) Kamera:** Realitaet: Schwabentor `sparse_dicht` hatte fuer 374 eigene Fotos (EIN Handy) 325 Einzelkameras. Gemeinsame Kamera je
  Format + Zoomstufe (Hochformat 1x, Zoom 2,68x/2,86x/2,93x, Video) + Buendelausgleich: Rueckprojektion eigene Fotos 1,205 -> 1,194 px (alle 1,018 -> 0,975)
  mit 5 statt ~325 Kameras; Handy f 2790 px, k1 0,021; Zoom k1 0,19 = 0,021 x Zoom^2 (Ausschnitt desselben Sensors). Zoom ist im EXIF NICHT erkennbar
  (immer 5,25 mm) -> Bildinhalt: Hochfrequenzanteil Zoom 0,001-0,005 gegen 1x >= 0,027 (Nutzerhinweis Hoch-/Querformat/Zoom). Erstversuch ohne
  Zoomtrennung 1,2 -> 5,3 px. `--kamera-gruppen` in sfm_netz gab es seit 03.11., nie eingeschaltet (Martinstor ohne EXIF). Synthetik (`synth_realismus.py
  --kamera`, Brennweitenfehler je Foto 1,2 % / gemeinsam 0,3 % / 1 %, SfM-artig durch Kamerarueckung ausgeglichen): Kennzahlen fast unveraendert, 0 FALSCH
  -> Vorhersage 'wenig Gewinn fuer Kanten' (ANNAHME: Szenen nur ~1 m tief, Turm 30 m - tiefe Szene fehlt der Synthetik). Echte Kantenmessung mit den
  neuen Kameras: offen.
- **Neue Synthetik-Luecke (02.12.):** Streifenverdacht (Fugenfilter `streifen_verdacht`) haelt echt an V3 42 % der Kantenrichtungen zurueck (p50 0,23),
  synthetisch mit Mauerwerk an der Mehrteil-Fassade 70-99 % (Fugenreihen liegen an den Bauteilkanten) -> Kennzahl in die Realismus-Eichung.
- **Pruefsatz voll neu gemessen (03.12., alle 4 Modelle, Code Runde 3 + kante_signiert main):** Recall 10/11 in ALLEN Varianten (Tuermchen-Kegel
  verfehlt). Falschmeldungen an V3 (233 Null-Zonen): Standard 2, Formbefund 2, Null je Richtung 3, ohne Nullniveau 3, Stueckurteil 7, Stueck + Null je
  Richtung 8. = echte Rangfolge der Varianten fuer die Vorhersagekraft.
- **Erster Vorhersage-Lauf Synthetik (03.12., `schleife_vorhersage.py`, Mehrteil-Fassade, 6 Einpflanz-Faelle):** Treffer nur 2/12 (echt 10/11) ->
  Synthetik zu streng; Rangfolge falsch (Formbefund synthetisch 6 Falsche, echt gleich Standard; Stueckurteil synthetisch 0, echt +5). Ursache:
  Streifenverdacht synthetisch 70-99 % statt 42 % (s. o.) -> Fugen-Eichung laeuft.
- **Runde 6 (03.12.) Fugen-Eichung:** neue Kennzahl `streifen_anteil` (synth_realismus). Mauerwerk Fuge 35 -> 20 Grauwerte: Mehrteil-Fassade 39 % > 0,3
  (echt 42 %), p50 0,23 (0,23). Realismus-Welten (`--fuge`): **Fuge 20 + Lage 0,1 + Tol 0,02** = Streifen 0,28/0,86 (echt 0,23/0,82), Stueck 4,9/13,9
  (4,5/13,1), Richtung 4,0/9,1 (2,0/7,1), Form 3,7/8,7 (1,5/9,1), Rest 3,5/5,3 (1,2/5,7); Stueckurteil als Befund jetzt 1 FALSCH (echt +5) = gleiche
  Richtung wie echt. Offen: p50 Richtung/Form/Rest synthetisch zu hoch (Toleranz 0,02 zu gross?).
- **Offen:** p50 der geeichten Welt etwas zu hoch (richtung 3,6 gegen 2,0) -> Lage/Toleranz feiner eichen; Ueberschaetzung der Wand-Groesse; Formklasse (Kegel/Kuppel) in der geeichten Welt mit Mehrheit ueber mehr Fotos pruefen; Kennzahlen nur aus Schwabentor/V3.

## Recherche 02.12. (wie andere es machen; Quellen gelesen bzw. Abstract/Suchauszug)
- **Vorhersagekraft statt nur Aehnlichkeit:** SRCC (Rangkorrelation Erfolg Sim gegen Erfolg Real ueber Methodenvarianten), Habitat 0,18 -> 0,844 nach
  Simulator-Eichung (https://arxiv.org/abs/1912.06321). Fuer uns: je Variante Falschmeldungen synthetisch UND echt notieren, Rang korrelieren.
- **Eichung = ABC mit Kennzahlen;** besser ganze Verteilungen vergleichen (Energie-/Wasserstein-/MMD-Abstand) statt nur p50/p90
  (https://ar5iv.labs.arxiv.org/html/2103.02407). Simulation-Based Calibration fuer Urteilsschwellen (https://arxiv.org/abs/1804.06788).
- **Echte Textur auf bekannte Geometrie (BlendedMVS, CC BY 4.0):** Render (Hochpass) + echtes Foto (Tiefpass) -> V3 mit SfM-Kameras rendern,
  echte Lichtstimmung einblenden (https://ar5iv.labs.arxiv.org/html/1911.10127). ETH3D nur NC, Tanks and Temples Lizenz widerspruechlich -> nur Test.
- **Domain Randomization:** zusaetzlich Welt mit doppelter Stoerbreite; Urteil gilt nur, wenn in beiden stabil (https://arxiv.org/abs/1703.06907).
- **Kanten in Textur (RAPiD-Bestand, Lepetit/Fua Survey 4.1):** mehrere Kandidaten je Punkt, Gewicht ~ 1/Zahl der Maxima (Fugen = viele Maxima),
  Polaritaet aus dem Render, Kantenstueck als Primitiv mit robustem Rest (Tukey/IRLS) + Mindeststuetzung; Stufe-gegen-Linie-Profil trennt
  Bauteilkante von Fuge (ANNAHME). Regionenstatistik innen/aussen (Tjaden 2018) -> kontrastloser Rand = 'unentscheidbar' statt Phantom.
  Formklasse als Modellwahl ueber alle Fotos (Kegel- und Kuppel-Fit, robuster Rest + Komplexitaetsstrafe, GRIC-artig) statt Kruemmung je Stueck.
- **Handy-Kalibrierung:** je GERAET kalibrieren (Streuung > 50 px f, Zambra ISPRS 2025); Fokus nah != unendlich (Ricolfe-Viala 2024) ->
  Tafel nur als Pruefung/Prior, Brennweite per Selbstkalibrierung; COLMAP-FAQ: mit genug Bildern ist Selbstkalibrierung besser als Muster,
  eine Kamera je Geraet/Objektiv/Aufloesung, OpenCV-Hauptpunkt +0,5 px; Handy-JPEGs meist schon entzerrt (ANNAHME aus iOS/Android-Doku);
  OIS veraendert K je Bild (DIME-Net); IMU-Schwerkraft ~0,26 Grad (arxiv 2410.12763) - groeber als unser Lagefehler 0,1 Grad.
- **Naechste Runden daraus:** (1) SRCC ueber Runde 1-4 + Energie-Abstand; (2) Kantenmessung nach RAPiD (Kandidaten, Polaritaet, Stufe/Linie,
  Stueck mit Mindeststuetzung, 'unentscheidbar'); (3) BlendedMVS-Realismus (V3-Render + echte Lichtstimmung), OIS-Hauptpunktzittern, Lagestreuung aus BA-Kovarianz,
  Formklasse als Modellwahl.

## Grenzen
- ANNAHME: V3 ist nicht fehlerfrei; die echten Kennzahlen sind eine Obergrenze der Stoerung (echte V3-Abweichungen stecken mit drin).
- Eichung bisher nur an Schwabentor/V3 und 5 synthetischen Szenen; Kennzahlen nur p50/p90.

## Runde 7 (03.12. nachts): Fotozahl wie echt (12 Standpunkte im Bogen)
- Befund Lauf 2 (Fuge 20, 5 Standpunkte auf einer Linie): Treffer nur 2/11. Ursache: kein Richtungsurteil, weil je Richtung weniger als 3 gute Fotos ohne Streifenverdacht uebrig blieben. Echt hat jede Zone im Median 20 Fotos (gute 10).
- Umbau `tests/schleife_vorhersage.py`: `BOGEN` mit 12 Standpunkten (10 m: 0, ±12, ±25, ±38 Grad; 14 m: 5 weitere). Die alte Linie gibt es weiter mit `SCHLEIFE_STAND=linie`.
- Ergebnis: Treffer 4/12 statt 2/11. standard/null_je_richtung/form 0,306, stueck/ohne_null/stueck+null 0,333, druck_halb 0,308, druck_doppelt 0.
- Diagnose Fall 1: Band und Vorbau haben je Richtung bei 3 der 6 guten Fotos `streifen_anteil` 0,5-0,9. Das ist echte 3D-Doppelkante (Unterseite des Vorsprungs plus Fugen) im Fenster ±0,15 m um die um 10 cm verschobene Modellkante, also kein Synthetikfehler.
- Achtung Vergleich: Die echten 10/11 stammen aus dem Pruefsatz (bekannte Fehler in 4 Modellen), nicht aus dem Einpflanz-Test. Die echten Einpflanz-Zahlen kommen aus dem Nachtlauf.
- Rangvergleich mit dem Pruefsatz: Echt ist stueck_befund am schlechtesten (7 Falschmeldungen, stueck+null 8), synthetisch am besten (0 falsch). Die Rangfolge laeuft also gegenlaeufig.

## Runde 8 (03.12.): unmodellierte Kleinform in der Wahrheit
- Hypothese: Echte Stueck-Falschmeldungen (Laterne, Traufkasten, Ortsteine, Uhr) kommen von Kleinform, die das Modell nicht hat. Glatte Synthetik-Quader zeigen sie nicht.
- `tests/synth_szene.py unmodelliert()` legt je Teil n Kloetzchen (2-6 cm vor, 6-25 cm gross) halb ueber den Teilrand, nur in die Wahrheit. Schalter `SCHLEIFE_DETAIL=n`.

## Echter Einpflanz-Test Schwabentor, Lauf 1 (03.12. 02:07): Einpflanzung kam nicht an
- Ergebnis: Treffer 0/4 in ALLEN 8 Varianten, 0 Falschmeldungen an 6 Kontrollzonen. Damit ist keine Rangkorrelation moeglich: echt ist ueberall 0.
- Gemessene Verschiebung ein minus ref je Zone, Median ueber die Fotos: Laterne +0,015, rundes Dach -0,007, Gesims 0, Vorbau 0 m. Eingepflanzt waren ±0,10 m.
- Ursache: dreiervergleich schneidet die Zonen-Teile aus dem eingepflanzten Gesamt-STL mit demselben Kasten neu aus (`konvergenz.teile_schreiben`). Nach aussen gerueckte Ecken fallen aus der Auswahl, die Gesims-Hoehe bleibt 16,27 mm. Am Laterne-Radius kamen nur 0,06 statt 0,10 m an.
- Die Messung war also richtig: Sie sah keine Verschiebung, weil keine im Teil ankam.
- Fix: `tests/schleife_einpflanzen.py --teile_ref/--teile_aus` pflanzt wie die Synthetik am ausgeschnittenen Teil ein. Das Gesamt-STL fuer die Verdeckung ist das Original ohne die Zonenflaechen, plus die zerteilten Stuecke ausserhalb, plus die eingepflanzten Teile.
- Ausdehnung nachher: Gesims Hoehe 1,415 -> 1,615 m, Laterne 2,948 -> 3,148 m, rundes Dach 3,738 -> 3,561 m, Vorbau 2,036 -> 1,836 m.
- Lauf 2: `v3_ein2`, Job rcpark-echein2.
- Nebenbefund (Diagnose Lauf 1): An echten Fotos toetet der Streifenfilter (`streifen_anteil` > 0,3) gerade die NAHEN, scharfen Fotos (px_je_m 200-240: Anteil 0,6-0,98, Fugen aufgeloest). Richtungsurteile kommen fast nur aus fernen Fotos (12-90 px/m).
- Kandidat fuer eine Variante: Streifenschwelle je Aufloesung bzw. Fugenabstand.

## Echter Einpflanz-Test, Lauf 2 (03.12. 04:03, Einpflanzung am Teil): wieder 0/4
- Die Teile waren richtig eingepflanzt: Laterne-Durchmesser 2,95 -> 3,15 m, die Messung lief auf `teile/v3_ein2`.
- Trotzdem gemessene Verschiebung ein minus ref nur Laterne +0,009, rundes Dach +0,017 (falsches Vorzeichen), Gesims 0, Vorbau +0,009 m. Treffer 0/4, Falsch 0/11 in allen 10 Varianten.
- Die Streifen-Varianten sind hier nicht wertbar, weil der r3-Code noch keine Felder d_m_frei/d_m_roh hatte. Nachmessung laeuft: Job rcpark-felder, dv_r3f.
- Ursache, am Bild gesehen (Laterne, ov_0035): Der Modellumriss liegt deutlich mehr als 0,15 m neben der echten Kuppel. Die Aussenkanten liegen im Himmel und finden keine Fotokante; gemessen werden nur innere Texturkanten, die mit dem Modell mitwandern. Eine Verschiebung um 0,10 m bleibt so unsichtbar. Das Urteil fuer die Zone lautet "kante fehlt".
- Realismusluecke: `aussen_ohne_kante` (Anteil Aussenrandpunkte ohne Fotokante im Fenster) liegt echt bei V3 bei p50 0,47 und p90 0,84; 46 % der Teil-Foto-Paare liegen ueber 0,5. Die Synthetik hat Modell und Wahrheit fast deckungsgleich. Die neue Kennzahl steht in `tests/synth_realismus.py`.
- Schwachstelle der Methode: Liegt die Abweichung von Modell und Foto (Pose oder Modellform) ueber dem Suchfenster R_M 0,15 m, misst die Groessenstufe nur Innenkanten und sieht Fehler dieser Groesse nicht. Die Synthetik sagte 33 % Treffer voraus, echt sind es 0 %.

## Runde 9 (03.12. frueh): Realismus aussen_ohne_kante
Kennzahl aussen_ohne_kante = Anteil der Aussenkanten ohne Fotokante (p50/p90). Echt bei V3: 0,54/0,91.
- Bisherige Welten (Teilfarben, Lage 0,1, Tol 0,02-0,03): 0,14/0,22.
- Mehr Form- bzw. Lagefehler (`--aussen`, Tol 0,05/0,10, Lage 0,3/0,4): nur 0,15-0,27. Dafuer steigt richtung_px auf p50 5-8 px (echt 2,0) und stueck_px auf 8-17 px (echt 4,5). Das ist also nicht die Ursache.
- Echt ist die Zahl je Foto stetig verteilt, nicht in zwei Gruppen. Auch eigene Fotos liegen bei 0,5-0,7, Online-Fotos sind also nicht die Ursache.
- Je Zone: Ortsteine 0,78, Fenster 0,67-0,71, Laterne 0,55, rundes Dach 0,18. Der Anteil "weit gefunden" (±0,45 m) liegt meist bei 0-0,15. Die Kante fehlt also wirklich (wenig Kontrast) und ist nicht nur verschoben.
- Welt EIN MATERIAL (`--material`, `synth_szene.einheitlich`: alle Teile auf einen Grauwert, je Teil ±6/±15): aussen_ohne_kante 0,26/0,67 bzw. 0,32/0,53. Die Luecke schliesst sich halb.
- Preis der Welt EIN MATERIAL: stueck_px p50 steigt auf 11-12 px (echt 4,5).
- Offen: Welt mit echter Kontrastverteilung der Teilraender, z. B. Kontrast aus V3-Fotos je Zone messen statt raten.
- Feldnachmessung: Lauf 1 lief in den alten Ordner (sed-Muster passte nicht). Die Messungen wurden uebersprungen, nichts ueberschrieben. Neu gestartet als rcpark-felder2.
- Vorhersage in der Welt EIN MATERIAL (±6, Detail 4, 12 Standpunkte; Schalter `SCHLEIFE_MATERIAL=6`):
  - Treffer standard 1/12 (0,083), stueck/ohne_null/druck_halb 2/12, form 1/12 mit 1 Falschmeldung, druck_doppelt 0.
  - Damit liegt die Synthetik nahe am echten Wert 0/4; vorher sagte sie 33 % voraus.
  - Streifen-Varianten: punktweise 5/8 (0,597), ohne Pruefung 5/8 (0,625); 4 Einpflanzungen waren nicht wertbar. Echte Gegenprobe laeuft in rcpark-felder2.
- Feldnachmessung V3 (dv_r3f, 05:30), Nullkontrolle an 15 Gruppen-Zonen; Befunde je Feld:
  - Standard (d_m): 2 Befunde, beide "fehlt" (ortsteine_f03, uhr_f00).
  - d_m_roh (ohne Streifenpruefung): dieselben 2 Befunde, keine neue Falschmeldung.
  - d_m_frei (punktweise): 5 Befunde. Neu "zu gross": ortsteine_f00 +0,090, traufkasten +0,074, uhr_f01 +0,075 m. Dieselben Zonen hatte schon das Stueckurteil gemeldet (Pruefsatz); ob V3 dort echt zu gross ist, bleibt offen (V3 ist keine Wahrheit).
- **Feldnachmessung eingepflanzt (06:35):** Treffer 0/4 in ALLEN 10 Varianten, auch ohne Streifenpruefung und mit punktweiser Auswertung. Die Synthetik hatte 5/8 vorhergesagt; diese Vorhersage ist widerlegt.
  - Mit d_m_frei/d_m_roh haben deutlich mehr Fotos einen Richtungswert, beim runden Dach 30-35 statt 3-10.
  - Die gemessene Verschiebung ein minus ref bleibt trotzdem bei 0-0,03 m statt ±0,10 m.
- Neue Hauptfrage: Warum folgen die gefundenen Kantenpunkte an echten Fotos dem Modell statt dem Foto? Hypothesen: `modell_grenzen` am dicht vermaschten V3, Gipfelwahl in der Steintextur, Masken-/Silhouettenkante. Ursachen-Agent laeuft (03.12. morgens).
- Die Rangkorrelation ist weiter nicht berechenbar, weil echt alle Varianten 0 haben. Vorher muss die Ursache des Mitwanderns behoben sein.

## Ursache "Messung wandert mit dem Modell" (03.12., Agent, Zweig worktree-agent-afa07c734ae0f1138)
Frage: Warum misst die Groessenstufe an echten Fotos ein minus ref ~0 statt ±0,10 m? Synthetisch sieht sie die 0,10 m.
- Nachgestellt an 13 Teil-Foto-Paaren (4 Zonen, 6 Fotos), gleicher Code r3f, Eingaben von `messen` je Paar mitgeschnitten. Die Werte sind bitgleich zu mess_v3_a.json, die Rechnung lief auf der CPU.
- Daten, Skripte und Bilder: `/media/oem/rcdaten/tmp/ursache_mitwandern_0312/` (erfassen.py, folgen.py, varianten.py, zerlegen.py, soll_innen.py, messen_eval.py, bilder/).
- Am einzelnen Punkt folgt die Messung dem FOTO. Wo ref und ein dieselbe Fotokante finden, wandert der Fund nicht mit (Folgeanteil 0,00). Diese Punkte zeigen +0,088 m bei Soll 0,084 m.
- Das Mitwandern entsteht erst in der Summe, aus vier Ursachen:
  1. Testerwartung: je_richtung mischt Innenkanten (40-60 % der Punkte) mit den Aussenkanten.
     - Rundes Dach, links: aussen -0,09 m, innen +0,07..+0,09 m (gegenlaeufig).
     - Laterne: innen nur +0,03..+0,07 m.
     - Das geschrumpfte Dach liegt unter dem Mauerradius. Von unten verdeckt die Mauerkrone dann den Dachrand, und der linke Umriss faellt weg (Bild `bilder/rund_rund0_dach__eigen__IMG_20261106_114009.jpg`: magenta ohne linken Bogen).
     - "±0,10 je Richtung" ist also nicht die Soll-Zahl. Das Soll muss aus der Geometrie der Randpunkte kommen.
  2. `modell_grenzen` kappt das Fenster bei dicht profiliertem V3 (Laterne, eigen 113205):
     - 82 % der Aussenpunkte sind gekappt, innen p50 6,5 px statt r 19,8 px. Der Fundanteil faellt von 0,69 auf 0,41.
     - An bewegten Kanten nehmen 53 % der ein-Funde eine ANDERE Fotokante als ref (Textur/Nachbarkante). Diese Punkte zeigen nur die halbe Verschiebung, weitere 11 % die Gegenrichtung.
     - Ohne Kappung: 43 % andere Kante, Verschiebung +0,080 m.
  3. Die Grundabweichung zwischen V3 und Foto liegt schon nahe am Fenster R_M (ref d bis -0,10 m, Bild `bilder/laterne__eigen__IMG_20261106_113205.jpg`: Glockenumriss und Pfosten 0,15-0,3 m daneben).
     - Die Einpflanzung schiebt die Kante aus ±0,15 m heraus, und der Fundanteil bricht ein (Laterne links 0,80 -> 0,29). Die Kennlinie saettigt.
  4. Was uebrig bleibt, ist eine andere Punktmenge mit einem anderen Median.
- Bilanz je Richtung, Aussenpunkte, bewegte Kanten (20 Faelle):

| Fassung | Treffer | Gegenrichtung | Ist/Soll |
|---|---|---|---|
| Standard | 4 | 4 | 0,08 |
| ohne Kappung | 7 | 1 | 0,44 |

- Klasse: Die Zuordnung zur naechsten Modellkante (halbe Kantenteilung) zusammen mit dem festen Fenster R_M begrenzt den messbaren Versatz. Bei dichten Modellen mit Grundabweichung nahe R_M saettigt die Kennlinie, und der Median ueber die verbleibenden Funde liegt nahe der Modellkante.
- Versucht: KANTENMUSTER statt Kappung (eigene Kante + 2 naechste Modellkanten je Seite gemeinsam verschoben, nur an gekappten Punkten). Ergebnis: verworfen, Patch `kantenmuster_versuch.patch`.
  - Echte Paare (Pipeline-Zahl d_m_roh, Soll aus allen Randpunkten, 22 Richtungen):

| Kantenmuster | Treffer | Gegenrichtung | Ist/Soll |
|---|---|---|---|
| aus | 5 | 1 | 0,14 |
| an | 7 | 2 | 0,42 |

  - Synthetik `tests/synth_3d_befund.py`:
    - G1 Gewaende richtig: passt -> kein Urteil.
    - B1 Sturz Scheitelhoehe (falsch): kante fehlt -> passt.
    - Wirkprobe Gewaende 0,10: geschaetzt 0,092 -> 0,136.
  - Ursache G1: Im Schraegblick verliert das Muster 20 % der Punkte (n 1420 -> 1130). Der Streifenanteil steigt dadurch ueber 0,3, und d_m faellt weg. d_m_roh bleibt richtig (0,0008).
- Test: `tests/test_kante_richtung.py` profil_szene (Leiste 0,06 m innen). Modell richtig und zu klein = harte Pruefung. Modell 0,10 zu gross = BEKANNTE SCHWAECHE (n 0, kein Urteil, keine falsche Zahl). Die Ausgabe meldet "SCHWAECHE BEHOBEN", sobald sie geloest ist.

## Runde 10 (03.12. vormittags): Suchfenster R_M und Pruefsatz als Realitaet
- Synthetik (Welt EIN MATERIAL + Detail, `SYNTH_R_M`): Standard-Treffer bei R_M 0,08 / 0,15 / 0,25 / 0,40 = 0 / 1 / 0 / 0 von 12. Ein groesseres
  Fenster hilft der Synthetik NICHT; Streifen-Varianten bleiben bei 0,25 und 0,40 bei 4/12 bzw. 5/10 (0,08: 1/12). Kleines Fenster 0,08 hebt
  `stueck_befund` auf 4/12, kostet bei `druckmass_halb` 5 Falschmeldungen. Daten `/media/oem/rcdaten/tmp/schleife_ein_0212/vorhersage_rm*.txt`.
- Pruefsatz als Realitaet (`/media/oem/rcdaten/tmp/schleife_ein_0212/pruefsatz_varianten.py`, Punkte = Erkennungsquote - Falschquote, alte Runde
  ohne Streifenfelder): alle 10 Varianten 10/11 erkannt, 1-3 Falschmeldungen auf 233 V3-Zonen -> Rangkorrelation zur Synthetik 0,19.
  Ursache: der Pruefsatz enthaelt GROBE Nutzerbefunde (jede Variante findet sie), die Synthetik pflanzt 10 cm ein -> misst etwas anderes.
- Folge: `tests/schleife_vorhersage.py` grob-Modus `SCHLEIFE_D=<m>` (Einpflanzgroesse; Richtung wie Pruefsatz: fehlt/loch = klein, erfunden = gross;
  Guard Schrumpfen nie unter 1/4). Laeufe D 0,20 und 0,30 + Pruefsatz mit Streifenfeldern (Pod-Messung `dv_r3f_pod`) stehen aus.
## Einpflanz-Test fair + Kappung als Messvariante (03.12., Agent, Zweig agent-einpflanz-fair)
- Neu in `tools/kante_signiert.py`:
  - `je_richtung` hat je Richtung Zusatzfelder nur aus Aussenrandpunkten: `n_aussen`, `d_m_aussen_roh` (ohne Streifenregel), `d_m_aussen` (Streifenregel wie d_m). d_m und alle Verbraucher bleiben gleich.
  - Schalter `RCPARK_KAPPUNG` = an (Standard, halbe Distanz zur naechsten Modellkante), weich (0,75, `KAPPUNG_WEICH`), aus (Fenster 3 r ohne Kappung, auch fuer grob_fein).
  - Test `tests/test_kante_richtung.py` aussen_szene: Band mit Kasten davor; d_m mischt die Kasten-Innenkante (bei -0,10 d_m ~0), d_m_aussen trifft +-0,10.
- Neu in `tests/schleife_einpflanzen.py`: Umriss-Besitzer-Probe `umriss_anteil` (ohne Kameras; Parallelprojektion 8 Richtungen x Blickhoehe 0/25/50/70 Grad, Aussenrand-Zellen wie rand_punkte). Behaelt das Teil in der schlechtesten Blickhoehe < 0,5 seines Aussenrands, wird die Zone uebersprungen. Test `tests/test_einpflanz_umriss.py` (Schnelltest).
  - Schwabentor v3_ein2: rund_rund0_dach -0,10 = 0,28 (70 Grad; 50 Grad 0,57) -> uebersprungen. Laterne 1,02, Gesims 0,91, Vorbau 0,83 -> bleiben.
  - `tests/schleife_vorhersage.py` wertet echt Zonen mit Umriss-Anteil < 0,5 weder als Treffer noch als Kontrolle (`/media/oem/rcdaten/tmp/einpflanz_fair_0312/v3_ein2_fair.stl.json`).
- Neu in `tests/schleife_vorhersage.py`: Urteilsvarianten `aussen`/`aussen_roh` (RICHTUNG_FELD), Messvariante `SCHLEIFE_KAPPUNG=an,weich,aus` (Namen `kappung_<k>|<urteil>`), echt Feld `kappung` in der ein.json.
- Synthetik Welt EIN MATERIAL (SCHLEIFE_MATERIAL=6 SCHLEIFE_DETAIL=4, 2 Seeds x 3 Faelle, Treffer/wertbar, Falsch je 0-1/36; Laufzeit 2,3 h neben synthrm):
  - Kappung an: standard 1/12, aussen 2/12, aussen_roh 4/8, ohne_streifenpruefung 5/8 (Standard bitgleich zum Lauf vorhersage_synth_6_material).
  - Kappung weich: standard 1/12, aussen 2/12, aussen_roh 4/8, ohne_streifenpruefung 5/8 (1 Falsch).
  - Kappung aus: standard 2/12, aussen 2/12, aussen_roh 3/8, ohne_streifenpruefung 2/5, streifen_punktweise 4/6.
  - Synthetische Vorhersage: Kappung aus hilft dem Standardurteil wenig (+1 Treffer) und schadet dem Aussen-Soll ohne Streifenregel (4 -> 3/8). Echt war ohne Kappung 4 -> 7/20 (Aussenpunkte) - stimmt die Realitaet so, sagt die Synthetik die Richtung NICHT voraus.
  - Aussen-Soll mit Streifenregel (`aussen`) bleibt bei 2/12: die Streifenregel verwirft auf den wenigen Aussenpunkten ganze Richtungen.
- Synthetik 3D (`tests/synth_3d_befund.py`):
  - Kappung an = Basis bitgleich. Weich praktisch gleich (nur Formwerte c und eine Konvergenzfolge minimal anders).
  - Kappung aus ist schlechter: G1 0,05 Form-Fehlalarm (c -4,5, 'form falsch'), B1 Sturz Scheitelhoehe 'kante fehlt' -> 'passt' (falsches Modell gilt als richtig), M1 Kegel falsch 'form falsch' -> 'form passt', Wirkprobe Gewaende 0,05/0,10/0,15 -> geschaetzt ~0,046/0,132/0,104 (vorher 0,077/0,092/0,115), Konvergenz Start 0,04 -> 0,056 (vorher 0,095).
- Echte Gegenprobe vorbereitet, NICHT gestartet: `/media/oem/rcdaten/tmp/einpflanz_fair_0312/lauf_kappung.sh` (r3f-Code + eingefrorene kante_signiert.py mit sha1, v3_a + v3_ein2, erst Kappung aus, dann an mit Aussen-Feldern; ~64 min je Messung, RSS bis 13,7 GB). Auswertung mit `echt_kappung_an.json` / `echt_kappung_aus.json`.
- Alte echte Messung (dv_r3f) mit fairer Wahrheit: 0/3 in allen Varianten (Aussen-Felder fehlen dort, deshalb ist die Neumessung noetig).

## Runde 10b (03.12. 10:30): Pruefsatz mit Streifenfeldern (RunPod) -> Synthetik sagt Falschmeldungen NICHT vorher
- Messung `/media/oem/rcdaten/tmp/synth_echt_0212/dv_r3f_pod` (RTX 4090, 5 Messungen, ~1,7 h). Auswertung `pruefsatz_varianten.py`:
  alle Varianten 10/11 erkannt (Tuermchen-Kegel verfehlt), Falschmeldungen an V3 (245 Zonen): standard 2, form_befund 2, druckmass_doppelt 2,
  null_je_richtung 3, ohne_nullniveau 3, druckmass_halb 3, ohne_streifenpruefung 4, stueck_befund 7, streifen_punktweise 7, stueck+null_richtung 8.
  (aussen/aussen_roh = standard, weil die Pod-Messung die Aussen-Felder noch nicht hat.)
- Rangkorrelation Synthetik/Echt: Welt EIN MATERIAL (10 cm) -0,77; grob 20 cm -0,83; grob 30 cm +0,35. Synthetik hat 0-1 Falschmeldungen auf 36 Kontrollzonen
  fuer jede Variante -> sie sieht nur den Recall-Gewinn der Streifenlockerung, nicht deren echten Falschmeldungs-Preis (traufkasten/uhr_f01/ortsteine "zu gross").
- Schwachstelle grob: 20-30 cm Fehler liegen ausserhalb R_M -> je_richtung d_m None oder am Fensterrand gesaettigt (~0,14) -> "kein Urteil" (Standard 0/12).
- Naechste Runde 11 (Agent): Ursache der echten V3-Falschmeldungen am Foto belegen (ANNAHME Schlagschatten, Renderer hat nur Lambert), in die Synthetik bringen, Kontrollzonen >= 150.
## Runde 11 (03.12. mittags): Ursache der echten V3-Falschmeldungen, Schlagschatten in der Synthetik
Frage: Woher kommen die echten "zu gross"-Falschmeldungen an V3 (Traufkasten, Uhr, Ortsteine), die die Synthetik nicht hat? ANNAHME vorher: Schlagschatten.
- Nachgemessen an den Teil-Foto-Paaren der treibenden Richtungen (Eingaben von `messen` mitgeschnitten, r3f-Code, Werte bitgleich zu dv_r3f_pod).
  Daten, Skripte, Bilder: `/media/oem/rcdaten/tmp/schatten_ursache_0312/` (kante_bild.py, tiefe_rand.py, bilder/, Belegblatt `beleg_ursachen.jpg`).
- Je Zone eine andere Ursache, Schatten erklaert nur eine:
  1. **ortsteine_f00 rechts** (1123_153335 +0,127 m, 153336 +0,059 m, 1106_113205 +0,073 m): Blick von unten. Die Modellkante liegt in der
     beschatteten Unterseite, der Grund dahinter (1,3 m tiefer, Unterseite der Galerie) ist genauso dunkel (Grau 31 zu 31). Gefunden wird die Kante
     beleuchtet/beschattet 8-14 px INNEN (Grau 75 -> 32). Das ist Verschattung (bedeckter Himmel, Ueberstand), kein Sonnen-Schlagschatten.
     Bild `bilder/ortsteine_f00_z179-281__eigen__eigen__IMG_20261123_153335_1f18c1ee__rechts.jpg`. 113205: Schattenlinie am Rand der Nische (Rundung).
  2. **traufkasten unten/rechts**: Die Fotokante ist der UMRISS GEGEN DEN HIMMEL (dunkel 8-37 gegen hell 88-248), 6-10 px innen, bei Sonne (od_08)
     und bei bedecktem Himmel (1123_153435) gleich. d_m_roh rechts ist in 10 Fotos aus 4 Quellen +0,06..+0,13 m. Kein Schatten: V3 ist dort sehr
     wahrscheinlich 0,1 m zu gross (oder gemeinsame Lage), die "Falschmeldung" ist dann ein Treffer. Bilder
     `bilder/traufkasten_z376-382__eigen__eigen__IMG_20261123_153435_8af14eb5__unten.jpg`, `..._online_orig__od_08__rechts.jpg`.
  3. **uhr_f01 links**: Keine Fotokante an der Modellkante (Grauprofil flach 186). Gefunden werden duenne Linien: Zeiger (1123_153501) und Feuerwerk
     (online2_od_13, Nachtfoto). Die punktweise Streifenpruefung wirft die zweiseitigen Punkte weg, der Rest liegt zufaellig innen (+0,06..+0,09).
     Bild `bilder/uhr_f01__online2_orig__od_13__links.jpg`.
- Folge fuer die Vorhersagekraft: Der Pruefsatz zaehlt den Traufkasten als Falschmeldung, obwohl V3 dort wahrscheinlich falsch ist (V3 ist keine
  Wahrheit). Die echte Rangfolge der Streifen-Varianten haengt an genau diesen 1-2 Zonen.
- Neu in `tests/synth_szene.py`: Schlagschatten, Schalter `SCHLEIFE_SCHATTEN=1` (Standard aus, Render bitgleich, Pruefsumme im Test).
  `schatten_polys` projiziert jedes Polygon auf der Lichtseite entlang LICHT auf die Ebene des Empfaengers (= Strahltest), an der Ebene abgeschnitten.
  Im Schatten nur Restlicht `SCHATTEN_RESTLICHT` 0,45. Geschlossene Kaesten beschatten so auch ihre eigene Unter- und Seitenflaeche.
- Neu in `tests/schleife_vorhersage.py`: `SCHLEIFE_HOEHE=<m>` (Standpunkte unter der Fassade), `SCHLEIFE_SEEDS=<n>` (n Welten, 9 = 162
  Kontrollzonen), `SCHLEIFE_PROZESSE=<n>`. Das Foto je Standpunkt wird einmal gerechnet (vorher je Teil und fuer ref/ein neu), bitgleich, 472 -> 122 s je Fall.
- Neu in `tests/synth_realismus.py`: Kennzahlen `unten_px`/`oben_px` (Vorzeichen, + = Fotokante innen) und Welten `--schatten`.
  Echt V3 (dv_r3f_pod): unten p10/p50/p90 -4,5/+0,1/+9,3 px, oben -8,0/-1,4/+2,9 px.
- Test `tests/test_synth_schatten.py` (Schnelltest): aus bitgleich, Vorsprung 0,4 m: ohne Schatten Stufe 0 Grauwerte neben dem Modell, mit Schatten
  48 Grauwerte am Schattenrand (Soll x 1,073, Ist 1,070), Seitenflaeche/Front 0,86 -> 0,55, vorgerechnetes Foto bitgleich.
- Vorhersage (Welt EIN MATERIAL + Detail 4, 9 Welten = 162 Kontrollzonen, 54 Einpflanzungen; Job `vorhersage_schatten.sh`, Daten
  `/media/oem/rcdaten/tmp/schatten_ursache_0312/vorhersage_{ohne,schatten,schatten_unten6}.json`). Falschmeldungen je Variante:
  - echt (Pruefsatz, 245 Zonen): standard 2, stueck 7, null_je_richtung 3, form 2, ohne_null 3, druck_halb 3, druck_doppelt 2, stueck+null 8, punktweise 7, ohne_streifen 4, aussen 2, aussen_roh 2.
  - vorher (2 Welten, 36 Zonen): alle 0-1.
  - 9 Welten ohne Schatten: 1, 2, 1, 3, 0, 1, 0, 2, 8, 9, 0, 2.
  - 9 Welten mit Schatten: 0, 1, 0, 3, 0, 2, 0, 1, 1, 6, 0, 0.
  - 9 Welten mit Schatten, Standpunkte 6 m tiefer: 1, 1, 1, 7, 0, 9, 0, 1, 3, 7, 0, 0.
- Die Falschmeldungs-Luecke war vor allem zu wenig Kontrollzonen: schon ohne Schatten melden punktweise 8 und ohne_streifen 9 von 162 (echt 7 und 4).
  Schatten senkt punktweise auf 1-3 (weg von echt 7) und hebt die Treffer (ohne_streifen 19/39 -> 34/41).
- Rangkorrelation (`srcc_falsch.py`):
  - Punkte (Treffer - Falsch): ohne -0,66, Schatten -0,58, Schatten+unten -0,55 (vorher -0,77). Bleibt negativ: echt sind alle Varianten 10/11
    (Treffer gesaettigt), synthetisch ordnen die Treffer (standard 9/54, ohne_streifen 19-34/39-46). Das ist Runde 10 (grob gegen 10 cm), nicht Schatten.
  - Nur Falschquote: ohne +0,46, Schatten +0,47, Schatten+unten +0,37 (vorher -0,05).
  - Nur Falschquote OHNE Traufkasten (vermutlich echter V3-Fehler, `srcc_ohne_zone.py`): ohne +0,18, Schatten +0,04, Schatten+unten -0,02.
    Die Uebereinstimmung haengt also an der Traufkasten-Zone. Ziel 0,8 NICHT erreicht.
- Realismus (`synth_realismus.py --schatten`, `realismus_schatten.json`): unten_px p50/p90 echt +0,1/+9,3, synthetisch +6,0..+7,0/+10..+12;
  oben_px echt -1,4/+2,9, synthetisch +4,1..+5,0/+12,8..+15,0. Die Synthetik findet die Kante in BEIDEN Richtungen 4-7 px innen, Schatten aendert
  das kaum (unten 7,0 -> 6,0). Neue Luecke: Vorzeichen. Echt ist die Lage oben aussen, unten innen (wie eine Verschiebung nach oben), synthetisch rundum innen.
- Entscheidung: Schatten bleibt Schalter (aus), Standard unveraendert. Gewinn der Runde: 162 statt 36 Kontrollzonen in einem Viertel der Zeit.
- Offen: (1) Traufkasten an V3 pruefen (Himmelsumriss in 10 Fotos 0,06-0,13 m innen) - ist V3 falsch, gehoert die Zone aus der Nullkontrolle, und die
  echte Rangfolge der Streifen-Varianten aendert sich. (2) Vorzeichen-Luecke unten_px/oben_px (synthetisch rundum innen). (3) Rangkorrelation mit
  grob-Modus SCHLEIFE_D und 9 Welten, damit die Treffer wie echt gesaettigt sind. (4) Duenne Linien (Zeiger, Kabel, Feuerwerk) als Phaenomen.

## Runde 11b (03.12. nachmittags): Fenster ist nicht der Hebel fuer grobe Fehler -> Nutzerentscheid "Schwachstelle reparieren"
- grob 30 cm, Standard: R_M 0,15 0/12; R_M 0,40 0/12; R_M 0,60 0/12; R_M 0,60 + Kappung aus 1/11 (`vorhersage_grob0.30_rm*.txt`, `..._kappaus.txt`).
  Groesseres Fenster und Kappung aus helfen kaum -> die Regeln nach der Suche (Streifenverdacht/Mindestpunkte/Saettigung) machen aus groben Fehlern "kein Urteil".
- Bilanz-Bild Runden 10-11 an Nutzer; Nutzer 03.12.: "Schwachstelle reparieren" (grob-dann-fein, synthetisch beweisen; SRCC Nebenziel). Agent Runde 12.

## Runde 12 (03.12. nachmittags): grobe Groessenfehler (>= 20 cm) -> Befund statt "kein Urteil" (Agent, Zweig worktree-agent-a769b6337274d1003)
Befund (Runde 10, Nutzerentscheid "Schwachstelle reparieren"): grob-Modus SCHLEIFE_D 0,2/0,3 Standard 0/12, die Fotokante liegt 0,2-0,3 m neben der
Modellkante = ausserhalb des engen Suchfensters R_M 0,15 m. Daten/Skripte `/media/oem/rcdaten/tmp/grob_groesse_0312/` (erfassen.py schneidet die
Eingaben von `messen` je Fall mit, wiedergabe.py rechnet sie mit anderem Code nach, vgl_vorhersage.py, vorhersage/*.json, pod_pruef_r12.sh).
- Ursache je Fall (Welt EIN MATERIAL, D 0,30, Saat 0/1):
  - band +0,30 (zu klein): je_richtung d_m None wegen Streifenverdacht (Anteil 0,4-0,69). Eng findet "unten" Fugen/Textur mit falschem Vorzeichen (-0,1).
  - vorbau -0,30 und uhr +0,30: eng am Fensterrand gesaettigt (-0,138), Urteil "zu klein"/"zu gross" mit |d| 0,04 < DRUCK_MIN_M 0,0696 -> befunde [].
  - Rest: kein Urteil (zu wenige Fotos mit enger Kante, MIN_FOTOS).
  - Kern: Auch die RICHTIGEN Modelle sind in dieser Welt fast ueberall "kein Urteil". Die eigene Teilkante (Grau +-6) ist schwaecher als Lagerfugen
    und Steinlagen 0,25-0,35 m daneben. Im weiten Fenster ohne Sperre hatte das richtige Modell grob_anteil 0,6-0,8.
  - Sauberer 2D-Test (vorher): Band 0,30 m zu gross -> "passt" 0,0008, Scheibe r 0,5 im Foto gegen r 0,8 im Modell -> "kein Urteil".
- Fix (generisch, `tools/kante_signiert.py`):
  - grob-dann-fein je Richtung: `profil_versatz` im weiten Fenster (WEIT_FAKTOR 3 x R_M, gleiche Kappung), neu mit LINIENREGEL. Ein Sprung mit
    gegenlaeufigem Partner (>= 1/PEAK_K so stark) naeher als DRUCK_MIN_M ist eine Fuge/Linie, keine Teilkante, und zaehlt nicht.
  - `grob_richtung`: Hat die MEHRHEIT (GROB_ANTEIL 0,5, Register) der Randpunkte einer Richtung die staerkste Kante ausserhalb +-R_M, wird
    d_m_grob = Median dieser Punkte gesetzt.
  - `_grob_urteil`: Ueber die guten Fotos wie das enge Urteil (Median, Schwelle KANTE_PX/SE, MEHRHEIT 0,75). Zusaetzlich muss |D| > R_M sein.
    Ersetzt das enge Urteil nur, wenn eng "kein Urteil" sagt oder gleichsinnig kleiner ist. Sonst bleibt eng und grob ist nur `grob_hinweis`.
  - Fotos ohne enge Kante (Kante rundum ausserhalb) zaehlen jetzt mit: `messen` liefert je_richtung auch bei < 20 engen Punkten,
    gute_fotos(grob=True), urteil() hat einen grob-Rueckfall. `rueckprojektion._ohne_null` zieht das Nullniveau auch von d_m_grob ab.
- Verworfen (benannte Ursache): (1) Ohne Linienregel bekamen die richtigen Modelle in EIN MATERIAL 27 absolute "zu gross"-Befunde (Lagerfuge 0,25-0,3 m
  innen). (2) Verhaeltnistest "Spitze >= 1,25-2 x zweitstaerkste" statt Linienregel toetete alle Treffer: In Mauerwerk-Textur ist die Teilkante selten
  doppelt so stark wie die Steinkanten (Kontrastwelt 0,30 nur 1/6).
- Tests: `tests/test_kante_richtung.py` hat 5 neue GROB-Faelle (Band -0,30/+0,30/-0,20, Scheibe 0,5 gegen 0,8 in beide Richtungen). Mit altem Code alle
  ROT, neu gruen. Dazu die Fugen-Sperre (unsichtbare eigene Kante + dunkle Fuge 0,25 m innen -> kein Befund): Rote Probe ohne Linienregel ergibt
  "zu gross 0,27". `tests/synth_3d_befund.py` ist bitgleich zu alt (nur die Laufzeitzeile unterscheidet sich).
- Synthetik, 9 Welten (54 Einpflanzungen, 162 Kontrollzonen), alt -> neu, Standard (alle 12 Varianten in `vorhersage/*.json`, Falsch nirgends hoeher):
  - EIN MATERIAL (6, Detail 4): 0,30: 3 -> 5/54, Falsch 2 -> 2. 0,20: 1 -> 5/54, Falsch 2 -> 2. 0,10: 9 -> 9/54, Falsch 1 -> 1 (bitgleich).
  - Kontrastwelt (Teilfarben, Detail 4): 0,30: 6 -> 51/54, Falsch 0 -> 0. 0,20: 4 -> 42/54, Falsch 1 -> 1. 0,10: 19 -> 21/54, Falsch 0 -> 0.
  - Die n_ein (nicht wertbar, weil die Referenz schon meldet) bleiben gleich. Die richtigen Modelle bekommen also keine neuen Befunde in den Einpflanzzonen.
- Mitgeschnittene Faelle (2 Welten, 12 Einpflanzungen, inkl. ABSOLUTER Befunde an den richtigen Modellen, die die Schleifen-Zahl ein-minus-ref verbirgt):
  Kontrastwelt 0,30 alt 1/12 -> neu 11/12, absolute Ref-Befunde 3 -> 3 (dieselbe vorbau-Zone, eng, nicht grob). EIN MATERIAL 0,30: 0/12 -> 0/12, Ref 0 -> 0.
- Echte Nullkontrolle: gespeicherte Messung dv_r3f_pod (ohne d_m_grob) mit neuem Urteilscode unveraendert: standard 10/11, 2/245 (alle 12 Varianten
  wie vorher). Mit den neuen Feldern braucht es eine Neumessung: `/media/oem/rcdaten/tmp/grob_groesse_0312/pod_pruef_r12.sh` (Trockenlauf ok, NICHT gestartet).
- Grenzen:
  - In EIN MATERIAL bleibt der grobe Fall schwach (5/54). Dort ist die eigene Teilkante photometrisch nicht von den Steinlagen zu trennen; auch das
    richtige Modell ist "kein Urteil". ANNAHME: Echte Fotos liegen naeher an der Kontrastwelt (echt V3 10/11 erkannt).
  - Fotos ohne enge Kante haben kein eigenes Nullniveau. Klein gegen die grob-Schwelle (> R_M).
  - Die Linienregel sperrt auch echte Teile schmaler als DRUCK_MIN_M; die sind ohnehin nicht druckbar.

## Zonen fuer fremde Objekte + echter Einpflanz-Test Martinstor/Kaufhaus (03.12. abends, Agent, Zweig worktree-agent-ad03a5b4cc663ff6c)
Befund Nachtlauf `/media/oem/rcdaten/tmp/schleife_ein_0212/nacht.sh`: dreiervergleich lieferte fuer Martinstor und Kaufhaus "Zonen: 0" mit rc 0,
einpflanzen danach "FEHLER: keine Zone". Der Einpflanz-Test lief damit nur am Schwabentor.
- Ursache-Klasse: Die Zonenableitung hing still an Kettenausgaben (`audit/neben_details.json`, `audit/koerper_auto.json`). Die gibt es nur bei
  Objekten, die durch die Gesamtkette liefen. 0 Zonen war kein Fehler.
- Fix (generisch, keine Objekt-Sonderfaelle):
  - `dreiervergleich.py`: Findet die Erkennung keine Zone, kommt ein RUECKFALL aus dem gebauten Modell mit Hinweiszeile: `endmodell_tor.zonen_ableiten`
    ueber elemente.json + fenster_bau.json. Die Zonenform kommt aus dem gebauten STL, nie aus Wolke/LoD2.
  - Rundteile (Ecktuermchen) bekommen ihre Achsen aus dem STL: Hough mit festem Radius auf horizontalen Schnitten in 3 Hoehen, Bogen >= 0,5 von 36 Sektoren
    (`endmodell_tor.rund_achsen`, Konstanten RUND_* im Schwellen-Register). Ohne Kreis bleibt es die Scheibe wie bisher.
  - 0 Zonen = rc 2 mit FEHLER-Zeile. Zonen ohne Fotos: WARNUNG; alle ohne Fotos: rc 2.
  - `fotos_waehlen` ohne fassaden.json: Rueckfall auf K-Dateien MIT Messkamera. Martinstor: 6 von 16, die anderen 10 sind Pick-Protokolle
    (KeyError 'kamera' in der ersten Probe).
- Zonen vorher -> nachher:
  - Martinstor 0 -> 26 (24 Rundzonen an den 4 Ecken (+-4,0/+-4,3..4,5), 2 Steinbaender als Scheiben).
  - Kaufhaus 0 -> 6 (Fenster f01/f02 aus fenster_bau).
  - Schwabentor bitgleich: zonen.json 25 und 92 Zonen byte-gleich, `endmodell_tor --nur_zonen` 85 gleich.
- Drei Folgefehler auf dem Weg, alle mit rotem Test in `tools/test_zonen_rueckfall.py` (Z1-Z8):
  - (1) Die Frische-Pruefung von dreiervergleich loeschte vorbelegte, am Teil eingepflanzte Zonen-Teile und schnitt sie still aus dem Gesamt-STL neu
    (Klasse Lauf-1-Fehler). Jetzt schreibt schleife_einpflanzen `teile/<name>/einpflanzung.json` (sha1 des Gesamt-STL).
    dreiervergleich meldet "Zonen-Teile VORBELEGT" oder warnt laut.
  - (2) `auswerten` stuerzte mit nur einem Modell (rang[1]).
  - (3) NULL-BEZUG: Probe Kaufhaus, 2 Fensterzonen x 4 Fotos. Das Original zeigt in allen Fotos mk_px 0 (keine sichtbare Modellkante).
    Derselbe umgebaute Gesamt-STL OHNE Verschiebung (`ein00`: Zonenflaechen raus, grosse Dreiecke zerteilt, Teile rein) zeigt 3,7-19 Tsd. px,
    d_m dabei fast gleich. ein-minus-Original misst also den Umbau mit. `schleife_einpflanzen --null_aus/--null_teile` baut darum je Staerke denselben
    Aufbau mit Betrag 0 fuer genau die eingepflanzten Zonen. Der ist der Bezug `ref` der Auswertung.
    ANNAHME: Am Schwabentor (Laeufe 1/2 mit Original als ref) wirkte das genauso. Dort nicht nachgemessen.
- Lokale Probe (job zfprobe3, `/media/oem/rcdaten/tmp/zonen_fremd_0312/probe.sh`, je Objekt 2 Zonen, +-0,30 m am Teil):
  - Zonen, Fotos und Messfelder kommen an.
  - Martinstor: 6 Fotos je Zone, 4-5 gewertet.
  - Kaufhaus: 4 Fotos je Zone.
  - je_richtung hat d_m, d_m_roh, d_m_frei, d_m_aussen(_roh), grob_anteil, n, n_aussen, streifen_anteil. d_m_grob nur, wenn die Grobregel greift
    (Martinstor ein30, Foto 060 rechts: 0,31 bei grob_anteil 0,56).
  - Die Probe-Auswertung (`echt_punkte`) laeuft. 0/2 Treffer, das ist mit 2 Zonen und wenigen Fotos KEIN Ergebnis.
- Vorbereitung (job zfvorb/zfvorb2, `vorbereiten.sh`): Am geschnittenen Teil eingepflanzt mit Umriss-Probe 0,5, je Staerke mit Null-Bezug.
  - Martinstor +-0,30: 8 Zonen.
  - Martinstor +-0,10: 5 Zonen. Bei --auto 6 blieben nur 3; die Umriss-Probe streicht bei -0,10 alle schrumpfenden Ecktuermchen. Darum alle 5 mit +0,10 (Grenze: nur "zu gross").
  - Kaufhaus +-0,30 und +-0,10: je 4 Zonen, Vorzeichen abwechselnd.
  - Wahrheit: `dv_<obj>/ein<s>.stl.json`.
- Pod-Messung (NICHT gestartet, Start nur Koordinator): `/media/oem/rcdaten/tmp/zonen_fremd_0312/pod_zonen_fremd.sh`.
  - Misst orig, ein30, null30, ein10, null10 mit eingefrorenem Code `kode/` (Commit in kode/COMMIT), --ohne_stoermaske, max 2 USD je Objekt.
  - Trockenlauf rc 0: Martinstor 6 Fotos/105 Upload-Eintraege, Kaufhaus 24 Fotos/65.
  - Auswertung: `tests/schleife_vorhersage.py --echt echt_<obj>_<30|10>.json`. ref = mess_null<s>.json.
- Grenzen:
  - Martinstor hat nur 6 Fotos mit Messkamera.
  - Keine Stoermasken fuer beide Objekte.
  - Kaufhaus-Fensterzonen hatten im Original mk_px 0. Ob das Original-Modell dort keine Kante zeigt (verdeckt) oder der Teilschnitt etwas aendert,
    ist offen. Der Null-Bezug umgeht es, klaert es aber nicht.
    -> GEKLAERT im naechsten Abschnitt: Der Umbau riss Loecher (Flaechenverlust 2,4 %).

## Lage Kamera <-> Modell und Null-Bezug bei fremden Objekten (03.12. abends, Agent, Zweig worktree-agent-a32e3b6445047bafd)
Quelle: Pod-Messung des echten Einpflanz-Tests (`/media/oem/rcdaten/tmp/zonen_fremd_0312/dv_*`). Bilder und Daten: `/media/oem/rcdaten/tmp/lage_fremd_0312/`.
Wissenssuche vorher: `tools/wissen_suchen.py "Lage Kamera Modell Versatz"`. Gefunden:
- foto_diff-Versatzsuche (+-1 m, "DEUTLICH: Kamera oder Modell global versetzt")
- `kamera_gueterating.py` (gut/grob/unbrauchbar nach RMS % der Bildhoehe)
- konvergenz "wirksame Aufloesung 2 x rms x m/px <= 5 cm"

Im Messweg teil_fotoform -> rueckprojektion/dreiervergleich prueft KEINES davon die Kamera-Lage. Die schnelle teil_fotoform-Fassung stoppt vor der Versatzsuche.
- Befund 2 (Null-Bezug kippt Kontrollzonen 2 -> 10 von 18) - Ursache-Klasse FLAECHENVERLUST BEIM GESAMT-STL-UMBAU:
  `schleife_einpflanzen._gesamt_bauen` nahm grosse Dreiecke, die einen Zonenkasten queren, ganz heraus und setzte nur die Stuecke IM Kasten wieder ein.
  Grund: `konvergenz.zerteilen` wirft Stuecke ausserhalb weg - fuers Teile-Schneiden richtig, fuer den Gesamt-STL falsch.
  - Flaeche Original -> Null-Bezug: Martinstor 2921 -> 2642 m2 (-9,6 %), Kaufhaus 4869 -> 4752 m2 (-2,4 %).
  - Folge: Loecher im Hauptdach (Bild `loch_030_null30_alt.jpg`, rot). Das NW-Ecktuermchen hinter dem Dach wird in Foto 030 sichtbar
    (sichtbare Pixel bei 1/4-Aufloesung: orig 80, null30 alt 126; Foto 040 1268 -> 1806).
  - Daher kommen die Modellkante "im Himmel" aus Befund 1 und die gekippten Kontrollzonen.
  - Auch die Kaufhaus-Probe "Original mk_px 0, Null-Bezug 3,7-19 Tsd. px" (Abschnitt oben) ist dieses Loch.
  - Fix:
    - `zerteilen(..., aussen_behalten=True)`. Standard aus, damit das Teile-Schneiden bitgleich bleibt.
    - Zerlegung der Reihe nach auf einer Arbeitsmenge. Stuecke einer frueheren Zone, die im Kasten einer spaeteren liegen, fliegen dort raus.
    - Flaechenbilanz-Tor: Rest + im Zonenbereich herausgenommen = Original, sonst Abbruch (FLAECHE_TOL 1 %). Mit dem alten zerteilen: -80,9 % -> Abbruch.
      Die Originalteile (teile_ref) stehen nur als Hinweis in der Zeile; sie koennen aus einem anderen Schnitt stammen (test_zonen_rueckfall Z8).
  - Nachher:
    - Martinstor 2921,17 = 2921,17 m2, Kaufhaus 4868,68 / 4868,71 m2.
    - Sichtbar (orig / neu): Foto 030 80 / 79, Foto 040 1268 / 1266.
  - Test `tests/test_einpflanz_null_flaeche.py`: rot 169,09 -> 36,77 m2 (-78 %), gruen 169,09 = 169,09.
- Befund 1 (Martinstor: Modellkante neben dem Turm, Treffer 0/8) - Ursache-Klasse KAMERA-LAGE NICHT GEPRUEFT:
  Die 6 Martinstor-Kameras sind Hand-Anker-Loesungen (K-*.json 'kamera', f "geloest" bzw. EXIF) mit Anker-RMS 4-146 px.
  - Am Turm (rms_px x Abstand / f) je Foto:
    - 030: 0,98-1,15 m
    - 031: 1,7-1,8 m
    - 040: 0,8-1,0 m
    - 041: 0,8 m
    - 060: 2,4 m
    - 061: 0,38 m
  - Bild `orig/lage_<foto>.jpg` (Modellumriss rot ueber dem Foto, unverschoben): Das Modell ragt in den Himmel.
    - p90 je Foto: 030 1,08 m, 031 1,21 m, 040 0,52 m, 041 1,09 m.
    - ANNAHME: Himmel per Farbschwelle bestimmt. Das Kupferdach zaehlt teils mit.
    - 031: Das Ecktuermchen liegt 155 px = ~2 m zu hoch.
  - Die Zonenlage (rund_achsen) stimmt: In 040 deckt die Zone das echte NW-Tuermchen.
  - Der Massstab k 0,9697 (Schwabentor-SfM-Rahmen) gilt hier NICHT. Martinstor-Kameras und STL liegen im amtlichen Ankerrahmen.
  - Das STL allein ist nicht die Ursache: Die Kameras treffen schon ihre eigenen Anker um 25-93 px nicht (K-030 Spitze 93 px).
  - Fix (generisch, alle Objekte):
    - teil_fotoform schreibt je Teil-Foto `kamera_m` = rms_px x tiefe_m / f.
    - `rueckprojektion.kamera_zu_ungenau`: Das Foto zaehlt nicht, wenn kamera_m > KAMERA_MAX_M (= Druckmass 0,0696 m).
    - Das gilt auch fuer die Richtung (`kante_signiert.urteil_aus_bericht`).
    - Reichen die uebrigen Fotos nicht: 'kein Urteil' MIT Grund und Fotoauftrag "Kameras zu ungenau".
  - Wirkung, aus den K-Dateien geschaetzt (Fotos raus):
    - Martinstor 6 von 6
    - Schwabentor 2 von 187 (Muensterturm, 336 m)
    - schwab_v3 5 von 538
    - kaufhaus_gk2 0 von 979
    - Alte Berichte ohne das Feld bleiben unveraendert.
  - Test `tests/test_kamera_lage_tor.py`: rot mit dem alten rueckprojektion.py (Urteil ERFUNDEN bei 0,9 m), gruen ("kein Urteil", Grund nennt Kamera).
  - Weg zu Martinstor-Messungen: neue Kameras aus SfM (Buendel wie Schwabentor/Kaufhaus, RMS ~1 px).
- Befund 3 (Kaufhaus "0 Teile beurteilt" in 12/12 Fotos) - Ursache-Klasse POD BESTIMMT ZONEN NEU:
  `<daten>/fassade/fassaden.json` steht im Frische-Schluessel von zonen.json, wurde aber nicht hochgeladen (`pod_mess/dateiliste.py`).
  - Ablauf auf dem Pod:
    - Die Vorstufe meldet "zonen.json: VERALTET -> neu".
    - Die Rueckfall-Fotowahl nimmt "12 von 1067 gleich verteilt". Hochgeladen waren aber die 24 Fotos der lokalen zonen.json.
    - Alle 12 Fotos stehen auf "kein Foto in fotos_dir". Das Log zeigt nur "0 Teile beurteilt".
    - Das Spiegeln ueberschreibt danach die lokale zonen.json.
  - Datenverlust in teile/ein30: keiner. Heute liegen 6 STL da: 4 eingepflanzte weichen vom Original ab, 2 sind gleich (wie in einpflanzung.json).
  - Fix:
    - dateiliste laedt fassaden.json hoch.
    - `pod_lauf.sh` bricht ab, wenn die Vorstufe zonen.json nicht wiederverwendet hat. Der Pod bestimmt Zonen und Fotos nie neu.
    - teil_fotoform nennt den Grund bei 0 Teilen.
  - Test `tools/test_pod_dateiliste.py`: rot 3/3, gruen 3/3.
- Nebenbefund (NICHT gefixt, Entscheidung noetig): Die Standard-Verdeckungswolke ist eine KAUFHAUS-Wolke.
  - Datei: `/media/oem/scan/rc-park_null/wolke_gemeinsam/lot2/j_voll_lot2.npy` (08.11., lot2-Rahmen).
  - teil_fotoform nimmt sie fuer jedes Objekt ohne kreis.wolke, sobald die K-Datei 'rahmen_verschiebung' traegt.
  - kaufhaus_gk2: Die Wolke liegt ~1 m versetzt (Bild `kaufhaus_orig/wolke_lot2_IMG_6261.jpg`).
  - Schwabentor: Sie steht als fremder Klotz vor dem Tor (Bild `wolke_lot2_schwabentor_110749.jpg`).
    Im Dreiervergleich v3_a (01.12.) galten 210 von 723 Teil-Foto-Paaren als "wolke-verdeckt", 4,7 % der sichtbaren Pixel.
  - Martinstor ist nicht betroffen (K-Dateien ohne rahmen_verschiebung).
  - Vorschlag: Verdeckungswolke nur aus objekt.json plus Lage-Veto (Wolke gegen Modell). Bis dahin fuer fremde Objekte `--wolke_verdeckung aus`.
- Grenzen:
  - Die Versatzmessung per foto_diff auf der GPU lief NICHT. job_start.sh verweigert den Start (Root 1,3 GB < Notgrenze 2 GB).
  - Die Zahlen oben sind CPU-Proben: Silhouette per fillConvexPoly, Punkt-z-Puffer bei 1/4-Aufloesung.
  - Volle Nachmessung als Pod-Skript vorbereitet (nicht gestartet): `/media/oem/rcdaten/tmp/lage_fremd_0312/pod_lage_fremd.sh`.
- 04.12. 00:05 Sitzungsuebergabe (Fotowahl/Suche gemergt, Kantenwahl-Agent laeuft) -> `.claude/UEBERGABE.md` [LOGBUCH_KETTENTEST_2026-11-19 §UEBERGABE 04.12.2026 00:05]
- 12.12. 19:17 Sitzungsuebergabe (Rangliste-Zweig fertig, Stein-Zweig WIP nach Opus-Limit, KET184 Treppendach) -> `.claude/UEBERGABE.md` [LOGBUCH_KETTENTEST_2026-11-19 §UEBERGABE 12.12.2026 19:17]
- 12.12. 20:55 Sitzungsuebergabe (Stein-Nachtlauf, Finder-Umriss-Zweig, liste_sha1) -> `.claude/UEBERGABE.md` [LOGBUCH_KETTENTEST_2026-11-19 §UEBERGABE 12.12.2026 20:55]
- 03.12. 19:56 Sitzungsuebergabe (Stand dieser Etappe, Kombi-Pod, GPU-Umbau) -> `.claude/UEBERGABE.md` [LOGBUCH_KETTENTEST_2026-11-19 §UEBERGABE 03.12.2026 19:56]

## Pruefsatz angleichen - Bestandsaufnahme (03.12. 20:15, Hauptsitzung)
Frage: Warum sagt die Synthetik 29-57 % Treffer voraus, echt sind es 91 % (10/11)? Antwort: Beide zaehlen verschiedene Fehlerarten.
- Echter Pruefsatz (`tools/testdaten/befund_pruefsatz.json`, 11 messbare Nutzerbefunde) wird fast nie ueber den Groessenversatz erkannt.
  Erkannt wird ueber ARTEN und gepaart gegen V3: "bauart unvollstaendig" (Traufkasten), "erfunden" (Ortsteine f03), "V3 schlechter/besser"
  (Uhr, Dach, Laterne/Spitze), Bestand-Rueckschritt (Tuer f04), Teilzonen-Treffer (Galerie-Konsolen, Ortsteine f00).
- Foto-Versatz in den Befundzonen (r12, eng d_m je Richtung, Median): fast ueberall |d| <= 0,05 m (Uhr, Traufkasten, Dach eng); grob-Kanten
  0,16-0,43 m nur vereinzelt (n 1-19). Die echten Fehler sind also zum grossen Teil KEINE 10/20/30-cm-Verschiebungen.
- Synthetik (`tests/schleife_vorhersage.py`, `synth_3d_befund.py`) pflanzt dagegen nur Verschiebungen 0,10/0,20/0,30 m ein.
- Folge: Die Vorhersagezahl ist erst vergleichbar, wenn die Synthetik dieselben Arten einpflanzt (Teil fehlt, Teil erfunden, Bauart
  unvollstaendig = Kasten offen, Hoehenfehler Dach > 1 m, Feinteil zu klein = Ziffern/Zeiger) und ueber DENSELBEN gepaarten Urteilsweg
  (Stand gegen Referenz) urteilt. Verteilung wie im echten Satz: 4x klein/fehlt, 3x gross/erfunden, 2x verschlechtert, 2x Feinteil.
- Naechster Schritt (Agent, sobald Platz): synthetischer Pruefsatz "gleiche Arten" + Vorhersage-Vergleich je Art.

## Kombi-Pod (03.12. 19:12-20:57): objekteigene Verdeckungswolke + Verkuerzung, feste Zonen -> RUECKSCHRITT, nicht gemergt
- Pod L4 vb6teq3j65tvjc, 6288 s, ~1,21 USD, geloescht. Messungen `/media/oem/rcdaten/tmp/kombi_0312/dv_kombi_pod` (k1128i rc 6 = GPU-Speicher voll, fuer den Pruefsatz nicht noetig).
- Echt (pruefsatz_varianten_wt.py), Vergleich Runde 12 (lot2-Wolke):
  - standard: 9/11, falsch 4/242 (r12: 10/11, 3/245). verkuerzung_an: 9/11, 3/242 (r12: 10/11, 3/245). Alle 14 Varianten 9-10/11.
  - Neu VERFEHLT: umriss_auto_1 (ortsteine_f00, k1129a). Neu falsch: uhr_f01 + uhr_f01_3 'fehlt' (und standard uhr_f00~u1w-3z322 'zu gross').
  - Weg: ortsteine_f03~u-33w-1z299 'zu klein' (Nachbarkante, s. oben) und uhr_f00 'fehlt'.
- Verdeckung v3_a: eigene Wolke 1197/3773 Paare (31,7 %) beruehrt, Pixel 3,94 %; lot2 613/3795 (16,2 %), Pixel 5,49 %.
  Die eigene Wolke verdeckt weniger Flaeche, aber in doppelt so vielen Teil-Foto-Paaren.
- Urteil: Rueckschritt (10 -> 9/11). Wolken-Zweig worktree-agent-a59a0b1c5d5f2d380 NICHT mergen; Ursache-Agent (umriss_auto_1 + Uhr 'fehlt').
  Verkuerzung allein: in r12 an = aus, im Kombi an besser (3 statt 4 falsch) -> Standard "an" moeglich, aber erst mit eigenem Schnelltest.

## Rueckrechnung echt 0/5 - Ursachen je Parameter (03.12. 21:40, Hauptsitzung, Bilder angesehen)
Lauf `/media/oem/rcdaten/tmp/rueckrechnung_0312/kette_echt6/rueckrechnung.json` (8 Fotos je Parameter), Bilder `<rr_id>/bilder/r0a/*_groesse.jpg`.
Die Uebergabe-Lesart "Mauerfugen verwerfen bis 97 %" trifft es nur zum Teil. Je Parameter:
- rr_ce519816/rr_9975f2fa Nische f00 Fenster 0 (u0/u1, n 2 bzw. 0 von 8): nur "oben"/"rechts" haben Randpunkte; dort Streifenanteil 0,51-0,93 -> d_m None.
  Bild 113145: rechts liegen ZWEI parallele echte Kanten (Rahmen + Laibung des Rundbogenfensters) -> Streifenverdacht verwirft eine echte Doppelkante.
  Links liegt die Modellkante auf glattem Putz, die Fotokante weit rechts -> Start ausserhalb des engen Fensters (grob-Fall, Runde 12).
- rr_98489846 Durchfahrt f00 Breite (n 1): Foto 113432 stark verwackelt; die Modellkanten (gruen) liegen im Mauerwerk links/oben, nicht am Bogen.
  Zwei Klassen: unscharfes Foto zaehlt mit (kein Schaerfe-Tor in der Rueckrechnung) und Start/Lage weit neben der Kante.
- rr_0b967a3a Uhr f00 Aussendurchmesser (n 0): Bild 113031 zeigt die Modellkreislinie praktisch AUF dem Uhrrand (d -0,1 px), trotzdem
  "unmessbar am Start (keine Empfindlichkeit)". Ursache offen (Wirkprobe 5 cm aendert die Messung nicht? konzentrische Ringkanten = Streifen?).
- rr_d10ef23e Fassadengruppe Ausladung (n 7): |Korrektur| 2 cm < 2 SE, aber SE 2,0 cm > 0,85 cm -> zu unscharf fuer ein Mass.
Folge (Reihenfolge der naechsten Agenten): (1) Streifenpruefung trennt echte Doppelkanten (Rahmen/Laibung, Ring) von Fugenmustern,
(2) grob-dann-fein (Runde 12) auch in der Rueckrechnung + Schaerfe-Tor je Foto, (3) Uhr-Empfindlichkeit klaeren, (4) Ausladung braucht Schraegsichten.

## Ursache Kombi-Rueckschritt: Uhr 'fehlt' an V3 + umriss_auto_1 verfehlt (03.12. nachts, Agent, Zweig worktree-agent-a74c7c0f9728b0d89)
Daten, Skripte, Bilder: `/media/oem/rcdaten/tmp/kombi_0312/ursache_0312/` (tausch.py = Tauschtest ohne Neumessung, diag_verd*.py = Verdeckungsdiagnose
mit dem Kombi-Code, lauf.sh = Pruefsatz alt/neu, alle 14 Varianten in alle_alt.txt / alle_neu.txt, Kontrollbild kontrolle_uhr_ortstein.jpg).
- Tauschtest (nur Urteil, gespeicherte Messungen):
  - Nur gemeinsame Zonen (163 statt 245/242): Kombi bleibt 9/11, Uhr-Falschmeldungen bleiben. Die Zonenzahl ist NICHT die Ursache.
    (Die Einzelteil-Zonen unterscheiden sich trotz `--zonen_fest`: 240 gegen 237, andere Kaesten. zonen.json ist byte-gleich.)
  - r12 nur mit den Teil-Foto-Paaren, die Kombi auch hat: kein neues Uhr-'fehlt'. Die Fotomenge allein ist es auch nicht.
    Entscheidend sind die PIXEL innerhalb der verbliebenen Fotos (Wolke verdeckt Teile des Teils).
- Uhr 'fehlt' an V3 - Ursache-Klasse GROBES 'fehlt' AN FLACHEM RELIEF:
  - Das 'fehlt' kommt aus `rueckprojektion.ausreisser` (1 - recall grob, Median + 2 x 1,4826 x MAD ueber die Gruppenzonen).
  - Die grobe Modellkarte (`foto_diff.normalenkanten`: Knick > 25 Grad, Sprung > 0,25 m, Glaettung wie die Fotokanten) zeichnet
    Ziffern/Zeiger/Ortsteine nicht. Beispiel uhr_f01_3, Foto commons_orig2__190: mk_px 59, fk_px 6628, die Feinkarte des Modells hat 6050 px
    und deckt die Ziffern (recall_f 0,52). Bild: Kontrollbild links/Mitte.
  - Warum erst im Kombi: In r12 trugen die streifend gesehenen Nahfotos eigen__eigen__IMG_20261123_15343x die Uhr f01 mit recall 1,0
    (fk 1000-1600 px, fast nichts zu finden). Die eigene Wolke verdeckt diese Splitter (Diagnose = Pod-Zahl: Foto 153433 460 von 687 px verdeckt).
    Im Bild liegt die Uhr dort hinter der Traufkante. Die Verdeckung ist hier richtig, sie nimmt nur falsche Belege weg.
  - Dazu sinkt die Vergleichsverteilung: Kombi hat an V3 12 statt 14 Gruppenzonen mit Urteil (fenster_tuer_f04/_3 ohne Urteil),
    Median grob-fehlt 0,198 -> 0,127, Schwelle 0,601 -> 0,429.
  - Dieselbe Klasse stand schon in r12: uhr_f00 'fehlt' und ortsteine_f03_z274-319 'fehlt' an V3 (2 der 3 r12-Falschmeldungen).
- Fix (generisch, `tools/rueckprojektion.py`):
  - `grob_faehigkeit`: Median mk_px/mkf_px ueber die guten Fotos.
    - >= GROB_FEIN_MIN 1,0 (Register): grobes 'fehlt' wie bisher.
    - Darunter (flaches Relief): Feld `fehlt_grob_kein_urteil` mit Grund. Es urteilt die Feinmessung: `fehlt_fein` = Median 1 - recall_f,
      Ausreisser unter den Feinwerten ALLER Zonen. Ohne Feinmessung: kein 'fehlt'.
    - Alter Bericht ohne Feinfelder: grob_faehig None = wie bisher.
  - `ausreisser` urteilt je Massstab. Grob nur unter den grob-faehigen Zonen, sonst fein. Gilt auch fuer endmodell_tor (ruft dieselbe Funktion).
  - Gemessen echt: 3D-Zonen 1,9-9,7, flaches Relief 0,08-0,95.
- Test `tools/test_grob_fehlt_relief.py` (CPU, < 2 s, echte Kantenfunktionen normalenkanten/feinkanten_modell):
  - Wand 20 m, 7 Kaesten 0,6 m + Uhr mit 4-cm-Ziffern.
  - Rot mit altem Code: "A richtiges Modell, flaches Relief: kein 'fehlt' an der Uhr (['fehlt'], grob fehlt 0.741, fein None)".
  - Gruen: Uhr mk/mkf 0,311 < 1,0 <= Kaesten 2,98. Modell ohne Ziffern bleibt 'fehlt' (fein 0,64 bei Schwelle 0,12).
- Echt nachher (alle 14 Varianten, ohne Pod):
  - Ueberall weniger Falschmeldungen, erkannt gleich.
  - r12 standard 10/11, falsch 3 -> 2. Rest: ortsteine_f03~u-33w-1z299 'zu klein' und uhr_f00 'fehlt'.
    uhr_f00 sagt jetzt die FEINMESSUNG: fehlt_fein 0,978. Die V3-Uhr f00 hat in der Feinkarte nur Zeiger, keine Ziffern.
    ANNAHME: echter Unterschied von V3 f00 gegen das Foto; pruefen am Bild `dv_r12g_pod/bilder/v3_a/uhr_f00_eigen__IMG_20261106_113148_fein.jpg`.
  - Kombi standard 9/11, falsch 4 -> 1 (uhr_f00~u1w-3z322 'zu gross'). verkuerzung_an 9/11, falsch 3 -> 0.
  - Synthetik bitgleich: schleife_vorhersage JSON cmp gleich, synth_3d_befund gleich. Die Synthetik-Berichte haben keine Feinfelder.
  - Echte Einpflanz-Tests (Martinstor/Kaufhaus/Schwabentor, 7 Konfigurationen) gleich.
- umriss_auto_1 verfehlt (Kombi) - Ursache belegt, NICHT gefixt:
  - Der r12-Treffer war ein Grenzfall. Einzelteil ortsteine_f00_z179-281~u-56w-4z230, gepaart fein: d -0,1297 bei Schwelle -0,1281.
  - Das ganze Signal kommt aus 10 Nahfotos (eigen__eigen__IMG_20261123_15333x, eigen__IMG_20261106_11411x, ...). Ohne sie sagt r12 'gleich'
    (d -0,068, Schwelle -0,201).
  - Im Kombi verdeckt die eigene Wolke in genau diesen Fotos 10-43 % des Teils (wolke_verd_px 389-1204, r12 0).
    Das ist der Streifen am Nachbardach. Die Wolke kennt das Dach, das Modell nicht.
  - F1 fein 1129a und V3 gleichen sich dort an (Foto 114122: 0,039/0,321 -> 0,164/0,166). Kombi gepaart d -0,022 'gleich'.
  - Diagnose (Kombi-Code, Pixel bitgleich zur Pod-Messung):
    - Wolkenpunkte AUF der Modellflaeche zu streichen aendert nichts. Die Verdecker liegen 0,5-1 m VOR dem Modell (Nachbardach).
    - Ohne Schliessen: 8-30 % weniger verdeckt.
    - Zellen mit Wolkenpunkten in Teiltiefe nicht verdecken: Ortstein 389 -> 280 px. ABER die streifenden Uhr-Fotos bekaemen dann ihre
      falschen Belege zurueck (460 -> 0 px).
    - Kein Verdeckungs-Fix trennt beide Faelle ohne Neumessung. Darum nicht gebaut.
  - Kontrollbild rechts: rot/violett liegt am Rand des Nachbardachs. Darunter (Unterseite des Dachs) ist es teils Wandflaeche (violett).
    ANNAHME: Die Randzellen sind 1-8 Zellen zu gross verdeckt (Zellminimum 12 px + Schliessen 10 Zellen).
  - In den Varianten ohne_streifenpruefung/streifen_punktweise findet Kombi den Befund ueber ein Nachbar-Einzelteil (~u-41w-5z231 'zu klein').
    Das Signal ist also da, wird aber vom Streifenverdacht gesperrt. Kein Standardwechsel ohne eigenen Beleg.
  - Der Auto-Befund selbst ist "Foto hoeher (Modell fehlt etwas / Verdecker)" am rechten Turmrand. Dort kreuzt die Oberleitung
    (Bild `modelle/schwabentor-1122/audit/umriss_eigen__IMG_20261106_113231.jpg`). Ob er echt ist, ist offen.
- Folge fuer den Wolken-Zweig: Die eigene Wolke ist fuer die Uhr nicht der Fehler. Sie entfernt falsche Belege; der Fehler war das Urteil.
  Fuer umriss_auto_1 bleibt offen, ob die Randverdeckung am Nachbardach zu gross ist. Weg: Neumessung mit Randzellen-Variante
  (Schliessen aus / Positivbeweis in Teiltiefe mit enger Toleranz) nur an den Zonen uhr_f01, uhr_f01_3, ortsteine_f00_z179-281,
  dann Pruefsatz mit allen 14 Varianten.

## Synthetischer Pruefsatz "gleiche Arten" (03.12. abends, Agent, Zweig worktree-agent-a8f1d704d8b708895)
Werkzeug `tests/synth_pruefsatz.py` (Kurztest `tools/test_synth_pruefsatz.py`, Schnelltest-Zeile). Geeichte Welt: Kontrastwelt + EIN MATERIAL
(Streuung 6, Detail 4, Lage 0,1 Grad, Toleranz 0,02 m, Fuge 20), 12 Fotos im Bogen 24/32 m, 4 Welten. Turm 10 x 10 x 16 m mit Tuer, Fenstern,
Uhr (12 Ziffern + 2 Zeiger als Einzelteile), Galerie mit 6 Konsolen, Ortsteinen, Gesims, Traufkasten-Ring, Walmdach, Laterne, Spitze, Ecktuermchen.
Drei Fehlerstaende wie k1129a / z1122zf / k1129d, 11 Befunde je Welt in der ECHTEN Artverteilung (fehlt 2, form 1, bauart 1, feinteil 2,
erfunden 2, dach_hoch 1, rueckschritt 2). Messung wie dreiervergleich (sigma_fest aus ref, bereich_von = Vereinigung aller Modelle, Festbereich,
Phantom-Zonen, Fein + Groesse an); Urteil = `test_befund_pruefsatz.neu_urteil/erkannt_neu` (gepaart V3 grob+fein mit k_familie, Bestand, Bauart
aus Zonen-STL), Nullkontrolle = Referenz gegen sich. Varianten ueber `pruefsatz_varianten.VARIANTEN`.
Aufruf: `tools/py seg tests/synth_pruefsatz.py messen --aus DIR --welten 0,1,2,3 --prozesse 2`, dann `... auswerten DIR --echt <json> --aus J`.
Ausgaben: `/media/oem/rcdaten/tmp/synth_pruefsatz_0312/lauf1` (Uhr-Relief 0,14 m ANNAHME), `lauf2` (Uhr-Relief 0,40 m aus V3-STL).
Lauf 1 (12,6 min, 4 Welten, 2 Prozesse, GPU 2 x 0,9 GB): erkannt 22/44 = 50 % gegen echt r12g 90,9 % (-40,9 Punkte), kombi 81,8 % (-31,8).
Je Art gegen r12g: fehlt 4/8 vs 2/2 (-50), form 0/4 vs 0/1 (0), bauart 4/4 vs 1/1 (0), feinteil 0/8 vs 2/2 (-100), erfunden 6/8 vs 2/2 (-25),
dach_hoch 0/4 vs 1/1 (-100), rueckschritt 8/8 vs 2/2 (0). Falschquote 23/280 = 8,2 % vs echt 1,2 % (r12g) / 1,7 % (kombi).
Varianten: synthetisch alle 22/44 (aussen_roh 23/44), Falsch 23-25/280; echt r12g alle 10/11 -> SRCC Punkte 0,20 / Falsch 0,30 (r12g),
-0,09 / 0,16 (kombi). Beide Seiten fast flach -> Rang sagt nichts (Gleichstaende), kein Beleg fuer Vorhersagekraft der Varianten.
Synthetik-Luecken mit Ursache (NICHT angeglichen, keine Faktoren):
- feinteil (Uhr 0/8): grob zeichnet das synthetische Modell an der Uhr KEINE Kante (mk_px 0 in allen Fotos, Relief 0,14 m unter Glaettung 0,18 m),
  `_ist_foto` verwirft solche Fotos; fein bleibt (uhr~z01 recall_f 0,92 -> 0,39), aber die Schwelle aus k_familie(2 x 14 Einzelteile) und der
  Streuung der Referenz ist groesser (d -0,19 vs Schwelle -0,36). Echt: V3 uhr_f01 zeichnet grob 9496 px, Relief 0,40-0,48 m (Ausdehnung
  teile/v3_a/uhr_f01_3.stl, uhr_f01.stl) -> echter Weg "Einzelteile V3:klein" grob. Korrektur der Szenengeometrie aus der Quelle: UHR_RELIEF_M 0,40 (Lauf 2).
- dach_hoch (0/4): gepaart V3 IST "schlechter" (d -0,23 vs -0,04), aber Richtung "klein" (recall 0,93 -> 0,55, praez bleibt 0,89): nur die Plattform
  wurde angehoben, Traufe fest -> Fotokanten der echten Plattform/Laterne ohne Modellkante. Echt z1122zf: Dachzone gleiche Ausdehnung wie V3 (+-0,3 m),
  Fehler im Inneren -> Modellkanten ohne Fotokante = "gross". Fehlerform der Synthetik passt nicht zum echten Fall (ANNAHME zur echten Form).
- fehlt/Ortsteine (0/4): fehlende Ortsteine stehen nur 5 cm vor; Wandecke bleibt -> Phantomzone s8/s9 misst praez/recall 1,0 in beiden Staenden.
  Echt V3 ortsteine_f00-Einzelteil 0,44 m dick. Szenengeometrie zu flach (wie Uhr), noch nicht korrigiert.
- form (Kegel statt Haube 0/4): echt ebenfalls verfehlt (0/1) -> stimmt, aber aus anderem Grund nicht belegt.
- erfunden: ortsteine_hoch "erkannt" nur ueber gesims abs:erfunden - dasselbe gesims ist auch in der Nullkontrolle falsch -> Scheintreffer.
- Falschquote 8,2 %: gesims (4), fenster_l/r (4, 'fehlt'), tuer (2), traufkasten, vorbau. Bild (Kostenkarte Foto 5): an Gesims/Traufkasten/Galerie
  viele Modellkanten, kaum Fotokanten - ein Material, KEIN Schlagschatten -> Vorspruenge ohne Fotokante = 'erfunden' (gleiche Luecke wie Runde 11).
  Pruefung mit SCHLEIFE_SCHATTEN=1 (Lauf 3) offen, aus Zeitgruenden abgebrochen.
Lauf 2 (Uhr-Relief 0,40 m aus V3, nur Welten 0+1 fertig - Job zum Agentenende gestoppt, ~6,3 min je Welt): 10/22 = 45,5 % (Lauf 1 auf denselben Welten 11/22),
Falsch 10/140 = 7,1 % (Lauf 1: 12/140). Uhr weiter 0/4: Platte zeichnet jetzt grob 5272 px, aber die Ziffern (5 cm) weiter 0 px; fein mit einfachem k
'schlechter' (uhr~z02 d -0,25 vs -0,15), mit k_familie(2 x 14) 'gleich' -> Ursache feinteil = Familienkorrektur ueber 14 Ziffern frisst das Feinsignal,
echt traf die Uhr ueber grobe Einzelteilkanten (V3 zeichnet die Ziffern grob, synthetisch nicht). Offen: Ziffer-Relief aus V3-Einzelteil-STL messen.
Offen (Reihenfolge): Lauf 3 Schatten an (Falschquote), Ortsteine-Relief aus V3-STL, Dach-Fehlerform wie z1122zf (Fehler im Inneren), dann 4 Welten neu.

## Rueckrechnung auf die EINE Fotowahl umgestellt (03.12. 23:40)
- `tools/rueckrechnung_kette.py` nimmt Fotos jetzt: geometrischer Vorrat 2 x --fotos (fotos_fuer_zone) -> `tools/fotowahl.py` (Grund je Foto) -> auf --fotos auffuellen. Schalter RCPARK_RR_FOTOWAHL=0 = alter Weg.
- Trockenlauf Schwabentor (Logs `/media/oem/rcdaten/tmp/rueckrechnung_0312/logs/kette_fw0.log` alt, `kette_fw2.log` neu): Durchfahrt 113431/113432 "unscharf/verwackelt" (3,1-3,5 x scharfes Quartil) raus; alle 5 Parameter wieder 8 Fotos, Nullniveau-Zonen vollstaendig (ohne Auffuellen: 6-7 Fotos, Ausladung 0 Nullniveau-Zonen).
- Test `tools/test_rr_fotowahl.py` (alter Code rot rc 1, neu gruen), Schnelltest-Zeile. Offen: echter Messlauf (Pod) - erst nach Kantenwahl aus der Bauart.

## Kantenwahl aus der Bauart (03.12. nachts, Agent, Zweig worktree-agent-a18c8dace0821ba4a) - Methodenwechsel Schritt 2
Quelle: Rueckrechnung kette_echt6 0/5 (Nische u0 'unmessbar' n 2, Uhr d_aussen n 0) + V3-Nullkontrolle Ortsteine (grob 'zu klein' = Nachbarkante).
Werkzeug `tools/bauart_kanten.py`: jeder Baustein nennt seine ERWARTETEN Kanten aus denselben Masslisten wie der Generator (Fenster: Nischenumriss,
Rahmen + Laibung als Doppelkante mit Abstand Laibungstiefe, Sohlbank; Tor: Rahmen + Gewaende; Uhr: Umriss + Ringkanten (Doppelkanten mit Radiendifferenz),
Ziffernband als 'fuge'; Band/Gesims: Ober-/Unterkante; Ortsteine: je Lage ein Teil). Ins Foto mit Wandbezug aus der Modelltiefe (die gebaute Wand liegt
an f00 -0,386 m hinter der Masslisten-Ebene - ohne Bezug lagen die Kanten um die Parallaxe daneben), Sichtpruefung (vorher wurden die f01-Uhrringe durch den
Bau gezeichnet) und zwei Ebenen je Stufenkante. Bilder (selbst angesehen): `/media/oem/rcdaten/tmp/bauart_kanten_0312/erw_nische_113145.jpg`
(Nischenumriss gelb, Rahmen gruen vorn/hinten, Laibung cyan auf den Foto- und Modellkanten), `erw_uhr_113031.jpg` (Umriss gelb + Ringe orange auf dem Ring).
Messung `kante_signiert.messen(erwartet=)` (GPU bitgleich, `tools/test_kante_gpu.py --streng`), ohne `erwartet` unveraendert:
(1) Suchfenster bis zur halben Distanz zur naechsten erwarteten Kante (`erw_grenzen`, wie modell_grenzen, auch ohne Tiefenstufe), (2) Nachbarregel
(`erw_fremd`: Fotokante an der erwarteten Kante eines anderen Teils zaehlt nicht), (3) Streifenregel: erwartete Doppelkante absolut und an der Hauptkante
verankert (Abstand bleibt, auch wenn das Modell daneben liegt) ist kein Streifen; Fugen = Spruenge ohne erwartete Kante bleiben Verdacht, (4) Feld
`je_kante` (Median je erwarteter eigener Kante, Zuordnung <= 3 px). Wirkprobe nimmt je_kante vor je_richtung. Schalter `RCPARK_BAUART_KANTEN`
(an = Masslisten des Probe-Baus `<stl>.audit/`, von `bauteil_korrektur` abgelegt; sonst audit/ des Originals); `rueckrechnung kette --bauart_kanten an` Standard.
Saum vor Nachbarteil aus 35f04e55d uebernommen.
Synthetik (`tools/test_bauart_kanten.py`, Schnelltest): Fenster in Mauerwerk mit besonnter Laibung (Modell 3 cm zu schmal) ALT kein Urteil (Streifen) ->
NEU +0,026; Uhr auf Putz (heller Ring vor dunklem Blatt, Radius 3 cm zu klein) ALT alle Richtungen kein Urteil, am RICHTIGEN Modell ALT +0,08 (falscher
Befund: nahm die Ringkante) -> NEU -0,028..-0,029 bzw. 0,000; Ortstein unter buendigem Band ALT -0,11 'zu klein' (Bandkante) -> NEU 0,007 (kein Befund);
gemalte Fuge bleibt kein Urteil.
Echt, Mitschnitt der messen-Eingaben (12 Fotos Nische, 8 Uhr, ohne Neu-Rendern): Nischenumriss vorher in keinem Foto eine Zahl (Richtung 'rechts' mischte
Nische und Oeffnungsrand, Streifenanteil 0,78-0,93), jetzt je_kante in 5/12 Fotos (-0,02..-0,04 m); Oeffnungsrahmen bleibt Streifen (0,83-0,97: heller
Rundstab an der Kante = Doppelsprung, den kein Baustein erwartet - ehrlich kein Urteil). Uhr: Umriss-Kante in 6/8 Fotos absolut gemessen (+0,008, +0,007,
-0,001, 0,000, +0,010, -0,011 m -> passt).
Rueckrechnung lokal (Job rcpark-rr-bauart1, 601 s, `/media/oem/rcdaten/tmp/rueckrechnung_0312/kette_bauart1`): Nische u0 vorher 'unmessbar' (n 2) ->
jetzt MESSBAR (n 4, Korrektur +0,042, SE 0,023 m) - Endwert nicht uebernommen (SE > 8,5 mm, Regel), Start bleibt. Uhr d_aussen weiter 'unmessbar' (n 0):
Ursache NICHT die Messung - der Generator liest d_aussen fuer den Vektor-Koerper nicht (Uhr aus vektor.ra, d_aussen beschneidet nur die Scheibe), Probe
und Basis messen gleich (Umriss je Foto identisch). Folge: Parameter-Kandidat muss vektor/ra sein (bauteil_korrektur.parameter_kandidaten), nicht d_aussen.
Pruefsatz neu beurteilt (pruefsatz_varianten_wt.py, PRUEFSATZ_REPO = Zweig): r12 10/11, 2/245 falsch; Kombi 9/11, 1/242 falsch = unveraendert - die
Pod-Messungen enthalten noch kein je_kante; Wirkung auf den Pruefsatz erst mit einer Neumessung RCPARK_BAUART_KANTEN=an (offen).

## Uhr-Radius in der Rueckrechnung (04.12. 01:00)
- Ursache "Uhr d_aussen unmessbar" (Agent Kantenwahl): der Generator baut die Vektor-Uhr aus vektor.ra/ri, d_aussen schneidet nur die Scheibe -> Probe/Basis je Foto gleich. Fix: ra/ri als Querschnitt-Parameter (`tools/bauteil_korrektur.py` FAMILIEN, test_bauteil_korrektur 1b alt rot / neu gruen).
- Echt Schwabentor lokal mit Fotowahl + Bauart-Kanten (Log `/media/oem/rcdaten/tmp/rueckrechnung_0312/logs/kette_uhr_ra.log`): ra jetzt "messbar" n 4, Korrektur +0,023 m bei SE 0,016 m -> kein Endwert (SE > 8,5 mm). Richtung passt zur Suche vom Foto aus (d 5,104 -> ra 2,552 = +0,029). Offen: nur 4 von 8 Fotos mit Paar, Nullniveau 0 - warum (naechste Messung: je Foto Grund).- Diagnose je Foto (mess_r0a/b, rr_57b0fa46): Probe ra +0,05 m verschiebt das gemessene d_m nur um -0,006..+0,018 m (8 Fotos, alle mit groesse, kamera ok) - die gemessene Umrisskante folgt ra kaum. Vermutung (ungeprueft): Silhouette kommt aus einem zweiten Koerper (Scheibe d_aussen / Ringband), der bei ra-Aenderung stehen bleibt -> Generator-Uhr: welcher Koerper bildet den Aussenrand, und haengt er an EINEM Mass? Bis dahin ist die Uhr nicht rueckrechenbar.


## foto_suche mit allen Bausteinkanten (04.12., Agent, Zweig worktree-agent-af8b79c7d980be6f6) - Methodenwechsel Schritt 2 in der Suche vom Foto aus
Quelle: Kettenstufe foto_suche echt (`/media/oem/rcdaten/tmp/foto_suche_0312/echt2`): Durchfahrt f00 Breite FALSCH 4,870 (linke Kante = Gewaende-Aussenkante
-2,355, Aussenmass links -2,372), Ausladung kein Mass.
Umbau `tools/foto_suche.py` (eine Quelle, Regel "Eine Entscheidung = eine Funktion"): `erwartete_kanten` holt ALLE Kanten des Bausteins aus
`bauart_kanten.mass_ziel` (neu: MASS_ZIEL Feld -> Teil/Kantenart/Groesse, `grundformen` >= GRUNDFORM_MIN_M 0,3 m, Vorbau-Kanten aus vorbauten_auto);
`erwartete_kanten_aus_teil`, ERWARTET_JE_BAUART und DOPPEL_M/rolle aussen-innen entfallen. Ziel-Kanten messen, die anderen sind Musterkanten (gelb im Bild).
Zuordnung: Suchfenster je Kante bis zur Mitte zur naechsten erwarteten Kante; fehlt eine Kante, bleibt sie LEER mit Grund (statt der naechsten fremden);
Rang = Zahl zugeordneter Ziel-Kanten, dann fehlende Musterkanten, dann Rest. Fuge (`streifen`): gegenlaeufiger Sprung bis FUGE_MAX_M 6 cm im gleichen
Abstand in >= 2/3 der Fotos (beide Kanten in einer Ebene; eine Stufenkante wechselt den Abstand mit der Parallaxe) -> Kandidat + Gegenseite gesperrt.
Scheinkanten (`geister`): zwei parallele Kanten 0,2 m bilden im Sweep ein Scheinmuster vor der Wand (w +0,2); schwaecherer Kandidat im Parallaxenkegel
(mittlere Haelfte der Blickrichtungen) eines staerkeren gesperrt. Ziffernband der Uhr ('fuge' des Bausteins) ist Musterkante, nie Ziel.
Versucht + verworfen: Lochseite (photometrisch Wand|Loch je Kante) - echte Putzlaibung innen ohne Streuung (s_in 0,007), traf die wahre Laibung;
KONSENS_GEWICHT (Konsens als Kostenterm) - ueberfluessig neben geister (ohne: Tor 5/5, Nische 5/5).
Synthetik (`tests/synth_foto_suche.py`, neue Tor-Welt: Gewaende 0,4 m in Mauerwerk, durchgehende Fuge 0,2 m neben der Laibung, Putzlaibung 4 m tief):
ALT (Stand e34c2f034) Tor 3/5, ROT bei falscher lichter Weite +0,4: 3,3195 (+31,95 cm) bzw. +31,93 cm (Fuge statt Laibung).
NEU Tor 5/5 GRUEN (2,9995..2,9998), Nische 15/15 GRUEN (Logs `/media/oem/rcdaten/tmp/foto_suche_0412/synth_neu10.log`, ALT `synth_tor_alt.log`).
Echt Schwabentor (Job, `/media/oem/rcdaten/tmp/foto_suche_0412/echt4/`, Bilder selbst angesehen), vorher -> nachher:
Nische u0 -2,9277 (9 Fotos) -> -2,9203 (SE 2,9 mm, 12 Fotos, gruen auf der Nischenkante); u1 -0,7937 -> -0,7912 (SE 2,8 mm, 10 Fotos);
Durchfahrt Breite 4,870 FALSCH -> kein Mass: "oeffnung:rahmen:links: kein Kandidat (Konsens >= 0.5) im Suchfenster -1,769..-0,571", rechts trianguliert
+2,856 (w -0,43, 4 Fotos); die Gewaende-Aussenkante links ist jetzt Musterkante (-2,960), nicht mehr Laibung. Ursache der Luecke: gezackte Gewaendesteine,
linke Laibungskante erreicht keinen Konsens 0,5 - ehrlich offen. Aussenmass/breite ebenfalls kein Mass (Gewaende-Aussenkanten nur in 2 Fotos).
Uhr d_aussen 5,1036 (8 Fotos) -> 4,9816 (SE 1 mm, 10 Fotos; r 2,491, gruen auf dem Aussenrand; Ziffernband r 2,461 als Musterkante zugeordnet);
vektor/ra -> 2,4908. Ohne die Ziffernband-Musterkante nahm der Umriss den Ziffernring (4,8234) - deshalb 'fuge' des Bausteins erwartet.
Offen: alt 5,10 und neu 4,98 liegen beide sichtbar am Rand (Rand ist ein Wulst mit Schatten) - welche der beiden Kanten der Generator-Aussenrand ist,
entscheidet die Rueckprojektion.
Ausladung Vorbau: kein Mass (links trianguliert, rechts nur Sweep-Tiefe). Schraegsichten GIBT es (scratchpad schraeg_vorbau.py): von aussen 25-70 Grad
mit <= 1,2 cm/px links 32, rechts 43 Fotos (z. B. IMG_20261126_163248/163253, n__IMG_20261106_114110/114114 rechts; IMG_20261126_163855, eigen 113644/113646
links). Die Stufe waehlt sie nicht: Fotowahl fuer die GANZE Zone, rechts nur Fotos von innen (-20..-57 Grad), links eines von aussen (+21 Grad).
Ausserdem liegen die gefundenen Kanten -4,20 / +3,59 neben dem Muster -3,82 / +4,58 (Bild: Turm-Lisenen). Naechster Schritt: Fotowahl je Seitenkante
(Zone = Kante, Blick von aussen bevorzugt) - kein Fotoauftrag noetig.
Uhr-Generator (`tools/bauteile.py` uhren_aus_json, Variante vektor): der sichtbare Aussenrand haengt NICHT an einem Mass. `relief_einsatz.koerper_uhr`
baut die Basis kr(npz d_aussen/2) und schneidet die Vektorflaeche G (Randwulst ring(ra - d_min, ra)) auf kr(npz d_aussen/2); bauteile schneidet das
Ergebnis nochmals mit W_.scheibe(JSON d_aussen). Aussenrand = min(npz d_aussen, JSON d_aussen, 2 ra) - am Schwabentor alle 5,047. Probe ra +0,05 wird
abgeschnitten, nur die Innenkante des Randwulstes wandert (Daten rr_57b0fa46: 0-2 cm statt 5 cm). Folge: ra-Proben bewegen den Aussenrand nur nach innen;
EIN Mass (ra) muesste Basis und Schnittscheibe treiben - Generatoraenderung offen (Abnahme noetig). -> erledigt im naechsten Abschnitt.

## Uebernahme foto_suche + Uhr EIN Mass (04.12. nachts, Agent, Zweig worktree-agent-a086117838a3b6cac)
Anlass: foto_suche mass nur (audit), BAUWEISE stand still (63/75; Uhr f00/f01 'katalog'). Quelle der Gestalt bleibt Fotokanten.
- UEBERNAHME (`tools/foto_suche.py` uebernahme_pruefen/formklasse/standpunkte/uebernehmen, CLI `--uebernehmen`, Kette `MIT_FOTO_SUCHE_UEBERNAHME=1` +
  Neubau `bauen_mit_foto_suche`, Standard AUS): nur Urteil 'gemessen', >= 3 Fotos aus >= 3 STANDPUNKTEN je Zielkante (STANDPUNKT_M 1 m, Register B),
  SE <= rueckrechnung.SE_MAX_M (keine eigene Schwelle), Formklasse (Zielkante hat die Form der Groesse, ist keine Musterkante 'fuge', die Messung liegt
  nach der Zuordnungs-Verschiebung der Zielkante naeher als jeder anderen erwarteten Kante). Wert + Sicherung `<datei>.vor_foto_suche` (Messstand) +
  `foto_korrektur` AM ELEMENT (nicht an der Wurzel: Masslisten sind {fid: Fassade}-Dicts). Kreis: d_aussen und vektor/ra sind EIN Mass (anderes Feld
  abgeleitet). gestalt_quelle 'foto_suche' (neu in gestalt_quelle.FOTO_WERKZEUGE) nur, wenn ALLE Kantenmasse der Bauart (bauart_kanten.MASS_ZIEL)
  gemessen sind - ein halb gemessenes Fenster zaehlt nicht als Vektor aus Fotomass.
- UHR EIN MASS (`tools/bauteile.py` uhren_aus_json, `tools/relief_einsatz.py` koerper_uhr/flaeche_raster `ra=`): vektor/ra (ohne Vektor-Masse d_aussen/2)
  treibt Basis, Randwulst und Schnittscheibe (d = 2 ra); npz-Radius nur noch Rahmen der Zeichenflaeche. Abweichung d_aussen/2 <-> ra > 1 mm steht im Beleg.
  gestalt_quelle der Massliste geht in den Uhr-Beleg (bauweise vektor).
- NEBENFUND `bauteil_korrektur.parameter_kandidaten`: eine Fassade mit LISTE verworfener Erkennungen (uhren_auto f01 'verworfen': [Heiligenschein]) fiel
  ganz aus -> Uhr f01 war nie Parameter fuer foto_suche/Rueckrechnung. Jetzt faellt nur ein verworfenes Element (Flag/Grund) weg.
- Tests: `tools/test_foto_suche_uebernahme.py` (A-G), `tools/test_uhr_ein_mass.py` (A-E); am Basisstand 837c3a9c4 rot (Logs
  `/media/oem/rcdaten/tmp/uebernahme_0412/test_*_rot*.txt`).
Beleg Schwabentor in einer Schattenkopie (`/media/oem/rcdaten/tmp/uebernahme_0412/`, lauf.sh, Log lauf4.log; Hauptbaum nur gelesen):
- Bitgleich: STL Basis-Code = neuer Code ohne Uebernahme (sha256 36f75bf6...), elemente.json gleich.
- foto_suche --uebernehmen (18 Parameter): uebernommen Uhr f00 d 5,047 -> 4,9816 / ra 2,5235 -> 2,4908 (10 Fotos, SE 1 mm); Nische f00/0 u0 -2,951 -> -2,9203,
  u1 -0,821 -> -0,7912, z0 23,522 -> 23,4165; Nische f00/1 u0 1,239 -> 1,286, u1 2,879 -> 3,4012 (Bild IMG_20261128_120709: gruen auf der rechten
  Nischenkante, Startwert lag innen), z0 23,507 -> 23,5582. Abgelehnt: Durchfahrt f01 u +0,33 / Breite -0,30 (3 Fotos aus 2 Standpunkten, Sekunden-Serie;
  Bild: Linien nicht auf der Laibung) - ohne Standpunkt-Regel war das im ersten Lauf (lauf3) uebernommen worden.
  Uhr f01 jetzt Parameter, aber 'kein Mass' (Umriss-Suchfenster +2,505..+3,545 ohne Konsens) - offen.
- BAUWEISE 63/75 -> 64/75: Uhr f00 katalog -> vektor_fotomass. Fenster f00 nicht: Kastenmasse u0/u1/z0 sind fuer parameter_kandidaten Zone (nie Parameter),
  nische/z1 (Bogen) hat keine Grundform in MASS_ZIEL -> Element nie vollstaendig (offen, ehrlich).
- Probe ra +5 cm (rueckrechnung kette, 1 Schritt): STL-Rand 2,5235 -> 2,5736 m (+5,0 cm; vorher am npz-/d_aussen-Schnitt geklemmt). Die Foto-Messung
  folgt nicht: je_kante umriss -1,2..+0,2 cm, je_richtung -3,1..+1,9 cm, Korrektur +1,9 cm (SE 0,9 cm, nicht konvergiert) - der Rand ist Wulst + Schatten
  mit mehreren Fotokanten im Suchfenster. Zweite Ursache von "ra-Probe wirkt kaum" liegt jetzt in der Messung, nicht mehr im Generator (offen).
- Bild neben Bestand (Bestand = audit/neben_detail_uhr_f00.jpg 02.12., identisch mit nd_basis; nd_fs): Uhr 3 cm kleiner, Passung 96 -> 97 %, kein
  sichtbarer Rueckschritt; Fenster f00_2 Nische rechts breiter wie im Foto.

## Fotowahl je Zielkante + MASS_ZIEL vollstaendig (04.12. vormittags, Agent, Zweig worktree-agent-a0812a4868eecf14c)
Anlass: Vorbau-Ausladung und Nischen-Bogenscheitel hatten nie ein Mass (Fotowahl je Zone sieht Tiefenkanten nur von innen; Bogen ohne Grundform in MASS_ZIEL).
- FOTOWAHL JE ZIELKANTE (`tools/fotowahl.py` fotowahl_je_kante, EINE Fotowahl, Waechter test_eine_fotowahl): Tiefen-/Seitenkante (blick != frontal)
  bevorzugt den Blick von AUSSEN; frontale Kanten nehmen die Zonenwahl (sonst kam ein 75-Grad-Foto in die Nischenkante, +1,01 cm).
- MASS_ZIEL VOLLSTAENDIG (`tools/bauart_kanten.py`): Bogenscheitel = Kurvenkante, Kreis-Mitte aus dem Kreisausgleich, Vorbau-/Fenster-Kasten; sonst
  MASS_AUSNAHMEN mit benanntem Grund. Test `tools/test_mass_ziel_vollstaendig.py` (Feldzugriffe der Kantenfunktionen je Element): neu 0, alt 46 Fehler.
- `tools/foto_suche.py`: Zuordnungsgruppen senkrecht/waagerecht/bogen/kreis; Bogen-Scheitel je Foto per Kreisausgleich (gerade Fuge/Gesims -> Kandidat
  unzulaessig, neu zuordnen, BOGEN_RUNDEN); Konsens-Mitteltiefe w_mittel NUR zum Messen (w ueberschreiben brach Nische +68 cm); einmal nachmessen an der
  triangulierten Tiefe; Triangulation ungueltig bei Strahlspanne < TRI_SPANNE_MIN_GRAD oder ausserhalb des Sweeps; Verschiebung je Gruppe <= RAND_M + TOL_M
  (echt: Sohlen-Gruppe allein f00 z0 +2,35 m); Formklasse-MUSTER: Ziel- und Partnerkante derselben Gruppe nach der Verschiebung <= halber Abstand zur
  naechsten erwarteten Kante (echt: f01/3 u1 +0,93 m auf der Schrift 'St. Georg', f01/2 Fenster 0,36 -> 0,84 m, Durchfahrt f01 Aussenbreite -0,56 m).
  Formklasse-TIEFE: gemessene Zielkanten-Tiefe w hoechstens RAND_M + TOL_M neben der erwarteten (echt: Vorbau rechts u1 4,2767 war die Kante der
  Loggia-Rueckwand bei w -0,69 statt der Front bei w 1,3, Bild fs_0ad98dca; ebenso Vorbau z0/z1 w -0,9). Neue Konstanten im Schwellenregister.
- SYNTHETIK (`tests/synth_foto_suche.py --vorbau-alt`, Log `/media/oem/rcdaten/tmp/seitenkante_0412/synth_neu5.log`, ALT mit tools 569419eb8 synth_alt.log):
  Vorbau NEU 3/4 (ALT 0/4: +1,22/kein Mass/+2,29/kein Mass), Bogen NEU 5/6 (ALT 0/6 'Bogen ohne Grundform'), Nische 15/15, Tor 5/5 gruen.
  Rot offen: Vorbau Start seitlich -0,4/Ausladung -0,2 +1,52 cm; Bogen Breite +0,2 +7,67 cm (Lagerfuge 6 cm ueber dem Scheitel + Flanke des breiteren Startbogens).
- ECHT Schwabentor (Schattenkopie `/media/oem/rcdaten/tmp/seitenkante_0412/`, Bilder fs/fs_*.jpg, Hauptbaum nur gelesen; bitgleich basis = neu0):
  99 Parameter, 61 gemessen, 46 uebernommen (vor der Muster-Regel). BAUWEISE 63/75 -> 65/75: Uhr f00 + Uhr f01 katalog -> vektor_fotomass.
  Uhr-Umriss im Bild gut (gruener Kreis auf dem Aussenring), aber Mitte z f00 -23,7 cm / f01 -20,5 cm und d f00 5,062 gegen 4,9816 im Lauf 04.12. nachts (offen).
  Nische f00/0 z1 (Bogen) 25,9298 Bild ok. Vorbau rechts u1 4,58 -> 4,2767 (trianguliert, 5 Fotos); Ausladung + u0 LINKS 'kein Mass': die 12 Aussenfotos
  links sehen die Kante nur in 88-230 von 1069 Zeilen (Galerie-Holme, Dach, Fahrleitung) -> offen.
  Bildbefund FALSCH uebernommen (vor der Muster-Regel): f01/3 u1, f01/3 u0 (Fenster 1 mm breit), f01/2 u1, Durchfahrt f01 aussenmass/breite - jetzt abgelehnt;
  dazu Vorbau u1/z0/z1 (Tiefe) - mit Muster- + Tiefenregel offline am selben Lauf 46 -> 37 Werte, Uhren unberuehrt (BAUWEISE-Neubau nicht wiederholt).
  Weiter falsch/zweifelhaft trotz Regeln: f00/3 u0/u1 (+9 cm, gruen in der Fenstermitte), f03/4 u0 allein (Schlitz 21 -> 5,5 cm), f01/0 z1 (+9 cm auf dem Gewaende).
