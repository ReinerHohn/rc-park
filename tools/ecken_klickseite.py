#!/usr/bin/env python3
"""ecken_klickseite.py - eigenstaendige Klickseite (ein HTML, ohne Server, Handy/Desktop) zur menschlichen Wahl der richtigen Ecke (14.12.2026, Plan G1).

Hintergrund: die Ecken-Peilung (tools/ecken_peilung.py) ist als alleinige Quelle zu unsicher (Streuung 0,28-0,48 m, mehrdeutig durch zweite Hypothese). Codex-Versuch
(Zweig origin/codex-s0a-1213, Doku/projekt/pipeline/s0a_1213/klickvergleich.py + traufwahl.html): ein Klick in EINEM Foto waehlt unter den Peilungs-Kandidaten den mit
kleinstem Bildabstand (4 von 4 richtig); bei unklaren Faellen nimmt die Zwei-Klick-Regel das zweite Foto geometrisch (groesste Auseinanderlage der zwei Projektionen
relativ zur Bilddiagonale). Hier uebernommen/angepasst (eigenes Repo), Kameramodell wie anschlussdach_mass.projektion (verzeichnete Originalpixel, k1).

Ablauf der Seite: je Ecke 3-4 Fotoausschnitte (Fotowahl: tools/ecken_peilung.sicht_kandidaten + tools/ecken_fotowahl.auswahl = freie Sicht + groesste Blickspreizung)
ZUERST OHNE Markierung; Umschalter zeigt die nummerierten Kandidaten. Tipp auf die Ecke im Bild -> naechster Kandidat (<= SCHWELLE_PX Originalpixel, sonst "kein
Kandidat"); seine Projektion erscheint zur Kontrolle in allen anderen Ausschnitten. Unklar (zweitbester < UNKLAR_FAKTOR x bester) -> Seite nennt das geometrisch beste zweite
Foto, Paarwahl nach kleinster Summe relativer Fehler. Export als JSON (Ecke, Kandidat, 3D-Punkt, Originalpixel, Foto/Kamera-Pruefsumme, Zeitstempel aus dem Browser);
Rueckweg: tools/ecken_wahl_lesen.py. Baut NICHTS am Modell, aendert keine Kettenstufe (kein Einbau in die Anschlussdach-Stufe).

Eingabe Kandidaten: Peilungs-JSON (n_*.json: punkt + alternativen[{n, punkt}], Name per --ecke) oder {"ecken": {NAME: {"kandidaten": [{"punkt": [x,y,z], "stimmen": n}]}}}.
Seit 14.12. (Lesbarkeit): Beschreibung je Ecke gross oben (tools/ecken_beschreibung.json), Uebersichtsbild mit gelbem Kreis, Ausschnitte mit Umgebung (>= 320 px), Vegetations-/Strukturfilter
der Fotowahl auch ohne STL (foto_taugt), Taste "Foto taugt nicht" (Export: verworfen_fotos). Doku Doku/projekt/pipeline/ecken_klickseite_1214/README.md.
Aufruf: tools/py tools/ecken_klickseite.py --kandidaten n_R08.json --ecke R --objekt <objekt.json> [--protokoll DIR] [--fotos DIR] [--fotoliste a,b,c] [--n 4]
        [--stl modell.stl] [--kamera_bezug kurz_...] [--selbsttest klicks.json] --aus <seite.html>
rc 0 Seite geschrieben, 2 Eingabefehler (zu wenig Fotos/Kandidaten).
Verwandt: tools/ecken_peilung.py, tools/ecken_fotowahl.py, tools/ecken_wahl_lesen.py, tools/ecken_beschreibung.json, tools/test_ecken_klickseite.py, tools/test_ecken_lesbar.py, tools/test_ecken_fotowahl_pose.py, Doku/projekt/pipeline/ecken_klickseite_1214/README.md"""
import sys, os, json, math, base64, hashlib, glob, argparse
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

SCHWELLE_PX = 25.0     # Originalpixel: Klick -> Kandidat nur wenn <= 25 px; Beleg Codex 6,46 px (richtig) / 144 px (falsch) Median, Arbeitswert (Register)
UNKLAR_FAKTOR = 2.0    # zweitbester Abstand < 2 x bester = unklar -> zweites Foto (Codex-Einzelklicks: Verhaeltnis 2,5 bis 30 = klar). Arbeitswert (Register)
AUSSCHNITT_MAX = 560   # px laengste Seite eines eingebetteten Ausschnitts (Auftrag: < 600 px)
SEITE_MAX_BYTES = 1_900_000   # Auftrag: < 2 MB je Seite; sonst Qualitaet/Groesse reduzieren
EXPORT_FORMAT = "ecken_wahl_v1"
HALB_MIN_PX = 160      # Originalpixel: Mindest-Halbbreite des Ausschnitts (Umgebung der Ecke sichtbar); Arbeitswert (Register)
GRUEN_MAX = 0.05       # Gruenanteil (HSV H 25-85 gelbgruen bis gruen, S>=90, V>=50) des Ausschnitts, darueber = Laub/Vegetation, Foto wird nicht gewaehlt; Arbeitswert (Register)
STRUKTUR_MIN = 20.0    # Laplace-Varianz (Grau, Ausschnitt auf <= 400 px) darunter = fast ohne Struktur (reiner Putz/Himmel), Foto wird nicht gewaehlt; Arbeitswert (Register)
FORTSCHRITT_JE = 50    # Fortschrittszeile je so vielen Kameras (Auftrag 15.12.2026; nur Ausgabe, keine Messschwelle)
FILTER_MAX = 300       # so viele freie Fotos (staerkste Abbildung zuerst) werden auf Vegetation/Struktur/Relevanz geprueft = praktisch alle (Ecke B: 101 frei; 14.12.: vorher 80 schnitt 21 ab); Laufzeit ~0,06 s je Foto; Arbeitswert (Register)
UEBERSICHT_MAX = 880   # px laengste Seite des Uebersichtsbilds (Auftrag: < 900 px)
UEBERSICHT_RADIUS_M = 6.0   # ANNAHME: Torgroesse, die im Uebersichtsfoto ganz im Bild sein soll (m)
BESCHREIBUNG = os.path.join(HIER, "ecken_beschreibung.json")
FREI_MIN_FOTOS = 2         # freier Punkt: mindestens so viele verschiedene Fotos (Posen) mit je einem Tipp
FREI_MIN_WINKEL_GRAD = 5.0  # freier Punkt: groesster Winkel zwischen zwei Strahlen mindestens so gross, sonst Tiefe nicht bestimmt (paralleler Strahl); Arbeitswert (Register)


# ---------- Geometrie (identisch in der Seite, JS-Spiegel unten) ----------
def projiziere(K, X):
    """Weltpunkte (N,3) -> verzeichnete Originalpixel (N,2) (k1 wie anschlussdach_mass.projektion)."""
    X = np.atleast_2d(np.asarray(X, float)); R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; p = X @ R.T + np.array(K["t"], float)
    z = np.maximum(p[:, 2], 1e-6); x, y = p[:, 0] / z, p[:, 1] / z; f_ = 1 + float(K.get("k1") or 0.0) * (x * x + y * y)
    return np.stack([K["f_px"] * x * f_ + K["cx"], K["f_px"] * y * f_ + K["cy"]], 1)


def naechster(px, uv, schwelle=None):
    """Klickpixel -> (Index des naechsten Kandidaten oder None wenn > Schwelle, Abstaende je Kandidat)."""
    schwelle = SCHWELLE_PX if schwelle is None else schwelle
    ab = np.linalg.norm(np.asarray(uv, float) - np.asarray(px, float), axis=1); i = int(ab.argmin())
    return (i if ab[i] <= schwelle else None), ab


def ist_unklar(ab):
    s = np.sort(np.asarray(ab, float))
    return bool(len(s) > 1 and s[1] < UNKLAR_FAKTOR * s[0])


def zweites_foto(UV, diag, i, erste, zweite):
    """Codex-Zweiklickregel: unter den uebrigen Fotos das mit der groessten Auseinanderlage der Projektionen der zwei naechsten Kandidaten relativ zur Bilddiagonale."""
    UV = np.asarray(UV, float); tr = np.linalg.norm(UV[:, erste] - UV[:, zweite], axis=1) / np.asarray(diag, float); tr[i] = -1
    return int(tr.argmax())


def paarwahl(UV, diag, klicks):
    """klicks [(fotoindex, (u,v))] -> Kandidat (0-basiert) mit kleinster Summe relativer Fehler (Fehler / Diagonale); None wenn ein Klick > SCHWELLE_PX vom Sieger."""
    UV = np.asarray(UV, float); rel = 0; roh = []
    for fi, px in klicks:
        e = np.linalg.norm(UV[fi] - np.asarray(px, float), axis=1); roh.append(e); rel = rel + e / diag[fi]
    s = int(np.argmin(rel))
    return s if all(e[s] <= SCHWELLE_PX for e in roh) else None


def strahl(K, px):
    """Klickpixel (verzeichnete Originalpixel, k1 wie projiziere) -> (Kamerazentrum C, Einheitsrichtung d) in Weltkoordinaten."""
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; xd = (float(px[0]) - K["cx"]) / K["f_px"]; yd = (float(px[1]) - K["cy"]) / K["f_px"]; k1 = float(K.get("k1") or 0.0); x, y = xd, yd
    for _ in range(25): f_ = 1 + k1 * (x * x + y * y); x, y = xd / f_, yd / f_
    d = R.T @ np.array([x, y, 1.0]); return -R.T @ np.array(K["t"], float), d / np.linalg.norm(d)


