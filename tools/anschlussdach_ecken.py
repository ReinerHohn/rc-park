#!/usr/bin/env python3
"""anschlussdach_ecken.py <objekt.json> <anschlussdach.json> --aus <neu.json> [--beleg DIR] [--max_fotos 60]
ANSCHLUSSDACH-ENDPUNKTE aus der ECKEN-PEILUNG (13.12.2026, Plan F, Branch anschlussdach-ecken-1213). SCHALTER, Standard AUS: anschlussdach_mass.py --ecken
oder Umgebung ANSCHLUSSDACH_ECKEN=1 (bis zur Nutzerabnahme nicht in der Kette).

Verfahren (keine Hand-/Codex-Marken als Eingabe; die sind nur Tor): Fensterregel `ecken_peilung.fenster_aus_hypothese` (aus der Hypothese der Stufe) je Ecke
L (Ost-Traufecke links), R (rechts), B (First an der Wand) -> `ecken_peilung.peilen` (>= 3 Fotos, Spreizung >= 20 Grad, eindeutig, ZUFALL_Z_MIN).
 * L UND R gueltig -> Endpunkte aus der Peilung (auf die Wandebene projiziert), Querschnitt/Gestalt neu, gueltig = True.
 * B gueltig -> First aus der Peilung. B 'mehrdeutig'/ungueltig -> FALLBACK: First z_B der Stufe selbst (Wand-Laengsgrenze, Bestform der Hypothesenkanten),
   als solcher markiert (first_quelle = 'stufe_fallback', ANNAHME); fehlt auch der, nicht bauen.
 * sonst: gueltig = False, Grund + Fotoauftrag (wie bisher 'nicht gebaut').
Die Peilung ist ein VORSCHLAG (Zufallsgegenprobe nur SCHWACH, AUC 0,79); der Beweis des Ergebnisses ist `beleg()`: Rueckprojektion des gebauten Dachs
(Kehllinie L-B-R, Traufkanten) in >= 3 Fotos gegen Fotokanten (Canny + Orientierung, Median px, Anteil <= 6 px) gegen Versatz-Nulllinien, plus Bild.
Grenze: Verdeckung durch das Modell wird in beleg() NICHT geprueft (Fotos = Peilungs-Fotos, die die Ecken sehen).
Verwandt: tools/ecken_peilung.py (Peilung), tools/anschlussdach_mass.py (Stufe, Schalter --ecken), tools/ecken_peilung_tor.py (Codex-Tor), bauteile.anschlussdach_spaet (Bau).
rc 0 gebaut/gueltig, 3 nicht gebaut.
"""
import sys, os, json, math, argparse
import numpy as np, cv2

H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

BELEG_PX = 6.0        # px (Originalbild): Fotokante <= 6 px von der projizierten Kante zaehlt als getroffen (Auftrag T2)
BELEG_VERSATZ = 0.25  # m: Versatz-Nulllinie (4 Richtungen in der Wandebene t/z), wie anschlussdach_mass.TOR_VERSATZ
BELEG_MIN_FOTOS = 3   # Kantenpassung in >= 3 Fotos je Kante (Auftrag T2)
BELEG_N = 40          # Abtastpunkte je Kante
BELEG_MIN_PUNKTE = 12 # gueltige (im Bild) Abtastpunkte, sonst traegt das Foto fuer die Kante nichts bei
ORI_BINS = 8          # Orientierungsfaecher der Kantenrichtung (Kante nur mit passender Gradientenrichtung)
ECKEN = ("L", "R", "B")
OHNE_PROJEKTION = False  # SCHALTER (14.12.2026, Zweig anschluss-ohne-projektion-1214), Standard AUS: Traufecken/First mit TRIANGULIERTER Tiefe statt auf die Modellwand projiziert (Env ANSCHLUSSDACH_OHNE_PROJEKTION=1, CLI --ohne_projektion)
ECKEN_WAHL = None  # SCHALTER (14.12.2026, Zweig ecken-gewaehlt-stufe-1214), Standard AUS: Pfad einer Ecken-Datei (tools/ecken_wahl_lesen.py: ecken {R: {punkt, gewaehlt: true, klicks}}); gewaehlte Ecken ersetzen die Peilung (Env ANSCHLUSSDACH_ECKEN_WAHL=<pfad>, CLI --ecken_wahl)
VERDECKUNG_STL = None  # Modell-STL fuer die Verdeckungswahl (Schalter: Umgebung ANSCHLUSSDACH_VERDECKUNG=1 + ANSCHLUSSDACH_VERDECKUNG_STL=<STL>, oder CLI --verdeckung <STL>); Standard AUS = byte-identisch
_MODELL = {}


def verdeckung_modell():
    """trimesh des Modells fuer die Verdeckungswahl der Ecken-Peilung, oder None (Schalter AUS). Schalter AN ohne STL = laut abbrechen (kein stiller Verlust)."""
    stl = VERDECKUNG_STL or (os.environ.get("ANSCHLUSSDACH_VERDECKUNG_STL") if os.environ.get("ANSCHLUSSDACH_VERDECKUNG") == "1" else None)
    if not stl:
        if os.environ.get("ANSCHLUSSDACH_VERDECKUNG") == "1": raise SystemExit("ANSCHLUSSDACH_VERDECKUNG=1 ohne ANSCHLUSSDACH_VERDECKUNG_STL")
        return None
    if stl not in _MODELL:
        import fotokanten_tor as FK, trimesh
        m_ = FK.stl_laden(stl, 87 / 1000.0); mo = trimesh.Trimesh(m_.vertices, m_.faces, process=True); mo.merge_vertices(); _MODELL[stl] = mo
    return _MODELL[stl]


def _fotos(od, fd, D, ecke, max_fotos, log):
    import ecken_peilung as EP
    z, rh, rz = EP.fenster_aus_hypothese(D, ecke)
    mo = verdeckung_modell()
    fo = EP.fotos_laden(od, fd, z, rh, max_fotos, None, log=log, radius_z=rz, **(dict(verdeckung=True, modell=mo) if mo is not None else {}))
    ri = None
    if ecke == "B":
        sp_ = np.array(list(D["achse"]) + [D["kegel"]["z_spitze"]], float); ri = lambda P: (sp_ - P) / np.linalg.norm(sp_ - P)
    return z, rh, rz, fo, ri


