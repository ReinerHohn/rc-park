#!/usr/bin/env python3
"""turm_vektor.py - TURMKOERPER ALS VEKTOR NACH DEM REZEPT DES HANDMODELLS V3 (30.11.2026, Nutzer: "ich dachte das machen wir seit gestern").

Anlass: Kette 1130b baute den Turmkoerper noch als LoD2-Grundriss-Prisma (dach_bauen.gebaeude_aus_lod2, rolle 'basis' -> quellen_waechter 118 rot
"Grundkoerper ohne Fotomass - Fotokanten-Grundriss fehlt") plus Dach aus Foto-Huellenflaeche/Traufring-Flickwerk (zerfranste Traufe). V3 (modelle/schwab_v3_gen.py)
baut jede Wand als senkrechte EBENE aus Fotopunkten (Ecken = Schnitt der Nachbarebenen), das Zeltdach als RINGE aus 4 triangulierten Traufecken + Gratknick
(hull_points zwischen Ringen), den Traufkasten als unterste Ringscheibe. Dieses Modul ist dieses Rezept automatisch, ohne Handwert, generisch fuer jeden
Turm/Baukoerper mit n ebenen Aussenwaenden und Zelt-/Walmdach:

  MASSLISTE (Kettenstufe bauplan_turm_massliste, nach bauplan_wandlage/bauplan_umgang/bauplan_dach_punkte):
    turm_vektor.py massliste <objekt.json> --ebenen <daten>/ebenen/ebenen.json [--trocken]  -> audit/turm_massliste.json
    Je Wand: Ebene n.p = c aus tools/wandlage_fotokanten.py (lotrechter Fotokanten-Median w der Sweep-Punkte; Belastbarkeit = dessen Guard (a)),
      gestalt_quelle = Messung 'wandlage_fotokanten' mit den Kameras des Ebenen-Sweeps (ebenen.json kameras_aus_wahl). Wolke nur Lage-VETO (rot, formt nie um).
    Ecken = Schnitt benachbarter Wandebenen (V3-Weg). Gegenprobe: Silhouetten-Wandecken aus dach_punkte (nur Bericht, Abstand je Ecke).
    Wandoberkante = Raehm-Oberkante des Umgangs aus Fotos (umgang_aus_fotos z1_foto), sonst Traufe - Stirn.
    Traufe/Dach = tools/dach_punkte.py (4 triangulierte Traufecken, Gratprofil mit Knick, Ringe). Die Laser-Hoehe ist nur VETO (Invariante 2): rot, gebaut wird trotzdem
      (dach_punkte.gewaehlt=false allein wegen Laser zaehlt hier nicht; Rueckprojektion Punktedach gegen bisher entscheidet).
    Fehlt ein Mass (Wand nicht belastbar, < 3 Fotos, keine Traufecken): gueltig=false + Fotoauftrag - KEIN Rueckfall auf LoD2/Wolke (dann baut die Kette wie bisher
      und der Quellen-Waechter bleibt rot).
  BAU (Generator, ohne Aenderung am Generator-Rumpf):
    dach_bauen.gebaeude_aus_lod2 -> grundkoerper(): Wandprisma aus den Foto-Ecken bis zur Wandoberkante (LoD2-Weg wird nicht aufgerufen);
    bauteile.dach_aus_profil -> dach_teile(): Traufkasten (Huelle Traufecken / Stirn / Wandkopf) + Zeltdach-Ringe; Laterne/Spitze baut dach_aus_profil darauf wie bisher.
    Schalter nur fuer Vergleich: RCPARK_TURM_ALT=1 (alter LoD2-Grundkoerper + alte Dachwege).
Dachfuss-Knick (06.12.2026 Paket A3): dachfuss_aus_kanten - Knickring zwischen Traufring und Ring 1 nur, wenn >= 3 Waende ihn in traufband_kanten belegen UND die
  Gratsilhouetten (dach_punkte.profil.faecher) zustimmen; Ergebnis/Grund in turm_massliste 'dachfuss'.
Verwandt: tools/dach_punkte.py, tools/wandlage_fotokanten.py, tools/traufband_kanten.py, tools/umgang_aus_fotos.py, bauteile.zeltdach_aus_punkten (Vorlaeufer Dach), dach_bauen.gebaeude_aus_lod2 (Vorlaeufer Wand).
Test: tools/test_turm_vektor.py. Spec: modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md (Invarianten 1, 2).
rc massliste: 0 gueltig, 3 nicht gueltig (Fotoauftrag in der Datei), 2 Eingabe fehlt.
"""
import os, sys, json, math, time, inspect, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import gestalt_quelle as GQ

DATEI = "turm_massliste.json"
WAND_ARTEN = ("wand",)


def _lade(p):
    try: return json.load(open(p))
    except Exception: return None


def stein_max():
    """Hoechste Tiefe/Hoehe der Steinoberflaeche (Raster) um das Putzniveau, wenn der Turmkoerper ein Vektor ist: ein Druckmindestmass (0,8 mm bei 1:87 = 0,07 m).
    Herleitung: was kleiner ist, ist im Druck nur Struktur (Malhilfe); was groesser ist, ist ein Bauteil und muss als Vektor gemessen sein (Rezept V3: Raster nur
    Steinoberflaeche). RCPARK_STEIN_MAX_M ueberschreibt (Versuche)."""
    return float(os.environ.get("RCPARK_STEIN_MAX_M") or _druck_min())


def _druck_min():
    return float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0      # 0,8 mm bei 1:87 = 0,07 m (wie bauteile.DRUCK_MIN)


def _belastbar(beleg):
    """Guard (a) von wandlage_fotokanten.entscheiden mit DEREN Standardwerten (keine zweite Schwelle): Punkte, Anteil auf der Ebene, Streuung."""
    import wandlage_fotokanten as WL
    sg = inspect.signature(WL.entscheiden).parameters
    mp, ma, tol = sg["min_punkte"].default, sg["min_anteil"].default, sg["tol"].default
    gr = []
    if (beleg.get("punkte") or 0) < mp: gr.append(f"nur {beleg.get('punkte')} Fotokantenpunkte (< {mp})")
    if (beleg.get("auf_ebene_anteil") or 0) < ma: gr.append(f"Anteil auf der Ebene {beleg.get('auf_ebene_anteil')} (< {ma})")
    if beleg.get("streuung") is None or beleg["streuung"] > tol: gr.append(f"Streuung {beleg.get('streuung')} (> {tol})")
    return (not gr), "; ".join(gr), tol


def _schnitt(a, b):
    A = np.array([a["n"], b["n"]], float)
    if abs(np.linalg.det(A)) < 1e-6: return None
    return np.linalg.solve(A, [a["c"], b["c"]])


STIRN_W_MIN = 0.5      # Stirn-Unterkante liegt vor der Wand: w >= 0,5 m (Ueberstand Schwabentor 0,9-1,0; Umgang-/Wandkanten w <= 0,4) - Register
STIRN_MAX = 0.6        # Suchband unter der Traufecke (Traufkasten hoechstens 0,6 m hoch, V3-Traufbrett 0,2-0,3) - Register
STIRN_MIN_WAENDE = 3   # Stirn erst aus >= 3 Waenden (Median; eine verrauschte Wand faellt heraus) - Formfamilie aus >= 3 Fotos/Blickrichtungen


def stirn_aus_kanten(tbk, traufecken, druck_min):
    """06.12.2026 Paket A2: STIRNHOEHE AUS DEN TRIANGULIERTEN TRAUFKANTEN (tools/traufband_kanten.py -> audit/traufband_kanten.json) statt ANNAHME Druckmass.
    Je Wand: Traufecken-Hoehe an der Wandmitte (Mittel der zwei naechsten Traufecken) minus Stirn-Unterkante = tiefste belegte Kante mit Vorzeichen -1 (unten
    dunkler: Untersicht im Schatten), Tiefe w >= STIRN_W_MIN, im Band Traufecke - STIRN_MAX .. Traufecke - druck_min. Stirn = Median ueber >= STIRN_MIN_WAENDE Waende.
    -> dict(wert, je_wand, quelle) oder None."""
    if not tbk or not traufecken: return None
    te = np.asarray(traufecken, float); je = {}
    for w in tbk.get("waende") or []:
        if not w.get("o") or not w.get("d"): continue
        m = np.asarray(w["o"], float) + np.asarray(w["d"], float) * float(w.get("L") or 0) / 2; d_ = np.linalg.norm(te[:, :2] - m, axis=1)
        zt = float(te[np.argsort(d_)[:2], 2].mean())
        c = [k for k in w.get("kanten") or [] if k.get("belegt") and "z" in k and int(k.get("vorzeichen") or 0) == -1 and float(k.get("w", -9)) >= STIRN_W_MIN
             and zt - STIRN_MAX <= float(k["z"]) <= zt - druck_min]
        if c: k = min(c, key=lambda q: float(q["z"])); je[w["seite"]] = dict(stirn=round(zt - float(k["z"]), 3), z_unterkante=round(float(k["z"]), 3), z_traufecke=round(zt, 3), n_kam=k.get("n_kam"))
    if len(je) < STIRN_MIN_WAENDE: return dict(wert=None, je_wand=je, quelle=f"nur {len(je)} Waende mit Stirn-Unterkante (< {STIRN_MIN_WAENDE})")
    return dict(wert=round(float(np.median([v["stirn"] for v in je.values()])), 3), je_wand=je,
                quelle=f"traufband_kanten: Traufecke minus Stirn-Unterkante, Median ueber {len(je)} Waende (" + ", ".join(f"{s_} {v['stirn']:.2f}" for s_, v in sorted(je.items())) + ")")


def _ring_an_wand(R, m, n):
    """(w, z) des Ringpolygons R an der Normalen n durch die Wandmitte m: aeusserster Schnitt (w = Abstand vor der Wandebene, + aussen). None ohne Schnitt."""
    R = np.asarray(R, float); best = None
    for i in range(len(R)):
        a, b = R[i, :2], R[(i + 1) % len(R), :2]
        try: lam, mu = np.linalg.solve(np.stack([b - a, -np.asarray(n, float)], 1), np.asarray(m, float) - a)
        except np.linalg.LinAlgError: continue
        if -1e-9 <= lam <= 1 + 1e-9 and (best is None or mu > best[0]): best = (float(mu), float(R[i, 2] + lam * (R[(i + 1) % len(R), 2] - R[i, 2])))
    return best


def dachfuss_aus_kanten(tbk, ringe, druck_min, faecher=None, min_waende=None):
    """06.12.2026 Paket A3: DACHFUSS-KNICK (Aufschiebling zwischen Traufring und naechstem Ring) aus den TRIANGULIERTEN Dachkanten je Wand (tools/traufband_kanten.py).
    Je Wand: Traufring E = (w_e, z_e) und Ring 1 U = (w_u, z_u) an der Wandmitte. Kandidat = belegte Kante mit z_e + druck_min < z < z_u - druck_min, deren
    Tiefenbereich (w_bereich bei mehrdeutiger Tiefe, sonst w +- 2 sw) die Dachflaeche zwischen U und E trifft; meiste Kameras. Abstand zur Dachgeraden E-U ueber den
    GANZEN Tiefenbereich (+- 2 sz): liegt 0 darin, kann die Kante auf der geraden Dachflaeche liegen (Schneefang, Ziegelreihe) -> kein Knickbeleg dieser Wand.
    Knick nur, wenn >= min_waende (STIRN_MIN_WAENDE) Waende ihn mit demselben Vorzeichen um >= druck_min belegen UND die Gratprofil-Faecher (dach_punkte, Silhouetten
    aller Fotos) am Knick-s naeher am Knick als an der Geraden liegen (zweite, unabhaengige Fotoquelle). Knick (s, z) = Median der Waende.
    -> dict(knick [s, z] | None, je_wand, grund)"""
    mw = min_waende or STIRN_MIN_WAENDE
    if not tbk or not ringe or len(ringe) < 2: return dict(knick=None, je_wand={}, grund="keine traufband_kanten / weniger als 2 Dachringe")
    R0, R1 = np.asarray(ringe[0], float), np.asarray(ringe[1], float); A = R0[:, :2].mean(0); s1 = float(np.linalg.norm(R1[:, :2] - A, axis=1).mean() / np.linalg.norm(R0[:, :2] - A, axis=1).mean())
    je = {}; belege = []
    for w in tbk.get("waende") or []:
        if not w.get("o") or not w.get("d"): continue
        dw = np.asarray(w["d"], float); m = np.asarray(w["o"], float) + dw * float(w.get("L") or 0) / 2
        n = np.asarray(w["n"], float) if w.get("n") else np.array([dw[1], -dw[0]])
        if (m - A) @ n < 0: n = -n                                                     # Aussennormale
        E, U = _ring_an_wand(R0, m, n), _ring_an_wand(R1, m, n)
        if not E or not U or E[0] - U[0] < 0.1: continue
        (we, ze), (wu, zu) = E, U; wA = float((A - m) @ n); hang = (zu - ze) / (we - wu); gerade = lambda w_: ze + (we - w_) * hang
        c = []
        for k in w.get("kanten") or []:
            if not k.get("belegt") or "z" not in k or not (ze + druck_min < float(k["z"]) < zu - druck_min): continue
            wb = k.get("w_bereich") if k.get("tiefe_mehrdeutig") and k.get("w_bereich") else [float(k["w"]) - 2 * float(k.get("sw") or 0), float(k["w"]) + 2 * float(k.get("sw") or 0)]
            lo, hi = max(min(wb), wu), min(max(wb), we)
            if lo > hi: continue
            sz2 = 2 * float(k.get("sz_boot") or k.get("sz") or 0)
            dz = [float(k["z"]) - gerade(lo), float(k["z"]) - gerade(hi)]; dlo, dhi = min(dz) - sz2, max(dz) + sz2
            c.append((int(k.get("n_kam") or 0), k, dlo, dhi, lo, hi))
        if not c: je[w.get("seite")] = dict(beleg=False, grund="keine belegte Kante zwischen Traufring und Ring 1"); continue
        n_, k, dlo, dhi, lo, hi = max(c, key=lambda q: q[0])
        sig = 0 if dlo <= 0 <= dhi or min(abs(dlo), abs(dhi)) < druck_min else (1 if dlo > 0 else -1)
        wk = float(np.clip(float(k["w"]), lo, hi)); sk = (wk - wA) / (we - wA)
        je[w.get("seite")] = dict(beleg=bool(sig), z=float(k["z"]), w=round(wk, 3), s=round(float(sk), 3), n_kam=n_, dz_bereich=[round(dlo, 3), round(dhi, 3)], w_bereich=[round(lo, 3), round(hi, 3)],
                                  grund=None if sig else f"Kante z {float(k['z']):.2f} ({n_} Kameras) kann auf der geraden Dachflaeche liegen (Abstand zur Geraden {dlo:+.2f}..{dhi:+.2f} m ueber Tiefe {lo:+.2f}..{hi:+.2f})")
        if sig: belege.append((sig, float(sk), float(k["z"]), w.get("seite")))
    out = dict(knick=None, je_wand=je)
    for sg in (-1, 1):
        b = [q for q in belege if q[0] == sg]
        if len(b) < mw: continue
        sk, zk = float(np.median([q[1] for q in b])), float(np.median([q[2] for q in b]))
        if not (s1 + 0.02 < sk < 0.98): out["grund"] = f"Knick-s {sk:.3f} ausserhalb Traufring..Ring 1"; return out
        if faecher:
            F = np.asarray(faecher, float); fz = float(np.interp(sk, F[:, 0], F[:, 1])); zg = float(R0[:, 2].mean() + (1 - sk) / (1 - s1) * (R1[:, 2].mean() - R0[:, 2].mean()))
            if abs(fz - zk) >= abs(fz - zg):
                out["grund"] = f"Gratprofil (Silhouetten) am s {sk:.3f}: z {fz:.2f} liegt naeher an der Geraden {zg:.2f} als am Knick {zk:.2f} - Fotoquellen uneinig, kein Knick"; return out
        out["knick"] = [round(sk, 3), round(zk, 3)]; out["grund"] = f"Knick aus {len(b)} Waenden ({', '.join(q[3] for q in b)})"; return out
    out["grund"] = f"nur {max(sum(1 for q in belege if q[0] == -1), sum(1 for q in belege if q[0] == 1))} Waende belegen einen Knick (< {mw}); " + "; ".join(f"{s_}: {v.get('grund') or 'Knick'}" for s_, v in je.items())
    return out


