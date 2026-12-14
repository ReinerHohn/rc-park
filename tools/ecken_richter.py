"""ecken_richter.py - synthetischer RICHTER fuer die Ecken-Wahl (14.12.2026, Plan G1, Zweig richter-sim-1214).
Waehlt zwischen Kandidaten (Peilung/Linienschnitt) automatisch, wenn Foto-Kriterien eindeutig sind; sonst 'unsicher -> Mensch' (Klickseite).
Bausteine: (1) Fotokriterien je Kandidat (Kantenbeleg `ecken_kantenpruefung.relevanz_mass` je Foto, Mehrfoto-Einigkeit, Aufloesung, Peil-Stimmen),
(2) optional Vision-Urteil (lokales Qwen2.5-VL, nur als Zusatzmerkmal, nie allein), (3) Kalibrierung `kalibrieren` gegen Marken/Wahlen (Leave-one-out).
Gestalt nur aus Fotokanten: der Richter WAEHLT zwischen vorhandenen Kandidaten, er erzeugt keine Geometrie. Kein Eingriff in Kette/Modell.
Aufruf Kalibrierung: tools/py tools/ecken_richter.py kalibrieren --aus <json>   Richten: Funktion `richte(kandidaten)` bzw. CLI `richten --merkmale <json>`.
Doku: Doku/projekt/pipeline/ecken_richter_1214/README.md"""
import sys, os, json, math, argparse, base64, urllib.request
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

# Arbeitswerte (Register tools/schwellen_register.json, Klasse B/C; n klein -> ANNAHME)
GEW_KANTE = 0.50      # Gewicht Anteil Fotos mit Kante am Punkt (Mehrfoto-Einigkeit)
GEW_ZWEIT = 0.25      # Gewicht Zweitstaerke sqrt(l2) (Ecke statt nur Kante), normiert auf ZWEIT_REF
GEW_STAERKE = 0.15    # Gewicht Kantenstaerke, normiert auf STAERKE_REF
GEW_STIMMEN = 0.10    # Gewicht Peil-Stimmen (relativ zum besten Kandidaten)
GEW_VISION = 0.15     # nur wenn Vision-Urteil vorliegt (dann werden die anderen Gewichte mit 1/(1+GEW_VISION) skaliert)
ZWEIT_REF = 6.0       # Grauwert/Pixel, Referenz fuer Zweitstaerke (Kalibrierung: Median der Positiv-Marken, siehe Doku)
STAERKE_REF = 10.0
MARGE_MIN = 0.12      # Abstand Score bester - zweiter (0..1) fuer 'sicher'
KANTE_ANTEIL_MIN = 0.5  # der beste Kandidat muss in mindestens der Haelfte der brauchbaren Fotos an einer Kante liegen
FOTOS_MIN = 2         # brauchbare Fotos (hell/Spreizung ok)
SCORE_MIN = 0.35      # absoluter Mindestscore des Besten (sonst 'unsicher': alle Kandidaten schwach)


def _med(x):
    x = sorted(x); n = len(x)
    return 0.0 if not n else (x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2]))


def foto_mass_an_punkt(gray, u, v, sf=1.0):
    """Relevanzmass (ecken_kantenpruefung.relevanz_mass) an EINEM Punkt (u, v in Pixeln des Graubilds; sf = Bildpixel je Kamerapixel) + brauchbar/Grund."""
    import ecken_kantenpruefung as KP
    m = KP.relevanz_mass(gray, [(u, v)], sf); ok, grund = KP.relevanz_urteil(m)
    brauchbar = m["hell"] >= KP.HELL_MIN and m["spreizung"] >= KP.SPREIZ_MIN
    return dict(hell=round(m["hell"], 1), spreizung=round(m["spreizung"], 1), staerke=round(m["staerke_mittel"], 3), zweit=round(m["zweit_mittel"], 3),
                kante_skalen=m["kante_skalen"], kante=bool(ok), brauchbar=bool(brauchbar), grund=grund)


