#!/usr/bin/env python3
"""wiederholstreuung.py - WIEDERHOLSTREUUNG je Mass und Urteil "besser / GLEICH (im Rauschen) / schlechter" nur ueber dem Rauschen (25.11.2026).
Synonyme: Messrauschen, Wiederholbarkeit, Laufstreuung, Rauschen, Signifikanz, Konvergenz, steigt/faellt/PLATEAU, Nullkontrolle, Bootstrap, gleicher Stand.
Verwandt: tools/konvergenz.py (streuung: groesster |Gewinn| gleicher Stand, fester Faktor 2), tools/bestand_tor.py (Standardfehler der gepaarten Differenz),
tools/messung_pruefen.py (Streuung einer Einzelmessung). Vorlaeufer: konvergenz.streuung (nur Schwelle max(2 pp, 2 x Streuung), keine Bauteilebene).

ANLASS (Analyse 25.11., Laeufe 1122zd/ze/zf): konvergenz.py meldete "steigt/faellt/PLATEAU" bei Deltas im Rauschen - Formsitz Nord 0,4798 -> 0,4782,
Ost 0,1206 -> 0,1207 hiess PLATEAU, Hoehensitz Nord +0,03 hiess "steigt", obwohl derselbe STL (zd und ze, Hash 1e16acb1162c) im Hoehensitz bis 0,05
auseinanderlag. Die PLATEAU-Reihe zaehlte zd -> ze (gleicher Stand) als Lauf ohne Gewinn. Ein Urteil ohne gemessenes Rauschen ist kein Urteil.

1. WIEDERHOLSTREUUNG (streuung_wiederholung): aus Laeufen mit IDENTISCHEM STL-Hash (gleicher Stand zweimal gemessen; Unterschied nur aus neu
   geschaetzten Kameras/Wolke) je Gruppe (Seite bzw. Bauteil) der gepaarte Gewinn (Median der Differenzen je Foto) -> sigma = Wurzel des mittleren
   Quadrats ueber alle Gruppen und Paare desselben Masses (gepoolt: EIN Paar liefert je Seite nur eine Probe; der Seitenwert allein waere Zufall -
   Hoehensitz Nord 0,0004, West 0,05). m = Zahl der Proben (Freiheitsgrade fuer k).
2. Ohne Paar gleichen Stands (oder zusaetzlich): BOOTSTRAP des gepaarten Gewinns ueber die Fotos (bootstrap_se, fester Seed, >= N_MIN Fotos).
3. URTEIL (vergleich): sigma = max(Wiederholstreuung, Bootstrap-Standardfehler, AUFLOESUNG); k = t-Quantil (zweiseitig, ALPHA) zu den Freiheitsgraden der
   benutzten Quelle (Wiederholung m, Bootstrap n-1; beide -> das groessere k). |Delta| <= k x sigma -> GLEICH (im Rauschen); sonst besser/schlechter.
   Kein Rauschmass bestimmbar (kein Paar gleichen Stands und < N_MIN Fotos) oder Wert fehlt -> "nicht messbar" (nie ein Urteil aus einer Zahl ohne Rauschen).
   pflicht_n (Bauteil-Hauptmass): Bauteil mit < N_MIN gemeinsamen Fotos ist "nicht messbar", auch wenn eine Wiederholstreuung bekannt ist.
Aufruf: wiederholstreuung.py <konvergenz.jsonl> [--bauteile-aus-quelle] -> Streuung je Mass + Vergleich der letzten zwei VERSCHIEDENEN Staende (Bericht, CPU, Sekunden).
Test: tools/test_wiederholstreuung.py. Python: numpy (jede Umgebung).
"""
import os, sys, json, math, argparse
import numpy as np

ALPHA = 0.05          # zweiseitiges Signifikanzniveau (Konvention 95 %), k = t-Quantil daraus
AUFLOESUNG = 0.001    # Rundung der gespeicherten Einzelwerte (bauteile_fein 3 Stellen) - darunter ist jede Differenz Rundung
N_MIN = 3             # Fotos je Bauteil/Seite fuer Bootstrap und Bauteil-Hauptmass (Formfamilie aus >= 3 Fotos, CLAUDE.md)
N_BOOT = 2000
GLEICH = "GLEICH (im Rauschen)"; BESSER = "besser"; SCHLECHTER = "schlechter"; NICHT = "nicht messbar"
# t-Quantile 0,975 (zweiseitig 5 %) je Freiheitsgrad; dazwischen der naechst KLEINERE Freiheitsgrad (groesseres k = vorsichtig)
_T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 12: 2.179, 15: 2.131, 20: 2.086,
         30: 2.042, 60: 2.000, 120: 1.980}


