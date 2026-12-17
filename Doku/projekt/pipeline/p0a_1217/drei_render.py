"""drei.py OBJEKT.json AUS.jpg --kasten o0 o1 d0 d1 u0 u1 z0 z1 [--kasten2 u0 u1 z0 z1] --stl NAME=pfad ... --fotos a,b,c
Foto | STL1 | STL2 je Zeile, gleicher Ausschnitt um den Kasten (rot = Kasten1, gruen = Kasten2, beide in der Wandebene, w aus dem STL per Strahl)."""
import sys, os, json, glob, cv2, numpy as np, trimesh
W_ = '/home/oem/git/rc-park/.claude/worktrees/agent-af965f83bdde6ef23/tools'
sys.path.insert(0, W_)
import render_kern as rk
a = sys.argv
objp = os.path.abspath(a[1]); od = os.path.dirname(objp); root = os.path.dirname(os.path.dirname(od)); obj = json.load(open(objp))
i = a.index('--kasten'); o0, o1, d0, d1, u0, u1, z0, z1 = map(float, a[i + 1:i + 9])
k2 = list(map(float, a[a.index('--kasten2') + 1:a.index('--kasten2') + 5])) if '--kasten2' in a else None
stls = []; j = a.index('--stl') + 1
while j < len(a) and not a[j].startswith('--'):
    n, p = a[j].rsplit('=', 1); m = trimesh.load(p); m.apply_scale(87.0 / 1000.0); stls.append((n, m)); j += 1
fotos = a[a.index('--fotos') + 1].split(',')
o = np.array([o0, o1]); d = np.array([d0, d1]); d /= np.linalg.norm(d); nrm = np.array([d[1], -d[0]])
# Wandebene: Strahl von aussen (beide Normalenrichtungen) auf das ERSTE STL in Kastenmitte
m0 = stls[0][1]; um, zm = (u0 + u1) / 2, (z0 + z1) / 2; best = None
for s in (1, -1):
    p = np.r_[o + d * um + s * nrm * 5.0, zm]; r = np.r_[-s * nrm, 0.0]
    loc, _, _ = m0.ray.intersects_location([p], [r])
    if len(loc):
        dist = np.linalg.norm(loc - p, axis=1); w = 5.0 - dist.min()
        if best is None or abs(w) < abs(best[0]): best = (w * s, s)
wv = best[0] if best else 0.0
def ecken(u0, u1, z0, z1, w):
    return np.array([np.r_[o + d * u + nrm * w, z] for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))])
zeilen = []
for f in fotos:
    K = json.load(open(os.path.join(od, 'messprotokoll', 'K-' + f + '.json')))['kamera']; R = cv2.Rodrigues(np.array(K['rvec']))[0]; t = np.array(K['t'])
    fp, cx, cy = K['f_px'], K['cx'], K['cy']
    im = cv2.imread((glob.glob(os.path.join(root, obj['fotos_dir'], f + '.*')) or glob.glob(os.path.join(root, obj['fotos_dir'], f + '_*')))[0]); H, W = im.shape[:2]
    k1 = float(K.get('k1') or 0.0)
    if k1: im = cv2.undistort(im, np.array([[fp, 0, cx], [0, fp, cy], [0, 0, 1.0]]), np.array([k1, 0, 0, 0.0]))
    def proj(P):
        c = (R @ P.T).T + t; return np.c_[fp * c[:, 0] / c[:, 2] + cx, fp * c[:, 1] / c[:, 2] + cy]
    E = proj(ecken(u0, u1, z0, z1, wv)); E2 = proj(ecken(*k2, wv)) if k2 else None
    allp = E if E2 is None else np.r_[E, E2]
    mx, my = allp.mean(0); hw = max(np.ptp(allp[:, 0]), np.ptp(allp[:, 1])) * (float(a[a.index('--zoom') + 1]) if '--zoom' in a else 1.6) + 40
    x0, y0, x1, y1 = int(max(mx - hw, 0)), int(max(my - hw, 0)), int(min(mx + hw, W)), int(min(my + hw, H))
    li = R.T @ np.array([-0.45, -0.75, -1.0]); li /= np.linalg.norm(li)
    teile = [im[y0:y1, x0:x1].copy()]
    for n, m in stls:
        res = rk.dreiecke_rastern(m, R, t, fp, cx - x0, cy - y0, x1 - x0, y1 - y0); fid = np.asarray(res[1]); tr = fid >= 0
        r = np.full((y1 - y0, x1 - x0), 235, np.uint8); r[tr] = (60 + 190 * np.clip(m.face_normals[fid[tr]] @ li, 0, 1)).astype(np.uint8)
        if '--kanten' in a:
            fi = fid.astype(np.int64); nn = np.zeros(fi.shape + (3,)); nn[tr] = m.face_normals[fi[tr]]
            dn = np.zeros(fi.shape, bool); dn[:, 1:] |= np.linalg.norm(nn[:, 1:] - nn[:, :-1], axis=2) > 0.3; dn[1:, :] |= np.linalg.norm(nn[1:] - nn[:-1], axis=2) > 0.3
            ov = cv2.cvtColor(cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR) // 2
            ov[cv2.dilate(dn.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0] = (0, 255, 255); teile.append(ov)
        else: teile.append(cv2.cvtColor(r, cv2.COLOR_GRAY2BGR))
    for b in teile:
        cv2.polylines(b, [(E - [x0, y0]).astype(np.int32)], True, (0, 0, 255), 2)
        if E2 is not None: cv2.polylines(b, [(E2 - [x0, y0]).astype(np.int32)], True, (0, 200, 0), 2)
    s = 400 / teile[0].shape[0]; teile = [cv2.resize(b, None, fx=s, fy=s) for b in teile]
    kopf = np.full((30, sum(b.shape[1] for b in teile), 3), 255, np.uint8)
    xs = 0
    for b, n in zip(teile, ['FOTO ' + f[-28:]] + [n for n, _ in stls]):
        cv2.putText(kopf, n, (xs + 5, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1); xs += b.shape[1]
    zeilen.append(np.vstack([kopf, np.hstack(teile)]))
bw = max(z.shape[1] for z in zeilen)
zeilen = [np.pad(z, ((0, 0), (0, bw - z.shape[1]), (0, 0)), constant_values=255) for z in zeilen]
cv2.imwrite(a[2], np.vstack(zeilen), [cv2.IMWRITE_JPEG_QUALITY, 85]); print('->', a[2], 'w', round(wv, 3))
