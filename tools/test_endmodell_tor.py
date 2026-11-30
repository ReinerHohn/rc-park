#!/usr/bin/env python3
"""Test ENDMODELL-TOR + QUELLEN-WAECHTER (28.11.2026, Audit: Wolkenscheiben-Dach/Wolken-kasten0 liefen an allen Foto-Toren vorbei).
Verwandt: tools/test_bestand_tor.py (gleiches Muster, Messung aus Datei statt GPU). Vorlaeufer: keiner. Ohne GPU und ohne Daten (~2 s).
'Welche Pruefung haette es am ersten Tag gefunden?' = genau diese beiden; GEGENPROBE = das alte Verhalten muss rot ergeben.
  1. Zonen automatisch aus dem Modell: Dachflaeche (ab z ...), Traufe (z_unten/z_oben), Kasten (koerper_auto mit Rahmen), Treppenturm (rund mit Kreis),
     Band mit Fassaden-Id -> Wandzone; ganze Wand (> halbe Modellhoehe) und Element, das nur einen Koerper beschreibt (kasten0), KEINE eigene Zone.
  2. GEGENPROBE Endmodell: Wolkenscheiben-Dach (Praezision 0,30 je Foto) -> 'ENDMODELL ROT: dach_... NICHT BELEGT'; Modus melden rc 0, streng rc 5.
  3. NULLKONTROLLE: alle Zonen belegt -> kein Rot, Bestand angelegt; derselbe Stand nochmal -> kein Rot; Dach F1 0,70 -> 0,55 -> RUECKSCHRITT (rot).
  4. GEGENPROBE Quellen-Waechter: Wolkenscheiben-Dach, Wolken-kasten ohne Fotomass, 'Traufe NICHT aus Fotos ... Wolke' -> rot; Fotodach, LoD2 nur Hoehe,
     Turm mit foto_umriss, Relief mit Fotokanten -> gruen; melden rc 0, streng rc 5.
  5. gesamtkette.endmodell_tore: melden -> Notiz ok=True mit 'rot'; streng -> Notiz rot; Aufruf steht NACH dem letzten Bau (bauen_mit_bauplan) und nach bestand_tor."""
import os, sys, json, io, contextlib, time
HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); sys.path.insert(0, HIER)
import endmodell_tor as ET, quellen_waechter as QW
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

FOTOS = [f"foto{i}" for i in range(6)]
td = temp_ordner("test_endmodell_tor_")
od = os.path.join(td, "modelle", "obj_test"); dd = os.path.join(td, "daten"); os.makedirs(os.path.join(od, "audit")); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(dd, "fassade"))
for f in FOTOS: open(os.path.join(od, "messprotokoll", f"K-{f}.json"), "w").write("{}")
op = os.path.join(od, "objekt.json"); json.dump(dict(generator="true", stl="nicht_da.stl"), open(op, "w"))
json.dump(dict(fassaden=[dict(id="f00", o=[0, 0, 0], d=[1, 0, 0], n=[0, -1, 0], u=[0, 10], fotos={f: dict(zellen=100 - i) for i, f in enumerate(FOTOS)}),
                         dict(id="f01", o=[10, 0, 0], d=[0, 1, 0], n=[1, 0, 0], u=[0, 10], fotos={f: dict(zellen=50 - i) for i, f in enumerate(FOTOS[::-1])})]),
          open(os.path.join(dd, "fassade", "fassaden.json"), "w"))
