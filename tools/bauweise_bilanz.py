#!/usr/bin/env python3
"""bauweise_bilanz.py - BAUWEISE JE ELEMENT als Fortschrittszaehler der Kette (30.11.2026, Irrfahrt-Bericht Abschnitt 2 A, Nutzerentscheidung 30.11.).
WARUM: fast jede Irrfahrt kam daher, dass das gemeldete Mass (F1, x/11, Torzahl) nicht das Ziel war - der Turmkoerper blieb zwei Tage LoD2 + Raster, waehrend
Tore besser wurden. Ziel ist "Vektor aus Foto-Massliste" je Element (V3-Rezept). Diese Bilanz zaehlt das, als Zeile vor ERGEBNIS: sinkt x -> ROT.
Verwandt: tools/quellen_waechter.py (rot/gruen je Element, gleiche Gueltigkeit), tools/gestalt_quelle.py (Feld gestalt_quelle, FOTO_WERKZEUGE),
modelle/PLAN_HANDMODELL_IN_KETTE.md (TURMKOERPER ALS VEKTOR). Vorlaeufer: keiner (Bauweise wurde bisher von Hand gegen V3 verglichen, Memory 29.11.).

BAUWEISE je Eintrag aus den VORHANDENEN Herkunftsfeldern, nichts neu gemessen:
  vektor_fotomass  Feld gestalt_quelle gueltig (gestalt_quelle.gueltig: Foto-Werkzeug, >= 3 Fotos) und Werkzeug baut Vektor (nicht RASTER_WERKZEUGE)
                   - NUR dieses Feld zaehlt fuer x (Text ist kein Beleg, wie quellen_waechter).
  raster           gestalt_quelle gueltig mit Raster-Werkzeug, oder ohne Feld und Herkunft Hoehenbild/Relief/Wandbild/npz
  huelle           Herkunft Wolke/Sichthuelle (auch gestalt_quelle-Werkzeug wolke/sichthuelle/dom1) und koerper_auto-Haufen ohne Fotomessung
  lod2             rolle 'basis' oder Herkunft LoD2
  katalog          Vorlage/Baukasten/Erkennerkasten (OWLv2) ohne Fotoprofil
  nicht_gebaut     rolle 'nicht_gebaut' / Eintrag 'NICHT GEBAUT ...' (Fotoauftrag) - zaehlt in N, nie als Vektor
  ungemessen       gebaut, aber ohne gestalt_quelle und ohne erkennbare Herkunft - ROT (Luecke der Erfassung: das Messwerkzeug muss das Feld beim Schreiben setzen)
  oberflaeche      Raster als Steinoberflaeche AUF dem Vektorkoerper: Feld bauweise 'raster_oberflaeche' (fassaden_kette.anbauen mit stein_max) - erlaubt, nicht in N;
                   ohne Vektorkoerper (kein stein_max) ist dieselbe Platte 'raster' = Raster als Gestalt
  vorgang          rolle vorgang/bericht/veto/verworfen/korrektur oder Drucktechnik/Korrektur (VORGANG_QUELLEN) - kein Bauteil, nicht in N
                   KORREKTUR (TOR84, 05.12.2026): Hoehenangleich verformt vorhandene Bauteile (warp z) und ist selbst kein Bauteil - weder in x noch in N
                   (angenommen oder per Veto verworfen). Vorher zaehlte jede angenommene Korrektur als 'vektor_fotomass' -> die Veto-Sperre liess x/N sinken.
ZAEHLREGEL: REGEL (Kennung) steht in jeder Ausgabe. Hat der Bezug eine andere Regel, wird er GEPAART umgezaehlt (umzaehlen: seine Eintraege, die nach der
  aktuellen Regel kein Bauteil sind, fallen aus x und N) und die Zeile 'BAUWEISE BEZUG UMGEZAEHLT' steht im Log. SCHUMMELSCHUTZ: nur Eintraege, die
  kein_bauteil() belegt (Korrektur-Werkzeug/rolle), duerfen N senken; ein echtes Bauteil, das wegfaellt, senkt x -> ROT wie bisher.
  HISTORIE der Zaehlregel: r1 (bis 05.12.) jede Zeile 1; r2-korrektur-kein-bauteil (05.12., TOR84) Korrekturen raus; r3-reihe-je-bauteil (07.12.2026,
  Kurzkette int-1206c 53e377227 '62/72 -> 56/66' obwohl an den Konsolen 3 Loecher + 2 Koepfe zu 5 Koepfen wurden: eine Reihe gleicher Bauteile zaehlt je
  gebautem Stueck, Feld 'anzahl' bzw. '<n> von <m> gebaut'; test_bauweise_reihe_stueck). Sollwert unveraendert: x sinkt weiter, wenn ein Stueck wegfaellt.
Die Unterteilung der Nicht-Vektor-Klassen liest den Text der Felder quelle/element (ANNAHME: Herkunftstexte der Bausteine; Quelle sollte kuenftig 'rolle'/'bauweise' setzen).
VERGLEICH: --vergleich DATEI, sonst Bestand modelle/<obj>/bestand/bauweise_bilanz.json, sonst Vorlauf (audit/bauweise_bilanz.json vor dem Ueberschreiben).
x kleiner als Bezug oder ungemessene Elemente -> ROT (rc 5), Zeile 'BAUWEISE ROT: x/N < Bezug'. --fortschreiben: Bestand = Maximum (nur volle Laeufe, nie Teilbau/Kurzkette).
Aufruf: python3 -I tools/bauweise_bilanz.py modelle/<objekt>/objekt.json|<objektordner> [--aus J] [--vergleich J] [--fortschreiben] [--ohne_vergleich]
Ausgabe: audit/bauweise_bilanz.json + Zeile 'BAUWEISE: x/N Vektor aus Fotomass (...)'. rc: 0 gruen, 5 ROT (x gesunken), 3 nicht geprueft (keine Bauteile), 1 Absturz.
"""
import os, re, sys, json, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gestalt_quelle as GQ

