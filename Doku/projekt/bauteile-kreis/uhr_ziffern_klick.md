# Klickabfrage Ziffernlage Turmuhr (15.12.2026, Planschritt P-N, Zweig uhren-1214)
Werkzeug `tools/uhr_ziffern_klick.py` (Seite + Rueckleser), Test `tools/test_uhr_ziffern_klick.py` (im Schnelltest), Bau `bauteile.Wand.zifferblatt(ziffern=)` +
`bauteile.uhr_v3_bauen` hinter dem Schalter `RCPARK_UHR_ZIFFERN_WAHL=<ziffern_lage.json>` (Standard AUS). Vorbild Klickseiten: `Doku/projekt/pipeline/ecken_klickseite_1214/README.md` (Zweig klick-g1g2-1214; deren Werkzeuge wurden NICHT uebernommen, die Uhr-Seite ist eigenstaendig).

## Messung vor dem Entwurf (Frage: liefern 4 Taps XII/III/VI/IX + Ringtap etwas Neues?)
Zeichenmaske je 30-Grad-Sektor (`uhr_f00_0.npz`/`uhr_f01_0.npz` aus `/media/oem/rcdaten/tmp/uhr1215/run`, Skript `/media/oem/rcdaten/tmp/uhr1215/klick/ziffer_lage_mess.py`):
- Fotoziffern sitzen auf dem 30-Grad-Raster. Fit Mittenversatz + Drehung + Radius: Nord 0,012 m / 0,17 Grad, Rest RMS 0,012 m (max 0,029); Sued 0,04 m / -0,06 Grad, RMS 0,033 m (max 0,070, ohne Ausreisser I).
- V3 gegen Foto ist FORM: Bandhoehe 0,55 m statt 0,76 m, Breiten bis 0,16 m schmaler (IIII, VIII, XII). Groesster Kastenrand-Abstand: Nord 0,10 m, Sued 0,16 m.
  Ausnahme Sued I: 0,36 m, dort ist die Maske gestoert (Ausreisser der Breitenregel). Die 0,48 m aus NICHTS_GEBRACHT habe ich so nicht gefunden.
- Ergebnis: 4 Pflicht-Taps braechten nur die Lage. Die kennt die Maske schon auf 1-3 cm (Nord) bzw. 3-7 cm (Sued). Ein Fingertipp bei 1,1-2,6 px/cm ist etwa genauso ungenau.
  **Alternative = kleinste Abfrage:** gemessene Kaesten zeigen. Passt alles, braucht es 0 Taps ("Alle Ziffern passen"). Sonst je falscher Ziffer "passt nicht" + 1 Tipp auf die Ziffermitte.
  Der Ringtap entfaellt, weil Mitte und Durchmesser schon gemessen sind (MAD 0,019 / 0,056 m).

## Seite
`tools/py tools/uhr_ziffern_klick.py seite --audit <modelle/OBJ/audit> --daten /media/oem/scan/rc-park_daten/<OBJ> --stl <modell.stl> --aus <seite.html>`
- Fotowahl: zuerst die Fotos der Stufe (`zifferblatt_fotos`, dann `mitte_fotos.je_foto`). Rang = Bildradius x Frontalitaet. Es gilt die Frontalitaetsgrenze von `uhr_auf_ebene.fotos_fuer`. Die Bildgroesse muss zur Kamera passen.
  Sicht wird per STL geprueft: Was naeher als Abstand minus Uhrradius liegt, gilt als Verdecker.
- Gruen = Kasten aus der Zeichenmaske (Mitte p1..p99, Hoehe = `vektor.ziffer.hoehe`). Ausreisser der Breitenregel stehen auf dem Raster mit Regelbreite.
  Rot gestrichelt = V3-Baukasten, nur zum Vergleich. Gelb = Aussenrand.
- Bedienung am Handy: Ziffern-Tasten 52 px hoch, Tipp per pointerdown. Fuer die Antwort gibt es die Taste "Text kopieren" (kein Download).
- Schema `uhr_ziffern_wahl_v1`: `uhren_sha256`, `ebenen_sha256`, je Uhr `bestaetigt`, `passt_nicht`, `klicks[{ziffer, foto, pixel_orig, foto_sha256, kamera_sha256}]`, `fotos[{.., verworfen}]`.

