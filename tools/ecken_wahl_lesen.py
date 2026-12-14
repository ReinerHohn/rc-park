#!/usr/bin/env python3
"""ecken_wahl_lesen.py <export.json> --aus <ecken_gewaehlt.json> - Rueckweg der Klickseite (tools/ecken_klickseite.py, 14.12.2026).
Liest den Export der Klickseite (Format ecken_wahl_v1), prueft ihn (Format, Punkt = 3 endliche Zahlen, >= 1 Klick mit Foto-Pruefsumme, Kandidat >= 1) und schreibt
eine Ecken-Datei {"quelle", "ecken": {NAME: {"punkt": [x,y,z], "gewaehlt": true, "kandidat": n, "verfahren", "klicks", "zeit"}}} fuer die Anschlussdach-Stufe.
Die Stufe (tools/anschlussdach_ecken.py) liest sie mit Schalter ANSCHLUSSDACH_ECKEN_WAHL=<pfad> / --ecken_wahl (Standard AUS, Doku/projekt/pipeline/ecken_gewaehlt_stufe_1214/README.md).
Optional keine_wahl (Namen) + keine_wahl_gruende {Ecke: "nicht_erkennbar"|"keine_wahl"} (Taste "Ecke nicht erkennbar"): Ecke bleibt ungewaehlt, kein Fehler, Ausgabe + Protokollzeile nennen den Grund.
Optional verworfen_fotos [{ecke, foto, foto_sha256}] (Taste "Foto taugt nicht") wird geprueft und durchgereicht (Ausgabe: verworfen_fotos); fehlt das Feld, ist es leer.
rc 0 geschrieben, 2 Export unbrauchbar (nichts geschrieben).
Verwandt: tools/ecken_klickseite.py, tools/anschlussdach_ecken.py, tools/test_ecken_klickseite.py"""
import sys, os, json, math, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FORMAT = "ecken_wahl_v1"


FREI_ABWEICHUNG_M = 0.001   # m: erlaubte Abweichung des gespeicherten freien Punkts gegen die Neuberechnung (Rundung/Browser-Gleitkomma); Arbeitswert (Register)


def _frei_pruefen(n, w):
    """Freier Punkt (Klickseite, Taste 'Kein Kandidat passt'): kein Kandidat, >= FREI_MIN_FOTOS verschiedene Fotos mit Kamera im Klick, Punkt aus den Klicks NEU gerechnet
    (ecken_klickseite.triangulieren, Tor Strahlwinkel + Reprojektion <= METER_TOR); weicht der gespeicherte Punkt > FREI_ABWEICHUNG_M ab oder ist das Tor nicht ok -> Fehler."""
    f = []
    if w.get("kandidat") is not None: return [f"Ecke {n}: freier Punkt darf keine Kandidatennummer tragen"]
    kl = w.get("klicks")
    if not (isinstance(kl, list) and kl and all(isinstance(k, dict) and isinstance(k.get("kamera"), dict) and isinstance(k.get("pixel_orig"), list) and len(k["pixel_orig"]) == 2 for k in kl)): return [f"Ecke {n}: freier Punkt: Klick ohne Kamera/Pixel (nicht nachrechenbar)"]
    if len({k.get("foto") for k in kl}) < len(kl): return [f"Ecke {n}: freier Punkt: zwei Klicks im selben Foto"]
    import numpy as np, ecken_klickseite as KS
    try: r = KS.triangulieren([k["kamera"] for k in kl], [k["pixel_orig"] for k in kl], [k["foto"] for k in kl])
    except (KeyError, TypeError, ValueError) as x: return [f"Ecke {n}: freier Punkt nicht nachrechenbar ({x})"]
    if not r["ok"]: return [f"Ecke {n}: freier Punkt unklar ({r['grund']})"]
    ab = float(np.linalg.norm(np.array(r["punkt"]) - np.array(w["punkt_m"], float)))
    if ab > FREI_ABWEICHUNG_M: f.append(f"Ecke {n}: freier Punkt weicht {ab:.4f} m von der Neuberechnung ab (> {FREI_ABWEICHUNG_M} m)")
    return f


