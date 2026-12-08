# Verbindung zwischen zwei Koerpern aus Fotokanten (Unterast)  ← [kanten-messen](../kanten-messen.md) ← [PROJEKT.md](../../../PROJEKT.md)
> Klasse: zwei Modellkoerper mit Luft dazwischen, die Fotos zeigen die verbindende Flaeche (Anschlussdach, First zur Wand, Wange zwischen Pfeilern).
> Werkzeug `tools/verbindung_kanten.py` (Erkennung + Rueckprojektions-Tor), Baustein `bauteile.verbindung_aus_kanten`, Test `tools/test_verbindung_kanten.py`.
> Format: Datum · Was → ✓/✗/↺/ℹ · Ergebnis · Lehre.

## Gilt
- Ausloeser = Finder-Fleck (`abweichungen.json`, fehlt_kante/versetzt/fehlt_umriss/umriss_innen) -> Kiste um den Fleck (`kasten_aus_fleck`, Rand).
- Hypothesen-Sweep statt 2D-Zuordnung: Strecke Anker->Anker (Modelloberflaeche in der Kiste) durch Luft = Bruecke (Stufe 1); von deren Enden Strecken zu
  jeder Koerperflaeche (Kehle/Traufe, Stufe 2). Stuetzung je Foto = richtungstreue Fotokante, die KEINE Modellkante erklaert; Verdecker = Modell-Render.
- Annahme nur bei >= 3 stuetzenden Fotos, >= 2 Blickwinkelgruppen (Gruppenschnitt), Mehrheit der sehenden Fotos. Rangfolge = Summe (Stuetzung - 1/2)
  ueber alle sehenden Fotos: eine Nachbar-Hypothese, die nur in den Sehebenen einiger Fotos liegt, verliert in den anderen (Widerspruch zaehlt).
- Enden lokal verfeinert (Gitter 6/3/1,5 cm), Streuung = Bootstrap ueber die Fotos mit Neu-Verfeinerung (nicht das Ankerraster).
- Baustein: Huelle der Kantenenden, Enden 0,10 m in den Koerper verlaengert; ebene Kantengruppe -> Platte mit Druck-Mindestdicke (ANNAHME im Beleg);
  < 2 Kanten / kollinear / Fotos uneinig / schon im Modell -> nicht gebaut + Fotoauftrag mit Standpunkt. Gebaut nur, wenn Kanten-F1 mit > ohne.

## Versucht
- 08.12. · Synthetik zwei Klassen (Dach-First am Rundanbau, Wange zwischen Pfeilern) + Nullkontrolle + Gegenprobe eine Gruppe → siehe Test-Kopf/Bericht lueckenschluss-1208.
- 08.12. · Erste Fassung: Rangfolge nach Zahl stuetzender Fotos → ✗ schraege Nachbar-Hypothesen (Wange 0,5 m schief) gewannen, weil sie von mehr Fotos
  "gesehen" wurden · Lehre: Widerspruch der sehenden Fotos muss in die Rangfolge (Sehebenen-Schnitt), nicht nur Mindestzahl.
- 08.12. · Oberflaechenproben je Dreieck gedeckelt → ✗ grosse Wanddreiecke (80 m2) zu duenn beprobt, Wandpunkte galten als Luft, Kehlen an der Wand
  wurden "Bruecken" · Lehre: Dreiecke vor dem Beproben auf die Kiste zuschneiden (`_klippen`).
- 08.12. · Huelle aus First + zwei Kehlen ohne Traufen → ✗ Rueckprojektion schlechter (Pyramide statt Satteldach) · Lehre: Kiste muss die Traufen
  enthalten; das Rueckprojektions-Tor entscheidet, ob gebaut wird.

## Offen
- Nicht-konvexe Verbindungen (Kehle + Gaube) baut die Huelle falsch -> Tor verweigert; braucht Flaechenzerlegung je Kantenzyklus.
- Kurzketten-Stufe fehlt (Finder-Fleck -> verbindung_kanten -> elemente.json-Eintrag mit gestalt_quelle).
