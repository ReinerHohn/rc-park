# Methoden-Review 08.12.2026 (Skill methoden-review, Workflow, 14 Agenten je Lauf)
> Synthese beider Laeufe; nur gelesen/recherchiert, nichts gerechnet. Belegtiefe: nur Pruefer- und Skeptikerberichte, Zahlen vor Verwendung nachpruefen.
> Einordnung: [pipeline](../pipeline.md) · Skill `methoden-review` · Umsetzung/Entscheidungen: Abschnitt am Ende.

## Lauf 1 (08.12. 12:30, ohne Zusatzfrage)

**Methoden-Review RC-Park (Stand 08.12.2026, nur gelesen, nichts geändert)**

Mein großer Meister, hier der Review. Von den sechs Top-Vorschlägen der Prüfer hat der Skeptiker keinen in der vorgeschlagenen Form bestätigt. Fünf haben aber einen brauchbaren engeren Kern. Er steht in Abschnitt 2 als "überarbeitet". Die Originalfassungen stehen unten als widerlegt markiert.

Einschränkung: Die Zahlen der Prüfer widersprechen sich teilweise. Der Finder meldet 110 oder 132 Befunde, je nach Lesart. Die Schwere liegt bei 41–44. Die "Schwere 46,7 → 41,6" und die "197 im Rauschband" konnte der Skeptiker nicht bestätigen. Alle Zahlen unten tragen diesen Vorbehalt.

## 1) Größte Schwächen der Methode gegen das Ziel (Fehlerliste zuerst)

1. **Die Schleife steht still, und der Grund ist nicht nur die STOP-Datei.**
   - Die Datei `auto_schleife/STOP` stammt vom 05.12. 19:46. Der letzte Verlaufseintrag ist `auto12051636`.
   - Laut Skeptiker blockieren zwei weitere harte Sperren:
     - Die RÜCKSCHRITT-SPERRE auf main mit 10 Tor-Befunden ohne Entscheidung (rc 8, Start mit Exit 7).
     - Zu wenig Platz für die Kurzkette: 17,8 GB frei bei 5,7 GB Bedarf plus 15 GB Reserve (VORAB VERWEIGERT).
   - Das STOP-Entfernen ist laut `bereit`-Befehl eine Nutzerhandlung.
   - Folge: Seit drei Tagen gibt es keine vergleichbare Messreihe. Ob das Schwabentor konvergiert, ist nicht belegt.

2. **Die Konvergenzreihe ist zerrissen.**
   - Es gibt drei Finder-Stände: `a3bdf0568de4` (Verlauf), `8c12d061a040` (Rauschband) und `9abff42e2d5d` (aktuell). Seit dem 05.12. gab es 23 Commits an `abweichungsfinder.py`.
   - Je Epoche gibt es nur 2–3 vergleichbare Läufe. Die Reihe hat nur 6 Einträge.
   - Eine "weniger Flecken je Lauf"-Aussage ist deshalb derzeit nicht belegbar. Jede Finder-Verbesserung sieht wie ein Rückschritt aus.

3. **Der Recall des Finders wurde nie gemessen.**
   - Es gibt kein `recall.json`. Die Präzision wurde nur von Hand gesichtet (etwa 1/3 echt; `flaeche_normale` 2 von 6 echt).
   - Ohne Recall-Zahl lässt sich "Summe sinkt" nicht von "Finder blind" trennen. Beim Münster zeigt kein Nutzer Fehler.

4. **Die Auflösung des Finders liegt über dem H0-Mindestmaß.**
   - `TOL_M` ist 0,2 m (2,3 mm H0). `MIN_LINIE_M` ist 0,6 m und `MIN_FLECK_M2` ist 0,04 m² (`abweichungsfinder.py:118-126`). Das Mindestmaß 0,8 mm entspricht etwa 7 cm.
   - Die Befunde BL4 (Buckelquader), BL5 (Eckquader) und BL14 (Fensterrahmen) erzeugen keine Flecken (Methoden-Review 05.12.).
   - Die Summe kann gegen 0 gehen, während das Relief grob bleibt.

5. **Die Wolke formt noch Gestalt, ein Verstoß gegen die OBERSTE REGEL.**
   - `rund_aus_umriss.py:1046-1062` nimmt für die Kranz-Unterkante die Reihenfolge kanten, wolke, silhouette_l31. `quelle_unterkante` steht auf "wolke".
   - `steine_aus_foto.py` und `relief_aus_fotos_mono.py` holen die Steinhöhe aus dem Scan-Relief.
   - TOR78 (etwa 15 Relief- und Gewände-Teile aus dem Wolkennetz) ist bis 09.12. geduldet, also morgen. Der Skeptiker nennt auch eine Duldungsverlängerung gegenüber der Nutzerentscheidung vom 05.12.
   - Die BAUWEISE-Quote 62/66 ist beschönigt: 47 Oberflächen-Elemente liegen außerhalb von N, der Bezug ist 61/68.

6. **Kein deterministischer Weg vom Fleck zur Geometrie.**
   - Arbeit leistet nur ein Agent je Paket (`auto_schleife.py:137-165`). `ebenen_schleife` ist Standard AUS und baut nur Rechtecke.
   - Die Merge-Pfade scheiterten am 05.12. oft an Infrastruktur (Worktree-Zähler, Konflikt, VERWEIGERT) und nicht an Qualität. In den letzten Berichten steht "Gemergt: nichts".

7. **Das Kamera-Tor verwirft modellabhängig die Fotos mit dem größten Fehler.**
   - 18 von 159 Kameras fielen raus. Beispiele sind Fotos mit 24–28 % Modellpixeln auf Himmel oder Boden und Umriss-Median 3,39 m.
   - Das ist ein Selektionsbias: Ein Modell mit großem Umrissfehler verliert genau die Fotos, die ihn zeigen.

8. **Die Abdeckung hängt an der Zonenableitung.**
   - 22 Einträge sind "ungeprüft", meist wegen "kein Höhenbereich" (Wand, Turmkörper, Uhren, Dach, Tore).
   - 52 Befunde haben nur eine "Grundriss-Scheibe" als Bauteil, 25 haben gar keins.
   - Die Strafe misst damit die Zonenableitung und nicht die Foto-Abdeckung.

9. **Die Konvergenzsumme ist ein grobes Maß.**
   - Die Abdeckungsstrafe dominiert (bewertet 188–291 gegen Schwere etwa 42). Die Art-Deltas sind bis zu 5,1 groß.
   - Die Schwere ist vor allem Quote mal Wurzel(Fläche). Kleinteile verschwinden im Rauschen.
   - Das Rauschband misst nur Wiederholung auf einem festen STL. Kettenrauschen ist ungemessen (KET73 CUDA-OOM, TOR82 und TOR63 schwanken).

10. **Der Münster-Pfad ist offen.**
    - Maßwerk ist eine feste Schablone. `linien_bauteile.py` baut nur waagerechte Linien. Die Triangulationstiefe liegt bei etwa 10–15 cm, das ist an der Grenze des Mindestmaßes.
    - Eine Maßstabsquelle für neue Objekte gibt es nur für das Schwabentor (Verkehrsschild). `sfm_lod2_ausrichten` würde LoD2 als Maßstabsquelle nutzen, das wäre ein Konflikt mit der Regel.

11. **Druckfähigkeit ist kein aktives Tor.**
    - `MIT_MINDESTWAND` ist seit 03.12. aus (23 982 Kneifkanten), KET60 ist offen und WASSERDICHT steht auf 0.
    - Zudem gibt es einen stillen Rückfall auf LoD2/DOM1 in `dach_bauen.py:164-169` bei ungültiger Maßliste. Das habe ich nicht am Code nachgeprüft, es kommt aus dem Review.

**Gut, damit es nicht untergeht:**
- Der Finder ist zonenfrei und hat viele Gegenproben (T1 bis T14, Nullkontrolle).
- Das Bilanz-Gerüst hat Strafe für "ungeprüft", einen festen Fotosatz, Epochenerkennung und Vorzeichentest.
- Die Gestalt ist zu 62 von 66 Vektor aus Fotomaß.
- Der Maßstab ist per Register verriegelt (k 0,9697).
- Die Wolke wirkt nur als Veto.

## 2) Rangliste der Verbesserungen nach Wirkung auf die Konvergenz

Die Punkte A bis F sind die Kerne, die den Skeptiker überlebt haben. Sie stehen als "überarbeitet" vorn. Die ungeprüften Punkte folgen, die widerlegten Originalfassungen stehen ganz unten.

### A. Schleife freiräumen und Reihenfolge klären (überarbeitet, Aufwand klein)
- **Was:** Zuerst die 10 offenen Tor-Befunde der RÜCKSCHRITT-SPERRE entscheiden. Dann Platz für die Kurzkette schaffen. Danach startet der Nutzer die Schleife mit dem Befehl aus `auto_schleife.py bereit`. Dieser Befehl enthält das STOP-Entfernen.
- **Beleg:** `bereit` meldet laut Skeptiker beide Blocker. Der Platz ist aber auch bei der Kurzkette knapp. Für die Platte `/media/oem/rcdaten` ist das Löschen nur nach ausdrücklichem Ja erlaubt.
- **Skeptiker:** Das Original ("STOP entfernen, Vorlauf nachmessen") ist widerlegt. Der Vorlauf-Nachmessen-Teil wäre ein Rechenjob (GPU, alte STL), der bei laufender Kette nicht geht. Der Kern hält, wenn die Blocker zuerst kommen.
- **Schon versucht?** Teilweise. `bereit` und die Leerlauf-Absicherung vom 08.12. existieren.

