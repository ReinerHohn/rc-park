#!/usr/bin/env python3
"""bilder_nebeneinander.py - je Zone ein Bild: FOTO (Zonenkasten projiziert) | Modell A | Modell B | ... (teil_fotoform-Ausschnitte: gruen = Modellkante
mit Fotokante, rot = Modellkante ohne Fotokante (erfunden), gelb = Fotokante ohne Modellkante (fehlt), violett = durch Fotowolke verdeckt).
Foto je Zone = das gemeinsame Foto mit den meisten Fotokantenpixeln (alle Modelle beurteilt). Liest ergebnis.json/mess_*.json von dreiervergleich.py.
Aufruf: tools/py seg bilder_nebeneinander.py --aus <dreiervergleich-Ordner> --objekt <objekt.json> --modelle v3_a,bestand_a,k1128i [--zonen a,b | --top 6]
"""
import sys, os, json, glob, argparse
import numpy as np, cv2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def kasten_punkte(geo):
    if geo.get("art") == "rund":
        a = np.asarray(geo["achse"][:2], float); r = float(geo["r"]); ph = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        ring = a + r * np.c_[np.cos(ph), np.sin(ph)]
        return np.vstack([np.c_[ring, np.full(len(ring), z)] for z in (geo["z0"], geo["z1"])])
    o, d, n = (np.asarray(geo[k][:2], float) for k in ("o", "d", "n")); P = []
    for u in (geo["u0"], geo["u1"]):
        for w in (geo.get("w0", -0.3), geo.get("w1", 0.3)):
            for z in (geo["z0"], geo["z1"]): xy = o + u * d + w * n; P.append([xy[0], xy[1], z])
    return np.asarray(P)


def _kamera(od, nr):
    try: return json.load(open(os.path.join(od, "messprotokoll", f"K-{nr}.json")))["kamera"]
    except (OSError, KeyError, ValueError): return {}


def foto_ausschnitt(od, obj_root, obj, nr, geo, rand=0.25):
    import pfade
    K = json.load(open(os.path.join(od, "messprotokoll", f"K-{nr}.json")))["kamera"]
    bild = glob.glob(os.path.join(obj_root, obj["fotos_dir"], nr + ".*")) or glob.glob(os.path.join(obj_root, obj["fotos_dir"], nr + "_*")) or pfade.foto_aus_k(K)
    im = cv2.imread(bild[0]); W, H = K["bild"]; im = cv2.resize(im, (W, H)) if im.shape[1] != W else im
    P = kasten_punkte(geo) + np.asarray(K.get("rahmen_verschiebung", [0, 0, 0]), float)
    Km = np.array([[K["f_px"], 0, K.get("cx", W / 2)], [0, K["f_px"], K.get("cy", H / 2)], [0, 0, 1.0]])
    uv, _ = cv2.projectPoints(P, np.asarray(K["rvec"], float), np.asarray(K["t"], float), Km, np.array([K.get("k1", 0.0), 0, 0, 0]))
    uv = uv.reshape(-1, 2); x0, y0 = uv.min(0); x1, y1 = uv.max(0); dx, dy = (x1 - x0) * rand + 20, (y1 - y0) * rand + 20
    x0, y0, x1, y1 = int(max(0, x0 - dx)), int(max(0, y0 - dy)), int(min(W, x1 + dx)), int(min(H, y1 + dy))
    return im[y0:y1, x0:x1] if x1 > x0 + 10 and y1 > y0 + 10 else None


