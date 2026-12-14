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
FILTER_MAX = 80        # so viele Fotos (staerkste Abbildung zuerst) werden auf Vegetation/Struktur geprueft; der Rest bleibt unbewertet und wird nicht gewaehlt (Laufzeit); Arbeitswert
UEBERSICHT_MAX = 880   # px laengste Seite des Uebersichtsbilds (Auftrag: < 900 px)
UEBERSICHT_RADIUS_M = 6.0   # ANNAHME: Torgroesse, die im Uebersichtsfoto ganz im Bild sein soll (m)
BESCHREIBUNG = os.path.join(HIER, "ecken_beschreibung.json")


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


def sichtfotos_je_ecke(objekt, punkte, n=4, stl=None, protokoll=None, fotos_dir=None, log=print):
    """Freie Sicht + groesste Blickspreizung (tools/ecken_peilung.sicht_kandidaten, tools/ecken_fotowahl.auswahl) fuer die Kandidatengruppe; OHNE STL zusaetzlich Vegetations-/Strukturfilter
    am Ausschnitt (foto_taugt). -> (Fotos, info dict(trichter, verworfen_filter, uebersicht))."""
    import ecken_peilung as EP, ecken_fotowahl as EF, ecken_kantenpruefung as KP
    od = os.path.dirname(os.path.abspath(objekt)); obj = json.load(open(objekt)); fd = fotos_dir or os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    P = np.array(punkte, float); X = P.mean(0); radius = float(np.linalg.norm(P - X, axis=1).max()) + 0.3; mp = protokoll or os.path.join(od, "messprotokoll")
    modell = None
    if stl:
        import fotokanten_tor as FK, trimesh
        m_ = FK.stl_laden(stl, 87 / 1000.0); modell = trimesh.Trimesh(m_.vertices, m_.faces, process=True); modell.merge_vertices()
    kand, z = EP.sicht_kandidaten(od, fd, X, radius, mp, radius, verdeckung=bool(stl), modell=modell, log=lambda *a: None)
    kand, weg_pose = EF.pose_filter(kand)      # Posenguete/Herkunft zuerst (billig, K-Datei), dann Ausschnittsfilter; Verluste stehen im Seitenkopf
    ok_k, weg, rel_weg, rang = [], [], [], []
    for c in sorted(kand, key=lambda c: -c[0])[:FILTER_MAX]:   # Filter am Ausschnitt (auch mit STL: Laub/Putz verdeckt nicht im Modell)
        uv = projiziere(c[5], P); crop, (x0, y0, _, _), _, sf = ausschnitt_bild(c[5], c[6], uv); ok, grund, m = foto_taugt(crop)
        if not ok: weg.append((c[4], grund, round(m["gruen"], 3), round(m["struktur"], 1))); continue
        rm = KP.relevanz_mass(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), [((u - x0) * sf, (v - y0) * sf) for u, v in uv], sf); ok, grund = KP.relevanz_urteil(rm)
        if not ok: rel_weg.append(dict(name=c[4], grund=grund, hell=round(rm["hell"]), spreizung=round(rm["spreizung"]), staerke=round(rm["staerke_mittel"], 1), zweit=round(rm["zweit_mittel"], 1))); continue
        ok_k.append(c); rang.append((c, rm["rang"]))
    wahl, sp = EF.auswahl_relevanz(rang, X, n)                    # hoechste Relevanz zuerst, Blickwinkel >= 20 Grad zu den schon gewaehlten
    zeile = relevanz_zeile(rel_weg)
    z.update(pose=len(weg_pose), vegetation=sum(1 for w in weg if w[1] == "Vegetation"), ohne_struktur=sum(1 for w in weg if w[1] == "ohne Struktur"), relevanz_verworfen=len(rel_weg), nach_filter=len(ok_k), gewaehlt=len(wahl))
    log(f"KLICKSEITE Fotowahl: im Bild {z['im_bild']}, frei {z['frei']}, {EF.filter_zeile(weg_pose)}, Vegetation verworfen {z['vegetation']}, ohne Struktur verworfen {z['ohne_struktur']}, {zeile} -> {z['nach_filter']} brauchbar -> gewaehlt {len(wahl)}, Blickspreizung {sp} Grad")
    fotos = [dict(name=c[4], K=c[5], pfad=c[6], kamera_sha256=_sha(os.path.join(mp, f"K-{c[4]}.json"))) for c in wahl]
    hm = None
    if wahl:
        c0 = wahl[0]; uv0 = projiziere(c0[5], P); x0, y0, x1, y1 = fenster(uv0, *(c0[5].get("bild") or [2 * c0[5]["cx"], 2 * c0[5]["cy"]])[:2]); hm = (x1 - x0) / 2.0 * _tiefe(c0[5], X) / c0[5]["f_px"]
    return fotos, dict(trichter=z, verworfen_filter=weg, verworfen_pose=[dict(name=n, grund=g, herkunft=h, werte=w) for n, g, h, w in weg_pose], filter_zeile=EF.filter_zeile(weg_pose) + " | " + zeile, verworfen_relevanz=rel_weg, uebersicht=uebersicht_bauen(ok_k or kand, X, P, hm or 1.0))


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


