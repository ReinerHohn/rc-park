#!/usr/bin/env python3
"""peil_anker.py - NUTZER-PEILPUNKTE ALS LAGE-ANKER beim Bauteil-Bau (15.12.2026, Planschritt P-D, Zweig klick-bau-1215). Generisch, kein Sonderfall je Bauteil.
Anlass: 4 Ecken per Klick gewaehlt (b002 Vordach Nord, b003 Laterne, b009 Rundturmdach, b020 Ortstein), aber keine Baustufe las sie - sie waren nur Pruefpunkte
(tools/klick_peilpunkte.py pruefen) und lagen dazu im falschen Format (wahlen/peilpunkte_ecken_gut.json = ecken_wahl, nicht klick_peilpunkte_v1) -> still ungelesen.

GESTALT NUR AUS FOTOKANTEN: der Klick ist KEIN Mass. Je gewaehltem Peilpunkt:
  1. Foto-Ecke LAENGS DER KLICKLINIE (peilen_strahl, 15.12. klick-anker-1215): Ecke im Klickfoto am Klickpixel x Ecken anderer Fotos im Band um den Sehstrahl, Tiefe frei
     (TIEFE_FREI_M), trianguliert aus >= 3 Fotos (Spreizung, Zufallsprobe, Eindeutigkeit wie ecken_peilung). Ohne Klickpixel: Kugel WAHL_RADIUS_M um den Kandidaten (alt;
     fand die staerkste Ecke im 0,8-m-Fenster statt der am Strahl: Trockenlauf 210958 0/4, mit Strahl+Sichtwahl 2/4).
  2. Abgleich mit dem Klick als Lage-Anker: Abstand Foto-Ecke <-> Klick <= toleranz_m (max(tor_meter.METER_TOR, Klickunsicherheit abstand_px in Metern am Objekt))
     -> 'angenommen', ANKER = Foto-Ecke. Groesser -> 'verworfen' (Fotokanten zeigen dort eine andere Ecke). Peilung ungueltig -> 'warnung' (Fotos bestaetigen den Klick nicht).
  3. Modell-Abgleich: naechste Modell-Ecke (klick_sammelseite.modell_ziel, sonst naechste Oberflaeche) -> Verschiebung Modell -> Anker je Bauteil; > METER_TOR = rot.
Ausgabe audit/peil_anker.json; Bauteil-Stufen holen die Randbedingung ueber anker_fuer(od, bauteil=<regex>) (NUR angenommene Anker, nie Klickpunkte) und gleichen mit
anker_angleichen an (nur innerhalb Toleranz, sonst Warnung). Angeschlossen: Vorbauten (bauteile.vorbau_lage_anker). Pruefbild: --bild <jpg> [--nur_bild].
Kettenstufe 'bauplan_peil_anker' (tools/gesamtkette.py, vor dem Bauplan-Neubau). rc 0 gemessen, 3 keine Wahl, 2 Fehler.
Verwandt: tools/klick_peilpunkte.py (Pruefpunkte, Leser), tools/ecken_peilung.py (Ecke aus Fotokanten), tools/anschlussdach_ecken.py (Klickwahl-Muster, wahl_restfehler_m), tools/klick_sammelseite.py (modell_ziel), tools/nutzer_wahl.py.
Aufruf: tools/py tools/peil_anker.py <objekt.json> [--stl S] [--aus audit/peil_anker.json] [--max_fotos 24]
Test: tools/test_peil_anker.py. Doku: Doku/projekt/pipeline/klick_sammlung_1215/README.md (Abschnitt Lage-Anker)."""
import argparse, json, math, os, re, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

AUDIT = "peil_anker.json"


def toleranz_m(w, kamera_fn, zentrum_fn=None):
    """Abgleich-Toleranz Foto-Ecke <-> Klick: max(METER_TOR, groesste Klickunsicherheit abstand_px in Metern am Objekt). Ohne Kamera: METER_TOR."""
    import tor_meter as TM
    zentrum_fn = zentrum_fn or TM.kamera_zentrum; t = TM.METER_TOR
    for k in w.get("klicks") or []:
        K = kamera_fn(k.get("foto")) if k.get("abstand_px") is not None else None
        if K is None: continue
        d = float(np.linalg.norm(np.asarray(zentrum_fn(K), float) - np.asarray(w["punkt"], float)))
        t = max(t, float(k["abstand_px"]) * d / float(K["f_px"]))
    return t


