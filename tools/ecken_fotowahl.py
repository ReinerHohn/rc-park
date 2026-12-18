"""Fotowahl je Stelle fuer Ecken-Erkenner (Claude/Codex) - 13.12.2026, Plan F. Damit beide DIESELBEN, frei sehenden Fotos beurteilen.
Je Stelle (stellen_blind.json: id, zentrum, rh, rv) die Fotos der Kurzkette, die den Fensterpunkt im Bild (mit Rand) sehen, deren Sehstrahl vom Modell-STL nicht
vor dem Punkt geschnitten wird (ecken_peilung.sicht_frei) und deren Blickwinkel zur Wandnormalen < 80 Grad ist. Daraus eine Auswahl mit grosser Blickspreizung.
Aufruf: tools/py tools/ecken_fotowahl.py <objekt.json> <stellen_blind.json> <stl> --aus <fotowahl.json> [--protokoll <ordner>] [--nur S01,S02] [--n 8]
  Beispiel Kurzkette 20261213_003812: objekt.json/messprotokoll/STL liegen unter /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/repo/modelle/...
Verwandt: tools/ecken_peilung.py (sicht_frei, Verdeckungspruefung), tools/ecken_peilung_tor.py. Vorlaeufer: Zweig ecken-richtung-1213 (verdeckt_frei).
Ausgabe-JSON: {"stellen": {ID: {n_im_bild, n_frei, n_verdeckt, n_streifend, fotos: [{name, az, el, blick_grad_zur_normale, abstand_m}], spreizung_grad, beurteilbar, grund}}, "kopf": Zaehlung}.
beurteilbar = >= MIN_FREI freie Fotos UND Auswahl-Spreizung >= MIN_SPREIZ_WAHL Grad. Peilung/Kette/Finder werden nicht beruehrt. rc 0."""
import sys, os, json, math, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ecken_peilung as EP

MIN_FREI = 5          # Fotos je Stelle mind. (Auftrag Plan F 13.12.: >= 5 freie Fotos; CLAUDE.md Formfamilie aus >= 3, hier 5 fuer Ja/Nein-Urteil mit Reserve)
MIN_SPREIZ_WAHL = 30.0  # Grad Blickspreizung der Auswahl (groesster Winkel zweier Sehstrahlen am Punkt), "falls moeglich" - sonst Grund im JSON
SPREIZ_RELEVANZ_GRAD = 20.0  # Relevanzwahl: Mindestwinkel zweier gewaehlter Sehstrahlen am Punkt (Auftrag 14.12.); Arbeitswert (Register)
POOL_LAGE = 16       # Stufengroesse des Lagebeleg-Pools (freie Fotos nach Relevanz, je Stufe so viele; Halt sobald N_LAGE_MAX belegte mit Spreizung da). Auftrag 14.12.2026 "12-16 Fotos"; Laufzeit je Foto ~1 s. Arbeitswert (Register)
N_LAGE_MAX = 5       # bis zu so viele belegte Fotos in der Hauptliste der Klickseite (Auftrag 14.12.2026). Arbeitswert (Register)
WEITERE_MAX = 4      # so viele Fotos ohne Lagebeleg hoechstens in der eingeklappten Notfall-Liste. Arbeitswert (Register)
MIN_BELEGT = 2       # weniger belegte Fotos -> roter Hinweis, Notfall-Liste freigegeben (zwei Fotos = kleinste Triangulation/Zwei-Klick-Basis, frei_min_fotos)
DOPPEL_M = 0.5       # m: Standorte naeher als das zaehlen einmal (gleiche Idee wie anschlussdach_mass.DOPPEL_M)


WAENDE_MIN = 2        # Web-/Verfeinerungsposen (kamera_verfeinern): mind. so viele Wandebenen mit >= WAND_INLIER_MIN Inliern; an nur einer Ebene sind Abstand und Brennweite nicht trennbar. Arbeitswert (Register)
WAND_INLIER_MIN = 50  # Inlier je Wandebene, ab denen die Ebene die Pose mitbelegt. Arbeitswert (Register)
REST_MAX_PX = 4.0     # Restfehler (rest_px_median) einer Verfeinerungspose in Originalpixeln; 75-%-Quantil der 86 Verfeinerungsposen im Pool 3,95 px. Arbeitswert (Register)
BEOB_MIN = 150        # SfM-Beobachtungen ohne Guteklasse (Handy-Zusatz); unter 150 gilt 'schlecht' (kamera_kanten_guete.py). Arbeitswert (Register)


