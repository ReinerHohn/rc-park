#!/usr/bin/env python3
"""gestalt_quelle.py - QUELLE ALS FELD (29.11.2026, Nutzerentscheid 21:45 "Methode verbessern, nicht Einzelfixes"; Tore-Audit Doku/projekt/pipeline/tore_audit_2026-11-29.md
Vorschlag 2): jedes gebaute Element traegt in elemente.json ein Feld `gestalt_quelle` = ID einer FOTO-MESSUNG (Werkzeug, Fotos, Fotozahl). Fehlt sie, wird das
Element NICHT gebaut - es steht in audit/nicht_gebaut.json mit Grund und Fotoauftrag. Wolke/LoD2/DOM1/Laser/Sichthuelle sind nie Gestalt, nur VETO (Lage, Hoehe,
Freiraum): ein Veto formt nie um, es markiert das Element "rot - Ursache klaeren" (audit/quellen_veto.json); die Sichthuelle ist nur eine Obergrenze.
Spec: modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md Invariante 1+2. Pruefung am fertigen Modell: tools/quellen_waechter.py (liest dieses Feld, streng).
Verwandt: tools/quellen_waechter.py (Pruefung des Feldes), tools/wolkenrest_fotobeleg.py (Foto-Annahmeregel Wolkenrest), tools/abdeckung_bauteile.py (Messzone je Bauteil).
Vorlaeufer: quellen_waechter 28.11. (Regex auf Text), wolkenrest_fotobeleg (nur Wolkenrest).

Bausteine (alles reines JSON, Standardbibliothek):
  messung(werkzeug, fotos=None, n_fotos=None, **mass)  -> dict(id, werkzeug, fotos, n_fotos, art='foto', ...)   (vom Messwerkzeug bzw. dem Baustein, der das Mass liest)
  gueltig(gq)                                         -> (bool, grund)   Foto-Werkzeug, art 'foto', n_fotos >= MIN_FOTOS; Veto-Quelle als Werkzeug = ungueltig;
                                                      traegt gq fotos_gesehen (Fotos, die die Stelle sehen): n_fotos >= MEHRHEIT_SEHEND x fotos_gesehen (06.12.)
  zulassen(element, gq, ...)                          -> bool  (False: Eintrag in nicht_gebaut mit Fotoauftrag)
  veto(element, art, wert_m, grenze_m, quelle, ...)   -> dict  (rot, Ursache klaeren; formt NICHT um)
  gestalt_pflicht(schritt)                            Dekorator fuer Bau-Bausteine f(koerper, datei, ...) -> (koerper, belege): ein Beleg ohne gueltige gestalt_quelle
                                                      (und ohne rolle 'vorgang'/'bericht') nimmt den GANZEN Schritt zurueck (Koerper wie vorher) - lieber fehlt ein Teil als ein erfundenes.
  schreiben(od)                                       audit/nicht_gebaut.json + audit/quellen_veto.json (je Schritt ersetzt, ein Generatorlauf schreibt alle Schritte neu)
Gegenprobe ohne Bau: tools/py tools/gestalt_quelle.py --gegenprobe <objektordner> [aus.json]  (kopiert audit/*.json in einen Temp-Ordner, schreibt nichts in den Stand)
rc: 0 = ok, 1 = Absturz.
"""
import os, sys, json, hashlib, time, functools, contextlib

MIN_FOTOS = 3          # Formfamilie aus >= 3 Fotos (CLAUDE.md KERNMETHODE; wie abdeckung_bauteile/wolkenrest_fotobeleg MIN_FOTOS) - ganze Zahl, kein Toleranzwert
MEHRHEIT_SEHEND = 0.5  # 06.12.2026 (Fleck auto12051636#2 'Kasten ueber der Uhr': Balkenkopf-Reihe aus 3 von 24 sehenden Fotos): Beleg = MEHRHEIT der Fotos, die die
                       # Stelle sehen ("Fotos uneinig -> Teil nicht bauen", SPEC_GESTALT_AUS_FOTOKANTEN); wie Einzelfoto-Mehrheit der Fenster. Test tools/test_kopf_fotomehrheit.py
