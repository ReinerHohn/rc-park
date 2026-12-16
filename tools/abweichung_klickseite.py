#!/usr/bin/env python3
"""abweichung_klickseite.py - KLICKSEITE "WAS IST HIER FALSCH?" je Finder-Fleck (16.12.2026, Planschritt P-N, Methodenregel Hybrid: erst Automatik, dann Klick-Wahl).
Allgemein fuer JEDEN Fleck des Abweichungsfinders (finder/liste/abweichungen.json, Feld befunde) - kein Sonderfall je Bauteil:
  je Fleck EIN Paar aus derselben SfM-Kamera: Foto links, Modell rechts (Strahl-Render des Lauf-STL, gleicher Ausschnitt, gleiche Pixel), Fleck gelb umrandet.
  Der Nutzer hakt je Stelle EINE ODER MEHRERE feste Klassen an (KLASSEN, v2 16.12.): gespiegelt/falsch herum, fehlt im Modell, im Modell erfunden, falsche Form,
  falsche Lage - je Fehlerklasse ein eigener Tipp (Kreuz mit Nummer + Farbe der Klasse); ausschliessend (EXKLUSIV): Modell ok, Bildpaar passt nicht (Foto und
  Modell zeigen nicht dasselbe -> Finder-Befund, kein Modellfehler), 'kann ich nicht erkennen'. Optional Notiz je Stelle (Beilage, nie Gestalt). Der Tipp ist ein Foto-Peilpunkt (verzeichnete Originalpixel ->
  Sehstrahl wie ecken_klickseite.strahl / peil_anker.peilen_strahl); Gestalt kommt NIE aus dieser Seite (SPEC_GESTALT_AUS_FOTOKANTEN).
  Fotowahl je Fleck NUR aus den Fotos, in denen der Finder den Fleck gemessen hat (befund.fotos): ganzer Fleck-Kasten vor der Kamera und im Bild, groesste
  Abbildung zuerst; optional ein zweites Foto mit moeglichst anderer Blickrichtung (--n_fotos 2).
  Export (Taste 'Text kopieren', window.exportJson fuer tools/klick_buendel.py): Format abweichung_wahl_v3 (je Markierung eine Zeile mit foto_sha256/kamera_sha256
  des Klicks, 'notizen' {fleck: text}); der Leser versteht auch v1.
  16.12. (export_0748): Stelle mit Fehlerklasse OHNE Tipp zaehlt nicht als erledigt: Export listet sie in 'ohne_tipp' [{fleck, klassen}] und in 'offen',
  Stand-Zeile + roter Rahmen + Warnung beim Kopieren nennen sie (vorher: offen = nur Stellen ganz ohne Klasse -> 'offen: []' trotz fehlender Tipps).
  v3 (16.12., Bedienbefunde export_0805): TIPP ZUERST - Tipp ins Foto/Modell oeffnet sofort das Menue "Was ist das?" (Fehlerklassen, gross); jeder Tipp = eine
  Markierung mit Klasse (dieselbe Klasse an mehreren Orten erlaubt; ersetzt "Klasse haken -> Kreuz-Nummer waehlen -> tippen"). ZEICHNEN: Modus "Strich malen" /
  "Rahmen ziehen" -> Export-Feld 'strich' [[u, v], ...] (<= 64 Punkte) bzw. 'rahmen' [u0, v0, u1, v1] in Originalpixeln, 'pixel' = Schwerpunkt (Leser rechnet
  ihn selbst nach, Form = Beilage). Ohne Tipp bleiben "Modell ist richtig", "Bildpaar passt nicht", "Kann ich nicht erkennen". GEMERKT: localStorage-Schluessel
  'abweichung_wahl:<seite_id>' (Neuladen/Zurueckkehren behaelt alles, Stand-Zeile "gemerkt HH:MM", rot wenn der Browser sperrt); Export enthaelt immer ALLE
  Stellen der Seite ('alle_stellen': true). 'ohne_tipp' bleibt leer (jede Markierung hat einen Punkt).
  Rueckweg: tools/abweichung_wahl.py lesen -> modelle/<obj>/wahlen/abweichung_wahl.json (versioniert, tools/nutzer_wahl.py, MM83: nie Umgebungsvariable).
Seiten mit Fotos NIE ins Repo (rcdaten/tmp oder Scratchpad). Kopf: <title> + <meta name="claude:search">.

Aufruf: tools/py tools/abweichung_klickseite.py --finder <lauf>/finder/liste/abweichungen.json --objekt <lauf>/repo/modelle/<obj>/objekt.json
        [--stl <lauf>/repo/modelle/stl/<obj>_1-87.stl] [--max 24] [--ids 24,41] [--seiten Innen] [--je_seite 8] [--n_fotos 1] --aus_ordner DIR [--praefix abweichung]
rc 0 Seiten geschrieben, 2 Eingabefehler. Test: tools/test_abweichung_wahl.py. Doku: Doku/projekt/pipeline/abweichung_wahl_1216/README.md
Verwandt: tools/abweichung_wahl.py, tools/klick_sammelseite.py, tools/ecken_klickseite.py, tools/klick_buendel.py, tools/nutzer_wahl.py, tools/peil_anker.py"""
import argparse, base64, hashlib, html as _html, json, math, os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

FORMAT = "abweichung_wahl_v3"
# Klasse -> (Tastentext, Alltagssatz). Reihenfolge = Tastenreihenfolge. Daten, kein Sonderfall je Bauteil.
KLASSEN = {"gespiegelt": ("Falsch herum / gespiegelt", "Im Modell ist es seitenverkehrt oder steht auf dem Kopf"),
           "fehlt": ("Fehlt im Modell", "Im Foto ist etwas, das im Modell fehlt"),
           "erfunden": ("Im Modell erfunden", "Im Modell ist etwas, das es im Foto nicht gibt"),
           "form": ("Falsche Form", "Das Teil gibt es, aber es sieht anders aus"),
           "lage": ("Falsche Lage", "Das Teil stimmt, sitzt aber an der falschen Stelle"),
           "ok": ("Modell ist richtig", "Foto und Modell passen hier"),
           "paar_passt_nicht": ("Bildpaar passt nicht", "Foto und Modell zeigen nicht dasselbe (andere Ansicht, anderes Teil, unscharf)")}
