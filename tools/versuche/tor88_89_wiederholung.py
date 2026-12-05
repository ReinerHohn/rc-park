#!/usr/bin/env python3
"""tor88_89_wiederholung.py - Wiederholungsmessung fuer Befund TOR88 (05.12.2026): misst EINE endmodell_tor-Zone (eingefrorene Geo + Fotos aus dem
Bestand) an mehreren STLs, je STL mehrfach, mit derselben Messung wie tools/endmodell_tor.py (bestand_tor.teile_ausschneiden + teil_fotoform + rueckprojektion.bauteil).
Frage: schwankt das Urteil bei GLEICHER Geometrie (Wiederholung) bzw. aendert es sich zwischen zwei Laeufen nur durch kleine Geometrieaenderung?
Aufruf (GPU, venv-seg): tor88_89_wiederholung.py <objekt.json> <bestand_endmodell_tor.json> <zone> <aus.json> NAME=STL[xN] ...
"""
import sys, os, json, time
HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HIER)
import bestand_tor as BT, rueckprojektion as RP, teil_fotoform as TF, pfade


def messen(op, obj, zone, geo, fotos, stl):
    with pfade.arbeitsordner("tor88_wdh_") as td:
        BT.teile_ausschneiden(stl, obj, {zone: dict(geo=geo)}, td)
        T = (TF.main([op, "--teile_dir", td, "--nur", zone, "--fotos", ",".join(fotos), "--stl", stl]) or {}).get("teile") or {}
    je = T.get(zone) or {}
    R = RP.bauteil(je)
    roh = {f: dict(praez=v.get("praez"), recall=v.get("recall"), mk_px=v.get("mk_px")) for f, v in je.items() if isinstance(v, dict) and "praez" in v}
    return dict(praez=R.get("praez"), erfunden=R.get("erfunden"), toleranz=R.get("toleranz"), befunde=R.get("befunde"), fotos_gut=R.get("fotos_gut"),
                je_foto=R.get("je_foto"), roh=roh, urteil=("BELEGT" if (R.get("praez") or 0) >= 0.5 and "erfunden" not in (R.get("befunde") or []) else "NICHT BELEGT"))


def main():
    op, bp, zone, aus = sys.argv[1:5]; obj = json.load(open(op)); B = json.load(open(bp))["zonen"][zone]
    erg = dict(zone=zone, geo=B["geo"], fotos=B["fotos"], laeufe=[])
    for spec in sys.argv[5:]:
        name, stl = spec.split("=", 1); n = 1
        if "*" in stl: stl, n = stl.split("*"); n = int(n)
        for i in range(n):
            t0 = time.time(); r = messen(op, obj, zone, B["geo"], B["fotos"], stl); r.update(name=name, wdh=i + 1, stl=stl, sek=round(time.time() - t0, 1))
            erg["laeufe"].append(r); print(f"{name} #{i + 1}: praez {r['praez']} erfunden {r['erfunden']} tol {r['toleranz']} befunde {r['befunde']} -> {r['urteil']}", flush=True)
            json.dump(erg, open(aus, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
