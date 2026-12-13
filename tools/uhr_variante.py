#!/usr/bin/env python3
"""uhr_variante.py - RUECKPROJEKTIONS-TOR fuer Turmuhren: Raster (Zeichenmaske der Fotos) gegen Vektor-Baukasten (29.11.2026).

Anlass: Nutzerentscheid 29.11.2026 17:10 "Baukasten ist erlaubt ... wenn wir das 3D-Modell ins Kantenmodell rueckprojizieren und es gut passt" (Memory
feedback-baukasten-erlaubt-mit-rueckprojektion). Die Raster-Uhr (uhren_wandbild.zifferblatt_aus_fotos -> relief_einsatz.koerper_uhr) ist zerrissen
(Stand 1129 032940, audit/neben_detail_uhr_f00.jpg), der Vektor-Baukasten (bauteile.zifferblatt_vektor_flaeche, Masse aus uhren_wandbild.vektor_mass) ist glatt.
Die Kette waehlt je Uhr automatisch:
  vektor  wenn  F1_vektor >= F1_raster - VEKTOR_F1_TOL (gleicher Fotosatz, gepaart ueber die gemeinsamen Fotos der Zone uhr_<fassade>)  UND  Vektor druckbar
  raster  sonst (auch ohne Messung: kein Baukasten ohne Rueckprojektion).
  v3      13.12.2026: V3-Baukasten (U['v3'], Uhr auf gepeilter Wandebene, tools/uhr_auf_ebene.py) - dritter Messbau UHR_VARIANTE=v3, nur wenn F1_v3 >= F1 der
          Wahl oben - VEKTOR_F1_TOL (gleiche Fotos); vorher baute der Generator V3 ungemessen (Kurzketten uhr_f00 -0,18 bis -0,21).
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


def f1_gepaart_n(E, zone, namen):
    """Mittlere Foto-F1 mehrerer Modelle ueber die Fotos, die ALLE haben. -> (dict name: f1, n) oder None."""
    Mo = ((E.get("zonen") or {}).get(zone) or {}).get("modelle") or {}; F = [(Mo.get(n) or {}).get("f1_je_foto") or {} for n in namen]
    ge = sorted(set.intersection(*[set(f) for f in F])) if F else []
    if not ge: return None
    return {n: float(np.mean([f[x] for x in ge])) for n, f in zip(namen, F)}, len(ge)


def entscheiden_v3(f1_v3, f1_wahl, wahl, grund, tol=VEKTOR_F1_TOL):
    """13.12.2026 (wand-stufe-1213): V3-Baukasten (Uhr auf gepeilter Wandebene) nur mit Rueckprojektion: F1_v3 >= F1 der Tor-Wahl (raster/vektor) - tol,
    gleiche Fotos. Ohne Messung kein V3 (kein Baukasten ohne Tor). -> (variante, grund)."""
    if f1_v3 is None or f1_wahl is None: return wahl, grund + "; V3 nicht gemessen - kein V3 ohne Tor"
    if f1_v3 >= f1_wahl - tol: return "v3", f"F1 V3 {f1_v3:.3f} >= {wahl} {f1_wahl:.3f} - {tol}"
    return wahl, grund + f"; V3 verworfen: F1 V3 {f1_v3:.3f} < {wahl} {f1_wahl:.3f} - {tol}"


def alle_raster(J):
    """True, wenn der zuletzt gebaute Stand jede Uhr als Raster baut (keine UHR_VARIANTE erzwungen, 'variante' fehlt oder raster) - Bedingung fuer --stand_ist_raster."""
    if os.environ.get("UHR_VARIANTE"): return False
    return all((U.get("variante") or "raster") == "raster" for F in J.values() for U in F.get("uhren", []))


def einheitlich(J):
    """'raster'/'vektor', wenn uhren_auto.json JEDE Uhr mit dieser Variante baut (fehlend = raster), sonst None (gemischt)."""
    v = {(U.get("variante") or "raster") for F in J.values() for U in F.get("uhren", [])}
    return v.pop() if len(v) == 1 else None


def beleg_f1_nachtragen(elemente, J):
    """Messwerte f1_vektor/f1_raster je Uhr in den Uhr-Beleg von elemente.json, wie bauteile.uhren_aus_json sie beim Bau schreibt (Eintrag mit 'f1_vektor',
    element 'Uhr <fid> (...'); Format wie baukasten_gen (indent=1, ensure_ascii=False). Nur noetig, wenn nach der Entscheidung kein Neubau laeuft. -> Zahl Eintraege."""
    if not os.path.exists(elemente): return 0
    E = json.load(open(elemente)); n = 0
    for fid, F in J.items():
        for U in F.get("uhren", []):
            for e in E:
                if isinstance(e, dict) and "f1_vektor" in e and str(e.get("element", "")).startswith(f"Uhr {fid} "):
                    e["f1_vektor"], e["f1_raster"] = U.get("f1_vektor"), U.get("f1_raster"); n += 1
    t = elemente + ".tmp"; json.dump(E, open(t, "w"), indent=1, ensure_ascii=False); os.replace(t, elemente)
    return n


def messbauten(objekt, aus, daten=None, py=None, direkt=False, stand_ist_raster=False, info=None):
    """Messbauten beider Varianten + dreiervergleich (Uhr-Zonen). Rueckgabe Pfad ergebnis.json oder None. Objekt liegt unter <R0>/modelle/<ziel>/objekt.json.
    stand_ist_raster (30.11.2026, Befund LZ1: Stufe 20,9 min = 3 Generatorlaeufe): das STL auf der Platte ist der Raster-Bau (Kette: bauen_mit_bauplan direkt davor,
    gleicher Befehl, alle Uhren raster - alle_raster). Dann wird es als raster.stl kopiert statt neu gebaut (Generator deterministisch: gleiche Eingabe ->
    gleiches STL, Beleg Logbuch LZ1); danach liegt der VEKTOR-Stand auf der Platte.
    info (dict, 10.12.2026): bekommt 'zuletzt' = Variante des letzten Messbaus, dessen Ausgaben jetzt auf der Platte liegen (None = keiner gebaut) - der Aufrufer
    baut nur neu, wenn die Entscheidung davon abweicht."""
    import subprocess, shutil
    info = {} if info is None else info; info["zuletzt"] = None
    od = os.path.dirname(os.path.abspath(objekt)); ziel = os.path.basename(od); R0 = os.path.dirname(os.path.dirname(od)); O = json.load(open(objekt))
    stl = O["stl"] if os.path.isabs(O["stl"]) else os.path.join(R0, O["stl"]); py = py or sys.executable; os.makedirs(aus, exist_ok=True); st = {}
    if stand_ist_raster and os.path.exists(stl):
        st["raster"] = os.path.join(aus, "raster.stl"); shutil.copy2(stl, st["raster"]); print(f"Messbau raster: Stand auf der Platte wiederverwendet ({stl})")
    mit_v3 = os.environ.get("OHNE_UHR_V3") != "1" and any(isinstance(U.get("v3"), dict) for F in json.load(open(os.path.join(od, "audit", "uhren_auto.json"))).values()
                                                          if isinstance(F, dict) for U in F.get("uhren", [])) if os.path.exists(os.path.join(od, "audit", "uhren_auto.json")) else False
    for var in (("v3",) if mit_v3 else ()) + ("vektor", "raster"):         # raster zuletzt: danach liegt der bisherige Stand auf der Platte
        if var in st: continue
        env = dict(os.environ, UHR_VARIANTE=var, RCPARK_NUR_BAUEN="1")
        # direkt (nur Messplatz ausserhalb der Kette, z. B. geteilter Pod): Generator-Befehl aus objekt.json ohne bauen_abnehmen-Tore (Platz/Sperre gelten dort fuer fremde Laeufe)
        bc = ["bash", "-c", O["generator"]] if direkt else ["bash", "tools/bauen_abnehmen.sh", ziel]
        r = subprocess.run(bc, cwd=R0, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); info["zuletzt"] = None if direkt else var
        open(os.path.join(aus, f"bau_{var}.log"), "w").write(r.stdout)
        if r.returncode not in (0, 1) or not os.path.exists(stl): print(f"Messbau {var} gescheitert (rc {r.returncode}), Log {aus}/bau_{var}.log"); return None
        st[var] = os.path.join(aus, f"{var}.stl"); shutil.copy2(stl, st[var])
    cmd = [py, "-W", "ignore", "-I", os.path.join(HIER, "versuche", "dreiervergleich_1128", "dreiervergleich.py"), "--objekt", objekt, "--aus", os.path.join(aus, "dv"),
           "--stl", f"raster={st['raster']}", "--stl", f"vektor={st['vektor']}"] + (["--stl", f"v3={st['v3']}"] if "v3" in st else []) + [
           "--sigma_ref", "raster", "--nur_zonen", "uhr_"] + (["--daten", daten] if daten else [])
    r = subprocess.run(cmd, cwd=R0, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); open(os.path.join(aus, "dreiervergleich.log"), "w").write(r.stdout)
    e = os.path.join(aus, "dv", "ergebnis.json"); print("\n".join(r.stdout.strip().splitlines()[-6:]))
    return e if r.returncode == 0 and os.path.exists(e) else None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("uhren_json"); ap.add_argument("--druck", action="store_true"); ap.add_argument("--ergebnis")
    ap.add_argument("--raster", default="raster"); ap.add_argument("--vektor", default="vektor"); ap.add_argument("--messen", metavar="OBJEKT_JSON")
    ap.add_argument("--aus"); ap.add_argument("--daten"); ap.add_argument("--direkt", action="store_true", help="Messbauten mit dem Generator-Befehl direkt (Messplatz ausserhalb der Kette)")
    ap.add_argument("--stand_ist_raster", action="store_true", help="STL auf der Platte = frischer Bau dieses Stands (Kette: bauen_mit_bauplan direkt davor) - Raster-Messbau wiederverwenden, wenn alle Uhren raster")
    a = ap.parse_args(); mi = {}
    J = json.load(open(a.uhren_json)); au = os.path.dirname(os.path.abspath(a.uhren_json))
    wv_ = bool(a.messen and a.stand_ist_raster and not a.direkt and alle_raster(J))      # Raster-Messbau aus dem Stand -> Endstand immer neu bauen (Vektor lag zuletzt)
    if a.stand_ist_raster and a.messen and not wv_: print("--stand_ist_raster ignoriert: " + ("--direkt" if a.direkt else "nicht alle Uhren raster bzw. UHR_VARIANTE gesetzt") + " - Raster-Messbau wird gebaut")
    if a.messen:
        a.druck = True; kand = []
        for F in J.values():
            for U in F.get("uhren", []):
                zb = os.path.join(au, U["zifferblatt"]) if U.get("zifferblatt") else ""
                if zb and os.path.exists(zb):
                    import uhren_wandbild as UW; U["vektor"] = U.get("vektor") or UW.vektor_mass(zb); D = druck_beide(zb, U["vektor"]); U["druck_raster"], U["druck_vektor"] = D.get("raster"), D.get("vektor")
                    if (U["druck_vektor"] or {}).get("ok") or (isinstance(U.get("v3"), dict) and os.environ.get("OHNE_UHR_V3") != "1"): kand.append(U)
        json.dump(J, open(a.uhren_json, "w"), indent=1)
        if not kand: print("keine Uhr mit druckbarem Vektor - keine Messung, Raster bleibt"); a.messen = None
        else:
            a.ergebnis = messbauten(a.messen, a.aus or os.path.join(au, "uhr_variante"), a.daten, direkt=a.direkt, stand_ist_raster=wv_, info=mi)
            if not a.ergebnis:
                print("UHR-VARIANTE: Messung gescheitert - Raster bleibt")
                if wv_: print(f"Neubau Raster-Stand (Vektor-Messbau lag zuletzt) rc {neubau(a.messen)}")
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
            if E or "variante" not in U or U.get("variante") == "v3":
                U["variante"], U["variante_grund"] = entscheiden(U.get("f1_vektor"), U.get("f1_raster"), U.get("druck_vektor"))
                f3 = fw = None
                if E and isinstance(U.get("v3"), dict):
                    g3 = f1_gepaart_n(E, f"uhr_{fid}", ["v3", U["variante"]])
                    if g3: f3, fw = g3[0]["v3"], g3[0][U["variante"]]; U["f1_v3_fotos"] = g3[1]
                U["f1_v3"] = None if f3 is None else round(f3, 4)
                if isinstance(U.get("v3"), dict): U["variante"], U["variante_grund"] = entscheiden_v3(f3, fw, U["variante"], U["variante_grund"])
            dr, dv = U.get("druck_raster") or {}, U.get("druck_vektor") or {}
            print(f"{fid}: Uhr u {U['u']:.2f} z {U['z']:.2f}: VARIANTE {U['variante']} ({U['variante_grund']}); F1 vektor {U.get('f1_vektor')} raster {U.get('f1_raster')} v3 {U.get('f1_v3')} "
                  f"({U.get('f1_fotos')} Fotos); druckbar raster {'ja' if dr.get('ok') else 'NEIN'} (Inseln {dr.get('inseln')}, Stege {dr.get('steg_anteil')}, Zeigerteile {dr.get('zeiger_teile')}), "
                  f"vektor {'ja' if dv.get('ok') else 'NEIN'} (Inseln {dv.get('inseln')}, Stege {dv.get('steg_anteil')}, Zeigerteile {dv.get('zeiger_teile')})")
    json.dump(J, open(a.uhren_json, "w"), indent=1)
    if a.messen and not a.direkt: endstand(J, a.messen, mi.get("zuletzt"), wv_ and bool(a.ergebnis))
    return 3 if not n_uhr else (4 if fehlt else 0)


def endstand(J, objekt, zuletzt, vektor_lag_zuletzt):
    """Endstand nach der Entscheidung herstellen. zuletzt = Variante des letzten Messbaus auf der Platte (messbauten info). Rueckgabe 'kein_neubau' | 'neubau'.
    10.12.2026 (M2 Laufzeit, Kurzkette 10.12.: Stufe 149 s, davon Neubau ~37 s): baut die Entscheidung JEDE Uhr mit der Variante des letzten Messbaus, IST dieser
    der Endstand - ein Neubau mit 'variante' aus uhren_auto.json baut dasselbe (Generator: UHR_VARIANTE oder U['variante']); nur die Messwerte f1_* fehlen im Beleg
    -> beleg_f1_nachtragen. Beweis: Stufe alt/neu auf Kopie kurz_20261210_113528, Ausgaben gleich (Doku/projekt/betrieb/laufzeit-gpu.md).
    RCPARK_UHR_NEUBAU_IMMER=1 = alter Weg (immer neu bauen, wenn Vektor gewinnt oder der Vektor-Messbau zuletzt lag)."""
    soll = einheitlich(J) if os.environ.get("RCPARK_UHR_NEUBAU_IMMER") != "1" else None
    if soll and soll == zuletzt:
        n = beleg_f1_nachtragen(os.path.join(os.path.dirname(os.path.abspath(objekt)), "elemente.json"), J)
        print(f"Kein Neubau: Endstand {soll} = letzter Messbau auf der Platte (Beleg f1 nachgetragen: {n} Uhr(en))"); return "kein_neubau"
    if any(U.get("variante") in ("vektor", "v3") for F in J.values() for U in F.get("uhren", [])):    # Vektor/V3 gewinnt -> Stand neu bauen (zuletzt lag Raster auf der Platte)
        print(f"Neubau mit Vektor-Uhr rc {neubau(objekt)}"); return "neubau"
    if vektor_lag_zuletzt:                                                   # alle raster, aber zuletzt lag der Vektor-Messbau auf der Platte
        print(f"Neubau Raster-Stand (Vektor-Messbau lag zuletzt) rc {neubau(objekt)}"); return "neubau"
    return "kein_neubau"


def neubau(objekt):
    """Endstand mit den Varianten aus uhren_auto.json bauen (bauen_abnehmen.sh, RCPARK_NUR_BAUEN=1). -> rc."""
    import subprocess
    od = os.path.dirname(os.path.abspath(objekt)); R0 = os.path.dirname(os.path.dirname(od))
    return subprocess.run(["bash", "tools/bauen_abnehmen.sh", os.path.basename(od)], cwd=R0, env=dict(os.environ, RCPARK_NUR_BAUEN="1"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


if __name__ == "__main__": sys.exit(main())
