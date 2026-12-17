#!/usr/bin/env python3
"""bestand_ersetzen.py - BESTANDSWERT MIT BELEG ERSETZEN: eingefrorene Zonenwerte (F1/pr je Foto) oder einzelne Felder eines Bestands-Bauteils durch den
fotobelegten Zustand ersetzen, NUR mit Nutzerfreigabe + Beweisbild (07.12.2026).
Anlass (TOR97/99/102/106, Schwabentor West f03): der Bestand hielt Werte eines PHANTOMS (Gesims f03 0,37 m Ausladung aus kappa von 3 Fotos; 60 Fotos zeigen
buendige Steinlage + 0,10-Platte; Phantom-Balkenkoepfe, gerader Sturz). Jeder Lauf, der das Foto richtig baut, war darum 'RUECKSCHRITT'. Bisher gab es nur
Streichen (Hand) oder Neueinfrieren des KASTENS (tools/bestand_zone_neu.py, nur bestand.json, Kasten aus der Erkennung) - kein Werkzeug, das den WERT einer
Zone mit Beleg ersetzt, ohne Kasten/Fotosatz/andere Zonen anzufassen.
Verwandt: tools/bestand_zone_neu.py (Kasten neu), tools/endmodell_tor.py + tools/bestand_tor.py (Bestaende, Messung), tools/bauteil_bestand_waechter.py (Bauteile).

ZWEI ARTEN (beide: Sicherung <datei>.vor_ersetzen_<zeit>.json daneben, Eintrag 'historie' mit zeit/werkzeug/freigabe/grund/beleg/alt/neu/sicherung,
danach Selbstpruefung: alles ausser den genannten Zonen/dem einen Bauteil + 'historie' bytegleich, sonst Sicherung zurueck, rc 1):
  zone     Bestand mit {'zonen': {name: {f1, pr?, fotos, geo}}} (bestand/endmodell_tor.json oder bestand/bestand.json). Kasten (geo) und Fotosatz der Zone bleiben;
           die Zone wird aus --stl (dem fotobelegten Modell) ausgeschnitten und mit GENAU diesem Fotosatz gemessen (teil_fotoform, GPU - dieselbe Messung wie das
           Tor) -> f1/pr neu. < MIN_FOTOS messbare Fotos = Abbruch rc 4 (Bestand unveraendert).
  bauteil  bestand/bauteile.json: das Bestandsbauteil (--familie, --fassade, bei mehreren --u/--z zur Wahl) bekommt die Felder --felder (z. B. z0,z1,ausladung)
           aus dem Bauteil desselben Laufs (--aus_audit: audit-Ordner, gelesen wie der Waechter: bauteil_bestand_waechter.bauteile_lesen), das an seiner Stelle
           steht (gleiche Familie+Fassade, Ueberlappung >= ERSETZT_ANTEIL des kleineren Kastens). Hoehe wird aus z0/z1 nachgerechnet. Andere Felder (z. B. u)
           bleiben - nur, was das Beweisbild belegt, wird ersetzt.
  zurueck  (17.12.2026) Zonen aus einer Sicherung <datei>.vor_ersetzen_<zeit>.json unveraendert zurueckholen (kein Messen; Kasten + Fotosatz muessen gleich sein).
PFLICHT: --freigabe (Nutzerzitat), --grund, --beleg (vorhandene Datei(en), Komma-Liste). SPERRE /tmp/rcpark_bau_<objekt>.lock (laeuft ein Bau: rc 5).
Aufruf:
  tools/py tools/bestand_ersetzen.py zone modelle/<obj>/bestand/endmodell_tor.json --objekt_json modelle/<obj>/objekt.json --stl S.stl --zone a,b \
      --grund ... --freigabe "..." --beleg bild.jpg [--messung M.json (Tests statt GPU)] [--trocken]
  tools/py tools/bestand_ersetzen.py bauteil modelle/<obj>/bestand/bauteile.json --familie linie_gesims --fassade f03 --aus_audit <lauf>/audit \
      --felder z0,z1,ausladung --grund ... --freigabe "..." --beleg bild.jpg [--trocken]
rc: 0 = ersetzt (oder --trocken), 2 = Aufruf/Daten fehlen (Freigabe, Beleg, Zone/Bauteil), 3 = kein/mehrdeutiger Partner im Lauf, 4 = Messung zu duenn,
    5 = Bau-Sperre belegt, 1 = Absturz/Selbstpruefung.
Test: tools/test_bestand_ersetzen.py (ohne GPU).
"""
import sys, os, json, argparse, shutil, time, fcntl, copy

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); sys.path.insert(0, HIER)
import bestand_tor as BT