def klick_abstand_fn(w, kamera_fn):
    """Abgleich-Mass zum Klick. Ein Klick ist ein SEHSTRAHL (Pixel im Foto), kein 3D-Punkt (punkt_m = Kandidat, oft die Modellecke): mit Kamera = Rueckprojektion des
    Punkts ins Klickfoto gegen pixel_orig in Metern am Objekt (anschlussdach_ecken.wahl_restfehler_m, Median ueber die Klicks).
    Ohne Kamera/Pixel: 3D-Abstand zum Klickpunkt, Toleranz toleranz_m. -> (fn(P) -> m, toleranz, art)."""
    import tor_meter as TM, anschlussdach_ecken as AE
    kl = [k for k in (w.get("klicks") or []) if k.get("pixel_orig") is not None]
    if kl and AE.wahl_restfehler_m(kl, w["punkt"], kamera_fn) is not None:
        return (lambda P: AE.wahl_restfehler_m(kl, P, kamera_fn)["median_m"]), toleranz_m(w, kamera_fn), "sehstrahl"
    k3 = np.asarray(w["punkt"], float)
    return (lambda P: float(np.linalg.norm(np.asarray(P, float) - k3))), toleranz_m(w, kamera_fn), "punkt"


def anker_bestimmen(n, w, peil_fn, kamera_fn, zentrum_fn=None):
    """Ein Peilpunkt -> dict(id, bauteil, klick, status angenommen|verworfen|warnung, grund, anker, foto_ecke, abstand_klick_m, toleranz_m, peilung).
    Peilung gueltig: Foto-Ecke <= Toleranz vom Klick -> angenommen, sonst verworfen. Peilung nur MEHRDEUTIG (zwei gleich gut gestuetzte Foto-Ecken, ecken_peilung.ZWEIT_ANTEIL):
    der Klick waehlt, wenn GENAU EINE der Hypothesen <= Toleranz liegt (Klick = Lage-Anker); keine -> verworfen, mehrere -> warnung. Sonst warnung (kein Anker)."""
    import ecken_peilung as EP
    klick = [float(x) for x in w["punkt"]]; p = _peil_rufen(peil_fn, klick, w) or {}
    if zentrum_fn is not None: ab, tol, art = (lambda P: float(np.linalg.norm(np.subtract(P, klick)))), toleranz_m(w, kamera_fn, zentrum_fn), "punkt"
    else: ab, tol, art = klick_abstand_fn(w, kamera_fn)
    pz = {k: p.get(k) for k in ("gueltig", "grund", "n_fotos", "spreizung_grad", "fehler_px_median", "rc", "verfahren", "strahl", "tiefe_klick_m", "tiefe_kandidat_m", "fotos")}
    r = dict(id=n, bauteil=w.get("bauteil"), klasse=w.get("klasse"), klick=klick, abgleich=art, toleranz_m=round(tol, 4), peilung=pz, anker=None, foto_ecke=None, abstand_klick_m=None)
    if p.get("punkt") is None or not (p.get("gueltig") or str(p.get("grund") or "").startswith("mehrdeutig")):
        return dict(r, status="warnung", grund=f"Fotokanten bestaetigen den Klick nicht: {p.get('grund') or 'keine Peilung'} - kein Anker (Klick allein ist kein Mass)")
    H = [([float(x) for x in p["punkt"]], p.get("n_fotos"))]
    if not p.get("gueltig"):
        n0 = p.get("n_fotos") or 0
        H += [([float(x) for x in a["punkt"]], a.get("n")) for a in p.get("alternativen") or [] if (a.get("n") or 0) >= EP.ZWEIT_ANTEIL * n0]
    D = [float(ab(h)) for h, _ in H]; nahe = [i for i, d in enumerate(D) if d <= tol]
    r.update(hypothesen=[dict(punkt=h, n_fotos=k, abstand_klick_m=round(d, 4)) for (h, k), d in zip(H, D)])
    if p.get("gueltig"):
        r.update(foto_ecke=H[0][0], abstand_klick_m=round(D[0], 4))
        if not nahe: return dict(r, status="verworfen", grund=f"Foto-Ecke {D[0]:.2f} m neben dem Klick ({art}, > {tol:.2f} m): Fotokanten zeigen dort eine andere Ecke")
        return dict(r, status="angenommen", anker=H[0][0], grund=f"Foto-Ecke aus {p.get('n_fotos')} Fotos, {D[0]:.2f} m vom Klick ({art}, <= {tol:.2f} m)")
    if len(nahe) == 1:
        i = nahe[0]; r.update(foto_ecke=H[i][0], abstand_klick_m=round(D[i], 4))
        return dict(r, status="angenommen", anker=H[i][0], grund=f"Peilung mehrdeutig ({len(H)} Foto-Ecken), der Klick waehlt die mit {H[i][1]} Fotos, {D[i]:.2f} m vom Klick ({art}, <= {tol:.2f} m)")
    if not nahe: return dict(r, status="verworfen", grund=f"Peilung mehrdeutig, keine der {len(H)} Foto-Ecken am Klick (naechste {min(D):.2f} m, {art}, > {tol:.2f} m)")
    return dict(r, status="warnung", grund=f"Peilung mehrdeutig, {len(nahe)} Foto-Ecken am Klick ({art}, <= {tol:.2f} m) - Klick trennt nicht")


