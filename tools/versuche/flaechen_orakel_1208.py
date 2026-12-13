#!/usr/bin/env python3
"""flaechen_orakel_1208.py - Versuch 08.12.2026 (Zweig flaechen-orakel-1208): traegt 'LINIEN -> FLAECHEN' aus TRIANGULIERTEN 3D-FOTOKANTEN?
NUR TEST. Testorakel CGAL KSR (GPL, /media/oem/scan/cgal_ksr/work/b/ksr_run) laeuft als externes Programm, nichts davon geht ins Produkt.
OBERSTE REGEL: Gestalt nur aus Fotokanten - Eingabe sind ausschliesslich Fotokanten-Segmente (verbindung_kanten-Messung), keine Wolke/LoD2.

Modus 'segmente': je Kiste (Treppendach + 4 Nullkontrollen wie kamera_zeugen_1208) alle Ansichten (alle Kameras, Zeugenfilter an), Hypothesen = Strecken
  zwischen Rasterpunkten der GANZEN Kiste (nicht nur Bruecken), Stuetzung = unerklaerte (Modellkanten abgezogen, MODELL_MODUS pauschal) richtungstreue
  Fotokanten mit Textur-Gegenprobe (verbindung_kanten.stuetzung), Auswahl nach Wert + NMS, Verfeinerung, Bewertung -> segmente.json (streng = ok wie
  verbindung_kanten, locker = >= 3 Fotos aus >= 2 Gruppen, Quote >= 0,3).
Modus 'orakel': Segmente -> Ebenen aus koplanaren Segmentpaaren -> Punkte mit Normalen (zur Kamera) -> ksr_run -> koerper_<stufe>.ply.
Modus 'pruefen': Koerper rueckprojiziert (Kanten-F1 mit/ohne je Foto, Zeugen), Volumen, wasserdicht, Luftanteil; Bilder rot=Koerper/Modell, gruen=Fotokanten.
Aufruf: tools/py tools/versuche/flaechen_orakel_1208.py <modus> --objekt .. --stl .. --abweichungen .. --aus <ordner> [--nur T_treppendach]
"""
import sys, os, json, argparse, time, gc, subprocess, math
import numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import verbindung_kanten as VK

NULL = dict(N1_nordwand_uhr_torbogen=(3.6, 15.0, 8.6), N2_westwand_mitte=(-4.0, 21.1, 20.0), N3_dachfuss_nord=(3.6, 15.0, 37.8),
            N4_dachfuss_west=(-3.0, 21.3, 37.8))
REF = ("eigen__eigen__IMG_20261123_153501", "eigen__eigen__IMG_20261123_153212")
RASTER_M = 0.3; L_MAX = 3.0; VERSUCHE = 40; KSR = "/media/oem/scan/cgal_ksr/work/b/ksr_run"
LAMBDA = 0.3; KOPLANAR_M = 0.05;  # LAMBDA: Synthetik Satteldach 0,2/0,35 -> Volumen 3,901 (wahr 3,9), 0,5 -> Dach fehlt, 0,7 -> leer
ECKE_M = 0.35; PARALLEL_ABSTAND_M = 1.5; DICHTE_M = 0.04


def laden(a):
    import fotokanten_tor as FK
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); root = os.path.dirname(os.path.dirname(os.path.dirname(objp)))
    mesh = FK.stl_laden(a.stl, obj.get("stl_massstab", 87) / 1000.0)
    if obj.get("zentrierung", "huelle") == "huelle":
        c = mesh.bounds.mean(0); mesh.apply_translation(-np.array([c[0], c[1], mesh.bounds[0, 2]]))
    B_ = [b for b in json.load(open(a.abweichungen))["befunde"] if b["art"] in ("fehlt_kante", "versetzt", "fehlt_umriss", "umriss_innen")]
    fl = min(B_, key=lambda b: np.linalg.norm(np.array(b["mitte"]) - np.array([0.91, 21.34, 13.17])))
    kisten = [("T_treppendach", VK.kasten_aus_fleck(fl, 1.5))] + [(k, VK.kasten_aus_fleck(dict(mitte=list(m)), 1.5)) for k, m in NULL.items()]
    if a.nur: kisten = [k for k in kisten if k[0] in a.nur.split(",")]
    return objp, obj, root, mesh, kisten


