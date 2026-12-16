#!/usr/bin/env python3
"""test_kette_kanten_guete.py - KAMERA-BEWERTUNG ALS KETTENSTUFE + MESSGERAET-WECHSEL DES FINDERS (M1d, 10.12.2026, Nutzer-JA 10.12.).

Anlass (Bericht M1c, Doku/projekt/kanten-messen/foto-tore.md 'M1c POSENBELEG ZUSATZKAMERAS'): tools/kamera_kanten_guete.py hebt 500 Kameras ohne SfM-Klasse/
'grob' per Kantenbeleg (kameras_waehlen 452 -> 952), lief aber nur von Hand - keine Kette schrieb audit/kamera_kanten_guete.json, die Verbraucher
(fotokanten_tor.kameras_waehlen -> Finder, aenderung_foto_tor/bestenliste_tor, erfindung_tor) sahen weiter 452. Klasse: Werkzeug ohne Kettenstufe = toter Beleg.
Zweite Klasse (durch die Stufe NEU): der Kamerasatz des Finders haengt jetzt vom STL ab (Kantenbeleg je Lauf), ohne dass finder_version wechselt ->
  (a) die Kurzkette misst mit festem Fotosatz; faellt ein Satzfoto aus der Auswahl, schrumpft der Satz STILL (abweichungsfinder --kameras_wie);
  (b) abweichung_bilanz vergleicht die Schwere-Summe UNGEPAART -> 'schlechter' allein durch mehr/andere Kameras (Messgeraet-Wechsel durch Daten).
Pruefungen (ohne echte Daten, ohne GPU, < 10 s; --echt: Nullbeweis mit den echten K-Dateien eines Kurzlaufs, nur Lesen):
  A) gesamtkette: Stufe 'kamera_kanten_guete' (Werkzeug tools/kamera_kanten_guete.py) NACH der letzten Baustufe und VOR abweichungsfinder + bestenliste_tor,
     nur im vollen Lauf (Teilbau/Kurzkette ruft sie selbst), Schalter RCPARK_KANTEN_GUETE=0; Ausgabe audit/kamera_kanten_guete.json.
  B) kurzkette.auswerten ruft kanten_guete_kurz VOR bestenliste_pruefung, erfindung_pruefung, finder_liste; kanten_guete_kurz: rc 0 + frische Datei
     (stl_sha1 = STL der Kette) -> ok mit Zaehlung; rc != 0 / Datei fehlt / anderes STL -> ROT 'KANTENBELEG NICHT GELAUFEN' (nie still, alter Beleg umbenannt).
  C) GPU-Buchung: kamera_kanten_guete.geraet_args nach RCPARK_GPU_MB (gpu_budget.txt-Wert = VRAM_MB), zu kleine Buchung -> CPU laut; Eintrag gpu_budget.txt
     passt zu VRAM_MB.
  D) Stufenliste: neue_stufen meldet die Endstufe (keine Guard-Gruppe) NICHT als 'NICHT GEPRUEFT' - die Kurzkette fuehrt sie fest aus.
  E) Fester Fotosatz: finder_liste gibt dem Finder RCPARK_KANTEN_GUETE = bestand/kamera_kanten_guete.json (eingefroren) bzw. '0' (nie den Beleg des Laufs);
     Satz nicht vollstaendig gewaehlt -> ROT 'FINDER-FOTOSATZ UNVOLLSTAENDIG'.
  F) Messgeraet: kameras_waehlen markiert per Kantenbeleg zugelassene Kameras (beleg='kanten'); abweichung_bilanz.urteil gibt bei anderem Kantenbeleg-Satz
     KEIN Schwere-Urteil (Rest gepaart zaehlt weiter), gleicher Satz / alte Eintraege ohne Feld -> unveraendert (Gegenprobe).
Aufruf: tools/py tools/test_kette_kanten_guete.py [--echt]"""
import os, sys, re, ast, json, glob, hashlib, inspect, tempfile, contextlib, io
for _k in ("RCPARK_JOB", "RCPARK_RAM_MB", "RCPARK_GPU_MB"): os.environ.pop(_k, None)   # hermetisch: Buchung des umgebenden Jobs (Schnelltest als Job mit 6000 MB) gehoert nicht zum Test (16.12.)
T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T); sys.path.insert(0, T)
fehler = []
def pruef(ok, t):
    print(("    ok   " if ok else "FEHLER  ") + t)
    if not ok: fehler.append(t)