def massliste(objekt_json, ebenen_json):
    """-> dict (Inhalt von audit/turm_massliste.json). Liest nur Messergebnisse der Kette; rechnet nichts an Fotos neu."""
    od = os.path.dirname(os.path.abspath(objekt_json)); A = os.path.join(od, "audit")
    WLJ = _lade(os.path.join(A, "wandlage_fotokanten.json")) or {}; EB = _lade(ebenen_json) or {}
    DP = (_lade(os.path.join(A, "dach_profil.json")) or {}); PF = DP.get("punkte_foto") or _lade(os.path.join(A, "dach_punkte.json")) or {}
    UG = _lade(os.path.join(A, "umgang_auto.json")) or {}
    E = {e["id"]: e for e in EB.get("ebenen", []) if e.get("art") in WAND_ARTEN}
    out = dict(werkzeug="turm_vektor.py", zeit=time.strftime("%Y-%m-%d %H:%M"), rezept="V3: Wandebenen aus Fotokanten -> Ecken = Ebenenschnitt -> Prisma bis Wandkopf; "
               "Traufkasten + Zeltdach-Ringe aus triangulierten Traufecken (dach_punkte)", gueltig=False, grund=None, waende=[], fotoauftrag=[], veto=[], gegenprobe={})
    fehlt = []
    # ---- Waende
    for w in WLJ.get("waende", []):
        e = E.get(w.get("id")); b = w.get("beleg") or {}
        if e is None: continue
        n = np.asarray(e["n"], float); o = np.asarray(e["o"], float); wf = b.get("w_fotokanten")
        ok, gr, tol = _belastbar(b) if wf is not None else (False, "keine Fotokanten-Ebene", 0.15)
        kam = e.get("kameras_aus_wahl") or 0
        gq = GQ.messung("wandlage_fotokanten", n_fotos=int(kam), fassade=w.get("fassade"), w=wf, punkte=b.get("punkte")) if ok else None
        g_ok, g_gr = GQ.gueltig(gq) if gq else (False, gr)
        eintrag = dict(fassade=w.get("fassade"), id=w.get("id"), n=[float(x) for x in n], o=[float(x) for x in o], w=wf,
                       c=None if wf is None else float(n @ o + wf), z_oben=float(e["zone"][3]) if e.get("zone") else None,
                       belastbar=bool(ok and g_ok), grund=None if (ok and g_ok) else (gr or g_gr), gestalt_quelle=gq if (ok and g_ok) else None,
                       beleg=dict(punkte=b.get("punkte"), anteil=b.get("auf_ebene_anteil"), streuung=b.get("streuung"), kameras=kam, w_quelle=b.get("w_quelle", "ransac")))
        ww = b.get("w_wolke")
        if wf is not None and ww is not None and abs(ww - wf) > tol:
            eintrag["veto"] = dict(art="lage", quelle="dichte Wolke", wert_m=round(abs(ww - wf), 3), grenze_m=tol,
                                   text=f"Wolke w {ww:+.3f} gegen Fotokanten {wf:+.3f} - rot, Ursache klaeren (formt nicht um)")
            out["veto"].append(dict(element=f"Wand {w.get('fassade')}", **eintrag["veto"]))
            out["fotoauftrag"].append(GQ.fotoauftrag(f"Wand {w.get('fassade')} (Ebene: Fotokanten gegen Wolke {abs(ww - wf):.2f} m)", seite=w.get("fassade")))
        if not eintrag["belastbar"]:
            fehlt.append(f"Wand {w.get('fassade')}: {eintrag['grund']}"); out["fotoauftrag"].append(GQ.fotoauftrag(f"Wand {w.get('fassade')}", seite=w.get("fassade")))
        out["waende"].append(eintrag)
    W = [w for w in out["waende"] if w["c"] is not None]
    if len(W) < 3: fehlt.append(f"nur {len(W)} Wandebenen (wandlage_fotokanten.json / ebenen.json)")
    else:
        W.sort(key=lambda w: math.atan2(w["n"][1], w["n"][0]))                    # Umlauf nach Normalenrichtung = Umlauf der Wandflaechen (konvexer Turm)
        ecken = []
        for a, b in zip(W, W[1:] + W[:1]):
            p = _schnitt(a, b)
            if p is None: fehlt.append(f"Waende {a['fassade']}/{b['fassade']} parallel - keine Ecke"); break
            ecken.append([round(float(p[0]), 4), round(float(p[1]), 4)])
        out["umlauf"] = [w["fassade"] for w in W]; out["ecken"] = ecken            # Ecke k = Schnitt Wand k / Wand k+1
        # 18.12.2026 P0-C (Entscheid Hauptsitzung): Wandlage je Wand und Hoehenband aus den EckPUNKTEN der Foto-Silhouetten (tools/eck_silhouette.py --turm ->
        # audit/eck_silhouette.json) VOR dem Flaechen-Sweep, wo belastbar (eckwand_baender); Sweep bleibt Rueckfall + Gegenprobe. Schalter RCPARK_ECKWAND=0 = alter Weg.
        EK = _lade(os.path.join(A, ECKWAND_DATEI)) if os.environ.get("RCPARK_ECKWAND", "1") != "0" else None
        if EK and len(ecken) == len(W):
            FD = flaeche_drehung(W, E, _lade(os.path.join(A, "grundkoerper_fotokanten.json")))
            EW = eckwand_baender(out, EK, FD)
            out["eckwand"] = EW
            if any(b.get("unten") for b in EW["waende"].values()):
                for w in W:
                    b = EW["waende"].get(w["fassade"]) or {}
                    if b.get("unten"):
                        w["n_rahmen"] = list(w["n"]); w["w_sweep"] = w["w"]; w["c_sweep"] = w["c"]; w["n"] = list(b["unten"]["n"]); w["c"] = float(b["unten"]["c"])
                        n_ = np.asarray(w["n"], float); w["drehung_grad"] = b["unten"]["drehung_grad"]
                        w["w"] = round(float(w["c"] - n_ @ np.asarray(w["o"], float)[:2]), 4); w["w_quelle"] = "eck_silhouette"
                        w["gestalt_quelle"] = GQ.messung("eck_silhouette", n_fotos=int(b["unten"]["fotos_min"]), fassade=w["fassade"], w=w["w"])
                ecken = []
                for a, b in zip(W, W[1:] + W[:1]):
                    p = _schnitt(a, b)
                    if p is None: fehlt.append(f"Waende {a['fassade']}/{b['fassade']} parallel - keine Ecke"); break
                    ecken.append([round(float(p[0]), 4), round(float(p[1]), 4)])
                out["ecken"] = ecken
        if len(ecken) == len(W):
            P = np.array(ecken); fl = 0.5 * float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))
            if fl <= 0: fehlt.append(f"Ecken nicht gegen den Uhrzeigersinn (Flaeche {fl:.1f})")
            # Guard: jede Wand muss mit positiver Laenge im Umriss stehen (Ebenen-Schnitt eines konvexen Turms)
            for k, w in enumerate(W):
                L = float(np.linalg.norm(P[k] - P[k - 1]))
                if L < 1.0: fehlt.append(f"Wand {w['fassade']}: Laenge {L:.2f} m im Ebenenschnitt (< 1 m)")
            out["grundflaeche_m2"] = round(fl, 2)
            # Gegenprobe (nur Bericht): Silhouetten-Wandecken aus dach_punkte (senkrechte Turmkanten im Band unter der Traufe)
            gp = []
            for q in PF.get("wandecken") or []:
                if not q.get("P"): continue
                d_ = np.linalg.norm(P - np.asarray(q["P"], float), axis=1); k = int(np.argmin(d_))
                gp.append(dict(silhouette=q["P"], ebenenschnitt=ecken[k], abstand_m=round(float(d_[k]), 3), fotos=len(q.get("fotos") or [])))
            out["gegenprobe"]["silhouetten_wandecken"] = gp
    # ---- Wandkopf / Traufe / Dach
    ec = [e for e in (PF.get("ecken") or []) if e.get("gueltig") and e.get("P")]
    if not PF.get("gueltig") or len(ec) < 4 or not PF.get("ringe"):
        fehlt.append("Traufecken/Dachringe nicht trianguliert (dach_punkte: " + str(PF.get("grund") or ("ungueltig" if PF else "fehlt")) + ")")
        out["fotoauftrag"].append(GQ.fotoauftrag("Traufecken und Grate des Dachs", wo="alle vier Traufecken, Grate bis zum Aufsatz"))
    else:
        nf = min(len(e.get("fotos") or []) for e in ec); fot = sorted({f for e in ec for f in (e.get("fotos") or [])})
        gq_d = GQ.messung("dach_punkte", fotos=fot, n_fotos=nf, ecken=[e["P"] for e in ec])
        RG = [np.asarray(r, float) for r in PF["ringe"]]; zs = [float(r[:, 2].mean()) for r in RG]; Ac = RG[0][:, :2].mean(0)
        rad = [float(np.linalg.norm(r[:, :2] - Ac, axis=1).mean()) for r in RG]
        if any(b <= a for a, b in zip(zs, zs[1:])) or any(b >= a for a, b in zip(rad, rad[1:])): fehlt.append(f"Dachringe nicht steigend/schrumpfend (z {zs}, r {rad})")
        rp = PF.get("rueckprojektion") or {}; la = PF.get("laser") or {}
        out["dach"] = dict(ringe=PF["ringe"], traufecken=[e["P"] for e in ec], profil=(PF.get("profil") or {}).get("knoten"), modell=(PF.get("profil") or {}).get("modell"),
                           gestalt_quelle=gq_d, fotos_je_ecke=[len(e.get("fotos") or []) for e in ec], rest_px=[e.get("rest_px") for e in ec],
                           rueckprojektion=rp, ueberstand_m=PF.get("ueberstand_m"),
                           wahl=("Rueckprojektion Punktedach %.3f m <= bisher %.3f m" % (rp["punktedach_m"], rp["bisher_m"])) if rp.get("punktedach_m") is not None and rp.get("bisher_m") is not None and rp["punktedach_m"] <= rp["bisher_m"]
                           else "Rueckprojektion nicht besser oder nicht gemessen")
        if rp.get("punktedach_m") is not None and rp.get("bisher_m") is not None and rp["punktedach_m"] > rp["bisher_m"]: fehlt.append(f"Punktedach am Foto schlechter als bisher ({rp})")
        if la.get("rot"):
            out["veto"].append(dict(element="Zeltdach (Traufecken/Ringe)", art="hoehe", quelle="DOM1 (Laser)", wert_m=la.get("median_m"), grenze_m=la.get("tol_m"),
                                    text="Punktedach ueber dem Laser (Median %s m, MAD %s) - rot, Ursache klaeren (offener Rahmen-/Massstabsbefund R2); formt nicht um" % (la.get("median_m"), la.get("mad_m"))))
        # 06.12.2026 Paket A3: Dachfuss-Knick aus den triangulierten Dachkanten je Wand (nur mit zweitem Beleg der Gratsilhouetten), sonst Gerade wie bisher
        FK = dachfuss_aus_kanten(_lade(os.path.join(A, "traufband_kanten.json")), PF["ringe"], _druck_min(), faecher=(PF.get("profil") or {}).get("faecher"))
        out["dachfuss"] = FK
        if FK.get("knick"):
            sk, zk = FK["knick"]; R0 = np.asarray(PF["ringe"][0], float); A0 = R0[:, :2].mean(0)
            out["dach"]["ringe"] = [PF["ringe"][0], [[round(float(A0[0] + sk * (p[0] - A0[0])), 3), round(float(A0[1] + sk * (p[1] - A0[1])), 3), zk] for p in R0]] + list(PF["ringe"][1:])
            if out["dach"].get("profil"): out["dach"]["profil"] = [out["dach"]["profil"][0], [sk, zk]] + list(out["dach"]["profil"][1:])
        zt = min(float(e["P"][2]) for e in ec)
        z1 = UG.get("z1_foto") if UG.get("gefunden") else None
        SK = stirn_aus_kanten(_lade(os.path.join(A, "traufband_kanten.json")), [e["P"] for e in ec], _druck_min())      # 06.12.2026 Paket A2: Stirn aus Fotokanten
        s_ = float(SK["wert"]) if SK and SK.get("wert") else _druck_min(); zu = round(zt - s_, 3)   # Untersicht der Traufe an der tiefsten Traufecke
        if SK and SK.get("wert"):                                      # gemessen: Untersicht = Median der Stirn-Unterkanten (Foto), hoechstens Traufecke - Druckmass
            zu = round(min(float(np.median([v["z_unterkante"] for v in SK["je_wand"].values()])), zt - _druck_min()), 3)
        if z1 is not None and zu - float(z1) > s_:
            # Paket A 06.12.2026 (Abweichungsfinder Flecken 1/6 Ost, ABW69 "dicker Traufkasten"): Wandkopf = Umgang-Zeilenkante 36,91 lag 0,84 m unter der
            # Traufunterkante 37,75; dach_teile spannte die Huelle Wandkopf -> Stirn = schraeger Keil 1 m tief / 0,9 m hoch, den KEIN Foto zeigt
            # (tools/traufband_kanten.py Ost, 53 Kameras: Umgang-Unterkante 36,01, Schwelle 36,29, Traufkante 37,71 - zwischen 36,35 und 37,6 keine Kante an der Wand;
            # Fotos od_04/od_15: Oeffnung des Laufgangs bis unter die Traufe; Hand V3: Luecke 0,06 m). Die Zeilenkante z1 ist dort Kopfband-/Riegellinie, kein Raehm.
            # -> Wandkopf = Untersicht; der offene Umgang reicht bis dorthin (umgang_oben liest bauteile.umgang_aus_json). Luecke <= Stirn: wie bisher z1.
            out["wandkopf"] = dict(z=zu, quelle=f"Untersicht der Traufe (Traufecken minus Stirn): Umgang-Zeilenkante z1_foto {float(z1):.2f} liegt {zu - float(z1):.2f} m darunter "
                                                 "(> Stirn) - kein Foto misst dazwischen eine Untersicht, der offene Umgang reicht bis unter die Traufe", gestalt_quelle=gq_d)
            out["umgang_oben"] = dict(z=zu, z1_foto=float(z1), luecke_m=round(zu - float(z1), 3),
                                      grund="offener Umgang bis unter die Traufe (Traufe sitzt auf dem Raehm); z1_foto = Zeilenkante darunter (Kopfband/Riegel)")
        elif z1 is not None and z1 < zt:
            fu = sum(1 for w in UG.get("waende", []) for _ in (w.get("fotos") or [])) or int(UG.get("fotos_gut") or 0)
            out["wandkopf"] = dict(z=float(z1), quelle="umgang_aus_fotos z1_foto (Raehm-Oberkante des Umgangs)", gestalt_quelle=GQ.messung("umgang_aus_fotos", n_fotos=int(UG.get("fotos_gut") or fu), z1=z1))
        else:
            out["wandkopf"] = dict(z=zu, quelle="Traufecken (dach_punkte) minus Stirn (" + ("traufband_kanten" if SK and SK.get("wert") else "Druckmindestmass, ANNAHME") + ")", gestalt_quelle=gq_d)
        if SK and SK.get("wert"):
            out["stirn_m"] = dict(wert=round(s_, 3), quelle=SK["quelle"], je_wand=SK["je_wand"], gestalt_quelle=GQ.messung("traufband_kanten", n_fotos=min(int(v.get("n_kam") or 0) for v in SK["je_wand"].values()), waende=len(SK["je_wand"])))
        else:
            out["stirn_m"] = dict(wert=round(_druck_min(), 3), quelle="ANNAHME: Stirnhoehe nicht aus Kanten aufgeloest -> Druckmindestmass MINMM x SCALE (wie traufe_aus_fotos)"
                                  + (f" ({SK['quelle']})" if SK else " (audit/traufband_kanten.json fehlt)"))
        # 06.12.2026 Paket A3: Laufgang-Rueckwand (Tiefe) und -Decke aus der triangulierten Rueckwand-Kante (bauteile.umgang_ruecksprung_aus_kanten, dieselbe Auswahl
        # wie im Umgang-Bau). Liegt die Decke ueber dem Wandkopf, spart dach_teile den Laufgang hinter den Pfosten aus dem Traufkasten aus (Foto: helle Rueckwand bis 37,96).
        TB_ = _lade(os.path.join(A, "traufband_kanten.json"))
        if TB_ and out.get("ecken") and UG.get("gefunden") and UG.get("z0") is not None:
            import bauteile as B_
            tl, dl, nzl, gem = B_.umgang_ruecksprung_aus_kanten(TB_, out["ecken"], float(UG["z0"]) + B_.UMGANG_KANTE_DZ, float(out["wandkopf"]["z"]) + STIRN_MAX)
            if tl: out["laufgang"] = dict(tiefe=tl, decke=dl, notizen=nzl, gestalt_quelle=GQ.messung("traufband_kanten", n_fotos=min(int(v.get("n_kam") or 0) for v in gem.values()), waende=len(gem)))
        # Guard: jede Traufecke ausserhalb des Wandumrisses (Ueberstand > 0)
        if out.get("ecken"):
            innen = [e["P"] for e in ec if _punkt_in(out["ecken"], e["P"][:2])]
            if innen: fehlt.append(f"Traufecken innerhalb des Wandumrisses (kein Ueberstand): {innen}")
    # 07.12.2026 ABW107: ABSATZ (Ruecksprung) aus den senkrechten Turmkanten je Hoehe (dach_punkte.absatz_aus_profil, Silhouettenstrahlen) - Wand gestuft statt lotrecht
    # 07.12.2026 ABW109: je Wand an die Gesims-Oberkante DIESER Wand gebunden, gestuft nur bei Einigkeit Silhouette + Kanten-Sweep (absatz_je_wand); der globale
    # Weg absatz_ecken (eine Bruchstelle, alle Waende) nur noch mit RCPARK_ABSATZ_GLOBAL=1 (Vergleich ABW107/108).
    if out.get("ecken") and os.environ.get("RCPARK_ABSATZ_GLOBAL") == "1" and PF.get("absatz"):
        AB, warum = absatz_ecken(out, PF["absatz"], z_kopf=(out.get("wandkopf") or {}).get("z"))
        out["absatz"] = AB if AB is not None else dict(gueltig=False, grund=warum)
    elif out.get("ecken") and PF.get("wandecken_profil"):
        out["absatz"] = absatz_je_wand(out, PF, _lade(os.path.join(A, "linien_auto.json")), WLJ, z_kopf=(out.get("wandkopf") or {}).get("z"))
    if out.get("ecken") and out.get("eckwand"):
        out["absatz"] = eckwand_absatz(out, out.get("absatz"))
    out["massstab"] = massstab_probe(od, out)
    out["gueltig"] = not fehlt; out["grund"] = "; ".join(fehlt) if fehlt else None
    return out


