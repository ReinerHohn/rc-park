#!/usr/bin/env python3
"""freiraum_1208.py - ECHTLAUF der Freiraumpruefung aus Sehstrahlen (tools/sehstrahl_freiraum.py) am Schwabentor, 08.12.2026, Zweig freiraum-tor-1208.
Gegenproben (alle zwingend):
  (a) Schein-Koerper N3 Dachfuss Nord (flaechen-orakel-1208, koerper_N3_dachfuss_nord_streng/locker.ply) -> muss 'schein' sein.
  (b) KSR-Koerper am Treppendach (koerper_T_treppendach_locker.ply) -> soll 'schein' sein (sonst ehrlich melden).
  (c) ECHTE Teile aus dem aktuellen STL (Kurzkette kurz_20261208_194055): Dreiecke mit Schwerpunkt in einer Teilkiste werden aus dem Modell genommen
      (Modell OHNE Teil wird gerendert, Fotos zeigen das Teil) -> duerfen NICHT 'schein' sein. Kisten aus elemente.json/bestand.json-Lagen (unten, je Teil).
  (d) synthetischer Schein-Quader in leerer Luft vor der Nordwand -> 'schein'.
  (e) Zeugenfilter vor dem Tor: Zaehlung der ausgeschlossenen Ansichten je Fall (Synthetik 5 px: tools/test_sehstrahl_freiraum.py F4).
Ausgabe: <aus>/freiraum.json (audit-Form: rot/gelb), <aus>/bilder/*.jpg (Foto-Overlay je Zeugen-Kamera + 3D-Seitenbild mit Sehstrahlen).
Aufruf (GPU nur gebucht): JOB_GPU_MB=1500 JOB_RAM_MB=3000 tools/job_warten.sh freiraum-1208 <log> tools/py tools/versuche/freiraum_1208.py --aus ...
"""
import sys, os, json, gc, argparse, time
import numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import verbindung_kanten as VK
import sehstrahl_freiraum as SF

KURZ = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261208_194055/repo"
ORAKEL = "/media/oem/rcdaten/tmp/flaechen_orakel_1208"
# Teilkisten (Modellrahmen, m). Lagen aus elemente.json der Kurzkette (Kegeldach x 1.48 y 22.81 Traufe 11.90 r 1.93 Spitze 14.00; Vorbau f00 z 10.65-11.97
# Ausladung 1.30; Traufkasten Wandkopf z 37.62, Traufe 37.89-37.97; Gesims f01 z 26.85-28.06 Ausladung 0.30; Laterne Pfosten z 46.01.., Haube bis 51.34)
# und bestand.json (f00 o x 3.74, f01 o x -7.94, Laterne Achse -2.13/15.21). ANNAHME: Kisten von Hand um diese gemessenen Lagen gelegt (nur Pruefung).
TEILE = dict(kegeldach_tuermchen=((-0.6, 20.8, 11.85), (3.5, 24.9, 14.05)),
             vorbau_vordach_nord=((3.85, 9.0, 10.6), (5.1, 22.0, 12.1)),
             traufkasten_kranz_nord=((3.0, 9.0, 37.5), (5.2, 21.0, 38.1)),
             gesims_west_f01=((-8.9, 9.0, 26.8), (-7.85, 21.0, 28.1)),
             laterne=((-3.5, 13.9, 46.0), (-0.8, 16.5, 51.4)),
             wand_nord_f00=((3.2, 10.0, 20.0), (3.95, 13.0, 24.0)),
             wand_west_f01=((-8.9, 13.0, 14.0), (-7.6, 16.0, 18.0)))
LUFT = ((5.0, 14.0, 20.0), (6.0, 16.0, 22.0))                       # (d) 1,3 m vor der Nordwand (x 3,74), mitten in der Luft


def laden(a):
    import fotokanten_tor as FK
    mesh = FK.stl_laden(os.path.join(KURZ, "modelle/stl/schwabentor-1122_1-87.stl"), 0.087)   # zentrierung 'achse' = keine Verschiebung
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); root = os.path.dirname(os.path.dirname(os.path.dirname(objp)))
    kams, _ = VK.kameras_laden(objp, obj, root, True); return mesh, kams