def merkmale(je_foto, stimmen=None, stimmen_max=None, vision=None):
    """je_foto: Liste von foto_mass_an_punkt-dicts eines Kandidaten (optional mit 'px_je_tor'). -> Merkmale (alle 0..1 ausser Mediane)."""
    br = [m for m in je_foto if m.get("brauchbar", True)]
    n = len(br)
    kante = sum(1 for m in br if m.get("kante")) / n if n else 0.0
    d = dict(n_fotos=len(je_foto), n_brauchbar=n, kante_anteil=kante, zweit_med=_med([m["zweit"] for m in br]), staerke_med=_med([m["staerke"] for m in br]),
             stimmen_rel=(float(stimmen) / stimmen_max) if (stimmen is not None and stimmen_max) else None, vision=vision)
    return d


def score(m):
    """Score 0..1 aus Merkmalen (Gewichte = ANNAHME, nicht gefittet - n zu klein; `kalibrieren` prueft nur)."""
    clip = lambda x: max(0.0, min(1.0, x))
    teile = [(GEW_KANTE, clip(m["kante_anteil"])), (GEW_ZWEIT, clip(m["zweit_med"] / ZWEIT_REF)), (GEW_STAERKE, clip(m["staerke_med"] / STAERKE_REF))]
    if m.get("stimmen_rel") is not None: teile.append((GEW_STIMMEN, clip(m["stimmen_rel"])))
    if m.get("vision") is not None: teile.append((GEW_VISION, clip(m["vision"])))
    w = sum(g for g, _ in teile)
    return sum(g * x for g, x in teile) / w if w else 0.0


def richte(kandidaten, marge_min=MARGE_MIN, score_min=SCORE_MIN, kante_min=KANTE_ANTEIL_MIN, fotos_min=FOTOS_MIN):
    """kandidaten: Liste von Merkmal-dicts (aus `merkmale`). -> dict(entscheid 'auto'|'unsicher', gewaehlt Index oder None, konfidenz, scores, grund).
    'auto' nur, wenn der Beste (a) >= fotos_min brauchbare Fotos hat, (b) in >= kante_min der Fotos an einer Kante liegt, (c) Score >= score_min,
    (d) Abstand zum Zweiten >= marge_min. Jede Verweigerung nennt ihren Grund (nie still)."""
    if not kandidaten: return dict(entscheid="unsicher", gewaehlt=None, konfidenz=0.0, scores=[], grund="kein Kandidat")
    sc = [score(m) for m in kandidaten]; ordn = sorted(range(len(sc)), key=lambda i: -sc[i]); b = ordn[0]; mb = kandidaten[b]
    zweit = sc[ordn[1]] if len(ordn) > 1 else 0.0; marge = sc[b] - zweit
    konf = max(0.0, min(1.0, marge / max(1e-9, 2 * marge_min))) * (1.0 if len(ordn) > 1 else 0.7)
    grund = ""
    if mb["n_brauchbar"] < fotos_min: grund = f"zu wenig brauchbare Fotos ({mb['n_brauchbar']} < {fotos_min})"
    elif mb["kante_anteil"] < kante_min: grund = f"bester Kandidat nicht an Kante (Anteil {mb['kante_anteil']:.2f} < {kante_min})"
    elif sc[b] < score_min: grund = f"bester Score {sc[b]:.2f} < {score_min} (alle Kandidaten schwach)"
    elif len(ordn) > 1 and marge < marge_min: grund = f"Abstand bester/zweiter {marge:.2f} < {marge_min} (nicht trennbar)"
    return dict(entscheid="unsicher" if grund else "auto", gewaehlt=None if grund else b, bester=b, konfidenz=round(konf, 3), marge=round(marge, 3),
                scores=[round(s, 3) for s in sc], grund=grund or "eindeutig")


