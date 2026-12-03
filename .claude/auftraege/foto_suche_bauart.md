Du arbeitest im Repo rc-park (eigener git-Worktree). Deutsch, Anrede im Bericht "mein grosser Meister", keine breiten Tabellen.

Quelle: foto_suche (Kettenstufe, echt /media/oem/rcdaten/tmp/foto_suche_0312/echt2/foto_suche.json: Durchfahrt f00 Breite FALSCH 4,870, Ausladung kein Mass)
Wissenssuche "Gewaende Laibung Durchfahrt foto_suche Fuge": Treffer kanten-messen.md:101 (Fotowahl+Suche), PLAN_HANDMODELL Stand 03.12. nachts, archiv STAND_2026-11-14 (Tordurchfahrt Spitzbogen) - lesen.
BAUWEISE vorher: 63/75 (tools/bauweise_bilanz.py modelle/schwabentor-1122)
Skills laden: `v3-rezept`, `linien-features`, `tools-pruefen`, fuer Rechenlaeufe `langer-job`. Im Bericht je Zeile "Skill geladen: <name>".
OBERSTE REGEL (CLAUDE.md): Gestalt nur aus Fotokanten; Wolke/LoD2/DOM1 nur Lage-Veto/Hoehe/Gegenprobe, nie Quelle der Gestalt.
Vor jedem neuen Ansatz: `python3 -I tools/wissen_suchen.py "<begriff>"`.

## Lage (Methodenwechsel Nutzer 03.12.: drei V3-Entscheidungen als Kettenregeln)
(1) Fotowahl `tools/fotowahl.py` und (3) Suche vom Foto aus `tools/foto_suche.py` (Stufe foto_suche, MIT_FOTO_SUCHE=1) sind gemergt (e34c2f034).
(2) Kantenwahl aus der Bauart `tools/bauart_kanten.py` ist gemergt (81176f3f3): jeder Baustein liefert erwartete Kanten (umriss/rahmen/laibung/ring/fuge,
Doppelkanten mit Abstand), `kante_signiert.messen(erwartet=)` nutzt sie. ABER foto_suche nutzt noch seine eigene, duenne Kantenliste
(`foto_suche.erwartete_kanten_aus_teil`: Oeffnung = nur zwei senkrechte Innenkanten, w 0). Folge echt: Durchfahrt-Kante links in einer Steinfuge
~0,2 m ausserhalb der Laibung (Bild /media/oem/rcdaten/tmp/foto_suche_0312/echt2/fs_98489846.jpg), "rolle innen" reicht nur bis DOPPEL_M 0,15.
Regel "Eine Entscheidung = eine Funktion" (Doku/projekt/pipeline.md Gilt): erwartete Kanten gibt es nur noch aus bauart_kanten.

## Auftrag
1. foto_suche holt die erwarteten Kanten aus bauart_kanten (kanten_objekt/kanten_zone bzw. die Bausteinfunktionen), erweitert um was foto_suche braucht
   (lage/bereich/w/rolle/seite); erwartete_kanten_aus_teil wird duenne Huelle oder verschwindet. Gewaende aussen/innen, Rahmen/Laibung, Uhr-Ringe als
   Doppelkanten in der Zuordnung; Fugen = keine erwartete Kante.
2. Ausladung: Tiefe nur mit beiden Kanten trianguliert; Fotowahl braucht dafuer Schraegsichten - pruefe, ob es im Fotosatz Schraegsichten gibt
   (fotowahl je Seite des Vorbaus); wenn nein: Fotoauftrag formulieren (welcher Standpunkt), kein Mass erfinden.
3. Synthetik zuerst ROT: Tor mit Gewaende (aussen + innen) in Mauerwerk mit Fuge 0,2 m neben der Laibung (tests/synth_foto_suche.py-Welt, GPU) -
   alt falsche Kante, neu richtige auf <= 1 cm; bestehende 15 Faelle bleiben gruen.
4. Echt Schwabentor: die 5 Parameter (Nische u0/u1, Durchfahrt Breite, Uhr d_aussen bzw. vektor/ra, Ausladung) mit der Stufe neu messen (Job);
   Bild je Parameter selbst ansehen; Durchfahrt muss auf der Laibung sitzen. Vergleich mit e34c2f034-Ergebnis.
5. Test (tools/test_*.py + Zeile tools/schnelltest.sh), `bash tools/schnelltest.sh` (bekannte Fremdfehler: Befund-Status, gpu_wache_stufe),
   Doku (Abschnitt in Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md, Stand in modelle/PLAN_HANDMODELL_IN_KETTE.md; kanten-messen.md
   ist am Budget 110 Zeilen -> aelteste Versucht-Zeile nach versucht_aelter.md), `python3 tools/baum_erzeugen.py`, wissensbaum_luecken = 0.
Rechenlaeufe nur per `tools/job_start.sh` mit JOB_GPU_MB/JOB_RAM_MB (VRAM-Summe <= 7000 MiB, RAM 15 GB, andere Agenten rechnen parallel).
Root-Platte knapp (~7 GB): Ausgaben nach /media/oem/rcdaten/tmp/foto_suche_0412/.

## Verbote
Kein RunPod. Nicht mergen, nicht nach main pushen (Zweig committen). Keine Handwerte, keine Sollwerte lockern. Im Hauptbaum /home/oem/git/rc-park
nichts anfassen, nie git stash / git add -A. Python: `tools/py <werkzeug>`. Nicht anfassen: Fotowahl-Altbestand (endmodell_tor, vordach_profil,
oeffnung_bauart, dach_wandbild - anderer Agent), putz_wandbild/quader_raster/gpu_gauss (GPU-Agent).

## Bericht
Fehlerliste zuerst; Skill-geladen-Zeilen; "BAUWEISE nachher: x/N oder unveraendert"; Synthetik rot->gruen woertlich; echt je Parameter Mass/SE/Fotos +
Bildpfad (selbst angesehen); Ausladung: Schraegsichten ja/nein bzw. Fotoauftrag; Zweig + Commits.
