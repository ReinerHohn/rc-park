#!/usr/bin/env python3
"""durchfahrt_pruefen.py - Ist eine gebaute Bogenoeffnung eine DURCHFAHRT durch das ganze Gebaeude? (21.11.2026, Kettenstufe 'fenster' nach oeffnungen_bogen)

Anlass (Kettenlauf Schwabentor 21.11.): das Stadttor f00 war gebaut (Spitzbogen, Durchblick im Ebenen-Sweep belegt), aber nur als Nische von 0,6 m (ANNAHME). Ursache:
tools/oeffnungen_bogen.py erkennt eine Durchfahrt nur, wenn die GEGENSEITE (Normale entgegengesetzt) selbst einen Bogenkandidaten des Parsings hat (Fall a/b). Am Schwabentor
liegt gegenueber von f00 die Fassade f01 mit nur 4 Fotos - das Parsing fand dort nichts, kein Sweep, also 'kein Gegenstueck' -> Nische. Die Fotos der Torseite sehen aber
TIEF in den Torweg hinein: die dichte Wolke (aus diesen Fotos trianguliert) hat Gewoelbe-/Laibungspunkte in jeder Tiefe bis zur Gegenseite und keine Rueckwand.

Pruefung je gebauter Oeffnung ohne Durchfahrt (nur LAGE aus der Wolke - die Form bleibt die aus dem Wandbild/Sweep):
  1. Gegenseite = Fassade mit entgegengesetzter Normalen (n_a . n_b < -0,9), Dicke = Abstand der Ebenen; die Oeffnung muss quer in deren Breite liegen.
  2. LAIBUNG DURCHGEHEND: die Seitenwand des Torwegs (Streifen +-LAIBUNG_M um die Torkante, z unter dem Kaempfer) hat in jeder Tiefenscheibe (SCHEIBE_M) von 1 m hinter der
     Wand bis Dicke - 0,5 m mind. MIN_PUNKTE Wolkenpunkte und KONTRAST x so viele wie ein Kontrollstreifen im Mauerwerk daneben - auf mind. einer Seite in ANTEIL_SCHEIBEN
     der Scheiben. Eine Nische endet an ihrer Rueckwand; Streupunkte im Inneren (erste Fassung zaehlte alle Punkte im Querschnitt: massive Wand neben dem Tor 'bestand' auch) haben keinen Kontrast.
  3. KEINE RUECKWAND: keine Tiefenscheibe ab 1 m hinter der Wand deckt das Rechteck unter dem Kaempfer (Zellen ZELLE_M, Rand RAND_M) zu mehr als RUECKWAND_DECKUNG ab.
     28.11.2026 DICHTEUNABHAENGIG: eine Zelle zaehlt erst ab (Flaechendichte der Laibung derselben Scheibe x Zellflaeche / KONTRAST) Punkten, Guard: Laibung ungesehen ->
     1 Punkt (alte Regel). Vorher >= 1 Punkt: die VEREINTE Schwabentor-Wolke (mehr Streupunkte) hatte Deckung 0,76 -> Torweg verworfen, 0,0 m2 Durchfahrt im Modell.
     Vereinte Wolke (vereint.json + vereint_modell.ply.quellen.npy neben der Wolke): Punkte aus Bloecken 'eigene Schicht' einer Nicht-Bezugsquelle (Lage nicht belegt)
     zaehlen nicht in die Entscheidung, nur separat im Beleg (beleg_durchfahrt.quellen). Test: tools/test_durchfahrt_dichte.py.
Treffer -> durchfahrt=True, gegen=<id>, tiefe_m = Dicke + 0,6 (Querschnitt dieser Seite gerade durch das ganze Gebaeude, ANNAHME), beleg_durchfahrt {scheiben, deckung}.
  4. INNENFORM (26.11.2026, innen_querschnitt): Stirntiefen, flache Decke, Innenwaende aus der Wolke -> x['innen'] {decke, u_links, u_rechts, stirn_vorn, stirn_hinten, dicke};
     bauteile.oeffnungen_aus_json baut dann den Bogen nur an den Stirnen und innen einen Kasten bis zur Decke. Ohne Befund kein 'innen' (Rueckfall: Prisma ganze Tiefe).
     Auch fuer schon vorhandene Durchfahrten (Fall a/b) nachgetragen. Beleg (Profile, Haeufungen, Zwickel-Gegenprobe) in x['beleg_innen'].
Aufruf: durchfahrt_pruefen.py <fassaden.json> <oeffnungen_auto.json> --wolke <punkte.npy>   (schreibt oeffnungen_auto.json in place)
rc 0 = mind. eine Durchfahrt (neu oder schon da), rc 3 = keine.
"""
import sys, os, json, argparse, numpy as np

