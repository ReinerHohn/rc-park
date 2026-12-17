#!/usr/bin/env python3
"""test_mess_gleich_bau.py - P1-L 17.12.2026: KLASSE MESSMODELL != BAUMODELL ueber ALLE registrierten Bauteile (tools/mess_bau_register.json; MM87 Laterne, MM88 Haube).
Ein Messer, der eine Form VORAUSSAGT (Silhouetten-Synthese, Drehprofil, Hypothesen-Rueckprojektion), passt seine Masse an genau diese Form an. Baut der Baustein
eine andere Form, stimmen die Masse fuer den Bau nicht (Laterne: Fussradius 0,32 -> 0,82 m, Fotos uneinig). Darum je Registereintrag mit echten Messdaten:
 R1 Register vollstaendig: jedes Werkzeug mit Vorwaertsmodell (Muster 'vorhersage_muster') steht in einem Eintrag; jeder Eintrag hat Adapter oder benannten Grund;
    Toleranzen stehen im Register (keine Zahl hier).
 R2 je Eintrag und Formfeld-Variante: GEBAUTER Koerper (Baustein selbst, trimesh-Schnitt/Strahl) = MESSMODELL des Messers (seine eigene Vorhersagefunktion) im Pruefband,
    |Bau - Messung| <= Toleranz. Eine Variante, die das Feld aendert, muss Bau UND Messmodell gleich aendern (sonst liest der Bau das Feld nicht).
 R3 Beweis: der alte Stand (Messblock aus kurz_20261217_081022, Haube mit glattem Schaft gemessen) ist ROT - der Test sieht die Klasse.
 R4 Vordach: Block traegt c_gemessen; gebautes c != gemessenes c (Rueckfall 'gerade' bei uneinigen Fotos) = Masse an einer nie gebauten Form angepasst -> ROT.
Aufruf: tools/py tools/test_mess_gleich_bau.py (rc 0 = gruen). Nur CPU, < 1 min."""
import sys, os, json, copy, glob, tempfile
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

REG = json.load(open(os.path.join(H_, "mess_bau_register.json"))); TOL = {k: float(v["wert"]) for k, v in REG["toleranzen"].items()}
FEHLER = []
def ok(c, t): print(("    ok   " if c else "    ROT  ") + t); (None if c else FEHLER.append(t))


def _tm(k):
    import trimesh
    m = k.to_mesh(); return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts)


def r_schnitt(m, z, A):
    """Groesster Radius des gebauten Koerpers um die Achse A in Hoehe z (None = kein Schnitt)."""
    s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: return None
    P = np.asarray(s.vertices)[:, :2]; return float(np.hypot(P[:, 0] - A[0], P[:, 1] - A[1]).max())


def r_teile(T, z):
    """Groesster Radius des Messmodells [(zs, rs, ...)] in Hoehe z (0 = kein Teil)."""
    r = 0.0
    for t in T:
        zs, rs = np.asarray(t[0], float), np.asarray(t[1], float)
        if zs[0] - 1e-9 <= z <= zs[-1] + 1e-9: r = max(r, float(np.interp(z, zs, rs)))
    return r


def vergleich(name, paare, tol, ausnahmen=None):
    """paare: [(ort, mess, bau[, zone])] -> max Abweichung; ROT wenn > tol. Punkte einer Zone mit benannter Ausnahme im Register (Grund + gepaarter Beleg) werden
    nur GEMELDET (WARNUNG mit Wert), nicht gezaehlt - eine Ausnahme ohne Beleg gilt nicht."""
    aus = {k: v for k, v in (ausnahmen or {}).items() if v.get("grund") and v.get("beleg")}
    w_aus = [(abs(q[2] - q[1]), q[0], q[3]) for q in paare if len(q) > 3 and q[3] in aus and q[2] is not None]
    if w_aus: print(f"    WARN {name}: Ausnahme '{max(w_aus)[2]}' (Register: {aus[max(w_aus)[2]]['grund'][:90]}) - {len(w_aus)} Punkte, groesste Abweichung {max(w_aus)[0]:.3f} m bei {max(w_aus)[1]:.3f}")
    d = [(abs(q[2] - q[1]), q[0], q[1], q[2]) for q in paare if q[2] is not None and not (len(q) > 3 and q[3] in aus)]
    if not d: ok(False, f"{name}: kein Vergleichspunkt"); return None
    w = max(d); ok(w[0] <= tol, f"{name}: {len(d)} Punkte, groesste Abweichung {w[0]:.3f} m bei {w[1]:.3f} (Messmodell {w[2]:.3f}, Bau {w[3]:.3f}; Toleranz {tol})"); return w[0]


