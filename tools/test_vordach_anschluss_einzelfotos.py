#!/usr/bin/env python3
"""test_vordach_anschluss_einzelfotos.py - TOR124 (07.12.2026): Vordach Nord-Galerie flach seit main1207b (STL 222,3 -> 201,4 mm).

Ursache (Klasse): vorbauten_bauplan.anschluss_aus_uneinig fand die Fotokante Dach->Wand in BEIDEN Laeufen (z 20,21 / 20,25), verwarf sie aber in 1207b,
weil die Gegenprobe NUR die Uneinigkeitskarte las - ein Mischwert ueber die gewaehlten Kameras, der mit Messflaechen-Anzug/Kamerawahl (ABW106, b38592e25,
wirksam erst ab dem Lauf NACH 1206d ueber audit/schleife_korrekturen.json 'messflaeche_anzug') flach wurde (Gipfel 27 / Median 25, 24/24). Rueckfall
= ANNAHME 'Oberkante Dachband + 0,6 x Ausladung' (z 17,03): Gestalt aus einer Formel statt aus Fotokanten, still. Kein Tor sah es: bestand_tor liest
keine Vordach-Masse (masse_lesen nur ebenen_masse.json) und hat fuer das Objekt gar kein eingang_masse; der Bauteil-Waechter vergleicht nur Bauteil-Listen.
Prueft:
  1. Generator: flache Uneinigkeitskarte, Stufe in der Mehrheit der Einzelfotos -> Anschluss gemessen (vor dem Fix: None -> ANNAHME = ROT)
  2. Gegenproben: Einzelfotos ohne Stufe / Minderheit / falsche Hoehe / keine Einzelbilder -> None mit sichtbarem Grund
  3. zweites Bauteil/Seite (andere Fassade, anderes Raster, andere Hoehe) -> gleiche Regel
  4. Tor: bestand_tor.vordach_masse + bestand_diff: ANNAHME als Gestaltmass = ROT, Fotomass = kein Rot, Mass-Sprung gegen Bestand = ROT
  5. Quelltext ohne Einzelfall-Literale (Hoehen/Fassaden-IDs)
  6. Echtdaten (falls im Stufen-Cache): vorbauten_auto.json 1206 (Foto) gruen, 1207b (ANNAHME) rot
"""
import os, sys, json, tempfile, re, inspect
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import cv2
import vorbauten_bauplan as vb
import bestand_tor as BT

F = 0
def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


rng = np.random.default_rng(7)


def szene(td, name, fid, R, zt, za, u0, u1, einzel, un_flach=True):
    """Wandbild (Dach dunkelgruen unter hellem Putz bis za), flache Uneinigkeitskarte, Einzelbilder: Liste von 'stufe' | 'wand' | 'halb' | ('stufe', z)."""
    py = lambda z: int((R["z1"] - z) / R["zelle"]); px = lambda u: int((u - R["u0"]) / R["zelle"])
    def bild(z_st=None, halb=False):
        b = np.clip(np.full((R["nz"], R["nu"], 3), 215.0) + rng.normal(0, 6, (R["nz"], R["nu"], 3)), 0, 255).astype(np.uint8)
        if z_st is not None: b[py(z_st):py(zt), px(u0):px(u1)] = (70, 125, 80)
        if halb: b[:, :px((u0 + u1) / 2)] = 0                                    # Foto sieht nur die halbe Breite
        return b
    d = os.path.join(td, name); os.makedirs(os.path.join(d, f"ortho_{fid}_einzeln"), exist_ok=True)
    json.dump(dict(fassaden=[dict(id=fid, raster=R)]), open(os.path.join(d, "fassaden.json"), "w"))
    cv2.imwrite(os.path.join(d, f"ortho_{fid}.png"), bild(za))
    un = np.clip(rng.normal(25, 2, (R["nz"], R["nu"])), 0, 255).astype(np.uint8)   # flach: Dach = Wand = Linie (wie Schwabentor 1207b: Gipfel 27 / Median 25)
    cv2.imwrite(os.path.join(d, f"uneinig_{fid}.png"), un)
    for i, e in enumerate(einzel):
        if e == "stufe": b = bild(za)
        elif e == "wand": b = bild(None)
        elif e == "halb": b = bild(za, halb=True)
        else: b = bild(e[1])
        cv2.imwrite(os.path.join(d, f"ortho_{fid}_einzeln", f"foto_{i:02d}.png"), b)
    return d


