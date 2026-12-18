#!/usr/bin/env python3
"""form_wahl_lesen.py <export.json> --aus <form_gewaehlt.json> - Rueckweg der Formwahl-Seite (tools/form_klickseite.py, 14.12.2026, Schema form_wahl_v1).
Prueft den Export (Format, je Wahl: Variante existiert im mitgelieferten Variantenverzeichnis, Parameter und Pruefsumme stimmen, >= 1 Klick mit Foto-Pruefsumme auf GENAU
diese Variante; ohne Variante ein Grund keine_passt/keine_wahl) und schreibt {"quelle", "bauteile": {ID: {variante, parameter, gewaehlt: true, klicks, zeit}},
"keine_wahl", "keine_wahl_gruende", "verworfen_fotos"}. rc 0 geschrieben, 2 unbrauchbar (nichts geschrieben).

EINSPEISUNG (wie anschlussdach_ecken, tools/nutzer_wahl.py, 16.12.2026): versionierte Datei modelle/<objekt>/wahlen/form_wahl.json gilt STANDARDMAESSIG;
Umgebungsvariable RCPARK_FORM_WAHL=<pfad> ueberschreibt, RCPARK_FORM_WAHL=0 schaltet ab. Gesetzt + Datei fehlt/unlesbar/Foto-Hash anders = laut abbrechen (kein stiller Rueckfall). Die Kettenstufen rufen die *_anwenden-Funktionen unten:
  traufe   -> tools/traufe_aus_fotos.py   (traufe_anwenden: Aussenkante a/z der Seite = gewaehlter Sweep-Kandidat)
  umgang   -> tools/umgang_aus_fotos.py   (umgang_anwenden: offen/geschlossen, Pfostenzahl je Wand)
  durchfahrt -> tools/durchfahrt_innen_fotos.py (durchfahrt_anwenden: Gewoelbe/flache Decke, Stirntiefe, Innenwaende)
Jede Anwendung traegt 'form_wahl' (Variante, Quelle, Klickzahl) in das Mess-JSON, damit im Lauf sichtbar ist, dass ein Klick die Messung ueberschrieben hat.
Verwandt: tools/form_klickseite.py, tools/test_form_klickseite.py, Doku/projekt/pipeline/ecken_klickseite_1214/README.md"""
import sys, os, json, math, argparse, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FORMAT = "form_wahl_v1"
SCHALTER = "RCPARK_FORM_WAHL"
GRUENDE = ("keine_passt", "keine_wahl")


def _psha(p):
    import form_klickseite as FK
    return FK.param_sha(p)


def pruefen(d):
    """-> Liste Fehlertexte (leer = gut)."""
    f = []
    if not isinstance(d, dict) or d.get("format") != FORMAT: return [f"Format ist nicht {FORMAT}"]
    V = d.get("varianten")
    if not isinstance(V, list) or not V: return ["varianten (Verzeichnis) fehlt"]
    verz = {b.get("bauteil"): {v.get("id"): v for v in b.get("varianten", [])} for b in V if isinstance(b, dict)}
    if not isinstance(d.get("wahlen"), list): return ["wahlen fehlt"]
    for w in d["wahlen"]:
        b = w.get("bauteil", "?")
        if b not in verz: f.append(f"Bauteil {b}: nicht im Variantenverzeichnis"); continue
        if w.get("variante") is None:
            if w.get("grund") not in GRUENDE: f.append(f"Bauteil {b}: ohne Variante muss grund {GRUENDE} stehen")
            continue
        v = verz[b].get(w["variante"])
        if v is None: f.append(f"Bauteil {b}: Variante {w['variante']} nicht im Verzeichnis"); continue
        if _psha(v.get("parameter")) != v.get("param_sha"): f.append(f"Bauteil {b}: Parameter des Verzeichnisses passen nicht zur Pruefsumme")
        if w.get("param_sha") != v.get("param_sha") or w.get("parameter") != v.get("parameter"): f.append(f"Bauteil {b}: gewaehlte Parameter weichen vom Verzeichnis ab")
        kl = w.get("klicks")
        if not (isinstance(kl, list) and kl and all(isinstance(k, dict) and k.get("foto") and k.get("foto_sha256") and k.get("variante") == w["variante"] for k in kl)): f.append(f"Bauteil {b}: Klick mit Foto-Pruefsumme auf Variante {w['variante']} fehlt")
    vf = d.get("verworfen_fotos", [])
    if not isinstance(vf, list) or not all(isinstance(x, dict) and x.get("bauteil") and x.get("foto") for x in vf): f.append("verworfen_fotos: Liste von {bauteil, foto} erwartet")
    return f


