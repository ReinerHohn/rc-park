# Zweige: Inventur, Integrationszweige, bewusst nicht gemergt (Unterast)  ← [pipeline](../pipeline.md) ← [PROJEKT.md](../../../PROJEKT.md)

## Warum (28.11.2026, Nutzer: "Ich will nichts verlieren. Wie konnte das passieren?")
Der Integrationszweig `merge-1128` (171 Commits: Kamerawahl je Zone, Sicht je Bildstelle, Tuer-Gewaende) lag neben main. Ketten 1128e/1128f liefen aus
main ohne ihn und zeigten Rueckschritt am Bestand-Tor (Eingang f02 50153 -> 1287, Tuer F1 0,81 -> 0,71), ~2 h verloren. Dasselbe am 27.11. (Kette 1127b,
Bestwerte aus merge_probe34). Zusaetzlich ~100 Zweige seit 20.11. nicht in main, ~93 nur lokal (am 28.11. nach origin/sicherung-zweige/ gesichert).

Belegte Ursachen:
1. Letzter Merge einer Merge-Probe nach main: Probe 31 am 25.11. 00:48. Probe 34 wurde von `merge_sperre.sh` blockiert (Logs ketten-probe-p34b/d/e:
   "MERGE GESPERRT ... fenster_tuer_f04 0.810->0.54"), obwohl der Rueckschritt aus Laeufen mit main-Code stammte. Die Sperre haengt am LETZTEN Lauf des
   Objekts, nicht am Codestand des zu mergenden Zweigs -> Verklemmung: der Fix kommt nicht nach main, weil main schlecht ist.
