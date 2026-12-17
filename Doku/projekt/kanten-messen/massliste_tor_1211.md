# Fotomaßliste und generisches Tor (11.12.2026)

## Gilt

Ein Bauteilmaß trägt seine Werte aus den guten Fotos, den daraus übernommenen Modellwert und eine deklarierte Messart:

- `exakt`: Der Modellwert muss innerhalb `3 * 1,4826 * MAD` des Fotomedians liegen.
- `untergrenze`: Verdeckung darf ein Maß verkürzen. Der Modellwert darf nicht kleiner als der größte glaubwürdige Fotowert minus ein halbes H0-Druckmindestmaß sein. Werte oberhalb der bauteileigenen Obergrenze gelten nicht als glaubwürdig.
- Zeitabhängigkeit kann einen Winkel betreffen; sie hebt die Längenprüfung eines beweglichen Teils nicht auf.

`tools/massliste_tor.py` wertet diese Regeln generisch aus und schreibt `audit/massliste.json`. Uhr und Dach sind die ersten Adapter, nicht Sonderlogik im Tor. Das vorhandene Druckmindestmaß stammt aus `tools/schwellen_register.json` (`stufigkeit_tor:D_MIN_H0_MM`). Gestalt und Punktmessung bleiben aus Fotobelegen; die Wolke liefert keine Gestalt.

## Versucht

- Uhr: `uhren_wandbild.punkte_mass` exportiert je Wert nun Foto-ID, Rohwert, Massart und bei der Minutenzeigerlänge die aus dem gemessenen Uhr-Radius folgende Obergrenze. Auch teilweise verdeckte Zeiger werden als kürzere Untergrenzen gespeichert.
- Dach: `dach_punkte.konsens_punkt` exportiert für jede Traufecke eine Leave-one-photo-out-Punktschätzung je Kamera. Das Tor prüft x/y/z mit derselben Exaktregel.
- Kette: `gesamtkette.py` ruft das Tor nach dem Bauplan auf; `kurzkette.py` führt es als zusätzliche Prüf-Stufe aus. Rote Maßwerte sperren beide Abläufe.
- Regression: `tools/test_massliste_tor.py` nutzt die echte Uhr-Fixture `tools/testdaten/uhr_kette1211_f01.npz`: der alte 1,56-m-Minutenzeiger fällt durch, der neue Fotowert von rund 2,04 m besteht. Eine Dach-Eckenprobe belegt dieselbe generische Exaktregel.
- 12.12.2026 Mond 0 Werte aus 0 Fotos → ✓ Ursache Messpfad, nicht Detektor: `punkte_mass` hatte Werte (Nord n 3), `je_foto_daten` blieb leer (suchte `mond` statt `zeiger.mond`). Fix + laute Zeile `MESSPFAD-LUECKE` für jedes Mass mit n > Fotowerte (Test 8c in `tools/test_uhr_variante.py`). Kurzkette 152822: 4 → 2 rot. ✗ „Mond frei" per Streifenberührung statt 25° liess weniger Fotos zu, verworfen.

## Offen
- Süd-Uhr Mond: nur 1 freies Foto (6 von 11 aus denselben 2 Minuten, Minutenzeiger 12–15° neben dem Mond) → Fotoauftrag: 3 Fotos zu anderer Uhrzeit. Nord-Uhr Mond grün, aber MAD-Toleranz ±0,4 m (3 uneinige Werte) = schwache Prüfung. Zweig `uhr-mond-1212` (Sichel/Abstand) wartet darauf.

- Im nächsten echten Lauf `audit/massliste.json` samt Uhr Süd und Dachpunkt prüfen. Abnahme bleibt bildgeführt; diese Datei allein beweist noch keinen sichtbaren Modellgewinn.
- Weitere Punktmaßfamilien erst anschließen, wenn ihr Erzeuger je Foto die Rohwerte und die korrekte `art` liefert. Keine Schwellwertlockerung.

## Prüfung 11.12.2026

