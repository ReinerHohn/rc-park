# Logbuch Kette Laufzeit 29.11.2026 (Nutzer: "Zeit ist das Allerwichtigste", "Beweise, dass wir die Kette maximal beschleunigt haben")
Zweig worktree-agent-a04009bb382a4adf2. Waehrend Lauf 1129b lief: nur Code + synthetische Tests, kein Rechenjob, kein voller Schnelltest. Ausgangsbericht: /media/oem/rcdaten/tmp/kette_effizienz_1129/notizen.md.

## Fehler / Grenzen zuerst
- Nichts davon am echten Lauf belegt (Probelauf 1129c/1129d steht aus). Voller Schnelltest + regression.py (Skill tools-pruefen 2/3) NICHT gelaufen (Rechenverbot waehrend 1129b).
- 1129b gegen 1129c ist KEIN Gleichheitsbeweis: --ab bauen liest den Stand des Vorlaufs (Rahmen-Stempel wechselt e705380bde46/015c3015c572 je nach STL des Vorlaufs). Beweis nur von einem gesicherten Startstand aus (Plan in der Uebergabe unten).
- B4 (Relief-Vorbereitung je Wand cachen) NICHT gebaut: die Eingabemenge von wand_vorbereiten ist nur per strace sicher (cv2.imread usw.), unter der Stufen-Spur ist strace schon belegt; Liste von Hand = Lehre 22.11.
- B6 (einfaedige Stufen) NICHT gebaut: vordach_profil-Abstieg ist gierig-sequentiell (jede Verbesserung aendert den naechsten Kandidaten), nur die Startsuche ist unabhaengig - Anteil unbekannt, erst messen. fenster_ortho_fein (3,7 Kerne) und konvergenz (4,3) sind nicht einfaedig.
- mono 2 x 3500 MiB passt nie: job_start bucht nur bei gemessen + Buchung <= 7000, buchbar sind 6500.

## Eintraege
- 12:21 Merge main -> Zweig (233971325); Kopfzeilen vereint, Doku main-Seite. Tests stufen_parallel/_mono/bau_cache gruen.
- 12:27 B1 Ursache w00-Kippen: 14/14 Laeufe (gesamtkette.log 25.-29.11.) Punktzahl folgt dem Rahmen-Stempel: 47d2b0cb7556 -> 1643xxx, e705380bde46 -> 1552xxx, 015c3015c572 -> 1524xxx; T_ z 0,028 vs 0,039 m. Ablage je Schluessel (fafb5c858). ANNAHME: Mechanismus = fotos_fuer_wand vergleicht Kamerazentren im Werkzeugrahmen mit LoD2-Wandpunkten (Grenzwinkel/Abdeckung kippt) - welches Foto kippt, nicht nachgerechnet.
- 12:30 B2 lauter Rueckfall + Buchungsvorschlag (5ab882108). Rot (alter Code): 5 FEHLER, gruen 11 ok.
- 12:33 B3 stufen_cache fuer draehte (c3aced418).
- 12:38 C kette_grenze (637cfc958). 1129a: STUFEN 114, gemessen 147,3 min, Schranke 26,0 min (P-Kern-Arbeit), Abstand 121,2 min (82,3 %), URTEIL NICHT BEWIESEN (keine Spur).
- 12:42 B5 Ebenen-Zonen nebeneinander (ed0fba78f).
- 12:47 lauf_bitgleich --inhalt (747a3b712).

## UEBERGABE 2026-11-29 12:50
Naechster Schritt (Nutzer startet): Startstand sichern -> 1129c (alles an + Spur) -> Startstand zurueck -> 1129d (Referenz) -> lauf_bitgleich --inhalt C gegen D -> kette_grenze auf 1129c. Befehle im Agentenbericht vom 29.11.