UNKLAR = "unklar"                 # 'Kann ich nicht erkennen' (kein Urteil, Fleck bleibt offen)
EXKLUSIV = ("ok", "paar_passt_nicht", UNKLAR)   # schliessen alle anderen Klassen der Stelle aus
# Kreuzfarbe je Fehlerklasse (Nummer = Reihenfolge in KLICK_NOETIG); nur Anzeige
FARBE = {"gespiegelt": "#e00000", "fehlt": "#c000c0", "erfunden": "#ff7a00", "form": "#0060ff", "lage": "#00a040"}
KLICK_NOETIG = ("gespiegelt", "fehlt", "erfunden", "form", "lage")   # diese Klassen brauchen den Tipp auf die Stelle (Peilpunkt)
BREITE = 460                      # px laengste Seite je Bild (zwei Bilder nebeneinander auf dem Handy); nur Anzeige
RAND_ANTEIL = 0.6                 # Ausschnitt = Fleck-Rahmen + so viel seiner Groesse je Seite (wie abweichungsfinder.befund_bild); nur Anzeige
RAND_MIN_PX = 90                  # Originalpixel Mindestrand um den Fleck (Umgebung erkennbar); nur Anzeige
IM_BILD_MIN = 0.9                 # Anteil des projizierten Fleck-Rahmens im Bild, darunter wird das Foto nicht gezeigt (Arbeitswert, Register)
TIEFE_MIN_M = 0.5                 # Kasten-Ecke naeher als das / hinter der Kamera -> Foto nicht gezeigt (Arbeitswert, Register)
SEITE_MAX_BYTES = 1_900_000       # wie ecken_klickseite: Seite < 2 MB, sonst JPEG-Qualitaet runter
TEXT_ART = {"fehlt_kante": "Im Foto ist hier eine Kante, im Modell nicht", "zuviel_kante": "Das Modell hat hier eine Kante, das Foto nicht",
            "versetzt": "Eine Kante im Modell liegt neben der im Foto", "fehlt_umriss": "Im Foto geht der Umriss weiter als im Modell",
            "zuviel_umriss": "Das Modell ragt ueber den Umriss im Foto hinaus", "umriss_innen": "Ein Umriss im Inneren weicht ab",
            "rest_rueckschritt": "Hier passt es schlechter als im letzten Lauf", "kantentiefe": "Eine Kante liegt im Modell zu weit vorn oder hinten"}


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def fleck_ecken(b):
    """Finder-Fleck -> 8 Ecken seines 3D-Kastens (Weltmeter). Ohne Kasten: Wuerfel +-0,5 m um die Mitte (ANNAHME Anzeige, keine Messung). Ohne Mitte: None."""
    k = b.get("kasten")
    if k: a, c = np.asarray(k[0], float), np.asarray(k[1], float)
    elif b.get("mitte"): m = np.asarray(b["mitte"], float); a, c = m - 0.5, m + 0.5
    else: return None
    return np.array([[x, y, z] for x in (a[0], c[0]) for y in (a[1], c[1]) for z in (a[2], c[2])])


def klickbar(b):
    """Fleck mit 3D-Lage und Finder-Fotos, Klasse 'modell' (Fremdobjekt/ungeprueft/Ablauf: kein Paar moeglich). -> (ja, grund)."""
    if b.get("art") == "ungeprueft": return False, "ungeprueft (keine Messzone): " + str(b.get("grund") or "")[:120]
    if (b.get("klasse") or "modell") != "modell": return False, f"Finder-Klasse {b.get('klasse')} (kein Modellfehler)"
    if not b.get("mitte"): return False, "keine 3D-Lage"
    if not isinstance(b.get("fotos"), list) or not b["fotos"]: return False, "keine Finder-Fotos"
    return True, ""


def bildrahmen(K, E):
    """Projizierter Fleck-Kasten -> (x0, y0, x1, y1, Anteil im Bild) in verzeichneten Originalpixeln oder None (Ecke hinter/zu nah an der Kamera)."""
    import ecken_klickseite as KS
    if min(KS._tiefe(K, e) for e in E) < TIEFE_MIN_M: return None
    uv = KS.projiziere(K, E); W, H = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]
    x0, y0 = uv.min(0); x1, y1 = uv.max(0); fl = max((x1 - x0) * (y1 - y0), 1.0)
    ix = max(0.0, min(x1, W) - max(x0, 0)) * max(0.0, min(y1, H) - max(y0, 0))
    return float(x0), float(y0), float(x1), float(y1), ix / fl


def anzeige_fotos(b, fotos, n=1):
    """ANZEIGE-Auswahl fuer die Klickseite (keine Mess-Fotowahl, die steht in tools/fotowahl.py): fotos: [{name, K, pfad, ...}] (nur Finder-Fotos des Flecks). Ganzer Rahmen >= IM_BILD_MIN im Bild; groesste Abbildung zuerst (Diagonale, gedeckelt bei
    halber Bildbreite - ein Fleck, der das Bild fuellt, zeigt keine Umgebung); weitere mit groesstem Blickwinkel zur ersten. -> (gewaehlt, verworfen[(name, grund)])."""
    import ecken_klickseite as KS
    E = fleck_ecken(b); m = np.asarray(b["mitte"], float); ok, weg = [], []
    for f in fotos:
        r = bildrahmen(f["K"], E)
        if r is None: weg.append((f["name"], "Fleck-Kasten hinter/zu nah an der Kamera")); continue
        if r[4] < IM_BILD_MIN: weg.append((f["name"], f"Fleck nur zu {r[4]:.0%} im Bild")); continue
        W = (f["K"].get("bild") or [2 * f["K"]["cx"]])[0]; d = math.hypot(r[2] - r[0], r[3] - r[1])
        C, _ = KS.strahl(f["K"], [f["K"]["cx"], f["K"]["cy"]]); v = C - m; v /= np.linalg.norm(v) + 1e-12
        ok.append((min(d, W / 2.0), f, r, v))
    ok.sort(key=lambda x: -x[0]); aus = ok[:1]
    while len(aus) < n and len(ok) > len(aus):
        rest = [x for x in ok if all(x[1] is not y[1] for y in aus)]
        aus.append(min(rest, key=lambda x: max(float(x[3] @ y[3]) for y in aus)))
    return [dict(x[1], rahmen=x[2][:4]) for x in aus], weg


