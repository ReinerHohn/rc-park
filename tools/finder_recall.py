#!/usr/bin/env python3
"""finder_recall.py - RECALL DES ABWEICHUNGSFINDERS je Lauf maschinell messen (08.12.2026).
WARUM: Methoden-Review 08.12. + Doku/projekt/kanten-messen/finder_recall.md: kein Befund in tools/befunde_status.json trug eine 3D-Koordinate,
der Recall (findet der Finder die bekannten Fehler?) war nur von Hand geschaetzt (6/11, Zonenkisten = ANNAHME). Jetzt: Befunde tragen optional
'ort' (Schema + Pruefung tools/befund_status.py ort_fehler), dieses Werkzeug zaehlt je Lauf gefunden / nicht gefunden.
TREFFERREGEL (Finder-eigene Identitaet, kein eigenes Lineal): ein Formfleck (art != 'ungeprueft', mit mitte) trifft den Befund, wenn
  ort.xyz:   |Fleckmitte - xyz| <= BUENDEL_M (aus konstanten der abweichungen.json; fehlt sie -> Fehler, nie still 0,8)
  ort.kiste: Fleckmitte liegt in der Kiste (min <= p <= max).
GEZAEHLT: Befunde desselben Objekts, nicht entschieden (gebaut/widerlegt zaehlen nicht: behobener Fehler darf nicht mehr gefunden werden).
  ohne ort -> 'ort fehlt' (eigene Zahl, nie still weggelassen). Recall = gefunden / mit_ort (None, wenn kein Befund einen ort hat).
ORT NUR MIT BEWEIS: ort_aus_fleck(befund_id, abweichungen.json, fleck_id) -> ort aus einem Fleck eines (frueheren) Finder-Laufs (Mitte, Seite,
  Datei, finder_version, stl_sha1); Foto-Triangulation (quelle foto_triangulation, beweis.fotos >= 2) wird von Hand mit dem Messwerkzeug
  eingetragen, nie aus dem Gedaechtnis. Nutzerhinweise gehoeren nicht in die Befundliste (Memory feedback-beobachtung-nur-als-abnahme).
Aufruf:
  python3 -I tools/finder_recall.py messen <abweichungen.json> [--objekt schwabentor-1122] [--lauf L] [--aus recall.json] [--laufbuch datei]
      -> recall.json (Standard: neben der abweichungen.json) + eine Zeile 'FINDER-RECALL ...' (stdout, mit --laufbuch angehaengt)
  python3 -I tools/finder_recall.py ort_setzen <befund_id> --abweichungen <abweichungen.json> --fleck <id> [--ersetzen]
rc 0 = gemessen/gesetzt, 2 = Eingabe fehlerhaft (Datei, BUENDEL_M, Fleck, Befund), 3 = ort vorhanden (ohne --ersetzen).
Test: tools/test_finder_recall.py (Attrappen, < 1 s). Verwandt: tools/abweichungsfinder.py (Quelle), tools/abweichung_bilanz.py (Konvergenz)."""
import os, sys, json, math, argparse, datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import befund_status as BS  # noqa: E402

ENTSCHIEDEN = BS.ENTSCHIEDEN


def buendel_m(A):
    v = (A.get("konstanten") or {}).get("BUENDEL_M")
    if not v: raise ValueError("abweichungen.json ohne konstanten.BUENDEL_M (Finder zu alt) - Recall nicht messbar")
    return float(v)


def formflecken(A):
    return [f for f in A.get("befunde", []) if f.get("art") != "ungeprueft" and f.get("mitte")]


def objekt_aus(A):
    """Objektname aus dem Pfad der objekt.json im Finderlauf (.../modelle/<objekt>/objekt.json)."""
    p = A.get("objekt") or ""
    return os.path.basename(os.path.dirname(p)) if p else None


def abstand_ort(ort, p):
    """3D-Abstand Fleckmitte -> ort (Kiste: 0 innen, sonst Abstand zur Kiste - nur zur Anzeige; Treffer bei Kiste = innen)."""
    if "xyz" in ort: return math.dist(ort["xyz"], p)
    k = ort["kiste"]
    return math.sqrt(sum(max(lo - x, 0, x - hi) ** 2 for x, lo, hi in zip(p, k["min"], k["max"])))


def trifft(ort, p, bm):
    return abstand_ort(ort, p) <= (bm if "xyz" in ort else 0.0)


