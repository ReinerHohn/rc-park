# Nord-Vorbau Oberteil: Raehm aus triangulierten Frontkanten (11.12.2026, Abweichungsliste V3 Rang 3)

Auftrag: Planschritt P-J, Rang 3 der Liste [abweichungsliste_v3_1211](abweichungsliste_v3_1211.md) ("Rahmenbalken zu massig, Vordach-Form").
Stand: eingefrorener Kurzlauf `kurz_20261210_230349` (STL sha1 0b7bad34), Code Zweig `worktree-agent-ac9ffd5a0ebcb6b99`.
Arbeitsordner (Bilder, Builds, Finder): `/media/oem/rcdaten/tmp/vorbau_raehm_1211/`.

## Befund (Ursache)
- `bauteile.vorbauten_aus_json` baute den Raehm von `galerie.z_dach` (Ebenen-Sweep, 15,94) bis zur Sweep-Traufe 16,34. Darueber lag 0,20 m Luecke bis zur
  Traufplatte des Vordachs (16,54-16,69). Im Bild entstand so ein ~0,75 m hohes dunkles Band unter dem Vordach.
- Die Kante 15,94 ist in den triangulierten Fotokanten eine WAND-Kante (w +0,20..+0,26 = Oberkante des Wandgemaeldes bzw. Schattenkante an der Wand),
  keine Frontkante. Der Sweep hat sie als Raehm-Unterkante gelesen.
- Die Fotos triangulieren an der Front (w +1,23 bei Ausladung 1,30) eine waagrechte Kante bei z 16,49 (41 Kameras, sz 0,005, sw 0,004, waagrechte Blicke
  sehen sie). Die Vordach-Traufkante liegt bei 16,63 / w +1,55 (43 Kameras).

## Bau (generisch)
- `tools/vorbau_raehm_kanten.py` (Kettenstufe `bauplan_vorbau_raehm` nach `bauplan_vordach_profil`): dieselbe Messung wie `tools/traufband_kanten.py`
  (`wand_kanten`, jetzt als Funktion herausgezogen, Ergebnis bitgleich) auf der Frontlinie jedes Vorbaus mit Kantenkasten und Vordach.
  Wahl `raehm_waehlen`: belegte Kante an der Front (|w - Ausladung| <= 0,25 + 2 sw), naeher an der Front als an der Traufkante, >= 3 Kameras,
  mehrdeutige Tiefe nur mit waagrechtem Blick; meiste Kameras.
- `bauteile.raehm_hoehe`: Raehm von der gemessenen Unterkante bis zur Vordach-Unterseite (keine Luecke), mindestens 0,07 m (Druck); Pfosten bis an den Raehm.
  Guard (Unterkante nicht ueber Holm + 0,5 oder ueber der Traufe) und `OHNE_RAEHM_KANTEN=1` = alter Weg.
- Test `tools/test_vorbau_raehm_kanten.py` (Schnelltest), rote Proben: ohne Traufen-Tiefe wuerde die Traufkante 16,63 gewaehlt; alter Weg baut den Raehm ab 16,00.

