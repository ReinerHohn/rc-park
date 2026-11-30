#!/usr/bin/env python3
"""test_schlitze_bestandsschutz.py - Rot-Probe Befund Kette 1130a (30.11.2026, Bestand-Tor rc 5): Fenster, die der beste Stand 1129a hatte, verwarf
schlitze_wandbild still mit einer FARB-/MEHRHEITSREGEL ("nur 3 von 6 sehenden Fotos zeigen das Loch (< 60 %)", f01 Sued u +2,68 z 34,35; "fuellt zu 50 %
Steinfarbe", f00 Nord z 34,55). Tauschtest: gleicher Code, nur die Eingabe (Fotosatz/Wandbild) geaendert -> Urteil kippte (1129a 4 von 5, 1130a 3 von 6).
Methode (Spec Invariante 7, EINE Rueckprojektion entscheidet): ein Bauteil des Bestands, das nur eine WEICHE Regel (steinfarbe, ring_stein, mehrheit) verwirft,
bleibt - gebaut aus den Mehrfoto-Kanten DIESES Laufs (Formfamilie >= 3 bleibt hart), mit Grund im Audit. Verwurf nur, wenn die Rueckprojektion am Bestandsmodell
'erfunden' meldet. Synthetische Wand 8 x 14 m (wie tests/test_schlitze_grob.py): Luke 0,4 x 0,6 m (z 11,4-12,0) in 3 von 6 groben Einzelfotos dunkel
(Mehrheit 50 % < 60 %), dunkler Stein im Eckquaderwerk (in allen Fotos dunkel, Stein-/Ringregel).
  1. ohne Bestand: Luke verworfen (Mehrheit) - so 1130a.                          ROT-Probe des alten Codes: mit Bestand trotzdem verworfen.
  2. mit Bestand (Luke), Rueckprojektion ohne Zone: Luke gebaut, Kanten aus den Fotos, Grund + 'bestand_schutz' im Audit/Eintrag.
  3. Gegenprobe: dunkler Stein (nicht im Bestand) bleibt verworfen; Bestand hat den Stein, Rueckprojektion meldet 'erfunden' -> bleibt verworfen.
  4. Gegenprobe: Formfamilie bleibt hart (Luke nur in 2 Fotos, Bestand hat sie -> verworfen).
  5. Kette: bauplan_schlitze ruft mit der Fensterliste in <objekt>/audit -> Standard-Bestand <objekt>/bestand/bauteile.json.
Aufruf: python3 tests/test_schlitze_bestandsschutz.py  (venv mit scipy/PIL; < 30 s). SCHLITZE_MODUL=<pfad.py> testet eine andere Fassung (Rot-Probe).
"""
import sys, os, json, importlib.util, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(os.path.dirname(HIER), "tools"); sys.path.insert(0, T)
from pfade import temp_ordner
from PIL import Image
_m = os.environ.get("SCHLITZE_MODUL")
if _m:
    _s = importlib.util.spec_from_file_location("schlitze_wandbild", _m); SW = importlib.util.module_from_spec(_s); _s.loader.exec_module(SW)
else:
    import schlitze_wandbild as SW
n_ok = 0


def ok(b, t):
    global n_ok
    if not b: print("FEHLER:", t); sys.exit(1)
    n_ok += 1; print("    ok", t)


UW, ZW, M = 8.0, 14.0, 0.5
U0, Z1 = -M, ZW + M
LUKE = (5.4, 5.8, 11.4, 12.0); FENSTER = (1.6, 2.4, 5.0, 6.4); STEIN_DUNKEL = (0.1, 0.5, 12.05, 12.45)
STEIN_KOMP = (0.0, 0.5, 11.7, 12.45)   # dunkler Stein + Nachbarquader = EINE dunkle Komponente im Mosaik (Steinfarbe 74 %)


