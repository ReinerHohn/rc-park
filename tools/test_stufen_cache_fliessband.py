#!/usr/bin/env python3
"""test_stufen_cache_fliessband.py - Stufen-Cache fuer Fliessband/Vorziehen-Stufen (18.12.2026, Zweig cache-fliessband-1218; Nutzer: "das mit dem Cache hast du schon wieder vergessen").
Befund (Zweilauf kurz_20261218_162119/171934): 20 vorgezogene Stufen schrieben NIE einen Eintrag ('keine zweite Spur ... eigene strace-Spur'), und ihre Befehlszeile traegt
Zufallsnamen (fliessband_vz_<stufe>_<zufall>, ez_g1.json, overlay lowerdir mit Laufordner) -> Schluessel je Lauf anders.
Prueft synthetisch (< 5 s, kein strace, keine GPU):
 A Temp-Name gleich Schluessel (fliessband_vz_*, Laufordner kurz_<Zeit> im Overlay-Befehl); B Fotoname IMG_<Datum>_<Zeit> wird NIE verklebt, echte Befehlsaenderung auch nicht;
 C vorziehen.cache_speichern: Eintrag aus Fliessband-Spur, Temp-Pfade (fliessband_vz_*) nicht in eingaben/nur_stat/gelistet/ausgaben; Treffer mit gleichem Eingang;
 D geaenderte Eingabe = KEIN Treffer, Grund nennt die Datei; E suchen() nennt die konkrete Umgebungs-/Befehlsabweichung; F Eingabe-Zaehlung der Stufe wird beim Treffer
 eingespielt; G In-place-Stufe (lesen_vor_schreiben) bekommt aus der Fliessband-Spur keinen Eintrag.
rc 0 = gruen."""
import os, sys, json, shutil, tempfile, types
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import stufen_spur_cache as SSC, vorziehen as VZ

F = []


def pruef(ok, was):
    print(("ok   " if ok else "ROT  ") + was)
    if not ok: F.append(was)


