#!/usr/bin/env python3
"""klick_arbeitsliste.py - ARBEITSLISTE fuer die Klick-Sammelseite (15.12.2026, Planschritt P-D, Zweig klick-sammlung-1215).
Liest die Finder-Flecken eines Laufs (finder/liste/abweichungen.json, Feld befunde) und das ROT-Inventar (audit/rot_inventar.json) und ordnet JEDEN Eintrag
einer Klick-Klasse zu (Regeltabelle REGELN unten = Daten, keine Sonderfaelle je Bauteil):
  a  Ecke/Anschlusskante fehlt oder falsch  -> Foto-Peilpunkt per Klick (Ecken-Seite, freier Punkt; Leser tools/klick_peilpunkte.py)
  b  Formvariante unklar                    -> Variantenbild + Wahl (tools/form_klickseite.py; Leser tools/form_wahl_lesen.py)
  c  Zaehlung/Lage (Fenster, Ziffern)       -> Lage per Klick (Ecken-Seite, freier Punkt auf die Mitte; Leser tools/klick_peilpunkte.py)
  d  fehlendes Foto / ungeprueft           -> nicht klickbar, nur Fotoauftrag
  e  Messartefakt / Ablaufbefund            -> kein Klick
Klickbar heisst: es gibt einen BESTEHENDEN Seitenbaustein fuer die Klasse (a/c: 3D-Ort des Flecks fuer die Fotowahl; b: form_klickseite kennt das Bauteil).
Schwere = Finder-Schwere (ROT-Eintraege ohne Schwere zaehlen 0, aber mit). Gestalt kommt hier nirgends her: Liste, keine Geometrie.

Aufruf: python3 -I tools/klick_arbeitsliste.py --finder <.../finder/liste/abweichungen.json> [--rot <.../audit/rot_inventar.json>] --aus <arbeitsliste.json> [--md <arbeitsliste.md>]
Test: tools/test_klick_sammlung.py. Doku: Doku/projekt/pipeline/klick_sammlung_1215/README.md
Verwandt: tools/klick_buendel.py, tools/abweichung_wahl.py, tools/nutzer_wahl.py"""
import argparse, json, os, re, sys

FORMAT = "klick_arbeitsliste_v1"
KLASSEN = {"a": "Ecke/Anschlusskante (Peilpunkt per Klick)", "b": "Formvariante (Variantenbild, Wahl)", "c": "Zaehlung/Lage (Mitte per Klick)",
           "d": "fehlendes Foto (nur Fotoauftrag)", "e": "Messartefakt/Ablaufbefund (kein Klick)"}
FORM_BAUTEILE = ("traufe", "umgang", "durchfahrt")   # Bauteile, fuer die tools/form_klickseite.py echte Varianten aus den Mess-JSONs anbietet
WENIG_FOTOS = 10      # Finder-Fleck auf der Raster-Steinoberflaeche (feinrelief) mit weniger Fotos = Messartefakt-Verdacht (Register: klick_arbeitsliste.WENIG_FOTOS)

# Regeltabelle: (Feld, Muster auf den kleingeschriebenen Bauteilnamen/Text, Klasse, Formfamilie, Grund). Erste passende Regel gilt.
REGELN = [
    ("bauteil", r"umgang|laufgang|galerie", "b", "umgang", "Umgang offen/geschlossen, Pfostenzahl"),
    ("bauteil", r"traufe|zeltdach|dachflaeche|traufkasten", "b", "traufe", "Traufkante: mehrere Sweep-Kandidaten"),
    ("bauteil", r"durchfahrt|bauteile/tor\b|torweg|innenform", "b", "durchfahrt", "Durchfahrt Gewoelbe/Decke/Stirn"),
    ("bauteil", r"ziffer", "c", None, "Ziffernlage"),
    ("bauteil", r"\buhr\b|^uhr", "b", "uhr", "Uhr: Ring/Wulst-Form"),
    ("bauteil", r"fenster|rundbogen|oeffnung", "c", None, "Fensterlage/-zahl"),
    ("bauteil", r"eckquader|ortstein|gesims|vorbau|laterne|rund|anschluss|treppe|kante|haube|helm", "a", None, "Kante/Ecke des Bauteils"),
]


