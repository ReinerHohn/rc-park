---
name: tore-pruefen
description: RC-Park - alle Tore/Pruefungen/Waechter der Kette auf "Quatschregeln" pruefen (Sonderfall statt allgemeiner Foto-Rueckprojektion, Wolke bestimmt Gestalt, Verbot/Schwelle ohne Beleg, misst das Falsche, tot). Verwenden bei "Tore durchsuchen", "Quatschregeln", vor jedem NEUEN Tor/Waechter/Guard, nach 2 Kettenlaeufen ohne Gewinn, wenn ein Nutzerbefund kein Tor rot gemacht hat. Aufruf: "/tore-pruefen [tor-datei oder alle]".
---
Nutzer 29.11.2026: "Du sollst doch alle Kanten im 3D-Modell uebers echte Foto legen, gucken ob es passt. Das ist eine generell gueltige Regel. Da brauchst du kein Spezialtor." / "alle Tore durchsuchen auf solche Quatschregeln".

**Grundsatz:** Es gibt EINE allgemeine Pruefung der Gestalt: alle Modellkanten je Bauteil uebers echte Foto (Rueckprojektion: `tools/versuche/dreiervergleich_1128/dreiervergleich.py`, `tools/foto_diff.py`, `tools/teil_fotoform.py`; Zonen automatisch je Bauteil aus `tools/abdeckung_bauteile.py`). Neue Fragen (Richtung zu klein/gross, Pfostenzahl, ...) werden FELDER dieser Pruefung, kein neues Tor. Wolke/LoD2/DOM1/Laser nur Lage-Veto, Hoehe, Gegenprobe.

**Vor einem neuen Tor (Pflicht, 2 min):** Kann die Rueckprojektion das schon zeigen (Ueberlagerungsbild: gelbe Fotokante ohne Modell = zu klein/fehlt)? Dann dort ein Feld ergaenzen. Neues Tor nur mit benanntem Grund, warum die Rueckprojektion es nicht sehen kann (z. B. Druckbarkeit, Schweben, Lage).

**Pruefung aller Tore (als Agent, nur lesen, ~40 min, opus, kein Rechenjob waehrend Kette):** Tore finden ueber `tools/INDEX.md` -> `tools/index/*.md`, grep in `tools/gesamtkette.py` (tor, pruef, waechter, guard, veto, bestand, endmodell_tore), `tools/schwellen_register.json`, `tools/schnelltest.sh`. Je Tor bewerten:
- A Sonderfall der Rueckprojektion -> zusammenlegen.
- B Wolke/LoD2/DOM1/Laser bestimmt Gestalt oder waehlt Form -> Verstoss OBERSTE REGEL.
- C blockiert Besseres: Verbot ohne gemessene Kosten, Schwelle ohne Beleg, Rueckfall auf schlechtere Form, "nur melden" statt rot, "Konflikt/ok" durchgewunken.
- D misst das Falsche: F1 ohne Richtung, Median ueber schlechte Fotos, Pixelmaske statt Kante, Vergleich gegen alten Stand statt Foto.
- E tot: nie rot, nie gelesen, ohne Wirkung auf die Wahl.
Bericht als Liste (keine breite Tabelle): Datei:Zeile, was es prueft, Befund A-E/ok, Empfehlung; sortiert nach Schaden mit Beleg (Logzeile/Audit-JSON/Commit); gemessen von ANNAHME trennen; am Ende Vorschlag "wenige allgemeine Pruefungen".

**Danach:** Aenderungen nur mit Nutzer-Okay; je Aenderung Test rot->gruen, `tools/schnelltest.sh`; Versucht-Zeile im Wissensbaum (`Doku/projekt/pipeline/validierung.md`). Bekannte Quatschregeln (Belege): "kein Baukasten" (Uhr zerrissen, 21.-29.11.), Huellen-Rueckfall Dach, feste Zonenliste (Tuermchen nie gemessen), rote Tore als "Konflikt", eigenes Groessen-Tor statt Richtungsfeld (29.11.).