def uebersicht_bauen(kand, X, kandpunkte, fenster_m, radius_m=None):
    """Uebersichtsbild: aus den freien Kandidaten (rp, az, el, C, name, K, pfad) das Foto, auf dem ein Kreis vom Radius radius_m um X ganz im Bild liegt und am groessten abgebildet ist
    (sonst groesste Abbildung); Zielpunkt = gelber Kreis (Mittelpunkt der Kandidaten), Ausschnittsrahmen = gelbes Rechteck (Halbbreite fenster_m). -> dict(b64, w, h, foto, kreis_px, rahmen_px) oder None."""
    radius_m = radius_m or UEBERSICHT_RADIUS_M; best = None
    for c in kand:
        K = c[5]; WK, HK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]; z = _tiefe(K, X)
        if z < 0.5: continue
        u, v = projiziere(K, X)[0]; pp = K["f_px"] * radius_m / z
        voll = (u - pp >= 0 and u + pp <= WK and v - pp >= 0 and v + pp <= HK)
        sk = (voll, pp if voll else c[0])
        if best is None or sk > best[0]: best = (sk, c)
    if best is None: return None
    c = best[1]; K, pfad = c[5], c[6]; im = cv2.imread(pfad)
    if im is None: return None
    WK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[0]; sf = im.shape[1] / float(WK); z = _tiefe(K, X)
    pm = projiziere(K, np.asarray(kandpunkte, float).mean(0))[0]; hp = K["f_px"] * fenster_m / z
    s = min(1.0, UEBERSICHT_MAX / float(max(im.shape[:2]))); k = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im; f2 = sf * s
    cv2.rectangle(k, (int((pm[0] - hp) * f2), int((pm[1] - hp) * f2)), (int((pm[0] + hp) * f2), int((pm[1] + hp) * f2)), (0, 255, 255), 2)
    cv2.circle(k, (int(pm[0] * f2), int(pm[1] * f2)), 16, (0, 0, 0), 5); cv2.circle(k, (int(pm[0] * f2), int(pm[1] * f2)), 16, (0, 255, 255), 3)
    ok, buf = cv2.imencode(".jpg", k, [cv2.IMWRITE_JPEG_QUALITY, 70])
    return dict(b64=base64.b64encode(buf.tobytes()).decode(), w=k.shape[1], h=k.shape[0], foto=c[4], kreis_px=[float(pm[0]), float(pm[1])], rahmen_px=float(hp))


# ---------- Seite ----------
def _ausschnitt(foto, uv, gross, qualitaet):
    K = foto["K"]; crop, (x0, y0, x1, y1), im, sf = ausschnitt_bild(K, foto["pfad"], uv); WK, HK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]
    w = x1 - x0; h = y1 - y0; s = min(1.0, gross / max(w, h)); w_aus, h_aus = max(1, int(round(w * s))), max(1, int(round(h * s)))
    k = cv2.resize(crop, (w_aus, h_aus), interpolation=cv2.INTER_AREA); ok, buf = cv2.imencode(".jpg", k, [cv2.IMWRITE_JPEG_QUALITY, qualitaet])
    return dict(b64=base64.b64encode(buf.tobytes()).decode(), x0=x0, y0=y0, w=w, h=h, w_aus=w_aus, h_aus=h_aus, masse=ausschnitt_masse(crop)), (float(WK), float(HK))


