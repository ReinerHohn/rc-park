# Übergabe 29.11.2026 11:20
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Vorher Skill `sitzungsbeginn`. Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl.

## Auftrag
- `/spec build modelle/SPEC_H0_TEIL_FUER_TEIL.md` (14 Anforderungen R1–R14, Beleg-Buch `modelle/PROOF_H0_TEIL_FUER_TEIL.md`, je Schritt 3 Beweisrunden).
- Nutzer 29.11.: „Ich muss jetzt endlich mal zum Ziel kommen, und zwar heute." → heute EIN voller Kettenlauf mit allem, was belegt besser ist, danach 3D-HTML neben V3.
- Nutzer: „Ich habe doch dieses Verkehrsschild, da müsst ihr doch den Maßstab direkt messen können." / zu Runpod: „Ja," (Pod für die 40 neuen Fotos) / Gebäudemaß (O3): „Beides" (veröffentlichtes Maß + Vor-Ort, Vor-Ort gewinnt).
- OBERSTE REGEL: Gestalt nur aus Fotokanten; Wolke/LoD2/DOM1 nur Lage-Veto, Höhe, Gegenprobe.

## Erledigt und geprüft
- R1 belegt (3 Runden): 12/12 Bauteile teilbar auf `/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261129_032940`; Guard verweigert rc 2 (Gegenprobe).
- `bauteil_schleife`: Familie zeltdach_ueberstand mit Zonen dachflaeche+traufe (d620b5686). `quellen_waechter`: Ordner als Argument, „nichts geprüft" = rc 3 (412851a52); Ausgangswert 9 rot (nicht 5).
- Schnelltest-Ursache behoben: 3 Viewer-Konstanten im Schwellen-Register (06bd36c00). Voller Schnelltest auf main danach NICHT gefahren (ungeprüft).
- Gemergt nach main: a48b14 Bestand-Zone Tür f04 (6dd50e3f7, Freigabe Nutzer 26.11.), a9f58 lose Teile (5f20e866c; Abnahme-Log: 1 Körper, wasserdicht, Fahnen 0, aber rc 3 wegen Höhen-Tor).
- Neues Werkzeug `tools/normteil_massstab.py` + Test (Verkehrszeichen 267 als Gebäudemaß), im Schnelltest, Schwellen registriert.
- 40 Originalfotos des Nutzers mit GPS: `/media/oem/rcdaten/schwabentor_fotos_nutzer_20261129/original/` (IMG_20261129_100204..102339). Standpunkt-Prüfung: nur SP 6 strikt erfüllt, SP 1 (8 m) und 5 (13 m) nahe; Prüf-Toleranz zu eng für Handy-GPS.
- Skill `/spec` hat Modus `verify` (claude-mds 6a82870). Neue Skill-Gruppe `~/git/claude-mds/claude/skills-3d-erzeugung/`: 3d-agent-abnahme, 3d-teilbau-runde, 3d-foto-eingang, 3d-zweig-einpflegen (e1529d8); in CLAUDE.md + Vorlage verankert. Im Einsatz noch nicht erprobt.
- Runpod gelesen 11:18: Guthaben 33,34 USD (vor Pod-Start).

