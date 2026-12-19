# Abweichungs-Wahl: "Was ist hier falsch?" je Finder-Fleck (16.12.2026, Planschritt P-N)

Methodenregel Hybrid: erst die Automatik (Abweichungsfinder), dann die Klick-Wahl des Nutzers. Das Werkzeug ist allgemein und hat keinen Sonderfall je Bauteil.

## Werkzeuge
- `tools/abweichung_klickseite.py`: zeigt je Finder-Fleck (aus `finder/liste/abweichungen.json`) EIN Bildpaar aus derselben SfM-Kamera. Links ist das Foto, rechts das Modell (Strahl-Render des Lauf-STL, gleicher Ausschnitt). Der Fleck ist gelb umrandet. Fotos kommen nur aus `befund.fotos` (dort hat der Finder den Fleck gemessen); der ganze Kasten muss im Bild sein, die groesste Abbildung kommt zuerst.
  Seit v2 (16.12.) hakt der Nutzer je Stelle eine oder mehrere Klassen an: gespiegelt, fehlt, erfunden, form, lage. Fuer jede dieser Fehlerklassen setzt er einen eigenen Tipp; das Kreuz traegt Nummer und Farbe der Klasse und erscheint in beiden Bildern.
  Diese Klassen schliessen alle anderen aus: ok ("Modell ist richtig"), paar_passt_nicht ("Bildpaar passt nicht") und unklar. Je Stelle gibt es ein freiwilliges Notizfeld.
  Export `abweichung_wahl_v2`: je Klasse eine Zeile in `wahlen` (mit foto_sha256/kamera_sha256 des Klicks), dazu `notizen` {fleck: text}. Der Leser versteht weiterhin `abweichung_wahl_v1` (eine Klasse je Stelle, keine Notizen).
- `tools/klick_buendel.py bauen` buendelt mehrere Seiten zu einer; `lesen` versteht jetzt auch `abweichung_wahl_v1` (Manifest `abweichung_klick_manifest_v1` mit `--manifest`).
- `tools/abweichung_wahl.py lesen` -> `modelle/<obj>/wahlen/abweichung_wahl.json` (versioniert, `tools/nutzer_wahl.py`, MM83 ohne Umgebungsvariable). Je Wahl: Klasse, Fleck-Kasten, Klickpixel und Sehstrahl (C, d).
- `tools/abweichung_wahl.py stufe` = Kettenstufe `bauplan_abweichung_wahl` (gesamtkette, neben `bauplan_peil_anker`). Sie liest nur und schreibt `audit/abweichung_wahl.json`, ohne ein Modell zu aendern.
  Arbeitsliste: gespiegelt -> `orientierung_pruefen` (Rueckprojektion, Kanten direkt gegen gespiegelt), erfunden -> `nicht_bauen` (`erfunden_veto(D, punkt)`), fehlt -> Bau aus Fotokanten/Fotoauftrag, form -> Formwahl/bauteil-runde, lage -> Peil-Anker laengs des Klick-Sehstrahls, ok -> Finder-Fehlalarm (Skill fehlersucher-luecke).
  Seit v2 stehen ok und paar_passt_nicht als **Finder-Befunde** in einem eigenen Feld `finder_befunde`, nicht in der Modell-Arbeitsliste. paar_passt_nicht bedeutet: Foto und Modell zeigen nicht dasselbe (andere Ansicht, anderes Teil, unscharf). Daraus folgt der Auftrag `finder_paar_pruefen`: Finder-Ausschnitt und Kamerapaarung pruefen (Kamera-Pose, rahmen_verschiebung, fotos_waehlen) und ein besseres Foto-Paar waehlen. Das Modell wird dabei nicht geaendert.
  Notizen werden jeder Arbeitslisten-Zeile der Stelle als `notiz` beigelegt (`notiz_ist`: "Beilage, nie Gestalt"). Notizen ohne Klasse landen in `notizen_ohne_klasse`.
  Eine neue Wahl am selben Ort (< ORT_GLEICH_M) ersetzt alle alten Klassen dieser Stelle. Die alte Notiz ersetzt nur eine neue Notiz derselben Stelle (seit 16.12., export_0805).
