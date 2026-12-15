# P-D Decke je Teilflaeche (15.12.2026): Deckenunterkante (Putz der Innenwand -> Balken/Bogen darueber) aus Fotokanten, je Innenwand und je Tiefe w.
# Weiterentwicklung der Diagnose decke_messen.py (Commit b47a3aee1, nur f00-Fotos): Rahmen f00 (w = Tiefe ab f00-Stirn, 0..dicke), Fotos von BEIDEN
# Torseiten + aus der Durchfahrt, automatisch gewaehlt (Kamera sieht die Wandstreifen) + Pflichtfotos per Argument.
# Je Foto/Wand/w: Punkte P(u_wand, w, z), z 6..11 projizieren, Sicht gegen das Netz OHNE Deckenprisma (embree), staerkste Hell->Dunkel-STUFE nach oben
# (0,3 m Fenster beidseitig) = Kante. Wand-Ebene bekannt -> Strahl/Ebene = 3D-Punkt; mehrere Fotos je Tiefe = Gegenprobe (Mehrheit/MAD, kein Mittel).
# Gestalt NUR aus Fotokanten (SPEC_GESTALT_AUS_FOTOKANTEN): Netz nur fuer Sicht/Verdeckung, nie als Hoehenquelle.
# Aufruf: tools/py tools/versuche/decke_teilflaechen.py <kurzkette-repo> <aus> [foto1,foto2,...] [--max 60]
import sys, os, json, numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HIER))
import aenderung_foto_tor as AT, abweichungsfinder as AF, fotokanten_tor as FK
K = sys.argv[1].rstrip("/") + "/"; aus = sys.argv[2]; os.makedirs(aus, exist_ok=True)
pflicht = [f for f in (sys.argv[3].split(",") if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else []) if f]
NMAX = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 60
objp = K + "modelle/schwabentor-1122/objekt.json"; obj = json.load(open(objp))
mesh, off = AT.mesh_laden(K + "modelle/stl/schwabentor-1122_1-87.stl", obj)
_c = mesh.triangles_center; _k = (_c[:, 0] > -14) & (_c[:, 0] < 10) & (_c[:, 1] > 6) & (_c[:, 1] < 25) & (_c[:, 2] < 14)
mesh = mesh.submesh([np.nonzero(_k)[0]], append=True)
O = json.load(open(K + "modelle/schwabentor-1122/audit/oeffnungen_auto.json"))["f00"]
I = [x for x in O["oeffnungen"] if x.get("durchfahrt")][0]["innen"]
o = np.array(O["o"]); d = np.array(O["d"]); n = np.array(O["n"]); DECKE = I["decke"]; DICKE = I["dicke"]
_c = mesh.triangles_center; _r = _c[:, :2] - o; _u = _r @ d; _w = -(_r @ n)
# Sicht: Innenraum der Durchfahrt (Decke UND Innenwaende) aus dem Netz, nur Stirnboegen/Aussenbau verdecken (Wandlage wird unten gesweept)
_dz = (_u > I["u_links"] - 1.0) & (_u < I["u_rechts"] + 1.0) & (_w > I["stirn_vorn"] + 0.02) & (_w < DICKE - I["stirn_hinten"] - 0.02) & (_c[:, 2] > 0.5)
mesh = mesh.submesh([np.nonzero(~_dz)[0]], append=True); print("NETZ ohne Durchfahrt-Innenraum", len(mesh.faces), "weg", int(_dz.sum()), flush=True)
from trimesh.ray.ray_pyembree import RayMeshIntersector as _RMI
ray = _RMI(mesh)
def P(u, w, z): xy = o + u * d - w * n; return np.c_[np.broadcast_to(xy[0], np.shape(z)), np.broadcast_to(xy[1], np.shape(z)), z]
DUS = [float(x) for x in sys.argv[sys.argv.index("--du") + 1].split(",")] if "--du" in sys.argv else [0.0]   # Wandlage-Sweep: du > 0 = Wand weiter aussen
WAENDE = (("links", I["u_links"]), ("rechts", I["u_rechts"]))
ZS = np.arange(6.0, 11.0001, 0.02); WS = np.arange(I["stirn_vorn"] + 0.3, DICKE - I["stirn_hinten"] - 0.3 + 1e-6, 0.25)
alle, _ = FK.kameras_waehlen(objp, obj, K, 100000); kam = {c["nr"]: c for c in alle}
def inf_von(c, P0): return dict(R=c["R"], t=np.array(c["k"]["t"], float), f=P0["f"], cx=P0["cx"], cy=P0["cy"], W=P0["W"], H=P0["H"])
def seite(Cc):
    w = -((Cc[:2] - o) @ n); return "f00" if w < 0 else ("f01" if w > DICKE else "innen")
