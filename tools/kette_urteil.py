#!/usr/bin/env python3
"""kette_urteil.py - EIN URTEIL JE AENDERUNG (08.12.2026, Methoden-Review Lauf 3 Schritt 2, Doku/projekt/pipeline/methoden_review_20261208.md).
Verwandt: tools/kurzkette.py (ruft das Urteil), tools/bestenliste_tor.py (Bestenliste je Region), tools/bauweise_bilanz.py (Bauweise je Element), tools/bestand_tor.py; Vorlaeufer: keiner.
WARUM (Rueckblick Doku/projekt/pipeline/rueckblick_tore_1208.md): die Tore melden nur Rot (Gewinne TOR130/TOR131: 0 von 2 als Gewinn gemeldet), die
Bauweise x/N ist absolut und ortlos, der Nenner wechselt (66 -> 60 -> 64; TOR127 Falsch-Rot, weil Phantome wegfielen), und ob ein Rot NEU oder GEERBT ist,
musste die Hauptsitzung jedes Mal von Hand aus drei Dateien zusammensuchen. Dieses Werkzeug buendelt das, was die Kurzkette schon misst - es misst NICHTS
neu und ist KEIN Tor (kein neues Rot-Kriterium ausser der Pruefung der eigenen Eingabe 'veraltete Fleckenliste').

Quellen je Kurzlauf <lauf> (alles schon da): kurzkette_ergebnis.json (Stand, Bestand-Tor), bestenliste/bestenliste_tor.json (Regionen schlechter als
Bestenliste/Stand, Feld 'referenzen' je Region), bauweise_stand.json (Bauweise je Element des Standes, gleiche Zaehlregel) + repo/modelle/<ziel>/audit/
bauweise_bilanz.json (je Element dieses Laufs), optional repo/modelle/<ziel>/audit/abweichungen_liste.json (Finder-Arbeitsliste der Kurzkette, Stufe
abweichungsfinder_liste in tools/kurzkette.py). Vorlauf = juengster frueherer Kurzlauf auf demselben Stand mit Bestenliste, dessen Commit VORFAHR des Lauf-Commits
ist (10.12.2026 M1/KET169: vorher der zeitlich letzte, auch aus fremden/verworfenen Zweigen; vorlauf_waehlen) (oder --vorlauf DIR|bestenliste.json).

AMPEL je Region (Bestenliste): NEU = schlechter als der Stand und ohne Vorlauf-Nachbar (<= NAH_M) oder gegen den Vorlauf um >= WACHS_FAKTOR gewachsen;
  GEERBT = nicht schlechter als der eingefrorene Stand ('Bestand gleich schlecht', die Referenz des Standes fehlt in 'referenzen') ODER im Vorlauf <= NAH_M
  mit aehnlicher Kantenlaenge; BESSER = gegen den Vorlauf um >= WACHS_FAKTOR geschrumpft oder (rote Vorlauf-Region) verschwunden/unter der Meldeschwelle.
  UNVERGLEICHBAR (10.12.2026 S01) = Messgeraet von Lauf und Vorlauf verschieden (messgeraet_paar: Lineal-Code, Kamera-Pool, Kantenbeleg, Kamerasatz bei
  gleichem STL) -> kein NEU/BESSER aus dem Laengenvergleich, Gesamtzeile 'MESSGERAET GEWECHSELT'. Test tools/test_urteil_messgeraet_gepaart.py.
AMPEL je Bauteil (Bauweise): Bauteil-ID = Bauart-Wort(e) + Fassade(n) aus dem Elementnamen, Paarung Stand<->Lauf je ID ueber die Lage im Namen (u/z/x/y,
  <= PAAR_M), sonst Reihenfolge. FESTER NENNER = Bauteile des Standes (ohne vorgang/oberflaeche), nicht N des Laufs. vektor->vektor GLEICH, nicht-vektor
  -> vektor BESSER, vektor -> nicht-vektor oder WEG = NEU (Ort aus dem Namen), nicht-vektor -> nicht-vektor GEERBT; Bauteile nur im Lauf = 'dazu' (nicht im Nenner),
  als Vektor BESSER. VORLAUF (08.12., Fall 172348 'Band f00 z11.6' NEU, obwohl schon im Vorlauf 162452 weg): mit <vorlauf>/repo/modelle/<ziel>/audit/
  bauweise_bilanz.json (oder --bauweise_vorlauf) ist ein Rueckschritt gegen den Stand nur NEU, wenn der Vorlauf das Bauteil (gleiche ID) noch als Vektor hatte, sonst GEERBT.
AMPEL Bestand-Tor: Rueckschritt-Zeile NEU (GEERBT, wenn schon im Vorlauf), Zone 'besser' BESSER, 'gleich' GLEICH.
Gesamtzeile 'URTEIL <lauf>: neu schlechter x, geerbt y, besser z (gleich g)'. ANNAHME: NAH_M 3 m (Auftrag 08.12.), WACHS_FAKTOR 1,5 (Rauschband der
  Regionslaenge ungemessen; TOR131 110 -> 67 m = 0,61 liegt darunter, A->B 107 -> 119 m = gleich).

  python3 -I tools/kette_urteil.py <lauf> [--vorlauf DIR|bestenliste.json|keiner] [--ergebnis J] [--bestenliste J] [--bauweise J] [--bauweise_stand J]
                                   [--bauweise_vorlauf J] [--finder J] [--stl STL] [--aus DIR] [--top 30]
  -> <aus|lauf>/urteil.json + urteil.md. rc 0 Urteil geschrieben, 5 ROT (nur 'veraltete Fleckenliste': stl_sha1 der Finder-Liste != STL des Laufs),
     2 keine Daten (weder Bestenliste noch Bauweise).
Test: tools/test_kette_urteil.py (synthetisch). Echt 08.12.: A/B/D unter /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/ (Doku/projekt/kanten-messen/foto-tore.md, Zeile 08.12.)."""
import os, re, sys, json, time, hashlib, argparse

NAH_M = 3.0              # Region gilt als dieselbe Stelle (Mittelpunktabstand), Auftrag 08.12.
WACHS_FAKTOR = 1.5       # ANNAHME: Kantenlaenge >= x1,5 = gewachsen (NEU), <= /1,5 = geschrumpft (BESSER)
PAAR_M = 1.5             # Bauteilpaarung Stand <-> Lauf: Lage im Namen (u/z bzw. x/y) naeher als das
GUT = "vektor_fotomass"
KEIN_BAUTEIL = ("vorgang", "oberflaeche")
AMPELN = ("NEU", "GEERBT", "BESSER", "GLEICH", "UNVERGLEICHBAR")    # UNVERGLEICHBAR: 10.12.2026 S01, Messgeraet gewechselt


