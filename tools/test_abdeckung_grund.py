#!/usr/bin/env python3
"""test_abdeckung_grund.py - ROT-Meldung von abdeckung_bauteils.urteilen nennt den ECHTEN Grund der fehlenden Messung (05.12.2026, rot_inventar 1204j
Klasse abdeckung_bauteile|balkenkopf_e#), < 2 s, nur CPU.

Aufruf: tools/py tools/test_abdeckung_grund.py   (rc 0 = gruen)
Befund: Zone balkenkopf_f01_z288-292 hatte n 7 Fotos, aber kein f1, weil rueckprojektion 'kein Urteil: 2 Blickrichtungen < 3' vergab. Die Meldung sagte
'< 3 gewerteten Fotos (7)' - widerspruechlich, versteckt die Ursache. Soll: Grund aus endmodell_tor.json (grund/urteil) in der Meldung; das ROT bleibt.
"""
import sys, os, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import abdeckung_bauteile as AB
from pfade import temp_ordner
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def main():
    geo = dict(art="fassade", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], u0=4.0, u1=4.8, w0=-0.5, w1=1.0, z0=28.8, z1=29.2)
    B = [dict(name="balkenkopf_e141", geo=dict(geo), herkunft="elemente.json#141: Balkenkopf")]
    d = temp_ordner("test_abdeckung_grund_"); mj = os.path.join(d, "endmodell_tor.json")
    json.dump(dict(zonen={"balkenkopf_f01_z288-292": dict(urteil="kein Urteil", n=7, n_gut=4, richtungen=2,
                                                          grund="2 Blickrichtungen < 3 (gute Fotos a, b, c, d)")}), open(mj, "w"))
    class A: dv = None; mess = mj; modell = None
    M = AB.mess_lesen(A)
    U = AB.urteilen(B, {"balkenkopf_f01_z288-292": dict(geo=dict(geo))}, M)
    e = U["bauteile"][0]; r = " | ".join(U["rot"])
    pruef(e["urteil"] == "ROT", f"Rot bleibt (ungemessen = ROT, nicht stummgeschaltet): {e['urteil']}")
    pruef("Blickrichtungen" in e.get("grund", "") and "Blickrichtungen" in r, f"Grund nennt die echte Ursache '2 Blickrichtungen < 3': {e.get('grund')}")
    pruef("gewerteten Fotos" not in r,f"keine widerspruechliche Aussage '< 3 gewerteten Fotos (7)': {r[:160]}")
    # Gegenprobe: wirklich zu wenige Fotos -> Meldung nennt die Fotozahl
    U2 = AB.urteilen(B, {"z": dict(geo=dict(geo))}, {"z": dict(f1=0.5, n=2)})
    pruef(U2["bauteile"][0]["urteil"] == "ROT" and "2 Fotos < 3" in U2["bauteile"][0]["grund"], f"ROT Gegenprobe n 2: Fotozahl genannt: {U2['bauteile'][0]['grund']}")
    U3 = AB.urteilen(B, {"z": dict(geo=dict(geo))}, {"z": dict(f1=0.5, n=7)})
    pruef(U3["bauteile"][0]["urteil"] != "ROT", f"ROT Gegenprobe gemessen (f1 0,5, n 7) ist nicht ROT: {U3['bauteile'][0]['urteil']}")
    print(f"test_abdeckung_grund: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