def vision_merkmal(bild_pfad, frage="Liegt die Mitte des roten Kreises genau auf der Ecke, an der Dachkante und Wand zusammentreffen? Antworte nur ja oder nein.",
                   timeout=120, modell="qwen2.5vl:7b"):
    """Optionales Zusatzmerkmal 0..1 aus dem lokalen Vision-Modell (tools/lokal_llm.sh; Server nur wenn GPU frei, nie neben der Kette).
    Ohne laufenden Server -> None (kein Fehler, Richter funktioniert ohne). ANNAHME: kleines Modell verlaesst sich auf Bildeindruck, kein alleiniger Richter (Gewicht GEW_VISION)."""
    host = os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")
    try:
        b64 = base64.b64encode(open(bild_pfad, "rb").read()).decode()
        r = urllib.request.Request(f"http://{host}/api/chat", json.dumps(dict(model=modell, stream=False, messages=[dict(role="user", content=frage, images=[b64])])).encode(),
                                   {"Content-Type": "application/json"})
        t = json.load(urllib.request.urlopen(r, timeout=timeout))["message"]["content"].strip().lower()
    except Exception:
        return None
    return 1.0 if t.startswith("ja") else (0.0 if t.startswith("nein") else None)


# ---------------- Kalibrierung / Pruefsatz -----------------
def auc(pos, neg):
    """Wahrscheinlichkeit, dass ein Positiv hoeher scort als ein Negativ (Ties 0,5)."""
    if not pos or not neg: return None
    s = sum((1.0 if p > q else 0.5 if p == q else 0.0) for p in pos for q in neg); return s / (len(pos) * len(neg))


def schwelle_waehlen(pos, neg):
    """Schwelle mit bester ausgewogener Trefferquote (Mittelwert Sensitivitaet/Spezifitaet) auf pos/neg; Mitte zwischen Nachbarwerten."""
    alle = sorted(set(pos + neg)); best = (-1, 0.5)
    kand = [alle[0] - 1e-6] + [0.5 * (a + b) for a, b in zip(alle, alle[1:])] + [alle[-1] + 1e-6]
    for t in kand:
        se = sum(p > t for p in pos) / len(pos); sp = sum(q <= t for q in neg) / len(neg); ba = 0.5 * (se + sp)
        if ba > best[0]: best = (ba, t)
    return best[1]


def leave_one_out(pos, neg):
    """Je Stelle die Schwelle OHNE sie waehlen und sie damit urteilen. -> dict(treffer_pos, n_pos, treffer_neg, n_neg, fehler [(art, index, wert, schwelle)])."""
    tp = tn = 0; fehler = []
    for i, p in enumerate(pos):
        t = schwelle_waehlen(pos[:i] + pos[i + 1:], neg)
        if p > t: tp += 1
        else: fehler.append(("pos", i, p, t))
    for i, q in enumerate(neg):
        t = schwelle_waehlen(pos, neg[:i] + neg[i + 1:])
        if q <= t: tn += 1
        else: fehler.append(("neg", i, q, t))
    return dict(treffer_pos=tp, n_pos=len(pos), treffer_neg=tn, n_neg=len(neg), fehler=fehler)


