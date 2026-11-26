#!/usr/bin/env python3
"""Test TAUSCHTEST-TOR (tools/tauschtest.py) + Ausladungs-Tauschtest (tools/ebenen_masse.py) + GUT-GEGEN-SCHLECHT-DIFF (tools/bestand_tor.py bestand_diff), 25.11.2026.
Anlass: modelle/ERKENNTNISSE.md 25.11. 'Zirkulaere Messung dreimal an einem Tag' und 'Dokumentierte Ursache war falsch'. Nur synthetische Werte (keine Objektwerte), CPU.
  1. gegenprobe(): gleich -> gruen; Eingabe-Variante der Hauptmessung daneben -> ROT; Vergleichsvariante daneben -> Warnung; Hauptwert/Gegenprobe fehlt -> NICHT GEMESSEN.
  2. ebenen_masse Ende-zu-Ende: Front klar vor der Schwelle -> Tauschtest gruen, Ausladung unveraendert; ROTE PROBE Median-ueber-Schwelle (dichter Saum knapp ueber
     der Schwelle, Front dahinter) -> Schwellen-Gegenprobe springt -> rot; Toleranz aus Fotohaelften (ref gerade/ungerade).
  3. Tor tauschtest.pruefen: Register, Stufe lief + Block fehlt (alter Stand) -> NICHT GEMESSEN = rot, rc 5, Zeile 'TAUSCHTEST ROT'; Pflichtausgabe ohne_tauschtest
     (bauplan_linien mit Beleg); achse_tor 'warnung' mit Verdecker 'stl' -> rot; hand_vergleich ohne belegten Bezug -> ohne_tauschtest; Belege nennen existierende Dateien.
  4. merge_sperre.sh: tauschtest.json / bestand_diff.json mit 'rot' -> Exit 1, ohne -> 0.
  5. bestand_diff: Nullkontrolle -> 'schlechter als Bestand: nichts'; ROTE PROBE: Kameras hinter der Ebene 52/104 gegen 30/80 (Zahl > 1,5x), Frontpunkte < Haelfte,
     Konsolen 5 statt 6, Kasten-z-Sprung, Bestwert ohne Messung -> NICHT GEMESSEN; kameras_je_ebene rechnet 'hinter' aus Kamerazentren und Ebene.
  6. gesamtkette.py haengt Stufen 'bestand_diff' und 'tauschtest' ein (NICHT GEMESSEN = rote Notiz)."""
import os, sys, json, io, contextlib, subprocess
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); sys.path.insert(0, HIER)
import tauschtest as TT, bestand_tor as BT
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

td = temp_ordner("test_tauschtest_")
# ---------------------------------------------------------------- 1. generische Gegenprobe
e = TT.gegenprobe("s", "g", 1.00, {"ohne_vormodell": dict(wert=1.02, prueft_primaer=True)}, streuung=0.01)
pruef(e["status"] == "gruen" and abs(e["toleranz"] - 0.05) < 1e-9, f"1. gleich innerhalb max(5 cm, 3 x Streuung) -> gruen ({e['status']}, Toleranz {e['toleranz']})")
e = TT.gegenprobe("s", "g", 1.00, {"ohne_vormodell": dict(wert=1.20, prueft_primaer=True, art="vormodell")}, streuung=0.01)
pruef(e["status"] == "rot" and "haengt an dieser Eingabe" in e["gruende"][0], f"1. ROT: Hauptmessung folgt der getauschten Eingabe ({e['gruende']})")
e = TT.gegenprobe("s", "g", 1.00, {"alter_weg": dict(wert=1.20, prueft_primaer=False)}, streuung=0.01)
pruef(e["status"] == "warnung", f"1. Vergleichsvariante daneben -> Warnung ({e['status']})")
e = TT.gegenprobe("s", "g", 1.00, {"ohne_vormodell": dict(wert=1.10, prueft_primaer=True)}, streuung=0.05)
pruef(e["status"] == "gruen", f"1. Toleranz waechst mit der Fotohaelften-Streuung (3 x 0,05 = 0,15) -> gruen ({e['status']})")
pruef(TT.gegenprobe("s", "g", None, {"x": 1.0})["status"] == "NICHT GEMESSEN" and TT.gegenprobe("s", "g", 1.0, {})["status"] == "NICHT GEMESSEN"
      and TT.gegenprobe("s", "g", 1.0, {"v": dict(wert=None, prueft_primaer=True)})["status"] == "NICHT GEMESSEN", "1. Hauptwert / jede Gegenprobe fehlt -> NICHT GEMESSEN")
