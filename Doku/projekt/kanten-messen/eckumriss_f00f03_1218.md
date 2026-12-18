# Eckumriss Turmecke f00/f03 oben (P0-C, 18.12.2026)  ← [kanten-messen](../kanten-messen.md) ← [PROJEKT.md](../../../PROJEKT.md)

Befund (Agent randzone-eckquader-1218): an der Ecke f00/f03 z 29-36 steht die Modell-Aussenkante 20-35 cm im Himmel neben der Turmkante
(IMG_20261106_113205). Frage: welche Formklasse hat die Ecke? Stand kurz_20261217_164222, STL f456c650. Werkzeug `tools/eck_silhouette.py`
(neu), Test `tools/test_eck_silhouette.py` (Nullkontrolle Modell = Wahrheit: delta 0,3 mm; Dosis Absatz 0,25 m -> Eckpunkt aus den Fotos +-0 cm;
Modell +0,10 m -> delta 0,134 diagonal; Streifenhintergrund verworfen).

## Verfahren
Je Kamera (Originalfoto <= 1,5 cm/px) und Hoehe: Ecke ist Umriss gegen Himmel/Untersicht -> Farbkante (Lab) auf einer Geraden quer zum Blick ->
Tangente im Grundriss. Alle Tangenten eines Hoehenbandes robust geschnitten = triangulierter Eckpunkt (scharfe Ecke: Tangenten laufen durch einen
Punkt, Seitenreste ohne Gegenversatz). Gleiches mit den Modell-Tangenten = Gegenprobe. Blicke < 15 Grad zu einer Wand ausgeschlossen.

## Messung (alle vier Turmecken, Daten /media/oem/rcdaten/tmp/eckumriss1218/sil_*_vorher.json, eckpunkte.json)
- NO (f00/f03): unten z 23-28,4 Foto (3,045 / 21,376) sd 2 cm, 72 Tangenten (38 + 34 je Seite), Rest MAD 5,7 cm; oben z 29-34,8 (2,815 / 21,179)
  sd 3-4 cm, 56 Tangenten, Rest 10 cm. Kette (3,20 / 21,45) in beiden Baendern (lotrecht). Stufe oben-unten (-0,23 / -0,20).
- NW (f03/f01): unten (-8,052 / 20,651), oben (-7,812 / 20,551); Kette (-8,00 / 20,99). Stufe (+0,24 / -0,10).
- SO (f00/f02): unten (3,313 / 9,586), oben (2,97 / 9,386), Rest 11-15 cm; Kette (3,55 / 9,66). Stufe (-0,34 / -0,20) - f02 nach AUSSEN?
- SW (f02/f01): oben nicht messbar (25 Tangenten, Rest 0,375 m, 5 Linien auf einer Seite).
- Stufenhoehe: delta je 0,5 m springt zwischen z 28,5 und 29,5 (NO Seite+: 0,05 -> 0,12 -> 0,29), Gesims-Dip z 28,0-28,5; Fotos zeigen
  rustizierten Unterbau mit Gesims/Wasserschlag bis ~z 28,8, darueber verputztes Obergeschoss mit glatten Ortsteinen, Ecke zurueckgesetzt
  (`uebergang_ne.jpg`, `blick_ne.jpg`).
- Eckwinkel aus den Eckpunkten (NO-SO / NO-NW): 87,4 Grad oben, 87,6 unten; Kette 89,4 (SO-Ecke unsicher, Rest 15 cm).

## Formklassen
- scharfe Ecke: JA (beide Segmente; Seitenreste +0,02/-0,02 m oben, -0,01/-0,03 unten; Synthetik: Fase wuerde gegensinnige Seitenreste geben).
- zusaetzliche Flaeche / Fase / Rundung: ausgeschlossen (Seitenreste < 3 cm, Fotos zeigen eine Kante).
- Vorlage: entfaellt.
- Kamerapose 113205 falsch: ausgeschlossen - 113205 oben +0,44 m, Nachbarn gleicher Blickrichtung aus 4 anderen Sitzungen +0,41/+0,41/+0,42/+0,41
  (113128, 120709, Commons 818, 113231 +0,57 / 113233 +0,56 bei az 321); Uhrring/Fensterbogen im Abnahmebild Zeile 1 decken sich mit dem Foto.