def gewaehlt_aus_export(d):
    return {w["bauteil"]: dict(variante=w["variante"], parameter=w["parameter"], gewaehlt=True, klicks=w["klicks"], zeit=w.get("zeit")) for w in d["wahlen"] if w.get("variante") is not None}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("export"); ap.add_argument("--aus", required=True); a = ap.parse_args(argv)
    try: d = json.load(open(a.export))
    except (OSError, ValueError) as x: print("FORM-WAHL FEHLER: nicht lesbar:", x); return 2
    f = pruefen(d)
    if f: print("FORM-WAHL FEHLER:", "; ".join(f)); return 2
    g = gewaehlt_aus_export(d); kw = [w["bauteil"] for w in d["wahlen"] if w.get("variante") is None]; gr = {w["bauteil"]: w["grund"] for w in d["wahlen"] if w.get("variante") is None}
    json.dump(dict(quelle=dict(werkzeug="tools/form_wahl_lesen.py", export=os.path.basename(a.export), seite_id=d.get("seite_id"), kamera_bezug=d.get("kamera_bezug"), format=FORMAT),
                   bauteile=g, keine_wahl=kw, keine_wahl_gruende=gr, verworfen_fotos=d.get("verworfen_fotos") or []), open(a.aus, "w"), indent=1, ensure_ascii=False)
    print(f"FORM-WAHL {len(g)} Bauteil(e) gewaehlt {({k: v['variante'] for k, v in g.items()})}; ohne Wahl {gr or '-'} -> {a.aus}"); return 0


# ---------------------------------------------------------------------------- Einspeisung in die Kettenstufen
WAHL_ART = "form_wahl"   # versionierte Wahl modelle/<objekt>/wahlen/form_wahl.json (tools/nutzer_wahl.py; MM83 15.12. + P-D 16.12.2026, int-integration-1216b vereint)


def wahl_laden(pfad=None, od=None, fd=None, log=print, bauteil=None):
    """-> form_gewaehlt.json (dict) oder None. EINE Signatur fuer beide Aufrufstile (MM83: wahl_laden(od=, fd=) bzw. P-D: wahl_laden(od=, bauteil=)).
    Reihenfolge (tools/nutzer_wahl.pfad_waehlen): Pfad > RCPARK_FORM_WAHL (Pfad; 0 = aus) > <od>/wahlen/form_wahl.json > keine.
    DAUERHAFT: mit od gilt die versionierte Wahl OHNE Umgebungsvariable (vorher verloren Kurzketten ohne Schalter die Durchfahrt-Wahl D5 still:
    Finder 54,30/54,59 statt 51,478). Gesetzt, aber unlesbar/falsch oder (mit od) Klick-Foto fehlt/Hash anders = SystemExit, Kamera neu = WARNUNG.
    fd fehlt -> fotos_dir aus <od>/objekt.json. bauteil: nur dessen Klick-Fotos pruefen (die Stufe wendet nur ihr Bauteil an); None = alle.
    Zeile 'FORM-WAHL QUELLE: <herkunft>' im Log."""
    import nutzer_wahl as NW
    pfad, herkunft = NW.pfad_waehlen(SCHALTER, od, WAHL_ART if od else None, explizit=pfad)
    if not pfad:
        if herkunft == "abgeschaltet": log(f"FORM-WAHL QUELLE: abgeschaltet ({SCHALTER}=0)")
        return None
    try: d = json.load(open(pfad))
    except (OSError, ValueError) as x: raise SystemExit(f"{SCHALTER} {pfad}: nicht lesbar ({x})")
    if not isinstance(d, dict) or not isinstance(d.get("bauteile"), dict): raise SystemExit(f"{SCHALTER} {pfad}: Format (Feld 'bauteile') fehlt")
    g = {b: e for b, e in d["bauteile"].items() if isinstance(e, dict) and e.get("gewaehlt") is True}
    if od: NW.fotobezug_pruefen([k for b, e in g.items() if bauteil in (None, b) for k in (e.get("klicks") or [])], od, fd or fotos_dir(od), SCHALTER, pfad, log)
    was = ", ".join(f"{b} {e.get('variante')}" for b, e in g.items()) or "nichts gewaehlt"
    log(f"FORM-WAHL QUELLE: {herkunft} {pfad} ({was}; Fotobezug {'geprueft' if od else 'nicht geprueft (ohne Objektordner)'})")
    return d