RC_ROT = 5
RC_NICHT_GEPRUEFT = 3
KLASSEN = ("vektor_fotomass", "raster", "huelle", "lod2", "katalog", "nicht_gebaut", "ungemessen")
OBERFLAECHE = "oberflaeche"     # Raster als Steinoberflaeche AUF dem Vektorkoerper (CLAUDE.md "Raster nur Steinoberflaeche") - eigene Klasse, nicht in N
# Herkunft der Reliefplatten, die NUR fassaden_kette.anbauen schreibt (test_bauweise_bilanz prueft, dass jede im Quelltext von tools/fassaden_kette.py steht).
# Rueckfall fuer elemente.json ohne Feld 'bauweise' (vor 30.11.2026): steht der Bericht STEIN_MAX_BERICHT im selben Bau, hat anbauen alle diese Platten mit
# relief_einsatz.koerper(stein_max) auf die Steinoberflaeche des Vektorkoerpers begrenzt (fassaden_kette.anbauen: relief_koerper = _rk(..., stein_max=sm_)).
ANBAUEN_QUELLEN = ("fassaden_kette.koerper_flaeche", "fassaden_kette.flaeche_relief", "fassaden_kette.relief_bereinigen", "tools/quader_raster.py",
                   "Kettenstufe mono: tools/relief_aus_fotos_mono.py", "putz_wandbild.relief_kanten_beleg", "putz_wandbild.relief_vorbau_flach",
                   "tools/putz_wandbild.py: entzerrte Einzelfotos", "tools/relief_kantenglatt.py", "tools/steine_aus_foto.py --foto", "bauteile.eckquader_aus_relief",
                   "Netz der dichten Wolke (Hoehenbild 5 cm)")