- WANDLAGE: JA, zwei Anteile: (a) ABSATZ ueber dem Gesims: Obergeschoss je Wand 0,10-0,35 m zurueck (f00 0,23/0,34, f03 0,20/0,10, f01 0,24/0,00?);
  (b) auch UNTER dem Gesims steht die Kette 0,15-0,34 m vor den Foto-Ecken (f00 an NO 0,17, an SO 0,24; f03 an NW 0,34), V3 dort <= 5 cm.
  turm_massliste.gegenprobe 'silhouetten_wandecken' meldet dasselbe seit langem (0,38-0,56 m je Ecke) - nur Bericht, nie Tor.

## Warum die Kette es nicht baut
`turm_vektor.absatz_je_wand` (ABW109) sah die Stufe in den Silhouetten (f00 -0,17, f01 -0,21, f03 -0,11), baut aber nur bei Einigkeit mit dem
Kanten-Sweep der Wandflaeche: f00 Sweep fehlt, f01 Sweep -0,04 -> 'strittig'; f03 beide roh -0,13/-0,14, Anzug-Abzug (c_z aus Baendern ausserhalb
des Fensters) -> 'anzug'. Die Wandlage selbst (wandlage_fotokanten, Median der Sweep-Punkte ueber die ganze Hoehe) widerspricht den Eck-Tangenten.

## Entscheid 18.12.: NICHT gebaut
Ursache eindeutig (Absatz + Wandlage, Ecke scharf, Pose ok), aber das Mass je Wand nicht: f00 an NO 0,23 gegen SO 0,34 (2 sigma), f02 laut SO nach
aussen (unplausibel, Rest 15 cm), SW oben nicht messbar; ABW107/108 (globaler Absatz) hatte den Finder verschlechtert. Bauen braucht zuerst den
Entscheid "welche Quelle bestimmt die Wandlage: Eck-Tangenten oder Flaechen-Sweep" (beide Fotokanten, 0,15-0,34 m uneinig).
FOTOAUFTRAG: Suedseite (f02) beide Ecken z 26-36 schraeg von aussen (je Ecke 3 Standpunkte 30-60 Grad zur Wand, Himmel hinter der Kante,
<= 1,5 cm/px, d. h. ab ~25 m mit 2-3x Zoom), dazu Westseite SW-Ecke oben (Treppenturm verdeckt flache Blicke).

## Nachtrag 18.12. nachmittags: Wandlage aus Eck-Silhouetten gebaut (Entscheid Hauptsitzung)
Entscheid: Fuer den Turmschaft gilt die Eck-Silhouette als Quelle der Wandlage VOR dem Flaechen-Sweep, wo belastbar; Sweep = Rueckfall/Gegenprobe.
Umsetzung (Zweig eckumriss-f00f03-1218):
- `tools/eck_silhouette.py --turm audit/turm_massliste.json` misst alle Turmecken, sucht EINE Absatz-Grenze (Stufen-Anpassung delta(z) je Ecke,
  nur Ecken mit Sprung >= 0,10 m, einig +-1 m) und Eckpunkte je Band unten [zg-5,6, zg-0,6], oben [zg+0,6, Umgang-1] -> `audit/eck_silhouette.json`.
