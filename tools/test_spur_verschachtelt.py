#!/usr/bin/env python3
"""test_spur_verschachtelt.py - KET81 (Kettenlauf 1204i, 04.12.2026): endmodell_tor und konvergenz stuerzten sofort ab (rc 1, 0 s)
"strace: ptrace(PTRACE_TRACEME, ...): Vorgang nicht zulaessig". Ursache: VERSCHACHTELTES strace - das Fliessband (tools/fliessband.py) gibt den Befehl
schon als strace-Huelle (datei_spur.befehl) an gesamtkette.lauf, und der Stufen-Cache (RCPARK_STUFEN_CACHE=1, gesamtkette._lauf_einmal/_spur_vorher)
legte eine ZWEITE strace-Huelle darum (strace -f ... strace -f ... python). Das innere strace kann unter dem aeusseren nicht anhaengen.
Klasse: jede Datei-Spur (datei_spur) innerhalb einer anderen. Fix an EINER Stelle (datei_spur: verfolgt/spur_von/ohne_spur/ptrace_fehler) + Aufrufer.
A Stufen-Cache an + Befehl schon mit eigener Spur (Fliessband) -> rc 0, innere Spur geschrieben, keine zweite Huelle (Meldung im Log).
B Befehl doch verschachtelt (ptrace-Fehler) -> nie still rc 1: einmal OHNE strace wiederholt, rc 0, laut 'SPUR-RUECKFALL'.
C Prozess wird schon verfolgt (TracerPid != 0 oder RCPARK_SPUR_AKTIV=1) -> datei_spur.verfolgt() nennt Grund, verfuegbar() False, lauf() rechnet ohne Spur.
D Fliessband: unter aeusserer Spur sichtbar AUS (Startzeile nennt Grund); leere Lesemenge -> verworfen (nie ohne Frische-Pruefung uebernehmen).
Synthetisch, keine GPU, < 15 s. Aufruf: python3 -I tools/test_spur_verschachtelt.py ; rc 0 = gruen."""
import os, sys, json, time, shutil, tempfile, subprocess

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import datei_spur as DS

FEHLER = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLT") + " " + text)
    if not ok: FEHLER.append(text)


