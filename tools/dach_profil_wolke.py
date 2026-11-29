#!/usr/bin/env python3
"""dach_profil_wolke.py - DACH ALS SCHICHTPROFIL AUS DER DICHTEN WOLKE (Ueberstand, Neigung, Laterne ohne Musterteil), 21.11.2026.

Anlass: tools/wolke_rest.py zeigte am Schwabentor einen Ring der Wolke um die Traufe (z 37-46) und einen Haufen ueber der Spitze - das Modelldach (LoD2 + Laser) hat keinen
Ueberstand und keine Laterne. Im Handlauf kam das Dach aus vier gemessenen Traufecken + Laterne aus Fotomassen; hier ohne Vorwissen:
  1. Rahmen = Richtung der groessten Fassade (fassaden.json: d, n), Achse = Mitte des Modells knapp unter dem Dach.
  2. Je Hoehenscheibe (--schritt 0,5 m) die Ausdehnung der Wolke in +-d und +-n (2./98. Perzentil, nur Punkte bis --rand um die vorige Scheibe -> Ausreisser/Nachbardach fallen weg).
  3. DACHBEGINN z0 = unterste Scheibe, in der die Wolke mindestens --ueber (0,3 m) ueber das Modell hinaussteht ODER das Modell schmaler wird (Dachfuss), frueheste von beiden.
  4. Ende, wo die Wolke weniger als --min_p Punkte je Scheibe hat (Spitze/Knauf fehlen dann - im Bericht).
  5. DOM1-VETO (dom1_veto, 21.11.2026): keine Seite einer Scheibe steht weiter hinaus als die Laser-Isolinie dieser Hoehe + --dom1_tol (0,3 m); nur wo der Laser eine
     Flaeche sieht (Laterne/Spitze bleiben aus der Wolke). Schwabentor-1120: ohne Veto Dach +1,62 m ueber DOM1 bei richtiger Traufe -> sah aus wie 3,5 % Hoehenmassstab.
     An der Traufkante (Hoehensprung > --dom1_klippe je 1-m-Zelle) NICHT bilinear: dort gilt der hoehere Zellwert, sonst landet die Isolinie auf der Wand und der
     Dachueberstand wird abgeschnitten (Version 2, Schwabentor 1121q: Ueberstand 0,9 -> 0,12 m). --nur_veto rechnet von 'scheiben_vorher' neu, wenn vorhanden.
Ausgabe audit/dach_profil.json {o (Achse), d, n, z0, scheiben [[z, u_lo, u_hi, v_lo, v_hi, punkte]]} -> bauteile.dach_aus_profil (Modell ueber z0 abtragen, Schichtkoerper aufsetzen).
Kernmethode: die Wolke gibt die GROBE Dachform (Kanten koennen Ziegelflaechen nicht); Traufkanten danach aus Fotokanten nachmessen (offen).
Aufruf: dach_profil_wolke.py <objekt.json> <wolke.npy> <fassaden.json> [--stl S]
"""
import sys, os, json, argparse, numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)


VETO_VERSION = 2   # 2 (21.11.2026): Klippen-Zellen (Traufkante ueber der Strasse) nicht interpolieren - Version 1 schnitt den Dachueberstand ab (Schwabentor 0,9 -> 0,12 m)
SCHALE_MIN = 3     # Punkte je 0,1-m-Bin, ab denen ein Bin zur DICHTEN Schale zaehlt (und >= 30 % des dichtesten Bins)


def schale(q):
    """AEUSSERSTE DICHTE Schale einer Seite (q = Abstand nach aussen, groesser = weiter aussen) statt 97. Perzentil: Rauschpunkte vor der Dachflaeche blaehten das Profil auf
    (1. Bau: Wolke am Modell 70 -> 68 %, Dachlinie der Wolke lag IM Modell). Rueckgabe None = KEIN URTEIL (keine dichte Schale): leere Seite oder nur verstreute Punkte,
    kein 0,1-m-Bin mit >= SCHALE_MIN Punkten. 22.11.2026 (Lauf 1122n, Stufe bauplan_dachprofil): hier stand np.nonzero(...)[0][-1] -> IndexError, die Stufe brach ab und mit ihr
    fehlten alle Foto-Dachstufen (traufe/dachflaeche/laterne/spitze haengen an audit/dach_profil.json) - Wolke nur von Teil A, duenne Seiten."""
    q = np.asarray(q, float); q = q[np.isfinite(q)]
    if len(q) == 0: return None
    h, k = np.histogram(q, bins=np.arange(float(q.min()), float(q.max()) + 0.2, 0.1))
    i = np.nonzero(h >= max(0.3 * h.max(), SCHALE_MIN))[0]
    return float(k[i[-1]] + 0.05) if len(i) else None


