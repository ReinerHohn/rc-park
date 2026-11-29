#!/usr/bin/env python3
"""test_zonen_namen.py - Fehlerklasse 'gleicher Zonenname, anderes Bauteil' (29.11.2026, fenster_f03 im dreiervergleich = Schlitzfenster z 10,8-12,2,
neben_detail_fenster_f03 des Teilbaus = Rundbogenfenster z 21,9-25,0). Prueft tools/zonen_namen_pruefen.py an nachgebauten Dateien beider Formate
(rot muss rot werden, gleich muss gruen bleiben) und - falls vorhanden - am echten Fall 085535 (muss KOLLISION melden). Nur CPU, < 1 s."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zonen_namen_pruefen as ZN

F = 0


def pruef(ok, txt):
    global F
    print(("  ok    " if ok else "  FEHLER ") + txt); F += 0 if ok else 1


with tempfile.TemporaryDirectory(dir="/media/oem/rcdaten/tmp" if os.path.isdir("/media/oem/rcdaten/tmp") else None) as d:
    nd = dict(bauteile=[dict(name="fenster_f03", art="fassade", fassade="f03", u=[-0.275, 2.515], z=[21.93, 25.03]),
                        dict(name="fenster_f01", art="fassade", fassade="f01", u=[-0.566, 0.314], z=[23.08, 25.44]),
                        dict(name="laterne", art="rund", achse=[0, 0], r=1.0, z=[30, 33])])
    zo = {"fenster_f03": dict(geo=dict(art="fassade", fassade="f03", u0=0.335, u1=1.485, z0=10.8, z1=12.23)),
          "fenster_f01": dict(geo=dict(art="fassade", fassade="f01", u0=-0.566, u1=0.314, z0=23.09, z1=24.37))}
    pa, pb = os.path.join(d, "neben_details.json"), os.path.join(d, "zonen.json")
    json.dump(nd, open(pa, "w")); json.dump(zo, open(pb, "w"))
    A, B = ZN.kaesten(pa), ZN.kaesten(pb)
    pruef(set(A) == {"fenster_f03", "fenster_f01"} and set(B) == set(A), "beide Formate gelesen, Rundteil ohne u/z uebergangen")
    gem, kol = ZN.kollisionen(A, B)
    pruef([k[0] for k in kol] == ["fenster_f03"], f"f03 (z 21,9-25,0 gegen 10,8-12,2) = KOLLISION, f01 (gleicher Kasten) nicht: {[k[0] for k in kol]}")
    pruef(ZN.main([pa, pb]) == 1, "rc 1 bei Kollision")
    zo["fenster_f03"]["geo"].update(u0=-0.2, u1=2.4, z0=22.0, z1=25.0); json.dump(zo, open(pb, "w"))
    pruef(ZN.main([pa, pb]) == 0, "rc 0, wenn alle gemeinsamen Namen denselben Kasten fuehren")
    zo["fenster_f03"]["geo"]["fassade"] = "f01"; json.dump(zo, open(pb, "w"))
    pruef(ZN.main([pa, pb]) == 1, "andere Fassade unter gleichem Namen = Kollision")

# echter Fall (nur wenn die Laufdateien noch da sind): Zonen des Dreiervergleichs gegen die Detailbilder des Teilbaus 085535
ZV = "/media/oem/rcdaten/tmp/agent_fenster_1129/dv/zonen.json"
NT = "/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/teil_rundbogenfenster_20261129_085535/repo/modelle/schwabentor-1122/audit/neben_details.json"
if os.path.exists(ZV) and os.path.exists(NT):
    gem, kol = ZN.kollisionen(ZN.kaesten(ZV), ZN.kaesten(NT))
    pruef("fenster_f03" in [k[0] for k in kol], f"echter Fall 29.11.: fenster_f03 als Kollision erkannt ({len(kol)} von {len(gem)} gemeinsamen Namen kollidieren)")
else:
    print("  (echter Fall 29.11. nicht mehr auf der Platte - nur nachgebaute Faelle)")

print(f"test_zonen_namen: {F} Fehler"); sys.exit(1 if F else 0)
