# Methoden-Review Schwabentor -> druckfähiges H0-Modell (Stand 05.12.2026)

Mein grosser Meister, das ist die Zusammenfassung aus vier Prüferberichten (finden, bauen, schleife, ablauf), dem Skeptiker und der Recherche. Ich habe nur gelesen und nichts gerechnet. Bilder habe ich für diesen Bericht nicht angesehen, deshalb nenne ich kein Realitäts-%.

## 1) Größte Schwächen der Methode gegen das Ziel

1. **Der Motor ist nicht angeschlossen. Die METHODE gilt nur auf dem Papier.**
   - Auf main enthält `tools/auto_schleife.py` kein einziges "abweich". Die Arbeit kommt aus `rot_inventar` bzw. `vorschlaege_nach_dem_lauf.json` (`auto_schleife.py:96`, `:180-191`).
   - `gesamtkette.py:1984` nennt den Finder "Hinweis, kein Tor".
   - Der fertige Motor-Zweig `motor-abweichungsfinder` (e53a615b2) ist NICHT in main.
   - Folge: Die Agenten machen Tor-Klassen grün, statt die 77 Flecken (Schwere-Summe 46,7) abzuarbeiten.

2. **In 2 Runden der Auto-Schleife gab es 0 Merges, beide Male wegen der Infrastruktur.**
   - `bericht_20261204_2246.md`: `auto-1204j-1` war KURZKETTE GRÜN. Der Merge scheiterte an lokalen Änderungen in `modelle/INDEX.md` und im Logbuch, weil `auto_schleife.py:227` nur `tools` prüft.
   - Danach wurde die Kurzkette auf main ROT, und zwar nur wegen des CLAUDE.md-Commits ebf0fb017 (`kurzkette.py:277-278` wertet jeden HEAD-Wechsel als Rot). Ergebnis: "wartet auf Nutzer" (protokoll 01:11:46).
   - Ohne Merges kann nichts konvergieren.

3. **Die Schwere-Summe taugt so noch nicht als Konvergenzmaß.**
   - Die Kamera-Tore hängen vom aktuellen Modell ab (`abweichungsfinder.py:423-434`). Im letzten Lauf wurden 5 von 64 Fotos verworfen, vf_118 mit 31 % Himmel/Boden. Zwei Fotos liegen knapp an der 12-%-Grenze, der Fotosatz wechselt also von Lauf zu Lauf.
   - "ungeprueft" zählt mit Schwere 0 (`:796`). Wer ein Teil weglässt, senkt damit die Summe.
   - Die Abweichung ist bei 3·tol gekappt (`:409/:418`), der Median liegt bei 0,468 m. Die Teilgröße läuft in die Sättigung (Median 35,6 m, 57 von 77 über 20 m), deshalb wirken TEIL_GEWICHT und REL_FLECK praktisch nicht.
   - Es gibt kein Rauschband. Auf dem Zweig steht `abweichung_bilanz.py:12` ausdrücklich auf "Toleranz 0 … ANNAHME".
   - Die Präzision des Finders lag am 30.11. bei etwa 1/3 echt (8 echt, 8 unklar, 8 falsch; `Doku/projekt/kanten-messen/foto-tore.md:142`).

4. **Der Finder ist blind für Relief und Tiefe und arbeitet gröber als das H0-Mindestmaß.**
   - TOL_M 0,2 m entspricht 2,3 mm H0, MIN_LINIE_M 0,6 m, MIN_FLECK 0,04 m² (`:52-58`). Das Mindestmaß 0,8 mm H0 entspricht 7 cm in echt.
   - Strukturlinien kommen nur aus geraden LSD-Linien, Bögen fehlen (`:37`).
   - Wo Modell und Wolke "flach" sind, wird fehlt_kante sogar halbiert (`:565-566`). Das betrifft 16 von 77 Flecken.
   - Folge: BL4, BL5 und BL14 (Buckelquader, Eckquader, Rahmen) erzeugen keine Flecken. Die Summe kann gegen 0 gehen, obwohl das Modell grob bleibt.
   - Dünne Teile (Spitze, Fahne) können durch OPEN 5x5 und die STOER-Klasse "pole/flag" als Himmel bzw. Störer verschwinden (`:75`, `:282-285`; ANNAHME). Umrissfehler werden nur gegen Himmel erkannt (`:441/:450`, AF1, ABW68).

