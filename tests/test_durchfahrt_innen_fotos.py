#!/usr/bin/env python3
"""test_durchfahrt_innen_fotos.py - Innenform einer Tordurchfahrt aus Fotos (30.11.2026, Blindpruefung Befund 15: Tonnengewoelbe statt flacher Balkendecke).
Synthetisch, ohne Projektdaten: Torweg mit Spitzbogen-Stirn, gerendert aus Kameras vor dem Tor (Strahlverfolgung mit Zufallstextur).
  A FLACH:   Stirnbogen 1,0 m tief, dahinter flache Decke 6,0 m -> art 'flach', Decke +- 0,15, Stirntiefe +- 0,3.
  B GEWOELBE: Bogen durch die ganze Tiefe -> art 'gewoelbe' (keine flache Decke erfunden).
  C ZU WENIG FOTOS: 2 Kameras -> ok False + Fotoauftrag.
  D GENERATOR: Durchfahrt ohne Foto-Innenform -> ROT in audit/quellen_veto.json (vorher: stille ANNAHME, kein Eintrag); mit Foto-Innenform -> kein ROT.
Aufruf: tools/py tests/test_durchfahrt_innen_fotos.py   rc 0 = alles gruen."""
import sys, os, json, tempfile
import numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import durchfahrt_innen_fotos as DI
DI.MAX_REF = 3                                          # Testgroesse (3 statt 6 Referenzen); Verfahren unveraendert
from durchfahrt_pruefen import _bogen_z