pruef(abs(TT.haelften_streuung(1.0, 1.1) - 0.05) < 1e-9 and TT.haelften_streuung(None, 1) is None, "1. Fotohaelften-Streuung |a-b|/2")

# ---------------------------------------------------------------- 2. ebenen_masse Ende-zu-Ende (synthetische Vorbau-Ebene)
def vorbau(od, ed, front_w, saum=None, seed=1):
    """Vorbau-Ebene u -4..4, z 8..12; Front bei w = front_w (Kanten Unter-/Oberkante + Konsolen), optional dichter Saum (w, n) knapp vor der Wand. ref = 40 Fotos."""
    rng = np.random.default_rng(seed); P = []
    for zk in (9.0, 10.5):
        u = rng.uniform(-3.8, 3.8, 3000); P.append(np.c_[u, np.full(3000, front_w), np.full(3000, zk)])
    for uc in np.linspace(-3.5, 3.5, 6):
        u = rng.uniform(uc - 0.15, uc + 0.15, 300); P.append(np.c_[u, np.full(300, front_w), np.full(300, 8.8)])
    if saum: P.append(np.c_[rng.uniform(-3.8, 3.8, saum[1]), np.full(saum[1], saum[0]), rng.uniform(8.2, 11.8, saum[1])])
    P = np.vstack(P); P[:, 1] += rng.normal(0, 0.04, len(P)); P[:, 2] += rng.normal(0, 0.01, len(P))
    X = np.c_[P[:, 0], P[:, 1], P[:, 2]]          # Ebene: o = 0, d = x, n = y -> u = x, w = y
    os.makedirs(os.path.join(ed, "vb"), exist_ok=True); sw = os.path.join(ed, "vb", "sweep.npz")
    np.savez(sw, P=X.astype(np.float32), s=np.ones(len(X)), ref=rng.integers(0, 40, len(X)), fotos=np.array([f"f{i}.jpg" for i in range(40)]))
    json.dump(dict(ebenen=[dict(id="f00_vb0", art="vorbau", fassade="f00", o=[0, 0], d=[1, 0], n=[0, 1], w=front_w, w_wand=0.0, zone=[-4, 4, 8, 12], band=0.8, punkte=len(X), sweep=sw)]),
              open(os.path.join(ed, "ebenen.json"), "w"))
    os.makedirs(os.path.join(od, "audit"), exist_ok=True); json.dump({}, open(os.path.join(od, "objekt.json"), "w"))
    json.dump(dict(fassaden=[dict(nr=0, gruppen=[dict(koerper=dict(u0=-4, u1=4, z0=8.5, z1=11), z1=12)])]), open(os.path.join(od, "audit", "vorbauten_auto.json"), "w"))

def em_lauf(od, ed):
    r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(HIER, "ebenen_masse.py"), os.path.join(od, "objekt.json"), ed], capture_output=True, text=True,
                       env=dict(os.environ, OMP_NUM_THREADS="4"))
    try: return r.returncode, json.load(open(os.path.join(od, "audit", "ebenen_masse.json"))), r.stdout + r.stderr
    except Exception: return r.returncode, {}, r.stdout + r.stderr

od_g, ed_g = os.path.join(td, "gut", "modelle", "o"), os.path.join(td, "gut", "ebenen"); vorbau(od_g, ed_g, 1.2)
rc, J, txt = em_lauf(od_g, ed_g); T = ((J.get("f00_vb0") or {}).get("tauschtest") or {}).get("ausladung") or {}
pruef(T.get("status") == "gruen" and abs((J.get("f00_vb0") or {}).get("ausladung", 0) - 1.2) < 0.05 and T.get("haelften"),
      f"2. Front klar vor der Schwelle: Ausladung {(J.get('f00_vb0') or {}).get('ausladung')}, Tauschtest {T.get('status')}, Haelften {T.get('haelften')}" + ("" if T else " | " + txt[-400:]))
od_r, ed_r = os.path.join(td, "rot", "modelle", "o"), os.path.join(td, "rot", "ebenen"); vorbau(od_r, ed_r, 1.2, saum=(0.47, 30000))
rc, J, txt = em_lauf(od_r, ed_r); T = ((J.get("f00_vb0") or {}).get("tauschtest") or {}).get("ausladung") or {}
gh = ((T.get("gegenproben") or {}).get("schwelle_hoch") or {}).get("wert")
pruef(T.get("status") == "rot" and (J.get("f00_vb0") or {}).get("ausladung", 9) < 0.6 and gh is not None and gh > 1.0,
      f"2. ROTE PROBE Median-ueber-Schwelle: Ausladung {(J.get('f00_vb0') or {}).get('ausladung')} (Saum), Schwelle +0,2 -> {gh} -> {T.get('status')}")

