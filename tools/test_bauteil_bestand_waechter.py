#!/usr/bin/env python3
"""test_bauteil_bestand_waechter.py - BESTANDS-WAECHTER Bauteilzahl (tools/bauteil_bestand_waechter.py) + Einbau ins Bestand-Tor, < 5 s, nur CPU (29.11.2026).

Anlass: Kette schwabentor-1122 1129b - linkes Rundbogen-Nischenfenster der Nordwand fehlte, Bestand-Tor 'kein Urteil' (Zone fehlt im neuen Modell), nichts rot.
  1. ROT: Bestand 2 Fenster (mit Nische) an f00 (+x = Nord), neu 1 -> rc 5, Zeile 'BAUTEIL fenster f00 (Nord, u -1.93 ...) fehlt gegenueber Bestand' (+ Nische).
  2. GRUEN: neu 2 Fenster, 8 cm / 5 cm verschoben und 0,53 -> 0,64 m breiter -> rc 0, nichts fehlt (Zuordnung ueber Kasten, nicht Name/Reihenfolge: Liste vertauscht).
  3. Liste fenster_bau.json fehlt im neuen Stand -> alle Fenster 'NICHT GEMESSEN' rot.
  4. kein Bestand -> rc 2 (kein Urteil).
  5. Bestand-Tor (tools/bestand_tor.py --messung): Zone fenster_f00 'kein Urteil' (Zone fehlt in der Messung) + fehlendes Fenster -> RUECKSCHRITT, rc 5;
     mit beiden Fenstern bleibt sie 'kein Urteil' (kein falsches Rot) und rc != 5.
"""
import os, sys, json, io, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bauteil_bestand_waechter as BW
import bestand_tor as BT
from pfade import temp_ordner

F = []
def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F.append(text)


N_NORD = [0.9996, 0.0297]
LINKS = dict(u0=-2.271, u1=-1.581, z0=23.47, z1=24.99, nische=dict(u0=-2.951, u1=-0.821, z0=23.41, z1=25.92))
RECHTS = dict(u0=1.919, u1=2.449, z0=23.48, z1=24.93, nische=dict(u0=1.239, u1=2.879, z0=23.51, z1=25.88))


def audit(d, fenster, mit_liste=True):
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "fenster_bau.json")
    if mit_liste: json.dump(dict(f00=dict(n=N_NORD, fenster=fenster), f01=dict(n=[-0.999, -0.04], fenster=[])), open(p, "w"))
    elif os.path.exists(p): os.remove(p)


def verschoben(q, du, dz, breiter=0.0):
    r = dict(q, u0=q["u0"] + du - breiter / 2, u1=q["u1"] + du + breiter / 2, z0=q["z0"] + dz, z1=q["z1"] + dz)
    r["nische"] = dict(q["nische"], u0=q["nische"]["u0"] + du, u1=q["nische"]["u1"] + du, z0=q["nische"]["z0"] + dz, z1=q["nische"]["z1"] + dz); return r


