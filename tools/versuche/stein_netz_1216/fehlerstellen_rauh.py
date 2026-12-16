"""P-S 16.12.2026: erzeugt RCPARK_STEIN_RAUH Fehlerstellen? Anteil der Zellen mit Rauheit (|neu-alt| > 1 mm) auf Foto-Putz (Maske 'putz'), in Oeffnungen/
Laibungen (Oeffnung + 10 cm), im Vordergrund (Fahrraeder: 'vordergrund' bzw. z < 1,3 m an w00) und auf generierten Zellen. Nur CPU."""
import sys, os, json, numpy as np
from scipy import ndimage as ndi
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_); import vergleich as V
out = []
for w in ("w00", "w05", "w01", "w07"):
    Z = np.load(f"{V.REL}/{w}_misch.npz"); px = float(Z["px"]); H = Z["rel"].shape[0]; zz = (H - 1 - np.arange(H) + 0.5) * px
    d = np.abs(np.load(f"{V.AUS}/{w}_misch_rauh_so.npy") - np.load(f"{V.AUS}/{w}_misch_so.npy")) > 0.001
    k = lambda n: np.asarray(Z[n], bool) if n in Z.files else np.zeros(d.shape, bool)
    oe = ndi.binary_dilation(k("oeffnung"), iterations=5); unten = (zz < 1.3)[:, None] & np.ones(d.shape, bool)
    e = dict(wand=w, rauh_zellen=int(d.sum()), auf_putz=int((d & k("putz")).sum()), in_oeffnung_laibung=int((d & oe).sum()), vordergrund=int((d & k("vordergrund")).sum()),
             generiert=int((d & k("generiert")).sum()), unter_1_3m=int((d & unten).sum()), unter_1_3m_anteil=round(float((d & unten).sum() / max(unten.sum(), 1)), 3))
    out.append(e); print(json.dumps(e))
json.dump(out, open(f"{V.AUS}/fehlerstellen_rauh.json", "w"), indent=1)
