#!/usr/bin/env python3
"""test_teilbau_in_objekt.py - TEILBAU darf nie in die echte objekt.json schreiben, ein voller Lauf nie Teilbau-Eintraege lesen (28.11.2026, ohne GPU, Sekunden).
ANLASS: modelle/schwabentor-1122/objekt.json trug seit dem Teilbau teil_tor_durchfahrt_20261126_203742 "fassade_fein": ".../rc-park_teilbau/.../daten/fassade_fein"
und "teilbau": {...}. Ursache: Stand stand_20261126_171426 wurde aus der Arbeitskopie merge_probe34 eingefroren, deren modelle/schwabentor-1122 eine VERKNUEPFUNG auf
den Haupt-Checkout war; bauteil_schleife._kopie kopierte die Verknuepfung, ueberlagerung() schrieb objekt.json (und audit/relief) ueber sie ins echte Objekt.
fassaden_kette.fein_ordner nahm danach in den vollen Laeufen 1127b/1128a das Wandbild des Teilbaus vom 26.11. (f01 24 %, f02 9 % der Pixel anders).
  1. kette_preflight.teilbau_in_objekt: Marker + fremder Pfad -> 2 Zeilen ROT (TEILBAU_IN_OBJEKT in pruefen); saubere objekt.json / Pfad unter <daten> -> nichts;
     im Teilbau (teilbau=True) kein Befund.
  2. fassaden_kette.fein_ordner: ROTE PROBE objekt.json mit Teilbau-Marker -> Teilbau-Wandbild NICHT gelesen (Fallback); mit RCPARK_TEILBAU=1 -> Teilbau-Wandbild.
  3. bauteil_schleife: ROTE PROBE Stand mit verknuepftem modelle/<ziel> -> verknuepft_im_stand meldet ihn, ueberlagerung() VERWEIGERT, echte objekt.json bitgleich;
     einfrieren() aus einer Arbeitskopie mit verknuepftem modelle/<ziel> friert den INHALT ein (Ordner, keine Verknuepfung)."""
import os, sys, json, io, contextlib, hashlib, time, shutil
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"
os.environ.pop("RCPARK_TEILBAU", None)
import kette_preflight as KPF
import fassaden_kette as FK
import bauteil_schleife as BS
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

sha = lambda p: hashlib.sha1(open(p, "rb").read()).hexdigest()
td = temp_ordner("test_teilbau_in_objekt_")
# 1. Preflight-Tor
D = os.path.join(td, "daten", "tb_obj"); os.makedirs(os.path.join(D, "fassade_fein"))
TBF = os.path.join(td, "rc-park_teilbau", "tb_obj", "teil_x_1", "daten", "fassade_fein"); os.makedirs(TBF)
for d_ in (os.path.join(D, "fassade_fein"), TBF): json.dump(dict(fassaden=[]), open(os.path.join(d_, "fassaden.json"), "w"))
schmutzig = dict(name="tb_obj", fassade_fein=TBF, teilbau=dict(hinweis=BS.HINWEIS, stand="/x/stand_1"))
z = KPF.teilbau_in_objekt(schmutzig, D, "tb_obj")
pruef(len(z) == 2 and "teilbau" in z[0] and "fassade_fein" in z[1] and TBF in z[1], f"1. ROTE PROBE Marker + Teilbau-Pfad -> 2 Zeilen ({' | '.join(x[:60] for x in z)})")
pruef(KPF.teilbau_in_objekt(dict(fassade_fein=os.path.join(D, "fassade_fein")), D, "tb_obj") == [] and KPF.teilbau_in_objekt(dict(name="x"), D) == [],
      "1. Nullkontrolle: Pfad unter <daten> bzw. ohne Eintrag -> kein Befund")
pruef(len(KPF.teilbau_in_objekt(dict(fassade_fein="/media/irgendwo/fassade_fein"), D, "tb_obj")) == 1, "1. fremder absoluter Pfad ausserhalb <daten> -> ROT")
R1 = os.path.join(td, "repo1"); os.makedirs(os.path.join(R1, "modelle", "tb_obj")); os.makedirs(os.path.join(R1, "tools"))
open(os.path.join(R1, "tools", "gesamtkette.py"), "w").write("def main():\n    pass\n")
json.dump(schmutzig, open(os.path.join(R1, "modelle", "tb_obj", "objekt.json"), "w"))
F, _ = KPF.pruefen(R1, "tb_obj", dran=["html"], undefiniert=False, daten=D)
pruef(sum(c == "TEILBAU_IN_OBJEKT" for c, _ in F) == 2, f"1. pruefen (voller Lauf): TEILBAU_IN_OBJEKT ROT ({[c for c, _ in F]})")
F, _ = KPF.pruefen(R1, "tb_obj", dran=["html"], undefiniert=False, daten=D, teilbau=True)
pruef(not any(c == "TEILBAU_IN_OBJEKT" for c, _ in F), "1. pruefen im Teilbau (teilbau=True): kein TEILBAU_IN_OBJEKT")
pruef(any("TEILBAU_IN_OBJEKT" in z_ for z_ in KPF.zeilen([("TEILBAU_IN_OBJEKT", "x")], [])) and "PREFLIGHT ROT" in KPF.zeilen([("TEILBAU_IN_OBJEKT", "x")], [])[-1],
      "1. Zeile 'FEHLER TEILBAU_IN_OBJEKT' + PREFLIGHT ROT")