MIN_FOTOS = 3          # = endmodell_tor --min_fotos / bestand_zone_neu: unter 3 Fotos kein Urteil, also auch kein Bestandswert
FELDER_ERLAUBT = ("u0", "u1", "z0", "z1", "ausladung")


def _lesen(p):
    return json.load(open(p))


def rest(D, art, schluessel):
    """Alles ausser dem Ersetzten + 'historie' als kanonischer Text (Selbstpruefung 'nichts anderes geaendert')."""
    D = copy.deepcopy(D); D.pop("historie", None)
    if art == "zone":
        for z in schluessel: (D.get("zonen") or {}).pop(z, None)
    else:
        L = D.get("bauteile") or []
        D["bauteile"] = [b for i, b in enumerate(L) if i not in schluessel]
    return json.dumps(D, sort_keys=True)


def mittel(v):
    v = [x for x in (v or {}).values() if isinstance(x, (int, float))]
    return round(sum(v) / len(v), 4) if v else None


def pflicht(a):
    if len((a.freigabe or "").strip()) < 3 or len((a.grund or "").strip()) < 3: return "--freigabe (Nutzerzitat) und --grund sind Pflicht"
    bel = [b.strip() for b in (a.beleg or "").split(",") if b.strip()]
    if not bel: return "--beleg (Beweisbild) ist Pflicht - kein Wert ohne Beleg"
    fehlt = [b for b in bel if not os.path.isfile(b if os.path.isabs(b) else os.path.join(R0, b))]
    if fehlt: return f"Beleg fehlt: {', '.join(fehlt)}"
    return None


def sperre(a):
    os.makedirs(a.sperre_dir, exist_ok=True); lk = open(os.path.join(a.sperre_dir, f"rcpark_bau_{a.objekt}.lock"), "w")
    try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB); return lk
    except OSError: return None


def messen(op, stl, zonen, td):
    """Zonen (geo+fotos) aus stl ausschneiden und je Fotosatz mit teil_fotoform messen (GPU) - wie endmodell_tor. -> teil_fotoform-Bericht.
    teil_fotoform des REPOS VON op als eigener Prozess (es loest Messkameras/messprotokoll relativ zum eigenen Repo auf - aus einem Worktree gestartet
    fehlten sonst die unversionierten K-Dateien; 07.12. erster Lauf FileNotFoundError, wie bestand_zone_neu.messen_lauf)."""
    import subprocess
    BT.teile_ausschneiden(stl, json.load(open(op)), zonen, td)
    root = os.path.dirname(os.path.dirname(os.path.dirname(op))); tf = os.path.join(root, "tools", "teil_fotoform.py")
    gruppen = {}
    for z, e in zonen.items():
        if os.path.exists(os.path.join(td, z + ".stl")): gruppen.setdefault(tuple(e["fotos"]), []).append(z)
    M = dict(teile={})
    for i, (ff, zz) in enumerate(gruppen.items()):
        aus = os.path.join(td, f"messung_{i}.json")
        cmd = [sys.executable, "-I", tf, op, "--teile_dir", td, "--nur", ",".join(zz), "--fotos", ",".join(ff), "--stl", stl, "--aus", aus,
               "--bilder_dir", os.path.join(td, "bilder")]
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(aus): raise RuntimeError(f"teil_fotoform rc {r.returncode}: {(r.stderr or r.stdout)[-600:]}")
        M["teile"].update(json.load(open(aus)).get("teile") or {})
    return M


def schreiben(p, D, H, art, schluessel, vorher_rest, zt):
    sich = p[:-5] + f".vor_ersetzen_{zt}.json"; shutil.copy2(p, sich); H["sicherung"] = sich
    D["historie"] = (D.get("historie") or []) + [H]
    json.dump(D, open(p, "w"), indent=1, ensure_ascii=False)
    if rest(_lesen(p), art, schluessel) != vorher_rest:
        shutil.copy2(sich, p); print("ABBRUCH: andere Eintraege haetten sich geaendert - Sicherung zurueckgespielt"); return 1
    print(f"BESTAND ersetzt -> {p} (Sicherung {sich}; alles andere unveraendert)"); return 0