def seiten_messen(u, v, z, z0, schritt, g, rand, mp):
    """Je Seite (-d, +d, -n, +n) der Scheibe z0..z0+schritt die aeussere dichte Schale. Punkte im Sektor dieser Seite (dominante Richtung), hoechstens rand ueber die
    Grenze g = [u_lo, u_hi, v_lo, v_hi] hinaus. Rueckgabe (werte[4] mit None = kein Urteil, Punktzahl der Scheibe, gruende[4] - 'ok' / 'leer' / 'duenn (n Punkte)' / 'keine dichte Schale')."""
    k = (z >= z0) & (z < z0 + schritt); u, v = u[k], v[k]; r = []; gr = []
    for co, ot, vz, gi in ((u, v, -1, 0), (u, v, 1, 1), (v, u, -1, 2), (v, u, 1, 3)):
        q = co[(vz * co > np.abs(ot)) & (vz * co < vz * g[gi] + rand)]
        if len(q) < mp: r.append(None); gr.append("leer" if len(q) == 0 else f"duenn ({len(q)} < {mp} Punkte)"); continue
        s = schale(vz * q)
        r.append(None if s is None else s * vz); gr.append("ok" if s is not None else f"keine dichte Schale ({len(q)} Punkte verstreut)")
    return r, int(k.sum()), gr


ACHSE_AB_M = 2.0    # Achse erst ab z0 + 2 m: im Traufband (Umgang, Vordach, Nachbardach, Strassenrauschen) sind die Scheiben nicht die Dachflaeche
ACHSE_MIN = 3       # so viele Scheiben mit beiden Seiten aus der Wolke je Richtung, sonst kein Urteil -> Wandmitte (0)


def achse_messen(P, z0, schritt, ab_m=ACHSE_AB_M, n_min=ACHSE_MIN):
    """Dachachse (u, v) relativ zur Wandmitte = Median der Scheibenmitten, in denen BEIDE Gegenseiten aus der Wolke kommen, nur ueber dem Traufband (z >= z0 + ab_m).
    22.11.2026 (1122 nach dem Absturz-Fix): ueber alle Scheiben gab (u +1,08, v -2,18) - v kam fast nur aus den Traufband-Scheiben z 35,4-36,9 (Seiten -7,4 / +3,6 = Rauschen
    + Umgang), die Achse lag 2,4 m neben der Wandmitte, spitze_aus_umriss suchte die Laterne am falschen Ort. Weniger als n_min Scheiben -> 0 (Wandmitte), als ANNAHME gemeldet.
    Rueckgabe (cu, cv, info{u, v: Zahl der Scheiben, Quelle})."""
    info = {}; erg = []
    for nm, i, j, a_, b_ in (("u", 1, 2, "-d", "+d"), ("v", 3, 4, "-n", "+n")):
        m = [(p[i] + p[j]) / 2 for p in P if p[0] >= z0 + ab_m - 1e-6 and a_ not in p[6] and b_ not in p[6]]
        if len(m) >= n_min: erg.append(float(np.median(m))); info[nm] = dict(scheiben=len(m), quelle="Wolke (beide Seiten)")
        else: erg.append(0.0); info[nm] = dict(scheiben=len(m), quelle=f"ANNAHME Wandmitte (nur {len(m)} Scheiben mit beiden Seiten ueber z0 + {ab_m:.1f} m, verlangt {n_min})")
    return erg[0], erg[1], info


def fotoluecken_zusammenfassen(P, schritt):
    """Seiten ohne Wolke (= von keinem Foto gesehene Dachflaeche) je Seite als Hoehenbereiche. P-Eintraege [z, u_lo, u_hi, v_lo, v_hi, punkte, [seiten ohne Wolke]]."""
    aus = {}
    for nm in ("-d", "+d", "-n", "+n"):
        zs = [float(p[0]) for p in P if nm in p[6]]
        if zs: aus[nm] = dict(scheiben=len(zs), anteil=round(len(zs) / max(len(P), 1), 2), z_von=min(zs), z_bis=max(zs) + schritt)
    return aus


