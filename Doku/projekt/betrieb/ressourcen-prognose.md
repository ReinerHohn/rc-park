# Modellabhängige Ressourcenprognose für Pipeline-Stufen

## Ziel

Vor jeder Pipeline-Stufe CPU, RAM, GPU-Speicher und erwartete Laufzeit anhand der Eingabegröße abschätzen. Die Planung soll je Modell mit den tatsächlichen Messungen lernen und innerhalb der gebuchten RAM- und VRAM-Grenzen bleiben.

## Vorhandene Grundlage

- `tools/leistung_messen.py` misst Prozessbaum-CPU-Zeit, Laufzeit, RSS, Threads, I/O, System-CPU, PSI für CPU/RAM/I/O, Swap, Takt, Temperatur, Drosselung und GPU-Auslastung. Das Werkzeug kann CPU-Threadzahlen und Parameter als Sweep vergleichen.
- `tools/auslastung_messen.py` zeichnet während der Kette CPU-Kerne, P-/E-Kerne, GPU-Auslastung, VRAM und freien RAM auf.
- `tools/stufen_parallel.py` verwendet gemessene Spitzen für RAM und VRAM aus `modelle/stufen_bedarf.json`. Für nicht gemessene Stufen schaltet der Gruppenplaner auf sequentielle Ausführung zurück.
- `tools/laufzeit_bericht.py` wertet Laufzeiten, Wiederholungen und Auslastung aus.
- `tools/teil_fotoform.py` bestimmt seine Arbeiterzahl bereits aus CPU-Affinität, freiem RAM und gebuchtem GPU-Speicher.

Die vorhandene Planung misst überwiegend feste Spitzen je Stufenname. Sie berücksichtigt die variable Eingabegröße des jeweiligen Modells noch nicht systematisch und prognostiziert die CPU-Skalierung je Stufe nicht.

## Messbefunde und Grenzen

- Im Schwabentor-Kettenlauf `auto12051636` betrug die mittlere CPU-Belegung 5,08 von 28 logischen CPUs und die mittlere GPU-Auslastung 11,15 Prozent. Diese Mittelwerte zeigen ungenutzte Zeit, erklären allein aber nicht, welche Stufe mehr Parallelität verträgt.
- Einzelne Stufen ändern ihren Bedarf stark mit Fotoauflösung, Zahl der Fotos, Zahl der Bauteile und Punkt- oder Dreiecksmenge. Deshalb darf der größte beobachtete Wert nicht ohne Kontext allen Modellen zugeordnet werden.
- Der aktuelle `stufen_bedarf.json` basiert auf Spitzen einzelner Läufe. Die Messintervalle können kurze Spitzen übersehen. Dokumentierte Maximalwerte waren zudem durch fremde Last verfälscht.
- Für `teil_fotoform` wurden rund 3.286 MiB GPU-Speicher je Prozess gemessen. Vier Prozesse passen nicht gleichzeitig in die RTX 4060 mit 8.188 MiB. Ein früherer Vierer-Lauf löste OOM-Warteschleifen aus.

## Vorgeschlagenes Prognosemodell

Jede Messung erhält einen Eingabefingerabdruck und Arbeitsmengenmerkmale. Für jede Stufe sind, soweit verfügbar, geeignet:

- Fotos: Anzahl, Auflösungssumme oder Megapixel, Formate und Anteil gecachter Bilder.
- Geometrie: Bauteilzonen, Dreiecke, Punkte, Voxel, Kameras und zu rasternde Pixel.
- Ausführung: Werkzeugversion, relevante Parameter, CPU-/GPU-Modus, gebuchte Ressourcen und Cachetreffer.
- Ergebnis: Laufzeit, CPU-Kernsekunden, Spitzen-RAM, Spitzen-VRAM, GPU-Auslastung, Swap, PSI-Druck, I/O und Exitstatus.

Zunächst soll ein einfaches, nachvollziehbares Modell je Stufenfamilie ähnliche frühere Läufe vergleichen. Bei genügend unterschiedlichen Eingabegrößen kann es den Bedarf aus den Arbeitsmengenmerkmalen skalieren. Für Ressourcen wird ein konservatives oberes Quantil plus feste Reserve genutzt. Laufzeit und CPU-Skalierung werden getrennt geschätzt. Messungen mit fremder Last, OOM, Swap-Druck oder geänderten Eingaben werden als unsicher markiert und nicht als saubere Trainingsbeispiele behandelt.