## NACHTRAG 2026-11-29 15:20
- Befund 1129b: Gruppe tor lief parallel (14:22:20, "VRAM 4200/6985 MiB") und scheiterte: konvergenz CUDA OutOfMemory (gesamtkette.log.konvergenz.teil, 28 Treffer), rc bestand_tor 5 / konvergenz 4, Gruppe 2859 s statt 571+826 = 1397 s sequentiell (1129a) = +24 min statt der geschaetzten -9,5 min.
- Ursache 1: budget() nahm ohne Buchung (RCPARK_GPU_MB=0) 7000 - belegt = 6985 MiB, also freien statt gebuchten VRAM. Jetzt zaehlt nur die Buchung (0 = keine GPU-Gruppe).
- Ursache 2: BEDARF war ANNAHME (bestand_tor 1500, konvergenz 2700 MiB). Gemessen (Auslastung 1128g/1128h/1129a, allein gelaufen): bestand_tor 4453/5055/4633 MiB VRAM, 5337 MiB RAM; konvergenz 4439 MiB VRAM, 3407 MiB RAM. Summe 9494 MiB > 7000 -> Gruppe tor kann auf diesem Rechner nie parallel laufen.
- Fix: Register modelle/stufen_bedarf.json (95 Stufen, `python3 tools/stufen_parallel.py --bedarf_messen <bericht> <auslastung>`); ungemessen = sequentiell + Warnzeile; OOM in einer Gruppe = "WARNUNG PARALLEL GESCHEITERT", Bericht parallel_<gruppe>_gescheitert (parallel gescheitert: OOM), Gruppe fuer den Rest des Laufs aus. laufzeit_bericht schaetzt keine Ersparnis mehr fuer Gruppen, deren gemessener Bedarf nicht passt. mono: VRAM = max(gemessen 515-1545, Obergrenze --gpu_mb 3500) -> 2 x 3500 > 6500, bleibt sequentiell.
- 1129c: Befehl wie in der Uebergabe 12:50, aber OHNE RCPARK_STUFEN_PARALLEL=1 (keine Gruppe passt gemessen: `stufen_parallel.gruppen_ueber_buchung()` meldet tor 9494, ende 9509, mono 7000 MiB > 6500). Die anderen Schalter (RCPARK_TIEFE_ABLAGE, RCPARK_DRAEHTE_CACHE=1, RCPARK_EBENEN_BREITE, RCPARK_STUFEN_SPUR=1) und JOB_RAM_MB=11000 JOB_GPU_MB=6500 bleiben.
- Merker: modelle/stufen_ort.json Eintrag parallel_tor (parallel: gescheitert).


## 29.11. 16:00-16:45 Reproduzierbarkeit (Agent Zweig worktree-agent-abc730f5e5ebead03, nur Code + CPU-Tests, ungemergt)
- FEHLER A "eingefroren ist nicht eingefroren": stand_20261129_032940 hat 2339 Aussenverweise (`bauteil_schleife.py pruefen <stand>` rc 5): 215 in die Live-Quellen des Standes (u. a. daten/ebenen/ebenen.json -> Live-sweep.npz; die Kopie im Stand existiert, wird aber nicht gelesen), 75 Dateien sonst ausserhalb 3,55 GB (SfM-Punkte 0,37 GB, LoD2 1,5 GB, Wolke 0,55 GB, fototor_bezug-Cache), 1967 Fotos, 8 Ordner. 31 der zu kopierenden Aussendateien sind NACH dem Laufende 05:57 geaendert (15 fototor_bezug-npz, gesamtkette.log, schwellen_register.json, wolke_anzeige) - Liste /media/oem/rcdaten/tmp/stand_huelle_1129/trocken_032940.txt.
- Fix A: tools/stand_huelle.py (aussenverweise/schliessen/umschreiben_in), bauteil_schleife einfrieren schliesst den Stand (json+npz umgeschrieben, kleine Aussendateien kopiert bis 1 x Standgroesse, Rest/Fotos/Ordner Fingerabdruck aussen.json, nach Laufende geaendert = nicht uebernommen + laute Zeile), `pruefen`, `schliessen [--trocken] [--heutige_lage]`, lauf verweigert offenen Stand, ueberlagerung schreibt Stand-Pfade auf die Teilbau-Kopie um. Test tools/test_stand_huelle.py (rot gegen alten Code: "FEHLER 2. ebenen.json zeigt in den Stand (.../daten/sh_obj/ebenen/w0/sweep.npz)", gruen 16 ok).
- Referenz: der Teilbau las referenz_hand.json aus der Stand-Kopie (sohlbank_z 22,97 statt 23,43 auf main) = gewollt (Stand = Zeitpunkt); nur dokumentiert, nicht geaendert.
- FEHLER B "Messrahmen haengt am Messergebnis": tools/kameras_aus_buendel.py:45 T_ = -Unterkante des gerade vorhandenen STL (Bau des Vorlaufs, Stufe fototor_kameras liegt nach 'bauen'), Stempel tools/kamera_rahmen.py:stempel hasht T_ -> e705380bde46/015c3015c572. Zusaetzlich fassaden_kette.fotos_fuer_wand:23 Wandpunkte im Modellrahmen gegen Kameras im Werkzeugrahmen (ANNAHME des Laufzeit-Agenten bestaetigt im Code).
- Fix B: kamera_rahmen.verschiebung (zentrierung achse -> T_ = 0), fotos_fuer_wand rechnet K.rahmen_verschiebung zurueck, gesamtkette.rahmen_waechter (Notiz rahmen_stempel, Wechsel gegen Vorlauf = rot). Test tools/test_rahmen_fest.py (rot alt: "FEHLER 1. ROTE PROBE gleicher Rahmen-Stempel trotz 1 cm anderer STL-Unterkante: 2023f32d95e0 / 6d07ab49ccd8", gruen 10 ok). Folge: naechster Lauf wechselt EINMAL den Stempel (Waechter rot, gewollt), abgeleitete Kameras werden einmal umgerechnet.
- Vorlauf-Abhaengigkeiten quer durch die Kette: /media/oem/rcdaten/tmp/agent_reproduzierbar_1129/vorlauf_abhaengigkeiten.txt (Stoermaske, fassade_ortho-Verdecker, neben_fotos_waehlen, Messkoerper-Wandversatz, steine_aus_foto).


