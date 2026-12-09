#!/usr/bin/env python3
"""test_kurzkette_lot_kopie.py - Kurzkette darf die Stufe lot_korrektur (Gruppe tore) rechnen, aber NUR auf einer KOPIE des sfm-Ordners (09.12.2026, KET147/KET144).

Anlass: int1209e (main + Zweig worktree-agent-aa603ca43c47e900e) 'kurzkette.py ableiten --stufen lot_korrektur' -> 'VERWEIGERT: Stufe lot_korrektur liegt in
Gruppe tore (nicht teilbar)'. Die Lotkorrektur war darum nicht per Kurzkette pruefbar. Gefahr beim blossen Freischalten: lot_korrektur dreht die dichte Wolke
IN PLACE (sfm/punkte_modell_<ziel>.npy, Sicherung .vor_lot.npy); in der Teilbau-Kopie ist modelle/<ziel>/sfm nur VERKNUEPFT (OBJ_VERKNUEPFT, TOR55) und zeigt auf
den geteilten Speicher /media/oem/rcdaten/rc-park_modelle_sfm/<ziel>/sfm (419 MB, auch Symlink im Hauptordner) -> die Kurzkette haette die Wolke des vollen
Laufs gedreht. Regel: nicht Gruppe tore pauschal teilbar, nur Ausnahmen aus BS.TEIL_AUSNAHMEN mit Kopie-Pflicht; fehlt die Kopie = SPERRE, kein Rueckfall.
  1. ROTE PROBE planen(kurz=['lot_korrektur']) verweigert nicht; Plan: ab 'tore', gruppen_extra ['tore'], kopie_pflicht ['sfm'], Begleit-Tore als Muster,
     alle teilbaren Stufen des Standes laufen frisch (Rahmen neu), nicht teilbare (fassaden) als NICHT GEPRUEFT.
  2. GEGENPROBE: andere tore-Stufe (neu_fusionieren) bleibt VERWEIGERT; Familien-Teilbau (kurz=None) kennt keine Ausnahme; Kurzkette ohne lot_korrektur
     hat keine Kopie-Pflicht und kein ab 'tore'.
  3. LAUFZEIT: ueberlagerung(kopie=('sfm',)) kopiert sfm in den Ausgabeordner; das ECHTE tools/ausrichtung_lot_korrigieren.py dreht die Wolke der Kopie;
     Hash des geteilten Speichers vor/nach GLEICH, Kopie geaendert, .vor_lot.npy nur in der Kopie.
  4. SPERRE: Kopie fehlt (sfm verknuepft) -> kopie_sperre meldet, plan_laden (gesamtkette --teilbau) bricht ab; innere Verknuepfung nach aussen ebenfalls.
  5. Quelltext: kurzkette.lauf reicht kopie_pflicht an ueberlagerung + prueft die Sperre; gesamtkette laesst im Teilbau Gruppe tore nur per gruppen_extra zu
     und ueberspringt dort die Tore, die ins verknuepfte pipe schreiben (seiten_blick/brennweite/verbund), sowie den Loesungskreislauf.
  6. echter Fall (wenn Stand auf dem Rechner): stufen_ableiten(neuester Stand, --stufen lot_korrektur) verweigert nicht, Kopie-Pflicht sfm.
CPU, synthetisch, < 10 s; rechnet keine Kette."""
import os, sys, json, hashlib, subprocess, re
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"
os.environ.pop("RCPARK_TEILBAU", None)
from pfade import temp_ordner
import numpy as np
import bauteil_schleife as BS

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


def sha(p):
    h = hashlib.sha1()
    for d, _, fs in sorted(os.walk(p)):
        for f in sorted(fs): h.update(f.encode()); h.update(open(os.path.join(d, f), "rb").read())
    return h.hexdigest()


