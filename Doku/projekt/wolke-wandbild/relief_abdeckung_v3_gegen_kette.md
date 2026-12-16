# Steinrelief-Abdeckung je Wand: V3 gegen Kette 161602 (Messung 16.12.2026, Planschritt P-S)  ← [relief](relief.md)

Anlass: Bildvergleich V3 gegen Kette mit gleicher Kamera. V3 zeigt ueberall dichtes Mauerwerk-Relief, die Kette grosse glatte Flaechen, Steine nur fleckig.
Nur gemessen, am Modell nichts geaendert, nur CPU.
Rohdaten und Skripte: `/media/oem/rcdaten/tmp/relief_abdeckung_1216/`
- `mess.py`, `karte.py`, `ursache.py`;
- `kette.json`, `v3.json`, `ursache.json`;
- Karten `uebersicht.jpg`, `west.jpg`, `nord.jpg`, `sued.jpg`, `ost.jpg`, `mono_schichten.jpg`.

Eingaben:
- Kette: STL `kurz_20261216_161602/repo/modelle/stl/schwabentor-1122_1-87.stl`.
- V3: `modelle/stl/schwab_v3_1-87.stl`.
- Wandlinien: `audit/fassaden_kette.json` des Laufs (w00-w07).

## Methode
- Je Wand ein orthografischer Z-Puffer, gebaut aus Flaechenpunkten (Splat) mit 2-cm-Raster real (STL mm x 87/1000).
- Tiefe = Abstand entlang der Aussennormale. Das Wandniveau ist der Modus der Tiefe; der V3-Versatz zur Kettenwand ist herausgerechnet.
- Zellen 0,5 x 0,5 m fuer z 0-35 m. Je Zelle wird eine Ebene robust angepasst; daraus ergeben sich die Restabweichungen.
- Zellklassen:
  - "Relief/Fugen": mindestens 3 % der Punkte liegen mindestens 2 cm neben der Ebene. Das entspricht etwa einer Fuge von 2 cm ueber 50 cm.
  - "Kante/Vorbau": p99 ueber 30 cm, oder mehr als 20 % der Punkte ausserhalb von +-0,6 m.
  - "leer": Oeffnung.
- Zweite Zahl "Hub": p95-p5 der Restabweichung mindestens 3,5 cm (= 0,4 mm H0, Rillentiefe).
- Wandzuordnung: `+y` = w00, `+x` = w01-w03 (mit Galerie und Vordach), `-y` = w04, `-x` = w05-w07.
  - Die Auftragsbilder `m_west_*` zeigen die `-x`-Torseite (w05-w07, ohne Vordach). Die Auftragsbilder `m_sued_*` zeigen w04.
  - Die Repo-Doku nennt dagegen w00 "West", w01-w03 "Nord", w04 "Ost" und w05-w07 "Sued" (LOGBUCH 23.11. Z. 524). Siehe Fehler 1.

## Ergebnis (1): Anteil der Wandzellen mit Relief/Fugen (Hub >= 3,5 cm in Klammern)

| Wand | V3 | Kette 161602 |
|---|---|---|
| w00 (+y) | 44,5 % (40,4 %) | 36,7 % (31,3 %) |
| w01 | 82,5 % (80,1 %) | 39,9 % (34,5 %) |
| w02 | 37,0 % (33,3 %) | 40,1 % (36,4 %) |
| w03 | 81,6 % (79,4 %) | 52,5 % (44,1 %) |
| w04 (-y) | 7,4 % (5,7 %) | 1,8 % (0,7 %) |
| w05 | 83,5 % (80,2 %) | 54,9 % (45,6 %) |
| w06 | 29,9 % (27,6 %) | 30,1 % (29,4 %) |
| w07 | 76,6 % (69,2 %) | 54,1 % (43,2 %) |

Je Seite, nach Zellen gewichtet:

| Seite | V3 | Kette |
|---|---|---|
| +x (w01-03) | 63,1 % | 43,8 % |
| -x (w05-07, Auftrag "West") | 59,5 % | 45,6 % |
| +y (w00) | 44,5 % | 36,7 % |
| -y (w04) | 7,4 % | 1,8 % |

