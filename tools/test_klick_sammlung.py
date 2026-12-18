#!/usr/bin/env python3
"""test_klick_sammlung.py - Klick-Sammlung (15.12.2026, P-D, Zweig klick-sammlung-1215): Arbeitsliste, Sammelseite, Buendel, Leser, Dauerhaftigkeit. Synthetisch, ohne GPU.
A1-A4 Arbeitsliste: Klassen a-e nach Regeltabelle (Umgang b, Eckquader a, ungeprueft d, Fremdobjekt e, Raster mit wenig Fotos e, Rest ohne Bauteil -> Bauteil aus z),
      ROT-Zeile 'BAUTEIL fenster f03 (West, u, z ...)' + Fassadenrahmen -> Klasse c MIT 3D-Ort, Ablaufbefunde e; Schwere-Summe je Klasse.
G1-G2 Sammelseite: Gruppen (nahe Flecken = ein Punkt), Kandidaten nur aus Finder-Daten, >= 2, kompakt (<= KAND_SPANNE_M), Satz kurz; Seite mit seite_bauen gebaut, freier Punkt da.
B1-B3 Buendel: EIN HTML mit title + meta claude:search + 'ALLES kopieren', Teile als srcdoc; Rueckweg teilt ecken_wahl_v1/form_wahl_v1 in wahlen/*.json.
D1-D4 DAUERHAFT (MM83): klick_peilpunkte + form_wahl werden OHNE Umgebungsvariable aus <od>/wahlen gelesen; Schalter=0 aus; Foto-Hash anders -> SystemExit;
      die drei Formstufen reichen od herein (Quelltext); die Kette ruft die Stufe bauplan_klick_peilpunkte.
P1 Stufe pruefen: Abstand Punkt -> Modell (STL 1:87), > METER_TOR = ROT-Zeile. rc 0 gruen."""
import hashlib, json, os, re, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np
import klick_arbeitsliste as KA, klick_sammelseite as KSS, klick_buendel as KB, klick_peilpunkte as KP, form_wahl_lesen as FW
fehler = []
def pruefe(b, t):
    print(("ok   " if b else "ROT  ") + t)
    if not b: fehler.append(t)
sha = lambda b: hashlib.sha256(b).hexdigest()
for v in (KP.SCHALTER, FW.SCHALTER): os.environ.pop(v, None)

# ---------- A Arbeitsliste
def bf(i, art, bt, z, n=30, S=1.0, kl="modell", **kw):
    return dict(dict(id=i, art=art, bauteil=bt, mitte=[1.0, 2.0, z], kasten=[[0.5, 1.0, z - 0.2], [1.5, 6.0, z + 0.2]], n_fotos=n, schwere=S, klasse=kl, seite="Nord"), **kw)
F = dict(befunde=[bf(1, "fehlt_kante", "eckquader_z100-267", 14, S=3.0), bf(2, "versetzt", "umgang_z360-376", 37, S=1.2, gegenstueck=[1.3, 2.0, 37.2]),
                  bf(3, "ungeprueft", "ortsteine", 20, kl="ungeprueft", S=0.0), bf(4, "bildfest", "feinrelief_z0-100", 1, kl="fremdobjekt", S=0.3),
                  bf(5, "zuviel_kante", "feinrelief_z0-100", 0.5, n=6, S=0.5), bf(6, "rest_rueckschritt", None, 38.0, S=1.3),
                  bf(7, "fehlt_kante", "eckquader_z100-267", 14.3, S=0.4)],
         abdeckung=[dict(element="feinrelief_z0-100", z=[0, 10]), dict(element="umgang_z360-376", z=[36.0, 37.6]), dict(element="laterne_z460-479", z=[46, 48])])
F["befunde"][5]["mitte"] = [1.0, 2.0, 37.9]
R = dict(eintraege=[dict(typ="bestand", subjekt="BAUTEIL fenster#4", text="BAUTEIL fenster f03 (West, u +0.95, z 34.31, 0.45 x 0.98 m) fehlt gegenueber Bestand"),
                    dict(typ="hoehen_angleich", subjekt="tauschtest/+x:z29.83", text="tauschtest/+x:z29.83: rot"),
                    dict(typ="hand", subjekt="bauteile/tor", text="bauteile/tor: FALSCH")])
