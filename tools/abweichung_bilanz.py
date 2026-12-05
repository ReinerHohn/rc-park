#!/usr/bin/env python3
"""abweichung_bilanz.py - KONVERGENZ-MESSGROESSE + ARBEITSLISTE aus audit/abweichungen.json (tools/abweichungsfinder.py) (05.12.2026,
Methode CLAUDE.md ganz oben, Nutzer 05.12.: "Der Abweichungsfinder ist der Motor der Schleife").
Verwandt: (wiederverwendet, nicht dupliziert) tools/abweichungsfinder.py (Flecken, Konstanten BUENDEL_M, Abdeckungskarte Element -> Befund-ids),
tools/ebenen_schleife.py (Flecken 'Form fehlt' als Arbeitsliste, Schluessel gerundet, nie zweimal derselbe verworfene Fleck), tools/auto_schleife.py
(Abnehmer: Pakete sind dort die ERSTE Quelle der Agentenauftraege). Nur Standardbibliothek (laeuft unter python3 -I wie auto_schleife).

1 BILANZ (Konvergenz-Messgroesse) je Lauf: Summe Schwere aller Flecken (ohne 'ungeprueft', die tragen Schwere 0 und sind Messluecken, kein Formfehler),
  Anzahl + Schwere je Art und je Seite, Anzahl ungepruefter Elemente, gemessene Fotos. Die Schwere des Finders ist schon je Fleck auf die Quote
  (Fotos mit Fleck / Fotos, die die Stelle sehen) normiert -> die Summe haengt nicht an der absoluten Fotozahl. Vergleichbar sind zwei Laeufe nur bei
  gleichen Finder-Konstanten (sonst misst ein anderes Lineal) - dann Urteil None statt Zahl.
  Urteil 'schlechter' = Summe Schwere steigt (Toleranz 0). ANNAHME: Toleranz 0, weil das Wiederholrauschen des Finders (gleiches STL zweimal) noch nicht
  gemessen ist; jeder Anstieg wird gemeldet, und die Zerlegung (neu/verschwunden/gleich) zeigt, ob es echte neue Flecken sind.
2 ABGLEICH Vorlauf -> Lauf je Fleck (gleiche Art): Kandidat, wenn 3D-Abstand der Mitten <= BUENDEL_M (Finder-eigene Definition 'derselbe Befund' ueber
  Fotos) ODER beide Mitten gegenseitig im Kasten des anderen liegen (+ Voxelrand BUENDEL_M/2 = Aufloesung der Finder-Mitte; grosse Flecken wandern
  mit ihrer Form). Paarung gierig nach Abstand, 1:1. -> gleich / neu / verschwunden; jeder Fleck traegt eine SPUR-id (Lauf#id der ersten Sichtung).
3 ARBEITSPAKETE: Flecken des Laufs (ohne 'ungeprueft') werden gebuendelt, wenn Fehlerfamilie (fehlt = fehlt_kante/fehlt_umriss, zuviel =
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
Test: tools/test_abweichung_bilanz.py (Attrappen, < 2 s)."""
import os, sys, json, math, time, hashlib, argparse

T = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(T)
AUS = os.environ.get("AUTO_SCHLEIFE_AUS", "/media/oem/scan/rc-park_daten/auto_schleife")
VERSUCHE_MAX = 2             # Memory feedback-vollautomatisch: 2 flache Laeufe = Methode wechseln
FAMILIE = {"fehlt_kante": "fehlt", "fehlt_umriss": "fehlt", "zuviel_kante": "zuviel", "zuviel_umriss": "zuviel", "versetzt": "versetzt"}


def verlauf_dir(objekt):
    d = os.path.join(AUS, "abweichung_verlauf", objekt); os.makedirs(d, exist_ok=True); return d


def buendel_m(d):
    """Identitaetsradius des Finders aus der Datei selbst (kein eigener Wert: ein anderes Lineal waere ein freier Faktor)."""
    v = (d.get("konstanten") or {}).get("BUENDEL_M")
    if not v: raise ValueError("abweichungen.json ohne konstanten.BUENDEL_M (Finder zu alt) - kein Abgleich moeglich")
    return float(v)


def flecken(d):
    """Formflecken (ohne 'ungeprueft' = Messluecke)."""
    return [b for b in d.get("befunde", []) if b.get("art") != "ungeprueft" and b.get("mitte")]


