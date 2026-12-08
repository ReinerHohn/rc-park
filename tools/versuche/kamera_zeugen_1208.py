#!/usr/bin/env python3
"""kamera_zeugen_1208.py - Versuch 08.12.2026 (Zweig kamera-zeugen-1208): ZEUGENFILTER fuer Mehrfoto-Messungen am Schwabentor.
Klasse: Foto zaehlt als Zeuge, obwohl seine Kameralage falsch ist oder die Stelle im Bild nichts zeigen kann (Treppendach-Bruecke: Gruppe az 164
IMG_20261128_113731 'Modell-Kugel neben der echten', Gruppe az 353 'Kiste klein, Fassade dahinter').
Je Kiste (Treppendach + 4 Nullkontrollen wie verbindung_modellpx_1208): Ansichten ohne/mit Zeugenfilter (verbindung_kanten.ZEUGEN_FILTER),
Lage-Guete je Kamera (lokal in der Kiste; global = ganze Modellhuelle, soweit im Bild), volle Erkennung beider Staende (Schein-Bruecken zaehlen),
Bruecke Kegelspitze-Hauptturmwand je Foto (Stuetzung, Zeugenrecht), Quote vorher/nachher, Ueberlagerungsbilder (rot Modell, gruen Bruecke).
OBERSTE REGEL: Gestalt nur aus Fotokanten; Messverfahren-Versuch, baut nur bei bestandenem Tor (schliessen) in den Ausgabeordner.
Aufruf: tools/py tools/versuche/kamera_zeugen_1208.py --objekt .. --stl .. --abweichungen .. --aus <ordner> [--nur T_treppendach,N1_...]
"""
import sys, os, json, argparse, time, gc
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import verbindung_kanten as VK

BRUECKE = ([1.471, 22.702, 14.144], [1.751, 21.209, 14.08])
NULL = dict(N1_nordwand_uhr_torbogen=(3.6, 15.0, 8.6), N2_westwand_mitte=(-4.0, 21.1, 20.0), N3_dachfuss_nord=(3.6, 15.0, 37.8),
            N4_dachfuss_west=(-3.0, 21.3, 37.8))
REF = ("IMG_20261128_113731", "eigen__eigen__IMG_20261123_153501", "eigen__eigen__IMG_20261123_153212")


def kurz(E):
    return [dict(a=s["a"], b=s["b"], stuetz=f"{s['n_stuetz']}/{s['n_sicht']}", quote=s["quote"], gruppen=s["n_gruppen"]) for s in E["segmente"]]


def lage_global(c, mesh, ray_fuer):
    """Lage-Guete gegen die ganze Modellhuelle (Kiste = Modellgrenzen) in ~900 px; None, wenn das Modell nicht ganz im Bild ist."""
    alt = VK.BOX_PX; VK.BOX_PX = 900
    try:
        ray_, m_ = ray_fuer(c["k"].get("rahmen_verschiebung") or [0, 0, 0]); a, g = VK.ansicht(c["nr"], c["k"], c["foto"], ray_, m_, np.array(mesh.bounds))
    finally: VK.BOX_PX = alt
    return a["lage"] if a is not None else dict(grund=g)


