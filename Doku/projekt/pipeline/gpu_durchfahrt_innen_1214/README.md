# GPU-Befund bauplan_durchfahrt_innen (14.12.2026)

Verwandt: regel_gpu.md (Tore), tools/durchfahrt_innen_fotos.py, tools/test_durchfahrt_gpu_rueckfall.py, tools/gpu_wache_befund.py, tools/test_durchfahrt_innen_gpu.py (WER180).

## Ursache
Die 3 GPU-Wache-Warnungen (11.12. 08:38, 11.12. 12:20, 12.12. 02:11, alle Kurzkette kurz-sammel1211a/b, 1212a, `zuordnung=cpu-zeit`, ~7 Kerne) stammen aus
Laeufen OHNE den Port: die Sammelcommits (z. B. 2da06ca56, 8561ffb5a) enthalten `_SweepGPU` nicht (git grep leer); WER180 (958d305a9) kam in main erst 11.12. 08:29
und in diese Sammelzweige nie hinein (Klasse 7 'Fix nicht in Stand'). Seit dem Port keine Warnung mehr im gpu_warnungen.log.
Der Befund GPU-bauplan_durchfahrt_innen ist damit durch den Port erledigt, nicht durch neue Rechenarbeit.

## Messung (Stand stand_20261212_102242, Schwabentor, 2 Durchfahrten f00/f01, GPU frei, /usr/bin/time + nvidia-smi dmon)
- CPU-Weg (Weiche cpu, alter Code): 150 CPU-s (User 134 + Sys 17), 121 s Wand.
- GPU-Weg alter Code: 76 und 81 CPU-s (User 44/46 + Sys 32/36), 42-44 s Wand; GPU-SM 26 % im Mittel, Spitze 100 %.
- GPU-Weg neuer Code (cv2 auch hier auf 1 Faden): 61, 49, 49 CPU-s, 25-34 s Wand; GPU-SM 44 % im Mittel.
- CPU-Weg neuer Code: 77 CPU-s, 56 s Wand (Marker CPU-STUFE-OHNE-GPU 1x im Log).
- Ausgabe (oeffnungen-JSON, Pfad des Bildordners normalisiert): md5 in allen 4 neuen und 3 alten Laeufen identisch (4656618087464bb0b88d2dab7512981c).

## Aenderung
- `_mit_geraet`: cv2.setNumThreads(1) fuer die Dauer des Sweeps auch im GPU-Weg (Systemzeit 32 -> 23 s).
- `_geraet`: jeder CPU-Rueckfall (kein torch, GPU belegt, Schalter cpu) druckt EINMAL die Zeile `CPU-STUFE-OHNE-GPU: durchfahrt_innen_fotos (<Grund>)`.
- Test tools/test_durchfahrt_gpu_rueckfall.py (im Schnelltest).
Rest der CPU-Zeit (~50 s): Fotos dekodieren/Graubild, Kamerawahl, CUDA-Treiber-Systemzeit; kein Rechenkern mehr.
