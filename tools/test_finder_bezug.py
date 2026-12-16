#!/usr/bin/env python3
"""test_finder_bezug.py - FINDER-BEZUG EINFRIEREN + Bauschritte an den Finder (09.12.2026, Planschritt S2, Befund WER163, Folgeauftrag S3).
WARUM: tools/kurzkette.py gab modelle/<obj>/bestand/finder_bezug.json als --bezug an den Finder, aber keine Stufe schrieb ihn -> jede Kurzkette meldete
'RESTKARTE OHNE BEZUG', der gepaarte Restwert-Rueckschritt-Test (findet Lot-/Dach-Rueckschritte, die die Flecken-Summe nicht sieht) lief in keiner Kette.
Und: der Finder bekam die Bauschritte <stl>.schritte.npz nur stillschweigend ueber den Dateinamen (Kurzkette 204451: Generator-Rumpf des Stands ohne
element_ids -> Zuordnung nach Lage, ohne Zeile in der Kurzkette).
Prueft (synthetisch, ohne GPU, < 3 s):
  A tools/restkarte_vergleich.py bezug_schreiben: schreibt aus Finder-Liste mit Restkarte + festem Fotosatz; verweigert laut (alter Bezug bleibt) bei
    fehlender/alter Restkarte, anderem Fotosatz, anderem STL; Laufordner wird zur Finder-Liste aufgeloest; Quelltext ohne Objekt-/Laufliterale.
  B tools/bestenliste_tor.py aufnehmen (Einfrier-Stufe des Bestands, Laufzeit): STL im Laufordner -> finder_bezug.json aus DESSEN Finder-Liste;
    ohne Finder-Liste -> laute Zeile, Bestenliste trotzdem aufgenommen.
  C tools/kurzkette.py finder_liste (Laufzeit, Finder-Attrappe rechnet den echten Vergleich gegen die uebergebene Datei): mit Bezug -> --bezug im
    Aufruf, Zeile 'RESTKARTE ...', Rueckschritt-Attrappe -> 'RUECKSCHRITT (Finder-Restwert', Nullpaar -> gleich; ohne Bezug -> 'RESTKARTE OHNE BEZUG'.
  D Bauschritte: frisch -> '--schritte <stl>.schritte.npz'; aelter als STL -> '--schritte aus' + ELEMENT-ID VERALTET; fehlt -> ELEMENT-ID FEHLT.
  --echt: zusaetzlich auf den echten Finder-Ausgaben (Beweis S2, /media/oem/rcdaten/tmp/restkarte_1209/voll3 + kurz_20261209_204451).
rc 0 gruen, 1 FEHLER."""
import os, sys, json, re, time, shutil, hashlib, inspect
for _k in ("RCPARK_JOB", "RCPARK_RAM_MB", "RCPARK_GPU_MB", "JOB_RAM_MB", "JOB_GPU_MB"): os.environ.pop(_k, None)   # hermetisch: Buchung des umgebenden Jobs gehoert nicht zum Test (16.12.)
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import pfade
import restkarte_vergleich as RV
F = []


def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t)
    if not b: F.append(t)


VOX = 0.8; FOTOS = tuple(f"f{i:02d}" for i in range(30))
rng = np.random.default_rng(3)
BASIS = {(i, j, k): float(rng.uniform(0.5, 1.5)) for i in range(8) for j in range(8) for k in range(30) if i in (0, 7) or j in (0, 7) or k == 29}


def liste(zellen, stl_sha1, rest=0.3, alt_format=False, fotos=FOTOS, fv="v1"):
    sp = ["i", "j", "k", "fehlt_m2", "fehlt_len_m", "zuviel_m2", "zuviel_len_m", "umriss_m2", "n_fotos"]
    Z = [[i, j, k, round(0.5 * v, 6), 10.0, round(0.3 * v, 6), 10.0, round(0.2 * v, 6), 20] for (i, j, k), v in sorted(zellen.items())]
    if alt_format: sp = [s for s in sp if not s.endswith("_len_m")]; Z = [z[:4] + [z[5]] + z[7:] for z in Z]
    return dict(werkzeug="tools/abweichungsfinder.py", finder_version=fv, stl_sha1=stl_sha1, kamera_liste=list(fotos), befunde=[],
                restkarte=dict(vox_m=VOX, spalten=sp, zellen=Z), rest_je_foto={f: dict(rest_m=rest, kam_hash="h") for f in fotos})


def mit(delta):
    z = dict(BASIS)
    for k, v in delta.items(): z[k] = z.get(k, 0.0) + v
    return z


def sha(p): return hashlib.sha1(open(p, "rb").read()).hexdigest()[:16]


