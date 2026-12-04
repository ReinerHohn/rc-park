#!/usr/bin/env python3
"""rueckprojektion.py - DIE EINE FOTO-RUECKPROJEKTION je Bauteil: reine Urteilslogik (ohne GPU) ueber den teil_fotoform-Bericht (29.11.2026).
Anlass: Tore-Audit Doku/projekt/pipeline/tore_audit_2026-11-29.md - dieselbe Rueckprojektion existierte 5-6x unter anderen Namen (endmodell_tor, bestand_tor-F1,
konvergenz, foto_tor_bezug, vorbau_fototor, ...), keine streng, keine mit Richtung; Nutzer 29.11. 20:10 "alle Kanten im 3D-Modell uebers echte Foto legen, gucken,
ob es passt - generell gueltige Regel, kein Spezialtor"; 21:45 "Methode verbessern, nicht Einzelfixes".
Verwandt: tools/teil_fotoform.py (MESSUNG je Teil und Foto: praez/recall, groesse, blick), tools/kante_signiert.py (Richtung zu klein/zu gross),
tools/endmodell_tor.py + tools/bestand_tor.py + tools/versuche/dreiervergleich_1128/dreiervergleich.py + tools/abdeckung_bauteile.py (rufen nur diese Logik),
tools/merge_sperre.sh (sperrt nur auf 'verschlechtert' = gepaart). Vorlaeufer: bestand_tor.urteil (gepaarte F1, Nullkontrolle) - Rechnung hierher verlegt.

JE FOTO UND BAUTEIL zwei Werte (aus derselben Messung):  fehlt = 1 - recall (Fotokante ohne Modellkante),  erfunden = 1 - praez (Modellkante ohne Fotokante).
GUTE FOTOS: Stoermaske (teil_fotoform schliesst verdeckte Teil-Foto-Paare schon aus), Rang nah (px_je_m) + scharf (Laplace-Varianz) -> obere Haelfte, mind. MIN_FOTOS;
  mindestens MIN_RICHTUNGEN verschiedene Blickrichtungen (Azimut-Abstand >= RICHTUNG_GRAD, Feld 'blick' von teil_fotoform), sonst 'kein Urteil'.
  Alter Bericht ohne 'blick': Richtungen unbekannt (Feld richtungen=None, Hinweis), nicht gezaehlt.
TOLERANZ aus der Foto-Streuung: K x 1,4826 x MAD / sqrt(n) der Werte ueber die guten Fotos (kein fester Wert).
URTEIL je Bauteil (bauteil()):  'erfunden' = Median erfunden - Toleranz > 1 - PRAEZ_SOLL (Sollwert vorbau_fototor praez_min 0,5);
  'fehlt' / 'erfunden' auch, wenn der Wert unter allen Bauteilen DESSELBEN Modells ein Ausreisser ist (Median + K_AUSREISSER x 1,4826 x MAD, ausreisser());
  grobes 'fehlt' nur, wo das Modell Grobkanten erzeugen kann (grob_faehigkeit, GROB_FEIN_MIN), an flachem Relief urteilt die Feinmessung (03.12.2026);
  'zu klein' / 'zu gross' aus kante_signiert (gleiche Fotos). 'kein Urteil' bei < MIN_FOTOS guten Fotos oder < MIN_RICHTUNGEN Richtungen.
GEPAART (gepaart()): zwei Modelle/Varianten/Bestand auf GLEICHEM Fotosatz (Schnitt), je Foto d = neu - alt (F1, fehlt, erfunden), Mittel + SE;
  Nullkontrolle = Streuung des alten Werts / sqrt(n) x K (wie bisher bestand_tor). 'schlechter' nur, wenn d_F1 < -max(K x SE, Nullrauschen).
  -> EINZIGE Grundlage fuer Variantenwahl (wahl()) und Merge-Sperre.
"""
import math, os
import numpy as np
import messwert as MW   # 04.12.2026: EINE Endlich-Pruefung (None/NaN/inf = NICHT GEMESSEN), Klasse NaN

MIN_FOTOS = 3           # wie bestand_tor/endmodell_tor min_fotos: unter 3 Fotos keine Streuung, kein Urteil
MIN_RICHTUNGEN = 3      # Nutzer 21:45 "mind. 3 Richtungen": Formfamilie aus >= 3 Fotos verschiedener Richtung (CLAUDE.md Kernmethode)
RICHTUNG_GRAD = 20.0    # ANNAHME: zwei Blicke mit < 20 Grad Azimut-Abstand sehen dieselbe Seite der Kante (gleiche Silhouette) -> eine Richtung
K = 2.0                 # ~2 Sigma, wie bestand_tor k und kante_signiert K_SE
PRAEZ_SOLL = 0.5        # Sollwert tools/vorbau_fototor.py praez_min 0,5: mehr als die Haelfte der gebauten Kanten liegt auf Fotokanten
DRUCK_MIN_M = 0.0008 * 87   # Druck-Mindestmass 0,8 mm in H0 (1:87) = 0,0696 m am Bau (CLAUDE.md "druckbar, Mindestmass 0,8 mm"): kleinere Groessenabweichung ist im Modell nicht baubar
MIN_ZONEN_NULL = 5      # ANNAHME: Nullniveau eines Fotos erst aus >= 5 Zonen (Median robust gegen 2 echte Formfehler im selben Foto)
import os as _os
FORM_BEFUND = _os.environ.get("RCPARK_FORM_BEFUND") == "1"   # 30.11.: Form je Kantenstueck im Pruefsatz nicht trennscharf -> nur Hinweis (Schalter fuer Versuche)
LOCH_BEFUND = _os.environ.get("RCPARK_LOCH_BEFUND") == "1"   # 30.11.: Loch-Anteil im Pruefsatz nicht trennscharf -> nur Hinweis
K_AUSREISSER = 2.0      # Ausreisser unter den Bauteilen desselben Modells: Median + 2 x 1,4826 x MAD (wie abdeckung_bauteile K_GELB, Schwelle aus den Daten)


