# P-D Decke: Variantenbild fuer die Nutzerwahl - oben Laengsschnitt durch die Durchfahrt (Bestand | eine Hoehe | gestuft) mit den Fotokanten-Messpunkten
# je Teilflaeche, unten je Variante die Deckenkante (Wand/Decke) in zwei Fotos (vorne/hinten sichtbar) eingezeichnet.
# Aufruf: venv-seg python tools/versuche/decke_varianten_bild.py <bestand-repo> <teilflaechen.json> <du> <aus.jpg> name=stl ...
import sys, os, json, numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HIER))
import aenderung_foto_tor as AT, abweichungsfinder as AF, fotokanten_tor as FK
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
K = sys.argv[1].rstrip("/") + "/"; T = json.load(open(sys.argv[2])); DU = sys.argv[3]; ausp = sys.argv[4]
VAR = [a.split("=", 1) for a in sys.argv[5:]]
objp = K + "modelle/schwabentor-1122/objekt.json"; obj = json.load(open(objp))
O = json.load(open(K + "modelle/schwabentor-1122/audit/oeffnungen_auto.json"))["f00"]
I = [x for x in O["oeffnungen"] if x.get("durchfahrt")][0]["innen"]
o = np.array(O["o"]); d = np.array(O["d"]); n = np.array(O["n"])
um = 0.5 * (I["u_links"] + I["u_rechts"])
fig, ax = plt.subplots(1, len(VAR), figsize=(6 * len(VAR), 4.2), sharey=True)
deckenlinie = {}
for a, (nm, stl) in zip(np.atleast_1d(ax), VAR):
    m, off = AT.mesh_laden(stl, obj)
    # Schnitt in der Ebene u = Mitte (Normale d)
    p0 = np.r_[o + um * d, 0.0]; sec = m.section(plane_origin=p0, plane_normal=np.r_[d, 0.0])
    for e in sec.discrete:
        w = -((e[:, :2] - o) @ n); a.plot(w, e[:, 2], "k-", lw=0.6)
    # Deckenhoehe je w (Mitte): hoechster Netzpunkt unter 12 m innerhalb der Durchfahrt per Strahl von unten
    ws = np.linspace(I["stirn_vorn"] - 0.6, I["dicke"] - I["stirn_hinten"] + 0.6, 120)
    st = np.array([np.r_[o + um * d - w * n, 1.0] for w in ws])
    loc, ir, _ = m.ray.intersects_location(st, np.tile([0, 0, 1.0], (len(ws), 1)), multiple_hits=False)
    zc = np.full(len(ws), np.nan); zc[ir] = loc[:, 2]; deckenlinie[nm] = (ws, zc)
    a.plot(ws, zc, "-", color="tab:blue", lw=2, label="Decke Modell")
    for b in T["je_du"][DU]["baender"]:
        if not b["gemessen"]: continue
        c = "tab:red" if b["wand"] == "links" else "tab:orange"
        a.errorbar(0.5 * (b["w_von"] + b["w_bis"]), b["z_median"], yerr=max(b["mad"], 0.03), fmt="o", color=c, ms=4)
        a.text(0.5 * (b["w_von"] + b["w_bis"]), b["z_median"] + 0.15, f"{b['z_median']:.2f}\nn{b['n_fotos']}", fontsize=6, ha="center", color=c)
    a.set_xlim(-1.5, I["dicke"] + 1.5); a.set_ylim(4, 12); a.set_title(nm, fontsize=10); a.set_xlabel("Tiefe w ab f00-Stirn [m] (rot links, orange rechts gemessen)")
    a.axhline(7.313, color="gray", ls=":", lw=0.8)
np.atleast_1d(ax)[0].set_ylabel("z [m]")
plt.tight_layout(); tmp = ausp + ".schnitt.png"; plt.savefig(tmp, dpi=110); plt.close()
oben = cv2.imread(tmp)
# Fotos: Wand/Decke-Kante je Variante (Linie entlang beider Waende in z = Variantendecke) - aus den Modell-Deckenhoehen oben
alle, _ = FK.kameras_waehlen(objp, obj, K, 100000); kam = {c["nr"]: c for c in alle}
farben = [(255, 160, 0), (0, 0, 255), (0, 200, 0), (255, 0, 255)]
reihen = []
du = float(DU)
for f in ("IMG_20261126_164022_1", "IMG_20261126_164229"):
    c = kam.get(f)
    if c is None: continue
    im, P0 = AF.foto_arbeit(c, 1200); inf = dict(R=c["R"], t=np.array(c["k"]["t"], float), f=P0["f"], cx=P0["cx"], cy=P0["cy"], W=P0["W"], H=P0["H"])
    for (nm, _), col in zip(VAR, farben):
        ws, zc = deckenlinie[nm]; ok_ = np.isfinite(zc) & (ws > I["stirn_vorn"]) & (ws < I["dicke"] - I["stirn_hinten"])
        for u in (I["u_links"] - du, I["u_rechts"] + du):
            X = np.array([np.r_[o + u * d - w * n, z] for w, z in zip(ws[ok_], zc[ok_])])
            uu, vv, _, ok = AF._projektion(X, inf)
            for i in range(len(X) - 1):
                if ok[i] and ok[i + 1]: cv2.line(im, (int(uu[i]), int(vv[i])), (int(uu[i + 1]), int(vv[i + 1])), col, 2)
    y = 30
    for (nm, _), col in zip(VAR, farben): cv2.putText(im, nm, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, col, 2); y += 30
    cv2.putText(im, f, (10, im.shape[0] - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    reihen.append(im)
if reihen:
    h = min(r.shape[0] for r in reihen); unten = np.hstack([cv2.resize(r, (int(r.shape[1] * h / r.shape[0]), h)) for r in reihen])
    s = oben.shape[1] / unten.shape[1]; unten = cv2.resize(unten, (oben.shape[1], int(unten.shape[0] * s)))
    oben = np.vstack([oben, unten])
cv2.imwrite(ausp, oben, [cv2.IMWRITE_JPEG_QUALITY, 85]); print("BILD", ausp)
