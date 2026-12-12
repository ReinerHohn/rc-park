# Verbindung zwischen zwei Koerpern aus Fotokanten (Unterast)  ← [kanten-messen](../kanten-messen.md) ← [PROJEKT.md](../../../PROJEKT.md)
> Klasse: zwei Modellkoerper mit Luft dazwischen, die Fotos zeigen die verbindende Flaeche (Anschlussdach, First zur Wand, Wange zwischen Pfeilern).
> Werkzeug `tools/verbindung_kanten.py` (Erkennung, Rueckprojektions-Tor, `--pruefen` Diagnose einzelner Strecken), Baustein
> `bauteile.verbindung_aus_kanten` (+ `verbundene_kanten`), Test `tools/test_verbindung_kanten.py` (Schnelltest). Zweig lueckenschluss-1208.
> Format: Datum · Was → ✓/✗/↺/ℹ · Ergebnis · Lehre.

## Gilt
- Ausloeser = Finder-Fleck (`abweichungen.json`, fehlt_kante/versetzt/fehlt_umriss/umriss_innen) -> Kiste um den Fleck (`kasten_aus_fleck`, Rand).
- Hypothesen-Sweep statt 2D-Zuordnung: Strecke Anker->Anker (Modelloberflaeche in der Kiste, Raster 0,18 m) durch Luft = Bruecke (Stufe 1); von deren
  Enden Strecken zu jeder Koerperflaeche (Kehle/Traufe, Stufe 2). Stuetzung je Foto = richtungstreue Fotokante, die KEINE Modellkante erklaert,
  bei freier Sicht (Verdecker = Modell-Render), MINUS kleinere Stuetzung auf den Parallelen +-6 px (Kante = Linie, Textur = Flaeche).
- Annahme: >= 3 stuetzende Fotos, >= 2 Blickwinkelgruppen (Gruppenschnitt), Mehrheit der sehenden. Rang = Summe (Stuetzung - 1/2) der sehenden Fotos.
  Grobsuche ohne Textur-Gegenprobe, die 25 besten werden verfeinert (8/4/2/1 cm, letzte Stufen mit Gegenprobe); Bruecke muss danach noch in Luft liegen.
- Streuung = Bootstrap ueber die Fotos mit Neu-Verfeinerung. Misst Wiederholbarkeit, NICHT systematische Fehler (korrelierte Videobilder).
- Baustein: nur verbundene Kanten (gemeinsames Ende oder parallel + Viereck in Luft), Huelle, Enden bis in den Koerper gezogen + 0,10 m; ebene Gruppe
  -> Platte Druck-Mindestdicke (ANNAHME im Beleg). Tor: Kanten-F1 im Mittel besser UND in der Mehrheit der Fotos besser, sonst Fotoauftrag mit Standpunkt.
- 12.12. FLECK -> GESTALT (Zweig fleck-gestalt-1212, KET184/MM35, Test `tools/test_fleck_gestalt.py`): `luecken_aus_kanten.fleck_auswahl` nimmt Finder-Flecken
  (FRAGT, Klasse modell, Schwere >= Rauschband band.summe_schwere, nicht EINEM sicher zugeordneten Bauteil gehoerig) und beschriftet
  "Verbindung fehlt zwischen <A> und <B>" (beruehrte Netzkomponenten >= 1 m, sonst Elemente unter den Fleckpixeln). Ausgewaehlte Flecken BAUEN
  (RCPARK_LUECKEN_FLECK_BAUEN=1), Kanten-Kandidaten bleiben 'baubar'. Kante nur, wenn sich die Sehebenen der stuetzenden Fotos >= 8 Grad schneiden
  (`verbindung_kanten.schnittwinkel`). Danach GEPAARTES TOR (`gepaart_tor`, Unterbefehl `gepaart`; Kurzkette `luecken_gepaart_kurz`, gesamtkette nach
  dem Finder): Finder auf STL ohne/mit Teil, gleicher Fotosatz; Teil bleibt nur, wenn die Fleck-Schwere im Kasten sinkt und kein neuer Fleck ueber dem
  Band entsteht, sonst 'gesperrt' + "FORMAUFTRAG OFFEN" + `luecken_gesperrt.json` (Kasten wird kein Kandidat mehr).

