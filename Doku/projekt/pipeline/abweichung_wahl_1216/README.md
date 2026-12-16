# Abweichungs-Wahl: "Was ist hier falsch?" je Finder-Fleck (16.12.2026, Planschritt P-N)

Methodenregel Hybrid: erst die Automatik (Abweichungsfinder), dann die Klick-Wahl des Nutzers. Das Werkzeug ist allgemein und hat keinen Sonderfall je Bauteil.

## Werkzeuge
- `tools/abweichung_klickseite.py`: zeigt je Finder-Fleck (aus `finder/liste/abweichungen.json`) EIN Bildpaar aus derselben SfM-Kamera. Links ist das Foto, rechts das Modell (Strahl-Render des Lauf-STL, gleicher Ausschnitt). Der Fleck ist gelb umrandet. Fotos kommen nur aus `befund.fotos` (dort hat der Finder den Fleck gemessen); der ganze Kasten muss im Bild sein, die groesste Abbildung kommt zuerst.
  Der Nutzer tippt auf die Stelle (rotes Kreuz in beiden Bildern) und waehlt eine Klasse: gespiegelt, fehlt, erfunden, form, lage, ok (+ unklar). Export `abweichung_wahl_v1` mit foto_sha256/kamera_sha256.
- `tools/klick_buendel.py bauen` buendelt mehrere Seiten zu einer; `lesen` versteht jetzt auch `abweichung_wahl_v1` (Manifest `abweichung_klick_manifest_v1` mit `--manifest`).
- `tools/abweichung_wahl.py lesen` -> `modelle/<obj>/wahlen/abweichung_wahl.json` (versioniert, `tools/nutzer_wahl.py`, MM83 ohne Umgebungsvariable). Je Wahl: Klasse, Fleck-Kasten, Klickpixel und Sehstrahl (C, d).
- `tools/abweichung_wahl.py stufe` = Kettenstufe `bauplan_abweichung_wahl` (gesamtkette, neben `bauplan_peil_anker`). Sie liest nur und schreibt `audit/abweichung_wahl.json`, ohne ein Modell zu aendern.
  Arbeitsliste: gespiegelt -> `orientierung_pruefen` (Rueckprojektion, Kanten direkt gegen gespiegelt), erfunden -> `nicht_bauen` (`erfunden_veto(D, punkt)`), fehlt -> Bau aus Fotokanten/Fotoauftrag, form -> Formwahl/bauteil-runde, lage -> Peil-Anker laengs des Klick-Sehstrahls, ok -> Finder-Fehlalarm (Skill fehlersucher-luecke).
- Test `tools/test_abweichung_wahl.py` (im Schnelltest).

## Aufruf
```
tools/py tools/abweichung_klickseite.py --finder <lauf>/finder/liste/abweichungen.json --objekt <lauf>/repo/modelle/<obj>/objekt.json \
   --stl <lauf>/repo/modelle/stl/<obj>_1-87.stl --max 24 --seiten Innen --aus_ordner <rcdaten/tmp oder scratchpad>
tools/py tools/klick_buendel.py bauen --teil "Stellen 1-8=<...>/abweichung_1.html" ... --aus sammlung.html
tools/py tools/abweichung_wahl.py lesen export.json --manifest <...>/abweichung_manifest.json --od modelle/<obj>
```
Seiten mit Fotos gehoeren nie ins Repo.

## Erste Sammlung (kurz_20261216_004625)
96 von 126 Flecken lassen sich anklicken. 28 Flecken stehen auf 4 Seiten (Top 24 nach Schwere + alle "Innen"), gebuendelt 1,8 MB.
Innen-Flecken 41 und 46 zeigen die Durchfahrt-Innenwand: Im Foto ist ein Stufenprofil zu sehen, das Modell ist dort glatt. Fleck 82 (Strassenbahn) und Fleck 71 (Geaest) sind Fremdobjekte und gute Kandidaten fuer "Modell ok", also Finder-Fehlalarme.

## Finder-Luecken (Pflichtbeispiele)
- **Zifferblatt-Mitte (Foto IMG_20261128_113957)**: Der Finder fuehrt dort keinen Fleck.
  Ursache 1: Das Foto ist keine Finder-Kamera. `fotokanten_tor.kameras_waehlen` verwirft 512 von 964 Kameras ohne `sfm_guete.klasse` (alle Handy-Zusatzfotos 26./28./29.11.). Die Eingabezaehlung meldet das ROT (53 %), der Lauf geht trotzdem weiter.
  Ursache 2: Die Uhr-Elemente (Finder 113/114) sind "ungeprueft", weil die Zonenableitung keinen Hoehenbereich hat. Damit gibt es keine Messzone.
- **Durchfahrt-Gegenwand f01**: Element "Tordurchfahrt Fassade f01" (Finder 110) ist aus demselben Grund (kein Hoehenbereich) "ungeprueft". Gefuehrt werden nur Innen-Flecken an den Wangen (41, 46, 24, 82), und die stammen aus Commons- und Videofotos.