def faelle(mesh):
    import trimesh
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
    import flaechen_orakel_1208 as FO
    out = []
    for st in ("streng", "locker"):
        tm, _ = FO.ply_lesen(os.path.join(ORAKEL, f"koerper_N3_dachfuss_nord_{st}.ply")); out.append((f"a_N3_dachfuss_nord_{st}", "schein", tm, None))
    tm, _ = FO.ply_lesen(os.path.join(ORAKEL, "koerper_T_treppendach_locker.ply")); out.append(("b_T_treppendach_locker", "schein", tm, None))
    C = mesh.triangles_center
    for n, (lo, hi) in TEILE.items():
        m = np.all((C >= lo) & (C <= hi), 1); out.append((f"c_{n}", "echt", mesh.submesh([np.nonzero(m)[0]], append=True), m))
    lo, hi = np.array(LUFT); b = trimesh.creation.box(extents=hi - lo); b.apply_translation((lo + hi) / 2); out.append(("d_luft_quader_nord", "schein", b, None))
    return out


def foto_ausschnitt(c, a):
    im = cv2.imread(c["foto"]); s = a["s"]
    if s < 1: im = cv2.resize(im, (int(round(im.shape[1] * s)), int(round(im.shape[0] * s))), interpolation=cv2.INTER_AREA)
    k1 = float(c["k"].get("k1") or 0)
    if k1:
        Km = np.array([[a["f"], 0, a["cx"] + a["ox"]], [0, a["f"], a["cy"] + a["oy"]], [0, 0, 1.0]]); im = cv2.undistort(im, Km, np.array([k1, 0, 0, 0], float), None, Km)
    return im[a["oy"]:a["oy"] + a["h"], a["ox"]:a["ox"] + a["w"]].copy()


