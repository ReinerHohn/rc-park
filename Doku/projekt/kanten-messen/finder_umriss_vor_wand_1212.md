# Finder-Luecke "Umriss vor Wand" + Drehkoerper an der Wand (KET184, 12.12.2026)  ← [kanten-messen](../kanten-messen.md)

Auftrag `.claude/auftraege/FLECK_ZU_GESTALT_1212.md` Punkte 6 und 7. Zweig `finder-umriss-wand-1212`. Daten/Logs: `/media/oem/rcdaten/tmp/finder_umriss_wand_1212/`
(beweis.sh, beweis.log, alt/, neu/).

## Ursache (MM83 `streifender_umriss_kein_sprung`)
- `tools/abweichungsfinder.py` `modellkanten()` (Zweig mit `punkte`): Tiefensprung = Abstand des HINTEREN Punkts von der Tangentialebene des VORDEREN > TOL_M.
  Am Umriss eines krummen Koerpers (Kegelhaube, Rundturm) ist die Normale streifend, der Sehstrahl liegt fast in der Ebene -> der Wandpunkt dahinter hat
  Abstand ~0 -> kein `mu` (Verdeckungsumriss) und kein Sprung-`mi`. `umriss_innen` sah den Umriss eines krummen Koerpers vor einer Modellwand nie.
  Gegen Himmel (zuviel_umriss/fehlt_umriss) war es nie blind; die Haube vor der Turmwand liegt im Foto aber vor Wand.
- Beleg echt: Foto commons_orig2__054 (Lauf 173145): alter Code ohne `mu` an Haubenflanke und Rundturmkante vor der Turmwand, neuer Code mit.
- Fix: Sprung = max(hinterer Punkt hinter vorderer Ebene, vorderer Punkt vor hinterer Ebene) > TOL_M. Symmetrisch, keine neue Schwelle; auf einer
  zusammenhaengenden Flaeche/Kante liegen beide Punkte nahe beiden Ebenen.

## Test `tools/test_abweichung_umriss_vor_wand.py` (Schnelltest)
- Attrappe: Turm 8 x 8 x 24 m, Rundturm + Glockenhaube vor der Wand, Bruchstein, Haube gleich hell wie die Wand, 18 synthetische Kameras ohne Himmel hinter der Haube.
- Alter Code: E (mu am Zylinderumriss) 0 %, K (Kegel statt Glocke) und F1 (zu spitz) ohne Befund. Neu: E 95 %, K umriss_innen S 0,52, F1 umriss_innen S 0,58;
  G (Modell = Wahrheit) und N (Kamerarauschen 0,1 m/0,1 Grad) ohne Befund.
- Grenze gemessen: zu FLACHE Glocke ohne Farbkante findet keiner der beiden (Fotoumriss auf der Modellwand); mit Farbkante beide (fehlt_kante).

## Beweis Lauf 173145 (gleiches STL, gleicher Fotosatz, gleiche Argumente wie die Kurzkette)
- Alter Code reproduziert den Lauf exakt (130 Befunde, gleiche Zaehlung) = Nullkontrolle des Aufbaus.
- Neu 124 Befunde, Summe 54,31 -> 57,25 (Messgeraet-Wechsel: Bezug/Rauschband neu setzen, nie als "Modell schlechter" lesen).
- Haube: #8 fehlt_kante Innen z 13,0 S 1,297 (9 Fotos) -> 1,583 (11 Fotos); umriss_innen Eckquader/Rundturm z 14,2 -> 13,2 S 0,198 -> 0,356.
  KEIN neuer Befund an der oberen Haube: im Foto 054 liegt die Modellflanke auf der Fotoflanke (Modell dort innerhalb der Toleranz).
- Neu (1 m, gleiche Art): 4 (S 1,25), weg 11 (S 1,56), groesste gepaarte Aenderung fehlt_kante Nord z 9,8 Galerie 0,578 -> 2,196 (umgebuendelt, 32 -> 19 Fotos,
  Ursache nicht geklaert).

## Punkt 7: Drehkoerper an der Wand (`tools/drehprofil_punkte.py` `seiten_abdeckung`)
- `punkte_haube` misst nur Silhouetten gegen Himmel; die Wandseite hatte nie eine Messung und wurde stumm rund gebaut. Jetzt Block `seiten`
  (gemessen/ungemessen je 45-Grad-Sektor, Seite az -+ 90 Grad je messbarer Silhouettenkante) und laute Zeile `DREHKOERPER SEITE UNGEMESSEN`;
  `rund_aus_huelle.dach_block_punkte` reicht `seiten` in den Dach-Block durch.
- Test `tools/test_haube_punkte.py` 4./5.: Halbkegel an der Wand -> Wandseite (135-225 Grad) ungemessen; frei stehende Haube -> "rund gemessen". Alter Code rot.
- Nicht gebaut: Abschneiden an der Wandebene (die Wandebene ist in `punkte_haube` nicht bekannt) - offen fuer den Bau-Schritt.
