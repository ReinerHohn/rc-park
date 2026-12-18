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

## Messnachweis 17./18.12.: Positivkontrolle mit Dosis-Wirkung + Rauschband aus 10 Nullpaaren (Finder a76d78c6053d, Plan P0-C)
Werkzeug `tools/messnachweis.py` (varianten | teilsaetze | messen | auswerten | alles; Test `tools/test_messnachweis.py` mit rotem Gegentest gegen 5 Sabotagen).
Daten `/media/oem/rcdaten/tmp/posk1217/` (Band + alle Kennzahlen: `rauschband_neu.json`, Läufe `laeufe.json`, Aufruf `lauf.sh`).
- Messgerät: Finder-Code `mg1217/neu` (a76d78c6053d), fester Fotosatz int1217x (176, davon 160 Kameras, 143 gemessen), Bezug `finder_bezug.json` int1217x, ohne Kantenbeleg.
- Bezug = Kopie des STL `kurz_20261217_164222`. Neu gerechnet ist er **bitgleich** zu `mg1217/aus_neu` (rest_je_foto identisch, Schwere 65,449): Der Finder ist deterministisch.
- 19 Finder-Läufe, je 268–400 s (Teilsätze ~285 s, volle Sätze ~360 s), zusammen 6089 s ≈ 1 h 41 min, GPU 2000 MiB, RAM 9000 MiB.

### Dosis-Wirkung (gepaart gegen den Bezug, gleicher Fotosatz; + = schlechter)
Restwert = Summe der Deltas je Foto auf den gemeinsamen Fotos (Band: Bau-Rauschen 0,031 m, da Messgerät-Band 0). Schwere = Summe Schwere (abweichung_bilanz).
- Westwand +1 cm: Restwert +0,047 m (89 schlechter / 48 besser), West −0,024; Schwere −1,13 (West +2,71); Restkarte „schlechter“.
- Westwand +2 cm: Restwert +0,057 m (89/55), West −0,052; Schwere −4,41 (West +0,58); Restkarte „schlechter“.
- Westwand +5 cm: Restwert +0,265 m (98/47), West +0,008; Schwere −1,24 (West +2,86); Restkarte „schlechter“.
- Westwand +15 cm: Restwert +1,555 m (115/34), West +0,371; Schwere +2,31 (West +9,50); Restkarte „schlechter“.
- Westwand +30 cm: Restwert +4,007 m (129/19), West +1,216; Schwere +6,89 (West +15,90); Restkarte „schlechter“.
- Vorsprung Nord entfernt (1,6 m tief, z 9,8–19 m): Restwert +2,036 m (74/6), Nord +1,943; Schwere **−8,20** (Nord −8,04, fehlt_kante 18,6 → 10,9); Restkarte „schlechter“.
- Lot 0,2° (Kopf 0,19 m): Restwert +0,428 m (90/70); Schwere **−4,80**; Restkarte „schlechter“.
- Lot 0,5° (Kopf 0,46 m): Restwert +5,202 m (111/49); Schwere +3,71; Restkarte „schlechter“.

### Rauschband neu (10 Nullpaare Bezug ~ S_k, S_k = 80-%-Teilsatz Seed k; zusätzlich 45 Paare S_i ~ S_j)
- Restwert je Foto gepaart: **exakt 0** in allen 55 Paaren, auch je Seite. Der Restwert eines Fotos hängt nicht vom übrigen Fotosatz ab.
- Summe Schwere (Bezug ~ S_k): p50 8,89, **p95 13,71**, max 13,91. Alle 10 Deltas sind negativ (−0,16 bis −13,9): 20 % weniger Fotos senken die Schwere **systematisch**. Das ist eine Verzerrung, kein symmetrisches Rauschen. Zwischen S_i und S_j: p95 13,13.
- Schwere je Seite p95: Ost 2,58, Nord 6,41, Süd 6,44, West 2,86. Flecken p95 ±11,7.

### Urteil
- **Der Restwert je Foto misst verlässlich.** Er ist monoton in der Dosis (1/2/5/15/30 cm → 0,047/0,057/0,265/1,56/4,01 m), hat in allen 8 Dosen das richtige Vorzeichen und rauscht bei wechselndem Fotosatz nicht (0).
  - Kleinste nachweisbare Änderung: **1 cm** (kleinste gemessene Dosis, 1,5× Bau-Band). Das entspricht 0,11 mm bei H0. Interpoliert liegt die Grenze bei 0,7 cm.
  - Je Seite (nur West-Fotos) ist erst ab 15 cm etwas nachweisbar. Den Versatz sehen vor allem die Nord- und Süd-Fotos (Kante im Umriss).