def massstab_probe(od, T):
    """Massstab des Kettenrahmens aus dem Normteil-Schild (tools/normteil_massstab.py; Datei RCPARK_NORMTEIL_JSON oder audit/normteil_massstab.json),
    Gegenprobe (30.11.2026, Entscheidung R2 Nutzer/Koordinator): Fotodach x k gegen den Laser (audit/hoehe_gegen_dom1.json) -> urteil 'schild', wenn innerhalb tol.
    Die Wolke ist nur Veto und nicht unabhaengig (Rahmen an LoD2/DOM1 ausgerichtet): Wolke x k gegen Laser wird als Befund gemeldet, sperrt k nicht.
    Die Geometrie bleibt im Kamerarahmen (Foto-Messungen); k ist der Massstab des Rahmens fuer Druck/Hoehenurteil. Keine Zahl im Code - alles aus den JSON."""
    p = os.environ.get("RCPARK_NORMTEIL_JSON") or os.path.join(od, "audit", "normteil_massstab.json")
    if not os.path.exists(p): return dict(urteil="kein Schild", quelle=p)
    N = json.load(open(p))
    if not (N.get("gueltig") and N.get("klasse_eindeutig") and N.get("k")): return dict(urteil="Schild ungueltig", quelle=p)
    k = __import__("entscheidungen").massstab_pruefen(N["k"], f"turm_vektor.massstab_probe {p}")   # 30.11.2026 ENTSCHEIDUNGS-REGISTER: anderes k = Abbruch
    M = dict(k=k, k_unsicherheit=N.get("k_unsicherheit"), kameras=N.get("kameras"), massstab_quelle="Normteil-Schild (" + (N.get("quelle") or "tools/normteil_massstab.py") + ")", datei=p)
    H = os.path.join(od, "audit", "hoehe_gegen_dom1.json")
    if not os.path.exists(H): M["urteil"] = "keine Gegenprobe (hoehe_gegen_dom1.json fehlt)"; return M
    D = json.load(open(H)); zl = float(np.median(D.get("hoehen_laser") or [0.0])); tol = float(D.get("tol_m") or 0.5)
    import re
    t = (D.get("trennung") or {}).get("text", ""); mw = re.search(r"Wolke ([+-][0-9.]+) m am Laser", t); mf = re.search(r"dz ([+-][0-9.]+) m", t)
    foto = float(mf.group(1)) if mf else float(D.get("median_modell_minus_laser_m") or 0.0); wolke = float(mw.group(1)) if mw else None
    dzk = (k - 1.0) * zl
    M.update(z_laser_m=zl, tol_m=tol, foto_minus_laser_m=foto, foto_minus_laser_mit_k_m=round(foto + dzk, 3), wolke_minus_laser_m=wolke,
             wolke_minus_laser_mit_k_m=None if wolke is None else round(wolke + dzk, 3), gegenprobe_quelle=H)
    ok_f = abs(foto + dzk) <= tol
    M["urteil"] = "schild" if ok_f else "foto_mal_k_nicht_am_laser"
    M["befund_wolke"] = None if wolke is None or abs(wolke + dzk) <= tol else (f"Wolkendach x k {wolke + dzk:+.2f} m am Laser: Wolkendach zu tief bzw. glatt, Ursache klaeren "
                                                                                f"(Foto-Wolke {foto - wolke:+.2f} m im selben Rahmen) - Veto-Befund, sperrt k nicht")
    M["text"] = f"k {k} (Schild): Fotodach-Laser {foto:+.2f} -> {foto + dzk:+.2f} m (tol {tol}) -> {M['urteil']}" + (f"; {M['befund_wolke']}" if M["befund_wolke"] else "")
    return M


def _punkt_in(poly, p):
    x, y = p; ins = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1): ins = not ins
    return ins


# ---------------------------------------------------------------- Bau
ABSATZ_MAX_VERSATZ = 1.0   # m: groesster Eckversatz, den die Kantensuche ueberhaupt zuordnen kann (dach_punkte.ABSATZ_GATE 0,8 + Rand) - mehr = Fehlzuordnung
ABSATZ_ZUORDNUNG = 1.0     # m: gemessene untere Kante <-> Ebenenschnitt-Ecke der Massliste (Zuordnung, nicht Mass)


