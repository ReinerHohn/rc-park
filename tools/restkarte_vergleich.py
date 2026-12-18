#!/usr/bin/env python3
"""restkarte_vergleich.py - GEPAARTER VERGLEICH ZWEIER FINDER-RESTKARTEN je 3D-Zelle -> verortete Rueckschritt-Flecken (09.12.2026, Finder-Luecke KET147).
Verwandt: tools/abweichungsfinder.py (restkarte_ausgabe, --bezug), tools/abweichung_rauschen.py (Rauschband), tools/aenderung_foto_tor.py, tools/test_restkarte_vergleich.py.

ANLASS (Methoden-Review 09.12., Skill fehlersucher-luecke): Lot-Korrektur kurz_20261209_125459 war laut Bestenliste-Tor ein Rueckschritt von +4460 m Kante
(Dach 753 m, D1 700 m), die Finder-Flecken-Summe SANK aber 60,0 -> 58,8 (fairer Bestand 121041). URSACHE-KLASSE "Schwellen-Flecken-Summe ist nicht
monoton in der Abweichung": Schwere = Quote x Wurzel(Fleckflaeche) ueber Flecken ab TOL_M/MIN_QUOTE/MIN_FLECK - (a) eine Stelle mit schon vorhandenem
Fleck (Dach 'versetzt' 0,43 m) wird bei mehr Abweichung nicht schwerer, (b) verteilte Verschiebung unter TOL_M bildet keinen Fleck, (c) die Summe ist
ungepaart: oertliche Zunahme (D1 +3,9) verschwindet im Fleck-Rauschen anderer Stellen (Flecken springen an Schwellen an/aus). Der stetige Restwert
rest_je_foto sah es (gepaart +0,82, 96/160 Fotos schlechter), war aber nicht verortet.
LOESUNG: tools/abweichungsfinder.py schreibt 'restkarte' (stetige, gekappte Pixelabstaende je 0,8-m-Zelle, ohne Toleranz/Quote). Hier: Delta neu - alt
je Zelle, 3x3x3-Kastensumme (Rahmen-/Lotwechsel < 0,15 m verschiebt Beitraege hoechstens in die Nachbarzelle), Zellen ueber dem Zell-Rauschband ->
26-Nachbarschaft -> Fleck; Fleck-Delta = Summe der Zell-Deltas (Zelle gehoert zum naechsten Fleck), gemeldet ab Fleck-Rauschband. Schwere eines Flecks
= Wurzel(Delta m2 / Fotos, die die Stelle messen) (m je Foto, Groessenordnung der Finder-Schwere). Die Gegenrichtung ('besser') steht nur im Bericht.
Rauschband (tools/restkarte_rauschen.json 'restkarte', Unterbefehl band): aus Laeufen OHNE gewollte Modellaenderung (Nullkontrolle).
Gestalt kommt nie hieraus (nur Urteil gegen Fotokanten, .claude/rules/gestalt-aus-fotokanten.md).
Aufruf: python3 -I tools/restkarte_vergleich.py vergleich ALT/abweichungen.json NEU/abweichungen.json [--band tools/restkarte_rauschen.json] [--json AUS]
        python3 -I tools/restkarte_vergleich.py band A.json B.json [C.json D.json ...] [--json tools/restkarte_rauschen.json]   (Paare: A~B, C~D gleichwertig)
        python3 -I tools/restkarte_vergleich.py bezug modelle/<obj> <lauf|abweichungen.json> [--stl X.stl] [--grund TEXT]   (Finder-Bezug einfrieren, rc 0/2)
rc vergleich: 0 = kein Rueckschritt-Fleck, 5 = ROT (Zeilen 'RESTKARTE RUECKSCHRITT ...'), 2 = kein Urteil (Restkarte fehlt).
Test: tools/test_restkarte_vergleich.py (Attrappen, ohne GPU)."""
import os, sys, json, math, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
BAND_JSON = os.path.join(HIER, "restkarte_rauschen.json")   # eigene Datei: abweichung_rauschen.py auswerten schreibt seine JSON neu
NACHBAR = 1            # B Kastenradius in Zellen (3x3x3): Lotwechsel 0,385 Grad verschiebt am Schwabentor <= 0,13 m < 1 Zelle (0,8 m)
BAND_FAKTOR = 1.5      # B Sicherheitsfaktor auf das gemessene Rauschband (nur EIN Nullpaar gemessen, 09.12.: 121041/142513) - ANNAHME bis mehr Nullpaare
P_VORZEICHEN = 0.01    # B einseitiger Vorzeichentest ueber die gepaarten Fotos (mehr Fotos schlechter als besser); Nullpaare 09.12.: 39:48, 60:70 (p > 0,5)
FOTOSATZ_MAX = 0.05    # B mehr als 5 % ungepaarte Fotos -> kein Urteil (Weglassen eines Fotos senkt die Restkarte = Scheinfortschritt)
# 11.12.2026 WER177 (Nord-Torbogen-Fix, Gesamtsumme +2,72 durch EINE Zelle mit 1 Foto, Ostwand innen Durchfahrt): Fleck-Schwere = Wurzel(Delta / Fotos)
# waechst ohne Grenze, je weniger Fotos die Stelle messen (8 Laeufe 10./11.12.: Flecken mit 1-2 Fotos S 1,56-2,72, mit >= 6 Fotos hoechstens 0,73).
# Eine Zelle zaehlt fuer einen Befund nur mit >= REST_MIN_BELEG unabhaengigen STANDPUNKTEN (Spalte n_standpunkte, Kamerazentren < ORT_STANDPUNKT_M = einer;
# alte Restkarten ohne die Spalte: n_fotos). Darunter: Fleck 'rest_unbelegt' (Schwere 0, schwere_roh bleibt, Fotoauftrag-Kandidat), nie still verworfen.
REST_MIN_BELEG = 3     # B = MIN_FOTOS des Finders (A Nutzerregel: Befund aus >= 3 Fotos); Beleg oben: 1-2 Fotos teilen durch fast nichts


