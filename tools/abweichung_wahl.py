#!/usr/bin/env python3
"""abweichung_wahl.py - RUECKWEG + LESESTUFE der Klickseite "Was ist hier falsch?" (tools/abweichung_klickseite.py, Format abweichung_wahl_v2, liest v1; 16.12.2026, P-N).
  v2 (16.12.): je Stelle MEHRERE Klassen (je Fehlerklasse ein eigener Tipp = eigene Zeile in 'wahlen'), Klasse 'paar_passt_nicht' (Bildpaar unbrauchbar ->
     Finder-Befund + Auftrag besseres Foto-Paar, KEIN Modellfehler), Notiz je Stelle ('notizen' {fleck: text}; nur Beilage der Arbeitsliste, nie Gestalt).
     v1 = Sonderfall von v2 (eine Klasse je Stelle, keine Notizen) und wird unveraendert gelesen.
  v3 (16.12., Seite "Tipp zuerst"): je Markierung eine Zeile (dieselbe Klasse an mehreren Orten erlaubt, nur identische Marke = doppelt); gezeichnete Marke
     'strich' [[u, v], ...] / 'rahmen' [u0, v0, u1, v1] -> Peilpunkt = marke_punkt (Schwerpunkt/Mitte, vom Leser selbst gerechnet), Form = Beilage ('form_ist').
  Dazulegen (16.12., export_0805): 'offen' NIE aus dem Export, sondern Manifest-Stellen ohne gueltige Wahl; alte Notiz nur durch neue Notiz derselben Stelle ersetzt.
  lesen <export.json> --manifest <abweichung_manifest.json> --od modelle/<obj> [--fotos DIR] [--neu]
     Prueft den Export (Format, seite_id im Manifest, Fleck bekannt, Klasse aus abweichung_klickseite.KLASSEN, Tipp im Ausschnitt, Tipp vorhanden wo noetig,
     Foto-Hash = Hash im Manifest) und schreibt <od>/wahlen/abweichung_wahl.json (tools/nutzer_wahl.py, versioniert, MM83: nie Umgebungsvariable).
     Je Wahl: Klasse, Fleck-Kasten/-Mitte (Weltmeter, aus dem Finder), Klickfoto + Originalpixel + Sehstrahl (C, d; ecken_klickseite.strahl, wie
     peil_anker.peilen_strahl ihn braucht), naechster Strahlpunkt zur Fleckmitte (ANNAHME Tiefe = Fleck-Tiefe, nur Ort fuer die Arbeitsliste, keine Gestalt).
     Ohne --neu: zu bestehenden Wahlen dazulegen (gleicher Ort, < ORT_GLEICH_M = neue Wahl gilt). rc 0 geschrieben, 2 unbrauchbar (Format/seite_id: nichts
     geschrieben), 4 = RC_TEILWEISE: gueltige Stellen uebernommen, ungueltige (z. B. Fehlerklasse ohne Tipp) laut als 'abgelehnt' gelistet + offen, Notiz bleibt
     (16.12., export_0748: vorher verwarf ein einziger Fehler ALLE Wahlen).
  stufe <objekt.json> [--aus audit/abweichung_wahl.json]
     LESESTUFE der Kette (gesamtkette 'bauplan_abweichung_wahl'): versionierte Wahl lesen, Fotobezug pruefen (nutzer_wahl.fotobezug_pruefen: Foto fehlt/anders = laut ab),
     Klassen -> ARBEITSLISTE (Tabelle AUFTRAG = Daten): gespiegelt -> Orientierungs-Test per Foto-Rueckprojektion (orientierung_pruefen), erfunden -> Veto
     'nicht bauen' im Fleck-Kasten (erfunden_veto), fehlt -> Bauauftrag aus Fotokanten (sonst Fotoauftrag), form -> Formwahl/Bauteil-Runde, lage -> Peil-Anker
     laengs des Klick-Sehstrahls, ok -> Finder-Fehlalarm (Finder pruefen, nie Modell aendern). Aendert KEIN Modell. rc 0 gelesen, 3 keine Wahl.
  ZONEN-STELLEN (16.12., KET195/196): Manifest-Stellen tragen 'stelle_art' fleck|zone (fehlt = fleck, alte Manifeste/Exporte unveraendert gueltig); Zonen-Stelle
     = ganze Messzone mit Befund (id 'zone:<element>', Kasten der Zone, 'befunde' = Finder-Fleck-ids). Wahl-Zeile traegt stelle_art (+ zone_befunde, element);
     Export-stelle_art, die dem Manifest widerspricht, wird je Stelle abgelehnt; 'offen' fuehrt auch Zonen-Stellen (Fleck-ids als Zahl, Zonen als Text).
Gestalt kommt nie aus der Wahl: sie sagt WAS und WO, die Form kommt weiter aus Fotokanten (SPEC_GESTALT_AUS_FOTOKANTEN).
Test: tools/test_abweichung_wahl.py. Doku: Doku/projekt/pipeline/abweichung_wahl_1216/README.md
Verwandt: tools/abweichung_klickseite.py, tools/klick_buendel.py, tools/nutzer_wahl.py"""
import argparse, json, os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import nutzer_wahl as NW

FORMAT = "abweichung_wahl_v3"
FORMATE = ("abweichung_wahl_v1", "abweichung_wahl_v2", FORMAT)   # lesbar (Export und Wahl-Datei); geschrieben wird immer FORMAT
STRICH_MAX = 200                   # Punkte je gezeichnetem Strich (Seite vereinfacht auf <= 64); nur Schutz der Datei, kein Messwert
NOTIZ_MAX = 2000                   # Zeichen je Notiz (laenger = abgeschnitten mit Meldung); nur Schutz der Datei, kein Messwert
WAHL_ART = "abweichung_wahl"
SCHALTER = "ABWEICHUNG_WAHL"       # nur fuer Meldungen/Abschalten (nutzer_wahl.pfad_waehlen); Standard = versionierte Datei
RC_TEILWEISE = 4                   # lesen: geschrieben, aber Stellen zurueckgewiesen (laut gemeldet, in 'abgelehnt' + 'offen')
ORT_GLEICH_M = 1.0                 # m: zwei Wahlen mit Fleckmitten naeher als das betreffen denselben Ort -> neuere gilt (Arbeitswert, Register)
KLASSEN = ("gespiegelt", "fehlt", "erfunden", "form", "lage", "ok", "paar_passt_nicht", "unklar")
EXKLUSIV = ("ok", "paar_passt_nicht", "unklar")   # schliessen jede andere Klasse derselben Stelle aus (Modell ok / Paar unbrauchbar / kein Urteil)
FINDER_KLASSEN = ("ok", "paar_passt_nicht")       # Befund fuer den FINDER, kein Modellfehler
KLICK_NOETIG = ("gespiegelt", "fehlt", "erfunden", "form", "lage")
# Klasse -> (Auftrag, Pruefung/Weg in der Kette). Daten, kein Sonderfall je Bauteil.
AUFTRAG = {"gespiegelt": ("orientierung_pruefen", "Rueckprojektion Modell gegen Foto im Fleck: direkt vs. gespiegelt (links-rechts, oben-unten, 180 Grad); gespiegelt besser = ROT"),
           "fehlt": ("bauen_aus_fotokanten", "Teil fehlt: Form aus Fotokanten/Sweep im Fleck-Kasten (>= 3 Fotos), sonst Fotoauftrag"),
           "erfunden": ("nicht_bauen", "Teil im Fleck-Kasten nicht bauen, bis Fotokanten es belegen (Veto erfunden_veto)"),
           "form": ("formwahl", "Formfamilie am Foto neu bestimmen (Skill bauteil-runde / form_klickseite)"),
           "lage": ("peil_anker", "Lage-Anker laengs des Klick-Sehstrahls (peil_anker.peilen_strahl)"),
           "ok": ("finder_fehlalarm", "Modell stimmt laut Nutzer: Ursache im Finder suchen (Skill fehlersucher-luecke), Modell NICHT aendern"),
           "paar_passt_nicht": ("finder_paar_pruefen", "Foto und Modell zeigen nicht dasselbe (andere Ansicht/anderes Teil/unscharf): Finder-Ausschnitt und Kamerapaarung pruefen "
                                "(Kamera-Pose, rahmen_verschiebung, fotos_waehlen), besseres Foto-Paar waehlen (andere Finder-Kamera, --n_fotos 2); KEIN Modellfehler, Modell NICHT aendern"),
           "unklar": ("offen", "kein Urteil - Fleck bleibt offen, ggf. Fotoauftrag")}
ORIENT_MARGE = 0.10                # Orientierung: gespiegelte Variante muss um so viel (Anteil Kantenpixel) besser passen als die direkte (Arbeitswert, Register)
ORT_FLECKMITTE = "ANNAHME: kein Tipp - Ort = Fleckmitte des Finders (nur Ort fuer die Arbeitsliste, nie Gestalt; kein Sehstrahl)"
ORIENT_N_MIN = 3                   # Orientierungsmessung: >= so viele gemessene Fotos (Nutzerregel Formfamilie/Befund aus >= 3 Fotos = abweichungsfinder.MIN_FOTOS)
ORIENT_N_MAX = 12                  # hoechstens so viele Fotos je Stelle (groesste Abbildung + verschiedene Blickrichtungen, abweichung_klickseite.fotos_waehlen); nur Rechenzeit
ORIENT_MEHRHEIT = 2 / 3            # gespiegelte Lage muss in >= diesem Anteil der gemessenen Fotos um >= ORIENT_MARGE besser sein (gepaart je Foto; Arbeitswert, Register)
ORIENT_BREITE = 640                # px laengste Seite des Messausschnitts; nur Aufloesung
RICHTUNG_TOL_GRAD = 22.5           # Kantenrichtung Modell vs. Foto (wie abweichungsfinder: Gradientrichtung +-22,5 Grad, 8 Klassen)
ORIENT_ZUFALL_MAX = 0.5             # Foto unbrauchbar, wenn mehr als dieser Anteil der Maske <= tol_px an irgendeiner Fotokante liegt (Zufall traefe die Haelfte; JPEG-Rauschen/Textur; Arbeitswert, Register)
ORIENT_KANTE_MIN_PX = 40           # Fotokante zaehlt erst als Kantenzug ab so vielen Pixeln (Messausschnitt ORIENT_BREITE); kurze Stuecke = Fuge/Rauschen (Arbeitswert, Register)
EIGEN_MIN = 20                     # eigene Kantenpixel je Lage (Kanten, die sich bei der Spiegelung verschieben) - darunter ist die Lage in diesem Foto nicht unterscheidbar (= n0-Grenze)
RAUSCHBAND_FELD ="kasten_versatz_m"   # tools/tiefenprobe_rauschen.json band.<feld>: Lage-Rauschen eines Kastens (m) -> Kanten-Toleranz je Foto in px
ORIENT_TOL_PX = 3                  # Pixelabstand Modellkante -> Fotokante, bis zu dem eine Kante als getroffen zaehlt (= ecken_peilung.TOL_PX-Groessenordnung; Arbeitswert, Register)
# Wirkung 'lage' (19.12.2026, Zweig fenster-lage-1219): Versatz Modellkanten gegen Fotokanten ueber ein 3D-Gitter (Weltmeter), gepaart je Foto.
LAGE_SUCH_M = 0.24                 # m: groesster gesuchter Versatz je Achse (Welt x, y, z); Lage-Befunde der Wahl liegen im Dezimeterbereich (Arbeitswert, Register)
LAGE_SCHRITT_M = 0.04              # m: Gitterschritt = Messaufloesung des Urteils (Arbeitswert, Register)
LAGE_TOL_M = 0.05                  # m: Versatz bis hierher = 'ok' (H0 0,6 mm < Druckmindestmass 0,8 mm = 0,07 m; Arbeitswert, Register)
LAGE_PROBE_M = 0.12                # m: Gegenprobe - Foto um diesen bekannten Versatz verschoben muss wiedergefunden werden (Empfindlichkeit; Arbeitswert, Register)
LAGE_PX_MAX = 4000                 # Modellkantenpixel je Foto (gleichmaessig ausgeduennt); nur Rechenzeit


