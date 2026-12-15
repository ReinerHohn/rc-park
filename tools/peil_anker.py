#!/usr/bin/env python3
"""peil_anker.py - NUTZER-PEILPUNKTE ALS LAGE-ANKER beim Bauteil-Bau (15.12.2026, Planschritt P-D, Zweig klick-bau-1215). Generisch, kein Sonderfall je Bauteil.
Anlass: 4 Ecken per Klick gewaehlt (b002 Vordach Nord, b003 Laterne, b009 Rundturmdach, b020 Ortstein), aber keine Baustufe las sie - sie waren nur Pruefpunkte
(tools/klick_peilpunkte.py pruefen) und lagen dazu im falschen Format (wahlen/peilpunkte_ecken_gut.json = ecken_wahl, nicht klick_peilpunkte_v1) -> still ungelesen.

GESTALT NUR AUS FOTOKANTEN: der Klick ist KEIN Mass. Je gewaehltem Peilpunkt:
  1. Foto-Ecke: tools/ecken_peilung.peilen im Fenster (anschlussdach_ecken.WAHL_RADIUS_M) um den Klickpunkt - Schnitt der Fotokanten, trianguliert aus >= 3 Fotos
     (Spreizung, Zufallsprobe, Eindeutigkeit wie die Peilung).
  2. Abgleich mit dem Klick als Lage-Anker: Abstand Foto-Ecke <-> Klick <= toleranz_m (max(tor_meter.METER_TOR, Klickunsicherheit abstand_px in Metern am Objekt))
     -> 'angenommen', ANKER = Foto-Ecke. Groesser -> 'verworfen' (Fotokanten zeigen dort eine andere Ecke). Peilung ungueltig -> 'warnung' (Fotos bestaetigen den Klick nicht).
  3. Modell-Abgleich: naechste Modell-Ecke (klick_sammelseite.modell_ziel, sonst naechste Oberflaeche) -> Verschiebung Modell -> Anker je Bauteil; > METER_TOR = rot.
Ausgabe audit/peil_anker.json; Bauteil-Stufen holen die Randbedingung ueber anker_fuer(od, bauteil=<regex>) (NUR angenommene Anker, nie Klickpunkte).
Kettenstufe 'bauplan_peil_anker' (tools/gesamtkette.py, nach bauplan_klick_peilpunkte). rc 0 gemessen, 3 keine Wahl, 2 Fehler.
Verwandt: tools/klick_peilpunkte.py (Pruefpunkte, Leser), tools/ecken_peilung.py (Ecke aus Fotokanten), tools/anschlussdach_ecken.py (Klickwahl-Muster, wahl_restfehler_m), tools/klick_sammelseite.py (modell_ziel), tools/nutzer_wahl.py.
Aufruf: tools/py tools/peil_anker.py <objekt.json> [--stl S] [--aus audit/peil_anker.json] [--max_fotos 24]
Test: tools/test_peil_anker.py. Doku: Doku/projekt/pipeline/klick_sammlung_1215/README.md (Abschnitt Lage-Anker)."""
import argparse, json, os, re, sys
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
    klick = [float(x) for x in w["punkt"]]; p = peil_fn(klick) or {}
    if zentrum_fn is not None: ab, tol, art = (lambda P: float(np.linalg.norm(np.subtract(P, klick)))), toleranz_m(w, kamera_fn, zentrum_fn), "punkt"
    else: ab, tol, art = klick_abstand_fn(w, kamera_fn)
    pz = {k: p.get(k) for k in ("gueltig", "grund", "n_fotos", "spreizung_grad", "fehler_px_median", "rc")}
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


def _peil_standard(od, fd, max_fotos, log):
    import ecken_peilung as EP, anschlussdach_ecken as AE
    R = AE.WAHL_RADIUS_M
    def fn(punkt):
        fo = EP.fotos_laden(od, fd, punkt, R, max_fotos, None, log=log, radius_z=R)
        return EP.peilen(fo, punkt, R, radius_z=R)
    return fn


def stufe(objekt, stl=None, aus=None, max_fotos=24, log=print, peil_fn=None, kamera_fn=None):
    import klick_peilpunkte as KP, tor_meter as TM
    od = os.path.dirname(os.path.abspath(objekt)); obj = json.load(open(objekt))
    fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"]) if obj.get("fotos_dir") else None
    G = KP.punkte_fuer(od, fd=fd, log=log)
    if not G: log("PEIL-ANKER: keine gewaehlten Peilpunkte (nicht anwendbar)"); return 3, None
    if not stl:
        import ecken_klickseite as KS; stl = obj.get("stl") if obj.get("stl") and os.path.isabs(obj["stl"]) else KS.stl_finden(objekt)
    if not stl or not os.path.exists(stl): log(f"PEIL-ANKER FEHLER: kein STL ({stl})"); return 2, None
    T = modell_laden(stl); kamera_fn = kamera_fn or _kamera_standard(od); peil_fn = peil_fn or _peil_standard(od, fd, max_fotos, log)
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


def anker_fuer(od, bauteil=None, datei=None):
    """Randbedingung fuer Bauteil-Stufen: [dict(id, bauteil, anker, verschiebung_m, toleranz_m)] - NUR angenommene Anker (Foto-Ecke, vom Klick bestaetigt), optional Regex auf den Bauteilnamen."""
    p = datei or os.path.join(od, "audit", AUDIT)
    if not os.path.exists(p): return []
    return [dict(id=a["id"], bauteil=a["bauteil"], anker=a["anker"], verschiebung_m=a.get("verschiebung_m"), toleranz_m=a["toleranz_m"])
            for a in json.load(open(p)).get("anker", []) if a.get("status") == "angenommen" and (not bauteil or re.search(bauteil, a.get("bauteil") or ""))]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("objekt"); ap.add_argument("--stl"); ap.add_argument("--aus"); ap.add_argument("--max_fotos", type=int, default=24)
    a = ap.parse_args(argv); rc, _ = stufe(a.objekt, a.stl, a.aus, a.max_fotos); return rc


if __name__ == "__main__":
    sys.exit(main())