def k_faktor(df, alpha=ALPHA):
    """t-Quantil 1 - alpha/2 zu df Freiheitsgraden (Tabelle fuer alpha 0,05; sonst Normal-Naeherung). df < 1 -> None."""
    if df is None or df < 1: return None
    if abs(alpha - 0.05) > 1e-12:
        from statistics import NormalDist
        return NormalDist().inv_cdf(1 - alpha / 2) * (1 + 1.0 / (4 * df))   # Naeherung t ~ z (1 + 1/(4 df))
    if df > 120: return 1.960
    return _T975[max(d for d in _T975 if d <= df)]


def _wert(x):
    return x[0] if isinstance(x, (tuple, list)) else x


def _einzel(x):
    return (x[1] or {}) if isinstance(x, (tuple, list)) and len(x) > 1 else {}


def paar_differenzen(a, b):
    """a, b = Wert oder (Wert, {einheit: wert}) -> Liste d_i = b_i - a_i auf den gemeinsam belegten Einheiten (leer ohne Einzelwerte)."""
    ea, eb = _einzel(a), _einzel(b)
    return [float(eb[k]) - float(ea[k]) for k in eb if ea.get(k) is not None and eb[k] is not None]


def gewinn(a, b):
    """Gepaarter Gewinn a -> b: Median der Differenzen je Einheit; ohne gemeinsame Einheiten Differenz der Werte (None, wenn ein Wert fehlt).
    Gleiche Rechnung wie konvergenz.gewinn (dort fuer die Reihe)."""
    d = paar_differenzen(a, b)
    if d: return float(np.median(d))
    if _wert(a) is None or _wert(b) is None: return None
    return float(_wert(b)) - float(_wert(a))


def bootstrap_se(d, n_boot=N_BOOT, seed=0):
    """Standardfehler des MEDIANS der gepaarten Differenzen per Bootstrap (fester Seed = reproduzierbar). < 2 Werte -> None."""
    d = np.asarray([x for x in d if x is not None], float)
    if len(d) < 2: return None
    r = np.random.default_rng(seed); idx = r.integers(0, len(d), size=(n_boot, len(d)))
    return float(np.std(np.median(d[idx], axis=1), ddof=1))


def gleicher_stand(a, b):
    return bool(a.get("stl_sha")) and a.get("stl_sha") == b.get("stl_sha")


def streuung_wiederholung(zeilen, auszug):
    """zeilen = Laufzeilen (aeltester zuerst, mit stl_sha); auszug(zeile) -> {gruppe: (wert, {einheit: wert})}.
    Paare AUFEINANDERFOLGENDER Laeufe mit identischem STL-Hash -> dict(sigma, m, quelle='wiederholung', proben=[...]) oder None (kein Paar)."""
    proben = []
    for a, b in zip(zeilen, zeilen[1:]):
        if not gleicher_stand(a, b): continue
        ga, gb = auszug(a) or {}, auszug(b) or {}
        for g in gb:
            if g not in ga: continue
            x = gewinn(ga[g], gb[g])
            if x is not None: proben.append(dict(a=a.get("lauf"), b=b.get("lauf"), gruppe=g, d=round(x, 5)))
    if not proben: return None
    s = math.sqrt(sum(p["d"] ** 2 for p in proben) / len(proben))
    return dict(sigma=round(s, 5), m=len(proben), max=round(max(abs(p["d"]) for p in proben), 5), quelle="wiederholung", proben=proben)


def vergleich(a, b, wied=None, n_min=N_MIN, pflicht_n=False, alpha=ALPHA):
    """Lauf a -> Lauf b eines Masses einer Gruppe. a/b = Wert oder (Wert, {einheit: wert}); wied = streuung_wiederholung(...) dieses Masses (oder None).
    -> dict(urteil, delta, streuung, k, schwelle, abstand_streuung, n, quelle, grund)."""
    d = paar_differenzen(a, b); n = len(d)
    if _wert(a) is None or _wert(b) is None: return dict(urteil=NICHT, n=n, grund="Wert fehlt in einem der Laeufe")
    if pflicht_n and n < n_min: return dict(urteil=NICHT, n=n, grund=f"{n} gemeinsame Fotos < {n_min}")
    delta = gewinn(a, b); quellen, ks = [], []
    s_w = wied.get("sigma") if wied else None
    if s_w is not None: quellen.append(("wiederholung", s_w)); ks.append(k_faktor(wied.get("m"), alpha))
    s_b = bootstrap_se(d) if n >= n_min else None
    if s_b is not None: quellen.append(("bootstrap", s_b)); ks.append(k_faktor(n - 1, alpha))
    if not quellen: return dict(urteil=NICHT, n=n, delta=round(delta, 4), grund=f"kein Rauschmass: kein Lauf gleichen Stands und {n} Fotos < {n_min}")
    sig = max([q[1] for q in quellen] + [AUFLOESUNG]); k = max(x for x in ks if x is not None); schw = k * sig
    u = GLEICH if abs(delta) <= schw else (BESSER if delta > 0 else SCHLECHTER)
    return dict(urteil=u, delta=round(delta, 4), streuung=round(sig, 4), k=round(k, 3), schwelle=round(schw, 4), abstand_streuung=round(delta / sig, 2), n=n,
                quelle="+".join(q[0] for q in quellen) + (" (Aufloesung)" if sig == AUFLOESUNG and all(q[1] < AUFLOESUNG for q in quellen) else ""))


