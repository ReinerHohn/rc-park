"""Fotosilhouette der Tuermchenhaube: Ausbauchung der Flanke (Himmelsgrenze) gegen die Sehne Traufspitze -> Dachspitze, rechte Seite (Himmel rechts)."""
import cv2, numpy as np, sys
S = '/tmp/claude-29999/-home-oem-git-rc-park/68998d5b-9f08-4fb5-a172-4b555ebc92ac/scratchpad/'
out = []
for nm in sys.argv[1:]:
    im = cv2.imread(S + 'crop_' + nm + '.png'); im = cv2.resize(im, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    H, W = im.shape[:2]; lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
    ref = np.median(lab[:H // 5, int(W * 0.45):int(W * 0.7)].reshape(-1, 3), 0)   # Himmel oben Mitte-rechts
    d = np.linalg.norm(lab - ref, axis=2); sky = (d < 18).astype(np.uint8)
    sky = cv2.morphologyEx(sky, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))   # Leitungen (duenn, dunkel) zu Himmel
    sky = cv2.morphologyEx(sky, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    # Spitze: oberste Zeile mit Nicht-Himmel rechts der linken Wand -> Achse
    ns = 1 - sky
    # rechte Grenze je Zeile = erster Himmelspixel rechts der Achse; Achse aus dem Knauf (oberstes schmales Nicht-Himmel-Stueck in der rechten Bildhaelfte-Mitte)
    cols = np.arange(W)
    top = None
    for y in range(H):
        r_ = ns[y].astype(np.int8); dd = np.diff(np.r_[0, r_, 0]); st = np.flatnonzero(dd == 1); en = np.flatnonzero(dd == -1)
        sp = [(a_, b_) for a_, b_ in zip(st, en) if a_ > W * 0.15 and b_ < W * 0.8 and b_ - a_ < W // 15]
        sp = [(a_, b_) for a_, b_ in sp if ns[y:y + H // 25, max(0, (a_ + b_) // 2 - 4):(a_ + b_) // 2 + 4].mean() > 0.6]   # Knauf/Stange: senkrecht durchgehend (keine Leitung)
        if sp: a_, b_ = sp[0]; top = (y, int((a_ + b_) // 2)); break
    if top is None: print(nm, 'keine Spitze'); continue
    ax = top[1]; xb = np.full(H, np.nan)
    for y in range(top[0], H):
        s_ = np.flatnonzero(sky[y, ax:]);
        if len(s_): xb[y] = s_[0]
    import scipy.ndimage as ndi
    hw = xb.copy(); ok = np.isfinite(hw); hw[~ok] = 0; hw = ndi.median_filter(hw, 31); hw[~ok] = np.nan
    ye = int(np.nanargmax(hw)); hwe = hw[ye]
    ya = ye
    while ya > top[0] and hw[ya - 1] >= 0.15 * hwe: ya -= 1
    ys = np.arange(ya, ye + 1); t = (ys - ya) / max(ye - ya, 1)
    sehne = hw[ya] + t * (hwe - hw[ya]); mid = (t >= 0.2) & (t <= 0.8)
    dev = hw[ys] - sehne; dm = dev[mid]; aus = float(np.nanmedian(dm)) if mid.any() else np.nan
    print(f"{nm}: Achse x {ax}, Spitze y {top[0]}, Dach y {ya}..{ye}, Traufe halb {hwe:.0f} px, Ausbauchung (Median Mitte) {aus:+.1f} px = {aus / hwe:+.3f} der Traufbreite (halb); Mittel {np.mean(dm) / hwe:+.3f}")
    vis = im.copy(); vis[sky == 1] = (vis[sky == 1] * 0.6 + np.array([255, 200, 0]) * 0.4).astype(np.uint8)
    for y, xv in zip(ys, hw[ys]): cv2.circle(vis, (int(ax + xv), int(y)), 2, (0, 0, 255), -1)
    cv2.line(vis, (int(ax + hw[ya]), ya), (int(ax + hwe), ye), (0, 255, 0), 2); cv2.line(vis, (ax, 0), (ax, H), (255, 0, 255), 1)
    out.append(cv2.resize(vis, (int(W * 400 / H), 400)))
cv2.imwrite(S + 'silh.jpg', np.hstack(out))