VETO_QUELLEN = {"wolke", "dichte_wolke", "lod2", "dom1", "laser", "sichthuelle", "vormodell"}      # nie Gestalt, nur Veto / Obergrenze / Hoehe / Gegenprobe
# Foto-Messwerkzeuge (Gestalt aus Fotokanten/Sweep/Wandbild/Silhouetten-Kanten). Neues Werkzeug = hier eintragen (mit Kurzbeschreibung), sonst ist seine Messung keine gestalt_quelle.
FOTO_WERKZEUGE = {
    "dachflaeche_aus_umriss": "Dachflaeche als Polygonzug je Foto (Analyse durch Synthese)",
    "anschlussdach_mass": "Anschlussdach Rundkoerper-Dach -> Wand: Wandanschluss/Traufe/First als Hypothesenkanten gegen Bildgradienten, >= 3 Fotos je Seite (13.12.2026)",
    "dach_punkte": "Zeltdach aus triangulierten Traufecken + Gratprofil",
    "fuss_koerper_messen": "Koerper vor der Wandflucht (Brunnenstock, Becken, Sockel): gepickte Fotokanten trianguliert - senkrechte Kanten, Eckpunkte, Silhouetten-Tangenten, >= 3 Fotos (18.12.2026)",
    "vorkoerper_gestalt": "Koerper vor der Wand aus Foto-Silhouetten (SAM-Umriss je Foto, Sichthuelle in der Wolken-Lagezone, >= 3 Fotos aus >= 3 Richtungen, Schichten aus dem Profil; 18.12.2026)",
    "traufe_aus_fotos": "Kanten-Tiefen-Sweep waagrechter Traufkanten",
    "traufband_kanten": "waagrechte Traufband-Kanten je Wand, Konsens + Triangulation aller Kameras (06.12.2026)",
    "laterne_aus_fotos": "Laterne aus Kanten im Inneren der Silhouette",
    "spitze_aus_umriss": "Spitze/Aufsatz aus Himmelskanten je Hoehe",
    "rund_aus_umriss": "Drehprofil aus Foto-Umrisskanten (Mantellinien)",
    "wolkenrest_fotobeleg": "Kastenmass aus Fotokanten (Linien-Sweep) an der Wolkenlage",
    "linien_bauteile": "Linien-Sweep (Gesimse/Baender) in Einzelfotos",
    "hoehen_angleich": "triangulierte Fotokanten an waagerechten Bauteilen",
    "ebenen_stapel": "Kantenpunkte-Spitze je Schicht (Ebenen-Sweep)",
    "ebenen_schleife": "Wandebene aus lotrechten Fotokanten",
    "fenster": "Fenster aus Wandbild-Kanten + Laibung (Einzelfotos)",
    "oeffnungen_bogen": "Bogenoeffnung aus Kanten des Wandbilds",
    "putz_wandbild": "Feinrelief aus triangulierten Fotokanten der Wandebene (relief_kanten_beleg)",
    "wandlage_fotokanten": "Wandebene = lotrechter Median der Fotokanten-Sweep-Punkte (Turmkoerper turm_vektor)",
    "grundkoerper_fotokanten": "Grundriss-Hauptteil: Wandebenen (Lage/Richtung/Lot) aus dem Kanten-Sweep je Wand, Ecken = Ebenenschnitt (29.11.2026, Spec H0 R3)",
    "umgang_aus_fotos": "Umgang-Zone (Schwelle/Raehm) aus Zeilenkanten entzerrter Einzelfotos",
    "sohlbank_aus_fotos": "Sohlbank aus dem dunklen Band unter der Oeffnung in Einzelfotos (Hoehe/Breite/Auskragung je Foto, 30.11.2026)",
    "ebenen_masse": "Vorbau-Masse (Kasten, Ausladung, Konsolen) aus dichten triangulierten Fotokanten der Sweep-Ebene (30.11.2026)",
    "oeffnung_bauart": "Loch/Bogenform/Steingewaende mit Fugen je Zelle als Mehrheit der Einzelfoto-Orthos (30.11.2026)",
    "rueckwand_tiefe": "Leibungstiefe fuer die Rueckwaende: Parallaxentiefe der Einzelfoto-Orthos (innen minus Wandring) je Fenster, Median ueber >= 3 Fenster (16.12.2026 P-W #116)",
    "schlitze_wandbild": "Lochkasten kleiner Oeffnungen = Median der Kanten aus >= 3 bestaetigenden Einzelfotos (01.12.2026)",
    "ortsteine": "Ortstein-Lagen/Breiten/Stossfugen aus dem Wandbild, Formfamilie in >= 3 ausgerichteten Einzelfotos bestaetigt + Tor IoU (01.12.2026)",
    "bogen_gewaende": "Bogenstein-Ring um Tor-/Bogenoeffnungen: radialer Fugen-Kohaerenz-Ring je Einzelfoto-Ortho, Mehrheit >= 5 Fotos, Fugen mit Mehrfoto-Beleg (30.11.2026)",
    "gewaende_vorderseite": "Gewaende-Vorderseite (Tiefe) + Aussenkanten: Aussenkante je Foto in (u, w) trianguliert, beide Seiten einig, >= 3 Fotos (KET55 04.12.2026)",
    "portal_profil": "Portal mit Profil (Fase + lichte Oeffnung + Sturz): Gewaende-/Sturzkanten je Foto (foto_suche-Sweep), jeder Kandidat in (u, w) trianguliert, >= 3 Fotos und >= 3 Standpunkte je Kante (TOR55 04.12.2026)",
    "zylinder_oeffnung_mass": "Tuer/Oeffnung im Rundkoerper: Kanten je Foto in der Zylinder-Abwicklung, ueber den Blickwinkel trianguliert, Mehrheit >= 3 Fotos (KET51 02.12.2026)",
    "foto_suche": "Suche vom Foto aus: Bauteilkanten der Bauart (bauart_kanten) in guten Fotos (fotowahl), Tiefen-Sweep + Triangulation >= 3 Fotos, SE <= rueckrechnung.SE_MAX_M; nur ein Element mit ALLEN Kantenmassen seiner Bauart gemessen (04.12.2026)",
    "nischen_fenster": "Fenster/Nische: Umriss aus den Kanten des Wandbilds, Formfamilie je Einzelfoto-Ortho mit eigener Umrisssuche auf dessen Kanten (Kantenstuetze), Mehrheit >= 3 Fotos (04.12.2026)",
    "uhr_punkte": "Turmuhr-Zifferblatt (Ziffernband, Zifferbreiten, Zeigerlaengen) als Punkte je gutem Einzelfoto (Zeichenmaske, auf das Gestaltfoto ausgerichtet), Median/MAD, >= 3 Fotos (uhren_wandbild.punkte_mass, 07.12.2026)",
    "durchfahrt_innen_fotos":"Innenform einer Tordurchfahrt (flache Decke/Gewoelbe, Stirntiefe) aus waagrechtem Ebenen-Sweep der Fotos, die hineinsehen (30.11.2026)",
}
ROLLEN_OHNE_GESTALT = {"vorgang", "bericht", "nicht_gebaut", "veto", "basis"}   # vorgang = Drucktechnik (hohl, entlueften, Splitter), bericht = keine Geometrie,
DRUCK_VORGAENGE = ("bauteile.aushoehlen", "bauteile.entlueften", "Generator (decompose")   # TOR78 04.12.2026: Herkunftstexte der Drucktechnik - Belege damit tragen rolle 'vorgang'
# (tools/test_gestalt_vorgang_beleg.py prueft jeden Generator); keine Bauwerksgestalt, darum keine gestalt_quelle noetig.
# basis = Grundkoerper (LoD2-Grundriss + Wand bis Traufe): wird gebaut (sonst gaebe es kein Modell), ist aber im Quellen-Waechter ROT, bis ein Fotokanten-Grundriss existiert
_NICHT = {}   # schritt -> [eintraege]
_VETO = {}    # schritt -> [eintraege]
_AKTIV = []   # Stapel der laufenden Schritte (Dekorator)
_ANNAHME = {} # schritt -> [eintraege] (09.12.2026 TOR132: ANNAHME-REGISTER, s. annahme())


