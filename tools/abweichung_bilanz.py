#!/usr/bin/env python3
"""abweichung_bilanz.py - KONVERGENZ-MESSGROESSE + ARBEITSLISTE aus audit/abweichungen.json (tools/abweichungsfinder.py) (05.12.2026,
Methode CLAUDE.md ganz oben, Nutzer 05.12.: "Der Abweichungsfinder ist der Motor der Schleife").
Verwandt: (wiederverwendet, nicht dupliziert) tools/abweichungsfinder.py (Flecken, Konstanten BUENDEL_M, Abdeckungskarte Element -> Befund-ids),
tools/ebenen_schleife.py (Flecken 'Form fehlt' als Arbeitsliste, Schluessel gerundet, nie zweimal derselbe verworfene Fleck), tools/auto_schleife.py
(Abnehmer: Pakete sind dort die ERSTE Quelle der Agentenauftraege). Nur Standardbibliothek (laeuft unter python3 -I wie auto_schleife).

1 BILANZ (Konvergenz-Messgroesse) je Lauf: Summe Schwere aller Flecken, Anzahl + Schwere je Art und je Seite, ungepruefte Elemente, gemessene Fotos.
  Die Schwere des Finders ist je Fleck auf die Quote normiert -> haengt nicht an der absoluten Fotozahl, wohl aber am Fotosatz (ungepaart).
  (05.12. abends, Methoden-Review Punkt 2, Nullkontrolle tools/abweichung_rauschen.py) EHRLICHES MASS:
  a) STRAFE 'ungeprueft': summe_bewertet = summe_schwere + Strafe je ungepruefte Element. Herleitung: Weglassen darf die Summe nie senken. Ein Element,
     das im Vorlauf gemessen war und jetzt ungeprueft ist, kostet mindestens seine Vorlauf-Schwere (Summe seiner Flecken laut Abdeckungskarte);
     mindestens aber die groesste Element- bzw. Einzelfleck-Schwere des Laufs (ein ungemessenes Teil ist nie billiger als das schlechteste gemessene).
  b) FESTER FOTOSATZ + STETIGER RESTWERT (abweichungen.json rest_je_foto: Kanten-Chamfer beidseitig + Silhouetten-XOR je Foto, ohne MIN_QUOTE/MIN_FLECK,
     Kappe KAPPE_M): Satz = Fotos mit Restwert im ersten Lauf der Epoche (gleiches SfM, gleicher Finder), danach NICHT geaendert. Verglichen werden nur
     Satzfotos, GEPAART je Foto. Fehlt ein Satzfoto (nicht gerendert/nicht lesbar), steht es LAUT in 'satz_fehlt' und zaehlt mit Strafe = rest_kappe_m
     (obere Schranke des Restwerts: Weglassen ist nie besser als jede Messung). Vom Kamera-Tor verworfene Fotos behalten ihren Restwert (zaehlen mit).
  c) BRUCH: aendert sich die SfM-Kamera eines Satzfotos (kam_hash), ist der Lauf nicht vergleichbar -> Urteil None 'BRUCH (neues SfM)', neue Epoche.
  d) MESSGERAET: finder_version (Quelltext-Hash) in jedem Verlaufseintrag. Wechsel -> Urteil None 'MESSGERAET GEAENDERT a -> b' im Verlauf, neue
     Epoche; ODER der Vorlauf wird mit dem neuen Finder nachgemessen (fortschreiben --vorlauf_json, gleiche finder_version) und dient als Bezug.
  e) URTEIL besser/schlechter/gleich nur ausserhalb des Rauschbands (tools/abweichung_rauschen.json): Schwere bewertet (ungepaart) gegen
     band.summe_schwere, Restwert (gepaart) gegen band.rest_mittel_m. 'schlechter', wenn eine schlechter ist; 'besser', wenn eine besser und keine
     schlechter. Ohne Rauschband-Datei Band 0 + Warnung im Text (nie still). Restwert zusaetzlich Vorzeichentest ueber die Satzfotos (P_VORZEICHEN):
     der Restwert ist deterministisch (Nullkontrolle Delta 0), ungerichtete Kleinaenderung ueber alle Fotos ist Rauschen, nicht Fortschritt.
2 ABGLEICH Vorlauf -> Lauf je Fleck (gleiche Art): Kandidat, wenn 3D-Abstand der Mitten <= BUENDEL_M (Finder-eigene Definition 'derselbe Befund' ueber
  Fotos) ODER beide Mitten gegenseitig im Kasten des anderen liegen (+ Voxelrand BUENDEL_M/2 = Aufloesung der Finder-Mitte; grosse Flecken wandern
  mit ihrer Form). Paarung gierig nach Abstand, 1:1. -> gleich / neu / verschwunden; jeder Fleck traegt eine SPUR-id (Lauf#id der ersten Sichtung).
3 ARBEITSPAKETE (06.12.: TEILFLECKEN eines zerlegten Sammelflecks - Finder-Feld teil_von - kommen nie ins selbe Paket, auch nicht ueber einen
  dritten Fleck; jeder Teil ist ein eigenes Paket mit Kasten, Kantenrichtung, Normale, Bauteil): Flecken des Laufs (ohne 'ungeprueft') werden gebuendelt, wenn Fehlerfamilie (fehlt = fehlt_kante/fehlt_umriss, zuviel =
  zuviel_kante/zuviel_umriss, versetzt) und Seite gleich sind und die Kaesten sich bis auf BUENDEL_M beruehren (dasselbe Stueck Geometrie, ein
  Agent). Paket: Lage (schwere-gewichtete Mitte, Kasten), Arten, Fotos (Haeufigkeit), Bilder, Element = kleinstes Element der Abdeckungskarte,
  das den Fleck enthaelt (None = 'fehlt' OHNE Bauteil = fehlende Geometrie, gueltige Arbeit), Laeufe gesehen (Spur). Sortierung: Schwere, dann Fotos.
  Ein Paket, dessen Leitfleck (Spur) schon in VERSUCHE_MAX = 2 Laeufen einen Agenten bekam und noch da ist, ruht (Memory: 2 flache Laeufe = Methode
  wechseln) -> im Bericht als 'erschoepft', nicht stumm.
Verlauf (fortgeschrieben, idempotent je Lauf): <AUS>/abweichung_verlauf/<objekt>/verlauf.jsonl (Bilanz + Abgleich je Lauf),
  .../<lauf>.json (Flecken mit Spur), .../versuche.json (Spur -> Laeufe mit Agentenauftrag).
Aufruf:  abweichung_bilanz.py fortschreiben --objekt schwabentor-1122 --lauf 1204j [--json modelle/<obj>/audit/abweichungen.json] [--top 5]
         abweichung_bilanz.py zeigen --objekt schwabentor-1122
rc 0 = fortgeschrieben/gezeigt, 2 = keine abweichungen.json bzw. --lauf fehlt.
         abweichung_bilanz.py fortschreiben ... --vorlauf_json NACHGEMESSEN.json   (Messgeraet geaendert: Vorlauf mit neuem Finder als Bezug)
Test: tools/test_abweichung_bilanz.py (Attrappen, < 2 s)."""
import os, sys, json, math, time, hashlib, argparse

T = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(T)
AUS = os.environ.get("AUTO_SCHLEIFE_AUS", "/media/oem/scan/rc-park_daten/auto_schleife")
RAUSCHEN = os.path.join(T, "abweichung_rauschen.json")   # Rauschband der Nullkontrolle (tools/abweichung_rauschen.py)
P_VORZEICHEN = 0.05          # B Restwert-Urteil nur, wenn die Fotos gerichtet besser/schlechter werden (Vorzeichentest, Konvention 5 %)
VERSUCHE_MAX = 2             # Memory feedback-vollautomatisch: 2 flache Laeufe = Methode wechseln
NULL_ARTEN = ("fremd_umriss", "farbkante_flach", "bildfest", "kamerarest_umriss", "rest_unbelegt")  # wie abweichungsfinder.NULL_ARTEN: belegte Nicht-Formfehler (Schwere 0), kein Arbeitspaket
FAMILIE = {"fehlt_kante": "fehlt", "fehlt_umriss": "fehlt", "zuviel_kante": "zuviel", "zuviel_umriss": "zuviel", "versetzt": "versetzt",
           "fehlt_bogen": "fehlt", "umriss_innen": "zuviel", "fehlt_koerper": "fehlt", "ebenenversatz": "versetzt"}   # AF2 06.12.: Bogen = fehlende Kante, Umriss innen = Modellumriss ohne Fotobeleg; M1 10.12.: Koerper vor der Flaeche fehlt


def verlauf_dir(objekt):
    d = os.path.join(AUS, "abweichung_verlauf", objekt); os.makedirs(d, exist_ok=True); return d


def buendel_m(d):
    """Identitaetsradius des Finders aus der Datei selbst (kein eigener Wert: ein anderes Lineal waere ein freier Faktor)."""
    v = (d.get("konstanten") or {}).get("BUENDEL_M")
    if not v: raise ValueError("abweichungen.json ohne konstanten.BUENDEL_M (Finder zu alt) - kein Abgleich moeglich")
    return float(v)


def liste_sha1(pfad, inhalt=None):
    """Pruefsumme der Finder-Liste OHNE Laufordner (12.12.2026, Laufzeit Schritt 4): die Liste traegt absolute Pfade (stl/objekt/bild) mit dem
    Laufordner; roh gehasht kann ein inhaltsgleiches Ergebnis eines Vorlaufs (tools/ergebnis_wiederverwendung.py) nie frisch sein. Laufwurzel =
    gemeinsamer Pfad von Listendatei und ihrem Feld 'stl' -> '<LAUF>'. Ohne absolutes 'stl' oder ohne gemeinsamen Pfad (nur '/'): roh (laut nicht noetig,
    gleiche Strenge wie vorher). Erzeuger (tiefenprobe_flecken) und alle Verbraucher (abweichung_bilanz, kurzkette, gesamtkette) nutzen NUR diese Funktion."""
    b = inhalt if inhalt is not None else open(pfad, "rb").read()
    try: stl = (json.loads(b) or {}).get("stl")
    except (ValueError, AttributeError, UnicodeDecodeError): stl = None
    if isinstance(stl, str) and os.path.isabs(stl):
        try: w = os.path.commonpath([os.path.abspath(pfad), stl])
        except ValueError: w = ""
        if w and w != os.sep: b = b.replace(w.encode("utf-8"), b"<LAUF>")
    return hashlib.sha1(b).hexdigest()