KAMERA_MAX_M = DRUCK_MIN_M   # 03.12.2026: Lagefehler der Kamera am Teil (teil_fotoform 'kamera_m' = Anker-/Reprojektions-RMS x Meter je Pixel) darueber -> Foto zaehlt nicht
# 03.12.2026 GROBKANTEN-FAEHIGKEIT (Kombi-Pod: V3-Uhr 'fehlt', Doku kanten-messen/schleife-synthetik-realitaet.md "Uhr fehlt am richtigen Modell"):
# Die grobe Modellkantenkarte (foto_diff.normalenkanten: Knick > 25 Grad ueber 2 Arbeitspixel oder Tiefensprung > 0,25 m) zeichnet flaches Relief
# (Ziffern, Zeiger, Ortsteine, Gesimsprofil wenige cm) NICHT - auch am richtigen Modell ist dort recall grob ~0 ('fehlt' 0,75-0,94 an V3).
# Grobes 'fehlt' ist nur ein Urteil, wo das Modell eine messbare Grobkante erzeugen kann: Median ueber die guten Fotos von mk_px / mkf_px
# (Grob- zu Feinkantenpixel des MODELLS in derselben Zone) >= GROB_FEIN_MIN. Sonst urteilt die Feinmessung (1 - recall_f, Ausreisser unter den
# Feinwerten aller Zonen) oder 'kein Urteil' mit Grund. Gemessen (r12/Kombi, V3 + 1129a): 3D-Zonen 1,9-9,7, flaches Relief 0,08-0,95.
GROB_FEIN_MIN = 1.0


def kamera_zu_ungenau(v):
    """03.12.2026 (Befund Einpflanz-Test Martinstor, Doku kanten-messen/schleife-synthetik-realitaet.md): Hand-Kameras K-030..061 mit Anker-RMS 4-146 px =
    0,4-2,5 m am Turm (Bild: Modell ragt 0,5-1,2 m in den Himmel) - eine Einpflanzung von 0,10/0,30 m ist so nicht messbar, gemeldet wurde 'kante fehlt'
    (Kontrollzonen 10/18). Ein Foto, dessen Kamera am Teil ungenauer liegt als das Druckmass, kann keine druckbare Abweichung belegen -> kein Messfoto.
    Alte Berichte ohne Feld 'kamera_m': unveraendert."""
    return isinstance(v, dict) and (v.get("kamera_m") or 0.0) > KAMERA_MAX_M


def _ist_foto(f, v):
    # 30.11.2026 (Pruefsatz Runde 2, 45 Falschmeldungen an V3): zeichnet das Modell in diesem Foto KEINE Kante (mk_px 0, z. B. flache Ziffer unter der
    # Kantenschwelle), ist praez 0/0 und wurde als 0 = 'erfunden' gezaehlt - das Foto sagt ueber das Teil nichts aus und zaehlt nicht
    return (not str(f).startswith("_") and isinstance(v, dict) and "praez" in v and "recall" in v and not (v.get("mk_px") == 0) and not kamera_zu_ungenau(v))


def werte(v):
    """Teil-Foto-Eintrag -> (fehlt, erfunden, f1)."""
    p, r = float(v["praez"]), float(v["recall"])
    return 1.0 - r, 1.0 - p, (2 * p * r / (p + r) if p + r > 0 else 0.0)


def _rang(ff, je, key):
    v = sorted(ff, key=lambda f: -(((je[f].get("groesse") or {}).get(key)) or 0)); return {f: i for i, f in enumerate(v)}