- 13.12. LUFTKANTE NUR MIT AUFLOESBARER TIEFE (`verbindung_kanten.textur_probe`): Luftproben je stuetzender Ansicht k auf die Flaeche dahinter
  zurueckprojiziert; in jeder anderen Ansicht j zaehlt eine Probe nur, wenn Luft- und Flaechenpunkt >= 10 px auseinander liegen (VERSATZ_PX + 2 TOL_PX).
  Annahme nur, wenn die Mehrheit der Fotopaare (>= 2) so trennt UND die Flaeche die Fotokanten nicht erklaert (Anteil < 0,5). Nullkontrolle im Schnelltest.

## Versucht
- 13.12. · Ursache Schein-Koerper gemalte Quaderwand (test_luecken_nullkontrolle) → ✓ · Stufe-1-Bruecken von der Wand 0,24-0,61 m in die Luft, gestuetzt nur
  von 2 nahen Sehgruppen (az 40/72, 43/75, 106/134): N1/N5/N6/N7 Flaechen-Erklaerung 0,59-1,0 bzw. Parallaxe Luft/Flaeche nur 1,8-7,3 px (N7) in allen
  Paaren - die Fotokante ist die Fuge AUF der Wand. Echtes Dach: Erklaerung 0,125, Parallaxe 5-108 px. Erst Median je Paar + Mehrheit → ✗ (echte Traufe
  dicht an der Wand nur 20/56 Paare, Teil halbiert, gepaartes Tor sperrte) → je Probe. Q3 legte die Nullstelle auf die ECHTE Traufe der Szene mit Dach
  (8/8 Fotos, Erklaerung 0,07) → Q3 mit Fotos ohne Dach (N3-Klasse). Schnittwinkel (12.12.) allein half nicht (Schein 38 Grad).
- 12.12. · Attrappe Anschlussdach nur aus Finder-Fleck → ✓ · gebaut 2,96 m3, F1 0,72 -> 0,74 (18/20); gepaart: richtiges Teil Kasten-Schwere 1,18 -> 0;
  dasselbe Teil 1,2 m zu hoch -> 2 neue Flecken (S 2,46/2,01) -> gesperrt. Schnittwinkel: Kameras laengs der Kante 0 Grad, verteilt 82 Grad.
- 08.12. · Synthetik Dach-First + Wange + Nullkontrollen + Gegenprobe eine Gruppe + Quadertextur (Treffer + Nullkontrolle) → ✓ · First z 12,19
  (Wahrheit 12,2, Bootstrap-Std 0,007 m), F1 0,631->0,682; Wange F1 0,664->0,786; Wangen-Dicke y-Lage nur +-0,25 m (Blick nur von vorn).
- 08.12. · Rang nach Zahl stuetzender Fotos → ✗ schraege Nachbar-Hypothesen gewannen · Lehre: Widerspruch der sehenden Fotos gehoert in den Rang.
- 08.12. · Oberflaechenproben je Dreieck gedeckelt → ✗ Wandpunkte galten als Luft · Lehre: Dreiecke vor dem Beproben auf die Kiste zuschneiden.
- 08.12. · Huelle aus First + zwei Kehlen ohne Traufen → ✗ Rueckprojektion schlechter · Lehre: Kiste muss die Traufen enthalten; Tor entscheidet.
- 08.12. · Echtlauf Schwabentor ohne Textur-Gegenprobe → ✗ 394 Schein-Bruecken vor Quadern/Fahrdraht, Keil 1,8 m3 aus unverbundenen Kanten ·
  Lehre: Gegenprobe Parallele + nur verbundene Kanten + Luft nach Verfeinern. Mit GROESSERER Nebenstuetzung starb alles (0 von 25) -> kleinere Seite.