def lade(e):
    """abweichungen.json (Pfad oder dict) -> (vox_m, {(i,j,k): np.array([gesamt, fehlt_m2, fehlt_len, zuviel_m2, zuviel_len, umriss_m2, n_fotos, beleg])}, rest_je_foto).
    beleg = n_standpunkte (unabhaengige Standpunkte), bei Restkarten ohne diese Spalte n_fotos."""
    if isinstance(e, str): e = json.load(open(e))
    rk = e.get("restkarte")
    if not rk or not rk.get("zellen"): return None, None, e.get("rest_je_foto") or {}
    sp = rk["spalten"]; ix = {s: i for i, s in enumerate(sp)}
    if "fehlt_len_m" not in ix: return None, None, e.get("rest_je_foto") or {}     # erste Fassung (Kappe 4 m, ohne Laenge je Art): nicht vergleichbar
    Z = {}
    for z in rk["zellen"]:
        w = [float(z[ix[c]]) for c in ("fehlt_m2", "fehlt_len_m", "zuviel_m2", "zuviel_len_m", "umriss_m2", "n_fotos")]
        bel = float(z[ix["n_standpunkte"]]) if "n_standpunkte" in ix else w[5]
        Z[(int(z[0]), int(z[1]), int(z[2]))] = np.array([w[0] + w[2] + w[4]] + w + [bel], float)
    return float(rk["vox_m"]), Z, e.get("rest_je_foto") or {}


def zell_delta(a, n):
    """Gepaarte Aenderung einer Zelle (m2): je Kantenart MITTLERE Abweichung (m2/Kantenlaenge) neu - alt, mal der kleineren Kantenlaenge (mehr/weniger
    Kantenpixel allein aendert nichts), dazu die Silhouetten-XOR-Flaeche; Zelle nur in einem Lauf = ihr ganzer Beitrag (+ neu / - weg)."""
    if a is None: return float(n[0])
    if n is None: return -float(a[0])
    d = float(n[5] - a[5])
    for s_, l_ in ((1, 2), (3, 4)):
        if a[l_] > 0 and n[l_] > 0: d += (n[s_] / n[l_] - a[s_] / a[l_]) * min(a[l_], n[l_])
        else: d += float(n[s_] - a[s_])
    return d


