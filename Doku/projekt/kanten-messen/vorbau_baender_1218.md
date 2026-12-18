# Nord-Vorbau: Schwelle und Holm aus Fotos, Flecken #7/#8 (18.12.2026, Planschritt P-W2)

Auftrag: Finder-Flecken am Bauteil `vorbau_f00_z106-120` aus der Liste `mg1217/aus_neu` (Finder a76d78c6053d, STL f456c650, fester Fotosatz):
#7 `versetzt` Nord z 11,3 (Schwere 2,19) und #8 `fehlt_kante` Nord z 10,5 (Schwere 2,00). Zweig `vorbau-baender-1218` (Basis `int-integration-1217x` 96aa5df04,
der Code des eingefrorenen Stands). Arbeitsordner: `/media/oem/rcdaten/tmp/vorbau_baender_1218/` (Overlay-Repo, Builds A/B, Messung `gepaart/`, Bilder).

## Befund am Foto (selbst angesehen, Rueckprojektion mit den K-Kameras)
- Der Kantenkasten z 10,65 / 11,97 liegt im Frontalfoto 113130 und in commons_orig2__051 genau auf Schwellenunterkante und Holmoberkante.
- **Schwellenoberkante am Foto ~11,1, Holmunterkante ~11,65.** `Wand.galerie` baute die Schwelle bis 10,87 (Baukasten 0,22 m), die Bodenplatte bis 11,00 und den
  Holm von 11,77 bis 12,05 (0,08 m ueber der Kastenoberkante). Das waren ANNAHMEN, nie gemessen. `ebenen_masse.bruestung` (schwelle_oben 10,80) traf die
  Schwellenoberkante nicht (Brett und Wandbild sind im Grauwert gleich hell).
- #8 ist ein **Mischfleck ohne baubaren Modellfehler**: In der Untersicht (113514, 113441) liegen die Marken auf den hellen Brettfugen (~2 cm, im Druck
  0,2 mm, unter dem Druckmindestmass, wie schon `galerie_f2_1216.md`). In den Videobildern Bbzk0 (vf_207-225) haengt eine Fahne am Pfosten (Fremdobjekt).
- #7 = Paar aus Modellumriss vorn bei z ~11,0 (Oberkante Bodenplatte/Schwelle, ohne Fotokante) und den Fotolinien von #8.

## Bau (generisch)
- `galerie_punkte.bruestung_baender`: je gutem Foto ein entzerrter Frontstreifen ueber die ganze Breite. Holmunterkante = staerkster Sprung dunkel -> hell,
  Schwellenunterkante = staerkster Sprung hell -> dunkel, Schwellenoberkante = staerkste durchgehende waagrechte Fuge (Median |dI/dz|) dazwischen.
  Nur bei Dunkel-Hell-Dunkel und Fugenspitze >= 2,5 x Feld. Median + MAD ueber die Fotos, gemessen nur bei >= 3 Fotos und MAD <= 0,08 m.
- Messung (39 gute Fotos, 15 mit Fuge): **Schwelle bis 11,06 (MAD 0,02), Holm ab 11,60 (MAD 0,04)**.
- `Wand.galerie(schwelle_oben, holm_unten)`: Schwelle z_boden..schwelle_oben, Holm holm_unten..z_holm, Knaggen dazwischen. Ohne Messung = alter Bau.
  Schalter `OHNE_GALERIE_BAENDER=1` = alter Bau. Test `tools/test_galerie_baender.py` (Schnelltest, rot auf altem Code). Schwellen BAND_* im Register.
- Quelle der Gestalt: Fotokanten in entzerrten Frontstreifen (SfM-Kameras), keine Wolke.

## Messung gepaart (Finder a76d78c6053d, Fotosatz int1217x, 168 Kameras)
- A = Overlay-Bau ohne neues Feld, **bitgleich f456c650**. B = A + `bruestung_baender` in galerie_punkte.json, STL 208d20d3.
- **Restwert je Foto: 35 Fotos besser, 13 schlechter, 120 gleich, Summe -0,0205 m** (Band 0,031 -> Urteil "gleich"; Vorzeichentest deutlich besser).
  Fotos der Vorbau-Flecken: 30 besser / 9 schlechter (113441 -3,6 mm, LMS3 vf_116_2 -2,2 mm). Schlechter: die frontalen Nahfotos 113015-113031 (+0,7 bis +1,5 mm).
- Flecken: **#8 weg**. #7 verschmilzt mit den Fotolinien von #8 zu einem `versetzt` z 10,8 (S 2,46): Marken auf der Fahne (vf_209) und auf den Brettfugen (113514),
  Gegenstueck = Modellumriss vorn z 11,07 (jetzt an der gemessenen Schwellenoberkante). Neu klein: fehlt_kante z 11,47 (S 0,51), versetzt vorn z 11,0 (S 0,49).
  Weg: versetzt z 11,7 (S 1,00), umriss_innen z 11,5 (S 0,30). Vorbau-Zone gesamt 8 Flecken S 8,94 -> 7 Flecken S 6,82 (Schwere nur Zusatz, kein Tor).
- Bilder: `modelle/schwabentor-1122/bestand/beweis_vorbau_baender_1218.jpg` (Foto | A | B; 113130, 051, 113514),
  `bestand/beweis_vorbau_flecken_vorher_nachher_1218.jpg` (#7, #8 vorher, verschmolzener Fleck nachher).
  Am Bild ist der Unterschied klein (Holm 0,17 m tiefer, Schwelle 0,2 m hoeher), nicht schlechter.

## Phantom-Anteil = Messgeraet-Klasse "Linie unter Druckmass"
- Zweig `finder-unter-druckmass-1218` (Basis `finder-kleinstufe-1218`): `abweichungsfinder.druck_linien` (weisser/schwarzer Top-Hat mit Kreis 0,07 m / m je Pixel,
  90-%-Quantil auf dem Modell) nimmt die Canny-Flanken schmaler Linien aus den Fotokanten (gezaehlt `druck_linien`). Schalter `RCPARK_FINDER_DRUCKLINIE=0`.
  Test `tools/test_abweichung_drucklinie.py`. Gesammelt halten (Messgeraet-Wechsel), nicht direkt nach main.
- **Messgeraet-Paar 18.12. 02:04 (gleiches STL B, Finder d5b07bc27cfb mit Schalter 0/1): WIRKUNGSLOS UND SCHLECHTER.** 21 Fotos, 1,69 Mio. Fotokanten-Pixel
  entfernt, aber die Vorbau-Flecken unveraendert (gleiche Lage/Schwere); Restwert je Foto +0,184 m, 22 Fotos schlechter / 0 besser, Restkarte +123 m2.
  Ursache vermutlich: 90-%-Quantil m/px ist fuer Nahfotos zu grob (Kreis < 3 px in den Untersicht-Fotos -> dort keine Maske), dafuer frisst der
  Top-Hat in fernen Fotos echte Kanten (Fugen/Gesimse). Zweig NICHT uebernehmen; naechster Ansatz: Massstab je Pixel (mpp lokal) statt Quantil.
- Fahne (Fremdobjekt, Video Bbzk0) bleibt offen: die Segmentierung fuehrt keine Klasse Fahne als Stoerer.

## Offen
- Balkenkoepfe vorn sichtbar zu breit (Doppelbau Strebe/Kopf, `GALERIE_STREBE_EINE`, siehe galerie_f2_1216.md).
- Die frontalen Nahfotos 113015-113031 wurden leicht schlechter: Ursache nicht geklaert (Holmunterkante je Foto 11,65-11,91, Median 11,60 aus Fotos von unten?).