## 30.11. 16:45-17:10 Befund LZ1 GPU-/Kernanteil (Agent Zweig worktree-agent-a45104f3f74e5e8d6, nur Code + Mikro-Benchmarks, Kurzkette lief)
- Messung 1130b (audit/laufzeit.json): 135 von 187 Stufen-min mit GPU < 5 %, Mittel 5,2/28 Kerne. Neue Regel laufzeit_bericht.gpu_anteil -> Hinweis "GPU-ANTEIL ROT" (vorn, landet in laufzeit_ergebnis).
- bauplan_dachflaeche_foto (8,1 min, GPU 0): cProfile 20 Fotos -> 55 % foto_segmente, 24 % foto_form, beide seriell je Foto; darin 35 % breite_messen (Python-Schleife je Hoehe).
  Hebel Prozess-Pool (kein GPU-Hebel: Rendern = cv2.fillConvexPoly kleiner Masken + Strahlsuche, je Foto unabhaengig): je_foto_parallel (fork, verallgemeinert aus fuss_segmente_alle), breite_messen vektorisiert.
  Beleg alt (HEAD) gegen neu, Ausgabe dach_profil.json BYTEGLEICH: 20 Fotos 32,1 -> 8,4 s (6 Prozesse), 30 Fotos 56,0 -> 16,5 s (4 Prozesse). Test tools/test_dach_laufzeit.py. Voller Lauf (286 Fotos) nicht gemessen (Kette lief).
- bauplan_uhren_variante (20,9 min = 3 Generatorlaeufe a ~7 min, GPU 0): Raster-Messbau = Wiederholung von bauen_mit_bauplan (gleicher Befehl, alle Uhren raster; 1130b beide 736596 Dreiecke).
  --stand_ist_raster (gesamtkette setzt es nur nach frischem bauen_mit_bauplan) kopiert den Stand statt neu zu bauen; Endstand danach immer neu gebaut -> 3 -> 2 Laeufe, wenn Vektor gewinnt; sonst gleich.
  OFFEN: Generator-Determinismus (raster.stl == bauen_mit_bauplan-STL) im naechsten Volllauf byte-pruefen.
- BEFUND (nicht behoben, Gestalt-Entscheidung): dreiervergleich cached mess_<name>.json und sigma/ref.stl in audit/uhr_variante/dv - seit 29.11. 21:26 misst die Uhr-Stufe die NEUEN STL nicht mehr
  ("raster: Messung vorhanden"), die Entscheidung vektor/raster in 1130b stammt aus der Messung vom 29.11. Fix-Vorschlag: messbauten() loescht dv/mess_*.json + dv/sigma/ref.stl vor dem Aufruf.
- Nicht angefasst: konvergenz (13 min, GPU 3 %), bauen_* (Generator ~6-7 min x 7 = 40 min, CPU-Geometrie: Relief-Vorbereitung 83 s in 6 Prozessen, kneifkanten-Runden) - Profil braucht einen vollen Bau, erst ohne laufende Kette.

## 30.11. 17:00 Befund UH1 (Klasse "Mess-Zwischenstand nach Existenz wiederverwendet")
- Ursache: dreiervergleich.messen_alle nahm mess_*.json, sigma/ref.stl, teile/<nm>, teile/_vereinigt und zonen.json, sobald die Datei existierte -> uhr_variante
  entschied 1129d/1130a/1130b auf der Messung vom 29.11. 21:25 (F1 vektor 0.1736 / raster 0.1938 identisch).
- Baustein: stufen_cache.frische_schluessel/ist_frisch/frisch_oder_weg/merken (Inhalt der Eingaben, nicht mtime - copy2 behaelt sie; + code_stand + Parameter;
  Marke *.frische.json; ohne Marke = neu). Test tools/test_mess_frische.py (rot 5 -> gruen).
- Klassenstellen (Explore-Durchsicht, 8 behobene Stellen (Liste im Agentenbericht; Zahl 24 unbelegt, korrigiert 30.11.)) behoben: dreiervergleich (mess inkl. K-Kameras, ref, teile, vereinigt, zonen.json), teil_fotoform .teil-Wiederaufnahme,
  konvergenz formsitz/hoehensitz/konvergenz_wolke derselben Lauf-ID. OFFEN (Absicht/Design, Koordinator): foto_tor_bezug (kamera_sha nicht im Urteil), bestand_tor/endmodell_tor
  (eingefrorene Bestand-F1 ohne Metrik/Kamera/Code-Abgleich), foto_stoermaske (Masken nur nach Existenz, kameraabhaengig), teil_fotoform Standard-sigma ref.stl
  ("nie wieder aendern"), foto_pick.himmel_cached (mtime > 0 statt Foto-mtime), himmel_cache umriss_*.png, Kreis-Werkzeuge (kreis_rauschtor, teil_varianten_tor, bauteil_kreis).