def ansichten(objp, obj, root, mesh, kasten, kams=None, ray_fuer=None):
    VK.ZEUGEN_FILTER = True
    if kams is None: kams, _ = VK.kameras_laden(objp, obj, root, True)
    if ray_fuer is None: _, ray_fuer = VK.ray_cache(mesh)
    V, stat, vor, frei, abg = VK.ansichten_fuer(mesh, kams, kasten, ray_fuer, VK.QUELLE_MAX, VK.MAX_ANSICHTEN, log=lambda *x: None)
    return VK.zeugen_filtern(V)[0], stat, kams, ray_fuer


def segmente_kiste(mesh, kasten, V, log=print):
    t0 = time.time(); lo, hi = kasten
    ax = [np.arange(lo[i] + RASTER_M / 2, hi[i], RASTER_M) for i in range(3)]
    P = np.array(np.meshgrid(*ax, indexing="ij")).reshape(3, -1).T
    i, j = np.triu_indices(len(P), 1); L = np.linalg.norm(P[i] - P[j], axis=1); m = (L >= VK.L_MIN) & (L <= L_MAX); A, B = P[i[m]], P[j[m]]
    log(f"  {len(P)} Rasterpunkte, {len(A)} Hypothesen ({time.time() - t0:.0f} s)")
    A, B = VK._vor(V, A, B, n_vor=24, behalten=8000)
    S, An = VK.stuetzung(V, A, B, gegen=False); Bw = VK.bewerten(S, An, V)
    lock = (Bw["n_stuetz"] >= VK.FOTOS_MIN) & (Bw["quote"] >= 0.3)
    Bw2 = dict(Bw, ok=lock)                                      # Vorauswahl locker, Endurteil je Strecke unten (streng/locker)
    sel = VK._waehlen(A, B, Bw2, maxn=VERSUCHE); log(f"  Vorauswahl: {int(lock.sum())} locker ok, {len(sel)} Versuche ({time.time() - t0:.0f} s)")
    O = VK.Oberflaeche(mesh, kasten); out = []
    for k in sel:
        a, b = VK.verfeinern(V, A, B, k)
        if any(VK._selbe_kante(a, b, np.array(o["a"]), np.array(o["b"])) for o in out): continue
        S1, An1 = VK.stuetzung(V, a[None], b[None]); W = VK.bewerten(S1, An1, V)
        ns, nt, q, ng = int(W["n_sicht"][0]), int(W["n_stuetz"][0]), float(W["quote"][0]), int(W["n_gruppen"][0])
        if not (nt >= VK.FOTOS_MIN and ng >= 2 and q >= 0.3): continue
        st = np.nonzero(W["st"][0])[0]; d, au = O.abstand(np.array([a, b, 0.5 * (a + b)]))
        out.append(dict(a=a.round(3).tolist(), b=b.round(3).tolist(), laenge_m=round(float(np.linalg.norm(a - b)), 3), n_sicht=ns, n_stuetz=nt, quote=round(q, 3),
                        n_gruppen=ng, streng=bool(W["ok"][0]), luft=round(float(VK.luft_anteil(O, a[None], b[None])[0]), 2),
                        abstand_modell_m=[round(float(x), 3) for x in d], kamera_mitte=np.mean([V[s]["C"] for s in st], 0).round(2).tolist(),
                        fotos=[V[s]["nr"] for s in st]))
    log(f"  {len(out)} Segmente ({sum(o['streng'] for o in out)} streng) ({time.time() - t0:.0f} s)")
    return out


