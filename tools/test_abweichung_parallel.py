#!/usr/bin/env python3
"""test_abweichung_parallel.py - Fotoschleife des Abweichungsfinders parallel (tools/finder_parallel.py, 18.12.2026 P0-C) == seriell, BITGLEICH.
Synthetisch (Szene wie test_abweichungsfinder: Turm 8 x 8 x 20 m mit Haube, Modell ohne Band, 8 Kameras rundum), CPU, ohne SegFormer.
  P1 seriell (RCPARK_FINDER_PARALLEL=0) gegen 2 Worker: abweichungen.json gleich bis auf laufzeit_s, Befundbilder byte-gleich.
  P2 dasselbe MIT Fremdverdecker (Fotowolke inkl. Mauer vor dem Turm): Worker rufen zkarte/verdeckt per Pipe im Hauptprozess - gleich.
  P3 Wirksamkeit: der Lauf meldet 2 Worker ohne Rueckfall (finder_parallel.LETZTE), Worker-Speicher gemessen.
  P4 Waechter: aendert foto_messen Modulzustand ausserhalb ZUSTAND, bricht die Parallelfassung laut ab (nie still falsch).
  P5 Schalter: 0 = seriell, Zahl = Worker (hoechstens Fotozahl), auto <= MAX_WORKER.
Aufruf: CUDA_VISIBLE_DEVICES= /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_parallel.py   (~30 s)"""
import sys, os, json, glob, math
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import finder_parallel as FP
import test_abweichungsfinder as TA

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def ohne_zeit(p):
    """Inhalt ohne Zeitmessungen (laufzeit_s, kantentiefe.sekunden); Pfade des Ausgabeordners (Bild-Pfade, seg/himmel) auf denselben Namen gebracht."""
    e = json.load(open(p)); e.pop("laufzeit_s", None); (e.get("kantentiefe") or {}).pop("sekunden", None); s = json.dumps(e, sort_keys=True)
    return s.replace(os.path.dirname(os.path.dirname(p)), "<aus>")