def ausschnitt_fenster(K, rahmen):
    """Fleck-Rahmen -> Ausschnitt (x0, y0, w, h) in Originalpixeln, im Bild gehalten."""
    W, H = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]; x0, y0, x1, y1 = rahmen
    r = max(RAND_MIN_PX, RAND_ANTEIL * max(x1 - x0, y1 - y0)); a, c = max(0.0, x0 - r), min(float(W), x1 + r); b_, d = max(0.0, y0 - r), min(float(H), y1 + r)
    return a, b_, max(c - a, 8.0), max(d - b_, 8.0)


def strahlen_gitter(K, x0, y0, w, h, ow, oh):
    """Pixelmitten des Anzeigebilds (ow x oh) -> Weltstrahlen (C, D[N,3]); Verzeichnung k1 iterativ wie ecken_klickseite.strahl (vektorisiert)."""
    import cv2
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; u = x0 + (np.arange(ow) + 0.5) * w / ow; v = y0 + (np.arange(oh) + 0.5) * h / oh
    U, V = np.meshgrid(u, v); xd = (U - K["cx"]) / K["f_px"]; yd = (V - K["cy"]) / K["f_px"]; k1 = float(K.get("k1") or 0.0); x, y = xd.copy(), yd.copy()
    for _ in range(25): f_ = 1 + k1 * (x * x + y * y); x, y = xd / f_, yd / f_
    D = np.stack([x, y, np.ones_like(x)], -1).reshape(-1, 3) @ R; D /= np.linalg.norm(D, axis=1, keepdims=True)
    return -R.T @ np.array(K["t"], float), D


def modell_bild(ray, mesh, K, fen, ow, oh):
    """Strahl-Render des Modells fuer GENAU den Fotoausschnitt: Grauschattierung nach Flaechennormale + dunkle Linien an Knick (> 30 Grad) und Tiefensprung.
    -> BGR uint8 (oh, ow, 3). Leer (kein Treffer) = hellgrau."""
    C, D = strahlen_gitter(K, *fen, ow, oh); O = np.repeat(C[None], len(D), 0)
    fid = ray.intersects_first(O, D); hit = fid >= 0; Fn = np.asarray(mesh.face_normals); V0 = np.asarray(mesh.triangles[:, 0])
    n = np.zeros((len(D), 3)); t = np.full(len(D), np.nan)
    n[hit] = Fn[fid[hit]]; den = (D[hit] * n[hit]).sum(1); den[np.abs(den) < 1e-9] = 1e-9; t[hit] = ((V0[fid[hit]] - C) * n[hit]).sum(1) / den
    n[hit] *= -np.sign(den)[:, None]; licht = np.array([0.35, -0.45, 0.82]); licht /= np.linalg.norm(licht)
    g = np.full(len(D), 235.0); g[hit] = 70 + 170 * np.clip(np.abs(n[hit] @ licht), 0, 1); g = g.reshape(oh, ow); N = n.reshape(oh, ow, 3); T = t.reshape(oh, ow); Hh = hit.reshape(oh, ow)
    kante = np.zeros((oh, ow), bool)
    for dy, dx in ((0, 1), (1, 0)):
        a = (slice(0, oh - dy), slice(0, ow - dx)); b = (slice(dy, oh), slice(dx, ow)); beide = Hh[a] & Hh[b]
        kn = beide & ((N[a] * N[b]).sum(2) < math.cos(math.radians(30)))
        ta, tb = np.nan_to_num(T[a], nan=1e9), np.nan_to_num(T[b], nan=1e9); sp = beide & (np.abs(ta - tb) > 0.03 * np.minimum(ta, tb))
        um = Hh[a] != Hh[b]; e = kn | sp | um; kante[a] |= e; kante[b] |= e
    g[kante] = 25
    return np.repeat(g.astype(np.uint8)[:, :, None], 3, 2)


def umriss_zeichnen(bild, K, E, fen, skala):
    """Projizierte Kasten-Ecken -> konvexe Huelle, gelb (mit dunklem Rand) ins Anzeigebild; gleiche Linie im Foto und im Modell."""
    import cv2, ecken_klickseite as KS
    uv = (KS.projiziere(K, E) - [fen[0], fen[1]]) * skala; hull = cv2.convexHull(uv.astype(np.float32)).astype(np.int32)
    cv2.polylines(bild, [hull], True, (0, 0, 0), 5, cv2.LINE_AA); cv2.polylines(bild, [hull], True, (0, 230, 255), 3, cv2.LINE_AA)


