# Regelung: Hauptjob + Nebenjobs stabil nebeneinander (22.11.2026)

Auftrag (Nutzer 22.11.): "untersuche, ob man es doch irgendwie nicht sauber gegeneinander regeln kann, dass die nicht abstürzen,
sondern dass die sich halt ein bisschen einschränken, dass es stabil nebeneinander läuft."
Zweig `worktree-agent-a7cb464f361175467`, NICHT gemergt. Regeln in Skill `langer-job` bleiben, bis der Nutzer entscheidet.

## 1. Gemessen: Speicher je Kettenstufe
Quellen: journal "memory peak" aller rcpark-Dienste seit 15.11. (gelesen), Profil des laufenden Kettenlaufs 1122n ab 20:12 (tools/speicher_profil.py, 3-s-Takt, lesend).
- Ganze Kettenläufe (Dienst-Spitze): 1121m-1122a 1,7-2,3 GB; null-1122b/c/d 1,3-1,7 GB; 1122i 9,8 GB (+1,1 GB Swap); 1122n 10,06 GB. Fast alle Läufe
  brauchen also < 2,5 GB; nur zwei Läufe gingen auf ~10 GB. Die feste Buchung 11000 MiB deckt den Ausnahmefall für die ganze Laufzeit.
- 1122n je Stufe ab 20:12 (anon = Rechenspeicher der Stufe, cgroup = Dienst inkl. Seitencache): bauen_mit_* 2,8-3,1 GB anon (cgroup 4,4-4,7 GB),
  bauplan_koerper_schleife 2,8 GB, bauplan_abweichung/oeffnungen_wandbild 1,1-1,2 GB, seiten_luecken 1,2 GB, alle übrigen Bauplan-/Vorbau-Stufen < 0,5 GB.
- VRAM je Stufe (1122n): abnahme_nach_bauen 3074 MiB, seiten_luecken 1838 MiB, alle Bauplan-Stufen 0 (CPU). Gebucht waren 4000 MiB für den ganzen Lauf.
- Die 10-GB-Spitze lag VOR 20:12 (Stufen tore ... fenster_fein, 19:43-20:12). Kandidaten (UNGEPRÜFT, nicht je Stufe gemessen): fassaden_kette (602 s; wählt
  seine Breite selbst aus MemAvailable/RCPARK_RAM_MB: 2,6 GB je Wand + 5,3 GB je GPU-Feinplatz) und fenster_ortho_fein (fassade_ortho 1 cm, 6,1 GB am 20.11.).
- Ab jetzt misst die Kette JEDE Stufe selbst (Bericht `schritte[].speicher` = RSS der Stufe, cgroup-Spitze per memory.peak je Dateideskriptor, VRAM der
  Stufenprozesse) und lernt den Bedarf je Stufenfamilie in `/media/oem/scan/rc-park_daten/.ram_bedarf.json` (letzte 5 Spitzen).
- Nebenbefund: Kette 1122n zeigte allein bis 42 % memory-PSI ("full") bei 10 GB freiem RAM - PSI ist hier kein Mangelsignal (vermutlich Seitencache/THP-Verdichtung).

## 2. Was technisch geht (ohne sudo, user@29999.service)
- Delegierte Controller: `cpu memory pids` (kein io, kein cpuset). Freezer (cgroup.freeze) ist Kern von cgroup v2 und geht immer.
- Geht: MemoryHigh, MemoryMax, MemorySwapMax, MemoryMin/Low setzen; `systemctl --user set-property --runtime`, `freeze`/`thaw`; die cgroup-Dateien
  memory.high, memory.reclaim, cgroup.freeze der eigenen Units sind für oem beschreibbar (geprüft). memory.reclaim auf einen eingefrorenen Dienst lagert ihn aus
  (Test: 261 -> 25 MiB belegt, 238 MiB im Swap) - freeze allein gibt keinen RAM frei, freeze + reclaim schon.
- OOMScoreAdjust: positiv geht (900 geprüft), negativ wird STILL ignoriert (Unit mit -100 lief mit 100 = Wert des User-Managers). Hauptjob bleibt bei 100.
- MemoryLow/MemoryMin für den Hauptjob: wirkungslos gegen System-Reclaim, weil alle Vorfahren (user.slice, user-29999.slice, user@, app.slice) memory.low = 0
  haben und der wirksame Schutz durch die Vorfahren gedeckelt ist (memory_recursiveprot hebt den Deckel nicht). Setzen bräuchte sudo (user.slice). -> nicht verwendet.
