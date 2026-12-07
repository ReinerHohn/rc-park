---
name: sammel-kurzkette
description: RC-Park - mehrere abgenommene Agentenzweige in EINEM Integrations-Worktree zusammenfuehren und gemeinsam per Kurzkette pruefen (statt je Fix ein voller Lauf). Verwenden bei "Fixes sammeln", "Sammel-Kurzkette", "Zweige gemeinsam pruefen", vor dem naechtlichen vollen Lauf. Aufruf: "/sammel-kurzkette <zweig> [<zweig> ...]".
---
Anlass: Nutzer 06.12.2026 "einzelne Sachen fixen, komplette Ketten laufen lassen ... das geht alles viel zu lange" -> Fixes sammeln, gemeinsam per
Kurzkette pruefen, voller Lauf nur nachts (Memory feedback-zyklus-zu-lang-sammeln). Bisher von Hand, Stufenliste aus der Uebergabe abgeschrieben;
07.12.: Kurzkette eines Zweigs OHNE fenster_ortho/_fein prueft fassade_fein nicht -> Fenster-Stufen sind Pflicht.
Anrede "mein grosser Meister", Bild vor Zahl.

## 0. Vorbedingungen
- Jeder Zweig ist per `3d-agent-abnahme` angenommen (nie ungepruefte Zweige sammeln). Verworfene stehen in `.claude/zweige_entschieden.json`.
- Kein voller Lauf schreibt gerade in den Haupt-Checkout? Die Kurzkette arbeitet im Worktree auf einer Kopie, darf also parallel laufen;
  Ressourcen: max 2 Agenten + 1 Kette (`tools/warteschlange.py`), VRAM-Summe <= 7000 MiB.
- Neuester eingefrorener Stand passt zum Bezug (`lauf-auswerten` Schritt 4 nach jedem vollen Lauf).

## 1. Integrations-Worktree
```
X=int<MMTT><buchstabe>          # z. B. int1207d, naechster freier Buchstabe: git branch --list 'int-integration-*'
git worktree add /media/oem/rcdaten/rc-park_wt/$X -b int-integration-${X#int} main
for z in <zweig1> <zweig2> ...; do git -C /media/oem/rcdaten/rc-park_wt/$X merge --no-ff --no-edit $z || break; done
```
Konflikte in erzeugten Indexdateien (`modelle/INDEX.md`, `tools/INDEX.md`, `tools/index/*`) wie in `3d-zweig-einpflegen` loesen (neu erzeugen, nicht von Hand).
Echter Code-Konflikt -> Zweig herausnehmen, Grund notieren, nicht raten.
Schnelltest im Worktree: `cd /media/oem/rcdaten/rc-park_wt/$X && nice -n 15 bash tools/schnelltest.sh` -> nur bei 0 weiter.

## 2. Stufenliste
Grundliste (Stand 07.12.2026, immer komplett mitnehmen, sonst prueft die Kurzkette die geaenderten Fensterwege nicht):
```
bauplan_bogen_gewaende,bauplan_gewaende_vorderseite,bauplan_grundkoerper,bauplan_hoehen,bauplan_laibung,bauplan_linien,bauplan_loch_gewaende,bauplan_oeffnung_bauart,bauplan_oeffnungen_durchfahrt,bauplan_oeffnungen_wandbild,bauplan_ortsteine,bauplan_portal_profil,bauplan_schlitze,bauplan_sohlbank,bauplan_wandlage,fenster_fein,fenster_ortho,fenster_ortho_fein,oeffnungen_bogen,oeffnungen_durchfahrt,bauplan_uhren,bauplan_uhren_variante,fenster_bauen_liste
```
Vordach/Vorbau-Zweig (07.12., TOR124: nur bauplan_vorbauten mitgenommen -> vorbauten_auto.json z_anschluss 20,25 richtig, aber vordach_profil.json
blieb 17,03 und das STL flach): immer `bauplan_vorbauten,bauplan_vordach_profil,bauplan_vorbau_beleg,bauplan_vorbau_fototor` zusammen; danach am STL messen,
nicht nur am JSON (Dachoberkante, `/tmp/.../vd_hoehe.py`-Art: Punkte x>42, 185<z<260, 110<y<240 mm).
Plus jede Stufe, deren Werkzeug ein Zweig aendert: `git -C <wt> diff --name-only main...HEAD -- tools/` und in `tools/gesamtkette.py` nachsehen, welche Stufe
das Werkzeug aufruft (z. B. Dach-Zweig -> bauplan_dach_punkte, bauplan_turm_massliste*). Die Kurzkette zieht Stufen mit gleicher Ausgabe selbst mit (TOR103).
Ist eine geaenderte Stufe nicht teilbar (Gruppe fassaden) -> im Bericht "von der Kurzkette NICHT geprueft, erst voller Lauf" nennen.

## 3. Start als Job (Skill langer-job)
```
JOB_GPU_MB=2500 JOB_RAM_MB=6000 bash tools/job_start.sh kurz-$X /media/oem/scan/rc-park_daten/job_logs/kurz-$X.log \
  /media/oem/scan/venv-seg/bin/python -I tools/kurzkette.py lauf --ziel schwabentor-1122 --repo /media/oem/rcdaten/rc-park_wt/$X --stufen <liste>
```
Nach 2 min pruefen, dass er laeuft (`head -c 1500 <log>`: Zeile "KURZKETTE schwabentor-1122: Commit ..., Stufen [...]" muss alle Fenster-Stufen nennen).
Einmaligen Warter auf JOB_ENDE setzen (kein wiederkehrender Cron).

## 4. Auswerten
- `rc`: 0 GRUEN, 5 ROT (Liste im Log), 2 verweigert, 1 Absturz. Zeilen `grep -E "KURZKETTE (ROT|WARNUNG|BAUWEISE|ERGEBNIS)|STUFE ABGESTUERZT|RUECKSCHRITT" <log>`.
- Bild zuerst: `neben_details.jpg` aus dem Ausgabeordner (`kurz_<zeit>`, im Log genannt) neben `modelle/schwabentor-1122/bestand/neben_details__*.jpg`
  ansehen und dem Nutzer schicken, dann BAUWEISE vorher -> nachher.
- Jedes ROT einordnen: bekanntes Phantom / Tor-Messfehler / echter Rueckschritt (wie `lauf-auswerten` Schritt 3). Echter Rueckschritt -> verursachenden
  Zweig per `kurzkette.py sammel --zweig ...` eingrenzen, herausnehmen, nicht mergen.
- Optional Finder gepaart: `tools/abweichungsfinder.py --kameras_wie <abweichungen.json des Bezugs>` -> Schwere-Summe darf nicht steigen.

## 5. Nach main
GRUEN (oder nur belegte Tor-Messfehler) -> `3d-zweig-einpflegen int-integration-${X#int}`, dann `kurzkette.py sperre /home/oem/git/rc-park` muss rc 0 geben
(Ergebnis gilt fuer den Commit). Danach voller Lauf (nachts) nach `kette-schleife`. Worktree erst nach Merge ohne --force entfernen.
Bericht nennt: Zweige drin/draussen (mit Grund), Stufenliste, rc, BAUWEISE, Bild, "Skill geladen: sammel-kurzkette".