def _jpg(bild, q):
    import cv2
    return base64.b64encode(cv2.imencode(".jpg", bild, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tobytes()).decode()


def paar_bauen(f, b, ray, mesh, q=78):
    """-> dict(foto, foto_b64, modell_b64, w, h, x0, y0, skala, ...) Foto links/Modell rechts, gleiche Kamera und gleicher Ausschnitt."""
    import cv2
    K = f["K"]; im = cv2.imread(f["pfad"])
    if im is None: return None
    WK = (K.get("bild") or [2 * K["cx"]])[0]; sf = im.shape[1] / float(WK); fen = ausschnitt_fenster(K, f["rahmen"]); s = BREITE / max(fen[2], fen[3])
    ow, oh = max(8, int(round(fen[2] * s))), max(8, int(round(fen[3] * s)))
    crop = im[int(fen[1] * sf):int(math.ceil((fen[1] + fen[3]) * sf)), int(fen[0] * sf):int(math.ceil((fen[0] + fen[2]) * sf))]
    fb = cv2.resize(crop, (ow, oh), interpolation=cv2.INTER_AREA); mb = modell_bild(ray, mesh, K, fen, ow, oh) if ray is not None else np.full((oh, ow, 3), 235, np.uint8)
    E = fleck_ecken(b)
    for x in (fb, mb): umriss_zeichnen(x, K, E, fen, s)
    return dict(foto=f["name"], foto_sha256=_sha(f["pfad"]), kamera_sha256=f.get("kamera_sha256"), w=ow, h=oh, x0=round(fen[0], 2), y0=round(fen[1], 2), skala=s,
                foto_b64=_jpg(fb, q), modell_b64=_jpg(mb, q))


def alltag(b):
    """Alltagssatz je Fleck: Seite, Hoehe, was der Finder sieht (TEXT_ART), Bauteil nur klein."""
    s = f"{b['seite']}seite, " if b.get("seite") and b["seite"] != "Innen" else ("innen (im Grundriss), " if b.get("seite") == "Innen" else "")
    return dict(kopf=f"Stelle {b['id']}: {s}ca. {b['mitte'][2]:.0f} m hoch", satz=TEXT_ART.get(b.get("art"), "Hier weicht das Modell vom Foto ab") + ".",
                technik=f"Finder #{b['id']} {b.get('art')} {str(b.get('bauteil') or '')[:40]} Schwere {b.get('schwere')}")


def kameras_laden(od, fd, namen):
    """Finder-Fotonamen -> [{name, K, pfad, kamera_sha256}] (fehlende K-Datei/Foto = verworfen mit Grund, nie still)."""
    import cv2, ecken_klickseite as KS
    out, weg = [], []
    for n in namen:
        try: f = KS.fotos_aus_namen(os.path.join(od, "messprotokoll"), fd, [n])[0]
        except (OSError, ValueError, KeyError) as x: weg.append((n, f"nicht ladbar: {type(x).__name__}")); continue
        rv = np.asarray(f["K"].get("rahmen_verschiebung") or [0, 0, 0], float)     # Kamera im verschobenen Rahmen (wie abweichungsfinder): R(X+rv)+t
        if np.abs(rv).max() > 0: f["K"] = dict(f["K"], t=(np.asarray(f["K"]["t"], float) + cv2.Rodrigues(np.array(f["K"]["rvec"], float))[0] @ rv).tolist())
        out.append(f)
    return out, weg


def seite_html(flecken, seite_id, titel, lauf):
    D = dict(format=FORMAT, seite_id=seite_id, lauf=lauf, klassen=[[k, v[0], v[1]] for k, v in KLASSEN.items()], klick_noetig=list(KLICK_NOETIG), exklusiv=list(EXKLUSIV), unklar=UNKLAR,
             farbe=FARBE, flecken=flecken)
    return (SEITE.replace("__TITEL__", _html.escape(titel)).replace("__SUCHE__", "Klickseite Abweichung Finder-Fleck Foto Modell gespiegelt fehlt erfunden Form Lage Bildpaar Notiz Mehrfachwahl Nutzerwahl Tipp-Menue Strich Rahmen gemerkt localStorage abweichung_wahl_v3")
            .replace("__DATEN__", json.dumps(D, ensure_ascii=False).replace("</", "<\\/")))


def seite_bauen(flecken, aus, lauf="", titel="Was ist hier falsch?"):
    """flecken: [{id, kopf, satz, technik, paare:[paar_bauen()]}] -> HTML-Datei; -> dict(seite_id, bytes)."""
    sid = hashlib.sha1(json.dumps([[f["id"], [p["foto"] for p in f["paare"]]] for f in flecken]).encode()).hexdigest()[:12]
    h = seite_html(flecken, sid, titel, lauf)
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True); open(aus, "w", encoding="utf-8").write(h)
    return dict(seite_id=sid, bytes=os.path.getsize(aus))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--finder", required=True); ap.add_argument("--objekt", required=True); ap.add_argument("--stl"); ap.add_argument("--max", type=int, default=24)
    ap.add_argument("--ids", default="", help="diese Fleck-ids zusaetzlich (Komma)"); ap.add_argument("--seiten", default="", help="alle Flecken dieser Seiten zusaetzlich (z. B. Innen)")
    ap.add_argument("--je_seite", type=int, default=8); ap.add_argument("--n_fotos", type=int, default=1); ap.add_argument("--fotos"); ap.add_argument("--aus_ordner", required=True)
    ap.add_argument("--praefix", default="abweichung"); ap.add_argument("--lauf", default="")
    a = ap.parse_args(argv)
    try: F = json.load(open(a.finder)); obj = json.load(open(a.objekt))
    except (OSError, ValueError) as x: print("ABWEICHUNG-KLICK FEHLER:", x); return 2
    od = os.path.dirname(os.path.abspath(a.objekt)); fd = a.fotos or os.path.join(os.path.dirname(os.path.dirname(od)), obj.get("fotos_dir", ""))
    import ecken_klickseite as KS
    stl = a.stl or KS.stl_finden(a.objekt); ray = mesh = None
    if stl:
        import fotokanten_tor as FK, trimesh
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        m_ = FK.stl_laden(stl, 87 / 1000.0); mesh = trimesh.Trimesh(m_.vertices, m_.faces, process=False); ray = RayMeshIntersector(mesh)
    else: print("ABWEICHUNG-KLICK WARNUNG: kein STL -> Modellbild leer (Seite nur mit Vorsicht)")
    B = sorted(F.get("befunde") or [], key=lambda b: -(b.get("schwere") or 0)); ids = {int(x) for x in a.ids.split(",") if x.strip()}; seiten = {s for s in a.seiten.split(",") if s}
    gut, ohne = [], []
    for b in B:
        ok, g = klickbar(b)
        if not ok: ohne.append(dict(id=b.get("id"), grund=g)); continue
        gut.append(b)
    wahl = gut[:a.max] + [b for b in gut[a.max:] if b["id"] in ids or b.get("seite") in seiten]
    for i in sorted(ids - {b["id"] for b in wahl}): print(f"ABWEICHUNG-KLICK Fleck {i}: nicht klickbar ({next((o['grund'] for o in ohne if o['id'] == i), 'nicht im Finder')})")
    print(f"ABWEICHUNG-KLICK {len(gut)} klickbare Flecken von {len(B)}, Seite fuer {len(wahl)}; nicht klickbar {len(ohne)}")
    fl, man = [], {}
    for b in wahl:
        fotos, weg = kameras_laden(od, fd, b["fotos"]); g, weg2 = anzeige_fotos(b, fotos, a.n_fotos)
        paare = [p for p in (paar_bauen(f, b, ray, mesh) for f in g) if p]
        if not paare: ohne.append(dict(id=b["id"], grund=f"kein Foto zeigt den ganzen Fleck ({len(weg) + len(weg2)} verworfen: {'; '.join(x[1] for x in (weg + weg2)[:3])})")); continue
        t = alltag(b); fl.append(dict(id=b["id"], **t, paare=paare))
        man[str(b["id"])] = dict(art=b.get("art"), seite=b.get("seite"), bauteil=b.get("bauteil"), schwere=b.get("schwere"), mitte=b["mitte"], kasten=b.get("kasten"),
                                 fotos=[dict(name=p["foto"], K=next(f["K"] for f in g if f["name"] == p["foto"]), foto_sha256=p["foto_sha256"], kamera_sha256=p["kamera_sha256"],
                                             x0=p["x0"], y0=p["y0"], skala=p["skala"], w=p["w"], h=p["h"]) for p in paare])
        print(f"ABWEICHUNG-KLICK #{b['id']} {b.get('art')} {b.get('seite')}: {len(paare)} Paar(e) aus {len(fotos)} Finder-Fotos ({paare[0]['foto'][:40]})")
    os.makedirs(a.aus_ordner, exist_ok=True); seiten_aus = []
    for i in range(0, len(fl), a.je_seite):
        teil = fl[i:i + a.je_seite]; aus = os.path.join(a.aus_ordner, f"{a.praefix}_{i // a.je_seite + 1}.html")
        r = seite_bauen(teil, aus, a.lauf or os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(a.finder))))))
        if r["bytes"] > SEITE_MAX_BYTES: print(f"ABWEICHUNG-KLICK WARNUNG {aus}: {r['bytes'] / 1e6:.1f} MB > {SEITE_MAX_BYTES / 1e6:.1f} MB (--je_seite kleiner)")
        seiten_aus.append(dict(datei=aus, seite_id=r["seite_id"], bytes=r["bytes"], flecken=[f["id"] for f in teil])); print(f"ABWEICHUNG-KLICK Seite {aus} ({r['bytes'] / 1024:.0f} kB): {[f['id'] for f in teil]}")
    M = dict(format="abweichung_klick_manifest_v1", werkzeug="tools/abweichung_klickseite.py", finder=os.path.abspath(a.finder), objekt=os.path.abspath(a.objekt), stl=stl,
             stl_sha1=F.get("stl_sha1"), seiten=seiten_aus, flecken=man, ohne_seite=ohne)
    mp = os.path.join(a.aus_ordner, f"{a.praefix}_manifest.json"); json.dump(M, open(mp, "w"), indent=1, ensure_ascii=False)
    print(f"ABWEICHUNG-KLICK {len(fl)} Flecken auf {len(seiten_aus)} Seite(n), {len(ohne)} ohne Seite -> {mp}"); return 0 if fl else 2


