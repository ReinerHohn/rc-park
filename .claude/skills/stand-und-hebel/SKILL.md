---
name: stand-und-hebel
description: RC-Park - die immer gleiche Nutzerfrage in einem Zug beantworten UND handeln - "wo stehen wir", "wann kommt das naechste Ergebnis", "was koennen wir noch verbessern/optimieren/beschleunigen", "recherchiere", "was kann ich tun". Misst Stand + ETA, sucht Hebel (Messung, Befunde, Wissensbaum, Web-Recherche), startet den besten freien Hebel selbst. Aufruf: "/stand-und-hebel".
---
Anlass (Nutzer 04.12.2026): "ich frage das immer wieder das Gleiche ... was koennen wir verbessern, optimieren, du sollst recherchieren und wann kommt das naechste Ergebnis". Antwort nie nur Liste - der beste freie Hebel wird im selben Zug gestartet.
Anrede "mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schaetzungen heissen ANNAHME.

## 1. Stand messen (nicht erinnern)
- `date +%H:%M; systemctl --user list-units 'rcpark-*' --no-legend | grep -vE "wache|leistung|kuehl"` (laufende Jobs), `uptime` (Last / 28 Threads), `nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader`.
- Laufende Agenten: eigene Task-Liste bzw. ListAgents (max 2 Agenten + 1 Kette). Nie Agenten-Ausgabedateien lesen.
- Laeuft eine Kette: letzte Stufe `grep -E "^\[[0-9:]+\] " <log> | tail -1`; ETA = gleiche Stufe im letzten vollen Lauf
  (`/media/oem/scan/rc-park_daten/job_logs/kette-<obj>-*.log`) -> dessen Restdauer bis `Kette Ende` addieren. Kurzkette ~7 min.
- Letztes Ergebnis: `modelle/<obj>/audit/bauweise_bilanz.json` (x/N, zeit) + Datum von `audit/neben_details.jpg`; ist es neuer als die letzte Meldung -> erst Bild ansehen + schicken (Skill `kette-schleife` Schritt 2).

## 2. Hebel suchen (vier Quellen, jede mit Beleg)
1. **Zeit:** `python3 -I tools/laufzeit_vergleich.py <vorletzter>.log <letzter>.log` (LANGSAMER/SCHNELLER je Stufe, Zeile LAUFZEIT-RUECKSCHRITT -> Befund LZ + Agent), Stufenzeiten Top 8, Last/GPU WAEHREND der langen Stufen (Last << 28 = serielle Schleife; GPU 0 % = CPU-Stufe). Speicherspitzen `/media/oem/scan/rc-park_daten/speicher_spitzen.jsonl`.
2. **Bauweise:** `python3 -I tools/befund_status.py liste` (offen/in_arbeit > 24 h), BAUWEISE-ROT-Zeile des Laufs (UNGEMESSEN/katalog), naechster Punkt der Checkliste in `modelle/PLAN_HANDMODELL_IN_KETTE.md`.
3. **Schon versucht?** `python3 -I tools/wissen_suchen.py "<hebel>"` je Kandidat; `modelle/NICHTS_GEBRACHT.md`. Gescheitertes nur mit neuer Ursache wieder anfassen.
4. **Recherche (Pflicht, wenn der Nutzer "recherchieren"/"optimieren" sagt):** fuer die 1-2 groessten Zeit-/Qualitaetshebel WebSearch (standard; mehrere Suchen in einem Zug),
   z. B. Bibliothek/Technik fuer den gemessenen Engpass. Lizenz gegen `modelle/LIZENZ_WERKZEUGE.md` (nur verkaufstauglich, NC nur Test). Nichts installieren ohne Nutzerentscheidung.

## 3. Handeln (im selben Zug)
- Freier Agentenplatz -> Top-Hebel als Agent (Auftrag nach `.claude/auftraege/`, Quelle maschinell, "BAUWEISE vorher:", Skill-Namen, Wissenssuche-Ergebnis, OBERSTE REGEL).
- Kein Platz -> Hebel in die Antwort als "naechster Agent, sobald <Agent> fertig (~Uhrzeit)".
- Was nur der Nutzer kann (Kauf, sudo, Loesch-/Bestand-Entscheidung) getrennt und knapp nennen, mit Wirkung.
- Messung waehrend Ueberlast (Last > 28) ist nicht ruhig -> Agent bitten, die Zeitmessung spaeter zu wiederholen.

## 4. Antwortform (kurz)
1. Was nicht stimmt / wo es hakt (gemessen).
2. "Naechstes Ergebnis: <Uhrzeit> - <was>" je laufendem Agent/Job; danach naechster Kettenlauf + Uhrzeit Bild/BAUWEISE.
3. Hebel nach Wirkung (Zeit je Lauf bzw. BAUWEISE), je Hebel: Beleg oder ANNAHME, wer (Agent/ich/Nutzer), Status (laeuft/gestartet/wartet).
4. Recherche-Fund in 1-3 Zeilen mit Quelle + Lizenz.
Fortschritt am Modell nur mit "BAUWEISE x/N vorher -> nachher" + Bild (Bericht-Waechter), sonst als ungemessen formulieren.