def malen(c, zmax=None, luke=True, seed=0, versatz=(0.0, 0.0)):
    rng = np.random.default_rng(seed)
    nu, nz = int(round((UW + 2 * M) / c)), int(round((ZW + 2 * M) / c))
    U, Z = np.meshgrid(U0 + (np.arange(nu) + 0.5) * c - versatz[0], Z1 - (np.arange(nz) + 0.5) * c - versatz[1])
    a = np.zeros((nz, nu, 3), np.float32); a[:] = (150, 190, 235)
    wand = (U >= 0) & (U <= UW) & (Z >= 0) & (Z <= ZW); a[wand] = (232, 232, 226)
    for u_k, r_ in ((0.0, 1), (UW, -1)):
        for q, z in enumerate(np.arange(2.0, ZW, 0.5)):
            L = 1.0 if q % 2 == 0 else 0.6; uu = (U - u_k) * r_
            a[wand & (uu >= 0) & (uu <= L) & (Z >= z) & (Z < z + 0.5)] = (165, 85, 68)
            a[wand & (uu >= 0) & (uu <= L) & (np.abs(Z - z) < 0.015)] = (120, 70, 60)
    box = lambda b: (U >= b[0]) & (U <= b[1]) & (Z >= b[2]) & (Z <= b[3])
    a[box(FENSTER)] = (30, 30, 34)
    if luke: a[box(LUKE)] = (28, 26, 30)
    a[box(STEIN_DUNKEL)] = (60, 45, 42)
    a += rng.normal(0, 4, a.shape); a = np.clip(a, 0, 255).astype(np.uint8)
    if zmax is not None: a[Z > zmax] = 0
    return a


def anlegen(bestand=None, rp=None, grob_fotos=6, mit_luke=3):
    """<w>/obj/audit/fenster_auto.json, <w>/obj/bestand/bauteile.json (bestand = Liste Kaesten), <w>/obj/daten/{fassade,fassade_fein}."""
    w = temp_ordner("schlitze_bs_"); ob = os.path.join(w, "obj"); au = os.path.join(ob, "audit"); os.makedirs(au)
    fe, gr = os.path.join(ob, "daten", "fassade_fein"), os.path.join(ob, "daten", "fassade")
    os.makedirs(os.path.join(fe, "ortho_f00_einzeln")); os.makedirs(os.path.join(gr, "ortho_f00_einzeln"))
    F = dict(id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], u=[0.0, UW], z=[0.0, ZW], polys_uz=[[[0, 0], [UW, 0], [UW, ZW], [0, ZW]]])
    for d_, c in ((fe, 0.01), (gr, 0.05)):
        nu, nz = int(round((UW + 2 * M) / c)), int(round((ZW + 2 * M) / c))
        json.dump(dict(fassaden=[dict(F, raster=dict(u0=U0, z1=Z1, nu=nu, nz=nz, zelle=c))]), open(os.path.join(d_, "fassaden.json"), "w"))
    json.dump({"f00": dict(fotos=[dict(foto=f"p{i}", rolle="ausgerichtet") for i in range(4)])}, open(os.path.join(fe, "fein.json"), "w"))
    Image.fromarray(malen(0.01, zmax=9.0)).save(os.path.join(fe, "ortho_f00_fein.png"))
    for i in range(4): Image.fromarray(malen(0.01, zmax=9.0, seed=10 + i, versatz=(0.02 * i, 0.0))).save(os.path.join(fe, "ortho_f00_einzeln", f"p{i}.png"))
    Image.fromarray(malen(0.05, seed=5)).save(os.path.join(gr, "ortho_f00.png"))
    for i in range(grob_fotos): Image.fromarray(malen(0.05, luke=i < mit_luke, seed=20 + i, versatz=(0.0, 0.05 * (i % 2)))).save(os.path.join(gr, "ortho_f00_einzeln", f"p{i}.png"))
    fa = os.path.join(au, "fenster_auto.json")
    json.dump({"f00": dict(o=F["o"], d=F["d"], n=F["n"], fenster=[dict(u0=FENSTER[0], u1=FENSTER[1], z0=FENSTER[2], z1=FENSTER[3], teiler=[], kaempfer=None, scheiben=1, stimmen_min=5, sprossen=[])])}, open(fa, "w"))
    if bestand is not None:
        os.makedirs(os.path.join(ob, "bestand")); ba = os.path.join(w, "bestand_audit"); os.makedirs(ba)
        json.dump(dict(audit=ba, bauteile=[dict(familie="fenster", fassade="f00", seite="Nord", u0=b[0], u1=b[1], z0=b[2], z1=b[3], quelle="fenster_bau.json") for b in bestand]),
                  open(os.path.join(ob, "bestand", "bauteile.json"), "w"))
        if rp is not None: json.dump(dict(zonen=rp), open(os.path.join(ba, "endmodell_tor.json"), "w"))
    return fa, gr, fe, au


def neue(fa):
    return [e for e in json.load(open(fa))["f00"]["fenster"] if "schlitze_wandbild" in e.get("quelle", "")]


def nahe(e, b, tol):
    return all(abs(e[k] - b[i]) <= tol for i, k in enumerate(("u0", "u1", "z0", "z1")))


def deckt(x, b, m=0.3):
    return SW._iou(x, dict(zip(("u0", "u1", "z0", "z1"), b))) >= m


def bericht(au): return json.load(open(os.path.join(au, "schlitze_wandbild.json")))["f00"]


