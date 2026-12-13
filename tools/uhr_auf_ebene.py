#!/usr/bin/env python3
"""uhr_auf_ebene.py - TURMUHR AUF DER GEMESSENEN WANDEBENE: Mitte, Aussen- und Innendurchmesser aus >= 3 Fotos (13.12.2026, Planschritt U1, V3-Bauweise).

Warum: V3 misst die Uhr mit foto_mass AUF der gepeilten Wandebene (MASSNACHWEIS Z. 38-47) und setzt den Baukasten bauteile.Wand.zifferblatt genau dort hin.
Die Kette nahm Kreis und Lage aus dem 1-cm-Wandbild auf der Kettenebene (uhren_wandbild.py) und baute auf der GEBAUTEN Wand (Nord ~0,15 m vor der
gepeilten Flaeche, Agent 11.12. ROT; ABW65 'Uhr eifoermig'). Hier: je Foto die Ebene aus tools/wandebenen.py (audit/wandebenen.json) ins Foto projizieren, entlang
radialer Strahlen die Randkanten suchen (Blaukanal: weisse Wand -> dunkler/goldener Ring aussen, blaues Feld -> dunkler Ring innen), Kreis je Foto robust
(RANSAC), Ellipsen-Achsverhaeltnis je Foto (falsche Normale -> Ei), dann Median/MAD ueber die Fotos. Gegenprobe Tiefe: Mitte-Streuung ueber die Fotos bei
verschobener Ebene (dw) - die Tiefe mit der kleinsten Streuung ist die aus den Fotos triangulierte Scheibentiefe.
Startwerte (Suchfenster, nicht Ergebnis): audit/uhren_auto.json (u, z, d_aussen, d_innen je Fassade). Zeiger/Sonne/Mond werden NICHT gemessen (Uhrzeit je Foto).
Quelle der Gestalt = Fotokanten auf der gepeilten Ebene (>= 3 Fotos); Wolke/LoD2/DOM1 kommen nicht vor.
Verwandt: tools/uhren_wandbild.py (Erkennung + Wandbild-Kreis), tools/wandebenen.py (Ebene), bauteile.uhren_aus_json (baut aus U['v3']), tools/uhr_punkte.py
(Zweig worktree-agent-aefda46ef15489390, Zifferblattpunkte). Vorlaeufer: keiner auf gepeilter Ebene.

Aufruf:  tools/py tools/uhr_auf_ebene.py --uhren audit/uhren_auto.json --ebenen audit/wandebenen.json --daten DATEN [--aus audit/uhr_ebene.json] [--schreiben] [--bild X.jpg]
  --schreiben: Ergebnis zusaetzlich als U['v3'] in uhren_auto.json (der Generator baut dann den V3-Baukasten auf der gemessenen Ebene).
         tools/uhr_auf_ebene.py --pruefen audit/uhr_ebene.json elemente.json   -> TOR gebaute Uhr auf der Ebene? (rc 2 = ROT, Uhr auf verschobener Wand)
rc 0 = mindestens eine Uhr gemessen, 3 = keine Uhr gueltig (Grund je Uhr im JSON), 2 = Eingaben fehlen.
"""
import os, sys, json, math, time, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wandebenen as WE
import wand_anzug as WA_

MIN_FOTOS = 3          # Masse aus >= 3 Fotos (CLAUDE.md)
SPRUNG_MIN = 18.0      # Blaukanal-Sprung an der Kante (Grauwerte 0-255) - weisse Wand gegen dunklen Ring ~80, Rauschen ~5
INLIER_M = 0.03        # Kantenpunkt gehoert zum Kreis bis 3 cm (Wulst 7 cm breit, Pixel ~1-2 cm)
MIN_ANTEIL = 0.5       # Foto zaehlt, wenn >= 50 % der Strahlen eine Kante auf dem Kreis finden (Zeiger, Draehte, Verdeckung verdecken den Rest)
MAD_MAX_M = 0.05       # Durchmesser ueber die Fotos einig bis 5 cm MAD, sonst nicht bauen (Fotos uneinig -> Ursache klaeren)
WINKEL_GRAD = 3.0
DR_M = 0.01


