# Tore Ecken-Wahl in der Anschlussdach-Stufe (vorab festgelegt 14.12.2026, VOR dem Test)
Verwandt: tools/anschlussdach_ecken.py, tools/ecken_wahl_lesen.py, tools/ecken_klickseite.py, tools/test_ecken_wahl_stufe.py, tools/tor_meter.py, Doku/projekt/pipeline/ecken_klickseite_1214/README.md.

Schalter ANSCHLUSSDACH_ECKEN_WAHL=<pfad> bzw. CLI --ecken_wahl <pfad>, Standard AUS.
- T1: Schalter AUS -> Stufendatei byte-identisch (md5 alt/neu auf Eingang echt13/anschlussdach.json mit festen Peilungen n_L/n_B/n_R08); tools/test_anschlussdach_ecken.py gruen.
- T2: tools/test_ecken_wahl_stufe.py erst ROT (vor der Umsetzung), dann gruen: Wahl R ersetzt Peilungs-R; fehlende L faellt auf Peilung zurueck; gueltig nur wenn L und R vorhanden/gueltig; Quelle 'klickwahl' protokolliert; Restfehler in m ausgegeben.
- T3: ecken_gewaehlt_R_klick.json (R) + Peilung n_L.json (L, Punkt -0,118|21,419|11,837, 60 Fotos) -> anschlussdach.json gueltig=true, Restfehler L/R in m (tor_meter).
- T4: schnelltest.sh nur wenn kein anderer Schnelltest/Kettenjob laeuft; baum_erzeugen; test_schwellen_beleg gruen.
Ehrlich: Restfehler des Klickpunkts = Rueckprojektionsabstand der Klicks in m (px * Entfernung / f_px), NICHT die Zufallsprobe der Peilung; ein Klick ist Menschenurteil, kein Beweis der Gestalt.
