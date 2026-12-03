#!/usr/bin/env python3
"""test_kameras_gemeinsam.py - Test fuer tools/kameras_gemeinsam.py + sfm_netz.kamera_gruppen (02.12.2026), synthetisch, < 10 s.
  1 Zoomerkennung am Bildinhalt: scharfes Bild >= ZOOM_HF_SCHWELLE, derselbe Ausschnitt 2,8x hochskaliert darunter (auch als JPEG).
  2 Geraeteschluessel: EXIF Make/Model/FocalLength + gespeicherte Groesse; Hoch-/Querformat getrennt; Videobild mit Quellpraefix; Fremdvideo/ohne EXIF -> None.
  3 Stufen: 1x + zwei Zoomstufen (Luecke 2,2 % bei 2,95x = eine Stufe, 6,1 % = zwei), entartete/widerspruechliche einzeln; ohne SfM Zoom einzeln.
  4 Tor 'Kameras je Geraet': 320 Einzelkameras bei 3 Stufen GELB, zusammengelegt gruen.
  5 Zusammenlegen + Ausgleich an einer kleinen synthetischen Rekonstruktion (pycolmap): 1 Kamera, f zurueck, Tor 'nicht schlechter' bestanden.
  6 sfm_netz.kamera_gruppen: 1x-Fotos eine Gruppe, Zoomfoto nicht in der Gruppe.
Aufruf: /media/oem/scan/venv-colmap/bin/python -I tools/test_kameras_gemeinsam.py  (rc 0 = gruen)"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kameras_gemeinsam as K

F = []
def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text); F.append(not ok) if not ok else None


def szene(rng, W=1200, H=1600):
    """Fassadenaehnliches Bild: Rechtecke (Kanten), leichtes Rauschen (hf ~0,09 wie echte 1x-Fotos)."""
    g = np.full((H, W), 120.0)
    for _ in range(400):
        x, y = rng.integers(0, W - 20), rng.integers(0, H - 20); w, h = rng.integers(5, 150), rng.integers(5, 150); g[y:y + h, x:x + w] = rng.uniform(30, 230)
    g += rng.normal(0, 2, g.shape)
    return np.clip(g, 0, 255).astype(np.uint8)


def exif_jpg(pfad, arr, make=None, model=None, fl=None):
    im = Image.fromarray(arr).convert("RGB"); ex = Image.Exif()
    if model: ex[0x010F] = make or ""; ex[0x0110] = model; ex[0x8769] = {0x920A: fl}
    im.save(pfad, quality=95, exif=ex.tobytes() if model else b"")


def synth_rekonstruktion(d, f_wahr=700.0, W=600, H=800, n=6, rng=None):
    """Textmodell: n Kameras mit je eigener (gestoerter) Intrinsik, Beobachtungen exakt mit f_wahr, k = 0."""
    rng = rng or np.random.default_rng(0); X = rng.uniform([-5, -5, 8], [5, 5, 14], (300, 3)); obs = {j: [] for j in range(len(X))}; cams = []; ims = []
    T = [np.array([0.6 * (i - n / 2), 0.2 * (i % 2), 0.0]) for i in range(n)]
    def uv(x, t): xc = x + t; return f_wahr * xc[0] / xc[2] + W / 2, f_wahr * xc[1] / xc[2] + H / 2
    sicht = lambda x, t: 0 <= uv(x, t)[0] < W and 0 <= uv(x, t)[1] < H
    for i in range(n):
        cams.append(f"{i+1} SIMPLE_RADIAL {W} {H} {f_wahr * (1 + 0.02 * (i - n / 2))} {W/2} {H/2} 0.0"); t = T[i]; pts = []
        for j, x in enumerate(X):
            if sicht(x, t) and sum(sicht(x, t_) for t_ in T) >= 2:      # nur Punkte mit Spur >= 2 (Ceres-Pruefung im Ausgleich)
                u, v = uv(x, t); obs[j].append((i + 1, len(pts))); pts.append(f"{u + rng.normal(0, 0.3)} {v + rng.normal(0, 0.3)} {j+1}")
        ims.append(f"{i+1} 1 0 0 0 {t[0]} {t[1]} {t[2]} {i+1} img{i}.jpg\n" + " ".join(pts))
    os.makedirs(d, exist_ok=True)
    open(f"{d}/cameras.txt", "w").write("\n".join(cams) + "\n"); open(f"{d}/images.txt", "w").write("\n".join(ims) + "\n")
    open(f"{d}/points3D.txt", "w").write("\n".join(f"{j+1} {x[0]} {x[1]} {x[2]} 128 128 128 0 " + " ".join(f"{a} {b}" for a, b in obs[j]) for j, x in enumerate(X) if obs[j]) + "\n")


def main():
    import pfade; rng = np.random.default_rng(1); tmp = pfade.temp_ordner("test_kameras_gemeinsam_")
    # 1 Zoomerkennung
    s = szene(rng); h1 = K.hf_anteil(s)
    W, H = s.shape[1], s.shape[0]; cw, ch = int(W / 2.8), int(H / 2.8); x0, y0 = (W - cw) // 2, (H - ch) // 2
    z = np.asarray(Image.fromarray(s[y0:y0 + ch, x0:x0 + cw]).resize((W, H), Image.LANCZOS)); h2 = K.hf_anteil(z)
    pruef(h1 >= 2 * K.ZOOM_HF_SCHWELLE and not K.ist_zoom(h1), f"scharfes Bild hf {h1:.4f} >= 2 x Schwelle {K.ZOOM_HF_SCHWELLE}")
    pruef(K.ist_zoom(h2), f"2,8x hochskaliert (Lanczos) hf {h2:.4f} < Schwelle (echte Handy-Zoomfotos 0,001..0,005)")
    pa, pz = os.path.join(tmp, "a.jpg"), os.path.join(tmp, "z.jpg"); exif_jpg(pa, s, "nubia", "Z2462N", 5.25); exif_jpg(pz, z, "nubia", "Z2462N", 5.25)
    pruef(not K.ist_zoom(K.hf_anteil(pa)) and K.ist_zoom(K.hf_anteil(pz)), "auch als JPEG mit gleicher EXIF-Brennweite: 1x/Zoom getrennt")
    # 2 Geraeteschluessel
    ka = K.geraet_schluessel(pa, pa); pq = os.path.join(tmp, "q.jpg"); exif_jpg(pq, s.T.copy(), "nubia", "Z2462N", 5.25); kq = K.geraet_schluessel(pq, pq)
    pruef(ka == ("foto", "nubia", "Z2462N", 5.25, "", 1200, 1600) and kq[-2:] == (1600, 1200) and ka != kq, f"Schluessel {ka}, Querformat getrennt")
    pv = os.path.join(tmp, "eigen__video_frames_VID1__vf_003.jpg"); exif_jpg(pv, s[:192, :108]); pf = os.path.join(tmp, "video_frames_abc__vf_001.jpg"); exif_jpg(pf, s[:192, :108])
    pn = os.path.join(tmp, "commons__001.jpg"); exif_jpg(pn, s)
    pruef(K.geraet_schluessel(pv, pv) == ("video", "eigen", 108, 192) and K.geraet_schluessel(pf, pf) is None and K.geraet_schluessel(pn, pn) is None,
          "Videobild mit Quellpraefix = Geraet; Fremdvideo und Foto ohne EXIF -> None")
    # 3 Stufen
    E = [(f"e{i}", 2790 * (1 + rng.normal(0, 0.005)), False) for i in range(60)]
    E += [(f"a{i}", 7480 * (1 + 0.002 * i), True) for i in range(4)] + [(f"b{i}", 8005 + 3 * i, True) for i in range(6)] + [(f"c{i}", 8196 + 11 * i, True) for i in range(17)]
    E += [("entartet", 4000.0, False), ("null", 0.0, False), ("widerspruch", 2800.0, True)]
    st, einz, info = K.stufen(E); nam = {x["stufe"][:4]: x for x in st}
    pruef(len(st) == 3 and len(nam["1x"]["bilder"]) == 60, f"3 Stufen {[(x['stufe'], len(x['bilder'])) for x in st]}")
    zb = [x for x in st if x["stufe"] != "1x"]; zb.sort(key=lambda x: x["f_median"])
    pruef(len(zb) == 2 and len(zb[0]["bilder"]) == 4 and len(zb[1]["bilder"]) == 23, "Luecke 6,1 % trennt, 2,2 % bei 2,95x nicht (6 + 17 = eine Stufe)")
    pruef(set(einz) == {"entartet", "null", "widerspruch"}, f"einzeln {sorted(einz)}")
    st0, einz0, _ = K.stufen([(n, None, z) for n, _, z in E[:70]])
    pruef(len(st0) == 1 and len(st0[0]["bilder"]) == 60 and len(einz0) == 10, "ohne SfM: 1x eine Stufe, Zoomfotos einzeln")
    # 4 Tor
    k = ("foto", "nubia", "Z2462N", 5.25, "", 3000, 4000); B = [(n, k, i, f) for i, (n, f, _) in enumerate(E[:87])]
    g1, z1 = K.tor_kameras_je_geraet(B)
    zus = {n: j for j, x in enumerate(st) for n in x["bilder"]}; fz = {n: st[j]["f_median"] for n, j in zus.items()}
    g2, z2 = K.tor_kameras_je_geraet([(n, k, zus.get(n, 1000 + i), fz.get(n, f)) for i, (n, _, _, f) in enumerate(B)])
    pruef(g1 and not g2, f"Tor: Einzelkameras {z1[0]['kameras']}/{z1[0]['stufen']} Stufen GELB, zusammengelegt {z2[0]['kameras']}/{z2[0]['stufen']} gruen")
    # 5 Zusammenlegen + Ausgleich (pycolmap)
    try:
        import pycolmap
    except ImportError:
        pycolmap = None; pruef(False, "pycolmap fehlt - mit venv-colmap aufrufen")
    if pycolmap:
        d = os.path.join(tmp, "rek"); synth_rekonstruktion(d); rec = pycolmap.Reconstruction(d); vor = K.rueckprojektion_je_bild(rec)
        ids = sorted(rec.images); P = np.array([rec.cameras[rec.images[i].camera_id].params for i in ids])
        plan = dict(gruppen=[dict(camera_ids=sorted(rec.images[i].camera_id for i in ids), ziel_kamera=rec.images[ids[0]].camera_id, start=np.median(P, axis=0).tolist())])
        r2 = K.zusammenlegen(rec, plan, os.path.join(tmp, "txt")); K.ausgleich(r2, 200); nach = K.rueckprojektion_je_bild(r2)
        f2 = float(r2.cameras[rec.images[ids[0]].camera_id].params[0]); ok, tor = K.tor_nicht_schlechter(vor, nach, [rec.images[i].name for i in ids])
        pruef(len(r2.cameras) == 1 and len(r2.images) == len(ids), f"zusammengelegt: {len(rec.cameras)} -> {len(r2.cameras)} Kamera")
        pruef(abs(f2 / 700 - 1) < 0.01 and ok, f"Ausgleich f {f2:.1f} (wahr 700), Median {tor['median_vor']} -> {tor['median_nach']} px, Tor bestanden")
        okb, _ = K.tor_nicht_schlechter({"a": 1.0, "b": 1.0}, {"a": 1.2, "b": 1.3}, ["a", "b"])
        pruef(not okb, "Tor 'nicht schlechter' faellt bei +0,25 px Median")
        # 6 sfm_netz.kamera_gruppen
        import sfm_netz as SN
        fd = os.path.join(tmp, "fotos"); os.makedirs(fd)
        for i in range(3): exif_jpg(os.path.join(fd, f"00{i}_x.jpg"), szene(np.random.default_rng(10 + i)), "nubia", "Z2462N", 5.25)
        exif_jpg(os.path.join(fd, "003_x.jpg"), z, "nubia", "Z2462N", 5.25); exif_jpg(os.path.join(fd, "004_x.jpg"), szene(rng))
        G = SN.kamera_gruppen(tmp, dict(fotos_dir="fotos"), ["000", "001", "002", "003", "004"], fallback=False)
        pruef(sorted(G) == ["000", "001", "002"] and len(set(G.values())) == 1, f"sfm_netz.kamera_gruppen: Gruppe {sorted(G)} (Zoomfoto 003 und Foto ohne EXIF 004 einzeln)")
    print("FEHLER" if F else "alle Pruefungen bestanden"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