def modell_laden(stl):
    import trimesh, fotokanten_tor as FK
    m = FK.stl_laden(stl, 87 / 1000.0); return trimesh.Trimesh(np.asarray(m.vertices, float), np.asarray(m.faces), process=False)


def modell_punkt(T, P):
    """Naechste Modell-Ecke/-Kante am Anker (klick_sammelseite.modell_ziel auf dem Teilnetz um P), sonst naechster Oberflaechenpunkt. -> (punkt, art)."""
    import trimesh, klick_sammelseite as KSS
    P = np.asarray(P, float); V = np.asarray(T.vertices); fm = (np.linalg.norm(V[T.faces] - P, axis=2) <= KSS.ECKE_SUCH_M + 0.5).any(1)
    if fm.any():
        sub = T.submesh([np.nonzero(fm)[0]], append=True)
        z = KSS.modell_ziel(sub, [P])
        if z and z.get("punkt") is not None: return np.asarray(z["punkt"], float), z.get("art", "Ecke")
    q, _, _ = trimesh.proximity.closest_point(T, P[None]); return np.asarray(q[0], float), "Flaeche"


def _kamera_standard(od):
    import fassade_ein_foto as FE
    def fn(foto):
        f_ = os.path.join(od, "messprotokoll", f"K-{foto}.json")
        return FE.kamera(f_) if foto and os.path.exists(f_) else None
    return fn


SICHTWAHL = True     # Strahl-Peilung: nur Fotos, die den Kandidaten frei sehen (ecken_peilung Verdeckungswahl gegen das Kettenmodell; Messung 15.12.: ohne sie Panoramio-/Fremdfotos in der Zustimmung)
TIEFE_FREI_M = 2.0   # m: halbe Laenge der Suchstrecke laengs des Klick-Sehstrahls um die Kandidatentiefe (Tiefe frei; Register tools/schwellen_register.json)


def _polylinie_abstand(xx, yy, Q):
    """Abstand je Pixel (xx, yy Originalpixel-Raster) zur Polylinie Q (n,2)."""
    D = np.full(xx.shape, np.inf, np.float32)
    for a, b in zip(Q[:-1], Q[1:]):
        ab = b - a; L2 = float(ab @ ab) or 1e-9; t = np.clip(((xx - a[0]) * ab[0] + (yy - a[1]) * ab[1]) / L2, 0, 1)
        D = np.minimum(D, np.hypot(xx - a[0] - t * ab[0], yy - a[1] - t * ab[1]))
    return D