def laser_im_rahmen(obj, art="dom1", klippe=None):
    """Funktion (x, y im Objektrahmen) -> DOM1-Hoehe ueber rahmen.gelaende (bilinear, NaN ohne Kachel); None ohne Rahmen.
    klippe: siehe dom1_kachel.dom1_bilinear - Zellen mit Hoehensprung > klippe (Traufe/Wand) bekommen den hoeheren Wert (Veto schneidet nur, was der Laser AUSSCHLIESST)."""
    r = obj.get("rahmen") or {}
    if not all(k in r for k in ("mitte_utm", "xhat_utm", "yhat_utm", "gelaende")): return None
    sys.path.insert(0, HIER); from dom1_kachel import dom1_bilinear
    m0, xh, yh, g0 = np.array(r["mitte_utm"], float), np.array(r["xhat_utm"], float), np.array(r["yhat_utm"], float), float(r["gelaende"])
    return lambda x, y: dom1_bilinear(m0[0] + x * xh[0] + y * yh[0], m0[1] + x * xh[1] + y * yh[1], art, klippe=klippe) - g0


def dom1_veto(P, c, d, n, hoehe, tol=0.3, reichweite=12.0, raster=0.1, min_flaeche=2.0, unter_max=0.5):
    """DOM1-VETO je Scheibe und Seite (21.11.2026, Schwabentor-1120: Kettendach 1,62 m ueber dem Laser, obwohl Traufe/Massstab stimmten - die Wolkenschale war in
    z 39,9-45 je Seite 0,8-1,3 m breiter als die Laser-Dachflaeche (Rauschsaum + 18 gespiegelte Seiten), auf 56 Grad Neigung = +1,2..1,9 m Hoehe).
    Der Laser sieht jede Dachflaeche von oben: steht die Scheibe in Hoehe z um mehr als tol weiter hinaus als die Laser-Isolinie z, ist das ein VETO-Eintrag (rot).
    29.11.2026 (Tore-Audit Formverstoss 1): die Scheibe wird NICHT mehr auf die Isolinie gesetzt (Veto formt nie um); die Wolkenscheiben sind ohnehin keine Gestalt mehr
    (bauteile.dach_aus_profil baut nur das Foto-Dach).
    Kein Veto, wo der Laser blind ist: Sektor ohne Laserflaeche >= min_flaeche ueber z oder z > Sektor-Lasermaximum - unter_max (Laterne, Spitze, Stangen).
    P: [[z, u_lo, u_hi, v_lo, v_hi, ...]], u = (xy - c) @ d, v = (xy - c) @ n. hoehe(x, y) -> Laserhoehe im Rahmen. Rueckgabe Liste der Eingriffe."""
    c, d, n = (np.asarray(x, float) for x in (c, d, n)); g = np.arange(-reichweite, reichweite + 1e-9, raster); U, V = [a.ravel() for a in np.meshgrid(g, g)]
    XY = c + U[:, None] * d + V[:, None] * n; H = np.asarray(hoehe(XY[:, 0], XY[:, 1]), float); fin = np.isfinite(H)
    sek = {1: (-U > np.abs(V)), 2: (U > np.abs(V)), 3: (-V > np.abs(U)), 4: (V > np.abs(U))}; ko = {1: -U, 2: U, 3: -V, 4: V}; hmax = {i: float(H[s & fin].max()) if (s & fin).any() else -np.inf for i, s in sek.items()}
    eingriffe = []
    for p in P:
        z = float(p[0])
        for i, nm in ((1, "-d"), (2, "+d"), (3, "-n"), (4, "+n")):
            s = sek[i] & fin & (H >= z)
            if s.sum() * raster * raster < min_flaeche or z > hmax[i] - unter_max: continue
            las = float(ko[i][s].max()); alt = -p[i] if i in (1, 3) else p[i]
            if alt > las + tol:                                                              # 29.11.2026 QUELLE ALS FELD: VETO formt NIE um - die Scheibe bleibt, Eintrag = rot (Ursache klaeren)
                eingriffe.append(dict(z=z, seite=nm, wolke_m=round(alt, 2), laser_m=round(las, 2), urteil="rot - Ursache klaeren", umgeformt=False))
    return eingriffe


