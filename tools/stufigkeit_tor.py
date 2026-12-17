#!/usr/bin/env python3
"""stufigkeit_tor.py - STUFIGKEITS-TOR je Bauteilzone (25.11.2026, Nutzer HART: "Lerne generell - IN DER KETTE - nichts manuell"; modelle/ERKENNTNISSE.md 25.11.
"Hoehenfeld als Gestalt zum DRITTEN Mal": Galerie 21.11., Galerie/Vordach 24.11., Uhr 25.11. - Zifferblatt im Raster 2,32 cm = 0,27 mm H0, jede Zeichenkante
eine Zellentreppe; keines der Tore hat es gemeldet).
Verwandt: tools/bestand_tor.py (Zonen, Ausschnitt, gepaartes Urteil - gleiche Logik), tools/bauteile.treppen_anteil (Treppen-Mass der Vorbau-Front, nur Tiefenspruenge),
tests/test_zifferblatt_vektor.py (schraeg-Anteil am Zifferblatt), tools/uhren_wandbild.foto_toleranz (Zweig agent-uhr: Toleranz aus den Fotos).
Vorlaeufer: keiner je Zone - treppen_anteil misst nur Vorbau-Fronten, test_zifferblatt_vektor nur das synthetische Zifferblatt.

MESSUNG je Zone (Zonen-STL, in Metern Wirklichkeit):
  dreiecke        Anzahl Dreiecke (nur Bericht - viele Dreiecke allein sind keine Treppe).
  FLAECHEN-FLICKEN  Nachbardreiecke mit Knick < 3 Grad bilden einen Flicken (ebene Teilflaeche); Breite = 2 x Flaeche / Umfang.
  HAUPTRICHTUNGEN aus dem Koerper selbst + Fotokanten/Ebenen: Fassadenrahmen der Zone (n, d, lot; bei Rundteilen das Lot) und die Normalen der BREITEN
                  Flicken (Breite >= W, absteigend nach Flaeche, bis 90 % ihrer Flaeche erklaert sind). Hauptachse = Wandnormale bzw. Lot.
  achsgerecht     Flicken-Normale parallel zu einer Hauptrichtung oder senkrecht zur Hauptachse (Seitenflaechen einer senkrecht hochgezogenen Kontur) - Winkel 8 Grad.
  kantig          >= Haelfte des Flicken-Umfangs sind scharfe Knicke (> 20 Grad) - glatte Kruemmung (Kuppel, Zylinder, Haube) hat weiche Raender und ist NIE stufig.
  schraeg_anteil  Flaeche der kantigen, nicht achsgerechten Flicken / Gesamtflaeche (wie test_zifferblatt_vektor 'schraege Flaechen', aber ohne feste Achse).
  STUFIG_ANTEIL   davon die SCHMALEN Flicken (Breite < W = max(Fototoleranz, d_min/2): weder von den Fotos aufgeloest noch als Absicht druckbar), die sich QUER
                  zur Flanke WIEDERHOLEN (gleich gerichtete Flanke innerhalb 2 W, Versatz entlang der Normale > Fototoleranz/4): Zellflanken eines Rasters.
                  Ein einzelner Fasenring (Laterne) wiederholt sich nur entlang seiner Flaeche und zaehlt nicht.
  FACETTEN        (17.12.2026) gekruemmte Flaeche als Kette ebener Flicken (Zwiebel mit 12 Profilringen): Pfeilhoehe Sehne x Knick / 8 > Fototoleranz an einer
                  weichen Kante (EBEN..FACETTE_MAX, beide Flicken nicht kantig, >= 2 weiche Nachbarn); ROT, wenn die Flaeche gegen den Bestand um > W^2 waechst.
  ecken_je_m      scharfe Kanten (> 20 Grad) als Kantenzug; Ecke = Richtungswechsel > 30 Grad oder Abzweig; Ecken / Kantenlaenge (Erkenntnis 25.11.: 21 Ecken/m Uhr).
  zelle_*_m       Median-Breite der schraegen Flicken bzw. Kantenabschnitt zwischen Ecken (1 / ecken_je_m) - gegen toleranz_m: Zelle < Toleranz = VERRAUSCHT
                  (Raster feiner als die Fotos), Zelle >= Toleranz = VERPIXELT (Raster sichtbar, Foto zeigt eine glatte Kante).
  toleranz_m      FOTOTOLERANZ: je Zonenfoto mit Messkamera (messprotokoll/K-<foto>.json) Meter je Pixel am Zonenmittel (Abstand / f_px) x max(2 px, rms_px der Kamera);
                  das feinste Foto zaehlt; hoechstens d_min/2 (Druckmindestmass 0,8 mm H0). Ohne Kamera: d_min/2 ('toleranz_quelle' sagt es).
  KACHELN         4 x 4 Kacheln im Zonenrahmen (u, z bzw. Umfang, z) - Stichproben fuer das Rauschen (wie die Fotos im Bestand-Tor).
URTEIL je Zone (kein fester Schwellwert):
  BESTAND  gepaart ueber die Kacheln, d = Wert_neu - Wert_bestand (stufig_anteil und ecken_je_m); STUFIGER, wenn mean(d) > k x Standardfehler UND mean(d) >
           Nullrauschen (k x Streuung der Bestandskacheln / sqrt(n)) - Nullkontrolle: derselbe Stand gibt d = 0 (bestand_tor.urteil, nur Vorzeichen umgekehrt).
  FOTO     stufig_anteil der Zone > k x Standardfehler ueber die Kacheln (Nullkontrolle: ein Koerper ohne Zellflanken gibt exakt 0) -> 'STUFIGER ALS FOTOTOLERANZ'.
  ROT = eine Zone STUFIGER als im Bestand oder STUFIGER ALS FOTOTOLERANZ; keine Zone gemessen = 'NICHT GEMESSEN' = ROT (nie still ueberspringen).
Bericht: modelle/<objekt>/audit/stufigkeit_tor.json ('rot': Liste "<zone> ..."), tools/merge_sperre.sh liest ihn (rot = Merge gesperrt, wie Bestand-Tor).
Bild je roter Zone: audit/stufigkeit_<zone>.jpg (Frontansicht im Zonenrahmen, stufige Flanken ROT) - Bild schlaegt Zahl.

Aufruf (CPU, ~Sekunden je Zone):
  stufigkeit_tor.py modelle/<objekt>/objekt.json [--stl S] [--daten D]          # Kette: Zonen aus bestand.json/neben_details, ausschneiden, gegen Bestand-Zonen-STLs
  stufigkeit_tor.py --zonen_dir NEU [--bestand_dir ALT] [--einheit m|mm] --aus A  # Zonen-STLs direkt (Tests, Bestand pruefen)
rc: 0 = gruen, 7 = ROT (stufiger / NICHT GEMESSEN), 1 = Absturz.
ANNAHME: Messparameter (3 Grad eben, 20 Grad scharf, 30 Grad Ecke, 8 Grad achsgerecht, 20 Grad gleich gerichtet, 2 px Fotoaufloesung) sind
Geometrie-Definitionen, keine Urteilsschwellen.
"""
import sys, os, json, glob, argparse, time, tempfile, math
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); sys.path.insert(0, HIER)
RC_ROT = 7
D_MIN_H0_MM = 0.8                                                          # Druckmindestmass (CLAUDE.md: Feindetail druckbar, Mindestmass 0,8 mm)
EBEN, SCHARF, ECKE, ACHSE, PX_TOL = 3.0, 20.0, 30.0, 8.0, 2.0             # Grad / Pixel (Geometrie-Definitionen, s. ANNAHME im Kopf)
FACETTE_MAX = 45.0       # Grad: Knick einer Facettenkette (Viertelkreis in >= 2 Schritten); groesser = gewollte Kante (Krempe, Pfosten: ohnehin 'kantig')