SEITE = r"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITEL__</title><meta name="claude:search" content="__SUCHE__">
<style>
body{font-family:system-ui,sans-serif;margin:0;padding:10px;background:#f4f1ea;color:#222;font-size:18px}
h1{font-size:24px;margin:4px 0 8px}.anl{background:#fff8d6;border:2px solid #d4b106;border-radius:10px;padding:10px;font-size:18px;margin-bottom:10px}
.anl ol{margin:6px 0 0 0;padding-left:24px}.anl li{margin:4px 0}.gelb{display:inline-block;width:22px;height:14px;border:3px solid #ffe600;outline:2px solid #000;vertical-align:middle}
.kreuz{color:#e00;font-weight:bold}#stand{position:sticky;top:0;background:#2b6cb0;color:#fff;font-weight:bold;padding:8px 10px;border-radius:8px;z-index:5;font-size:17px}
#stand.warn{background:#b00}
.fleck{background:#fff;border-radius:12px;padding:10px;margin:14px 0;box-shadow:0 1px 4px #0003;border:3px solid transparent}.fleck.fertig{border-color:#2f855a}
.kopf{font-size:21px;font-weight:bold}.satz{font-size:18px;margin:4px 0 8px}.technik{font-size:13px;color:#777;margin-top:6px}
.modus{display:flex;gap:6px;align-items:center;flex-wrap:wrap;font-size:15px;margin:4px 0}.modus button{font-size:16px;padding:8px 10px;min-height:44px;border-radius:10px;border:2px solid #345;background:#fff}
.modus button.an{background:#2b6cb0;color:#fff;border-color:#2b6cb0}
.paar{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:6px 0}.paar .lab{font-size:15px;font-weight:bold;text-align:center;line-height:1.6}
.box{position:relative;line-height:0}.box img{width:100%;height:auto;display:block;border-radius:6px}.box canvas{position:absolute;left:0;top:0;width:100%;height:100%;touch-action:manipulation}
.marken{margin:6px 0;font-size:16px}.marken button{font-size:16px;padding:8px 10px;margin:3px;border-radius:18px;border:3px solid #ccc;background:#fff;min-height:44px}
.ex{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px;margin-top:8px}.ex button{font-size:16px;padding:10px 6px;min-height:56px;border-radius:12px;border:2px dashed #345;background:#e8eef5;line-height:1.15}
.ex button.an{background:#2f855a;color:#fff;border-style:solid}
textarea.notiz{height:56px;font-family:system-ui,sans-serif;font-size:16px}
.hinweis{color:#b00;font-weight:bold;min-height:20px;margin-top:6px}
.ende{background:#fff;border-radius:12px;padding:12px;margin:18px 0}button.gross{font-size:20px;padding:14px;width:100%;min-height:56px;border-radius:12px;border:0;background:#2f855a;color:#fff}
button.weg{font-size:15px;padding:10px;width:100%;min-height:44px;border-radius:10px;border:2px solid #b00;background:#fff;color:#b00;margin-top:10px}
textarea{width:100%;height:120px;font-family:monospace;font-size:12px;margin-top:8px}
#menu{position:fixed;inset:0;background:#0007;z-index:20;display:flex;align-items:flex-end;justify-content:center}#menu[hidden]{display:none}
#menu .blatt{background:#fff;width:100%;max-width:560px;border-radius:18px 18px 0 0;padding:14px 12px 18px;box-shadow:0 -4px 16px #0005}
#menu .mkopf{font-size:24px;font-weight:bold}#menu .msatz{font-size:15px;color:#555;margin:2px 0 10px}
#menu .mt button{display:block;width:100%;font-size:20px;text-align:left;padding:12px 12px 12px 16px;min-height:62px;margin:6px 0;border-radius:12px;border:2px solid #345;border-left-width:14px;background:#f6f8fb;line-height:1.2}
#menu .mt button small{display:block;font-size:14px;color:#444}#menu button.mab{width:100%;font-size:18px;min-height:52px;margin-top:6px;border-radius:12px;border:2px solid #999;background:#eee}
</style></head><body>
<h1>__TITEL__</h1>
<div class="anl"><b>So geht es (je Bild-Paar):</b><ol>
<li>Links ist das <b>Foto</b>, rechts das <b>Modell</b> - aus genau derselben Sicht. Die Stelle, die der Computer fuer falsch haelt, ist <span class="gelb"></span> <b>gelb umrandet</b>.</li>
<li><b>Tippe im Foto (oder im Modell) auf das, was nicht stimmt.</b> Es oeffnet sich ein Menue <b>"Was ist das?"</b> - dort den Fehler waehlen. Es erscheint ein <span class="kreuz">Kreuz mit Nummer</span> in der Farbe des Fehlers, in beiden Bildern. Mehrere Fehler: einfach mehrmals tippen.</li>
<li>Statt Tippen geht auch <b>Zeichnen</b>: ueber den Bildern "Strich" oder "Rahmen" waehlen und mit dem Finger ueber die Stelle fahren.</li>
<li>Ohne Tippen: <b>Modell ist richtig</b>, <b>Bildpaar passt nicht</b> (Foto und Modell zeigen nicht dasselbe) oder <b>Kann ich nicht erkennen</b>.</li>
<li>Wenn du willst: ins <b>Notizfeld</b> schreiben, was dir auffaellt. Eine Markierung loeschen: ihre Taste unter den Bildern antippen.</li>
<li>Alles wird <b>im Browser gemerkt</b> (auch nach Neuladen). Ganz unten: <b>Text kopieren</b> und an Claude schicken - er enthaelt immer alle Stellen.</li></ol></div>
<div id="stand"></div><div id="liste"></div>
<div class="ende"><button class="gross" id="kop">Text kopieren</button><div class="hinweis" id="msg"></div><textarea id="ta" readonly placeholder="Hier erscheint der Text."></textarea>
<button class="weg" id="weg">Alle Eingaben dieser Seite loeschen</button></div>
<div id="menu" hidden><div class="blatt"><div class="mkopf">Was ist das?</div><div class="msatz" id="msatz"></div><div class="mt" id="mt"></div><button class="mab" id="mab">Abbrechen</button></div></div>
<script>
const D=__DATEN__;const KT=Object.fromEntries(D.klassen.map(k=>[k[0],k[1]]));const KS=Object.fromEntries(D.klassen.map(k=>[k[0],k[2]]));
const SCHL='abweichung_wahl:'+D.seite_id;const ART={tipp:'Tipp',strich:'Strich',rahmen:'Rahmen'};let W={},gemerkt=null,merkFehler=false,PEND=null,ZUG=null;
try{const x=JSON.parse(localStorage.getItem(SCHL)||'null');if(x&&x.W&&x.seite_id===D.seite_id){W=x.W;gemerkt=x.zeit}}catch(e){merkFehler=true}
function merken(){gemerkt=new Date().toISOString();try{localStorage.setItem(SCHL,JSON.stringify({seite_id:D.seite_id,lauf:D.lauf,zeit:gemerkt,W:W}));merkFehler=false}catch(e){merkFehler=true}}
function st(f){const w=W[f.id]||(W[f.id]={});if(!Array.isArray(w.marken))w.marken=[];if(w.exkl===undefined)w.exkl=null;if(typeof w.notiz!=='string')w.notiz='';if(!w.modus)w.modus='tipp';return w}
function beurteilt(f){const w=st(f);return w.marken.length>0||!!w.exkl}
function uhr(t){const d=new Date(t);return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')}
function stand(){const n=D.flecken.filter(beurteilt).length;const s=document.getElementById('stand');s.classList.toggle('warn',merkFehler);
 s.textContent=n+' von '+D.flecken.length+' Stellen beurteilt - '+(merkFehler?'NICHT gemerkt (Browser sperrt Speicher): vor dem Schliessen Text kopieren!':(gemerkt?'gemerkt '+uhr(gemerkt):'noch nichts gemerkt'))}
function art(m){return m.strich?'strich':(m.rahmen?'rahmen':'tipp')}
function punkt(m){if(m.rahmen){const r=m.rahmen;return[(r[0]+r[2])/2,(r[1]+r[3])/2]}if(m.strich){const P=m.strich;if(P.length===1)return P[0];let L=0,x=0,y=0;
 for(let i=1;i<P.length;i++){const l=Math.hypot(P[i][0]-P[i-1][0],P[i][1]-P[i-1][1]);L+=l;x+=l*(P[i][0]+P[i-1][0])/2;y+=l*(P[i][1]+P[i-1][1])/2}return L>0?[x/L,y/L]:P[0]}return m.px}
const r1=v=>Math.round(v*10)/10;
function linie(g,col,lw,fn){[['#fff',lw+3],[col,lw]].forEach(([c,l])=>{g.strokeStyle=c;g.lineWidth=l;g.lineJoin='round';g.lineCap='round';g.beginPath();fn();g.stroke()})}
function marke(g,c,p,m,nr,vor){const col=vor?'#ffe600':(D.farbe[m.klasse]||'#e00');const S=q=>[(q[0]-p.x0)*p.skala,(q[1]-p.y0)*p.skala];const lw=Math.max(3,c.width/120),r=Math.max(10,c.width/28);
 g.setLineDash(vor?[8,6]:[]);const [x,y]=S(punkt(m));
 if(m.strich)linie(g,col,lw,()=>m.strich.forEach((q,i)=>{const s=S(q);i?g.lineTo(s[0],s[1]):g.moveTo(s[0],s[1])}));
 else if(m.rahmen){const a=S([m.rahmen[0],m.rahmen[1]]),b=S([m.rahmen[2],m.rahmen[3]]);linie(g,col,lw,()=>g.rect(a[0],a[1],b[0]-a[0],b[1]-a[1]))}
 else linie(g,col,lw,()=>{g.moveTo(x-r,y-r);g.lineTo(x+r,y+r);g.moveTo(x+r,y-r);g.lineTo(x-r,y+r);g.moveTo(x+r*1.3,y);g.arc(x,y,r*1.3,0,7)});
 g.setLineDash([]);if(nr){const fs=Math.round(r*1.6);g.font='bold '+fs+'px system-ui';g.lineWidth=4;g.strokeStyle='#fff';g.strokeText(nr,x+r*1.25,y-r*1.1);g.fillStyle=col;g.fillText(nr,x+r*1.25,y-r*1.1)}}
function zeichne(f){const w=st(f);f.paare.forEach((p,i)=>['f','m'].forEach(s=>{const c=document.getElementById('c'+s+f.id+'_'+i);const g=c.getContext('2d');g.clearRect(0,0,c.width,c.height);
 w.marken.forEach((m,j)=>{if(m.paar===i)marke(g,c,p,m,String(j+1),false)});
 if(PEND&&PEND.f===f&&PEND.m.paar===i)marke(g,c,p,PEND.m,'?',true);
 if(ZUG&&ZUG.f===f&&ZUG.i===i&&ZUG.pts.length>1)marke(g,c,p,ZUG.modus==='rahmen'?{rahmen:rahmenAus(ZUG.pts)}:{strich:ZUG.pts},'',true)}))}
function zeige(f){const w=st(f);const el=document.getElementById('fl'+f.id);
 el.querySelectorAll('.modus button').forEach(b=>b.classList.toggle('an',b.dataset.mod===w.modus));
 f.paare.forEach((p,i)=>['f','m'].forEach(s=>{document.getElementById('c'+s+f.id+'_'+i).style.touchAction=w.modus==='tipp'?'manipulation':'none'}));
 const M=document.getElementById('mk'+f.id);
 M.innerHTML=w.marken.length?w.marken.map((m,j)=>'<button data-j="'+j+'" style="border-color:'+D.farbe[m.klasse]+'"><b style="color:'+D.farbe[m.klasse]+'">'+(j+1)+'</b> '+KT[m.klasse]+' ('+ART[art(m)]+') &#10005;</button>').join(''):'';
 M.querySelectorAll('button[data-j]').forEach(b=>b.onclick=()=>{const j=+b.dataset.j;if(confirm('Markierung '+(j+1)+' ('+KT[w.marken[j].klasse]+') loeschen?')){w.marken.splice(j,1);merken();zeige(f)}});
 el.querySelectorAll('.ex button').forEach(b=>b.classList.toggle('an',w.exkl===b.dataset.x));
 const n=document.getElementById('n'+f.id);if(document.activeElement!==n)n.value=w.notiz;
 el.classList.toggle('fertig',beurteilt(f));zeichne(f);stand()}
function koord(c,p,ev){const r=c.getBoundingClientRect();const x=(ev.clientX-r.left)*c.width/r.width,y=(ev.clientY-r.top)*c.height/r.height;return [r1(p.x0+x/p.skala),r1(p.y0+y/p.skala)]}
function rahmenAus(P){const u=P.map(q=>q[0]),v=P.map(q=>q[1]);return [Math.min(...u),Math.min(...v),Math.max(...u),Math.max(...v)]}
function duenn(P,n){if(P.length<=n)return P;const o=[];for(let i=0;i<n-1;i++)o.push(P[Math.round(i*(P.length-1)/(n-1))]);o.push(P[P.length-1]);return o}
function menuAuf(f,m){PEND={f:f,m:m};document.getElementById('msatz').textContent='Stelle '+f.id+' - '+ART[art(m)]+' im '+(m.quelle==='m'?'Modell':'Foto')+'. Was stimmt hier nicht?';
 const T=document.getElementById('mt');T.innerHTML=D.klick_noetig.map(k=>'<button data-k="'+k+'" style="border-left-color:'+D.farbe[k]+'">'+KT[k]+'<small>'+KS[k]+'</small></button>').join('');
 T.querySelectorAll('button[data-k]').forEach(b=>b.onclick=()=>waehle(b.dataset.k));document.getElementById('menu').hidden=false;zeichne(f)}
function menuZu(){const f=PEND&&PEND.f;PEND=null;document.getElementById('menu').hidden=true;if(f)zeichne(f)}
function waehle(k){if(!PEND)return;const f=PEND.f,w=st(f);const m=Object.assign({},PEND.m,{klasse:k});delete m.quelle;
 const sig=x=>JSON.stringify([x.klasse,x.paar,x.px||null,x.strich||null,x.rahmen||null]);
 if(!w.marken.some(x=>sig(x)===sig(m)))w.marken.push(m);if(w.exkl){w.exkl=null}menuZu();merken();zeige(f)}
function exWahl(f,x){const w=st(f);if(w.exkl===x){w.exkl=null}else{if(w.marken.length&&!confirm('"'+KT[x]+'" loescht die '+w.marken.length+' Markierung(en) dieser Stelle. Weiter?'))return;w.marken=[];w.exkl=x}merken();zeige(f)}
const L=document.getElementById('liste');
D.flecken.forEach(f=>{const d=document.createElement('div');d.className='fleck';d.id='fl'+f.id;
 let h='<div class="kopf">'+f.kopf+'</div><div class="satz">Computer meint: '+f.satz+'</div>';
 h+='<div class="modus">Finger im Bild: <button data-mod="tipp">Tippen</button><button data-mod="strich">Strich</button><button data-mod="rahmen">Rahmen</button></div>';
 f.paare.forEach((p,i)=>{h+='<div class="paar"><div><div class="lab">Foto</div><div class="box"><img src="data:image/jpeg;base64,'+p.foto_b64+'"><canvas id="cf'+f.id+'_'+i+'" width="'+p.w+'" height="'+p.h+'"></canvas></div></div>'+
  '<div><div class="lab">Modell</div><div class="box"><img src="data:image/jpeg;base64,'+p.modell_b64+'"><canvas id="cm'+f.id+'_'+i+'" width="'+p.w+'" height="'+p.h+'"></canvas></div></div></div>'});
 h+='<div class="marken" id="mk'+f.id+'"></div><div class="ex">'+D.exklusiv.map(x=>'<button data-x="'+x+'">'+(x===D.unklar?'Kann ich nicht erkennen':KT[x])+'</button>').join('')+'</div>';
 h+='<textarea class="notiz" id="n'+f.id+'" placeholder="Notiz (freiwillig): was faellt dir hier auf?"></textarea><div class="technik">'+f.technik+' | Foto '+f.paare.map(p=>p.foto).join(', ')+'</div>';
 d.innerHTML=h;L.appendChild(d);
 d.querySelectorAll('.modus button').forEach(b=>b.onclick=()=>{st(f).modus=b.dataset.mod;merken();zeige(f)});
 d.querySelectorAll('.ex button').forEach(b=>b.onclick=()=>exWahl(f,b.dataset.x));
 document.getElementById('n'+f.id).addEventListener('input',ev=>{st(f).notiz=ev.target.value;merken();stand()});
 f.paare.forEach((p,i)=>['f','m'].forEach(s=>{const c=document.getElementById('c'+s+f.id+'_'+i);
  c.addEventListener('click',ev=>{if(st(f).modus!=='tipp')return;menuAuf(f,{paar:i,px:koord(c,p,ev),quelle:s})});
  c.addEventListener('pointerdown',ev=>{const w=st(f);if(w.modus==='tipp')return;ev.preventDefault();try{c.setPointerCapture(ev.pointerId)}catch(e){}
   ZUG={f:f,i:i,c:c,s:s,modus:w.modus,pts:[koord(c,p,ev)],weg:0,lx:ev.clientX,ly:ev.clientY}});
  c.addEventListener('pointermove',ev=>{if(!ZUG||ZUG.c!==c)return;ev.preventDefault();const dd=Math.hypot(ev.clientX-ZUG.lx,ev.clientY-ZUG.ly);if(dd<3)return;
   ZUG.weg+=dd;ZUG.lx=ev.clientX;ZUG.ly=ev.clientY;ZUG.pts.push(koord(c,p,ev));zeichne(f)});
  const ende=ev=>{if(!ZUG||ZUG.c!==c)return;const z=ZUG;ZUG=null;if(ev.type==='pointercancel'){zeichne(f);return}
   const m=z.weg<10?{paar:i,px:z.pts[0]}:(z.modus==='rahmen'?{paar:i,rahmen:rahmenAus([z.pts[0],z.pts[z.pts.length-1]])}:{paar:i,strich:duenn(z.pts,64)});m.quelle=s;menuAuf(f,m)};
  c.addEventListener('pointerup',ende);c.addEventListener('pointercancel',ende)}));
 zeige(f)});
document.getElementById('mab').onclick=menuZu;document.getElementById('menu').addEventListener('click',ev=>{if(ev.target.id==='menu')menuZu()});
function exportJson(){const wahlen=[],offen=[],notizen={};D.flecken.forEach(f=>{const w=st(f);if(w.notiz.trim())notizen[f.id]=w.notiz.trim();
 if(w.exkl){wahlen.push({fleck:f.id,klasse:w.exkl,foto:null,pixel:null,foto_sha256:null,kamera_sha256:null});return}
 if(!w.marken.length){offen.push(f.id);return}
 w.marken.forEach(m=>{const p=f.paare[m.paar];const e={fleck:f.id,klasse:m.klasse,foto:p.foto,pixel:punkt(m).map(r1),foto_sha256:p.foto_sha256,kamera_sha256:p.kamera_sha256};
  if(m.strich)e.strich=m.strich.map(q=>q.map(r1));if(m.rahmen)e.rahmen=m.rahmen.map(r1);wahlen.push(e)})});
 return {format:D.format,seite_id:D.seite_id,lauf:D.lauf,zeit:new Date().toISOString(),alle_stellen:true,gemerkt:gemerkt,wahlen:wahlen,offen:offen,ohne_tipp:[],notizen:notizen}}
// Haken fuer Probe/Screenshot (eigene Namen: Funktionsdeklarationen SIND window-Eigenschaften, gleicher Name = Endlosrekursion)
window.exportJson=exportJson;window.D_=D;const FID=id=>D.flecken.find(x=>x.id===id);window.menuFuer=(id,m)=>menuAuf(FID(id),m);window.waehleKlasse=waehle;
window.markeSetzen=(id,m,k)=>{menuAuf(FID(id),m);waehle(k)};window.exFuer=(id,x)=>exWahl(FID(id),x);
document.getElementById('weg').onclick=()=>{if(!confirm('Wirklich ALLE Eingaben dieser Seite loeschen?'))return;W={};gemerkt=null;try{localStorage.removeItem(SCHL)}catch(e){}D.flecken.forEach(zeige)};
document.getElementById('kop').onclick=()=>{const X=exportJson();const t=JSON.stringify(X);const ta=document.getElementById('ta'),m=document.getElementById('msg');ta.value=t;ta.focus();ta.select();let ok=false;
 const info=' ('+X.wahlen.length+' Markierungen, alle '+D.flecken.length+' Stellen der Seite'+(X.offen.length?', offen: '+X.offen.join(', '):'')+')';
 try{ok=document.execCommand('copy')}catch(x){}if(!ok&&navigator.clipboard){navigator.clipboard.writeText(t).then(()=>{m.textContent='Text kopiert'+info},()=>{m.textContent='Kopieren gesperrt: Text markieren und kopieren'+info})}else m.textContent=(ok?'Text kopiert':'Kopieren gesperrt: Text markieren und kopieren')+info};
stand();
</script></body></html>"""

if __name__ == "__main__":
    sys.exit(main())