def peilen_ecke(od, fd, D, ecke, max_fotos=24, log=print):
    """-> (peilung-dict, fotos). Je Ecke nach Fensterregel."""
    import ecken_peilung as EP
    z, rh, rz, fo, ri = _fotos(od, fd, D, ecke, max_fotos, log)
    return EP.peilen(fo, z, rh, radius_z=rz, richtung=ri), fo


WAHL_ART = "anschlussdach_ecken"   # versionierte Wahl modelle/<objekt>/wahlen/anschlussdach_ecken.json (tools/nutzer_wahl.py, 15.12.2026)


def wahl_laden(pfad=None, od=None, fd=None, log=print):
    """--ecken_wahl / ECKEN_WAHL / Umgebung ANSCHLUSSDACH_ECKEN_WAHL (Pfad; 0 = abgeschaltet) / versionierte Datei <od>/wahlen/anschlussdach_ecken.json -> Ecken-Datei (dict) oder None.
    15.12.2026 (P-D): die versionierte Datei gilt STANDARDMAESSIG (vorher nur per Umgebung -> Laeufe ohne Variable verloren die Nutzerwahl still). Datei fehlt/unlesbar/Format
    falsch oder (mit od) Klick-Foto fehlt/Hash anders = laut abbrechen (kein stiller Rueckfall auf die Peilung)."""
    import nutzer_wahl as NW
    pfad, herkunft = NW.pfad_waehlen("ANSCHLUSSDACH_ECKEN_WAHL", od, WAHL_ART, explizit=pfad or ECKEN_WAHL)
    if not pfad: return None
    try: d = json.load(open(pfad))
    except (OSError, ValueError) as x: raise SystemExit(f"ANSCHLUSSDACH_ECKEN_WAHL {pfad}: nicht lesbar ({x})")
    if not isinstance(d, dict) or not isinstance(d.get("ecken"), dict): raise SystemExit(f"ANSCHLUSSDACH_ECKEN_WAHL {pfad}: Format (Feld 'ecken') fehlt")
    if od: NW.fotobezug_pruefen([k for w in d["ecken"].values() if w.get("gewaehlt") is True for k in (w.get("klicks") or [])], od, fd, "ANSCHLUSSDACH_ECKEN_WAHL", pfad, log)
    log(f"ECKEN-WAHL QUELLE: {herkunft} {pfad} ({len([w for w in d['ecken'].values() if w.get('gewaehlt') is True])} Ecke(n) gewaehlt, Fotobezug {'geprueft' if od else 'nicht geprueft (ohne Objektordner)'})")
    return d


def wahl_vorhanden(od):
    """Schaltet die Ecken-Stufe ohne ANSCHLUSSDACH_ECKEN=1 ein, wenn eine Wahl gilt (versioniert oder per Umgebung) - fuer tools/anschlussdach_mass.py."""
    import nutzer_wahl as NW
    return NW.pfad_waehlen("ANSCHLUSSDACH_ECKEN_WAHL", od, WAHL_ART, explizit=ECKEN_WAHL)[0] is not None


def wahl_restfehler_m(klicks, punkt, kamera_fn):
    """Restfehler der Triangulation des gewaehlten Punkts: Rueckprojektion des 3D-Punkts in jedes Klick-Foto gegen den Klick (Originalpixel) -> Meter am Objekt (tools/tor_meter: px * Entfernung / f_px).
    kamera_fn(foto) -> Kamera-dict oder None. -> dict(median_px, median_m, je_foto) oder None (keine Kamera, NICHT 0)."""
    import ecken_klickseite as KS, tor_meter as TM
    je = []
    for k in klicks or []:
        K = kamera_fn(k.get("foto"))
        if K is None: continue
        uv = KS.projiziere(K, [punkt])[0]; px = float(np.hypot(uv[0] - k["pixel_orig"][0], uv[1] - k["pixel_orig"][1])); m, d = TM.meter_je_foto(K, punkt, px)
        je.append(dict(foto=k.get("foto"), px=round(px, 2), m=round(m, 4), entfernung_m=round(d, 2)))
    if not je: return None
    return dict(median_px=round(float(np.median([j["px"] for j in je])), 2), median_m=round(float(np.median([j["m"] for j in je])), 4), je_foto=je)


WAHL_RADIUS_M = 0.8   # m: Suchfenster der Eckkandidaten um den gewaehlten Punkt (= Fenster der Peilung n_*.json: suchfenster.radius_m 0.8)


def stuetzende_fotos(je_foto, tol_m=None):
    """Zaehlung (14.12.2026, regel_fotozahl.md): je_foto = [{foto, px, m}] (m = Abstand Eckkandidat <-> Projektion des gewaehlten Punkts in Metern am Objekt, tools/tor_meter;
    None = kein Kandidat). Stuetzend = m <= tor_meter.METER_TOR (oder tol_m); gleicher Fotoname zaehlt einmal (bester Wert). -> dict(n_fotos, fotos, n_geprueft, restfehler_m (Median der Stuetzenden, None ohne), restfehler_px)."""
    import tor_meter as TM
    tol = TM.METER_TOR if tol_m is None else tol_m; best = {}
    for f in je_foto or []:
        n = f.get("foto")
        if n is None: continue
        if n not in best or (f.get("m") is not None and (best[n].get("m") is None or f["m"] < best[n]["m"])): best[n] = f
    st = [best[n] for n in sorted(best) if best[n].get("m") is not None and best[n]["m"] <= tol]
    return dict(n_fotos=len(st), fotos=[dict(foto=f["foto"], px=f.get("px"), m=round(float(f["m"]), 4)) for f in st], n_geprueft=len(best), tol_m=tol,
                restfehler_m=round(float(np.median([f["m"] for f in st])), 4) if st else None, restfehler_px=round(float(np.median([f["px"] for f in st])), 2) if st and all(f.get("px") is not None for f in st) else None)


