#!/usr/bin/env python3
"""test_ressourcen_prognose.py - Berichtmodus der Ressourcenprognose (Stufe 1, Doku/projekt/betrieb/ressourcen-prognose.md), synthetisch, < 5 s.

  python3 -I tools/test_ressourcen_prognose.py        rc = Zahl der Fehler, Schlusszeile 'RESSOURCEN_PROGNOSE: n Fehler'
Prueft: (A) Prognose-Zeile nennt Quelle + Anzahl Messungen + Unsicherheit, RAM/VRAM gleich stufen_parallel.bedarf (kein zweiter Bedarfsleser);
(B) ungemessene Stufe -> 'ungemessen', kein erfundener Wert; (C) Laufzeit aus frueheren Bericht-Schritten (Median, n); (D) Berichtsdatei entsteht unter
RCPARK_PROGNOSE_DIR mit Prognose, Messung (aus Auslastungsproben), Abweichung, Exitstatus; (E) Stufenstart unveraendert: gesamtkette.lauf() mit Prognose
an/aus -> gleiche rc/Ausgabe/Bericht-Schritte, gleiche Zahl gestarteter Prozesse, stufen_parallel.bedarf/start_pruefung unveraendert; (F) Fehler im
Berichtmodus bricht die Stufe nie ab; (G) aus ohne Schalter (kein RCPARK_JOB) -> keine Datei.
"""
import os, sys, json, time, shutil, tempfile, subprocess, io, contextlib
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"
FEHLER = []


def test(name):
    def deko(fn):
        try: fn(); print(f"    ok    {name}")
        except Exception as e: FEHLER.append(name); print(f"    FEHLER {name}: {type(e).__name__}: {str(e)[:300]}")
    return deko


import pfade as _PF
S = _PF.temp_ordner(prefix="test_rprog_")   # Datenplatte, nie Root; entfernt bei Prozessende
REG = os.path.join(S, "stufen_bedarf.json")
json.dump(dict(quelle="test", hinweis="Proben ~10 s", stufen=dict(
    kanten=dict(ram_mb=1751, vram_mb=803, laeufe=2, belege=["a.jsonl 11-29 12:23 VRAM 385 RAM 1238 (3 Proben)", "b.jsonl 11-29 03:34 VRAM 803 RAM 1751 (2 Proben)"]),
    bauen=dict(ram_mb=5616, vram_mb=15, laeufe=1, belege=["a.jsonl 11-29 12:18 VRAM 15 RAM 5616 (31 Proben)"]),
    mono_w01=dict(ram_mb=900, vram_mb=1545, laeufe=1, belege=[]))), open(REG, "w"))
AUS = os.path.join(S, "prognose"); os.makedirs(AUS)
ENV = {"RCPARK_STUFEN_BEDARF": REG, "RCPARK_PROGNOSE_DIR": AUS, "RCPARK_PROGNOSE": "1", "RCPARK_JOB": "testjob"}
for k, v in ENV.items(): os.environ[k] = v
os.environ.pop("RCPARK_PARALLEL_BEDARF", None)
import ressourcen_prognose as RP
import stufen_parallel as SP


@test("A Prognose: Quelle + Anzahl + Unsicherheit, Werte = stufen_parallel.bedarf")
def _a():
    p = RP.prognose("kanten")
    assert (p["ram_mb"], p["vram_mb"]) == SP.bedarf("kanten"), p
    assert REG in p["quelle"]["ram_vram"], p["quelle"]
    assert p["n_messungen"]["ram_vram"] == 2, p
    u = p["unsicherheit"]["ram_vram"]
    assert u["spanne_ram_mb"] == [1238, 1751] and u["spanne_vram_mb"] == [385, 803], u
    assert u["klasse"] in ("streuung_gross", "normal") and u["hinweise"], u
    p1 = RP.prognose("bauen"); assert p1["unsicherheit"]["ram_vram"]["klasse"] == "einzelmessung", p1
    pm = RP.prognose("mono_w01"); assert (pm["ram_mb"], pm["vram_mb"]) == SP.bedarf("mono_w01") and "MONO_GPU_MB" in " ".join(pm["unsicherheit"]["ram_vram"]["hinweise"]), pm