5. **Verstöße gegen die OBERSTE REGEL stecken noch im Bau.**
   - `rund_aus_umriss.py:1055-1059` nimmt die Wolke als Rückfall. Im aktuellen Lauf meldet `audit/koerper_auto.json` für die Kranz-Unterkante `quelle_unterkante "wolke"` (11,70 m).
   - `steine_aus_foto.py` (Kopf Z.16-18) und `relief_aus_fotos_mono.py` (Schritt 6) nehmen die Steinhöhe aus dem Scan-Relief.
   - TOR78 (etwa 15 Relief/Gewände aus dem Wolkennetz) ist nur **bis 06.12.** geduldet, also ab morgen rot.
   - `dach_bauen.py:164-169` fällt bei ungültiger Massliste still auf LoD2 und DOM1 zurück. Das ist beim Schwabentor verdeckt, beim Münster von null aber tödlich.
   - `bauweise_bilanz.py:17/64` nimmt `raster_oberflaeche` aus N heraus. Die BAUWEISE 69/76 beschönigt also, denn gerade eckquader (31 bzw. 29 Flecken) und feinrelief (24) zählen nicht mit.

6. **Ein Fleck wird nicht automatisch zu Geometrie.**
   - Der einzige Weg ist `ebenen_schleife.py` (K7). Er steht standardmäßig auf aus (`gesamtkette.py:354`), baut nur Rechtecke auf Wandebenen, und seine Wirkung ist im vollen Lauf nicht belegt (`Doku/projekt/kanten-messen/versucht_aelter.md:4`).

7. **Das Endziel "druckfähig" ist kein Tor.**
   - `mindestwand()` ist seit 03.12. aus (`bauteile.py:3376-3378`), und `druck_duenn.py` ruft keine Stufe auf.
   - `audit/lose_teile.json:4` meldet `"wasserdicht": false`. Das steckt verschachtelt in "haupt" und ist deshalb für rot_inventar unsichtbar. Der Ablauf-Prüfer misst am STL dagegen trimesh `is_watertight True`. **Das ist ein ungeklärter Widerspruch.** KET60 ist offen.
   - Der Maßstab k wird beim Druck nicht angewendet (`schwabentor-1122_gen.py:7/:31`, `h0_druckfertig.py:173`). Das STL ist 607 mm hoch, mit k wären es 589 mm, also 3,1 % zu groß. Die Lesart in `entscheidungen.json` ("k nur für Höhe/Druck") ist damit nicht umgesetzt.

8. **Es gibt Anreize zum Schummeln.**
   - `kurzkette.py:259` und `auto_schleife.py:137` prüfen nur x bzw. den Anteil x/N. `auto-1204j-0` senkte N von 76 auf 70. Wer Geometrie weglässt, kann so ein grünes Tor erreichen.
   - Bis 06.12. sind 5 Befunde gleichzeitig geduldet: TOR63, 71, 72, 78 und 82.

9. **Rauschen steuert die Auswahl der Arbeit.**
   - Von 85 Befunden hat keiner `kennungen[]`. Alle 180 von 180 roten Klassen sind "ohne Entscheidung".
   - Von Lauf i zu j kamen 15 Klassen weg und 9 neu dazu. TOR82 und TOR84 flackern zwischen grün und rot.
   - Je Runde laufen 12 Opus-Agenten für Klassen, die schon einmal entschieden waren.

10. **Zeit und Platz begrenzen die Zahl der Iterationen.**
    - Eine Runde dauert etwa 2,5 h (Kette ~95 min). Das Fliessband verwirft seine Nebenläufe systematisch, real gehen laut Skeptiker etwa 11 min je Lauf verloren.
    - Auf rcdaten sind noch 116 GB frei. Eine Kurzkette belegt etwa 5,1 GB, also bleiben rund 18 Kurzketten bis zum Platz-Tor. Dann wartet die Schleife nachts auf den Nutzer.
    - Wiederholter Rahmen-Fehler: Eingefrorene Stände verweisen auf Laufausgaben, die sich ändern (KET83).