ELEM = [
    dict(seite="dach", element="Dach Teil 0 (Fotodach)", quelle="Fotos: Sichtkegel-Schnitt der Himmelskante aus 336 Fotos (tools/dach_aus_fotos.py)", traufe=38.3, hoehe=50.0, gestalt_quelle=dict(id="fm:dachflaeche_aus_umriss:t", werkzeug="dachflaeche_aus_umriss", art="foto", n_fotos=336)),
    dict(seite="wand", element="Teil 1 (ohne Dachmessung)", quelle="LoD2 Wandoberkante", hoehe=37.0),
    dict(seite="dach", element="Dach als Schichtprofil ab z 37.0 m: Traufe halb 6.35 x 5.92 m", quelle="dichte Wolke, 18 Scheiben je 0.5 m (tools/dach_profil_wolke.py); ersetzt das LoD2/Laser-Dach"),
    dict(seite="dach", element="Traufkasten -d aus Fotos: Ueberstand 1.08 m", quelle="tools/traufe_aus_fotos.py: Kanten-Sweep waagrechter Traufkanten in 97 kalibrierten Fotos", z_unten=37.7, z_oben=38.1, ueberstand=1.08, gestalt_quelle=dict(id="fm:traufe_aus_fotos:t", werkzeug="traufe_aus_fotos", art="foto", n_fotos=97)),
    dict(seite="dach", element="Traufe +d NICHT aus Fotos: weiter aus Wolke/DOM1-Scheiben (vorlaeufig)", quelle="tools/traufe_aus_fotos.py"),
    dict(seite="wand", element="Kasten kasten0: breit 0.63 m, 0.58 m vor der Wand, z 0.00..1.17 m", quelle="dichte Wolke: Rest am Modell (221 Punkte)"),
    dict(seite="wand", element="Band f01 z 17.18-17.56 m, u 0.45..2.33", quelle="tools/linien_bauteile.py: waagerechte Fotokanten (Ebenen-Sweep, 11 Fotos)", z0=17.18, z1=17.56, u0=0.45, u1=2.33, ausladung=0.3, wand_w=0.0, gestalt_quelle=dict(id="fm:linien_bauteile:t", werkzeug="linien_bauteile", art="foto", n_fotos=11)),
    dict(seite="wand", element="Korrektur wl_f00 f00: u -6.08..6.19 z -0.08..36.86", quelle="Abweichungsschleife: Wandebene aus Fotokanten", kennzahl_vorher=1, kennzahl_nachher=2, gestalt_quelle=dict(id="fm:ebenen_schleife:t", werkzeug="ebenen_schleife", art="foto", n_fotos=6)),
    dict(seite="wand", element="Feinrelief mono w00_mono_q.npz", quelle="putz_wandbild.relief_kanten_beleg (triangulierte Fotokanten der Wandebene)", koerper=3, gestalt_quelle=dict(id="fm:putz_wandbild:t", werkzeug="putz_wandbild", art="foto", n_fotos=8)),
]
KOERPER = dict(quelle="tools/wolke_rest.py + tools/koerper_schleife.py", haufen=[
    dict(id="rund0", form="rund", angenommen=True, kasten=[0.85, 21.68, 1.0, 3.95, 24.74, 10.94], kreis=dict(x=1.53, y=22.91, r=1.555, quelle="foto_umriss"), mass_quelle="foto_umriss", umriss=dict(gueltig=True, fotos=97, beobachtungen=900)),
    dict(id="kasten0", form="kasten", angenommen=True, kasten=[3.93, 20.64, 1.0, 4.35, 21.4, 1.38],
         mass=dict(o=[3.595, 20.893], d=[-0.0326, 0.9995], n=[0.9995, 0.0326], u0=-0.2, u1=0.43, w0=-0.03, w1=0.54, z0=1.0, z1=1.17)),
    dict(id="band7", form="band", angenommen=False, kasten=[4, 10, 7, 6, 19, 11])])
json.dump(ELEM, open(os.path.join(od, "elemente.json"), "w")); json.dump(KOERPER, open(os.path.join(od, "audit", "koerper_auto.json"), "w"))
BBOX = "-9,8,6,25,53"

