# Nord-Torbogen f00: erfundener innerer Ring (P-J, 11.12.2026)  ← [kanten-messen](../kanten-messen.md)

Befund (maschinell, [tiefenprobe_flecken_1211](tiefenprobe_flecken_1211.md)): Nachprobe Fleck 39 umriss_innen 'abweichung 0,405', Fleck 70 0,341;
Modellschnitt y 15,3: Stirnbogen x 3,3 Scheitel 7,13, innerer Ring x 3,0 nur 6,65. Bild: roter Ring ~0,4 m unter dem Fotobogen, Gruen auf dem Bogenrand.
Daten/Logs: `/media/oem/rcdaten/tmp/nord_bogen_1211/` (teilbau.log, finder_job.log, nachprobe_job.log, schnelltest.log; Kopien `alt/`, `neu/`).

## Ursache (Klasse)
- Gleiche Stufe wie Sued: `oeffnungen_aus_kanten.gewaende_waehlen` nahm eine zweite Kante 0,41 m innen als Gewaende/Fase und baute ihren Ausgleich als
  lichte Oeffnung (4,398 / Scheitel 6,652; Stirnkante 5,206 / 7,131). Sie bestand alle Regeln knapp: Abschluss-Beleg 0,16 gegen Mindestwert 0,144,
  Ruecksprung nur links (Tiefe 0,37 gegen 0,28; rechts Innenkante 0,066 VOR der Aussenkante 0,40), parallel 0,059 <= 0,09.
- Warum die Sued-Regel (parallel) sie nicht fing: Nord wird ueberwiegend frontal/aus der Ferne fotografiert, die Parallaxe der Tiefenkante wirkt dort
  fast wie ein gleichmaessiger Versatz -> im Mosaik/Mittelbild 'parallel'. Parallel ist nur notwendig, nicht hinreichend.
- Was sie verraet: JE EINZELFOTO liegt die Kante nur in 1 von 29 sehenden Fotos am Ausgleich (einzelfoto_beleg, Toleranz 0,06 m); die Stirnkante in 20 von 29.
  Eine Tiefenkante (Hinterkante der Stirnlaibung) liegt in jedem Einzelfoto-Ortho woanders; Mosaik und Mittelbild mischen die Fotos zu einer verschmierten Kante.
- Gegenproben ohne Gestalt-Rolle: dichte Wolke (nur Lage-Veto) zeigt die Laibung x 3,4..2,6 mit Weite 4,98-5,15 und Scheitel 6,95-6,98, keine Stufe auf 4,40/6,65;
  Logbuch 21.11. 15:50 'Wolke zeigt die Seitenwaende ueber 4 m Tiefe gleich (keine Stufe)'. Die Handmasse (V3: licht 4,32 / Scheitel 6,42; M-113602-001..004
  licht 4,63, Scheitel innen 6,93 gegen aussen 7,25) stammen aus EINEM Frontalfoto auf der Wandebene - Parallaxe der Hinterkante, keine Triangulation.
  ANNAHME: die frueheren Tests 'f00 echte Fase' (test_kette_1122c B, test_tor_gewaende_abschluss 2) stuetzen sich auf diese Handmasse; sie pruefen weiter nur
  ihre Teilregeln (ohne Einzelfoto-Beleg), Teil 7 unten entscheidet.

## Fix (generisch, alle Oeffnungen dieser Stufe)
- `gewaende_fotobeleg_ok`: die zweite Kante braucht ihre Formfamilie je Einzelfoto, gleiche Regel wie eine Laibungskante: >= FOTOS_MIN (3) Einzelfotos und
  >= FOTOS_MIN_ANTEIL (1/4) der sehenden (beide Schwellen schon registriert, keine neue Zahl). `gewaende_waehlen(..., einzel=)` rechnet einzelfoto_beleg
  nur fuer Kandidaten, die alle anderen Regeln bestehen; Ergebnis in `versatz.geprueft` (einzelfotos_belegt/sehen/einzelfoto_ok). Ohne Einzelfotos kein Gewaende.
- `bogen_gewaende.py`: Fehler des Wandbild-Vorschlags beim Steinring wird ausgegeben statt leerer Zeile 'Bogensteine: ' (still gescheitert).
- Test `tools/test_bogen_gewaende_parallel.py` Teil 7 (rot mit altem Code: 7a, 7c; 7b Gegenprobe 9 von 29 -> Gewaende bleibt). Teil 2 prueft nur die Parallel-Regel.
- Generalisierung im Lauf: von 12 Oeffnungen mit Gewaende-Kandidat aendert sich nur f00_wand_o0. f03_wand_o5 (Fenster, Gewaende 0,118) bleibt: 5 von 15 Einzelfotos.
  Synthetische Fase in test_oeffnungen_aus_kanten (0,25 m, Tiefe 0,28) bleibt: 4 von 4.