- Test `tools/test_abweichung_wahl.py` (im Schnelltest). Er liest auch den echten v1-Probeexport (`tools/testdaten/abweichung_wahl_v1_export_0734.json` + Manifest-Auszug `abweichung_manifest_kurz1216_s1.json`) und prueft die Hashes.

## Aufruf
```
tools/py tools/abweichung_klickseite.py --finder <lauf>/finder/liste/abweichungen.json --objekt <lauf>/repo/modelle/<obj>/objekt.json \
   --stl <lauf>/repo/modelle/stl/<obj>_1-87.stl --max 24 --seiten Innen --aus_ordner <rcdaten/tmp oder scratchpad>
tools/py tools/klick_buendel.py bauen --teil "Stellen 1-8=<...>/abweichung_1.html" ... --aus sammlung.html
tools/py tools/abweichung_wahl.py lesen export.json --manifest <...>/abweichung_manifest.json --od modelle/<obj>
```
Seiten mit Fotos gehoeren nie ins Repo.

## Erste Sammlung (kurz_20261216_004625)
96 von 126 Flecken lassen sich anklicken. 28 Flecken stehen auf 4 Seiten (Top 24 nach Schwere + alle "Innen"), gebuendelt 1,8 MB.
Innen-Flecken 41 und 46 zeigen die Durchfahrt-Innenwand: Im Foto ist ein Stufenprofil zu sehen, das Modell ist dort glatt. Fleck 82 (Strassenbahn) und Fleck 71 (Geaest) sind Fremdobjekte und gute Kandidaten fuer "Modell ok", also Finder-Fehlalarme.

## Finder-Luecken (Pflichtbeispiele)
- **Zifferblatt-Mitte (Foto IMG_20261128_113957)**: Der Finder fuehrt dort keinen Fleck.
  Ursache 1: Das Foto ist keine Finder-Kamera. `fotokanten_tor.kameras_waehlen` verwirft 512 von 964 Kameras ohne `sfm_guete.klasse` (alle Handy-Zusatzfotos 26./28./29.11.). Die Eingabezaehlung meldet das ROT (53 %), der Lauf geht trotzdem weiter.
  Ursache 2: Die Uhr-Elemente (Finder 113/114) sind "ungeprueft", weil die Zonenableitung keinen Hoehenbereich hat. Damit gibt es keine Messzone.
- **Durchfahrt-Gegenwand f01**: Element "Tordurchfahrt Fassade f01" (Finder 110) ist aus demselben Grund (kein Hoehenbereich) "ungeprueft". Gefuehrt werden nur Innen-Flecken an den Wangen (41, 46, 24, 82), und die stammen aus Commons- und Videofotos.

## Erste Wahl uebernommen (16.12.2026, Probeklick)
Der Probe-Export `export_0734.json` (v1, Seite e2179fb16db1, Stellen 1-8) wurde unveraendert ueber `abweichung_wahl.py lesen` uebernommen und liegt in `modelle/schwabentor-1122/wahlen/abweichung_wahl.json`.
Er enthaelt 6 Wahlen: gespiegelt 2 und 3, fehlt 6, 7 und 8, ok 5. Offen sind die Stellen 1 und 4. Die Hashes stimmen mit dem Manifest und mit den Fotos ueberein (Stufe mit `--fotos <Haupt-Checkout>/daten/schwabentor-1122/fotos` gruen).
Die v2-Seite derselben 8 Stellen hat dieselbe seite_id (e2179fb16db1), weil die Fotos gleich sind. Neue Klicks auf ihr passen deshalb zum selben Manifest.