- 08.12. · Echtlauf Schwabentor final (110 Fotos frei, 3 Sehgruppen nur von unten/Strassenhoehe: az 11/+8, 129/-25, 158/-19 Grad) → ↺ · eine Bruecke
  z 14,10-14,15 von der Kegelspitze zur Wand (33 von 55 sehenden, 28 Videobilder aus 3 Videos), V3-First z 13,3 hat 0 Stuetzung mit Gegenprobe;
  Tor gebaut (F1 0,339->0,344, 95/97 Fotos besser), aber Foto 047 bestaetigt die Linie nicht sichtbar · Lehre: nutzte nur 452 'gut'-Kameras.
- 08.12. · Wiederholung mit ALLEN 1319 Kameras (`--alle_kameras`, flaeche_ortho.kameras_laden; 675 im Bild, 275 freie Sicht, je Quelle max 12 ->
  147; frei: handy 55, eigen 68, commons 45, video 97; Hoehenwinkel -50..0, keine Kamera ueber der Kiste) → ↺ · beste Bruecke z 14,08-14,14,
  Firsthoehe je Sehgruppe (az 353/129/158/178) 14,11-14,14 = Spannweite 0,025 m, aber Stuetzung 28/57 (Quote 0,49 < 0,5), nur 2 von 4 Gruppen mit
  Mehrheit -> verworfen, nichts gebaut. Die 33/55 des Piloten trugen 28 Videobilder; mit Quellen-Grenze kippt die Mehrheit. Lehre: Hoehe konsistent,
  Existenz nicht belegt; von unten liegt die Linie im Bild auf Kegelsilhouette/Wand (Modellkante erklaert sie). Ablehnungsgrund jetzt in info.verworfen.
- 08.12. · MODELL_PX-Streichung pauschal (3 px) gegen fein (Lage <= 1 px UND Richtung <= 5 Grad) gegen aus (`MODELL_MODUS`, Versuch
  `tools/versuche/verbindung_modellpx_1208.py`, Daten /media/oem/rcdaten/tmp/luckenschluss_1208/aus_modellpx/) → ✗ Hypothese widerlegt ·
  Bruecke 14,1 (120 Ansichten): pauschal 21/47 (0,45, 2 Gruppen-Mehrheiten), fein 13/47 (0,28, 1), aus 13/47 (0,28, 1) - ohne Streichung
  zieht die Textur-Gegenprobe mehr ab (Kegelsilhouette liegt auf der Parallelen). Schein-Bruecken in 8 Nullkontrollen (K1N, K1G, K2N, K1T2,
  Nordwand Uhr/Torbogen, Westwand Mitte, Dachfuss Nord, Dachfuss West): pauschal 0, fein 8 (K1T2 3 + gebaut, Nordwand 3, Dachfuss Nord 2),
  aus 8. Lehre: die Streichung schuetzt vor Schein-Bruecken entlang gebauter Kanten; Standard bleibt pauschal. Widerspruch kommt aus Gruppe
  az 353/el -6 (Kiste klein, Fassade dahinter) und az 164 (Kamera sichtbar versetzt: Modell-Kugel neben der echten), nicht aus MODELL_PX.
  Nebenbefund: pauschal mit 120 statt 147 Ansichten nimmt 2 Kurzkanten (0,4-0,5 m, z 11,6-12,0 an der Wand) an, Tor knapp (+0,002, 45/47)
  -> Annahme haengt von der Ansichtsauswahl ab; nicht gebaut.
- 08.12. · Gruppen-Konsens statt Quote ueber alle (`ANNAHME = "gruppen"`, `gruppen_konsens`: je Sehgruppe eigene Verfeinerung, Gruppe traegt bei
  Mehrheit IHRER sehenden Fotos, >= 3 tragende Gruppen mit Strecke <= 3 cm / 3 Grad; `--konsens`) → ✗ · Nullkontrollen 0 Schein-Bruecken (alle 8),
  aber auch 0 Treffer in den synthetischen Wahrheiten K1/K2/K1T (3 Gruppen a 3 Fotos: 3 cm/3 Grad je Gruppe nicht erreichbar). Treppendach-
  Bruecke: tragend nur az 134 (7/14, z 14,12->14,21) und az 158 (8/16, z 14,19->14,03), nicht deckungsgleich; az 353 2/7, az 164 2/5, az 187 n 2
  -> Konsens 1. Lehre: Regel zu streng fuer Kleingruppen und trennt hier nicht; Firsthoehe je Gruppe gleich, Neigung je Gruppe nicht.