# Auto-Wahl: Kamera sieht >= 6 der Wandstreifen-Mittelpunkte (z 8) im Bild; je Seite/Wand-Tiefe gleichmaessig, Pflichtfotos zuerst.
prob = np.array([P(u, w, np.array([8.0]))[0] for _, u in WAENDE for w in WS[::4]])
kand = []
for nr, c in kam.items():
    k = c.get("k") or {}
    if "t" not in k: continue
    R = np.asarray(c["R"], float); t = np.array(k["t"], float); Cc = -R.T @ t
    Xc = (R @ prob.T).T + t
    if (Xc[:, 2] > 1).sum() < 6: continue
    W_, H_ = float(k["bild"][0]), float(k["bild"][1]); f_ = float(k["f_px"])
    x = f_ * Xc[:, 0] / np.maximum(Xc[:, 2], 1e-3) + float(k.get("cx", W_ / 2)); y = f_ * Xc[:, 1] / np.maximum(Xc[:, 2], 1e-3) + float(k.get("cy", H_ / 2))
    nin = int(((Xc[:, 2] > 1) & (x > 0) & (x < W_) & (y > 0) & (y < H_)).sum())
    if nin >= 6: kand.append((nr, seite(Cc), nin, float(np.linalg.norm(Cc[:2] - (o - 0.5 * DICKE * n)))))