11. **Für das Münster von null fehlen die Bausteine.**
    - `turm_vektor.py` und `dach_punkte.py` können nur ebene Wände und Zelt- oder Walmdach auf Rechteckgrundriss.
    - `fotokoerper_aus_wolkenlage` kennt nur band, ring, kasten, stab und rund (`bauteile.py:4031`).
    - Strebebögen, Fialen und der durchbrochene Achteckhelm haben keinen Bauweg.

**Was trägt:** Der Finder rendert zonenfrei das ganze STL gegen alle SfM-Kameras. Er bündelt über mindestens 3 Fotos, nutzt die Wolke nur als Verdecker-Veto, ist mit 71,5 s schnell und meldet in der Abdeckungskarte "UNGEPRUEFT ROT". Der Rumpf ist zu 69 von 76 Elementen Vektor aus Fotomaßen. Das Merge-Tor ist streng: Es hat `auto-1204j-0` richtig abgewiesen. Der Maßstab ist zentral abgesichert. `wiederholstreuung.py` und die gepaarte Bestand-Messung gibt es schon. Der Motor ist fertig gebaut, nur noch nicht gemergt.

## 2) Rangliste der Verbesserungen nach Wirkung auf die Konvergenz

**1. Den Motor-Zweig e53a615b2 abnehmen und mergen, danach die Schleife neu starten**
- Was: Zweig `motor-abweichungsfinder` mit dem Skill `3d-agent-abnahme` prüfen und mit `3d-zweig-einpflegen` nach main bringen. Damit sind die Fleck-Pakete die erste Arbeitsquelle, inklusive "erschoepft" und Bilanz.
- Warum: `auto_schleife.py` auf main hat 0 Treffer für "abweich", der Zweig ist nicht in main. Der Diff hat 10 Dateien, +472 Zeilen, mit Test und Schnelltest-Zeile.
- Aufwand: klein.
- Skeptiker: **hält.** Gegenargumente:
  - Präzision des Finders etwa 1/3. Bis zu 2/3 der Agentenplätze könnten deshalb in die Reparatur des Finders gehen.
  - Toleranz 0 ist ANNAHME, und die Konvergenz ist kein Merge-Tor (`konv=None`).
  - Im Worktree liegen uncommittete fremde martinstor-Dateien; nur die Commits übernehmen.
  - Der laufende Prozess hat den alten Code geladen und braucht einen Neustart.
- Schon versucht: gebaut am 05.12., nie gemergt. Kein Eintrag in NICHTS_GEBRACHT.

**2. Das Konvergenzmaß fest, gepaart und stetig machen, durch Ausbau von `abweichung_bilanz.py` statt eines dritten Maßes**
- Was:
  - (a) Fester Fotosatz aus `konvergenz_fotosatz.json` bzw. aus dem Bestand-Lauf. Nur gemeinsame Fotos paaren. Bei neuem SfM meldet die Seite BRUCH.
  - (b) Je Foto einen stetigen Restwert ohne MIN_QUOTE und MIN_FLECK mitschreiben, mit höherer Kappe, plus Silhouetten-XOR aus den schon berechneten Masken.
  - (c) "ungeprueft" mit Strafe zählen.
  - (d) Urteil über `rueckprojektion.gepaart` bzw. `bestand_tor.urteil` mit einer einmaligen Nullkontrolle (gleiches STL zweimal).
- Warum: siehe Schwäche 3 (`:423-434`, `:796`, `:409/:418`, `abweichung_bilanz.py:12`). Die Lehre "nur gemeinsame Fotos" steht in `konvergenz.py:6` und NICHTS_GEBRACHT 10.11.
- Aufwand: mittel.
- Skeptiker: **hält.** Bedingungen:
  - Das Kamera-Tor nicht blind einfrieren, denn es fängt echte Fehlregistrierungen ab (153836 war um ~20° gekippt).
  - Feine Teile unter 7 cm bewegen eine Sammelsumme kaum. Daneben bleiben Fleck-Pakete bzw. f1_fein nötig.
  - Ein Foto im Satz, das nicht messbar ist, muss laut gemeldet werden. Der Vorgänger scheiterte an "nur 3/20 Satzfotos" und an OOM (`kanten-messen.md:56`, `foto-tore.md:134`).
