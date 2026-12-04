#!/usr/bin/env python3
"""tauschtest.py - TAUSCHTEST-TOR gegen zirkulaere Messung (25.11.2026, modelle/ERKENNTNISSE.md 'Zirkulaere Messung dreimal an einem Tag').
Synonyme: Gegenprobe, Tauschtest, zirkulaer, Vormodell, Eingabe tauschen, Schwelle tauschen, Fotohaelften, misst ihr eigenes Vorergebnis.
Verwandt: tools/rund_aus_umriss.py achse_tor (erste Gegenproben: Verdecker 'stl'/'ohne', Fotohaelften-Streuung), tools/bestand_tor.py gegenprobe_gleicher_bereich
(Bildbereich getauscht), tools/merge_sperre.sh (liest audit/tauschtest.json). Vorlaeufer: keiner als generisches Tor.

ANLASS: dreimal an einem Tag mass eine Stufe ihr eigenes Vorergebnis: (1) Hoehenbezug im hand_vergleich = Median der Abweichungen, die er erklaeren soll,
(2) Treppenturm-Kreis mit dem Vormodell-STL als Verdecker (r 1,545..1,735 je Vormodell, Kameras egal), (3) Balkenkopf-Ausladung als Median nur der Punkte UEBER der
eigenen Schwelle. LEHRE: jede Messstufe braucht eine GEGENPROBE - Eingabe/Vormodell/Schwelle tauschen oder weglassen; das Ergebnis muss innerhalb der Fototoleranz
gleich bleiben, sonst misst sie sich selbst.

MUSTER (eine Funktion fuer jede Stufe):
  gegenprobe(stufe, groesse, primaer, gegen, streuung=None)  -> Eintrag
    gegen   = {name: dict(wert=..., prueft_primaer=True|False, art='vormodell'|'schwelle'|'eingabe'|'haelfte'|'unabhaengig')}
              prueft_primaer=True: die Variante nimmt/tauscht eine Eingabe, die die HAUPTMESSUNG benutzt (Vormodell, eigene Schwelle) -> Abweichung = ROT
              prueft_primaer=False: Vergleichsvariante (alter Weg, andere Quelle) -> Abweichung = WARNUNG
    streuung = Fotohaelften-Streuung (|a - b| / 2, haelften_streuung) -> Toleranz = max(TOL_MIN, TOL_K x Streuung) (wie achse_tor: 3 x Streuung, min 5 cm)
    status  = 'gruen' | 'warnung' | 'rot' | 'NICHT GEMESSEN' (Hauptwert oder jede Gegenprobe fehlt = rot, nie still)
  Die Stufe schreibt die Eintraege als Block 'tauschtest': {groesse: Eintrag} in ihr eigenes JSON (ebenen_masse.json je Vorbau, hoehen_angleich.json, ...).
TOR (Kette, nach dem Bau): pruefen() geht das REGISTER der Messstufen durch, die ein Vormodell/Zwischenergebnis derselben Kette oder ihre eigene Schwelle lesen
(MESS_STUFEN, mit Beleg Datei:Zeile), liest je Stufe ihren Block (oder einen Leser fuer aeltere Formate, z. B. achse_tor) und schreibt audit/tauschtest.json:
  stufen [...], rot [...], warnung [...], nicht_gemessen [...], ohne_tauschtest [...]  (Pflichtausgabe: Stufen OHNE Gegenprobe werden immer genannt).
  Stufe lief in diesem Lauf (Kettenbericht) bzw. Ausgabe vorhanden, aber KEIN Block = 'NICHT GEMESSEN' = ROT.
Aufruf: tauschtest.py <objekt.json> [--bericht gesamtkette_bericht.json --ab-schritt N] [--aus audit/tauschtest.json] [--seit EPOCH]
rc 0 = kein Rot, 5 = TAUSCHTEST ROT (Zeilen 'TAUSCHTEST ROT: <stufe>/<groesse>: ...'), 1 = Absturz.
"""
import sys, os, json, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import messwert as MW   # 04.12.2026 Klasse NaN: None/NaN/inf = NICHT GEMESSEN

TOL_MIN = 0.05      # m - kleinste Toleranz (Kantentiefe streut 0,1-0,15 m je Punkt; Median ueber Hunderte Punkte ~ cm) - wie rund_aus_umriss ACHSE_TOL_MIN
TOL_K = 3.0         # Toleranz = 3 x Fotohaelften-Streuung (wie rund_aus_umriss ACHSE_TOL_STREU)
RC_ROT = 5


