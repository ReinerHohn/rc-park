# PROOF: Beleg-Buch zu `modelle/SPEC_H0_TEIL_FUER_TEIL.md` (Skill `spec build`, ab 29.11.2026)

Je Schritt drei Beweisrunden: 1 Ausfuehrung (Befehl + woertliche Ausgabe), 2 Gegenprobe (Rot sehen, zuruecknehmen, Gruen), 3 unabhaengiger
Widerlegungsversuch (Lese-Agent ohne meine Begruendung). Status: belegt / offen / nicht belegbar. Keine Tabelle (Nutzerregel: keine breiten Tabellen).

## Schritt 1 - R1 Fundament eingefroren (+ E7 Teilbau verweigert)
Stand: `/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261129_032940` (Lauf 29.11. 03:29:40-05:57:18, eingefroren 08:25:46), Code main `e8ddec3d0`.

- **Runde 1 (Ausfuehrung, 29.11.)**: `for b in $(tools/py tools/bauteil_schleife.py liste | awk '/Stufen /{print $1}'); do tools/py tools/bauteil_schleife.py plan schwabentor-1122 $b --stand <stand>; echo "$b exit=$?"; done`
  Ausgabe woertlich: `galerie exit=0` · `vordach exit=0` · `uhr exit=0` · `tor exit=0` · `tor_durchfahrt exit=0` · `rundbogenfenster exit=0` · `laterne exit=0` ·
  `zeltdach_ueberstand exit=0` · `treppenturm exit=0` · `umgang exit=0` · `eckquader exit=0` · `linien exit=0` (12 von 12). In allen 12 Plaenen `"nachgezogen": {}`.
  Zusatz "mit allen Fixes": eigener Vergleich aller 79 Guard-Stufen (Gruppen kanten/fototor/fassaden/fenster/bauplan) eingefrorener Code-Stand gegen heute:
  `GLEICH bauplan_traufe_foto 61c007d6f943 beim Stufenstart (gesamtkette)` · `veraltet: 0`. Traufe-Fix de136bb24 kam 03:29:11 per Fast-forward nach main (reflog), Laufstart 03:29:40.
- **Runde 2 (Gegenprobe + E7)**: in `tools/netz_aus_dicht.py` (Stufe fassaden_netz, nicht teilbar) eine wirksame Zeile in `main()` eingebaut, dann `plan ... uhr`:
  `VERWEIGERT (TEILBAU - kein Ersatz fuer den vollen Lauf): eingefrorene Ausgaben VERALTET gegen den Code dieses Arbeitsbaums, Gruppe nicht teilbar - voller Lauf noetig: fassaden_netz [fassaden]: CODE-STAND 1f335758347b -> 4bacb8502c1d (netz_aus_dicht.py; geaendert: netz_aus_dicht.py) ...` · `exit=2`.
  Zurueckgenommen (Datei wieder unveraendert laut `git status`), `plan ... uhr` erneut: `exit=0`. Zweite Rot-Probe: alter Stand `stand_20261126_171426` -> `VERWEIGERT ... fassaden_netz [fassaden]: CODE-STAND da7d7c212f9a -> 1f335758347b ...` · `alter Stand exit=2`.
- **Runde 3 (Widerlegungsversuch, Lese-Agent, 20 Werkzeugaufrufe)**: Urteil woertlich "R1 nicht widerlegt". Seine Funde und meine Pruefung:
  - Guard sieht nur die Gruppen kanten/fototor/fassaden/fenster/bauplan (`tools/bauteil_schleife.py:48`, `:315`); 20 Stufen ohne Gruppe (z. B. `kanten_zusatz`, `k_zusatz`)
    und seiten/draehte/html/bauen bleiben ungeprueft. Am Stand ohne Folge (seit Laufstart nur viewer*/schnelltest/INDEX geaendert, Generator + objekt.json md5-gleich).
    VERWORFEN fuer R1 (Nachweis erfuellt), als Luecke fuer R13 vermerkt: nach Aenderung eines gruppenlosen Werkzeugs voller Lauf.
  - Tuer f04 hat keine eigene Familie und keine Zeile in `referenz_hand.json`; laeuft nur ueber das Zonen-Praefix `fenster_` der Familie rundbogenfenster (`:73-74`). OFFEN fuer R5/R9 (Tuer).
  - `zeltdach_ueberstand` hat `zonen=[]` (`:76`): Teilbau Dach/Traufe liefert kein Detailbild und "BESTAND: kein Urteil", obwohl `neben_details.json` die Zonen
    `dachflaeche` und `traufe` kennt. OFFEN fuer R4/R9 (Dach) - vor der ersten Dach-Runde beheben.
  - `lauf_rc=6` ohne Abbruch; nur `bauplan_oeffnungen_aussen` ok=False (keine Tiefenkarte f07), gehoert zu keiner Familie. Keine Luecke.