def kreis_fit(P):
    """Kasa-Kreis durch Punkte (N,2) -> (cx, cy, r)."""
    A = np.c_[2 * P, np.ones(len(P))]; b = (P * P).sum(1); s = np.linalg.lstsq(A, b, rcond=None)[0]
    return s[0], s[1], math.sqrt(max(s[2] + s[0] ** 2 + s[1] ** 2, 0.0))


def kreis_ransac(P, tol=INLIER_M, iters=300, seed=0):
    if len(P) < 5: return None
    rng = np.random.default_rng(seed); best = None
    for _ in range(iters):
        s = rng.choice(len(P), 3, replace=False)
        try: c = kreis_fit(P[s])
        except Exception: continue
        inl = np.abs(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) - c[2]) <= tol
        if best is None or inl.sum() > best.sum(): best = inl
    c = kreis_fit(P[best]); inl = np.abs(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) - c[2]) <= tol
    if inl.sum() >= 5: c = kreis_fit(P[inl])
    return dict(u=float(c[0]), z=float(c[1]), r=float(c[2]), inlier=inl, anteil=float(inl.mean()))


def achsverhaeltnis(P):
    """Ellipse (cv2.fitEllipse) durch die Kreis-Inlier -> kleine/grosse Achse (1 = Kreis; Ei/Ellipse bei falscher Ebenennormale)."""
    import cv2
    if len(P) < 6: return None
    (_, _), (a, b), _ = cv2.fitEllipse((P * 1000.0).astype(np.float32)); return float(min(a, b) / max(a, b)) if max(a, b) > 0 else None


class Ebene:
    def __init__(self, wand, E):
        self.o = np.array(wand["o"], float); self.n = np.array(wand["n"], float); self.d = np.array(wand.get("d") or [-self.n[1], self.n[0]], float); self.E = E
    def w(self, u, z):
        Pr = self.E.get("profil_wand")                   # 13.12.2026 wand-stufe-1213: gebautes Wandprofil (wand_anzug.lage) statt Ebene, sonst Ebene wie bisher
        if Pr: return WA_.lage(Pr, z) + Pr.get("profil", {}).get("b_u", 0.0) * (np.asarray(u, float) - Pr.get("profil", {}).get("u_m", 0.0))
        return self.E["a"] + self.E["b_u"] * (u - self.E["u_m"]) + self.E["c_z"] * (z - self.E["z_ref"])
    def X(self, u, z, dw=0.0):
        u = np.asarray(u, float); z = np.asarray(z, float); w = self.w(u, z) + dw
        return np.stack([self.o[0] + u * self.d[0] + w * self.n[0], self.o[1] + u * self.d[1] + w * self.n[1], z], -1)


def profile(img_b, kam, eb, uc, zc, r, th, dw=0.0):
    """Blaukanal entlang radialer Strahlen: Matrix (Winkel, Radius); NaN ausserhalb des Bildes / hinter der Kamera."""
    import cv2
    U = uc + r[None, :] * np.sin(th)[:, None]; Z = zc + r[None, :] * np.cos(th)[:, None]
    X = eb.X(U.ravel(), Z.ravel(), dw); uv, zc_ = WE.projizieren(kam, X)
    mx = uv[:, 0].reshape(U.shape).astype(np.float32); my = uv[:, 1].reshape(U.shape).astype(np.float32)
    v = cv2.remap(img_b, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=-1.0)
    v[(v < 0) | (zc_.reshape(U.shape) <= 0)] = np.nan; return v