def _gitter(keys):
    K = np.array(sorted(keys), np.int64); lo = K.min(0) - NACHBAR - 1; shape = tuple((K.max(0) - lo + NACHBAR + 2).tolist())
    return K, lo, shape


def delta_karte(alt, neu):
    """Gepaarte Zell-Deltas (zell_delta) + Kastensumme; Rueckgabe dict mit Gitter."""
    from scipy import ndimage as ndi
    keys = set(alt) | set(neu); K, lo, shape = _gitter(keys)
    D = np.zeros(shape); NF = np.zeros(shape); NB = np.zeros(shape); L = np.zeros(shape); E = np.zeros(shape, bool)
    for k in keys:
        a = alt.get(k); n = neu.get(k); p = tuple((np.array(k) - lo).tolist())
        D[p] = zell_delta(a, n)
        E[p] = True; NF[p] = max(n[6] if n is not None else 0, a[6] if a is not None else 0)
        NB[p] = (n if n is not None else a)[7]                                         # Beleg der NEUEN Messung (die wird beurteilt); weggefallene Zelle: alter
        L[p] = max((n[2] + n[4]) if n is not None else 0, (a[2] + a[4]) if a is not None else 0)
    w = 2 * NACHBAR + 1
    S = ndi.uniform_filter(D, size=w, mode="constant") * w ** 3
    return dict(D=D, S=S, NF=NF, NB=NB, L=L, E=E, lo=lo)


def teil_karte(dk, maske):
    """Delta-Karte nur ueber den Zellen 'maske' (Rest auf 0, Kastensumme neu) - belegt/unbelegt getrennt, sonst traegt eine Zelle ohne Beleg ueber die
    Kastensumme einen Nachbarfleck (WER177: Saatzelle 1 Foto, Delta aus den Nachbarn)."""
    from scipy import ndimage as ndi
    D = np.where(maske, dk["D"], 0.0); w = 2 * NACHBAR + 1
    return dict(dk, D=D, S=ndi.uniform_filter(D, size=w, mode="constant") * w ** 3, E=dk["E"] & maske)


def flecken(dk, vox, zelle_m2, fleck_m2, vorzeichen=1, art="rest_rueckschritt"):
    """Zusammenhaengende Zellen mit vorzeichen x Kastensumme > zelle_m2 (26-Nachbarschaft); jede Zelle mit Delta gehoert zum naechsten Fleck
    (Abstand <= NACHBAR Zellen); Fleck ab vorzeichen x Delta >= fleck_m2."""
    from scipy import ndimage as ndi
    D, S, NF, L, lo = dk["D"], dk["S"] * vorzeichen, dk["NF"], dk["L"], dk["lo"]
    lab, n = ndi.label((S > zelle_m2) & dk["E"], structure=np.ones((3, 3, 3)))   # nur Zellen mit Messung (leere Luft zaehlt nicht)
    if n == 0: return []
    dist, (ii, jj, kk) = ndi.distance_transform_edt(lab == 0, return_indices=True)
    zu = np.where(dist <= NACHBAR * math.sqrt(3) + 1e-6, lab[ii, jj, kk], 0)
    aus = []
    for c in range(1, n + 1):
        m = zu == c; d = float((D[m] * vorzeichen).sum())
        if d < fleck_m2 or d <= 0: continue
        idx = np.argwhere(m & (D * vorzeichen > 0)); w = (D * vorzeichen)[m & (D * vorzeichen > 0)]
        P = (idx + lo + 0.5) * vox
        mitte = (P * w[:, None]).sum(0) / max(w.sum(), 1e-9)
        nf = int(np.median(NF[lab == c])) if (lab == c).any() else 0
        nb = int(np.median(dk["NB"][lab == c])) if ("NB" in dk and (lab == c).any()) else nf
        laenge = float(L[m].sum())
        aus.append(dict(art=art, mitte=[round(float(x), 2) for x in mitte], kasten=[[round(float(x), 2) for x in P.min(0) - vox / 2], [round(float(x), 2) for x in P.max(0) + vox / 2]],
                        delta_m2=round(d, 3), zellen=int((lab == c).sum()), n_fotos=nf, n_standpunkte=nb, n_sichtbar=nf, quote=1.0, kantenlaenge_m=round(laenge, 1),
                        abweichung_m=round(d / laenge, 3) if laenge > 0 else None, flaeche_m2=round(d, 3), teilgroesse_m=None,
                        schwere=round(math.sqrt(d / max(nf, 1)), 3) if vorzeichen > 0 else 0.0))
    return sorted(aus, key=lambda b: -b["delta_m2"])


