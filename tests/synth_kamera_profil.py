"""Synthetischer Selbsttest des Handy-Kalibrierwerkzeugs tools/kamera_profil.py (02.12.2026, Nutzer /goal: Linseneffekte, Kalibrierung per Gitternetz).
Erzeugt N Fotos einer ChArUco-Tafel (11 x 8 Felder, 20 mm) mit bekannter Kamera (f, Hauptpunkt, Brown k1/k2), verschiedenen Lagen (auch Bildecken),
Unschaerfe, Rauschen, JPEG; ruft `kamera_profil.py rechnen` auf und vergleicht mit der Wahrheit:
  Brennweite, Hauptpunkt, Verzeichnung als VERSATZ am Bildrand (k1/k2/k3 tauschen sich gegenseitig aus, entscheidend ist der Versatz in px).
Bezug Synthetik V1: k1-Fehler 0,01 bei f 1500 entspricht am Bildrand ~2 px Versatz und gab 1,3 cm Scheinfehler; Soll hier < 0,5 px.
Aufruf: python synth_kamera_profil.py [N] [streu] -> Exit 0 wenn alle Sollwerte eingehalten.
Befund 02.12.: Tafel nur bis 0,35 der Halbbreite (Ecken nie erfasst): Ecken 1,26 px daneben; bis 0,45 (24 Fotos): max 0,49 px."""
import sys, os, json, subprocess, tempfile
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); WURZEL = os.path.dirname(HIER)
W, H, F, CX, CY = 2000, 1500, 1500.0, 1003.0, 748.0
K1, K2 = -0.08, 0.02
FELD = 0.020; SP, ZE = 11, 8; S = 120; RAND = 60           # Tafelbild: S px je Feld, weisser Rand


def tafelbild():
    b = cv2.aruco.CharucoBoard((SP, ZE), 1.0, 0.75, cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_5X5_100))
    im = b.generateImage((SP * S, ZE * S), marginSize=0)
    return cv2.copyMakeBorder(im, RAND, RAND, RAND, RAND, cv2.BORDER_CONSTANT, value=255)


def rot(ax, ay, az):
    return cv2.Rodrigues(np.array([ax, ay, az], float))[0]


def foto(tafel, R, t, rng):
    Kc = np.array([[F, 0, CX], [0, F, CY], [0, 0, 1.0]])
    A = np.array([[FELD / S, 0, -RAND * FELD / S], [0, FELD / S, -RAND * FELD / S], [0, 0, 1.0]])   # Tafelpixel -> Meter
    Hm = Kc @ np.column_stack([R[:, 0], R[:, 1], t]) @ A
    ideal = cv2.warpPerspective(tafel.astype(np.float32), Hm, (W, H), flags=cv2.INTER_AREA if False else cv2.INTER_LINEAR, borderValue=110.0)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    pts = np.stack([xx.ravel(), yy.ravel()], 1)[:, None, :]
    idl = cv2.undistortPoints(pts, Kc, np.array([K1, K2, 0, 0], float), P=Kc).reshape(H, W, 2)
    g = cv2.remap(ideal, idl[..., 0].astype(np.float32), idl[..., 1].astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    g = cv2.GaussianBlur(g, (0, 0), 0.8) + rng.normal(0, 2.0, g.shape)
    return np.clip(g, 0, 255).astype(np.uint8)


def randversatz(fx, fy, cx, cy, d):
    """Versatz [px] an 8 Randpunkten: wahre Kamera gegen Profil (dieselben Strahlen), MINUS Versatz der Bildmitte (eine gleichmaessige Verschiebung aus
    Hauptpunktfehler nimmt die Kamerapose der SfM auf; was bleibt, verzerrt die Form)."""
    rand = np.array([[W / 2, H / 2], [0, 0], [W / 2, 0], [W - 1, 0], [W - 1, H / 2], [W - 1, H - 1], [W / 2, H - 1], [0, H - 1], [0, H / 2]], np.float32)
    Kw = np.array([[F, 0, CX], [0, F, CY], [0, 0, 1.0]])
    strahl = cv2.undistortPoints(rand[:, None, :], Kw, np.array([K1, K2, 0, 0], float)).reshape(-1, 2)
    P3 = np.column_stack([strahl, np.ones(len(strahl))])
    Kp = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]])
    proj, _ = cv2.projectPoints(P3, np.zeros(3), np.zeros(3), Kp, np.array(d, float))
    e = proj.reshape(-1, 2) - rand
    return np.linalg.norm(e[1:] - e[0], axis=1)


def main(n=24, seed=3, streu=0.45):
    rng = np.random.default_rng(seed); tafel = tafelbild(); fehler = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(n):
            z = rng.uniform(0.28, 0.45)
            R = rot(rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(-0.35, 0.35))
            mitte = np.array([(SP * FELD) / 2, (ZE * FELD) / 2, 0.0])
            ziel = np.array([rng.uniform(-streu, streu) * W / F * z, rng.uniform(-streu, streu) * H / F * z, z])   # Tafel auch Richtung Bildecken
            t = ziel - R @ mitte
            cv2.imwrite(os.path.join(td, f"tafel_{i:02d}.jpg"), foto(tafel, R, t, rng), [cv2.IMWRITE_JPEG_QUALITY, 92])
        prof = os.path.join(td, "profil.json")
        r = subprocess.run([sys.executable, "-I", os.path.join(WURZEL, "tools", "kamera_profil.py"), "rechnen", td, prof, "--feld-mm", str(FELD * 1000)],
                           capture_output=True, text=True)
        if not os.path.exists(prof):
            print(r.stdout[-1500:], r.stderr[-1500:]); print("FEHLER: kein Profil"); return 1
        P = json.load(open(prof))
    dv = randversatz(P["fx"], P["fy"], P["cx"], P["cy"], [P["k1"], P["k2"], P["p1"], P["p2"], P["k3"]])
    print("Randversatz je Punkt (Ecke ol, Mitte o, Ecke or, Mitte r, Ecke ur, Mitte u, Ecke ul, Mitte l):", np.round(dv, 2).tolist())
    print(f"Fotos {P['fotos']}/{n}, Reprojektion {P['reprojektion_px']} px, Ecken {P.get('ecken')} ok={P.get('ecken_ok')}")
    print(f"fx {P['fx']:.2f} (wahr {F}), fy {P['fy']:.2f}, cx {P['cx']:.2f} (wahr {CX}), cy {P['cy']:.2f} (wahr {CY})")
    print(f"k1 {P['k1']:.4f} (wahr {K1}), k2 {P['k2']:.4f} (wahr {K2}), k3 {P['k3']:.4f}; Randversatz max {dv.max():.3f} px, Mittel {dv.mean():.3f} px")
    if abs(P["fx"] - F) > 0.005 * F: fehler.append(f"Brennweite {P['fx']:.1f} statt {F} (> 0,5 %)")
    if abs(P["cx"] - CX) > 5 or abs(P["cy"] - CY) > 5: fehler.append(f"Hauptpunkt ({P['cx']:.1f}, {P['cy']:.1f}) statt ({CX}, {CY}) (> 5 px)")
    if dv.max() > 0.5: fehler.append(f"Verzeichnung am Rand {dv.max():.2f} px daneben (Soll < 0,5 px; V1: 2 px = 1,3 cm Scheinfehler)")
    print("FEHLER: " + str(len(fehler)) + "".join("\n  " + f for f in fehler))
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 24, 3, float(sys.argv[2]) if len(sys.argv) > 2 else 0.45))
