#!/usr/bin/env python3
"""verbindung_modellpx_1208.py - Versuch 08.12.2026 (Zweig lueckenschluss-modellpx-1208): nimmt die Streichung 'Modellkante erklaert die Fotokante'
(verbindung_kanten.MODELL_PX = 3 px pauschal) echte Stuetzung weg? Drei Modi je Kiste: pauschal | fein (Lage <= FEIN_PX UND Richtung <= FEIN_GRAD) | aus.

Teil synth: synthetische Faelle aus tools/test_verbindung_kanten.py (Treffer K1/K2/K1T, Nullkontrollen K1N/K2N/K1T2, eine Blickgruppe K1G).
Teil echt: Treppendach-Kiste (Finder-Fleck) + Nullkontroll-Kisten am Schwabentor ohne Verbindung; je Modus volle Erkennung (Schein-Bruecken zaehlen),
fuer die Treppendach-Bruecke je Foto Stuetzung je Modus + Mehrheit je Sehgruppe, Kantenueberlagerungen (rot Modell, gruen Bruecke).
OBERSTE REGEL: Gestalt nur aus Fotokanten; dies ist ein Messverfahren-Versuch, baut nichts ins Modell.
Aufruf: tools/py tools/versuche/verbindung_modellpx_1208.py --teil synth|echt --aus <ordner> [--objekt .. --stl .. --abweichungen ..]
"""
import sys, os, json, argparse, time, gc
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import verbindung_kanten as VK

MODI = ("pauschal", "fein", "aus")
VARIANTEN = [("pauschal", "pauschal", "quote"), ("fein", "fein", "quote"), ("aus", "aus", "quote")]   # (Name, MODELL_MODUS, ANNAHME)
GRUPPEN_VARIANTEN = [("quote", "pauschal", "quote"), ("gruppen", "pauschal", "gruppen")]          # Teil 2 (Koordinator 08.12.): Gruppen-Konsens
BRUECKE = ([1.471, 22.702, 14.144], [1.751, 21.209, 14.08])       # beste Bruecke Echtlauf alle2 (verbindung.json info.verworfen[0])
NULL = dict(N1_nordwand_uhr_torbogen=(3.6, 15.0, 8.6), N2_westwand_mitte=(-4.0, 21.1, 20.0), N3_dachfuss_nord=(3.6, 15.0, 37.8),
            N4_dachfuss_west=(-3.0, 21.3, 37.8))


def kurz(E):
    return [dict(a=s["a"], b=s["b"], stuetz=f"{s['n_stuetz']}/{s['n_sicht']}", quote=s["quote"], gruppen=s["n_gruppen"], fotos=s["fotos"],
                 konsens=(s["konsens"]["n_konsens"] if s.get("konsens") else None)) for s in E["segmente"]]


def je_modus(modell, kasten, V, schliessen=False):
    out = {}
    for m, mm, an in VARIANTEN:
        VK.MODELL_MODUS = mm; VK.ANNAHME = an; t0 = time.time(); E = VK.erkennen(modell, kasten, V, log=lambda *a: None)
        r = dict(segmente=kurz(E), n=len(E["segmente"]), stufe1_ok=E["info"].get("stufe1_ok"), verworfen=E["info"].get("verworfen", [])[:3],
                 s=round(time.time() - t0))
        if schliessen and E["segmente"]:
            tm, beleg = VK.schliessen(modell, kasten, V, E["segmente"]); r["gebaut"] = tm is not None; r["rueckprojektion"] = beleg.get("rueckprojektion")
            r["grund"] = beleg.get("grund")
        out[m] = r; print(f"    {m}: {r['n']} Kanten {[(x['a'], x['b'], x['stuetz'], x['konsens']) for x in r['segmente']]} stufe1_ok {r['stufe1_ok']} gebaut {r.get('gebaut')} ({r['s']} s)", flush=True)
    VK.MODELL_MODUS = "pauschal"; VK.ANNAHME = "quote"; return out