## 30.11. 22:40 Dreiervergleich 1130d / 1130b / V3 (gleiche Fotos, gleicher Bildbereich, 28 Zonen)
- 1130d vs 1130b: 1130d klar besser in 7 Zonen (fenster_f03 +0.047, gesims_f01 +0.088, band_f01 +0.092, spitze, laterne, uhr_f01_3, vorbau_f00); dachflaeche +0.084 (SE 0.043, 47 Fotos) und traufe +0.030 nur knapp; 1130b nirgends klar vorn (4x knapp, <= 0.029). Kein Rueckschritt gegen 1130b.
- V3 klar vorn: fenster_f01 (+0.149), fenster_tuer_f04 (+0.130; in 1130b und 1130d gleich 0.348 -> alter Rueckschritt, nicht von 1130d).
- VORSICHT: V3 verliert fast alle Zonen mit niedrigem Recall - im Bild ist V3 klar besser (Mauerwerk, Rundbogen Nord, Zwiebel). Verdacht Ausrichtung/Massstab V3 gegen Kettenkameras; ungeprueft, Zahl gegen V3 nicht als Ueberholung melden.
- Ergebnis: modelle/schwabentor-1122/audit/dreiervergleich_1130d.txt, Lauf /media/oem/rcdaten/tmp/dv_1130d
- KORREKTUR 01.12.: V3-Zahlen des Dreiervergleichs 1130d UNGUELTIG - gemessen wurde das ROHE V3-STL (md5 c2deafd0 = modelle/stl/schwab_v3_1-87.stl) statt v3_ausgerichtet.stl (md5 2ac3a080, ICP s 1,0347 / 1,24 Grad / Rest 0,135->0,072 m; Kette s 1,004). Mein Fehler beim Zusammenstellen der STLs. Nachmessung dv_1201_v3a eingereiht. 1130d-vs-1130b-Urteil bleibt gueltig.

## 01.12. 02:50 Dreiervergleich 1130d / 1130b / V3 AUSGERICHTET (gleiche Fotos, 28 Zonen)
- V3 klar vorn (= Abstand der Kette zu V3): fenster_f01 0.834 gegen 1130d 0.557, fenster_tuer_f04 0.471/0.248, fenster_f03_2 0.493/0.226, fenster_f03_3 0.328/0.190, dachflaeche 0.647/0.580, traufe 0.668/0.602.
- 1130d klar vor V3: linien_gesims_f01, uhr_f01_3, fenster_f03, laterne, spitze (klein). Rest knapp.
- 1130d gegen 1130b wie zuvor: kein Rueckschritt. Ergebnis modelle/schwabentor-1122/audit/dreiervergleich_1130d_v3a.txt, Lauf /media/oem/rcdaten/tmp/dv_1201_v3a
- Naechste Bauteile nach Abstand: Fenster/Rundbogen f01, Tuer f04, Nebenfenster f03, dann Dach/Traufe.

## 01.12. 05:05 · Kurzkette 1201f verweigert: Probelauf faesst geteilten Cache an
- fbA (Namensraum, Code ace5aca cefc3a8da) Ende 04:52, rc 6 wie spurA (Tore im Namensraum rot: Tauschtest, Quellenwaechter 90, Bauweise ungemessen 3, Durchlass).
- Danach Kurzkette 1201f VERWEIGERT: Stand 175459 offen, 14 Verweise auf /media/oem/scan/rc-park_tmp/stoermaske/schwabentor-1122/roh, Fingerabdruck geaendert.
- Ursache: foto_stoermaske roh_main schreibt bericht.json immer neu (0 Fotos zu rechnen, Inhalt gleich: Anzahl 1339, Summe 23479624 gleich, nur mtime 23:28 -> 03:03).
  Der Probelauf schreibt in den gemeinsamen Cache ausserhalb seines Namensraums (auch spurA um 23:28).
- Abhilfe: mtime zuruecksetzen vom Classifier abgelehnt (nicht umgangen). Alter Stand nach stand_20261130_175459.offen_0112 verschoben, neu eingefroren -> geschlossen.
  Kurzkette 1201g + volle Kette 1201a neu gestartet. Klassenfix (Namensraum-Leck + idempotente Cache-Schreiber) als Agent im Worktree.

## 01.12. 09:00 · Lauf 1201a (Commit 30af5d08d) + Dreiervergleich V3/1130d/1201a
- Lauf rc 6, BAUWEISE 26/61 -> 55/65 (ungemessen 3). Bestand-Tor ROT: Tuer f04 0,727->0,275 (Tuer fehlt im STL), f01 Sued "fehlt" (laut Fenster-Agent Eckquader, Bestand-Phantom), Stufigkeit Laterne/Spitze.
- Dreiervergleich (gleiche Fotos, `audit/dreiervergleich_1201a_v3a.txt`): 1201a gegen 1130d besser Dach 0,619->0,676 (= V3 0,675), Traufe 0,617->0,663, Uhr f00, Gesims f01/f03;
  SCHLECHTER Fenster f01 0,538->0,297 (Loch nur ueber falscher Nischensohle). V3 weiter klar vorn: f01, f03_2, f03_3, Tuer f04.
