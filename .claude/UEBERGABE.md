# Übergabe 12.12.2026 20:55
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, BAUWEISE-Zahl + Bild vor Fortschrittssatz, Schätzungen = ANNAHME. TOKENS EXTREM SPAREN (GPU darf kosten): Skripte vor LLM, cut/head, Läufe nur per `python3 -I tools/lauf_kurz.py <kurz_ordner>`, Warter statt Polling.

## Auftrag
- Aktives /goal: V3-Hybridmethode Fotos → druckbares H0-Modell autonom verbessern; Finder als Arbeitsliste; nur nach bestandener Prüfung übernehmen.
- Nutzer 12.12. abends (verärgert): „Ich hab doch gesagt, du sollst die Methode verbessern … V3 war so gut." · „Natürlich, immer Methode. … nicht auf Einzelheiten fixieren." · „Ich dachte, wir machen es … sowas wie V3 als Hybrid, damit wir mal überhaupt in die Nähe kommen. Aber ich sehe … nicht, dass wir in die Nähe kommen." · Duldung + Nachtlauf: „Ja, mach halt."
- Ziel: sichtbar Richtung V3 (grösste Lücke Sockel Nord/Süd 0–8 m Buckelquader), nur über allgemeine Methode. Morgen Sockel Kette|V3 als Bild = Entscheidung, ob der Weg trägt.

## Erledigt und geprüft
- `flecken-rangliste-1212` nach main (Konflikt lauf_kurz Docstring), Wissensbaum 0 Lücken, gepusht.
- liste_sha1 ohne Laufordner (c00645bf5): `abweichung_bilanz.liste_sha1`, Erzeuger tiefenprobe_flecken + Verbraucher kurzkette/gesamtkette; Nullpaar 143432/152822 jetzt gleich (ffce1c16). Freigabe in wiederverwendung_freigabe.json OFFEN (neues Nullpaar nötig). Doku laufzeit-gpu.md.
- 2 tote Verweise: RECHERCHE_BESSER_2026-11-25.md + PLAN_KONVERGENZ_SCHWABENTOR.md eingecheckt.
- `stein-einigkeit-1212`: Test grün, Belegbild nach_zone_w06.jpg zeigt Quader über Torbogen als Steine. Kurzkette kurz_20261212_194404: neu schlechter 0, besser 3, rot 2 alt (Massliste 2/48, Erfindung Tordurchfahrt), STL bytegleich (Fassaden prüft nur der volle Lauf).
- TOR71/72/78/102/123/150/173 geduldet bis 16.12. (Zitat). `uhr-mond-1212` in zweige_entschieden.json zurückgestellt.
- Nutzer-Screenshots „Uhr Schrott" = altes Bestandsbild 24.11. (ich hatte es als 2. Bild geschickt); heutiger Lauf: Uhr mit Ring/Ziffern/Zeigern, Openverse-Fremdfoto nicht mehr in der Auswahl.
- Agent `finder-umriss-wand-1212` (Worktree .claude/worktrees/agent-af4e4b47984c30b25, Kopf 0d1936aeb, gepusht, NICHT gemergt): Ursache abweichungsfinder.py:892 modellkanten Tiefensprung nur einseitig (streifender Umriss runder Körper vor Wand nie Kante) → symmetrisch; Test test_abweichung_umriss_vor_wand rot→grün; drehprofil seiten_abdeckung + „DREHKOERPER SEITE UNGEMESSEN". Gepaart 173145: 130→124 Befunde, Schwere 54,3→57,3 (Messgerät-Wechsel), Haube #8 1,30→1,58, aber KEIN neuer Befund an der oberen Haube (Foto 054 in Toleranz). Galerie Nord z 9,8 0,58→2,20 = Fehlalarm-Verdacht (b004.jpg). MM83 eingetragen.