def peilen_strahl(fotos, klick_foto, pixel, r_klick_px, zentrum, tiefe_m=TIEFE_FREI_M, tol=None):
    """PEILUNG LAENGS DER KLICKLINIE (15.12.2026, Zweig klick-anker-1215). Ein Klick ist ein Sehstrahl: Ecke = Punkt auf dem Sehstrahl des Klickpixels, an dem Fotokanten-Ecken
    MEHRERER Fotos den Strahl schneiden. Tiefe frei im Bereich Kandidatentiefe +- tiefe_m (der Kandidat punkt_m ist oft die Modellecke und darf falsch tief liegen).
      Klickfoto: Eckkandidaten (ecken_peilung.kandidaten_maske) im Kreis max(r_klick_px, TOL_PX) um das Klickpixel - ohne Fotokanten-Ecke am Klick keine Peilung.
      Uebrige Fotos: Eckkandidaten im Band um die projizierte Suchstrecke (Epipolarstrecke), Bandbreite = Klickunsicherheit in Metern projiziert + TOL_PX.
      Startpunkte: Schnitt Klick-Kandidatenstrahl x Kandidatenstrahl eines anderen Fotos (Winkel >= SAAT_WINKEL, Tiefe in der Strecke); Zustimmung, Verfeinern, Spreizung,
      Mehrdeutigkeit (EINDEUTIG_M, ZWEIT_ANTEIL) und Zufalls-Gegenprobe wie ecken_peilung.peilen; das Klickfoto muss zustimmen.
    fotos: Liste dict(name, K, gray) inkl. Klickfoto. -> dict wie ecken_peilung.peilen (+ verfahren 'strahl', strahl)."""
    import ecken_peilung as EP, anschlussdach_mass as AM
    tol = EP.TOL_PX if tol is None else tol; zentrum = np.asarray(zentrum, float)
    out = dict(gueltig=False, grund="", punkt=None, fotos=[], n_fotos=0, spreizung_grad=0.0, fehler_px_median=None, verfahren="strahl", tol_px=tol, rc=3)
    f0 = next((f for f in fotos if f["name"] == klick_foto), None)
    if f0 is None: out.update(grund=f"Klickfoto {klick_foto} nicht geladen", rc=4); return out
    K0 = f0["K"]; C0, d0 = EP.strahl(K0, np.array([pixel[0]]), np.array([pixel[1]])); d0 = d0.reshape(3)
    s_k = float((zentrum - C0) @ d0); s_lo, s_hi = max(0.5, s_k - tiefe_m), s_k + tiefe_m
    rk = max(float(r_klick_px or 0.0), tol); r_m = rk * max(s_k, 0.5) / K0["f_px"]
    out["strahl"] = dict(klick_foto=klick_foto, pixel=[float(pixel[0]), float(pixel[1])], C=np.round(C0, 4).tolist(), d=np.round(d0, 5).tolist(), tiefe_m=[round(s_lo, 3), round(s_hi, 3)], r_klick_px=round(rk, 2))
    c, st = EP.kandidaten_maske(f0["gray"], lambda xx, yy: (xx - pixel[0]) ** 2 + (yy - pixel[1]) ** 2 <= rk ** 2)
    tr = dict(fotos=len(fotos), mit_fenster=1, mit_kandidaten=0, klick_kandidaten=len(c)); out["trichter"] = tr
    if len(c) == 0: out["grund"] = f"keine Fotokanten-Ecke am Klickpixel (<= {rk:.0f} px)"; return out
    F = [dict(name=f0["name"], K=K0, gray=f0["gray"], cand=c, st=st, C=C0, d=EP.strahl(K0, c[:, 0], c[:, 1])[1], pr=AM.projektion(K0)[2], rp=rk)]
    S = C0 + np.linspace(s_lo, s_hi, 24)[:, None] * d0
    for f in fotos:
        if f is f0: continue
        K = f["K"]; pr = AM.projektion(K)[2]; u, v, z = pr(S)
        if (z < 0.5).any(): continue
        W, H = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]; Q = np.stack([u, v], 1)
        if not ((u >= 0) & (u < W) & (v >= 0) & (v < H)).any(): continue
        bw = K["f_px"] * r_m / float(z.min()) + tol; L = float(np.sum(np.linalg.norm(np.diff(Q, axis=0), axis=1)))
        if L + 2 * bw < EP.MIN_PX_FENSTER: continue
        tr["mit_fenster"] += 1
        cj, sj = EP.kandidaten_maske(f["gray"], lambda xx, yy: _polylinie_abstand(xx, yy, Q) <= bw, n_kand=3 * EP.N_KAND)
        if len(cj) == 0: continue
        tr["mit_kandidaten"] += 1; Cj, dj = EP.strahl(K, cj[:, 0], cj[:, 1])
        F.append(dict(name=f["name"], K=K, gray=f["gray"], cand=cj, st=sj, C=Cj, d=dj, pr=pr, rp=math.sqrt((2 * bw * L + math.pi * bw * bw) / math.pi)))
    if len(F) < EP.MIN_FOTOS: out.update(grund=f"nur {len(F)} Fotos mit Eckkandidat (Klickfoto + Band, < {EP.MIN_FOTOS})", rc=4 if tr["mit_fenster"] < EP.MIN_FOTOS else 3); return out
    hyp = []; n_saat = 0
    for j in range(1, len(F)):
        P, ab, wk, si, sj_ = EP._tri(F[0]["C"], F[0]["d"], F[j]["C"], F[j]["d"])
        ok = (wk >= EP.SAAT_WINKEL) & (si >= s_lo) & (si <= s_hi) & (sj_ > 0.5) & (ab < 0.5 * tiefe_m); n_saat += int(ok.sum())
        for ia, ib in zip(*np.nonzero(ok)):
            Pp = P[ia, ib]; z = EP._zustimmung(Pp, F, tol)
            if len(z) >= EP.MIN_FOTOS and z[0][0] == 0: hyp.append((len(z), -sum(q[2] for q in z), Pp, z))
    if not hyp: out["grund"] = f"keine Ecke auf dem Klick-Sehstrahl mit >= {EP.MIN_FOTOS} zustimmenden Fotos inkl. Klickfoto (Startpaare {n_saat}, Fotos {len(F)})"; return out
    hyp.sort(key=lambda h: (h[0], h[1]), reverse=True); n0, _, P0, z0 = hyp[0]
    for _ in range(3):
        P1 = EP._verfeinern(P0, F, z0, tol); z1 = EP._zustimmung(P1, F, tol)
        if len(z1) < len(z0) or not z1 or z1[0][0] != 0: break
        P0, z0 = P1, z1
    idx = [i for i, _, _ in z0]; sp = EP.spreizung(P0, F, idx); err = [e for _, _, e in z0]; s0 = float((P0 - C0) @ d0)
    alt = []
    for h in hyp:
        if np.linalg.norm(h[2] - P0) > EP.EINDEUTIG_M and all(np.linalg.norm(h[2] - q[2]) > EP.EINDEUTIG_M for q in alt): alt.append(h)
    zw = [h for h in alt if h[0] >= EP.ZWEIT_ANTEIL * len(z0)]
    out["zufall"] = EP.zufall_erwartung(F, len(z0), tol, n_saat)
    out.update(punkt=np.round(P0, 4).tolist(), n_fotos=len(z0), spreizung_grad=round(sp, 1), fehler_px_median=round(float(np.median(err)), 2), fehler_px_max=round(float(max(err)), 2),
               tiefe_klick_m=round(s0, 3), tiefe_kandidat_m=round(s_k, 3),
               fotos=[dict(foto=F[i]["name"], kandidat_px=np.round(F[i]["cand"][j], 1).tolist(), reproj_px=round(e, 2)) for i, j, e in z0],
               zweitbeste=dict(n=zw[0][0], punkt=np.round(zw[0][2], 3).tolist()) if zw else None,
               alternativen=[dict(n=h[0], punkt=np.round(h[2], 3).tolist(), fehler_px_mittel=round(-h[1] / h[0], 2)) for h in alt[:5]])
    if not (s_lo <= s0 <= s_hi): out["grund"] = "Punkt ausserhalb der Suchstrecke"
    elif 0 not in idx: out["grund"] = "Klickfoto stimmt nicht zu"
    elif len(z0) < EP.MIN_FOTOS: out["grund"] = f"nur {len(z0)} Fotos"
    elif sp < EP.MIN_SPREIZ: out["grund"] = f"Blickrichtungs-Spreizung {sp:.1f} Grad < {EP.MIN_SPREIZ}"
    elif zw: out["grund"] = f"mehrdeutig: zweite Hypothese mit {zw[0][0]} Fotos bei {np.round(zw[0][2], 2).tolist()}"
    elif out["zufall"]["z"] < EP.ZUFALL_Z_MIN: out["grund"] = f"Zufallsecke moeglich: Zustimmung {len(z0)} Fotos, Zufall erwartet {out['zufall']['erwartet']}, z {out['zufall']['z']} < {EP.ZUFALL_Z_MIN}"
    else: out.update(gueltig=True, grund="ok")
    out["rc"] = 0 if out["gueltig"] else 3; return out


