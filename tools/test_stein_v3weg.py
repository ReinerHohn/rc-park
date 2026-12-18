#!/usr/bin/env python3
"""test_stein_v3weg.py - synthetisch, < 30 s, nur CPU (Planschritt P0-C 18.12.2026: Steinoberflaeche nach dem V3-Weg, Schalter RCPARK_STEIN_V3WEG,
Standard AN; Spec-Ausnahme 'Steinoberflaeche' in modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md).

Befund: Kettenwaende glatter als V3 - quader_raster setzt jede Stirnflaeche EBEN (Median), fassaden_kette.anbauen kappt das Relief auf +-0,07 m
(turm_vektor.stein_max; Sued w05/w07: 27-34 % der Steinzellen geklemmt). V3 baut das Feinrelief (mono/misch) bzw. das Netz-Relief 1:1, geklemmt -0,10..+0,15.
ROT auf dem alten Stand (TEST_TOOLS=<Ordner mit altem Code>): stein_v3weg_an / v3weg_quelle fehlen, koerper(stein_max=(lo, hi)) wirft.
Prueft:
  (a) Schalter: Standard an, '0' aus, 'w00,w05' nur diese Waende.
  (b) v3weg_quelle: Datei mit 'fein' -> sie selbst; ohne 'fein' -> relief/<wand>.npz daneben; ohne beides None.
  (c) quader_datei auf einer Mauer mit Kuppen 4 cm im Feinrelief: V3-Weg -> Kern-Rand ~ Kuppe (> 1,5 cm nach Druckglaettung); '0' -> eben (< 0,5 cm);
      Putzzellen 0 geaendert; Stein-Median (Lage) +- 3 mm; Rillen gleiche Zellen.
  (d) relief_einsatz.koerper(stein_max=(-0,10, 0,15)): Ausreisser +0,5 / -0,5 m auf +0,15 / -0,10 m um die Kappungsmitte begrenzt.
"""
import os, sys, tempfile, numpy as np
from scipy import ndimage as ndi
H = os.environ.get("TEST_TOOLS") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import quader_raster as Q
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t, flush=True); F += not ok


def mauer(nx=6, ny=6, c=0.02, sw=0.6, sh=0.4):
    W, Hh = int(nx * sw / c), int(ny * sh / c); fuge = np.zeros((Hh, W), bool)
    for j in range(ny + 1): fuge[min(int(round(j * sh / c)), Hh - 1), :] = True
    for i in range(nx + 1): fuge[:, min(int(round(i * sw / c)), W - 1)] = True
    lab, n = ndi.label(~fuge); lab[[0, -1], :] = 0; lab[:, [0, -1]] = 0
    return np.unique(lab, return_inverse=True)[1].reshape(lab.shape).astype(np.int32), c


def kuppe(lab, hoehe):
    out = np.zeros(lab.shape)
    for k, s_ in enumerate(ndi.find_objects(lab), start=1):
        if s_ is None: continue
        m = lab[s_] == k; ii, jj = np.nonzero(m); ci, cj = ii.mean(), jj.mean(); ri, rj = (ii.max() - ii.min()) / 2 + 1, (jj.max() - jj.min()) / 2 + 1
        g = np.cos(np.clip(np.abs(np.arange(m.shape[0])[:, None] - ci) / ri, 0, 1) * np.pi / 2) * np.cos(np.clip(np.abs(np.arange(m.shape[1])[None, :] - cj) / rj, 0, 1) * np.pi / 2)
        out[s_][m] = hoehe * g[m]
    return out


def kern_rand(h, lab):
    v = []
    for k, s_ in enumerate(ndi.find_objects(lab), start=1):
        if s_ is None: continue
        m = lab[s_] == k; dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]; r = dt.max()
        if r < 3: continue
        v.append(float(np.median(h[s_][dt >= 0.5 * r]) - np.median(h[s_][m & (dt <= max(1.5, 0.3 * r))])))
    return float(np.median(v)) if v else 0.0


