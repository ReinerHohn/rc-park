# Klickseite Ecken (14.12.2026, Plan G1)
Verwandt: `tools/ecken_klickseite.py`, `tools/ecken_wahl_lesen.py`, `tools/test_ecken_klickseite.py`, Tore `regel_klick.md`, Messung `realtest_ergebnis.json` / `realtest.py`,
Quelle der Idee: Zweig `origin/codex-s0a-1213` (`Doku/projekt/pipeline/s0a_1213/klickvergleich.py`, `traufwahl.html`, `anschluss_fotomarken.json`), Peilung: `peilung_nachzentrieren_1214`.

Zweck: Die Ecken-Peilung ist als alleinige Quelle zu unsicher (Streuung 0,28-0,48 m, zweite Hypothese). Ein Mensch tippt die Ecke in EINEM Foto; die Seite waehlt den
Peilungs-Kandidaten mit kleinstem Bildabstand (<= 25 px Originalpixel, sonst "kein Kandidat"). Baut nichts am Modell; noch KEIN Einbau in die Anschlussdach-Stufe.

## Bedienung fuer den Nutzer (Schritt fuer Schritt)
1. Seite oeffnen: Datei `/media/oem/rcdaten/tmp/klickseite_1214/R.html` (rechte Traufe; ein einziges HTML, kein Server). Am Handy: Datei per USB/Teilen aufs Handy kopieren und im Browser oeffnen (Firefox/Chrome).
2. Die 3-4 Fotoausschnitte zuerst OHNE Markierung ansehen und die gesuchte Ecke suchen (bei R: Ende der Dachtraufe an der Wand).
3. Mit dem Finger genau auf diese Ecke tippen, in dem Foto, das man am besten erkennt.
4. Die Seite waehlt den naechsten nummerierten Kandidaten und zeigt ihn ROT in allen anderen Fotos. Sitzt der rote Kreis dort auch auf der Ecke: gut. Sonst "Neu waehlen".
5. Meldet die Seite "Nicht eindeutig" (zwei Kandidaten gleich nah), ein rot umrandetes Foto antippen (geometrisch bestes zweites Foto). "Unsicher: zweites Foto" erzwingt das. "Markierungen zeigen" blendet alle blauen Kandidaten ein/aus.
6. "Kein Kandidat in der Naehe" = der Tipp lag > 25 px (Originalpixel) von jedem Kandidaten: genauer tippen; liegt die Ecke wirklich bei keinem, ist keiner der Kandidaten richtig (Fotoauftrag).
7. Unten "Wahl speichern": laedt `ecken_wahl_<Seite>.json` in den Download-Ordner; geht das am Handy nicht, den Text im Kasten kopieren und als Datei speichern.
8. Export auf dem Rechner einlesen: `tools/py tools/ecken_wahl_lesen.py ecken_wahl_XXXX.json --aus ecken_gewaehlt.json` (Ecken-Datei mit `gewaehlt: true`, 3D-Punkt, Klicks, Pruefsummen).

## Neue Seite erzeugen
`tools/py tools/ecken_klickseite.py --kandidaten <n_*.json oder Liste> --ecke R --objekt <objekt.json der Kurzkette> [--fotoliste a,b,c,d | --n 4] [--stl modell.stl] --aus <seite.html>`
Ohne `--fotoliste` waehlt `ecken_peilung.sicht_kandidaten` + `ecken_fotowahl.auswahl` die Fotos (mit `--stl` zusaetzlich Verdeckungspruefung). Seiten mit Fotos NIE ins Repo (rcdaten/tmp).
Kandidatenformate: Peilungs-JSON (`punkt` + `alternativen`) oder `{"ecken": {NAME: {"kandidaten": [{"punkt": [x,y,z], "stimmen": n}]}}}`.

## Messung (Realtest R, Codex-Marken als simulierte Klicks, Kurzkette kurz_20261213_003812)
Siehe `realtest_ergebnis.json`: T1 4 von 4 richtig (Kandidat 2, 14 Stimmen), Median 6,46 px (= Codex' Zahl); Zwei-Klick (erzwungen) in allen 4 Faellen Kandidat 2; T2 0 von 20 Zufallsklicks waehlen einen Kandidaten (naechster 45 px); T3 Export -> Rueck-Werkzeug ok.
Browser: Firefox headless (eigenes Profil, Datei-URL `#selbsttest`) fuehrt dieselben Klicks im Seiten-JS aus: 4/4 Kandidat 2, Zwei-Klick Kandidat 2, Fernklick keine Wahl. Grenzen: kein Touch-Test am echten Handy, Download-Knopf im Headless nicht geprueft (nur Struktur), nur Ecke R gemessen, Marken sind Handmarken aus Codex' Referenz (Klick am Nutzer-Auge kann streuen).
