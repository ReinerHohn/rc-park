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