def zone(a):
    p = a.datei; D = _lesen(p); Z = D.get("zonen") or {}
    namen = [z.strip() for z in a.zone.split(",") if z.strip()]
    for z in namen:
        e = Z.get(z)
        if not e or not e.get("geo") or not e.get("fotos"): print(f"ABBRUCH: Zone {z} hat im Bestand keinen eingefrorenen Kasten + Fotosatz"); return 2
    if not a.stl or not os.path.isfile(a.stl): print(f"ABBRUCH: --stl fehlt: {a.stl}"); return 2
    if not a.messung and (not a.objekt_json or not os.path.isfile(a.objekt_json)): print("ABBRUCH: --objekt_json fehlt"); return 2
    for z in namen: print(f"  {z}: Bestand F1 {mittel(Z[z].get('f1'))} ({len(Z[z]['fotos'])} Fotos, Kasten + Fotosatz bleiben)")
    if a.trocken: print("TROCKEN: nichts gemessen/geschrieben"); return 0
    lk = sperre(a)
    if not lk: print(f"ABBRUCH: fuer {a.objekt} laeuft ein Bau/Kettenlauf (Sperre)"); return 5
    zt = time.strftime("%Y-%m-%d_%H%M%S")
    if a.messung: M = _lesen(a.messung)
    else:
        with __import__("pfade").arbeitsordner("bestand_ersetzen_") as td: M = messen(os.path.abspath(a.objekt_json), a.stl, {z: Z[z] for z in namen}, td)
    F = BT.zonen_f1(M, set(namen))
    for z in namen:
        v = {f: x for f, x in (F.get(z) or {}).items() if f in Z[z]["fotos"]}
        if len(v) < MIN_FOTOS: print(f"ABBRUCH: {z} an {len(v)} Fotos des Fotosatzes messbar (< {MIN_FOTOS}) - Bestand unveraendert"); return 4
    vorher = rest(D, "zone", namen)
    H = dict(zeit=zt, werkzeug="tools/bestand_ersetzen.py zone", freigabe=a.freigabe, grund=a.grund, beleg=a.beleg, stl=os.path.abspath(a.stl),
             stl_sha=BT.sha(a.stl), zonen={})
    for z in namen:
        e = Z[z]; v = {f: x for f, x in F[z].items() if f in e["fotos"]}
        pr = {f: [q["praez"], q["recall"]] for f, q in (M["teile"].get(z) or {}).items() if f in v and isinstance(q, dict)}
        H["zonen"][z] = dict(alt=dict(f1=e.get("f1"), pr=e.get("pr"), seit=e.get("seit")), neu=dict(f1=v, pr=pr),
                             mittel=dict(alt=mittel(e.get("f1")), neu=mittel(v)))
        e.update(f1=v, seit=time.strftime("%Y-%m-%d_%H%M"), ersetzt=dict(zeit=zt, freigabe=a.freigabe, beleg=a.beleg, stl_sha=H["stl_sha"]))
        if "pr" in e or pr: e["pr"] = pr
        print(f"  {z}: F1 {H['zonen'][z]['mittel']['alt']} -> {H['zonen'][z]['mittel']['neu']} ({len(v)} Fotos)")
    return schreiben(p, D, H, "zone", namen, vorher, zt)


