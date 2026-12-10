#!/usr/bin/env python3
"""test_kette_urteil.py - EIN URTEIL JE AENDERUNG (08.12.2026, Methoden-Review Lauf 3 Schritt 2; Rueckblick Doku/projekt/pipeline/rueckblick_tore_1208.md:
Tore melden nur Rot, Gewinne 0 von 2; Bauweise x/N absolut ohne Ort, Nenner wechselt 66 -> 60 -> 64; TOR127 Falsch-Rot).
Synthetisch, ohne GPU, < 2 s. Zwei Mini-Kurzlaeufe (Vorlauf V, Lauf L) mit bestenliste_tor.json, kurzkette_ergebnis.json, Bauweise je Bauteil, Finder-Liste:
  1. NEU      Region nur in L, schlechter auch als der Stand -> NEU (Ort, Kante).
  2. GEERBT   (a) Region in L nicht schlechter als der Stand ('vorlauf'-Referenz fehlt) -> GEERBT 'Bestand gleich schlecht', auch ohne Vorlauf-Nachbar
              (Fall D 1208d TOR130 f01 Sued); (b) Region in V und L <= 3 m, Laenge gleich -> GEERBT 'Vorlauf'.
  3. BESSER   (a) Region schrumpft gegen V (110 -> 67 m, Fall TOR131 Sued-Trauf A->B); (b) Region aus V in L verschwunden.
  4. Gewachsen (>= Faktor) gegen V -> NEU.
  5. Bauweise je Bauteil-ID mit FESTEM Nenner (Stand): Element mit anderen Messzahlen im Namen wird gepaart (GLEICH), katalog -> vektor = BESSER,
     vektor weg = NEU (Ort aus dem Namen), dazu = nicht im Nenner; Nenner bleibt N des Standes, egal wie N des Laufs ist.
  6. Gesamtzeile 'neu schlechter x, geerbt y, besser z'.
  7. Finder-Liste: stl_sha1 passt -> Arbeitsliste Top-N nach Schwere; passt nicht -> ROT 'veraltete Fleckenliste' (rc 5).
  8. Kurzkette: kurzkette.urteil_schreiben(ctx) schreibt urteil.json/urteil.md als reine Ausgabe (E unveraendert, kein neues Rot);
     kurzkette.finder_liste(ctx, lauf_fn=Attrappe) baut den Befehl mit --kameras_wie <fester Fotosatz> und prueft stl_sha1 (veraltet -> ROT-Zeile).
rc 0 = gruen, 1 = FEHLER."""
import os, sys, json, hashlib, tempfile
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []
def pruef(b, t):
    print(("ok   " if b else "FEHLER ") + t)
    if not b: F.append(t)


def region(x, y, z, L, refs):
    return dict(kennung=f"bestenliste@x{x}y{y}z{z}", mitte=[x, y, z], kasten=[[x - .4, y - .4, z - .4], [x + .4, y + .4, z + .4]], laenge_m=L,
                n_schlechter=5, n_besser=1, referenzen=refs)


def bl(rot, unter=()):
    return dict(werkzeug="tools/bestenliste_tor.py", melde_m=10.0, referenzen=[dict(name="main1206d", stl="/x/main.stl"), dict(name="vorlauf", stl="STAND/repo/modelle/stl/o_1-87.stl")],
                rot=list(rot), unter_schwelle=list(unter), gedeckt=[])


def el(nr, name, klasse="vektor_fotomass", wz="w"):
    return dict(datei="elemente.json", nr=nr, seite="wand", name=name, klasse=klasse, werkzeug=wz, stueck=1)


def kurz(wurzel, name, stand, blj, bw=None, bw_stand=None, bestand=None, stl=b"solid a"):
    d = os.path.join(wurzel, name); A = os.path.join(d, "repo", "modelle", "o", "audit"); os.makedirs(os.path.join(d, "bestenliste")); os.makedirs(A)
    os.makedirs(os.path.join(d, "repo", "modelle", "stl")); open(os.path.join(d, "repo", "modelle", "stl", "o_1-87.stl"), "wb").write(stl)
    json.dump(blj, open(os.path.join(d, "bestenliste", "bestenliste_tor.json"), "w"))
    json.dump(dict(ziel="o", stand=stand, aus=d, commit="c" + name, bauweise=dict(), bestand=bestand or dict(rueckschritt=[], zonen={})),
              open(os.path.join(d, "kurzkette_ergebnis.json"), "w"))
    if bw is not None: json.dump(dict(regel="r3", x=sum(e["klasse"] == "vektor_fotomass" for e in bw), N=len(bw), elemente=bw), open(os.path.join(A, "bauweise_bilanz.json"), "w"))
    if bw_stand is not None: json.dump(dict(regel="r3", N=len(bw_stand), elemente=bw_stand), open(os.path.join(d, "bauweise_stand.json"), "w"))
    return d