def kanten(prof, r, lo, hi, vorzeichen, sprung=SPRUNG_MIN, k=3):
    """Je Strahl die staerkste Kante im Radiusfenster [lo, hi]: vorzeichen +1 = Blau steigt nach aussen (Ring -> Wand), -1 = faellt (Feld -> Ring)."""
    m = (r >= lo) & (r <= hi); idx = np.where(m)[0]; out = np.full(len(prof), np.nan)
    for i, p in enumerate(prof):
        if np.isnan(p[idx[0] - k:idx[-1] + k + 1]).any(): continue
        g = np.array([vorzeichen * (p[j + 1:j + 1 + k].mean() - p[j - k + 1:j + 1].mean()) for j in idx])
        j = int(np.argmax(g))
        if g[j] >= sprung: out[i] = r[idx[j]] + 0.5 * DR_M
    return out


def foto_messen(img_b, kam, eb, uc, zc, ra0, ri0, dw=0.0):
    th = np.radians(np.arange(0, 360, WINKEL_GRAD)); r = np.arange(0.5 * ri0, 1.25 * ra0, DR_M); pr = profile(img_b, kam, eb, uc, zc, r, th, dw)
    out = {}
    for name, lo, hi, vz in (("aussen", 0.88 * ra0, 1.12 * ra0, +1), ("innen", 0.85 * ri0, 1.15 * ri0, -1)):
        rr = kanten(pr, r, lo, hi, vz); ok = ~np.isnan(rr)
        if ok.sum() < 10: out[name] = None; continue
        P = np.c_[uc + rr[ok] * np.sin(th[ok]), zc + rr[ok] * np.cos(th[ok])]; c = kreis_ransac(P)
        if c is None: out[name] = None; continue
        Pi = P[c["inlier"]]; c["rest"] = float(np.std(np.hypot(Pi[:, 0] - c["u"], Pi[:, 1] - c["z"]) - c["r"])) if len(Pi) > 3 else None   # Kantenrauschen auf der Ebene
        c["anteil"] = float(c["inlier"].sum() / len(th)); c["achsen"] = achsverhaeltnis(Pi); c.pop("inlier"); out[name] = c
    return out


def fotos_fuer(K, eb, uc, zc, ra0, max_n=30, min_cos=0.45, min_rpx=60):
    """Kameras, die die Uhr von vorn und gross genug sehen (Radius im Bild >= min_rpx), beste zuerst - Auswahl ohne Modellbezug, Verluste gezaehlt."""
    Xc = eb.X(uc, zc); L = []; z = dict(alle=len(K), von_vorn=0, im_bild=0, gross=0)
    for k, kam in K.items():
        C = np.array(kam["C"], float); v = Xc - C; dist = float(np.linalg.norm(v)); cosn = float(-(v[:2] @ eb.n) / dist)
        if cosn < min_cos: continue
        z["von_vorn"] += 1
        uv, zz = WE.projizieren(kam, np.array([Xc, eb.X(uc + ra0, zc), eb.X(uc, zc + ra0), eb.X(uc - ra0, zc), eb.X(uc, zc - ra0)]))
        if (zz <= 0).any() or not ((uv[:, 0] >= 0) & (uv[:, 0] < kam["W"]) & (uv[:, 1] >= 0) & (uv[:, 1] < kam["H"])).all(): continue
        z["im_bild"] += 1; rpx = float(np.median(np.linalg.norm(uv[1:] - uv[0], axis=1)))
        if rpx < min_rpx: continue
        z["gross"] += 1; L.append((rpx * cosn, k))
    return [k for _, k in sorted(L, reverse=True)[:max_n]], z


def mad(v): v = np.asarray(v, float); return float(np.median(np.abs(v - np.median(v))))


