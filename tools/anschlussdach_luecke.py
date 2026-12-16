#!/usr/bin/env python3
"""anschlussdach_luecke.py MODELL.stl anschlussdach.json [--aus luecke.json] [--stl_massstab 87] [--tol_mm 2.0]
VERBINDUNGS-TOR des Anschlussdachs (16.12.2026, Planschritt P-B, KET185): verbindet die gebaute Dachflaeche WAND und KEGEL ohne Luecke?
Klasse: eine Dachflaeche zwischen Traufkante (Rundkoerper-Kegel/Traufecken) und Kehllinie an der Wand wird nicht aufgespannt (Teil fehlt, endet vor dem Kegel,
endet vor der Wand, sitzt zu tief) - bisher sah das kein Tor (KET185: fehlte 28.11.-12.12. unbemerkt).
Messung am FERTIGEN Modell-STL (mm 1:87 -> m), generisch aus audit/anschlussdach.json (Wandebene fuss/d/e/abstand, Querschnitt Traufe L -> First -> Traufe R an der
Wand = Kehllinie, Rundkoerper-Profil): Zwischenraum G = {Traufe L <= t <= Traufe R, Wand (q=0) bis dorthin, wo die Dachoberkante z_soll(t) die Kegelflaeche trifft}
(+ UEBERSTAND in den Kegel). Je Rasterpunkt ein senkrechter Strahl von oben: getroffen in z >= z_soll - tol = bedeckt. Luecke = laengster unbedeckter Lauf je t (m).
Wandkontakt: waagrechter Strahl knapp ueber der Kehllinie zur Wand, Wandflaeche bei q <= tol. Kegel verfehlt: Dachoberkante bei t liegt ausserhalb des Kegelradius.
ROT, wenn Luecke > tol (Standard 2 mm Modell = 0,174 m), Bedeckung < MIN_BEDECKT, Wandabstand > tol oder Kegel verfehlt. Kein Bau, nur Messung (Gestalt bleibt Fotokanten).
Lage: Traufecken/First der Fotomessung (ecken.ecke.*.punkt) gegen die Wandebene (q) - wie weit die Fotopunkte vor/hinter der Modellwand liegen.
Aufruf: tools/py tools/anschlussdach_luecke.py modelle/stl/<obj>_1-87.stl modelle/<obj>/audit/anschlussdach.json --aus audit/anschlussdach_luecke.json
rc 0 gruen, 1 rot, 3 nicht pruefbar (kein gueltiges Anschlussdach).
Verwandt: tools/bauteile.py (anschlussdach_spaet), tools/anschlussdach_mass.py (Stufe), tools/anschlussdach_an_stl.py, tools/test_anschlussdach_luecke.py."""
import sys, os, json, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TOL_MM = 2.0          # mm Modell: Auftrag P-B 16.12. "keine Luecke > 2 mm Modell" (= 0,174 m bei 1:87); Register tools/schwellen_register.json
MIN_BEDECKT = 0.95    # Anteil bedeckter Rasterpunkte in G (Rand-Treppen des Rasters/Facetten des Kegels duerfen einzelne Punkte kosten)
RASTER = 0.05         # m Rasterschritt (Druckmindestmass ~0,07 m: feiner als das kleinste druckbare Teil)
RAND = 0.05           # m Abstand des Rasters von Wand/Traufe/Kegel (Messung soll nicht am Kantenpunkt kippen)
UEBER = 0.20          # m: Raster laeuft so weit UEBER den Kegelkontakt hinaus (dort muss der Kegel bedecken -> Anschluss Dach/Kegel geprueft)


def r_rund(J):
    """Radius des Rundkoerpers als Funktion von z - wie bauteile.anschlussdach_spaet (anschlussdach_mass.r_koerper)."""
    import anschlussdach_mass as AM
    H_ = dict(kreis=dict(r=J["schaft_profil"][0][1] if J.get("schaft_profil") else J["kegel"]["r_traufe"]), profil=J.get("schaft_profil") or [], dach=J["kegel"])
    return AM.r_koerper(H_)