SSC.MIN_FREI_GB = 0
w = tempfile.mkdtemp(prefix="test_stufen_cache_fliessband_", dir=os.path.expanduser("~"))
try:
    basis = {"HOME": "/home/oem", "RCPARK_STUFEN_CACHE": "1", "RCPARK_STUFEN_CACHE_DIR_SPUR": os.path.join(w, "cache")}

    def vz_cmd(zuf, lauf, stufe="bauplan_x", foto="IMG_20261218_171934_a.jpg"):
        sd = f"/media/oem/rcdaten/arbeit/fliessband_vz_{stufe}_{zuf}"
        return ["env", f"RCPARK_EINGABE_ZAEHLUNG_NEBEN={sd}/ez_g1.json", "unshare", "-rm", "sh", "-c",
                f"mount -t overlay overlay -o lowerdir=/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/{lauf}/repo,upperdir={sd}/oben0,workdir={sd}/arbeit0 /r; exec \"$@\"", "sh",
                "python3", "tools/x.py", foto]
    k = lambda c, e=basis: SSC.schluessel(c, e)
    pruef(k(vz_cmd("ab12cd34", "kurz_20261218_162119")) == k(vz_cmd("zz99yy88", "kurz_20261218_171934")), "A Zufallsname fliessband_vz_*, ez_g1.json-Pfad und Laufordner kurz_<Zeit> aendern den Schluessel nicht")
    pruef(k(vz_cmd("ab12cd34", "kurz_20261218_162119", foto="IMG_20261218_171934_a.jpg")) != k(vz_cmd("ab12cd34", "kurz_20261218_162119", foto="IMG_20261218_171935_a.jpg")), "B Fotoname IMG_<Datum>_<Zeit> wird nie verklebt")
    pruef(k(["x", "/d/IMG_20261218_171934_a.jpg"]) != k(["x", "/d/IMG_20261218_171935_a.jpg"]) and k(["x", "kurz_20261218_171934"]) != k(["x", "kurz_20261218_171935"]),
          "B Datumsmuster ausserhalb des Laufordner-Pfads (/rc-park_kurzkette/<obj>/kurz_*) bleiben verschieden")
    pruef(k(vz_cmd("ab12cd34", "kurz_20261218_162119") + ["--neu"]) != k(vz_cmd("ab12cd34", "kurz_20261218_162119")), "B echte Befehlsaenderung aendert den Schluessel")
    # C Eintrag aus Fliessband-Spur
    eing = os.path.join(w, "eingabe.txt"); aus = os.path.join(w, "ausgabe.txt"); sd = os.path.join(w, "fliessband_vz_stufe_ab12cd34"); os.makedirs(sd)
    open(eing, "w").write("eins"); open(aus, "w").write("EINS")
    ez = os.path.join(sd, "ez_g1.json"); ziel = os.path.join(w, "zaehl.json")
    json.dump({"stellen": {"s1": {"ziel": ziel, "n": 3}}}, open(ez, "w"))
    Z = dict(eingaben=[eing, os.path.join(sd, "oben0", "t.txt")], nur_stat=[os.path.join(sd, "arbeit0")], fehlend=[os.path.join(sd, "nix")], gelistet=[sd],
             ausgaben=[aus, ez, os.path.join(sd, "oben0", "u")], geloescht=[], lesen_vor_schreiben=[])
    P = types.SimpleNamespace(stufe="stufe_c", sd=sd, t0=os.path.getmtime(eing) + 5, ez=ez)
    cmd = ["python3", "tools/x.py", "foto.jpg"]
    i, g = VZ.cache_speichern(P, cmd, 0, "ERGEBNIS: eins\n", basis, Z=Z)
    pruef(bool(i), f"C Eintrag aus Fliessband-Spur ({i} {g})")
    E = SSC._eintraege("stufe_c", basis)[0] if i else {}
    alle = list(E.get("eingaben", {})) + list(E.get("nur_stat", {})) + list(E.get("gelistet", {})) + list(E.get("ausgaben", {})) + list(E.get("fehlend", []))
    pruef(bool(i) and not any("fliessband_vz_" in p for p in alle) and eing in E["eingaben"] and aus in E["ausgaben"], "C keine Temp-Pfade fliessband_vz_* in eingaben/nur_stat/gelistet/ausgaben/fehlend")
    t, gr = SSC.suchen("stufe_c", cmd, basis)
    pruef(t is not None, f"C Treffer bei gleichem Eingang ({gr})")
    os.remove(aus)
    if t:
        out = SSC.wiederherstellen(t, basis)
        pruef(open(aus).read() == "EINS" and out == "ERGEBNIS: eins\n", "C Ausgabe + stdout zurueck")
        # F Eingabe-Zaehlung beim Treffer eingespielt (Ziel bekommt die Stelle)
        pruef(bool(E.get("ez")) and os.path.exists(ziel) and "s1" in (json.load(open(ziel)).get("stellen") or {}), "F Eingabe-Zaehlung der Stufe beim Treffer eingespielt")
    # D geaenderte Eingabe
    open(eing, "w").write("zwei")
    t2, gr2 = SSC.suchen("stufe_c", cmd, basis)
    pruef(t2 is None and any("eingabe.txt" in x for x in gr2), f"D geaenderte Eingabe = kein Treffer, Grund nennt die Datei ({gr2})")
    # E konkrete Abweichung
    t3, gr3 = SSC.suchen("stufe_c", cmd, dict(basis, RCPARK_NEU="1"))
    pruef(t3 is None and any("RCPARK_NEU" in x for x in gr3), f"E Umgebungsabweichung benannt ({gr3})")
    t4, gr4 = SSC.suchen("stufe_c", cmd + ["--neu"], basis)
    pruef(t4 is None and any("--neu" in x for x in gr4), f"E Befehlsabweichung benannt ({gr4})")
    # G In-place
    Z2 = dict(Z, lesen_vor_schreiben=[aus])
    i2, g2 = VZ.cache_speichern(P, cmd + ["ip"], 0, "x", basis, Z=Z2)
    pruef(not i2 and "In-place" in g2, f"G In-place-Stufe: kein Eintrag aus der Fliessband-Spur ({g2})")
finally:
    shutil.rmtree(w, ignore_errors=True)
print("ALLES GRUEN" if not F else f"{len(F)} ROT"); sys.exit(1 if F else 0)
