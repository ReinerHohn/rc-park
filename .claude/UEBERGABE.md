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

## Stand 29.11. 12:05 (ersetzt "Läuft gerade"/"Nächste Schritte" von 11:20)
- NUTZER 12:00 (Spec D8, Memory feedback-vollautomatisch-fragen-mit-bild): VOLLAUTOMATISCH, kein V3-Mischmodell; wo festgefahren: Bild zeigen + EINE Frage, Nutzer sagt passt / passt nicht / mach mal so.
- Schild (R2): Werkzeug 2x korrigiert (Konturpaar, robuste Nahfoto-Streuung, Proben F+G), Lauf 5: k 0,9697 +- 0,0093 "modell_zu_gross", 2 Serien 0,5803/0,5805 m. ABER Dach-Agent: Wolkendach nur +0,12..0,36 m über Laser -> Widerspruch, R2 OFFEN, KEINE Maßstabskorrektur im Lauf. Entscheidet: Vor-Ort-Maß Durchfahrt.
- Pod Fotos: gelöscht, 0,43 USD, 36/40 eingeordnet, `objekt.json zusatzfotos` 3. Zeile (e9a65bd08). Nutzung in der Formstufe NACH dem Lauf zählen (f02 gegen 0,395).
- Grundkörper-Agent a8a6143 (Zweig …a8a6143…, 97d7feb46): Job `rcpark-gk1129dv` rechnet Foto-F1 alt/neu (Log /media/oem/rcdaten/tmp/agent_grundkoerper_1129/dv.log), Frist 12:45. Dann Abnahme (Skill 3d-agent-abnahme).
- Fenster-Agent a71eb4e: NACHBESSERN; misst F1 vk0/vk1 erst nach gk-Job, klärt Bild-Widerspruch 085535; Frist 13:00. Tür-f04-Rückschritt ist ALT (schon im Stand: 0,81->0,61).
- Dach-Agent a2cef06: Teil-Fix Fuß+Knick (Dach 0,758->0,775, Traufe 0,665->0,681, je ~1 SE), Höhen-Tor bleibt +1,20 m. NACHBESSERN (main gemergt, Parallelisierung 71a13e1cf); Bericht steht aus -> dann 3d-zweig-einpflegen.
- Pod-MESSPLATZ (Agent a74dfba8, Dateien /media/oem/rcdaten/tmp/pod_mess_1129/, Timer `rcpark-podmess-ende`): Eichprobe = Dach-Messung auf +-0,005 nachrechnen; danach Störmasken 71 Fotos + Fenster f01/f03 ohne/mit Maske. Grenze 6 USD, bis 19:00. `list-pods` + `get-balance` prüfen; Pod am Ende löschen, wenn nicht mehr gebraucht.
- BEFUND Baumfotos: fenster_f01 wertet Laub/Geäst (od_03 F1 0,94 = Baum, als Bestfoto gezeigt). Störmaske (`tools/foto_stoermaske.py`) existiert, war nie in Kette/Dreiervergleich/Sweep verdrahtet. Agent a5fc0e34 (Worktree, opus) baut Kettenstufe + Messung + Formstufe; nur Code, Zwischenbericht nach 75 min.
- 3D-HTML: /media/oem/rcdaten/tmp/viewer_staende/schwabentor_staende.html (Bestand, V3, 1129a, Grundkörper-Agent ungeprüft) – dem Nutzer geschickt.

## Nächste Schritte
1. Berichte abnehmen (Dach, Grundkörper, Fenster), nur Belegtes nach main (Schnelltest auf main, Push).
2. Voller Lauf, sobald KEIN lokaler Rechenjob läuft (geplant ~13:00): `JOB_RAM_MB=11000 JOB_GPU_MB=… bash tools/job_start.sh kette-schwabentor-main-1129b /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main-1129b.log env PYTHONUNBUFFERED=1 RCPARK_BESTAND_EINZELN=1 /media/oem/scan/venv-seg/bin/python -I tools/gesamtkette.py schwab_auto --ziel schwabentor-1122 --ab bauen --dicht-stufe schnell` (1129a: 146 min; Buchung am Log 1129a nachsehen, nicht blind kopieren). Skills selbstpruefung + langer-job; nach 5 min erste Bau-Stufe + STL-Zeitstempel.
3. Nach dem Lauf: neben_*.jpg neben Bestand, beide + 3D-HTML an den Nutzer, Fehlerliste zuerst; einfrieren; Nutzung der Zusatzfotos zählen.
4. Fensterzahlen erst mit Störmaske belastbar. Festgefahren -> Bild + Frage an den Nutzer (D8).
5. Voller Schnelltest auf main; am Ende `/spec verify`.
- OFFEN beim Nutzer (3x gefragt, keine Antwort): 19 gemergte saubere Worktrees entfernen? Root nur 2,2 GB frei.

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