def marke_punkt(w):
    """Wahl -> Peilpunkt (Originalpixel) oder None. Rahmen [u0, v0, u1, v1] -> Mitte; Strich [[u, v], ...] -> Schwerpunkt (laengengewichtet, ein Punkt = er selbst);
    sonst 'pixel'. Die Form selbst ist nur Beilage (v3, 16.12.: Markieren durch Zeichnen)."""
    r = w.get("rahmen"); s = w.get("strich")
    if r is not None: return [round((float(r[0]) + float(r[2])) / 2, 1), round((float(r[1]) + float(r[3])) / 2, 1)]
    if s is not None:
        P = np.asarray(s, float)
        if len(P) == 1: return [round(float(P[0, 0]), 1), round(float(P[0, 1]), 1)]
        L = np.linalg.norm(np.diff(P, axis=0), axis=1); m = (P[1:] + P[:-1]) / 2
        c = (m * L[:, None]).sum(0) / L.sum() if L.sum() > 0 else P.mean(0); return [round(float(c[0]), 1), round(float(c[1]), 1)]
    return w.get("pixel")


def form_fehler(w):
    """Form einer gezeichneten Marke pruefen -> Grund oder None."""
    r = w.get("rahmen"); s = w.get("strich")
    if r is not None and s is not None: return "Strich und Rahmen zugleich"
    try:
        if r is not None and (len(r) != 4 or not all(np.isfinite(np.asarray(r, float)))): return "Rahmen nicht [u0, v0, u1, v1]"
        if s is not None:
            P = np.asarray(s, float)
            if P.ndim != 2 or P.shape[1] != 2 or not len(P) or not np.isfinite(P).all(): return "Strich nicht [[u, v], ...]"
            if len(P) > STRICH_MAX: return f"Strich mit {len(P)} > {STRICH_MAX} Punkten"
    except (TypeError, ValueError): return "Form nicht lesbar"
    return None


def form_punkte(w):
    """Alle Originalpixel einer Marke (fuer die Ausschnittpruefung)."""
    if w.get("rahmen") is not None: r = w["rahmen"]; return [[r[0], r[1]], [r[2], r[3]]]
    if w.get("strich") is not None: return list(w["strich"])
    return [w["pixel"]] if w.get("pixel") else []


def pruefen_je_stelle(E, M):
    """Export E gegen Manifest M -> (global[], je_stelle{fleck: [gruende]}, notiz_fehler{fleck: grund}).
    global (Format, seite_id) = ganzer Export unbrauchbar; je_stelle = nur diese Stelle zurueckweisen (alle ihre Klassen), Rest gilt (16.12., export_0748)."""
    if not isinstance(E, dict) or E.get("format") not in FORMATE: return [f"Format ist nicht {' / '.join(FORMATE)}"], {}, {}
    g, je_f, nf = [], {}, {}
    weg = lambda fk, t: je_f.setdefault(str(fk), []).append(t)
    if E["format"] == "abweichung_wahl_v1" and E.get("notizen"): g.append("v1-Export mit Notizen (gibt es erst ab v2)")
    sids = {s.get("seite_id") for s in M.get("seiten") or []}
    if E.get("seite_id") not in sids: g.append(f"seite_id {E.get('seite_id')} nicht im Manifest ({sorted(x for x in sids if x)})")
    je, sig = {}, {}
    for w in E.get("wahlen") or []:
        je.setdefault(str(w.get("fleck")), []).append(w.get("klasse"))
        sig.setdefault(str(w.get("fleck")), []).append(json.dumps([w.get("klasse"), w.get("pixel"), w.get("strich"), w.get("rahmen")]))
    for fk, ks in je.items():
        # v3 (Tipp zuerst): dieselbe Fehlerklasse darf an mehreren Orten der Stelle markiert sein; doppelt = identische Marke. v1/v2: eine Zeile je Klasse.
        if len(sig[fk]) != len(set(sig[fk])) or (E["format"] != FORMAT and len(ks) != len(set(ks))): weg(fk, f"Klasse doppelt ({ks})")
        if len(set(ks)) > 1 and set(ks) & set(EXKLUSIV): weg(fk, f"{sorted(set(ks) & set(EXKLUSIV))} schliesst weitere Klassen aus ({ks})")
        if len(ks) > 1 and E["format"] == "abweichung_wahl_v1": weg(fk, "v1 erlaubt nur eine Klasse je Stelle")
    for fk, t in (E.get("notizen") or {}).items():
        if str(fk) not in (M.get("flecken") or {}): nf[str(fk)] = "Fleck nicht im Manifest"
        elif not isinstance(t, str): nf[str(fk)] = "kein Text"
    for w in E.get("wahlen") or []:
        fk = w.get("fleck"); fl = (M.get("flecken") or {}).get(str(fk)); k = w.get("klasse")
        if fl is None: weg(fk, "Fleck nicht im Manifest"); continue
        if w.get("stelle_art") is not None and w["stelle_art"] != (fl.get("stelle_art") or "fleck"): weg(fk, f"stelle_art {w['stelle_art']!r} widerspricht Manifest ({fl.get('stelle_art') or 'fleck'})"); continue
        if k not in KLASSEN: weg(fk, f"Klasse {k!r} unbekannt"); continue
        if (w.get("strich") is not None or w.get("rahmen") is not None) and E["format"] != FORMAT: weg(fk, f"Klasse {k}: Strich/Rahmen gibt es erst ab {FORMAT}"); continue
        ff = form_fehler(w)
        if ff: weg(fk, f"Klasse {k}: {ff}"); continue
        if k in KLICK_NOETIG and not marke_punkt(w): continue    # F0 (16.12.): kein Ablehnungsgrund mehr - aus_export bindet die Wahl an die Fleckmitte (ANNAHME, nur Ort)
        if marke_punkt(w):
            fo = next((x for x in fl["fotos"] if x["name"] == w.get("foto")), None)
            if fo is None: weg(fk, f"Foto {w.get('foto')} nicht im Manifest"); continue
            if not all(fo["x0"] - 1 <= u <= fo["x0"] + fo["w"] / fo["skala"] + 1 and fo["y0"] - 1 <= v <= fo["y0"] + fo["h"] / fo["skala"] + 1 for u, v in form_punkte(w)):
                weg(fk, f"Klasse {k}: Tipp/Zeichnung ausserhalb des Ausschnitts")
            if w.get("foto_sha256") and fo.get("foto_sha256") and w["foto_sha256"] != fo["foto_sha256"]: weg(fk, f"Klasse {k}: Foto-Hash anders als auf der Seite")
    for o in E.get("ohne_tipp") or []:     # Seite (ab 16.12.) meldet selbst Stellen mit Fehlerklasse ohne Tipp -> F0: Wahl an der Fleckmitte (aus_export), nur unbekannte Stelle/Klasse weg
        if str(o.get("fleck")) not in (M.get("flecken") or {}): weg(o.get("fleck"), "ohne_tipp: Fleck nicht im Manifest")
        elif any(k not in KLICK_NOETIG for k in o.get("klassen") or []): weg(o.get("fleck"), f"ohne_tipp: Klasse(n) {o.get('klassen')} brauchen keinen Tipp / unbekannt")
    return g, je_f, nf


def wahlen_mit_ohne_tipp(E):
    """Export-Zeilen + je Klasse aus 'ohne_tipp' (Seite v2) ohne eigene Zeile eine Zeile ohne Marke (wird an die Fleckmitte gebunden)."""
    W = list(E.get("wahlen") or [])
    for o in E.get("ohne_tipp") or []:
        for k in o.get("klassen") or []:
            if not any(str(w.get("fleck")) == str(o.get("fleck")) and w.get("klasse") == k for w in W): W.append(dict(fleck=o.get("fleck"), klasse=k, foto=None, pixel=None))
    return W


def pruefen(E, M):
    """Export E gegen Manifest M -> Liste Fehler (leer = gut); global + je Stelle + Notiz, flach."""
    g, je, nf = pruefen_je_stelle(E, M)
    return g + [f"Fleck {fk}: {t}" for fk, ts in je.items() for t in ts] + [f"Notiz zu Fleck {fk}: {t}" for fk, t in nf.items()]


def strahl_punkt(C, d, X):
    """Naechster Punkt auf dem Strahl C + s d (s >= 0) zu X."""
    C, d, X = (np.asarray(a, float) for a in (C, d, X)); return C + max(0.0, float((X - C) @ d)) * d