def _lade(p):
    try: return json.load(open(p)) if p else None
    except (OSError, ValueError): return None


def _abst(a, b): return sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)) ** 0.5


# ------------------------------------------------------------------ Regionen (Bestenliste)
def _regionen(J):
    rot = (J or {}).get("rot_global", (J or {}).get("rot")) or []        # S03: mit Zonen-Tor ist 'rot' das sperrende Urteil, die Ampel bleibt auf dem globalen
    return [dict(r, _rot=True) for r in rot] + [dict(r, _rot=False) for r in ((J or {}).get("unter_schwelle") or []) + ((J or {}).get("gedeckt") or [])]


def stand_referenz(J, stand):
    """Name der Bestenliste-Referenz, die der eingefrorene Stand ist (STL unter <stand>/); sonst die Referenz 'vorlauf' (so nennt kurzkette den Stand)."""
    st = os.path.realpath(stand) if stand else None
    for r in (J or {}).get("referenzen") or []:
        if st and str(r.get("stl", "")).startswith(st.rstrip("/") + "/"): return r.get("name")
    return next((r.get("name") for r in (J or {}).get("referenzen") or [] if r.get("name") == "vorlauf"), None)


def _zeile_r(r, ampel, grund, quelle="lauf"):
    return dict(kennung=r.get("kennung"), ampel=ampel, grund=grund, quelle=quelle, mitte=r.get("mitte"), kasten=r.get("kasten"), laenge_m=r.get("laenge_m"),
                referenzen=r.get("referenzen"), n_schlechter=r.get("n_schlechter"), n_besser=r.get("n_besser"), bild=r.get("bild"))


def orte(G, nah=None):
    """Regionen (Lauf und Vorlauf gemischt) -> Orte = Einzelverkettung ueber Mittelpunktabstand <= NAH_M. Reihenfolgeunabhaengig (Zusammenhangskomponenten)."""
    nah = NAH_M if nah is None else nah; n = len(G); lab = list(range(n))

    def wurzel(i):
        while lab[i] != i: lab[i] = lab[lab[i]]; i = lab[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            if G[i].get("mitte") and G[j].get("mitte") and _abst(G[i]["mitte"], G[j]["mitte"]) <= nah: lab[wurzel(i)] = wurzel(j)
    O = {}
    for i in range(n): O.setdefault(wurzel(i), []).append(G[i])
    return list(O.values())


MG_FELDER = (("lineal", "Lineal-Code"), ("pool_n", "Kamera-Pool"), ("kanten_beleg", "Kantenbeleg-Kameras"))


def messgeraet_paar(J, JV):
    """10.12.2026 S01 GEPAARTE MESSLATTE (Klasse messgeraet_wechsel, klassen-absicherung Klasse 5): Regionslaengen zweier Bestenliste-Laeufe sind Summen
    ueber die gemessenen Fotos - nur vergleichbar, wenn beide mit demselben Messgeraet gemessen wurden. Echt kurz_20261210_153506 -> 200352: STL bitgleich,
    Pool/Kamerasatz gewachsen, 6 Regionen 'neu schlechter' ohne Modellaenderung.
    -> (True | False | None, grund). False = gewechselt (Lineal-Code, Pool, Kantenbeleg-Zahl verschieden, oder bei GLEICHEM STL ein anderer Kamerasatz;
    alte Dateien ohne Kennung: Kamerazahl verschieden). None = nicht pruefbar (Kennung fehlt, Kamerazahl gleich/fehlt) - Vergleich wie bisher, laut markiert.
    Anderer Kamerasatz bei ANDEREM STL bleibt vergleichbar (die Sichtwahl haengt am Modell, kameras_gepaart), wird aber im Grund genannt."""
    if not J or not JV: return None, "kein Vorlauf"
    M, MV = J.get("messgeraet"), JV.get("messgeraet")
    if not (isinstance(M, dict) and isinstance(MV, dict)):
        k, kv = J.get("kameras"), JV.get("kameras")
        if k is not None and kv is not None and k != kv: return False, f"Kamerazahl {kv} -> {k} (Messgeraet-Kennung fehlt, alte Datei)"
        return None, "Messgeraet nicht pruefbar (Kennung fehlt in " + ("Lauf und Vorlauf" if not isinstance(M, dict) and not isinstance(MV, dict)
                                                                      else "Lauf" if not isinstance(M, dict) else "Vorlauf") + ")"
    ab = [f"{t} {MV.get(f)} -> {M.get(f)}" for f, t in MG_FELDER if M.get(f) != MV.get(f)]
    satz_gleich = M.get("kamerasatz_sha") == MV.get("kamerasatz_sha")
    stl_gleich = bool(M.get("neu_sha")) and M.get("neu_sha") == MV.get("neu_sha")
    if not satz_gleich and stl_gleich: ab.append(f"Kamerasatz {MV.get('n_kameras')} -> {M.get('n_kameras')} bei gleichem STL")
    if ab: return False, "; ".join(ab)
    return True, "" if satz_gleich else f"Kamerasatz {MV.get('n_kameras')} -> {M.get('n_kameras')} (anderes STL, Sichtwahl)"


def messgeraet_ursache(J, JV):
    """17.12.2026 P0-C: KLASSE eines Messgeraet-Wechsels (gemessen an 15 Kurzketten 16./17.12.) -> 'lineal' (Code von Finder/Fototor/Verdeckung anders:
    echter Wechsel, nur gepaart urteilbar) | 'kamerawahl_stl' (gleicher Code, anderes STL, Pool/Kantenbeleg anders: die Kurzketten-Stufe kamera_kanten_guete
    bewertet die Kameras gegen das STL DES LAUFS, z. B. 021934 -> 031419 Kantenbeleg 125 -> 126 bei 1351 gleichen Messprotokollen) | 'kamerasatz' (gleiches
    STL, anderer Satz/Pool: Eingabe oder Code der Kamerawahl) | None (gleich oder nicht pruefbar)."""
    gp, _ = messgeraet_paar(J, JV)
    if gp is not False: return None
    M, MV = J.get("messgeraet"), JV.get("messgeraet")
    if not (isinstance(M, dict) and isinstance(MV, dict)): return "kamerasatz"
    if M.get("lineal") != MV.get("lineal"): return "lineal"
    stl_gleich = bool(M.get("neu_sha")) and M.get("neu_sha") == MV.get("neu_sha")
    return "kamerasatz" if stl_gleich else "kamerawahl_stl"


RAUSCHBAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "abweichung_rauschen.json")