def pruefen(d):
    """-> Liste Fehlertexte (leer = gut)."""
    f = []
    if not isinstance(d, dict) or d.get("format") != FORMAT: return [f"Format ist nicht {FORMAT}"]
    if not isinstance(d.get("wahlen"), list): return ["wahlen fehlt"]
    for w in d["wahlen"]:
        n = w.get("ecke", "?"); p = w.get("punkt_m")
        if not (isinstance(p, list) and len(p) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in p)): f.append(f"Ecke {n}: punkt_m ist kein 3D-Punkt")
        frei = w.get("verfahren") == "freier_punkt"
        if frei: f += _frei_pruefen(n, w)
        elif not (isinstance(w.get("kandidat"), int) and w["kandidat"] >= 1): f.append(f"Ecke {n}: kandidat fehlt")
        kl = w.get("klicks")
        if not (isinstance(kl, list) and kl and all(k.get("foto") and k.get("foto_sha256") and isinstance(k.get("pixel_orig"), list) and len(k["pixel_orig"]) == 2 for k in kl)): f.append(f"Ecke {n}: Klick/Foto-Pruefsumme fehlt")
    v = d.get("verworfen_fotos", [])
    if not isinstance(v, list) or not all(isinstance(x, dict) and x.get("ecke") and x.get("foto") for x in v): f.append("verworfen_fotos: Liste von {ecke, foto} erwartet")
    g = d.get("keine_wahl_gruende", {})
    if not isinstance(g, dict) or not all(isinstance(k, str) and isinstance(v, str) and v for k, v in g.items()): f.append("keine_wahl_gruende: Objekt {Ecke: Grund} erwartet")
    return f


def ecken_aus_export(d):
    """Geprueften Export (pruefen(d) leer) -> {NAME: {punkt, gewaehlt, kandidat, verfahren, zeit, klicks}} (auch von tools/ecken_wahl_zusammen.py genutzt)."""
    return {w["ecke"]: dict(punkt=[float(x) for x in w["punkt_m"]], gewaehlt=True, kandidat=w.get("kandidat"), verfahren=w.get("verfahren"), zeit=w.get("zeit"), klicks=w["klicks"]) for w in d["wahlen"]}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("export"); ap.add_argument("--aus", required=True)
    ap.add_argument("--beispiele", default=None, help="kantenpruefung.json der Seite: haengt je Wahl ein Richter-Beispiel (Kandidatenmerkmale + Wahl) an --beispiele-aus (JSONL)")
    ap.add_argument("--beispiele-aus", default=None); ap.add_argument("--quelle-art", default="unbekannt", help="mensch | skript | unbekannt (Herkunft der Wahl; nur mensch zaehlt als Pruefsatz)"); a = ap.parse_args(argv)
    try: d = json.load(open(a.export))
    except (OSError, ValueError) as x: print("ECKEN-WAHL FEHLER: nicht lesbar:", x); return 2
    f = pruefen(d)
    if f: print("ECKEN-WAHL FEHLER:", "; ".join(f)); return 2
    ecken = ecken_aus_export(d)
    json.dump(dict(quelle=dict(werkzeug="tools/ecken_wahl_lesen.py", export=os.path.basename(a.export), seite_id=d.get("seite_id"), kamera_bezug=d.get("kamera_bezug"), format=FORMAT),
                   ecken=ecken, keine_wahl=d.get("keine_wahl") or [], keine_wahl_gruende=d.get("keine_wahl_gruende") or {}, verworfen_fotos=d.get("verworfen_fotos") or []), open(a.aus, "w"), indent=1, ensure_ascii=False)
    if a.beispiele and a.beispiele_aus:
        import ecken_richter as ER
        n = ER.beispiele_anhaengen(d, json.load(open(a.beispiele)), a.beispiele_aus, a.quelle_art); print(f"RICHTER-BEISPIELE {n} angehaengt -> {a.beispiele_aus} (Herkunft {a.quelle_art})")
    print(f"ECKEN-WAHL {len(ecken)} Ecke(n) gewaehlt -> {a.aus}; ohne Wahl: {d.get('keine_wahl') or '-'}{(' Gruende ' + json.dumps(d.get('keine_wahl_gruende'), ensure_ascii=False) + ' (kein Fehler, Ecken bleiben ungewaehlt)') if d.get('keine_wahl_gruende') else ''}; Fotos 'taugt nicht': {len(d.get('verworfen_fotos') or [])}"); return 0


if __name__ == "__main__":
    sys.exit(main())