- `tools/test_massliste_tor.py`: 0 Fehler; `tools/test_tor_wirkung.py`: 0 Fehler; `tools/test_kurzkette_waechter.py`: 0 Fehler; `tools/wissensbaum_luecken.py`: 0 Lücken.
- `bash tools/schnelltest.sh` lief bis zum Ende, meldete 48 Fehler / 2 übersprungen (49:34). Neue Masslisten-Regression war grün. Unabhängige Fehler u. a. fehlender NVIDIA-Treiber/CUDA, schreibgeschützte `/media/oem`-Pfade, begrenzter Platz, fehlende externe Fixtures/`strace` und mehrere offene Befund-Tests. Der Tor-Wirkungs-Wächter fand zunächst fehlende Inventar- und Kurzketten-Feldregistrierung; beide sind ergänzt und ihre gezielten Wächtertests bestehen jetzt.


## P-D 16.12.2026: 2 rot / 48 = Mond Uhr f00

- mond.r / mond.abstand aus 1 Foto: KEIN Messfehler des Tors. Der Minutenzeiger lag in 9 von 11 guten Fotos (alle ~11:30) ueber dem Mond (Mond gegenueber dem Stundenzeiger); `uhren_wandbild` zaehlt nur freie Monde (> 25 Grad). Klasse zeitveraenderliche Verdeckung: bleibt ROT, Tor-Zeile traegt jetzt Ursache + Fotoauftrag mit zu meidenden Uhrzeiten (`uhren_wandbild.mond_zeitfenster`, `massliste_tor.aus_uhr`), Test `tools/test_mond_verdeckung.py`.

## P-N 16.12.2026: Uhr Mond-Hoehlung und Nabenstern

- Mond f00/f01 war 'innen' gebaut (Hoehlung zur Mitte, Schaft durch die Hoehlung); Foto 113205: Ruecken zur Mitte. Ursache `_mass_maske`: Mitte = aeusserer Rand - R gilt nur fuer Hoehlung innen. Jetzt Ruecken = Ende der Sichel-Mittellinie mit Masse; Mehrheit ueber alle Fotos mit Mond (`punkte.klassen['mond.hoehlung']`, f00 9/9, f01 3/3 'aussen'). mond.r/abstand bleiben ROT (1 freies Foto, Fotoauftrag P-D).
- Nabenstern (Foto: 8 Zacken auf dem Drehpunkt): Messung + Baukasten da, Zackenzahl je Foto aber uneinig (5..12) -> NICHT gebaut, `klassen['nabe.stern']` = ANNAHME/ungemessen. Test `tools/test_mond_hoehlung.py`.

## P-N Teil 2 16.12.2026: Nabenstern-Uneinigkeit und Ziffern (Zweig p-n-uhr-nabe-ziffern-1216)