BODEN_M = 0.5          # Boden/Fahrbahn und Leute/Autos darauf ausblenden
RAND_M = 0.3           # Laibung/Gewaende am Rand ausblenden (die Seitenwaende des Torwegs liegen auf dem Rand)
SCHEIBE_M = 1.0        # Tiefenscheibe
MIN_PUNKTE = 10        # Punkte je Scheibe und Laibungsstreifen, damit sie als 'gesehen' zaehlt
KONTRAST = 2.0         # ... und mind. doppelt so viele wie im Kontrollstreifen dahinter (im Mauerwerk): die Wolke hat im Inneren Streupunkte (Schwabentor einige 100 je m3)
LAIBUNG_M = 0.4        # halbe Breite des Laibungsstreifens um die Torkante (Kante aus dem Wandbild auf ~5 cm, Laibung leicht schraeg/verputzt)
KONTROLLE_M = (0.8, 1.6)  # Kontrollstreifen 0,8-1,6 m seitlich der Laibung, BEIDE Richtungen (Mauerwerk aussen, Torweg innen): eine Laibung ist eine duenne Flaeche, kein Streuband
ANTEIL_SCHEIBEN = 0.7  # Anteil gesehener Scheiben bis zur Gegenseite (eine Laibungsseite reicht - die andere liegt oft im Schatten)
RUECKWAND_DECKUNG = 0.6  # eine Rueckwand fuellt das Rechteck unter dem Kaempfer weitgehend (Schwabentor-Torweg max. 0,38 ab 1 m Tiefe)
ZELLE_M = 0.25


def pruefen(W, o, d, n, x, dicke):
    """W: Punkte (k x 3), Fassadenrahmen o/d/n, Oeffnung x (u, breite, kaempfer, scheitel, unten), Dicke bis zur Gegenseite.
    -> dict(ok, laibung {links, rechts: [[seite, kontrolle] je Scheibe]}, gesehen_anteil, max_deckung, grund)."""
    u = (W[:, :2] - o) @ d; w = -((W[:, :2] - o) @ n); z = W[:, 2]          # w > 0 = hinter der Wand (ins Gebaeude)
    zb = float(x.get("unten", 0.0)); hb = x["breite"] / 2; uc = x["u"]
    hz = (z > zb + BODEN_M) & (z < x["kaempfer"]) & (w > 1.0) & (w < dicke - 0.5)
    kanten = np.arange(1.0, dicke - 0.5 + 1e-9, SCHEIBE_M)
    if len(kanten) < 3: return dict(ok=False, grund=f"zu duenn fuer eine Durchfahrtspruefung ({dicke:.1f} m)")
    sei = {}
    for nm, sg in (("links", -1), ("rechts", 1)):
        ui = uc + sg * hb; st = hz & (np.abs(u - ui) < LAIBUNG_M); ka = np.abs(u - ui)
        ko = hz & (ka > KONTROLLE_M[0]) & (ka < KONTROLLE_M[1]) & (sg * (u - ui) > 0); ki = hz & (ka > KONTROLLE_M[0]) & (ka < KONTROLLE_M[1]) & (sg * (u - ui) < 0)   # Mauerwerk aussen / Torweg innen
        wl, wk, wi = w[st], w[ko], w[ki]; sei[nm] = [[int(((wl >= a) & (wl < b)).sum()), max(int(((wk >= a) & (wk < b)).sum()), int(((wi >= a) & (wi < b)).sum()))] for a, b in zip(kanten[:-1], kanten[1:])]
    ant = {nm: float(np.mean([s_ >= MIN_PUNKTE and s_ >= KONTRAST * max(k_, 1) for s_, k_ in v])) for nm, v in sei.items()}
    # RUECKWAND (28.11.2026 dichteunabhaengig): eine Zelle zaehlt erst ab min_pkt Punkten, min_pkt aus der Laibung DERSELBEN Tiefenscheibe: Flaechendichte der besser
    # gesehenen Seitenwand (Punkte im Laibungsstreifen / (SCHEIBE_M x Hoehe)) x Zellflaeche / KONTRAST - eine Wand quer im Torweg, von denselben Kameras gesehen, ist mind.
    # halb so dicht wie die Seitenwand (frontal eher dichter), Streupunkte im Freiraum nicht. Vorher >= 1 Punkt: Schwabentor Kettenwolke 0,39 (bestanden), VEREINTE Wolke
    # 0,76 (verworfen, Log 27.11. 18:43) - je dichter die Wolke, desto sicherer verschwand der Torweg. Guard: Laibung der Scheibe < MIN_PUNKTE (ungesehen, keine Dichte) ->
    # Rueckfall 1 Punkt je Zelle (alte Regel, eher 'Wand' als 'Durchfahrt'). Die alte Deckung (>= 1 Punkt) steht nur im Beleg.
    rq = (np.abs(u - uc) < hb - RAND_M) & hz; dmax = 0.0; dmax1 = 0.0; nu = max(1, int(2 * (hb - RAND_M) / ZELLE_M)); nz = max(1, int((x["kaempfer"] - zb - BODEN_M) / ZELLE_M))
    h_lb = max(x["kaempfer"] - zb - BODEN_M, ZELLE_M); je = []
    for i, (a, b) in enumerate(zip(kanten[:-1], kanten[1:])):
        ref = max(sei["links"][i][0], sei["rechts"][i][0]); rueck = ref < MIN_PUNKTE
        mp = 1.0 if rueck else max(1.0, ref / (SCHEIBE_M * h_lb) * ZELLE_M * ZELLE_M / KONTRAST)
        r = rq & (w >= a) & (w < b); d1 = dr = 0.0
        if r.any():
            iu = np.clip(((u[r] - uc + hb - RAND_M) / ZELLE_M).astype(int), 0, nu - 1); iz = np.clip(((z[r] - zb - BODEN_M) / ZELLE_M).astype(int), 0, nz - 1)
            c = np.bincount(iu * nz + iz, minlength=nu * nz); d1 = float((c >= 1).mean()); dr = float((c >= mp).mean())
        dmax = max(dmax, dr); dmax1 = max(dmax1, d1)
        je.append(dict(w=[round(float(a), 2), round(float(b), 2)], laibung=int(ref), min_pkt=round(mp, 1), deckung=round(dr, 2), deckung_1pkt=round(d1, 2), rueckfall=rueck))
    best = max(ant.values()); ok = best >= ANTEIL_SCHEIBEN and dmax <= RUECKWAND_DECKUNG
    grund = None if ok else ("Rueckwand im Torweg (Deckung %.2f)" % dmax if dmax > RUECKWAND_DECKUNG else "Laibung nicht bis zur Gegenseite gesehen (beste Seite %.0f %% der Tiefenscheiben)" % (100 * best))
    n_rf = sum(e["rueckfall"] for e in je)
    sh = dict(name="durchfahrt_pruefen.zelle_min_punkte", wert=[e["min_pkt"] for e in je], fallback=1, annahme=n_rf > 0,
              quelle=("Laibungsdichte je Tiefenscheibe / KONTRAST" + (f"; ANNAHME: feste Zahl 1 in {n_rf} Scheibe(n) ohne gesehene Laibung (< MIN_PUNKTE)" if n_rf else "")))
    return dict(ok=ok, laibung=sei, gesehen_anteil={k_: round(v_, 2) for k_, v_ in ant.items()}, max_deckung=round(dmax, 2), max_deckung_1pkt=round(dmax1, 2),
                rueckwand_je_scheibe=je, schwellen_herleitung=[sh], grund=grund)


