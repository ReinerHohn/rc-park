#!/usr/bin/env python3
"""fuss_koerper_messen.py <picks.json> --kdir <messprotokoll> --stl <modell.stl> --aus <audit/fuss_koerper.json> [--massstab 87]
KOERPER VOR DER WANDFLUCHT (Wandbrunnen-Stock, Becken, Sockel) aus GEPICKTEN FOTOKANTEN (18.12.2026, Planschritt P0-C, Finder-Luecke M1).

Warum gepickt statt Sweep: S04b-S04f (Doku/projekt/kanten-messen/finder_fuss_koerper_1210.md) haben gemessen, dass der automatische Kanten-Tiefen-Sweep
am Brunnen nicht ueber den Zufall kommt (Trennschaerfe 0,30-0,43 < 0,5; Bossenquader + Ornament saettigen die Partnerkarte). Der Hand-Schritt des
Handmodells (Punkte aus guten Fotos picken -> Mass -> Bauart, Skill v3-rezept B1) wird hier reproduzierbar: die Pixel stehen im Messprotokoll
(picks.json, je Beobachtung Foto + u,v), dieses Werkzeug trianguliert sie mit den K-Kameras (SfM-Posen, Modellrahmen m) und schreibt nur Masse.

Grundgroessen in picks.json (Namen frei; Werte = Listen [foto, u, v], Pixel im Originalfoto):
  senkrecht: {NAME: [[foto,u,v], ...]}  senkrechte Kante (Pick irgendwo auf der Kante) -> Grundrisslage xy (waagerechte Peilungen, >= 2 Fotos)
  punkte:    {NAME: [[foto,u,v], ...]}  Eckpunkt -> xyz (Strahlen kleinste Quadrate, >= 2 Fotos), Rest je Foto in px
  hoehen:    {NAME: {"an": SENKRECHT, "obs": [[foto,u,v], ...]}}  z je Foto am Ort der senkrechten Kante (Median, Spanne)
  tangenten: {NAME: [foto,u,v]}  senkrechte Silhouettenkante eines runden Koerpers -> Tangente im Grundriss (Peilstrahl)
Koerper (Formklasse am Foto entschieden, Masse NUR aus den Grundgroessen):
  quader_an_wand:      vorn [A, B] (senkrecht- oder punkte-Namen), z0, z1 -> Prisma bis zur Wand (+ EINBINDE_M in die Wand)
  halbellipse_an_wand: punkte [..] auf dem Rand, tangenten [..], z0, z1 -> Halbellipse, Mitte auf der Wandflucht (Achse = Wandnormale)
  z-Angaben: "boden" (Modellfuss unter dem Grundriss = Lage, kein Mass), "hoehe:NAME", "punkt:NAME" (z des Punktes), "punkte:A,B" (Mittel).
Wandflucht: Strahl vom Koerper zur Wand gegen das Modell (--stl; Lage aus dem vorhandenen Fotokanten-Modell, nie Wolke).
Ausgabe: {koerper: [{name, formklasse, grundriss [[x,y]..], z [z0,z1], masse, streuung, gestalt_quelle}], nicht_gebaut: [...]} -> bauteile.vorkoerper_aus_json.
Ein Koerper mit < MIN_FOTOS verschiedenen Fotos, Restfehler > REST_MAX_PX oder Ellipsen-Rest > ELL_REST_MAX_M wird NICHT ausgegeben (nicht_gebaut mit Grund).
Umgebung: tools/py tools/fuss_koerper_messen.py ... (numpy, cv2, scipy, trimesh). Test: tools/test_fuss_koerper.py.
"""
import sys, os, json, math, argparse
import numpy as np

EINBINDE_M = 0.10      # Koerper greift so tief in die Wand (Vereinigung ohne Spalt); kein Gestaltmass, nur Verbindung
MIN_FOTOS = 3          # wie gestalt_quelle.MIN_FOTOS
REST_MAX_PX = 25.0     # groesster Rueckprojektionsfehler eines Eckpunkts (px); darueber Fotos uneinig -> nicht bauen
ELL_REST_MAX_M = 0.12  # groesster Rest einer Halbellipse (Tangentenabstand bzw. Randpunkt) in m
SEG = 32               # Polygonpunkte der Halbellipse
STREU_MAX_M = 0.15     # Anlauf: groesster Abstand der Paarloesungen einer Fusskante (Auftrag P0-C: bauen nur bei Streuung <= 0,15 m)