def haelften_streuung(a, b):
    """Zwei Messungen aus je der Haelfte der Fotos -> Streuung des Gesamtwerts ~ |a - b| / 2 (None, wenn eine fehlt)."""
    if a is None or b is None: return None
    return abs(float(a) - float(b)) / 2.0


def toleranz(streuung, tol_min=TOL_MIN, k=TOL_K):
    return max(float(tol_min), k * float(streuung)) if streuung is not None else float(tol_min)


def gegenprobe(stufe, groesse, primaer, gegen, streuung=None, tol_min=TOL_MIN, k=TOL_K, einheit="m", quelle_tol=None):
    """Generischer Tauschtest einer Messgroesse. -> dict(stufe, groesse, status, primaer, toleranz, gegenproben{name: dict(wert, d, prueft_primaer, art, ausserhalb)}, gruende[])."""
    gr = []
    if streuung is not None and MW.endlich(streuung) is None:          # 04.12.2026: max(tol_min, k x NaN) = tol_min still - jetzt mit Hinweis
        gr.append(f"Streuung {MW.art(streuung)} -> Mindesttoleranz {tol_min} m"); streuung = None
    tol = toleranz(streuung, tol_min, k); gp = {}; rot = warn = False
    if MW.endlich(primaer) is None:                                     # 04.12.2026 Klasse NaN: NaN -> abs(d) > tol False -> frueher still 'gruen'
        return dict(stufe=stufe, groesse=groesse, status="NICHT GEMESSEN", primaer=None, toleranz=round(tol, 4), gegenproben={},
                    gruende=["Hauptwert fehlt" if primaer is None else f"NICHT GEMESSEN (Hauptwert {MW.art(primaer)})"] + gr)
    if not gegen:
        return dict(stufe=stufe, groesse=groesse, status="NICHT GEMESSEN", primaer=primaer, toleranz=round(tol, 4), gegenproben={}, gruende=["keine Gegenprobe gerechnet"])
    for n, G in gegen.items():
        G = G if isinstance(G, dict) else dict(wert=G)
        w = G.get("wert"); pp = bool(G.get("prueft_primaer", True)); e = dict(wert=w, prueft_primaer=pp, art=G.get("art", "eingabe"))
        if MW.endlich(w) is None:                                       # None/NaN/inf: Abhaengigkeit nicht geprueft (NaN frueher still 'gruen')
            e.update(wert=None, d=None, ausserhalb=None)
            gr.append(f"Gegenprobe '{n}' ohne Ergebnis" + (f" ({G['grund']})" if G.get("grund") else "") if w is None else f"Gegenprobe '{n}' NICHT GEMESSEN (wert {MW.art(w)})")
            if pp: rot = True                                                    # die Abhaengigkeit von der Eingabe ist dann NICHT geprueft
            gp[n] = e; continue
        d = float(w) - float(primaer); aus = abs(d) > tol + 1e-9; e.update(d=round(d, 4), ausserhalb=aus); gp[n] = e
        if aus:
            gr.append(f"'{n}' ({e['art']}) {w} statt {primaer} {einheit} (d {d:+.3f}, Toleranz {tol:.3f})" + (" -> Hauptmessung haengt an dieser Eingabe" if pp else " -> Vergleich"))
            if pp: rot = True
            else: warn = True
    alle_leer = all(v.get("wert") is None for v in gp.values())
    status = "NICHT GEMESSEN" if alle_leer else "rot" if rot else "warnung" if warn else "gruen"
    return dict(stufe=stufe, groesse=groesse, status=status, primaer=primaer, toleranz=round(tol, 4), streuung=None if streuung is None else round(float(streuung), 4),
                toleranz_quelle=quelle_tol or (f"max({tol_min} m, {k:g} x Fotohaelften-Streuung)" if streuung is not None else f"Mindesttoleranz {tol_min} m (keine Fotohaelften)"),
                gegenproben=gp, gruende=gr)