# ---------------------------------------------------------------- Adapter (je Messer/Baustein; die Pruefung selbst ist vergleich())
def a_laterne(E, var):
    import drehprofil_punkte as DP, bauteile as BT
    LF = json.load(open(os.path.join(H_, "testdaten", os.path.basename(E["testdaten"])))); A = LF["achse"]
    for f, v in var.items():
        if v is None: LF["profil_punkte"].pop(f, None)
        else: LF["profil_punkte"][f] = v
    lp, _ = BT.laterne_aus_block(LF); m = _tm(BT.laterne(**dict(lp, z_fuss=lp["z_pfosten_oben"] - 1.6))[0])
    P = DP.punkte_als_P(LF["profil_punkte"]); T = DP.laterne_teile(P, r_pfosten_silh=float(LF["profil_punkte"].get("r_pfosten_silh") or E["r_pfosten_silh_testdaten"]))
    zk = lp["krempe"]["z_kante"]; z0 = lp["z_pfosten_oben"] + lp["b_pfosten"] + 0.02; z1 = float(P["hals"][0]) - 0.02
    # Pfosten (offen, Einzelstaebe) und Rahmen sind Lage-/Breitenmessung, nicht Silhouette: Band ab Rahmen-Oberkante; Krempenplatte selbst (Dicke Druckmass) ausgenommen
    zz = [z for z in np.arange(z0, z1, 0.025) if not (zk - 0.005 <= z <= zk + DP.KREMPE_DICKE + 0.005)]
    sch = DP.krempe_form(P) == "schuerze" and not P.get("rahmen_dicke")              # Vorhersage ohne Rahmen: Schuerze ab Rahmen unten (Ausnahme im Register)
    return [(z, r_teile(T, z), r_schnitt(m, z, A), "schuerze_ohne_rahmen" if sch and z < zk else "") for z in zz]


def _rund0(var, stand):
    D = json.load(open(os.path.join(H_, "testdaten", "mess_bau_rund0_1217.json"))); H = copy.deepcopy(D["alt"])
    if stand == "neu": H["dach"] = copy.deepcopy(D["neu"]["dach"]); H["haube_punkte"] = dict(messmodell=D["neu"]["messmodell"])
    for f, v in var.items():
        if f in ("n_ecken",): H["dach"][f] = v
        else: H[f] = v
    return H


def _bau_rund(H):
    import bauteile as BT
    from manifold3d import Manifold as M
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "audit")); p = os.path.join(td, "audit", "koerper_auto.json"); json.dump(dict(haufen=[H]), open(p, "w"))
        k, _ = BT.drehkoerper_aus_wolkenrest(M(), p)
    return _tm(k)


def a_haube_rund(E, var, stand="neu"):
    import drehprofil_punkte as DP
    H = _rund0(var, stand); m = _bau_rund(H); A = (H["kreis"]["x"], H["kreis"]["y"]); KD = H["dach"]; mm = (H.get("haube_punkte") or {}).get("messmodell") or {}
    P = dict(profil=KD["profil"], fuss=KD["profil"][0])
    if mm.get("unterbau"): P["unterbau"] = [[p[0], p[1]] for p in H["profil"]]
    else: P["schaft"] = KD.get("r_schaft")                                  # alter Stand: Synthese mit glattem Schaft r_schaft (punkte_haube r_schaft=)
    T = DP.haube_teile(P); zf = float(KD["profil"][0][0]); zh = float(KD["profil"][-1][0])
    return [(z, r_teile(T, z), r_schnitt(m, z, A)) for z in np.arange(zf - 0.9, zh - 0.05, 0.025)]