def netz_laden(pfad, faktor=1.0):
    import trimesh
    m = trimesh.load(pfad, force="mesh", process=True)
    if not isinstance(m, trimesh.Trimesh) or len(m.faces) == 0: return None
    m.apply_scale(faktor); m.update_faces(m.nondegenerate_faces(height=1e-9)); m.remove_unreferenced_vertices()
    return m if len(m.faces) else None


def _rahmen(geo, V):
    """Zonenrahmen -> (Hauptachse, weitere Hauptrichtungen, Funktion Punkt -> (s, z) fuer die Kacheln)."""
    lot = np.array([0.0, 0.0, 1.0])
    if geo and geo.get("art") == "fassade":
        d = np.array([geo["d"][0], geo["d"][1], 0.0]); n = np.array([geo["n"][0], geo["n"][1], 0.0]); o = np.array([geo["o"][0], geo["o"][1], 0.0])
        d /= np.linalg.norm(d); n /= np.linalg.norm(n)
        return n, [n, d, lot], (lambda P: np.c_[(P - o) @ d, P[:, 2]])
    if geo and geo.get("art") == "rund":
        a = np.array([geo["achse"][0], geo["achse"][1]]); r = float(geo.get("r", 1.0))
        return lot, [lot], (lambda P: np.c_[np.arctan2(P[:, 1] - a[1], P[:, 0] - a[0]) * r, P[:, 2]])
    ext = V.max(0) - V.min(0); i, j = np.argsort(-ext)[:2]                # ohne Rahmen: die zwei groessten Ausdehnungen
    return None, [], (lambda P: np.c_[P[:, i], P[:, j]])