def band_laden(pfad=None):
    try: return json.load(open(pfad or BAND_JSON)).get("restkarte")
    except (OSError, ValueError): return None


def fotosatz(ra, rb):
    ga = {k for k, v in ra.items() if (v or {}).get("rest_m") is not None}; gb = {k for k, v in rb.items() if (v or {}).get("rest_m") is not None}
    kh = sum(1 for k in ga & gb if ra[k].get("kam_hash") and rb[k].get("kam_hash") and ra[k]["kam_hash"] != rb[k]["kam_hash"])
    return dict(gemeinsam=len(ga & gb), nur_alt=sorted(ga - gb), nur_neu=sorted(gb - ga), kamera_gewechselt=kh)


def _p_einseitig(k, n):
    """P(X >= k) fuer X ~ Binomial(n, 1/2) (Vorzeichentest)."""
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2.0 ** n if n else 1.0


def foto_vergleich(ra, rn, rest_band=0.0):
    """GEPAARTER STETIGER RESTWERT je Foto (rest_je_foto: Chamfer beidseitig + Silhouetten-XOR, ohne Schwellen): Summe der Aenderungen + Vorzeichentest.
    Die Konvergenz-SUMME, die einen verteilten Rueckschritt sieht (Lot-Attrappe +1,54 bei 100:58 Fotos; Nullpaare |0,02|). Nicht verortet."""
    g = sorted(k for k in ra if (ra.get(k) or {}).get("rest_m") is not None and (rn.get(k) or {}).get("rest_m") is not None)
    d = [rn[k]["rest_m"] - ra[k]["rest_m"] for k in g]
    sch = sum(1 for x in d if x > 1e-4); bes = sum(1 for x in d if x < -1e-4); ds = float(sum(d))
    teile = {}
    for c in ("chamfer_fehlt_m", "chamfer_zuviel_m", "umriss_xor_m"):
        dc = [rn[k][c] - ra[k][c] for k in g if ra[k].get(c) is not None and rn[k].get(c) is not None]
        teile[c] = dict(summe=round(float(sum(dc)), 3), schlechter=sum(1 for x in dc if x > 1e-4), besser=sum(1 for x in dc if x < -1e-4))
    p_s = _p_einseitig(sch, sch + bes); p_b = _p_einseitig(bes, sch + bes)
    u = "schlechter" if (ds > rest_band and p_s < P_VORZEICHEN) else ("besser" if (ds < -rest_band and p_b < P_VORZEICHEN) else "gleich")
    return dict(urteil=u, fotos=len(g), delta_summe_m=round(ds, 4), schlechter=sch, besser=bes, p_schlechter=round(p_s, 5), p_besser=round(p_b, 5), band_m=rest_band, teile=teile,
                delta_mittel_m=round(ds / len(g), 5) if g else None,
                text=f"Restwert gepaart SUMME ueber {len(g)} Fotos {ds:+.3f} m = {(ds / len(g) if g else 0.0) * 100:+.2f} cm je Foto im Mittel (Band der Summe {rest_band:.3f}), {sch} Fotos schlechter / {bes} besser (p {p_s:.4f}) -> {u}")