- **Ehrliche Grenzen**: Der eingefrorene volle Lauf endete mit `lauf_rc 6`; 22 Stufen rc != 0 (u. a. bauen 1, bestand_tor 5, freiraum_tor 7, tauschtest 5, bauplan_hoehen 2,
  bauplan_sweep_f02/f06/f07 4, mono_w02/w06 4). R1 verlangt nur "eingefroren + teilbar"; die roten Tore gehoeren zu R2/R3/R9/R10. `plan` ist eine Zusage des Guards, kein gelaufener Teilbau.
- **Status**: belegt (R1, E7). Folgepunkte aus Runde 3 stehen bei R4/R5/R9/R13.

## Schritt 2 - R2 Massstab geeicht (+ E2 Foto gegen Laser) - OFFEN
Zwischenstand 29.11., noch KEINE Beweisrunde gruen. Gemessen am eingefrorenen Stand 032940 (nichts geaendert):
- **Hoehen-Tor heute rot** (`audit/hoehe_gegen_dom1.json`, woertlich): `median_modell_minus_laser_m: 1.25` · `massstab_k: 0.9692` · `pixel: 62` · `bestanden: False` ·
  `trennung.art: konflikt_foto_laser` ("... Dach NICHT an den Laser schieben (DOM1 keine Gestalt)"). E2 ist damit erfuellt: Tor meldet den Konflikt, kein stilles Verschieben.
- **Massstab-Tor gruen** (`audit/massstab_hoehe.json`): `meldung: Massstab belegt: Traufe +0.5 %, Dach +0.3 % im Band; GPS-Grundriss +2.0 % (+-3.3 %) vertraeglich`.
  Aeltere unabhaengige Proben (Logbuch 21.11. 18:15): LoD2-Grundriss gegen Kette 0 %, Laternenkoerper Wolke 49,9 gegen DOM1 49,62, Wolkenpunkte der Dachflaeche auf der Laserlinie.
- **Eigener Profilschnitt** (volle Dachbreite in m quer d / quer n; Skript nur im Scratchpad, Werte woertlich):
  z 39,96: Laser 7,80/7,30 · Wolken-Aussenlage 9,16/8,95 · Kette 9,64/9,13 · V3 roh 7,55/6,96.
  z 40,96: Laser 6,50/6,10 · Wolke 7,76/7,31 · Kette 8,31/7,88 · V3 roh 6,37/5,87. V3 roh steht in einem anderen Rahmen (ICP 28.11.: s 1,035) - ausgerichtet ist V3 aehnlich breit wie die Kette.
- **Ursache der +1,24 m (Stand der Erkenntnis, ANNAHME bis zur Gegenprobe)**: kein Massstabsfehler, sondern Dachform. Die Foto-Dachflaeche (Polygonzug Traufring z 37,86 -> Knick
  t 0,344 / z 39,82 mit Streuung z 0,55 m -> Fuss z 45,91) steht waagrecht 0,5-0,8 m je Seite ausserhalb der Laser-Isolinie; auf 57 Grad sind das +0,8..1,2 m Hoehe.
  Im Bild `audit/neben_detail_dachflaeche.jpg` sitzt der Knick des Aufschieblings am Modell sichtbar hoeher als im Foto. Nicht belegt: ob Knickhoehe, Traufring oder beides falsch ist.
- **Gebaeudemass (O3)**: Nutzer 29.11.: "Beides" (veroeffentlichtes Mass suchen + Vor-Ort-Messung, Vor-Ort gewinnt). Netzsuche 29.11.: KEIN belastbares Mass gefunden
  (Hoehenangaben 63/65 m betreffen die Aufstockung 1901-1954, Grundriss/Durchfahrt/Zifferblatt nirgends). Vor-Ort-Messung der lichten Durchfahrtsbreite steht aus.
