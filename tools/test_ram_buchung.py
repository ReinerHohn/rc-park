#!/usr/bin/env python3
"""Test RAM-Buchung je Stufe (20.11.2026): tools/ram_buchung.py + Einbau in tools/gesamtkette.py - OHNE echte Jobs und OHNE die echte Buchungsdatei.
Eigene Buchungsdatei in einem temporaeren Ordner (RCPARK_RAM_BUCHUNG), zwei simulierte Jobs, Grenze, Warten mit kurzem Zeitlimit, Freigabe, Verfall toter Eintraege,
Aufruf als eigener Prozess (gleiche Sperre), Kettenstufe bucht hoch und wieder herunter, Schalter aus = keine Aenderung, zwei gleichzeitige Stufen schreiben den Bericht heil.
Aufruf: python3 -I tools/test_ram_buchung.py   (rc 0 = alles in Ordnung, < 10 s)"""
import os, sys, json, time, tempfile, threading, subprocess, shutil, io
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
t = tempfile.mkdtemp(prefix="rambuch_"); buch = os.path.join(t, ".ram_buchung")
for k in ("RCPARK_JOB", "RCPARK_RAM_MB", "RCPARK_RAM_JE_STUFE", "RCPARK_NETZ_PARALLEL", "JOB_RAM_LIMIT_MB", "RCPARK_RAM_WARTE_S", "RCPARK_RAM_BEDARF"): os.environ.pop(k, None)
os.environ["RCPARK_RAM_BUCHUNG"] = buch; os.environ["RCPARK_RAM_BEDARF"] = os.path.join(t, "bedarf.json")
import ram_buchung as RB
assert RB.BUCH == buch and RB.NAME == "", (RB.BUCH, RB.NAME)
AUS = sys.stdout; PUF = sys.stdout = io.StringIO()                                        # Meldungen der Buchung sammeln (auch aus Faeden), nur die ok-Zeilen zeigen
ok = lambda s: print("    ok " + s, file=AUS, flush=True)
def leise(f, *a, **k):
    n = len(PUF.getvalue()); r = f(*a, **k); return r, PUF.getvalue()[n:]
lesen = lambda: {z.split()[0]: int(z.split()[1]) for z in open(buch).read().splitlines()}

# 1 ohne Jobname / ohne Buchungsdatei: nichts tun
assert RB.aendern(5000) is None and RB.frei() is None and not os.path.exists(buch), "ohne RCPARK_JOB muss nichts geschehen"
assert RB.aendern(5000, name="a") is None and not os.path.exists(buch), "ohne Buchungsdatei muss nichts geschehen"
open(buch, "w").close(); os.environ["JOB_RAM_LIMIT_MB"] = "10000"; assert RB.grenze() == 10000
assert RB.aendern(5000) is None and lesen() == {}, "Datei da, aber kein Jobname: nichts tun"
RB._aktiv = lambda n: n in ("a", "b", "kette", "andere")                                  # simulierte laufende Dienste (kein systemctl)
ok("ohne Job / ohne Datei: nichts getan")

# 2 zwei Jobs, Grenze, Senken sofort
assert RB.aendern(8000, name="a") is True and lesen() == {"a": 8000}
assert RB.belegen(2000, name="b") is True and lesen() == {"a": 8000, "b": 2000} and RB.gebucht("b") == 2000
r, o = leise(RB.aendern, 5000, name="b", warte_s=0.4, takt_s=0.1); assert r is False and "TROTZDEM" in o and "warte auf 5000" in o, o   # kein Platz: wartet, meldet, bucht nach Zeitlimit erzwungen
assert RB.aendern(500, name="b") is True and lesen()["b"] == 500                          # Senken geht immer sofort
ok("zwei Jobs: Grenze haelt, Zeitlimit meldet laut, Senken sofort")

# 3 Warten, bis der andere Job senkt
erg = {}
def b_will(): erg["r"] = RB.aendern(6000, name="b", warte_s=20, takt_s=0.1); erg["t"] = time.time()
f = threading.Thread(target=b_will); t0 = time.time(); f.start(); time.sleep(0.5)
assert f.is_alive() and lesen() == {"a": 8000, "b": 500}, "b muss warten und seine kleine Buchung behalten"
RB.aendern(3000, name="a"); f.join(5)
assert not f.is_alive() and erg["r"] is True and erg["t"] - t0 >= 0.5 and lesen() == {"a": 3000, "b": 6000}, (erg, lesen())
ok("Warten: b bekommt 6000 MiB erst, nachdem a gesenkt hat")

