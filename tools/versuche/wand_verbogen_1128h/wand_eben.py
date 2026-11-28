"""Wandebenheit/Lot/Randausfransung je Turmwand aus STL-Schnitten (nur lesen).
Aufruf: python wand_eben.py <name> <stl> <ebenen.json> <aus.npz>
"""
import sys, json, numpy as np, trimesh

name, stl, ebj, aus = sys.argv[1:5]
K = 87 / 1000.0  # mm H0 -> m real
m = trimesh.load(stl, force='mesh')
V = np.asarray(m.vertices) * K
m = trimesh.Trimesh(V, m.faces, process=False)
E = {e['id']: e for e in json.load(open(ebj))['ebenen']}
zs = np.arange(0.3, 36.5, 0.25)
res = {}
segs_all = []
for z in zs:
    lines = trimesh.intersections.mesh_plane(m, [0, 0, 1], [0, 0, z])
    if len(lines) == 0:
        segs_all.append(np.zeros((0, 2))); continue
    a = lines[:, 0, :2]; b = lines[:, 1, :2]
    L = np.linalg.norm(b - a, axis=1)
    n = np.maximum(1, np.ceil(L / 0.05)).astype(int)
    idx = np.repeat(np.arange(len(a)), n)
    f = np.concatenate([np.linspace(0, 1, k) for k in n])
    P = a[idx] + (b[idx] - a[idx]) * f[:, None]
    segs_all.append(P)
for wid in ('f00_wand', 'f01_wand', 'f02_wand', 'f03_wand'):
    e = E[wid]; o = np.array(e['o']); nn = np.array(e['n']); d = np.array(e['d'])
    u0, u1 = e['zone'][0], e['zone'][1]
    vb = [E[k] for k in E if E[k]['art'] == 'vorbau' and E[k]['fassade'] == e['fassade']]
    W, LO, HI, QUER = [], [], [], []
    for z, P in zip(zs, segs_all):
        if len(P) == 0:
            W.append(np.nan); LO.append(np.nan); HI.append(np.nan); QUER.append(np.nan); continue
        s = (P - o) @ nn; t = (P - o) @ d
        sel = (np.abs(s) < 2.0) & (t > u0 - 1.5) & (t < u1 + 1.5)
        s, t = s[sel], t[sel]
        bins = np.arange(u0 + 1.0, u1 - 1.0, 0.2)
        mx = []
        for b0 in bins:
            if any(v['zone'][2] <= z <= v['zone'][3] and v['zone'][0] - 0.5 <= b0 <= v['zone'][1] + 0.5 for v in vb):
                continue
            k = (t >= b0) & (t < b0 + 0.2)
            if k.sum(): mx.append(s[k].max())
        if len(mx) < 5:
            W.append(np.nan); LO.append(np.nan); HI.append(np.nan); QUER.append(np.nan); continue
        mx = np.array(mx); w = np.median(mx)
        W.append(w); QUER.append(np.percentile(np.abs(mx - w), 90))
        k = s > w - 0.25
        LO.append(t[k].min() if k.sum() else np.nan); HI.append(t[k].max() if k.sum() else np.nan)
    res[wid] = dict(w=np.array(W), lo=np.array(LO), hi=np.array(HI), quer=np.array(QUER))
np.savez(aus, zs=zs, **{f'{w}_{k}': v for w, d_ in res.items() for k, v in d_.items()})
# Schnitte fuer Draufsicht in drei Hoehen speichern
for zz in (3.0, 12.0, 25.0, 34.0):
    i = int(np.argmin(np.abs(zs - zz))); np.save(aus.replace('.npz', f'_z{zz:.0f}.npy'), segs_all[i][::3])
zi = np.concatenate([np.full(len(P), z) for z, P in zip(zs, segs_all)]); PP = np.concatenate(segs_all)
np.save(aus.replace('.npz', '_alle.npy'), np.c_[PP, zi][::2].astype(np.float32))
print(name, 'fertig')
