#!/usr/bin/env python3
"""test_vorsprung_kantenparallaxe.py - Positiv- und Nullkontrolle fuer tools/vorsprung_kantenparallaxe.py (18.12.2026, Plan P0-C), CPU, ~20 s.

Synthetische Szene, Wandrahmen o=(0,0), d=(1,0), n=(0,1): Putz (hell) auf w=0 fuer u>0, Steinstreifen (dunkel) u in [-2,0) mit Vorderflaeche
w=v und Stirn u=0 (0<w<v). 10 Kameras im Bogen (beide Seiten der Kante, 0,8-1,3 cm/px), mit Rauschen und kleinen Posenfehlern.
Bekannte Dosen v = 0 / 0,02 / 0,05 / 0,10 m muessen mit |Fehler| <= 1,2 cm zurueckkommen (Positivkontrolle), v=0 nicht als Vorsprung
(Nullkontrolle). Ohne Kameras auf einer Seite: 'kein Mass' (laut, nie Ersatzwert)."""
import sys, os, tempfile, numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import vorsprung_kantenparallaxe as VK


def kamera(C, ziel, f=1500, W=900, H=700, rot_fehler=0.0, rng=None):
    z = ziel - C; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.vstack([x, y, z])
    if rot_fehler and rng is not None: R = cv2.Rodrigues(rng.normal(0, rot_fehler, 3))[0] @ R
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=(-R @ C).tolist(), f_px=float(f), cx=W / 2, cy=H / 2, k1=0.0)


def rendern(cam, v, rng):
    W, H = int(cam["cx"] * 2), int(cam["cy"] * 2); R = cv2.Rodrigues(np.array(cam["rvec"]))[0]; C = -R.T @ np.array(cam["t"])
    jj, ii = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    D = np.stack([(jj - cam["cx"]) / cam["f_px"], (ii - cam["cy"]) / cam["f_px"], np.ones_like(jj)], -1) @ R
    img = np.full((H, W), 40.0); best = np.full((H, W), np.inf)
    def treffer(s, maske, wert):
        nonlocal img, best
        m = maske & (s > 0) & (s < best); img[m] = wert[m] if isinstance(wert, np.ndarray) else wert; best[m] = s[m]
    with np.errstate(all="ignore"):
        s = (0 - C[1]) / D[..., 1]; P = C + s[..., None] * D                           # Putz w=0, u>0
        treffer(s, P[..., 0] >= 0, 215.0 + 10 * np.sin(P[..., 2] * 7))
        if v > 0:
            s = (v - C[1]) / D[..., 1]; P = C + s[..., None] * D                       # Steinfront w=v
            treffer(s, (P[..., 0] < 0) & (P[..., 0] > -2), 85.0 + 15 * (np.mod(P[..., 2], 0.45) < 0.03))
            s = (0 - C[0]) / D[..., 0]; P = C + s[..., None] * D                       # Stirn u=0
            treffer(s, (P[..., 1] >= 0) & (P[..., 1] <= v), 70.0)
        else:
            s = (0 - C[1]) / D[..., 1]; P = C + s[..., None] * D
            treffer(s, (P[..., 0] < 0) & (P[..., 0] > -2), 85.0 + 15 * (np.mod(P[..., 2], 0.45) < 0.03))
    img = cv2.GaussianBlur(img, (0, 0), 0.8) + rng.normal(0, 4, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def lauf(v, seiten=(-1, 1), seed=1):
    rng = np.random.default_rng(seed); d_ = tempfile.mkdtemp(prefix="vk_test_"); cams = {}
    for k, ang in enumerate(np.radians([-55, -45, -35, -25, -15, 15, 25, 35, 45, 55])):
        if np.sign(ang) not in seiten: continue
        dist = 15.0 + 2 * k % 3
        C = np.array([dist * np.sin(ang), dist * np.cos(ang), 3.0 + 0.3 * k])
        cam = kamera(C, np.array([0.0, 0.0, 6.0]), rot_fehler=0.0002, rng=rng)
        p = os.path.join(d_, f"k{k}.png"); cv2.imwrite(p, rendern(cam, v, rng)); cams[f"k{k}"] = (cam, p)
    J = dict(fassaden=[dict(id="t0", o=[0, 0], d=[1, 0], n=[0, 1], kanten=[dict(ende="anfang", richtung=1, u_stein=-2.0, u_kante=-2.0, z0=4.0, z1=8.0,
            steine=[dict(z0=4.0 + 0.5 * i, z1=4.45 + 0.5 * i, b=2.0 + (0.03 if i % 2 else -0.03)) for i in range(8)])])])
    E = VK.messen(None, J, "t0", "anfang", w_ref=0.0, cams=cams, boot=60, log=lambda *a: None)[0]
    __import__("shutil").rmtree(d_, ignore_errors=True)
    return E


def main():
    fehler = 0
    for v in (0.0, 0.02, 0.05, 0.10):
        E = lauf(v); vm = E["vorsprung_m"]
        ok = vm is not None and abs(vm - v) <= 0.012
        print(f"{'OK ' if ok else 'ROT'} Dosis v={v:.3f} m -> gemessen {vm} (sd {E['vorsprung_sd_boot_m']}, Fotos {E['n_fotos']})")
        fehler += not ok
    E = lauf(0.05, seiten=(1,))
    ok = E["vorsprung_m"] is None; print(f"{'OK ' if ok else 'ROT'} nur eine Seite -> kein Mass ({E['gemeinsam'].get('grund')})"); fehler += not ok
    # Uebernahme in ortsteine: buendig (untere Grenze <= 0) / vorstehend / ohne Mass unveraendert / Sweep-Mass hat Vorrang
    import ortsteine as OS
    J = dict(fassaden=[dict(id="f0", kanten=[dict(ende="anfang", z0=1.0, vorsprung_m=None), dict(ende="ende", z0=2.0, vorsprung_m=None),
                                             dict(ende="ende", z0=3.0, vorsprung_m=None), dict(ende="anfang", z0=4.0, vorsprung_m=0.05)])])
    E = lambda v, q: dict(vorsprung_m=v, n_fotos=9, mpp_max=0.015, gemeinsam=dict(v_boot_q=q, rest_m=0.05))
    P = dict(kanten={"f0|anfang|1.00": E(-0.011, [-0.03, -0.01, 0.012]), "f0|ende|2.00": E(0.06, [0.04, 0.06, 0.08]),
                     "f0|ende|3.00": dict(vorsprung_m=None), "f0|anfang|4.00": E(0.0, [-0.01, 0, 0.01])})
    n = OS.parallaxe_anwenden(J, P); k = J["fassaden"][0]["kanten"]
    ok = (n == 2 and k[0]["vorsprung_m"] == 0.0 and k[0]["vorsprung_buendig"] and k[1]["vorsprung_m"] == 0.06 and not k[1]["vorsprung_buendig"]
          and k[2]["vorsprung_m"] is None and k[3]["vorsprung_m"] == 0.05 and "vorsprung_buendig" not in k[3])
    print(f"{'OK ' if ok else 'ROT'} ortsteine.parallaxe_anwenden: buendig/vorstehend/ohne Mass/Sweep-Vorrang"); fehler += not ok
    print("ALLE OK" if not fehler else f"{fehler} ROT"); sys.exit(1 if fehler else 0)


if __name__ == "__main__":
    main()