def gute_fotos(je):
    """je {foto: teil_fotoform-Eintrag} -> sortierte Liste guter Fotos: Rang nah + Rang scharf (aus dem Feld groesse), obere Haelfte, mind. MIN_FOTOS.
    Ohne Feld groesse (alter Bericht): nach sichtbaren Pixeln (sicht_px) - groesser = naeher."""
    ff = [f for f, v in je.items() if _ist_foto(f, v)]
    if len(ff) <= MIN_FOTOS: return sorted(ff)
    if any(je[f].get("groesse") for f in ff):
        rn, rs = _rang(ff, je, "px_je_m"), _rang(ff, je, "schaerfe"); best = sorted(ff, key=lambda f: (rn[f] + rs[f], f))
    else:
        best = sorted(ff, key=lambda f: (-(je[f].get("sicht_px") or 0), f))
    return sorted(best[:max(MIN_FOTOS, (len(ff) + 1) // 2)])


def richtungen(je, fotos, grad=RICHTUNG_GRAD):
    """Anzahl verschiedener Blickrichtungen (Azimut des Felds 'blick', gierig zu Gruppen >= grad Abstand). None, wenn ein Foto kein 'blick' hat."""
    az = []
    for f in fotos:
        b = je.get(f, {}).get("blick")
        if not b: return None
        az.append(math.degrees(math.atan2(float(b[1]), float(b[0]))) % 360.0)
    gr = []
    for a in sorted(az):
        if all(min(abs(a - g), 360 - abs(a - g)) >= grad for g in gr): gr.append(a)
    return len(gr)


def toleranz(x, k=K):
    """Toleranz aus der Foto-Streuung: k x 1,4826 x MAD / sqrt(n)."""
    x = np.asarray(x, float)
    if len(x) < 2: return 0.0
    return float(k * 1.4826 * np.median(np.abs(x - np.median(x))) / math.sqrt(len(x)))


class _Null(dict):
    """Nullniveau je Foto (skalar, wie bisher) + Attribut richtung {foto: {richtung: px}} (02.12.2026)."""
    richtung = None


def nullniveau(teile, min_zonen=MIN_ZONEN_NULL):
    """NULLKONTROLLE der Richtung je Foto (29.11.2026, Befund-Pruefsatz: V3 = Ziel meldete 15 Zonen 'zu gross'; gemessen 1129a/V3: beide Modelle +1..3 px in
    Nah-/Mittelfotos, ~0 in Fernfotos = Mess-/Rahmenversatz des Fotos, nicht Gestalt): teile {zone: {foto: Eintrag}} desselben Modells ->
    {foto: Median d_px ueber alle Zonen dieses Fotos} (nur Fotos mit >= min_zonen Zonen). Ein globaler Massstabsfehler wird hier NICHT gesehen - er gehoert
    dem Massstab-Tor (Lage/Massstab), nicht der Bauteilform."""
    d = {}
    for je in teile.values():
        for f, v in je.items():
            g = v.get("groesse") if isinstance(v, dict) else None
            if g and g.get("d_px") is not None and (g.get("n") or 0) > 0: d.setdefault(f, []).append(float(g["d_px"]))
    return {f: float(np.median(x)) for f, x in d.items() if len(x) >= min_zonen}


NULL_JE_RICHTUNG = _os.environ.get("RCPARK_NULL_RICHTUNG") == "1"   # 02.12.2026 Runde 3: Pruefsatz echt 3 statt 2 Falschmeldungen -> Standard AUS (Schalter fuer A/B)


def nullniveau_richtung(teile, min_zonen=MIN_ZONEN_NULL):
    """02.12.2026 NULLNIVEAU JE FOTO UND KANTENRICHTUNG (Schleife Synthetik<->Realitaet, Runde 3): ein Lagefehler der Kamera (SfM-Reprojektion,
    Modellausrichtung) VERSCHIEBT das Bild - der vorzeichenbehaftete Versatz entlang der Aussennormale ist dann links +s und rechts -s,
    der skalare Median ueber alle Kanten (nullniveau) sieht ihn nicht. Geeichte Synthetik (Mauerwerk + Lage 0,25 Grad = Stoerkennzahlen wie V3):
    richtige Modelle 'zu klein'/'zu gross'. -> {foto: {richtung: Median d_px ueber alle Zonen}} (je Richtung >= min_zonen Zonen)."""
    d = {}
    for je in teile.values():
        for f, v in je.items():
            g = v.get("groesse") if isinstance(v, dict) else None
            if not g or not g.get("m_je_px") or not isinstance(g.get("je_richtung"), dict): continue
            for r, x in g["je_richtung"].items():
                if isinstance(x, dict) and x.get("d_m") is not None: d.setdefault(f, {}).setdefault(r, []).append(float(x["d_m"]) / float(g["m_je_px"]))
    out = {}
    for f, rr in d.items():
        z = {r: float(np.median(x)) for r, x in rr.items() if len(x) >= min_zonen}
        if z: out[f] = z
    return out


_M3 = {"d_m_3d": "m_je_px_3d", "d_m_grob_3d": "m_je_px_grob_3d"}   # 03.12.2026 Verkuerzung: 3D-Felder tragen ihr eigenes m je px (Nullniveau in px)


def _ohne_null(je, null):
    """Kopie von je mit groesse.d_px/d_m um das Nullniveau des Fotos verschoben (q25/q75 ebenso)."""
    if not null: return je
    out = {}
    for f, v in je.items():
        g = v.get("groesse") if isinstance(v, dict) else None
        if g and f in null and g.get("d_px") is not None:
            mp = g.get("m_je_px") or 0.0; g2 = dict(g, d_px=g["d_px"] - null[f], null_px=round(null[f], 3))
            for q in ("d_m", "q25_m", "q75_m"):
                if g.get(q) is not None: g2[q] = g[q] - null[f] * mp
            if isinstance(g.get("je_richtung"), dict):   # 02.12.2026: Richtungsurteil ist maszgeblich (kante_signiert.urteil) -> Nullniveau auch dort abziehen
                nr = (getattr(null, "richtung", None) or {}).get(f) or {}   # Runde 3: je Richtung eigenes Nullniveau (Lagefehler), sonst das skalare
                # 03.12.: Zusatzfelder (RICHTUNG_FELD) ebenso; d_m_3d/d_m_grob_3d (Verkuerzung, Versatz in der Modellflaeche) mit SEINEM m je px (_M3, Null in px)
                g2["je_richtung"] = {k: (dict(r, **{q: r[q] - nr.get(k, null[f]) * ((r.get(_M3.get(q)) or mp) if q in _M3 else mp)
                                                    for q in ("d_m", "d_m_frei", "d_m_roh", "d_m_grob", "d_m_3d", "d_m_grob_3d") if r.get(q) is not None})
                                         if isinstance(r, dict) else r) for k, r in g["je_richtung"].items()}
            v = dict(v, groesse=g2)
        out[f] = v
    return out


def k_familie(m, k=K, n=None):
    """m gleichzeitige Tests (Einzelteile einer Bauteilgruppe) -> Signifikanzfaktor mit gleicher Fehlerrate je GRUPPE wie k fuer einen Test
    (Bonferroni: alpha_m = alpha_1 / m, alpha_1 = 2 (1 - Phi(k))). 30.11.2026 Pruefsatz Runde 2: 16 Einzelteile je Zone, je Teil ~5 % Zufallstreffer ->
    51 Falschmeldungen an V3; die Gruppe ist der Nutzerbefund, ihre Fehlerrate muss die eines Einzeltests bleiben.
    n = Zahl der Fotos, aus deren Streuung der Standardfehler stammt: dann Student-t mit n-1 Freiheitsgraden statt Normalverteilung
    (30.11.: 3 Fotos, zwei davon gleich -> MAD winzig, 'zu klein' an V3 mit 2,9 Sigma; mit t(2) braucht derselbe Befund 18 Sigma)."""
    from statistics import NormalDist
    m = max(1, int(m)); a1 = 2.0 * (1.0 - NormalDist().cdf(k)); q = 1.0 - a1 / (2.0 * m)
    if n is not None and n >= 2:
        try:
            from scipy.stats import t as _t
            return float(_t.ppf(q, int(n) - 1))
        except ImportError: pass
    return float(NormalDist().inv_cdf(q))


def familie(zonen):
    """Zonennamen -> {zone: m}: Einzelteil-Zonen 'gruppe~teil' zaehlen je Gruppe (m = Anzahl Teile), alles andere m = 1."""
    from collections import Counter
    c = Counter(z.split("~", 1)[0] for z in zonen if "~" in z)
    return {z: (c[z.split("~", 1)[0]] if "~" in z else 1) for z in zonen}


def bauteile(teile, fotos=None, null="auto", teile_dir=None):
    """Alle Zonen eines Modells {zone: je} -> {zone: bauteil()} mit Nullniveau je Foto, Familienkorrektur fuer Einzelteile (k_familie) und
    Ausreissern nur unter den GRUPPEN-Zonen (Einzelteile sind keine vergleichbare Grundgesamtheit). Die eine Auswertung fuer Tore und Pruefsatz.
    teile_dir (30.11. Runde 4): Ordner mit <zone>.stl -> Feld 'bauart' (tools/bauart_invarianten.py) + Befund 'bauart unvollstaendig' (Richtung fehlt)."""
    N = nullniveau(teile) if null == "auto" else null
    if null == "auto" and NULL_JE_RICHTUNG and N:
        N = _Null(N); N.richtung = nullniveau_richtung(teile)
    M = familie(list(teile))
    U = {z: bauteil(je, fotos=fotos, null=N, m=M[z]) for z, je in teile.items()}
    ausreisser({z: e for z, e in U.items() if e.get("fehlt") is not None and "~" not in z})
    if teile_dir: bauart_pruefen(U, teile_dir)
    return U


def bauart_ergebnisse(zonen, teile_dir):
    """BAUART-INVARIANTEN (tools/bauart_invarianten.py, ohne Fotos, Bauwissen des V3-Rezepts) je Gruppen-Zone mit bekannter Bauart -> {zone: ergebnis}.
    Getrennt von bauart_anwenden, weil endmodell_tor die Zonen-STL nur waehrend der Messung im Arbeitsordner hat."""
    import bauart_invarianten as BI
    out = {}
    for z in zonen:
        r = BI.pruefen(os.path.join(teile_dir, z + ".stl"), z)
        if r is not None: out[z] = r
    return out


def bauart_anwenden(U, BA):
    """Ergebnisse in die Zonenurteile: Feld 'bauart', Verstoss = Befund 'bauart unvollstaendig' (Richtung fehlt). -> Liste der Verstoesse."""
    v = []
    for z, r in BA.items():
        e = U.get(z)
        if e is None: continue
        e["bauart"] = r; e.setdefault("befunde", [])
        if not r["ok"]:
            if "bauart unvollstaendig" not in e["befunde"]: e["befunde"].append("bauart unvollstaendig")
            v.append(f"{z} BAUART UNVOLLSTAENDIG ({r['bauart']}): " + "; ".join(r["verstoss"][:3]))
    return v


def bauart_pruefen(U, teile_dir):
    return bauart_anwenden(U, bauart_ergebnisse(list(U), teile_dir))


NR_BAUART = "bauart_invarianten"   # Kennung der Eintraege in audit/naechste_runde.json, die endmodell_tor schreibt (abdeckung_bauteile laesst sie stehen)


def naechste_runde_bauart(pfad, U, quelle):
    """Eintraege 'bauart unvollstaendig' in audit/naechste_runde.json einfuegen (alte Bauart-Eintraege ersetzt, andere Eintraege bleiben). -> Anzahl."""
    import json, time
    J = json.load(open(pfad)) if os.path.exists(pfad) else dict(quelle=quelle, auftrag=[])
    L = [e for e in J.get("auftrag") or [] if e.get("herkunft") != NR_BAUART]
    neu = [dict(zone=z, befunde=["bauart unvollstaendig"], bauart=e["bauart"]["bauart"], verstoss=e["bauart"]["verstoss"], herkunft=NR_BAUART, quelle=quelle)
           for z, e in sorted(U.items()) if (e.get("bauart") or {}).get("ok") is False]
    J["auftrag"] = neu + L; J["zeit_bauart"] = time.strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True); json.dump(J, open(pfad, "w"), indent=1, ensure_ascii=False)
    return len(neu)


def bauteil(je, fotos=None, null=None, m=1):
    """je {foto: teil_fotoform-Eintrag} (fotos = erlaubter Fotosatz, z. B. gemeinsam mit einem Vergleichsmodell) ->
    dict(urteil 'BELEGT'|'ERFUNDEN'|'kein Urteil', befunde [...], fehlt, erfunden, f1, praez, toleranz, n, n_gut, richtungen, fotos_gut, je_foto, groesse)."""
    kam = {f: round(v["kamera_m"], 3) for f, v in je.items() if kamera_zu_ungenau(v) and (fotos is None or f in fotos)}
    je = {f: v for f, v in je.items() if _ist_foto(f, v) and (fotos is None or f in fotos)}
    gut = gute_fotos(je); ri = richtungen(je, gut)
    out = dict(n=len(je), n_gut=len(gut), fotos_gut=gut, richtungen=ri, befunde=[],
               konstanten=dict(MIN_FOTOS=MIN_FOTOS, MIN_RICHTUNGEN=MIN_RICHTUNGEN, RICHTUNG_GRAD=RICHTUNG_GRAD, K=K, PRAEZ_SOLL=PRAEZ_SOLL))
    if kam: out["kamera_zu_ungenau"] = kam    # sichtbar, nie still: Foto -> Lagefehler der Kamera am Teil in m
    if len(gut) < MIN_FOTOS:
        kg = f"; {len(kam)} Fotos mit Kamera-Lagefehler am Teil > {KAMERA_MAX_M:.3f} m ausgeschlossen ({', '.join(f'{f} {m} m' for f, m in sorted(kam.items()))})" if kam else ""
        out.update(urteil="kein Urteil", grund=f"{len(gut)} gute Fotos < {MIN_FOTOS}{kg}",
                   fotoauftrag="nicht messbar - " + ("Kameras zu ungenau (Lage neu bestimmen: SfM-Kameras statt Handanker)" if kam else "Fotoauftrag (zu wenige Fotos mit Modellkante)")); return out
    if ri is not None and ri < MIN_RICHTUNGEN:
        out.update(urteil="kein Urteil", grund=f"{ri} Blickrichtungen < {MIN_RICHTUNGEN} (gute Fotos {', '.join(gut)})", fotoauftrag="nicht messbar - Fotoauftrag (Blickrichtungen)"); return out
    W = np.array([werte(je[f]) for f in gut]); fe, er, f1 = (float(np.median(W[:, i])) for i in range(3))
    tf, te = toleranz(W[:, 0]), toleranz(W[:, 1])
    out.update(fehlt=round(fe, 4), erfunden=round(er, 4), f1=round(f1, 4), praez=round(1 - er, 4), toleranz=dict(fehlt=round(tf, 4), erfunden=round(te, 4)),
               je_foto={f: dict(fehlt=round(float(a), 4), erfunden=round(float(b), 4)) for f, (a, b, _) in zip(gut, W)})
    if ri is None: out["hinweis"] = "Blickrichtungen unbekannt (Bericht ohne Feld 'blick') - nicht gezaehlt"
    grob_faehigkeit(out, je, gut)
    # 29.11.2026 (Pruefsatz umriss_auto_2: ortsteine_f03 Praezision gute Fotos 0,422 < 0,5, mit abgezogener Toleranz 0,15 aber 'belegt' - das alte Tor fand ihn):
    # Befund nach der PUNKTSCHAETZUNG gegen den Sollwert; 'sicher' nur, wenn auch die Toleranz jenseits liegt (Feld erfunden_sicher)
    # 30.11.2026: Einzelteil einer Gruppe (m > 1) = m gleichzeitige Tests -> Befund nur, wenn er mit k_familie(m) gesichert ist (Fehlerrate je Gruppe)
    km = k_familie(m, n=len(gut)) if m > 1 else None; out["m"] = m
    if km: out["k_familie"] = round(km, 3)
    if er > 1 - PRAEZ_SOLL:
        out["erfunden_sicher"] = bool(er - te > 1 - PRAEZ_SOLL)
        if km is None or er - km * te / K > 1 - PRAEZ_SOLL: out["befunde"].append("erfunden")
    import kante_signiert as KS
    G = KS.urteil_aus_bericht(_ohne_null(je, null), fotos=set(gut), k_se=(lambda n_, _m=m: k_familie(_m, n=n_)) if m > 1 else None)
    if G and null: G["nullniveau"] = "je Foto abgezogen (rueckprojektion.nullniveau)"
    if G:
        out["groesse"] = G
        if G.get("urteil") in ("zu klein", "zu gross") and abs(G.get("d_m") or 0.0) >= DRUCK_MIN_M: out["befunde"].append(G["urteil"])
        elif G.get("urteil") in ("zu klein", "zu gross"): out["unter_druckmass"] = G["urteil"]   # messbar, aber kleiner als das druckbare Mindestmass: kein Auftrag
        if G.get("form_urteil") == "form falsch":   # Formfamilie (Kruemmungsverlauf der Aussenkante, kante_signiert.formprofil)
            # 30.11.2026 Pruefsatz Runde 2: absolut NICHT trennscharf - V3 rund_rund0_dach c 0,127 m 'form falsch', Kette 1129a (Kegel, Nutzerbefund) -0,008 m;
            # 9 der 13 Falschmeldungen an V3, kein einziger zusaetzlicher Treffer. Daher nur Hinweis (Feld form), kein Befund, bis die Messung trennt.
            out["form_hinweis"] = "form falsch"
            out["form"] = dict(c_px=G["form_c_px"], c_m=G["form_c_m"], seite="Foto bauchiger als Modell" if G["form_c_px"] > 0 else "Modell bauchiger als Foto")
            # 30.11. Runde 3: auch GEPAART je Kantenstueck (Modell- minus Foto-Kruemmung an denselben Punkten, kante_signiert.form_segmente) NICHT trennscharf:
            # Tuermchendach 1129a (Kegel, Nutzerbefund) c +0,11 px, V3 (Haube) -1,17 px; Einzelteile 18-20 px bei Schwelle 28-49 px; 2 Falschmeldungen an V3
            # (Gesims f00), 0 Treffer -> bleibt Hinweis. Befund erst, wenn eine Messung im Pruefsatz trennt (Schalter FORM_BEFUND).
            if FORM_BEFUND and G.get("form_je_stueck"): out["befunde"].append("form falsch")
        if G.get("loch_urteil") == "loch":   # 30.11.: Modell-Loch, wo das Foto Flaeche zeigt (innere Modellkanten ohne Fotokante) = Material fehlt
            out["loch"] = dict(anteil=G["loch_anteil"], schwelle=G["loch_schwelle"], n=G["loch_n"]); out["loch_hinweis"] = "loch"
            # Runde 3 gemessen: V3-Traufkasten hat MEHR innere Kanten ohne Fotokante (0,72-0,96) als 1129a (0,49-0,90) -> 2 Falschmeldungen an V3, Traufe 1129a
            # nicht gefunden; Hypothese 'Spalt nur in inneren Kanten sichtbar' an diesen Fotos widerlegt -> Hinweis, Befund nur mit Schalter LOCH_BEFUND
            if LOCH_BEFUND: out["befunde"].append("loch")
    # 30.11. Runde 3 AUFLOESUNG: 'passt' ist nur ein Beleg, wenn eine druckbare Abweichung messbar gewesen waere (Schwelle <= Druckmass); sonst Fotoauftrag
    if G and G.get("urteil") == "passt" and (G.get("schwelle_m") or 0) > DRUCK_MIN_M: out["fotoauftrag"] = f"Groessenschwelle {G['schwelle_m']} m > Druckmass {DRUCK_MIN_M:.3f} m"
    if not G or G.get("urteil") == "kein Urteil": out.setdefault("fotoauftrag", "keine Aussenkante in >= 3 guten Fotos (Groesse nicht messbar)")
    out["urteil"] = "ERFUNDEN" if "erfunden" in out["befunde"] else "BELEGT"
    return out


def grob_faehigkeit(out, je, gut):
    """In place: Felder grob_fein (Median mk_px/mkf_px ueber die guten Fotos), grob_faehig (>= GROB_FEIN_MIN; None = Bericht ohne Feinkanten,
    dann wie bisher), fehlt_fein (Median 1 - recall_f, mind. MIN_FOTOS gute Fotos mit Feinmessung) + toleranz.fehlt_fein, und den Grund, wenn das grobe
    'fehlt' hier kein Urteil ist (GROB_FEIN_MIN oben)."""
    q = [float(je[f]["mk_px"]) / float(je[f]["mkf_px"]) for f in gut if je[f].get("mkf_px") and je[f].get("mk_px") is not None]
    ff = [1.0 - float(je[f]["recall_f"]) for f in gut if je[f].get("recall_f") is not None]
    if len(ff) >= MIN_FOTOS:
        out["fehlt_fein"] = round(float(np.median(ff)), 4); out.setdefault("toleranz", {})["fehlt_fein"] = round(toleranz(ff), 4)
    if not q: out["grob_faehig"] = None; return out
    r = float(np.median(q)); out["grob_fein"] = round(r, 3); out["grob_faehig"] = bool(r >= GROB_FEIN_MIN)
    if not out["grob_faehig"]:
        out["fehlt_grob_kein_urteil"] = (f"Modell zeichnet hier kaum Grobkanten (Median mk_px/mkf_px {r:.2f} < {GROB_FEIN_MIN}: flaches Relief unter der "
                                         f"Grobkarte) - grobes 'fehlt' ist kein Urteil; " +
                                         ("Feinmessung urteilt (fehlt_fein)" if "fehlt_fein" in out else f"keine Feinmessung in >= {MIN_FOTOS} guten Fotos -> kein Urteil 'fehlt'"))
    return out


def ausreisser(U, k=K_AUSREISSER):
    """U {zone: bauteil()-Ergebnis} desselben Modells -> in place: Befund 'fehlt'/'erfunden', wenn der Wert - Toleranz ueber Median + k x 1,4826 x MAD aller
    beurteilten Bauteile liegt. Liefert die Schwellen.
    03.12.2026 'fehlt' je Massstab: grob nur unter den grob-faehigen Zonen (grob_faehig nicht False); Zonen mit grob_faehig False urteilt die
    Feinmessung (fehlt_fein gegen Median + k x 1,4826 x MAD der Feinwerte ALLER Zonen mit Feinmessung) - nie ein grobes 'fehlt' an flachem Relief."""
    sch = {}
    for q in ("fehlt", "erfunden"):
        ok = (lambda e: e.get("grob_faehig") is not False) if q == "fehlt" else (lambda e: True)
        x = np.array([e[q] for e in U.values() if e.get(q) is not None and ok(e)])
        if len(x) < 3: sch[q] = None; continue
        med = float(np.median(x)); s = med + k * 1.4826 * float(np.median(np.abs(x - med))); sch[q] = round(s, 4)
        for e in U.values():
            if e.get(q) is not None and ok(e) and e[q] - e["toleranz"][q] > s and q not in e["befunde"]: e["befunde"].append(q)
    x = np.array([e["fehlt_fein"] for e in U.values() if e.get("fehlt_fein") is not None])
    if len(x) < 3: sch["fehlt_fein"] = None; return sch
    med = float(np.median(x)); s = med + k * 1.4826 * float(np.median(np.abs(x - med))); sch["fehlt_fein"] = round(s, 4)
    for e in U.values():
        if e.get("grob_faehig") is False and e.get("fehlt_fein") is not None:
            e["fehlt_fein_schwelle"] = round(s, 4)
            if e["fehlt_fein"] - e["toleranz"]["fehlt_fein"] > s and "fehlt" not in e["befunde"]: e["befunde"].append("fehlt")
    return sch


def _wert(v, q, fein=False):
    """None = Foto sagt ueber das Teil nichts (bewusst ausgelassen); NaN = gemessen, aber nicht endlich (gepaart -> NICHT GEMESSEN, nie 'gleich')."""
    if isinstance(v, (int, float)): return float(v) if (q == "f1" and not fein) else None          # Bestand speichert nur F1 je Foto
    if fein:   # 30.11.: volle Aufloesung (teil_fotoform Feinkanten), nur wenn Modell und Foto dort >= 50 Feinkantenpixel haben
        if not isinstance(v, dict) or "praez_f" not in v or (v.get("mkf_px") or 0) < 50: return None
        p, r = float(v["praez_f"]), float(v["recall_f"])
        if MW.endlich(p) is None or MW.endlich(r) is None: return math.nan                   # 04.12.: sonst NaN-p -> 'p + r > 0' False -> F1 0
        return dict(fehlt=1.0 - r, erfunden=1.0 - p, f1=(2 * p * r / (p + r) if p + r > 0 else 0.0))[q]
    if not _ist_foto("x", v): return None
    if MW.endlich(v["praez"]) is None or MW.endlich(v["recall"]) is None: return math.nan
    return dict(zip(("fehlt", "erfunden", "f1"), werte(v)))[q]


def gepaart(alt, neu, k=K, min_fotos=MIN_FOTOS, nullrauschen=None, fotos=None, fein=False):
    """alt/neu {foto: teil_fotoform-Eintrag | F1-Zahl} -> GEPAARTES Urteil auf dem GLEICHEN Fotosatz (Schnitt, optional auf fotos begrenzt):
    dict(urteil 'schlechter'|'besser'|'gleich'|'kein Urteil', d, se, schwelle, alt, neu, n, richtung {fehlt, erfunden} (Mittel neu-alt), fotos)."""
    # 30.11.: fein=True = Feinkanten (volle Aufloesung, fuer Einzelteile); k darf eine Funktion k(n) sein (k_familie mit Student-t)
    W_ = lambda v, q: _wert(v, q, fein)
    ff = sorted(f for f in set(alt) & set(neu) if (fotos is None or f in fotos) and W_(alt[f], "f1") is not None and W_(neu[f], "f1") is not None)
    # 04.12.2026 (Klasse NaN, tools/messwert.py): ein nicht-endlicher Wert macht jeden Vergleich False -> frueher still 'gleich'. Jetzt laut NICHT GEMESSEN (= rot).
    nan = [(f, s_, x) for f in ff for s_, x in (("alt", W_(alt[f], "f1")), ("neu", W_(neu[f], "f1"))) if MW.endlich(x) is None]
    if nan or (nullrauschen is not None and MW.endlich(nullrauschen) is None):
        fw = f"f1 {MW.art(nan[0][2])}" if nan else f"nullrauschen {MW.art(nullrauschen)}"
        return dict(urteil="NICHT GEMESSEN", fehlwert=fw, n=len(ff), fotos=ff, nan_fotos=[f"{f} ({s_})" for f, s_, _ in nan],
                    grund=(f"F1 nicht endlich in {len(nan)} von {len(ff)} gemeinsamen Fotos: " + ", ".join(f"{f} {s_} {MW.art(x)}" for f, s_, x in nan[:6])) if nan
                    else f"Nullrauschen {MW.art(nullrauschen)}")
    if len(ff) < min_fotos: return dict(urteil="kein Urteil", grund=f"{len(ff)} gemeinsame Fotos < {min_fotos}", n=len(ff), fotos=ff)
    if callable(k): k = float(k(len(ff)))
    a = np.array([W_(alt[f], "f1") for f in ff]); b = np.array([W_(neu[f], "f1") for f in ff]); d = b - a
    m = float(d.mean()); se = float(d.std(ddof=1) / math.sqrt(len(d))) if len(d) > 1 else 0.0
    nr = float(nullrauschen) if nullrauschen is not None else float(a.std(ddof=1) / math.sqrt(len(a))) * k   # Nullkontrolle: wie genau ist der alte Wert selbst bekannt
    schlechter = m < -k * se - 1e-9 and m < -nr
    u = "schlechter" if schlechter else ("besser" if m > k * se + 1e-9 and m > nr else "gleich")
    ri = {}
    for q in ("fehlt", "erfunden"):
        dq = [W_(neu[f], q) - W_(alt[f], q) for f in ff if W_(neu[f], q) is not None and W_(alt[f], q) is not None]
        if len(dq) >= min_fotos: ri[q] = round(float(np.mean(dq)), 4)
    st = max(k * se, nr) / k
    return dict(urteil=u, metrik="fein" if fein else "grob", k=round(k, 3), alt=round(float(a.mean()), 4), neu=round(float(b.mean()), 4), d=round(m, 4), se=round(se, 4), schwelle=round(-max(k * se, nr), 4),
                streuung=round(st, 4), abstand_streuung=round(m / st, 2) if st > 1e-9 else None, n=len(ff), richtung=ri, fotos=ff)


def wahl(varianten, standard, fotos_je=None):
    """VARIANTENWAHL gepaart: varianten {name: {zone: {foto: Eintrag}}}, standard = Name der Standardvariante.
    Je Variante gegen den Standard auf gleichem Fotosatz je Zone; gewaehlt wird eine Variante nur, wenn sie in KEINER Zone 'schlechter' und in mindestens einer
    'besser' ist (bei mehreren: meiste 'besser', dann groesste Summe d); 'NICHT GEMESSEN' (NaN, 04.12.) blockiert wie 'schlechter'. Sonst der Standard. -> dict(gewaehlt, grund, vergleich {name: {zone: gepaart()}})."""
    S = varianten[standard]; vg = {}; kand = []
    for nm, V in varianten.items():
        if nm == standard: continue
        vg[nm] = {z: gepaart(S.get(z) or {}, V.get(z) or {}, fotos=(fotos_je or {}).get(z)) for z in sorted(set(S) | set(V))}
        sch = [z for z, g in vg[nm].items() if g["urteil"] in ("schlechter", "NICHT GEMESSEN")]; bes = [z for z, g in vg[nm].items() if g["urteil"] == "besser"]
        if not sch and bes: kand.append((len(bes), sum(g.get("d") or 0 for g in vg[nm].values()), nm, bes))
    if not kand: return dict(gewaehlt=standard, grund="keine Variante gepaart besser ohne Verschlechterung", vergleich=vg)
    kand.sort(reverse=True); _, _, nm, bes = kand[0]
    return dict(gewaehlt=nm, grund=f"gepaart besser in {', '.join(bes)}, nirgends schlechter (gegen {standard})", vergleich=vg)


def naechste_runde(zonen, quelle):
    """zonen {zone: dict(befunde [...], ...)} -> Auftragsliste fuer tools/bauteil_schleife.py (audit/naechste_runde.json): nur Zonen mit Befund."""
    L = [dict(zone=z, befunde=list(e.get("befunde") or []), **{q: e[q] for q in ("fehlt", "erfunden", "f1", "bauteil") if e.get(q) is not None})
         for z, e in sorted(zonen.items()) if e.get("befunde")]
    rang = {"verschlechtert": 0, "nicht gemessen": 1, "bauart unvollstaendig": 2, "fehlt": 2, "erfunden": 3, "zu klein": 4, "zu gross": 5}
    L.sort(key=lambda e: (min(rang.get(b, 9) for b in e["befunde"]), e["zone"]))
    return dict(quelle=quelle, auftrag=L)