def _sid(*teile):
    return hashlib.sha1(json.dumps(teile, sort_keys=True, default=str).encode()).hexdigest()[:10]


def messung(werkzeug, fotos=None, n_fotos=None, art="foto", **mass):
    """Foto-Messung als Datensatz. fotos: Liste der Fotonamen (oder None), n_fotos: Anzahl (Vorgabe len(fotos)). ID = fm:<werkzeug>:<hash ueber Fotos+Mass>."""
    fl = [str(f) for f in (fotos or [])]
    n = int(n_fotos) if n_fotos is not None else len(fl)
    return dict(id=f"fm:{werkzeug}:{_sid(werkzeug, sorted(fl), n, mass)}", werkzeug=str(werkzeug), art=art, n_fotos=n, fotos=fl[:60], **mass)


def gueltig(gq):
    """-> (ok, grund). Gueltig nur: dict mit id, art 'foto', Werkzeug aus FOTO_WERKZEUGE (keine Veto-Quelle), n_fotos >= MIN_FOTOS."""
    if not isinstance(gq, dict) or not gq.get("id"): return False, "keine Foto-Messung (Feld gestalt_quelle fehlt)"
    w = str(gq.get("werkzeug") or "").lower()
    if w in VETO_QUELLEN or gq.get("art") in VETO_QUELLEN: return False, f"Quelle '{w or gq.get('art')}' ist nur Veto/Obergrenze, nie Gestalt"
    if gq.get("art") != "foto": return False, f"Messart '{gq.get('art')}' ist keine Foto-Messung"
    # 08.12.2026 TOR78: Teilmasse aus einer Veto-Quelle (teilquellen_veto) machen die Messung hier NICHT ungueltig - sonst nimmt gestalt_pflicht den ganzen
    # Bauschritt zurueck (Rundturm weg, Rueckschritt). Die Bauweise-Bilanz zaehlt sie dafuer nicht als Vektor aus Fotomass (bauweise_bilanz.klasse).
    if w not in FOTO_WERKZEUGE: return False, f"Werkzeug '{w}' ist kein eingetragenes Foto-Messwerkzeug (gestalt_quelle.FOTO_WERKZEUGE)"
    n = gq.get("n_fotos")
    if not isinstance(n, int) or n < MIN_FOTOS: return False, f"nur {n} Fotos (< {MIN_FOTOS}, Formfamilie aus >= {MIN_FOTOS} Fotos)"
    g = gq.get("fotos_gesehen")
    if isinstance(g, int) and g > 0 and n < MEHRHEIT_SEHEND * g:
        return False, f"Fotos uneinig: Form nur in {n} von {g} Fotos, die die Stelle sehen (< Mehrheit {MEHRHEIT_SEHEND:.0%})"
    return True, f"{w}: {n} Fotos" + (f" von {g} sehenden" if isinstance(g, int) and g > 0 else "")