RA = {"f03": dict(o=[-1.5, 21.2], d=[-1.0, 0.0])}
A = KA.erstellen(F, R, RA); E = {e["id"]: e for e in A["eintraege"]}
pruefe(E["b001"]["klasse"] == "a" and E["b001"]["klickbar"], "A1 Eckquader-Kante -> a, klickbar")
pruefe(E["b002"]["klasse"] == "b" and E["b002"]["familie"] == "umgang" and E["b002"]["klickbar"], "A1 Umgang -> b (Formseite umgang), klickbar")
pruefe(E["b003"]["klasse"] == "d" and not E["b003"]["klickbar"], "A2 ungeprueft -> d Fotoauftrag, nicht klickbar")
pruefe(E["b004"]["klasse"] == "e" and E["b005"]["klasse"] == "e", "A2 Fremdobjekt und Raster mit 6 Fotos -> e Messartefakt")
pruefe(E["b006"]["klasse"] == "b" and E["b006"]["bauteil"].startswith("umgang"), "A3 Rest-Rueckschritt ohne Bauteil -> Bauteil aus z (Umgang) -> b")
pruefe(E["r000"]["klasse"] == "c" and E["r000"]["mitte"] == [-2.45, 21.2, 34.31] and E["r000"]["klickbar"], f"A3 Bestand 'fenster f03' -> c mit Ort aus Fassadenrahmen {E['r000']['mitte']}")
pruefe(E["r001"]["klasse"] == "e" and E["r002"]["klasse"] == "b" and E["r002"]["familie"] == "durchfahrt", "A3 Ablaufbefund -> e, Hand 'tor' -> b durchfahrt")
pruefe(A["klassen"]["a"]["schwere"] == 3.4 and A["klassen"]["b"]["n"] == 3, f"A4 Schwere-Summe je Klasse (a {A['klassen']['a']['schwere']})")

# ---------- G Gruppen, Kandidaten, Seite
G = KSS.gruppen(A["eintraege"])
pruefe(len(G) == 2 and G[0]["mitglieder"] == ["b001", "b007"] and abs(G[0]["schwere"] - 3.4) < 1e-9, f"G1 nahe Flecken b001+b007 = ein Punkt ({[g['mitglieder'] for g in G]})")
kd = KSS.kandidaten(E["b001"]); P = np.array([k["punkt"] for k in kd])
pruefe(len(kd) >= 2 and np.abs(P - np.array(E["b001"]["mitte"])).max() <= KSS.KAND_SPANNE_M + 1e-9, f"G1 Kandidaten aus Finder-Daten, kompakt ({len(kd)}, Spanne <= {KSS.KAND_SPANNE_M} m)")
kc = KSS.kandidaten(E["r000"]); pruefe(len(kc) == 2 + 1 and abs(abs(kc[1]["punkt"][2] - kc[0]["punkt"][2]) - 0.49) < 1e-6, "G1 Bestand-Zeile: Mitte + Unter-/Oberkante aus der Zeile")
b = KSS.beschreibung(G[0]); pruefe(len(b["satz"]) < 200 and "eigener Punkt" in b["satz"] and b["schema_svg"].startswith("<svg"), f"G2 Satz kurz ({len(b['satz'])} Zeichen) mit Hinweis eigener Punkt")
import cv2, ecken_klickseite as KS
def kamera(C, ziel, f=1500.0, W=2000, Hh=1500):
    z = np.array(ziel, float) - C; z /= np.linalg.norm(z); x = np.cross([0, 0, 1.0], z); x /= np.linalg.norm(x); y = np.cross(z, x); Rm = np.stack([x, y, z])
    return dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=(-Rm @ C).tolist(), f_px=f, cx=W / 2, cy=Hh / 2, k1=0.0, bild=[W, Hh])
with tempfile.TemporaryDirectory() as t:
    X0 = np.array(E["b001"]["mitte"]); fotos = []
    for n, C in enumerate(([21, 2, 14], [15, 16, 14], [1, 22, 15])):
        p = os.path.join(t, f"f{n}.jpg"); cv2.imwrite(p, (np.random.RandomState(n).rand(1500, 2000, 3) * 255).astype(np.uint8))
        fotos.append(dict(name=f"f{n}", K=kamera(np.array(C, float), X0), pfad=p, kamera_sha256="k" * 64))
    s1 = os.path.join(t, "s1.html"); KS.seite_bauen([dict(name="b001", kandidaten=kd, fotos=fotos, beschreibung=b)], s1, "synthetisch")
    h1 = open(s1, encoding="utf-8").read(); pruefe("b001" in h1 and "exportJson" in h1 and "eigenen Punkt" in h1, "G2 Seite mit bestehendem Baustein gebaut (Export, eigener Punkt)")
    s2 = os.path.join(t, "s2.html"); open(s2, "w").write("<html><script>window.__export=()=>({format:'form_wahl_v1'})</script></html>")
    sb = os.path.join(t, "sammel.html"); KB.bauen([("Kanten 1", s1), ("Formen", s2)], sb)
    hb = open(sb, encoding="utf-8").read()
    pruefe(hb.count("<iframe") == 2 and 'name="claude:search"' in hb and "<title>Klick-Sammlung</title>" in hb and "ALLES kopieren" in hb, "B1 EIN HTML: 2 Teile, title, meta claude:search, ALLES kopieren")
    pruefe("&lt;script&gt;" in hb and "</script></html>\"" not in hb, "B1 Teile sicher als srcdoc eingebettet (escaped)")

