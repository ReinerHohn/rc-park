#!/usr/bin/env python3
"""test_fassade_je_wand.py - WAECHTER Klasse "Fassadenstufe rechnet bei jeder Kette ALLE Waende neu, auch unveraenderte" (Messung 12.12.2026, voller Lauf stein1212:
fassaden_kette 35 min, Waende nacheinander, w06 13,2 min; Nutzer: "Ja, mach das." auf "Fassadenstufe einzeln je Wand neu rechnen statt immer komplett").
Prueft fassaden_kette.wand_ueber_kind (Kindprozess je Wand ueber tools/ergebnis_wiederverwendung.py) mit einer ATTRAPPE als Wand-Werkzeug (CPU, ohne GPU, < 10 s):
  1 erster Lauf, zwei Waende: beide NEU (laute Zeile), Eintrag je Wand, alte eigene Ergebnisse eines Vorlaufs (w00_putz.npz) weg, Ausgaben im Relief-Ordner
  2 zweiter Lauf, nichts geaendert: beide UEBERNOMMEN, Relief-Dateien BYTEGLEICH zu Lauf 1, Wandeintrag gleich
  3 NULLPAAR: uebernommenes Ergebnis == frisch gerechnet (RCPARK_WIEDERVERWENDUNG=0, anderer Relief-Ordner) bytegleich
  4 Eingabe NUR einer Wand geaendert (Datei steht nicht im Befehl, nur strace sieht sie): nur diese NEU (Grund nennt die Datei), die andere bytegleich uebernommen
  5 Code-Aenderung am Wand-Werkzeug (importiertes Hilfsmodul): ALLE Waende NEU (Kopf anders) - nie Frische per mtime
  6 kaputte Altdaten (Blob der Ablage fehlt): NEU, laut, Ergebnis richtig
  7 kaputte Altdaten (Wandeintrag wand.json in der Ablage unlesbar): NEU, Zeile 'UNBRAUCHBAR', Ergebnis richtig
  8 Kindprozess ohne Ergebnis (rc 1, kein wand.json): Absturz-Eintrag, kein stilles 'fertig'
  9 ohne Freigabe (kein Nullpaar 'fassaden_wand'): alle NEU mit Grund 'nicht freigegeben'; Zeile 'FASSADE JE WAND: 2 neu, 0 uebernommen (...)'
 10 Quelltext fassaden_kette.main: Kindprozess je Wand (wand_ueber_kind, --nur_wand), laute Zeile je_wand_zeile, Schalter FASSADEN_JE_WAND; keine mtime in den neuen Funktionen
Aufruf: python3 -I tools/test_fassade_je_wand.py   (rc 0 = gruen)
"""
import os, sys, json, time, shutil, hashlib, ast

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ergebnis_wiederverwendung as EW
import datei_spur as DS
import fassaden_kette as FK

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text, flush=True)
    if not ok: F += 1


WAND = r'''import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hilfe_wand
ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--nur_wand"); ap.add_argument("--wand_aus"); ap.add_argument("--rc", type=int, default=0)
a = ap.parse_args(); w = json.loads(a.nur_wand); od = os.path.dirname(os.path.abspath(a.objekt))
if a.rc: print("ATTRAPPE bricht ab"); sys.exit(a.rc)
x = open(os.path.join(od, "eingabe", w["name"] + ".txt"), "rb").read()            # NICHT im Befehl: nur die Datei-Spur sieht diese Eingabe
os.makedirs(a.wand_aus, exist_ok=True)
open(os.path.join(a.wand_aus, w["name"] + "_voll.npz"), "wb").write(b"\0NPZ" + hilfe_wand.relief(x))
open(os.path.join(a.wand_aus, w["name"] + "_voll.jpg"), "wb").write(b"\xff\xd8" + x[::-1])
w["generiert"] = len(x) / 100.0; w["fotos"] = ["f1", "f2"]
json.dump(dict(w=w, abstuerze=[]), open(os.path.join(a.wand_aus, "wand.json"), "w"), indent=1, sort_keys=True)
print("WAND", w["name"], "gerechnet", len(x))
'''
HILFE = "def relief(x):\n    return bytes(b ^ 0x5a for b in x)\n"


def sha(p): return hashlib.sha1(open(p, "rb").read()).hexdigest()


