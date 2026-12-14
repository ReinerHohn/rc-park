# Klickseite Ecken (14.12.2026, Plan G1)
Verwandt: `tools/ecken_beschreibung.json`, `tools/test_ecken_lesbar.py`, `regel_lesbar.md`, `tools/ecken_klickseite.py`, `tools/ecken_wahl_lesen.py`, `tools/test_ecken_klickseite.py`, Tore `regel_klick.md`, Messung `realtest_ergebnis.json` / `realtest.py`,
Quelle der Idee: Zweig `origin/codex-s0a-1213` (`Doku/projekt/pipeline/s0a_1213/klickvergleich.py`, `traufwahl.html`, `anschluss_fotomarken.json`), Peilung: `peilung_nachzentrieren_1214`.

Zweck: Die Ecken-Peilung ist als alleinige Quelle zu unsicher (Streuung 0,28-0,48 m, zweite Hypothese). Ein Mensch tippt die Ecke in EINEM Foto; die Seite waehlt den
Peilungs-Kandidaten mit kleinstem Bildabstand (<= 25 px Originalpixel, sonst "kein Kandidat"). Baut nichts am Modell; noch KEIN Einbau in die Anschlussdach-Stufe.

## Bedienung fuer den Nutzer (Schritt fuer Schritt)
1. Seite oeffnen: Datei `/media/oem/rcdaten/tmp/klickseite_1214/R.html` (rechte Traufe; ein einziges HTML, kein Server). Am Handy: Datei per USB/Teilen aufs Handy kopieren und im Browser oeffnen (Firefox/Chrome).
2. Die 3-4 Fotoausschnitte zuerst OHNE Markierung ansehen und die gesuchte Ecke suchen (bei R: Ende der Dachtraufe an der Wand).
3. Mit dem Finger genau auf diese Ecke tippen, in dem Foto, das man am besten erkennt.
4. Die Seite waehlt den naechsten nummerierten Kandidaten und zeigt ihn ROT in allen anderen Fotos. Sitzt der rote Kreis dort auch auf der Ecke: gut. Sonst "Neu waehlen".
5. Meldet die Seite "Nicht eindeutig" (zwei Kandidaten gleich nah), ein rot umrandetes Foto antippen (geometrisch bestes zweites Foto). "Unsicher: zweites Foto" erzwingt das. "Markierungen zeigen" blendet alle blauen Kandidaten ein/aus.
6. "Kein Kandidat in der Naehe" = der Tipp lag > 25 px (Originalpixel) von jedem Kandidaten: genauer tippen; liegt die Ecke wirklich bei keinem, ist keiner der Kandidaten richtig (Fotoauftrag).
7. Unten "Wahl speichern": laedt `ecken_wahl_<Seite>.json` in den Download-Ordner; geht das am Handy nicht, den Text im Kasten kopieren und als Datei speichern.
8. Export auf dem Rechner einlesen: `tools/py tools/ecken_wahl_lesen.py ecken_wahl_XXXX.json --aus ecken_gewaehlt.json` (Ecken-Datei mit `gewaehlt: true`, 3D-Punkt, Klicks, Pruefsummen).

## Neue Seite erzeugen
`tools/py tools/ecken_klickseite.py --kandidaten <n_*.json oder Liste> --ecke R --objekt <objekt.json der Kurzkette> [--fotoliste a,b,c,d | --n 4] [--stl modell.stl] --aus <seite.html>`
Ohne `--fotoliste` waehlt `ecken_peilung.sicht_kandidaten` + `ecken_fotowahl.auswahl` die Fotos (mit `--stl` zusaetzlich Verdeckungspruefung). Seiten mit Fotos NIE ins Repo (rcdaten/tmp).
Kandidatenformate: Peilungs-JSON (`punkt` + `alternativen`) oder `{"ecken": {NAME: {"kandidaten": [{"punkt": [x,y,z], "stimmen": n}]}}}`.