## Rueckleser
`tools/py tools/uhr_ziffern_klick.py lesen <export.json> --audit .. --daten .. --aus ziffern_lage.json` (rc 0 ok, 2 Fehler, 3 nichts beantwortet). Schema `uhr_ziffern_lage_v1`.
- Ein Tipp wird zum Strahl der SfM-Kamera (k1 entzerrt) und exakt mit der gepeilten Wandebene geschnitten (E ist linear in u, z). Bei 2 Fotos kommt eine Triangulation als Gegenprobe dazu (`tri.dw_zur_ebene`).
- Laut ablehnen bei: Pruefsumme von Foto, Kamera oder uhren_auto falsch, falschem Schema, Tipp ausserhalb des Ziffernrings, Tipp mehr als 15 Grad neben dem Sektor der Ziffer,
  zwei Tipps weiter auseinander als die halbe Zifferhoehe, "passt nicht" ohne Tipp, Ziffer ohne Maske und ohne Tipp.
- Lage kommt aus dem Tipp, sonst aus der Maske. Die Form (Hoehe, Breite, Strich b) kommt immer aus der Maske.

## Bau (Schalter AUS)
`RCPARK_UHR_ZIFFERN_WAHL=<ziffern_lage.json>`: `uhr_v3_bauen` baut jede Ziffer an ihrer gemessenen Mitte, radial ausgerichtet, mit gemessener Hoehe und Breite (V3-Glyphe gestreckt) und Strich b.
Ist die Datei unlesbar oder unvollstaendig, bricht der Bau mit RuntimeError ab. Hat eine Uhr keinen Eintrag, wird V3 gebaut und das im Hinweis vermerkt.
Test E1: ziffern = V3-Kaesten ergibt das gleiche Volumen wie ohne (Verdrahtung bitgleich).

## Seite 15.12. (scratch, nie ins Repo)
`/media/oem/rcdaten/tmp/uhr1215/klick/uhr_ziffern.html` (346 kB, 3 s), Bildschirmfoto `seite.png`, Ausschnitte `seite_a.jpg` (Nord), `seite_s.jpg` (Sued).
- f00 Nord: eigen 113128 (Frontalitaet 0,78) und 113205 (0,73). Die gruenen Kaesten liegen sichtbar auf den Ziffern; V3 (rot) ist schmaler und kuerzer. In 113205 laeuft ein Mast durch III/IIII.
- f01 Sued: od_08 (0,99) und commons 044 (0,73). In od_08 ist die Uhr klein (Radius 169 px) und unscharf, die Kaesten passen. In commons 044 (anderer Anstrich, schwarzes Blatt) liegen Ring und Kaesten um etwa 10-20 px versetzt.
  Das liegt an der Pose, nicht an der Ziffer, und ist ein Fall fuer "Foto taugt nicht".
- Vorher stand bei Sued od_03 (Frontalitaet 0,39) auf der Seite, mit deutlich falschen Kaesten. Fix: Frontalitaetsgrenze der Stufe.

## Offen
- Nutzerklicks fehlen, daher noch KEINE gepaarte Messung. Danach kommt die Kurzkette mit Schalter AN gegen Null, Finder gesamt und Zone Sued.
- Nicht geprueft: Touch am echten Handy.
- Zu pruefen bleibt, ob die Finder-Verschlechterung durch erhabene Ziffern (h_min) mit Maskenform/-lage verschwindet. Dazu RCPARK_UHR_RELIEF_DRUCK=1 + Schalter gepaart messen.

## Export 15.12. und Gegenproben vor der gepaarten Messung
- Export `/media/oem/rcdaten/tmp/klickseite_1214/export_uhr_ziffern_1215.json`: Bei beiden Uhren ist "Alle Ziffern passen" bestaetigt. Es gibt 0 Klicks und kein verworfenes Foto.
  Der Rueckleser gibt rc 0 und schreibt `/media/oem/rcdaten/tmp/uhr1215/klick/ziffern_lage.json`: je Uhr 12 Ziffern, Quelle Zeichenmaske.