import kamera_kanten_guete as KKG
from pfade import temp_ordner
import kurzkette as KK
import bauteil_schleife as BS
import abweichung_bilanz as AB

# ---------------------------------------------------------------- A) gesamtkette
src = open(os.path.join(T, "gesamtkette.py")).read(); baum = ast.parse(src)
karte = BS.stufen_karte(src)
pruef("kamera_kanten_guete" in karte and "kamera_kanten_guete.py" in (karte.get("kamera_kanten_guete") or {}).get("werkzeuge", []),
      f"A gesamtkette hat Stufe kamera_kanten_guete mit Werkzeug kamera_kanten_guete.py ({karte.get('kamera_kanten_guete')})")
zeilen = {}
for k in ast.walk(baum):
    if isinstance(k, ast.Call) and isinstance(k.func, ast.Name) and k.func.id in ("lauf", "bauen") and len(k.args) >= 2 and isinstance(k.args[1], ast.Constant):
        zeilen.setdefault(k.args[1].value, []).append(k.lineno)
kg_z = min(zeilen.get("kamera_kanten_guete") or [10 ** 9])
bau_z = max(z for n, zz in zeilen.items() if re.match(r"^bauen", n) for z in zz)
pruef(bau_z < kg_z < min(zeilen.get("abweichungsfinder", [0])) and kg_z < min(zeilen.get("bestenliste_tor", [0])),
      f"A Lage: letzte Baustufe Z.{bau_z} < kamera_kanten_guete Z.{kg_z} < abweichungsfinder Z.{min(zeilen.get('abweichungsfinder', [0]))}, bestenliste_tor Z.{min(zeilen.get('bestenliste_tor', [0]))}")
blk = src[src.rfind("\n", 0, src.find('"kamera_kanten_guete"') - 3000):src.find('"kamera_kanten_guete"')]
pruef("not TEILLAUF" in blk and "not _TB" in blk and "RCPARK_KANTEN_GUETE" in blk and "kamera_kanten_guete.json" in blk,
      "A Stufe nur im vollen Lauf (not TEILLAUF/_TB), Schalter RCPARK_KANTEN_GUETE, Ausgabe audit/kamera_kanten_guete.json")
pruef("geraet_args" in blk, "A GPU-Buchung: Befehl der Stufe nimmt kamera_kanten_guete.geraet_args (RCPARK_GPU_MB)")

# ---------------------------------------------------------------- B) kurzkette
asrc = inspect.getsource(KK.auswerten)
pos = {n: asrc.find(n) for n in ("kanten_guete_kurz", "bestenliste_pruefung", "erfindung_pruefung", "finder_liste")}
pruef(hasattr(KK, "kanten_guete_kurz") and 0 <= pos["kanten_guete_kurz"] < min(v for k, v in pos.items() if k != "kanten_guete_kurz" and v >= 0),
      f"B auswerten: kanten_guete_kurz vor den Verbrauchern ({pos})")
if hasattr(KK, "kanten_guete_kurz"):
    for td in [temp_ordner("kkg_test_")]:
        R = os.path.join(td, "R"); Z = os.path.join(R, "modelle", "zz"); os.makedirs(os.path.join(Z, "audit")); os.makedirs(os.path.join(td, "aus"))
        stl = os.path.join(td, "m.stl"); open(stl, "w").write("solid a\nendsolid a\n"); sha = hashlib.sha1(open(stl, "rb").read()).hexdigest()[:16]
        ctx = dict(ziel="zz", R=R, repo=R, stl=stl, aus=os.path.join(td, "aus"), env={"RCPARK_JOB": "x", "RCPARK_GPU_MB": "2500"}, kanten_guete=True)
        kgj = os.path.join(Z, "audit", "kamera_kanten_guete.json")
        def schreibt(stl_sha, rc=0, zaehl=None):
            def f(cmd, aus):
                ziel_ = cmd[cmd.index("--aus") + 1]
                json.dump(dict(stl_sha1=stl_sha, n=3, zaehlung=zaehl or {"None|kanten_gut": 2, "gut|kanten_gut": 1}, kameras={}), open(ziel_, "w"))
                f.cmd = cmd; return rc
            return f
        f = schreibt(sha); r, info = KK.kanten_guete_kurz(ctx, lauf_fn=f)
        pruef(not r and info.get("gehoben") == 2 and "--stl" in f.cmd and stl in f.cmd and kgj in f.cmd and "--geraet" in f.cmd,
              f"B frische Datei -> ok, 2 gehoben, Befehl mit --stl/--aus/--geraet ({r}, {info.get('zeile')})")
        open(kgj, "w").write("{}"); r, info = KK.kanten_guete_kurz(ctx, lauf_fn=schreibt("ffff", 0))
        pruef(r and "KANTENBELEG NICHT GELAUFEN" in r[0] and not os.path.exists(kgj), f"B anderes STL -> ROT, Datei weg vom Leserpfad ({r[:1]})")
        r, info = KK.kanten_guete_kurz(ctx, lauf_fn=schreibt(sha, 3))
        pruef(r and "KANTENBELEG NICHT GELAUFEN" in r[0] and not os.path.exists(kgj), f"B rc 3 -> ROT ({r[:1]})")
        r, info = KK.kanten_guete_kurz(dict(ctx, kanten_guete=False), lauf_fn=schreibt(sha))
        pruef(not r and "AUS" in info.get("zeile", ""), f"B Schalter aus -> laute Zeile, kein Rot ({info.get('zeile')})")