def fotoauftrag(element, seite=None, wo=None):
    """Kurzer Fotoauftrag fuer ein nicht gebautes Element."""
    s = f" (Seite {seite})" if seite else ""
    return (f"mind. {MIN_FOTOS} scharfe Fotos von '{str(element)[:80]}'{s} aus verschiedenen Richtungen, frontal/nah, frei von Stoerern"
            + (f"; Ort: {wo}" if wo else "") + "; danach Messwerkzeug laufen lassen (Foto-Messung mit gestalt_quelle)")


def _schritt():
    return _AKTIV[-1] if _AKTIV else "ohne_schritt"


def nicht_bauen(element, grund, seite=None, versucht=None, wo=None, schritt=None):
    """Element wird NICHT gebaut: Eintrag (fuer nicht_gebaut.json) + Beleg-Zeile (rolle 'nicht_gebaut') zurueck."""
    e = dict(element=str(element)[:200], seite=seite, grund=grund, versuchte_quelle=versucht, fotoauftrag=fotoauftrag(element, seite, wo), schritt=schritt or _schritt())
    _NICHT.setdefault(e["schritt"], []).append(e)
    return dict(seite=seite or "wand", element=f"NICHT GEBAUT: {str(element)[:160]}", quelle="gestalt_quelle.nicht_bauen", rolle="nicht_gebaut", hinweis=grund)


def zulassen(element, gq, seite=None, versucht=None, wo=None):
    """True = bauen (gq gueltig). False = nicht bauen, Eintrag in nicht_gebaut mit Grund + Fotoauftrag."""
    ok, grund = gueltig(gq)
    if not ok: nicht_bauen(element, grund, seite=seite, versucht=versucht, wo=wo)
    return ok


def veto(element, art, wert_m, grenze_m, quelle, seite=None, text="", kennung=None):
    """VETO (Lage/Hoehe/Freiraum) aus Wolke/LoD2/DOM1/Laser: das Element wird NICHT umgeformt, es ist ROT - Ursache klaeren. -> Eintrag (auch fuer den Beleg 'veto')."""
    e = dict(element=str(element)[:200], art=art, wert_m=None if wert_m is None else round(float(wert_m), 3), grenze_m=None if grenze_m is None else round(float(grenze_m), 3),
             quelle=quelle, seite=seite, urteil="rot - Ursache klaeren", text=str(text)[:300], schritt=_schritt())
    if kennung: e["kennung"] = str(kennung)[:200]      # 05.12.2026: stabile Kennung fuer rot_inventar (ID_FELDER: 'kennung' vor 'element')
    _VETO.setdefault(e["schritt"], []).append(e)
    return e


