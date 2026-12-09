# Finder-Luecke KET147: Flaechen-/Dach-Rueckschritt ohne Fleck (09.12.2026)
← [pipeline.md](../pipeline.md) · Zweig `worktree-agent-a42a1b53f22ed020a` · Werkzeug `tools/restkarte_vergleich.py` · Test `tools/test_restkarte_vergleich.py` · MM65

## Befund
Kurzkette 125459 (Lot-Korrektur 0,385 Grad) war laut Bestenliste klar schlechter (+4460 m rote Kante, Dach 753 m, D1 700 m), die
Flecken-Summe des Abweichungsfinders SANK aber 60,0 -> 58,8. Der Finder ist der Konvergenzmesser der Schleife, also eine Luecke im Finder.

## Ursache (Klasse)
Die Schwere-Summe ist eine Summe ueber SCHWELLEN-Flecken (TOL_M 0,2 m, MIN_QUOTE, MIN_FLECK). Sie ist in der Abweichung nicht monoton:
- Eine Stelle mit schon vorhandenem Fleck (Dach 'versetzt' 0,43 m) wird bei mehr Abweichung nicht schwerer.
- Eine verteilte Verschiebung unter TOL_M (Lot: im Mittel 0,07 m, p95 0,12 m) bildet keinen Fleck.
- Die Summe ist ungepaart. Die oertliche Zunahme (D1 +3,9) verschwindet im Fleckrauschen anderer Stellen.
- Rauschen der Summe: ±3,1 allein aus nichtdeterministischem STL-Bau (siehe unten).
- Zusaetzlich: ein Rahmenwechsel (Lot) aendert alle kam_hash. `abweichung_bilanz` vergleicht dann nicht.

Der stetige Restwert je Foto (`rest_je_foto`, ohne Schwellen) sah den Rueckschritt: 125459 lag gepaart bei +0,82, mit 96 schlechteren
und 64 besseren Fotos. Dieser Wert war aber nicht verortet und ging in kein Urteil ein.

## Fix (generisch, nur Urteil, keine Gestalt)
1. Der Finder schreibt `restkarte` in abweichungen.json, je 0,8-m-Zelle (BUENDEL_M):
   - Kanten-Chamfer fehlt/zuviel als m2 (Pixelabstand x Pixellaenge, je Pixel auf UI_SUCH_M gekappt), dazu die Kantenlaenge je Art
   - Silhouetten-XOR als m2
   - Fotozahl je Zelle
2. `tools/restkarte_vergleich.py` vergleicht bei gleichem Fotosatz (sonst KEIN URTEIL) zwei Wege:
   - (a) GEPAARTER Restwert je Foto: Summe plus Vorzeichentest (P_VORZEICHEN 0,01). Das ist die globale Konvergenz-Groesse.
   - (b) Restkarte je Zelle: Aenderung der MITTLEREN Abweichung x Kantenlaenge plus XOR, als 3x3x3-Kastensumme. Zellen ueber dem
     Rauschband ergeben Flecken `rest_rueckschritt` mit Ort.
3. Finder `--bezug <abweichungen.json>` haengt diese Flecken an die Befunde an, sie zaehlen also in der Schwere-Summe.
   Die Kurzkette uebergibt `modelle/<obj>/bestand/finder_bezug.json`, falls vorhanden.
   - Zeile in der Arbeitsliste: `RESTKARTE ...`
   - bei Urteil schlechter: `RUECKSCHRITT (Finder-Restwert ...)`
   - ohne Bezug laut: `RESTKARTE OHNE BEZUG`
4. Rauschband `tools/restkarte_rauschen.json`, gemessen mit `restkarte_vergleich.py band`:
   - Zelle 4,73 m2
   - Summe 6,16 m2
   - Restwert 0,031 m
   - Herleitung: Nullpaare x BAND_FAKTOR 1,5

Fassung 1 (Kappe 4 m, Summe statt Mittel) war blind fuer die Lot-Attrappe: Restkarte 15013 -> 15006 m2. Weniger Kantenpixel senken eine
Summe, und ferne Texturlinien ueberdecken 0,1-m-Verschiebungen.

## Beweis (alle Laeufe mit denselben 160 Kameras von 121041, Finder deterministisch: Wiederholung = 0,000)
Die STL von 125459 und 134837 sind geloescht (siehe Offen). Darum dienen Attrappen aus dem echten 121041-STL als Beweis.

Attrappe Lot (0,3846 Grad wie in 125459):
- alte Flecken-Summe 60,0 -> 53,6 (FIEL)
- neu: Restwert +1,54 bei 100:58 Fotos, p 0,0005 -> schlechter
- 21 Rueckschritt-Flecken mit Schwere 18,6
- Urteil schlechter