# ---------------------------------------------------------------- 3. Tor
def bericht_mit(*stufen): return dict(schritte=[dict(stufe=s_, ok=True) for s_ in stufen])
od3 = os.path.join(td, "tor", "modelle", "o"); os.makedirs(os.path.join(od3, "audit"))
json.dump({"f00_vb0": dict(ausladung=1.2, punkte_front=5000)}, open(os.path.join(od3, "audit", "ebenen_masse.json"), "w"))       # alter Stand: ohne Block
json.dump(dict(haufen=[dict(id="r0", umriss=dict(x=0, y=0, r=1.6, verdecker="stl", achse_tor=dict(status="warnung", warnungen=["Verdecker 'ohne': r +0,19"], toleranz=0.05, gegenproben={})))]),
          open(os.path.join(od3, "audit", "koerper_auto.json"), "w"))
json.dump(dict(hoehenbezug_m=0.41, passt=5, gesamt=11), open(os.path.join(od3, "audit", "hand_vergleich.json"), "w"))
R = TT.pruefen(od3, bericht_mit("bauplan_ebenen_masse", "bauplan_rund_umriss", "hand_vergleich", "bauplan_linien", "bauplan_hoehen"))
st = {(e_["stufe"], e_.get("groesse")): e_["status"] for e_ in R["stufen"]}
pruef(st.get(("bauplan_ebenen_masse", "f00_vb0:ausladung")) == "NICHT GEMESSEN" and any(r_.startswith("bauplan_ebenen_masse/") for r_ in R["rot"]),
      f"3. ROTE PROBE alter Stand (Ausladung ohne Tauschtest-Block) -> NICHT GEMESSEN = rot ({st.get(('bauplan_ebenen_masse', 'f00_vb0:ausladung'))})")
pruef(st.get(("bauplan_hoehen", "*")) == "NICHT GEMESSEN", "3. Stufe lief, Ausgabe fehlt -> NICHT GEMESSEN (nicht still)")
pruef(st.get(("bauplan_rund_umriss", "r0:achse")) == "rot", f"3. Achse mit Verdecker 'stl' (Vormodell) + Gegenprobe daneben -> rot ({st.get(('bauplan_rund_umriss', 'r0:achse'))})")
oh = {o_["stufe"]: o_ for o_ in R["ohne_tauschtest"]}
pruef("bauplan_linien" in oh and ":" in oh["bauplan_linien"]["beleg"] and "hand_vergleich" in oh and "fassaden_kette" in oh,
      f"3. Pflichtausgabe ohne_tauschtest mit Beleg ({sorted(oh)})")
belege = [b_.strip().split(":")[0].split(" ")[0] for st_ in TT.MESS_STUFEN for b_ in st_["beleg"].replace(";", ",").split(",") if b_.strip().startswith(("tools/", "gesamtkette"))]
fehlt = [b_ for b_ in belege if not os.path.exists(os.path.join(R0, b_ if b_.startswith("tools/") else "tools/" + b_))]
pruef(not fehlt, f"3. Belege nennen existierende Dateien ({len(belege)} geprueft, fehlend {fehlt})")
os.makedirs(os.path.join(od3, "..", "..", "x"), exist_ok=True)
out = io.StringIO()
bj = os.path.join(td, "bericht.json"); json.dump(bericht_mit("bauplan_ebenen_masse"), open(bj, "w"))
with contextlib.redirect_stdout(out): rc = TT.main([os.path.join(od3, "objekt.json"), "--bericht", bj])
pruef(rc == TT.RC_ROT and "TAUSCHTEST ROT: bauplan_ebenen_masse/" in out.getvalue() and "OHNE TAUSCHTEST:" in out.getvalue() and os.path.exists(os.path.join(od3, "audit", "tauschtest.json")),
      f"3. CLI: rc {rc} (Soll 5), Zeilen TAUSCHTEST ROT + OHNE TAUSCHTEST, audit/tauschtest.json")
json.dump({"f00_vb0": dict(ausladung=1.2, tauschtest=dict(ausladung=TT.gegenprobe("bauplan_ebenen_masse", "f00_vb0:ausladung", 1.2, {"schwelle_hoch": dict(wert=1.21)})))},
          open(os.path.join(od3, "audit", "ebenen_masse.json"), "w"))
