#!/usr/bin/env python3
"""ecken_wahl_zusammen.py <datei1> <datei2> ... --aus <ecken_gewaehlt.json> - mehrere Klickseiten-Ergebnisse zu EINER Ecken-Datei vereinen (14.12.2026).
Eingaben: Exporte der Klickseite (Format ecken_wahl_v1, je Seite/Ecke einer) ODER bereits gelesene Ecken-Dateien (tools/ecken_wahl_lesen.py, Feld "ecken"), gemischt.
Gleiche Ecke mehrfach: derselbe Kandidat (gleiche Nummer, Punkte <= ecken_peilung.EINDEUTIG_M auseinander) -> Gegenprobe 'bestaetigt' {abstand_m, weitere_seiten}, Klicks vereint;
verschiedene Kandidaten -> ValueError / rc 2 (nie still ueberschreiben, nichts geschrieben). Ausgabe wie ecken_wahl_lesen plus quelle.quellen und je Ecke ggf. bestaetigt.
Die Stufe liest sie mit ANSCHLUSSDACH_ECKEN_WAHL (tools/anschlussdach_ecken.py). rc 0 geschrieben, 2 Eingabe unbrauchbar/Konflikt.
Verwandt: tools/ecken_wahl_lesen.py, tools/anschlussdach_ecken.py, tools/test_ecken_fotozahl.py, Doku/projekt/pipeline/ecken_gewaehlt_stufe_1214/regel_fotozahl.md"""
import sys, os, json, argparse
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ecken_wahl_lesen as EL

from ecken_peilung import EINDEUTIG_M   # 0,6 m (Register tools/schwellen_register.json): Kandidaten naeher als dies gelten als derselbe Punkt


def _als_ecken(d, name):
    """Export oder gelesene Datei -> (ecken, keine_wahl, verworfen, quelle-dict mit keine_wahl_gruende). ValueError bei Unbrauchbarem."""
    if isinstance(d, dict) and d.get("format") == EL.FORMAT:
        f = EL.pruefen(d)
        if f: raise ValueError(f"{name}: " + "; ".join(f))
        return EL.ecken_aus_export(d), list(d.get("keine_wahl") or []), list(d.get("verworfen_fotos") or []), dict(datei=name, seite_id=d.get("seite_id"), kamera_bezug=d.get("kamera_bezug"), art="export", gruende=dict(d.get("keine_wahl_gruende") or {}))
    if isinstance(d, dict) and isinstance(d.get("ecken"), dict):
        q = d.get("quelle") if isinstance(d.get("quelle"), dict) else {}
        return d["ecken"], list(d.get("keine_wahl") or []), list(d.get("verworfen_fotos") or []), dict(datei=name, seite_id=q.get("seite_id"), kamera_bezug=q.get("kamera_bezug"), art="gelesen", gruende=dict(d.get("keine_wahl_gruende") or {}))
    raise ValueError(f"{name}: weder Export {EL.FORMAT} noch Ecken-Datei (Feld 'ecken')")


def zusammen(eingaben, namen=None):
    """eingaben: Liste dicts (Export oder Ecken-Datei). -> (ecken-datei dict, meldungen). ValueError bei Konflikt."""
    namen = namen or [f"eingabe{i + 1}" for i in range(len(eingaben))]
    ecken = {}; keine = set(); verw = []; qs = []; meld = []; gruende = {}
    for d, n in zip(eingaben, namen):
        e, kw, vf, q = _als_ecken(d, n); qs.append(q); keine |= set(kw)
        for k_, g_ in q.get("gruende", {}).items():
            gruende[k_] = g_
            if g_ == "nicht_erkennbar": meld.append(f"Ecke {k_}: Grund nicht_erkennbar ({n}) - bleibt ungewaehlt, kein Fehler")
        for x in vf:
            if x not in verw: verw.append(x)
        for k, w in e.items():
            if k not in ecken: ecken[k] = json.loads(json.dumps(w)); continue
            a = ecken[k]
            if a.get("kandidat") != w.get("kandidat") and a.get("kandidat") is not None and w.get("kandidat") is not None: raise ValueError(f"Ecke {k}: verschiedene Kandidaten gewaehlt ({a.get('kandidat')} aus {a.get('_aus', qs[0]['datei'])} gegen {w.get('kandidat')} aus {n}) - nicht still ueberschrieben")
            ab = float(np.linalg.norm(np.array(a["punkt"], float) - np.array(w["punkt"], float)))
            frei = a.get("kandidat") is None or w.get("kandidat") is None     # freier Punkt (Taste 'Kein Kandidat passt') hat keine Nummer: nur der Abstand zaehlt
            if ab > EINDEUTIG_M and frei: raise ValueError(f"Ecke {k}: freier Punkt und {'freier Punkt' if a.get('kandidat') is None and w.get('kandidat') is None else 'Kandidat'} liegen {ab:.2f} m auseinander (> {EINDEUTIG_M} m) aus {n} - nicht still ueberschrieben")
            if ab > EINDEUTIG_M: raise ValueError(f"Ecke {k}: gleiche Kandidatennummer {w.get('kandidat')}, aber Punkte {ab:.2f} m auseinander (> {EINDEUTIG_M} m: andere Kandidatenliste?) aus {n}")
            b = a.setdefault("bestaetigt", dict(abstand_m=0.0, weitere_seiten=[]))
            b["abstand_m"] = round(max(b["abstand_m"], ab), 4); b["weitere_seiten"].append(q["seite_id"] or n)
            fo = {c.get("foto") for c in a["klicks"]}; a["klicks"] += [c for c in w["klicks"] if c.get("foto") not in fo]
            meld.append(f"Ecke {k}: Kandidat {w.get('kandidat')} doppelt gewaehlt -> bestaetigt (Abstand {ab:.3f} m)")
    keine -= set(ecken); gruende = {k: v for k, v in gruende.items() if k in keine}
    return dict(quelle=dict(werkzeug="tools/ecken_wahl_zusammen.py", quellen=qs, format=EL.FORMAT), ecken=ecken, keine_wahl=sorted(keine), keine_wahl_gruende=gruende, verworfen_fotos=verw), meld


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("dateien", nargs="+"); ap.add_argument("--aus", required=True); a = ap.parse_args(argv)
    try:
        ein = []
        for f in a.dateien:
            try: ein.append(json.load(open(f)))
            except (OSError, ValueError) as x: raise ValueError(f"{f}: nicht lesbar ({x})")
        d, meld = zusammen(ein, [os.path.basename(f) for f in a.dateien])
    except ValueError as x: print("ECKEN-WAHL-ZUSAMMEN FEHLER:", x); return 2
    json.dump(d, open(a.aus, "w"), indent=1, ensure_ascii=False)
    for m in meld: print("ECKEN-WAHL-ZUSAMMEN", m)
    print(f"ECKEN-WAHL-ZUSAMMEN {len(d['ecken'])} Ecke(n) {sorted(d['ecken'])} aus {len(a.dateien)} Datei(en) -> {a.aus}"); return 0


if __name__ == "__main__":
    sys.exit(main())