- Schon versucht: `konvergenz.py` (gröberes F1, KET73 offen). Kein Chamfer- oder XOR-Restwert in NICHTS_GEBRACHT.

**3. Merge-Blocker an der Ursache beheben** (ungeprüft, Gegenvorschlag des Skeptikers zum widerlegten Punkt W2)
- Was:
  - (a) Agentenzweige committen keine erzeugten Indexdateien (`modelle/INDEX.md`, `tools/INDEX.md`, `tools/index/*`) und keine geteilten Logbücher. `auto_schleife.py:230` erzeugt den Index ohnehin nach dem Merge.
  - (b) Kurzkette und Kette der Schleife laufen in einem eigenen sauberen Worktree "auto-main" auf /media, der vor jedem Lauf per fast-forward auf origin/main gebracht wird.
  - (c) `kurzkette.py:277-278` meldet "Codestand geändert" nur, wenn sich kettenrelevante Pfade ändern (`git diff --name-only C0..C1 -- tools/ modelle/<obj>/*.json`).
- Warum: Mit diesem Fix wäre `auto-1204j-1` gemergt worden, und der Doku-Commit ebf0fb017 hätte die Nacht nicht angehalten.
- Aufwand: klein.
- Skeptiker: Der ursprüngliche Weg (Rebase plus Push an R0 vorbei) ist widerlegt. Diese Variante selbst ist ungeprüft.
- Schon versucht: nein (`planer.md:39`). Die Lehre "Merge ohne Probelauf" (`ERKENNTNISSE.md:40`) spricht für den Weg "geprüfte Basis == origin/main, sonst neu prüfen".

**4. Speicher-Rotation für Kurzketten und Teilbau-Stände**
- Was:
  - (a) In `bauteil_schleife.ueberlagerung` nur unter `aussen/` große Dateien (ab ~50 MB) per Hardlink übernehmen. Die Stand-Dateien vorher auf chmod 444 setzen, damit ein `open('w')` laut scheitert. Das spart etwa 3,7 von 5,1 GB je Kurzkette.
  - (b) Eine feste Rotationsregel nach einem einmaligen "Ja" des Nutzers: die letzten 3 behalten, ebenso alles, was referenziert ist. Vorher `kurzkette_ergebnis.json` sichern. Aufruf aus `auto_schleife` vor jeder Kurzkette.
- Warum: 97 GB für 19 Kurzketten, 116 GB frei, das Platz-Tor (`bauteil_schleife.py:191-195`) greift nach etwa 18 Läufen.
- Aufwand: klein.
- Skeptiker: **hält.** Der ursprüngliche Vorschlag, Hardlinks auf Fotos, K-Dateien und Wolke zu setzen, ist hinfällig: Diese Dateien sind schon verknüpft (`bauteil_schleife.py:65/204`). Hardlinks auf Dateien, die beschrieben werden, wären gefährlich (`stand_huelle._umschreiben_json`). Packen auf derselben Platte bringt wenig. Dass 2-3 Kurzketten pro Stunde anfallen, bleibt ANNAHME.
- Schon versucht: Es gibt nur den Handschritt in `.claude/skills/lauf-auswerten/SKILL.md:31` (24 Ergebnisse archiviert), keinen Fehlversuch.

**5. Die Wolke aus der Gestalt nehmen: Kranz-Unterkante nur aus Fotokanten, Steinrelief als Vektor-Quader** (ungeprüft)
- Was:
  - "wolke" aus der Quellenreihenfolge in `rund_aus_umriss.py:1055-1059` streichen. Ohne Fotokante gibt es einen Fotoauftrag und einen Fleck.
  - Die Steinstirn kommt aus der Foto-Wandebene, die Fugen aus dem Wandbild als Vektor-Quader (Rillen ≥ 0,8 mm). Die Bossen-Ausladung kommt nur aus den Seitenkanten im Sweep.
  - Eine eigene Klasse `oberflaeche_wolke` in N aufnehmen.
- Warum: Belege in Schwäche 5. Die Duldung von TOR78 endet am 06.12. Die betroffenen Elemente tragen die meisten Flecken.
- Aufwand: mittel.
- ANNAHME: Bossen-Seitenkanten sind ab 1-cm-Wandbild messbar. Das erst an 3 Fotos prüfen.
- Schon versucht: teilweise. "Ebene Stirn = Median Scan" gilt seit 21.11. BS5 (Farbe = eben) schlug fehl.