# ---------------------------------------------------------------- C) GPU-Buchung
if hasattr(KKG, "geraet_args"):
    a1, z1 = KKG.geraet_args({"RCPARK_JOB": "j", "RCPARK_GPU_MB": "6000"})
    a2, z2 = KKG.geraet_args({"RCPARK_JOB": "j", "RCPARK_GPU_MB": "1000"})
    a3, z3 = KKG.geraet_args({"RCPARK_JOB": "j", "RCPARK_GPU_MB": "100"})
    a4, z4 = KKG.geraet_args({})
    def wert(a, k): return a[a.index(k) + 1] if k in a else None
    pruef(wert(a1, "--geraet") == "cuda" and int(wert(a1, "--vram_mb")) == KKG.VRAM_MB and int(wert(a1, "--prozesse_gpu")) == KKG.VRAM_MB // KKG.PROZ_MB,
          f"C Buchung 6000 -> cuda, VRAM {KKG.VRAM_MB}, {KKG.VRAM_MB // KKG.PROZ_MB} Prozesse ({a1})")
    pruef(wert(a2, "--geraet") == "cuda" and int(wert(a2, "--vram_mb")) == 1000 and int(wert(a2, "--prozesse_gpu")) == 1000 // KKG.PROZ_MB,
          f"C Buchung 1000 -> weniger Prozesse ({a2})")
    pruef(wert(a3, "--geraet") == "cpu" and "CPU" in z3, f"C Buchung 100 < {KKG.PROZ_MB} -> CPU, laut ({z3})")
    pruef(wert(a4, "--geraet") == "cuda" and int(wert(a4, "--vram_mb")) == KKG.VRAM_MB, f"C ausserhalb eines Jobs -> Budget VRAM_MB ({a4})")
else: pruef(False, "C kamera_kanten_guete.geraet_args fehlt (Stufe kennt die Kettenbuchung nicht)")
gb = [z for z in open(os.path.join(T, "gpu_budget.txt")) if z.startswith("kamera_kanten_guete.py ")]
pruef(gb and int(gb[0].split()[1]) == KKG.VRAM_MB, f"C gpu_budget.txt kamera_kanten_guete.py {gb[0].split()[1] if gb else '?'} = VRAM_MB {KKG.VRAM_MB}")
pruef("stl_sha1" in inspect.getsource(KKG.main), "C Ausgabe traegt stl_sha1 (Frische je STL)")

# ---------------------------------------------------------------- D) Stufenliste
S = dict(stufen={"bauplan_x": dict(code_stand_teile={"x.py": "1"}, werkzeuge=["x.py"])})
ja, nein = KK.neue_stufen(S, {"kamera_kanten_guete": dict(gruppe=None, werkzeuge=["kamera_kanten_guete.py"]),
                              "bauplan_y": dict(gruppe="bauplan", werkzeuge=["y.py"])}, T)
pruef("kamera_kanten_guete" not in ja and "kamera_kanten_guete" not in nein and "bauplan_y" in ja,
      f"D neue_stufen: Endstufe ohne Guard-Gruppe nicht gemeldet, neue bauplan-Stufe schon ({ja}, {nein})")

