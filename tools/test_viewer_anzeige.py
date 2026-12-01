#!/usr/bin/env python3
"""test_viewer_anzeige.py - synthetischer Test (CPU, < 20 s, venv-seg) fuer die Anzeige-Fehlerklasse vom 29.11.2026
"Anzeige verfaelscht das Urteil: Details gehen in Vereinfachung/Beleuchtung unter, und der Startstand ist nicht der beste"
(Nutzer am Handy: "Mir so einen Muell zu zeigen. Keine Konturen, schraeges Dach." - rosa Klumpen ohne Kanten, Startstand = neuester, nicht abgenommener 1129b).

Prueft:
  1 netz_z (gepacktes Anzeige-Netz) ist verlustfrei bis auf cm-Rundung, auch bei int16-Ueberlauf der Differenzen (Ecken > 327 m auseinander)
  2 startstand(): bester abgenommener ('bester ...') schlaegt den neuesten; ohne 'bester' der letzte nicht rote; --start gewinnt
  3 echter Bau (viewer_staende -> viewer_v2_bauen, 3 synthetische STL-Staende, ohne DOM1) -> seite_pruefen gruen: Kanten an, Startstand = bester
    abgenommener (nicht der neueste), Etiketten in DATA, Groesse < 16 MB, nur erlaubte externe Quellen; Vorlage hat Nebeneinander + Kanten-Regler
  4 ROTE PROBE gegen den alten Stand: Vorlage aus git (Commit ae9503e89, vor dem Fix) mit alter Datenform -> seite_pruefen meldet Kanten aus,
    Startstand falsch, Etiketten fehlen, Netz nicht gepackt
  5 JS-Syntax der gebauten Seite (node --check, falls node vorhanden)
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_viewer_anzeige.py      Exit 0 = bestanden.
Verwandt: tools/test_viewer_staende.py (Standliste), tools/test_viewer_v2.py (Kameras/Rahmen). Vorlaeufer: keiner (Anzeige-Inhalt war ungeprueft).
"""
import base64, json, os, re, shutil, struct, subprocess, sys, zlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
import viewer_staende as VS
from viewer_v2_bauen import netz_z
from pfade import temp_ordner

F = []


