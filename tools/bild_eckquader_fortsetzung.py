#!/usr/bin/env python3
"""bild_eckquader_fortsetzung.py - Foto-neben-Modell einer Ortstein-Zone (Mosaik links, Lagen/Teilsteine rechts; cyan = Farbklasse, magenta = Fortsetzung aus Fotokanten).
Aufruf: tools/py tools/bild_eckquader_fortsetzung.py <fein-Ordner> <fassade-id> <ende> <z0> <z1> <aus.jpg> [--ohne]   (--ohne: Stand ohne Fortsetzung)"""
import os, sys, json
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ortsteine as OT


def main():
    fein, fid, ende, z0, z1, aus = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5]), sys.argv[6]
    from PIL import Image, ImageDraw
    FA = json.load(open(os.path.join(fein, "fassaden.json"))); FA = FA if isinstance(FA, list) else FA.get("fassaden", FA)
    Fa = [f for f in FA if f["id"] == fid][0]; R = Fa["raster"]; c = float(R["zelle"]) * 2
    J = OT.fassade_ortsteine(Fa, fein, os.path.join(os.path.dirname(fein), "fassade"), fortsetzung="--ohne" not in sys.argv)
    K = [k for k in J["kanten"] if k["ende"] == ende][0]
    rgb = OT._VORSCHAU[fid][0]; r_ = K["richtung"]; u0 = float(R["u0"]); zt = float(R["z1"])
    ja = int(round((K["u_stein"] - u0) / c)); breite = int(3.2 / c)
    ca = (ja - int(0.4 / c), ja + breite) if r_ > 0 else (ja - breite, ja + int(0.4 / c))
    ia, ie = int((zt - z1) / c), int((zt - z0) / c); crop = rgb[ia:ie, ca[0]:ca[1]]
    s = 3; im = Image.fromarray(crop.astype(np.uint8)).resize((crop.shape[1] * s, crop.shape[0] * s), Image.NEAREST)
    L = im.copy(); Rr = im.copy(); d = ImageDraw.Draw(Rr)
    fz = K.get("fortsetzung") or {}
    for st in K["steine"]:
        neu = fz and st["z0"] >= fz["z0"] - 1e-6; col = (255, 0, 255) if neu else (0, 255, 255)
        for (ua, ub) in st["teile"]:
            xa = (int(round((ua - u0) / c)) - ca[0]) * s; xb = (int(round((ub - u0) / c)) - ca[0]) * s
            ya = (int((zt - st["z1"]) / c) - ia) * s; yb = (int((zt - st["z0"]) / c) - ia) * s
            d.rectangle([xa, ya, xb, yb], outline=col, width=2)
    d.text((5, 5), f"{fid} {ende} z {z0}-{z1}: cyan Farbklasse, magenta Fotokanten-Fortsetzung" + (f" ({fz['lagen']} Lagen, >= {fz['fotos_min']} Fotos)" if fz else " (keine)"), fill=(255, 255, 0))
    out = Image.new("RGB", (L.width * 2 + 10, L.height), (0, 0, 0)); out.paste(L, (0, 0)); out.paste(Rr, (L.width + 10, 0)); out.save(aus, quality=90)
    print(aus, "z1 Kante", K["z1"], "Fortsetzung", fz)


if __name__ == "__main__": main()