- `tools/turm_vektor.py` `eckwand_baender`: Band je Wand nur, wenn beide Ecken einen Eckpunkt haben (>= 3 Tangenten je Seite, Rest-MAD <= 0,12,
  sd entlang n <= 0,05) und beide Lagen bei fester Wandnormale einig sind (|c1-c2|/2 <= Rest-MAD). Unten -> Wandebene c (Ecken neu),
  oben -> Absatz je Wand (`eckwand_absatz`, Vorrang vor absatz_je_wand). `eckwand_korrekturen`: wl_<f> wird angenommen=false, ek_<f> traegt die
  neue Lage (Fenster/Relief/Ortsteine/Uhr folgen). Schalter `RCPARK_ECKWAND=0` = alter Weg. Test `tools/test_turm_eckwand.py` (Schnelltest).
Messung (Bestand f456c650, 143/112 Fotos je Ecke): Grenze z 28,5 (NE 29,0, NW 28,0; SO/SW ohne Sprung).
Entscheid je Wand/Band:
- f00 unten GESETZT: c 3,627, Versatz -0,156 m, Rest 0,024 <= Streuung 0,09.
- f00 oben Bestand: SO oben Rest-MAD 0,23 (keine Ecke).
- f03 unten/oben Bestand: Ecken uneinig 0,148 / 0,125 > 0,05/0,06 - die Wand ist gegen den Rahmen gedreht (Foto 1,4 Grad, Sweep b_u 1,45 Grad
  unabhaengig gleich). Eine gedrehte Wand kann der Generator nicht (Anbauteile haengen am Rahmen, w skalar) -> OFFEN: Wanddrehung je Fassade.
- f01 unten Bestand (0,085 > 0,081, knapp), f02 Bestand (SO sd 0,065), oben f01/f02 Bestand (SW oben Rest-MAD 0,39).
Bau (Teilbau, Job): vorher mit RCPARK_ECKWAND=0 bitgleich f456c650 (Nullkontrolle), nachher 657451f8. Modell-im-Himmel 113205 71386 -> 69450,
153445 31066 -> 30759, 113300 26827 -> 26580, uebrige 5 Fotos gleich. Der Hauptfehler oben (Absatz +0,2-0,5 m) bleibt, weil kein oberes Band besteht.
Bilder: /media/oem/rcdaten/tmp/eckumriss1218/abnahme_ecke_bau.jpg, grundriss_ecken_bau.png.

## Nachtrag 18.12. abends: Wanddrehung + oberes Band (Folgeauftrag)
- Warum turm_vektor die Drehung nicht konnte: 29.11. baute grundkoerper_fotokanten gedrehte Waende (wand_linie b, f03 0,98 Grad); Anbauteile folgen per Sonde
  (bauteile.wand_rahmen_gebaut, koerper_flaeche_neigung, wand_lokal). turm_vektor (30.11., V3-Rezept) nimmt n fest aus dem Fassadenrahmen + skalares w.
- Gebaut (Code): Wand = Gerade durch beide Foto-Eckpunkte, Drehung nur wenn Flaechen-Fotokanten (Sweep b_u, sonst Grundkoerper wand_linie) sie gleich zeigen.
  Drehung gegen Rahmen (Grad, gleiche Vorzeichenregel): f03 Foto +1,53+-0,15 / Sweep +1,45 / Grundkoerper +0,98; f00 -0,23+-0,37 / -0,34 / +0,29;
  f01 +0,86+-0,29 / - / +0,69; f02 -0,29+-0,49 / - / -0,95. Leser im Rahmen: wandversatz_fassade(p=...) + drehung_grad; Ortstein-Ecke an der gedrehten Nachbarwand.
- BLOCKER: Bau mit gedrehten Waenden (f00, f01, f03) 2x OOM in koerper.decompose() (> 11 GB + 14 GB Swap; ulimit-Diagnose: MemoryError in decompose).
  Darum Schalter RCPARK_ECKWAND_DREHUNG (Standard AUS). OFFEN: Ursache (Verdacht: Splitter rahmenparalleler Teile an der gedrehten Wand).