- Ursache Nabenstern-Uneinigkeit (Klasse PARALLAXE, nicht Raster): der Stern sitzt vor dem Zifferblatt; im Einzelfoto-Ortho (Ebene = Blatt) liegt er je Foto 0,1..0,25 m neben der Scheibenmitte (f00 im Mittel +0,04/+0,12 m, alle Fotos von unten). Das Polarprofil lief um die Scheibenmitte. Die Fotos liefern an der Uhrenmitte nur 0,55..1,5 cm je Pixel - die 1-cm-Masken waren nicht zu grob (Zackenzahl dort sichtbar 8).
- Jetzt `uhren_wandbild.stern_polar`: Mitte = dickste Stelle nahe der Scheibenmitte, Zeiger selbst gesperrt (Masse ausserhalb der Zacken), Periode per Ausgleich nur auf freien Winkeln, Spitzenbreite gemessen. Zusaetzlich `nabenstern_aus_rohfotos` (Rohfoto je SfM-Kamera auf die Blattebene, 5 mm) und `stern_entscheiden` (>= 3 Fotos genau gleich UND Mehrheit; Phase 'fest' nur bei einiger Phase).
- Ergebnis Lauf-Stand kurz_20261216_142148: f00 8 Zacken (10 Fotos einig, Phase fest innerhalb 9 Grad, Spitze 0,266 m) -> gebaut. f01 NICHT gebaut (4,5,6,7,8 - Streiflicht: eine Seite jeder Zacke dunkel + Schlagschatten), `klassen['nabe.stern'].fotoauftrag` = diffuses Licht.
- Ziffern: Strich b / Abstand s kamen aus kleinsten Quadraten der Gesamtbreiten (f01 b 0,066 / s 0,100 gegen Foto 0,09 / 0,05). Jetzt `strich_mass` (Strichlaeufe der Ziffern I..IIII, Median). Baukasten: Luecke < d_min weitete jede Ziffer (Teilung + 1,7 cm); jetzt bleibt die Teilung, der Strich gibt ab (nur wenn er >= d_min bleibt).
- Kante-zu-Kante (`ziffern_kantenfehler`, Median gute Fotos): f00 2,23 -> 1,95 cm, f01 2,91 -> 2,81 cm; Band-IoU f00 0,479 -> 0,455 (duennere Striche), f01 0,297 -> 0,324. Offen: V/X-Glyphen (beschnittene Diagonalen), Lage je Ziffer (IX/X f01 ~5 cm). Test `tools/test_uhr_nabe_ziffern.py` (rote Probe `--alt`). Belege `/media/oem/rcdaten/tmp/p_n_uhr_1216/`.

## P-N Teil 3 16.12.2026: Sonne am Stundenzeiger (Zweig p-n-uhr-sonne-1216, Befund KET195 uhr_f00/f01)

- Befund: Foto = Scheibe mit Strahlenkranz, Modell = schwarzer unregelmaessiger Stern (10 lange Spitzen). Ursachen: (a) Strahlenzahl auf EINEM Kreis 1,4 r um die dickste Stelle der 2,3-cm-Maske samt Zeigerschaft (je Foto 6..14); (b) dickste Stelle neben der Mitte, wenn die Scheibe einseitig dunkel ist (Gesicht/Glanz) -> Zacken laufen ungleich schnell, Spektrum/Abstand lasen 11..15; (c) PARALLAXE: die Zeiger liegen 0,25 m (f00) / 0,17 m (f01) vor dem Blatt - auf der Blattebene schob sich die Sonne in den Innenring und wurde abgeschnitten; (d) Baukasten: Strahlbreite nicht gemessen (0,6 pi r / n, Spitze d_min).
- Jetzt `uhren_wandbild.sonne_ergaenzen`: `zeigerebene_aus_parallaxe` (Nabenversatz je Kamera -> Ebene vor dem Blatt), Rohfoto-Orthos auf DIESER Ebene, `sonne_stimme` (Loecher der Scheibe gefuellt, `stern_polar` mit Kamm-Mitte = Mitte mit gleichmaessigster Zackenfolge, Zaehlung per Zackenabstand UND Umlauf auf geschlossenen Kreisen - Stimme nur, wenn beide gleich), `sonne_entscheiden` (>= 3 Fotos gleich + Mehrheit). Lage = Abstand Nabenmitte -> Sonnenmitte im selben Ortho (parallaxefrei), Strahlphase relativ zum Zeiger (keine Uhrzeit).
- Ergebnis (Stand kurz_20261216_142148): f00 12 Strahlen (8 Fotos einig, keine Gegenstimme), Scheibe 0,264, Spitze 0,404, Fuss 0,129 / Spitze 0,021 m breit, Phase fest (8 Fotos innerhalb 4,4 Grad), Abstand 1,089 m (23 Fotos, MAD 0,039; vorher 1,309 ab Scheibenmitte mit Parallaxe). Druck: Strahl schmaler als 0,9 d_min ab r 0,340 -> jeder Strahl um 0,065 von 0,140 m gekuerzt (ausgewiesen in `klassen['sonne.strahlen'].druck`). f01: keine Stimme mit beiden Zaehlweisen einig -> Scheibe OHNE Strahlen (r 0,204 aus 14 Fotos, Abstand 1,050), Fotoauftrag. Test `tools/test_uhr_sonne.py` (rote Probe `--alt`: 4 Fehler). Belege `/media/oem/rcdaten/tmp/p_n_sonne_1216/`.