def absatz_ecken(T, A, z_kopf=None):
    """Absatz der Messung A (dach_punkte.absatz_aus_profil) auf die Ecken der Massliste T: jede Ebenenschnitt-Ecke bekommt den Versatz der naechsten gemessenen Kante
    (untere Kantenlage <= ABSATZ_ZUORDNUNG m entfernt) -> obere Ecken = gemessene obere Kante dieser Ecke (eigene Messung je Ecke, nichts gespiegelt/gemittelt;
    ohne 'oben' Ecke + gemessene Stufe).
    Ruecksprung je Wand = Mittel der Versaetze ihrer beiden Ecken entlang ihrer Normalen (nur Bericht/Korrektur fuer Ortsteine und Umgang).
    Nur gueltig, wenn JEDE Ecke gemessen ist, |Versatz| <= ABSATZ_MAX_VERSATZ, oberer Umriss gegen den Uhrzeigersinn mit Waenden >= 1 m und die Bruchstelle unter dem
    Wandkopf liegt. -> (dict, '') oder (None, Grund)."""
    if not A or not A.get("gueltig"): return None, "kein Absatz gemessen" + (f" ({A.get('grund')})" if A else "")
    E = np.asarray(T["ecken"], float); za = float(A["z"]); gem = [e for e in A.get("ecken", []) if e and e.get("versatz") is not None and e.get("unten")]
    if z_kopf is not None and za >= float(z_kopf) - 0.5: return None, f"Bruchstelle z {za:.2f} nicht unter dem Wandkopf {float(z_kopf):.2f}"
    V = []; je = []
    for k, c in enumerate(E):
        d_ = [float(np.linalg.norm(np.asarray(e["unten"], float) - c)) for e in gem]
        if not d_ or min(d_) > ABSATZ_ZUORDNUNG: return None, f"Ecke {k} {c.round(2).tolist()}: keine gemessene Kante innerhalb {ABSATZ_ZUORDNUNG} m"
        e = gem[int(np.argmin(d_))]
        # 07.12.2026 (Kurzkette 2): obere Ecke = die GEMESSENE obere Kante (absolut), nicht Ebenenschnitt + Versatz - die Ebenenschnitt-Ecken lagen schon unter dem
        # Absatz 0,12-0,30 m ausserhalb der Silhouette (die Sweep-Ebene ist die Mode der ganzen Wand, fuer den oberen Abschnitt gibt es keine eigene Ebene); relativ
        # verschoben blieb Fleck #4/#11 im Bild unveraendert. Stufe gegen den Koerper unten = oben - Ebenenschnitt-Ecke.
        v = (np.asarray(e["oben"], float) - c) if e.get("oben") else np.asarray(e["versatz"], float)
        if np.linalg.norm(v) > ABSATZ_MAX_VERSATZ: return None, f"Ecke {k}: Versatz {np.linalg.norm(v):.2f} m > {ABSATZ_MAX_VERSATZ}"
        V.append(v); je.append(dict(ecke=k, versatz=[round(float(x), 3) for x in v], stufe_gemessen=e["versatz"], fotos_unten=e.get("fotos_unten"), fotos_oben=e.get("fotos_oben"),
                                    streuung_m=e.get("streuung_m"), abstand_zuordnung_m=round(min(d_), 3),
                                    ebenenschnitt_minus_silhouette_unten=[round(float(x), 3) for x in c - np.asarray(e["unten"], float)]))
    O_ = E + np.asarray(V); fl = 0.5 * float(np.sum(O_[:, 0] * np.roll(O_[:, 1], -1) - np.roll(O_[:, 0], -1) * O_[:, 1]))
    if fl <= 0: return None, f"obere Ecken nicht gegen den Uhrzeigersinn (Flaeche {fl:.1f})"
    L = np.linalg.norm(O_ - np.roll(O_, 1, 0), axis=1)
    if L.min() < 1.0: return None, f"obere Wand {int(np.argmin(L))} nur {L.min():.2f} m lang"
    waende = {}
    W = T.get("waende") or []; um = T.get("umlauf") or [w.get("fassade") for w in W]; WB = {w.get("fassade"): w for w in W}
    if len(um) == len(E):
        for k, f in enumerate(um):                                          # Wand k liegt zwischen Ecke k-1 (Wand k-1/k) und Ecke k (Wand k/k+1)
            w = WB.get(f)
            if not w or w.get("n") is None: continue
            n = np.asarray(w["n"], float)[:2]; r = 0.5 * (float(V[k - 1] @ n) + float(V[k] @ n))
            waende[f] = dict(ruecksprung_m=round(r, 3), je_ecke=[round(float(V[k - 1] @ n), 3), round(float(V[k] @ n), 3)])
    nf = min(min(int(x["fotos_unten"] or 0), int(x["fotos_oben"] or 0)) for x in je)
    return dict(gueltig=True, z=round(za, 3), ecken_oben=[[round(float(x), 4) for x in p] for p in O_], je_ecke=je, waende=waende, grundflaeche_oben_m2=round(fl, 2),
                gestalt_quelle=GQ.messung("dach_punkte", n_fotos=nf, teil="absatz", z=round(za, 3)),
                quelle=f"dach_punkte.absatz_aus_profil: senkrechte Turmkanten je Hoehe aus Silhouettenstrahlen, Stufe an {A.get('ecken_mit_stufe')} Ecken "
                       f"(Schwelle {A.get('schwelle_m')} m), Bruchstelle z {za:.2f}"), ""


# ---------------------------------------------------------------- Absatz JE WAND (07.12.2026 ABW109)
# Befund ABW107/ABW108 (Schwabentor-1122, Finder 45,6 ohne Absatz -> 55,7 / 59,4 mit Absatz): EINE Bruchstelle fuer alle Waende (z 28,5 aus der Silhouetten-Mehrheit)
# lag 0,7-1,0 m ueber den Gesims-Oberkanten (Foto b004: keine Kante bei 28,6), und jede Wand wurde gestuft, auch wo der Kanten-Sweep der Wandflaeche keinen
# Ruecksprung zeigt (f01: Silhouetten-Ecken -0,09/-0,52, Sweep oben -0,22 wie unten). Klasse: eine Wandstufe ohne zweiten unabhaengigen Beleg und ohne Bindung an
# die sichtbare Kante, an der sie im Foto liegt. Hier je Wand:
#   (1) Bruchstelle = Oberkante eines GESIMSES DIESER Wand aus triangulierten waagerechten Fotokanten (linien_auto.json, tools/linien_bauteile.py); das Gesims
#       selbst (z0..z1) bleibt aus beiden Vergleichsfenstern draussen (es steht vor und taeuscht unten eine breitere Wand vor);
#   (2) gestuft nur, wenn Silhouette (senkrechte Kanten beider Wandecken, dach_punkte.wandecken_profil) UND Kanten-Sweep der Wandflaeche (Hoehenband-Modi,
#       wandlage_fotokanten.json) je fuer sich signifikant nach innen springen (>= ABSATZ_SIGNIFIKANZ sigma, >= dach_punkte.ABSATZ_MIN_STUFE) und innerhalb ihrer
#       gemeinsamen Streuung einig sind; sonst lotrecht ('strittig' = eine Quelle sieht eine Stufe, die andere nicht oder eine andere);
#   (3) ANZUG: je Quelle eine Gerade (Theil-Sen) durch die Baender ausserhalb des Fensters (|c_z| <= wandlage_fotokanten.ANZUG_MAX); deren Anteil an der
#       Mediandifferenz wird abgezogen - springt nur noch der Anzug, keine Stufe ('anzug'). Quellen werden nicht gemittelt: Ruecksprung = Wert der Quelle mit kleinerer Streuung, die andere ist Gegenprobe.
ABSATZ_SIGNIFIKANZ = 2.0          # sigma: Stufe je Quelle >= 2 sigma (95 %) und Einigkeit |r_Silhouette - r_Sweep| <= 2 sigma der Differenz
ABSATZ_SWEEP_MIN_BAENDER = 3      # Sweep-Hoehenbaender je Seite der Bruchstelle (Median aus >= 3); das Fenster waechst bis 3 Baender hineinpassen


def gesims_kanten(LJ, f):
    """Gesims-Oberkanten der Wand f aus linien_auto.json (tools/linien_bauteile.py): Bauteile typ 'gesims' (z0..z1 des gemessenen Profils), dazu wandlange
    waagerechte Kanten ohne Bauteil (Lauf >= linien_bauteile.GESIMS_ANTEIL der Wandbreite, >= MIN_FOTOS Fotos; z0 = z1). -> [dict(z0, z1, fotos, quelle)]."""
    V = ((LJ or {}).get("fassaden") or {}).get(f) or {}; aus = []
    try: import linien_bauteile as LB; anteil, mf = LB.GESIMS_ANTEIL, LB.MIN_FOTOS
    except Exception: return []
    for b in V.get("bauteile") or []:
        if b.get("typ") == "gesims" and b.get("z1") is not None:
            aus.append(dict(z0=float(b["z0"]), z1=float(b["z1"]), fotos=b.get("fotos"), quelle=f"linien_auto {f} Gesims z {float(b['z0']):.2f}-{float(b['z1']):.2f}"))
    zo = V.get("zone"); br = float(zo[1] - zo[0]) if zo and not aus else None    # Kanten-Ersatz nur fuer eine Wand ohne Gesims-Bauteil (sonst Steinlagen/Fugen als Kandidaten)
    for k in V.get("kanten") or []:
        if br and k.get("z") is not None and float(k.get("u1", 0) - k.get("u0", 0)) >= anteil * br and int(k.get("fotos") or 0) >= mf \
                and not any(g["z0"] - 0.05 <= float(k["z"]) <= g["z1"] + 0.05 for g in aus):
            aus.append(dict(z0=float(k["z"]), z1=float(k["z"]), fotos=k.get("fotos"), quelle=f"linien_auto {f} wandlange Kante z {float(k['z']):.2f} (kein Bauteil)"))
    return sorted(aus, key=lambda g: g["z1"])


def stufe_1d(z, a, z_unter, z_ueber, fenster, h, min_b, anzug_max):
    """Stufe einer Lage a(z) (Silhouetten-Kante entlang der Wandnormalen oder Sweep-Modus w) an einer Bruchstelle mit Ausschluss [z_unter, z_ueber] (Gesims):
    unten = Baender ganz unter z_unter (bis fenster tiefer), oben = Baender ganz ueber z_ueber (bis fenster hoeher), h = Bandhoehe.
    r_roh = Median oben - Median unten; sigma = 1,2533 s sqrt(1/nu + 1/no) (Standardfehler der Mediandifferenz, s = 1,4826 MAD der Reste, mindestens die
    Rasterstufe der Werte / sqrt(12)).
    ANZUG (3): Gerade a(z) (Theil-Sen) durch die Baender AUSSERHALB des Fensters (dieselbe Wand, ohne die Stufe selbst); |c_z| <= anzug_max (steiler = kein
    Mauer-Anzug, c_z = 0). Ein Anzug allein verschiebt die Mediane um r_anzug = c_z (mittlere Hoehe oben - unten); Stufe r = r_roh - r_anzug (netto).
    Eine Gerade IM Fenster waere kein Gegenmodell - ueber 5-6 m bildet eine steile Rampe jede Stufe nach. -> dict oder None (zu wenig Baender)."""
    z = np.asarray(z, float); a = np.asarray(a, float)
    u = (z + h / 2 <= z_unter + 1e-6) & (z >= z_unter - fenster); o = (z - h / 2 >= z_ueber - 1e-6) & (z <= z_ueber + fenster)
    nu, no = int(u.sum()), int(o.sum())
    if nu < min_b or no < min_b: return None
    mu, mo = float(np.median(a[u])), float(np.median(a[o])); res = np.r_[a[u] - mu, a[o] - mo]
    st = np.diff(np.unique(np.round(a[u | o], 4))); q = float(st.min()) if st.size else 0.0
    s = max(1.4826 * float(np.median(np.abs(res))), q / np.sqrt(12.0)); sig = 1.2533 * s * float(np.sqrt(1.0 / nu + 1.0 / no))
    aus = (z < z_unter - fenster) | (z > z_ueber + fenster); c = 0.0; c_roh = None
    if aus.sum() >= 2 * min_b:
        zz, aa = z[aus], a[aus]; i, j = np.triu_indices(len(zz), 1); ok = np.abs(zz[j] - zz[i]) >= 1.0
        if ok.any(): c_roh = float(np.median((aa[j] - aa[i])[ok] / (zz[j] - zz[i])[ok])); c = c_roh if abs(c_roh) <= anzug_max else 0.0
    r_anz = c * (float(z[o].mean()) - float(z[u].mean()))
    return dict(r=round(mo - mu - r_anz, 3), r_roh=round(mo - mu, 3), r_anzug=round(r_anz, 3), anzug_c_z=None if c_roh is None else round(c_roh, 5),
                anzug_gilt=bool(c_roh is not None and abs(c_roh) <= anzug_max), sigma=round(sig, 3), unten=round(mu, 3), oben=round(mo, 3), baender_unten=nu, baender_oben=no)


def _profil_ecken(PF, ecken, fanteil, min_fotos, zuordnung):
    """Silhouetten-Kantenprofile (dach_punkte.json 'wandecken_profil': je Kante [[z, x, y, fotos, rest], ...]) den Ecken der Massliste zuordnen (Median xy der Kante,
    <= zuordnung m). Kantenpunkte mit < fanteil x Median-Fotozahl verworfen (wie absatz_aus_profil). -> {ecke_k: (z, P, fotos, rest)}."""
    E = np.asarray(ecken, float); aus = {}
    for pr in PF.get("wandecken_profil") or []:
        if not pr: continue
        X = np.asarray(pr, float); mf = float(np.median(X[:, 3])); X = X[X[:, 3] >= max(min_fotos, fanteil * mf)]
        if len(X) == 0: continue
        d_ = np.linalg.norm(E - np.median(X[:, 1:3], 0), axis=1); k = int(np.argmin(d_))
        if d_[k] <= zuordnung and k not in aus: aus[k] = (X[:, 0], X[:, 1:3], X[:, 3], X[:, 4])
    return aus


def _sweep_modi(WLJ, f):
    """Hoehenband-Modi (z, w) der eigenen Sweep-Kanten der Wand f aus wandlage_fotokanten.json: 'anzug.modi' (gueltige Baender), sonst beleg.modi mit gueltig."""
    for w in (WLJ or {}).get("waende") or []:
        if w.get("fassade") != f: continue
        m = (w.get("anzug") or {}).get("modi")
        if m: return np.asarray(m, float)
        m = [[0.5 * (x["z0"] + x["z1"]), x["modus"]] for x in (w.get("beleg") or {}).get("modi") or [] if x.get("gueltig")]
        return np.asarray(m, float) if m else None
    return None