- **Status**: offen. Nachweis `HOEHEN-TOR ... bestanden` fehlt; Gebaeudemass fehlt (nicht belegbar ohne Nutzer vor Ort).

## Vorarbeit zu R3/R7 - Nachweisbefehl des Quellen-Waechters repariert (29.11.)
Fund beim Lesen: der Nachweisbefehl der Spec `python3 -I tools/quellen_waechter.py modelle/schwabentor-1122` (ORDNER statt objekt.json) ergab woertlich
`Quellen-Waechter: 0 Eintraege, 0 rot (Modus melden)` · `exit=0` - falsches Gruen, R3 und R7 waeren damit "belegt" gewesen. Klasse: Tor ohne Eingabe meldet bestanden.
- **Rot zuerst** (`tools/test_endmodell_tor.py` 4e/4f neu, vor dem Fix): `FEHLER 4e. Objekt-ORDNER statt objekt.json: gleiches Urteil (-1 geprueft, 0 rot; Datei 11/4)` ·
  `FEHLER 4f. nichts zu pruefen ... (rc 0: Quellen-Waechter: 0 Eintraege, 0 rot (Modus melden))` · `ERGEBNIS: 2 FEHLER` · `exit=1`.
- **Fix** `tools/quellen_waechter.py`: Ordner oder objekt.json als Argument; 0 gepruefte Eintraege -> `Quellen-Waechter NICHT GEPRUEFT ...`, rc 3 (in der Kette nicht in ok=(0,2,5) -> Fehler statt Gruen).
- **Gruen danach**: `ok 4e. ... (11 geprueft, 4 rot; Datei 11/4)` · `ok 4f. ... (rc 3: Quellen-Waechter NICHT GEPRUEFT ...)` · `ERGEBNIS: OK` · `exit=0`.
- **Ausgangswert R3/R7** (Nachweisbefehl jetzt richtig, Repo-Ordner und eingefrorener Stand gleich): `Quellen-Waechter: 141 Eintraege, 9 rot (Modus melden)`; darunter
  `elemente.json#2 Grundriss Teil 0 - Gestalt aus LoD2 ohne Fotomass` (R3), 7 x `Relief Fassade w00/w01/w02/w03/w05/w06/w07 ... Gestalt aus dichte Wolke` (R7) und
  `elemente.json#112 Dach als Schichtprofil ab z 37.0 m ... Gestalt aus dichte Wolke/LoD2/DOM1` (Dach; an den Dach-Agenten gemeldet). Die Spec nannte "5 rot" - gemessen sind 9.
- Mein Fehlaufruf hatte je eine 170-Byte-Datei `modelle/audit/quellen_waechter.json` im Repo und im eingefrorenen Stand angelegt; beide wieder entfernt (Stand unveraendert).
- **Status**: Werkzeugfix belegt in 2 Runden (Rot/Gruen); unabhaengiger Widerlegungsversuch folgt mit Schritt R3. Voller Schnelltest: laeuft nach Ende des fremden Teilbaus.

## Vorarbeit zu R12 - Ostseite (f02 = -y = Ost laut `objekt.json seiten_konvention`), nur gelesen, 29.11.
- **Abdeckung vorher** (`audit/seiten_luecken.json`, Lauf 1129a, woertlich): f00 `abdeckung 0.999`, f01 `0.999`, f03 `0.991`, f02 `abdeckung 0.395` ·
  `ohne_daten_m2 259.2` · `verdeckt_nachbar_m2 189.7` · `ohne_daten_frei_m2 73.8` · `zone_ohne_daten {'z_von': 17.72, 'z_bis': 23.87, 'm2': 53.8}` · `ungesehen []` · `teilweise [2]`.
  189,7 m2 der Ostwand liegen hinter dem Nachbarhaus (nie fotografierbar -> bleibt "nicht belegt"), 73,8 m2 sind frei, aber ohne Daten.
