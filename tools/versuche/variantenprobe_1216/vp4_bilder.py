"""Schritt 4: Bilder frontal (Streiflicht) und streifend (Kamera 65 Grad zur Normalen) fuer A|B|C (+ B* Zusatz) und Foto; Stichproben-Bogen; STL je Variante."""
import json, numpy as np, cv2, struct
AUS = "/media/oem/rcdaten/tmp/variantenprobe_1216"
V = np.load(AUS + "/varianten.npz"); px = 0.01
FOTO = cv2.imread(AUS + "/foto_w00_ausgerichtet.jpg")          # Zeile 0 = oben
NAMEN = [("A", "A Kette 161602"), ("B", "B Kette + Netz nur in Luecken"), ("C", "C V3 Handmodell"), ("Bs", "B* ZUSATZ Netz-Hochpass ueberall")]


def normalen(h):
    gz, gu = np.gradient(h, px); L = np.sqrt(gu ** 2 + gz ** 2 + 1); return -gu / L, -gz / L, 1 / L     # (u, z, n)


def licht(h, az, el):
    nu, nz, nn = normalen(h); e, a = np.radians(el), np.radians(az)
    l = (np.cos(e) * np.sin(a), np.cos(e) * np.cos(a), np.sin(e))
    return np.clip(nu * l[0] + nz * l[1] + nn * l[2], 0, 1) * 0.85 + 0.15


def frontal(h):
    return (licht(h, 300, 18) * 255).astype(np.uint8)[::-1]


def streifend(h, th=50):
    s = licht(h, 270, 25)                                   # Licht von links (-u), flach
    t = np.radians(th); NZ, NU = h.shape; U = (np.arange(NU) + .5) * px; UU = np.broadcast_to(U, h.shape)
    x = UU * np.cos(t) - h * np.sin(t); d = UU * np.sin(t) + h * np.cos(t)
    ix = np.round((x - x.min()) / (px * 0.5)).astype(int); W = ix.max() + 1   # 0,5 cm je Spalte, damit keine Loecher
    img = np.full((NZ, W), np.nan); rows = np.broadcast_to(np.arange(NZ)[:, None], h.shape)
    o = np.argsort(d, axis=None)                            # hinten zuerst, vorne ueberschreibt
    img[rows.ravel()[o], ix.ravel()[o]] = s.ravel()[o]
    from scipy import ndimage as ndi
    m = np.isnan(img); idx = ndi.distance_transform_edt(m, return_distances=False, return_indices=True); img = img[tuple(idx)]   # leere Spalten = Nachbar
    img = (img * 255).astype(np.uint8)[::-1]
    return cv2.resize(img, (int(W * 0.5), NZ), interpolation=cv2.INTER_AREA)          # zurueck auf ~1 cm je Spalte