### B. Recall am echten Fall messen, dann synthetisch (überarbeitet, Aufwand mittel)
- **Was:**
  - Zuerst lesend zählen, wie viele der Nutzerfunde BL3–BL15 der Finder 3D-nah in der Fleckliste hatte. Das ist der echte Recall.
  - Dann synthetisch im Gesamt-STL per trimesh einpflanzen (nicht über die Zonen-Maschinerie): Körper um 0,3 und 0,6 m versetzen, einen Körper entfernen (0,5 m), eine Platte von mindestens 0,25 m Dicke und 0,6 m Länge zufügen.
  - Trefferregel: Fleck der Variante, der im Original fehlt und dessen Mitte höchstens 0,8 m (`BUENDEL_M`) von der Stelle liegt.
  - Beträge 0,07 und 0,15 m nur als Blindzonen-Kontrolle, Soll kein Treffer.
  - "Hinter Baum" streichen.
- **Warum:** Es gibt keine Recall-Zahl. Die Methoden-Review W4 nennt diesen Weg als "Besser".
- **Skeptiker:** Das Original ist widerlegt, siehe Abschnitt "Widerlegt". Es verwendet Beträge unter `TOL_M`, und die Fehlalarmquote auf dem Null-Bezug ist nicht trennbar. Die Synthetik überschätzt zudem laut `schleife-synthetik-realitaet.md` den echten Recall (synthetisch 33 % gegen echt 0 %).
- **Schon versucht?** Teilweise. Die Läufe vom 03.12. betrafen das Zonenwerkzeug und nicht den Finder.

### C. Kranz-Unterkante aus Fotos messen, danach "wolke" als Quelle streichen (überarbeitet, Aufwand mittel)
- **Was:**
  1. Untersicht-Sweep (Skill `linien-features`), der die Wolkenhöhe 11,5–11,7 m unabhängig reproduziert.
  2. Danach "wolke" aus der Quellenreihenfolge entfernen und als reines Veto behalten.
  3. Mit rotem Test in `test_rund_kranz.py` und Bild neben Bestand absichern.
  4. Fehlt die Messung, bleibt es bei Fleck und Fotoauftrag.
  5. Die Relief-Annahme (Bossen-Seitenkanten ab 1-cm-Wandbild) zuerst an 3 Fotos prüfen.
- **Beleg:** `FEATURE_FORMSITZ.md:112` sagt, Fotokanten sähen nur die Kranz-Oberkante (79 Punkte). Streicht man "wolke" sofort, bleibt nur `silhouette_l31`, die Quelle des bekannten Formfehlers (0,75 m statt etwa 0,45 m). Das wäre ein Rückschritt.
- **Skeptiker:** Das Original ist widerlegt. TOR78 ist ein eigener Befund (Herkunftsfeld `gestalt_quelle`) und gehört nicht in `rund_aus_umriss.py`.
- **Schon versucht?** Teilweise (BS5 "Farbe = eben" scheiterte, `NICHTS_GEBRACHT.md:10`).

### D. Messgerät dokumentiert festhalten, ohne dauerrotes Tor (überarbeitet, Aufwand klein)
- **Was:**
  - Eine Warnung statt eines Schnelltest-Tors, wenn die `finder_version` von Rauschband und Finder abweicht.
  - Einmal die volle Kette auf main mit dem aktuellen Finder, dann die Nullkontrolle neu, dann Vorlauf per `fortschreiben --vorlauf_json` nachmessen (Plan-Schritt 4 in `plan_befunde_1206.md:31`).
  - Eine Zeile "Finder-Wechsel" im Laufbuch.
  - Die Abdeckungsstrafe nicht lockern, sondern die Zonenableitung reparieren.
- **Skeptiker:** Das Original ist widerlegt. Das meiste ist schon gebaut: Epochen, Vorlauf-Nachmessen, Rauschband nach Version (`abweichung_bilanz.py:19-20, 105-108, 170-173`). Ein hartes Tor wäre wegen 23 Finder-Commits dauerrot und würde die Schleife sperren.
- **Schon versucht?** Weitgehend.

### E. Plateau als Messung und Nachtfrage, nicht als Auto-Umschaltung (überarbeitet, Aufwand mittel)
- **Was:**
  - In `abweichung_bilanz.fortschreiben` eine Plateau-Messung: die letzten 3 Einträge mit gleicher `finder_version`, Deltas kleiner als das Rauschband (0,829) oder keine fallende Fleckenzahl.
  - Das Ergebnis geht in genau eine Nachtfrage (`vorab_tor.nachtfrage`), mit Gruppen nach Fleck-Familie, Bauteil und erschöpften Paketen.
  - Der Anschluss von `tools/konvergenz.py` (PLATEAU-Logik) ist billiger als Neuschreiben.
  - `versuche.json` um das Merge-Ergebnis je Agent ergänzen. Test mit Attrappen-Verlauf.
- **Skeptiker:** Das Original ist widerlegt.
  - Eine automatische Umschaltung der Arbeitsquelle entwertet den Finder als Motor.
  - Alternative (a), der Skill `fehlersucher-luecke`, passt nicht, denn bei einem Plateau meldet der Finder viele Flecken.
  - "Wochenlang" ist falsch, es sind 3 Punkte.
  - Die Bündelung nach Ursache ist eine ungeprüfte Annahme.
- **Schon versucht?** Teilweise. Das ist Vorschlag 12 des Methoden-Reviews, `PLAN_KONVERGENZ_SCHWABENTOR.md:119`, `konvergenz.py:3,32,434` und `abweichung_bilanz.py:33,48` (`VERSUCHE_MAX` 2, "erschöpft").

### F. Maßstab k am Exportrand statt im Messrahmen (überarbeitet, Aufwand mittel)
- **Was:**
  - k nur an der Exportgrenze (STL/Druck) anwenden, mit `rahmen_absolut.bezug()` als einziger Quelle.
  - Ein Quer-Test für echte Absolutvergleiche (Pflicht `hoehe_absolut` und `punkte_absolut` für Tore, die DOM1/DGM1/LoD2 gegen Modellhöhen halten). Die k-messenden Werkzeuge kommen auf eine Allowlist (`hoehe_gegen_dom1`, `massstab_hoehe_tor`, `massstab_schild_tor`, `turm_vektor.massstab_probe`).
  - Den Kettenlauf zu TOR80 abwarten und Phantom-Befunde vor und nach zählen.
  - k je Objekt und SfM-Lauf im Register führen.
- **Skeptiker:** Das Original ("Kanonisierung an der Ausrichtung") ist widerlegt. Es kehrt die Nutzerentscheidung vom 30.11. um ("Geometrie bleibt im Kamerarahmen"). TOR80 ist laut `befunde_status.json` schon als gebaut eingetragen (Dach +1,246 m → −0,012 m, Kettenlauf noch offen), die Aussage "offen" ist veraltet. Der Eingriff berührt 82 Tools.
- **Schon versucht?** Teilweise.

### G. Weitere Vorschläge, ungeprüft (nicht vom Skeptiker bewertet)
Reihenfolge nach Prüfer-Priorität. Jeder Punkt hat die Beleglage des Prüfers.
- **Abdeckung und Bauteilzuordnung aus Render-IDs** (Aufwand mittel, nicht versucht in dieser Form). Wirkung: entfernt Phantom-"ungeprüft" und macht Pakete exakt. ANNAHME: Embree liefert die primID ohne große Laufzeitkosten. Nur der Fleck-Teil ist ohne Generatoränderung machbar.
- **Druckfähigkeit als aktives Tor** (mittel). Mindestwand wieder an, KET60 beheben, Mindestmaß 7 cm echt als Baustein-Parameter. Ohne dieses Tor ist "druckfähig und wasserdicht" nicht belegbar.
- **Duldung begrenzen** (klein). Duldete Befunde bleiben als Strafzeile in der Summe. Verstöße gegen die OBERSTE REGEL (TOR78 A) werden nicht geduldet. Der Zeitpunkt ist günstig, weil die Fristen am 09.12. ablaufen. Der Prüfer weist auf das Muster hin: 06.12. offen, nach 20 Minuten wieder geduldet.
- **Endstufen-Tore vom kritischen Pfad nehmen** (mittel). Variante (b): `endmodell_tor` (976 s), `konvergenz` (334 s) und `bestand_tor` (306 s) asynchron nach dem Finder. Nie schlechter als der beste Stand bleibt je Lauf erhalten. Das ist der größte Zeithebel (27 von 102 Minuten), der Gewinn ist ANNAHME.
- **Kamera-Tor modellunabhängig** (mittel). Registriergüte aus dem SfM statt Test am Modell, verworfene Fotos als Umrissbeleg bei mindestens 2 unabhängigen Standpunkten. ANNAHME: Die Registriergüte ist aus den vorhandenen Dateien rechenbar.
- **Allgemeiner Linienzug-, Stab- und Profil-Baustein aus triangulierten 3D-Kanten** (groß). Bedingung für das Münster. Am Schwabentor klein. Das ist die Grenze der Tiefe von etwa 10–15 cm.
- **Kettenrauschen messen** (mittel). Denselben Commit zweimal laufen lassen, vorher KET73 beheben. Ohne diese Messung können Rückschritte wie KET126/127 und TOR130/131 nicht zugeordnet werden.
- **Konvergenzmaß festnageln** (mittel). Fester Fotosatz, Nullkontrolle, KET83 schließen. Überschneidet sich mit D.
- **Zweite, feine Auflösungsstufe des Finders** (groß). Je Ausschnitt `TOL_M` etwa 0,05–0,07 m, `MIN_FLECK` etwa 0,005 m². Wirkung erst nach B messbar.
- **Stille Rückfälle und Bauweise-Rechnung ehrlich machen** (klein). Kein LoD2/DOM1-Rückfall mehr und ein Fremdobjekt-Test. Die Klasse "oberflaeche_wolke" in N zu zählen ist laut Skeptiker bei Vorschlag C nur Bilanzkosmetik, solange keine Fotokanten-Quelle existiert.
- **Bauweise-Tor gegen festen Referenz-N** (klein). Eine feste Elementliste statt der Quote x/N, die bei 94 % gesättigt ist. Die Schummel-Möglichkeit "schlechtes Element entfernen hebt die Quote" ist nur strukturell belegt (63/70 gegen 69/76).
- **k-Quelle für neue Objekte** (mittel). Normteil-Erkennung verallgemeinern und die Streuung als Unsicherheit ausweisen, nicht mitteln. Ohne das wird das Münster wieder zu "Zollstock" (verboten) oder zum Rahmenfehler.
- **Split-Half und Wiederkehr** (klein). Disjunkte Fotohälften, Befunde in beiden Hälften gelten als reproduzierbar. Ersetzt die Handzählung (8 echt, 8 unklar, 8 falsch) der Präzision.
- **Grundriss-Scheibe beheben** (mittel). Elemente mit 3D-Hülle versehen. Voraussetzung für zielgenaue Pakete (AF1 ist in Arbeit).
- **Merge-Pfad härten** (klein). Gemergte, saubere Worktrees vorher entfernen, Indexdateien regenerieren. ANNAHME: Teile davon sind durch den 08.12.-Fix schon erledigt, vorher einen neuen Lauf abwarten.
- **GPU-Auslastung durch Stufenreihenfolge** (groß). Die mögliche Zeitersparnis ist laut Planer-Schranke nur etwa 20 Minuten.