def annahme(element, zweig, kaesten=None, art="voll", volumen_m3=None, flaeche_m2=None, beleg_fotos=None, kennung=None, schritt=None):
    """ANNAHME-REGISTER (09.12.2026 TOR132 Umgang-Ecken, Nutzer "so etwas darf nicht nochmal passieren"): jeder Geometrie-Zweig, der Gestalt aus einem
    ANNAHME-Rueckfall baut (kein Fotomass, Standardwert, Median anderer Waende, "bleibt Mauer"), traegt hier EINE Zeile ein - die ANNAHME steht sonst nur als
    Text im Beleg (bauteile.py ~125 Stellen, Kettenlog zeigt 3) und kein Foto-Tor sieht sie. Die Zeile nennt WO (kaesten) und WAS (art):
      kaesten: Liste Prismen dict(xy=[[x, y], ...] Umriss im Modellrahmen m, z=[z0, z1]) - der Raum, dessen Fuellung die ANNAHME entschieden hat;
      art 'voll' = dort steht durch die ANNAHME Material (Mauer, Kasten), 'leer' = dort ist durch die ANNAHME eine Oeffnung, 'mass' = nur ein Mass (keine Gegenvariante).
    Das Tor tools/erfindung_tor.py rendert je Eintrag Modell MIT und OHNE diesen Raum (Gegenvariante) in >= MIN_FOTOS Fotos und verlangt, dass die Fotos die
    gebaute Variante belegen; sonst ROT "Erfindung ohne Fotobeleg". -> Eintrag."""
    e = dict(element=str(element)[:200], zweig=str(zweig)[:300], art=art, kaesten=kaesten or [], schritt=schritt or _schritt())
    if volumen_m3 is not None: e["volumen_m3"] = round(float(volumen_m3), 4)
    if flaeche_m2 is not None: e["flaeche_m2"] = round(float(flaeche_m2), 4)
    if beleg_fotos is not None: e["beleg_fotos"] = int(beleg_fotos)
    e["kennung"] = str(kennung or "annahme@%s:%s" % (e["element"][:40], _sid(e["element"], e["zweig"], e["kaesten"])))[:200]
    _ANNAHME.setdefault(e["schritt"], []).append(e)
    return e


def annahmen_aus_belegen(belege):
    """Register-Zeilen aus BELEG-TEXTEN (Laeufe vor dem Register, Bausteine ohne eigenen annahme()-Aufruf): jeder Beleg mit 'ANNAHME' in hinweis/quelle/
    element ergibt je ANNAHME-Satz eine Zeile art 'text' OHNE Kasten - das Tor meldet sie als 'nicht pruefbar (kein Ort)', nie als belegt."""
    import re
    out = []
    for b in belege or []:
        if not isinstance(b, dict): continue
        t = " ".join(str(b.get(k) or "") for k in ("element", "quelle", "hinweis"))
        for m in re.finditer(r"ANNAHME[^;()]{0,160}", t):
            out.append(dict(element=str(b.get("element") or "?")[:200], zweig=m.group(0).strip()[:200], art="text", kaesten=[], schritt="beleg_text",
                            seite=b.get("seite"), kennung="annahme@%s:%s" % (str(b.get("element") or "?")[:40], _sid(b.get("element"), m.group(0)))))
    return out


def zuruecksetzen():
    """Register leeren (Tests, die mehrere Bauten in einem Prozess rechnen)."""
    _NICHT.clear(); _VETO.clear(); _ANNAHME.clear()


def schreiben(od, schritt=None):
    """audit/nicht_gebaut.json und audit/quellen_veto.json schreiben (Eintraege der genannten bzw. aller Schritte ersetzen die gleichnamigen in der Datei)."""
    A = os.path.join(od, "audit"); os.makedirs(A, exist_ok=True)
    for name, Q in (("nicht_gebaut.json", _NICHT), ("quellen_veto.json", _VETO), ("annahme_register.json", _ANNAHME)):
        p = os.path.join(A, name)
        try: D = json.load(open(p))
        except Exception: D = {}
        S = D.get("schritte") or {}
        for s in ([schritt] if schritt else list(Q)):
            S[s] = Q.get(s, [])
        D = dict(regel="gestalt_quelle: ohne Foto-Messung nicht gebaut; Wolke/LoD2/DOM1/Laser nur Veto (formt nie um)", zeit=time.strftime("%Y-%m-%d %H:%M:%S"),
                 schritte=S, n=sum(len(v) for v in S.values()))
        json.dump(D, open(p, "w"), indent=1, ensure_ascii=False)


@contextlib.contextmanager
def im_schritt(schritt, od=None):
    """Kontext fuer Bausteine, die nicht per Dekorator laufen (z. B. Grundkoerper dach_bauen.gebaeude_aus_lod2): Eintraege laufen unter 'schritt', am Ende geschrieben."""
    _AKTIV.append(schritt); _NICHT.setdefault(schritt, []); _VETO.setdefault(schritt, []); _ANNAHME.setdefault(schritt, [])   # sammelt je Prozess (ein Generatorlauf), Datei je Schritt ersetzt
    try: yield
    finally:
        _AKTIV.pop()
        if od: schreiben(od, schritt)