Bild `uebersicht.jpg`, selbst angesehen (je Wand V3 | Kette | Karte; rot = Luecke, gruen = beide, gelb = nur Kette):
- An den Quaderpfeilern w01/w03/w05/w07 zeigt V3 Bruchstein-Relief bis oben.
- Die Kette hat dort von z ca. 10 bis 35 m nur schwache Steinumrisse.
- w01 ist zusaetzlich von z 2 bis 9 m fast glatt.
- Mittelfelder w02/w06 sind in beiden Modellen Putz. Rot sind dort nur der Bogenrand und die Uhr; das ist kein Mauerwerk.
- w04 ist in beiden Modellen glatt. Der rote Rand rechts ist ein Wandende-Artefakt der Messung.
- Die Auftragsbilder `m_sued_*` (w04) zeigen KEINEN Reliefunterschied. Der Befund gilt fuer die Torseiten und die Pfeiler.

## Ergebnis (2): Luecken nach zustaendiger Kettenstufe und Ursache (Flaeche aus `ursache.json`)

Luecke = V3 hat Relief, die Kette ist glatt. Gemessen ist die zustaendige Schicht in `relief/` an derselben Zelle.

### A. Fotostein-Feld z >= 10 lieferte kaum Steine (w00 35 m2, w01 16 m2, w03 13 m2; 64 m2)
- Betroffene Schicht: `<w>_foto_q_kg.npz` (Stufe `steine_aus_foto --foto` + `quader_raster`).
- Dort ist `stein_id > 0` nur in 8-45 % der Luecken-Zellen. Der Hub der Schicht liegt im Median bei 0-3,5 cm.
- Die Stufe laeuft also, findet dort aber keine Fugen.
- Klasse: KEIN KANTENBELEG. Dazu passt die Messung vom 16.12.: An w00 decken die Fotokanten nur 37,5 % ab, fast nur waagerechte Lagerfugen.

### B. Steinraster der Schicht nicht im STL (w01 19 m2, w05 11 m2, w07 11 m2, w03 10 m2; ca. 50 m2)
- Betroffene Schicht: `<w>_mono_q_kb_kg.npz`, Feld z 0-10.
- In den Luecken-Zellen hat die Schicht in 79-100 % Steine (stein_id), mit Hub im Median 6,5-8,4 cm. Das volle Raster mit Rillen 0,8/0,4 mm ist in `mono_schichten.jpg` zu sehen.
- Vergleich Hochpass Schicht gegen STL (bester Versatz +-4 cm):

| Wand, Hoehe | Korrelation | STL-Streuung | Schicht-Streuung |
|---|---|---|---|
| w01 z 2-9 | 0,19 | 2,0 cm | 2,1 cm |
| w01 z 0-2 | 0,42 | | |
| w05 z 2-9 | 0,70 | 1,4 cm | 2,5 cm |
| w07 z 2-9 | 0,37 | 1,8 cm | 2,7 cm |
| w03 z 2-9 | 0,50 | 1,5 cm | 2,5 cm |

- Folgerung:
  - An w05/w03 kommen die Rillen an, aber mit etwa halber Tiefe an.
  - An w01 z 2-9 kommt das Raster praktisch nicht an der Oberflaeche an.
  - Das Wandniveau der Luecken-Zellen ist gleich wie das der Relief-Zellen (w01 8,2 gegen 8,5 cm). Die Steine sind also nicht als Ganzes versenkt.
- Klasse: EINGABEVERLUST IM BAU. Die Stufe liefert, der Koerperbau verliert die Rillen ganz oder teilweise.
- Der Mechanismus ist NICHT gemessen. Kandidaten:
  - eine zweite Platte davor: die Grundplatte `_glatt(_vorbau)_kg` im Mono-Feld, siehe `tief_felder`;
  - die `stein_max`-Kappung (`turm_vektor`);
  - die Hoehenband-Sonden in `relief_platte`.