def triangulieren(Ks, pxs, namen=None, tor_m=None):
    """Freier Punkt (Klickseite, 14.12.2026): Strahlen-Triangulation (kleinste Quadrate, Punkt mit kleinster Summe der Quadrat-Abstaende zu allen Strahlen) aus je einem Tipp je Foto.
    Ks Kameras, pxs Klickpixel, namen (optional) Fotonamen (sonst zaehlt gleiche Pose = gleiches Foto). Gleiches Foto mehrfach zaehlt einmal (letzter Tipp).
    Tor: >= FREI_MIN_FOTOS verschiedene Fotos, groesster Strahlwinkel >= FREI_MIN_WINKEL_GRAD, Punkt vor allen Kameras, groesste Reprojektion in m (px * Entfernung / f_px, tools/tor_meter)
    <= tor_m (Standard tor_meter.METER_TOR) -> ok; sonst ok False mit grund (unklar), nie still. -> dict(ok, grund, punkt, n_fotos, winkel_grad, strahlabstand_m, reproj_px, reproj_m)."""
    import tor_meter as TM
    tor_m = TM.METER_TOR if tor_m is None else tor_m; frei = {}
    for i, (K, px) in enumerate(zip(Ks, pxs)): frei[(namen[i] if namen else tuple(np.round(K["rvec"] + K["t"], 6)))] = (K, px)
    Ks_, pxs_ = [v[0] for v in frei.values()], [v[1] for v in frei.values()]; n = len(Ks_)
    leer = dict(ok=False, punkt=None, n_fotos=n, winkel_grad=None, strahlabstand_m=[], reproj_px=[], reproj_m=[])
    if n < FREI_MIN_FOTOS: return dict(leer, grund=f"nur {n} Foto(s) mit Tipp, mindestens {FREI_MIN_FOTOS} verschiedene Fotos noetig")
    S = [strahl(K, p) for K, p in zip(Ks_, pxs_)]; w = max(math.degrees(math.acos(float(np.clip(S[i][1] @ S[j][1], -1, 1)))) for i in range(n) for j in range(i + 1, n))
    if w < FREI_MIN_WINKEL_GRAD: return dict(leer, winkel_grad=round(w, 3), grund=f"Strahlwinkel {w:.2f} Grad < {FREI_MIN_WINKEL_GRAD} Grad (paralleler Strahl, Tiefe nicht bestimmt)")
    A = np.zeros((3, 3)); b = np.zeros(3)
    for C, d in S: M = np.eye(3) - np.outer(d, d); A += M; b += M @ C
    X = np.linalg.solve(A, b); sa = [float(np.linalg.norm((np.eye(3) - np.outer(d, d)) @ (X - C))) for C, d in S]
    tiefe = [float(d @ (X - C)) for C, d in S]
    if min(tiefe) <= 0.0: return dict(leer, winkel_grad=round(w, 3), grund=f"Punkt liegt hinter einer Kamera (Tiefe {min(tiefe):.2f} m): Strahlen schneiden sich nur rueckwaerts")
    rp = [float(np.linalg.norm(projiziere(K, X)[0] - np.asarray(p, float))) for K, p in zip(Ks_, pxs_)]; rm = [TM.meter_je_foto(K, X, r)[0] for K, r in zip(Ks_, rp)]
    ok = max(rm) <= tor_m
    return dict(ok=ok, grund="" if ok else f"Reprojektion {max(rm):.3f} m > {tor_m} m (Tipps widersprechen sich)", punkt=[float(x) for x in X], n_fotos=n, winkel_grad=round(w, 3),
                strahlabstand_m=[round(x, 5) for x in sa], reproj_px=[round(x, 3) for x in rp], reproj_m=[round(x, 5) for x in rm])


def ausschnitt_aus_orig(f, u, v):
    s = f["w_aus"] / f["w"]; return (u - f["x0"]) * s, (v - f["y0"]) * s


def orig_aus_ausschnitt(f, a, b):
    s = f["w_aus"] / f["w"]; return f["x0"] + a / s, f["y0"] + b / s


# ---------- Eingabe ----------
def kandidaten_lesen(pfad, ecke=None):
    """-> {ecke: {kandidaten: [{punkt, stimmen}]}}; Peilungsformat: Hauptpunkt (n_fotos) zuerst, dann alternativen in Dateireihenfolge (Codex-Nummerierung)."""
    d = json.load(open(pfad))
    if "punkt" in d:
        name = ecke or os.path.splitext(os.path.basename(pfad))[0]
        k = [dict(punkt=[float(x) for x in d["punkt"]], stimmen=int(d.get("n_fotos") or 0))] + [dict(punkt=[float(x) for x in a["punkt"]], stimmen=int(a.get("n") or 0)) for a in d.get("alternativen") or []]
        return {name: dict(kandidaten=k)}
    out = {n: dict(kandidaten=[dict(punkt=[float(x) for x in c["punkt"]], stimmen=int(c.get("stimmen") or 0)) for c in e["kandidaten"]]) for n, e in d["ecken"].items()}
    return {n: e for n, e in out.items() if not ecke or n == ecke}


def _sha(pfad):
    return hashlib.sha256(open(pfad, "rb").read()).hexdigest()


def relevanz_zeile(rel_weg):
    """Sichtbare Kopfzeile: 'Relevanzfilter: N verworfen (k x Grund; ...)' + Namen (nie still, auch bei 0)."""
    if not rel_weg: return "Relevanzfilter: 0 verworfen"
    g = {}
    for w in rel_weg: g.setdefault(w["grund"].split(" (")[0], []).append(w["name"])
    return f"Relevanzfilter: {len(rel_weg)} verworfen (" + "; ".join(f"{len(v)} x {k}" for k, v in g.items()) + "): " + ", ".join(w["name"][:28] for w in rel_weg[:6]) + (" ..." if len(rel_weg) > 6 else "")


def fotos_aus_namen(protokoll, fd, namen):
    out = []
    for n in namen:
        kf = os.path.join(protokoll, f"K-{n}.json"); K = json.load(open(kf))["kamera"]
        p = K.get("bild_datei") if K.get("bild_datei") and os.path.exists(K["bild_datei"]) else (sorted(glob.glob(os.path.join(fd, glob.escape(n) + ".*"))) or [None])[0]
        if not p: raise FileNotFoundError(f"Foto zu {n} nicht gefunden")
        out.append(dict(name=n, K=K, pfad=p, kamera_sha256=_sha(kf)))
    return out


def sicht_zeile(mit_stl, z):
    """Sichtbare Zeile zur Verdeckungspruefung der Fotowahl (14.12.2026, Ecke B): ohne STL ist 'frei' nur 'im Bild' - das muss in Log und Seitenkopf stehen (nie still)."""
    if not mit_stl: return f"Sichtpruefung AUS (kein --stl): 'frei' = nur 'im Bild' ({z.get('im_bild')}), Verdeckung durch Turm/Galerie wird NICHT erkannt"
    return f"Sichtpruefung AN: im Bild {z.get('im_bild')}, frei {z.get('frei')}, verdeckt {z.get('verdeckt')}, streifend {z.get('streifend')}"


def stl_finden(objekt):
    """STL des Kamerastands aus dem Verweis `stl` in objekt.json (relativ zum Repo-Stamm = zwei Ordner ueber objekt.json; absolut erlaubt). -> Pfad oder None (nie raten, nie hartkodiert)."""
    od = os.path.dirname(os.path.abspath(objekt)); rel = (json.load(open(objekt)) or {}).get("stl")
    if not rel: return None
    p = rel if os.path.isabs(rel) else os.path.join(os.path.dirname(os.path.dirname(od)), rel)
    return p if os.path.isfile(p) else None


def sicht_hinweis(stl):
    """Roter Seitenkopf-Hinweis, wenn die Sichtpruefung fehlt (14.12.2026): leer mit STL."""
    return "" if stl else "Sichtpruefung AUS: kein Modell (STL) gefunden/angegeben - Fotos, vor denen Turm/Galerie die Ecke verdeckt, werden NICHT ausgeschlossen. Seite nur mit Vorsicht benutzen."


