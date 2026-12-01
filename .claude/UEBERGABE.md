# Übergabe 01.12.2026 13:10
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Vorher Skill `sitzungsbeginn`. Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl. Nutzer ist sehr genervt von Wartezeit („Zeit ist alles").

## Auftrag
- Hauptziel unverändert: Kette baut Schwabentor automatisch mind. so gut wie V3 (`modelle/PLAN_HANDMODELL_IN_KETTE.md`), Gestalt nur aus Fotokanten.
- Nutzer 01.12.: „alles reinmergen", „Planer + Fließband + Vektorisierung + GPU in die Kette", „Gib Vollgas", „Run-Pod immer, wo es Zeit spart", „Ja, messe bitte alles, was geht, damit ich den Sweet Spot haben kann. Also RAM-Begrenzung, Temperaturbegrenzung und so weiter.", „Dann startet 1.2.0.1c. Endlich!"
- Heute entschieden: Phantombauteile aus dem Bestand streichen („Ja, bitte Phantombauteile streichen"); Kurzkette-Stand reparieren statt Notausstieg.

## Erledigt und geprüft
- `integ-1201` in `main` gemergt und gepusht (Merge fc531c5aa; danach Commits bis c7f4427c0 + Merge des Stand-Fix c8d67e452). Schnelltest-Lauf 4: 1 Fehler (Temp-Reste) -> Ursache `tests/test_linien_bestandsschutz.py` (mkdtemp ohne Aufräumen), auf `temp_ordner` umgestellt, Test 18/18 grün. VOLLER Schnelltest danach NICHT wiederholt (ungeprüft).
- Bestand Schwabentor: `linie_band` f01 Süd (z 15,81–16,43) und `linie_verdachung` f00 Nord (z 11,75–12,05) gestrichen (Phantome, Beweisbilder `modelle/schwabentor-1122/bestand/beweis_*_phantom_1201.jpg`; Vorher-Stand `/media/oem/rcdaten/tmp/bauteile_vor_streichung_0112.json`, Eintrag `gestrichen` in bauteile.json). TOR39 in `befunde_status.json` als widerlegt. Tests Herkunft/linien_bauteile/Bestandsschutz grün.
- Stand-Schliessung: `tools/stand_huelle.py` (`ist_erzeugt`: Bilder in `audit*`/`abweichungen*` sind keine Fotos) -> Stand `stand_20261201_050348` gilt als geschlossen (`bauteil_schleife.py pruefen`). 68 Anzeigebilder des alten Laufs verloren (keine Bau-Eingaben).
- RAM-Messlauf: `tools/auslastung_messen.py` schreibt PSI/Swap; `tools/ram_messlauf.py` + `tools/test_ram_messlauf.py` (im Schnelltest) – Commit c7f4427c0.
- Doku `Doku/projekt/betrieb/hardware-ram.md` (RAM 2×8 GB DDR5-5600, Max 64 GB lt. Firmware, Preise, Kernel/BIOS-Stand).
- Zweige gesichert (`tools/zweige_sichern.sh`, 3 Zweige nach origin/sicherung-zweige/…).

## Läuft gerade
- Kurzkette `rcpark-kurzkette-1201o` (gestartet 12:50, Log `/media/oem/rcdaten/rc-park_tmp/logs/kurzkette-1201o.log`, Arbeitsordner `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261201_125012`). Prüfbefehl: `grep -a "KURZKETTE \(GRUEN\|ROT\|VERWEIGERT\)\|JOB_ENDE" <Log>`. Bei GRUEN sofort Kette 1201c starten (siehe Nächste Schritte). Zwei frühere Kurzketten (1201m, 1201n) wurden vom OOM-Killer beendet (Generator-Bau 6,9–9,3 GB).
- Agent RunPod `a1250ec9ee648f9a4`: Dreiervergleich mit echten 1201b-Daten + Bitgleich-Beweis Generator (`/media/oem/rcdaten/tmp/beweis_1201_laufzeit.sh`, Zweig `worktree-agent-ac78d1d7fe92250cd` Commits 0f529a5d2/6c720ec78); Preis/Guthaben vorher melden, Pod danach löschen (`list-pods`). Ergebnis noch offen.
- Dauerdienste (nicht melden): editordraht, platz_waechter, gpuwache.
- Zustand System: zswap AUS (Nutzer 12:51 per sudo, nur bis Neustart), Swap 16/16 GB voll, RAM knapp (Generator 9,3 GB), 0 OOM seit 12:50.

## Nächste Schritte
1. Kurzkette prüfen. GRUEN -> Kette 1201c starten: `JOB_RAM_MB=11000 JOB_CPU=alle RCPARK_GPU_MB=6500 RCPARK_PLANER=0 bash tools/job_start.sh kette-schwabentor-main-1201c <Log> /media/oem/scan/venv-seg/bin/python -u -I tools/gesamtkette.py schwab_auto --ziel schwabentor-1122 --ab bauen --dicht-stufe schnell` (Umgebung wie 1130b/1201b: `RCPARK_BESTAND_EINZELN=1 RCPARK_DRAEHTE_CACHE=1 RCPARK_EBENEN_BREITE=2`; Skill `langer-job`; Befehl von 1201b NICHT im Log – aus `tools/kette_probe_ns.sh` Z. 50–52 abgeleitet, vor Start gegen Schwabentor-Arbeitsordner prüfen). ROT -> Ursache beheben, Notausstieg `RCPARK_KURZKETTE_NOTAUS` nur mit Wort des Nutzers.
2. Sampler-Erweiterung einspielen (liegt im Scratchpad, NICHT im Repo, weil Kurzkette „Codestand unverändert" verlangt): `.../scratchpad/sampler_patch.py` (hardware_werte: Temp, Takt, Drosselzähler, RAPL-Watt, Lüfter, NVMe/GPU, PSI cpu/io), `sweet_spot.py` -> `tools/sweet_spot.py`, `test_sweet_spot.py` -> `tools/test_sweet_spot.py` + Schnelltest-Eintrag. Scratchpad: `/tmp/claude-29999/-home-oem-git-rc-park/e6c33634-590b-4375-8aab-1298106fde66/scratchpad/` (flüchtig; sonst neu schreiben). Idealerweise VOR dem Start von 1201c (neuer Commit -> neue Kurzkette nötig!) – sonst erst für 1201d; Nutzer will „alles messen".
3. Nach 1201c: ZUERST `audit/neben_*.jpg` neben `bestand/neben_details__2026-11-24_0750.jpg`, dem Nutzer beide zeigen, dann Zahlen. `python3 -I tools/ram_messlauf.py <auslastung/kette-schwabentor-main-1201c.jsonl>` -> Gewinn 32 GB zwischen full- und some-Minuten. Bestand-Tor rot = Rückschritt nicht mergen.
4. zswap-Fallback dauerhaft machen (nach Beleg durch 1201o/1201c): `tools/system_einstellungen.sh` (Soll zswap aus, Swappiness), Warnung im Sitzungsbeginn, Doku in `hardware-ram.md`; dauerhaft per `/etc/tmpfiles.d` oder Kernel-Option nur mit sudo des Nutzers.
5. Generator-Zweig `worktree-agent-ac78d1d7fe92250cd` erst mergen, wenn Bitgleich-Beweis (RunPod-Agent) STL-sha1 A=B=C zeigt.
6. Verdachung f00 z 9,24–9,46 (Phantomverdacht, ungeprüft); BL1–BL19 Entscheidungen; Vordach rechts 1,33 m zu kurz; Gesims f00 Bestand 0,92 vs 0,24 (Neu-Baseline braucht Nutzerfreigabe); Quellenwächter 95 rot, Tür f04.

## Entscheidungen des Nutzers
- ✓ Phantombauteile streichen; ✓ Stand reparieren; ✓ „messe alles" (RAM, Temperatur, Leistung).
- ? RAM kaufen: Nutzer neigt dazu („Da muss ich doch einen RAM kaufen"), wartet evtl. auf `ram_messlauf`. Empfehlung: 2×16 GB ca. 550–600 € (Marktpreis hoch), 64 GB sicherer; alte 2×8 GB bringen vermutlich 30–40 € (Schätzung, unsicher; Modulnummer per `sudo dmidecode -t memory`).
- ? Notausstieg Kurzkette: Nutzer hat nicht ausdrücklich zugestimmt.

## Fehler und Lehren dieser Sitzung
- Zeit-Versprechen 100 min war falsch; 1201c realistisch 130–145 min (Schätzung, ungemessen).
- Kurzkette brauchte mehrere Anläufe: Stand unvollständig (Aussenverweise), dann 2× OOM durch zswap-writeback-Fehler (`kswapd0 page allocation failure`, `zswap_writeback_entry`) trotz freiem Swap -> zswap aus. Ob das hilft: ungemessen.
- `git add -u modelle tools Doku` stagte >1-MB-Binärdateien (Hook blockierte) – immer nur benannte Dateien adden.
- Einmal falsch gedeutet, dass Kurzkette „läuft" – sie war ohne Prozess gestorben (nie nur Log lesen, Prozess prüfen).
- Lehre zum Messen: PSI zeigt Wartezeit, nicht den möglichen Parallelitätsgewinn -> Bereich statt Zahl.
- Wissensbaum: Versucht-Zeilen in `Doku/projekt/kanten-messen/foto-tore.md`, `pipeline/validierung.md`, `betrieb.md`; Memory: keine neue Nutzerregel dazugekommen.

## Wichtige Pfade und Befehle
- Logs: `/media/oem/rcdaten/rc-park_tmp/logs/` (kurzkette-*, kette-schwabentor-main-*); Auslastung `/media/oem/scan/rc-park_daten/schwabentor-1122/auslastung/*.jsonl`.
- Stand: `/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261201_050348` (geschlossen); älterer `stand_20261130_175459` offen.
- Befunde: `python3 -I tools/befund_status.py liste`. RunPod-Guthaben vorher 14,29 USD, Volume ghhv7k1089 (EU-RO-1).

## Vorsicht
- NICHT `tools/` ändern/committen, solange eine Kurzkette läuft (rot wegen Codestand).
- Nie `pkill/pgrep -f` mit eigenem Muster; max 3 Agenten + 1 Kette; kein taskset auf E-Kerne ohne Kette (Hook).
- Hauptverzeichnis `/home/oem/git/rc-park` hat ~4000 uncommittete Kettenausgaben (nicht anfassen, nie `git add -A`); `.claude/settings.json` und `Doku/projekt/pipeline/methodik.md` sind schon vor der Sitzung geändert (nicht von mir).
- zswap-Zustand verliert sich beim Neustart.
