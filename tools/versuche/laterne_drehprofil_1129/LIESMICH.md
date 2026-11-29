# Laterne als Drehprofil aus Fotopunkten (29.11.2026)
Werkzeug: `tools/drehprofil_punkte.py` (Block `profil_punkte` in laterne_aus_fotos, Baustein `bauteile.laterne_aus_block`).
Teilbau laterne auf Stand 032940 (Pod), Foto-F1 dreiervergleich Zonen laterne/spitze, 27 Fotos, Fotokanten fest aus k1128i (`ergebnis.txt`):
neu (Haube 8-Eck per t-Test) 0,762 / rund erzwungen (DREHPROFIL_NUR_RUND=1) 0,743 / V3 0,738 / alt 0,668.
Bilder: `vergleich_v3_alt_neu.jpg` (je Foto V3 | alt | neu, blau = Modellkante, gelb = Fotokante ohne Modell), `profil_neu2.png` (r(z) aus STL-Schnitten + Profilpunkte mit Fotozahl), `neben_detail_laterne_neu.jpg`.
`profilplot.py` zeichnet r(z): `venv-seg python -I profilplot.py --achse=-2.213,15.312 --stl name=A.stl ... --punkte neu=<profil_punkte-json> --aus bild.png`.