alt = os.environ.pop("RCPARK_STEIN_V3WEG", None)
print("(a) Schalter")
try:
    pruef(hasattr(Q, "stein_v3weg_an") and Q.stein_v3weg_an("/x/relief/w00_mono.npz"), "Standard an")
    os.environ["RCPARK_STEIN_V3WEG"] = "0"; pruef(hasattr(Q, "stein_v3weg_an") and not Q.stein_v3weg_an("/x/relief/w00_mono.npz"), "'0' aus")
    os.environ["RCPARK_STEIN_V3WEG"] = "w00,w05"
    pruef(hasattr(Q, "stein_v3weg_an") and Q.stein_v3weg_an("/x/relief/w05_glatt.npz") and not Q.stein_v3weg_an("/x/relief/w01_mono.npz"), "'w00,w05' nur diese")
finally:
    os.environ.pop("RCPARK_STEIN_V3WEG", None)

print("(b) Quelle")
d = tempfile.mkdtemp(prefix="v3weg_"); os.makedirs(os.path.join(d, "relief"))
lab, c = mauer(); Hh, W = lab.shape
pf = os.path.join(d, "relief", "w00_mono.npz"); pg = os.path.join(d, "relief", "w00_glatt.npz"); pn = os.path.join(d, "relief", "w00.npz"); px_ = os.path.join(d, "relief", "w03_glatt.npz")
basis = dict(a=np.array([0.0, 0.0]), t=np.array([1.0, 0.0]), n=np.array([0.0, 1.0, 0.0]), u0=0.0, z0=0.0, px=c)
np.savez(pf, rel=np.zeros((Hh, W), np.float32), fein=np.ones((Hh, W), bool), **basis)
np.savez(pg, rel=np.zeros((Hh, W), np.float32), **basis); np.savez(pn, rel=np.zeros((Hh, W), np.float32), **basis); np.savez(px_, rel=np.zeros((Hh, W), np.float32), **basis)
if hasattr(Q, "v3weg_quelle"):
    pruef(Q.v3weg_quelle(pf) == pf, "mit 'fein' -> Datei selbst")
    pruef(Q.v3weg_quelle(pg) == pn, "ohne 'fein' -> Netz <wand>.npz")
    pruef(Q.v3weg_quelle(px_) is None, "ohne beides -> None")
    pv = os.path.join(d, "relief", "w00_voll.npz"); np.savez(pv, rel=np.zeros((Hh, W), np.float32), **basis)
    pruef(Q.v3weg_quelle(pg) == pn, "ohne 'fein' -> gemessenes Netz vor <wand>_voll (Sued w06 18.12.: _voll in der Steinzone eben 14/15 cm, Netz 2-8 cm)")
    os.rename(pn, pn + ".weg"); pruef(Q.v3weg_quelle(pg) == pv, "ohne Netz -> <wand>_voll"); os.rename(pn + ".weg", pn)
else: pruef(False, "v3weg_quelle fehlt")