### Widerlegt (Originalfassungen, nur zur Dokumentation)

**W1. "Finder-Recall und Fehlalarm per Einpflanzen messen (Null-Aufbau)" — widerlegt in dieser Form.**
- Hauptgegenargument: Die Beträge 0,07 und 0,15 m und die Klassen "Strebe/Fahne 10–15 cm" und "Relief 5–10 cm" liegen unter `TOL_M` 0,2 m und `MIN_FLECK_M2` 0,04. Recall 0 % ist dort per Bau sicher und keine Messung.
- Weitere Gründe:
  - Der Null-Bezug hängt an der Zonen-Maschinerie (Flächenverlust 2–10 %, Kontrollzonen kippen).
  - Die Fehlalarmquote ist nicht trennbar, weil das reale Modell eigene Abweichungen hat (BL3–BL15, ABW65–69).
  - "Teil hinter Baum" ist eine Foto-Verdeckung und lässt sich nicht einpflanzen.
- Die Methoden-Review W4 hatte das schon als "in dieser Form widerlegt" geführt. Der Kern lebt in B weiter.

**W2. "Deterministische Stufe `fleck_zu_koerper` statt Agent je Fleck" — widerlegt.**
- Hauptgegenargument: Schon versucht und gescheitert. `koerper_schleife.py` baut aus Kantenpunkten Körper. Das Annahmekriterium im Altversuch war die Wolke ("Wolkenpunkte mehr"). band10 und band11 fielen durch (`koerper_schleife_verlauf.jsonl`, 07.12. "kein neuer Kandidat").
- Weitere Gründe:
  - `fehlt_kante` ist nur etwa 15,7 von etwa 44 Schwerepunkten. `versetzt` (21 Flecken, 14,3) und `zuviel_kante` (25 Flecken, 9,5) machen den größeren Teil aus. Der größte Fleck ist `zuviel_kante`.
  - Ein "Finder nur im Kasten"-Modus fehlt (nur `--kameras_wie` und `--kam_teil`).
  - Die Feinstrukturen unter dem Mindestmaß erzeugen Phantome.
  - Ein Kastenbauer für jeden Fleck ist der verbotene Spezialtor-Weg.
- Besserer Weg: Zuerst nach Fleckart priorisieren (`versetzt` und `zuviel_kante`), `koerper_schleife.py` gegen Echtdaten prüfen und das Wolkentor auf Fotofleck-Messung umstellen.

**W3. "Schleife wieder scharf stellen und Reihe an Finder binden" — in dieser Form widerlegt.** Siehe A. Die STOP-Datei ist nicht der Engpass, das Nachmessen ist ein Rechenjob, und der Mechanismus für Epochen existiert.

**W4. "k genau einmal an der Ausrichtung kanonisieren" — widerlegt.** Siehe F. Es widerspricht der Registerentscheidung ("Geometrie bleibt im Kamerarahmen"), bricht die Vergleichbarkeit mit dem Bestand und betrifft 82 Tools.

**W5. "Messgerät einfrieren, Rauschband und Verlauf koppeln" — widerlegt.** Siehe D.
- Das meiste ist schon gebaut.
- Ein hartes Tor wäre dauerrot und blockiert die Schleife.
- Die Lockerung der Abdeckungsstrafe widerspricht der CLAUDE.md-Regel "ungemessen = ROT".
- Die Schwelle 7 cm ohne Herleitung brächte ein neues Messgerät mit eigenem Band.

**W6. "Wolke aus der Gestalt: Kranz-Unterkante und Steinrelief" — widerlegt in dieser Form.** Siehe C. Die Streichung hat keinen Ersatz und würde das Modell verschlechtern. Die TOR78-Verwechslung bleibt bestehen.

**W7. "Plateau-Regel mit automatischer Quellen-Umschaltung" — widerlegt.** Siehe E.

**W8. "Platzabsicherung vor jedem Lauf" — widerlegt.**
- Die 15-GB-Grenze gilt nur für die Datenplatte (Root: 3 GB hart, Aufräumen ab 5 GB).
- KET91 war nur eine Warnung.
- KET90 war eine Bau-Sperre (rc 5, flock). Das hat mit Platz nichts zu tun.
- Ein Platzcheck vor Kette N+1 existiert schon (`job_start.sh:17`, `gesamtkette.py:242`).
- Selbstständiges Löschen oder Umpacken verstößt gegen die Regel "nur nach Ja".

Zu klären bleibt die Ursache von KET90: Wer hielt `/tmp/rcpark_bau_schwabentor-1122.lock`? Das ist ein Reihenfolge-Problem zwischen Kette und Kurzkette.

## 3) Recherche-Funde mit Lizenz und Verkauf

- **DINOv2 als Merkmalsraum-Abweichungskarte** (Eigenbau im Finder, Fleck bleibt Arbeitsliste, keine Gestalt).
  - Lizenz: DINOv2 laut Register Apache-2.0 (`RECHERCHE_VERBESSERUNG_2026-11-17.md:63`), die Gewichtslizenz ist nicht neu geprüft (ANNAHME). DINOv3 hat eine eigene Meta-Lizenz mit Auflagen (Namensnennung, Änderungsvorbehalt).
  - Verkauf: DINOv2 ja unter dem Vorbehalt, DINOv3 nur zweite Wahl.
  - Wo es passt: ergänzender Kanal im Abweichungsfinder. ANNAHME: Der Domänenabstand zwischen grauem Render und Foto ist groß, deshalb zuerst auf Kanten- oder Normalen-Render testen. Messplan: Recall der BL3–BL15 im Rang-Top-N, Nullkontrolle mit 0,5 m verschobener Kamera. VRAM unter 3 GB.
- **Mehrkamera-Abstimmung für Flecken** ("Has Anything Changed?", arXiv 2312.01148, per Suche gefunden).
  - Lizenz: Code-Lizenz nicht geprüft. SAM Apache-2.0 laut Register (`LIZENZ_WERKZEUGE.md:68`).
  - Verkauf: als Eigenbau-Prinzip ja, fremder Code erst nach Prüfung.
  - Wo es passt: Phantom-Filter im Finder (z. B. Phantom KET46). Der Nutzen ist mittel, weil es die Präzision hebt und die Aussagekraft der Summe verbessert. Dem Split-Half aus G ähnlich.
- **CLMAP und IncreLM** (konsistentere 3D-Linien aus COLMAP-Modell).
  - Lizenz: beide BSD-3-Clause. Abhängigkeit pytlsd AGPL-3, nur für Tests.
  - Verkauf: Code ja, die Pipeline nur mit OpenCV-LSD.
  - Wo es passt: Linienzüge. LIMAP ist schon gescheitert (BS61, BS65, `limap_t1-t4` nur Test). Erst die Ursache dort klären, sonst Nutzen gering.
- **Fotoplanung als Überdeckungsproblem** (ILP, Geomatics 5(4) 79, 2025, BIM-gestützt) für die Foto-Anleitung.
  - Lizenz: Eigenbau ja. VIN-NBV (arXiv 2505.06219) und Hestia (arXiv 2508.01014) haben keine belegte Lizenz und sind nicht einsetzbar.
  - Wo es passt: zweite Zielstufe. Das steht schon in `RECHERCHE_BESSER_2026-11-25.md:187-198` (Idee 10, nicht umgesetzt). Rückwärts validieren: Fototeilmenge wählen und prüfen, ob der Fleckenstand gleich bleibt. Erst nach Konvergenz des Schwabentors.
- **PlanarSplatting, AdaptivePS, LiP-Map.**
  - Lizenz: nicht belegt (Repo 404, LiP-Map ohne LICENSE).
  - Verkauf: nein.
  - Wo es passt: höchstens später als Gegenprobe. Es besteht die Gefahr, dass die Gestalt aus Mono-Tiefenpriors statt aus Fotokanten kommt.
- **Mitsuba 3 / Dr.Jit** (Projective Sampling).
  - Lizenz: Register "BSD, ungeprüft", das Netz war am 08.12. nicht erreichbar.
  - Nutzen: gering. Das Scheitern bei BS38/93/114 war Überanpassung des freien Netzes und kein Gradientenproblem.
- **S23DR-Dach-Wireframe** (arXiv 2606.02406).
  - Nicht einsetzbar: Training auf Wohnhäusern, die Punktwolke als Gestaltquelle ist ein Regelverstoß, keine Gewichte-Lizenz belegt.

## 4) Drei nächste Schritte

1. **Sofort startbar (lesend, kein Rechenjob):**
   - Agentenauftrag in einem Satz: "Zähle für die Blindprüfer-Befunde BL3 bis BL15 aus `python3 -I tools/befund_status.py liste` mit `modelle/schwabentor-1122/audit/abweichungen.json`, in welchen ein Finder-Fleck im Umkreis von 0,8 m (`BUENDEL_M`) der Lage liegt, und gib je Befund Art, Abstand und Foto-Anzahl zurück, ohne die Befunde an Agenten weiterzugeben und ohne die Auto-Schleife zu starten."
   - Skill laden: `fehlersucher-luecke`. Die Zielregel ist die OBERSTE REGEL (nur Fotokanten, keine Wolke).
