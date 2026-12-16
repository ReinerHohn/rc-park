# Anschlussdach ohne Wandprojektion (14.12.2026, Zweig anschluss-ohne-projektion-1214, Plan G1)

Schalter `ANSCHLUSSDACH_OHNE_PROJEKTION=1` bzw. `anschlussdach_ecken.py --ohne_projektion` (auch `anschlussdach_mass.py --ecken --ohne_projektion`). **Standard AUS, nicht eingeschaltet.**
Quelle der Gestalt: Fotokanten (Ecken-Peilung, triangulierte Tiefe); Codex-Marken nur als Tor/Messung. Kein Merge nach main.

## Was geaendert ist
- `tools/anschlussdach_ecken.py`: AN -> `E["punkte"]` L/B/R = triangulierter 3D-Punkt (Tiefe je Wandnormale d bleibt erhalten), `E["tiefe_ecken"]` (m, + = in Richtung d / hinter der Wand,
  - = auf der Achsseite) und Annahmen-Eintrag. B nur mit Tiefe, wenn gepeilt (Stufe-Fallback: Tiefe 0). AUS: Code-Pfad unveraendert.
- `tools/bauteile.py` `anschlussdach_spaet`: nur bei `tiefe_ecken` (Datei vom Schalter) sitzt der Dachfuss je Ecke auf der Eckentiefe: s > 0 -> Fuss bei s + EIN (Eingreifen), s < 0 -> Fuss endet am Eckpunkt.
  ANNAHME: Wandkontakt am Eckpunkt, Traufkante Ecke-Ecke gerade. Ohne `tiefe_ecken` byte-identisch zu vorher.
- Messwerkzeuge (neu, je Kopfzeile "Verwandt:"): `tools/anschlussdach_an_stl.py` (Dach als Netz an Modell-STL, fuer gepaarte Messung ohne Voll-Neubau), `tools/anschluss_ecken_messen.py` (Restfehler Ecken in m
  gegen Codex-Marken), `tools/anschluss_bild_r.py` (Foto-Rueckprojektion ALT/NEU). Test `tools/test_anschlussdach_ohne_projektion.py` (Schnelltest).

## Ergebnis (Echtdaten: Hypothese echt13, 60 Peilungsfotos, Basis-STL der Kurzkette kurz_20261213_003812)
- T1 Schalter AUS: Stufendatei von Basis-Code und Zweig-Code md5 `05dcce15...` identisch; test_anschlussdach_ecken gruen.
- T2 Test erst rot (TypeError, Schalter fehlt), dann gruen (P1-P4).
- Tiefe der Ecken (roh gegen Modellwand): L -0,157 m, R -0,097 m, B 0 (Fallback). Vorzeichen: roh liegt 0,10-0,16 m auf der Achsseite der Modellwandebene (vom Foto aus "hinter" der Wand).
- Restfehler Dachecke gegen Codex-Marken (m am Objekt, Median ueber Marken-Fotos; `ecken_meter.json`): L ALT 0,199 (13,1 px) -> NEU 0,133 (7,3 px); R ALT 0,147 (26,1 px) -> NEU 0,048 (7,0 px);
  First unveraendert 0,126 (4,3 px, Fallback der Stufe, keine Tiefe). Meter-Tor `tor_meter.METER_TOR` 0,12: L bleibt knapp darueber, R unter.
- Gepaarte Messung (`gepaart_messen.sh`, ALT = Dach mit Projektion, NEU = ohne, beide als Netz am Basis-STL): Nullpaar (alt.stl gegen Kopie, beide Finder gerechnet) Delta 0,0 m2, gleich.
  ALT gegen NEU: **gleich** (Restkarte 11949,1 -> 11947,9 m2, Delta +0,8 m2, Rauschband 6,2; 0 Rueckschritt-Flecken, 0 besser-Flecken; Restwert je Foto +0,003 m bei Band 0,031; 17 Fotos schlechter / 6 besser, p 0,017 - ein Hinweis, kein Befund).
  Die Stufe aendert nur 1-2 m2 sichtbare Flaeche, darum bewegt sich die Gesamtkarte nicht.
- Bild `bild_R_alt_neu.jpg`: Traufkante und Ecke R in zwei Fotos, links ALT (23,1 / 30,4 px zur Marke), rechts NEU (3,3 / 7,6 px). NEU liegt sichtbar auf der Dachkante.

## Empfehlung (nicht eingeschaltet)
Einschalten ist begruendet: gepaart gleich, Ecken in Metern und im Bild besser. Die Entscheidung bleibt beim Nutzer (Bild ansehen).

## Grenzen / Annahmen
- ANNAHME: ALT/NEU-STL = Basis-STL + Dachnetz (Basis-STL nicht wasserdicht, Boolean-Vereinigung scheitert); fuer die Foto-Renderung gleichwertig, kein Generatorlauf.
- Peilung nur mit 60 Fotos stabil (siehe `../anschlussdach_ecken_1213/README.md`), First weiter Stufe-Fallback (nicht gepeilt, keine Tiefe).
- Foto-Rueckprojektion nur an R und nur 2 Fotos; Codex-Marken sind selbst +-0,08-0,13 m unscharf. Keine volle Kette, keine Verdeckungspruefung. Finder-Messung mit Daten-Overlay (Kurzketten-Repo ohne
  `bestand/finder_*`, siehe tools/gepaart_messen.py daten_repo): `RCPARK_DATEN_REPO` zeigte erst auf das Kurzketten-Repo -> Finder "keine Kameras" (Fallback auf den Worktree); Overlay-Ordner loest das.