- systemd-oomd/ManagedOOMPreference: oomd inaktiv -> nutzlos. IOWeight: kein io-Controller -> nutzlos.
- dmem-Controller (GPU-Speicher) ist im Kernel, aber der NVIDIA-Treiber meldet nichts (dmem.capacity leer) -> VRAM bleibt nur per Buchung + torch-Deckel steuerbar.
- Swap: 16 GB Datei auf /media/oem/scan (NVMe), swappiness 60, zswap AN (zstd, 25 %), MGLRU an. Die 7 GB Swap gehören fast ganz der Arbeitsfläche
  (Terminal-Sitzungen mit Claude, Firefox, gnome ~4,5 GB) und 1,47 GB alten /dev/shm-Dateien `rcpark_netz_*` vom 6.-8.11. (tools/param_suche.py räumt nicht auf).
  zram ist NICHT nötig (zswap macht dasselbe vor der Swapdatei). Vorschlag Nutzer (sudo): `sudo sysctl vm.page-cluster=0` (NVMe/zswap: kein 8-Seiten-Vorlesen).

## 3. Gebaut (Zweig, alles hinter Schaltern oder nur bei JOB_KLASSE=neben aktiv)
- `tools/job_start.sh`: `JOB_KLASSE=haupt|neben` (gesamtkette = haupt). Nebenjob: eigene Buchungsdatei `.ram_buchung_neben` (Hauptbuchungen sehen sie nicht -> Haupt
  hat Vorrang), Start bis Grenze + Swap-Anteil (min(6000, halber SwapFree)), MemoryHigh = JOB_RAM_MB, MemoryMax = 2 x JOB_RAM_MB, MemorySwapMax, OOMScoreAdjust 900,
  OOMPolicy=continue, CPUWeight <= 100, Hülle `tools/neben_lauf.sh`, Dienst `rcpark-NAME-bremse`.
- `tools/neben_bremse.py` (endet mit dem Nebenjob, kein Cron): FREI -> ENG (memory.high senken: Kernel lagert sofort aus) -> HALT (freeze + memory.reclaim)
  -> RAUS (nur wenn Swap fast voll: Prozessgruppe des Nebenjobs beenden). Rückweg je 10 s frei eine Stufe. Schwellen MemAvailable 2000/1000/3500 MiB, SwapFree 1500.
- `tools/neben_lauf.sh`: Ende durch Bremse oder Kernel-OOM in der eigenen cgroup -> rc 75 + Zeile `NEBEN_VERDRAENGT`; mit `JOB_NEBEN_NEUSTART=n` Neustart, sobald frei.
- `tools/gesamtkette.py` (mit `RCPARK_RAM_JE_STUFE=1`, Zweig ram-je-stufe-1120 eingearbeitet): Buchung je Stufe aus gelerntem Bedarf (sonst Tabelle),
  NACHBUCHEN, wenn eine Stufe über ihre Buchung wächst (statt Abbruch; MemoryHigh bleibt die Obergrenze). `RCPARK_GPU_JE_STUFE=1`: Stufen ohne VRAM in >= 2 Läufen
  geben die GPU-Buchung frei. `tools/fassaden_kette.py` wählt seine Breite dann aus der Buchung und bucht sie.
- `tools/gpu_grenze.py`: `torch_deckel(torch)` = set_per_process_memory_fraction aus RCPARK_GPU_MB; `oom_kleiner()` = bei CUDA-OOM kleiner wiederholen.
  Am echten torch geprüft (900 MiB bei 600 MiB Budget -> OOM im EIGENEN Prozess). Noch in KEINES der Kettenwerkzeuge eingebaut (siehe 5).
- `tools/speicher_profil.py`: Profil eines laufenden Dienstes lesend mitschreiben + je Kettenstufe auswerten.

## 4. Beweis mit synthetischer Last (tools/versuche/nebeneinander_beweis.sh)
Grosse Szenarien A (9+6 GB), B (9->12 + 4 GB), CA/CB: NICHT gelaufen - rcpark-durchblick-* (Südseite, Vorrang) lief den ganzen Abend; Koordinator: nur 2+2 GB.
Kleinversuche 22.11. 20:40-20:50 (Zufallsinhalt, nicht verdichtbar; Rechnergrenze für die Buchung per JOB_RAM_LIMIT_MB=4000 auf "kleinen Rechner" gesetzt,
echter RAM hatte 9 GB frei - die Verdrängung kommt also aus der BUCHUNG, nicht aus echtem Mangel):
- k_allein_h: Hauptjob 2 GB, wächst nach 40 s auf 3 GB, 120 Runden: 78,9 s.
- kB (neue Regelung): Haupt 2->3 GB bucht 2548 -> 3572 MiB nach (lastprobe --buchen wie die Kette je Stufe), Neben 2 GB: Haupt 79,2 s (+0,4 %, unbeeinträchtigt);
  Nebenjob von der Bremse erst auf 1452 MiB, nach dem Nachbuchen auf 428 MiB Arbeitsspeicher eingeengt, bis 1708 MiB ausgelagert, lief DURCH: 165 s statt ~105 s (+58 %),
  rc 0, kein Kill, 9 Bremse-Meldungen, nach Ende des Hauptjobs zurück auf FREI.