def _foto_laden(od, fd, name, kamera_fn):
    import cv2, nutzer_wahl as NW
    K = kamera_fn(name); p = NW.foto_datei(od, fd, name) if K is not None else None
    im = cv2.imread(p, cv2.IMREAD_GRAYSCALE) if p else None
    return dict(name=name, K=K, gray=im) if im is not None else None


def _peil_standard(od, fd, max_fotos, log, kamera_fn=None, modell=None):
    """Standard-Peilung je Peilpunkt: mit Klickpixel laengs des Klick-Sehstrahls (peilen_strahl), sonst Kugelfenster WAHL_RADIUS_M um den Kandidaten (ecken_peilung.peilen)."""
    import ecken_peilung as EP, anschlussdach_ecken as AE
    R = AE.WAHL_RADIUS_M; kamera_fn = kamera_fn or _kamera_standard(od)
    def fn(punkt, w=None):
        kl = [k for k in ((w or {}).get("klicks") or []) if k.get("pixel_orig") is not None and kamera_fn(k.get("foto")) is not None]
        if not kl:
            fo = EP.fotos_laden(od, fd, punkt, R, max_fotos, None, log=log, radius_z=R)
            return dict(EP.peilen(fo, punkt, R, radius_z=R), verfahren="kugel")
        k = kl[0]; fo = EP.fotos_laden(od, fd, punkt, TIEFE_FREI_M, max_fotos, None, log=log, radius_z=TIEFE_FREI_M, verdeckung=modell is not None, modell=modell)
        if not any(f["name"] == k["foto"] for f in fo):
            f0 = _foto_laden(od, fd, k["foto"], kamera_fn)
            if f0: fo.append(f0)
        return peilen_strahl(fo, k["foto"], k["pixel_orig"], k.get("abstand_px"), punkt)
    return fn


def _peil_rufen(peil_fn, punkt, w):
    """peil_fn(punkt) oder peil_fn(punkt, w) (Strahl-Peilung braucht die Klicks)."""
    try: n = peil_fn.__code__.co_argcount
    except AttributeError: n = 1
    return peil_fn(punkt, w) if n >= 2 else peil_fn(punkt)