def daten_bauen(ecken, kamera_bezug, gross, qualitaet):
    D = dict(format=EXPORT_FORMAT, kamera_bezug=kamera_bezug, schwelle_px=SCHWELLE_PX, unklar_faktor=UNKLAR_FAKTOR, ecken=[])
    for e in ecken:
        P = np.array([k["punkt"] for k in e["kandidaten"]], float); fl = []
        for f in e["fotos"]:
            uv = projiziere(f["K"], P); a, (W, H) = _ausschnitt(f, uv, gross, qualitaet)
            fl.append(dict(name=f["name"], uv=uv.tolist(), foto_sha256=_sha(f["pfad"]), kamera_sha256=f.get("kamera_sha256", ""), diag=math.hypot(W, H), **a))
        D["ecken"].append(dict(name=e["name"], beschreibung=e["beschreibung"], uebersicht=e.get("uebersicht"), verworfen_filter=e.get("verworfen_filter") or [], filter_zeile=e.get("filter_zeile") or "", verworfen_pose=e.get("verworfen_pose") or [], verworfen_relevanz=e.get("verworfen_relevanz") or [],
                               kandidaten=[dict(punkt=k["punkt"], stimmen=k.get("stimmen", 0)) for k in e["kandidaten"]], fotos=fl))
    return D