def bild_foto(c, a, koerper, p, hinter, pfad, titel):
    """Foto-Ausschnitt: gruen = Fotokanten, rot = Kanten des geprueften Koerpers, BLAU = Endpunkte der Sehstrahlen DURCH den Koerper, die im Foto
    bestaetigt sind (Kamera sieht diese Hintergrundkante = dort ist Luft), grau = Strahlen durch den Koerper ohne Fotokante."""
    im = (foto_ausschnitt(c, a) * 0.55).astype(np.uint8); im[a["Ef"]] = (0, 170, 0)
    E = np.asarray(koerper.vertices)[np.asarray(koerper.edges_unique)]
    u, v, z = VK._projiz(a["R"], a["t"], a["rv"], a["f"], a["cx"], a["cy"], E.reshape(-1, 3)); u = u.reshape(-1, 2); v = v.reshape(-1, 2)
    for i in range(len(E)):
        if np.isfinite(u[i]).all() and np.isfinite(v[i]).all(): cv2.line(im, (int(u[i, 0]), int(v[i, 0])), (int(u[i, 1]), int(v[i, 1])), (0, 0, 255), 1, cv2.LINE_AA)
    uv = p["uv"]; b = p["bestaetigt"]
    for (x, y) in uv[hinter & ~b]: im[y, x] = (150, 150, 150)
    for (x, y) in uv[hinter & b]: cv2.circle(im, (int(x), int(y)), 2, (255, 80, 0), -1)
    sk = max(1.0, 520.0 / max(im.shape[:2])); im = cv2.resize(im, None, fx=sk, fy=sk, interpolation=cv2.INTER_NEAREST)
    for col, dk in (((255, 255, 255), 3), ((0, 0, 0), 1)): cv2.putText(im, titel[:90], (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, col, dk)
    cv2.imwrite(pfad, im); return pfad


def bild_3d(mesh_ohne, koerper, V, pk, r, pfad, titel):
    """Seitenbild (orthogonal, quer zur mittleren Blickrichtung der Zeugen): Modell grau (Punkte), Koerper rot, BLAU = Sehstrahlen der Zeugen-Kameras,
    die den Koerper durchstossen und im Foto bestaetigt enden (letzte 6 m vor dem Endpunkt)."""
    Z = [e for e in r["je_kamera"] if e["zeuge"]] or [e for e in r["je_kamera"] if e["strahlen_hinter"]]; bl = np.mean([e["blick"] for e in Z] or [[1, 0, 0]], 0); bl[2] = 0; bl /= max(np.linalg.norm(bl), 1e-9)
    ex = np.array([-bl[1], bl[0], 0.0]); ez = np.array([0, 0, 1.0]); kb = np.asarray(koerper.bounds); M = kb.mean(0); R_ = max(4.0, 1.6 * float(np.max(kb[1] - kb[0])))
    W = H = 700; sc = W / (2 * R_)
    def pr(X): X = np.asarray(X) - M; return np.stack([W / 2 + sc * (X @ ex), H / 2 - sc * (X @ ez)], -1).astype(int)
    im = np.full((H, W, 3), 255, np.uint8); nah = np.nonzero(np.all(np.abs(mesh_ohne.triangles_center - M) < 1.2 * R_, 1))[0]
    P = mesh_ohne.submesh([nah], append=True).sample(80000) if len(nah) else np.zeros((0, 3)); q = pr(P); m = (q[:, 0] >= 0) & (q[:, 0] < W) & (q[:, 1] >= 0) & (q[:, 1] < H); im[q[m, 1], q[m, 0]] = (170, 170, 170)
    for nr in [e["nr"] for e in sorted(Z, key=lambda e: -e["bestaetigt_hinter"])[:6]]:
        e = next(x for x in r["je_kamera"] if x["nr"] == nr); a = next(x for x in V if x["nr"] == nr); p = pk[nr]; k = np.nonzero(e["_hinter"] & p["bestaetigt"])[0][:25]
        for P_ in p["P"][k]:
            d = a["C"] - P_; d /= np.linalg.norm(d); A_, B_ = pr([P_ + 6.0 * d, P_])
            cv2.line(im, tuple(map(int, A_)), tuple(map(int, B_)), (230, 120, 0), 1, cv2.LINE_AA); cv2.circle(im, tuple(map(int, B_)), 2, (180, 60, 0), -1)
    E = np.asarray(koerper.vertices)[np.asarray(koerper.edges_unique)]
    for a_, b_ in zip(pr(E[:, 0]), pr(E[:, 1])): cv2.line(im, tuple(map(int, a_)), tuple(map(int, b_)), (0, 0, 220), 2, cv2.LINE_AA)
    for col, dk in (((255, 255, 255), 3), ((0, 0, 0), 1)): cv2.putText(im, titel[:95], (5, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, dk)
    cv2.putText(im, "blau = Sehstrahl (Kamera sieht bestaetigte Fotokante dahinter), rot = Koerper, grau = Modell", (5, H - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1)
    cv2.imwrite(pfad, im); return pfad


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--objekt", default="/home/oem/git/rc-park/modelle/schwabentor-1122/objekt.json")
    ap.add_argument("--aus", default="/media/oem/rcdaten/tmp/freiraum_1208"); ap.add_argument("--nur", default=""); ap.add_argument("--max_ansichten", type=int, default=60)
    ap.add_argument("--quelle", default="kanten", choices=("beide", "kanten", "mehrblick"))
    a = ap.parse_args(); os.makedirs(os.path.join(a.aus, "bilder"), exist_ok=True); t0 = time.time()
    import trimesh
    mesh, kams = laden(a); kamd = {c["nr"]: c for c in kams}; print(f"Modell {len(mesh.faces)} Dreiecke, {len(kams)} Kameras, Geraet {SF._geraet()}", flush=True)
    audit = os.path.join(a.aus, "freiraum.json"); tab = []
    for name, soll, koerper, weg in faelle(mesh):
        if a.nur and not any(x in name for x in a.nur.split(",")): continue
        if not len(koerper.faces): print(name, "LEER (keine Dreiecke in der Kiste)", flush=True); continue
        ohne = mesh if weg is None else mesh.submesh([np.nonzero(~weg)[0]], append=True)
        _, ray_fuer = VK.ray_cache(ohne); kasten = SF.kiste(koerper)
        V, stat, _, _, _ = VK.ansichten_fuer(ohne, kams, kasten, ray_fuer, VK.QUELLE_MAX, a.max_ansichten, log=lambda *x: None)
        r = SF.pruefe_teil(koerper, V, quelle=a.quelle); zg = r["zeugenfilter"]
        und_offen = r["ergebnis"] == "ok" or (r["ergebnis"] == "ungesehen" and not SF.UNGESEHEN_SPERRT)   # UND-Tor-Anteil Freiraum (und_tor)
        ok_soll = (not und_offen) if soll == "schein" else und_offen                                   # schein: abgelehnt; echt: besteht
        print(f"{name} (soll {soll}): {SF.kurz(r)} | Ansichten {len(V)}, Zeugenfilter {json.dumps({k: v for k, v in (stat.get('zeugen') or {}).items() if k != 'ausgeschlossen'})} "
              f"| {'PASST' if ok_soll else 'FALSCH'} punkte {r.get('punkte_je_quelle')} ({time.time() - t0:.0f} s)", flush=True)
        r["soll"] = soll; r["passt"] = bool(ok_soll); r["dreiecke"] = int(len(koerper.faces)); r["zeugenfilter_ansichten"] = stat.get("zeugen")
        bl = []
        if name.startswith(("a_N3_dachfuss_nord_streng", "b_", "d_", "c_kegeldach", "c_vorbau")):
            Z = sorted([e for e in r["je_kamera"] if e["zeuge"]] or [e for e in r["je_kamera"] if e["strahlen_hinter"]], key=lambda e: -e["strahlen_hinter"]); g = VK.gruppen(np.array([e["blick"] for e in Z])) if Z else []
            wahl, gesehen = [], {}
            for e, gi in zip(Z, g):
                if gesehen.get(int(gi), 0) >= 2: continue
                gesehen[int(gi)] = gesehen.get(int(gi), 0) + 1; wahl.append(e)
                if len(wahl) >= 5: break
            wahl += [e for e in Z if e not in wahl][:max(0, 4 - len(wahl))]                    # >= 4 Fotos, auch aus derselben Gruppe
            for e in wahl:
                av = next(x for x in V if x["nr"] == e["nr"]); c = kamd[e["nr"]]
                t = f"{name} {e['nr'][:24]} durchsicht {e['durchsicht']} ({e['bestaetigt_hinter']}/{e['strahlen_hinter']}, Zufall {e['zufall_hinter']})"
                bl.append(bild_foto(c, av, koerper, r["_punkte"][e["nr"]], e["_hinter"], os.path.join(a.aus, "bilder", f"{name}__{e['nr'][:40]}.jpg"), t))
            bl.append(bild_3d(ohne, koerper, V, r["_punkte"], r, os.path.join(a.aus, "bilder", f"{name}__3d.jpg"), f"{name}: {SF.kurz(r)}"))
        r["bilder"] = bl; SF.audit_eintragen(audit, name, r); tab.append((name, soll, r["ergebnis"], "UND-Tor offen" if und_offen else "UND-Tor zu", ok_soll, r.get("durchsicht"), r["zeugen"], r["strahlen"]))
        koerper.export(os.path.join(a.aus, f"koerper_{name}.ply")) if name.startswith(("c_", "d_")) else None
        del V, r, ohne, ray_fuer; gc.collect()
    print("ZAEHLTABELLE"); [print("  " + " | ".join(map(str, t))) for t in tab]
    print(f"PASST {sum(t[4] for t in tab)} von {len(tab)}; Dauer {time.time() - t0:.0f} s", flush=True); return 0


if __name__ == "__main__":
    sys.exit(main())
