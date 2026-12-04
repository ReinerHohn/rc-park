#!/usr/bin/env python3
"""test_fototor_endstand.py - Befund TOR77 (04.12.2026): das Foto-Tor (foto_diff je Foto + tools/foto_tor_bezug.py) mass ein ZWISCHEN-STL
(gleich nach dem ersten 'bauen', Stufe fototor) statt des Endmodells; sein Bezug vom 30.11. war selbst ein Zwischen-STL. Folge: 18 + 12 rote
Stellen Fehlalarm (Lauf 1204b2), echte Rueckschritte am Endmodell (Tuer f04, TOR75) sah das Foto-Tor nicht. Dazu: Kennung der Foto-Tor-Befunde
= Listenposition (bNN, wandert je Lauf), rot_inventar zaehlte Einzelfoto-/Fassadenurteile und Kinder 'nicht beurteilbarer' Fotos als rot.

  A  gesamtkette.py: das Foto-Tor laeuft NACH dem letzten Bau/der letzten Abnahme (Quelltext-Reihenfolge in main), ruft foto_tor_bezug mit
     '--stand endmodell' und nicht mehr in der Stufe 'fototor' (dort bleiben nur Kameras + Fotowahl).
  B  foto_tor_bezug.py (Messung gestubbt, keine GPU): Bezug ohne 'stand: endmodell' (Zwischenstand 30.11.) = kein Bezug -> 'nicht beurteilbar',
     Bezug wird einmalig auf dem End-STL angelegt (stand + stl_sha); zweiter Lauf gleich -> 'gleich'; Rueckschritt -> 'schlechter', Bezug bleibt.
  C  befundliste.tor_befunde: Foto-Tor-Befund traegt Kennung 'fototor/<foto>' (stabil); Einzelfoto 'schlechter' bei Gesamturteil nicht
     'schlechter' = HINWEIS (Vorzeichen je Foto ~83 %, Kopf foto_tor_bezug), bei Gesamt 'schlechter' FEHLER.
  D  rot_inventar: fototor_vergleich.json zaehlt gesamt.urteil; Einzelurteile nur Hinweis; 'nicht beurteilbar' nie rot (auch nicht seine
     Kinder); ein echter Gesamt-Rueckschritt bleibt rot. Echte JSON Lauf 1204b2 (Stand 20261204_144043): 1 Stelle statt 18.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_fototor_endstand.py   (< 10 s, keine GPU, schreibt nur in ein Temp-Verzeichnis)
"""
import ast, json, os, re, shutil, sys, tempfile
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import foto_tor_bezug as T
import befundliste as BL
import rot_inventar as RI

F = 0
ECHT = "/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261204_144043/repo/modelle/schwabentor-1122/audit/fototor_vergleich.json"


def pruef(ok, txt):
    global F
    print(("    ok    " if ok else "    FEHLER ") + txt)
    if not ok: F += 1


# ------------------------------------------------------------------ A Stufenreihenfolge in gesamtkette.main
def teil_a():
    src = open(os.path.join(HIER, "gesamtkette.py")).read(); tree = ast.parse(src)
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    bau, ftor, diff_alt = [], [], []
    for n in ast.walk(main):
        if not isinstance(n, ast.Call): continue
        fn = n.func.id if isinstance(n.func, ast.Name) else (n.func.attr if isinstance(n.func, ast.Attribute) else "")
        seg = ast.get_source_segment(src, n) or ""
        if fn in ("bauen", "abnahme_nachholen") or (fn == "lauf" and "bauen_abnehmen.sh" in seg): bau.append(n.lineno)
        if fn == "fototor_endstand" or (fn == "lauf" and "foto_tor_bezug.py" in seg): ftor.append(n.lineno)
        if fn == "lauf" and "tools/foto_diff.py" in seg: diff_alt.append(n.lineno)
    pruef(ftor and bau and min(ftor) > max(bau),
          f"A1 Foto-Tor (Zeile {ftor}) liegt in main NACH dem letzten Bau/der letzten Abnahme (letzte Zeile {max(bau) if bau else None}) - misst das End-STL")
    pruef(not diff_alt, f"A2 kein foto_diff-Aufruf mehr direkt in main (Stufe fototor, Zwischen-STL): Zeilen {diff_alt}")
    fe = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "fototor_endstand"), None)
    fs = ast.get_source_segment(src, fe) if fe else ""
    pruef(bool(fe) and "foto_tor_bezug.py" in fs and "--stand" in fs and "endmodell" in fs and "--setzen_wenn_ok" in fs and "tools/foto_diff.py" in fs and "stl_sha" in fs,
          "A3 fototor_endstand(): foto_diff je Foto + foto_tor_bezug --stand endmodell --setzen_wenn_ok, stl_sha im Bericht")