def herkunft(name):
    """Herkunft aus dem Namenspraefix: eigen (Handy/Eigenfoto), web (commons/openverse/dl_/online/netz), video, sonst eigen (IMG_...). Nie allein Ausschlussgrund."""
    n = name.lower()
    if n.startswith("video"): return "video"
    if n.startswith(("commons", "dl_", "openverse", "online", "netz")): return "web"
    return "eigen"


def pose_guete(K):
    """Posenguete aus der K-Datei -> (ok, Grund oder '', Werte). Belegt wird die Pose, nicht die Herkunft:
    SfM-Klasse 'schlecht' raus; Buendelpose (gut/grob) und Zusatz mit >= BEOB_MIN Beobachtungen ok; Verfeinerungspose (rest_px_median) nur mit >= WAENDE_MIN belegten
    Wandebenen und Restfehler <= REST_MAX_PX; ganz ohne Beleg raus (Regel 08.12. 'unbewertet = keine belegte Pose')."""
    sg = K.get("sfm_guete") or {}; kl = sg.get("klasse"); w = dict(klasse=kl, n_beob=sg.get("n_beob"), rest_px=K.get("rest_px_median"))
    if str(kl) == "schlecht": w["art"] = "SfM-Guete schlecht"; return False, "SfM-Guete schlecht", w
    if kl in ("gut", "grob"): return True, "", w
    if K.get("rest_px_median") is not None:
        wd = [int(v) for v in (K.get("inlier_je_wand") or {}).values()]; w["waende"] = sum(1 for v in wd if v >= WAND_INLIER_MIN); w["inlier"] = sum(wd)
        if w["waende"] < WAENDE_MIN: w["art"] = f"Pose nur an {w['waende']} Wand belegt"; return False, f"Pose nur an {w['waende']} Wand belegt (Inlier je Wand {sorted(wd, reverse=True)[:3]})", w
        if float(K["rest_px_median"]) > REST_MAX_PX: w["art"] = f"Restfehler > {REST_MAX_PX} px"; return False, f"Restfehler {float(K['rest_px_median']):.1f} px > {REST_MAX_PX}", w
        return True, "", w
    if (sg.get("n_beob") or 0) >= BEOB_MIN: return True, "", w
    w["art"] = "ohne Posenbeleg (weder Klasse noch >= 150 Beobachtungen)"; return False, "ohne Posenbeleg", w


def pose_filter(kand):
    """Kandidaten (rp, az, el, C, name, K, pfad) nach Posenguete -> (behalten, verworfen [(name, Grund, Herkunft, Werte)])."""
    ok, weg = [], []
    for c in kand:
        g, grund, w = pose_guete(c[5])
        if g: ok.append(c)
        else: weg.append((c[4], grund, herkunft(c[4]), w))
    return ok, weg


def filter_zeile(weg):
    """Sichtbare Kopfzeile der Seite: 'Filter: N Fotos wegen Pose/Herkunft verworfen' + Gruende (nie still, auch bei 0)."""
    if not weg: return "Filter: 0 Fotos wegen Pose/Herkunft verworfen"
    kurz = {}
    for n, g, h, w in weg: kurz.setdefault(f"{h}: {w.get('art') or g}", []).append(n)
    return f"Filter: {len(weg)} Fotos wegen Pose/Herkunft verworfen (" + "; ".join(f"{len(v)} x {k}" for k, v in kurz.items()) + ")"


def _winkel(a, b): return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(a, b))))))