## Messung (Realtest R, Codex-Marken als simulierte Klicks, Kurzkette kurz_20261213_003812)
Siehe `realtest_ergebnis.json`: T1 4 von 4 richtig (Kandidat 2, 14 Stimmen), Median 6,46 px (= Codex' Zahl); Zwei-Klick (erzwungen) in allen 4 Faellen Kandidat 2; T2 0 von 20 Zufallsklicks waehlen einen Kandidaten (naechster 45 px); T3 Export -> Rueck-Werkzeug ok.
Browser: Firefox headless (eigenes Profil, Datei-URL `#selbsttest`) fuehrt dieselben Klicks im Seiten-JS aus: 4/4 Kandidat 2, Zwei-Klick Kandidat 2, Fernklick keine Wahl. Grenzen: kein Touch-Test am echten Handy, Download-Knopf im Headless nicht geprueft (nur Struktur), nur Ecke R gemessen, Marken sind Handmarken aus Codex' Referenz (Klick am Nutzer-Auge kann streuen).

## Lesbarkeit (14.12.2026, Plan G1, Tore `regel_lesbar.md`, Test `tools/test_ecken_lesbar.py`)
Befund: Seite nannte die gesuchte Ecke nicht, kein Uebersichtsbild, Ausschnitte ohne Umgebung, Fotowahl ohne `--stl` pruefte weder Laub noch Struktur. Jetzt, fuer jede Ecke gleich (keine Sonderfaelle):
- **Beschreibung als Daten:** `tools/ecken_beschreibung.json` (L linke Traufe, R rechte Traufe, B First; neue Ecke = neuer Eintrag, ohne Eintrag bricht die Erzeugung mit rc 2 ab). Die Seite zeigt den Satz gross ganz oben ("Gesucht: ..."), darunter den Schritt "Wenn du die Ecke im Foto nicht erkennst: Taste Foto taugt nicht".
- **Uebersichtsbild** (< 900 px): das freie Foto, auf dem ein 6-m-Kreis um die Ecke ganz im Bild liegt und am groessten abgebildet ist (`uebersicht_bauen`, ANNAHME Radius 6 m); gelber Kreis = Projektion des Kandidaten-Mittelpunkts, gelber Rahmen = Bereich der Ausschnitte.
- **Ausschnitte mit Umgebung:** Fenster mindestens 320 x 320 Originalpixel (`HALB_MIN_PX` 160), am Bildrand verschoben statt beschnitten (`fenster`).
- **Filter ohne STL** (`foto_taugt`, in `sichtfotos_je_ecke`, frueher `fotos_waehlen`): Gruenanteil (HSV H 25-85, S>=90) > 0,05 = Laub, Laplace-Varianz < 20 = ohne Struktur -> Foto wird nicht gewaehlt; die staerksten 80 Fotos werden geprueft (`FILTER_MAX`), Trichter im Log. Mass je gewaehltem Foto steht in der Seite (`masse`). Schwellen = Arbeitswerte im `schwellen_register.json`.
- **Taste "Foto taugt nicht"** je Ausschnitt: blendet aus (Umschalter "Doch verwenden"), setzt eine davon abhaengige Wahl zurueck, das Zwei-Klick-Verfahren ueberspringt verworfene Fotos. Export: `verworfen_fotos [{ecke, foto, foto_sha256}]`; `ecken_wahl_lesen.py` prueft und reicht es durch (altes Format ohne Feld = leere Liste).
Seiten dieses Stands (rcdaten, nie ins Repo): `/media/oem/rcdaten/tmp/klickseite_1214/L2.html`, `B2.html`, `R3.html`; Browser-Selbsttest `L2_selbsttest.html` + `L2_selbsttest_lang.png`, Vorschau oben `L2_oben_vorschau.jpg`.
Grenzen: Sicht-/Verdeckung ohne STL weiter nur ueber Laub/Struktur (ein Foto mit Geruest oder Gegenstand vor der Ecke wird nicht erkannt - dafuer die Taste); kein Touch-Test am Handy; Gruenfilter bewertet nur die 80 staerksten Fotos.

## Stand 14.12. (Plan G1): Schema, Beispielbild, "Ecke nicht erkennbar", Kantenpruefung
Tore vorab: `regel_beispiel.md`. Test: `tools/test_ecken_beispiel.py` (im Schnelltest). Seiten (nie ins Repo): `/media/oem/rcdaten/tmp/klickseite_1214/L3.html`, `B3.html`, `R4.html`; Selbsttest `L3_selbsttest.html/.png`, Vorschau `L3_oben_vorschau.jpg`.
- **Schema je Ecken-Art** (SVG, Daten in `tools/ecken_beschreibung.json`: Abschnitt `schemata`, je Ecke Felder `art`, `schema`): Traufe = Wand + ansteigende Dachkante, roter Kreis + Pfeil "diesen Punkt antippen", grau "nicht: Putzrand", "nicht: untere Mauerkante"; First = Dreieck, Spitze rot. Schrift 16-18 (viewBox-Einheiten), max. 340 px breit. Steht direkt unter der Beschreibung, VOR dem Foto-Beispiel. `beschreibung_lesen` verweigert eine Ecke ohne Art/Schema/Beispielangabe.
- **Beispielbild** (`beispiel` je Ecke: `art`, `ecke` = Beispieleckenname, `bild` relativ zu tools/): `tools/ecken_beispiele/traufe_R.jpg` (380 px, 19 kB) aus R Kandidat 2 (14 Stimmen, Codex-Marken) im Foto `dl_openverse__ov_0041`, erzeugt mit `tools/ecken_beispiel_bild.py`. First B: nur Hinweis "noch kein Beispiel" (keine Wahl mit Beleg). L (Traufe) zeigt das R-Beispiel (gleiche Art).
- **Taste "Ecke nicht erkennbar"** je Ecke (Umschalter): sperrt Klicks, Export `keine_wahl: [Ecke]` + `keine_wahl_gruende: {Ecke: "nicht_erkennbar"}` (ohne Wahl und ohne Taste: Grund `keine_wahl`). `ecken_wahl_lesen.py` prueft das Feld, reicht es durch und meldet es in der Ausgabe (rc 0, kein Fehler); `ecken_wahl_zusammen.py` traegt es ein und meldet "Grund nicht_erkennbar" im Protokoll; Ecke bleibt ungewaehlt.
- **Kantenpruefung** `tools/ecken_kantenpruefung.py` (Ergebnis `kantenpruefung.json` hier): am projizierten Kandidaten je Seitenfoto Strukturtensor im 25-px-Fenster (Staerke, Richtungskohaerenz) + Z-Wert der Staerke gegen 50 Zufallspunkte je Foto im Ausschnitt (zusammen 200, Seed 1214). Kante ja je Foto: Z >= 2 und Kohaerenz >= 0,35 (Arbeitswerte, Register); je Kandidat: mindestens die Haelfte der Fotos. Messgeraet-Check: R Kandidat 2 = ja (2 von 4 Fotos, z 3,5 / 2,26), Zufallspunkte 6,5 % ja (R), 4,0 % (L), 3,5 % (B).
- **Ergebnis:** L: KEIN Peilkandidat (4) an einer Kante (0 von 4 Fotos je Kandidat); Hauptpunkt L (-0,118|21,419|11,837) z 0,65 / -0,36 / -0,96 / 1,86. B: kein Kandidat (hoechstens 1 von 4). R: Kandidaten 2, 3, 6 ja.
- **Grenzen / ANNAHME:** Schwellen aus genau einem Positiv (R Kand. 2) abgeleitet; Ein-Skalen-Mass (25 px): weiche Kanten in grossen Fotos (z. B. `dl_commons__..._jm04051`, Dach-Wand-Kontakt klar sichtbar) erreichen z < 2, also kann "nein" auch Maskenfehler sein, nicht nur falscher Punkt. Kein Touch-Test am Handy; Selbsttest nur Firefox headless.

## Kandidatenquelle Linienschnitt (14.12., Schalter AUS)
Kantenkontakt Dach-Wand als Schnitt zweier Fotolinien statt auffaelligster Ecke: `regel_linienschnitt.md`, Werkzeug `tools/ecken_linienschnitt.py`.