# 4 Obergrenze des Jobs, Rechnergrenze, Freigabe, Verfall
assert RB.aendern(9000, name="b", ober=4000) is True and lesen()["b"] == 4000             # JOB_RAM_MB = Obergrenze
RB.frei(name="a"); assert lesen() == {"b": 4000}
assert RB.aendern(99999, name="a", warte_s=0.2, takt_s=0.1) is False and lesen()["a"] == 10000   # nie mehr als die Rechnergrenze
RB.frei(name="a"); open(buch, "a").write(f"tot 9000 {int(time.time()) - 500}\nkaputte zeile\n")
assert RB.aendern(6000, name="a") is True and "tot" not in lesen(), "Eintrag eines toten Jobs (aelter 120 s, Dienst nicht aktiv) muss verfallen"
RB.frei(name="a"); RB.frei(name="b"); assert lesen() == {}
ok("Obergrenze, Freigabe, toter Eintrag verfaellt")

# 5 eigener Prozess (wie in der Kette: Name aus RCPARK_JOB, gleiche Sperrdatei)
env = dict(os.environ, RCPARK_JOB="rbtest_prozess", RCPARK_RAM_MB="3000")
r = subprocess.run([sys.executable, "-I", os.path.join(T, "ram_buchung.py"), "aendern", "7000"], env=env, capture_output=True, text=True)
assert r.returncode == 0 and lesen().get("rbtest_prozess") == 3000, (r.stdout, r.stderr, lesen())
r = subprocess.run([sys.executable, "-I", os.path.join(T, "ram_buchung.py"), "frei"], env=env, capture_output=True, text=True); assert lesen() == {}, r.stdout
assert RB.rss_sitzung_mb(os.getsid(0)) > 5 and RB.fusion_mb(100) == 5000 and RB.fusion_mb(None) == RB.fusion_mb(100000) > 5000
ok("Aufruf als Prozess, Speichermessung, Fusionsbedarf")

# 6 Kette: Bedarfstabelle, Stufe bucht hoch und herunter, Schalter aus = nichts
import gesamtkette as G
assert G.RB is RB and G.ram_bedarf("netz_fotos") == 500 and G.ram_bedarf("frames_abc") == 500 and G.ram_bedarf("vorpruefen") == 3000 and G.ram_bedarf("tor_gps") == 3000
assert G.ram_bedarf("sfm", 2107) == 7267 and G.ram_bedarf("neu_fusionieren_haufen") == RB.fusion_mb(None)
B = dict(schritte=[], _pfad=os.path.join(t, "b.json")); L = os.path.join(t, "l.log"); RB.NAME = "kette"
rc, out = G.lauf(B, "vorpruefen", ["cat", buch], L)                                       # Schalter AUS: Buchungsdatei bleibt leer, Bericht ohne RAM-Felder
assert rc == 0 and out.strip() == "" and lesen() == {} and "ram_mb" not in B["schritte"][-1], (out, lesen())
os.environ["RCPARK_RAM_JE_STUFE"] = "1"; RB.aendern(500, name="kette")
rc, out = G.lauf(B, "vorpruefen", ["cat", buch], L)                                       # die Stufe selbst liest waehrend des Laufs die Buchung
assert rc == 0 and out.split()[:2] == ["kette", "3000"] and lesen() == {"kette": 500} and B["schritte"][-1]["ram_mb"] == 3000 and B["schritte"][-1]["ok"], (out, lesen(), B["schritte"][-1])
rc, out = G.lauf(B, "sfm", ["cat", buch], L, ram_mb=G.ram_bedarf("sfm", 1000)); assert out.split()[:2] == ["kette", "4500"] and lesen() == {"kette": 500}, out
RB.aendern(7000, name="andere"); erg = {}                                                 # andere Kette im Mapper: unsere Stufe wartet, bis dort Platz wird
def stufe(): erg["r"] = G.lauf(B, "sfm", ["cat", buch], L, ram_mb=4500)
echt = RB.aendern; RB.aendern = lambda mb, **k: echt(mb, **dict(dict(takt_s=0.1, warte_s=20), **k))
f = threading.Thread(target=stufe); f.start(); time.sleep(0.8); assert f.is_alive() and lesen() == {"kette": 500, "andere": 7000}, lesen()
RB.aendern(500, name="andere"); f.join(10); assert not f.is_alive() and erg["r"][0] == 0 and "kette 4500" in erg["r"][1] and lesen()["kette"] == 500, (erg, lesen())
ok("Kette: Stufe bucht Bedarf und danach 500 MiB, wartet auf die andere Kette, Schalter aus = unveraendert")