print("(c) Steinrelief nach V3 auf der Fotomauer")
stein = lab > 0; putz = np.zeros(lab.shape, bool); putz[:, : int(0.6 / c)] = True       # linke Steinspalte = Putz (Feld des Wandbilds)
t0 = 0.05 + kuppe(lab, 0.04) + np.where(stein, 0.0, -0.03)                              # Kuppen 4 cm, Fugen 3 cm tief
lab_q = np.where(putz, 0, lab)
Zd = dict(rel=t0.astype(np.float32), putz=putz, **basis)
if hasattr(Q, "quader_relief") and hasattr(Q, "stein_v3weg_an"):
    g = ~putz
    h0, i0 = Q.quader_relief(t0, lab_q, c, gueltig=g)                                     # alter Stand: eben
    hn, ok = Q.netz_ins_raster(Zd, dict(Zd, rel=np.where(putz, 0.0, t0)))
    h1, i1 = Q.quader_relief(t0, lab_q, c, gueltig=g, netz=hn, netz_ok=ok & ~putz)
    k0, k1 = kern_rand(h0, lab_q), kern_rand(h1, lab_q)
    pruef(abs(k0) < 0.005, f"aus: Stirn eben (Kern-Rand {k0 * 100:.2f} cm)")
    pruef(k1 > 0.015, f"V3-Weg: Kuppe gebaut (Kern-Rand {k1 * 100:.2f} cm, Feinrelief 4 cm)")
    pruef(int(np.sum(h1[putz] != h0[putz])) == 0 and int(np.sum(h1[putz] != t0[putz].astype(np.float32))) == 0, "Putzzellen 0 geaendert")
    idx = np.unique(lab_q[lab_q > 0])
    m0 = np.asarray(ndi.median(h0, lab_q, idx)); m1 = np.asarray(ndi.mean(h1, lab_q, idx)); m0m = np.asarray(ndi.mean(h0, lab_q, idx))
    pruef(float(np.max(np.abs(m1 - m0m))) < 0.003 + 0.0, f"Stein-Mittel (Lage) +-3 mm (max {np.max(np.abs(m1 - m0m)) * 1000:.1f} mm)")
    pruef(i1.get("rillen_anteil") == i0.get("rillen_anteil"), "Rillen gleiche Zellen (Fotoumriss)")
    # (c2) absolut (Sued w06 18.12.: Steine flach auf Putzniveau = in der Koerperflaeche versunken): Steinlagen aus dem Scan-Relief, nicht je Stein eben
    stufe = np.where(lab_q > 0, (lab_q % 5) * 0.02, 0.0); t_flach = np.where(putz, 0.05, 0.05 + np.where(stein, 0.0, -0.03))   # Eingabe flach (Putz-geglaettet)
    hn2, ok2 = Q.netz_ins_raster(Zd, dict(Zd, rel=np.where(putz, 0.0, 0.05 + stufe + kuppe(lab, 0.02))))
    hA, iA = Q.quader_relief(t_flach, lab_q, c, gueltig=g, netz=hn2, netz_ok=ok2 & ~putz, v3weg=True)
    hB, _ = Q.quader_relief(t_flach, lab_q, c, gueltig=g, netz=hn2, netz_ok=ok2 & ~putz)
    sA = np.asarray(ndi.median(hA, lab_q, idx)); sB = np.asarray(ndi.median(hB, lab_q, idx))
    pruef(np.ptp(sA) > 0.06 and np.ptp(sB) < 0.01, f"v3weg: Steinlagen aus dem Scan (Spanne {np.ptp(sA) * 100:.1f} cm, je Stein eben {np.ptp(sB) * 100:.1f} cm)")
    pruef(int(np.sum(hA[putz] != hB[putz])) == 0, "v3weg absolut: Putz 0 geaendert")
    from scipy import ndimage as ndi_q
    kern_ = (lab_q > 0) & ndi_q.binary_erosion(lab_q > 0, np.ones((5, 5)))
    unter_ = float(np.mean(hA[kern_] < float(np.median(hB[lab_q > 0])) - 0.005))
    pruef(unter_ <= 0.10, f"v3weg absolut: Steinzone vor der Stirn-/Putzflaeche (unter der Flaeche {unter_ * 100:.0f} % der Kernzellen, Grenze 10)")
else: pruef(False, "quader_relief/stein_v3weg_an fehlt")

print("(d) koerper: Kappung (unten, oben)")
import relief_einsatz as RE
r = np.full((40, 40), 0.02); r[10, 10] = 0.5; r[20, 20] = -0.5; pk = os.path.join(d, "k.npz")
np.savez(pk, rel=r.astype(np.float32), a=np.array([0.0, 0.0, 0.0]), t=np.array([1.0, 0.0, 0.0]), n=np.array([0.0, 1.0, 0.0]), u0=0.0, z0=0.0, px=0.02, putz_niveau_m=0.02)
try:
    m = RE.koerper(pk, tiefe=1.0, stein_max=(-0.10, 0.15), kontur=False, rand_auslauf=False, sockel=0.0)
    v = np.asarray(m.to_mesh().vert_properties)[:, 1]
    pruef(abs(v.max() - (0.02 + 0.15)) < 0.002 and abs(v[v > -0.9].min() - (0.02 - 0.10)) < 0.002, f"Kappung +0,15/-0,10 (max {v.max():.3f}, min {v[v > -0.9].min():.3f})")