# 2. fein_ordner-Guard
oj = os.path.join(R1, "modelle", "tb_obj", "objekt.json")
with contextlib.redirect_stdout(io.StringIO()) as o_: f_voll = FK.fein_ordner(oj)
pruef(f_voll != TBF and "TEILBAU" in o_.getvalue(), f"2. ROTE PROBE voller Lauf + Marker -> Teilbau-Wandbild NICHT gelesen ({f_voll or 'leer'}), WARNUNG im Log")
os.environ["RCPARK_TEILBAU"] = "1"
pruef(FK.fein_ordner(oj) == TBF, "2. im Teilbau (RCPARK_TEILBAU=1) -> Wandbild der Teilbau-Kopie")
os.environ.pop("RCPARK_TEILBAU")
json.dump(dict(name="tb_obj", fassade_fein=TBF), open(oj, "w"))
with contextlib.redirect_stdout(io.StringIO()): f2 = FK.fein_ordner(oj)
pruef(f2 != TBF, "2. Pfad unter rc-park_teilbau ohne Marker -> ebenfalls nicht gelesen")
json.dump(dict(name="tb_obj", fassade_fein=os.path.join(D, "fassade_fein")), open(oj, "w"))
pruef(FK.fein_ordner(oj) == os.path.join(D, "fassade_fein"), "2. Nullkontrolle: eigener Pfad wird gelesen")

# 3. Quelle: Stand mit verknuepftem Objektordner
HAUPT = os.path.join(td, "haupt"); HZ = os.path.join(HAUPT, "modelle", "tb_obj"); os.makedirs(os.path.join(HZ, "audit")); os.makedirs(os.path.join(HAUPT, "modelle", "stl"))
json.dump(dict(name="tb_obj", stl="modelle/stl/tb_obj_1-87.stl", generator="true"), open(os.path.join(HZ, "objekt.json"), "w")); h0 = sha(os.path.join(HZ, "objekt.json"))
SD = os.path.join(td, "w", "tb_obj", "stand_alt"); os.makedirs(os.path.join(SD, "repo", "modelle", "stl")); os.makedirs(os.path.join(SD, "daten"))
os.symlink(HZ, os.path.join(SD, "repo", "modelle", "tb_obj"))                       # wie stand_20261126_171426 (Verknuepfung statt Kopie)
vk = BS.verknuepft_im_stand(SD, "tb_obj")
pruef(len(vk) == 1 and vk[0][1] == os.path.realpath(HZ), f"3. ROTE PROBE verknuepfter Objektordner im Stand erkannt ({vk})")
AUS = os.path.join(td, "w", "tb_obj", "teil_probe"); os.makedirs(AUS)
try: BS.ueberlagerung(SD, AUS, "tb_obj", HAUPT, code_tools=HIER); pruef(False, "3. ROTE PROBE ueberlagerung hat ueber die Verknuepfung geschrieben")
except BS.Verweigert as e: pruef("ausserhalb" in str(e), f"3. ROTE PROBE ueberlagerung VERWEIGERT ({str(e)[:80]})")
pruef(sha(os.path.join(HZ, "objekt.json")) == h0 and "teilbau" not in json.load(open(os.path.join(HZ, "objekt.json"))), "3. echte objekt.json bitgleich, kein Teilbau-Marker")
# einfrieren aus Arbeitskopie mit verknuepftem modelle/<ziel>
AK = os.path.join(td, "arbeitskopie"); os.makedirs(os.path.join(AK, "modelle")); os.makedirs(os.path.join(AK, "tools"))
open(os.path.join(AK, "tools", "gesamtkette.py"), "w").write("def main():\n    if dran('bauplan'):\n        bauen(B, 'bauen_mit_bauplan', z, log)\n")
os.symlink(HZ, os.path.join(AK, "modelle", "tb_obj")); os.symlink(os.path.join(HAUPT, "modelle", "stl"), os.path.join(AK, "modelle", "stl"))
open(os.path.join(HAUPT, "modelle", "stl", "tb_obj_1-87.stl"), "wb").write(b"solid x\nendsolid x\n"); open(os.path.join(HAUPT, "modelle", "tb_obj_gen.py"), "w").write("# gen\n")
os.symlink(os.path.join(HAUPT, "modelle", "tb_obj_gen.py"), os.path.join(AK, "modelle", "tb_obj_gen.py"))
D2 = os.path.join(td, "daten2", "tb_obj"); os.makedirs(os.path.join(D2, "fassade")); json.dump(dict(fassaden=[]), open(os.path.join(D2, "fassade", "fassaden.json"), "w"))
t_s = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 60)); t_e = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 120))
json.dump(dict(quelle="q", schritte=[dict(stufe="LAUF_START", ok=True, zeit=t_s, ab="bauen", bis="vergleich"), dict(stufe="bauen_mit_bauplan", ok=True, rc=0, sekunden=150)],
               lauf_ergebnis=dict(zeit=t_e, rc=0, abbruch="")), open(os.path.join(D2, "gesamtkette_bericht.json"), "w"))
with contextlib.redirect_stdout(io.StringIO()): sd = BS.einfrieren("tb_obj", AK, os.path.join(td, "w2"), daten=D2)
pm = os.path.join(sd, "repo", "modelle")
pruef(os.path.isdir(os.path.join(pm, "tb_obj")) and not os.path.islink(os.path.join(pm, "tb_obj")) and not os.path.islink(os.path.join(pm, "tb_obj_gen.py"))
      and not os.path.islink(os.path.join(pm, "stl", "tb_obj_1-87.stl")) and BS.verknuepft_im_stand(sd, "tb_obj") == [],
      "3. einfrieren aus Arbeitskopie mit Verknuepfung -> Objektordner, Generator, STL als KOPIE eingefroren")

print(f"test_teilbau_in_objekt: {'ALLES OK' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
shutil.rmtree(td, ignore_errors=True)
sys.exit(1 if FEHLER else 0)