def stuetzung_je_foto(punkt, fo, radius=WAHL_RADIUS_M):
    """Fotos fo [{name, K, gray}] -> je Foto Abstand des naechsten Eckkandidaten (Fotokante, ecken_peilung.kandidaten) zur Projektion des Punkts: [{foto, px, m}]. Punkt hinter der Kamera: Foto zaehlt nicht mit."""
    import ecken_peilung as EP, tor_meter as TM
    pr_ = EP._AM().projektion; out = []; punkt = np.asarray(punkt, float)
    for f in fo or []:
        K = f["K"]; u, v, zc = pr_(K)[2](punkt[None])
        if zc[0] < 0.5: continue
        c, _st, _rp = EP.kandidaten(f["gray"], K, punkt, radius)
        if len(c) == 0: out.append(dict(foto=f["name"], px=None, m=None)); continue
        px = float(np.min(np.hypot(c[:, 0] - u[0], c[:, 1] - v[0]))); out.append(dict(foto=f["name"], px=round(px, 2), m=round(TM.meter_je_foto(K, punkt, px)[0], 4)))
    return out


ZUFALL_N_PUNKTE = 200   # Zufallspunkte der Klickwahl-Zufallsprobe (Auftrag 14.12.2026: mind. 200)
ZUFALL_SEED = 1214      # fester Seed (deterministisch)
ZUFALL_STREU_MIN = 1.0  # Foto: Untergrenze der Streuung der Zufallszaehlung (sonst z -> unendlich bei lauter Nullen)
ZUFALL_KUGEL_FAKTOR = 0.5     # Zufallspunkte in Kugel = 0,5 x WAHL_RADIUS_M (0,4 m): Kandidatenfenster = WAHL_RADIUS_M (wie die Zaehlung am gewaehlten Punkt, gleiche Kandidaten, n bleibt 16) und bleibt bei Punkt + METER_TOR (0,12 m) innerhalb; ein groesseres Fenster kuerzte N_KAND und senkte n von 16 auf 8 (Messung 14.12.)


def zufallspunkte(punkt, n=None, seed=None, radius=WAHL_RADIUS_M, ausschluss_m=None):
    """n gleichverteilte Punkte in der Kugel (radius, m) um punkt; Punkte innerhalb ausschluss_m (Standard tor_meter.METER_TOR) um punkt entfallen (werden nachgezogen). Fester Seed -> deterministisch."""
    import tor_meter as TM
    n = ZUFALL_N_PUNKTE if n is None else n; ausschluss_m = TM.METER_TOR if ausschluss_m is None else ausschluss_m
    rng = np.random.default_rng(ZUFALL_SEED if seed is None else seed); out = []; punkt = np.asarray(punkt, float)
    while len(out) < n:
        q = rng.uniform(-radius, radius, (4 * n, 3)); q = q[(np.linalg.norm(q, axis=1) <= radius) & (np.linalg.norm(q, axis=1) > ausschluss_m)]; out.extend(q.tolist())
    return punkt + np.array(out[:n])


def zufall_urteil(n, zaehler):
    """n = Zahl stuetzender Fotos am gewaehlten Punkt, zaehler = Zahlen stuetzender Fotos an den Zufallspunkten. z = (n - Mittel) / Streu wie ecken_peilung.zufall_erwartung (Streu >= ZUFALL_STREU_MIN);
    ok = z >= ecken_peilung.ZUFALL_Z_MIN. -> dict(n, erwartet, streu, z, z_min, n_punkte, max_zufall, ok)."""
    import ecken_peilung as EP
    a = np.asarray(zaehler, float); e = float(a.mean()); s = max(float(a.std()), ZUFALL_STREU_MIN); z = (n - e) / s
    return dict(n=int(n), erwartet=round(e, 2), streu=round(s, 2), z=round(float(z), 2), z_min=EP.ZUFALL_Z_MIN, n_punkte=int(len(a)), max_zufall=int(a.max()), ok=bool(z >= EP.ZUFALL_Z_MIN))


def zufall_zaehlung(punkt, fo, radius=WAHL_RADIUS_M, n=None, seed=None, tol_m=None):
    """Fotos fo [{name, K, gray}] -> (n_am_punkt, [Zahl stuetzender Fotos je Zufallspunkt]). Gleiches Lineal wie stuetzende_fotos (Eckkandidat <= METER_TOR in m am Objekt), Kandidaten
    einmal je Foto im Fenster radius (Zufallspunkte nur in der inneren Kugel); Punkt hinter der Kamera: Foto zaehlt fuer diesen Punkt nicht mit (wie stuetzung_je_foto). Der gewaehlte Punkt wird mit demselben Verfahren gezaehlt."""
    import ecken_peilung as EP, tor_meter as TM
    tol = TM.METER_TOR if tol_m is None else tol_m; pr_ = EP._AM().projektion; punkt = np.asarray(punkt, float)
    Q = np.vstack([punkt[None], zufallspunkte(punkt, n, seed, radius * ZUFALL_KUGEL_FAKTOR)]); zaehl = np.zeros(len(Q), int)
    for f in fo or []:
        K = f["K"]; u, v, zc = pr_(K)[2](Q)
        c, _st, _rp = EP.kandidaten(f["gray"], K, punkt, radius)
        if len(c) == 0: continue
        d = np.sqrt(((c[None, :, 0] - np.asarray(u)[:, None]) ** 2 + (c[None, :, 1] - np.asarray(v)[:, None]) ** 2)).min(1)
        dist = np.linalg.norm(TM.kamera_zentrum(K)[None] - Q, axis=1); m = d * dist / float(K["f_px"]); zaehl += ((m <= tol) & (np.asarray(zc) >= 0.5)).astype(int)
    return int(zaehl[0]), [int(x) for x in zaehl[1:]]


def _stuetz_standard(od, fd, max_fotos, log):
    """Standard-Fotoquelle der Stuetzungszaehlung: Fotos im Fenster um den gewaehlten Punkt (gleiche Sicht-/Verdeckungswahl wie die Peilung). Ohne od: None (nicht pruefbar)."""
    if not od: return None
    import ecken_peilung as EP
    cache = {}
    def laden(punkt):
        k = tuple(round(float(x), 6) for x in punkt)
        if k not in cache:
            mo = verdeckung_modell()
            cache[k] = EP.fotos_laden(od, fd, punkt, WAHL_RADIUS_M, max_fotos, None, log=log, radius_z=WAHL_RADIUS_M, **(dict(verdeckung=True, modell=mo) if mo is not None else {}))
        return cache[k]
    def fn(ecke, punkt): return stuetzung_je_foto(punkt, laden(punkt))
    fn.zufall = lambda ecke, punkt: zufall_zaehlung(punkt, laden(punkt))   # (n, [Zahlen an Zufallspunkten]) auf denselben Fotos
    return fn