def tafel(bilder, titel, breite=None):
    out = []
    for b, t in zip(bilder, titel):
        b = cv2.cvtColor(b, cv2.COLOR_GRAY2BGR) if b.ndim == 2 else b
        b = cv2.resize(b, (int(b.shape[1] * 600 / b.shape[0]), 600)); b = cv2.copyMakeBorder(b, 46, 4, 4, 4, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        cv2.putText(b, t, (6, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 0, 200), 2); out.append(b)
    return np.hstack(out)


fr = [frontal(V[k]) for k, _ in NAMEN]; st = [streifend(V[k]) for k, _ in NAMEN]
fo_st = cv2.resize(FOTO, (st[0].shape[1], st[0].shape[0]))
T1 = tafel([FOTO] + fr, ["FOTO (9 SfM-Fotos, Median)"] + [t for _, t in NAMEN])
T2 = tafel([fo_st] + st, ["FOTO (gestaucht wie streifend)"] + [t + " streifend" for _, t in NAMEN])
kopf = np.full((40, max(T1.shape[1], T2.shape[1]), 3), 255, np.uint8)
cv2.putText(kopf, "VARIANTENPROBE w00 West, u 0-7,7 m, z 0-12 m - oben frontal Streiflicht, unten Kamera 50 Grad streifend. NUR PROBE, kein Kettenstand.", (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
def pad(T, w): return cv2.copyMakeBorder(T, 0, 0, 0, w - T.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255))
W = kopf.shape[1]; cv2.imwrite(AUS + "/vergleich_w00.jpg", np.vstack([kopf, pad(T1, W), pad(T2, W)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
# Luecken-Maske ueber dem Foto
L = V["luecke"][::-1]; ov = FOTO.copy(); ov[L] = (0.5 * ov[L] + [0, 0, 127]).astype(np.uint8)
cv2.imwrite(AUS + "/luecken_auf_foto.jpg", cv2.resize(np.hstack([FOTO, ov]), None, fx=0.5, fy=0.5))

# Stichproben-Bogen (50x50 cm, x3): Foto | A | B | B* | C
P = json.load(open(AUS + "/stichproben.json"))["proben"]; rows = []
for nm, pl in P.items():
    for i, j in pl:
        ii = V["A"].shape[0] - 1 - i
        cr = [FOTO[ii - 25:ii + 25, j - 25:j + 25]] + [fr[[k for k, _ in NAMEN].index(k)][ii - 25:ii + 25, j - 25:j + 25] for k in ("A", "B", "Bs", "C")]
        cr = [cv2.resize(cv2.cvtColor(c, cv2.COLOR_GRAY2BGR) if c.ndim == 2 else c, (150, 150), interpolation=cv2.INTER_NEAREST) for c in cr]
        lab = np.full((154, 170, 3), 255, np.uint8); cv2.putText(lab, nm, (4, 60), 0, 0.6, (0, 0, 0), 2); cv2.putText(lab, "u%.1f z%.1f" % (j * px, i * px), (4, 95), 0, 0.5, (0, 0, 0), 1)
        rows.append(np.hstack([lab] + [cv2.copyMakeBorder(c, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for c in cr]))
kopf2 = np.full((40, rows[0].shape[1], 3), 255, np.uint8)
for x, t in zip([170, 324, 478, 632, 786], ["Foto", "A", "B", "B* Zusatz", "C V3"]): cv2.putText(kopf2, t, (x + 8, 28), 0, 0.7, (0, 0, 200), 2)
cv2.imwrite(AUS + "/stichproben_fugen.jpg", np.vstack([kopf2] + [cv2.resize(r, (rows[0].shape[1], r.shape[0] + 4)) for r in rows]))


def stl_hoehenfeld(h, pfad, schritt=2, hinten=-0.40):
    """Hoehenfeld (m) als geschlossener Koerper, 2 cm Raster, H0 mm (1:87) im Wandrahmen (u, n, z)."""
    h = h[::schritt, ::schritt]; NZ, NU = h.shape; s = 1000 / 87.0; d = px * schritt
    U = np.arange(NU) * d; Z = np.arange(NZ) * d
    vo = np.stack(np.meshgrid(U, Z), -1); top = np.dstack([vo[..., 0], h, vo[..., 1]]) * s; bot = np.dstack([vo[..., 0], np.full_like(h, hinten), vo[..., 1]]) * s
    tr = []
    def quad(a, b, c, e): tr.extend([(a, b, c), (a, c, e)])
    for zi in range(NZ - 1):
        for ui in range(NU - 1):
            quad(top[zi, ui], top[zi, ui + 1], top[zi + 1, ui + 1], top[zi + 1, ui]); quad(bot[zi, ui], bot[zi + 1, ui], bot[zi + 1, ui + 1], bot[zi, ui + 1])
    for ui in range(NU - 1):
        quad(bot[0, ui], bot[0, ui + 1], top[0, ui + 1], top[0, ui]); quad(top[-1, ui], top[-1, ui + 1], bot[-1, ui + 1], bot[-1, ui])
    for zi in range(NZ - 1):
        quad(bot[zi, 0], top[zi, 0], top[zi + 1, 0], bot[zi + 1, 0]); quad(top[zi, -1], bot[zi, -1], bot[zi + 1, -1], top[zi + 1, -1])
    T = np.array(tr, np.float32)
    with open(pfad, "wb") as f:
        f.write(b"variantenprobe w00".ljust(80, b" ")); f.write(struct.pack("<I", len(T)))
        rec = np.zeros(len(T), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]); rec["v"] = T; f.write(rec.tobytes())
for k, t in NAMEN:
    stl_hoehenfeld(V[k], AUS + "/w00_%s.stl" % k)
print("fertig")