def stufe(objekt, stl=None, aus=None, max_fotos=24, log=print, peil_fn=None, kamera_fn=None):
    import klick_peilpunkte as KP, tor_meter as TM
    od = os.path.dirname(os.path.abspath(objekt)); obj = json.load(open(objekt))
    fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"]) if obj.get("fotos_dir") else None
    G = KP.punkte_fuer(od, fd=fd, log=log)
    if not G: log("PEIL-ANKER: keine gewaehlten Peilpunkte (nicht anwendbar)"); return 3, None
    if not stl:
        import ecken_klickseite as KS; stl = obj.get("stl") if obj.get("stl") and os.path.isabs(obj["stl"]) else KS.stl_finden(objekt)
    if not stl or not os.path.exists(stl): log(f"PEIL-ANKER FEHLER: kein STL ({stl})"); return 2, None
    T = modell_laden(stl); kamera_fn = kamera_fn or _kamera_standard(od); peil_fn = peil_fn or _peil_standard(od, fd, max_fotos, log, kamera_fn, T if SICHTWAHL else None)
    A = []
    for n, _p, w in G:
        a = anker_bestimmen(n, w, peil_fn, kamera_fn)
        if a["anker"] is not None:
            q, art = modell_punkt(T, a["anker"]); v = np.subtract(a["anker"], q)
            a.update(modell_punkt=np.round(q, 4).tolist(), modell_art=art, verschiebung_m=np.round(v, 4).tolist(), abstand_modell_m=round(float(np.linalg.norm(v)), 4))
        log(f"PEIL-ANKER {n} ({str(a['bauteil'])[:40]}): {a['status'].upper()} - {a['grund']}" + (f"; Modell {a['modell_art']} {a['abstand_modell_m']:.3f} m daneben" if a.get("verschiebung_m") else ""))
        A.append(a)
    B = []
    for b in sorted({a["bauteil"] or "?" for a in A}):
        aa = [a for a in A if (a["bauteil"] or "?") == b]; an = [a for a in aa if a["status"] == "angenommen"]
        if an:
            V = np.array([a["verschiebung_m"] for a in an]); v = np.median(V, axis=0); streu = float(np.max(np.linalg.norm(V - v, axis=1)))
            st = "widerspruch" if streu > TM.METER_TOR else "angenommen"
            B.append(dict(bauteil=b, status=st, anker=[a["id"] for a in an], verschiebung_m=np.round(v, 4).tolist(), betrag_m=round(float(np.linalg.norm(v)), 4),
                          rot=bool(np.linalg.norm(v) > TM.METER_TOR), streu_m=round(streu, 4), grund="Anker widersprechen sich" if st == "widerspruch" else "Lage-Anker aus Fotokanten"))
        else:
            st = "verworfen" if any(a["status"] == "verworfen" for a in aa) else "warnung"
            B.append(dict(bauteil=b, status=st, anker=[], verschiebung_m=None, rot=False, grund="; ".join(f"{a['id']}: {a['grund']}" for a in aa)))
    na = sum(a["status"] == "angenommen" for a in A); nv = sum(a["status"] == "verworfen" for a in A); nw = sum(a["status"] == "warnung" for a in A)
    R = dict(werkzeug="tools/peil_anker.py", stl=stl, tor_m=TM.METER_TOR, n_gewaehlt=len(A), n_angenommen=na, n_verworfen=nv, n_warnung=nw, anker=A, bauteile=B,
             zeile=f"PEIL-ANKER: {len(A)} Peilpunkte, {na} als Anker angenommen (Foto-Ecke = Klick), {nv} verworfen, {nw} ohne Fotobestaetigung; "
                   f"{sum(b['rot'] for b in B)} Bauteil(e) verfehlen ihren Anker > {TM.METER_TOR} m")
    log(R["zeile"])
    aus = aus or os.path.join(od, "audit", AUDIT)
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True); json.dump(R, open(aus, "w"), indent=1, ensure_ascii=False)
    return 0, R


def tor_m_aus_audit(od, datei=None):
    """METER_TOR, mit dem die Stufe gemessen hat (audit tor_m) - fuer Leser in der Generator-Umgebung ohne cv2/tor_meter. None ohne Datei."""
    p = datei or os.path.join(od, "audit", AUDIT)
    return json.load(open(p)).get("tor_m") if os.path.exists(p) else None


def anker_fuer(od, bauteil=None, datei=None):
    """Randbedingung fuer Bauteil-Stufen: [dict(id, bauteil, anker, verschiebung_m, toleranz_m)] - NUR angenommene Anker (Foto-Ecke, vom Klick bestaetigt), optional Regex auf den Bauteilnamen."""
    p = datei or os.path.join(od, "audit", AUDIT)
    if not os.path.exists(p): return []
    return [dict(id=a["id"], bauteil=a["bauteil"], anker=a["anker"], verschiebung_m=a.get("verschiebung_m"), toleranz_m=a["toleranz_m"])
            for a in json.load(open(p)).get("anker", []) if a.get("status") == "angenommen" and (not bauteil or re.search(bauteil, a.get("bauteil") or ""))]