- 08.12. · LINIEN -> FLAECHEN mit Testorakel (Zweig flaechen-orakel-1208, `tools/versuche/flaechen_orakel_1208.py`, Daten
  `/media/oem/rcdaten/tmp/flaechen_orakel_1208/`): unerklaerte 3D-Fotokanten in der ganzen Kiste (Raster 0,3 m, 1,4 Mio Hypothesen, 111 Zeugen-Ansichten
  aus allen Kameras), Ebenen aus koplanaren Segmentpaaren -> CGAL KSR (GPL, nur Test) → ✗ · Synthetik Satteldach 17 Kanten: KSR exakt (Volumen 3,90,
  geschlossen; nur mit Ausduennung+5 mm Rauschen, lambda 0,3). Treppendach: 20 Segmente (9 streng), streng 0 koplanare Paare; locker 7 Flecken/5 Ebenen
  -> offener Koerper (11 Polygone), ragt ueber den Kegel in die Luft, Tor F1 0,3604->0,3614 aber nur 52/107 Fotos besser = nein. Nullkontrolle N3
  Dachfuss Nord: 9 strenge Segmente (Galerie-Textur) -> Schein-Koerper aus 1 Ebene, BESTEHT das Tor (0,4689->0,4762, 13/22) = Orakel unsicher;
  N1/N2/N4 ohne Koerper. Ursache: zu wenige und verstreute Linien (Treppendach-Kanten nicht koplanar paarbar, Streuung > 5 cm), Textur-Linien an
  echten Waenden; KSR braucht dichte Ebenen-Stuetzung, die 20 Linien nicht liefern. line-surface-reconstruction (Langlois 3DV 2019) nicht gebaut:
  MOSEK-8-Lizenz + CGAL 4.11 + Ebenenanordnung nur als Binaer-.a (CC-BY-SA), Code GPL-3.
- 08.12. · FREIRAUM AUS SEHSTRAHLEN als UND-Tor neben der Rueckprojektion (Zweig freiraum-tor-1208, `tools/sehstrahl_freiraum.py`, Test
  `tools/test_sehstrahl_freiraum.py`, Echtlauf `tools/versuche/freiraum_1208.py`, Daten `/media/oem/rcdaten/tmp/freiraum_1208/`): Modellkanten OHNE das
  Teil, im Foto bestaetigt (<= 2 px richtungstreu, Zufall per +-6 px quer) = Kamera sieht diesen Punkt -> Strecke frei; Durchsicht = Ueberschuss hinter
  dem Teil / Ueberschuss im Freien, Median ueber Zeugen-Kameras >= 0,5 = schein, zu wenige Strahlen = ungesehen (sperrt auch). → ✓ teils · Echt 11/11
  wie verlangt: echte STL-Teile (Kegel, Vorbau, Traufkasten 0,41 knapp, Gesims, Laterne, 2 Wandstuecke) offen, KSR-Treppendach schein (1,03),
  Luft-Quader schein (1,92, nur 3 Zeugen); N3 nur UNGESEHEN (39 Strahlen, Leiste liegt auf einer Fotolinie unter der Galerie, verdeckt fast nichts)
  -> abgelehnt nur ueber "ungesehen sperrt". Zweite Punktquelle Mehrblick (Fotokanten auf der Modellflaeche, Tiefen-Gegenprobe +-0,3 m) → ✗ schlechter
  (Traufkasten/Laterne falsch schein, N3 ok) - nur Option. Lehre: Freiraum sieht nur Teile, die Hintergrund mit Kanten verdecken.

## Offen
- Freiraum-Tor: in `luecken_aus_kanten.kiste_pruefen` (Zweig bruecke-stufe-1208) nach `tor(...)` `sehstrahl_freiraum.und_tor` aufrufen (Hauptsitzung);
  Schein-Teil flach auf einer Flaeche (N3) braucht ein anderes Merkmal (Kante nur Textur: Gegenprobe Tiefe/Parallaxe der Kante selbst).
