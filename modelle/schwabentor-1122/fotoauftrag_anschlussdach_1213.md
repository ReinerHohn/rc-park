# Fotoauftrag: Anschlussdach am Treppenturm, Ostseite (13.12.2026)

Skizze (Draufsicht, Norden oben): `fotoauftrag_anschlussdach_1213.jpg`

## Warum
Die Kettenstufe `bauplan_anschlussdach` (`tools/anschlussdach_mass.py`) misst das kleine Dach zwischen dem Kegeldach des Treppenturms und der Turmwand aus Fotokanten.
Jeder Punkt muss von mindestens 3 Fotos aus mindestens 20 Grad verschiedenen Richtungen getragen sein.

- First an der Wand: gemessen z 14,14 m. Die Fotomarken (Codex, codex-s0a-1213) liegen bei 14,15 m, Abweichung 4,3 px. Geschafft.
- Westseite: Die Kehllinie ist als Polylinie gültig, gestützt von 8 Fotos aus 34–47 Grad.
  Die Traufecke liegt aber 0,8 m von den Fotomarken entfernt; das Endpunkt-Tor ist rot.
- Ostseite: Jeder Stützpunkt wird nur von 1–5 Fotos gesehen. Nur 2 Fotos stützen ihn: `dl_openverse__ov_0041` und `eigen__IMG_20261106_113530`.
  Die Spreizung liegt bei höchstens 19 Grad. Deshalb wird nichts gebaut.
- Die 1351 kalibrierten Fotos wurden alle geprüft (Trichter im Log von echt13).
  Von unten verdeckt der Kegel die Ost-Kehllinie. Die Fotos aus Südost/Ost stehen entweder zu tief oder zu dicht in derselben Richtung.

## Was fehlt (grün in der Skizze)
- O1, O2, O3: drei Standorte östlich vor der Ostseite des Treppenturms, je mindestens 20 Grad auseinander, 12–25 m von der Ost-Traufecke (roter Stern).
- Möglichst HOCH, Blick schräg von oben auf das Kupferdach. Geeignet sind Fenster oder Balkone gegenüber, eine Hebebühne oder eine Drohne, falls erlaubt.
- Im Bild muss zu sehen sein:
  - die ganze Ost-Kehllinie, also die Linie, an der das Kupferdach auf die Turmwand trifft, vom First an der Wand bis zur Traufecke;
  - die Traufkante vom Kegel bis zur Wand.
- Kein Baum und kein Mast davor. Mehrere Bilder je Standort, leicht versetzt (für SfM).
- Optional für die Westseite: ein Standort Nordwest erhöht, damit die West-Traufecke enger bestimmt ist.

## Kontrolle nach dem Eingang
Skill `3d-foto-eingang`, dann erneut messen:

    tools/anschlussdach_mass.py ... --bild

Abnahme: Endpunkt-Tor gegen `anschluss_fotomarken.json`, alle drei Punkte grün.