def a_schaft_rund(E, var, stand="neu"):
    import drehprofil_punkte as DP
    H = _rund0(var, stand); m = _bau_rund(H); A = (H["kreis"]["x"], H["kreis"]["y"]); P = sorted((float(p[0]), float(p[1])) for p in H["profil"])
    zf = float(H.get("z_fuss") or 0.0); zb = float(H["dach"]["profil"][0][0]) - DP.traufbrett_dicke()
    P = [p for p in P if p[0] < zb - 1e-6]
    # Messmodell: rund_aus_umriss-Profil (Kreis), unter der ersten Hoehe gelaende_fuss.kreis_punkte(A, r = profil[0]) bis z_fuss
    T = [(np.r_[zf, [p[0] for p in P], zb], np.r_[P[0][1], [p[1] for p in P], P[-1][1]])]
    return [(z, r_teile(T, z), r_schnitt(m, z, A)) for z in np.arange(zf + 0.01, zb - 0.01, 0.05)]


def _wand():
    import bauteile as BT
    return BT.Wand(np.array([0.0, 0.0]), np.array([20.0, 0.0]), aussen=np.array([0.0, 1.0]))


def a_gesims_nase(E, var):
    import bauteile as BT, linien_bauteile as LB
    D = json.load(open(os.path.join(H_, "testdaten", os.path.basename(E["testdaten"])))); paare = []
    for L in D["linien"]:
        pr = sorted((float(z), float(a)) for z, a in L["profil"])
        if pr[-1][0] - pr[0][0] < TOL["TOL_LINIE"] or max(a for _, a in pr) < TOL["TOL_LINIE"]: continue   # Druckmass-Anhebung: Bau groesser als gemessen, gewollt (Vermerk)
        k, _ = BT.linien_profil(_wand(), 1.0, 3.0, L["profil"], 0.0)
        if k is None: continue
        m = _tm(k)
        for z in np.linspace(pr[0][0] + 0.005, pr[-1][0] - 0.005, 15):
            s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); b = None if s is None else float(np.asarray(s.vertices)[:, 1].max())
            paare.append((z, LB._profil_a(L["profil"], z), b))
    return paare


def a_vordach_walm(E, var):
    import bauteile as BT, vordach_profil as VP, trimesh
    D = json.load(open(os.path.join(H_, "testdaten", os.path.basename(E["testdaten"])))); paare = []
    for F in D["vordach"]:
        F = dict(F, **var)
        if F.get("As_r") is None: F["As_r"] = F["As"]
        m = _tm(BT.vordach_walm(_wand(), F["u0"], F["u1"], F["w_wand"], F["w_t"], F["z_t"], F["z_a"], c=F["c"], As=F["As"], As_r=F["As_r"]))
        p = dict(u0=F["u0"], u1=F["u1"], w_a=F["w_wand"], w_t=F["w_t"], z_t=F["z_t"], z_a=F["z_a"], c=F["c"], As=F["As"], As_l=F["As"], As_r=F["As_r"])
        Q = np.array(VP.flaechen(p)); V = Q.reshape(-1, 3)[:, [0, 2, 1]]                     # (u, z, w) -> Wand (0,0)-(20,0), aussen +y: x = u, y = w, z = z
        Fm = trimesh.Trimesh(V, np.vstack([[[4 * i, 4 * i + 1, 4 * i + 2], [4 * i, 4 * i + 2, 4 * i + 3]] for i in range(len(Q))]), process=False)
        A = F["w_t"] - F["w_wand"]
        pts = [(u, F["w_wand"] + f * A) for f in (0.15, 0.4, 0.65, 0.9) for u in (0.5 * (F["u0"] + F["u1"]), F["u0"] + 0.3 * F["As"], F["u1"] - 0.3 * F["As_r"])]
        O = np.array([[u, w, 60.0] for u, w in pts]); Dn = np.tile([0.0, 0.0, -1.0], (len(O), 1))
        def hoch(mesh):
            loc, ir, _ = mesh.ray.intersects_location(O, Dn); z = np.full(len(O), np.nan)
            for l_, i_ in zip(loc, ir): z[i_] = np.nanmax([z[i_], l_[2]])
            return z
        zm, zb = hoch(Fm), hoch(m)
        paare += [(u + 100 * round(w, 2), float(a), float(b)) for (u, w), a, b in zip(pts, zm, zb) if np.isfinite(a) and np.isfinite(b)]
    return paare