def bruecke(V, a, b):
    a, b = np.array(a, float), np.array(b, float); S, An = VK.stuetzung(V, a[None], b[None]); Bw = VK.bewerten(S, An, V)
    vis = np.nonzero(S[0])[0]; g = VK.gruppen(np.array([V[k]["blick"] for k in vis])) if len(vis) else []
    F = [dict(nr=V[k]["nr"], gruppe=int(g[i]), az=round(V[k]["az"]), el=round(V[k]["el"]), anteil=round(float(An[0, k]), 2), stuetzt=bool(An[0, k] >= VK.STUETZ_MIN),
              px_je_m=V[k]["px_je_m"], lage=V[k]["lage"]) for i, k in enumerate(vis)]
    G = []
    for gg in sorted(set(list(g))):
        f_ = [f for f in F if f["gruppe"] == gg]; st = sum(f["stuetzt"] for f in f_)
        G.append(dict(gruppe=int(gg), az=round(float(np.median([f["az"] for f in f_]))), el=round(float(np.median([f["el"] for f in f_]))), n=len(f_), stuetzt=st,
                      mehrheit=bool(len(f_) >= VK.FOTOS_MIN and st >= max(VK.FOTOS_MIN, 0.5 * len(f_)))))
    return dict(sieht=int(Bw["n_sicht"][0]), stuetzt=int(Bw["n_stuetz"][0]), quote=round(float(Bw["quote"][0]), 3), gruppen_stuetzend=int(Bw["n_gruppen"][0]),
                ok=bool(Bw["ok"][0]), gruppen=G, fotos=F)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--objekt", required=True); ap.add_argument("--stl", required=True); ap.add_argument("--abweichungen", required=True)
    ap.add_argument("--aus", required=True); ap.add_argument("--nur", default=""); ap.add_argument("--bilder", type=int, default=1)
    a = ap.parse_args(); os.makedirs(a.aus, exist_ok=True)
    import fotokanten_tor as FK
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); od = os.path.dirname(objp); root = os.path.dirname(os.path.dirname(od))
    mesh = FK.stl_laden(a.stl, obj.get("stl_massstab", 87) / 1000.0)
    if obj.get("zentrierung", "huelle") == "huelle":
        c = mesh.bounds.mean(0); mesh.apply_translation(-np.array([c[0], c[1], mesh.bounds[0, 2]]))
    B_ = [b for b in json.load(open(a.abweichungen))["befunde"] if b["art"] in ("fehlt_kante", "versetzt", "fehlt_umriss", "umriss_innen")]
    fl = min(B_, key=lambda b: np.linalg.norm(np.array(b["mitte"]) - np.array([0.91, 21.34, 13.17])))
    kisten = [("T_treppendach", VK.kasten_aus_fleck(fl, 1.5))] + [(k, VK.kasten_aus_fleck(dict(mitte=list(m)), 1.5)) for k, m in NULL.items()]
    if a.nur: kisten = [k for k in kisten if k[0] in a.nur.split(",")]
    kams, n = VK.kameras_laden(objp, obj, root, True); _, ray_fuer = VK.ray_cache(mesh)
    pf = os.path.join(a.aus, "zeugen.json"); erg = json.load(open(pf)) if os.path.exists(pf) else {}
    for name, kasten in kisten:
        print(f"== {name} Kiste {kasten.round(2).tolist()}", flush=True); r = dict(kasten=kasten.round(3).tolist())
        for stand, filt in (("vorher", False), ("nachher", True)):
            VK.ZEUGEN_FILTER = filt; t0 = time.time()
            V, stat, vor, frei, abgel = VK.ansichten_fuer(mesh, kams, kasten, ray_fuer, VK.QUELLE_MAX, VK.MAX_ANSICHTEN, log=lambda *x: None)
            E = VK.erkennen(mesh, kasten, V, log=lambda *x: None)
            d = dict(ansichten=len(V), zeugen=E["info"].get("zeugen"), nicht_sichtbar=stat.get("kiste_nicht_sichtbar"), segmente=kurz(E), n=len(E["segmente"]),
                     stufe1_ok=E["info"].get("stufe1_ok"), verworfen=E["info"].get("verworfen", [])[:3])
            if name == "T_treppendach":
                Vz = VK.zeugen_filtern(V)[0]; d["bruecke"] = bruecke(Vz, *BRUECKE)
                d["lage_alle"] = [dict(nr=v["nr"], az=round(v["az"]), el=round(v["el"]), px_je_m=v["px_je_m"], zeuge=VK.zeuge(v)[1] or "ok", **v["lage"]) for v in V]
                if E["segmente"]:
                    tm, beleg = VK.schliessen(mesh, kasten, V, E["segmente"]); d["gebaut"] = tm is not None; d["rueckprojektion"] = beleg.get("rueckprojektion"); d["grund"] = beleg.get("grund")
                    if tm is not None: tm.export(os.path.join(a.aus, f"verbindung_{stand}.stl"))
                print(f"  {stand}: Bruecke {d['bruecke']['stuetzt']}/{d['bruecke']['sieht']} = {d['bruecke']['quote']} ok {d['bruecke']['ok']}; "
                      f"Gruppen {[(g['az'], g['n'], g['stuetzt']) for g in d['bruecke']['gruppen']]}", flush=True)
            print(f"  {stand}: {len(V)} Ansichten, Zeugen {E['info'].get('zeugen', {})} -> {d['n']} Kanten {[(s['a'], s['b'], s['stuetz']) for s in d['segmente']]} "
                  f"stufe1_ok {d['stufe1_ok']} gebaut {d.get('gebaut')} {d.get('rueckprojektion')} ({time.time() - t0:.0f} s)", flush=True)
            r[stand] = d
            if name == "T_treppendach" and filt:
                r["ref"] = {}
                for c in kams:
                    if any(c["nr"].startswith(x) for x in REF):
                        ray_, m_ = ray_fuer(c["k"].get("rahmen_verschiebung") or [0, 0, 0]); ok, g, gr, pm = VK.kiste_sichtbar(c["k"], kasten, ray_)
                        v_, g2 = VK.ansicht(c["nr"], c["k"], c["foto"], ray_, m_, kasten)
                        r["ref"][c["nr"]] = dict(sichtbar=[ok, g, round(gr), round(pm, 1)], lage_lokal=(v_["lage"] if v_ else g2), zeuge=(VK.zeuge(v_) if v_ else None),
                                                 lage_global=lage_global(c, mesh, ray_fuer))
                        print(f"  REF {c['nr']}: {r['ref'][c['nr']]}", flush=True)
                if a.bilder: bilder(a, kams, mesh, kasten, d, E["segmente"])
            del V; gc.collect()
        erg[name] = r; json.dump(erg, open(pf, "w"), indent=1, default=float)
    VK.ZEUGEN_FILTER = True
    return 0