# ---------------------------------------------------------------- E) fester Fotosatz
if hasattr(KK, "finder_env"):
    for td in [temp_ordner("kkg_test_")]:
        repo = os.path.join(td, "repo"); os.makedirs(os.path.join(repo, "modelle", "zz", "bestand"))
        ctx = dict(ziel="zz", repo=repo, env={"X": "1", "RCPARK_KANTEN_GUETE": "1"})
        e0 = KK.finder_env(ctx)
        bf = os.path.join(repo, "modelle", "zz", "bestand", "kamera_kanten_guete.json"); json.dump({}, open(bf, "w")); e1 = KK.finder_env(ctx)
        pruef(e0.get("RCPARK_KANTEN_GUETE") == "0" and e1.get("RCPARK_KANTEN_GUETE") == bf and e0.get("X") == "1",
              f"E Finder der Kurzkette: ohne eingefrorenen Beleg '0', mit bestand-Datei diese ({e0.get('RCPARK_KANTEN_GUETE')}, {e1.get('RCPARK_KANTEN_GUETE')})")
else: pruef(False, "E kurzkette.finder_env fehlt (Finder der Kurzkette nimmt den Kantenbeleg des Laufs -> fester Fotosatz haengt am STL)")
for td in [temp_ordner("kkg_test_")]:
    repo = os.path.join(td, "repo"); os.makedirs(os.path.join(repo, "modelle", "zz", "bestand")); R = os.path.join(td, "R"); os.makedirs(os.path.join(R, "modelle", "zz"))
    fs = os.path.join(repo, "modelle", "zz", "bestand", "finder_fotosatz.json"); json.dump(dict(kamera_liste=["a", "b", "c"]), open(fs, "w"))
    stl = os.path.join(td, "m.stl"); open(stl, "w").write("solid a\nendsolid a\n"); sha = hashlib.sha1(open(stl, "rb").read()).hexdigest()[:16]
    os.makedirs(os.path.join(td, "aus"))
    def finder(liste):
        def f(cmd, aus):
            os.makedirs(os.path.join(aus, "liste"), exist_ok=True)
            json.dump(dict(stl_sha1=sha, kamera_liste=liste, befunde=[], finder_version="v"), open(os.path.join(aus, "liste", "abweichungen.json"), "w")); return 0
        return f
    ctx = dict(ziel="zz", repo=repo, R=R, stl=stl, aus=os.path.join(td, "aus"), env={})
    r, info = KK.finder_liste(ctx, lauf_fn=finder(["a", "c"]))
    pruef(any("FINDER-FOTOSATZ UNVOLLSTAENDIG" in x for x in r), f"E Satz 3, gewaehlt 2 -> ROT ({r[:1]})")
    r, info = KK.finder_liste(ctx, lauf_fn=finder(["a", "b", "c"]))
    pruef(not r, f"E Satz vollstaendig -> kein Rot ({r[:1]})")

# ---------------------------------------------------------------- F) Messgeraet
import fotokanten_tor as FK
pruef("beleg" in inspect.getsource(FK.kameras_waehlen) and "kantenbeleg_kameras" in open(os.path.join(T, "abweichungsfinder.py")).read(),
      "F kameras_waehlen markiert beleg='kanten', Finder schreibt kantenbeleg_kameras")
d0 = dict(befunde=[dict(art="fehlt_kante", schwere=1.0, mitte=[0, 0, 0])], finder_version="v", rest_je_foto={"a": dict(rest_m=0.1)}, kamera_liste=["a"])
d1 = dict(d0, befunde=d0["befunde"] + [dict(art="fehlt_kante", schwere=3.0, mitte=[5, 0, 0])], kamera_liste=["a", "h1"], kantenbeleg_kameras=["h1"])
b0, b1 = AB.bilanz(d0), AB.bilanz(d1)
U = AB.urteil(b0, b1, satz=["a"], band=dict(summe_schwere=0.5, rest_mittel_m=0.01))
pruef(U["urteil"] != "schlechter" and U.get("schwere") is None and "KANTENBELEG" in U["text"],
      f"F anderer Kantenbeleg-Satz: Schwere +3 ungepaart -> kein 'schlechter' ({U['urteil']}, {U['text'][:140]})")