def rauschband_warnung(finder_liste, band_pfad=None):
    """17.12.2026 P0-C (Methoden-Review 08.12. D: WARNUNG statt dauerrotem Tor): Finder-Version der Arbeitsliste ohne Nullkontrolle (tools/abweichung_rauschen.json,
    finder_version) -> laute Zeile mit dem Befehl, sonst ''. Kein Rot: 23 Finder-Commits in 6 Tagen wuerden ein Tor dauerrot machen."""
    fv = (_lade(finder_liste) or {}).get("finder_version") if finder_liste and os.path.exists(finder_liste) else None
    if not fv: return ""
    rb = (_lade(band_pfad or RAUSCHBAND) or {})
    if rb.get("finder_version") == fv: return ""
    return (f"RAUSCHBAND FEHLT fuer Finder {fv} (Band gehoert zu {rb.get('finder_version')}, {rb.get('datum')}): Flecken-Summe ungepaart nicht urteilbar - "
            f"Nullkontrolle: tools/py tools/abweichung_rauschen.py messen --fotosatz <repo>/modelle/<ziel>/bestand/finder_fotosatz.json --tausch 0 --stl <STL> --aus DIR")


def _real(p): return os.path.realpath(str(p)) if p else None


def gepaart_regionen_urteil(J, JV):
    """17.12.2026 P0-C GEPAARTES STANDARDURTEIL: das Zonen-Tor der Bestenliste (bestenliste_tor --vorlauf_gepaart) misst das Vorlauf-STL IM SELBEN LAUF mit
    denselben Kameras und demselben Lineal - das ist die gepaarte Messung. Gehoert sie zum gewaehlten Vorlauf (zonen_tor.vorlauf_gepaart == JV['neu']) und ist
    aktiv, liefert sie die Ampeln: rot (schlechter als Vorlauf UND Bestenliste, in der Zone) -> NEU, geerbt -> GEERBT, besser_vorlauf -> BESSER.
    -> (zeilen | None, grund). None = kein gepaartes Urteil (dann bleibt UNVERGLEICHBAR)."""
    Z = (J or {}).get("zonen_tor")
    if not isinstance(Z, dict): return None, "kein Zonen-Tor (Lauf ohne --vorlauf_gepaart)"
    if not Z.get("aktiv"): return None, f"Zonen-Tor nicht aktiv ({str(Z.get('zeile') or '')[:100]})"
    if not JV or not JV.get("neu") or _real(Z.get("vorlauf_gepaart")) != _real(JV.get("neu")):
        return None, f"Zonen-Tor gepaart gegen {Z.get('vorlauf_gepaart')}, Vorlauf des Urteils {(JV or {}).get('neu')} - anderer Lauf"
    g = f"GEPAART (Zonen-Tor gegen {os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(str(Z['vorlauf_gepaart']))))))}, gleiche Kameras/Lineal)"
    out = [_zeile_r(r, "NEU", f"{g}: schlechter als Vorlauf UND Bestenliste in der Zone - {str(r.get('grund') or '')[:160]}", "gepaart") for r in Z.get("rot") or []]
    out += [_zeile_r(r, "GEERBT", f"{g}: {str(r.get('grund_geerbt') or 'gegen den gepaarten Vorlauf nicht schlechter')[:160]}", "gepaart") for r in Z.get("geerbt") or []]
    out += [_zeile_r(r, "BESSER", f"{g}: besser als der Vorlauf in der Zone ({r.get('n_besser')} Fotos besser / {r.get('n_schlechter')} schlechter)", "gepaart")
            for r in Z.get("besser_vorlauf") or []]
    return out, g


