#!/usr/bin/env python3
"""test_wolke_wahl.py - 03.12.2026 Befund lage_fremd: Standard-Verdeckungswolke war eine FREMDE Kaufhaus-Wolke (lot2), wirkte bei jedem Objekt mit
rahmen_verschiebung (Schwabentor: Klotz vor dem Tor, 210/723 Teil-Foto-Paare 'wolke-verdeckt'; kaufhaus_gk2: ~1 m versetzt).
Klasse: Verdeckungs-Veto aus einer Wolke ohne Pruefung, ob sie zum Objekt gehoert und dort sitzt. Nutzerentscheid: nur objekteigene Wolke.
Prueft (synthetisch, CPU, ~10 s):
  (1) kein Verbraucher der Verdeckung hat noch einen festen Wolken-Standard (teil_fotoform, flaechen_mass, foto_lokal, wolke_verdeckung_karte, Pod-Dateiliste)
  (2) wolke_wahl.waehlen: keine objekteigene Wolke -> AUS mit Grund; kreis.wolke auf der Flaeche -> AN; 1 m versetzt -> AUS; fremdes Haus daneben -> AUS;
      wolken.json-Quelle rahmen 'modell' -> AN
  (3) teil_fotoform.verdecker_waehlen: Objekt ohne eigene Wolke -> kein Verdecker, Grund in der Wahl (nie still); mit eigener Wolke -> Verdecker
  --echt: zusaetzlich echte Daten (lot2 gegen schwabentor-1122 -> AUS, eigene 'kette'-Wolke -> AN), ~30 s.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_wolke_wahl.py [--echt]   rc 0 = gruen."""
import os, sys, json, tempfile, types
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
LOT2 = "/media/oem/scan/rc-park_null/wolke_gemeinsam/lot2/j_voll_lot2.npy"
fehler = []


def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: fehler.append(text)


# (1) kein fester Standard mehr in den Verbrauchern
for rel in ("teil_fotoform.py", "flaechen_mass.py", "foto_lokal.py", "wolke_verdeckung_karte.py", "pod_mess/dateiliste.py"):
    src = open(os.path.join(HIER, rel)).read()
    pruef("wolke_gemeinsam/lot2/j_voll_lot2.npy" not in src and "wolke_wahl" in src,
          f"(1) {rel}: Verdeckungswolke nur ueber wolke_wahl (kein fester lot2-Standard)")

try:
    import wolke_wahl as WW
except ImportError as e:
    pruef(False, f"(2) tools/wolke_wahl.py fehlt ({e})"); WW = None