def sichtfotos_je_ecke(objekt, punkte, n=5, stl=None, protokoll=None, fotos_dir=None, log=print):
    """Freie Sicht + groesste Blickspreizung (tools/ecken_peilung.sicht_kandidaten, tools/ecken_fotowahl.auswahl) fuer die Kandidatengruppe; OHNE STL zusaetzlich Vegetations-/Strukturfilter
    am Ausschnitt (foto_taugt). -> (Fotos, info dict(trichter, verworfen_filter, uebersicht))."""
    import ecken_peilung as EP, ecken_fotowahl as EF, ecken_kantenpruefung as KP, ecken_aufloesung as AU
    od =os.path.dirname(os.path.abspath(objekt)); obj = json.load(open(objekt)); fd = fotos_dir or os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    P = np.array(punkte, float); X = P.mean(0); radius = float(np.linalg.norm(P - X, axis=1).max()) + 0.3; mp = protokoll or os.path.join(od, "messprotokoll")
    modell = None; import time as _t; t0 = _t.time(); zeit = {}
    if stl:
        import fotokanten_tor as FK, trimesh
        m_ = FK.stl_laden(stl, 87 / 1000.0); modell = trimesh.Trimesh(m_.vertices, m_.faces, process=True); modell.merge_vertices()
    zeit["modell_laden"] = _t.time() - t0; t0 = _t.time()
    kand, z = EP.sicht_kandidaten(od, fd, X, radius, mp, radius, verdeckung=bool(stl), modell=modell, log=lambda *a: None)
    zeit["sicht_kandidaten"] = _t.time() - t0; t0 = _t.time(); log(f"KLICKSEITE Fortschritt: {len(kand)} Kameras sehen das Fenster ({zeit['sicht_kandidaten']:.1f} s)")
    kand, weg_pose = EF.pose_filter(kand)      # Posenguete/Herkunft zuerst (billig, K-Datei), dann Ausschnittsfilter; Verluste stehen im Seitenkopf
    ok_k, weg, rel_weg, rang, zurueck, aufl_weg = [], [], [], [], [], []
    liste = sorted(kand, key=lambda c: -c[0])[:FILTER_MAX]
    for ki, c in enumerate(liste):   # Filter am Ausschnitt (auch mit STL: Laub/Putz verdeckt nicht im Modell)
        if ki and ki % FORTSCHRITT_JE == 0: log(f"KLICKSEITE Fortschritt Filter: {ki}/{len(liste)} Kameras, {_t.time() - t0:.0f} s")
        uv = projiziere(c[5], P); crop, (x0, y0, _, _), _, sf = ausschnitt_bild(c[5], c[6], uv); ok, grund, m = foto_taugt(crop)
        if not ok: weg.append((c[4], grund, round(m["gruen"], 3), round(m["struktur"], 1))); continue
        rm = KP.relevanz_mass(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), [((u - x0) * sf, (v - y0) * sf) for u, v in uv], sf); ok, grund = KP.relevanz_urteil(rm)
        if not ok: rel_weg.append(dict(name=c[4], grund=grund, hell=round(rm["hell"]), spreizung=round(rm["spreizung"]), staerke=round(rm["staerke_mittel"], 1), zweit=round(rm["zweit_mittel"], 1))); continue
        b = AU.bewerte(c[5], P, crop)                                # Aufloesung (px je Torbreite) + Geaest/Rauschen (14.12.2026): nicht aufloesbar/Geaest -> nur eingeklappt, Rangabzug bei dichtem Ausschnitt
        if not b["ok"]: zurueck.append((c, rm["rang"] * b["faktor"], b["grund"])); aufl_weg.append(dict(name=c[4], art=b["art"], grund=b["grund"], tor_px=round(b["aufl"]["tor_px"], 1), dichte=round(b["rausch"]["dichte"], 3))); continue
        ok_k.append(c); rang.append((c, rm["rang"] * b["faktor"]))
    zeit["filter"] = _t.time() - t0; t0 = _t.time(); sicht = None
    if modell is not None and (rang or zurueck):                     # Sichtpruefung VOR dem Lagebeleg, unabhaengig von der Vorauswahl nochmals je Foto (Toleranz = Kandidatenkreis wie sicht_kandidaten)
        cs = [c for c, _ in rang] + [c for c, _, _ in zurueck]; g = EP.sicht_frei(EP.ray_modell(modell), [c[3] for c in cs], X, EP.flaechennormale(modell, X), radius); sicht = {c[4]: gg for c, gg in zip(cs, g)}
        zurueck = [x for x in zurueck if not sicht.get(x[0][4], "")]  # verdeckte/streifende nie, auch nicht eingeklappt
    zeit["sicht_frei"] = _t.time() - t0; t0 = _t.time(); nl = [0]
    def _lage(c):
        nl[0] += 1; r = lagebeleg(c[5], c[6], P)
        if nl[0] % FORTSCHRITT_JE == 0: log(f"KLICKSEITE Fortschritt Lagebeleg: {nl[0]} Kameras, {_t.time() - t0:.0f} s")
        return r
    E = EF.auswahl_lage(rang, _lage, X, n, sicht=sicht, zurueck=zurueck); zeit["lagebeleg"] = _t.time() - t0; zeit["lagebeleg_n"] = nl[0]   # Pool = alle freien Fotos nach Relevanz (gestaffelt), nur MIT Lagebeleg in die Hauptliste, Rest eingeklappt/Notfall
    wahl, sp = E["wahl"], E["spreizung"]
    zeile = relevanz_zeile(rel_weg)
    z.update(sicht_geprueft=bool(stl), pose=len(weg_pose), vegetation=sum(1 for w in weg if w[1] == "Vegetation"), ohne_struktur=sum(1 for w in weg if w[1] == "ohne Struktur"), relevanz_verworfen=len(rel_weg), aufloesung_zurueck=len(aufl_weg), nach_filter=len(ok_k), gewaehlt=len(wahl), lage_geprueft=E["n_geprueft"], lage_belegt=E["n_belegt"], lage_unbelegt=E["n_unbelegt"], weitere=len(E["weitere"]))
    log("KLICKSEITE Zeit je Stufe: " + ", ".join(f"{k} {v:.1f} s" if isinstance(v, float) else f"{k} {v}" for k, v in zeit.items()) + (f", Lagebeleg je Kamera {zeit['lagebeleg'] / nl[0]:.2f} s" if nl[0] else ""))
    log(sicht_zeile(bool(stl), z)); log(f"KLICKSEITE Fotowahl: im Bild {z['im_bild']}, frei {z['frei']}, {EF.filter_zeile(weg_pose)}, Vegetation verworfen {z['vegetation']}, ohne Struktur verworfen {z['ohne_struktur']}, {zeile} -> {z['nach_filter']} brauchbar -> {E['zeile']}, Blickspreizung {sp} Grad" + (f" | {E['hinweis']}" if E["hinweis"] else ""))
    fotos = [dict(name=c[4], K=c[5], pfad=c[6], kamera_sha256=_sha(os.path.join(mp, f"K-{c[4]}.json"))) for c in wahl]
    fotos += [dict(name=c[4], K=c[5], pfad=c[6], kamera_sha256=_sha(os.path.join(mp, f"K-{c[4]}.json")), weitere=True) for c in E["weitere"]]
    hm = None
    if fotos:
        c0 = (wahl or E["weitere"])[0]; uv0 = projiziere(c0[5], P); x0, y0, x1, y1 = fenster(uv0, *(c0[5].get("bild") or [2 * c0[5]["cx"], 2 * c0[5]["cy"]])[:2]); hm = (x1 - x0) / 2.0 * _tiefe(c0[5], X) / c0[5]["f_px"]
    return fotos, dict(zeit=zeit, trichter=z, verworfen_filter=weg, verworfen_pose=[dict(name=n, grund=g, herkunft=h, werte=w) for n, g, h, w in weg_pose], filter_zeile=sicht_zeile(bool(stl), z) + " | " + EF.filter_zeile(weg_pose) + " | " + zeile, verworfen_relevanz=rel_weg, verworfen_aufloesung=aufl_weg, uebersicht=None, fenster_m=hm, lagen=E["lagen"], notfall=E["notfall"], hinweis=E["hinweis"], lage_zeile=E["zeile"], sicht_hinweis=sicht_hinweis(stl))


# ---------- Ausschnittsfenster, Filter, Beschreibung, Uebersicht ----------
def fenster(uv, WK, HK):
    """Ausschnittsfenster (x0, y0, x1, y1) in Kamera-Originalpixeln um die Kandidaten: Halbbreite >= HALB_MIN_PX (Umgebung); am Bildrand wird verschoben statt beschnitten."""
    uv = np.asarray(uv, float); lo, hi = uv.min(0), uv.max(0); mitte = (lo + hi) / 2
    halb = min(max(max(hi - lo) / 2 * 1.5 + 80, HALB_MIN_PX), WK / 2.0, HK / 2.0)
    x0 = min(max(0.0, mitte[0] - halb), WK - 2 * halb); y0 = min(max(0.0, mitte[1] - halb), HK - 2 * halb)
    return x0, y0, x0 + 2 * halb, y0 + 2 * halb


def ausschnitt_masse(bgr):
    """Gruenanteil (0..1, HSV) und Struktur (Laplace-Varianz auf <= 400 px) eines Ausschnitts."""
    if bgr is None or bgr.size == 0: return dict(gruen=0.0, struktur=0.0)
    s = 400.0 / max(bgr.shape[:2]); k = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else bgr
    h = cv2.cvtColor(k, cv2.COLOR_BGR2HSV); g = (h[..., 0] >= 25) & (h[..., 0] <= 85) & (h[..., 1] >= 90) & (h[..., 2] >= 50)
    return dict(gruen=float(g.mean()), struktur=float(cv2.Laplacian(cv2.cvtColor(k, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()))


def foto_taugt(bgr):
    """Verdeckungs-/Strukturfilter OHNE STL -> (ok, Grund oder '', Masse)."""
    m = ausschnitt_masse(bgr)
    if m["gruen"] > GRUEN_MAX: return False, "Vegetation", m
    if m["struktur"] < STRUKTUR_MIN: return False, "ohne Struktur", m
    return True, "", m


def ausschnitt_bild(K, pfad, uv):
    """Originalausschnitt (BGR), Fenster, Gesamtbild, Skala (Bildpixel je Kamerapixel) zu Kamera K, Foto pfad, Kandidatenpixeln uv."""
    im = cv2.imread(pfad)
    if im is None: raise FileNotFoundError(pfad)
    WK, HK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]; sf = im.shape[1] / float(WK); x0, y0, x1, y1 = fenster(uv, WK, HK)
    return im[int(y0 * sf):int(math.ceil(y1 * sf)), int(x0 * sf):int(math.ceil(x1 * sf))], (x0, y0, x1, y1), im, sf


def beschreibung_lesen(name, pfad=None):
    """Satz + Kurzbezeichnung + Schema (SVG der Ecken-Art) + Beispiel (Bild eingebettet oder Hinweis) der Ecke aus tools/ecken_beschreibung.json;
    fehlt Eintrag, Schema oder Beispielangabe -> ValueError (keine Seite ohne Beschreibung/Schema, Plan G1 14.12.)."""
    pfad = pfad or BESCHREIBUNG; J = json.load(open(pfad, encoding="utf-8")); d = J.get("ecken", {})
    if name not in d or not d[name].get("satz"): raise ValueError(f"Ecke {name}: keine Beschreibung in tools/ecken_beschreibung.json")
    e = d[name]; art = e.get("art"); sch = (J.get("schemata") or {}).get(e.get("schema"))
    if not art or not sch: raise ValueError(f"Ecke {name}: Ecken-Art/Schema fehlt in tools/ecken_beschreibung.json (Felder art, schema, Abschnitt schemata)")
    bs = e.get("beispiel") or {}
    if bs.get("bild"):
        bp = os.path.join(os.path.dirname(os.path.abspath(pfad)), bs["bild"])
        if not os.path.exists(bp): raise ValueError(f"Ecke {name}: Beispielbild {bs['bild']} fehlt")
        bsp = dict(art=bs.get("art", art), ecke=bs.get("ecke"), b64=base64.b64encode(open(bp, "rb").read()).decode(), hinweis="")
    elif bs.get("hinweis"): bsp = dict(art=bs.get("art", art), ecke=None, b64="", hinweis=bs["hinweis"])
    else: raise ValueError(f"Ecke {name}: beispiel (bild oder hinweis) fehlt in tools/ecken_beschreibung.json")
    return dict(kurz=e.get("kurz", name), satz=e["satz"], art=art, schema_svg=sch, beispiel=bsp)


def _tiefe(K, X):
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; return float((R @ np.asarray(X, float) + np.array(K["t"], float))[2])


def lagebeleg(K, pfad, kandpunkte):
    """Lagebeleg EINES Fotos (14.12.2026, Klasse 'Uebersichtsfoto mit falscher Pose'): liegt in diesem Foto ein Kantenschnitt (zwei Linien, tools/ecken_linienschnitt) so nah an der Projektion
    EINES der Kandidaten, wie das Meter-Tor (tor_meter.METER_TOR) in Pixeln dieses Fotos erlaubt? Ein Foto mit grober/falscher Pose projiziert die Ecke auf glatte Wand (L6: 113428, ~600 px daneben).
    -> dict(ok, abstand_px, tol_px, grund). Nie still: Foto nicht lesbar / keine Kanten -> ok False mit Grund."""
    import ecken_linienschnitt as LS, tor_meter as TM
    P = np.atleast_2d(np.asarray(kandpunkte, float)); X = P.mean(0); rmax = float(np.linalg.norm(P - X, axis=1).max()) + 0.3; z = _tiefe(K, X)
    leer = dict(ok=False, abstand_px=None, tol_px=None, grund="")
    if z < 0.5: return dict(leer, grund="Punkt hinter der Kamera")
    tol = float(K["f_px"] * TM.METER_TOR / z); leer["tol_px"] = round(tol, 1)
    g = cv2.imread(pfad, cv2.IMREAD_GRAYSCALE)
    if g is None: return dict(leer, grund="Foto nicht lesbar")
    WK, HK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]
    if g.shape[1] != int(WK): g = cv2.resize(g, (int(WK), int(HK)), interpolation=cv2.INTER_AREA)      # verkleinertes Foto auf Kamerapixel (wie ausschnitt_bild: sf)
    w = LS.fenster_px(K, X, rmax)
    if w is None: return dict(leer, grund="Fenster zu klein/ausserhalb")
    segs, rp = LS.segmente_im_fenster(g, K, X, rmax)
    if len(segs) < 2: return dict(leer, grund=f"nur {len(segs)} Kante(n) am Kandidaten")
    kand = LS.schnittpunkte(segs, np.array(w[:2]), rp)
    if not kand: return dict(leer, grund="kein Kantenschnitt am Kandidaten")
    c = np.array([k["uv"] for k in kand]); d = float(np.linalg.norm(c[:, None, :] - projiziere(K, P)[None], axis=2).min())
    return dict(ok=d <= tol, abstand_px=round(d, 1), tol_px=round(tol, 1), grund="" if d <= tol else f"naechster Kantenschnitt {d:.0f} px vom Kandidaten (erlaubt {tol:.0f} px)")