def modus_segmente(a):
    objp, obj, root, mesh, kisten = laden(a); kams = ray_fuer = None
    pf = os.path.join(a.aus, "segmente.json"); erg = json.load(open(pf)) if os.path.exists(pf) else {}
    for name, kasten in kisten:
        print(f"== {name} Kiste {kasten.round(2).tolist()}", flush=True); t0 = time.time()
        V, stat, kams, ray_fuer = ansichten(objp, obj, root, mesh, kasten, kams, ray_fuer)
        print(f"  {len(V)} Zeugen-Ansichten ({time.time() - t0:.0f} s)", flush=True)
        seg = segmente_kiste(mesh, kasten, V, log=lambda s: print(s, flush=True))
        erg[name] = dict(kasten=kasten.round(3).tolist(), ansichten=len(V), segmente=seg)
        json.dump(erg, open(pf, "w"), indent=1, default=float); del V; gc.collect()
    return 0


# ------------------------------------------------------------ Orakel-Eingabe: Ebenen aus Segmentpaaren -> Punkte mit Normalen
def flecken(seg):
    """Je koplanares Segmentpaar (Ecke <= ECKE_M oder parallel <= PARALLEL_ABSTAND_M) ein Flaechenstueck = konvexe Huelle der 4 Enden.
    Normale zur mittleren stuetzenden Kamera (Kameras sehen die Aussenseite). -> Liste (Punkte, Normale)."""
    out = []
    for i in range(len(seg)):
        for j in range(i + 1, len(seg)):
            a1, b1, a2, b2 = (np.array(seg[i]["a"]), np.array(seg[i]["b"]), np.array(seg[j]["a"]), np.array(seg[j]["b"]))
            d1, d2 = (b1 - a1) / np.linalg.norm(b1 - a1), (b2 - a2) / np.linalg.norm(b2 - a2); n = np.cross(d1, d2)
            par = np.linalg.norm(n) < math.sin(math.radians(10))
            if par:
                w = 0.5 * (a2 + b2) - 0.5 * (a1 + b1); w -= (w @ d1) * d1
                if np.linalg.norm(w) < 0.1 or np.linalg.norm(w) > PARALLEL_ABSTAND_M: continue
                n = np.cross(d1, w)
            else:
                E1, E2 = np.array([a1, b1]), np.array([a2, b2])
                if min(np.linalg.norm(E1[:, None] - E2[None], axis=2).min(), 9) > ECKE_M: continue
            n /= np.linalg.norm(n); Q = np.array([a1, b1, a2, b2])
            if np.abs((Q - a1) @ n).max() > KOPLANAR_M: continue
            Cm = 0.5 * (np.array(seg[i]["kamera_mitte"]) + np.array(seg[j]["kamera_mitte"]))
            if (Cm - Q.mean(0)) @ n < 0: n = -n
            u = d1; v = np.cross(n, u); q2 = np.c_[(Q - a1) @ u, (Q - a1) @ v]
            hull = cv2.convexHull(q2.astype(np.float32)).reshape(-1, 2)
            if cv2.contourArea(hull) < 0.05: continue
            g0, g1 = q2.min(0), q2.max(0); gu, gv = np.meshgrid(np.arange(g0[0], g1[0], DICHTE_M), np.arange(g0[1], g1[1], DICHTE_M))
            G = np.c_[gu.ravel(), gv.ravel()]; ins = np.array([cv2.pointPolygonTest(hull, (float(x), float(y)), False) >= 0 for x, y in G])
            X = a1 + G[ins, :1] * u + G[ins, 1:] * v
            if len(X): out.append((X, n, (i, j)))
    return out