def fotos_dir(od):
    """Fotoordner des Objekts (objekt.json fotos_dir relativ zur Repo-Wurzel) fuer die Foto-Hash-Pruefung; None wenn unbekannt."""
    try: fd = json.load(open(os.path.join(od, "objekt.json"))).get("fotos_dir")
    except (OSError, ValueError): return None
    if not fd or os.path.isabs(fd): return fd or None
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(od))), fd)


def _eintrag(w, bauteil):
    e = (w or {}).get("bauteile", {}).get(bauteil)
    return e if e and e.get("gewaehlt") and e.get("klicks") else None


def _marke(e, bauteil, w):
    return dict(bauteil=bauteil, variante=e["variante"], schalter=SCHALTER, klicks=len(e["klicks"]), seite_id=(w.get("quelle") or {}).get("seite_id"))


def traufe_anwenden(E, seite, w):
    """Seitenergebnis E aus traufe_aus_fotos.auswerten + gewaehlter Kandidat (Bauteil 'traufe', Parameter seite/a/z). Andere Seite oder keine Wahl -> E unveraendert."""
    e = _eintrag(w, "traufe")
    if not e or e["parameter"].get("seite") != seite: return E
    p = e["parameter"]; E = dict(E); E.update(a_aussen=float(p["a"]), z_oben=float(p["z"]), form_wahl=_marke(e, "traufe", w), form_wahl_vorher=dict(a_aussen=E.get("a_aussen"), z_oben=E.get("z_oben")))
    return E


def umgang_anwenden(U, w):
    """umgang_auto-Dict + Wahl (Bauteil 'umgang'): geschlossen -> gefunden False (Generator baut keinen Umgang); offen -> Pfostenzahl je Wand aus den Parametern."""
    e = _eintrag(w, "umgang")
    if not e: return U
    p = e["parameter"]; U = copy.deepcopy(U); U["form_wahl"] = _marke(e, "umgang", w); U["form_wahl_vorher"] = dict(gefunden=U.get("gefunden"), pfosten_kanten=U.get("pfosten_kanten"))
    if p.get("umgang") == "geschlossen": U["gefunden"] = False; return U
    pf = p.get("pfosten") or {}
    for wd in U.get("waende", []):
        if wd.get("id") in pf and pf[wd["id"]]: wd["pfosten"] = int(pf[wd["id"]])
    if isinstance(U.get("pfosten_kanten"), list):
        U["pfosten_kanten"] = [int(pf[wd["id"]]) if wd.get("id") in pf and pf[wd["id"]] else U["pfosten_kanten"][i] for i, wd in enumerate(U.get("waende", [])[:len(U["pfosten_kanten"])])]
    return U


def durchfahrt_anwenden(B, fid, w):
    """Messung B (durchfahrt_innen_fotos.messen) + Wahl (Bauteil 'durchfahrt') -> (B', waende|None). gewoelbe: art gewoelbe (Prisma, innen entfaellt); flach: art/decke/stirn_vorn aus den Parametern.
    waende = {links, rechts} u-Lagen der Innenwaende (Variante 'Innenwand zurueck') oder None (Stirnkante)."""
    e = _eintrag(w, "durchfahrt")
    if not e or e["parameter"].get("fid") != fid: return B, None
    p = e["parameter"]
    if p.get("zwischenbogen"): raise SystemExit("FORMWAHL durchfahrt: Variante mit Zwischenbogen gewaehlt - kein Generator baut ihn, keine Messung (form_klickseite bietet D6 nicht an)")
    B = dict(B); B["form_wahl"] = _marke(e, "durchfahrt", w); B["ok"] = True
    if p.get("art") == "gewoelbe": B["art"] = "gewoelbe"; return B, None
    B["art"] = "flach"; B["decke"] = float(p["decke"]); B["stirn_vorn"] = float(p["stirn_vorn"])
    return B, p.get("waende")


if __name__ == "__main__":
    sys.exit(main())