def tiefenprobe_pfad(jpfad):
    """11.12.2026 MM79: Kopie der Finder-Liste mit Spalte 'tiefenprobe' (tools/tiefenprobe_flecken.py nachprobe als Kettenstufe) liegt NEBEN der Liste im
    eigenen Audit des Laufs: <audit>/tiefenprobe/<stamm>_tiefenprobe.json (abweichungen.json -> abweichungen_tiefenprobe.json, abweichungen_liste.json ->
    abweichungen_liste_tiefenprobe.json). Gesamtkette und Kurzkette schreiben dorthin, abweichung_bilanz liest dort."""
    d, n = os.path.split(os.path.abspath(jpfad)); return os.path.join(d, "tiefenprobe", os.path.splitext(n)[0] + "_tiefenprobe.json")


def tiefenprobe_anlegen(d, inhalt, jpfad):
    """Spalte 'tiefenprobe' der Nachprobe in die geladene Finder-Liste d uebernehmen (nur ANZEIGE/Reihenfolge; Schwere, Flecken, finder_version bleiben).
    Frische per INHALT (MM71): nur wenn tiefenprobe_nachprobe.liste_sha1 == sha1(inhalt) und die Befundzahl gleich ist. -> Zeile (immer laut)."""
    tp = tiefenprobe_pfad(jpfad)
    if not os.path.isfile(tp): return f"TIEFENPROBE FEHLT ({tp}) - Reihenfolge nur nach Schwere"
    try: T_ = json.load(open(tp))
    except (OSError, ValueError) as e: return f"TIEFENPROBE UNLESBAR ({tp}: {type(e).__name__}) - Reihenfolge nur nach Schwere"
    k = T_.get("tiefenprobe_nachprobe") or {}; s = liste_sha1(jpfad, inhalt)
    if k.get("liste_sha1") != s: return f"TIEFENPROBE VERALTET (liste_sha1 {str(k.get('liste_sha1'))[:12]} != Liste {s[:12]}) - nicht benutzt, Reihenfolge nur nach Schwere"
    B0, B1 = d.get("befunde") or [], T_.get("befunde") or []
    if len(B0) != len(B1): return f"TIEFENPROBE UNGEPAART ({len(B1)} != {len(B0)} Befunde) - nicht benutzt"
    n = 0
    for b0, b1 in zip(B0, B1):
        if b1.get("tiefenprobe"): b0["tiefenprobe"] = b1["tiefenprobe"]; n += 1
    z = (k.get("zaehlung") or {})
    return (f"TIEFENPROBE: {n} Kantenflecken geprobt, Urteile {z.get('urteile')}, nicht messbar {z.get('nicht_messbar')} {z.get('nicht_messbar_gruende') or ''}"
            f" ({tp}) - 'abweichung' steht in der Arbeitsliste vor der Schwere-Ordnung")


def flecken(d):
    """Formflecken (ohne 'ungeprueft' = Messluecke)."""
    return [b for b in d.get("befunde", []) if b.get("art") != "ungeprueft" and b.get("mitte")]


def element_schwere(d):
    """-> (Element -> Summe Schwere seiner Flecken laut Abdeckungskarte, Menge der ungeprueften Elemente)."""
    sch = {b.get("id"): float(b.get("schwere") or 0) for b in flecken(d)}
    es = {e.get("element"): round(sum(sch.get(i, 0.0) for i in e.get("befunde") or []), 3) for e in d.get("abdeckung") or []}
    return es, {b.get("element") for b in d.get("befunde", []) if b.get("art") == "ungeprueft" and b.get("element")}


def strafe_ungeprueft(d, vor_elemente=None):
    """Strafe je ungepruefte Element (Herleitung im Kopf, a). vor_elemente = Element-Schwere des Vorlaufs. -> (summe, je_element)."""
    es, ung = element_schwere(d); vor = vor_elemente or {}
    s_max = max([float(b.get("schwere") or 0) for b in flecken(d)] + [v for k, v in es.items() if k not in ung] + [0.0])
    je = {e: round(max(float(vor.get(e) or 0.0), s_max), 3) for e in sorted(ung)}
    return round(sum(je.values()), 3), je


def finder_version(d):
    """Messgeraet-Kennung; alte Finder-Dateien ohne finder_version -> 'alt-<Hash der Konstanten>' (vergleichbar nur untereinander)."""
    return d.get("finder_version") or "alt-" + hashlib.sha1(json.dumps(d.get("konstanten") or {}, sort_keys=True).encode()).hexdigest()[:8]


def bilanz(d, vor_elemente=None):
    F = flecken(d); je_art, je_seite = {}, {}
    for b in F:
        for k, D in ((b["art"], je_art), (b.get("seite") or "?", je_seite)):
            e = D.setdefault(k, dict(n=0, schwere=0.0)); e["n"] += 1; e["schwere"] = round(e["schwere"] + float(b.get("schwere") or 0), 3)
    ss = round(sum(float(b.get("schwere") or 0) for b in F), 3); st, st_je = strafe_ungeprueft(d, vor_elemente); rj = d.get("rest_je_foto") or {}
    return dict(summe_schwere=ss, strafe_ungeprueft=st, strafe_je_element=st_je, summe_bewertet=round(ss + st, 3), n_flecken=len(F), je_art=je_art,
                je_seite=je_seite, ungeprueft=sum(1 for b in d.get("befunde", []) if b.get("art") == "ungeprueft"),
                fotos_gemessen=d.get("fotos_gemessen"), konstanten=d.get("konstanten") or {}, finder_version=finder_version(d),
                rest_je_foto={k: v.get("rest_m") for k, v in rj.items()} or None, kam_hash={k: v.get("kam_hash") for k, v in rj.items()} or None,
                rest_kappe_m=d.get("rest_kappe_m"), element_schwere=element_schwere(d)[0], kantenbeleg=kantenbeleg(d))


