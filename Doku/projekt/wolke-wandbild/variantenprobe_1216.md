# Variantenprobe 16.12.2026: OpenMVS-Netzrelief in Kettenluecken (Westwand w00, z 0-12 m)  ← [relief](relief.md)

Planschritt P-S. Das ist NUR eine Probe als Bildvergleich. Es gibt keinen Kettencode, nichts liegt in modelle/schwabentor-1122, nichts ist in main.
Die Regel „Gestalt nur aus Fotokanten“ gilt unveraendert. Das Netz `rc-park_daten/schwab_v3/openmvs/mesh_modell_ausschnitt.npz` (OpenMVS, AGPL-3.0) ist nur Ergebnis und kommt nie ins Produkt.

- Skripte: `tools/versuche/variantenprobe_1216/vp1..vp4*.py` (nur CPU, je unter 2 min), Kennzahlen `kennzahlen.json`.
- Rohdaten, STL (2 cm Raster, H0-mm im Wandrahmen) und volle Bilder: `/media/oem/rcdaten/tmp/variantenprobe_1216/`.
- Bilder hier: `variantenprobe_1216/vergleich_w00.jpg` (oben frontal mit Streiflicht, unten Kamera 50 Grad streifend), `stichproben_fugen.jpg`, `luecken_auf_foto.jpg`.

## Verfahren
- Hoehenfelder h(u,z) mit 1 cm Zellen entlang der w00-Normalen (Rahmen `w00_misch.npz`). Je Zelle zaehlt die vorderste Flaeche (Flaechenabtastung).
- Eingaben: Kette `kurz_20261216_161602` (A), V3 roh und OpenMVS-Netz V3.
- V3 und Netz kommen per Aehnlichkeits-ICP `abweichung_v3_1211/skripte/icp_v3_roh.npy` in den Kettenrahmen.
- Foto: Median aus 9 frontalen SfM-Fotos, auf die Kettentiefe entzerrt (`vp2_foto.py`).
- Lage: Das Fugenbild der Kette und das des Netzes liegen beide um (-6, +6) cm gegen das Foto versetzt, mit Korrelation 0,31 bzw. 0,22.
  - Deshalb wird das Foto auf die Modelle geschoben, und das Netz bleibt im Kettenrahmen.
  - V3 ist ungeschoben. Seine Korrelation 0,19 ist zu schwach fuer eine Versatzschaetzung.
- Die Varianten:
  - B: Kette + Netz-Hochpass (Gauss 0,24 m wie relief_aus_fotos_mono), nur in Kettenluecken. Eine Kettenluecke ist eine Zelle, deren Hochpass-Spannweite im 41-cm-Fenster unter 1 cm liegt und die keine Oeffnung ist. Der Tiefpass bleibt die Kette.
  - Ausreisser-Grenze: Werte ausserhalb der V3-Klemme -10/+15 cm werden auf 0 gesetzt. Das betrifft 0,23 % der Zellen; das Netz hat p1/p99 -4,6/+8,4 cm. Es gibt keine Druckgrenze (Auftrag geaendert).
  - B* (Zusatz): Netz-Hochpass ueberall.

## Ergebnis (selbst angesehen)
- Die Kettenluecken sind 4,3 % des Feldes. Davon liegen 84,7 % auf Foto-Putz und 2,5 % auf Foto-Stein. Die Luecken sind also Putz unten (z 0-2,5 m, mit Fahrraedern) und Putzflecken oben.
- B veraendert nur 3,4 % der Flaeche (p95 |B-A| 2,5 cm). In allen 7 Luecken-Stichproben zeigt das Foto glatten Putz, und B legt dort Facetten oder Beulen aus dem Netz auf. B erfindet also Relief auf Putz und sieht nicht naeher am Foto aus als A.
- In der Steinzone stimmt das Fugenbild der Kette am besten mit dem Foto ueberein: Median-Korrelation in 10 Stichproben A 0,14, B* -0,06, V3 -0,01. Die Steine der Kette stammen selbst aus dem Foto.
  - Das Netz gibt Lagen und Steinfolge grob richtig wieder, ist aber weich. Fugen liegen lokal nicht auf den Fotofugen.
  - Unten (z < 1,5 m, Fahrraeder) besteht das Netz aus grossen erfundenen Dreiecken.
- Flaechenanteil mit Steinrelief (Hochpass 10 cm, Spannweite p5-p95 im 15-cm-Fenster >= g) fuer A / B / B* / V3:
  - 1,7 cm: 0,53 / 0,54 / 0,50 / 0,52
  - 3,5 cm: 0,34 / 0,34 / 0,21 / 0,30
  - 7 cm: 0,05 / 0,05 / 0,03 / 0,03
- Dieselben Anteile nur auf Foto-Putz (soll 0 sein) fuer A / B / B* / V3:
  - 1,7 cm: 0,17 / 0,19 / 0,17 / 0,19
  - 7 cm: 0,01 / 0,01 / 0,01 / 0,02
- Nebenbefunde Kette (nicht Teil der Probe, nur gesehen):
  - Lange waagerechte Rille z ca. 6,4 m, u 0,5-5 m, ohne Gegenstueck im Foto.
  - Fenster oben rechts (u ca. 5,8, z 10,5-12): Die Kette hat nur die Oeffnung, das Foto zeigt Sandsteingewaende, V3 hat sie.
- Urteil: B lohnt sich als Kettenstufe an w00 nicht. Die Luecken der Kette sind dort echter Putz. Siehe Versucht-Zeile in [relief](relief.md).
