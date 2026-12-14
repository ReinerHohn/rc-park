# Wandebene-Ursache Anschlussdach-Traufe (14.12.2026, Zweig wandebene-ursache-1213, Planschritt G1)

Nur gemessen/erklaert, kein Umbau. Regel vorab: `regel_wandebene.md` (eigener Commit 4db0188cb, vor allem Folgenden). Bild: `aufriss_grundriss.jpg`.

## Urteil: U3 (nicht entscheidbar)
Auf der Wand, an der das Anschlussdach sitzt (Ebene y = 21,403 an x ~ 3,3, Ost-Ecke Treppenturm/Hauptturm), gibt es KEINEN einzigen unabhaengig
triangulierten Wandpunkt. Vorhanden sind nur 4 Ost- (x ~ 3,2, Sohlbank) und 4 Westpunkte (x ~ -7,7, Uhr-Fenster) - andere Waende.
Regel verlangt >= 6 Punkte je Seite aus >= 4 Fotos: nirgends erfuellt. Pixel-Handpicks von ~24 Marken waren im Auftragsbudget nicht sauber leistbar.

## Wie die Ebene definiert ist (Codezeilen, Stand int-stein1212b)
- `tools/anschlussdach_mass.py` `wand_suchen` (Z. 109-127): Strahlen von der Achse, erste senkrechte, zur Achse gewandte Modellflaeche ausserhalb des
  Rundkoerpers; Ebene = Normale dieses Dreiecks + senkrechter Abstand (`wand.abstand`, `fuss`). Die Wandebene ist also die MODELLWAND, keine Fotomessung.
- `tools/anschlussdach_ecken.py` Z. 71-104: Peilpunkte L/R werden in (t, z) der Ebene `W0 + t*e + z*nz` umgerechnet (`pt(tl, zl)`, `E["punkte"]`) = Projektion auf die Modellwand.
  Der Dachendpunkt wird damit auf die Modellwand gezwungen, auch wenn die Traufecke dort nicht liegt.
- `tools/wand_eckstein.py` (Zweig wand-eckstein-1213): Methode negativ (T1-T3 rot), Gipfel verschmiert 0,25 m, Fazit dort ebenfalls "nicht bewiesen".

## Zahlen (m), Quelle Kurzkette kurz_20261213_003812, Messprotokolle M-eckeC-006/009/010/011, M-eigen__IMG_20261106_113205-001/-002/-005/-006
Modellwand per Strahl auf `schwabentor-1122_1-87.stl` (mm x 0,087 = m), Punkt minus Modell (negativ = Punkt hinter der Modell-Aussenflaeche):
- Ost (Sohlbank-Oberkante, 4 Punkte, je >= 4 Fotos, Strahlabstand <= 0,036): -0,012 / -0,020 / -0,029 / -0,113. Gerade Anpassung x(y): Rest 0,01 m, Neigung 1,4 Grad. Streuung klein (T1 ok), aber nur 4 Punkte.
- West (Uhr-Fenster, 4 Punkte, Restfehler 1,0-7,9 px): -0,041 / -0,081 / -0,027 / -0,085; Streuung ~0,03 m. Nur 2 verschiedene Stellen, Oeffnung liegt in der Laibung -> Punkte naturgemaess 0,03-0,09 m hinter der Wandflaeche.
- Modell-Nordwand bei x = 3,0 / 14 m Hoehe: y 21,39-21,42 (passt zur Ebene 21,403).
- Folgerung nur fuer Ost/West: Fotoebene und Modellwand liegen innerhalb max(0,05 m; 2 x Streuung) -> U1 dort NICHT gestuetzt. Das gilt NICHT fuer die Nordwand der Traufe.
- Rohe Traufe R (Codex-Peilung, Zweig codex-s0a-1213): y 21,50 = 0,097 m hinter der Kette-Ebene 21,403 (Doku wand-eckstein-1213); das ist ein Vorzeichen-Beleg aus einer Marke, keine 3 Ecken.
  Die Regel U2 braucht >= 3 Ecken mit konstantem Vorzeichen: nur 1 (R) bzw. 2 (L, R) Traufecken des Anschlussdachs vorhanden -> nicht erfuellt.

## Tore
- T1: Streuung je Seite gemeldet (Ost 0,01 m, West ~0,03 m, jeweils nur 4 Punkte). Grenze 0,08 m eingehalten, aber < 6 Punkte -> Ebene NICHT belastbar; fuer die Anschlussdach-Wand 0 Punkte.
- T2 Nullprobe: die 3 Hauptdach-Traufecken + 2 Wetterdachenden (alle > 8 px verworfen, keine Wandpunkte) als "Ebene" in x: Median ~ -7,95, Streuung ~0,5 m, 0,15 m neben der Westwand
  -> Regel ergibt U3/U1-artig, nicht U2 (nur 5 Punkte, Rechnung von Hand). Nullprobe bestanden, schwach (< 6 Punkte).
- T3: Bild `aufriss_grundriss.jpg` (< 500 kB). Foto-Ausschnitt mit Dachueberstand NICHT erstellt (U2 nicht gesetzt).

## Nicht geprueft / ANNAHMEN
- Nordwand y ~ 21,4 mit eigener Triangulation: nicht gemessen. Fotoauftrag (Pflicht fuer Entscheidung): >= 6 scharfe Punkte (Fensterecken/Steinkanten) auf der Nordwand
  des Hauptturms im Bereich x 1-4 m, z 9-16 m, je aus >= 4 Fotos mit Spreizung >= 30 Grad, Schraegansichten von Nord/Nordost und Nordwest; Tuerlaibung nicht als Wandflaeche zaehlen.
- ANNAHME: Die Ebene der Anschlussdach-Stufe (Modellwand) ist an der Nordwand so gut wie an Ost/West. Ungestuetzt.
- ANNAHME (aus wand-eckstein-1213): Dachueberstand kann 26 px ebenso gut erklaeren wie Wandfehler; hier weder bestaetigt noch widerlegt.
- Mitgemessen, nicht ausgewertet: Westpunkte sind Laibung (Fenster), Ostpunkte Sohlbankkante - beides nicht exakt die Wandflaeche (Versatz bis ~0,1 m moeglich).