## Läuft gerade
- Voller Lauf `rcpark-kette-schwabentor-stein1212` (gestartet ~21:30, Worktree `/media/oem/rcdaten/rc-park_wt/stein1212` @1f77f00e1, `--ab dach --bis vergleich`, Log `/media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-stein1212.log`, Ende `JOB_ENDE rc=`). Start per protokolliertem RCPARK_KURZKETTE_NOTAUS (Nutzer: „Mach, was uns zum Ziel bringt."), weil die Kurzkette kurz_20261212_202819 nur die 2 geerbten Rot hatte (neu schlechter 0). daten/schwab_auto + daten/schwabentor-1122 als Symlink eingehängt, int-stein1212 in integrationszweige.txt (nur im Zweig).
- Agent `fleck-gestalt-1212` (Punkte 1–5 FLECK_ZU_GESTALT: Verbindung zweier Körper aus Fotokanten; Nutzerfrage Treppentürmchen-Anschluss, war in V46 14.11. aus 1 Punkt + ANNAHME gebaut), ohne Kette/GPU solange Lauf aktiv.

## Nächste Schritte
1. Ist der volle Lauf fertig: Skill `lauf-auswerten`. Zuerst Sockel Nord/Süd 0–8 m Kette | V3 | Bestand als Bild (Vorlage `/media/oem/rcdaten/tmp/stein_einigkeit/kette_gegen_v3.jpg`) an den Nutzer. Bei Gewinn ohne Rückschritt int-stein1212 nach main (3d-zweig-einpflegen). Ist die Sperre rot oder der Lauf nicht gestartet: sperre-stein1212.txt lesen.
2. finder-umriss-wand-1212: eigene Kurzkette mit neuem Bezug/Rauschband, Galerie-Befund b004 klären, dann mergen. Danach: warum die obere Haube (Nutzermarkierung, Fotos commons_orig2__054/__188) weiter durchrutscht – gegen mehrere Fotos, nicht nur 054 (Skill fehlersucher-luecke).
3. Tiefenprobe-Freigabe: zwei Läufe mit gleichem STL unter neuem Code → Eintrag tiefenprobe_flecken in tools/wiederverwendung_freigabe.json.
4. FLECK_ZU_GESTALT Punkte 1–5 (Formauftrag-Abnehmer), Plan-Datei > 24 h → plan-schleife vorher.

## Entscheidungen des Nutzers
- ✓ Methode statt Einzelheiten; V3 = Massstab/Eichung, Hybrid soll in die Nähe von V3 führen. ✓ Duldung 7 TOR bis 16.12. + Nachtlauf.
- ? Massliste-Tor streng (`massliste-uneinig-1212`) · ? Mond-Zweig · ? Fotoauftrag Süd-Uhr · ? Worktree pick-par1212 löschen (braucht „Ja").

## Fehler und Lehren dieser Sitzung
- Die zwei Dauer-Rot (Erfindung Tordurchfahrt, Massliste 2/48) sperren JEDEN vollen Lauf (Kurzkette nie grün) – zuerst entscheiden/bearbeiten. Voller Lauf im Worktree braucht Eintrag in integrationszweige.txt + Symlinks der Daten (Preflight nennt sie).
- Vergleichsbild (Bestand 24.11.) nur per Bildunterschrift markiert → Nutzer hielt es für den neuen Stand. Lehre: Lauf/Bestand GROSS ins Bild schreiben (eigene Montage mit Kopfzeile), nie zwei lose Bilder.
- Viel Leitungsarbeit (Merges, Prüfsummen, Sperren) ohne sichtbaren Modellgewinn → Nutzer sieht keine Annäherung an V3. Zuerst den Hebel mit sichtbarer Wirkung (Sockel) ins Modell bringen.
- Merge von main in den Integrationszweig nach grüner Kurzkette machte eine zweite Kurzkette nötig (+28 min). Befund-Status vor der Kurzkette committen.

## Vorsicht
- Haupt-Checkout: `modelle/stl/kaufhaus_grob3_teile/{,lage/}teil_03.stl` (> 1 MB, kein LFS) uncommittet – nicht committen.
- Worktree stein1212 gehört dem Nachtlauf: nicht anfassen. Keine zweite Kette parallel. rcdaten ~95 % voll.
# Übergabe 12.12.2026 21:56
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, BAUWEISE-Zahl + Bild vor Fortschrittssatz, Schätzungen = ANNAHME. TOKENS EXTREM SPAREN: Skripte vor LLM, cut/head, `python3 -I tools/lauf_kurz.py <kurz_ordner>`, Warter statt Polling.
- /goal: V3-Hybridmethode Fotos → druckbares H0-Modell; nur Methode, keine Einzelheiten. Nutzer 12.12. abends (sehr verärgert, Schimpfwörter): „Ich habe gesagt Methode und nicht auf Einzelheiten fixieren." · „Ich dachte, wir machen es … sowas wie V3 als Hybrid, damit wir mal überhaupt in die Nähe kommen. Aber ich sehe … nicht, dass wir in die Nähe kommen." · „Morgen früh leckt mich am Arsch. Ich will so schnell es geht ein 3D-HTML, wo die neuen Fixes drin sind." · „Verdammt nochmal, ich dachte jetzt, wir werden schneller." → „Ja, mach das." (Fassade je Wand).
- Ziel: 3D-HTML mit Stein-Fix SOFORT nach Laufende zeigen; danach Laufzeit (Fassade je Wand) und Methodenstufen (Verbindung, Finder) einbringen.
- main: Rangliste (flecken-rangliste-1212), liste_sha1 ohne Laufordner (c00645bf5, Nullpaar 143432/152822 gleich), Doku-Dateien eingecheckt, Duldung TOR71/72/78/102/123/150/173 bis 16.12. (Zitat „Ja, mach halt."), Zweige uhr-mond-1212 + pick-par1212 zurückgestellt (pick-par-Eintrag liegt auf int-stein1212b).
- Kurzkette kurz_20261212_202819 (int-stein1212 @b6b238e05): BAUWEISE 63/66 → 63/66, neu schlechter 0, besser 3, rot 2 geerbt (Erfindung Tordurchfahrt, Massliste 2/48 – identisch main 173145), STL bytegleich.
- Fassadenstufe je Wand gemessen (Doku laufzeit-gpu.md 21:50, auf int-stein1212b): 35 min, Wände nacheinander, w06 13,2 min.
- Nutzer-Screenshots „Uhr Schrott" = Bestand 24.11.; heutiger Lauf Uhr besser, Openverse-Fremdfoto nicht mehr gewählt.
- finder-umriss-wand-1212 (0d1936aeb, gepusht, nicht gemergt): Umriss runder Körper vor Wand jetzt Kante; Attrappe rot→grün; obere Haube auf echtem Lauf weiter ohne Befund; Galerie b004 Fehlalarm-Verdacht.
- Voller Lauf `rcpark-kette-schwabentor-stein1212` im HAUPT-CHECKOUT auf Zweig `int-stein1212b` @e0d5dcca8+ (`--ab dach --bis vergleich`, RCPARK_KURZKETTE_NOTAUS mit Nutzerzitat „Mach, was uns zum Ziel bringt."). Log `/media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-stein1212.log`, 21:56 bei mono_w07 (nach Fassaden). Fertig = `JOB_ENDE rc=`.
- Warter `/tmp/claude-29999/s/421967670645/scratchpad/viewer_nach_lauf.sh` (Hintergrund): kopiert danach STL nach `/media/oem/rcdaten/tmp/viewer_1212/stein1212.stl`, baut `viewer_1212/schwabentor_wolke.html` (Stände stein1212 + vorlauf_202819.stl), Log `viewer_1212/bau_stein.log`. Neue Sitzung: Skript erneut starten oder Skill handy-3d Schritt 2.
- Agent `fleck-gestalt-1212` (Worktree .claude/worktrees/agent-a174e5eb547b709f6, Stand 87e25189b): Nullkontrolle rot (Schein-Körper Quaderwand Q1–Q3) → Ursache + Fix, Fleck-Bau Standard 0 bis grün. Nicht mergen vorher.
- Agent `fassade-je-wand-1212`: Fassadenstufe nur betroffene Wände neu (Frische per Inhalt), w06-Profil.
1. Nach JOB_ENDE: Log-Ende, `modelle/schwabentor-1122/audit/neben_details.jpg` + `seiten.jpg` ansehen, BAUWEISE (`tools/bauweise_bilanz.py`, vorher 63/66). Viewer prüfen (`viewer_1212/kontrolle/*`, Süd/Nord/West, Skill handy-3d 2b/2c), Artifact X1aPyZYN71M9qrPjYZkejf aktualisieren (Scratchpad-Kopie), Link + Sockel Kette|V3|Bestand GROSS beschriftet an Nutzer.
2. Haupt-Checkout erst nach Laufende zurück: `git checkout main`; Laufausgaben (modelle/…, messprotokoll K-*.json) nicht blind committen. Bei Gewinn ohne Rückschritt int-stein1212b nach main (3d-zweig-einpflegen), integrationszweige-Eintrag dann entfernen.
3. Die 2 Dauer-Rot (Erfindung Tordurchfahrt, Massliste 2/48) bearbeiten – sie sperren jeden vollen Lauf.
4. finder-umriss-wand-1212: eigene Kurzkette, neuer Bezug/Rauschband, b004 klären, mergen; obere Haube gegen mehrere Fotos.
5. Agentenberichte fleck-gestalt + fassade-je-wand abnehmen (3d-agent-abnahme).
- ✓ Methode statt Einzelheiten; Hybrid soll sichtbar an V3 heranführen. ✓ Duldung 7 TOR bis 16.12. ✓ Notausstieg für diesen einen Lauf. ✓ Fassade je Wand umbauen.
- ? Massliste-Tor streng · ? Mond-Zweige · ? Fotoauftrag Süd-Uhr · ? Worktrees pick-par1212/stein1212 löschen (braucht „Ja").
- Voller Lauf im Worktree zweimal abgebrochen (integrationszweige.txt, dann fehlende unversionierte Eingaben → 148-KB-STL, Bau-Wirkungstor fing es). Lehre: voller Lauf nur im Haupt-Checkout auf Integrationszweig.
- Main nach grüner Kurzkette in den Zweig gemergt → zweite Kurzkette (+22 min). Status/Merges vor der Kurzkette.
- Vergleichsbild Bestand 24.11. nur per Unterschrift markiert → Nutzer hielt es für neu. Lauf/Bestand GROSS ins Bild.
- Zeitschätzung „~40 min" zu knapp (Fassaden allein 35 min). Dauer aus Messung.
- Viel Leitungsarbeit ohne sichtbaren Modellgewinn – Nutzer verliert Geduld. Sichtbaren Hebel zuerst.
- Haupt-Checkout steht auf int-stein1212b und wird vom Lauf beschrieben – nichts auschecken bis JOB_ENDE; nur .claude/-Dateien gezielt committen.
- kaufhaus_grob3_teile/*teil_03.stl (> 1 MB) nie committen. Keine zweite Kette. rcdaten ~95 % voll. CPU-Wache meldet Hitze bis 97 °C.
# Übergabe 13.12.2026 00:25
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME. Tokens sparen (cut/head, Warter statt Polling).
- „Ich habe gesagt Methode und nicht auf Einzelheiten fixieren." · „wir können ja nicht Speziallösungen für alles finden … generelle Methode" (Beispiel Münster; Treppenturm = Rundkörper PLUS Verbindung zur Hauptwand)
- „Entscheide du. Wie gesagt, ich will den so gut wie V3 werden." · „die Uhr ist doch nicht gut. Das ist doch nicht V3-Niveau." · „beweise mir, dass du ein Ziel hast, wie wir jetzt da weiterkommen"
- Ziel: Schwabentor automatisch aus der Kette, im Bild Foto|Kette|V3 an jeder Stelle mind. V3; Messung: Bild + Fleckensumme (mit gültigem Rauschband) + BAUWEISE.
- Nutzer ist sehr verärgert (Schimpfwörter). Er versteht Peilung/Sweep inzwischen ungefähr: beide triangulieren; Peilung = Zuordnung bekannt, Sweep = Tiefe durchprobieren.
- Voller Lauf stein1212 (int-stein1212b) fertig 23:33, JOB_ENDE rc=6, 15/177 Stufen rot. BAUWEISE 69/72 (neue Zählregel; Bestand nach gleicher Regel 61/68). Bestand-Tor ROT: Tür f04 F1 0,727→0,548 (seit 04.12.), Fenster f03 West z 34,3 fehlt. NICHT gemergt.
- Bild Lauf|Bestand (groß beschriftet) an Nutzer: Uhr/Laterne/Vorbau besser als Bestand 24.11., Fensterrahmen zackige Platten, Uhr NICHT V3-Niveau.
- 3D-Seite aktualisiert (stein1212 + vorlauf_202819), 6 Pflichtansichten je Stand angesehen: Dach in Frontansichten kontrastarm, Ost/West fast glatt, Stein-Fix nur kleine Änderung Südwand. Link https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf
- Treppenturm: Renders main1206d, kurz_022704, kurz_140240(=173145), vorlauf_202819, stein1212 – ALLE ohne Anschlussdach. Bestand 24.11. hatte LoD2-Kasten als Verbindung (28.11. entfernt). Nutzer besteht: am 12.12. im HTML gesehen – auf Platte nicht gefunden, Screenshot erbeten (offen). Befund KET185 eingetragen (af8c4b405). Finder meldet die Stelle (stein1212 Befund #3 fehlt_kante [0.5,21.3,12.6] S 2,31).
- Zweige entschieden (.claude/zweige_entschieden.json, gepusht): massliste-uneinig-1212 zurückgestellt (Nutzerfrage offen), fassade-je-wand-1212 Merge erst nach vollem Lauf (Test 14 ok selbst nachgeprüft), uhr-mond-1212 NICHT übernommen (Uhr nach V3 mit fester Zeit).
- Agent fassade-je-wand fertig (Commit 350fa9277, gepusht). Haken: geändertes Objekt-STL → alle Fotostein-Wände neu → 0 min gespart (ANNAHME Normalfall). Prüfkopie fjw_nullpaar gelöscht (Nutzer „Wie du denkst").
- Plan-Schleife 13.12. (modus plan): /media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-13.md, Skeptiker hält NICHT (Uhr ist schon Vektor-Baukasten → Problem Lage/Innenfeld; Rauschband fehlt für Finder 4c541f2ce05c; Schnelltest-Befund 5 Tage alt; Zweigstau).
- Entscheidungen von Claude (Memory project-allgemein-statt-speziell-1212): keine Besitzer-Regel; Grundschicht Fotokanten + Anschlusskanten, Finder einzige Arbeitsliste, Familien nur Beschleuniger; Freiform (Münster) später.
- Agent U1 „Wandebene + Uhr nach V3" (Worktree, Zweig uhr-v3-1213, opus): allgemeine Stufe Wandebene je Seite aus Foto-Peilung → audit/wandebenen.json; Uhr Nord/Süd darauf (Mitte/Ø aus ≥ 3 Fotos, Baustein zifferblatt, feste Zeit, Zeiger 0,20 m davor); Bild Foto|alt|neu|V3. Danach: Skill 3d-agent-abnahme.
- Agent fleck-gestalt-1212 (Worktree .claude/worktrees/agent-a174e5eb547b709f6): Nullkontrolle grün, RCPARK_LUECKEN_FLECK_BAUEN=1 Standard, Stufe-1-Textur-Probe; voller Schnelltest lief, Handback ausstehend. Danach Kurzkette + Bild Treppenturm (Anschluss muss sichtbar sein), sonst kein Merge.
- Job rcpark-rauschen-stein1212 (Rauschband Finder 4c541f2ce05c, STL d290ea7f = Lauf): Log /media/oem/scan/rc-park_daten/job_logs/rauschen-stein1212.log, Ausgabe /media/oem/rcdaten/tmp/rauschen_stein1212, Ende `JOB_ENDE rc=`. Danach tools/abweichung_rauschen.json prüfen, stein1212 in den Konvergenz-Verlauf nachtragen (Plan S0b).
- rcpark-handy-1211 (Viewer-Dienst) läuft weiter.
1. Rauschband-Ergebnis lesen: `tail -4 /media/oem/scan/rc-park_daten/job_logs/rauschen-stein1212.log`; Verlauf nachtragen (S0b).
2. S0a: Nord-Konvergenz-F1 0,607→0,573 im Lauf stein1212 klären + Bestand-Rückschritte Tür f04 / Fenster f03 West (Ursache), dann Merge-Entscheid int-stein1212b (3d-zweig-einpflegen nur bei Gewinn ohne Rückschritt).
3. Haupt-Checkout erst danach `git checkout main`; Laufausgaben (modelle/…, messprotokoll K-*.json, masstabelle.json) nicht blind committen.
4. Handbacks U1 + fleck-gestalt abnehmen (3d-agent-abnahme): Bild gegen V3 bzw. Treppenturm-Render (modell_ansicht.py, Kamera --von 9 31 19 --nach 0.5 21.5 11.5 und --von 9 26 17 --nach 1 22 12.5).
5. Laut Plan danach: A Nord-Vorbau (Schwere 9,6), E Wandflächen S5 (8,9), C1 Traufkasten (5,45); S0d Schnelltest heute messen.
- ✓ Entscheide du (Methode, Zweige). ✓ Fassade je Wand umbauen. ✓ Prüfkopie löschen. ✓ Duldung 7 TOR bis 16.12.
- ? Massliste-Tor streng (uneinige Fotos rot) · ? Ja zum Löschen gemergter Worktrees · ? Ostwand-Fotos f02 · ? Screenshot des Stands mit Treppenturm-Anschluss (12.12.)
- Treppenturm: zuerst nur Stände ab 06.12. geprüft und „war nie da" gesagt – Bestand 24.11. hatte Verbindung. Lehre im Wissensbaum Doku/projekt/bauteile-kreis/formfamilien.md (12.12. nachts): Teil entfernen = prüfen, was es mitgetragen hat; gemeldet ≠ gebaut.
- „Uhr besser als Bestand" als Fortschritt verkauft – Maßstab ist V3, nicht Bestand.
- Erklärung Sweep/Peilung mit Fernglas-Bild verwirrend; tragfähig: Zuordnung bekannt (Peilung) vs. Tiefe durchprobieren (Sweep).
- Agenten-Wächter: Agentenauftrag braucht Quelle (maschinell), BAUWEISE vorher, Planschritt aus Plan ≤ 24 h; Nutzerzitate nie in Agentenaufträge.
## Wichtige Pfade und Befehle
- Vergleichsbilder: /tmp/claude-29999/s/679559159377/scratchpad/{neben_lauf_vs_bestand.jpg, tt_vergleich.jpg, ts_both.jpg} (flüchtig).
- Viewer-Stände: /media/oem/rcdaten/tmp/viewer_1212/ (stein1212.stl, vorlauf_202819.stl, schwabentor_wolke.html); ältere STL in viewer_1206/1208/1211.
- Pflichtansichten: /media/oem/rcdaten/tmp/ansicht_pflicht/bilder_fd42aa97707d0a91/.
- Haupt-Checkout steht noch auf int-stein1212b mit Laufausgaben (uncommittet) – nur gezielte Pfade committen.
- kaufhaus_grob3_teile/*teil_03.stl (> 1 MB) nie committen. Max 2 Agenten (U1 + fleck-gestalt laufen) + 1 Kette. rcdaten 95 % voll (97 GB frei).
# Übergabe 13.12.2026 13:15
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME. Tokens sparen, Workflows statt Einzelagenten, keine Uhrzeitversprechen ohne Messung.
- Ziel: Schwabentor automatisch aus der Kette, an jeder Stelle mindestens V3-Niveau (Foto|Kette|V3).
- „Ich habe gesagt Methode und nicht auf Einzelheiten fixieren." · „wir können ja nicht Speziallösungen für alles finden … generelle Methode"
- „Mach das, was uns weiter voranbringt." · „Schreib mal eine Gesamtfassung des Projekts, was wir schon versucht haben, wo wir scheitern" · „Kannst du mit Workflows noch effizienter arbeiten …"
- Standing: „immer weglöschen und wenn es weg kann, damit nichts aufgehalten wird" (fertige gepushte Agenten-Worktrees, Memory feedback-worktrees-loeschen-erlaubt).
- Gesamtfassung `Doku/projekt/pipeline/gesamtfassung_20261213.md` (Stand, 10 Fehler, Sackgassen, Wege 0-8, Workflow-Regeln); Zeiger in `modelle/ZIEL_PIPELINE_H0.md`. Committet+gepusht (int-stein1212b).
- Nullpaar 13.12.: Basis c63214065 neu gebaut = identisch (Restkarte 11956,8 -> 11956,8, Delta 0,0 m2). Kette deterministisch, gepaarte Messung belastbar (gemessen, `/media/oem/rcdaten/tmp/nullpaar1213_ergebnis.txt`).
- Treppenstufe der Modelle in `.claude/workflows/v3-bauteil.js` (sonnet max 60 Aufrufe -> einmal opus max 120 -> Schluss). Syntax nur grob geprüft, nie gelaufen.
- Zweige entschieden/zurückgestellt (`.claude/zweige_entschieden.json`): uhr-v3-1213, wand-anzug-1213, wand-stufe-1213, treppenturm-anschluss-1213, nord-vorbau-1213(-s2), fleck-gestalt-1212, finder-umriss-wand-1212, stein-einigkeit/int-stein1212.
- Stein-Lauf int-stein1212b: NICHT gemergt (rote Tore Tür f04, TOR186 West-Phantom). main hat nur Doku/Codex-Bericht (2cf2c80e1).
## Stand am Modell (nichts besser seit der Nacht)
- Fleckensumme Basis 55,15 (Band +-5,15), Restkarte 11957 m2 (Band 6,2), BAUWEISE 63/66 (nur Rückschritt-Wächter, sieht fehlende Teile nicht).
- Uhr: nicht V3. Wandstufe: baut nichts, Restkarte +82 m2 (Umgang z 36-38), Tor E3 (Uhr-Rückprojektion) einzeln brauchbar. Treppenturm-Anschlussdach: Stufe misst Ostseite ungültig (Ecken im Foto nicht gefunden), First z 14,14 grün gegen Codex-Marken. Nord-Galerie Fleck 1 (4,42)/2 (2,68): FINDER-Lücke (Malerei-Probe gesättigt), Gestalt stimmt (Kette 1,35-1,40 m, V3 1,35 m).
- Wand: echte Form = senkrecht + Rücksprung -13..-17 cm ab z 14-17 (Nord/West); Rahmenkippung 0,34 Grad kein Anzug.
- Agent `ab616f1da5d9d1317` (sonnet, Worktree agent-ab616f1da5d9d1317, Zweige finder-malerei-a/b/c von 52fc5504d): Finder-Malerei-Probe mit korrigiertem fairen Messplan (Holdout martinstor + andere Flecken, unabhängige Größe foto_diff/foto_mass --tri, Nullkontrolle, Attrappen; Entscheidungszahlen: Fleck 1/2 mindestens -25 %, Summe/Restkarte im neuen Band, Laufzeit <= 1,5x). Meldet selbst per Handback. Scheitert Sonnet klar -> selbst auf opus hochstufen (SendMessage mit Fehlerliste).
- Job `rcpark-fm1213-base2` (Finder-Basislauf des Agenten, Log `/media/oem/scan/rc-park_daten/job_logs/fm1213-base2.log`) — nicht anfassen.
- Kein Merge vorgesehen: Finder-Änderung = Messgerät-Wechsel, Rauschband neu, nur nach Beschluss.
1. Handback von ab616f1da5d9d1317 abwarten, Ergebnis gegen die vorab gesetzten Zahlen prüfen (Bild + Fleckensumme mit Band zuerst), Holdout beachten; Entscheidung in zweige_entschieden.json.
2. Bei Erfolg: Nullpaar + neues Rauschband (`tools/abweichung_rauschen.py messen/auswerten`) für die neue finder_version, dann Wandstufe/Treppenturm mit neuem Finder neu messen.
3. Weg 1 aus Gesamtfassung: allgemeine Ecken-/Endpunkt-Peilung (löst Treppenturm-Anschlussdach, Traufecken, Uhr-Details); Prüfstein Codex-Fotomarken `Doku/projekt/pipeline/s0a_1213/anschluss_fotomarken.json` (Zweig codex-s0a-1213), nur als Abnahme.
4. E3 (Commit a08cec334 in wand-stufe-1213) einzeln einpflegen erst nach Nullpaar-geprüfter Kurzkette (bringt allein nur +0,004).
5. Weg 3: 16 Bestenliste-Regionen am Foto entscheiden (Review 10.12.).
- ✓ Finder zuerst melden: Patch `/tmp/claude-29999/s/679559159377/scratchpad/bericht_waechter_finder.patch` liegt bereit; ? Hook darf nur der Nutzer ändern, noch nicht eingespielt (Inhalt: Regex akzeptiert Fleckensumme+Rauschband oder BAUWEISE).
- ✓ Wand lotrecht für den Druck. ✓ Treppenturm ruht, erst Ecken-Suche, keine Fotos nötig. ✓ Treppenstufe der Modelle. ✓ fairer Plan, Messung starten.
- ? Kontext-Hook bei > 60 % (Nutzerfrage 13:15, siehe Antwort im Chat: Skript liegt in `.claude/hooks/kontext_uebergabe.py` falls angelegt; Einbau in settings nur der Nutzer).
- ? Arch Linux: Empfehlung nein. ? Parallelität Schnelltest: nichts geändert. ? Massliste-Tor streng, Ostwand-Fotos f02 (früher).
- ? Löschen von 5 Worktrees mit nur erzeugten Ausgaben (martinstor): Klassifizierer blockierte → Freigabe in Berechtigungen nötig (agent-a05e8…, a4ef8…, ab343…, ada79…, a22bb…).
- Nord-Galerie-Kästen als „Malerei wird Nische" erklärt ohne Beleg; falsch: Gestalt stimmt, Finder-Probe gesättigt. Hypothese vor Messung = Wiederholungsfehler (Wand als Schräge, Nische).
- Uhrzeit „12:10" ohne Laufzeitmessung versprochen. Einzelagenten ~300k Tokens je Runde; heute grob 1,3-1,5 Mio Tokens ohne Modellplus (ANNAHME aus Handback-Summen).
- BAUWEISE als Fortschritt gemeldet, obwohl sie fehlende Teile nicht sieht. Kurzkette meldet oft „MESSGERAET GEWECHSELT" → nur gepaarte Messung zählt. `pkill -f` mit eigenem Muster einmal vom Agenten benutzt.
- Lehren in gesamtfassung_20261213.md; Memory: feedback-worktrees-loeschen-erlaubt.
- Plan `/media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-13.md`; Diagnose Nord-Galerie `/media/oem/rcdaten/tmp/nordvorbau_1213/`; Wandstufe-Bilder `/media/oem/rcdaten/tmp/wand_stufe_1213/`; Fotoauftrag Treppenturm (nicht nötig) im Zweig treppenturm-anschluss-1213.
- Gepaarte Messung: `bash tools/gepaart_messen.sh ALT.stl NEU.stl TAG AUS DATEN objekt` (eigener Bash-Aufruf, run_in_background). Kurzkette: `tools/kurzkette.py lauf|sammel --repo R --basis_commit C --zweig n=ref`. Nullpaar-Worktree `/media/oem/rcdaten/rc-park_wt/nullpaar-basis-1213` (löschbar).
- Main-Checkout steht auf int-stein1212b mit uncommitteten Lauf-Ausgaben (masstabelle.json u. a.); nie `git add -A`; teil_03.stl nie committen. Nie zwei Kurzketten/Finderläufe gleichzeitig; Root war bei 2,4-5 GB frei, vor jedem Job `df -h /` prüfen (>= 3,1 GB).
- Aktive Agenten-Worktrees nicht löschen vor Handback; 76 Worktrees im Repo, fertige gepushte entfernen.
- Finder-Änderung nie mergen ohne neues Rauschband. Hooks nur der Nutzer. Toshiba-Platte nie anfassen.
# Übergabe 14.12.2026 13:15
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME. Tokens sparen, Workflows/Agenten günstigstes Modell, keine Zeitversprechen ohne Messung.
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
- Nichts (alle Agenten fertig). Kein Kettenjob.
1. Nutzer tippt die Seiten L5/B5/R6 (Link s. u.), schickt die kopierten Exporte. Danach: `tools/ecken_wahl_zusammen.py` → eine Ecken-Datei → Stufe mit `--ecken_wahl` rechnen → Kurzkette (Skill langer-job) → Bild neben Bestand + BAUWEISE.
2. Nutzerentscheidung Bestand West: f03 Phantom streichen (Beleg west.jpg)? f04: `tools/bestand_ersetzen.py zone … --freigabe "<Zitat>"` ODER als Formfehler bauen; dann kennungen[] in TOR75/TOR121 eintragen, KET127 schliessen → main entsperrt.
3. Sechs Duldungen (TOR71/72/78/102/123/150) laufen 16.12. ab; Plan-Datei-24-h-Grenze (Hook, nur Nutzer).
4. Codex (5-h-Limit): Auftrag in Doku/projekt/pipeline/codex_ecken_auftrag/PROTOKOLL.md, Rückgabe auf Zweig codex-ecken-rueckgabe-1213; danach Workflow ecken-erkennung stufe "vergleich".
5. Vollen Schnelltest über int-stein1212b einmal in einem Worktree MIT Zweigname laufen lassen (detached HEAD gibt Auto-Schleife-Artefakt).
- ✓ Klickseite bauen, Stufe liest Klickwahl, Zufallsprobe, Beispiel/Schema im Tool, Fotowahl-Qualität, Relevanz.
- ? Bestand f03/f04 (s. oben), Duldungen, 24-h-Grenze, ob Schalter einzuschalten (alle AUS).
## Fehler und Lehren
- Falsche Aussagen zurückgenommen: Codex wähle Kante „automatisch" (war Handprobe); Verzeichnung (war Entfernung); Verdeckung löse Kantenwahl (nein); Fotoauftrag nötig (nein).
- Klickseiten waren erst unverständlich (Ecke nicht benannt, Laub/Ampel-Fotos): Eckenbeschreibung + Schema + Beispiel + Filter nachgebaut. Lehre: jedes Nutzer-Werkzeug erst selbst im Bild prüfen (Kontaktbild), bevor es rausgeht.
- Agentenwächter lehnt Quellen mit „Nutzer" ab: maschinelle Quelle nennen (Tor-Messung …). Befund-Status: in_arbeit zählt nach 24 h als ohne Entscheidung; nicht täglich neu etikettieren.
- Leerlauf-Hook feuert auch bei laufenden Schnelltests; Grund in /media/oem/scan/rc-park_daten/nachtfragen.md.
- Klick-Link (privat): https://claude.ai/artifact/Hnd7SVQQRNW59A9LtBdXHK ; Seiten/Exporte: /media/oem/rcdaten/tmp/klickseite_1214/ ; Kopien für Artifact im Session-Scratchpad.
- Kamerastand der Seiten: kurz_20261213_003812 ; Peilungsdateien /media/oem/rcdaten/tmp/anschlussdach_1213/ecken_peilung/{n_L,n_B,n_R08}.json.
- Plan /media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-14.md.
- Zweige-Entscheidungen .claude/zweige_entschieden.json (Stop-Hook verlangt Eintrag je worktree-agent-<id>).
- int-stein1212b NICHT nach main (West-Bestand-Bezug offen; letzter voller Lauf rc 6).
- Bestand/Sollwerte nie ohne Freigabe ändern. kaufhaus_grob3_teile/*teil_03.stl nie committen. Kein git stash ohne eindeutigen Tag. Schmutzige Worktrees a7f8bc…, ada794…, af441c… nicht ohne „Ja" löschen. Toshiba-Platte nie anfassen.