def mess(werte):
    """{zone-praefix: praez} -> teil_fotoform-Bericht (praez = recall je Foto, kleine feste Streuung)."""
    Zn = ET.zonen_ableiten(od, dd, (-9, 8, 6, 25), 53.0); t = {}
    for z in Zn:
        p = next((v for k, v in werte.items() if z.startswith(k)), 0.7)
        t[z] = {f: dict(praez=round(p + 0.01 * (i % 3 - 1), 4), recall=round(p + 0.01 * (i % 3 - 1), 4)) for i, f in enumerate(FOTOS)}
    return dict(teile=t)

def lauf(werte, modus="melden", name="m"):
    mp = os.path.join(td, name + ".json"); json.dump(mess(werte), open(mp, "w")); out = io.StringIO()
    with contextlib.redirect_stdout(out): rc = ET.main([op, "--daten", dd, "--bbox=" + BBOX, "--messung", mp, "--modus", modus])
    return rc, out.getvalue(), json.load(open(os.path.join(od, "audit", "endmodell_tor.json")))

try:
    # 1. Zonen
    Zn = ET.zonen_ableiten(od, dd, (-9, 8, 6, 25), 53.0); nm = sorted(Zn)
    pruef(any(z.startswith("dach_z370-530") for z in nm), f"1a. Dachflaeche 'ab z 37.0' -> Scheibe bis Oberkante {nm}")
    pruef(any(z.startswith("dach_z383-500") for z in nm) and any(z.startswith("traufkasten_z377-381") for z in nm), "1b. Fotodach + Traufkasten (z_unten/z_oben) als Zone")
    pruef(Zn.get("rund_x2y23z1", {}).get("geo", {}).get("art") == "rund", "1c. Treppenturm (koerper rund mit Kreis) -> Rundzone")
    pruef("kasten_x4y21z1" in Zn and Zn["kasten_x4y21z1"]["geo"]["o"] == [3.595, 20.893], "1d. kasten0 -> Kastenzone im Rahmen o/d/n")
    pruef(not any(z.startswith("kasten_z") for z in nm), "1e. Element 'Kasten kasten0' bekommt keine zweite (Scheiben-)Zone")
    pruef(not any(z.startswith("korrektur") for z in nm) and not any("band_x5" in z for z in nm), "1f. ganze Wand (> halbe Hoehe) und nicht angenommener Haufen: keine Zone")
    pruef(Zn.get("band_f01_z172-176", {}).get("fassade") == "f01", "1g. Band mit Fassaden-Id -> Wandzone f01")
    pruef(all("." not in z for z in nm), "1h. Zonennamen ohne Punkt (Name = STL-Datei)")
    F_ = ET.fotos_waehlen(od, dd, Zn); pruef(all(len(v) >= 3 for v in F_.values()) and F_["band_f01_z172-176"][0] == "foto5", "1i. Fotos je Zone (Wandzone: Fotos der Fassade, Rest reihum)")

    # 2. Gegenprobe Wolkenscheiben-Dach
    bp = os.path.join(od, "bestand", "endmodell_tor.json")
    rc, out, J = lauf({"dach_z370": 0.30}, "melden", "g1")
    pruef(rc == 0 and "ENDMODELL ROT: dach_z370-530 NICHT BELEGT" in out and not os.path.exists(bp), f"2a. GEGENPROBE melden: Wolkenscheiben-Dach rot, rc 0, kein Bestand (rc {rc})")
    rc, out, J = lauf({"dach_z370": 0.30}, "streng", "g2"); pruef(rc == 5, f"2b. GEGENPROBE streng: rc 5 (rc {rc})")

    # 3. Nullkontrolle + Bestand
    rc, out, J = lauf({}, "streng", "n1"); pruef(rc == 0 and not J["rot"] and os.path.exists(bp), f"3a. alle belegt -> gruen, Bestand angelegt (rc {rc}, rot {J['rot'][:2]})")
    rc, out, J = lauf({}, "streng", "n2"); pruef(rc == 0 and not J["rot"], f"3b. NULLKONTROLLE derselbe Stand: kein Rot (rc {rc})")
    rc, out, J = lauf({"dach_z383": 0.55}, "streng", "n3")
    pruef(rc == 5 and any("dach_z383-500" in r and "RUECKSCHRITT" in r for r in J["rot"]), f"3c. Dach F1 0,70 -> 0,55 (ueber Sollwert, aber schlechter als Bestand) -> RUECKSCHRITT (rc {rc}, {J['rot'][:2]})")

    # 4. Quellen-Waechter - 29.11.2026 QUELLE ALS FELD: Urteil nur aus dem Feld gestalt_quelle (Foto-Messung >= 3 Fotos) bzw. rolle; Text zaehlt nicht mehr. Standard streng.
    out = io.StringIO()
    with contextlib.redirect_stdout(out): rc = QW.main([op, "--modus", "melden"])
    Q = json.load(open(os.path.join(od, "audit", "quellen_waechter.json"))); rn = " | ".join(r["name"] for r in Q["rot"])
    pruef("Dach als Schichtprofil" in rn and "Kasten kasten0" in rn and "kasten kasten0" in rn and "Traufe +d NICHT" in rn and "Teil 1" in rn,
          f"4a. GEGENPROBE: Wolkenscheiben-Dach, Wolken-kasten (elemente + koerper), Traufe NICHT aus Fotos, LoD2-Teil ohne Fotomass rot: {rn}")
    pruef(not any(k in rn for k in ("Fotodach", "rund0", "Feinrelief", "Traufkasten -d", "Band f01", "Korrektur")), "4b. Eintraege mit gueltiger gestalt_quelle (Fotodach, Turm foto_umriss, Relief, Band, Traufkasten) gruen")
    pruef(rc == 0 and "QUELLE ROT:" in out.getvalue(), "4c. melden: rc 0 + Zeilen 'QUELLE ROT'")
    with contextlib.redirect_stdout(io.StringIO()): rc = QW.main([op])
    pruef(rc == 5, f"4d. Standard = streng: rc 5 (rc {rc})")
    # 4e/4f (29.11.2026, Spec H0 R3/R7): der Nachweisbefehl der Spec nannte den ORDNER statt objekt.json -> '0 Eintraege, 0 rot', rc 0 = falsches Gruen.
    out = io.StringIO()
    qp = os.path.join(od, "audit", "quellen_waechter.json"); os.remove(qp)       # sonst liest die Pruefung den Bericht von 4d
    with contextlib.redirect_stdout(out): rc = QW.main([od])
    Qo = json.load(open(qp)) if os.path.exists(qp) else dict(geprueft=-1, rot=[])
    pruef(rc == 5 and Qo["geprueft"] == Q["geprueft"] and len(Qo["rot"]) == len(Q["rot"]) and Q["geprueft"] > 0, f"4e. Objekt-ORDNER statt objekt.json: gleiches Urteil ({Qo['geprueft']} geprueft, {len(Qo['rot'])} rot; Datei {Q['geprueft']}/{len(Q['rot'])})")
    leer = os.path.join(os.path.dirname(od), "leer_objekt"); os.makedirs(leer, exist_ok=True); out = io.StringIO()
    with contextlib.redirect_stdout(out): rc = QW.main([leer])
    pruef(rc == 3 and "NICHT GEPRUEFT" in out.getvalue(), f"4f. nichts zu pruefen (kein elemente.json/koerper_auto.json) -> rc 3 'NICHT GEPRUEFT', nie stilles Gruen (rc {rc}: {out.getvalue().strip()[:120]})")
    # 4g ROT-PROBE alter Waechter (Regex auf Text): 'Fotos:'/'Fotokanten' im Text OHNE Feld war gruen -> jetzt rot; Feld mit Veto-Quelle / < 3 Fotos rot; rolle basis rot
    g_ = lambda **k: dict(seite="dach", element="x", **k)
    pruef(QW.pruefe_feld(g_(quelle="Fotos: Himmelskante aus 336 Fotos")) is not None, "4g1 Text 'aus 336 Fotos' ohne Feld gestalt_quelle -> ROT (alter Regex-Waechter: gruen)")
    pruef(QW.pruefe_feld(g_(gestalt_quelle=dict(id="fm:wolke:x", werkzeug="wolke", art="foto", n_fotos=50))) is not None, "4g2 gestalt_quelle mit Veto-Quelle (wolke) -> ROT")
    pruef(QW.pruefe_feld(g_(gestalt_quelle=dict(id="fm:traufe_aus_fotos:x", werkzeug="traufe_aus_fotos", art="foto", n_fotos=2))) is not None, "4g3 Foto-Messung aus 2 Fotos (< 3) -> ROT")
    pruef(QW.pruefe_feld(g_(rolle="basis")) is not None and QW.pruefe_feld(g_(rolle="vorgang")) is None, "4g4 rolle basis (LoD2-Grundkoerper) ROT, rolle vorgang (Drucktechnik) nicht Gestalt")
    # 4h Veto-Datei: jedes Veto ROT; nicht_gebaut.json nur Liste
    json.dump(dict(schritte={"dach_aus_profil": [dict(element="Dachflaeche", art="hoehe", quelle="DOM1", text="1,2 m ueber dem Laser", schritt="dach_aus_profil")]}), open(os.path.join(od, "audit", "quellen_veto.json"), "w"))
    json.dump(dict(schritte={"dach_aus_profil": [dict(element="Traufe -n", grund="keine Foto-Messung", fotoauftrag="...")]}), open(os.path.join(od, "audit", "nicht_gebaut.json"), "w"))
    with contextlib.redirect_stdout(io.StringIO()): rc = QW.main([op, "--modus", "melden"])
    Qv = json.load(open(qp)); os.remove(os.path.join(od, "audit", "quellen_veto.json")); os.remove(os.path.join(od, "audit", "nicht_gebaut.json"))
    pruef(len(Qv["rot"]) == len(Q["rot"]) + 1 and any("VETO hoehe" in r["grund"] for r in Qv["rot"]) and len(Qv["nicht_gebaut"]) == 1, f"4h. Veto ROT (+1), nicht_gebaut gelistet ({len(Qv['rot'])} rot, {len(Qv['nicht_gebaut'])} nicht gebaut)")

    # 5. gesamtkette
    import gesamtkette as GK
    GK.notiz = lambda B_, name, ok, **k: B_["schritte"].append(dict(stufe=name, ok=ok, **k))
    def stub(modus):
        def l_(B_, name, cmd, log, ok=(0,), timeout=None, platz=()):
            js = {"quellen_waechter": "quellen_waechter.json", "abdeckung_bauteile": "abdeckung_bauteile.json"}.get(name, "endmodell_tor.json")   # 29.11.: + Abdeckungs-Tor
            json.dump(dict(modus=modus, rot=["dach_z370-530 NICHT BELEGT"]), open(os.path.join(od, "audit", js), "w")); return (5 if modus == "streng" else 0), ""
        return l_
    for modus, soll in (("melden", True), ("streng", False)):
        GK.lauf = stub(modus); Bk = dict(schritte=[])
        with contextlib.redirect_stdout(io.StringIO()): GK.endmodell_tore(Bk, op, od, dd, "/dev/null")
        u = [e for e in Bk["schritte"] if e["stufe"].endswith("_urteil")]
        pruef(len(u) == 3 and all(e["ok"] is soll and e["n_rot"] == 1 for e in u), f"5. gesamtkette {modus}: alle drei Notizen (Quellen, Endmodell, Abdeckung) ok={soll} mit rot")
    src = open(os.path.join(HIER, "gesamtkette.py")).read(); i_call = src.rfind("endmodell_tore(B, ZR, Z, D, log)")
    import re as _re; letzter_bau = max(m.start() for m in _re.finditer(r'bauen\(B, "bauen_', src))
    pruef(i_call > letzter_bau and i_call > src.find('"tools/bestand_tor.py"') and "def endmodell_tore" not in src[i_call - 5:i_call + 40], "5b. Aufruf nach dem letzten Bau (bauen_*) und nach bestand_tor")

    # 6. (30.11. Runde 5) BAUART-INVARIANTEN im Lauf: Zonen-STL des Laufs -> Befund 'bauart unvollstaendig' -> audit/naechste_runde.json (bauteil_schleife)
    import numpy as np, trimesh, rueckprojektion as RP, bauteil_schleife as BS
    def ring(offen):
        L, a_, h, z0 = 60.0, 4.0, 2.0, 434.0; tl = []
        for k, e in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
            e = np.array(e, float); o = e * L / 2; gx = (a_ if e[0] else L + 2 * a_, L + 2 * a_ if e[0] else a_)
            if offen and k == 2:   # nur Stirnbrett + Dachplatte oben auf der Stirn (keine Untersicht)
                st = trimesh.creation.box((1.0 if e[0] else L + 2 * a_, L + 2 * a_ if e[0] else 1.0, h)); st.apply_translation([*(o + e * (a_ - 0.5)), z0 + h / 2])
                da = trimesh.creation.box((*gx, 0.6)); da.apply_translation([*(o + e * a_ / 2), z0 + h + 0.3]); tl += [st, da]
            else:
                b = trimesh.creation.box((*gx, h)); b.apply_translation([*(o + e * a_ / 2), z0 + h / 2]); tl.append(b)
        return trimesh.util.concatenate(tl)
    ztk = next(z for z in sorted(ET.zonen_ableiten(od, dd, (-9, 8, 6, 25), 53.0)) if z.startswith("traufkasten"))
    npf = os.path.join(od, "audit", "naechste_runde.json")
    json.dump(dict(quelle="abdeckung", auftrag=[dict(zone="uhr_f00", befunde=["fehlt"], bauteil="uhr_f00")]), open(npf, "w"))   # Fremdeintrag bleibt stehen
    for offen in (True, False):
        tdir = os.path.join(td, f"teile_{int(offen)}"); os.makedirs(tdir, exist_ok=True); ring(offen).export(os.path.join(tdir, ztk + ".stl"))
        mp = os.path.join(td, "m6.json"); json.dump(mess({}), open(mp, "w"))
        with contextlib.redirect_stdout(io.StringIO()): rc = ET.main([op, "--daten", dd, "--bbox=" + BBOX, "--messung", mp, "--teile_dir", tdir, "--modus", "melden"])
        E = json.load(open(os.path.join(od, "audit", "endmodell_tor.json"))); NR = json.load(open(npf)); ez = E["zonen"][ztk]
        drin = [e for e in NR["auftrag"] if e.get("herkunft") == RP.NR_BAUART]; fremd = [e for e in NR["auftrag"] if e.get("zone") == "uhr_f00"]
        if offen:
            A = BS.naechste_runde(npf); fam = [x["bauteil"] for x in A if ztk in x["zonen"]]
            pruef("bauart unvollstaendig" in ez["befunde"] and not ez["bauart"]["ok"] and [e["zone"] for e in drin] == [ztk] and fremd and fam == ["zeltdach_ueberstand"],
                  f"6a. offener Traufkasten -> 'bauart unvollstaendig' + naechste_runde ({[e['zone'] for e in drin]}), Familie {fam}, Fremdeintrag bleibt {bool(fremd)}")
        else:
            pruef("bauart unvollstaendig" not in ez["befunde"] and ez["bauart"]["ok"] and not drin and fremd,
                  f"6b. geschlossener Traufkasten gruen, alter Bauart-Eintrag ersetzt ({len(drin)}), Fremdeintrag bleibt {bool(fremd)}")
finally:
    pass
print("ERGEBNIS:", "OK" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