def _cv2():
    import cv2; return cv2


def kamera(kdir, nr, _c={}):
    if nr not in _c: _c[nr] = json.load(open(os.path.join(kdir, "K-%s.json" % nr)))["kamera"]
    return _c[nr]


def strahl(K, uv):
    """Pixel -> Strahl (Kamerazentrum, Richtung) im Modellrahmen; radiale Verzeichnung k1 (SIMPLE_RADIAL) per Fixpunkt entfernt."""
    cv2 = _cv2()
    x = (uv[0] - K["cx"]) / K["f_px"]; y = (uv[1] - K["cy"]) / K["f_px"]; k1 = float(K.get("k1") or 0.0); xu, yu = x, y
    for _ in range(20): r2 = xu * xu + yu * yu; xu, yu = x / (1 + k1 * r2), y / (1 + k1 * r2)
    R, _ = cv2.Rodrigues(np.array(K["rvec"], float)); c = -R.T @ np.array(K["t"], float); d = R.T @ np.array([xu, yu, 1.0])
    return c, d / np.linalg.norm(d)


def projizieren(K, P):
    cv2 = _cv2(); R, _ = cv2.Rodrigues(np.array(K["rvec"], float)); pc = R @ np.asarray(P, float) + np.array(K["t"], float)
    x, y = pc[0] / pc[2], pc[1] / pc[2]; k1 = float(K.get("k1") or 0.0); r2 = x * x + y * y
    return np.array([K["f_px"] * x * (1 + k1 * r2) + K["cx"], K["f_px"] * y * (1 + k1 * r2) + K["cy"]])


def punkt(kdir, obs):
    A = np.zeros((3, 3)); b = np.zeros(3)
    for nr, u, v in obs:
        c, d = strahl(kamera(kdir, nr), (u, v)); M = np.eye(3) - np.outer(d, d); A += M; b += M @ c
    P = np.linalg.solve(A, b)
    return P, [float(np.linalg.norm(projizieren(kamera(kdir, nr), P) - (u, v))) for nr, u, v in obs]


def senkrecht(kdir, obs):
    A = np.zeros((2, 2)); b = np.zeros(2); L = []
    for nr, u, v in obs:
        c, d = strahl(kamera(kdir, nr), (u, v)); d2 = d[:2] / np.linalg.norm(d[:2]); M = np.eye(2) - np.outer(d2, d2); A += M; b += M @ c[:2]; L.append((c[:2], d2))
    P = np.linalg.solve(A, b)
    return P, [float(np.linalg.norm((np.eye(2) - np.outer(d2, d2)) @ (P - c))) for c, d2 in L]


def senkrecht_streuung(kdir, obs, winkel_min_grad=15.0):
    """Streuung einer senkrechten Kante: Loesungen aller Fotopaare mit Peilwinkel >= winkel_min_grad (schleifende Paare sind schlecht
    konditioniert und zaehlen nicht); Rueckgabe max. Abstand der Paarloesungen (m) und Zahl gueltiger Paare."""
    import itertools
    sol = []
    for a, b in itertools.combinations(obs, 2):
        da = strahl(kamera(kdir, a[0]), (a[1], a[2]))[1][:2]; db = strahl(kamera(kdir, b[0]), (b[1], b[2]))[1][:2]
        w = math.degrees(math.acos(min(1.0, abs(float(np.dot(da, db)) / (np.linalg.norm(da) * np.linalg.norm(db))))))
        if w >= winkel_min_grad: sol.append(senkrecht(kdir, [a, b])[0])
    if len(sol) < 2: return None, len(sol)
    return float(max(np.linalg.norm(p - q) for p in sol for q in sol)), len(sol)


def wand_naechster(mesh, p, z):
    """Naechster Punkt der Modellwand (Schnitt bei Hoehe z) zum Grundrisspunkt p - Anschluss eines Vorkoerpers an die Wand (Lage, nicht Gestalt)."""
    s = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: return None
    best = None
    for e in s.discrete:
        for a, b in zip(e[:-1, :2], e[1:, :2]):
            ab = b - a; t = float(np.clip(np.dot(p - a, ab) / max(np.dot(ab, ab), 1e-12), 0, 1)); q = a + t * ab; d = float(np.linalg.norm(p - q))
            if best is None or d < best[0]: best = (d, q)
    return None if best is None else best[1]


