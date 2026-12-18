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
