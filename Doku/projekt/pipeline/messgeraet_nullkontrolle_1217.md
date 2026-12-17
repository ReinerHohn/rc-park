# Messgerät eingefroren + Nullkontrolle Finder 6d876e0a4b0c (17.12.2026, Plan P0-C)

← [pipeline.md](../pipeline.md) · Befunde KET73, WER162, KET195 · Synonyme: Nullpaar, Rauschband, Messgerät-Wechsel, Kamera-Pool, Pool-Hash, STL unverändert

## Frage
Wie groß muss ein Unterschied der Finder-Messung sein, damit er echt ist? Vorher gab es kein Rauschband für den aktuellen Finder
(das alte Band gehörte zu Finder 8c12d061a040 vom 06.12.). Finder-Code und Kamera-Pool wechselten zwischen den Kurzläufen,
und `tools/kurzkette.py` meldete das nur als Hinweis („FINDER-CODE GEWECHSELT“).

## Messung
- STL: `kurz_20261217_164222` (`stl_sha1 f456c650b321959b`). Finder 6d876e0a4b0c (Repo-Kopie des Kurzlaufs), fester Fotosatz mit 176 Kameras aus int1217x/1217r, ohne Kantenbeleg.
- Aufruf: `tools/abweichung_rauschen.py kurzlauf --lauf <kurz_...> --aus /media/oem/rcdaten/tmp/nullkontrolle_1217` als Job (GPU 1800, RAM 7500). Der Finder-Befehl wird wörtlich aus `kurzkette.log` übernommen.
- Läufe:
  - A ist die Finder-Liste des Kurzlaufs. Sie wird nur gelesen.
  - W ist derselbe Befehl neu gerechnet, mit frischen Seg- und Himmelmasken.
  - W0 ist die unabhängige Kurzkette `kurz_20261217_135150`. Sie hat dasselbe STL, wurde aber mit anderem Code gebaut.
  - D1 und D2 nutzen den Fotosatz ohne 5 Fotos (Seed 1 bzw. 2).
- Für jedes Paar A~X gibt es einen gepaarten Bootstrap (numpy, 4000 Ziehungen):
  - Restwert je Foto auf den gemeinsamen Fotos.
  - Schwere-Summe: Jede Fleck-Schwere wird gleichmäßig auf die Fotos dieses Flecks verteilt (ANNAHME), dann werden Fotos mit Zurücklegen gezogen.

## Ergebnis (Bezug: A hat Summe Schwere 52,22, 93 Flecken, 154 gemessene Fotos, mittlerer Restwert 0,377 m)
- **Gleicher Fotosatz (W, W0): alles exakt 0.** Restwert je Foto: 0 m auf 171 Fotos. Summe Schwere 0, Restkarte 0 m², 95-%-KI [0, 0]. Der Finder ist deterministisch, das Messgerät rauscht nicht.
- **5 Fotos weniger (D1, D2):**
  - Der Restwert je Foto auf den 166 gemeinsamen Fotos bleibt exakt 0. Die gepaarte Restwert-Messung hängt also nicht vom übrigen Satz ab.
  - Summe Schwere: +0,057 bzw. −2,075. Das 95-%-KI reicht bis ±4,97 (D2: [−4,97; +0,40]).
  - Bewertete Schwere (mit Abdeckungsstrafe): ±8,3.
  - Je Art verschiebt es sich stark: versetzt bis +7,1, fehlt_kante bis −5,4, zuviel_kante bis −3,3. Die Flecken werden also umsortiert.
  - Die Restkarte ist **nicht fotosatzfest**: gepaart −40,9 bzw. −52,9 m² (Band 6,2 m²). D2 bekommt das Urteil **„besser“**, obwohl sich nichts geändert hat.
- **Bestenliste auf demselben STL (135150 und 164222, zwei Kurzketten):**
  - Der Kamerasatz ging von 237 auf 233, der Kantenbeleg von 126 auf 122. Das liegt am Code-Unterschied zwischen den Läufen, ohne Modelländerung.
  - Urteil 26 Regionen RÜCKSCHRITT gegen 0. Der Vergleich ist nicht sauber gepaart, denn der Vorlauf als Bezug war verschieden.
  - Ein eigenes Rauschband der Bestenliste fehlt.

## Rauschband (Register)
- `tools/abweichung_rauschen.json` (liest `tools/abweichung_bilanz.py`, die Auto-Schleife): Finder 6d876e0a4b0c.
  - Summe Schwere ±2,075, KI ±4,97 (`summe_schwere_ki95`).
  - Bewertete Schwere ±8,3, Flecken ±2.
  - Restwert Mittel und je Foto: 0.
- `tools/restkarte_rauschen.json`: Eintrag `nullkontrolle_messgeraet_20261217`.
  - Das Band `restkarte` (rest_m 0,031, Fleck 4,73 m²) bleibt unverändert. Es misst die Nichtwiederholbarkeit des Baus (WER162), nicht das Messgerät.
  - Für Urteile über Code-Änderungen bleibt dieses Band das richtige.