def kantenbeleg(d):
    """M1d 10.12.2026: Kennung der per Kantenbeleg (kamera_kanten_guete, haengt am STL des Laufs) zugelassenen Finder-Kameras. Gleicher Code, anderer
    Kantenbeleg-Satz = anderes Messgeraet fuer die UNGEPAARTE Schwere-Summe. Alte Finder-Dateien ohne Feld = keine solche Kamera (vor M1d)."""
    k = sorted(d.get("kantenbeleg_kameras") or [])
    return dict(n=len(k), sha=hashlib.sha1(json.dumps(k).encode()).hexdigest()[:12])


def rauschband(pfad=None, version=None):
    """-> (band, hinweis). Ohne Datei: Band 0 + laute Warnung im Urteilstext."""
    try:
        R = json.load(open(pfad or RAUSCHEN))
        if version is not None and R.get("finder_version") != version:
            return None, f"Rauschband fuer Finder {R.get('finder_version')} passt nicht zu {version}"
        if version is not None and R["band"].get("summe_bewertet") is None:
            return None, "kein Rauschband fuer die bewertete Schwere (inklusive Abdeckungsstrafe)"
        return R["band"], f"Rauschband {R.get('datum')}, Finder {R.get('finder_version')}"
    except (OSError, ValueError, KeyError):
        if version is not None:
            return None, f"kein Rauschband fuer Finder {version}"
        return dict(summe_schwere=0.0, rest_mittel_m=0.0), "KEIN RAUSCHBAND (tools/abweichung_rauschen.py nie gelaufen) - Band 0, jede Aenderung zaehlt"


def gepaart(b0, b1, satz):
    """Restwert je Satzfoto gepaart (fehlend = Kappe). -> dict(n, d_mittel, fehlt, bruch, besser_n, schlechter_n) oder None (kein Restwert/Satz)."""
    r0, r1 = b0.get("rest_je_foto"), b1.get("rest_je_foto")
    if not r0 or not r1 or not satz: return None
    kap = float(b1.get("rest_kappe_m") or b0.get("rest_kappe_m") or 4.0)
    h0, h1 = b0.get("kam_hash") or {}, b1.get("kam_hash") or {}
    bruch = sorted(k for k in satz if h0.get(k) and h1.get(k) and h0[k] != h1[k])
    d = [(kap if r1.get(k) is None else r1[k]) - (kap if r0.get(k) is None else r0[k]) for k in satz]
    nb, ns = sum(1 for x in d if x < -1e-6), sum(1 for x in d if x > 1e-6)
    return dict(n=len(satz), d_mittel=round(sum(d) / len(d), 5), fehlt=sorted(k for k in satz if r1.get(k) is None), bruch=bruch, kappe=kap,
                besser_n=nb, schlechter_n=ns, p_vorzeichen=round(vorzeichen_p(nb, ns), 4))


def _stufe(delta, band):
    return "gleich" if abs(delta) <= band else ("besser" if delta < 0 else "schlechter")


def vorzeichen_p(n_besser, n_schlechter):
    """Exakter zweiseitiger Vorzeichentest (Binomial p = 1/2) ueber die Fotos mit Aenderung. Der Restwert ist deterministisch (Nullkontrolle: gleiches
    STL -> Delta 0 je Foto), also ist sein Rauschen nicht die Wiederholung, sondern ungerichtete Kleinaenderung (neu vernetzt, andere Dreiecke) - die
    verteilt sich ueber die Fotos mit gemischtem Vorzeichen. Echte Aenderung wirkt in den Fotos, die die Stelle sehen, gleichgerichtet."""
    n = n_besser + n_schlechter
    if n == 0: return 1.0
    k = min(n_besser, n_schlechter)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def _ab(a, b): return math.dist(a, b)


def _im_kasten(p, k, rand):
    return bool(k) and all(k[0][i] - rand <= p[i] <= k[1][i] + rand for i in range(3))


def abgleich(alt, neu, bm):
    """alt/neu: Fleck-Listen (dict mit art, mitte, kasten). -> (paare [(i_alt, i_neu, abstand)], neu_idx, weg_idx)."""
    kand = []
    for i, a in enumerate(alt):
        for j, n in enumerate(neu):
            if a["art"] != n["art"]: continue
            dd = _ab(a["mitte"], n["mitte"])
            if dd <= bm or (_im_kasten(a["mitte"], n.get("kasten"), bm / 2) and _im_kasten(n["mitte"], a.get("kasten"), bm / 2)): kand.append((dd, i, j))
    kand.sort(); ua, un, paare = set(), set(), []
    for dd, i, j in kand:
        if i in ua or j in un: continue
        ua.add(i); un.add(j); paare.append((i, j, round(dd, 3)))
    return paare, [j for j in range(len(neu)) if j not in un], [i for i in range(len(alt)) if i not in ua]


