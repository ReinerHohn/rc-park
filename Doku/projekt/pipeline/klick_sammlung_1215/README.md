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

## Lage-Anker (15.12. nachts, Zweig `klick-bau-1215`, `tools/peil_anker.py`, Test `tools/test_peil_anker.py`)
Anlass: Nutzerwahl 15.12. (b002 Vordach Nord, b003 Laterne, b009 Rundturmdach `rund_rund0_dach`, b020 Ortstein) lag nur als `wahlen/peilpunkte_ecken_gut.json` (Format ecken_wahl)
im Repo - `klick_peilpunkte.py` liest nur `wahlen/klick_peilpunkte.json` (klick_peilpunkte_v1) -> weder Pruef- noch Baustufe sah sie (still). Jetzt mit `klick_peilpunkte.py lesen` + Manifest
`/media/oem/rcdaten/tmp/klick_ui_1215/seiten/klick_kanten_manifest.json` umgesetzt (Test A7 prueft das Leseformat).
Kettenstufe `bauplan_peil_anker` (nach `bauplan_klick_peilpunkte`), je gewaehltem Punkt:
1. Ecke aus Fotokanten: `ecken_peilung.peilen` im Fenster `anschlussdach_ecken.WAHL_RADIUS_M` um den Klickpunkt.
2. Abgleich mit dem Klick: ein Klick ist ein SEHSTRAHL (punkt_m ist nur der Kandidat, oft die Modellecke) -> Rueckprojektion der Foto-Ecke ins Klickfoto gegen `pixel_orig`, in Metern
   (`anschlussdach_ecken.wahl_restfehler_m`); Toleranz max(METER_TOR, Klickabstand `abstand_px` in m). <= Toleranz = angenommen (Anker = Foto-Ecke), sonst verworfen; Peilung mehrdeutig ->
   der Klick waehlt, wenn genau EINE Hypothese an ihm liegt; sonst/ungueltig = warnung. Immer mit Grund.
3. Modell: naechste Modell-Ecke (`klick_sammelseite.modell_ziel`) -> Verschiebung je Bauteil (`audit/peil_anker.json`, > 0,12 m = rot, widersprechende Anker = widerspruch).
Bauteil-Stufen holen die Randbedingung ueber `peil_anker.anker_fuer(od, bauteil=<regex>)` (nur angenommene Anker, nie Klickpunkte).
Trockenlauf 15.12. auf kurz_20261215_210958: 0/4 angenommen - b002 Foto-Ecke 0,22 m neben dem Klickstrahl (Peilung fand den staerkeren Knick unter dem Konsolkopf), b009/b020 mehrdeutig,
keine Hypothese am Klick (0,36/0,46 m), b003 Peilpunkt ausserhalb des Suchfensters. Bild: Klickfoto, gruen Klick, blau Kandidat, rot Foto-Ecken.
Grenze: noch KEIN Bauteil-Generator wendet die Verschiebung an (die Familien bauen aus verschiedenen JSON, der Koerper ist verschmolzen); die Peilung sucht die staerkste Ecke im
0,8-m-Fenster, nicht die am Klickstrahl -> naechster Schritt: Fenster laengs des Klickstrahls (Kegel um den Strahl) statt Kugel um den Kandidaten.

### Peilung laengs der Klicklinie (15.12. spaet, Zweig `klick-anker-1215`)
- `peil_anker.peilen_strahl`: Eckkandidaten im Klickfoto nur im Kreis max(abstand_px, TOL_PX) um das Klickpixel, in den uebrigen Fotos im Band um die projizierte Suchstrecke
  (Klick-Sehstrahl, Tiefe Kandidat +- `TIEFE_FREI_M` 2 m); Start = Schnitt Klick-Kandidatenstrahl x Kandidatenstrahl anderer Fotos, Klickfoto muss zustimmen; Verfeinern,
  Spreizung, Mehrdeutigkeit, Zufalls-Gegenprobe wie `ecken_peilung.peilen`. Fotowahl mit Sichtprobe gegen das Kettenmodell (`SICHTWAHL`, Verdeckung/streifend raus).
  Ohne Klickpixel: alte Kugelpeilung. Gemeinsamer Kern `ecken_peilung.kandidaten_maske` (Kreis/Band).
- Messung kurz_20261215_210958 (Bilder `/media/oem/rcdaten/tmp/klick_anker_1215/peil_anker_strahl48.jpg`, `peil_anker_sicht48.jpg`): Kugel 0/4 -> Strahl 1/4 (b002) ->
  Strahl + Sichtwahl, 48 Fotos 2/4 (b002 aus 27 Fotos 0,03 m vom Klick, im Bild in allen Fotos am Balkenkopf; b003 Laterne 0,20 m bei Toleranz 0,26 m, im Bild an einem
  Pfosten, aber Klick liegt auf der Pfostenueberdeckung = unsicher). b009 mehrdeutig (Hypothesen auf Schattenkante), b020 Ortsteinzahnung = wiederholte Ecken laengs des Strahls -> verworfen.
- Stufe jetzt VOR dem Bauplan-Neubau (gesamtkette), damit der Anker im selben Lauf wirkt.
- Bauteilfamilie Vorbauten: `bauteile.vorbau_lage_anker` (in `vorbauten_aus_json`): Anker `vorbau_<fassade>_*` -> Gruppe mit der naechsten Oberflaeche, Verschiebung zur
  naechsten Oberflaeche nur <= Anker-Toleranz und <= Einbindung aus der Wand, sonst Warnung im Beleg; absolut je Lauf; `OHNE_PEIL_ANKER=1` = alter Stand.
  Trockenlauf auf den Daten von 210958: Vorbau f00 Gruppe 0 um 0,034 m (z +0,034) verschoben = 0,4 mm in H0 - Lage BESTAETIGT, praktisch keine Geometrieaenderung.

## Grenzen
- Peilpunkte a/c sind heute PRUEFPUNKTE (Abstand Modell -> Punkt, ROT > 0,12 m), noch keine Bauquelle; eine Bauteilstufe nimmt sie ueber `klick_peilpunkte.punkte_fuer(od, klasse=, bauteil=)` (Lage-Anker siehe oben: `peil_anker.anker_fuer`, angewandt bisher nur von den Vorbauten).
- Kandidaten 'Kasten +/-1 m' sind grobe Finder-Orte; meist ist 'eigenen Punkt setzen' (2 Fotos) der Weg. Die Ecken-Seite nennt die Kandidatenraenge 'Stimmen aus der Peilung' (Text des Bausteins).
- Lagebeleg der Ecken-Fotowahl ist fuer Ecken gebaut: an langen Kanten oft nur 2 Fotos.
- iframe-Zugriff fuer `ALLES kopieren` braucht gleiche Herkunft (srcdoc); gesperrt -> Export je Reiter (Teil meldet `fehler`, Rueckweg lehnt laut ab).