# ---------------------------------------------------------------- Register der Messstufen (Befund 25.11.2026, gesamtkette.py)
# Je Stufe: was sie aus derselben Kette (Vormodell/Zwischenmodell) oder aus ihrer eigenen Schwelle liest (Beleg Datei:Zeile), wo ihr Tauschtest steht.
# leser: Name der Lesefunktion unten (None = OHNE TAUSCHTEST, Pflichtausgabe 'ohne_tauschtest'). Zeilen = Stand Zweig agent-tauschtest 25.11.2026.
MESS_STUFEN = [
    dict(stufe="bauplan_rund_umriss", werkzeug="tools/rund_aus_umriss.py", datei="audit/koerper_auto.json", leser="lies_rund_achse",
         eingabe="Vormodell-STL als Verdecker (Achse/Radius des Rundkoerpers)", beleg="tools/rund_aus_umriss.py:868 (STL laden), :899-909 (Verdecker-Varianten); gesamtkette.py:918"),
    dict(stufe="bauplan_ebenen_masse", werkzeug="tools/ebenen_masse.py", datei="audit/ebenen_masse.json", leser="lies_block_je_eintrag",
         eingabe="eigene Schwelle: Ausladung = Median um den Modus NUR der Punkte w > 0,4 m (Median-ueber-Schwelle)", beleg="tools/ebenen_masse.py:124 (vorn = w > 0.4), gesamtkette.py:826"),
    dict(stufe="bauplan_hoehen", werkzeug="tools/hoehen_angleich.py", datei="audit/hoehen_angleich.json", leser="lies_block",
         eingabe="Vormodell-STL: Modell-Linien des gebauten STL (Fixpunkt-Rueckrechnung) als Ausgangshoehe jeder Korrektur", beleg="tools/hoehen_angleich.py:287-299 (L['PM'] aus dem STL), :238 (z_alt + delta); gesamtkette.py:933"),
    dict(stufe="hand_vergleich", werkzeug="tools/hand_vergleich.py", datei="audit/hand_vergleich.json", leser="lies_hand_bezug",
         eingabe="Hoehenbezug = Median der Abweichungen gegen die Hand (das, was er erklaeren soll); Fix belegter Bezug boden_dgm1 im Zweig agent-hoehenbezug", beleg="tools/hand_vergleich.py:139; gesamtkette.py:989"),
    dict(stufe="bestand_tor", werkzeug="tools/bestand_tor.py + tools/teil_fotoform.py", datei="audit/bestand_tor.json", leser="lies_bestand_bereich",
         eingabe="ganzes Modell-STL als Verdecker der Zonen-F1 (teil_fotoform), Bildbereich aus dem eigenen Zonen-STL", beleg="tools/teil_fotoform.py:181; tools/bestand_tor.py gegenprobe_gleicher_bereich; gesamtkette.py:1056"),
    dict(stufe="bauplan_linien", werkzeug="tools/linien_bauteile.py", datei="audit/linien_auto.json", leser=None,
         eingabe="Balkenkopf-Ausladung = Median der w_med nur der Haufen UEBER der eigenen Schwelle (Fix Zweig agent-gesims, nicht gemergt)", beleg="tools/linien_bauteile.py:335; gesamtkette.py:878"),
    dict(stufe="fassaden_kette", werkzeug="tools/fassaden_kette.py -> steine_aus_foto.py", datei="audit/fassaden_kette.json", leser=None,
         eingabe="Vormodell-STL (+ LoD2-Nachbarn) als Verdecker fuer Fotosteine/Relief", beleg="tools/fassaden_kette.py:820; gesamtkette.py:723"),
    dict(stufe="bauplan_dachprofil", werkzeug="tools/dach_profil_wolke.py", datei="audit/dach_profil.json", leser=None,
         eingabe="Vormodell-STL: Achse c = Mitte der Wandscheibe des gebauten Hauptkoerpers, Scheiben relativ dazu", beleg="tools/dach_profil_wolke.py:124-127; gesamtkette.py:893"),
    dict(stufe="bauplan_sicht_stl", werkzeug="tools/innenwaende_finden.py --sicht_stl", datei=None, leser=None,
         eingabe="Vormodell-STL -> Sicht-Modell fuer die Innenwand-Orthos/-Oeffnungen", beleg="tools/innenwaende_finden.py:72; gesamtkette.py:796-801"),
    dict(stufe="bauplan_wandlage", werkzeug="tools/wandlage_fotokanten.py (+ fassade_ortho --messflaeche eben im NAECHSTEN Lauf)", datei="audit/wandlage_fotokanten.json", leser=None,
         eingabe="Wandversatz des VORLAUFS (schleife_korrekturen.json) setzt den Messkoerper der Orthos dieses Laufs (laufuebergreifende Rueckkopplung)", beleg="tools/fassade_ortho.py:61 (wandversatz), tools/wandlage_fotokanten.py:116-120; gesamtkette.py:749, :837"),
    dict(stufe="mono_relief", werkzeug="tools/relief_aus_fotos_mono.py --stl messkoerper", datei=None, leser=None,
         eingabe="Verdecker = Messkoerper (modellfrei seit 22.11., liegt aber auf dem Wandversatz des Vorlaufs)", beleg="tools/relief_aus_fotos_mono.py:8; gesamtkette.py:729, :738"),
    dict(stufe="bauteil_korrektur", werkzeug="tools/bauteil_korrektur.py", datei="audit/bauteil_korrektur.json", leser="lies_block",
         eingabe="Startwert = Messwert der Massliste (Vorergebnis derselben Kette), Probe-STL aus dem eigenen Generator; Gegenprobe: Start um einen Rasterschritt nach links/rechts getauscht",
         beleg="tools/bauteil_korrektur.py:195 (korrigiere, Tauschtest start_minus/plus), :206 (Masken der Fensterraender); gesamtkette.py:966"),
    dict(stufe="freiraum_tor", werkzeug="tools/freiraum_tor.py", datei="audit/freiraum_tor.json", leser="lies_block",
         eingabe="eigene Schwelle aus dem Modell: Marge je Kamera = 3 x Streuung von Kartentiefe/Modelltiefe (das gepruefte STL); Gegenprobe Marge x2 und nur Fusionstoleranz je roter Zone",
         beleg="tools/freiraum_tor.py:kamera_guete (Marge), :bewerten (Tauschtest-Block)"),
]
# Stufen, die ein Vormodell lesen, aber nur VERGLEICHEN (Tor/Bericht, kein Mass fliesst in den Bau): kein Tauschtest noetig, nur Bericht
VERGLEICHS_STUFEN = [
    dict(stufe="bauplan_abweichung", beleg="tools/ebenen_abweichung.py:40 (STL gegen Ebenen = Abweichungs-Tor)"),
    dict(stufe="kanten_fertig", beleg="gesamtkette.py:942 (kantenstufe --nur_bewerten am fertigen Modell)"),
    dict(stufe="fototor_bezug", beleg="gesamtkette.py:fototor_endstand (foto_tor_bezug: END-Modell gegen Foto, seit 04.12.2026 TOR77 nach dem letzten Bau)"),
]


