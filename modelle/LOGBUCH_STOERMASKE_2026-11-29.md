# Logbuch Störmaske in Messung und Formstufe, 29.11.2026 (Agent im Worktree, nur Code + synthetische Tests)
Anlass (Nutzer 29.11.: "Also wird es Sinn machen, dass man Baumfotos filtert"): Bei fenster_f01 (Schwabentor) zeigt ein reines Laubfoto online_orig__od_03 F1 0,94 (V3) bzw. 0,86 (Kette) und war das „Bestfoto“. Laub hat überall Kanten, deshalb gilt jede Modellkante als bestätigt.
Fehlerklasse: Verdeckung durch Dinge, die das Modell nie hat, wird in Messung UND Formstufe nicht ausgeschlossen.

## Fehler und Grenzen zuerst
- Echte A/B-Messung NICHT gefahren (lokal lief Kette 1129b). Auf diesem Rechner fehlen die SegFormer-Gewichte (nvidia/segformer-b4-finetuned-ade-512-512, nur OWLv2 in /media/oem/scan/hf_cache). Die Kettenstufe `stoermaske` endet hier mit rc 1, die Kette meldet das rot.
- In foto_stoermaske braucht „tree“ Bodenkontakt (Schutz gegen maskierte Wappen). Ein reines Laubfoto ohne sichtbaren Stamm wird deshalb vielleicht NICHT maskiert. Ungeprüft, das soll die Pod-Messung zeigen.
- Nicht verdrahtet: das foto_diff-Fototor (foto_tor_bezug), das Wandbild (fassade_ortho/fassade_fein), ebene_sicht (Sicht am Foto) und andere Leser von kanten/stabil (kanten_features, rippen_f1 ...).
- Maskierte Nachbarpixel im Sweep zählen als „keine Kante“, ihr Nenner bleibt gleich. Das ist strenger als nötig und erzeugt nie einen Scheinbeleg.
- Voller Schnelltest nicht gefahren (Kette lief). Ein versehentlich gestarteter Lauf wurde nach ca. 1 min abgebrochen.

## Was gebaut wurde
- `tools/stoer_sicht.py`: Schalter RCPARK_STOERMASKE (Standard an), SICHT_MIN 0,5 (Mehrheitsdefinition, Register), Zone maskieren, Rohmasken auf Stabilkarten.
- `teil_fotoform.teil_kern`: Foto für ein Teil ausgeschlossen, wenn weniger als 50 % frei → `stoermaske_ausgeschlossen`. Etikett `_stoermaske` nur, wenn eine Maske benutzt wurde. Zeile „STOERMASKE: n maskiert, m OHNE Maske, k ausgeschlossen“. `--stoermaske_objekt`.
- `foto_stoermaske --roh --ausrichtung --bilder`: Rohmasken ohne K-Dateien. `maske_laden` entzerrt Rohmasken mit k1.
- `kanten_tiefe_sweep_flaeche`: maskierte Stabilkarten-Pixel werden 0, dazu `<out>.stoermaske.json`. Die Kantenstufe übernimmt den Block `stoermaske` in den kanten_bericht.
- `gesamtkette`: Stufe `stoermaske` nach kanten_mit_zusatz und vor der Kantenstufe, `RCPARK_STOERMASKE_ROH` für alle Folgestufen. Rote Notizen bei fehlenden Masken.
- Dreiervergleich: `--stoermaske an|aus`. Je Zone steht „Fotos gewertet / wegen Maske ausgeschlossen“. Ausgeschlossene Fotos stehen nie in f1_je_foto, können also kein Bestfoto sein.

## Tests
- `tools/test_stoer_sicht.py` (im Schnelltest). ROT am alten Code: /media/oem/rcdaten/tmp/agent_stoermaske_1129/rot_alt.log (8 FEHLER, u. a. „a Standardweg: ... (Ergebnis: F1 0.93 gewertet)“, „d ... (658 Punkte < 5 cm, Grenze 20)“). GRÜN: gruen.log (BESTANDEN).
- test_kantenstufe_kreis, test_kantenstufe_traufzone, test_bestand_tor_buendel, test_tor_wirkung, test_schwellen_beleg: bestanden.