STEIN_MAX_BERICHT = "tools/turm_vektor.stein_max"
RASTER_WERKZEUGE = {"putz_wandbild"}                     # gueltige Foto-Messung, aber gebaut als Hoehenbild (Raster) - nur Steinoberflaeche erlaubt
ROLLEN_VORGANG = {"vorgang", "bericht", "veto", "verworfen", "bezug", "ausgerichtet", "deck", "korrektur"}
REGEL = "r3-reihe-je-bauteil"                             # Zaehlregel-Kennung (r1 = vor TOR84: Hoehenangleich zaehlte als Bauteil; r2 = Reihe zaehlte als 1 Element)
# r3 (07.12.2026, Kurzkette int-1206c 62/72 -> 56/66): eine Reihe gleicher Bauteile (Balkenkopf-Reihe) zaehlt mit ihrer Zahl GEBAUTER Stuecke (Feld 'anzahl',
# sonst '<n> von <m> gebaut' im Elementtext) - Zusammenlegen zweier Reihen oder Ersetzen eines widerlegten Lochs durch einen Kopf senkt x nicht mehr.
STUECK_TEXT = re.compile(r"(\d+) von \d+ gebaut")
# Werkzeuge/Herkunft, die vorhandene Bauteile nur VERFORMEN (kein eigenes Bauteil) - auch fuer alte elemente.json ohne rolle 'korrektur' (Stand/Bestand):
KORREKTUR_WERKZEUGE = {"hoehen_angleich"}
KORREKTUR_QUELLEN = ("tools/hoehen_angleich.py",)
KORREKTUR_NAMEN = ("Hoehenangleich:",)
KORREKTUR_TEXTE = ("Feinrauschen ohne Fotokante geglaettet",)      # Glaett-Bericht (fassaden_kette.kantenglatt) auf vorhandener Reliefplatte - kein Bauteil
# Eintraege ohne rolle, die nach ihrer Herkunft kein Bauteil sind (Drucktechnik, Korrektur, Ersatzvermerk) - Herkunftstexte der Bausteine:
VORGANG_QUELLEN = ("bauteile.entlueften", "generator (decompose", "abweichungsschleife", "bauteile.aushoehlen", "bauteile.wandversatz_fassade",
                   "dach_bauen.nebenteile_durch_rund", "dach_bauen.ueber_traufe_nur_dach", "gestalt_quelle.nicht_bauen")
# Rueckfall fuer Eintraege OHNE Feld (aeltere Bausteine): nur eindeutige Herkunftsangaben; alles andere ist 'ungemessen' (Erfassungsluecke), nicht geraten.
MARKEN = (("lod2", ("lod2",)),
          ("katalog", ("baukasten", "owlv2")),
          ("raster", ("hoehenbild", ".npz")),
          ("huelle", ("dichte wolke", "dichten wolke", "sichthuelle")))
# Verwurfs-Belege der Bausteine (ortsteine, bauteile: Linien/Kasten/Vorbau/Laufgang ...) schreiben '<Teil> ... NICHT gebaut (Grund)' oft OHNE rolle; ohne gueltige
# gestalt_quelle ist das kein gebautes Teil (sonst 'ungemessen' = BAUWEISE ROT fuer ein Teil, das gar nicht im Modell steht). Test: test_bauweise_nicht_gebaut_beleg.py
NICHT_GEBAUT_RE = re.compile(r"\bNICHT gebaut\b", re.I)
WERKZEUG_KLASSE = {"lod2": "lod2", "wolke": "huelle", "dichte_wolke": "huelle", "sichthuelle": "huelle", "dom1": "huelle", "laser": "huelle", "vormodell": "huelle"}