- `modelle/schwabentor-1122/messgeraet_eingefroren.json`: zugelassene Messgeräte, jeweils mit Finder-Hash, Pool-Hash, Zahl der Kameras, Zeit und Grund.
  - main 98fe17971: Finder 4c541f2ce05c, 160 Kameras, ohne Band.
  - 1217r: Finder 6d876e0a4b0c, 176 Kameras, mit Band.

## Was heißt das für heutige Urteile
- **Bau-Tor p2p „+0,324 m schlechter“** (gepaart, gleicher Fotosatz): Das Messgerät-Band ist 0. Das Band mit Bau-Rauschen ist 0,031 m. +0,324 m liegt also gut 10× darüber, dazu kommen 67 schlechtere gegen 20 bessere Fotos. Der Rückschritt ist **echt**.
- **Bestenliste „gleich“** (dieselbe p2p-Änderung): nicht gegen ein Band prüfbar, weil es für die Bestenliste keins gibt. Auf demselben STL wechselte ihr Urteil zwischen 26 und 0 Regionen. Als Merge-Tor taugt sie deshalb nicht. Maßgeblich ist der gepaarte Restwert.
- **Ungepaarte Summe Schwere:** Eine Änderung unter ±2,1 (sicher: ±5) bei verändertem Fotosatz ist Rauschen. Bei festem Fotosatz ist jede Änderung echt, sie kann aber vom Bau stammen (WER162).

## Absicherung (Code)
- `tools/messgeraet_eingefroren.py` (zeigen | pruefen | einfrieren).
- Hartes Ende in `tools/kurzkette.py`:
  - `messgeraet_vorab` läuft vor Kopie und Bau. Steht der Finder- oder Pool-Hash nicht in der Datei, endet die Kurzkette mit `KURZKETTE VERWEIGERT: MESSGERAET GEWECHSELT OHNE EINTRAG ...` (rc 2).
  - `stl_unveraendert` greift, wenn das STL byteidentisch zum Vorlauf ist und der Finder gleich blieb. Dann wird nicht gemessen: `KURZKETTE ABBRUCH STL UNVERAENDERT` (rc 9).
  - In diesem Fall entsteht kein Eintrag unter `ergebnisse/`. Mit `RCPARK_KURZKETTE_GLEICHES_STL=1` wird trotzdem gemessen.
- Test: `tools/test_messgeraet_eingefroren.py` (im Schnelltest).
- Wechsel des Messgeräts:
  1. Gepaart messen (`abweichung_rauschen.py kurzlauf`).
  2. `python3 -I tools/messgeraet_eingefroren.py einfrieren --ziel <obj> --grund "..." [--rauschband tools/abweichung_rauschen.json]`.

## Offen
- Die Bestenliste zieht ihren Kamera-Pool und Kantenbeleg aus dem STL des Laufs (M1d, `kamera_kanten_guete` je Lauf). `kette_urteil.messgeraet_paar` meldet das nur als UNVERGLEICHBAR. Sie ist nicht eingefroren, und ein Rauschband für sie fehlt.
- Ob der Wechsel des Kantenbelegs 126 → 122 auf demselben STL vom Code (f5ae2af7c gegen 96aa5df) oder von Nichtdeterminismus kommt, ist ungeklärt.
- WER162 (der Bau ist nicht wiederholbar) bleibt offen. Diese Nullkontrolle misst nur das Messgerät.

## Wechsel 17.12. abends: Finder 4c541f2ce05c (main) → a76d78c6053d (Sammelzweig `messgeraete-sammel-1217`)
- Inhalt: Fotozuordnung exakt (`pfade.foto_zu_nr`), Kamera im LoD2-Nachbarn (fassade_ortho, kein Finder-Code), Messgerät-Einfrieren. Massliste-Typfeld (13b05a8dc) ausgelassen: braucht den Uhr-Block aus 1217y (6 Commits nicht auf main).
- Gepaart (gleiches STL `kurz_20261217_164222`, gleiche Daten, Fotosatz int1217x 176): 9 Kameras wechseln ihr Bild (`<nr>_2.jpg` → `<nr>.jpg`: LMS3Va6psfY vf_008/009/013/025/026/116/117/118, eigen IMG_20261106_113459).
  Restwert je Foto −2,323 m (Band 0,031) – genau diese 9 Fotos besser, die übrigen 151 exakt 0. Restkarte 11969,2 → 11595,8 m².
  Summe Schwere 60,08 → 65,45 (+5,37, über dem Band): stammt ganz aus Flecken mit Wechselfoto (gepaarte Flecken ohne Wechselfoto: −0,004). 22 Flecken neu und 23 weg, meist dieselben Stellen, nur neu geschnitten (z. B. Nord-Uhr fehlt_kante z 21,8 → 23,7). Neu ist fehlt_umriss Ost z 19,5 am Nachbarhaus.
  Urteil: Linealwechsel, kein Modellrückschritt → neuer Bezug. Eintrag a76d78c6053d in `modelle/schwabentor-1122/messgeraet_eingefroren.json`, Rauschband von 6d876e0a4b0c übernommen (ANNAHME, nicht neu gemessen). Daten `/media/oem/rcdaten/tmp/mg1217/`.