def urteil(b0, b1, satz=None, band=None):
    """-> dict(urteil 'besser'|'schlechter'|'gleich'|None, ok, text, grund, schwere, rest, gepaart). None = nicht vergleichbar."""
    if not b0: return dict(urteil=None, ok=None, text="kein Vorlauf in der Verlaufsdatei", grund="kein_vorlauf")
    v0, v1 = b0.get("finder_version") or finder_version(b0), b1.get("finder_version") or finder_version(b1)
    if v0 != v1 or (b0.get("konstanten") or {}) != (b1.get("konstanten") or {}):
        return dict(urteil=None, ok=None, grund="messgeraet", text=f"MESSGERAET GEAENDERT {v0} -> {v1}: nicht vergleichbar, neue Epoche (oder Vorlauf "
                    f"nachmessen: abweichungsfinder.py --kameras_wie <vorlauf abweichungen.json> --stl <vorlauf-STL>, dann fortschreiben --vorlauf_json)")
    hinweis = "Rauschband uebergeben"
    if band is None: band, hinweis = rauschband()
    bs, br = float(band.get("summe_bewertet", band.get("summe_schwere")) or 0), float(band.get("rest_mittel_m") or 0)
    s0, s1 = b0.get("summe_bewertet", b0["summe_schwere"]), b1.get("summe_bewertet", b1["summe_schwere"])
    us = _stufe(s1 - s0, bs)
    t = f"Schwere bewertet {s0:.2f} -> {s1:.2f} ({s1 - s0:+.2f}, Band +-{bs:.2f}: {us}), Flecken {b0['n_flecken']} -> {b1['n_flecken']}"
    k0, k1 = b0.get("kantenbeleg") or kantenbeleg({}), b1.get("kantenbeleg") or kantenbeleg({})
    if k0["sha"] != k1["sha"]:                                                   # M1d: Kamerasatz per Kantenbeleg gewechselt -> Schwere (ungepaart) kein Urteil
        us = None; t += (f" | KANTENBELEG-KAMERAS GEAENDERT ({k0['n']} -> {k1['n']}): Schwere-Summe ungepaart nicht vergleichbar (anderer Fotosatz), "
                         f"nur Rest gepaart zaehlt")
        r1_ = b1.get("rest_je_foto") or {}; s_eng = [k for k in (satz or []) if r1_.get(k) is not None]
        if satz and len(s_eng) < len(satz):                                      # Kamerawahl (Nahsicht-Luecke) haengt an den Kantenbeleg-Kameras: Satzfotos fallen
            t += f" | SATZ NUR AUF {len(s_eng)} GEMEINSAMEN FOTOS ({len(satz) - len(s_eng)} durch den Kantenbeleg-Wechsel nicht gewaehlt, keine Strafe)"
            satz = s_eng                                                         # weg ohne Modellaenderung (M1d: 53 von 160) -> keine Kappen-Strafe
    g = gepaart(b0, b1, satz); ur = None
    if g:
        if g["bruch"]: return dict(urteil=None, ok=None, grund="bruch", gepaart=g,
                                   text=f"BRUCH (neues SfM: {len(g['bruch'])} Satzfotos mit anderer Kamera, z. B. {g['bruch'][:3]}) - nicht vergleichbar, neue Epoche")
        ur = _stufe(g["d_mittel"], br)
        if ur != "gleich" and g["p_vorzeichen"] >= P_VORZEICHEN and not g["fehlt"]: ur = "gleich"     # ungerichtet = Rauschen (fehlende Satzfotos zaehlen immer)
        t += (f" | Rest gepaart {g['n']} Satzfotos {g['d_mittel']:+.4f} m (Band +-{br:.4f}, {g['besser_n']} besser/{g['schlechter_n']} schlechter, "
              f"Vorzeichen p {g['p_vorzeichen']}: {ur})")
        if g["fehlt"]: t += f" | SATZFOTO FEHLT {len(g['fehlt'])}: {g['fehlt'][:5]} (Strafe {g['kappe']} m je Foto)"
    else: t += " | ohne gepaarten Restwert (alter Finder oder kein Satz)"
    st = [x for x in (us, ur) if x]
    if not st: return dict(urteil=None, ok=None, grund="kantenbeleg", text="NICHT VERGLEICHBAR: " + t, schwere=us, rest=ur, gepaart=g)
    u = "schlechter" if "schlechter" in st else ("besser" if "besser" in st else "gleich")
    t = f"{u.upper()}: {t} [{hinweis}]"
    return dict(urteil=u, ok=(u != "schlechter"), text=("KONVERGENZ SCHLECHTER: " + t) if u == "schlechter" else t, grund="band", schwere=us, rest=ur, gepaart=g)


def konvergenz_urteil(b0, b1, satz=None, band=None):
    """-> (ok|None, text) fuer auto_schleife.merge_tor. ok False nur bei 'schlechter' AUSSERHALB des Rauschbands (statt Toleranz 0)."""
    U = urteil(b0, b1, satz, band); return U["ok"], U["text"]


def _element_je_befund(d):
    """Abdeckungskarte invertiert: Befund-id -> kleinstes Element (Messflaeche), das ihn enthaelt."""
    best = {}
    for e in d.get("abdeckung") or []:
        fl = float(e.get("messflaeche_m2") or 1e9)
        for bid in e.get("befunde") or []:
            if bid not in best or fl < best[bid][0]: best[bid] = (fl, e.get("element"))
    return {k: v[1] for k, v in best.items()}


def _luecke(k1, k2):
    """Kleinster Abstand zweier achsparalleler Kaesten (0 bei Ueberlappung)."""
    return math.sqrt(sum(max(0.0, k1[0][i] - k2[1][i], k2[0][i] - k1[1][i]) ** 2 for i in range(3)))


def _kasten(b):
    return b.get("kasten") or [b["mitte"], b["mitte"]]