def main():
    td = temp_ordner("test_bauteil_waechter_"); os.environ["RCPARK_BESTAND_DATEN"] = os.path.join(td, "daten"); BT.DATEN_WURZEL = os.environ["RCPARK_BESTAND_DATEN"]
    od = os.path.join(td, "modelle", "obj"); au = os.path.join(od, "audit"); op = os.path.join(od, "objekt.json"); os.makedirs(au)
    stl = os.path.join(td, "m.stl"); open(stl, "wb").write(b"solid x\nendsolid x\n")
    json.dump(dict(generator="true", stl=stl, seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}), open(op, "w"))
    gut = os.path.join(td, "gut_audit"); audit(gut, [LINKS, RECHTS])
    q = io.StringIO()
    with contextlib.redirect_stdout(q): rc = BW.main([op, "--audit", au])
    pruef(rc == 2, f"4. kein Bestand -> rc {rc} (Soll 2)")
    with contextlib.redirect_stdout(io.StringIO()): BW.main([op, "--anlegen_aus", gut, "--audit", gut])
    # 1. ROT
    audit(au, [RECHTS]); q = io.StringIO()
    json.dump(dict(f00=dict(verworfen=[], verworfen_masse_liste=[dict(u0=-2.25, u1=-1.6, z0=23.5, z1=25.0, grund="fuellt zu 50 % Steinfarbe (dunkler Sandstein/Fuge, kein Loch)", stein_anteil=0.5)])),
              open(os.path.join(au, "schlitze_wandbild.json"), "w"))
    with contextlib.redirect_stdout(q): rc = BW.main([op])
    o = q.getvalue(); rot = [l for l in o.splitlines() if l.startswith("BAUTEIL-WAECHTER ROT")]
    pruef(any("fenster f00 (Nord, u -1.93" in l and "[verworfen in schlitze_wandbild: fuellt zu 50 % Steinfarbe" in l for l in rot), "1b. ROT-Zeile nennt den Verwurf dieses Laufs (Massenfund, sonst nur gezaehlt)")
    os.remove(os.path.join(au, "schlitze_wandbild.json"))
    pruef(rc == BW.RC_ROT and any("BAUTEIL fenster f00 (Nord, u -1.93" in l and "fehlt gegenueber Bestand" in l for l in rot) and any("nische f00" in l for l in rot) and len(rot) == 2,
          f"1. Bestand 2, neu 1 -> rc {rc}: " + " | ".join(rot))
    # 2. GRUEN (verschoben, breiter, Reihenfolge vertauscht)
    audit(au, [verschoben(RECHTS, 0.05, -0.04), verschoben(LINKS, -0.08, 0.05, breiter=0.11)]); q = io.StringIO()
    with contextlib.redirect_stdout(q): rc = BW.main([op])
    pruef(rc == 0 and "ROT" not in q.getvalue(), f"2. neu 2 leicht verschoben -> rc {rc} (Soll 0) " + q.getvalue().strip().splitlines()[-1])
    # 3. Liste fehlt
    audit(au, [], mit_liste=False); q = io.StringIO()
    with contextlib.redirect_stdout(q): rc = BW.main([op])
    pruef(rc == BW.RC_ROT and q.getvalue().count("NICHT GEMESSEN") == 4, f"3. fenster_bau.json fehlt -> rc {rc}, {q.getvalue().count('NICHT GEMESSEN')} x NICHT GEMESSEN (Soll 4)")
    # 5. Bestand-Tor: 'kein Urteil' + fehlendes Bauteil -> RUECKSCHRITT
    fotos = [f"foto{i}" for i in range(6)]
    mess = lambda zonen: dict(teile={z: {f: dict(praez=0.6, recall=0.6) for f in fotos} for z in zonen})
    mj = os.path.join(td, "m.json"); json.dump(mess(["fenster_f00", "uhr_f00"]), open(mj, "w"))
    bp = os.path.join(od, "bestand", "bestand.json"); BWP = os.path.join(od, "bestand", "bauteile.json"); os.remove(BWP)
    with contextlib.redirect_stdout(io.StringIO()): BT.main([op, "--stl", stl, "--messung", mj])        # Bestand angelegt (schreibt auch bauteile.json aus audit/)
    pruef(os.path.exists(BWP), "5. bestand_tor legt bestand/bauteile.json mit an")
    with contextlib.redirect_stdout(io.StringIO()): BW.main([op, "--anlegen_aus", gut])                 # Bauteil-Bestand = guter Stand (2 Fenster)
    B = json.load(open(bp)); B["zonen"]["fenster_f00"]["geo"] = dict(art="fassade", fassade="f00", u0=-2.296, u1=-1.806, z0=24.55, z1=24.8)
    json.dump(B, open(bp, "w"))
    json.dump(mess(["uhr_f00"]), open(mj, "w"))                                                           # Zone fenster_f00 fehlt in der Messung
    audit(au, [RECHTS]); q = io.StringIO()
    with contextlib.redirect_stdout(q): rc = BT.main([op, "--stl", stl, "--messung", mj])
    J = json.load(open(os.path.join(au, "bestand_tor.json"))); z = J["zonen"]["fenster_f00"]
    pruef(rc == BT.RC_RUECKSCHRITT and z["urteil"] == "RUECKSCHRITT" and "Bauteil fehlt" in z.get("grund", "") and any(r.startswith("BAUTEIL fenster f00") for r in J["rueckschritt"]),
          f"5. Bestand-Tor: fenster_f00 {z['urteil']} ({z.get('grund', '')[:80]}), rc {rc}")
    audit(au, [LINKS, RECHTS]); q = io.StringIO()
    with contextlib.redirect_stdout(q): rc = BT.main([op, "--stl", stl, "--messung", mj])
    J = json.load(open(os.path.join(au, "bestand_tor.json"))); z = J["zonen"]["fenster_f00"]
    pruef(rc != BT.RC_RUECKSCHRITT and z["urteil"] == "kein Urteil", f"5. beide Fenster da -> fenster_f00 '{z['urteil']}', rc {rc} (kein falsches Rot)")
    # 6. TOR122 (main1207b): Verlust-Stufe statt naechstgelegener Verwurf-Stufe. schlitze_wandbild verwarf den Kasten schon im VORLAUF (Fenster fehlte da nicht),
    #    fenster_tiefe_tor verwirft ihn nur in diesem Lauf -> genannt wird fenster_tiefe_tor, schlitze_wandbild nur als 'auch im Vorlauf'.
    a6, v6 = os.path.join(td, "a6"), os.path.join(td, "v6"); os.makedirs(a6); os.makedirs(v6)
    kas = dict(u0=-0.45, u1=0.1, z0=23.2, z1=24.6)
    sw = {"f01": dict(verworfen=[], verworfen_masse_liste=[dict(kas, grund="zu gross")])}
    json.dump(sw, open(os.path.join(a6, "schlitze_wandbild.json"), "w")); json.dump(sw, open(os.path.join(v6, "schlitze_wandbild.json"), "w"))
    json.dump({"f01": [dict(kasten=[-0.643, 0.344, 23.135, 24.576], urteil="VERWORFEN: etwas steht davor, keine Nische")]}, open(os.path.join(a6, "fenster_tiefe_tor.json"), "w"))
    json.dump({"f01": [dict(kasten=[-0.643, 0.344, 23.135, 24.576], urteil="bleibt")]}, open(os.path.join(v6, "fenster_tiefe_tor.json"), "w"))
    bt = [dict(familie="fenster", fassade="f01", seite="Sued", u0=-0.45, u1=0.1, z0=23.2, z1=24.6, quelle="fenster_bau.json")]
    R = BW.vergleichen(bt, [], None, verwuerfe=BW.verwuerfe_lesen(a6), vorlauf=BW.verwuerfe_lesen(v6))
    z6 = R["rot"][0] if R["rot"] else ""
    pruef("[verworfen in fenster_tiefe_tor:" in z6 and "auch im Vorlauf" in z6 and "verworfen in schlitze_wandbild" not in z6, "6. Verlust-Stufe fenster_tiefe_tor genannt, schlitze_wandbild nur 'auch im Vorlauf': " + z6[-200:])
    # 7. (08.12.2026, Kurzkette 1208d-i) Fenster f03 West nur 0,32 m hoeher (IoU 0,37 < 0,39): ROT bleibt, Zeile sagt VERSCHOBEN statt nur 'fehlt'
    b7 = [dict(familie="fenster", fassade="f03", seite="West", u0=0.725, u1=1.173, z0=33.821, z1=34.801, quelle="fenster_bau.json")]
    n7 = [dict(familie="fenster", fassade="f03", seite="West", u0=0.665, u1=1.105, z0=34.141, z1=35.241, quelle="fenster_bau.json")]
    R7 = BW.vergleichen(b7, n7); z7 = R7["rot"][0] if R7["rot"] else ""
    pruef(len(R7["fehlt"]) == 1 and "VERSCHOBEN statt fehlend" in z7 and "dz +0.38" in z7, "7. verschobenes Fenster: rot mit Kandidat + Versatz: " + z7[-160:])
    n7b = [dict(n7[0], z0=35.0, z1=36.0)]                                    # weit weg (Mittelpunkte nicht gegenseitig im Kasten) = wirklich fehlend
    z7b = (BW.vergleichen(b7, n7b)["rot"] or [""])[0]
    pruef("VERSCHOBEN" not in z7b and "fehlt gegenueber Bestand" in z7b, "7. weit entferntes Fenster = fehlt, ohne Verschoben-Hinweis: " + z7b[-80:])
    import shutil; shutil.rmtree(td, ignore_errors=True)
    print(f"test_bauteil_bestand_waechter: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