def _laeufe(werte, schwelle):
    """Zusammenhaengende Laeufe (i0, i1 exklusiv) von Stufen mit werte >= schwelle."""
    L = []; i0 = None
    for i, v in enumerate(list(werte) + [-1.0]):
        if v >= schwelle and i0 is None: i0 = i
        elif v < schwelle and i0 is not None: L.append((i0, i)); i0 = None
    return L


def _bogen_z(form, hb, kaempfer, scheitel, a):
    """Hoehe der Bogenlinie im Abstand a von der Mitte (nur Gebietsgrenze fuer die Zwickel-Gegenprobe): Spitzbogen aus zwei Kreisboegen, sonst halbe Ellipse."""
    a = np.minimum(np.abs(a), hb); h = max(scheitel - kaempfer, 1e-6)
    if form == "spitz" and h >= hb:
        R = (hb * hb + h * h) / (2 * hb); return kaempfer + np.sqrt(np.maximum(R * R - (R - hb + a) ** 2, 0.0))
    return kaempfer + h * np.sqrt(np.maximum(1.0 - (a / hb) ** 2, 0.0))


def innen_querschnitt(W, o, d, n, x, dicke):
    """INNENFORM des Torwegs (26.11.2026, Freiraum-Tor Schwabentor x-1.8y15.3z6.5: Foto 113602 zeigt hinter dem Spitzbogen eine FLACHE Balkendecke und gerade Waende,
    das Modell hatte ein Spitzbogen-Prisma ueber die ganze Tiefe - die Gewoelbezwickel standen 0,7-0,9 m im Freiraum). Nur dichte Wolke (Lage), keine neue Schwelle:
    Raster ZELLE_M, Kontrast KONTRAST, Rand RAND_M, Boden BODEN_M, Suchbreite KONTROLLE_M[1], Randzone SCHEIBE_M (wie pruefen()).
      1. STIRNEN: Punkte je ZELLE_M-Tiefenscheibe auf der Bogenlinie (+- ZELLE_M, quer |u-uc| < hb - RAND_M, ueber dem Kaempfer). Die Laibung des Stirnbogens ist dort
         dicht, ein hoeherer Innenraum dort leer (Streupunkte); Laufende = Flanke (unter 1/KONTRAST des Laufmedians). Stirn vorn = Lauf >= KONTRAST x Median, der in den ersten SCHEIBE_M hinter der Fassade beginnt; hinten ebenso von der Gegenseite.
         Ein durchgehendes Gewoelbe hat in jeder Scheibe gleich viele Punkte -> kein Lauf -> keine Innenform (Rueckfall Prisma).
      2. DECKE: Anteil belegter (u x Tiefe)-Zellen je ZELLE_M-Hoehenstufe zwischen den Stirnen; Grundpegel = Median der Stufen unter dem Kaempfer (belegter Freiraum, durch
         pruefen() gesichert - der Median ueber alle Hoehen haengt an der Suchobergrenze); Decke = OBERSTE Haeufung >= KONTRAST x Grundpegel, Hoehe = Median der Punkt-z darin.
      3. WAENDE: Anteil belegter (Tiefe x z)-Zellen je ZELLE_M-Querscheibe bis hb + KONTROLLE_M[1] neben der Mitte (z Boden..Decke); Grundpegel = Median der Scheiben im
         lichten Bogen; Wand je Seite = AEUSSERSTE Haeufung, Lage = Median der Punkt-u darin. Ohne Haeufung: Stirnkante (ANNAHME, im beleg).
      4. GEGENPROBE ZWICKEL: Punkte je Tiefenscheibe ueber der Bogenlinie (+ ZELLE_M) und unter der Decke - die Rueckseite der Stirnwand waere dort eine Haeufung (beleg, nur gemeldet).
    -> dict(ok, decke, u_links, u_rechts, stirn_vorn, stirn_hinten, beleg) - Tiefen w ab der Fassadenebene (o), u wie x['u']; ok False mit grund = Rueckfall Prisma."""
    u = (W[:, :2] - o) @ d; w = -((W[:, :2] - o) @ n); z = W[:, 2]
    zb = float(x.get("unten", 0.0)); hb = x["breite"] / 2; uc = x["u"]; k = float(x["kaempfer"]); s = float(x["scheitel"]); a = u - uc
    ns = int(np.ceil(dicke / ZELLE_M)); nr = int(SCHEIBE_M / ZELLE_M); beleg = {}

    def stirnen():
        # nur Punkte AUF der Bogenlinie (+- ZELLE_M): ein Balken/eine Leitung quer durch den Torweg liegt waagrecht und kreuzt sie nur an einer Stelle (erste Fassung
        # mit dem ganzen Band Kaempfer..Scheitel: Balken z 5,3 dicht hinter der Stirn verlaengerte sie am Schwabentor um 0,75 m)
        band = (np.abs(a) < hb - RAND_M) & (z > k) & (np.abs(z - _bogen_z(x.get("form"), hb, k, s, a)) < ZELLE_M) & (w >= 0) & (w < dicke)
        cnt = np.bincount(np.clip((w[band] / ZELLE_M).astype(int), 0, ns - 1), minlength=ns).astype(float)
        sw = KONTRAST * max(float(np.median(cnt)), 1.0); L = _laeufe(cnt, sw); vorn = [l for l in L if l[0] < nr]; hint = [l for l in L if l[1] > ns - nr]
        bl = dict(punkte_je_scheibe=cnt.astype(int).tolist(), schwelle=round(sw, 1), laeufe=[[round(i0 * ZELLE_M, 2), round(i1 * ZELLE_M, 2)] for i0, i1 in L])
        if not vorn or not hint or vorn[0] == hint[-1]: return None, None, bl
        # Flanke: die Laibung endet, wo die Dichte unter 1/KONTRAST ihres eigenen Medians faellt (Auslaeufer dicht hinter der Stirn)
        (v0, v1), (h0, h1) = vorn[0], hint[-1]; mv = float(np.median(cnt[v0:v1])) / KONTRAST; mh = float(np.median(cnt[h0:h1])) / KONTRAST
        while v1 - 1 > v0 and cnt[v1 - 1] < mv: v1 -= 1
        while h0 + 1 < h1 and cnt[h0] < mh: h0 += 1
        bl.update(flanke_vorn=round(v1 * ZELLE_M, 2), flanke_hinten=round(h0 * ZELLE_M, 2))
        return min(v1 * ZELLE_M, dicke), max(dicke - h0 * ZELLE_M, 0.0), bl

    z_ = lambda i: zb + BODEN_M + i * ZELLE_M
    def decke_profil(w0, w1):
        """Anteil belegter (u x Tiefe)-Zellen je Hoehenstufe. Decke = oberste Haeufung >= KONTRAST x Grundpegel UND >= Spitze / KONTRAST (Spitze = staerkste Stufe
        ueber dem Kaempfer): trennt Decke von Einbauten darunter (Balken z 5,3 am Schwabentor) und duennem Rauschen darueber (z 8,5: 0,16 bei Grundpegel 0,08).
        einbau (nur im beleg) = lose Haeufungen (nur KONTRAST x Grundpegel) ueber dem Kaempfer und ganz unter der Decke."""
        qi = (np.abs(a) < hb - RAND_M) & (w > w0) & (w < w1) & (z > zb + BODEN_M)
        nu = max(1, int(2 * (hb - RAND_M) / ZELLE_M)); nw = max(1, int((w1 - w0) / ZELLE_M))
        iu = np.clip(((a[qi] + hb - RAND_M) / ZELLE_M).astype(int), 0, nu - 1); iw = np.clip(((w[qi] - w0) / ZELLE_M).astype(int), 0, nw - 1); zq = z[qi]
        iz = ((zq - zb - BODEN_M) / ZELLE_M).astype(int); nz = int(iz.max()) + 1 if len(iz) else 0
        anteil = np.array([len(set((iu[iz == j] * nw + iw[iz == j]).tolist())) / (nu * nw) for j in range(nz)])
        nk = int((k - zb - BODEN_M) / ZELLE_M)
        if nk < 1 or nz <= nk: return dict(grund="kein Freiraum unter dem Kaempfer / keine Punkte darueber")
        grund_ = float(np.median(anteil[:nk])); lose = KONTRAST * max(grund_, 1.0 / (nu * nw)); sd = max(lose, float(anteil[nk:].max()) / KONTRAST)
        Ld = [l for l in _laeufe(anteil, sd) if l[1] > nk]
        bl = dict(anteil=[round(v, 2) for v in anteil], z0=round(zb + BODEN_M, 3), grundpegel=round(grund_, 3), schwelle=round(sd, 3),
                  haeufungen=[[round(z_(i0), 2), round(z_(i1), 2), round(float(anteil[i0:i1].max()), 2)] for i0, i1 in Ld])
        if not Ld or float(anteil[nk:].max()) < lose: return dict(grund="keine Deckenhaeufung ueber dem Kaempfer", beleg=bl)
        i0, i1 = Ld[-1]; bl["einbau"] = [[round(z_(j0), 2), round(z_(j1), 2)] for j0, j1 in _laeufe(anteil, lose) if j1 > nk and j1 <= i0]   # nur gemeldet (Balken/Lampen, ohne Masse)
        return dict(decke=float(np.median(zq[(iz >= i0) & (iz < i1)])), nw=nw, beleg=bl)

    # 1. Stirnen, 2. Decke zwischen den Stirnen
    st_v, st_h, beleg["stirn"] = stirnen()
    if st_v is None: return dict(ok=False, grund="keine abgegrenzte Stirnlaibung (Bogenlinie in jeder Tiefe gleich dicht = durchgehendes Gewoelbe, oder ungesehen)", beleg=beleg)
    w0, w1 = st_v, dicke - st_h
    if w1 - w0 < 2 * ZELLE_M: return dict(ok=False, grund=f"Stirnen fuellen die Tiefe ({st_v:.2f} + {st_h:.2f} von {dicke:.2f} m)", beleg=beleg)
    D = decke_profil(w0, w1)
    if "beleg" in D: beleg["decke"] = D["beleg"]
    if "decke" not in D: return dict(ok=False, grund=D["grund"], beleg=beleg)
    decke, nw = D["decke"], D["nw"]
    if decke <= s: return dict(ok=False, grund=f"oberste Haeufung z {decke:.2f} nicht ueber dem Stirnscheitel {s:.2f} (Einbau wie Balken/Leitung, Decke ungesehen) - "
                                "eine Decke unter dem Scheitel wuerde den Torweg schliessen", beleg=beleg)
    # 3. Waende
    ur = hb + KONTROLLE_M[1]; nq = int(2 * ur / ZELLE_M)
    qw = (np.abs(a) < ur) & (w > w0) & (w < w1) & (z > zb + BODEN_M) & (z < decke)
    nwz = max(1, int((decke - zb - BODEN_M) / ZELLE_M))
    ia = np.clip(((a[qw] + ur) / ZELLE_M).astype(int), 0, nq - 1); cz = np.clip(((w[qw] - w0) / ZELLE_M).astype(int), 0, nw - 1) * nwz + np.clip(((z[qw] - zb - BODEN_M) / ZELLE_M).astype(int), 0, nwz - 1)
    aq = np.array([len(set(cz[ia == j].tolist())) / (nw * nwz) for j in range(nq)]); mitte = np.abs((np.arange(nq) + 0.5) * ZELLE_M - ur) < hb - RAND_M
    gw = float(np.median(aq[mitte])); swd = KONTRAST * max(gw, 1.0 / (nw * nwz)); Lw = _laeufe(aq, swd); jm = nq // 2
    beleg["waende"] = dict(anteil=[round(v, 2) for v in aq], u0=round(uc - ur, 3), grundpegel=round(gw, 3), schwelle=round(swd, 3))
    seiten = {}
    for nm, L_ in (("links", [l for l in Lw if l[1] <= jm]), ("rechts", [l for l in Lw if l[0] >= jm])):
        if not L_: seiten[nm] = (uc - hb if nm == "links" else uc + hb, "ANNAHME: keine Wandhaeufung - Stirnkante"); continue
        j0, j1 = L_[0] if nm == "links" else L_[-1]; aa = a[qw][(ia >= j0) & (ia < j1)]
        seiten[nm] = (float(uc + np.median(aa)), f"Haeufung u {uc - ur + j0 * ZELLE_M:+.2f}..{uc - ur + j1 * ZELLE_M:+.2f}, Anteil {aq[j0:j1].max():.2f}")
    beleg["waende"].update(links=seiten["links"][1], rechts=seiten["rechts"][1])
    # 4. Gegenprobe Zwickel (Rueckseite der Stirnwand)
    zw = (np.abs(a) < hb) & (z > _bogen_z(x.get("form"), hb, k, s, a) + ZELLE_M) & (z < decke - ZELLE_M) & (w >= 0) & (w < dicke)
    czw = np.bincount(np.clip((w[zw] / ZELLE_M).astype(int), 0, ns - 1), minlength=ns).astype(float); Lz = _laeufe(czw, KONTRAST * max(float(np.median(czw)), 1.0))
    beleg["zwickel"] = dict(punkte_je_scheibe=czw.astype(int).tolist(), laeufe=[[round(i0 * ZELLE_M, 2), round(i1 * ZELLE_M, 2)] for i0, i1 in Lz],
                            hinweis="Rueckseite der Stirnwand = Ende des ersten/Beginn des letzten Laufs; nur gemeldet (die Rueckseite blickt von der Torseite weg)")
    return dict(ok=True, decke=round(decke, 3), u_links=round(seiten["links"][0], 3), u_rechts=round(seiten["rechts"][0], 3), stirn_vorn=round(st_v, 3), stirn_hinten=round(st_h, 3),
                dicke=round(dicke, 3), beleg=beleg)