def synth(aus):
    import test_verbindung_kanten as T, test_abweichung_anbaudach as TD
    W_ = TD.WAND_Y; k1 = VK.kasten_aus_fleck(dict(mitte=[0.0, W_ + 0.6, 11.8]), 1.7); z1 = (0.0, W_ + 0.6, 11.6)
    K1 = T.kameras(z1, (45, 90, 135), 14.0, (13.0, 15.0, 17.0)); Kg = T.kameras(z1, (90,), 14.0, (15.0, 15.4, 15.8), je=3, streu=3.0)
    k2 = VK.kasten_aus_fleck(dict(kasten=[[-0.8, 0.0, 2.2], [0.8, 0.0, 4.8]]), 0.6); K2 = T.kameras((0.0, 0.0, 3.5), (50, 90, 130), 12.0, (0.8, 3.5, 7.5))
    wq, alb = T.quaderwand(TD.anbau(True))
    faelle = [("K1_treffer", TD.anbau(True), TD.anbau(False), k1, K1, None), ("K1N_null", TD.anbau(True), TD.anbau(True), k1, K1, None),
              ("K1G_eine_gruppe", TD.anbau(True), TD.anbau(False), k1, Kg, None), ("K2_treffer", T.wange(True), T.wange(False), k2, K2, None),
              ("K2N_null", T.wange(True), T.wange(True), k2, K2, None), ("K1T_treffer_textur", wq, TD.anbau(False), k1, K1, alb),
              ("K1T2_null_textur", wq, TD.anbau(True), k1, K1, alb)]
    erg = {}
    for name, wahr, modell, kasten, K, al in faelle:
        print(f"  {name}", flush=True); V = T.ansichten(wahr, modell, kasten, K, al)
        erg[name] = je_modus(modell, kasten, V, schliessen=True)
    json.dump(erg, open(os.path.join(aus, "synth_gruppen.json" if VARIANTEN == GRUPPEN_VARIANTEN else "synth.json"), "w"), indent=1, default=float); return erg


def bruecke_je_foto(V, a, b):
    """Stuetzung der festen Bruecke je Foto und Modus; Sehgruppen (wie gruppen_lage) einmal aus den sehenden Fotos."""
    a, b = np.array(a, float), np.array(b, float); zeilen = {}; je = {}
    for m in MODI:
        VK.MODELL_MODUS = m; S, An = VK.stuetzung(V, a[None], b[None]); Bw = VK.bewerten(S, An, V); je[m] = (S[0], An[0], Bw)
    VK.MODELL_MODUS = "pauschal"
    sieht = je["pauschal"][0]; vis = np.nonzero(sieht)[0]; g = VK.gruppen(np.array([V[k]["blick"] for k in vis]))
    fotos = []
    for i, k in enumerate(vis):
        fotos.append(dict(nr=V[k]["nr"], gruppe=int(g[i]), az=round(V[k]["az"]), el=round(V[k]["el"]), erklaert_px=V[k]["n_erklaert"],
                          **{f"anteil_{m}": round(float(je[m][1][k]), 2) for m in MODI}, **{f"stuetzt_{m}": bool(je[m][1][k] >= VK.STUETZ_MIN) for m in MODI}))
    gruppen = []
    for G in sorted(set(g.tolist())):
        F = [f for f in fotos if f["gruppe"] == G]; n = len(F)
        d = dict(gruppe=G, az=round(float(np.median([f["az"] for f in F]))), el=round(float(np.median([f["el"] for f in F]))), n=n)
        for m in MODI:
            st = sum(f[f"stuetzt_{m}"] for f in F); d[f"stuetzt_{m}"] = st; d[f"mehrheit_{m}"] = bool(n >= VK.FOTOS_MIN and st >= max(VK.FOTOS_MIN, 0.5 * n))
        gruppen.append(d)
    zus = {m: dict(sieht=int(je[m][2]["n_sicht"][0]), stuetzt=int(je[m][2]["n_stuetz"][0]), quote=round(float(je[m][2]["quote"][0]), 3),
                   gruppen_stuetzend=int(je[m][2]["n_gruppen"][0]), ok=bool(je[m][2]["ok"][0]),
                   gruppen_mit_mehrheit=sum(d[f"mehrheit_{m}"] for d in gruppen)) for m in MODI}
    return dict(zusammen=zus, gruppen=gruppen, fotos=fotos)


