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
- Agent ae29595d06a8f04c3 (opus, Worktree): Nahkamera-Tiefenprobe Süd-Torbogen (P-J). Bericht kommt per Benachrichtigung. Keine Kette läuft.

## Nächste Schritte
1. Bericht des Agenten per Skill 3d-agent-abnahme prüfen (Tests/Merge in `/media/oem/rcdaten/rc-park_wt/merge-1210o`, `git push origin HEAD:main`, Zweig in `.claude/zweige_entschieden.json`, im Haupt-Checkout `git checkout origin/main -- .claude/zweige_entschieden.json`).
2. Zweiten Agenten (max 2): Hebel Gradienten-Richtung für Brunnen (Trennschärfe Ort 8 0,30–0,43 < 0,5) oder Rang 3/4 (Nord-Vorbau Oberteil, Galerie-Konsolen); Auftrag mit Zeilen „Quelle: maschinell …", „Planschritt: P-J", Skill-Name.
3. Wenn Nutzer Fotos bringt: Skill 3d-foto-eingang, dann Brunnen-Messung (Erfolg ≥ 0,5 Trennschärfe im S04c-Weg; Abbruch bei ≤ 0,43).
4. Finder-Lineal-Zweig mit Nullpaar-Kurzkette einpflegen (siehe oben).

## Fehler und Lehren
- Kette nur mit absolutem Pfad aus sauberem Worktree starten; nie `pkill -f`; Hooks lesen den Haupt-Checkout (Zweigentscheidungen dorthin nachziehen); Warter-Wächter blockt Befehle mit dem Text des Wartescripts.
- Fotoauftrag-Bericht: kaum echte Fotolücken, Lücken liegen am Abgleich (Textursättigung); Nutzen neuer Fotos unbelegt (Erfolgskriterium vorab festgelegt). Offener Werkzeugfehler: `erfindung_tor.kameras_fuer_raum` bei 0 Treffern.

## Wichtige Pfade
- Ketten: `/media/oem/rcdaten/rc-park_wt/eck-1210`, Merges `/media/oem/rcdaten/rc-park_wt/merge-1210o`; Ergebnisse `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/`; Viewer `/media/oem/rcdaten/tmp/viewer_1211`; Platz Root 6,8 GB frei.

## Vorsicht
- Haupt-Checkout weit hinter origin/main und schmutzig: dort nicht mergen. Viele schmutzige Agenten-Worktrees bleiben (nicht löschen ohne Prüfung).