## Messung gepaart (gleicher Stand, gleicher Code ausser der Aenderung, gleicher Fotosatz)
A = eingefrorener Stand (STL sha1 0b7bad34, bitgleich zur Kurzkette, Finder-Liste bitgleich: 123 Befunde, S 54,463), B = mit Raehm aus Fotokanten (sha1 d5992d24).
Finder `abweichungsfinder` auf beiden STL mit demselben Fotosatz (160 Fotos, `finder.sh`, Log `finder.log` Z. 116/249):
- Gesamt: A 123 Befunde S 54,463 -> B 125 Befunde S 55,066 (+0,60) = SCHLECHTER.
- Nord-Vorbau (x > 2,8, y 9-21, z 12,5-18): A S 5,79 -> B S 6,58 (+0,79). Der Wandfleck A#1 (fehlt_kante z 12,0-16,2, S 2,95) wird in B zum
  Sammelfleck B#1 versetzt (z 12,8-16,6, S 3,09) + B#20 (0,92). Kleiner geworden: A#45 umriss_innen 0,35 -> weg, A#54 0,29 -> 0,13, A#64 0,21 -> 0,03.
  Traufe/Wand-Ecke z 17,4 (A#19 0,92 -> B#14 1,13) ist nicht vom Raehm beruehrt (gleicher Kasten, nur Gewichtung).
- Ausserhalb: A 48,67 -> B 48,49 (im Rauschen).
- Rest je Foto gepaart (A gegen B, 160 Fotos): 144 gleich, 14 schlechter, 2 besser; chamfer_fehlt im Mittel +0,9 mm = Fotokanten, die dem Modell jetzt fehlen.
Bild (Rueckprojektion, rot = neu, gelb = alt): `bild/dreier_*_oberteil.jpg`, `bild/crop_113017.jpg`, `bild/crop_vf102.jpg`, `bild/crop_vf107.jpg`.
Frontal (113017, 113025) liegt die neue Raehmlinie auf dem dunklen Balken unter der Traufe; die alte Unterkante lag am Fuss des Schattenbands = Oberkante Wandbild.

## Ergebnis: SACKGASSE in dieser Form (nicht mergen), benannte Ursache
- Die Fotos haben unter dem Vordach eine zweite waagrechte Kante bei z 15,95 (30 Kameras, sz 0,03, Tiefe MEHRDEUTIG, w +0,20 = zwischen Wand und Front).
  Der alte, falsch gelegene Raehm (Unterkante 15,94) hat diese Kante zufaellig abgebildet; der neue Raehm deckt sie nicht mehr -> Finder meldet sie als fehlend/versetzt.
- Ob 15,95 eine Bauteilkante ist (Decke/Unterzug/Wandrahm der Galerie) oder eine Schatten-/Malkante auf der Wand (Schatten des Vordachs, Oberkante Wandgemaelde),
  entscheidet die Tiefe - und die ist mehrdeutig. Weitere belegte Kanten an der Wand (16,36 / 16,13, w -0,09/-0,13) sprechen fuer etwas Gebautes zwischen
  Wand und Raehm, sind aber nicht waagrecht gesehen.
- Naechster Schritt (offen): Galerie-Decke als eigenes Bauteil aus den Kanten zwischen Wand und Front (Tiefe ueber Kameras mit Sicht unter das Vordach klaeren,
  `traufband_kanten` mit Kamerawahl schraeg von unten), dann Raehm + Decke zusammen gepaart messen. Fehlt die Sicht: Fotoauftrag "Nord-Vorbau von unten,
  schraeg unter das Vordach" (2-3 Standpunkte). Der Code bleibt im Zweig (Messung ist korrekt: 16,49 ist die Raehm-Unterkante an der Front).

## Grenzen / ANNAHMEN
- ANNAHME: Traufplatte 0,15 m (`VORDACH_DACHHAUT`, Bestand 21.11., jetzt benannt). Die Fotos triangulieren die Traufkante bei 16,63, die Platte beginnt bei 16,54:
  9 cm Unterschied, nicht korrigiert (anderes Bauteil, eigene Runde).
- Die Gratlinie/Form des Vordachs (zweiter Teil von Rang 3) ist NICHT bearbeitet.
- Was zwischen Wand und Raehm unter dem Vordach liegt (Decke/Balken an der Wand, Kante 15,95 an der Wand), ist nicht gebaut; die Fotos zeigen dort Schatten.

## Runde 2 (11.12., Auftrag: Kante z 15,95 klaeren) - Ergebnis: NICHT TRENNBAR -> Fotoauftrag, nichts gebaut
- Nahkamera-Probe `tools/kanten_tiefenprobe_nah.py` (aus main) auf Stand A. Kasten x 4,7-5,4 / y 11-20 / z 15,80-16,10 = alte Raehm-Unterkante 15,94 als Hypothese.
  Normale (0,9996; 0,0297; 0), Tiefenfenster +-1,9 m (reicht bis an die Wand, +1,36 m), 30 Nahkameras (von 452 SfM gut), GPU.
  Logs: `/media/oem/rcdaten/tmp/vorbau_raehm_1211/probe1/log.txt` und `probe2/log.txt`.
  - Querfenster +-0,7 (probe1): an der Front gibt es bei 15,94 KEINE Fotokante; die naechste Spitze liegt 0,28-0,36 m hoeher (7/16 Abschnitte, LOO <= 0,04).
  - Querfenster +-0,15 (probe2, Kante muss bei ~15,95 bleiben): 5/16 Abschnitte gemessen, Tiefe -1,54 / -1,28 / -0,26 / 0,00 / +1,04 m (27-29 Kameras, Parallaxe 18-79 Grad).
    Keine gemeinsame Tiefe. Eine gebaute Kante (Decke/Unterzug/Wandrahm) oder eine Malkante an der Wand (+1,36) wuerde bei dieser Parallaxe an EINEM Ort triangulieren.
  - Bilder `probe2/A_commons_orig2__050.jpg`, `__106.jpg`: rot (alte Unterkante) liegt im dunklen Bereich unter dem Vordach, darueber der helle Raehm, darunter die helle Wand.
- Deutung (ANNAHME, nicht belegt): die Hell/Dunkel-Grenze an der Wand unter dem Vordach ist Schatten (Lage haengt vom Licht des Fotos ab -> keine feste Tiefe).
  Nach OBERSTER REGEL ("Fotos uneinig -> Teil nicht bauen") wird keine Decke gebaut.
- Damit bleibt der Raehm aus Runde 1 im Finder schlechter (55,066 > 54,463) - NICHT einbauen.
- Fotoauftrag `modelle/schwabentor-1122/fotoauftrag_vorbau_unten_1211.json`, Ziele `fotoauftrag_ziele_vorbau_unten_1211.json`,
  Karte `/media/oem/rcdaten/tmp/vorbau_raehm_1211/fotoauftrag_vorbau_unten.png`.
  - Prioritaet A NUR wegen des Messbefunds. Bestand: 283 zugelassene Kameras mit freier Sicht, Faecher 148 Grad - an der Sicht fehlt es nicht.
  - 3 Standpunkte Nordseite (GPS 47.993058/7.854028, 47.993064/7.854055, 47.993069/7.854082), Blick 164 Grad (Sueden), 10 m, Handy 53 Grad nach oben, je 5 Fotos, ~4 min.
  - BEI BEDECKTEM HIMMEL fotografieren (kein Schlagschatten): nur so trennt das Foto Schatten von Bauteil. Strassenbahn: nur vom Gehweg.