def echt(a):
    import trimesh, fotokanten_tor as FK
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); od = os.path.dirname(objp); root = os.path.dirname(os.path.dirname(od))
    mesh = FK.stl_laden(a.stl, obj.get("stl_massstab", 87) / 1000.0)
    if obj.get("zentrierung", "huelle") == "huelle":
        c = mesh.bounds.mean(0); mesh.apply_translation(-np.array([c[0], c[1], mesh.bounds[0, 2]]))
    B_ = [b for b in json.load(open(a.abweichungen))["befunde"] if b["art"] in ("fehlt_kante", "versetzt", "fehlt_umriss", "umriss_innen")]
    fl = min(B_, key=lambda b: np.linalg.norm(np.array(b["mitte"]) - np.array([0.91, 21.34, 13.17])))
    kisten = [("T_treppendach", VK.kasten_aus_fleck(fl, 1.5))] + [(k, VK.kasten_aus_fleck(dict(mitte=list(m)), 1.5)) for k, m in NULL.items()]
    if a.nur: kisten = [k for k in kisten if k[0] in a.nur.split(",")]
    kams, n = VK.kameras_laden(objp, obj, root, True); _, ray_fuer = VK.ray_cache(mesh); erg = {}
    pf = os.path.join(a.aus, "echt_gruppen.json" if a.konsens else "echt.json"); erg = json.load(open(pf)) if os.path.exists(pf) else {}
    for name, kasten in kisten:
        print(f"== {name} Kiste {kasten.round(2).tolist()}", flush=True); t0 = time.time()
        V, stat, vor, frei, abgel = VK.ansichten_fuer(mesh, kams, kasten, ray_fuer, VK.QUELLE_MAX, VK.MAX_ANSICHTEN, log=lambda *x: None)
        print(f"  {len(V)} Ansichten ({time.time() - t0:.0f} s)", flush=True)
        r = dict(kasten=kasten.round(3).tolist(), ansichten=len(V), modi=je_modus(mesh, kasten, V, schliessen=(name == "T_treppendach")))
        if name == "T_treppendach" and a.konsens:
            r["konsens_bruecke"] = VK.gruppen_konsens(V, np.array(BRUECKE[0]), np.array(BRUECKE[1])); print("  Konsens Bruecke " + json.dumps(r["konsens_bruecke"]), flush=True)
            ts = (r["modi"].get("gruppen") or {}).get("segmente")
            if ts: bilder_seg(a, kams, mesh, kasten, ts)
        elif name == "T_treppendach":
            r["bruecke"] = bruecke_je_foto(V, *BRUECKE); print("  Bruecke " + json.dumps(r["bruecke"]["zusammen"]), flush=True)
            for d in r["bruecke"]["gruppen"]: print(f"   Gruppe {d}", flush=True)
            bilder(a, kams, mesh, kasten, r["bruecke"])
        erg[name] = r; json.dump(erg, open(pf, "w"), indent=1, default=float); del V; gc.collect()
    return erg


def bilder(a, kams, mesh, kasten, br):
    """>= 6 Fotos aus >= 3 Sehgruppen: je Gruppe (groesste zuerst) bis 2 Fotos verschiedener Quellen, bevorzugt eines, das pauschal NICHT, fein aber stuetzt."""
    os.makedirs(os.path.join(a.aus, "bilder"), exist_ok=True)
    G = sorted(br["gruppen"], key=lambda d: -d["n"]); wahl = []
    for d in G:
        F = [f for f in br["fotos"] if f["gruppe"] == d["gruppe"]]
        F.sort(key=lambda f: (not (f["stuetzt_fein"] and not f["stuetzt_pauschal"]), not f["stuetzt_fein"], -abs(f["el"])))
        qs = set()
        for f in F:
            q = VK.quelle_von(f["nr"])
            if q in qs: continue
            qs.add(q); wahl.append(f)
            if len(qs) >= 3: break
    for f in wahl[:14]:
        c = next((c for c in kams if c["nr"] == f["nr"]), None)
        if c is None or not c.get("foto"): continue
        p = os.path.join(a.aus, "bilder", f"g{f['gruppe']}_{f['nr'][:40]}.jpg")
        t = (f"G{f['gruppe']} az{f['az']} el{f['el']} pauschal {f['anteil_pauschal']} fein {f['anteil_fein']} aus {f['anteil_aus']} rot=Modell gruen=Bruecke")
        print("  Bild", VK.ueberlagerung(c["k"], c["foto"], mesh, kasten, [dict(stufe=1, a=BRUECKE[0], b=BRUECKE[1])], p, titel=t), flush=True)


def bilder_seg(a, kams, mesh, kasten, seg):
    """Modus gruppen hat Kanten angenommen: Ueberlagerung der angenommenen Segmente auf die Fotos der Konsens-Gruppen (je 2)."""
    os.makedirs(os.path.join(a.aus, "bilder_gruppen"), exist_ok=True); n = 0
    for c in kams:
        if n >= 8: break
        if not c.get("foto") or not any(c["nr"] == f for s_ in seg for f in s_.get("fotos", [])): continue
        p = os.path.join(a.aus, "bilder_gruppen", f"{c['nr'][:40]}.jpg"); n += 1
        print("  Bild", VK.ueberlagerung(c["k"], c["foto"], mesh, kasten, [dict(s_, stufe=1) for s_ in seg], p, titel="Modus gruppen rot=Modell gruen=Kante"), flush=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--teil", default="synth"); ap.add_argument("--aus", required=True)
    ap.add_argument("--objekt"); ap.add_argument("--stl"); ap.add_argument("--abweichungen"); ap.add_argument("--nur", default="")
    ap.add_argument("--konsens", action="store_true", help="Teil 2: Annahme quote gegen gruppen (Gruppen-Konsens)")
    a = ap.parse_args(); os.makedirs(a.aus, exist_ok=True)
    if a.konsens: VARIANTEN[:] = GRUPPEN_VARIANTEN
    if a.teil in ("synth", "alle"): synth(a.aus)
    if a.teil in ("echt", "alle"): echt(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