def wand_entscheid(sil, sw, schwelle, sig_k=ABSATZ_SIGNIFIKANZ):
    """Entscheidung je Wand und Bruchstelle aus Silhouette sil (dict r, sigma) und Sweep sw (stufe_1d). -> (status, grund).
    status: 'gestuft' | 'anzug' | 'strittig' | 'lotrecht'."""
    def sigf(x): return x is not None and x["r"] < 0 and abs(x["r"]) >= max(schwelle, sig_k * x["sigma"])
    if sil is None or sw is None:
        return "strittig", (f"nur eine Quelle messbar (Silhouette {'ja' if sil else 'nein'}, Sweep {'ja' if sw else 'nein'})"
                            + (f": Silhouette {sil['r']:+.3f}+-{sil['sigma']:.3f}" if sil else "") + (f": Sweep {sw['r']:+.3f}+-{sw['sigma']:.3f}" if sw else ""))
    a_, b_ = sigf(sil), sigf(sw); sd = float(np.hypot(sil["sigma"], sw["sigma"])); d = abs(sil["r"] - sw["r"])
    txt = (f"Silhouette {sil['r']:+.3f}+-{sil['sigma']:.3f} (roh {sil.get('r_roh', sil['r']):+.3f}), Sweep {sw['r']:+.3f}+-{sw['sigma']:.3f} (roh {sw.get('r_roh', sw['r']):+.3f}, "
           f"Anzug c_z {sw.get('anzug_c_z')}), Differenz {d:.3f} (Grenze {sig_k * sd:.3f}), Schwelle {schwelle:.3f}")
    roh = [dict(r=x.get("r_roh", x["r"]), sigma=x["sigma"]) for x in (sil, sw)]
    if not a_ and not b_ and all(sigf(x) for x in roh): return "anzug", "roh springen beide, nach Abzug des Anzugs der Wand keine Stufe: " + txt
    if not a_ and not b_: return "lotrecht", "keine Quelle zeigt einen Ruecksprung: " + txt
    if a_ != b_: return "strittig", ("nur Silhouette" if a_ else "nur Sweep") + " zeigt einen Ruecksprung: " + txt
    if d > sig_k * sd: return "strittig", "beide springen, aber uneinig: " + txt
    return "gestuft", "Silhouette und Sweep einig (nach Abzug des Anzugs): " + txt


# ---------------------------------------------------------------- Wandlage aus Eck-Silhouetten (18.12.2026, P0-C, Entscheid Hauptsitzung)
# Befund: Turmecken der Kette 0,15-0,34 m (unten) bzw. bis 0,55 m (ueber dem Gesims) im Himmel; Eck-Tangenten aller Fotos laufen je Band durch EINEN Punkt
# (scharfe Ecke, Seitenreste +-2 cm, Doku/projekt/kanten-messen/eckumriss_f00f03_1218.md). Die Wand ist die GERADE DURCH IHRE BEIDEN EckPUNKTE (Lage + Drehung).
# Ein Band wird NUR gesetzt, wenn
#   (a) beide Ecken der Wand im Band einen Eckpunkt haben (>= ECKWAND_MIN_SEITE Tangenten je Umriss-Seite, Rest-MAD <= ECKWAND_REST_MAX, sd entlang n <= ECKWAND_SD_MAX),
#   (b) DREHUNG: die Drehung der Foto-Geraden gegen den Fassadenrahmen gilt nur, wenn die Flaechen-Fotokanten sie UNABHAENGIG gleich zeigen (Sweep ebenen.json
#       neigung b_u, sonst Gerade des Grundkoerpers aus Fotokanten wand_linie b; |Foto - Flaeche| <= hypot(sd_Foto, sd_Flaeche)). Dann Wand = Gerade durch beide
#       Punkte. Sonst feste Rahmennormale und die beiden Lagen muessen einig sein (|c1 - c2| / 2 <= Rest-MAD) - wie am 18.12. vormittags.
#   (c) |Versatz| <= ABSATZ_MAX_VERSATZ (Wandmitte). Sonst bleibt die Sweep-Lage (Bestand) + Fotoauftrag.
# 18.12. nachmittags (Folgeauftrag): die Drehung von f03 (~1 bis 1,5 Grad) ist seit 29.11. bekannt (Doku versucht_aelter.md, test_linien_gedrehte_wand); die
# Anbauteile folgen einer gedrehten GEBAUTEN Wand ueber Sonden (bauteile.wand_rahmen_gebaut/wand_gerade_aus_sonden: Linien/Gesims, fassaden_kette
# koerper_flaeche_neigung: Relief, bauteile.wand_lokal: Fenster). turm_vektor (30.11., V3-Rezept) baute die Waende aber mit der festen Normalen des
# Fassadenrahmens und einem skalaren w aus wandlage_fotokanten - darum war die Drehung im Turmkoerper verloren. Jetzt traegt die Massliste je Wand n (gedreht) + c.
# Band 'oben': Drehung des unteren Bandes derselben Wand; beide oberen Ecken gut -> Lage aus beiden (einig), nur EINE gut -> Lage aus dieser Ecke als ANNAHME,
# nur wenn der Sweep je Hoehenband (absatz_je_wand 'sweep' r_roh) nicht widerspricht (eckwand_absatz). Absatz ab der Grenze z (Stufen-Anpassung an delta(z)).
ECKWAND_DATEI = "eck_silhouette.json"
ECKWAND_MIN_SEITE = 3        # Tangenten je Umriss-Seite (Formfamilie >= 3 Fotos je Blickseite)
ECKWAND_REST_MAX = 0.12      # m: Rest-MAD der Tangenten am Eckpunkt; Schwabentor 18.12. untere Baender 0,03-0,07 (Median 0,057), 2 x Median ~ 0,12
ECKWAND_SD_MAX = 0.05        # m: Standardfehler des Eckpunkts entlang der Wandnormalen (Bootstrap ueber Tangenten)


def _dreh(v, g):
    a = math.radians(g); return np.array([math.cos(a) * v[0] - math.sin(a) * v[1], math.sin(a) * v[0] + math.cos(a) * v[1]])


def flaeche_drehung(W, EB_E, GK):
    """Drehung je Wand gegen den Fassadenrahmen (Grad, CCW, Rahmen d = n um +90 Grad) aus den FLAECHEN-Fotokanten, unabhaengig von den Eck-Silhouetten:
    Sweep (ebenen.json neigung b_u, w = a + b_u u) vor Grundkoerper aus Fotokanten (audit/grundkoerper_fotokanten.json wand_linie b, richtung_belegt).
    Wand-Richtung = d + b n -> Winkel = -atan(b) (d x n = -1). -> {fassade: dict(grad, sd, quelle, alle)}."""
    GKW = {w.get("fassade"): w for w in (GK or {}).get("waende") or []}; aus = {}
    for w in W:
        f = w.get("fassade"); e = (EB_E or {}).get(w.get("id")) or {}; al = {}
        b = (e.get("neigung") or {}).get("b_u")
        if b is not None: al["sweep"] = dict(grad=round(-math.degrees(math.atan(float(b))), 3), sd=0.0, quelle="Sweep ebenen.json neigung b_u (fassade_tiefe RANSAC)")
        L = (GKW.get(f) or {}).get("linie") or {}
        if L.get("b") is not None and L.get("richtung_belegt"):
            al["grundkoerper"] = dict(grad=round(-math.degrees(math.atan(float(L["b"]))), 3), sd=round(math.degrees(float(L.get("sigma_b") or 0.0)), 3),
                                      quelle="Grundkoerper aus Fotokanten wand_linie b (grundkoerper_fotokanten.json)")
        if al: aus[f] = dict(al.get("sweep") or al["grundkoerper"], alle=al)
    return aus


def _ecke_gut(e, band, n):
    """Eckpunkt einer Ecke im Band, falls er die Guete-Regel besteht -> (P, sd_n, grund)."""
    b = ((e or {}).get("baender") or {}).get(band) or {}; P = b.get("foto")
    if not P: return None, None, "kein Eckpunkt im Band"
    sdn = float(np.hypot(P["sd"][0] * n[0], P["sd"][1] * n[1]))
    if min(P.get("n_plus") or 0, P.get("n_minus") or 0) < ECKWAND_MIN_SEITE: return None, sdn, f"Tangenten je Seite {P.get('n_plus')}/{P.get('n_minus')} < {ECKWAND_MIN_SEITE}"
    if P["rest_mad"] > ECKWAND_REST_MAX: return None, sdn, f"Rest-MAD {P['rest_mad']:.3f} > {ECKWAND_REST_MAX}"
    if sdn > ECKWAND_SD_MAX: return None, sdn, f"sd entlang n {sdn:.3f} > {ECKWAND_SD_MAX}"
    return dict(P, z0=b.get("z0"), z1=b.get("z1")), sdn, None


ECKSTUFE_SCHALTER = "RCPARK_ECKSTUFE"   # 0 = aus (Vergleich); Standard an (18.12. Turmoberteil-Ruecksprung)


def _eckwand_stufe(zu, kk2, n0):
    """ABSATZ ALS STUFE JE ECKE (18.12.2026, turmoberteil-ruecksprung-1218): r_k = n . (Eckpunkt oben - Eckpunkt unten) DERSELBEN Ecke (Foto-Tangenten,
    beide Baender gut). Eine gemeinsame Wanddrehung/Lagefehler des Schaftes kuerzt sich heraus - darum geht es dort, wo die ABSOLUTE obere Wandlage beider
    Ecken uneinig ist (f03: 1,5 Grad Drehung -> 'Ecken uneinig 0,125 m', die Stufe selbst 0,11/0,13 einig). Gate: beide Ecken, |r1-r2|/2 <= Rest-MAD, |r| >=
    ABSATZ_SIGNIFIKANZ x Streuung. -> (dict | None, Grund). r < 0 = Oberteil weiter innen; gilt relativ zur Schaftwand wie gebaut."""
    r, sd, rest, grund, pz = [], [], [], [], []
    for kk in kk2:
        Pu, su, gu = _ecke_gut(zu.get(kk), "unten", n0); Po, so, go = _ecke_gut(zu.get(kk), "oben", n0)
        if Pu is None or Po is None: grund.append(f"Ecke {kk}: unten {gu or 'ok'} / oben {go or 'ok'}"); continue
        r.append(float(np.asarray(n0, float) @ (np.array([Po["x"], Po["y"]]) - np.array([Pu["x"], Pu["y"]]))))
        sd.append(math.hypot(su, so)); rest.append(max(Pu["rest_mad"], Po["rest_mad"])); pz.append((Po, Pu))
    if len(r) < 2: return None, "Stufe: " + ("; ".join(grund) or "zu wenige Ecken")
    half = 0.5 * abs(r[0] - r[1]); streu = max(rest)
    if half > streu: return None, f"Stufe: Ecken uneinig {r[0]:+.3f}/{r[1]:+.3f} (|r1-r2|/2 {half:.3f} > Streuung {streu:.3f})"
    m = 0.5 * (r[0] + r[1]); sg = max(0.5 * math.hypot(sd[0], sd[1]), half)
    if abs(m) < ABSATZ_SIGNIFIKANZ * sg: return None, f"Stufe {m:+.3f} unter {ABSATZ_SIGNIFIKANZ} x {sg:.3f} (nicht von 0 unterscheidbar)"
    Po = pz[0][0]
    return dict(ruecksprung_m=round(m, 3), je_ecke=[round(x, 3) for x in r], sigma=round(sg, 3), streuung_m=round(streu, 3), ecken=list(kk2), z0=Po.get("z0"), z1=Po.get("z1"),
                fotos_min=min(int(p[0]["linien"]) for p in pz)), None


