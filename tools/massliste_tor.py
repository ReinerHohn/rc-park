#!/usr/bin/env python3
"""Ein generisches Foto-Maßlisten-Tor fuer V3-Punktmasse.

Liest je Foto gemessene Masse der Uhr (uhren_wandbild) und leave-one-camera-out
Schaetzungen der Dachpunkte (dach_punkte), bildet audit/massliste.json und liefert
rc 3 bei fehlendem/zu kleinem/abweichendem Modellmass.

Verwandt: tools/uhren_wandbild.py, tools/dach_punkte.py, tools/stufigkeit_tor.py
"""
import argparse
import json
import math
import os
import statistics
import sys


def _json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def druckmindestmass_m(root, h0=87.0):
    reg = _json(os.path.join(root, "tools", "schwellen_register.json"))["eintraege"]
    mm = float(reg["tools/stufigkeit_tor.py:D_MIN_H0_MM"]["wert"])
    return mm * h0 / 1000.0


def pruefe_messung(name, bauteil, modell, samples, art, druck_min_m, quelle, unsicherheit_m=0.0):
    try: modell_num = float(modell) if modell is not None else None
    except (TypeError, ValueError): modell_num = None
    if modell_num is not None and not math.isfinite(modell_num): modell_num = None
    werte = []
    for s in samples or []:
        if not isinstance(s, dict) or s.get("wert") is None:
            continue
        x = float(s["wert"])
        if math.isfinite(x):
            werte.append(dict(foto=str(s.get("foto", "unbekannt")), wert=x, glaubwuerdig=bool(s.get("glaubwuerdig", True))))
    gepruefte = [x for x in werte if art != "untergrenze" or x["glaubwuerdig"]]
    xs = [x["wert"] for x in gepruefte]
    med = statistics.median(xs) if xs else None
    mad = statistics.median([abs(x - med) for x in xs]) if xs else None
    max_ = max(xs) if xs else None
    stueck = bool(xs) and all(float(x).is_integer() for x in xs) and modell_num is not None and float(modell_num).is_integer() and max(xs) >= 1   # Stueckzahl statt Laenge
    grenze_einig = 0.5 if stueck else druck_min_m
    status = "gruen"; grund = ""
    if art not in ("exakt", "untergrenze"):
        status, grund = "rot", f"unbekannte Massart {art!r}"
    elif modell_num is None:
        status, grund = "rot", "Modellmass fehlt"
    elif len(xs) < 3 or len({x["foto"] for x in gepruefte}) < 3:
        status, grund = "rot", f"nur {len(xs)} glaubwuerdige Werte aus {len(set(x['foto'] for x in gepruefte))} Fotos (mindestens 3 erforderlich)"
    elif art == "untergrenze" and modell_num < max_ - 0.5 * druck_min_m:
        status, grund = "rot", f"Modell {modell_num:.4f} m liegt unter laengstem Fotowert {max_:.4f} m minus halbes Druckmindestmass {0.5 * druck_min_m:.4f} m"
    # 12.12.2026 KLASSE 'Tor weitet sich mit der Uneinigkeit' (Kurzkette 152822: Pfeillaenge Nord gruen bei Toleranz 1,5 m, Mondradius +-0,42 m): streuen die
    # Fotos weiter, als ein Unterschied im Druck sichtbar ist (Druckmindestmass; Stueckzahlen: halbes Stueck), ist das Mass NICHT GEMESSEN = rot
    # (Oberste Regel: Fotos uneinig -> Ursache klaeren). Eine belegte systematische Unsicherheit (unsicherheit_m, z. B. Traufecke) bleibt gueltige Toleranz.
    elif art == "exakt" and 3.0 * 1.4826 * mad > max(grenze_einig, unsicherheit_m):
        status, grund = "rot", (f"Fotos uneinig - nicht gemessen: Streuung 3*1.4826*MAD {3.0 * 1.4826 * mad:.4f} > {grenze_einig:.4f} "
                                f"({'halbes Stueck' if stueck else 'Druckmindestmass'}); Ursache klaeren oder Fotos nachliefern")
    elif art == "exakt" and abs(modell_num - med) > max(3.0 * 1.4826 * mad, unsicherheit_m):
        status, grund = "rot", f"Abweichung {abs(modell_num - med):.6f} m > max(3*1.4826*MAD {3.0 * 1.4826 * mad:.6f} m, systematische Unsicherheit {unsicherheit_m:.6f} m)"
    elif art == "untergrenze":
        grund = "Modell erreicht laengsten glaubwuerdigen Fotowert innerhalb halben Druckmindestmasses"
    else:
        grund = "Modellmass liegt innerhalb 3*1.4826*MAD des Fotomedians"
    return dict(bauteil=bauteil, mass=name, wert_modell=modell_num, n=len(xs), median=med,
                max=max_, mad=mad, je_foto=werte, art=art, status=status, grund=grund, quelle=quelle)


def _nested(d, path):
    for k in path.split("."):
        if not isinstance(d, dict): return None
        d = d.get(k)
    return d