# ------------------------------------------------------------------ B foto_tor_bezug mit End-Bezug (Messung gestubbt)
H = W = 600


def masken(dx, rng_seed=1):
    rng = np.random.default_rng(rng_seed); fk = np.zeros((H, W), np.uint8); mk = np.zeros((H, W), np.uint8)
    for _ in range(40):
        x0, y0 = rng.integers(60, 540, 2); x1, y1 = np.clip([x0 + rng.integers(-80, 80), y0 + rng.integers(-80, 80)], 0, W - 1)
        cv2.line(fk, (int(x0), int(y0)), (int(x1), int(y1)), 1, 1); cv2.line(mk, (int(x0 + dx), int(y0)), (int(x1 + dx), int(y1)), 1, 1)
    sil = np.zeros((H, W), bool); sil[50:550, 50:550] = True; lab = np.where(sil, 1, 0).astype(np.uint8)
    return dict(mk=mk > 0, fk=fk > 0, sil=sil, occ=np.zeros((H, W), bool), lab=lab, ppm=20.0, dmed=3.0, sitz=dict(gewinn=0.0))


def teil_b(tmp):
    od = os.path.join(tmp, "obj"); os.makedirs(os.path.join(od, "messprotokoll")); bd = os.path.join(tmp, "bilder"); os.makedirs(bd); au = os.path.join(tmp, "audit")
    stl = os.path.join(tmp, "end.stl"); open(stl, "w").write("solid end\nendsolid end\n")
    fotos = ["fa", "fb", "fc", "fd"]
    for f in fotos:
        cv2.imwrite(os.path.join(bd, f + ".jpg"), np.zeros((H, W, 3), np.uint8)); json.dump(dict(kamera={}), open(os.path.join(od, "messprotokoll", f"K-{f}.json"), "w"))
    oj = os.path.join(od, "objekt.json"); json.dump(dict(stl=os.path.relpath(stl, T.ROOT), fotos_dir=os.path.relpath(bd, T.ROOT), masstabelle="x/masstabelle.json"), open(oj, "w"))
    zustand = {"dx": 0}
    def messen_stub(objekt, nr, bild=None, stl=None, dmed_fix=None, modell_trafo=None):
        m = masken(zustand["dx"]); m["kamera_datei"] = os.path.join(od, "messprotokoll", f"K-{nr}.json")
        if dmed_fix: m["dmed"] = float(dmed_fix)
        return m
    alt = T.messen; T.messen = messen_stub
    try:
        # Zwischenstand-Bezug wie am 30.11. (ohne 'stand') anlegen
        zustand["dx"] = 9
        T.main([oj, "--fotos", ",".join(fotos), "--bilder_dir", bd, "--bezug_setzen", "--audit", au, "--keine_bilder"])
        bj = json.load(open(os.path.join(au, "fototor_bezug.json")))
        pruef(all("stand" not in e for e in bj["fotos"].values()), "B0 Vorbedingung: Bezug ohne 'stand' (Zwischen-STL wie 30.11.)")
        # erster End-Lauf: Zwischenbezug zaehlt nicht -> nicht beurteilbar, Bezug angelegt
        zustand["dx"] = 0
        e1 = T.main([oj, "--fotos", ",".join(fotos), "--bilder_dir", bd, "--setzen_wenn_ok", "--stand", "endmodell", "--audit", au, "--keine_bilder"])
        bj = json.load(open(os.path.join(au, "fototor_bezug.json")))
        pruef(e1["gesamt"]["urteil"] == "nicht beurteilbar" and all(v["urteil"] == "nicht beurteilbar" and "Zwischenstand" in v.get("grund", "") for v in e1["fotos"].values()),
              f"B1 erster End-Lauf gegen Zwischen-Bezug = 'nicht beurteilbar' (nicht rot, nicht gruen): {e1['gesamt']['urteil']}, Grund {list(e1['fotos'].values())[0].get('grund')!r}")
        pruef(all(e.get("stand") == "endmodell" and e.get("stl_sha") == T._sha(stl) for e in bj["fotos"].values()) and e1.get("stl_sha") == T._sha(stl) and e1.get("stand") == "endmodell",
              f"B2 End-Bezug einmalig angelegt (stand endmodell, stl_sha {T._sha(stl)}), Urteil traegt stl_sha {e1.get('stl_sha')}")
        e2 = T.main([oj, "--fotos", ",".join(fotos), "--bilder_dir", bd, "--setzen_wenn_ok", "--stand", "endmodell", "--audit", au, "--keine_bilder"])
        pruef(e2["gesamt"]["urteil"] == "gleich", f"B3 zweiter End-Lauf, gleiches Modell = 'gleich': {e2['gesamt']['urteil']}")
        zustand["dx"] = 7; z0 = {f: os.path.getmtime(os.path.join(au, "masken", f + ".npz")) for f in fotos}
        e3 = T.main([oj, "--fotos", ",".join(fotos), "--bilder_dir", bd, "--setzen_wenn_ok", "--stand", "endmodell", "--audit", au, "--keine_bilder"])
        pruef(e3["gesamt"]["urteil"] == "schlechter" and all(os.path.getmtime(os.path.join(au, "masken", f + ".npz")) == z0[f] for f in fotos),
              f"B4 echter Rueckschritt am End-STL bleibt 'schlechter', Bezug NICHT fortgeschrieben: {e3['gesamt']['urteil']}")
        e4 = T.main([oj, "--fotos", ",".join(fotos), "--bilder_dir", bd, "--audit", au, "--keine_bilder"])
        pruef(e4["gesamt"]["urteil"] == "schlechter", f"B5 Handaufruf ohne --stand vergleicht weiter gegen den vorhandenen Bezug: {e4['gesamt']['urteil']}")
    finally: T.messen = alt


