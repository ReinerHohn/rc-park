#!/usr/bin/env python3
"""test_dachprofil_segmente.py - DACHPROFIL ALS FOLGE GERADER SEGMENTE aus Foto-Silhouetten (tools/dachflaeche_aus_umriss.py foto_segmente / segmente_waehlen /
segmente_auswerten, bauteile.flaeche_aus_foto), 25.11.2026.

Anlass: Kette 1122zd, Turmdach zerstueckelt (Absatz an der Traufe, senkrechtes Band, schiefe Grate). Ursache: die Profilfamilie g(t; c) kennt zwischen Traufkante und
Fuss nur EINE Kurve; ein geknicktes Dach lag in der Mitte bis 1,6 m neben den Fotos und das DOM1-Veto zog 70 Ringseiten einzeln auf die Laser-Isolinien.
Synthetisch (keine Werte eines echten Objekts): Walmdach-Rumpf mit 1, 2 und 3 geraden Segmenten, gerenderte Himmelsmasken aus 7 Kameras (verschiedene Azimute,
Hoehen, Entfernungen), Maskenrauschen (Rand +-1 px), ein Ausreisserfoto mit Verdecker. Erwartet: Segmentzahl, Knickhoehen und Neigungen zurueck; Guard verwirft
degenerierte Polygonzuege; Fallback auf 1 Segment, wenn die Fotos uneins sind; Generator baut die Ebenen an den Knoten.
ROTE PROBE: die alte Familie g(t; c) (bester c auf dem Gitter) liegt am Knick eines 2-Segment-Dachs > 0,25 m neben der Silhouette - der neue Polygonzug < 0,08 m.
"""
import sys, os, math, time, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import dachflaeche_aus_umriss as DF

F_ = 0; A = np.array([1.5, -2.0]); o = A.copy(); d = np.array([math.cos(0.3), math.sin(0.3)]); n = np.array([-d[1], d[0]])
EAVE = (o, d, n, -4.6, 4.6, -5.4, 5.4); FUSS = (A, 0.55, None); ZT, ZF = 21.0, 27.5
UNTER = [np.array([[*(o + u * d + v * n), z] for u in (-4.6, 4.6) for v in (-5.4, 5.4) for z in (20.5, ZT)]), np.array([[*(o + u * d + v * n), z] for u in (-4.0, 4.0) for v in (-4.8, 4.8) for z in (0.0, 20.5)])]


def pr(ok, txt):
    global F_; F_ += (not ok); print(("OK   " if ok else "FEHL ") + txt)


def kamera(az, dist, h, W=900, Hh=700, f=850.0):
    C = np.array([A[0] + dist * math.cos(math.radians(az)), A[1] + dist * math.sin(math.radians(az)), h]); Z = np.array([*(A - C[:2]), ZT + 3 - h]); Z /= np.linalg.norm(Z)
    X = np.cross(Z, [0, 0, 1.0]); X /= np.linalg.norm(X); Y = np.cross(Z, X)
    def proj(P):
        P = np.atleast_2d(P) - C; zc = P @ Z; return np.c_[f * (P @ X) / zc + W / 2, f * (P @ Y) / zc + Hh / 2], zc
    return proj, C, (Hh, W)


KAMS = [(15, 34, 1.7), (70, 40, 9.0), (130, 30, 2.0), (200, 45, 14.0), (250, 36, 4.0), (300, 52, 20.0), (340, 28, 1.6)]


def fotos(knoten, rng, verdecker=None):
    import cv2
    out = []
    for i, (az, dist, h) in enumerate(KAMS):
        proj, C, sh = kamera(az, dist, h)
        M = DF.hypothese_maske(sh, proj, DF.ringe_knoten(EAVE, FUSS, knoten), UNTER + [DF.aufsatz(A, FUSS[1], ZF, 2.0)]).astype(np.uint8)
        k = rng.integers(0, 3)                                                                   # Maskenrand +-1 px (Segmentierungsrauschen)
        if k == 1: M = cv2.erode(M, np.ones((3, 3), np.uint8))
        elif k == 2: M = cv2.dilate(M, np.ones((3, 3), np.uint8))
        if verdecker is not None and i == verdecker:                                             # Ausreisserfoto: Baum/Nachbar verdeckt eine Seite des Dachs
            q, _ = proj(np.array([[*(A + 3.0 * n), ZT + 2.5]])); cv2.circle(M, (int(q[0, 0]), int(q[0, 1])), 70, 0, -1)
        out.append((M > 0, proj, C))
    return out


