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


TYPEN = {"mass_m": "m", "anzahl": "Stueck", "profil_m": "m"}   # Typfeld je Masslisten-Eintrag (setzt der ERZEUGER, nie aus dem Namen raten)


def zaehl_mehrheit(xs, k_min=3):
    """Zaehlregel (EINE Stelle, auch uhren_wandbild.haeufigster): haeufigster Wert, wenn er in >= k_min Fotos steht UND eindeutig ist;
    sonst gerundeter Median (halb auf gerade wie np.round; nie der kleinste Wert eines Gleichstands); < k_min Werte -> None."""
    xs = [int(round(float(x))) for x in xs]
    if len(xs) < k_min: return None
    c = {}
    for x in xs: c[x] = c.get(x, 0) + 1
    top = max(c.values()); w = [x for x, n in c.items() if n == top]
    if top >= k_min and len(w) == 1: return int(w[0])
    return int(round(statistics.median(xs)))


def _ganz(x):
    return x is not None and math.isfinite(x) and abs(x - round(x)) < 1e-9


def pruefe_messung(name, bauteil, modell, samples, art, druck_min_m, quelle, unsicherheit_m=0.0, typ="mass_m"):
    """typ 'mass_m' = Laenge/Koordinate in m (MAD-Regel); typ 'anzahl' = Zaehlgroesse in Stueck (ganzzahlig, Zaehlregel zaehl_mehrheit,
    ganzzahlige Toleranz floor(3*1,4826*MAD)). Fehlender/unbekannter Typ -> rot (der Erzeuger muss ihn setzen)."""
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
    einheit = TYPEN.get(typ)
    status = "gruen"; grund = ""; referenz = None; toleranz = None
    if typ is None:
        status, grund = "rot", "typ fehlt (Erzeuger setzt kein Typfeld mass_m|anzahl|profil_m) - Einheit unbekannt, wird nicht aus dem Namen geraten"
    elif einheit is None:
        status, grund = "rot", f"unbekannter typ {typ!r} (erlaubt: {', '.join(TYPEN)})"
    elif typ == "profil_m":
        status, grund = "rot", "Profil (Liste [s, b] in m) - das Tor hat noch keine Profilregel; nicht als Einzelmass gewertet"
    elif art not in ("exakt", "untergrenze"):
        status, grund = "rot", f"unbekannte Massart {art!r}"
    elif typ == "anzahl" and art != "exakt":
        status, grund = "rot", f"Zaehlgroesse mit Massart {art!r} - Anzahl wird nur exakt geprueft"
    elif modell_num is None:
        status, grund = "rot", "Modellmass fehlt"
    elif len(xs) < 3 or len({x["foto"] for x in gepruefte}) < 3:
        status, grund = "rot", f"nur {len(xs)} glaubwuerdige Werte aus {len(set(x['foto'] for x in gepruefte))} Fotos (mindestens 3 erforderlich)"
    elif typ == "anzahl" and not all(_ganz(x) for x in xs):
        status, grund = "rot", f"Zaehlgroesse: Fotowerte nicht ganzzahlig {xs} - Zaehlung kaputt"
    elif typ == "anzahl" and not _ganz(modell_num):
        status, grund = "rot", f"Zaehlgroesse: Modellwert {modell_num:g} nicht ganzzahlig"
    elif typ == "anzahl":
        referenz = zaehl_mehrheit(xs); toleranz = int(math.floor(3.0 * 1.4826 * mad + 1e-9)); ab = abs(int(round(modell_num)) - referenz)
        if ab > toleranz:
            status, grund = "rot", (f"Anzahl {int(round(modell_num))} Stueck weicht {ab} Stueck von der Fotozaehlung {referenz} Stueck ab "
                                    f"(> Toleranz {toleranz} Stueck = floor(3*1.4826*MAD))")
        else:
            grund = f"Anzahl {int(round(modell_num))} Stueck innerhalb {toleranz} Stueck der Fotozaehlung {referenz} Stueck"
    elif art == "untergrenze" and modell_num < max_ - 0.5 * druck_min_m:
        status, grund = "rot", f"Modell {modell_num:.4f} m liegt unter laengstem Fotowert {max_:.4f} m minus halbes Druckmindestmass {0.5 * druck_min_m:.4f} m"
    elif art == "exakt" and abs(modell_num - med) > max(3.0 * 1.4826 * mad, unsicherheit_m):
        status, grund = "rot", f"Abweichung {abs(modell_num - med):.6f} m > max(3*1.4826*MAD {3.0 * 1.4826 * mad:.6f} m, systematische Unsicherheit {unsicherheit_m:.6f} m)"
    elif art == "untergrenze":
        grund = "Modell erreicht laengsten glaubwuerdigen Fotowert innerhalb halben Druckmindestmasses"
    else:
        grund = "Modellmass liegt innerhalb 3*1.4826*MAD des Fotomedians"
    out = dict(bauteil=bauteil, mass=name, typ=typ, einheit=einheit or "?", wert_modell=modell_num, n=len(xs), median=med,
               max=max_, mad=mad, je_foto=werte, art=art, status=status, grund=grund, quelle=quelle)
    if typ == "anzahl": out.update(referenz=referenz, toleranz=toleranz)
    return out