GK = '''
def main():
    def tore(tag):
        lauf(B, f"tor_lot{tag}", [PY, "-I", "tools/lot_werk.py", ZR], log)
        lauf(B, f"tor_grundriss{tag}", [PY, "-I", "tools/grund_werk.py", ZR], log)
    if dran("tore"):
        erg = tore("")
        lauf(B, "lot_korrektur", [PY, "-I", "tools/ausrichtung_lot_korrigieren.py", AU], log)
        lauf(B, "neu_fusionieren", [PYC, "-I", "tools/fus_werk.py", ZR], log)
    if dran("kanten"):
        lauf(B, "kanten", [PY, "-I", "tools/kanten_werk.py", ZR], log)
    if dran("fototor"):
        lauf(B, "fototor_kameras", [PY, "-I", "tools/kam_werk.py", ZR], log)
    if dran("fassaden"):
        lauf(B, "fassaden_kette", [PY, "-I", "tools/fass_werk.py", ZR], log)
    if dran("bauplan"):
        lauf(B, "bauplan_a", [PY, "-I", "tools/a_werk.py", ZR], log)
        bauen(B, "bauen_mit_bauplan", z, log)
        lauf(B, "bauplan_hoehen", [PY, "-I", "tools/hoehen_werk.py", ZR], log)
'''
STUFEN = [("kanten", "kanten", "kanten_werk.py"), ("fototor_kameras", "fototor", "kam_werk.py"), ("fassaden_kette", "fassaden", "fass_werk.py"),
          ("bauplan_a", "bauplan", "a_werk.py"), ("bauen_mit_bauplan", "bauplan", "bauen_abnehmen.sh"), ("bauplan_hoehen", "bauplan", "hoehen_werk.py")]
ZIEL = "lk_probe"


def stand_bauen(td):
    """Stand wie stand_20261207_103053: keine tore-Stufen im Stand, modelle/<ziel>/sfm = Verknuepfung auf einen GETEILTEN Speicher ausserhalb."""
    code = os.path.join(td, "code"); os.makedirs(code)
    open(os.path.join(code, "gesamtkette.py"), "w").write(GK)
    for w in ["lot_werk.py", "grund_werk.py", "ausrichtung_lot_korrigieren.py", "fus_werk.py"] + [w for _, _, w in STUFEN]:
        open(os.path.join(code, w), "w").write(f"# {w}\nprint(1)\n")
    geteilt = os.path.join(td, "rcdaten_sfm", ZIEL, "sfm"); os.makedirs(geteilt)
    rng = np.random.default_rng(1); np.save(os.path.join(geteilt, f"punkte_modell_{ZIEL}.npy"), rng.normal(size=(500, 6)).astype(np.float32))
    np.save(os.path.join(geteilt, f"punkte_farben_{ZIEL}.npy"), rng.integers(0, 255, size=(500, 3)).astype(np.uint8))
    sd = os.path.join(td, "w", ZIEL, "stand_x"); R = os.path.join(sd, "repo"); Z = os.path.join(R, "modelle", ZIEL); D = os.path.join(sd, "daten")
    os.makedirs(os.path.join(Z, "audit")); os.makedirs(os.path.join(Z, "messprotokoll")); os.makedirs(os.path.join(R, "modelle", "stl")); os.makedirs(os.path.join(D, "fassade"))
    os.symlink(geteilt, os.path.join(Z, "sfm"))
    json.dump(dict(name=ZIEL, stl=f"modelle/stl/{ZIEL}_1-87.stl"), open(os.path.join(Z, "objekt.json"), "w"))
    json.dump(dict(transformation=dict(s=1.0, rvec=[0, 0, 0], t=[0, 0, 0]), kameras={"a.jpg": dict(R=np.eye(3).tolist(), t=[0, 0, 5], standort=[0, 0, -5])}),
              open(os.path.join(Z, "messprotokoll", f"SFM-AUSRICHTUNG-{ZIEL}.json"), "w"))
    open(os.path.join(R, "modelle", "stl", f"{ZIEL}_1-87.stl"), "w").write("solid x\nendsolid x\n")
    open(os.path.join(R, "modelle", f"{ZIEL}_gen.py"), "w").write("# gen\n")
    json.dump(dict(fassaden=[]), open(os.path.join(D, "fassade", "fassaden.json"), "w"))
    os.makedirs(os.path.join(D, "kanten")); json.dump({}, open(os.path.join(D, "kanten", "kam_wahl.json"), "w"))
    json.dump(dict(schritte=[]), open(os.path.join(D, "gesamtkette_bericht.json"), "w"))
    st = {}
    for n, g, w in STUFEN:
        cs, teile = BS.stand_und_teile(w, wurzel=code) if w.endswith(".py") else ("", {})
        st[n] = dict(rc=0, sekunden=7, gruppe=g, werkzeuge=[w], code_stand=cs, code_stand_teile=teile)
    json.dump(dict(ziel=ZIEL, quelle="q", lauf_start="x", stl=f"modelle/stl/{ZIEL}_1-87.stl", repo="/r", stufen=st), open(os.path.join(sd, "stand.json"), "w"))
    return code, sd, geteilt