def eckwand_baender(T, EK, FD=None):
    """Entscheid je Wand und Band aus audit/eck_silhouette.json (EK). T = Massliste mit waende (n, c), umlauf, ecken (Sweep-Ebenen); FD = flaeche_drehung.
    -> dict(waende {f: {unten: {n, c, drehung_grad, versatz_m, ...} | None, unten_grund, oben: ... | None, oben_grund, z_grenze}}, quelle, regel)."""
    E = np.asarray(T.get("ecken") or [], float); um = T.get("umlauf") or []; WB = {w.get("fassade"): w for w in T.get("waende") or []}; FD = FD or {}
    EKe = [e for e in EK.get("ecken") or [] if e.get("ecke")]; zu = {}
    for k, c in enumerate(E):
        d_ = [float(np.linalg.norm(np.asarray(e["ecke"], float)[:2] - c)) for e in EKe]
        if d_ and min(d_) <= ABSATZ_ZUORDNUNG: zu[k] = EKe[int(np.argmin(d_))]
    erg = dict(quelle="tools/eck_silhouette.py --turm (Eckpunkte aus Foto-Tangenten je Hoehenband) -> tools/turm_vektor.py eckwand_baender", waende={},
               regel=f"je Ecke >= {ECKWAND_MIN_SEITE} Tangenten je Seite, Rest-MAD <= {ECKWAND_REST_MAX}, sd_n <= {ECKWAND_SD_MAX}; Drehung nur, wenn Foto-Ecken und "
                     "Flaechen-Fotokanten (Sweep/Grundkoerper) einig (<= hypot sd), sonst Rahmennormale + beide Lagen einig (|c1-c2|/2 <= Rest-MAD)")
    for k, f in enumerate(um):
        w = WB.get(f) or {}
        if w.get("n") is None or w.get("c") is None: continue
        n0 = np.asarray(w.get("n_rahmen") or w["n"], float)[:2]; n0 = n0 / np.linalg.norm(n0); d0 = np.array([-n0[1], n0[0]]); c0 = float(w["c"])
        ein = {}; kk2 = ((k - 1) % len(E), k)
        zs = [float((zu[kk].get("stufe") or {}).get("z")) for kk in kk2 if kk in zu and (zu[kk].get("stufe") or {}).get("z") is not None]
        zt = EK.get("z_grenze")                                               # eine umlaufende Grenze (eck_silhouette: Ecken mit Sprung, einig)
        ein["z_grenze"] = round(float(zt), 2) if zt is not None else (round(float(np.mean(zs)), 2) if len(zs) == 2 else None); ein["z_grenze_je_ecke"] = zs
        fl = FD.get(f); ein["flaeche_drehung"] = fl
        if os.environ.get("RCPARK_ECKWAND_DREHUNG", "0") != "1": fl = None; ein["drehung_aus"] = "Schalter RCPARK_ECKWAND_DREHUNG nicht 1 (18.12.: Bau mit gedrehten Waenden lief in decompose() ueber 11 GB - erst Ursache klaeren)"
        n_u = None
        for band in ("unten", "oben"):
            gut = []; grund = []
            for kk in kk2:
                P, sdn, g = _ecke_gut(zu.get(kk), band, n0)
                if P is None: grund.append(f"Ecke {kk}: {g}")
                else: gut.append((kk, P, sdn))
            res = None
            if len(gut) == 2:
                (_, P1, s1), (_, P2, s2) = gut; A_ = np.array([P1["x"], P1["y"]]); B_ = np.array([P2["x"], P2["y"]]); v = B_ - A_; L = float(np.linalg.norm(v))
                v = v * (1.0 if v @ d0 >= 0 else -1.0); ga = math.degrees(math.atan2(d0[0] * v[1] - d0[1] * v[0], float(v @ d0))); sda = math.degrees(math.hypot(s1, s2) / max(L, 1e-6))
                streu = max(P1["rest_mad"], P2["rest_mad"])
                if band == "oben" and n_u is not None: g_use, dq = ein["unten"]["drehung_grad"], "Drehung des unteren Bandes"
                elif fl is not None and abs(ga - fl["grad"]) <= math.hypot(sda, fl.get("sd") or 0.0): g_use, dq = ga, f"Foto {ga:+.2f}+-{sda:.2f} Grad, {fl['quelle']} {fl['grad']:+.2f} - einig"
                else:
                    g_use = 0.0; dq = ("keine Flaechen-Drehung" if fl is None else f"Foto {ga:+.2f}+-{sda:.2f} Grad gegen {fl['quelle']} {fl['grad']:+.2f} uneinig") + " - Rahmennormale"
                n_ = _dreh(n0, g_use); c1, c2 = float(n_ @ A_), float(n_ @ B_); rest = 0.5 * abs(c1 - c2)
                if rest > streu: grund.append(f"Ecken uneinig: |c1-c2|/2 {rest:.3f} > Streuung {streu:.3f} ({dq})")
                else: res = dict(n=[round(float(x), 6) for x in n_], c=round(0.5 * (c1 + c2), 4), drehung_grad=round(g_use, 3), drehung_foto_grad=round(ga, 3),
                                 drehung_foto_sd=round(sda, 3), drehung_quelle=dq, rest_m=round(rest, 3), streuung_m=round(streu, 3), c_je_ecke=[round(c1, 4), round(c2, 4)],
                                 ecken=[kk for kk, _, _ in gut], z0=P1["z0"], z1=P1["z1"], fotos_min=min(int(P1["linien"]), int(P2["linien"])), annahme=None)
            elif len(gut) == 1 and band == "oben" and n_u is not None:
                kk, P1, s1 = gut[0]; A_ = np.array([P1["x"], P1["y"]]); n_ = n_u
                res = dict(n=[round(float(x), 6) for x in n_], c=round(float(n_ @ A_), 4), drehung_grad=ein["unten"]["drehung_grad"], drehung_quelle="Drehung des unteren Bandes",
                           rest_m=None, streuung_m=round(float(P1["rest_mad"]), 3), c_je_ecke=[round(float(n_ @ A_), 4)], ecken=[kk], z0=P1["z0"], z1=P1["z1"], fotos_min=int(P1["linien"]),
                           annahme=f"ANNAHME: obere Wandlage aus EINER Ecke ({kk}) + Drehung des unteren Bandes ({'; '.join(grund)}); Gegenprobe Sweep je Hoehenband in eckwand_absatz")
            if res is not None:
                nn = np.asarray(res["n"], float); M_ = None
                if band == "unten":
                    pm = (np.asarray(E[kk2[0]]) + np.asarray(E[kk2[1]])) / 2.0                   # Wandmitte der alten Ecken
                    res["versatz_m"] = round(float(res["c"] - nn @ pm), 3)                     # Abstand alte Wandmitte -> neue Ebene (+ = nach aussen)
                    if abs(res["versatz_m"]) > ABSATZ_MAX_VERSATZ: grund.append(f"Versatz {res['versatz_m']:+.2f} m > {ABSATZ_MAX_VERSATZ}"); res = None
            if res is None: ein[band] = None; ein[band + "_grund"] = "; ".join(grund) or "nicht bestimmt"
            else:
                ein[band] = res
                if band == "unten": n_u = np.asarray(res["n"], float)
        if ein.get("oben") is None and os.environ.get(ECKSTUFE_SCHALTER, "1") != "0":
            st, gst = _eckwand_stufe(zu, kk2, n0)
            if st is not None: ein["stufe"] = st
            else: ein["stufe_grund"] = gst
        erg["waende"][f] = ein
    return erg


def eckwand_absatz(T, AB):
    """Absatz je Wand aus dem Band 'oben' der Eck-Silhouetten (eckwand_baender) in die Absatz-Struktur von absatz_je_wand einsetzen (Vorrang vor der
    Silhouette+Sweep-Bewertung, Entscheid 18.12.). Ruecksprung r = c_oben - c der Wand (gleiche Normale = Drehung des unteren Bandes). Oberes Band aus EINER Ecke
    (ANNAHME) nur, wenn der Sweep je Hoehenband derselben Wand (absatz_je_wand bewertung 'sweep' r_roh) nicht widerspricht. -> neues AB."""
    EW = (T.get("eckwand") or {}).get("waende") or {}; WB = {w.get("fassade"): w for w in T.get("waende") or []}
    BW = {b.get("fassade"): b for b in (AB or {}).get("bewertung") or []}
    z_kopf = (T.get("wandkopf") or {}).get("z"); neu = {}
    for f, b in EW.items():
        o_ = b.get("oben"); w = WB.get(f); st = b.get("stufe")
        if not o_ and st and w and b.get("z_grenze") is not None:                       # Absatz als Stufe je Ecke (drehungsfrei), s. _eckwand_stufe
            zb = float(b["z_grenze"])
            if z_kopf is not None and zb >= float(z_kopf) - 0.5: b["stufe_grund"] = f"Grenze {zb:.2f} nicht unter dem Wandkopf"; continue
            if abs(st["ruecksprung_m"]) >= 0.5 * _druck_min():
                neu[f] = dict(z=round(zb, 3), ruecksprung_m=st["ruecksprung_m"], wert_aus="eck_silhouette_stufe", je_ecke=st["je_ecke"], fotos=st["fotos_min"], annahme=None,
                              gegenprobe=None, quelle="Stufe oben - unten je Ecke (Foto-Tangenten eck_silhouette), oben z %.1f-%.1f" % (st["z0"], st["z1"]))
            continue
        if not o_ or not w or b.get("z_grenze") is None: continue
        nw = np.asarray(w["n"], float)[:2]; nw = nw / np.linalg.norm(nw)
        if float(np.asarray(o_["n"], float) @ nw) < math.cos(math.radians(0.05)): b["oben"] = None; b["oben_grund"] = "obere Normale weicht von der Wand ab (unteres Band nicht gesetzt, oben gedreht)"; continue
        zb = float(b["z_grenze"])
        if z_kopf is not None and zb >= float(z_kopf) - 0.5: b["oben"] = None; b["oben_grund"] = f"Grenze {zb:.2f} nicht unter dem Wandkopf"; continue
        r = float(o_["c"]) - float(w["c"])
        if o_.get("annahme"):
            sw = (BW.get(f) or {}).get("sweep")
            if sw and sw.get("r_roh") is not None:
                gr = ABSATZ_SIGNIFIKANZ * math.hypot(float(sw.get("sigma") or 0.0), float(o_["streuung_m"]))
                o_["gegenprobe_sweep"] = f"Sweep je Hoehenband r_roh {float(sw['r_roh']):+.3f}+-{float(sw.get('sigma') or 0):.3f} gegen Ecke {r:+.3f} (Grenze {gr:.3f})"
                if abs(r - float(sw["r_roh"])) > gr: b["oben"] = None; b["oben_grund"] = "Sweep widerspricht: " + o_["gegenprobe_sweep"]; continue
            else: o_["gegenprobe_sweep"] = "Sweep je Hoehenband nicht messbar (kein Widerspruch, keine Stuetze)"
        if abs(r) < 0.5 * _druck_min(): continue                               # kleiner als ein halbes Druckmass: keine Stufe (lotrecht)
        neu[f] = dict(z=round(zb, 3), ruecksprung_m=round(r, 3), wert_aus="eck_silhouette", je_ecke=[round(float(x) - float(w["c"]), 3) for x in o_["c_je_ecke"]],
                      fotos=o_["fotos_min"], annahme=o_.get("annahme"), gegenprobe=o_.get("gegenprobe_sweep"),
                      quelle="Eckpunkte Foto-Tangenten (eck_silhouette) oben z %.1f-%.1f" % (o_["z0"], o_["z1"]))
    if not neu: return AB
    AB = dict(AB or {}); AB.setdefault("bewertung", []); waende = dict(AB.get("waende") or {}) if AB.get("gueltig") else {}
    waende.update(neu)
    O_ = ecken_mit_absatz(T, {f: v["ruecksprung_m"] for f, v in waende.items()})
    if O_ is None: AB["grund_eckwand"] = "obere Ecken nicht bestimmbar"; return AB
    fl = 0.5 * float(np.sum(O_[:, 0] * np.roll(O_[:, 1], -1) - np.roll(O_[:, 0], -1) * O_[:, 1])); L = np.linalg.norm(O_ - np.roll(O_, 1, 0), axis=1)
    if fl <= 0 or L.min() < 1.0: AB["grund_eckwand"] = f"oberer Umriss ungueltig (Flaeche {fl:.1f}, kuerzeste Wand {L.min():.2f} m)"; return AB
    zs = [v["z"] for v in waende.values()]; nf = min(int(v.get("fotos") or 0) for v in waende.values())
    AB.update(gueltig=True, je_wand=True, grund=None, waende=waende, z=round(min(zs), 3), z_oben=round(max(zs), 3), ecken_oben=[[round(float(x), 4) for x in p] for p in O_],
              grundflaeche_oben_m2=round(fl, 2), gestalt_quelle=GQ.messung("eck_silhouette", n_fotos=nf, teil="absatz", z=round(min(zs), 3)),
              annahmen=[v["annahme"] for v in neu.values() if v.get("annahme")],
              quelle=(AB.get("quelle") or "") + " | Vorrang 18.12.: Absatz aus Eck-Silhouetten (tools/eck_silhouette.py) fuer " + ", ".join(sorted(neu)))
    return AB


ECKWAND_QUELLE = "tools/turm_vektor.py eckwand"


def eckwand_korrekturen(KK, T):
    """schleife_korrekturen: eigene 'wandversatz'-Eintraege (ek_<f>) neu setzen fuer Waende, deren Ebene aus den Eck-Silhouetten kommt (w_quelle eck_silhouette);
    der Sweep-Eintrag derselben Fassade (wl_<f>) wird dafuer angenommen=false (ersetzt_durch), damit alle Leser (Fenster, Relief, Ortsteine, Uhr: min ueber
    gueltige Eintraege) dieselbe Wand sehen. w_soll = Lage der (ggf. gedrehten) Wand auf der Rahmennormalen durch o (Leser rechnen im Rahmen; die Drehung
    holen sie sich per Sonde an der gebauten Wand). Idempotent: alte eigene Eintraege raus, von uns abgeschaltete wl_ wieder an. -> (liste, [fassaden])."""
    aus = []
    for K in KK:
        if K.get("quelle") == ECKWAND_QUELLE: continue
        if str(K.get("ersetzt_durch", "")).startswith("ek_"):
            K = dict(K); K.pop("ersetzt_durch"); K["angenommen"] = True
        aus.append(K)
    gesetzt = []
    for w in (T or {}).get("waende") or []:
        if w.get("w_quelle") != "eck_silhouette": continue
        f = w["fassade"]; alt = [K for K in aus if K.get("art") == "wandversatz" and K.get("fassade") == f and K.get("angenommen") is not False]
        for K in alt: K["angenommen"] = False; K["ersetzt_durch"] = f"ek_{f}"
        vorlage = dict(alt[0]) if alt else {}
        nr = np.asarray(w.get("n_rahmen") or w["n"], float)[:2]; nr = nr / np.linalg.norm(nr); na = np.asarray(w["n"], float)[:2]; o = np.asarray(w["o"], float)[:2]
        ws = float((float(w["c"]) - na @ o) / (na @ nr))
        e = dict(vorlage, id=f"ek_{f}", art="wandversatz", fassade=f, o=w["o"], n=[float(x) for x in nr], d=vorlage.get("d", [float(-nr[1]), float(nr[0])]), w_soll=round(ws, 4),
                 drehung_grad=w.get("drehung_grad", 0.0), angenommen=True, im_grundkoerper=True, quelle=ECKWAND_QUELLE, zeit=time.strftime("%Y-%m-%d %H:%M"),
                 grund=f"Wandebene {f} aus den Eckpunkten der Foto-Silhouetten (beide Wandenden) w {ws:+.3f} (Drehung {w.get('drehung_grad', 0.0):+.2f} Grad) statt Sweep {w.get('w_sweep')}")
        e.pop("ersetzt_durch", None); aus.append(e); gesetzt.append(f)
    return aus, gesetzt