def auswahl(kand, X, n=8):
    """Aus freien Kandidaten (rp, az, el, C, name, K, pfad) bis zu n Fotos mit grosser Blickspreizung (Standorte >= DOPPEL_M auseinander): erst das Paar mit dem groessten
    Winkel, dann je Schritt das Foto mit dem groessten kleinsten Winkel zu den gewaehlten. -> (Liste Kandidaten, Spreizung Grad)."""
    k = []
    for c in sorted(kand, key=lambda c: -c[0]):                                          # staerkste Abbildung zuerst, Doppelstandorte einmal
        if all(np.linalg.norm(c[3] - o[3]) >= DOPPEL_M for o in k): k.append(c)
    if len(k) < 2: return k, 0.0
    D = [(c[3] - X) / np.linalg.norm(c[3] - X) for c in k]; kk = k[:80]; best = (-1, 0, 1)
    for i in range(len(kk)):
        for j in range(i + 1, len(kk)):
            w = _winkel(D[i], D[j])
            if w > best[0]: best = (w, i, j)
    gew = [best[1], best[2]]
    while len(gew) < min(n, len(kk)):
        s = max((i for i in range(len(kk)) if i not in gew), key=lambda i: min(_winkel(D[i], D[g]) for g in gew)); gew.append(s)
    return [kk[i] for i in gew], round(max(_winkel(D[a], D[b]) for a in gew for b in gew), 1)


def auswahl_relevanz(kand_rang, X, n=4, spreiz_min=SPREIZ_RELEVANZ_GRAD):
    """Relevanzwahl (14.12.2026): kand_rang = [(Kandidat (rp, az, el, C, name, K, pfad), Rang)]; die n Fotos mit hoechstem Rang, jedes mit Blickwinkel >= spreiz_min zu allen schon
    gewaehlten (und Standort >= DOPPEL_M). -> (Liste Kandidaten, groesste Spreizung Grad). Weniger als n, wenn der Rest die Spreizung nicht einhaelt (nie auffuellen)."""
    gew = []
    for c, _ in sorted(kand_rang, key=lambda x: -x[1]):
        if len(gew) >= n: break
        d = (c[3] - X) / np.linalg.norm(c[3] - X)
        if all(np.linalg.norm(c[3] - o[3]) >= DOPPEL_M and _winkel(d, (o[3] - X) / np.linalg.norm(o[3] - X)) >= spreiz_min for o in gew): gew.append(c)
    D = [(c[3] - X) / np.linalg.norm(c[3] - X) for c in gew]
    return gew, round(max([_winkel(a, b) for a in D for b in D] or [0.0]), 1)


def auswahl_lage(kand_rang, lagen, X, n=N_LAGE_MAX, pool=POOL_LAGE, weitere_max=WEITERE_MAX, min_belegt=MIN_BELEGT, sicht=None, zurueck=None):
    """Fotowahl mit Sichtpruefung VOR dem Lagebeleg (14.12.2026): kand_rang = [(Kandidat, Rang)]; sicht = {name: ''|'verdeckt'|'streifend'} (ecken_peilung.sicht_frei; None = nicht geprueft);
    Fotos mit sicht != '' sind aus dem Pool (kein Lagebeleg, nie Hauptliste/weitere; Zaehlung n_verdeckt). lagen = {name: lagebeleg-dict} ODER Funktion Kandidat -> dict.
    Pool = alle freien Fotos, gestaffelt in Stufen zu `pool` nach Rang; nach jeder Stufe Halt, sobald n BELEGTE Fotos (lage.ok) mit Blickspreizung >= SPREIZ_RELEVANZ_GRAD (auswahl_relevanz)
    gefunden sind. Unbelegte nie in der Hauptliste, sondern als `weitere` (hoechstens weitere_max). < min_belegt Fotos -> notfall True + roter Hinweis; ist die Ursache die Blickspreizung
    (>= min_belegt belegte, aber < min_belegt mit 20 Grad Abstand), nennt der Hinweis die groesste erreichbare Spreizung. Nie still: Zaehlung + Kopfzeile.
    zurueck = [(Kandidat, Rang, Grund)] (14.12.2026, Aufloesung/Geaest, tools/ecken_aufloesung.py): Fotos, die nicht in die Hauptliste sollen (zu kleine Abbildung, Geaest); nie Lagebeleg, nie Hauptliste,
    eingeklappt unter `weitere` (hoechstens weitere_max zusaetzlich, lagen-Eintrag ok False mit Grund); Zaehlung n_zurueck + Zeile. Reichen die uebrigen nicht (< min_belegt), werden sie wieder zugelassen
    (zurueck_zugelassen True, Zeile nennt es) - nie weniger Fotos als ohne den Filter.
    -> dict(wahl, weitere, spreizung, n_geprueft, n_belegt, n_unbelegt, n_verdeckt, n_frei, n_zurueck, zurueck_zugelassen, notfall, hinweis, zeile, lagen {name: dict})."""
    zurueck = list(zurueck or [])
    E = _auswahl_lage(kand_rang, lagen, X, n, pool, weitere_max, min_belegt, sicht)
    if zurueck and len(E["wahl"]) < min_belegt:
        E2 = _auswahl_lage(list(kand_rang) + [(c, r) for c, r, _ in zurueck], lagen, X, n, pool, weitere_max, min_belegt, sicht)
        if len(E2["wahl"]) > len(E["wahl"]):
            E2.update(n_zurueck=len(zurueck), zurueck_zugelassen=True)
            E2["zeile"] += (f"; Aufloesung/Geaest: {len(zurueck)} Fotos waeren zurueckgestellt worden, wegen zu weniger belegter Fotos wieder zugelassen (Notfall; Grund je Foto: "
                            + "; ".join(f"{c[4][-20:]}: {g.split(' (')[0]}" for c, _, g in zurueck[:4]) + ")")
            return E2
    E.update(n_zurueck=len(zurueck), zurueck_zugelassen=False)
    if zurueck:
        gr = {}; srt = sorted(zurueck, key=lambda x: -x[1])
        for c, r, g in srt: gr.setdefault(g.split(" (")[0], []).append(c[4])
        for c, r, g in srt[:weitere_max]:
            E["lagen"][c[4]] = dict(ok=False, abstand_px=None, tol_px=None, grund=g); E["weitere"].append(c)
        E["zeile"] += f"; Aufloesung/Geaest: {len(zurueck)} zurueckgestellt ({'; '.join(f'{len(v)} x {k}' for k, v in gr.items())}; hoechstens {weitere_max} eingeklappt unter 'Weitere Fotos')"
    return E