td = temp_ordner("test_kk_lot_")
code, SD, GETEILT = stand_bauen(td)
HAUPT = os.path.join(td, "haupt"); os.makedirs(os.path.join(HAUPT, "modelle", "stl"))

print("1. ROTE PROBE: Kurzkette mit lot_korrektur")
try:
    P = BS.planen(SD, "kurzkette", code, kurz=["lot_korrektur"], lesend=True); fehl = None
except BS.Verweigert as e:
    P = {}; fehl = str(e)
pruef(fehl is None, f"planen(kurz=['lot_korrektur']) verweigert nicht ({fehl})")
pruef("lot_korrektur" in (P.get("laufen") or []), f"lot_korrektur laeuft ({P.get('laufen')})")
pruef(P.get("ab") == "tore", f"Teilbau beginnt bei Gruppe tore (ab {P.get('ab')})")
pruef(P.get("gruppen_extra") == ["tore"], f"gruppen_extra ['tore'] ({P.get('gruppen_extra')})")
pruef(P.get("kopie_pflicht") == ["sfm"], f"Kopie-Pflicht sfm ({P.get('kopie_pflicht')})")
mu = P.get("muster") or []
for n in ("tor_lot", "tor_lot_lotkorrigiert", "tor_grundriss", "tor_gps", "tor_massstab_hoehe_lotkorrigiert", "tor_boden_dgm1"):
    pruef(BS.passt(n, mu), f"Begleit-Tor {n} laeuft mit (Muster)")
for n in ("tor_gps_seiten", "tor_seiten_blick", "brennweite_schaerfe", "neu_fusionieren", "korrektur_loesung1", "hinweis_radar"):
    pruef(not BS.passt(n, mu), f"{n} laeuft NICHT mit (schreibt ins verknuepfte pipe bzw. Lage-Kreislauf des vollen Laufs)")
for n in ("kanten", "fototor_kameras", "bauplan_a", "bauplan_hoehen"):
    pruef(n in P.get("laufen", []), f"{n} laeuft frisch im lotkorrigierten Rahmen")
ng = dict(P.get("nicht_geprueft") or [])
pruef("fassaden_kette" in ng and "lot" in ng["fassaden_kette"], f"fassaden_kette (nicht teilbar) als NICHT GEPRUEFT gemeldet ({ng.get('fassaden_kette')})")