# ------------------------------------------------------------------ C befundliste: stabile Kennung, Einzelfoto nur Hinweis
def teil_c(tmp):
    au = os.path.join(tmp, "audit_c"); os.makedirs(au)
    fv = dict(gesamt=dict(urteil="gleich"), fotos=dict(x1=dict(urteil="schlechter", diff=0.05), x2=dict(urteil="gleich", diff=0.0), x3=dict(urteil="nicht beurteilbar")))
    json.dump(fv, open(os.path.join(au, "fototor_vergleich.json"), "w"))
    B, _ = BL.tor_befunde(au); ft = [b for b in B if "fototor" in str(b.get("beleg", {}).get("tor"))]
    pruef(len(ft) == 1 and ft[0].get("kennung") == "fototor/x1", f"C1 Foto-Tor-Befund mit stabiler Kennung 'fototor/<foto>': {[b.get('kennung') for b in ft]}")
    pruef(ft and ft[0]["staerke"] < 0.3, f"C2 Einzelfoto 'schlechter' bei Gesamt 'gleich' = HINWEIS (staerke {ft and ft[0]['staerke']} < 0,3)")
    fv["gesamt"]["urteil"] = "schlechter"; json.dump(fv, open(os.path.join(au, "fototor_vergleich.json"), "w"))
    B, _ = BL.tor_befunde(au); ft = [b for b in B if "fototor" in str(b.get("beleg", {}).get("tor"))]
    pruef(ft and ft[0]["staerke"] >= 0.3 and ft[0].get("kennung") == "fototor/x1", f"C3 bei Gesamt 'schlechter' bleibt das Foto FEHLER (staerke {ft and ft[0]['staerke']})")
    # rot_inventar ueber befunde.json: die Kennung steht im Pfad statt bNN
    def bfl(stufe):
        bf = dict(befunde=[dict(id="b51", kennung="fototor/x1", art="Form falsch", stufe=stufe, beleg=dict(tor="audit/fototor_vergleich.json", zahl=fv["fotos"]["x1"]))])
        d2 = os.path.join(tmp, "audit_c2"); shutil.rmtree(d2, ignore_errors=True); os.makedirs(d2); json.dump(bf, open(os.path.join(d2, "befunde.json"), "w"))
        H = []; return RI.aus_json(d2, None, H)[0], H
    E, _ = bfl("FEHLER")
    pruef(E and all("b51" not in e["subjekt"] and "fototor/x1" in e["subjekt"] for e in E), f"C4 rot_inventar-Subjekt aus der Kennung, nicht aus der Listenposition: {[e['subjekt'] for e in E]}")
    E, H = bfl("HINWEIS")
    pruef(not E and H and "fototor/x1" in H[0]["subjekt"], f"C5 als HINWEIS eingestufter Befund ist nicht rot, steht aber in den Hinweisen: rot {len(E)}, Hinweise {[h['subjekt'] for h in H]}")