- Agenten: Tuer f04 (Zweig af0de6c, nicht flache Tuer ging verloren; Teilbau 0,584, 8-Foto-Messung neu 0,611 / k1201a 0,429 / Bestand 0,722 / V3 0,677) - rot, nicht gemergt.
  Fenster f01/f03 (Zweig ad3d74a: Nische nur bei >= 90 % Enthaltensein + >= 3 Fotos; oeffnung_bauart als Kettenstufe) - Teilbau gelaufen, Messung laeuft.
- 01.12. Befund LZ1 Nachgang (GPU 0 % in 1201b): Dach-Fix 30.11. war CPU-parallel, nicht GPU. Stufen 1201b nach Dauer (CPU, GPU-tauglich?): fassaden_kette 608 s, uhr_variante 364, vordach_profil 325 (1,7 Kerne, 0 % GPU), ebenen_bauplan 286, oeffnungen_wandbild 278 (cv2.remap, GPU nicht bitgleich), freiraum_tor 114 (1201a). freiraum_tor GPU (Projektion+Minimumkarte): bitgleich, Wand 137 s CPU / 148 s GPU, Profil 136 / 115 s -> kaum Gewinn, Rest I/O + numpy-Drehung.

## 03.12. 20:45 · Befunde KET37/KET38/LZ1 + GPU-bauplan_ebenen/GPU-freiraum_tor: Stufen auf die GPU (Zweig worktree-agent-a23d6158d7e57c540)
- Stufentabelle 1201e (Wand 146 min, GPU-Mittel 7,4 %): uhr_variante 269 s (5,6 Kerne, GPU 3,7 %), fassaden_kette 264 (9,2 Kerne, 55 %), vordach_profil 199 (2,8, 0 %), oeffnungen_wandbild 172 (5,5, 0 %),
  bauplan_ebenen 139 (11,7, 22 %), bauen_mit_fenstern 135 (7,3, 0 %), freiraum_tor 86 (11,2, 24 %), dachflaeche_foto ~54.
- Messung alt/neu (Schattenlauf, Job gpustufen-m1, je Stufe nacheinander; CPU = user+sys; Daten /media/oem/rcdaten/tmp/gpu_stufen_0312/):
  oeffnungen_wandbild 182 -> 36 s (CPU 630 -> 38), bitgleich, SM ~64 %; ebenen 183 -> 115 s (CPU 1313 -> 165), bitgleich bis auf Zeitfelder;
  freiraum_tor 85 -> 82 s (CPU 800 -> 73), gleich bis auf Zeitfelder; dach 40 -> 41 s, bitgleich (schon fork-parallel); fassaden_kette (gpu_gauss in putz_wandbild.glatt_karte + OpenBLAS) 770 -> 542 s (CPU 1756 -> 560), 133 Dateien bitgleich; bauen (Generator, nur OpenBLAS-Zeile) 127 -> 124 s (CPU 658 -> 617), STL bitgleich.
- Ursache "viele Kerne ohne GPU": OpenBLAS startet je Prozess 28 Faeden und spinnt nach jedem kleinen BLAS-Aufruf -> OPENBLAS_NUM_THREADS=1 (setdefault im __main__, Kinder erben).
- Nicht portiert (Begruendung): vordach_profil (1 Kern, 100 000 kleine cv2-Aufrufe in bewerte(); CPU-Zuschnitt moeglich), uhr_variante (Generatorbauten manifold + teil_fotoform = anderer Agent),
  dachflaeche_foto (fork-parallel 40 s), freiraum_tor-Rest (I/O tiefe_lesen 13 s, cv2.circle 11 s, np.unique 14 s).
- Generator (~/.venvs/rcpark, KEIN torch - Entscheidung Nutzer): Profil seriell 251 s: scipy correlate1d 94 s (putz_wandbild.nf 46, quader_raster._nf 38), binary_dilation 62 s (relief_kanten_beleg 53), PIL-Dekodieren 19 s.
  Erwarteter Gewinn mit torch dort: gaussian_filter per gpu_gauss bitgleich ~90 s seriell, binary_dilation (bitgleich per Faltung moeglich, nicht gebaut) bis ~55 s -> seriell ~250 -> ~110 s; ohne torch: glatt_karte-Ergebnis aus fassaden_kette per Datei-Cache (RCPARK_GLATT_CACHE-Mechanik) wiederverwenden (61 s in 16 Aufrufen).

## 03.12. 23:40 · Befund KET37: Generator (bauen_mit_fenstern) auf die GPU, bitgleich (Zweig worktree-agent-a71e68588cddf9e17)
- Lage: ~/.venvs/rcpark hat seit 03.12. torch (geteilt, /media/oem/scan/torch_geteilt). gpu_gauss griff damit schon in putz_wandbild.glatt_karte, aber der Tensorweg
  (3 x r Einzeloperationen je Achse, float64) war nur ~2x scipy (Bild 1500 x 1200, sigma 30: 56 gegen 114 ms) - speichergebunden.
