#!/usr/bin/env python3
"""uhr_variante.py - RUECKPROJEKTIONS-TOR fuer Turmuhren: Raster (Zeichenmaske der Fotos) gegen Vektor-Baukasten (29.11.2026).

Anlass: Nutzerentscheid 29.11.2026 17:10 "Baukasten ist erlaubt ... wenn wir das 3D-Modell ins Kantenmodell rueckprojizieren und es gut passt" (Memory
feedback-baukasten-erlaubt-mit-rueckprojektion). Die Raster-Uhr (uhren_wandbild.zifferblatt_aus_fotos -> relief_einsatz.koerper_uhr) ist zerrissen
(Stand 1129 032940, audit/neben_detail_uhr_f00.jpg), der Vektor-Baukasten (bauteile.zifferblatt_vektor_flaeche, Masse aus uhren_wandbild.vektor_mass) ist glatt.
Die Kette waehlt je Uhr automatisch:
  vektor  wenn  F1_vektor >= F1_raster - VEKTOR_F1_TOL (gleicher Fotosatz, gepaart ueber die gemeinsamen Fotos der Zone uhr_<fassade>)  UND  Vektor druckbar
  raster  sonst (auch ohne Messung: kein Baukasten ohne Rueckprojektion).
DRUCKBAR (uhren_wandbild.druck_pruefung): erhabene Zeichenflaeche, Inseln < 1 mm^2, Stege < 0,8 mm (Anteil > UHR_STEG_ANTEIL), Zeiger in > 1 Teil = ROT.
Ergebnis je Uhr in audit/uhren_auto.json: variante, f1_vektor, f1_raster, f1_fotos (Zahl gemeinsamer Fotos), f1_zonen (alle Zonen der Fassade), druck_raster,
druck_vektor, variante_grund. Der Generator (bauteile.uhren_aus_json) liest 'variante'.

Aufruf:
  uhr_variante.py <audit/uhren_auto.json> --druck                       Druckbar-Pruefung beider Varianten (Sekunden, CPU), schreibt druck_*
  uhr_variante.py <audit/uhren_auto.json> --ergebnis <dreiervergleich ergebnis.json> [--raster raster --vektor vektor]
      F1 je Zone aus tools/versuche/dreiervergleich_1128/dreiervergleich.py (Messbauten mit UHR_VARIANTE=raster bzw. vektor, gleicher Fotosatz), Entscheidung
  uhr_variante.py <audit/uhren_auto.json> --messen <objekt.json> [--aus <ordner>] [--daten D]
      KETTENSTUFE (gesamtkette 'bauplan_uhren_variante' nach bauen_mit_bauplan): Messbauten UHR_VARIANTE=vektor und =raster (bauen_abnehmen.sh mit RCPARK_NUR_BAUEN=1,
      STL je Variante kopiert), dreiervergleich --nur_zonen uhr_ (sigma_ref raster, gleicher Fotosatz), Entscheidung; gewinnt Vektor, wird neu gebaut (Generator liest 'variante').
      07.12.2026: Messbau der Nicht-Stand-Variante in der Ausgabe-Sandbox (tools/ausgabe_sandbox.py); Endstand = Stand oder Sandbox-Ausgaben uebernommen ->
      in der Kette 1 statt 2 Generatorlaeufe (Lauf 07.12.: Stand raster wiederverwendet, Vektor-Messbau, Vektor gewinnt, Neubau Vektor = derselbe Bau nochmal).
      Nur wenn eine Uhr einen druckbaren Vektor hat - sonst bleibt es ohne Messung beim Raster.
rc 0 = entschieden/geschrieben, 3 = keine Uhr mit Zifferblatt, 4 = keine F1-Zahlen fuer eine Uhr (bleibt raster), 5 = Messbau/Messung gescheitert (bleibt raster).
Test: tools/test_uhr_variante.py. Python: venv-seg (cv2 + manifold3d).
Verwandt: tools/uhren_wandbild.py (vektor_mass/punkte_mass, druck_pruefung), tools/bauteile.py (zifferblatt_vektor_flaeche, uhren_aus_json),
          tools/versuche/dreiervergleich_1128/dreiervergleich.py (Rueckprojektions-F1), tools/bauteil_kreis.py (Foto-F1-Tor je Bauteil).
Vorlaeufer: Hand-Generator schwab_v3 (bauteile.Wand.zifferblatt, Katalog-Ziffern ohne Tor); 21.11.-Verbot "kein Baukasten" (aufgehoben 29.11. nur mit diesem Tor).
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 03.12.2026 (Befund LZ1/KET37/KET38): OpenBLAS startet sonst 28 Faeden, die nach jedem
#   kleinen BLAS-Aufruf spinnen (freiraum_tor: CPU 731 -> 57 s, Wand 82 -> 72 s, JSON bitgleich) - die GPU-Wache sah "viele Kerne ohne GPU". Vor numpy setzen.
import sys, os, json, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
VEKTOR_F1_TOL = 0.01         # Vektor darf hoechstens 0,01 Foto-F1 unter dem Raster liegen (Nutzerauftrag 29.11.: "Vektor nur wenn F1 >= Raster - 0,01")


def flaeche_maske(G, ra, px=0.01):
    """manifold3d CrossSection -> bool-Raster (uhren_wandbild.maske_aus_flaeche)."""
    import uhren_wandbild as UW
    return UW.maske_aus_flaeche([np.asarray(p, float) for p in G.to_polygons()], ra, px)


def druck_beide(npz, V, px=0.01):
    """Druckbar-Pruefung Raster (relief_einsatz.flaeche_raster) und Vektor (bauteile.zifferblatt_vektor_flaeche) auf demselben Raster px. Rueckgabe dict(raster, vektor)."""
    import uhren_wandbild as UW, relief_einsatz as RE, bauteile as BT
    Z = np.load(npz); ra, ri = 0.5 * float(Z["d_aussen"]), 0.5 * float(Z["d_innen"]); d_min = float(Z["d_min"]) if "d_min" in Z.files else 0.8 * 87 / 1000.0; erg = {}
    Gr = RE.flaeche_raster(Z)
    if Gr is not None: erg["raster"] = UW.druck_pruefung(flaeche_maske(Gr, ra, px), px, d_min, ri=ri)
    else: erg["raster"] = UW.druck_pruefung(UW.gold_aus_npz(Z)[0], float(Z["px"]), d_min, ri=ri)       # ohne Konturen baut der Generator das Hoehenfeld
    if V: erg["vektor"] = UW.druck_pruefung(flaeche_maske(BT.zifferblatt_vektor_flaeche(V, d_min), ra, px), px, d_min, ri=ri)
    return erg


def f1_gepaart(E, zone, a, b):
    """Mittlere Foto-F1 der Modelle a und b in einer Zone von dreiervergleich ergebnis.json ueber die GEMEINSAMEN Fotos. Rueckgabe (f1_a, f1_b, n) oder None."""
    Mo = ((E.get("zonen") or {}).get(zone) or {}).get("modelle") or {}
    fa, fb = (Mo.get(a) or {}).get("f1_je_foto") or {}, (Mo.get(b) or {}).get("f1_je_foto") or {}
    ge = sorted(set(fa) & set(fb))
    if not ge: return None
    return float(np.mean([fa[f] for f in ge])), float(np.mean([fb[f] for f in ge])), len(ge)


def entscheiden(f1_v, f1_r, druck_v, tol=VEKTOR_F1_TOL):
    """Regel des Tors. f1_* None = nicht gemessen. Rueckgabe (variante, grund)."""
    if f1_v is None or f1_r is None: return "raster", "Rueckprojektion nicht gemessen - kein Baukasten ohne Tor"
    if not (druck_v or {}).get("ok"): return "raster", "Vektor nicht druckbar: " + str((druck_v or {}).get("grund", "nicht geprueft"))
    if f1_v >= f1_r - tol: return "vektor", f"F1 Vektor {f1_v:.3f} >= Raster {f1_r:.3f} - {tol} und druckbar"
    return "raster", f"F1 Vektor {f1_v:.3f} < Raster {f1_r:.3f} - {tol}"


def alle_raster(J):
    """True, wenn der zuletzt gebaute Stand jede Uhr als Raster baut (keine UHR_VARIANTE erzwungen, 'variante' fehlt oder raster) - Bedingung fuer --stand_ist_raster."""
    if os.environ.get("UHR_VARIANTE"): return False
    return all((U.get("variante") or "raster") == "raster" for F in J.values() for U in F.get("uhren", []))


def stand_variante(J):
    """Variante, mit der der zuletzt gebaute Stand JEDE Uhr baut ('raster'/'vektor'; fehlend = raster), None bei gemischt oder erzwungener UHR_VARIANTE.
    07.12.2026: Verallgemeinerung von alle_raster - der Stand ersetzt den Messbau DIESER Variante (Kette 07.12.: Stand raster -> Vektor gewinnt)."""
    if os.environ.get("UHR_VARIANTE"): return None
    v = {(U.get("variante") or "raster") for F in J.values() for U in F.get("uhren", [])}
    return v.pop() if len(v) == 1 else ("raster" if not v else None)


def sandbox_uebernehmen(info):
    """Ausgaben des Sandbox-Messbaus (info['sandbox']) in die echten Ordner schreiben - ersetzt einen Neubau mit derselben Variante (gleicher Generator, gleiche
    Eingaben bis auf die Messwerte f1_* in uhren_auto.json, die nur in den Beleg gehen -> beleg_f1_nachtragen). Atomar je Datei (Kopie + os.replace), geloeschte
    Dateien werden geloescht. Rueckgabe Zahl der Dateien."""
    import shutil, ausgabe_sandbox as AS
    S = info["sandbox"]; g = AS.geschrieben(S["arb"], S["ordner"]); n = 0
    for p, art in sorted(g.items()):
        if art == "D":
            if os.path.lexists(p) and not os.path.isdir(p): os.remove(p); n += 1
            continue
        q = AS.datei(S["arb"], S["ordner"], p)
        if not q: continue
        os.makedirs(os.path.dirname(p), exist_ok=True); t = p + ".uhr_uebernahme.tmp"; shutil.copyfile(q, t); os.replace(t, p); n += 1
    return n


def sandbox_weg(info):
    import ausgabe_sandbox as AS
    S = (info or {}).pop("sandbox", None)
    if S: AS.aufraeumen(S["arb"])


def beleg_f1_nachtragen(elemente, J):
    """Messwerte f1_vektor/f1_raster je Uhr in den Uhr-Beleg von elemente.json (wie bauteile.uhren_aus_json sie beim Bau schreibt: Eintrag mit 'f1_vektor',
    element 'Uhr <fid> (...'); Format wie der Generator (indent=1, ensure_ascii=False). Nur noetig, wenn kein Neubau nach der Entscheidung laeuft."""
    if not os.path.exists(elemente): return 0
    E = json.load(open(elemente)); n = 0
    for fid, F in J.items():
        for U in F.get("uhren", []):
            for e in E:
                if isinstance(e, dict) and "f1_vektor" in e and str(e.get("element", "")).startswith(f"Uhr {fid} "):
                    e["f1_vektor"], e["f1_raster"] = U.get("f1_vektor"), U.get("f1_raster"); n += 1
    t = elemente + ".tmp"; json.dump(E, open(t, "w"), indent=1, ensure_ascii=False); os.replace(t, elemente)
    return n


def messbauten(objekt, aus, daten=None, py=None, direkt=False, stand_ist_raster=False, info=None, stand_var=None):
    """Messbauten beider Varianten + dreiervergleich (Uhr-Zonen). Rueckgabe Pfad ergebnis.json oder None. Objekt liegt unter <R0>/modelle/<ziel>/objekt.json.
    stand_ist_raster (30.11.2026, Befund LZ1: Stufe 20,9 min = 3 Generatorlaeufe): das STL auf der Platte ist der Raster-Bau (Kette: bauen_mit_bauplan direkt davor,
    gleicher Befehl, alle Uhren raster - alle_raster). Dann wird es als raster.stl kopiert statt neu gebaut (Generator deterministisch: gleiche Eingabe ->
    gleiches STL, Beleg Logbuch LZ1); danach liegt der VEKTOR-Stand auf der Platte -> der Aufrufer baut den Endstand immer neu.
    07.12.2026 (Laufzeit Kurzkette, Raster-Neubau ~1,5 min auf dem kritischen Pfad): der VEKTOR-Messbau laeuft in der Ausgabe-Sandbox (tools/ausgabe_sandbox.py,
    overlayfs ueber Objektordner + STL-Ordner) - die echten Ausgaben (STL, elemente.json, relief/, audit/*.json) bleiben unberuehrt, der Neubau entfaellt.
    Gewinnt danach die Sandbox-Variante, uebernimmt der Aufrufer deren Ausgaben (sandbox_uebernehmen) statt neu zu bauen.
    stand_var (07.12.): Variante des Stands auf der Platte (stand_variante) - dieser Messbau wird durch den Stand ersetzt (stand_ist_raster = stand_var 'raster').
    info (dict, optional) bekommt stand_beruehrt (ein Messbau hat die echten Ausgaben ueberschrieben), stand_variante (Variante, die danach auf der Platte liegt,
    None = unbekannt) und sandbox (Arbeitsordner des Sandbox-Messbaus, der Aufrufer raeumt mit sandbox_weg auf; ohne info wird sofort aufgeraeumt)."""
    import subprocess, shutil
    import ausgabe_sandbox as AS
    eigen = info is None; info = {} if info is None else info; info.update(stand_beruehrt=False, stand_variante=None)
    stand_var = stand_var or ("raster" if stand_ist_raster else None)
    od = os.path.dirname(os.path.abspath(objekt)); ziel = os.path.basename(od); R0 = os.path.dirname(os.path.dirname(od)); O = json.load(open(objekt))
    stl = O["stl"] if os.path.isabs(O["stl"]) else os.path.join(R0, O["stl"]); py = py or sys.executable; os.makedirs(aus, exist_ok=True); st = {}
    if stand_var and os.path.exists(stl):
        st[stand_var] = os.path.join(aus, f"{stand_var}.stl"); shutil.copy2(stl, st[stand_var]); info["stand_variante"] = stand_var
        print(f"Messbau {stand_var}: Stand auf der Platte wiederverwendet ({stl})")
    offen = [v for v in ("vektor", "raster") if v not in st]                # raster zuletzt: danach liegt der bisherige Stand auf der Platte
    for var in offen:
        env = dict(os.environ, UHR_VARIANTE=var, RCPARK_NUR_BAUEN="1")
        # direkt (nur Messplatz ausserhalb der Kette, z. B. geteilter Pod): Generator-Befehl aus objekt.json ohne bauen_abnehmen-Tore (Platz/Sperre gelten dort fuer fremde Laeufe)
        bc = ["bash", "-c", O["generator"]] if direkt else ["bash", "tools/bauen_abnehmen.sh", ziel]
        # In die Sandbox: jeder Messbau ausser dem letzten ohne Stand-Wiederverwendung (der Raster-Messbau ohne Stand IST der Endstand, liegt wie bisher auf der Platte)
        sb = (bool(stand_var) or var != offen[-1]) and "sandbox" not in info and AS.verfuegbar()
        if sb:
            import tempfile, pfade                                         # Arbeitsordner NICHT unter od (Overlay-Oberschicht darf nicht in der Unterschicht liegen)
            arb = tempfile.mkdtemp(prefix=f"uhr_sandbox_{var}_", dir=pfade.temp_wurzel()); ordner = [od, os.path.dirname(stl)]
            rc, txt = AS.lauf(bc, ordner, arb, cwd=R0, env=env); q = AS.datei(arb, ordner, stl)
            if rc == 97: print(f"Messbau {var}: Sandbox liess sich nicht aufbauen - alter Weg (Stand wird ueberschrieben, Neubau folgt)"); sb = False
        if not sb:
            r = subprocess.run(bc, cwd=R0, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); rc, txt, q = r.returncode, r.stdout, stl
            info["stand_beruehrt"] = True; info["stand_variante"] = var
        open(os.path.join(aus, f"bau_{var}.log"), "w").write(txt)
        if rc not in (0, 1) or not q or not os.path.exists(q):
            print(f"Messbau {var} gescheitert (rc {rc}{', kein STL in der Sandbox' if sb and not q else ''}), Log {aus}/bau_{var}.log")
            if sb: AS.aufraeumen(arb)
            sandbox_weg(info); return None
        st[var] = os.path.join(aus, f"{var}.stl"); shutil.copy2(q, st[var])
        if sb:
            g = AS.geschrieben(arb, ordner); json.dump(dict(sorted(g.items())), open(os.path.join(aus, f"sandbox_{var}_ausgaben.json"), "w"), indent=0)
            print(f"Messbau {var} in der Ausgabe-Sandbox: {len(g)} Ausgaben abgefangen, Stand unberuehrt"); info["sandbox"] = dict(var=var, arb=arb, ordner=ordner)
    if eigen: sandbox_weg(info)
    cmd = [py, "-W", "ignore", "-I", os.path.join(HIER, "versuche", "dreiervergleich_1128", "dreiervergleich.py"), "--objekt", objekt, "--aus", os.path.join(aus, "dv"),
           "--stl", f"raster={st['raster']}", "--stl", f"vektor={st['vektor']}", "--sigma_ref", "raster", "--nur_zonen", "uhr_"] + (["--daten", daten] if daten else [])
    r = subprocess.run(cmd, cwd=R0, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); open(os.path.join(aus, "dreiervergleich.log"), "w").write(r.stdout)
    e = os.path.join(aus, "dv", "ergebnis.json"); print("\n".join(r.stdout.strip().splitlines()[-6:]))
    if r.returncode == 0 and os.path.exists(e): return e
    sandbox_weg(info); return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("uhren_json"); ap.add_argument("--druck", action="store_true"); ap.add_argument("--ergebnis")
    ap.add_argument("--raster", default="raster"); ap.add_argument("--vektor", default="vektor"); ap.add_argument("--messen", metavar="OBJEKT_JSON")
    ap.add_argument("--aus"); ap.add_argument("--daten"); ap.add_argument("--direkt", action="store_true", help="Messbauten mit dem Generator-Befehl direkt (Messplatz ausserhalb der Kette)")
    ap.add_argument("--stand_ist_raster", action="store_true", help="STL auf der Platte = frischer Bau dieses Stands (Kette: bauen_mit_bauplan direkt davor) - Raster-Messbau wiederverwenden, wenn alle Uhren raster")
    a = ap.parse_args(); mi = {}
    J = json.load(open(a.uhren_json)); au = os.path.dirname(os.path.abspath(a.uhren_json))
    # --stand_ist_raster (Name historisch): STL auf der Platte = frischer Bau mit den Varianten aus uhren_auto.json -> ersetzt den Messbau dieser Variante (stand_variante)
    sv_ = stand_variante(J) if (a.messen and a.stand_ist_raster and not a.direkt) else None
    if a.stand_ist_raster and a.messen and not sv_: print("--stand_ist_raster ignoriert: " + ("--direkt" if a.direkt else "Uhren gemischt bzw. UHR_VARIANTE gesetzt") + " - beide Messbauten")
    if a.messen:
        a.druck = True; kand = []
        for F in J.values():
            for U in F.get("uhren", []):
                zb = os.path.join(au, U["zifferblatt"]) if U.get("zifferblatt") else ""
                if zb and os.path.exists(zb):
                    import uhren_wandbild as UW; U["vektor"] = U.get("vektor") or UW.vektor_mass(zb); D = druck_beide(zb, U["vektor"]); U["druck_raster"], U["druck_vektor"] = D.get("raster"), D.get("vektor")
                    if (U["druck_vektor"] or {}).get("ok"): kand.append(U)
        json.dump(J, open(a.uhren_json, "w"), indent=1)
        if not kand: print("keine Uhr mit druckbarem Vektor - keine Messung, Raster bleibt"); a.messen = None
        else:
            mi = {}; a.ergebnis = messbauten(a.messen, a.aus or os.path.join(au, "uhr_variante"), a.daten, direkt=a.direkt, stand_var=sv_, info=mi)
            if not a.ergebnis:
                print("UHR-VARIANTE: Messung gescheitert - Raster bleibt")
                if sv_ and mi.get("stand_variante") != stand_variante(json.load(open(a.uhren_json))):
                    print(f"Neubau (auf der Platte liegt {mi.get('stand_variante')}) rc {neubau(a.messen)}")
                return 5
            J = json.load(open(a.uhren_json))
    E = json.load(open(a.ergebnis)) if a.ergebnis else None
    n_uhr, fehlt = 0, 0
    for fid, F in J.items():
        for U in F.get("uhren", []):
            zb = os.path.join(au, U["zifferblatt"]) if U.get("zifferblatt") else ""
            if not zb or not os.path.exists(zb): continue
            n_uhr += 1
            if a.druck or "druck_raster" not in U:
                if not U.get("vektor"):
                    import uhren_wandbild as UW; U["vektor"] = UW.vektor_mass(zb)
                D = druck_beide(zb, U.get("vektor")); U["druck_raster"] = D.get("raster"); U["druck_vektor"] = D.get("vektor")
            f1v = f1r = None
            if E:
                zonen = sorted(z for z in (E.get("zonen") or {}) if z == f"uhr_{fid}" or z.startswith(f"uhr_{fid}_"))
                U["f1_zonen"] = {}
                for z in zonen:
                    g = f1_gepaart(E, z, a.vektor, a.raster)
                    if g: U["f1_zonen"][z] = dict(f1_vektor=round(g[0], 4), f1_raster=round(g[1], 4), fotos=g[2])
                haupt = U["f1_zonen"].get(f"uhr_{fid}")
                if haupt: f1v, f1r = haupt["f1_vektor"], haupt["f1_raster"]; U["f1_fotos"] = haupt["fotos"]
                else: fehlt += 1
                U["f1_vektor"], U["f1_raster"] = f1v, f1r
            if E or "variante" not in U:
                U["variante"], U["variante_grund"] = entscheiden(U.get("f1_vektor"), U.get("f1_raster"), U.get("druck_vektor"))
            dr, dv = U.get("druck_raster") or {}, U.get("druck_vektor") or {}
            print(f"{fid}: Uhr u {U['u']:.2f} z {U['z']:.2f}: VARIANTE {U['variante']} ({U['variante_grund']}); F1 vektor {U.get('f1_vektor')} raster {U.get('f1_raster')} "
                  f"({U.get('f1_fotos')} Fotos); druckbar raster {'ja' if dr.get('ok') else 'NEIN'} (Inseln {dr.get('inseln')}, Stege {dr.get('steg_anteil')}, Zeigerteile {dr.get('zeiger_teile')}), "
                  f"vektor {'ja' if dv.get('ok') else 'NEIN'} (Inseln {dv.get('inseln')}, Stege {dv.get('steg_anteil')}, Zeigerteile {dv.get('zeiger_teile')})")
    json.dump(J, open(a.uhren_json, "w"), indent=1)
    if a.messen and not a.direkt:
        # 07.12.2026: Endstand = Varianten der Entscheidung. Liegt er schon auf der Platte (Stand) oder in der Sandbox (Messbau derselben Variante), kein Neubau;
        # nur die Messwerte f1_* (gehen allein in den Beleg) in elemente.json nachtragen. Sonst (gemischt, Sandbox fehlt) wie bisher neu bauen.
        soll = stand_variante(J); ist = mi.get("stand_variante"); sbv = (mi.get("sandbox") or {}).get("var")
        ej = os.path.join(os.path.dirname(os.path.abspath(a.messen)), "elemente.json")
        if soll and soll == ist:
            print(f"Kein Neubau: Endstand {soll} liegt unveraendert auf der Platte (Beleg f1 nachgetragen: {beleg_f1_nachtragen(ej, J)} Uhr(en))")
        elif soll and soll == sbv:
            print(f"Kein Neubau: Endstand {soll} = Sandbox-Messbau, {sandbox_uebernehmen(mi)} Ausgaben uebernommen (Beleg f1 nachgetragen: {beleg_f1_nachtragen(ej, J)} Uhr(en))")
        else:
            print(f"Neubau (Endstand {soll or 'gemischt'}, auf der Platte {ist}) rc {neubau(a.messen)}")
    sandbox_weg(mi)
    return 3 if not n_uhr else (4 if fehlt else 0)


def neubau(objekt):
    """Endstand mit den Varianten aus uhren_auto.json bauen (bauen_abnehmen.sh, RCPARK_NUR_BAUEN=1). -> rc."""
    import subprocess
    od = os.path.dirname(os.path.abspath(objekt)); R0 = os.path.dirname(os.path.dirname(od))
    return subprocess.run(["bash", "tools/bauen_abnehmen.sh", os.path.basename(od)], cwd=R0, env=dict(os.environ, RCPARK_NUR_BAUEN="1"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


if __name__ == "__main__": sys.exit(main())