- **Bestand ausgereizt (D6)**: `seiten_luecken.json` `fotobestand 1189`, Nachholen `_rc 3 'kein messbarer Gewinn'` (Ergebnis vom 28.11. 19:24 weiterverwendet, Eingaben unveraendert).
- **Formstufe Ost rot**: Kettenbericht `bauplan_sweep_f02` rc 4: "Wandebene: haeufigste sichere Tiefe +2.40 m gegen die Fassadenebene (LoD2) ... 10 % der sicheren Zellen liegen auf
  der Wandtiefe (Tor >= 35 %) ... NICHT BELASTBAR". Ursache der +2,40 m nicht geklaert (ANNAHME: Nachbardach statt Turmwand) - offen fuer R12.
- **Fotoauftrag** liegt aus dem Kettenlauf vor: `modelle/schwabentor-1122/audit/foto_auftrag.{md,png,json}` (29.11. 05:57, 8 Standpunkte mit GPS/Richtung/Neigung/Skizze,
  Luecke "Ostseite ueber 29 m: 206 Punkte je m2 = 3,3 % der bestbelegten Wand"). Am 29.11. mit der Bitte um das Gebaeudemass (O3) an den Nutzer geschickt.
- Falscher Alarm vermieden: der `KeyError: 'dl_commons__000_...Württemberg...'` im Kettenbericht stammt aus Lauf 1122n (22.11.), nicht aus 1129a.
- **Status**: offen (keine Beweisrunde; Nachweis "Abdeckung nachher" braucht die neuen Fotos).

## Vorarbeit zu R10 - lose Teile (Agent a9f58, Zweig gemergt 5f20e866c, 29.11.)
- **Abnahme im Agenten-Worktree** (`/media/oem/scan/rc-park_tmp/agent_lose/abnahme_neu.log`, woertlich, von mir nachgelesen): `OK Wasserdicht (1=ja) 1.00 Soll 1..1` ·
  `OK Anzahl getrennte Koerper 1.00 Soll 1..1` · `GEAENDERT seit letztem Lauf: koerper 4.00->1.00` · `FAHNEN: 0 Dreiecke` · `ERGEBNIS: alle Pruefungen bestanden` -
  ABER `HOEHEN-TOR (DOM1) NICHT BESTANDEN` (+1,25 m, R2) und `ANSEHEN (Modell neben Foto): FEHLER` -> `ABNAHME schwabentor-1122 rc=3`. R10 verlangt "alle Pruefungen bestanden" mit rc 0: NICHT erfuellt.
- Rote Probe: `tools/test_linien_bauteile.py` (j)/(j2) (loses Band = 2 Koerper rot, danach gruen); auf main nach dem Merge `test_linien_bauteile: 0 Fehler`.
  Fuer die Splitter (Teile-Waechter in `kneifkanten_schliessen`) gibt es KEINEN roten Test - nur am echten Bau belegt.
- Neuer Befund des Agenten (nicht behoben): Relieftiefe w01 = Median des Wolken-Reliefs je Fotostein -> Wolke als Gestalt (R7).
- Gebaut auf dem eingefrorenen Stand 1129a, kein Kettenlauf; `wand_dicke_tor` nicht gefahren. **Status**: offen.

## R2 Nachtrag 29.11. - Gebaeudemass aus dem Verkehrszeichen (Idee Nutzer: "Ich habe doch dieses Verkehrsschild")
Werkzeug neu: `tools/normteil_massstab.py` (+ `tools/test_normteil_massstab.py`, im Schnelltest). Zeichen 267 an der Nordwand (Modell x 3,43 / y 19,15 / z 2,94 m).
- **Messung** (`modelle/schwabentor-1122/audit/normteil_massstab.json`, woertlich): `895 Fotos durchsucht, 432 rote Ellipsen in 252 Fotos` ·
  `NORMTEIL-MASSSTAB: rote Scheibe 0.5702 m (+- 0.0039, 16 Kameras, Blick [6.7, 58.6] Grad), Platte/Rot 1.066 (gemessen am Nahfoto ...) -> Platte 0.6079 m gegen Norm 600 mm: k 0.9871 +- 0.0093 -> vereinbar`.
  Je Kamera 0,5485 .. 0,5842 m (16 Werte, Scheibe 104..424 px); Platte/Rot je Nahfoto 1,066 / 1,055 / 1,066. Kontrollbild angesehen: der rueckprojizierte Kreis liegt in den scharfen Fotos auf dem Rand.
