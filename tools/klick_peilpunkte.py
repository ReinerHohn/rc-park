#!/usr/bin/env python3
"""klick_peilpunkte.py - LESER + KETTENSTUFE fuer die Sammel-Klickseite (Klassen a Ecke/Anschlusskante, c Lage) (15.12.2026, P-D, Zweig klick-sammlung-1215).
Rueckweg der Seiten aus tools/klick_sammelseite.py (Export ecken_wahl_v1, geprueft mit dem BESTEHENDEN tools/ecken_wahl_lesen.pruefen inkl. Neuberechnung freier Punkte).

  lesen  <export.json ...> --manifest sammel_manifest.json --aus modelle/<obj>/wahlen/klick_peilpunkte.json [--dazu]
         -> Format klick_peilpunkte_v1 {quelle, punkte: {ID: {punkt, gewaehlt, verfahren, kandidat, klicks, klasse, bauteil, mitglieder}}, keine_wahl, keine_wahl_gruende}
         mehrere Exporte (mehrere Seiten) werden zusammengelegt; --dazu legt zu einer bestehenden Datei dazu. rc 0 geschrieben, 2 unbrauchbar (nichts geschrieben).
  pruefen <objekt.json> [--stl modell.stl] --aus audit/klick_peilpunkte.json
         KETTENSTUFE 'bauplan_klick_peilpunkte' (tools/gesamtkette.py): liest die VERSIONIERTE Wahl (tools/nutzer_wahl.py, Schalter RCPARK_KLICK_PEILPUNKTE,
         0 = aus) OHNE Umgebungsvariable, prueft Foto-Hash (anders/fehlt = SystemExit, laut) und misst je Peilpunkt den Abstand zur Modelloberflaeche.
         Abstand > tor_meter.METER_TOR (0,12 m) = ROT 'KLICK-PEILPUNKT <id> ... ROT' (die Nutzerwahl wird zum dauerhaften Foto-Pruefpunkt; ein Generator, der den
         Punkt verfehlt, faellt in JEDEM Lauf auf). rc 0 gemessen (auch mit ROT), 3 keine Wahl (nicht anwendbar), 2 Fehler.
  Bauteil-Stufen lesen die Punkte ueber punkte_fuer(od, klasse=, bauteil=) als Foto-Peilpunkte (z. B. Anschlusskanten, Fensterlage); Gestalt nie aus Wolke/LoD2.
Test: tools/test_klick_sammlung.py. Doku: Doku/projekt/pipeline/klick_sammlung_1215/README.md
Verwandt: tools/klick_buendel.py, tools/peil_anker.py, tools/nutzer_wahl.py"""
import argparse, json, os, re, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

FORMAT = "klick_peilpunkte_v1"
SCHALTER = "RCPARK_KLICK_PEILPUNKTE"
WAHL_ART = "klick_peilpunkte"


def aus_exporten(exporte, manifest, alt=None):
    """exporte: Liste geladener ecken_wahl_v1-Dicts; manifest: klick_sammel_v1 (punkte -> klasse/bauteil/mitglieder). -> (dict, fehler[])."""
    import ecken_wahl_lesen as EW
    P = dict((alt or {}).get("punkte") or {}); kw = list((alt or {}).get("keine_wahl") or []); gr = dict((alt or {}).get("keine_wahl_gruende") or {}); f = []; ids = []
    M = (manifest or {}).get("punkte") or {}
    for d in exporte:
        fe = EW.pruefen(d)
        if fe: f += fe; continue
        ids.append(d.get("seite_id"))
        for n, w in EW.ecken_aus_export(d).items():
            if n not in M: f.append(f"Punkt {n}: nicht im Manifest der Sammelseite"); continue
            P[n] = dict(w, klasse=M[n]["klasse"], bauteil=M[n]["bauteil"], mitglieder=M[n]["mitglieder"], seite_id=d.get("seite_id"))
            if n in kw: kw.remove(n); gr.pop(n, None)
        for n in d.get("keine_wahl") or []:
            if n not in P and n not in kw: kw.append(n)
        gr.update({k: v for k, v in (d.get("keine_wahl_gruende") or {}).items() if k not in P})
    return dict(format=FORMAT, quelle=dict(werkzeug="tools/klick_peilpunkte.py", seiten=sorted({i for i in ids if i} | set(((alt or {}).get("quelle") or {}).get("seiten") or []))),
                punkte=P, keine_wahl=kw, keine_wahl_gruende=gr), f


def wahl_laden(od, fd=None, pfad=None, log=print):
    """Versionierte Wahl <od>/wahlen/klick_peilpunkte.json (Standard AN) -> dict oder None; Foto fehlt/Hash anders = SystemExit, Kamera neu = WARNUNG."""
    import nutzer_wahl as NW
    pfad, herkunft = NW.pfad_waehlen(SCHALTER, od, WAHL_ART, explizit=pfad)
    if not pfad: log(f"KLICK-PEILPUNKTE QUELLE: {herkunft}"); return None
    try: d = json.load(open(pfad))
    except (OSError, ValueError) as x: raise SystemExit(f"{SCHALTER} {pfad}: nicht lesbar ({x})")
    if not isinstance(d, dict) or d.get("format") != FORMAT or not isinstance(d.get("punkte"), dict): raise SystemExit(f"{SCHALTER} {pfad}: Format ist nicht {FORMAT}")
    log(f"KLICK-PEILPUNKTE QUELLE: {herkunft} ({pfad}, {len(d['punkte'])} Punkte, ohne Wahl {len(d.get('keine_wahl') or [])})")
    if od: NW.fotobezug_pruefen([k for w in d["punkte"].values() if w.get("gewaehlt") for k in (w.get("klicks") or [])], od, fd, SCHALTER, pfad, log)
    return d


