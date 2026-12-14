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
- `gestalt_quelle.n_fotos` = kleinste Fotozahl von L/R: ein Einzelklick zaehlt 1 Foto, das Tor `gestalt_quelle.gueltig` (>= 3 Fotos) wuerde den BAU damit ablehnen. ANNAHME-Frage: Klickfotos-Zahl oder Stimmenzahl des Kandidaten? Nicht entschieden, nicht geaendert. Zwei-Klick (zweites Foto) hilft nur auf 2.
- Kein Bau, keine Kette, kein Bildvergleich in diesem Auftrag; Schnelltest nicht gelaufen (anderer lief). Klickseiten nicht von einem Menschen getippt.