2. **Heute, vor Ablauf der Duldung am 09.12.:** den Zustand der 10 offenen Tor-Befunde für die RÜCKSCHRITT-SPERRE (`python3 -I tools/kurzkette.py sperre /home/oem/git/rc-park`) und TOR78 mit dem Nutzer klären, dann die Nachtfrage für den Platz der Kurzkette stellen (Löschen nur nach Ja). Erst danach startet der Nutzer die Schleife mit dem Befehl aus `auto_schleife.py bereit`.
3. **Nach dem Start der Schleife und einem vollen Kettenlauf:** die Nullkontrolle des Finders neu rechnen, den Vorlauf `auto12051636` mit dem aktuellen Finder nachmessen (`fortschreiben --vorlauf_json`) und die Plateau-Messung aus E als Nachtfrage einbauen. Parallel dazu die Kranz-Unterkante per Untersicht-Sweep aus Fotos messen (C) und danach "wolke" als Quelle streichen.

## Lauf 2 (08.12. 13:10, Frage 'Doktern wir an Einzelfixes?')

# Methoden-Review Schwabentor, Stand 08.12.2026

Mein grosser Meister, kurze Antwort auf Ihre Frage: Ja, im Kern doktern wir an Einzelfixes. Aber nicht, weil es kein Messgeraet gaebe. Es gibt zu viele, und sie sind nicht verbunden. Die Konvergenzreihe ist seit 05.12. nicht fortgeschrieben (Finder-Summe 46,7 -> 41,6 -> aktuell 44,1, im Rauschband). Die Foto-F1 ist ueber rund 40 Laeufe flach (Sued 0,377 -> 0,389, West 0,475 -> 0,429, Ost 0,371 -> 0,350). Gleichzeitig entstanden seit 06.12. rund 278 Commits, etwa 149 davon "fix" oder "tor".

Hinweis zur Belegtiefe: Ich habe nur die Pruefer- und Skeptikerberichte ausgewertet und nichts selbst nachgelesen. Zahlen und Fundstellen stammen aus diesen Berichten. Wo ein Pruefer nichts belegen konnte, steht ANNAHME.

## 1) Groesste Schwaechen (Fehlerliste zuerst)

1. **Drei Messlatten laufen unverbunden und rot, ohne gemeinsames Urteil.** Das sind Bauweise x/N (Zaehlregel), Bestenlisten-Tor (23 Regionen) und Bestand-Zonen-F1. Dazu kommt die Finder-Summe, die nur gepaart je Foto zaehlt. Ein Fix wird in der einen Welt belohnt und in der anderen bestraft (Beleg: TOR63, TOR72, KET76). Bauweise 61/65 gegen 62/66 hat dazu zwei verschiedene Nenner und ist daher nicht direkt vergleichbar.
2. **Der Bezugsstand altert und wechselt.** Beispiele: KET54 (3 statt 8 Fotos im Bestand), KET83 und TOR63 (Bestwert auf falscher Geometrie). Der Skeptiker nennt veralteten Bezug und echte Seiteneffekte als Hauptursache der Rueckschritte (TOR60/61/63/75).
3. **Rauschen ist nicht die Hauptursache.** Der Finder ist deterministisch. Wiederholung und umgekehrte Reihenfolge sind bit-gleich (planer.md:69, Rauschband Restwert 0,0, Summe +-0,829). Die Streuung kommt aus dem Fotosatz. Der Vorschlag "mehr Nullmessungen" trifft also nicht die Ursache.
4. **Das Messgeraet wandert.** `finder_version` wechselte mehrfach (None, a3bdf0568de4, 8c12d061a040 im Rauschband, heute 9abff42e2d5d). Jeder Wechsel bricht die Epoche. Das Rauschband gehoert zu einem alten Finder, das Urteil faellt dann auf "Band 0" oder "kein Urteil". Der Verlauf endet am 05.12.
5. **Der Finder-Recall ist unbekannt.** Die ~55 % stehen nur im Auftrag, keine Datei belegt sie (ANNAHME). Das einzige Messgeraet (Einpflanzen gegen das Original) wurde widerlegt (W4: Betraege <= 0,2 m liegen unter TOL_M 0,2). Ohne Recall beweist "Summe sinkt" nicht, dass das Modell besser wird. 25 von 132 Befunden haben kein Bauteil, 22 sind "ungeprueft".
6. **TOL_M 0,2 m liegt ueber der Zielqualitaet.** Das sind etwa 2,3 mm in H0. 45 von 159 Kameras haben kein Kamerarauschen (None). Glatte Flaechen, Relief frontal und duenne Teile sind Blindstellen.
7. **Die Kette ist zu langsam fuer Einzelurteile.** Eine Pruefung dauert 32-50 min, ein voller Lauf rund 95 min bis 2,5 h. Der Stufen-Cache war bis 07.12. nie aktiv (7 von 70 Treffern, Umgebung nicht vererbt). Folge: Fixes werden gesammelt gemessen, ein Rot ist keinem Commit zuordenbar.
8. **Die Nachtkapazitaet verpufft.** Leerlauf 07./08.12.: GPU nur 35 von 565 min aktiv, Mittel 9,4 von 28 Kernen. rcdaten ist zu 99 % belegt.
9. **Es fehlt ein Flach-Abbruch im Code.** Die Regel "2 flache Laeufe = Methode wechseln" steht nur in der Memory und nicht in `auto_schleife.py` (ANNAHME aus grep, nicht im Detail geprueft).
10. **Quellen-Grauzone.** `relief_aus_fotos_mono.py` (Depth Anything, Massstab aus Scan-Relief) ist nicht eindeutig regelkonform (Z.5-10). Die Schalter `MIT_WOLKENREST_*` und `RCPARK_TURM_ALT` liegen noch im Code, bisher aus (bauweise_bilanz: 0 lod2, 0 huelle). Ein Schalter-Audit ist nicht belegt.
11. **Druckmass ist nur Endpruefung.** Es laeuft kein Messwert je Aenderung mit (BL13, Paket D: 11-cm-Schale).

Gut (kurz): Der Finder ist zonenfrei und regelkonform und hat viele Gegenproben. Die gepaarten Tore existieren bereits (`aenderung_foto_tor.py`, `bestenliste_tor.py`, `abweichung_bilanz.py` mit Rauschband, Epochenbruch und Strafe fuer "ungeprueft"). `bauweise_bilanz` zeigt 62/66 als `vektor_fotomass`, 0 raster, 0 lod2. Der Massstab ist zentral entschieden.

## 2) Rangliste nach Wirkung auf die Konvergenz

Das Skeptiker-Urteil faellt hart aus. **Alle vorgelegten Vorschlaege wurden in ihrer Originalform widerlegt**, meist weil sie schon gebaut sind oder die Ursache verfehlen. Unten steht jeweils die Fassung, die uebrig bleibt.

**Rang 1: Vorhandene gepaarte Tore zu EINEM Urteil je Aenderung buendeln (nicht neues Tor bauen).**
- Was: `aenderung_foto_tor` und `bestenliste_tor` (gegen frisch gemessenen Bezug), Bauweise als gepaarte Differenz je Bauteil mit gleichem Nenner und Zonenliste, und Finder-Rest zusammen in eine Ergebnisdatei mit Ampel je Region. Die Tore sind schon in `kurzkette.py:17,351` und `gesamtkette.py:2029-2048` eingebaut. Ein Bezugs-STL je Epoche, SHA und Finder-Hash im Namen.
- Warum: Beleg sind die drei unverbundenen Messlatten (Skeptiker zu "Tor A" und zu Messfundament).
- Aufwand: mittel.
- Skeptiker: "Finder-Summe plus Restwert als neues Tor" **widerlegt**, weil `aenderung_foto_tor` es schon gepaart tut. TOR124 zeigt, dass die Summe fiel (47,36 -> 44,14), waehrend das Nord-Vordach flach wurde. Das Buendeln **haelt**, Hauptgegenargument: Der Restwert misst Kanten, nicht Bauweise. Ob die Finder-Summe die Rueckschritte der Tore spiegelt, ist **ungeprueft**.
- Schon versucht: Teile ja, Buendelung nein.

**Rang 2: Bezugsstand versionieren und gegen frisch vermessenen Vorstand vergleichen.**
- Was: Je Bauteil oder Region den Bestand mit Fotosatz, Kamerastand und Codestand ablegen. Bei abweichendem Satz neu messen statt vergleichen.
- Warum: Veralteter Bezug ist laut Skeptiker die Hauptursache (KET54, TOR63, TOR75). ANNAHME: Ein Teil der 23 roten Regionen ist Satz-Unterschied.
- Aufwand: mittel. **ungeprueft** (nur im Skeptiker-Gesamturteil als besserer Weg genannt).
- Schon versucht: KET83 und M5 nur teilweise.

**Rang 3: Messgeraet einfrieren statt bei jedem Wechsel alles nachzumessen.**
- Was: `finder_version` als Epoche pinnen (Schnelltest), Finder-Fixes in einem Zweig sammeln und per bewusster Eichung einfuehren. Die Eichung besteht aus Bestands-STL und letztem Lauf nachmessen (je ~356 s), einem Determinismus-Lauf und dem Eintrag mit `--vorlauf_json`. Ohne passendes Band wird der Merge verweigert statt "Toleranz 0".
- Warum: Die Originalidee "bei jedem Wechsel automatisch alles nachmessen" ist **widerlegt**. Es braeuchte etwa 30-40 min extra je Finder-Fix, und "reine CPU" ist falsch, weil der Finder SegFormer auf GPU braucht (JOB_GPU_MB 1800).
- Aufwand: klein bis mittel. Skeptiker: Die gepinnte Fassung **haelt** mit dem Gegenargument, dass sie die Tor-Rueckschritte nicht abdeckt.