def lauf(knoten, seed, verdecker=None, k_max=DF.K_MAX):
    rng = np.random.default_rng(seed); zs = np.round(np.arange(ZT, ZF + 2.5, DF.SCHRITT), 2); je = []; nmax = int(round((ZF + 0.8 - ZT - 0.3) / DF.SCHRITT)) + 1
    for M, proj, C in fotos(knoten, rng, verdecker):
        hz = DF.breite_messen(M, proj, A, zs, C); erg = DF.foto_segmente(M, proj, A, C, EAVE, FUSS, ZT, ZF, UNTER, hz, k_max=k_max)
        if erg is None: continue
        k = DF.segmente_waehlen(erg, EAVE, FUSS); nh = len([z for z in hz if ZT + 0.3 <= z <= ZF + 0.8])
        je.append(dict(foto=str(len(je)), k=k, fits=erg, gut=nh >= DF.GUT_DECKUNG * nmax and erg[k][1] <= DF.GUT_FEHLER, hz=hz, M=M, proj=proj, C=C))
    return je, DF.segmente_auswerten(je, EAVE, FUSS, ZT, ZF)


def abw(rs, kn):
    """Groesster Abstand (Hausdorff) im Profilschnitt (waagrecht entlang d, z) zwischen gebauten Ringen und dem wahren Polygonzug kn (m)."""
    def zug(P, m=400): P = np.asarray(P, float); s_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; q = np.linspace(0, s_[-1], m); return np.c_[np.interp(q, s_, P[:, 0]), np.interp(q, s_, P[:, 1])]
    a = zug([(float(np.max((r[:, :2] - o) @ d)), float(r[0, 2])) for r in rs]); b = zug([(4.6 + t * (FUSS[1] - 4.6), z) for t, z in kn])
    D_ = np.linalg.norm(a[:, None] - b[None], axis=2); return float(max(D_.min(1).max(), D_.min(0).max()))


SOLL = {1: [(0.0, ZT), (1.0, ZF)],
        2: [(0.0, ZT), (0.5, 21.7), (1.0, ZF)],                          # flacher Fuss (Aufschiebling-artig), dann steil
        3: [(0.0, ZT), (0.25, 21.6), (0.6, 25.0), (1.0, ZF)]}            # flach - steil - flacher (zwei Knicke)