def uhr_messen(U, wand, E, K, fotos_dir, log=print):
    import cv2
    eb = Ebene(wand, E); uc, zc = float(U["u"]), float(U["z"]); ra0 = 0.5 * float(U["d_aussen"]); ri0 = 0.5 * float(U.get("d_innen") or 0.66 * U["d_aussen"])
    namen, trichter = fotos_fuer(K, eb, uc, zc, ra0); bilder = {}
    for k in namen:
        im = cv2.imread(os.path.join(fotos_dir, k))
        if im is None: continue
        if (im.shape[1], im.shape[0]) != (K[k]["W"], K[k]["H"]): continue                  # Kamera gehoert zu anderer Bildgroesse - nicht messen
        bilder[k] = cv2.GaussianBlur(im[:, :, 0].astype(np.float32), (0, 0), 1.2)
    trichter["geladen"] = len(bilder)
    je = []
    for it in range(2):                                                                     # 2 Durchgaenge: Mitte aus dem ersten Median neu
        je = []
        for k, b in bilder.items():
            m = foto_messen(b, K[k], eb, uc, zc, ra0, ri0); a = m.get("aussen")
            if a is None or a["anteil"] < MIN_ANTEIL: continue
            i = m.get("innen"); je.append(dict(foto=k, u=a["u"], z=a["z"], ra=a["r"], anteil=round(a["anteil"], 2), achsen=a["achsen"], rest=a["rest"],
                                               ri=(i["r"] if i and i["anteil"] >= MIN_ANTEIL else None), ri_anteil=(round(i["anteil"], 2) if i else None)))
        if len(je) < MIN_FOTOS: break
        uc, zc = float(np.median([j["u"] for j in je])), float(np.median([j["z"] for j in je])); ra0 = float(np.median([j["ra"] for j in je]))
    trichter["gemessen"] = len(je)
    out = dict(trichter=trichter, n_fotos=len(je), je_foto=[{k: (round(v, 4) if isinstance(v, float) else v) for k, v in j.items()} for j in je])
    if len(je) < MIN_FOTOS: out.update(ok=False, grund=f"nur {len(je)} Fotos mit Randkante auf >= {int(MIN_ANTEIL * 100)} % des Umfangs (>= {MIN_FOTOS} noetig)"); return out
    ra = [j["ra"] for j in je]; ri = [j["ri"] for j in je if j["ri"] is not None]; ax = [j["achsen"] for j in je if j["achsen"]]
    out.update(u=round(uc, 3), z=round(zc, 3), d_aussen=round(2 * float(np.median(ra)), 3), d_aussen_mad=round(2 * mad(ra), 3),
               d_innen=round(2 * float(np.median(ri)), 3) if len(ri) >= MIN_FOTOS else None, d_innen_mad=round(2 * mad(ri), 3) if len(ri) >= MIN_FOTOS else None, n_fotos_innen=len(ri),
               mitte_mad=[round(mad([j["u"] for j in je]), 3), round(mad([j["z"] for j in je]), 3)], achsen_median=round(float(np.median(ax)), 3) if ax else None,
               w_ebene=round(float(eb.w(uc, zc)), 3))
    # Gegenprobe Tiefe: Streuung der Fotomitten bei verschobener Ebene - Minimum = Scheibentiefe aus den Fotos (Parallaxe)
    sp = []
    for dw in np.arange(-0.10, 0.301, 0.025):
        mm = []
        for j in je:
            a = foto_messen(bilder[j["foto"]], K[j["foto"]], eb, uc, zc, ra0, ri0, dw).get("aussen")
            if a is not None and a["anteil"] >= MIN_ANTEIL: mm.append((a["u"], a["z"]))
        if len(mm) >= MIN_FOTOS: mm = np.array(mm); sp.append((round(float(dw), 2), round(float(np.hypot(mad(mm[:, 0]), mad(mm[:, 1]))), 4), len(mm)))
    dmin = min(sp, key=lambda x: x[1]) if sp else None
    deutlich = bool(dmin and dmin[1] <= 0.7 * min(sp[0][1], sp[-1][1]) and dmin[2] >= max(x[2] for x in sp))   # alle Fotos am Minimum (sonst Auswahl-Effekt)
    out["tiefe_gegenprobe"] = dict(streuung_je_dw=sp, dw_min=dmin[0] if dmin else None, deutlich=deutlich,
                                   hinweis="dw = Verschiebung gegen die gepeilte Wandebene; Minimum der Mitte-Streuung = Tiefe der Randkante aus den Fotos")
    out["ring_m"] = ring_hoehe(out["tiefe_gegenprobe"])
    lim, hq = mad_grenze([j.get("rest") for j in je])
    out["schwellen_herleitung"] = dict(MAD_MAX_M=dict(wert=round(lim, 4), quelle=hq))
    ok = out["d_aussen_mad"] <= 2 * lim
    out.update(ok=bool(ok), grund=None if ok else f"Fotos uneinig: Durchmesser-MAD {out['d_aussen_mad']} m > {2 * lim:.3f} m ({hq})")
    return out


