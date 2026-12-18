#!/usr/bin/env python3
"""stufen_zeiten.py - Wanduhr je Kettenstufe + Cache-Wirksamkeit als Zahl (18.12.2026, Zweig wanduhr-stufen-1218).

Anlass: 'rc N (S s)' im Kettenlog ist Arbeitszeit, kurzkette.log ist durch das Fliessband NICHT chronologisch -> Gewinne von Cache/Vorziehen waren nicht belegbar.
Gesamtkette._lauf_einmal haengt je Stufe an den Schritt-Eintrag: mono0/mono1 (time.monotonic), start/ende_wall, faden ('haupt' | 'vorgezogen'),
cache_ergebnis ('TREFFER' | 'rechnen' | 'aus'), cache_klasse (Grund-Klasse), damals_s (Rechenzeit des Treffer-Eintrags). Am Laufende (abschluss) schreibt
`schreiben()` <laufordner>/stufen_zeiten.json und die Zeile
  WANDUHR gesamt X s, Hauptfaden gerechnet Y s, Cache-Treffer n (spart ca. Z s laut damals-gerechnet), Rechnungen m nach Grund: <Klasse>=<Anzahl>...
Nichts doppelt: Sekunden/rc kommen aus dem vorhandenen Schritt-Eintrag, Treffer-/Grund-Text aus den STUFEN-CACHE-Zeilen der Stufe (stufen_spur_cache.suchen).
Aufruf (Nachlesen): python3 -I tools/stufen_zeiten.py <stufen_zeiten.json>   -> Bilanzzeile.
Pruefung: kein_eintrag_pruefen(z) -> Warnzeile, wenn mehr als KEIN_EINTRAG_MAX_ANTEIL der cachefaehigen Stufen 'kein Eintrag' (Cache leer/Schluessel nie abgelegt) melden.
rc des Aufrufs: 0 Zeile gedruckt, 2 Datei unlesbar. Nie ein Kettenfehler: alles hier ist Messung."""
import json, os, re, sys

# ANNAHME (Register tools/schwellen_register.json): bei warmem Cache sind > 50 % 'kein Eintrag' ein Fehler im Ablegen/Schluessel, kein Kaltstart.
KEIN_EINTRAG_MAX_ANTEIL = 0.5

KLASSEN = (("anderer Befehl/Umgebung", "Befehl/Umgebung anders"), ("unbestaetigt", "In-place unbestaetigt"), ("In-place-Eingang", "In-place-Eingang geaendert"),
           ("Eingabe geaendert", "Eingabe geaendert"), ("Eingabe fehlt", "Eingabe fehlt"), ("gepruefte Datei", "Datei/Ordner geaendert"),
           ("neu vorhanden", "neu vorhanden"), ("Verzeichnisinhalt", "Verzeichnis geaendert"), ("gescheitert", "Pruefung gescheitert"))
KEIN_EINTRAG = "kein Eintrag"


def grund_klasse(gruende):
    """Liste/Text der Gruende aus stufen_spur_cache.suchen -> kurze Klasse. Leer = 'kein Eintrag' (nie fuer diese Stufe abgelegt)."""
    t = "; ".join(gruende) if isinstance(gruende, (list, tuple)) else (gruende or "")
    t = t.strip()
    if not t or t.startswith(KEIN_EINTRAG): return KEIN_EINTRAG
    for k, n in KLASSEN:
        if k in t: return n
    return "sonstiger Grund"


def zeitfelder(t0_mono, t0_wall, t1_mono, t1_wall, faden, cache_ergebnis, cache_klasse=None, damals_s=None):
    """-> dict fuer den Schritt-Eintrag (e.update)."""
    e = dict(mono0=round(t0_mono, 2), mono1=round(t1_mono, 2), start_wall=round(t0_wall, 1), ende_wall=round(t1_wall, 1), faden=faden, cache_ergebnis=cache_ergebnis)
    if cache_klasse: e["cache_klasse"] = cache_klasse
    if damals_s is not None: e["damals_s"] = damals_s
    return e


