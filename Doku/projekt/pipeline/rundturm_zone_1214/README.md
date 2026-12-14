# Rundturm (Treppenturm) Messzone + Kegel/Wand-Anschluss (14.12.2026, Zweig rundturm-1214, Plan G3)

Befunde: WER153, TOR72 (endmodell_tor `rund_x2y23z1`), Finder-Flecken #4/#13 (Lauf stein1212), BL8/BL12, KET185. Quelle der Gestalt: Fotokanten; Wolke/LoD2 nur Veto.

## Gilt
- WER153 behoben (Klasse "Zonenselektion nach Lage ohne Zugehoerigkeit"): `neben_details.drehflaeche_ok`, Flag `geo['drehflaeche']` (gesetzt in `endmodell_tor.zonen_ableiten` nur fuer
  Rundkoerper aus koerper_auto). Mantel-Dreieck zaehlt nur mit radialer Facettennormale (<= 25 Grad), Mitte hoechstens r + 0,04 m; Deckel/Ring (|nz| >= 0,9) und Einschnitte
  (Schlitz-Laibung, ganz innerhalb r - 0,08 m) bleiben. Test `tools/test_rund_zone_nachbarwand.py` (ohne Flag 18 Relief-Dreiecke in der Zone, mit Flag 0; Schnelltest).
- Echter STL (alter G5-Stand): Dreiecke ausserhalb des Schafts (r > 1,70) in der Zone 118 -> 0; aktueller Kurzketten-STL 46 -> 0 (Schlitz-Laibung 502-536 bleibt).
- TOR72-Praezision selbst ist damit NICHT neu gemessen, wenn kein Messlauf nach dem Fix liegt (siehe Offen).

## Versucht / Befunde
- Kranzradius 1,945 stammt NICHT aus Fotokanten: `umriss.kranz` hat `kanten.spitzen = []`, Foto-Sweep verwarf alle Kandidaten (Gruppen uneinig); Quelle "Silhouette nur im gemessenen
  Kranzband (1 Hoehen)" (Rangfolge-Rest, `rund_aus_umriss.kranz_radius`). Gegenprobe: Radien 1,665/1,80/1,945/2,05 als Kreise in zwei SfM-Fotos (153436, 153445, Bilder
  `/media/oem/rcdaten/tmp/rundturm_1214/wulst_a.jpg`, `wulst_b.jpg`): 1,945 und 2,05 liegen auf der linken Wulst-Silhouette; kein Beleg fuer "doppelt so weit". Radius NICHT geaendert.
- Anschlussdach (`anschlussdach_mass`, `bauteile.anschlussdach_spaet`): Traufecken L/R liegen bei |t| 1,65/1,84 an der Wand, der Wulst (r 1,945) trifft die Wand aber nur bei |t| <= 1,26
  (Wand 1,48 m vor der Achse): das Dach steht seitlich 0,4-0,6 m ueber den Wulst hinaus. Ecken aus Klickwahl, Zufallsprobe nicht ok (z 0,96 / 3,91 < 5,03), Restfehler 18-19 px; First 14,02 =
  Klickwahl (Hand-Probe und Codex-Marke 14,15 stuetzen die Hoehe). Dieser Bau gehoert zu den Zweigen anschlussdach-ecken-1213 / anschluss-ohne-projektion-1214 (Plan G1) - nicht doppelt aendern.
- Aenderungs-Tor (`tools/aenderung_foto_tor.py`, alt = Stand 12.12. ohne Anschlussdach, neu = Kurzkette 183105, 40 Kameras, `/media/oem/rcdaten/tmp/rundturm_1214/aft/`):
  2 Regionen, beide BESSER: First/Kegel-Wand z 13,8 (0 Fotos schlechter / 5 besser) und Kehle z 12,9 (2 schlechter / 3 besser); in `bilder/r02.jpg` folgt die gebaute Kehle der
  schraegen Fotokante an der Wand bis zur Wandecke. Die Fotos stuetzen den Anschlussdach-Bau also (Nutzer-Sichtbefund "senkrechte Platte" im Viewer ist im Foto nicht belegt) -> NICHT geaendert.
- Werkzeugfehler gefunden + behoben: `aenderung_foto_tor.py` stuerzte nach der Rechnung beim JSON-Schreiben ab (`je_foto` enthielt `voxel_fein` mit Tupel-Schluesseln, seit ASH 10.12.),
  Ausgabe unvollstaendig; jetzt ohne `voxel_fein` im Bericht (Regionen/Bilder waren schon richtig).
- Finder: an der Stelle melden Fleck 12 (fehlt_kante z 11,4, rund0_dach, S 1,15) und 70 (z 13,0); der Ueberstand des Dachs seitlich ueber den Wulst ergibt keinen zuviel_kante-Fleck.

## Offen
- Foto-Gegenprobe des Nutzerbefunds mit Viewer-Kamera (dach_mit_ohne_foto.jpg): Viewer-Blick von unten zeigt die Huelle des Dachs an der Achsebene; im Foto nicht pruefbar.
- Messlauf endmodell_tor mit dem Fix (GPU) und Bestand-Tor TOR72; Anschlussdach-Form (Traufecken-Lage) gegen Wulst-Schnitt mit der Wand (Foto-Dreiecke), Entscheidung beim Zweig G1.