ZUFALL_HART = False   # True: Zufallsprobe z < ZUFALL_Z_MIN macht die gewaehlte Ecke ungueltig; False (Standard): nur Warnung 'zufall_warnung' (Befund 14.12.: trennt nicht sicher, regel_zufall.md)


def _wahl_spreizung(punkt, stz, kamera_fn):
    """16.12.2026 (P-B): Richtungsspreizung (Grad, ecken_peilung.spreizung) der Kameras der STUETZENDEN Fotos am gewaehlten Punkt - bisher None (nie gerechnet),
    obwohl die Kehllinie an der Wand nur mit >= 3 Fotos UND Spreizung >= anschlussdach_mass.MIN_SPREIZ als trianguliert gilt. None = keine Kamera bekannt."""
    if not stz or kamera_fn is None: return None
    import ecken_peilung as EP, tor_meter as TM
    C = []
    for f in stz.get("fotos") or []:
        try:
            K = kamera_fn(f.get("foto"))
            if K is not None: C.append(dict(C=np.asarray(TM.kamera_zentrum(K), float)))
        except (KeyError, TypeError, ValueError): continue
    return round(EP.spreizung(np.asarray(punkt, float), C, range(len(C))), 1) if C else None


def kehle_beleg(P):
    """Beleg der Kehllinie (Schnitt Dach/Wand = Strecken L-B und B-R an der Wand): Endpunkte je >= MIN_FOTOS stuetzende Fotos UND Spreizung >= MIN_SPREIZ.
    Der Verlauf ZWISCHEN den Endpunkten ist gerade (ANNAHME), solange keine gueltige Kehl-Polylinie gemessen ist. -> dict(belegt, je_ecke, annahme, fotoauftrag)."""
    from gestalt_quelle import MIN_FOTOS
    import ecken_peilung as EP; MIN_SPREIZ = EP._AM().MIN_SPREIZ
    je = {k: dict(n_fotos=int(P[k].get("n_fotos") or 0), spreizung_grad=P[k].get("spreizung_grad"),
                  ok=bool(P[k].get("gueltig")) and int(P[k].get("n_fotos") or 0) >= MIN_FOTOS and (P[k].get("spreizung_grad") or 0.0) >= MIN_SPREIZ) for k in ECKEN if k in P}
    fehlt = [k for k, v in je.items() if not v["ok"]]
    return dict(belegt=not fehlt, je_ecke=je, min_fotos=MIN_FOTOS, min_spreizung_grad=MIN_SPREIZ,
                annahme="ANNAHME: Kehllinie zwischen den belegten Endpunkten gerade (Kehl-Polylinie der Stufe ungueltig)" + (f"; Endpunkte {','.join(fehlt)} NICHT trianguliert belegt" if fehlt else ""),
                fotoauftrag=(f"Endpunkt(e) {','.join(fehlt)} der Kehle: mind. {MIN_FOTOS} scharfe Fotos aus Richtungen >= {MIN_SPREIZ:.0f} Grad auseinander, dann Klickseite (anschlussdach_ecken) neu waehlen"
                             if fehlt else "Kehlverlauf (gerade/geschweift): Fotos frontal auf die Kehle Turmdach/Wand aus >= 3 Richtungen, dann tools/anschlussdach_mass.py (Polylinie)"))


def _wahl_ecke(k, w, kamera_fn, je_foto=None, zufall=None):
    """Peilungs-Ersatz (gleiche Felder wie ecken_peilung.peilen) fuer eine per Klick gewaehlte Ecke. n_fotos = Zahl der Fotos, die den gewaehlten Punkt stuetzen (stuetzende_fotos,
    neu gerechnet, NICHT die Klick- oder Stimmenzahl); Klickfotos separat (klick_fotos). gueltig nur bei >= gestalt_quelle.MIN_FOTOS stuetzenden Fotos; je_foto None = nicht pruefbar = ungueltig."""
    from gestalt_quelle import MIN_FOTOS
    kl = w.get("klicks") or []; rf = wahl_restfehler_m(kl, w["punkt"], kamera_fn); kf = sorted({x.get("foto") for x in kl if x.get("foto")})
    if je_foto is None: stz = None; n = 0; ok = False; grund = "gewaehlter Punkt: Stuetzung nicht pruefbar (keine Fotoquelle), Klickzahl zaehlt nicht"
    else:
        stz = stuetzende_fotos(je_foto); n = stz["n_fotos"]; ok = n >= MIN_FOTOS
        grund = "klickwahl" if ok else f"gewaehlter Punkt nur von {n} Fotos gestuetzt (< {MIN_FOTOS}; Restfehler <= {stz['tol_m']} m, {stz['n_geprueft']} Fotos geprueft)"
    zf = None; warn = None
    if zufall is not None:      # (n am Punkt, Zahlen an Zufallspunkten) -> z wie ecken_peilung (ZUFALL_Z_MIN)
        zf = zufall_urteil(*zufall)
        if not zf["ok"]:
            msg = f"Zufallsprobe: z {zf['z']} < {zf['z_min']} (am Punkt {zf['n']} Fotos, Zufall erwartet {zf['erwartet']} +- {zf['streu']}, max {zf['max_zufall']} bei {zf['n_punkte']} Zufallspunkten)"
            if ZUFALL_HART and ok: ok = False; grund = msg
            elif ok: warn = msg
    return dict(gueltig=ok, grund=grund, punkt=[float(x) for x in w["punkt"]], n_fotos=n, spreizung_grad=_wahl_spreizung(w["punkt"], stz, kamera_fn), fehler_px_median=rf["median_px"] if rf else None, zufall=zf, zufall_warnung=warn, klick_fotos=kf,
                fotos=[dict(foto=x["foto"]) for x in (stz["fotos"] if stz else [])], quelle="klickwahl", kandidat=w.get("kandidat"), restfehler_m=rf["median_m"] if rf else None, restfehler=rf, stuetzung=stz, **(dict(verfahren="freier_punkt") if w.get("verfahren") == "freier_punkt" else {}))