### C. Fotostein-Stufe fehlt ganz (w05 17 m2, w07 17 m2 z 10-35; 34 m2)
- `fassaden_kette.json` hat fuer w05/w07 (und w02) kein `foto_feld`. Gebaut wird darum nur die Grundschicht `_glatt_kg`: Netz 5 cm, Putzmaske, Kantenglaettung.
- Die Dateien `w05_foto_q.npz`/`w07_foto_q.npz` vom 29.11. (226 Steine, 34 Fotos f01) zeigen: Die Stufe hatte dort frueher ein Ergebnis.
- Klasse: STUFE LAEUFT NICHT / STILLER AUSFALL.
  - `steine_aus_foto --streng` endet ohne Ergebnis. Frueherer Befund: "STRENG: kein Ergebnis (kein Gegenfoto)", `tools/test_steine_standort.py`.
  - `foto_feld` fehlt, ohne roten Befund.
  - Die Ursache im aktuellen Lauf ist ANNAHME. Das Fassaden-Log des Laufs vom 07.12. wurde nicht gefunden.

### D. Kein Mauerwerk-Befund
- w02 11 m2 und w06 15 m2: Putz aus dem Wandbild (`putz`/`putz_wandbild` 53-100 %), Quader-Tor w06 rc 5. Die Luecken liegen fast nur an Bogenrand und Uhr.
- w04 27 m2: Wandende-Artefakt. Fotos fehlen (Doku 21.11.).

## Ergebnis (3): Was laesst sich regelkonform schliessen? Rangfolge nach Flaeche

1. **A, 64 m2: teilweise regelkonform.**
   - Lagerfugen sind an w00 oben belegt. Das Lagenraster laesst sich aus den vorhandenen Kantenzellen fortsetzen: Lagenhoehe und Fugenlage aus Nachbarzellen derselben Lage, Stationaritaet der Foto-Textur.
   - Stossfugen nur, wo sie gesehen sind. Die Steinzahl wird nur am Foto gezaehlt.
   - Ohne Kantenbeleg (unten, kaum Kanten) nicht schliessbar ohne Wolke. Dort bleibt nur ein Fotoauftrag.
2. **B, ca. 50 m2: voll regelkonform.**
   - Das Raster liegt schon aus Fotokanten vor (Wandbild, 34-38 Fotos). Es ist ein reiner Baufehler.
   - Naechster Schritt: Messung je Platte (mono allein gegen Union) an w01 z 2-9.
3. **C, 34 m2: regelkonform.**
   - Fassade f01 hat im Wandbild 34-38 Fotos; `quader_raster` laeuft im Mono-Feld derselben Wand.
   - Moeglichkeiten: das Quaderraster aus dem Wandbild auf z 10-35 ausdehnen, oder den Streng-Ausfall von `steine_aus_foto` beheben.
   - Dazu ein roter Befund, wenn `foto_feld` bei `quader True` fehlt.
4. **D: nicht schliessen.**
   - Putz ist dort Fotobefund. V3 ist keine Wahrheit; das V3-Relief dort stammt aus OpenMVS.
   - w04 hat keine Fotos.

Generell gilt: Das unregelmaessige Bruchstein-Relief von V3 (Bossen und Hoehen aus dem OpenMVS-Hoehenbild) ist als Gestalt NICHT regelkonform. Die Kette baut ebene Steine plus Rillen.
Die Fugenlage von V3 korreliert nicht mit dem Kettenraster (Hochpass-Korrelation -0,02 bis 0,15 an w01-w07). Welches stimmt, ist nur am Foto zu entscheiden; das ist ungeprueft.

## Fehler und Grenzen
1. Die Seitennamen sind widerspruechlich:
   - Auftrag: "West" = w05-07, "Sued" = w04.
   - Repo-Doku: w00 West, w01-03 Nord, w04 Ost, w05-07 Sued.
   - Geografisch liegt die Durchfahrt des Schwabentors Ost-West, die Torseiten waeren also W/O. Die Zuordnung ist ungeklaert.
2. Die Schwelle "3 % >= 2 cm" ist grosszuegig: Eine Zelle mit einer Fuge zaehlt als Relief. Darum liegen die Zahlen naeher beieinander, als das Bild wirkt.
3. Die Karte ist moeglicherweise links-rechts gespiegelt gegenueber der Ansicht von aussen. u laeuft von a nach b.
4. Mechanismus B ist nicht gemessen.
5. Die Ursache fuer C im aktuellen Lauf ist ANNAHME.
6. Die Hoehe der Rillen ist aus der Wolke, wie die Bilanz meldet (`hoehe_wolke`).
