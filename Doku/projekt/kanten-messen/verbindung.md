# Verbindung zwischen zwei Koerpern aus Fotokanten (Unterast)  ← [kanten-messen](../kanten-messen.md) ← [PROJEKT.md](../../../PROJEKT.md)
> Klasse: zwei Modellkoerper mit Luft dazwischen, die Fotos zeigen die verbindende Flaeche (Anschlussdach, First zur Wand, Wange zwischen Pfeilern).
> Werkzeug `tools/verbindung_kanten.py` (Erkennung, Rueckprojektions-Tor, `--pruefen` Diagnose einzelner Strecken), Baustein
> `bauteile.verbindung_aus_kanten` (+ `verbundene_kanten`), Test `tools/test_verbindung_kanten.py` (Schnelltest). Zweig lueckenschluss-1208.
> Format: Datum · Was → ✓/✗/↺/ℹ · Ergebnis · Lehre.

## Gilt
- Ausloeser = Finder-Fleck (`abweichungen.json`, fehlt_kante/versetzt/fehlt_umriss/umriss_innen) -> Kiste um den Fleck (`kasten_aus_fleck`, Rand).
- Hypothesen-Sweep statt 2D-Zuordnung: Strecke Anker->Anker (Modelloberflaeche in der Kiste, Raster 0,18 m) durch Luft = Bruecke (Stufe 1); von deren
  Enden Strecken zu jeder Koerperflaeche (Kehle/Traufe, Stufe 2). Stuetzung je Foto = richtungstreue Fotokante, die KEINE Modellkante erklaert,
  bei freier Sicht (Verdecker = Modell-Render), MINUS kleinere Stuetzung auf den Parallelen +-6 px (Kante = Linie, Textur = Flaeche).
- Annahme: >= 3 stuetzende Fotos, >= 2 Blickwinkelgruppen (Gruppenschnitt), Mehrheit der sehenden. Rang = Summe (Stuetzung - 1/2) der sehenden Fotos.
  Grobsuche ohne Textur-Gegenprobe, die 25 besten werden verfeinert (8/4/2/1 cm, letzte Stufen mit Gegenprobe); Bruecke muss danach noch in Luft liegen.
- Streuung = Bootstrap ueber die Fotos mit Neu-Verfeinerung. Misst Wiederholbarkeit, NICHT systematische Fehler (korrelierte Videobilder).
- Baustein: nur verbundene Kanten (gemeinsames Ende oder parallel + Viereck in Luft), Huelle, Enden bis in den Koerper gezogen + 0,10 m; ebene Gruppe
  -> Platte Druck-Mindestdicke (ANNAHME im Beleg). Tor: Kanten-F1 im Mittel besser UND in der Mehrheit der Fotos besser, sonst Fotoauftrag mit Standpunkt.

## Versucht
- 08.12. · Synthetik Dach-First + Wange + Nullkontrollen + Gegenprobe eine Gruppe + Quadertextur (Treffer + Nullkontrolle) → ✓ · First z 12,19
  (Wahrheit 12,2, Bootstrap-Std 0,007 m), F1 0,631->0,682; Wange F1 0,664->0,786; Wangen-Dicke y-Lage nur +-0,25 m (Blick nur von vorn).
- 08.12. · Rang nach Zahl stuetzender Fotos → ✗ schraege Nachbar-Hypothesen gewannen · Lehre: Widerspruch der sehenden Fotos gehoert in den Rang.
- 08.12. · Oberflaechenproben je Dreieck gedeckelt → ✗ Wandpunkte galten als Luft · Lehre: Dreiecke vor dem Beproben auf die Kiste zuschneiden.
- 08.12. · Huelle aus First + zwei Kehlen ohne Traufen → ✗ Rueckprojektion schlechter · Lehre: Kiste muss die Traufen enthalten; Tor entscheidet.
- 08.12. · Echtlauf Schwabentor ohne Textur-Gegenprobe → ✗ 394 Schein-Bruecken vor Quadern/Fahrdraht, Keil 1,8 m3 aus unverbundenen Kanten ·
  Lehre: Gegenprobe Parallele + nur verbundene Kanten + Luft nach Verfeinern. Mit GROESSERER Nebenstuetzung starb alles (0 von 25) -> kleinere Seite.
- 08.12. · Echtlauf Schwabentor final (110 Fotos frei, 3 Sehgruppen nur von unten/Strassenhoehe: az 11/+8, 129/-25, 158/-19 Grad) → ↺ · eine Bruecke
  z 14,10-14,15 von der Kegelspitze zur Wand (33 von 55 sehenden, 28 Videobilder aus 3 Videos), V3-First z 13,3 hat 0 Stuetzung mit Gegenprobe;
  Tor gebaut (F1 0,339->0,344, 95/97 Fotos besser), aber Foto 047 bestaetigt die Linie nicht sichtbar · Firsthoehe NICHT belegt, ANNAHME bleibt.

## Offen
- Fotoauftrag Treppendach: Blick Azimut ~120 Grad, Hoehenwinkel ~40 Grad (Standpunkt etwa x -7 y 35 z 27 m = Obergeschoss gegenueber), +-30 Grad.
- Nicht-konvexe Verbindungen (Kehle + Gaube) baut die Huelle falsch -> Tor verweigert; braucht Flaechenzerlegung je Kantenzyklus.
- Kurzketten-Stufe fehlt (Finder-Fleck -> verbindung_kanten -> elemente.json-Eintrag mit gestalt_quelle); vorher Fotoauftrag erledigen.