with contextlib.redirect_stdout(io.StringIO()): rc = TT.main([os.path.join(od3, "objekt.json"), "--bericht", bj])
pruef(rc == 0 and not json.load(open(os.path.join(od3, "audit", "tauschtest.json")))["rot"], f"3. Nullkontrolle: Block gruen -> rc {rc} (Soll 0)")
json.dump(dict(hoehenbezug_m=0.41, hoehenbezug_belegt=dict(wert_m=0.14, unsicherheit_m=0.01)), open(os.path.join(od3, "audit", "hand_vergleich.json"), "w"))
R = TT.pruefen(od3, bericht_mit("hand_vergleich")); hv = [e_ for e_ in R["stufen"] if e_["stufe"] == "hand_vergleich"]
pruef(hv and hv[0]["status"] == "warnung" and "hand_vergleich" not in {o_["stufe"] for o_ in R["ohne_tauschtest"]},
      f"3. hand_vergleich mit belegtem Bezug: statistischer Median +0,41 gegen belegt +0,14 -> Warnung ({hv[0]['status'] if hv else None})")

# ---------------------------------------------------------------- 4. merge_sperre
w4 = os.path.join(td, "ms"); os.makedirs(os.path.join(w4, "o1", "audit"))
json.dump(dict(zeit="t", rot=["bauplan_hoehen/+x:z13: folgt dem Vormodell"]), open(os.path.join(w4, "o1", "audit", "tauschtest.json"), "w"))
ms = lambda: subprocess.run(["bash", os.path.join(HIER, "merge_sperre.sh"), "o1"], capture_output=True, text=True, env=dict(os.environ, RCPARK_MERGE_SPERRE_WURZEL=w4))
r = ms(); pruef(r.returncode == 1 and "MERGE GESPERRT" in r.stdout and "tauschtest.json" in r.stdout, f"4. merge_sperre: Tauschtest rot -> Exit {r.returncode} (Soll 1)")
json.dump(dict(zeit="t", rot=[]), open(os.path.join(w4, "o1", "audit", "tauschtest.json"), "w"))
json.dump(dict(zeit="t", rot=["EINGANG f00_vb0:kameras_hinter 30->52"]), open(os.path.join(w4, "o1", "audit", "bestand_diff.json"), "w"))
r = ms(); pruef(r.returncode == 1 and "bestand_diff.json" in r.stdout, f"4. merge_sperre: Bestand-Diff rot -> Exit {r.returncode} (Soll 1)")
json.dump(dict(zeit="t", rot=[]), open(os.path.join(w4, "o1", "audit", "bestand_diff.json"), "w"))
r = ms(); pruef(r.returncode == 0, f"4. merge_sperre: beide ohne Rot -> Exit {r.returncode} (Soll 0)")

# ---------------------------------------------------------------- 5. bestand_diff
d5 = os.path.join(td, "daten5"); os.makedirs(os.path.join(d5, "kanten")); rng = np.random.default_rng(7)
def satz(n, n_hinter, name):
    """n Kameras, n_hinter davon mit Zentrum hinter der Ebene (w < 1,0), Ebene o = 0, n = y, w = 1,0; ref = Punkte je Kamera."""
    K = {}; fo = []
    for i in range(n):
        f = f"{name}_{i}.jpg"; fo.append(f); K[f] = dict(C=[float(rng.uniform(-10, 10)), (0.2 if i < n_hinter else 15.0), 5.0])
    sw = os.path.join(d5, name + ".npz"); np.savez(sw, P=np.zeros((10 * n, 3), np.float32), ref=np.repeat(np.arange(n), 10), fotos=np.array(fo))
    return K, dict(id="f00_vb0", art="vorbau", o=[0, 0], d=[1, 0], n=[0, 1], w=1.0, zone=[-4, 4, 8, 12], punkte=10 * n, sweep=sw)
K1, e1 = satz(80, 30, "gut"); K2, e2 = satz(104, 52, "schlecht")
json.dump({**K1, **K2}, open(os.path.join(d5, "kanten", "kam.json"), "w"))
ej1, ej2 = os.path.join(d5, "e1.json"), os.path.join(d5, "e2.json"); json.dump(dict(ebenen=[e1]), open(ej1, "w")); json.dump(dict(ebenen=[e2]), open(ej2, "w"))
z1, h1, i1 = BT.kameras_je_ebene(ej1, d5); z2, h2, i2 = BT.kameras_je_ebene(ej2, d5)
pruef(h1.get("f00_vb0:kameras_hinter") == 30 and h2.get("f00_vb0:kameras_hinter") == 52 and i2.get("f00_vb0:kameras") == 104 and z1.get("f00_vb0:refs_mit_punkten") == 80,
      f"5. kameras_je_ebene: hinter {h1.get('f00_vb0:kameras_hinter')}/{i1.get('f00_vb0:kameras')} und {h2.get('f00_vb0:kameras_hinter')}/{i2.get('f00_vb0:kameras')}")