- **Lesart**: k = Norm / gemessen. 0,987 +- 0,009 heisst: kein Massstabsfehler nachweisbar (Rahmen hoechstens ~1 % zu gross). Der Laser-Faktor des Hoehen-Tors (k 0,969) liegt 1,9 Sigma daneben.
  Das stuetzt den Befund "Dachform, nicht Massstab".
- **Rote Probe** (synthetisch, `test_normteil_massstab.py`): `ok B ROTE PROBE Rahmen 4 % zu gross: k 0.9528 +- 0.0035 (Soll 0.9615), modell_zu_gross`; `ok A Rahmen richtig: ... k 0.9909 +- 0.0037, vereinbar`;
  `ok D nur 3 Kameras -> kein Urteil`. Das Werkzeug schaetzt k im Test 0,5-0,9 % zu klein (Farbrand sitzt aussen) - echtes k also eher 0,99-1,00.
- **Verworfene Laeufe (ehrlich)**: Lauf 1 und 2 liefen ins Zeitlimit (Rotfilter traf den Sandstein, 2 s je Foto). Lauf 3: Kreis sichtbar zu klein (0,4637 m, Klasse nicht eindeutig) -
  Ursache kleine/ferne Scheiben und Handyfotos mit schlechter Lage in der Anpassung; Fix: nur Scheiben >= 100 px messen, Farbton statt Saettigung (Folie ausgeblichen, S 95-116).
- **Grenzen**: ein Mass in 2,9 m Hoehe, waagrecht wie senkrecht in der Schildebene - es eicht den Rahmen am Sockel, nicht getrennt die Hoehe ueber 40 m (dafuer bleibt das Massstab-Tor Traufe/Dach).
  Randrest der Anpassung 5 cm (einzelne Halb-Ellipsen in 4 von 16 Fotos). Vor-Ort-Messung der Durchfahrt bleibt die staerkere Gegenprobe (Nutzer: "Beides").
- ~~Status R2: Massstab mit Gebaeudemass geeicht = belegt in 2 Runden~~ **ZURUECKGENOMMEN 29.11. nach Runde 3.**
- **Runde 3 (Widerlegungsversuch, Lese-Agent): "teilweise widerlegt".** Von mir nachgeprueft und bestaetigt:
  - Halb-Ellipsen: der weisse Querbalken teilt das Rot in zwei Haelften, `max(contourArea)` nahm in 6 von 16 Fotos nur eine Haelfte -> Durchmesser 2-5 % zu klein, Median nach unten gezogen.
    Saubere Kameras (113428/426/538/530/536/608): 0,5771 .. 0,5842 m, Median 0,5836 -> mit Platte/Rot 1,062-1,066 Platte ~0,62 m -> **k ~0,964-0,968** (Rahmen ~3,5 % zu GROSS), nahe am Laser-Faktor 0,9692.
  - Platte/Rot am Pixelprofil des scharfen Nahfotos nachgemessen: Rot endet bei r 368,5-370 px, Weiss bis 392-393 px -> 1,062 (weisser Rand ~17,5 mm). Bestaetigt.
  - 16 Kameras = 2 Aufnahmeserien (06.11.: 12 Fotos, Median 0,574; 23.11.: 4 Fotos, 0,557) - 3 % auseinander; Unsicherheit +-0,93 % war zu klein (MAD/sqrt 16 statt Serien).
  - d_m haengt an der Scheibengroesse in Pixeln (corr 0,68) - Randfehler eher ~6 px als 1 px. Kontrollbild (Kacheln 260 px) loest 1 % nicht auf.
  - Der synthetische Test hat diese Fehler nicht (sattes Rot, keine Teilung) - meine Folgerung "echtes k eher 0,99-1,00" trug nicht.
  - `massstab_hoehe.json` Traufe +0,5 % ist KEIN unabhaengiger Gegenbeleg (Rahmen an LoD2/DGM1 ausgerichtet).
- **Folge**: "kein Massstabsfehler" und "+1,25 m = Dachform" sind NICHT belegt. Offen stehen zwei Hypothesen: Rahmen ~3 % zu gross (Schild sauber + Laser) gegen Dachform
  (Laternenkoerper/Grundriss-Proben vom 21.11., GPS +2 %). Die Schild-Messung entscheidet auf +-3 % nichts. Entscheidend bleibt das Vor-Ort-Mass (Durchfahrt, O3).
