Du arbeitest im Repo rc-park (eigener git-Worktree). Deutsch, Anrede im Bericht "mein grosser Meister", keine breiten Tabellen.

Quelle: gpu_wache / Messung 04.12. 09:58 waehrend Kette kette-schwabentor-1204a: CPU 99,5 % (Last 52 auf 28 Threads), GPU 0 %; Stufenzeiten Kette 1130d (131 min):
konvergenz 13,8 min, fassaden_kette 11,2, bestand_tor 9,7, endmodell_tor 9,6, bauplan_uhren_variante 6,1, bauplan_vordach_profil 5,1, bauplan_ebenen 4,3, Bauten je 3-4.
BAUWEISE vorher: 63/75 (unveraendert erwartet - reine Beschleunigung)
Skills laden: `tools-pruefen`, `langer-job`, bei Generator-/Kettenausgabe `abnahme`. Im Bericht je Zeile "Skill geladen: <name>".
OBERSTE REGEL (CLAUDE.md): Gestalt nur aus Fotokanten - hier unberuehrt, Ergebnisse muessen gleich bleiben.
Wissenssuche "GPU Port Stufe konvergenz bestand_tor endmodell_tor fassaden_kette Laufzeit CPU": Doku/projekt/pipeline/stufen_graph.md:7-12 (Messung 28.11., Parallelgruppen,
Bau-Cache), Doku/projekt/betrieb/rechner-jobs.md:63-65, modelle/LOGBUCH_KETTE_LAUFZEIT_2026-11-29.md:24 (konvergenz CUDA OOM in Parallelgruppe), Memory feedback-alles-auf-gpu
(Abnahme = gleiches Ergebnis), Vorbild GPU-Generator (Commits e05831f75, 8a48bd6cd: Triton-Gauss + tools/gpu_morph.py, STL bitgleich, Bau 118 -> 60 s) - lesen.

## Auftrag (Nutzer-Vorgabe gilt: alles, was auf die GPU kann, auf die GPU)
1. Stufenzeiten aus dem Log des neuesten vollen Laufs (/media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-1204a.log, Zeitstempel je Stufe) - Top 8 nach Dauer.
2. Je Top-Stufe profilieren (py-spy oder cProfile in einer Kopie, nie im Hauptbaum): heisse Funktionen, Anteil CPU/einfaedig, was davon GPU-faehig ist
   (Rastern, Faltung, Distanzen, KNN, Rueckprojektion, Pixelvergleiche).
3. Die groessten Posten auf torch/GPU portieren (vorhandene Helfer zuerst: gpu_gauss.py, gpu_morph.py, GPU-KNN), Schalter je Port (Standard an erst nach Beleg),
   CPU-Fallback mit lauter WARNUNG. VRAM <= Buchung der Kette (RCPARK_GPU_MB), nie OOM.
4. Beleg je Port: gleiche Ausgaben wie CPU (sha bzw. Zahlen-Toleranz dokumentiert) an echten Schwabentor-Daten, Zeit alt/neu ruhig gemessen (ohne Hintergrundlast, gleiche Eingaben).
   Test rot->gruen (z. B. Gleichheit GPU/CPU), Zeile tools/schnelltest.sh, neue Konstanten in tools/schwellen_register.json.
5. `bash tools/schnelltest.sh`, `tools/regression.py modelle/martinstor/objekt.json --pruefen` GEPAART alt/neu (Basis 04.11. ist veraltet: 9 Abweichungen schon vorher -
   vergleiche Lauf alter Code vs neuer Code, wie gpustufen-reg 03.12.), Doku (Versucht-Zeile Doku/projekt/betrieb/rechner-jobs.md, Logbuch Laufzeit), baum_erzeugen, wissensbaum_luecken = 0.
Rechenlaeufe nur per `tools/job_start.sh` mit JOB_GPU_MB/JOB_RAM_MB (VRAM-Summe <= 7000 MiB, RAM 15 GB). Ausgaben nach /media/oem/rcdaten/tmp/gpu_stufen_0412/.

## Verbote
Kein RunPod. Nicht nach main mergen/pushen (Zweig committen). Keine Sollwerte lockern. Im Hauptbaum /home/oem/git/rc-park nichts anfassen, nie git stash / git add -A.
Nicht anfassen (andere Agenten): tools/fotowahl.py, tools/foto_suche.py, bauart_kanten, Rundkoerper/Portal-Code. Python: `tools/py <werkzeug>`.

## Bericht
Fehlerliste zuerst; Skill-geladen-Zeilen; "BAUWEISE nachher: unveraendert" (belegt); je Stufe Zeit alt/neu + Gleichheitsbeleg; Profil-Top-Funktionen; Test rot->gruen woertlich; Zweig + Commits.