## P-N 16.12.2026 abends: Zeiger VOR dem Blatt (Zweig p-n-zeiger-abstand-1216)

- Befund (Sichtpruefung k200237, Uhr Nord/Sued): Zeiger, Nabe, Sonne, Mond lagen in der Blattflaeche (Hoehe Feld + hoch = 0,135 m, niedriger als die Ziffern 0,175 m); V3 (`Wand.zifferblatt`) staffelt sie 0,13..0,25 m vor der Wand, im Foto werfen sie Schatten aufs Blatt.
- Klasse: Reliefstaffelung im Vektor-Baukasten verloren - `zifferblatt_vektor_flaeche` lieferte Blatt UND Zeiger als EINE 2D-Flaeche, `koerper_uhr` extrudierte sie auf EINE Hoehe; die gemessene Zeigerebene (`zeigerebene_aus_parallaxe`, U['zeigerebene']) kam im Bau nie an. Nicht: Vereinigung nach Abzug, Frische.
- Jetzt: `zifferblatt_vektor_flaeche(teil="blatt"|"zeiger")`, `koerper_uhr(Gz=, h_zeiger=)`: Zeigerplatte (Dicke d_min) mit Vorderkante h vor der Randwulst-Vorderkante, Nabenachse traegt sie; Finder-Kapseln (zeitveraenderlich) in der Zeigerebene. Ohne Messung (< 3 Fotos) bisheriger Bau + Hinweis 'OHNE Zeigerebene'. Test `tools/test_uhr_zeigerebene.py` (rote Probe --alt).
- Messung k200237: Nord f00 h 0,254 m (18 Fotos, MAD 0,031), Sued f01 h 0,167 m (7 Fotos, MAD 0,027). ANNAHME: Bezug = Vorderkante Randwulst (Ebene des Aussenkreises); Stunden- und Minutenzeiger in EINER Ebene (nur die Nabe gemessen).
- Offen: absolute Uhrlage - Modell-Randwulst f00 bei w -0,23, Aussenkreis der Rohfotos (mitte_fotos.w) bei -0,556 (f01: -0,07 gegen -0,10).


## P-N 17.12.2026: Stunden- und Minutenzeiger je eigene Ebene, Breite je Arm (Zweig p-n-zeiger-ebenen-1217)

