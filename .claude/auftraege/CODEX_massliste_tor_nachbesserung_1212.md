# Auftrag Codex 12.12.2026: Maßlisten-Tor nachbessern (Abnahme der Kurzkette kurz_20261212_091928)

Bezug: `.claude/auftraege/CODEX_methode_foto_massliste_tor_1211.md`, Zweig `codex-massliste-tor-1211` (Commit 20e0201a6). Regeln und Betrieb wie dort
(eigener Worktree/Zweig `codex-massliste-nachbesserung-1212`, nicht nach main mergen, Schnelltest, kurze Ausgaben, kein `git add -A`).

Kettenlauf (main + dein Zweig): neu schlechter 0, Bauweise 63/66, MASSLISTE TOR ROT 10 von 48. Ergebnis `audit/massliste.json` im Lauf
`/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261212_091928/repo/modelle/schwabentor-1122/audit/massliste.json`. Meine Einordnung je Rotmeldung:

1. **Fehlalarm Schema:** `uhr:f00:0` und `uhr:f01:0` Maße `mond.r`, `mond.abstand` -> "Modellmass fehlt". Das Modell HAT den Mond
   (`uhren_auto.json` -> f0X.uhren[0].vektor.zeiger.mond = {r, abstand, ...} verschachtelt). Das Tor liest den falschen Pfad. Beheben, Test dafür.
2. **Fehlalarm Art:** `uhr:f00:0 zeiger.gegen_r`: Modell 1,5641, Fotos max 1,565, Median 0 (in 7 von 11 Fotos ist der Gegenzeiger nicht sichtbar -> 0).
   Gegenzeiger-Länge ist wie die Spitze eine UNTERGRENZE (Verdeckung kürzt nur): Art `untergrenze`, Median über Fotos mit Wert > 0 bzw. Max. Nord wäre dann grün.
3. **Echter Befund:** `uhr:f01:0 zeiger.gegen_r`: Modell 0,0, Fotos 4 (max 1,5664, Median 1,42). Der Süd-Gegenzeiger fehlt im Modell
   (`uhren_wandbild.vektor_mass`: `gegen_r` bei 'keine_mehrheit' -> None -> 0). Ursache klären (Block mit minute_r in `uhren_wandbild.py`, gleiche Klasse
   wie der Minutenzeiger-Fix c420a22ed: Länge zeitunabhängig, Maximum/Untergrenze statt Mehrheit) und beheben, mit Test rot->grün
   (Testdaten `tools/testdaten/uhr_kette1211_f01.npz`).
4. **Zu prüfen (vermutlich echt):** `dach:traufecke:0..3 z`: Modell 37,965 / 37,908 / 37,890 / 37,948 gegen Fotomedian (leave-one-camera-out)
   38,049 / 37,824 / 37,966 / 37,865: Abweichung abwechselnd -0,084 / +0,084 / -0,076 / +0,083 m (> Druckmindestmass 0,0696 m), MAD nur 2-5 mm.
   Die Vorzeichen wechseln -> Dach nicht eben / Ecken verwechselt? ODER systematischer Fehler der LOO-Schätzung. Klären, ob das Tor oder das Modell falsch ist
   (Fotos ansehen: `modelle/schwabentor-1122/bestand/dach_punkte_schnitt_1129.png`, `tools/dach_punkte.py`), nicht die Schwelle lockern.
   Schwelle 3*MAD bei MAD < 0,5 cm ist zu eng als alleinige Regel: zusätzlich Mindestbreite max(3*1,4826*MAD, 0,5*Druckmindestmass) mit Eintrag im Schwellenregister - NUR wenn Punkt 4 als Modellfehler ausgeschlossen ist.

Abnahme: `tools/test_massliste_tor.py` 0 Fehler mit neuen Fällen 1-3; Kurzkette zeigt MASSLISTE TOR nur noch mit den echten Befunden (3, ggf. 4); `bash tools/schnelltest.sh`
darf nicht schlechter werden als 1 rot (Befund-Status, bekannt). Bericht kurz: Zweig, Commit, Testausgabe, massliste.json-Zeilen vorher/nachher.