- Werkzeug korrigiert (beide Rothaelften umhuellen, Teilscheiben verwerfen, Unsicherheit je Aufnahmeserie, < 2 Serien = kein Urteil), Neulauf laeuft. Rote Probe fuer die Halb-Ellipse fehlt noch im Test.
- **Neulauf mit korrigiertem Werkzeug 29.11. 11:19** (`/media/oem/rcdaten/tmp/schild_massstab_1129/lauf3.log`, `normteil_massstab_v2.json`, woertlich):
  `895 Fotos durchsucht, 34 rote Ellipsen in 22 Fotos` · `NORMTEIL-MASSSTAB OHNE URTEIL: nur 1 unabhaengige Aufnahmeserie(n) (261106: 7) - Unsicherheit nicht schaetzbar, Fotos von einem zweiten Tag/Geraet noetig`.
  Rote Scheibe 0,5828 m, 7 Kameras 0,5775 .. 0,5873 m (Scheibe 116..424 px; die Abhaengigkeit von der Pixelgroesse ist weg). Die Serie 23.11. faellt ganz heraus (Teilscheiben).
  Von Hand weitergerechnet (KEIN Urteil des Werkzeugs): x Platte/Rot 1,062 = 0,619 m gegen 600 mm -> k ~0,969 - gleich dem Laser-Faktor 0,9692. Das ist ein Hinweis auf "Rahmen ~3 % zu gross", kein Beleg (eine Serie).
  Zweite Serie = die 40 Fotos vom 29.11., sobald sie eingeordnet sind (Pod-Lauf) und das Schild darin >= 100 px gross ist.
- **Lauf 4 und 5 (29.11. 11:30/11:35, nach roter Probe F)**: Probe F deckte auf, dass ganz geteilte Scheiben in der SUCHSTUFE verloren gingen (darum fehlte die Serie 23.11.). Fix: Konturpaar ueber die Huelle.
  `lauf5.log` woertlich: `NORMTEIL-MASSSTAB: rote Scheibe 0.5804 m (+- 0.0001, 17 Kameras, Blick [6.7, 58.6] Grad), Platte/Rot 1.0661 (...4 Nahfotos) -> Platte 0.6187 m gegen Norm 600 mm: k 0.9697 +- 0.0093 -> modell_zu_gross`.
  Serien (`normteil_massstab_v4.json`): 261106 n 13 -> 0,5803 m; 261123 n 4 -> 0,5805 m (0,03 % auseinander; vorher 3 %). Je Kamera 0,5761 .. 0,5893 m.
  Lauf 4 meldete mit denselben Zahlen noch `k 0.9697 +- 0.0399 -> vereinbar`: EIN unscharfes Nahfoto (c0cc38c9: Platte/Rot 1,149, eigene Streuung 0,056 gegen 0,003-0,013) blaehte die Standardabweichung;
  jetzt 1,4826 x MAD ab 3 Nahfotos (passend zum Median als Wert). Anteile der Unsicherheit: Randlage 1 px / 178 px = 0,56 %, Nahfotos 0,77 %.
- **Grenzen von Lauf 5 (ehrlich)**: Abweichung 3,03 % bei Grenze 3 Sigma = 2,8 % - knapp. Die Randlage ist mit 1 px angesetzt (ANNAHME aus dem synthetischen Test); bei 2 px waere das Urteil wieder 'vereinbar'.
  Ein Widerlegungsversuch (Runde 3) gegen Lauf 5 steht aus. Unabhaengiger Gleichlauf: Laser-Faktor Hoehen-Tor 0,9692.
- **WIDERSPRUCH 29.11. 11:50 (Dach-Agent a2cef06, Bericht; Zahlen von mir noch NICHT nachgelesen)**: gegen einen Massstabsfehler von 3 % spricht: dichte Wolke und Fotozug liegen im selben Rahmen,
  das Wolkendach steht aber nur +0,12 .. +0,36 m ueber dem Laser (bei 3,5 % waeren es ~1,3 m); Laternenkoerper 21.11. +0,6 %. Der Fotozug des Dachs = Laserform + 1,20 m (Rest 0,05 m rms).
  Die Fotos lehnen die Laserlage in allen Kameragruppen ab (Restfehler 0,133 -> 0,513). Schild (k 0,970, in 2,9 m Hoehe an der Nordwand) und Dach-Befund passen so nicht zusammen.
  Folge: KEINE Massstabskorrektur im Kettenlauf vom 29.11. Entscheidung nur durch das Vor-Ort-Mass der Durchfahrt (O3) oder eine vom Laser unabhaengige triangulierte Dachkante.
