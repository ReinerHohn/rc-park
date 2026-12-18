# Steinrelief V3-Weg: Messgeraete und Befunde (18.12.2026)

Zweig `steinrelief-v3weg-1218`. Skripte liegen in `tools/steinrelief_mess/`, Pruefbauten in
`/media/oem/rcdaten/tmp/steinrelief1218/`. Teilbau dort per `bau.sh <V3WEG> <name>` im Pruef-Repo.

## Messgeraete
- `form_mass.py`: Formgroessen der Steinoberflaeche je STL in einer Wandzone.
  Gemessen werden Fugentiefe, "Flanke", RMS-Baender, Neigungsanteile und die Rauheit im Kern.
- `putz_probe.py`: Wie stark aendert sich der Putz zwischen zwei STL (Putzmaske der _glatt-Datei)?
- `stufe.py`: Putzstufe an der Oberkante der Steindatei (q-Datei). Verglichen wird Putz unten mit
  Putz oben in denselben Spalten; + heisst, der untere Putz steht vor dem oberen.
- `spalte.py`, `linie.py`: senkrechte bzw. waagrechte Strahlprofile je STL, mit stein_id und Putzmaske.
- `flanke_probe.py`: dieselbe Reliefdatei als Konturschichten und als Hoehenfeld (Dreiecke, Neigung).

## Befunde zu den Messgeraeten
- **"Flanke" in form_mass misst keine Steinflanken.** Nullkontrolle: Die Steinumrisse wurden um
  0 / 0,17 / 0,31 m verschoben (Sued w06, z 5-10). Die Werte blieben gleich: V3 0,9 Grad, Kette 0,0 Grad.
  - Der Wert ist die Median-Neigung der Flaeche.
  - Bei Konturschicht-STL (Stufen 1 cm, Plateaus 17-53 cm) ist er immer 0.
  - Stattdessen gelten: Neigung > 10 Grad, Kern flach < 2 Grad, Fugentiefe.
  - Ein echtes Flankenmass braucht Profile quer zur Fotofuge und dieselbe Nullkontrolle.
- **putz_probe misst Aenderung, nicht Fehler.** An der Steinzonen-Oberkante (z 9-10) war die gemeldete
  "Aenderung" von 5-12 cm die Korrektur einer Stufe. Darum immer `stufe.py` dazunehmen.
  - Stufe bei null0 / null1 / sued16 / alle5:
    - w00: +3,8 / +3,8 / +3,8 / -0,3 cm
    - w02: +4,4 / +5,7 / +4,4 / +1,0 cm
    - w05: +6,1 / +6,1 / +2,9 / +0,3 cm
    - w07: +11,8 / +11,8 / +4,9 / -0,0 cm
  - w03 gegen den Koerper gemessen: vorher 10,5 cm, alle5 2,5 cm.

## Befunde zur Kette (Fixes im Zweig)
- Die V3-Steinzone lag gegen den Stein-Median, die Platte aber mit der Putzflaeche auf dem Koerper.
  Auf w07 (Steine 3,4 cm, Putz 5,1 cm) lagen die Steine deshalb im Koerper: Fuge 0,1 cm,
  Neigung > 10 Grad 0,14 (V3 0,39).
- Der Plattenbezug war der Median aller Nichtsteinzellen. Bei 82 % Steinanteil sind das vor allem
  Fugen: w01 0,8 cm, Putz 11,9 cm, also ein Putzsprung von 10 cm.
  Fix 6d5d5e0b3: Bezug ist jetzt die Putzmaske (Tests i, j).
- Die Konturschichten (dz 1 cm) erzeugen Treppen, die Flaeche wird dadurch flach.
  Fix 675d0b40a: V3-Steindateien werden als Hoehenfeld gebaut (Test k); der alte Stand geht mit
  `RCPARK_STEIN_FLAECHE=kontur`.
- Fugenform: Standard ist seit der Nutzerwahl 18.12. die Rampe (abc842b39); die Rille geht mit
  `RCPARK_STEIN_FUGE=rille`.