## Zweite Wahl (export_0748, v2) und Teil-Uebernahme (16.12.2026)
Der v2-Export `export_0748.json` brach zuerst ganz ab ("Fleck 6/8: Klasse fehlt ohne Tipp"), alle Wahlen waren verloren.
- Ursache Seite: `offen` enthielt nur Stellen ganz ohne Klasse. Eine Stelle mit Fehlerklasse, aber ohne Tipp, stand weder in `offen` noch wurde sie gemeldet, also "offen: []". Die Seite speichert nichts (kein localStorage), ein Tipp kann also nicht durch Neuladen verloren gehen: Es wurde schlicht nicht getippt, und die Seite liess das Kopieren ohne Warnung zu.
- Fix Seite: Der Export hat jetzt das Feld `ohne_tipp` [{fleck, klassen}], und solche Stellen stehen auch in `offen`. Die Stand-Zeile nennt "noch ohne Tipp: Stelle ...", die Stelle bekommt einen roten Rahmen, und "Text kopieren" warnt und springt zur ersten offenen Stelle.
- Fix Leser: Nur bei Format- oder seite_id-Fehlern wird alles verworfen (rc 2). Eine ungueltige Stelle wird einzeln zurueckgewiesen und laut gemeldet (`ABWEICHUNG-WAHL ABGELEHNT Fleck N ... bitte erneut tippen`). Sie steht in `abgelehnt` und `offen`, ihre Notiz bleibt erhalten (Stufe: `notizen_ohne_klasse`). Alle gueltigen Wahlen werden uebernommen (rc 4 = RC_TEILWEISE). Die alte Wahl derselben Stelle wird nicht weiterverwendet (`alte_wahl_entfernt`, ohne Pixel).
- Ortsgleichheit: Im gleichen Lauf zaehlt die gleiche Fleck-id. Fleck 2 und 6 liegen 0,8 m auseinander, das ist weniger als ORT_GLEICH_M; die alte Abstandsregel haette sie vermischt. Nur bei einem anderen Lauf gilt der Abstand.
- Uebernommen: 7 Wahlen (1 ok, 2 gespiegelt, 3 fehlt + gespiegelt, 4 lage, 5 ok, 7 fehlt) und 6 Notizen (1, 2, 5, 6, 7, 8). Zurueckgewiesen: Stellen 6 und 8 (fehlt ohne Tipp), sie sind offen. Die v1-Wahlen an 6 und 8 sind entfernt.

## Dritte Wahl (export_0805) und Seite v3 (16.12.2026)
Leserfehler beim Dazulegen von `export_0805.json` (Seite ohne Gedaechtnis, `offen` [1..7], `notizen` {}):
- `offen` wurde aus dem Export uebernommen (vereinigt mit dem alten Stand). Ergebnis war [1..7], obwohl 1-5 und 7 gueltige Wahlen hatten und 8 neu uebernommen war.
  Fix: `offen` wird nie aus dem Export gelesen. Es wird neu berechnet als die Manifest-Stellen ohne gueltige Wahl (alte und neue, gleicher Ort; `unklar` zaehlt als offen). Feld `offen_quelle` nennt das.
- Die Notizen 6 und 8 gingen verloren, weil jede neu beurteilte oder abgelehnte Stelle ihre alte Notiz mitriss.
  Fix: Eine alte Notiz wird nur durch eine neue Notiz derselben Stelle ersetzt. Loeschen geht nur durch neuen Text.
- Die versionierte Wahl ist mit dem heutigen Leser neu eingelesen (Stand vor 0805 + export_0805, beide in `tools/testdaten`). Ergebnis: offen [6], Stelle 8 "fehlt" uebernommen, nur Stelle 6 abgelehnt, Notizen 1, 2, 5, 6, 7 und 8 erhalten.
  Test L in `tools/test_abweichung_wahl.py` war vorher rot.

Seite v3 (Format `abweichung_wahl_v3`; der Leser versteht weiterhin v1 und v2):
- **Tipp zuerst**: Ein Tipp ins Foto oder ins Modell oeffnet sofort das Menue "Was ist das?" mit den 5 Fehlerklassen (grosse Tasten, Handy). Jeder Tipp ist eine Markierung mit Klasse. Dieselbe Klasse darf an mehreren Orten einer Stelle stehen; nur identische Marken sind doppelt. Das ersetzt "Klasse haken -> Kreuz-Nummer waehlen -> tippen".
  "Modell ist richtig", "Bildpaar passt nicht" und "Kann ich nicht erkennen" bleiben eigene Tasten ohne Tipp und loeschen nach Rueckfrage die Markierungen der Stelle.