def klasse(e, stein_max=False):
    """Eintrag aus elemente.json -> (klasse, grund). klasse 'vorgang' = kein Bauteil, 'oberflaeche' = Raster auf dem Vektorkoerper (nicht in N).
    stein_max: im selben Bau steht der Bericht STEIN_MAX_BERICHT (Reliefplatten von fassaden_kette.anbauen auf die Steinoberflaeche begrenzt)."""
    rolle = str(e.get("rolle") or ""); q = str(e.get("quelle") or ""); el = str(e.get("element") or "")
    if rolle == "nicht_gebaut" or el.upper().startswith("NICHT GEBAUT"): return "nicht_gebaut", "rolle nicht_gebaut (Fotoauftrag)"
    if NICHT_GEBAUT_RE.search(el) and not GQ.gueltig(e.get("gestalt_quelle"))[0]:     # 05.12.2026 (auto12051152 #90): Verwurfs-Beleg '<Teil> ... NICHT gebaut (Grund)'
        return "nicht_gebaut", "Verwurfs-Beleg ohne rolle ('NICHT gebaut' im Text, keine gestalt_quelle): " + q[:60]   # ohne rolle - kein gebautes Teil
    if rolle == "basis": return "lod2", "rolle basis (LoD2-Grundriss/Wand bis Traufe)"
    if rolle in ROLLEN_VORGANG: return "vorgang", f"rolle {rolle}"
    if kein_bauteil(dict(name=el, quelle=q, werkzeug=(e.get("gestalt_quelle") or {}).get("werkzeug") if isinstance(e.get("gestalt_quelle"), dict) else None)):
        return "vorgang", "Korrektur (verformt vorhandene Bauteile, kein eigenes Bauteil): " + q[:60]
    if el.startswith("Korrektur ") or any(m in q.lower() for m in VORGANG_QUELLEN): return "vorgang", "Drucktechnik/Korrektur: " + q[:60]
    bw = str(e.get("bauweise") or "")
    if bw == "raster_oberflaeche": return OBERFLAECHE, "Feld bauweise raster_oberflaeche (fassaden_kette.anbauen mit stein_max, Turmkoerper = Vektor)"
    if bw == "raster": return "raster", "Feld bauweise raster (Reliefplatte ohne Vektorkoerper darunter = Raster als Gestalt)"
    if not bw and any(q.startswith(m) for m in ANBAUEN_QUELLEN):
        return (OBERFLAECHE, "Reliefplatte aus fassaden_kette.anbauen, Bau mit stein_max-Bericht (Steinoberflaeche auf dem Vektorkoerper)") if stein_max else \
               ("raster", "Reliefplatte aus fassaden_kette.anbauen ohne stein_max = Raster als Gestalt")
    if str(e.get("variante") or "") == "raster": return "raster", "Feld variante raster (Bauteil als Hoehenbild)"
    gq = e.get("gestalt_quelle")
    ok, grund = GQ.gueltig(gq)
    w = str((gq or {}).get("werkzeug") or "").lower() if isinstance(gq, dict) else ""
    tv = GQ.teilquellen_veto(gq)                                                        # 08.12.2026 TOR78: Teilmass aus der Wolke -> kein Vektor aus Fotomass
    if ok and tv: return "huelle", f"gestalt_quelle {w}, aber Teilmass aus Veto-Quelle (OBERSTE REGEL): " + ", ".join(f"{k} aus {v}" for k, v in tv)
    if ok: return ("raster", f"gestalt_quelle {w} (Raster-Werkzeug)") if w in RASTER_WERKZEUGE else ("vektor_fotomass", f"gestalt_quelle {grund}")
    if w in WERKZEUG_KLASSE: return WERKZEUG_KLASSE[w], f"gestalt_quelle {w}: {grund}"
    t = (q + " " + el).lower()
    for k, mm in MARKEN:
        m = next((m for m in mm if m in t), None)
        if m: return k, f"ohne gueltige gestalt_quelle, Herkunft '{m}'" + (f" ({grund})" if gq else "")
    return "ungemessen", "UNGEMESSEN: gebaut ohne gueltige gestalt_quelle" + (f" ({grund})" if gq else " (Feld fehlt - Messwerkzeug muss es beim Schreiben setzen)")