def uebernehmen(belege, gq):
    """Teil-Belege EINES foto-gemessenen Bauteils (Dach, Anschluss, Kappung ...) erben dessen gestalt_quelle, wenn sie selbst keine und keine Rolle ohne Gestalt haben."""
    return [b if (b.get("gestalt_quelle") or str(b.get("rolle") or "") in ROLLEN_OHNE_GESTALT) else dict(b, gestalt_quelle=gq) for b in belege]


def teilquellen_veto(gq):
    """08.12.2026 (TOR78): Feld gestalt_quelle.teilquellen {mass: quelle} - Teilmasse einer Foto-Messung mit eigener Quelle (Rundkoerper: Kranz-Ober-/Unterkante).
    -> Liste (mass, quelle) der Teilmasse aus einer Veto-Quelle (VETO_QUELLEN). Generisch: jedes Werkzeug kann Teilquellen eintragen."""
    tq = gq.get("teilquellen") if isinstance(gq, dict) else None
    return [(str(k), str(v)) for k, v in (tq.items() if isinstance(tq, dict) else ()) if str(v).lower() in VETO_QUELLEN]


def teilquellen_aus_haufen(H):
    """koerper_auto.json-Haufen -> {mass: quelle} aus allen GUELTIGEN Unterbloecken von H['umriss'] mit Feldern quelle_<mass> (z. B. kranz.quelle_unterkante
    -> 'kranz_unterkante'; nur Kennwoerter ohne Leerzeichen, Freitexte wie quelle_radius bleiben draussen). Fuer gestalt_aus_rund und alte elemente.json (bauweise_bilanz)."""
    out = {}
    U = H.get("umriss") if isinstance(H, dict) else None
    for name, B in (U.items() if isinstance(U, dict) else ()):
        if not isinstance(B, dict) or B.get("gueltig") is False: continue
        for k, v in B.items():
            if k.startswith("quelle_") and isinstance(v, str) and v and " " not in v: out[f"{name}_{k[7:]}"] = v
    return out


def gestalt_aus_rund(H):
    """Foto-Messung eines Rundkoerpers (koerper_auto.json-Haufen) -> gestalt_quelle oder None. Nur mass_quelle 'foto_umriss' mit gueltigem Umriss (tools/rund_aus_umriss.py).
    08.12.2026 TOR78: mit teilquellen (Kranzkanten) - stammt ein Teilmass aus der Wolke, ist die Messung nicht gueltig (gueltig/teilquellen_veto)."""
    tq = teilquellen_aus_haufen(H)
    if H.get("gestalt_quelle"):
        g = dict(H["gestalt_quelle"])
        if tq: g["teilquellen"] = {**tq, **(g.get("teilquellen") or {})}
        return g
    U = H.get("umriss") or {}
    if H.get("mass_quelle") != "foto_umriss" or U.get("gueltig") is False: return None
    n = U.get("fotos"); n = n if isinstance(n, int) else len(n or [])
    g = messung("rund_aus_umriss", n_fotos=n, haufen=H.get("id"), beobachtungen=U.get("beobachtungen"))
    if tq: g["teilquellen"] = tq
    return g


def beleg_pruefen(b):
    """-> None (in Ordnung) oder Grund. Belege mit rolle ohne Gestalt sind ausgenommen."""
    if str(b.get("rolle") or "") in ROLLEN_OHNE_GESTALT: return None
    ok, grund = gueltig(b.get("gestalt_quelle"))
    return None if ok else grund


def _od_aus(args, kw):
    for v in list(args) + list(kw.values()):
        if isinstance(v, str) and os.sep + "audit" + os.sep in v: return v.split(os.sep + "audit" + os.sep)[0]
    return None


