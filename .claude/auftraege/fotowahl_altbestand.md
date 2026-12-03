Du arbeitest im Repo rc-park (eigener git-Worktree). Deutsch, Anrede im Bericht "mein grosser Meister", keine breiten Tabellen.

Quelle: test_eine_fotowahl (Schnelltest-Waechter, Altbestand 10 Werkzeuge mit eigener Fotowahl)
BAUWEISE vorher: 63/75 (tools/bauweise_bilanz.py modelle/schwabentor-1122)
Skills laden: `tools-pruefen`, `abnahme` (falls Generator/Kettenausgabe betroffen), fuer Rechenlaeufe `langer-job`. Im Bericht je Zeile "Skill geladen: <name>".
OBERSTE REGEL (CLAUDE.md): Gestalt nur aus Fotokanten; Wolke/LoD2/DOM1 nur Lage-Veto/Hoehe/Gegenprobe.
Vor jedem neuen Ansatz: `python3 -I tools/wissen_suchen.py "<begriff>"`.

## Lage (Nutzer 03.12.: "Warum haben wir es nicht schon lange drin? Ich dachte, das ist die Methode")
Seit 03.12. gibt es EINE Fotowahl je Bauteil: `tools/fotowahl.py` (Sicht, Blick, m/px, Kamera-Lage, Stoermaske, Schaerfe relativ zum Satz; Grund je Foto).
Vorher hatte jede Stufe ihre eigene. Waechter `tools/test_eine_fotowahl.py` (ALT-Liste darf nur schrumpfen). Vorbild der Umstellung:
`tools/rueckrechnung_kette.py` fotowahl_filter (geometrischer Vorrat 2x -> fotowahl streicht -> auffuellen; Fehler laut, dann alter Weg) + `tools/test_rr_fotowahl.py`.

## Auftrag
Stelle die Kettenstufen mit eigener Fotowahl auf tools/fotowahl.py um, in dieser Reihenfolge (Kette nutzt sie):
endmodell_tor.fotos_waehlen, vordach_profil.fotos_waehlen, oeffnung_bauart.fotos_waehlen, dach_wandbild.fotos_waehlen.
NICHT anfassen: kante_signiert.py, rueckprojektion.py, foto_suche.py (anderer Agent). Je Werkzeug:
1. Was die alte Wahl tut, was fotowahl.py anders tut (Unterschiede benennen; fehlt fotowahl.py ein Kriterium, das alte hat, ERGAENZE es dort generisch, nicht lokal).
2. Umstellen (alte Funktion wird duenne Huelle oder verschwindet), aus ALT in test_eine_fotowahl.py streichen.
3. Beleg je Werkzeug am Schwabentor: Fotoliste alt/neu mit Grund je gestrichenem Foto; ausgeschlossene Fotos SELBST ANSEHEN (wirklich unscharf/verdeckt?).
   Ausgabe der Stufe alt/neu vergleichen; jede Aenderung am Bild der Stufe ansehen. Wird eine Stufe schlechter: nicht umstellen, Ursache benennen.
4. Test je Werkzeug (rot auf altem Code), Zeile in tools/schnelltest.sh, `bash tools/schnelltest.sh` (bekannte Fremdfehler: Befund-Status,
   Worktree-Zaehlung, gpu_wache_stufe, stufen_parallel_bedarf), Doku (Doku/projekt/pipeline.md Gilt-Zeile "Eine Entscheidung = eine Funktion" ergaenzen),
   `python3 tools/baum_erzeugen.py`, wissensbaum_luecken = 0.
Rechenlaeufe nur per `tools/job_start.sh` mit JOB_GPU_MB/JOB_RAM_MB (VRAM-Summe <= 7000 MiB, RAM 15 GB, andere Agenten rechnen parallel).

## Verbote
Kein RunPod. Nicht mergen, nicht nach main pushen (Zweig committen). Keine Sollwerte lockern. Im Hauptbaum /home/oem/git/rc-park nichts anfassen,
nie git stash / git add -A. Python: `tools/py <werkzeug>`.

## Bericht
Fehlerliste zuerst; Skill-geladen-Zeilen; "BAUWEISE nachher: x/N oder unveraendert"; je Werkzeug: umgestellt ja/nein, Fotoliste alt/neu, angesehene
ausgeschlossene Fotos (Pfad), Stufenausgabe alt/neu; Test rot->gruen woertlich; ALT-Liste vorher/nachher; Zweig + Commits.