**6. Druckbarkeit als harte Größe und als Merge-Tor, Mindestmaß im Baustein** (ungeprüft, zwei Vorschläge zusammengefasst)
- Was:
  - Ins Merge-Tor und in den Bericht: wasserdicht, Zahl der Körper und Splitter, min_mm ≥ 0,8, Kneifkanten. Das Feld kommt nach oben, damit rot_inventar es sieht.
  - `druck_duenn.py` in endmodell_tor bzw. `bauen_abnehmen.sh` aufnehmen.
  - Das Mindestmaß in allen Bausteinen auf DRUCK_MIN klemmen (Vorbilder: `bauteile.py:515/657/886/989`).
  - Die Endvereinigung mit manifold3d statt globaler Erosion.
- Warum: Belege in Schwäche 7. Vorher den Widerspruch "wasserdicht false" gegen trimesh True klären.
- Aufwand: klein (Tor) bzw. mittel (Bausteine, manifold3d).
- ANNAHME: manifold3d passt in den RAM. mindestwand brauchte bis 13 GB.
- Schon versucht: mindestwand() scheiterte an 23 982 Kneifkanten und am RAM. Poisson und fill_holes fielen durch (BS20d-f).

**7. Den Finder gepaart im Merge-Tor mit gemessenem Rauschband einsetzen** (ungeprüft, setzt Punkt 2 voraus)
- Was: Den Finder auf das STL von main und auf das des Zweigs laufen lassen, mit festen Kameras, je etwa 72 s. Das Urteil geht über `wiederholstreuung.vergleich`. Gemergt wird nur, wenn das Zielpaket besser ist, die Summe nicht über k·σ schlechter wird und kein neuer fehlt_*-Fleck entsteht.
- Aufwand: mittel.
- ANNAHME: Der Finder ist bei festen Kameras nahezu deterministisch. Erst messen.
- Schon versucht: `wiederholstreuung.py` wird nur in konvergenz und gesamtkette genutzt.

**8. Schummelsperre: N darf nicht sinken, Entscheidungen bleiben hängen** (ungeprüft)
- Was:
  - N_neu ≥ N_stand, oder jedes entfallene Element hat einen Beleg durch einen zuviel_*-Fleck.
  - `befund_status.py` schreibt `kennungen[]`.
  - Abgelaufene Duldungen fließen automatisch zurück in die Liste.
- Warum: `kurzkette.py:259`, N 76 -> 70, 0 von 85 Befunden verknüpft.
- Aufwand: klein.
- Schon versucht: Das Feld `kennungen[]` ist vorgesehen, aber es schreibt sie niemand.

**9. Tiefen- und Relief-Fleck aus der Mehrfoto-Parallaxe der Fotokanten** (ungeprüft)
- Was: Den Querversatz richtungsgleicher Kanten in Abhängigkeit vom Blickwinkel ausgleichen. Neue Arten zu_flach und zu_tief. Die Wolken-Dämpfung FLACH entfällt.
- Warum: Das ist die größte Fehlerklasse für Miniatur-Wunderland-Qualität (BL4, BL5, BL14) und heute unsichtbar.
- Aufwand: groß.
- ANNAHME: Δ ≥ 0,1 m ist auflösbar.
- Schon versucht: Depth Anything ist widerlegt (NICHTS_GEBRACHT 11.11.). Den Sweep gibt es nur als Formstufe.

**10. Dünne Teile und Umriss vor Hintergrund nicht mehr wegfiltern** (ungeprüft)
- Was: OPEN 5x5 nicht im Umrissband anwenden. pole/flag über dem Dach nicht als Störer werten. Umrissfehler auch gegen Nicht-Himmel erkennen, mit der Verdecker-Wolke nur als Veto.
- Aufwand: klein.
- Wirkung: nötig für Münster, Laterne und ABW68.
- Schon versucht: nein.