**Rang 4: Fleck-Triage vor dem Bauen, AF1 fertigstellen.**
- Was: Die 51 `fehlt_kante` (Schwere 15,7 von 44,1) nach `rel_teil`, `flach` und `farbkante_probe` in Relief/Fuge und echte Geometrie trennen. Nur die 9 mit Schwere > 0,5 gehen an vorhandene Bausteine (`linien_bauteile`, `ebenen_bauplan`, `baukasten_gen`). Fehlt die Tiefe aus mindestens 3 Blicken, gibt es einen Fotoauftrag.
- Warum: Alle 51 tragen schon ein Bauteil (Ortsteine, Eckquader). Sie sind meist Relief oder Fugen (methoden_review_20261205.md:199: Median 0,113 m2).
- Aufwand: klein.
- Skeptiker: "Generischer `fleck_koerper`" **widerlegt**. LIMAP als Gestaltzwang schlug fehl (BS61/BS65), und das Werkzeug dupliziert vorhandene Bausteine. Die Triage **haelt**, ist aber noch nicht gelaufen (ANNAHME fuer die Verteilung).

**Rang 5: Finder-Recall messen und Befund-Ort erzwingen.**
- Was: Null-Aufbau mit eingepflanzten Fehlern >= 0,3 m je Klasse (duenn, Uebergang, Relief, Verdeckung) in `tests/schleife_einpflanzen.py`. Das Ergebnis geht als eingefrorenes `recall.json` je Finder-Version ein. Der Befund-Ort ist Pflichtfeld (AF1). Ein Probelauf mit 2 Klassen x 1 Betrag genuegt zum Start.
- Aufwand: mittel. **ungeprueft**.
- Schon versucht: Die alte Form ist widerlegt (W4), die neue nicht gelaufen.
- Pflicht: Die verdeckte Abnahmeliste wird nicht angefasst.

**Rang 6: Flach-Kriterium in `auto_schleife.py`.**
- Was: Liegt die gepaarte Gesamtgroesse in 2 gemergten Runden im Band, startet statt des naechsten Fleck-Agenten eine Finder-Recall-Runde und ein Methoden-Review. Der Agent-Vorrat wird gedeckelt.
- Aufwand: klein. **ungeprueft**, braucht Rang 1.

**Rang 7: k einmalig am Rahmen anwenden.**
- Was: `ausrichtung_massstab_korrigieren.py` in die Kette haengen (Aehnlichkeit um c, Kameras mit, Rueckprojektion bleibt gueltig). Nur noch ein Rahmen.
- Warum: Das vorgeschlagene zweite Absolut-Mass neben dem Rahmen ist **widerlegt**. Es dupliziert den Bezug genau wie TOR80 und trifft die heutigen Rueckschritte nicht (`hoehen_angleich` rechnet im Rahmen ohne k). Die Wirkung ist klein, ein Inventar ist vorher noetig.
- Aufwand: mittel.

**Rang 8 und darunter, alle ungeprueft.**
- **Cache zum Standard.** Erst bitgleicher Doppellauf mit `tools/lauf_bitgleich.py`, dann Default. Gewinn ANNAHME.
- **Druckmass-Tor** (Teilnetze, Wand unter 0,07 m, Splitter) je Aenderung, Aufwand mittel.
- **Schalter-Audit** (`MIT_WOLKENREST_*`, `RCPARK_TURM_ALT`) plus Mono-Tiefe als eigene Klasse, Aufwand klein.
- **Vorab-Platz- und Leerlaufgarantie** (`vorab_tor.py` als Pflichtvorspann). Das Loeschen kalter Daten braucht Ihr "Ja".
- **BACovariance statt pauschalem TOL_M**, Aufwand gross.
- **Blindstellen-Katalog** als Regression.
- **Dreieck-Label** fuer Befund -> Bauteil, Aufwand mittel.
- **Muenster-Stresstest an einem Teil**, nur als Messung (Muenster ist laut Roadmap "nein").
- **Familien-Registry duenner Teile.**

**Widerlegt, nicht weiterverfolgen:**
- `fleck_koerper.py` (ein neues Bauwerkzeug ist ein weiterer Generator von Aenderungen).
- Bau-Delta mit Teilgraph und Finder-Sichtkegel. Das widerspricht der METHODE (zonenfreier Finder). TOR103 zeigt, dass Teilbau selbst Rueckschritte erzeugt. Die 32-50 min liegen nicht im Bau (bauen 227 s gegen konvergenz 334 s, bestand_tor 306 s, fassaden_kette 231 s).
- Holm-/Bonferroni-Fehlerbudget fuer die Bestenliste. Die Regionen sind abhaengig, `MELDE_M` 10 m ist empirisch, und die Nullkontrolle ist per Konstruktion 0.
- Wilcoxon-Summe als einziges Merge-Kriterium (TOR124: lokaler Rueckschritt geht in der Summe unter).
- Neue Nullmessung auf main (existiert, `abweichung_rauschen.py`).
- Zweites zentrales Absolut-Mass.

**Gesamtbefund (Aussenstehender, Stand der Technik):** Ein fest eingefrorener Holdout-Satz aus Fotos und Wahrheit mit festen Kameras, eine gepaarte Auswertung je Aenderung in Minuten, und ein hermetisches, inhaltsadressiertes Build-System statt gespurter Abhaengigkeiten. Bei uns sind die Bausteine weitgehend vorhanden. Es fehlen Verbindung, Pinnung und Disziplin.

## 3) Recherche-Funde (Lizenz, Verkauf)

- **PyTorch3D** (BSD-3) oder **Mitsuba 3** (BSD-3 plus Enhancements-Klausel). Verkauf ja. Nutzung als Parameterfit je Bauteil (3-9 Parameter, Holdout-Foto-Verlust). Freie Vertices (BS38/BS93/BS114) scheiterten an Ueberanpassung. Die Parametervariante ist nicht versucht, ANNAHME: Gewinn nur bei Dreh- und Extrusionsteilen. nvdiffrast ist NC, nicht nehmen.
- **Line3D++** (MPL-2.0, als eigenes Programm). Verkauf ja, CPU reicht. Es triangulierte 3D-Linien aus SfM-Kameras ohne Wolke, passt zu "Unbekanntes generisch aus Fotokanten". Es liegt im Register als "ungeprueft", Messung offen, aeltere Textformat-Warnung beachten.
- **GT-LOD3 Benchmark** (CC BY 4.0), als externe Wahrheit nur zur Gegenprobe. Passt zu Rang 5 (Finder-Recall), nie als Gestalt. Noch nicht heruntergeladen, Drohnenbilder ANNAHME problematisch.
- **IncreLM** (BSD-3, Repo). Pipeline nur mit OpenCV-LSD oder geprueften Matchern, weil pytlsd AGPL und der SuperPoint-Rueckgrat von GlueStick NC ist. Niedrige Prioritaet.
- **DINOv2-Merkmalsdifferenz** als Recall-Hebel fuer den Finder (Change Detection 2509.11292). Lizenz der Gewichte ungeprueft, das 3D-Fundament (VGGT/DUSt3R) ist NC, also nur Test.
- **NBV mit 3DGS-Unsicherheit** (FisherRF, SA-ResGS) und **LiP-Map**, **NEAT**: NC-Basis oder ohne LICENSE, nein.
- **SuperDec**: verletzt die OBERSTE REGEL, solange die Eingabe eine dichte Wolke ist. Nicht verwenden.
- **LoD-Loc v3** nur als Lage-Gegenprobe, kein Hebel gegen die Rueckschritte.

## 4) Drei naechste Schritte

1. **Sofort startbar, nur lesend und ohne GPU:** Ein Agent (sonnet, Skill `fehlersucher-luecke`, Regel Gestalt-aus-Fotokanten genannt) wertet die 23 roten Bestenlisten-Regionen und die Bauweise-Roten (int1208e, int1208b) aus. Er prueft je Region Fotoanzahl, Fotosatz, `kam_hash`, `finder_version`, Bezugsdatum und Commit-Zuordnung und ordnet sie als "echter Rueckschritt" oder "Satz-/Bezugs-Artefakt" ein. Er trennt ausserdem die 51 `fehlt_kante` in Relief/Fuge gegen echte Geometrie. Ergebnis ist eine Liste, die die zentrale ANNAHME (Rueckschritte sind Bezugs- und Messlatten-Artefakte) beweist oder widerlegt.
2. **Danach:** Die gepaarten Tore zu einer Ergebnisdatei mit Ampel je Region bündeln (Rang 1), mit gepinntem Bezugs-STL je Epoche und Messsatz-Kennung (Rang 2). Finder-Epoche pinnen und die Eichung einmalig in einem GPU-Fenster ohne Kette durchfuehren (Rang 3).
3. **Dann:** Recall-Probelauf (Rang 5, 2 Klassen x 1 Betrag) und das Flach-Kriterium in der Schleife (Rang 6). Bis dahin wird nicht weiter an Einzelfixes gearbeitet, die dieselbe Ursache haben.

Kein Vorschlag nutzt Wolke oder LoD2 als Gestalt. Es wurde nichts veraendert, committet oder gerechnet.

## Erkenntnisse der Hauptsitzung 08.12. (Stand 13:15, ANNAHME wo markiert)
- Einzelfix-Muster belegt: int1208e (Traufkante hoehen_angleich) 61/65, 19 Regionen rot; int1208b (+ West-Fix fassade_ortho 74be328d5, ANZUG_KOERPER_MAX_M 0,02) 56/60, 23 rot, Gesims f00 + Oeffnungen f00/f01 verloren (Lese-Agent: Fix erklaert ~2/3, Rest Stufen-Cache 70 gegen 79 Stufen, ungeprueft). Test gruen, Kette rot: der Test mass nur f03-Hoehe.
- Jede Aenderung wurde nach 32-50 min Kurzkette an wechselnden Messlatten beurteilt (Bauweise x/N mit wechselndem N, Bestenliste, Bestand-F1, Finder-Summe); Bezug stand_20261207_103053 vor TOR127 veraltet -> Kette dauerrot ohne Urteil.
- Messgeraet Recall: 6/11 = 55 % nur grob (finder_recall.md, Branch finder-recall-1208); Werkzeug `finder_recall.py` + Feld `ort` gebaut (finder-recall-ort-1208), Kette ruft es noch nicht auf.
- Beschleunigung: gemessen kritischer Pfad 17,4 min von 22,9 min Stufenzeit (Wandzeit 31,9 min mit bestenliste_tor 465 s); gestriges Vorziehen netto nur 98 s, Ursache Plan (6,1 min) + VRAM-Wartezeit; Kettenblock-Vorziehen gebaut (kette-parallel-1208, Schalter RCPARK_VORZIEHEN_BLOCK, Gegenlauf offen).
- Betrieb: Warter nur mit run_in_background (Hook warter_waechter); RAM-Buchung Limit = 85 % MemTotal (13336 MB), parallele Agenten-Messjobs blockieren die Kette ueber Buchung.
- Recherche (modelle/RECHERCHE_STAND_DER_TECHNIK_1208.md, Branch recherche-1208): Render-Foto-Vergleich in der Literatur ohne belegte Aufloesung < 10 cm; Bausteine DINOv2-Merkmalsdifferenz, Masken-Ausbreitung, Linien-Gegenprobe; Lizenz DINOv3 unklar -> DINOv2.