print("2. GEGENPROBE")
try: BS.planen(SD, "kurzkette", code, kurz=["neu_fusionieren"]); pruef(False, "neu_fusionieren (Gruppe tore, keine Ausnahme) waere teilbar")
except BS.Verweigert as e: pruef("nicht teilbar" in str(e), f"neu_fusionieren bleibt VERWEIGERT ({str(e)[:90]})")
P0 = BS.planen(SD, "kurzkette", code, kurz=["bauplan_a"])
pruef(not P0.get("kopie_pflicht") and P0.get("ab") != "tore" and not P0.get("gruppen_extra"), f"Kurzkette ohne lot_korrektur: keine Kopie-Pflicht, ab {P0.get('ab')}")
pruef("kanten" not in P0["laufen"], "ohne lot_korrektur laufen nicht alle Stufen frisch")
pruef(set(BS.TEIL_GRUPPEN) == {"kanten", "fototor", "fenster", "bauplan"}, "Gruppe tore NICHT pauschal teilbar (TEIL_GRUPPEN unveraendert)")
pruef(all(isinstance(a.get("kopie"), (list, tuple)) and a["kopie"] for a in BS.TEIL_AUSNAHMEN.values()), "jede Ausnahme hat eine Kopie-Pflicht")

print("3. LAUFZEIT: Kopie statt Verknuepfung, echtes Werkzeug dreht nur die Kopie")
h0 = sha(GETEILT)
AUS = os.path.join(td, "w", ZIEL, "kurz_1"); os.makedirs(AUS)
R = BS.ueberlagerung(SD, AUS, ZIEL, HAUPT, code_tools=T, kopie=P.get("kopie_pflicht") or ())
L = os.path.join(R, "modelle", ZIEL, "sfm"); W = os.path.join(L, f"punkte_modell_{ZIEL}.npy")
pruef(os.path.isdir(L) and not os.path.islink(L) and os.path.realpath(L).startswith(os.path.realpath(AUS) + os.sep), f"sfm der Kopie ist ein eigener Ordner im Lauf ({os.path.realpath(L)})")
pruef(sha(L) == h0, "Kopie inhaltsgleich mit dem geteilten Speicher")
pruef(BS.kopie_sperre(dict(P, aus=AUS), R, ZIEL) == [], f"Sperre frei ({BS.kopie_sperre(dict(P, aus=AUS), R, ZIEL)})")
AU = os.path.join(R, "modelle", ZIEL, "messprotokoll", f"SFM-AUSRICHTUNG-{ZIEL}.json"); LJ = os.path.join(R, "modelle", ZIEL, "audit", "lot_korrektur.json")
json.dump(dict(korrigieren=True, up_welt=[0.02, -0.01, 1.0], drehpunkt=[0, 0, 0], foto_signatur="probe"), open(LJ, "w"))
w0 = np.load(W)
r = subprocess.run([sys.executable, "-I", os.path.join(T, "ausrichtung_lot_korrigieren.py"), AU, LJ, "--wolke", W], capture_output=True, text=True, timeout=60)
pruef(r.returncode == 0, f"ausrichtung_lot_korrigieren.py rc {r.returncode} {r.stderr[-200:]}")
pruef(not np.allclose(np.load(W)[:, :3], w0[:, :3]), "Wolke der KOPIE gedreht")
pruef(sha(GETEILT) == h0, f"GETEILTER SPEICHER unveraendert (Hash vor/nach {h0[:10]})")
pruef(not any(f.endswith(".vor_lot.npy") for f in os.listdir(GETEILT)) and any(f.endswith(".vor_lot.npy") for f in os.listdir(L)), ".vor_lot.npy nur in der Kopie")

