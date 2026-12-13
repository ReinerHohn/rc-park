# Übergabe 13.12.2026 13:15
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME. Tokens sparen, Workflows statt Einzelagenten, keine Uhrzeitversprechen ohne Messung.

## Auftrag
- Ziel: Schwabentor automatisch aus der Kette, an jeder Stelle mindestens V3-Niveau (Foto|Kette|V3).
- „Ich habe gesagt Methode und nicht auf Einzelheiten fixieren." · „wir können ja nicht Speziallösungen für alles finden … generelle Methode"
- „Mach das, was uns weiter voranbringt." · „Schreib mal eine Gesamtfassung des Projekts, was wir schon versucht haben, wo wir scheitern" · „Kannst du mit Workflows noch effizienter arbeiten …"
- Standing: „immer weglöschen und wenn es weg kann, damit nichts aufgehalten wird" (fertige gepushte Agenten-Worktrees, Memory feedback-worktrees-loeschen-erlaubt).

## Erledigt und geprüft
- Gesamtfassung `Doku/projekt/pipeline/gesamtfassung_20261213.md` (Stand, 10 Fehler, Sackgassen, Wege 0-8, Workflow-Regeln); Zeiger in `modelle/ZIEL_PIPELINE_H0.md`. Committet+gepusht (int-stein1212b).
- Nullpaar 13.12.: Basis c63214065 neu gebaut = identisch (Restkarte 11956,8 -> 11956,8, Delta 0,0 m2). Kette deterministisch, gepaarte Messung belastbar (gemessen, `/media/oem/rcdaten/tmp/nullpaar1213_ergebnis.txt`).
- Treppenstufe der Modelle in `.claude/workflows/v3-bauteil.js` (sonnet max 60 Aufrufe -> einmal opus max 120 -> Schluss). Syntax nur grob geprüft, nie gelaufen.
- Zweige entschieden/zurückgestellt (`.claude/zweige_entschieden.json`): uhr-v3-1213, wand-anzug-1213, wand-stufe-1213, treppenturm-anschluss-1213, nord-vorbau-1213(-s2), fleck-gestalt-1212, finder-umriss-wand-1212, stein-einigkeit/int-stein1212.
- Stein-Lauf int-stein1212b: NICHT gemergt (rote Tore Tür f04, TOR186 West-Phantom). main hat nur Doku/Codex-Bericht (2cf2c80e1).

## Stand am Modell (nichts besser seit der Nacht)
- Fleckensumme Basis 55,15 (Band +-5,15), Restkarte 11957 m2 (Band 6,2), BAUWEISE 63/66 (nur Rückschritt-Wächter, sieht fehlende Teile nicht).
- Uhr: nicht V3. Wandstufe: baut nichts, Restkarte +82 m2 (Umgang z 36-38), Tor E3 (Uhr-Rückprojektion) einzeln brauchbar. Treppenturm-Anschlussdach: Stufe misst Ostseite ungültig (Ecken im Foto nicht gefunden), First z 14,14 grün gegen Codex-Marken. Nord-Galerie Fleck 1 (4,42)/2 (2,68): FINDER-Lücke (Malerei-Probe gesättigt), Gestalt stimmt (Kette 1,35-1,40 m, V3 1,35 m).
- Wand: echte Form = senkrecht + Rücksprung -13..-17 cm ab z 14-17 (Nord/West); Rahmenkippung 0,34 Grad kein Anzug.

## Läuft gerade
- Agent `ab616f1da5d9d1317` (sonnet, Worktree agent-ab616f1da5d9d1317, Zweige finder-malerei-a/b/c von 52fc5504d): Finder-Malerei-Probe mit korrigiertem fairen Messplan (Holdout martinstor + andere Flecken, unabhängige Größe foto_diff/foto_mass --tri, Nullkontrolle, Attrappen; Entscheidungszahlen: Fleck 1/2 mindestens -25 %, Summe/Restkarte im neuen Band, Laufzeit <= 1,5x). Meldet selbst per Handback. Scheitert Sonnet klar -> selbst auf opus hochstufen (SendMessage mit Fehlerliste).
- Job `rcpark-fm1213-base2` (Finder-Basislauf des Agenten, Log `/media/oem/scan/rc-park_daten/job_logs/fm1213-base2.log`) — nicht anfassen.
- Kein Merge vorgesehen: Finder-Änderung = Messgerät-Wechsel, Rauschband neu, nur nach Beschluss.