def laser_seiten(hl, c, d, n, tol=0.0):
    """Funktion z -> [Laser-Isolinie -d, +d, -n, +n | None] (gleiche Regeln wie dom1_veto; None = Laser blind) bzw. None ohne Laser."""
    if hl is None: return None
    def f(z):
        P = [[float(z), -99.0, 99.0, -99.0, 99.0]]; out = [None] * 4
        for e in dom1_veto(P, c, d, n, hl, tol=tol): out[("-d", "+d", "-n", "+n").index(e["seite"])] = (-1 if e["seite"] in ("-d", "-n") else 1) * float(e["laser_m"])
        return out
    return f


def scheiben_messen(wu, wv, wz, z0, z_bis, schritt, g, rand, mp, laser=None, modell=None):
    """Scheiben [z, u_lo, u_hi, v_lo, v_hi, punkte, [Seiten ohne Wolke]] von z0 bis z_bis aus der WOLKE (28.11.2026, Auftrag Dachprofil: 21 Scheibenseiten Sued kamen
    aus dem frueheren LoD2/Laser-Modell = nicht gemessen, und hingen vom Vormodell ab). Seite ohne Wolke = FOTOLUECKE (in der Seitenliste): Wert aus der Laser-Isolinie
    dieser Hoehe (unabhaengige Messung von oben, kein Vormodell). NUR wo kein Laser urteilt (Objekt ohne Rahmen/Kachel, Laser blind) und modell=(su, sv, sz) gegeben ist:
    Ausdehnung des Vormodells als letzte ANNAHME (gezaehlt, Bericht) - sonst Scheibe unvollstaendig (zwei in Folge: Ende). -> (P, Seiten aus Laser, Seiten aus Vormodell, Gruende)."""
    P = []; leer = 0; n_las = 0; n_mod = 0; gruende = {}; SN = "-d +d -n +n".split()
    for z in np.arange(z0, z_bis, schritt):
        wo, nw, gw = seiten_messen(wu, wv, wz, z, schritt, g, rand, mp); que = []; L = laser(z) if laser is not None and any(x is None for x in wo) else None
        mo = seiten_messen(modell[0], modell[1], modell[2], z, schritt, [-99, 99, -99, 99], rand, 50)[0] if modell is not None and any(x is None for x in wo) else None
        for i in range(4):
            if wo[i] is None and gw[i] != "ok": gruende.setdefault(SN[i], {}).setdefault(gw[i].split(" (")[0], 0); gruende[SN[i]][gw[i].split(" (")[0]] += 1
            if wo[i] is None:
                que.append(SN[i])
                if L is not None and L[i] is not None: wo[i] = L[i]; n_las += 1
                elif mo is not None and mo[i] is not None: wo[i] = mo[i]; n_mod += 1
        if any(x is None for x in wo) or wo[1] - wo[0] < 0.1 or wo[3] - wo[2] < 0.1:
            leer += 1
            if leer >= 2: break
            continue
        leer = 0; P.append([round(float(z), 2)] + [round(x, 3) for x in wo] + [nw, que]); g = wo
    return P, n_las, n_mod, gruende