def tafel(im, text, h=520):
    if im is None: im = np.zeros((h, h, 3), np.uint8)
    s = min(h / im.shape[0], 2.0 * h / im.shape[1]); im = cv2.resize(im, (max(1, int(im.shape[1] * s)), max(1, int(im.shape[0] * s))))
    if im.shape[0] < h: im = np.vstack([im, np.full((h - im.shape[0], im.shape[1], 3), 255, np.uint8)])   # sehr breite Ausschnitte: Breite <= 2 x Hoehe
    kopf = np.full((44, im.shape[1], 3), 255, np.uint8)
    for i, t in enumerate(text.split("\n")[:2]): cv2.putText(kopf, t, (6, 18 + 20 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    return np.vstack([kopf, im])


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--aus", required=True); ap.add_argument("--objekt", required=True); ap.add_argument("--modelle", required=True)
    ap.add_argument("--zonen"); ap.add_argument("--top", type=int, default=6); ap.add_argument("--ziel")
    a = ap.parse_args(argv); E = json.load(open(os.path.join(a.aus, "ergebnis.json"))); Z = json.load(open(os.path.join(a.aus, "zonen.json")))["zonen"]
    mod = a.modelle.split(","); od = os.path.dirname(os.path.abspath(a.objekt)); obj = json.load(open(a.objekt)); root = os.path.dirname(os.path.dirname(od))
    M = {nm: json.load(open(os.path.join(a.aus, f"mess_{nm}.json"))) for nm in mod}
    if a.zonen: zz = a.zonen.split(",")
    else: zz = [z for z, _ in sorted(((z, e) for z, e in E["zonen"].items() if "rang" in e), key=lambda kv: -max(kv[1]["modelle"][m]["f1"] for m in mod) + min(kv[1]["modelle"][m]["f1"] for m in mod))][:a.top]
    ziel = a.ziel or os.path.join(a.aus, "nebeneinander"); os.makedirs(ziel, exist_ok=True); out = []
    for z in zz:
        e = E["zonen"][z]; gem = list(e["modelle"][mod[0]]["f1_je_foto"])
        # 02.12.2026 (KET52 Fotosatz-Modus: 86 K-Dateien der Downloadfotos ohne 'bild' = kalibrierte Bildgroesse -> KeyError): als Anzeigefoto nur Fotos mit Bildgroesse
        gem = [f for f in gem if "bild" in _kamera(od, f)]
        if not gem: print(f"  {z}: kein Foto mit kalibrierter Bildgroesse - kein Bild"); continue
        # typisches Foto: obere Haelfte nach Fotokantenpixeln, darunter das mit F1-Vektor am naechsten am Zonenmittel (kein Ausreisser, kein Leerbild)
        fk = {f: min(((M[m]["teile"].get(z) or {}).get(f) or {}).get("fk_px", 0) for m in mod) for f in gem}
        gem = [f for f in gem if all(e["modelle"][m]["f1_je_foto"][f] > 0 for m in mod)] or gem   # Foto, an dem ein Modell 0 hat, zeigt nichts (Fall fenster_f03_2)
        kand = sorted(gem, key=lambda f: -fk[f])[:max(1, (len(gem) + 1) // 2)]
        # 28.11.: "naechst am Mittel" waehlte ein Feuerwerks-Nachtfoto (Stoerkanten) -> jetzt: gleiche Rangfolge wie das Zonenmittel, darunter die hoechste mittlere F1 (klares Foto)
        rang = sorted(mod, key=lambda m: -e["modelle"][m]["f1"])
        gleich = [f for f in kand if sorted(mod, key=lambda m: -e["modelle"][m]["f1_je_foto"][f]) == rang] or kand
        # darunter das mit den meisten Fotokanten (hoechste mittlere F1 waehlte ein Untersicht-Foto mit fast keinen Kanten: F1 1,00 ueberall)
        nr = max(gleich, key=lambda f: fk[f])
        T = [tafel(foto_ausschnitt(od, root, obj, nr, Z[z]["geo"]), f"FOTO {z}\n{nr[:44]}")]
        for m in mod:
            p = os.path.join(a.aus, "bilder", m, f"{z}_{nr}.jpg"); im = cv2.imread(p) if os.path.exists(p) else None
            q = (M[m]["teile"].get(z) or {}).get(nr) or {}; g = e["modelle"][m]
            T.append(tafel(im, f"{m}: F1 {g['f1']:.2f} (dieses Foto {2*q.get('praez',0)*q.get('recall',0)/max(1e-9,q.get('praez',0)+q.get('recall',0)):.2f})\nP {g['praez']:.2f} R {g['recall']:.2f}{' Phantom' if g['phantom'] else ''}"))
        bild = np.hstack(T); pz = os.path.join(ziel, f"neben_{z}.jpg"); cv2.imwrite(pz, bild, [cv2.IMWRITE_JPEG_QUALITY, 88]); out.append(pz); print(pz)
    return 0


if __name__ == "__main__":
    sys.exit(main())
