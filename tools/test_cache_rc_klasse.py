#!/usr/bin/env python3
"""test_cache_rc_klasse.py - Stufen-Cache und rc-Klasse (18.12.2026, Zweig cache-rc0-1218).
Anlass: Skeptiker meldete 'Cache-Treffer mit rc 3 fuer bauplan_vorbau_fototor' (kurz_20261218_171934). Beleg: rc 3 ist dort REGULAER
(gesamtkette lauf(..., ok=(0,2,3,4)); vorbau_fototor.py: rc 3 = 'keine Vorbauten - nichts zu pruefen'). Eintrag 20261218_170232_4a6122 wurde nur geschrieben,
weil rc in ok. Prueft (Quelltext, < 1 s): A bauplan_vorbau_fototor hat ok mit 3 und vorbau_fototor.py liefert rc 3 fuer 'nichts zu pruefen';
B beide Schreibpfade (gesamtkette linear, vorziehen Fliessband) speichern nur bei rc in ok (Fehler-rc wie 1/5/124 nie); C vorziehen: auch rc 124 nie.
rc 0 = gruen."""
import os, re, sys
T = os.path.dirname(os.path.abspath(__file__)); fehler = []
def ok(c, m): print(("ok   " if c else "FEHLER ") + m); (None if c else fehler.append(m))
lesen = lambda n: open(os.path.join(T, n), encoding="utf-8").read()
gk, vz, vf = lesen("gesamtkette.py"), lesen("vorziehen.py"), lesen("vorbau_fototor.py")
m = re.search(r'lauf\(B, "bauplan_vorbau_fototor",.*?ok=\(([\d, ]+)\)', gk)
okl = [int(x) for x in m.group(1).split(",")] if m else []
ok(3 in okl and 1 not in okl, f"A bauplan_vorbau_fototor ok-Liste {okl} enthaelt 3 (regulaer), nicht 1")
ok(re.search(r"nichts zu pruefen.*?return 3", vf), "A vorbau_fototor.py: 'nichts zu pruefen' -> return 3")
ok(re.search(r'if e\.get\("ok"\) and e\.get\("rc"\) != 124:\s*\n\s*try:\s*\n\s*t_c = time\.time\(\); i_, g_ = __import__\("stufen_spur_cache"\)\.speichern', gk),
   "B gesamtkette: speichern nur bei e['ok'] und rc != 124")
ok("if rc in ok and rc != 124:" in vz and vz.index("if rc in ok and rc != 124:") < vz.index("cache_speichern(P, cmd, rc, out, env)", vz.index("if rc in ok and rc != 124:")),
   "C vorziehen: cache_speichern nur bei rc in ok und rc != 124")
sys.exit(1 if fehler else 0)