def bilanz(d):
    F = flecken(d); je_art, je_seite = {}, {}
    for b in F:
        for k, D in ((b["art"], je_art), (b.get("seite") or "?", je_seite)):
            e = D.setdefault(k, dict(n=0, schwere=0.0)); e["n"] += 1; e["schwere"] = round(e["schwere"] + float(b.get("schwere") or 0), 3)
    return dict(summe_schwere=round(sum(float(b.get("schwere") or 0) for b in F), 3), n_flecken=len(F), je_art=je_art, je_seite=je_seite,
                ungeprueft=sum(1 for b in d.get("befunde", []) if b.get("art") == "ungeprueft"),
                fotos_gemessen=d.get("fotos_gemessen"), konstanten=d.get("konstanten") or {})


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


def konvergenz_urteil(b0, b1):
    """-> (ok|None, text). None = nicht vergleichbar (anderes Lineal) oder kein Vorlauf."""
    if not b0: return None, "kein Vorlauf in der Verlaufsdatei"
    if (b0.get("konstanten") or {}) != (b1.get("konstanten") or {}): return None, "Finder-Konstanten geaendert - nicht vergleichbar"
    s0, s1 = b0["summe_schwere"], b1["summe_schwere"]
    t = f"Schwere {s0:.2f} -> {s1:.2f} ({s1 - s0:+.2f}), Flecken {b0['n_flecken']} -> {b1['n_flecken']}"
    return (s1 <= s0), (t if s1 <= s0 else "KONVERGENZ SCHLECHTER: " + t)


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
    n = len(F); eltern = list(range(n))
    def wurzel(i):
        while eltern[i] != i: eltern[i] = eltern[eltern[i]]; i = eltern[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            a, b = F[i], F[j]
            if FAMILIE.get(a["art"]) == FAMILIE.get(b["art"]) and a.get("seite") == b.get("seite") and _luecke(_kasten(a), _kasten(b)) <= bm:
                eltern[wurzel(i)] = wurzel(j)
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
                                    n_fotos=b.get("n_fotos"), quote=b.get("quote"), abweichung_m=b.get("abweichung_m"), bild=b.get("bild")) for b in g],
                      bilder=[b["bild"] for b in g if b.get("bild")], element=el[0] if el else None,
                      ohne_bauteil=not el, laeufe_gesehen=max(int(b.get("laeufe") or 1) for b in g),
                      versuche=len(tries), erschoepft=len(tries) >= VERSUCHE_MAX))
    P.sort(key=lambda p: (p["erschoepft"], -p["schwere"], -p["n_fotos"]))
    return P


def _hash(pfad):
    return hashlib.sha1(open(pfad, "rb").read()).hexdigest()[:16]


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