def bauteil(a):
    import bauteil_bestand_waechter as BW
    p = a.datei; D = _lesen(p); L = D.get("bauteile") or []
    felder = [f.strip() for f in a.felder.split(",") if f.strip()]
    if not felder or any(f not in FELDER_ERLAUBT for f in felder): print(f"ABBRUCH: --felder nur aus {FELDER_ERLAUBT}"); return 2
    kand = [i for i, b in enumerate(L) if b.get("familie") == a.familie and b.get("fassade") == a.fassade]
    if a.u is not None: kand = [i for i in kand if L[i]["u0"] <= a.u <= L[i]["u1"]]
    if a.z is not None: kand = [i for i in kand if L[i]["z0"] <= a.z <= L[i]["z1"]]
    if len(kand) != 1: print(f"ABBRUCH: {len(kand)} Bestandsbauteile {a.familie} {a.fassade} (--u/--z zur Wahl)"); return 2
    i = kand[0]; alt = L[i]
    if not os.path.isdir(a.aus_audit): print(f"ABBRUCH: --aus_audit fehlt: {a.aus_audit}"); return 2
    neu_l, _ = BW.bauteile_lesen(a.aus_audit)
    pk = sorted(((BW._ueberlapp(alt, n), j) for j, n in enumerate(neu_l) if n.get("familie") == alt["familie"] and n.get("fassade") == alt["fassade"]), reverse=True)
    pk = [x for x in pk if x[0] >= BW.ERSETZT_ANTEIL]
    if not pk: print(f"ABBRUCH: im Lauf kein {alt['familie']} {alt['fassade']} an der Stelle des Bestandsbauteils (Ueberlappung < {BW.ERSETZT_ANTEIL})"); return 3
    if len(pk) > 1 and pk[1][0] >= BW.ERSETZT_ANTEIL: print(f"ABBRUCH: {len(pk)} Laufbauteile an der Stelle - mehrdeutig"); return 3
    n = neu_l[pk[0][1]]
    neu = dict(alt)
    for f in felder: neu[f] = n.get(f)
    if "hoehe" in alt or "z0" in felder or "z1" in felder: neu["hoehe"] = round(float(neu["z1"]) - float(neu["z0"]), 3)
    geaendert = {k: [alt.get(k), neu.get(k)] for k in sorted(set(alt) | set(neu)) if alt.get(k) != neu.get(k)}
    print(f"  Bauteil {alt['familie']} {alt['fassade']} u {alt['u0']}..{alt['u1']}: " + ", ".join(f"{k} {v[0]} -> {v[1]}" for k, v in geaendert.items())
          + f"  (Laufbauteil Ueberlappung {pk[0][0]:.2f})")
    if a.trocken: print("TROCKEN: nichts geschrieben"); return 0
    lk = sperre(a)
    if not lk: print(f"ABBRUCH: fuer {a.objekt} laeuft ein Bau/Kettenlauf (Sperre)"); return 5
    zt = time.strftime("%Y-%m-%d_%H%M%S"); vorher = rest(D, "bauteil", {i})
    neu["ersetzt"] = dict(zeit=zt, freigabe=a.freigabe, beleg=a.beleg, felder=felder, aus_audit=os.path.abspath(a.aus_audit))
    L[i] = neu
    H = dict(zeit=zt, werkzeug="tools/bestand_ersetzen.py bauteil", freigabe=a.freigabe, grund=a.grund, beleg=a.beleg, aus_audit=os.path.abspath(a.aus_audit),
             bauteil_alt=alt, bauteil_neu={k: v for k, v in neu.items() if k != "ersetzt"}, laufbauteil=n, ueberlappung=round(pk[0][0], 3), geaendert=geaendert)
    return schreiben(p, D, H, "bauteil", {i}, vorher, zt)


