# Übergabe 11.12.2026 04:25
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild + BAUWEISE-Zahl vor Fortschrittssatz, Schätzungen = ANNAHME. Nutzer beschimpft gelegentlich (rassistische Wörter): einmal klar zurückweisen, weiterarbeiten. Nachts nicht fragen.

## Auftrag
- „Ich will Durchbruch" / möglichst schnell die Methode verbessern, aus Fotos ein druckbares Schwabentor-Modell (H0 1:87). Agentenarbeit ausdrücklich erlaubt; Gestalt NUR aus Fotokanten; Maßstab k aus JSON (keine Hartcodes); V3 = Vergleich, nicht Wahrheit; Objekt bleibt SCHWABENTOR.
- Entscheidungen ✓ 11.12.: Modell RUNDUM gut; neue Fotos vor Ort ja (Nutzer meldet sich mit „weiter" nach den Fotos); Qualität vor Sparsamkeit, bis 2 Agenten gleichzeitig.

## Erledigt und geprüft (alles in origin/main)
- Drift-Fix S01, B6 Laufzeit-Ports, B1 Ergebnis-Wiederverwendung, Süd-Torbogen spitz (Generator), S04d/S04e (Brunnen: Posen/Licht widerlegt), Fotoauftrag rundum (`Doku/projekt/kanten-messen/fotoauftrag_rundum_1211.md` + Karte, Werkzeug `tools/foto_auftrag_ziele.py`; Pflicht nur Brunnen Süd + Nordost-Fuß, 7 Standpunkte ~10 min, an Nutzer geschickt).
- Kurzkette kurz_20261211_022704 (50,9 min): „neu schlechter 0", 10 Regionen UNVERGLEICHBAR (Messgerät-Wechsel), ROT nur „Erfindung ohne Fotobeleg Tordurchfahrt f00"; STL-sha 9271c6e9ebfa (≠ 7a6b9e793c1a). Ansichten + 4 Rückschrittstellen selbst angesehen: nur der Süd-Bogen weicht ab, kein Qualitätssprung.
- 3D-HTML aktualisiert (Artifact X1aPyZYN71M9qrPjYZkejf, Version 1796955747-626c): Start main1206d, dazu kurz_022704 (ROT-markiert) und kurz_011933.
- Finder-Agent: Ziel verfehlt (Bogen kommt nicht in Top 20); Zweig `worktree-agent-a7a56399ffec3c505` (cf3a0abfe) BEWUSST nicht gemergt (Lineal-Wechsel Kantenfläche = Länge × TOL_M, S-Summe 54,46→59,54, braucht Neu-Einfrieren finder_bezug.json + Rauschband, 3 Tests nur mit altem Lineal); einpflegen nur mit Nullpaar in eigener Kurzkette.

## Läuft gerade
- Agent a7fa3c5734bd96eb0 (opus): Tiefenprobe als Finder-Nachprobe + Rauschband (MM79, Lineal unverändert, nur additive Spalte).
- Agent a46df0ffd8eeb9173 (opus): Galerie-Konsolen Rang 4 aus Fotokanten. Keine Kette läuft. Berichte per Benachrichtigung.

## Nächste Schritte
1. Berichte per 3d-agent-abnahme prüfen (Merge-Probe/Tests in `/media/oem/rcdaten/rc-park_wt/merge-1210o`, `git push origin HEAD:main`, Zweig in `.claude/zweige_entschieden.json`, Haupt-Checkout `git checkout origin/main -- .claude/zweige_entschieden.json`).
2. Nutzer bringt Fotos (nach „weiter"): Skill 3d-foto-eingang. Aufträge: `fotoauftrag_rundum_1211.md` (Brunnen Süd + NO-Fuß) und `fotoauftrag_vorbau_unten_1211` (Nord-Vorbau von unten, nur bedeckt) — Brunnen: Abgleich-Hebel ALLE erschöpft (S04b–f), nur neue Fotos helfen.
3. Finder-Lineal-Zweig (a7a56399…) nur mit Nullpaar-Kurzkette; Nord-Vorbau-Rähm-Zweig (ac9ffd5a…) erst nach neuen Fotos (Kante z 15,95 = vermutlich Schatten).
4. Kurzkette auf aktuellem main erst, wenn ein Zweig das Modell ändert (sonst STL gleich, Rechenzeit 51 min).

## Fehler und Lehren
- Kette nur mit absolutem Pfad aus sauberem Worktree starten; nie `pkill -f`; Hooks lesen den Haupt-Checkout (Zweigentscheidungen dorthin nachziehen); Warter-Wächter blockt Befehle mit dem Text des Wartescripts.
- Fotoauftrag-Bericht: kaum echte Fotolücken, Lücken liegen am Abgleich (Textursättigung); Nutzen neuer Fotos unbelegt (Erfolgskriterium vorab festgelegt). Offener Werkzeugfehler: `erfindung_tor.kameras_fuer_raum` bei 0 Treffern.

## Wichtige Pfade
- Ketten: `/media/oem/rcdaten/rc-park_wt/eck-1210`, Merges `/media/oem/rcdaten/rc-park_wt/merge-1210o`; Ergebnisse `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/`; Viewer `/media/oem/rcdaten/tmp/viewer_1211`; Platz Root 4,7 GB frei (fallend, GPU-Platztor 3 GB beobachten).

## Vorsicht
- Haupt-Checkout weit hinter origin/main und schmutzig: dort nicht mergen. Viele schmutzige Agenten-Worktrees bleiben (nicht löschen ohne Prüfung).
