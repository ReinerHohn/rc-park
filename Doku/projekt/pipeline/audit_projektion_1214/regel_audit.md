# Vorab gesetzte Tore (14.12.2026, VOR dem Auswerten committet)
Audit: Klasse "Messung wird auf Modell projiziert/gerastet/geklemmt" (Planschritt G1, BAUWEISE vorher 69/72).
- T1 Vollstaendigkeit: Suchmuster + Zahl durchsuchter Dateien genannt. Stichprobe: 5 zufaellige Stufen-Dateien OHNE Treffer von Hand gegenlesen; Anzahl uebersehener Treffer melden.
- T2 Reproduzierbar: `tools/versuche/audit_projektion_1214/suche.py` gibt dieselbe Trefferliste (Hash gleich bei zweitem Lauf).
- T3 Positivkontrolle: tools/anschlussdach_ecken.py Z.71-104 (pt(t,z)/np.dot mit Wandnormale) wird gefunden. Negativkontrolle: eine bekannte reine Renderstelle wird als harmlos eingestuft.
Grenzen: nur lesen/zaehlen/nachrechnen; keine neuen Messlaeufe; Klassenvermutung ist ANNAHME.
