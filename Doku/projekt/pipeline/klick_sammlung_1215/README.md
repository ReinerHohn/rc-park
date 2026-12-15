# Klick-Sammlung (15.12.2026, Planschritt P-D, Zweig `klick-sammlung-1215`)
Verwandt: `tools/klick_arbeitsliste.py`, `tools/klick_sammelseite.py`, `tools/klick_buendel.py`, `tools/klick_peilpunkte.py`, `tools/nutzer_wahl.py`,
`tools/form_wahl_lesen.py`, Test `tools/test_klick_sammlung.py`; Bausteine `Doku/projekt/pipeline/ecken_klickseite_1214/README.md` (Ecken-Seite, freier Punkt), `tools/form_klickseite.py`.

Zweck: Die Hybrid-Methode (Automatik, wo sicher; sonst Kandidaten als Bild, Nutzer klickt) auf ALLE Finder-Flecken ausdehnen: EINE Sitzung klicken,
danach baut/prueft die Kette die Wahl DAUERHAFT ein (versioniert, ohne Umgebungsvariable, MM83). Keine neue Klickmethode: nur die bestehenden Seiten.

## Ablauf
1. Arbeitsliste: `python3 -I tools/klick_arbeitsliste.py --finder <lauf>/finder/liste/abweichungen.json --rot <audit>/rot_inventar.json --oeffnungen <audit>/oeffnungen_auto.json --aus A.json --md A.md`
   Klassen (Regeltabelle `REGELN`, Daten statt Sonderfaelle): a Ecke/Anschlusskante, b Formvariante, c Lage/Zaehlung, d Foto fehlt, e Messartefakt/Ablauf.
   Befund ohne Bauteil (rest_rueckschritt) bekommt das Element der Finder-Abdeckung, dessen z-Bereich passt. Bestand-Zeilen `BAUTEIL fenster f03 (West, u, z ...)` -> 3D-Ort ueber den Fassadenrahmen (o, d) aus `oeffnungen_auto.json` (ANNAHME: u ab o laengs d wie `bauteil_bestand_waechter.zeile`).
2. Seiten (Klassen a/c): `tools/py seg tools/klick_sammelseite.py --arbeitsliste A.json --objekt <repo>/modelle/<obj>/objekt.json --stl <stl> --max 24 --je_seite 8 [--klassen c --praefix klick_lage] --aus_ordner DIR`
   Nahe Flecken derselben Klasse (`CLUSTER_M` 1,5 m) = ein Punkt. Kandidaten nur aus Finder-Daten (Fleckmitte, Gegenstueck, +/- `KAND_SPANNE_M` laengs des Kastens). Gebaut mit `ecken_klickseite.sichtfotos_je_ecke` + `seite_bauen` (unter 2 tauglichen Fotos -> `ohne_seite`, Fotoauftrag). Laufzeit ~1,5 min je Punkt (CPU, Job).
   Klasse b: `tools/py seg tools/form_klickseite.py --kurzkette <repo>/modelle/<obj> --bauteile traufe,umgang,durchfahrt --stl <stl> --aus klick_form.html`.
3. Buendel: `python3 -I tools/klick_buendel.py bauen --teil "Kanten 1=klick_kanten_1.html" ... --teil "Formen=klick_form.html" --aus klick_sammlung.html` -> EIN HTML (iframe srcdoc, Reiter, `ALLES kopieren`, title + meta claude:search).
4. Rueckweg (Nutzer schickt den kopierten Text): `python3 -I tools/klick_buendel.py lesen text.json --manifest DIR/klick_kanten_manifest.json --od modelle/<obj>`
   -> `modelle/<obj>/wahlen/klick_peilpunkte.json` (a/c) + `modelle/<obj>/wahlen/form_wahl.json` (b). Mehrere Manifeste (Kanten + Lage): zuerst die Manifeste zu einem `punkte`-Dict zusammenlegen.
5. Kette: `form_wahl_lesen.wahl_laden(od=)` (traufe/umgang/durchfahrt) und Stufe `bauplan_klick_peilpunkte` (`tools/klick_peilpunkte.py pruefen`) lesen die Dateien OHNE Variable; Foto-Hash anders/fehlt = SystemExit (laut), Kamera neu = WARNUNG; `RCPARK_FORM_WAHL=0` / `RCPARK_KLICK_PEILPUNKTE=0` schaltet ab. Die Kurzkette-Kopie bekommt `wahlen/` aus dem Code-Stand (`bauteil_schleife.wahlen_ueberlagern`, Zweig ecken-dauerhaft-1215).