def innen_eintragen(x, W, o, d, n, dicke, fid=""):
    """innen_querschnitt -> x['innen'] (nur bei ok; sonst entfernt, Grund in x['beleg_innen']). Rueckgabe: True, wenn eine Innenform eingetragen wurde."""
    I = innen_querschnitt(W, o, d, n, x, dicke); bl = I.pop("beleg", {})
    x["beleg_innen"] = dict(bl, ok=I["ok"], grund=I.get("grund"), quelle="tools/durchfahrt_pruefen.py innen_querschnitt (dichte Wolke: Lage)")
    if not I["ok"]:
        x.pop("innen", None); print(f"  {fid} u {x['u']:+.2f}: keine Innenform ({I['grund']}) -> Bogenprisma ueber die ganze Tiefe"); return False
    I.pop("ok"); x["innen"] = I
    print(f"  {fid} u {x['u']:+.2f}: INNEN Decke {I['decke']:.2f} (Scheitel {x['scheitel']:.2f}), Waende u {I['u_links']:+.2f} / {I['u_rechts']:+.2f} (Stirnkanten {x['u'] - x['breite'] / 2:+.2f} / {x['u'] + x['breite'] / 2:+.2f}), "
          f"Stirn vorn {I['stirn_vorn']:.2f} / hinten {I['stirn_hinten']:.2f} von {dicke:.2f} m")
    return True