except Exception as e: pruef(False, f"koerper(stein_max=(lo, hi)) wirft {type(e).__name__}: {e}")
print("(e) koerper: V3-Klemme nur auf Steinzellen, Putz/Netzrest +- sym wie bisher")
sid = np.zeros((40, 40), np.int32); sid[5:15, 5:15] = 1                                    # Ausreisser (10,10) im Stein, (20,20) ausserhalb
r2 = r.copy(); r2[20, 20] = 0.5; pk2 = os.path.join(d, "k2.npz")
np.savez(pk2, rel=r2.astype(np.float32), stein_id=sid, a=np.array([0.0, 0.0, 0.0]), t=np.array([1.0, 0.0, 0.0]), n=np.array([0.0, 1.0, 0.0]), u0=0.0, z0=0.0, px=0.02, putz_niveau_m=0.02)
try:
    m2 = RE.koerper(pk2, tiefe=1.0, stein_max=(-0.10, 0.15, 0.07), kontur=False, rand_auslauf=False, sockel=0.0)
    V2 = np.asarray(m2.to_mesh().vert_properties); y2 = V2[:, 1]; x2 = V2[:, 0]; z2 = V2[:, 2]
    im = (np.abs(x2 - 0.21) < 0.011) & (np.abs(z2 - (0.80 - 0.21)) < 0.011); ia = (np.abs(x2 - 0.41) < 0.011) & (np.abs(z2 - (0.80 - 0.41)) < 0.011)
    pruef(abs(y2[im].max() - 0.17) < 0.002 and abs(y2[ia].max() - 0.09) < 0.002, f"Stein bis +0,15 ({y2[im].max():.3f}), ausserhalb +0,07 ({y2[ia].max():.3f})")
except Exception as e: pruef(False, f"koerper(stein_max=(lo, hi, sym)) wirft {type(e).__name__}: {e}")

# (f) 18.12.2026 Fassung 5: Bossen-Annahme fuer Steine ohne Stirnform (Amplitude aus gemessenen Steinen, deterministisch, mittelwertfrei)
#     und generierte Quader in der Quaderkarte ohne Label (Lagenhoehe/Laenge aus gelabelten Steinen)
if hasattr(Q, "bossen_annahme") and hasattr(Q, "quader_generieren"):
    from scipy import ndimage as ndi_
    labB = np.zeros((60, 240), np.int32); k = 0
    for r in range(3):
        for c in range(12):
            k += 1; labB[r * 20 + 1:r * 20 + 19, c * 20 + 1:c * 20 + 19] = k
    yy, xx = np.mgrid[0:60, 0:240]; dnB = np.zeros(labB.shape)
    for kk in range(1, 25): m = labB == kk; dnB[m] = 0.03 * np.cos((yy[m] % 20 - 10) / 10 * 1.5) * np.cos((xx[m] % 20 - 10) / 10 * 1.5)   # 24 Steine mit Kuppe ~3 cm
    trB = np.r_[False, np.arange(1, 37) <= 24]
    addB, idsB, infB = Q.bossen_annahme(labB, 0.02, dnB, trB, 0.07)
    spB = [Q._spanne(addB[labB == kk]) for kk in idsB]; mwB = [abs(float(addB[labB == kk].mean())) for kk in idsB]
    pruef(sorted(idsB) == list(range(25, 37)), f"Bossen-Annahme nur auf den 12 Steinen ohne Messung ({len(idsB)})")
    pruef(min(spB) > 0.015 and max(spB) < 0.05, f"Bossen-Spanne aus der Verteilung der gemessenen ({min(spB) * 100:.1f}..{max(spB) * 100:.1f} cm, gemessen ~3)")
    pruef(max(mwB) < 1e-6, "Bossen mittelwertfrei je Stein (Lage bleibt)")
    addB2, _, _ = Q.bossen_annahme(labB, 0.02, dnB, trB, 0.07); pruef(np.array_equal(addB, addB2), "Bossen deterministisch")
    pruef(not np.any(addB[labB == 0]) and not np.any(addB[np.isin(labB, range(1, 25))]), "Bossen nur in Annahme-Steinen")
    _, idsC, infC = Q.bossen_annahme(labB, 0.02, dnB, np.r_[False, np.arange(1, 37) <= 5], 0.07)
    pruef(not idsC and infC.get("gebaut") is False, "Bossen: < 10 gemessene Steine -> keine Annahme")
    frei = np.zeros((100, 240), bool); frei[60:, :] = True; labG = np.zeros((100, 240), np.int32); labG[:60] = labB
    labN, gi = Q.quader_generieren(labG, frei, 0.02, 0.0)
    pruef(gi.get("steine", 0) >= 20 and np.array_equal(labN[:60], labB) and (labN[60:] > 36).mean() >= 0.85, f"generierte Quader fuellen die freie Quaderflaeche ({gi.get('steine')}, {(labN[60:] > 36).mean():.2f})")
    pruef(abs(gi.get("lagenhoehe_m", 0) - 0.36) < 0.03, f"Lagenhoehe aus gelabelten Steinen ({gi.get('lagenhoehe_m')} m)")