def wilson(k, n, z=1.96):
    """95-%-Wilson-Intervall der Trefferquote k/n (ehrliche Unsicherheit bei kleinem n)."""
    if n == 0: return (0.0, 1.0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def aus_kantenpruefung(kand, stimmen_max):
    """Eintrag aus kantenpruefung.json (`ecken_kantenpruefung.pruefe_ecke`) -> Merkmale. Zweitstaerke = staerke*sqrt((1-koh)/(1+koh)) (wie relevanz_mass, 25-px-Skala)."""
    je = [dict(staerke=m["staerke"], zweit=m["staerke"] * math.sqrt((1 - m["kohaerenz"]) / (1 + m["kohaerenz"])), kante=bool(m["kante"]), brauchbar=not m.get("am_rand")) for m in kand["je_foto"]]
    return merkmale(je, stimmen=kand.get("stimmen"), stimmen_max=stimmen_max)


def wahl_beispiel(kandidaten_merkmale, kandidat_gewaehlt, bezug="", quelle="", ecke=""):
    """Ein Trainings-/Pruefbeispiel (Kandidatenmerkmale + Menschenwahl) fuer die Sammlung; Format `richter_beispiel_v1` (an den Klickexport anhaengbar)."""
    return dict(format="richter_beispiel_v1", ecke=ecke, kamera_bezug=bezug, quelle=quelle, kandidaten=kandidaten_merkmale, gewaehlt=kandidat_gewaehlt,
                richter=richte(kandidaten_merkmale))


def beispiele_anhaengen(export, kantenpruefung, pfad_jsonl, quelle_art="unbekannt"):
    """Je Wahl mit Kandidatennummer des Exports ein Beispiel (Kandidatenmerkmale aus kantenpruefung.json + Wahl + Herkunft `quelle_art`) an eine JSONL-Datei haengen.
    Freie Punkte (kandidat None) und Ecken ohne Kantenpruefung werden uebersprungen (nicht still: Rueckgabe = Anzahl angehaengt). -> n"""
    n = 0
    with open(pfad_jsonl, "a") as f:
        for w in export.get("wahlen", []):
            e = (kantenpruefung.get("ecken") or {}).get(w["ecke"])
            if not e or w.get("kandidat") is None: continue
            ks = e["kandidaten"]
            # Kandidatennummer ist SEITENabhaengig (R10 Kand. 1 = Kantenpruefung R4 Kand. 2): Kandidat = der Punkt der Wahl (<= 5 mm), nie die Nummer
            ab = [max(abs(a - b) for a, b in zip(k["punkt"], w["punkt_m"])) for k in ks]; i = min(range(len(ks)), key=lambda j: ab[j])
            if ab[i] > 0.005: continue
            smax = max((k.get("stimmen") or 0) for k in ks) or None
            b = wahl_beispiel([aus_kantenpruefung(k, smax) for k in ks], i, export.get("kamera_bezug", ""), quelle_art, w["ecke"])
            b["quelle_art"] = quelle_art; b["seite_id"] = export.get("seite_id"); f.write(json.dumps(b, ensure_ascii=False) + "\n"); n += 1
    return n


def beispiele_auswerten(beispiele):
    """Pruefsatz aus Beispielen mit Menschenwahl -> dict(n, auto, auto_richtig, unsicher, falsch_auto [..]). Nur Beispiele mit gewaehlt != None zaehlen."""
    n = auto = ok = uns = 0; falsch = []
    for b in beispiele:
        if b.get("gewaehlt") is None: continue
        n += 1; r = richte(b["kandidaten"])
        if r["entscheid"] == "unsicher": uns += 1; continue
        auto += 1
        if r["gewaehlt"] == b["gewaehlt"]: ok += 1
        else: falsch.append(dict(ecke=b.get("ecke"), richter=r["gewaehlt"], mensch=b["gewaehlt"], konfidenz=r["konfidenz"]))
    return dict(n=n, auto=auto, auto_richtig=ok, unsicher=uns, falsch_auto=falsch)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("richten"); r.add_argument("--merkmale", required=True, help="JSON: Liste von Merkmal-dicts")
    k = sub.add_parser("kalibrieren"); k.add_argument("--aus", default=None)
    a = ap.parse_args(argv)
    if a.cmd == "richten":
        res = richte(json.load(open(a.merkmale))); print(json.dumps(res, ensure_ascii=False)); return 0 if res["entscheid"] == "auto" else 3
    if a.cmd == "kalibrieren":
        import ecken_richter_kalibrierung as KAL
        return KAL.main(a.aus)
    ap.print_help(); return 2


if __name__ == "__main__":
    sys.exit(main())