def aus_uhr(pfad, druck_min_m):
    if not pfad or not os.path.isfile(pfad): return [], []
    daten = _json(pfad); out = []; fehler = []
    for fassade, F in daten.items():
        for i, U in enumerate(F.get("uhren", [])):
            bauteil = f"uhr:{fassade}:{i}"
            V = U.get("vektor")
            P = (V or {}).get("punkte") or {}
            W = P.get("werte") or {}
            if not W:
                fehler.append(dict(bauteil=bauteil, grund="keine vektor.punkte.werte; Zifferblatt-/Punktemessung fehlt")); continue
            for name, M in W.items():
                if not isinstance(M, dict): continue
                art = M.get("art")
                model = _nested(V or {}, name)
                if model is None and name.startswith("mond."): model = _nested((V or {}).get("zeiger") or {}, name)   # Mond haengt unter vektor.zeiger.mond
                samples = M.get("je_foto_daten")
                if samples is None:
                    # Lesekompatibilitaet fuer alte Auditdateien. Werte bleiben Foto-individuell,
                    # Fotoindex ist an die protokollierte Fotoserie gebunden.
                    fotos = P.get("fotos_gut") or []
                    samples = [dict(foto=(fotos[j].get("foto", j) if j < len(fotos) else j), wert=x)
                               for j, x in enumerate(M.get("je_foto") or [])]
                out.append(pruefe_messung(name, bauteil, model, samples, art, druck_min_m, pfad))
    return out, fehler


def aus_dach(pfad, druck_min_m):
    if not pfad or not os.path.isfile(pfad): return [], []
    daten = _json(pfad); out = []; fehler = []
    for i, E in enumerate(daten.get("ecken") or []):
        bauteil = f"dach:traufecke:{i}"
        if not E.get("gueltig"):
            fehler.append(dict(bauteil=bauteil, grund=E.get("grund") or "Fotomass ungueltig")); continue
        xyz = E.get("P")
        per_foto = E.get("punkte_je_foto") or []
        if not isinstance(xyz, (list, tuple)) or len(xyz) != 3:
            fehler.append(dict(bauteil=bauteil, grund="3D-Punkt fehlt")); continue
        if len(per_foto) < 3:
            fehler.append(dict(bauteil=bauteil, grund=f"nur {len(per_foto)} Leave-one-photo-out Schaetzungen")); continue
        # MAD misst nur die Streuung, nicht die Blickabhaengigkeit des Konturendes (dach_punkte): Ecken wurden auf die
        # Ausgleichsebene gelegt, weil Verwindung < Blickabhaengigkeit -> Tor darf nicht enger sein als diese Grenze (z).
        eb = daten.get("traufecken_ebene") or {}
        unsich_z = float(eb.get("grenze_m") or 0.0) if eb.get("angewandt") else 0.0
        for j, achse in enumerate(("x", "y", "z")):
            samples = [dict(foto=p.get("foto", k), wert=p.get("P", [None, None, None])[j]) for k, p in enumerate(per_foto)
                       if isinstance(p.get("P"), (list, tuple)) and len(p["P"]) == 3]
            out.append(pruefe_messung(achse, bauteil, xyz[j], samples, "exakt", druck_min_m, pfad, unsich_z if achse == "z" else 0.0))
    return out, fehler


def pruefen(uhr_json=None, dach_json=None, druck_min_m=0.0696):
    messungen = []; fehler = []
    for fn, path in ((aus_uhr, uhr_json), (aus_dach, dach_json)):
        m, f = fn(path, druck_min_m); messungen.extend(m); fehler.extend(f)
    rot = [m for m in messungen if m["status"] == "rot"]
    return dict(schema="massliste_tor.v1", druckmindestmass_m=druck_min_m, geprueft=len(messungen), rot=len(rot) + len(fehler),
                status="rot" if rot or fehler or not messungen else "gruen", messungen=messungen, fehlend=fehler)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("objekt", help="modelle/<objekt>/objekt.json")
    ap.add_argument("--uhr-json", default=None, help="audit/uhren_auto.json (Standard aus objekt.json-Ordner)")
    ap.add_argument("--dach-json", default=None, help="audit/dach_punkte.json (Standard aus objekt.json-Ordner)")
    ap.add_argument("--aus", default=None, help="Ausgabedatei (Standard audit/massliste.json)")
    a = ap.parse_args(argv)
    od = os.path.dirname(os.path.abspath(a.objekt)); au = os.path.join(od, "audit")
    uhr = a.uhr_json or os.path.join(au, "uhren_auto.json"); dach = a.dach_json or os.path.join(au, "dach_punkte.json")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try: D = druckmindestmass_m(root)
    except Exception as e: print(f"MASSLISTE TOR: Schwelle fehlt/ungueltig: {e}", file=sys.stderr); return 5
    J = pruefen(uhr if os.path.isfile(uhr) else None, dach if os.path.isfile(dach) else None, D)
    J["quellen"] = dict(uhr=uhr if os.path.isfile(uhr) else None, dach=dach if os.path.isfile(dach) else None)
    aus = a.aus or os.path.join(au, "massliste.json"); os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True)
    with open(aus, "w", encoding="utf-8") as f: json.dump(J, f, ensure_ascii=False, indent=1)
    for m in J["messungen"]:
        print(f"MASSLISTE {m['status'].upper()}: {m['bauteil']} {m['mass']} art={m['art']} modell={m['wert_modell']} median={m['median']} max={m['max']} MAD={m['mad']} n={m['n']} - {m['grund']}")
    for e in J["fehlend"]: print(f"MASSLISTE ROT: {e['bauteil']}: {e['grund']}")
    print(f"MASSLISTE TOR {J['status'].upper()}: {J['geprueft']} Masse, {J['rot']} rot -> {aus}")
    return 0 if J["status"] == "gruen" else 3


if __name__ == "__main__": sys.exit(main())