- **Die Summe Schwere ist als Messgröße für kleine Änderungen untauglich:**
  - Sie ist nicht monoton und hat in 5 von 8 Dosen das falsche Vorzeichen (1/2/5 cm, Vorsprung weg, Lot 0,2°).
  - Keine Dosis liegt über ihrem Fotosatz-Band (13,7).
  - Je Seite (West) ist sie ab 15 cm nachweisbar.
  - Restwert und Schwere sind sich in **keiner** Dosis einig.
- Finder-Lücke (Befund-Kandidat): Ein **entferntes Bauteil senkt die Schwere** (Nord −8). Flecken „fehlt_kante“ hängen an der Modellfläche; ist die Fläche weg, gibt es keinen Ort mehr für den Fleck. Nur der Restwert und die Restkarte sehen den Verlust.
- BEOBACHTUNG (ANNAHME, nicht gemessen): Bei 1 und 2 cm werden die West-Fotos *besser* (−0,024 / −0,052). Die echte Westwand liegt also vielleicht wenige cm weiter außen als im Modell. Prüfen nur über Fotokanten.
- Folge für Tore: Merge- und Rückschritt-Urteile laufen über den gepaarten Restwert (Band = Bau-Rauschen 0,031 m) und über `restkarte_vergleich` (in allen 8 Dosen „schlechter“). Die Summe Schwere zählt nur als Arbeitsliste, und nur bei gleichem Fotosatz.
- Das alte Restwert-Band (0,031 m = 2 Nullpaare × 1,5) bleibt als **Bau**-Band gültig (WER162). Neu gemessen ist nur das Messgerät-Band.

### Offen
- WER162: ein Bau-Rauschband aus mehr als 2 Bau-Nullpaaren (zwei Kurzketten, gleicher Code).
- Die Schwere-Verzerrung durch die Fotozahl (Ursache: MIN_FOTOS/Quote je Fleck) gehört in die Auto-Schleifen-Bilanz. Ungepaarte Schwere-Vergleiche bei verschiedenem Fotosatz sind wertlos.
- Fehlt-Flecken bei entferntem Bauteil: Ort aus den Fotokanten statt aus der Modellfläche (Klasse „fehlendes Teil unsichtbar“, vgl. Methode Abweichungsfinder).

## Sammelwechsel 18.12.: Finder a76d78c6053d/f14be99b0dfb → 49d534079f89 (Zweig `messgeraete-sammel-1218`, nicht in main)
Inhalt: Eckquader-Lage (c95ab5efe = e29f323f1) + Feinrelief-Lage (0e73e063e, Zonenname `_u` in endmodell_tor) + Kleinstufe `STUFE_MIN_M` 0,03 (155b1256c). Schalter `RCPARK_FINDER_KLEINSTUFE` (Standard an; aus = Finder 1745a6cfe00c) und `RCPARK_ELEMENT_LAGE` (Generator, Standard an). `endmodell_tor.py` jetzt im Finder-Hash (Zonen = Messgerät, MM70; vorher Wechsel ohne neue Kennung). Daten `/media/oem/rcdaten/tmp/posk1218/` (Code-Kopie `code`, Läufe `mess`, alter Finder Ortstein `alt`, Ablation `abl_ks0`, `lauf.sh`, `fleck_bilanz.py`, `ortstein_varianten.py`).
- Gepaart Bezug (STL f456c650, Fotosatz int1217x, 160 Kameras): Restwert je Foto −2,442 m (150 besser / 2 schlechter), Schwere 65,45 → 59,44, Flecken 120 → 119 (19 weg, 18 neu = meist umbeschriftet/verschoben). Ganz aus der Kleinstufe: mit Schalter aus ist die Restwert-Antwort bitgleich zum alten Finder; die Lage-Fixes ändern nur die Beschriftung.
- Positivkontrolle neu (alt → neu, Restwert-Summe m): Wand +1 cm 0,047 → 0,048; +2 cm 0,057 → 0,070; +5 cm 0,265 → 0,287; +15 cm 1,555 → 1,578; +30 cm 4,007 → 4,019; Vorsprung Nord weg **2,036 → 0,836**; Lot 0,2° 0,428 → 0,446; Lot 0,5° 5,202 → 5,166. 8/8 Vorzeichen richtig, Nachweisgrenze 0,65 cm (interpoliert), 10 Nullpaare Restwert exakt 0, Schwere-Band p95 14,62 (vorher 13,71).
- Zusatzdosis Ortstein-Streifen Nord f00 (u −5,88..−3,85, z 18..36) nach außen: alt 3 cm −0,306 / 10 cm −0,442 (**falsches Vorzeichen**), neu +0,028 (im Band) / +0,052 (nachweisbar). An Kleinstufen ist der neue Finder also nicht unempfindlicher, sondern erstmals richtig gerichtet (schwach).
- **Warnung:** Empfindlichkeit für einen fehlenden Vorsprung sinkt um 59 % (Nord 1,943 → 0,744). Ursache Kleinstufe (Ablation `abl_ks0`: Schalter aus → 2,0362 bitgleich). ANNAHME: Die weichen Kanten von 3–20-cm-Stufen (Relief, Reste des weggedrückten Vorsprungs < 0,26 m) decken Fotolinien ab, die vorher als fehlende Kante zählten. Dieselbe Wirkung ist das globale −2,44 m.
- ENTSCHEIDUNG 18.12. Hauptsitzung: Kleinstufe Standard AUS (Hash de8c15bbe218, gleiches Verhalten wie 1745a6cfe00c); an = 4a7e45db082d nur fuer Phantomfilter der Arbeitsliste.
- Eingefroren: 49d534079f89 (mit Rauschband posk1218) und 1745a6cfe00c (Kleinstufe aus, nur Beschriftung). Entscheidung über main beim Nutzer.

