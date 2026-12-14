# Stoerung je Finder-Fleck + Schwere Modellfehler + Tiefenprobe-Recall (S03, 14.12.2026)  ← [kanten-messen](../kanten-messen.md)

Planschritt S03 (`/media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-14.md`), Zweig `fleck-stoerung-1214`. Datensatz: Lauf stein1212, Finder-Liste
`/media/oem/rcdaten/rc-park_daten/schwabentor-1122/tiefenprobe/abweichungen_tiefenprobe.json` (129 Eintraege, Summe Schwere 61,19, stl_sha1 d290ea7faf039b57).
Code: `tools/fleck_stoerung.py` (Urteil, Summen, Unschaerfe), Finder-Spalten in `tools/abweichungsfinder.py` (additiv), Streuung in `tools/tiefenprobe_flecken.py`.
Test: `tools/test_fleck_stoerung.py` (Schnelltest). Schwere/Art/Zahl der Flecken bleiben; die alte Summe bleibt (= Modellfehler + Stoerung, Test E1).

## (a) Warum greifen farb_probe und fremd_anteil bei #1/#2/#6/#7 nicht (Ursachen, an Code + JSON + Bildern b001-b008 belegt)
- U1 **Die Stoermaske nimmt den Stoerer vor dem Fleck weg.** `foto_messen`: `fe = Kanten & ~rand & ~stoer` (SegFormer-Stoerklassen 7x7 gedehnt, Kabel, Nachbar-LoD2,
  zeitveraenderlich). Als Fleck bleibt nur, was ausserhalb der Maske liegt: duenne Aeste (b006: kahler Baum, Punkte streuen ueber die Aeste), Fahne am Pfosten (b002).
  Diese Restpixel haben die SegFormer-Klasse building (foto_klassen building 0,98-1,0); `bild_klasse` (Stoerer >= 50 % der Fleckpixel) kann dort nie feuern.
  Neu: `stoer_nah` je Fleck (Anteil Fleckpixel <= 12 px an der Stoermaske) -> `stoer_probe` je Befund (Anteil stoerer-naher Fleckfotos).
- U2 **farb_probe belegt nur flache Malerei, und nur fuer fehlt_kante-Gruppen.** `ja` braucht >= 80 % ebene Punkte UND eben >= 30 % aller Punkte. #1 (Figuren im
  Vorbau-Wandbild + Fensterfelder-Modell): eben 38, Relief 29, unklar 533 von 600 = Mischfleck, faellt durch. Ein Baum ist keine Malerei (Relief vor der Wand), #2 hat
  eben 0 / unklar 599. Die Probe loest in den 54 Flecken mit Probe nur 4-28 % der Punkte auf. Neu: Malerei-Anteil = anteil_eben x min(1, verortet/0,25), anteilig.
- U3 **Teilflecken erben die Gruppen-Proben.** `teilflecken` kopiert `dict(b)`: #6 (Sued z 9,9) und #7 (Nord z 26,2) tragen dieselbe farbkante_probe (600 Punkte, eben 177)
  des Sammelflecks S5 (29,7 m, zwei Waende). Neu: `probe_geerbt`, geerbte Probe zaehlt nicht als Beleg (Gegenprobe im Test: sie waere 'malerei').
- U4 **`fremd_anteil` je Foto misst etwas anderes**: Anteil der Modellpixel auf Himmel/Boden (Kamera-Tor 2, Median 0,015, max 0,104 im Lauf) - Kameraregistrierung, nicht Stoerer.
- U5 **verwackelt war nie eine Messgroesse.** `kamerarauschen_px` des verwackelten Fotos IMG_20261126_164135 (b002 unten) = 3,0 (Median aller 2,0): Registrierung, nicht Schaerfe;
  im Fleck #2 liegen alle 44 Fotos im Median 1,4 px. Neu: `foto_unschaerfe` (Gradient p95 nach/vor Weichzeichnung 1,5 px; scharf 0,44-0,66, weich 0,68-0,88; an 60
  commons-Fotos Median 0,49) und robuste Grenze je Objekt (Median + 3 x 1,4826 MAD); Fleck 'verwackelt' erst ab 50 % unscharfer Fleckfotos (ein Foto von 54 ist kein Fleckgrund).
- #7 oben (Nachbardach im Schwarzweissfoto): steht in 1 von 127 Fotos; kein Stoerbeleg im Fleck (Teil-Probe geerbt) - bleibt 'keine', siehe Grenzen.

## Spalten und Summen
`stoerung` (malerei|fremdobjekt|verwackelt|keine), `stoerung_anteil` 0..1, `stoerung_beleg` (Text mit Zahlen), im Kopf `stoerung_summen`: `schwere_summe` (alt),
`schwere_modellfehler` = Summe schwere x (1 - stoerung_anteil), `schwere_stoerung`, je Art, `n_je_stoerung`; `unschaerfe` (Grenze, je Foto). Der Finder schreibt sie
selbst (`FS.annotieren`), nachtraeglich auf eine alte Liste: `python3 -I tools/fleck_stoerung.py LISTE.json --aus KOPIE.json`.
Schwellen (alle ANNAHME, Register `tools/schwellen_register.json`, Eichung am naechsten Lauf mit stoer_nah offen): STOER_NAH_PX 12, STOER_NAH_ANTEIL 0,5, STOER_FOTO_ANTEIL 0,3,
MALEREI_ANTEIL 0,2, VERORTET_VOLL 0,25, UNSCHARF_K 3, UNSCHARF_FOTO_ANTEIL 0,5, UNSCHARF_SIGMA_PX 1,5.