## Messung (Teilbau auf Kopie des eingefrorenen Stands kurz_20261211_022704, Stand stand_20261207_103053, Code bd0ad21a4)
- Nullprobe: alt neu gebaut = Lauf-STL md5-gleich (81c6d17d...), Finder alt = Lauf (132 Flecken, Summe 55,09).
- f00: 4,398 / 3,813 / 6,652 (Gewaende 0,404) -> 5,206 / 3,912 / 7,131, gestalt_quelle 20 von 29 sehenden Einzelfotos (`neu/s34.log`). f01 unveraendert 4,748/3,80/6,841.
- BAUWEISE (`tools/bauweise_bilanz.py` der Kopie): 63/66 -> 63/65. Tordurchfahrt f00 katalog -> vektor_fotomass; Element 'Bogensteine + Rahmenstufe u 0,24'
  (18 Fotos) entfaellt: der Bogensteinring liegt jetzt direkt am lichten Umriss und wird als Rahmenband gemessen (0,05..0,43 m, 19 von 24 Einzelfotos einig,
  22 Fugen); ausserhalb liegt kein zweiter Ring mehr (Wandbild 'Band nur 0,11 m breit').
- Finder gepaart (160 gleiche Kameras, Lineal = Code des Laufs, `finder_job.log`): Zone Nord-Bogen (x 1,8-4,6 / y 12,3-18,6 / z 3-8) 4 Flecken S 0,424 ->
  1 Fleck S 0,000 (nur bildfest). GESAMT 55,09 -> 59,61 (+4,52) - SCHLECHTER. Zerlegung:
  - +2,72 rest_rueckschritt x -4,39 y 12,4 z 2,15 (Ostwand INNEN der Durchfahrt), 1 Foto, abw 0,758: durch die breitere Oeffnung neu sichtbar; Innenform der
    Durchfahrt ist bekannt unbelegt (quellen_veto Innenform rot seit 1204b2). Restkarte zaehlt eine Zelle mit 1 Foto als Befund.
  - +1,34 fehlt_kante Nord z 25,6 (Eckquader): gleiche Quote/Flaeche/Fotos, nur 'flach' kippt (wolke_m -0,14 -> -0,15 an FLACH_M 0,15) -> Daempfung faellt weg.
  - Rest +0,46: Quaderraster/Feinrelief der Nordwand neu gekachelt (77 -> 83 Steine w02, Feinrelief 3,97 -> 5,55 m2), weitere rest_rueckschritt.
- Nachprobe Flecken (Liste kurz_20261210_230349, `nachprobe_job.log`): 39 abweichung 0,478 -> unbestimmt (keine Modellkante mehr im Kasten), 70 abweichung 0,204 ->
  unbestimmt, 71 passt 0,045 -> passt 0,100.
- Kanten-Tiefenprobe nah (Kasten x 2,4-4,0 / y 12,6-18,4 / z 3,0-7,6, Normale +x, gepaart): abweichung vorn+tief 12+19=31 -> 15+9=24; Median vorn 0,102 -> 0,120,
  tief 0,063 -> 0,100 (alle Modellkanten im Kasten, inkl. neu gekachelter Steine; Rauschband Median 0,126).
- Bestand-Tor (3 Fotos): oeffnung_bogen_f00 F1 0,480 (gleich) -> 0,684 (besser, Bestand 0,221); f01 0,582 -> 0,569 (beide besser als Bestand).
- Bilder (ROT Modellkanten, GRUEN triangulierte Fotokanten): [113142](nord_torbogen_1211/neben_eigen__IMG_20261106_113142.jpg),
  [050](nord_torbogen_1211/neben_commons_orig2__050.jpg) - vorher roter Ring in der dunklen Laibung, nachher Rot auf dem Fotobogen.

## Urteil
Zone und Bild besser, Bestand-Tor besser, GESAMT-Summe des Finders schlechter (+4,52). Nach Auftragsregel ('Zone UND Gesamt') NICHT einbaufertig;
die Ursache des Anstiegs ist benannt (2 Messartefakte = 4,06 + Relief-Neukachelung/Inneres neu sichtbar 0,46), keine Gestalt-Verschlechterung am Bogen.

## Offen
- Finder: FLACH_M ohne Band (1 cm kippt die Daempfung, +1,34); Restkarte-Zelle mit 1 Foto als rest_rueckschritt (+2,72) - beides Messrauschen-Klassen.
- Innenform der Durchfahrt (Ostwand innen) ungemessen; wird mit groesserer Oeffnung sichtbarer.
- Steinring-Element faellt weg (BAUWEISE-Nenner 66 -> 65): pruefen, ob das Rahmenband mit Fugen die Bogensteine voll abbildet (Vorsprung/Rahmenstufe).