def pruef(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: F.append(text)


def ent(mvz, mfz):
    dq = np.frombuffer(zlib.decompress(base64.b64decode(mvz)), np.int16).reshape(-1, 3)
    q = np.cumsum(dq, axis=0, dtype=np.int16); d = np.cumsum(np.frombuffer(zlib.decompress(base64.b64decode(mfz)), np.int32).astype(np.int64))
    return q.astype(float) / 100, d.reshape(-1, 3)


def kasten_stl(p, mitte, groesse, kerbe=False):
    """Quader (optional mit Gesims = vorstehende Leiste, ohne Boolesche Operation) als Binaer-STL in mm 1:87."""
    import trimesh
    m = trimesh.creation.box(extents=groesse); m.apply_translation(mitte)
    if kerbe:
        k = trimesh.creation.box(extents=[groesse[0] * 1.1, groesse[1] * 1.1, 0.3]); k.apply_translation([mitte[0], mitte[1], groesse[2] * 0.8]); m = trimesh.util.concatenate([m, k])
    m.apply_scale(1000 / 87); m.export(p)


def main():
    # 1 netz_z verlustfrei, auch mit int16-Ueberlauf
    rng = np.random.default_rng(1); V = np.r_[rng.uniform(-300, 300, (500, 3)), [[-320, 0, 0], [320, 0, 0]]]; Fx = rng.integers(0, len(V), (900, 3))
    mvz, mfz, nv = netz_z(V, Fx); Q, Fq = ent(mvz, mfz)
    pruef(np.allclose(Q[Fq], np.round(V[Fx] * 100) / 100, atol=1e-6), f"netz_z verlustfrei (cm), {nv} Ecken, Differenzen mit int16-Ueberlauf")
    # 2 Startstand
    L = [dict(name="Bestand", abnahme="Bestbild alt"), dict(name="V3", abnahme="Vergleich/Ziel"), dict(name="1129a", abnahme="bester Kettenstand"),
         dict(name="1129b", abnahme="nicht abgenommen: Traufe schief")]
    pruef(VS.startstand(L) == 2, f"Startstand = bester abgenommener (2), nicht der neueste: {VS.startstand(L)}")
    pruef(VS.startstand(L[:2] + L[3:]) == 1, "ohne 'bester': letzter nicht roter")
    pruef(VS.startstand(L, "1129b") == 3, "--start gewinnt")
    pruef([VS.abnahme_klasse(s["abnahme"]) for s in L] == ["info", "ziel", "gut", "rot"], "Abnahme-Klassen info/ziel/gut/rot")
    # 3 echter Bau
    d = temp_ordner("test_viewer_anzeige_"); ob = os.path.join(d, "modelle", "probe"); os.makedirs(ob)
    json.dump(dict(name="Probe", rahmen=dict(mitte_utm=[413000.0, 5317000.0], xhat_utm=[1.0, 0.0], yhat_utm=[0.0, 1.0], gelaende=280.0), stl_massstab=87, stl="s0.stl"), open(os.path.join(ob, "objekt.json"), "w"))
    stl = []
    for i, (kerbe, h) in enumerate(((False, 10), (True, 12), (True, 11))):
        p = os.path.join(d, f"s{i}.stl"); kasten_stl(p, [0, 0, h / 2], [6, 4, h], kerbe); stl.append(p)
    aus = os.path.join(d, "seite.html"); o = ["--objekt", os.path.join(ob, "objekt.json"), "--aus", aus, "--archiv", os.path.join(d, "archiv"), "--ohne_dom1", "--cache", os.path.join(d, "cache")]
    r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "viewer_staende.py"), *o, "--stand", f"Ziel={stl[0]}", "--stand", f"Gut={stl[1]}", "--stand", f"Neu={stl[2]}",
                        "--abnahme", "Ziel=Vergleich/Ziel", "--abnahme", "Gut=bester Kettenstand", "--abnahme", "Neu=nicht abgenommen: Probe"], capture_output=True, text=True, timeout=300)
    pruef(r.returncode == 0 and "SEITENPRUEFUNG gruen" in r.stdout, f"Bau + Seitenpruefung gruen (rc {r.returncode}): {(r.stdout + r.stderr).strip().splitlines()[-1:]}")
    if os.path.exists(aus):
        html = open(aus).read(); D = json.loads(re.search(r"const DATA = (\{.*?\});\n", html, re.S).group(1))
        pruef(D["stand_start"] == 1 and D["staende"][D["stand_start"]]["name"] == "Gut", f"Seite oeffnet mit bestem abgenommenem Stand ('Gut'), nicht dem neuesten: {D['stand_start']}")
        pruef([s["abnahme_klasse"] for s in D["staende"]] == ["ziel", "gut", "rot"], "Etiketten + Klassen in DATA")
        pruef(D.get("kanten_an") is True and 'id="c-k" checked' in html, "Kanten standardmaessig an")
        pruef(all(k in html for k in ('id="b-neben"', "nebenSetzen(", 'id="r-k"', "EdgesGeometry(snetz[i].geometry, kwinkel)", "licht()")), "Vorlage: Nebeneinander, Kanten-Regler, Kameralicht")
        pruef(len(html.encode()) < VS.SEITE_GRENZE_MB * 1e6, f"Groesse {len(html.encode()) / 1e6:.2f} MB < {VS.SEITE_GRENZE_MB} MB")
        # 5 JS-Syntax
        node = shutil.which("node")
        if node:
            js = os.path.join(d, "seite.js"); open(js, "w").write(re.findall(r"<script>(.*?)</script>", html, re.S)[-1])
            k = subprocess.run([node, "--check", js], capture_output=True, text=True); pruef(k.returncode == 0, f"JS-Syntax (node --check): {k.stderr.strip()[:200]}")
        else: print("  (node fehlt: JS-Syntax nicht geprueft)")
    # 4 rote Probe gegen den alten Stand
    alt = subprocess.run(["git", "-C", HIER, "show", "ae9503e89:tools/viewer_v2.tpl.html"], capture_output=True, text=True)
    if alt.returncode == 0:
        Dalt = dict(name="Probe", stand_start=2, staende=[dict(name=n, mv="", mf="") for n in ("Ziel", "Gut", "Neu")])
        p = os.path.join(d, "alt.html"); open(p, "w").write(alt.stdout.replace("/*__DATA__*/null", json.dumps(Dalt)))
        f = VS.seite_pruefen(p); text = " | ".join(f)
        pruef(all(w in text for w in ("Kanten nicht", "startet aus", "ohne Abnahme-Etikett", "nicht gepackt")), f"ROTE PROBE alter Stand erkannt ({len(f)} Fehler): {text[:160]}")
        Dalt["staende"] = [dict(s, abnahme=a, mvz="x") for s, a in zip(Dalt["staende"], ("Vergleich/Ziel", "bester Kettenstand", "nicht abgenommen"))]; Dalt["kanten_an"] = True
        open(p, "w").write(alt.stdout.replace("/*__DATA__*/null", json.dumps(Dalt)))
        text = " | ".join(VS.seite_pruefen(p)); pruef("Startstand 2 (Neu)" in text and "startet aus" in text, f"ROTE PROBE: neuester statt bester Startstand + Kanten-Schalter aus erkannt: {text[:160]}")
    else: pruef(False, "alte Vorlage aus git nicht lesbar (rote Probe fehlt)")
    if F: print(f"ROT: {len(F)} Fehler"); return 1
    print("OK test_viewer_anzeige: gepacktes Netz, Startstand, Etiketten, Kanten an, Groesse, Quellen, rote Probe alter Stand"); return 0


if __name__ == "__main__":
    sys.exit(main())