def vorlauf_anderer_stand(zeilen, i, hat=lambda z: True):
    """Index des letzten Laufs VOR zeilen[i] mit ANDEREM STL-Hash (gleicher Stand ist kein Vorlauf, sondern Wiederholung), der hat(zeile) erfuellt; sonst None."""
    for j in range(i - 1, -1, -1):
        if not gleicher_stand(zeilen[j], zeilen[i]) and hat(zeilen[j]): return j
    return None


def zusammenfassen(urteile):
    """{einheit: vergleich-dict} -> (Zeile 'KONVERGENZ: x besser, y gleich (Rauschen), z schlechter von N messbaren Bauteilen; M nicht messbar', Zaehlung)."""
    z = dict(besser=0, gleich=0, schlechter=0, nicht=0)
    for v in urteile.values():
        u = v.get("urteil"); z["besser" if u == BESSER else "gleich" if u == GLEICH else "schlechter" if u == SCHLECHTER else "nicht"] += 1
    N = z["besser"] + z["gleich"] + z["schlechter"]
    return (f"KONVERGENZ: {z['besser']} besser, {z['gleich']} gleich (Rauschen), {z['schlechter']} schlechter von {N} messbaren Bauteilen; "
            f"{z['nicht']} nicht messbar"), dict(z, messbar=N)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("jsonl"); ap.add_argument("--json", help="Ergebnis hierhin schreiben")
    a = ap.parse_args(argv)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import konvergenz as KV
    Z = [json.loads(l) for l in open(a.jsonl) if l.strip()]
    if len(Z) < 2: print("weniger als zwei Laeufe - nichts zu vergleichen"); return 3
    W = {f: streuung_wiederholung(Z, KV.auszug_seite(f)) for f in KV.FELDER_VERGLEICH}
    W["bauteil_fein"] = streuung_wiederholung(Z, KV.auszug_bauteile)
    print("WIEDERHOLSTREUUNG je Mass (Laeufe gleichen STL-Hashes, gepaarter Gewinn, gepoolt ueber Gruppen):")
    for f, w in W.items():
        print(f"  {f}: " + (f"sigma {w['sigma']:.4f} (m {w['m']}, max |d| {w['max']:.4f}, Paare {sorted({(p['a'] or '')[-6:] + '/' + (p['b'] or '')[-6:] for p in w['proben']})})" if w else "kein Paar gleichen Stands"))
    i = len(Z) - 1; j = vorlauf_anderer_stand(Z, i)
    E = dict(wiederholstreuung={f: ({k: v for k, v in w.items() if k != "proben"} if w else None) for f, w in W.items()})
    if j is None: print("kein Vorlauf mit anderem Stand"); return 3
    print(f"VERGLEICH {Z[j].get('lauf')} -> {Z[i].get('lauf')} (k x Streuung):")
    E["vergleich"] = dict(von=Z[j].get("lauf"), nach=Z[i].get("lauf"), seiten={}, bauteile={})
    for f in KV.FELDER_VERGLEICH:
        ga, gb = KV.auszug_seite(f)(Z[j]), KV.auszug_seite(f)(Z[i])
        for g in gb:
            if g not in ga: continue
            v = vergleich(ga[g], gb[g], W[f], pflicht_n=(f == "f1_fein")); E["vergleich"]["seiten"].setdefault(g, {})[f] = v
            print(f"  {g} {f}: {v['urteil']}" + (f" (d {v['delta']:+.4f}, Schwelle {v['schwelle']:.4f} = {v['k']} x {v['streuung']:.4f} [{v['quelle']}], n {v['n']})" if "schwelle" in v else f" ({v.get('grund')})"))
    ba, bb = KV.auszug_bauteile(Z[j]), KV.auszug_bauteile(Z[i])
    for nm in sorted(set(ba) | set(bb)):
        v = vergleich(ba.get(nm, (None, {})), bb.get(nm, (None, {})), W["bauteil_fein"], pflicht_n=True); E["vergleich"]["bauteile"][nm] = v
        print(f"  Bauteil {nm}: {v['urteil']}" + (f" (d {v['delta']:+.4f}, Schwelle {v['schwelle']:.4f}, n {v['n']})" if "schwelle" in v else f" ({v.get('grund')})"))
    zl, _ = zusammenfassen(E["vergleich"]["bauteile"]); print(zl); E["zeile"] = zl
    if a.json: json.dump(E, open(a.json, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
