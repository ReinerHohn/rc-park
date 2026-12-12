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

## Offen

- Im nächsten echten Lauf `audit/massliste.json` samt Uhr Süd und Dachpunkt prüfen. Abnahme bleibt bildgeführt; diese Datei allein beweist noch keinen sichtbaren Modellgewinn.
- Weitere Punktmaßfamilien erst anschließen, wenn ihr Erzeuger je Foto die Rohwerte und die korrekte `art` liefert. Keine Schwellwertlockerung.

## Prüfung 11.12.2026

- `tools/test_massliste_tor.py`: 0 Fehler; `tools/test_tor_wirkung.py`: 0 Fehler; `tools/test_kurzkette_waechter.py`: 0 Fehler; `tools/wissensbaum_luecken.py`: 0 Lücken.
- `bash tools/schnelltest.sh` lief bis zum Ende, meldete 48 Fehler / 2 übersprungen (49:34). Neue Masslisten-Regression war grün. Unabhängige Fehler u. a. fehlender NVIDIA-Treiber/CUDA, schreibgeschützte `/media/oem`-Pfade, begrenzter Platz, fehlende externe Fixtures/`strace` und mehrere offene Befund-Tests. Der Tor-Wirkungs-Wächter fand zunächst fehlende Inventar- und Kurzketten-Feldregistrierung; beide sind ergänzt und ihre gezielten Wächtertests bestehen jetzt.