def uebersicht_fuer_seite(fotos, kandpunkte, lagen=None, zeige=None):
    """Uebersicht (Klickseite) nur aus den FOTOS DER SEITE (14.12.2026: bei --fotoliste kam sie vorher aus einer anderen Wahl) und mit Lagebeleg je Foto.
    -> (uebersicht dict oder None, {name: lagebeleg}). Rahmenhalbbreite = Ausschnittsfenster des ersten Seitenfotos in Metern."""
    if not fotos: return None, {}
    P = np.asarray(kandpunkte, float); X = P.mean(0); K0 = fotos[0]["K"]; uv0 = projiziere(K0, P); x0, y0, x1, y1 = fenster(uv0, *(K0.get("bild") or [2 * K0["cx"], 2 * K0["cy"]])[:2])
    hm = (x1 - x0) / 2.0 * _tiefe(K0, X) / K0["f_px"]; lagen = {f["name"]: (lagen or {}).get(f["name"]) or lagebeleg(f["K"], f["pfad"], P) for f in fotos}
    u = uebersicht_bauen(fotos_als_kand(fotos, X), X, P, hm, lage_pruefen=True, lagen=lagen, zeige=zeige)
    return u, lagen


def fotos_als_kand(fotos, X):
    """Seitenfotos [{name, K, pfad}] -> Kandidatentupel (rp, az, el, C, name, K, pfad) fuer uebersicht_bauen (rp = Abbildung des Radius 1 m in px)."""
    return [(float(f["K"]["f_px"]) / max(_tiefe(f["K"], X), 1e-6), 0.0, 0.0, None, f["name"], f["K"], f["pfad"]) for f in fotos]


def zeichne_ziel(bild, K, ziel, x0, y0, skala, dicke=1.0):
    """Gesuchte Stelle einzeichnen (15.12.2026, Klasse 'Kreis auf Fleckmitte statt auf Ecke'): Modellkanten (ziel['kanten'], Weltpunkte) als dicke Magenta-Linie mit
    schwarzem Rand, gelber Pfeil mit schwarzem Rand von aussen auf ziel['punkt']. Koordinaten: Bildpixel = (Originalpixel - (x0, y0)) * skala. -> Pfeilspitze (Bildpixel)."""
    def bpx(P):
        uv = projiziere(K, np.atleast_2d(P)); return np.stack([(uv[:, 0] - x0) * skala, (uv[:, 1] - y0) * skala], 1)
    sp = bpx(ziel["punkt"])[0]; ri = np.zeros(2); h, w = bild.shape[:2]; d1, d2 = max(3, int(9 * dicke)), max(2, int(5 * dicke))
    for a, b in ziel.get("kanten") or []:
        P = np.linspace(np.asarray(a, float), np.asarray(b, float), 12); q = bpx(P).round().astype(np.int32)
        cv2.polylines(bild, [q], False, (0, 0, 0), d1, cv2.LINE_AA); cv2.polylines(bild, [q], False, (255, 0, 255), d2, cv2.LINE_AA)
        v = q[-1] - q[0]; ri += v / (np.linalg.norm(v) + 1e-9)
    d = -ri if np.linalg.norm(ri) > 0.3 else np.array([-1.0, -1.0])                # Pfeil kommt von der Seite, auf der KEINE Kante liegt (von aussen)
    d = d / np.linalg.norm(d); L = 0.28 * max(80, min(w, h)); sw = sp + d * L
    for _ in range(4):                                                              # Pfeilende im Bild halten
        if 8 <= sw[0] <= w - 8 and 8 <= sw[1] <= h - 8: break
        d = np.array([-d[1], d[0]]); sw = sp + d * L
    p0, p1 = (int(sw[0]), int(sw[1])), (int(sp[0]), int(sp[1]))
    cv2.arrowedLine(bild, p0, p1, (0, 0, 0), max(4, int(11 * dicke)), cv2.LINE_AA, tipLength=0.3); cv2.arrowedLine(bild, p0, p1, (0, 255, 255), max(2, int(6 * dicke)), cv2.LINE_AA, tipLength=0.3)
    return [float(sp[0]), float(sp[1])]


def uebersicht_bauen(kand, X, kandpunkte, fenster_m, radius_m=None, lage_pruefen=False, lagen=None, zeige=None):
    """Uebersichtsbild: aus den Kandidaten (rp, az, el, C, name, K, pfad) das Foto, auf dem ein Kreis vom Radius radius_m um X ganz im Bild liegt und am groessten abgebildet ist
    (sonst groesste Abbildung); Zielpunkt = gelber Kreis (Mittelpunkt der Kandidaten), Ausschnittsrahmen = gelbes Rechteck (Halbbreite fenster_m).
    lage_pruefen: nur Fotos MIT Lagebeleg (lagebeleg) kommen in Frage (Reihenfolge wie oben); ohne Beleg-Foto -> bestes Foto mit lage.ok False (Seite warnt). lagen: bereits berechnete {name: lagebeleg}.
    -> dict(b64, w, h, foto, kreis_px, rahmen_px, lage {ok, abstand_px, tol_px, grund} | None, lage_geprueft, lage_belegt) oder None."""
    radius_m = radius_m or UEBERSICHT_RADIUS_M; liste = []
    for c in kand:
        K = c[5]; WK, HK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]; z = _tiefe(K, X)
        if z < 0.5: continue
        u, v = projiziere(K, X)[0]; pp = K["f_px"] * radius_m / z
        voll = (u - pp >= 0 and u + pp <= WK and v - pp >= 0 and v + pp <= HK)
        liste.append(((voll, pp if voll else c[0]), c))
    if not liste: return None
    liste.sort(key=lambda t: t[0], reverse=True); lagen = dict(lagen or {}); best = None; n_ok = 0
    if lage_pruefen:
        for _, c in liste:
            if c[4] not in lagen: lagen[c[4]] = lagebeleg(c[5], c[6], kandpunkte)
        n_ok = sum(1 for _, c in liste if lagen[c[4]]["ok"])
        best = next((c for _, c in liste if lagen[c[4]]["ok"]), None)
    c = best or liste[0][1]; K, pfad = c[5], c[6]; im = cv2.imread(pfad)
    if im is None: return None
    WK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[0]; sf = im.shape[1] / float(WK); z = _tiefe(K, X)
    pm = projiziere(K, np.asarray(kandpunkte, float).mean(0))[0]; hp = K["f_px"] * fenster_m / z
    s = min(1.0, UEBERSICHT_MAX / float(max(im.shape[:2]))); k = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im; f2 = sf * s
    cv2.rectangle(k, (int((pm[0] - hp) * f2), int((pm[1] - hp) * f2)), (int((pm[0] + hp) * f2), int((pm[1] + hp) * f2)), (0, 255, 255), 2)
    if zeige: zeichne_ziel(k, K, zeige, 0.0, 0.0, f2, dicke=0.6)        # Modellkante + Pfeil auf die gesuchte Stelle statt Kreis auf der Kandidatenmitte
    else: cv2.circle(k, (int(pm[0] * f2), int(pm[1] * f2)), 16, (0, 0, 0), 5); cv2.circle(k, (int(pm[0] * f2), int(pm[1] * f2)), 16, (0, 255, 255), 3)
    ok, buf = cv2.imencode(".jpg", k, [cv2.IMWRITE_JPEG_QUALITY, 70])
    return dict(b64=base64.b64encode(buf.tobytes()).decode(), w=k.shape[1], h=k.shape[0], foto=c[4], kreis_px=[float(pm[0]), float(pm[1])], rahmen_px=float(hp),
                lage=lagen.get(c[4]) if lage_pruefen else None, lage_geprueft=len(liste) if lage_pruefen else 0, lage_belegt=n_ok, zeige=bool(zeige))


# ---------- Seite ----------
def _ausschnitt(foto, uv, gross, qualitaet):
    K = foto["K"]; crop, (x0, y0, x1, y1), im, sf = ausschnitt_bild(K, foto["pfad"], uv); WK, HK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]
    w = x1 - x0; h = y1 - y0; s = min(1.0, gross / max(w, h)); w_aus, h_aus = max(1, int(round(w * s))), max(1, int(round(h * s)))
    k = cv2.resize(crop, (w_aus, h_aus), interpolation=cv2.INTER_AREA); ok, buf = cv2.imencode(".jpg", k, [cv2.IMWRITE_JPEG_QUALITY, qualitaet])
    return dict(b64=base64.b64encode(buf.tobytes()).decode(), x0=x0, y0=y0, w=w, h=h, w_aus=w_aus, h_aus=h_aus, masse=ausschnitt_masse(crop)), (float(WK), float(HK))