- Gebaut: `tools/gpu_gauss.py` Triton-Kern (ein Durchlauf je Achse, gleiche Operationsfolge wie NI_Correlate1D, enable_fp_fusion=False; 13 ms; mit FMA 6 von 36 Faellen
  rot = Test empfindlich), CUDA-Fehler -> scipy mit Meldung; `tools/gpu_morph.py` binary_dilation mit vollem ungeradem Kasten = trennbares max_pool2d (bitgleich, sonst scipy);
  eingesetzt in putz_wandbild.relief_kanten_beleg/_rand_mit/relief_vorbau_flach (_dil) und quader_raster._nf/fugen_antwort (_gauss). Schalter RCPARK_GAUSS_GPU, RCPARK_GAUSS_TRITON, RCPARK_MORPH_GPU (=0 aus).
- Profil seriell (cProfile, Overlay auf echtem Stand, Last ~110 durch fremde Schnelltests): correlate1d 94 -> 0,3 s (Rest = gaussian_filter1d-Aufrufe), binary_erosion 62 -> 1,7 s
  (relief_kanten_beleg 53 -> 0,8 s), GPU-Warten (.cpu) 8 s. Rest: PIL-Dekodieren, bauteile.trifft (manifold), Sortieren - nicht GPU-faehig ohne Gestaltrisiko.
- Beleg (Jobs gpugen-m1..m3 nacheinander, Overlay `/media/oem/rcdaten/tmp/gpu_gen_0312/`, alt = tools HEAD b72b40f81): STL sha256 36f75bf6... in alt/altcpu/neu/neucpu gleich,
  75 geschriebene Dateien byteweise gleich bis auf 2 JSON (nicht_gebaut, quellen_veto: nur Feld "zeit").
  Zeiten abwechselnd bei aehnlicher Last (m3: altcpu/neu/altcpu/neu, Last ~118/103/69/57): altcpu 209 + 195 s Wand (CPU 688 + 680 s) -> neu 105 + 91 s (CPU 405 + 414 s);
  Relief-Vorbereitung je Wand (6 Prozesse) 124 -> 25-31 s. RUHIG (m6, Last 5-9, abwechselnd alt/neu/alt/neu, alt = main mit torch-Tensorweg nur in glatt_karte):
  alt 118 + 118 s Wand (CPU 616 + 628 s) -> neu 59 + 61 s (CPU 437 + 443 s); Relief-Vorbereitung 75 -> 20 s.
- Abnahme (bauen_abnehmen.sh schwabentor-1122 im Overlay, alt m5 / neu m4): beide rc 3 mit GLEICHEN Befundzeilen (SCHWEBEN-TOR 2 Teile z 9,02-9,16 m, HOEHEN-TOR DOM1 +1,27 m)
  - vorbestehend, keine Gestaltaenderung; 84 geschriebene Dateien inkl. seiten.jpg/neben_*.jpg byteweise gleich bis auf 2 Zeitfelder-JSON.
- Grenze: unter fremder GPU-Volllast warten die vielen kleinen GPU-Aufrufe auf Zeitscheiben (Abnahme-Lauf m4 Relief 60 s statt 20 s); CPU-Weg per Schalter.
  m2 ruhiger Start: neu 104 s, alt (torch, Tensorweg) 192 s, altcpu 209 s, neucpu (Schalter 0) 207 s. VRAM eigene Prozesse max 1252 MiB (6 Kinder je ~200), GPU-SM Mittel ~10 %.
- Budget: gpu_budget.txt `bauen_abnehmen.sh 1500`, gpu_werkzeuge.txt `bauen_abnehmen.sh` (job_start bucht Generatorjobs jetzt). stufen_bedarf.json (bauen_* VRAM 15) misst die Kette selbst nach.

## 04.12. 11:45 · float32 statt float64 auf der GPU (Zweig worktree-agent-a850d916b55eb05ac)
- Anlass: Messung 04.12. RTX 4060 Laptop matmul float64 0,22 / float32 6,63 TFLOPS. Profil Vollraster Schwabentor: float64-Kerne 65 % der GPU-Zeit, davon
  float64-GEMM (cutlass d884, Punkte @ R.T mit K=3) 22 %. Schalter `tools/gpu_f32.py`: RCPARK_GPU_F32=0 alles alt, RCPARK_GPU_F32_<WERKZEUG>=0|1|f64e einzeln.
- render_kern._raster_f32 (Standard): Kamera elementweise float64, Dreiecks-Aufbau float64, Innentest float32 in dreieckslokalen Koordinaten mit Fehlerschranke
  F32_RAND_SCHRANKE 2^-20 (Register), Paare darunter float64 nachgerechnet; Tiefe + pos float64 elementweise nur fuer Paare im Dreieck. Echt (2 Fotos 5-5,5 MP,
  30,6 Mio. Paare, 5076 nachgerechnet): Pixelmenge/Tiefe/fid bitgleich, pos max 9e-10 m. CUDA 223 -> 164 ms, float64-Kerne 92 -> 31 ms. Wand (unter Last 7-35):
  voll 0,63-0,74 -> 0,45-0,51 s, nur Tiefe 0,37 -> 0,26-0,29 s; 85 Teilraster 0,44-0,57 s unveraendert (Kernstarts).
  Verworfen: Tiefe float32 (Raster 7,6 um in Toleranz, aber foto_diff kippte: dmed 1 ulp -> Glaettung -> fotokanten_px +-19, Versatz 41/42 px).