def ply_lesen(p):
    """CGAL-Polygonsuppe (binaer, double xyz, Liste uchar/int) -> trimesh (Faecher-Triangulierung der konvexen Polygone, Eckpunkte verschmolzen)."""
    import trimesh
    raw = open(p, "rb").read(); k = raw.index(b"end_header\n") + len(b"end_header\n"); kopf = raw[:k].decode("latin1").split("\n")
    nv = int(next(l for l in kopf if l.startswith("element vertex")).split()[-1]); nf = int(next(l for l in kopf if l.startswith("element face")).split()[-1])
    if "ascii" in kopf[1]:
        z = raw[k:].decode().split("\n"); Vx = np.array([[float(x) for x in z[i].split()[:3]] for i in range(nv)])
        Fl = [[int(x) for x in z[nv + i].split()[1:]] for i in range(nf)]
    else:
        Vx = np.frombuffer(raw, "<f8", nv * 3, k).reshape(nv, 3); o = k + nv * 24; Fl = []
        for _ in range(nf):
            n = raw[o]; Fl.append(np.frombuffer(raw, "<i4", n, o + 1).tolist()); o += 1 + 4 * n
    T = [[f[0], f[i], f[i + 1]] for f in Fl for i in range(1, len(f) - 1)]
    m = trimesh.Trimesh(Vx, np.array(T, int), process=True); m.merge_vertices(digits_vertex=5); m.fix_normals(); return m, len(Fl)


def geschlossen(m):
    """Geschlossen trotz T-Stoessen der Polygonsuppe (trimesh.is_watertight sagt dort nein): Divergenz-Volumen haengt nur bei geschlossener Flaeche nicht
    vom Ursprung ab -> Volumen bei Verschiebung um 100 m gleich (<= 0,1 %)."""
    v0 = float(m.volume); m2 = m.copy(); m2.apply_translation([100.0, -70.0, 50.0]); v1 = float(m2.volume)
    return bool(abs(v0) > 1e-6 and abs(v1 - v0) <= 1e-3 * abs(v0) + 1e-6)


def ausduennen(X, N, v=DICHTE_M, rausch=0.005):
    """Doppelte Punkte koplanarer Flecken entfernen + 5 mm Rauschen (KSR stuerzt auf exakt doppelten/koplanaren Punkten ab, Synthetik 08.12.)."""
    k = np.floor(X / v).astype(np.int64); _, u = np.unique(k, axis=0, return_index=True)
    return X[u] + np.random.default_rng(0).normal(0, rausch, (len(u), 3)), N[u]


def modus_orakel(a):
    erg = json.load(open(os.path.join(a.aus, "segmente.json"))); res = {}
    pr = os.path.join(a.aus, "orakel.json"); res = json.load(open(pr)) if os.path.exists(pr) else {}
    for name, d in erg.items():
        if a.nur and name not in a.nur.split(","): continue
        r = {}
        for stufe in ("streng", "locker"):
            seg = [s for s in d["segmente"] if s["streng"] or stufe == "locker"]; F = flecken(seg)
            rr = dict(segmente=len(seg), flecken=len(F))
            if not F: rr["ergebnis"] = "keine koplanaren Segmentpaare -> kein Orakel-Eingang"; r[stufe] = rr; continue
            X = np.vstack([f[0] for f in F]); N = np.vstack([np.repeat(f[1][None], len(f[0]), 0) for f in F]); X, N = ausduennen(X, N); rr["punkte"] = int(len(X))
            pin = os.path.join(a.aus, f"ein_{name}_{stufe}.ply"); pout = os.path.join(a.aus, f"koerper_{name}_{stufe}.ply")
            with open(pin, "w") as fh:
                fh.write(f"ply\nformat ascii 1.0\nelement vertex {len(X)}\nproperty double x\nproperty double y\nproperty double z\n"
                         "property double nx\nproperty double ny\nproperty double nz\nend_header\n")
                for x, n in zip(X, N): fh.write(f"{x[0]:.4f} {x[1]:.4f} {x[2]:.4f} {n[0]:.4f} {n[1]:.4f} {n[2]:.4f}\n")
            if os.path.exists(pout): os.remove(pout)
            for g in ("1", "0"):                                            # 1 = reconstruct_with_ground, 0 = ohne Bodenannahme
                p = subprocess.run([KSR, pin, pout, str(LAMBDA), "0.03", "50", "1", g], capture_output=True, text=True, timeout=900)
                rr[f"ksr_g{g}"] = " | ".join(l for l in (p.stdout + p.stderr).split("\n") if l and not l.startswith(("ERROR", "face not")))[-200:]
                if p.returncode == 0 and os.path.exists(pout): rr["boden"] = g; break
            if not os.path.exists(pout): rr["ergebnis"] = "KSR ohne Flaechen"; r[stufe] = rr; continue
            tm, npoly = ply_lesen(pout); rr.update(polygone=npoly, dreiecke=int(len(tm.faces)), wasserdicht=geschlossen(tm), volumen_m3=round(float(abs(tm.volume)), 3),
                                                                       ausdehnung_m=(tm.bounds[1] - tm.bounds[0]).round(2).tolist())
            r[stufe] = rr; print(name, stufe, rr, flush=True)
        res[name] = r; json.dump(res, open(pr, "w"), indent=1, default=float)
    return 0


