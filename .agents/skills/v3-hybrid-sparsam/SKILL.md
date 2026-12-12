---
name: v3-hybrid-sparsam
description: V3-Hybrid für Codex. Bei Foto-zu-H0-Bauteilen, insbesondere der Tordurchfahrt P-G, die Kette mit lokalen Werkzeugen und sparsamer Modellwahl ausführen.
---

## Einstieg

Bearbeite pro Runde einen Befund des Abweichungsfinders. Nutze die fachlichen Schritte aus .claude/workflows/v3-bauteil.js und die geltenden Projektregeln. Die folgenden Schritte führt Codex selbst mit seinen Werkzeugen aus. Der Claude-Runner wird hierfür nicht benötigt. Bei einem Goal diesen Skill ausdrücklich nennen.

## Routing

1. **Vorab und V3-Rezept**. Vorabcheck direkt mit python3 -I tools/vorab_check.py ausführen. Wissen mit tools/wissen_suchen.py suchen, Rezept mit tools/v3_bauweise.py und rg auslesen. Dateien, Zeilen und Annahmen im Arbeitsauftrag referenzieren. Kein zusätzlicher Modellaufruf.
2. **Fotos**. Über Messkameras, Sichtbarkeit, Schärfe und Verdeckung vorsortieren. Optional das bereits installierte lokale Qwen nur zur Sichtbarkeit verwenden, wenn die GPU frei ist. Bei Laufzeitfehler mit den Werkzeugergebnissen weiterarbeiten. Nur wenn eine visuelle Zuordnung offen bleibt, einen begrenzten Satz geeigneter Ausschnitte an gpt-6.1-terra mit low übergeben. Widersprüche durch weitere Ansichten prüfen. Maße ausschließlich aus Fotokanten bestimmen.
3. **Bauen**. Vorhandene parametrische Bausteine und Generatoren direkt ausführen. Bei einer klar abgegrenzten Codeänderung zuerst gpt-6-luna mit low im eigenen Worktree einsetzen. Nur bei konkret dokumentiertem Fehler, den das Werkzeug oder der erste Versuch nicht behebt, die betroffenen Zeilen, das Fehlerbild und den kleinsten reproduzierbaren Fall an gpt-6.2-sol übergeben. Niemals einen ganzen Auftrag allein wegen eines roten fachlichen Tors erneut an ein größeres Modell geben.
4. **Messen**. Alt und Neu auf denselben Fotos und Kameras mit tools/gepaart_messen.sh und dem Abweichungsfinder vergleichen. Shell, JSON-Auswertung, Rendern, Bestandsprüfung und Export benötigen keinen zusätzlichen Modellaufruf. Bei unvergleichbaren Eingaben zuerst den Vergleich reparieren. Bei Rückschritt Ursache dokumentieren.
5. **Sichtprüfung**. Nur einen aussichtsreichen Kandidaten anhand von Original, Bestand und neuer Projektion begutachten. Für eine unabhängige visuelle Gegenprobe einen gezielten Auftrag an terra/low mit denselben Ausschnitten geben. Ist der Befund mehrdeutig, gezielt zusätzliche Fotobelege beschaffen. Ein stärkeres Modell liefert keinen Ersatz für fehlende Sicht. Abnahme, Handy-3D und menschliche Korrektur wie im Projekt vorgesehen.

## Kostenkontrolle

Vor der ersten Delegation den aktuellen Modellkatalog prüfen. Die genannten IDs sind die Zuordnung für den verfügbaren Katalog vom 12.12.2026. Existiert eine ID nicht mehr, die günstigste verfügbare, für die Aufgabe geeignete Rolle explizit wählen. Bei verfügbaren Tarifdaten diese für die Auswahl berücksichtigen. Keine unbeabsichtigte Vererbung des Hauptmodells. Kein doppelter Aufruf über CLI und Agententool. Bereits vorliegende Ergebnisse für identische Eingaben wiederverwenden. Bei geänderten Fotos, Kameras, Code oder Modellstand die betroffene Messung neu rechnen.

Bei jedem bezahlten Aufruf Phase, Modell-ID, Aufwand, Eingabebelege und Grund festhalten. Nach einer Eskalation den konkreten Fehler des günstigeren Weges angeben. Nutzungszahlen nur berichten, wenn sie vom Dienst geliefert werden. Lokale Skripte und Qwen verursachen keine zusätzlichen API-Tokens, verbrauchen aber Rechenzeit. Diese Zuordnung regelt zusätzliche Arbeitsaufträge; die laufende Codex-Unterhaltung behält ihr Modell.
