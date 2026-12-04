Du arbeitest im Repo rc-park (eigener git-Worktree). Deutsch, Anrede im Bericht "mein grosser Meister", keine breiten Tabellen.

Quelle: endmodell_tor + stufigkeit_tor der Kette kette-schwabentor-1204a (04.12., Log /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-1204a.log), Befunde TOR60/TOR61/TOR62 in tools/befunde_status.json:
- TOR60 balkenkopf_f03_z220-224 F1 0.685 -> 0.282 RUECKSCHRITT gegen Bestand
- TOR61 ortsteine_f03_z93-261 F1 0.404 -> 0.364 RUECKSCHRITT gegen Bestand
- TOR62 STUFIGKEIT ROT fenster_f03 STUFIGER ALS BESTAND Ecken/m 3.4 -> 11.6 (im Bild neben_detail_fenster_f03.jpg: ausgefranster Klecks statt Gewaende-Rechteck)
Alle drei waren im Lauf kette-schwabentor-main-1130d (30.11.) NICHT rot -> durch einen Merge seit 30.11. 18:00 entstanden (Liste: git log --merges --since="2026-11-30 18:00" main).
TOR58/TOR59 (verdachung_f01, fenster_f01) sind widerlegt = bekannte Bestand-Phantome (TOR42/43) - NICHT bearbeiten.
BAUWEISE vorher: 68/78 (Kette 1204a)
Skills laden: `bauteil-runde`, `abnahme`, `tools-pruefen`, `langer-job`. Im Bericht je Zeile "Skill geladen: <name>".
OBERSTE REGEL (CLAUDE.md): Gestalt nur aus Fotokanten; Wolke/LoD2/DOM1 nur Lage-Veto/Hoehe/Gegenprobe, nie Quelle der Gestalt, auch nicht als Rueckfall.

Wissenssuche "Balkenkopf f03 Ortsteine Stufigkeit fenster_f03 Rueckschritt" (lesen):
- tools/test_steinteilung_werkstein.py:3 (Werkstein-Gewaende, Stufigkeits-Tor fand es; TOR44 fenster_f03_2 Ecken/m 7,6 -> 1,87 gefixt in cea4d4a72)
- modelle/PLAN_HANDMODELL_IN_KETTE.md:220 (Fenster f03/f03_2 Gewaende als Werkstein-Vektor)
- Doku/projekt/bauteile-kreis/kreis.md:57 (Kreis loescht fotosichtbares fenster_f03-Gewaende per R3)
- Doku/projekt/wolke-wandbild/oeffnungen.md:99, tools/loch_gewaende.py:5-8 (fenster_f03 = vergittertes Rechteckfenster in verzahntem Sandsteingewaende)
- Doku/projekt/kanten-messen/foto-tore.md:145 (Rueckschritt-Sperre, Phantom-Pruefung)

## Auftrag
1. URSACHE zuerst: welcher Merge seit 30.11. 18:00 macht balkenkopf_f03, ortsteine_f03, fenster_f03 schlechter? Vergleiche elemente.json / Massliste / STL-Zone des Laufs 1204a
   (/media/oem/scan/rc-park_daten/schwabentor-1122/) mit dem Bestand (modelle/schwabentor-1122/bestand/) und - wo noetig - Stufen alt/neu in einer KOPIE (Kurzkette: tools/kurzkette.py, nie im Hauptbaum rechnen).
   Bestand-Phantom-Pruefung zuerst: zeigt das Foto in der Zone wirklich das Bauteil des Bestands? (Beweisbild wie bestand/beweis_*_phantom_1201.jpg) - wenn Phantom: Beleg, kein Fix.
2. Fix GENERISCH im verursachenden Werkzeug (kein Hardcoding, kein Wert je Bauteil), Test rot -> gruen mit dem echten Fall.
3. Beleg: Kurzkette (job_start.sh, JOB_RAM_MB 5500) mit neuem Code: die drei Zonen nicht mehr rot, KEINE neue rote Zone, BAUWEISE nicht schlechter als 68/78 bzw. Kurzketten-Bezug;
   audit/neben_detail_fenster_f03.jpg + Balkenkopf-/Ortstein-Detail selbst ansehen und gegen bestand/ legen.
4. `bash tools/schnelltest.sh`, Doku (Versucht-Zeile im passenden Doku/projekt-Ast), `python3 tools/baum_erzeugen.py`, `python3 -I tools/wissensbaum_luecken.py` = 0.
Rechenlaeufe nur per `tools/job_start.sh` mit JOB_GPU_MB/JOB_RAM_MB (VRAM-Summe <= 7000 MiB, RAM 15 GB; anderer Agent rechnet parallel). Ausgaben nach /media/oem/rcdaten/tmp/rs_1204a/.

## Verbote
Kein RunPod. Nicht nach main mergen/pushen (Zweig committen). Keine Sollwerte/Schwellen lockern, keine Bestand-Zone streichen. Im Hauptbaum /home/oem/git/rc-park nichts anfassen, nie git stash / git add -A.
Nicht anfassen (anderer Agent): render_kern, gpu_*-Werkzeuge, Stufen-Parallelisierung. Python: `tools/py <werkzeug>`.

## Bericht
Fehlerliste zuerst; Skill-geladen-Zeilen; Ursache je Befund (Merge-Commit + Codezeile); Bild alt/neu (Pfade); "BAUWEISE nachher: x/N" aus der Kurzkette; Test rot->gruen woertlich; Zweig + Commits.
