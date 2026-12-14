# Regel Fotowahl: Aufloesung + Geaest/Rauschen (14.12.2026, Plan G1, Zweig fotowahl-aufloesung-1214)

Klasse: Foto zeigt den Punkt, aber der Kandidatenraum ist nicht aufloesbar (zu kleine Abbildung) oder der Ausschnitt ist von Strukturrauschen (kahles Geaest, Gruenfilter sieht nur Laub) gestoert.
Ausloeser Kontaktbild L9/B9/R10: L ames vf_017 (Geaest), R ames vf_221 (Kandidat wenige Pixel), R vf_002 (klein, unklar).

## Mass 1: Aufloesung (`tools/ecken_aufloesung.py: aufloesung`)
- `tor_px = f_px * tor_meter.METER_TOR / Tiefe` = Pixel je Torbreite (0,12 m); `radius_px = f_px * Kandidatenradius_m / Tiefe`; `px_je_m = f_px / Tiefe`. Gleiche Groesse wie `tol_px` des Lagebelegs.
- Foto in der Hauptliste nur mit `tor_px >= AUFLOES_MIN_PX` (9,5; Register, Klasse B).
- Zahlen je Foto (Produktionspfad, `kalibrierung_aufloesung.json`, Werkzeug `kalibrierung_aufloesung.py`):
  - Positive: L 153211 22,0 / commons 192 10,0 / 153241 26,3 / 163723 22,6; B 112411 11,3 / 163453 11,7; R 114114 28,2 / 113532 26,0 / 113441 34,6.
  - Negative: L vf_017 6,5 (Kreis 24 px, 54 px je m); R vf_221 4,2 (Kreis 10 px, 35 px je m); R vf_002 9,3 (Kreis 23 px, 77 px je m).
- Trennung: Luecke 9,3-10,0 = 0,7 px breit, 3 Negative, 9 Positive. **Nicht sicher** (ein weiteres Negativ bei 9,6 wuerde durchrutschen; commons 192 liegt in B bei 9,2 und faellt dort heraus, in L bei 10,0 bleibt es).

## Mass 2: Geaest/Rauschen (`rausch_mass`, `rausch_urteil`, `rang_faktor`)
- Ausschnitt auf <= 400 px: Kantendichte (Anteil Pixel mit Gradient > 8), `unkoh` (Anteil kantenreicher 15-px-Bloecke mit Richtungskohaerenz < 0,5 = viele Richtungen), `dunkel_fein` (feine dunkle Kanten in hellem Umfeld = Aeste vor Himmel).
- rauschig (Aus aus der Hauptliste, eingeklappt mit Grund): Dichte >= 0,45 UND (unkoh >= 0,45 ODER dunkel_fein >= 0,03). Dazwischen (Dichte > 0,28) nur Rangabzug bis Faktor 0,5.
- Zahlen: Positive Dichte 0,05-0,285 (Maximum R 113532, dort Abzug 0,99), unkoh <= 0,36, dunkel_fein <= 0,017. vf_017: 0,55 / 0,49 / 0,048 = klar getrennt (Faktor 2). vf_221: 0,345 / 0,35 / 0,026, vf_002: 0,317 / 0,21 / 0,032 = **nicht getrennt** (nur Rangabzug 0,81 / 0,89; sie fallen ueber die Aufloesung).
- Ehrlich: nur EIN echtes Geaest-Beispiel; die anderen dichten Fotos (B 113714, commons 153/149, L 113731) sind zugleich sehr klein abgebildet - ob das Mass dort Rauschen oder nur Detaildichte misst, ist nicht entschieden. Regelmaessiges Ziegelmuster (synthetisch) wird nicht als Aus erkannt, bekommt aber Rangabzug (Dichte 0,38).

## Einbau (`ecken_klickseite.sichtfotos_je_ecke`, `ecken_fotowahl.auswahl_lage(zurueck=)`)
- Nach Gruen-/Strukturfilter und Relevanzfilter: `bewerte` je Foto; nicht ok -> `zurueck` (nie Lagebeleg, nie Hauptliste, hoechstens `WEITERE_MAX` eingeklappt unter "Weitere Fotos" mit Grund `zu klein abgebildet (...)` / `Geaest/Rauschen (...)`); ok -> Rang x `rang_faktor`.
- Verdeckte/streifende zurueckgestellte Fotos werden vorher entfernt (Sicht gilt zuerst).
- Reichen die uebrigen Fotos nicht (< `MIN_BELEGT` belegte Fotos), werden die zurueckgestellten wieder zugelassen; Kopfzeile nennt es ("wieder zugelassen (Notfall ...)"). Nie weniger Fotos als ohne den Filter.
- Kopfzeile: "Aufloesung/Geaest: N zurueckgestellt (a x zu klein abgebildet; b x Geaest/Rauschen; ...)"; `info['verworfen_aufloesung']` je Foto mit tor_px und Dichte.
- Test `tools/test_ecken_fotowahl_aufloesung.py` (zuerst rot: Modul fehlte), im Schnelltest.
