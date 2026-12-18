# Fusshoehe aus dem Gelaende: Klasse "Modellboden = eine Ebene" (P-W, 17.12.2026)

Anlass: Bericht von Zweig `p-w-fuss-profil-1217` (`fuss_silhouette_1217.md`, Runde 2): Der Modellboden am Treppenturm-Fuss liegt 0,25-0,3 m zu hoch. Die Wolke reicht am Fuss
in den Sektoren 0/7 bis -0,25..-0,3 und in den Sektoren 1-3 bis -1,1 m; im Foto ist der Turm auch unter z 0 zu sehen. Zweig `p-w-boden-1217`, Werkzeug `tools/gelaende_fuss.py`,
Test `tools/test_gelaende_fuss.py` (Schnelltest), Kettenstufe `bauplan_gelaende_fuss`. Belege und Bild liegen in `/media/oem/rcdaten/tmp/pw_boden_1217/`
(gf.jpg, gf.json, Skripte dgm_raster/wolke_ring/wolke_karte/wolke_hist, bauprobe.py).

## Ursache (Klasse)
- Als z 0 gilt `rahmen.gelaende` (282,16 m). Das ist EINE absolute Hoehe fuer das ganze Objekt. Alle Grundkoerper beginnen bei z 0: `dach_bauen` `M.extrude(cs, h)`,
  turm_vektor und Drehkoerper (`bauteile.schaft_aus_profil`, `z_unten=0.0`).
- Das Gelaende faellt ueber das Objekt. DGM1 gegen z 0: im Sueden +0,9 m, am Tor 0..+0,2 m, im Norden -0,25 m (Raster mit dgm_raster.py). Dazu liegt der Rahmen
  0,142 m unter DGM1 (`boden_dgm1`, Wolke - DGM1, 244 Zellen).
- Am Treppenturm (Nordrand) liegt der Boden darum bei -0,05..-0,33. Der Turm endet bei z 0, also ueber dem Boden, und der Fuss fehlt.
- Die -1,1 m der Wolke in den Sektoren 1-3 sind nach DGM1 und Fotos KEIN Gelaende. Dort liegen nur duenne Punkte (100-240), und zwischen -0,9 und -0,2 klafft
  eine Luecke ohne Punkte. DGM1 zeigt dort -0,07..-0,18, die Fotokante je Sektor -0,20..-0,31. Diese Wolkenpunkte sind Ausreisser unter dem Boden; sie werden gemeldet,
  aber nicht genutzt.

## Verfahren (`tools/gelaende_fuss.py`, generisch fuer jeden Grundriss aus Punkten + Normalen; eingebaut fuer Drehkoerper)
1. Lage (Hoehe ist eine erlaubte Rolle): DGM1 - rahmen.gelaende + Rahmenversatz je 45-Grad-Sektor, 0,3-1,5 m vor dem Grundriss. Als Fuss-Lage gilt der tiefste Sektor.
2. Gegenprobe Wolke: die Bodenspitze je Sektor. Weicht sie mehr als 0,25 m ab, wird sie als `wolke_uneinig` gemeldet und entscheidet nichts.
3. Fotobeleg: Die Kontaktlinie Koerper/Boden ist eine waagrechte Fotokante. Je Foto werden die sichtbaren Grundrisspunkte auf jeder Hoehe projiziert und der
   Helligkeitssprung +-3 px quer gemessen, je Punkt normiert. Das ergibt E(z); der Fuss im Foto liegt bei argmax. Als Konsens gilt der Median aus >= 3 Fotos und >= 3 Sektoren.
4. Bau-Tor: Gepaart wird E(z 0) gegen E(z_fuss) auf denselben Fotos. Bauen nur bei Gewinn >= 0,05 und Anteil besser > Anteil schlechter + 20 %, Fuss >= 7 cm unter z 0
   (Druckmass) und Fotokonsens nicht mehr als 0,1 m ueber der Lage. Guard: mehr als 1 m unter z 0 ist ROT `zu_tief`, dann wird nicht gebaut. Fallback ist z 0.
5. Die Stufe mit `--uebernehmen` schreibt `z_fuss` in `koerper_auto.json`. `bauteile.drehkoerper_aus_wolkenrest` baut den Schaft dann bis `z_fuss`; die Gestalt bleibt
   das Drehprofil. `RCPARK_GELAENDE_FUSS=0` schaltet auf nur melden.

## Messung am echten Lauf kurz_20261217_004231 (nur lesen, CPU, 30 s, 2,4 GB RAM)
- Lage je Sektor: 0 -0,30 · 1 -0,32 · 2 -0,33 · 3 -0,19 · 4 -0,06 · 5 -0,05 · 6 -0,11 · 7 -0,23. Daraus z_fuss -0,325.
- Wolke: Sektor 0 -0,27 und Sektor 7 -0,25 sind einig. Sektoren 1-3 liegen bei -1,03..-1,16 und sind uneinig (Ausreisser, s. o.).
- Fotos: 61 Fotos mit Kontaktlinie aus 7 Sektoren, Konsens -0,275 (MAD 0,10). Sektor-Mediane: 0 -0,25 · 1 -0,31 · 2 -0,23 · 3 -0,20 · 6 -0,38 · 7 -0,28.
  Sektor 4 (gegen das Tor, 4 Fotos) +0,23.
- GEPAART alt/neu auf denselben 61 Fotos: Kante 0,142 -> 0,257, neu besser 64 %, schlechter 15 %. Bau-Tor JA.
- Bauprobe Rundkoerper: z_min 0 -> -0,325, Volumen +2,83 m3 (= pi x 1,665^2 x 0,325), manifold.
- Im Bild gf.jpg (Foto | alt rot z 0 | neu gruen z -0,33, gelb = Fotokante) liegt die rote Linie sichtbar ueber dem Pflaster und die gelbe auf dem Uebergang Putz/Pflaster.

## Grenzen / offen
- Wandbauteile (LoD2-Extrusion, turm_vektor-Grundkoerper) beginnen weiter bei z 0. Am Ost-/Nordostrand liegt das Gelaende -0,15..-0,25. Das Verfahren ist generisch
  (Punkte + Normalen), der Einbau fuer Waende fehlt noch: naechster Schritt.
- Die Standflaeche ist nicht mehr eben: Der Turmfuss steht 3,7 mm H0 unter der Grundflaeche. Fuer den Druck braucht es eine Gelaendeplatte oder einen Schnitt; das ist nicht geprueft.
- Der Fuss ist am tiefsten Sektor ausgerichtet. Auf der hoeheren Seite steckt der Koerper bis 0,27 m "im Boden"; das ist richtig fuer ein Modell auf Gelaende, im Finder
  ohne Gelaende aber eine zusaetzliche Modellflaeche.