def meldezeile(m):
    """Konsolenzeile je Messung - Werte immer mit der Einheit des Typs (m bzw. Stueck), nie Anzahl als Meter."""
    E = m.get("einheit") or "?"
    def f(x): return "None" if x is None else f"{x:g} {E}"
    z = (f"MASSLISTE {m['status'].upper()}: {m['bauteil']} {m['mass']} typ={m.get('typ')} art={m['art']} modell={f(m['wert_modell'])} "
         f"median={f(m['median'])} max={f(m['max'])} MAD={f(m['mad'])} n={m['n']}")
    if m.get("typ") == "anzahl": z += f" referenz={f(m.get('referenz'))} toleranz={f(m.get('toleranz'))}"
    return z + f" - {m['grund']}"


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
                r_ = pruefe_messung(name, bauteil, model, samples, art, druck_min_m, pfad, typ=M.get("typ"))   # typ setzt der Erzeuger (mass_m|anzahl)
                if r_["status"] == "rot" and M.get("fotoauftrag"):              # P-D 16.12.: Ursache + Fotoauftrag der Messung (z. B. Mond vom Minutenzeiger verdeckt) mitfuehren
                    r_.update(grund=r_["grund"] + f" - Ursache: {(M.get('verdeckung') or {}).get('grund', 'Messung')}; Fotoauftrag: {M['fotoauftrag']}",
                              fotoauftrag=M["fotoauftrag"], verdeckung=M.get("verdeckung"))
                out.append(r_)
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
            out.append(pruefe_messung(achse, bauteil, xyz[j], samples, "exakt", druck_min_m, pfad, unsich_z if achse == "z" else 0.0, typ="mass_m"))   # Punktkoordinaten in m
    return out, fehler


def pruefen(uhr_json=None, dach_json=None, druck_min_m=0.0696):
    messungen = []; fehler = []
    for fn, path in ((aus_uhr, uhr_json), (aus_dach, dach_json)):
        m, f = fn(path, druck_min_m); messungen.extend(m); fehler.extend(f)
    rot = [m for m in messungen if m["status"] == "rot"]
    return dict(schema="massliste_tor.v2", druckmindestmass_m=druck_min_m, geprueft=len(messungen), rot=len(rot) + len(fehler),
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
        print(meldezeile(m))
    for e in J["fehlend"]: print(f"MASSLISTE ROT: {e['bauteil']}: {e['grund']}")
    print(f"MASSLISTE TOR {J['status'].upper()}: {J['geprueft']} Masse, {J['rot']} rot -> {aus}")
    return 0 if J["status"] == "gruen" else 3


if __name__ == "__main__": sys.exit(main())