2. Parallelstrecke: merge-probe-34 (25.11.) -> integ-1122zm (26.11.) -> integ-main-1128 -> merge-1128 (28.11. 09:17-11:14). Kette 1122zm (aus
   merge_probe34) und 1128d (aus kette_integ) waren gruen - danach hat niemand nach main gemergt (Doku-Zeile 26352da88: "Merge nach main + Kettenlauf
   offen (Hauptagent)"). merge-1128e wurde 17:37 NEU VON MAIN abgezweigt statt von merge-1128.
3. Ketten liefen aus beliebigem Checkout (merge_probe34, kette_integ detached auf 26352da88 mit 20 gestagten tools-Dateien, Hauptordner main); Log und
   Bericht nannten den Codestand nicht - man sah ihn nur an Pfaden in Befehlszeilen.
4. Bestand-Tor kannte die Herkunft der Bestwerte nicht (Fix `worktree-agent-a682eae7dfecd6cf9` vom 28.11. 00:52 lag selbst ungemergt).
5. Keine Zweig-Inventur: Agentenvorlage, Skill kette-schleife und Uebergabe verlangten nie "welche Zweige sind offen?"; Agenten arbeiten in
   `worktree-agent-*` lokal, kein Push.

## Gilt
- Kette stempelt Codestand (`CODESTAND DES LAUFS`, Bericht `code_stand`) und bricht ab ohne Integrationszweig: `tools/kette_codestand.py`,
  Liste `tools/integrationszweige.txt` (neuer Integrationszweig -> sofort eintragen; nach Merge in main streichen). Ueberstimmen `RCPARK_PREFLIGHT_ZWEIG=0`.
- Bestand-Tor schreibt den Codestand der Bestwerte (`code`, `eingang_herkunft`) und meldet `CODESTAND-HINWEIS: Lauf ohne Commit X des Bestands` zuerst.
- Nach jeder Agentenrunde und am Sitzungsende: `python3 -I tools/zweige_inventur.py --kurz`; rc 3 -> `bash tools/zweige_sichern.sh` (nie --no-verify).
- Integrationszweig nie neu von main, solange ein aelterer offen ist.

## Offen
- `merge_sperre.sh` an den Codestand binden (Sperre nur, wenn der Rueckschritt-Lauf den zu mergenden Code enthielt) - Verklemmung Ursache 1.
- `tools/kette_preflight.py` (nur auf merge-1128) soll `kette_codestand.preflight()` aufrufen, sobald merge-1128 in main ist.
- 97 Zweige ohne Eintrag unten: je Zweig mergen oder mit Grund eintragen.

## Bewusst nicht gemergt (Allowlist fuer tools/zweige_inventur.py; Format: "- `zweig` - Grund (Datum)")
Ausnahmen per Muster ohne Eintrag: `kreis/*` (519 alte Kreis-Runden), `sicherung*`.
- `worktree-agent-a77a85617692b1d70` - abgelehnt: KET52 Konvergenzschleife loescht fotosichtbares Gewaende f03 (kreis.md 03.12.) (07.12.2026)
- `worktree-agent-a59a0b1c5d5f2d380` - abgelehnt: wolke_wahl Rueckschritt 10 -> 9/11 (schleife-synthetik-realitaet.md) (07.12.2026)
- `auto-1204j-0` - Inhalt zeilengleich in main (Pruefung hinzugefuegte Zeilen 07.12.) (07.12.2026)
- `auto-int-auto-1204j-0` - Inhalt zeilengleich in main (07.12.2026)
- `worktree-agent-ae7607cc9db43139a` - Inhalt zeilengleich in main (07.12.2026)
- `int-integration-1206e` - Inhalt in main (TOR102 linien_bauteile), Rest 1 Zeile (07.12.2026)
- `int-integration-1207a` - alle Patches in main (git cherry +0) (07.12.2026)
- `worktree-agent-a9133b26e2688eeaa` - ueberholt: Abweichungsfinder-Fassung 30.11., spaetere Fassung samt Abdeckungskarte in main (07.12.2026)
- `worktree-agent-ab87160908c47b242` - ruht: Mindestwand KET49 Splitter; Stufe seit 03.12. aus der Kette (Nutzer "raus"), wieder bei Druckfaehigkeit pruefen (07.12.2026)
- `worktree-agent-a375273d971b6bb8f` - ruht: Mindestwand BL6 Innenhaut; wie oben (07.12.2026)
- `worktree-agent-a700bdbff9d045f97` - Kern (knaggen_pfosten) in main, Rest 15 Zeilen umgang_aus_fotos ruht (07.12.2026)
- `worktree-agent-af57fdd5b839f216f` - ruht: Baustein ueberdachter Gang/Treppe ohne Aufrufer (07.12.2026)
- `worktree-agent-a0e9869fcfa7a37ee` - ruht: LIMAP-Linien als zweite Kantenquelle, Gewinn unbelegt; vor Wiederaufnahme Skill versuch-messen (07.12.2026)
- `k3-robust` - ruht: Bruecke/Kaufhaus, nicht im Schwabentor-Ziel (Reihenfolge 05.12.) (07.12.2026)
- `k4-diffrender` - ruht: Bruecke/Kaufhaus (07.12.2026)
- `bruecke-baustein` - ruht: Bruecke/Kaufhaus (07.12.2026)
- `worktree-agent-a4effedf10a2c8bdc` - ruht: Bruecke BA Kaufhaus, kein Gewinn gemessen (Commit-Betreff) (07.12.2026)
- `worktree-agent-a879bdfbbb00613d2` - ruht: Video-Bruecke lage-seiten (07.12.2026)
- `worktree-agent-a7cb464f361175467` - ruht: RAM-Buchung/Nebenbremse Kleinversuche (07.12.2026)
- `ram-je-stufe-1120` - ruht: Schalter RAM je Stufe, Standard aus (07.12.2026)
- `runpod-vorb` - ruht: Runpod-Vorbereitung dichte Wolke (07.12.2026)
- `worktree-agent-a250d1c46da5208e8` - ruht: bildwert_stufen (Fotowahl), fuer Foto-Anleitung (Reihenfolge 05.12. Schritt 2) wieder ansehen (07.12.2026)
- `worktree-agent-ad12fb0d85001e257` - ruht: Analyse Weg Hand->Kette 26.11., Doku (07.12.2026)
- `worktree-agent-a4afb39d7787266a6` - ruht: Schwellenregister-Nachtrag umgang_aus_fotos (50 Dateien, alt); bei naechstem tore-pruefen neu erheben (07.12.2026)
- `merge-probe-1122h` - ruht: alte Merge-Probe (07.12.2026)
- `worktree-agent-a0573651e96aa634b` - ueberholt: Bestandsschutz Tuer durch NICHT_FLACHE_TUEREN ersetzt (main b927222e0 KET51), Test tests/test_loch_tuer_bestandsschutz.py in main (Abnahme 07.12.) (07.12.2026)
