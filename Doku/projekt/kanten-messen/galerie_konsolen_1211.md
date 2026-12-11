# Nord-Galerie-Konsolen: eine Strebe je Konsole (11.12.2026, Abweichungsliste V3 Rang 4)

Auftrag: Planschritt P-J, Rang 4 der Liste [abweichungsliste_v3_1211](abweichungsliste_v3_1211.md) ("Kette 1,2-1,3 m hinter V3 bei z 9,9-10,5; Konsolen der Kette
lange Schraegstreben, am Foto kurze Kragkloetze"). Stand: eingefrorener Kurzlauf `kurz_20261210_230349` (STL sha1 0b7bad34, Neubau im Overlay bitgleich).
Arbeitsordner (Builds, Finder, Bilder, Skripte): `/media/oem/rcdaten/tmp/galerie_konsolen_1211/`. Zweig `worktree-agent-a46df0ffd8eeb9173`.

## Befund am Foto (Rueckprojektion mit Kantenueberlagerung, selbst angesehen)
- Fotos 113130 (frontal), IMG_20261123_153341 (schraeg von unten), 113514 (direkt von unten): die Galerie steht auf 6 waagrechten **Kragbalken**
  (Wand -> Front, Kopf unter der Schwelle sichtbar) und je Balken **einer** geraden **Kopfstrebe** vom Wandfuss an der Mauerkante bis unter den Balken
  nahe der Front. Dazwischen ist offen (weisse Wand 1,3 m dahinter).
- Die Bauart der Kette stimmt damit (Kragbalken + Strebe). Die Aussage der V3-Liste ("am Foto kurze Kragkloetze") trifft nur die Balkenkoepfe;
  V3 ist bei z 9,9-10,5 vorn geschlossen, das ist am Foto falsch (zwischen den Streben sieht man die Wand). **V3 falsch, Kette richtig in der Bauart.**
- Fehler der Kette: unter jeder Konsole stehen **zwei** Streben. `bauteile.vorbauten_aus_json` baut eine im Konsolen-Zweig (Ort = `ebenen_masse`
  konsolen.lage, Fuss `streben.z_fuss` 8,97 aus den triangulierten Kanten) und eine zweite im Baustein `Wand.galerie` (Ort = `galerie_punkte`, Fuss 9,34
  aus dem Sweep, weil die Fotos dort uneinig sind). Orte 0,08-0,14 m, Fuesse 0,37 m auseinander -> doppelte Umrisse, Strebe sichtbar zu dick.
  Bild: `bild_A/z_side_rot.jpg` (rot = Kette alt, doppelte Kanten je Strebe).

## Bau (generisch, Schalter, Standard AUS)
- `GALERIE_STREBE_EINE=kanten`: Strebe aus dem Konsolen-Zweig bleibt, `Wand.galerie(nur_koepfe=True)` baut nur die Balkenkoepfe.
- `GALERIE_STREBE_EINE=fotos`: Konsolen-Zweig ohne Strebe; Wand.galerie-Strebe (Ort aus Fotomehrheit, Breite = Holzquerschnitt 0,26) mit dem Fuss aus den
  triangulierten Kanten, wenn `galerie_punkte` keinen einigen Fuss hat.
- Test `tools/test_galerie_eine_strebe.py` (Schnelltest; rot auf altem Code: `nur_koepfe` fehlt). Keine neue Schwelle.

## Messung gepaart (gleicher Stand, gleicher Code, gleicher Fotosatz 160 Fotos, Finder `finder.sh`, Log `lauf1.log` Z. 256/389 + Ende)
Zone Galerie = Nord, x > 2,8, y 9-22, z 8,5-12 (`vergleich_finder.py`).
- A (alt, 0b7bad34): 123 Befunde, S 54,463; Zone 6 Flecken S 5,759 (1,105 m2).
- K (kanten, a0b96711): 122 Befunde, S 54,484 (+0,021); Zone 5 Flecken S 5,777 (+0,018).
- F (fotos, 3e5228e5): 122 Befunde, S 54,500 (+0,037); Zone 5 Flecken S 5,599 (-0,160, 0,907 m2).
- Rest je Foto gepaart A->K und A->F: 159 von 160 gleich, 1 schlechter, Mittel +0,1 / +0,0 mm.
- Alle Aenderungen liegen an der Nordwand unter der Galerie (Wandflecken feinrelief y 10-14, z 3-10 werden anders gebuendelt); Rauschband Summe
  (`tools/abweichung_rauschen.json`) 0,83 - alle Deltas liegen tief darin.
- Die grossen Zonenflecken bleiben in allen Varianten: #2 versetzt z 11,0-11,8 (Bruestung/Knaggen, nicht Konsolen, S 2,3), #5 fehlt_kante z 10,0-10,8
  (S 1,7-1,9) = am Foto die hellen **Latten der Bodenunterseite** zwischen den Kragbalken (113514) und eine **Fahne** (Fremdobjekt, vf_209), #24 Wand z 11,4.
- Bilder: `bild_F/z_side_F.jpg`, `bild_F/z_unten_F.jpg`, `bild_K/z_side_K.jpg` (gelb alt, rot neu): je Konsole eine Strebe, liegt auf der Fotostrebe.

## Ergebnis: NICHT eingebaut (Standard aus), benannte Ursache
- Regel des Auftrags: nur einbauen, wenn Zone UND Gesamt besser/gleich. K: beides um +0,02 hoeher; F: Zone besser, Gesamt +0,037 hoeher.
  Streng gelesen (wie Vorbau-Raehm 11.12.) also kein Einbau. Im Rauschband (0,83) sind beide gleich, am Bild sind beide sichtbar besser (keine Doppelkanten).
- Ursache, warum der Finder nichts misst: die Doppelstrebe ist eine Kante 0,1 m neben der echten - unter `TOL_M` 0,2 und unter `BUENDEL_M` 0,8 des Finders.
  Fehlersucher-Luecke (Klasse "Doppelkontur unter Toleranz"), nicht in diesem Auftrag behoben (Finder gehoert dem anderen Agenten).
- Entscheidung fuer die Hauptsitzung: Variante F (Zone -0,16, Bild sauber) per Nutzerbild freigeben oder bei der naechsten Kurzkette mit
  `GALERIE_STREBE_EINE=fotos` als Sammelprobe laufen lassen.

## Schnelltest (Zweig, 11.12., Log `schnelltest.log`): 9 Fehler, keiner von dieser Aenderung
- Neu gruen: `test_galerie_eine_strebe`. Klassen-Tests (frische, kurzkette_ableiten, nullpaar, schwellen_beleg, methodenmaengel) gruen.
- Vier Fehler (kette_kanten_guete, kurzkette_finder_rot, restkarte_vergleich, finder_bezug) kamen von der Job-Buchung des Schnelltests selbst
  (JOB_RAM_MB 4000 < Finder-Bedarf 7500); ausserhalb des Jobs alle vier gruen.
- Fremd: Selbst-Waechter, Befund-Status (84 ohne Entscheidung), Doku-Budget `kanten-messen.md` 119 > 110 Zeilen (Stand main),
  test_abweichung_zuordnung (Daten kurz_20261209_154955 fehlen), kurzkette_ableiten Rechenzeit 11,7 s > 10 s.

## Grenzen / ANNAHMEN
- ANNAHME: Latten der Bodenunterseite ~4-5 cm breit (Pixelschaetzung 113514) -> im Druck 1:87 unter 0,8 mm, darum nicht gebaut; der Finder meldet sie weiter.
- Strebenfuss 8,97 (Kanten) gegen 9,34 (Sweep): am Frontalfoto 113130 grob ~8,9 (Perspektive grob gerechnet, nicht trianguliert) - spricht fuer den Kantenwert.
- Bestand-Tor (`bestandtor.sh`, Zone vorbau_f00, 8 Fotos, TEILBAU-Marke = Bestand nie fortgeschrieben, Log `bestandtor3.log`): Bestand 0,432 ->
  A 0,564 / K 0,562 / F 0,556 - alle "besser", die Varianten 0,002-0,008 unter A (Schwelle 0,054 = Rauschen). rc 5 in ALLEN drei Laeufen wegen
  `fenster f03 (West, u +0,95, z 34,31) fehlt gegenueber Bestand` - liegt schon im eingefrorenen Stand A, nicht von dieser Aenderung.