else: pruef(False, "bossen_annahme/quader_generieren fehlen")
# (g) Fugen-Variante 'rampe' (RCPARK_STEIN_FUGE): keine erzwungene Rillentiefe, Fugen nicht unter den Stirnrand; 'rille' wie bisher (Druck-Mindesttiefe)
if hasattr(Q, "fuge_modus"):
    t0 = np.full(labB.shape, 0.02) + dnB; netz0 = t0.copy()
    hR, iR = Q.quader_relief(t0, labB, 0.02, netz=netz0, v3weg=True, fuge_modus_aktiv="rille")
    hP, iP = Q.quader_relief(t0, labB, 0.02, netz=netz0, v3weg=True, fuge_modus_aktiv="rampe")
    fz = (labB == 0) & ndi_.binary_dilation(labB > 0, np.ones((3, 3)))[:] & (np.arange(60)[:, None] > 2) & (np.arange(60)[:, None] < 57) & (np.arange(240)[None, :] > 2) & (np.arange(240)[None, :] < 237)
    stm = float(np.median(hR[labB > 0]))
    pruef(iP.get("fuge_modus") == "rampe" and iR.get("fuge_modus") == "rille", "Fugenmodus im Info")
    pruef(float(np.median(stm - hR[fz])) > 0.03, f"rille: Fuge >= Druck-Mindesttiefe unter der Stirn ({float(np.median(stm - hR[fz])) * 100:.1f} cm)")
    pruef(float(np.median(stm - hP[fz])) < 0.025, f"rampe: Fuge flach, keine erzwungene Tiefe ({float(np.median(stm - hP[fz])) * 100:.1f} cm)")
    os.environ["RCPARK_STEIN_FUGE"] = "w06"; pruef(Q.fuge_modus("/x/w06_glatt.npz") == "rampe" and Q.fuge_modus("/x/w05_glatt.npz") == "rille", "Schalter je Wand")
    os.environ["RCPARK_STEIN_FUGE"] = "rille"; pruef(Q.fuge_modus("/x/w06.npz") == "rille", "rille ausdruecklich")
    os.environ.pop("RCPARK_STEIN_FUGE"); pruef(Q.fuge_modus("/x/w06.npz") == "rampe", "Standard rampe (Nutzerwahl 18.12.)")