def verw(B, box):
    return [x for x in B["verworfen"] + B.get("verworfen_masse_liste", []) if nahe(x, box, 0.15)]


# 1. ohne Bestand (Zustand 1130a): Luke 3 von 6 -> Mehrheit verwirft
fa, gr, fe, au = anlegen()
SW.main([fa, gr, fe]); B = bericht(au)
ok(not [e for e in neue(fa) if nahe(e, LUKE, 0.1)], "ohne Bestand: Luke nicht eingetragen")
ok(any("sehenden Fotos" in x["grund"] for x in verw(B, LUKE)), f"Grund = Mehrheitsregel (wie 1130a f01 z 34,3): {[x['grund'][:60] for x in verw(B, LUKE)]}")

# 2. mit Bestand (Luke), Rueckprojektion ohne deckende Zone -> gebaut, Grund im Audit
LUKE_BESTAND = (5.38, 5.83, 11.35, 12.02)          # Bestandskasten weicht wie in 1129a/1130a einige cm ab
fa, gr, fe, au = anlegen(bestand=[LUKE_BESTAND], rp={})
SW.main([fa, gr, fe]); B = bericht(au); N = [e for e in neue(fa) if nahe(e, LUKE, 0.1)]
ok(len(N) == 1, f"ROT-PROBE: Bestandsbauteil nicht still verworfen - Luke gebaut ({len(N)} Eintraege; verworfen: {[x['grund'][:70] for x in verw(B, LUKE)]})")
e = N[0]
ok(e.get("bestand_schutz") and "sehenden Fotos" in e["bestand_schutz"]["uebergangen"] and "kein Urteil" in e["bestand_schutz"]["rueckprojektion"],
   "Eintrag nennt uebergangene Regel + Rueckprojektion 'kein Urteil'")
ok(nahe(e, LUKE, 0.1) and not nahe(e, LUKE_BESTAND, 0.001) and e["stimmen_min"] == 3, "Kanten aus den Mehrfoto-Kanten dieses Laufs (nicht der Bestandskasten), 3 Fotos")
ok(len(B.get("bestand_geschuetzt", [])) == 1 and not verw(B, LUKE), "Bericht: bestand_geschuetzt, nicht in verworfen")

# 3. Gegenproben dunkler Stein
ok(not [x for x in neue(fa) if deckt(x, STEIN_KOMP)] and [x for x in B["verworfen_masse_liste"] if deckt(x, STEIN_KOMP) and "Steinfarbe" in x["grund"]],
   "dunkler Stein (nicht im Bestand) bleibt verworfen (Steinfarbe)")
RP_ERF = {"fenster_f00_stein": dict(urteil="ERFUNDEN", befunde=["erfunden"], fassade="f00", geo=dict(art="fassade", u0=STEIN_KOMP[0], u1=STEIN_KOMP[1], z0=STEIN_KOMP[2], z1=STEIN_KOMP[3]))}
fa, gr, fe, au = anlegen(bestand=[LUKE_BESTAND, STEIN_KOMP], rp=RP_ERF)
SW.main([fa, gr, fe]); B = bericht(au)
ok(not [x for x in neue(fa) if deckt(x, STEIN_KOMP)], "Bestand hat den dunklen Stein, Rueckprojektion meldet ERFUNDEN -> nicht gebaut")
SV = [x for x in B["verworfen"] if deckt(x, STEIN_KOMP)]
ok(any("ERFUNDEN" in x["grund"] and x.get("bestand_schutz") for x in SV), f"Bestandsschutz geprueft, Grund nennt die Rueckprojektion: {[x['grund'][-90:] for x in SV]}")
ok([x for x in neue(fa) if nahe(x, LUKE, 0.1)], "Luke (ohne Zone) bleibt dabei gebaut")

# 4. Formfamilie bleibt hart
fa, gr, fe, au = anlegen(bestand=[LUKE_BESTAND], rp={}, mit_luke=2)
SW.main([fa, gr, fe])
ok(not [x for x in neue(fa) if nahe(x, LUKE, 0.1)], "Luke nur in 2 Fotos: Formfamilie < 3 - Bestandsschutz greift nicht")

# 5. Kette
g = open(os.path.join(T, "gesamtkette.py")).read()
ok('"tools/schlitze_wandbild.py", fa_' in g and 'fa_ = os.path.join(Z, "audit", "fenster_auto.json")' in g,
   "Kettenstufe ruft schlitze_wandbild mit der Fensterliste in <objekt>/audit (Standard-Bestand greift)")
print(f"ALLE {n_ok} PROBEN BESTANDEN")