print("KANDIDATEN", len(kand), {s: sum(1 for x in kand if x[1] == s) for s in ("f00", "innen", "f01")}, flush=True)
# je Seite die naechsten (nah = scharf), Pflicht zuerst
wahl = [f for f in pflicht if f in kam] + [f for f in pflicht if f not in kam and print("FEHLT", f) and False]
for s in ("f01", "innen", "f00"):
    L = sorted([x for x in kand if x[1] == s and x[0] not in wahl], key=lambda x: x[3])
    wahl += [x[0] for x in L[: max(0, NMAX // 3)]]
print("GEWAEHLT", len(wahl), flush=True)
def messen(du):
  erg = {}; meta = {}
  for f in wahl:
      c = kam[f]; im, P0 = AF.foto_arbeit(c, 1600)
      if im is None: print("KEIN BILD", f); continue
      g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32), (5, 5), 0)
      inf = inf_von(c, P0); Cc = -np.asarray(inf["R"]).T @ inf["t"]; sd = seite(Cc)
      vis = im.copy(); zeilen = []
      for nm, u0 in WAENDE:
            u = u0 - du if nm == "links" else u0 + du
            for w in WS:
                X = P(u, w, ZS); uu, vv, zz, ok = AF._projektion(X, inf)
                if ok.mean() < 0.9: continue
                dv = X - Cc; L = np.linalg.norm(dv, axis=1)
                loc, ir, _ = ray.intersects_location(np.repeat(Cc[None], len(X), 0), dv / L[:, None], multiple_hits=False)
                frei = np.ones(len(X), bool)
                if len(loc): frei[ir[np.linalg.norm(loc - Cc, axis=1) < L[ir] - 0.15]] = False
                if frei.mean() < 0.2: continue                                   # >= 1 m freie Wandhoehe (Fernfotos durch die Stirnoeffnung)
                pix = np.hypot(np.diff(uu), np.diff(vv)).sum()
                if pix < 25: continue
                I_ = g[np.clip(vv, 0, g.shape[0] - 1), np.clip(uu, 0, g.shape[1] - 1)].astype(np.float64)
                h = int(round(0.3 / 0.02)); sc = np.full(len(ZS), -1e9)
                for j in range(h, len(ZS) - h):
                    if frei[j - h:j + h].all(): sc[j] = I_[j - h:j].mean() - I_[j:j + h].mean()
                j = int(np.argmax(sc)); sprung = float(sc[j])
                if sprung <= -1e8: continue
                zeilen.append((nm, round(float(w), 2), round(float(ZS[j]), 3), round(sprung, 1), round(pix / (ZS[-1] - ZS[0]), 1)))
                jm = int(np.argmin(np.abs(ZS - DECKE)))
                cv2.circle(vis, (int(uu[jm]), int(vv[jm])), 3, (255, 160, 0), -1)
                cv2.circle(vis, (int(uu[j]), int(vv[j])), 4, (0, 0, 255) if sprung >= 30 else (0, 200, 255), -1)
      if not zeilen: continue
      erg[f] = zeilen; meta[f] = sd
      cv2.imwrite(os.path.join(aus, f"{f}_du{du:+.1f}.jpg"), vis, [cv2.IMWRITE_JPEG_QUALITY, 80])
      s = [z for z in zeilen if z[3] >= 30]
      print(f"FOTO {f} [{sd}]: {len(s)}/{len(zeilen)} Stufen>=30" + (f", z Median {np.median([z[2] for z in s]):.2f} w {min(z[1] for z in s):.1f}..{max(z[1] for z in s):.1f}" if s else ""), flush=True)
  return erg, meta
# Teilflaechen: je Wand, je 1-m-Band der Tiefe: Median je Foto, dann Median ueber Fotos (>= 3 Fotos), MAD, Seiten der Fotos
ALLE = {}
for du in DUS:
 erg, meta = messen(du)
 B = {}
 for f, L in erg.items():
     for nm, w, z, sp, _ in L:
         if sp < 30: continue
         B.setdefault((nm, int(w)), {}).setdefault(f, []).append(z)
 band = []
 for (nm, wb), F in sorted(B.items()):
     v = np.array([np.median(x) for x in F.values()]); m = float(np.median(v)); mad = float(np.median(np.abs(v - m)))
     band.append(dict(wand=nm, w_von=wb, w_bis=wb + 1, n_fotos=len(v), z_median=round(m, 3), mad=round(mad, 3), z_min=round(float(v.min()), 3), z_max=round(float(v.max()), 3),
                      seiten={s: sum(1 for f in F if meta[f] == s) for s in ("f00", "innen", "f01")}, gemessen=bool(len(v) >= 3 and mad <= 0.25), je_foto={f: round(float(np.median(x)), 3) for f, x in F.items()}))
     print(f"BAND du {du:+.1f} {nm:6s} w {wb:2d}-{wb+1:2d}: n {len(v):2d} z {m:.2f} MAD {mad:.2f} ({v.min():.2f}..{v.max():.2f}) {band[-1]['seiten']} {'GEMESSEN' if band[-1]['gemessen'] else 'nicht gemessen'}")
 ALLE[f"{du:+.1f}"] = dict(baender=band, erg=erg, seite=meta)
json.dump(dict(stand=K, decke_modell=DECKE, dicke=DICKE, u_links=I["u_links"], u_rechts=I["u_rechts"], rahmen="f00 (w ab f00-Stirn)", je_du=ALLE), open(os.path.join(aus, "decke_teilflaechen.json"), "w"), indent=1)
print("JSON", os.path.join(aus, "decke_teilflaechen.json"))