def aus_export(E, M, alt=None, log=print):
    """-> (Wahl-Datei dict, fehler). fehler nur bei GLOBALEM Fehler (Format, seite_id; dann D None). Ungueltige STELLEN werden zurueckgewiesen, gueltige
    uebernommen (16.12., export_0748: ein fehlender Tipp verwarf vorher alle Wahlen): D['abgelehnt'] = [{fleck, klassen, gruende, mitte, lauf, zeit}],
    laut gemeldet (ABWEICHUNG-WAHL ABGELEHNT ...), Stelle bleibt 'offen', ihre Notiz bleibt (Stufe: notizen_ohne_klasse). Nie raten, nie alte Pixel einsetzen.
    Wahlen mit Sehstrahl; alt = bestehende Datei (dazulegen: gleicher Ort ersetzt; auch eine zurueckgewiesene Stelle macht die alte Wahl am Ort ungueltig -
    'alte_wahl_entfernt' ohne Pixel, Stelle offen: nie alte Pixel weiterverwenden)."""
    import ecken_klickseite as KS
    g, je_f, nf = pruefen_je_stelle(E, M)
    if g: return None, g
    for fk, t in nf.items(): log(f"ABWEICHUNG-WAHL ABGELEHNT Notiz zu Fleck {fk}: {t}")
    neu = []; notizen = {}; abgelehnt = []
    for fk, t in (E.get("notizen") or {}).items():
        if str(fk) in nf: continue
        t = t.strip()
        if not t: continue
        if len(t) > NOTIZ_MAX: log(f"ABWEICHUNG-WAHL Notiz Fleck {fk}: {len(t)} Zeichen, auf {NOTIZ_MAX} gekuerzt")
        notizen[str(fk)] = t[:NOTIZ_MAX]
    WE = wahlen_mit_ohne_tipp(E)
    for fk, gr in je_f.items():
        fl = (M.get("flecken") or {}).get(fk) or {}
        ks = [w.get("klasse") for w in WE if str(w.get("fleck")) == fk]
        abgelehnt.append(dict(fleck=int(fk) if fk.isdigit() else fk, klassen=ks, gruende=gr, mitte=fl.get("mitte"), seite=fl.get("seite"), lauf=E.get("lauf"), zeit=E.get("zeit"),
                              notiz=notizen.get(fk), tun="Stelle bitte erneut beurteilen und im Foto tippen (Klickseite neu)"))
        log(f"ABWEICHUNG-WAHL ABGELEHNT Fleck {fk} ({', '.join(map(str, ks))}): {'; '.join(gr)} - bitte erneut tippen")
    for w in WE:
        if str(w.get("fleck")) in je_f: continue
        fl = M["flecken"][str(w["fleck"])]; e = dict(fleck=w["fleck"], klasse=w["klasse"], auftrag=AUFTRAG[w["klasse"]][0], finder_art=fl.get("art"), seite=fl.get("seite"),
                                                     bauteil_finder=fl.get("bauteil"), mitte=fl["mitte"], kasten=fl.get("kasten"), lauf=E.get("lauf"), zeit=E.get("zeit"),
                                                     befund_fuer="finder" if w["klasse"] in FINDER_KLASSEN else "modell", export_format=E["format"], stelle_art=fl.get("stelle_art") or "fleck")
        if e["stelle_art"] == "zone": e.update(element=fl.get("element"), zone_befunde=fl.get("befunde"))
        px = marke_punkt(w)
        if px:
            fo = next(x for x in fl["fotos"] if x["name"] == w["foto"]); C, d = KS.strahl(fo["K"], px)
            if w.get("strich") is not None: e["strich"] = [[round(float(a), 1), round(float(b), 1)] for a, b in w["strich"]]; e["form_ist"] = "Beilage (Schwerpunkt = Peilpunkt), nie Gestalt"
            if w.get("rahmen") is not None: e["rahmen"] = [round(float(a), 1) for a in w["rahmen"]]; e["form_ist"] = "Beilage (Mitte = Peilpunkt), nie Gestalt"
            e.update(foto=w["foto"], pixel=px, foto_sha256=w.get("foto_sha256") or fo.get("foto_sha256"), kamera_sha256=fo.get("kamera_sha256"),
                     strahl=dict(C=np.round(C, 4).tolist(), d=np.round(d, 6).tolist()), punkt_fleck_tiefe=np.round(strahl_punkt(C, d, fl["mitte"]), 3).tolist())
        elif w["klasse"] in KLICK_NOETIG:     # F0 (16.12., Stelle 6): Fehlerklasse ohne Tipp -> Ort = Fleckmitte des Finders (ANNAHME), nie Gestalt, kein Sehstrahl
            e.update(ort="fleckmitte", ort_annahme=ORT_FLECKMITTE)
            log(f"ABWEICHUNG-WAHL ORT=FLECKMITTE Fleck {w['fleck']} ({w['klasse']}): kein Tipp - Ort = Fleckmitte {[round(float(x), 2) for x in fl['mitte']]} (ANNAHME, nur Ort, nie Gestalt; Tipp nachholen schaerft den Ort)")
        neu.append(e)
    # Ort-Gleichheit: gleicher Lauf -> gleiche Fleck-id (Flecken eines Laufs sind verschieden, auch wenn < ORT_GLEICH_M; 16.12.: Fleck 2 und 6 liegen 0,8 m
    # auseinander); anderer Lauf (andere Nummerierung) -> Fleckmitten < ORT_GLEICH_M.
    def gleich(x, fk, mitte):
        if x.get("lauf") and x.get("lauf") == E.get("lauf"): return str(x.get("fleck")) == str(fk)
        m = x.get("mitte"); return bool(m) and mitte is not None and float(np.linalg.norm(np.asarray(m) - np.asarray(mitte))) < ORT_GLEICH_M
    orte = [(n["fleck"], n["mitte"]) for n in neu] + [(k, M["flecken"][k]["mitte"]) for k in notizen] + [(a["fleck"], a.get("mitte")) for a in abgelehnt]
    weit = lambda x: not any(gleich(x, fk, m) for fk, m in orte)
    bleib = [w for w in (alt or {}).get("wahlen") or [] if weit(w)]
    for a in abgelehnt:      # neues (unvollstaendiges) Urteil des Nutzers macht die alte Wahl der Stelle ungueltig: nicht weiter verwenden, aber nennen (ohne Pixel)
        a["alte_wahl_entfernt"] = [dict(fleck=w.get("fleck"), klasse=w.get("klasse"), zeit=w.get("zeit"), export_format=w.get("export_format")) for w in (alt or {}).get("wahlen") or []
                                   if gleich(w, a["fleck"], a.get("mitte")) and not any(gleich(w, n["fleck"], n["mitte"]) for n in neu)]
        if a["alte_wahl_entfernt"]: log(f"ABWEICHUNG-WAHL Fleck {a['fleck']}: alte Wahl(en) der Stelle nicht mehr gueltig ({', '.join(x['klasse'] for x in a['alte_wahl_entfernt'])}), Stelle offen")
    # Notiz: nur eine NEUE Notiz derselben Stelle ersetzt die alte (16.12., export_0805: Seite ohne Gedaechtnis schickte notizen={} -> Notizen 6, 8 gingen verloren,
    # weil jede neu beurteilte/abgelehnte Stelle ihre alte Notiz mitriss). Loeschen einer Notiz geht nur durch neuen Text.
    n_orte = [(k, M["flecken"][k]["mitte"]) for k in notizen]
    alt_n = {k: v for k, v in ((alt or {}).get("notizen") or {}).items() if isinstance(v, dict) and not any(gleich(dict(v, fleck=k), fk, m) for fk, m in n_orte)}
    alt_n.update({k: dict(text=t, mitte=M["flecken"][k]["mitte"], lauf=E.get("lauf"), zeit=E.get("zeit")) for k, t in notizen.items()})
    weg_neu = {str(a["fleck"]) for a in abgelehnt}
    alt_ab = [a for a in (alt or {}).get("abgelehnt") or [] if weit(a) and str(a.get("fleck")) not in weg_neu]
    # offen NIE aus dem Export (Seite kennt nur ihre Sitzung, 16.12. export_0805: offen=[1..7] trotz gueltiger Wahlen): neu aus Manifest-Stellen vs. allen Wahlen
    # (alte + neue, gleicher Ort); 'unklar' zaehlt als offen.
    urteil = [w for w in bleib + neu if w.get("klasse") != "unklar"]
    of = [k for k, fl in (M.get("flecken") or {}).items() if not any(gleich(w, k, fl.get("mitte")) for w in urteil)]
    offen = sorted(int(k) for k in of if str(k).isdigit()) + sorted(str(k) for k in of if not str(k).isdigit())   # Fleck-ids als Zahl, Zonen-Stellen 'zone:...'

    D = dict(format=FORMAT, quelle=dict(werkzeug="tools/abweichung_wahl.py", seite_id=E.get("seite_id"), lauf=E.get("lauf"), stl_sha1=M.get("stl_sha1"), export_format=E["format"]),
             wahlen=bleib + neu, notizen=alt_n, notiz_hinweis="Notizen sind Beilage fuer die Arbeitsliste, NIE Quelle der Gestalt",
             offen=offen, offen_quelle="Manifest-Stellen ohne gueltige Wahl (nie aus dem Export)")
    if alt_ab or abgelehnt: D["abgelehnt"] = alt_ab + abgelehnt
    log(f"ABWEICHUNG-WAHL {len(neu)} Wahlen uebernommen, {len(abgelehnt)} Stellen zurueckgewiesen" + (f": Stellen {', '.join(str(a['fleck']) for a in abgelehnt)} bitte erneut tippen" if abgelehnt else ""))
    return D, []


def schreiben(D, od, log=print):
    p = NW.standard_pfad(od, WAHL_ART); os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(D, open(p, "w"), indent=1, ensure_ascii=False); log(f"ABWEICHUNG-WAHL -> {p} ({len(D['wahlen'])} Wahlen)"); return p


def arbeitsliste(D):
    """Wahl-Datei -> Arbeitsliste je Klasse: [{auftrag, klasse, weg, mitte, kasten, seite, strahl?, fleck}] sortiert nach Auftrag."""
    out = []; N = D.get("notizen") or {}
    for w in D.get("wahlen") or []:
        a, weg = AUFTRAG.get(w["klasse"], ("offen", "unbekannte Klasse")); n = N.get(str(w.get("fleck")))
        out.append(dict(auftrag=a, klasse=w["klasse"], weg=weg, fleck=w.get("fleck"), stelle_art=w.get("stelle_art") or "fleck", seite=w.get("seite"), mitte=w.get("mitte"), kasten=w.get("kasten"),
                        strahl=w.get("strahl"), punkt_fleck_tiefe=w.get("punkt_fleck_tiefe"), foto=w.get("foto"), bauteil_finder=w.get("bauteil_finder"),
                        **({"ort": w["ort"], "ort_annahme": w.get("ort_annahme")} if w.get("ort") else {}),
                        befund_fuer="finder" if w["klasse"] in FINDER_KLASSEN else ("offen" if w["klasse"] == "unklar" else "modell"),
                        **({"notiz": n["text"] if isinstance(n, dict) else n, "notiz_ist": "Beilage, nie Gestalt"} if n else {})))
    return sorted(out, key=lambda x: (list(AUFTRAG).index(x["klasse"]) if x["klasse"] in AUFTRAG else 99, str(x["fleck"])))


# 16.12.2026 P-N (KET 'Zonen-Stellen ohne Abnehmer'): eine Zonen-Wahl (stelle_art zone, id 'zone:<element>') wird zum PRUEFAUFTRAG der gleichnamigen
# MESSZONE der Kette (endmodell_tor.zonen_ableiten: gleiche Namen). Klasse -> Pruefung ist Daten; die Wahl liefert nur WO (Zone, Foto, Pixel) und WAS
# zu pruefen ist - nie ein Mass oder eine Gestalt (keine neue Annahme). Leser: endmodell_tor.wahl_anhaengen (Zone gemessen BELEGT, Nutzer sagt Fehler
# = WIDERSPRUCH -> Luecke im Tor; Zone fehlt in der Kette = laut).
ZONE_PRUEFUNG = {"fehlt": ("zone_fehlt", "Fotokanten im Zonenkasten ohne Modellkante (Recall der Zone) - bleibt ROT bis das Teil aus Fotokanten gebaut ist"),
                 "form": ("zone_form", "Formfamilie der Zone an >= 3 Fotos gegen die gebaute Form (Rueckprojektion)"),
                 "lage": ("zone_lage", "Versatz Modellkante gegen Fotokante in der Zone (Rueckprojektion mit den SfM-Kameras der Klickfotos; gemessen: lage_messen, 19.12.)"),
                 "gespiegelt": ("zone_orientierung", "Orientierung direkt vs. gespiegelt in der Zone (orientierung_messen)"),
                 "erfunden": ("zone_erfunden", "Modellkanten ohne Fotokante in der Zone (Praezision) - Veto bis Fotokanten es belegen")}


def zonen_pruefauftraege(D):
    """Wahl-Datei -> je Zonen-Element EIN Pruefauftrag: dict(zone, bauteil_ids (zone_befunde, vereinigt), klassen, pruefungen [{art, weg}], belege [{klasse, foto,
    pixel, foto_sha256, kamera_sha256}], seite, kasten). Nur Modellbefunde (ok/paar_passt_nicht/unklar = Finder bzw. offen, kein Auftrag an die Zone)."""
    Z = {}
    for w in D.get("wahlen") or []:
        if (w.get("stelle_art") or "fleck") != "zone" or w.get("klasse") not in ZONE_PRUEFUNG: continue
        el = w.get("element") or str(w.get("fleck", "")).split("zone:", 1)[-1]
        z = Z.setdefault(el, dict(zone=el, bauteil_ids=[], klassen=[], pruefungen=[], belege=[], seite=w.get("seite"), kasten=w.get("kasten"), quelle="Nutzer-Wahl (abweichung_wahl), nur Ort + Pruefauftrag, nie Gestalt"))
        for b in w.get("zone_befunde") or []:
            if b not in z["bauteil_ids"]: z["bauteil_ids"].append(b)
        if w["klasse"] not in z["klassen"]:
            z["klassen"].append(w["klasse"]); a, weg = ZONE_PRUEFUNG[w["klasse"]]; z["pruefungen"].append(dict(art=a, klasse=w["klasse"], weg=weg))
        if w.get("foto"): z["belege"].append({k: w.get(k) for k in ("klasse", "foto", "pixel", "foto_sha256", "kamera_sha256", "punkt_fleck_tiefe")})
    return sorted(Z.values(), key=lambda z: z["zone"])