def zusammenfassen(schritte):
    """Schritte (nur mit mono0/mono1) -> dict mit Stufenliste und Bilanz."""
    S = [e for e in schritte if e.get("mono0") is not None and e.get("mono1") is not None]
    if not S: return dict(stufen=[], bilanz=dict(wanduhr_s=0, hauptfaden_gerechnet_s=0, treffer=0, gespart_s=0, rechnungen=0, gruende={}, cachefaehig=0, kein_eintrag=0))
    m0 = min(e["mono0"] for e in S); st = []
    for e in S:
        st.append(dict(stufe=e["stufe"], rc=e.get("rc"), start_s=round(e["mono0"] - m0, 1), ende_s=round(e["mono1"] - m0, 1), dauer_s=round(e["mono1"] - e["mono0"], 1),
                       arbeit_s=e.get("sekunden"), start_wall=e.get("start_wall"), ende_wall=e.get("ende_wall"), faden=e.get("faden"), cache=e.get("cache_ergebnis"),
                       cache_klasse=e.get("cache_klasse"), damals_s=e.get("damals_s")))
    gr = {}; tr = [x for x in st if x["cache"] == "TREFFER"]; re_ = [x for x in st if x["cache"] == "rechnen"]
    for x in re_: gr[x["cache_klasse"] or "ohne Klasse"] = gr.get(x["cache_klasse"] or "ohne Klasse", 0) + 1
    gespart = sum(max(0.0, (x["damals_s"] or 0) - x["dauer_s"]) for x in tr)
    haupt = sum(x["dauer_s"] for x in st if x["faden"] == "haupt" and x["cache"] != "TREFFER")
    b = dict(wanduhr_s=round(max(e["mono1"] for e in S) - m0), hauptfaden_gerechnet_s=round(haupt), treffer=len(tr), gespart_s=round(gespart), rechnungen=len(re_),
             gruende=gr, cachefaehig=len(tr) + len(re_), kein_eintrag=gr.get(KEIN_EINTRAG, 0))
    return dict(stufen=st, bilanz=b)


def zeile(z):
    b = z["bilanz"]
    g = ", ".join(f"{k}={n}" for k, n in sorted(b["gruende"].items(), key=lambda kv: -kv[1])) or "keine"
    return (f"WANDUHR gesamt {b['wanduhr_s']} s, Hauptfaden gerechnet {b['hauptfaden_gerechnet_s']} s, Cache-Treffer {b['treffer']} (spart ca. {b['gespart_s']} s laut damals-gerechnet), "
            f"Rechnungen {b['rechnungen']} nach Grund: {g}")


def kein_eintrag_pruefen(z, max_anteil=None, warm=True):
    """-> Warnzeile oder None. warm=False (bewusster Kaltstart, leerer Cache) -> nie Warnung."""
    b = z["bilanz"]; m = KEIN_EINTRAG_MAX_ANTEIL if max_anteil is None else max_anteil
    if not warm or not b["cachefaehig"]: return None
    a = b["kein_eintrag"] / b["cachefaehig"]
    return (f"STUFEN-ZEITEN WARNUNG: {b['kein_eintrag']} von {b['cachefaehig']} cachefaehigen Stufen ({a:.0%}) melden '{KEIN_EINTRAG}' ohne bekannten Grund (> {m:.0%}) - "
            "Cache wird nicht gefuellt oder Schluessel instabil") if a > m else None


def schreiben(ordner, schritte, log_zeile=print):
    """Am Laufende. -> Zusammenfassung (oder None). Nie ein Kettenfehler."""
    try:
        z = zusammenfassen(schritte)
        if not z["stufen"]: return None
        w = kein_eintrag_pruefen(z, warm=os.environ.get("RCPARK_STUFEN_ZEITEN_KALT") != "1"); z["warnung"] = w
        with open(os.path.join(ordner, "stufen_zeiten.json"), "w") as f: json.dump(z, f, ensure_ascii=False, indent=1)
        log_zeile(zeile(z))
        if w: log_zeile(w)
        return z
    except Exception as x:
        log_zeile(f"STUFEN-ZEITEN nicht geschrieben: {type(x).__name__} {x}"[:200]); return None


if __name__ == "__main__":
    try: z = json.load(open(sys.argv[1]))
    except Exception as x: print(f"unlesbar: {x}"); sys.exit(2)
    print(zeile(z)); sys.exit(0)