- Anlass: ANNAHME 4/5 des Zeigerabstand-Fixes (nur die Nabe gemessen, beide Zeiger EINE Platte; Zeigerbreite = d_min). Foto: Zeiger getrennt, Minutenzeiger vorn (Sued: Schlagschatten des Minutenzeigers auf dem Blatt), Arme breiter.
- Messung `uhren_wandbild.zeiger_ebenen_aus_rohfotos` + `zeiger_ebenen_entscheiden` (Kettenschritt `zeiger_ebenen_ergaenzen` nach der Sonne): Rohfoto-Ortho je SfM-Kamera auf der NABENEBENE. Minutenzeiger = QUER-Parallaxe der Zeigerlinie (Versatz an der Nabe a = a0 - dh g_quer, Theil-Sen ueber die Fotos; a0 = fester Formversatz). Stundenzeiger = LAENGS-Parallaxe der Sonne (|Nabe->Sonne| = Laenge - dh g_laengs) - die Querlinie der Stundenarme war unbrauchbar (Mond- und Sonnenarm nicht kollinear, a0 bis 6 cm). SE per Bootstrap (fester Keim), getrennt bei > 2 SE. Breite je Arm = Aussenbreite des Querprofils auf halber Hoehe, Median der 0,1-m-Abschnitte (Doppelstaebe = EIN Zeiger).
- Ergebnis (Stand k224400): Nord f00 Minute 0,264 (dh +0,010, SE 0,004, 23 Fotos), Stunde 0,153 (dh -0,101, SE 0,019, 23 Fotos) -> 0,111 m (5,6 SE); Sued f01 Minute 0,177 (SE 0,009, 13), Stunde 0,096 (SE 0,015, 14) -> 0,081 m (4,7 SE). Breiten f00 Minutenarm 0,128 / Gegenarm 0,055 / Sonnenarm 0,061 / Mondarm 0,043; f01 0,114 / 0,058 / 0,118 (Doppelstab, im Foto sichtbar) / 0,045. Laenge Nabe->Sonne neu 1,165 (f00, vorher 1,089) / 1,133 (f01, vorher 1,050).
- Bau: `zifferblatt_vektor_flaeche(teil="stunde"|"minute")`, `relief_einsatz.koerper_uhr(platten=[(G, h), ...])`: je Zeiger eine Platte (Dicke d_min, Vorderkante h vor dem Randwulst), Nabe/Stern in der Minutenplatte, Stundenplatte mit Nabenscheibe (ANNAHME: Druckverbindung, vom Stern verdeckt), EINE Achse traegt beide; Arme >= d_min (0,8 mm = 7 cm real). Durchdringen sich die Platten, rueckt die Stundenplatte druckbedingt nach hinten (Beleg nennt beide Werte). Finder-Kapseln je Zeiger in seiner Ebene. Nicht getrennt -> EINE Platte + Hinweis 'Zeigerebenen NICHT getrennt', `klassen['zeiger.ebenen'].fotoauftrag`.
- Test `tools/test_uhr_zwei_zeiger.py` (synthetische Rohfotos + Bau, rote Probe --alt 8+ Fehler). Bilder `/media/oem/rcdaten/tmp/p_n_zwei_zeiger/uhr_f00_foto_alt_neu.jpg`, `uhr_f01_foto_alt_neu.jpg`, Fits `ze_f00.jpg`/`ze_f01.jpg`.
- ANNAHME offen: Bezug der Ebene = Mitte des sichtbaren Zeigers, gebaut als Vorderkante; Mondabstand weiter aus den Blattmasken (Laengs-Parallaxe nur an der Sonne korrigiert); Minutenlaenge aus der Zeichenmaske (nicht neu gemessen). Sued: Zeigerstellung aus Foto 044, Vergleichsfoto 217 zeigt andere Uhrzeit.

## P-N 17.12.2026: Gegenende Minutenzeiger (Endstueck) + Sonnenstrahlen (Zweig p-n-zeiger-endstueck-sonne-1217)