def zurueck(a):
    """17.12.2026 (P0-A, Tuer f04: Reset 14.12. 0,727 -> 0,548 hatte einen Kettenformfehler zum Bezug gemacht, Fotos sprechen dagegen): Zonen eines Bestands
    aus einer frueheren SICHERUNG (<datei>.vor_ersetzen_<zeit>.json) wiederherstellen - der alte Eintrag (f1/pr/seit) kommt unveraendert zurueck, KEINE neue
    Messung. Kasten (geo) und Fotosatz muessen in Sicherung und Bestand gleich sein (sonst ist es kein Zuruecksetzen, sondern ein neuer Kasten: bestand_zone_neu)."""
    p = a.datei; D = _lesen(p); Z = D.get("zonen") or {}
    sp = a.aus_sicherung if os.path.isabs(a.aus_sicherung) else os.path.join(R0, a.aus_sicherung)
    if not os.path.isfile(sp): print(f"ABBRUCH: Sicherung fehlt: {a.aus_sicherung}"); return 2
    S = (_lesen(sp).get("zonen") or {}); namen = [z.strip() for z in a.zone.split(",") if z.strip()]
    for z in namen:
        if z not in Z or z not in S: print(f"ABBRUCH: Zone {z} fehlt im Bestand oder in der Sicherung"); return 2
        if json.dumps(Z[z].get("geo"), sort_keys=True) != json.dumps(S[z].get("geo"), sort_keys=True) or list(Z[z].get("fotos") or []) != list(S[z].get("fotos") or []):
            print(f"ABBRUCH: Zone {z}: Kasten oder Fotosatz in Sicherung und Bestand verschieden - kein Zuruecksetzen (neuer Kasten: tools/bestand_zone_neu.py)"); return 2
        print(f"  {z}: Bestand F1 {mittel(Z[z].get('f1'))} -> Sicherung F1 {mittel(S[z].get('f1'))} (seit {S[z].get('seit')})")
    if a.trocken: print("TROCKEN: nichts geschrieben"); return 0
    lk = sperre(a)
    if not lk: print(f"ABBRUCH: fuer {a.objekt} laeuft ein Bau/Kettenlauf (Sperre)"); return 5
    zt = time.strftime("%Y-%m-%d_%H%M%S"); vorher = rest(D, "zone", namen)
    H = dict(zeit=zt, werkzeug="tools/bestand_ersetzen.py zurueck", freigabe=a.freigabe, grund=a.grund, beleg=a.beleg, aus_sicherung=a.aus_sicherung, zonen={})
    for z in namen:
        alt = Z[z]; neu = copy.deepcopy(S[z])
        H["zonen"][z] = dict(alt=dict(f1=alt.get("f1"), pr=alt.get("pr"), seit=alt.get("seit")), neu=dict(f1=neu.get("f1"), pr=neu.get("pr"), seit=neu.get("seit")),
                             mittel=dict(alt=mittel(alt.get("f1")), neu=mittel(neu.get("f1"))))
        neu["zurueckgesetzt"] = dict(zeit=zt, freigabe=a.freigabe, beleg=a.beleg, aus=a.aus_sicherung)
        Z[z] = neu
        print(f"  {z}: F1 {H['zonen'][z]['mittel']['alt']} -> {H['zonen'][z]['mittel']['neu']} (aus Sicherung)")
    return schreiben(p, D, H, "zone", namen, vorher, zt)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Bestandswert (Zone oder Bauteil) mit Beleg + Nutzerfreigabe ersetzen")
    ap.add_argument("art", choices=["zone", "bauteil", "zurueck"]); ap.add_argument("datei"); ap.add_argument("--aus_sicherung", help="zurueck: Sicherungsdatei (.vor_ersetzen_*.json)")
    ap.add_argument("--objekt", help="Objektname (Sperre); Standard aus dem Pfad modelle/<objekt>/bestand/...")
    ap.add_argument("--grund"); ap.add_argument("--freigabe"); ap.add_argument("--beleg")
    ap.add_argument("--zone"); ap.add_argument("--stl"); ap.add_argument("--objekt_json"); ap.add_argument("--messung")
    ap.add_argument("--familie"); ap.add_argument("--fassade"); ap.add_argument("--u", type=float); ap.add_argument("--z", type=float)
    ap.add_argument("--aus_audit"); ap.add_argument("--felder", default="z0,z1,ausladung")
    ap.add_argument("--trocken", action="store_true"); ap.add_argument("--sperre_dir", default="/tmp")
    a = ap.parse_args(argv)
    a.datei = os.path.abspath(a.datei)
    if not os.path.isfile(a.datei): print(f"ABBRUCH: {a.datei} fehlt"); return 2
    if not a.objekt:
        t = a.datei.split(os.sep); a.objekt = t[t.index("modelle") + 1] if "modelle" in t[:-2] else "unbekannt"
    f = pflicht(a)
    if f: print("ABBRUCH: " + f); return 2
    if a.art == "zone":
        if not a.zone: print("ABBRUCH: --zone fehlt"); return 2
        return zone(a)
    if a.art == "zurueck":
        if not (a.zone and a.aus_sicherung): print("ABBRUCH: --zone und --aus_sicherung sind Pflicht"); return 2
        return zurueck(a)
    if not (a.familie and a.fassade and a.aus_audit): print("ABBRUCH: --familie, --fassade, --aus_audit sind Pflicht"); return 2
    return bauteil(a)


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