def daten_bauen(ecken, kamera_bezug, gross, qualitaet):
    import tor_meter as TM
    D = dict(format=EXPORT_FORMAT, kamera_bezug=kamera_bezug, schwelle_px=SCHWELLE_PX, unklar_faktor=UNKLAR_FAKTOR, tor_m=TM.METER_TOR, frei_min_winkel=FREI_MIN_WINKEL_GRAD, frei_min_fotos=FREI_MIN_FOTOS, ecken=[])
    for e in ecken:
        P = np.array([k["punkt"] for k in e["kandidaten"]], float); fl = []
        for f in e["fotos"]:
            uv = projiziere(f["K"], P); a, (W, H) = _ausschnitt(f, uv, gross, qualitaet)
            fl.append(dict(name=f["name"], K=f["K"], R=cv2.Rodrigues(np.array(f["K"]["rvec"], float))[0].tolist(), uv=uv.tolist(), foto_sha256=_sha(f["pfad"]), kamera_sha256=f.get("kamera_sha256", ""), diag=math.hypot(W, H), lage=(e.get("lagen") or {}).get(f["name"]), weitere=bool(f.get("weitere")), **a))
        D["ecken"].append(dict(name=e["name"], beschreibung=e["beschreibung"], uebersicht=e.get("uebersicht"), verworfen_filter=e.get("verworfen_filter") or [], filter_zeile=e.get("filter_zeile") or "", verworfen_pose=e.get("verworfen_pose") or [], verworfen_relevanz=e.get("verworfen_relevanz") or [], notfall=bool(e.get("notfall")), hinweis=e.get("hinweis") or "", sicht_hinweis=e.get("sicht_hinweis") or "", lage_zeile=e.get("lage_zeile") or "",
                               kandidaten=[dict(punkt=k["punkt"], stimmen=k.get("stimmen", 0)) for k in e["kandidaten"]], fotos=fl))
    return D


def seite_bauen(ecken, aus, kamera_bezug="", selbsttest=None, zuerst=None):
    """ecken: [{name, kandidaten:[{punkt, stimmen}], fotos:[{name, K, pfad, kamera_sha256}]}] -> HTML-Datei aus; -> dict(daten, seite_id, bytes).
    zuerst: nur so viele Ecken (Reihenfolge der Liste = Wichtigkeit) offen, der Rest unter 'Weitere Ecken' eingeklappt (15.12.2026, Handy); None = alle offen."""
    for e in ecken:
        if len(e["kandidaten"]) < 2: raise ValueError(f"Ecke {e['name']}: weniger als 2 Kandidaten (nichts zu waehlen)")
        if len(e["fotos"]) < 2: raise ValueError(f"Ecke {e['name']}: weniger als 2 Fotos")
        e.setdefault("beschreibung", None); e["beschreibung"] = e["beschreibung"] or beschreibung_lesen(e["name"])
    gross, q = AUSSCHNITT_MAX, 72
    while True:
        D = daten_bauen(ecken, kamera_bezug, gross, q); roh = json.dumps(D, separators=(",", ":"))
        if len(roh) < SEITE_MAX_BYTES - 20000 or q <= 45: break
        q -= 8; gross = int(gross * 0.9)
    D["seite_id"] = hashlib.sha256(roh.encode()).hexdigest()[:16]; D["zuerst"] = zuerst
    if selbsttest: D["selbsttest"] = selbsttest
    html = SEITE.replace("__DATEN__", json.dumps(D, separators=(",", ":")).replace("</", "<\\/"))
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True); open(aus, "w", encoding="utf-8").write(html)
    return dict(daten=D, seite_id=D["seite_id"], bytes=os.path.getsize(aus))