class Aufbau:
    def __init__(s, wurzel, freigabe):
        s.W = wurzel; s.T = os.path.join(wurzel, "werkzeug"); s.od = os.path.join(wurzel, "repo", "modelle", "obj"); s.fg = freigabe
        os.makedirs(s.T, exist_ok=True); os.makedirs(os.path.join(s.od, "eingabe"), exist_ok=True)
        open(os.path.join(s.T, "wand_attrappe.py"), "w").write(WAND); open(os.path.join(s.T, "hilfe_wand.py"), "w").write(HILFE)
        json.dump(dict(stl="modelle/stl/obj.stl"), open(os.path.join(s.od, "objekt.json"), "w"))
        for n, t in (("w00", b"Wand null " * 20), ("w01", b"Wand eins " * 30)): open(os.path.join(s.od, "eingabe", n + ".txt"), "wb").write(t)
        s.env = dict(os.environ, RCPARK_WIEDERVERWENDUNG_DIR=os.path.join(wurzel, "ablage"), RCPARK_WIEDERVERWENDUNG="1"); s.env.pop(DS.SPUR_AKTIV, None)

    def lauf(s, rd, env=None, fg="std", rc=0):
        W = [dict(name="w00", a=[0.0, 0.0], b=[5.0, 0.0], aussen=[2.0, -3.0], z1=8.0), dict(name="w01", a=[5.0, 0.0], b=[5.0, 6.0], aussen=[8.0, 3.0], z1=8.0)]
        E = []
        for w in W:
            wd = os.path.join(s.W, "kind", os.path.basename(rd), w["name"])
            cmd = [sys.executable, "-I", os.path.join(s.T, "wand_attrappe.py"), os.path.join(s.od, "objekt.json"), "--nur_wand", json.dumps(w, sort_keys=True), "--wand_aus", wd] + (["--rc", str(rc)] if rc else [])
            E.append(FK.wand_ueber_kind(w, cmd, wd, rd, f"fassaden_wand_obj_{w['name']}", paare=[("<OBJ>", s.od)], env=env or s.env,
                                        freigabe_datei=s.fg if fg == "std" else fg))
        return W, {e["wand"]: e for e in E}, FK.je_wand_zeile(E)


def dateien(rd): return {f: sha(os.path.join(rd, f)) for f in sorted(os.listdir(rd))}