- **Verfaelscht commons_orig2__044 die Sued-Maske?** Nein. Gemessen mit `klick/maske_044.py`, Mehrheit je Pixel im 1-cm-Raster der Einzelfotos, Bezug alle 5 Fotos.
  - Nur 044: Ziffermitten weichen im Median 0,016 m ab (max 0,16 m bei VI, dort steht der Zeiger).
  - Ohne 044 (3 gute Fotos): Median 0,018 m, max 0,10 m.
  - Nur od_08: Median 0,028 m.
  - Grund: Jedes Einzelfoto wird auf seine eigene Scheibe (Hough-Mitte und -Radius) normiert. Der Posenversatz von 044 auf der Klickseite (10-20 px) geht deshalb nicht in die Maske ein.
  - 044 ist das schaerfste Sued-Foto (Laplace 610, die anderen 98-207) und damit das Gestaltfoto.
- **Sind die Kaesten zu klein?** Gemessen mit `klick/kasten_gross.py`: Ziffernpixel je Sektor ohne Kreislinien in den Einzelfotos 113128, 113205 und od_08.
  - Im Median liegen 4,2-4,6 % der Pixel ausserhalb des Kastens (max 12-15 % bei V/VI, dort liegt der Zeiger).
  - Breite: Kasten 1-6 % schmaler als p0,5..p99,5 der Pixel, also 0,6-3 cm. Das entspricht der Definition p1..p99.
  - Hoehe: Kasten 2-10 % hoeher.
  - Strich (Flaeche / Laenge, I..IIII): Nord 0,107 / 0,080 m gegen b 0,096. Sued od_08 0,024 gegen 0,066; das Foto ist klein (0,7 px/cm), die Zahl taugt dort nicht.
  - Damit ist kein systematisches "zu klein" belegt, es gibt keine Korrektur.
  - Geprueft und ohne Befund: Erosion/Maskenschwelle (die Hoehe ist eher groesser), Hoehe als Median ueber die Ziffern (+2..+10 %), k1 (die Einzelfotos sind entzerrte Wandbilder).
  - Kontaktbild `klick/kasten_gegen_maske.jpg`: Die Kaesten umschliessen die Glyphen. Sued I (rot = Rasterersatz fuer den Ausreisser) liegt in od_08 auf einer Stelle ohne sichtbare I.

## Gepaarte Messung 15.12. (mess2, Finder 1c175, 160 Kameras --kameras_wie fin_tor) - NICHT uebernehmen
Skripte `/media/oem/rcdaten/tmp/uhr1215/mess2/messlauf2.sh` und `messlauf3.sh`. run2 = Kopie von run mit tools aus diesem Zweig.
Zonen nach `uhr_v3_tor.zone_summe`: Nord mit rand 0 / Abstand 4 m, Sued mit rand 1 / Abstand 5 m. Damit sind die Bezugszahlen 0,56 / 1,45 reproduziert.
- **null** (Schalter AUS, STL 83c0c3bd): Gesamt 52,55, Nord 0,56, Sued 1,45. BAUWEISE 63/66.
- **wahl** (Maskenziffern, flach 0,34 mm wie V3): Gesamt 52,54, Nord 0,56, Sued 1,46. Foto-F1 uhr_f01 0,455 gegen 0,461. Neutral: Die flachen Ziffern sieht kein Messgeraet.
- **wahl_relief** (+ RCPARK_UHR_RELIEF_DRUCK=1): Gesamt 53,60 (+1,05), Sued 2,50 (+1,05). Foto-F1 uhr_f01 0,579 gegen 0,461 (+0,118, SE 0,020), uhr_f01_3 0,493 gegen 0,302.
  Neuer Finder-Fleck: zuviel_kante 1,05 am Ring oben (dz +1,76).
- **wahl_rz** (nur Ziffern/Zeiger erhaben, Randwulste V3-hoch; Messvariante RCPARK_UHR_RELIEF_DRUCK=ziffern): Gesamt 52,84 (+0,30), Sued 1,86 (+0,40).
  - Der Fleck am Ring oben sinkt auf 0,26. Damit stammen etwa 0,65 des Rueckschritts von den angehobenen Randwulsten.
  - Etwa 0,4 stammen von den erhabenen Ziffern: zuviel_kante unten (dz -2,24) 0,23 -> 0,45, oben 0,18.