def erfunden_veto(D, punkt, rand_m=0.0):
    """Liegt punkt (Weltmeter) in einem Fleck-Kasten mit Klasse 'erfunden'? -> Liste der Wahlen (leer = kein Veto). Fuer Generatoren/Tore: 'Teil nicht bauen'."""
    P = np.asarray(punkt, float); hit = []
    for w in D.get("wahlen") or []:
        if w.get("klasse") != "erfunden" or not w.get("kasten"): continue
        a, b = np.minimum(*map(np.asarray, w["kasten"])) - rand_m, np.maximum(*map(np.asarray, w["kasten"])) + rand_m
        if ((P >= a) & (P <= b)).all(): hit.append(w)
    return hit


LAGEN = (("direkt", None), ("links_rechts", 1), ("oben_unten", 0), ("180_grad", -1))   # Variante -> cv2.flip-Code im Rahmen der Maske


def _richtung(g):
    """Gradientrichtung (Grad, mod 180) eines Grau-/Kantenbilds (Foto: Kante quer zum Gradienten; Modell-Linie: dieselbe Richtung beidseits)."""
    import cv2
    g = cv2.GaussianBlur(np.asarray(g, np.float32), (0, 0), 1.0)
    return np.degrees(np.arctan2(cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3), cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3))) % 180.0