def main():
    EW.MIN_FREI_GB = 0; EW.MAX_EINTRAEGE = 20
    from pfade import temp_ordner
    R = temp_ordner("test_fassade_je_wand_")
    try:
        fg = os.path.join(R, "freigabe.json")
        json.dump(dict(stufen={FK.JE_WAND_FREIGABE: dict(nullpaar=["lauf1", "lauf2"], beleg="Test")}), open(fg, "w"))
        A = Aufbau(R, fg)
        if not DS.verfuegbar(A.env):
            print("    UEBERSPRUNGEN Faelle 1-7: strace fehlt oder aeussere Spur")
        else:
            rd1 = os.path.join(R, "relief1"); os.makedirs(rd1); open(os.path.join(rd1, "w00_putz.npz"), "wb").write(b"ALT")
            W1, E1, z1 = A.lauf(rd1)
            pruef(all(e["neu"] for e in E1.values()) and "kein Eintrag" in E1["w00"]["grund"] and z1.startswith("FASSADE JE WAND: 2 neu, 0 uebernommen"), f"1 erster Lauf: beide NEU - {z1[:110]}")
            pruef(not os.path.exists(os.path.join(rd1, "w00_putz.npz")) and set(os.listdir(rd1)) == {"w00_voll.npz", "w00_voll.jpg", "w01_voll.npz", "w01_voll.jpg"},
                  f"1 alte eigene Ergebnisse weg, Ausgaben im Relief-Ordner: {sorted(os.listdir(rd1))}")
            d1 = dateien(rd1)
            W2, E2, z2 = A.lauf(rd1)
            pruef(not any(e["neu"] for e in E2.values()) and "0 neu, 2 uebernommen" in z2, f"2 nichts geaendert: beide UEBERNOMMEN - {z2[:120]}")
            pruef(dateien(rd1) == d1 and W2 == W1, "2 Relief-Dateien bytegleich zu Lauf 1, Wandeintrag gleich")
            rd0 = os.path.join(R, "relief_frisch"); os.makedirs(rd0)
            W0, E0, _ = A.lauf(rd0, env=dict(A.env, RCPARK_WIEDERVERWENDUNG="0"))
            pruef(all(e["neu"] for e in E0.values()) and dateien(rd0) == d1 and W0 == W1, "3 NULLPAAR: uebernommen == frisch gerechnet (bytegleich, gleicher Wandeintrag)")
            time.sleep(0.05); open(os.path.join(A.od, "eingabe", "w01.txt"), "wb").write(b"Wand eins GEAENDERT " * 30)
            W3, E3, z3 = A.lauf(rd1); d3 = dateien(rd1)
            pruef(E3["w01"]["neu"] and "w01.txt" in E3["w01"]["grund"] and not E3["w00"]["neu"], f"4 nur w01 NEU ({E3['w01']['grund'][:90]}), w00 uebernommen")
            pruef(d3["w00_voll.npz"] == d1["w00_voll.npz"] and d3["w00_voll.jpg"] == d1["w00_voll.jpg"] and d3["w01_voll.npz"] != d1["w01_voll.npz"],
                  "4 w00 bytegleich uebernommen, w01 neues Ergebnis")
            # andere LAENGE: gleiche Groesse + gleiche Sekunde liesse Python die alte .pyc nehmen (Attrappe rechnete dann mit altem Code)
            open(os.path.join(A.T, "hilfe_wand.py"), "w").write(HILFE.replace("0x5a", "(0x33 + 0)"))
            W4, E4, z4 = A.lauf(rd1)
            pruef(all(e["neu"] and "Kopf anders" in e["grund"] for e in E4.values()), f"5 Code am Wand-Werkzeug geaendert -> ALLE NEU: {E4['w00']['grund'][:70]}")
            # 6: Blob der juengsten w00-Ablage weg
            ab = os.path.join(R, "ablage", "fassaden_wand_obj_w00"); E_ = sorted(EW._eintraege("fassaden_wand_obj_w00", A.env), key=lambda e: -e["zeit"])[0]
            os.remove(os.path.join(E_["_dir"], "blobs", E_["ausgaben"]["w00_voll.npz"]))
            W5, E5, z5 = A.lauf(rd1)
            pruef(E5["w00"]["neu"] and "Rueckfall" in E5["w00"]["grund"] and dateien(rd1)["w00_voll.npz"] != d1["w00_voll.npz"] and not E5["w01"]["neu"],
                  f"6 Ablage-Blob fehlt -> w00 NEU laut ({E5['w00']['grund'][:70]}), w01 uebernommen (w01: {E5['w01']['grund'][:120]})")
            # 7: wand.json der juengsten w01-Ablage unlesbar (Blob ueberschrieben, Datei vorhanden)
            E_ = sorted(EW._eintraege("fassaden_wand_obj_w01", A.env), key=lambda e: -e["zeit"])[0]
            open(os.path.join(E_["_dir"], "blobs", E_["ausgaben"]["wand.json"]), "w").write("{kaputt")
            ref = dateien(rd1)["w01_voll.npz"]
            W6, E6, z6 = A.lauf(rd1)
            lg = open(os.path.join(R, "kind", "relief1", "w01.log")).read()
            pruef(E6["w01"]["neu"] and "unbrauchbar" in E6["w01"]["grund"] and "UNBRAUCHBAR" in lg and dateien(rd1)["w01_voll.npz"] == ref and W6[1].get("generiert"),
                  f"7 Wandeintrag der Ablage unlesbar -> NEU laut ({E6['w01']['grund'][:60]}), Ergebnis richtig")
        rd8 = os.path.join(R, "relief8"); os.makedirs(rd8)
        W8, E8, z8 = A.lauf(rd8, rc=1)
        pruef(all(e["abstuerze"] and "ohne Ergebnis" in e["abstuerze"][0] for e in E8.values()) and not os.listdir(rd8), f"8 Kind ohne Ergebnis -> Absturz-Eintrag: {E8['w00']['abstuerze'][0][:70]}")
        rd9 = os.path.join(R, "relief9"); os.makedirs(rd9)
        leer = os.path.join(R, "freigabe_leer.json"); json.dump(dict(stufen={}), open(leer, "w"))
        W9, E9, z9 = A.lauf(rd9, fg=leer)
        pruef(all(e["neu"] and "nicht freigegeben" in e["grund"] for e in E9.values()) and z9.startswith("FASSADE JE WAND: 2 neu, 0 uebernommen (w00 neu: nicht freigegeben"),
              f"9 ohne Nullpaar-Freigabe: alle NEU, laut - {z9[:100]}")
        # 10 Quelltext
        src = open(os.path.join(HIER, "fassaden_kette.py")).read(); tree = ast.parse(src)
        fn = {n.name: ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef)}
        m = fn.get("main") or ""
        pruef("wand_ueber_kind(" in m and '"--nur_wand"' in m and "je_wand_zeile(" in m and "je_wand_an()" in m, "10 main: Kindprozess je Wand + laute Zeile + Schalter")
        neu_ = ("je_wand_an", "kind_wurzel", "kind_umgebung", "_kind_lesen", "wand_ueber_kind", "je_wand_zeile", "_gpu_platz")
        pruef(all(k in fn for k in neu_) and not any("getmtime" in fn[k] or "st_mtime" in fn[k] for k in neu_ if k in fn), "10 neue Funktionen ohne mtime")
        pruef(FK.JE_WAND_FREIGABE in json.load(open(EW.FREIGABE)).get("stufen", {}) or FK.JE_WAND_FREIGABE in json.load(open(EW.FREIGABE)).get("offen", {}),
              "10 Freigabe-Register entscheidet 'fassaden_wand' (Nullpaar-Beleg in 'stufen' oder Begruendung in 'offen')")
    finally:
        shutil.rmtree(R, ignore_errors=True)
    print(f"test_fassade_je_wand: {'GRUEN' if F == 0 else f'{F} FEHLER'}", flush=True)
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