def main():
    try: import kette_urteil as KU
    except ImportError as e: pruef(False, f"tools/kette_urteil.py fehlt ({e})"); print(f"test_kette_urteil: {len(F)} Fehler"); return 1
    w = __import__("pfade").temp_ordner("kette_urteil_"); stand = os.path.join(w, "STAND")
    os.makedirs(os.path.join(stand, "repo", "modelle", "stl"))
    V = [region(1.0, 1.0, 5.0, 50.0, ["main1206d", "vorlauf"]),          # bleibt gleich -> GEERBT Vorlauf
         region(-7.5, 15.2, 36.4, 110.4, ["main1206d", "vorlauf"]),      # schrumpft auf 67 -> BESSER
         region(9.0, 9.0, 9.0, 40.0, ["main1206d", "vorlauf"]),          # verschwindet -> BESSER
         region(0.0, 0.0, 20.0, 20.0, ["main1206d", "vorlauf"])]         # waechst auf 60 -> NEU
    L = [region(1.5, 1.0, 5.2, 52.0, ["main1206d", "vorlauf"]),
         region(-7.6, 15.0, 36.6, 67.4, ["main1206d", "vorlauf"]),
         region(0.2, 0.0, 20.1, 60.0, ["main1206d", "vorlauf"]),
         region(3.5, 15.8, 27.6, 1604.2, ["main1206d", "vorlauf"]),      # NEU (Gesims Fall B)
         region(-7.6, 14.9, 23.7, 460.9, ["main1206d"])]                 # GEERBT Bestand (TOR130 f01 Sued Fall D)
    bl_V = bl(V); bl_L = bl(L)
    for b in (bl_V, bl_L): b["referenzen"][1]["stl"] = os.path.join(stand, "repo", "modelle", "stl", "o_1-87.stl")
    E_st = [el(0, "Wand f00 (Ebene aus Fotokanten, w -0.405 m zur Fassadenebene)", wz="wandlage_fotokanten"),
            el(1, "Fenster Fassade f00 u -2.22..-1.55 z 23.52..25.38: Form aus Einzelfoto"),
            el(2, "Gesims f00 z 27.31-28.07 m, u -3.52..5.36, Ausladung 0.39 m", wz="linien_bauteile"),
            el(3, "Tordurchfahrt Fassade f00 (spitz, automatisch erkannt)", klasse="katalog", wz=None),
            el(4, "Relief nur Steinoberflaeche", klasse="vorgang", wz=None)]
    E_neu = [el(0, "Wand f00 (Ebene aus Fotokanten, w -0.398 m zur Fassadenebene)", wz="wandlage_fotokanten"),
             el(1, "Fenster Fassade f00 u -2.20..-1.52 z 23.50..25.40: Form aus Einzelfoto"),
             el(3, "Tordurchfahrt Fassade f00 (spitz, aus Fotokanten)", wz="portal_profil"),
             el(5, "Band f01 z 14.59-15.08 m, u -2.30..0.95, Ausladung 0.10 m", wz="linien_bauteile")]
    dV = kurz(w, "kurz_20261208_100000", stand, bl_V)
    dL = kurz(w, "kurz_20261208_110000", stand, bl_L, bw=E_neu, bw_stand=E_st,
              bestand=dict(rueckschritt=["BAUTEIL linie_gesims f00 (Nord, u +0.07, z 27.57, 12.17 x 0.18 m) fehlt gegenueber Bestand"], zonen={"uhr_f00": "besser", "fenster_f04": "gleich"}))
    try: U = KU.urteil(dL, vorlauf=dV)
    except Exception as ex: pruef(False, f"KU.urteil Absturz {type(ex).__name__}: {ex}"); print(f"test_kette_urteil: {len(F)} Fehler"); return 1
    R = {r["kennung"]: r for r in U["regionen"]}
    a = lambda k: (R.get(k) or {}).get("ampel")
    pruef(a("bestenliste@x3.5y15.8z27.6") == "NEU" and R["bestenliste@x3.5y15.8z27.6"]["mitte"] == [3.5, 15.8, 27.6] and R["bestenliste@x3.5y15.8z27.6"]["laenge_m"] == 1604.2,
          f"1 NEU-Region mit Ort und Kantenlaenge ({R.get('bestenliste@x3.5y15.8z27.6')})")
    pruef(a("bestenliste@x-7.6y14.9z23.7") == "GEERBT" and "Bestand" in R["bestenliste@x-7.6y14.9z23.7"]["grund"],
          f"2a nicht schlechter als der Stand -> GEERBT Bestand gleich schlecht ({R.get('bestenliste@x-7.6y14.9z23.7')})")
    pruef(a("bestenliste@x1.5y1.0z5.2") == "GEERBT" and "Vorlauf" in R["bestenliste@x1.5y1.0z5.2"]["grund"], f"2b im Vorlauf gleich gross -> GEERBT Vorlauf ({R.get('bestenliste@x1.5y1.0z5.2')})")
    pruef(a("bestenliste@x-7.6y15.0z36.6") == "BESSER", f"3a Region schrumpft 110,4 -> 67,4 m -> BESSER ({R.get('bestenliste@x-7.6y15.0z36.6')})")
    pruef(a("bestenliste@x9.0y9.0z9.0") == "BESSER" and R["bestenliste@x9.0y9.0z9.0"].get("quelle") == "vorlauf", f"3b Region aus dem Vorlauf verschwunden -> BESSER ({R.get('bestenliste@x9.0y9.0z9.0')})")
    pruef(a("bestenliste@x0.2y0.0z20.1") == "NEU" and "gewachsen" in R["bestenliste@x0.2y0.0z20.1"]["grund"], f"4 Region 20 -> 60 m gewachsen -> NEU ({R.get('bestenliste@x0.2y0.0z20.1')})")
    B = U["bauteile"]; Z = {z["id"]: z for z in B["zeilen"]}
    pruef(B["nenner"] == 4 and B["nenner_quelle"] == "stand", f"5 fester Nenner = Bauteile des Standes ohne vorgang (4), nicht N des Laufs ({B.get('nenner')}, {B.get('nenner_quelle')})")
    amp = {z["ampel"] for z in B["zeilen"] if z["id"].startswith("Gesims")}
    pruef(amp == {"NEU"} and any("27.7" in z["ort"] or "27.69" in z["ort"] for z in B["zeilen"] if z["id"].startswith("Gesims")), f"5 Vektor-Bauteil weg -> NEU mit Ort ({[z for z in B['zeilen'] if z['id'].startswith('Gesims')]})")
    pruef(any(z["id"].startswith("Tordurchfahrt") and z["ampel"] == "BESSER" for z in B["zeilen"]), f"5 katalog -> vektor gepaart -> BESSER ({[z['id'] + ' ' + z['ampel'] for z in B['zeilen']]})")
    pruef(B["zaehl"].get("GLEICH") == 2 and B["dazu"] == 1, f"5 Wand/Fenster trotz anderer Messzahlen gepaart GLEICH (2), Band f01 dazu (1, nicht im Nenner) ({B['zaehl']}, dazu {B.get('dazu')})")
    best = U["bestand"]
    pruef(any(b["ampel"] == "NEU" and "linie_gesims" in b["text"] for b in best) and any(b["ampel"] == "BESSER" and "uhr_f00" in b["text"] for b in best),
          f"5b Bestand-Tor: Rueckschritt NEU, Zone besser BESSER ({best})")
    z = U["zaehl"]
    pruef(U["zeile"].startswith("URTEIL") and f"neu schlechter {z['NEU']}" in U["zeile"] and f"geerbt {z['GEERBT']}" in U["zeile"] and f"besser {z['BESSER']}" in U["zeile"]
          and z["NEU"] >= 4 and z["BESSER"] >= 4, f"6 Gesamtzeile ({U['zeile']})")
    pruef(os.path.exists(os.path.join(dL, "urteil.json")) is False, "Rechnen schreibt nichts (schreiben() getrennt)")
    KU.schreiben(U, dL)
    pruef(os.path.exists(os.path.join(dL, "urteil.json")) and "NEU" in open(os.path.join(dL, "urteil.md")).read(), "urteil.json + urteil.md geschrieben")
    # 7 Finder-Liste
    stl = os.path.join(dL, "repo", "modelle", "stl", "o_1-87.stl"); sha = hashlib.sha1(open(stl, "rb").read()).hexdigest()[:16]
    fl = os.path.join(dL, "repo", "modelle", "o", "audit", "abweichungen_liste.json")
    bef = [dict(id=i + 1, art="fehlt_kante", seite="Nord", mitte=[0, 0, i], schwere=10 - i * 0.1, n_fotos=3, n_sichtbar=4, flaeche_m2=0.1) for i in range(40)] + [dict(id=99, art="ungeprueft", mitte=[0, 0, 0], schwere=0.0)]
    json.dump(dict(stl_sha1=sha, kamera_liste=["a"], fotosatz_sha1="f" * 16, befunde=bef), open(fl, "w"))
    U2 = KU.urteil(dL, vorlauf=dV)
    pruef(not U2["rot"] and len(U2["finder"]["arbeitsliste"]) == 30 and U2["finder"]["arbeitsliste"][0]["schwere"] == 10, f"7 Finder passt -> Top 30 nach Schwere, kein Rot ({U2['finder'].get('zeile')})")
    json.dump(dict(stl_sha1="2d89b781deadbeef", befunde=bef), open(fl, "w"))
    U3 = KU.urteil(dL, vorlauf=dV)
    pruef(any("veraltete Fleckenliste" in r for r in U3["rot"]) and KU.main([dL, "--vorlauf", dV]) == 5, f"7 stl_sha1 passt nicht -> ROT veraltete Fleckenliste, rc 5 ({U3['rot']})")
    os.remove(fl)
    pruef(KU.main([dL, "--vorlauf", dV]) == 0, "ohne Finder-Liste rc 0 (Arbeitsliste fehlt = Hinweis, kein Rot)")
    # 8 Kurzkette
    import kurzkette as KK
    pruef(hasattr(KK, "urteil_schreiben") and hasattr(KK, "finder_liste"), "8 kurzkette.urteil_schreiben + finder_liste vorhanden")
    if hasattr(KK, "urteil_schreiben"):
        ctx = dict(ziel="o", aus=dL, repo=w, R=os.path.join(dL, "repo"), stl=stl, wurzel=w, env=dict(os.environ))
        z_ = KK.urteil_schreiben(ctx)
        pruef(z_.startswith("URTEIL") and os.path.exists(os.path.join(dL, "urteil.json")), f"8 Kurzkette schreibt das Urteil als reine Ausgabe ({z_[:120]})")
    if hasattr(KK, "finder_liste"):
        fs = os.path.join(w, "modelle", "o", "bestand", "finder_fotosatz.json"); os.makedirs(os.path.dirname(fs)); json.dump(dict(kamera_liste=["k1", "k2"]), open(fs, "w"))
        cmds = []

        def attrappe(cmd, aus, ok=True):
            cmds.append(cmd); n = cmd[cmd.index("--name") + 1]; d_ = os.path.join(cmd[cmd.index("--aus") + 1], n); os.makedirs(d_, exist_ok=True)
            json.dump(dict(stl_sha1=sha if ok else "2d89b781deadbeef", kamera_liste=["k1", "k2"], befunde=bef), open(os.path.join(d_, "abweichungen.json"), "w")); return 0
        ctx = dict(ziel="o", aus=dL, repo=w, R=os.path.join(dL, "repo"), stl=stl, wurzel=w, env=dict(os.environ, RCPARK_RAM_MB="8300", RCPARK_GPU_MB="3500"))
        rot, info = KK.finder_liste(ctx, lauf_fn=attrappe)
        c0 = cmds[0] if cmds else []
        pruef(not rot and "--kameras_wie" in c0 and c0[c0.index("--kameras_wie") + 1] == fs and info.get("fotosatz_sha1") and info.get("stl_sha1") == sha
              and json.load(open(fl)).get("fotosatz_sha1") == info["fotosatz_sha1"],
              f"8 Finder-Stufe: fester Fotosatz aus Datei, hash im Ergebnis, Liste nach audit/abweichungen_liste.json ({rot}, {info})")
        rot2, _ = KK.finder_liste(ctx, lauf_fn=lambda c, a: attrappe(c, a, ok=False))
        pruef(any("VERALTETE FLECKENLISTE" in r for r in rot2), f"8 Finder-Liste mit fremdem stl_sha1 -> ROT 'veraltete Fleckenliste' ({rot2})")
        ctx_k = dict(ctx, env=dict(os.environ, RCPARK_JOB="x", RCPARK_RAM_MB="4500", RCPARK_GPU_MB="3500")); n0 = len(cmds)
        rot3, info3 = KK.finder_liste(ctx_k, lauf_fn=attrappe)
        pruef(len(rot3) == 1 and "FINDER-LISTE NICHT GELAUFEN" in rot3[0] and len(cmds) == n0 and "Buchung" in (info3.get("zeile") or "") and info3.get("nicht_gelaufen"),
              f"8 Job-Buchung RAM 4500 < 7500 -> nicht gestartet, ROT 'FINDER-LISTE NICHT GELAUFEN' (nie still scheitern, 09.12.) ({rot3}, {info3.get('zeile')})")
    # 9 Bauteile gegen den VORLAUF (08.12. Fall 1208f/172348: 'Band f00 z11.6'/'Band f01 z14.8' als NEU, obwohl schon im Vorlauf 162452 weg)
    S9 = [el(0, "Band f00 z 11.40-11.88 m, u -6.0..-3.8, Ausladung 0.10 m", wz="linien_bauteile"),     # a: weg in Vorlauf + Lauf -> GEERBT
          el(1, "Band f01 z 14.60-15.08 m, u -2.3..0.95, Ausladung 0.10 m", wz="linien_bauteile"),     # b: im Vorlauf da, im Lauf weg -> NEU
          el(2, "Gesims f02 z 27.31-28.07 m, u -3.5..5.3, Ausladung 0.39 m", wz="linien_bauteile"),    # d: Vektor gehalten -> GLEICH
          el(3, "Fenster Fassade f03 u -1.0..1.0 z 5.0..7.0: Form aus Einzelfoto")]                  # e: Vorlauf schon Raster, Lauf Raster -> GEERBT
    V9 = [S9[1], S9[2], el(3, "Fenster Fassade f03 u -1.0..1.0 z 5.0..7.0: Raster", klasse="raster")]
    L9 = [S9[2], el(3, "Fenster Fassade f03 u -1.0..1.0 z 5.0..7.0: Raster", klasse="raster"),
          el(4, "Leiste f04 z 9.0-9.2 m, u -1.0..1.0, Ausladung 0.05 m", wz="linien_bauteile")]       # c: Stand nicht, Lauf hat -> BESSER
    try: B9 = KU.bauteile_urteil(S9, L9, V9)
    except TypeError as ex: B9 = None; pruef(False, f"9 bauteile_urteil(ES, EN, EV) nimmt keinen Vorlauf ({ex})")
    if B9:
        Z9 = {z["id"].split()[0] + " " + z["id"].split()[1]: z for z in B9["zeilen"]}
        g = lambda k: (Z9.get(k) or {}).get("ampel")
        pruef(g("Band f00") == "GEERBT" and "Vorlauf" in Z9["Band f00"]["grund"], f"9a weg schon im Vorlauf -> GEERBT ({Z9.get('Band f00')})")
        pruef(g("Band f01") == "NEU", f"9b im Vorlauf da, im Lauf weg -> NEU ({Z9.get('Band f01')})")
        pruef(g("Leiste f04") == "BESSER" and B9["nenner"] == 4, f"9c Stand nicht, Lauf hat -> BESSER, Nenner bleibt 4 ({Z9.get('Leiste f04')}, {B9['nenner']})")
        pruef(g("Gesims f02") == "GLEICH" and g("Fenster Fassade") == "GEERBT", f"9d/e Vektor gehalten GLEICH, Raster schon im Vorlauf GEERBT ({g('Gesims f02')}, {g('Fenster Fassade')})")
        pruef(B9["zaehl"] == dict(NEU=1, GEERBT=2, BESSER=1, GLEICH=1), f"9 Zaehlung NEU 1 / GEERBT 2 / BESSER 1 / GLEICH 1 ({B9['zaehl']})")
        B9o = KU.bauteile_urteil(S9, L9)
        pruef(B9o["zaehl"]["NEU"] == 3, f"9 ohne Vorlauf-Bauweise altes Urteil (weg/Raster gegen Stand = NEU 3) ({B9o['zaehl']})")
        dV9 = kurz(w, "kurz_20261208_120000", stand, bl_V, bw=V9); dL9 = kurz(w, "kurz_20261208_130000", stand, bl_L, bw=L9, bw_stand=S9)
        U9 = KU.urteil(dL9, vorlauf=dV9)
        pruef(U9["bauteile"]["zaehl"] == B9["zaehl"] and U9["bauteile"].get("vorlauf_quelle"), f"9 urteil() liest die Vorlauf-Bauweise aus <vorlauf>/repo/.../bauweise_bilanz.json ({U9['bauteile']['zaehl']}, {U9['bauteile'].get('vorlauf_quelle')})")
    __import__("shutil").rmtree(w, ignore_errors=True)
    print(f"test_kette_urteil: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
