"""Formklasse: Kuppel (Kugelhaube) gegen Kegel. Foto = Halbkreis-Kuppel auf einem Sockel. Modell A = Kuppel (richtig), Modell B = Kegel (Dreieck, falsch).
Erwartung: Modell B -> 'form falsch' (Kruemmung), Modell A -> 'form passt'."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/home/oem/git/rc-park/tests"); sys.path.insert(0, "/home/oem/git/rc-park/tools")
import test_kante_richtung as T
import kante_signiert as KS
def kuppel(n=400):
    a = np.linspace(0, np.pi, n)
    return np.stack([1.5 + 1.0 * np.cos(a), 2.0 + 1.0 * np.sin(a), np.full(n, T.Z0)], 1)
def sockel(n=200):
    t = np.linspace(0, 1, n)
    return np.vstack([np.stack([0.5 + 2.0 * t, np.full(n, 1.0), np.full(n, T.Z0)], 1),
                      np.stack([np.full(n, 0.5), 1.0 + 1.0 * t, np.full(n, T.Z0)], 1),
                      np.stack([np.full(n, 2.5), 1.0 + 1.0 * t, np.full(n, T.Z0)], 1)])
def kegel(n=400):
    t = np.linspace(0, 1, n)
    return np.vstack([np.stack([1.5 - 1.0 * t, 2.0 + 1.0 * t, np.full(n, T.Z0)], 1), np.stack([1.5 + 1.0 * t, 3.0 - 1.0 * t, np.full(n, T.Z0)], 1)])
def szene_k(wahr, modell, seed):
    rng = np.random.default_rng(seed)
    w = np.vstack([kuppel(), sockel()])
    mw = T.maske_poly(T.proj(w)); g = np.full((T.H, T.W), 120.0); g[mw] += 80
    g = np.clip(cv2.GaussianBlur(g, (0, 0), 1.0) + rng.normal(0, 3.0, (T.H, T.W)), 0, 255).astype(np.uint8)
    mm = T.maske_poly(T.proj(np.vstack([modell, sockel()])))
    td = np.where(mm, T.Z0, 0.0).astype(np.float32); md = np.where(mm, T.Z0, 12.0).astype(np.float32)
    return KS.messen(g, mm, mm, td, md, T.F)
import cv2
if __name__ == "__main__":
    for lab, mod in (("Modell A Kuppel (richtig)", kuppel()), ("Modell B Kegel (falsch)", kegel())):
        je = {f"f{i}": szene_k(None, mod, s) for i, s in enumerate((1, 2, 3, 4, 5))}
        u = KS.urteil(je)
        print(f"{lab:28s} form_urteil={u.get('form_urteil')} form_c_px={u.get('form_c_px')} form_schwelle={u.get('form_schwelle_px')} form_mehrheit={u.get('form_mehrheit')} urteil={u.get('urteil')}")
