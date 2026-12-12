# Plan: Schwabentor-Kette messbar zur Konvergenz bringen

Stand: 05.12.2026  
Zielobjekt: `schwabentor-1122`  
Leitlinie: Der Abweichungsfinder liefert die Arbeitsliste; Gestalt entsteht nur aus Fotokanten.

## Ziel

Die Kette verbessert das druckbare Modell in wiederholbaren Voll-Läufen, bis keine belegte, behebbar sichtbare Abweichung mehr außerhalb des Messrauschens übrig ist. Jeder angenommene Fix muss im nächsten dafür geeigneten Voll-Lauf sichtbar oder messbar wirken und darf weder den besten Bestand verschlechtern noch Druckbarkeit verlieren.

## Gilt

- Form und Maße kommen aus Fotokanten, Wandbild und Triangulation mit SfM-Kameras. Dichte Wolke, LoD2 und DOM1 dienen nur als Lage-Veto, Höhen-Gegenprobe oder Plausibilitätsprüfung.
- `tools/abweichungsfinder.py` rendert das ganze Endmodell mit den SfM-Kameras und findet die Flecken. Diese Flecken sind die erste Arbeitsquelle der Auto-Schleife; Tor-Klassen ergänzen sie.
- Konvergenz wird nur auf frischen Ergebnissen eines vollständigen Laufs beurteilt. Gleicher Fotosatz, gleiche Finder-Version und nachvollziehbare STL-/Codestand-Kennung sind Voraussetzung für einen direkten Vergleich.
- Bestandsschutz und Druckbarkeit sind harte Tore. Bilder von Foto und Modell werden vor Zahlen beurteilt; ein sichtbarer Rückschritt stoppt die Annahme.
- Kein Handwert wird in Generator oder Objektdatei eingetragen, um ein Tor zu bestehen. Ein Nutzerfund, den der Finder übersieht, wird als Finder-Lücke untersucht.

## Bereits versucht / vorhandener Stand

- Seit 05.12. ist die Finder-Bilanz in `tools/abweichung_bilanz.py` und ihre Einbindung in `tools/auto_schleife.py` vorhanden. Flecken werden mit Vorläufen abgeglichen, zu Arbeitspaketen gebündelt und vor Tor-Klassen priorisiert. Der Merge dazu ist `d25c722c5`.
- Die Nullkontrolle `tools/abweichung_rauschen.py` misst Wiederholungs-, Reihenfolge- und Fotosatzschwankung. Der aktuell dokumentierte Wert für die ungepaarte Schwere-Summe beträgt ungefähr ±7,22. Für den stetigen Restwert wird gepaart über gemeinsame Fotos verglichen. Vor Nutzung prüfen, ob Rauschband, `finder_version` und STL-Hash zum aktuellen Lauf passen.
- Die Wissenssuche dokumentiert einen früheren systematischen Fehler: Die Schleife wählte Tor-Klassen, während Finder-Flecken nicht abgearbeitet wurden (`Doku/projekt/pipeline/planer.md`). Der Motorumbau adressiert das, sein Erfolg ist aber erst durch erfolgreiche vollständige Runden belegt.
- Am 05.12. sind Laufabbrüche an Bausperre und knappem Root-Platz protokolliert. Solche Läufe liefern keinen gültigen Qualitätsvergleich.
- Eine aktuelle Beobachtung meldet einen vom Finder übersehenen Turmuhr-Ziffernring. Das ist zunächst ein Messlücken-Fall und kein Anlass für einen Sonder-Generatorwert.

## Arbeitsplan

### 1. Lauf- und Datengrundlage sichern

Vor Änderungen eine Inventur von laufenden Jobs, freiem Platz und Codestand erstellen. Für jeden Lauf festhalten: Lauf-ID, Exitstatus, gestartete/abgebrochene Stufe, Commit und uncommittierte Werkzeugänderungen, STL-Hash, Finder-Version und verwendeter Fotosatz.