- Befund (eigener Vergleich Foto/Modell Nord f00, Bild `p_n_zwei_zeiger/uhr_f00_foto_alt_neu.jpg`): Endstueck am Gegenende des Minutenzeigers fehlt; Sonne mit "mehr/spitzeren Zacken" als im Modell.
- Messung Gegenarm: `uhren_wandbild.arm_profil` / `arm_ende` / `arm_umriss_entscheiden` (in `zeiger_ebenen_aus_rohfotos`/`_entscheiden`): Querprofil je 2,5-cm-Abschnitt in den Rohfoto-Orthos der Nabenebene, Blatt (Ring/Ziffern) um +h_nabe g verschoben maskiert, Fotos mit falsch herum gelegtem Arm (Stab = Pfeilarmbreite) verworfen, Median je Abschnitt >= 3 Fotos. Form im Foto: Stab, ab s ~1,1..1,3 trompetenfoermig breiter, Ende mit flacher Kerbe (Schwalbenschwanz; Ausschnitte `/media/oem/rcdaten/tmp/p_n_endstueck_1217/gegen_f00.jpg`).
- Ergebnis k224400: f00 Stab 0,050, breiter ab 1,33, bis s 1,40 gemessen 0,109 (15 Fotos, 1 verworfen); Ende nur in 2 Fotos gesehen (1,59/1,62) -> gegen_r 1,564 der Masken + ANNAHME letzte Breite ab 1,40 + Fotoauftrag. f01 Stab 0,053, breiter ab 1,34, bis 1,44 gemessen 0,169 (6 Fotos, 4 falsch herum verworfen); Ende 2 Fotos (1,50) -> gegen_r 1,566 + ANNAHME. Kerbe ~0,025 m < d_min (nicht druckbar, nicht gebaut).
- Bau: `bauteile.gegen_umriss_punkte` (Umriss je Abschnitt, jede Breite >= d_min) in der Minutenplatte; Finder-Kapsel ueber dem Endstueck. Test `tools/test_uhr_gegen_endstueck.py` (rote Probe --alt 4 Fehler).
- Sonne: Zaehlung bestaetigt f00 12 Strahlen (Polar-Abwicklung `sonne_polar_f00.jpg`, 5 (Raster 5 mm) bzw. 7 Fotos (3 mm) mit beiden Zaehlweisen einig 12, je 1 Foto 11, keine Zwischenzacken) - "mehr Zacken" nicht belegt. Ursache des Eindrucks: Druck-Oeffnung kuerzte jeden Strahl um 0,065 m (Spitze 0,021 < 0,9 d_min) -> Stummel halber Laenge. Jetzt Breite = max(Fotoform, d_min), Strahl behaelt gemessene Laenge (Kantenfehler quer <= 2,4 cm statt 6,5 cm Laenge; synthetisch IoU gegen rohe Fotoform 0,84 -> 0,87, Spitze 0,355 -> 0,449 von 0,45). Test `tools/test_uhr_sonne.py` Teil 4.
- Sued f01 Strahlen: auf der STUNDENebene (h 0,096 statt Nabenebene 0,167) zaehlen 2 Fotos (044, 113932) einig 12 Strahlen (Kettenstand: 0 Stimmen); 153618/153146 Zackenabstand 12, Umlauf uneinig -> 2 < 3 Fotos, weiter ohne Strahlen + Fotoauftrag. Offen: Sonne auf der gemessenen Stundenebene messen (Reihenfolge sonne_ergaenzen -> zeiger_ebenen_ergaenzen).

## 17.12.2026: Typfeld je Eintrag (Zweig fix-massliste-anzahl-1217)

- Befund (kurz_20261217_164222, kurzkette.log:465): `zeiger.sonne_strahlen` modell 0, median 9.5 als "9.5 m" gemeldet - das Tor behandelte jede Groesse als Laenge.
- Klasse: Einheit/Typ der Messgroesse fehlte. Jetzt `typ` je Eintrag in `punkte.werte`, gesetzt vom ERZEUGER (`uhren_wandbild.py`): `mass_m` (Laengen/Koordinaten), `anzahl` (Stueck: ganzzahlig, Zaehlregel `massliste_tor.zaehl_mehrheit` = dieselbe Funktion wie `uhren_wandbild.haeufigster`, Toleranz floor(3*1,4826*MAD) Stueck), `profil_m` (Liste [s, b], z. B. `zeiger.gegen_profil`: noch keine Profilregel -> rot mit Grund statt "Modellmass fehlt"). Fehlender/unbekannter Typ -> rot "typ fehlt" (kein Raten aus dem Namen). Schema `massliste_tor.v2`, Meldezeile mit Einheit.
- Offen (ROT, nicht gruen gemacht): f01 Modell 0 Stueck kommt aus `sonne_entscheiden` (Rohfoto-Orthos uneinig -> `sonne_strahlen=0`), der Masslisten-Eintrag stammt aber aus den Zeichenmasken (13/9/10/8 -> 10). Zwei Quellen fuer dieselbe Zahl; das Tor nennt jetzt Ursache + Fotoauftrag. Zaehlung kommt NICHT aus `tools/foto_zaehlung.py`, sondern aus der FFT-Periode bzw. `sonne_entscheiden` (offen).
- Geschwister ohne Masslisten-Pruefung: Nabenstern-Zackenzahl (`klassen['nabe.stern']`) und Rohfoto-Strahlenzahl (`klassen['sonne.strahlen']`) stehen nur in `klassen`, nicht in `werte`.