- **Status R2**: OFFEN, zwei widerspruechliche Belege; Schild allein: Tendenz "Rahmen ~3 % zu gross" (Schild 2 Serien k 0,970 + Laser 0,969). Belegt erst mit Runde 3 oder dem Vor-Ort-Mass der Durchfahrt.

## R12 Nachtrag 29.11. - neue Fotos des Nutzers (noch NICHT eingeordnet)
- 40 Originale `IMG_20261129_100204 .. 102339` per USB vom Handy nach `/media/oem/rcdaten/schwabentor_fotos_nutzer_20261129/original` (151 MB), `mit GPS: 40 von 40`.
  Die zuvor per App hochgeladenen 46 Dateien hatten einen leeren GPS-Block (Standort beim Teilen entfernt) - nur Notkopie, nicht verwenden.
- Standpunkt-Pruefung `tools/foto_auftrag_skizze.py --pruefen audit/foto_auftrag.json` (woertlich): `ERFÜLLT Standpunkt 6 (Foto 1 von 1, Ostseite über dem Nachbardach), 2.5 m vom Soll`;
  sonst `PASST NICHT`, naechste Treffer Standpunkt 1 `8 m daneben`, Standpunkt 6 `6 m daneben` (7 Fotos), Standpunkt 5 `13 m daneben`; Standpunkte 2, 3, 4, 7, 8 (74-114 m entfernt) fehlen.
  Nicht im Auftrag, aber inhaltlich wertvoll (angesehen): 15 Fotos vom Schlossberg von oben (Dach, Umgang unter der Traufe, Ostseite ueber dem Nachbardach).
- Offen: Einordnen ins SfM-Netz (Rechenlauf), danach Abdeckung f02 nachher. Erfolg zaehlt erst als "in der Formstufe gelesen", nicht als "eingeordnet".

## R12 Nachtrag 29.11. 11:45 - 40 Fotos eingeordnet (Pod-Agent ae82619, von mir nachgeprueft)
- Selbst gelesen: `zusatz_20261129_pod/lg/registrierung.json` `"registriert": 36, "von": 40`, `reproj_median_px 1.333`; gefiltertes Netz `lg/sparse_handy/0` = 939 Bilder, davon 36 vom 29.11.,
  die vier ausgeschlossenen (100945 nicht eingeordnet; 100947, 101101, 101103 unmoegliche Lage, z -2 / -14 / -15 m) sind NICHT darin. Lageskizze angesehen (`/media/oem/rcdaten/tmp/pod_fotos_1129/bilder_bericht/lageskizze.png`).
- Pod `c74a9c7x4s5hju` geloescht: `list-pods` leer; Guthaben 33,3377 -> 32,9067 USD = 0,43 USD (28 min). SIFT allein 39/40 = Hybrid 39/40: die GPU brachte hier KEINEN Mehrwert, nur Zeit (lokal war der Rechenplatz belegt).
- Angemeldet: `objekt.json zusatzfotos` dritte Zeile. NICHT belegt: Nutzung in der Formstufe (Zaehlung nach dem naechsten Kettenlauf, f02 gegen abdeckung 0,395 / 73,8 m2). GPS des Handys: Median 6,8 m bei frischem Fix, bis 38 m daneben - als Lagebeleg nur grob.
- Offen: Bruecke hat im Hauptnetz keine Punkte; Treppe/Unterdurchgang 0 Fotos.
- **R2 ENTSCHIEDEN 30.11.2026 (Nutzer)**: Massstab = Verkehrsschild (Lauf 5, k 0,9697 +- 0,0093, 2 Serien 0,03 % auseinander) + Laser 0,9692 unabhaengig gleich. Vor-Ort-Mass ist KEINE Bedingung mehr. Einwand "Wolkendach nur +0,12..0,36 m ueber Laser" (Dach-Agent 29.11.) wird einmal nachgeprueft, nicht als Blockade. Erzwungen: CLAUDE.md-Zeile MASSSTAB + Stop-Hook massstab_waechter.py.