def absatz_je_wand(T, PF, LJ, WLJ, z_kopf=None):
    """ABSATZ JE WAND (Kopfkommentar oben). T = Massliste (ecken, umlauf, waende mit n/c/w), PF = dach_punkte.json, LJ = linien_auto.json, WLJ =
    wandlage_fotokanten.json. -> dict(gueltig, je_wand=True, z (tiefste Bruchstelle), z_oben (hoechste), ecken_oben (alle Stufen aktiv), waende {f: dict(z,
    ruecksprung_m, ...)} nur gestufte, bewertung [je Wand: status, grund, gesims, silhouette, sweep, ...], gestalt_quelle, quelle, grund)."""
    import dach_punkte as DPK, wandlage_fotokanten as WL
    E = np.asarray(T.get("ecken") or [], float); um = T.get("umlauf") or []; WB = {w.get("fassade"): w for w in T.get("waende") or []}
    erg = dict(gueltig=False, je_wand=True, bewertung=[], waende={}, quelle="tools/turm_vektor.py absatz_je_wand: Bruchstelle = Gesims-Oberkante je Wand (linien_auto), "
               "Stufe nur bei Einigkeit Silhouette (dach_punkte.wandecken_profil) + Kanten-Sweep (wandlage_fotokanten Hoehenband-Modi), Anzug geprueft")
    if len(E) < 3 or len(um) != len(E): erg["grund"] = "keine Ecken/kein Umlauf in der Massliste"; return erg
    rest_alle = [q[4] for pr in PF.get("wandecken_profil") or [] for q in pr]
    schwelle = round(max(DPK.ABSATZ_MIN_STUFE, 3.0 * float(np.median(rest_alle))) if rest_alle else DPK.ABSATZ_MIN_STUFE, 3)
    erg["schwelle_m"] = schwelle
    KP = _profil_ecken(PF, E, DPK.ABSATZ_FOTO_ANTEIL, DPK.MIN_FOTOS, ABSATZ_ZUORDNUNG)
    z_ref = (PF.get("absatz") or {}).get("z")
    for k, f in enumerate(um):
        w = WB.get(f) or {}; ein = dict(fassade=f)
        if w.get("n") is None or w.get("c") is None: ein.update(status="lotrecht", grund="Wand ohne Ebene"); erg["bewertung"].append(ein); continue
        n = np.asarray(w["n"], float)[:2]; n = n / np.linalg.norm(n); G = gesims_kanten(LJ, f); SM = _sweep_modi(WLJ, f)
        # nur Bericht: wo die Silhouette dieser Wandecken ihre EIGENE Bruchstelle sieht (dach_punkte._stufe_ecke ueber das ganze Profil, entlang der Wandnormalen) -
        # liegt sie deutlich ueber der Gesims-Oberkante, ist der Kantenversatz kein Wandruecksprung am Gesims (anderes Bauteil: Eckquader/Ortsteine/Fase)
        eb = []
        for kk in ((k - 1) % len(E), k):
            if kk in KP:
                z_, P_, _, _ = KP[kk]; a_ = P_ @ n
                s_ = DPK._stufe_ecke([dict(z=float(a), P=[float(b), 0.0]) for a, b in zip(z_, a_)])
                eb.append(None if s_ is None else dict(z=round(float(s_["z"]), 2), r=round(float(s_["oben"][0] - s_["unten"][0]), 3)))
        ein["silhouette_eigene_bruchstelle"] = eb
        if not G: ein.update(status="strittig", grund="keine Gesimskante dieser Wand aus Fotokanten (linien_auto) - Bruchstelle nicht gebunden, Wand lotrecht"); erg["bewertung"].append(ein); continue
        kand = []
        for g in G:
            je = []
            for kk in ((k - 1) % len(E), k):
                if kk not in KP: je.append(None); continue
                z_, P_, fo_, _ = KP[kk]; s_ = stufe_1d(z_, P_ @ n, g["z0"], g["z1"], DPK.ABSATZ_FENSTER, DPK.ABSATZ_DZ, DPK.ABSATZ_MIN_BAENDER, WL.ANZUG_MAX)
                if s_: s_["fotos_min"] = int(fo_[(z_ >= g["z0"] - DPK.ABSATZ_FENSTER) & (z_ <= g["z1"] + DPK.ABSATZ_FENSTER)].min())
                je.append(s_)
            g_ = [x for x in je if x]
            if len(g_) == 2:
                r1, r2 = g_[0]["r"], g_[1]["r"]
                sil = dict(r=round(0.5 * (r1 + r2), 3), r_roh=round(0.5 * (g_[0]["r_roh"] + g_[1]["r_roh"]), 3),
                           sigma=round(float(np.sqrt((g_[0]["sigma"] ** 2 + g_[1]["sigma"] ** 2) / 4 + (0.5 * (r1 - r2)) ** 2)), 3),
                           je_ecke=[r1, r2], fotos_min=min(x["fotos_min"] for x in g_))
            elif len(g_) == 1: sil = dict(r=g_[0]["r"], r_roh=g_[0]["r_roh"], sigma=g_[0]["sigma"], je_ecke=[x and x["r"] for x in je], fotos_min=g_[0]["fotos_min"], nur_eine_ecke=True)
            else: sil = None
            sw = None
            if SM is not None and len(SM) >= 2 * ABSATZ_SWEEP_MIN_BAENDER:
                h = float(np.median(np.diff(np.sort(SM[:, 0])))); fe = max(DPK.ABSATZ_FENSTER, ABSATZ_SWEEP_MIN_BAENDER * h)
                sw = stufe_1d(SM[:, 0], SM[:, 1], g["z0"], g["z1"], fe, h, ABSATZ_SWEEP_MIN_BAENDER, WL.ANZUG_MAX)
            st, gr = wand_entscheid(sil, sw, schwelle)
            kand.append(dict(gesims=g, silhouette=sil, silhouette_je_ecke=je, sweep=sw, status=st, grund=gr))
        ge = [x for x in kand if x["status"] == "gestuft"]
        wahl = min(ge, key=lambda x: x["silhouette"]["r"]) if ge else min(kand, key=lambda x: abs(x["gesims"]["z1"] - z_ref) if z_ref is not None else -x["gesims"]["z1"])
        ein.update(wahl); ein["kandidaten"] = len(kand)
        if wahl["status"] == "gestuft":
            sil, sw = wahl["silhouette"], wahl["sweep"]; quelle_r = "Silhouette" if sil["sigma"] <= sw["sigma"] else "Sweep"
            r = sil["r"] if quelle_r == "Silhouette" else sw["r"]; zb = float(wahl["gesims"]["z1"])
            if abs(r) > ABSATZ_MAX_VERSATZ: ein.update(status="strittig", grund=f"Ruecksprung {r:+.2f} m > {ABSATZ_MAX_VERSATZ} (Fehlzuordnung)")
            elif z_kopf is not None and zb >= float(z_kopf) - 0.5: ein.update(status="lotrecht", grund=f"Gesims-Oberkante {zb:.2f} nicht unter dem Wandkopf {float(z_kopf):.2f}")
            else:
                erg["waende"][f] = dict(z=round(zb, 3), ruecksprung_m=round(r, 3), wert_aus=quelle_r, je_ecke=sil.get("je_ecke"), sweep_m=sw["r"], silhouette_m=sil["r"],
                                        fotos=sil.get("fotos_min"), gesims=wahl["gesims"]["quelle"])
        erg["bewertung"].append(ein)
    if not erg["waende"]:
        erg["grund"] = "keine Wand gestuft: " + "; ".join(f"{b['fassade']} {b['status']}" for b in erg["bewertung"]); return erg
    O_ = ecken_mit_absatz(T, {f: v["ruecksprung_m"] for f, v in erg["waende"].items()})
    if O_ is None: erg["grund"] = "obere Ecken nicht bestimmbar (Waende parallel)"; return erg
    fl = 0.5 * float(np.sum(O_[:, 0] * np.roll(O_[:, 1], -1) - np.roll(O_[:, 0], -1) * O_[:, 1])); L = np.linalg.norm(O_ - np.roll(O_, 1, 0), axis=1)
    if fl <= 0 or L.min() < 1.0: erg["grund"] = f"oberer Umriss ungueltig (Flaeche {fl:.1f}, kuerzeste Wand {L.min():.2f} m)"; erg["waende"] = {}; return erg
    zs = [v["z"] for v in erg["waende"].values()]; nf = min(int(v.get("fotos") or 0) for v in erg["waende"].values())
    erg.update(gueltig=True, grund=None, z=round(min(zs), 3), z_oben=round(max(zs), 3), ecken_oben=[[round(float(x), 4) for x in p] for p in O_], grundflaeche_oben_m2=round(fl, 2),
               gestalt_quelle=GQ.messung("dach_punkte", n_fotos=nf, teil="absatz", z=round(min(zs), 3)))
    return erg


def ecken_mit_absatz(T, rueck):
    """Umriss mit je Wand verschobener Ebene (n.p = c + rueck[f]) - Ecke k = Schnitt Wand k / Wand k+1 wie massliste. -> (n,2) oder None."""
    WB = {w.get("fassade"): w for w in T.get("waende") or []}; um = T.get("umlauf") or []; L = []
    for f in um:
        w = WB.get(f)
        if not w or w.get("n") is None or w.get("c") is None: return None
        n = np.asarray(w["n"], float)[:2]; L.append(dict(n=n.tolist(), c=float(w["c"]) + float(rueck.get(f, 0.0)) * float(np.linalg.norm(n))))
    P = [_schnitt(a, b) for a, b in zip(L, L[1:] + L[:1])]
    return None if any(p is None for p in P) else np.asarray(P, float)


def ecken_bei(T, z):
    """Wandumriss des Turms auf Hoehe z: obere Ecken ueber dem Absatz, sonst die Ebenenschnitt-Ecken. Absatz je Wand (ABW109): nur die Waende, deren eigene
    Bruchstelle unter z liegt, sind verschoben."""
    AB = T.get("absatz") or {}
    if AB.get("gueltig") and AB.get("je_wand"):
        akt = {f: v["ruecksprung_m"] for f, v in (AB.get("waende") or {}).items() if float(z) > float(v["z"])}
        if not akt: return T["ecken"]
        P = ecken_mit_absatz(T, akt)
        return T["ecken"] if P is None else [[round(float(x), 4) for x in p] for p in P]
    return AB["ecken_oben"] if AB.get("gueltig") and float(z) > float(AB["z"]) else T["ecken"]


def abschnitt_korrekturen(T):
    """Korrekturen art 'wandversatz_abschnitt' (je Wand mit Ruecksprung, z vom Absatz bis zum Wandkopf) fuer bauteile.wandversatz_fassade MIT Hoehe (Ortsteine je Stein,
    Umgang): Ebene = Wandlage w (wie 'wandversatz' wl_) + Ruecksprung. Abfragen ohne Hoehe (Fenster, Messflaeche) sehen sie nicht."""
    AB = T.get("absatz") or {}
    if not AB.get("gueltig"): return []
    zk = float((T.get("wandkopf") or {}).get("z") or 1e3); aus = []
    for w in T.get("waende") or []:
        r = (AB.get("waende") or {}).get(w.get("fassade"))
        if r is None or w.get("o") is None or w.get("n") is None: continue
        z0 = float(r.get("z", AB["z"]))                                     # ABW109: Bruchstelle je Wand (Gesims-Oberkante dieser Wand)
        dz_ = {}; nw_, ws_ = w["n"], round(float(w.get("w") or 0.0) + r["ruecksprung_m"], 3)
        if w.get("n_rahmen") is not None:                                     # 18.12.2026 gedrehte Wand (eckwand): im Rahmen ausdruecken wie eckwand_korrekturen (w am Bezugspunkt o + Drehung)
            nr = np.asarray(w["n_rahmen"], float)[:2]; nr = nr / np.linalg.norm(nr); na = np.asarray(w["n"], float)[:2]
            nw_ = [float(x) for x in nr]; ws_ = round(float((float(w["c"]) + r["ruecksprung_m"] * float(np.linalg.norm(na)) - na @ np.asarray(w["o"], float)[:2]) / (na @ nr)), 4)
            dz_ = dict(drehung_grad=w.get("drehung_grad", 0.0))
        aus.append(dict(id=f"ab_{w['fassade']}", art="wandversatz_abschnitt", fassade=w["fassade"], o=w["o"], n=nw_, w_soll=ws_, **dz_,
                        z0=round(z0, 3), z1=round(zk + 1.0, 3), angenommen=True, quelle="tools/turm_vektor.py", zeit=time.strftime("%Y-%m-%d %H:%M"),
                        grund=f"Absatz z {z0:.2f}: Wand {w['fassade']} oben {r['ruecksprung_m']:+.2f} m gegen unten (Ecken {r['je_ecke']}, {AB['quelle']})"))
    return aus


def aktiv(od):
    """Massliste des Objektordners od, wenn gueltig und nicht abgeschaltet (RCPARK_TURM_ALT=1 = alter Weg, nur Vergleich), sonst None."""
    if os.environ.get("RCPARK_TURM_ALT") == "1": return None
    T = _lade(os.path.join(od, "audit", DATEI))
    return T if T and T.get("gueltig") else None