ma = dict(ausladung=1.2, punkte_front=40000, kasten=dict(z_unten=10.0, z_oben=11.3, breite=8.0), konsolen=dict(anzahl=6, z_unten=9.8), streben=dict(z_fuss=8.4, punkte_zwischen=5000),
          tauschtest=dict(ausladung=dict(toleranz=0.05)))
def ev(od_, masse, ej):
    os.makedirs(os.path.join(od_, "audit"), exist_ok=True); json.dump({"f00_vb0": masse}, open(os.path.join(od_, "audit", "ebenen_masse.json"), "w")); return BT.eingang_voll(od_, ej, d5)
EV1 = ev(os.path.join(td, "o5a"), ma, ej1); Bb = BT.bestwerte_fortschreiben({}, EV1, masse_auch=True)
D0 = BT.bestand_diff(Bb, EV1)
pruef(not D0["schlechter"] and not D0["rot"], f"5. Nullkontrolle gleicher Stand -> 'schlechter als Bestand: nichts' ({D0['schlechter']})")
mb = json.loads(json.dumps(ma)); mb.update(punkte_front=14000); mb["konsolen"]["anzahl"] = 5; mb["kasten"]["z_unten"] = 10.5; mb["kasten"].pop("breite")
EV2 = ev(os.path.join(td, "o5b"), mb, ej2); D1 = BT.bestand_diff(Bb, EV2); w_ = " | ".join(D1["schlechter"])
pruef("52 statt 30 Kameras hinter der Ebene" in w_ and "punkte_front 40000 -> 14000" in w_ and "konsolen 6 -> 5" in w_ and "kasten_z_unten 10.0 -> 10.5" in w_ and "breite nicht gemessen" in w_,
      f"5. ROTE PROBE Galerie gut gegen schlecht: {w_}")
pruef(D1["diff"]["f00_vb0:hinter_anteil"]["urteil"] != "schlechter" and D1["diff"]["f00_vb0:kameras_hinter"]["urteil"] == "schlechter",
      f"5. Anteil 0,50 gegen 0,375 (1,33x) bleibt unter 1,5x, die ZAHL 52 gegen 30 (1,73x) ist rot ({D1['diff']['f00_vb0:hinter_anteil']['urteil']})")
pruef(any(r_.startswith("EINGANG f00_vb0:breite NICHT GEMESSEN") for r_ in D1["rot"]), "5. Bestmass ohne Messung -> EINGANG ... NICHT GEMESSEN (rot)")
B3 = BT.bestwerte_fortschreiben(json.loads(json.dumps(Bb)), EV2)
pruef(B3["eingang"]["f00_vb0:punkte_front"] == 40000 and B3["eingang_min"]["f00_vb0:kameras_hinter"] == 30 and B3["eingang_masse"]["werte"]["f00_vb0:konsolen"] == 6,
      "5. Bestwerte: Zaehlwert Maximum, Kameras hinter Minimum, Masse nur beim Fortschreiben (Rueckfall verdeckt nichts)")
dp = os.path.join(td, "bestand_diff.json")
with contextlib.redirect_stdout(io.StringIO()) as o_: BT.diff_schreiben(dp, D1)
pruef(json.load(open(dp))["zeile"].startswith("schlechter als Bestand: ") and "52 statt 30" in o_.getvalue(), "5. audit/bestand_diff.json + Worte-Zeile")

# ---------------------------------------------------------------- 6. Einhaengung in der Kette
g = open(os.path.join(HIER, "gesamtkette.py")).read()
pruef('lauf(B, "tauschtest"' in g and '"tauschtest_ergebnis", False, fehler=f"TAUSCHTEST NICHT GEMESSEN' in g and 'lauf(B, "bestand_diff"' in g and "BESTAND-DIFF NICHT GEMESSEN" in g,
      "6. gesamtkette: Stufen bestand_diff + tauschtest eingehaengt, fehlende Ausgabe = rote Notiz")
print("test_tauschtest: " + ("ok" if not FEHLER else f"{len(FEHLER)} FEHLER")); sys.exit(1 if FEHLER else 0)