# ---------- B Rueckweg + D Dauerhaft + P Stufe
with tempfile.TemporaryDirectory() as t:
    od = os.path.join(t, "modelle", "obj"); fd = os.path.join(t, "daten", "obj", "fotos"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(fd)
    json.dump(dict(fotos_dir="daten/obj/fotos", stl="modelle/stl/obj.stl"), open(os.path.join(od, "objekt.json"), "w"))
    foto = b"\xff\xd8 foto A"; open(os.path.join(fd, "IMG_A.jpg"), "wb").write(foto); open(os.path.join(fd, "IMG_B.jpg"), "wb").write(b"\xff\xd8 B")
    kl = lambda n, s: dict(foto=n, pixel_orig=[10, 20], foto_sha256=s)
    EX = dict(format="ecken_wahl_v1", seite_id="s1", wahlen=[dict(ecke="b001", kandidat=2, punkt_m=[1.0, 2.0, 14.0], verfahren="klick", klicks=[kl("IMG_A", sha(foto))])],
              keine_wahl=["b009"], keine_wahl_gruende={"b009": "nicht_erkennbar"}, verworfen_fotos=[])
    MAN = dict(punkte={"b001": dict(klasse="a", bauteil="eckquader_z100-267", mitglieder=["b001", "b007"]), "b009": dict(klasse="c", bauteil="fenster", mitglieder=["b009"])})
    import form_klickseite as FKS
    par = dict(umgang="offen", pfosten={"w0": 5}); FX = dict(format="form_wahl_v1", seite_id="s2", varianten=[dict(bauteil="umgang", varianten=[dict(id="a", parameter=par, param_sha=FKS.param_sha(par))])],
                                                             wahlen=[dict(bauteil="umgang", variante="a", parameter=par, param_sha=FKS.param_sha(par), klicks=[dict(foto="IMG_B", foto_sha256=sha(b"\xff\xd8 B"), variante="a")])], verworfen_fotos=[])
    BU = dict(format="klick_buendel_v1", teile=[dict(titel="Kanten", export=EX), dict(titel="Formen", export=FX)])
    g, f = KB.lesen(BU, MAN, od, log=lambda z: None)
    pruefe(not f and sorted(os.path.basename(x) for x in g) == ["form_wahl.json", "klick_peilpunkte.json"], f"B2 Buendel -> wahlen/klick_peilpunkte.json + form_wahl.json ({f})")
    D = json.load(open(os.path.join(od, "wahlen", "klick_peilpunkte.json")))
    pruefe(D["punkte"]["b001"]["punkt"] == [1.0, 2.0, 14.0] and D["punkte"]["b001"]["mitglieder"] == ["b001", "b007"] and D["keine_wahl"] == ["b009"], "B2 Punkt + Gruppe + 'nicht erkennbar' durchgereicht")
    EXb = dict(EX, wahlen=[dict(EX["wahlen"][0], ecke="zzz")]); g2, f2 = KB.lesen(dict(BU, teile=[dict(titel="x", export=EXb)]), MAN, od, log=lambda z: None)
    pruefe(f2 and not g2, "B3 Punkt nicht im Manifest -> laut abgelehnt, nichts geschrieben")
    pruefe(KB.lesen(dict(BU, teile=[dict(titel="x", export=None, fehler="SecurityError")]), MAN, od, log=lambda z: None)[1], "B3 Teil nicht lesbar (iframe gesperrt) -> laut, nichts geschrieben")
    log = []; w = KP.wahl_laden(od, fd, log=log.append)
    pruefe(w is not None and any("QUELLE: versioniert" in z for z in log), "D1 Peilpunkte OHNE Umgebungsvariable aus wahlen/ gelesen (versioniert)")
    log = []; fw = FW.wahl_laden(od=od, fd=FW.fotos_dir(od), log=log.append)
    pruefe(fw is not None and fw["bauteile"]["umgang"]["variante"] == "a" and any("FORM-WAHL QUELLE: versioniert" in z for z in log), "D1 Formwahl OHNE RCPARK_FORM_WAHL aus wahlen/form_wahl.json gelesen")
    pruefe(FW.umgang_anwenden(dict(gefunden=True, waende=[dict(id="w0", pfosten=3)]), fw)["waende"][0]["pfosten"] == 5, "D1 Formwahl wirkt in der Umgangsstufe (Pfosten 3 -> 5)")
    os.environ[KP.SCHALTER] = "0"; os.environ[FW.SCHALTER] = "0"
    pruefe(KP.wahl_laden(od, fd, log=lambda z: None) is None and FW.wahl_laden(od=od, fd=fd, log=lambda z: None) is None, "D2 Schalter=0 schaltet beide ab")
    del os.environ[KP.SCHALTER]; del os.environ[FW.SCHALTER]
    # P1 Stufe pruefen: Wuerfel 2 m um (1,2,14) in 1:87 mm
    import trimesh
    stl = os.path.join(t, "modelle", "stl", "obj.stl"); os.makedirs(os.path.dirname(stl))
    m = trimesh.creation.box(extents=[2, 2, 2]); m.apply_translation([1.0, 2.0, 14.0]); m.apply_scale(1000 / 87.0); m.export(stl)
    import fotokanten_tor as FKT
    mm = FKT.stl_laden(stl, 87 / 1000.0); ctr = np.asarray(mm.vertices).mean(0)
    D["punkte"]["b001"]["punkt"] = [float(ctr[0]) + 1.0, float(ctr[1]), float(ctr[2])]; D["punkte"]["b002"] = dict(D["punkte"]["b001"], punkt=[float(ctr[0]) + 1.5, float(ctr[1]), float(ctr[2])])
    json.dump(D, open(os.path.join(od, "wahlen", "klick_peilpunkte.json"), "w"))
    log = []; rc, Rr = KP.pruefen(os.path.join(od, "objekt.json"), stl, os.path.join(od, "audit", "klick_peilpunkte.json"), log=log.append)
    ab = {p["id"]: p["abstand_m"] for p in (Rr or {}).get("punkte", [])}
    pruefe(rc == 0 and ab.get("b001", 9) < 0.01 and Rr["n_rot"] == 1 and any("KLICK-PEILPUNKT b002" in z and "ROT" in z for z in log), f"P1 Stufe: Punkt auf der Flaeche ok, 0,5 m daneben ROT ({ab})")
    open(os.path.join(fd, "IMG_A.jpg"), "wb").write(foto + b"x")
    try: KP.wahl_laden(od, fd, log=lambda z: None); pruefe(False, "D3 Foto-Hash anders -> laut abgelehnt")
    except SystemExit as x: pruefe("ABGELEHNT" in str(x), "D3 Foto-Hash anders -> SystemExit ABGELEHNT (nie still)")
    os.makedirs(os.path.join(t, "leer")); json.dump(dict(fotos_dir="x"), open(os.path.join(t, "leer", "objekt.json"), "w"))
    pruefe(KP.pruefen(os.path.join(t, "leer", "objekt.json"), stl, None, log=lambda z: None)[0] == 3, "P1 ohne Wahl -> rc 3 (nicht anwendbar)")

# D4 Quelltext: Formstufen reichen od herein; Kette ruft die Stufe
for n, mu in (("traufe_aus_fotos.py", r"FW\.wahl_laden\(od=od"), ("umgang_aus_fotos.py", r"FW\.wahl_laden\(od=od"), ("durchfahrt_innen_fotos.py", r"FW\.wahl_laden\(od=a\.objekt_dir")):
    pruefe(re.search(mu, open(os.path.join(H, n)).read()) is not None, f"D4 {n}: Formwahl mit Objektordner (versioniert) gelesen")
pruefe('"bauplan_klick_peilpunkte"' in open(os.path.join(H, "gesamtkette.py")).read(), "D4 Kette ruft Stufe bauplan_klick_peilpunkte")
print("TEST KLICK-SAMMLUNG:", "GRUEN" if not fehler else f"ROT ({len(fehler)})"); sys.exit(1 if fehler else 0)
