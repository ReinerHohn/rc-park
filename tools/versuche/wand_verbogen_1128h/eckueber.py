"""Eckueberstand: wie weit ragt Geometrie im Randstreifen (0,6 m an jedem Wandende) ueber die Wandflaeche (Median-Wandlage der Wandmitte) hinaus - je z-Scheibe."""
import sys, json, numpy as np
S, EB = sys.argv[1], sys.argv[2]
E = {e['id']: e for e in json.load(open(EB))['ebenen']}
st = {'b': 'Bestand 24.11.', 'e': '1128e', 'h': '1128h'}
seite = {'f00_wand': 'Nord', 'f01_wand': 'Sued', 'f02_wand': 'Ost', 'f03_wand': 'West'}
for k in st:
    A = np.load(f'{S}/{k}_alle.npy'); N = np.load(f'{S}/{k}.npz'); zs = N['zs']
    A = A[(A[:, 2] > 10.5) & (A[:, 2] < 35.5)]   # ueber Durchfahrt/Vorbau-Unterkante, unter Traufe
    out = []
    for w, nm in seite.items():
        e = E[w]; o = np.array(e['o']); n = np.array(e['n']); d = np.array(e['d']); u0, u1 = e['zone'][:2]
        s = (A[:, :2] - o) @ n; t = (A[:, :2] - o) @ d
        res = []
        for z in np.unique(A[:, 2]):
            wz = N[f'{w}_w'][np.argmin(np.abs(zs - z))]
            if not np.isfinite(wz): continue
            m = (A[:, 2] == z) & (np.abs(s - wz) < 1.0)
            for lo, hi in ((u0 - 1.0, u0 + 0.6), (u1 - 0.6, u1 + 1.0)):
                q = m & (t > lo) & (t < hi)
                if q.sum(): res.append(s[q].max() - wz)
        r = np.array(res)
        out.append(f"{nm}: Median {np.median(r)*100:+.0f} cm, p95 {np.percentile(r,95)*100:+.0f} cm, Anteil >10 cm {np.mean(r>0.10)*100:.0f} %")
    print(st[k], ' | '.join(out))