- foto_suche: f32 (Projektion float32 um das Kamerazentrum) Endmasse +-0,1 mm (SE 2,5-8,4 mm), aber Zwischenurteile der Kandidaten kippten (Fuge ja/nein, 30/31
  Kandidaten) -> Standard f64e = float64 elementweise ohne GEMM: 9607 Zahlen bitgleich. Zeit alt 69,2/74,4 -> neu 60,5/69,6 s (unter Last).
- oeffnungen_wandbild.kurve_gpu: NCC-Summen float32-matmul (Grauwert -128, TF32 aus, Blocksummen float64): 562 Zahlen + Bild gleich, 35,9/34,8 -> 25,7/25,3 s.
- foto_diff: nanmedian sortiert float32 (gleiche Ordnung, Mitte in float64 -> bitgleich), Versatz-Karten float32 + mean float64; Fototor 6 Fotos 104 Zahlen
  gleich, 12,1/10,0 -> 9,0/9,1 s. schatten: Projektion ohne GEMM.
- Nicht umgestellt (Begruendung): kante_gpu (_fma/gradient float64 = bitgleiche cv2/numpy-Nachbildung; float32 14 % Werte ungleich, Gewinn 0,02 ms je Aufruf),
  gpu_gauss (scipy-bitgleich), sfm_lod2_ausrichten/fehlteile_finden (SfM-Phase, nicht im Modelllauf), hypso_gpu/kamera_linienfein/modell_fotofarbe/
  teil_ansichten/muster_fit/foto_luecken_plan/buendel_stuetz (nicht in der Kette).
- Beleg gesamt: Synthetik foto_suche alt/neu je 28/30 GRUEN, Ausgabe gleich; synth_3d_befund alt/neu Ausgabe gleich; Martinstor-Regression GEPAART alt/neu
  13 Ausgabedateien byteweise gleich (gegen die alte Basis vom 04.11. weichen beide gleich in 9 Dateien ab - vorbestehend); Test tools/test_gpu_f32.py.
- Kettengewinn (Hochrechnung, unter Last): bauplan_oeffnungen_aussen ~-10 s, foto_suche ~-7 s, fototor ~-2 s, Vollraster in konvergenz/bestand_tor/
  endmodell_tor ~-0,1 s je Foto -> zusammen ~20-25 s je Lauf; die Kette ist CPU-gebunden. Ausgaben /media/oem/rcdaten/tmp/f32_0412/.

## UEBERGABE 04.12.2026 14:25
Stand siehe `.claude/UEBERGABE.md` (Lauf A 1204b laeuft seit 14:17; GPU-Stufen-Zweig fertig, Merge nach Lauf B; Plan rote Meldungen M1/M5 in Arbeit).
## 04.12. 13:30 · Langsamste Schwabentor-Stufen schneller, ERGEBNISGLEICH (Zweig worktree-agent-a692002635e4cd0a0; Overlay `/media/oem/rcdaten/tmp/gpu_stufen_0412/`, alt = tools b18f4f800)
- Anlass: 04.12. 09:58 CPU 99,5 % / GPU 0 % (Kette 1204a; spaeter: die Volllast kam von Agenten-Tests). Stufen 1130d: konvergenz 13,8, fassaden 11,2, bestand_tor 9,7,
  endmodell_tor 9,6 min; 1204a: endmodell_tor 19,5 (verdoppelt), fassaden 8,3, konvergenz 7,8, bestand_tor 4,2 min.
- Profil (cProfile Haupt- + Kindprozesse, alter Stand, Last 8-50): endmodell_tor 1048 s = 440 Foto-Auswertungen fuer 71 Fotos (je Fotosatz-Gruppe ein teil_fotoform-
  Aufruf; seit Fotowahl je Zone (e679133b5) fast jede Zone eine eigene Gruppe -> URSACHE der Verdopplung), foto_diff.main 526 s, Raster 314 s, _rand_punkte_karte 135 s,
  fotowahl.schaerfe 80 s (je Foto+Zone, zonenabhaengig -> kein ergebnisgleiches Foto-Caching). konvergenz 660 s: konvergenz_wolke 282 s (foto_diff-Punktmodus seriell
  auf 1 Kern), formsitz 183 s Wand / 1425 s CPU (_vorn 53 s, argsort 42 s, projizieren 42 s, OpenBLAS 28 Faeden). bestand_tor 400 s: 122 Foto-Auswertungen,
  davon je roter Zone 2 Einzelaufrufe (Gegenprobe alt/neu).
