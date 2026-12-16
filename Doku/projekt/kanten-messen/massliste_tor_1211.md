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
