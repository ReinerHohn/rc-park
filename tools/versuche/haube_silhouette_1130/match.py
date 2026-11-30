import cv2, numpy as np, sys
B = '/media/oem/rcdaten/tmp/agent_pruefsatz_1129/dv_einzel/bilder/v3_a/rund_rund0_dach_'
O = '/media/oem/rcdaten/tmp/nachtrag_nord/images/'
S = '/tmp/claude-29999/-home-oem-git-rc-park/68998d5b-9f08-4fb5-a172-4b555ebc92ac/scratchpad/'
for nm in sys.argv[1:]:
    ov = cv2.imread(B + nm + '.jpg'); im = cv2.imread(O + nm + '.jpg')
    hsv = cv2.cvtColor(ov, cv2.COLOR_BGR2HSV); mask = ((hsv[:, :, 1] < 60)).astype(np.uint8) * 255
    tg = cv2.cvtColor(ov, cv2.COLOR_BGR2GRAY); ig = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    best = None
    for s in np.geomspace(0.5, 4.0, 22):
        W = int(ig.shape[1] * s)
        g = cv2.resize(ig, (W, int(ig.shape[0] * s)), interpolation=cv2.INTER_LINEAR)
        if g.shape[0] < tg.shape[0] or g.shape[1] < tg.shape[1]: continue
        r = cv2.matchTemplate(g, tg, cv2.TM_CCOEFF_NORMED, mask=mask)
        r[~np.isfinite(r)] = 0
        _, mx, _, loc = cv2.minMaxLoc(r)
        if best is None or mx > best[0]: best = (mx, W, loc, s)
    mx, W, loc, s = best
    x0, y0 = int(loc[0] / s), int(loc[1] / s); x1, y1 = int((loc[0] + tg.shape[1]) / s), int((loc[1] + tg.shape[0]) / s)
    print(nm, 'orig', ig.shape, 'score', round(mx, 4), 'W', W, 'box', (x0, y0, x1, y1))
    cv2.imwrite(S + 'crop_' + nm + '.png', im[y0:y1, x0:x1])