U2 = AB.urteil(b0, AB.bilanz(dict(d1, kantenbeleg_kameras=[], kamera_liste=["a"])), satz=["a"], band=dict(summe_schwere=0.5, rest_mittel_m=0.01))
pruef(U2["urteil"] == "schlechter", f"F Gegenprobe gleicher (leerer) Kantenbeleg-Satz, Schwere +3 -> weiter 'schlechter' ({U2['urteil']})")
alt = {k: v for k, v in b0.items() if k != "kantenbeleg"}
U3 = AB.urteil(alt, AB.bilanz(dict(d1, kantenbeleg_kameras=[], kamera_liste=["a"])), satz=["a"], band=dict(summe_schwere=0.5, rest_mittel_m=0.01))
pruef(U3["urteil"] == "schlechter", f"F alter Verlaufseintrag ohne Feld = kein Kantenbeleg -> unveraendert ({U3['urteil']})")

# F2) echter Fall M1d (vergleich.py): mit 117 Kantenbeleg-Kameras faellt die Render-Nahsicht-Zulassung (Abdeckungsluecke) fuer 53 alte Satzfotos weg
#     -> 'SATZFOTO FEHLT 53' mit Kappen-Strafe = 'schlechter' ohne Modellaenderung. Bei Kantenbeleg-Wechsel zaehlt der Satz nur auf den gemeinsamen Fotos (laut).
d2 = dict(d0, rest_je_foto={"a": dict(rest_m=0.1), "b": dict(rest_m=0.2)}, kamera_liste=["a", "b"])
d3 = dict(d0, rest_je_foto={"a": dict(rest_m=0.1), "h1": dict(rest_m=0.3)}, kamera_liste=["a", "h1"], kantenbeleg_kameras=["h1"])
U4 = AB.urteil(AB.bilanz(d2), AB.bilanz(d3), satz=["a", "b"], band=dict(summe_schwere=0.5, rest_mittel_m=0.01))
pruef(U4["urteil"] != "schlechter" and "GEMEINSAM" in U4["text"], f"F2 Kantenbeleg-Wechsel + Satzfoto fehlt -> Satz auf gemeinsame Fotos, kein 'schlechter' ({U4['urteil']}, {U4['text'][-160:]})")
U5 = AB.urteil(AB.bilanz(d2), AB.bilanz(dict(d3, kantenbeleg_kameras=[])), satz=["a", "b"], band=dict(summe_schwere=0.5, rest_mittel_m=0.01))
pruef(U5["urteil"] == "schlechter" and "SATZFOTO FEHLT" in U5["text"], f"F2 Gegenprobe gleicher Kantenbeleg, Satzfoto fehlt -> weiter Strafe/'schlechter' ({U5['urteil']})")

# ---------------------------------------------------------------- echt: Nullbeweis mit echten K-Dateien (nur Lesen, CPU)
if "--echt" in sys.argv:
    K = sys.argv[sys.argv.index("--echt") + 1] if len(sys.argv) > sys.argv.index("--echt") + 1 else \
        "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261210_113528"
    kg = os.environ.get("KG_DATEI", "/media/oem/rcdaten/tmp/m1d_finder/kanten_guete.json")
    objp = os.path.join(K, "repo", "modelle", "schwabentor-1122", "objekt.json"); obj = json.load(open(objp)); root = os.path.join(K, "repo")
    def wahl(v):
        os.environ["RCPARK_KANTEN_GUETE"] = v
        with contextlib.redirect_stdout(io.StringIO()): L, n = FK.kameras_waehlen(objp, obj, root, 100000, None)
        return [c["nr"] for c in L], sum(1 for c in L if c.get("beleg") == "kanten")
    os.environ["RCPARK_EINGABE_ZAEHLUNG"] = os.path.join(temp_ordner("kkg_echt_"), "eingabe_zaehlung.json")   # nie in den Laufordner schreiben
    l0, g0 = wahl("0"); l1, g1 = wahl(kg); fs = json.load(open(os.path.join(ROOT, "modelle", "schwabentor-1122", "bestand", "finder_fotosatz.json")))["kamera_liste"]
    pruef(g0 == 0 and set(l0) <= set(l1) and len(l1) - len(l0) == g1, f"echt: ohne Beleg {len(l0)}, mit Beleg {len(l1)} (+{g1} per Kantenbeleg), alte Auswahl Teilmenge")
    pruef(set(fs) <= set(l0) and set(fs) <= set(l1), f"echt: fester Fotosatz {len(fs)} in beiden Auswahlen ganz enthalten (Kurzketten-Satz bitgleich)")

print(f"\n{'ALLE OK' if not fehler else str(len(fehler)) + ' FEHLER'} (test_kette_kanten_guete)")
sys.exit(1 if fehler else 0)