def main():
    tmp = pfade.temp_ordner("test_finder_bezug_"); ziel = "obj-x"
    root = os.path.join(tmp, "repo"); od = os.path.join(root, "modelle", ziel); os.makedirs(os.path.join(od, "bestand"))
    json.dump(dict(kamera_liste=list(FOTOS)), open(os.path.join(od, RV.FOTOSATZ_DATEI), "w"))
    bz = os.path.join(od, RV.BEZUG_DATEI)
    # Lauf 1 (wird eingefroren): kurz-Ordner mit STL in repo/modelle/stl und Finder-Liste in finder/liste
    l1 = os.path.join(tmp, "kk", ziel, "kurz_20261209_121041"); s1 = os.path.join(l1, "repo", "modelle", "stl", f"{ziel}_1-87.stl")
    os.makedirs(os.path.dirname(s1)); open(s1, "wb").write(b"stl-1"); os.makedirs(os.path.join(l1, "finder", "liste"))
    q1 = os.path.join(l1, "finder", "liste", "abweichungen.json"); json.dump(liste(BASIS, sha(s1)), open(q1, "w"))

    # A bezug_schreiben
    rc, z = RV.bezug_schreiben(od, l1, s1, "Test")
    B = json.load(open(bz)) if os.path.exists(bz) else {}
    pruef(rc == 0 and z.startswith("FINDER-BEZUG GESCHRIEBEN") and B.get("lauf") == "kurz_20261209_121041" and B.get("stl_sha1") == sha(s1)
          and B.get("restkarte", {}).get("zellen") and len(B.get("rest_je_foto") or {}) == len(FOTOS) and B.get("quelle") == q1,
          f"A1 Laufordner -> Finder-Liste aufgeloest, Bezug mit Restkarte/Restwert/Lauf/STL geschrieben ({z[:120]})")
    vorher = open(bz).read()
    q_alt = os.path.join(tmp, "alt.json"); json.dump(liste(BASIS, sha(s1), alt_format=True), open(q_alt, "w"))
    q_ohne = os.path.join(tmp, "ohne.json"); L_ = liste(BASIS, sha(s1)); L_.pop("restkarte"); json.dump(L_, open(q_ohne, "w"))
    q_fs = os.path.join(tmp, "fs.json"); json.dump(liste(BASIS, sha(s1), fotos=FOTOS + ("zusatz",)), open(q_fs, "w"))
    for q, s, wort, t in ((q_ohne, None, "ohne Restkarte", "A2 Finder vor 09.12. (keine Restkarte)"), (q_alt, None, "erste Fassung", "A3 Restkarte erste Fassung"),
                          (q_fs, None, "Fotosatz anders", "A4 anderer Fotosatz (Finder ohne --kameras_wie, voller Lauf)"),
                          (q1, os.path.join(tmp, "anderes.stl"), "gehoert zu STL", "A5 Finder-Liste eines anderen STL"),
                          (os.path.join(tmp, "nichts"), None, "keine Finder-Liste", "A6 Lauf ohne Finder-Liste")):
        if s: open(s, "wb").write(b"anders")
        rc, z = RV.bezug_schreiben(od, q, s, "Test")
        pruef(rc == 2 and z.startswith("FINDER-BEZUG NICHT GESCHRIEBEN") and wort in z and open(bz).read() == vorher, f"{t} -> laut verweigert, alter Bezug bleibt ({z[:110]})")
    od2 = os.path.join(tmp, "ohne_fs"); os.makedirs(od2)
    rc, z = RV.bezug_schreiben(od2, q1, None, "Test")
    pruef(rc == 2 and "Fotosatz" in z and not os.path.exists(os.path.join(od2, RV.BEZUG_DATEI)), f"A7 ohne festen Fotosatz kein Bezug ({z[:90]})")
    src = "".join(inspect.getsource(f) for f in (RV.bezug_schreiben, RV.bezug_aus_liste, RV.finder_ausgabe_zu))
    src = "\n".join(x.split("#")[0] for x in src.splitlines() if not x.strip().startswith(('"""', "#")))
    pruef(not re.search(r"schwab|martin|kaufhaus|\d{8}_\d{6}|/media/", src), "A8 Quelltext ohne Objekt-/Lauf-/Pfadliterale")

    # B Einfrier-Stufe bestenliste_tor.aufnehmen (Laufzeit)
    import bestenliste_tor as BT
    os.remove(bz)
    l2 = os.path.join(tmp, "kk", ziel, "kurz_20261209_204451"); s2 = os.path.join(l2, "repo", "modelle", "stl", f"{ziel}_1-87.stl")
    os.makedirs(os.path.dirname(s2)); open(s2, "wb").write(b"stl-2"); os.makedirs(os.path.join(l2, "finder", "liste"))
    q2 = os.path.join(l2, "finder", "liste", "abweichungen.json"); json.dump(liste(BASIS, sha(s2)), open(q2, "w"))
    import io, contextlib
    o = io.StringIO()
    with contextlib.redirect_stdout(o): rc = BT.aufnehmen(ziel, "k204451", s2, "Test: Bild neben Bestand angesehen", root=root, ablage=os.path.join(tmp, "ablage"))
    B = json.load(open(bz)) if os.path.exists(bz) else {}
    pruef(rc == 0 and B.get("lauf") == "kurz_20261209_204451" and B.get("stl_sha1") == sha(s2) and "FINDER-BEZUG GESCHRIEBEN" in o.getvalue(),
          f"B1 aufnehmen schreibt finder_bezug.json aus der Finder-Liste des Laufs, in dem das STL liegt ({o.getvalue().strip().splitlines()[-1][:110]})")
    s3 = os.path.join(tmp, "lose.stl"); open(s3, "wb").write(b"stl-3"); o = io.StringIO()
    with contextlib.redirect_stdout(o): rc = BT.aufnehmen(ziel, "lose", s3, "Test: Bild neben Bestand angesehen", root=root, ablage=os.path.join(tmp, "ablage"))
    L = json.load(open(BT.liste_pfad(ziel, root)))
    pruef(rc == 0 and any(r["name"] == "lose" for r in L["referenzen"]) and "FINDER-BEZUG NICHT GESCHRIEBEN" in o.getvalue() and json.load(open(bz)).get("lauf") == "kurz_20261209_204451",
          "B2 STL ohne Finder-Liste: Bestenliste aufgenommen, Bezug laut NICHT geschrieben, alter Bezug bleibt")
    o = io.StringIO()
    with contextlib.redirect_stdout(o): rc = BT.aufnehmen(ziel, "lose2", s3, "Test: Bild neben Bestand angesehen", root=root, ablage=os.path.join(tmp, "ablage"), finder=q1)
    pruef("gehoert zu STL" in o.getvalue(), "B3 --finder einer Liste zu anderem STL -> verweigert (kein Bezug aus fremdem Lauf)")
    import bauteil_schleife as BS
    s_bs = inspect.getsource(BS.einfrieren)
    pruef("RV.bezug_schreiben(Z," in s_bs and s_bs.index("RV.bezug_schreiben") < s_bs.index("_kopie(os.path.realpath(Z)"),
          "B4 einfrieren (voller Lauf) versucht den Bezug VOR dem Kopieren von modelle/<obj> (laut, wenn Fotosatz anders)")

    # C kurzkette.finder_liste mit Bezug (Finder-Attrappe rechnet den ECHTEN Vergleich gegen die Datei hinter --bezug)
    import kurzkette as KK
    aus = os.path.join(tmp, "aus"); os.makedirs(aus); os.makedirs(os.path.join(od, "audit"), exist_ok=True)
    stl = os.path.join(tmp, "neu.stl"); open(stl, "wb").write(b"neu"); open(stl + ".schritte.npz", "wb").write(b"x")
    band = dict(zelle_m2=2.0, fleck_m2=2.0, summe_m2=5.0, rest_m=0.05)
    def finder(neu_zellen, rest=0.3, fv="v1"):
        def lauf_fn(cmd, a):
            lauf_fn.cmd = cmd; J = liste(neu_zellen, sha(stl), rest=rest, fv=fv)
            if "--bezug" in cmd: J["restkarte_vergleich"] = RV.vergleich(cmd[cmd.index("--bezug") + 1], J, band)
            os.makedirs(os.path.join(a, "liste"), exist_ok=True); json.dump(J, open(os.path.join(a, "liste", "abweichungen.json"), "w")); return 0
        return lauf_fn
    ctx = dict(ziel=ziel, repo=root, R=root, aus=aus, stl=stl, P={}, env={})
    dach = {(i, j, 29): 1.5 for i in range(2, 5) for j in range(2, 5)}
    for name, zellen, rest, erw in (("Nullpaar (gleiches Modell)", BASIS, 0.3, "gleich"), ("Dach-Rueckschritt-Attrappe", mit(dach), 0.3, "schlechter"),
                                    ("Lot-Attrappe (verteilt, Restwert je Foto)", BASIS, 0.4, "schlechter")):
        fn = finder(zellen, rest); r, i = KK.finder_liste(ctx, lauf_fn=fn)
        rk = i.get("restkarte", "")
        pruef("--bezug" in fn.cmd and fn.cmd[fn.cmd.index("--bezug") + 1] == bz and "OHNE BEZUG" not in rk and f"Urteil {erw}" in rk.replace("-> " + erw, "Urteil " + erw)
              and (rk.startswith("RUECKSCHRITT (Finder-Restwert") == (erw == "schlechter")), f"C {name}: --bezug {os.path.basename(bz)}, Zeile '{rk[:150]}'")
    r, i = KK.finder_liste(ctx, lauf_fn=finder(BASIS, fv="v2"))
    pruef("FINDER-CODE GEWECHSELT (Bezug v1, Lauf v2)" in i.get("restkarte", ""), "C5 Bezug mit anderem Finder-Code -> laut in der Zeile (anderes Lineal)")
    r, i = KK.finder_liste(ctx, lauf_fn=finder(BASIS))
    pruef("FINDER-CODE" not in i.get("restkarte", ""), "C6 gleicher Finder-Code -> kein Hinweis")
    os.remove(bz); fn = finder(BASIS); r, i = KK.finder_liste(ctx, lauf_fn=fn)
    pruef("--bezug" not in fn.cmd and i.get("restkarte", "").startswith("RESTKARTE OHNE BEZUG"), "C4 Gegenprobe ohne Bezug: kein --bezug, laute Zeile RESTKARTE OHNE BEZUG")

    # D Bauschritte
    pruef(fn.cmd[fn.cmd.index("--schritte") + 1] == stl + ".schritte.npz" if "--schritte" in fn.cmd else False, "D1 frische <stl>.schritte.npz ausdruecklich an den Finder")
    alt_t = time.time() - 3600; os.utime(stl + ".schritte.npz", (alt_t, alt_t))
    a_, z_ = KK.finder_schritte(stl)
    pruef(a_ == ["--schritte", "aus"] and z_.startswith("ELEMENT-ID VERALTET"), f"D2 npz aelter als STL (anderer Bau) -> aus + laut ({z_[:60]})")
    os.remove(stl + ".schritte.npz"); a_, z_ = KK.finder_schritte(stl); r, i = KK.finder_liste(ctx, lauf_fn=finder(BASIS))
    pruef(a_ == [] and "ELEMENT-ID FEHLT" in i.get("zeile", ""), f"D3 keine npz (Generator-Rumpf des Stands ohne element_ids) -> Zeile in der Kurzkette ({z_[:70]})")

    if "--echt" in sys.argv: echt(tmp)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"test_finder_bezug: {len(F)} Fehler"); return 1 if F else 0