def _lade(p):
    try: return json.load(open(p))
    except Exception: return None


def lies_block(J, st):
    """Standardformat: J['tauschtest'] = {groesse: Eintrag}."""
    if not isinstance(J, dict) or not isinstance(J.get("tauschtest"), dict): return None      # Block fehlt -> NICHT GEMESSEN
    T = J["tauschtest"]                                                                       # {} = Stufe hatte nichts Belegtes zu pruefen -> nicht anwendbar
    return [dict(e, stufe=st["stufe"], groesse=e.get("groesse") or g) for g, e in T.items() if isinstance(e, dict)]


def lies_block_je_eintrag(J, st):
    """ebenen_masse.json: {vorbau_id: {..., 'tauschtest': {groesse: Eintrag}}}. Leere Datei {} = kein Vorbau gemessen -> nicht anwendbar ([])."""
    if not isinstance(J, dict): return None
    out = []; ohne = []
    for k, v in J.items():
        if not isinstance(v, dict): continue
        T = v.get("tauschtest")
        if isinstance(T, dict) and T: out += [dict(e, stufe=st["stufe"], groesse=f"{k}:{g}") for g, e in T.items() if isinstance(e, dict)]
        elif v.get("ausladung") is not None: ohne.append(k)
    out += [dict(stufe=st["stufe"], groesse=f"{k}:ausladung", status="NICHT GEMESSEN", gruende=["Ausladung ohne Tauschtest-Block (alter Stand der Stufe?)"]) for k in ohne]
    return out