- Treppendach: Firsthoehe 14,1 konsistent ueber 4 Gruppen, Existenz knapp unter Mehrheit; MODELL_PX ist NICHT die Ursache (08.12.). Im Bild
  (eigen 153501, 153212) liegt die gruene Linie auf der Dachkante; Gruppen-Konsens traegt sie auch nicht (2 von 3 Gruppen, 08.12.). Hebel: versetzte Kameras (Pose-Fehler) und zu kleine Kisten als "sieht" nicht
  zaehlen, Fotoauftrag (Az 105, Hoehenwinkel +40) - Entscheidung Koordinator/Nutzer.
- Annahme stabil gegen Ansichtsauswahl machen (Wiederholung mit Teilmengen, nur annehmen, wenn in der Mehrheit der Teilmengen).
- Nicht-konvexe Verbindungen (Kehle + Gaube) baut die Huelle falsch -> Tor verweigert; braucht Flaechenzerlegung je Kantenzyklus.
- (erledigt 09.12., s. Kreislauf unten) Kurzketten-Stufe = `bauplan_luecken`; Freiraum-Tor eingebaut.
- Treppendach 09.12.: alle Tore bestanden, nur die Nullkontrolle (N1 Suedwand z 8,8, 3 Schein-Linien auf Quaderfugen unter dem Drachenbild) sperrt.
  Entscheidung offen (Koordinator/Nutzer): Nullkontrolle auf die GANZE Entscheidung umstellen (Schein = Null-Kandidat, der Koerper + 3 Stichproben +
  Tor + Freiraum besteht) statt auf Stufe-1-Linien - dann wuerde K1 gebaut. Ohne Entscheidung bleibt ABW138 'unsicher' + Fotoauftrag.
  Stand 09.12. spaet: umgesetzt als Option, Synthetik ROT (2 Schein-Koerper auf Textur, s. Versucht) -> Standard bleibt alt; offen: Merkmal Textur vs. Teil.

## Kreislauf Finder-Fleck -> Teil -> Fleck weg 09.12. (Zweig verbindung-stufe-1208, Test `tools/test_verbindung_kreislauf.py`, Daten `/media/oem/rcdaten/tmp/verbindung_stufe_1208/`)
- Neu in `luecken_aus_kanten`: Eingang Befund-Register (offene Befunde mit `ort`, `--register/--befund`, immer zuerst, `befund_id` im Ergebnis);
  `kiste_wachsend` (Kanten-Endpunkt < 0,35 m an einer Kistenseite -> Kiste = Kanten-Huelle + 1,5 m, max 2 Runden); Freiraum-UND-Tor (`schein` sperrt,
  `ungesehen` nur Vermerk); Fotoauftrag auch nach Herabstufung durch die Nullkontrolle. `verbindung_kanten.fotoauftrag`: Standpunkt nur, wenn die
  getroffene Flaeche von vorn gesehen wird (`FOTO_FLAECHE_COS` 0,25).
- 09.12. · Synthetik Anschlussdach nur aus Finder-Fleck (ohne Kantenstufe) → ✗ dann ✓ · Fleck-Kiste (Mitte +- 1,5) schnitt die Traufe ab: Kanten Quote 0,92,
  Tor ROT (F1 0,678 -> 0,655, 5/21) -> mit wachsender Kiste gebaut (2,18 m3, wasserdicht, F1 0,709 -> 0,713, 14/19), Finder-Kastensumme 1,18 -> 0,00.
  Lehre: Kiste aus Fleckmitte ist zu klein fuer ein Teil; sie muss den gefundenen Kanten folgen. Breite 2,58 statt 3,0 m (Huelle innen).
- 09.12. · Freiraum als hartes UND-Tor ('ungesehen sperrt') → ✗ · echtes Anschlussdach in test_luecken_aus_kanten = ungesehen (1 Zeuge, 39 Strahlen):
  hinter einer Verbindung liegt die Wand. Lehre: fuer Verbindungen sperrt nur 'schein'.