def echt(tmp):
    """Beweis S2 auf echten Finder-Ausgaben (gleicher fester Fotosatz, 160 Kameras): Bezug aus 121041 einfrieren, dann Nullpaar / Attrappen / 204451."""
    V = "/media/oem/rcdaten/tmp/restkarte_1209/voll3"; K = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261209_204451/finder/liste/abweichungen.json"
    od = os.path.join(tmp, "echt", "modelle", "schwabentor-1122"); os.makedirs(os.path.join(od, "bestand"))
    shutil.copy(os.path.join(os.path.dirname(HIER), "modelle", "schwabentor-1122", RV.FOTOSATZ_DATEI), os.path.join(od, RV.FOTOSATZ_DATEI))
    if not os.path.exists(os.path.join(V, "121041", "abweichungen.json")): pruef(False, f"ECHT NICHT PRUEFBAR: {V}/121041 fehlt"); return
    rc, z = RV.bezug_schreiben(od, os.path.join(V, "121041", "abweichungen.json"), None, "Beweis S2", lauf="kurz_20261209_121041"); print("  " + z)
    bz = os.path.join(od, RV.BEZUG_DATEI); pruef(rc == 0, "E0 Bezug aus echtem 121041 geschrieben")
    for n, erw in (("154955", "gleich"), ("121041", "gleich"), ("attrappe_dach", "schlechter"), ("attrappe_lot", "schlechter")):
        r = RV.vergleich(bz, os.path.join(V, n, "abweichungen.json"))
        pruef(r["urteil"] == erw, f"E {n}: {r['urteil']} (erwartet {erw}) | {r['text'][:230]}")
    if os.path.exists(K):
        rc, z = RV.bezug_schreiben(od, K, None, "Beweis S2"); print("  " + z)
        r = RV.vergleich(os.path.join(od, RV.BEZUG_DATEI), K)
        pruef(rc == 0 and r["urteil"] == "gleich" and not r["flecken"], f"E 204451 gegen eigenen Bezug: {r['urteil']} | {r['text'][:160]}")
        r = RV.vergleich(os.path.join(V, "121041", "abweichungen.json"), K)
        pruef(any("FINDER-CODE GEWECHSELT" in h for h in r.get("hinweis") or []), f"E 121041 -> 204451 (anderer Finder-Code): laut vermerkt | {r['urteil']} {r['text'][-160:]}")


if __name__ == "__main__":
    sys.exit(main())