ADAPTER = dict(laterne=a_laterne, haube_rund=a_haube_rund, schaft_rund=a_schaft_rund, gesims_nase=a_gesims_nase, vordach_walm=a_vordach_walm)


def test_r1_register():
    muster = REG["vorhersage_muster"]; erfasst = {m for E in REG["teile"] for m in E.get("module", [])}
    for f in sorted(glob.glob(os.path.join(H_, "*.py"))):
        b = os.path.basename(f)
        if b.startswith(("test_", "_test")) or b == os.path.basename(__file__): continue
        t = open(f, encoding="utf-8", errors="ignore").read()
        if any(m in t for m in muster): ok(b in erfasst, f"R1 {b} hat ein Vorwaertsmodell ({[m for m in muster if m in t][:2]}) und steht im Register")
    for E in REG["teile"]:
        ok(E.get("adapter") in ADAPTER or (E.get("art") and E.get("grund")), f"R1 Eintrag {E['id']}: Adapter oder benannter Grund")
        if E.get("adapter"): ok(E.get("toleranz") in TOL, f"R1 Eintrag {E['id']}: Toleranz {E.get('toleranz')} im Register")


def test_r2_alle():
    for E in REG["teile"]:
        if not E.get("adapter"): continue
        fn = ADAPTER[E["adapter"]]; tol = TOL[E["toleranz"]]; varianten = [{}] + [{f: v} for f, vs in (E.get("varianten") or {}).items() for v in vs]
        for var in varianten:
            try: vergleich(f"R2 {E['id']} {var or 'Block'}", fn(E, var), tol, E.get("ausnahmen"))
            except Exception as ex: ok(False, f"R2 {E['id']} {var}: {type(ex).__name__} {ex}")


def test_r3_beweis_alt_rot():
    tol = TOL["TOL_DREH"]; p = a_haube_rund(None, {}, stand="alt"); w = max(abs(b - m) for _, m, b in p if b is not None)
    ok(w > tol, f"R3 alter Stand (Haube mit glattem Schaft r_schaft gemessen, kurz_20261217_081022) waere ROT: Abweichung {w:.3f} > {tol}")


def test_r4_vordach_c():
    import inspect, vordach_profil as VP
    src = inspect.getsource(VP._messen)
    ok("c_angepasst=" in src, "R4 vordach_profil schreibt c_angepasst (c, an dem Traufe/Anschluss/Walm angepasst wurden) neben das gebaute c")
    ok("abstieg(dict(q, c=0.0)" in src, "R4 Rueckfall 'gerade' (c 0 bei uneinigen Fotos) passt die Masse mit c 0 neu an - nie Masse aus c_best mit c 0 bauen")
    D = json.load(open(os.path.join(H_, "testdaten", "mess_bau_linien_1217.json")))
    for F in D["vordach"]:
        if "c_angepasst" in F: ok(abs(float(F["c"]) - float(F["c_angepasst"])) < 1e-9, f"R4 Vordach {F.get('id')}: gebaut c {F['c']} = angepasst c {F['c_angepasst']}")


if __name__ == "__main__":
    for f in (test_r1_register, test_r2_alle, test_r3_beweis_alt_rot, test_r4_vordach_c):
        print(f.__name__)
        try: f()
        except Exception as ex: ok(False, f"{f.__name__}: {type(ex).__name__} {ex}")
    print(f"{len(FEHLER)} Fehler" + (": " + "; ".join(FEHLER[:4]) if FEHLER else ""))
    sys.exit(1 if FEHLER else 0)