def vergleich(alt_e, neu_e, band=None):
    if isinstance(alt_e, str): alt_e = json.load(open(alt_e))
    if isinstance(neu_e, str): neu_e = json.load(open(neu_e))
    va, A, ra = lade(alt_e); vn, N, rn = lade(neu_e)
    fs = fotosatz(ra, rn); n_ung = len(fs["nur_alt"]) + len(fs["nur_neu"])
    if fs["gemeinsam"] == 0 or n_ung > FOTOSATZ_MAX * max(1, fs["gemeinsam"]):
        return dict(urteil=None, text=f"KEIN URTEIL: Fotosatz nicht gepaart ({fs['gemeinsam']} gemeinsam, {n_ung} ungepaart) - Restwerte sind Summen ueber Fotos",
                    flecken=[], besser=[], fotosatz=fs)
    band = band or band_laden()
    hinweis = []
    if not band:
        band = dict(zelle_m2=0.0, fleck_m2=0.0, summe_m2=0.0, rest_m=0.0); hinweis.append("OHNE RAUSCHBAND (tools/restkarte_rauschen.json fehlt): jede Zunahme zaehlt")
    FV = foto_vergleich(ra, rn, float(band.get("rest_m", 0.0)))
    if A is None or N is None or abs(va - vn) > 1e-9:
        grund = "Restkarte fehlt (" + ("Bezug" if A is None else "neuer Lauf") + ", Finder ohne Restkarte)" if (A is None or N is None) else f"Zellgroesse {va} != {vn}"
        return dict(urteil=FV["urteil"], text=f"{FV['text']}; NICHT VERORTET: {grund}", flecken=[], besser=[], foto=FV, fotosatz=fs, hinweis=hinweis + [grund])
    fa, fn = alt_e.get("finder_version"), neu_e.get("finder_version")
    if fa and fn and fa != fn: hinweis.append(f"FINDER-CODE GEWECHSELT (Bezug {fa}, neu {fn}): Aenderung kann vom Messgeraet stammen - Bezug neu einfrieren")
    if fs["kamera_gewechselt"]: hinweis.append(f"KAMERAS GEWECHSELT in {fs['kamera_gewechselt']} Fotos (neuer Rahmen/Lot/SfM): jeder Lauf gegen SEINE Kameras gemessen - "
                                               f"Vergleich gilt dem Modell im eigenen Rahmen")
    dk_alle = delta_karte(A, N); bel = dk_alle["NB"] >= REST_MIN_BELEG
    dk = teil_karte(dk_alle, bel); dku = teil_karte(dk_alle, ~bel)
    fl = flecken(dk, va, band["zelle_m2"], band["fleck_m2"], 1)
    bs = flecken(dk, va, band["zelle_m2"], band["fleck_m2"], -1, art="rest_besser")
    ub = flecken(dku, va, band["zelle_m2"], band["fleck_m2"], 1, art="rest_unbelegt")   # laut gefuehrt, Schwere 0 (Fotoauftrag-Kandidat)
    for f_ in ub: f_.update(schwere_roh=f_["schwere"], schwere=0.0, grund=f"unbelegt ({f_['n_standpunkte']} Standpunkte, {f_['n_fotos']} Fotos < {REST_MIN_BELEG})")
    sa = float(sum(v[0] for v in A.values())); sn = float(sum(v[0] for v in N.values())); ds = float(dk["D"][dk["E"]].sum())   # gepaarte Summe (belegte Zellen)
    du = float(dku["D"][dku["E"]].sum()); n_u = int((dk_alle["E"] & ~bel).sum()); n_z = int(dk_alle["E"].sum())
    unbelegt = dict(min_beleg=REST_MIN_BELEG, zellen=n_u, zellen_gesamt=n_z, delta_m2=round(du, 3), flecken=len(ub),
                    text=f"{n_u} von {n_z} Zellen unbelegt (< {REST_MIN_BELEG} Standpunkte, Delta {du:+.1f} m2, {len(ub)} Flecken 'rest_unbelegt' ohne Schwere)")
    urteil = "schlechter" if (fl or ds > band["summe_m2"] or FV["urteil"] == "schlechter") else \
        ("besser" if ((bs and ds < -band["summe_m2"]) or FV["urteil"] == "besser") else "gleich")
    text = (f"{FV['text']}; Restkarte {sa:.1f} -> {sn:.1f} m2, gepaart Delta {ds:+.1f} m2 (Band {band['summe_m2']:.1f}); {len(fl)} Rueckschritt-Flecken "
            f"({sum(f['delta_m2'] for f in fl):.1f} m2, Schwere {sum(f['schwere'] for f in fl):.2f}), {len(bs)} besser-Flecken; {unbelegt['text']}; Urteil {urteil}"
            + ("; " + "; ".join(hinweis) if hinweis else ""))
    return dict(urteil=urteil, text=text, foto=FV, summe_alt_m2=round(sa, 3), summe_neu_m2=round(sn, 3), delta_summe_m2=round(ds, 3), band=band, fotosatz=dict(fs, nur_alt=fs["nur_alt"][:20], nur_neu=fs["nur_neu"][:20]),
                flecken=fl, besser=bs, unbelegt_flecken=ub, unbelegt=unbelegt, schwere_summe=round(sum(f["schwere"] for f in fl), 3), hinweis=hinweis)