## Lauf 3 (rekursiv, 08.12. 13:20) - Synthese

#### Methoden-Review, dritter rekursiver Lauf (08.12.2026)

Mein grosser Meister, das ist die Zusammenfassung des dritten Laufs. Er stützt sich auf vier Prüferberichte, die Skeptiker-Urteile und die Recherche. Ich habe nur gelesen und zusammengefasst. Nichts wurde gerechnet oder geändert.

Der Kernbefund vorweg. Der gewünschte "feste Fotosatz, Ampel je Region"-Rahmen ist in großen Teilen schon gebaut: `bestenliste_tor.py` und `aenderung_foto_tor.py` laufen mit dem Finder-Lineal. Es fehlen drei Dinge:
- die Bündelung zu einem Urteil,
- die Trennung von neuem und geerbtem Rot,
- der Rückblick-Beweis.

Die rückblickende Validierung (Auftragspunkt 3) konnte ich nicht rechnen, weil der Finder nie auf den Kurzketten-STL lief. Sie ist Schritt 1 des Plans.

#### 1) Größte Schwächen der Methode gegen das Ziel

1. **Der Finder ist der Motor, läuft aber nicht in der Kurzkette.**
   - `gesamtkette.py:2008` startet ihn nur bei `not TEILLAUF and not _TB`. `kurzkette.py` ruft `abweichungsfinder.py` nie auf.
   - Die `abweichungen.json` in den Kurzketten-Ordnern ist eine veraltete Kopie aus dem Repo-Stand. Sie hat in `_093418` bis `_131056` stets `stl_sha1 2d89b781`, `finder_version 9abff42e`, 132 Befunde und 44,14 Summe. Die echten Kurzketten-STL haben andere Hashes: `b8735ab9` in `_105634`, `9b9b7955` in `_120747`.
   - Folge: Die Frage, ob der Finder die heutigen Rückschritte gefunden hätte, ist nicht beantwortbar.
   - Einschränkung vom Skeptiker: `bestenliste_tor.py` (`kurzkette.py:349-370`) misst das neue STL schon je Kamera mit dem Finder-Lineal. Es fehlen nur das Restwert-Delta und der Fleck-Abgleich.
   - `auto_schleife.py:536` setzt `konv=None` bewusst. Der Kommentar dort lautet: "Urteil im nächsten vollen Lauf".

2. **Die Summe der Flecken-Schwere taugt nicht als Konvergenzgröße.**
   - Im Verlauf sinkt sie von 46,73 auf 41,59, bei 77 → 89 Flecken. Das Rauschband ist ±0,83, der Gewinn über 5 Läufe beträgt 5,1.
   - Der heutige Finder meldet 110 Flecken auf 141 Fotos. Die Fleckenzahl steigt also durch Finderversionen, nicht durch das Modell.
   - Die Top-10 tragen 30 % der Summe. 57 von 110 Flecken tragen nur 19 %.
   - TOR124 (Vordach flach) ließ die Summe sogar von 47,36 auf 44,14 sinken.
   - "Weniger/kleinere Flecken" in CLAUDE.md ist daher nicht belegbar.

3. **Rot ist Dauerzustand.**
   - Die Bestenliste zeigt 20, 19 und 23 rote Regionen. Die Überlappung der Rot-Regionen zwischen `_105634` und `_120747` beträgt 13/19 und 14/23.
   - Das gilt nur bei einem 3-m-Radius. Bei 1 m sind es 5/19 und 5/23.
   - Der Skeptiker widerspricht der Deutung als "Basisniveau": Rot heißt "schlechter als der beste bekannte Stand je Region". Wiederholtes Rot ist ein offener Rückschritt, kein Rauschen. Er bleibt aber unterscheidbar nach NEU durch diesen Fix, GEERBT und gleich/besser.

4. **Das Urteil der Kurzkette ist auf gemischtem Stand nicht sauber.**
   - `_120747`: `fassade_ortho.py` wurde geändert, `mono_messkoerper` ist "nicht teilbar, nicht geprüft", und `kanten` und `stoermaske` sind veraltet.
   - Der Plan lief dort 63 statt 41 Stufen. 22 zusätzliche Stufen liefen, darunter `bauplan_oeffnungen_aussen`, `bauplan_sweep_f00..f07` und `fenster_ortho`.
   - Der Nenner N fiel von 66 auf 60. Ob der Rückschritt echt oder Mischzustand ist, ist nicht trennbar.
   - Die Zuordnung "70 gegen 79 Stufen = Cache" ist falsch. Der Cache ist im Teilbau aus (`gesamtkette.py:198`). Die Ursache ist die Plan-Ausweitung.

5. **Vergleichbarkeit der Läufe ist nicht gesichert.**
   - Gleicher Commit `488573c` ergibt Bauweise 63/67, 62/66, 62/67 und 62/67.
   - 5 von 19 Kurzketten-Ordnern sind Abstürze (rc 1-3), 3 weitere dauern unter 7 min.
   - Die Laufzeit schwankt um den Faktor 1,5 bis 1,7, nämlich 31,9 gegen 49,5 min. Bei `_120747` stehen Swap bis 8,2 GB und PSI-cpu-Zuwachs 825 s gegen 8 s im Vergleichslauf. Der Skeptiker warnt, dass die Läufe nicht vergleichbar sind (70 gegen 79 Stufen, anderer Code). Die Wirkung eines Slice-Umbaus ist unbelegt.

6. **Die Auflösung liegt über dem Ziel.**
   - `rest_m` hat Median 0,30 m. `TOL_M` ist 0,2 m und `MIN_FLECK` 0,04 m². Das Druck-Mindestmaß beträgt rund 7 cm.
   - Gesims (0,18 m), Fensterrahmen und Relief liegen unter der Finder-Toleranz. Der Finder ist dafür per Konstruktion blind.
   - 18 von 159 Fotos fallen im Kamera-Tor heraus. Das ist ein möglicher Selektionsbias.
   - Die Annahme "ein Teil von `rest_m` ist Registrierfehler" ist ungemessen.

7. **Der Recall ist nur grob gemessen.**
   - Auf dem Branch `finder-recall-1208` stehen 6 von 11 bestimmbaren Befunden, mit Teiltreffern 7 von 11. 5 von 16 haben keinen Ort. Die Zonenkisten sind geschätzt und milde. Die Befunde stammen vom 30.11.
   - Nicht gefunden sind: BL14 (Fensterrahmen), BL15 (Decke), ABW65 (Uhr, per "zeitveränderlich" ausgenommen), ABW67 (Ausladung 0,09 m < `TOL_M`) und ABW69 (Dach etwa 1 m zu hoch, kein Fleck).
   - Die Zahl 55 % ist belegt, aber grob und noch nicht in main. Sie ist kein Gültwert. Die Präzision ist nur per Handsicht gesichtet, ungefähr 1/3 echt.

8. **Es gibt keinen generischen Weg vom Fleck "fehlt, kein Bauteil" zur Geometrie.**
   - Jeder Fleck wird ein Agenten-Zyklus. `ebenen_schleife.py` ist standardmäßig aus.
   - Der Linienbaustein kennt nur waagerechte Linien (`linien_bauteile.py:2`).
   - Die Pfostenlage geht laut `METHODE_EBENEN_BAUPLAN.md:36-37` schon, die Breite kaum.

9. **Die Wolke formt noch Gestalt.**
   - `rund_aus_umriss.py:1046-1062` nutzt `wolke` als Quelle der Kranz-Unterkante.
   - `relief_aus_fotos_mono.py` nimmt den Maßstab aus dem Scan-Relief. TOR78 ist bis 09.12. geduldet.
   - Die Bauweise-Quote 62/66 ist dadurch geschönt.
   - Der Skeptiker bestätigt: ein sofortiges Streichen wäre ein Rückschritt (0,75 m statt etwa 0,45 m).

10. **Weitere Risiken.**
    - Beim Bauweise-Tor schwankt der Nenner N (60 bis 67). Weglassen von Teilen kann die Quote heben, ein Missbrauch ist aber nicht belegt.
    - Die Druckfähigkeit ist kein aktives Tor: `MIT_MINDESTWAND` steht auf Standard aus, es gibt 23 982 Kneifkanten, WASSERDICHT 0.
    - Der LoD2-Rückfall in `dach_bauen.py` (ca. Z.160-175) ist für ein zweites Objekt ohne Maßliste offen.
    - Der Plattenplatz ist knapp (rcdaten 100 %, 17 GB frei, 5,7 GB je Kurzkette).
    - Die k-Korrektur wird je Werkzeug erinnert. Nur 8 von 224 Treffern nutzen `rahmen_absolut` (grobe Zählung).