def ohne_projektion_an(flag=None):
    return bool(flag) or OHNE_PROJEKTION or os.environ.get("ANSCHLUSSDACH_OHNE_PROJEKTION") == "1"


def anwenden(E, od, fd, max_fotos=24, log=print, peil=None, ohne_projektion=None, ecken_wahl=None, kamera_fn=None, stuetz_fn=None, zufall_fn=None):
    """E = ein Dach-Dict der Stufe (daecher[i]) - wird veraendert. peil(ecke, E) -> (peilung, fotos) ist fuer Tests austauschbar.
    -> dict ecke -> (peilung, fotos). Ergebnis in E['ecken']; E['gueltig'] nur bei L und R gueltig (+ Querschnitt/Tor-Felder)."""
    if not all(k in E for k in ("wand", "raster", "punkte", "kegel", "achse")):
        E["ecken"] = dict(angewandt=False, grund="keine Hypothese der Stufe (Wand/Raster/Punkte fehlen)"); return {}
    peil = peil or (lambda ecke, E_: peilen_ecke(od, fd, E_, ecke, max_fotos, log))
    wahl = wahl_laden(ecken_wahl, od=od, fd=fd, log=log) if not isinstance(ecken_wahl, dict) else ecken_wahl; gew = {}
    if wahl:
        for k, w in wahl["ecken"].items():
            if k not in ECKEN: raise ValueError(f"Ecken-Wahl: unbekannte Ecke {k!r} (erlaubt {ECKEN})")
            if w.get("gewaehlt") is True and isinstance(w.get("punkt"), list) and len(w["punkt"]) == 3: gew[k] = w
        if kamera_fn is None:
            import fassade_ein_foto as FE
            def kamera_fn(foto):
                f_ = os.path.join(od, "messprotokoll", f"K-{foto}.json")
                return FE.kamera(f_) if od and os.path.exists(f_) else None
    if gew and stuetz_fn is None: stuetz_fn = _stuetz_standard(od, fd, max_fotos, log)
    zufall_fn = zufall_fn or getattr(stuetz_fn, "zufall", None)   # ohne Zufallsquelle (Test-Lambdas): Zufallsprobe nicht gerechnet (zufall None)
    res = {k: ((_wahl_ecke(k, gew[k], kamera_fn, stuetz_fn(k, gew[k]["punkt"]) if stuetz_fn else None, zufall_fn(k, gew[k]["punkt"]) if zufall_fn else None), []) if k in gew else peil(k, E)) for k in ECKEN}; P = {k: res[k][0] for k in ECKEN}
    W0 = np.array(E["wand"]["fuss"] + [0.0]); e = np.array(E["wand"]["e"] + [0.0])
    info = dict(angewandt=True, schalter="ANSCHLUSSDACH_ECKEN", quelle="tools/ecken_peilung.py (Fensterregel + peilen, ZUFALL_Z_MIN)", ecke={})
    for k in ECKEN: info["ecke"][k] = dict(gueltig=bool(P[k].get("gueltig")), grund=P[k].get("grund"), punkt=P[k].get("punkt"), n_fotos=P[k].get("n_fotos"),
                                            spreizung_grad=P[k].get("spreizung_grad"), fehler_px_median=P[k].get("fehler_px_median"), zufall=P[k].get("zufall"))
    if wahl:      # Protokoll NUR bei Schalter AN (AUS = Stufendatei byte-identisch)
        for k in ECKEN: info["ecke"][k]["quelle"] = P[k].get("quelle", "peilung")
        import tor_meter as TM
        for k in ECKEN:      # Peilungs-Ecken: reproj_px je Foto -> m (gleiches Lineal wie der Klickpunkt, tools/tor_meter.py), None ohne Kamera
            if k in gew or not P[k].get("gueltig") or not P[k].get("punkt"): continue
            ms = [TM.meter_je_foto(K_, P[k]["punkt"], f_["reproj_px"])[0] for f_ in P[k].get("fotos", []) if f_.get("reproj_px") is not None for K_ in [kamera_fn(f_.get("foto"))] if K_ is not None]
            info["ecke"][k]["restfehler_m"] = round(float(np.median(ms)), 4) if ms else None
        for k in gew: info["ecke"][k].update(**(dict(verfahren="freier_punkt") if P[k].get("verfahren") == "freier_punkt" else {}), kandidat=P[k]["kandidat"], restfehler_m=P[k]["restfehler_m"], restfehler=P[k]["restfehler"], klick_fotos=P[k]["klick_fotos"], stuetzung=P[k]["stuetzung"], zufall_warnung=P[k]["zufall_warnung"])
        info["wahl"] = dict(quelle="klickwahl", schalter="ANSCHLUSSDACH_ECKEN_WAHL", ecken=sorted(gew), restfehler_m={k: P[k]["restfehler_m"] for k in sorted(gew)}, hinweis="Ecke per Klick gewaehlt: gueltig nur mit >= 3 Fotos, die den Punkt stuetzen (Eckkandidat <= METER_TOR); Restfehler = Rueckprojektion des Punkts in die Klick-Fotos in m")
        for k in sorted(gew): log(f"ECKEN-WAHL Ecke {k}: quelle klickwahl, {'Verfahren freier_punkt' if P[k].get('verfahren') == 'freier_punkt' else 'Kandidat ' + str(P[k]['kandidat'])}, Punkt {P[k]['punkt']}, Restfehler {P[k]['restfehler_m']} m ({P[k]['fehler_px_median']} px)")
    E["ecken"] = info
    gr = [f"Ecke {k}: {P[k].get('grund')}" for k in "LR" if not P[k].get("gueltig")]
    if gr:
        E["gueltig"] = False; E["grund"] = "Ecken-Peilung nicht gueltig: " + "; ".join(gr); E["gestalt_quelle"] = None
        E["fotoauftrag"] = ("mind. 3 scharfe Fotos der Ost-Traufecken (links/rechts) des Treppenturm-Anschlussdachs aus verschiedenen Richtungen (>= 20 Grad), frontal/nah, frei von Stoerern; "
                            "danach tools/anschlussdach_ecken.py"); return res
    tl = float(np.dot(np.array(P["L"]["punkt"]) - W0, e)); tr = float(np.dot(np.array(P["R"]["punkt"]) - W0, e)); zl = float(P["L"]["punkt"][2]); zr = float(P["R"]["punkt"][2])
    if not (tl < -0.3 and tr > 0.3):
        E["gueltig"] = False; E["grund"] = f"Ecken-Peilung: L/R liegen nicht beidseits der Achse an der Wand (t_L {tl:.2f}, t_R {tr:.2f})"; E["gestalt_quelle"] = None; return res
    if P["B"].get("gueltig"):
        zb = float(P["B"]["punkt"][2]); fq = "peilung"
    else:
        zb = E.get("z_B"); fq = "stufe_fallback"
        if zb is None: E["gueltig"] = False; E["grund"] = "First weder gepeilt noch aus der Stufe"; E["gestalt_quelle"] = None; return res
        zb = float(zb)
        info["first"] = dict(quelle="stufe_fallback", grund=P["B"].get("grund"), hinweis="ANNAHME: First z_B = Bestform der Stufe (Hypothesenkanten, in der Ebene Achse -> Wand); NICHT gepeilt (Peilung mehrdeutig)")
    info.setdefault("first", dict(quelle=fq))["quelle"] = fq
    stufe_vorher = dict(punkte=E.get("punkte"), z_B=E.get("z_B"), seiten={k: dict(w=E["seiten"][k]["w"], z_E=E["seiten"][k]["z_E"]) for k in "LR" if k in (E.get("seiten") or {})}, gueltig=E.get("gueltig"))
    info["stufe_vorher"] = stufe_vorher
    for k, t, z in (("L", tl, zl), ("R", tr, zr)):
        E.setdefault("seiten", {}).setdefault(k, {}); E["seiten"][k].update(w=round(abs(t), 4), z_E=round(z, 4), n_fotos=int(P[k]["n_fotos"]), gesehen=int((P[k].get("trichter") or {}).get("mit_kandidaten") or P[k]["n_fotos"]),
                                                                            einigkeit="Peilung", spreizung_grad=P[k].get("spreizung_grad"), form="ecken_peilung", fotos=[f["foto"] for f in P[k].get("fotos", [])])
    E["z_B"] = round(zb, 4)
    pt = lambda t, z: np.round(W0 + t * e + [0, 0, z], 4).tolist()
    if ohne_projektion_an(ohne_projektion):
        # Tiefe der gepeilten Ecken je Wandnormale d (m, + = hinter der Modellwand, in Richtung d); B nur wenn gepeilt, sonst 0 (Stufe-Fallback hat keine Tiefe)
        d_ = np.array(E["wand"]["d"] + [0.0]); sL = float(np.dot(np.array(P["L"]["punkt"]) - W0, d_)); sR = float(np.dot(np.array(P["R"]["punkt"]) - W0, d_))
        sB = float(np.dot(np.array(P["B"]["punkt"]) - W0, d_)) if fq == "peilung" else 0.0
        E["tiefe_ecken"] = dict(L=round(sL, 4), B=round(sB, 4), R=round(sR, 4))
        E["punkte"] = dict(L=np.round(np.array(pt(tl, zl)) + sL * d_, 4).tolist(), B=np.round(np.array(pt(0.0, zb)) + sB * d_, 4).tolist(), R=np.round(np.array(pt(tr, zr)) + sR * d_, 4).tolist())
        info["ohne_projektion"] = dict(schalter="ANSCHLUSSDACH_OHNE_PROJEKTION", tiefe_ecken=E["tiefe_ecken"])
    else: E["punkte"] = dict(L=pt(tl, zl), B=pt(0.0, zb), R=pt(tr, zr))
    E["querschnitt_wand"] = [[tl, zl], [0.0, zb], [tr, zr]]; E["querschnitt_wand"] = [[tl, zl], [0.0, zb], [tr, zr]]; E["kehle_wand"] = None      # gerade Kehllinie (Polylinie der Stufe passt nicht zu verschobenen Ecken)
    nL, nR = P["L"]["n_fotos"], P["R"]["n_fotos"]; fn = sorted({f["foto"] for k in "LR" for f in P[k].get("fotos", [])})
    E["gestalt_quelle"] = dict(id=f"anschlussdach_ecken_{E.get('rund_id')}", werkzeug="anschlussdach_mass", art="foto", n_fotos=int(min(nL, nR)), fotos_gesehen=int(min(nL, nR)), fotos=fn[:16],
                               ecken_quelle=f"ecken_peilung L {nL} / R {nR}" + (" (klickwahl: " + ",".join(sorted(gew)) + ")" if gew else "") + (f" / B {P['B']['n_fotos']}" if fq == "peilung" else " / First Stufe-Fallback"))
    E["gueltig"] = True; E["grund"] = None; E["kehle_beleg"] = kb = kehle_beleg(P)
    E.setdefault("annahmen", []).append("ANNAHME: Ecken L/R aus der Ecken-Peilung (VORSCHLAG, Zufallsgegenprobe schwach) auf die Wandebene projiziert; Dach gerade Kehllinie")
    E["annahmen"].append(kb["annahme"] + " | Endpunkte " + ", ".join(f"{k} {v['n_fotos']} Fotos / {v['spreizung_grad']} Grad" for k, v in kb["je_ecke"].items()))
    if E.get("tiefe_ecken"): E["annahmen"].append("ANNAHME (ohne Projektion): Dachfuss reicht bis zum triangulierten Eckpunkt (Tiefe je Wandnormale), Wandkontakt am Eckpunkt; Kante Ecke-Ecke gerade; Tiefe der Peilung = Fotomessung, Streuung ~0,02-0,05 m")
    if fq != "peilung": E["annahmen"].append("ANNAHME: First z_B aus der Stufe (Peilung des Firsts mehrdeutig)")
    return res