def messen(m, toleranz, geo=None, kacheln=None, nk=4, d_min=None, maske=False):
    """Stufigkeit eines Netzes (trimesh, Meter). toleranz = Fototoleranz (m). kacheln = (s0, s1, z0, z1) fester Kachelrahmen (gleich fuer Bestand und neu).
    -> dict(dreiecke, flaeche_m2, schraeg_anteil, stufig_anteil, ecken_je_m, zelle_m, kanten_m, achsen, kacheln=dict(stufig=[...], ecken=[...]), rahmen)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    d_min = d_min if d_min is not None else D_MIN_H0_MM * 87 / 1000.0
    W = max(float(toleranz), 0.5 * d_min)                                  # SCHMAL: weder von den Fotos aufgeloest noch als Absicht druckbar (ODER -> Maximum)
    F = len(m.faces); A = m.area_faces; N = m.face_normals; At = float(A.sum())
    fa = m.face_adjacency; ang = np.degrees(m.face_adjacency_angles)
    # Flicken (eben zusammenhaengend)
    e_ = ang < EBEN
    G = coo_matrix((np.ones(int(e_.sum())), (fa[e_, 0], fa[e_, 1])), shape=(F, F))
    npf, lab = connected_components(G, directed=False)
    pA = np.bincount(lab, A, npf)
    pN = np.zeros((npf, 3)); np.add.at(pN, lab, N * A[:, None]); pN /= np.maximum(np.linalg.norm(pN, axis=1, keepdims=True), 1e-15)
    # Umfang je Flicken: Kanten eines Flickens, die nur einmal in ihm vorkommen
    fe = m.faces_unique_edges; el = m.edges_unique_length
    pe = np.c_[np.repeat(lab, 3), fe.ravel()]; key = pe[:, 0].astype(np.int64) * (len(el) + 1) + pe[:, 1]
    uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True); rand = cnt[inv] == 1
    pP = np.bincount(pe[rand, 0], el[pe[rand, 1]], npf)
    # scharfer Anteil des Umfangs: Nachbarpaare verschiedener Flicken mit Knick > SCHARF
    ev = np.sort(m.edges_unique, axis=1); ekey = ev[:, 0].astype(np.int64) * len(m.vertices) + ev[:, 1]; o_ = np.argsort(ekey)
    fav = np.sort(m.face_adjacency_edges, axis=1); fkey = fav[:, 0].astype(np.int64) * len(m.vertices) + fav[:, 1]
    eid = o_[np.clip(np.searchsorted(ekey[o_], fkey), 0, len(o_) - 1)]; eid = np.where(ekey[eid] == fkey, eid, -1)
    sch = (ang > SCHARF) & (eid >= 0) & (lab[fa[:, 0]] != lab[fa[:, 1]])
    pS = np.bincount(lab[fa[sch, 0]], el[eid[sch]], npf) + np.bincount(lab[fa[sch, 1]], el[eid[sch]], npf)
    breite = 2.0 * pA / np.maximum(pP, 1e-15)
    kantig = pS >= 0.5 * np.maximum(pP, 1e-15)
    # Hauptrichtungen: Rahmen der Zone + breite Flicken (Breite >= Toleranz), bis 90 % ihrer Flaeche erklaert
    haupt, achsen, sz = _rahmen(geo, m.vertices)
    ca, sa = np.cos(np.radians(ACHSE)), np.sin(np.radians(ACHSE))
    breit = np.where(breite >= W)[0]; breit = breit[np.argsort(-pA[breit])]; Ab = float(pA[breit].sum())
    achsen = [a / np.linalg.norm(a) for a in achsen]
    erkl = lambda idx: (np.abs(pN[idx] @ np.array(achsen).T) >= ca).any(1) if achsen else np.zeros(len(idx), bool)
    for p in breit:
        if len(achsen) >= 16 or (Ab > 0 and pA[breit][erkl(breit)].sum() >= 0.9 * Ab): break
        if not erkl(np.array([p]))[0]: achsen.append(pN[p])
    if haupt is None and achsen: haupt = achsen[0]
    achsg = erkl(np.arange(npf)) | ((np.abs(pN @ haupt) <= sa) if haupt is not None else False)
    schraeg_p = kantig & ~achsg; kand = np.where(schraeg_p & (breite < W))[0]
    # TREPPE = WIEDERHOLUNG QUER ZUR FLANKE: eine schmale schraege Flanke ist erst dann Zellflanke, wenn innerhalb 2 W eine gleich gerichtete (< 20 Grad) andere Flanke
    # liegt, die QUER zu ihr versetzt ist (|Abstand . Normale| > toleranz/4 = DP-Toleranz der Vektorkontur). Ein einzelner Fasenring (Laterne-Gesims) wiederholt sich
    # nur ENTLANG seiner Flaeche (Versatz ~ 0) und ist keine Treppe; Zickzack-Stufen eines Rasters wiederholen sich je Zelle quer zur Flanke.
    stufig_p = np.zeros(npf, bool)
    if len(kand) >= 2:
        from scipy.spatial import cKDTree
        pC = np.zeros((npf, 3)); np.add.at(pC, lab, m.triangles_center * A[:, None]); pC /= np.maximum(pA, 1e-30)[:, None]
        pr = cKDTree(pC[kand]).query_pairs(2.0 * W, output_type="ndarray")
        if len(pr):
            i_, j_ = kand[pr[:, 0]], kand[pr[:, 1]]; gl = (pN[i_] * pN[j_]).sum(1) > np.cos(np.radians(20.0))
            dq = np.abs(((pC[j_] - pC[i_]) * pN[i_]).sum(1)); ok_ = gl & (dq > 0.25 * float(toleranz))
            stufig_p[i_[ok_]] = True; stufig_p[j_[ok_]] = True
    sf = stufig_p[lab]; schf = schraeg_p[lab]
    # 17.12.2026 P-W FACETTEN (Zwiebel der Laterne mit 12 Profilringen, Knicke bis 29 Grad: 'glatte Kruemmung ist nie stufig' liess sie durch): eine gekruemmte Flaeche,
    # die als Kette ebener Flicken gebaut ist. Je Kante zwischen zwei verschiedenen, nicht kantigen Flicken mit Knick EBEN..FACETTE_MAX: Sehne = 2 x kleinerer Abstand
    # einer Flickenmitte zur Kante (der SCHMALERE Flicken bestimmt - eine grosse ebene Platte neben einem Streifen ist keine Kette), Pfeilhoehe = Sehne x Knick / 8
    # (Kreis durch die Kette). FACETTE = Flicken mit >= 2 weichen Nachbarn (Kette, kein einzelner Dachknick) und Pfeilhoehe > Fototoleranz an einer Kante:
    # die Ecke liegt weiter neben der glatten Flaeche, als die Fotos aufloesen.
    pC_ = np.zeros((npf, 3)); np.add.at(pC_, lab, m.triangles_center * A[:, None]); pC_ /= np.maximum(pA, 1e-30)[:, None]
    i_f, j_f = lab[fa[:, 0]], lab[fa[:, 1]]; wk = (i_f != j_f) & (ang >= EBEN) & (ang <= FACETTE_MAX) & ~kantig[i_f] & ~kantig[j_f]
    fac_p = np.zeros(npf, bool); pfeil_max = 0.0
    if wk.any():
        mid = 0.5 * (m.vertices[m.face_adjacency_edges[wk, 0]] + m.vertices[m.face_adjacency_edges[wk, 1]]); a_, b_ = i_f[wk], j_f[wk]
        sehne = 2.0 * np.minimum(np.linalg.norm(pC_[a_] - mid, axis=1), np.linalg.norm(pC_[b_] - mid, axis=1))
        th = np.arccos(np.clip((pN[a_] * pN[b_]).sum(1), -1, 1)); pf_ = sehne * th / 8.0; pfeil_max = float(pf_.max())
        pr_f = np.unique(np.sort(np.c_[a_, b_], 1), axis=0); nachb = np.bincount(pr_f.ravel(), minlength=npf); gross = pf_ > float(toleranz)
        hat = np.zeros(npf, bool); hat[a_[gross]] = True; hat[b_[gross]] = True
        fac_p = hat & (nachb >= 2)
    ff = fac_p[lab]
    # Kantenzug: scharfe Kanten, Ecken = Richtungswechsel > ECKE oder Abzweig
    ks = (ang > SCHARF) & (eid >= 0); kv = fav[ks]; L = float(el[eid[ks]].sum()) if ks.any() else 0.0
    ecken_v = np.zeros(0, int)
    if len(kv):
        V = m.vertices; deg = np.bincount(kv.ravel(), minlength=len(V))
        ab = np.where(deg >= 3)[0]; zw = np.where(deg == 2)[0]
        # Richtung der zwei Kanten je Grad-2-Knoten
        inc = np.r_[kv[:, 0], kv[:, 1]]; oth = np.r_[kv[:, 1], kv[:, 0]]; s_ = np.argsort(inc, kind="stable"); inc, oth = inc[s_], oth[s_]
        erst = np.searchsorted(inc, zw); a1 = oth[erst]; a2 = oth[erst + 1]
        v1 = V[zw] - V[a1]; v2 = V[a2] - V[zw]
        c_ = (v1 * v2).sum(1) / np.maximum(np.linalg.norm(v1, axis=1) * np.linalg.norm(v2, axis=1), 1e-15)
        ecken_v = np.r_[ab, zw[np.degrees(np.arccos(np.clip(c_, -1, 1))) > ECKE]]
    ne = len(ecken_v); ejm = ne / L if L > 0 else 0.0
    # Kacheln
    S = sz(m.triangles_center)
    if kacheln is None: kacheln = (float(S[:, 0].min()), float(S[:, 0].max()), float(S[:, 1].min()), float(S[:, 1].max()))
    s0, s1, z0, z1 = kacheln
    ix = np.clip(((S[:, 0] - s0) / max(s1 - s0, 1e-9) * nk).astype(int), 0, nk - 1); iz = np.clip(((S[:, 1] - z0) / max(z1 - z0, 1e-9) * nk).astype(int), 0, nk - 1); kid = iz * nk + ix
    kA = np.bincount(kid, A, nk * nk); kS = np.bincount(kid, A * sf, nk * nk); kF = np.bincount(kid, A * ff, nk * nk)
    st_k = [round(float(kS[i] / kA[i]), 5) if kA[i] >= 0.01 * At else None for i in range(nk * nk)]
    fa_k = [round(float(kF[i] / kA[i]), 5) if kA[i] >= 0.01 * At else None for i in range(nk * nk)]
    ec_k = [None] * (nk * nk)
    if len(kv):
        Me = sz(0.5 * (m.vertices[kv[:, 0]] + m.vertices[kv[:, 1]])); Ve = sz(m.vertices[ecken_v]) if ne else np.zeros((0, 2))
        kk = lambda Q: np.clip(((Q[:, 1] - z0) / max(z1 - z0, 1e-9) * nk).astype(int), 0, nk - 1) * nk + np.clip(((Q[:, 0] - s0) / max(s1 - s0, 1e-9) * nk).astype(int), 0, nk - 1)
        kL = np.bincount(kk(Me), el[eid[ks]], nk * nk); kE = np.bincount(kk(Ve), minlength=nk * nk) if ne else np.zeros(nk * nk)
        ec_k = [round(float(kE[i] / kL[i]), 3) if kL[i] >= 0.02 * L else None for i in range(nk * nk)]
    bs = breite[schraeg_p]; ws = pA[schraeg_p]
    zelle_f = float(bs[np.argsort(bs)][np.searchsorted(np.cumsum(ws[np.argsort(bs)]), 0.5 * ws.sum())]) if len(bs) else None
    if maske: return sf, breite[lab], pN[lab]
    return dict(dreiecke=int(F), flaeche_m2=round(At, 4), schraeg_anteil=round(float(A[schf].sum() / At), 5), stufig_anteil=round(float(A[sf].sum() / At), 5),
                ecken=int(ne), kanten_m=round(L, 3), ecken_je_m=round(ejm, 3), zelle_flanke_m=None if zelle_f is None else round(zelle_f, 4),
                zelle_kontur_m=round(1.0 / ejm, 4) if ejm > 0 else None, toleranz_m=round(float(toleranz), 4), schmal_m=round(W, 4), achsen=len(achsen),
                facetten_anteil=round(float(A[ff].sum() / At), 5), facetten_pfeil_max_m=round(pfeil_max, 4),
                kacheln=dict(rahmen=[round(x, 4) for x in kacheln], stufig=st_k, ecken=ec_k, facetten=fa_k))


def _zahl(x):
    """Messwert oder None (None/NaN/inf/kein Zahlwert = UNGEMESSEN, nie still als 0 werten)."""
    try: x = float(x)
    except (TypeError, ValueError): return None
    return x if np.isfinite(x) else None


def _paar(alt, neu, k, min_d=0.0):
    """Gepaarter Vergleich ueber die Kacheln. min_d = kleinster RELEVANTER Unterschied (Mindest-Effekt): ohne ihn ist bei Kacheln, die fast alle exakt 0 sind,
    der Standardfehler ~0 und jedes Splitterdreieck 'signifikant' (Lauf 1204a spitze/laterne 'stufig 0.0->0.0 %' rot)."""
    alt = [_zahl(a) for a in alt]; neu = [_zahl(b) for b in neu]
    ff = [i for i, (a, b) in enumerate(zip(alt, neu)) if a is not None and b is not None]
    if len(ff) < 3: return None
    d = np.array([neu[i] - alt[i] for i in ff]); av = np.array([alt[i] for i in ff]); m_ = float(d.mean())
    se = float(d.std(ddof=1) / np.sqrt(len(d))); nr = k * float(av.std(ddof=1) / np.sqrt(len(av)))
    return dict(d=round(m_, 5), se=round(se, 5), nullrauschen=round(nr, 5), min_d=round(float(min_d), 7), n=len(ff),
                stufiger=bool(m_ > k * se + 1e-9 and m_ > nr + 1e-12 and m_ > min_d))


def _proz(x):
    """Anteil als Prozent mit genug Stellen, dass ein Unterschied nie als '0.0->0.0' erscheint."""
    p = 100.0 * x
    return f"{p:.1f}" if abs(p) >= 0.1 or p == 0 else f"{p:.2g}"


def urteil(best, neu, k=2.0):
    """REINE Urteilslogik (testbar). best/neu = {zone: messen()-dict} (best darf fehlen/leer sein). -> dict(zonen={zone: {...}}, rot=[...]).
    MINDEST-EFFEKT (M4, 04.12.2026): stufig zaehlt erst, wenn die stufige FLAECHE mindestens eine Zelle W x W erreicht (W = schmal_m, dieselbe Groesse, mit der
    messen() 'schmal' = weder von den Fotos aufgeloest noch als Absicht druckbar definiert) - kleiner ist sie weder im Foto sichtbar noch druckbar.
    UNGEMESSEN (stufig_anteil None/NaN, Flaeche/Schmalmass fehlt) -> '<zone> NICHT GEMESSEN ...' rot, nie still gruen."""
    erg, rot = {}, []
    for z in sorted(set(neu) | set(best or {})):
        N_, B_ = neu.get(z), (best or {}).get(z); e = dict()
        if N_ is None:
            erg[z] = dict(urteil="kein Urteil", grund="Zone fehlt im neuen Modell (Bestand-Tor urteilt)"); continue
        e.update(dreiecke=N_["dreiecke"], stufig=N_["stufig_anteil"], schraeg=N_["schraeg_anteil"], ecken_je_m=N_["ecken_je_m"], zelle_flanke_m=N_["zelle_flanke_m"],
                 zelle_kontur_m=N_["zelle_kontur_m"], toleranz_m=N_["toleranz_m"])
        gruende = []
        st_n, fl_n, W = _zahl(N_.get("stufig_anteil")), _zahl(N_.get("flaeche_m2")), _zahl(N_.get("schmal_m"))
        fehlt = [n for n, v in (("stufig_anteil", st_n), ("flaeche_m2", fl_n), ("schmal_m", W)) if v is None or (n != "stufig_anteil" and v <= 0)]
        if fehlt:
            g = f"NICHT GEMESSEN ({', '.join(fehlt)} fehlt/NaN)"
            e.update(urteil="ROT", gruende=[g], foto=None, bestand=None); erg[z] = e; rot.append(f"{z} {g}"); continue
        a_min = W * W; a_st = st_n * fl_n                                   # m2: Mindest-Effekt und stufige Flaeche
        e.update(stufig_flaeche_m2=round(a_st, 6), mindest_flaeche_m2=round(a_min, 6))
        sk = [x for x in (_zahl(v) for v in N_["kacheln"]["stufig"]) if x is not None]
        if len(sk) >= 3:
            m_ = float(np.mean(sk)); se = float(np.std(sk, ddof=1) / np.sqrt(len(sk)))
            e["foto"] = dict(mittel=round(m_, 5), se=round(se, 5), n=len(sk), stufiger=bool(m_ > k * se + 1e-9 and a_st > a_min))
            fb = _zahl(N_.get("zelle_flanke_m"))
            art = "" if not fb else (" verrauscht" if fb < N_["toleranz_m"] else " verpixelt")
            if e["foto"]["stufiger"]: gruende.append(f"STUFIGER ALS FOTOTOLERANZ{art} ({_proz(st_n)} % = {1e4 * a_st:.0f} cm2 Flaeche in wiederholten Zellflanken > Zelle W^2 {1e4 * a_min:.0f} cm2, Breite {1000 * (fb or 0):.1f} mm, Fototoleranz {100 * N_['toleranz_m']:.1f} cm)")
        else: e["foto"] = dict(n=len(sk), stufiger=False, grund="< 3 Kacheln")
        # 17.12.2026 P-W FACETTEN: reine Geometrie (kein Rauschen wie bei Zellflanken eines Rasters) -> Mindest-Effekt allein: Facettenflaeche > Zelle W^2.
        # Kein Kachel-t-Test: Facetten sitzen oft in EINER Kachel (Zwiebelfuss: alt 2 % der Zone, Kachelmittel 0,065 < 2 x SE 0,088 - waere still gruen geblieben).
        # Alte Messungen ohne Feld = nicht gemessen, kein Urteil.
        # ROT nur, wenn die Facettenflaeche gegenueber dem Bestand derselben Zone um > W^2 waechst (ohne Bestand-Messung: gegen 0) - aeltere Raster-Zonen mit
        # Facetten (Bestand 25.11.: uhr_f00/f01, vorbau_f00, fenster_f03_5) sperren so nicht, jede neue/verschlechterte Facettierung schon.
        fa_n = _zahl(N_.get("facetten_anteil"))
        if fa_n is not None:
            fb_ = _zahl((B_ or {}).get("facetten_anteil")); a_fb = (fb_ or 0.0) * (_zahl((B_ or {}).get("flaeche_m2")) or 0.0); a_fa = fa_n * fl_n
            e["facetten"] = dict(anteil=fa_n, flaeche_m2=round(a_fa, 6), bestand_flaeche_m2=round(a_fb, 6) if fb_ is not None else None,
                                 pfeil_max_m=N_.get("facetten_pfeil_max_m"), facettiert=bool(a_fa - a_fb > a_min))
            if e["facetten"]["facettiert"]:
                gruende.append(f"FACETTIERT: gekruemmte Flaeche als Kette ebener Flicken, {_proz(fa_n)} % = {1e4 * a_fa:.0f} cm2 mit Sehnen-Pfeilhoehe bis "
                               f"{100 * (N_.get('facetten_pfeil_max_m') or 0):.1f} cm > Fototoleranz {100 * N_['toleranz_m']:.1f} cm")
        if B_:
            st_b = _zahl(B_.get("stufig_anteil"))
            e.update(bestand_dreiecke=B_["dreiecke"], bestand_stufig=B_["stufig_anteil"], bestand_ecken_je_m=B_["ecken_je_m"])
            ps = _paar(B_["kacheln"]["stufig"], N_["kacheln"]["stufig"], k, min_d=a_min / fl_n); pe_ = _paar(B_["kacheln"]["ecken"], N_["kacheln"]["ecken"], k)
            e["bestand"] = dict(stufig=ps, ecken=pe_)
            if ps and ps["stufiger"]: gruende.append(f"STUFIGER ALS BESTAND stufig {_proz(st_b or 0.0)}->{_proz(st_n)} % (Kachelmittel +{1e4 * ps['d'] * fl_n:.0f} cm2 > Zelle W^2 {1e4 * a_min:.0f} cm2)")
            if pe_ and pe_["stufiger"]: gruende.append(f"STUFIGER ALS BESTAND Ecken/m {B_['ecken_je_m']:.1f}->{N_['ecken_je_m']:.1f}")
        else: e["bestand"] = None
        e["urteil"] = "ROT" if gruende else "gruen"; e["gruende"] = gruende; erg[z] = e
        rot += [f"{z} {g}" for g in gruende]
    gemessen = [z for z, e in erg.items() if e.get("foto") is not None]
    if not gemessen and not rot: rot.append("NICHT GEMESSEN (keine Zone mit Netz)")
    return dict(zonen=erg, rot=rot, gemessen=len(gemessen))


def toleranz_fotos(od, fotos, mitte, faktor_px=PX_TOL, d_min=None):
    """Fototoleranz der Zone (m): feinstes Zonenfoto mit Messkamera, Meter je Pixel am Zonenmittel x max(faktor_px, rms_px). -> (toleranz, quelle)."""
    import neben_details as ND
    d_min = d_min if d_min is not None else D_MIN_H0_MM * 87 / 1000.0
    best = None
    for f_ in fotos or []:
        try: K = json.load(open(os.path.join(od, "messprotokoll", "K-" + f_ + ".json")))["kamera"]
        except Exception: continue
        if not isinstance(K, dict) or "rvec" not in K or "f_px" not in K: continue
        R, t, f, cx, cy, C = ND.kamera_matrix(K); X = R @ np.asarray(mitte, float) + t
        if X[2] <= 0.5: continue
        tol = float(X[2]) / float(f) * max(faktor_px, float(K.get("rms_px") or 0.0))
        if best is None or tol < best[0]: best = (tol, f_)
    if best is None: return 0.5 * d_min, "Druckmindestmass/2 (keine Messkamera der Zone)"
    return min(best[0], 0.5 * d_min), f"Foto {best[1]}: {best[0] * 100:.2f} cm" + (" (gekappt auf d_min/2)" if best[0] > 0.5 * d_min else "")


def zonen_messen(zonen_dir, best_dir, geos, faktor, tol_von, nur=None):
    """Zonen-STLs neu (zonen_dir) und Bestand (best_dir) mit demselben Kachelrahmen messen. tol_von(zone, mitte) -> (toleranz, quelle). -> (neu, best)."""
    neu, best = {}, {}
    namen = sorted({os.path.basename(p)[:-4] for p in glob.glob(os.path.join(zonen_dir, "*.stl"))} | ({os.path.basename(p)[:-4] for p in glob.glob(os.path.join(best_dir, "*.stl"))} if best_dir else set()))
    for z in namen:
        if nur and z not in nur: continue
        mn = netz_laden(os.path.join(zonen_dir, z + ".stl"), faktor) if os.path.exists(os.path.join(zonen_dir, z + ".stl")) else None
        mb = netz_laden(os.path.join(best_dir, z + ".stl"), faktor) if best_dir and os.path.exists(os.path.join(best_dir, z + ".stl")) else None
        if mn is None and mb is None: continue
        ref = mb if mb is not None else mn; tol, q = tol_von(z, ref.triangles_center.mean(0))
        g = geos.get(z); _, _, sz = _rahmen(g, ref.vertices); S = sz(np.r_[ref.vertices, mn.vertices if mn is not None else ref.vertices])
        kach = (float(S[:, 0].min()), float(S[:, 0].max()), float(S[:, 1].min()), float(S[:, 1].max()))
        if mn is not None: neu[z] = messen(mn, tol, g, kach); neu[z]["toleranz_quelle"] = q
        if mb is not None: best[z] = messen(mb, tol, g, kach)
    return neu, best


def bild(m, sf, geo, pfad, titel=""):
    """Frontansicht der Zone im Zonenrahmen (Fassade: u, z; rund: Umfang, z), Flaechen grau nach Neigung, stufige Flanken ROT. Nur Bericht."""
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
    haupt, _, sz = _rahmen(geo, m.vertices); T = m.triangles; F = len(T)
    P = sz(T.reshape(-1, 3)).reshape(F, 3, 2)
    tiefe = (T.mean(1) @ haupt) if haupt is not None and (geo or {}).get("art") == "fassade" else -np.abs(m.face_normals[:, 2])
    sh = np.clip(np.abs(m.face_normals @ haupt) if haupt is not None else 0.7, 0.25, 1.0) * 0.85
    col = np.c_[sh * np.ones(F), sh * np.ones(F), sh * np.ones(F), np.ones(F)]; col[sf] = [0.9, 0.0, 0.0, 1.0]
    sp = np.ptp(P[:, :, 0], axis=1); gut = sp <= 10 * max(float(np.median(sp)), 1e-6) + 1e-3      # Rundteile: Dreiecke ueber die Naht (-pi/pi) nicht quer durchs Bild
    o_ = np.argsort(tiefe); o_ = o_[gut[o_]]; o_ = np.r_[o_[~sf[o_]], o_[sf[o_]]]                # stufige Flanken obenauf
    fig, ax = plt.subplots(figsize=(10, 10)); ax.add_collection(PolyCollection(P[o_], facecolors=col[o_], edgecolors="none"))
    ax.autoscale(); ax.set_aspect("equal"); ax.set_title(titel, fontsize=9); fig.savefig(pfad, dpi=100, bbox_inches="tight"); plt.close(fig)


def zeilen(U):
    """Tabelle in Worten (keine breiten Tabellen): je Zone ein Satz."""
    out = []
    for z, e in sorted(U["zonen"].items()):
        if "stufig" not in e: out.append(f"  {z}: {e.get('urteil')} - {e.get('grund', '')}"); continue
        if e.get("foto") is None: out.append(f"  {z}: {e['urteil']} - " + "; ".join(e.get("gruende") or [])); continue      # NICHT GEMESSEN
        s = (f"  {z}: {e['urteil']} - {e['dreiecke']} Dreiecke, {_proz(e['stufig'])} % stufig = {1e4 * e['stufig_flaeche_m2']:.0f} cm2 (Zelle W^2 {1e4 * e['mindest_flaeche_m2']:.0f} cm2, "
             + f"schraeg {_proz(e['schraeg'])} %), {e['ecken_je_m']:.1f} Ecken/m, "
             + ("Flankenbreite -" if e["zelle_flanke_m"] is None else f"Flankenbreite {1000 * e['zelle_flanke_m']:.1f} mm")
             + f" gegen Fototoleranz {100 * e['toleranz_m']:.1f} cm")
        if e.get("bestand_dreiecke") is not None: s += f"; Bestand {e['bestand_dreiecke']} Dreiecke, {_proz(_zahl(e['bestand_stufig']) or 0.0)} % stufig, {e['bestand_ecken_je_m']:.1f} Ecken/m"
        if e["gruende"]: s += " -> " + "; ".join(e["gruende"])
        out.append(s)
    return out


def main(argv=None):
    """29.11.2026: Arbeitsordner (pfade.arbeitsordner, Datenplatte) leben bis zum Ende von main und werden danach IMMER entfernt (auch bei Ausnahme/SIGTERM)."""
    global _ARBEIT
    import contextlib
    with contextlib.ExitStack() as _ARBEIT:
        return _main(argv)


_ARBEIT = None


def _main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt", nargs="?"); ap.add_argument("--stl"); ap.add_argument("--daten"); ap.add_argument("--aus")
    ap.add_argument("--zonen_dir", help="neue Zonen-STLs direkt (statt aus dem Modell-STL auszuschneiden)"); ap.add_argument("--bestand_dir", help="Bestand-Zonen-STLs (Standard: bestand.json stl_ablage/zonen)")
    ap.add_argument("--einheit", choices=("mm", "m"), help="Einheit der Zonen-STLs (Standard aus objekt.json: mm H0 -> x stl_massstab/1000)")
    ap.add_argument("--toleranz", type=float, help="Fototoleranz in m fuer alle Zonen (Tests; sonst aus den Messkameras)"); ap.add_argument("--k", type=float, default=2.0)
    ap.add_argument("--geo", help="JSON {zone: geo} (Tests)")
    a = ap.parse_args(argv)
    obj, od, B = {}, None, None
    if a.objekt:
        op = os.path.abspath(a.objekt); od = os.path.dirname(op); obj = json.load(open(op))
        try: B = json.load(open(os.path.join(od, "bestand", "bestand.json")))
        except Exception: B = None
    aus = a.aus or (os.path.join(od, "audit", "stufigkeit_tor.json") if od else None)
    if not aus: ap.error("--aus fehlt")
    h0 = float(obj.get("stl_massstab", 87)) / 1000.0
    fk = 1.0 if a.einheit == "m" else h0 if a.einheit == "mm" else (h0 if obj.get("stl_einheit_mm", True) else 1.0)
    geos = json.load(open(a.geo)) if a.geo else {}; fotos = {}
    for z, e in ((B or {}).get("zonen") or {}).items():
        if e.get("geo"): geos.setdefault(z, e["geo"])
        fotos[z] = e.get("fotos") or []
    zd = a.zonen_dir; stl = None; hinweis = ""
    if not zd and od:
        import bestand_tor as BT
        stl = a.stl or os.path.join(R0, obj.get("stl") or f"modelle/stl/{os.path.basename(od)}_1-87.stl")
        Z_ = BT.zonen_einfrieren(od, a.daten or os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(od)), 8) if os.path.exists(os.path.join(od, "audit", "neben_details.json")) else {}
        for z, g in geos.items(): Z_[z] = dict(geo=g, fotos=fotos.get(z) or (Z_.get(z) or {}).get("fotos") or [])
        for z, e in Z_.items(): geos[z] = e["geo"]; fotos.setdefault(z, e.get("fotos") or [])
        zd = _ARBEIT.enter_context(__import__("pfade").arbeitsordner("stufig_zonen_"))   # 29.11.2026: Datenplatte + immer aufraeumen (vorher /tmp)
        if os.path.exists(stl) and Z_: print(f"Zonen: {len(Z_)}, im Modell ausgeschnitten {BT.teile_ausschneiden(stl, obj, Z_, zd)}")
        else: hinweis = f"keine Zonen (neben_details/bestand) oder STL fehlt ({stl})"
    bd = a.bestand_dir or (os.path.join(B["stl_ablage"], "zonen") if B and B.get("stl_ablage") and os.path.isdir(os.path.join(B["stl_ablage"], "zonen")) else None)
    tol_von = (lambda z, mt: (a.toleranz, "vorgegeben (--toleranz)")) if a.toleranz else (lambda z, mt: toleranz_fotos(od, fotos.get(z), mt) if od else (0.5 * D_MIN_H0_MM * 87 / 1000.0, "Druckmindestmass/2"))
    neu, best = zonen_messen(zd, bd, geos, fk, tol_von) if zd and os.path.isdir(zd) else ({}, {})
    U = urteil(best, neu, k=a.k)
    if hinweis and not neu: U["rot"] = [r for r in U["rot"] if not r.startswith("NICHT GEMESSEN")] + [f"NICHT GEMESSEN: {hinweis}"]
    bericht = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stl=stl, zonen_dir=zd, bestand_dir=bd, k=a.k, **U, messung=dict(neu=neu, bestand=best))
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True)
    bilder = {}
    for z, e in U["zonen"].items():                                          # Bild je roter Zone (Bild schlaegt Zahl); Fehler hier machen das Tor nicht gruen/rot
        if e.get("urteil") != "ROT" or not zd: continue
        try:
            m_ = netz_laden(os.path.join(zd, z + ".stl"), fk); sf_ = messen(m_, neu[z]["toleranz_m"], geos.get(z), maske=True)[0]
            bp_ = os.path.join(os.path.dirname(os.path.abspath(aus)), f"stufigkeit_{z}.jpg"); bild(m_, sf_, geos.get(z), bp_, f"{z}: " + "; ".join(e["gruende"])[:160]); bilder[z] = bp_
        except Exception as ex: print(f"  Bild {z} nicht erstellt: {type(ex).__name__} {ex}")
    bericht["bilder"] = bilder
    json.dump(bericht, open(aus, "w"), indent=1, ensure_ascii=False)
    if zd and zd != a.zonen_dir: __import__("shutil").rmtree(zd, ignore_errors=True)      # eigener Ausschnitt-Ordner (Zonen-STLs bis 60 MB je Zone)
    print(f"STUFIGKEIT je Zone ({U['gemessen']} gemessen, Bestand {'ja' if best else 'nein'}):")
    for s in zeilen(U): print(s)
    for r in U["rot"]: print("STUFIGKEIT ROT: " + r, flush=True)
    print("->", aus)
    return RC_ROT if U["rot"] else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