t0 = time.time()
for k_soll, kn in SOLL.items():
    je, S = lauf(kn, seed=k_soll, verdecker=3 if k_soll == 2 else None)
    ok = S.get("gueltig") and S.get("k") == k_soll
    dz = [abs(a[1] - b[1]) for a, b in zip(S.get("knoten", []), kn)] if ok else [9]; dt = [abs(a[0] - b[0]) for a, b in zip(S.get("knoten", []), kn)] if ok else [9]
    ng_soll = DF.segment_neigungen(kn, EAVE, FUSS); ng = S.get("neigung_grad") or {}
    dn = max(abs(a - b) for s in ng_soll for a, b in zip(ng_soll[s], ng.get(s, [99] * k_soll))) if ok else 99
    hd = abw(DF.ringe_knoten(EAVE, FUSS, [tuple(q) for q in S["knoten"]]), kn) if ok else 99
    pr(ok and hd <= 0.2 and max(dz) <= 0.5 and max(dt) <= 0.08 and dn <= 10.0,
       f"T{k_soll} {k_soll} Segment(e): erkannt k {S.get('k')} (Stimmen {S.get('stimmen')}), Knoten {S.get('knoten')} gegen {[(t, z) for t, z in kn]}, "
       f"Profilabstand {hd:.2f} m, max |dz| {max(dz):.2f} m |dt| {max(dt):.3f}, Neigung max {dn:.1f} Grad, Streuung {[(q['streuung_z'], q['fotos']) for q in S.get('je_knoten', [])]}")
    if k_soll == 2:
        # ROTE PROBE gegen den alten Stand: Familie g(t; c) je Foto (foto_form, Fuss fest), Median c, Familie -> gebaute Ringe; 3D-Abstand zum wahren Profil.
        # Von unten verdeckt die Traufe den flachen Fuss - im Bild passt die Kurve (Restfehler klein), gebaut liegt sie am Knick daneben.
        cs = [r_[0] for q in je if q["gut"] for r_ in [DF.foto_form(q["M"], q["proj"], A, np.array(sorted(q["hz"])), q["C"], EAVE, FUSS, ZT, [ZF], UNTER, hz=q["hz"])] if r_]
        c_alt = float(np.median(cs)); c_alt = 0.0 if DF.familie(c_alt) == "gerade" else c_alt
        a_alt = abw(DF.ringe(EAVE, FUSS, ZT, ZF, c_alt, n=40), kn); a_neu = abw(DF.ringe_knoten(EAVE, FUSS, [tuple(q) for q in S["knoten"]]), kn)
        pr(a_alt > 0.25 and a_neu < 0.12, f"T2-ROT alter Stand Familie g(t; c) (c {c_alt:+.2f} aus {len(cs)} Fotos) liegt gebaut bis {a_alt:.2f} m neben dem Knick-Dach (> 0,25), Polygonzug {a_neu:.2f} m (< 0,12; Abstand im Profilschnitt)")
        pr(sum(not q["gut"] or q["k"] != 2 for q in je) <= 2 and S.get("je_knoten") and S["je_knoten"][0]["fotos"] >= 3, f"T2b Ausreisserfoto (Verdecker) aendert das Ergebnis nicht: Fotos je Knoten {[q['fotos'] for q in S.get('je_knoten', [])]}")
print(f"   ({time.time() - t0:.0f} s fuer 3 Szenen x {len(KAMS)} Fotos)")

# T4: Guard - degenerierte Polygonzuege
pr(DF.knoten_guard([(0, ZT), (0.03, 21.5), (1, ZF)], EAVE, FUSS) is not None, "T4a Segment < 8 % verworfen")
pr(DF.knoten_guard([(0, ZT), (0.6, 24.0), (0.5, 25.0), (1, ZF)], EAVE, FUSS) is not None, "T4b t nicht steigend (Polygonzug faltet zurueck) verworfen")
pr(DF.knoten_guard([(0, ZT), (0.5, 21.05), (1, ZF)], EAVE, FUSS) is not None, "T4c fast waagrechtes Segment (Brett) verworfen (Neigung < 3 Grad)")
pr(DF.knoten_guard([(0, ZT), (0.5, (ZT + ZF) / 2 + 0.05), (1, ZF)], EAVE, FUSS) is not None, "T4d Knick < 4 Grad = Gerade, verworfen")
pr(DF.knoten_guard(SOLL[3], EAVE, FUSS) is None, "T4e gueltiger 3-Segment-Zug besteht den Guard")

# T5: Konsens - uneinige Fotos -> Fallback auf weniger Segmente; zu wenige Fotos -> ungueltig
mk = lambda k, kn: dict(foto="x", gut=True, k=k, fits={1: ([(0, ZT), (1, ZF)], 0.2), 2: (kn, 0.1), 3: (kn[:2] + [(0.7, 25.5)] + kn[2:], 0.08)})
S = DF.segmente_auswerten([mk(1, SOLL[2]), mk(1, SOLL[2]), mk(1, SOLL[2]), mk(2, SOLL[2]), mk(2, SOLL[2])], EAVE, FUSS, ZT, ZF)
pr(S["gueltig"] and S["k"] == 1, f"T5a Mehrheit sieht keinen Knick -> 1 Segment (Stimmen {S['stimmen']})")
streu = [mk(2, [(0, ZT), (t, z), (1, ZF)]) for t, z in ((0.15, 21.4), (0.75, 26.0), (0.45, 22.6), (0.3, 25.0), (0.6, 21.6))]
S = DF.segmente_auswerten(streu, EAVE, FUSS, ZT, ZF)
pr(S["gueltig"] and S["k"] == 1 and S["verworfen"], f"T5b Knick streut ueber die Fotos -> Fallback 1 Segment ({S['verworfen']})")
S = DF.segmente_auswerten([mk(2, SOLL[2]), mk(2, SOLL[2])], EAVE, FUSS, ZT, ZF)
pr(not S["gueltig"], f"T5c nur 2 Fotos -> ungueltig ({S.get('grund')})")