def gestalt_pflicht(schritt):
    """Dekorator fuer Bau-Bausteine f(koerper, ...) -> (koerper, belege[, ...]). Nach dem Aufruf: jeder Beleg braucht gueltige gestalt_quelle (oder rolle ohne Gestalt).
    Sonst: GANZER Schritt zurueck (Koerper vor dem Aufruf), alle Gestalt-Belege nach nicht_gebaut.json, Rueckgabe-Belege nur noch 'NICHT GEBAUT'-Zeilen.
    GESTALT_PFLICHT=0 schaltet NICHT ab (es gibt keinen Schalter): Proben ohne Pflicht rufen f.__wrapped__."""
    def deko(f):
        @functools.wraps(f)
        def w(koerper, *args, **kw):
            _AKTIV.append(schritt); _NICHT.setdefault(schritt, []); _VETO.setdefault(schritt, []); _ANNAHME[schritt] = []   # je Lauf des Schritts neu
            try: erg = f(koerper, *args, **kw)
            finally: _AKTIV.pop()
            od = _od_aus(args, kw)
            if not (isinstance(erg, tuple) and len(erg) >= 2 and isinstance(erg[1], list)):
                if od: schreiben(od, schritt)
                return erg
            belege = erg[1]; fehl = [(b, beleg_pruefen(b)) for b in belege if isinstance(b, dict)]
            fehl = [(b, g) for b, g in fehl if g]
            if fehl:
                aus = [b for b in belege if isinstance(b, dict) and str(b.get("rolle") or "") == "nicht_gebaut"]
                _AKTIV.append(schritt)
                try:
                    for b, g in fehl:
                        aus.append(nicht_bauen(b.get("element"), f"{g} - Schritt {schritt} zurueckgenommen", seite=b.get("seite"), versucht=str(b.get("quelle"))[:160]))
                    gut = [b for b in belege if isinstance(b, dict) and not beleg_pruefen(b) and str(b.get("rolle") or "") not in ROLLEN_OHNE_GESTALT]
                    for b in gut: nicht_bauen(b.get("element"), f"mit Foto-Messung, aber Schritt {schritt} zurueckgenommen (anderes Element ohne Foto-Messung im selben Schritt)", seite=b.get("seite"))
                finally: _AKTIV.pop()
                erg = (koerper, aus) + tuple(erg[2:])
            if od: schreiben(od, schritt)
            return erg
        w.gestalt_pflicht = schritt
        return w
    return deko


# ---------------------------------------------------------------- Gegenprobe am eingefrorenen Stand (nur lesen)
# Werkzeug-Kennung im Beleg -> Bau-Schritt (NUR fuer den Bericht; der Waechter liest das Feld). Reihenfolge wie im Generator (modelle/<obj>_gen.py).
SCHRITT_MUSTER = (("gebaeude_aus_lod2", ("dach_bauen", "LoD2", "Grundriss", "Grundkoerper", "Sichthuelle", "DOM1-Dach")), ("korrekturen_aus_json", ("Abweichungsschleife", "ebenen_schleife", "Korrektur ")),
                  ("fenster_aus_json", ("fenster", "Fenster")), ("fassaden_kette.anbauen", ("fassaden_kette", "Relief", "putz_wandbild")), ("oeffnungen_aus_json", ("oeffnungen_bogen", "Bogen", "Tordurchfahrt")),
                  ("umgang_aus_json", ("umgang",)), ("vorbauten_aus_json", ("vorbau", "Vorbau", "Erker", "Vordach")), ("wolkenrest_koerper", ("wolke_rest", "koerper_schleife", "Rundkoerper", "Kasten kasten", "rund_aus_umriss")),
                  ("dach_aus_profil", ("dach_profil", "Dach ab z", "Traufkasten", "Laterne", "Spitze", "dachflaeche")), ("uhren_aus_json", ("uhr", "Uhr")),
                  ("linien_aus_json", ("linien_bauteile", "Gesims", "Band ")), ("gewaende", ("gewaende", "Gewaende")), ("hoehen_aus_json", ("hoehen_angleich", "Hoehenangleich")))


def schritt_von(e):
    t = " ".join(str(e.get(k) or "") for k in ("element", "quelle"))
    return next((n for n, ms in SCHRITT_MUSTER if any(m in t for m in ms)), "sonstige")