# ----------------------------------------------------------------------------------------------- Foto-Beleg (T2)
def _kantenkarten(gray):
    s = min(1.0, 1600.0 / max(gray.shape)); g = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else gray
    gb = cv2.GaussianBlur(g, (0, 0), 1.2); gx = cv2.Sobel(gb, cv2.CV_32F, 1, 0); gy = cv2.Sobel(gb, cv2.CV_32F, 0, 1); mag = np.hypot(gx, gy)
    ce = cv2.Canny(gb, 0.4 * float(np.percentile(mag, 95)) / 4 + 10, 0.4 * float(np.percentile(mag, 95)) / 2 + 20) > 0
    ang = np.mod(np.degrees(np.arctan2(gy, gx)) + 90.0, 180.0)              # Kantenrichtung (senkrecht zum Gradienten)
    dts = []
    for b in range(ORI_BINS):
        c = b * 180.0 / ORI_BINS; dd = np.abs(((ang - c) + 90.0) % 180.0 - 90.0); m = ce & (dd <= 180.0 / ORI_BINS)       # +-22,5 Grad um die Bin-Mitte
        dts.append(cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 3))
    return s, dts


def _abstaende(pr, s, dts, A, B, n=BELEG_N):
    """Abtastpunkte der 3D-Strecke A-B -> Abstaende (Originalpixel) zur naechsten Fotokante gleicher Richtung; Punkte ausserhalb des Bildes entfallen."""
    X = A[None] + np.linspace(0, 1, n)[:, None] * (B - A)[None]; u, v, zc = pr(X); h, w = dts[0].shape
    if (zc <= 0.5).any(): return np.array([])
    du, dv = u[-1] - u[0], v[-1] - v[0]
    if math.hypot(du, dv) < 20: return np.array([])
    b = int(round(math.degrees(math.atan2(dv, du)) % 180.0 / (180.0 / ORI_BINS))) % ORI_BINS
    xs, ys = np.round(u * s).astype(int), np.round(v * s).astype(int); ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
    return dts[b][ys[ok], xs[ok]] / s