def naechster_punkt(G, P):
    """Naechster Punkt eines Teils zu P: G = (n,3) Punkte -> naechste Ecke; G = (V, F) Dreiecksnetz -> naechster Oberflaechenpunkt (trimesh). None wenn leer."""
    P = np.asarray(P, float)
    if isinstance(G, tuple):
        V, F = np.asarray(G[0], float), np.asarray(G[1], int)    # numpy statt trimesh.proximity (braucht rtree, fehlt in der Generator-Umgebung)
        if not len(F): return None
        A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]; Q = []
        for X, Y in ((A, B), (B, C), (C, A)):                                  # naechster Punkt je Kante
            e = Y - X; t = np.clip(np.einsum("ij,ij->i", P - X, e) / np.maximum(np.einsum("ij,ij->i", e, e), 1e-18), 0, 1); Q.append(X + t[:, None] * e)
        nn = np.cross(B - A, C - A); n2 = np.maximum(np.einsum("ij,ij->i", nn, nn), 1e-18); H = P - (np.einsum("ij,ij->i", P - A, nn) / n2)[:, None] * nn   # Lot in die Ebene
        inn = np.ones(len(F), bool)
        for X, Y in ((A, B), (B, C), (C, A)): inn &= np.einsum("ij,ij->i", np.cross(Y - X, H - X), nn) >= 0
        Q.append(np.where(inn[:, None], H, np.inf)); Q = np.concatenate(Q); i = int(np.argmin(np.linalg.norm(Q - P, axis=1))); return Q[i]
    V = np.asarray(G, float).reshape(-1, 3)
    return V[int(np.argmin(np.linalg.norm(V - P, axis=1)))] if len(V) else None


def anker_angleichen(gruppen, anker, normale=None, max_aussen_m=None, streu_max_m=None):
    """LAGE-ANKER AN EINE BAUTEILFAMILIE (15.12.2026, klick-anker-1215; zuerst Vorbauten, bauteile.vorbauten_aus_json). gruppen: {schluessel: (n,3) Eckpunkte des gebauten
    Teils} ODER {schluessel: (V, F) Dreiecksnetz}; anker: Liste aus anker_fuer (nur angenommene). Jeder Anker gehoert zur naechsten Gruppe; Verschiebung = Anker -
    naechster OBERFLAECHENpunkt (Netz) bzw. naechste Ecke (nur Punkte) - die kleinste Verschiebung, die das Teil an den Anker bringt (absolut, kein
    Aufsummieren ueber Laeufe). Nur INNERHALB toleranz_m angewandt, sonst WARNUNG ohne Verschiebung (der Anker sagt dann: Teil liegt falsch - Bau-/Messfehler suchen,
    nicht wegschieben). Mehrere Anker einer Gruppe: Median, Streuung > tor_meter.METER_TOR = Warnung. normale + max_aussen_m: Anteil vom Bau weg (z. B. aus der Wand
    heraus) hoechstens max_aussen_m (Einbindung), sonst Warnung (Spalt). -> {schluessel: dict(verschiebung (3,) | None, status verschoben|warnung, grund, anker)}."""
    if not anker or not gruppen: return {}
    if streu_max_m is None:
        import tor_meter as TM; streu_max_m = TM.METER_TOR   # Generator-Umgebung ohne cv2: streu_max_m aus audit tor_m uebergeben (tor_meter_aus_audit)
    zu = {}
    for a in anker:
        P = np.asarray(a["anker"], float); best = None
        for k, V in gruppen.items():
            q = naechster_punkt(V, P)
            if q is None: continue
            d = float(np.linalg.norm(q - P))
            if best is None or d < best[1]: best = (k, d, P - q)
        if best: zu.setdefault(best[0], []).append((a, best[1], best[2]))
    out = {}
    for k, L in zu.items():
        ids = [a["id"] for a, _, _ in L]; inn = [(a, d, v) for a, d, v in L if d <= float(a["toleranz_m"])]
        if not inn:
            out[k] = dict(verschiebung=None, status="warnung", anker=ids, grund="Anker %s: naechste Bauteilecke %.2f m daneben (> Toleranz %.2f m) - keine Verschiebung, Bau/Messung pruefen"
                          % (",".join(ids), min(d for _, d, _ in L), max(float(a["toleranz_m"]) for a, _, _ in L))); continue
        V = np.array([v for _, _, v in inn]); v = np.median(V, axis=0); st = float(np.max(np.linalg.norm(V - v, axis=1)))
        if st > streu_max_m:
            out[k] = dict(verschiebung=None, status="warnung", anker=ids, grund="Anker widersprechen sich (Streuung %.2f m > %.2f m)" % (st, streu_max_m)); continue
        nr = np.zeros(3)
        if normale is not None: nr[:len(np.ravel(normale))] = np.ravel(normale)   # Fassadennormale darf 2D (horizontal) sein
        if normale is not None and max_aussen_m is not None and float(v @ nr) > max_aussen_m:
            out[k] = dict(verschiebung=None, status="warnung", anker=ids, grund="Verschiebung %.2f m aus dem Bau heraus > Einbindung %.2f m (Spalt) - keine Verschiebung" % (float(v @ nr), max_aussen_m)); continue
        out[k] = dict(verschiebung=v, status="verschoben", anker=ids, grund="Lage-Anker %s (Foto-Ecke am Klick): %.3f m verschoben (<= Toleranz)" % (",".join(i for i in ids), float(np.linalg.norm(v))))
    return out


