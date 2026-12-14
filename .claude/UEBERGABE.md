# Übergabe 14.12.2026 13:15
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME. Tokens sparen, Workflows/Agenten günstigstes Modell, keine Zeitversprechen ohne Messung.

## Auftrag
- Ziel: Schwabentor automatisch aus der Kette, an jeder Stelle mindestens V3-Niveau; GENERELLE Methode, keine Speziallösungen.
- Zitate: „ich will ja die Wahl der richtigen Kante. Da will ich so gut werden wie Codex" · „Verdeckung in die Peilung, Ketten einschalten, ja klar, wenn es Verbesserung bringt" · „Wie du denkst" · „Ich meine im Tool drin oder ein Schema oder irgendwas, damit ich weiß, worum es überhaupt geht. Aber im Tool." · „Was sind das für komische Müllbilder?"
- Standing: fertige, gepushte, saubere Agenten-Worktrees sofort löschen (Dauer-Erlaubnis 13.12.); schmutzige nur nach „Ja". Codex-Übergabe: ALLERERSTE Zeile „JETZT AN CODEX SCHICKEN:" + kopierfertiger Text.

## Erledigt und geprüft (alles in int-stein1212b, gepusht)
- Klickwahl-Kette (Schalter ANSCHLUSSDACH_ECKEN_WAHL AUS, Stufendatei byte-identisch): Klickseite (tools/ecken_klickseite.py, ecken_wahl_lesen.py, ecken_wahl_zusammen.py), Stufe liest gewählte Ecken, Fotozahl-Tor (stützende Fotos neu gerechnet, ≥ 3), Zufallsprobe nur Warnung (R: gewählt z 3,28, falsche Kandidatin z 3,87 → trennt nicht, nur Klick entscheidet), Schema + Beispielfoto + Taste „Ecke nicht erkennbar", Kantenprüfung, Pose-/Herkunftsfilter, Relevanzmass. Tests einzeln grün.
- Nutzerklick R (Kandidat 2, 3,8 px) = Codex' Kandidat; Klick L (Kandidat 1) NICHT als Beleg gewertet (Kantenprüfung: Peilpunkt L an keiner Kante, Befund TOR189).
- GPU-Wache durchfahrt_innen: Ursache = Sammelzweige ohne WER180-Port; Befund widerlegt; CPU-Rückfall jetzt laut (gemerged).
- West-Rückschritt f03/f04 (TOR186/KET127): KEIN Code-Rückschritt, veralteter Bestand-Bezug (f03 Phantom, f04 verworfene Tür; TOR75/TOR121 nie zurückgeschrieben); rot_inventar meldet Widerspruch (gemerged). Beleg Doku/projekt/pipeline/west_rueckschritt_1214/README.md.
- Befunde: KET93/TOR122/KET169 gebaut, 5 HNG-Duplikate widerlegt; Sichtung /media/oem/rcdaten/tmp/befund_sichtung_1214.md (77 bleiben ohne Entscheidung).
- Schnelltest über Merge-Stand: nur Basis-Rot (Befund-Status, Doku-Worktrees, stufen_parallel Bedarf, Wissensbaum 3 Memory-Einträge); importe_pruefen-Dunder-Fix gepusht. Nach den letzten Merges (Pose, Relevanz, West) KEIN voller Lauf über int-stein.
- BAUWEISE 69/72 unverändert (nichts davon ist am Modell gemessen; kein Kettenlauf seit stein1212).

## Läuft gerade
- Nichts (alle Agenten fertig). Kein Kettenjob.

## Nächste Schritte
1. Nutzer tippt die Seiten L5/B5/R6 (Link s. u.), schickt die kopierten Exporte. Danach: `tools/ecken_wahl_zusammen.py` → eine Ecken-Datei → Stufe mit `--ecken_wahl` rechnen → Kurzkette (Skill langer-job) → Bild neben Bestand + BAUWEISE.
2. Nutzerentscheidung Bestand West: f03 Phantom streichen (Beleg west.jpg)? f04: `tools/bestand_ersetzen.py zone … --freigabe "<Zitat>"` ODER als Formfehler bauen; dann kennungen[] in TOR75/TOR121 eintragen, KET127 schliessen → main entsperrt.
3. Sechs Duldungen (TOR71/72/78/102/123/150) laufen 16.12. ab; Plan-Datei-24-h-Grenze (Hook, nur Nutzer).
4. Codex (5-h-Limit): Auftrag in Doku/projekt/pipeline/codex_ecken_auftrag/PROTOKOLL.md, Rückgabe auf Zweig codex-ecken-rueckgabe-1213; danach Workflow ecken-erkennung stufe "vergleich".
5. Vollen Schnelltest über int-stein1212b einmal in einem Worktree MIT Zweigname laufen lassen (detached HEAD gibt Auto-Schleife-Artefakt).

## Entscheidungen des Nutzers
- ✓ Klickseite bauen, Stufe liest Klickwahl, Zufallsprobe, Beispiel/Schema im Tool, Fotowahl-Qualität, Relevanz.
- ? Bestand f03/f04 (s. oben), Duldungen, 24-h-Grenze, ob Schalter einzuschalten (alle AUS).

## Fehler und Lehren
- Falsche Aussagen zurückgenommen: Codex wähle Kante „automatisch" (war Handprobe); Verzeichnung (war Entfernung); Verdeckung löse Kantenwahl (nein); Fotoauftrag nötig (nein).
- Klickseiten waren erst unverständlich (Ecke nicht benannt, Laub/Ampel-Fotos): Eckenbeschreibung + Schema + Beispiel + Filter nachgebaut. Lehre: jedes Nutzer-Werkzeug erst selbst im Bild prüfen (Kontaktbild), bevor es rausgeht.
- Agentenwächter lehnt Quellen mit „Nutzer" ab: maschinelle Quelle nennen (Tor-Messung …). Befund-Status: in_arbeit zählt nach 24 h als ohne Entscheidung; nicht täglich neu etikettieren.
- Leerlauf-Hook feuert auch bei laufenden Schnelltests; Grund in /media/oem/scan/rc-park_daten/nachtfragen.md.

## Wichtige Pfade und Befehle
- Klick-Link (privat): https://claude.ai/artifact/Hnd7SVQQRNW59A9LtBdXHK ; Seiten/Exporte: /media/oem/rcdaten/tmp/klickseite_1214/ ; Kopien für Artifact im Session-Scratchpad.
- Kamerastand der Seiten: kurz_20261213_003812 ; Peilungsdateien /media/oem/rcdaten/tmp/anschlussdach_1213/ecken_peilung/{n_L,n_B,n_R08}.json.
- Plan /media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-14.md.
- Zweige-Entscheidungen .claude/zweige_entschieden.json (Stop-Hook verlangt Eintrag je worktree-agent-<id>).

## Vorsicht
- int-stein1212b NICHT nach main (West-Bestand-Bezug offen; letzter voller Lauf rc 6).
- Bestand/Sollwerte nie ohne Freigabe ändern. kaufhaus_grob3_teile/*teil_03.stl nie committen. Kein git stash ohne eindeutigen Tag. Schmutzige Worktrees a7f8bc…, ada794…, af441c… nicht ohne „Ja" löschen. Toshiba-Platte nie anfassen.