def regionen_urteil(J, JV, stand_ref):
    """J = bestenliste_tor.json des Laufs, JV = des Vorlaufs (oder None). -> Liste Zeilen, EINE je Ort mit roter Region (Lauf oder Vorlauf).
    10.12.2026 S01: Laengenvergleich Lauf/Vorlauf nur bei gepaartem Messgeraet (messgeraet_paar); gewechselt -> Ampel UNVERGLEICHBAR statt NEU/BESSER
    (GEERBT gegen den Stand bleibt: Lauf-intern gepaart). Nicht pruefbar -> Vergleich wie bisher, Grund nennt es.
    10.12.2026 M1b ORT-VEREINIGUNG: Regionen beider Laeufe (rot UND unter der Schwelle) werden gemeinsam zu Orten verkettet (Mitte <= NAH_M), je Ort Summe Lauf L
    gegen Summe Vorlauf Lv. Vorher: Lauf = EINE Region, Vorlauf = Summe aller <= NAH_M - dieselbe Kante zerfaellt je Gitter anders in Teilregionen, das
    Nullpaar (gleiche Masken, nur Gitterversatz, 073400, 72 Paare) bekam 639 BESSER und 12 NEU; jetzt 10/10 (Messung Doku foto-tore.md 10.12. M1b)."""
    out = []; RL = _regionen(J); RV = _regionen(JV) if JV else []
    lg = lambda x: float(x.get("laenge_m") or 0)
    gp, gp_grund = messgeraet_paar(J, JV) if JV else (None, "")
    if gp is False:                                                                  # 17.12.2026 P0-C: gepaartes Urteil vor 'nicht vergleichbar'
        GZ, _ = gepaart_regionen_urteil(J, JV)
        if GZ is not None: return GZ
    mw = f"Messgeraet gewechselt, nicht vergleichbar ({gp_grund})"
    G = [dict(x, _seite="L") for x in RL] + [dict(x, _seite="V") for x in RV]
    for o in sorted(orte(G), key=lambda o: -max(lg(x) for x in o)):
        lauf = [x for x in o if x["_seite"] == "L"]; vor = [x for x in o if x["_seite"] == "V"]
        rotL = sorted([x for x in lauf if x["_rot"]], key=lambda x: -lg(x)); rotV = sorted([x for x in vor if x["_rot"]], key=lambda x: -lg(x))
        L = sum(lg(x) for x in lauf); Lv = sum(lg(x) for x in vor)
        teile = f" (Ort {len(lauf)}/{len(vor)} Teilregionen Lauf/Vorlauf)" if len(lauf) > 1 or len(vor) > 1 else ""
        bez = (f"Vorlauf {Lv:.1f} m -> {L:.1f} m (<= {NAH_M:g} m: {', '.join(v['kennung'] for v in vor)[:120]})" if vor else "") + teile
        if gp is None and gp_grund and JV: bez += f" [{gp_grund}]"
        if rotL:
            r = rotL[0]
            if gp is not False and vor and Lv > 0 and L * WACHS_FAKTOR <= Lv:    # Gewinn gegen den Vorlauf zuerst (TOR131: bleibt gegen main rot, schrumpft aber)
                out.append(_zeile_r(r, "BESSER", f"geschrumpft x{L / Lv:.2f} (bleibt rot): {bez}")); continue
            if stand_ref and all(stand_ref not in (x.get("referenzen") or []) for x in rotL):
                out.append(_zeile_r(r, "GEERBT", f"Bestand gleich schlecht (nicht schlechter als der Stand '{stand_ref}', nur gegen {', '.join(r.get('referenzen') or [])})"
                                    + (f"; {bez}" if bez else ""))); continue
            if gp is False:
                out.append(_zeile_r(r, "UNVERGLEICHBAR", f"{mw}: " + (bez or "kein Vorlauf-Nachbar") + " - Rueckschritt nur gepaart pruefbar (Zonen-Tor/Nullpaar)")); continue
            if not vor:
                out.append(_zeile_r(r, "NEU", "schlechter als der Stand, kein Vorlauf-Nachbar <= %g m" % NAH_M + ("" if JV else " (kein Vorlauf)") + teile)); continue
            if Lv > 0 and L >= WACHS_FAKTOR * Lv: out.append(_zeile_r(r, "NEU", f"gewachsen x{L / Lv:.2f}: {bez}"))
            else: out.append(_zeile_r(r, "GEERBT", f"Vorlauf gleich ({bez})"))
        elif rotV:
            v = rotV[0]
            if gp is False: out.append(_zeile_r(v, "UNVERGLEICHBAR", f"{mw}: Vorlauf-Region {lg(v):.1f} m, Lauf {L:.1f} m", "vorlauf"))
            elif not lauf: out.append(_zeile_r(v, "BESSER", f"Vorlauf-Region ({lg(v):.1f} m) im Lauf verschwunden (keine Region <= {NAH_M:g} m)", "vorlauf"))
            elif L * WACHS_FAKTOR <= Lv:                                           # Hysterese: wirklich geschrumpft, nicht nur in Teile unter MELDE_M zerfallen
                out.append(_zeile_r(v, "BESSER", f"Vorlauf-Region {lg(v):.1f} m -> unter der Meldeschwelle (Ort {Lv:.1f} m -> {L:.1f} m)", "vorlauf"))
    return out


# ------------------------------------------------------------------ Bauteile (Bauweise je Bauteil-ID)
_FASS = re.compile(r"\b[fw]\d\d\b")
_Z = re.compile(r"\bz\s*(-?\d+(?:\.\d+)?)(?:\s*(?:\.\.|-)\s*(-?\d+(?:\.\d+)?))?")
_U = re.compile(r"\bu\s*([+-]?\d+(?:\.\d+)?)(?:\s*\.\.\s*([+-]?\d+(?:\.\d+)?))?")
_XY = re.compile(r"\bx\s*(-?\d+(?:\.\d+)?)\s+y\s*(-?\d+(?:\.\d+)?)")


def _mitte(m):
    if not m: return None
    a = float(m.group(1)); b = m.group(2)
    return round((a + float(b)) / 2, 2) if b is not None else a


def bauteil_schluessel(name):
    """Elementname -> (Bauart-Woerter, Fassaden, Lage). Bauart = Text vor ':', '(' und ',' ohne Zahlen/Fassadencodes/Einzelbuchstaben; Lage aus u/z/x/y."""
    n = str(name or ""); kopf = re.split(r"[:(,]", n, maxsplit=1)[0]
    w = [t.strip(".;") for t in kopf.split() if not re.search(r"\d", t) and len(t.strip(".;")) > 1]
    fass = ",".join(sorted(set(_FASS.findall(n))))
    xy = _XY.search(n)
    lage = dict(z=_mitte(_Z.search(n)), u=_mitte(_U.search(n)), x=float(xy.group(1)) if xy else None, y=float(xy.group(2)) if xy else None)
    return " ".join(w), fass, lage


def _lage_abst(a, b):
    d = [(a[k] - b[k]) for k in ("u", "z", "x", "y") if a.get(k) is not None and b.get(k) is not None]
    return (sum(x * x for x in d) ** 0.5) if d else None


def _ort(fass, lage):
    t = [fass] if fass else []
    if lage.get("x") is not None: t.append(f"x {lage['x']:.2f} y {lage['y']:.2f}")
    if lage.get("u") is not None: t.append(f"u {lage['u']:+.2f}")
    if lage.get("z") is not None: t.append(f"z {lage['z']:.2f}")
    return " ".join(t) or "ohne Lage im Namen"


def _teile(E):
    out = []
    for e in E or []:
        if e.get("klasse") in KEIN_BAUTEIL: continue
        typ, fass, lage = bauteil_schluessel(e.get("name")); out.append(dict(e=e, typ=typ, fass=fass, lage=lage, gruppe=(typ, fass)))
    return out


def _paaren(S, N):
    """Stand-Teile S <-> Teile N (Lauf oder Vorlauf) je Bauteil-ID. -> (paar {i_S: teil_N}, frei [ungepaarte N])."""
    frei = list(N); paar = {}
    for grenze in (PAAR_M, NAH_M):        # Stufe 1 eng, Stufe 2 fuer neu vermessene Ausdehnung (Ortsteine z-Mitte 27,4 -> 28,9) bis NAH_M
        for i, s in enumerate(S):
            if i in paar: continue
            kand = [n for n in frei if n["gruppe"] == s["gruppe"]]
            mit_d = [(d, n) for n in kand for d in [_lage_abst(s["lage"], n["lage"])] if d is not None and d <= grenze]
            n = min(mit_d, key=lambda t: t[0])[1] if mit_d else next((n for n in kand if _lage_abst(s["lage"], n["lage"]) is None), None)
            if n: frei.remove(n); paar[i] = n
    return paar, frei


