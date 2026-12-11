# Auftrag Codex 11.12.2026: generelle V3-Methode - Fotomass-Liste + ein Tor (kein Einzelfix)

## Warum (Nutzer 11.12., wörtlich sinngemäß: "hör auf, Speziallösungen; was ist mit der generellen V3-Methode")
55 von 66 Bauteilen sind `vektor_fotomass` (V3-Rezept), aber nichts erzwingt je Maß: gemessen aus ALLEN guten Fotos, Modell passt dazu.
Beispiel (nur Beleg, NICHT dein Auftrag): Uhr-Minutenzeiger kam aus gekappter Mehrheit/Gestaltfoto = 1,56 m, ein Foto zeigte 2,04 m; Zone steht als
"ZEITVERAENDERLICH nicht gemessen", kein Tor sah es. Fix liegt in Zweig `fix-uhr-zeiger-1211` (Commit c420a22ed, `tools/uhren_wandbild.py` Block "minute_r").

## Ziel
EIN generisches Tor `tools/massliste_tor.py` (+ Test `tools/test_massliste_tor.py`), das für JEDES Bauteil mit Punkt-Maßen prüft:
1. Maß-Quelle: je Maß die Werte je gutem Foto (wie `uhren_wandbild.punkte_mass` -> `werte[name].je_foto`; ähnlich `drehprofil_punkte.py`,
   `dach_punkte.py`, `galerie_punkte.py`). Neue Datei `audit/massliste.json`: je Bauteil/Maß {wert_modell, n, median, max, mad, je_foto, art}.
2. `art` = `exakt` (Mehrheit zulässig) oder `untergrenze` (Länge/Höhe/Tiefe, Verdeckung kürzt nur): bei `untergrenze` darf das Modell NIE unter dem
   längsten glaubwürdigen Fotowert liegen (Glaubwürdig = <= Obergrenze des Bauteils, z. B. Ring/Hüllkasten).
3. Rot (rc 3), wenn Modell < max - 0,5*Druckmindestmass (untergrenze) bzw. |Modell - Median| > 3*1,4826*MAD (exakt); zeitveränderliche Teile NUR im Winkel
   ausgenommen, nie in der Länge.
4. Als Kettenstufe + Kurzketten-Stufe einhängen (siehe `tools/kette_stufen*` / `modelle/inhalt`, nicht raten: `python3 -I tools/wissen_suchen.py "Kettenstufe einhaengen"`).

Erster Umfang (klein halten): Uhr (Ziffern, Zeiger, Sonne, Mond) + Dach-Punkte. Nicht alle 66 Bauteile in einem Zug.

## Abnahmekriterium (Nutzer: Bild schlägt Zahl)
- Test rot->grün: mit altem `uhren_wandbild.py` (vor c420a22ed) meldet das Tor Süd-Minutenzeiger 1,56 < 2,04 ROT, mit neuem GRÜN.
  Testdaten: `tools/testdaten/uhr_kette1211_f01.npz` (nur auf dem Zweig `fix-uhr-zeiger-1211`; vorher cherry-picken).
- Zweites Beispiel ohne Uhr (Dach-Punkte) beweist: Tor ist nicht uhr-spezifisch.
- `bash tools/schnelltest.sh` = 0, `python3 tools/wissensbaum_luecken.py` = 0.

## Regeln (Hooks gelten für dich NICHT, du hältst sie von Hand)
- Lies zuerst `AGENTS.md`/`CLAUDE.md`, `modelle/PLAN_HANDMODELL_IN_KETTE.md` (Abschnitte 2, 3, 5), `modelle/WEG_HAND_ZU_KETTE.md`.
- Vor jedem Ansatz `python3 -I tools/wissen_suchen.py "<begriff>"`; "Versucht"-Zeilen lesen. Nach dem Versuch eine Zeile in `Doku/projekt/...` (Gilt/Versucht/Offen).
- Gestalt NUR aus Fotokanten/Foto-Punkten; Wolke/LoD2/DOM1 nur Veto/Gegenprobe. Kein Hardcoding (Zahlen aus Fotos -> JSON). Keine Schwellen ohne Eintrag im Schwellen-Register.
- Maßstab k nur aus JSON (`tools/entscheidungen.json`), nie Zollstock verlangen.
- Eigener Worktree + Zweig `codex-massliste-tor-1211` (NICHT `~/git/rc-park`, NICHT `/media/oem/rcdaten/rc-park_wt/sammel-1211`).
  NICHT nach `main` mergen, nur Zweig pushen. Nie `git add -A`; Dateien > 1 MB nur per LFS. Vor Commit `git diff --cached --stat`.
- Python: `tools/py <werkzeug.py>` (wählt die Umgebung). Kein nackter `python3` für trimesh/pycolmap.
- GPU/lange Jobs NUR über `tools/job_start.sh` (JOB_GPU_MB/JOB_RAM_MB), max. 1 Kette gleichzeitig; sonst keine GPU. Nie `pkill -f` mit eigenem Muster.
- Kette `kurz-sammel1211b` läuft gerade (Worktree sammel-1211): nichts dort ändern, nicht rechnen.
- Tokens sparen: Ausgaben mit cut/head kürzen, Läufe nur über `python3 -I tools/lauf_kurz.py <kurz_ordner>` lesen.

## Bericht (kurz, Pflicht)
Zweig + Commit, geänderte Dateien, Testausgabe rot->grün (je 3 Zeilen), `massliste.json`-Beispiel Uhr Süd, offene Lücken, Zeile "Skill geladen: v3-rezept (gelesen)".