else: pruef(False, "fuge_modus fehlt")
print("(h) flaeche_bezug_v3: Putzflaeche auf den Koerper, nicht der Rillengrund (Turmecke f00 18.12.: +0,12 m)")
try:
    import fassaden_kette as FK, json as js_
    rel_ = np.full((40, 40), 0.05); sid_ = np.zeros((40, 40), int); sid_[:, :30] = 1; rel_[:, :30] = 0.09; rel_[::5, :30] = -0.04   # Putz 5 cm, Steine 9 cm, Rillen -4 cm
    mw_ = np.ones((40, 40), bool)
    class Zf(dict):
        files = property(lambda s: list(s.keys()))
    Za = Zf(rel=rel_, stein_id=sid_, quader_raster=js_.dumps(dict(relief_stein_netz=dict(zone_vor_m=0.02))))
    pruef(abs(FK.flaeche_bezug_v3(Za, mw_) - 0.05) < 1e-9, "V3-Datei: Bezug = Putzmedian 0,05 (nicht P10 = Rillengrund)")
    Zb = Zf(rel=rel_, stein_id=sid_, quader_raster=js_.dumps(dict(relief_stein_netz=dict())))
    pruef(abs(FK.flaeche_bezug_v3(Zb, mw_) - 0.05) < 1e-9, "allgemein (ohne zone_vor_m): Bezug = Putzmedian")
    sid2_ = np.ones((40, 40), int); Zc = Zf(rel=rel_, stein_id=sid2_, quader_raster=js_.dumps(dict(relief_stein_netz=dict())))
    pruef(FK.flaeche_bezug_v3(Zc, mw_) is None, "ohne Putzzellen und ohne zone_vor_m: alter P10-Weg (None)")
    os.environ["RCPARK_STEIN_V3WEG"] = "0"; pruef(FK.flaeche_bezug_v3(Za, mw_, "/x/w01_mono_q_kb_kg.npz") is None, "Schalter aus: alter Weg (Nullkontrolle)"); os.environ.pop("RCPARK_STEIN_V3WEG")
    # (i) 18.12.2026 Putzstufe Steinzonen-Oberkante: Fugen-/Rampenzellen sind keine Putzflaeche. w01_mono_q_kb_kg: Nichtstein-Median 0,8 cm (82 % Steine, Fugen), Putzmaske 11,9 cm
    #     -> Putz an z 9-10 stand 10 cm vor dem Putz darueber. Mit Putzmaske: Bezug = Median der Putzmaske.
    pzm_ = np.zeros((40, 40), bool); pzm_[:, 36:] = True; rel2_ = rel_.copy(); rel2_[:, 30:] = 0.12; sid3_ = sid_.copy(); sid3_[:, 30:36] = 1; sid3_[1::5, :36] = 0; sid3_[2::5, :36] = 0; rel2_[sid3_ == 0] = 0.0; rel2_[:, 36:] = 0.12   # Fugen 0, Putz 12 cm
    Zd = Zf(rel=rel2_, stein_id=sid3_, putz=pzm_, quader_raster=js_.dumps(dict(relief_stein_netz=dict(zone_vor_m=0.05))))
    pruef(abs(FK.flaeche_bezug_v3(Zd, mw_) - 0.12) < 1e-9, f"(i) Putzmaske vorhanden: Bezug = Putzmedian 0,12 (nicht Nichtstein-Median mit Fugen {float(np.median(rel2_[sid3_ == 0])):.3f})")