## Stand 29.11. 13:45 (ersetzt 12:05)
- NUTZER heute: D8 VOLLAUTOMATISCH, kein V3-Mischmodell; festgefahren = Bild + EINE Frage (passt / passt nicht / mach mal so). "Vollgas, Zeit ist das Allerwichtigste." Sandstein-Rahmung: "was den Realismus erhöht" -> Bauart je Öffnung aus der Messung (bündig + gravierte Malkanten, erhaben nur bei belegtem Vorstand). Fensterbild-Richtung (fugen_f01.jpg): "passt".
- KETTE `kette-schwabentor-main-1129b` läuft seit 12:17 (Log /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main-1129b.log), Ende ~15:00. Inhalt: Dach-Merge e221024aa, 36 neue Fotos (zusatz_20261129_pod). NICHT drin: Grundkörper, Fenster, Störmaske. MEIN FEHLER: ohne JOB_GPU_MB gestartet -> RCPARK_GPU_MB=0 -> Parallel-Schalter fällt still auf sequentiell. Lokal sonst KEIN Rechenjob.
- NACH DER KETTE (ein lokaler Job zur Zeit): 1) neben_*.jpg neben Bestand + seiten.jpg ansehen, beide + 3D-HTML (`tools/viewer_staende.py --stand ...`) an Nutzer, Fehlerliste zuerst; rc-3-Tor der ersten Bau-Stufe im Audit nachlesen. 2) einfrieren (`bauteil_schleife.py einfrieren`), Nutzung der Zusatzfotos zählen (f02 gegen abdeckung 0,395). 3) voller `bash tools/schnelltest.sh`. 4) Fenster-Teilbau r7, Grundkörper-Vergleich, Merges.
- ZWEIGE, alle ungemergt, alle brauchen vollen Schnelltest auf main:
  - Störmaske `worktree-agent-a5fc0e342193e0671` (c88a65000): Kettenstufe + Messung + Sweep + foto_diff + Wandbild; kahles Geäst über Himmelsanteil; Bilder geprüft (153459, 217 Wandbild frei). Offen: feine Äste vor Wand, SegFormer-Gewichte lokal laden (Befehl im Agentenbericht; Lizenz NC -> nur Test), regression.py.
  - Beschleunigung + Merker `worktree-agent-a04009bb382a4adf2` (497e98016): w00_fein-Ablage je Schlüssel, Parallel-Warnung + Buchungsvorschlag, Drähte-Cache, Ebenen-Breite, `kette_grenze.py` (Urteil 1129a: NICHT BEWIESEN, Spur fehlt), `stufen_ort.py` + modelle/stufen_ort.json. Beweisläufe 1129c (alle Schalter + Spur) und 1129d (seriell) vom SELBEN Startstand, Befehle im Agentenbericht/Logbuch modelle/LOGBUCH_KETTE_LAUFZEIT_2026-11-29.md – für die Nacht.
  - Fenster `worktree-agent-a71eb4e057be7a9fd` (3d255f921): 9fe32a880 zurückgenommen; Tiefenbeleg gegen L-Arm; Laibung aus Schrägfotos (f01 0,21 m aus 1 Seite); Bauart auto (alle 5 bündig, auch Tür f04 -> Bild prüfen); Fugen je Einzelfoto (f01 6 Fugen, Keilsteine nur Schlussstein); Zonenzuordnung über Kasten. NICHTS gebaut/gemessen: Teilbau `bash tools/job_start.sh teilbau-rb-a71-r7 /media/oem/rcdaten/tmp/agent_fenster_1129/teilbau_r7.log tools/py tools/bauteil_schleife.py lauf schwabentor-1122 rundbogenfenster --stand <NEUER STAND>` aus dem Worktree, dann Pod-Messung ohne/mit Störmaske, Bild Foto | V3 | Stand | neu.
  - Grundkörper `worktree-agent-a8a6143ac0aa2ecd0` (17790b97f): F1 alt/neu im Mittel gleich (0,541), Gesims West/Nord schlechter; Ursache West belegt (Wand 1,0° gedreht, 10σ; Teile saßen auf LoD2-paralleler Ebene) -> Generator setzt Linien/Relief/Fenster auf Fotowand, Ecken-Zonen gebaut. Vergleich: `bash tools/job_start.sh gk1129cmp …/cmp.log bash /media/oem/rcdaten/tmp/agent_grundkoerper_1129/skripte/vergleich_neu.sh <stand> …/cmp`, Messung am Pod.
- POD-MESSPLATZ `s40p33k6n8cntr` (0,89 USD/h, seit 11:44, löscht sich 18:20 per Timer `rcpark-podmess-ende`, Grenze 6 USD): /media/oem/rcdaten/tmp/pod_mess_1129/LIESMICH.md, `pod_messen.sh`. Eichprobe bitgleich. Agent a74dfba8 macht Früh-Abgleich + Machbarkeit Teilbau auf Pod. UPLOAD: WLAN ist NICHT der Engpass (130 Mbit/s); 1 Strom 1,2-1,7 MB/s, 6 Ströme 2,8-3,0 MB/s -> parallele Ströme. Über Nacht weiterlaufen nur nach Nutzer-Ja (+~10 USD).
- BEFUNDE: Messung fenster_f01 wertete Baumfotos (od_03); F1 belohnte falsche Lochkante auf Farbfuge (Bild schlägt Zahl); "fenster_f03" = verschiedene Fenster in zwei Werkzeugen; Rahmen der K-Dateien kippt zwischen zwei Werten (Fotowahl nicht deterministisch – offen, nachgehen); Martinstor-Regression auf main 9 Dateien abweichend (unbelegt: aaff74e27).
- R2 Maßstab OFFEN: Schild k 0,9697 ± 0,0093 (2 Serien) gegen Dach-Befund (Wolkendach nur +0,12..0,36 m über Laser). Keine Korrektur. Entscheidet Vor-Ort-Maß Durchfahrt.
- OFFEN beim Nutzer: 19 gemergte Worktrees entfernen (Root 2,2 GB frei, 4x gefragt); 2 verwaiste `modelle/_dv_schwabentor-1122_*`-Ordner löschen; Pod über Nacht.