def ring_hoehe(tg, lo=0.03, hi=0.25):
    """HERLEITUNG Ringhoehe vor der Wandebene aus der Tiefe-Gegenprobe (Randkante trianguliert ueber die Fotomitten): nur bei deutlichem Minimum in [lo, hi] m,
    sonst None (Generator nimmt bauteile.UHR_V3_RING_M als ANNAHME wie V3)."""
    d = (tg or {}).get("dw_min")
    return round(float(d), 3) if d is not None and tg.get("deutlich") and lo <= d <= hi else None


def mad_grenze(reste):
    """HERLEITUNG der Einigkeits-Grenze: 3 x Median des Kantenrauschens je Foto auf der Ebene (m); ohne Messung MAD_MAX_M (ANNAHME). -> (Grenze, Quelle)."""
    r = [x for x in reste if x is not None]
    if len(r) >= MIN_FOTOS: return max(3.0 * float(np.median(r)), 0.01), f"hergeleitet: 3 x Kantenrauschen {np.median(r):.4f} m ({len(r)} Fotos)"
    return MAD_MAX_M, "ANNAHME MAD_MAX_M (Kantenrauschen nicht messbar)"


LAGE_TOL_M = 0.05      # gebaute Uhr (Kreis im Beleg) gegen die Messung auf der Ebene: Tiefe und Durchmesser je hoechstens 5 cm daneben


def lage_pruefen(belege, ebene):
    """TOR: liegt die GEBAUTE Uhr auf der gepeilten Ebene? belege = elemente.json-Eintraege (Feld 'kreis' mitte/n/r, element 'Uhr <fid> ...'),
    ebene = {fid: dict(o, n, uhren=[Ergebnis uhr_messen])}. ROT, wenn |w(Kreismitte) - w_ebene| oder |2 r - d_aussen| > LAGE_TOL_M (Uhr auf verschobener Wand);
    gelb, wenn keine gueltige Messung; gruen sonst. -> dict(urteil, zeilen)."""
    zeilen = []; urt = []
    for fid, E in ebene.items():
        M = [r for r in E.get("uhren", []) if r.get("ok")]
        B = [b for b in belege if isinstance(b, dict) and str(b.get("element", "")).startswith(f"Uhr {fid}") and b.get("kreis")]
        if not M or not B: zeilen.append(f"{fid}: keine Messung/kein Bau"); urt.append("gelb"); continue
        k = B[0]["kreis"]; o = np.array(E["o"], float); n = np.array(E["n"], float); m = M[0]
        dw = float((np.array(k["mitte"][:2]) - o) @ n) - float(m["w_ebene"]); dd = 2 * float(k["r"]) - float(m["d_aussen"])
        u_ = "rot" if max(abs(dw), abs(dd)) > LAGE_TOL_M else "gruen"; urt.append(u_)
        zeilen.append(f"{fid}: Kreis {dw:+.3f} m gegen Ebene, d {dd:+.3f} m -> {u_}")
    return dict(urteil="rot" if "rot" in urt else ("gelb" if "gelb" in urt or not urt else "gruen"), zeilen="; ".join(zeilen))


