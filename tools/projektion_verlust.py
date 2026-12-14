#!/usr/bin/env python3
"""projektion_verlust.py - Protokoll, wie viel die Reliefstufen den gemessenen Werten an Modellvorgaben aufzwingen (nur PROTOKOLL, aendert kein Ergebnis).

Verwandt: tools/relief_einsatz.py, tools/fassaden_kette.py (relief_roh), tools/projektion_verlust_lesen.py, Doku/projekt/pipeline/projektion_verlust_1214/README.md
Anlass: Klassen-Audit 14.12.2026 (audit_projektion_1214): relief_einsatz zieht den Ebenentrend ab und klemmt -0,08/+0,15 m, relief_roh setzt die Lage auf den LoD2-Grundkoerper;
der Verlust war nicht nachrechenbar. Hier: schreiben(npz_pfad, stufe, d) legt <npz ohne .npz>_projektion_verlust_<stufe>.json an und druckt EINE Logzeile
'PROJEKTIONSVERLUST <stufe> wand=.. trend_cm_je_m=.. klemm_anteil=..'. Abschalten (Beweis byte-identisch): RCPARK_OHNE_PROJEKTION_VERLUST=1.
Felder: wand, stufe, trend_cm_je_m [u, z], trend_hub_m (Ebenenhub ueber die Wand), offset_m (Ebenenabstand bzw. Vorstand), klemm_anteil, klemm_zellen, klemm_summe_m, klemm_max_m,
verlust_m (= max(trend_hub_m, |offset_m|, klemm_max_m); ANNAHME: Mass fuer die Warnliste, kein Tor).
"""
import os, json, numpy as np

SCHEMA = 1


def aktiv():
    return os.environ.get("RCPARK_OHNE_PROJEKTION_VERLUST") != "1"


def klemm_statistik(rel_vor, gueltig, klemme):
    """Zahl/Anteil der Zellen (nur gueltige), die np.clip(rel_vor, *klemme) begrenzt; Summe/Maximum des Klemmbetrags in m. Veraendert nichts."""
    r = np.asarray(rel_vor, np.float64)[np.asarray(gueltig, bool)]
    if r.size == 0: return dict(klemm_zellen=0, klemm_anteil=0.0, klemm_summe_m=0.0, klemm_max_m=0.0)
    b = np.maximum(klemme[0] - r, 0.0) + np.maximum(r - klemme[1], 0.0)
    n = int((b > 0).sum())
    return dict(klemm_zellen=n, klemm_anteil=round(n / r.size, 4), klemm_summe_m=round(float(b.sum()), 4), klemm_max_m=round(float(b.max()), 4))


def schreiben(npz_pfad, stufe, d):
    """d: trend_cm_je_m [u, z], trend_hub_m, offset_m, klemm_* (optional). Schreibt JSON + Logzeile; Fehler beim Schreiben melden, nie das Ergebnis stoeren."""
    if not aktiv(): return None
    d = dict(d); wand = os.path.splitext(os.path.basename(npz_pfad))[0]
    d.update(schema=SCHEMA, stufe=stufe, wand=wand)
    d.setdefault("klemm_anteil", 0.0); d.setdefault("klemm_zellen", 0); d.setdefault("klemm_summe_m", 0.0); d.setdefault("klemm_max_m", 0.0)
    d["verlust_m"] = round(max(float(d.get("trend_hub_m", 0.0)), abs(float(d.get("offset_m", 0.0))), float(d["klemm_max_m"])), 4)
    pf = os.path.splitext(npz_pfad)[0] + f"_projektion_verlust_{stufe}.json"
    try:
        with open(pf, "w") as f: json.dump(d, f, indent=1)
    except OSError as e:
        print(f"PROJEKTIONSVERLUST {stufe} wand={wand} SCHREIBFEHLER {e}"); return None
    tr = d.get("trend_cm_je_m", [0, 0])
    print(f"PROJEKTIONSVERLUST {stufe} wand={wand} trend_cm_je_m={tr[0]:+.1f},{tr[1]:+.1f} offset_m={float(d.get('offset_m', 0)):+.3f} klemm_anteil={d['klemm_anteil']:.4f} klemm_max_m={d['klemm_max_m']:.3f}")
    return pf