- Gebaut (je Schalter, Standard an): teil_fotoform `--teil_fotos` in bestand_tor/endmodell_tor + endmodell EIN Aufruf statt je Gruppe (RCPARK_TOR_TEILFOTOS);
  Gegenprobe gebuendelt; konvergenz_wolke Z-Puffer GPU (RCPARK_KONV_WOLKE_GPU) + Fotos auf Arbeiterprozesse (RCPARK_KONV_WOLKE_ARBEITER, ARB_RAM_MB 2800 gemessen);
  formsitz _vorn/tiefe_hinten/Sortieren GPU (RCPARK_FORMSITZ_GPU); vordach_profil bewerte/traufe im Zuschnitt (RCPARK_VORDACH_ZUSCHNITT);
  OPENBLAS_NUM_THREADS=1 in konvergenz/bestand_tor/endmodell_tor/konvergenz_wolke; steine_aus_foto Fotoordner einmal lesen. CPU-Rueckfall immer mit WARNUNG.
- Beleg echte Daten (Paare alt/neu direkt nacheinander, Objektordner aus fester Kopie `snap/` - Lauf v1 war ungueltig: bestand/endmodell_tor.json wurde 11:57 im
  Hauptbaum geaendert, alt sah 89, neu 86 Zonen):
  endmodell_tor 1100 -> 516 s (Last alt Mittel 12,8, neu 5,4; ruhiger alt-Lauf v1 1040 s), endmodell_tor.json + naechste_runde.json GLEICH bis auf Zeitfelder.
  bestand_tor 312 -> 201 s, bestand_tor.json/bestand_diff.json gleich bis auf Zeit + Code-Commit, Urteil rc 5 beide.
  vordach_profil 220 -> 116 s, 2 Dateien byteweise gleich. konvergenz 459 -> 314 s (konvergenz_wolke 172 -> 67 s, formsitz 117 -> 51 s); konvergenz_wolke.json,
  formsitz.json, hoehensitz.json, teil_fotoform.json gleich; foto_diff_batch (unveraendert) hatte in BEIDEN Laeufen CUDA-OOM bei 6-7 Fotos durch fremde GPU-Last
  (2766 MiB fremder Job) -> konvergenz.jsonl verschieden.
- Schlusspaar v3 (13:18-14:02): endmodell_tor RUHIG 1177 -> 487 s (Last Mittel 5,5 / 3,2), beide JSON gleich bis auf Zeitfelder (x 2,4).
  konvergenz v3 NICHT ruhig (Last 24 / 47, fremder Agententest 2350 % CPU) -> Zeit nicht gewertet; Gleichheit: konvergenz_wolke.json, formsitz.json,
  hoehensitz.json, teil_fotoform.json GLEICH; foto_diff_batch (Code unveraendert) wieder CUDA-OOM bei 11/20 Fotos in BEIDEN Laeufen, andere Fotos je Lauf
  ("7,62 GiB, davon 5,4 frei" -> Deckel set_per_process_memory_fraction aus RCPARK_GPU_MB 2500 - 300) -> neu rc 4 "Messfehler grob 11/20", alt rc 0.
  BEFUND (vorbestehend, nicht Teil dieses Ports): grobe Konvergenz-Messung unter 2500-MiB-Buchung nicht reproduzierbar - eigener Agent.
- Falle 13:09: im Paar v2 schrieb die neue Gegenprobe `_teil_fotos.json` in td = eingefrorener Bestand-Zonenordner
  (/media/oem/rcdaten/rc-park_bestand/schwabentor-1122/2026-11-25_0227/zonen/, ausserhalb des Overlays) -> Kurzketten "STAND NICHT GESCHLOSSEN". Behoben
  (Arbeitsdatei in RCPARK_TMP, nach dem Aufruf geloescht; test_bestand_tor_buendel Teil 6 rot -> gruen), Datei nach /media/oem/rcdaten/tmp/gpu0412_bestand_irrlaeufer/
  verschoben, stand_huelle.py stand_20261204_091442 rc 0 "geschlossen". Lehre: Overlay schuetzt nur R und D - Werkzeuge, die in fremde Ordner schreiben, entkommen.
- Offen (Messplan): Turbo gegen Parallelitaet (`turbo_mess.sh`: vordach allein / neben 2 und 4 Kopien, P-Bindung vs frei neben 8 E-Kern-Lasten; Takt + Temperatur)
  und Thread-Messung formsitz (`faden_mess.sh`) - nicht gelaufen, die Kette Lauf A hatte Vorrang. Teilraster/PyTorch3D: siehe Bericht.

## UEBERGABE 04.12.2026 19:25
Stand, laufender Lauf C2 (1204g), Zweige integration-1204b + auto-schleife (nicht in main), naechste Schritte: siehe `.claude/UEBERGABE.md`.

## UEBERGABE 05.12.2026 09:58
Stand siehe `.claude/UEBERGABE.md` (Motor Abweichungsfinder gemergt, Nacht ohne Modellgewinn wegen 7 Infrastruktur-Blockern, Integrations- und Nullkontroll-Agent laufen, Schleife gestoppt).

## UEBERGABE 06.12.2026 16:55
Stand und naechste Schritte: siehe `.claude/UEBERGABE.md` (Lauf main1206b Rueckschritte TOR96-98 erklaert/behoben in int-integration-1206c, Phantom-Koepfe KET101, Agenten TOR100/KET103 laufen).