def main():
    if not shutil.which("strace"): print("strace fehlt - Test nicht moeglich"); return 1
    import pfade
    basis = pfade.temp_ordner("test_spur_verschachtelt_")
    alt_env = dict(os.environ)
    try:
        import gesamtkette as GK
        os.environ.update(RCPARK_PLATZ_TOR="test_ersetzt", RCPARK_STUFEN_CACHE="1",RCPARK_STUFEN_CACHE_DIR_SPUR=os.path.join(basis, "cache")); os.environ.pop("RCPARK_SPUR_AKTIV", None)
        os.environ.pop("RCPARK_STUFEN_SPUR", None)
        B = dict(schritte=[], _pfad=os.path.join(basis, "bericht.json")); log = os.path.join(basis, "kette.log")
        ziel = os.path.join(basis, "aus.txt"); roh = os.path.join(basis, "spur_roh.txt")
        py = [sys.executable, "-I", "-c", f"open({ziel!r}, 'w').write('x'); print('STUFE fertig')"]
        # A: Fliessband-Huelle + Stufen-Cache
        rc, out = GK._lauf_einmal(B, "tor_a", DS.befehl(py, roh), log)
        pruef(rc == 0 and "STUFE fertig" in out, f"A Fliessband-Befehl unter Stufen-Cache: rc {rc} (vorher 1204i: rc 1 PTRACE_TRACEME) {out.strip()[-160:]!r}")
        pruef(os.path.exists(roh) and os.path.getsize(roh) > 0, "A innere Spur (Fliessband-Lesemenge) geschrieben")
        L = open(log, errors="replace").read()
        pruef("keine zweite Spur" in L or "keine zweite Spur" in out or any("keine zweite Spur" in str(e.get("cache", "")) for e in B["schritte"]),
              "A sichtbar: Stufen-Cache legt keine zweite Spur um (Grund genannt)")
        # B: trotzdem verschachtelt -> Rueckfall ohne strace, laut
        if os.path.exists(ziel): os.remove(ziel)
        nest = ["strace", "-f", "-qq", "-o", os.path.join(basis, "aussen.txt")] + DS.befehl(py, os.path.join(basis, "innen.txt"))
        rc, out = GK._lauf_einmal(B, "tor_b", nest, log)
        L = open(log, errors="replace").read()
        pruef(rc == 0 and os.path.exists(ziel), f"B verschachtelt -> einmal ohne strace wiederholt, rc {rc}")
        pruef("SPUR-RUECKFALL" in out or "SPUR-RUECKFALL" in L, "B Rueckfall laut gemeldet (SPUR-RUECKFALL)")
        pruef(any(e.get("stufe") == "tor_b" and e.get("spur_rueckfall") for e in B["schritte"]), "B Bericht-Eintrag spur_rueckfall")
        pruef(DS.ohne_spur(nest) == py, "B ohne_spur entfernt alle strace-Huellen")
        import vorziehen as VZ
        vz = VZ.ns_befehl(py, [], os.path.join(basis, "vz.txt"), cwd=basis)
        pruef(DS.spur_von(vz) == os.path.join(basis, "vz.txt") and DS.ohne_spur(vz)[:2] == ["unshare", "-rm"] and DS.ohne_spur(vz)[-len(py):] == py and "strace" not in DS.ohne_spur(vz),
              "B eingebettete Spur (vorziehen: unshare ... strace ...) erkannt und entfernbar")
        pruef(DS.ptrace_fehler("strace: ptrace(PTRACE_TRACEME, ...): Vorgang nicht zulässig") and DS.ptrace_fehler("strace: ptrace(PTRACE_TRACEME, ...): Operation not permitted")
              and not DS.ptrace_fehler("Traceback ... ValueError"), "B ptrace_fehler erkennt deutsch/englisch")
        # C: schon verfolgt
        env0 = {k: v for k, v in os.environ.items() if k != "RCPARK_SPUR_AKTIV"}
        pruef(DS.verfolgt(env0) is None and DS.verfuegbar(env0), "C unverfolgt: verfuegbar")
        pruef(DS.verfolgt(dict(env0, RCPARK_SPUR_AKTIV="1")) and not DS.verfuegbar(dict(env0, RCPARK_SPUR_AKTIV="1")), "C RCPARK_SPUR_AKTIV=1 -> verfolgt")
        code = f"import sys; sys.path.insert(0, {T!r}); import datei_spur as D; g = D.verfolgt({{}}); print('VERFOLGT', bool(g), D.verfuegbar({{}}), g)"
        r = subprocess.run(["strace", "-f", "-qq", "-o", "/dev/null", sys.executable, "-I", "-c", code], capture_output=True, text=True, env=env0)
        pruef("VERFOLGT True False" in r.stdout, f"C unter aeusserem strace (TracerPid): {r.stdout.strip()[:140]!r}")
        code2 = f"import sys; sys.path.insert(0, {T!r}); import datei_spur as D; rc, z = D.lauf(['true']); print('LAUF', rc, z is None)"
        r = subprocess.run(["strace", "-f", "-qq", "-o", "/dev/null", sys.executable, "-I", "-c", code2], capture_output=True, text=True, env=env0)
        pruef("LAUF 0 True" in r.stdout, f"C datei_spur.lauf unter aeusserem strace -> rechnet ohne Spur: {r.stdout.strip()[:100]!r} {r.stderr.strip()[-120:]!r}")
        # D: Fliessband
        import fliessband as FB, stufen_cache as SC
        e_ = dict(env0, RCPARK_SPUR_AKTIV="1", RCPARK_GPU_MB="6500", RCPARK_RAM_MB="64000")
        g = FB.grund_aus(e_); z = FB.planer_zeile(e_)
        pruef(bool(g) and "NICHT MOEGLICH" in z and "Spur" in z, f"D Fliessband unter aeusserer Spur aus, Grund sichtbar: {z[:150]}")
        P = FB.Paket("tor_d"); P.quellen = []; P.schluessel = SC.frische_schluessel(ein=[]); P.sd = basis; P.t0 = time.time()
        P.roh = os.path.join(basis, "leer.txt"); open(P.roh, "w").close()
        G = FB.veraltet(P)
        pruef(any("leer" in x.lower() for x in G), f"D leere Lesemenge -> verworfen: {G[:2]}")
    finally:
        os.environ.clear(); os.environ.update(alt_env); shutil.rmtree(basis, ignore_errors=True)
    print(f"test_spur_verschachtelt: {len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
