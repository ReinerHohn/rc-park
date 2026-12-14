#!/usr/bin/env python3
"""test_ecken_wahl_stufe.py - Schalter ANSCHLUSSDACH_ECKEN_WAHL der Anschlussdach-Stufe (14.12.2026): gewaehlte Ecken (Klickseite) ersetzen die Peilung.
Synthetisch (< 5 s). rc 0 alles gruen.
Verwandt: tools/anschlussdach_ecken.py, tools/ecken_wahl_lesen.py, Doku/projekt/pipeline/ecken_gewaehlt_stufe_1214/README.md"""
import sys, os, json, tempfile
import numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import anschlussdach_ecken as AE

_anw = AE.anwenden   # seit 14.12.2026 (regel_fotozahl.md) zaehlt die Stufe stuetzende Fotos; Fotozahl-Faelle: tools/test_ecken_fotozahl.py. Hier: 5 stuetzende Fotos je gewaehlte Ecke.
AE.anwenden = lambda *a, **kw: _anw(*a, **{**dict(stuetz_fn=lambda k_, p_: [dict(foto=f"s{i}", px=3.0, m=0.05) for i in range(5)]), **kw})
FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)

def hyp():
    prof = [[10.0, 1.9], [12.0, 0.1]]
    return dict(rund_id="t0", achse=[0.0, 8.5], wand=dict(fuss=[0.0, 10.0], d=[0.0, 1.0], e=[1.0, 0.0], abstand=1.5), raster=dict(z_B=[11.0, 12.4], z_E=[9.9, 10.9]),
                kegel=dict(z_traufe=10.0, r_traufe=1.9, z_spitze=12.0, profil=prof), schaft_profil=[[0.0, 1.9], [9.9, 1.9]], z_B=11.8, gueltig=False, grund="Seite R: nur 2 Fotos",
                punkte=dict(L=[-1.2, 10.0, 10.6], B=[0.0, 10.0, 11.8], R=[1.5, 10.0, 10.4]), seiten=dict(L=dict(w=1.2, z_E=10.6), R=dict(w=1.5, z_E=10.4)))

def pg(punkt, n=8): return dict(gueltig=True, grund="ok", punkt=punkt, n_fotos=n, spreizung_grad=60.0, fehler_px_median=3.0, zufall=dict(z=7.0), fotos=[dict(foto=f"f{i}") for i in range(n)])
def pu(grund): return dict(gueltig=False, grund=grund, punkt=None, n_fotos=0, spreizung_grad=0.0, fehler_px_median=None, fotos=[])
def peil(d): return lambda k, E_: (d[k], [])
def wahl(**kw): return dict(ecken={k: dict(punkt=p, gewaehlt=True, kandidat=2, klicks=[dict(foto="fa", pixel_orig=[100.0, 100.0], foto_sha256="x")]) for k, p in kw.items()})