def seite_bauen(ecken, aus, kamera_bezug="", selbsttest=None):
    """ecken: [{name, kandidaten:[{punkt, stimmen}], fotos:[{name, K, pfad, kamera_sha256}]}] -> HTML-Datei aus; -> dict(daten, seite_id, bytes)."""
    for e in ecken:
        if len(e["kandidaten"]) < 2: raise ValueError(f"Ecke {e['name']}: weniger als 2 Kandidaten (nichts zu waehlen)")
        if len(e["fotos"]) < 2: raise ValueError(f"Ecke {e['name']}: weniger als 2 Fotos")
        e.setdefault("beschreibung", None); e["beschreibung"] = e["beschreibung"] or beschreibung_lesen(e["name"])
    gross, q = AUSSCHNITT_MAX, 72
    while True:
        D = daten_bauen(ecken, kamera_bezug, gross, q); roh = json.dumps(D, separators=(",", ":"))
        if len(roh) < SEITE_MAX_BYTES - 20000 or q <= 45: break
        q -= 8; gross = int(gross * 0.9)
    D["seite_id"] = hashlib.sha256(roh.encode()).hexdigest()[:16]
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
.anl{background:#fff8d6;padding:8px 12px;border-radius:8px}
button{font-size:20px;padding:14px 18px;margin:6px 6px 6px 0;border-radius:10px;border:2px solid #345;background:#e8eef5;min-height:52px}
button.gross{background:#2d6cdf;color:#fff;border-color:#2d6cdf}
.gitter{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px}
.kachel{border:3px solid #ccc;border-radius:8px;padding:4px;background:#fafafa}.kachel.ziel{border-color:#d22;background:#ffe9e9}
.box{position:relative;line-height:0}.box img,.box canvas{width:100%;height:auto;display:block}.box canvas{position:absolute;left:0;top:0;touch-action:manipulation}
.titel{font-weight:bold;margin:2px 0}.msg{font-size:20px;min-height:30px;margin:6px 0;font-weight:bold}
textarea{width:100%;height:140px;font-family:monospace;font-size:13px}
.besch{background:#fff3b0;border:3px solid #c9a200;border-radius:10px;padding:12px;font-size:28px;font-weight:bold;margin:8px 0}.besch small{display:block;font-size:18px;font-weight:normal;margin-top:6px}
.ueb img{width:100%;max-width:900px;height:auto;display:block;border-radius:8px}.ueb{margin:8px 0}
.schema,.beispiel{margin:8px 0}.beispiel img{width:100%;max-width:380px;height:auto;display:block;border-radius:8px}button.nichterk{background:#eee;border-color:#a44;color:#611}button.nichterk.an{background:#a44;color:#fff}
.kachel.weg{opacity:.45}.kachel.weg .box{display:none}.vwf{background:#fde;border-color:#a44}
#selbsttest{background:#000;color:#0f0;font-size:20px;padding:10px;white-space:pre-wrap}
</style></head><body>
<h1>Ecken waehlen</h1>
<div class="anl">So geht es: 1. Das Bild zuerst ohne Markierung ansehen. 2. Mit dem Finger genau auf die gesuchte Ecke tippen (in einem Foto, das du gut erkennst). 3. Die Seite waehlt den naechsten Punkt und zeigt ihn in allen anderen Fotos in Rot. Stimmt er dort? Wenn nicht: &quot;Neu waehlen&quot;. 4. Erkennst du die Ecke in einem Foto nicht (Laub, Putz, falsche Stelle)? Dann bei diesem Foto die Taste &quot;Foto taugt nicht&quot; druecken - es wird ausgeblendet und im Export vermerkt. 5. Siehst du die Ecke in keinem Foto? Dann bei der Ecke die Taste &quot;Ecke nicht erkennbar&quot; druecken (keine Wahl, wird im Export vermerkt). 6. Am Ende unten &quot;Wahl speichern&quot;.</div>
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
 st.kachel[fi].className='kachel'+(st.ziel===fi?' ziel':'')+(st.verw[fi]?' weg':'');st.vknopf[fi].textContent=st.verw[fi]?'Doch verwenden':'Foto taugt nicht'});
 st.msgEl.textContent=st.msg;st.knopfEl.textContent=st.zeige?'Markierungen verbergen':'Markierungen zeigen';st.nbtn.textContent=st.nichterk?'Doch erkennbar (zuruecknehmen)':'Ecke nicht erkennbar';st.nbtn.className=st.nichterk?'nichterk an':'nichterk'}
function klick(ei,fi,px){const e=D.ecken[ei],st=S[ei],UV=e.fotos.map(f=>f.uv),diag=e.fotos.map(f=>f.diag);
 if(st.nichterk){st.msg='Ecke als "nicht erkennbar" gemeldet. Zum Waehlen zuerst "Doch erkennbar" druecken.';zeichne(ei);return}
 if(st.verw[fi]){st.msg='Foto '+(fi+1)+' ist als "taugt nicht" ausgeblendet.';zeichne(ei);return}
 if(st.wahl!==null){st.msg='Schon gewaehlt: Kandidat '+(st.wahl+1)+'. Zum Aendern "Neu waehlen".';zeichne(ei);return}
 if(st.ziel!==null&&st.klicks.length===1){if(fi!==st.ziel){st.msg='Bitte im rot umrandeten Foto tippen (Foto '+(st.ziel+1)+').';zeichne(ei);return}
  st.klicks.push({fi:fi,px:px});const w=paarwahl(UV,diag,st.klicks.map(k=>[k.fi,k.px]));
  if(w===null){st.klicks=[];st.ziel=null;st.msg='Kein Kandidat nah genug (> '+SCH+' px). Bitte neu antippen.';zeichne(ei);return}
  st.wahl=w;st.verfahren='zweiklick';st.ziel=null;st.msg='Gewaehlt: Kandidat '+(w+1)+' (Zwei-Klick). In den anderen Fotos in Rot pruefen.';zeichne(ei);return}
 const [i,ab]=naechster(px,UV[fi]);
 if(i===null){st.msg='Kein Kandidat in der Naehe (naechster '+Math.round(Math.min(...ab))+' px, Grenze '+SCH+' px). Bitte genauer antippen.';zeichne(ei);return}
 st.klicks=[{fi:fi,px:px}];
 if(unklar(ab)||st.erzwinge){const o=ab.map((a,k)=>[a,k]).sort((a,b)=>a[0]-b[0]);st.ziel=zweitesFoto(UV,diag,fi,o[0][1],o[1][1],st.verw);st.erzwinge=false;
  st.msg='Nicht eindeutig. Bitte dieselbe Ecke im rot umrandeten Foto (Foto '+(st.ziel+1)+') antippen.';zeichne(ei);return}
 st.wahl=i;st.verfahren='einzelklick';st.msg='Gewaehlt: Kandidat '+(i+1)+'. In den anderen Fotos in Rot pruefen.';zeichne(ei)}
function verwirf(ei,fi){const st=S[ei];st.verw[fi]=!st.verw[fi];if(st.verw[fi]&&(st.klicks.some(k=>k.fi===fi)||st.ziel===fi)){st.klicks=[];st.wahl=null;st.ziel=null;st.verfahren=null;st.msg='Foto '+(fi+1)+' ausgeblendet; deine Wahl wurde zurueckgesetzt - bitte in einem anderen Foto neu tippen.'}else st.msg=st.verw[fi]?'Foto '+(fi+1)+' ausgeblendet (taugt nicht).':'';zeichne(ei)}
function neu(ei){const st=S[ei];st.klicks=[];st.wahl=null;st.ziel=null;st.verfahren=null;st.msg='';zeichne(ei)}
function aufbau(){const w=document.getElementById('ecken');D.ecken.forEach((e,ei)=>{const sec=el('div','ecke');sec.appendChild(el('h2','','Ecke '+e.name+' - '+e.beschreibung.kurz+' ('+e.kandidaten.length+' Kandidaten)'));
 const bs=el('div','besch');bs.id='besch_'+e.name;bs.textContent='Gesucht: '+e.beschreibung.satz;if(e.filter_zeile){const fz=el('small','filterzeile',e.filter_zeile+((e.verworfen_pose||[]).length?': '+e.verworfen_pose.map(v=>v.name+' ('+v.herkunft+', '+v.grund+')').join(', '):''));fz.id='filter_'+e.name;bs.appendChild(fz)}bs.appendChild(el('small','','Wenn du die Ecke im Foto nicht erkennst: bei dem Foto die Taste "Foto taugt nicht" druecken.'));sec.appendChild(bs);
 if(e.beschreibung.schema_svg){const sv=el('div','schema');sv.id='schema_'+e.name;sv.innerHTML=e.beschreibung.schema_svg;sec.appendChild(sv)}
 if(e.beschreibung.beispiel){const bsp=e.beschreibung.beispiel,bx=el('div','beispiel');bx.id='beispiel_'+e.name;
  if(bsp.b64){const bi=new Image();bi.src='data:image/jpeg;base64,'+bsp.b64;bi.alt='Beispielbild';bx.appendChild(el('div','titel','Beispiel (Ecke '+bsp.ecke+', eindeutig gewaehlt):'));bx.appendChild(bi)}else bx.appendChild(el('div','titel',bsp.hinweis||'noch kein Beispiel'));sec.appendChild(bx)}
 if(e.uebersicht){const u=el('div','ueb'),ui=new Image();ui.src='data:image/jpeg;base64,'+e.uebersicht.b64;ui.alt='Uebersicht';u.appendChild(el('div','titel','Uebersicht: der gelbe Kreis sitzt etwa dort, wo die Ecke gesucht wird (Rahmen = Bereich der Ausschnitte unten)'));u.appendChild(ui);sec.appendChild(u)}
 sec.appendChild(el('div','','Tippe auf die Ecke. Kandidaten (Stimmen aus der Peilung): '+e.kandidaten.map((k,i)=>(i+1)+'='+k.stimmen).join(', ')));
 const st={nichterk:false,zeige:false,klicks:[],wahl:null,ziel:null,verfahren:null,msg:'',erzwinge:false,cv:[],kachel:[],vknopf:[],verw:e.fotos.map(()=>false)};S[ei]=st;
 const b1=el('button','','Markierungen zeigen');st.knopfEl=b1;b1.onclick=()=>{st.zeige=!st.zeige;zeichne(ei)};sec.appendChild(b1);
 const b2=el('button','','Neu waehlen');b2.onclick=()=>neu(ei);sec.appendChild(b2);
 const b4=el('button','nichterk','Ecke nicht erkennbar');st.nbtn=b4;b4.onclick=()=>{st.nichterk=!st.nichterk;if(st.nichterk){st.klicks=[];st.wahl=null;st.ziel=null;st.verfahren=null;st.msg='Ecke '+e.name+' als "nicht erkennbar" gemeldet (keine Wahl). Nochmal druecken zum Zuruecknehmen.'}else st.msg='';zeichne(ei)};sec.appendChild(b4);
 const b3=el('button','','Unsicher: zweites Foto');b3.onclick=()=>{if(st.klicks.length===1&&st.wahl!==null){const fi=st.klicks[0].fi,UV=e.fotos.map(f=>f.uv),ab=UV[fi].map(p=>Math.hypot(p[0]-st.klicks[0].px[0],p[1]-st.klicks[0].px[1])),o=ab.map((a,k)=>[a,k]).sort((a,b)=>a[0]-b[0]);st.wahl=null;st.verfahren=null;st.ziel=zweitesFoto(UV,e.fotos.map(f=>f.diag),fi,o[0][1],o[1][1],st.verw);st.msg='Bitte dieselbe Ecke im rot umrandeten Foto (Foto '+(st.ziel+1)+') antippen.'}else{st.erzwinge=true;st.msg='Tippe zuerst ein Foto an, dann kommt das zweite.'}zeichne(ei)};sec.appendChild(b3);
 st.msgEl=el('div','msg');sec.appendChild(st.msgEl);const g=el('div','gitter');
 e.fotos.forEach((f,fi)=>{const k=el('div','kachel');k.appendChild(el('div','titel','Foto '+(fi+1)));const vb=el('button','','Foto taugt nicht');vb.onclick=()=>verwirf(ei,fi);k.appendChild(vb);st.vknopf.push(vb);const bx=el('div','box'),im=new Image();im.src='data:image/jpeg;base64,'+f.b64;bx.appendChild(im);
  const c=document.createElement('canvas');c.width=f.w_aus;c.height=f.h_aus;bx.appendChild(c);k.appendChild(bx);g.appendChild(k);st.cv.push(c);st.kachel.push(k);
  c.addEventListener('click',ev=>{const r=c.getBoundingClientRect();klick(ei,fi,orig(f,(ev.clientX-r.left)/r.width*f.w_aus,(ev.clientY-r.top)/r.height*f.h_aus))})});
 sec.appendChild(g);w.appendChild(sec);zeichne(ei)})}
function exportJson(){const jetzt=new Date().toISOString(),wahlen=[],keine=[],verw=[],gruende={};
 D.ecken.forEach((e,ei)=>{e.fotos.forEach((f,fi)=>{if(S[ei].verw[fi])verw.push({ecke:e.name,foto:f.name,foto_sha256:f.foto_sha256})})});
 D.ecken.forEach((e,ei)=>{const st=S[ei];if(st.nichterk){keine.push(e.name);gruende[e.name]='nicht_erkennbar';return}if(st.wahl===null){keine.push(e.name);gruende[e.name]='keine_wahl';return}
  wahlen.push({ecke:e.name,kandidat:st.wahl+1,punkt_m:e.kandidaten[st.wahl].punkt,verfahren:st.verfahren,zeit:jetzt,
   klicks:st.klicks.map(k=>{const f=e.fotos[k.fi];return {foto:f.name,pixel_orig:[k.px[0],k.px[1]],foto_sha256:f.foto_sha256,kamera_sha256:f.kamera_sha256,abstand_px:Math.hypot(f.uv[st.wahl][0]-k.px[0],f.uv[st.wahl][1]-k.px[1])}})})});
 return {format:D.format,kamera_bezug:D.kamera_bezug,seite_id:D.seite_id,zeit:jetzt,wahlen:wahlen,keine_wahl:keine,keine_wahl_gruende:gruende,verworfen_fotos:verw}}
document.getElementById('exp').onclick=()=>{const t=JSON.stringify(exportJson(),null,1);document.getElementById('expta').value=t;
 try{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([t],{type:'application/json'}));a.download='ecken_wahl_'+D.seite_id+'.json';document.body.appendChild(a);a.click();a.remove();document.getElementById('expmsg').textContent='Datei ecken_wahl_'+D.seite_id+'.json gespeichert (Download-Ordner). Notfalls den Text unten kopieren.'}catch(x){document.getElementById('expmsg').textContent='Download nicht moeglich - Text unten kopieren.'}};
document.getElementById('kop').onclick=()=>{const ta=document.getElementById('expta');if(!ta.value)ta.value=JSON.stringify(exportJson(),null,1);ta.select();try{navigator.clipboard&&navigator.clipboard.writeText(ta.value);document.execCommand('copy');document.getElementById('expmsg').textContent='Kopiert.'}catch(x){}};
aufbau();
if(D.selbsttest&&location.hash==='#selbsttest'){const p=document.getElementById('selbsttest');p.style.display='block';
 const zl=[];D.selbsttest.forEach(t=>{const ei=D.ecken.findIndex(e=>e.name===t.ecke);neu(ei);(t.verwerfe||[]).forEach(f=>{if(!S[ei].verw[f])verwirf(ei,f)});if(t.nichterk){S[ei].nichterk=true;S[ei].klicks=[];S[ei].wahl=null}if(t.erzwinge)S[ei].erzwinge=true;if(t.zeige)S[ei].zeige=true;t.klicks.forEach(k=>klick(ei,k.foto,k.px));
  const st=S[ei];zeichne(ei);zl.push((t.name||'')+' Ecke '+t.ecke+': '+(st.nichterk?'NICHT ERKENNBAR (keine Wahl)':st.wahl===null?'KEINE WAHL ('+st.msg+')':'Kandidat '+(st.wahl+1)+' ('+st.verfahren+')'))});
 const ex=exportJson();p.textContent='SELBSTTEST (Browser)\n'+zl.join('\n')+'\nExport-Struktur: '+JSON.stringify(ex).length+' Zeichen, Format '+ex.format+'\nkeine_wahl im Export: '+JSON.stringify(ex.keine_wahl)+' Gruende '+JSON.stringify(ex.keine_wahl_gruende)+'\nverworfen_fotos im Export: '+JSON.stringify(ex.verworfen_fotos.map(v=>v.ecke+':'+v.foto))}
</script></body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kandidaten", required=True); ap.add_argument("--ecke", default=None); ap.add_argument("--objekt", required=True)
    ap.add_argument("--protokoll", default=None); ap.add_argument("--fotos", default=None); ap.add_argument("--fotoliste", default=None)
    ap.add_argument("--n", type=int, default=4); ap.add_argument("--stl", default=None); ap.add_argument("--kamera_bezug", default="")
    ap.add_argument("--selbsttest", default=None, help="JSON [{ecke, klicks:[{foto: Index, px:[u,v]}]}] fuer den Browser-Selbsttest (#selbsttest)"); ap.add_argument("--aus", required=True)
    a = ap.parse_args(argv); od = os.path.dirname(os.path.abspath(a.objekt)); mp = a.protokoll or os.path.join(od, "messprotokoll")
    ks = kandidaten_lesen(a.kandidaten, a.ecke); ecken = []
    try:
        for n in ks: beschreibung_lesen(n)                                   # fehlende Beschreibung = Fehler vor der Rechnung
        for n, e in ks.items():
            fl, info = sichtfotos_je_ecke(a.objekt, [k["punkt"] for k in e["kandidaten"]], a.n, a.stl, mp, a.fotos)
            if a.fotoliste:
                obj = json.load(open(a.objekt)); fd = a.fotos or os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"]); fl = fotos_aus_namen(mp, fd, a.fotoliste.split(","))
            ecken.append(dict(name=n, kandidaten=e["kandidaten"], fotos=fl, uebersicht=info.get("uebersicht"), verworfen_filter=info.get("verworfen_filter"), filter_zeile=info.get("filter_zeile"), verworfen_pose=info.get("verworfen_pose"), verworfen_relevanz=info.get("verworfen_relevanz")))
        r = seite_bauen(ecken, a.aus, a.kamera_bezug or os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(od)))), json.load(open(a.selbsttest)) if a.selbsttest else None)
    except (ValueError, FileNotFoundError) as x:
        print("KLICKSEITE FEHLER:", x); return 2
    print(f"KLICKSEITE {len(ecken)} Ecke(n) -> {a.aus} ({r['bytes']/1024:.0f} kB, Seite {r['seite_id']})"); return 0


if __name__ == "__main__":
    sys.exit(main())