def main():
    tmp = __import__("pfade").temp_ordner(prefix="abwf_par_")
    od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
    fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
    obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
               seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
    op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
    json.dump([dict(element="Band z 9.7-10.3", z0=9.7, z1=10.3)], open(os.path.join(od, "elemente.json"), "w"))
    mauer = trimesh.creation.box(extents=[1.0, 6.0, 6.0]); mauer.apply_translation([14.0, 0.0, 3.0])   # Fremdverdecker vor der Wand +x
    welt = trimesh.util.concatenate([TA.turm(), mauer])
    for i in range(8):
        az = 2 * math.pi * i / 8 + 0.3; k = TA.kamera([40 * math.cos(az), 40 * math.sin(az), 3.0 + 20 * (i % 2)]); nr = f"k{i}"
        json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
        im, sky = TA.foto(welt, k); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
        cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
    stl = os.path.join(tmp, "modelle", "stl", "m.stl"); TA.turm(band=False).export(stl)
    wolke = os.path.join(tmp, "wolke.npy"); np.save(wolke, np.asarray(trimesh.sample.sample_surface(welt, 200000, seed=1)[0], np.float32))

    def lauf(name, schalter, extra=()):
        os.environ[FP.SCHALTER] = schalter
        rc = AF.main([op, "--stl", stl, "--root", tmp, "--aus", os.path.join(tmp, "aus", name), "--name", "liste", "--kameras", "8", "--breite", "800",
                      "--ohne_seg", "--bilder", "4", "--elemente", od] + list(extra))
        return rc, dict(FP.LETZTE)

    for teil, extra in (("P1", ["--wolke", "aus"]), ("P2", ["--wolke", wolke])):
        rc_s, L_s = lauf(teil + "_ser", "0", extra); rc_p, L_p = lauf(teil + "_par", "2", extra)
        a_s = os.path.join(tmp, "aus", teil + "_ser", "liste", "abweichungen.json"); a_p = os.path.join(tmp, "aus", teil + "_par", "liste", "abweichungen.json")
        e_s = json.load(open(a_s))
        bs = sorted(os.path.basename(p) for p in glob.glob(os.path.join(tmp, "aus", teil + "_ser", "liste", "bilder", "*")))
        bp = sorted(os.path.basename(p) for p in glob.glob(os.path.join(tmp, "aus", teil + "_par", "liste", "bilder", "*")))
        gleich_b = bs == bp and all(open(os.path.join(tmp, "aus", teil + "_ser", "liste", "bilder", b), "rb").read() == open(os.path.join(tmp, "aus", teil + "_par", "liste", "bilder", b), "rb").read() for b in bs)
        pruef(rc_s == rc_p == 0 and e_s["fotos_gemessen"] >= 6 and len(e_s["befunde"]) > 0 and len(e_s["restkarte"]["zellen"]) > 0,
              f"{teil} Lauf brauchbar: rc {rc_s}/{rc_p}, {e_s['fotos_gemessen']} Fotos, {len(e_s['befunde'])} Befunde, {len(e_s['restkarte']['zellen'])} Restkarten-Zellen")
        js, jp = json.loads(ohne_zeit(a_s)), json.loads(ohne_zeit(a_p))
        anders = sorted(k for k in set(js) | set(jp) if js.get(k) != jp.get(k))
        pruef(ohne_zeit(a_s) == ohne_zeit(a_p), f"{teil} abweichungen.json parallel == seriell (ohne Zeitfelder); abweichende Felder {anders[:6]}"
              + (f" z. B. {str(js.get(anders[0]))[:150]} | {str(jp.get(anders[0]))[:150]}" if anders else ""))
        pruef(gleich_b and len(bs) > 0, f"{teil} Befundbilder byte-gleich ({len(bs)} Dateien)")
        pruef(L_s.get("worker") == 0 and L_p.get("worker") == 2 and L_p.get("seriell_ab") is None and L_p.get("fotos") == 8,
              f"{teil} Wirksamkeit: seriell {L_s.get('worker')} Worker, parallel {L_p.get('worker')} Worker, Rueckfall {L_p.get('seriell_ab')}, Fehler {L_p.get('fehler')}")
        if teil == "P2":
            pruef(any((v or {}).get("pss") for v in L_p["worker_mb"].values()), f"P3 Worker-Speicher gemessen: {L_p['worker_mb']}")
            pruef(L_p.get("verd_rufe", 0) >= 2 * 6, f"P2 Verdecker per Pipe im Hauptprozess gerufen: {L_p.get('verd_rufe')} Aufrufe")
    # P4 Waechter: unbekannter Modulzustand
    echt = AF.foto_messen
    def boese(*a, **k):
        AF.KV_GRUPPEN.append(1); return echt(*a, **k)
    AF.foto_messen = boese
    try:
        try: lauf("P4", "2", ["--wolke", "aus"]); laut = False; txt = "kein Fehler"
        except RuntimeError as ex: laut = "Modulzustand" in str(ex) and "KV_GRUPPEN" in str(ex); txt = str(ex)[:160]
    finally:
        AF.foto_messen = echt; AF.KV_GRUPPEN.clear()
    pruef(laut, f"P4 Waechter: fremder Modulzustand bricht laut ab ({txt})")
    # P5 Schalter
    pruef(FP.worker_zahl(160, {FP.SCHALTER: "0"})[0] == 0 and FP.worker_zahl(160, {FP.SCHALTER: "3"})[0] == 3 and FP.worker_zahl(2, {FP.SCHALTER: "3"})[0] == 2
          and FP.worker_zahl(1, {FP.SCHALTER: "3"})[0] == 0 and FP.worker_zahl(160, {FP.SCHALTER: "auto"})[0] <= FP.MAX_WORKER,
          f"P5 Schalter 0/3/auto: {[FP.worker_zahl(160, {FP.SCHALTER: s})[0] for s in ('0', '3', 'auto')]}")
    os.environ.pop(FP.SCHALTER, None)
    import shutil; shutil.rmtree(tmp, ignore_errors=True)
    print(f"{'FEHLER' if F else 'OK'}: {len(F)} Fehler", flush=True)
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
