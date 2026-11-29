# PROOF: Beleg-Buch zu `modelle/SPEC_H0_TEIL_FUER_TEIL.md` (Skill `spec build`, ab 29.11.2026)

Je Schritt drei Beweisrunden: 1 Ausfuehrung (Befehl + woertliche Ausgabe), 2 Gegenprobe (Rot sehen, zuruecknehmen, Gruen), 3 unabhaengiger
Widerlegungsversuch (Lese-Agent ohne meine Begruendung). Status: belegt / offen / nicht belegbar. Keine Tabelle (Nutzerregel: keine breiten Tabellen).

## Schritt 1 - R1 Fundament eingefroren (+ E7 Teilbau verweigert)
Stand: `/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261129_032940` (Lauf 29.11. 03:29:40-05:57:18, eingefroren 08:25:46), Code main `e8ddec3d0`.

- **Runde 1 (Ausfuehrung, 29.11. ~09:10)**: `for b in $(tools/py tools/bauteil_schleife.py liste | awk '/Stufen /{print $1}'); do tools/py tools/bauteil_schleife.py plan schwabentor-1122 $b --stand <stand>; echo "$b exit=$?"; done`
  Ausgabe woertlich: `galerie exit=0` · `vordach exit=0` · `uhr exit=0` · `tor exit=0` · `tor_durchfahrt exit=0` · `rundbogenfenster exit=0` · `laterne exit=0` ·
  `zeltdach_ueberstand exit=0` · `treppenturm exit=0` · `umgang exit=0` · `eckquader exit=0` · `linien exit=0` (12 von 12). In allen 12 Plaenen `"nachgezogen": {}`.
  Zusatz "mit allen Fixes": eigener Vergleich aller 79 Guard-Stufen (Gruppen kanten/fototor/fassaden/fenster/bauplan) eingefrorener Code-Stand gegen heute:
  `GLEICH bauplan_traufe_foto 61c007d6f943 beim Stufenstart (gesamtkette)` · `veraltet: 0`. Traufe-Fix de136bb24 kam 03:29:11 per Fast-forward nach main (reflog), Laufstart 03:29:40.
- **Runde 2 (Gegenprobe + E7)**: in `tools/netz_aus_dicht.py` (Stufe fassaden_netz, nicht teilbar) eine wirksame Zeile in `main()` eingebaut, dann `plan ... uhr`:
  `VERWEIGERT (TEILBAU - kein Ersatz fuer den vollen Lauf): eingefrorene Ausgaben VERALTET gegen den Code dieses Arbeitsbaums, Gruppe nicht teilbar - voller Lauf noetig: fassaden_netz [fassaden]: CODE-STAND 1f335758347b -> 4bacb8502c1d (netz_aus_dicht.py; geaendert: netz_aus_dicht.py) ...` · `exit=2`.
  Zurueckgenommen (Datei wieder unveraendert laut `git status`), `plan ... uhr` erneut: `exit=0`. Zweite Rot-Probe: alter Stand `stand_20261126_171426` -> `VERWEIGERT ... fassaden_netz [fassaden]: CODE-STAND da7d7c212f9a -> 1f335758347b ...` · `alter Stand exit=2`.
- **Runde 3 (Widerlegungsversuch, Lese-Agent, 20 Werkzeugaufrufe)**: Urteil woertlich "R1 nicht widerlegt". Seine Funde und meine Pruefung:
  - Guard sieht nur die Gruppen kanten/fototor/fassaden/fenster/bauplan (`tools/bauteil_schleife.py:48`, `:315`); 20 Stufen ohne Gruppe (z. B. `kanten_zusatz`, `k_zusatz`)
    und seiten/draehte/html/bauen bleiben ungeprueft. Am Stand ohne Folge (seit Laufstart nur viewer*/schnelltest/INDEX geaendert, Generator + objekt.json md5-gleich).
    VERWORFEN fuer R1 (Nachweis erfuellt), als Luecke fuer R13 vermerkt: nach Aenderung eines gruppenlosen Werkzeugs voller Lauf.
  - Tuer f04 hat keine eigene Familie und keine Zeile in `referenz_hand.json`; laeuft nur ueber das Zonen-Praefix `fenster_` der Familie rundbogenfenster (`:73-74`). OFFEN fuer R5/R9 (Tuer).
  - `zeltdach_ueberstand` hat `zonen=[]` (`:76`): Teilbau Dach/Traufe liefert kein Detailbild und "BESTAND: kein Urteil", obwohl `neben_details.json` die Zonen
    `dachflaeche` und `traufe` kennt. OFFEN fuer R4/R9 (Dach) - vor der ersten Dach-Runde beheben.
  - `lauf_rc=6` ohne Abbruch; nur `bauplan_oeffnungen_aussen` ok=False (keine Tiefenkarte f07), gehoert zu keiner Familie. Keine Luecke.
- **Ehrliche Grenzen**: Der eingefrorene volle Lauf endete mit `lauf_rc 6`; 22 Stufen rc != 0 (u. a. bauen 1, bestand_tor 5, freiraum_tor 7, tauschtest 5, bauplan_hoehen 2,
  bauplan_sweep_f02/f06/f07 4, mono_w02/w06 4). R1 verlangt nur "eingefroren + teilbar"; die roten Tore gehoeren zu R2/R3/R9/R10. `plan` ist eine Zusage des Guards, kein gelaufener Teilbau.
- **Status**: belegt (R1, E7). Folgepunkte aus Runde 3 stehen bei R4/R5/R9/R13.
