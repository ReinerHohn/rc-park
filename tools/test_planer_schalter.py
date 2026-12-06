#!/usr/bin/env python3
"""test_planer_schalter.py - Ablaufplaner/Fliessband STANDARD AN (01.12.2026, Nutzer: "Planer + Fliessband muessen in Kette 1201c standardmaessig laufen,
abschalten nur per Variable") + BITGLEICH-Beleg auf einer Dummy-Kurzkette. Synthetisch (Dummy-Tor aus tools/test_fliessband.py, strace), < 10 s.
A SCHALTER: ohne jede Variable an; RCPARK_PLANER=0 aus; RCPARK_FLIESSBAND=0 aus; RCPARK_FLIESSBAND=1 gewinnt gegen RCPARK_PLANER=0; Startzeile nennt Stand/Grund.
B BITGLEICH: dieselbe Kurzkette (Stufe vor -> Tor -> Stufe nach) einmal LINEAR (Schalter aus), einmal mit FLIESSBAND im Standard (keine Variable):
  Ordner nach tools/lauf_bitgleich.ordner_vergleich --inhalt gleich, Stufenfolge+rc nach lauf_bitgleich.bericht_vergleich gleich, und das Tor lief wirklich nebenher.
  Rote Probe: Tor-Ausgabe im Fliessband anders (Mutant) -> lauf_bitgleich meldet 'anders' (der Vergleich sieht Abweichungen).
Aufruf: python3 -I tools/test_planer_schalter.py ; rc 0 = gruen."""
import os, sys, json, shutil, tempfile

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import fliessband as FB
import test_fliessband as TF
import lauf_bitgleich as LB

FEHLER = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLT") + " " + text)
    if not ok: FEHLER.append(text)


BASIS_ENV = {k: v for k, v in os.environ.items() if not k.startswith("RCPARK_")}
BUCHUNG = dict(RCPARK_GPU_MB="6500", RCPARK_RAM_MB="64000", RCPARK_PARALLEL_BEDARF=json.dumps(dict(tor_x=[100, 3617])))


def kurzkette(w, env, mutant=False):
    """Stufe vor -> Tor tor_x (nebenher, wenn FB.an(env)) -> Stufe nach -> Tor einsammeln an der ALTEN Stelle (wie gesamtkette.endmodell_tore)."""
    F = TF.aufbau(w); B = dict(schritte=[dict(stufe="LAUF_START", ok=True)]); log = os.path.join(w, "kette.log")
    vor = [sys.executable, "-c", f"open({os.path.join(F['au'], 'vor.json')!r}, 'w').write('{{\"v\": 1}}')"]
    TF.lauf(B, "vor", vor, log)
    gestartet = False
    if FB.an(env):
        sd = FB.ordner("tor_x"); s_stl = os.path.join(sd, "ein", "modell.stl"); s_au = os.path.join(sd, "aus")
        cmd = [sys.executable, "-I", F["py"], "--stl", s_stl, "--ein", F["ein"], "--aus", s_au, "--schlaf", "0.5"]
        aus = [(os.path.join(F["au"], "verlauf.jsonl"), os.path.join(s_au, "verlauf.jsonl")), (F["au"], s_au)]
        if mutant: cmd = cmd[:-2] + ["--ein", F["stl"]]                 # Mutant: liest eine andere Eingabe -> andere Ausgabe
        gestartet = FB.starten(B, "tor_x", cmd, log, TF.lauf, TF.notiz, sd, ein=[(F["stl"], s_stl)], aus=aus, ok=(0, 5), env=env)
    nach = [sys.executable, "-c", f"open({os.path.join(F['au'], 'nach.json')!r}, 'w').write('{{\"n\": 2}}')"]
    TF.lauf(B, "nach", nach, log)
    r = FB.einsammeln(B, log, "tor_x", TF.notiz) if gestartet else None
    if not r: TF.lauf(B, "tor_x", [sys.executable, "-I", F["py"], "--stl", F["stl"], "--ein", F["ein"], "--aus", F["au"]], log, ok=(0, 5))
    FB.beenden(B, TF.notiz)
    return F, B, gestartet


def sichern(w, ziel, B):
    shutil.copytree(os.path.join(w, "audit"), ziel); shutil.copy(os.path.join(w, "modell.stl"), ziel)
    p = ziel + "_bericht.json"; json.dump(B, open(p, "w")); return p