# S1 R gewaehlt, L Peilung gueltig, R-Peilung ungueltig -> gueltig, R = Wahl, Quelle protokolliert
E = hyp(); AE.anwenden(E, "", "", peil=peil(dict(L=pg([-1.3, 10.1, 10.55]), R=pu("mehrdeutig"), B=pu("mehrdeutig"))), ecken_wahl=wahl(R=[1.7, 10.0, 10.2]))
pruefe(E["gueltig"] and abs(E["punkte"]["R"][0] - 1.7) < 1e-6 and abs(E["punkte"]["R"][2] - 10.2) < 1e-6, f"S1 Wahl R ersetzt ungueltige Peilung-R, gueltig (R {E['punkte']['R']})")
q = {k: v.get("quelle") for k, v in E["ecken"]["ecke"].items()}
pruefe(q.get("R") == "klickwahl" and q.get("L") == "peilung", f"S1 Quelle protokolliert in ecken.ecke: {q}")
pruefe(E["ecken"].get("wahl", {}).get("quelle") == "klickwahl" and "R" in E["ecken"]["wahl"]["ecken"], "S1 Kopf ecken.wahl.quelle = klickwahl, Ecke R genannt")
# S2 Wahl R ersetzt auch eine GUELTIGE Peilung-R
E = hyp(); AE.anwenden(E, "", "", peil=peil(dict(L=pg([-1.3, 10.1, 10.55]), R=pg([1.6, 9.95, 10.3]), B=pg([0.0, 10.0, 12.0]))), ecken_wahl=wahl(R=[1.9, 10.0, 10.1]))
pruefe(abs(E["punkte"]["R"][0] - 1.9) < 1e-6 and abs(E["punkte"]["L"][0] + 1.3) < 1e-6, f"S2 Wahl R ersetzt Peilungs-R, L bleibt Peilung (L {E['punkte']['L']}, R {E['punkte']['R']})")
# S3 fehlende L faellt zurueck -> hier ungueltig: nicht gueltig, Grund nennt L
E = hyp(); AE.anwenden(E, "", "", peil=peil(dict(L=pu("Zufallsecke moeglich"), R=pg([1.6, 9.95, 10.3]), B=pg([0.0, 10.0, 12.0]))), ecken_wahl=wahl(R=[1.7, 10.0, 10.2]))
pruefe(not E["gueltig"] and "Ecke L" in (E["grund"] or ""), f"S3 Wahl nur R, Peilung-L ungueltig -> nicht gueltig ({E['grund']})")
# S4 beide gewaehlt, beide Peilungen ungueltig -> gueltig
E = hyp(); AE.anwenden(E, "", "", peil=peil(dict(L=pu("x"), R=pu("x"), B=pu("x"))), ecken_wahl=wahl(L=[-1.4, 10.0, 10.5], R=[1.7, 10.0, 10.2]))
pruefe(E["gueltig"] and E["gestalt_quelle"]["ecken_quelle"].find("klickwahl") >= 0, f"S4 L+R gewaehlt -> gueltig ohne Peilung; ecken_quelle: {E['gestalt_quelle']['ecken_quelle'] if E.get('gestalt_quelle') else None}")
# S5 nicht gewaehlt (gewaehlt false) -> ignoriert
w = wahl(R=[1.7, 10.0, 10.2]); w["ecken"]["R"]["gewaehlt"] = False
E = hyp(); AE.anwenden(E, "", "", peil=peil(dict(L=pg([-1.3, 10.1, 10.55]), R=pg([1.6, 9.95, 10.3]), B=pg([0.0, 10.0, 12.0]))), ecken_wahl=w)
pruefe(abs(E["punkte"]["R"][0] - 1.6) < 1e-6 and E["ecken"]["ecke"]["R"].get("quelle") == "peilung", "S5 gewaehlt=false -> Peilung bleibt")
# S6 Wahl fuer eine Ecke ausserhalb L/R/B -> laut Fehler
try: AE.anwenden(hyp(), "", "", peil=peil(dict(L=pg([-1.3, 10.1, 10.55]), R=pg([1.6, 9.95, 10.3]), B=pu("x"))), ecken_wahl=wahl(X=[0, 0, 0])); ok = False
except ValueError as x: ok = "X" in str(x)
pruefe(ok, "S6 unbekannter Eckenname -> ValueError (kein stiller Verlust)")
# S7 Restfehler in m: synthetische Kamera, Klick 5 px neben der Projektion in ~20 m, f 2000 px -> 0,05 m
K = dict(rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 20.0], f_px=2000.0, cx=1000.0, cy=1000.0, k1=0.0)
P = [0.5, 0.0, 0.0]; u = 2000.0 * 0.5 / 20.0 + 1000.0
kl = [dict(foto="fa", pixel_orig=[u + 5.0, 1000.0], foto_sha256="x")]
r = AE.wahl_restfehler_m(kl, P, lambda foto: K)
pruefe(r is not None and abs(r["median_m"] - 0.05) < 0.002 and abs(r["median_px"] - 5.0) < 0.01, f"S7 Restfehler in m aus Klick-Rueckprojektion: {r}")
r2 = AE.wahl_restfehler_m(kl, P, lambda foto: None)
pruefe(r2 is None or r2.get("median_m") is None, "S7 ohne Kamera -> kein Restfehler (None), nicht 0")
# S8 Datei lesen (Format ecken_wahl_lesen) + Env/Schalter AUS = None
with tempfile.TemporaryDirectory() as tmp:
    f = os.path.join(tmp, "w.json"); json.dump(wahl(R=[1.7, 10.0, 10.2]), open(f, "w"))
    pruefe(AE.wahl_laden(f)["ecken"]["R"]["punkt"] == [1.7, 10.0, 10.2], "S8 Wahl-Datei laden")
    os.environ.pop("ANSCHLUSSDACH_ECKEN_WAHL", None); pruefe(AE.wahl_laden(None) is None, "S8 Schalter AUS -> None")
    os.environ["ANSCHLUSSDACH_ECKEN_WAHL"] = f; pruefe(AE.wahl_laden(None)["ecken"]["R"]["gewaehlt"], "S8 Env ANSCHLUSSDACH_ECKEN_WAHL liest die Datei"); del os.environ["ANSCHLUSSDACH_ECKEN_WAHL"]
    try: AE.wahl_laden(os.path.join(tmp, "fehlt.json")); ok = False
    except SystemExit: ok = True
    pruefe(ok, "S8 Schalter AN, Datei fehlt -> laut abbrechen")

print(f"\n{len(FEHLER)} FEHLER" if FEHLER else "\nalle gruen"); sys.exit(1 if FEHLER else 0)
