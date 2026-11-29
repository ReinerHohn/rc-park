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

## Läuft gerade
- Pod `c74a9c7x4s5hju` „rcpark-fotos1129", RTX 4090, 0,89 USD/h, EU-RO-1, seit 11:06 Ortszeit (list-pods). Pod-Agent ae82619ac49c1b1cb ordnet die 40 Fotos ein; Grenze 6 USD / 3 h; MUSS am Ende gelöscht sein → `list-pods` prüfen, Ergebnisse unter `/media/oem/rcdaten/tmp/pod_fotos_1129/`.
- Dach-Agent a2cef06daf7a20cc1 (Zweig worktree-agent-a2cef06…, Daten `/media/oem/rcdaten/tmp/agent_dach_1129/`), Job `rcpark-dach1129mess`. Frist 12:00. Soll „Maßstab ~3 % zu groß" gegen „Dachform" trennen.
- Fenster-Agent a71eb4e057be7a9fd (Zweig worktree-agent-a71eb4e…), Job `rcpark-teilbau-rb-a71-vk1` (A/B VORDERKANTE). Frist 12:00. Offen: Widerspruch f03 (Detailbild bytegleich bei F1 0,156→0,516), Gewände-Klecks.
- Grundkörper-Agent a8a6143ac0aa2ecd0 (Zweig worktree-agent-a8a6143…, Commits 89a4bcb72 + Merge main): Code/Tests grün, Wächter 134/8 rot ohne Grundriss-Zeile; FEHLT Foto-F1 je Zone → Frist 12:30, sonst erst Abendlauf. Bild `/media/oem/rcdaten/tmp/agent_grundkoerper_1129/grundriss_alt_neu.jpg`.
- Schild-Neulauf (korrigiertes Werkzeug): Ergebnis `/media/oem/rcdaten/tmp/schild_massstab_1129/normteil_massstab_v2.json`, Log `lauf3.log` (Prüfen: `tail -2 lauf3.log`).
- Berichte der Agenten kommen als Nachricht in die Sitzung; Prüfbefehl Jobs: `systemctl --user list-units 'rcpark-*' --no-legend`.

## Nächste Schritte
1. Schild-Neulauf lesen (`tail -2 /media/oem/rcdaten/tmp/schild_massstab_1129/lauf3.log`), Wert + Serien ins Beleg-Buch; rote Probe „Halb-Ellipse" in `tools/test_normteil_massstab.py` nachziehen.
2. Agentenberichte nach Skill `3d-agent-abnahme` prüfen (Log selbst lesen, Bild neben Bestand, md5 alt/neu), Annahme → `3d-zweig-einpflegen`.
3. Voller Lauf (nur EIN Rechenjob): `JOB_RAM_MB=… bash tools/job_start.sh kette-schwabentor-main-1129b /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main-1129b.log env PYTHONUNBUFFERED=1 RCPARK_BESTAND_EINZELN=1 /media/oem/scan/venv-seg/bin/python -I tools/gesamtkette.py schwab_auto --ziel schwabentor-1122 --ab bauen --dicht-stufe schnell` (Vorlauf 1129a: 146 min). Vorher Skill `selbstpruefung` + `langer-job`, Dummy-Test; nach 5 min erste Bau-Stufe + STL-Zeitstempel prüfen.
4. Nach dem Lauf: `audit/neben_*.jpg` neben Bestand ansehen, beide + 3D-HTML (`tools/viewer_staende.py`, V3 als Vergleich) an den Nutzer, Fehlerliste zuerst; neu einfrieren (`bauteil_schleife.py einfrieren`).
5. Pod-Bericht: Zusatzordner/einpassung.json anmelden (Skill `3d-foto-eingang` Schritt 6), Nutzung nach dem nächsten Lauf zählen; `list-pods` leer + `get-balance`.
6. Voller `bash tools/schnelltest.sh` auf main, sobald kein Rechenjob läuft.
7. Am Ende der Spec: `/spec verify modelle/SPEC_H0_TEIL_FUER_TEIL.md`. Skills 3d-pod-lauf, 3d-tagesziel, 3d-schnelltest-rot schreiben. Fotoauftrag: Soll-Punkte gegen begehbaren Grund prüfen, Toleranz auf GPS-Genauigkeit.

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
