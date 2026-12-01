#!/usr/bin/env python3
"""test_kette_probe_ns.py - Test von tools/kette_probe_ns.sh (30.11.2026): Lauf im eigenen Mount-Namensraum schreibt NUR in die Kopie, sieht aber die echten Pfade.
Synthetisch (< 5 s): Live-Ordner (Daten, Bestand, Cache, Repo mit .git) in einem Temp-Ordner, 'grund' anlegen, Dummy-Befehl (PROBE_BEFEHL) liest a.txt ueber den
Live-Pfad und schreibt b.txt + Repo-Datei + loescht c.txt. Erwartet: Live-Ordner unveraendert, laeufe/<lauf>/ hat b.txt + Repo-Datei, c.txt in fehlt_im_lauf,
zweiter Lauf startet wieder vom Grund (b.txt nicht schon da). Ohne unshare (kein Benutzer-Namensraum) -> uebersprungen (rc 0, Meldung)."""
import os, sys, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

T = os.path.dirname(os.path.abspath(__file__))
SKRIPT = os.path.join(T, "kette_probe_ns.sh")


def main():
    if subprocess.run(["unshare", "-rm", "true"], capture_output=True).returncode != 0:
        print("UEBERSPRUNGEN: unshare -rm nicht moeglich"); return 0
    w = __import__("pfade").temp_ordner("test_kette_probe_ns_")        # Datenplatte, raeumt sich selbst auf (Schnelltest temp_ordner)
    live = {k: os.path.join(w, "live", k) for k in ("daten", "bestand", "cache", "repo")}
    for d in live.values(): os.makedirs(d)
    os.makedirs(os.path.join(live["daten"], "pipe")); os.makedirs(os.path.join(live["repo"], ".git")); os.makedirs(os.path.join(live["repo"], "tools"))
    open(os.path.join(live["daten"], "a.txt"), "w").write("A"); open(os.path.join(live["daten"], "c.txt"), "w").write("C")
    P = os.path.join(w, "probe"); os.makedirs(P); open(os.path.join(P, ".ketten_probe"), "w").write("test")
    env = dict(os.environ, RCPARK_PROBE_NS=P, PROBE_LIVE_D=live["daten"], PROBE_LIVE_B=live["bestand"], PROBE_LIVE_C=live["cache"], PROBE_REPO=live["repo"])
    r = subprocess.run(["bash", SKRIPT, "grund"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    d, rp = live["daten"], live["repo"]
    prog = (f"import os; s=open('{d}/a.txt').read(); assert s=='A'; open('{d}/b.txt','w').write(s+'B'); os.remove('{d}/c.txt'); "
            f"open('{rp}/neu.txt','w').write('R'); assert not os.path.exists('{d}/b0.txt')")
    for lauf in ("t1", "t2"):
        r = subprocess.run(["bash", SKRIPT, lauf], env=dict(env, PROBE_BEFEHL=f"python3 -c \"{prog}\" "), capture_output=True, text=True)
        assert r.returncode == 0, (lauf, r.stdout[-2000:], r.stderr[-2000:])
        L = os.path.join(P, "laeufe", lauf)
        assert open(os.path.join(L, "daten", "b.txt")).read() == "AB", lauf
        assert os.path.exists(os.path.join(L, "repo", "neu.txt")), lauf
        assert "c.txt" in open(os.path.join(L, "daten.fehlt_im_lauf.txt")).read(), lauf
    assert not os.path.exists(os.path.join(d, "b.txt")) and os.path.exists(os.path.join(d, "c.txt")), "Live-Daten veraendert!"
    assert not os.path.exists(os.path.join(rp, "neu.txt")), "Live-Repo veraendert!"
    subprocess.run(["rm", "-rf", w])
    print("test_kette_probe_ns: OK (Kopie beschrieben, Live unveraendert, zweiter Lauf vom Grund)"); return 0


if __name__ == "__main__":
    sys.exit(main())