# 08.12.2026 TOR78 (Methoden-Review 08.12. Punkt 5): Steinoberflaechen, deren HOEHE (Steinstirn, Tiefpass, Massstab) aus dem Scan-Relief = Netz der dichten Wolke
# kommt. Erlaubt ist Raster nur als Steinoberflaeche - die Hoehe aus der Wolke bleibt trotzdem ein Verstoss gegen die OBERSTE REGEL und wird ausgewiesen
# (nicht gemessen -> Fotoauftrag/foto_mass), statt still als 'erlaubt' zu verschwinden. Feld hoehe_quelle (fassaden_kette.anbauen), sonst Herkunft (alte elemente.json):
SCAN_HOEHE_QUELLEN = ("Netz der dichten Wolke",                        # Grobrelief = Hoehenbild des Wolkennetzes
                      "Kettenstufe mono: tools/relief_aus_fotos_mono.py",  # Tiefpass + Massstab des Hochpasses vom Scan-Relief
                      "tools/steine_aus_foto.py --foto",               # Steinstirn = Median des Scan-Reliefs je Stein
                      "bauteile.eckquader_aus_relief",                 # Eckquader auf dem steine_aus_foto-Relief
                      "tools/quader_raster.py")                        # Stirnflaeche = Median der Tiefe des darunterliegenden (Scan-/Mono-)Reliefs (ANNAHME: kein Fotomass)


def hoehe_aus_wolke(e):
    """Reliefplatte (Steinoberflaeche) mit Hoehe aus dem Scan-Relief? Feld hoehe_quelle (Veto-Quelle) gilt vor der Herkunft."""
    hq = e.get("hoehe_quelle")
    if hq is not None: return str(hq).lower() in GQ.VETO_QUELLEN
    q = str(e.get("quelle") or "")
    return any(q.startswith(m) for m in SCAN_HOEHE_QUELLEN)


def stueck(e, name=None):
    """Zahl gebauter Bauteile eines Eintrags (r3): Feld 'anzahl' (int >= 1), sonst bei Reihen (gestalt_quelle.typ '*_reihe' bzw. Text 'Reihe') '<n> von <m> gebaut'
    aus dem Text, sonst 1. Nie 0: ein Eintrag zaehlt wie bisher mindestens einmal (Schummelschutz unveraendert)."""
    a = e.get("anzahl")
    if isinstance(a, int) and not isinstance(a, bool) and a >= 1: return a
    t = str(name if name is not None else (e.get("element") or e.get("name") or ""))
    gq = e.get("gestalt_quelle") if isinstance(e.get("gestalt_quelle"), dict) else {}
    if str(gq.get("typ") or "").endswith("_reihe") or "Reihe" in t:
        m = STUECK_TEXT.search(t)
        if m: return max(int(m.group(1)), 1)
    return 1


def kein_bauteil(e):
    """Belegtes Nicht-Bauteil nach REGEL (gilt fuer Roh-Eintraege {name, quelle, werkzeug} UND fuer gespeicherte Bilanz-Eintraege {name, werkzeug, grund}).
    Nur Korrekturen (Hoehenangleich) und Glaett-Berichte - alles andere bleibt Bauteil (Schummelschutz: N sinkt nie durch ein echtes Bauteil)."""
    w = str(e.get("werkzeug") or "").lower(); n = str(e.get("name") or ""); q = str(e.get("quelle") or "")
    return w in KORREKTUR_WERKZEUGE or any(q.startswith(m) for m in KORREKTUR_QUELLEN) or any(n.startswith(m) for m in KORREKTUR_NAMEN) \
        or any(m in n for m in KORREKTUR_TEXTE)