# ------------------------------------------------------------ Gegenprobe: Rueckprojektion + Bilder
def mesh_fn(m):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    cache = {}
    def f(rv):
        k = tuple(np.round(np.asarray(rv, float), 6))
        if k not in cache:
            m_ = m.copy(); m_.apply_translation(np.asarray(k)); cache[k] = (RayMeshIntersector(m_), m_)
        return cache[k]
    return f


def bild(c, kasten, mesh, neu, seg, pfad, titel):
    """Ausschnitt um die Kiste: links ohne, rechts mit Koerper; rot = Modellkanten (mit Koerper), gruen = Fotokanten, gelb = Eingabesegmente."""
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    teile = []
    for m in (mesh, neu):
        rv = np.asarray(c["k"].get("rahmen_verschiebung") or [0, 0, 0], float); m_ = m.copy(); m_.apply_translation(rv)
        gross = np.vstack([kasten.mean(0) - 0.8 * (kasten[1] - kasten[0]), kasten.mean(0) + 0.8 * (kasten[1] - kasten[0])])
        alt = VK.BOX_PX; VK.BOX_PX = 600
        try: v_, g = VK.ansicht("bild", c["k"], c["foto"], RayMeshIntersector(m_), m_, gross)
        finally: VK.BOX_PX = alt
        if v_ is None: return g
        im = cv2.imread(c["foto"]); s = v_["s"]; W, H = int(round(im.shape[1] * s)), int(round(im.shape[0] * s))
        im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA) if s < 1 else im
        k1 = float(c["k"].get("k1") or 0)
        if k1:
            Km = np.array([[v_["f"], 0, v_["cx"] + v_["ox"]], [0, v_["f"], v_["cy"] + v_["oy"]], [0, 0, 1.0]]); im = cv2.undistort(im, Km, np.array([k1, 0, 0, 0], float), None, Km)
        im = (im[v_["oy"]:v_["oy"] + v_["h"], v_["ox"]:v_["ox"] + v_["w"]] * 0.6).astype(np.uint8)
        im[v_["Ef"]] = (0, 220, 0); im[v_["Em"]] = (0, 0, 255)
        for s_ in seg:
            u, vv, _ = VK._projiz(v_["R"], v_["t"], v_["rv"], v_["f"], v_["cx"], v_["cy"], np.array([s_["a"], s_["b"]]))
            if np.isfinite(u).all(): cv2.line(im, (int(u[0]), int(vv[0])), (int(u[1]), int(vv[1])), (0, 255, 255), 1)
        teile.append(im)
    h = min(t.shape[0] for t in teile); out = np.hstack([t[:h] for t in teile])
    cv2.putText(out, titel[:110], (5, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 2); cv2.putText(out, titel[:110], (5, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)
    cv2.imwrite(pfad, out); return pfad


def modus_pruefen(a):
    import trimesh
    objp, obj, root, mesh, kisten = laden(a); res = json.load(open(os.path.join(a.aus, "orakel.json"))); seg_all = json.load(open(os.path.join(a.aus, "segmente.json")))
    pp = os.path.join(a.aus, "pruefen.json"); out = json.load(open(pp)) if os.path.exists(pp) else {}; kams = ray_fuer = None
    os.makedirs(os.path.join(a.aus, "bilder"), exist_ok=True); f_alt = mesh_fn(mesh)
    for name, kasten in kisten:
        r = res.get(name, {}); stufen = [s for s in ("streng", "locker") if os.path.exists(os.path.join(a.aus, f"koerper_{name}_{s}.ply"))]
        if not stufen: out[name] = dict(koerper=0, grund="kein Koerper"); print(name, "kein Koerper", flush=True); continue
        V, stat, kams, ray_fuer = ansichten(objp, obj, root, mesh, kasten, kams, ray_fuer)
        f0, n0, F0 = VK.kanten_f1(V, f_alt); O = VK.Oberflaeche(mesh, kasten); out[name] = dict(f1_ohne=round(f0, 4), ansichten=n0)
        for st in stufen:
            tm, _ = ply_lesen(os.path.join(a.aus, f"koerper_{name}_{st}.ply"))
            X = tm.sample(3000) if len(tm.faces) else np.zeros((0, 3)); d, au = O.abstand(X); luft = float(((d >= VK.LUFT_M) & au).mean()) if len(X) else 0.0
            neu = trimesh.util.concatenate([mesh, tm]); f1, _, F1 = VK.kanten_f1(V, mesh_fn(neu))
            dd = F1 - F0; m = np.isfinite(dd) & (np.abs(dd) > 1e-4); besser = int((dd[m] > 0).sum()); n_ = int(m.sum())
            tor = bool(f1 > f0 and n_ > 0 and besser >= 0.5 * n_)
            out[name][st] = dict(f1_mit=round(f1, 4), fotos_besser=besser, fotos_geaendert=n_, tor=tor, flaechen=int(len(tm.faces)), wasserdicht=geschlossen(tm), volumen_m3=round(float(abs(tm.volume)), 3), luft_anteil_oberflaeche=round(luft, 3))
            print(name, st, out[name][st], "ohne", round(f0, 4), flush=True)
            if name == "T_treppendach" or tor:                                 # Bilder: >= 6 Fotos aus >= 3 Sehgruppen + Referenzen
                g = VK.gruppen(np.array([v["blick"] for v in V])); wahl = []; gesehen = {}
                for k in np.argsort(-np.nan_to_num(np.abs(dd), nan=0)):
                    if gesehen.get(int(g[k]), 0) >= 2: continue
                    gesehen[int(g[k])] = gesehen.get(int(g[k]), 0) + 1; wahl.append(int(k))
                    if len(wahl) >= 8: break
                namen = [V[k]["nr"] for k in wahl] + [c["nr"] for c in kams if any(c["nr"].startswith(x) for x in REF)]
                seg = [s for s in seg_all[name]["segmente"] if s["streng"] or st == "locker"]; bl = []
                for nr in dict.fromkeys(namen):
                    c = next((c for c in kams if c["nr"] == nr), None)
                    if c is None or not c.get("foto"): continue
                    k = next((k for k, v in enumerate(V) if v["nr"] == nr), None)
                    t = f"{name} {st} {nr[:26]} G{int(g[k]) if k is not None else '-'} F1 {F0[k] if k is not None else float('nan'):.3f}->{F1[k] if k is not None else float('nan'):.3f} links ohne rechts mit"
                    bl.append(bild(c, kasten, mesh, neu, seg, os.path.join(a.aus, "bilder", f"{name}_{st}_{nr[:40]}.jpg"), t))
                out[name][st]["bilder"] = bl; out[name][st]["bild_gruppen"] = len(gesehen)
            json.dump(out, open(pp, "w"), indent=1, default=float)
        del V; gc.collect()
    return 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=("segmente", "orakel", "pruefen", "alle"))
    ap.add_argument("--objekt", required=True); ap.add_argument("--stl", required=True); ap.add_argument("--abweichungen", required=True)
    ap.add_argument("--aus", required=True); ap.add_argument("--nur", default="")
    a = ap.parse_args(); os.makedirs(a.aus, exist_ok=True)
    for m, f in (("segmente", modus_segmente), ("orakel", modus_orakel), ("pruefen", modus_pruefen)):
        if a.modus in (m, "alle"): f(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
