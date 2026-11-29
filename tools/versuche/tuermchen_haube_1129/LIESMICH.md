# Tuermchenhaube (Treppentuermchen West, schwabentor-1122) + Abdeckungs-Tor - 29.11.2026

Anlass: Nutzer 18:27 "glatter Kegel mit kleiner Spitze", "Ich will es nicht ins Handeditieren uebergehen" (masstabelle.json beobachtungen_offen, merkmal haube_form).
Quelle der Gestalt: einseitige Silhouetten gegen Himmel in kalibrierten Fotos (rund_aus_huelle Rohsilhouetten), Profilpunkte je Foto (drehprofil_punkte.punkte_haube).

## Ursache (Klasse)
1. Gebaut, aber nie gemessen ("stilles Gruen"): die Haube hatte keine Messzone (endmodell_tor: Koerperzone = Wolkenkasten z bis 10,94; dreiervergleich nur Saat-/Bestandszonen).
   -> `tools/abdeckung_bauteile.py` (ABDECKUNGS-TOR, Kettenstufe nach dem Bau): jedes Bauteil aus elemente.json + koerper_auto (Schaft, Dach/Haube) braucht eine deckende
   Zone (Hoehe >= 50 %, Volumenanteil >= 20 %) mit >= 3 gewerteten Fotos, sonst ROT "nicht gemessen"; Zonen-F1 < Median - 2 x 1,48 MAD = GELB (naechste Teilbau-Runde).
   Zonen kommen aus der GEBAUTEN Geometrie (endmodell_tor.zonen_ableiten -> abdeckung_bauteile.koerper_teile), dreiervergleich `--zonen_modell`.
   Am Stand 032940: Tuermchen-Kegeldach ROT (Zone ohne Fotos), dazu 5 Elemente mit nur 2 Fotos / ohne Zone.
2. Haube aus der Sehstrahl-Huelle: glatter Kegel, Aufsatz nie gebaut. -> Profilpunkte je Foto (Oberkante nur, wenn darueber Himmel an der Achse folgt; Hals = erste
   Zeile <= HAUBE_HALS_R; Kugel = abgesetzter Koerper darueber, oben wieder Himmel), Synthese Fuss/Hals/Schweifung je Foto, Mehrheit/MAD je Hoehe.

## Ergebnis (Teilbau p2 auf dem Pod, Code = Stand de136bb24 + Haubendateien; Messung dreiervergleich, gleicher Fotosatz, Fotokanten fest aus k1128i)
- Haube: geschweift, Traufe z 11,9 r 1,93 (4 Fotos), Hals z 14,0, Stange 14,0..15,25 (r = Druckmass, ANNAHME), Kugel z 15,25 r 0,16 (4 Fotos); Querschnitt rund (12-Eck per t-Test nicht belegt, t -1,23).
- Foto-F1 Zone rund_rund0_dach (z 11,7..15,8, 58 gewertete Fotos): neu 0,781, alt 0,776, V3 0,752 (+0,004, SE 0,004 = knapp).
- Schweben-Tor: gleiche 2 Teile wie der Stand (nicht am Tuermchen). Druck: Stange 1,0 mm, Kugel 3,7 mm, Traufbrett 0,8 mm bei H0.
- Abdeckungs-Tor: Stand 032940 Haube ROT (Zone ohne Fotos), p2 mit Messung GRUEN (58 Fotos).
- Bilder (rcdaten, nicht im Repo): /media/oem/rcdaten/tmp/agent_tth_1129/vergleich_foto_v3_alt_neu.jpg, profil_haube.png.

## Sackgassen
- Oberkante = oberste Koerperzeile: lief in Hauptturm/Hintergrund (Oberkante 19,3 m aus 10 Fotos, MAD 0) -> nur "frei vor Himmel" zaehlt (4-5 Fotos bleiben).
- Hoehenversatz je Foto aus der Traufe: perspektivisch verfaelscht -> nur aus der Oberkante.
- Mehrheit je Parameter mischte Formen -> Mehrheit je Hoehe ueber die Synthese-Kurven.
- Stange r = Druckmindestmass/2 (Kreis 0,0038 m2) fiel durchs Schweben-Tor (Quadrat dmin^2 = 0,0048 m2) -> r = 1,1 dmin/sqrt(pi).
- Zonenname aus gerundeter Lage (Achse 1,48 -> 1,52 = 'x1' -> 'x2'): Messung fand Zone nicht -> Name aus Koerper-Id, dreiervergleich vereinigt Rundzonen nach Achsabstand.
- Pod: Volume-Quota voll (fremde Daten) -> Messausgabe auf /root.

## Dateien
fit_roh.py (Nachrechnung aus Rohsilhouetten ohne Fotos), profilplot.py (r(z) STL-Schnitte + Profilpunkte), vergleich_bild.py (Foto | V3 | alt | neu),
dach_032940.json / dach_neu.json (Dachbloecke fuer test_tuermchen_haube), haube_punkte_p1.json, mess_haube.json + ergebnis.txt (Foto-F1, Pod).