def messen(mesh, J, tol_m, log=print):
    """mesh: trimesh in Metern (Modellrahmen). J: Dach-Dict aus anschlussdach.json. -> Ergebnis-Dict (gruen bool)."""
    import trimesh
    W0 = np.array(J["wand"]["fuss"] + [0.0]); d = np.array(J["wand"]["d"] + [0.0]); e = np.array(J["wand"]["e"] + [0.0]); Dw = float(J["wand"]["abstand"])
    (tl, zl), (_, zb), (tr, zr) = J["querschnitt_wand"]; rk = r_rund(J)
    P = lambda t, q, z: W0 + t * e - q * d + np.array([0, 0, z])            # q > 0 = vor der Wand (Richtung Achse)
    zs = lambda t: np.where(t < 0, zb + (zl - zb) * t / tl, zb + (zr - zb) * t / tr)      # Dachoberkante an der Kehllinie (gerade Kehle; Polylinie: Huellkurve)
    KW = J.get("kehle_wand")
    if KW and len(KW) >= 4:
        KW = np.array(KW, float); zs = lambda t: np.interp(t, KW[:, 0], KW[:, 1])
    # Ausschnitt des Netzes (schneller, nur die Umgebung)
    lo = np.minimum(P(tl - 1, -1, 0), P(tr + 1, Dw + 2.5, 0)); hi = np.maximum(P(tl - 1, -1, 0), P(tr + 1, Dw + 2.5, 0))
    lo2 = np.array([min(lo[0], hi[0]) - 1, min(lo[1], hi[1]) - 1, min(zl, zr) - 3]); hi2 = np.array([max(lo[0], hi[0]) + 1, max(lo[1], hi[1]) + 1, zb + 4])
    TV = mesh.vertices[mesh.faces]; fsel = np.where(np.all((TV.max(1) >= lo2) & (TV.min(1) <= hi2), axis=1))[0]      # Dreiecks-Huellquader schneidet den Ausschnitt (grosse Wanddreiecke bleiben)
    if len(fsel) == 0: return dict(gruen=False, grund="kein Modell im Bereich des Anschlussdachs")
    sub = mesh.submesh([fsel], append=True); ri = trimesh.ray.ray_triangle.RayMeshIntersector(sub)
    def erster(O, D):
        loc, idx, _ = ri.intersects_location(O, D, multiple_hits=False)
        out = np.full(len(O), np.nan)
        if len(loc): out[idx] = np.linalg.norm(loc - O[idx], axis=1)
        return out
    ts = np.arange(tl + RAND, tr - RAND + 1e-9, RASTER); zt_ = zs(ts)
    rr = rk(zt_); q_k = np.where(rr > np.abs(ts), Dw - np.sqrt(np.maximum(rr ** 2 - ts ** 2, 0.0)), np.nan)
    # Kegel verfehlt: Dachoberkante bei t liegt um mehr als tol neben dem Kegelradius in ihrer Hoehe (Dach laeuft am Kegel vorbei statt in ihn hinein)
    verfehlt = [round(float(t), 3) for t, r_ in zip(ts, rr) if abs(t) - float(r_) > tol_m]
    ueberstand_max = round(float(np.max(np.abs(ts) - rr)), 3) if len(ts) else None
    ztop = zb + 3.0; zeilen = []; n_all = n_bed = 0; max_l = 0.0; max_at = None; bed_kegel = []
    for t, z_, qk in zip(ts, zt_, q_k):
        qe = (qk if np.isfinite(qk) else Dw) + UEBER
        qs = np.arange(RAND, min(qe, Dw) + 1e-9, RASTER)
        if not len(qs): continue
        O = np.array([P(t, q, ztop) for q in qs]); h = erster(O, np.tile([0, 0, -1.0], (len(qs), 1)))
        zi = ztop - h; bed = np.isfinite(zi) & (zi >= z_ - tol_m)
        n_all += len(qs); n_bed += int(bed.sum())
        run = 0; best = 0
        for b in bed:
            run = 0 if b else run + 1; best = max(best, run)
        l = best * RASTER
        if l > max_l: max_l = l; max_at = dict(t=round(float(t), 3), z_soll=round(float(z_), 3))
        if np.isfinite(qk):
            j = qs > qk; bed_kegel.append(bool(bed[j].all()) if j.any() else True)
        zeilen.append(dict(t=round(float(t), 3), z_soll=round(float(z_), 3), q_kegel=None if not np.isfinite(qk) else round(float(qk), 3), luecke_m=round(l, 3), bedeckt=round(float(bed.mean()), 3)))
    # Wandkontakt: waagrecht knapp ueber der Kehle (0,05 m) von q = 0,3 zur Wand; Punkte im Rundkoerper ueberspringen
    q0 = 0.30; wand = []
    for t, z_ in zip(ts, zt_):
        X = P(t, q0, z_ + 0.05); ax = W0 - Dw * d
        if np.hypot(*(X - ax)[:2]) < float(rk(z_ + 0.05)): continue
        h = erster(X[None], d[None])[0]; wand.append(dict(t=round(float(t), 3), q_wand=None if not np.isfinite(h) else round(q0 - float(h), 3)))
    # Kehlstellen OHNE Wand dahinter: innen (zwischen zwei Wandtreffern) = Loch in der Wand/Kehle (rot ab tol Laenge); an den Enden = Dach ragt ueber die Wandkante
    # hinaus (Hinweis: Traufecke der Fotos ausserhalb der Modellwand - Wandbreite oder Ueberstand klaeren). Dort darf das verdeckte Eingreifen EIN (ANNAHME) nicht sichtbar sein:
    # senkrechter Strahl hinter der Wandebene (q = -EIN/2) trifft das Dach in Dachhoehe = sichtbarer erfundener Stummel (rot).
    hat = [w["q_wand"] is not None for w in wand]; innen_l = 0.0; run = 0
    if any(hat):
        i0 = hat.index(True); i1 = len(hat) - 1 - hat[::-1].index(True)
        for h_ in hat[i0:i1 + 1]:
            run = 0 if h_ else run + 1; innen_l = max(innen_l, run * RASTER)
        rand = [w["t"] for w in wand[:i0] + wand[i1 + 1:]]
    else: rand = [w["t"] for w in wand]
    ueber_wandkante = round(len(rand) * RASTER, 3)
    import anschlussdach_mass as AM
    stummel = []
    for w in wand:
        if w["q_wand"] is not None: continue
        X = P(w["t"], -AM.EIN / 2, ztop); h = erster(X[None], np.array([[0, 0, -1.0]]))[0]
        if np.isfinite(h) and ztop - h >= float(zs(np.array(w["t"]))) - 3 * tol_m: stummel.append(w["t"])
    wq = [w["q_wand"] for w in wand if w["q_wand"] is not None]
    wand_max = max(abs(w) for w in wq) if wq else None
    # Lage der Fotopunkte (Traufecken/First) zur Wandebene
    lage = {}
    for k, v in ((J.get("ecken") or {}).get("ecke") or {}).items():
        if v.get("punkt"): pp = np.array(v["punkt"], float); lage[k] = dict(q_vor_wand_m=round(float(-(pp - W0) @ d), 3), t_m=round(float((pp - W0) @ e), 3), z_m=round(float(pp[2]), 3))
    bedeckt = n_bed / max(n_all, 1)
    grund = []
    if max_l > tol_m: grund.append(f"Luecke {max_l:.3f} m > {tol_m:.3f} m bei {max_at}")
    if bedeckt < MIN_BEDECKT: grund.append(f"bedeckt {bedeckt:.3f} < {MIN_BEDECKT}")
    if wand_max is None or wand_max > tol_m: grund.append(f"Wandkontakt: Wandflaeche {wand_max} m von der Kehle (> {tol_m:.3f} m oder fehlt)")
    if innen_l > tol_m: grund.append(f"Kehle ohne Wand auf {innen_l:.2f} m zwischen Wandtreffern (Loch)")
    if stummel: grund.append(f"verdecktes Eingreifen (ANNAHME EIN) sichtbar hinter der Wandebene bei t {stummel[:4]} (keine Wand dahinter)")
    if verfehlt: grund.append(f"Kegel verfehlt bei t {verfehlt[:5]}{'...' if len(verfehlt) > 5 else ''} (Dachoberkante ausserhalb des Kegelradius)")
    if bed_kegel and not all(bed_kegel): grund.append(f"Kegelanschluss offen in {bed_kegel.count(False)} von {len(bed_kegel)} Zeilen")
    return dict(gruen=not grund, grund="; ".join(grund) or None, tol_m=round(tol_m, 4), luecke_max_m=round(max_l, 3), luecke_bei=max_at, bedeckt=round(bedeckt, 3), n_raster=n_all,
                wand_abstand_max_m=wand_max, kegel_verfehlt_t=verfehlt, kegel_ueberstand_max_m=ueberstand_max, kegel_anschluss_zeilen=len(bed_kegel), kegel_anschluss_offen=bed_kegel.count(False),
                lage_fotopunkte=lage, kehle=dict(form="polylinie" if J.get("kehle_wand") else "gerade (ANNAHME)", querschnitt_wand=J["querschnitt_wand"]),
                zeilen=zeilen[:: max(1, len(zeilen) // 12)], wand=wand[:: max(1, len(wand) // 12)], wand_fehlt_t=[w["t"] for w in wand if w["q_wand"] is None],
                kehle_ueber_wandkante_m=ueber_wandkante, kehle_loch_m=round(innen_l, 3), eingriff_sichtbar_t=stummel)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("stl"); ap.add_argument("anschlussdach"); ap.add_argument("--aus"); ap.add_argument("--stl_massstab", type=float, default=87.0)
    ap.add_argument("--tol_mm", type=float, default=TOL_MM); a = ap.parse_args(argv)
    import trimesh
    J0 = json.load(open(a.anschlussdach)); J = J0 if J0.get("querschnitt_wand") else ((J0.get("daecher") or [None])[0] or {})
    if not J.get("gueltig") or not J.get("querschnitt_wand"):
        print(f"ANSCHLUSSDACH-LUECKE nicht pruefbar: kein gueltiges Anschlussdach ({J.get('grund')})"); return 3
    m = trimesh.load(a.stl, force="mesh"); m.apply_scale(a.stl_massstab / 1000.0)
    tol = a.tol_mm * a.stl_massstab / 1000.0
    r = messen(m, J, tol); r.update(stl=os.path.abspath(a.stl), anschlussdach=os.path.abspath(a.anschlussdach), werkzeug="tools/anschlussdach_luecke.py")
    print(f"ANSCHLUSSDACH-LUECKE {'GRUEN' if r['gruen'] else 'ROT'}: Luecke max {r.get('luecke_max_m')} m (tol {tol:.3f}), bedeckt {r.get('bedeckt')}, "
          f"Wandabstand max {r.get('wand_abstand_max_m')} m, Kehle ueber Wandkante {r.get('kehle_ueber_wandkante_m')} m, Eingriff sichtbar {len(r.get('eingriff_sichtbar_t') or [])}, Kegel verfehlt {len(r.get('kegel_verfehlt_t') or [])}, Kegelanschluss offen {r.get('kegel_anschluss_offen')}/{r.get('kegel_anschluss_zeilen')}"
          + (f" | {r['grund']}" if r.get("grund") else ""))
    for k, v in (r.get("lage_fotopunkte") or {}).items(): print(f"  Fotopunkt {k}: {v['q_vor_wand_m']} m vor der Modellwand, t {v['t_m']}, z {v['z_m']}")
    if a.aus: json.dump(r, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return 0 if r["gruen"] else 1


if __name__ == "__main__":
    sys.exit(main())