- 09.12. · Probelauf-Fotoauftrag (08.12.) schlug Standpunkt x -2,2 y 9,8 vor = IM Turm (Kistenmitte auf der Wand, Strahl traf die Wand von hinten) → ✓ behoben.
- 09.12. · Echtlauf Treppendach (STL kurz_20261208_220518, Eingang Register ABW138, 1319 Kameras, 256 s) → ↺ · Kandidat K1 First z 14,05-14,15 vom
  Kegelknauf zur Wand + Kehle bis z 12,9: Quote 0,47/0,51/0,50, Tor ok in allen 3 Stichproben (F1 0,356 -> 0,361, 155/168 besser), Freiraum ok (54 Zeugen,
  5 Gruppen), Koerper 0,66 m3 wasserdicht - aber Nullkontrolle N1 3 Schein-Linien (Quaderfugen) -> nicht gebaut. Bilder `treppendach/bilder/K1_*`: gruener
  Koerper liegt auf dem dunklen Anschlussdach zwischen Knauf und Wand. Mit STL 184817 war das Tor am 08.12. noch ROT (F1 0,3576 -> 0,3566).
- 09.12. · Nullkontrolle = Schein-KOERPER der ganzen Stufe statt Erstsuch-Linien (Koordinator-Entscheidung, Bedingung: 0 Schein-Koerper auf >= 6 Nullstellen,
  beide STL) → ✗ schon in der Synthetik · `tools/test_luecken_nullkontrolle.py` (gemalte Quaderwand, 5 benannte + 2 automatische Nullstellen): alte Zaehlung
  27 Linien, neue 2 Schein-KOERPER (N1 0,48 m3, N5 0,18 m3), beide mit allen 3 Stichproben gruen (F1 +0,012/+0,015, 9/11 bzw. 6/12 Fotos besser) und
  Freiraum 'ungesehen' (1 Kameragruppe). Das echte Dach K1 ist ebenso 'ungesehen' (6 Zeugen, 1 Gruppe) -> 'ungesehen sperrt' wuerde es mit toeten
  (s. Zeile oben). N6/N7 (gross, 1,3-3,5 m3) faengt Freiraum 'schein'. Folge: alte Zaehlung bleibt Standard, neue nur `RCPARK_LUECKEN_NULL_KOERPER=1`,
  Test bewusst ausserhalb des Schnelltests (rot). Echt-STL-Lauf mit 8 Nullstellen nicht gerechnet (Kette int1209b lief). Diagnose `null_diag.log`.
  Lehre: Tore + Freiraum unterscheiden flache Textur-Schein-Koerper NICHT von einem echten kleinen Anschlussteil; Kandidat fuer ein Unterscheidungsmerkmal:
  Segmente der Schein-Koerper stehen fast senkrecht zur Wand (Tiefe 0,35-0,5 m, Richtung = Sehrichtung = schlecht bestimmte Triangulation).