# ------------------------------------------------------------------ D rot_inventar: gesamt.urteil massgeblich
def teil_d(tmp):
    def lauf(d):
        p = os.path.join(tmp, "audit_d"); shutil.rmtree(p, ignore_errors=True); os.makedirs(p)
        json.dump(d, open(os.path.join(p, "fototor_vergleich.json"), "w")); return RI.aus_json(p, None)[0]
    foto = lambda u, fa=None: dict(urteil=u, fassaden={k: dict(urteil=v) for k, v in (fa or {}).items()})
    E = lauf(dict(gesamt=dict(urteil="gleich", fassaden=dict(N=dict(urteil="schlechter"))), fotos=dict(a=foto("schlechter", dict(N="schlechter")), b=foto("gleich"), c=foto("gleich"))))
    pruef(not E, f"D1 Gesamt 'gleich', ein Foto/eine Fassade 'schlechter' = 0 rot (nur Hinweis): {[e['subjekt'] for e in E]}")
    E = lauf(dict(gesamt=dict(urteil="nicht beurteilbar"), fotos=dict(a=foto("nicht beurteilbar", dict(N="schlechter")))))
    pruef(not E, f"D2 'nicht beurteilbar' nie rot (auch Fassaden darunter nicht): {[e['subjekt'] for e in E]}")
    E = lauf(dict(gesamt=dict(urteil="schlechter", fassaden=dict(N=dict(urteil="schlechter"))), fotos=dict(a=foto("schlechter", dict(N="schlechter")), b=foto("gleich"))))
    pruef([e["subjekt"] for e in E] == ["*"], f"D3 echter Gesamt-Rueckschritt bleibt rot, genau 1 Stelle '*': {[e['subjekt'] for e in E]}")
    E = lauf(dict(fotos=dict(a=foto("nicht beurteilbar", dict(N="schlechter")), b=foto("schlechter"))))
    pruef([e["subjekt"] for e in E] == ["fotos/b"], f"D4 ohne Gesamturteil: Kinder eines 'nicht beurteilbar' nicht rot, echtes Einzelurteil schon: {[e['subjekt'] for e in E]}")
    p = os.path.join(tmp, "audit_d"); shutil.rmtree(p, ignore_errors=True); os.makedirs(p)
    json.dump(dict(bauteile=[dict(name="tuer", urteil="schlechter")], gesamt=dict(n=3)), open(os.path.join(p, "x_tor.json"), "w"))
    E = RI.aus_json(p, None)[0]
    pruef([e["subjekt"] for e in E] == ["bauteile/tuer"], f"D5 Tor ohne gesamt.urteil (gesamt ohne Urteil) bleibt je Eintrag rot - keine Stummschaltung: {[e['subjekt'] for e in E]}")
    if not os.path.exists(ECHT): print(f"    UEBERSPRUNGEN echte JSON fehlt: {ECHT}"); return
    p = os.path.join(tmp, "audit_echt"); os.makedirs(p); shutil.copy(ECHT, p)
    E, typen, *_ = RI.aus_json(p, None); alt_n = sum(1 for e in E)
    d = json.load(open(ECHT))
    pruef([e["subjekt"] for e in E] == ["*"] and d["gesamt"]["urteil"] == "schlechter",
          f"D6 echte fototor_vergleich.json 1204b2: {len(E)} Stelle(n) {[e['subjekt'] for e in E]} statt 18 Einzelurteile (Gesamt {d['gesamt']['urteil']} bleibt rot)")


tmp = tempfile.mkdtemp(prefix="fototor_endstand_", dir=os.environ.get("TMPDIR") or "/tmp")
try:
    for teil in (teil_a, lambda: teil_b(tmp), lambda: teil_c(tmp), lambda: teil_d(tmp)):
        try: teil()
        except (Exception, SystemExit) as e: pruef(False, f"Teil abgebrochen: {type(e).__name__} {e}"[:300])
finally: shutil.rmtree(tmp, ignore_errors=True)
print(f"test_fototor_endstand: {F} Fehler")
sys.exit(1 if F else 0)