## Nachbesserung nach der Pod-Messung
Fehler zuerst:
- Kahles Geäst wurde nicht maskiert: eigen 153459/153501, commons 192 und ov_0038 standen auf „kein Bodenkontakt“. Die Bodenpflicht für „tree“ ließ Bewuchs ohne sichtbaren Stamm durch.
- Feines Geäst VOR der Wand (SegFormer nennt es „building“) bleibt unmaskiert, z. B. im Videobild vf_006 links vom Turm. Ein Liniendetektor ist nicht gebaut.
- Alte Fehlmaske gefunden, nicht von dieser Änderung: Im Videobild vf_006 ist das Zifferblatt seit jeher maskiert.
- foto_stoermaske suchte nur `<nr>_*`; der Pod-Lauf brauchte Aliasnamen. 0 Fotos ergaben rc 0 (leer grün).
- Ein leerer Maskenordner lief als „Störmaske an“.

Fix:
- Zweites Merkmal BEWUCHS_HIMMEL 0,1: Der Ring um die Bewuchs-Komponente besteht zu mindestens 10 % aus Himmel. Ein Wandbild oder Wappen hat ringsum nur Wand. Gemessen an 117 Komponenten in 71 Fotos: ohne Himmel 0,000–0,024, mit Himmel ab 0,111.
- Ergebnis 153459: vorher 1,4 % maskiert, nachher 20,3 % (Baumkrone). Ebenso 153501 (4,9 → 9,8 %), 192 (4,3 → 24,1 %), ov_0038 (4,5 → 24,3 %). Wandbild commons 217 bleibt frei. Der echte Baum links daneben ist jetzt maskiert (0,3 → 10,6 %). Sichtprobe an 26 Fotos: kein Gebäudeteil neu maskiert.
- Fotosuche wie in teil_fotoform. rc 2 = keine Maske, 3 = unvollständig. Zeile „Masken vorhanden n von m“. Bilanz und Etikett „OHNE Maske“ in teil_fotoform und im Dreiervergleich.
- Foto-Tor: `foto_diff.stoermaske_occ` behandelt die Maske als Verdecker. foto_tor_bezug übernimmt sie über die Verdecker-Maske (occ). teil_fotoform reicht Schalter und Original-Objekt weiter.
- Wandbild: fassade_ortho nimmt Störer-Pixel wie die Drahtmaske heraus. Zuerst gilt die Rohmaske, sonst wird die entzerrte Maske zurückverzerrt.
- Masken (Pod): /media/oem/rcdaten/tmp/agent_stoermaske_1129/stm2/. Vorher/nachher-Bilder: /media/oem/rcdaten/tmp/agent_stoermaske_1129/vn_*.jpg, kontakt0/1.jpg.
- Tests g–l: rot am alten Stand (rot2_alt.log, rot3_alt.log), grün (gruen3.log).
- Pod-A/B mit den neuen Masken (stm2, Zonen f01/f03, Code des Zweigs): /media/oem/rcdaten/tmp/agent_stoermaske_1129/dv_mit2/ergebnis.txt. Bei f01 sind jetzt 3 Fotos ausgeschlossen statt 1: od_03 (frei 0,0), 153459 (0,42) und 153501 (0,29). 153501 hatte vorher V3-F1 1,000. Gewertet bleiben 24 Fotos, V3 0,847 gegen k1129a 0,643, der Sieger ändert sich nicht. Gewertet bleiben auch commons 192 (frei 0,66, F1 0,878 → 0,853) und ov_0038 (frei 0,58, 0,831 → 0,785). f03: 22 gewertet / 5 ausgeschlossen, f03_2: 21 / 5, f03_5: 23 / 1.
- Dabei gefunden: Die Bilanz im Dreiervergleich nahm min/max über die Modelle und meldete deshalb fälschlich „UNVOLLSTÄNDIG 43 von 44“, obwohl beide Modelle vollständig waren. Behoben, mit Test i.
