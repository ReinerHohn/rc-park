# Entscheidungsregel Wandebene-Ursache (14.12.2026) - VOR dem Vergleich Traufecke-Ebene festgelegt

Frage: Anschlussdach rechte Traufe roh 0,035-0,048 m (5,3-7,0 px), nach Projektion auf die Wandebene 0,147 m (26 px).
U1 = Modell-Wandebene ~0,1 m falsch; U2 = Traufecke liegt nicht auf der Wand (Dachueberstand); U3 = nicht entscheidbar.

Wandpunkte: nur scharfe, aus >= 4 Fotos mit Spreizung >= 30 Grad triangulierte Punkte (Fenster-/Sohlbank-/Steinkanten), SfM-Kameras
der Kurzkette kurz_20261213_003812, Triangulationsrestfehler in m. KEINE Traufecken, keine Wolke, keine Codex-Marken in der Ebenenanpassung.
Mindestens 6 Punkte je Seite fuer eine belastbare Ebene (T1: Streuung um die Ebene <= 0,08 m).

- U1: gefittete Ebene und Modellwand liegen um mehr als max(0,05 m, 2 x Streuung der Wandpunkte) auseinander.
- U2: Ebene = Modellwand (innerhalb dieser Grenze) UND Traufecken > 0,05 m vor der Ebene mit konstantem Vorzeichen an >= 3 Ecken.
- U3: sonst, oder weniger als 6 belastbare Wandpunkte auf der Seite der Traufecke -> "nicht entscheidbar" mit Liste fehlender Fotos/Seiten.
- T2 Nullprobe: dieselbe Anpassung mit 6 Nicht-Wandpunkten (Dachpunkte) darf nicht U2 ergeben.