## Nächste Schritte
1. Handback von ab616f1da5d9d1317 abwarten, Ergebnis gegen die vorab gesetzten Zahlen prüfen (Bild + Fleckensumme mit Band zuerst), Holdout beachten; Entscheidung in zweige_entschieden.json.
2. Bei Erfolg: Nullpaar + neues Rauschband (`tools/abweichung_rauschen.py messen/auswerten`) für die neue finder_version, dann Wandstufe/Treppenturm mit neuem Finder neu messen.
3. Weg 1 aus Gesamtfassung: allgemeine Ecken-/Endpunkt-Peilung (löst Treppenturm-Anschlussdach, Traufecken, Uhr-Details); Prüfstein Codex-Fotomarken `Doku/projekt/pipeline/s0a_1213/anschluss_fotomarken.json` (Zweig codex-s0a-1213), nur als Abnahme.
4. E3 (Commit a08cec334 in wand-stufe-1213) einzeln einpflegen erst nach Nullpaar-geprüfter Kurzkette (bringt allein nur +0,004).
5. Weg 3: 16 Bestenliste-Regionen am Foto entscheiden (Review 10.12.).

## Entscheidungen des Nutzers
- ✓ Finder zuerst melden: Patch `/tmp/claude-29999/s/679559159377/scratchpad/bericht_waechter_finder.patch` liegt bereit; ? Hook darf nur der Nutzer ändern, noch nicht eingespielt (Inhalt: Regex akzeptiert Fleckensumme+Rauschband oder BAUWEISE).
- ✓ Wand lotrecht für den Druck. ✓ Treppenturm ruht, erst Ecken-Suche, keine Fotos nötig. ✓ Treppenstufe der Modelle. ✓ fairer Plan, Messung starten.
- ? Kontext-Hook bei > 60 % (Nutzerfrage 13:15, siehe Antwort im Chat: Skript liegt in `.claude/hooks/kontext_uebergabe.py` falls angelegt; Einbau in settings nur der Nutzer).
- ? Arch Linux: Empfehlung nein. ? Parallelität Schnelltest: nichts geändert. ? Massliste-Tor streng, Ostwand-Fotos f02 (früher).
- ? Löschen von 5 Worktrees mit nur erzeugten Ausgaben (martinstor): Klassifizierer blockierte → Freigabe in Berechtigungen nötig (agent-a05e8…, a4ef8…, ab343…, ada79…, a22bb…).

## Fehler und Lehren dieser Sitzung
- Nord-Galerie-Kästen als „Malerei wird Nische" erklärt ohne Beleg; falsch: Gestalt stimmt, Finder-Probe gesättigt. Hypothese vor Messung = Wiederholungsfehler (Wand als Schräge, Nische).
- Uhrzeit „12:10" ohne Laufzeitmessung versprochen. Einzelagenten ~300k Tokens je Runde; heute grob 1,3-1,5 Mio Tokens ohne Modellplus (ANNAHME aus Handback-Summen).
- BAUWEISE als Fortschritt gemeldet, obwohl sie fehlende Teile nicht sieht. Kurzkette meldet oft „MESSGERAET GEWECHSELT" → nur gepaarte Messung zählt. `pkill -f` mit eigenem Muster einmal vom Agenten benutzt.
- Lehren in gesamtfassung_20261213.md; Memory: feedback-worktrees-loeschen-erlaubt.

## Wichtige Pfade und Befehle
- Plan `/media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-13.md`; Diagnose Nord-Galerie `/media/oem/rcdaten/tmp/nordvorbau_1213/`; Wandstufe-Bilder `/media/oem/rcdaten/tmp/wand_stufe_1213/`; Fotoauftrag Treppenturm (nicht nötig) im Zweig treppenturm-anschluss-1213.
- Gepaarte Messung: `bash tools/gepaart_messen.sh ALT.stl NEU.stl TAG AUS DATEN objekt` (eigener Bash-Aufruf, run_in_background). Kurzkette: `tools/kurzkette.py lauf|sammel --repo R --basis_commit C --zweig n=ref`. Nullpaar-Worktree `/media/oem/rcdaten/rc-park_wt/nullpaar-basis-1213` (löschbar).

## Vorsicht
- Main-Checkout steht auf int-stein1212b mit uncommitteten Lauf-Ausgaben (masstabelle.json u. a.); nie `git add -A`; teil_03.stl nie committen. Nie zwei Kurzketten/Finderläufe gleichzeitig; Root war bei 2,4-5 GB frei, vor jedem Job `df -h /` prüfen (>= 3,1 GB).
- Aktive Agenten-Worktrees nicht löschen vor Handback; 76 Worktrees im Repo, fertige gepushte entfernen.
- Finder-Änderung nie mergen ohne neues Rauschband. Hooks nur der Nutzer. Toshiba-Platte nie anfassen.
