# Projektionsverlust-Protokoll (14.12.2026, Planschritt G1)

Anlass: Klassen-Audit `Doku/projekt/pipeline/audit_projektion_1214/README.md` - `relief_einsatz.py` zieht den Ebenentrend ab und klemmt auf -0,08/+0,15 m, `fassaden_kette.relief_roh` setzt die Lage auf den LoD2-Grundkoerper. Der Verlust war nicht nachrechenbar. Jetzt wird er protokolliert (NUR Protokoll, Ergebnis unveraendert).

## Was geloggt wird, wo
- Schreiber: `tools/projektion_verlust.py`. Je Wand/Stufe eine JSON neben dem Stufenergebnis: `<wand>_projektion_verlust_relief_einsatz.json` (neben `relief/<wand>.npz`) und `<wand>_voll_projektion_verlust_relief_roh.json`.
- Felder: `trend_cm_je_m` [u, z] (entfernte Neigung), `trend_hub_m` (Ebenenhub ueber die Wand), `offset_m` (Ebenenabstand bei relief_einsatz; bei relief_roh der aus r0 uebernommene Abstand, dazu `vorstand_m`), `klemm_anteil`, `klemm_zellen`, `klemm_summe_m`, `klemm_max_m` (nur relief_einsatz; Zellen, die die Klemme begrenzt hat), `verlust_m`.
- Logzeile: `PROJEKTIONSVERLUST relief_einsatz wand=w00 trend_cm_je_m=+4.8,-0.2 offset_m=+0.005 klemm_anteil=0.0123 klemm_max_m=0.150`.
- Abschalten (Beweis Byte-Gleichheit): `RCPARK_OHNE_PROJEKTION_VERLUST=1`.
- ANNAHME: `verlust_m = max(trend_hub_m, |offset_m|, klemm_max_m)` ist ein grobes Meter-Mass fuer die Warnliste, kein Tor, keine Schwelle im Register (nur Anzeige).
- Grenze: relief_roh kennt die Klemme nicht (sie lief vorher in relief_einsatz); die Trendwerte dort stammen aus der r0-Datei. Nur Laeufe NACH diesem Stand haben Protokolle - alte Laeufe bleiben nicht nachrechenbar.

## Lesen
`tools/py tools/projektion_verlust_lesen.py <laufordner> [--schwelle 0.05] [--json]` - je Stufe Median/Max Meter-Verlust, mittlerer Klemmanteil, Warnliste > 0,05 m je Wand.

## Test
`tools/test_projektion_verlust.py` (synthetisch, CPU, im Schnelltest): rel/npz mit und ohne Protokoll byte-identisch (relief_einsatz und relief_roh), Felder/Logzeile/JSON, Lesewerkzeug.