@test("B ungemessene Stufe -> ungemessen, keine erfundenen Werte")
def _b():
    p = RP.prognose("gibt_es_nicht")
    assert p["ram_mb"] is None and p["vram_mb"] is None and p["n_messungen"]["ram_vram"] == 0, p
    assert p["unsicherheit"]["ram_vram"]["klasse"] == "ungemessen" and "ungemessen" in p["quelle"]["ram_vram"], p


@test("C Laufzeit-Prognose aus frueheren Bericht-Schritten (Median, n, Spanne)")
def _c():
    B = dict(schritte=[dict(stufe="kanten", ok=True, rc=0, sekunden=s, start=1.0) for s in (100, 120, 300)] +
             [dict(stufe="kanten", ok=False, rc=1, sekunden=5, start=1.0), dict(stufe="kanten", ok=True, rc=0, sekunden=1, cache="treffer x", start=1.0),
              dict(stufe="kanten", ok=True, rc=0, sekunden=130, cache="kein Eintrag: liest und ueberschreibt dieselbe Datei", start=1.0)])
    p = RP.prognose("kanten", B=B)
    assert p["laufzeit_s"] == 125 and p["n_messungen"]["laufzeit"] == 4, p     # Cache-TREFFER raus, Cache-Notiz ohne Treffer zaehlt
    assert p["unsicherheit"]["laufzeit"]["spanne_s"] == [100, 300] and "gesamtkette_bericht" in p["quelle"]["laufzeit"], p
    assert RP.prognose("kanten", B=dict(schritte=[]))["laufzeit_s"] is None


@test("D Berichtsdatei: Prognose + Messung (Auslastungsproben) + Abweichung + Exit")
def _d():
    ausl = os.path.join(S, "ausl.jsonl"); t0 = time.time()
    with open(ausl, "w") as f:
        for i, (fr, vr) in enumerate([(9000, 100), (8000, 600), (7000, 900), (9000, 100)]):
            f.write(json.dumps(dict(t=t0 + i * 2.0, ram_frei_mb=fr, vram_mb=vr, kerne=3.0, gpu=10)) + "\n")
    RP.AUSLASTUNG[0] = ausl
    B = dict(schritte=[])
    h = RP.vor(B, "kanten")
    B["schritte"].append(dict(stufe="kanten", rc=0, ok=True, sekunden=7, start=round(t0 - 0.5, 1)))
    RP.nach(h, B, "kanten")
    d = os.path.join(AUS, "testjob.jsonl"); assert os.path.exists(d), os.listdir(AUS)
    z = json.loads(open(d).read().strip().splitlines()[-1])
    for k in ("stufe", "prognose", "messung", "abweichung", "exit", "steuert_nichts"): assert k in z, (k, z)
    assert z["stufe"] == "kanten" and z["exit"] == 0 and z["steuert_nichts"] is True
    assert z["prognose"]["n_messungen"]["ram_vram"] == 2 and z["prognose"]["quelle"]["ram_vram"]
    m = z["messung"]; assert m["ram_mb"] == 2000 and m["vram_mb"] == 900 and m["laufzeit_s"] == 7 and m["proben"] >= 3, m
    a = z["abweichung"]; assert a["ram_mb"] == 2000 - 1751 and a["vram_mb"] == 900 - 803 and "ram" in a["unterschaetzt"] and "vram" in a["unterschaetzt"], a
    RP.AUSLASTUNG[0] = None


def _gk_lauf(an):
    """gesamtkette.lauf mit echter Kleinst-Stufe; zaehlt gestartete Prozesse."""
    import gesamtkette as G
    if an: os.environ["RCPARK_PROGNOSE"] = "1"
    else: os.environ["RCPARK_PROGNOSE"] = "0"
    n = [0]; echt = subprocess.Popen
    class Z(echt):
        def __init__(self, *a, **k): n[0] += 1; super().__init__(*a, **k)
    subprocess.Popen = Z
    try:
        bp = os.path.join(S, f"b_{an}.json"); B = dict(schritte=[dict(stufe="kanten", ok=True, rc=0, sekunden=50, start=1.0)], _pfad=bp)
        with contextlib.redirect_stdout(io.StringIO()):
            rc, out = G.lauf(B, "kanten", ["bash", "-c", "echo hallo; exit 3"], os.path.join(S, f"l_{an}.log"), ok=(0, 3))
    finally: subprocess.Popen = echt; os.environ["RCPARK_PROGNOSE"] = "1"
    sch = [{k: v for k, v in e.items() if k not in ("sekunden", "start", "ram_max_prozess_mb", "mono0", "mono1", "start_wall", "ende_wall")} for e in B["schritte"]]
    return rc, out, sch, n[0]