## Stand 15.12. (Lauf kurz_20261215_124004, 130 Finder-Flecken S 54,4 + 35 ROT)
Seiten unter `/media/oem/rcdaten/tmp/klick_sammlung_1215/` (nie ins Repo), Zahlen in `arbeitsliste.md`.
- a: 72 Eintraege (S 39,67), 67 Gruppen; Seiten fuer die 24 schwersten: 21 Punkte auf 3 Seiten, 3 ohne taugliche Fotos (b009 Rundturmdach innen, b012 Sockel, b018).
- b: Formseite traufe (-n), umgang, durchfahrt f00 (3 Bauteile, 2,0 MB). Uhr (Ring/Wulst) = b ohne Variantenbaustein -> nicht klickbar.
- c: Fensterlage (b039, b127, b130, Bestand f03) -> eigene Seite `klick_lage_1.html`.
- d/e: nicht klickbar (Fotoauftrag bzw. Ablaufbefund hoehen_angleich/quellen_veto/eingabe_zaehlung).

## Gesuchte Stelle zeigen (15.12. abends, Zweig `klick-ui-1215`, Test `tools/test_klick_ecke_zeigen.py`)
Anlass b002 (Vordach Nordturm): der gelbe Kreis der Uebersicht = Mittelpunkt der Finder-Kandidaten lag mitten auf einem Balken, Satz 'Nord z 11.3 m, vorbau_f00_z106-120' -
der Nutzer wusste nicht, was er antippen soll. Klasse: Seite zeigte Finder-Fleckmitten statt Geometrie. Jetzt (nur mit `--stl`):
- `modell_ziel`: naechste MODELL-Ecke (>= 2 scharfe Kanten, Knick >= `KNICK_GRAD` 30 Grad) <= `ECKE_SUCH_M` vom Fleck, sonst naechster Punkt auf einer scharfen Kante; keine -> Punkt nicht gezeigt (`ohne_seite`).
- `kanten_beleg` (ecken_kantenpruefung.relevanz_*): liegt die Projektion in keinem Seitenfoto an einer erkennbaren Fotokante -> nicht gezeigt (`ohne_seite`, Grund je Foto).
- Beispielbild (`beispiel_bild`) aus dem besten belegten Foto: lila Modellkante + gelber Pfeil auf die Stelle (`ecken_klickseite.zeichne_ziel`); Uebersicht ebenso statt Kreis. Modellstelle = Kandidat 1.
- Alltagssatz (`alltag_satz`, Wortliste `WORTE` je Bauteilfamilie): oben/unten (z-Bereich aus `_z<dm>-<dm>`), aussen/innen, links/rechts im Beispielfoto, Seite, Hoehe; Kennung nur klein.
- Seite: Anleitung und technische Zeilen eingeklappt (`<details>`), nur die `ZUERST` = 5 schwersten Punkte offen, Rest unter 'Weitere Ecken'.
- Richtungsabgleich (`richtung_beleg`, `zeigen_urteil`): laengs jeder gezeigten Modellkante muss im Foto eine Fotokante GLEICHER Richtung liegen (Gradient quer/laengs >= 1,8, Versatz bis Pose-Toleranz), Ecke >= 2 Kanten; gezeigt nur bei >= 2 so belegten Fotos.
  Messung 15.12. (16 Punkte): aussortiert b004, b009, b013, b016, b024, b031, b034, b035; von 7 Fehlanzeigen 5 weg, b001/b029 (Kante parallel zu Bemalungslinien) bleiben; gute b009/b016 gehen verloren (schwache Kante weiss auf weiss). Schwellen unempfindlich (1,5-2,2).
Grenze: Die Modellstelle ist eine ANZEIGE-Hilfe (wo tippen); gewaehlt wird weiter im Foto (Gestalt aus Fotokanten). Ist das Modell an der Stelle falsch, zeigt der Pfeil die falsche Modellecke - dann 'eigenen Punkt setzen'.

## Grenzen
- Peilpunkte a/c sind heute PRUEFPUNKTE (Abstand Modell -> Punkt, ROT > 0,12 m), noch keine Bauquelle; eine Bauteilstufe nimmt sie ueber `klick_peilpunkte.punkte_fuer(od, klasse=, bauteil=)` (noch keine verdrahtet).
- Kandidaten 'Kasten +/-1 m' sind grobe Finder-Orte; meist ist 'eigenen Punkt setzen' (2 Fotos) der Weg. Die Ecken-Seite nennt die Kandidatenraenge 'Stimmen aus der Peilung' (Text des Bausteins).
- Lagebeleg der Ecken-Fotowahl ist fuer Ecken gebaut: an langen Kanten oft nur 2 Fotos.
- iframe-Zugriff fuer `ALLES kopieren` braucht gleiche Herkunft (srcdoc); gesperrt -> Export je Reiter (Teil meldet `fehler`, Rueckweg lehnt laut ab).