def lies_rund_achse(J, st):
    """rund_aus_umriss: koerper_auto.json haufen[].umriss.achse_tor (gruen/warnung/rot) - Verdecker 'stl' als Hauptmessung = vom Vormodell abhaengig -> Warnung wird ROT."""
    out = []
    for h in (J or {}).get("haufen") or []:
        U = h.get("umriss") or {}
        if not U: continue
        T = U.get("achse_tor"); nm = f"{h.get('id', 'rund')}:achse"
        if not T: out.append(dict(stufe=st["stufe"], groesse=nm, status="NICHT GEMESSEN", gruende=["umriss ohne achse_tor (--ohne-gegenprobe oder alter Stand)"])); continue
        s = T.get("status"); gr = list(T.get("warnungen") or []) + ([T["veto"]] if T.get("veto") else [])
        if U.get("verdecker") == "stl" and s == "warnung": s = "rot"; gr.append("Hauptmessung mit Verdecker 'stl' (Vormodell) und Gegenprobe ausserhalb der Toleranz")
        out.append(dict(stufe=st["stufe"], groesse=nm, status=s, primaer=dict(x=U.get("x"), y=U.get("y"), r=U.get("r")), toleranz=T.get("toleranz"),
                        gegenproben=T.get("gegenproben"), gruende=gr, verdecker=U.get("verdecker")))
    return out


def lies_hand_bezug(J, st):
    """hand_vergleich: belegter Hoehenbezug (boden_dgm1, Zweig agent-hoehenbezug) gegen den statistischen Median. Ohne belegten Bezug: der Median ist zirkulaer -> ohne Tauschtest."""
    if not J: return None
    B = J.get("hoehenbezug_belegt")
    if not B or B.get("wert_m") is None:
        return None if J.get("hoehenbezug_m") is not None else []
    s_ = B.get("unsicherheit_m"); e = gegenprobe(st["stufe"], "hoehenbezug_m", B["wert_m"], {"median_statistisch": dict(wert=J.get("hoehenbezug_m"), prueft_primaer=False, art="eingabe")},
                                                streuung=s_, quelle_tol="max(5 cm, 3 x Unsicherheit des DGM1-Bodenpaars)")
    return [e]


def lies_bestand_bereich(J, st):
    """bestand_tor: Gegenprobe im gleichen Bildbereich je roter Zone (Bereich getauscht). Ohne rote Zone keine Gegenprobe noetig -> 'gruen (keine rote Zone)'."""
    if not J: return None
    gp = J.get("gegenprobe") or {}; out = []
    for z, e in (J.get("zonen") or {}).items():
        if e.get("urteil") == "RUECKSCHRITT" and z not in gp:
            out.append(dict(stufe=st["stufe"], groesse=f"{z}:f1", status="NICHT GEMESSEN", gruende=["rote Zone ohne Gegenprobe im gleichen Bildbereich"]))
    for z, g in gp.items():
        u = g.get("urteil"); out.append(dict(stufe=st["stufe"], groesse=f"{z}:f1", status="gruen" if u in ("gleich", "besser") else "rot", primaer=g.get("neu"),
                                             gruende=[f"vereinigter Bereich: {u} ({g.get('alt')} -> {g.get('neu')})"]))
    return out


LESER = dict(lies_block=lies_block, lies_block_je_eintrag=lies_block_je_eintrag, lies_rund_achse=lies_rund_achse, lies_hand_bezug=lies_hand_bezug, lies_bestand_bereich=lies_bestand_bereich)


def gelaufen(bericht, ab, stufe):
    """True/False, ob die Stufe in diesem Lauf (Kettenbericht 'schritte' ab Index ab) lief; None = kein Bericht (dann gilt die Dateifrische)."""
    if not bericht: return None
    return any(e.get("stufe") == stufe for e in (bericht.get("schritte") or [])[ab:])