def _auswahl_lage(kand_rang, lagen, X, n, pool, weitere_max, min_belegt, sicht):
    rang = sorted(kand_rang, key=lambda x: -x[1]); sicht = sicht or {}; hol = lagen if callable(lagen) else (lambda c, _l=lagen: _l[c[4]])
    verd = [c for c, _ in rang if sicht.get(c[4], "")]; frei = [(c, r) for c, r in rang if not sicht.get(c[4], "")]
    lg, bel, unb, wahl, sp = {}, [], [], [], 0.0
    for i in range(0, len(frei), max(1, pool)):
        for c, r in frei[i:i + max(1, pool)]:
            lg[c[4]] = hol(c); (bel if lg[c[4]]["ok"] else unb).append((c, r))
        wahl, sp = auswahl_relevanz(bel, X, n)
        if len(wahl) >= n: break
    weitere, _ = auswahl_relevanz(unb, X, weitere_max); notfall = len(wahl) < min_belegt; hinweis = ""
    if notfall:
        hinweis = "Zu wenige Fotos mit belegter Lage - Ecke kann auf dieser Seite nicht sicher gewaehlt werden"
        if len(bel) >= min_belegt:
            _, sp_max = auswahl_relevanz(bel, X, len(bel), spreiz_min=0.0)
            hinweis += f" (Blickspreizung >= {SPREIZ_RELEVANZ_GRAD:.0f} Grad nicht erreichbar: {len(bel)} belegte freie Fotos, groesste Spreizung {sp_max} Grad)"
    zeile = (f"Lagebeleg: {len(bel)} von {len(lg)} geprueften freien Fotos belegt, {len(unb)} verworfen (nur eingeklappt unter 'Weitere Fotos'), {len(wahl)} gezeigt"
             + (f"; Sichtkontrolle der Auswahl: {len(verd)} verdeckte/streifende Fotos ausgeschlossen" if sicht else "; Sicht NICHT geprueft")
             + (f"; nur {len(wahl)} von {len(bel)} belegten gezeigt: die Blickspreizung >= {SPREIZ_RELEVANZ_GRAD:.0f} Grad schliesst die uebrigen aus (groesste Spreizung aller belegten {auswahl_relevanz(bel, X, len(bel), spreiz_min=0.0)[1]} Grad)" if len(wahl) < min(n, len(bel)) else "")
             + (f"; {len(frei) - len(lg)} freie Fotos nicht mehr geprueft ({len(wahl)} belegte mit Spreizung gefunden)" if len(frei) > len(lg) else ""))
    return dict(wahl=wahl, weitere=weitere, spreizung=sp, n_geprueft=len(lg), n_belegt=len(bel), n_unbelegt=len(unb), n_verdeckt=len(verd), n_frei=len(frei), notfall=notfall, hinweis=hinweis, zeile=zeile, lagen=lg)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("stellen"); ap.add_argument("stl"); ap.add_argument("--aus", required=True)
    ap.add_argument("--protokoll", default=None); ap.add_argument("--fotos", default=None); ap.add_argument("--nur", default=None); ap.add_argument("--n", type=int, default=8)
    a = ap.parse_args(argv); od = os.path.dirname(os.path.abspath(a.objekt)); obj = json.load(open(a.objekt))
    fd = a.fotos or os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    import fotokanten_tor as FK, trimesh
    m_ = FK.stl_laden(a.stl, 87 / 1000.0); mesh = trimesh.Trimesh(m_.vertices, m_.faces, process=True); mesh.merge_vertices()
    nur = set(a.nur.split(",")) if a.nur else None; out = {}; stumm = lambda *x: None
    for s in json.load(open(a.stellen))["stellen"]:
        if nur and s["id"] not in nur: continue
        X = np.array(s["zentrum"], float); N = EP.flaechennormale(mesh, X)
        _, z0 = EP.sicht_kandidaten(od, fd, X, s["rh"], a.protokoll, s["rv"], verdeckung=False, log=stumm)
        kand, z = EP.sicht_kandidaten(od, fd, X, s["rh"], a.protokoll, s["rv"], verdeckung=True, modell=mesh, normale=N, log=stumm)
        wahl, sp = auswahl(kand, X, a.n); grund = "ok"
        if z["frei"] < MIN_FREI: grund = f"nur {z['frei']} frei sehende Fotos (< {MIN_FREI}); im Bild ohne Verdeckungspruefung {z0['im_bild']}"
        elif sp < MIN_SPREIZ_WAHL: grund = f"Blickspreizung {sp} Grad < {MIN_SPREIZ_WAHL} (nur so weit moeglich)"
        fo = [dict(name=c[4], az=round(c[1], 1), el=round(c[2], 1), abstand_m=round(float(np.linalg.norm(c[3] - X)), 1),
                   blick_grad_zur_normale=round(math.degrees(math.acos(min(1.0, abs(float(np.dot(c[3] - X, N))) / np.linalg.norm(c[3] - X)))), 1)) for c in wahl]
        out[s["id"]] = dict(n_im_bild_ohne_pruefung=z0["im_bild"], n_im_bild=z["im_bild"], n_frei=z["frei"], n_verdeckt=z["verdeckt"], n_streifend=z["streifend"], normale=np.round(N, 3).tolist(),
                            fotos=fo, spreizung_grad=sp, beurteilbar=bool(z["frei"] >= MIN_FREI and sp >= MIN_SPREIZ_WAHL), beurteilbar_ohne_pruefung=bool(z0["im_bild"] >= MIN_FREI), grund=grund)
    n = len(out); kopf = dict(stellen=n, mit_5_frei=sum(1 for v in out.values() if v["n_frei"] >= MIN_FREI), ohne_pruefung_5=sum(1 for v in out.values() if v["n_im_bild_ohne_pruefung"] >= MIN_FREI),
                              beurteilbar=sum(1 for v in out.values() if v["beurteilbar"]))
    json.dump(dict(kopf=kopf, stellen=out), open(a.aus, "w"), indent=1, ensure_ascii=False)
    print(f"ECKEN-FOTOWAHL {n} Stellen: >= {MIN_FREI} Fotos im Bild OHNE Verdeckungspruefung {kopf['ohne_pruefung_5']}, >= {MIN_FREI} FREI sehende {kopf['mit_5_frei']}, beurteilbar (auch Spreizung >= {MIN_SPREIZ_WAHL:.0f} Grad) {kopf['beurteilbar']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