def bauteile_urteil(ES, EN, EV=None):
    """ES/EN/EV = Elementlisten (bauweise_bilanz 'elemente') Stand/Lauf/Vorlauf (EV None = Vorlauf-Bauweise unbekannt). -> dict(nenner, zeilen, zaehl, dazu).
    Mit Vorlauf (08.12., Fall 172348 'Band f00 z11.6' NEU, obwohl schon im Vorlauf 162452 weg): ein Rueckschritt gegen den Stand (Vektor weg bzw. Vektor -> nicht
    Vektor) ist nur NEU, wenn der Vorlauf das Bauteil (gleiche Bauteil-ID) noch als Vektor hatte; war es dort schon weg/nicht Vektor -> GEERBT.
    Bauteile nur im Lauf (Stand hat sie nicht) -> BESSER, wenn Vektor (Nenner bleibt der Stand); sonst nur 'dazu'."""
    S, N = _teile(ES), _teile(EN); zeilen = []; ids = {}
    paar, frei = _paaren(S, N)
    pv, freiv = _paaren(S, _teile(EV)) if EV is not None else ({}, [])
    for i, s in enumerate(S):
        n = paar.get(i)
        bid = f"{s['typ']} {s['fass']}".strip() + (f" z{s['lage']['z']:.1f}" if s["lage"].get("z") is not None else "")
        ids[bid] = ids.get(bid, 0) + 1; bid += f" #{ids[bid]}" if ids[bid] > 1 else ""
        ks = s["e"].get("klasse"); kn = n["e"].get("klasse") if n else None
        kv = pv[i]["e"].get("klasse") if i in pv else ("weg" if EV is not None else None)
        if n is None: amp, g = ("NEU", f"Bauteil weg (Stand {ks})") if ks == GUT else ("GEERBT", f"weg, war schon nicht Vektor ({ks})")
        elif ks == GUT and kn == GUT: amp, g = "GLEICH", "Vektor gehalten"
        elif kn == GUT: amp, g = "BESSER", f"{ks} -> {kn}"
        elif ks == GUT: amp, g = "NEU", f"{ks} -> {kn}"
        else: amp, g = "GEERBT", f"{ks} -> {kn} (schon im Stand nicht Vektor)"
        if amp == "NEU" and EV is not None and kv != GUT:
            amp, g = "GEERBT", f"{g}; schon im Vorlauf {'weg' if kv == 'weg' else kv}"
        elif amp == "NEU" and EV is not None: g += f" (Vorlauf noch {kv})"
        zeilen.append(dict(id=bid, ampel=amp, grund=g, ort=_ort(s["fass"], s["lage"]), stand=str(s["e"].get("name"))[:110], lauf=str(n["e"].get("name"))[:110] if n else None,
                           klasse_stand=ks, klasse_lauf=kn, klasse_vorlauf=kv))
    vg = sum(z["klasse_lauf"] == GUT for z in zeilen)
    dazu = [dict(id=f"{n['typ']} {n['fass']}".strip(), ort=_ort(n["fass"], n["lage"]), klasse=n["e"].get("klasse"), lauf=str(n["e"].get("name"))[:110]) for n in frei]
    for n in frei:                                           # Stand hat es nicht, Lauf hat es als Vektor -> BESSER (nicht im Nenner)
        if n["e"].get("klasse") != GUT: continue
        dv = EV is not None and any(v["gruppe"] == n["gruppe"] and (_lage_abst(v["lage"], n["lage"]) or 0) <= NAH_M and v["e"].get("klasse") == GUT for v in freiv)
        zeilen.append(dict(id=f"{n['typ']} {n['fass']}".strip() + (f" z{n['lage']['z']:.1f}" if n["lage"].get("z") is not None else ""), ampel="BESSER", dazu=True,
                           grund="Stand hat es nicht, Lauf als Vektor" + ("; schon im Vorlauf" if dv else ""), ort=_ort(n["fass"], n["lage"]), stand=None,
                           lauf=str(n["e"].get("name"))[:110], klasse_stand=None, klasse_lauf=n["e"].get("klasse"), klasse_vorlauf=None))
    zaehl = {a: sum(z["ampel"] == a for z in zeilen) for a in AMPELN if a != "UNVERGLEICHBAR"}      # Bauteile: Stand gegen Lauf, kein Messgeraet
    return dict(nenner=len(S), nenner_quelle="stand", zeilen=zeilen, zaehl=zaehl, dazu=len(dazu), dazu_liste=dazu, vorlauf_bauweise=EV is not None,
                vektor_stand=sum(s["e"].get("klasse") == GUT for s in S), vektor_lauf_gepaart=vg)


# ------------------------------------------------------------------ Bestand-Tor
def _rk(t): return re.split(r"\s*\(|\s+\d", str(t), maxsplit=1)[0]


def bestand_urteil(EB, EBV):
    out = []; alt = {_rk(t) for t in ((EBV or {}).get("rueckschritt") or [])}
    for t in (EB or {}).get("rueckschritt") or []:
        out.append(dict(ampel="GEERBT" if _rk(t) in alt else "NEU", text=t, grund="schon im Vorlauf" if _rk(t) in alt else "Bestand-Tor Rueckschritt"))
    for z, u in sorted(((EB or {}).get("zonen") or {}).items()):
        a = {"besser": "BESSER", "gleich": "GLEICH"}.get(str(u).lower())
        if a: out.append(dict(ampel=a, text=f"Zone {z}: {u}", grund="Bestand-Tor je Zone (gepaart)"))
    return out


# ------------------------------------------------------------------ Finder-Arbeitsliste
def stl_sha(p): return hashlib.sha1(open(p, "rb").read()).hexdigest()[:16]