def pakete(F, bm, element=None, versuche=None):
    """F: Flecken des Laufs (mit 'spur', optional 'laeufe'). -> Pakete sortiert (aktive zuerst nach Schwere, Fotos; erschoepfte am Ende)."""
    element = element or {}; versuche = versuche or {}
    F = [b for b in F if b.get("art") not in NULL_ARTEN]                                     # Nachbarhaus/Malerei/Einblendung: bleiben in der Liste, sind keine Arbeit
    n = len(F); eltern = list(range(n))
    # TEILFLECKEN (Finder 06.12., teil_von): Teile EINES zerlegten Sammelflecks wurden absichtlich getrennt (andere Kante/Flaeche) - zwei Teile
    # desselben Sammelflecks landen nie im selben Paket, auch nicht ueber einen dritten Fleck (sonst entstuende der Sammelfleck hier wieder).
    sammel = [{b["teil_von"]} if b.get("teil_von") else set() for b in F]
    def wurzel(i):
        while eltern[i] != i: eltern[i] = eltern[eltern[i]]; i = eltern[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            a, b = F[i], F[j]
            if FAMILIE.get(a["art"]) == FAMILIE.get(b["art"]) and a.get("seite") == b.get("seite") and _luecke(_kasten(a), _kasten(b)) <= bm:
                ri, rj = wurzel(i), wurzel(j)
                if ri == rj or (sammel[ri] & sammel[rj]): continue
                eltern[ri] = rj; sammel[rj] |= sammel[ri]
    gruppen = {}
    for i in range(n): gruppen.setdefault(wurzel(i), []).append(F[i])
    P = []
    for g in gruppen.values():
        g.sort(key=lambda b: -float(b.get("schwere") or 0)); s = sum(float(b.get("schwere") or 0) for b in g) or 1e-9
        mitte = [round(sum(float(b.get("schwere") or 0) * b["mitte"][i] for b in g) / s, 2) for i in range(3)]
        ks = [_kasten(b) for b in g]; kasten = [[round(min(k[0][i] for k in ks), 2) for i in range(3)], [round(max(k[1][i] for k in ks), 2) for i in range(3)]]
        zf = {}
        for b in g:
            for f in b.get("fotos") or []: zf[f] = zf.get(f, 0) + 1
        el = [element.get(b.get("id")) for b in g if element.get(b.get("id"))]
        leit = g[0]; tries = versuche.get(leit.get("spur"), [])
        P.append(dict(id=f"P{leit.get('spur', leit.get('id'))}", leit_spur=leit.get("spur"), familie=FAMILIE.get(leit["art"], leit["art"]),
                      arten=sorted({b["art"] for b in g}), seite=leit.get("seite"), mitte=mitte, kasten=kasten, schwere=round(sum(float(b.get("schwere") or 0) for b in g), 3),
                      n_fotos=len(zf), fotos=[f for f, _ in sorted(zf.items(), key=lambda kv: (-kv[1], kv[0]))],
                      flecken=[dict(id=b.get("id"), spur=b.get("spur"), art=b["art"], mitte=[round(x, 2) for x in b["mitte"]], schwere=b.get("schwere"),
                                    n_fotos=b.get("n_fotos"), quote=b.get("quote"), abweichung_m=b.get("abweichung_m"), bild=b.get("bild"),
                                    kasten=b.get("kasten"), teil_von=b.get("teil_von"), teil_nr=b.get("teil_nr"), anteil=b.get("anteil"), richtung=b.get("richtung"),
                                    richtung_art=b.get("richtung_art"), normale=b.get("normale"), bauteil=b.get("bauteil"),
                                    wolkenprobe_unsicher=bool(b.get("wolkenprobe_unsicher")), wolkenprobe_grund=b.get("wolkenprobe_grund"),
                                    tiefenprobe=(b.get("tiefenprobe") or {}).get("urteil"), tiefenprobe_versatz_m=(b.get("tiefenprobe") or {}).get("versatz_m")) for b in g],
                      wolkenprobe_unsicher=any(b.get("wolkenprobe_unsicher") for b in g),
                      tiefe_abweichung=sum((b.get("tiefenprobe") or {}).get("urteil") == "abweichung" for b in g),
                      bilder=[b["bild"] for b in g if b.get("bild")], element=el[0] if el else None,
                      teil_von=sorted({b["teil_von"] for b in g if b.get("teil_von")}),
                      ohne_bauteil=not el, laeufe_gesehen=max(int(b.get("laeufe") or 1) for b in g),
                      versuche=len(tries), erschoepft=len(tries) >= VERSUCHE_MAX))
    # 10.12.2026: Rueckschritt-Flecken (Finder rest_rueckschritt = der neue Stand hat verschlechtert) VOR allen anderen: ein Rueckschritt blockiert Veroeffentlichung und Merge, Altlasten nicht (Anlass: Nord-Konsole als Kasten)
    # 11.12.2026 MM79: Pakete mit einem Fleck, dessen Tiefenprobe 'abweichung' sagt (Kante in falscher Tiefe, im Fernbild klein), VOR der Schwere-Ordnung -
    # nur Reihenfolge, Schwere unveraendert (rest_rueckschritt bleibt vorn: blockiert Merge).
    P.sort(key=lambda p: (p["erschoepft"], "rest_rueckschritt" not in p["arten"], not p["tiefe_abweichung"], -p["schwere"], -p["n_fotos"]))
    return P


def _laden_verlauf(vd):
    p = os.path.join(vd, "verlauf.jsonl")
    if not os.path.exists(p): return []
    return [json.loads(z) for z in open(p) if z.strip()]


def versuche_laden(objekt):
    try: return json.load(open(os.path.join(verlauf_dir(objekt), "versuche.json")))
    except (OSError, ValueError): return {}


def versuch_eintragen(objekt, spuren, lauf):
    p = os.path.join(verlauf_dir(objekt), "versuche.json"); V = versuche_laden(objekt)
    for s in spuren:
        if s and lauf not in V.setdefault(s, []): V[s].append(lauf)
    json.dump(V, open(p, "w"), indent=1); return V


def fortschreiben(objekt, lauf, jpfad=None, vorlauf_json=None, band=None, erwarteter_hash=None, ketten_rc=None):
    """Lauf in den Verlauf eintragen (idempotent je Lauf). vorlauf_json = Vorlauf mit DIESEM Finder nachgemessen (Bezug statt Verlaufseintrag).
    -> dict(bilanz, vorlauf, urteil, abgleich, pakete, frisch)."""
    jpfad = jpfad or os.path.join(R0, "modelle", objekt, "audit", "abweichungen.json")
    if not os.path.isfile(jpfad): return dict(fehler=f"{jpfad} fehlt - kein Abweichungsfinder in diesem Lauf")
    with open(jpfad, "rb") as f:
        inhalt = f.read()
    if erwarteter_hash is not None and hashlib.sha256(inhalt).hexdigest() != erwarteter_hash:
        return dict(fehler=f"{jpfad} passt nicht zum Finder-Pruefabdruck im Kettenlog")
    d = json.loads(inhalt); bm = buendel_m(d); vd = verlauf_dir(objekt); h = hashlib.sha1(inhalt).hexdigest()[:16]
    tz = tiefenprobe_anlegen(d, inhalt, jpfad)                                            # 11.12.2026 MM79: Spalte nur Anzeige/Reihenfolge
    V = _laden_verlauf(vd); i0 = next((i for i, e in enumerate(V) if e["lauf"] == lauf), None)
    vorgaenger = V[:i0]
    if erwarteter_hash is not None:
        vorgaenger = [e for e in vorgaenger if e.get("audit_sha256")]
    vor = vorgaenger[-1] if vorgaenger else None
    frisch = erwarteter_hash is not None or not (vor and vor.get("hash") == h)
    F = [dict(b) for b in flecken(d)]
    alt = []
    if vor:
        try: alt = json.load(open(os.path.join(vd, f"{vor['lauf']}.json")))["flecken"]
        except (OSError, ValueError, KeyError): alt = []
    paare, neu_i, weg_i = abgleich(alt, F, bm)
    for i, j, _ in paare: F[j]["spur"] = alt[i].get("spur"); F[j]["laeufe"] = int(alt[i].get("laeufe") or 1) + 1
    for j in neu_i: F[j]["spur"] = f"{lauf}#{F[j].get('id')}"; F[j]["laeufe"] = 1
    bezug = vor
    if ketten_rc is not None:
        bezug = next((e for e in reversed(vorgaenger) if e.get("ketten_rc") == 0), None)
    b0 = bezug["bilanz"] if bezug else None; nach = None
    if vorlauf_json:                                                                       # Vorlauf mit neuem Finder nachgemessen (gleiches Lineal)
        b0 = bilanz(json.load(open(vorlauf_json)), (b0 or {}).get("element_schwere")); nach = os.path.abspath(vorlauf_json)
    B = bilanz(d, (b0 or {}).get("element_schwere"))
    # FESTER FOTOSATZ der Epoche: vom Vorlauf geerbt; beim Nachmessen = Fotos mit Restwert im nachgemessenen Vorlauf; neue Epoche = Fotos dieses Laufs
    satz = (sorted(k for k, v in (b0.get("rest_je_foto") or {}).items() if v is not None) if nach else (bezug or {}).get("fotosatz"))
    wechsel = b0 and set(b0.get("rest_je_foto") or {}) != set(B.get("rest_je_foto") or {})
    if ketten_rc == 0 and wechsel:
        U = dict(urteil=None, ok=None, grund="bruch", text="BRUCH: ausgewaehlter Fotosatz geaendert")
    elif ketten_rc == 0 and b0 and band is None and b0.get("finder_version") == B["finder_version"]:
        kalibriert, grund = rauschband(version=B["finder_version"])
        if kalibriert is None:
            U = dict(urteil=None, ok=None, grund="rauschband", text=f"Kein Konvergenzurteil: {grund}")
        else:
            U = urteil(b0, B, satz, kalibriert)
    elif ketten_rc in (None, 0):
        U = urteil(b0, B, satz, band)
    else:
        U = dict(urteil=None, ok=None, grund="ketten_rc",
                 text=f"Kein Konvergenzurteil: Kette rc={ketten_rc}, Finder-Flecken fuer Ursachenarbeit")
    if U["urteil"] is None or not satz: satz = sorted(k for k, v in (B.get("rest_je_foto") or {}).items() if v is not None) or None
    ok, txt = U["ok"], U["text"]
    ab = dict(gleich=len(paare), neu=len(neu_i), verschwunden=len(weg_i),
              schwere_neu=round(sum(float(F[j].get("schwere") or 0) for j in neu_i), 3),
              schwere_verschwunden=round(sum(float(alt[i].get("schwere") or 0) for i in weg_i), 3),
              schwere_gleich_vorher=round(sum(float(alt[i].get("schwere") or 0) for i, _, _ in paare), 3),
              schwere_gleich_nachher=round(sum(float(F[j].get("schwere") or 0) for _, j, _ in paare), 3),
              verschwunden_spuren=[alt[i].get("spur") for i in weg_i])
    P = pakete(F, bm, _element_je_befund(d), versuche_laden(objekt))
    E = dict(lauf=lauf, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), quelle=jpfad, hash=h, audit_sha256=erwarteter_hash, frisch=frisch, vorlauf=vor["lauf"] if vor else None,
             ketten_rc=ketten_rc, vergleichslauf=bezug["lauf"] if bezug else None,
             finder_version=B["finder_version"], fotosatz=satz, vorlauf_nachgemessen=nach, konvergenz_urteil=U["urteil"], urteil_grund=U.get("grund"),
             messgeraet_geaendert=(U.get("grund") == "messgeraet"), satz_fehlt=(U.get("gepaart") or {}).get("fehlt") or [],
             bilanz=B, konvergenz_ok=ok, konvergenz=txt, abgleich=ab, pakete_n=len(P), pakete_aktiv=sum(1 for p in P if not p["erschoepft"]), tiefenprobe=tz)
    json.dump(dict(lauf=lauf, flecken=F, pakete=P), open(os.path.join(vd, f"{lauf}.json"), "w"), indent=1)
    if i0 is None: V.append(E)
    else: V[i0] = E
    with open(os.path.join(vd, "verlauf.jsonl"), "w") as f:
        for e in V: f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return dict(E, pakete=P)


