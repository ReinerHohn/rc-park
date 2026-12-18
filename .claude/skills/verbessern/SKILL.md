---
name: verbessern
description: EINSTIEG fuer jede Verbesserung/Recherche/Untersuchung im RC-Park (Schwabentor-3D). Waehlt aus, welcher Workflow/Skill zu welcher Frage gehoert, und erzwingt die feste Reihenfolge Messbarkeit -> Idee -> Bau -> gepaarte Messung -> Abnahme. Verwenden bei "verbessern", "wie geht es weiter", "Recherche", "Untersuchung", "welcher Workflow", "konvergieren". Aufruf "/verbessern [Frage]".
---

# verbessern - ein Einstieg, feste Reihenfolge (Nutzer 18.12.2026: "vereinheitlichen")

Grundregel (Skill konvergenz-aufbauen, hoechste Prioritaet): erst messen koennen, dann bauen. Leitgroesse = gepaarter Restwert je Foto
(gleicher STL, gleicher Fotosatz, gleicher eingefrorener Finder, nur eine Aenderung) + Nebeneinander-Bild; Band 0,031 m; Nachweisgrenze ~1 cm.
Summe Schwere = nur Arbeitsliste. Bauweise x/N = nur Label. Nutzerhinweise nie an Agenten (Quelle muss maschinell sein).

## Welche Frage -> welches Werkzeug
1. "Wo stehen wir / was ist die Arbeitsliste?" -> `plan-schleife` (Workflow; Lage, Plan, Skeptiker) + `tools/bauweise_bilanz.py` (fehlende/ungemessene Teile) + Finder-Liste (Bildurteil: Workflow ad hoc, Sonnet je Fleck, jeden "echt"-Fall SELBST am Bild pruefen).
2. "Koennen wir das ueberhaupt messen / stimmen die Zahlen?" -> Skill `konvergenz-aufbauen` + Workflow `diskussion-panel` (Verteidiger/Kritiker/Pruefer) + `tools/messnachweis.py` (Null-/Positivkontrolle).
3. "Ganze Methode gegen das Ziel pruefen / Recherche im Web" -> Workflow `methoden-review` (woechentlich oder nach 2 flachen Laeufen).
4. "Neue Idee pruefen, bevor Rechenzeit fliesst" -> Workflow `versuch-messen` (Register/Lizenz, Messplan, Skeptiker). Vorher `python3 -I tools/wissen_suchen.py "<begriff>"`.
5. "Ein Bauteil bauen" -> Workflow `v3-bauteil` bzw. `bauteil-runde` (Worktree-Agent, Skills v3-rezept/3d-teilbau-runde/fassaden). Beweis Pflicht (unten).
6. "Rote Meldungen eines Kettenlaufs" -> Workflow `nach-dem-lauf`; "Objekte abnehmen" -> `abnahme-objekte`; "Ecken" -> `ecken-erkennung`.
7. "Nutzerfund, den der Finder nicht sah" -> Skill `fehlersucher-luecke`. "Messgeraet aendern" -> Skill `klassen-absicherung` (Korb B: gepaart + Positivkontrolle + Eintrag messgeraet_eingefroren.json).

## Feste Reihenfolge je Verbesserung
Lage (1) -> Idee/Recherche (3/4, Panel bei Streit) -> Bau (5) mit Vormessung auf wenigen Fotos (`--kameras_wie` mit verkleinerter kamera_liste)
-> voller Satz nur fuer den Gewinner -> Beweis: Restwert gepaart besser um > Band, keine Seite schlechter, Bild nicht schlechter,
Tests + `tools/bauen_abnehmen.sh` gruen, Erfindungs-Tor -> Merge -> neuer STL -> `handy-3d` (3D-Seite, Vorher/Nachher-Bild).
Ist der Restwert blind fuer das Detail (< 1 cm), entscheidet das Nebeneinander-Bild; ehrlich so berichten.

## Modellwahl (guenstigstes passendes)
Haiku/Sonnet: Lesen, Sortieren, Bildvorfilter (Sonnet ueberschaetzt "echt": Memory bildurteil-guenstiges-modell-ueberschaetzt-echt).
Opus: Bau, Methodenkritik, Skeptiker. Skripte statt Modell fuer Messen, Paaren, Merge-Pruefung.

## Betrieb (heute gelernt)
Max 2 Agenten + 1 Kette; EIN Messjob zugleich (RAM 15 GB); Maschine nie leer (Folgejob vorbereiten); Datenplatte `/media/oem/rcdaten`
(Ausfall 18.12. 08:55, Skript /media/oem/scan/platte_reparieren.sh); Tests nur in Checkout MIT .git; kein Merge ohne Beweis.