- Ohne Drehung gebaut: f00 unten -0,156 m + Absatz f00 ab z 28,5 um -0,249 m aus EINER Ecke (NE oben; SO oben unscharf) = ANNAHME, Sweep je Hoehenband
  fuer f00 nicht messbar (kein Widerspruch, keine Stuetze). STL 1b250d2f (vorher RCPARK_ECKWAND=0 bitgleich f456c650).
  Himmel-px: 113205 71386 -> 52516, 153445 31066 -> 24536, 113300 26827 -> 20000, 5 weitere Fotos gleich.
- Nebenwirkung Runde 1 erklaert: f03-Streifen bis 1,4 m von NE = Ortsteine (lange Steine 1,4-2,2 m) folgen der verschobenen Ecke. Der verschwundene
  Ortstein f02 Wandanfang (2 Steine z 34,6-36) und die NW-Aenderung f01 0,3 m2 sind nicht geklaert.

## Runde 3 (18.12. spaet, Zweig eckumriss-f00f03-1218)
D1 "buendig flach" verschob die Zahnungskanten 12-26 cm: UMSETZUNGSFEHLER. `ORTSTEINE_BUENDIG_FLACH=1` baute GAR NICHTS (nur Beleg "Bemalung"), die Fotokanten
der Zahnung fanden kein Modell-Gegenstueck und die Messung nahm die naechste Koerperkante (abnahme_f03.jpg NACHHER: keine Steinlinien). Jetzt: buendig =
Steinflaeche eben mit dem Putz, jede Steinkante als Fuge (Breite druck_m(1,0) 7 cm, Tiefe druck_m(0,5) 3,5 cm) MITTIG auf der Foto-Steinkante, Ecke ungenutet.
Test `tools/test_ortsteine.py` Teil 11: Fugenmitte = Relief-Steinkante (1,20/0,80 = 1,20/0,80 m), nichts vor der Wand.
C Ortstein f02 Wandanfang (SW, 13 Lagen in ortsteine_auto, vorher nur 2 gebaut, Runde 1: 0) + f02 Wandende 15 -> 10 Lagen: URSACHE `bauteile._oberflaeche_w`
waehlte Dreiecke nach Abstand der Dreiecks-MITTE (< 4 m + Streuung); eine glatte Wand aus wenigen grossen Dreiecken hat die Mitte weiter weg -> Strahl ohne
Treffer -> Stein still verworfen (`if teile is None: continue`, kein Beleg). Runde 1 aenderte durch den f00-Absatz die Triangulation der f02-Flaeche.
Beweis: Sonde auf dem fertigen STL (feines Netz) trifft alle 13+15 Lagen (w -0,447); Pruefkoerper 30x40-m-Wand aus 2 Dreiecken: vorher None, jetzt 0,0.
Fix: Abstand Mitte minus Dreiecksumkreis; "NICHT gebaut"-Beleg statt stillem Verlust. f01 NW 0,3 m2: gleiche Ursache wahrscheinlich (ANNAHME, nicht einzeln belegt).
D2 Himmel-px zerlegt (Strahl-Render nachher.stl 1b250d2f, alle Treffer je Strahl; "nur Ortstein" = Strahl trifft nur die Ortstein-Schicht vor dem Putz/um die Ecke):
113205 52516 = Ortstein 15016 + Kern ueber Gesims 33600 + unter 3900; 153445 24536 = 12232 + 7803 + 4501; 113300 20000 = 10032 + 5238 + 4730;
113852 (NW) 27658 = 13737 + 8563 + 5358; 153618 (SW) 7808 = 3384 + 1499 + 2925; 113547/114117/114101 2105/7704/1716 ganz Kern ueber Gesims.
Summe 144043 px: Ortstein-Relief 54404 (38 %), Wandlage/Kern 89639 (62 %), davon ueber dem Gesims 68228.
D3 Ueberstand des Kerns ueber dem Gesims (z > 28,8; Pixelabstand zur Foto-Himmelskante x m/px am Treffer; Median / p90): 113205 0,10 / 0,21 m Flaeche f00;
153445 0,11 / 0,22 (f03 0,09/0,16); 113300 0,09 / 0,18 f00; 114117 0,07 / 0,11 (waagerecht = Gesims-/Traufoberseite 5438 px, f00 0,11); 113547 0,03 / 0,06;
114101 0,03 / 0,06; 113852 NW 0,18 / 0,38 (f01 0,18/0,36, f02 0,22/0,43); 153618 SW 0,03 / 0,08. Verursacher NE: Wandflaeche f00 oberhalb des Absatzes
(Absatz -0,249 aus EINER Ecke reicht nicht), NW: f01 oben (nie versetzt, SW oben nicht messbar). Daten himmel_zerlegung_nachher.json, Skript r3_himmel.py.
A OOM-Ursache: `Manifold.decompose()` braucht Speicher ~ Komponenten x Dreiecke (Pruefkoerper 80k Dreiecke: 200 Komp. +55 MB, 800 +153 MB; 330k: 800 +287 MB,
5000 > 6 GB -> std::bad_alloc). Gedrehte Waende erzeugen viele Splitter. Fix `bauteile.splitter_entfernen` (Zusammenhang per scipy, Volumen je Komponente,
Netz neu): 330k/5000 Komponenten +330 MB, 1,3 s. Generator nutzt es, druckt "Splitter: N Komponenten". Test `tools/test_splitter_entfernen.py` (RLIMIT_AS 2 GB).
R3-Bau (18.12. 14:17, RCPARK_ECKWAND_DREHUNG=1 + ORTSTEINE_BUENDIG_FLACH=1 + Strahlsonden-Fix + splitter_entfernen; Repo-Kopie gepatcht, Sicherung r3_sich_*.py):
rc 0, Max-RSS 2,86 GB (vorher OOM > 11 GB), "Splitter: 73 Komponenten, 49 entfernt", nachher_r3.stl sha1 24a65a5d. Ortsteine f02 Wandanfang 0 -> 13 Lagen, f02 Wandende 10 -> 15
(= wie Bestand vor Runde 1). Himmel-px NACHHER -> R3 (Ausschnitt u -7..7, z 26-37): 113205 9026 -> 4925, 113852 4011 -> 3963, 153445 12940 -> 12115, 153618 4388 -> 2889.
Bild abnahme_r3.jpg: Fugen der buendigen Steine liegen auf den Foto-Steinkanten (153445); Restueberstand der Kante oben am NE-Eck (153445) bleibt sichtbar (Wandlage f00/f03 oben, siehe D3).
Auffaellig/OFFEN: f01/f03-Lagen werden in z um ~7 cm laenger (z1 +0,07 = Fugenbreite?) - nicht geprueft, ANNAHME Fuge an der Oberkante mitgezaehlt.
R3 nachgemessen mit eck_silhouette --turm auf nachher_r3.stl (Rest-delta Modell minus Foto-Silhouette, Median +- MAD je 1-m-Band, n = Fotos; eck_silhouette_r3.json):
NE (Ecke 2) ueber z 28,5: nachher +0,27..+0,30 -> r3 -0,03..+0,03 (n 28-42, MAD 0,04-0,11) = BEHOBEN. NW (Ecke 3) ueber z 28,5: nachher +0,31..+0,51 -> r3 0,00..+0,09;
NW unten +0,10..+0,25 -> -0,02..+0,06 = BEHOBEN. Uebrig: NE UNTER z 28 Seite s- +0,16..+0,24 (unveraendert seit vorher) und SE (Ecke 1) Seite s+ +0,15..+0,22 ueber z 21-34.
URSACHE NE unten/SE: Wand f00 unten steht in r3 noch auf der ALTEN Lage. Schnitt r3 je 2 m (u 9..21) bei z 15/22/25: f00 +0,14..+0,24 vor der Massliste-Ebene c 3,564,
vorher_bau / nachher / r3 gleich (c alt 3,783 = +0,219). Halbiert im Generator (Skript r4_halbieren.py): Grundkoerper nach wandversatz 0,00, nach Fenster 0,00,
nach fassaden_kette.anbauen +0,14..+0,24 (schraeg, u 9 -> 21 faellt 0,24 -> 0,14) = die Reliefplatten von f00 (w01/w02/w03, Steinrelief) stehen 0,14-0,24 m vor
dem Koerper; der Eckwand-Versatz von f00 unten (-0,156 / Ebene -0,219) wird vom Relief wieder aufgefuellt. Sweep/ECKWAND sind richtig, das Relief nicht. OFFEN: warum
das f00-Relief so weit vor dem Koerper steht (Bezug flaeche_relief = Fugengrund P10 + Niveau, ANNAHME: Tiefpass des Netz-Reliefs/Trend traegt die alte Wandlage mit).
+7 cm Lagenlaenge f01/f03: KEINE Geometrie - der Vorsprung-Pfad (ortsteine.py Z. 805) kuerzt z1 bei gleich langer Nachbarlage um die Lagerfuge 7 cm, der buendige Pfad
speichert die volle Lage und schneidet die Fuge als Nut. ANNAHME aufgeloest.
R4 (18.12. abends, Fix 8f8416129 fassaden_kette.relief_platte/_lage_tiefe + Bau-Tor relief_lage_tor; Repo-Kopie = r3 + r4_fix.patch, OHNE den Relief-Zweig):
URSACHE BELEGT (r4_relieflog.log, Spion auf relief_einsatz.koerper): f00-Platten mit flaeche -0,543/-0,562/-0,582 (Koerper richtig gemessen) landeten bei
+0,15/+0,17/+0,19 vor dem Koerper; relief_einsatz klemmt rel >= -tiefe+0,015 ab der npz-Ebene a, die 0,53-0,57 m VOR dem neuen Koerper liegt (tiefe 0,4).
Unabhaengig von stein_max/V3-Weg (gleiches Ergebnis ohne Klemme). Oberes Band ebenso (-0,816 bei Tiefe 0,673). Vorher (c alt) lag fl ~ -0,31 < tiefe.
Bau r4 rc 0, Max-RSS 2,3 GB, nachher_r4.stl sha1 d2197a47. Oberflaeche je Wand (P50 t zur Massliste-Ebene, Strahl): f00 z 10-28 +0,18 -> 0,00..+0,01, oben -0,09 -> -0,27
(= Absatz); f01/f02/f03 r3 = r4 in jeder Zahl (Kontrolle). Eck-Silhouette r3 -> r4 (s+/s-): SE z 23-35 +0,19 -> 0,00..+0,02 (s+), NE z 18-28 +0,15/+0,19 -> +0,06/+0,11;
SE s- (MAD 0,3, n 14-20) streut. Himmel-px (abnahme_r4.jpg, 8 Fotos): 114117 8062 -> 3106, sonst gleich; Detail schattiert (abnahme_r4_ne_schattiert.jpg) z 22-36,5:
113205 13349 -> 10402, 153445 13954 -> 8069; Uhr und Ortsteine f00 wieder sichtbar (r3: von der schwebenden Platte verdeckt).
OFFEN: Bau-Tor ROT w01_mono_q_kb_kg (f00 z 0-10) +0,127 m: KEIN Klemmfall - flaeche_relief setzt den Fugengrund (P10) auf den Koerper, Putzniveau 0,118
darueber (= Steintiefe-Bezug (b), Zweig steinrelief-v3weg). Uhr bauteile.py 2292 (_rk tiefe=t_, flaeche=b_) = gleiche Klasse moeglich, nicht geprueft.