Root-Platz und Datenplattenpfade anhand der Laufprotokolle prüfen. Große neue Dateien gehören auf `/media/oem/rcdaten`; nichts löschen oder auslagern, bevor die betroffenen Pfade und Abhängigkeiten geprüft sind. Bausperre und Platzursache beheben, bevor ein weiterer Qualitätslauf gestartet wird.

**Tor:** Ein einzelner Voll-Lauf erreicht `JOB_ENDE rc=0`, die Kette schreibt frische Abweichungsdatei und Konvergenzbilanz, und das Endmodell ist druckbar. Bei Infrastrukturabbruch wird nur die Infrastrukturursache bearbeitet; der Lauf zählt nicht als Qualitätsrunde.

### 2. Messgerät und Nullkontrolle festziehen

Die aktuelle Nullkontrolle gegen dasselbe STL und dieselbe Finder-Version prüfen. Bei Hash- oder Versionsabweichung eine neue Nullkontrolle mit dem jetzigen Messgerät rechnen. Den Rauschbericht mit den Laufbelegen ablegen.

Für jede Vollrunde protokollieren:

- primär: Summe der Schwere aller Finder-Flecken, ohne `ungeprueft`;
- zusätzlich: Schwere je Abweichungsart, Fleckzahl, neue/gleiche/verschwundene Befunde und ungeprüfte Modellbereiche;
- gepaart: stetiger Restwert derselben Fotos, fehlende Fotos mit Strafe und Vorzeichenprüfung;
- Qualitätstore: Bestand, Bauteil-Lücken, Fotoform und Druckbarkeit.

Ein Rückgang der Schwere-Summe gilt nur dann als Fortschritt, wenn er außerhalb des gültigen Rauschbands liegt. Innerhalb des Bands lautet das Urteil „gleich/unklar“, nicht „besser“. Ein gepaarter Restwert darf ein widersprechendes Bildurteil nicht überstimmen.

**Tor:** Wiederholung desselben STL bleibt im Rauschband; Fotosatz und Finder-Version sind zwischen verglichenen Läufen vergleichbar. Jede Fotosatzänderung oder Kameraverschiebung wird als Bruch markiert und nicht als Modellverbesserung ausgegeben.

## Beschleunigungsuntersuchung

### Gemessener Stand

- Laufzeitvergleich der Voll-Läufe `auto12051152` und `auto12051442`: ausgewiesene Stufensumme 139 auf 100 Minuten. Das ist eine einzelne Vorher/Nachher-Beobachtung, kein kontrollierter A/B-Beweis; unterschiedliche Last und geänderte Stufen können mitwirken.
- Lauf `auto12051442`: 172 Stufen, Laufzeitbericht etwa 82,7 Minuten aufsummierte Stufenzeit und 98,8 Minuten Wandzeit. Der Bericht weist doppelte teure Ausführung von `endmodell_tor` (23 Minuten zusammen) und `konvergenz` (15 Minuten zusammen) aus.
- Ursache der doppelten Endstufen ist im Log sichtbar: Fliessband-Berechnungen starten auf Schnappschüssen, werden wegen nachträglich veränderter Eingaben verworfen und danach an der alten Stelle erneut gerechnet. `endmodell_tor` wurde wegen geändertem Audit-Ordner verworfen; `konvergenz` wegen geänderter `formsitz.json`/`hoehensitz.json` und Wartezeit auf ein ungemessenes `tauschtest`.
- `draehte` wuchs im selben Laufzeitvergleich von 2,5 auf 4,4 Minuten. Lauf `auto12051442` protokolliert 260 Sekunden für `wolke_draehte.py`. Der GPU-Port ist im Code vorhanden, aber dieser Lauf belegt keinen Zeitgewinn.
- Die dokumentierte Zyklusmessung nennt 156 Minuten Gesamtzyklus gegenüber 86–101 Minuten Kettenlauf und GPU-Leistung über 30 W in 21 % des Zyklus. Ein Teil der Restzeit geht in Prüfen, Integrationsproben und Merge. Die Auto-Schleife überlappt bereits Agentenarbeit mit dem nächsten Kettenlauf; weiteres Überlappen allein beseitigt die abhängigen Kettenstufen nicht.
- Die Stufenanalyse nennt `bauplan_*` als kritischen seriellen Pfad, weil mehrere Stufen nacheinander dieselbe `objekt.json`/Zwischenstände verändern. Der vorhandene Planer berechnet Listenpläne, führt aktuell aber nicht alle unabhängigen bereiten Stufen nach diesem Plan aus.
- Lauf `auto12051417` wurde durch Bausperre und Platztor abgebrochen (Root 9,1 GB frei bei 15-GB-Grenze; Bau desselben Objekts bereits aktiv). Das ist vermeidbare verlorene Laufzeit, keine langsame Rechenstufe.