R0_ = dict(u0=-6.0, z1=25.0, nu=600, nz=750, zelle=0.02)
ZT, ZA, U0, U1 = 16.0, 19.5, -3.9, 4.6
with tempfile.TemporaryDirectory() as td:
    print("1. Uneinigkeitskarte flach, Stufe in der Mehrheit der Einzelfotos")
    d = szene(td, "mehrheit", "f00", R0_, ZT, ZA, U0, U1, ["stufe"] * 4 + ["wand", "halb"])
    z, q = vb.anschluss_aus_uneinig(d, "f00", ZT, U0, U1)
    pruef(z is not None and abs(z - ZA) <= 0.1, f"Anschluss aus Einzelfotos gemessen: {z} (soll {ZA}) - {q[-110:]}")
    pruef(z is not None and "Einzelfotos 4/5" in q, f"Grund nennt Zahl der bestaetigenden/sehenden Fotos (halbes Foto sieht nicht): {q[-90:]}")
    print("2. Gegenproben (muessen None bleiben, Grund sichtbar)")
    for nm, ez, wort in (("ohne_stufe", ["wand"] * 5, "0/5"), ("minderheit", ["stufe"] * 2 + ["wand"] * 3, "2/5"),
                         ("falsche_hoehe", [("stufe", ZA - 1.2)] * 5, "0/5"), ("keine_einzel", [], "nicht pruefbar")):
        d = szene(td, nm, "f00", R0_, ZT, ZA, U0, U1, ez)
        z, q = vb.anschluss_aus_uneinig(d, "f00", ZT, U0, U1)
        pruef(z is None and wort in q, f"{nm}: {z} - {q[-100:]}")
    print("3. zweites Bauteil / andere Seite (Fassade f02, Raster 0,025 m, Dach 1,8 m tiefer, schmaler)")
    R2 = dict(u0=-3.0, z1=20.0, nu=240, nz=480, zelle=0.025); zt2, za2 = 11.5, 14.1
    d = szene(td, "seite2", "f02", R2, zt2, za2, -2.2, 2.4, ["stufe"] * 3 + ["wand"])
    z, q = vb.anschluss_aus_uneinig(d, "f02", zt2, -2.2, 2.4)
    pruef(z is not None and abs(z - za2) <= 0.1, f"f02: {z} (soll {za2}) - {q[-80:]}")
    d = szene(td, "seite2_neg", "f02", R2, zt2, za2, -2.2, 2.4, ["stufe"] + ["wand"] * 3)
    z, q = vb.anschluss_aus_uneinig(d, "f02", zt2, -2.2, 2.4)
    pruef(z is None and "1/4" in q, f"f02 Minderheit -> None: {q[-80:]}")

print("4. Tor: Vordach-Masse und ANNAHME im Bestand-Diff")
def va(z_an, annahme):
    return dict(fassaden=[dict(id="f00", gruppen=[dict(galerie=dict(vordach=dict(z_traufe=16.34, w_traufe=0.8, z_anschluss=z_an, annahme=annahme)))])])