def umzaehlen(R):
    """Bezug (gespeicherte Bilanz) -> (x, N, n_raus, hinweis) nach der AKTUELLEN Regel. Gleiche Regel -> unveraendert. Andere/fehlende Regel: Eintraege
    (elemente bzw. elemente_vektor beim Bestand), die kein_bauteil() belegt, fallen aus x (wenn Vektor) und N. Ohne Eintragsliste -> unveraendert + Hinweis."""
    x, N = R.get("x"), R.get("N")
    if R.get("regel") == REGEL: return x, N, 0, ""
    E = R.get("elemente")
    if E is None and R.get("elemente_vektor") is not None: E = R["elemente_vektor"]
    if E is None: return x, N, 0, f"Bezug ohne Eintragsliste (Regel {R.get('regel') or 'r1'}) - nicht umzaehlbar"
    raus = [e for e in E if e.get("klasse") not in ("vorgang", OBERFLAECHE) and kein_bauteil(e)]
    xr = sum(1 for e in raus if e.get("klasse") == "vektor_fotomass")
    bleib = [e for e in E if e.get("klasse") not in ("vorgang", OBERFLAECHE) and not kein_bauteil(e)]   # r3: Reihen mit ihrer Stueckzahl (gespeichert ohne 'stueck' -> Text)
    mehr = sum((e.get("stueck") or stueck(e)) - 1 for e in bleib)
    mehr_x = sum((e.get("stueck") or stueck(e)) - 1 for e in bleib if e.get("klasse") == "vektor_fotomass")
    if R.get("elemente") is None: mehr = mehr_x                          # Bestand speichert nur Vektor-Eintraege: N um dieselben Stuecke
    return x - xr + mehr_x, (N - len(raus) + mehr) if isinstance(N, int) else N, len(raus), \
        f"Regel {R.get('regel') or 'r1'} -> {REGEL}: {len(raus)} Korrektur(en) aus x/N, Reihen je Stueck +{mehr_x} Vektor"


def bilanz(od):
    """Objektordner -> dict(x, N, klassen{k: n}, elemente[...], werkzeuge{w: n Vektor}). Fehlende elemente.json = N 0."""
    E = []; ep = os.path.join(od, "elemente.json"); kp = os.path.join(od, "audit", "koerper_auto.json")
    HF = {}                                                                             # 08.12.2026 TOR78: Teilquellen alter elemente.json aus dem Haufen
    if os.path.exists(kp):
        try: HF = {h.get("id"): h for h in (json.load(open(kp)) or {}).get("haufen") or [] if isinstance(h, dict)}
        except (OSError, ValueError): HF = {}
    if os.path.exists(ep):
        EL = [e for e in (json.load(open(ep)) or [])]
        sm = any(isinstance(e, dict) and str(e.get("quelle") or "").startswith(STEIN_MAX_BERICHT) for e in EL)
        for i, e in enumerate(EL):
            if not isinstance(e, dict): continue
            gq = e.get("gestalt_quelle") if isinstance(e.get("gestalt_quelle"), dict) else {}
            if gq.get("haufen") in HF and "teilquellen" not in gq:
                tq = GQ.teilquellen_aus_haufen(HF[gq["haufen"]])
                if tq: e = dict(e, gestalt_quelle=dict(gq, teilquellen=tq))
            k, g = klasse(e, stein_max=sm)
            E.append(dict(datei="elemente.json", nr=i, seite=e.get("seite"), name=str(e.get("element"))[:120], klasse=k, grund=g, werkzeug=gq.get("werkzeug"), stueck=stueck(e)))
            if k == OBERFLAECHE and hoehe_aus_wolke(e): E[-1]["hoehe_wolke"] = True
    if os.path.exists(kp):
        for h in (json.load(open(kp)) or {}).get("haufen") or []:
            if not h.get("angenommen") or h.get("form") == "rund": continue      # rund = Foto-Umriss, steht als Rundkoerper in elemente.json (nicht doppelt zaehlen)
            ok, g = GQ.gueltig(h.get("gestalt_quelle"))
            E.append(dict(datei="audit/koerper_auto.json", nr=h.get("id"), seite=None, name=f"{h.get('form')} {h.get('id')}", klasse="vektor_fotomass" if ok else "huelle",
                          grund=g if ok else f"Wolkenhaufen ohne Fotomessung ({g})", werkzeug=(h.get("gestalt_quelle") or {}).get("werkzeug")))
    bt = [e for e in E if e["klasse"] not in ("vorgang", OBERFLAECHE)]
    kl = {k: sum(e.get("stueck", 1) for e in bt if e["klasse"] == k) for k in KLASSEN}
    wz = {}
    for e in bt:
        if e["klasse"] == "vektor_fotomass": wz[e["werkzeug"]] = wz.get(e["werkzeug"], 0) + e.get("stueck", 1)
    return dict(regel=REGEL, x=kl["vektor_fotomass"], N=sum(e.get("stueck", 1) for e in bt), klassen=kl, werkzeuge=wz, n_oberflaeche=sum(1 for e in E if e["klasse"] == OBERFLAECHE),
                n_oberflaeche_wolke=sum(1 for e in E if e["klasse"] == OBERFLAECHE and e.get("hoehe_wolke")),
                n_vorgang=sum(1 for e in E if e["klasse"] == "vorgang"), elemente=E)


