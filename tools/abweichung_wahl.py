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
Gestalt kommt nie aus der Wahl: sie sagt WAS und WO, die Form kommt weiter aus Fotokanten (SPEC_GESTALT_AUS_FOTOKANTEN).
Test: tools/test_abweichung_wahl.py. Doku: Doku/projekt/pipeline/abweichung_wahl_1216/README.md"""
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
ORIENT_TOL_PX = 3                  # Pixelabstand Modellkante -> Fotokante, bis zu dem eine Kante als getroffen zaehlt (= ecken_peilung.TOL_PX-Groessenordnung; Arbeitswert, Register)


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
        if k not in KLASSEN: weg(fk, f"Klasse {k!r} unbekannt"); continue
        if (w.get("strich") is not None or w.get("rahmen") is not None) and E["format"] != FORMAT: weg(fk, f"Klasse {k}: Strich/Rahmen gibt es erst ab {FORMAT}"); continue
        ff = form_fehler(w)
        if ff: weg(fk, f"Klasse {k}: {ff}"); continue
        if k in KLICK_NOETIG and not marke_punkt(w): weg(fk, f"Klasse {k} ohne Tipp auf die Stelle"); continue
        if marke_punkt(w):
            fo = next((x for x in fl["fotos"] if x["name"] == w.get("foto")), None)
            if fo is None: weg(fk, f"Foto {w.get('foto')} nicht im Manifest"); continue
            if not all(fo["x0"] - 1 <= u <= fo["x0"] + fo["w"] / fo["skala"] + 1 and fo["y0"] - 1 <= v <= fo["y0"] + fo["h"] / fo["skala"] + 1 for u, v in form_punkte(w)):
                weg(fk, f"Klasse {k}: Tipp/Zeichnung ausserhalb des Ausschnitts")
            if w.get("foto_sha256") and fo.get("foto_sha256") and w["foto_sha256"] != fo["foto_sha256"]: weg(fk, f"Klasse {k}: Foto-Hash anders als auf der Seite")
    for o in E.get("ohne_tipp") or []:     # Seite (ab 16.12.) meldet selbst Stellen mit Fehlerklasse ohne Tipp
        if str(o.get("fleck")) not in je_f: weg(o.get("fleck"), f"Seite meldet ohne Tipp: {o.get('klassen')}")
    return g, je_f, nf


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
    for fk, gr in je_f.items():
        fl = (M.get("flecken") or {}).get(fk) or {}
        ks = [w.get("klasse") for w in E.get("wahlen") or [] if str(w.get("fleck")) == fk]
        abgelehnt.append(dict(fleck=int(fk) if fk.isdigit() else fk, klassen=ks, gruende=gr, mitte=fl.get("mitte"), seite=fl.get("seite"), lauf=E.get("lauf"), zeit=E.get("zeit"),
                              notiz=notizen.get(fk), tun="Stelle bitte erneut beurteilen und im Foto tippen (Klickseite neu)"))
        log(f"ABWEICHUNG-WAHL ABGELEHNT Fleck {fk} ({', '.join(map(str, ks))}): {'; '.join(gr)} - bitte erneut tippen")
    for w in E.get("wahlen") or []:
        if str(w.get("fleck")) in je_f: continue
        fl = M["flecken"][str(w["fleck"])]; e = dict(fleck=w["fleck"], klasse=w["klasse"], auftrag=AUFTRAG[w["klasse"]][0], finder_art=fl.get("art"), seite=fl.get("seite"),
                                                     bauteil_finder=fl.get("bauteil"), mitte=fl["mitte"], kasten=fl.get("kasten"), lauf=E.get("lauf"), zeit=E.get("zeit"),
                                                     befund_fuer="finder" if w["klasse"] in FINDER_KLASSEN else "modell", export_format=E["format"])
        px = marke_punkt(w)
        if px:
            fo = next(x for x in fl["fotos"] if x["name"] == w["foto"]); C, d = KS.strahl(fo["K"], px)
            if w.get("strich") is not None: e["strich"] = [[round(float(a), 1), round(float(b), 1)] for a, b in w["strich"]]; e["form_ist"] = "Beilage (Schwerpunkt = Peilpunkt), nie Gestalt"
            if w.get("rahmen") is not None: e["rahmen"] = [round(float(a), 1) for a in w["rahmen"]]; e["form_ist"] = "Beilage (Mitte = Peilpunkt), nie Gestalt"
            e.update(foto=w["foto"], pixel=px, foto_sha256=w.get("foto_sha256") or fo.get("foto_sha256"), kamera_sha256=fo.get("kamera_sha256"),
                     strahl=dict(C=np.round(C, 4).tolist(), d=np.round(d, 6).tolist()), punkt_fleck_tiefe=np.round(strahl_punkt(C, d, fl["mitte"]), 3).tolist())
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
    offen = sorted(int(k) for k, fl in (M.get("flecken") or {}).items() if str(k).isdigit() and not any(gleich(w, k, fl.get("mitte")) for w in urteil))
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
        out.append(dict(auftrag=a, klasse=w["klasse"], weg=weg, fleck=w.get("fleck"), seite=w.get("seite"), mitte=w.get("mitte"), kasten=w.get("kasten"),
                        strahl=w.get("strahl"), punkt_fleck_tiefe=w.get("punkt_fleck_tiefe"), foto=w.get("foto"),
                        befund_fuer="finder" if w["klasse"] in FINDER_KLASSEN else ("offen" if w["klasse"] == "unklar" else "modell"),
                        **({"notiz": n["text"] if isinstance(n, dict) else n, "notiz_ist": "Beilage, nie Gestalt"} if n else {})))
    return sorted(out, key=lambda x: (list(AUFTRAG).index(x["klasse"]) if x["klasse"] in AUFTRAG else 99, str(x["fleck"])))


def erfunden_veto(D, punkt, rand_m=0.0):
    """Liegt punkt (Weltmeter) in einem Fleck-Kasten mit Klasse 'erfunden'? -> Liste der Wahlen (leer = kein Veto). Fuer Generatoren/Tore: 'Teil nicht bauen'."""
    P = np.asarray(punkt, float); hit = []
    for w in D.get("wahlen") or []:
        if w.get("klasse") != "erfunden" or not w.get("kasten"): continue
        a, b = np.minimum(*map(np.asarray, w["kasten"])) - rand_m, np.maximum(*map(np.asarray, w["kasten"])) + rand_m
        if ((P >= a) & (P <= b)).all(): hit.append(w)
    return hit


def orientierung_pruefen(foto_kanten, modell_kanten, maske=None, tol_px=ORIENT_TOL_PX, marge=ORIENT_MARGE):
    """ORIENTIERUNG PER FOTO-RUECKPROJEKTION (generisch, jedes Bauteil): Kantenbild des Fotos und des gerenderten Modells (gleiche Kamera, gleicher Ausschnitt,
    bool HxW). Treffer = Anteil der Modellkantenpixel (in maske) mit Fotokante <= tol_px. Varianten: direkt, links-rechts, oben-unten, 180 Grad (gespiegelt im
    Rahmen der Maske). -> dict(treffer{variante: anteil}, beste, urteil 'ok'|'gespiegelt'|'unbestimmt', grund). gespiegelt = beste Variante != direkt und
    um >= marge besser; unbestimmt = zu wenig Modellkanten (< 20 px)."""
    import cv2
    F = np.asarray(foto_kanten, bool); Mk = np.asarray(modell_kanten, bool); H, W = F.shape
    mk = np.ones((H, W), bool) if maske is None else np.asarray(maske, bool)
    ys, xs = np.nonzero(mk); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    dist = cv2.distanceTransform((~F).astype(np.uint8), cv2.DIST_L2, 3)
    def treffer(m):
        m = m & mk; n = int(m.sum()); return (float((dist[m] <= tol_px).sum()) / n) if n else 0.0, n
    var = {}
    for name, fl in (("direkt", None), ("links_rechts", 1), ("oben_unten", 0), ("180_grad", -1)):
        m = Mk.copy()
        if fl is not None: m[y0:y1, x0:x1] = cv2.flip(Mk[y0:y1, x0:x1].astype(np.uint8), fl).astype(bool)
        var[name] = treffer(m)
    n0 = var["direkt"][1]; T = {k: round(v[0], 3) for k, v in var.items()}
    if n0 < 20: return dict(treffer=T, beste=None, urteil="unbestimmt", grund=f"nur {n0} Modellkantenpixel im Fleck")
    beste = max(T, key=T.get)
    if beste != "direkt" and T[beste] >= T["direkt"] + marge: return dict(treffer=T, beste=beste, urteil="gespiegelt", grund=f"{beste} {T[beste]:.2f} > direkt {T['direkt']:.2f} + {marge}")
    return dict(treffer=T, beste=beste, urteil="ok", grund=f"direkt {T['direkt']:.2f}, beste {beste} {T[beste]:.2f}")


def stufe(objekt, aus=None, fotos_dir=None, log=print):
    """Lesestufe: -> rc (0 gelesen, 3 keine Wahl). Schreibt aus (audit/abweichung_wahl.json): Arbeitsliste + Zaehlung je Klasse."""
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
    if aus:
        os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True)
        Nf = {k: (v["text"] if isinstance(v, dict) else v) for k, v in (D.get("notizen") or {}).items() if str(k) not in {str(x["fleck"]) for x in A}}
        json.dump(dict(format="abweichung_wahl_arbeitsliste_v2", quelle=p, herkunft=herkunft, zaehlung=z, kamera_neu=warn, arbeitsliste=[x for x in A if x["befund_fuer"] != "finder"],
                       finder_befunde=[x for x in A if x["befund_fuer"] == "finder"], notizen_ohne_klasse=Nf, abgelehnt=Ab, notiz_hinweis="Notizen = Beilage, nie Quelle der Gestalt"),
                  open(aus, "w"), indent=1, ensure_ascii=False)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sp = ap.add_subparsers(dest="befehl", required=True)
    l = sp.add_parser("lesen"); l.add_argument("export"); l.add_argument("--manifest", required=True); l.add_argument("--od", required=True); l.add_argument("--neu", action="store_true")
    s = sp.add_parser("stufe"); s.add_argument("objekt"); s.add_argument("--aus"); s.add_argument("--fotos")
    a = ap.parse_args(argv)
    if a.befehl == "stufe": return stufe(a.objekt, a.aus, a.fotos)
    try: E = json.load(open(a.export)); M = json.load(open(a.manifest))
    except (OSError, ValueError) as x: print("ABWEICHUNG-WAHL FEHLER: nicht lesbar:", x); return 2
    p = NW.standard_pfad(a.od, WAHL_ART); alt = None if a.neu or not os.path.exists(p) else json.load(open(p))
    D, f = aus_export(E, M, alt)
    if f: print("ABWEICHUNG-WAHL FEHLER (nichts geschrieben):", "; ".join(f)); return 2
    schreiben(D, a.od); n_ab = sum(1 for x in D.get("abgelehnt") or [] if x.get("zeit") == E.get("zeit") and x.get("lauf") == E.get("lauf"))
    return RC_TEILWEISE if n_ab else 0


if __name__ == "__main__":
    sys.exit(main())