def pruefen(od, bericht=None, ab=0, seit=None, stufen=None):
    """Register durchgehen -> Bericht-Dict (stufen, rot, warnung, nicht_gemessen, ohne_tauschtest, vergleichsstufen)."""
    stufen = MESS_STUFEN if stufen is None else stufen
    E = []; ohne = []; nicht = []
    for st in stufen:
        lf = gelaufen(bericht, ab, st["stufe"]); p = os.path.join(od, st["datei"]) if st.get("datei") else None
        da = bool(p and os.path.exists(p)); frisch = da and (seit is None or os.path.getmtime(p) >= seit - 1)
        if lf is False or (lf is None and not frisch):
            E.append(dict(stufe=st["stufe"], status="nicht gelaufen", gruende=["Stufe lief in diesem Lauf nicht" if lf is False else "keine frische Ausgabe"]))
            if not st.get("leser"): ohne.append(dict(stufe=st["stufe"], werkzeug=st["werkzeug"], eingabe=st["eingabe"], beleg=st["beleg"], lief=False))
            continue
        if not st.get("leser"):
            ohne.append(dict(stufe=st["stufe"], werkzeug=st["werkzeug"], eingabe=st["eingabe"], beleg=st["beleg"], lief=True)); continue
        if not frisch:
            e = dict(stufe=st["stufe"], groesse="*", status="NICHT GEMESSEN", gruende=[f"{st['datei']} fehlt/nicht in diesem Lauf geschrieben"]); E.append(e); nicht.append(e); continue
        r = LESER[st["leser"]](_lade(p), st)
        if r is None:      # Leser findet weder Block noch alte Form: bei bekannter Zirkularitaet (hand_vergleich ohne Beleg) -> ohne Tauschtest, sonst NICHT GEMESSEN
            if st["leser"] == "lies_hand_bezug": ohne.append(dict(stufe=st["stufe"], werkzeug=st["werkzeug"], eingabe=st["eingabe"], beleg=st["beleg"], lief=True, hinweis="statistischer Median ohne belegten Bezug")); continue
            e = dict(stufe=st["stufe"], groesse="*", status="NICHT GEMESSEN", gruende=[f"{st['datei']} ohne Tauschtest-Block"]); E.append(e); nicht.append(e); continue
        if not r: E.append(dict(stufe=st["stufe"], status="nicht anwendbar", gruende=["nichts gemessen (kein Bauteil dieser Art)"])); continue
        for e in r:
            E.append(e)
            if e.get("status") == "NICHT GEMESSEN": nicht.append(e)
    rot = [f"{e['stufe']}/{e.get('groesse')}: " + "; ".join(e.get("gruende") or [])[:300] for e in E if e.get("status") in ("rot", "NICHT GEMESSEN")]
    warn = [f"{e['stufe']}/{e.get('groesse')}: " + "; ".join(e.get("gruende") or [])[:300] for e in E if e.get("status") == "warnung"]
    return dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stufen=E, rot=rot, warnung=warn, nicht_gemessen=[f"{e['stufe']}/{e.get('groesse')}" for e in nicht],
                ohne_tauschtest=ohne, vergleichsstufen=VERGLEICHS_STUFEN,
                regel=f"Gegenprobe (Vormodell/Schwelle/Eingabe getauscht) ausserhalb max({TOL_MIN} m, {TOL_K:g} x Fotohaelften-Streuung) = rot; Vergleichsvariante = Warnung; fehlt = NICHT GEMESSEN = rot")


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--bericht", help="Kettenbericht (gesamtkette) - welche Stufen in DIESEM Lauf liefen")
    ap.add_argument("--ab-schritt", type=int, default=0); ap.add_argument("--seit", type=float); ap.add_argument("--aus")
    a = ap.parse_args(argv)
    od = os.path.dirname(os.path.abspath(a.objekt)); aus = a.aus or os.path.join(od, "audit", "tauschtest.json")
    R = pruefen(od, _lade(a.bericht) if a.bericht else None, a.ab_schritt, a.seit)
    os.makedirs(os.path.dirname(aus), exist_ok=True); json.dump(R, open(aus, "w"), indent=1, ensure_ascii=False)
    for e in R["stufen"]:
        print(f"  {e['stufe']}/{e.get('groesse', '-')}: {e.get('status')}" + (f"  ({'; '.join(e.get('gruende') or [])[:200]})" if e.get("gruende") else ""))
    print("OHNE TAUSCHTEST: " + ("; ".join(f"{o['stufe']} ({o['eingabe'][:80]}; {o['beleg'][:60]})" for o in R["ohne_tauschtest"]) or "keine"))
    for w in R["warnung"]: print("TAUSCHTEST WARNUNG: " + w)
    for r in R["rot"]: print("TAUSCHTEST ROT: " + r, flush=True)
    print("->", aus)
    return RC_ROT if R["rot"] else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
