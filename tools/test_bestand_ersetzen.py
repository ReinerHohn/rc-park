#!/usr/bin/env python3
"""Test bestand_ersetzen.py (07.12.2026, TOR97/99/102/106: Bestand hielt Phantomwerte West f03 - fotobelegter Lauf galt als RUECKSCHRITT). < 3 s, nur CPU.
  1. bauteil: Bestand-Gesims (Phantom 0,79 m hoch) gegen Lauf (0,17 m, fotobelegt): Waechter VORHER rot, nach Ersetzen z0/z1/ausladung gruen;
     u bleibt (nicht in --felder), hoehe nachgerechnet, andere Bauteile bytegleich, Sicherung = alter Stand, historie mit Freigabe/Beleg/alt/neu.
  2. zone: F1/pr der Zone aus einer Messung (--messung statt GPU) ersetzt; Kasten + Fotosatz + andere Zonen bytegleich; nur Fotos des Fotosatzes; historie.
  3. Pflichten: ohne Beleg-Datei / ohne Freigabe rc 2, Datei unveraendert; < 3 messbare Fotos rc 4; kein Laufbauteil an der Stelle rc 3; Sperre belegt rc 5;
     --trocken schreibt nichts."""
import os, sys, json, hashlib, io, contextlib, fcntl
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bestand_ersetzen as BE
import bauteil_bestand_waechter as BW
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

def md5(p): return hashlib.md5(open(p, "rb").read()).hexdigest()
def lauf(argv):
    b = io.StringIO()
    with contextlib.redirect_stdout(b): rc = BE.main(argv)
    return rc, b.getvalue()

td = temp_ordner("test_bestand_ersetzen_")
bdir = os.path.join(td, "modelle", "obj_t", "bestand"); os.makedirs(bdir)
beleg = os.path.join(bdir, "beweis.jpg"); open(beleg, "wb").write(b"jpg")
sp = os.path.join(td, "sperre")
GES = dict(familie="linie_gesims", fassade="f03", seite="West", u0=-4.85, u1=6.67, z0=26.841, z1=27.634, quelle="linien_auto.json", ausladung=0.103, hoehe=0.793)
FEN = dict(familie="fenster", fassade="f03", seite="West", u0=0.575, u1=1.575, z0=22.861, z1=24.471, quelle="fenster_bau.json")
bp = os.path.join(bdir, "bauteile.json"); json.dump(dict(zeit="t", bauteile=[FEN, GES], gestrichen=[]), open(bp, "w"), indent=1)
audit = os.path.join(td, "audit"); os.makedirs(audit)
json.dump(dict(fassaden={"f03": dict(n=[-1, 0], bauteile=[dict(art="gesims", u0=-4.85, u1=5.65, z0=27.511, z1=27.683, ausladung=0.102)])}), open(os.path.join(audit, "linien_auto.json"), "w"))
json.dump({"f03": dict(n=[-1, 0], fenster=[dict(u0=0.575, u1=1.575, z0=22.861, z1=24.471)])}, open(os.path.join(audit, "fenster_bau.json"), "w"))
FR = ["--freigabe", "Ja, Bestand setzen", "--grund", "kappa-Phantom", "--beleg", beleg, "--sperre_dir", sp]