**11. Feinpass in H0-Auflösung auf nahen Fotos, mit Bögen** (ungeprüft)
- Was: Nur Fotos mit mpp ≤ 1,5 cm, dort TOL ≈ 0,07 m. Kurvenzüge zusätzlich zu den LSD-Geraden. Die Teilgröße aus elemente.json nehmen. Neuer gelber Status "zu grob gemessen", der einen Fotoauftrag auslöst.
- Aufwand: mittel.

**12. Plateau-Regel mit Methodenwechsel und Kostenbuch** (ungeprüft, setzt Punkt 2 voraus)
- Was: 2 flache Läufe heißt Wechsel der Methode: zuerst v3-rezept, dann tore-pruefen, dann Fotoauftrag. Ist die Summe 3 Läufe flach, hält die Schleife an und schickt Bild und Frage.
- Warum: `auto_schleife.py:272-279` läuft endlos.
- Aufwand: mittel.

**13. Den LoD2- bzw. Wolken-Rückfall zu einem lauten Abbruch mit Fotoauftrag machen** (ungeprüft)
- Was: `dach_bauen.py:164-169` und `bauen_mit_wolkenkoerpern` (`gesamtkette.py:1617-1630`). Test: synthetisches Objekt ohne Massliste ergibt rc != 0.
- Aufwand: mittel.
- Wirkung: Pflicht vor dem Münster von null.

**14. k im Druckexport anwenden** (ungeprüft)
- Was: Zwischenschritt K = 1000·k/SCALE in Generator und `h0_druckfertig.py`, plus ein Test. Die volle Umskalierung des Rahmens ändert die Lesart und **braucht deine Entscheidung**.
- Warum: 607 statt 589 mm, erklärt einen Teil von ABW69.
- Aufwand: klein (Druck) bzw. groß (Rahmen).
- Schon versucht: Die pauschale Skalierung ×0,933 am 21.11. ist widerlegt.

**15. Laufausgaben je Lauf unveränderlich ablegen** (ungeprüft, KET83)
- Aufwand: mittel.

**16. Falsche Flecken senken: Nullkontrolle ±1 px und Art "uebergang"** (ungeprüft)
- Aufwand: klein. Überschneidet sich teilweise mit Punkt 2.

**17. Münster-fähige Bausteine** (ungeprüft)
- Was: Stab bzw. Bogen aus einem 3D-Linienpaar, frei im Raum. Fiale, Wimperg und Krabbe als Formfamilie. Polygon- bzw. Achteckhelm mit Löchern aus dem Wandbild. Ein asymmetrisches Wolken-Veto.
- Aufwand: groß.
- Wirkung: erst bei Ziel 3 entscheidend.

**Widerlegt (Skeptiker), mit dem jeweils besseren Weg:**

- **W1 Stufe "fleck_bauen" (Fleck -> Sweep -> Baustein): WIDERLEGT**
  - Der größte Fleck #1 hat einen Kasten von etwa 20 × 20 × 21 m bei rel_teil 1,0. Das ist der ganze Oberbau, ein "lokaler Sweep" wäre ein Neubau. Dachflächen geben laut METHODE keine Kanten.
  - "versetzt" trägt 20,4 der 46,7, und dort entstünde Doppelgeometrie.
  - fehlt_kante: Median 0,113 m², 43 von 47 mit rel_teil ≤ 0,1. Das ist vermutlich Relief bzw. Fugen, es droht Mikroteile.
  - Das Fundament K7 ist unbelegt.
  - Besser: Zuerst Punkt 1 mergen. Dann einen vollen Lauf mit `RCPARK_EBENEN_SCHLEIFE=1` und `neben_*.jpg` gegen den Bestand vergleichen. Danach die Arten trennen: "versetzt" heißt das Element neu vermessen; gebaut wird nur bei fehlt_* mit rel_teil < 0,5, außerhalb der Dachzone und nach dem Filter für Fremdanteile.

- **W2 Merge per Rebase und ff-Push an R0 vorbei: WIDERLEGT**
  - Der Zweig ändert selbst `INDEX.md` und das Logbuch, deshalb scheitert auch der ff in R0.
  - Ein Rebase nach der Prüfung macht die Prüfung ungültig.
  - Der lokale main läuft auseinander.
  - Besser: siehe Punkt 3.

