# Galerie Nord: Knaggenrichtung aus Fotokanten, Doppelbau Strebe/Balkenkopf (16.12.2026, Planschritt F2)

Auftrag: Plan `plan_befunde_2026-12-16.md`, Schritt F2, Stellen 2 und 6 der Klickwahl (`modelle/schwabentor-1122/wahlen/abweichung_wahl.json`), Notiz zu Stelle 1,
Finder-Flecken #2, #6 und #17 aus `kurz_20261216_004625`. Zweig `galerie-strebe-1216` (Basis `int-integration-1216b`).
Arbeitsordner mit Overlay-Repo, Builds A/B/C, Bildern und Logs: `/media/oem/rcdaten/tmp/galerie_f2_1216/`.

## Befund am Foto (selbst angesehen)
- **Stelle 2** (Nutzer: „Verstärkung der Pfosten ist in echt von unten, im Modell von oben“) = **Knaggen**, nicht die Streben. Foto commons_orig2__051,
  Pixel 1207/1731: an jedem Pfosten steht eine Knagge als Λ (schmal oben am Pfosten, breit unten auf der Schwelle). `Wand.galerie` baute fest ein V
  (breit unter dem Holm, Spitze unten). Die Richtung war eine Baukasten-ANNAHME und wurde nie gemessen.
- Die Kopfstreben laufen am Foto richtig: vom Wandfuß an der Mauerkante schräg nach oben und außen unter den Kragbalken (Fotos 113514, 051). Das stimmt mit dem Modell überein.
- **Stelle 6** („Balken ungenau“): Unter jeder Konsole stehen im Modell zwei Streben und zwei Balkenköpfe. Der Konsolen-Zweig baut sie aus den triangulierten Kanten
  (Breite 0,13 bis 0,30 m), `Wand.galerie` noch einmal (Strebe aus galerie_punkte, Kopf aus `konsole_mass` mit 0,56 m Breite = dunkle Breite in einem
  Frontstreifen samt Strebenkopf). Das ist dieselbe Klasse wie [galerie_konsolen_1211](galerie_konsolen_1211.md).
- **Untersicht-Bretter** (Fleck #6, fehlt_kante): Die hellen Linien zwischen den Kragbalken (Fotos 113514 und 113441) sind etwa 5 px breit, bei 3,7 mm/px also
  **≈ 2 cm**. Im Maßstab 1:87 sind das 0,2 bis 0,3 mm, unter dem Druckmindestmaß von 0,8 mm. **Nicht als Geometrie bauen**, nur als Bemalung.
  Für den Finder ist das eine Lücke: Er meldet eine Kante, die sich nicht drucken lässt. Eine Klasse „unter Druckmaß“ fehlt dort.
- **Stelle 1** („linker Balken nur teilweise“, Pfosten links zwischen Holm und Rähm): in diesem Schritt nicht bearbeitet, offen.

## Bau (generisch)
- `galerie_punkte.knagge_richtung_wert`: Das Bruestungsfeld wird je Pfosten entzerrt (Schwelle oben bis Holm unten aus den Kanten, ±0,8 m). Gemessen wird die
  Richtung der Schrägkanten über das Vorzeichen von Sobel gx·gy: links „/“ und rechts „\\“ ergibt Λ (> 0), umgekehrt V (< 0). Der Wert ist spiegelfest in u.
  `knaggen_richtung` bildet die Mehrheit je Pfosten (mindestens 3 Fotos, mindestens 66 % einig) und gibt nur dann eine Richtung aus, wenn alle Pfosten
  übereinstimmen. Sonst liefert es None, und die Knaggen werden NICHT gebaut (Beleg und Fotoauftrag).
  Messung 1216 (31 gute Fotos): u −3,54 15 unten/2 oben, u 0,34 26/3, u 4,23 22/5 → **unten (Λ)**.
- `Wand.galerie(knagge_richtung='unten')`: Λ vom Schwellenoberrand bis unter den Holm. `None`/`'oben'` baut wie bisher (V3-Handstand unverändert).
  `vorbauten_aus_json` liest `galerie_punkte.json` → `knaggen.richtung`. Fehlt das Feld (alte JSON), bleibt das V mit dem Beleg „ANNAHME“.
  Schalter `OHNE_KNAGGEN_RICHTUNG=1` = alter Bau.
- `GALERIE_STREBE_EINE=kanten` baut jetzt auch keinen zweiten Streifen-Balkenkopf mehr (eine Quelle je Bauteil: triangulierte Kanten-Konsole).
  **Standard bleibt `''`**, also der Doppelbau. Begründung steht unter Messung C.
- Test `tools/test_knaggen_richtung.py` (Schnelltest, rot auf altem Code). Vier Schwellen KNAGGE_* stehen im Register.

## Messung gepaart (eingefrorener Stand, gleiche Kameras, kein Kettenlauf)
Overlay `repo/` = kurz_20261216_004625 mit tools aus dem Zweig. Build A ist bitgleich mit dem Kettenstand (sha1 5407131009). B = A + Knaggenrichtung
(`galerie_punkte.json` nur um das Feld `knaggen` ergänzt). C = B + `GALERIE_STREBE_EINE=kanten`.
Messgröße: Chamfer zwischen Modellkanten (Strahl-Render) und Foto-Canny im Fleck-Rahmen, in px, kleiner ist besser (`bild_AB/messung.json`, `bild_AC/messung.json`).
- Fleck #2 (Knaggen), A→B: 051 3,39→3,40 · 087 4,67→4,02 · vf_225 2,65→2,58 · geo_022 5,05→4,45 · geo_012 3,68→3,11 · geo_093 2,49→2,41
  → 5 von 6 Fotos besser, eines gleich. Fleck #17 A→B unverändert.
- Bestand-Tor Zone vorbau_f00 (F1 gegen Bestand 0,432): A 0,561 · **B 0,563** · C 0,550 → B grün und nicht schlechter als A.
- C (eine Strebe und ein Kopf je Konsole): Fleck #2 von vorn 5/6 besser, aber 113514 (Untersicht) 2,63→3,12. Fleck #6 4/6 besser, 113514 9,53→11,35.
  Fleck #17 113514 13,1→16,1. Fleck #28 5/6 leicht schlechter (+0,03 bis +0,1). Bestand-Tor 0,550 < A.
  Am Bild (`gross_514_AC.jpg`) ist die Einzelstrebe dünner als am Foto: Die Breite der Kanten-Konsole von 0,13 bis 0,30 m ist nicht die Strebenbreite.
  **C wird nicht Standard**, bis die Strebenbreite aus den Fotos gemessen ist.
- Bilder Foto | vorher | nachher: `bild_AB/fleck_002.jpg`, `bild_AC/fleck_00{2,6}.jpg`, `bild_AC/fleck_017.jpg`, `gross_051_ABC.jpg`, `gross_514_AC.jpg`.

## Offen
- Strebenbreite (Untersicht) aus den Fotos messen, danach C gepaart neu prüfen. Zusätzlich die Ursache des Lageversatzes der Galerie im Blick 113514 klären.
- Finder: eine Klasse „Kante unter Druckmaß“ für die Untersicht-Leisten einführen, statt die Stelle als fehlt_kante zu melden.
- Stelle 1 (linker Pfosten nur teilweise).
