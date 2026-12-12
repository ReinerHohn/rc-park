# Übergabe an Codex 13.12.2026 00:30: Stand Schwabentor-Kette + dein Auftrag (S0a Rückschritte stein1212)

Lies zuerst `AGENTS.md`, dann diese Datei. Volle Lage für Claude-Sitzungen: `.claude/UEBERGABE.md` (gleicher Stand). Plan über alle Befunde:
`/media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-13.md` (Skeptiker-Einwände am Ende beachten).

## Ziel des Nutzers (wörtlich)
- „Ich habe gesagt Methode und nicht auf Einzelheiten fixieren." · „wir können ja nicht Speziallösungen für alles finden … generelle Methode"
- „Entscheide du. Wie gesagt, ich will den so gut wie V3 werden." · „die Uhr ist doch nicht gut. Das ist doch nicht V3-Niveau."
- Ziel: Schwabentor automatisch aus der Kette, im Bild Foto | Kette | V3 (`modelle/stl/schwab_v3_1-87.stl`) an jeder Stelle mindestens V3.

## Regeln (hart, Kurzfassung – Details AGENTS.md / CLAUDE.md)
- Gestalt nur aus Fotokanten (`modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md`); dichte Wolke/LoD2 nur Lage-Veto/Gegenprobe. Maßstab k aus JSON, nie Zollstock.
- Keine Sonderlösung je Bauteil: allgemeine Stufe, Abweichungsfinder (`tools/abweichungsfinder.py`) = Arbeitsliste. Verwerfen nur mit benannter Ursache.
- Eigener Worktree + Zweig `codex-s0a-1213`, NICHT nach main mergen, Haupt-Checkout `/home/oem/git/rc-park` nicht anfassen (steht auf int-stein1212b mit Laufausgaben).
- Kein `git add -A`, nichts > 1 MB ohne LFS. Lange Rechnungen nur `tools/job_start.sh` (JOB_GPU_MB/JOB_RAM_MB), VRAM-Summe ≤ 7000 MiB. Keine Kette starten.
- Python: `tools/py <werkzeug.py>` (wählt venv). Ausgaben kürzen (head/cut). Vor neuem Ansatz `python3 -I tools/wissen_suchen.py "<begriff>"`.

## Stand (in dieser Sitzung gemessen)
- Voller Lauf stein1212 (Zweig int-stein1212b) 12.12. 23:33, `JOB_ENDE rc=6`, 15/177 Stufen rot. Log `/media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-stein1212.log`.
  Ergebnis im Haupt-Checkout `modelle/schwabentor-1122/audit/` (neben_details.jpg, abweichungen.json STL-sha1 d290ea7f, bauweise_bilanz.json). STL-Kopie `/media/oem/rcdaten/tmp/viewer_1212/stein1212.stl`.
- BAUWEISE 69/72 (neue Zählregel; Bestand nach gleicher Regel 61/68). Abweichungsfinder: 107 Flecken, Schwere 61,19 – NICHT vergleichbar mit früheren Läufen (Finder 4c541f2ce05c, Rauschband fehlt; Job läuft, s. u.).
- Bestand-Tor ROT: `fenster_tuer_f04` F1 0,727→0,548 (seit 04.12., TOR75/KET76, Zweig ursache-tor75), `BAUTEIL fenster f03 (West, u +0.95, z 34.31, 0.45 x 0.98 m) fehlt gegenueber Bestand`. Konvergenz-F1 Nord 0,607→0,573.
- Weitere rote Stufen: bauen (Gegenprobe CB), Nebenprüfung mit Traceback, Massliste-Tor, Freiraum-Tor (ohne_zone x3.1 y14.4 z6.0, x4.6 y19.6 z13.7), Tauschtest (bauplan_hoehen +x z29.83 hängt am Vormodell, d +2,29 m), Bestenliste, kein_durchlass.
- Bild: Uhr/Laterne/Nord-Vorbau besser als Bestand 24.11., Fensterrahmen als zackige Platten, Ost/West fast glatt. Uhr nicht V3-Niveau.

## Läuft (NICHT anfassen, keine Doppelarbeit)
- Claude-Agent U1 (Zweig uhr-v3-1213): allgemeine Stufe „Wandebene je Seite aus Foto-Peilung" + Uhr nach V3 (feste Zeit, Baustein zifferblatt).
- Claude-Agent fleck-gestalt-1212: Stufe `luecken_aus_kanten` (Anschluss Treppenturm-Kegeldach→Hauptwand, Befund KET185, Finder-Befund #3 S 2,31).
- Job `rcpark-rauschen-stein1212` (Rauschband neuer Finder), Ausgabe `/media/oem/rcdaten/tmp/rauschen_stein1212`.

## Dein Auftrag: Plan-Schritt S0a – Rückschritte des Laufs stein1212 erklären (nur Ursache, kein Fix ohne Beleg)
Quelle: bestand_rueckschritt + konvergenz im Log oben. BAUWEISE vorher: 69/72.
1. Fenster f03 West z 34,31 „fehlt gegenüber Bestand": In welcher Stufe verschwindet es (elemente.json / Fassaden- und Öffnungsstufen des Laufs gegen Vorlauf kurz_20261212_202819
   unter `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/`)? Foto prüfen: gibt es das Fenster wirklich (≥ 3 Fotos)? Ergebnis: echt verloren / Bestand war Phantom.
2. Tür f04 F1 0,727→0,548: besteht seit 04.12. (Doku/projekt/bauteile-kreis.md, Einträge 04.12. TOR55/TOR75). Nur prüfen, ob stein1212 etwas Neues hinzufügt; sonst als geerbt belegen.
3. Konvergenz-F1 Nord 0,607→0,573: welche Kameras/Zonen tragen den Rückgang (gepaart, gleiche Kameras, `abweichungsfinder.py --kameras_wie`)? Stein-Fix (Südwand) oder anderes?
4. Je Punkt: Klasse benennen, Test der den Rückschritt rot macht (falls noch keiner rot war), Fix nur wenn Ursache belegt; sonst Befund mit Beleg
   (`python3 -I tools/befund_status.py neu --quelle tor --objekt schwabentor-1122 --text "RUECKSCHRITT ..."`).
Abnahme: Bericht mit Bildern (Foto | Vorlauf | stein1212 je Punkt, groß beschriftet), Zweig + Commit, `bash tools/schnelltest.sh` nicht schlechter als vorher
(heutigen Stand vorher selbst messen – der letzte bekannte Wert ist vom 08.12. und veraltet). Bericht kurz, Fehler zuerst, ANNAHMEN markiert,
Empfehlung: int-stein1212b nach main ja/nein mit Begründung.

## Offene Nutzerentscheidungen (nicht selbst entscheiden)
Massliste-Tor streng (Zweig massliste-uneinig-1212) · Löschen gemergter Worktrees · Ostwand-Fotos f02 · Screenshot Treppenturm-Anschluss 12.12.