FEHLER = []
def pruef(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: FEHLER.append(text)

O, D, N = np.array([0.0, 0.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0])       # Fassade y = 0, aussen +y; w = -y
X = dict(form="spitz", u=0.0, breite=4.0, kaempfer=3.0, scheitel=5.0, unten=0.0, wand_tiefe_m=0.0, tiefe_m=8.6, durchfahrt=True, gebaut=True, gegen="f01",
         beleg_durchfahrt=dict(dicke=8.0))
rng = np.random.default_rng(3); TX = cv2.GaussianBlur(rng.uniform(0, 255, (1024, 1024)).astype(np.float32), (0, 0), 1.2)
TX = (TX - TX.min()) / (TX.max() - TX.min()) * 220 + 20


def tex(a, b):
    i = (np.floor(a * 50).astype(int)) % 1024; j = (np.floor(b * 50).astype(int)) % 1024
    return TX[i, j]


def rendern(C, ziel, sv, decke, W=800, H=600, f=520.0):
    """Graubild: Fassade (Wand mit Bogenoeffnung), Torweg: Bogenlaibung bis Tiefe sv, dahinter flache Decke (decke=None: Bogen bis hinten), Seitenwaende, Boden."""
    C = np.asarray(C, float); fw = np.asarray(ziel, float) - C; fw /= np.linalg.norm(fw)
    r = np.cross(fw, [0, 0, 1.0]); r /= np.linalg.norm(r); dn = np.cross(fw, r); R = np.stack([r, dn, fw])     # Zeilen: x rechts, y unten, z vor
    yy, xx = np.mgrid[0:H, 0:W]; ray = np.stack([(xx - W / 2) / f, (yy - H / 2) / f, np.ones_like(xx, float)], -1).reshape(-1, 3) @ R
    hb = X["breite"] / 2; dicke = 8.0; img = np.full(len(ray), 128.0)
    t0 = (0.0 - C[1]) / ray[:, 1]; P0 = C + t0[:, None] * ray                      # Fassadenebene y = 0 (Kamera bei y > 0)
    vorn = (ray[:, 1] < 0) & (t0 > 0); a0 = P0[:, 0]; zb0 = _bogen_z("spitz", hb, X["kaempfer"], X["scheitel"], a0)
    loch = vorn & (np.abs(a0) < hb) & (P0[:, 2] < zb0) & (P0[:, 2] > 0)
    wand = vorn & ~loch; img[wand] = tex(P0[wand, 0] + 50, P0[wand, 2])
    idx = np.flatnonzero(loch); rr = ray[idx]; best = np.full(len(idx), np.inf); val = np.full(len(idx), 128.0)
    def nimm(t, ok, v):
        nonlocal best, val
        m = ok & (t > 0) & (t < best); best = np.where(m, t, best); val = np.where(m, v, val)
    # Laibung (Bogen) bis Tiefe sv: Marsch
    sv_ = dicke if decke is None else sv
    for wq in np.arange(0.0, sv_, 0.02):
        t = (-wq - C[1]) / rr[:, 1]; P = C + t[:, None] * rr; zb = _bogen_z("spitz", hb, X["kaempfer"], X["scheitel"], P[:, 0])
        nimm(t, (P[:, 2] >= zb) & (np.abs(P[:, 0]) < hb), tex(P[:, 0] + 7, -P[:, 1]))
    if decke is not None:
        t = (decke - C[2]) / rr[:, 2]; P = C + t[:, None] * rr; ok = (-P[:, 1] >= sv) & (-P[:, 1] <= dicke) & (np.abs(P[:, 0]) < hb); nimm(t, ok, tex(P[:, 0] + 7, -P[:, 1]))
        # Stirnwand-Rueckseite zwischen Bogen und Decke (Ebene w = sv)
        t = (-sv - C[1]) / rr[:, 1]; P = C + t[:, None] * rr; zb = _bogen_z("spitz", hb, X["kaempfer"], X["scheitel"], P[:, 0])
        nimm(t, (P[:, 2] > zb) & (P[:, 2] < decke) & (np.abs(P[:, 0]) < hb), tex(P[:, 0] + 90, P[:, 2]))
    for sg in (-1, 1):
        t = (sg * hb - C[0]) / rr[:, 0]; P = C + t[:, None] * rr; nimm(t, (-P[:, 1] > 0) & (-P[:, 1] < dicke) & (P[:, 2] > 0), tex(-P[:, 1] + 30 * sg, P[:, 2]))
    t = (0.0 - C[2]) / rr[:, 2]; P = C + t[:, None] * rr; nimm(t, (-P[:, 1] > 0) & (-P[:, 1] < dicke), tex(P[:, 0] + 60, -P[:, 1]))
    img[idx] = val
    rvec = cv2.Rodrigues(R)[0].ravel().tolist(); tt = (-R @ C).tolist()
    return img.reshape(H, W).astype(np.uint8), dict(rvec=rvec, t=tt, f_px=f, cx=W / 2, cy=H / 2, bild=[W, H])


def kameras(td, sv, decke, n=6):
    kams = {}
    for i in range(n):
        C = [-1.6 + 0.64 * i, 2.0 + 0.5 * (i % 3), 1.6 + 0.15 * (i % 2)]; im, K = rendern(C, [0.2 * (i - 3), -4.0, 5.8], sv, decke)
        pf = os.path.join(td, f"k{i}.png"); cv2.imwrite(pf, im); kams[f"k{i}"] = (K, pf)
    return kams


with tempfile.TemporaryDirectory() as td:
    print("A FLACH (Stirn 1,0 m, Decke 6,0 m)")
    B = DI.messen(td, dict(X), O, D, N, "f00", td, aus=td, kams=kameras(os.path.join(td), 1.0, 6.0))
    pruef(B.get("ok") and B.get("art") == "flach", f"art flach ({B.get('art')}, {B.get('grund')})")
    pruef(B.get("decke") is not None and abs(B["decke"] - 6.0) <= 0.15, f"Decke {B.get('decke')} (Soll 6,0 +- 0,15)")
    pruef(B.get("stirn_vorn") is not None and abs(B["stirn_vorn"] - 1.0) <= 0.3, f"Stirntiefe {B.get('stirn_vorn')} (Soll 1,0 +- 0,3)")
    pruef((B.get("gestalt_quelle") or {}).get("werkzeug") == "durchfahrt_innen_fotos", "gestalt_quelle gesetzt")
    x_ = dict(X); DI.eintragen(x_, B); pruef(bool(x_.get("innen")) and x_["innen"].get("gestalt_quelle"), "innen eingetragen (mit gestalt_quelle)")
    XA = x_
with tempfile.TemporaryDirectory() as td:
    print("B GEWOELBE (Bogen durch die ganze Tiefe)")
    B = DI.messen(td, dict(X), O, D, N, "f00", td, kams=kameras(td, 8.0, None))
    pruef(B.get("ok") and B.get("art") == "gewoelbe", f"art gewoelbe ({B.get('art')}, Decke {B.get('decke')}, {B.get('grund')})")
with tempfile.TemporaryDirectory() as td:
    print("C ZU WENIG FOTOS (2)")
    B = DI.messen(td, dict(X), O, D, N, "f00", td, kams=kameras(td, 1.0, 6.0, n=2))
    pruef(not B.get("ok") and "Fotoauftrag" not in str(B.get("grund")) and B.get("fotoauftrag"), f"keine Messung + Fotoauftrag ({B.get('grund')})")

print("E GEGENSEITE nicht messbar -> Decke vom Torweg (Gegenseite), Stirntiefe ANNAHME (P-D 16.12.: Platzhalter ausdruecklich, nie still gespiegelt)")
xg = dict(X); ok_ = DI.eintragen(xg, dict(ok=False, grund="nur 1 Kamera"), dict(ok=True, art="flach", decke=6.0, stirn_vorn=1.0, gestalt_quelle=XA["innen"]["gestalt_quelle"]))
pruef(ok_ and xg.get("innen", {}).get("decke") == 6.0 and any(a.startswith("ANNAHME: Stirntiefe vorn NICHT gemessen") for a in xg["innen"]["annahmen"]), f"innen von der Gegenseite ({xg.get('innen', {}).get('decke')})")

print("D GENERATOR: Innenform ohne Foto-Messung = ROT")
import bauteile as BT
from manifold3d import Manifold as M
for name, x_, soll_rot in (("ohne Fotomessung", dict(X), True), ("mit Fotomessung", XA, False)):
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "audit")); oj = os.path.join(td, "audit", "oeffnungen_auto.json")
        json.dump(dict(f00=dict(o=[0, 0], d=[1, 0], n=[0, 1], oeffnungen=[x_])), open(oj, "w"))
        BT.GQ.zuruecksetzen(); k, bel, zm = BT.oeffnungen_aus_json(M.cube((12.0, 8.0, 20.0)).translate((-6.0, -8.0, 0.0)), oj)
        vj = os.path.join(td, "audit", "quellen_veto.json"); V = json.load(open(vj)) if os.path.exists(vj) else {}
        rot = [e for e in (V.get("schritte") or {}).get("oeffnungen_aus_json", []) if e.get("art") == "annahme_innenform"]
        pruef(bool(rot) == soll_rot, f"{name}: ROT-Eintrag {'da' if rot else 'fehlt'} (Soll {'da' if soll_rot else 'keiner'})" + (f" - {rot[0]['text'][:90]}" if rot else ""))
print(f"test_durchfahrt_innen_fotos: {len(FEHLER)} Fehler"); sys.exit(1 if FEHLER else 0)
