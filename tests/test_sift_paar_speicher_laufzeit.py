#!/usr/bin/env python3
"""Laufzeit-Probe tools/sift_paar_speicher.matchen (25.11.2026, Kette schwabentor-null-1122ze, Stufe seiten_luecken -> merkmale).
Befund: nach dem GPU-Abgleich (COLMAP fertig 13:46:23, 2,6 min fuer 32 609 Paare) hing der Prozess > 68 min mit EINEM Python-Faden bei 100 %
(top -H: Hauptfaden 99,9 %, 31 Faeden 0 %; gdb: nur _PyEval_EvalFrameDefault; db.db seit 13:46 unveraendert; GPU 0 %).
Ursache: `gerechnet = [p for p in offen if p not in set(einsetzen)]` baute die Menge der eingesetzten Paare in JEDER Iteration neu ->
O(offen x eingesetzt) = 317 898 x 283 863 Elemente. Erst seit es Speichertreffer gibt (1122ze erster Lauf mit vollem Speicher) sichtbar.
Probe ohne COLMAP/GPU: synthetische Datenbank (Schema wie COLMAP, nur benutzte Spalten), Ersatz-Rechner schreibt je fehlendem Paar eine
deterministische Zeile. Prueft (1) Inhalt mit Speicher = Inhalt ohne Speicher, abgelegt = genau die gerechneten Paare, (2) zweiter Lauf mit
~20 000 Treffern in < 3 s (alter Code: ~20 000 x set(19 900) -> deutlich laenger), (3) Hilfsfunktion linear (300 000 x 280 000 < 2 s).
Aufruf: OMP_NUM_THREADS=4 python3 -I tests/test_sift_paar_speicher_laufzeit.py"""
import os, sys, sqlite3, itertools, time, shutil, tempfile, hashlib
T = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"); sys.path.insert(0, T)
F = []
def ok(c, t):
    print(("    ok   " if c else "    FEHLER ") + t, flush=True)
    if not c: F.append(t)

W = tempfile.mkdtemp(prefix="siftpaar_lz_", dir=os.environ.get("RCPARK_TMP") if os.path.isdir(os.environ.get("RCPARK_TMP", "")) else None)
os.environ["RCPARK_NACHHOL_CACHE"] = os.path.join(W, "ablage"); os.environ.pop("RCPARK_SIFT_PAARSPEICHER", None)
import sift_paar_speicher as SP
N_BILD = 200
try:
    def db_neu(p):
        con = sqlite3.connect(p)
        con.executescript("""create table cameras (camera_id integer primary key, model int, width int, height int, params blob, prior_focal_length int);
            create table images (image_id integer primary key, name text, camera_id int);
            create table keypoints (image_id integer primary key, rows int, cols int, data blob);
            create table descriptors (image_id integer primary key, rows int, cols int, data blob);
            create table matches (pair_id integer primary key, rows int, cols int, data blob);
            create table two_view_geometries (pair_id integer primary key, rows int, cols int, data blob, config int);""")
        con.execute("insert into cameras values (1, 2, 640, 480, ?, 1)", (b"\0" * 32,))
        for i in range(1, N_BILD + 1):
            con.execute("insert into images values (?, ?, 1)", (i, f"b{i:03d}.jpg"))
            con.execute("insert into keypoints values (?, 1, 4, ?)", (i, hashlib.sha1(b"k%d" % i).digest()))
            con.execute("insert into descriptors values (?, 1, 128, ?)", (i, hashlib.sha1(b"d%d" % i).digest()))
        con.commit(); con.close(); return p
    namen = [f"b{i:03d}.jpg" for i in range(1, N_BILD + 1)]; pf = os.path.join(W, "paare.txt")
    open(pf, "w").write("".join(f"{a} {b}\n" for a, b in itertools.combinations(namen, 2)))
    n_paare = N_BILD * (N_BILD - 1) // 2
    def rechnen(db, paare_txt):
        """Ersatz fuer COLMAP: je Paar ohne Zeile eine deterministische Zeile (haengt nur am Paar), vorhandene bleiben (wie COLMAP)."""
        con = sqlite3.connect(db); ids = {n: i for n, i in con.execute("select name, image_id from images")}
        da = {r[0] for r in con.execute("select pair_id from matches")}; neu = []
        for z in open(paare_txt):
            x, y = z.split(); pid = SP.paar_id(ids[x], ids[y])
            if pid not in da: da.add(pid); neu.append(pid)
        con.executemany("insert into matches values (?, 7, 2, ?)", [(p, hashlib.sha1(b"m%d" % p).digest()) for p in neu])
        con.executemany("insert into two_view_geometries values (?, 5, 2, ?, 2)", [(p, hashlib.sha1(b"g%d" % p).digest()) for p in neu])
        con.commit(); v = con.execute("select count(*) from two_view_geometries where rows>0").fetchone()[0]; con.close(); return v
    def inhalt(db):
        con = sqlite3.connect(db); r = (list(con.execute("select * from matches order by pair_id")), list(con.execute("select * from two_view_geometries order by pair_id"))); con.close(); return r
    still = lambda *a, **k: None
    ohne = db_neu(os.path.join(W, "ohne.db")); rechnen(ohne, pf); soll = inhalt(ohne)
    b = SP.basis(type("P", (), {"__version__": "probe"})(), "probe")
    o = SP.ablage(os.path.join(W, "lauf", "db.db")) or os.path.join(W, "ablage", "sift_paare", "probe")
    print("== 1. erster Lauf (leerer Speicher)")
    d1 = db_neu(os.path.join(W, "eins.db")); v1, st1 = SP.matchen(d1, pf, rechnen, b, o, melden=still)
    ok(inhalt(d1) == soll and st1.get("abgelegt") == n_paare, f"Inhalt wie ohne Speicher, {st1.get('abgelegt')}/{n_paare} abgelegt")
    print("== 2. zweiter Lauf (fast alles Treffer) - Laufzeit")
    d2 = db_neu(os.path.join(W, "zwei.db")); t0 = time.time(); v2, st2 = SP.matchen(d2, pf, rechnen, b, o, melden=still); dt = time.time() - t0
    ok(inhalt(d2) == soll and v2 == v1, "Inhalt bitgleich zum Lauf ohne Speicher")
    ok(st2["treffer"] == n_paare and st2["eingesetzt"] == n_paare - st2["stichprobe"] and st2.get("abgelegt") == st2["stichprobe"],
       f"Treffer {st2['treffer']}, eingesetzt {st2['eingesetzt']}, abgelegt (nur Stichprobe neu gerechnet) {st2.get('abgelegt')}")
    ok(dt < 3.0, f"zweiter Lauf {dt:.2f} s < 3 s bei {st2['eingesetzt']} eingesetzten Paaren (alter Code quadratisch: offen x eingesetzt)")
    print("== 3. Hilfsfunktion gerechnete_paare linear")
    g = getattr(SP, "gerechnete_paare", None)
    ok(g is not None, "SP.gerechnete_paare vorhanden")
    if g:
        off = {p: "k" for p in range(300000)}; ein = list(range(0, 280000)); t0 = time.time(); r = g(off, ein); dt3 = time.time() - t0
        ok(r == list(range(280000, 300000)) and dt3 < 2.0, f"300 000 offen x 280 000 eingesetzt: {len(r)} gerechnet, Reihenfolge wie offen, {dt3:.2f} s < 2 s")
finally:
    shutil.rmtree(W, ignore_errors=True)
print("ALLE OK" if not F else f"{len(F)} FEHLER: {F}"); sys.exit(1 if F else 0)