def recall(A, d, objekt=None):
    """A = abweichungen.json (dict), d = befunde_status (dict) -> Ergebnis-dict (siehe Kopf)."""
    bm = buendel_m(A); obj = objekt or objekt_aus(A); F = formflecken(A)
    gef, nicht, fehlt, treffer = [], [], [], {}
    for b in d.get("befunde", []):
        if b.get("objekt") != obj or b.get("status") in ENTSCHIEDEN: continue
        o = b.get("ort")
        if not o: fehlt.append(b["id"]); continue
        if BS.ort_fehler(o): raise ValueError(f"{b['id']}: ort ungueltig: {BS.ort_fehler(o)}")
        best = min(((abstand_ort(o, f["mitte"]), f) for f in F), key=lambda t: t[0], default=(None, None))
        hits = [f for f in F if trifft(o, f["mitte"], bm)]
        if hits:
            f = min(hits, key=lambda f: abstand_ort(o, f["mitte"]))
            gef.append(b["id"]); treffer[b["id"]] = dict(fleck_id=f.get("id"), art=f.get("art"), abstand_m=round(abstand_ort(o, f["mitte"]), 3),
                                                         n_treffer=len(hits))
        else:
            nicht.append(dict(id=b["id"], text=(b.get("text") or "")[:100], naechster_fleck=best[1].get("id") if best[1] else None,
                              abstand_m=round(best[0], 3) if best[0] is not None else None))
    n = len(gef) + len(nicht)
    return dict(werkzeug="tools/finder_recall.py", objekt=obj, finder_version=A.get("finder_version"), stl_sha1=A.get("stl_sha1"),
                buendel_m=bm, formflecken=len(F), mit_ort=n, gefunden=gef, nicht_gefunden=nicht, treffer=treffer,
                ort_fehlt=len(fehlt), ort_fehlt_ids=fehlt, recall=round(len(gef) / n, 3) if n else None)


def zeile(R, lauf=None):
    r = "n/a" if R["recall"] is None else f"{100 * R['recall']:.0f} %"
    ng = ",".join(x["id"] for x in R["nicht_gefunden"]) or "-"
    return (f"FINDER-RECALL lauf={lauf or '?'} objekt={R['objekt']} {len(R['gefunden'])}/{R['mit_ort']} ({r}), ort fehlt {R['ort_fehlt']}, "
            f"nicht gefunden: {ng}, finder_version={R['finder_version']}")


def ort_aus_fleck(befund_id, abweichungen_json, fleck_id):
    """BEWEIS-ort aus einem Fleck eines Finder-Laufs -> ort-dict (Mitte des Flecks; Beweis = Datei, Fleck-ID, finder_version, stl_sha1).
    ValueError, wenn Fleck fehlt oder 'ungeprueft' (Messluecke ist kein Ort)."""
    A = json.load(open(abweichungen_json, encoding="utf-8"))
    f = next((x for x in A.get("befunde", []) if x.get("id") == fleck_id), None)
    if f is None: raise ValueError(f"{befund_id}: Fleck {fleck_id} nicht in {abweichungen_json}")
    if f.get("art") == "ungeprueft" or not f.get("mitte"): raise ValueError(f"{befund_id}: Fleck {fleck_id} ist {f.get('art')} / ohne mitte - kein Ort")
    o = dict(xyz=[round(float(x), 3) for x in f["mitte"]], seite=f.get("seite"), quelle="finder_fleck",
             beweis=dict(abweichungen=os.path.abspath(abweichungen_json), fleck_id=fleck_id, art=f.get("art"), schwere=f.get("schwere"),
                         bauteil=f.get("bauteil"), finder_version=A.get("finder_version"), stl_sha1=A.get("stl_sha1")),
             gesetzt=dt.date.today().isoformat())
    assert not BS.ort_fehler(o), BS.ort_fehler(o)
    return o


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("befehl", choices=("messen", "ort_setzen"))
    ap.add_argument("ziel", help="messen: abweichungen.json; ort_setzen: Befund-ID")
    ap.add_argument("--objekt"); ap.add_argument("--lauf"); ap.add_argument("--aus"); ap.add_argument("--laufbuch")
    ap.add_argument("--abweichungen"); ap.add_argument("--fleck", type=int); ap.add_argument("--ersetzen", action="store_true")
    a = ap.parse_args(argv)
    d = BS.laden()
    if a.befehl == "ort_setzen":
        b = next((x for x in d["befunde"] if x["id"] == a.ziel), None)
        if b is None or not a.abweichungen or a.fleck is None:
            print(f"Befund {a.ziel} unbekannt oder --abweichungen/--fleck fehlt"); return 2
        if b.get("ort") and not a.ersetzen:
            print(f"{a.ziel} hat schon ort ({b['ort'].get('quelle')}) - nur mit --ersetzen"); return 3
        try: o = ort_aus_fleck(a.ziel, a.abweichungen, a.fleck)
        except (OSError, ValueError) as ex: print(f"ort_setzen: {ex}"); return 2
        b["ort"] = o; b.setdefault("verlauf", []).append(f"{BS.jetzt()} ort <- Fleck {a.fleck} ({o['beweis']['finder_version']})")
        BS.speichern(d); print(f"{a.ziel}: ort {o['xyz']} {o['seite']} aus Fleck {a.fleck}"); return 0
    try:
        A = json.load(open(a.ziel, encoding="utf-8")); R = recall(A, d, a.objekt)
    except (OSError, ValueError) as ex:
        print(f"FINDER-RECALL FEHLER: {ex}"); return 2
    R["lauf"] = a.lauf; R["abweichungen"] = os.path.abspath(a.ziel); R["zeit"] = BS.jetzt()
    aus = a.aus or os.path.join(os.path.dirname(os.path.abspath(a.ziel)), "recall.json")
    with open(aus, "w", encoding="utf-8") as f: json.dump(R, f, ensure_ascii=False, indent=1)
    z = zeile(R, a.lauf); print(z); print(f"recall.json: {aus}")
    if a.laufbuch:
        with open(a.laufbuch, "a", encoding="utf-8") as f: f.write(f"- {BS.jetzt()} {z}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