def familie_aus_z(z, abdeckung):
    """Befund ohne Bauteil (z. B. rest_rueckschritt): Element der Finder-Abdeckung, dessen z-Bereich z enthaelt (kleinster Bereich zuerst)."""
    tr = [a for a in abdeckung or [] if a.get("z") and a["z"][0] - 0.5 <= z <= a["z"][1] + 0.5 and not str(a.get("element", "")).startswith("feinrelief")]
    tr.sort(key=lambda a: a["z"][1] - a["z"][0])
    return tr[0]["element"] if tr else ""


def regel(text):
    t = (text or "").lower()
    for feld, mu, k, fam, grund in REGELN:
        if re.search(mu, t): return k, fam, grund
    return None


def fleck_klasse(b, abdeckung=None):
    """Finder-Befund -> dict(klasse, familie, grund, bauteil)."""
    bt = b.get("bauteil") or familie_aus_z(float(b["mitte"][2]), abdeckung)
    if b.get("klasse") == "fremdobjekt" or b.get("art") in ("bildfest", "fremd_umriss"): return dict(klasse="e", familie=None, grund="Fremdobjekt/bildfest laut Finder", bauteil=bt)
    if b.get("klasse") == "ungeprueft" or b.get("art") == "ungeprueft": return dict(klasse="d", familie=None, grund="ungeprueft: zu wenige Fotos", bauteil=bt)
    if bt.startswith("feinrelief"):
        if int(b.get("n_fotos") or 0) < WENIG_FOTOS: return dict(klasse="e", familie=None, grund=f"Raster-Steinoberflaeche, nur {b.get('n_fotos')} Fotos", bauteil=bt)
        return dict(klasse="a", familie=None, grund="Kante in der Steinoberflaeche (Sockel/Stufe)", bauteil=bt)
    r = regel(bt)
    if r: return dict(klasse=r[0], familie=r[1], grund=r[2], bauteil=bt)
    return dict(klasse="a", familie=None, grund="Kante ohne Bauteilregel", bauteil=bt)


def rot_klasse(r):
    """ROT-Inventar-Eintrag -> dict(klasse, familie, grund, bauteil)."""
    typ = r.get("typ") or ""; sub = str(r.get("subjekt") or ""); txt = str(r.get("text") or "")
    if typ in ("hoehen_angleich", "quellen_veto", "eingabe_zaehlung"): return dict(klasse="e", familie=None, grund=f"Mess-/Ablaufbefund {typ}", bauteil=sub)
    if "KEIN URTEIL" in txt or "UNGEMESSEN" in txt: return dict(klasse="d", familie=None, grund="kein Urteil/ungemessen: Fotos fehlen", bauteil=sub)
    rg = regel(sub + " " + txt)
    if rg: return dict(klasse=rg[0], familie=rg[1], grund=rg[2], bauteil=sub)
    return dict(klasse="e", familie=None, grund=f"ROT ohne Bauteilregel ({typ})", bauteil=sub)


BAUTEIL_ORT = re.compile(r"BAUTEIL (\w+) (f\d\d) \((\w+), u ([+-]?[\d.]+), z ([\d.]+)")


def rot_ort(text, rahmen):
    """Bestand-Waechter-Zeile 'BAUTEIL fenster f03 (West, u +0.95, z 34.31, ...)' + Fassadenrahmen (audit/oeffnungen_auto.json: o, d je Fassade, u laeuft ab o
    laengs d; tools/bauteil_bestand_waechter.zeile) -> 3D-Mitte [x, y, z] oder None. Nur Ort fuer die Fotowahl, keine Gestalt."""
    m = BAUTEIL_ORT.search(text or "")
    if not m or not rahmen or m.group(2) not in rahmen: return None
    A = rahmen[m.group(2)]
    if not (isinstance(A, dict) and A.get("o") and A.get("d")): return None
    u, z = float(m.group(4)), float(m.group(5))
    return [round(A["o"][0] + u * A["d"][0], 3), round(A["o"][1] + u * A["d"][1], 3), round(z, 3)]