def finder_urteil(fl, stl, top=30):
    """-> (info, rot). Liste fehlt -> Hinweis; stl_sha1 != STL des Laufs -> ROT 'veraltete Fleckenliste'."""
    if not fl or not os.path.exists(fl): return dict(zeile=f"FINDER-LISTE fehlt ({fl}) - keine Arbeitsliste", arbeitsliste=[]), []
    J = _lade(fl) or {}
    if not (stl and os.path.exists(stl)): return dict(zeile=f"FINDER-LISTE {fl}: STL des Laufs fehlt ({stl})", arbeitsliste=[]), [f"veraltete Fleckenliste: STL des Laufs fehlt ({stl}), stl_sha1 {J.get('stl_sha1')} unpruefbar"]
    s = stl_sha(stl)
    if str(J.get("stl_sha1") or "")[:16] != s:
        return dict(zeile=f"FINDER-LISTE VERALTET: stl_sha1 {J.get('stl_sha1')} != STL des Laufs {s} ({fl})", arbeitsliste=[], stl_sha1=s), \
            [f"veraltete Fleckenliste: {fl} stl_sha1 {J.get('stl_sha1')} != {s} ({stl})"]
    B = sorted([b for b in J.get("befunde") or [] if b.get("art") != "ungeprueft" and float(b.get("schwere") or 0) > 0], key=lambda b: -float(b.get("schwere") or 0))
    al = [dict(rang=i + 1, id=b.get("id"), art=b.get("art"), seite=b.get("seite"), mitte=b.get("mitte"), schwere=b.get("schwere"), n_fotos=b.get("n_fotos"),
               n_sichtbar=b.get("n_sichtbar"), flaeche_m2=b.get("flaeche_m2"), bauteil=b.get("bauteil"), bild=b.get("bild")) for i, b in enumerate(B[:top])]
    return dict(zeile=f"FINDER-ARBEITSLISTE: {len(B)} Flecken, Summe Schwere {sum(float(b.get('schwere') or 0) for b in B):.2f}, Top {len(al)} (Fotosatz "
                f"{J.get('fotosatz_sha1') or '?'}, STL {s})", arbeitsliste=al, n=len(B), summe=round(sum(float(b.get("schwere") or 0) for b in B), 3),
                stl_sha1=s, fotosatz_sha1=J.get("fotosatz_sha1"), json=fl), []


# ------------------------------------------------------------------ Teilstand (10.12.2026 KET168)
# KLASSE: ein ABGEBROCHENER Kurzlauf (Kette rc 3, z. B. 'PLATZ ZU KNAPP ... Kette haelt an' vor bauen_mit_bauplan) liefert das STL einer FRUEHEREN Baustufe;
# Bestenliste/Finder/Urteil bewerteten es wie ein fertiges Modell und schrieben die fehlenden Bauteile (Vordach, Nischenfenster, Tor-Spitzbogen) der
# Code-Aenderung zu (kurz_20261209_232105: 10 Regionen 'neu schlechter', 3733 m Kante, Fix fassade_ortho faelschlich als Ursache). Ebenso sind zwei Laeufe mit
# verschiedenen FERTIGEN Baustufen nicht vergleichbar. Quelle: <lauf>/daten/gesamtkette_bericht.json, Schritte nach dem letzten LAUF_START (dieser Lauf).
def teilstand(lauf_oder_bericht):
    """-> dict(bau_fertig, bau_gescheitert, abbruch (dict stufe/fehler | None), quelle) oder None (kein Bericht).
    Abbruch = erster Schritt dieses Laufs mit rc 3, ok False und Fehlertext (so schreibt gesamtkette den Kettenhalt; gewoehnliche Stufen-rc 3 ohne Fehlertext zaehlen nicht)."""
    p = lauf_oder_bericht if str(lauf_oder_bericht).endswith(".json") else os.path.join(str(lauf_oder_bericht), "daten", "gesamtkette_bericht.json")
    S = ((_lade(p) or {}).get("schritte")) if p and os.path.exists(p) else None
    if not isinstance(S, list): return None
    i0 = max([i for i, s in enumerate(S) if isinstance(s, dict) and s.get("stufe") == "LAUF_START"] or [0])
    T = [s for s in S[i0:] if isinstance(s, dict)]
    bau = [s for s in T if re.match(r"^bauen(_|$)", str(s.get("stufe") or ""))]
    ab = next((s for s in T if str(s.get("rc")) == "3" and s.get("ok") is False and s.get("fehler")), None)
    return dict(bau_fertig=[s["stufe"] for s in bau if s.get("ok") is True], bau_gescheitert=[s["stufe"] for s in bau if s.get("ok") is not True],
                abbruch=dict(stufe=ab.get("stufe"), fehler=str(ab.get("fehler"))[:200]) if ab else None, quelle=p)


def vergleichbarkeit(TS, TSV):
    """-> (vergleichbar True|False|None, grund). TS = teilstand(Lauf), TSV = teilstand(Vorlauf). None = kein Kettenbericht des Laufs: NICHT PRUEFBAR (laut in der
    Zeile, kein Rot - synthetische/alte Laeufe ohne daten/); False = Teilstand oder ungleiche fertige Baustufen (Rot)."""
    if TS is None: return None, "Kettenbericht des Laufs fehlt - Baustufen nicht pruefbar"
    if TS["abbruch"]: return False, (f"TEILSTAND: Kette brach ab bei {TS['abbruch']['stufe']} ({TS['abbruch']['fehler']}), fertige Baustufen {TS['bau_fertig']} - "
                                     f"STL ist ein unfertiges Modell, Rueckschritte NICHT dem Code zuschreiben, Lauf wiederholen")
    if TSV is not None and TSV["bau_fertig"] != TS["bau_fertig"]:
        return False, f"Baustufen ungleich: Lauf {TS['bau_fertig']} != Vorlauf {TSV['bau_fertig']}" + (f" (Vorlauf brach ab bei {TSV['abbruch']['stufe']})" if TSV["abbruch"] else "")
    return True, ""


# ------------------------------------------------------------------ Gesamt
def ist_vorfahr(a, b, repo=None):
    """Commit a Vorfahr von (oder gleich) Commit b? -> True/False, None = nicht pruefbar (kein git, Commit unbekannt). git merge-base --is-ancestor im Repo
    dieses Werkzeugs (Worktrees teilen die Objekte; die Laufkopie <lauf>/repo hat kein .git)."""
    if not a or not b: return None
    if str(a) == str(b): return True
    import subprocess
    try: r = subprocess.run(["git", "-C", repo or os.path.dirname(os.path.abspath(__file__)), "merge-base", "--is-ancestor", str(a), str(b)],
                            capture_output=True, timeout=30).returncode
    except Exception: return None
    return True if r == 0 else False if r == 1 else None