def main():
    # A SCHALTER
    pruef(FB.an(dict(BASIS_ENV)) is True, "ohne Variable: Fliessband/Planer AN (Standard, Nutzer 01.12.)")
    pruef(FB.an(dict(BASIS_ENV, RCPARK_PLANER="0")) is False, "RCPARK_PLANER=0 -> aus")
    pruef(FB.an(dict(BASIS_ENV, RCPARK_FLIESSBAND="0")) is False, "RCPARK_FLIESSBAND=0 -> aus")
    pruef(FB.an(dict(BASIS_ENV, RCPARK_FLIESSBAND="1", RCPARK_PLANER="0")) is True, "RCPARK_FLIESSBAND=1 gewinnt gegen RCPARK_PLANER=0")
    pruef(FB.planer_zeile(dict(BASIS_ENV, RCPARK_PLANER="0")).startswith("PLANER: AUS"), "Startzeile: AUS sichtbar")
    z = FB.planer_zeile(dict(BASIS_ENV, RCPARK_STUFEN_SPUR="1"))
    pruef(z.startswith("PLANER: an, FLIESSBAND NICHT MOEGLICH") and "SPUR" in z, f"Startzeile nennt Grund ({z[:90]})")
    if not hasattr(TF, "aufbau"): pruef(False, "test_fliessband.aufbau fehlt"); return 1
    import shutil as _sh
    if not _sh.which("strace"): print("strace fehlt - Teil B uebersprungen (Fliessband waere aus)"); return 1 if FEHLER else 0
    # B BITGLEICH linear vs Fliessband (Standard)
    import pfade
    basis = pfade.temp_ordner("test_planer_schalter_"); FB.ABDRUCK_WURZEL = os.path.join(basis, "abdruck")   # gelernte Lesemengen nur im Testordner
    FB._fluechtig = lambda: ("/proc", "/sys", "/dev", "/usr", "/lib", "/etc", "/run")
    FB.ordner = lambda name: tempfile.mkdtemp(prefix=f"snap_{name}_", dir=os.path.join(basis, "snaps"))
    os.makedirs(os.path.join(basis, "snaps"))
    alt_env = dict(os.environ)
    try:
        w = os.path.join(basis, "w")
        env_lin = dict(BASIS_ENV, RCPARK_PLANER="0", **BUCHUNG); os.environ.clear(); os.environ.update(env_lin)
        _, B_lin, g_lin = kurzkette(w, env_lin); p_lin = sichern(w, os.path.join(basis, "linear"), B_lin); shutil.rmtree(w)
        env_std = dict(BASIS_ENV, **BUCHUNG); os.environ.clear(); os.environ.update(env_std)
        _, B_fb, g_fb = kurzkette(w, env_std); p_fb = sichern(w, os.path.join(basis, "fliessband"), B_fb); shutil.rmtree(w)
        pruef(not g_lin and g_fb, f"linear ohne Nebenprozess, Standard MIT Fliessband (gestartet {g_fb})")
        pruef(any(e["stufe"] == "parallel_fliessband_tor_x" and not e.get("verworfen") for e in B_fb["schritte"]), "Fliessband-Ergebnis uebernommen (nicht verworfen)")
        V = LB.ordner_vergleich(os.path.join(basis, "linear"), os.path.join(basis, "fliessband"), inhalt=True)
        pruef(not (V["nur_a"] or V["nur_b"] or V["anders"]) and V["gleich"] >= 4, f"Ordner BITGLEICH (lauf_bitgleich --inhalt): {V}")
        R = LB.bericht_vergleich(p_lin, p_fb)
        pruef(R["folge_gleich"], f"Stufenfolge + rc gleich: {R}")
        # Rote Probe: Mutant liefert andere Ausgabe -> Vergleich muss 'anders' melden
        _, B_m, g_m = kurzkette(w, env_std, mutant=True); sichern(w, os.path.join(basis, "mutant"), B_m); shutil.rmtree(w)
        V = LB.ordner_vergleich(os.path.join(basis, "linear"), os.path.join(basis, "mutant"), inhalt=True)
        pruef(g_m and V["anders"], f"ROTE PROBE: abweichendes Tor im Fliessband -> lauf_bitgleich 'anders' {V['anders']}")
    finally:
        os.environ.clear(); os.environ.update(alt_env); shutil.rmtree(basis, ignore_errors=True)
    print(f"test_planer_schalter: {len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
