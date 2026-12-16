"""P-S 16.12.2026 Quaderlagen w05 (Suedpfeiler): warum baut die Kette unten (z 0-1 m) hohe schmale Steine, das Foto liegende Quader?
Rechnet die Fugenantwort + Steinflaeche wie quader_raster.quader_auf_relief (gleiche Eingaben der Kurzkette kurz_20261216_161602),
gibt das Zeilenprofil (Lagerfugen) mit Peaks aus und speichert ant/stein als npz fuer die Folgeschritte (Bild, gepaarte Messung).
Nur CPU, < 1 GB. Aufruf: tools/py tools/versuche/quader_lage_1216/lagen.py w05 [z0 z1]"""
import sys, os, glob, json, numpy as np
from scipy import ndimage as ndi
from scipy.signal import find_peaks
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HIER, "..", ".."))
import quader_raster as QR, putz_wandbild as PW
from PIL import Image
RUN = os.environ.get("RUN", "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602")
REL = RUN + "/repo/modelle/schwabentor-1122/relief"; FFN = RUN + "/daten/fassade_fein"; AUS = "/media/oem/rcdaten/tmp/quader_lage_1216"


def eingaben(w):
    Z = dict(np.load(f"{REL}/{w}_misch.npz")); F = QR._fassade(Z, FFN); R = F["raster"]; c = float(R["zelle"])
    fs = sorted(glob.glob(os.path.join(FFN, f"ortho_{F['id']}_einzeln", "*.png")))
    rel = np.asarray(Z["rel"]); H, W = rel.shape; px = float(Z["px"]); u0, z0 = float(Z["u0"]), float(Z["z0"]); a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float)
    uu = u0 + (np.arange(W) + 0.5) * px; zz = z0 + (H - 1 - np.arange(H) + 0.5) * px; uf = (a[None, :] + uu[:, None] * t[None, :] - o) @ d
    j = np.floor((uf - float(R["u0"])) / c).astype(int); i = np.floor((float(R["z1"]) - zz) / c).astype(int)
    j0, j1 = max(int(j.min()) - 5, 0), int(j.max()) + 6; i0, i1 = max(int(i.min()) - 5, 0), int(i.max()) + 6
    bilder = []
    for f in fs:
        im = Image.open(f).convert("L"); bilder.append(np.asarray(im.crop((j0, i0, min(j1, im.size[0]), min(i1, im.size[1]))), np.float32))
    hh = min(b.shape[0] for b in bilder); ww = min(b.shape[1] for b in bilder); bilder = [b[:hh, :ww] for b in bilder]
    ant, nf = QR.fugen_antwort(bilder, c, min_fotos=2)
    K = PW.glatt_karte(FFN, F["id"]); kq = K["quader"]; kc = float(K["zelle"]); ii_, jj_ = np.mgrid[i0:i0 + hh, j0:j0 + ww]
    stein = kq[np.clip((ii_ * c / kc).astype(int), 0, kq.shape[0] - 1), np.clip((jj_ * c / kc).astype(int), 0, kq.shape[1] - 1)] & (nf >= 2)
    zf = float(R["z1"]) - (i0 + np.arange(hh) + 0.5) * c; uf_ = float(R["u0"]) + (j0 + np.arange(ww) + 0.5) * c
    ortho = np.asarray(Image.open(f"{FFN}/ortho_{F['id']}.png").convert("RGB"))[i0:i0 + hh, j0:j0 + ww]
    return dict(ant=ant, nf=nf, stein=stein, c=c, zf=zf, uf=uf_, ortho=ortho, fassade=F["id"], fotos=len(bilder), bilder=bilder)


if __name__ == "__main__":
    w = sys.argv[1]; za, zb = (float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else (-1, 99)
    E = eingaben(w); os.makedirs(AUS, exist_ok=True)
    np.savez_compressed(f"{AUS}/{w}_eingaben.npz", **{k: v for k, v in E.items() if k != "bilder"}, bilder=np.stack(E["bilder"]).astype(np.uint8))
    lab, fuge, si = QR.raster_segmentieren(E["ant"], E["stein"], E["c"])
    print(w, E["fassade"], "fotos", E["fotos"], "zelle", E["c"], "raster", E["ant"].shape, {k: si[k] for k in ("polaritaet", "felder", "steine", "verworfen")})
    c = E["c"]; vz = 1.0 if si["polaritaet"] == "hell" else -1.0; m = E["stein"]; rr = np.where(m, vz * E["ant"], 0); nrow = m.sum(1)
    p = ndi.gaussian_filter1d(rr.sum(1) / np.maximum(nrow, 1), 1.0); p[nrow < max(3, int(0.15 / c))] = 0
    lager = np.where(fuge.sum(1) > 0.5 * np.maximum(nrow, 1))[0]
    print("Lagerfugen z:", [round(float(E["zf"][k]), 2) for k in lager if za <= E["zf"][k] <= zb])
    for k in range(len(p)):
        if za <= E["zf"][k] <= zb: print(f"  z {E['zf'][k]:6.2f} p {p[k]:+.2f} n {nrow[k]:3d} {'#' * int(max(p[k], 0) * 20)}{' <LAGER' if k in lager else ''}")