def quellen_lage(wolke, quellen=None, vereint=None):
    """Lage-Sicherheit je Punkt einer VEREINTEN Wolke (tools/wolke_vereinigen.py, 28.11.2026): Punkte einer Nicht-Bezugsquelle in einem Block, den das Blocktor
    dieser Quelle als 'eigene Schicht' fuehrt (Abweichung zur Bezugsquelle > max_abw, nicht nachpassbar - Schwabentor: handy_teil im Torweg 0,66-0,75 m versetzt),
    zaehlen nicht in die Entscheidung, nur separat im Beleg. Dateien neben der Wolke: vereint.json + vereint_modell.ply.quellen.npy (oder explizit).
    -> (unsicher bool je Punkt oder None, namen {index: name}, text). Guard: fehlende/unlesbare Dateien oder Laengen ungleich -> None (alle Punkte zaehlen, Text sagt warum)."""
    dd = os.path.dirname(os.path.abspath(wolke)); vj = vereint or os.path.join(dd, "vereint.json"); qn = quellen or os.path.join(dd, "vereint_modell.ply.quellen.npy")
    if not (os.path.isfile(vj) and os.path.isfile(qn)): return None, {}, "keine Quelleninfo (Einzelwolke) - alle Punkte zaehlen"
    try:
        V = json.load(open(vj)); Q = np.load(qn, mmap_mode="r"); n = np.load(wolke, mmap_mode="r").shape[0]
        namen = {int(k): v for k, v in (V.get("quellen_index") or {str(i): q["name"] for i, q in enumerate(V["quellen"])}).items()}; bm = float(V["block_m"])
    except (OSError, ValueError, KeyError, TypeError) as ex: return None, {}, f"Quelleninfo nicht lesbar ({type(ex).__name__}: {ex}) - alle Punkte zaehlen"
    if len(Q) != n: return None, namen, f"Quellen {len(Q)} != Punkte {n} - alle Punkte zaehlen"
    frei = {i: {tuple(np.floor(np.asarray(b["mitte"], float) / bm).astype(int).tolist()) for b in q.get("bloecke_eigene_schicht", [])}
            for i, q in enumerate(V["quellen"]) if q.get("rolle") != "Bezug"}
    return dict(Q=Q, frei=frei, block_m=bm), namen, "vereinte Wolke: Bloecke 'eigene Schicht' je Quelle ausgeschlossen"