### Hebel nach erwarteter Wirkung

1. **Fliessband-Doppelarbeit vermeiden.** Vor dem Start eines Schnappschuss-Tors seine vollständige Eingabemenge und Produzenten abwarten. Wenn Eingaben währenddessen absichtlich geändert werden, den Torlauf nach deren Abschluss einmal starten statt den ersten Lauf rechnen und verwerfen zu lassen. Ziel: die belegten bis zu 38 Minuten Endstufen-Rechenzeit je Laufzyklus zurückgewinnen; Wandzeitgewinn separat messen, da ein Teil bisher parallel lief.
2. **Lauf vor Start gegen Infrastruktur-Sperren schützen.** Bausperre und Root-/Datenplatz vor GPU-/Kettenstart vollständig prüfen; bei aktivem Bau geordnet warten. Keine parallelen Generatorläufe desselben Objekts. Das verhindert den belegten Abbruch und Wiederanlauf.
3. **Bereite unabhängige Bauplan-Stufen tatsächlich starten.** Erst frische Stufen-Spur aufnehmen, echte Abhängigkeiten und Schreibmengen automatisch ableiten und daraus die unabhängigen Pakete im kritischen Pfad planen. In-place-Ausgaben (z. B. `objekt.json`, `fenster_auto.json`, `vorbauten_auto.json`) zunächst trennen oder synchron halten. Nie zwei Jobs mit gemeinsamem Zwischenstand parallel starten.
4. **Merge-Prüfzeit bündeln, ohne Tore zu lockern.** Pro Zweig die gezielten Tests ausführen; danach Schnelltest 0 und Kurzkette auf dem konkreten Integrationskandidaten. Wenn aktuell jeder einzelne Agent einen vollständigen Schnelltest auslöst, kann ein gemeinsamer Prefix-Test mehrere zehnminütige Proben sparen. Bei Rot Zweige einzeln zurücknehmen und den Verursacher durch gezielte Tests eingrenzen; Schnelltest- und Kurzkettentor bleiben bestehen.
5. **`draehte` als Laufzeit-Rückschritt untersuchen.** GPU-Port gegen CPU auf derselben Wolke, gleicher Codestand und vergleichbarer Auslastung messen; dabei CUDA-Erkennung, GPU-Buchung, Transferkosten, PCA-Zeit und Cachetreffer protokollieren. Erst bei gleichem Ergebnis und wiederholtem Zeitgewinn standardmäßig nutzen. Derzeit ist der GPU-Pfad kein belegter Beschleuniger.
6. **Kleine Optimierungen erst nach kritischem Pfad.** Cache-Wiederholungen (Stufen-Cache/Bau-Cache), parallele Mono-Wände und Einzelkernel-Ports nur anhand frischer Spur und gemessener Wandzeit priorisieren. Ein schnellerer GPU-Kernel hilft nicht, wenn I/O, Sperre oder eine serielle Folgestufe den Abschluss bestimmt.