FOTO = "Anschluss: Wandbild f00: Fotokante Dach->Wand bei z 20.21 (Niveauwechsel ...); Breite = Galerie + 0,1 m"
ANN = "Anschluss: ANNAHME: Oberkante Dachband + 0,6 x Ausladung (Neigung ~31 Grad) (Wandbild f00: ...); Breite = Galerie + 0,1 m"
pruef(hasattr(BT, "vordach_masse"), "bestand_tor.vordach_masse vorhanden")
if hasattr(BT, "vordach_masse"):
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "audit"))
        def lauf(V, B=None):
            json.dump(V, open(os.path.join(td, "audit", "vorbauten_auto.json"), "w")); M, A = BT.vordach_masse(td)
            return M, A, BT.bestand_diff(B or {}, dict(zaehl={}, hinter={}, masse=M, tol={}, annahme=A))
        M, A, D = lauf(va(17.03, ANN))
        pruef(M.get("f00_vb0:vordach_z_anschluss") == 17.03 and "f00_vb0:vordach_z_anschluss" in A, f"Masse {M}, ANNAHME {list(A)}")
        pruef(any("ANNAHME" in r and "vordach_z_anschluss" in r for r in D["rot"]), f"ANNAHME als Gestaltmass = ROT: {D['rot'][:1]}")
        M, A, D = lauf(va(20.21, FOTO))
        pruef(not A and not D["rot"], f"Fotomass: kein Rot ({D['rot']})")
        Bf = dict(eingang_masse=dict(werte=dict(M), tol={}))
        M2, A2, D2 = lauf(va(17.03, ANN), Bf)
        pruef(any("vordach_z_anschluss" in r and "20.21->17.03" in r for r in D2["rot"]), f"Mass-Sprung gegen Bestand = ROT: {[r for r in D2['rot'] if 'z_anschluss' in r][:2]}")

print("5. Quelltext ohne Einzelfall-Literale")
for fn in filter(None, (getattr(vb, "anschluss_einzelfotos", None), getattr(BT, "vordach_masse", None))):
    src = re.sub(r"#.*", "", re.sub(r'"""[\s\S]*?"""', "", inspect.getsource(fn)))
    lit = re.findall(r"\b(?:1[5-9]|2[0-2])\.\d+\b|['\"]f0\d['\"]|schwabentor", src, re.I)
    pruef(not lit, f"{fn.__name__}: keine Hoehen-/Fassaden-/Objekt-Literale ({lit})")
pruef(hasattr(vb, "anschluss_einzelfotos"), "vorbauten_bauplan.anschluss_einzelfotos vorhanden")
import subprocess   # Kette ruft mit python -I auf (Skriptordner NICHT in sys.path): Import von gestalt_quelle muss trotzdem gehen
r_ = subprocess.run([sys.executable, "-I", os.path.join(HIER, "vorbauten_bauplan.py"), "--help"], capture_output=True, text=True, cwd="/")
pruef(r_.returncode == 0, f"Aufruf wie in der Kette (python -I, fremdes cwd): rc {r_.returncode} {r_.stderr.strip()[-120:]}")

print("6. Echtdaten aus dem Stufen-Cache (vorbauten_auto.json 1206 / 1207b)")
BL = "/media/oem/rcdaten/rc-park_tmp/stufen_spur_cache/blobs"
ECHT = (("1206 (Fotokante 20,21)", "24be4a4f0332e45f11d8fc6beaad029971beb9f5", False), ("1207b (ANNAHME 17,03)", "25882d623d8f53dd8a7c35cecbd7b2bce74a54a4", True))
if hasattr(BT, "vordach_masse") and all(os.path.exists(os.path.join(BL, h)) for _, h, _ in ECHT):
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "audit"))
        for nm, h, rot_soll in ECHT:
            open(os.path.join(td, "audit", "vorbauten_auto.json"), "w").write(open(os.path.join(BL, h)).read())
            M, A = BT.vordach_masse(td); D = BT.bestand_diff({}, dict(zaehl={}, hinter={}, masse=M, tol={}, annahme=A))
            pruef(bool(D["rot"]) == rot_soll, f"{nm}: z_anschluss {M.get('f00_vb0:vordach_z_anschluss')}, rot {D['rot'][:1]}")
else: print("  (uebersprungen: Cache-Blobs fehlen)")
print("FEHLER: %d" % F if F else "alle Pruefungen bestanden"); sys.exit(1 if F else 0)