def _ausschnitt(Wm, o, d, n, x, dicke, ql=None, stueck=2_000_000):
    """Punkte um den Torweg (|u - uc| < hb + KONTROLLE_M[1] + LAIBUNG_M, Tiefe -SCHEIBE_M..Dicke + SCHEIBE_M; deckt pruefen() und innen_querschnitt()) stueckweise aus
    der (memmap-)Wolke -> (W k x 3, unsicher bool k, quelle int k oder None). Haelt den Speicher klein (vereinte Wolke 27 Mio. Punkte)."""
    ur = x["breite"] / 2 + KONTROLLE_M[1] + LAIBUNG_M; Ws, Us, Qs = [], [], []
    for i in range(0, Wm.shape[0], stueck):
        P = np.asarray(Wm[i:i + stueck, :3], float); u = (P[:, :2] - o) @ d - x["u"]; w = -((P[:, :2] - o) @ n)
        m = (np.abs(u) < ur) & (w > -SCHEIBE_M) & (w < dicke + SCHEIBE_M); Ws.append(P[m])
        if ql is not None:
            q = np.asarray(ql["Q"][i:i + stueck])[m].astype(int); kb = np.floor(P[m] / ql["block_m"]).astype(int); un = np.zeros(int(m.sum()), bool)
            code = lambda k_: ((k_[..., 0] + 100_000) * 200_000 + (k_[..., 1] + 100_000)) * 200_000 + (k_[..., 2] + 100_000)
            for qi, fr in ql["frei"].items():
                s = q == qi
                if fr and s.any(): un[s] = np.isin(code(kb[s].astype(np.int64)), code(np.array(sorted(fr), np.int64)))
            Us.append(un); Qs.append(q)
        else: Us.append(np.zeros(int(m.sum()), bool))
    return np.concatenate(Ws), np.concatenate(Us), (np.concatenate(Qs) if ql is not None else None)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("fassaden"); ap.add_argument("oeffnungen"); ap.add_argument("--wolke", required=True)
    ap.add_argument("--quellen", help="uint8 Quelle je Punkt (Standard: vereint_modell.ply.quellen.npy neben der Wolke)"); ap.add_argument("--vereint", help="vereint.json (Standard: neben der Wolke)")
    a = ap.parse_args(argv)
    FL = {F.get("id"): F for F in json.load(open(a.fassaden))["fassaden"]}; OE = json.load(open(a.oeffnungen))
    W = None; n_df = 0; QL, QN, qtxt = None, {}, ""
    for fid, A in OE.items():
        if not isinstance(A, dict): continue
        for x in A.get("oeffnungen", []):
            if not x.get("gebaut") or "u" not in x: continue
            oa, da, na = (np.array(A[q], float) for q in ("o", "d", "n"))
            if x.get("durchfahrt"):
                n_df += 1; G = FL.get(x.get("gegen"))
                if G is not None and "innen" not in x and "beleg_innen" not in x:          # Durchfahrt schon da (oeffnungen_bogen Fall a/b, oder frueherer Lauf): Innenform nachtragen
                    if W is None: W = np.load(a.wolke, mmap_mode="r"); QL, QN, qtxt = quellen_lage(a.wolke, a.quellen, a.vereint)
                    dk = float(-(np.array(G["o"], float) - oa) @ na); Wl, Ul, _ = _ausschnitt(W, oa, da, na, x, dk, QL)
                    innen_eintragen(x, Wl[~Ul], oa, da, na, dk, fid)
                continue
            for gid, F in FL.items():
                if gid == fid: continue
                nb = np.array(F["n"], float)
                if na @ nb > -0.9: continue
                dicke = float(-(np.array(F["o"], float) - oa) @ na)
                ub = float((oa + x["u"] * da - np.array(F["o"], float)) @ np.array(F["d"], float)); r_ = F.get("raster") or {}
                if dicke <= 1.5 or (r_ and not (r_["u0"] <= ub <= r_["u0"] + r_["nu"] * r_["zelle"])): continue
                if W is None: W = np.load(a.wolke, mmap_mode="r"); QL, QN, qtxt = quellen_lage(a.wolke, a.quellen, a.vereint)
                Wl, Ul, Ql = _ausschnitt(W, oa, da, na, x, dicke, QL); W_ = Wl[~Ul]
                P = pruefen(W_, oa, da, na, x, dicke)
                qb = dict(text=qtxt, entscheidung="ohne unsichere Punkte" if Ul.any() else "alle Punkte", punkte_ausschnitt=int(len(Wl)), unsicher=int(Ul.sum()))
                if Ql is not None:
                    qb["je_quelle"] = {QN.get(int(i), str(i)): dict(punkte=int((Ql == i).sum()), unsicher=int(((Ql == i) & Ul).sum())) for i in np.unique(Ql)}
                if Ul.any():                                                             # separat gezaehlt: Ergebnis MIT den unsicheren Punkten (nur Beleg)
                    Pa = pruefen(Wl, oa, da, na, x, dicke); qb["mit_unsicheren"] = dict(ok=Pa["ok"], max_deckung=Pa.get("max_deckung"), gesehen_anteil=Pa.get("gesehen_anteil"), grund=Pa.get("grund"))
                print(f"{fid} u {x['u']:+.2f} gegen {gid} (Dicke {dicke:.2f} m): {'DURCHFAHRT' if P['ok'] else 'keine'} - Laibung gesehen {P.get('gesehen_anteil')}, Deckung max {P.get('max_deckung')} "
                      f"(Zelle ab {min((e['min_pkt'] for e in P.get('rueckwand_je_scheibe') or [dict(min_pkt=1)]))}-{max((e['min_pkt'] for e in P.get('rueckwand_je_scheibe') or [dict(min_pkt=1)]))} Pkt aus Laibungsdichte; "
                      f"alt >= 1 Pkt {P.get('max_deckung_1pkt')}), Quellen: {qb['entscheidung']}, {qb['unsicher']} unsicher von {qb['punkte_ausschnitt']}" + (f" ({P['grund']})" if P.get("grund") else ""))
                x["beleg_durchfahrt"] = dict(P, gegen=gid, dicke=round(dicke, 2), quellen=qb, quelle="tools/durchfahrt_pruefen.py (dichte Wolke: Lage)")
                if P["ok"]:
                    x.update(durchfahrt=True, gegen=gid, tiefe_m=round(dicke + 0.6, 3), dicke_m=round(dicke, 3), annahmen=[a_ for a_ in x.get("annahmen", []) if "kein Gegenstueck" not in a_] +
                             [f"ANNAHME: Durchfahrt mit DIESEM Querschnitt gerade durch das ganze Gebaeude ({dicke:.2f} m) - Gegenseite {gid} ohne eigenen Bogenkandidaten, Torweg in der Wolke durchgehend ohne Rueckwand"]); n_df += 1
                    if innen_eintragen(x, W_, oa, da, na, dicke, fid):              # Ausschnitt ohne lage-unsichere Punkte
                        x["annahmen"] = [a_ for a_ in x["annahmen"] if "DIESEM Querschnitt" not in a_] + [f"Querschnitt {x['form']} nur an den Stirnen (vorn {x['innen']['stirn_vorn']:.2f} m, hinten "
                            f"{x['innen']['stirn_hinten']:.2f} m), innen Kasten bis Decke {x['innen']['decke']:.2f} (Wolke); ANNAHME: Stirnbogen der Gegenseite {gid} = dieser Bogen (nicht eigens gemessen)"]
                    break
    json.dump(OE, open(a.oeffnungen, "w"), indent=1, ensure_ascii=False); print("->", a.oeffnungen, f"({n_df} Durchfahrt(en))")
    return 0 if n_df else 3


if __name__ == "__main__": sys.exit(main())
