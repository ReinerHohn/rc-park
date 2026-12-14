# Regel GPU-Befund bauplan_durchfahrt_innen (14.12.2026) - Vorab-Tore

Verwandt: tools/durchfahrt_innen_fotos.py, tools/kante_gpu.py (geraet_flexibel), tools/gpu_wache.sh, tools/gpu_wache_befund.py, Doku/projekt/pipeline/methodenmaengel_katalog.md (Klasse 9 CPU-Stufe ohne GPU).

Tore (vor der Aenderung festgelegt):
- T1 Ausgabe bytegleich zum alten Stand (md5 oeffnungen-JSON, mind. 3 Laeufe/Eingaenge).
- T2 CPU-Sekunden der Stufe je Lauf <= 50 % des alten Wertes ODER begruendete Widerlegung mit gemessener GPU-Auslastung.
- T3 Test tools/test_durchfahrt_gpu_rueckfall.py (synthetisch): Rueckfall auf die CPU ist laut und im Stufenlog markiert (Zeile `CPU-STUFE-OHNE-GPU`, Klasse 'CPU-Stufe ohne GPU'). Rot vor, gruen nach der Aenderung.
- T4 Schnelltest (nur wenn keiner laeuft), baum_erzeugen.py, test_schwellen_beleg, test_eine_fotowahl, temp_ordner gruen.