def verlauf_text(objekt, n=10):
    """Konvergenzverlauf je Lauf (fuer den Bericht der Schleife)."""
    z = []
    for e in _laden_verlauf(verlauf_dir(objekt))[-n:]:
        b, a = e["bilanz"], e["abgleich"]
        z.append(f"- {e['lauf']}: Schwere {b['summe_schwere']:.2f} (bewertet {b.get('summe_bewertet', b['summe_schwere']):.2f}, Finder {e.get('finder_version') or '?'}), Flecken {b['n_flecken']} ({', '.join(f'{k} {v['n']}' for k, v in sorted(b['je_art'].items()))}), "
                 f"ungeprueft {b['ungeprueft']} | gegen {e.get('vorlauf') or '-'}: gleich {a['gleich']}, neu {a['neu']} (S {a['schwere_neu']}), "
                 f"verschwunden {a['verschwunden']} (S {a['schwere_verschwunden']}) | Messbezug {e.get('vergleichslauf', e.get('vorlauf')) or '-'}: "
                 f"{e['konvergenz']}" + ("" if e.get("frisch", True) else " | NICHT FRISCH (gleiche Datei wie Vorlauf)"))
    return "\n".join(z) or "- (noch kein Lauf im Verlauf)"


def paket_text(p):
    el = p["element"] or ("OHNE Bauteil = fehlende Geometrie" if p["familie"] == "fehlt" else "ohne Bauteil")
    return (f"{p['id']} {'/'.join(p['arten'])} {p['seite']} Mitte ({p['mitte'][0]:.1f}, {p['mitte'][1]:.1f}, z {p['mitte'][2]:.1f}) S {p['schwere']:.2f}, "
            f"{len(p['flecken'])} Fleck(e), {p['n_fotos']} Fotos, Element {el}, Laeufe {p['laeufe_gesehen']}"
            + (f", Teilfleck von {'/'.join(p['teil_von'])} ({'/'.join(str(f.get('richtung_art')) for f in p['flecken'] if f.get('teil_von'))})" if p.get("teil_von") else "")
            + (f", TIEFENPROBE abweichung {p['tiefe_abweichung']} Fleck(e)" if p.get("tiefe_abweichung") else "")
            + (" ERSCHOEPFT" if p["erschoepft"] else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["fortschreiben", "zeigen"]); ap.add_argument("--objekt", default="schwabentor-1122")
    ap.add_argument("--lauf"); ap.add_argument("--json"); ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--vorlauf_json", help="Vorlauf mit dem NEUEN Finder nachgemessen (Messgeraet geaendert): Bezug statt Verlaufseintrag"); a = ap.parse_args(argv)
    if a.modus == "zeigen": print(verlauf_text(a.objekt, 50)); return 0
    if not a.lauf: print("--lauf fehlt"); return 2
    E = fortschreiben(a.objekt, a.lauf, a.json, a.vorlauf_json)
    if E.get("fehler"): print("FEHLER", E["fehler"]); return 2
    b = E["bilanz"]
    print(f"BILANZ {a.lauf}: Schwere {b['summe_schwere']} + Strafe ungeprueft {b['strafe_ungeprueft']} = {b['summe_bewertet']}, Finder {b['finder_version']}, Flecken {b['n_flecken']}, ungeprueft {b['ungeprueft']}, Fotos {b['fotos_gemessen']}")
    print("  je Art:  " + ", ".join(f"{k} {v['n']} (S {v['schwere']})" for k, v in sorted(b["je_art"].items())))
    print("  je Seite: " + ", ".join(f"{k} {v['n']} (S {v['schwere']})" for k, v in sorted(b["je_seite"].items())))
    print(f"ABGLEICH gegen {E['vorlauf']}: {E['abgleich']['gleich']} gleich, {E['abgleich']['neu']} neu, {E['abgleich']['verschwunden']} verschwunden | {E['konvergenz']}")
    print(E.get("tiefenprobe") or "TIEFENPROBE ?")
    print(f"PAKETE {E['pakete_n']} ({E['pakete_aktiv']} aktiv), Top {a.top}:")
    for p in E["pakete"][:a.top]: print("  " + paket_text(p))
    print(f"Verlauf: {verlauf_dir(a.objekt)}/verlauf.jsonl"); return 0


if __name__ == "__main__":
    sys.exit(main())