def vergleich_dateien(alt, neu, band=None):
    return vergleich(alt, neu, band)


# 09.12.2026 (Planschritt S2, Befund WER163): FINDER-BEZUG EINFRIEREN. Die Kurzkette uebergibt <repo>/modelle/<obj>/bestand/finder_bezug.json an den Finder
# (--bezug); niemand schrieb ihn -> jede Kurzkette 'RESTKARTE OHNE BEZUG', der gepaarte Restwert-Rueckschritt-Test lief nie. Geschrieben beim Einfrieren
# eines Bestands (tools/bestenliste_tor.py aufnehmen, tools/bauteil_schleife.py einfrieren) oder von Hand (Unterbefehl bezug). Nur Messgeraet, keine Gestalt.
BEZUG_DATEI = os.path.join("bestand", "finder_bezug.json")
FOTOSATZ_DATEI = os.path.join("bestand", "finder_fotosatz.json")
BEZUG_META = ("werkzeug", "finder_version", "stl_sha1", "stl", "name", "objekt", "kamera_liste", "rest_kappe_m")


def finder_ausgabe_zu(pfad):
    """Finder-Liste eines Laufs zu einem Pfad (abweichungen.json selbst, Laufordner kurz_* oder ein Pfad darin, z. B. das STL in <lauf>/repo/modelle/stl):
    erste Vorfahr-Ebene mit finder/liste/abweichungen.json. -> Pfad oder None."""
    p = os.path.abspath(pfad)
    if os.path.isfile(p) and p.endswith(".json"): return p
    while p and p != os.path.dirname(p):
        c = os.path.join(p, "finder", "liste", "abweichungen.json")
        if os.path.isfile(c): return c
        p = os.path.dirname(p)
    return None


def bezug_aus_liste(J, fotosatz=None):
    """abweichungen.json (dict) -> (bezug, '') oder (None, Grund). Verweigert laut: keine/alte Restkarte, leerer Restwert, anderer Fotosatz als der feste Satz
    (gepaarter Vergleich gaebe sonst KEIN URTEIL oder Scheinfortschritt)."""
    rk = J.get("restkarte") or {}
    if not rk.get("zellen"): return None, "Finder-Ausgabe ohne Restkarte (Finder-Stand vor 09.12. oder Restkarte leer) - Finder mit diesem STL neu laufen lassen"
    if "fehlt_len_m" not in (rk.get("spalten") or []): return None, "Restkarte erste Fassung (ohne Kantenlaenge je Art) - nicht vergleichbar"
    rj = J.get("rest_je_foto") or {}
    n_rest = sum(1 for v in rj.values() if (v or {}).get("rest_m") is not None)
    if not n_rest: return None, "rest_je_foto ohne Messwert"
    if fotosatz is not None:
        kl = set(fotosatz.get("kamera_liste") or []); jl = set(J.get("kamera_liste") or [])
        if not kl: return None, "fester Fotosatz ohne kamera_liste"
        if jl != kl: return None, f"Fotosatz anders als der feste Satz (Finder {len(jl)} Kameras, fest {len(kl)}, gemeinsam {len(jl & kl)}) - gepaart nicht vergleichbar"
    B = {k: J[k] for k in BEZUG_META if k in J}
    B.update(restkarte=rk, rest_je_foto=rj, fotos_mit_restwert=n_rest)
    return B, ""