except ImportError as e: pruef(False, f"fassaden_kette nicht importierbar: {e}")
print("(j) V3-Steinzone gegen die PUTZflaeche der Datei (nicht den Steinmedian): Steine liegen sonst hinter dem Koerper (w07 18.12.: Stein-P50 3,4 cm < Putz 5,1 cm, Fuge 0,1 cm)")
if hasattr(Q, "fuge_modus"):
    t0 = np.full(labB.shape, 0.02) + dnB; nz_ = t0.copy()
    hA, iA = Q.quader_relief(t0, labB, 0.02, netz=nz_, v3weg=True, fuge_modus_aktiv="rampe")
    hB, iB = Q.quader_relief(t0, labB, 0.02, netz=nz_, v3weg=True, fuge_modus_aktiv="rampe", putz_flaeche=0.06)
    p5B = float(np.percentile(hB[labB > 0], 5)); p5A = float(np.percentile(hA[labB > 0], 5))
    pruef(p5B >= 0.06 - 0.01, f"mit Putzflaeche 0,06: Stein-P5 {p5B * 100:.1f} cm >= Putz - 1 cm (Rampenrand; Steine sichtbar vor dem Koerper)")
    pruef(abs(p5A - p5B) > 0.02, f"ohne Putzflaeche: alter Bezug Steinmedian (P5 {p5A * 100:.1f} cm) - Nullkontrolle")
    pruef(isinstance(iB.get("stein_netz"), dict) and iB["stein_netz"].get("bezug") == "putz", "Info nennt Bezug putz")
print("(k) Flanke: V3-Steindatei als Hoehenfeld (keine 1-cm-Schichttreppen; Sued w06 z 7,5: Plateaus 17-53 cm, Flanke 0 Grad)")
if hasattr(Q, "stein_flaeche_raster"):
    import tempfile, relief_einsatz as RE_
    d_ = tempfile.mkdtemp(); fk_ = os.path.join(d_, "w09_mono_q_kb_kg.npz"); H_, W_ = 40, 60; px_ = 0.02
    rel_k = np.tile(np.arange(W_) * px_ * np.tan(np.radians(6)), (H_, 1)); sid_k = np.ones((H_, W_), int)          # Steinflaeche 6 Grad geneigt
    np.savez(fk_, rel=rel_k, stein_id=sid_k, a=np.r_[0.0, 0.0, 0.0], t=np.r_[1.0, 0.0, 0.0], n=np.r_[0.0, 1.0, 0.0], u0=0.0, z0=0.0, px=px_)
    pruef(Q.stein_flaeche_raster(fk_), "Standard: Steindatei im V3-Weg -> Hoehenfeld")
    os.environ["RCPARK_STEIN_FLAECHE"] = "kontur"; pruef(not Q.stein_flaeche_raster(fk_), "RCPARK_STEIN_FLAECHE=kontur -> alter Stand"); os.environ.pop("RCPARK_STEIN_FLAECHE")
    os.environ["RCPARK_STEIN_V3WEG"] = "0"; pruef(not Q.stein_flaeche_raster(fk_), "V3-Weg aus -> kein Hoehenfeld"); os.environ.pop("RCPARK_STEIN_V3WEG")
    def _neig(m_):
        me_ = m_.to_mesh(); V_ = np.asarray(me_.vert_properties)[:, :3]; T_ = np.asarray(me_.tri_verts)
        nn_ = np.cross(V_[T_[:, 1]] - V_[T_[:, 0]], V_[T_[:, 2]] - V_[T_[:, 0]]); ar_ = np.linalg.norm(nn_, axis=1); nn_ = nn_ / np.maximum(ar_, 1e-12)[:, None]
        vo_ = nn_[:, 1] > 0.2; return float(np.sum(ar_[vo_] * (np.degrees(np.arccos(np.clip(nn_[vo_, 1], -1, 1))) > 3)) / max(np.sum(ar_[vo_]), 1e-12))   # Anteil schraeger Vorderflaechen
    sk_ = _neig(RE_.koerper(fk_, tiefe=0.3, kontur_tol=0.02)); sr_ = _neig(RE_.koerper(fk_, tiefe=0.3, kontur=False))
    pruef(sr_ > 0.8 and sk_ < 0.2, f"Hoehenfeld folgt der 6-Grad-Flanke (schraeg {sr_:.2f}), Konturschichten sind Treppen (schraeg {sk_:.2f})")
else: pruef(False, "stein_flaeche_raster fehlt")
if alt is not None: os.environ["RCPARK_STEIN_V3WEG"] = alt
print("ERGEBNIS:", "alle Pruefungen bestanden" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