def hoehe_an(kdir, xy, obs):
    z = []
    for nr, u, v in obs:
        c, d = strahl(kamera(kdir, nr), (u, v)); d2 = d[:2]; t = float(np.dot(np.asarray(xy) - c[:2], d2) / np.dot(d2, d2)); z.append(float(c[2] + t * d[2]))
    return z


def tangente(kdir, ob):
    """Peilstrahl einer senkrechten Silhouettenkante -> Gerade n.p = d im Grundriss (n Einheitsnormale)."""
    nr, u, v = ob; c, d = strahl(kamera(kdir, nr), (u, v)); d2 = d[:2] / np.linalg.norm(d[:2]); n = np.array([-d2[1], d2[0]])
    return n, float(n @ c[:2])


def wand_abstand(mesh, p, richtung, z):
    """Abstand von p (xy) entlang richtung (xy, Einheit) bis zur ersten Modellflaeche in Hoehe z; None ohne Treffer."""
    o = np.array([[p[0], p[1], z]]); d = np.array([[richtung[0], richtung[1], 0.0]])
    loc, ri, _ = mesh.ray.intersects_location(o, d, multiple_hits=False)
    return None if len(loc) == 0 else float(np.linalg.norm(loc[0][:2] - np.asarray(p)))


def boden_z(mesh, p, richtung, z_start):
    """Wandfuss = tiefstes z, in dem ein waagerechter Strahl von p in Richtung zur Wand noch das Modell trifft (Schritt 5 cm, dann Halbierung auf 5 mm)
    - LAGE (Fuss der Wand, an die der Koerper anschliesst), kein Gestaltmass."""
    if wand_abstand(mesh, p, richtung, z_start) is None: raise ValueError("kein Modellfuss an der Wand (Strahl ohne Treffer)")
    hi = z_start; lo = z_start - 0.05
    while wand_abstand(mesh, p, richtung, lo) is not None:
        hi = lo; lo -= 0.05
        if lo < z_start - 30: raise ValueError("Wandfuss nicht gefunden")
    while hi - lo > 0.005:
        m = 0.5 * (hi + lo)
        if wand_abstand(mesh, p, richtung, m) is None: lo = m
        else: hi = m
    return float(hi)


def halbellipse_fit(mitte_wand, n_aus, punkte_xy, tangenten):
    """Halbellipse an der Wand: Mitte = Wandpunkt + s*t (t = Wandrichtung), Halbachsen a (aus der Wand), b (entlang). Unbekannte s, a, b."""
    from scipy.optimize import least_squares
    n_aus = np.asarray(n_aus, float) / np.linalg.norm(n_aus); t = np.array([-n_aus[1], n_aus[0]]); W = np.asarray(mitte_wand, float)

    WS = np.linspace(-np.pi / 2, np.pi / 2, 721)

    def lok(p, s): q = np.asarray(p) - (W + s * t); return q @ n_aus, q @ t

    def res(x):
        s, a, b = x; r = []
        for p in punkte_xy:
            u, w = lok(p, s); r.append((np.hypot(u / a, w / b) - 1.0) * min(a, b))
        c = W + s * t; Q = c + a * np.cos(WS)[:, None] * n_aus + b * np.sin(WS)[:, None] * t     # nur die VORDERE Haelfte (Silhouette kann das Ende an der Wand sein)
        for n, d in tangenten:
            sg = 1.0 if n @ c - d >= 0 else -1.0; r.append(float(np.min(sg * (Q @ n - d))))
        return r
    u0 = max(0.3, max(lok(p, 0.0)[0] for p in punkte_xy) if punkte_xy else 1.0)
    s = least_squares(res, [0.0, u0, 0.8], bounds=([-5, 0.05, 0.05], [5, 5, 5]))
    sx, a, b = s.x; c = W + sx * t
    ws = np.linspace(-np.pi / 2, np.pi / 2, SEG)
    poly = [(c + a * np.cos(w) * n_aus + b * np.sin(w) * t).tolist() for w in ws]
    return dict(mitte=c.tolist(), a=float(a), b=float(b), rest=[float(v) for v in s.fun], poly=poly, t=t, n=n_aus)