SEITE = r"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ecken waehlen</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;padding:12px;background:#f4f1ea;color:#222;font-size:18px}
h1{font-size:26px;margin:4px 0}h2{font-size:24px;margin:0 0 6px}
.ecke{background:#fff;border-radius:10px;padding:12px;margin:14px 0;box-shadow:0 1px 4px #0003}
.anl{background:#fff8d6;padding:8px 12px;border-radius:8px}summary{font-size:20px;font-weight:bold;padding:10px 0;cursor:pointer;min-height:44px}.technik{font-size:14px;margin-top:6px}.technik small{font-size:14px}.kennung{font-size:14px;color:#666;font-weight:normal}
button{font-size:20px;padding:14px 18px;margin:6px 6px 6px 0;border-radius:10px;border:2px solid #345;background:#e8eef5;min-height:52px}
button.gross{background:#2d6cdf;color:#fff;border-color:#2d6cdf}
.gitter{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px}
.kachel{border:3px solid #ccc;border-radius:8px;padding:4px;background:#fafafa}.kachel.ziel{border-color:#d22;background:#ffe9e9}
.box{position:relative;line-height:0}.box img,.box canvas{width:100%;height:auto;display:block}.box canvas{position:absolute;left:0;top:0;touch-action:manipulation}
.titel{font-weight:bold;margin:2px 0}.msg{font-size:20px;min-height:30px;margin:6px 0;font-weight:bold}
textarea{width:100%;height:140px;font-family:monospace;font-size:13px}
.besch{background:#fff3b0;border:3px solid #c9a200;border-radius:10px;padding:12px;font-size:22px;font-weight:bold;margin:8px 0}.besch small{display:block;font-size:18px;font-weight:normal;margin-top:6px}
.ueb img{width:100%;max-width:900px;height:auto;display:block;border-radius:8px}.ueb{margin:8px 0}
.schema,.beispiel{margin:8px 0}.beispiel img{width:100%;max-width:380px;height:auto;display:block;border-radius:8px}button.nichterk{background:#eee;border-color:#a44;color:#611}button.nichterk.an{background:#a44;color:#fff}
.kachel.weg{opacity:.45}.kachel.weg .box{display:none}.vwf{background:#fde;border-color:#a44}
#selbsttest{background:#000;color:#0f0;font-size:20px;padding:10px;white-space:pre-wrap}
</style></head><body>
<h1>Ecken waehlen</h1>
<details class="anl" id="anleitung"><summary>Anleitung (antippen zum Aufklappen)</summary>So geht es: 1. Das Bild zuerst ohne Markierung ansehen. 2. Mit dem Finger genau auf die gesuchte Ecke tippen (in einem Foto, das du gut erkennst). 3. Die Seite waehlt den naechsten Punkt und zeigt ihn in allen anderen Fotos in Rot. Stimmt er dort? Wenn nicht: &quot;Neu waehlen&quot;. 4. Erkennst du die Ecke in einem Foto nicht (Laub, Putz, falsche Stelle)? Dann bei diesem Foto die Taste &quot;Foto taugt nicht&quot; druecken - es wird ausgeblendet und im Export vermerkt. 5. Siehst du die Ecke in keinem Foto? Dann bei der Ecke die Taste &quot;Ecke nicht erkennbar&quot; druecken (keine Wahl, wird im Export vermerkt). 6. Am Ende unten &quot;Wahl speichern&quot;.</details>
<div id="ecken"></div>
<div class="ecke"><h2>Wahl speichern</h2>
<button class="gross" id="exp">Wahl speichern (Datei)</button><button id="kop">In die Zwischenablage kopieren</button>
<div class="msg" id="expmsg"></div><textarea id="expta" readonly placeholder="Hier erscheint die Wahl als Text."></textarea></div>
<pre id="selbsttest" style="display:none"></pre>
<script type="application/json" id="daten">__DATEN__</script>
<script>
"use strict";
const D=JSON.parse(document.getElementById('daten').textContent), SCH=D.schwelle_px, UF=D.unklar_faktor, S=[];
function naechster(px,uv){const ab=uv.map(p=>Math.hypot(p[0]-px[0],p[1]-px[1]));let i=0;ab.forEach((a,k)=>{if(a<ab[i])i=k});return [ab[i]<=SCH?i:null,ab]}
function unklar(ab){const s=ab.slice().sort((a,b)=>a-b);return s.length>1&&s[1]<UF*s[0]}
function zweitesFoto(UV,diag,i,e,z,vw){let b=-1,bi=0;UV.forEach((u,f)=>{if(f===i||(vw&&vw[f]))return;const t=Math.hypot(u[e][0]-u[z][0],u[e][1]-u[z][1])/diag[f];if(t>b){b=t;bi=f}});return bi}
function paarwahl(UV,diag,kl){let rel=null,roh=[];kl.forEach(([fi,px])=>{const e=UV[fi].map(p=>Math.hypot(p[0]-px[0],p[1]-px[1]));roh.push(e);rel=rel?rel.map((r,k)=>r+e[k]/diag[fi]):e.map(x=>x/diag[fi])});let s=0;rel.forEach((r,k)=>{if(r<rel[s])s=k});return roh.every(e=>e[s]<=SCH)?s:null}
const sk=f=>f.w_aus/f.w;
function orig(f,a,b){return [f.x0+a/sk(f),f.y0+b/sk(f)]}
function aus(f,u,v){return [(u-f.x0)*sk(f),(v-f.y0)*sk(f)]}
function el(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x!==undefined)e.textContent=x;return e}
function zeichne(ei){const e=D.ecken[ei],st=S[ei];e.fotos.forEach((f,fi)=>{const c=st.cv[fi],g=c.getContext('2d');g.clearRect(0,0,c.width,c.height);
 e.kandidaten.forEach((k,ki)=>{const gew=st.wahl===ki;if(!(st.zeige||gew))return;const [a,b]=aus(f,f.uv[ki][0],f.uv[ki][1]);
  g.lineWidth=gew?5:3;g.strokeStyle=gew?'#e00':'#08f';g.beginPath();g.arc(a,b,gew?16:11,0,7);g.stroke();
  g.font='bold '+(gew?30:26)+'px sans-serif';g.fillStyle=gew?'#e00':'#06c';g.lineWidth=4;g.strokeStyle='#fff';g.strokeText(String(ki+1),a+14,b-12);g.fillText(String(ki+1),a+14,b-12)});
 st.klicks.forEach(k=>{if(k.fi!==fi)return;const [a,b]=aus(f,k.px[0],k.px[1]);g.strokeStyle='#0a0';g.lineWidth=4;g.beginPath();g.moveTo(a-14,b);g.lineTo(a+14,b);g.moveTo(a,b-14);g.lineTo(a,b+14);g.stroke()});
 if(st.frei)freiZeichne(e,f,fi,g,st);
 st.kachel[fi].className='kachel'+(st.ziel===fi?' ziel':'')+(st.verw[fi]?' weg':'');st.vknopf[fi].textContent=st.verw[fi]?'Doch verwenden':'Foto taugt nicht'});
 st.msgEl.textContent=st.msg;st.knopfEl.textContent=st.zeige?'Markierungen verbergen':'Markierungen zeigen';st.nbtn.textContent=st.nichterk?'Doch erkennbar (zuruecknehmen)':'Ecke nicht erkennbar';st.nbtn.className=st.nichterk?'nichterk an':'nichterk';st.fbtn.textContent=st.frei?'Zurueck zur Kandidatenwahl':'Kein Kandidat passt - eigenen Punkt setzen';st.fbtn.className=st.frei?'nichterk an':'nichterk';st.rbtn.style.display=st.frei?'':'none'}
function klick(ei,fi,px){const e=D.ecken[ei],st=S[ei],UV=e.fotos.map(f=>f.uv),diag=e.fotos.map(f=>f.diag);
 if(st.nichterk){st.msg='Ecke als "nicht erkennbar" gemeldet. Zum Waehlen zuerst "Doch erkennbar" druecken.';zeichne(ei);return}
 if(st.verw[fi]){st.msg='Foto '+(fi+1)+' ist als "taugt nicht" ausgeblendet.';zeichne(ei);return}
 if(st.frei){freiKlick(ei,fi,px);return}
 if(st.wahl!==null){st.msg='Schon gewaehlt: Kandidat '+(st.wahl+1)+'. Zum Aendern "Neu waehlen".';zeichne(ei);return}
 if(st.ziel!==null&&st.klicks.length===1){if(fi!==st.ziel){st.msg='Bitte im rot umrandeten Foto tippen (Foto '+(st.ziel+1)+').';zeichne(ei);return}
  st.klicks.push({fi:fi,px:px});const w=paarwahl(UV,diag,st.klicks.map(k=>[k.fi,k.px]));
  if(w===null){st.klicks=[];st.ziel=null;st.msg='Kein Kandidat nah genug (> '+SCH+' px). Bitte neu antippen.';zeichne(ei);return}
  st.wahl=w;st.verfahren='zweiklick';st.ziel=null;st.msg='Gewaehlt: Kandidat '+(w+1)+' (Zwei-Klick). In den anderen Fotos in Rot pruefen.'+lagehinweis(e,st.klicks.map(k=>k.fi));zeichne(ei);return}
 const [i,ab]=naechster(px,UV[fi]);
 if(i===null){st.msg='Kein Kandidat in der Naehe (naechster '+Math.round(Math.min(...ab))+' px, Grenze '+SCH+' px). Bitte genauer antippen.';zeichne(ei);return}
 st.klicks=[{fi:fi,px:px}];
 if(unklar(ab)||st.erzwinge){const o=ab.map((a,k)=>[a,k]).sort((a,b)=>a[0]-b[0]);st.ziel=zweitesFoto(UV,diag,fi,o[0][1],o[1][1],ausgebl(e,st));st.erzwinge=false;
  st.msg='Nicht eindeutig. Bitte dieselbe Ecke im rot umrandeten Foto (Foto '+(st.ziel+1)+') antippen.';zeichne(ei);return}
 st.wahl=i;st.verfahren='einzelklick';st.msg='Gewaehlt: Kandidat '+(i+1)+'. In den anderen Fotos in Rot pruefen.'+lagehinweis(e,[fi]);zeichne(ei)}
function solve3(A,b){const d=(m)=>m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1])-m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0])+m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0]),D0=d(A);
 return [0,1,2].map(c=>d(A.map((r,i)=>r.map((v,j)=>j===c?b[i]:v)))/D0)}
function proj(K,R,X){const p=[0,1,2].map(i=>R[i][0]*X[0]+R[i][1]*X[1]+R[i][2]*X[2]+K.t[i]),z=Math.max(p[2],1e-6),x=p[0]/z,y=p[1]/z,f=1+(K.k1||0)*(x*x+y*y);return [K.f_px*x*f+K.cx,K.f_px*y*f+K.cy]}
function tri(ei,fk){const e=D.ecken[ei],n=fk.length,res={ok:false,punkt:null,n_fotos:n,winkel_grad:null,strahlabstand_m:[],reproj_px:[],reproj_m:[],grund:''};
 if(n<D.frei_min_fotos){res.grund='nur '+n+' Foto(s) mit Tipp, mindestens '+D.frei_min_fotos+' verschiedene Fotos noetig';return res}
 const S=fk.map(k=>{const f=e.fotos[k.fi],K=f.K,R=f.R,xd=(k.px[0]-K.cx)/K.f_px,yd=(k.px[1]-K.cy)/K.f_px,k1=K.k1||0;let x=xd,y=yd;
  for(let i=0;i<25;i++){const g=1+k1*(x*x+y*y);x=xd/g;y=yd/g}
  let d=[0,1,2].map(j=>R[0][j]*x+R[1][j]*y+R[2][j]);const nn=Math.hypot(d[0],d[1],d[2]);d=d.map(v=>v/nn);
  return {C:[0,1,2].map(j=>-(R[0][j]*K.t[0]+R[1][j]*K.t[1]+R[2][j]*K.t[2])),d:d,K:K,R:R,px:k.px}});
 let w=0;for(let i=0;i<n;i++)for(let j=i+1;j<n;j++){const c=Math.max(-1,Math.min(1,S[i].d[0]*S[j].d[0]+S[i].d[1]*S[j].d[1]+S[i].d[2]*S[j].d[2]));w=Math.max(w,Math.acos(c)*180/Math.PI)}
 res.winkel_grad=Math.round(w*1000)/1000;
 if(w<D.frei_min_winkel){res.grund='Strahlwinkel '+w.toFixed(2)+' Grad < '+D.frei_min_winkel+' Grad (paralleler Strahl, Tiefe nicht bestimmt)';return res}
 const A=[[0,0,0],[0,0,0],[0,0,0]],b=[0,0,0],Mm=s=>[0,1,2].map(i=>[0,1,2].map(j=>(i===j?1:0)-s.d[i]*s.d[j]));
 S.forEach(s=>{const M=Mm(s);for(let i=0;i<3;i++){for(let j=0;j<3;j++){A[i][j]+=M[i][j];b[i]+=M[i][j]*s.C[j]}}});
 const X=solve3(A,b);let tmin=1e9;
 S.forEach(s=>{const v=[X[0]-s.C[0],X[1]-s.C[1],X[2]-s.C[2]],M=Mm(s),t=s.d[0]*v[0]+s.d[1]*v[1]+s.d[2]*v[2];tmin=Math.min(tmin,t);
  res.strahlabstand_m.push(Math.hypot(M[0][0]*v[0]+M[0][1]*v[1]+M[0][2]*v[2],M[1][0]*v[0]+M[1][1]*v[1]+M[1][2]*v[2],M[2][0]*v[0]+M[2][1]*v[1]+M[2][2]*v[2]));
  const u=proj(s.K,s.R,X),px=Math.hypot(u[0]-s.px[0],u[1]-s.px[1]);res.reproj_px.push(px);res.reproj_m.push(px*Math.hypot(v[0],v[1],v[2])/s.K.f_px)});
 if(tmin<=0){res.grund='Punkt liegt hinter einer Kamera (Tiefe '+tmin.toFixed(2)+' m): Strahlen schneiden sich nur rueckwaerts';return res}
 res.punkt=X;const mx=Math.max.apply(null,res.reproj_m);res.ok=mx<=D.tor_m;if(!res.ok)res.grund='Reprojektion '+mx.toFixed(3)+' m > '+D.tor_m+' m (Tipps widersprechen sich)';return res}
function freiRechne(ei){const st=S[ei];st.fres=st.fk.length?tri(ei,st.fk):null;const r=st.fres;
 if(!r)st.msg='Eigener Punkt: in einem Foto genau auf die Ecke tippen, dann in mindestens einem weiteren Foto dieselbe Ecke.';
 else if(r.n_fotos<D.frei_min_fotos)st.msg='Tipp gesetzt ('+r.n_fotos+' Foto). Jetzt dieselbe Ecke in mindestens einem weiteren Foto tippen.';
 else if(r.ok)st.msg='Eigener Punkt berechnet aus '+r.n_fotos+' Fotos. Groesster Restfehler '+Math.max.apply(null,r.reproj_m).toFixed(3)+' m (Grenze '+D.tor_m+' m). Das rote P in den Fotos pruefen; Rueckgaengig zum Aendern.';
 else st.msg='UNKLAR: '+r.grund+'. Rueckgaengig, anders tippen oder ein weiteres Foto nehmen. Unklar wird nicht gespeichert.';
 if(r&&st.fk.length)st.msg+=lagehinweis(D.ecken[ei],st.fk.map(k=>k.fi))}
function freiKlick(ei,fi,px){const st=S[ei],e=D.ecken[ei],f0=e.fotos[fi];
 if(f0.lage&&!f0.lage.ok&&!e.notfall){st.msg='Tipp zaehlt nicht: Foto '+(fi+1)+' hat ohne Lagebeleg keine verlaessliche Pose (Strahl waere falsch). Bitte in einem Foto mit belegter Lage tippen.';zeichne(ei);return}st.fk=st.fk.filter(k=>k.fi!==fi);st.fk.push({fi:fi,px:px});freiRechne(ei);zeichne(ei)}
function rueck(ei){const st=S[ei];if(!st.frei){st.msg='Rueckgaengig gilt nur beim eigenen Punkt.';zeichne(ei);return}st.fk.pop();freiRechne(ei);zeichne(ei)}
function setFrei(ei,an){const st=S[ei];st.frei=!!an;st.klicks=[];st.wahl=null;st.ziel=null;st.verfahren=null;st.fk=[];st.fres=null;st.msg=an?'Eigener Punkt: in einem Foto genau auf die Ecke tippen, dann in mindestens einem weiteren Foto dieselbe Ecke. Kandidaten gelten nicht.':'';zeichne(ei)}
function freiZeichne(e,f,fi,g,st){st.fk.forEach((k,n)=>{if(k.fi!==fi)return;const [a,b]=aus(f,k.px[0],k.px[1]);g.lineWidth=5;g.strokeStyle='#fff';g.beginPath();g.moveTo(a-26,b);g.lineTo(a-5,b);g.moveTo(a+5,b);g.lineTo(a+26,b);g.moveTo(a,b-26);g.lineTo(a,b-5);g.moveTo(a,b+5);g.lineTo(a,b+26);g.stroke();
  g.lineWidth=2.5;g.strokeStyle='#0a0';g.stroke();g.beginPath();g.arc(a,b,9,0,7);g.stroke();g.font='bold 24px sans-serif';g.fillStyle='#0a0';g.lineWidth=4;g.strokeStyle='#fff';g.strokeText('T'+(n+1),a+14,b-14);g.fillText('T'+(n+1),a+14,b-14)});
 const r=st.fres;if(r&&r.punkt){const u=proj(f.K,f.R,r.punkt),[a,b]=aus(f,u[0],u[1]);g.lineWidth=4;g.strokeStyle=r.ok?'#e00':'#e80';g.beginPath();g.arc(a,b,15,0,7);g.stroke();g.font='bold 28px sans-serif';g.fillStyle=g.strokeStyle;g.lineWidth=4;g.strokeStyle='#fff';g.strokeText('P',a+18,b+26);g.fillText('P',a+18,b+26)}}
function freiErg(e,ei,st,jetzt){const r=st.fres;
 if(!r||!st.fk.length)return {grund:'keine_wahl'};
 if(!r.ok||!r.punkt)return {grund:'unklar',detail:{grund:r.grund,klicks:st.fk.map(k=>({foto:e.fotos[k.fi].name,pixel_orig:k.px}))}};
 return {wahl:{ecke:e.name,kandidat:null,punkt_m:r.punkt,verfahren:'freier_punkt',zeit:jetzt,winkel_grad:r.winkel_grad,klicks:st.fk.map((k,i)=>{const f=e.fotos[k.fi];return {foto:f.name,pixel_orig:[k.px[0],k.px[1]],foto_sha256:f.foto_sha256,kamera_sha256:f.kamera_sha256,kamera:f.K,strahlabstand_m:r.strahlabstand_m[i],reproj_px:r.reproj_px[i],reproj_m:r.reproj_m[i]}})}}}
function verwirf(ei,fi){const st=S[ei];if(st.frei&&!st.verw[fi]&&st.fk.some(k=>k.fi===fi)){st.fk=st.fk.filter(k=>k.fi!==fi);freiRechne(ei)}st.verw[fi]=!st.verw[fi];if(st.verw[fi]&&(st.klicks.some(k=>k.fi===fi)||st.ziel===fi)){st.klicks=[];st.wahl=null;st.ziel=null;st.verfahren=null;st.msg='Foto '+(fi+1)+' ausgeblendet; deine Wahl wurde zurueckgesetzt - bitte in einem anderen Foto neu tippen.'}else st.msg=st.verw[fi]?'Foto '+(fi+1)+' ausgeblendet (taugt nicht).':'';zeichne(ei)}
function ausgebl(e,st){return e.fotos.map((f,i)=>!!(st.verw[i]||(f.weitere&&!st.wsicht)))}
function lagehinweis(e,fis){const b=fis.filter(i=>e.fotos[i].lage&&!e.fotos[i].lage.ok);return b.length?' ACHTUNG: Foto '+b.map(i=>i+1).join(', ')+' ohne belegte Lage - die Markierung dort kann falsch liegen.':''}
function neu(ei){const st=S[ei];st.fk=[];st.fres=null;st.klicks=[];st.wahl=null;st.ziel=null;st.verfahren=null;st.msg='';zeichne(ei)}
function aufbau(){const w0=document.getElementById('ecken'),zu=(D.zuerst&&D.ecken.length>D.zuerst)?D.zuerst:null;let wd=null;if(zu){wd=el('details','');wd.id='weitere_ecken';wd.appendChild(el('summary','','Weitere '+(D.ecken.length-zu)+' Ecken (weniger wichtig) zeigen'))}
 D.ecken.forEach((e,ei)=>{const w=(zu&&ei>=zu)?wd:w0,sec=el('div','ecke');const h2=el('h2','',(ei+1)+'. '+e.beschreibung.kurz);h2.appendChild(el('span','kennung',' (Ecke '+e.name+', '+e.kandidaten.length+' Kandidaten)'));sec.appendChild(h2);
 const bs=el('div','besch');bs.id='besch_'+e.name;bs.textContent='Gesucht: '+e.beschreibung.satz;const tk=el('details','technik');tk.appendChild(el('summary','','Technische Angaben'));if(e.filter_zeile){const fz=el('small','filterzeile',e.filter_zeile+((e.verworfen_pose||[]).length?': '+e.verworfen_pose.map(v=>v.name+' ('+v.herkunft+', '+v.grund+')').join(', '):''));fz.id='filter_'+e.name;tk.appendChild(fz)}bs.appendChild(el('small','','Wenn du die Ecke im Foto nicht erkennst: bei dem Foto die Taste "Foto taugt nicht" druecken.'));
 if(e.lage_zeile){const lz=el('small','filterzeile',e.lage_zeile);lz.id='lage_'+e.name;tk.appendChild(lz)}if(e.filter_zeile||e.lage_zeile)bs.appendChild(tk);
 if(e.sicht_hinweis){const sh=el('div','msg',e.sicht_hinweis);sh.id='sicht_hinweis_'+e.name;sh.style.color='#b00020';sh.style.fontWeight='bold';bs.appendChild(sh)}
 if(e.hinweis){const hw=el('div','msg',e.hinweis);hw.id='hinweis_'+e.name;hw.style.color='#b00020';hw.style.fontWeight='bold';bs.appendChild(hw)}
 sec.appendChild(bs);
 if(e.beschreibung.schema_svg){const sv=el('div','schema');sv.id='schema_'+e.name;sv.innerHTML=e.beschreibung.schema_svg;sec.appendChild(sv)}
 if(e.beschreibung.beispiel){const bsp=e.beschreibung.beispiel,bx=el('div','beispiel');bx.id='beispiel_'+e.name;
  if(bsp.b64){const bi=new Image();bi.src='data:image/jpeg;base64,'+bsp.b64;bi.alt='Beispielbild';bx.appendChild(el('div','titel',bsp.titel||('Beispiel (Ecke '+bsp.ecke+', eindeutig gewaehlt):')));bx.appendChild(bi)}else bx.appendChild(el('div','titel',bsp.hinweis||'noch kein Beispiel'));sec.appendChild(bx)}
 if(e.uebersicht){const u=el('div','ueb'),ui=new Image();ui.src='data:image/jpeg;base64,'+e.uebersicht.b64;ui.alt='Uebersicht';u.appendChild(el('div','titel',e.uebersicht.zeige?'Uebersicht (Foto '+e.uebersicht.foto+'): Der gelbe Pfeil zeigt auf die gesuchte Stelle, die lila Linie ist die Kante im Modell, der gelbe Rahmen der Bereich der Ausschnitte unten.':'Uebersicht (Foto '+e.uebersicht.foto+'): Der gelbe Kreis markiert die Mitte der Kandidaten, der gelbe Rahmen den Bereich der Ausschnitte unten. Im Rahmen muss zu sehen sein: '+e.beschreibung.satz+'. Der Kreis darf neben der Ecke liegen (Kandidaten streuen), die Ecke selbst muss im Rahmen liegen.'));const lg=e.uebersicht.lage;if(e.uebersicht.lage_geprueft){const w=el('div','msg',lg&&lg.ok?'Lagebeleg: In diesem Foto liegt ein Kantenschnitt am Kandidaten ('+lg.abstand_px+' px, erlaubt '+lg.tol_px+' px); '+e.uebersicht.lage_belegt+' von '+e.uebersicht.lage_geprueft+' Seitenfotos haben diesen Beleg.':'ACHTUNG: Kein Seitenfoto zeigt einen Kantenschnitt am Kandidaten ('+(lg?lg.grund:'ungeprueft')+'). Der Rahmen kann daneben liegen; die Lage dieses Fotos ist unsicher.');if(!(lg&&lg.ok))w.style.color='#b00020';u.appendChild(w)}u.appendChild(ui);sec.appendChild(u)}
 sec.appendChild(el('div','','Tippe auf die Ecke. Kandidaten (Stimmen aus der Peilung): '+e.kandidaten.map((k,i)=>(i+1)+'='+k.stimmen).join(', ')));
 const st={frei:false,fk:[],fres:null,nichterk:false,zeige:false,klicks:[],wahl:null,ziel:null,verfahren:null,msg:'',erzwinge:false,cv:[],kachel:[],vknopf:[],verw:e.fotos.map(()=>false),wsicht:!!e.notfall};S[ei]=st;
 const b1=el('button','','Markierungen zeigen');st.knopfEl=b1;b1.onclick=()=>{st.zeige=!st.zeige;zeichne(ei)};sec.appendChild(b1);
 const b2=el('button','','Neu waehlen');b2.onclick=()=>neu(ei);sec.appendChild(b2);
 const b5=el('button','nichterk','Kein Kandidat passt - eigenen Punkt setzen');st.fbtn=b5;b5.onclick=()=>setFrei(ei,!st.frei);sec.appendChild(b5);const b6=el('button','','Rueckgaengig');st.rbtn=b6;b6.onclick=()=>rueck(ei);sec.appendChild(b6);
 const b4=el('button','nichterk','Ecke nicht erkennbar');st.nbtn=b4;b4.onclick=()=>{st.nichterk=!st.nichterk;if(st.nichterk){st.klicks=[];st.wahl=null;st.ziel=null;st.verfahren=null;st.msg='Ecke '+e.name+' als "nicht erkennbar" gemeldet (keine Wahl). Nochmal druecken zum Zuruecknehmen.'}else st.msg='';zeichne(ei)};sec.appendChild(b4);
 const b3=el('button','','Unsicher: zweites Foto');b3.onclick=()=>{if(st.klicks.length===1&&st.wahl!==null){const fi=st.klicks[0].fi,UV=e.fotos.map(f=>f.uv),ab=UV[fi].map(p=>Math.hypot(p[0]-st.klicks[0].px[0],p[1]-st.klicks[0].px[1])),o=ab.map((a,k)=>[a,k]).sort((a,b)=>a[0]-b[0]);st.wahl=null;st.verfahren=null;st.ziel=zweitesFoto(UV,e.fotos.map(f=>f.diag),fi,o[0][1],o[1][1],ausgebl(e,st));st.msg='Bitte dieselbe Ecke im rot umrandeten Foto (Foto '+(st.ziel+1)+') antippen.'}else{st.erzwinge=true;st.msg='Tippe zuerst ein Foto an, dann kommt das zweite.'}zeichne(ei)};sec.appendChild(b3);
 st.msgEl=el('div','msg');sec.appendChild(st.msgEl);const g=el('div','gitter'),g2=el('div','gitter');
 e.fotos.forEach((f,fi)=>{const k=el('div','kachel');k.appendChild(el('div','titel','Foto '+(fi+1)+(f.lage&&!f.lage.ok?' (Lage unbelegt: '+f.lage.grund+')':'')));const vb=el('button','','Foto taugt nicht');vb.onclick=()=>verwirf(ei,fi);k.appendChild(vb);st.vknopf.push(vb);const bx=el('div','box'),im=new Image();im.src='data:image/jpeg;base64,'+f.b64;bx.appendChild(im);
  const c=document.createElement('canvas');c.width=f.w_aus;c.height=f.h_aus;bx.appendChild(c);k.appendChild(bx);(f.weitere?g2:g).appendChild(k);st.cv.push(c);st.kachel.push(k);
  c.addEventListener('click',ev=>{const r=c.getBoundingClientRect();klick(ei,fi,orig(f,(ev.clientX-r.left)/r.width*f.w_aus,(ev.clientY-r.top)/r.height*f.h_aus))})});
 sec.appendChild(g);
 if(e.fotos.some(f=>f.weitere)){const wk=el('button','','');wk.id='weitere_taste_'+e.name;const wt=el('h3','','Weitere Fotos (Lage nicht belegt, nur im Notfall)');wt.id='weitere_titel_'+e.name;
  const wz=()=>{g2.style.display=st.wsicht?'':'none';wk.textContent=st.wsicht?'Weitere Fotos einklappen':'Weitere Fotos zeigen (Lage nicht belegt, nur im Notfall)'};
  wk.onclick=()=>{st.wsicht=!st.wsicht;wz();if(!st.wsicht&&(st.klicks.some(k=>e.fotos[k.fi].weitere)||(st.ziel!==null&&e.fotos[st.ziel].weitere))){st.klicks=[];st.wahl=null;st.ziel=null;st.verfahren=null;st.msg='Weitere Fotos eingeklappt; Wahl zurueckgesetzt.'}zeichne(ei)};wz();
  sec.appendChild(wt);sec.appendChild(wk);sec.appendChild(g2)}
 w.appendChild(sec);zeichne(ei)});if(wd)w0.appendChild(wd)}
function exportJson(){const jetzt=new Date().toISOString(),unk={},wahlen=[],keine=[],verw=[],gruende={};
 D.ecken.forEach((e,ei)=>{e.fotos.forEach((f,fi)=>{if(S[ei].verw[fi])verw.push({ecke:e.name,foto:f.name,foto_sha256:f.foto_sha256})})});
 D.ecken.forEach((e,ei)=>{const st=S[ei];if(st.nichterk){keine.push(e.name);gruende[e.name]='nicht_erkennbar';return}if(st.frei){const x=freiErg(e,ei,st,jetzt);if(x.wahl)wahlen.push(x.wahl);else{keine.push(e.name);gruende[e.name]=x.grund;if(x.detail)unk[e.name]=x.detail}return}
  if(st.wahl===null){keine.push(e.name);gruende[e.name]='keine_wahl';return}
  wahlen.push({ecke:e.name,kandidat:st.wahl+1,punkt_m:e.kandidaten[st.wahl].punkt,verfahren:st.verfahren,zeit:jetzt,
   klicks:st.klicks.map(k=>{const f=e.fotos[k.fi];return {foto:f.name,pixel_orig:[k.px[0],k.px[1]],foto_sha256:f.foto_sha256,kamera_sha256:f.kamera_sha256,abstand_px:Math.hypot(f.uv[st.wahl][0]-k.px[0],f.uv[st.wahl][1]-k.px[1])}})})});
 return {format:D.format,kamera_bezug:D.kamera_bezug,seite_id:D.seite_id,zeit:jetzt,wahlen:wahlen,keine_wahl:keine,keine_wahl_gruende:gruende,verworfen_fotos:verw,freie_punkte_unklar:unk}}
document.getElementById('exp').onclick=()=>{const t=JSON.stringify(exportJson(),null,1);document.getElementById('expta').value=t;
 try{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([t],{type:'application/json'}));a.download='ecken_wahl_'+D.seite_id+'.json';document.body.appendChild(a);a.click();a.remove();document.getElementById('expmsg').textContent='Datei ecken_wahl_'+D.seite_id+'.json gespeichert (Download-Ordner). Notfalls den Text unten kopieren.'}catch(x){document.getElementById('expmsg').textContent='Download nicht moeglich - Text unten kopieren.'}};