## Zeugenfilter 08.12. (Zweig kamera-zeugen-1208, `tools/test_kamera_zeugen.py`, Daten `/media/oem/rcdaten/tmp/kamera_zeugen_1208/`)
- Klasse: Foto zaehlt als Zeuge, obwohl Kameralage falsch oder Stelle nicht aufloesbar. Neu in `verbindung_kanten`: `lage_guete` (Anteil Modellkante <= 2 px auf richtungstreuer Fotokante, Lage 0 gegen beste Verschiebung +-12 px; versetzt = Versatz > TOL_PX und Gewinn >= LAGE_GEWINN 0,10), `zeuge`/`zeugen_filtern` (vor Quote/Gruppen/Rueckprojektions-Tor), `kiste_sichtbar` (Groesse, px/m >= TOL_PX/LUFT_M = 25, Mittelpunktstrahl frei), Ansicht mit leerem Modell-Render wird verworfen (nie still). Schalter `ZEUGEN_FILTER`.
- Synthetik: 5 px versetzte Kamera erkannt (9/9, richtige 0/9), First-Quote 0,50 -> 1,00; K1/K2/K1T gefunden, K1N/K2N/K1T2/K1G ohne Schein-Bruecke. Echt (STL kurz_20261208_175646): 4 Nullkontroll-Kisten 0 Schein-Bruecken vorher/nachher.
- Treppendach-Bruecke (feste Lage): alle 284 Ansichten 0,42 -> 0,46; Quelle <= 12: 0,44 -> 0,50; Standardstichprobe (120) 0,47 -> 0,54, verfeinert 25/43 = 0,58, gebaut, Tor 0,3604 -> 0,3629 (89/101 besser) -> ✗ NICHT ROBUST BELEGT (Quote haengt an der Stichprobe, nur 2 Sehgruppen mit Mehrheit, Nordgruppen stuetzen nicht).
- IMG_20261128_113731 (Modell-Kugel neben der echten) wird von der lokalen Lage-Guete NICHT erkannt (Gewinn 0,014, Profil flach: Fehler nur am nahen Tuermchen/Bildrand, Turmwand passt). Nur-Umriss-Lage findet ihn (24 px, Gewinn 0,54), meldet aber auch 153501/153212 (4 px, 0,17) -> nicht uebernommen; offen: Lage je Tiefenschicht/Bildrand (k1).
- Klasse 'grob' (Handy 435: gut 16/grob 394/schlecht 25): rms_px haengt NICHT an der Aufloesung (r = -0,09), Verdacht widerlegt. Vorschlag (nicht umgesetzt, Finder-Codehash): Grenze auf der Wand gut <= 2 cm / schlecht > 4 cm -> 279/137/19; 113731 bliebe grob (3,4 cm), SfM-RMS sieht dessen Versatz nicht.

## Kettenstufe `bauplan_luecken` 08.12. (Zweig bruecke-stufe-1208, `tools/luecken_aus_kanten.py`, Test `tools/test_luecken_aus_kanten.py`)
- Nutzer 08.12.: "Bruecke" ist ein Spezialteil (nur Schwabentor) - die Stufe sucht GENERISCH Luecken. Bruecke/First/Wange/Platte sind nur Ausgabe-Klassen.
- Eingang = UNERKLAERTE Fotokanten: Kantenpunkte der Kantenstufe (`<daten>/kanten/sweep.npz`) weiter als tol = max(2 x LUFT_M, 3 x Median-Abstand)
  von der Modelloberflaeche (Rauschmass aus den Daten), Buendel (Radius 0,35 m, >= 12 Punkte, >= 3 Referenzfotos, nahe Buendel vereint), Kiste =
  Buendel + naechste Modellflaechen; dazu Finder-Flecken (fehlt_kante/versetzt/fehlt_umriss/umriss_innen). Reihenfolge Fleck+Kanten, Kanten, Fleck allein.
  Je Kiste Strecke/Flaeche Anker->Anker auf beliebigen Modellflaechen (`verbindung_kanten.erkennen`), Baustein `verbindung_aus_kanten`.
- ALLE Kameras (Zeile `KAMERAS geladen x von y`), drei Stichproben (alle / Standard 12 je Quelle + 120 / 12 je Quelle); Bau nur, wenn in ALLEN drei
  Quote >= 0,45 je Kante UND Rueckprojektions-Tor (F1 im Mittel + Mehrheit der Fotos besser) UND eingebaute Nullkontrolle (>= 2 automatisch gewaehlte
  Stellen mit nur ERKLAERTEN Kantenpunkten, >= 4 m von jedem Kandidaten) 0 Schein-Kandidaten. Sonst Befund `luecke_unsicher`/`luecke_nicht_belegt` mit
  Fotoauftrag, `unerklaert_ohne_anker` (Fremdobjekt/freistehend), `luecke_nicht_geprueft` (Laufzeitgrenze `RCPARK_LUECKEN_KISTEN`, Standard 4).
- Verdrahtung: gesamtkette nach dem letzten Bau, vor neben_details/Bestand-Tor/Bauweise-Bilanz; Teilbau/Kurzkette immer (`bauteil_schleife.IMMER`);
  misst auf dem Modell OHNE alte Teile (Bau mit `OHNE_LUECKEN=1`), Generator `bauteile.luecken_aus_json` (letzter Bauschritt), Kurzkette Zeile
  `KURZKETTE LUECKEN`, Feld `luecken`, fehlendes JSON = `KURZKETTE AUSGABE FEHLT`.