def z_wert(spec, G, mesh, poly):
    if spec == "boden": raise ValueError("'boden' nur als z0")
    art, nm = spec.split(":", 1)
    if art == "hoehe": return float(np.median(G["hoehen"][nm]["z"])), "Fotokanten " + nm
    if art == "punkt": return float(G["punkte"][nm]["xyz"][2]), "Fotokanten " + nm
    if art == "punkte":
        return float(np.mean([G["punkte"][k]["xyz"][2] for k in nm.split(",")])), "Fotokanten " + nm
    raise ValueError("z-Angabe unbekannt: %s (erlaubt: boden, hoehe:N, punkt:N, punkte:A,B - keine Zahl)" % spec)


def xy_von(nm, G):
    if nm in G["senkrecht"]: return np.array(G["senkrecht"][nm]["xy"])
    if nm in G["punkte"]: return np.array(G["punkte"][nm]["xyz"][:2])
    raise KeyError(nm)


def fotos_von(namen, P):
    f = set()
    for nm in namen:
        for grp in ("senkrecht", "punkte"):
            for o in P.get(grp, {}).get(nm, []): f.add(o[0])
        if nm in P.get("hoehen", {}):
            for o in P["hoehen"][nm]["obs"]: f.add(o[0])
        if nm in P.get("tangenten", {}): f.add(P["tangenten"][nm][0])
    return sorted(f)