document.getElementById('kop').onclick=()=>{const ta=document.getElementById('expta');if(!ta.value)ta.value=JSON.stringify(exportJson(),null,1);ta.select();try{navigator.clipboard&&navigator.clipboard.writeText(ta.value);document.execCommand('copy');document.getElementById('expmsg').textContent='Kopiert.'}catch(x){}};
aufbau();
if(D.selbsttest&&location.hash==='#selbsttest'){const p=document.getElementById('selbsttest');p.style.display='block';document.body.insertBefore(p,document.body.firstChild);
 const zl=[];D.selbsttest.forEach(t=>{const ei=D.ecken.findIndex(e=>e.name===t.ecke);neu(ei);setFrei(ei,!!t.frei);(t.verwerfe||[]).forEach(f=>{if(!S[ei].verw[f])verwirf(ei,f)});if(t.nichterk){S[ei].nichterk=true;S[ei].klicks=[];S[ei].wahl=null}if(t.erzwinge)S[ei].erzwinge=true;if(t.zeige)S[ei].zeige=true;t.klicks.forEach(k=>klick(ei,k.foto,k.px));for(let q=0;q<(t.rueck||0);q++)rueck(ei);
  const st=S[ei];zeichne(ei);zl.push((t.name||'')+' Ecke '+t.ecke+': '+(st.nichterk?'NICHT ERKENNBAR (keine Wahl)':st.frei?'FREIER PUNKT '+(st.fres&&st.fres.punkt?JSON.stringify(st.fres.punkt.map(x=>+x.toFixed(4)))+' ok='+st.fres.ok+' '+st.fres.grund+' reproj_m='+JSON.stringify(st.fres.reproj_m.map(x=>+x.toFixed(4))):'(kein Punkt) '+st.msg):st.wahl===null?'KEINE WAHL ('+st.msg+')':'Kandidat '+(st.wahl+1)+' ('+st.verfahren+')'))});
 const ex=exportJson();p.textContent='SELBSTTEST (Browser)\n'+zl.join('\n')+'\nExport-Struktur: '+JSON.stringify(ex).length+' Zeichen, Format '+ex.format+'\nkeine_wahl im Export: '+JSON.stringify(ex.keine_wahl)+' Gruende '+JSON.stringify(ex.keine_wahl_gruende)+'\nverworfen_fotos im Export: '+JSON.stringify(ex.verworfen_fotos.map(v=>v.ecke+':'+v.foto))}