print("4. SPERRE statt Rueckfall")
AUS2 = os.path.join(td, "w", ZIEL, "kurz_2"); os.makedirs(AUS2)
R2 = BS.ueberlagerung(SD, AUS2, ZIEL, HAUPT, code_tools=T)                       # ohne Kopie (wie bisher): sfm verknuepft
s2 = BS.kopie_sperre(dict(P, aus=AUS2), R2, ZIEL)
pruef(bool(s2) and "sfm" in s2[0], f"Kopie fehlt -> Sperre ({s2[:1]})")
pj = os.path.join(AUS2, "plan.json"); json.dump(dict(P, repo=R2, daten=os.path.join(AUS2, "daten"), aus=AUS2, rc={}), open(pj, "w"))
try: BS.plan_laden(pj, R2, ZIEL); pruef(False, "plan_laden liess Teilbau mit verknuepftem sfm zu")
except SystemExit as e: pruef("KOPIE" in str(e).upper(), f"gesamtkette --teilbau bricht ab ({str(e)[:110]})")
pj1 = os.path.join(AUS, "plan.json"); json.dump(dict(P, repo=R, daten=os.path.join(AUS, "daten"), aus=AUS, rc={}), open(pj1, "w"))
try: BS.plan_laden(pj1, R, ZIEL); pruef(True, "plan_laden mit Kopie laeuft")
except SystemExit as e: pruef(False, f"plan_laden mit Kopie verweigert: {e}")
os.symlink(os.path.join(GETEILT, f"punkte_farben_{ZIEL}.npy"), os.path.join(L, "innen_link.npy"))
pruef(any("innen_link" in x for x in BS.kopie_sperre(dict(P, aus=AUS), R, ZIEL)), "innere Verknuepfung nach aussen -> Sperre")

print("5. Quelltext")
KK = open(os.path.join(T, "kurzkette.py")).read(); GKQ = open(os.path.join(T, "gesamtkette.py")).read()
lauf_k = KK[KK.index("\ndef lauf("):KK.index("\ndef bestand_cmd(")]
pruef(re.search(r"ueberlagerung\([^\n]*kopie=P\.get\(\"kopie_pflicht\"\)", lauf_k) is not None, "kurzkette.lauf reicht kopie_pflicht an ueberlagerung")
pruef("kopie_sperre(" in lauf_k, "kurzkette.lauf prueft die Sperre nach der Kopie")
pruef(re.search(r"vorzieh_plan\([^\n]*\) if not P\.get\(\"ausnahmen\"\)", lauf_k) is not None, "kurzkette.lauf: kein Vorziehen bei Ausnahme (Spur kennt lot_korrektur nicht, kanten liefe vor dem neuen Rahmen)")
pruef("gruppen_extra" in GKQ[GKQ.index("dran = lambda s:"):GKQ.index("dran = lambda s:") + 400], "gesamtkette dran(): Teilbau-Gruppen + gruppen_extra")
pruef(re.search(r'if tag == "" and not _TB:', GKQ) is not None, "Teilbau: Tore mit pipe-Ausgabe (seiten_blick/brennweite/verbund) uebersprungen")
pruef(re.search(r"if _TB and not bestanden\(erg\)", GKQ) is not None, "Teilbau: kein Loesungskreislauf (schriebe Ausrichtung/pipe)")
pruef("kopie_sperre" in open(os.path.join(T, "bauteil_schleife.py")).read().split("def plan_laden")[1][:1500], "plan_laden prueft die Kopie-Pflicht")

print("6. echter Fall (falls Stand vorhanden)")
try: st = BS.neuester_stand("schwabentor-1122", BS.WURZEL)
except Exception: st = None
if st and os.path.isfile(os.path.join(st, "stand.json")):
    import kurzkette as KKM
    try:
        A = KKM.stufen_ableiten(st, T, ["lot_korrektur"]); Pe = A["plan"]
        pruef(Pe.get("kopie_pflicht") == ["sfm"] and Pe.get("ab") == "tore" and "lot_korrektur" in Pe["laufen"],
              f"{os.path.basename(st)}: lot_korrektur nicht verweigert, ab tore, Kopie sfm, {len(Pe['laufen'])} Stufen, nicht geprueft {len(A['nicht_geprueft'])}")
    except BS.Verweigert as e: pruef(False, f"echter Stand verweigert: {e}")
else: print("    (kein Stand auf diesem Rechner - Teil 6 uebersprungen)")

print(f"\n{'ALLE PRUEFUNGEN BESTANDEN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
