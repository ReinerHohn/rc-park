# Tore Lesbarkeit der Klickseite (festgelegt 14.12.2026, Plan G1)
Verwandt: tools/ecken_klickseite.py, tools/ecken_beschreibung.json, tools/ecken_wahl_lesen.py, tools/test_ecken_lesbar.py, README.md, regel_klick.md.

Befund (maschinell, Seiten L/B/R2 vom 14.12.): Seitentext nennt die gesuchte Ecke nicht, kein Uebersichtsbild, Ausschnitte ohne Umgebung; Fotowahl ohne STL
prueft weder Vegetation noch Struktur (Klasse "Kamerawahl ohne Sicht").

- T1 Test tools/test_ecken_lesbar.py (synthetisch, erst rot, dann gruen): Beschreibung steht im HTML; Uebersichtsbild vorhanden (< 900 px, Kreis auf der Projektion);
  Ausschnittsgroesse >= 320 px (Originalpixel, am Bildrand verschoben statt beschnitten); Gruenfilter verwirft ein synthetisches Laubbild und behaelt ein Wandbild mit Kante;
  Strukturfilter verwirft glatten Putz; "Foto taugt nicht" im Export (verworfen_fotos) und beim Einlesen (ecken_wahl_lesen).
- T2 Seiten neu erzeugen fuer L, B, R (Namen L2.html, B2.html, R3.html); je gewaehltes Foto Gruenanteil + Strukturmass in Zahlen; KEIN Foto ueber der Gruenschwelle.
- T3 Selbsttest im Firefox headless (Screenshot-Beleg), Vorschau-JPG oben der Seite (Beschreibung + Uebersicht) < 500 kB.
- T4 tools/schnelltest.sh (nur wenn kein anderer Lauf), test_schwellen_beleg, test_eine_fotowahl, temp_ordner gruen.
Schwellen (Arbeitswerte, Register): GRUEN_MAX 0,05 (Laub 0,27-0,48, Wand/Putz <= 0,011 an den bekannten Problem- und 120 Vergleichsausschnitten); STRUKTUR_MIN 20 (Putz 6-15, brauchbare Ausschnitte >= 18,9 bis 1500);
HALB_MIN_PX 160 (Auftrag).
Ehrlich: Reihenfolge verletzt - der Code entstand vor diesem Tor-Commit (Schwellen wurden am Problemausschnitt gemessen); der Test wird gegen den Vorstand rot gezeigt.