- **Zeichnen**: Mit dem Modus "Strich" oder "Rahmen" ueber den Bildern zeichnet der Finger einen Strich oder zieht einen Rahmen. Im Export steht `strich` [[u, v], ...] (hoechstens 64 Punkte) oder `rahmen` [u0, v0, u1, v1], beides in Originalpixeln.
  Der Leser rechnet den Peilpunkt selbst nach (`marke_punkt`: Strich = laengengewichteter Schwerpunkt, Rahmen = Mitte) und legt die Form als Beilage bei (`form_ist`, nie Gestalt). Eine Form ausserhalb des Ausschnitts, ein kaputter Strich, Strich und Rahmen zugleich oder mehr als STRICH_MAX Punkte werden fuer die Stelle abgelehnt.
  Im Modus "Tippen" bleibt das Scrollen ueber den Bildern moeglich. Nur in den Zeichenmodi sperrt die Seite die Touch-Gesten der Stelle.
- **Gemerkt**: Der Zustand liegt in localStorage unter dem Schluessel `abweichung_wahl:<seite_id>` und bleibt beim Neuladen oder Zurueckkehren erhalten. Die Stand-Zeile zeigt "gemerkt HH:MM"; sperrt der Browser den Speicher, wird sie rot.
  Der Export enthaelt immer alle Stellen der Seite (`alle_stellen`: true). Eine Taste loescht alle Eingaben der Seite.
- Probe (Firefox headless, Touch ueber WebDriver BiDi, Skript im Scratchpad): Tipp -> Menue offen, Strich und Rahmen -> Menue, nach Neuladen identische Wahlen, Export -> `abweichung_wahl.py lesen` rc 0 (offen [6], Strich/Rahmen als Beilage).

## Wirkung der Klassen (16.12.2026, Planschritt F0, KET184 "Arbeitsliste ohne Abnehmer")
Die Stufe `bauplan_abweichung_wahl` schreibt nicht mehr nur eine Liste. Sie misst jetzt selbst und legt drei neue Felder in `audit/abweichung_wahl.json` an (Format `abweichung_wahl_arbeitsliste_v3`):
- **gespiegelt -> `orientierung` + `befunde_baustein`**. `orientierung_messen` legt Modellkanten und Fotokanten in vier Lagen uebereinander: direkt, links-rechts, oben-unten und 180 Grad.
  - Gemessen wird im Fleck-Kasten am STL der Stufe 'bauen' (`--stl`), mit bis zu 12 Fotos aus Klickfoto, festem Finder-Fotosatz und Finder-Fotos.
  - Der Vergleich laeuft gepaart je Foto und richtungstreu (8 Richtungsklassen wie im Finder).
  - Gewertet werden nur die **eigenen Kanten** jeder Lage, also die Kanten, die sich bei der Spiegelung verschieben. Waagerechte und senkrechte Wandkanten sind unter Spiegelung fast gleich und taugen deshalb nicht als Beleg.
  - Die Toleranz ist das Rauschband `band.kasten_versatz_m` (0,128 m aus `tools/tiefenprobe_rauschen.json`), in die Fleck-Tiefe projiziert.
  - Fotokanten zaehlen nur als Kantenzug ab 40 px.
  - Ein Foto, dessen Kanten schon per Zufall mehr als 50 % der Maske treffen (`ORIENT_ZUFALL_MAX`), gilt als unbestimmt.
  - **Gegenprobe im selben Lauf:** Derselbe Fotoausschnitt wird gespiegelt und muss als diese Lage erkannt werden. Sonst heisst die Lage `unempfindlich`.
  - Urteil je Stelle:
    - `gespiegelt`: mindestens 3 Fotos, mindestens 2/3 der messbaren Fotos um mindestens 0,1 besser, Median mindestens 0,1. Dann entsteht ein Befund fuer den Baustein (Name vor `_f<nr>`/`_z<hoehe>`) mit Foto-Beleg.
    - `ok`: Alle drei Lagen sind empfindlich, aber keine ist besser.
    - `unempfindlich`: Das Messgeraet sieht die Spiegelung hier nicht. Die Wahl bleibt bestehen.
    - `unbestimmt`: weniger als 3 messbare Fotos.
    - `nicht_gemessen`: kein STL. Das wird laut gemeldet.
  - Bild "Foto | Modell | Lage" mit `--bilder` (in der Kette `<daten>/abweichung_wahl`).