def vorlauf_waehlen(lauf, stand, ahnen=None, commit=None):
    """10.12.2026 M1/KET169 VORLAUF NACH ABSTAMMUNG: juengster fruehrerer Kurzlauf auf demselben Stand (mit Bestenliste), dessen Commit ein VORFAHR (oder gleich)
    des Commits dieses Laufs ist. Vorher: zeitlich letzter Lauf, auch von einem fremden/verworfenen Zweig -> dasselbe STL bekam je nach Laufreihenfolge ein
    anderes NEU/GEERBT (gemessen 0-4 Regionen, 0-221 m Kante je Lauf; int1210h gegen verworfenen int1210g 1 Region 18 m NEU, gegen Vorfahr int1210f 0).
    ahnen(a, b) -> True/False/None (Standard ist_vorfahr). Nicht pruefbar -> Kandidat zaehlt nicht (kein stiller Rueckfall auf die Uhrzeit).
    -> (pfad oder None, grund). Test tools/test_vorlauf_abstammung.py."""
    ahnen = ahnen or ist_vorfahr
    basis = os.path.dirname(os.path.abspath(lauf)); me = os.path.basename(os.path.abspath(lauf))
    c = commit or (_lade(os.path.join(lauf, "kurzkette_ergebnis.json")) or {}).get("commit")   # commit: S03 Zonen-Tor (Ergebnis noch nicht geschrieben)
    fremd, offen = [], []
    for n in sorted(os.listdir(basis) if os.path.isdir(basis) else [], reverse=True):
        if not n.startswith("kurz_") or n >= me: continue
        d = os.path.join(basis, n)
        if not os.path.exists(os.path.join(d, "bestenliste", "bestenliste_tor.json")): continue
        E = _lade(os.path.join(d, "kurzkette_ergebnis.json")) or {}
        if stand and E.get("stand") and os.path.realpath(E["stand"]) != os.path.realpath(stand): continue
        v = ahnen(E.get("commit"), c) if c else None
        if v is True:
            return d, (f"Vorfahr {n} (Commit {str(E.get('commit'))[:9]} -> {str(c)[:9]})"
                       + (f"; uebersprungen fremde Zweige {', '.join(fremd[:4])}" if fremd else "") + (f"; Abstammung nicht pruefbar {', '.join(offen[:4])}" if offen else ""))
        (fremd if v is False else offen).append(n)
    if not c: return None, "Commit dieses Laufs fehlt - Abstammung nicht pruefbar, kein Vorlauf (NEU gilt gegen den Stand)"
    return None, ("kein Vorfahr-Lauf auf diesem Stand (NEU gilt gegen den Stand)" + (f"; fremde Zweige {', '.join(fremd[:4])}" if fremd else "")
                  + (f"; Abstammung nicht pruefbar: {', '.join(offen[:4])}" if offen else ""))


def vorlauf_finden(lauf, stand, ahnen=None):
    return vorlauf_waehlen(lauf, stand, ahnen)[0]


def urteil(lauf, vorlauf="auto", ergebnis=None, bestenliste=None, bauweise=None, bauweise_stand=None, finder=None, stl=None, top=30, bauweise_vorlauf=None, ahnen=None):
    E = _lade(ergebnis or os.path.join(lauf, "kurzkette_ergebnis.json")) or {}
    ziel = E.get("ziel") or ""; stand = E.get("stand")
    J = _lade(bestenliste or os.path.join(lauf, "bestenliste", "bestenliste_tor.json"))
    vl_grund = "von Hand"
    if vorlauf == "auto": vorlauf, vl_grund = vorlauf_waehlen(lauf, stand, ahnen)          # 10.12.2026 M1/KET169: nach Abstammung, nicht Uhrzeit
    JV = EV = None
    if vorlauf and vorlauf != "keiner":
        if os.path.isdir(vorlauf): JV = _lade(os.path.join(vorlauf, "bestenliste", "bestenliste_tor.json")); EV = _lade(os.path.join(vorlauf, "kurzkette_ergebnis.json"))
        else: JV = _lade(vorlauf)
    st_ref = stand_referenz(J, stand)
    MG = messgeraet_paar(J, JV) if (J and JV) else (None, "kein Vorlauf")          # 10.12.2026 S01: gepaarte Messlatte
    R = regionen_urteil(J, JV, st_ref) if J else []
    MU = messgeraet_ursache(J, JV) if (J and JV) else None                          # 17.12.2026 P0-C: Klasse des Wechsels benennen
    GZ_g = gepaart_regionen_urteil(J, JV)[1] if (J and JV and MG[0] is False) else ""
    gepaart_n = sum(r.get("quelle") == "gepaart" for r in R)
    a_dir = os.path.join(lauf, "repo", "modelle", ziel, "audit")
    BS = _lade(bauweise_stand or os.path.join(lauf, "bauweise_stand.json")); BN = _lade(bauweise or os.path.join(a_dir, "bauweise_bilanz.json"))
    bvq = bauweise_vorlauf or (os.path.join(vorlauf, "repo", "modelle", (EV or {}).get("ziel") or ziel, "audit", "bauweise_bilanz.json")
                               if vorlauf and vorlauf != "keiner" and os.path.isdir(vorlauf) else None)
    BV = _lade(bvq)
    BT = bauteile_urteil(BS.get("elemente"), BN.get("elemente"), BV.get("elemente") if BV else None) if (BS and BN) else dict(nenner=None, nenner_quelle=None, zeilen=[], zaehl={a: 0 for a in AMPELN}, dazu=0,
                                                                                         fehlt=f"Bauweise je Element fehlt (Stand {'da' if BS else 'fehlt'}, Lauf {'da' if BN else 'fehlt'})")
    BT["vorlauf_quelle"] = bvq if BV else None
    if not BV and BT.get("zeilen") is not None: BT["vorlauf_hinweis"] = f"Vorlauf-Bauweise fehlt ({bvq}) - Bauteile nur gegen den Stand (NEU kann geerbt sein)"
    BE = bestand_urteil(E.get("bestand"), (EV or {}).get("bestand"))
    stl = stl or (J or {}).get("neu") or os.path.join(lauf, "repo", "modelle", "stl", f"{ziel}_1-87.stl")
    FI, rot = finder_urteil(finder or os.path.join(a_dir, "abweichungen_liste.json"), stl, top)
    RB_w = rauschband_warnung(finder or os.path.join(a_dir, "abweichungen_liste.json"))
    zaehl = {a: sum(r["ampel"] == a for r in R) + BT["zaehl"].get(a, 0) + sum(b["ampel"] == a for b in BE) for a in AMPELN}
    zr = {a: sum(r["ampel"] == a for r in R) for a in AMPELN}; zb = {a: sum(b["ampel"] == a for b in BE) for a in AMPELN}
    TS = teilstand(lauf); TSV = teilstand(vorlauf) if (JV and vorlauf and os.path.isdir(str(vorlauf))) else None      # 10.12.2026 KET168
    vgl, vgl_g = vergleichbarkeit(TS, TSV)
    if vgl is False: rot = list(rot) + [f"NICHT VERGLEICHBAR: {vgl_g}"]
    zeile = (f"URTEIL {os.path.basename(os.path.abspath(lauf))}" + {True: "", False: f" NICHT VERGLEICHBAR ({vgl_g[:160]})", None: f" ({vgl_g})"}[vgl]
             + f": neu schlechter {zaehl['NEU']}, geerbt {zaehl['GEERBT']}, besser {zaehl['BESSER']} (gleich {zaehl['GLEICH']})"
             + ((f" - MESSGERAET GEWECHSELT [{MU}] ({MG[1][:160]}): " + (f"GEPAART GEURTEILT ({GZ_g[:140]})" if gepaart_n else
                 f"{zr['UNVERGLEICHBAR']} Regionen nicht vergleichbar (kein Rueckschritt-Urteil gegen den Vorlauf; {GZ_g[:140]})")) if MG[0] is False else "")
             + (f" - {RB_w}" if RB_w else "")
             + f" - Regionen {zr['NEU']}/{zr['GEERBT']}/{zr['BESSER']} (Kante neu {sum(float(r.get('laenge_m') or 0) for r in R if r['ampel'] == 'NEU'):.0f} m; Vorlauf {os.path.basename(str(vorlauf)) if JV else 'keiner'} [{vl_grund[:160]}], Stand-Referenz {st_ref})"
             f", Bauteile Nenner {BT['nenner']} fest: {BT['zaehl'].get('NEU', 0)}/{BT['zaehl'].get('GEERBT', 0)}/{BT['zaehl'].get('BESSER', 0)} gleich {BT['zaehl'].get('GLEICH', 0)} dazu {BT['dazu']}"
             f", Bestand-Tor {zb['NEU']}/{zb['GEERBT']}/{zb['BESSER']}" + (" | ROT: " + "; ".join(rot) if rot else ""))
    return dict(werkzeug="tools/kette_urteil.py", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), lauf=os.path.abspath(lauf), vorlauf=vorlauf if JV else None, vorlauf_grund=vl_grund, stand=stand,
                stand_referenz=st_ref, commit=E.get("commit"), regeln=dict(NAH_M=NAH_M, WACHS_FAKTOR=WACHS_FAKTOR, PAAR_M=PAAR_M), zaehl=zaehl, zeile=zeile, rot=rot,
                vergleichbar=vgl, vergleichbar_grund=vgl_g, messgeraet_gepaart=MG[0], messgeraet_grund=MG[1], teilstand=TS, teilstand_vorlauf=TSV,
                messgeraet_ursache=MU, regionen_gepaart_geurteilt=gepaart_n, rauschband_warnung=RB_w,
                regionen=R, bauteile=BT, bestand=BE, finder=FI, bauweise_absolut=E.get("bauweise") and {k: E["bauweise"].get(k) for k in ("stand", "N_stand", "neu", "N_neu")})