- KOERPER statt Keil (Nutzer 08.12.: Treppendach ist ein Gebaeudeteil, der 4-Flaechen-Keil 1,5 x 1,7 x 0,15 m war nur die gemalte Kante):
  `bauteile.koerper_aus_kanten` - Kanten bestimmen die sichtbare Flaeche, je Kantenprobe (0,25 m) naechster Modellflaechenpunkt + Lot nach unten
  (<= 3 m, 0,1 m eingebunden) = Rueck-/Unterseite, konvexe Huelle (wasserdicht), Mindestmass 0,8 mm H0; Tor zusaetzlich FLAECHENRAND-Probe (neue
  Modellkanten des Koerpers tragen Fotokante haeufiger als +-6 px daneben, Mehrheit der Fotos). STL je Koerper in `<audit>/luecken_teile/` (mm, 1:87).
- Grenzen (als Befund gemeldet, nie gebaut): einzelne Linie ohne zweite verbundene Kante, nicht-konvexe/gekruemmte Teile (Huelle -> Tor rot),
  Flaechen ohne Kantenkontrast, Teile ohne Anker am Modell. Kandidaten-Kisten koennen sich ueberlappen (je Kiste gegen das Modell ohne Teile gemessen).
- 08.12. · Synthetik (Anschlussdach, Fahrdraht, 2 Nullstellen) → ✓ · Kandidat nur aus unerklaerten Kanten (ohne Fleck), gebaut Klasse dach, F1 0,668 ->
  0,720 (15/17 besser) in allen 3 Stichproben; ohne Dach im Foto: Fleck geprueft, nichts gebaut, Befund; Fahrdraht 4 m vor dem Turm = ohne Anker.
- 08.12. · Probelauf Stufe einzeln (Daten `/media/oem/rcdaten/tmp/bruecke_stufe_1208/`) → ↺ · Schwabentor (kurz_20261208_184817, 1319 von 1351
  Kameras, 54498 Kantenpunkte, tol 0,245 m, 8333 unerklaert, 62 Kandidaten, 5 geprueft, 41 min): 1 alle Tore bestanden = Fahrdraht-Ausleger an der
  Nordwand (FREMDOBJEKT, Bild) -> Bauen jetzt standardmaessig aus (`RCPARK_LUECKEN_BAUEN=1`), 1 unsicher (Dachfuss NW, alle 0,44), 3 nicht belegt;
  Nullkontrolle 2/2, 0 Schein. kaufhaus_gk2 (1067 Kameras, 38020 Punkte, 11 Kandidaten, 2 geprueft, 10 min): Erker-Keil unsicher - Quote alle 0,12 /
  Standard 0,60 / je Quelle 0,25 (die Stichprobenregel faengt genau diese Abhaengigkeit), 1 nicht belegt, Nullkontrolle 2/2, 0 Schein.
  martinstor_gk: Kantenstufe nur 124 Punkte -> 0 Kandidaten (Eingang fehlt, kein Befund der Stufe). Lehre: Rueckprojektion + Flaechenrand trennen
  ein echtes Fremdobjekt mit echten Kanten NICHT von einem Gebaeudeteil; Speicher bis 3,6 GB (Kaufhaus, 245 Ansichten).
- 08.12. · Treppendach-Diagnose (`--auch_bei`, Kiste um die Stelle des Flecks, 190 Ansichten) → ✗ nicht gebaut · Koerper 0,64 m3, 0,47 x 1,76 x 2,22 m
  (5,4 x 20,3 x 25,5 mm H0), 28 Flaechen, wasserdicht; Quote alle 0,46 / Standard 0,52 / je Quelle 0,48 (>= 0,45), Flaechenrand 156/174 besser, aber
  Kanten-F1 im Mittel in allen drei Stichproben SCHLECHTER (0,3576 -> 0,3566; nur 100/182 besser) -> Tor rot, Befund luecke_unsicher. Bild: Koerper sitzt
  auf der Kegel-Ostseite bis zur Wand; die vielen Quaderkanten der Hauptturmwand dominieren den F1 der Kiste.