def gegenprobe(od, tmp=None):
    """Welche Elemente des Standes wuerden mit gestalt_quelle nicht mehr gebaut? NUR LESEN: die Audit-JSONs des Standes werden in einen Temp-Ordner kopiert.
    (1) Die UMGESTELLTEN Bausteine (bauteile.GESTALT_SCHRITTE + Grundkoerper) laufen wirklich - auf einem Ersatz-Rumpf (Quader im Dachrahmen bis z0, keine Teilbau-
        Geometrie, Sekunden): ihre Belege/nicht_gebaut/Veto sind das Ergebnis der neuen Regel. Dach.json-Teile (Sichthuelle/DOM1) = nicht gebaut (dach_bauen).
    (2) Die NOCH NICHT umgestellten Bausteine: jeder Beleg aus elemente.json ohne Feld -> 'waere NICHT gebaut, sobald der Baustein in GESTALT_SCHRITTE steht'.
    -> dict(umgestellt=[...], nicht_gebaut=[...], veto=[...], ohne_feld={schritt: [...]})."""
    import shutil, tempfile, glob
    au = os.path.join(od, "audit"); T = tmp or tempfile.mkdtemp(prefix="gq_gegenprobe_"); ta = os.path.join(T, "audit"); os.makedirs(ta, exist_ok=True)
    for f in glob.glob(os.path.join(au, "*.json")): shutil.copy(f, ta)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import numpy as np, bauteile as BT
    from manifold3d import Manifold as M
    import gestalt_quelle as G_          # dasselbe Modul wie in bauteile (als __main__ gestartet waere es ein zweites Register)
    G_.zuruecksetzen(); erg = dict(stand=od, umgestellt=[])
    D = json.load(open(os.path.join(ta, "dach_profil.json"))) if os.path.exists(os.path.join(ta, "dach_profil.json")) else None
    if D:
        o, d_, n_ = (np.array(D[k], float) for k in ("o", "d", "n")); hd, hn = D["wand_halb"]; z0 = float(D["z0"])
        rumpf = M.hull_points([[o[0] + a * d_[0] + b * n_[0], o[1] + a * d_[1] + b * n_[1], z] for a in (-hd, hd) for b in (-hn, hn) for z in (0.0, z0)])
    else: rumpf = M.cube((1.0, 1.0, 1.0))
    for nm, dat in (("wolkenrest_koerper", "koerper_auto.json"), ("dach_aus_profil", "dach_profil.json"), ("hoehen_aus_json", "hoehen_angleich.json")):
        pj = os.path.join(ta, dat)
        if not os.path.exists(pj): erg["umgestellt"].append(dict(schritt=nm, ergebnis=f"{dat} fehlt im Stand")); continue
        v0 = rumpf.volume(); k_, b_ = getattr(BT, nm)(rumpf, pj)[:2]
        erg["umgestellt"].append(dict(schritt=nm, volumen_vorher=round(v0, 1), volumen_nachher=round(k_.volume(), 1),
                                      gebaut=[f"{x['element'][:90]} [{(x.get('gestalt_quelle') or {}).get('werkzeug')} {(x.get('gestalt_quelle') or {}).get('n_fotos')} Fotos]" for x in b_ if x.get("gestalt_quelle")],
                                      rolle=[f"{x.get('rolle')}: {x['element'][:90]}" for x in b_ if not x.get("gestalt_quelle")]))
    dj = os.path.join(od, "dach.json")
    if os.path.exists(dj):
        DJ = json.load(open(dj)); tl = DJ.get("teile") or []
        for i_, t_ in enumerate(tl): G_.nicht_bauen(f"Dach Teil {i_} (dach.json: {str(t_.get('quelle') or DJ.get('quelle') or '')[:60]})", "Dachform aus Sichthuelle/DOM1 - nur Obergrenze/Hoehe, keine Gestalt", schritt="gebaeude_aus_lod2")
    erg["nicht_gebaut"] = [x for v in G_._NICHT.values() for x in v]; erg["veto"] = [x for v in G_._VETO.values() for x in v]
    of = {}
    E = json.load(open(os.path.join(od, "elemente.json")))
    for i_, e in enumerate(E):
        st = schritt_von(e)
        if st in ("wolkenrest_koerper", "dach_aus_profil", "hoehen_aus_json"): continue       # oben wirklich gerechnet
        g = beleg_pruefen(e)
        if g: of.setdefault(st, []).append(dict(nr=i_, element=str(e.get("element"))[:110], grund=g))
    erg["ohne_feld"] = of
    if not tmp: shutil.rmtree(T, ignore_errors=True)
    return erg


if __name__ == "__main__":
    try:
        if len(sys.argv) >= 3 and sys.argv[1] == "--gegenprobe":
            G = gegenprobe(os.path.abspath(sys.argv[2]))
            for u in G["umgestellt"]:
                print(f"== {u['schritt']}: Volumen {u.get('volumen_vorher')} -> {u.get('volumen_nachher')} {u.get('ergebnis', '')}")
                for x in u.get("gebaut", []): print(f"   GEBAUT {x}")
                for x in u.get("rolle", []): print(f"   {x}")
            for x in G["nicht_gebaut"]: print(f"NICHT GEBAUT [{x['schritt']}] {x['element'][:100]} | {x['grund'][:140]}")
            for x in G["veto"]: print(f"VETO ROT [{x['schritt']}] {x['element'][:80]} {x['art']} {x['wert_m']} > {x['grenze_m']} ({x['quelle']}) {x['text'][:100]}")
            for st, L in G["ohne_feld"].items(): print(f"OHNE FELD [{st}] {len(L)} Belege, z. B. {L[0]['element'][:90]}")
            if len(sys.argv) >= 4: json.dump(G, open(sys.argv[3], "w"), indent=1, ensure_ascii=False)
            sys.exit(0)
        print(__doc__); sys.exit(0)
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