def kanten_3d(E):
    """Die belegten Kanten des gebauten Anschlussdachs (Welt): Kehle L-B, Kehle B-R (Wandebene), Traufkante L und R (waagrecht von der Ecke zum Kegel)."""
    W0 = np.array(E["wand"]["fuss"] + [0.0]); d = np.array(E["wand"]["d"] + [0.0]); Dw = float(E["wand"]["abstand"]); L, B, R = (np.array(E["punkte"][k], float) for k in "LBR")
    ax = np.array(E["achse"] + [0.0]); rt = float(E["kegel"]["r_traufe"]); out = dict(kehle_LB=(L, B), kehle_BR=(B, R))
    for k, Pk in (("traufe_L", L), ("traufe_R", R)):                   # entlang -d (zur Achse) bis der Abstand zur Achse r_traufe erreicht (Kegel an der Traufe)
        a = Pk - W0; q = np.array([Pk[0], Pk[1], 0.0]) - ax; dd = -d; bq = float(q @ dd); cq = float(q @ q) - rt * rt; disc = bq * bq - cq
        s = (-bq - math.sqrt(disc)) if disc > 0 else 0.5 * Dw
        s = min(max(s, 0.1), 1.2 * Dw); out[k] = (Pk, Pk + s * dd)
    return out