</script></body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kandidaten", required=True); ap.add_argument("--ecke", default=None); ap.add_argument("--objekt", required=True)
    ap.add_argument("--protokoll", default=None); ap.add_argument("--fotos", default=None); ap.add_argument("--fotoliste", default=None)
    ap.add_argument("--n", type=int, default=5); ap.add_argument("--stl", default=None, help="STL fuer die Sichtpruefung; ohne Angabe wird das STL aus objekt.json (Verweis stl) gesucht"); ap.add_argument("--ohne_sicht", action="store_true", help="Sichtpruefung bewusst AUS (roter Hinweis im Seitenkopf)"); ap.add_argument("--kamera_bezug", default="")
    ap.add_argument("--selbsttest", default=None, help="JSON [{ecke, klicks:[{foto: Index, px:[u,v]}]}] fuer den Browser-Selbsttest (#selbsttest)"); ap.add_argument("--aus", required=True)
    a = ap.parse_args(argv); od = os.path.dirname(os.path.abspath(a.objekt)); mp = a.protokoll or os.path.join(od, "messprotokoll")
    stl = None if a.ohne_sicht else (a.stl or stl_finden(a.objekt)); print(f"KLICKSEITE Sichtpruefung: {'STL ' + stl if stl else 'AUS (kein STL, ' + ('--ohne_sicht' if a.ohne_sicht else 'kein Verweis stl in objekt.json oder Datei fehlt') + ')'}")
    ks = kandidaten_lesen(a.kandidaten, a.ecke); ecken = []
    try:
        for n in ks: beschreibung_lesen(n)                                   # fehlende Beschreibung = Fehler vor der Rechnung
        for n, e in ks.items():
            fl, info = sichtfotos_je_ecke(a.objekt, [k["punkt"] for k in e["kandidaten"]], a.n, stl, mp, a.fotos)
            if a.fotoliste:
                obj = json.load(open(a.objekt)); fd = a.fotos or os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"]); fl = fotos_aus_namen(mp, fd, a.fotoliste.split(","))
            ueb, lagen = uebersicht_fuer_seite(fl, [k["punkt"] for k in e["kandidaten"]], info.get("lagen"))
            if a.fotoliste:                                                    # eigene Fotoliste: Lagebeleg und Notfall aus genau diesen Fotos
                nb = sum(1 for f in fl if lagen[f["name"]]["ok"]); info.update(notfall=nb < 2, hinweis="Zu wenige Fotos mit belegter Lage - Ecke kann auf dieser Seite nicht sicher gewaehlt werden" if nb < 2 else "", lage_zeile=f"Lagebeleg: {nb} von {len(fl)} Fotos der Fotoliste belegt, {len(fl) - nb} ohne Beleg")
            ecken.append(dict(name=n, kandidaten=e["kandidaten"], fotos=fl, uebersicht=ueb, lagen=lagen, verworfen_filter=info.get("verworfen_filter"), filter_zeile=info.get("filter_zeile"), verworfen_pose=info.get("verworfen_pose"), verworfen_relevanz=info.get("verworfen_relevanz"), notfall=info.get("notfall"), hinweis=info.get("hinweis"), sicht_hinweis=info.get("sicht_hinweis"), lage_zeile=info.get("lage_zeile")))
        r = seite_bauen(ecken, a.aus, a.kamera_bezug or os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(od)))), json.load(open(a.selbsttest)) if a.selbsttest else None)
    except (ValueError, FileNotFoundError) as x:
        print("KLICKSEITE FEHLER:", x); return 2
    print(f"KLICKSEITE {len(ecken)} Ecke(n) -> {a.aus} ({r['bytes']/1024:.0f} kB, Seite {r['seite_id']})"); return 0


if __name__ == "__main__":
    sys.exit(main())