#### Was haben die Läufe 1+2 übersehen oder falsch?
- "Recall 55 %" stand als unbelegt. Eine Zählung existiert aber auf einem Branch, der nicht in main ist.
- "149 von 278 Commits" ist unbelegt. Der Schleife-Prüfer zählte 277 seit 06.12., davon 148 mit "fix/tor" im Betreff. Das ist eine Obergrenze (lockere Regex).
- "Cache 70 gegen 79 Stufen": Die Stufenzahl ist belegt, die Ursache ist falsch zugeordnet (siehe Punkt 4).
- "Rauschen ist nicht die Ursache" gilt nur für den Finder auf festem STL, nicht für die Kette.

#### Hilft die Widerlegung aller Vorschläge der Methode?
- Sie schützt gegen Einzelfixes. Fast jeder Vorschlag war schon teilweise gebaut oder wiederholte Versuchtes (BS61/65, Triage-Falle vom 01.11.).
- Sie blockiert aber, wenn "widerlegt" zu "nicht tun" wird, ohne dass die eine Messlücke geschlossen wird.
- Alle Skeptiker-Urteile enden im selben Muster, und das ist die eigentliche Methodenänderung: erst messen, nicht bauen. Wiederverwenden statt neu bauen. Ein Urteil bündeln statt ein viertes Tor.
- Die Kritik ist hilfreich, weil sie auf diesen Weg konvergiert. Sie blockiert nur, wo der Beweis nicht erbracht werden kann, weil die Kette läuft.

#### Retrospektive Validierung, Stand der Belege
- `kurz_20261208_105634` (int1208e):
  - Die bestehenden Tore meldeten die Rückschritte: Bauweise 61/65 < 62/66, Fenster f03 West (0,45 × 0,98 m) fehlt, Bestenliste 19 Regionen schlechter.
  - Fenster f03 West entspricht BL14, die der Finder schon als Blindstelle hat.
- `kurz_20261208_120747` (West-Fix `74be328d5`):
  - Bauweise 56/60, `linie_gesims f00` (12,17 × 0,18 m, unter `TOL_M`) fehlt, Relief w02 0,53 → 0,26 m² (eine Flächenänderung, kein Versatz ≥ 0,3 m), Bestenliste 23 Regionen schlechter.
  - Der Finder wäre dafür vermutlich blind gewesen (ANNAHME, ungeprüft). Eine Per-Bauteil-Bauweise-Differenz trifft diese Klasse.
- TOR124: Die Summe fiel trotz flachem Vordach. Der Finder-Gesamtwert hat es nicht gezeigt. Ob eine Regions-Ampel es zeigt, ist ungeprüft.
- TOR127 und `hoehen_angleich`: nicht untersucht.
- Gewinne TOR130/131: in den Berichten nicht belegt. Ob sie anerkannt würden, ist ungeprüft.

#### 2) Rangliste der Verbesserungen nach Wirkung auf die Konvergenz

Alle ursprünglichen Vorschläge sind vom Skeptiker widerlegt oder unter "ungeprüft" geblieben. Die "Haelt in geänderter Form"-Punkte nutzen jeweils den "besseren Weg" des Skeptikers.

#### Halten in geänderter Form
1. **Rückblick-Messung, dann ein gebündeltes Region-Urteil (aus den Vorschlägen "Finder in Kurzkette" und "Finder in Merge-Pfad").**
   - Was: Zuerst den Finder mit `--kameras_wie` auf die STL von `_105634`, `_120747` und dem Bestand laufen lassen. Dann die vorhandenen Ergebnisse von `bestenliste_tor`, `aenderung_foto_tor` und der Bauweise-Differenz je Bauteil-ID in einer Ampel je Region bündeln. Die Zustände sind NEU, GEERBT und gleich/besser, der Radius ist 1 m.
   - Warum: Die Lücke ist Beleg (Punkt 1). Die Wirkung ist nur ANNAHME, solange die Rückblick-Messung fehlt.
   - Aufwand: mittel (etwa 6 min GPU je STL, nach Kettenende).
   - Skeptiker: Der Vorschlag "Finder in Kurzkette" ist widerlegt, weil `bestenliste_tor` es schon tut. Hauptgegenargument: Die Wirkung ist unbelegt und die Messgröße "Übereinstimmung mit dem vollen Lauf" ist zirkulär. Der Vorschlag "Finder in Merge-Pfad" ist widerlegt, weil `konv=None` bewusst gesetzt ist und "Zielfleck kleiner" ein Einzelfleck-Tor wäre. Die geänderte Form ist die Rückblick-Messung mit Abnahmetest (Recall und Falsch-Rot an 5-6 Fällen), zuerst nur als Warnung.
   - Schon versucht: teilweise (`methoden_review_20261205.md:135`, Punkt 7, "ungeprüft").

2. **Gültigkeit je Region statt global (aus "Kurzkette gibt KEIN URTEIL").**
   - Was: Regionen, die eine veraltete oder nicht teilbare Stufe liest, werden grau (ungeprüft). Die übrigen Regionen bleiben wertbar. Änderungen an Wurzelwerkzeugen (`fassade_ortho`, `stoer_sicht`, `kantenstufe`, `foto_stoermaske`) gehen in den vollen Lauf.
   - Warum: Das globale UNGUELTIG hätte 18 von 18 Kurzketten betroffen, weil `veraltet_nicht_nachgezogen` nie leer ist (3 bis 25 Stufen).
   - Aufwand: klein bis mittel.
   - Skeptiker: Das Original ist widerlegt, "wurzelgetreu" ist nach `kurzkette.py:221-236` nicht ausführbar. Der Mischzustand-Anteil am Rückschritt ist per A/B-Lauf zu messen.
   - Schon versucht: teilweise (die Anzeige existiert, `kurzkette.py:245`).

3. **Recall-Zählung einhängen, statt Synthetik und Einpflanzen auszubauen (aus "Finder-Recall mit echter Wahrheit").**
   - Was: `tools/finder_recall.py` (Branch `finder-recall-ort-1208`) in die Kette einhängen. Den Ort der 5 ort-losen Befunde per Fototriangulation ergänzen. Synthetische Fälle nur als CPU-Testfälle in `test_abweichungsfinder.py` (Versatz 0,3/0,6 m, Entfernen 0,5 m, Kontrolle unter `TOL_M`).
   - Aufwand: klein bis mittel.
   - Skeptiker: Das Original ist widerlegt. Die Beispiele (Gesims 0,18 m, Relief 0,53 → 0,26 m²) liegen unter `TOL_M` oder sind keine Versätze. Die Synthetik überschätzt den Recall (33 % gegen 0 % echt).
   - Schon versucht: ja, teilweise.

4. **Fleck-Triage nur als Tiefenbeleg im Fleckfeld (aus "Fleck-Triage vor dem Bauen").**
   - Was: `n_blicke` und `tiefe_ok` je Fleck ausgeben. In `auto_schleife.arbeit_waehlen` Paket nur bei Schwere ≥ 0,5 oder Tiefenbeleg ≥ 3 Blicke. Bei "unklar > 90 %" automatisch eine Fotoauftrag-Zeile. Vorher die 51 + 25 Flecken je Klasse auszählen und gegen den Ertrag abgeschlossener Agentenzweige abgleichen.
   - Aufwand: klein.
   - Skeptiker: Das Original ist widerlegt. `tiefe_ok` und `n_blicke` sind bei allen 51 `fehlt_kante` None. Bei 38 von 51 sind mehr als 90 % "unklar". Die Triage wiederholt `farbkante_probe` (`abweichungsfinder.py:1544-1631`) und die Mittelwert-Falle vom 01.11.
   - Schon versucht: verwandt (`VERSUCHSREGISTER_MARTINSTOR.md:386-406`).

#### Ungeprüft (vom Skeptiker nicht bewertet)
- Konvergenzgröße ersetzen durch gepaarten Restwert und Fleckenspur statt Summe (Aufwand klein). Die Summe bleibt Anzeige. Das ist eng verwandt mit Punkt 1.
- Kettenrauschen aus vorhandenen Daten bestimmen (Commits `488573c`, `5d633f6`). Kein neuer Rechenjob, Aufwand klein.
- Ungültige Läufe als "kein Urteil", nicht als Versuch zählen (rc ≠ 6, Stufenmenge verschieden). Teilweise aufgegangen in Punkt 2.
- Nenner und Elementliste einfrieren, Weglassen als Rückschritt melden (Aufwand klein).
- Plateau-Kriterium als Nachtfrage und ein Klassen-Agent je Top-3-Klasse (`konvergenz.py` PLATEAU ist vorhanden, nicht verdrahtet).
- k-Test: statischer Test auf Import von `rahmen_absolut`, dann ein einmaliger Rahmenentscheid. Der Entscheid braucht den Nutzer (Entscheidung 30.11.).
- Konstruktive Blindstellen schließen: Uhr/Zeiger, Dachhöhe ABW69, Decke, Verdeckung.
- Split-Half-Präzision mit `--kam_teil a|b` und Mehrkamera-Abstimmung gegen Phantome wie KET46.
- Stufen-Cache im Teilbau zuschalten (Bitgleich vorher messen).
- Zeit- und Stufenbudget je Iteration, Kurzketten-Kopie verschlanken.
- Abhängigkeitsgraph der Bauteile, Druckmaß als Bau-Parameter, LoD2-Rückfall hart machen.
- Registrierung vom Modellfehler trennen (Aufwand groß, erst nach 1 und 3 messbar).
- Wolkenquellen aus der Bilanz entfernen: nur mit Ersatzmessung (Untersicht-Sweep), sonst Rückschritt.

#### Widerlegt
- Finder als feste Kurzketten-Stufe (Duplikat von `bestenliste_tor`, Wirkung unbelegt).
- Fleck-Triage vor dem Bauen als Klassifikation (Daten fehlen, Mittelwert-Falle).
- Finder-Urteil als Merge-Pflicht mit "Zielfleck kleiner" (Einzelfix-Tor, Selbstfreigabe).
- Globales KEIN URTEIL bei veralteten Stufen (18 von 18 betroffen, "wurzelgetreu" nicht teilbar).
- Finder-Recall über Rückschritte und Synthetik als eigenes Gebiet (Beispiele unter `TOL_M`, Synthetik überschätzt).
- Linienzug-Baustein und Line3D++ (BS61/BS65 Rauschboden, Teile unter der Finder-Toleranz, ungepflegt, Vorratsbau).
- Referenz = frischer main-Lauf je Epoche (verletzt "nie schlechter als der beste Stand", mit jedem Finder-Commit neue Epoche).
- Lastsicher per Slice/Laststempel (CPUWeight 20 und MemoryHigh sind in `job_start.sh:163-180` schon gesetzt, der Schaden ist Swap, Läufe nicht vergleichbar).