def orientierung_pruefen(foto_kanten, modell_kanten, maske=None, tol_px=ORIENT_TOL_PX, marge=ORIENT_MARGE, foto_grau=None, modell_grau=None):
    """ORIENTIERUNG PER FOTO-RUECKPROJEKTION (generisch, jedes Bauteil): Kantenbild des Fotos und des gerenderten Modells (gleiche Kamera, gleicher Ausschnitt,
    bool HxW). Treffer = Anteil der Modellkantenpixel (in maske) mit Fotokante <= tol_px. Varianten: direkt, links-rechts, oben-unten, 180 Grad (gespiegelt im
    Rahmen der Maske). Mit foto_grau + modell_grau (16.12., F0): RICHTUNGSTREU - die Fotokante muss auch in der Richtung passen (+- RICHTUNG_TOL_GRAD, 8 Klassen
    wie der Finder); sonst bestaetigt Mauerwerks-Textur jede Lage (Fuge neben jeder Modellkante). -> dict(treffer{variante: anteil}, beste, urteil
    'ok'|'gespiegelt'|'unbestimmt', grund, n_modell). gespiegelt = beste Variante != direkt und um >= marge besser; unbestimmt = zu wenig Modellkanten (< 20 px)."""
    import cv2
    F = np.asarray(foto_kanten, bool); Mk = np.asarray(modell_kanten, bool); H, W = F.shape
    mk = np.ones((H, W), bool) if maske is None else np.asarray(maske, bool)
    ys, xs = np.nonzero(mk); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    treu = foto_grau is not None and modell_grau is not None; nb = int(round(180.0 / RICHTUNG_TOL_GRAD))
    if treu:
        bf = (_richtung(foto_grau) // RICHTUNG_TOL_GRAD).astype(int) % nb
        dist = np.stack([cv2.distanceTransform((~(F & (bf == i))).astype(np.uint8), cv2.DIST_L2, 3) for i in range(nb)])
    else: dist = cv2.distanceTransform((~F).astype(np.uint8), cv2.DIST_L2, 3)
    def treffer(m, g):
        """-> Pixelkarte 'Modellkante hat passende Fotokante' (nur auf m & mk)."""
        m = m & mk; hit = np.zeros(m.shape, bool)
        if not m.any(): return m, hit
        if not treu: hit[m] = dist[m] <= tol_px; return m, hit
        b = ((_richtung(g) // RICHTUNG_TOL_GRAD).astype(int) % nb)[m]; yy, xx = np.nonzero(m)
        hit[m] = np.min(np.stack([dist[(b + o) % nb, yy, xx] for o in (-1, 0, 1)]), 0) <= tol_px
        return m, hit
    var = {}
    for name, fl in LAGEN:
        m = Mk.copy(); g = None if not treu else np.asarray(modell_grau, np.float32).copy()
        if fl is not None:
            m[y0:y1, x0:x1] = cv2.flip(Mk[y0:y1, x0:x1].astype(np.uint8), fl).astype(bool)
            if treu: g[y0:y1, x0:x1] = cv2.flip(np.asarray(modell_grau, np.float32)[y0:y1, x0:x1], fl)
        var[name] = treffer(m, g)
    anteil = lambda m, h: (float(h[m].sum()) / int(m.sum())) if m.any() else 0.0
    n0 = int(var["direkt"][0].sum()); T = {k: round(anteil(*v), 3) for k, v in var.items()}
    # EIGENE KANTEN (16.12., F0): Waagerechte/senkrechte Kanten (Wand, Balken) sind unter Spiegelung fast gleich und Mauerwerk bestaetigt jede Lage -> der
    # Gesamt-Trefferanteil ist unempfindlich (Gegenprobe Fleck 2/3 am Lauf 004625: gespiegeltes Foto nur +0,04..+0,12). Entscheidend sind die Kanten, die
    # sich bei der Spiegelung VERSCHIEBEN: je Lage Kanten nur der direkten Lage (> tol_px von den Kanten der Lage) gegen Kanten nur der Lage.
    eigen = {}
    for name, _ in LAGEN[1:]:
        md, hd = var["direkt"]; mv, hv = var[name]
        dd = cv2.distanceTransform((~md).astype(np.uint8), cv2.DIST_L2, 3); dv = cv2.distanceTransform((~mv).astype(np.uint8), cv2.DIST_L2, 3)
        A = md & (dv > tol_px); Bv = mv & (dd > tol_px)
        eigen[name] = dict(direkt=round(anteil(A, hd), 3), lage=round(anteil(Bv, hv), 3), n=int(min(A.sum(), Bv.sum())))
    # Zufallstreffer: Anteil der Maske, an dem eine Modellkante beliebiger Lage/Richtung eine passende Fotokante faende (richtungstreu: Mittel ueber die 8 Richtungen)
    if treu: zufall = round(float(np.mean([(np.min(dist[[(i - 1) % nb, i, (i + 1) % nb]], 0)[mk] <= tol_px).mean() for i in range(nb)])), 3)
    else: zufall = round(float((dist[mk] <= tol_px).mean()), 3)
    if n0 < 20: return dict(treffer=T, eigen=eigen, beste=None, urteil="unbestimmt", grund=f"nur {n0} Modellkantenpixel im Fleck", n_modell=n0, zufall=zufall)
    if zufall > ORIENT_ZUFALL_MAX: return dict(treffer=T, eigen=eigen, beste=None, urteil="unbestimmt", n_modell=n0, zufall=zufall,
                                               grund=f"Fotokanten zu dicht: {zufall:.0%} der Maske liegen <= {tol_px:.1f} px an einer Fotokante (> {ORIENT_ZUFALL_MAX:.0%}, Rauschen/Textur)")
    beste = max(T, key=T.get)
    if beste != "direkt" and T[beste] >= T["direkt"] + marge: return dict(treffer=T, eigen=eigen, beste=beste, urteil="gespiegelt", grund=f"{beste} {T[beste]:.2f} > direkt {T['direkt']:.2f} + {marge}", n_modell=n0, zufall=zufall)
    return dict(treffer=T, eigen=eigen, beste=beste, urteil="ok", grund=f"direkt {T['direkt']:.2f}, beste {beste} {T[beste]:.2f}", n_modell=n0, zufall=zufall)


def rauschband_m(pfad=None):
    """Lage-Rauschen (m) aus tools/tiefenprobe_rauschen.json band[RAUSCHBAND_FELD] oder None (Datei fehlt -> nur ORIENT_TOL_PX, laut im Ergebnis)."""
    try: return float(json.load(open(pfad or os.path.join(HIER, "tiefenprobe_rauschen.json")))["band"][RAUSCHBAND_FELD])
    except (OSError, ValueError, KeyError, TypeError): return None


def baustein_name(bauteil):
    """Finder-Bauteil (Element-id wie 'vorbau_f00_z106-120', 'laterne_z460-479') -> zustaendiger Baustein ('vorbau', 'laterne'): Name vor _f<nr>/_z<hoehe>."""
    import re
    return re.split(r"_(?=[fz]\d)", str(bauteil))[0] if bauteil else None


def modell_laden(stl):
    """Lauf-STL (mm, 1:87) -> (mesh in Weltmetern, Strahl-Schnitt) wie abweichung_klickseite (embree, sonst trimesh-Dreiecke)."""
    import fotokanten_tor as FK, trimesh
    m_ = FK.stl_laden(stl, 87 / 1000.0); mesh = trimesh.Trimesh(m_.vertices, m_.faces, process=False)
    try:
        from trimesh.ray.ray_pyembree import RayMeshIntersector
    except ImportError:
        from trimesh.ray.ray_triangle import RayMeshIntersector
    return mesh, RayMeshIntersector(mesh)


def _messausschnitt(f, b, ray, mesh):
    """Foto f ({name, K, pfad, rahmen}) + Fleck b -> (Foto grau, Modell grau, Modellkanten, Maske Fleck-Kasten, Skala, Fenster) oder None (Foto unlesbar)."""
    import cv2, math, abweichung_klickseite as AK, ecken_klickseite as KS
    K = f["K"]; im = cv2.imread(f["pfad"], cv2.IMREAD_GRAYSCALE)
    if im is None: return None
    WK = (K.get("bild") or [2 * K["cx"]])[0]; sf = im.shape[1] / float(WK); fen = AK.ausschnitt_fenster(K, f["rahmen"]); s = ORIENT_BREITE / max(fen[2], fen[3])
    ow, oh = max(8, int(round(fen[2] * s))), max(8, int(round(fen[3] * s)))
    crop = im[int(fen[1] * sf):int(math.ceil((fen[1] + fen[3]) * sf)), int(fen[0] * sf):int(math.ceil((fen[0] + fen[2]) * sf))]
    if crop.size == 0: return None
    fg = cv2.resize(crop, (ow, oh), interpolation=cv2.INTER_AREA); mg = AK.modell_bild(ray, mesh, K, fen, ow, oh)[:, :, 0]
    uv = (KS.projiziere(K, AK.fleck_ecken(b)) - [fen[0], fen[1]]) * s; mk = np.zeros((oh, ow), np.uint8)
    cv2.fillConvexPoly(mk, cv2.convexHull(uv.astype(np.float32)).astype(np.int32), 1)
    return fg, mg, mg <= 30, mk.astype(bool), s, fen      # modell_bild: Kanten = 25, Schattierung >= 70


def _orient_bild(pfad, x, b, kopf):
    """Bild Foto (Fotokanten rot) | Modell | Modell in der gemessenen besten Lage, Fleck gelb umrandet, Kopfzeile mit den gepaarten Treffern."""
    import cv2
    fg, mg, fe, mk, var = x["_bild"]; H, W = fg.shape; ys, xs = np.nonzero(mk); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    fl = dict(LAGEN)[var]; mv = mg.copy()
    if fl is not None: mv[y0:y1, x0:x1] = cv2.flip(mg[y0:y1, x0:x1], fl)
    a = cv2.cvtColor(fg, cv2.COLOR_GRAY2BGR); a[fe] = (0, 0, 255)
    kont = cv2.findContours(mk.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    tafeln = []
    for t, img in (("Foto " + x["foto"][:34], a), ("Modell (direkt)", cv2.cvtColor(mg, cv2.COLOR_GRAY2BGR)), (f"Modell {var}", cv2.cvtColor(mv, cv2.COLOR_GRAY2BGR))):
        img = img.copy(); cv2.drawContours(img, kont, -1, (0, 230, 255), 2)
        k = np.full((34, W, 3), 255, np.uint8); cv2.putText(k, t, (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA); tafeln.append(np.vstack([k, img]))
    z = np.hstack(tafeln); k = np.full((40, z.shape[1], 3), 255, np.uint8); cv2.putText(k, kopf[:150], (6, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA)
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True); cv2.imwrite(pfad, np.vstack([k, z]), [cv2.IMWRITE_JPEG_QUALITY, 85]); return pfad


def fotokanten(g, min_px=None):
    """Fotokanten fuer die Orientierungsmessung: fotokanten_tor.otsu_canny, dann nur zusammenhaengende Kantenzuege >= min_px (ORIENT_KANTE_MIN_PX) -
    Mauerwerksfugen/JPEG-Rauschen zerfallen in kurze Stuecke, Bauteilkanten sind lang (sonst Zufallstreffer > ORIENT_ZUFALL_MAX, Fleck 2/3 am 004625)."""
    import cv2, fotokanten_tor as FK
    e = FK.otsu_canny(g); mp = ORIENT_KANTE_MIN_PX if min_px is None else min_px
    n, lab, st, _ = cv2.connectedComponentsWithStats(e.astype(np.uint8), connectivity=8)
    return np.isin(lab, np.nonzero(st[:, cv2.CC_STAT_AREA] >= mp)[0][1:]) & e


def _gewinne(r):
    """orientierung_pruefen-Ergebnis -> {lage: Gewinn der eigenen Kanten (lage - direkt) oder None (< EIGEN_MIN eigene Kantenpixel: Lage hier nicht unterscheidbar)}."""
    return {v: (round(r["eigen"][v]["lage"] - r["eigen"][v]["direkt"], 3) if r["eigen"][v]["n"] >= EIGEN_MIN else None) for v, _ in LAGEN[1:]}


def _regel(d, marge):
    """Gepaarte Gewinne einer Lage ueber die Fotos -> (klar besser?, median, n_besser, n)."""
    d = [x for x in d if x is not None]; nb = int(sum(x >= marge for x in d)); med = round(float(np.median(d)), 3) if d else None
    return (len(d) >= ORIENT_N_MIN and nb >= ORIENT_N_MIN and nb >= ORIENT_MEHRHEIT * len(d) and med >= marge), med, nb, len(d)


def orientierung_messen(w, mesh, ray, fotos, band_m=None, n_max=ORIENT_N_MAX, marge=ORIENT_MARGE, bilder=None, log=print):
    """WIRKUNG der Klasse 'gespiegelt' (16.12., F0, KET184): Modellkanten gegen Fotokanten in 4 Lagen (direkt, links-rechts, oben-unten, 180 Grad) im Fleck-Kasten,
    je Foto GEPAART (gleiches Foto, gleiche Maske, gleiche Toleranz), richtungstreu, gewertet an den EIGENEN Kanten jeder Lage (orientierung_pruefen 'eigen').
    Fotos = anzeige_fotos (ganzer Kasten im Bild, groesste Abbildung + andere Blickrichtungen), hoechstens n_max. Toleranz je Foto = Rauschband band_m (m,
    tools/tiefenprobe_rauschen.json) in die Fleck-Tiefe projiziert, mind. ORIENT_TOL_PX.
    Urteil je Stelle: 'gespiegelt' nur wenn eine Lage in >= ORIENT_N_MIN Fotos UND >= ORIENT_MEHRHEIT der messbaren um >= marge besser trifft UND Median >= marge.
    EMPFINDLICHKEIT (Gegenprobe im selben Lauf): derselbe Fotoausschnitt im Maskenrahmen gespiegelt muss nach derselben Regel als diese Lage erkannt werden;
    sonst ist die Lage hier 'unempfindlich' (Messgeraet sieht sie nicht). 'ok' (Messung stuetzt die Wahl nicht) nur, wenn ALLE drei Lagen empfindlich sind; sonst
    'unempfindlich' (stuetzt_nutzerwahl None, kein Befund, Wahl bleibt). < ORIENT_N_MIN messbare Fotos = 'unbestimmt'. gespiegelt -> 'befund' fuer den Baustein.
    Gestalt kommt nie daraus: der Befund sagt nur 'Orientierung pruefen', die Form kommt aus Fotokanten des Bausteins."""
    import cv2, abweichung_klickseite as AK, ecken_klickseite as KS, fotokanten_tor as FK
    b = dict(mitte=w["mitte"], kasten=w.get("kasten")); g, weg = AK.anzeige_fotos(b, fotos, n=n_max); je = []
    for f in g:
        x = _messausschnitt(f, b, ray, mesh)
        if x is None: weg.append((f["name"], "Foto unlesbar / Ausschnitt leer")); continue
        fg, mg, mk_, mask, s, fen = x; tiefe = max(float(KS._tiefe(f["K"], np.asarray(w["mitte"], float))), 1e-3)
        tol = max(float(ORIENT_TOL_PX), (band_m or 0.0) * float(f["K"]["f_px"]) / tiefe * s); fe = fotokanten(fg)
        r = orientierung_pruefen(fe, mk_, mask, tol_px=tol, marge=marge, foto_grau=fg, modell_grau=mg)
        e = dict(foto=f["name"], treffer=r["treffer"], eigen=r["eigen"], gewinn=_gewinne(r), urteil=r["urteil"], zufall=r.get("zufall"), grund=r.get("grund"), n_modellkanten=r["n_modell"], tol_px=round(tol, 1), tiefe_m=round(tiefe, 2),
                 _bild=(fg, mg, fe, mask))
        if r["urteil"] != "unbestimmt":       # Gegenprobe: Foto im Maskenrahmen in Lage v gespiegelt -> Gewinn der Lage v (soll >= marge sein)
            ys, xs = np.nonzero(mask); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; e["gegenprobe"] = {}
            for v, code in LAGEN[1:]:
                fs = fg.copy(); fs[y0:y1, x0:x1] = cv2.flip(fg[y0:y1, x0:x1], code)
                e["gegenprobe"][v] = _gewinne(orientierung_pruefen(fotokanten(fs), mk_, mask, tol_px=tol, marge=marge, foto_grau=fs, modell_grau=mg))[v]
        je.append(e)
    gm = [x for x in je if x["urteil"] != "unbestimmt"]; E = dict(fleck=w.get("fleck"), bauteil=w.get("bauteil_finder"), seite=w.get("seite"), n_fotos=len(g), n_gemessen=len(gm),
                                                                 band_m=band_m, mass="eigene Kanten je Lage, richtungstreu", verworfen=[f"{n}: {t}" for n, t in weg][:12])
    gew = {}
    for v, _ in LAGEN[1:]:
        k, med, nb, n = _regel([x["gewinn"][v] for x in gm], marge); kg, medg, nbg, ng = _regel([x["gegenprobe"][v] for x in gm], marge)
        gew[v] = dict(klar=k, median=med, n_besser=nb, n=n, empfindlich=kg, gegenprobe_median=medg, gegenprobe_n_besser=nbg, gegenprobe_n=ng,
                      lage_urteil="gestuetzt" if k else ("widerlegt" if kg else "unempfindlich"))
    E["gewinn_je_lage"] = gew
    klar = {v: e for v, e in gew.items() if e["klar"]}; leer = [v for v, e in gew.items() if not e["empfindlich"]]
    if len(gm) < ORIENT_N_MIN:
        E.update(urteil="unbestimmt", beste=None, stuetzt_nutzerwahl=None, grund=f"nur {len(gm)} messbare Fotos (< {ORIENT_N_MIN})")
    elif klar:
        v = max(klar, key=lambda k: klar[k]["median"])
        E.update(urteil="gespiegelt", beste=v, stuetzt_nutzerwahl=True, grund=f"{v}: in {klar[v]['n_besser']}/{klar[v]['n']} Fotos um >= {marge} besser, Median-Gewinn {klar[v]['median']:+.3f}")
    else:
        v = max(gew, key=lambda k: gew[k]["median"] if gew[k]["median"] is not None else -9); t = (f"beste {v}: Median {gew[v]['median']}, besser in {gew[v]['n_besser']}/{gew[v]['n']}; "
                                                                                             f"noetig >= {ORIENT_N_MIN} und >= {ORIENT_MEHRHEIT:.0%}, Median >= {marge}")
        if leer:
            E.update(urteil="unempfindlich", beste=None, stuetzt_nutzerwahl=None,
                     grund=f"keine Lage klar besser ({t}), aber Gegenprobe (Foto gespiegelt) nicht erkannt fuer {', '.join(leer)} - Messgeraet sieht diese Spiegelung hier nicht, Wahl bleibt")
        else: E.update(urteil="ok", beste="direkt", stuetzt_nutzerwahl=False, grund=f"keine Lage klar besser ({t}); Gegenprobe erkennt alle 3 Lagen - Messung stuetzt die Wahl nicht")
    zeig = E["beste"] if E["urteil"] == "gespiegelt" else max(gew, key=lambda k: gew[k]["median"] if gew[k]["median"] is not None else -9)
    if bilder and gm:
        x = max(gm, key=lambda x: x["gewinn"][zeig] if x["gewinn"][zeig] is not None else -9); x["_bild"] = x["_bild"] + (zeig,)
        E["bild"] = _orient_bild(os.path.join(bilder, f"orientierung_fleck{w.get('fleck')}.jpg"), x, b,
                                 f"Fleck {w.get('fleck')} {w.get('bauteil_finder') or ''}: {E['urteil']} | eigene Kanten {zeig}: direkt {x['eigen'][zeig]['direkt']:.2f} "
                                 f"{zeig} {x['eigen'][zeig]['lage']:.2f} (dieses Foto) | Median {gew[zeig]['median']}")
    E["je_foto"] = [{k: v for k, v in x.items() if k != "_bild"} for x in je]
    if E["urteil"] == "gespiegelt":
        E["befund"] = dict(art="orientierung", klasse="gespiegelt", fleck=w.get("fleck"), seite=w.get("seite"), bauteil=w.get("bauteil_finder"), baustein=baustein_name(w.get("bauteil_finder")),
                           variante=E["beste"], median_gewinn=gew[E["beste"]]["median"], mitte=w.get("mitte"), kasten=w.get("kasten"),
                           fotos=[dict(foto=x["foto"], gewinn=x["gewinn"][E["beste"]], eigen=x["eigen"][E["beste"]]) for x in gm],
                           tun=f"Baustein {baustein_name(w.get('bauteil_finder'))}: Orientierung des Teils im Fleck-Kasten aus Fotokanten neu bestimmen (Messung: {E['beste']} passt besser)",
                           quelle="Foto-Rueckprojektion (Modellkanten gegen Fotokanten, gepaart je Foto) - nie Gestalt")
    log(f"ABWEICHUNG-WAHL ORIENTIERUNG Fleck {w.get('fleck')} {w.get('bauteil_finder') or ''}: {E['urteil']} ({E['grund']})" + (" -> BEFUND Baustein " + str(E['befund']['baustein']) if E.get("befund") else ""))
    return E


# 19.12.2026 (Zweig fenster-lage-1219, Finder-Arbeitsliste zone:fenster_f00_u22_z235-254 'lage'): der Pruefauftrag 'zone_lage' (ZONE_PRUEFUNG) wurde von
# NIEMANDEM gemessen - die Stelle blieb auf der Arbeitsliste, ob das Modell inzwischen stimmt oder nicht (Klasse: Arbeitsliste ohne Messung, wie
# 'gespiegelt' vor F0). Jetzt WIRKUNG 'lage': Modellkanten gegen Fotokanten im Kasten, je Foto ueber ein 3D-Versatzgitter (Weltmeter; Bildversatz = Jacobi
# der Projektion an der Kastenmitte x Versatz), richtungstreu wie orientierung_pruefen, ueber >= ORIENT_N_MIN Fotos gepaart. Sagt nur 'Lage stimmt' bzw.
# 'um (dx, dy, dz) verschoben' - die Lage selbst kommt weiter aus Fotokanten des Bausteins (nie aus dieser Messung).
def lage_gitter(such=None, schritt=None):
    """3D-Versatzgitter (N, 3) in Weltmetern, je Achse -such..+such im Abstand schritt (enthaelt (0, 0, 0))."""
    such = LAGE_SUCH_M if such is None else such; schritt = LAGE_SCHRITT_M if schritt is None else schritt
    a = np.round(np.arange(-such, such + schritt / 2, schritt), 6); X, Y, Z = np.meshgrid(a, a, a, indexing="ij")
    return np.c_[X.ravel(), Y.ravel(), Z.ravel()]


def lage_pruefen(foto_kanten, modell_kanten, maske, J, gitter, tol_px=ORIENT_TOL_PX, foto_grau=None, modell_grau=None):
    """Treffer-Anteil der Modellkanten (in maske) an Fotokanten (<= tol_px, mit foto_grau/modell_grau richtungstreu +-RICHTUNG_TOL_GRAD) je 3D-Versatz des
    Gitters; Bildversatz = J (2x3, px je m) @ Versatz. -> dict(treffer (N,), n_modell, zufall, urteil 'gemessen'|'unbestimmt', grund)."""
    import cv2
    F = np.asarray(foto_kanten, bool); M = np.asarray(modell_kanten, bool) & np.asarray(maske, bool); H, W = F.shape
    yy, xx = np.nonzero(M); n0 = len(xx); mk = np.asarray(maske, bool)
    treu = foto_grau is not None and modell_grau is not None; nb = int(round(180.0 / RICHTUNG_TOL_GRAD))
    if treu:
        bf = (_richtung(foto_grau) // RICHTUNG_TOL_GRAD).astype(int) % nb
        d1 = np.stack([cv2.distanceTransform((~(F & (bf == i))).astype(np.uint8), cv2.DIST_L2, 3) for i in range(nb)])
        dist = np.stack([np.min(d1[[(i - 1) % nb, i, (i + 1) % nb]], 0) for i in range(nb)])
        zufall = round(float(np.mean([(dist[i][mk] <= tol_px).mean() for i in range(nb)])), 3)
    else:
        dist = cv2.distanceTransform((~F).astype(np.uint8), cv2.DIST_L2, 3)[None]; zufall = round(float((dist[0][mk] <= tol_px).mean()), 3)
    G = np.asarray(gitter, float); leer = dict(treffer=np.zeros(len(G)), n_modell=n0, zufall=zufall)
    if n0 < 20: return dict(leer, urteil="unbestimmt", grund=f"nur {n0} Modellkantenpixel im Kasten")
    if zufall > ORIENT_ZUFALL_MAX: return dict(leer, urteil="unbestimmt", grund=f"Fotokanten zu dicht: Zufallstreffer {zufall:.0%} > {ORIENT_ZUFALL_MAX:.0%}")
    if n0 > LAGE_PX_MAX: s_ = np.linspace(0, n0 - 1, LAGE_PX_MAX).astype(int); yy, xx = yy[s_], xx[s_]
    bm = ((_richtung(modell_grau) // RICHTUNG_TOL_GRAD).astype(int) % nb)[yy, xx] if treu else np.zeros(len(xx), int)
    sh = G @ np.asarray(J, float).T; T = np.zeros(len(G))
    for i in range(0, len(G), 256):
        X = np.rint(xx[None] + sh[i:i + 256, :1]).astype(int); Y = np.rint(yy[None] + sh[i:i + 256, 1:2]).astype(int)
        ok = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
        d = dist[np.broadcast_to(bm[None], X.shape), np.clip(Y, 0, H - 1), np.clip(X, 0, W - 1)]
        T[i:i + 256] = (ok & (d <= tol_px)).sum(1) / float(len(xx))
    return dict(treffer=T, n_modell=n0, zufall=zufall, urteil="gemessen", grund=f"{len(xx)} Modellkantenpixel, Zufall {zufall:.0%}")


def lage_urteil(je, gitter, marge=ORIENT_MARGE, n_min=ORIENT_N_MIN):
    """Gepaart ueber die Fotos (je [{foto, treffer, urteil}]): bester Versatz = groesster mittlerer Treffer-Anteil (Gleichstand -> kleinerer Versatz).
    'verschoben' nur, wenn |Versatz| > LAGE_TOL_M UND der Versatz in >= n_min Fotos und >= ORIENT_MEHRHEIT der gemessenen um >= marge besser trifft als (0,0,0)
    UND der Median-Gewinn >= marge; sonst 'ok' (Messung stuetzt keinen Versatz). < n_min gemessene Fotos = 'unbestimmt'. -> dict(urteil, versatz_m, ...)."""
    G = np.asarray(gitter, float); gm = [x for x in je if x.get("urteil") != "unbestimmt"]
    if len(gm) < n_min: return dict(urteil="unbestimmt", versatz_m=None, n_gemessen=len(gm), grund=f"nur {len(gm)} messbare Fotos (< {n_min})")
    T = np.stack([np.asarray(x["treffer"], float) for x in gm]); i0 = int(np.argmin(np.linalg.norm(G, axis=1)))
    b = int(np.argmax(T.mean(0) - 1e-6 * np.linalg.norm(G, axis=1))); v = G[b]; g = T[:, b] - T[:, i0]
    nb_ = int((g >= marge).sum()); med = float(np.median(g)); n = len(gm)
    klar = nb_ >= n_min and nb_ >= ORIENT_MEHRHEIT * n and med >= marge
    E = dict(versatz_m=[round(float(x), 3) for x in v], betrag_m=round(float(np.linalg.norm(v)), 3), n_gemessen=n, n_besser=nb_, median_gewinn=round(med, 3),
             treffer_null=round(float(T[:, i0].mean()), 3), treffer_bester=round(float(T[:, b].mean()), 3),
             je_foto=[dict(foto=x.get("foto"), gewinn=round(float(gi), 3), treffer_null=round(float(t[i0]), 3)) for x, gi, t in zip(gm, g, T)])
    if np.linalg.norm(v) > LAGE_TOL_M and klar:
        return dict(E, urteil="verschoben", grund=f"Versatz {E['versatz_m']} m ({E['betrag_m']} > {LAGE_TOL_M}): in {nb_}/{n} Fotos um >= {marge} besser, Median {med:+.3f}")
    return dict(E, urteil="ok", grund=(f"bester Versatz {E['versatz_m']} m <= {LAGE_TOL_M}" if np.linalg.norm(v) <= LAGE_TOL_M else
                                       f"Versatz {E['versatz_m']} nicht klar besser ({nb_}/{n} Fotos >= {marge}, Median {med:+.3f})"))


def _jacobi(f, mitte, fen, s, h=0.05):
    """Bildversatz (Ausschnittpixel) je Weltmeter an der Kastenmitte: (2, 3) per zentraler Differenz der Projektion (ecken_klickseite.projiziere)."""
    import ecken_klickseite as KS
    m = np.asarray(mitte, float); P = np.vstack([m + h * e for e in np.eye(3)] + [m - h * e for e in np.eye(3)])
    uv = KS.projiziere(f["K"], P) * s; return ((uv[:3] - uv[3:]) / (2 * h)).T


def lage_messen(w, mesh, ray, fotos, n_max=ORIENT_N_MAX, marge=ORIENT_MARGE, bilder=None, log=print):
    """WIRKUNG der Klasse 'lage' (19.12.2026): je Foto lage_pruefen im Wahl-Kasten, Urteil lage_urteil; GEGENPROBE mit bekannter Dosis: jedes Foto um
    LAGE_PROBE_M waagrecht quer zur mittleren Blickrichtung verschoben -> der Versatz muss sich um genau diese Dosis aendern (+- 1,5 Gitterschritte), sonst
    'unempfindlich' (Messgeraet sieht hier keine Lage, Wahl bleibt). 'verschoben' -> befund fuer den Baustein (nur Ort + Versatz, nie Gestalt)."""
    import cv2, abweichung_klickseite as AK, ecken_klickseite as KS
    b = dict(mitte=w["mitte"], kasten=w.get("kasten")); g, weg = AK.anzeige_fotos(b, fotos, n=n_max); G = lage_gitter(); je, pj, blick, roh = [], [], [], []
    for f in g:
        x = _messausschnitt(f, b, ray, mesh)
        if x is None: weg.append((f["name"], "Foto unlesbar / Ausschnitt leer")); continue
        fg, mg, mk_, mask, s, fen = x; J = _jacobi(f, w["mitte"], fen, s)
        r = lage_pruefen(fotokanten(fg), mk_, mask, J, G, foto_grau=fg, modell_grau=mg); je.append(dict(foto=f["name"], **r))
        C, _ = KS.strahl(f["K"], [f["K"]["cx"], f["K"]["cy"]]); v = np.asarray(w["mitte"], float) - C; blick.append(v / (np.linalg.norm(v) + 1e-12)); roh.append((fg, mg, mk_, mask, J))
    E = dict(fleck=w.get("fleck"), bauteil=w.get("bauteil_finder"), seite=w.get("seite"), n_fotos=len(g), mass="Modellkanten gegen Fotokanten, 3D-Versatzgitter, richtungstreu",
             gitter_m=dict(such=LAGE_SUCH_M, schritt=LAGE_SCHRITT_M), verworfen=[f"{n}: {t}" for n, t in weg][:12])
    E.update(lage_urteil(je, G, marge=marge))
    if E["urteil"] != "unbestimmt":
        bm = np.mean(blick, 0); h = np.array([-bm[1], bm[0], 0.0]); h /= np.linalg.norm(h) + 1e-12; dg = LAGE_PROBE_M * h
        for (fg, mg, mk_, mask, J), x in zip(roh, je):
            sh = J @ dg; fs = cv2.warpAffine(fg, np.float32([[1, 0, sh[0]], [0, 1, sh[1]]]), (fg.shape[1], fg.shape[0]), borderMode=cv2.BORDER_REPLICATE)
            pj.append(dict(foto=x["foto"], **lage_pruefen(fotokanten(fs), mk_, mask, J, G, foto_grau=fs, modell_grau=mg)))
        P = lage_urteil(pj, G, marge=marge); erw = np.asarray(E["versatz_m"]) + dg
        abw = abs(float((np.asarray(P["versatz_m"]) - erw) @ h)) if P.get("versatz_m") is not None else None
        E["gegenprobe"] = dict(dosis_m=[round(float(x), 3) for x in dg], gefunden_m=P.get("versatz_m"), erwartet_m=[round(float(x), 3) for x in erw],
                               abweichung_m=None if abw is None else round(abw, 3), empfindlich=abw is not None and abw <= 1.5 * LAGE_SCHRITT_M)
        if E["urteil"] == "ok" and not E["gegenprobe"]["empfindlich"]:
            E.update(urteil="unempfindlich", grund=E["grund"] + f"; Gegenprobe {LAGE_PROBE_M} m nicht wiedergefunden (Abweichung {abw}) - Wahl bleibt")
    if bilder and roh and E.get("versatz_m") is not None:
        fg, mg, mk_, mask, J = roh[0]; a = cv2.cvtColor(fg, cv2.COLOR_GRAY2BGR); a[fotokanten(fg)] = (0, 0, 255); yy, xx = np.nonzero(mk_ & mask)
        for d_, col in (((0, 0, 0), (0, 200, 0)), (E["versatz_m"], (255, 120, 0))):
            sh = J @ np.asarray(d_, float); X = np.clip(np.rint(xx + sh[0]).astype(int), 0, a.shape[1] - 1); Y = np.clip(np.rint(yy + sh[1]).astype(int), 0, a.shape[0] - 1); a[Y, X] = col
        k = np.full((40, a.shape[1], 3), 255, np.uint8)
        cv2.putText(k, f"{w.get('fleck')}: {E['urteil']} {E['versatz_m']} m (gruen Modell, blau +Versatz, rot Foto)"[:110], (6, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
        os.makedirs(bilder, exist_ok=True); E["bild"] = os.path.join(bilder, f"lage_{str(w.get('fleck')).replace(':', '_')}.jpg"); cv2.imwrite(E["bild"], np.vstack([k, a]))
    if E["urteil"] == "verschoben":
        E["befund"] = dict(art="lage", klasse="lage", fleck=w.get("fleck"), seite=w.get("seite"), bauteil=w.get("bauteil_finder"), baustein=baustein_name(w.get("bauteil_finder")),
                           versatz_m=E["versatz_m"], mitte=w.get("mitte"), kasten=w.get("kasten"),
                           tun=f"Baustein {baustein_name(w.get('bauteil_finder'))}: Lage des Teils aus Fotokanten neu messen (Rueckprojektion sieht Versatz {E['versatz_m']} m)",
                           quelle="Foto-Rueckprojektion (Modellkanten gegen Fotokanten, gepaart je Foto) - nie Gestalt")
    log(f"ABWEICHUNG-WAHL LAGE Fleck {w.get('fleck')}: {E['urteil']} ({E['grund']})" + (f" Gegenprobe {E['gegenprobe']}" if E.get("gegenprobe") else ""))
    return E


def lage_anhaengen(A, L):
    """Arbeitsliste A: je 'lage'-Zeile die Messung (lage_messen, gleicher Fleck) als 'messung' anhaengen (Urteil, Versatz, Fotos) - Wahl bleibt (Nutzer entscheidet)."""
    M = {str(x.get("fleck")): x for x in L or []}
    for a in A:
        m = M.get(str(a.get("fleck")))
        if a.get("klasse") == "lage" and m: a["messung"] = {k: m.get(k) for k in ("urteil", "versatz_m", "betrag_m", "n_gemessen", "grund", "gegenprobe", "bild") if m.get(k) is not None}
    return A


# Notiz-Stichwort -> Ursache (Nutzerhinweis, nur Kennzeichnung der Fehlalarm-Ursache, nie Gestalt). Daten, kein Sonderfall je Bauteil.
NOTIZ_URSACHE = (("vegetation", ("baum", "aest", "ast ", "zweig", "laub", "strauch", "busch", "hecke", "efeu", "pflanze")),
                 ("malerei", ("malerei", "bild", "gemaelde", "gemälde", "fresko", "bemal", "plakat", "schrift", "wappen")),
                 ("nachbarbau", ("nachbar", "haus daneben", "anbau")),
                 ("fremdobjekt", ("fahne", "flagge", "auto", "bahn", "tram", "schild", "kabel", "draht", "mast", "laterne vor", "mensch", "person", "fahrrad", "gerüst", "geruest")))
VEGETATION = ("tree", "plant", "palm", "flower", "grass")


def fehlalarm_liste(D, finder=None):
    """WIRKUNG der Klasse 'ok' (16.12., F0): Modell stimmt laut Nutzer -> der Finder-Fleck ist ein FEHLALARM. Je Fehlalarm Ursache als Klasse
    (malerei | vegetation | fremdobjekt | nachbarbau | unbekannt) mit Quelle: 'finder_beleg' (abweichungsfinder.bild_klasse != modell bzw. foto_klassen-Stoerer),
    'nutzer_notiz' (Stichwort der Notiz, NOTIZ_URSACHE), 'finder_verdacht' (Malerei-Probe: Mehrheit der verorteten Kantenpunkte eben in der Wand, aber unter
    abweichungsfinder.FARB_ANTEIL), sonst 'unbekannt' (nie geraten). finder = abweichungen.json DESSELBEN STL (stl_sha1 = Wahl), sonst nicht als Beleg benutzt.
    -> Liste fuer Planschritt F1 (Finder-Ursache, Skill fehlersucher-luecke); Modell wird NIE geaendert."""
    import abweichungsfinder as AF
    q = D.get("quelle") or {}; B = {}; vermerk = None
    if finder:
        if finder.get("stl_sha1") and q.get("stl_sha1") and finder["stl_sha1"] == q["stl_sha1"]: B = {str(b.get("id")): b for b in finder.get("befunde") or []}
        else: vermerk = f"Finder-Liste stl_sha1 {finder.get('stl_sha1')} != Wahl {q.get('stl_sha1')}: nicht als Beleg benutzt"
    else: vermerk = "keine Finder-Liste desselben STL"
    N = D.get("notizen") or {}; out = []
    for w in D.get("wahlen") or []:
        if w.get("klasse") != "ok": continue
        b = B.get(str(w.get("fleck"))) if (not w.get("lauf") or not q.get("lauf") or w.get("lauf") == q.get("lauf")) else None
        n = N.get(str(w.get("fleck"))); nt = (n.get("text") if isinstance(n, dict) else n) or ""
        kand = []
        if b:
            kl, gr = AF.bild_klasse(b)
            if kl not in ("modell", "ungeprueft"):
                if kl == "fremdobjekt" and sum(float(v) for k, v in (b.get("foto_klassen") or {}).items() if k in VEGETATION) >= 0.5 * sum(float(v) for k, v in (b.get("foto_klassen") or {}).items() if k in AF.STOER): kl = "vegetation"
                kand.append(dict(ursache=kl, quelle="finder_beleg", grund=gr))
            fk = {k: float(v) for k, v in (b.get("foto_klassen") or {}).items() if k in AF.STOER and float(v) > 0}
            if fk and not kand:
                veg = sum(v for k, v in fk.items() if k in VEGETATION)
                kand.append(dict(ursache="vegetation" if veg * 2 >= sum(fk.values()) else "fremdobjekt", quelle="finder_beleg",
                                 grund="foto_klassen im Fleck: " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(fk.items(), key=lambda kv: -kv[1])[:3]) + " (unter der Finder-Mehrheit 0,5)"))
        for u, worte in NOTIZ_URSACHE:
            if nt and any(x in nt.lower() for x in worte): kand.append(dict(ursache=u, quelle="nutzer_notiz", grund=f"Notiz: {nt[:80]}")); break
        fp = (b or {}).get("farbkante_probe") or {}
        if fp.get("anteil_eben") is not None and float(fp["anteil_eben"]) > 0.5:
            kand.append(dict(ursache="malerei", quelle="finder_verdacht", grund=f"Malerei-Probe: anteil_eben {fp['anteil_eben']} (Mehrheit eben in der Wand) < FARB_ANTEIL {AF.FARB_ANTEIL}, fotos_eben {fp.get('fotos_eben')}"))
        rang = {"finder_beleg": 0, "nutzer_notiz": 1, "finder_verdacht": 2}; kand.sort(key=lambda k: rang[k["quelle"]])
        h = kand[0] if kand else dict(ursache="unbekannt", quelle="kein_finder_beleg" if not b else "finder_ohne_hinweis", grund="kein Beleg im Finder, keine Notiz - Ursache in F1 suchen")
        out.append(dict(fleck=w.get("fleck"), seite=w.get("seite"), bauteil=w.get("bauteil_finder"), finder_art=w.get("finder_art"), mitte=w.get("mitte"), kasten=w.get("kasten"),
                        auftrag=AUFTRAG["ok"][0], ursache=h["ursache"], quelle=h["quelle"], grund=h["grund"], kandidaten=kand, notiz=nt or None,
                        **({"finder_vermerk": vermerk} if vermerk else {}),
                        tun="Finder-Ursache pruefen (Skill fehlersucher-luecke, Planschritt F1): Fleck muss auf 'unklar/fremd' fallen, Modell NICHT aendern"))
    return out


def _finder_laden(od, finder=None):
    """Finder-Liste fuer die Fehlalarm-Ursachen: Pfad oder <od>/audit/abweichungen_liste.json (Kurzkette) bzw. abweichungen.json -> (dict|None, pfad|None)."""
    for p in ([finder] if finder else [os.path.join(od, "audit", "abweichungen_liste.json"), os.path.join(od, "audit", "abweichungen.json")]):
        try: return json.load(open(p)), p
        except (OSError, ValueError): continue
    return None, None


def wirkung_orientierung(D, od, fd, stl=None, finder=None, bilder=None, band_m=None, log=print):
    """Je Wahl 'gespiegelt': orientierung_messen am STL (Standard <wurzel>/modelle/stl/<obj>_1-87.stl = Stand der Stufe 'bauen') mit Fotos aus Klickfoto +
    festem Finder-Fotosatz (<od>/bestand/finder_fotosatz.json) + Finder-Fotos des Flecks (falls Finder desselben STL). Ohne STL: 'nicht_gemessen' (laut)."""
    return _wirkung(D, od, fd, "gespiegelt", lambda w, mesh, ray, fotos, band: orientierung_messen(w, mesh, ray, fotos, band_m=band, bilder=bilder, log=log),
                    stl=stl, finder=finder, band_m=band_m, log=log)


def wirkung_lage(D, od, fd, stl=None, finder=None, bilder=None, log=print):
    """Je Wahl 'lage' (19.12.2026): lage_messen am STL, Fotoquelle wie wirkung_orientierung. Ohne STL: 'nicht_gemessen' (laut)."""
    return _wirkung(D, od, fd, "lage", lambda w, mesh, ray, fotos, band: lage_messen(w, mesh, ray, fotos, bilder=bilder, log=log), stl=stl, finder=finder, band_m=0.0, log=log)


def sichtbar(f, w, ray, rand=None):
    """Sieht Kamera f die Mitte des Wahl-Kastens? Strahl Kamera -> Mitte am STL: erster Treffer nicht frueher als Abstand - halbe Kastendiagonale (rand)."""
    import ecken_klickseite as KS
    m = np.asarray(w["mitte"], float); C, _ = KS.strahl(f["K"], KS.projiziere(f["K"], m[None])[0]); v = m - C; L = float(np.linalg.norm(v))
    if rand is None: rand = 0.5 * float(np.linalg.norm(np.subtract(*w["kasten"]))) if w.get("kasten") else 0.5
    loc, _, _ = ray.intersects_location(C[None], (v / L)[None], multiple_hits=False)
    return not len(loc) or float(np.linalg.norm(loc[0] - C)) >= L - rand


def _wirkung(D, od, fd, klasse, messen, stl=None, finder=None, band_m=None, log=print):
    """Gemeinsamer Ablauf der Wirkungen je Wahl-Klasse: STL laden, Fotos je Wahl (Klickfoto + Finder-Fotos desselben STL + fester Finder-Fotosatz), messen."""
    G = [w for w in D.get("wahlen") or [] if w.get("klasse") == klasse]
    if not G: return [], None
    stl = stl or os.path.join(os.path.dirname(os.path.dirname(od)), "modelle", "stl", f"{os.path.basename(od)}_1-87.stl")
    if not os.path.exists(stl):
        for w in G: log(f"ABWEICHUNG-WAHL {klasse.upper()} NICHT GEMESSEN Fleck {w.get('fleck')}: kein STL ({stl})")
        return [dict(fleck=w.get("fleck"), bauteil=w.get("bauteil_finder"), urteil="nicht_gemessen", grund=f"kein STL {stl}") for w in G], None
    import abweichung_klickseite as AK, hashlib
    band = band_m if band_m is not None else rauschband_m()
    if band is None: log("ABWEICHUNG-WAHL WARNUNG: Rauschband tools/tiefenprobe_rauschen.json fehlt - Toleranz nur ORIENT_TOL_PX")
    mesh, ray = modell_laden(stl); sha = hashlib.sha1(open(stl, "rb").read()).hexdigest()[:16]
    try: satz = list(json.load(open(os.path.join(od, "bestand", "finder_fotosatz.json"))).get("kamera_liste") or [])
    except (OSError, ValueError): satz = []
    if not satz:
        # 19.12.2026 (fenster-lage-1219): Kurzketten-Repo 092236 ohne bestand/finder_fotosatz.json -> je Wahl nur das Klickfoto (n_namen 1), Orientierung UND
        # Lage still 'unbestimmt' (stiller Eingabeverlust). Jetzt laut + alle SfM-Kameras des Objekts (messprotokoll/K-*.json) als Kandidaten; anzeige_fotos
        # waehlt daraus wie bisher (ganzer Kasten im Bild, groesste Abbildung, verschiedene Blickrichtungen).
        import glob
        import kamera_sfm_guete as KSG; alle = []
        for p_ in sorted(glob.glob(os.path.join(od, "messprotokoll", "K-*.json"))):
            try: k_ = json.load(open(p_)).get("kamera")
            except (OSError, ValueError): continue
            alle.append(os.path.basename(p_)[2:-5])
            if KSG.klasse(k_) == "gut": satz.append(alle[-1])                 # nur SfM-'gut' (wie fotokanten_tor.kameras_waehlen), Rest gezaehlt
        log(f"ABWEICHUNG-WAHL WARNUNG: {os.path.join(od, 'bestand', 'finder_fotosatz.json')} fehlt/leer - Kandidaten = {len(satz)} SfM-'gut'-Kameras von {len(alle)} (messprotokoll)")
    F, _ = _finder_laden(od, finder); FB = {str(b.get("id")): b for b in (F or {}).get("befunde") or []} if F and F.get("stl_sha1") == (D.get("quelle") or {}).get("stl_sha1") else {}
    cache = {}; out = []
    for w in G:
        namen = list(dict.fromkeys(([w["foto"]] if w.get("foto") else []) + list((FB.get(str(w.get("fleck"))) or {}).get("fotos") or []) + satz))
        neu = [n for n in namen if n not in cache]
        if neu:
            ok, weg = AK.kameras_laden(od, fd, neu)
            for f in ok: cache[f["name"]] = f
            for n in neu: cache.setdefault(n, None)
            if weg: log(f"ABWEICHUNG-WAHL {klasse.upper()} Fleck {w.get('fleck')}: {len(weg)} von {len(neu)} Kameras nicht ladbar (z. B. {weg[0][0]}: {weg[0][1]}) - nie still")
        fotos = [cache[n] for n in namen if cache.get(n)]
        if not w.get("kasten"): out.append(dict(fleck=w.get("fleck"), urteil="unbestimmt", grund="Wahl ohne Fleck-Kasten")); continue
        n_vor = len(fotos); fotos = [f for f in fotos if sichtbar(f, w, ray)]                # 19.12.: Kasten vom Modell verdeckt -> Foto zeigt anderes Teil
        if len(fotos) < n_vor: log(f"ABWEICHUNG-WAHL {klasse.upper()} Fleck {w.get('fleck')}: {n_vor - len(fotos)} von {n_vor} Kameras sehen die Kastenmitte nicht (Modell davor) - verworfen, gezaehlt")
        E = messen(w, mesh, ray, fotos, band); E.update(stl=stl, stl_sha1=sha, n_kandidaten=len(fotos), n_namen=len(namen)); out.append(E)
    return out, sha


def stufe(objekt, aus=None, fotos_dir=None, log=print, stl=None, finder=None, bilder=None, rauschband_m=None):
    """Lesestufe: -> rc (0 gelesen, 3 keine Wahl). Schreibt aus (audit/abweichung_wahl.json): Arbeitsliste + Zaehlung je Klasse.
    WIRKUNG (16.12., F0, KET184 'Arbeitsliste ohne Abnehmer'): 'gespiegelt' -> Orientierungsmessung am STL (orientierung, befunde_baustein),
    'ok' -> finder_fehlalarme mit Ursache je Fehlalarm (Eingabe Planschritt F1)."""
    od = os.path.dirname(os.path.abspath(objekt)); p, herkunft = NW.pfad_waehlen(SCHALTER, od, WAHL_ART)
    if not p: log(f"ABWEICHUNG-WAHL keine Wahl ({herkunft}) - nichts zu tun"); return 3
    D = json.load(open(p))
    if D.get("format") not in FORMATE: raise SystemExit(f"{SCHALTER} ABGELEHNT ({p}): Format {D.get('format')} nicht in {FORMATE}")
    obj = json.load(open(objekt)); fd = fotos_dir or os.path.join(os.path.dirname(os.path.dirname(od)), obj.get("fotos_dir", ""))
    kl = [dict(foto=w["foto"], foto_sha256=w.get("foto_sha256"), kamera_sha256=w.get("kamera_sha256")) for w in D.get("wahlen") or [] if w.get("foto")]
    warn = NW.fotobezug_pruefen(kl, od, fd, SCHALTER, p, log=log)
    A = arbeitsliste(D); z = {}
    for x in A: z[x["klasse"]] = z.get(x["klasse"], 0) + 1
    log(f"ABWEICHUNG-WAHL {len(A)} Wahlen ({herkunft}): " + ", ".join(f"{k} {v}" for k, v in sorted(z.items())))
    for x in A: log(f"  {x['klasse']:10s} -> {x['auftrag']}: Fleck {x['fleck']} {x.get('seite') or ''} z {x['mitte'][2]:.1f} m")
    Ab = D.get("abgelehnt") or []
    for x in Ab: log(f"ABWEICHUNG-WAHL ABGELEHNT Fleck {x.get('fleck')} ({', '.join(map(str, x.get('klassen') or []))}): {'; '.join(x.get('gruende') or [])} - Nutzer bitte erneut tippen")
    O, sha = wirkung_orientierung(D, od, fd, stl=stl, finder=finder, bilder=bilder, band_m=rauschband_m, log=log)
    La, sha_l = wirkung_lage(D, od, fd, stl=stl, finder=finder, bilder=bilder, log=log); lage_anhaengen(A, La)   # 19.12.: Wirkung 'lage' (Pruefauftrag zone_lage)
    Fl, fp = _finder_laden(od, finder); FA = fehlalarm_liste(D, Fl)
    for x in FA: log(f"ABWEICHUNG-WAHL FEHLALARM Fleck {x['fleck']}: Ursache {x['ursache']} ({x['quelle']}: {x['grund'][:90]})")
    ZP = zonen_pruefauftraege(D)
    for z_ in ZP: log(f"ABWEICHUNG-WAHL MESSZONE {z_['zone']}: {', '.join(p_['art'] for p_ in z_['pruefungen'])} (Bauteil-Befunde {z_['bauteil_ids']}, {len(z_['belege'])} Klickfotos)")
    if aus:
        os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True)
        Nf = {k: (v["text"] if isinstance(v, dict) else v) for k, v in (D.get("notizen") or {}).items() if str(k) not in {str(x["fleck"]) for x in A}}
        json.dump(dict(format="abweichung_wahl_arbeitsliste_v3", quelle=p, herkunft=herkunft, zaehlung=z, kamera_neu=warn, arbeitsliste=[x for x in A if x["befund_fuer"] != "finder"],
                       finder_befunde=[x for x in A if x["befund_fuer"] == "finder"], notizen_ohne_klasse=Nf, abgelehnt=Ab, notiz_hinweis="Notizen = Beilage, nie Quelle der Gestalt",
                       orientierung=O, orientierung_stl_sha1=sha, befunde_baustein=[x["befund"] for x in O if x.get("befund")],
                       finder_fehlalarme=FA, finder_liste=fp, zonen_pruefauftraege=ZP,
                       lage=La, lage_stl_sha1=sha_l, befunde_lage=[x["befund"] for x in La if x.get("befund")]),
                  open(aus, "w"), indent=1, ensure_ascii=False)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sp = ap.add_subparsers(dest="befehl", required=True)
    l = sp.add_parser("lesen"); l.add_argument("export"); l.add_argument("--manifest", required=True); l.add_argument("--od", required=True); l.add_argument("--neu", action="store_true")
    s = sp.add_parser("stufe"); s.add_argument("objekt"); s.add_argument("--aus"); s.add_argument("--fotos")
    s.add_argument("--stl", help="STL fuer die Orientierungsmessung (Standard <wurzel>/modelle/stl/<obj>_1-87.stl)"); s.add_argument("--finder", help="abweichungen.json desselben STL (Fehlalarm-Ursachen, Finder-Fotos)")
    s.add_argument("--bilder", help="Ordner fuer Bilder Foto | Modell | gespiegelt-Variante (nie ins Repo)")
    a = ap.parse_args(argv)
    if a.befehl == "stufe": return stufe(a.objekt, a.aus, a.fotos, stl=a.stl, finder=a.finder, bilder=a.bilder)
    try: E = json.load(open(a.export)); M = json.load(open(a.manifest))
    except (OSError, ValueError) as x: print("ABWEICHUNG-WAHL FEHLER: nicht lesbar:", x); return 2
    p = NW.standard_pfad(a.od, WAHL_ART); alt = None if a.neu or not os.path.exists(p) else json.load(open(p))
    D, f = aus_export(E, M, alt)
    if f: print("ABWEICHUNG-WAHL FEHLER (nichts geschrieben):", "; ".join(f)); return 2
    schreiben(D, a.od); n_ab = sum(1 for x in D.get("abgelehnt") or [] if x.get("zeit") == E.get("zeit") and x.get("lauf") == E.get("lauf"))
    return RC_TEILWEISE if n_ab else 0


if __name__ == "__main__":
    sys.exit(main())
