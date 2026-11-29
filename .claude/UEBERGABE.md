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

## Stand 29.11. 16:10 (ersetzt 13:45)
- NUTZER heute: D8 VOLLAUTOMATISCH, kein V3-Mischmodell; festgefahren = Bild + EINE Frage (passt / passt nicht / mach mal so). "Vollgas, Zeit ist das Allerwichtigste." Gemergte Worktrees entfernen: JA (18 entfernt). Fensterbild-Richtung "passt".
- KETTE 1129b (12:17-15:21, 183 min): KEIN Fortschritt, NICHT eingefroren. 36 neue Fotos: nur 1 von 80 gewählt; Nordfenster links fehlte (Geschwister-Regel 0,550 > 0,547); Welle West-Traufe (Höhenangleich Nord +0,89 m); Parallelgruppe tor -> OOM (+24 min; 9,5 GB Bedarf > 8 GB VRAM); Konvergenz 0 besser/10 gleich; Bestand-Tor rot (Tür f04 0,73->0,57); Höhen-Tor +1,11 m. STL: /media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1129b_2026-11-29_1409.stl; 3D-HTML /media/oem/rcdaten/tmp/viewer_staende/schwabentor_staende.html (Bestand, V3, 1129a, 1129b). ARTIFACT (gleiche URL weiterpflegen, nach jedem neuen Stand neu veröffentlichen): https://claude.ai/artifact/Bfw6nd1S9EiMewhkRyA1fL
- AUF MAIN (gepusht, HEAD nach Traufe-Merge): Dach; Laufzeit+Merker+pfade.arbeitsordner (a04009bb); Störmaske (a5fc0e34); Kamerawahl nach Bedarf (afcfd31a); Nordfenster + Bauteil-Wächter (af83e5d3) + bestand/bauteile.json aus Stand 032940; Traufe-Guard (aa4e98a4). Voller Schnelltest 1129d: 1 Fehler (Kopfzeile, behoben) – der Traufe-Merge danach hatte NUR Einzeltests -> voller `bash tools/schnelltest.sh` nach Kette 1129c NACHHOLEN.
- KETTE `kette-schwabentor-main-1129c` läuft seit 16:00 (Log /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main-1129c.log, JOB_RAM_MB=11000 JOB_GPU_MB=6500, RCPARK_DRAEHTE_CACHE=1 RCPARK_EBENEN_BREITE=2, kein Parallel, keine Spur), Ende ~18:45 (Störmasken-Stufe rechnet ~1150 von 1338 Masken, ~33/min). DANACH: 1) seiten.jpg + neben_*.jpg neben Bestand ansehen, an Nutzer + 3D-HTML; 2) Ostwand f02 Abdeckung gegen 0,395 (seiten_luecken.json), foto_nutzung (LUECKEN-WAND), Bauteil-Wächter (audit/bauteil_waechter.json: fehlen Bauteile?), Traufe West gerade?, Bestand-Tor, laufzeit.json; 3) nur wenn nicht schlechter als 1129a: einfrieren; 4) voller Schnelltest.
- OFFENE ZWEIGE: Fenster `worktree-agent-a71eb4e057be7a9fd` – Teilbau r7 am Pod NICHT angenommen (f01 0,65->0,72 gut; f03 unten, f03_2, Tür f04 schlechter; bündige Rahmung unsichtbar). Runde 8 läuft: Ursachen + zwei Varianten am Pod (A bündig mit Rillen, B Mindestvorstand 0,35 mm), Bilder /media/oem/rcdaten/tmp/agent_fenster_1129/r8/wahl_*.jpg -> NUTZER WÄHLT (Frage gestellt: Rahmung leicht vortreten lassen ja/nein). Grundkörper `worktree-agent-a8a6143ac0aa2ecd0` (17790b97f): Westwand 1,0° gedreht (10σ), Ostwand ~40 cm gegen LoD2; Teile folgen jetzt der Fotowand, Ecken-Zonen; Vergleich alt/neu läuft am Pod (Pod-Agent a74dfba8, Ergebnis /media/oem/rcdaten/tmp/agent_grundkoerper_1129/cmp_pod/).
- LAUFENDE AGENTEN: af83e5d3 Runde 3 (Relief Nord Quaderraster auf Putz = Fotowahl kippt; Balken Süd/Nord 0,75 m Kappa gegen Sweep uneinig; Relief Süd); abc730f5 (Einfrieren liest Live-Daten + Rahmen-Stempel der K-Dateien kippt); a71eb4e Runde 8; a74dfba8 Pod.
- POD `s40p33k6n8cntr` (0,89 USD/h, seit 11:44, Nutzer 16:15: "Pod soll über 18:20 laufen" -> Timer `rcpark-podmess-ende2` löscht 30.11. 08:00, gesamt ~18 USD; Guthaben 16:00: 29,06 USD): Messplatz + TEILBAU geht (uhr 14,6 min; teilbau_pod.sh), LIESMICH /media/oem/rcdaten/tmp/pod_mess_1129/. Upload 4 Ströme 2,0-2,4 MB/s (Leitung ~23 Mbit/s hoch, 60 runter; WLAN nicht der Engpass). Über Nacht nur nach Nutzer-Ja. `list-pods`/`get-balance` am Ende prüfen.
- BEWEIS "Kette maximal schnell": NICHT erbracht. `tools/kette_grenze.py` braucht die Datei-Spur; Beweisläufe (einer mit RCPARK_STUFEN_SPUR=1 + Schaltern, einer seriell, vom SELBEN Startstand, `lauf_bitgleich.py --inhalt`) stehen aus – Logbuch modelle/LOGBUCH_KETTE_LAUFZEIT_2026-11-29.md. Merker: `python3 -I tools/stufen_ort.py bericht`.
- R2 Maßstab OFFEN (Schild k 0,970 ± 0,009 gegen Wolkendach +0,12 m am Laser). Keine Korrektur. Entscheidet Vor-Ort-Maß Durchfahrt.
- MEINE FEHLER HEUTE: "18 GB Worktrees auf Root" war falsch (Worktrees liegen auf rcdaten; Platzfresser waren /tmp/endmodell_zonen_* 2x2,45 GB, ausgelagert nach /media/oem/rcdaten/tmp/root_auslagerung_20261129/); "Parallel-Schalter fällt still zurück" war falsch; "f03/f03_2 schlagen V3" zurückgenommen (falsche Lochkante auf Farbfuge); "LAN-Kabel lohnt" falsch.
- OFFEN beim Nutzer: Rahmung Fenster vortreten lassen?; 2 verwaiste `modelle/_dv_schwabentor-1122_*`-Ordner löschen?; Pod über Nacht (+~10 USD)?; Maß der Durchfahrt.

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