def wand_teil(T):
    """Wandprisma (Manifold) aus den Foto-Ecken von z 0 bis Wandkopf. 07.12.2026 ABW107: mit gueltigem Absatz unten bis zur Bruchstelle, darueber das Prisma der
    oberen Ecken (beide ueberlappen 1 mm, ein Koerper)."""
    from manifold3d import Manifold as M, CrossSection
    zk = float(T["wandkopf"]["z"]); AB = T.get("absatz") or {}
    if not (AB.get("gueltig") and 0.0 < float(AB["z"]) < zk): return M.extrude(CrossSection([T["ecken"]]), zk)
    if AB.get("je_wand"):
        # ABW109: je gestufter Wand ein Streifen ausserhalb der verschobenen Ebene ab IHRER Bruchstelle abziehen (= Schnitt der Halbraeume; ohne Stufe bleibt die Wand lotrecht)
        K = M.extrude(CrossSection([T["ecken"]]), zk); WB = {w.get("fassade"): w for w in T.get("waende") or []}; R_ = 200.0
        for f, v in (AB.get("waende") or {}).items():
            w = WB.get(f); zb = float(v["z"])
            if not w or not (0.0 < zb < zk): continue
            n = np.asarray(w["n"], float)[:2]; ln = float(np.linalg.norm(n)); n = n / ln; d = np.array([-n[1], n[0]]); p0 = n * (float(w["c"]) / ln + float(v["ruecksprung_m"]))
            Q = [p0 - R_ * d, p0 + R_ * d, p0 + R_ * d + R_ * n, p0 - R_ * d + R_ * n]
            if (Q[1] - Q[0])[0] * (Q[3] - Q[0])[1] - (Q[1] - Q[0])[1] * (Q[3] - Q[0])[0] < 0: Q = Q[::-1]
            K = K - M.extrude(CrossSection([[list(map(float, q)) for q in Q]]), zk - zb + 1.0).translate([0.0, 0.0, zb])
        return K
    za = float(AB["z"])
    unten = M.extrude(CrossSection([T["ecken"]]), za + 0.001)
    oben = M.extrude(CrossSection([AB["ecken_oben"]]), zk - za).translate([0.0, 0.0, za])
    return unten + oben


def grundkoerper(objekt_json, T):
    """Ersatz fuer dach_bauen.gebaeude_aus_lod2: (koerper, belege, haupt). Turm = Wandprisma aus Fotoebenen (ohne LoD2)."""
    k = wand_teil(T); belege = []
    for w in T["waende"]:
        el = f"Wand {w['fassade']} (Ebene aus Fotokanten, w {w['w']:+.3f} m zur Fassadenebene)"
        if w.get("veto"): GQ.veto(el, w["veto"]["art"], w["veto"]["wert_m"], w["veto"]["grenze_m"], w["veto"]["quelle"], seite=w["fassade"], text=w["veto"]["text"])
        belege.append(dict(seite="wand", element=("ROT " if w.get("veto") else "") + el, gestalt_quelle=w["gestalt_quelle"],
                           quelle=f"tools/wandlage_fotokanten.py: lotrechter Median der Fotokanten-Sweep-Punkte ({w['beleg']['punkte']} Punkte, Anteil {w['beleg']['anteil']}, "
                                  f"Streuung {w['beleg']['streuung']} m, {w['beleg']['kameras']} Kameras) -> tools/turm_vektor.py",
                           hinweis="Wand senkrecht ueber die ganze Hoehe (V3-Weg; Anzug nicht gemessen)" + ("; VETO: " + w["veto"]["text"] if w.get("veto") else "")))
    gp = T.get("gegenprobe", {}).get("silhouetten_wandecken") or []
    belege.append(dict(seite="wand", element=f"Turmkoerper als Vektor: {len(T['ecken'])} Ecken = Schnitt der Foto-Wandebenen, Grundflaeche {T.get('grundflaeche_m2')} m2, Wand bis z {T['wandkopf']['z']:.2f} m",
                       gestalt_quelle=T["waende"][0]["gestalt_quelle"], quelle="tools/turm_vektor.py (Rezept V3: Ecken = Ebenenschnitt); Wandkopf: " + T["wandkopf"]["quelle"],
                       ecken=T["ecken"], gegenprobe_silhouetten_m=[q["abstand_m"] for q in gp],
                       hinweis="Gegenprobe Silhouetten-Wandecken (dach_punkte, Band unter der Traufe): Abstand je Ecke " + ", ".join(f"{q['abstand_m']:.2f}" for q in gp) + " m (nur Bericht)"))
    AB = T.get("absatz") or {}
    if AB.get("gueltig"):
        belege.append(dict(seite="wand", element=f"Turmkoerper gestuft: Absatz bei z {AB['z']:.2f} m, obere Ecken {AB['ecken_oben']} (Ruecksprung je Wand "
                                                 + ", ".join(f"{f} {r['ruecksprung_m']:+.2f}" + (f" ab z {r['z']:.2f}" if r.get("z") is not None else "") for f, r in AB.get("waende", {}).items()) + " m)",
                           gestalt_quelle=AB["gestalt_quelle"], quelle=AB["quelle"] + " -> tools/turm_vektor.py absatz_ecken", je_ecke=AB.get("je_ecke")))
    elif AB:
        belege.append(dict(seite="wand", rolle="bericht", element=f"kein Absatz gebaut ({AB.get('grund')})", quelle="tools/turm_vektor.py absatz_ecken"))
    haupt = np.asarray(T["ecken"], float)
    # K1 (30.11.): der LoD2-Weg wird NICHT mehr aufgerufen. Nebenteile ausserhalb des Turms kommen aus ihren eigenen Foto-Bausteinen (Schwabentor: Rundkoerper rund0);
    # ein LoD2-Nebenteil ohne Foto-Baustein fehlt dann (Bericht), statt als LoD2-Prisma zu stehen.
    belege.append(dict(seite="wand", rolle="bericht", element="LoD2-Grundkoerper (dach_bauen.gebaeude_aus_lod2) nicht aufgerufen - Turmkoerper aus Fotoebenen", quelle="tools/turm_vektor.py"))
    return k, belege, haupt


def dach_teile(T):
    """Traufkasten + Zeltdach-Ringe (Liste Manifold), Ringe (fuer Laterne/Dachkopf), z oben, Belege. Traufkasten = Huelle aus Traufecken (oben), Traufecken - Stirn
    und Wandkopf-Umriss (Untersicht schraeg vom Wandkopf zur Stirn, wie traufe_aus_fotos ohne gemessene Untersicht)."""
    from manifold3d import Manifold as M
    D = T["dach"]; RG = [np.asarray(r, float) for r in D["ringe"]]; s = float(T["stirn_m"]["wert"]); zw = float(T["wandkopf"]["z"])
    # Paket A 06.12.2026: massliste setzt den Wandkopf auf die Untersicht, wenn die Umgang-Zeilenkante > 1 Stirn darunter liegt -> die Huelle ist eine Platte
    # (Untersicht ~waagerecht), kein Keil Wandkopf -> Stirn. Hier kein eigener Eingriff (Wandprisma und Kasten muessen denselben Wandkopf haben, sonst 2 Koerper).
    kopf = [[x, y, zw] for x, y in ecken_bei(T, zw)]
    unten = [[p[0], p[1], p[2] - s] for p in RG[0]]
    teile = [M.hull_points(RG[0].tolist() + unten + kopf)]
    LG = T.get("laufgang") or {}; aus_lg = []
    if LG.get("tiefe") and LG.get("decke") and len(LG["tiefe"]) == len(T["ecken"]):
        import bauteile as B_
        E_ = np.asarray(ecken_bei(T, zw), float); Mi = E_.mean(0); wr = B_.UMGANG_RUECK_W_MIN - B_.UMGANG_KANTE_W      # Pfosten-/Riegel-Rueckseite (w -0,3) bleibt als Balken stehen
        for k_, (a_, b_) in enumerate(zip(E_, np.roll(E_, -1, 0))):
            t_, dk = float(LG["tiefe"][k_]), float(LG["decke"][k_])
            if dk < zw + _druck_min() or t_ <= wr: continue
            d_ = (b_ - a_) / np.linalg.norm(b_ - a_); n_ = np.array([d_[1], -d_[0]]); n_ = n_ if (0.5 * (a_ + b_) - Mi) @ n_ > 0 else -n_
            P_ = [[*(a_ + d_ * u + n_ * w), z] for u in (0.0, float(np.linalg.norm(b_ - a_))) for w in (-t_, -wr) for z in (zw - 0.01, dk)]
            teile[0] = teile[0] - M.hull_points(P_); aus_lg.append(f"{k_}: w -{t_:.2f}..-{wr:.2f} bis z {dk:.2f}")
    teile += [M.hull_points(np.vstack([a, b]).tolist()) for a, b in zip(RG[:-1], RG[1:])]
    if any(v.get("art") == "hoehe" for v in T.get("veto", [])):
        v = [v for v in T["veto"] if v.get("art") == "hoehe"][0]; GQ.veto(v["element"], "hoehe", v.get("wert_m"), v.get("grenze_m"), v["quelle"], seite="dach", text=v["text"])
    rot = [v for v in T.get("veto", []) if v.get("art") == "hoehe"]
    bel = [dict(seite="dach", element=("ROT " if rot else "") + f"Traufkasten + Zeltdach (Vektor, V3-Rezept): 4 Traufecken z {', '.join(f'{r[2]:.2f}' for r in RG[0])}, "
                f"Gratprofil {D.get('modell')} Knoten {D.get('profil')}, Wandkopf z {zw:.2f}, Stirn {s:.2f} m", gestalt_quelle=D["gestalt_quelle"],
                quelle=f"tools/dach_punkte.py: Traufecken je aus {D.get('fotos_je_ecke')} Fotos (Rest px {D.get('rest_px')}); Wahl: {D.get('wahl')} -> tools/turm_vektor.py",
                ueberstand_m=D.get("ueberstand_m"), **(dict(klasse="ROT", rot_grund=rot[0]["text"]) if rot else {}),
                hinweis="Laser nur Hoehen-Veto (formt nicht um); Untersicht Wandkopf -> Stirn ANNAHME (nicht gemessen); " + T["stirn_m"]["quelle"]
                + ("; Laufgang-Decke aus traufband_kanten ausgespart (" + "; ".join(aus_lg) + ")" if aus_lg else ""))]
    return teile, [r.tolist() for r in RG], float(RG[-1][:, 2].mean()), bel


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("befehl", choices=["massliste"]); ap.add_argument("objekt"); ap.add_argument("--ebenen", required=True)
    ap.add_argument("--trocken", action="store_true"); a = ap.parse_args()
    if not os.path.exists(a.objekt) or not os.path.exists(a.ebenen): print(f"FEHLT: {a.objekt if not os.path.exists(a.objekt) else a.ebenen}"); return 2
    T = massliste(a.objekt, a.ebenen)
    for w in T["waende"]: print(f"TURM WAND {w['fassade']}: w {w['w']} belastbar {w['belastbar']} ({w['grund'] or w['gestalt_quelle']['n_fotos']} Fotos)" + (" VETO " + w["veto"]["text"] if w.get("veto") else ""))
    print(f"TURM ECKEN {T.get('ecken')} Wandkopf {T.get('wandkopf', {}).get('z')} Dach {'ja' if T.get('dach') else 'nein'}")
    for q in T.get("gegenprobe", {}).get("silhouetten_wandecken", []): print(f"  Gegenprobe Silhouette {q['silhouette']} <-> Ebenenschnitt {q['ebenenschnitt']}: {q['abstand_m']} m")
    for v in T["veto"]: print("  VETO (rot, formt nicht um):", v["element"], v["text"])
    print(f"TURM MASSLISTE gueltig={T['gueltig']}" + (f" grund: {T['grund']}" if T["grund"] else ""))
    for f, b in ((T.get("eckwand") or {}).get("waende") or {}).items():
        def _t(x, gr): return (f"c {x['c']} Drehung {x['drehung_grad']:+.2f} Grad" + (f" Versatz {x['versatz_m']:+.3f}" if x.get("versatz_m") is not None else "") + f" (Rest {x['rest_m']}, Streuung {x['streuung_m']})"
                               + (" " + x["annahme"][:60] if x.get("annahme") else "")) if x else f"Bestand ({gr})"
        print(f"  ECKWAND {f}: Grenze z {b.get('z_grenze')} | unten " + _t(b.get("unten"), b.get("unten_grund")) + " | oben " + _t(b.get("oben"), b.get("oben_grund")))
    AB = T.get("absatz") or {}
    print("TURM ABSATZ: " + (f"z {AB['z']:.2f}, obere Ecken {AB['ecken_oben']}, Ruecksprung je Wand {dict((f, r['ruecksprung_m']) for f, r in AB['waende'].items())}"
                             if AB.get("gueltig") else f"keiner ({AB.get('grund') or 'nicht gemessen'})"))
    for b in AB.get("bewertung") or []:                                        # ABW109: je Wand gestuft/lotrecht/strittig/anzug mit Beleg
        print(f"  ABSATZ {b['fassade']}: {b['status']} - {b.get('grund')}" + (f" [Bruchstelle {b['gesims']['quelle']}]" if b.get("gesims") else ""))
    if not a.trocken:
        p = os.path.join(os.path.dirname(os.path.abspath(a.objekt)), "audit", DATEI); json.dump(T, open(p, "w"), indent=1, ensure_ascii=False); print("->", p)
        kp = os.path.join(os.path.dirname(os.path.abspath(a.objekt)), "audit", "schleife_korrekturen.json")     # eigene Abschnitt-Eintraege ersetzen, fremde bleiben
        KO = _lade(kp) or dict(korrekturen=[]); alt_ = len(KO.get("korrekturen", []))
        KO["korrekturen"] = [k for k in KO.get("korrekturen", []) if not (k.get("art") == "wandversatz_abschnitt" and k.get("quelle") == "tools/turm_vektor.py")]
        neu_ = abschnitt_korrekturen(T) if T["gueltig"] else []
        ek_alt = sum(1 for k in KO["korrekturen"] if k.get("quelle") == ECKWAND_QUELLE)
        KO["korrekturen"], ek_ = eckwand_korrekturen(KO["korrekturen"], T if T["gueltig"] else {})
        if neu_ or ek_ or ek_alt or len(KO["korrekturen"]) != alt_:
            KO["korrekturen"] += neu_; json.dump(KO, open(kp, "w"), indent=1)
            print(f"-> {kp}: {len(neu_)} Abschnitt-Korrekturen (wandversatz_abschnitt), {len(ek_)} Wandlagen aus Eck-Silhouetten ({', '.join(ek_) or '-'})")
    return 0 if T["gueltig"] else 3


if __name__ == "__main__":
    sys.exit(main())