- **W3 Fliessband nach gelesenen Dateien und Abhängigkeit formsitz.json: WIDERLEGT (Diagnose falsch)**
  - konvergenz schreibt `formsitz.json` selbst über Kindprozesse (`konvergenz.py:762-777`). Als Abhängigkeit eingetragen, hinge die Stufe von sich selbst ab.
  - Die Ersparnis liegt real bei etwa 11 min (12 %), nicht bei 15-20 min.
  - RCPARK_NUR_BAUEN pauschal als flüchtig zu werten ist riskant.
  - Besser in drei Fixes:
    - (1) In `fliessband.py:259-264` bei nur_stat nur prüfen, ob das Verzeichnis existiert (betrifft endmodell_tor, 357 s).
    - (2) Dateien, die Kindprozesse erzeugen, als "eigen" zählen (betrifft konvergenz, 203 s).
    - (3) `bauen()` in `gesamtkette.py:333-340` übergibt die Variable nur an die Umgebung des Unterprozesses statt an `os.environ`.

- **W4 Recall des Finders per Einpflanzen gegen das Original: WIDERLEGT (Bezug und Beträge)**
  - Bezug muss ein Null-Aufbau sein: Schon der Umbau des Netzes erzeugt Kanten.
  - Beträge ≤ 0,2 m liegen unter TOL_M und sind per Bau unsichtbar.
  - Relief frontal ist eine dokumentierte Grenze.
  - Lauf 2 kam auf 0/4 trotz Einpflanzung am Teil (`schleife-synthetik-realitaet.md:111-118`).
  - Besser: `tests/schleife_einpflanzen.py` um `--null_aus` erweitern und nur den Finder als Messgerät anhängen. Beträge 0,3/0,4/0,6 m, Treffer je Foto im Differenzbild. Zuerst ein Probelauf mit 2 Klassen × 1 Betrag als Job. In den Schnelltest kommt nur ein eingefrorenes `recall.json`.

- **W5 Befund -> Bauteil per ID-Buffer plus neue Verlaufsdatei: WIDERLEGT (in dieser Form)**
  - fid ist vorhanden, aber das STL hat keine Zuordnung Dreieck -> Element. Das ist eine Generatoränderung.
  - Die Verdeckungsmaske gibt es schon (`:365-377`).
  - Eine neue jsonl wäre doppelt, `konvergenz.jsonl` existiert.
  - Die Summe darf BAUWEISE x/N nicht ersetzen.
  - Besser:
    - Ein Labelarray je Dreieck vom Generator. Bis dahin das kleinste umschließende Element nehmen.
    - Bei AF1 erst die Ursache klären (Foto commons_orig2__084 gegen UMRISS_BAND_M 4 m).
    - Die Summe als Feld in `konvergenz.jsonl`, mit Hash der Finder-Version.
    - Anzeige neben BAUWEISE.

## 3) Recherche-Funde (Lizenz, Verkauf, Einsatzort)

Verkaufstauglich:
- **pycolmap BACovariance** (BSD-3; vorhanden in `/media/oem/scan/venv-colmap`, pycolmap 4.2.1, läuft auf der CPU).
  - Passt: Toleranz je Stelle im Finder statt Heuristik. Für 16 von 59 Fotos ist `kamerarauschen_px` None, commons_orig2__218 hat 13 px.
  - Dazu Fotoplanung: "unterbestimmt" heißt Kovarianz > 0,8 mm/k.
  - Neu, nie versucht. RAM bei vielen Bildern ist unbekannt.
- **DRTK** (Meta, MIT, VRAM ANNAHME klein).
  - Passt: nur die PARAMETER eines Bausteins (≤ 6) gegen das Abstandsfeld der Fotokanten einpassen, mit Holdout. Ersatz für nvdiffrast (nicht verkaufstauglich).
  - PyTorch3D mit freien Vertices schlug fehl (BS38-38e). Deshalb gehört ein Nullversuch mit PyTorch3D und denselben Parametern dazu.
  - In LIZENZ_WERKZEUGE nachtragen.
- **Mitsuba 3 mit Dr.Jit** (BSD-3, CPU-Backend).
  - Passt: Gegenprobe zu DRTK ohne GPU-Konkurrenz, später für Bemalung und Material.