def klickbar(e):
    if e["klasse"] in ("a", "c"): return e.get("mitte") is not None
    if e["klasse"] == "b": return e.get("familie") in FORM_BAUTEILE
    return False


def erstellen(finder, rot=None, rahmen=None):
    eint = []
    ab = finder.get("abdeckung") or []
    for b in finder.get("befunde") or []:
        k = fleck_klasse(b, ab)
        eint.append(dict(quelle="finder", id=f"b{int(b['id']):03d}", art=b.get("art"), seite=b.get("seite"), schwere=round(float(b.get("schwere") or 0), 3),
                         mitte=[round(float(x), 3) for x in b["mitte"]], kasten=b.get("kasten"), gegenstueck=b.get("gegenstueck"), n_fotos=b.get("n_fotos"), bild=b.get("bild"), **k))
    for i, r in enumerate((rot or {}).get("eintraege") or (rot or {}).get("rot") or []):
        k = rot_klasse(r)
        eint.append(dict(quelle="rot", id=f"r{i:03d}", art=r.get("typ"), seite=None, schwere=0.0, mitte=rot_ort(str(r.get("text")), rahmen), text=str(r.get("text"))[:200], kennung=r.get("kennung"), **k))
    for e in eint: e["klickbar"] = klickbar(e)
    eint.sort(key=lambda e: (e["klasse"], -e["schwere"]))
    summe = {k: dict(name=v, n=sum(1 for e in eint if e["klasse"] == k), klickbar=sum(1 for e in eint if e["klasse"] == k and e["klickbar"]),
                     schwere=round(sum(e["schwere"] for e in eint if e["klasse"] == k), 2), schwere_klickbar=round(sum(e["schwere"] for e in eint if e["klasse"] == k and e["klickbar"]), 2)) for k, v in KLASSEN.items()}
    return dict(format=FORMAT, werkzeug="tools/klick_arbeitsliste.py", finder_stl_sha1=finder.get("stl_sha1"), finder_version=finder.get("finder_version"), klassen=summe, eintraege=eint)


def md(A, titel=""):
    z = [f"# Klick-Arbeitsliste {titel}".rstrip(), "", "Klassen (n / klickbar / Schwere / Schwere klickbar):"]
    for k, s in A["klassen"].items(): z.append(f"- {k} {s['name']}: {s['n']} / {s['klickbar']} / {s['schwere']} / {s['schwere_klickbar']}")
    z += ["", "Klickbare Eintraege nach Schwere (Klasse, id, Seite, z, Bauteil):"]
    for e in sorted([e for e in A["eintraege"] if e["klickbar"]], key=lambda e: -e["schwere"])[:40]:
        z.append(f"- {e['klasse']} {e['id']} {e.get('seite') or '-'} z {e['mitte'][2] if e.get('mitte') else '-'} S {e['schwere']} {e['bauteil'][:50]} ({e['grund']})")
    return "\n".join(z) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--finder", required=True); ap.add_argument("--rot"); ap.add_argument("--aus", required=True); ap.add_argument("--md"); ap.add_argument("--oeffnungen", help="audit/oeffnungen_auto.json (Fassadenrahmen o/d) fuer den Ort von Bestand-Zeilen")
    a = ap.parse_args(argv)
    A = erstellen(json.load(open(a.finder)), json.load(open(a.rot)) if a.rot and os.path.exists(a.rot) else None,
                  json.load(open(a.oeffnungen)) if a.oeffnungen and os.path.exists(a.oeffnungen) else None)
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(A, open(a.aus, "w"), indent=1, ensure_ascii=False)
    if a.md: open(a.md, "w").write(md(A, os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(a.finder)))))))
    for k, s in A["klassen"].items(): print(f"KLICK-ARBEITSLISTE {k}: {s['n']} Eintraege, {s['klickbar']} klickbar, Schwere {s['schwere']} (klickbar {s['schwere_klickbar']}) - {s['name']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