Attrappe Dach (z >= 37 m um 0,15 m gesenkt):
- alte Summe 60,0 -> 61,0, innerhalb des Rauschens
- neu: Fleck x-1,9 y11,7 z37,3 mit +149 m2 in 38 Fotos, im Dachkasten
- Urteil schlechter

Nullpaar 121041 / 154955 (gleicher Modellcode; das STL ist mit dem von 142513 identisch):
- alte Summe 60,0 / 56,9
- neu: 0 Flecken, Restwert -0,021 bei 39:48 -> gleich

125459 (nur Zahlen aus der Zeit vor der Loeschung): Restwert +0,82 bei 96:64, p 0,007 -> schlechter. Damit waere der Lauf gemeldet worden.

151426 (Generatoraenderung traufband_kanten, kein Nullpaar):
- Restwert gleich (60:70)
- 1 Restkarten-Fleck x-7,2 y19,1 z37,0 (+14,9 m2) an der Traufe, also dort, wo der Code etwas geaendert hat

## STL nicht deterministisch
121041 und 142513 haben gleichen Code und gleiche Eingaben, aber eine andere STL:
- 0,5 % der Flaeche weicht ab, bis 0,6 m, Ost unten um x 3,1, y 18,6, z 9,5
- Ursache: `relief/w0X_mono_q*.npz` (quader_raster) unterscheiden sich, obwohl die Eingaben gleich sind
- Die quader_raster-CLI selbst ist auf CPU und GPU bitgleich (md5 33d96c05... dreimal). Die Ursache liegt also VOR oder UM den
  quader_raster-Aufruf in der Kette (Reihenfolge/parallele Stufen), offen.
- Folge: Die alte Flecken-Summe rauscht allein dadurch um ±3,1. Vorschlag Rauschband alte Summe ±4,7 (x1,5, EIN Paar, ANNAHME).

## Offen
- ~~Schutzluecke vorab_tor~~ erledigt 09.12. (S2, WER161): Ursache = Befunde nennen Laeufe in KURZFORM ('Bestand 211125', '011134/024352'), der Schutz suchte nur
  den vollen Ordnernamen; belegt: `raeumen` loeschte kurz_20261208_211125 (15:49) und kurz_20261209_024352 (16:30) des in_arbeit-Befunds KET144. Jetzt
  `vorab_tor.erwaehnt` (Kurzform HHMMSS) + Bezugslauf aus `bestand/finder_bezug.json`/`bestenliste.json`; Test `tools/test_vorab_beleg.py`. 125459/134837 stehen
  NICHT in aufgeraeumt.log - wer sie loeschte, ist offen.
- Das Band beruht auf einem nichttrivialen Nullpaar (ANNAHME, BAND_FAKTOR 1,5). Mit jedem weiteren Nullpaar nachmessen.
- ~~finder_bezug.json nicht verdrahtet~~ erledigt 09.12. (S2, WER163): `restkarte_vergleich.py bezug` / `bezug_schreiben` schreibt ihn aus der Finder-Liste
  desselben STL (laut verweigert: keine/alte Restkarte, anderer Fotosatz, anderes STL; alter Bezug bleibt). Aufgerufen von `bestenliste_tor.py aufnehmen`
  (STL im Laufordner -> dessen finder/liste) und `bauteil_schleife.py einfrieren` (voller Lauf: Finder mit allen Kameras = anderer Fotosatz -> nur laute Zeile).
  Erster Bezug: kurz_20261209_204451 (Finder a5f6538804b0, 160 Fotos). Kurzkette meldet `FINDER-CODE GEWECHSELT`, wenn Bezug und Lauf andere Finder-Versionen
  haben (121041 -> 204451 sah 'besser' -574 m2, das ist ueberwiegend der neue Finder-Code). Test `tools/test_finder_bezug.py` (`--echt` = Beweis unten).
  Beweis echt (Bezug aus voll3/121041): 154955 gleich (-0,021 m, 39:48), Wiederholung 121041 gleich (0), Dach-Attrappe schlechter (2 Flecken 163 m2),
  Lot-Attrappe schlechter (+1,54 m, 100:58, 21 Flecken).
- Bauschritte (`<stl>.schritte.npz`, S3) gibt die Kurzkette jetzt ausdruecklich mit (`--schritte`; aelter als STL = aus; fehlt = Zeile ELEMENT-ID FEHLT).
  In Kurzketten fehlen sie bis zum naechsten eingefrorenen VOLLEN Lauf: die Kurzkette baut mit dem Generator-Rumpf des Stands (204451: Rumpf vom 04.12.
  ohne element_ids).
- Der Vergleich ueber einen Rahmenwechsel (andere Kameras) misst jeden Lauf gegen seine eigenen Kameras. Das wird angezeigt, ist aber nicht getrennt.