## Detail-Dosen + Detailtreue-Kandidaten 18.12. (P0-C Korb B, Zweig `worktree-agent-ac94d9c71c3093348`, KEINE Leitgroesse)
Werkzeuge: `tools/detail_dosen.py` (Dosen auf Kopie des echten STL, Ebene aus Aussenflaechen), `tools/detail_treue.py` (K1 Kantenabgleich zufallsbereinigt, K2 Foto-Konsistenz = Foto j ueber Modelltiefe nach i, oertliche NCC; Zonenmodus in Originalaufloesung mit allen registrierten Kameras <= 1,5 cm/px), Test `tools/test_detail_treue.py`. Daten: `/media/oem/rcdaten/tmp/detaildosen1218` (mess/ Dosen-STL + Finderlaeufe de8c15bbe218, dt/ K1/K2, finder_dosen.json, dt_dosen.json, dt_rausch.json, bilder/).
- Nullkontrolle: gleiches STL zweimal -> Finder und K1/K2 exakt 0; Placebo (Quader innen, aus keinem Strahl sichtbar) -> Finder exakt 0 (K1/K2 nicht gemessen). Die Falsch-Positiv-Rate der t-Zahl ist damit NICHT bestimmt (deterministisch = 0).
- Finder gepaart je Foto (t, Standpunkte gebuendelt) ist empfindlicher als die Restwert-Summe: Gewaende f03 weg t +5,3, f01 glatt t +6,8; Restkarte im Kasten f01 nachher +11,6 m2 (Anker bestaetigt). BLIND fuer Fenster 1-5 cm verschoben (t <= 1); FALSCHES VORZEICHEN bei erfundenem Relief auf Putz (2/5/10 cm: t -3,3/-3,4/-3,9 = 'besser', chamfer_fehlt sinkt durch jede neue Modellkante in 0,2 m).
- K2 (Geometrie): Fenster 1/3/5 cm verschoben monoton schlechter (NCC -0,005/-0,012/-0,017, Vorzeichen in 10/10 Teilsaetzen); Relief auf Putz erst ab 10 cm; Gewaende-Block f03/f01 entfernen = BESSER (Rahmung im Foto buendig/gemalt) - widerspricht dem Bildurteil des Nutzers zu f01.
- K1 (Kanten): erfundenes Relief auf Putz monoton schlechter (2/5/10 cm), Gewaende f03 entfernen schlechter, Fenster-Verschiebung schwach (3-5 cm).
- Rand/Eckquader f00 entfernen: Finder, K1, K2 einig 'besser' (Ortsteine im Modell zu weit vor; passt zu Fleck #5 'misst < 1 cm Vorsprung').
- Offen: Panel-Entscheid, ob 'Detailtreue' Geometrie (K2) oder Bildaehnlichkeit von Malkanten (K1/Finder) heisst; Laubloser Baum unmaskiert (SegFormer), Putz ohne Textur = kein K2-Urteil.