### Mess- und Sicherheitsverfahren für Beschleuniger

Für jede Maßnahme zwei gleiche Startstände und denselben Codestand verwenden: A ohne Maßnahme, B mit Maßnahme. Zwischen A/B keine Commits oder Nutzdatenänderungen; gleiche Fotos, gleiche Umgebungs- und Ressourcenbuchung. `tools/lauf_bitgleich.py` prüft unveränderte Ergebnisse; Laufzeitvergleich und Spur nennen Wandzeit, CPU/GPU-Zeit, Wartezeit, Peak RAM/VRAM, Cache-Treffer und kritischen Pfad. A/B unter stark unterschiedlicher Systemlast ist nicht beweiskräftig.

GPU-Ports nur beibehalten, wenn Entscheidung/Geometrie bitgleich oder mit dokumentierter Toleranz gleichwertig bleibt, Druck- und Bestandstore nicht schlechter werden und die echte Vollkette schneller ist. Mikrobenchmark-Gewinn allein zählt nicht. Für CUDA-Operatoren den CPU-/CUDA-Anteil und Kernelzeiten mit dem offiziellen PyTorch Profiler messen; dessen Dokumentation weist Profiling-Traces für CPU- und CUDA-Aktivitäten aus: [PyTorch Profiler](https://docs.pytorch.org/docs/stable/profiler.html). Das Profiling selbst dient der Fehlersuche; die abschließende Zeitmessung erfolgt ohne Profiler-Overhead.

### Nächste Beschleunigungsschritte

1. Eingabeveraltung im Fliessband an `auto12051442` reproduzieren und die beiden Endstufen so terminieren, dass jede nur einmal mit gültigen Eingaben gerechnet wird.
2. `auto12051442` als Referenz für Laufzeit-Spur, Stufenzeiten und Prüfschritte sichern; Bausperre/Platzfehler aus `auto12051417` vor dem nächsten Kettenstart lösen.
3. Frische Spur aufnehmen und kritischen Pfad samt realer Wartezeit berechnen. Danach genau eine unabhängige Bauplan-Gruppe parallelisieren und gegen die serielle Referenz bitgleich prüfen.
4. Agenten-Testablauf auf doppelte vollständige Schnelltests prüfen; gezielte Tests je Zweig plus ein voller Schnelltest/Kurzkette je geprüften Integrationskandidaten evaluieren.
5. `draehte` GPU gegen CPU als separates A/B prüfen. Bis dahin den GPU-Zeitgewinn als unbewiesen führen.

### 3. Einen sauberen Voll-Lauf als Ausgangsstand auswerten

Den ersten erfolgreichen Voll-Lauf als neuen Messausgangspunkt sichern. Zuerst `audit/neben_*.jpg` neben die Bestbilder legen und ansehen, dazu `audit/seiten.jpg`, Finder-Übersicht und Detailbilder der höchsten Befunde. Fehlerliste vor jeder Fortschrittsmeldung notieren.

Finder-Befunde nach Schwere sortieren und jeweils am Foto prüfen: echter Formfehler, Messartefakt, verdeckt/unklar oder fehlende Fotobelege. Falsche oder unklare Flecken nicht still verwerfen; Ursache samt Gegenbeleg protokollieren. Bei fehlender Sicht ist ein konkreter Fotoauftrag das Ergebnis.

**Tor:** Für jeden priorisierten Befund existieren mindestens die zugehörigen Fotos, 3D-Lage, Finder-Ausgabe und eine menschlich bestätigte Fehlerbeschreibung. Kein Agentenauftrag basiert allein auf einem Score.

### 4. Finder-Lücken zuerst schließen

Den bekannten Ziffernring-Fall in `masstabelle.json` als `beobachtungen_offen` erfassen. Am selben Fotosatz prüfen, ob der Bereich sichtbar und messbar ist, welche Kanten der Finder erfasst und an welcher Stufe der Befund verloren geht: Kameraauswahl, Segmentierung/Maskierung, Kantenextraktion, Bündelung, Schwere-Schwelle oder Abdeckungskarte.

Den Fehler mit einem reproduzierbaren Test absichern. Der Test muss einen echten fehlenden Ring erkennen und eine passende Negativprobe (z. B. störende Malerei/Fuge oder verdecktes Foto) nicht als Baufehler ausgeben. Den Finder generisch verbessern; keine Uhr-Sonderregel einführen.

**Tor:** Der Nutzerfund wird in einem reproduzierbaren Datensatz als Befund erkannt oder als nicht belegbar mit konkretem Fotoauftrag ausgewiesen. Danach die Nullkontrolle für die geänderte Finder-Version erneuern; alte und neue Skala nicht direkt vergleichen.

### 5. Flecken paketweise in allgemeine Kettenfixes übersetzen

Pro Runde höchstens die durch Ressourcenregeln erlaubte Zahl unabhängiger Befundpakete bearbeiten. Jeder Auftrag enthält genau einen bestätigten Befund, Bild/Log/3D-Lage, Wissenssuchergebnis und den passenden Skill. Erwartet wird Ursache plus generischer Kettenfix plus Test; keine Modellhandarbeit und keine parallelen Generator-/Kettenläufe auf gemeinsamen Zwischendateien.

Fixes einzeln in Worktrees prüfen. Merge erst nach betroffenen Tests, Schnelltest 0, Kurzkette und Bestandsschutz. Schnelltest oder Kurzkette allein beweisen noch keine Verbesserung am Modell.

**Tor:** Kein Merge bei sichtbarem Rückschritt, rotem Schnelltest, fehlender Testabdeckung oder unklarer Ursache. Gemergte Zweige und der erste Lauf, der sie tatsächlich enthält, werden im Merge-Buch zugeordnet.

### 6. Wirkung im nächsten Voll-Lauf belegen

Nach Merge genau einen Voll-Lauf ausführen. Bilder zuerst ansehen, anschließend die Bilanz gegen den letzten vergleichbaren Voll-Lauf bewerten. Der Lauf muss die geänderte Finder-Version bzw. den geänderten Erzeugercodestand tatsächlich enthalten.

Ein Fix gilt als wirksam, wenn der konkrete Befund im Bild behoben ist und die Bilanz sich konsistent verbessert oder der Befund mit Foto-Beleg als Messfehler widerlegt wurde. Gleichzeitig dürfen andere Seiten, Bauteile und Drucktore nicht schlechter werden. Bei unverändertem Befund: Ursache des Fixes untersuchen; nicht denselben Ansatz unverändert wiederholen.

**Tor:** Fortschritt nur außerhalb des Rauschbands oder durch klar belegte Behebung eines konkreten sichtbaren Fehlers. Bei verschlechtertem Bestand oder Modellbild: nicht als Fortschritt melden, nicht weiter mergen, Ursache eingrenzen.

### 7. Plateau erkennen und Methode wechseln

Als Arbeitsannahme gilt Plateau, wenn drei aufeinanderfolgende vergleichbare Voll-Läufe keine Verbesserung außerhalb des Rauschbands zeigen und die priorisierten Befunde trotz geprüfter Fixes bestehen. Die Zahl drei ist eine Plan-Schwelle, keine aus Messdaten hergeleitete Naturkonstante; nach den ersten Runden anhand der Laufstreuung überprüfen.

Beim Plateau nicht bloß Parameter enger drehen. Für die verbleibenden Befunde benennen, welche fehlende Fähigkeit die Kette braucht: bessere Fotowahl, Kantenwahl aus Bauart, Suche vom Foto aus, neue Triangulation, generischer Vektorbaustein oder zusätzliche Fotos. Ansatz nur aus belegten Fotokanten entwickeln. Unbekannte Form bleibt Befund plus Fotoauftrag.

### 8. Abschlusskriterium

Konvergenz für den Schwabentor-Stand melden, wenn:

- zwei aufeinanderfolgende vergleichbare Voll-Läufe außerhalb des Rauschbands nicht schlechter sind und keine sichtbare Verschlechterung gegenüber dem besten Bestand zeigen;
- alle priorisierten, behebbaren Finder-Flecken behoben oder mit belegter Ursache als nicht-formrelevant eingestuft sind;
- kein ungeprüfter Modellbereich als „fertig“ ausgegeben wird; fehlende Sicht ist als Fotoauftrag dokumentiert;
- Lage-, Maßstab-, Bestands- und Drucktore bestanden sind;
- die Nutzerprüfung der Foto-neben-Modell-Bilder erfolgt ist.

„Konvergiert“ bedeutet hier: Mit den vorhandenen Fotos und der aktuellen Methode ist kein belegter, behebbarer Fortschritt mehr außerhalb des Messrauschens nachweisbar. Es bedeutet nicht, dass ungesehene Flächen bekannt sind.

## Reihenfolge der nächsten konkreten Schritte

1. Infrastrukturstatus und Abbruchursache der jüngsten Läufe prüfen; Root-/Datenplattenproblem ohne Löschen beheben.
2. Fliessband-Doppelrechnungen anhand von `auto12051442` beheben und dieselben Endstufen höchstens einmal mit gültigen Eingaben rechnen.
3. Finder-/STL-Kennung der aktuellen Nullkontrolle mit dem Stand nach Merge vergleichen und bei Abweichung neu messen.
4. Einen vollständigen Lauf mit gültigem Codestand durchbringen; keine Qualitätsbewertung aus abgebrochenem Lauf ableiten.
5. Ausgangsbilder und Finder-Topbefunde ansehen und dokumentieren.
6. Frische Spur aufnehmen, den seriellen Bauplan-Pfad und tatsächliche Parallelität prüfen; genau eine unabhängige Gruppe bitgleich gegen die Referenz belegen.
7. Agenten-Testablauf auf wiederholte Voll-Schnelltests prüfen; Testtore beibehalten und nur redundante Prüfungen je Integrationskandidat bündeln.
8. `draehte` GPU gegen CPU A/B messen; bis zum Beleg keinen Geschwindigkeitsgewinn anrechnen.
9. Ziffernring-Finderlücke über `beobachtungen_offen` reproduzieren und generisch samt Test schließen.
10. Bestätigte Flecken als einzelne Kettenfixes bearbeiten und je Fix einen Voll-Lauf zur Wirkungsmessung durchführen.

## Dokumentationspflicht je Runde

Im Laufbuch eine Zeile mit Lauf-ID, Commit, Exitstatus, STL-/Finder-Kennung, Fotosatz, Abbruchgrund falls vorhanden, Schwere-Summe samt Rauschband, gepaartem Restwert, Befunden, Bildurteil, gemergten Fixes und nächstem konkreten Schritt ergänzen. Abgebrochene oder nicht vergleichbare Läufe ausdrücklich als „kein Konvergenzurteil“ führen.

## Verweise

- `0_DURCHBRUCH_AGENTEN_SCHLEIFE.md`
- `modelle/ZIEL_PIPELINE_H0.md`
- `modelle/PLAN_HANDMODELL_IN_KETTE.md`
- `modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md`
- `Doku/projekt/kanten-messen/foto-tore.md`
- `Doku/projekt/pipeline/planer.md`
- `tools/abweichungsfinder.py`, `tools/abweichung_bilanz.py`, `tools/abweichung_rauschen.py`, `tools/auto_schleife.py`
- Ablauf-Skills: `lauf-auswerten`, `kette-schleife`, `tools-pruefen`, `abnahme`