## Entscheidungen des Nutzers
- ✓ O3 „Beides"; ✓ Pod für die 40 Fotos („Ja,"); ✓ `verify` in /spec („Ja."); ✓ vier 3d-Skills in claude-mds mit Unterordner.
- ? Maß der Tordurchfahrt vor Ort (Zollstock/Laser, auf den cm) – entscheidet Maßstab; wichtigste offene Messung.
- ? Belegdatei `quellen_waechter.json` im eingefrorenen Stand wurde vom Grundkörper-Agenten neu geschrieben (laut Agent nur Zeitfeld) – zurücksetzen ja/nein.
- ? 16+ aufräumbare Worktrees (Schnelltest zählt sie als Fehler) – nur nach „Ja". ? Hook, der Agentenaufträge ohne Skill-Namen blockiert. ? Quellen-Tor „streng".

## Fehler und Lehren dieser Sitzung
- FEHLMELDUNG zurückgenommen: „Maßstab am Schild geeicht, k 0,987, kein Maßstabsfehler" war falsch (Halb-Ellipsen, 2 Serien statt 16 Kameras). Saubere Kameras: k ~0,964–0,968, nahe Laser 0,9692; Messung ±3 % unsicher. R2 OFFEN, zwei Hypothesen (Rahmen ~3 % zu groß / Dachform). Beleg-Buch „R2 Nachtrag".
- Nachweisbefehl kann leer grün sein (Wächter „0 Einträge") → jetzt rc 3; Lehre steckt in `/spec verify`.
- Fehlalarme von mir: „unbekannter Schreiber bestand.json" (war mein abgebrochener Merge), KeyError-Zeile aus altem Lauf im Sammelbericht.
- Merge über `git stash pop` zerschoss bestand.json kurz (repariert) → Skill `3d-zweig-einpflegen` Punkt 2.
- Rotfilter traf den Sandstein (2 Läufe ins Zeitlimit) – erst an 1 Foto Farbwerte messen, dann über alle laufen lassen.
- Wissensbaum-Zeile zu diesen Lehren: `Doku/projekt/lage-seiten/ausrichtung.md` (29.11.).

## Wichtige Pfade und Befehle
- Schild: `tools/py tools/normteil_massstab.py modelle/schwabentor-1122/objekt.json --fotos /media/oem/scan/rc-park_daten/schwabentor-1122/fotos --nah <nahfotos>`; Nahfotos `/media/oem/rcdaten/tmp/schild_massstab_1129/neu/`.
- Fotoauftrag `modelle/schwabentor-1122/audit/foto_auftrag.{png,md,json}`; Lageskizze Soll/Ist `/media/oem/rcdaten/tmp/schild_massstab_1129/standpunkte_gegen_fotos.png`.
- Handy per USB: `gio mount "mtp://Unisoc_Unisoc_Phone_324452041248/"`, Fotos unter `…/DCIM/Camera/`.
- Höhen-Tor Stand 1129a: Modell − Laser +1,25 m, k 0,9692 (`audit/hoehe_gegen_dom1.json`).

## Vorsicht
- Pod kostet 0,89 USD/h, bis er gelöscht ist. Nur den Pod `c74a9c7x4s5hju` dieser Sitzung löschen, nichts anderes.
- Nie zwei Rechenjobs zugleich (15 GB RAM); gerade laufen schon zwei Agenten-Jobs.
- Eingefrorene Stände nur lesen. Arbeitsbaum main hat ~3900 uncommittete Kettenausgaben: nie `git add -A`, nie `git stash` ohne Pfad.
- Kein Merge ohne Bild-Abnahme und grüne Tests; Rückschritt nie mergen. Zugangsdaten nur in `~/.runpod/`.