def messen(P, kdir, mesh):
    G = dict(senkrecht={}, punkte={}, hoehen={}, tangenten={})
    for nm, obs in P.get("senkrecht", {}).items():
        xy, r = senkrecht(kdir, obs); G["senkrecht"][nm] = dict(xy=xy.tolist(), rest_m=r, n_fotos=len({o[0] for o in obs}))
    for nm, obs in P.get("punkte", {}).items():
        X, r = punkt(kdir, obs); G["punkte"][nm] = dict(xyz=X.tolist(), rest_px=r, n_fotos=len({o[0] for o in obs}))
    for nm, h in P.get("hoehen", {}).items():
        xy = xy_von(h["an"], G); z = hoehe_an(kdir, xy, h["obs"]); G["hoehen"][nm] = dict(z=z, an=h["an"], spanne_m=float(max(z) - min(z)), n_fotos=len({o[0] for o in h["obs"]}))
    for nm, ob in P.get("tangenten", {}).items():
        n, d = tangente(kdir, ob); G["tangenten"][nm] = dict(n=n.tolist(), d=d)
    out, nicht = [], []
    for k in P.get("koerper", []):
        nm = k["name"]; fk = k["formklasse"]
        try:
            if fk == "quader_an_wand":
                A, B = xy_von(k["vorn"][0], G), xy_von(k["vorn"][1], G); t = (B - A) / np.linalg.norm(B - A); n_aus = np.array([-t[1], t[0]])
                mid = (A + B) / 2
                if k["z1"] == "boden": raise ValueError("z1 darf nicht 'boden' sein")
                z1_, _ = z_wert(k["z1"], G, mesh, None)
                z0_ = None if k["z0"] == "boden" else z_wert(k["z0"], G, mesh, None)[0]
                zp = z1_ - 0.1 if z0_ is None else 0.5 * (z0_ + z1_)               # Wandprobe in Koerperhoehe
                if wand_abstand(mesh, mid, -n_aus, zp) is None: n_aus = -n_aus     # Normale zeigt von der Wand weg
                da, db = wand_abstand(mesh, A, -n_aus, zp), wand_abstand(mesh, B, -n_aus, zp)
                if da is None or db is None: raise ValueError("keine Wand hinter dem Koerper (Strahl ohne Treffer)")
                if z0_ is None: z0_ = min(boden_z(mesh, A, -n_aus, zp), boden_z(mesh, B, -n_aus, zp))
                poly = [A.tolist(), B.tolist(), (B - n_aus * (db + EINBINDE_M)).tolist(), (A - n_aus * (da + EINBINDE_M)).tolist()]
                masse = dict(breite_m=float(np.linalg.norm(B - A)), ausladung_m=float(0.5 * (da + db)), z0=z0_, z1=z1_, hoehe_m=z1_ - z0_)
                rest = max([max(G["punkte"][v]["rest_px"]) for v in k["vorn"] if v in G["punkte"]] or [0.0])
                streu = {v: (G["senkrecht"][v]["rest_m"] if v in G["senkrecht"] else G["punkte"][v]["rest_px"]) for v in k["vorn"]}
                namen = list(k["vorn"]) + [s.split(":", 1)[1] for s in (k["z0"], k["z1"]) if ":" in s]
            elif fk == "halbellipse_an_wand":
                pk = [G["punkte"][v]["xyz"][:2] for v in k.get("punkte", [])]; tg = [(np.array(G["tangenten"][v]["n"]), G["tangenten"][v]["d"]) for v in k.get("tangenten", [])]
                p0 = np.mean(pk, 0) if pk else None
                if p0 is None: raise ValueError("Halbellipse braucht >= 1 Randpunkt")
                # Wandnormale: Richtung vom Randpunkt zur Wand (kuerzester von 16 Richtungen)
                best = None
                for w in np.linspace(0, 2 * np.pi, 16, endpoint=False):
                    r = np.array([np.cos(w), np.sin(w)]); a = wand_abstand(mesh, p0, r, 0.5 * (G["punkte"][k["punkte"][0]]["xyz"][2]))
                    if a is not None and (best is None or a < best[0]): best = (a, r)
                if best is None: raise ValueError("keine Wand gefunden")
                n_aus = -best[1]; Wp = p0 - n_aus * best[0]
                fit = halbellipse_fit(Wp, n_aus, pk, tg)
                poly = [(np.asarray(p) - fit["n"] * 0.0).tolist() for p in fit["poly"]]
                poly = [(np.asarray(fit["poly"][0]) - fit["n"] * EINBINDE_M).tolist()] + poly + [(np.asarray(fit["poly"][-1]) - fit["n"] * EINBINDE_M).tolist()]
                z0_ = boden_z(mesh, p0, -n_aus, G["punkte"][k["punkte"][0]]["xyz"][2]) if k["z0"] == "boden" else z_wert(k["z0"], G, mesh, None)[0]; z1_, _ = z_wert(k["z1"], G, mesh, None)
                masse = dict(ausladung_m=fit["a"], halbbreite_m=fit["b"], mitte=fit["mitte"], z0=z0_, z1=z1_, hoehe_m=z1_ - z0_)
                rest = max([max(G["punkte"][v]["rest_px"]) for v in k.get("punkte", [])] or [0.0]); streu = dict(ellipse_rest_m=fit["rest"])
                if max(abs(v) for v in fit["rest"]) > ELL_REST_MAX_M: raise ValueError("Halbellipse passt nicht: Rest %.2f m > %.2f m (Fotos uneinig oder Formklasse falsch)" % (max(abs(v) for v in fit["rest"]), ELL_REST_MAX_M))
                namen = list(k.get("punkte", [])) + list(k.get("tangenten", [])) + [s.split(":", 1)[1] for s in (k["z0"], k["z1"]) if ":" in s]
            elif fk == "anlauf_an_wand":
                # Geboeschter Eck-/Strebepfeiler (Anlauf): Fusslinie = triangulierte senkrechte Kanten am Pflaster ("vorn", Reihenfolge = Umriss),
                # Oberkante z1 (Fotohoehe) laeuft buendig in die Wand. Unten: Fusspunkte + ihre naechsten Wandpunkte; oben: nur die Wandpunkte.
                if k["z1"] == "boden": raise ValueError("z1 darf nicht 'boden' sein")
                z1_, _ = z_wert(k["z1"], G, mesh, None)
                foot = [xy_von(v, G) for v in k["vorn"]]
                back = [wand_naechster(mesh, p, max(0.3, z1_ - 0.3)) for p in foot]
                if any(b is None for b in back): raise ValueError("keine Wand hinter dem Anlauf")
                inn = [b + (b - p) / max(np.linalg.norm(b - p), 1e-6) * EINBINDE_M for p, b in zip(foot, back)]
                z0_ = None if k["z0"] == "boden" else z_wert(k["z0"], G, mesh, None)[0]
                if z0_ is None: z0_ = min(boden_z(mesh, p, (b - p) / max(np.linalg.norm(b - p), 1e-6), max(0.3, z1_ - 0.3)) for p, b in zip(foot, back))
                poly = [p.tolist() for p in foot] + [q.tolist() for q in inn[::-1]]
                k_oben = [b.tolist() for b in back] + [q.tolist() for q in inn[::-1]]
                ausl = [float(np.linalg.norm(p - b)) for p, b in zip(foot, back)]
                streu = {}
                for v in k["vorn"]:
                    obs = P["senkrecht"][v]; s, npaar = senkrecht_streuung(kdir, obs)
                    streu[v] = dict(rest_m=G["senkrecht"][v]["rest_m"], paar_spanne_m=s, paare=npaar)
                    if s is None: raise ValueError("Fusskante %s: < 2 gut konditionierte Fotopaare" % v)
                    if s > STREU_MAX_M: raise ValueError("Fusskante %s: Streuung %.2f m > %.2f m (Fotos uneinig)" % (v, s, STREU_MAX_M))
                masse = dict(ausladung_m=max(ausl), ausladung_je_kante_m=[round(a, 3) for a in ausl], z0=z0_, z1=z1_, hoehe_m=z1_ - z0_)
                rest = 0.0; namen = list(k["vorn"]) + [s.split(":", 1)[1] for s in (k["z0"], k["z1"]) if ":" in s]
            else:
                raise ValueError("Formklasse unbekannt: " + fk)
            namen = [x for v in namen for x in v.split(",")]
            fotos = fotos_von(namen, P)
            if len(fotos) < MIN_FOTOS: raise ValueError("nur %d Fotos (< %d)" % (len(fotos), MIN_FOTOS))
            if rest > REST_MAX_PX: raise ValueError("Rueckprojektionsfehler %.0f px > %.0f px (Fotos uneinig)" % (rest, REST_MAX_PX))
            if not (0.05 < masse["hoehe_m"] < 8.0): raise ValueError("Hoehe %.2f m ungueltig" % masse["hoehe_m"])
            out.append(dict(name=nm, formklasse=fk, seite=k.get("seite"), grundriss=[[round(a, 4), round(b, 4)] for a, b in poly], z=[round(masse["z0"], 4), round(masse["z1"], 4)],
                            **({"grundriss_oben": [[round(a, 4), round(b, 4)] for a, b in k_oben]} if fk == "anlauf_an_wand" else {}),
                            masse={a: (round(b, 4) if isinstance(b, float) else b) for a, b in masse.items()}, streuung=streu,
                            gestalt_quelle=dict(id="fuss_koerper:" + nm, art="foto", werkzeug="fuss_koerper_messen", n_fotos=len(fotos), fotos=fotos,
                                                rest_max_px=round(rest, 1), picks=P.get("_quelle", "picks.json"))))
        except (ValueError, KeyError) as e:
            nicht.append(dict(name=nm, formklasse=fk, grund=str(e)))
    return dict(werkzeug="tools/fuss_koerper_messen.py", grundgroessen=G, koerper=out, nicht_gebaut=nicht + list(P.get("nicht_gebaut", [])))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("picks"); ap.add_argument("--kdir", required=True); ap.add_argument("--stl", required=True)
    ap.add_argument("--aus", required=True); ap.add_argument("--massstab", type=float, default=87.0)
    a = ap.parse_args(argv)
    import trimesh
    P = json.load(open(a.picks)); P.setdefault("_quelle", os.path.abspath(a.picks))
    mesh = trimesh.load(a.stl, force="mesh"); mesh.apply_scale(a.massstab / 1000.0)
    R = messen(P, a.kdir, mesh)
    json.dump(R, open(a.aus, "w"), indent=1, ensure_ascii=False)
    for k in R["koerper"]: print("KOERPER %-28s %-20s z %.2f-%.2f  %s  Fotos %d  Rest %.1f px" % (k["name"], k["formklasse"], k["z"][0], k["z"][1], {x: y for x, y in k["masse"].items() if x.endswith("_m")}, k["gestalt_quelle"]["n_fotos"], k["gestalt_quelle"]["rest_max_px"]))
    for k in R["nicht_gebaut"]: print("NICHT GEBAUT %-24s %s" % (k["name"], k["grund"]))
    return 0 if R["koerper"] else 3


if __name__ == "__main__":
    sys.exit(main())
