# Anschlussdach-Endpunkte aus der Ecken-Peilung (13.12.2026, Zweig anschlussdach-ecken-1213, Plan F)

Werkzeug `tools/anschlussdach_ecken.py` (Schalter `anschlussdach_mass.py --ecken` / `ANSCHLUSSDACH_ECKEN=1`, Standard AUS), Test `tools/test_anschlussdach_ecken.py`.
Quelle der Gestalt: Fotokanten (Ecken-Peilung + Foto-Beleg). Codex-Marken nur als Tor. Kein Merge, keine Nutzerfreigabe.

## Gilt
- Endpunkte L/R aus `ecken_peilung.peilen` (Fensterregel, ZUFALL_Z_MIN); nur wenn L UND R gueltig wird gebaut (`bauteile.anschlussdach_spaet`), sonst "nicht gebaut" + Fotoauftrag.
- First B: gepeilt, wenn gueltig; sonst FALLBACK First z_B der Stufe, als `first.quelle = stufe_fallback` markiert (ANNAHME).
- Kehllinie des gebauten Dachs ist gerade (Polylinie der Stufe passt nicht zu verschobenen Ecken).
- Peilung ist VORSCHLAG (Zufallsgegenprobe schwach, AUC 0,79).

## Versucht / Befunde (Echtdaten Kurzkette kurz_20261213_003812, Hypothese echt13)
- Peilung ist NICHT stabil gegen die Fotozahl (`max_fotos`): 16 / 24 / 32 -> L z 12,05 / 12,05 / 11,85, R x 3,23 / 3,11 / 3,10, First "gueltig" bei z 13,41 (7 Fotos, Codex-Marke 14,15!);
  40 -> L ungueltig (z 4,5 < 5,03); 60 -> L (-0,12/21,42/11,84), R (3,37/21,50/11,85) wie dokumentiert, First mehrdeutig. Standard 60 gewaehlt NACH dieser Tabelle (kein unabhaengiger Beleg).
  Ein "gueltiger" First bei 16-32 Fotos liegt 0,74 m neben der Marke: Gueltigkeit der Peilung beweist die Lage nicht.
- Auf die Wandebene projiziert verschiebt sich R um ~0,1 m in der Tiefe: Codex-Tor an den GEBAUTEN Punkten L 13,1 (<= 22,3), R 26,1 (> 18,6 ROT), First 4,3 (Fallback);
  an den rohen Peilungspunkten L 7,3 / R 7,0 (beide gruen). Wandebene der Kette ~0,1 m neben der Traufecke.
- Foto-Beleg (60 Peilungsfotos, Canny + Orientierung, ohne Verdeckungspruefung): Traufe L Median 4,8 px (Anteil <= 6 px 0,53; Versatz-Nulllinie 9,2 px), Traufe R 5,9 (0,49; 7,9);
  Kehle L-B 9,1 px (0,32; Nulllinie 9,8), Kehle B-R 9,2 (0,33; 9,8). Fotos mit Median <= 6 px: 13/11 (Traufen), 7/6 (Kehlen). Dieselbe Metrik gibt fuer die Codex-Marken
  Kehle 10,5/8,6 und Traufe 6,5/10,2 px: der Kehllinien-Beleg trennt kaum von Versatz (Steinfugen), ist kein Beweis.
- Nullkontrolle: 6 glatte Wandstellen (null_wand00-05) -> nichts gebaut (mehrdeutig / Zufallsecke); synthetisch Test N1.

## Offen
- Nutzerfreigabe im Bild `foto_overlay.jpg`; Verdeckungspruefung im Beleg; Stabilitaet der Peilung (Fotozahl); Kehllinie als Polylinie; T5 gepaarte Kurzkette nicht gelaufen.