@test("E Stufenstart unveraendert: gesamtkette.lauf an/aus gleich, keine zusaetzlichen Prozesse, Planer unberuehrt")
def _e():
    vor_b = SP.bedarf("kanten"); vor_s = SP.start_pruefung(dict(os.environ))
    d = os.path.join(AUS, "testjob.jsonl"); n0 = len(open(d).read().splitlines()) if os.path.exists(d) else 0
    r_aus = _gk_lauf(False); n1 = len(open(d).read().splitlines()) if os.path.exists(d) else 0
    r_an = _gk_lauf(True); n2 = len(open(d).read().splitlines())
    assert r_aus[:3] == r_an[:3], (r_aus, r_an)
    assert r_aus[3] == r_an[3], f"Prozesse aus {r_aus[3]} an {r_an[3]}"
    assert n1 == n0 and n2 == n1 + 1, (n0, n1, n2)
    z = json.loads(open(d).read().splitlines()[-1]); assert z["exit"] == 3 and z["prognose"]["laufzeit_s"] == 50, z
    assert SP.bedarf("kanten") == vor_b and SP.start_pruefung(dict(os.environ)) == vor_s
    src = open(os.path.join(T, "stufen_parallel.py")).read(); assert "ressourcen_prognose" not in src, "stufen_parallel darf die Prognose nicht lesen (Stufe 1)"


@test("F Fehler im Berichtmodus bricht die Stufe nie ab (Ausgabeordner unbeschreibbar)")
def _f():
    os.environ["RCPARK_PROGNOSE_DIR"] = "/proc/nicht_beschreibbar/x"
    try:
        e = io.StringIO()
        with contextlib.redirect_stderr(e):
            h = RP.vor(dict(schritte=[]), "kanten"); RP.nach(h, dict(schritte=[dict(stufe="kanten", rc=0, ok=True, sekunden=1, start=time.time())]), "kanten")
        assert "PROGNOSE" in e.getvalue(), e.getvalue()     # nie still
    finally: os.environ["RCPARK_PROGNOSE_DIR"] = AUS


@test("G Schalter: ohne RCPARK_JOB aus, RCPARK_PROGNOSE=0 aus, Kettentest mit geerbtem Job aus, Job-Lauf an")
def _g():
    alt = dict(os.environ)
    try:
        os.environ.pop("RCPARK_PROGNOSE"); os.environ.pop("RCPARK_JOB")
        assert RP.vor(dict(schritte=[]), "kanten") is None
        os.environ["RCPARK_JOB"] = "j"; os.environ["RCPARK_PROGNOSE"] = "0"; assert RP.vor(dict(schritte=[]), "kanten") is None
        os.environ.pop("RCPARK_PROGNOSE"); assert RP.vor(dict(schritte=[]), "kanten") is None, "Kettentest (RCPARK_PLATZ_TOR=test_ersetzt) mit geerbtem RCPARK_JOB darf nicht schreiben"
        os.environ.pop("RCPARK_PLATZ_TOR"); assert RP.vor(dict(schritte=[]), "kanten") is not None, "Job-Lauf -> an"
    finally: os.environ.clear(); os.environ.update(alt)


@test("H Vergleich mit einer leistung_messen-Messung (messung.json) -> Zeile mit Quelle")
def _h():
    mj = os.path.join(S, "messung.json")
    json.dump(dict(rc=0, wall_s=12.5, rss_baum_spitze_mb=1500.0, gpu=dict(vram_mb_max=700.0, vram_mb_start=100.0)), open(mj, "w"))
    z = RP.zeile_aus_leistung(mj, "kanten")
    assert z["messung"]["ram_mb"] == 1500 and z["messung"]["vram_mb"] == 600 and z["messung"]["laufzeit_s"] == 12.5 and "leistung_messen" in z["messung"]["quelle"], z
    assert z["abweichung"]["ram_mb"] == 1500 - 1751 and z["exit"] == 0


shutil.rmtree(S, ignore_errors=True)
print(f"RESSOURCEN_PROGNOSE: {len(FEHLER)} Fehler")
sys.exit(len(FEHLER))
