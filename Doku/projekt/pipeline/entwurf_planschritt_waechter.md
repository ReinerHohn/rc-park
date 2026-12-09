# Entwurf: Planschritt-Pflicht im Agenten-Wächter (09.12.2026, wartet auf Nutzer-Ja)

Anlass: Nutzer 09.12. "Du musst die METHODE fixen", "Haben wir Skill oder Workflow, der verhindert, dass du in Einzelfixes verzettelt".
Befund: `.claude/hooks/agenten_waechter.py` prüft nur Form (Quelle aus `QUELLEN_OK`, "BAUWEISE vorher", "Skill geladen"). Er prüft nicht,
ob ein Auftrag zu einem Plan gehört. Die Gegenmassnahme `plan-schleife` (Plan über alle Befunde + Skeptiker) war am 09.12. bis 15:30 nicht benutzt,
der letzte Plan stammte vom 06.12. (`/media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-06.md`).

Vorschlag (Hook nur Nutzer, daher hier als Entwurf):
1. Jeder Agentenauftrag (ausser `AUSGENOMMEN`) braucht eine Zeile `Planschritt: <ID>` (ID steht in der neuesten Plan-Datei in `/media/oem/rcdaten/tmp/plan_schleife/plan_*.md`).
2. Der Wächter blockiert, wenn die Plan-Datei älter als 24 h ist (Meldung: "plan-schleife ausführen") oder die ID dort fehlt.
3. Ausnahme: Zeile `Planschritt: AUSNAHME <Grund>` nur für Nutzerwünsche (Zitat mit Datum).
4. Test `tools/test_agenten_waechter.py` um drei Fälle (kein Planschritt, alter Plan, unbekannte ID) erweitern.

Dazu die Messgrössen-Regel (Methodenbefund 09.12.): Ein Fix gilt erst, wenn Finder-Summe UND Bestenliste (rote Kante) beide nicht schlechter werden, je mit Rauschband
(Finder-Summe trennte 60,0/56,9/57,5/58,8 nicht bei roter Kante 849/853/1930/5313 m).