- **DINOv2 + SSIM als Eigenbau nach MV-3DCD** (DINOv2 Apache-2.0; der Code von MV-3DCD hat keine Lizenz und ist nur zum Lesen).
  - Passt: flächiger Kanal "Merkmalsabweichung" im Finder für BL3, BL4, BL5 und BL15. Nur als Fundort, nie als Gestalt. Braucht einen texturierten Render.
- **Fotoplanung als Set-Multi-Cover mit Greedy** (arXiv 2610.36450; Eigenbau mit scipy, BSD).
  - Passt: Ziel 2 (minimale Foto-Anleitung) und Ziel 3.
  - Gegenprobe: Erreicht die vorhergesagte Minimalmenge aus 59 Fotos dieselbe BAUWEISE 69/76?
- **ScaleLSD** (Code MIT, Gewichte Apache-2.0; Auflage: SA-1B in den Trainingsdaten, wie bei map-anything).
  - Passt: Fotoseite des Finders statt cv2-LSD (47 fehlt_kante). Erst ein Vergleich auf den Audit-Fotos.
- **LIMAP als Prüfzeuge** (BSD-3 mit OpenCV-LSD bzw. ScaleLSD und GlueStick; DeepLSD/pytlsd ist AGPL und nur zum Testen).
  - Neue Rolle: "fehlt_kante_3d". Als Gestalt-Zwang schlug es fehl (BS61/BS65).
  - VRAM kritisch: K2 brauchte 22 GB. Dummy-Test ist Pflicht.
- **Line3D++** (MPL-2.0, ok, aber seit 2020 ungepflegt). Erst dann interessant, wenn LIMAP als Zeuge nichts bringt. Registerzeile 146 aktualisieren.

Nicht verkaufstauglich bzw. ungeklärt (nur Test oder Ideengeber):
- **SceneDiff**: Code-Lizenz noch offen, der Datensatz ist MIT. Taugt als Testmethode für die Logik "fehlt oder verdeckt".
- **BrepGaussian, SketchSplat, S23DR**: keine Lizenz bzw. NC. Wenn überhaupt, auf Runpod. Taugt höchstens als Vorbild für einen Eigenbau, der Primitive auf Fotokanten einpasst.

## 4) Drei nächste Schritte

1. **Sofort startbar (Agentenauftrag):** "Prüfe den Zweig `motor-abweichungsfinder` (e53a615b2, Worktree `/media/oem/rcdaten/rc-park_wt/motor`) mit Skill `3d-agent-abnahme` und bringe ihn bei Bestehen mit Skill `3d-zweig-einpflegen` nach main. Übernimm nur die Commits des Zweigs, nicht die uncommitteten martinstor-Dateien. Beachte die OBERSTE REGEL (Gestalt nur aus Fotokanten, Wolke/LoD2/DOM1 nur Veto) und melde im Bericht den Zweig, die Zeile 'Skill geladen: <name>' und dass die Auto-Schleife zum Wirken neu gestartet werden muss." Er rechnet nichts, das Limit von 2 Agenten beachten.
2. **Merge-Blocker beheben** (Punkt 3, klein, Skill `tools-pruefen`): keine Index- und Logbuchdateien in Agentenzweigen, Codestand-Rot in der Kurzkette nur bei Änderungen an kettenrelevanten Pfaden. Dabei auch die Speicher-Rotation (Punkt 4) vorbereiten. Das Löschen braucht dein ausdrückliches "Ja".
3. **Das Konvergenzmaß ehrlich machen** (Punkt 2 plus Druckfelder aus Punkt 6): `abweichung_bilanz.py` um festen Fotosatz, stetigen Restwert und Strafe für "ungeprueft" erweitern. Dazu wasserdicht und min_mm als Feld oben, vorher den Widerspruch lose_teile false gegen trimesh True klären. Die Nullkontrolle (gleiches STL zweimal durch den Finder) läuft als Job über `tools/job_start.sh` im nächsten freien GPU-Slot, nicht jetzt.

Dringend daneben: Die Duldung von TOR78 läuft am **06.12.** ab. Punkt 5 (Wolke aus Kranz und Steinrelief) wird damit morgen rot. Du entscheidest, ob er vor Schritt 3 vorgezogen oder die Duldung verlängert wird.