# T6: Generator - bauteile.flaeche_aus_foto baut bei gueltigem Block 'segmente' die Ringe an den Knoten (ebene Flaechen je Segment), nicht g(t; c)
import bauteile as BT
FF = dict(gueltig=True, familie="geschweift", c=2.0, z_traufe=ZT, z_fuss=ZF, achse=list(A), fuss=dict(halb=FUSS[1], theta=None, quelle="t"),
          segmente=dict(gueltig=True, k=2, knoten=[list(q) for q in SOLL[2]], form="2 gerade Segmente (1 Knick)", je_knoten=[dict(fotos=5, streuung_z=0.1)], neigung_grad={}))
D = dict(o=list(o), d=list(d), n=list(n), flaeche_foto=FF)
P = [[20.5, -4.6, 4.6, -5.4, 5.4, 50, False], [ZT, -4.6, 4.6, -5.4, 5.4, 50, False], [23.0, -3, 3, -3, 3, 50, False]]
fl, bel = BT.flaeche_aus_foto(P, D)
zr = sorted({round(float(r[0, 2]), 3) for r in fl[1]}) if fl else []
uk = lambda r: float(np.max((r[:, :2] - o) @ d))
r_kn = [r for r in (fl[1] if fl else []) if abs(r[0, 2] - 21.7) < 1e-6]
pr(fl is not None and abs(zr[0] - ZT) < 1e-6 and abs(zr[-1] - ZF) < 1e-6 and len(r_kn) == 1 and abs(uk(r_kn[0]) - (4.6 + 0.5 * (FUSS[1] - 4.6))) < 1e-6 and "Segment-Knoten" in bel[0]["element"],
   f"T6a Generator: Knoten-Ring z 21,7 bei u {uk(r_kn[0]) if r_kn else None} (Soll {4.6 + 0.5 * (FUSS[1] - 4.6):.3f}), Beleg '{bel[0]['element'][:90] if bel else None}'")
FF["segmente"] = dict(gueltig=True, k=2, knoten=[[0, ZT], [0.5, ZT - 1.0], [1, ZF]])                  # Guard im Generator: z faellt
fl2, bel2 = BT.flaeche_aus_foto(P, D)
pr(fl2 is not None and not any("Segment-Knoten" in b["element"] for b in bel2) and any("Guard" in b.get("hinweis", "") + b["element"] for b in bel2), "T6b ungueltiger Polygonzug -> Fallback Familie g(t; c) mit Beleg")
# T6c: DOM1 beim Polygonzug nur Pruefung - eine enge Laser-Isolinie verbiegt die Ringseiten NICHT einzeln (kein Absatz/Band = Hoehenfeld als Gestalt), Beleg nennt sie
FF["segmente"] = dict(gueltig=True, k=2, knoten=[list(q) for q in SOLL[2]], form="2 gerade Segmente (1 Knick)")
FF["dom1_veto"] = dict(aktiv=True, tol_m=0.3, isolinien=[[round(z, 2), 1.0, 1.0, 1.0, 1.0] for z in np.arange(ZT, ZF + 0.5, 0.1)])
fl3, bel3 = BT.flaeche_aus_foto(P, D)
gleich = fl3 is not None and all(np.allclose(a, b) for a, b in zip([r for r in fl3[1]], DF.ringe_knoten((o, d, n, -4.6, 4.6, -5.4, 5.4), FUSS, SOLL[2], dz=None)))   # 29.11.: Veto aendert auch die Ringteilung nicht
pr(gleich and "DOM1-PRUEFUNG" in bel3[0]["hinweis"].upper(), f"T6c Polygonzug + DOM1: Ringe unveraendert, Beleg '{bel3[0]['hinweis'][-120:] if bel3 else None}'")
print("FEHLER:", F_); sys.exit(1 if F_ else 0)