def zeile(B, ref=None):
    nv = [e for e in B["elemente"] if e["klasse"] not in ("vektor_fotomass", "vorgang", OBERFLAECHE)]
    kl = ", ".join(f"{k} {n}" for k, n in B["klassen"].items() if n and k != "vektor_fotomass")
    liste = "; ".join(f"#{e['nr']} {e['name'][:40]} [{e['klasse']}]" for e in nv[:8]) + (f"; +{len(nv) - 8} weitere (audit/bauweise_bilanz.json)" if len(nv) > 8 else "")
    t = f"BAUWEISE: {B['x']}/{B['N']} Vektor aus Fotomass" + (f" (nicht Vektor: {kl} - {liste})" if nv else "")
    if B.get("n_oberflaeche"): t += f"; Steinoberflaeche auf Vektorkoerper {B['n_oberflaeche']} (erlaubt, nicht in N)"
    if B.get("n_oberflaeche_wolke"): t += (f", davon {B['n_oberflaeche_wolke']} mit Hoehe aus dem Scan-Relief (Wolke, OBERSTE REGEL) - nicht fotogemessen -> "
                                           "Fotoauftrag/foto_mass (Liste: audit/bauweise_bilanz.json hoehe_wolke)")
    if B["klassen"].get("ungemessen"): t += f" - UNGEMESSEN ROT: {B['klassen']['ungemessen']} Elemente ohne gestalt_quelle"
    if ref is not None: t += f" - Bezug {ref['x']}/{ref['N']} ({ref['quelle']})"
    return t


