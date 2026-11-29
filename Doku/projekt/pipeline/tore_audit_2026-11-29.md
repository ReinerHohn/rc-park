# Tore-Audit 29.11.2026 (Skill tore-pruefen, Stand main 832850ea7, Belege Lauf 1129c)

Kernbefund: Die eine Foto-Rueckprojektion existiert 5-6x unter anderen Namen (endmodell_tor, bestand_tor-F1, konvergenz, foto_tor_bezug, vorbau_fototor, bauteil_korrektur) - keine streng, keine mit Richtung (fehlt/erfunden), Merge-Sperre liest nur bestand_tor. Wolke/Laser formen oder waehlen an 6 Stellen die Gestalt, teils per Test festgeschrieben.

## Formverstoesse (OBERSTE REGEL), Schaden zuerst
1. tools/dach_profil_wolke.py:87 + bauteile.py:948-994 - Dach-Schichtprofil aus dichter Wolke gebaut; dom1_veto 32 Eingriffe bis 2,13 m; quellen_waechter ROT aber Modus melden.
2. tools/dach_aus_fotos.py (Stufe dachfoto) - Sichthuelle gebaut trotz WIDERSPRUCH +1,85 m; hoehe_gegen_dom1 +1,11 m rot; Rueckfall "DOM1-Dach bleibt".
3. tools/dach_vermessen.py - Dachfamilie per BIC aus DOM1 (Laser waehlt Form).
4. tools/bauteile.py:1095-1110 Knoten-/Ringveto - Mehrheit Laser+Wolke ueberstimmt Fotozug; schnelltest.sh 546/549/553/564.
5. tools/hoehen_angleich.py:362/388 - Wolke zuerst; "VERWORFEN: Faltung" (Schwelle 0,3) laesst Traufe ~0,7 m zu hoch; schnelltest.sh:645.
6. tools/koerper_schleife.py:100, wolkenrest_fotobeleg.py:67 - Rundkoerper per Wolkenpunkt-Gewinn angenommen.
7. tools/rund_aus_umriss.py:1228/1083 - ungueltiger Umriss -> Wolkenkreis bleibt; achse_tor nur Warnung.
8. tools/traufe_aus_fotos.py:342 - ungesehene Seite -> Wolke/DOM1 (latent).
9. tools/ebenen_stapel.py WOLKE_* - Wolke waehlt Ebene (schnelltest.sh:654, 462, 442).

## Rot durchgewunken (C)
- Modus "melden": quellen_waechter (9 rot), endmodell_tor (3 rot), abdeckung_bauteile.
- merge_sperre.sh:16-41 liest Foto-Tor/hoehe_gegen_dom1 nicht; verlauf_bauteile.jsonl 11/17 rc 6, keiner gruen -> Sperre unterscheidet nichts.
- bestand_tor: tuer_f04 in 10/12 Laeufen RUECKSCHRITT; Zonenliste seit 24.11. fest (kein Dach/Traufe/Galerie/Turm).
- bauteil_bestand_waechter erzwingt Altform; bestand_diff dauerrot (EINGANG f00_vb0 nicht gemessen).
- 21 Klasse-C-Schwellen ohne Herleitung + 839 Altbestand-Konstanten ohne Beleg.

## Misst Falsches / tot
- quellen_waechter: Regex auf Text statt Messung. endmodell_tor: Median-Praezision ohne Recall. hand_vergleich: PASST mit leerem masse {}.
- fototor laeuft vor dem Bauplan; vorbau_fototor nur Praezision; umriss_tor ein Foto, nie rot; freiraum_tor kippt mit eigener Marge.
- dach_punkte-Wahl, uhr_variante (variante None), bauteil_korrektur (aus) liefen nicht.

## Vorschlag: 4 Pruefungen
1. EINE Rueckprojektion je Bauteil am Endmodell (Zonen aus Geometrie), Richtung fehlt/erfunden, nur gute Fotos, gepaart auf gleichem Fotosatz fuer Variantenwahl und Bestand, Toleranz aus Fotostreuung, streng = einzige Quelle fuer Wahl + Merge-Sperre.
2. Quelle als Feld: ohne Foto-Messungs-ID nicht bauen; Wolke/LoD2/DOM1/Laser nur Veto (Lage, Hoehe, Freiraum), Veto formt nie um.
3. Lage/SfM-Tore wie bisher.
4. Druckbar (schweben, Stege, Inseln) + Schwellen-Tor Klasse C ohne Herleitung = rot.
Status: Nutzerentscheidung offen (29.11. 20:25).
Umsetzung Punkt 1 (29.11. 22:30, Nutzer 21:45 "Methode verbessern"): `tools/rueckprojektion.py` = Urteilslogik (gute Fotos + 3 Richtungen, fehlt/erfunden, Toleranz aus Fotostreuung, gepaart mit Nullkontrolle, `wahl()`, `naechste_runde()`); bestand_tor.urteil, endmodell_tor, vorbau_fototor, dreiervergleich rechnen damit; merge_sperre sperrt streng auf endmodell_tor 'verschlechtert'; abdeckung_bauteile schreibt audit/naechste_runde.json, `bauteil_schleife.py naechste` liest sie; Test tools/test_rueckprojektion.py. Offen: konvergenz, foto_tor_bezug, fenster_form_tor, umriss_tor, ebenen_abweichung noch eigene Rechnung; uhr_variante/dach_punkte noch nicht auf `wahl()` (Dateien anderer Agenten).