print("1. bauteil")
neu_l, ok_ = BW.bauteile_lesen(audit)
v0 = BW.vergleichen(json.load(open(bp))["bauteile"], neu_l, ok_)
pruef(any("linie_gesims" in r for r in v0["rot"]), f"VORHER: Waechter rot am Phantom-Bestand ({v0['rot'][:1]})")
m0 = md5(bp)
rc, out = lauf(["bauteil", bp, "--familie", "linie_gesims", "--fassade", "f03", "--aus_audit", audit, "--trocken"] + FR)
pruef(rc == 0 and md5(bp) == m0, f"--trocken rc 0, Datei unveraendert (rc {rc})")
rc, out = lauf(["bauteil", bp, "--familie", "linie_gesims", "--fassade", "f03", "--aus_audit", audit] + FR)
B = json.load(open(bp)); g = B["bauteile"][1]
pruef(rc == 0, f"rc 0 ({out.strip()[-200:]})")
pruef((g["z0"], g["z1"], g["ausladung"], g["hoehe"]) == (27.511, 27.683, 0.102, 0.172), f"z0/z1/ausladung ersetzt, hoehe 0,172 ({g})")
pruef((g["u0"], g["u1"]) == (-4.85, 6.67), "u bleibt (nicht in --felder)")
pruef(B["bauteile"][0] == FEN and B["gestrichen"] == [] and B["zeit"] == "t", "anderes Bauteil + Kopf bytegleich")
H = B["historie"][-1]
pruef(H["freigabe"] == "Ja, Bestand setzen" and H["beleg"] == beleg and H["bauteil_alt"]["hoehe"] == 0.793 and H["bauteil_neu"]["hoehe"] == 0.172, "historie: freigabe, beleg, alt/neu")
pruef(os.path.exists(H["sicherung"]) and md5(H["sicherung"]) == m0, "Sicherung = alter Stand")
v1 = BW.vergleichen(B["bauteile"], neu_l, ok_)
pruef(not v1["rot"], f"NACHHER: Waechter gruen ({v1['rot']})")
json.dump(dict(fassaden={"f03": dict(n=[-1, 0], bauteile=[dict(art="gesims", u0=-4.85, u1=5.65, z0=10.0, z1=10.2, ausladung=0.1)])}), open(os.path.join(audit, "linien_auto.json"), "w"))
m1 = md5(bp); rc, _ = lauf(["bauteil", bp, "--familie", "linie_gesims", "--fassade", "f03", "--aus_audit", audit] + FR)
pruef(rc == 3 and md5(bp) == m1, f"kein Laufbauteil an der Stelle -> rc 3, unveraendert (rc {rc})")

print("2. zone")
FOT = ["a", "b", "c", "d"]
Z = {"gesims_f03": dict(f1={f: 0.87 for f in FOT}, pr={f: [0.9, 0.85] for f in FOT}, fotos=FOT, geo=dict(art="fassade", u0=0, u1=1, z0=26.7, z1=27.9), seit="alt"),
     "andere": dict(f1={"a": 0.5}, fotos=["a"], geo=dict(art="fassade", u0=0, u1=1, z0=1, z1=2), seit="alt")}
ep = os.path.join(bdir, "endmodell_tor.json"); json.dump(dict(zonen=Z, objekt="obj_t", stl_sha="x", gestrichen=[{"zone": "q"}]), open(ep, "w"), indent=1)
stl = os.path.join(td, "m.stl"); open(stl, "wb").write(b"\0" * 84)
mp = os.path.join(td, "M.json")
json.dump(dict(teile={"gesims_f03": {"a": dict(praez=0.7, recall=0.1), "b": dict(praez=0.6, recall=0.2), "c": dict(praez=0.8, recall=0.1), "x": dict(praez=1, recall=1), "_gesamt": {}}}), open(mp, "w"))
m2 = md5(ep)
rc, _ = lauf(["zone", ep, "--zone", "gesims_f03", "--stl", stl, "--messung", mp, "--freigabe", "Ja", "--grund", "kappa-Phantom", "--beleg", beleg, "--sperre_dir", sp])
pruef(rc == 2 and md5(ep) == m2, f"Freigabe 'Ja' (< 3 Zeichen) -> rc 2 (rc {rc})")
rc, _ = lauf(["zone", ep, "--zone", "gesims_f03", "--stl", stl, "--messung", mp, "--freigabe", "Ja, alle drei", "--grund", "g12", "--beleg", beleg + "_fehlt", "--sperre_dir", sp])
pruef(rc == 2 and md5(ep) == m2, f"Beleg fehlt -> rc 2 (rc {rc})")
lk = open(os.path.join(sp, "rcpark_bau_obj_t.lock"), "w"); fcntl.flock(lk, fcntl.LOCK_EX)
rc, _ = lauf(["zone", ep, "--zone", "gesims_f03", "--stl", stl, "--messung", mp] + FR)
pruef(rc == 5 and md5(ep) == m2, f"Sperre belegt -> rc 5 (rc {rc})"); fcntl.flock(lk, fcntl.LOCK_UN); lk.close()
rc, out = lauf(["zone", ep, "--zone", "gesims_f03", "--stl", stl, "--messung", mp] + FR)
E = json.load(open(ep)); e = E["zonen"]["gesims_f03"]
pruef(rc == 0, f"rc 0 ({out.strip()[-200:]})")
pruef(set(e["f1"]) == {"a", "b", "c"} and abs(e["f1"]["a"] - 2 * 0.7 * 0.1 / 0.8) < 1e-3 and e["pr"]["b"] == [0.6, 0.2], f"F1/pr aus der Messung, nur Fotosatz ({e['f1']})")
pruef(e["geo"] == Z["gesims_f03"]["geo"] and e["fotos"] == FOT, "Kasten + Fotosatz bleiben")
pruef(E["zonen"]["andere"] == Z["andere"] and E["gestrichen"] == [{"zone": "q"}] and E["stl_sha"] == "x", "andere Zone + Kopf bytegleich")
h = E["historie"][-1]["zonen"]["gesims_f03"]
pruef(h["mittel"]["alt"] == 0.87 and h["alt"]["f1"]["a"] == 0.87 and E["historie"][-1]["freigabe"] == "Ja, Bestand setzen", "historie alt/neu + Freigabe")
json.dump(dict(teile={"gesims_f03": {"a": dict(praez=0.7, recall=0.1), "x": dict(praez=1, recall=1)}}), open(mp, "w"))
m3 = md5(ep); rc, _ = lauf(["zone", ep, "--zone", "gesims_f03", "--stl", stl, "--messung", mp] + FR)
pruef(rc == 4 and md5(ep) == m3, f"< 3 Fotos des Fotosatzes messbar -> rc 4, unveraendert (rc {rc})")