def fortschreiben(objekt, lauf, jpfad=None):
    """Lauf in den Verlauf eintragen (idempotent je Lauf). -> dict(bilanz, vorlauf, urteil, abgleich, pakete, frisch)."""
    jpfad = jpfad or os.path.join(R0, "modelle", objekt, "audit", "abweichungen.json")
    if not os.path.isfile(jpfad): return dict(fehler=f"{jpfad} fehlt - kein Abweichungsfinder in diesem Lauf")
    d = json.load(open(jpfad)); bm = buendel_m(d); vd = verlauf_dir(objekt); h = _hash(jpfad)
    V = _laden_verlauf(vd); i0 = next((i for i, e in enumerate(V) if e["lauf"] == lauf), None)     # erneut ausgewertet: Platz + Vorlauf bleiben
    vor = (V[i0 - 1] if i0 else None) if i0 is not None else (V[-1] if V else None)
    frisch = not (vor and vor.get("hash") == h)          # gleiche Datei wie im Vorlauf = Finder lief in diesem Lauf nicht (alte Kopie)
    F = [dict(b) for b in flecken(d)]
    alt = []
    if vor:
        try: alt = json.load(open(os.path.join(vd, f"{vor['lauf']}.json")))["flecken"]
        except (OSError, ValueError, KeyError): alt = []
    paare, neu_i, weg_i = abgleich(alt, F, bm)
    for i, j, _ in paare: F[j]["spur"] = alt[i].get("spur"); F[j]["laeufe"] = int(alt[i].get("laeufe") or 1) + 1
    for j in neu_i: F[j]["spur"] = f"{lauf}#{F[j].get('id')}"; F[j]["laeufe"] = 1
    B = bilanz(d); ok, txt = konvergenz_urteil(vor["bilanz"] if vor else None, B)
    ab = dict(gleich=len(paare), neu=len(neu_i), verschwunden=len(weg_i),
              schwere_neu=round(sum(float(F[j].get("schwere") or 0) for j in neu_i), 3),
              schwere_verschwunden=round(sum(float(alt[i].get("schwere") or 0) for i in weg_i), 3),
              schwere_gleich_vorher=round(sum(float(alt[i].get("schwere") or 0) for i, _, _ in paare), 3),
              schwere_gleich_nachher=round(sum(float(F[j].get("schwere") or 0) for _, j, _ in paare), 3),
              verschwunden_spuren=[alt[i].get("spur") for i in weg_i])
    P = pakete(F, bm, _element_je_befund(d), versuche_laden(objekt))
    E = dict(lauf=lauf, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), quelle=jpfad, hash=h, frisch=frisch, vorlauf=vor["lauf"] if vor else None,
             bilanz=B, konvergenz_ok=ok, konvergenz=txt, abgleich=ab, pakete_n=len(P), pakete_aktiv=sum(1 for p in P if not p["erschoepft"]))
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
        z.append(f"- {e['lauf']}: Schwere {b['summe_schwere']:.2f}, Flecken {b['n_flecken']} ({', '.join(f'{k} {v['n']}' for k, v in sorted(b['je_art'].items()))}), "
                 f"ungeprueft {b['ungeprueft']} | gegen {e.get('vorlauf') or '-'}: gleich {a['gleich']}, neu {a['neu']} (S {a['schwere_neu']}), "
                 f"verschwunden {a['verschwunden']} (S {a['schwere_verschwunden']}) | {e['konvergenz']}" + ("" if e.get("frisch", True) else " | NICHT FRISCH (gleiche Datei wie Vorlauf)"))
    return "\n".join(z) or "- (noch kein Lauf im Verlauf)"


def paket_text(p):
    el = p["element"] or ("OHNE Bauteil = fehlende Geometrie" if p["familie"] == "fehlt" else "ohne Bauteil")
    return (f"{p['id']} {'/'.join(p['arten'])} {p['seite']} Mitte ({p['mitte'][0]:.1f}, {p['mitte'][1]:.1f}, z {p['mitte'][2]:.1f}) S {p['schwere']:.2f}, "
            f"{len(p['flecken'])} Fleck(e), {p['n_fotos']} Fotos, Element {el}, Laeufe {p['laeufe_gesehen']}" + (" ERSCHOEPFT" if p["erschoepft"] else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["fortschreiben", "zeigen"]); ap.add_argument("--objekt", default="schwabentor-1122")
    ap.add_argument("--lauf"); ap.add_argument("--json"); ap.add_argument("--top", type=int, default=5); a = ap.parse_args(argv)
    if a.modus == "zeigen": print(verlauf_text(a.objekt, 50)); return 0
    if not a.lauf: print("--lauf fehlt"); return 2
    E = fortschreiben(a.objekt, a.lauf, a.json)
    if E.get("fehler"): print("FEHLER", E["fehler"]); return 2
    b = E["bilanz"]
    print(f"BILANZ {a.lauf}: Schwere {b['summe_schwere']}, Flecken {b['n_flecken']}, ungeprueft {b['ungeprueft']}, Fotos {b['fotos_gemessen']}")
    print("  je Art:  " + ", ".join(f"{k} {v['n']} (S {v['schwere']})" for k, v in sorted(b["je_art"].items())))
    print("  je Seite: " + ", ".join(f"{k} {v['n']} (S {v['schwere']})" for k, v in sorted(b["je_seite"].items())))
    print(f"ABGLEICH gegen {E['vorlauf']}: {E['abgleich']['gleich']} gleich, {E['abgleich']['neu']} neu, {E['abgleich']['verschwunden']} verschwunden | {E['konvergenz']}")
    print(f"PAKETE {E['pakete_n']} ({E['pakete_aktiv']} aktiv), Top {a.top}:")
    for p in E["pakete"][:a.top]: print("  " + paket_text(p))
    print(f"Verlauf: {verlauf_dir(a.objekt)}/verlauf.jsonl"); return 0


if __name__ == "__main__":
    sys.exit(main())
