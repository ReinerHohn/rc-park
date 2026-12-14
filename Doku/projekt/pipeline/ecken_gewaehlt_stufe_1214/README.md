# Gewaehlte Ecken in der Anschlussdach-Stufe (14.12.2026, Plan G1)
Verwandt: `tools/anschlussdach_ecken.py` (Schalter), `tools/ecken_wahl_lesen.py`, `tools/ecken_klickseite.py`, `tools/test_ecken_wahl_stufe.py`, `tools/tor_meter.py`, Tore `regel_wahl.md`, `Doku/projekt/pipeline/ecken_klickseite_1214/README.md`.

Zweck: Die Peilung allein ist als Gestaltquelle zu unsicher (Streuung 0,28-0,48 m). Ein Mensch waehlt auf der Klickseite je Ecke den richtigen Kandidaten; die Stufe nimmt diesen Punkt statt der Peilung. Gestalt bleibt aus Fotokanten (der Kandidat ist triangulierter Fotopunkt, der Klick nur die Wahl).

## Ablauf (Nutzer)
1. Seite oeffnen (ein HTML, kein Server): `/media/oem/rcdaten/tmp/klickseite_1214/L.html` (Ost-Traufecke links, 4 Kandidaten), `B.html` (First an der Wand, 6 Kandidaten), `R2.html` (rechte Traufe mit ANDEREN Fotos als Codex' Marken, 6 Kandidaten; `R.html` = Fotos der Codex-Marken).
2. Ecke im Foto antippen, Rotmarke in den anderen Fotos pruefen, "Wahl speichern" (Datei `ecken_wahl_<Seite>.json`).
3. Einlesen: `tools/py tools/ecken_wahl_lesen.py ecken_wahl_L.json --aus ecken_gewaehlt_L.json` (je Ecke eine Datei; mehrere Ecken in EINER Datei zusammenfuehren: Feld `ecken` vereinigen).
4. Stufe: `tools/py tools/anschlussdach_ecken.py <objekt.json> <anschlussdach.json> --aus <neu.json> --ecken_wahl ecken_gewaehlt.json` oder Umgebung `ANSCHLUSSDACH_ECKEN_WAHL=<pfad>`. Standard AUS (Stufendatei byte-identisch). Zusammenspiel mit `ANSCHLUSSDACH_OHNE_PROJEKTION` unveraendert.

## Verhalten
- Je Ecke mit `gewaehlt: true` ersetzt der gewaehlte Punkt das Peilungsergebnis (gueltig ohne Zufallsprobe); fehlende Ecken laufen ueber die bisherige Peilung (ggf. "nicht gueltig"). `gueltig` nur wenn L und R vorhanden/gueltig; B faellt wie bisher auf den First der Stufe zurueck.
- `anschlussdach.json`: `ecken.ecke.<E>.quelle` = `klickwahl` | `peilung`, `ecken.wahl` (Ecken, Restfehler), `gestalt_quelle.ecken_quelle` nennt `klickwahl`.
- Restfehler in m = Rueckprojektion des gewaehlten Punkts in die Klick-Fotos (px * Entfernung / f_px, `tools/tor_meter.py`); bei Peilungs-Ecken aus `reproj_px` je Foto, gleiches Lineal. Ohne Kamera: None, nie 0.
- Unbekannter Eckenname oder fehlende/kaputte Datei bei Schalter AN: lauter Abbruch.

## Messung 14.12.2026 (Eingang echt13/anschlussdach.json, Kameras kurz_20261213_003812, Peilungen n_L/n_R08/n_B fest eingespeist)
- T1: md5 alt/neu Stufendatei identisch in 4 Faellen (ungueltig, alle gueltig, je mit/ohne ohne_projektion); `test_anschlussdach_ecken.py` gruen.
- T2: `test_ecken_wahl_stufe.py` erst rot (TypeError), dann gruen (S1-S8).
- T3: R aus `ecken_gewaehlt_R_klick.json` (3,374|21,504|11,856) + L aus n_L (-0,118|21,419|11,837): `gueltig=true`, Restfehler R 0,036 m (3,78 px, 1 Klick-Foto, 18,6 m), L 0,032 m (Peilung, 5,5 px Median); First = Stufe-Fallback (B mehrdeutig). Ausgabe `/media/oem/rcdaten/tmp/klickseite_1214/anschlussdach_T3.json`.

## Offen / Grenzen
- (erledigt 14.12., Zweig klickwahl-fotozahl-1214, siehe unten) Fotozahl der gewaehlten Ecke.
- Kein Bau, keine Kette, kein Bildvergleich in diesem Auftrag; Schnelltest nicht gelaufen (anderer lief). Klickseiten nicht von einem Menschen getippt.

## Fotozahl der gewaehlten Ecke + Zusammenfuehren (14.12.2026, Zweig klickwahl-fotozahl-1214, Plan G1; Tore `regel_fotozahl.md`)
- Vorher: `n_fotos` = Klickzahl (Einzelklick = 1) -> Tor `gestalt_quelle.gueltig` (>= 3) haette den Bau abgelehnt. Jetzt: der Klick waehlt nur den Kandidaten; `n_fotos` = Zahl verschiedener Fotos, deren naechster Eckkandidat (Fotokante, `ecken_peilung.kandidaten`) zur Projektion des gewaehlten Punkts <= `tor_meter.METER_TOR` (0,12 m, px * Entfernung / f_px) liegt, am Punkt NEU gerechnet (`anschlussdach_ecken.stuetzende_fotos`, `stuetzung_je_foto`); Klickfotos zusaetzlich `klick_fotos`. Schwelle 3 unveraendert; < 3 -> Ecke `gueltig=false` mit Ursache, Stufe nicht gueltig. Keine Fotoquelle (od leer) -> ungueltig, nie still gueltig. Protokoll `ecken.ecke.<E>.stuetzung` (n_fotos, n_geprueft, Restfehler m/px, je Foto).
- `tools/ecken_wahl_zusammen.py <export|gelesene Datei> ... --aus <datei>`: vereint Exporte (ecken_wahl_v1) und gelesene Ecken-Dateien; gleiche Ecke + gleicher Kandidat (Punkte <= EINDEUTIG_M) = `bestaetigt {abstand_m, weitere_seiten}`, Klicks vereint; verschiedene Kandidaten = Fehler rc 2, nichts geschrieben.
- Messung: T1 md5 alt = neu in 4 Faellen (Schalter AUS). T3 reale Dateien: R (Kandidat 2) wird von 16 von 60 geprueften Fotos gestuetzt, Median 0,030 m (4,76 px), Klick-Restfehler 0,036 m; mit L (n_L, Peilung) `gueltig=true`, `gestalt_quelle.n_fotos` 15, Tor gueltig. Ausgabe `/media/oem/rcdaten/tmp/klickseite_1214/anschlussdach_T3_fotozahl.json`.
- GRENZE (Gegenprobe): um 0,6 m verschobene Punkte werden von 5-9 von 60 Fotos 'gestuetzt' (Zufallsniveau, Eckkandidaten sind im Fenster dicht). Die Zahl >= 3 trennt gewaehlt/falsch daher NICHT sicher; die Zufallsprobe der Peilung (ZUFALL_Z_MIN) fehlt fuer die Klickwahl. Offen: Zufallserwartung fuer den gewaehlten Punkt rechnen und als Tor nehmen (z. B. 16 gegen 5-9). ANNAHME: unabhaengig = verschiedene Fotodateien; Blickspreizung wird nicht verlangt.