- **ok -> `finder_fehlalarme`**. Je Fehlalarm steht dort eine Ursache: malerei, vegetation, fremdobjekt, nachbarbau oder unbekannt. Die Quellen haben diese Rangfolge:
  1. `finder_beleg`: `abweichungsfinder.bild_klasse` oder Stoerer in `foto_klassen`.
  2. `nutzer_notiz`: Stichwort aus `NOTIZ_URSACHE`.
  3. `finder_verdacht`: Die Malerei-Probe findet die Mehrheit der Punkte eben in der Wand, bleibt aber unter `FARB_ANTEIL`.

  Eine Finder-Liste mit einer anderen `stl_sha1` als die Wahl gilt nicht als Beleg (Vermerk). Diese Liste ist die Eingabe fuer Planschritt F1.
- **Klasse ohne Tipp** wird nicht mehr zurueckgewiesen. Die Wahl bleibt mit `ort=fleckmitte` erhalten; `ort_annahme` erklaert die ANNAHME: nur Ort, nie Gestalt, kein Sehstrahl. Der Leser meldet das laut mit `ORT=FLECKMITTE`.
  Auch `ohne_tipp` der Seite v2 erzeugt solche Wahlen. Ein spaeterer Tipp ersetzt die Wahl.
  Die versionierte Wahl ist neu eingelesen (0748 neu, dann 0805): offen [], abgelehnt leer, Stelle 6 = fehlt@fleckmitte + form mit Tipp.

Messung am Lauf kurz_20261216_004625 (Bilder `/media/oem/rcdaten/tmp/f0_orientierung_1216/orientierung_fleck{2,3}.jpg`):
- **Stelle 2** (vorbau_f00, Nutzer: "gespiegelt"): `unempfindlich`. Messbar waren 6 von 12 Fotos, keine Lage ist besser, und die Gegenprobe besteht in keiner Lage.
  Modell und Foto passen im Kasten in keiner Lage; im Bild commons_orig2__087 liegt die Galerie seitlich versetzt.
  Die Strebenrichtung (Notiz "von unten statt von oben") ist ein Teil unterhalb bzw. innerhalb des Kastens, den die Kasten-Spiegelung nicht trennt. Sie gehoert zu F2 (eigene Messung der Strebe).
- **Stelle 3** (laterne, Nutzer: "fehlt + gespiegelt"): `ok`. In allen drei Lagen passt direkt besser: Median -0,36 (links-rechts), -0,49 (oben-unten), -0,30 (180 Grad).
  Die Gegenprobe besteht jeweils mit 3/4 Fotos. Die Messung stuetzt die Wahl "gespiegelt" also nicht. Die Fehler an der Laterne sind Form und Fehlen (F3).
- Fehlalarme: Stelle 1 = malerei (finder_verdacht, anteil_eben 0,74 < 0,8), Stelle 5 = vegetation (Nutzernotiz "Der Baum stoert").

## Zonen-Stellen (16.12.2026, KET195/196, Planschritt P-N)
- Luecke: die Seite zeigte nur Finder-Flecken (`befunde`). Messzonen mit Befund (`abdeckung`, urteil BEFUND, z. B. uhr_f01 1 Befund, tordurchfahrt_f01 7 Befunde)
  waren nie eine Stelle - Uhr-Zifferblatt-Mitte und Durchfahrt-Gegenwand konnte der Nutzer nicht als Bauteil beurteilen.