## Einführungsstufen

1. **Berichtmodus:** Prognose und tatsächliche Messung nebeneinander protokollieren. Die Prognose steuert keine Jobs.
2. **Abgleich:** Über mehrere Modelle und unterschiedlich große Eingaben prüfen, ob RAM- und VRAM-Spitzen ausreichend konservativ vorhergesagt werden und ob CPU-Thread-Sweeps dieselben Gewinner zeigen.
3. **Begrenzte Planung:** Nur bei mehreren passenden, sauberen Messungen darf die Prognose Arbeiterzahl oder unabhängige Stufenstarts beeinflussen. Bei unbekannter Eingabe gilt der bestehende sichere Rückfall.
4. **Rückmeldung:** Nach jedem Lauf Prognosefehler, Messqualität und gewählte Ressourcen protokollieren. OOM oder ein unterschätzter Spitzenbedarf setzt die betroffene Modellklasse zurück auf den sicheren Rückfall.

## Abnahmekriterien

- Bestehende Berichte und Ergebnisse bleiben unverändert, wenn der neue Planer im Berichtmodus läuft.
- Prognosen nennen Quelle, Anzahl der ähnlichen Messungen und Unsicherheit.
- Kein automatischer Start überschreitet RAM- oder VRAM-Buchung. Ungemessene oder unsichere Fälle bleiben beim bestehenden sequentiellen beziehungsweise begrenzten Verhalten.
- CPU-Parallelität wird je Werkzeug mit einem Thread-Sweep auf repräsentativen Modellgrößen geprüft.
- Eine Ressourcenänderung gilt erst als Verbesserung, wenn Laufzeit sinkt, die Prüfergebnisse identisch bleiben und keine neuen Speicherfehler auftreten.

## Offen

- **Stufe 1 (Berichtmodus) umgesetzt, 06.12.2026, Zweig `ressourcen-berichtmodus` (noch nicht in main):** `tools/ressourcen_prognose.py`, eingehängt in `gesamtkette.lauf()`. Vor jeder Stufe wird die Prognose festgehalten: RAM und VRAM über `stufen_parallel.bedarf()`, also derselbe Wert wie im Gruppenplaner, mit Registerpfad, Zahl der Läufe und Spanne der Belege. Die Laufzeit ist der Median früherer erfolgreicher Schritte gleichen Namens im `gesamtkette_bericht.json`. Nach der Stufe kommt die Messung aus den Auslastungsproben (`auslastung_messen` → `kette_grenze.auslastung_je_stufe`) hinzu, mit Laufzeit und Exitstatus. Je Stufe entsteht eine JSON-Zeile in `RCPARK_PROGNOSE_DIR` (Standard `/media/oem/rcdaten/rc-park_prognose/<job>.jsonl`). Die Unsicherheitsklassen lauten ungemessen, einzelmessung, streuung_gross und normal; dazu kommt der Hinweis `nebenlaeufig`. Eine Messung mit `leistung_messen` lässt sich per CLI `leistung` vergleichen. Das Werkzeug steuert nichts: Start, Buchung und Planer bleiben unverändert (Test E in `tools/test_ressourcen_prognose.py`). Es ist in Job-Läufen aktiv und lässt sich mit `RCPARK_PROGNOSE=0` abschalten.
- Erste nachträgliche Auswertung (Lauf auto12051636, 132 Stufen): 110 Stufen haben einen Registerwert, 82 davon Proben im Stufenfenster. RAM wurde bei 26 Stufen unterschätzt, VRAM bei 17, darunter bestand_tor mit 7709 MiB gemessen gegenüber 5055 MiB prognostiziert und konvergenz mit RAM 7893 gegenüber 3407 MiB. Die Werte sind maschinenweit gemessen, daher zählt Nebenlast mit. Das ist eine Messung, kein Befund über die Stufen.
- Noch nicht implementiert: Stufe 2 (Abgleich über Modelle und Eingabegrößen, Eingabefingerabdruck je Messung), Stufe 3 (begrenzte Planung) und Stufe 4 (Rückmeldung und Rücksetzen nach OOM). Die Prognose ist bisher je Stufenname festgelegt und berücksichtigt keine Eingabegröße.
- Noch nicht gemessen: CPU-Thread-Sweeps für die größten CPU-lastigen Stufen auf kleiner und großer Eingabe.
- Noch nicht belegt: prognosegesteuerte Ressourcenplanung in einem vollständigen Kettenlauf.