print("4. zurueck (17.12.2026 P0-A, Tuer f04: Reset 14.12. per Sicherung zurueck, ohne Messung)")
sich = E["historie"][-1]["sicherung"]                       # Sicherung vor dem Ersetzen oben (gesims_f03 F1 0,87)
m4 = md5(ep)
rc, _ = lauf(["zurueck", ep, "--zone", "gesims_f03", "--aus_sicherung", sich + "_fehlt"] + FR)
pruef(rc == 2 and md5(ep) == m4, f"Sicherung fehlt -> rc 2 (rc {rc})")
rc, _ = lauf(["zurueck", ep, "--zone", "gesims_f03", "--aus_sicherung", sich, "--trocken"] + FR)
pruef(rc == 0 and md5(ep) == m4, f"--trocken schreibt nichts (rc {rc})")
S2 = json.load(open(sich)); S2["zonen"]["gesims_f03"]["geo"]["z1"] = 30.0; s2p = sich + "_anderer_kasten.json"; json.dump(S2, open(s2p, "w"))
rc, _ = lauf(["zurueck", ep, "--zone", "gesims_f03", "--aus_sicherung", s2p] + FR)
pruef(rc == 2 and md5(ep) == m4, f"anderer Kasten in der Sicherung -> rc 2, unveraendert (rc {rc})")
rc, out = lauf(["zurueck", ep, "--zone", "gesims_f03", "--aus_sicherung", sich] + FR)
E4 = json.load(open(ep)); e4 = E4["zonen"]["gesims_f03"]
pruef(rc == 0 and e4["f1"] == Z["gesims_f03"]["f1"] and e4["pr"] == Z["gesims_f03"]["pr"] and e4["seit"] == "alt", f"alter Eintrag unveraendert zurueck (rc {rc}, {e4.get('f1')})")
pruef(e4["zurueckgesetzt"]["aus"] == sich and E4["zonen"]["andere"] == Z["andere"] and E4["stl_sha"] == "x", "Beleg im Eintrag, andere Zone + Kopf bytegleich")
h4 = E4["historie"][-1]
pruef(h4["werkzeug"].endswith("zurueck") and h4["zonen"]["gesims_f03"]["mittel"]["neu"] == 0.87 and h4["beleg"] == beleg and len(E4["historie"]) == 2, "historie: Werkzeug, Beleg, alt/neu")

print(f"test_bestand_ersetzen: {len(FEHLER)} Fehler")
sys.exit(1 if FEHLER else 0)