## Turmoberteil-Ruecksprung je Wand (18.12. spaet, Auftrag turmoberteil-ruecksprung-1218, Zweig wf_1b63d3e6-8d5-1 = eckumriss + Stufe)
Frage (Nutzer): weisses Oberteil schmaler als der Steinschaft, Modell lotrecht? MESSUNG aus `eck_silhouette.json` (Stand f456c650 = Lauf kurz_20261218_171934, Schnitt
z 22-33 beider STL identisch lotrecht; 112-143 Fotos je Ecke): robuste Eckfunktion e(z) je 1-m-Band (Modell minus Foto-Silhouette), Rueckversatz = Median z 30-34,5
minus Median z 20-27,5 je Ecke (+-: Band-Streuung). Sprung liegt bei z 28,5-30 (Stufe, keine Drift) -> real, kein Posefehler:
- f00: NO +0,36 +-0,04 / SO +0,12 +-0,02 (Ecken uneinig, SO oben Rest-MAD 0,2-0,3); Eckpunktmethode 0,23 / 0,34. Mittel ~0,24, Streuung 0,12.
- f03: NO +0,11 +-0,02 / NW +0,13 +-0,04 (einig); Eckpunkt 0,20 / 0,10; Stufe je Ecke im Code -0,163 +-0,023 (47 Linien). 0,12-0,16 m = 1,4-1,9 mm in H0.
- f01: NW +0,14 +-0,02, SW +0,03 +-0,04 (SW oben unscharf, Rest-MAD 0,39) -> nur EINE Ecke, nicht gesetzt.
- f02: SO +0,08 +-0,06, SW -0,01 +-0,03 -> nicht von 0 unterscheidbar / nicht messbar. FOTOAUFTRAG wie oben (Suedseite, Ecken z 26-36 schraeg, SW oben).
Welche Stufe verliert ihn: (1) Lauf 171934 hat den Zweig eckumriss nicht (kein eckwand) -> lotrecht; (2) im Zweig verlangt `eckwand_baender` fuer 'oben' die ABSOLUTE obere
Lage beider Ecken einig - bei gedrehter Wand (f03 1,5 Grad) uneinig (0,125 > 0,061) obwohl die Stufe beider Ecken einig ist.
FIX (generisch, kein Einzelwert): `turm_vektor._eckwand_stufe` = Absatz r = n.(Eckpunkt oben - Eckpunkt unten) DERSELBEN Ecke; Drehung/Schaftfehler kuerzen sich; Gate beide
Ecken, |r1-r2|/2 <= Rest-MAD, |r| >= 2 sigma; `eckwand_absatz` nimmt `stufe` wenn kein 'oben'. Schalter `RCPARK_ECKSTUFE=0` = aus. Test `tools/test_turm_eckstufe.py`
(Positivkontrolle gedrehte Wand, Dosen 0,10 gefunden / 0,02 nicht, Nullkontrolle, uneinig, ohne Band, Schalter). Echtdaten: nur f03 (-0,163) kommt neu dazu, f00 war schon gesetzt.
NICHT gebaut/gemessen im Gesamtmodell. PRUEFLAUF nach Kurzkette Lauf 3/4: Bau mit Zweig, RCPARK_ECKSTUFE=1 gegen =0 gepaart; `tools/eck_silhouette.py --turm` auf beide STL,
Rest-delta f03 oben (z 29-35, Ecke NO/NW y) soll von +0,18/+0,47 gegen ~0 (+-0,05); Himmel-px 153445/113852 vorher/nachher; Bestand-Tor f03 und Bild neben_*.jpg gegen bestand/.
ANNAHME: Absatz gilt relativ zur gebauten Schaftwand (Schaft f03 unten noch 0,06-0,33 m zu weit aussen, Bestand). Bild: /media/oem/rcdaten/tmp/eckumriss1218/turmoberteil_ruecksprung_1218.png
(Grundriss Foto-Ecken Schaft/Oberteil gegen Modell + Eckversatz e(z)); Foto-Render-Abnahmebilder des Zweigs: abnahme_ecke_bau.jpg, abnahme_r4.jpg, blick_ne.jpg im selben Ordner.