def punkte_fuer(od, klasse=None, bauteil=None, fd=None, log=print):
    """Fuer Bauteil-Stufen: [(id, [x,y,z], eintrag)] der gewaehlten Peilpunkte (optional gefiltert nach Klasse / Regex auf den Bauteilnamen)."""
    d = wahl_laden(od, fd, log=log)
    if not d: return []
    return [(n, w["punkt"], w) for n, w in sorted(d["punkte"].items()) if w.get("gewaehlt") and (not klasse or w.get("klasse") == klasse)
            and (not bauteil or re.search(bauteil, w.get("bauteil") or ""))]


def abstaende(punkte, stl):
    """Abstand je Punkt zur Modelloberflaeche (m, Modellmassstab wie ecken_klickseite: STL 1:87 in mm)."""
    import numpy as np, trimesh, fotokanten_tor as FK
    m = FK.stl_laden(stl, 87 / 1000.0); T = trimesh.Trimesh(m.vertices, m.faces, process=False)
    _, d, _ = trimesh.proximity.closest_point(T, np.array(punkte, float))
    return [float(x) for x in d]


def pruefen(objekt, stl=None, aus=None, log=print):
    import tor_meter as TM
    od = os.path.dirname(os.path.abspath(objekt)); obj = json.load(open(objekt))
    fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"]) if obj.get("fotos_dir") else None
    d = wahl_laden(od, fd, log=log)
    if not d: return 3, None
    G = {n: w for n, w in d["punkte"].items() if w.get("gewaehlt")}
    if not stl:
        import ecken_klickseite as KS; stl = KS.stl_finden(objekt)
    if not stl or not os.path.exists(stl): log(f"KLICK-PEILPUNKTE FEHLER: kein STL ({stl})"); return 2, None
    ab = abstaende([w["punkt"] for w in G.values()], stl) if G else []
    erg = []; rot = []
    for (n, w), a in zip(G.items(), ab):
        r = a > TM.METER_TOR; erg.append(dict(id=n, klasse=w.get("klasse"), bauteil=w.get("bauteil"), punkt=w["punkt"], abstand_m=round(a, 3), rot=r, verfahren=w.get("verfahren")))
        z = f"KLICK-PEILPUNKT {n} ({w.get('klasse')}, {str(w.get('bauteil'))[:40]}): Modell-Abstand {a:.3f} m" + (f" > {TM.METER_TOR} m ROT" if r else " ok")
        log(z)
        if r: rot.append(z)
    R = dict(werkzeug="tools/klick_peilpunkte.py", stl=stl, tor_m=TM.METER_TOR, n_gewaehlt=len(G), n_rot=len(rot), keine_wahl=d.get("keine_wahl") or [], punkte=erg, rot=rot,
             zeile=f"KLICK-PEILPUNKTE: {len(G)} Nutzer-Peilpunkte, {len(rot)} ROT (> {TM.METER_TOR} m neben dem Modell), ohne Wahl {len(d.get('keine_wahl') or [])}")
    log(R["zeile"])
    if aus: os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True); json.dump(R, open(aus, "w"), indent=1, ensure_ascii=False)
    return 0, R


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sp = ap.add_subparsers(dest="befehl", required=True)
    l = sp.add_parser("lesen"); l.add_argument("exporte", nargs="+"); l.add_argument("--manifest", required=True); l.add_argument("--aus", required=True); l.add_argument("--dazu", action="store_true")
    p = sp.add_parser("pruefen"); p.add_argument("objekt"); p.add_argument("--stl"); p.add_argument("--aus")
    a = ap.parse_args(argv)
    if a.befehl == "lesen":
        try: E = [json.load(open(x)) for x in a.exporte]; M = json.load(open(a.manifest))
        except (OSError, ValueError) as x: print("KLICK-PEILPUNKTE FEHLER: nicht lesbar:", x); return 2
        alt = json.load(open(a.aus)) if a.dazu and os.path.exists(a.aus) else None
        D, f = aus_exporten(E, M, alt)
        if f: print("KLICK-PEILPUNKTE FEHLER:", "; ".join(f)); return 2
        os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(D, open(a.aus, "w"), indent=1, ensure_ascii=False)
        print(f"KLICK-PEILPUNKTE {sum(1 for w in D['punkte'].values() if w.get('gewaehlt'))} Punkte gewaehlt, ohne Wahl {len(D['keine_wahl'])} -> {a.aus}"); return 0
    rc, _ = pruefen(a.objekt, a.stl, a.aus); return rc


if __name__ == "__main__":
    sys.exit(main())