- kCB (heute, ohne Klassen/Bremse, Buchungssperre umgangen): Haupt 78,5 s, Neben 104,7 s, kein Eingriff - bei 9 GB echtem freiem RAM auch nicht nötig.
  Der Vergleich zeigt nur, dass die Regelung den Hauptjob nicht stört und den Nebenjob nach Buchung verdrängt; den Absturzfall von heute (Swap voll) kann ein
  sicherer Versuch nicht nachstellen.
- Mechanik einzeln geprüft (tools/test_neben_bremse.py, 300 MiB): HALT friert ein und lagert 238-298 MiB aus, Auftauen nach 10 s, RAUS -> rc 75 NEBEN_VERDRAENGT.
- Praxisbeleg Koordinator: Kette 1122n lief 20:10-20:29 stabil neben globalem Mapper (MemoryMax 5G) und schrittweisem Mapper - aber nur mit JOB_OHNE_RAM_SPERRE=1.

## 5. GPU: Werkzeuge der Kette OHNE eigenen VRAM-Deckel (gelesen, nicht gemessen)
dach_aus_fotos, dach_vermessen, fassade_parsing, fassade_tiefe, fehlteile_finden, foto_diff, foto_luecken_plan, kantenstufe, sfm_lod2_ausrichten, video_suchen,
wolke_grundriss_pruefen, pruefstand, global_mapper_konsens (colmap), druck_teilung; mit Deckel nur fassade_ortho, relief_aus_fotos_mono; OOM-Fang: handy_masken, tiefe_lokal.
Beobachtet 22.11. 20:30: tools/seiten_erkennen.py lief per `systemd-run --scope` (NICHT über job_start) mit 5,9 GB VRAM ungebucht neben der Buchung.
- tools/doppelgaenger_paare.py (aus seiten_erkennen): 5,86 GB VRAM bei gebuchten 2500 MiB (rcpark-durchblick-wz-1122, Meldung Koordinator). JETZT mit
  gpu_grenze.torch_deckel + OOM-Rueckfall je Paar 1024 -> 768 -> 512 px. Geprueft an 2 Paaren (Schwabentor eigen__004/007/008): ohne Budget p 0,47/0,49 bei 1024 px;
  mit RCPARK_GPU_MB=1200 beide Paare auf 512 px zurueckgefallen, p 0,45/0,27 - der Rueckfall AENDERT das Urteil, daher laute HINWEIS-Zeile. Richtige Abhilfe: Buchung 4500 (Docstring).

## 6. Regelvorschlag (Text für den Nutzer, ersetzt "nur EIN Kettenlauf, daneben rechnet nichts" erst nach seinem Ja)
1. Kette = Hauptjob (automatisch), bucht RAM/GPU je Stufe (`RCPARK_RAM_JE_STUFE=1`, `RCPARK_GPU_JE_STUFE=1`) und wächst per Nachbuchung - wird nie gebremst.
2. Alles daneben (Proben, Prüfstand, Agenten-Rechnungen) NUR mit `JOB_KLASSE=neben` über job_start.sh, nie per `systemd-run --scope`/nackt; JOB_RAM_MB = gemessener Bedarf.
3. Nebenjobs werden bei Speichermangel eingeengt, angehalten und ausgelagert; beendet nur bei vollem Swap (rc 75 `NEBEN_VERDRAENGT`, Neustart mit JOB_NEBEN_NEUSTART).
4. GPU ist hart: Nebenjobs warten an der VRAM-Buchung, torch-Werkzeuge halten RCPARK_GPU_MB per gpu_grenze.torch_deckel ein; Summe <= 7000 MiB bleibt.
5. Höchstens ein Hauptjob und zwei Nebenjobs; L-BETRIEB1 gilt weiter (keine Buchung von Hand senken - das macht die Kette je Stufe selbst).
