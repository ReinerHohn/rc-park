#!/usr/bin/env python3
"""test_stufen_cache.py - Stufe ueberspringen nur bei gleichen Eingaben + Code-Stand (tools/stufen_cache.py; Kette: draehte, Schalter RCPARK_DRAEHTE_CACHE).
Synthetisch (kleines Python-Werkzeug als Stufe, zaehlt seine Laeufe), CPU, < 5 s:
  1 erster Lauf rechnet + legt ab; zweiter Lauf: TREFFER, Werkzeug NICHT gestartet, Ausgaben bitgleich (sha1), neue mtime
  2 Gegenproben (muss neu rechnen): Eingabe-Inhalt geaendert; Code des Werkzeugs geaendert (Lehre 22.11.); anderes argv; Ausgabe-Liste anders
  3 .npz mit gleichem Inhalt, anderem Zip-Zeitstempel -> TREFFER; .npz mit anderem Inhalt -> neu
  4 rc != 0 -> kein Eintrag; Ausgabe fehlt -> kein Eintrag; ohne --code -> rc 2, Werkzeug nicht gestartet
  5 hoechstens MAX_EINTRAEGE je Stufe
  6 Quelltext: gesamtkette ruft draehte nur mit Schalter RCPARK_DRAEHTE_CACHE ueber stufen_cache und nennt wolke_draehte.py als Code
Aufruf: python3 -I tools/test_stufen_cache.py
"""
import os, sys, io, re, json, time, shutil, hashlib, zipfile, tempfile, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import stufen_cache as SC
from pfade import temp_ordner
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def sha(p): return hashlib.sha1(open(p, "rb").read()).hexdigest()


WZ = '''import sys, os
a = sys.argv[1:]; ein, aus, zaehl = a[0], a[1], a[2]
open(zaehl, "a").write("x")
if os.environ.get("WZ_RC"): sys.exit(int(os.environ["WZ_RC"]))
if os.environ.get("WZ_OHNE"): sys.exit(0)
open(aus, "wb").write(open(ein, "rb").read()[::-1] + b"#v1")
open(aus + ".json", "w").write("{}")
'''


def npz(p, inhalt, datum):
    with zipfile.ZipFile(p, "w") as z: z.writestr(zipfile.ZipInfo("P.npy", date_time=datum), inhalt)


def main():
    d = temp_ordner("test_stufen_cache_"); env = dict(os.environ, RCPARK_STUFEN_CACHE_DIR=os.path.join(d, "ablage"))
    wz = os.path.join(d, "wz.py"); open(wz, "w").write(WZ); ein = os.path.join(d, "wolke.npy"); open(ein, "wb").write(b"PUNKTE" * 1000)
    aus = os.path.join(d, "anz", "wolke.npy"); os.makedirs(os.path.dirname(aus)); z = os.path.join(d, "zaehl")
    n = lambda: len(open(z).read()) if os.path.exists(z) else 0
    cmd = [sys.executable, "-I", wz, ein, aus, z]; A = [aus, aus + ".json"]
    def L(c=None, e=None, code=None, a=None, ev=None):
        o = io.StringIO()
        with contextlib.redirect_stdout(o): rc = SC.lauf("draehte_test", c or cmd, e or [ein], [wz] if code is None else code, a or A, env=ev or env)
        return rc, o.getvalue()
    try:
        rc, o = L(); s1 = sha(aus)
        pruef(rc == 0 and n() == 1 and "Eintrag" in o, "1a erster Lauf rechnet und legt ab")
        time.sleep(0.02); m0 = os.path.getmtime(aus); rc, o = L()
        pruef(rc == 0 and n() == 1 and "TREFFER" in o, "1b zweiter Lauf: TREFFER, Werkzeug nicht gestartet")
        pruef(sha(aus) == s1 and os.path.getmtime(aus) > m0, "1c Ausgabe bitgleich (sha1), neue mtime")
        open(ein, "ab").write(b"!"); rc, o = L(); pruef(n() == 2 and "neu rechnen" in o, "2a Eingabe-Inhalt geaendert -> neu")
        open(wz, "a").write("# geaendert\n"); rc, o = L(); pruef(n() == 3, "2b Code des Werkzeugs geaendert -> neu (Code-Stand im Schluessel)")
        rc, o = L(c=cmd + ["--x"]); pruef(n() == 4, "2c anderes argv -> neu")
        rc, o = L(a=[aus]); pruef(n() == 5, "2d andere Ausgabeliste -> neu")
        si = os.path.join(d, "sicht.npz"); npz(si, b"SICHT1", (2026, 11, 28, 1, 2, 3)); rc, o = L(e=[ein, si]); k0 = n()
        npz(si, b"SICHT1", (2026, 11, 29, 5, 6, 7)); rc, o = L(e=[ein, si])
        pruef(n() == k0 and "TREFFER" in o, "3a .npz gleicher Inhalt, anderer Zip-Zeitstempel -> TREFFER")
        npz(si, b"SICHT2", (2026, 11, 29, 5, 6, 7)); rc, o = L(e=[ein, si]); pruef(n() == k0 + 1, "3b .npz anderer Inhalt -> neu")
        os.remove(aus); n1 = len(os.listdir(os.path.join(d, "ablage", "draehte_test")))
        rc, o = L(c=cmd + ["--rc"], ev=dict(env, WZ_RC="3")); pruef(rc == 3 and "kein Eintrag" in o, "4a rc 3 -> kein Eintrag, rc weitergereicht")
        rc, o = L(c=cmd + ["--ohne"], ev=dict(env, WZ_OHNE="1")); pruef(rc == 0 and "KEIN Eintrag" in o and "fehlt" in o, "4b Ausgabe fehlt -> kein Eintrag")
        k1 = n(); rc, o = L(code=[]); pruef(rc == 2 and n() == k1, "4c ohne --code -> rc 2, Werkzeug nicht gestartet")
        pruef(len([e for e in os.listdir(os.path.join(d, "ablage", "draehte_test")) if not e.endswith(".tmp")]) <= SC.MAX_EINTRAEGE, f"5 hoechstens {SC.MAX_EINTRAEGE} Eintraege je Stufe")
        q = open(os.path.join(HIER, "gesamtkette.py")).read(); i = q.index('lauf(B, "draehte", c_dr'); blk = q[i - 1500:i]
        pruef('RCPARK_DRAEHTE_CACHE") == "1"' in blk and 'stufen_cache").befehl("draehte_"' in blk and '["wolke_draehte.py"]' in blk, "6 gesamtkette: draehte nur mit Schalter ueber stufen_cache, Code wolke_draehte.py")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"{F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
