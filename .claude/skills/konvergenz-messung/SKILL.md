---
name: konvergenz-messung
description: RC-Park - die konkreten Mess-Methoden, mit denen Konvergenz belegt wird (Durchbruch 18.12.2026) - Leitgroesse gepaarter Restwert je Foto, fester Fotosatz, Nachweisgrenze ~1 cm, Rauschband, Positivkontrolle (tools/messnachweis.py), eingefrorenes Messgeraet, Bau-Schleife gepaart. Verwenden bei "besser oder schlechter?", "koennen wir das messen", "konvergieren wir", vor jedem Merge eines Modellbaus. Allgemeines Vorgehen steht im globalen Skill konvergenz-aufbauen.
---

# konvergenz-messung (RC-Park, 3D-Pipeline)

Allgemeines Prompting-Vorgehen: globaler Skill `konvergenz-aufbauen`. Hier nur das Projektspezifische. Beleg: `Doku/projekt/pipeline/meilenstein_messfaehigkeit_20261218.md`, Werkzeug `tools/messnachweis.py`, Daten `/media/oem/rcdaten/tmp/posk1217/`.

## Urteil ueber einen Bau
1. **Leitgroesse = gepaarter Restwert je Foto** (gleiches STL-Paar, gleicher Fotosatz `modelle/schwabentor-1122/bestand/finder_fotosatz.json`, gleicher Finder, nur EINE Aenderung; `tools/gepaart_messen.sh ALT NEU TAG AUS DATEN`) plus `restkarte_vergleich` plus Nebeneinander-Bild neben `bestand/`.
2. **Summe Schwere nie als Tor**, nur Arbeitsliste: 5 von 8 Dosen falsches Vorzeichen, sinkt bei fehlendem Bauteil, sinkt mit weniger Fotos (p95 13,7). Bauweise x/N nur Etikett.
3. Nachweisgrenze ca. 1 cm Original (0,7 cm interpoliert; 0,1 mm H0), Bau-Band 0,031 m; Rauschen bei Teilsaetzen Restwert exakt 0. Feinheiten < 1 cm ungeprueft (zweite Positivkontrolle an kleinem Teil offen).
4. Fehlende Teile/Verbindungen: Finder-Fleck unzuverlaessig (haengt an der Modellflaeche) -> Restwert der Seite messen + Bild.

## Messgeraet
- Eingefroren (`tools/messgeraet_eingefroren.py`, `messgeraet_eingefroren.json`); Wechsel NUR gepaart + Eintrag (Skill `klassen-absicherung`, Klasse 5). Finder-Hashes siehe Doku.
- Neue Positivkontrolle/Rauschband nach jedem Wechsel: `tools/messnachweis.py` (Schritte varianten, teilsaetze, messen, auswerten).
- Ein Finder-Messjob zur Zeit (Skill `langer-job`), nie neben vollem Schnelltest.

## Bau-Schleife
Arbeitsliste = Finder-Flecken ohne Phantome (Bildurteil; bekannte Klassen farbkante_flach, fremd_probe, Beschriftung "Grundriss-Scheibe"), groesster echter Fleck -> Agent (Skills `3d-teilbau-runde`, `v3-rezept`, Gestalt nur aus Fotokanten) -> gepaart messen -> Merge nur bei Nachweis + Bild nicht schlechter + Tests/Abnahme gruen; sonst Zweig + Ursache. Danach `lauf-auswerten`, `handy-3d`.