## Messung auf der alten Liste (stein1212, ohne stoer_nah/Unschaerfe - die Spalten gab es nicht)
`fleck_stoerung.py` auf die 129 Eintraege: Modellfehler 59,06 von 61,19, Stoerung nur 2,13 (malerei 5 Flecken: #1 0,25 / #19 / #25 / #64 / #86; fremdobjekt #106/#107 mit Schwere 0). Das ist
die UNTERGRENZE: #2/#6 sind erst mit `stoer_probe` des naechsten Laufs erkennbar (alte Liste kennt die Pixel nicht mehr). Ehrlich: die Summe 61,19 ist damit NICHT als
'Modellfehler 59' zu lesen, sondern 'Stoerung noch weitgehend unbelegt'; die Zahl wird erst nach einem Lauf mit den neuen Spalten und einer Bildabnahme belastbar.

## (b) Tiefenprobe-Recall an #3, #5, #8 (Probe 'passt' bei allen drei)
Messung (abweichungen_tiefenprobe.json): #3 versatz 0,064, belegt 69/159 Abschnitte, 29 ueber Band 0,393 (0,42), Median |Versatz| 0,295; #5 versatz 0,051, 42/91, 5 ueber Band (0,12);
#8 versatz 0,028, 105/137, 6 ueber Band (0,06). Band: systematisch <= 0,128.
- **Ursache #3 (behoben):** `fleck_urteil` prueft NUR den gerichteten Versatz (Median tiefe/quer mit Vorzeichen). Wenn die Abschnitte nach beiden Seiten streuen (Kaesten, die nur
  stellenweise auf einer Fotokante sitzen), mittelt sich der Versatz weg. Neu: Streuung = Anteil belegter Abschnitte ueber dem Abschnittsband > Gegenprobe-Maximum
  `band.ueber_anteil_max` (0,272, aus 9 Gegenprobe-Kaesten, max g01_w1; Band `tools/tiefenprobe_rauschen.json` neu hergeleitet). Auf den 54 Kantenflecken: neu 'abweichung' nur #3 (2,48) und #99 (0,04, 9/11); alt 4 Flecken 0,81 -> neu 6 Flecken 3,33 Schwere.
- **#5 und #8 (nicht behebbar mit dieser Probe, Grenze):** die Probe misst den Versatz VORHANDENER Modellkanten gegen Fotokanten. #5 ist ein Formfehler (runde statt
  rautenfoermiger Krempe, Versatz 0,05 = Lage stimmt), #8 fehlende Modellkanten (Balkendecke statt Gewoelbe; Modellkante 'passt', die Fotokanten der Balken haben keine
  Modellkante). Recall der Probe an den drei Modellfehlern: **alt 0 von 3, neu 1 von 3.** Der Rest braucht die Gegenrichtung (Fotokante ohne Modellkante triangulieren) = Planschritt S04.
- Unbelegte Abschnitte (Anteil belegt) trennen nicht: #3 0,43, #5 0,46, #8 0,77 gegen Median 0,50 aller Flecken.

## WER165 / KET169
- **WER165** (Kameralage bei kleinen Spitzenteilen): fuer #5 geprueft - die drei genannten Fotos (087, 153905, 190) haben kamerarauschen 1-2 px, kamera_kante 0,05-0,09 m, und die Tiefenprobe an
  der Laterne findet keinen gerichteten Versatz (tiefe -0,05, quer +0,01 m). Die Kameralage ist NICHT die Ursache von #5 (Formfehler). WER165 selbst bleibt offen: `kam_px` ist ein
  Mass fuer das GANZE Bild (Himmelsumriss/Kante), ein seitlicher Versatz nur der Spitze steht darin nicht.
- **KET169** ist im Code behoben (Commit 67652e73c, M1, 10.12.: `kette_urteil.vorlauf_waehlen` nach Abstammung; Test `test_vorlauf_abstammung` gruen, auch hier gelaufen). Der Status in
  `tools/befunde_status.json` steht noch 'offen' - Beleg liegt vor, Schliessung per `tools/befund_status.py` (nicht von diesem Zweig). Rest: `kurzkette.py` Zeile ~339 (VORZIEHEN-PLAN) nimmt
  den juengsten Lauf nach Uhrzeit, aber nur fuer Befehle/Dauern, nie fuer ein Urteil.

## Grenzen / nicht geprueft
- Kein Lauf mit den neuen Spalten (Kette lief, keine GPU): `stoer_nah`/`unschaerfe` echt nur synthetisch geprueft; Schwellen sind Annahmen.
- Finder-Code geaendert -> `finder_version` (AST-Hash) wechselt: vor dem Merge gepaarte Messung (ein STL, Vorher/Nachher, Nullpaar, Schwere-Summe und Flecken je Ort muessen gleich sein, nur Spalten neu).
- Nachbardach (#7 oben) und Mischfleck-Anteile (#4/#7/#8) bleiben ohne Beleg; Bilder selbst angesehen: b001 (Kaesten auf dem Wandbild, dazu Fahrdraehte quer ueber das Bild und Modell-Fensterfelder), b002 (Fahne am Pfosten + verwackeltes Foto), b005 (Laterne: Punkte auf der Krempe, runde Krempe im Foto gegen rautenfoermige im Modell = Formfehler), b006 (kahler Baum, Punkte auf den Aesten); b003/b007/b008 nur aus dem Plan uebernommen.