#### 3) Recherche-Funde (Lizenz und Verkauf)

Alle Recherchen waren Snippet-Lesen. Das Fehlen eines Treffers beweist nichts.

- **DINOv2-Merkmalsdifferenz plus SSIM, Render gegen Foto** (Multi-View Change Localization CVPR 2025, CL-Splats).
  - Fremdcode: unklar, nicht übernehmen. Eigenbau mit DINOv2 (Apache-2.0).
  - Es passt als zweite, kantenunabhängige Messgröße je Region. Die Auflösung unter 10 cm ist nicht belegt.
  - Als Vergleichsmaß verträglich mit der obersten Regel. Das Training des 3DGS-Teils wäre nicht kommerziell.
  - Nutzen hoch (Flächen- und Tiefenfehler bei gleicher Silhouette), Aufwand ANNAHME 2-3 Tage. Messgröße: Recall am Pruefsatz gegen 55 %.
- **Sichtbarkeits- und Konfliktanalyse als Fehlerklassen** (Wysocki u. a., TUM, MLS2LoD3).
  - Lizenz nicht geprüft, die Eingabe ist meist Laser. Nur als Konzept nutzbar: Fehlerklassen "fehlt / zu viel / falsche Tiefe" getrennt in der Ampel. Die Wolke dient nur als Veto.
- **Kameranetz-Planung per ILP** (BIM-aware minimal camera networks).
  - Es gibt keinen Code. Der Ansatz (Kandidaten und Set-Cover) ist frei nachbaubar. Es passt zur Foto-Anleitung nach der Konvergenz, nicht jetzt.
- **LIMAP-Familie** (LIMAP und IncreLM BSD-3, CLMAP BSD-3 nur auf der Seite gesehen).
  - LIMAP lief zweimal im Rauschboden (BS61, BS65). Die Nachfolger sind ungemessen. Nur nach `versuch-messen`.
  - Die Lizenz von `pytlsd` ist heute nicht bestätigt (Register: AGPL, nur Test).
- **Nicht verkaufstauglich oder nicht nutzbar:** ActiveGS, FisherRF und BrepGaussian (3DGS nicht kommerziell oder ohne Code), CYWS-3D (keine Lizenz, SuperGlue verboten), LiP-Map (48 GB).
- **Differenzierbares Rendern** (nvdiffrast nein, PyTorch3D BSD-3 ja). BS114 zeigt als Warnung: Die Proxy-Zielfunktion stieg gegen den echten Foto-Diff. Nur sinnvoll, wenn die Zielfunktion der Foto-Diff selbst wäre.
- **Gesamtbild:** Ein Aussenstehender fand kein fertiges Werkzeug für unseren Rahmen (ganzes Modell gegen jede SfM-Kamera). Er würde nichts zukaufen, sondern den Recall- und Auflösungstest selbst bauen. Das ist unsere Einschätzung nach nicht erschöpfender Suche.

#### 4) Methodenwechsel-Plan (höchstens 5 Schritte) und drei nächste Schritte

#### Plan
1. **Rückblick-Messung als Abnahmetest des Urteils.**
   - Den Finder (fester Satz, `--kameras_wie`) auf die STL von `_105634`, `_120747` und dem Bestand laufen lassen. Zusätzlich die vorhandenen Bestenliste-Ergebnisse auswerten.
   - Messgröße: Treffer und Falsch-Rot an den 5-6 dokumentierten Fällen (int1208e, West-Fix, TOR124, TOR127) sowie den Gewinnen TOR130/131.
   - Aufwand: klein bis mittel, GPU erst nach Kettenende.
2. **Ein Urteil je Aenderung.**
   - Die Ampel je Region mit NEU, GEERBT und gleich/besser (Radius 1 m), Bauweise je Bauteil-ID mit festem Nenner, und eine Gesamtzahl "neue rote Regionen". Der Finder läuft nur als Warnung, bis Schritt 1 Treffer zeigt.
   - Aufwand: mittel. Messgröße: Anteil richtiger Urteile an den bekannten Fällen aus Schritt 1.
3. **Gültigkeit je Region und Messbarkeit.**
   - Regionen grau markieren, die eine veraltete Stufe liest. Wurzelwerkzeug-Änderungen gehen in den vollen Lauf. Last-Kennzahlen (PSI-Delta, Swap) stehen im Ergebnis. Das Kettenrauschen wird aus den vorhandenen Daten tabelliert.
   - Aufwand: klein bis mittel. Messgröße: Anteil gültiger Urteile je Nacht und Rauschband der Bauweise bei gleichem Commit.
4. **Konvergenzgröße und Recall dauerhaft.**
   - Die Summe wird Anzeige. Maßgeblich sind der gepaarte Restwert je Seite (heute Median 0,30 m) und die Fleckenspuren, dazu `finder_recall.py` mit Ort je Befund.
   - Aufwand: klein. Messgröße: Recall je Klasse bei ≥ 0,3 m, Nutzerfunde ohne roten Fleck = 0.
5. **Tiefenbeleg im Fleckfeld und Arbeitsliste nach Klasse.**
   - `n_blicke` je Fleck ausgeben, Schwere ≥ 0,5 oder Tiefenbeleg als Filter. Danach bei Plateau (3 Läufe) eine Nachtfrage mit Klassenaufstellung statt je Fleck ein Agent.
   - Aufwand: klein. Messgröße: Anteil der Agenten-Zyklen mit nachweislich kleinerem Fleck.

#### Ausdrücklich NICHT mehr gemacht (Einzelfix-Stopp-Regel)
- Kein neues Tor und kein neuer Baustein ohne Rückblick-Beleg an den bekannten Rückschritten.
- Kein Merge-Kriterium "Zielfleck kleiner". Kein Agent je Phantomfleck ohne Tiefenbeleg.
- Kein globales KEIN URTEIL bei veralteten Stufen. Kein main-Nulllauf je Epoche, der geerbtes Rot unsichtbar macht.
- Kein Line3D++ und kein Linienzug-Baustein, solange der Finder dort keinen Fleck zeigt.
- Kein Slice-Umbau und keine Gewinn-Aussage ohne zwei Läufe mit gleichem Codestand und gleicher Stufenzahl.
- Keine Wolke als Gestalt, auch nicht als Rückfall. TOR78 und `rund_aus_umriss` werden erst mit Ersatzmessung abgelöst.

#### Drei nächste Schritte
1. **Sofort startbar (Agentenauftrag in einem Satz):** "Lies nur, rechne nichts: werte für `kurz_20261208_105634` und `_120747` `bestenliste_tor.json`, `kurzkette_ergebnis.json` und die Bestand-Befunde aus und trage je dokumentiertem Rückschritt (int1208e, West-Fix, TOR124, TOR127) und Gewinn (TOR130/131) ein, ob die bestehenden Tore ihn rot beziehungsweise grün meldeten. Notiere dazu die Region-Überlappung bei 1 m statt 3 m und nenne den Skill 'tore-pruefen'." Das ist der Teil von Schritt 1, der ohne GPU geht.
2. Nach Kettenende den Finder auf die zwei Kurzketten-STL und den Bestand laufen lassen (`--kameras_wie`, fester Satz, `tools/job_start.sh` mit Buchung) und zählen, welche Rückschritte als neuer oder gewachsener Fleck erscheinen.
3. Aus den beiden Ergebnissen die Ampel je Region mit NEU/GEERBT bündeln (Schritt 2). Bleibt der Finder blind, ist Ersatz die Bauweise-Differenz je Bauteil-ID im selben Urteil. Die Entscheidung über den Finder als Merge-Pflicht fällt erst danach.

#### Annahmen und Grenzen
- Ich habe nicht selbst gerechnet. Zahlen sind aus den Prüfer- und Skeptikerberichten übernommen. Wo sich diese widersprachen, ist das genannt (Finder-JSON in den Kurzketten-Ordnern).
- ANNAHME: Der Finder wäre für Gesims f00 und Relief w02 blind gewesen. Das ist aus `TOL_M` und der Art der Änderung abgeleitet, nicht gemessen.
- ANNAHME: Die Aufwandsangaben (6 min je STL, 2-3 Tage für den DINOv2-Vergleich) sind nicht gemessen.
## Korrektur der Hauptsitzung nach Lauf 3 (verifiziert 08.12. 13:30)
- abweichungen.json in kurz_20261208_105634/_120747 hat stl_sha1 2d89b781 (veraltete Repo-Kopie); echtes STL b8735ab9 bzw. 9b9b7955; kurzkette.py ruft abweichungsfinder.py nie auf -> der FINDER (Motor der Methode) fehlt im Urteil jeder Kurzkette. Betrifft: Recall 6/11 (finder_recall.md, Branch finder-recall-1208) ist auf einem alten STL gemessen, nicht auf dem Kurzketten-Modell; Aussage "Finder hat am Treppendach keinen Fleck" ist unbelegt.
- Meine Aussage "70 gegen 79 Stufen = Stufen-Cache" war falsch: Cache im Teilbau aus (gesamtkette.py:198), Ursache ist Plan-Ausweitung nach Codeaenderung in fassade_ortho (63 statt 41 Stufen); A und B sind nicht vergleichbar, N 66 -> 60.
- Methodenwechsel-Plan (5 Schritte) siehe Lauf 3 oben: 1 Rueckblick-Messung, 2 EIN Urteil je Aenderung (Ampel NEU/GEERBT, Bauweise je Bauteil-ID fester Nenner), 3 Gueltigkeit je Region, 4 Konvergenzgroesse+Recall dauerhaft, 5 Tiefenbeleg im Fleckfeld.