def bezug_schreiben(obj_dir, quelle, stl=None, grund="", lauf=None):
    """FINDER-BEZUG einfrieren: <obj_dir>/bestand/finder_bezug.json aus der Finder-Liste des eingefrorenen Laufs. quelle = abweichungen.json oder Laufordner.
    stl: nur schreiben, wenn die Finder-Liste zu DIESEM STL gehoert (stl_sha1). -> (rc, zeile); rc 0 geschrieben, 2 verweigert (alter Bezug bleibt)."""
    import hashlib, time
    q = finder_ausgabe_zu(quelle) if quelle else None
    if not q: return 2, f"FINDER-BEZUG NICHT GESCHRIEBEN: keine Finder-Liste zu {quelle} (finder/liste/abweichungen.json)"
    fs_p = os.path.join(obj_dir, FOTOSATZ_DATEI)
    try: FS = json.load(open(fs_p))
    except (OSError, ValueError) as e: return 2, f"FINDER-BEZUG NICHT GESCHRIEBEN: fester Fotosatz {fs_p} nicht lesbar ({type(e).__name__})"
    try: J = json.load(open(q))
    except (OSError, ValueError) as e: return 2, f"FINDER-BEZUG NICHT GESCHRIEBEN: {q} nicht lesbar ({type(e).__name__})"
    if stl:
        s = hashlib.sha1(open(stl, "rb").read()).hexdigest()[:16]
        if str(J.get("stl_sha1") or "")[:16] != s:
            return 2, f"FINDER-BEZUG NICHT GESCHRIEBEN: Finder-Liste {q} gehoert zu STL {J.get('stl_sha1')}, eingefroren wird {s} ({stl})"
    B, g = bezug_aus_liste(J, FS)
    if B is None: return 2, f"FINDER-BEZUG NICHT GESCHRIEBEN: {g} ({q})"
    lauf = lauf or next((t for t in reversed(os.path.abspath(q).split(os.sep)) if t.startswith(("kurz_", "stand_", "sammel_"))), None)
    B = dict(zweck="Bezug fuer den gepaarten Restkarten-Vergleich der Kurzkette (tools/kurzkette.py finder_cmd --bezug, tools/restkarte_vergleich.py)",
             quelle=os.path.abspath(q), lauf=lauf, grund=grund, erstellt=time.strftime("%Y-%m-%d %H:%M:%S"),
             fotosatz_sha1=hashlib.sha1(open(fs_p, "rb").read()).hexdigest()[:16], **B)
    ziel = os.path.join(obj_dir, BEZUG_DATEI); tmp = ziel + ".tmp"; os.makedirs(os.path.dirname(ziel), exist_ok=True)
    json.dump(B, open(tmp, "w"), ensure_ascii=False, separators=(",", ":")); os.replace(tmp, ziel)
    return 0, (f"FINDER-BEZUG GESCHRIEBEN: {ziel} aus {q} (Lauf {lauf or '?'}, STL {B.get('stl_sha1')}, {len(B['restkarte']['zellen'])} Zellen, "
               f"{B['fotos_mit_restwert']} Fotos, Finder {B.get('finder_version')})")