def bilder(a, kams, mesh, kasten, d, seg):
    """>= 6 Fotos aus >= 3 Sehgruppen (je Gruppe bis 2 Quellen) + Referenzkameras; rot Modell, gruen Bruecke (feste Bruecke bzw. angenommene Kanten)."""
    os.makedirs(os.path.join(a.aus, "bilder"), exist_ok=True); br = d["bruecke"]; wahl = []
    for g in sorted(br["gruppen"], key=lambda g: -g["n"]):
        qs = set()
        for f in sorted([f for f in br["fotos"] if f["gruppe"] == g["gruppe"]], key=lambda f: (not f["stuetzt"], -abs(f["el"]))):
            q = VK.quelle_von(f["nr"])
            if q in qs: continue
            qs.add(q); wahl.append(f)
            if len(qs) >= 2: break
    namen = [f["nr"] for f in wahl] + [c["nr"] for c in kams if any(c["nr"].startswith(x) for x in REF)]
    zeich = seg or [dict(stufe=1, a=BRUECKE[0], b=BRUECKE[1])]
    for nr in dict.fromkeys(namen):
        c = next((c for c in kams if c["nr"] == nr), None)
        if c is None or not c.get("foto"): continue
        f = next((f for f in br["fotos"] if f["nr"] == nr), {})
        t = f"{nr[:28]} G{f.get('gruppe', '-')} az{f.get('az', '')} Anteil {f.get('anteil', '-')} rot=Modell gruen=Bruecke"
        print("  Bild", VK.ueberlagerung(c["k"], c["foto"], mesh, kasten, zeich, os.path.join(a.aus, "bilder", f"g{f.get('gruppe', 'x')}_{nr[:40]}.jpg"), titel=t), flush=True)


if __name__ == "__main__":
    sys.exit(main())