def markdown(U):
    L = [f"# Urteil {os.path.basename(U['lauf'])}", "", U["zeile"], "", f"Stand {U['stand']}, Commit {U.get('commit')}, Vorlauf {U.get('vorlauf')}, "
         f"Regeln {U['regeln']}. Bauweise absolut (nur Info): {U.get('bauweise_absolut')}", ""]
    for a in ("NEU", "BESSER", "UNVERGLEICHBAR", "GEERBT"):
        rr = [r for r in U["regionen"] if r["ampel"] == a]
        if rr:
            L.append(f"## Regionen {a} ({len(rr)})")
            L += [f"- {r['kennung']} ({r['quelle']}): Ort {r['mitte']}, {r['laenge_m']} m Kante, {r.get('n_schlechter')}/{r.get('n_besser')} Fotos schlechter/besser - {r['grund']}"
                  for r in sorted(rr, key=lambda r: -float(r.get("laenge_m") or 0))]; L.append("")
    B = U["bauteile"]
    L.append(f"## Bauteile (Nenner fest = Stand {B.get('nenner')}): {B.get('zaehl')}, dazu {B.get('dazu')}" + (f" - {B['fehlt']}" if B.get("fehlt") else ""))
    L += [f"- {z['ampel']} {z['id']} ({z['ort']}): {z['grund']}" for z in B["zeilen"] if z["ampel"] != "GLEICH"]
    L += [f"- dazu {d['id']} ({d['ort']}, {d['klasse']}): {d['lauf']}" for d in B.get("dazu_liste") or [] if d.get("klasse") != GUT]
    if B.get("vorlauf_hinweis"): L.append(f"- HINWEIS {B['vorlauf_hinweis']}")
    L.append("")
    if U["bestand"]: L.append("## Bestand-Tor"); L += [f"- {b['ampel']} {b['text']}" for b in U["bestand"] if b["ampel"] != "GLEICH"]; L.append("")
    F = U["finder"]; L.append("## Finder-Arbeitsliste (kein Rueckschritt-Kriterium)"); L.append(F["zeile"])
    L += [f"- {f['rang']}. #{f['id']} {f['art']} {f.get('seite')} Ort {f.get('mitte')} S {f.get('schwere')} ({f.get('n_fotos')}/{f.get('n_sichtbar')} Fotos) {f.get('bauteil') or ''}"
          for f in F.get("arbeitsliste") or []]
    return "\n".join(L) + "\n"


def schreiben(U, aus):
    os.makedirs(aus, exist_ok=True)
    json.dump(U, open(os.path.join(aus, "urteil.json"), "w"), indent=1, ensure_ascii=False)
    open(os.path.join(aus, "urteil.md"), "w").write(markdown(U))
    return os.path.join(aus, "urteil.json")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("lauf"); ap.add_argument("--vorlauf", default="auto"); ap.add_argument("--ergebnis"); ap.add_argument("--bestenliste")
    ap.add_argument("--bauweise"); ap.add_argument("--bauweise_stand"); ap.add_argument("--bauweise_vorlauf"); ap.add_argument("--finder"); ap.add_argument("--stl"); ap.add_argument("--aus")
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args(argv)
    U = urteil(a.lauf, a.vorlauf, a.ergebnis, a.bestenliste, a.bauweise, a.bauweise_stand, a.finder, a.stl, a.top, a.bauweise_vorlauf)
    if not U["regionen"] and not U["bauteile"]["zeilen"] and not U["bestand"]:
        print(f"KETTE-URTEIL KEIN URTEIL: weder Bestenliste noch Bauweise noch Bestand-Tor unter {a.lauf}"); return 2
    p = schreiben(U, a.aus or a.lauf)
    print(U["zeile"]); print(f"  -> {p} + urteil.md")
    return 5 if U["rot"] else 0


if __name__ == "__main__":
    sys.exit(main())