def _lade(p):
    try: return json.load(open(p))
    except (OSError, ValueError): return None


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--aus"); ap.add_argument("--vergleich")
    ap.add_argument("--fortschreiben", action="store_true", help="Bestand modelle/<obj>/bestand/bauweise_bilanz.json = Maximum (nur volle Laeufe)")
    ap.add_argument("--ohne_vergleich", action="store_true", help="nur zaehlen (z. B. eingefrorener Stand als Bezug der Kurzkette)")
    a = ap.parse_args(argv)
    od = os.path.abspath(a.objekt) if os.path.isdir(a.objekt) else os.path.dirname(os.path.abspath(a.objekt))
    aus = a.aus or os.path.join(od, "audit", "bauweise_bilanz.json"); bp = os.path.join(od, "bestand", "bauweise_bilanz.json")
    ref = None
    if not a.ohne_vergleich:
        for q, p in ((("vergleich", a.vergleich),) if a.vergleich else ()) + (("Bestand", bp), ("Vorlauf", aus)):
            R = _lade(p)
            if R and isinstance(R.get("x"), int):
                x_, N_, nr_, h_ = umzaehlen(R)
                ref = dict(x=x_, N=N_, quelle=f"{q} {p}", zeit=R.get("zeit"), regel=REGEL, x_gespeichert=R["x"], N_gespeichert=R.get("N"), umgezaehlt=h_)
                if h_: print(f"BAUWEISE BEZUG UMGEZAEHLT ({q}): {R['x']}/{R.get('N')} -> {x_}/{N_} - {h_} (gepaart, gleiche Zaehlregel)", flush=True)
                break
            if q == "vergleich": print(f"BAUWEISE: Vergleichsdatei {p} unlesbar - kein Bezug", flush=True)
    B = bilanz(od)
    if not B["N"] and ref is not None and (ref.get("x") or 0) > 0:      # SCHUMMELSCHUTZ (TOR84): alle Bauteile weg (nur Korrekturen/Berichte) ist ein Rueckschritt, nie 'nicht geprueft'
        print(f"BAUWEISE ROT: 0/0 Bauteile, Bezug {ref['x']}/{ref['N']} ({ref['quelle']}) - alle Bauteile weggefallen", flush=True)
        B.update(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), objekt=od, bezug=ref, rot=[f"x 0 < Bezug {ref['x']}"], zeile=zeile(B, ref))
        os.makedirs(os.path.dirname(aus), exist_ok=True); json.dump(B, open(aus, "w"), indent=1, ensure_ascii=False); return RC_ROT
    if not B["N"]:
        print(f"BAUWEISE NICHT GEPRUEFT: keine Bauteile in {od}/elemente.json bzw. audit/koerper_auto.json", flush=True); return RC_NICHT_GEPRUEFT
    sinkt = ref is not None and B["x"] < ref["x"]; ug = [e for e in B["elemente"] if e["klasse"] == "ungemessen"]
    rl = ([f"x {B['x']} < Bezug {ref['x']} ({ref['quelle']})"] if sinkt else []) + ([f"UNGEMESSEN {len(ug)}: " + "; ".join(f"#{e['nr']} {e['name'][:50]}" for e in ug[:10])] if ug else [])
    rot = bool(rl)
    B.update(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), objekt=od, bezug=ref, rot=rl, zeile=zeile(B, ref))
    os.makedirs(os.path.dirname(aus), exist_ok=True); json.dump(B, open(aus, "w"), indent=1, ensure_ascii=False)
    print(B["zeile"], flush=True)
    if sinkt: print(f"BAUWEISE ROT: {B['x']}/{B['N']} Vektor aus Fotomass < Bezug {ref['x']}/{ref['N']} ({ref['quelle']}) - Rueckschritt der Bauweise", flush=True)
    if ug: print(f"BAUWEISE ROT: UNGEMESSEN {len(ug)} gebaute Elemente ohne gestalt_quelle (Messwerkzeug setzt das Feld nicht oder Form nicht aus Fotomass) - " + rl[-1][:300], flush=True)
    if a.fortschreiben and not sinkt:
        alt = _lade(bp)
        if not alt or B["x"] > int(alt.get("x") or 0):
            os.makedirs(os.path.dirname(bp), exist_ok=True); json.dump({k: v for k, v in B.items() if k != "elemente"} | dict(elemente_vektor=[e for e in B["elemente"] if e["klasse"] == "vektor_fotomass"]),
                                                                       open(bp, "w"), indent=1, ensure_ascii=False)
            print(f"BAUWEISE: Bestand fortgeschrieben {bp} ({(alt or {}).get('x')} -> {B['x']})", flush=True)
    return RC_ROT if rot else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception as e:
        import traceback; traceback.print_exc(); print(f"BAUWEISE ABSTURZ: {type(e).__name__} {e}", flush=True); sys.exit(1)