def profil_veraltet(dp, wolke):
    """Dachprofil neu messen? (28.11.2026, gesamtkette rechnete es nur EINMAL - aus einer alten Kettenwolke): ja, wenn kein Profil, andere Wolke, Wolke neuer als
    die Messung (Feld wolke_mtime, das spaetere Stufen beim Ergaenzen von Bloecken nicht aendern) oder Profil ohne diesen Stempel (Altstand). -> (bool, Grund)."""
    if not os.path.exists(dp): return True, "kein Dachprofil"
    if not wolke or not os.path.exists(wolke): return False, "Wolke fehlt - Profil bleibt"
    try: D = json.load(open(dp))
    except Exception as ex: return True, f"Profil nicht lesbar ({ex})"
    if D.get("wolke_mtime") is None: return True, "Profil ohne Wolken-Stempel (Altstand, Messwolke unbekannt)"
    if os.path.abspath(str(D.get("wolke"))) != os.path.abspath(wolke): return True, f"andere Wolke ({D.get('wolke')} -> {wolke})"
    if os.path.getmtime(wolke) > float(D["wolke_mtime"]) + 1.0: return True, "Wolke neuer als die Profilmessung"
    return False, "Profil aus dieser Wolke"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("wolke"); ap.add_argument("fassaden"); ap.add_argument("--stl"); ap.add_argument("--schritt", type=float, default=0.5); ap.add_argument("--min_p", type=int, default=80)
    ap.add_argument("--neu_messen", action="store_true", help="Rahmen (Achse o, d, n, Dachbeginn z0, Wand) aus dem vorhandenen dach_profil.json, Scheiben NEU aus der Wolke messen - "
                    "unabhaengig vom schon umgebauten STL (gesamtkette, wenn die Wolke neuer ist als das Profil)")
    ap.add_argument("--rand", type=float, default=0.7); ap.add_argument("--ueber", type=float, default=0.3)
    ap.add_argument("--dom1_tol", type=float, default=0.3); ap.add_argument("--ohne_dom1", action="store_true")
    ap.add_argument("--dom1_klippe", type=float, default=3.0, help="Hoehensprung je 1-m-Zelle, ab dem eine Zelle als Traufe/Wand gilt (3 m = 72 Grad, steiler als jede Dachflaeche, die das Veto prueft)")
    ap.add_argument("--nur_veto", action="store_true", help="vorhandenes audit/dach_profil.json nur mit dem DOM1-Veto nachziehen (Profil nicht neu messen: das STL traegt dann schon das Profildach)"); a = ap.parse_args()
    objp = os.path.abspath(a.objekt); od = os.path.dirname(objp); obj = json.load(open(objp))
    if a.nur_veto:
        dp = os.path.join(od, "audit", "dach_profil.json"); D = json.load(open(dp)); hl = laser_im_rahmen(obj, klippe=a.dom1_klippe)
        if hl is None or a.ohne_dom1: print("DOM1-Veto: kein Rahmen/Laser - nichts geaendert"); return 3
        vorher = (D.get("dom1_veto") or {}).get("scheiben_vorher")       # aelteres Veto (Version 1) zuruecknehmen: von den ungeschnittenen Scheiben neu rechnen
        if vorher and len(vorher) == len(D["scheiben"]): D["scheiben"] = json.loads(json.dumps(vorher))
        alt = json.dumps(D["scheiben"]); veto = dom1_veto(D["scheiben"], D["o"], D["d"], D["n"], hl, tol=a.dom1_tol)
        D["dom1_veto"] = dict(version=VETO_VERSION, tol_m=a.dom1_tol, klippe_m=a.dom1_klippe, eingriffe=veto, aktiv=True, nachgezogen=True, scheiben_vorher=json.loads(alt)); json.dump(D, open(dp, "w"), indent=1)
        print(f"DOM1-Veto (nachgezogen): {len(veto)} Seiten-Scheiben auf die Laser-Isolinie gesetzt" + (f", groesster Ueberstand {max(v['wolke_m'] - v['laser_m'] for v in veto):.2f} m" if veto else "")); return 0
    dp0 = os.path.join(od, "audit", "dach_profil.json")
    if a.neu_messen and os.path.exists(dp0):
        # 28.11.2026: Rahmen aus dem vorhandenen Profil, Scheiben neu aus der (neueren) Wolke - das STL traegt schon das Profildach, Dachbeginn/Achse daraus waeren zirkulaer
        D0 = json.load(open(dp0)); c = np.array(D0["o"], float); d = np.array(D0["d"], float); n = np.array(D0["n"], float); z0 = float(D0["z0"]); zt = float(D0.get("modell_hoehe_vorher") or z0 + 15)
        wh = D0.get("wand_halb") or [6.0, 6.0]; wand = [-wh[0], wh[0], -wh[1], wh[1]]
        W = np.asarray(np.load(a.wolke, mmap_mode="r")[:, :3]); W = W[W[:, 2] > z0 - 1.0]; wu, wv = (W[:, :2] - c) @ d, (W[:, :2] - c) @ n
        print(f"NEU MESSEN: Rahmen aus {dp0} (Achse {c.round(2)}, z0 {z0:.2f}), Wolke {a.wolke}")
    else:
        D0 = None
    if D0 is None:
        import trimesh
        stl = a.stl or os.path.join(ROOT, obj["stl"]); m = trimesh.load(stl); m.apply_scale(float(obj.get("stl_massstab", 87)) / 1000.0)
        F = max(json.load(open(a.fassaden))["fassaden"], key=lambda f: f.get("flaeche_m2", 0)); d = np.array(F["d"], float); n = np.array(F["n"], float); S = np.asarray(m.sample(1200000)); zt = float(S[:, 2].max())
        # Hauptkoerper = oberstes Drittel; Achse = Mitte seiner Wandscheibe in halber Hoehe dieses Drittels (Anbauten/Nachbarn liegen tiefer)
        zb = zt * 0.62; s = (S[:, 2] > zb) & (S[:, 2] < zb + 2.0); c = (np.percentile(S[s][:, :2], 2, 0) + np.percentile(S[s][:, :2], 98, 0)) / 2
        uv = lambda P: ((P[:, :2] - c) @ d, (P[:, :2] - c) @ n)
        W = np.asarray(np.load(a.wolke, mmap_mode="r")[:, :3]); W = W[W[:, 2] > zb]; wu, wv = uv(W); su, sv = uv(S)

        def aus(u, v, z, z0, g=None):
            k = (z >= z0) & (z < z0 + a.schritt)
            if g is not None: k &= (u > g[0] - a.rand) & (u < g[1] + a.rand) & (v > g[2] - a.rand) & (v < g[3] + a.rand)
            if k.sum() < a.min_p: return None
            return [float(np.percentile(u[k], 2)), float(np.percentile(u[k], 98)), float(np.percentile(v[k], 2)), float(np.percentile(v[k], 98)), int(k.sum())]
        wand = aus(su, sv, S[:, 2], zb); z0 = None
        if wand is None: print(f"kein Urteil: Modell hat in z {zb:.1f}..{zb + a.schritt:.1f} keine Wandscheibe (< {a.min_p} Punkte)"); return 3
        Z = np.arange(zb, zt + 8.0, a.schritt); g = [wand[0] - 2.0, wand[1] + 2.0, wand[2] - 2.0, wand[3] + 2.0]
        for z in Z:                                                                              # Dachbeginn suchen
            mo = aus(su, sv, S[:, 2], z); wo = aus(wu, wv, W[:, 2], z, g)
            if mo is None or wo is None: continue
            if (wo[1] - wo[0]) - (mo[1] - mo[0]) > 2 * a.ueber or (wo[3] - wo[2]) - (mo[3] - mo[2]) > 2 * a.ueber or (mo[1] - mo[0]) < (wand[1] - wand[0]) - 0.4: z0 = float(z); break
        if z0 is None: print("kein Dachbeginn gefunden (Wolke steht nirgends ueber das Modell hinaus)"); return 3
    # Je Scheibe und SEITE (-d, +d, -n, +n) getrennt: Punkte im Sektor dieser Seite (dominante Richtung). Seite ohne Wolke (Dachflaeche von keinem Foto gesehen) = FOTOLUECKE:
    # 28.11.2026 NICHT mehr aus dem bisherigen Modell (LoD2 + Laser, Vormodell-abhaengig: 1122 hatte 21 Scheibenseiten Sued daher), sondern Laser-Isolinie dieser Hoehe
    # (unabhaengige Messung von oben), in der Seitenliste vermerkt; Laser blind -> Ende (scheiben_messen). Erste Fassung nahm Perzentile ueber alle Punkte: die Sued-Dachflaeche
    # fehlt in der Wolke, das Profil wanderte auf die Nordflaeche (halbe Breite 0,6 m, Mitte +4,7 m).
    hl = None if a.ohne_dom1 else laser_im_rahmen(obj, klippe=a.dom1_klippe)
    P, n_las, n_mod, gruende = scheiben_messen(wu, wv, W[:, 2], z0, zt + 8.0, a.schritt, [wand[0] - 2.0, wand[1] + 2.0, wand[2] - 2.0, wand[3] + 2.0], a.rand, max(a.min_p // 4, 15),
                                        laser=laser_seiten(hl, c, d, n), modell=None if D0 is not None else (su, sv, S[:, 2]))
    # Achse je Richtung = Median der Mitten aller Scheiben, in denen beide Seiten aus der Wolke kommen (nur LAGE, fuer spitze_aus_umriss/dachflaeche_aus_umriss).
    cu, cv_, achse_info = achse_messen(P, z0, a.schritt); n_sp = 0
    # Seite ohne Wolke: nie gespiegelt (22.11.2026), seit 28.11.2026 auch nicht mehr aus dem Vormodell - FOTOLUECKE mit Laser-Isolinie (scheiben_messen), Block 'fotoluecken'.
    fotoluecken = fotoluecken_zusammenfassen(P, a.schritt)
    Q = np.array([p[1:5] for p in P]); G = Q.copy()
    for k in range(1, len(P) - 1): G[k] = np.median(Q[k - 1:k + 2], 0)                       # Median ueber 3 Scheiben: einzelne Ausreisser an der Traufe (97. Perzentil) glaetten
    for p, q in zip(P, G): p[1:5] = [round(float(x), 3) for x in q]
    veto = []; P_vorher = None
    if hl is not None:                                                                       # Laser = Hoehen-/Lage-Veto (KERNMETHODE); Wolke darf die Laserflaeche nicht ueberragen
        P_vorher = json.loads(json.dumps(P)); veto = dom1_veto(P, c, d, n, hl, tol=a.dom1_tol)
        print(f"DOM1-Veto: {len(veto)} Seiten-Scheiben auf die Laser-Isolinie gesetzt, Ausloeser Ueberstand > {a.dom1_tol:.2f} m" + (f" (groesster Ueberstand {max(v['wolke_m'] - v['laser_m'] for v in veto):.2f} m)" if veto else ""))
    if len(P) < 4: print(f"zu wenige Scheiben mit Wolke ueber z {z0:.1f} ({len(P)})"); return 3
    hb = lambda p: ((p[2] - p[1]) / 2, (p[4] - p[3]) / 2); e = hb(P[0]); mi = P[len(P) // 3]; em = hb(mi); nei = float(np.degrees(np.arctan2(mi[0] - P[1][0], max(hb(P[1])[0] - em[0], 1e-3))))
    print(f"Achse x {c[0]:.2f} y {c[1]:.2f}; Wand halb {(wand[1] - wand[0]) / 2:.2f} x {(wand[3] - wand[2]) / 2:.2f} m; Dachbeginn z {z0:.1f}: halb {e[0]:.2f} x {e[1]:.2f} m (Ueberstand {e[0] - (wand[1] - wand[0]) / 2:+.2f} / {e[1] - (wand[3] - wand[2]) / 2:+.2f} m)")
    print(f"{len(P)} Scheiben bis z {P[-1][0] + a.schritt:.1f} (Modell bisher bis {zt:.1f}); Neigung unteres Drittel ~{nei:.0f} Grad; oberste Scheibe halb {hb(P[-1])[0]:.2f} x {hb(P[-1])[1]:.2f} m")
    A = os.path.join(od, "audit"); json.dump(dict(quelle="tools/dach_profil_wolke.py", wolke=a.wolke, o=[float(c[0]), float(c[1])], d=d.tolist(), n=n.tolist(), z0=z0, schritt=a.schritt, wand_halb=[(wand[1] - wand[0]) / 2, (wand[3] - wand[2]) / 2],
                                                 modell_hoehe_vorher=zt, wolke_mtime=os.path.getmtime(a.wolke), neu_gemessen=D0 is not None, seiten_aus_modell=n_mod, seiten_aus_laser=n_las, seiten_gespiegelt=n_sp, achse_uv=[cu, cv_], achse_info=achse_info, fotoluecken=fotoluecken, seiten_ohne_urteil=gruende, neigung_grad=round(nei, 1), dom1_veto=dict(version=VETO_VERSION, tol_m=a.dom1_tol, klippe_m=a.dom1_klippe, eingriffe=veto, aktiv=hl is not None, scheiben_vorher=P_vorher), scheiben=P), open(os.path.join(A, "dach_profil.json"), "w"), indent=1)
    print(f"Seiten ohne Wolke: {n_las + n_mod} von {4 * len(P)} Scheibenseiten = FOTOLUECKE, {n_las} mit Laser-Isolinie, {n_mod} ohne Laserurteil aus dem Vormodell (ANNAHME); nie gespiegelt; Achse u {cu:+.2f} ({achse_info['u']['quelle']}), v {cv_:+.2f} ({achse_info['v']['quelle']})")
    for nm, f in fotoluecken.items(): print(f"FOTOLUECKE Dach Seite {nm}: {f['scheiben']} von {len(P)} Scheiben (z {f['z_von']:.1f}..{f['z_bis']:.1f}) ohne Wolke - LUECKE, kein Fotourteil, Laser-Isolinie; Grund {gruende.get(nm, {})}")
    print("->", os.path.join(A, "dach_profil.json")); return 0


if __name__ == "__main__": sys.exit(main())
