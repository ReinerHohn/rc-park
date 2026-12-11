# Nord-Galerie / Vorbau f00 (Planschritt P-C, 11.12.2026): stehende Bruestungsknaggen, Rest am Foto geprueft

Auftrag: P-C aus `plan_befunde_2026-12-10.md` (Flecken #2/#3/#6 = 4,28 im Plan; Befunde BL9, BL13, KET102, WER151, TOR71), Bauweg "V3-Methode" (Hybrid:
Agent sieht die Fotos, waehlt Punkte, trianguliert mit `tools/foto_mass.py --tri`, baut generisch in `tools/bauteile.py`).
Stand: eingefrorener Kurzlauf `kurz_20261211_065609` (STL sha1 327468df, Neubau im Overlay bitgleich). Zweig `worktree-agent-a15d2cc42f9d554bb`.
Arbeitsordner (Overlay-Repo, Builds, Bilder, Skripte): `/media/oem/rcdaten/tmp/galerie_pc_1211/` (`skripte/vier.py` = Foto | V3 | alt | neu mit roten
Modellkanten, `skripte/ausschnitt.py` = Originalfoto mit Pixelgitter zum Punktwaehlen, `skripte/virtuell.py` = schattierte Ansicht aus freier Kamera).

## Fleckennummern
Die Nummern im Plan (#2/#3/#6) stammen aus einem aelteren Finder (9abff42e2d5d). Im Finder des Laufs 065609 (16a4ff10b583) liegen in der Galerie-Zone
(x > 2,8, y 8-21, z 8-26): #1 fehlt_kante 2,95 (Wand hinter der Galerie z 12-16, Farbkante 73 % eben = Wandbild), #2 versetzt 2,33 (Bruestungsband
z 10,97-11,77), #5 fehlt_kante 1,73 (Bodenunterseite, Latten/Fahne, siehe galerie_konsolen_1211), #19 0,92 (Dachflaeche z 17-17,9), #34 0,55 (Wand am
Dachanschluss z 19-19,8), #4 2,04 = Ortsteine links ueber dem Dach (Paket P-E, nicht Galerie).

## Befund am Foto (selbst angesehen, Kantenueberlagerung)
- Bruestungsknaggen: am Foto 113130 (frontal), 153341 (Seite rechts unten), vf_107 (Seite links) STEHEN sie auf der Schwelle ("A": breiter Fuss, Kopf am
  Pfosten unter dem Holm; Mittelpfosten beidseitig, Endpfosten nur innen). Die Kette baute im Baustein `Wand.galerie` haengende Dreiecke ("Y", Baukasten
  0,38 x 0,42 m am Holm). Die Kantenmessung (`ebenen_masse.bruestung.knaggen`) kannte die Richtung: Kopfband Fuss u 0,79 z 10,80 -> Kopf u 0,34 am Pfosten.
  Bild alt/neu: `bild_N/vier_eigen__IMG_20261106_113130_brue.jpg`, schattiert `bild_N/vier_eigen__IMG_20261106_113130_brue_sch.jpg`.
- Holm: trianguliert Oberkante vorn rechts (113130 + 153341) P (4,515 / 19,735 / 11,92), Rest 0,057 m; Modell 11,97 -> passt.
  Holm-Unterkante am Mittelpfosten (113130 + vf_107 + 153341) z 11,785, Rest <= 0,057 m (+-0,15); Baustein 11,77 -> passt. Kantenband `holm_unten` 11,54 ist
  NICHT die Holm-Unterkante (liegt im Knaggenfeld).
- Galeriedach-Oberkante (Anschluss Wand): Ecke links aus 4 Fotos (113130, 113029, vf_225, vf_107) P (3,345 / 12,70 / 20,18), Rest <= 0,13 m; Ecke rechts
  z 19,95 (Rest bis 0,37, schwach). Modell `vordach_profil` z_a 20,25 -> innerhalb der Messunsicherheit, kein Umbau. Dachform (geschweift, Breite oben/unten,
  Traufe) liegt in 113029/vf_225/113130 auf dem Foto.
- BL9 (waagrechte Platte links neben der Galerie): im Stand 065609 nicht mehr vorhanden (vf_104 schattiert `bild_A/vier_..._vf_104_links.jpg`).
- BL13 (Zacken am Anschluss Galeriedach/Wand): im Stand 065609 sauber (`bild_A/virt_dach_oben.jpg`).
- Raehm-Seitenstuecke ("Stummel links"): von unten sichtbar als Klotz hinter dem Endpfosten; in vf_107 steht am Foto an derselben Stelle der seitliche
  Traufkasten - nicht eindeutig falsch, nicht geaendert.
- WER151 (Quaderraster liest Vordach-Ziegel als Steine): betrifft den Rueckwand-Weg von G6 (w02_voll_vorbau, netz_tor lehnt dort ab); `quader_raster`
  hat die Maske 'vorn' (Netz vor der Wand) - im Stand 065609 keine Steinkanten auf Dach/Wandbild (`bild_A/vier_..._113130_dach.jpg`).

## Bau (generisch, Standard EIN, rote Probe OHNE_KNAGGE_STEHEND=1)
- `bauteile.knagge_fuss_aus_kanten(knaggen, pfosten_u)`: Richtung nur, wenn ein Kopfband stehend gemessen ist (z_fuss < z_kopf); Fussbreite je Knagge =
  Abstand pfostenfernes Ende <-> naechste Pfostenachse, Ergebnis Median (Realdaten 1,02 / 0,45 / 0,45 -> 0,45 m), nur Werte unter dem halben Pfostenabstand.
- `Wand.galerie(knagge_fuss=...)`: Dreieck mit senkrechter Seite an der Pfostenflanke von der Schwelle bis unter den Holm (je 2 cm eingebunden),
  Knaggenstaerke wie bisher max(0,06, Druckmass 0,07). Ohne Messung unveraendert (schwab_v3, Baukasten).
- Test `tools/test_galerie_knagge_stehend.py` (Schnelltest; rot auf altem Code). Keine neue Schwelle (Median, halber Pfostenabstand = hergeleitet).
- Druckbar: `schweben_pruefen.py` alt und neu "nichts schwebt" (7 Komponenten, gleich).