- Jetzt: jede verortete Messzone mit Befund = eigene Stelle `zone:<element>` (`stelle_art` zone; Flecken `stelle_art` fleck), eigene Seiten
  `<praefix>_zonen_N.html` ("Stimmt dieses Bauteil?"). Fleck-Seiten unveraendert (gleiche seite_id, alte Exporte/Wahl-Datei gueltig).
  Grundriss-Scheiben (`lage`) ohne Stelle, mit Grund im Manifest (`ohne_seite`).
- Zonen-Kasten: Finder schreibt ab jetzt `abdeckung[].kasten` + `normale` (`abweichungsfinder.zone_kasten`). Aeltere Listen: dieselbe Ableitung
  (`endmodell_tor.zonen_ableiten`, Rahmen-Versatz aus allen Zonenmitten, Streuung <= 0,05 m), sonst ANNAHME-Ersatz aus Zonenmitte/-hoehe + Befund-Kaesten.
- Foto: aus den Finder-Fotos der Zonen-Befunde, groesste Abbildung x |cos| zur Wandnormale (frontal vor schraeg); Zone gelb, ihre Befunde orange.
- Leser: `stelle_art` in Wahl und Arbeitsliste (Zone: `element`, `zone_befunde`), Widerspruch Export/Manifest = Stelle abgelehnt, `offen` fuehrt Zonen als Text.
- Test: `tools/test_abweichung_wahl.py` Abschnitt Z. Probe auf ket195_196: 21 Zonen-Stellen, 7 Scheiben ohne Stelle.

## P-N 16.12.2026: Abnehmer der Zonen-Stellen

`abweichung_wahl.zonen_pruefauftraege` macht aus jeder Zonen-Wahl (stelle_art zone, Klasse fehlt/form/lage/gespiegelt/erfunden) einen Pruefauftrag je Messzone (Bauteil-ids aus zone_befunde, Klickfotos als Beleg, nie Gestalt) -> `audit/abweichung_wahl.json` Feld `zonen_pruefauftraege`. `endmodell_tor.wahl_anhaengen` haengt ihn an die gleichnamige Zone: Zone BELEGT + Nutzerfehler = WIDERSPRUCH (Luecke im Tor), Auftrag ohne Zone = laut. Test `tools/test_wahl_messzone.py`.

## 19.12.2026 (Zweig fenster-lage-1219): Wirkung der Klasse 'lage'

Der Pruefauftrag `zone_lage` stand nur als Text da; die Wahl zone:fenster_f00_u22_z235-254 'lage' (Befund 35, 16.12.) blieb auf der Arbeitsliste, egal ob das Modell inzwischen stimmt.
Jetzt `lage_messen`: Modellkanten gegen Fotokanten im Wahl-Kasten, je Foto ueber ein 3D-Versatzgitter (+-0,24 m, Schritt 0,04 m; Bildversatz = Jacobi der Projektion x Versatz), richtungstreu, gepaart ueber >= 3 Fotos (`lage_urteil`: verschoben nur bei |Versatz| > 0,05 m UND >= 2/3 der Fotos um >= 0,10 besser). Gegenprobe mit bekannter Dosis (Foto 0,12 m quer verschoben muss wiedergefunden werden), sonst 'unempfindlich'. Ergebnis im Feld `lage` und als `messung` an der Arbeitslisten-Zeile; 'verschoben' -> `befunde_lage` fuer den Baustein (nur Ort + Versatz, nie Gestalt).
Zusaetzlich: fehlt `bestand/finder_fotosatz.json` (Kurzketten-Repo 092236!), bekamen Orientierung und Lage je Wahl nur das Klickfoto (still 'unbestimmt'); jetzt laut + alle SfM-'gut'-Kameras als Kandidaten, Kameras ohne Sicht auf die Kastenmitte (Modell davor) werden gezaehlt verworfen.
Messung 092236: zone:fenster_f00_u22 'ok' (bester Versatz [-0,08, 0,08, 0] m nur in 7/12 Fotos klar besser, Gegenprobe empfindlich). Test `tools/test_wahl_lage_messen.py`.
