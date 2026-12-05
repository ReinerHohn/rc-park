#!/usr/bin/env python3
"""tor88_zone_neu.py - Wiederholungsmessung TOR88 MIT NEUEM ZONENZUSCHNITT (05.12.2026): leitet die Zone mit dem aktuellen endmodell_tor.zonen_ableiten ab (u-Bereich aus
dem Elementtext), waehlt die Fotos fuer die NEUE Zone (fotos_je_zone, wie im Tor) und misst sie an mehreren STLs je mehrfach (Messung wie tools/versuche/tor88_89_wiederholung.py).
Aufruf (GPU, venv-seg): tor88_zone_neu.py <objekt.json> <daten> <zone> <aus.json> NAME=STL[*N] ...   (STL-Kette wie dort; Zone aus elemente.json des Objekts)"""
import sys, os, json, time
HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HIER); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import endmodell_tor as ET, tor88_89_wiederholung as W


def main():
    op, daten, zone, aus = sys.argv[1:5]; od = os.path.dirname(os.path.abspath(op)); obj = json.load(open(op))
    bbox, ztop = ET.modell_rahmen(sys.argv[5].split("=", 1)[1].split("*")[0], obj)
    Z = ET.zonen_ableiten(od, daten, bbox, ztop)
    if zone not in Z: print("Zone nicht abgeleitet:", zone, sorted(Z)[:10]); return 2
    FWI = {}; fotos = ET.fotos_je_zone(os.path.abspath(op), od, daten, {zone: Z[zone]}, 8, FWI)[zone]
    g = Z[zone]["geo"]; erg = dict(zone=zone, geo=g, fotos=fotos, u_quelle=Z[zone].get("u_quelle"), fotowahl=FWI.get(zone), laeufe=[])
    print(f"Zone {zone}: u {g['u0']:.2f}..{g['u1']:.2f} ({erg['u_quelle']}), {len(fotos)} Fotos", flush=True)
    for spec in sys.argv[5:]:
        name, stl = spec.split("=", 1); n = 1
        if "*" in stl: stl, n = stl.split("*"); n = int(n)
        for i in range(n):
            t0 = time.time(); r = W.messen(op, obj, zone, g, fotos, stl); r.update(name=name, wdh=i + 1, stl=stl, sek=round(time.time() - t0, 1))
            if r["praez"] is None: r["urteil"] = f"kein Urteil ({len(r['fotos_gut'] or [])} gute Fotos < 3, wie endmodell_tor: gelb, nicht rot)"
            erg["laeufe"].append(r)
            print(f"{name} #{i + 1}: praez {r['praez']} erfunden {r['erfunden']} tol {r['toleranz']} befunde {r['befunde']} fotos_gut {r['fotos_gut']} -> {r['urteil']}", flush=True)
            json.dump(erg, open(aus, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