def band_messen(paare, vox_pruef=True):
    """Rauschband aus gleichwertigen Paaren: zelle = max |Kastensumme|, fleck = max |Fleck-Delta| bei dieser Zellschwelle (= 0 Flecken), summe = max |Delta|;
    je x BAND_FAKTOR."""
    zmax = smax = rmax = 0.0; einzel = []
    for a, b in paare:
        va, A, ra = lade(a); vb, B, rb = lade(b)
        dk = delta_karte(A, B); z = float(np.abs(dk["S"][dk["E"]]).max()); s = abs(float(dk["D"][dk["E"]].sum()))
        r = abs(foto_vergleich(ra, rb)["delta_summe_m"])
        zmax = max(zmax, z); smax = max(smax, s); rmax = max(rmax, r); einzel.append(dict(zelle_m2=round(z, 3), summe_m2=round(s, 3), rest_m=round(r, 4)))
    return dict(zelle_m2=round(zmax * BAND_FAKTOR, 3), fleck_m2=round(zmax * BAND_FAKTOR, 3), summe_m2=round(smax * BAND_FAKTOR, 3), rest_m=round(rmax * BAND_FAKTOR, 4),
                faktor=BAND_FAKTOR, paare=einzel,
                herleitung="max ueber gleichwertige Laufpaare (Nullkontrolle) x BAND_FAKTOR; Fleck-Schwelle = Zellschwelle (ein Rauschfleck ist hoechstens eine Kastensumme)")


def main(argv=None):
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("vergleich"); v.add_argument("alt"); v.add_argument("neu"); v.add_argument("--band"); v.add_argument("--json")
    b = sub.add_parser("band"); b.add_argument("laeufe", nargs="+"); b.add_argument("--json")
    z = sub.add_parser("bezug"); z.add_argument("objekt_dir", help="modelle/<obj>"); z.add_argument("quelle", help="abweichungen.json oder Laufordner kurz_*")
    z.add_argument("--stl"); z.add_argument("--grund", default="")
    a = ap.parse_args(argv)
    if a.cmd == "bezug":
        rc, zeile = bezug_schreiben(a.objekt_dir, a.quelle, a.stl, a.grund); print(zeile); return rc
    if a.cmd == "band":
        if len(a.laeufe) % 2: ap.error("Laeufe paarweise angeben")
        bd = band_messen(list(zip(a.laeufe[::2], a.laeufe[1::2]))); bd["quellen"] = a.laeufe
        print(json.dumps(bd, ensure_ascii=False))
        if a.json:
            d = json.load(open(a.json)) if os.path.exists(a.json) else {}
            d["restkarte"] = bd; json.dump(d, open(a.json, "w"), ensure_ascii=False, indent=1)
        return 0
    bd = band_laden(a.band) if a.band else None
    r = vergleich(a.alt, a.neu, bd)
    print("RESTKARTE " + r["text"])
    for f in r["flecken"]:
        print(f"RESTKARTE RUECKSCHRITT x{f['mitte'][0]:.1f}y{f['mitte'][1]:.1f}z{f['mitte'][2]:.1f}: +{f['delta_m2']} m2, {f['zellen']} Zellen, {f['n_fotos']} Fotos, "
              f"Schwere {f['schwere']}, Kasten {f['kasten']}")
    for f in r.get("unbelegt_flecken") or []:
        print(f"RESTKARTE UNBELEGT x{f['mitte'][0]:.1f}y{f['mitte'][1]:.1f}z{f['mitte'][2]:.1f}: +{f['delta_m2']} m2, {f['grund']}, Schwere 0 (roh {f['schwere_roh']}) - Fotoauftrag-Kandidat")
    for f in r["besser"][:5]:
        print(f"  besser x{f['mitte'][0]:.1f}y{f['mitte'][1]:.1f}z{f['mitte'][2]:.1f}: {f['delta_m2']} m2 weniger")
    if a.json: json.dump(r, open(a.json, "w"), ensure_ascii=False, indent=1)
    if r["urteil"] is None: return 2
    return 5 if r["flecken"] else 0


if __name__ == "__main__":
    sys.exit(main())