def bild(pfad, erg, uhren, K, fotos_dir, ebenen):
    """Je Uhr das beste Foto mit gemessenem Kreis (gruen aussen, gelb innen) auf der Ebene projiziert."""
    import cv2
    kacheln = []
    for fid, L in erg.items():
        for i, r in enumerate(L):
            if not r.get("ok"): continue
            k = r["je_foto"][0]["foto"]; im = cv2.imread(os.path.join(fotos_dir, k)); eb = Ebene(ebenen[fid]["wand"], ebenen[fid]["ebene"])
            th = np.radians(np.arange(0, 361, 2.0))
            for rr, col in ((0.5 * r["d_aussen"], (0, 255, 0)), (0.5 * (r["d_innen"] or 0), (0, 255, 255))):
                if rr <= 0: continue
                uv, _ = WE.projizieren(K[k], eb.X(r["u"] + rr * np.sin(th), r["z"] + rr * np.cos(th)))
                cv2.polylines(im, [uv.astype(np.int32)], False, col, 3)
            uv, _ = WE.projizieren(K[k], eb.X(r["u"], r["z"])); c = uv[0]; R = int(0.75 * r["d_aussen"] * K[k]["f"] / 30)
            x0, y0 = max(int(c[0]) - 900, 0), max(int(c[1]) - 900, 0); im = im[y0:int(c[1]) + 900, x0:int(c[0]) + 900]
            im = cv2.resize(im, (800, int(800 * im.shape[0] / max(im.shape[1], 1))))
            cv2.putText(im, f"{fid} d {r['d_aussen']:.2f} m ({r['n_fotos']} Fotos) {k[:28]}", (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
            kacheln.append(im[:800])
    if kacheln:
        h = max(k.shape[0] for k in kacheln); cv2.imwrite(pfad, np.hstack([np.pad(k, ((0, h - k.shape[0]), (0, 0), (0, 0))) for k in kacheln]))


def pruefen_cli(uhr_ebene_json, elemente_json):
    """--pruefen: gebaute Uhr (elemente.json) gegen die Messung (uhr_ebene.json) -> rc 0 gruen/gelb, 2 rot."""
    J = json.load(open(uhr_ebene_json)); el = json.load(open(elemente_json)); el = el if isinstance(el, list) else el.get("elemente", [])
    E = {f: dict(J.get("fassaden", {}).get(f, {}), uhren=L) for f, L in J["uhren"].items() if J.get("fassaden", {}).get(f)}
    r = lage_pruefen(el, E); print(f"UHR AUF EBENE {r['urteil'].upper()}: {r['zeilen']}"); return 2 if r["urteil"] == "rot" else 0


def main(argv=None):
    if argv is None and "--pruefen" in sys.argv:
        a_ = sys.argv[1:]; return pruefen_cli(a_[a_.index("--pruefen") + 1], a_[a_.index("--pruefen") + 2])
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--uhren", required=True); ap.add_argument("--ebenen", required=True)
    ap.add_argument("--daten", required=True); ap.add_argument("--aus", default=""); ap.add_argument("--schreiben", action="store_true"); ap.add_argument("--bild", default="")
    a = ap.parse_args(argv); t0 = time.time()
    if not (os.path.exists(a.uhren) and os.path.exists(a.ebenen)): print("FEHLT", a.uhren, a.ebenen); return 2
    UH = json.load(open(a.uhren)); WEJ = json.load(open(a.ebenen)); K = WE.kameras_laden(a.daten); fd = os.path.join(a.daten, "fotos")
    erg = {}; ebenen = {}
    od_ = os.path.dirname(os.path.dirname(os.path.abspath(a.ebenen))); tm_ = os.path.join(od_, "audit", "turm_massliste.json")
    TM_ = json.load(open(tm_)) if os.path.exists(tm_) else {}
    for fid, F in UH.items():
        if not isinstance(F, dict) or not F.get("uhren"): continue
        S = (WEJ.get("seiten") or {}).get(fid) or {}; E = S.get("ebene")
        if E is not None and S.get("punkte") and TM_.get("waende"):          # Wandprofil wie der Generator es baut (gleiche Funktion, Fotokanten soweit schon da)
            try:
                r_ = WA_.anzug_je_wand(dict(seiten={fid: S}), TM_, WA_.kanten_laden(od_), WA_.lot_laden(od_)).get(fid) or {}
                if r_.get("modell") not in (None, "ebene") and r_.get("a") is not None: E = dict(E, profil_wand={k: v for k, v in r_.items() if k != "profil_kandidaten"})
            except Exception as e_: print(f"{fid}: Wandprofil nicht nutzbar ({type(e_).__name__}: {e_}) - Ebene", flush=True)
        wand = dict(o=F["o"], d=F.get("d"), n=F["n"]); ebenen[fid] = dict(wand=wand, ebene=E); erg[fid] = []
        for U in F["uhren"]:
            if E is None: erg[fid].append(dict(ok=False, grund=f"keine gepeilte Wandebene {fid}: {S.get('fehlt') or 'fehlt in wandebenen.json'}")); continue
            r = uhr_messen(U, wand, E, K, fd); r["ebene"] = dict(E, quelle="tools/wandebenen.py"); erg[fid].append(r)
            print(f"{fid}: " + (f"Mitte u {r['u']:+.3f} z {r['z']:.3f}, d {r['d_aussen']:.3f} (MAD {r['d_aussen_mad']}), d_innen {r['d_innen']} (n {r['n_fotos_innen']}), {r['n_fotos']} Fotos, "
                                  f"Achsen {r['achsen_median']}, w_ebene {r['w_ebene']:+.3f}, Tiefe-Gegenprobe dw {r['tiefe_gegenprobe']['dw_min']}" if r.get("u") is not None else "")
                  + ("" if r["ok"] else f"  NICHT GUELTIG: {r['grund']}") + f"  Trichter {r['trichter']}", flush=True)
            if a.schreiben and r["ok"]:
                U["v3"] = dict(u=r["u"], z=r["z"], d_aussen=r["d_aussen"], d_innen=r["d_innen"], w_ebene=r["w_ebene"], n_fotos=r["n_fotos"], d_aussen_mad=r["d_aussen_mad"],
                               achsen_median=r["achsen_median"], ring_m=r.get("ring_m"), ebene_rms=E.get("rms_m"), quelle="tools/uhr_auf_ebene.py (Randkanten je Foto auf der gepeilten Wandebene tools/wandebenen.py, Median ueber Fotos)")
                # 13.12.2026 (Kurzkette kurz_20261213_010800: BAUWEISE 63 -> 61, beide Uhren 'katalog' - v3 trug keine gestalt_quelle): Messung als Datensatz
                import gestalt_quelle as GQ
                U["v3"]["gestalt_quelle"] = GQ.messung("uhr_auf_ebene", fotos=[j["foto"] for j in r.get("je_foto", [])], n_fotos=r["n_fotos"], fassade=fid, d_aussen=r["d_aussen"])
            elif a.schreiben: U.pop("v3", None)
    aus = a.aus or os.path.join(os.path.dirname(os.path.abspath(a.uhren)), "uhr_ebene.json")
    json.dump(dict(werkzeug="tools/uhr_auf_ebene.py", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), uhren=erg, laufzeit_s=round(time.time() - t0, 1),
                   fassaden={f: dict(o=e["wand"]["o"], n=e["wand"]["n"]) for f, e in ebenen.items()},
                   konstanten=dict(MIN_FOTOS=MIN_FOTOS, SPRUNG_MIN=SPRUNG_MIN, INLIER_M=INLIER_M, MIN_ANTEIL=MIN_ANTEIL, MAD_MAX_M=MAD_MAX_M)), open(aus, "w"), indent=1, ensure_ascii=False)
    if a.schreiben: json.dump(UH, open(a.uhren, "w"), indent=1, ensure_ascii=False)
    if a.bild: bild(a.bild, erg, UH, K, fd, ebenen)
    print("geschrieben", aus, f"{time.time() - t0:.0f} s")
    return 0 if any(r.get("ok") for L in erg.values() for r in L) else 3


if __name__ == "__main__":
    sys.exit(main())