def kasten_cloud(lo, hi, n, rng, versatz=(0, 0, 0), rausch=0.03):
    """Punkte auf der Oberflaeche eines Quaders (wie eine dichte Fotowolke auf den Waenden)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float); P = []
    for ax in range(3):
        for s in (lo[ax], hi[ax]):
            q = rng.uniform(lo, hi, (n // 6, 3)); q[:, ax] = s; P.append(q)
    P = np.concatenate(P) + np.asarray(versatz, float) + rng.normal(0, rausch, (6 * (n // 6), 3))
    return P.astype(np.float32)


if WW is not None:
    import trimesh
    rng = np.random.default_rng(0)
    td_basis = "/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else None
    with tempfile.TemporaryDirectory(dir=td_basis) as td:
        os.environ["RCPARK_CACHE_WURZEL"] = os.path.join(td, "cache")
        od = os.path.join(td, "modelle", "obj_t"); os.makedirs(os.path.join(od, "messprotokoll"))
        lo, hi = (-5, -4, 0), (5, 4, 12)                                   # Turm 10 x 8 x 12 m (Meter), STL in mm x 1/87
        m = trimesh.creation.box(extents=np.subtract(hi, lo)); m.apply_translation(np.add(lo, hi) / 2); m.apply_scale(1000.0 / 87)
        stl = os.path.join(td, "obj_t.stl"); m.export(stl)
        tr = [0.0, 0.0, 0.0]
        json.dump({"kamera": {"f_px": 1000, "rahmen_verschiebung": tr}}, open(os.path.join(od, "messprotokoll", "K-a1.json"), "w"))
        eigen = os.path.join(td, "eigen.npy"); np.save(eigen, kasten_cloud(lo, hi, 60000, rng))
        versetzt = os.path.join(td, "versetzt.npy"); np.save(versetzt, kasten_cloud(lo, hi, 60000, rng, versatz=(1.0, 0.6, 0)))
        fremd = os.path.join(td, "fremd.npy"); np.save(fremd, kasten_cloud((-12, -4, 0), (-6.5, 4, 9), 60000, rng))   # Nachbarhaus 1,5 m daneben
        objp = os.path.join(od, "objekt.json")

        def fall(obj, wj=None):
            json.dump(obj, open(objp, "w"))
            if wj is None and os.path.exists(os.path.join(od, "wolken.json")): os.remove(os.path.join(od, "wolken.json"))
            if wj is not None: json.dump(wj, open(os.path.join(od, "wolken.json"), "w"))
            return WW.waehlen(obj, objp, td, stl, WW.rahmen_der_kameras(objp, obj=obj, root=td)[0])

        basis = {"stl": stl, "stl_massstab": 87}
        w = fall(dict(basis)); pruef(w["pfad"] is None and "keine objekteigene" in w["grund"], f"(2a) ohne objekteigene Wolke -> AUS mit Grund ({w['grund'][:80]})")
        w = fall(dict(basis, kreis={"wolke": eigen})); pruef(w["pfad"] == eigen, f"(2b) kreis.wolke auf der Flaeche -> AN ({WW.hinweis(w)[:120]})")
        w = fall(dict(basis, kreis={"wolke": versetzt})); pruef(w["pfad"] is None and "Median" in w["grund"], f"(2c) 1 m versetzt -> AUS ({w['grund'][-110:]})")
        w = fall(dict(basis, kreis={"wolke": fremd})); pruef(w["pfad"] is None, f"(2d) fremdes Haus daneben -> AUS ({w['grund'][-110:]})")
        w = fall(dict(basis), {"quellen": [{"name": "kette", "pfad": eigen, "rahmen": "modell"}]})
        pruef(w["pfad"] == eigen and w["herkunft"] == "wolken.json:kette", f"(2e) wolken.json-Quelle rahmen 'modell' -> AN ({w['herkunft']})")
        w = fall(dict(basis), {"quellen": [{"name": "sfm", "pfad": eigen, "rahmen": "sfm:x"}]})
        pruef(w["pfad"] is None, "(2f) wolken.json-Quelle in fremdem Rahmen (sfm) zaehlt nicht")
        # (2g) Spiegel-Objekt wie dreiervergleich (_dv_<obj>_<pid>: nur objekt.json, masstabelle -> Original-Ordner mit K-Dateien + wolken.json, relativer Pfad)
        os.makedirs(os.path.join(td, "modelle", "obj_t", "sfm"), exist_ok=True); rel = "modelle/obj_t/sfm/punkte.npy"; np.save(os.path.join(td, rel), np.load(eigen))
        json.dump({"quellen": [{"name": "kette", "pfad": rel, "rahmen": "modell"}]}, open(os.path.join(od, "wolken.json"), "w"))
        sd = os.path.join(td, "kode", "modelle", "_dv_obj_t_1"); os.makedirs(sd); sp = os.path.join(sd, "objekt.json")
        so = dict(basis, masstabelle=os.path.join(od, "masstabelle.json")); json.dump(so, open(sp, "w"))
        tr_s = WW.rahmen_der_kameras(sp, ["a1"], so, os.path.join(td, "kode"))[0]
        w = WW.waehlen(so, sp, os.path.join(td, "kode"), stl, tr_s)
        pruef(w["pfad"] == os.path.join(td, rel), f"(2g) Spiegel-Objekt (dreiervergleich): K-Dateien + wolken.json des Originals gefunden ({WW.hinweis(w)[:90]})")
        # (4) Pod-Dateiliste als KOPIE (pod_dreiervergleich kopiert sie nach <aus>/_platz): laedt die objekteigene Wolke hoch, nie lot2
        import shutil, subprocess
        pl = os.path.join(td, "aus", "_platz"); os.makedirs(pl); shutil.copy(os.path.join(HIER, "pod_mess", "dateiliste.py"), pl)
        fd = os.path.join(td, "fotos"); os.makedirs(fd); open(os.path.join(fd, "a1.jpg"), "wb").write(b"x")
        json.dump(dict(basis, fotos_dir=fd), open(objp, "w")); json.dump({"zonen": {"z1": {"fotos": ["a1"]}}}, open(os.path.join(td, "aus", "zonen.json"), "w"))
        r = subprocess.run([sys.executable, "-I", os.path.join(pl, "dateiliste.py"), objp, os.path.join(td, "aus"), HIER, stl], capture_output=True, text=True,
                           env=dict(os.environ, RCPARK_DATEN_WURZEL=os.path.join(td, "daten")))
        L = r.stdout.split("\n")
        pruef(r.returncode == 0 and os.path.join(td, rel) in L and LOT2 not in L, f"(4) Pod-Dateiliste (Kopie) laedt objekteigene Wolke hoch, nie lot2 (rc {r.returncode} {r.stderr.strip()[-120:]})")

        # (3) teil_fotoform waehlt ueber wolke_wahl (gleicher Aufbau, der echte Code)
        try:
            import teil_fotoform as TF
            fn = getattr(TF, "verdecker_waehlen", None)
            pruef(fn is not None, "(3) teil_fotoform.verdecker_waehlen vorhanden (eine Stelle fuer die Wahl)")
            if fn is not None:
                a = types.SimpleNamespace(wolke_verdeckung="an", wolke=None)
                obj = dict(basis); json.dump(obj, open(objp, "w"))
                os.path.exists(os.path.join(od, "wolken.json")) and os.remove(os.path.join(od, "wolken.json"))
                V, w = fn(a, obj, objp, stl, ["a1"], root=td)
                pruef(V is None and w and w.get("pfad") is None and "AUS" in w.get("grund", ""), f"(3a) ohne eigene Wolke: kein Verdecker, Grund sichtbar ({(w or {}).get('grund', '')[:70]})")
                import torch
                if torch.cuda.is_available():
                    obj = dict(basis, kreis={"wolke": eigen}); json.dump(obj, open(objp, "w"))
                    V, w = fn(a, obj, objp, stl, ["a1"], root=td)
                    pruef(V is not None and w["pfad"] == eigen, "(3b) mit eigener Wolke: Verdecker an")
                V, w = fn(types.SimpleNamespace(wolke_verdeckung="aus", wolke=None), obj, objp, stl, ["a1"], root=td)
                pruef(V is None and w.get("grund", "").startswith("abgeschaltet"), "(3c) --wolke_verdeckung aus: kein Verdecker, Grund 'abgeschaltet'")
        except ImportError as e:
            pruef(False, f"(3) teil_fotoform nicht importierbar: {e}")
        os.environ.pop("RCPARK_CACHE_WURZEL", None)

if WW is not None and "--echt" in sys.argv:
    R = "/home/oem/git/rc-park"; objp = f"{R}/modelle/schwabentor-1122/objekt.json"
    if os.path.exists(objp) and os.path.exists(LOT2):
        obj = json.load(open(objp)); stl = f"{R}/{obj['stl']}"; tr = WW.rahmen_der_kameras(objp)[0]
        w = WW.waehlen(obj, objp, R, stl, tr, explizit=LOT2); pruef(w["pfad"] is None, f"(echt) lot2 gegen schwabentor-1122 -> AUS ({w['grund'][-90:]})")
        w = WW.waehlen(obj, objp, R, stl, tr); pruef(w["pfad"] and w["herkunft"].startswith("wolken.json"), f"(echt) eigene Wolke schwabentor-1122 -> {WW.hinweis(w)[:140]}")
    else: print("uebersprungen (echt): Daten fehlen")

print("BESTANDEN" if not fehler else f"FEHLGESCHLAGEN ({len(fehler)})")
sys.exit(0 if not fehler else 1)
