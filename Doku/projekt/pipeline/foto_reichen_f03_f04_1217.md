# Reichen die vorhandenen Fotos fuer f03 (West, Kasten z 34, Schlitz z 18) und f04 (Treppentuer)? 17.12.2026

Quelle: maschinell (TOR102/123/186/187 Dauer-Rot; Log /media/oem/rcdaten/tmp/west_f03_ursache/linien_alt.log "nur 1 Standpunkt mit bekanntem Licht (< 3)"). Nur gelesen/gezaehlt, nichts gebaut. Stand fassade_fein: kurz_20261217_112855.
Skripte der Messung (Scratchpad, nicht im Repo): Strahlprobe = `tools/foto_auftrag_ziele.py --ohne_geo` mit eigener Zieldatei (f03 Kasten u 0,73-1,17 z 33,9-34,9; f03 Band z 17,7-18,6; f04 z 0-3 und 3-6).

## 1. Strahlprobe (alle 1265 Posen, STL schwabentor-1122_1-87, Belegung 0,25 m)
- Filter in tools/foto_auftrag_ziele.py: zugelassen = SfM 'gut' oder kanten_gut (Z. 71-72); streifend = Blick > MAX_ZUR_NORMALE_GRAD 75 Grad zur Wandnormale (Z. 35, 147); Standpunkt = Zentren < STANDPUNKT_M 1,5 m; Luecke wenn < MIN_STANDPUNKTE 3, Faecher < 30 Grad, mpp > 0,0139 m/px (SOLL_MPP).
- f03 Kasten z 34: im Bild 542, frei 136; minus streifend 43, minus nicht zugelassen 10 = 83 zugelassen, 33 Standpunkte, Faecher 143 Grad, bester Wert 4,9 mm/px (Median 18,9). Gruende (Luecke): keine.
- f03 Schlitz-Band z 18: frei 252, zugelassen 153 (streifend 82, nicht zugelassen 17), 37 Standpunkte, Faecher 144 Grad.
- f04 Tuer z 0-3: frei 221, zugelassen 191 (streifend 8, nicht zugelassen 22), 74 Standpunkte; Sturz z 3-6: frei 286, zugelassen 239, 79 Standpunkte.
- Die Meldung "0 Posen frei und zugelassen" ist mit diesem Aufruf NICHT reproduzierbar (kein Ziel mit f03/f04 in modelle/schwabentor-1122/fotoauftrag_ziele_1211.json; vermutlich andere Zieldatei/Stand). Nicht belegt, woher die 0 kam.

## 2. Licht
- sonne.json kennt 503 von 1265 Posen (EXIF-Zeit; Videobilder und Zusatzfotos haben keine). Unter den 83 zugelassenen f03-Kasten-Posen: 35 mit Sonne >= 3 Grad (18 Standpunkte; Tage 06.11. 13, 23.11. 19, 2007 1, 2025 2), 48 ohne Zeit, 0 Nacht. f04 Tuersturz: 66 von 239 mit Sonne (29 Standpunkte), 171 ohne Zeit. Nacht-Schwelle UMRISS_EL_MIN 3 Grad (tools/linien_bauteile.py Z. 595).
- Die Linienstufe nutzt aber nur die 37 (f03) bzw. 35 (f04) Einzelorthos: f03 33 von 37 mit Zeit (OffsetTime), alle Sonne >= 3 Grad; f04 25 von 35, 10 ohne Zeit. Nur ein Standpunkt zaehlte bei f03, weil nur 1 von 37 Einzelorthos ein auswertbares Kasten-Fenster hat (siehe 3), nicht wegen des Lichts.
- Zeitzone: sonne.json hat bei 448 von 503 einen EXIF-OffsetTime ("+01:00" mit NUL-Fuellbytes). tools/linien_bauteile.py Z. 301-303 (`str(oz).strip()` ... `int(mm)`) wirft darauf und faellt auf "ANNAHME Europe/Berlin" zurueck - das Log zeigt deshalb auch fuer eigene Fotos ANNAHME. Zahlenmaessig harmlos im Winter (+01:00 = Berlin), aber das Label ist falsch. Zeitzonenregel Europe/Berlin ist belegbar, wenn GPS in Freiburg + Datum (zoneinfo, DST deterministisch); 55 Web-Fotos ohne Offset (2007-2023) bleiben ANNAHME.
- Mgliche Wege (nur benannt): (a) NUL-Bytes im OffsetTime abschneiden; (b) Zeit der Videobilder aus Video-Metadaten/Nachbarbild; (c) Sonnenrichtung aus dem Foto (Schattenkante/Schlagschatten-Richtung gegen Wandtangente) - nicht vorhanden. Schatten braucht ausserdem Sonne VOR der Wand (v.n > 0,05, Z. 678); 06.11. Az 169-172 gibt je nach Wand k = (0,0).

## 3. Urteil
- f04: ja, Fotos reichen (191 zugelassene Posen, 74 Standpunkte, 21 von 35 Einzelorthos decken das Fenster z 3-6 voll). Kein Fotoauftrag vor Ort. Dauer-Rot TOR186/187 ist kein Fotomangel.
- f03 Kasten z 34 und Schlitz z 18: ja unter Bedingung - die Posen existieren (83 bzw. 153 zugelassene, 33 bzw. 37 Standpunkte), fehlen nur in der Auswahl der Einzelorthos. Ursache-Zeilen:
  - tools/fassade_ortho.py (--max-fotos 40, --max-winkel 70, --max-mpp 0,06, Verdecker = LoD2-Nachbarn): Band z 33-36 hat nur 7 Kandidaten (kamerawahl_baender f03), obere Baender z 27-36 je 7-8; der Strahltest oben kennt keine Nachbarn und 75 statt 70 Grad. Wahrscheinliche Ursache der Differenz 83 -> 7, NICHT einzeln gemessen.
  - Einzelorthos f03: nur 3 von 37 haben Pixel bis z 34,9, nur 5 bis z 31 (32 bis z 18,6). Im Kasten-Fenster (u -0,07..1,97, z 32,7-35,4) haben 33 von 37 0 % Pixel, 3 haben 26-74 %, nur ov_0038 (2023-08-20) besteht.
  - tools/linien_bauteile.py Z. 613 `if (A > 0).mean() < 0.95: return None` (umriss_im_foto) plus Z. 696-697 `len(G) < 3` -> "nur 1 Standpunkt mit bekanntem Licht". Das Tor schliesst Fotos mit Teilabdeckung aus; die Meldung "bekanntes Licht" ist irrefuehrend (Ursache ist Abdeckung, nicht Licht).
- Empfehlung: vor Vor-Ort-Fotos erst die Einzelortho-Auswahl fuer z 27-36 (Nachbar-Verdeckung pruefen, 83 Posen einzeln gegen fassade_ortho-Sicht zaehlen) und das 95-%-Fenster (Randanteil statt hart) untersuchen; Fotoauftrag erst, wenn danach < 3 Standpunkte uebrig sind. Bis dahin keine Fotos fordern.