def beleg(E, fotos, mp, log=print, bild_pfad=None):
    """fotos: dict name -> gray (Originalbild); mp: messprotokoll-Ordner. -> dict (je Kante: Median px, Anteil <= BELEG_PX, Fotos; Versatz-Nulllinien als Gegenprobe)."""
    import anschlussdach_mass as AM, fassade_ein_foto as FE
    kt = kanten_3d(E); W0 = np.array(E["wand"]["fuss"] + [0.0]); e = np.array(E["wand"]["e"] + [0.0]); res = {}; karten = {}; Ks = {}
    ver = [(dt, dz) for dt, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    for n, g in fotos.items():
        K = FE.kamera(os.path.join(mp, f"K-{n}.json"))
        if K is None or g is None: continue
        Ks[n] = K; karten[n] = _kantenkarten(g)
    for kn, (A, B) in kt.items():
        je = {}; nul = []
        for n, K in Ks.items():
            pr = AM.projektion(K)[2]; s, dts = karten[n]; d0 = _abstaende(pr, s, dts, A, B)
            if len(d0) < BELEG_MIN_PUNKTE: continue
            dn = []
            for dt, dz in ver:
                sh = BELEG_VERSATZ * (dt * e + dz * np.array([0, 0, 1.0])); dn.append(_abstaende(pr, s, dts, A + sh, B + sh))
            dn = np.concatenate([x for x in dn if len(x)]) if any(len(x) for x in dn) else np.array([])
            je[n] = dict(median_px=round(float(np.median(d0)), 2), anteil=round(float((d0 <= BELEG_PX).mean()), 3), n=int(len(d0)),
                         nulllinie_median_px=round(float(np.median(dn)), 2) if len(dn) else None, nulllinie_anteil=round(float((dn <= BELEG_PX).mean()), 3) if len(dn) else None)
        if je:
            m = [v["median_px"] for v in je.values()]; a = [v["anteil"] for v in je.values()]; nm = [v["nulllinie_median_px"] for v in je.values() if v["nulllinie_median_px"] is not None]
            na = [v["nulllinie_anteil"] for v in je.values() if v["nulllinie_anteil"] is not None]
            res[kn] = dict(fotos=je, n_fotos=len(je), median_px=round(float(np.median(m)), 2), anteil_leq=round(float(np.mean(a)), 3), nulllinie_median_px=round(float(np.median(nm)), 2) if nm else None,
                           nulllinie_anteil=round(float(np.mean(na)), 3) if na else None, fotos_median_leq=int(sum(1 for x in m if x <= BELEG_PX)))
        else: res[kn] = dict(fotos={}, n_fotos=0)
    return res


def bild(E, fotos, mp, pfad, n=3, kopf=""):
    """Foto | Modell-Overlay je Foto (links Rohausschnitt, rechts mit projizierter Kehllinie L-B-R rot, Traufkanten gelb, Ecken beschriftet); die n Fotos mit dem groessten Dachausschnitt."""
    import anschlussdach_mass as AM, fassade_ein_foto as FE
    kt = kanten_3d(E); pts = np.array([E["punkte"][k] for k in "LBR"], float); zeilen = []; rang = []
    for nme, g in fotos.items():
        K = FE.kamera(os.path.join(mp, f"K-{nme}.json"))
        if K is None or g is None: continue
        u, v, zc = AM.projektion(K)[2](pts)
        if (zc < 0.5).any(): continue
        rang.append((float(np.hypot(u[0] - u[2], v[0] - v[2])), nme, K, g, u, v))
    for _, nme, K, g, u, v in sorted(rang, key=lambda x: -x[0])[:n]:
        pr = AM.projektion(K)[2]; rr = max(60, int(0.35 * math.hypot(u[0] - u[2], v[0] - v[2]))); x0, x1 = int(min(u) - rr), int(max(u) + rr); y0, y1 = int(min(v) - 2 * rr), int(max(v) + 2 * rr)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, g.shape[1]), min(y1, g.shape[0])
        if x1 - x0 < 30 or y1 - y0 < 30: continue
        c = cv2.cvtColor(g[y0:y1, x0:x1], cv2.COLOR_GRAY2BGR); o = c.copy(); sc = 640.0 / c.shape[1]
        def P_(X): uu, vv, _ = pr(np.array([X])); return int((uu[0] - x0)), int((vv[0] - y0))
        for kn, (A, B) in kt.items(): cv2.line(o, P_(A), P_(B), (0, 0, 255) if kn.startswith("kehle") else (0, 215, 255), max(1, int(2 / sc)))
        for k, X in zip("LBR", pts): cv2.circle(o, P_(X), max(3, int(5 / sc)), (0, 255, 0), -1); cv2.putText(o, k, (P_(X)[0] + 6, P_(X)[1] - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.9 / sc, (0, 255, 0), max(1, int(2 / sc)))
        z = np.hstack([cv2.resize(c, None, fx=sc, fy=sc), cv2.resize(o, None, fx=sc, fy=sc)]); cv2.putText(z, f"Foto {nme[-34:]}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 1); zeilen.append(z)
    if not zeilen: return False
    w = max(z.shape[1] for z in zeilen); zeilen = [cv2.copyMakeBorder(z, 0, 0, 0, w - z.shape[1], cv2.BORDER_CONSTANT) for z in zeilen]
    kopfz = np.zeros((54, w, 3), np.uint8); cv2.putText(kopfz, "FOTO (links) | MODELL-OVERLAY (rechts): Kehllinie rot, Traufkanten gelb, Ecken L/B/R gruen", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
    cv2.putText(kopfz, kopf[:150], (6, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 255), 1)
    cv2.imwrite(pfad, np.vstack([kopfz] + zeilen), [cv2.IMWRITE_JPEG_QUALITY, 88]); return True


def zusammenfassen(J, E):
    """Wie anschlussdach_mass.main: Kopf der Datei = erstes gueltiges Dach (bauteile.anschlussdach_spaet liest gueltig + gestalt_quelle AM KOPF); sonst nur gueltig=False."""
    out = dict(E) if E.get("gueltig") else {}; out.update(schema=J.get("schema", 1), gueltig=bool(E.get("gueltig")), daecher=J["daecher"]); return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("anschlussdach"); ap.add_argument("--aus", required=True); ap.add_argument("--beleg", default=None)
    ap.add_argument("--max_fotos", type=int, default=60); ap.add_argument("--ecken_wahl", default=None, help="Ecken-Datei der Klickseite (tools/ecken_wahl_lesen.py): gewaehlte Ecken ersetzen die Peilung; Standard AUS (auch ANSCHLUSSDACH_ECKEN_WAHL=<pfad>)")
    ap.add_argument("--ohne_projektion", action="store_true", help="Ecken mit trianguliertem 3D-Punkt (Tiefe) statt auf die Modellwand projiziert; Standard AUS")
    ap.add_argument("--verdeckung", default=None, help="Modell-STL: Verdeckungswahl der Ecken-Peilung (Schalter, Standard AUS; auch ANSCHLUSSDACH_VERDECKUNG=1 + ANSCHLUSSDACH_VERDECKUNG_STL)"); a = ap.parse_args(argv)
    global VERDECKUNG_STL; VERDECKUNG_STL = a.verdeckung
    od = os.path.dirname(os.path.abspath(a.objekt)); obj = json.load(open(a.objekt)); fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    J = json.load(open(a.anschlussdach)); E = J["daecher"][0]; res = anwenden(E, od, fd, a.max_fotos, ohne_projektion=a.ohne_projektion, ecken_wahl=wahl_laden(a.ecken_wahl, od=od, fd=fd))
    J = zusammenfassen(J, E); json.dump(J, open(a.aus, "w"), indent=1, ensure_ascii=False)
    print(f"ANSCHLUSSDACH-ECKEN: {'GEBAUT-FAEHIG' if E.get('gueltig') else 'NICHT gebaut'}: {E.get('grund')}; Punkte {E.get('punkte')}; First {E.get('ecken', {}).get('first')}")
    if a.beleg and E.get("gueltig"):
        os.makedirs(a.beleg, exist_ok=True); fo = {}
        for k in ECKEN:
            for f in res[k][1]: fo[f["name"]] = f["gray"]
        namen = sorted({f["foto"] for k in "LR" for f in res[k][0].get("fotos", [])}); fo = {n: fo[n] for n in namen if n in fo}
        B = beleg(E, fo, os.path.join(od, "messprotokoll")); json.dump(B, open(os.path.join(a.beleg, "beleg.json"), "w"), indent=1, ensure_ascii=False)
        for kn, v in B.items(): print(f"BELEG {kn}: {v.get('n_fotos')} Fotos, Median {v.get('median_px')} px, Anteil <= {BELEG_PX:.0f} px {v.get('anteil_leq')}, Nulllinie Median {v.get('nulllinie_median_px')} / Anteil {v.get('nulllinie_anteil')}")
        bild(E, fo, os.path.join(od, "messprotokoll"), os.path.join(a.beleg, "foto_overlay.jpg"), kopf=f"Ecken-Peilung VORSCHLAG; First: {E['ecken']['first']['quelle']}")
    return 0 if E.get("gueltig") else 3


if __name__ == "__main__":
    sys.exit(main())