- Nord unveraendert in allen Varianten. Grund: uhr_v3_tor hat fuer Nord 'alt' gewaehlt (Vektor-Variante), V3 und damit der Schalter wirken dort nicht.
- **Ursache (Hypothese, nicht bewiesen):** Erhabene Kanten (Wulst und Ziffern 7 cm) erzeugen im Finder Modellkanten, die er in den Fotos nicht in gleicher Lage findet.
  Foto-F1 sagt dagegen "besser". Die Lage der Ziffern ist es nicht, denn sie stammt jetzt aus der Maske und trotzdem bleibt +0,40. Offen ist, ob der Finder Reliefkanten zu streng wertet oder ob Hoehe/Profil (Wulst) falsch sind.
- Detailbild Sued (neben_null / neben_wahl_relief, IMG_20261128_113957):
  - Ziffern mit Relief sichtbar und lesbar, flach kaum. Ring/Wulst deutlich.
  - Der Minutenzeiger des Modells (feste Zeit, ANNAHME) laeuft ueber den Aussenring hinaus nach rechts oben. Das gab es schon vorher, der Finder maskiert es.
- Detailbild Nord (113205): in allen Varianten identisch (Vektor-Uhr, Ziffern erhaben, Zeiger aus dem Foto).

## Wahl versioniert + Kastengroesse 15.12. abends (Zweig uhr-wahl-1215, mess3) - Sued-Finder besser
- **Wahl dauerhaft:** `modelle/schwabentor-1122/wahlen/uhr_ziffern.json` = Export der Klickseite (uhr_ziffern_wahl_v1, beide Uhren bestaetigt, 0 Tipps).
  - `uhr_ziffern_klick.wahl_aufloesen` liest sie ueber `tools/nutzer_wahl.py` ohne Umgebungsvariable (RCPARK_UHR_ZIFFERN_WAHL=<pfad> geht vor, `=0` schaltet ab).
  - Die Ziffern kommen bei jedem Bau frisch aus der aktuellen Zeichenmaske. uhren_auto oder Kamera neu gerechnet = laute WARNUNG; Klickfoto fehlt/anders = Abbruch.
  - Kurzkette: `bauteil_schleife.wahlen_ueberlagern` kopiert den ganzen Ordner wahlen/ aus dem Code-Stand.
  - Detektor `test_nutzer_wahl_dauerhaft` W6 findet jetzt auch eine Wahl-Variable, die in einer anderen Datei gelesen wird als die Klickdaten (vorher: bauteile.py unsichtbar).
- **Ursache "Kaesten zu klein":** nicht der Kasten, sondern die Glyphe. `Wand.zifferblatt` setzte die ZELLENSUMME auf die Kastenbreite. Die aeusseren Striche lagen damit um eine halbe Strichbreite je Seite innen. Beispiel Nord II: gebaut 0,217 m statt 0,243 m.
  - Neu: `bauteile.ziffer_striche` legt die aeusseren Strichkanten auf den Kasten.
  - Zusaetzlich addiert die Maskenbreite den Pixelfussabdruck quer zur Ziffer (Median-Abstand der Projektionswerte: Achse 1 px, schraeg ~0). Vorher fehlte bei III/VI/IX/XII 1 px = 2,3 cm.
  - `v3_kaesten` meldet die sichtbare V3-Glyphe. Der V3-Bau ist bitgleich (null 83c0c3bd = mess2/null).
- **Gepaart** (run3 = run2 mit Code uhr-wahl-1215, Finder `--kameras_wie fin_tor`, Zonen wie oben):
  - null (V3): Gesamt 52,55, Sued 1,454.
  - alt (Maskenkaesten mess2): Gesamt 52,54, Sued 1,456.
  - neu: Gesamt 52,29, Sued 1,22 (3 statt 5 Flecken). Nord 0,564 unveraendert, dort baut uhr_v3_tor die Vektor-Uhr.
  - Foto-F1 (`--nur_zonen uhr_`, 9 Fotos): uhr_f01 null 0,321, neu 0,314, alt 0,312 (SE 0,004) = neutral. BAUWEISE 63/66 in allen Varianten.
  - Bild `mess3/neben_neu/neben_detail_uhr_f01.jpg`: Ziffern etwas breiter, weiterhin flach (Sued bleibt flach, kein Relief).
- **Hinweis:** Alle 4 Klickfotos melden "Kamera neu gerechnet". kanten/kam.json wurde seit der Klickseite (12:38) neu geschrieben. Mit 0 Tipps ist das ohne Wirkung.