def bild_je_punkt(R, od, fd, aus, n_fotos=3, halb_px=220):
    """Pruefbild: je Peilpunkt eine Zeile - Klickfoto (gelbes Kreuz Klick) + bis n_fotos zustimmende Fotos. Blau = projizierte Suchstrecke des Klick-Sehstrahls,
    rot = Kandidat punkt_m, gruen = Foto-Ecke, orange = weitere Hypothesen. Ausschnitt halb_px um die Ecke."""
    import cv2, nutzer_wahl as NW, ecken_klickseite as KS
    kamera_fn = _kamera_standard(od); zeilen = []
    for a in R["anker"]:
        p = a.get("peilung") or {}; s = p.get("strahl"); E = a.get("foto_ecke") or (a.get("hypothesen") or [{}])[0].get("punkt")
        namen = ([s["klick_foto"]] if s else []) + [f["foto"] for f in (p.get("fotos") or []) if not s or f["foto"] != s["klick_foto"]][:n_fotos]; kacheln = []
        for i, n in enumerate(namen):
            K = kamera_fn(n); fp = NW.foto_datei(od, fd, n) if K else None; im = cv2.imread(fp) if fp else None
            if im is None: continue
            mitte = KS.projiziere(K, [E])[0] if E else KS.projiziere(K, [a["klick"]])[0]
            if s:
                C, d = np.array(s["C"]), np.array(s["d"]); Q = KS.projiziere(K, C + np.linspace(*s["tiefe_m"], 24)[:, None] * d)
                cv2.polylines(im, [Q.round().astype(np.int32)], False, (255, 120, 0), 2)
            uk = KS.projiziere(K, [a["klick"]])[0]; cv2.circle(im, tuple(int(x) for x in uk), 10, (0, 0, 255), 2)
            if i == 0 and s: cv2.drawMarker(im, tuple(int(x) for x in s["pixel"]), (0, 255, 255), cv2.MARKER_CROSS, 30, 2)
            for h in a.get("hypothesen") or []:
                uh = KS.projiziere(K, [h["punkt"]])[0]; cv2.circle(im, tuple(int(x) for x in uh), 6, (0, 255, 0) if h["punkt"] == E else (0, 160, 255), 2)
            x0, y0 = int(mitte[0]), int(mitte[1]); pad = cv2.copyMakeBorder(im, halb_px, halb_px, halb_px, halb_px, cv2.BORDER_CONSTANT)
            k = pad[y0:y0 + 2 * halb_px, x0:x0 + 2 * halb_px].copy()
            if k.shape[:2] != (2 * halb_px, 2 * halb_px): continue
            cv2.putText(k, ("KLICK " if i == 0 and s else "") + n[-15:], (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2); kacheln.append(k)
        if not kacheln: continue
        while len(kacheln) < n_fotos + 1: kacheln.append(np.zeros_like(kacheln[0]))
        z = np.hstack(kacheln[:n_fotos + 1]); kopf = np.zeros((34, z.shape[1], 3), np.uint8)
        cv2.putText(kopf, f"{a['id']} {str(a['bauteil'])[:26]}: {a['status'].upper()} - {a['grund'][:95]}", (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        zeilen.append(np.vstack([kopf, z]))
    if zeilen: cv2.imwrite(aus, np.vstack(zeilen), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return len(zeilen)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("objekt"); ap.add_argument("--stl"); ap.add_argument("--aus"); ap.add_argument("--max_fotos", type=int, default=24)
    ap.add_argument("--bild", help="Pruefbild je Peilpunkt (JPG); mit --nur_bild aus vorhandenem --aus-JSON"); ap.add_argument("--nur_bild", action="store_true")
    a = ap.parse_args(argv); od = os.path.dirname(os.path.abspath(a.objekt)); obj = json.load(open(a.objekt))
    fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"]) if obj.get("fotos_dir") else None
    if a.nur_bild: R, rc = json.load(open(a.aus or os.path.join(od, "audit", AUDIT))), 0
    else: rc, R = stufe(a.objekt, a.stl, a.aus, a.max_fotos)
    if a.bild and R: print(f"PEIL-ANKER Bild: {bild_je_punkt(R, od, fd, a.bild)} Zeilen -> {a.bild}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