# 7 zwei Stufen gleichzeitig (RCPARK_NETZ_PARALLEL): Buchung = Summe, Bericht bleibt lesbar
n0 = len(B["schritte"]); fd = [threading.Thread(target=G.lauf, args=(B, nm, ["bash", "-c", "sleep 1.5"], L)) for nm in ("netz_fotos", "video_suchen")]
for f in fd: f.start()
mitte = 0; t0 = time.time()
while time.time() - t0 < 1.4: mitte = max(mitte, lesen().get("kette", 0)); time.sleep(0.05)
for f in fd: f.join(15)
assert mitte == 3000 and lesen()["kette"] == 500, (mitte, lesen())
assert sorted(e["stufe"] for e in B["schritte"][n0:]) == ["netz_fotos", "video_suchen"] and len(json.load(open(B["_pfad"]))["schritte"]) == len(B["schritte"])
ok("zwei Stufen gleichzeitig: Buchung = Summe (500 + 2500 MiB), Bericht heil")

# 8 (22.11.2026) Messung je Stufe immer, gelernter Bedarf, Nachbuchen statt sterben, frei_fuer
os.environ.pop("RCPARK_RAM_JE_STUFE", None); n0 = len(B["schritte"])
G.lauf(B, "tor_probe", [sys.executable, "-c", "x = bytearray(150 << 20); import time; time.sleep(6)"], L)
e = B["schritte"][-1]; assert e["stufe"] == "tor_probe" and e["speicher"]["rss_mb"] >= 140 and e["speicher"]["cgroup_mb"] >= 0 and "ram_mb" not in e, e
assert RB.bedarf_gelernt("tor_probe") >= 140 and G.ram_bedarf("tor_probe") == max(500, int(RB.bedarf_gelernt("tor_probe") * 1.2) + 300), (RB.bedarf_gelernt("tor_probe"), G.ram_bedarf("tor_probe"))
assert RB.familie("fototor_eigen__IMG_1") == "fototor_" and RB.familie("mono_w03") == "mono_w" and RB.familie("fototor_bezug") == "fototor_bezug" and RB.familie("tor_gps") == "tor_gps"
RB.bedarf_merken("sfm", 100); assert G.ram_bedarf("sfm", 1000) == 4500, "sfm: Bildformel bleibt Untergrenze"
ok("Messung je Stufe ohne Schalter (RSS/cgroup/VRAM im Bericht), gelernter Bedarf, Familien")
os.environ["RCPARK_RAM_JE_STUFE"] = "1"; RB.frei(name="andere"); RB.aendern(500, name="kette")
G.lauf(B, "wachsend", [sys.executable, "-c", "x = bytearray(1200 << 20); import time; time.sleep(7)"], L, ram_mb=600)
e = B["schritte"][-1]; assert e.get("ram_nachgebucht_mb", 0) >= 2600 and e["ok"] and lesen()["kette"] == 500, (e, lesen())
ok(f"Stufe waechst ueber ihre Buchung (600 MiB, belegt {e['speicher']['rss_mb']}): nachgebucht auf {e['ram_nachgebucht_mb']} MiB statt Abbruch, danach wieder 500")
RB.aendern(4000, name="andere"); assert RB.frei_fuer("kette") == 10000 - 4000 and RB.andere_mb("kette") == 4000; RB.frei(name="andere")
ok("frei_fuer = Grenze - Hauptbuchungen der anderen")

sys.stdout = AUS; shutil.rmtree(t); print("ok ram_buchung")
